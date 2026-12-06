"""
High-level position analysis: engine + evaluation + threats.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional

import chess

from config import CONFIG
from engine.stockfish_manager import StockfishManager
from engine.evaluation import format_score, score_to_text, score_to_bar
from engine.threat_analyzer import analyze_threats, ThreatReport

logger = logging.getLogger("chess_coach.analyzer")


@dataclass
class CandidateMove:
    move: chess.Move
    san: str
    score_cp: Optional[int]
    mate: Optional[int]
    score_str: str
    pv_san: List[str]
    depth: int
    rank: int


@dataclass
class AnalysisResult:
    success: bool
    fen: str = ""
    analysis_id: int = 0
    best: Optional[CandidateMove] = None
    candidates: List[CandidateMove] = field(default_factory=list)
    score_cp: Optional[int] = None
    mate: Optional[int] = None
    score_str: str = ""
    score_text: str = ""
    eval_bar: str = ""
    depth: int = 0
    time_s: float = 0.0
    mode: str = ""
    threats: Optional[ThreatReport] = None
    error: str = ""
    side_to_move: str = "White"


class PositionAnalyzer:
    def __init__(self, engine: Optional[StockfishManager] = None):
        self.engine = engine or StockfishManager()
        self._prev_score_cp: Optional[int] = None

    def ensure_engine(self) -> bool:
        if self.engine.is_ready():
            return True
        return self.engine.start()

    def analyze_sync(self, board: chess.Board, mode: Optional[str] = None) -> AnalysisResult:
        t0 = time.time()
        if not self.ensure_engine():
            return AnalysisResult(
                success=False,
                error=self.engine.last_error() or "Stockfish not available",
                fen=board.fen(),
            )
        raw = self.engine.analyze(board, mode_name=mode)
        return self._parse(board, raw, time.time() - t0)

    def analyze_async(
        self,
        board: chess.Board,
        mode: Optional[str] = None,
        callback: Optional[Callable[[AnalysisResult], None]] = None,
    ) -> int:
        if not self.ensure_engine():
            if callback:
                callback(AnalysisResult(
                    success=False,
                    error=self.engine.last_error() or "Stockfish not available",
                    fen=board.fen(),
                ))
            return -1
        t0 = time.time()

        def _cb(raw: Optional[Dict[str, Any]]):
            result = self._parse(board, raw, time.time() - t0)
            if callback:
                callback(result)

        return self.engine.analyze_async(board, mode_name=mode, callback=_cb)

    def cancel(self) -> None:
        self.engine.cancel_analysis()

    def _parse(self, board: chess.Board, raw: Optional[Dict[str, Any]], elapsed: float) -> AnalysisResult:
        if raw is None:
            return AnalysisResult(success=False, error="Analysis cancelled or stale", fen=board.fen())
        if "error" in raw and raw.get("best") is None:
            return AnalysisResult(
                success=False,
                error=str(raw["error"]),
                fen=raw.get("fen", board.fen()),
                analysis_id=raw.get("analysis_id", 0),
            )

        candidates: List[CandidateMove] = []
        for i, item in enumerate(raw.get("multipv") or []):
            mv = item.get("best_move")
            if mv is None:
                continue
            if mv not in board.legal_moves:
                logger.warning("Engine suggested illegal move %s – skipped", mv)
                continue
            san = board.san(mv)
            pv = item.get("pv") or []
            pv_san = []
            tmp = board.copy(stack=False)
            for pm in pv[:6]:
                if pm not in tmp.legal_moves:
                    break
                pv_san.append(tmp.san(pm))
                tmp.push(pm)
            candidates.append(CandidateMove(
                move=mv, san=san,
                score_cp=item.get("score_cp"), mate=item.get("mate"),
                score_str=item.get("score_str", "?"),
                pv_san=pv_san, depth=item.get("depth", 0), rank=i + 1,
            ))

        best = candidates[0] if candidates else None
        score_cp = best.score_cp if best else None
        mate = best.mate if best else None
        threats = analyze_threats(board)

        result = AnalysisResult(
            success=best is not None,
            fen=board.fen(),
            analysis_id=raw.get("analysis_id", 0),
            best=best,
            candidates=candidates,
            score_cp=score_cp,
            mate=mate,
            score_str=format_score(score_cp, mate),
            score_text=score_to_text(score_cp, mate),
            eval_bar=score_to_bar(score_cp, mate),
            depth=best.depth if best else 0,
            time_s=elapsed,
            mode=raw.get("mode", CONFIG.analysis_mode),
            threats=threats,
            side_to_move="White" if board.turn == chess.WHITE else "Black",
            error="" if best else "No legal move returned",
        )
        self._prev_score_cp = score_cp
        return result
