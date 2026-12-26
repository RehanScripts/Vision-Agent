import subprocess
import wave

import numpy as np
import pytest

from backend.processing.video_analysis import VideoAnalysisError, analyze_video

from .person import draw_person, write_video


def test_scores_a_video(tmp_path):
    path = write_video(tmp_path / "talk.mp4", [draw_person()] * 30)
    result = analyze_video(str(path))
    info = result["video_info"]
    assert info["resolution"] == "640x480"
    assert info["duration_s"] == pytest.approx(3.0, abs=0.2)
    assert info["frames_analyzed"] == pytest.approx(9, abs=1)  # 3 per second
    assert info["face_visible_pct"] == 100
    assert not info["truncated"]
    assert result["metrics"]["eye_contact"] > 90
    assert result["metrics"]["overall_score"] > 60
    times = [p["time_s"] for p in result["timeline"]]
    assert times == sorted(times) and times[0] == 0


def test_leaving_the_frame_does_not_count_as_bad_eye_contact(tmp_path):
    empty = np.full((480, 640, 3), 128, np.uint8)
    path = write_video(tmp_path / "gap.mp4", [draw_person()] * 20 + [empty] * 20)
    result = analyze_video(str(path))
    assert result["video_info"]["face_visible_pct"] == pytest.approx(50, abs=10)
    assert result["metrics"]["eye_contact"] > 90


@pytest.mark.parametrize("quarter_turns, flag", [(1, "-90"), (-1, "90")])
def test_rotated_phone_video_is_turned_upright(tmp_path, quarter_turns, flag):
    sideways = [np.rot90(draw_person(), quarter_turns).copy()] * 15
    raw, phone = write_video(tmp_path / "raw.mp4", sideways), tmp_path / "phone.mp4"
    # PyAV can't write the rotation flag that phones do, so borrow FFmpeg for it.
    try:
        subprocess.run(
            ["ffmpeg", "-v", "error", "-display_rotation", flag, "-i", raw, "-c", "copy", phone],
            check=True, capture_output=True,
        )
    except (FileNotFoundError, subprocess.CalledProcessError):
        pytest.skip("needs FFmpeg 6 or newer")
    result = analyze_video(str(phone))
    assert result["video_info"]["resolution"] == "640x480"
    assert result["video_info"]["face_visible_pct"] == 100


def test_video_without_a_face_is_refused(tmp_path):
    path = write_video(tmp_path / "wall.mp4", [np.full((240, 320, 3), 90, np.uint8)] * 10)
    with pytest.raises(VideoAnalysisError, match="No face"):
        analyze_video(str(path))


def test_file_that_is_not_a_video_is_refused(tmp_path):
    path = tmp_path / "notes.mp4"
    path.write_bytes(b"these are not the frames you are looking for")
    with pytest.raises(VideoAnalysisError, match="isn't a video"):
        analyze_video(str(path))


def test_audio_only_file_is_refused(tmp_path):
    path = tmp_path / "voice.wav"
    with wave.open(str(path), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(16000)
        out.writeframes(b"\0\0" * 16000)
    with pytest.raises(VideoAnalysisError, match="no video track"):
        analyze_video(str(path))
