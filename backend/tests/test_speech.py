import pytest

from backend.processing.speech import SpeechTracker, count_fillers


class Clock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


@pytest.mark.parametrize("text, expected", [
    ("Um, so uh I think, you know, it works", 3),
    ("Ummm, hmm, basically yes", 3),
    ("It was, like, huge", 1),
    ("I like the album and the umbrella", 0),  # real words
    ("So, right, well, actually yes", 0),  # too often legitimate to count
    ("", 0),
])
def test_count_fillers(text, expected):
    assert count_fillers(text) == expected


def talk(tracker, clock, words, wpm, level=0.1):
    """Speak `words` words at `wpm`, delivering audio in 20 ms chunks."""
    for _ in range(words):
        tracker.add_text("word ")
        for _ in range(round(60 / wpm / 0.02)):
            clock.now += 0.02
            tracker.add_audio(level, 0.02)


@pytest.mark.parametrize("wpm", [90, 140, 200])
def test_pace_matches_speech(wpm):
    clock = Clock()
    tracker = SpeechTracker(clock)
    talk(tracker, clock, words=40, wpm=wpm)
    assert tracker.words_per_minute == pytest.approx(wpm, rel=0.08)


def test_pauses_do_not_slow_the_measured_pace():
    clock = Clock()
    tracker = SpeechTracker(clock)
    for _ in range(2):
        talk(tracker, clock, words=20, wpm=140)
        for _ in range(250):  # five seconds of room noise
            clock.now += 0.02
            tracker.add_audio(0.002, 0.02)
    assert tracker.words_per_minute == pytest.approx(140, rel=0.12)


def test_pace_is_unknown_until_there_is_enough_speech():
    clock = Clock()
    tracker = SpeechTracker(clock)
    talk(tracker, clock, words=4, wpm=140)
    assert tracker.words_per_minute == 0


def test_quiet_microphone_falls_back_to_transcript_rhythm():
    clock = Clock()
    tracker = SpeechTracker(clock)
    talk(tracker, clock, words=30, wpm=120, level=0.001)
    assert tracker.words_per_minute == pytest.approx(120, rel=0.1)


def test_words_split_across_pieces_are_counted_once():
    tracker = SpeechTracker()
    for piece in ("Hel", "lo wor", "ld, u", "m, bye"):
        tracker.add_text(piece)
    assert (tracker.total_words, tracker.total_fillers) == (4, 1)
    tracker.finish_utterance()
    assert (tracker.total_words, tracker.total_fillers) == (4, 1)
