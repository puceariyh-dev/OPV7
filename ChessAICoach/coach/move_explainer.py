"""
Beginner-friendly move explanations – rule-based, no LLM.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Any
import chess

from coach.evaluation_explainer import explain_evaluation

PIECE_NAMES = {
    chess.PAWN: "pawn",
    chess.KNIGHT: "knight",
    chess.BISHOP: "bishop",
    chess.ROOK: "rook",
    chess.QUEEN: "queen",
    chess.KING: "king",
}

PIECE_HOW = {
    chess.PAWN: (
        "A pawn usually moves straight forward one square. "
        "From its starting row it may move two squares. "
        "It captures one square diagonally forward. Pawns never move backward."
    ),
    chess.KNIGHT: (
        "A knight moves in an L-shape: two squares in one direction, "
        "then one square sideways. Knights can jump over other pieces."
    ),
    chess.BISHOP: (
        "A bishop moves any number of empty squares diagonally. "
        "It always stays on the same color of square."
    ),
    chess.ROOK: (
        "A rook moves any number of empty squares horizontally or vertically. "
        "It cannot jump over other pieces."
    ),
    chess.QUEEN: (
        "A queen moves any number of empty squares horizontally, vertically, or diagonally. "
        "It combines the power of a rook and a bishop."
    ),
    chess.KING: (
        "A king moves one square in any direction. "
        "It cannot move onto a square attacked by the opponent. "
        "Castling is a special king-and-rook move used to protect the king."
    ),
}


def _sq(sq: int) -> str:
    return chess.square_name(sq).upper()


def _piece_label(piece: chess.Piece) -> str:
    color = "white" if piece.color == chess.WHITE else "black"
    return f"{color} {PIECE_NAMES.get(piece.piece_type, 'piece')}"


def explain_move(
    board: chess.Board,
    move: chess.Move,
    score_cp: Optional[int] = None,
    mate: Optional[int] = None,
    is_best: bool = True,
    level: str = "BEGINNER",
) -> Dict[str, str]:
    piece = board.piece_at(move.from_square)
    if piece is None:
        return {
            "title": "Unknown move",
            "what": "Could not identify the piece on the starting square.",
            "how": "", "why": "", "watch": "", "lesson": "",
            "san": "", "from": "", "to": "", "piece": "",
        }

    name = _piece_label(piece)
    fr, to = _sq(move.from_square), _sq(move.to_square)
    san = board.san(move)

    is_capture = board.is_capture(move)
    is_castle = board.is_castling(move)
    is_ep = board.is_en_passant(move)
    is_promo = move.promotion is not None
    tmp = board.copy(stack=False)
    tmp.push(move)
    gives_check = tmp.is_check()
    is_mate = tmp.is_checkmate()

    if is_castle:
        side = "king-side" if board.is_kingside_castling(move) else "queen-side"
        title = f"{'BEST MOVE' if is_best else 'CANDIDATE'}: Castle ({side})"
        what = (
            "Castling: move your king two squares toward a rook, and place that rook "
            "on the square the king crossed. This protects your king and activates a rook."
        )
    else:
        title = f"{'BEST MOVE' if is_best else 'CANDIDATE'}: {name.title()} {fr} → {to}  ({san})"
        if is_promo:
            promo_name = PIECE_NAMES.get(move.promotion or chess.QUEEN, "queen")
            what = (
                f"Move your {name} from {fr} to {to}. "
                f"When a pawn reaches the last rank it becomes a {promo_name} (promotion)."
            )
        elif is_capture or is_ep:
            what = f"Move your {name} from {fr} to {to} and capture the opponent piece there."
        else:
            what = f"Move your {name} from {fr} to {to}."

    how = PIECE_HOW.get(piece.piece_type, "Move the piece according to its rules.")

    why_parts = []
    if is_best:
        why_parts.append("The chess engine ranks this as the strongest move here.")
    if is_mate:
        why_parts.append("This forces checkmate – the opponent has no escape.")
    elif gives_check:
        why_parts.append("This puts the opponent king in check – they must respond.")
    if is_capture or is_ep:
        why_parts.append("You win material by capturing.")
    if piece.piece_type in (chess.KNIGHT, chess.BISHOP) and board.fullmove_number <= 12:
        why_parts.append("This develops a piece toward a more active square.")
    if piece.piece_type == chess.PAWN and chess.square_file(move.to_square) in (3, 4):
        why_parts.append("This helps claim space toward the center.")
    if is_castle:
        why_parts.append("Castling improves king safety.")
    if score_cp is not None or mate is not None:
        why_parts.append(explain_evaluation(score_cp, mate, short=True))
    if not why_parts:
        why_parts.append("This move fits the needs of the position according to the engine.")
    why = " ".join(why_parts)

    watch = (
        "After you move, check which of your pieces the opponent can attack. "
        "Keep your king safe."
    )
    if gives_check and not is_mate:
        watch = "You are giving check – the opponent must get out of check first."

    if is_castle:
        lesson = "Lesson: castle early when safe. A king stuck in the center is easier to attack."
    elif is_promo:
        lesson = "Lesson: promoting a pawn into a queen is often decisive."
    elif piece.piece_type == chess.KNIGHT:
        lesson = "Lesson: develop knights toward the center (F3, C3, F6, C6) so they control more squares."
    elif piece.piece_type == chess.BISHOP:
        lesson = "Lesson: bishops need open diagonals – avoid blocking them with your own pawns."
    elif is_capture:
        lesson = "Lesson: before you capture, check whether the opponent can capture back. Count the values."
    else:
        lesson = "Lesson: every move should have a purpose – develop, control the center, safety, or a real threat."

    return {
        "title": title, "what": what, "how": how, "why": why,
        "watch": watch, "lesson": lesson, "san": san,
        "from": fr, "to": to, "piece": name,
    }


def explain_opponent_move(board_before: chess.Board, move: chess.Move) -> Dict[str, str]:
    piece = board_before.piece_at(move.from_square)
    if piece is None:
        return {"summary": "Opponent moved a piece.", "detail": "", "threat": ""}
    name = _piece_label(piece)
    fr, to = _sq(move.from_square), _sq(move.to_square)
    san = board_before.san(move)
    is_capture = board_before.is_capture(move)
    after = board_before.copy(stack=False)
    after.push(move)

    summary = f"Your opponent moved their {name} from {fr} to {to}"
    if is_capture:
        summary += " and captured one of your pieces"
    summary += f" ({san})."

    detail = PIECE_HOW.get(piece.piece_type, "")
    if after.is_checkmate():
        detail += " This is checkmate – the game is over."
    elif after.is_check():
        detail += " This puts your king in check – you must resolve the check now."

    us = after.turn
    attacked = []
    for sq in chess.SQUARES:
        p = after.piece_at(sq)
        if p and p.color == us and after.is_attacked_by(not us, sq):
            attacked.append(f"{_piece_label(p)} on {_sq(sq)}")
    threat = ""
    if attacked:
        threat = "Your pieces under attack now: " + ", ".join(attacked[:5])
        if len(attacked) > 5:
            threat += "…"

    return {"summary": summary, "detail": detail, "threat": threat}


def build_teaching_card(
    board: chess.Board,
    move: chess.Move,
    score_cp: Optional[int] = None,
    mate: Optional[int] = None,
    level: str = "BEGINNER",
) -> Dict[str, Any]:
    base = explain_move(board, move, score_cp, mate, is_best=True, level=level)
    steps = [
        {"title": "Step 1 — Find your piece", "text": f"Look for your {base['piece']} on square {base['from']}."},
        {"title": "Step 2 — How this piece moves", "text": base["how"]},
        {"title": "Step 3 — Where it goes", "text": base["what"]},
        {"title": "Step 4 — Why this is good", "text": base["why"]},
        {"title": "Step 5 — What to watch", "text": base["watch"]},
        {"title": "Step 6 — Lesson to remember", "text": base["lesson"]},
    ]
    return {**base, "steps": steps, "level": level}
