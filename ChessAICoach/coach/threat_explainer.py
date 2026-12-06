"""
Plain-language threat explanations from a ThreatReport / board.
Never invent threats that are not on the board.
"""

from __future__ import annotations
from typing import List
import chess

from engine.threat_analyzer import ThreatReport, analyze_threats


def explain_threats(board: chess.Board, report: ThreatReport | None = None) -> List[str]:
    report = report or analyze_threats(board)
    lines: List[str] = []
    lines.append(f"Material: {report.material_imbalance}.")
    if board.is_checkmate():
        lines.append("The game is over – checkmate.")
        return lines
    if board.is_check():
        lines.append(
            "Your king is in check. You must get out of check by moving the king, "
            "capturing the attacker, or blocking the attack."
        )
    if report.hanging:
        lines.append(
            "Hanging pieces (attacked and not defended): " + ", ".join(report.hanging) + ". "
            "Consider protecting or moving them."
        )
    elif report.attacked_my_pieces:
        lines.append(
            "Pieces under attack (may still be defended): "
            + ", ".join(report.attacked_my_pieces[:6]) + "."
        )
    for note in report.notes[:3]:
        lines.append(note)
    if len(lines) == 1:
        lines.append("No immediate crisis detected – keep developing and watch for attacks.")
    return lines
