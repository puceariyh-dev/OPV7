"""
Transparent always-on-top overlay that draws move arrows over the
user-selected chessboard region.

Windows-oriented:
- Transparent background (transparentcolor)
- Optional click-through (WS_EX_TRANSPARENT / WS_EX_LAYERED via ctypes)
- Always-on-top
- Minimal redraw (only when recommendation or calibration changes)

Coordinates come from the Phase-1 capture region + Phase-2 orientation.
"""

from __future__ import annotations

import logging
import math
import platform
import tkinter as tk
from dataclasses import dataclass
from typing import List, Optional, Tuple

from config import CONFIG

logger = logging.getLogger("chess_coach.overlay")

def windows_dpi_scale() -> float:
    """
    Ratio of physical pixels to Tk logical pixels on Windows.
    MSS uses physical coordinates; Tk geometry often uses logical (DPI-aware) units.
    Returns 1.0 on non-Windows or on failure.
    """
    if platform.system() != "Windows":
        return 1.0
    try:
        import ctypes
        user32 = ctypes.windll.user32
        try:
            # Prefer per-monitor awareness if already set by the process
            dpi = user32.GetDpiForSystem()
            return float(dpi) / 96.0
        except Exception:
            dc = user32.GetDC(0)
            # LOGPIXELSX = 88
            dpi = ctypes.windll.gdi32.GetDeviceCaps(dc, 88)
            user32.ReleaseDC(0, dc)
            return float(dpi) / 96.0 if dpi else 1.0
    except Exception:
        return 1.0




@dataclass
class OverlayStyle:
    best_color: str = "#00FF88"
    alt_color: str = "#44AAFF"
    highlight_outline: str = "#00FF88"
    arrow_width: int = 5
    arrow_head: Tuple[int, int, int] = (18, 22, 8)
    label_font: Tuple[str, int, str] = ("Segoe UI", 12, "bold")
    show_label: bool = True
    show_square_outline: bool = True


class TransparentOverlay:
    def __init__(self, style: Optional[OverlayStyle] = None):
        self.style = style or OverlayStyle()
        self.root: Optional[tk.Toplevel] = None
        self.canvas: Optional[tk.Canvas] = None
        self.region: Optional[Tuple[int, int, int, int]] = None  # left, top, w, h (Tk/logical)
        self.region_physical: Optional[Tuple[int, int, int, int]] = None  # MSS/physical
        self.orientation: str = "white_bottom"  # or black_bottom
        self.visible: bool = False
        self.always_on_top: bool = CONFIG.ui.overlay_always_on_top
        self.click_through: bool = True
        self.opacity: float = CONFIG.ui.overlay_opacity

        self._arrows: List[dict] = []
        self._generation: int = 0  # stale-guard
        self._parent = None

    # ------------------------------------------------------------------ window lifecycle
    def create(self, parent: Optional[tk.Misc] = None) -> None:
        if self.root is not None:
            return
        self._parent = parent
        self.root = tk.Toplevel(parent) if parent else tk.Toplevel()
        self.root.withdraw()
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", self.always_on_top)
        self.root.configure(bg="black")
        try:
            # Pure transparent background on Windows
            self.root.attributes("-transparentcolor", "black")
        except tk.TclError:
            try:
                self.root.attributes("-alpha", self.opacity)
            except tk.TclError:
                pass
        self.canvas = tk.Canvas(
            self.root, bg="black", highlightthickness=0, bd=0
        )
        self.canvas.pack(fill=tk.BOTH, expand=True)
        self.root.bind("<Escape>", lambda e: self.hide())
        logger.info("Overlay window created")

    def destroy(self) -> None:
        self.hide()
        if self.root is not None:
            try:
                self.root.destroy()
            except Exception:
                pass
            self.root = None
            self.canvas = None
        self._arrows.clear()
        logger.info("Overlay destroyed")

    # ------------------------------------------------------------------ region / orientation
    def set_region(self, left: int, top: int, width: int, height: int) -> None:
        """
        Region is expected in **physical screen pixels** (MSS capture coordinates).
        On Windows with DPI scaling, Tk windows use logical pixels – we convert.
        """
        scale = windows_dpi_scale()
        # Store physical region for documentation; geometry uses logical for Tk
        self.region_physical = (int(left), int(top), int(width), int(height))
        if scale and abs(scale - 1.0) > 0.01:
            l = int(round(left / scale))
            t = int(round(top / scale))
            w = max(1, int(round(width / scale)))
            h = max(1, int(round(height / scale)))
        else:
            l, t, w, h = int(left), int(top), int(width), int(height)
        self.region = (l, t, w, h)
        if self.root is None:
            self.create(self._parent)
        assert self.root is not None
        self.root.geometry(f"{w}x{h}+{l}+{t}")
        if self.canvas:
            self.canvas.config(width=w, height=h)
        if self.visible:
            self.redraw()

    def set_orientation(self, orientation: str) -> None:
        if orientation not in ("white_bottom", "black_bottom"):
            return
        self.orientation = orientation
        if self.visible:
            self.redraw()

    def sync_from_capture(self, capturer) -> None:
        """Pull region from ScreenCapture if available."""
        region = capturer.get_region() if capturer else None
        if region:
            self.set_region(*region)

    # ------------------------------------------------------------------ arrows
    def clear(self, bump_generation: bool = True) -> None:
        self._arrows.clear()
        if bump_generation:
            self._generation += 1
        if self.canvas:
            self.canvas.delete("all")

    def add_arrow(
        self,
        from_sq: int,
        to_sq: int,
        color: Optional[str] = None,
        width: Optional[int] = None,
        label: str = "",
        is_best: bool = True,
    ) -> None:
        """from_sq / to_sq are 0–63 (a1=0 … h8=63)."""
        self._arrows.append({
            "from": int(from_sq),
            "to": int(to_sq),
            "color": color or (self.style.best_color if is_best else self.style.alt_color),
            "width": width or self.style.arrow_width,
            "label": label,
            "is_best": is_best,
        })

    def set_best_move(
        self,
        from_sq: int,
        to_sq: int,
        label: str = "",
        generation: Optional[int] = None,
    ) -> None:
        """Replace arrows with a single best-move arrow (default UX)."""
        if generation is not None and generation != self._generation:
            return  # stale
        self._arrows.clear()
        self.add_arrow(from_sq, to_sq, label=label, is_best=True)
        if self.visible:
            self.redraw()

    def set_candidate(
        self,
        from_sq: int,
        to_sq: int,
        label: str = "",
        generation: Optional[int] = None,
    ) -> None:
        if generation is not None and generation != self._generation:
            return
        self._arrows.clear()
        self.add_arrow(from_sq, to_sq, label=label, is_best=True)
        if self.visible:
            self.redraw()

    def bump_generation(self) -> int:
        self._generation += 1
        return self._generation

    @property
    def generation(self) -> int:
        return self._generation

    # ------------------------------------------------------------------ coordinate math
    def _sq_center(self, sq: int) -> Tuple[float, float]:
        if not self.region:
            return 0.0, 0.0
        _, _, w, h = self.region
        file = sq % 8
        rank = sq // 8
        if self.orientation == "white_bottom":
            # a1 bottom-left
            cx = (file + 0.5) * (w / 8.0)
            cy = (7 - rank + 0.5) * (h / 8.0)
        else:
            # board flipped: a1 top-right
            cx = (7 - file + 0.5) * (w / 8.0)
            cy = (rank + 0.5) * (h / 8.0)
        return cx, cy

    def _sq_rect(self, sq: int) -> Tuple[float, float, float, float]:
        if not self.region:
            return 0, 0, 0, 0
        _, _, w, h = self.region
        file = sq % 8
        rank = sq // 8
        sw, sh = w / 8.0, h / 8.0
        if self.orientation == "white_bottom":
            x1 = file * sw
            y1 = (7 - rank) * sh
        else:
            x1 = (7 - file) * sw
            y1 = rank * sh
        return x1, y1, x1 + sw, y1 + sh

    # ------------------------------------------------------------------ drawing
    def redraw(self) -> None:
        if not self.canvas or not self.region:
            return
        self.canvas.delete("all")
        for arr in self._arrows:
            x1, y1 = self._sq_center(arr["from"])
            x2, y2 = self._sq_center(arr["to"])
            if self.style.show_square_outline:
                self._highlight_square(arr["from"], arr["color"])
                self._highlight_square(arr["to"], arr["color"])
            self._draw_arrow(x1, y1, x2, y2, arr["color"], arr["width"])
            if self.style.show_label and arr.get("label"):
                mx, my = (x1 + x2) / 2.0, (y1 + y2) / 2.0
                # Offset label slightly perpendicular to the arrow
                self.canvas.create_text(
                    mx,
                    my - 14,
                    text=arr["label"],
                    fill="white",
                    font=self.style.label_font,
                )

    def _highlight_square(self, sq: int, color: str) -> None:
        x1, y1, x2, y2 = self._sq_rect(sq)
        pad = 2
        self.canvas.create_rectangle(
            x1 + pad, y1 + pad, x2 - pad, y2 - pad,
            outline=color, width=3,
        )

    def _draw_arrow(self, x1, y1, x2, y2, color, width) -> None:
        # Shorten slightly so the head sits inside the target square
        dx, dy = x2 - x1, y2 - y1
        length = math.hypot(dx, dy) or 1.0
        shorten = min(12.0, length * 0.12)
        ux, uy = dx / length, dy / length
        sx, sy = x1 + ux * 8, y1 + uy * 8
        ex, ey = x2 - ux * shorten, y2 - uy * shorten
        self.canvas.create_line(
            sx, sy, ex, ey,
            fill=color,
            width=width,
            arrow=tk.LAST,
            arrowshape=self.style.arrow_head,
            capstyle=tk.ROUND,
            joinstyle=tk.ROUND,
        )

    # ------------------------------------------------------------------ visibility / flags
    def show(self) -> None:
        if self.root is None:
            self.create(self._parent)
        if self.region is None:
            logger.warning("Overlay show requested but region is not set")
            return
        self.redraw()
        assert self.root is not None
        left, top, w, h = self.region
        self.root.geometry(f"{w}x{h}+{left}+{top}")
        self.root.deiconify()
        self.root.lift()
        self.visible = True
        if self.click_through:
            self._apply_click_through(True)
        logger.info("Overlay shown at %s", self.region)

    def hide(self) -> None:
        if self.root:
            self.root.withdraw()
        self.visible = False

    def toggle(self) -> None:
        if self.visible:
            self.hide()
        else:
            self.show()

    def set_always_on_top(self, enabled: bool) -> None:
        self.always_on_top = enabled
        if self.root:
            try:
                self.root.attributes("-topmost", enabled)
            except tk.TclError:
                pass

    def set_opacity(self, opacity: float) -> None:
        self.opacity = max(0.2, min(1.0, opacity))
        if self.root:
            try:
                # When using transparentcolor, alpha is less relevant
                self.root.attributes("-alpha", self.opacity)
            except tk.TclError:
                pass

    def set_click_through(self, enabled: bool) -> None:
        self.click_through = enabled
        self._apply_click_through(enabled)

    def _apply_click_through(self, enabled: bool) -> None:
        """Windows click-through via extended window styles."""
        if self.root is None or platform.system() != "Windows":
            return
        try:
            import ctypes
            from ctypes import wintypes

            user32 = ctypes.windll.user32
            hwnd = int(self.root.winfo_id())
            # Tk may return a child handle; walk to top-level owner
            GA_ROOT = 2
            try:
                root_hwnd = user32.GetAncestor(hwnd, GA_ROOT)
                if root_hwnd:
                    hwnd = int(root_hwnd)
            except Exception:
                pass
            GWL_EXSTYLE = -20
            WS_EX_LAYERED = 0x80000
            WS_EX_TRANSPARENT = 0x20
            style = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
            if enabled:
                style |= WS_EX_LAYERED | WS_EX_TRANSPARENT
            else:
                style &= ~WS_EX_TRANSPARENT
            user32.SetWindowLongW(hwnd, GWL_EXSTYLE, style)
        except Exception as e:
            logger.debug("Click-through not applied: %s", e)
