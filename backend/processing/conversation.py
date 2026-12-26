"""
SpeakAI — Conversation Manager

Gemini Live handles listening, turn-taking and speaking on its own. This module
does what's left:

  • joins its word-by-word transcript into whole utterances for the UI
  • relays typed messages to the agent
  • nudges the speaker after a long silence, if they allow it

It never touches media and knows nothing about the SDK, which keeps it testable.
"""

from __future__ import annotations

import asyncio
import logging
import time
import uuid
from collections.abc import Awaitable, Callable
from typing import Any

from ..core.config import NUDGE_COOLDOWN_S, NUDGE_SILENCE_S
from ..core.models import ChatMessage, ConversationState, TranscriptEntry
from .coaching import NUDGE_PROMPT
from .speech import SpeechTracker

logger = logging.getLogger("speakai.conversation")

# Close an utterance if no more of it arrives for this long.
_UTTERANCE_GAP_S = 2.5

Emit = Callable[[Any], Awaitable[None]]


class ConversationManager:
    def __init__(
        self,
        *,
        speech: SpeechTracker,
        ask_agent: Callable[[str, bool], Awaitable[None]],
        on_chat: Emit,
        on_transcript: Emit,
        on_state: Emit,
        interruptions: bool = True,
        clock: Callable[[], float] = time.time,
    ) -> None:
        """`ask_agent(prompt, interrupt)` makes the agent reply out loud."""
        self._speech = speech
        self._ask_agent = ask_agent
        self._on_chat = on_chat
        self._on_transcript = on_transcript
        self._on_state = on_state
        self._interruptions = interruptions
        self._clock = clock

        self.state = ConversationState()
        self._pending = {"user": "", "agent": ""}
        self._last_delta = {"user": 0.0, "agent": 0.0}
        self._last_activity = clock()
        self._last_nudge = 0.0

    # ── Transcript ──────────────────────────────────────────────────────

    async def add_user_text(self, delta: str) -> None:
        # A new speaker closes the other side's utterance, so order is preserved.
        await self.finish_utterance("agent")
        self._speech.add_text(delta)
        await self._append("user", delta)

    async def add_agent_text(self, delta: str) -> None:
        await self.finish_utterance("user")
        await self._append("agent", delta)

    async def _append(self, speaker: str, delta: str) -> None:
        self._pending[speaker] += delta
        self._last_delta[speaker] = self._last_activity = self._clock()

    async def finish_utterance(self, speaker: str) -> None:
        text = " ".join(self._pending[speaker].split())
        self._pending[speaker] = ""
        if speaker == "user":
            self._speech.finish_utterance()
        if not text:
            return

        now = self._clock()
        if speaker == "user":
            self.state.turn_count += 1
        await self._on_transcript(TranscriptEntry(speaker=speaker, text=text, timestamp=now))
        await self._on_chat(
            ChatMessage(
                id=uuid.uuid4().hex,
                role="user" if speaker == "user" else "assistant",
                content=text,
                timestamp=now,
                source="voice",
            )
        )
        await self._on_state(self.state)

    # ── Turns ───────────────────────────────────────────────────────────

    async def set_speaking(self, speaker: str, speaking: bool) -> None:
        self._last_activity = self._clock()
        if speaker == "user":
            self.state.is_user_speaking = speaking
        else:
            self.state.is_agent_speaking = speaking
        if not speaking:
            await self.finish_utterance(speaker)
        await self._on_state(self.state)

    # ── Typed chat ──────────────────────────────────────────────────────

    async def send_text(self, text: str) -> None:
        """Show a typed message, then have the agent answer it out loud."""
        now = self._last_activity = self._clock()
        self.state.turn_count += 1
        await self._on_chat(
            ChatMessage(id=uuid.uuid4().hex, role="user", content=text, timestamp=now)
        )
        await self._on_state(self.state)
        await self._ask_agent(text, True)

    # ── Upkeep ──────────────────────────────────────────────────────────

    async def tick(self) -> None:
        """Call about once a second."""
        now = self._clock()
        for speaker in ("user", "agent"):
            if self._pending[speaker] and now - self._last_delta[speaker] > _UTTERANCE_GAP_S:
                await self.finish_utterance(speaker)

        if (
            self._interruptions
            and self._speech.total_words > 0  # they've started; don't pester a silent room
            and not self.state.is_user_speaking
            and not self.state.is_agent_speaking
            and now - self._last_activity >= NUDGE_SILENCE_S
            and now - self._last_nudge >= NUDGE_COOLDOWN_S
        ):
            self._last_nudge = now
            try:
                await self._ask_agent(NUDGE_PROMPT, False)
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.warning("Nudge failed", exc_info=True)
