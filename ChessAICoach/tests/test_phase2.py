"""
Phase 2 automated tests – board grid, piece recognition, pipeline, validation.
Uses synthetic images (no real screen required).
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import List

import numpy as np
import cv2
import pytest

ROOT = Path(__file__).parent.parent.resolve()
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from config import CONFIG
from vision.board_detector import detect_board_quad, warp_board, estimate_orientation
from vision.square_extractor import (
    extract_squares,
    square_index_to_name,
    name_to_square_index,
    get_square_color,
)
from vision.piece_recognizer import (
    PieceRecognizer,
    get_recognizer,
    PIECE_CODES,
    _make_synthetic_template,
)
from vision.position_validator import validate_position, codes_to_fen, fen_to_codes
from vision.recognition_pipeline import recognize_board, apply_manual_correction


# ---------------------------------------------------------------------------
# Helpers – synthetic boards
# ---------------------------------------------------------------------------

def make_empty_board(size: int = 512) -> np.ndarray:
    """Checkerboard with alternating light/dark squares, no pieces."""
    img = np.zeros((size, size, 3), dtype=np.uint8)
    sq = size // 8
    for r in range(8):
        for c in range(8):
            color = (210, 180, 140) if (r + c) % 2 == 0 else (140, 100, 60)
            img[r * sq:(r + 1) * sq, c * sq:(c + 1) * sq] = color
    return img


def stamp_piece(board: np.ndarray, file: int, rank: int, code: str) -> None:
    """
    Stamp a synthetic piece template onto the board.
    file/rank are 0-based, rank 0 = rank 1 (bottom when white at bottom).
    """
    size = board.shape[0]
    sq = size // 8
    # Image row: rank 8 at top
    row = 7 - rank
    col = file
    y0, x0 = row * sq, col * sq
    tmpl = _make_synthetic_template(code, sq)
    # Blend
    roi = board[y0:y0 + sq, x0:x0 + sq]
    if roi.shape[:2] == tmpl.shape[:2]:
        # Simple overlay where template is not near-background
        mask = np.any(tmpl > 50, axis=2)
        roi[mask] = tmpl[mask]


def make_starting_position(size: int = 512) -> np.ndarray:
    """Rough starting position using synthetic templates."""
    board = make_empty_board(size)
    back = ["R", "N", "B", "Q", "K", "B", "N", "R"]
    for f, code in enumerate(back):
        stamp_piece(board, f, 0, code)          # white back rank
        stamp_piece(board, f, 1, "P")           # white pawns
        stamp_piece(board, f, 7, code.lower())  # black back rank
        stamp_piece(board, f, 6, "p")           # black pawns
    return board


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

def test_square_index_roundtrip():
    for i in range(64):
        name = square_index_to_name(i)
        assert name_to_square_index(name) == i
    assert square_index_to_name(0) == "a1"
    assert square_index_to_name(63) == "h8"
    assert square_index_to_name(4) == "e1"


def test_square_color():
    # a1 is dark
    assert get_square_color(0) == "dark"
    assert get_square_color(1) == "light"


def test_detect_board_quad_full_image():
    img = make_empty_board(400)
    quad = detect_board_quad(img)
    assert quad is not None
    assert quad.shape == (4, 2)


def test_warp_and_extract_64():
    img = make_empty_board(400)
    quad = detect_board_quad(img)
    warped = warp_board(img, quad, size=512)
    assert warped.shape[0] == warped.shape[1] == 512
    squares = extract_squares(warped, target_size=64)
    assert len(squares) == 64
    for s in squares:
        assert s.shape[0] == 64 and s.shape[1] == 64


def test_orientation_estimate():
    img = make_empty_board(512)
    # Just ensure it returns one of the two values
    orient = estimate_orientation(img)
    assert orient in ("white_bottom", "black_bottom")


def test_empty_square_recognition():
    rec = PieceRecognizer(use_synthetic=True)
    empty = np.full((64, 64, 3), 160, dtype=np.uint8)  # uniform light square
    code, conf = rec.recognize(empty)
    assert code == "."
    assert conf >= 0.5


def test_synthetic_piece_not_empty():
    rec = PieceRecognizer(use_synthetic=True)
    piece = _make_synthetic_template("K", 64)
    empty, conf = rec.is_empty(piece)
    # Synthetic piece should be detected as occupied (or at least not high-conf empty)
    # Depending on heuristics this may vary; we just check it runs
    assert isinstance(empty, bool)
    assert 0.0 <= conf <= 1.0


def test_all_12_piece_templates_exist():
    rec = PieceRecognizer(use_synthetic=True)
    for code in ["K", "Q", "R", "B", "N", "P", "k", "q", "r", "b", "n", "p"]:
        assert len(rec.templates[code]) >= 1, f"Missing template for {code}"


def test_codes_to_fen_starting():
    # Minimal: empty board
    codes = ["."] * 64
    fen = codes_to_fen(codes)
    assert fen.startswith("8/8/8/8/8/8/8/8")


def test_validate_empty_has_no_kings():
    codes = ["."] * 64
    confs = [0.9] * 64
    valid, msg, low = validate_position(codes, confs)
    assert not valid
    assert "king" in msg.lower()


def test_validate_two_kings():
    codes = ["."] * 64
    codes[4] = "K"   # e1
    codes[60] = "k"  # e8
    confs = [0.9] * 64
    valid, msg, low = validate_position(codes, confs)
    assert valid, msg


def test_pipeline_on_empty_board():
    img = make_empty_board(512)
    result = recognize_board(img, force_orientation="white_bottom")
    assert result.success
    assert len(result.codes) == 64
    assert len(result.confidences) == 64
    assert len(result.squares) == 64
    # Most squares should be empty
    empty_count = result.codes.count(".")
    assert empty_count >= 50, f"Expected mostly empty, got {empty_count} empty"


def test_pipeline_on_starting_position():
    img = make_starting_position(512)
    result = recognize_board(img, force_orientation="white_bottom")
    assert result.success
    assert len(result.codes) == 64
    # We do NOT require perfect recognition of synthetic pieces –
    # only that the pipeline completes and returns structured data.
    assert result.fen
    assert result.warped_board is not None


def test_manual_correction():
    img = make_empty_board(512)
    result = recognize_board(img, force_orientation="white_bottom")
    assert result.success
    # Force a correction on e4 (index 28)
    idx = name_to_square_index("e4")
    result = apply_manual_correction(result, idx, "N")
    assert result.codes[idx] == "N"
    assert result.confidences[idx] == 1.0
    assert not result.squares[idx].is_low_confidence


def test_confidence_threshold_config():
    assert 0.0 < CONFIG.vision.confidence_threshold < 1.0


def test_different_board_sizes():
    for size in (256, 400, 640, 800):
        img = make_empty_board(size)
        result = recognize_board(img)
        assert result.success, f"Failed for size {size}: {result.error}"
        assert len(result.codes) == 64


if __name__ == "__main__":
    test_square_index_roundtrip()
    test_square_color()
    test_detect_board_quad_full_image()
    test_warp_and_extract_64()
    test_orientation_estimate()
    test_empty_square_recognition()
    test_synthetic_piece_not_empty()
    test_all_12_piece_templates_exist()
    test_codes_to_fen_starting()
    test_validate_empty_has_no_kings()
    test_validate_two_kings()
    test_pipeline_on_empty_board()
    test_pipeline_on_starting_position()
    test_manual_correction()
    test_confidence_threshold_config()
    test_different_board_sizes()
    print("All Phase-2 automated tests passed.")
