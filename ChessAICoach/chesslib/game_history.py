"""
PGN / move-history helpers.
"""

from __future__ import annotations

from chesslib.board_manager import BoardManager


def export_pgn(
    board_mgr: BoardManager,
    white: str = "Player",
    black: str = "Opponent",
    event: str = "Chess AI Coach Session",
) -> str:
    return board_mgr.to_pgn(white=white, black=black, event=event)


def import_pgn(pgn_text: str) -> BoardManager:
    mgr = BoardManager()
    mgr.load_pgn(pgn_text)
    return mgr
