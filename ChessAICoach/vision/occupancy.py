"""
Occupancy + color for flat web boards (chess.com).
Uses checkerboard square color as background reference.
"""

from __future__ import annotations

from typing import List, Tuple
import numpy as np
import cv2


def _square_bg_color(gray: np.ndarray) -> float:
    """Estimate board-square color from the four corners (usually empty of piece ink)."""
    h, w = gray.shape[:2]
    m = max(2, min(h, w) // 8)
    samples = np.concatenate([
        gray[:m, :m].ravel(),
        gray[:m, -m:].ravel(),
        gray[-m:, :m].ravel(),
        gray[-m:, -m:].ravel(),
    ])
    return float(np.median(samples))


def square_occupancy(square: np.ndarray) -> Tuple[str, float]:
    """
    Returns (state, confidence):
      '.' empty, 'W' light piece, 'B' dark piece
    """
    if square is None or square.size == 0:
        return ".", 0.5

    gray = cv2.cvtColor(square, cv2.COLOR_BGR2GRAY) if len(square.shape) == 3 else square.copy()
    h, w = gray.shape[:2]
    bg = _square_bg_color(gray)

    # Center region (ignore edges / grid lines)
    y0, y1 = int(h * 0.12), int(h * 0.88)
    x0, x1 = int(w * 0.12), int(w * 0.88)
    center = gray[y0:y1, x0:x1]
    if center.size < 20:
        center = gray

    # Pixels that differ from board color
    diff = np.abs(center.astype(np.float32) - bg)
    # Adaptive threshold: higher on noisy squares
    thr = max(14.0, float(np.std(center)) * 0.9 + 10.0)
    mask = diff > thr

    # Also use edges – pieces have internal edges, empty squares mostly not
    edges = cv2.Canny(center, 40, 110)
    edge_frac = float(np.mean(edges > 0))
    frac = float(np.count_nonzero(mask)) / float(mask.size)

    # Empty if little mass and few edges
    if frac < 0.06 and edge_frac < 0.04:
        return ".", 0.85
    if frac < 0.08 and edge_frac < 0.05:
        return ".", 0.65

    # Piece color from pixels that differ from bg
    if np.count_nonzero(mask) < 8:
        # fall back to overall center brightness vs bg
        mean_c = float(np.mean(center))
        if mean_c > bg + 18:
            return "W", 0.5
        if mean_c < bg - 18:
            return "B", 0.5
        return ".", 0.45

    vals = center[mask]
    mean_v = float(np.mean(vals))
    # Relative to background is more stable than absolute thresholds
    if mean_v >= bg + 12:
        conf = min(0.93, 0.5 + (mean_v - bg) / 80.0)
        return "W", conf
    if mean_v <= bg - 12:
        conf = min(0.93, 0.5 + (bg - mean_v) / 80.0)
        return "B", conf

    # Mid-tone: use absolute
    if mean_v >= 145:
        return "W", 0.55
    if mean_v <= 110:
        return "B", 0.55
    # Strong edges → occupied but color unclear; guess from mean
    if edge_frac > 0.06:
        return ("W" if mean_v >= bg else "B"), 0.45
    return ".", 0.4


def occupancy_map(squares: List[np.ndarray]) -> Tuple[List[str], List[float]]:
    states, confs = [], []
    for sq in squares:
        s, c = square_occupancy(sq)
        states.append(s)
        confs.append(c)
    return states, confs


def codes_from_occupancy_and_board(occ: List[str], board_codes: List[str]) -> List[str]:
    out = []
    for i, state in enumerate(occ):
        prev = board_codes[i] if i < len(board_codes) else "."
        if state == ".":
            out.append(".")
            continue
        if prev != ".":
            prev_white = prev.isupper()
            if state == "W" and prev_white:
                out.append(prev)
                continue
            if state == "B" and not prev_white:
                out.append(prev)
                continue
        out.append("P" if state == "W" else "p")
    return out
