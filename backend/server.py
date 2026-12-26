"""
SpeakAI — FastAPI Server

    GET  /health          what this server can do right now
    GET  /token           short-lived Stream Video token for the browser
    GET  /sessions        running sessions
    POST /analyze-video   score an uploaded video
    WS   /ws/metrics      one coaching session per connection

WebSocket, client → server:
    start_session  { call_id, scenario?, interruptions? }
    start_demo
    stop_session
    send_message   { text }
    ping

WebSocket, server → client. Payloads are always under "data":
    session_starting, session_started, session_stopped, session_failed
    demo_started, metrics, feedback, chat, transcript, conversation_state
    system_status, error, pong
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import re
import tempfile
import time
import uuid
from contextlib import asynccontextmanager
from typing import Any

import jwt
from fastapi import FastAPI, File, HTTPException, Query, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from .core.config import MAX_UPLOAD_BYTES, live_cfg, server_cfg
from .processing.coaching import DEFAULT_SCENARIO, SCENARIOS
from .processing.video_analysis import VideoAnalysisError, analyze_video
from .services.ai_service import AIService
from .services.demo_service import DemoService
from .services.registry import SessionRegistry

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
)
logger = logging.getLogger("speakai")

VERSION = "5.0.0"
TOKEN_LIFETIME_S = 3600
AGENT_ID_PREFIX = "speakai-coach-"
MAX_MESSAGE_CHARS = 2000

_ID = re.compile(r"[A-Za-z0-9_-]{1,64}")

registry = SessionRegistry()
# MediaPipe is CPU-bound; more than two uploads at once only makes all of them slower.
_analysis_slots = asyncio.Semaphore(2)


@asynccontextmanager
async def lifespan(_: FastAPI):
    if live_cfg.available:
        logger.info("Live coaching ready (model: %s)", live_cfg.gemini_model)
    else:
        logger.info(
            "Live coaching off, missing %s. Demo mode and uploads still work.",
            ", ".join(live_cfg.missing_keys),
        )
    yield
    await registry.stop_all()


app = FastAPI(
    title="SpeakAI",
    version=VERSION,
    description="Real-time AI public speaking coach",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(server_cfg.cors_origins),
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# REST
# ---------------------------------------------------------------------------

@app.get("/health")
async def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "version": VERSION,
        "live_available": live_cfg.available,
        "missing_keys": live_cfg.missing_keys,
        "active_sessions": len(registry.all()),
    }


@app.get("/token")
async def token(user_id: str = Query(pattern=f"^{_ID.pattern}$")) -> dict[str, str]:
    if not (live_cfg.stream_api_key and live_cfg.stream_api_secret):
        raise HTTPException(503, "Stream isn't configured. Add STREAM_API_KEY and STREAM_API_SECRET to .env.")
    if user_id.startswith(AGENT_ID_PREFIX):
        raise HTTPException(403, "That user ID is reserved for the coach.")
    now = int(time.time())
    claims = {
        "user_id": user_id,
        "iat": now - 10,  # Stream rejects tokens "from the future" if clocks drift
        "exp": now + TOKEN_LIFETIME_S,
    }
    return {
        "api_key": live_cfg.stream_api_key,
        "token": jwt.encode(claims, live_cfg.stream_api_secret, algorithm="HS256"),
        "user_id": user_id,
    }


@app.get("/sessions")
async def sessions() -> list[dict[str, Any]]:
    return [{**s.status(), "active": s.is_active} for s in registry.all()]


@app.post("/analyze-video")
async def analyze_upload(file: UploadFile = File()) -> dict[str, Any]:
    if not (file.content_type or "").startswith("video/"):
        raise HTTPException(415, "Please upload a video file.")
    if file.size is not None and file.size > MAX_UPLOAD_BYTES:
        raise HTTPException(413, f"Videos can be up to {MAX_UPLOAD_BYTES // 1024**2} MB.")

    # A real path, because PyAV needs to seek and Windows can't reopen a
    # NamedTemporaryFile that is still open.
    fd, path = tempfile.mkstemp(suffix=".video")
    try:
        with os.fdopen(fd, "wb") as out:
            while chunk := await file.read(1024 * 1024):
                out.write(chunk)
        async with _analysis_slots:
            return await asyncio.to_thread(analyze_video, path)
    except VideoAnalysisError as exc:
        raise HTTPException(422, str(exc)) from exc
    finally:
        os.unlink(path)


# ---------------------------------------------------------------------------
# WebSocket
# ---------------------------------------------------------------------------

class Connection:
    """One browser tab. Holds at most one session, live or demo."""

    def __init__(self, ws: WebSocket) -> None:
        self._ws = ws
        self._session: Any | None = None
        self._starting: asyncio.Task[None] | None = None

    async def send(self, kind: str, data: dict[str, Any] | None = None) -> None:
        try:
            await self._ws.send_text(json.dumps({"type": kind, "data": data or {}}))
        except (WebSocketDisconnect, RuntimeError):
            pass  # the tab is gone; close() is about to clean up

    async def error(self, message: str) -> None:
        await self.send("error", {"message": message})

    def _emitters(self) -> dict[str, Any]:
        def model(kind: str):
            async def emit(item: Any) -> None:
                await self.send(kind, item.to_dict())
            return emit

        async def status(data: dict[str, Any]) -> None:
            await self.send("system_status", data)

        return {
            "on_metrics": model("metrics"),
            "on_feedback": model("feedback"),
            "on_chat": model("chat"),
            "on_transcript": model("transcript"),
            "on_conversation_state": model("conversation_state"),
            "on_status": status,
        }

    # ── Messages ────────────────────────────────────────────────────────

    async def handle(self, message: dict[str, Any]) -> None:
        kind = message.get("type")
        if kind == "ping":
            await self.send("pong")
        elif kind == "start_session":
            await self._start_live(message)
        elif kind == "start_demo":
            await self._start_demo()
        elif kind == "stop_session":
            summary = await self._stop()
            await self.send("session_stopped", summary)
        elif kind == "send_message":
            await self._send_message(message)
        else:
            await self.error("Unknown message type.")

    async def _start_live(self, message: dict[str, Any]) -> None:
        if self._session is not None:
            await self.error("A session is already running.")
            return
        if not live_cfg.available:
            await self.send("session_failed", {
                "message": f"Live coaching isn't set up. Add {', '.join(live_cfg.missing_keys)} to .env."
            })
            return
        call_id = message.get("call_id")
        if not isinstance(call_id, str) or not _ID.fullmatch(call_id):
            await self.send("session_failed", {
                "message": "Call IDs can use letters, numbers, dashes and underscores (64 at most)."
            })
            return
        scenario = message.get("scenario")

        session = AIService(
            uuid.uuid4().hex[:12],
            **self._emitters(),
            on_ended=self._session_ended,
            scenario=scenario if scenario in SCENARIOS else DEFAULT_SCENARIO,
            interruptions=message.get("interruptions") is not False,
        )
        self._session = session
        registry.add(session)
        await self.send("session_starting", {"session_id": session.session_id})
        # Joining takes seconds; stay responsive to stop_session meanwhile.
        self._starting = asyncio.create_task(self._join(session, call_id))

    async def _join(self, session: AIService, call_id: str) -> None:
        try:
            info = await session.start(call_id)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.exception("[%s] Couldn't start", session.session_id)
            self._session = None
            await registry.stop(session.session_id)
            detail = str(exc).strip().splitlines()[0][:200] if str(exc).strip() else type(exc).__name__
            await self.send("session_failed", {"message": f"The coach couldn't join: {detail}"})
        else:
            await self.send("session_started", info)

    async def _start_demo(self) -> None:
        if self._session is not None:
            await self.error("A session is already running.")
            return
        session = DemoService(uuid.uuid4().hex[:12], **self._emitters())
        self._session = session
        registry.add(session)
        await self.send("demo_started", await session.start())

    async def _send_message(self, message: dict[str, Any]) -> None:
        text = message.get("text")
        text = text.strip()[:MAX_MESSAGE_CHARS] if isinstance(text, str) else ""
        if not text:
            return
        if self._session is None or not self._session.is_active:
            await self.error("Start a session first.")
            return
        try:
            await self._session.send_chat(text)
        except Exception:
            logger.exception("[%s] Chat failed", self._session.session_id)
            await self.error("Your message couldn't be delivered to the coach.")

    # ── Endings ─────────────────────────────────────────────────────────

    async def _session_ended(self, reason: str) -> None:
        """The session ended on its own. Runs apart from the session's own tasks."""
        session = self._session
        if session is None:
            return
        self._session = None

        async def finish() -> None:
            summary = await registry.stop(session.session_id)
            await self.send("session_stopped", {**(summary or {}), "reason": reason})

        task = asyncio.create_task(finish())
        _background.add(task)
        task.add_done_callback(_background.discard)

    async def _stop(self) -> dict[str, Any]:
        session, self._session = self._session, None
        if self._starting is not None and not self._starting.done():
            self._starting.cancel()
            await asyncio.gather(self._starting, return_exceptions=True)
        self._starting = None
        if session is None:
            return {}
        return await registry.stop(session.session_id) or {}

    async def close(self) -> None:
        await self._stop()


_background: set[asyncio.Task[None]] = set()


@app.websocket("/ws/metrics")
async def metrics_socket(ws: WebSocket) -> None:
    # Browsers don't apply CORS to WebSockets, so check the origin by hand.
    origin = ws.headers.get("origin")
    if origin and origin.rstrip("/") not in server_cfg.cors_origins:
        await ws.close(code=1008, reason="Origin not allowed")
        return

    await ws.accept()
    connection = Connection(ws)
    try:
        while True:
            try:
                message = json.loads(await ws.receive_text())
            except json.JSONDecodeError:
                await connection.error("Messages must be JSON.")
                continue
            if isinstance(message, dict):
                await connection.handle(message)
    except WebSocketDisconnect:
        pass
    except Exception:
        logger.exception("WebSocket failed")
    finally:
        await connection.close()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host=server_cfg.host, port=server_cfg.port)
