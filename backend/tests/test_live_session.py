"""
The live session, end to end, against the real Vision Agents SDK.

Only the two network edges are fake: the Stream call and the Gemini socket.
Everything between them is real, including the SDK's agent, inference flow,
video forwarding and function calling. If an SDK upgrade breaks us, it breaks here.
"""

import asyncio
import time
from contextlib import asynccontextmanager
from types import SimpleNamespace

import numpy as np
import pytest
from aiortc import VideoStreamTrack
from av import VideoFrame
from fastapi.testclient import TestClient
from getstream.video.rtc import AudioStreamTrack
from getstream.video.rtc.track_util import AudioFormat, PcmData
from google.genai.types import LiveConnectConfig, LiveServerMessage
from vision_agents.core.agents.conversation import InMemoryConversation
from vision_agents.core.edge import EdgeTransport
from vision_agents.core.edge.events import (
    AudioReceivedEvent,
    CallEndedEvent,
    TrackAddedEvent,
    TrackRemovedEvent,
)
from vision_agents.core.edge.types import Connection, Participant, TrackType

from backend import server
from backend.core.config import LiveConfig, live_cfg
from backend.services.ai_service import AIService

from .person import draw_person
from .test_server import KEYS, receive_until

SPEAKER = Participant(original=None, user_id="user-1", id="user-1")


# ── The fake network ────────────────────────────────────────────────────────

class Camera(VideoStreamTrack):
    def __init__(self):
        super().__init__()
        self._image = draw_person()

    async def recv(self):
        pts, time_base = await self.next_timestamp()
        frame = VideoFrame.from_ndarray(self._image, format="rgb24")
        frame.pts, frame.time_base = pts, time_base
        return frame


class FakeConnection(Connection):
    async def close(self):
        pass

    async def wait_for_participant(self, timeout=None):
        pass

    def idle_since(self):
        return 0.0


class FakeEdge(EdgeTransport):
    def __init__(self, join_error=None):
        super().__init__()
        self.join_error = join_error
        self.agent_user = None
        self.published = None
        self.call = None

    async def authenticate(self, user):
        self.agent_user = user

    async def create_call(self, call_id, **kwargs):
        self.call = SimpleNamespace(id=call_id)
        return self.call

    def create_audio_track(self):
        return AudioStreamTrack(sample_rate=48000, channels=2)

    def open_demo(self, *args, **kwargs):
        pass

    async def join(self, agent, call, **kwargs):
        if self.join_error:
            raise self.join_error
        return FakeConnection()

    async def publish_tracks(self, audio_track, video_track):
        self.published = (audio_track, video_track)

    async def create_conversation(self, call, user, instructions):
        return InMemoryConversation(instructions, [])

    def add_track_subscriber(self, track_id):
        return Camera()

    async def send_custom_event(self, data):
        pass


class FakeGemini:
    """Stands in for `genai.Client`. Records what we send; plays back a script."""

    def __init__(self):
        self.model = self.config = None
        self.texts, self.frames, self.audio, self.tool_results = [], 0, 0, []
        self._incoming = asyncio.Queue()
        self.aio = SimpleNamespace(live=SimpleNamespace(connect=self._connect))

    @asynccontextmanager
    async def _connect(self, *, model, config):
        LiveConnectConfig.model_validate(config)  # the real client would reject bad settings here
        self.model, self.config = model, config
        yield self

    async def send_realtime_input(self, *, text=None, audio=None, video=None):
        if text is not None:
            self.texts.append(text)
        self.audio += audio is not None
        self.frames += video is not None

    async def send_tool_response(self, *, function_responses):
        self.tool_results += function_responses

    async def receive(self):
        yield await self._incoming.get()

    def play(self, **server_content):
        self._incoming.put_nowait(
            LiveServerMessage.model_validate({"server_content": server_content})
        )

    def hears(self, text):
        self.play(input_transcription={"text": text})

    def says(self, *pieces):
        silence = b"\0\0" * 2400
        self.play(model_turn={"parts": [{"inline_data": {"data": silence, "mime_type": "audio/pcm"}}]})
        for piece in pieces:
            self.play(output_transcription={"text": piece})
        self.play(turn_complete=True)

    def calls_tool(self, name):
        self._incoming.put_nowait(LiveServerMessage.model_validate(
            {"tool_call": {"function_calls": [{"id": "1", "name": name, "args": {}}]}}
        ))


class Stage:
    """A session on the fake network, with everything it emits recorded."""

    def __init__(self, join_error=None, **options):
        self.edge, self.gemini = FakeEdge(join_error), FakeGemini()
        self.metrics, self.statuses, self.chat, self.transcript, self.ended = [], [], [], [], []

        def record(into, convert=lambda item: item):
            async def emit(item):
                into.append(convert(item))
            return emit

        self.service = AIService(
            "abc123",
            on_metrics=record(self.metrics),
            on_feedback=record([]),
            on_status=record(self.statuses),
            on_chat=record(self.chat, lambda m: (m.role, m.content)),
            on_transcript=record(self.transcript, lambda t: (t.speaker, t.text)),
            on_conversation_state=record([]),
            on_ended=record(self.ended),
            edge=self.edge,
            gemini_client=self.gemini,
            **options,
        )

    def camera_on(self):
        self.edge.events.send(
            TrackAddedEvent(track_id="cam", track_type=TrackType.VIDEO, participant=SPEAKER)
        )

    def camera_off(self):
        self.edge.events.send(
            TrackRemovedEvent(track_id="cam", track_type=TrackType.VIDEO, participant=SPEAKER)
        )

    def speak(self, seconds=0.5):
        t = np.arange(int(48000 * 0.02)) / 48000
        tone = (np.sin(2 * np.pi * 200 * t) * 6000).astype(np.int16)
        for _ in range(int(seconds / 0.02)):
            self.edge.events.send(AudioReceivedEvent(
                participant=SPEAKER,
                pcm_data=PcmData(samples=tone, sample_rate=48000, format=AudioFormat.S16, channels=1),
            ))


@pytest.fixture
async def stage():
    stage = Stage(scenario="Job Interview")
    await stage.service.start("room-1")
    yield stage
    await stage.service.stop()


async def eventually(condition, timeout=10):
    deadline = time.monotonic() + timeout
    while not condition():
        assert time.monotonic() < deadline, "condition was never met"
        await asyncio.sleep(0.02)


# ── Tests ───────────────────────────────────────────────────────────────────

async def test_agent_joins_with_the_right_setup(stage):
    assert stage.edge.agent_user.id == "speakai-coach-abc123"
    audio, video = stage.edge.published
    assert audio is not None and video is not None
    assert stage.gemini.model == live_cfg.gemini_model
    assert "Job Interview" in stage.gemini.config["system_instruction"]
    vad = stage.gemini.config["realtime_input_config"]["automatic_activity_detection"]
    assert vad["silence_duration_ms"] >= 1000  # doesn't cut in at every breath
    assert len(stage.gemini.texts) == 1  # the greeting, once


async def test_camera_and_microphone_produce_real_metrics(stage):
    stage.camera_on()
    stage.speak()
    await eventually(lambda: any(m.face_detected for m in stage.metrics))
    await eventually(lambda: stage.statuses and stage.statuses[-1]["session_mode"] == "multimodal")
    reading = stage.metrics[-1]
    assert reading.source == "mediapipe"
    assert reading.eye_contact > 80 and reading.posture_score > 80
    assert stage.statuses[-1]["session_state"] == "active"
    assert stage.gemini.frames > 0 and stage.gemini.audio > 0  # Gemini sees and hears too


async def test_speaker_sees_the_annotated_video(stage):
    stage.camera_on()
    await eventually(lambda: stage.service._processor.frames_processed >= 2)
    _, video = stage.edge.published
    frame = (await video.recv()).to_ndarray(format="rgb24")
    assert np.abs(frame.astype(int) - draw_person().astype(int)).max() > 100


async def test_voice_only_session_reports_no_visual_scores(stage):
    stage.speak()
    await eventually(lambda: stage.metrics)
    assert stage.metrics[-1].source == "audio_only"
    assert stage.metrics[-1].eye_contact == 0 and not stage.metrics[-1].face_detected
    await eventually(lambda: stage.statuses[-1]["session_mode"] == "audio_only")


async def test_conversation_is_transcribed_in_order(stage):
    stage.speak()
    await eventually(lambda: stage.gemini.audio > 0)
    for piece in ("Um, my name ", "is Asha and, uh, ", "I build robots."):
        stage.gemini.hears(piece)
    stage.gemini.says("Nice opening. ", "Drop the um.")
    expected = [
        ("user", "Um, my name is Asha and, uh, I build robots."),
        ("agent", "Nice opening. Drop the um."),
    ]
    await eventually(lambda: stage.transcript == expected)
    assert stage.chat == [("user", expected[0][1]), ("assistant", expected[1][1])]
    stage.speak()
    await eventually(lambda: stage.metrics and stage.metrics[-1].filler_words == 2)


async def test_typed_message_reaches_gemini(stage):
    await stage.service.send_chat("How is my pace?")
    assert stage.gemini.texts[-1] == "How is my pace?"
    assert stage.chat == [("user", "How is my pace?")]


async def test_gemini_can_read_the_measurements(stage):
    stage.camera_on()
    await eventually(lambda: any(m.face_detected for m in stage.metrics))
    stage.gemini.calls_tool("get_speaking_metrics")
    await eventually(lambda: stage.gemini.tool_results)
    assert "eye_contact_percent" in str(stage.gemini.tool_results[0].response)


async def test_camera_can_be_turned_off_and_on_again(stage):
    stage.camera_on()
    await eventually(lambda: stage.service._processor.frames_processed > 0)
    stage.camera_off()
    await asyncio.sleep(0.5)
    before = stage.service._processor.frames_processed
    await asyncio.sleep(0.5)
    assert stage.service._processor.frames_processed == before
    stage.camera_on()
    await eventually(lambda: stage.service._processor.frames_processed > before)


async def test_call_ending_is_reported(stage):
    stage.edge.events.send(CallEndedEvent(call=stage.edge.call))
    await eventually(lambda: stage.ended == ["The call has ended."])


async def test_stopping_is_clean_and_repeatable(stage):
    stage.camera_on()
    await eventually(lambda: stage.service._processor.frames_processed > 0)
    first = await stage.service.stop()
    await stage.service.stop()
    assert first["frames_processed"] > 0
    assert stage.ended == []  # we left on purpose
    with pytest.raises(RuntimeError):
        await stage.service.send_chat("anyone there?")


async def test_failed_join_raises_the_real_reason():
    stage = Stage(join_error=ConnectionError("stream says no"))
    with pytest.raises(ConnectionError, match="stream says no"):
        await stage.service.start("room-1")
    await stage.service.stop()


async def test_session_can_be_cancelled_while_joining():
    stage = Stage()

    async def hang(agent, call, **kwargs):
        await asyncio.sleep(60)

    stage.edge.join = hang
    starting = asyncio.create_task(stage.service.start("room-1"))
    await asyncio.sleep(0.3)
    starting.cancel()
    await asyncio.gather(starting, return_exceptions=True)
    await asyncio.wait_for(stage.service.stop(), timeout=20)
    leftovers = [t.get_name() for t in asyncio.all_tasks() if "abc123" in t.get_name()]
    assert leftovers == []


def test_whole_live_session_over_the_websocket(monkeypatch):
    """What the browser does, from start_session to session_stopped."""
    gemini = FakeGemini()

    class Session(AIService):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs, edge=FakeEdge(), gemini_client=gemini)

    monkeypatch.setattr(server, "live_cfg", LiveConfig(**KEYS))
    monkeypatch.setattr(server, "AIService", Session)

    with TestClient(server.app) as client, client.websocket_connect("/ws/metrics") as ws:
        ws.send_json({
            "type": "start_session", "call_id": "room-1",
            "scenario": "Startup Pitch", "interruptions": False,
        })
        receive_until(ws, "session_starting")
        started, _ = receive_until(ws, "session_started", "session_failed")
        assert started["type"] == "session_started", started
        assert started["data"]["scenario"] == "Startup Pitch"
        assert "Do not volunteer" in gemini.config["system_instruction"]

        status, _ = receive_until(ws, "system_status")
        assert status["data"]["health"] == {"video": False, "audio": False, "model": True}

        ws.send_json({"type": "send_message", "text": "Ready?"})
        shown, _ = receive_until(ws, "chat")
        assert shown["data"]["content"] == "Ready?"

        ws.send_json({"type": "stop_session"})
        receive_until(ws, "session_stopped")
        assert client.get("/sessions").json() == []
