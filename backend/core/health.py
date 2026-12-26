"""
SpeakAI — Session Policy

The one place that decides what a live session can currently do. The service
reports raw signals (a frame arrived, audio arrived, the model connected) and
asks this module for the resulting mode and state. Nothing is ever *assumed*
healthy: a channel counts only while data is actually arriving on it.
"""

from __future__ import annotations

import time
from collections.abc import Callable

from .state_machine import SessionMode, SessionState

STALE_AFTER_S = 8.0


class SessionPolicy:
    def __init__(
        self,
        stale_after_s: float = STALE_AFTER_S,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self._stale_after_s = stale_after_s
        self._clock = clock
        self._last_frame_at = 0.0
        self._last_audio_at = 0.0
        self._model_connected = False

    # ── Signals ─────────────────────────────────────────────────────────

    def report_frame(self) -> None:
        self._last_frame_at = self._clock()

    def report_audio(self) -> None:
        self._last_audio_at = self._clock()

    def report_model(self, connected: bool) -> None:
        self._model_connected = connected

    # ── Decisions ───────────────────────────────────────────────────────

    def _fresh(self, at: float) -> bool:
        return at > 0 and self._clock() - at < self._stale_after_s

    def health(self) -> dict[str, bool]:
        return {
            "video": self._fresh(self._last_frame_at),
            "audio": self._fresh(self._last_audio_at),
            "model": self._model_connected,
        }

    def mode(self) -> SessionMode:
        health = self.health()
        if not health["model"]:
            return SessionMode.UNAVAILABLE
        if health["video"] and health["audio"]:
            return SessionMode.MULTIMODAL
        if health["audio"]:
            return SessionMode.AUDIO_ONLY
        if health["video"]:
            return SessionMode.VIDEO_ONLY
        return SessionMode.UNAVAILABLE

    def recommended_state(self, current: SessionState) -> SessionState:
        """READY → ACTIVE once everything flows; ACTIVE ↔ DEGRADED after that."""
        if current in (SessionState.INIT, SessionState.FAILED):
            return current
        health = self.health()
        if all(health.values()):
            return SessionState.ACTIVE
        if current is SessionState.READY and not (health["video"] or health["audio"]):
            return SessionState.READY  # joined, still waiting for the first media
        return SessionState.DEGRADED
