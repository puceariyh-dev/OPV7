"""
Interactive chessboard region selector.
User draws a rectangle over the board; we store the screen coordinates.
Uses a lightweight Tkinter fullscreen overlay (no heavy dependencies).
"""

from __future__ import annotations

import logging
import tkinter as tk
from typing import Optional, Tuple, Callable

logger = logging.getLogger("chess_coach.selector")


class BoardSelector:
    """Fullscreen semi-transparent overlay for selecting a rectangular region."""

    def __init__(self, on_selected: Optional[Callable[[Tuple[int, int, int, int]], None]] = None):
        self.on_selected = on_selected
        self.result: Optional[Tuple[int, int, int, int]] = None
        self._root: Optional[tk.Tk] = None
        self._canvas: Optional[tk.Canvas] = None
        self._start_x = 0
        self._start_y = 0
        self._rect_id = None
        self._info_id = None

    def select(self) -> Optional[Tuple[int, int, int, int]]:
        """
        Block until the user selects a region or cancels.
        Returns (left, top, width, height) in screen coordinates, or None.
        """
        self.result = None
        self._root = tk.Tk()
        self._root.attributes("-fullscreen", True)
        try:
            self._root.attributes("-alpha", 0.35)
        except tk.TclError:
            pass  # some environments do not support alpha
        self._root.attributes("-topmost", True)
        self._root.configure(bg="black")
        self._root.title("Select Chessboard Region")

        screen_w = self._root.winfo_screenwidth()
        screen_h = self._root.winfo_screenheight()

        self._canvas = tk.Canvas(
            self._root,
            width=screen_w,
            height=screen_h,
            bg="black",
            highlightthickness=0,
            cursor="cross",
        )
        self._canvas.pack(fill=tk.BOTH, expand=True)

        # Instruction banner
        self._canvas.create_rectangle(0, 0, screen_w, 70, fill="#111111", outline="")
        self._canvas.create_text(
            screen_w // 2,
            25,
            text="Drag a rectangle tightly around the chessboard",
            fill="#00FF88",
            font=("Segoe UI", 16, "bold"),
        )
        self._canvas.create_text(
            screen_w // 2,
            50,
            text="ENTER = confirm   |   ESC or Right-click = cancel",
            fill="#CCCCCC",
            font=("Segoe UI", 12),
        )

        self._info_id = self._canvas.create_text(
            screen_w // 2,
            screen_h - 30,
            text="",
            fill="#AAAAAA",
            font=("Segoe UI", 11),
        )

        self._canvas.bind("<ButtonPress-1>", self._on_press)
        self._canvas.bind("<B1-Motion>", self._on_drag)
        self._canvas.bind("<ButtonRelease-1>", self._on_release)
        self._root.bind("<Return>", self._on_confirm)
        self._root.bind("<Escape>", self._on_cancel)
        self._root.bind("<Button-3>", self._on_cancel)

        # Focus so key bindings work immediately
        self._root.focus_force()
        self._root.mainloop()
        return self.result

    def _on_press(self, event):
        self._start_x = event.x
        self._start_y = event.y
        if self._rect_id:
            self._canvas.delete(self._rect_id)
        self._rect_id = self._canvas.create_rectangle(
            self._start_x, self._start_y, self._start_x, self._start_y,
            outline="#00FF88", width=3,
        )

    def _on_drag(self, event):
        if self._rect_id:
            self._canvas.coords(self._rect_id, self._start_x, self._start_y, event.x, event.y)
            w = abs(event.x - self._start_x)
            h = abs(event.y - self._start_y)
            self._canvas.itemconfigure(
                self._info_id,
                text=f"Selection: {w} × {h} px",
            )

    def _on_release(self, event):
        pass  # keep rectangle visible until confirm

    def _on_confirm(self, event=None):
        if self._rect_id is None:
            return
        coords = self._canvas.coords(self._rect_id)
        if len(coords) < 4:
            return
        x1, y1, x2, y2 = coords
        left = int(min(x1, x2))
        top = int(min(y1, y2))
        width = int(abs(x2 - x1))
        height = int(abs(y2 - y1))
        if width < 80 or height < 80:
            self._canvas.itemconfigure(
                self._info_id,
                text="Selection too small – drag a larger rectangle around the board",
            )
            return
        self.result = (left, top, width, height)
        logger.info("Region selected: %s", self.result)
        if self.on_selected:
            try:
                self.on_selected(self.result)
            except Exception as e:
                logger.exception("on_selected callback error: %s", e)
        self._cleanup()

    def _on_cancel(self, event=None):
        self.result = None
        logger.info("Region selection cancelled")
        self._cleanup()

    def _cleanup(self):
        if self._root:
            try:
                self._root.quit()
                self._root.destroy()
            except Exception:
                pass
            self._root = None


def select_board_region() -> Optional[Tuple[int, int, int, int]]:
    """Convenience function – blocks until selection or cancel."""
    selector = BoardSelector()
    return selector.select()
