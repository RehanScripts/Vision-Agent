"""
SpeakAI — Demo Service

A scripted session for trying the dashboard without API keys, a camera or a
microphone. The numbers are made up and every reading says so with
source="simulated". The transcript is scripted too, but its pace and filler
counts come from the same code a live session uses.
"""

from __future__ import annotations

import asyncio
import logging
import math
import random
import time
import uuid
from collections.abc import Awaitable, Callable
from typing import Any

from ..core.config import METRICS_INTERVAL_S, STATUS_INTERVAL_S
from ..core.models import ChatMessage, ConversationState, SpeakingMetrics, TranscriptEntry
from ..processing.feedback import FeedbackEngine
from ..processing.speech import SpeechTracker

logger = logging.getLogger("speakai.demo")

Emit = Callable[[Any], Awaitable[None]]

_WORDS_PER_SECOND = 2.4

_SCRIPT: list[tuple[str, str]] = [
    ("agent", "Hi, I'm your speaking coach. Start whenever you're ready."),
    ("user", "Um, hi everyone. Today I want to talk about, uh, why most teams ship too late."),
    ("user", "We basically wait for perfect, and perfect never comes."),
    ("agent", "Strong idea. Pause before it instead of saying um, and it will land harder."),
    ("user", "Okay. Most teams ship too late. They wait for perfect, and perfect never comes."),
    ("agent", "Much better. That opening was clean and confident."),
    ("user", "Last quarter we cut our release cycle from six weeks to one."),
    ("user", "Bugs went down, you know, because every change got smaller."),
    ("agent", "Great evidence. Hold eye contact while you give the number."),
    ("user", "So here is my ask. Pick one project, and ship it this Friday."),
    ("agent", "A clear call to action. End there and let the silence do the work."),
]


class DemoService:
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
    ) -> None:
        self.session_id = session_id
        self._on_metrics = on_metrics
        self._on_feedback = on_feedback
        self._on_status = on_status
        self._on_chat = on_chat
        self._on_transcript = on_transcript
        self._on_conversation_state = on_conversation_state

        self._speech = SpeechTracker()
        self._feedback = FeedbackEngine()
        self._conversation = ConversationState()
        self._workers: list[asyncio.Task[None]] = []
        self._started_at = time.time()
        self._readings = 0

    @property
    def is_active(self) -> bool:
        return bool(self._workers)

    async def start(self) -> dict[str, Any]:
        self._started_at = time.time()
        self._workers = [
            asyncio.create_task(worker(), name=f"demo-{worker.__name__}-{self.session_id}")
            for worker in (self._metrics_worker, self._script_worker, self._status_worker)
        ]
        return {"session_id": self.session_id, "mode": "demo"}

    async def stop(self) -> dict[str, Any]:
        for task in self._workers:
            task.cancel()
        await asyncio.gather(*self._workers, return_exceptions=True)
        self._workers = []
        return self.summary()

    async def send_chat(self, text: str) -> None:
        await self._say("user", text, source="text")
        await self._say(
            "assistant",
            "This is a scripted demo, so I can't answer. Start a live session to talk to the coach.",
            source="demo",
        )

    def summary(self) -> dict[str, Any]:
        return {
            "session_id": self.session_id,
            "mode": "demo",
            "duration_seconds": round(time.time() - self._started_at, 1),
            "turns": self._conversation.turn_count,
            "total_words": self._speech.total_words,
            "filler_words": self._speech.total_fillers,
        }

    def status(self) -> dict[str, Any]:
        return {
            "session_id": self.session_id,
            "source": "simulated",
            "frames_processed": self._readings,
        }

    # ── Workers ─────────────────────────────────────────────────────────

    def _reading(self) -> SpeakingMetrics:
        t = time.time() - self._started_at

        def wave(centre: float, swing: float, period: float) -> float:
            value = centre + swing * math.sin(2 * math.pi * t / period) + random.uniform(-1.5, 1.5)
            return round(min(100.0, max(0.0, value)), 1)

        return SpeakingMetrics(
            # Dips below the coaching threshold now and then, so cards appear.
            eye_contact=wave(70, 27, 34),
            head_stability=wave(84, 10, 21),
            posture_score=wave(80, 14, 47),
            facial_engagement=wave(62, 16, 17),
            attention_intensity=wave(76, 12, 26),
            words_per_minute=self._speech.words_per_minute,
            filler_words=self._speech.total_fillers,
            face_detected=True,
            pose_detected=True,
            source="simulated",
        )

    async def _metrics_worker(self) -> None:
        while True:
            metrics = self._reading()
            self._readings += 1
            await self._on_metrics(metrics)
            card = self._feedback.evaluate(metrics)
            if card:
                await self._on_feedback(card)
            await asyncio.sleep(METRICS_INTERVAL_S)

    async def _status_worker(self) -> None:
        while True:
            await self._on_status(self.status())
            await asyncio.sleep(STATUS_INTERVAL_S)

    async def _script_worker(self) -> None:
        await asyncio.sleep(0.5)
        while True:
            for speaker, line in _SCRIPT:
                await self._perform(speaker, line)
                await asyncio.sleep(1.2)
            await asyncio.sleep(3)

    async def _perform(self, speaker: str, line: str) -> None:
        """'Speak' a line in real time, then post it."""
        await self._set_speaking(speaker)
        for word in line.split():
            seconds = random.uniform(0.8, 1.2) / _WORDS_PER_SECOND
            if speaker == "user":
                self._speech.add_audio(rms=0.1, duration_s=seconds)
                self._speech.add_text(f"{word} ")
            await asyncio.sleep(seconds)
        if speaker == "user":
            self._speech.finish_utterance()
            self._conversation.turn_count += 1
        await self._on_transcript(TranscriptEntry(speaker=speaker, text=line))
        await self._say("user" if speaker == "user" else "assistant", line, source="voice")
        await self._set_speaking(None)

    async def _set_speaking(self, speaker: str | None) -> None:
        self._conversation.is_user_speaking = speaker == "user"
        self._conversation.is_agent_speaking = speaker == "agent"
        await self._on_conversation_state(self._conversation)

    async def _say(self, role: str, content: str, source: str) -> None:
        await self._on_chat(
            ChatMessage(id=uuid.uuid4().hex, role=role, content=content, source=source)
        )
