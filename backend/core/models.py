"""
SpeakAI — Data Models

Dataclasses for everything that crosses the WebSocket. Every model carries a
`source`, so the UI (and a reader of the logs) can tell measured data from
simulated data.
"""

from __future__ import annotations

import time
from dataclasses import asdict, dataclass, field
from typing import Any


class _Serialisable:
    def to_dict(self) -> dict[str, Any]:
        return asdict(self)  # type: ignore[call-overload]


@dataclass
class SpeakingMetrics(_Serialisable):
    """
    One reading of the speaker. Visual scores are 0–100.

    A score of 0 is ambiguous on its own (looking away vs. not in frame), so
    `face_detected` and `pose_detected` say whether the scores mean anything.

    source: "mediapipe" | "audio_only" | "simulated"
    """

    eye_contact: float = 0.0
    head_stability: float = 0.0
    posture_score: float = 0.0
    facial_engagement: float = 0.0
    attention_intensity: float = 0.0
    filler_words: int = 0
    words_per_minute: int = 0
    face_detected: bool = False
    pose_detected: bool = False
    timestamp: float = field(default_factory=time.time)
    source: str = "mediapipe"


@dataclass
class CoachingFeedback(_Serialisable):
    id: int
    severity: str  # "info" | "warning"
    headline: str
    explanation: str
    tip: str
    timestamp: float = field(default_factory=time.time)


@dataclass
class ChatMessage(_Serialisable):
    id: str
    role: str  # "user" | "assistant"
    content: str
    timestamp: float = field(default_factory=time.time)
    source: str = "text"  # "text" | "voice" | "demo"


@dataclass
class TranscriptEntry(_Serialisable):
    speaker: str  # "user" | "agent"
    text: str
    timestamp: float = field(default_factory=time.time)
    is_final: bool = True


@dataclass
class ConversationState(_Serialisable):
    is_user_speaking: bool = False
    is_agent_speaking: bool = False
    turn_count: int = 0
