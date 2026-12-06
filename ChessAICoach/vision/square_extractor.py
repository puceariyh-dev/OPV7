"""
Extract the 64 individual square images from a warped chessboard.
"""

from __future__ import annotations

from typing import List, Tuple
import numpy as np
import cv2

from config import CONFIG


def extract_squares(
    warped_board: np.ndarray,
    target_size: int | None = None,
) -> List[np.ndarray]:
    """
    Split a square board image into 64 square patches ordered a1..h1, a2..h2 ... a8..h8
    (rank 1 first).  Each patch is resized to target_size x target_size.
    """
    if target_size is None:
        target_size = CONFIG.vision.square_size

    h, w = warped_board.shape[:2]
    sq_h = h // 8
    sq_w = w // 8

    squares: List[np.ndarray] = []
    # Rank 1 (bottom) to rank 8 (top) when white is at bottom
    for rank in range(7, -1, -1):  # 7 = rank1, 0 = rank8
        for file in range(8):      # 0 = a, 7 = h
            y1 = rank * sq_h
            y2 = (rank + 1) * sq_h
            x1 = file * sq_w
            x2 = (file + 1) * sq_w
            patch = warped_board[y1:y2, x1:x2]
            if patch.size == 0:
                patch = np.zeros((target_size, target_size, 3), dtype=np.uint8)
            else:
                patch = cv2.resize(patch, (target_size, target_size), interpolation=cv2.INTER_AREA)
            squares.append(patch)
    return squares


def square_index_to_name(idx: int) -> str:
    """0 = a1, 1 = b1, ... 63 = h8"""
    file = idx % 8
    rank = idx // 8
    return f"{chr(ord('a') + file)}{rank + 1}"


def name_to_square_index(name: str) -> int:
    name = name.lower().strip()
    file = ord(name[0]) - ord("a")
    rank = int(name[1]) - 1
    return rank * 8 + file


def get_square_color(idx: int) -> str:
    """Return 'light' or 'dark' for the given square index (a1 is dark)."""
    file = idx % 8
    rank = idx // 8
    return "dark" if (file + rank) % 2 == 0 else "light"
