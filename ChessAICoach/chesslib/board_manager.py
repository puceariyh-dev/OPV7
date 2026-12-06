"""
Central board state using python-chess.
Authoritative position, move history, FEN/PGN, game status.
"""

from __future__ import annotations

from typing import List, Optional, Dict, Any
import chess
import chess.pgn
import io

from vision.position_validator import codes_to_fen, fen_to_codes


class BoardManager:
    def __init__(self, fen: Optional[str] = None):
        if fen:
            self.board = chess.Board(fen)
        else:
            self.board = chess.Board()
        self.move_history: List[chess.Move] = []
        self.san_history: List[str] = []
        self.fen_history: List[str] = [self.board.fen()]
        # Optional metadata per move
        self.move_meta: List[Dict[str, Any]] = []

    def reset(self, fen: Optional[str] = None) -> None:
        if fen:
            self.board = chess.Board(fen)
        else:
            self.board = chess.Board()
        self.move_history.clear()
        self.san_history.clear()
        self.fen_history = [self.board.fen()]
        self.move_meta.clear()

    def set_from_codes(self, piece_codes: List[str], white_to_move: bool = True) -> bool:
        """Replace position from recognition codes (does not clear history)."""
        fen = codes_to_fen(piece_codes, white_to_move)
        try:
            new_board = chess.Board(fen)
            # Soft validation – accept if kings exist
            if new_board.king(chess.WHITE) is None or new_board.king(chess.BLACK) is None:
                return False
            self.board = new_board
            return True
        except Exception:
            return False

    def set_from_fen(self, fen: str, clear_history: bool = True) -> bool:
        try:
            new_board = chess.Board(fen)
            self.board = new_board
            if clear_history:
                self.move_history.clear()
                self.san_history.clear()
                self.fen_history = [self.board.fen()]
                self.move_meta.clear()
            return True
        except Exception:
            return False

    def push_move(self, move: chess.Move, meta: Optional[Dict[str, Any]] = None) -> bool:
        if move not in self.board.legal_moves:
            return False
        san = self.board.san(move)
        self.board.push(move)
        self.move_history.append(move)
        self.san_history.append(san)
        self.fen_history.append(self.board.fen())
        self.move_meta.append(meta or {})
        return True

    def pop_move(self) -> Optional[chess.Move]:
        if not self.move_history:
            return None
        move = self.board.pop()
        self.move_history.pop()
        self.san_history.pop()
        if len(self.fen_history) > 1:
            self.fen_history.pop()
        if self.move_meta:
            self.move_meta.pop()
        return move

    def legal_moves(self) -> List[chess.Move]:
        return list(self.board.legal_moves)

    def is_check(self) -> bool:
        return self.board.is_check()

    def is_checkmate(self) -> bool:
        return self.board.is_checkmate()

    def is_stalemate(self) -> bool:
        return self.board.is_stalemate()

    def is_insufficient_material(self) -> bool:
        return self.board.is_insufficient_material()

    def is_seventyfive_moves(self) -> bool:
        return self.board.is_seventyfive_moves()

    def is_fivefold_repetition(self) -> bool:
        return self.board.is_fivefold_repetition()

    def is_game_over(self) -> bool:
        return self.board.is_game_over()

    def result(self) -> str:
        return self.board.result(claim_draw=True)

    def fen(self) -> str:
        return self.board.fen()

    def turn(self) -> bool:
        """True if white to move."""
        return self.board.turn == chess.WHITE

    def turn_name(self) -> str:
        return "White" if self.turn() else "Black"

    def piece_at(self, square: int) -> Optional[chess.Piece]:
        return self.board.piece_at(square)

    def get_codes(self) -> List[str]:
        return fen_to_codes(self.board.fen())

    def status_text(self) -> str:
        if self.is_checkmate():
            winner = "Black" if self.turn() else "White"
            return f"Checkmate – {winner} wins"
        if self.is_stalemate():
            return "Stalemate – Draw"
        if self.is_insufficient_material():
            return "Draw – insufficient material"
        if self.is_seventyfive_moves():
            return "Draw – 75-move rule"
        if self.is_fivefold_repetition():
            return "Draw – fivefold repetition"
        if self.is_game_over():
            return f"Game over – {self.result()}"
        if self.is_check():
            return f"Check – {self.turn_name()} to move"
        return f"{self.turn_name()} to move"

    def move_list_text(self) -> str:
        """Return moves in standard paired algebraic notation."""
        lines = []
        for i, san in enumerate(self.san_history):
            if i % 2 == 0:
                num = i // 2 + 1
                lines.append(f"{num}. {san}")
            else:
                lines[-1] += f"  {san}"
        return "\n".join(lines)

    def to_pgn(
        self,
        white: str = "White",
        black: str = "Black",
        event: str = "Chess AI Coach Session",
    ) -> str:
        game = chess.pgn.Game()
        game.headers["Event"] = event
        game.headers["White"] = white
        game.headers["Black"] = black
        if self.is_game_over():
            game.headers["Result"] = self.result()
        else:
            game.headers["Result"] = "*"
        node = game
        for move in self.move_history:
            node = node.add_variation(move)
        exporter = chess.pgn.StringExporter(headers=True, variations=False, comments=False)
        return game.accept(exporter)

    def load_pgn(self, pgn_text: str) -> bool:
        try:
            game = chess.pgn.read_game(io.StringIO(pgn_text))
            if game is None:
                return False
            self.reset()
            for move in game.mainline_moves():
                if not self.push_move(move):
                    return False
            return True
        except Exception:
            return False
