"""
Phase 6 tests – teaching explanations, lessons, practice, progress.
"""

from __future__ import annotations

import sys
from pathlib import Path

import chess

ROOT = Path(__file__).parent.parent.resolve()
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from coach.move_explainer import explain_move, explain_opponent_move, build_teaching_card
from coach.piece_lessons import get_piece_lesson, list_piece_lessons
from coach.evaluation_explainer import explain_evaluation
from coach.threat_explainer import explain_threats
from coach.move_classifier import classify_for_side
from coach.opening_teacher import opening_tips_for_position
from coach.practice_manager import PracticeManager
from coach.learning_progress import LearningProgress


def test_all_piece_lessons():
    names = list_piece_lessons()
    assert set(names) >= {"pawn", "knight", "bishop", "rook", "queen", "king"}
    for n in names:
        les = get_piece_lesson(n)
        assert les["title"]
        assert les["how"]


def test_explain_starting_knight():
    board = chess.Board()
    move = chess.Move.from_uci("g1f3")
    d = explain_move(board, move, score_cp=40, is_best=True)
    assert "knight" in d["piece"].lower()
    assert "G1" in d["from"] and "F3" in d["to"]
    assert "L-shape" in d["how"] or "L-shaped" in d["how"] or "knight" in d["how"].lower()
    assert d["what"]
    assert d["why"]


def test_teaching_card_steps():
    board = chess.Board()
    move = chess.Move.from_uci("e2e4")
    card = build_teaching_card(board, move, score_cp=30)
    assert len(card["steps"]) == 6
    assert "pawn" in card["piece"]


def test_castling_explanation():
    board = chess.Board("r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1")
    move = chess.Move.from_uci("e1g1")
    d = explain_move(board, move, is_best=True)
    assert "Castle" in d["title"] or "castle" in d["what"].lower()


def test_opponent_explanation():
    board = chess.Board()
    board.push_uci("e2e4")
    move = chess.Move.from_uci("e7e5")
    d = explain_opponent_move(board, move)
    assert "opponent" in d["summary"].lower()
    assert "E7" in d["summary"] or "e5" in d["summary"].lower()


def test_evaluation_words():
    assert "equal" in explain_evaluation(0).lower() or "balanced" in explain_evaluation(0).lower()
    assert "White" in explain_evaluation(200)
    assert "Black" in explain_evaluation(-200)
    assert "checkmate" in explain_evaluation(None, mate=2).lower()


def test_threat_lines():
    board = chess.Board()
    lines = explain_threats(board)
    assert lines
    assert any("Material" in L or "material" in L.lower() for L in lines)


def test_classifier():
    assert classify_for_side(50, 50, True, is_best=True) == "best"
    assert classify_for_side(100, 90, True) == "strong"
    assert classify_for_side(100, -150, True) in ("mistake", "blunder")


def test_opening_tips():
    tips = opening_tips_for_position(chess.Board())
    assert tips
    assert any("center" in t.lower() for t in tips)


def test_practice_legal():
    pm = PracticeManager()
    r = pm.check_move("e2e4")
    # first exercise may be specific e2e4
    assert "ok" in r
    r2 = pm.check_move("e2e5")  # illegal
    assert r2["ok"] is False


def test_progress_persistence(tmp_path):
    p = LearningProgress(path=tmp_path / "prog.json")
    p.complete_lesson("knight")
    p.record_practice(True)
    p.record_explanation()
    p2 = LearningProgress(path=tmp_path / "prog.json")
    assert "knight" in p2.data["lessons_completed"]
    assert p2.data["practice_correct"] == 1
    assert p2.data["moves_explained"] == 1


if __name__ == "__main__":
    test_all_piece_lessons()
    test_explain_starting_knight()
    test_teaching_card_steps()
    test_castling_explanation()
    test_opponent_explanation()
    test_evaluation_words()
    test_threat_lines()
    test_classifier()
    test_opening_tips()
    test_practice_legal()
    test_progress_persistence(Path("/tmp"))
    print("All Phase-6 automated tests passed.")
