"""
SpeakAI — Frame Analysis

Turns one RGB frame into body-language scores with MediaPipe's Face Landmarker
and Pose Landmarker. Used by both the live agent and video uploads, and has no
dependency on the Vision Agents SDK.

Every input to a score is a ratio, an angle or a blendshape, never a pixel
distance. The same person doing the same thing therefore scores the same at
320×240 and at 1080p (see tests/test_frame_analysis.py).

The thresholds are hand-tuned heuristics, not a clinically validated scale.
"""

from __future__ import annotations

import math
import pathlib
from collections import deque
from dataclasses import dataclass
from itertools import pairwise
from typing import Any

import numpy as np

from ..core.models import SpeakingMetrics

MODELS_DIR = pathlib.Path(__file__).resolve().parent.parent / "models"
FACE_MODEL = MODELS_DIR / "face_landmarker.task"
POSE_MODEL = MODELS_DIR / "pose_landmarker_lite.task"

# Face mesh indices
_NOSE_TIP = 1
_FACE_LEFT, _FACE_RIGHT = 234, 454  # outer edges of the face at ear height
_IRISES = (468, 473)
_EYE_CORNERS = ((33, 133), (362, 263))

# Pose indices
_POSE_NOSE, _LEFT_SHOULDER, _RIGHT_SHOULDER = 0, 11, 12
_MIN_SHOULDER_VISIBILITY = 0.5

_STABILITY_WINDOW_S = 2.0


# ---------------------------------------------------------------------------
# Scoring — pure functions
# ---------------------------------------------------------------------------

def _falloff(value: float, good: float, bad: float) -> float:
    """1.0 while `value` ≤ good, sliding linearly to 0.0 at `bad`."""
    return min(1.0, max(0.0, (bad - value) / (bad - good)))


def score_eye_contact(
    yaw_deg: float, pitch_deg: float, gaze_side: float, gaze_down: float, gaze_up: float
) -> float:
    """
    How closely the speaker is looking at the camera. The worst of head turn,
    head tilt and eye direction decides, because any one of them breaks contact.
    """
    return round(
        100
        * min(
            _falloff(abs(yaw_deg), 12, 40),
            _falloff(abs(pitch_deg), 18, 40),
            _falloff(gaze_side, 0.20, 0.60),
            _falloff(gaze_down, 0.40, 0.75),
            _falloff(gaze_up, 0.35, 0.70),
        ),
        1,
    )


def score_head_stability(speed: float) -> float:
    """`speed` is head travel in face-widths per second."""
    return round(100 * _falloff(speed, 0.15, 1.5), 1)


def score_engagement(blendshapes: dict[str, float]) -> float:
    """Expressiveness. A neutral resting face lands around 30, not 0."""

    def pair(name: str) -> float:
        return (blendshapes.get(f"{name}Left", 0) + blendshapes.get(f"{name}Right", 0)) / 2

    activity = (
        0.9 * pair("mouthSmile")
        + 0.5 * blendshapes.get("browInnerUp", 0)
        + 0.4 * pair("browOuterUp")
        + 0.8 * blendshapes.get("jawOpen", 0)
    )
    return round(min(100.0, 25 + 100 * activity), 1)


def score_posture(shoulder_slope: float, head_offset: float, neck_height: float) -> float:
    """
    All three inputs are fractions of shoulder width: how uneven the shoulders
    are, how far the head sits off-centre, and how high it sits above them.
    """
    return round(
        100
        * (
            0.35 * _falloff(abs(shoulder_slope), 0.05, 0.30)
            + 0.30 * _falloff(abs(head_offset), 0.06, 0.28)
            + 0.35 * _falloff(-neck_height, -0.50, -0.25)  # slouching lowers it
        ),
        1,
    )


def score_attention(m: SpeakingMetrics) -> float:
    return round(
        0.4 * m.eye_contact
        + 0.2 * m.head_stability
        + 0.2 * m.facial_engagement
        + 0.2 * m.posture_score,
        1,
    )


# ---------------------------------------------------------------------------
# Analyzer
# ---------------------------------------------------------------------------

@dataclass
class Overlay:
    """Landmarks worth drawing, in normalised 0–1 image coordinates."""

    eyes: list[tuple[tuple[float, float], tuple[float, float]]]
    irises: list[tuple[float, float]]
    shoulders: tuple[tuple[float, float], tuple[float, float]] | None


class FrameAnalyzer:
    """
    Stateful only for head stability, which needs a short history. Use one
    instance per video, from one thread at a time, and close it afterwards.
    """

    def __init__(self) -> None:
        import mediapipe as mp

        for model in (FACE_MODEL, POSE_MODEL):
            if not model.exists():
                raise FileNotFoundError(f"MediaPipe model missing: {model}")

        vision, base = mp.tasks.vision, mp.tasks.BaseOptions
        self._mp = mp
        # Loading from a buffer keeps this working under non-ASCII Windows paths.
        self._face = vision.FaceLandmarker.create_from_options(
            vision.FaceLandmarkerOptions(
                base_options=base(model_asset_buffer=FACE_MODEL.read_bytes()),
                num_faces=1,
                output_face_blendshapes=True,
                output_facial_transformation_matrixes=True,
            )
        )
        self._pose = vision.PoseLandmarker.create_from_options(
            vision.PoseLandmarkerOptions(
                base_options=base(model_asset_buffer=POSE_MODEL.read_bytes()),
            )
        )
        self._head_track: deque[tuple[float, float, float]] = deque()
        self.overlay: Overlay | None = None

    def __enter__(self) -> FrameAnalyzer:
        return self

    def __exit__(self, *_: Any) -> None:
        self.close()

    def close(self) -> None:
        self._face.close()
        self._pose.close()

    def analyze(self, frame_rgb: np.ndarray, at: float) -> SpeakingMetrics:
        """`at` is the frame's time in seconds, on any steadily increasing clock."""
        height, width = frame_rgb.shape[:2]
        aspect = width / height
        image = self._mp.Image(
            image_format=self._mp.ImageFormat.SRGB,
            data=np.ascontiguousarray(frame_rgb),
        )

        metrics = SpeakingMetrics(source="mediapipe")
        overlay = Overlay(eyes=[], irises=[], shoulders=None)

        face = self._face.detect(image)
        if face.face_landmarks:
            points = face.face_landmarks[0]
            shapes = {c.category_name: c.score for c in face.face_blendshapes[0]}
            yaw, pitch = _head_angles(np.asarray(face.facial_transformation_matrixes[0]))
            metrics.face_detected = True
            metrics.eye_contact = score_eye_contact(yaw, pitch, *_gaze(shapes))
            metrics.facial_engagement = score_engagement(shapes)
            metrics.head_stability = score_head_stability(
                self._head_speed(points, aspect, at)
            )
            overlay.irises = [(points[i].x, points[i].y) for i in _IRISES]
            overlay.eyes = [
                ((points[a].x, points[a].y), (points[b].x, points[b].y))
                for a, b in _EYE_CORNERS
            ]
        else:
            self._head_track.clear()

        pose = self._pose.detect(image)
        if pose.pose_landmarks:
            points = pose.pose_landmarks[0]
            left, right = points[_LEFT_SHOULDER], points[_RIGHT_SHOULDER]
            shoulder_width = abs(left.x - right.x) * aspect
            if (
                min(left.visibility, right.visibility) >= _MIN_SHOULDER_VISIBILITY
                and shoulder_width > 0.05
            ):
                nose = points[_POSE_NOSE]
                centre_x, centre_y = (left.x + right.x) / 2, (left.y + right.y) / 2
                metrics.pose_detected = True
                metrics.posture_score = score_posture(
                    shoulder_slope=(left.y - right.y) / shoulder_width,
                    head_offset=(nose.x - centre_x) * aspect / shoulder_width,
                    neck_height=(centre_y - nose.y) / shoulder_width,
                )
                overlay.shoulders = ((left.x, left.y), (right.x, right.y))

        metrics.attention_intensity = score_attention(metrics)
        self.overlay = overlay
        return metrics

    def _head_speed(self, points: Any, aspect: float, at: float) -> float:
        """Average head travel over the last two seconds, in face-widths/second."""
        face_width = math.hypot(
            (points[_FACE_LEFT].x - points[_FACE_RIGHT].x) * aspect,
            points[_FACE_LEFT].y - points[_FACE_RIGHT].y,
        )
        if face_width <= 0:
            return 0.0
        nose = points[_NOSE_TIP]
        track = self._head_track
        track.append((at, nose.x * aspect / face_width, nose.y / face_width))
        while track and at - track[0][0] > _STABILITY_WINDOW_S:
            track.popleft()
        elapsed = track[-1][0] - track[0][0]
        if len(track) < 2 or elapsed <= 0:
            return 0.0
        travel = sum(
            math.hypot(b[1] - a[1], b[2] - a[2]) for a, b in pairwise(track)
        )
        return travel / elapsed


def _head_angles(matrix: np.ndarray) -> tuple[float, float]:
    """Yaw and pitch in degrees from MediaPipe's facial transformation matrix."""
    yaw = math.degrees(math.atan2(matrix[0, 2], matrix[2, 2]))
    pitch = math.degrees(math.asin(float(np.clip(-matrix[1, 2], -1.0, 1.0))))
    return yaw, pitch


def _gaze(shapes: dict[str, float]) -> tuple[float, float, float]:
    """(sideways, down, up) eye rotation, 0–1, averaged over both eyes."""

    def both(a: str, b: str) -> float:
        return (shapes.get(a, 0.0) + shapes.get(b, 0.0)) / 2

    return (
        max(
            both("eyeLookOutLeft", "eyeLookInRight"),
            both("eyeLookInLeft", "eyeLookOutRight"),
        ),
        both("eyeLookDownLeft", "eyeLookDownRight"),
        both("eyeLookUpLeft", "eyeLookUpRight"),
    )


def draw_overlay(frame_rgb: np.ndarray, overlay: Overlay | None) -> np.ndarray:
    """Return a copy of the frame with the tracked eyes and shoulder line marked."""
    import cv2

    canvas = np.ascontiguousarray(frame_rgb).copy()
    if overlay is None:
        return canvas
    height, width = canvas.shape[:2]
    unit = max(1, round(height / 360))

    def px(point: tuple[float, float]) -> tuple[int, int]:
        return round(point[0] * width), round(point[1] * height)

    for inner, outer in overlay.eyes:
        cv2.line(canvas, px(inner), px(outer), (79, 140, 255), unit, cv2.LINE_AA)
    for iris in overlay.irises:
        cv2.circle(canvas, px(iris), 3 * unit, (34, 197, 94), -1, cv2.LINE_AA)
    if overlay.shoulders:
        left, right = overlay.shoulders
        cv2.line(canvas, px(left), px(right), (139, 92, 246), 2 * unit, cv2.LINE_AA)
    return canvas
