"""
Phase 1 tests – capture, config, change detection, worker control.
These tests do not require a real chessboard or GUI interaction.
"""

from __future__ import annotations

import sys
import time
import threading
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).parent.parent.resolve()
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from config import CONFIG, AppConfig, CaptureConfig
from capture.screen_capture import ScreenCapture, CaptureWorker


def test_config_defaults():
    cfg = AppConfig()
    assert cfg.capture.interval_ms >= 200
    assert cfg.capture.change_threshold > 0
    assert cfg.engine.threads == 1
    assert cfg.engine.hash_mb <= 64


def test_config_save_load(tmp_path):
    cfg = AppConfig()
    cfg.capture.region = (10, 20, 400, 400)
    cfg.capture.interval_ms = 350
    path = tmp_path / "test_config.json"
    cfg.save(path)

    loaded = AppConfig.load(path)
    assert loaded.capture.region == (10, 20, 400, 400)
    assert loaded.capture.interval_ms == 350


def test_screen_capture_region_set():
    cap = ScreenCapture()
    cap.set_region(100, 100, 320, 320)
    assert cap.get_region() == (100, 100, 320, 320)
    cap.clear_region()
    assert cap.get_region() is None


def test_change_detection():
    cap = ScreenCapture()
    # Inject a synthetic previous frame
    prev = np.zeros((200, 200, 3), dtype=np.uint8)
    with cap._lock:
        cap._last_frame = prev

    # Identical frame → no change
    same = prev.copy()
    assert not cap.has_changed(same, threshold=5.0)

    # Clearly different frame → change
    different = np.full((200, 200, 3), 180, dtype=np.uint8)
    assert cap.has_changed(different, threshold=5.0)


def test_capture_worker_start_pause_stop():
    frames_received = []
    lock = threading.Lock()

    def on_frame(frame):
        with lock:
            frames_received.append(frame.shape)

    cap = ScreenCapture()
    # Use a small region that may or may not exist; we mainly test control flow
    cap.set_region(0, 0, 64, 64)

    worker = CaptureWorker(cap, on_frame=on_frame, interval_ms=100)
    assert not worker.is_running

    worker.start()
    time.sleep(0.35)
    assert worker.is_running
    assert not worker.is_paused

    worker.pause()
    time.sleep(0.15)
    assert worker.is_paused

    worker.resume()
    time.sleep(0.25)
    assert not worker.is_paused

    worker.stop()
    time.sleep(0.1)
    assert not worker.is_running


def test_import_main_modules():
    """Ensure the Phase-1 entry points import cleanly."""
    import config
    import capture.screen_capture
    import capture.board_selector
    import ui.main_window
    assert hasattr(ui.main_window, "ChessAICoachApp")
    assert hasattr(ui.main_window, "main")


if __name__ == "__main__":
    # Allow running without pytest
    test_config_defaults()
    test_config_save_load(Path("/tmp"))
    test_screen_capture_region_set()
    test_change_detection()
    test_capture_worker_start_pause_stop()
    test_import_main_modules()
    print("All Phase-1 tests passed.")
