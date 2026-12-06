"""
End-to-end integration tests (no GUI).
Requires Stockfish binary for analysis portion.
"""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path

import chess

ROOT = Path(__file__).parent.parent.resolve()
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from config import CONFIG, APP_VERSION
from chesslib.board_manager import BoardManager
from chesslib.game_controller import GameController
from chesslib.move_detector import detect_move
from vision.recognition_pipeline import RecognitionResult
from coach.move_explainer import build_teaching_card
from coach.learning_progress import LearningProgress

STOCKFISH = os.environ.get("STOCKFISH_PATH") or "/tmp/stockfish_bin"
HAS_SF = Path(STOCKFISH).is_file()


def _result(codes, conf=0.9):
    r = RecognitionResult(success=True)
    r.codes = list(codes)
    r.confidences = [conf] * 64
    r.low_confidence_indices = []
    return r


def test_version():
    assert APP_VERSION


def test_move_pipeline_without_engine():
    gc = GameController(stability_required=1, min_mean_confidence=0.3)
    start = BoardManager().get_codes()
    gc.on_recognition(_result(start))
    assert gc.synced
    after = BoardManager()
    after.push_move(chess.Move.from_uci("e2e4"))
    pending = gc.on_recognition(_result(after.get_codes()))
    assert pending is not None
    assert pending.detection.san == "e4"
    assert gc.confirm_pending()
    assert gc.board.san_history[-1] == "e4"
    # second move
    after2 = BoardManager(gc.board.fen())
    after2.push_move(chess.Move.from_uci("e7e5"))
    # feed from white's board state after e4 – opponent plays e5
    pending2 = gc.on_recognition(_result(after2.get_codes()))
    assert pending2 is not None
    assert gc.confirm_pending()
    assert len(gc.board.san_history) == 2


def test_teaching_matches_board():
    board = chess.Board()
    move = chess.Move.from_uci("g1f3")
    card = build_teaching_card(board, move, score_cp=25)
    assert "G1" in card["from"]
    assert "F3" in card["to"]
    assert "knight" in card["piece"]
    assert len(card["steps"]) == 6


def test_progress_file(tmp_path):
    p = LearningProgress(path=tmp_path / "p.json")
    p.complete_lesson("pawn")
    p2 = LearningProgress(path=tmp_path / "p.json")
    assert "pawn" in p2.data["lessons_completed"]


def test_engine_integration():
    if not HAS_SF:
        print("SKIP engine integration – no Stockfish binary")
        return
    CONFIG.engine.path = STOCKFISH
    CONFIG.engine.threads = 1
    CONFIG.engine.hash_mb = 32
    from engine.position_analyzer import PositionAnalyzer
    a = PositionAnalyzer()
    board = chess.Board()
    t0 = time.time()
    res = a.analyze_sync(board, "BEGINNER")
    elapsed = time.time() - t0
    assert res.success
    assert res.best.move in board.legal_moves
    assert elapsed < 5.0
    a.engine.stop()


if __name__ == "__main__":
    test_version()
    test_move_pipeline_without_engine()
    test_teaching_matches_board()
    test_progress_file(Path("/tmp"))
    test_engine_integration()
    print("Integration tests passed.")
