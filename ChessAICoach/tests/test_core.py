"""
Basic unit tests – run with: python -m pytest tests/ -v
or simply: python tests/test_core.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent.resolve()
sys.path.insert(0, str(ROOT))

import chess
from chesslib.board_manager import BoardManager
from chesslib.move_detector import detect_move, find_changed_squares
from vision.position_validator import codes_to_fen, fen_to_codes, validate_position
from vision.square_extractor import square_index_to_name, name_to_square_index
from coach.move_explainer import explain_move
from coach.threat_analyzer import analyze_threats
from engine.evaluation import score_to_text


def test_square_names():
    assert square_index_to_name(0) == "a1"
    assert square_index_to_name(7) == "h1"
    assert square_index_to_name(63) == "h8"
    assert name_to_square_index("e4") == 28
    print("OK square names")


def test_starting_fen():
    mgr = BoardManager()
    codes = mgr.get_codes()
    assert len(codes) == 64
    assert codes[0] == "R"   # a1
    assert codes[4] == "K"   # e1
    assert codes[63] == "r"  # h8
    print("OK starting position codes")


def test_codes_roundtrip():
    mgr = BoardManager()
    codes = mgr.get_codes()
    fen = codes_to_fen(codes, True)
    board = chess.Board(fen)
    assert board.piece_at(chess.E1).symbol() == "K"
    back = fen_to_codes(fen)
    assert back == codes
    print("OK codes ↔ FEN roundtrip")


def test_move_detection():
    mgr = BoardManager()
    # e2e4
    e2, e4 = chess.E2, chess.E4
    old = mgr.get_codes()
    mgr.push_move(chess.Move(e2, e4))
    new = mgr.get_codes()
    changed = find_changed_squares(old, new)
    assert e2 in changed and e4 in changed

    # Reset and detect from outside
    mgr2 = BoardManager()
    move, reason = detect_move(mgr2, new)
    assert move is not None
    assert move.from_square == e2 and move.to_square == e4
    print("OK move detection e2e4")


def test_castling_detection():
    # Set up a position ready for white kingside castling
    fen = "r3k2r/pppppppp/8/8/8/8/PPPPPPPP/R3K2R w KQkq - 0 1"
    mgr = BoardManager(fen)
    old = mgr.get_codes()
    # Castle kingside
    move = chess.Move.from_uci("e1g1")
    assert move in mgr.legal_moves()
    mgr.push_move(move)
    new = mgr.get_codes()
    mgr2 = BoardManager(fen)
    detected, reason = detect_move(mgr2, new)
    assert detected is not None
    assert detected.from_square == chess.E1
    print("OK castling detection")


def test_explain_move():
    board = chess.Board()
    move = chess.Move.from_uci("e2e4")
    expl = explain_move(board, move)
    assert "pawn" in expl["what"].lower() or "Pawn" in expl["title"]
    assert expl["from"] == "E2"
    assert expl["to"] == "E4"
    print("OK move explanation")


def test_threats():
    board = chess.Board()
    threats = analyze_threats(board)
    assert "under_attack" in threats
    print("OK threat analyzer")


def test_score_text():
    assert "equal" in score_to_text(0).lower() or "roughly" in score_to_text(0).lower()
    assert "better" in score_to_text(400).lower()
    print("OK evaluation text")


def test_validate_position():
    codes = ["."] * 64
    conf = [0.9] * 64
    # Missing kings → invalid
    ok, msg, low = validate_position(codes, conf)
    assert not ok
    print("OK position validation rejects no-kings")


if __name__ == "__main__":
    test_square_names()
    test_starting_fen()
    test_codes_roundtrip()
    test_move_detection()
    test_castling_detection()
    test_explain_move()
    test_threats()
    test_score_text()
    test_validate_position()
    print("\n=== All core tests passed ===")
