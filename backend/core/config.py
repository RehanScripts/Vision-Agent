"""
SpeakAI — Configuration

Every environment variable and tunable constant lives here.
Values are read once, at import time, from the process environment or `.env`.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field

import certifi
from dotenv import load_dotenv

os.environ.setdefault("SSL_CERT_FILE", certifi.where())
os.environ.setdefault("REQUESTS_CA_BUNDLE", certifi.where())

load_dotenv()

_DEFAULT_ORIGINS = "http://localhost:3000,http://127.0.0.1:3000"


def _env(name: str, default: str = "") -> str:
    # `.env` templates leave keys blank, so an empty value means "use the default".
    return os.getenv(name, "").strip() or default


@dataclass(frozen=True)
class ServerConfig:
    host: str = field(default_factory=lambda: _env("HOST", "127.0.0.1"))
    port: int = field(default_factory=lambda: int(_env("PORT", "8080")))
    cors_origins: tuple[str, ...] = field(
        default_factory=lambda: tuple(
            origin.strip().rstrip("/")
            for origin in _env("CORS_ORIGINS", _DEFAULT_ORIGINS).split(",")
            if origin.strip()
        )
    )


@dataclass(frozen=True)
class LiveConfig:
    """Everything the live agent needs. Demo mode and uploads need none of it."""

    stream_api_key: str = field(default_factory=lambda: _env("STREAM_API_KEY"))
    stream_api_secret: str = field(default_factory=lambda: _env("STREAM_API_SECRET"))
    gemini_api_key: str = field(default_factory=lambda: _env("GEMINI_API_KEY"))
    # Google retires Live models every few months, so the ID is configurable.
    # https://ai.google.dev/gemini-api/docs/deprecations
    gemini_model: str = field(
        default_factory=lambda: _env("GEMINI_LIVE_MODEL", "gemini-3.8-live")
    )
    # Frames per second sent to Gemini. Local analysis runs at `ANALYSIS_FPS`.
    gemini_fps: int = 1
    temperature: float = 0.6
    join_timeout_s: float = 30.0
    # Leave the call when the agent has been alone in it for this long.
    idle_timeout_s: float = 60.0

    @property
    def missing_keys(self) -> list[str]:
        required = {
            "STREAM_API_KEY": self.stream_api_key,
            "STREAM_API_SECRET": self.stream_api_secret,
            "GEMINI_API_KEY": self.gemini_api_key,
        }
        return [name for name, value in required.items() if not value]

    @property
    def available(self) -> bool:
        return not self.missing_keys


# ── Local analysis ──────────────────────────────────────────────────────────
ANALYSIS_FPS = 5            # MediaPipe passes per second on a live track
METRICS_INTERVAL_S = 0.2    # how often metrics are pushed to the browser
STATUS_INTERVAL_S = 1.0     # how often diagnostics are pushed to the browser

# ── Coaching cadence ────────────────────────────────────────────────────────
FEEDBACK_COOLDOWN_S = 6.0           # minimum gap between any two feedback cards
FEEDBACK_REPEAT_COOLDOWN_S = 25.0   # minimum gap before the same card repeats
NUDGE_SILENCE_S = 12.0              # quiet time before the coach speaks up unasked
NUDGE_COOLDOWN_S = 30.0             # minimum gap between unprompted remarks
TURN_SILENCE_MS = 1500              # pause that ends a turn when interruptions are on
TURN_SILENCE_UNINTERRUPTED_MS = 3000  # ...and when they are off

# ── Uploads ─────────────────────────────────────────────────────────────────
MAX_UPLOAD_BYTES = 200 * 1024 * 1024
UPLOAD_ANALYSIS_FPS = 3
MAX_UPLOAD_DURATION_S = 10 * 60     # only the first ten minutes are analysed


server_cfg = ServerConfig()
live_cfg = LiveConfig()
