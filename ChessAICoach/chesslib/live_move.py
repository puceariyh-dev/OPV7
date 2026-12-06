
"""
Detect legal moves from screen occupancy for live play.
Primary: frame-to-frame occupancy changes (robust on chess.com).
Secondary: match observed board to legal-move outcomes.
"""

from __future__ import annotations

from typing import List, Optional, Tuple
import chess


def board_occupancy(board: chess.Board) -> List[str]:
    out = []
    for sq in chess.SQUARES:
        p = board.piece_at(sq)
        if p is None:
            out.append(".")
        elif p.color == chess.WHITE:
            out.append("W")
        else:
            out.append("B")
    return out


def detect_move_from_frame_diff(
    board: chess.Board,
    prev: List[str],
    curr: List[str],
) -> Tuple[Optional[chess.Move], str]:
    """
    Compare previous observed occupancy to current.
    Find from/to from cells that changed, match legal moves.
    """
    if len(prev) != 64 or len(curr) != 64:
        return None, "bad_length"

    became_empty = []
    became_filled = []
    color_changed = []

    for sq in range(64):
        a, b = prev[sq], curr[sq]
        if a == b:
            continue
        if a != "." and b == ".":
            became_empty.append(sq)
        elif a == "." and b != ".":
            became_filled.append((sq, b))
        elif a != "." and b != "." and a != b:
            color_changed.append((sq, a, b))

    stm = board.turn
    stm_ch = "W" if stm == chess.WHITE else "B"

    # Quiet move or capture-looking: one emptied + one filled with our color
    if len(became_empty) == 1 and len(became_filled) == 1 and not color_changed:
        frm = became_empty[0]
        to, col = became_filled[0]
        if col != stm_ch:
            return None, "wrong_side_fill"
        for m in board.legal_moves:
            if m.from_square == frm and m.to_square == to:
                return m, "frame_diff"
        return None, f"illegal_{chess.square_name(frm)}{chess.square_name(to)}"

    # Capture: emptied our square + color change on target to our color
    if len(became_empty) == 1 and len(color_changed) == 1 and not became_filled:
        frm = became_empty[0]
        to, old_c, new_c = color_changed[0]
        if new_c != stm_ch:
            return None, "capture_wrong_color"
        for m in board.legal_moves:
            if m.from_square == frm and m.to_square == to:
                return m, "frame_diff_capture"
        return None, "illegal_capture"

    # Castling-ish: two emptied, two filled
    if len(became_empty) == 2 and len(became_filled) == 2:
        for m in board.legal_moves:
            if board.is_castling(m) and m.from_square in became_empty and m.to_square in [t for t, _ in became_filled]:
                return m, "frame_diff_castle"

    if not became_empty and not became_filled and not color_changed:
        return None, "no_change"

    return None, f"diff_empty={len(became_empty)}_fill={len(became_filled)}_flip={len(color_changed)}"


def detect_live_move(
    board: chess.Board,
    observed: List[str],
    prev_observed: Optional[List[str]] = None,
) -> Tuple[Optional[chess.Move], str]:
    """
    Try frame-diff first (if prev given), then absolute legal-move scoring.
    """
    if prev_observed is not None:
        m, reason = detect_move_from_frame_diff(board, prev_observed, observed)
        if m is not None:
            return m, reason
        if reason == "no_change":
            return None, "no_change"

    expected = board_occupancy(board)
    # Score each legal move
    best_m = None
    best_score = -1
    current = sum(1 for i in range(64) if expected[i] == observed[i])
    for m in board.legal_moves:
        b2 = board.copy(stack=False)
        b2.push(m)
        exp2 = board_occupancy(b2)
        score = sum(1 for i in range(64) if exp2[i] == observed[i])
        if score > best_score:
            best_score = score
            best_m = m
    # Accept if clearly better than current (even with noisy occupancy)
    if best_m is not None and best_score >= current + 2 and best_score >= 50:
        return best_m, f"score_{best_score}_vs_{current}"

    return None, f"no_match_cur={current}_best={best_score}"
