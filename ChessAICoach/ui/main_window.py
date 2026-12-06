"""
Chess AI Coach – Main application window (Phase 1 + Phase 2).

Phase 1: region selection, live preview, Start/Pause/Resume/Stop
Phase 2: board detection, 64-square extraction, hybrid piece recognition,
         confidence scores, manual correction UI
"""

from __future__ import annotations

import logging
import sys
import threading
from datetime import datetime
from pathlib import Path
from typing import Optional, List

import numpy as np
from PIL import Image, ImageTk, ImageDraw, ImageFont

try:
    import customtkinter as ctk
    USE_CTK = True
except ImportError:
    import tkinter as ctk  # type: ignore
    USE_CTK = False

import tkinter as tk
from tkinter import messagebox, simpledialog

import cv2

from config import CONFIG, LOGS_DIR, APP_VERSION
from capture.screen_capture import ScreenCapture, CaptureWorker
from capture.board_selector import select_board_region
from vision.recognition_pipeline import (
    RecognitionResult,
    recognize_board,
    apply_manual_correction,
    recognize_for_live_tracking,
)
from vision.piece_recognizer import PIECE_NAMES, PIECE_CODES
from vision.square_extractor import square_index_to_name
from chesslib.game_controller import GameController, PendingMove
from chesslib.board_manager import BoardManager
from chesslib.live_move import detect_live_move, board_occupancy
from vision.occupancy import occupancy_map
from engine.position_analyzer import PositionAnalyzer, AnalysisResult
from engine.stockfish_manager import find_stockfish
from overlay.transparent_overlay import TransparentOverlay
from coach.move_explainer import build_teaching_card, explain_opponent_move
from coach.threat_explainer import explain_threats
from coach.piece_lessons import list_piece_lessons, get_piece_lesson
from coach.opening_teacher import opening_tips_for_position
from coach.learning_progress import LearningProgress
from coach.practice_manager import PracticeManager
from config import CONFIG, get_analysis_mode
import chess

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
LOGS_DIR.mkdir(exist_ok=True)
_log_file = LOGS_DIR / f"coach_{datetime.now().strftime('%Y%m%d')}.log"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.FileHandler(_log_file, encoding="utf-8"),
        logging.StreamHandler(sys.stdout),
    ],
)
logger = logging.getLogger("chess_coach.ui")


class ChessAICoachApp:
    def __init__(self):
        if USE_CTK:
            ctk.set_appearance_mode("dark")
            ctk.set_default_color_theme("blue")
            self.root = ctk.CTk()
        else:
            self.root = tk.Tk()
            self.root.configure(bg="#1a1a1a")

        self.root.title(f"Chess AI Coach v{APP_VERSION}")
        self.root.geometry("1280x780")
        self.root.minsize(1020, 640)

        # Capture
        self.capturer = ScreenCapture()
        self._worker: Optional[CaptureWorker] = None
        self._preview_photo = None
        self._last_frame: Optional[np.ndarray] = None
        self._frame_count = 0
        self._change_count = 0
        self._status = "Idle"
        self._lock = threading.Lock()

        # Recognition state
        self._last_result: Optional[RecognitionResult] = None
        self._recognize_on_change = True
        self._orientation = "white_bottom"

        # Phase 3 – game state
        self.game = GameController(stability_required=2)
        self.game.on_move_detected = self._on_move_detected
        self.game.on_move_applied = self._on_move_applied
        self.game.on_error = lambda msg: self.root.after(0, lambda: self._append_log(f"Game: {msg}"))
        self._pending_move: Optional[PendingMove] = None
        self._last_move_squares = None  # (from_sq, to_sq) for highlight

        # Phase 4 – engine
        self.analyzer = PositionAnalyzer()
        self._last_analysis: Optional[AnalysisResult] = None
        self._analysis_generation = 0

        # Phase 5 – overlay
        self.overlay = TransparentOverlay()
        self._candidate_index = 0
        self._prev_occ = None  # last occupancy map for frame-diff
        self.progress = LearningProgress()
        self.practice = PracticeManager()
        self.teach_level = self.progress.data.get('level', 'BEGINNER')



        self._build_ui()
        self._bind_overlay_keys()
        self._load_saved_region()
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        logger.info("Chess AI Coach v%s started (CustomTkinter=%s)", APP_VERSION, USE_CTK)

    # ------------------------------------------------------------------ helpers
    def _frame(self, parent, **kwargs):
        if USE_CTK:
            return ctk.CTkFrame(parent, **kwargs)
        return tk.Frame(parent, bg="#2b2b2b", **kwargs)

    def _label(self, parent, text="", **kwargs):
        if USE_CTK:
            return ctk.CTkLabel(parent, text=text, **kwargs)
        return tk.Label(parent, text=text, bg="#2b2b2b", fg="#e0e0e0", **kwargs)

    def _button(self, parent, text, command, **kwargs):
        if USE_CTK:
            return ctk.CTkButton(parent, text=text, command=command, **kwargs)
        return tk.Button(parent, text=text, command=command, **kwargs)

    def _entry(self, parent, **kwargs):
        if USE_CTK:
            return ctk.CTkEntry(parent, **kwargs)
        return tk.Entry(parent, **kwargs)

    # ------------------------------------------------------------------ UI
    def _build_ui(self):
        self.root.grid_columnconfigure(1, weight=1)
        self.root.grid_rowconfigure(0, weight=1)

        self._build_left_panel()
        self._build_center_panel()
        self._build_right_panel()
        self._build_bottom_panel()

    def _build_left_panel(self):
        left = self._frame(self.root, width=250)
        left.grid(row=0, column=0, sticky="nsw", padx=(8, 4), pady=8)
        left.grid_propagate(False)

        self.next_step_label = self._label(
            left,
            text="NEXT: Select Board Region",
            wraplength=220,
            justify="left",
            font=("Segoe UI", 12, "bold"),
        )
        self.next_step_label.pack(pady=(10, 6), padx=8, anchor="w")

        self._label(left, text="BOARD CAPTURE", font=("Segoe UI", 14, "bold")).pack(
            pady=(4, 8)
        )
        self._button(left, "Select Board Region", self._on_select_region).pack(
            fill="x", padx=12, pady=3
        )
        self._button(left, "Recalibrate Region", self._on_select_region).pack(
            fill="x", padx=12, pady=3
        )
        self._button(left, "Clear Region", self._on_clear_region).pack(
            fill="x", padx=12, pady=3
        )

        self.region_label = self._label(
            left, text="Region: not set", wraplength=220, justify="left"
        )
        self.region_label.pack(pady=(8, 4), padx=8)

        self._label(left, text="Manual region (L T W H)", font=("Segoe UI", 11)).pack(
            pady=(8, 2)
        )
        self.coord_entry = self._entry(left, width=180)
        self.coord_entry.pack(padx=12, pady=2)
        self._button(left, "Apply Coordinates", self._on_apply_coords).pack(
            fill="x", padx=12, pady=3
        )

        self._label(left, text="MONITORING", font=("Segoe UI", 14, "bold")).pack(
            pady=(16, 6)
        )
        self.btn_start = self._button(left, "▶  Start", self._on_start)
        self.btn_start.pack(fill="x", padx=12, pady=2)
        self.btn_pause = self._button(left, "⏸  Pause", self._on_pause)
        self.btn_pause.pack(fill="x", padx=12, pady=2)
        self.btn_resume = self._button(left, "⏵  Resume", self._on_resume)
        self.btn_resume.pack(fill="x", padx=12, pady=2)
        self.btn_stop = self._button(left, "⏹  Stop", self._on_stop)
        self.btn_stop.pack(fill="x", padx=12, pady=2)

        self.status_label = self._label(left, text="Status: Idle", font=("Segoe UI", 12))
        self.status_label.pack(pady=(12, 2))
        self.stats_label = self._label(
            left, text="Frames: 0  |  Changes: 0", font=("Segoe UI", 11)
        )
        self.stats_label.pack(pady=2)

        self._label(left, text="RECOGNITION", font=("Segoe UI", 14, "bold")).pack(
            pady=(16, 6)
        )
        self._button(left, "Recognize Now", self._on_recognize_now).pack(
            fill="x", padx=12, pady=2
        )
        self._button(left, "New Game (start position)", self._on_new_game_position).pack(
            fill="x", padx=12, pady=2
        )
        self._button(left, "Flip Orientation", self._on_flip_orientation).pack(
            fill="x", padx=12, pady=2
        )

        self.orient_label = self._label(
            left, text="Orientation: white bottom", font=("Segoe UI", 11)
        )
        self.orient_label.pack(pady=4)

        self._label(left, text="ANALYSIS MODE", font=("Segoe UI", 14, "bold")).pack(
            pady=(16, 6)
        )
        self.mode_var = tk.StringVar(value=CONFIG.analysis_mode)
        for mode in ("BEGINNER", "NORMAL", "ADVANCED"):
            if USE_CTK:
                rb = ctk.CTkRadioButton(
                    left, text=mode, variable=self.mode_var, value=mode
                )
            else:
                rb = tk.Radiobutton(
                    left, text=mode, variable=self.mode_var, value=mode,
                    bg="#2b2b2b", fg="#e0e0e0", selectcolor="#1a1a1a",
                )
            rb.pack(anchor="w", padx=16, pady=1)

    def _build_center_panel(self):
        center = self._frame(self.root)
        center.grid(row=0, column=1, sticky="nsew", padx=4, pady=8)
        center.grid_rowconfigure(1, weight=1)
        center.grid_columnconfigure(0, weight=1)

        self._label(center, text="BOARD PREVIEW + RECOGNITION", font=("Segoe UI", 14, "bold")).grid(
            row=0, column=0, pady=(8, 4)
        )

        if USE_CTK:
            self.preview_label = ctk.CTkLabel(
                center,
                text="Select a board region to begin",
                width=520,
                height=440,
                fg_color="#1e1e1e",
                corner_radius=8,
            )
        else:
            self.preview_label = tk.Label(
                center,
                text="Select a board region to begin",
                width=60,
                height=26,
                bg="#1e1e1e",
                fg="#888888",
            )
        self.preview_label.grid(row=1, column=0, sticky="nsew", padx=12, pady=8)

        self.preview_hint = self._label(
            center,
            text="Preview shows recognized pieces when available. Low-confidence squares are highlighted.",
            font=("Segoe UI", 11),
        )
        self.preview_hint.grid(row=2, column=0, pady=(0, 8))

    def _build_right_panel(self):
        # Scrollable so Analyze / Overlay stay reachable on smaller screens
        if USE_CTK:
            right = ctk.CTkScrollableFrame(self.root, width=300)
        else:
            right = self._frame(self.root, width=300)
        right.grid(row=0, column=2, sticky="nsew", padx=(4, 8), pady=8)
        try:
            right.grid_propagate(False)
        except Exception:
            pass

        self._label(right, text="POSITION", font=("Segoe UI", 14, "bold")).pack(
            pady=(12, 6)
        )

        self._button(right, "1. Use Starting Position", self._on_new_game_position).pack(
            fill="x", padx=12, pady=2
        )
        self._button(right, "2. Analyze Now", self._on_analyze).pack(
            fill="x", padx=12, pady=2
        )
        self._button(right, "I played the suggested move", self._on_played_suggestion).pack(
            fill="x", padx=12, pady=2
        )
        self._button(right, "3. Show Overlay (F8)", self._on_overlay_show).pack(
            fill="x", padx=12, pady=2
        )
        self._button(right, "Sync Position from Board", self._on_sync_position).pack(
            fill="x", padx=12, pady=2
        )

        self.fen_label = self._label(
            right, text="FEN: –", wraplength=270, justify="left", font=("Consolas", 11)
        )
        self.fen_label.pack(padx=10, pady=2, anchor="w")

        self.valid_label = self._label(
            right, text="Validation: –", font=("Segoe UI", 11)
        )
        self.valid_label.pack(padx=10, pady=2, anchor="w")

        self.lowconf_label = self._label(
            right, text="Low confidence: –", font=("Segoe UI", 11)
        )
        self.lowconf_label.pack(padx=10, pady=2, anchor="w")

        self._label(right, text="SQUARE DETAIL", font=("Segoe UI", 13, "bold")).pack(
            pady=(14, 4)
        )
        self.square_info = self._label(
            right,
            text="Click a low-confidence square\nor use Correct Square below.",
            wraplength=270,
            justify="left",
            font=("Segoe UI", 11),
        )
        self.square_info.pack(padx=10, pady=2, anchor="w")

        self._label(right, text="MANUAL CORRECTION", font=("Segoe UI", 13, "bold")).pack(
            pady=(14, 4)
        )
        self._label(right, text="Square (e.g. e4)", font=("Segoe UI", 11)).pack(
            anchor="w", padx=12
        )
        self.corr_square = self._entry(right, width=120)
        self.corr_square.pack(padx=12, pady=2, anchor="w")

        self._label(right, text="Piece code (K,q,P,.)", font=("Segoe UI", 11)).pack(
            anchor="w", padx=12, pady=(6, 0)
        )
        self.corr_code = self._entry(right, width=120)
        self.corr_code.pack(padx=12, pady=2, anchor="w")

        self._button(right, "Apply Correction", self._on_apply_correction).pack(
            fill="x", padx=12, pady=6
        )

        self._label(right, text="GAME / MOVES", font=("Segoe UI", 13, "bold")).pack(
            pady=(14, 4)
        )
        self.game_status_label = self._label(
            right, text="White to move", font=("Segoe UI", 12, "bold")
        )
        self.game_status_label.pack(padx=10, pady=2, anchor="w")

        self.detected_move_label = self._label(
            right, text="Detected: –", font=("Segoe UI", 11)
        )
        self.detected_move_label.pack(padx=10, pady=2, anchor="w")

        self._button(right, "Confirm Move", self._on_confirm_move).pack(
            fill="x", padx=12, pady=2
        )
        self._button(right, "Reject Move", self._on_reject_move).pack(
            fill="x", padx=12, pady=2
        )
        self._label(right, text="Manual move (e4 or e2e4)", font=("Segoe UI", 11)).pack(
            anchor="w", padx=12, pady=(8, 0)
        )
        self.manual_move_entry = self._entry(right, width=140)
        self.manual_move_entry.pack(padx=12, pady=2, anchor="w")
        self._button(right, "Apply Move (you or opponent)", self._on_manual_move).pack(
            fill="x", padx=12, pady=2
        )
        self._button(right, "Undo Last Move", self._on_undo).pack(
            fill="x", padx=12, pady=2
        )
        self._button(right, "Reset Game", self._on_reset_game).pack(
            fill="x", padx=12, pady=2
        )
        self._button(right, "Sync Position from Board", self._on_sync_position).pack(
            fill="x", padx=12, pady=2
        )

        self._label(right, text="FEN / PGN", font=("Segoe UI", 12, "bold")).pack(
            pady=(10, 2)
        )
        self._button(right, "Export FEN", self._on_export_fen).pack(
            fill="x", padx=12, pady=1
        )
        self._button(right, "Import FEN", self._on_import_fen).pack(
            fill="x", padx=12, pady=1
        )
        self._button(right, "Export PGN", self._on_export_pgn).pack(
            fill="x", padx=12, pady=1
        )
        self._button(right, "Import PGN", self._on_import_pgn).pack(
            fill="x", padx=12, pady=1
        )

        self._label(right, text="STOCKFISH ANALYSIS", font=("Segoe UI", 13, "bold")).pack(
            pady=(12, 4)
        )
        self.engine_status_label = self._label(
            right, text="Engine: not started", font=("Segoe UI", 11)
        )
        self.engine_status_label.pack(padx=10, pady=1, anchor="w")

        self.best_move_label = self._label(
            right, text="Best: –", font=("Segoe UI", 12, "bold")
        )
        self.best_move_label.pack(padx=10, pady=1, anchor="w")

        self.eval_label = self._label(
            right, text="Eval: –", font=("Segoe UI", 11)
        )
        self.eval_label.pack(padx=10, pady=1, anchor="w")

        self.eval_bar_label = self._label(
            right, text="", font=("Consolas", 11)
        )
        self.eval_bar_label.pack(padx=10, pady=1, anchor="w")

        self.candidates_label = self._label(
            right, text="Candidates: –", wraplength=270, justify="left", font=("Segoe UI", 11)
        )
        self.candidates_label.pack(padx=10, pady=1, anchor="w")

        self.threats_label = self._label(
            right, text="", wraplength=270, justify="left", font=("Segoe UI", 11)
        )
        self.threats_label.pack(padx=10, pady=1, anchor="w")

        self._button(right, "Analyze Now", self._on_analyze).pack(
            fill="x", padx=12, pady=2
        )
        self._button(right, "Stop Analysis", self._on_stop_analysis).pack(
            fill="x", padx=12, pady=1
        )

        self._label(right, text="OVERLAY", font=("Segoe UI", 13, "bold")).pack(
            pady=(12, 4)
        )
        self._button(right, "Show Overlay (F8)", self._on_overlay_show).pack(
            fill="x", padx=12, pady=1
        )
        self._button(right, "Hide Overlay", self._on_overlay_hide).pack(
            fill="x", padx=12, pady=1
        )
        self._button(right, "Next Candidate (F10)", self._on_next_candidate).pack(
            fill="x", padx=12, pady=1
        )
        self.overlay_status = self._label(
            right, text="Overlay: hidden", font=("Segoe UI", 11)
        )
        self.overlay_status.pack(padx=10, pady=2, anchor="w")

        self._label(right, text="COACH", font=("Segoe UI", 13, "bold")).pack(pady=(12, 4))
        self.teach_title = self._label(right, text="Recommendation: –", wraplength=270, justify="left", font=("Segoe UI", 12, "bold"))
        self.teach_title.pack(padx=10, pady=1, anchor="w")
        self.teach_steps = self._label(right, text="", wraplength=270, justify="left", font=("Segoe UI", 11))
        self.teach_steps.pack(padx=10, pady=1, anchor="w")
        self.progress_label = self._label(right, text=self.progress.summary(), wraplength=270, justify="left", font=("Segoe UI", 10))
        self.progress_label.pack(padx=10, pady=4, anchor="w")
        self._button(right, "Piece Lessons", self._on_piece_lessons).pack(fill="x", padx=12, pady=1)
        self._button(right, "Opening Tips", self._on_opening_tips).pack(fill="x", padx=12, pady=1)
        self._button(right, "About / Help", self._on_about).pack(fill="x", padx=12, pady=1)



        # Mode selector already exists on left in Phase 1; ensure mode changes reconfigure


        help_text = (
            "Codes: K Q R B N P (white)\n"
            "       k q r b n p (black)\n"
            "       . = empty"
        )
        self._label(right, text=help_text, font=("Consolas", 11), justify="left").pack(
            padx=12, pady=4, anchor="w"
        )

    def _build_bottom_panel(self):
        bottom = self._frame(self.root, height=140)
        bottom.grid(row=1, column=0, columnspan=3, sticky="ew", padx=8, pady=(0, 8))
        bottom.grid_propagate(False)
        bottom.grid_columnconfigure(0, weight=1)
        bottom.grid_columnconfigure(1, weight=1)

        left_b = self._frame(bottom)
        left_b.grid(row=0, column=0, sticky="nsew", padx=(4, 2), pady=4)
        self._label(left_b, text="MOVE HISTORY", font=("Segoe UI", 12, "bold")).pack(
            anchor="w", padx=6, pady=(2, 2)
        )
        if USE_CTK:
            self.history_text = ctk.CTkTextbox(left_b, height=90, font=("Consolas", 12))
        else:
            self.history_text = tk.Text(
                left_b, height=5, bg="#1e1e1e", fg="#c0c0c0", font=("Consolas", 11)
            )
        self.history_text.pack(fill="both", expand=True, padx=6, pady=(0, 4))

        right_b = self._frame(bottom)
        right_b.grid(row=0, column=1, sticky="nsew", padx=(2, 4), pady=4)
        self._label(right_b, text="LOG", font=("Segoe UI", 12, "bold")).pack(
            anchor="w", padx=6, pady=(2, 2)
        )
        if USE_CTK:
            self.log_text = ctk.CTkTextbox(right_b, height=90, font=("Consolas", 11))
        else:
            self.log_text = tk.Text(
                right_b, height=5, bg="#1e1e1e", fg="#c0c0c0", font=("Consolas", 10)
            )
        self.log_text.pack(fill="both", expand=True, padx=6, pady=(0, 4))
        self._append_log("Phase 3 ready. Select board, Recognize, then play moves.")

    # ------------------------------------------------------------------ logging / status
    def _append_log(self, msg: str):
        ts = datetime.now().strftime("%H:%M:%S")
        line = f"[{ts}] {msg}\n"
        try:
            if USE_CTK:
                self.log_text.insert("end", line)
                self.log_text.see("end")
            else:
                self.log_text.insert(tk.END, line)
                self.log_text.see(tk.END)
        except Exception:
            pass
        logger.info(msg)

    def _set_status(self, text: str):
        self._status = text
        try:
            self.status_label.configure(text=f"Status: {text}")
        except Exception:
            pass

    # ------------------------------------------------------------------ Phase 1 actions
    def _load_saved_region(self):
        region = self.capturer.get_region()
        if region:
            left, top, w, h = region
            self.region_label.configure(text=f"Region: {left}, {top}, {w}×{h}")
            self.coord_entry.delete(0, "end")
            self.coord_entry.insert(0, f"{left} {top} {w} {h}")
            self._append_log(f"Loaded saved region: {left},{top} {w}×{h}")
            frame = self.capturer.capture()
            if frame is not None:
                self._update_preview(frame)

    def _on_select_region(self):
        self._append_log("Opening region selector…")
        self.root.withdraw()
        try:
            region = select_board_region()
        finally:
            self.root.deiconify()
            self.root.lift()
            self.root.focus_force()

        if region is None:
            self._append_log("Region selection cancelled.")
            return

        left, top, w, h = region
        self.capturer.set_region(left, top, w, h)
        self.region_label.configure(text=f"Region: {left}, {top}, {w}×{h}")
        self.coord_entry.delete(0, "end")
        self.coord_entry.insert(0, f"{left} {top} {w} {h}")
        self._append_log(f"Region set: {left},{top} {w}×{h}")
        self._set_next_step("Click New Game OR Recognize, then Sync")
        self.overlay.set_region(left, top, w, h)
        # Small delay so the main window is visible again before capture
        self.root.after(200, self._capture_after_region_select)

    def _capture_after_region_select(self):
        """Grab frame after region select and show preview + recognition."""
        try:
            frame = self.capturer.capture()
        except Exception as e:
            logger.exception("Capture after region select failed")
            self._append_log(f"Capture error: {e}")
            messagebox.showwarning("Capture failed", str(e))
            return
        if frame is None:
            self._append_log("Capture returned empty – check monitor / region coordinates.")
            messagebox.showwarning(
                "Capture failed",
                "Could not grab the selected region.\n\n"
                "Tips for dual monitors:\n"
                "• Select the region on the same screen as the chess board\n"
                "• Or type coordinates and click Apply Coordinates\n"
                "• Then click Recognize Now",
            )
            self._set_next_step("Apply Coordinates or re-select region")
            return
        mean_v = float(frame.mean())
        self._last_frame = frame
        self._append_log(
            f"Preview capture OK {frame.shape[1]}x{frame.shape[0]} mean={mean_v:.1f}"
        )
        if mean_v < 8.0:
            self._append_log("WARNING: frame is almost black – wrong screen region?")
        try:
            self._update_preview(frame)
        except Exception as e:
            logger.exception("Preview update failed after select")
            self._append_log(f"Preview error: {e}")
        self._set_next_step("Click New Game (start position)")
        # Do not auto-run broken full OCR; user should use New Game for chess.com
        # Optional light preview only

    def _on_clear_region(self):
        self.capturer.clear_region()
        self.region_label.configure(text="Region: not set")
        self.coord_entry.delete(0, "end")
        self._last_result = None
        if USE_CTK:
            self.preview_label.configure(image=None, text="Select a board region to begin")
        else:
            self.preview_label.configure(image="", text="Select a board region to begin")
        self._preview_photo = None
        self._append_log("Region cleared.")

    def _on_apply_coords(self):
        raw = self.coord_entry.get().strip().replace(",", " ")
        parts = raw.split()
        if len(parts) != 4:
            messagebox.showwarning("Invalid coordinates", "Enter: Left  Top  Width  Height")
            return
        try:
            left, top, w, h = (int(p) for p in parts)
        except ValueError:
            messagebox.showwarning("Invalid coordinates", "All values must be integers.")
            return
        if w < 80 or h < 80:
            messagebox.showwarning("Too small", "Width and height must be ≥ 80 px.")
            return
        self.capturer.set_region(left, top, w, h)
        self.region_label.configure(text=f"Region: {left}, {top}, {w}×{h}")
        self._append_log(f"Region applied: {left},{top} {w}×{h}")
        frame = self.capturer.capture()
        if frame is not None:
            self._update_preview(frame)
            self._run_recognition(frame)

    def _on_start(self):
        if self.capturer.get_region() is None:
            messagebox.showinfo("No region", "Select a board region first.")
            return
        if self._worker is not None and self._worker.is_running and not self._worker.is_paused:
            self._append_log("Monitoring already active.")
            return
        if self._worker is None or not self._worker.is_running:
            self._worker = CaptureWorker(
                self.capturer,
                on_frame=self._on_new_frame,
            )
            self._worker.start()
        else:
            self._worker.resume()
        self._status = "Monitoring"
        try:
            self.status_label.configure(text="Status: Monitoring")
        except Exception:
            pass
        self._append_log("Monitoring started.")
        if self.game.synced:
            self._set_next_step("Play on the board – moves are tracked live")
        else:
            self._set_next_step("Click New Game (start position), then play")


    def _on_pause(self):
        if self._worker and self._worker.is_running:
            self._worker.pause()
            self._set_status("Paused")
            self._append_log("Monitoring paused.")
        else:
            self._append_log("Nothing to pause.")

    def _on_resume(self):
        if self._worker and self._worker.is_running and self._worker.is_paused:
            self._worker.resume()
            self._set_status("Monitoring")
            self._append_log("Monitoring resumed.")
        elif self._worker is None or not self._worker.is_running:
            self._on_start()
        else:
            self._append_log("Already running.")

    def _on_stop(self):
        if self._worker:
            self._worker.stop()
            self._worker = None
        self._set_status("Stopped")
        self._append_log("Monitoring stopped.")

    def _on_new_frame(self, frame: np.ndarray):
        with self._lock:
            self._last_frame = frame
            self._frame_count += 1
            self._change_count += 1
        self.root.after(0, self._on_frame_ui, frame)

    def _on_frame_ui(self, frame: np.ndarray):
        self.stats_label.configure(
            text=f"Frames: {self._frame_count}  |  Changes: {self._change_count}"
        )
        if self._recognize_on_change:
            self._run_recognition(frame)
        else:
            self._update_preview(frame)

    # ------------------------------------------------------------------ Phase 2
    def _on_recognize_now(self):
        if self.capturer.get_region() is None:
            messagebox.showinfo("No region", "Select a board region first.")
            return
        frame = self.capturer.capture()
        if frame is None:
            messagebox.showinfo(
                "No image",
                "Could not capture the region.\n"
                "Check that the coordinates cover the chess board on the correct monitor.",
            )
            return
        self._last_frame = frame
        self._update_preview(frame)
        self._run_recognition(frame)

    def _on_flip_orientation(self):
        self._orientation = (
            "black_bottom" if self._orientation == "white_bottom" else "white_bottom"
        )
        self.orient_label.configure(text=f"Orientation: {self._orientation.replace('_', ' ')}")
        self._append_log(f"Orientation set to {self._orientation}")
        self.overlay.set_orientation(self._orientation)
        if self._last_frame is not None:
            self._run_recognition(self._last_frame)
        elif self.capturer.get_last_frame() is not None:
            self._run_recognition(self.capturer.get_last_frame())

    def _run_recognition(self, frame: np.ndarray):
        self._set_status("Recognizing…")
        live = bool(getattr(self.game, "synced", False))
        if live:
            self._append_log("Live tracking (occupancy)…")
        else:
            self._append_log("Running piece recognition…")

        def work():
            try:
                if live:
                    self.root.after(0, self._live_track_frame, frame)
                    return
                else:
                    result = recognize_board(
                        frame,
                        force_orientation=self._orientation,
                        white_to_move=True,
                    )
                    self.root.after(0, self._on_recognition_done, result, frame)
            except Exception as e:
                logger.exception("Recognition failed")
                self.root.after(0, self._on_recognition_error, str(e))

        threading.Thread(target=work, daemon=True, name="Recognize").start()


    def _live_track_frame(self, frame):
        """Detect moves from occupancy changes while game is synced."""
        try:
            from vision.board_detector import detect_board_quad, warp_board
            from vision.square_extractor import extract_squares
            from config import CONFIG
            import numpy as np

            if frame is None:
                return
            self._last_frame = frame
            self._update_preview(frame)

            quad = detect_board_quad(frame)
            if quad is None:
                self._append_log("Live: board not found in frame")
                return
            warped = warp_board(frame, quad, size=512)
            squares = extract_squares(warped, target_size=CONFIG.vision.square_size)
            if self._orientation == "black_bottom":
                squares = list(reversed(squares))

            occ, _confs = occupancy_map(squares)
            board = self.game.board.board
            move, reason = detect_live_move(board, occ, prev_observed=self._prev_occ)
            # Always keep latest occupancy for next frame-diff
            self._prev_occ = list(occ)

            if move is None:
                if reason not in ("no_change",):
                    self._append_log(f"Live: no move ({reason})")
                return

            san = board.san(move)
            self._append_log(f"Live move detected: {san} ({reason})")
            try:
                self.game.board.push_move(move)
            except Exception as e:
                self._append_log(f"Live apply failed: {e}")
                return
            self.game.synced = True
            self._refresh_game_ui()
            self._set_next_step("Analyzing new position…")
            try:
                self.overlay.clear()
            except Exception:
                pass
            self.root.after(150, self._on_analyze)
        except Exception as e:
            logger.exception("Live tracking error")
            self._append_log(f"Live tracking error: {e}")

    def _on_recognition_error(self, msg: str):
        self._set_status("Recognition error")
        self._append_log(f"Recognition error: {msg}")
        messagebox.showerror("Recognition failed", msg)

    def _on_recognition_done(self, result: RecognitionResult, frame: np.ndarray):
        self._last_result = result
        if not result.success:
            self._set_status("Recognition failed")
            self._append_log(f"Recognition failed: {result.error}")
            self._update_preview(frame)
            return

        self._set_status("Recognized")
        if result.is_valid_position:
            self._set_next_step("Sync Position, then Analyze Now")
        else:
            self._set_next_step("Fix pieces OR click New Game (start position)")
        low = len(result.low_confidence_indices)
        self._append_log(
            f"Recognized – valid={result.is_valid_position}  low_conf={low}  "
            f"FEN={result.fen.split()[0] if result.fen else '?'}"
        )

        # Update right panel
        fen_short = result.fen.split()[0] if result.fen else "–"
        self.fen_label.configure(text=f"FEN: {fen_short}")
        self.valid_label.configure(
            text=f"Validation: {'OK' if result.is_valid_position else result.validation_message}"
        )
        if result.low_confidence_indices:
            names = [square_index_to_name(i) for i in result.low_confidence_indices[:12]]
            extra = "…" if len(result.low_confidence_indices) > 12 else ""
            self.lowconf_label.configure(
                text=f"Low confidence ({low}): {', '.join(names)}{extra}"
            )
        else:
            self.lowconf_label.configure(text="Low confidence: none")

        # Draw annotated preview
        self._update_preview_with_recognition(frame, result)

        # Feed into game controller for move detection
        try:
            self.game.on_recognition(result)
            self._refresh_game_ui()
        except Exception as e:
            logger.exception("Game controller error: %s", e)

    def _set_preview_image(self, pil_img: Image.Image):
        """Show a PIL image in the preview label (CTk or Tk)."""
        if USE_CTK:
            try:
                self._preview_photo = ctk.CTkImage(
                    light_image=pil_img, dark_image=pil_img,
                    size=(pil_img.width, pil_img.height),
                )
            except Exception:
                self._preview_photo = ImageTk.PhotoImage(pil_img)
        else:
            self._preview_photo = ImageTk.PhotoImage(pil_img)
        try:
            self.preview_label.configure(image=self._preview_photo, text="")
        except Exception:
            try:
                self.preview_label.configure(image=self._preview_photo)
            except Exception as e:
                logger.exception("Preview configure failed: %s", e)

    def _update_preview(self, frame: np.ndarray):
        try:
            if frame is None or frame.size == 0:
                return
            self._last_frame = frame
            mean_v = float(frame.mean())
            if mean_v < 8.0:
                self._append_log(
                    f"Warning: capture looks black (mean={mean_v:.1f}). "
                    "Wrong monitor or region? Recalibrate tightly on the board."
                )
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            h, w = rgb.shape[:2]
            max_side = 480
            scale = min(max_side / max(w, 1), max_side / max(h, 1), 1.0)
            new_w, new_h = max(1, int(w * scale)), max(1, int(h * scale))
            resized = cv2.resize(rgb, (new_w, new_h), interpolation=cv2.INTER_AREA)
            img = Image.fromarray(resized)
            self._set_preview_image(img)
        except Exception as e:
            logger.exception("Preview update failed: %s", e)

    def _update_preview_with_recognition(self, frame: np.ndarray, result: RecognitionResult):
        """Draw grid + piece labels + low-confidence highlights on the preview."""
        try:
            # Prefer the warped board if available (square, clean)
            src = result.warped_board if result.warped_board is not None else frame
            if len(src.shape) == 2:
                rgb = cv2.cvtColor(src, cv2.COLOR_GRAY2RGB)
            else:
                rgb = cv2.cvtColor(src, cv2.COLOR_BGR2RGB)

            h, w = rgb.shape[:2]
            max_side = 480
            scale = min(max_side / max(w, 1), max_side / max(h, 1), 1.0)
            new_w, new_h = max(1, int(w * scale)), max(1, int(h * scale))
            resized = cv2.resize(rgb, (new_w, new_h), interpolation=cv2.INTER_AREA)
            img = Image.fromarray(resized)
            draw = ImageDraw.Draw(img)

            sq_w = new_w / 8
            sq_h = new_h / 8

            # Grid
            for i in range(9):
                x = int(i * sq_w)
                y = int(i * sq_h)
                draw.line([(x, 0), (x, new_h)], fill=(0, 200, 120), width=1)
                draw.line([(0, y), (new_w, y)], fill=(0, 200, 120), width=1)

            # Labels (small)
            try:
                font = ImageFont.truetype("arial.ttf", 11)
            except Exception:
                font = ImageFont.load_default()

            for sq in result.squares:
                # Map a1..h8 to image coordinates (white at bottom of warped image)
                file = sq.index % 8
                rank = sq.index // 8
                # In extract_squares, rank 0 = a1 is at bottom of image when white_bottom
                # After possible reverse for black_bottom, codes are always a1..h8
                # Warped image always has rank 8 at top, rank 1 at bottom
                col = file
                row = 7 - rank
                x0 = int(col * sq_w)
                y0 = int(row * sq_h)
                x1 = int((col + 1) * sq_w)
                y1 = int((row + 1) * sq_h)

                if sq.is_low_confidence:
                    draw.rectangle([x0 + 1, y0 + 1, x1 - 1, y1 - 1], outline=(255, 80, 80), width=2)

                if sq.code != ".":
                    label = sq.code
                    # Center-ish
                    tx = x0 + 4
                    ty = y0 + 2
                    draw.text((tx, ty), label, fill=(255, 255, 0), font=font)

            self._set_preview_image(img)
        except Exception as e:
            logger.exception("Annotated preview failed: %s", e)
            self._update_preview(frame)

    def _on_apply_correction(self):
        if self._last_result is None or not self._last_result.success:
            messagebox.showinfo("No position", "Recognize a position first.")
            return
        name = self.corr_square.get().strip().lower()
        code = self.corr_code.get().strip()
        if len(name) != 2 or name[0] not in "abcdefgh" or name[1] not in "12345678":
            messagebox.showwarning("Invalid square", "Enter a square like e4 or a1.")
            return
        if code not in PIECE_NAMES:
            messagebox.showwarning(
                "Invalid piece",
                "Use KQRBNP (white), kqrbnp (black), or . for empty.",
            )
            return
        from vision.square_extractor import name_to_square_index
        idx = name_to_square_index(name)
        self._last_result = apply_manual_correction(self._last_result, idx, code)
        self._append_log(f"Corrected {name} → {PIECE_NAMES.get(code, code)}")

        # Refresh panels
        r = self._last_result
        fen_short = r.fen.split()[0] if r.fen else "–"
        self.fen_label.configure(text=f"FEN: {fen_short}")
        self.valid_label.configure(
            text=f"Validation: {'OK' if r.is_valid_position else r.validation_message}"
        )
        low = len(r.low_confidence_indices)
        if r.low_confidence_indices:
            names = [square_index_to_name(i) for i in r.low_confidence_indices[:12]]
            self.lowconf_label.configure(
                text=f"Low confidence ({low}): {', '.join(names)}"
            )
        else:
            self.lowconf_label.configure(text="Low confidence: none")

        # Redraw
        frame = self._last_frame if self._last_frame is not None else self.capturer.get_last_frame()
        if frame is not None:
            self._update_preview_with_recognition(frame, r)


    # ------------------------------------------------------------------ Phase 6 teaching
    def _show_teaching_card(self, result):
        if not result or not result.success or not result.best:
            return
        board = self.game.board.board
        card = build_teaching_card(
            board, result.best.move,
            score_cp=result.score_cp, mate=result.mate,
            level=self.teach_level,
        )
        self.progress.record_explanation()
        try:
            self.teach_title.configure(text=card["title"])
            steps_txt = "\n\n".join(f"{s['title']}\n{s['text']}" for s in card["steps"][:6])
            self.teach_steps.configure(text=steps_txt)
            self.progress_label.configure(text=self.progress.summary())
        except Exception:
            pass
        self._append_log(f"Coach: {card['title']}")

    def _on_piece_lessons(self):
        names = list_piece_lessons()
        lines = []
        for n in names:
            les = get_piece_lesson(n)
            lines.append(f"{les['title']}\n{les['how']}\nTip: {les['tip']}\n")
            self.progress.complete_lesson(n)
        msg = "\n".join(lines)
        self.progress_label.configure(text=self.progress.summary())
        messagebox.showinfo("Piece Lessons", msg[:1500])

    def _on_opening_tips(self):
        tips = opening_tips_for_position(self.game.board.board)
        messagebox.showinfo("Opening Tips", "\n\n".join(tips))




    # ------------------------------------------------------------------ Phase 3 game controls
    def _refresh_game_ui(self):
        try:
            self.game_status_label.configure(text=self.game.board.status_text())
        except Exception:
            pass
        try:
            hist = self.game.board.move_list_text() or "(no moves yet)"
            if USE_CTK:
                self.history_text.delete("1.0", "end")
                self.history_text.insert("1.0", hist)
            else:
                self.history_text.delete("1.0", tk.END)
                self.history_text.insert("1.0", hist)
        except Exception:
            pass
        try:
            if self.game.synced:
                fen_short = self.game.board.fen().split()[0]
                self.fen_label.configure(text=f"FEN: {fen_short}")
        except Exception:
            pass

    def _on_move_detected(self, pending):
        self._pending_move = pending
        d = pending.detection
        self.root.after(0, self._show_pending_move, d)

    def _show_pending_move(self, d):
        flags = []
        if getattr(d, "is_capture", False):
            flags.append("capture")
        if getattr(d, "is_castle", False):
            flags.append("castle")
        if getattr(d, "is_en_passant", False):
            flags.append("en passant")
        if getattr(d, "is_promotion", False):
            flags.append("promotion")
        flag_s = f" ({', '.join(flags)})" if flags else ""
        try:
            self.detected_move_label.configure(
                text=f"Detected: {d.san}{flag_s}  [{d.reason}]"
            )
        except Exception:
            pass
        self._append_log(f"Move detected: {d.san} ({d.reason})")
        if d.move:
            self._last_move_squares = (d.move.from_square, d.move.to_square)
        if d.reason in ("exact_match", "refined_match"):
            if self.game.auto_apply_if_exact():
                self._append_log(f"Auto-applied: {d.san}")
                try:
                    self.detected_move_label.configure(text=f"Applied: {d.san}")
                except Exception:
                    pass
                self._pending_move = None
                self._refresh_game_ui()
                self._analyze_after_move()

    def _on_move_applied(self, move, san: str):
        self.root.after(0, lambda: self._append_log(f"Move applied: {san}"))
        self.root.after(0, self._refresh_game_ui)
        self.root.after(0, self._analyze_after_move)
        self.overlay.clear()
        if self.overlay.visible:
            self.overlay.redraw()


    def _on_manual_move(self):
        """Apply a move typed as SAN (e4, Nf3) or UCI (e2e4) – works for either side."""
        raw = ""
        try:
            raw = self.manual_move_entry.get().strip()
        except Exception:
            pass
        if not raw:
            messagebox.showinfo("Move", "Type a move like e4, Nf3, or e2e4")
            return
        if not self.game.synced:
            self._bootstrap_start_position(run_analyze_after=False)
        board = self.game.board.board
        move = None
        # UCI
        try:
            if len(raw) >= 4 and raw[0] in "abcdefgh" and raw[1] in "12345678":
                move = chess.Move.from_uci(raw[:4] + (raw[4:] if len(raw) > 4 else ""))
                if move not in board.legal_moves:
                    # try with promotion q
                    if len(raw) == 4:
                        move = chess.Move.from_uci(raw + "q")
        except Exception:
            move = None
        if move is None or move not in board.legal_moves:
            try:
                move = board.parse_san(raw)
            except Exception:
                move = None
        if move is None or move not in board.legal_moves:
            messagebox.showwarning(
                "Illegal move",
                f"Could not play '{raw}' in the current position.\n"
                f"Side to move: {'White' if board.turn else 'Black'}",
            )
            self._append_log(f"Manual move rejected: {raw}")
            return
        san = board.san(move)
        self.game.board.push_move(move)
        self.game.synced = True
        try:
            self.manual_move_entry.delete(0, "end")
        except Exception:
            pass
        self._append_log(f"Manual move applied: {san}")
        self._refresh_game_ui()
        self._set_next_step("Analyzing… then play the suggestion")
        try:
            self.overlay.clear()
        except Exception:
            pass
        self.root.after(150, self._on_analyze)

    def _on_confirm_move(self):
        if self.game.pending is None:
            self._append_log("No pending move to confirm.")
            return
        san = self.game.pending.detection.san
        if self.game.confirm_pending():
            self._append_log(f"Confirmed: {san}")
            try:
                self.detected_move_label.configure(text=f"Applied: {san}")
            except Exception:
                pass
            self._pending_move = None
            self._refresh_game_ui()
            self._analyze_after_move()
        else:
            self._append_log("Failed to confirm move.")

    def _on_reject_move(self):
        if self.game.pending is None:
            self._append_log("No pending move to reject.")
            return
        self.game.reject_pending()
        self._pending_move = None
        try:
            self.detected_move_label.configure(text="Detected: – (rejected)")
        except Exception:
            pass
        self._append_log("Pending move rejected.")

    def _on_undo(self):
        move = self.game.undo()
        if move is None:
            self._append_log("Nothing to undo.")
            return
        self._append_log(f"Undo: {move.uci()}")
        self._last_move_squares = None
        self.overlay.clear()
        self._refresh_game_ui()

    def _on_reset_game(self):
        self.game.reset_game()
        self._pending_move = None
        self._last_move_squares = None
        try:
            self.detected_move_label.configure(text="Detected: –")
        except Exception:
            pass
        self.overlay.clear()
        self._append_log("Game reset to starting position.")
        self._refresh_game_ui()

    def _on_sync_position(self):
        if self._last_result is None or not self._last_result.success:
            messagebox.showinfo(
                "No recognition",
                "Screen recognition is unreliable on chess.com.\n\n"
                "Use instead:\n"
                "• 1. Use Starting Position\n"
                "• Or type moves in Manual move (e4 / e2e4)",
            )
            return
        if self.game.sync_from_recognition(self._last_result, force=True):
            self._append_log("Position synced from recognition.")
            self._refresh_game_ui()
        else:
            messagebox.showwarning("Sync failed", self.game.last_error or "Could not sync")

    def _on_export_fen(self):
        fen = self.game.export_fen()
        try:
            self.root.clipboard_clear()
            self.root.clipboard_append(fen)
        except Exception:
            pass
        self._append_log(f"FEN copied: {fen}")
        messagebox.showinfo("FEN exported", fen)

    def _on_import_fen(self):
        fen = simpledialog.askstring("Import FEN", "Paste FEN string:")
        if not fen:
            return
        if self.game.import_fen(fen.strip()):
            self._append_log("FEN imported.")
            self._refresh_game_ui()
        else:
            messagebox.showerror("Invalid FEN", "Could not parse that FEN.")

    def _on_export_pgn(self):
        pgn = self.game.export_pgn()
        try:
            self.root.clipboard_clear()
            self.root.clipboard_append(pgn)
        except Exception:
            pass
        self._append_log("PGN copied to clipboard.")
        messagebox.showinfo("PGN exported", pgn[:500] + ("…" if len(pgn) > 500 else ""))

    def _on_import_pgn(self):
        pgn = simpledialog.askstring("Import PGN", "Paste PGN text:")
        if not pgn:
            return
        if self.game.import_pgn(pgn):
            self._append_log("PGN imported.")
            self._refresh_game_ui()
        else:
            messagebox.showerror("Invalid PGN", "Could not parse that PGN.")

    # ------------------------------------------------------------------ Phase 4 analysis

    def _on_played_suggestion(self):
        """One-click: apply last engine best move as played on the real board."""
        if not self.game.synced:
            self._bootstrap_start_position(run_analyze_after=False)
        result = self._last_analysis
        if result is None or not result.success or result.best is None:
            messagebox.showinfo(
                "No suggestion",
                "Click Analyze Now first, play that move on chess.com,\n"
                "then click this button.",
            )
            return
        move = result.best.move
        board = self.game.board.board
        if move not in board.legal_moves:
            messagebox.showwarning(
                "Stale suggestion",
                "That move is no longer legal. Click Analyze Now again.",
            )
            return
        san = board.san(move)
        self.game.board.push_move(move)
        self.game.synced = True
        self._prev_occ = None
        self._append_log(f"Applied suggested move: {san}")
        self._refresh_game_ui()
        self._set_next_step("Analyzing opponent reply…")
        try:
            self.overlay.clear()
        except Exception:
            pass
        self.root.after(150, self._on_analyze)

    def _on_analyze(self):
        if not self.game.synced:
            # Chess.com piece OCR is unreliable – bootstrap starting position automatically
            self._append_log("Not synced – loading starting position so analysis can run…")
            self._bootstrap_start_position(run_analyze_after=True)
            return
        if self._last_result is not None and not self._last_result.is_valid_position:
            # still allow if user forced sync on a legal FEN
            pass
        self._append_log("Starting Stockfish analysis…")
        try:
            self.engine_status_label.configure(text="Engine: analyzing…")
        except Exception:
            pass
        board = self.game.board.board.copy(stack=False)
        mode = CONFIG.analysis_mode
        try:
            mode = self.mode_var.get()
            CONFIG.analysis_mode = mode
        except Exception:
            pass
        gen = self._analysis_generation

        def on_done(result):
            self.root.after(0, self._on_analysis_result, result, gen)

        self.analyzer.analyze_async(board, mode=mode, callback=on_done)

    def _on_stop_analysis(self):
        self.analyzer.cancel()
        self._analysis_generation += 1
        self._append_log("Analysis cancelled.")
        try:
            self.engine_status_label.configure(text="Engine: idle (cancelled)")
        except Exception:
            pass
        self.overlay.clear()

    def _on_analysis_result(self, result, gen: int):
        if gen != self._analysis_generation:
            return
        self._last_analysis = result
        if not result.success:
            self._append_log(f"Analysis failed: {result.error}")
            try:
                self.engine_status_label.configure(
                    text=f"Engine: error – {str(result.error)[:60]}"
                )
            except Exception:
                pass
            return
        best = result.best
        self._append_log(
            f"Best: {best.san}  eval={result.score_str}  depth={result.depth}  "
            f"{result.time_s:.2f}s  mode={result.mode}"
        )
        try:
            piece = self.game.board.board.piece_at(best.move.from_square)
            piece_name = piece.symbol().upper() if piece else "?"
            from_sq = chess.square_name(best.move.from_square)
            to_sq = chess.square_name(best.move.to_square)
            self.best_move_label.configure(
                text=f"Best: {best.san}  ({piece_name} {from_sq}→{to_sq})"
            )
            self.eval_label.configure(
                text=f"Eval: {result.score_str}  |  {result.score_text}"
            )
            self.eval_bar_label.configure(text=result.eval_bar)
            alts = []
            for c in result.candidates[1:4]:
                alts.append(f"{c.rank}. {c.san} ({c.score_str})")
            self.candidates_label.configure(
                text="Candidates:\n" + ("\n".join(alts) if alts else best.san)
            )
            if result.threats:
                t = result.threats
                parts = [t.material_imbalance]
                if t.hanging:
                    parts.append("Hanging: " + ", ".join(t.hanging[:4]))
                if t.notes:
                    parts.append(t.notes[0][:80])
                self.threats_label.configure(text=" | ".join(parts))
            ver = self.analyzer.engine.version() or "Stockfish"
            self.engine_status_label.configure(
                text=f"Engine: {ver}  depth={result.depth}  {result.time_s:.2f}s"
            )
        except Exception as e:
            logger.exception("UI analysis update failed: %s", e)
        self._candidate_index = 0
        self._prev_occ = None  # last occupancy map for frame-diff
        self._push_analysis_to_overlay()
        if self.overlay.visible:
            self.overlay.redraw()
        self._show_teaching_card(result)

    def _analyze_after_move(self):
        self._analysis_generation += 1
        self.root.after(100, self._on_analyze)

    # ------------------------------------------------------------------ Phase 5 overlay
    def _bind_overlay_keys(self):
        # Shortcuts work when the main ChessAICoach window has keyboard focus
        self.root.bind("<F8>", lambda e: self._on_overlay_toggle())
        self.root.bind("<F9>", lambda e: self._on_overlay_toggle_arrow())
        self.root.bind("<F10>", lambda e: self._on_next_candidate())
        self.root.bind("<Escape>", lambda e: self._on_overlay_hide())

    def _sync_overlay_region(self):
        region = self.capturer.get_region()
        if region:
            self.overlay.set_region(*region)
        self.overlay.set_orientation(self._orientation)

    def _on_overlay_show(self):
        self._sync_overlay_region()
        if self.overlay.region is None:
            messagebox.showinfo("No region", "Select a board region first.")
            return
        self.overlay.create(self.root)
        self._push_analysis_to_overlay()
        self.overlay.show()
        try:
            self.overlay_status.configure(text="Overlay: visible")
        except Exception:
            pass
        self._append_log("Overlay shown.")

    def _on_overlay_hide(self):
        self.overlay.hide()
        try:
            self.overlay_status.configure(text="Overlay: hidden")
        except Exception:
            pass

    def _on_overlay_toggle(self):
        if self.overlay.visible:
            self._on_overlay_hide()
        else:
            self._on_overlay_show()

    def _on_overlay_toggle_arrow(self):
        if self.overlay.visible and self.overlay._arrows:
            self.overlay.clear(bump_generation=False)
            self.overlay.redraw()
        else:
            self._push_analysis_to_overlay()
            if self.overlay.visible:
                self.overlay.redraw()

    def _push_analysis_to_overlay(self):
        result = self._last_analysis
        if result is None or not result.success or not result.candidates:
            self.overlay.clear()
            return
        self._sync_overlay_region()
        idx = max(0, min(self._candidate_index, len(result.candidates) - 1))
        cand = result.candidates[idx]
        gen = self.overlay.bump_generation()
        label = cand.san
        if result.score_str and idx == 0:
            label = f"{cand.san}  {result.score_str}"
        self.overlay.set_candidate(
            cand.move.from_square,
            cand.move.to_square,
            label=label,
            generation=gen,
        )

    def _on_next_candidate(self):
        result = self._last_analysis
        if result is None or not result.candidates:
            self._append_log("No candidates to cycle.")
            return
        self._candidate_index = (self._candidate_index + 1) % len(result.candidates)
        cand = result.candidates[self._candidate_index]
        self._append_log(f"Candidate {self._candidate_index + 1}: {cand.san}")
        self._push_analysis_to_overlay()
        if self.overlay.visible:
            self.overlay.redraw()
        try:
            self.best_move_label.configure(
                text=f"Showing: {cand.san}  ({self._candidate_index + 1}/{len(result.candidates)})"
            )
        except Exception:
            pass



    def _set_next_step(self, text_msg: str):
        try:
            self.next_step_label.configure(text=f"NEXT: {text_msg}")
        except Exception:
            pass
        self._append_log(f"Next: {text_msg}")


    def _bootstrap_start_position(self, run_analyze_after: bool = False):
        """Load standard chess starting position and mark synced (no OCR needed)."""
        try:
            self.game.reset_game()
        except Exception as e:
            logger.exception("reset_game failed")
            messagebox.showerror("Error", f"Could not reset game: {e}")
            return
        self.game.synced = True
        try:
            self.game._samples.clear()
        except Exception:
            pass
        self.game.pending = None
        self._pending_move = None
        self._last_analysis = None
        self._refresh_game_ui()
        fen = self.game.board.fen()
        try:
            self.fen_label.configure(text=f"FEN: {fen.split()[0]}")
            self.valid_label.configure(text="Validation: OK (start position)")
            self.lowconf_label.configure(text="Low confidence: none")
        except Exception:
            pass
        self._prev_occ = None
        self._append_log("Synced to standard starting position.")
        self._set_next_step("Analyze Now → then Show Overlay (F8)")
        if run_analyze_after:
            self.root.after(250, self._on_analyze)

    def _on_new_game_position(self):
        """User clicked New Game – sync start position and analyze."""
        self._bootstrap_start_position(run_analyze_after=True)



    def _board_codes_from_game(self):
        """64 FEN codes a1..h8 from authoritative game board."""
        import chess as _chess
        codes = ["."] * 64
        b = self.game.board.board
        for sq in _chess.SQUARES:
            p = b.piece_at(sq)
            if p is not None:
                codes[sq] = p.symbol()
        return codes

    def _on_about(self):
        msg = (
            f"Chess AI Coach v{APP_VERSION}\n\n"
            "Offline beginner chess teacher.\n"
            "1) Select board region\n"
            "2) Recognize & Sync\n"
            "3) Analyze Now\n"
            "4) Read COACH steps\n"
            "5) F8 overlay arrow\n\n"
            "Stockfish must be installed separately.\n"
            "See QUICKSTART.md and README.md."
        )
        messagebox.showinfo("About Chess AI Coach", msg)

    def _on_close(self):
        self._append_log("Shutting down…")
        if self._worker:
            self._worker.stop()
        try:
            self.analyzer.cancel()
            self.analyzer.engine.stop()
        except Exception:
            pass
        try:
            self.overlay.destroy()
        except Exception:
            pass
        self.capturer.release()
        try:
            CONFIG.save()
        except Exception:
            pass
        self.root.destroy()


def main():
    app = ChessAICoachApp()
    app.root.mainloop()


if __name__ == "__main__":
    main()
