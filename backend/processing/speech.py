"""
SpeakAI — Speech Metrics

Pace and filler words. Words come from Gemini's live transcription; speaking
time comes from the microphone itself. Dividing one by the other gives a pace
that ignores pauses, instead of a rate that sags whenever the speaker thinks.
"""

from __future__ import annotations

import re
import time
from collections import deque
from collections.abc import Callable
from itertools import pairwise

# "like", "so", "right" and "well" are left out on purpose: they are usually
# real words, and a coach that counts them all is wrong more often than right.
_FILLERS = re.compile(
    r"\b(?:u+m+|u+h+|e+r+m*|a+h+|h+m+|you know|i mean|sort of|kind of|basically|literally)\b"
    r"|,\s*like\s*,",
    re.IGNORECASE,
)

_WINDOW_S = 30.0            # pace is measured over the last 30 seconds
_MIN_WORDS = 8              # ...and only once there is enough to measure
_MIN_SPEAKING_S = 3.0
_HANGOVER_S = 0.6           # gaps shorter than this are part of speech
_MIN_LEVEL = 0.006          # RMS below this is never speech
_MAX_NOISE_FLOOR = 0.015    # keeps long unbroken speech from counting as noise


def count_fillers(text: str) -> int:
    return len(_FILLERS.findall(text))


class SpeechTracker:
    def __init__(self, clock: Callable[[], float] = time.time) -> None:
        self._clock = clock
        self._words: deque[tuple[float, int]] = deque()
        self._voiced: deque[tuple[float, float]] = deque()
        self._noise_floor = _MIN_LEVEL
        self._last_voice_at = 0.0
        self._finished_words = 0
        self._finished_fillers = 0
        self._current = ""
        self._wpm = 0

    # ── Inputs ──────────────────────────────────────────────────────────

    def add_audio(self, rms: float, duration_s: float) -> None:
        """One microphone chunk. `rms` is 0–1."""
        now = self._clock()
        # Follow quiet passages quickly and loud ones slowly, so speech itself
        # doesn't drag the noise floor up.
        rate = 0.2 if rms < self._noise_floor else 0.001
        self._noise_floor += (rms - self._noise_floor) * rate
        self._noise_floor = min(self._noise_floor, _MAX_NOISE_FLOOR)
        if rms > max(_MIN_LEVEL, 3 * self._noise_floor):
            self._last_voice_at = now
        if now - self._last_voice_at < _HANGOVER_S:
            self._voiced.append((now, duration_s))

    def add_text(self, delta: str) -> None:
        """A piece of live transcript. Pieces may split words."""
        before = len(self._current.split())
        self._current += delta
        added = len(self._current.split()) - before
        if added > 0:
            self._words.append((self._clock(), added))

    def finish_utterance(self) -> None:
        self._finished_words += len(self._current.split())
        self._finished_fillers += count_fillers(self._current)
        self._current = ""

    # ── Outputs ─────────────────────────────────────────────────────────

    @property
    def total_words(self) -> int:
        return self._finished_words + len(self._current.split())

    @property
    def total_fillers(self) -> int:
        return self._finished_fillers + count_fillers(self._current)

    @property
    def words_per_minute(self) -> int:
        """Current pace, or the last measured one during a pause. 0 = unknown."""
        cutoff = self._clock() - _WINDOW_S
        for events in (self._words, self._voiced):
            while events and events[0][0] < cutoff:
                events.popleft()

        words = sum(count for _, count in self._words)
        speaking_s = sum(duration for _, duration in self._voiced)
        if speaking_s < 1.0:
            # Very quiet microphone: fall back to the rhythm of the transcript.
            times = [at for at, _ in self._words]
            speaking_s = sum(min(b - a, 1.5) for a, b in pairwise(times))
        if words >= _MIN_WORDS and speaking_s >= _MIN_SPEAKING_S:
            self._wpm = min(300, round(words / speaking_s * 60))
        return self._wpm
