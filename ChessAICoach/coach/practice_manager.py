"""
Simple practice exercises – legal move validation and feedback.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional
import chess


@dataclass
class PracticeExercise:
    id: str
    title: str
    fen: str
    prompt: str
    goal: str  # "any_legal" | "capture" | "check" | "specific"
    target_uci: Optional[str] = None  # for specific
    hint: str = ""


BASIC_EXERCISES: List[PracticeExercise] = [
    PracticeExercise(
        id="pawn_e4",
        title="Push a center pawn",
        fen=chess.STARTING_FEN,
        prompt="Move a white pawn toward the center.",
        goal="specific",
        target_uci="e2e4",
        hint="The pawn in front of your king can step two squares to e4.",
    ),
    PracticeExercise(
        id="knight_f3",
        title="Develop a knight",
        fen=chess.STARTING_FEN,
        prompt="Develop your king-side knight.",
        goal="specific",
        target_uci="g1f3",
        hint="Knights like the f3 square in the opening.",
    ),
    PracticeExercise(
        id="any_legal",
        title="Make any legal move",
        fen=chess.STARTING_FEN,
        prompt="Play any legal move for White.",
        goal="any_legal",
        hint="Click a piece, then a square it can legally move to.",
    ),
]


class PracticeManager:
    def __init__(self, exercises: Optional[List[PracticeExercise]] = None):
        self.exercises = exercises or list(BASIC_EXERCISES)
        self.index = 0

    def current(self) -> PracticeExercise:
        return self.exercises[self.index % len(self.exercises)]

    def next(self) -> PracticeExercise:
        self.index = (self.index + 1) % len(self.exercises)
        return self.current()

    def check_move(self, uci: str) -> dict:
        ex = self.current()
        board = chess.Board(ex.fen)
        try:
            move = chess.Move.from_uci(uci)
        except ValueError:
            return {"ok": False, "msg": "That is not a valid move format.", "encouragement": "Try again."}
        if move not in board.legal_moves:
            return {
                "ok": False,
                "msg": "That move is not legal in this position.",
                "encouragement": "Check how the piece moves, then try another square.",
            }
        if ex.goal == "any_legal":
            return {"ok": True, "msg": "Legal move – well done!", "encouragement": "Nice."}
        if ex.goal == "specific" and ex.target_uci:
            if move.uci() == ex.target_uci:
                return {"ok": True, "msg": "Correct – that is the move we wanted.", "encouragement": "Great job!"}
            return {
                "ok": False,
                "msg": f"Legal, but not the target move. Hint: {ex.hint}",
                "encouragement": "Keep trying – you found a legal move.",
            }
        return {"ok": True, "msg": "Accepted.", "encouragement": "Good."}
