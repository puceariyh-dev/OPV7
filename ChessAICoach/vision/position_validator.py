"""
Validate a recognized position against chess rules and assign confidence.
"""

from __future__ import annotations

from typing import List, Tuple, Optional
import chess

from config import CONFIG


def codes_to_fen(piece_codes: List[str], white_to_move: bool = True) -> str:
    """
    Convert a list of 64 FEN-style codes (a1..h8 order) into a FEN string.
    piece_codes[0] = a1, piece_codes[7] = h1, ..., piece_codes[63] = h8.
    Castling rights are only claimed when king and rook are on their home squares.
    """
    ranks = []
    for rank in range(7, -1, -1):  # rank 8 to rank 1
        empty = 0
        row = ""
        for file in range(8):
            idx = rank * 8 + file
            code = piece_codes[idx] if idx < len(piece_codes) else "."
            if code == "." or code == "":
                empty += 1
            else:
                if empty:
                    row += str(empty)
                    empty = 0
                row += code
        if empty:
            row += str(empty)
        ranks.append(row)
    board_part = "/".join(ranks)
    side = "w" if white_to_move else "b"

    # Conservative castling rights (only if pieces are still on home squares)
    castling = ""
    if len(piece_codes) == 64:
        if piece_codes[4] == "K" and piece_codes[7] == "R":
            castling += "K"
        if piece_codes[4] == "K" and piece_codes[0] == "R":
            castling += "Q"
        if piece_codes[60] == "k" and piece_codes[63] == "r":
            castling += "k"
        if piece_codes[60] == "k" and piece_codes[56] == "r":
            castling += "q"
    if not castling:
        castling = "-"

    return f"{board_part} {side} {castling} - 0 1"


def validate_position(
    piece_codes: List[str],
    confidences: List[float],
    white_to_move: bool = True,
) -> Tuple[bool, str, List[int]]:
    """
    Returns (is_valid, fen_or_error, low_confidence_indices).
    """
    low_conf = [
        i for i, c in enumerate(confidences)
        if c < CONFIG.vision.confidence_threshold
    ]

    if len(piece_codes) != 64:
        return False, "Expected 64 squares", low_conf

    # Basic piece counts
    white_kings = piece_codes.count("K")
    black_kings = piece_codes.count("k")
    if white_kings != 1 or black_kings != 1:
        return False, f"Invalid king count (white={white_kings}, black={black_kings})", low_conf

    fen = codes_to_fen(piece_codes, white_to_move)
    try:
        board = chess.Board(fen)
        # is_valid() is strict (castling, check, etc.). For recognition we
        # accept any position that parses and has exactly one king per side.
        status = board.status()
        # Ignore pure castling-rights issues for Phase 2 recognition
        if status & ~chess.STATUS_BAD_CASTLING_RIGHTS:
            # Still allow if the only problems are mild
            if status & (
                chess.STATUS_NO_WHITE_KING
                | chess.STATUS_NO_BLACK_KING
                | chess.STATUS_TOO_MANY_KINGS
                | chess.STATUS_TOO_MANY_WHITE_PAWNS
                | chess.STATUS_TOO_MANY_BLACK_PAWNS
                | chess.STATUS_PAWNS_ON_BACKRANK
            ):
                return False, f"Illegal material/layout (status={status})", low_conf
    except Exception as e:
        return False, f"FEN parse error: {e}", low_conf

    return True, fen, low_conf


def fen_to_codes(fen: str) -> List[str]:
    """Convert FEN board part back to 64 codes in a1..h8 order."""
    board = chess.Board(fen)
    codes = ["."] * 64
    for sq in chess.SQUARES:
        piece = board.piece_at(sq)
        if piece is None:
            codes[sq] = "."
        else:
            codes[sq] = piece.symbol()
    return codes
