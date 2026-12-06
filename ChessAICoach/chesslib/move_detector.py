"""
Detect the move between two successive board states.
Always validates candidates with python-chess legal moves.
Never invents a move from raw square differences alone.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional, Tuple
import chess

from chesslib.board_manager import BoardManager


@dataclass
class MoveDetectionResult:
    move: Optional[chess.Move]
    reason: str
    candidates: List[chess.Move]
    changed_squares: List[int]
    san: str = ""
    is_capture: bool = False
    is_castle: bool = False
    is_en_passant: bool = False
    is_promotion: bool = False
    captured_piece: Optional[str] = None


def find_changed_squares(
    old_codes: List[str],
    new_codes: List[str],
) -> List[int]:
    changed = []
    for i in range(min(len(old_codes), len(new_codes))):
        if old_codes[i] != new_codes[i]:
            changed.append(i)
    return changed


def _codes_after_move(board: chess.Board, move: chess.Move) -> List[str]:
    temp = board.copy()
    temp.push(move)
    codes = ["."] * 64
    for sq in chess.SQUARES:
        p = temp.piece_at(sq)
        codes[sq] = p.symbol() if p else "."
    return codes


def detect_move(
    old_board: BoardManager,
    new_codes: List[str],
) -> MoveDetectionResult:
    """
    Find the legal move that explains the difference between the
    authoritative board and a newly recognized piece list.
    """
    old_codes = old_board.get_codes()
    changed = find_changed_squares(old_codes, new_codes)

    empty = MoveDetectionResult(
        move=None,
        reason="no_change",
        candidates=[],
        changed_squares=changed,
    )
    if not changed:
        return empty

    # Exact match: legal move whose resulting board equals new_codes
    candidates: List[chess.Move] = []
    for move in old_board.legal_moves():
        if _codes_after_move(old_board.board, move) == new_codes:
            candidates.append(move)

    if len(candidates) == 1:
        return _build_result(old_board, candidates[0], "exact_match", candidates, changed)

    if len(candidates) > 1:
        refined = [
            m for m in candidates
            if m.from_square in changed or m.to_square in changed
        ]
        if len(refined) == 1:
            return _build_result(old_board, refined[0], "refined_match", refined, changed)
        return MoveDetectionResult(
            move=None,
            reason=f"ambiguous:{len(candidates)}",
            candidates=candidates,
            changed_squares=changed,
        )

    # Heuristic: legal moves that touch the changed squares
    possible: List[chess.Move] = []
    for move in old_board.legal_moves():
        touches = {move.from_square, move.to_square}
        # Castling also moves a rook
        if old_board.board.is_castling(move):
            if old_board.board.is_kingside_castling(move):
                rook_from = chess.H1 if old_board.board.turn == chess.WHITE else chess.H8
                rook_to = chess.F1 if old_board.board.turn == chess.WHITE else chess.F8
            else:
                rook_from = chess.A1 if old_board.board.turn == chess.WHITE else chess.A8
                rook_to = chess.D1 if old_board.board.turn == chess.WHITE else chess.D8
            touches.update({rook_from, rook_to})
        if touches & set(changed):
            possible.append(move)

    if len(possible) == 1:
        return _build_result(old_board, possible[0], "heuristic_match", possible, changed)

    if len(possible) > 1:
        return MoveDetectionResult(
            move=None,
            reason=f"ambiguous_heuristic:{len(possible)}",
            candidates=possible,
            changed_squares=changed,
        )

    return MoveDetectionResult(
        move=None,
        reason="no_legal_move_explains_change",
        candidates=[],
        changed_squares=changed,
    )


def _build_result(
    board_mgr: BoardManager,
    move: chess.Move,
    reason: str,
    candidates: List[chess.Move],
    changed: List[int],
) -> MoveDetectionResult:
    board = board_mgr.board
    san = board.san(move)
    is_capture = board.is_capture(move)
    is_castle = board.is_castling(move)
    is_ep = board.is_en_passant(move)
    is_promo = move.promotion is not None
    captured = None
    if is_capture:
        if is_ep:
            captured = "p" if board.turn == chess.WHITE else "P"
        else:
            p = board.piece_at(move.to_square)
            captured = p.symbol() if p else None
    return MoveDetectionResult(
        move=move,
        reason=reason,
        candidates=candidates,
        changed_squares=changed,
        san=san,
        is_capture=is_capture,
        is_castle=is_castle,
        is_en_passant=is_ep,
        is_promotion=is_promo,
        captured_piece=captured,
    )
