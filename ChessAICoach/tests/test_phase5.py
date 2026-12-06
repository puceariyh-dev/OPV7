"""
import pytest
try:
    import tkinter
    HAS_TK = True
except ImportError:
    HAS_TK = False

Phase 5 tests – overlay coordinate mapping, arrow state, generation guards.
Does not require a display (pure logic).
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent.resolve()
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

tkinter = pytest.importorskip('tkinter')
from overlay.transparent_overlay import TransparentOverlay, OverlayStyle
import chess


def test_square_centers_white_bottom():
    ov = TransparentOverlay()
    ov.region = (100, 200, 400, 400)  # left, top, w, h
    ov.orientation = "white_bottom"
    # a1 = sq 0 → bottom-left center
    cx, cy = ov._sq_center(0)
    assert abs(cx - 25.0) < 1.0  # 0.5 * 50
    assert abs(cy - (7.5 * 50)) < 1.0
    # h8 = sq 63 → top-right
    cx, cy = ov._sq_center(63)
    assert abs(cx - (7.5 * 50)) < 1.0
    assert abs(cy - 25.0) < 1.0


def test_square_centers_black_bottom():
    ov = TransparentOverlay()
    ov.region = (0, 0, 800, 800)
    ov.orientation = "black_bottom"
    # a1 should map near top-right when flipped
    cx, cy = ov._sq_center(0)
    assert cx > 400
    assert cy < 400


def test_arrow_state_and_clear():
    ov = TransparentOverlay()
    ov.region = (0, 0, 400, 400)
    ov.add_arrow(chess.E2, chess.E4, label="e4")
    assert len(ov._arrows) == 1
    ov.clear()
    assert len(ov._arrows) == 0


def test_set_best_move_replaces():
    ov = TransparentOverlay()
    ov.region = (0, 0, 400, 400)
    ov.add_arrow(0, 1)
    ov.add_arrow(2, 3)
    ov.set_best_move(chess.G1, chess.F3, label="Nf3")
    assert len(ov._arrows) == 1
    assert ov._arrows[0]["from"] == chess.G1
    assert ov._arrows[0]["to"] == chess.F3


def test_generation_stale_guard():
    ov = TransparentOverlay()
    ov.region = (0, 0, 400, 400)
    gen = ov.bump_generation()
    ov.set_best_move(chess.E2, chess.E4, label="e4", generation=gen)
    assert len(ov._arrows) == 1
    # Stale generation must be ignored
    ov.set_best_move(chess.D2, chess.D4, label="d4", generation=gen - 1)
    assert ov._arrows[0]["from"] == chess.E2  # unchanged


def test_style_defaults():
    s = OverlayStyle()
    assert s.arrow_width >= 3
    assert s.best_color


def test_region_update():
    ov = TransparentOverlay()
    ov.set_region(10, 20, 300, 300)
    assert ov.region == (10, 20, 300, 300)


if __name__ == "__main__":
    test_square_centers_white_bottom()
    test_square_centers_black_bottom()
    test_arrow_state_and_clear()
    test_set_best_move_replaces()
    test_generation_stale_guard()
    test_style_defaults()
    test_region_update()
    print("All Phase-5 automated tests passed.")
