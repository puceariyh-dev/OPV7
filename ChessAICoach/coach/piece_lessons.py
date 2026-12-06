"""
Interactive-style lessons for each piece – plain language.
"""

from __future__ import annotations
from typing import Dict, List

PIECE_LESSONS: Dict[str, Dict[str, str]] = {
    "pawn": {
        "title": "The Pawn",
        "how": (
            "Pawns move straight forward one square. "
            "On their first move they may move two squares. "
            "They capture one square diagonally forward. "
            "They cannot move backward."
        ),
        "special": (
            "Promotion: when a pawn reaches the last rank it becomes a queen, rook, bishop, or knight.\n"
            "En passant: a special capture against a pawn that just moved two squares."
        ),
        "tip": "Use pawns to control the center (d4, e4, d5, e5) and open lines for your pieces.",
    },
    "knight": {
        "title": "The Knight",
        "how": (
            "The knight moves in an L-shape: two squares in one direction, then one square sideways. "
            "It is the only piece that can jump over others."
        ),
        "special": "Knights are strong in closed positions and excellent at forking two pieces at once.",
        "tip": "Develop knights toward the center early (Nf3, Nc3, Nf6, Nc6).",
    },
    "bishop": {
        "title": "The Bishop",
        "how": (
            "The bishop moves any number of empty squares diagonally. "
            "Each bishop stays on one color of square for the whole game."
        ),
        "special": "A pair of bishops can be very strong on an open board.",
        "tip": "Place bishops on open diagonals aimed at the opponent's position.",
    },
    "rook": {
        "title": "The Rook",
        "how": (
            "The rook moves any number of empty squares horizontally or vertically. "
            "It cannot jump over pieces."
        ),
        "special": "Two rooks on an open file are a powerful attacking force. Rooks also take part in castling.",
        "tip": "Connect your rooks after castling and put them on open files.",
    },
    "queen": {
        "title": "The Queen",
        "how": (
            "The queen moves any number of empty squares horizontally, vertically, or diagonally. "
            "It is the most powerful piece."
        ),
        "special": "Bringing the queen out too early can let the opponent gain time by attacking it.",
        "tip": "Develop minor pieces first; use the queen when the position is ready.",
    },
    "king": {
        "title": "The King",
        "how": (
            "The king moves one square in any direction. "
            "It cannot move into check (a square attacked by the opponent)."
        ),
        "special": (
            "Castling: move the king two squares toward a rook and jump the rook to the other side. "
            "You may castle only if neither piece has moved, the path is empty, and you are not in check."
        ),
        "tip": "Protect the king early. A safe king lets you attack elsewhere.",
    },
}


def list_piece_lessons() -> List[str]:
    return list(PIECE_LESSONS.keys())


def get_piece_lesson(name: str) -> Dict[str, str]:
    return PIECE_LESSONS.get(name.lower(), {
        "title": "Unknown piece",
        "how": "",
        "special": "",
        "tip": "",
    })
