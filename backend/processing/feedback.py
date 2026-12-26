"""
SpeakAI — Coaching Feedback

Rule-based feedback cards. Deterministic and local, so they cost nothing and
never compete with the voice agent for the model's attention.
"""

from __future__ import annotations

import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass

from ..core.config import FEEDBACK_COOLDOWN_S, FEEDBACK_REPEAT_COOLDOWN_S
from ..core.models import CoachingFeedback, SpeakingMetrics

EYE_CONTACT_LOW = 50
POSTURE_LOW = 65
STABILITY_LOW = 55
ENGAGEMENT_LOW = 35
WPM_SLOW, WPM_FAST = 100, 170

_SMOOTHING_S = 3.0  # judge a trend, not a single frame


@dataclass(frozen=True)
class _Reading:
    """Metrics averaged over the smoothing window. None = not measurable."""

    eye_contact: float | None
    head_stability: float | None
    engagement: float | None
    posture: float | None
    wpm: int
    video: bool


@dataclass(frozen=True)
class _Rule:
    severity: str
    headline: str
    applies: Callable[[_Reading], bool]
    explain: Callable[[_Reading], str]
    tip: str


# Most important first: only one card is shown at a time.
_RULES = (
    _Rule(
        "warning", "Out of frame",
        lambda r: r.video and r.eye_contact is None,
        lambda r: "The camera can't see your face.",
        "Move into the centre of the shot and check your lighting.",
    ),
    _Rule(
        "warning", "Low eye contact",
        lambda r: r.eye_contact is not None and r.eye_contact < EYE_CONTACT_LOW,
        lambda r: f"Eye contact is at {r.eye_contact:.0f}%.",
        "Look at the camera lens, not at the screen.",
    ),
    _Rule(
        "warning", "Speaking too fast",
        lambda r: r.wpm > WPM_FAST,
        lambda r: f"You're at {r.wpm} words per minute.",
        "Pause for a breath after each key point.",
    ),
    _Rule(
        "warning", "Check your posture",
        lambda r: r.posture is not None and r.posture < POSTURE_LOW,
        lambda r: f"Posture is at {r.posture:.0f}%.",
        "Level your shoulders and lift your head above them.",
    ),
    _Rule(
        "info", "Head movement",
        lambda r: r.head_stability is not None and r.head_stability < STABILITY_LOW,
        lambda r: f"Head stability is at {r.head_stability:.0f}%.",
        "Keep your head still while you make an important point.",
    ),
    _Rule(
        "info", "Speaking slowly",
        lambda r: 0 < r.wpm < WPM_SLOW,
        lambda r: f"You're at {r.wpm} words per minute.",
        "Aim for 120–150 words per minute.",
    ),
    _Rule(
        "info", "Add some expression",
        lambda r: r.engagement is not None and r.engagement < ENGAGEMENT_LOW,
        lambda r: f"Facial engagement is at {r.engagement:.0f}%.",
        "Let your face react to what you're saying.",
    ),
    _Rule(
        "info", "Strong presence",
        lambda r: (r.eye_contact or 0) >= 85 and (r.posture or 0) >= 85,
        lambda r: f"Eye contact {r.eye_contact:.0f}%, posture {r.posture:.0f}%.",
        "Keep doing exactly this.",
    ),
)


class FeedbackEngine:
    def __init__(self, clock: Callable[[], float] = time.time) -> None:
        self._clock = clock
        self._history: deque[tuple[float, SpeakingMetrics]] = deque()
        self._last_any = 0.0
        self._last_shown: dict[str, float] = {}
        self._next_id = 1

    def evaluate(self, metrics: SpeakingMetrics) -> CoachingFeedback | None:
        """Feed every reading in; get a card back when one is due."""
        now = self._clock()
        self._history.append((now, metrics))
        while now - self._history[0][0] > _SMOOTHING_S:
            self._history.popleft()

        if now - self._history[0][0] < _SMOOTHING_S * 0.8:
            return None  # not enough history to call it a trend
        if now - self._last_any < FEEDBACK_COOLDOWN_S:
            return None

        reading = self._reading()
        for rule in _RULES:
            if not rule.applies(reading):
                continue
            if now - self._last_shown.get(rule.headline, 0.0) < FEEDBACK_REPEAT_COOLDOWN_S:
                continue
            self._last_any = self._last_shown[rule.headline] = now
            card = CoachingFeedback(
                id=self._next_id,
                severity=rule.severity,
                headline=rule.headline,
                explanation=rule.explain(reading),
                tip=rule.tip,
                timestamp=now,
            )
            self._next_id += 1
            return card
        return None

    def _reading(self) -> _Reading:
        items = [m for _, m in self._history]
        faces = [m for m in items if m.face_detected]
        poses = [m for m in items if m.pose_detected]
        # Half the window must agree before anything visual is claimed.
        enough = len(items) / 2

        def mean(source: list[SpeakingMetrics], field: str) -> float | None:
            if len(source) < enough:
                return None
            return sum(getattr(m, field) for m in source) / len(source)

        return _Reading(
            eye_contact=mean(faces, "eye_contact"),
            head_stability=mean(faces, "head_stability"),
            engagement=mean(faces, "facial_engagement"),
            posture=mean(poses, "posture_score"),
            wpm=items[-1].words_per_minute,
            video=items[-1].source != "audio_only",
        )
