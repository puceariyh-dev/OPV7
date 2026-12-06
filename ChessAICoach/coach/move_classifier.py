"""
Classify a played move using evaluation change – conservative thresholds.
"""

from __future__ import annotations
from typing import Optional


def classify_move(
    score_before_cp: Optional[int],
    score_after_cp: Optional[int],
    is_best: bool = False,
    mate_before: Optional[int] = None,
    mate_after: Optional[int] = None,
) -> str:
    """
    Returns one of: best, strong, inaccuracy, mistake, blunder, book/unknown.
    Perspective: the side that just moved. We use White-perspective scores
    and flip the delta if Black moved (caller should pass scores consistently
    from White's view and set flipped=True when Black moved – see below).
    """
    if is_best:
        return "best"
    if score_before_cp is None or score_after_cp is None:
        return "unknown"
    # delta from mover's perspective: positive = improved for mover
    # Caller passes (before, after) both White-centric; we need mover color.
    # For simplicity, treat loss of eval for White as bad if White moved.
    # The UI can pass adjusted values; here we use raw drop magnitude.
    drop = score_before_cp - score_after_cp  # positive drop = worse for White
    # Without mover color we only grade magnitude of swing
    mag = abs(score_after_cp - score_before_cp)
    if mag < 30:
        return "strong"
    if mag < 80:
        return "inaccuracy"
    if mag < 200:
        return "mistake"
    return "blunder"


def classify_for_side(
    score_before_cp: Optional[int],
    score_after_cp: Optional[int],
    white_moved: bool,
    is_best: bool = False,
) -> str:
    if is_best:
        return "best"
    if score_before_cp is None or score_after_cp is None:
        return "unknown"
    # Change from mover's point of view
    if white_moved:
        change = score_after_cp - score_before_cp
    else:
        change = score_before_cp - score_after_cp
    # positive change = improved for mover
    if change >= -20:
        return "strong"
    if change >= -80:
        return "inaccuracy"
    if change >= -200:
        return "mistake"
    return "blunder"
