"""
Simple threat detection for beginners.
Highlights pieces under attack, undefended pieces, and immediate tactics.
"""

from __future__ import annotations

from typing import List, Dict, Set
import chess

from coach.move_explainer import PIECE_NAMES, square_name


def attacked_squares(board: chess.Board, color: chess.Color) -> Set[int]:
    """All squares attacked by the given color."""
    attacked = set()
    for sq in chess.SQUARES:
        if board.is_attacked_by(color, sq):
            attacked.add(sq)
    return attacked


def analyze_threats(board: chess.Board) -> Dict[str, List[str]]:
    """
    Return plain-language threat descriptions for the side to move.
    """
    us = board.turn
    them = not us

    our_pieces = []
    their_pieces = []
    for sq in chess.SQUARES:
        p = board.piece_at(sq)
        if p is None:
            continue
        if p.color == us:
            our_pieces.append((sq, p))
        else:
            their_pieces.append((sq, p))

    under_attack = []
    undefended = []
    for sq, p in our_pieces:
        if board.is_attacked_by(them, sq):
            name = PIECE_NAMES.get(p.piece_type, "piece")
            under_attack.append(f"Your {name} on {square_name(sq)} is under attack.")
            # Check if we defend it
            if not board.is_attacked_by(us, sq):
                undefended.append(f"Your {name} on {square_name(sq)} is attacked and not defended.")

    checks = []
    if board.is_check():
        checks.append("Your king is in check! You must get out of check immediately.")

    # Simple hanging pieces for the opponent (tactical opportunities)
    hanging = []
    for sq, p in their_pieces:
        if board.is_attacked_by(us, sq) and not board.is_attacked_by(them, sq):
            name = PIECE_NAMES.get(p.piece_type, "piece")
            hanging.append(f"Opponent's {name} on {square_name(sq)} is hanging (attacked and not defended).")

    return {
        "under_attack": under_attack,
        "undefended": undefended,
        "checks": checks,
        "hanging_opponent": hanging,
    }
