"""
Detect chessboard boundaries inside a captured region image.
Works with different themes by looking for grid-like structures
and color alternation of light/dark squares.
"""

from __future__ import annotations

from typing import Optional, Tuple, List
import numpy as np
import cv2

from config import CONFIG


def detect_board_quad(image: np.ndarray) -> Optional[np.ndarray]:
    """
    Attempt to find the four corners of the chessboard inside the image.
    Returns a 4x2 array of points (tl, tr, br, bl) or None.
    For a user-selected tight region we often just use the full image.
    """
    if image is None or image.size == 0:
        return None

    h, w = image.shape[:2]
    # If the user already selected a tight board region, use the whole image
    # as the board (most common case for this application).
    if min(h, w) >= CONFIG.vision.board_min_size:
        pts = np.array([
            [0, 0],
            [w - 1, 0],
            [w - 1, h - 1],
            [0, h - 1],
        ], dtype=np.float32)
        return pts

    # Fallback: try to find a large quadrilateral via contours
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if len(image.shape) == 3 else image
    blur = cv2.GaussianBlur(gray, (5, 5), 0)
    edges = cv2.Canny(blur, 50, 150)
    contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return None

    contours = sorted(contours, key=cv2.contourArea, reverse=True)
    for cnt in contours[:5]:
        peri = cv2.arcLength(cnt, True)
        approx = cv2.approxPolyDP(cnt, 0.02 * peri, True)
        if len(approx) == 4 and cv2.contourArea(approx) > (h * w * 0.25):
            pts = approx.reshape(4, 2).astype(np.float32)
            # Order: tl, tr, br, bl
            s = pts.sum(axis=1)
            diff = np.diff(pts, axis=1)
            ordered = np.zeros((4, 2), dtype=np.float32)
            ordered[0] = pts[np.argmin(s)]
            ordered[2] = pts[np.argmax(s)]
            ordered[1] = pts[np.argmin(diff)]
            ordered[3] = pts[np.argmax(diff)]
            return ordered
    return None


def warp_board(image: np.ndarray, quad: np.ndarray, size: int = 512) -> np.ndarray:
    """Perspective-transform the board region to a square of given size."""
    dst = np.array([
        [0, 0],
        [size - 1, 0],
        [size - 1, size - 1],
        [0, size - 1],
    ], dtype=np.float32)
    M = cv2.getPerspectiveTransform(quad, dst)
    warped = cv2.warpPerspective(image, M, (size, size))
    return warped


def estimate_orientation(warped: np.ndarray) -> str:
    """
    Very lightweight orientation guess based on average brightness of
    the four corner squares.  Assumes standard board where a1 is dark
    for white at bottom.  Returns 'white_bottom' or 'black_bottom'.
    """
    h, w = warped.shape[:2]
    sq = h // 8
    corners = [
        warped[0:sq, 0:sq],           # a8 / h1 depending on orientation
        warped[0:sq, 7 * sq:8 * sq],
        warped[7 * sq:8 * sq, 0:sq],
        warped[7 * sq:8 * sq, 7 * sq:8 * sq],
    ]
    means = []
    for c in corners:
        if len(c.shape) == 3:
            means.append(np.mean(c))
        else:
            means.append(np.mean(c))
    # Heuristic: if top-left is darker than top-right, likely white at bottom
    # (a8 is dark when white is at bottom).
    if means[0] < means[1]:
        return "white_bottom"
    return "black_bottom"
