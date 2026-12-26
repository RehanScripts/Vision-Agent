"""
SpeakAI — Live Video Processor

Plugs FrameAnalyzer into the Vision Agents SDK. The agent hands us the
speaker's video track; we analyse it off the event loop, keep the latest
metrics, and publish the frames back into the call with the tracked eyes and
shoulders drawn on, so the speaker sees what the coach sees.

Importing this module requires the SDK. Demo mode and uploads never do.
"""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from typing import Any

import av
import numpy as np
from vision_agents.core.processors.base_processor import VideoProcessorPublisher
from vision_agents.core.utils.video_forwarder import VideoForwarder
from vision_agents.core.utils.video_track import QueuedVideoTrack

from ..core.config import ANALYSIS_FPS
from ..core.models import SpeakingMetrics
from .frame_analysis import FrameAnalyzer, draw_overlay

logger = logging.getLogger("speakai.processor")


class SpeakingCoachProcessor(VideoProcessorPublisher):
    name = "speaking_coach"

    def __init__(self, on_frame: Callable[[], None], fps: int = ANALYSIS_FPS) -> None:
        """`on_frame` is called on the event loop after each analysed frame."""
        super().__init__()
        self._fps = fps
        self._on_frame_analyzed = on_frame
        # MediaPipe objects aren't thread-safe: one worker owns them for life.
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="coach-cv")
        self._analyzer: FrameAnalyzer | None = None
        self._forwarder: VideoForwarder | None = None
        self._output = QueuedVideoTrack(width=640, height=480, fps=fps, max_queue_size=2)
        self._closed = False

        self.latest: SpeakingMetrics | None = None
        self.frames_processed = 0
        self.last_latency_ms = 0.0

    # ── SDK hooks ───────────────────────────────────────────────────────

    def publish_video_track(self) -> QueuedVideoTrack:
        return self._output

    async def process_video(
        self,
        track: Any,
        participant_id: str | None,
        shared_forwarder: VideoForwarder | None = None,
    ) -> None:
        await self.stop_processing()
        self._forwarder = shared_forwarder or VideoForwarder(
            track, max_buffer=5, fps=self._fps, name="speaking_coach"
        )
        self._forwarder.add_frame_handler(
            self._handle_frame, fps=float(self._fps), name="speaking_coach"
        )
        logger.info("Analysing video from %s at %d FPS", participant_id, self._fps)

    async def stop_processing(self) -> None:
        if self._forwarder is not None:
            await self._forwarder.remove_frame_handler(self._handle_frame)
            self._forwarder = None

    async def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        await self.stop_processing()
        self._output.stop()
        await asyncio.get_running_loop().run_in_executor(self._executor, self._close_analyzer)
        self._executor.shutdown(wait=False)

    # ── Frames ──────────────────────────────────────────────────────────

    async def _handle_frame(self, frame: av.VideoFrame) -> None:
        if self._closed:
            return
        started = time.perf_counter()
        try:
            metrics, annotated = await asyncio.get_running_loop().run_in_executor(
                self._executor, self._analyze, frame
            )
        except Exception:
            # Loud the first time, since a broken model would fail on every frame.
            level = logging.ERROR if self.frames_processed == 0 else logging.DEBUG
            logger.log(level, "Frame analysis failed", exc_info=True)
            await self._output.add_frame(frame)
            return

        self.latest = metrics
        self.frames_processed += 1
        self.last_latency_ms = round((time.perf_counter() - started) * 1000, 1)
        self._on_frame_analyzed()
        await self._output.add_frame(av.VideoFrame.from_ndarray(annotated, format="rgb24"))

    def _analyze(self, frame: av.VideoFrame) -> tuple[SpeakingMetrics, np.ndarray]:
        if self._analyzer is None:
            self._analyzer = FrameAnalyzer()
        image = frame.to_ndarray(format="rgb24")
        metrics = self._analyzer.analyze(image, time.monotonic())
        return metrics, draw_overlay(image, self._analyzer.overlay)

    def _close_analyzer(self) -> None:
        if self._analyzer is not None:
            self._analyzer.close()
            self._analyzer = None
