import numpy as np
import pytest

from backend.processing.frame_analysis import (
    FrameAnalyzer,
    draw_overlay,
    score_eye_contact,
    score_head_stability,
    score_posture,
)

from .person import draw_person

SIZES = [(320, 240), (640, 480), (1920, 1440)]


def analyze(*frames, fps=5):
    with FrameAnalyzer() as analyzer:
        for i, frame in enumerate(frames):
            result = analyzer.analyze(frame, i / fps)
        return result, analyzer.overlay


@pytest.mark.parametrize("size", SIZES)
def test_looking_at_camera_beats_looking_away(size):
    towards, _ = analyze(draw_person(*size))
    away, _ = analyze(draw_person(*size, gaze=0.9))
    assert towards.face_detected and towards.pose_detected
    assert towards.eye_contact > 90
    assert away.eye_contact < 50


def test_scores_do_not_depend_on_resolution():
    """The first version of this project scored pixels: 100% at 240p, 30% at 1440p."""
    walk = [{"gaze": 0.9, "x": 0.5 + 0.01 * (i % 2)} for i in range(4)]
    results = [analyze(*(draw_person(*size, **k) for k in walk))[0] for size in SIZES]
    for field in ("eye_contact", "head_stability", "posture_score"):
        values = [getattr(m, field) for m in results]
        assert max(values) - min(values) < 12, (field, values)


def test_moving_head_is_less_stable_than_still_head():
    still, _ = analyze(*[draw_person()] * 5)
    moving, _ = analyze(*[draw_person(x=0.4 + 0.2 * (i % 2)) for i in range(5)])
    assert still.head_stability > 95
    assert moving.head_stability < 40


def test_uneven_shoulders_and_leaning_lower_posture():
    upright, _ = analyze(draw_person())
    tilted, _ = analyze(draw_person(shoulder_tilt=70))
    leaning, _ = analyze(draw_person(head_shift=75))
    assert upright.posture_score > 90
    assert tilted.posture_score < upright.posture_score - 10
    assert leaning.posture_score < upright.posture_score - 8


def test_empty_frame_reports_nothing_detected():
    result, overlay = analyze(np.full((480, 640, 3), 128, np.uint8))
    assert not result.face_detected and not result.pose_detected
    assert result.eye_contact == result.posture_score == result.head_stability == 0
    assert overlay.shoulders is None


def test_overlay_marks_a_copy():
    frame = draw_person()
    original = frame.copy()
    _, overlay = analyze(frame)
    marked = draw_overlay(frame, overlay)
    assert np.array_equal(frame, original)
    assert not np.array_equal(marked, original)


def test_scoring_limits():
    assert score_eye_contact(0, 0, 0, 0, 0) == 100
    assert score_eye_contact(45, 0, 0, 0, 0) == 0  # head turned away
    assert score_eye_contact(0, 0, 0, 0.8, 0) == 0  # reading notes
    assert score_head_stability(0) == 100
    assert score_head_stability(5) == 0
    assert score_posture(0, 0, 0.6) == 100
    assert score_posture(0, 0, 0.2) == 65  # slouching alone costs 35
