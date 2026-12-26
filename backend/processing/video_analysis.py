"""
SpeakAI — Uploaded Video Analysis

Decodes a video with PyAV, samples a few frames per second and aggregates the
per-frame scores. Visual only: pace and filler words need the live session.
"""

from __future__ import annotations

import logging
from collections.abc import Iterator
from typing import Any

import av
import numpy as np

from ..core.config import MAX_UPLOAD_DURATION_S, UPLOAD_ANALYSIS_FPS
from ..core.models import SpeakingMetrics
from .frame_analysis import FrameAnalyzer

logger = logging.getLogger("speakai.video")

_FACE_FIELDS = ("eye_contact", "head_stability", "facial_engagement")


class VideoAnalysisError(ValueError):
    """The upload can't be analysed. The message is safe to show to the user."""


def analyze_video(path: str) -> dict[str, Any]:
    try:
        container = av.open(path)
    except (av.error.FFmpegError, OSError) as exc:
        raise VideoAnalysisError("This file isn't a video we can read.") from exc

    with container:
        if not container.streams.video:
            raise VideoAnalysisError("This file has no video track.")
        stream = container.streams.video[0]
        stream.thread_type = "AUTO"

        samples: list[tuple[float, SpeakingMetrics]] = []
        size = (0, 0)
        last_at = 0.0
        with FrameAnalyzer() as analyzer:
            try:
                for last_at, frame in _sample(container):
                    size = (frame.shape[1], frame.shape[0])
                    samples.append((last_at, analyzer.analyze(frame, last_at)))
            except av.error.FFmpegError as exc:
                # A recording cut short is still worth scoring up to the damage.
                if not samples:
                    raise VideoAnalysisError("This video is damaged and can't be decoded.") from exc
                logger.warning("Decoding stopped early: %s", exc)

        declared = float(stream.duration * stream.time_base) if stream.duration else 0.0
        duration = max(declared, last_at)
        fps = float(stream.average_rate or 0)

    if not samples:
        raise VideoAnalysisError("No frames could be read from this video.")

    with_face = [m for _, m in samples if m.face_detected]
    with_pose = [m for _, m in samples if m.pose_detected]
    if not with_face:
        raise VideoAnalysisError(
            "No face was found in this video. Record yourself facing the camera in good light."
        )

    # Average only over frames where the thing being scored was visible.
    # Otherwise stepping out of shot would read as bad eye contact.
    metrics = {field: _mean(with_face, field) for field in _FACE_FIELDS}
    metrics["posture_score"] = _mean(with_pose, "posture_score") if with_pose else None
    metrics["attention_intensity"] = _mean(with_face, "attention_intensity")
    scored = [metrics[f] for f in (*_FACE_FIELDS, "posture_score") if metrics[f] is not None]
    metrics["overall_score"] = round(sum(scored) / len(scored), 1)

    return {
        "video_info": {
            "duration_s": round(duration, 1),
            "fps": round(fps, 1),
            "resolution": f"{size[0]}x{size[1]}",
            "frames_analyzed": len(samples),
            "face_visible_pct": round(100 * len(with_face) / len(samples)),
            "truncated": duration > MAX_UPLOAD_DURATION_S + 1,
        },
        "metrics": metrics,
        "timeline": [
            {
                "time_s": round(at, 1),
                "eye_contact": m.eye_contact,
                "head_stability": m.head_stability,
                "posture_score": m.posture_score,
                "facial_engagement": m.facial_engagement,
                "attention_intensity": m.attention_intensity,
            }
            for at, m in samples
            if m.face_detected
        ],
    }


def _sample(container: Any) -> Iterator[tuple[float, np.ndarray]]:
    """Yield (time, upright RGB frame) at the analysis rate."""
    step = 1.0 / UPLOAD_ANALYSIS_FPS
    next_at, start = 0.0, None
    for frame in container.decode(video=0):
        if frame.time is None:
            continue
        if start is None:
            start = frame.time
        at = frame.time - start
        if at > MAX_UPLOAD_DURATION_S:
            return
        if at + 1e-6 < next_at:
            continue
        next_at = at + step
        image = frame.to_ndarray(format="rgb24")
        # Phones store portrait video sideways plus a rotation flag.
        if frame.rotation:
            image = np.rot90(image, k=round(frame.rotation / 90) % 4)
        yield at, image


def _mean(items: list[SpeakingMetrics], field: str) -> float:
    return round(sum(getattr(m, field) for m in items) / len(items), 1)
