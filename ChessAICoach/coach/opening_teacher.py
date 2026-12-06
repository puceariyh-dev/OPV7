"""
Opening principles – context tips for early game.
"""

from __future__ import annotations
from typing import List
import chess


def opening_tips_for_position(board: chess.Board) -> List[str]:
    tips: List[str] = []
    if board.fullmove_number > 15:
        return ["You are past the early opening – focus on tactics and a clear plan."]

    tips.append("Opening goals: control the center, develop knights and bishops, protect the king.")

    # Simple development checks for white side to move as example
    if board.piece_at(chess.G1) == chess.Piece.from_symbol("N"):
        tips.append("Your knight on G1 has not moved yet – developing it to F3 is a common, strong idea.")
    if board.piece_at(chess.B1) == chess.Piece.from_symbol("N"):
        tips.append("Developing the queen-side knight (to C3) helps control the center.")

    # King still in center
    if board.king(chess.WHITE) == chess.E1 and board.fullmove_number >= 6:
        tips.append("Consider castling soon so your king is safer.")
    if board.king(chess.BLACK) == chess.E8 and board.fullmove_number >= 6:
        tips.append("Black's king is still in the center – this can become a target.")

    tips.append("Avoid moving the same piece over and over without a clear reason.")
    tips.append("Do not bring the queen out too early unless it creates a real threat.")
    return tips
