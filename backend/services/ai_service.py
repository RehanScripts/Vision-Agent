"""
SpeakAI — AI Service

One live coaching session. Joins a Stream Video call as a participant, listens
and speaks through Gemini Live, analyses the speaker's camera locally, and
streams everything it learns to the browser.

    speaker ──WebRTC──▶ Stream ──▶ Agent ──audio + video──▶ Gemini Live
       ▲                             │  │                       │
       └───────── coach's voice ─────┘  └─▶ MediaPipe           │
                                              │                 │
    browser ◀── WebSocket ── metrics, feedback, transcript ◀────┘

Lifecycle:
    service = AIService(session_id, on_metrics=..., ...)
    await service.start(call_id)      # returns once the agent is in the call
    await service.send_chat("Hi")
    await service.stop()              # safe at any point, any number of times
"""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Awaitable, Callable
from dataclasses import replace
from typing import Any

import numpy as np

from ..core.config import METRICS_INTERVAL_S, STATUS_INTERVAL_S, live_cfg
from ..core.health import SessionPolicy
from ..core.latency import LatencyTracer
from ..core.models import SpeakingMetrics
from ..core.state_machine import SessionState, SessionStateMachine
from ..processing.coaching import (
    DEFAULT_SCENARIO,
    GREETING_PROMPT,
    build_instructions,
    describe_metrics,
)
from ..processing.conversation import ConversationManager
from ..processing.feedback import FeedbackEngine
from ..processing.speech import SpeechTracker

logger = logging.getLogger("speakai.service")

Emit = Callable[[Any], Awaitable[None]]


class AIService:
    def __init__(
        self,
        session_id: str,
        *,
        on_metrics: Emit,
        on_feedback: Emit,
        on_status: Emit,
        on_chat: Emit,
        on_transcript: Emit,
        on_conversation_state: Emit,
        on_ended: Callable[[str], Awaitable[None]],
        scenario: str = DEFAULT_SCENARIO,
        interruptions: bool = True,
        edge: Any = None,
        gemini_client: Any = None,
    ) -> None:
        """
        `on_ended(reason)` fires if the session ends by itself: the call was
        closed, everyone left, or the connection was lost. Not after stop().
        """
        self.session_id = session_id
        self.call_id = ""
        self._scenario = scenario
        self._interruptions = interruptions
        self._edge = edge
        self._gemini_client = gemini_client

        self._on_metrics = on_metrics
        self._on_feedback = on_feedback
        self._on_status = on_status
        self._on_ended = on_ended

        self._state = SessionStateMachine()
        self._policy = SessionPolicy()
        self._latency = LatencyTracer(session_id)
        self._feedback = FeedbackEngine()
        self._speech = SpeechTracker()
        self._conversation = ConversationManager(
            speech=self._speech,
            ask_agent=self._ask_agent,
            on_chat=on_chat,
            on_transcript=on_transcript,
            on_state=on_conversation_state,
            interruptions=interruptions,
        )

        self._agent: Any = None
        self._processor: Any = None
        self._call_task: asyncio.Task[None] | None = None
        self._workers: list[asyncio.Task[None]] = []
        self._speech_events: asyncio.Queue[tuple[str, Any]] = asyncio.Queue()
        self._joined = asyncio.Event()
        self._stopping = False
        self._started_at = time.time()

    # ── Public API ──────────────────────────────────────────────────────

    @property
    def is_active(self) -> bool:
        return self._joined.is_set() and not self._stopping

    async def start(self, call_id: str, call_type: str = "default") -> dict[str, Any]:
        """Join the call. Raises if that fails; the caller should then stop()."""
        self.call_id = call_id
        self._latency.mark_join_started()

        # Imported here so that demo mode and uploads run without the SDK.
        from ..processing.processor import SpeakingCoachProcessor
        from .agent import build_agent

        self._processor = SpeakingCoachProcessor(on_frame=self._frame_analyzed)
        self._agent = build_agent(
            session_id=self.session_id,
            instructions=build_instructions(self._scenario, self._interruptions),
            interruptions=self._interruptions,
            processor=self._processor,
            get_metrics=self._metrics_for_agent,
            on_speech=self._speech_heard,
            edge=self._edge,
            gemini_client=self._gemini_client,
        )
        self._subscribe()

        self._call_task = asyncio.create_task(
            self._run_call(call_type), name=f"call-{self.session_id}"
        )
        joined = asyncio.create_task(self._joined.wait())
        try:
            await asyncio.wait(
                {joined, self._call_task},
                timeout=live_cfg.join_timeout_s,
                return_when=asyncio.FIRST_COMPLETED,
            )
        finally:
            joined.cancel()
        if not self._joined.is_set():
            self._state.transition(SessionState.FAILED, reason="join_failed")
            if self._call_task.done():
                self._call_task.result()  # re-raises what went wrong
                raise RuntimeError("The call ended before the agent could join.")
            raise TimeoutError("The agent couldn't join the call in time.")

        self._workers = [
            asyncio.create_task(worker(), name=f"{worker.__name__}-{self.session_id}")
            for worker in (self._speech_worker, self._metrics_worker, self._status_worker)
        ]
        self._call_task.add_done_callback(self._call_finished)
        await self._ask_agent(GREETING_PROMPT, False)
        return {"session_id": self.session_id, "call_id": call_id, "scenario": self._scenario}

    async def send_chat(self, text: str) -> None:
        await self._conversation.send_text(text)

    async def stop(self) -> dict[str, Any]:
        """Leave the call and release everything."""
        if not self._stopping:
            self._stopping = True
            for task in self._workers:
                task.cancel()
            await asyncio.gather(*self._workers, return_exceptions=True)
            if self._agent is not None:
                await self._shut_down_agent()
            self._state.reset()
            logger.info("[%s] Session stopped", self.session_id)
        return self.summary()

    def summary(self) -> dict[str, Any]:
        return {
            "session_id": self.session_id,
            "call_id": self.call_id,
            "duration_seconds": round(time.time() - self._started_at, 1),
            "frames_processed": self._processor.frames_processed if self._processor else 0,
            "turns": self._conversation.state.turn_count,
            "total_words": self._speech.total_words,
            "filler_words": self._speech.total_fillers,
            "latency": self._latency.summary(),
        }

    # ── Call ────────────────────────────────────────────────────────────

    async def _run_call(self, call_type: str) -> None:
        """Stay in the call until it ends or the agent is closed."""
        call = await self._agent.create_call(call_type, self.call_id)
        async with self._agent.join(call, participant_wait_timeout=0):
            self._latency.mark_agent_joined()
            self._policy.report_model(True)
            self._state.transition(SessionState.READY, reason="agent_joined_call")
            self._joined.set()
            await self._agent.finish()

    def _call_finished(self, task: asyncio.Task[None]) -> None:
        if self._stopping or task.cancelled():
            return
        error = task.exception()
        if error:
            logger.error("[%s] Call failed", self.session_id, exc_info=error)
        reason = "The connection to the call was lost." if error else "The call has ended."
        asyncio.get_running_loop().create_task(self._on_ended(reason))

    async def _shut_down_agent(self) -> None:
        try:
            await asyncio.wait_for(self._agent.close(), timeout=10)
        except Exception:
            logger.warning("[%s] Agent didn't close cleanly", self.session_id, exc_info=True)
        if self._call_task is not None:
            _, pending = await asyncio.wait({self._call_task}, timeout=5)
            for task in pending:
                task.cancel()
            await asyncio.gather(self._call_task, return_exceptions=True)
        # The agent closes its processors too; this covers a close that failed.
        await self._processor.close()

    def _subscribe(self) -> None:
        from vision_agents.core.edge.events import AudioReceivedEvent
        from vision_agents.core.llm.events import (
            RealtimeConnectedEvent,
            RealtimeDisconnectedEvent,
        )

        # The SDK's event bus picks handlers by reading these annotations at
        # runtime, so they must be the real classes and not strings.
        async def on_audio(event) -> None:  # type: ignore[no-untyped-def]
            pcm = event.pcm_data
            if pcm is None or pcm.samples.size == 0:
                return
            samples = pcm.samples.astype(np.float32)
            if pcm.samples.dtype.kind == "i":
                samples /= np.iinfo(pcm.samples.dtype).max
            self._policy.report_audio()
            self._speech.add_audio(
                rms=float(np.sqrt(np.mean(samples * samples))),
                duration_s=pcm.duration_ms / 1000,
            )

        async def on_model(event) -> None:  # type: ignore[no-untyped-def]
            connected = isinstance(event, RealtimeConnectedEvent)
            self._policy.report_model(connected)
            if not connected and not self._stopping:
                logger.warning(
                    "[%s] Gemini disconnected: %s", self.session_id, event.reason
                )

        on_audio.__annotations__["event"] = AudioReceivedEvent
        on_model.__annotations__["event"] = RealtimeConnectedEvent | RealtimeDisconnectedEvent
        self._agent.subscribe(on_audio)
        self._agent.subscribe(on_model)

    async def _ask_agent(self, prompt: str, interrupt: bool) -> None:
        if not self.is_active:
            raise RuntimeError("The coach isn't in the call.")
        await self._agent.simple_response(prompt, interrupt=interrupt)

    # ── Signals from the agent ──────────────────────────────────────────

    def _frame_analyzed(self) -> None:
        self._policy.report_frame()
        self._latency.mark_first_frame()

    def _speech_heard(self, kind: str, value: Any) -> None:
        # Called inside Gemini's receive loop: queue it and return at once.
        self._speech_events.put_nowait((kind, value))

    async def _speech_worker(self) -> None:
        conversation = self._conversation
        while True:
            kind, value = await self._speech_events.get()
            try:
                if kind == "user_text":
                    self._latency.mark_first_transcript()
                    await conversation.add_user_text(value)
                elif kind == "agent_text":
                    self._latency.mark_first_response()
                    await conversation.add_agent_text(value)
                elif kind == "user_speaking":
                    await conversation.set_speaking("user", value)
                elif kind == "agent_speaking":
                    await conversation.set_speaking("agent", value)
            except Exception:
                logger.exception("[%s] Failed to handle %s", self.session_id, kind)

    # ── Metrics ─────────────────────────────────────────────────────────

    def _current_metrics(self) -> SpeakingMetrics | None:
        """The latest real reading, or None while nothing is being measured."""
        health = self._policy.health()
        if health["video"] and self._processor.latest is not None:
            metrics = replace(self._processor.latest)
        elif health["audio"]:
            metrics = SpeakingMetrics(source="audio_only")
        else:
            return None
        metrics.timestamp = time.time()
        metrics.words_per_minute = self._speech.words_per_minute
        metrics.filler_words = self._speech.total_fillers
        return metrics

    def _metrics_for_agent(self) -> dict[str, Any]:
        metrics = self._current_metrics() or SpeakingMetrics()
        return describe_metrics(metrics.to_dict(), self._policy.health())

    async def _metrics_worker(self) -> None:
        while True:
            await asyncio.sleep(METRICS_INTERVAL_S)
            try:
                metrics = self._current_metrics()
                if metrics is None:
                    continue
                await self._on_metrics(metrics)
                card = self._feedback.evaluate(metrics)
                if card:
                    await self._on_feedback(card)
            except Exception:
                logger.exception("[%s] Metrics update failed", self.session_id)

    # ── Status ──────────────────────────────────────────────────────────

    async def _status_worker(self) -> None:
        while True:
            try:
                self._update_state()
                await self._conversation.tick()
                await self._on_status(self.status())
                if self._agent.idle_for() > live_cfg.idle_timeout_s:
                    logger.info("[%s] Alone in the call, leaving", self.session_id)
                    await self._on_ended("The coach left because nobody was in the call.")
                    return
            except Exception:
                logger.exception("[%s] Status update failed", self.session_id)
            await asyncio.sleep(STATUS_INTERVAL_S)

    def _update_state(self) -> None:
        health = self._policy.health()
        target = self._policy.recommended_state(self._state.state)
        if target is not self._state.state:
            reason = ", ".join(f"{name}={ok}" for name, ok in health.items())
            self._state.transition(target, reason=reason)
        self._state.set_mode(self._policy.mode())

    def status(self) -> dict[str, Any]:
        return {
            "session_id": self.session_id,
            "call_id": self.call_id,
            "source": "live",
            "session_state": self._state.state.value,
            "session_mode": self._state.mode.value,
            "health": self._policy.health(),
            "frames_processed": self._processor.frames_processed,
            "analysis_latency_ms": self._processor.last_latency_ms,
            "latency": self._latency.summary(),
        }
