"""
Static beginner chess lessons – short, clear, no jargon.
"""

from __future__ import annotations

from typing import Dict, List

LESSONS: Dict[str, Dict[str, str]] = {
    "pieces": {
        "title": "The Chess Pieces",
        "body": (
            "There are six types of pieces:\n"
            "• King – the most important. Protect it at all costs.\n"
            "• Queen – the strongest piece. Moves any number of squares in any direction.\n"
            "• Rook – moves any number of squares horizontally or vertically.\n"
            "• Bishop – moves any number of squares diagonally.\n"
            "• Knight – moves in an L-shape and can jump over pieces.\n"
            "• Pawn – moves forward one square (two on its first move). Captures diagonally."
        ),
    },
    "how_pieces_move": {
        "title": "How Each Piece Moves",
        "body": (
            "King: one square any direction.\n"
            "Queen: any direction, any distance.\n"
            "Rook: horizontal or vertical, any distance.\n"
            "Bishop: diagonal only, any distance.\n"
            "Knight: two steps one way + one step sideways (L-shape). Jumps over pieces.\n"
            "Pawn: forward one (or two from start). Captures one square diagonally forward."
        ),
    },
    "check_checkmate": {
        "title": "Check and Checkmate",
        "body": (
            "Check: your king is under attack. You must get out of check on this turn.\n"
            "Ways out of check:\n"
            "1. Move the king to a safe square.\n"
            "2. Capture the attacking piece.\n"
            "3. Block the attack with one of your pieces.\n\n"
            "Checkmate: the king is in check and there is no legal way to escape. The game is over."
        ),
    },
    "castling": {
        "title": "Castling",
        "body": (
            "Castling is a special move that protects your king and activates a rook.\n"
            "Rules:\n"
            "• Neither the king nor the rook has moved yet.\n"
            "• The squares between them are empty.\n"
            "• The king is not in check, and does not pass through or land on an attacked square.\n\n"
            "Kingside castling: king moves two squares toward the h-file rook.\n"
            "Queenside castling: king moves two squares toward the a-file rook."
        ),
    },
    "en_passant": {
        "title": "En Passant",
        "body": (
            "En passant is a special pawn capture.\n"
            "If an opponent's pawn jumps two squares forward and lands beside your pawn, "
            "you may capture it as if it had only moved one square. "
            "You must do this on the very next move or the right is lost."
        ),
    },
    "promotion": {
        "title": "Pawn Promotion",
        "body": (
            "When a pawn reaches the farthest rank (8th for white, 1st for black), "
            "it is promoted. You choose a queen, rook, bishop, or knight to replace it. "
            "Almost always choose a queen – it is the strongest piece."
        ),
    },
    "opening_principles": {
        "title": "Basic Opening Principles",
        "body": (
            "1. Control the center (e4, d4, e5, d5 squares).\n"
            "2. Develop your knights and bishops early.\n"
            "3. Castle early to protect your king.\n"
            "4. Don't move the same piece many times in the opening.\n"
            "5. Don't bring the queen out too early – it can be chased.\n"
            "6. Connect your rooks (clear the back rank)."
        ),
    },
    "tactics": {
        "title": "Simple Tactical Ideas",
        "body": (
            "Fork: one piece attacks two or more enemy pieces at once (knights love forks).\n"
            "Pin: a piece cannot move because it would expose a more valuable piece behind it.\n"
            "Skewer: similar to a pin, but the more valuable piece is in front.\n"
            "Discovered attack: moving one piece reveals an attack from another.\n"
            "Always look for unprotected (hanging) pieces – they are free material."
        ),
    },
}


def list_lessons() -> List[str]:
    return list(LESSONS.keys())


def get_lesson(key: str) -> Dict[str, str]:
    return LESSONS.get(key, {"title": "Unknown", "body": "Lesson not found."})
