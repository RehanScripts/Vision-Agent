"""
SpeakAI — Vision Agent Construction

The only module that builds SDK objects. The SDK changes quickly, so its
version is pinned in requirements.txt and tests/test_live_session.py runs this
code against the real SDK with a fake call and a fake Gemini connection.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

from google.genai.types import (
    AutomaticActivityDetectionDict,
    EndSensitivity,
    LiveConnectConfigDict,
    RealtimeInputConfigDict,
    StartSensitivity,
    TurnCoverage,
)
from vision_agents.core import Agent, User
from vision_agents.plugins import gemini, getstream

from ..core.config import TURN_SILENCE_MS, TURN_SILENCE_UNINTERRUPTED_MS, live_cfg

logger = logging.getLogger("speakai.agent")


class CoachRealtime(gemini.Realtime):
    """
    Gemini Live, plus a tap on what is being said and by whom.

    The SDK pipes transcripts into Stream Chat but publishes no event for them.
    These hooks are the last point where they are still in order.
    `on_speech(kind, value)` receives:
        ("user_text" | "agent_text", str)
        ("user_speaking" | "agent_speaking", bool)
    """

    def __init__(self, *, on_speech: Callable[[str, Any], None], **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self._on_speech = on_speech

    def _emit_user_speech_transcription(self, text: str, *, mode: Any) -> None:
        super()._emit_user_speech_transcription(text, mode=mode)
        self._on_speech("user_text", text)

    def _emit_agent_speech_transcription(self, text: str, *, mode: Any) -> None:
        super()._emit_agent_speech_transcription(text, mode=mode)
        self._on_speech("agent_text", text)

    def _emit_user_speech_started(self) -> None:
        super()._emit_user_speech_started()
        self._on_speech("user_speaking", True)

    def _emit_user_speech_ended(self) -> None:
        super()._emit_user_speech_ended()
        self._on_speech("user_speaking", False)

    def _emit_agent_speech_started(self, response_id: str | None = None) -> None:
        super()._emit_agent_speech_started(response_id)
        self._on_speech("agent_speaking", True)

    def _emit_agent_speech_ended(
        self, response_id: str | None = None, interrupted: bool = False
    ) -> None:
        super()._emit_agent_speech_ended(response_id, interrupted)
        self._on_speech("agent_speaking", False)


def live_config(interruptions: bool) -> LiveConnectConfigDict:
    """
    Session settings merged over the SDK's defaults. The default ends a turn
    after a 250 ms pause, which would have the coach talk over every breath.
    """
    return LiveConnectConfigDict(
        temperature=live_cfg.temperature,
        realtime_input_config=RealtimeInputConfigDict(
            turn_coverage=TurnCoverage.TURN_INCLUDES_ONLY_ACTIVITY,
            automatic_activity_detection=AutomaticActivityDetectionDict(
                start_of_speech_sensitivity=StartSensitivity.START_SENSITIVITY_HIGH,
                end_of_speech_sensitivity=EndSensitivity.END_SENSITIVITY_LOW,
                prefix_padding_ms=100,
                silence_duration_ms=(
                    TURN_SILENCE_MS if interruptions else TURN_SILENCE_UNINTERRUPTED_MS
                ),
            ),
        ),
    )


def build_llm(
    *, interruptions: bool, on_speech: Callable[[str, Any], None], client: Any = None
) -> CoachRealtime:
    return CoachRealtime(
        on_speech=on_speech,
        model=live_cfg.gemini_model,
        fps=live_cfg.gemini_fps,
        config=live_config(interruptions),
        client=client,
        api_key=live_cfg.gemini_api_key,
    )


def build_agent(
    *,
    session_id: str,
    instructions: str,
    interruptions: bool,
    processor: Any,
    get_metrics: Callable[[], dict[str, Any]],
    on_speech: Callable[[str, Any], None],
    edge: Any = None,
    gemini_client: Any = None,
) -> Agent:
    """`edge` and `gemini_client` exist so tests can replace the network."""
    llm = build_llm(interruptions=interruptions, on_speech=on_speech, client=gemini_client)

    @llm.register_function(
        description=(
            "Current measurements of the speaker: eye contact, posture, head stability, "
            "facial engagement, words per minute and filler words. Lists anything that "
            "isn't being measured right now."
        )
    )
    async def get_speaking_metrics() -> dict[str, Any]:
        return get_metrics()

    return Agent(
        edge=edge or getstream.Edge(),
        agent_user=User(id=f"speakai-coach-{session_id}", name="SpeakAI Coach"),
        instructions=instructions,
        llm=llm,
        processors=[processor],
    )
