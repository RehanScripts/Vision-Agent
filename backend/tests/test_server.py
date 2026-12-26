import jwt
import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from backend import server
from backend.core.config import LiveConfig

from .person import draw_person, write_video

KEYS = dict(stream_api_key="key", stream_api_secret="s" * 32, gemini_api_key="gem")
NO_KEYS = dict(stream_api_key="", stream_api_secret="", gemini_api_key="")


@pytest.fixture(autouse=True)
def no_keys(monkeypatch):
    """Tests must behave the same whether or not the developer has a .env."""
    monkeypatch.setattr(server, "live_cfg", LiveConfig(**NO_KEYS))


@pytest.fixture
def with_keys(monkeypatch):
    monkeypatch.setattr(server, "live_cfg", LiveConfig(**KEYS))


@pytest.fixture
def client():
    with TestClient(server.app) as client:
        yield client


def receive_until(ws, *kinds, limit=200):
    seen = []
    for _ in range(limit):
        message = ws.receive_json()
        seen.append(message)
        if message["type"] in kinds:
            return message, seen
    raise AssertionError(f"never received {kinds}: {[m['type'] for m in seen]}")


# ── REST ────────────────────────────────────────────────────────────────────

def test_health_lists_missing_keys(client):
    body = client.get("/health").json()
    assert body["status"] == "ok"
    assert body["live_available"] is False
    assert body["missing_keys"] == ["STREAM_API_KEY", "STREAM_API_SECRET", "GEMINI_API_KEY"]


def test_token_needs_keys(client):
    assert client.get("/token", params={"user_id": "user-1"}).status_code == 503


def test_token_is_signed_for_the_user(client, with_keys):
    body = client.get("/token", params={"user_id": "user-1"}).json()
    claims = jwt.decode(body["token"], KEYS["stream_api_secret"], algorithms=["HS256"])
    assert claims["user_id"] == "user-1"
    assert claims["exp"] > claims["iat"]


@pytest.mark.parametrize("user_id, status", [
    ("speakai-coach-abc", 403),  # can't impersonate the coach
    ("../admin", 422),
    ("", 422),
])
def test_token_refuses_bad_ids(client, with_keys, user_id, status):
    assert client.get("/token", params={"user_id": user_id}).status_code == status


def test_upload_is_scored(client, tmp_path):
    path = write_video(tmp_path / "talk.mp4", [draw_person()] * 10)
    with path.open("rb") as video:
        response = client.post("/analyze-video", files={"file": ("talk.mp4", video, "video/mp4")})
    assert response.status_code == 200
    assert response.json()["metrics"]["eye_contact"] > 90


@pytest.mark.parametrize("content, kind, status", [
    (b"hello", "text/plain", 415),
    (b"not really a video", "video/mp4", 422),
])
def test_bad_uploads_are_refused(client, content, kind, status):
    response = client.post("/analyze-video", files={"file": ("x", content, kind)})
    assert response.status_code == status
    assert response.json()["detail"]


def test_oversized_upload_is_refused(client, monkeypatch):
    monkeypatch.setattr(server, "MAX_UPLOAD_BYTES", 10)
    response = client.post("/analyze-video", files={"file": ("x.mp4", b"x" * 11, "video/mp4")})
    assert response.status_code == 413


# ── WebSocket ───────────────────────────────────────────────────────────────

def test_demo_streams_everything_and_stops(client):
    with client.websocket_connect("/ws/metrics") as ws:
        ws.send_json({"type": "start_demo"})
        receive_until(ws, "demo_started")
        metrics, _ = receive_until(ws, "metrics")
        assert metrics["data"]["source"] == "simulated"
        line, _ = receive_until(ws, "transcript")
        assert line["data"]["speaker"] == "agent"

        ws.send_json({"type": "send_message", "text": "hello"})
        reply, seen = receive_until(ws, "chat")
        while reply["data"]["source"] != "demo":
            reply, _ = receive_until(ws, "chat")
        assert "demo" in reply["data"]["content"]

        ws.send_json({"type": "stop_session"})
        stopped, _ = receive_until(ws, "session_stopped")
        assert stopped["data"]["duration_seconds"] > 0

        ws.send_json({"type": "start_demo"})  # and it can start again
        receive_until(ws, "demo_started")
    assert server.registry.all() == []  # closing the tab cleans up


def test_second_session_on_one_connection_is_refused(client):
    with client.websocket_connect("/ws/metrics") as ws:
        ws.send_json({"type": "start_demo"})
        receive_until(ws, "demo_started")
        ws.send_json({"type": "start_demo"})
        error, _ = receive_until(ws, "error")
        assert "already running" in error["data"]["message"]


def test_live_without_keys_says_which_are_missing(client):
    with client.websocket_connect("/ws/metrics") as ws:
        ws.send_json({"type": "start_session", "call_id": "room-1"})
        assert "GEMINI_API_KEY" in receive_until(ws, "session_failed")[0]["data"]["message"]


def test_failed_start_frees_the_connection(client, with_keys, monkeypatch):
    """Previously one failed start left the tab stuck on "already active"."""
    async def explode(self, call_id):
        raise RuntimeError("bad key")

    monkeypatch.setattr(server.AIService, "start", explode)
    with client.websocket_connect("/ws/metrics") as ws:
        ws.send_json({"type": "start_session", "call_id": "room-1"})
        failed, _ = receive_until(ws, "session_failed")
        assert "bad key" in failed["data"]["message"]
        ws.send_json({"type": "start_demo"})
        receive_until(ws, "demo_started")


def test_junk_messages_do_not_break_the_connection(client):
    with client.websocket_connect("/ws/metrics") as ws:
        for junk in ("not json", "[]", "null", '{"type": "nope"}', '{"type": "send_message", "text": 5}'):
            ws.send_text(junk)
        ws.send_json({"type": "ping"})
        receive_until(ws, "pong")


def test_other_websites_cannot_connect(client):
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect("/ws/metrics", headers={"origin": "https://evil.example"}):
            pass
