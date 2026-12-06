"""
Lightweight threat / tactics overview using python-chess only
(and optional engine PV tips). Does not invent speculative threats.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional, Set
import chess


@dataclass
class ThreatReport:
    hanging: List[str] = field(default_factory=list)          # piece on square can be captured for free-ish
    attacked_my_pieces: List[str] = field(default_factory=list)
    checking_moves: List[str] = field(default_factory=list)   # opponent checks if it were their turn... carefully
    material_white: int = 0
    material_black: int = 0
    material_imbalance: str = "equal"
    notes: List[str] = field(default_factory=list)


_PIECE_VALUES = {
    chess.PAWN: 1,
    chess.KNIGHT: 3,
    chess.BISHOP: 3,
    chess.ROOK: 5,
    chess.QUEEN: 9,
    chess.KING: 0,
}


def _material(board: chess.Board, color: chess.Color) -> int:
    total = 0
    for pt, val in _PIECE_VALUES.items():
        total += len(board.pieces(pt, color)) * val
    return total


def analyze_threats(board: chess.Board) -> ThreatReport:
    """
    Immediate, concrete observations only.
    'Hanging' = piece attacked by opponent and not defended, or of higher value
    than the cheapest attacker (simplified).
    """
    report = ThreatReport()
    report.material_white = _material(board, chess.WHITE)
    report.material_black = _material(board, chess.BLACK)
    diff = report.material_white - report.material_black
    if abs(diff) < 1:
        report.material_imbalance = "equal material"
    elif diff > 0:
        report.material_imbalance = f"White up {diff} point(s)"
    else:
        report.material_imbalance = f"Black up {abs(diff)} point(s)"

    us = board.turn
    them = not us

    # Pieces of side to move that are attacked
    for sq in chess.SQUARES:
        piece = board.piece_at(sq)
        if piece is None or piece.color != us:
            continue
        if board.is_attacked_by(them, sq):
            name = f"{piece.symbol().upper() if piece.color == chess.WHITE else piece.symbol()}{chess.square_name(sq)}"
            report.attacked_my_pieces.append(name)
            # Simple hanging: not defended
            if not board.is_attacked_by(us, sq):
                report.hanging.append(name)

    if board.is_check():
        report.notes.append("You are in check – you must resolve it.")

    if board.is_checkmate():
        report.notes.append("Checkmate.")
    elif board.is_stalemate():
        report.notes.append("Stalemate.")

    # Legal captures available to side to move (opportunities, not threats)
    captures = []
    for move in board.legal_moves:
        if board.is_capture(move):
            captures.append(board.san(move))
    if captures:
        report.notes.append(
            "Immediate captures available: " + ", ".join(captures[:6])
            + ("…" if len(captures) > 6 else "")
        )

    return report
