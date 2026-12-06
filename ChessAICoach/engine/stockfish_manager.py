"""
Stockfish process manager – single process, low-resource defaults.
All UCI communication is isolated here.
"""

from __future__ import annotations

import logging
import os
import platform
import shutil
import threading
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

import chess
import chess.engine

from config import CONFIG, get_analysis_mode, ROOT_DIR

logger = logging.getLogger("chess_coach.engine")

# Optional download URL (user can also place binary manually)
STOCKFISH_RELEASE_HINT = (
    "https://stockfishchess.org/download/  "
    "(download the Windows AVX2 or modern binary, rename to stockfish.exe "
    "and place it in the ChessAICoach folder or set the path in settings)"
)


def find_stockfish(explicit: Optional[str] = None) -> Optional[str]:
    """Locate a Stockfish executable on disk."""
    candidates: List[str] = []
    if explicit:
        candidates.append(explicit)
    if CONFIG.engine.path:
        candidates.append(CONFIG.engine.path)

    candidates.extend([
        str(ROOT_DIR / "stockfish.exe"),
        str(ROOT_DIR / "stockfish"),
        str(ROOT_DIR / "engines" / "stockfish.exe"),
        str(ROOT_DIR / "engines" / "stockfish"),
        str(Path.home() / "stockfish" / "stockfish.exe"),
        str(Path.home() / "Desktop" / "stockfish" / "stockfish.exe"),
        # Common official release names
        str(ROOT_DIR / "stockfish-windows-x86-64-avx2.exe"),
        str(ROOT_DIR / "stockfish-windows-x86-64-sse41-popcnt.exe"),
        str(ROOT_DIR / "stockfish-windows-x86-64-universal.exe"),
        str(ROOT_DIR / "stockfish-windows-x86-64.exe"),
        r"C:\Program Files\Stockfish\stockfish.exe",
        r"C:\stockfish\stockfish.exe",
        r"C:\Users\REDX\Desktop\New folder (38)\stockfish\stockfish-windows-x86-64-universal.exe",
        r"C:\Users\REDX\Desktop\New folder (38)\stockfish\stockfish.exe",
        "stockfish.exe",
        "stockfish",
    ])
    # Glob any stockfish*.exe next to the app
    try:
        for p in ROOT_DIR.glob("stockfish*.exe"):
            candidates.append(str(p))
        eng = ROOT_DIR / "engines"
        if eng.is_dir():
            for p in eng.glob("stockfish*.exe"):
                candidates.append(str(p))
    except Exception:
        pass

    seen = set()
    for c in candidates:
        if not c or c in seen:
            continue
        seen.add(c)
        p = Path(c)
        try:
            if p.is_file():
                return str(p.resolve())
        except OSError:
            continue
        # PATH lookup
        found = shutil.which(c)
        if found:
            try:
                if Path(found).is_file():
                    return found
            except OSError:
                continue
    return None


class StockfishManager:
    """
    Owns at most one Stockfish process.
    Thread-safe start/stop/analyze with generation counters for stale results.
    """

    def __init__(self):
        self.engine: Optional[chess.engine.SimpleEngine] = None
        self._path: Optional[str] = None
        self._lock = threading.RLock()
        self._analysis_id = 0  # incremented on every new analysis / cancel
        self._active_thread: Optional[threading.Thread] = None
        self._version: str = ""
        self._last_error: str = ""

    # ------------------------------------------------------------------ lifecycle
    def start(self, path: Optional[str] = None) -> bool:
        with self._lock:
            if self.engine is not None:
                return True
            self._path = find_stockfish(path)
            if not self._path:
                self._last_error = (
                    "Stockfish executable not found. "
                    + STOCKFISH_RELEASE_HINT
                )
                logger.error(self._last_error)
                return False
            try:
                self.engine = chess.engine.SimpleEngine.popen_uci(self._path)
                opts: Dict[str, Any] = {
                    "Threads": max(1, int(CONFIG.engine.threads)),
                    "Hash": max(16, int(CONFIG.engine.hash_mb)),
                }
                # Skill Level is supported by official Stockfish builds
                try:
                    opts["Skill Level"] = int(CONFIG.engine.skill_level)
                except Exception:
                    pass
                self.engine.configure(opts)
                # Version
                try:
                    self._version = self.engine.id.get("name", "Stockfish")
                except Exception:
                    self._version = "Stockfish"
                self._last_error = ""
                logger.info("Stockfish started: %s (%s)", self._version, self._path)
                return True
            except Exception as e:
                self.engine = None
                self._last_error = f"Failed to start Stockfish: {e}"
                logger.exception(self._last_error)
                return False

    def stop(self) -> None:
        self.cancel_analysis()
        with self._lock:
            if self.engine is not None:
                try:
                    self.engine.quit()
                except Exception:
                    try:
                        # Last resort if UCI quit hangs
                        if hasattr(self.engine, "transport") and self.engine.transport:
                            self.engine.transport.close()
                    except Exception:
                        pass
                self.engine = None
                self._version = ""
                logger.info("Stockfish stopped")

    def is_ready(self) -> bool:
        return self.engine is not None

    def version(self) -> str:
        return self._version

    def path(self) -> Optional[str]:
        return self._path

    def last_error(self) -> str:
        return self._last_error

    def set_path(self, path: str) -> bool:
        """Switch executable – restarts the engine."""
        self.stop()
        CONFIG.engine.path = path
        try:
            CONFIG.save()
        except Exception:
            pass
        return self.start(path)

    def apply_config(self) -> None:
        """Re-apply thread/hash/skill settings to a running engine."""
        with self._lock:
            if self.engine is None:
                return
            try:
                self.engine.configure({
                    "Threads": max(1, int(CONFIG.engine.threads)),
                    "Hash": max(16, int(CONFIG.engine.hash_mb)),
                    "Skill Level": int(CONFIG.engine.skill_level),
                })
            except Exception as e:
                logger.warning("Could not reconfigure engine: %s", e)

    # ------------------------------------------------------------------ analysis
    def cancel_analysis(self) -> None:
        """Invalidate any in-flight analysis."""
        with self._lock:
            self._analysis_id += 1

    def _next_id(self) -> int:
        with self._lock:
            self._analysis_id += 1
            return self._analysis_id

    def analyze(
        self,
        board: chess.Board,
        mode_name: Optional[str] = None,
        analysis_id: Optional[int] = None,
    ) -> Optional[Dict[str, Any]]:
        """
        Synchronous analysis. Call from a worker thread only.
        Returns a result dict or None on failure / cancellation.
        """
        if not self.is_ready():
            if not self.start():
                return {"error": self._last_error or "Engine not available", "analysis_id": analysis_id}

        mode = get_analysis_mode(mode_name or CONFIG.analysis_mode)
        limit = chess.engine.Limit(
            depth=mode.depth,
            time=mode.movetime_ms / 1000.0,
        )
        multipv = max(1, min(mode.multipv, 5))
        aid = analysis_id if analysis_id is not None else self._analysis_id

        try:
            with self._lock:
                if aid != self._analysis_id:
                    return None  # cancelled before start
                try:
                    self.engine.configure({"Skill Level": mode.skill_level})
                except Exception:
                    pass
                info_list = self.engine.analyse(
                    board,
                    limit,
                    multipv=multipv,
                )
        except Exception as e:
            logger.exception("Analysis failed")
            return {"error": str(e), "analysis_id": aid, "fen": board.fen()}

        # Stale check after long analyse
        with self._lock:
            if aid != self._analysis_id:
                logger.debug("Discarding stale analysis id=%s", aid)
                return None

        if not isinstance(info_list, list):
            info_list = [info_list]

        results = []
        for info in info_list:
            score_obj = info.get("score")
            pv = info.get("pv") or []
            depth = info.get("depth", 0)
            best = pv[0] if pv else None
            # Always store score from White's perspective (centipawns / mate)
            cp = None
            mate = None
            score_str = "?"
            if score_obj is not None:
                white_score = score_obj.white()
                mate = white_score.mate()
                if mate is not None:
                    score_str = f"M{mate}" if mate > 0 else f"M{mate}"
                    cp = 10000 if mate > 0 else -10000
                else:
                    cp = white_score.score()
                    score_str = f"{cp / 100:+.2f}" if cp is not None else "?"

            results.append({
                "best_move": best,
                "pv": pv,
                "score_cp": cp,
                "mate": mate,
                "score_str": score_str,
                "depth": depth,
                "nodes": info.get("nodes", 0),
                "time": info.get("time", 0),
            })

        return {
            "multipv": results,
            "best": results[0] if results else None,
            "fen": board.fen(),
            "analysis_id": aid,
            "mode": mode.name,
            "depth_limit": mode.depth,
            "time_limit_ms": mode.movetime_ms,
        }

    def analyze_async(
        self,
        board: chess.Board,
        mode_name: Optional[str] = None,
        callback: Optional[Callable[[Optional[Dict[str, Any]]], None]] = None,
    ) -> int:
        """
        Cancel any previous analysis, start a new one in a background thread.
        Returns the analysis_id for this request.
        """
        aid = self._next_id()
        board_copy = board.copy(stack=False)

        def worker():
            result = self.analyze(board_copy, mode_name, analysis_id=aid)
            # Final stale check
            with self._lock:
                if result is not None and result.get("analysis_id") != self._analysis_id:
                    result = None
            if callback:
                try:
                    callback(result)
                except Exception:
                    logger.exception("Analysis callback failed")

        t = threading.Thread(target=worker, daemon=True, name=f"Stockfish-{aid}")
        self._active_thread = t
        t.start()
        return aid
