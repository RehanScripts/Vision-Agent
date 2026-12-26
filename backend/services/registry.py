"""
SpeakAI — Session Registry

Maps session_id → running session, live or demo. Both kinds share the same
small interface: `is_active`, `status()`, `summary()` and `stop()`.
"""

from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger("speakai.registry")


class SessionRegistry:
    def __init__(self) -> None:
        self._sessions: dict[str, Any] = {}

    def add(self, session: Any) -> None:
        self._sessions[session.session_id] = session

    def get(self, session_id: str) -> Any | None:
        return self._sessions.get(session_id)

    def all(self) -> list[Any]:
        return list(self._sessions.values())

    async def stop(self, session_id: str) -> dict[str, Any] | None:
        session = self._sessions.pop(session_id, None)
        return await session.stop() if session else None

    async def stop_all(self) -> None:
        for session_id in list(self._sessions):
            try:
                await self.stop(session_id)
            except Exception:
                logger.exception("[%s] Failed to stop", session_id)
