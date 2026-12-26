"""
A drawn person that MediaPipe recognises as a face and a pose.

Lets the vision tests control gaze, position and posture exactly, without
putting anyone's photo in the repository.
"""

from pathlib import Path

import av
import cv2
import numpy as np

_SKIN, _HAIR = (222, 184, 150), (60, 40, 30)


def draw_person(
    width: int = 640,
    height: int = 480,
    *,
    x: float = 0.5,
    y: float = 0.42,
    gaze: float = 0.0,
    shoulder_tilt: float = 0.0,
    head_shift: float = 0.0,
) -> np.ndarray:
    """RGB frame. `gaze` is -1 (left) to 1 (right); the other offsets are in 480p pixels."""
    s = 2  # draw at double size, then shrink, so every edge is smooth
    canvas = np.full((480 * s, 640 * s, 3), (205, 210, 215), np.uint8)
    body_x, cy = int(x * 640 * s), int(y * 480 * s)
    cx = int(body_x + head_shift * s)

    def at(dx: float, dy: float, ox: int = cx) -> tuple[int, int]:
        return int(ox + dx * s), int(cy + dy * s)

    def oval(centre: tuple[int, int], rx: float, ry: float, colour, start=0, end=360, thick=-1):
        cv2.ellipse(canvas, centre, (int(rx * s), int(ry * s)), 0, start, end, colour, thick)

    torso = [(-190, 230 + shoulder_tilt), (-60, 150), (60, 150), (190, 230 - shoulder_tilt),
             (210, 520), (-210, 520)]
    cv2.fillPoly(canvas, [np.array([at(*p, ox=body_x) for p in torso], np.int32)], (50, 80, 140))
    cv2.rectangle(canvas, at(-38, 80), at(38, 170), (200, 160, 128), -1)
    oval(at(0, -18), 98, 122, _HAIR)
    oval(at(0, 0), 84, 112, _SKIN)
    for side in (-1, 1):
        oval(at(side * 86, 5), 12, 24, (210, 170, 138))
        eye = at(side * 34, -14)
        iris = at(side * 34 + gaze * 11, -14)
        oval(eye, 20, 10, (250, 250, 250))
        cv2.circle(canvas, iris, int(8.5 * s), (80, 55, 35), -1)
        cv2.circle(canvas, iris, 4 * s, (10, 10, 10), -1)
        oval(eye, 21, 11, (90, 60, 45), 180, 360, 3 * s)
        oval(at(side * 34, -34), 25, 8, _HAIR, 200, 340, 6 * s)
    cv2.line(canvas, at(-5, -5), at(-11, 30), (195, 150, 120), 3 * s)
    oval(at(0, 32), 14, 7, (180, 130, 105), 0, 180, 4 * s)
    oval(at(0, 58), 28, 9, (170, 70, 75), 0, 180)

    canvas = cv2.GaussianBlur(canvas, (0, 0), 2)
    return cv2.resize(canvas, (width, height), interpolation=cv2.INTER_AREA)


def write_video(path: Path, frames: list[np.ndarray], fps: int = 10) -> Path:
    height, width = frames[0].shape[:2]
    with av.open(str(path), "w") as container:
        stream = container.add_stream("libx264", rate=fps)
        stream.width, stream.height, stream.pix_fmt = width, height, "yuv420p"
        for frame in frames:
            container.mux(stream.encode(av.VideoFrame.from_ndarray(frame, format="rgb24")))
        container.mux(stream.encode())
    return path
