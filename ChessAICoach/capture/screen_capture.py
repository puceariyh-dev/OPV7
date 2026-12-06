"""
Lightweight screen capture using MSS.
Captures only the user-selected chessboard region.
Change detection avoids continuous expensive processing.
Designed for low-end PCs (4 GB RAM, dual-core).
"""

from __future__ import annotations

import logging
import time
import threading
from typing import Optional, Tuple, Callable
import numpy as np

try:
    import mss
except ImportError:
    mss = None

from config import CONFIG

logger = logging.getLogger("chess_coach.capture")


class ScreenCapture:
    """Thread-safe region capture with change detection."""

    def __init__(self):
        self._region: Optional[Tuple[int, int, int, int]] = CONFIG.capture.region
        self._lock = threading.Lock()
        self._last_frame: Optional[np.ndarray] = None
        self._last_capture_time: float = 0.0
        self._sct = None
        self._error_count = 0

    def set_region(self, left: int, top: int, width: int, height: int) -> None:
        with self._lock:
            self._region = (int(left), int(top), int(width), int(height))
            CONFIG.capture.region = self._region
            try:
                CONFIG.save()
            except Exception as e:
                logger.warning("Could not save region to config: %s", e)
            self._last_frame = None  # force next capture to be treated as changed
            logger.info("Capture region set to %s", self._region)

    def get_region(self) -> Optional[Tuple[int, int, int, int]]:
        with self._lock:
            return self._region

    def clear_region(self) -> None:
        with self._lock:
            self._region = None
            CONFIG.capture.region = None
            self._last_frame = None
            try:
                CONFIG.save()
            except Exception:
                pass

    def _ensure_sct(self) -> bool:
        if mss is None:
            return False
        if self._sct is None:
            try:
                self._sct = mss.mss()
            except Exception as e:
                logger.error("Failed to initialise MSS: %s", e)
                return False
        return True

    def capture(self) -> Optional[np.ndarray]:
        """Capture the configured region as BGR numpy array (OpenCV style)."""
        region = self.get_region()
        if region is None:
            return None
        if mss is None:
            logger.error("mss is not installed")
            return None

        left, top, width, height = region
        if width < 32 or height < 32:
            return None

        if not self._ensure_sct():
            return None

        monitor = {
            "left": left,
            "top": top,
            "width": width,
            "height": height,
        }
        try:
            shot = self._sct.grab(monitor)
            # mss returns BGRA
            img = np.frombuffer(shot.bgra, dtype=np.uint8)
            img = img.reshape((shot.height, shot.width, 4))
            # Convert BGRA -> BGR (drop alpha)
            bgr = img[:, :, :3].copy()
            with self._lock:
                self._last_frame = bgr
                self._last_capture_time = time.time()
            self._error_count = 0
            return bgr
        except Exception as e:
            self._error_count += 1
            if self._error_count <= 3 or self._error_count % 20 == 0:
                logger.warning("Capture failed (%d): %s", self._error_count, e)
            return None

    def has_changed(self, new_frame: np.ndarray, threshold: Optional[float] = None) -> bool:
        """Return True if the board image has meaningfully changed."""
        if threshold is None:
            threshold = CONFIG.capture.change_threshold
        with self._lock:
            prev = self._last_frame
        if prev is None:
            return True
        if prev.shape != new_frame.shape:
            return True
        # Downsample for speed on low-end CPUs
        h, w = prev.shape[:2]
        scale = max(1, min(h, w) // 64)
        small_prev = prev[::scale, ::scale].astype(np.float32)
        small_new = new_frame[::scale, ::scale].astype(np.float32)
        diff = float(np.mean(np.abs(small_prev - small_new)))
        return diff > threshold

    def capture_if_changed(self) -> Optional[np.ndarray]:
        """Capture and return the frame only when the region has changed."""
        frame = self.capture()
        if frame is None:
            return None
        if self.has_changed(frame):
            return frame
        return None

    def get_last_frame(self) -> Optional[np.ndarray]:
        with self._lock:
            return None if self._last_frame is None else self._last_frame.copy()

    def release(self) -> None:
        if self._sct is not None:
            try:
                self._sct.close()
            except Exception:
                pass
            self._sct = None
        logger.info("ScreenCapture released")


class CaptureWorker:
    """
    Background capture loop.
    Only calls on_frame when the board region has actually changed
    (or on the first frame after start/resume).
    """

    def __init__(
        self,
        capturer: ScreenCapture,
        on_frame: Callable[[np.ndarray], None],
        interval_ms: Optional[int] = None,
    ):
        self.capturer = capturer
        self.on_frame = on_frame
        self.interval_ms = interval_ms or CONFIG.capture.interval_ms
        self._thread: Optional[threading.Thread] = None
        self._stop = threading.Event()
        self._paused = threading.Event()
        self._paused.set()  # start in paused state
        self._force_next = False  # force delivery of next frame after resume

    @property
    def is_running(self) -> bool:
        return self._thread is not None and self._thread.is_alive() and not self._stop.is_set()

    @property
    def is_paused(self) -> bool:
        return self._paused.is_set()

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            # already running – just un-pause
            self.resume()
            return
        self._stop.clear()
        self._paused.clear()
        self._force_next = True
        self._thread = threading.Thread(target=self._loop, daemon=True, name="CaptureWorker")
        self._thread.start()
        logger.info("CaptureWorker started (interval=%d ms)", self.interval_ms)

    def pause(self) -> None:
        self._paused.set()
        logger.info("CaptureWorker paused")

    def resume(self) -> None:
        self._force_next = True
        self._paused.clear()
        logger.info("CaptureWorker resumed")

    def stop(self) -> None:
        self._stop.set()
        self._paused.clear()  # unblock the sleep loop
        if self._thread:
            self._thread.join(timeout=2.5)
            self._thread = None
        logger.info("CaptureWorker stopped")

    def _loop(self) -> None:
        while not self._stop.is_set():
            if self._paused.is_set():
                time.sleep(0.08)
                continue
            try:
                frame = self.capturer.capture()
                if frame is not None:
                    if self._force_next or self.capturer.has_changed(frame):
                        self._force_next = False
                        try:
                            self.on_frame(frame)
                        except Exception as e:
                            logger.exception("on_frame callback failed: %s", e)
            except Exception as e:
                logger.exception("Capture loop error: %s", e)
            time.sleep(max(0.05, self.interval_ms / 1000.0))
