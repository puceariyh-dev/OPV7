"""
Phase 3 automated tests – move detection, game state, history, PGN/FEN.
"""

from __future__ import annotations

import sys
from pathlib import Path

import chess
import pytest

ROOT = Path(__file__).parent.parent.resolve()
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from chesslib.board_manager import BoardManager
from chesslib.move_detector import detect_move, find_changed_squares
from chesslib.game_controller import GameController
from chesslib.game_history import export_pgn, import_pgn
from vision.recognition_pipeline import RecognitionResult
from vision.square_extractor import square_index_to_name


def _codes_of(board: chess.Board) -> list:
    codes = ["."] * 64
    for sq in chess.SQUARES:
        p = board.piece_at(sq)
        codes[sq] = p.symbol() if p else "."
    return codes


def test_normal_pawn_move():
    mgr = BoardManager()
    after = BoardManager()
    after.push_move(chess.Move.from_uci("e2e4"))
    r = detect_move(mgr, after.get_codes())
    assert r.move is not None
    assert r.san == "e4"
    assert r.reason == "exact_match"


def test_knight_move():
    mgr = BoardManager()
    after = BoardManager()
    after.push_move(chess.Move.from_uci("g1f3"))
    r = detect_move(mgr, after.get_codes())
    assert r.san == "Nf3"


def test_bishop_move():
    # After e4 e5, Bc4
    mgr = BoardManager()
    for uci in ("e2e4", "e7e5"):
        mgr.push_move(chess.Move.from_uci(uci))
    after = BoardManager(mgr.fen())
    after.push_move(chess.Move.from_uci("f1c4"))
    r = detect_move(mgr, after.get_codes())
    assert r.san == "Bc4"


def test_rook_move():
    mgr = BoardManager("4k3/8/8/8/8/8/8/R3K3 w Q - 0 1")
    after = BoardManager(mgr.fen())
    after.push_move(chess.Move.from_uci("a1a8"))
    r = detect_move(mgr, after.get_codes())
    assert r.san.startswith("Ra8")  # may include + for check


def test_queen_move():
    mgr = BoardManager("4k3/8/8/8/8/8/8/3QK3 w - - 0 1")
    after = BoardManager(mgr.fen())
    after.push_move(chess.Move.from_uci("d1d5"))
    r = detect_move(mgr, after.get_codes())
    assert r.san == "Qd5"


def test_king_move():
    mgr = BoardManager("4k3/8/8/8/8/8/8/4K3 w - - 0 1")
    after = BoardManager(mgr.fen())
    after.push_move(chess.Move.from_uci("e1e2"))
    r = detect_move(mgr, after.get_codes())
    assert r.san == "Ke2"


def test_capture():
    mgr = BoardManager("4k3/8/8/3p4/4P3/8/8/4K3 w - - 0 1")
    after = BoardManager(mgr.fen())
    after.push_move(chess.Move.from_uci("e4d5"))
    r = detect_move(mgr, after.get_codes())
    assert r.is_capture
    assert "x" in r.san


def test_castling_kingside():
    mgr = BoardManager("r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1")
    after = BoardManager(mgr.fen())
    after.push_move(chess.Move.from_uci("e1g1"))
    r = detect_move(mgr, after.get_codes())
    assert r.is_castle
    assert r.san == "O-O"


def test_castling_queenside():
    mgr = BoardManager("r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1")
    after = BoardManager(mgr.fen())
    after.push_move(chess.Move.from_uci("e1c1"))
    r = detect_move(mgr, after.get_codes())
    assert r.is_castle
    assert r.san == "O-O-O"


def test_en_passant():
    mgr = BoardManager("rnbqkbnr/ppp1pppp/8/3pP3/8/8/PPPP1PPP/RNBQKBNR w KQkq d6 0 3")
    after = BoardManager(mgr.fen())
    assert after.push_move(chess.Move.from_uci("e5d6"))
    r = detect_move(mgr, after.get_codes())
    assert r.is_en_passant
    assert r.san == "exd6"


def test_promotion():
    mgr = BoardManager("8/4P3/8/8/8/8/8/4K2k w - - 0 1")
    after = BoardManager(mgr.fen())
    assert after.push_move(chess.Move.from_uci("e7e8q"))
    r = detect_move(mgr, after.get_codes())
    assert r.is_promotion
    assert "Q" in r.san or "=Q" in r.san


def test_check():
    # Rook checks king without capturing
    mgr = BoardManager("4k3/8/8/8/8/8/4R3/4K3 w - - 0 1")
    after = BoardManager(mgr.fen())
    after.push_move(chess.Move.from_uci("e2e7"))  # check, not capture
    r = detect_move(mgr, after.get_codes())
    assert r.move is not None
    after2 = BoardManager(mgr.fen())
    after2.push_move(r.move)
    assert after2.is_check() or "+" in r.san


def test_checkmate():
    board = chess.Board()
    for uci in ["e2e4", "e7e5", "d1h5", "b8c6", "f1c4", "g8f6", "h5f7"]:
        board.push(chess.Move.from_uci(uci))
    assert board.is_checkmate()
    mgr = BoardManager()
    for uci in ["e2e4", "e7e5", "d1h5", "b8c6", "f1c4", "g8f6"]:
        mgr.push_move(chess.Move.from_uci(uci))
    after_codes = _codes_of(board)
    r = detect_move(mgr, after_codes)
    assert r.move is not None
    assert mgr.push_move(r.move)
    assert mgr.is_checkmate()


def test_stalemate_status():
    mgr = BoardManager("7k/5Q2/6K1/8/8/8/8/8 b - - 0 1")
    assert mgr.is_stalemate()
    assert "Stalemate" in mgr.status_text()


def test_illegal_move_rejected():
    mgr = BoardManager()
    bad = chess.Move.from_uci("e2e5")  # illegal two-step from e2? actually e2e4 is legal; e2e5 is illegal
    assert not mgr.push_move(bad)


def test_no_change():
    mgr = BoardManager()
    r = detect_move(mgr, mgr.get_codes())
    assert r.move is None
    assert r.reason == "no_change"


def test_false_recognition_no_legal_move():
    mgr = BoardManager()
    # Corrupt many squares randomly
    codes = mgr.get_codes()
    codes[0] = "q"
    codes[1] = "q"
    codes[2] = "q"
    r = detect_move(mgr, codes)
    assert r.move is None
    assert "no_legal" in r.reason or "ambiguous" in r.reason


def test_undo_and_reset():
    mgr = BoardManager()
    mgr.push_move(chess.Move.from_uci("e2e4"))
    mgr.push_move(chess.Move.from_uci("e7e5"))
    assert len(mgr.san_history) == 2
    mgr.pop_move()
    assert len(mgr.san_history) == 1
    assert mgr.san_history[0] == "e4"
    mgr.reset()
    assert len(mgr.san_history) == 0
    assert mgr.fen().startswith("rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR")


def test_fen_import_export():
    mgr = BoardManager()
    mgr.push_move(chess.Move.from_uci("e2e4"))
    fen = mgr.fen()
    mgr2 = BoardManager()
    assert mgr2.set_from_fen(fen)
    assert mgr2.fen().split()[0] == fen.split()[0]


def test_pgn_import_export():
    mgr = BoardManager()
    for uci in ("e2e4", "e7e5", "g1f3", "b8c6"):
        mgr.push_move(chess.Move.from_uci(uci))
    pgn = export_pgn(mgr)
    assert "e4" in pgn and "Nf3" in pgn
    mgr2 = import_pgn(pgn)
    assert mgr2.san_history == mgr.san_history


def test_move_list_text():
    mgr = BoardManager()
    mgr.push_move(chess.Move.from_uci("e2e4"))
    mgr.push_move(chess.Move.from_uci("e7e5"))
    text = mgr.move_list_text()
    assert "1. e4" in text
    assert "e5" in text


def test_game_controller_stability():
    gc = GameController(stability_required=2, min_mean_confidence=0.3)
    # Build a synthetic RecognitionResult for starting position
    codes = BoardManager().get_codes()
    confs = [0.9] * 64

    def make_result(c):
        r = RecognitionResult(success=True)
        r.codes = list(c)
        r.confidences = list(confs)
        r.low_confidence_indices = []
        r.fen = "x"
        return r

    # First stable recognition → sync
    assert gc.on_recognition(make_result(codes)) is None
    assert gc.on_recognition(make_result(codes)) is None
    assert gc.synced

    # Apply e4 on a side board and feed the new codes twice
    after = BoardManager()
    after.push_move(chess.Move.from_uci("e2e4"))
    new_codes = after.get_codes()
    p1 = gc.on_recognition(make_result(new_codes))
    p2 = gc.on_recognition(make_result(new_codes))
    # After two identical samples, pending should appear
    assert p2 is not None
    assert p2.detection.san == "e4"
    assert gc.confirm_pending()
    assert gc.board.san_history[-1] == "e4"


def test_controller_reject_does_not_corrupt():
    gc = GameController(stability_required=1, min_mean_confidence=0.3)
    codes = BoardManager().get_codes()
    confs = [0.9] * 64

    def make_result(c):
        r = RecognitionResult(success=True)
        r.codes = list(c)
        r.confidences = list(confs)
        r.low_confidence_indices = []
        return r

    gc.on_recognition(make_result(codes))
    after = BoardManager()
    after.push_move(chess.Move.from_uci("e2e4"))
    pending = gc.on_recognition(make_result(after.get_codes()))
    assert pending is not None
    gc.reject_pending()
    assert gc.board.san_history == []
    assert gc.pending is None


def test_consecutive_moves():
    mgr = BoardManager()
    sequence = ["e2e4", "e7e5", "g1f3", "b8c6", "f1b5"]
    for uci in sequence:
        before = BoardManager(mgr.fen())
        # copy history manually
        before.move_history = list(mgr.move_history)
        before.san_history = list(mgr.san_history)
        after = BoardManager(mgr.fen())
        after.push_move(chess.Move.from_uci(uci))
        r = detect_move(mgr, after.get_codes())
        assert r.move is not None, f"Failed on {uci}: {r.reason}"
        assert mgr.push_move(r.move)
    assert len(mgr.san_history) == 5


if __name__ == "__main__":
    test_normal_pawn_move()
    test_knight_move()
    test_bishop_move()
    test_rook_move()
    test_queen_move()
    test_king_move()
    test_capture()
    test_castling_kingside()
    test_castling_queenside()
    test_en_passant()
    test_promotion()
    test_check()
    test_checkmate()
    test_stalemate_status()
    test_illegal_move_rejected()
    test_no_change()
    test_false_recognition_no_legal_move()
    test_undo_and_reset()
    test_fen_import_export()
    test_pgn_import_export()
    test_move_list_text()
    test_game_controller_stability()
    test_controller_reject_does_not_corrupt()
    test_consecutive_moves()
    print("All Phase-3 automated tests passed.")
