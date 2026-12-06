"""
Game controller – bridges recognition results to authoritative game state.

Responsibilities:
- Hold the BoardManager (source of truth)
- Buffer consecutive recognition results for stability
- Reject low-confidence / unstable board changes
- Propose moves via detect_move and require confirmation when ambiguous
- Never corrupt history on bad recognition
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from typing import List, Optional, Callable, Tuple
import chess

from config import CONFIG
from chesslib.board_manager import BoardManager
from chesslib.move_detector import detect_move, MoveDetectionResult
from vision.recognition_pipeline import RecognitionResult

logger = logging.getLogger("chess_coach.game")


@dataclass
class PendingMove:
    """A detected move awaiting user confirm / reject."""
    detection: MoveDetectionResult
    recognized_codes: List[str]
    timestamp: float = field(default_factory=time.time)


@dataclass
class StabilitySample:
    codes: List[str]
    confidences: List[float]
    mean_confidence: float
    timestamp: float


class GameController:
    def __init__(
        self,
        board_mgr: Optional[BoardManager] = None,
        stability_required: int = 2,
        min_mean_confidence: float = 0.45,
        max_low_conf_squares: int = 8,
    ):
        self.board = board_mgr or BoardManager()
        self.stability_required = stability_required
        self.min_mean_confidence = min_mean_confidence
        self.max_low_conf_squares = max_low_conf_squares

        self._samples: List[StabilitySample] = []
        self.pending: Optional[PendingMove] = None
        self.last_detection: Optional[MoveDetectionResult] = None
        self.last_error: str = ""
        self.synced: bool = False  # True once position has been seeded from recognition

        # Callbacks (UI can set these)
        self.on_move_detected: Optional[Callable[[PendingMove], None]] = None
        self.on_move_applied: Optional[Callable[[chess.Move, str], None]] = None
        self.on_error: Optional[Callable[[str], None]] = None
        self.on_status: Optional[Callable[[str], None]] = None

    # ------------------------------------------------------------------ seeding
    def sync_from_recognition(self, result: RecognitionResult, force: bool = False) -> bool:
        """
        Seed or re-sync the authoritative board from a recognition result.
        Prefer calling this at game start or after user confirms the position.
        """
        if not result.success or len(result.codes) != 64:
            self.last_error = result.error or "Invalid recognition"
            return False

        low = len(result.low_confidence_indices)
        if not force and low > self.max_low_conf_squares:
            self.last_error = f"Too many low-confidence squares ({low}) – correct them first"
            return False

        ok = self.board.set_from_codes(result.codes, white_to_move=True)
        if not ok:
            # Try with black to move
            ok = self.board.set_from_codes(result.codes, white_to_move=False)
        if not ok:
            self.last_error = "Could not build a legal position from recognition"
            return False

        self.synced = True
        self._samples.clear()
        self.pending = None
        self.last_error = ""
        logger.info("Board synced – FEN %s", self.board.fen())
        return True

    def reset_game(self, fen: Optional[str] = None) -> None:
        self.board.reset(fen)
        self._samples.clear()
        self.pending = None
        self.last_detection = None
        self.last_error = ""
        self.synced = fen is not None or True  # starting position is always valid
        self.synced = True

    # ------------------------------------------------------------------ recognition feed
    def on_recognition(self, result: RecognitionResult) -> Optional[PendingMove]:
        """
        Feed a new recognition result. Returns a PendingMove when a stable
        legal move is detected, otherwise None.
        """
        if not result.success or len(result.codes) != 64:
            return None

        mean_conf = (
            sum(result.confidences) / len(result.confidences)
            if result.confidences else 0.0
        )
        low_count = len(result.low_confidence_indices)

        # Reject very unreliable frames
        if mean_conf < self.min_mean_confidence:
            self.last_error = f"Low mean confidence ({mean_conf:.2f}) – ignoring frame"
            logger.debug(self.last_error)
            return None
        if low_count > self.max_low_conf_squares:
            self.last_error = f"Too many uncertain squares ({low_count}) – ignoring frame"
            logger.debug(self.last_error)
            return None

        sample = StabilitySample(
            codes=list(result.codes),
            confidences=list(result.confidences),
            mean_confidence=mean_conf,
            timestamp=time.time(),
        )
        self._samples.append(sample)
        # Keep a short window
        if len(self._samples) > self.stability_required + 2:
            self._samples = self._samples[-(self.stability_required + 2):]

        # Need consecutive identical code lists
        if len(self._samples) < self.stability_required:
            return None

        recent = self._samples[-self.stability_required:]
        if not all(s.codes == recent[0].codes for s in recent):
            return None  # not stable yet

        stable_codes = recent[0].codes

        if not self.synced:
            # Auto-seed on first stable recognition
            ok = self.board.set_from_codes(stable_codes, white_to_move=True)
            if not ok:
                ok = self.board.set_from_codes(stable_codes, white_to_move=False)
            if ok:
                self.synced = True
                self.last_error = ""
                logger.info("Auto-synced from stable recognition")
                if self.on_status:
                    self.on_status("Position synced from board")
            return None

        # Compare to authoritative board
        detection = detect_move(self.board, stable_codes)
        self.last_detection = detection

        if detection.reason == "no_change":
            return None

        if detection.move is None:
            self.last_error = f"Recognition change not explained by a legal move ({detection.reason})"
            logger.info(self.last_error)
            if self.on_error:
                self.on_error(self.last_error)
            return None

        pending = PendingMove(
            detection=detection,
            recognized_codes=stable_codes,
        )
        self.pending = pending
        logger.info(
            "Move detected: %s (%s) reason=%s",
            detection.san,
            detection.move.uci(),
            detection.reason,
        )
        if self.on_move_detected:
            self.on_move_detected(pending)
        return pending

    # ------------------------------------------------------------------ confirm / reject
    def confirm_pending(self) -> bool:
        if self.pending is None or self.pending.detection.move is None:
            return False
        move = self.pending.detection.move
        san = self.pending.detection.san
        meta = {
            "reason": self.pending.detection.reason,
            "capture": self.pending.detection.captured_piece,
            "castle": self.pending.detection.is_castle,
            "en_passant": self.pending.detection.is_en_passant,
            "promotion": self.pending.detection.is_promotion,
        }
        ok = self.board.push_move(move, meta=meta)
        if not ok:
            self.last_error = f"Failed to apply move {san}"
            return False
        self.pending = None
        self._samples.clear()
        self.last_error = ""
        logger.info("Move applied: %s", san)
        if self.on_move_applied:
            self.on_move_applied(move, san)
        return True

    def reject_pending(self) -> None:
        logger.info("Pending move rejected by user")
        self.pending = None
        self._samples.clear()
        self.last_error = "Move rejected – waiting for stable board"

    def auto_apply_if_exact(self) -> bool:
        """
        Automatically apply pending move when detection reason is exact_match
        or refined_match (high confidence). Ambiguous results still need confirm.
        """
        if self.pending is None:
            return False
        reason = self.pending.detection.reason
        if reason in ("exact_match", "refined_match"):
            return self.confirm_pending()
        return False

    # ------------------------------------------------------------------ manual controls
    def undo(self) -> Optional[chess.Move]:
        self.pending = None
        self._samples.clear()
        return self.board.pop_move()

    def import_fen(self, fen: str) -> bool:
        ok = self.board.set_from_fen(fen, clear_history=True)
        if ok:
            self.synced = True
            self.pending = None
            self._samples.clear()
        return ok

    def export_fen(self) -> str:
        return self.board.fen()

    def import_pgn(self, pgn_text: str) -> bool:
        ok = self.board.load_pgn(pgn_text)
        if ok:
            self.synced = True
            self.pending = None
            self._samples.clear()
        return ok

    def export_pgn(self) -> str:
        return self.board.to_pgn()
