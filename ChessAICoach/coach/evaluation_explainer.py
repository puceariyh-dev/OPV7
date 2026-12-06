"""
Translate Stockfish scores into plain language for beginners.
Scores are from White's perspective.
"""

from __future__ import annotations
from typing import Optional


def explain_evaluation(score_cp: Optional[int], mate: Optional[int] = None, short: bool = False) -> str:
    if mate is not None:
        n = abs(mate)
        side = "White" if mate > 0 else "Black"
        if short:
            return f"{side} can force checkmate in {n} move(s)."
        return (
            f"{side} can force checkmate in {n} move(s) with best play. "
            "That means the other side cannot prevent checkmate if both sides play perfectly."
        )
    if score_cp is None:
        return "The evaluation is unclear right now."
    pawns = score_cp / 100.0
    if abs(pawns) < 0.20:
        msg = "The position is roughly equal – neither side has a clear advantage."
    elif pawns >= 3.0:
        msg = "White has a large advantage."
    elif pawns >= 1.5:
        msg = "White has a noticeable advantage."
    elif pawns >= 0.5:
        msg = "White is a little better."
    elif pawns <= -3.0:
        msg = "Black has a large advantage."
    elif pawns <= -1.5:
        msg = "Black has a noticeable advantage."
    else:
        msg = "Black is a little better."
    if short:
        return msg
    return (
        msg + " Engine numbers can change as the game continues – "
        "they are a guide, not a guarantee of the final result."
    )
