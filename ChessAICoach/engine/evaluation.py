"""
Evaluation helpers – centipawn / mate formatting and display bars.
Scores are always interpreted from White's perspective unless noted.
"""

from __future__ import annotations

from typing import Optional


def score_to_cp(score_cp: Optional[int], mate: Optional[int] = None) -> Optional[int]:
    if mate is not None:
        return 10000 if mate > 0 else -10000
    return score_cp


def format_score(
    score_cp: Optional[int],
    mate: Optional[int] = None,
    side_to_move_white: bool = True,
) -> str:
    if mate is not None:
        if mate > 0:
            return f"White mates in {mate}"
        return f"Black mates in {abs(mate)}"
    if score_cp is None:
        return "unknown"
    pawns = score_cp / 100.0
    if abs(pawns) < 0.15:
        return "equal (0.00)"
    if pawns > 0:
        return f"White +{pawns:.2f}"
    return f"Black +{abs(pawns):.2f}"


def score_to_text(score_cp: Optional[int], mate: Optional[int] = None) -> str:
    if mate is not None:
        if mate > 0:
            return f"White can force checkmate in {mate} move(s)"
        return f"Black can force checkmate in {abs(mate)} move(s)"
    if score_cp is None:
        return "Evaluation unknown"
    if score_cp > 300:
        return "White is clearly better"
    if score_cp > 100:
        return "White is slightly better"
    if score_cp > 30:
        return "White is a bit better"
    if score_cp > -30:
        return "The position is roughly equal"
    if score_cp > -100:
        return "Black is a bit better"
    if score_cp > -300:
        return "Black is slightly better"
    return "Black is clearly better"


def score_to_bar(score_cp: Optional[int], mate: Optional[int] = None, width: int = 24) -> str:
    if mate is not None:
        score_cp = 500 if mate > 0 else -500
    if score_cp is None:
        return "[" + "·" * width + "]"
    clamped = max(-500, min(500, score_cp))
    pos = int((clamped + 500) / 1000.0 * width)
    pos = max(0, min(width, pos))
    bar = ["░"] * width
    for i in range(pos):
        bar[i] = "█"
    mid = width // 2
    if bar[mid] == "░":
        bar[mid] = "│"
    elif mid < width:
        bar[mid] = "▓"
    return "[" + "".join(bar) + "]"


def score_change(prev_cp: Optional[int], new_cp: Optional[int]) -> str:
    if prev_cp is None or new_cp is None:
        return ""
    delta = new_cp - prev_cp
    if abs(delta) < 15:
        return "stable"
    if delta > 0:
        return f"White gained {delta / 100:.2f}"
    return f"Black gained {abs(delta) / 100:.2f}"
