from backend.core.health import SessionPolicy
from backend.core.models import SpeakingMetrics
from backend.core.state_machine import SessionMode, SessionState, SessionStateMachine
from backend.processing.coaching import SCENARIOS, build_instructions, describe_metrics
from backend.processing.conversation import ConversationManager
from backend.processing.feedback import FeedbackEngine
from backend.processing.speech import SpeechTracker

from .test_speech import Clock

GOOD = dict(
    eye_contact=95, posture_score=95, head_stability=95, facial_engagement=60,
    words_per_minute=135, face_detected=True, pose_detected=True,
)


# ── Feedback ────────────────────────────────────────────────────────────────

def cards_for(seconds, **overrides):
    clock, cards = Clock(), []
    engine = FeedbackEngine(clock)
    for _ in range(int(seconds * 5)):
        clock.now += 0.2
        card = engine.evaluate(SpeakingMetrics(**{**GOOD, **overrides}))
        if card:
            cards.append(card)
    return cards


def test_one_bad_moment_is_not_a_trend():
    assert cards_for(1, eye_contact=10) == []


def test_same_card_is_not_repeated_back_to_back():
    cards = cards_for(20, eye_contact=10)
    assert [c.headline for c in cards] == ["Low eye contact"]
    assert "10%" in cards[0].explanation


def test_out_of_frame_is_not_called_bad_eye_contact():
    cards = cards_for(5, eye_contact=0, posture_score=0, face_detected=False, pose_detected=False)
    assert [c.headline for c in cards] == ["Out of frame"]


def test_microphone_only_session_gets_no_visual_advice():
    cards = cards_for(
        30, eye_contact=0, posture_score=0, face_detected=False, pose_detected=False,
        words_per_minute=190, source="audio_only",
    )
    assert {c.headline for c in cards} == {"Speaking too fast"}


# ── What the coach is told ──────────────────────────────────────────────────

def test_metrics_tool_names_what_it_cannot_measure():
    metrics = SpeakingMetrics(words_per_minute=120, filler_words=2).to_dict()
    result = describe_metrics(metrics, {"video": False, "audio": True, "model": True})
    assert result["words_per_minute"] == 120
    assert "eye_contact_percent" not in result
    assert "posture" in result["not_measured"]


def test_every_scenario_builds_instructions():
    for scenario in SCENARIOS:
        assert scenario in build_instructions(scenario, interruptions=True)
    assert "Do not volunteer" in build_instructions("Free Practice", interruptions=False)


# ── Session policy ──────────────────────────────────────────────────────────

def test_policy_follows_the_data_that_actually_arrives():
    clock = Clock()
    policy = SessionPolicy(clock=clock)
    assert policy.mode() is SessionMode.UNAVAILABLE
    policy.report_model(True)
    assert policy.recommended_state(SessionState.READY) is SessionState.READY
    policy.report_audio()
    assert policy.mode() is SessionMode.AUDIO_ONLY
    assert policy.recommended_state(SessionState.READY) is SessionState.DEGRADED
    policy.report_frame()
    assert policy.mode() is SessionMode.MULTIMODAL
    assert policy.recommended_state(SessionState.DEGRADED) is SessionState.ACTIVE
    clock.now += 60  # everything goes quiet
    assert policy.mode() is SessionMode.UNAVAILABLE
    assert policy.recommended_state(SessionState.ACTIVE) is SessionState.DEGRADED


def test_state_machine_rejects_illegal_jumps():
    machine = SessionStateMachine()
    try:
        machine.transition(SessionState.ACTIVE)
    except ValueError:
        pass
    else:
        raise AssertionError("INIT → ACTIVE must not be allowed")
    assert machine.state is SessionState.INIT


# ── Conversation ────────────────────────────────────────────────────────────

class Room:
    """A conversation with everything it emits recorded."""

    def __init__(self, interruptions=True):
        self.clock, self.chat, self.transcript, self.asked = Clock(), [], [], []

        async def ask(prompt, interrupt):
            self.asked.append((prompt, interrupt))

        async def ignore(_):
            pass

        async def chat(message):
            self.chat.append((message.role, message.content))

        async def transcript(entry):
            self.transcript.append((entry.speaker, entry.text))

        self.speech = SpeechTracker(self.clock)
        self.manager = ConversationManager(
            speech=self.speech, ask_agent=ask, on_chat=chat, on_transcript=transcript,
            on_state=ignore, interruptions=interruptions, clock=self.clock,
        )


async def test_word_pieces_become_whole_utterances_in_order():
    room = Room()
    for piece in ("Hel", "lo ", "coach"):
        await room.manager.add_user_text(piece)
    for piece in ("Hi", " there."):
        await room.manager.add_agent_text(piece)
    await room.manager.set_speaking("agent", False)
    assert room.transcript == [("user", "Hello coach"), ("agent", "Hi there.")]
    assert room.chat == [("user", "Hello coach"), ("assistant", "Hi there.")]
    assert room.manager.state.turn_count == 1


async def test_unfinished_utterance_is_closed_after_a_gap():
    room = Room()
    await room.manager.add_user_text("And then we")
    await room.manager.tick()
    assert room.transcript == []
    room.clock.now += 3
    await room.manager.tick()
    assert room.transcript == [("user", "And then we")]


async def test_nudge_waits_for_silence_and_cools_down():
    room = Room()
    room.clock.now += 60
    await room.manager.tick()
    assert room.asked == []  # nobody has spoken yet
    await room.manager.add_user_text("Hello")
    for _ in range(25):
        room.clock.now += 1
        await room.manager.tick()
    assert len(room.asked) == 1
    assert room.asked[0][1] is False  # never talks over anyone


async def test_no_nudges_when_interruptions_are_off():
    room = Room(interruptions=False)
    await room.manager.add_user_text("Hello")
    for _ in range(120):
        room.clock.now += 1
        await room.manager.tick()
    assert room.asked == []


async def test_typed_message_is_shown_and_sent_to_the_agent():
    room = Room()
    await room.manager.send_text("How am I doing?")
    assert room.chat == [("user", "How am I doing?")]
    assert room.asked == [("How am I doing?", True)]
