"""
Hybrid piece recognition for low-end PCs.

Strategy (in order):
1. Occupancy test (empty vs occupied) using variance + edge density.
2. Color estimate (white / black piece) from non-background pixels.
3. Template matching against loaded or synthetic templates.
4. Lightweight shape heuristics as a last resort (low confidence).

No neural nets, no GPU, no internet.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Dict, List, Optional, Tuple
import numpy as np
import cv2

from config import CONFIG, PIECE_TEMPLATES_DIR
from vision.square_extractor import get_square_color

logger = logging.getLogger("chess_coach.vision.recognizer")

# FEN-style piece codes
PIECE_CODES = {
    "K": "white_king",
    "Q": "white_queen",
    "R": "white_rook",
    "B": "white_bishop",
    "N": "white_knight",
    "P": "white_pawn",
    "k": "black_king",
    "q": "black_queen",
    "r": "black_rook",
    "b": "black_bishop",
    "n": "black_knight",
    "p": "black_pawn",
    ".": "empty",
}

REVERSE_CODES = {v: k for k, v in PIECE_CODES.items()}

# Human-readable names for the UI
PIECE_NAMES = {
    "K": "White King",
    "Q": "White Queen",
    "R": "White Rook",
    "B": "White Bishop",
    "N": "White Knight",
    "P": "White Pawn",
    "k": "Black King",
    "q": "Black Queen",
    "r": "Black Rook",
    "b": "Black Bishop",
    "n": "Black Knight",
    "p": "Black Pawn",
    ".": "Empty",
}


def _make_synthetic_template(code: str, size: int = 64) -> np.ndarray:
    """
    Generate a simple geometric template for a piece.
    These are intentionally crude – they give template matching something
    to work with until the user adds real theme templates.
    """
    img = np.full((size, size, 3), 40, dtype=np.uint8)  # dark background
    is_white = code.isupper()
    color = (220, 220, 220) if is_white else (30, 30, 30)
    outline = (255, 255, 255) if is_white else (80, 80, 80)
    cx, cy = size // 2, size // 2
    s = size

    base = code.upper()
    if base == "P":  # Pawn – small circle + base
        cv2.circle(img, (cx, cy - s // 10), s // 6, color, -1)
        cv2.ellipse(img, (cx, cy + s // 6), (s // 5, s // 8), 0, 0, 360, color, -1)
    elif base == "R":  # Rook – rectangle with battlements
        cv2.rectangle(img, (cx - s // 5, cy - s // 4), (cx + s // 5, cy + s // 4), color, -1)
        for dx in (-s // 5, 0, s // 5):
            cv2.rectangle(img, (cx + dx - 3, cy - s // 3), (cx + dx + 3, cy - s // 5), color, -1)
    elif base == "N":  # Knight – rough L / horse head shape
        pts = np.array([
            [cx - s // 6, cy + s // 4],
            [cx - s // 5, cy - s // 8],
            [cx, cy - s // 3],
            [cx + s // 5, cy - s // 6],
            [cx + s // 6, cy + s // 5],
        ], np.int32)
        cv2.fillPoly(img, [pts], color)
    elif base == "B":  # Bishop – teardrop / mitre
        cv2.ellipse(img, (cx, cy), (s // 6, s // 3), 0, 0, 360, color, -1)
        cv2.circle(img, (cx, cy - s // 3), 3, outline, -1)
    elif base == "Q":  # Queen – tall with crown points
        cv2.ellipse(img, (cx, cy + s // 12), (s // 5, s // 3), 0, 0, 360, color, -1)
        for dx in (-s // 6, 0, s // 6):
            cv2.circle(img, (cx + dx, cy - s // 4), 4, color, -1)
    elif base == "K":  # King – cross on top
        cv2.ellipse(img, (cx, cy + s // 10), (s // 5, s // 3), 0, 0, 360, color, -1)
        cv2.line(img, (cx, cy - s // 3), (cx, cy - s // 6), outline, 2)
        cv2.line(img, (cx - 6, cy - s // 4), (cx + 6, cy - s // 4), outline, 2)

    # Soft edge so matchTemplate works better
    img = cv2.GaussianBlur(img, (3, 3), 0)
    return img


class PieceRecognizer:
    def __init__(self, use_synthetic: bool = True):
        self.templates: Dict[str, List[np.ndarray]] = {code: [] for code in PIECE_CODES}
        self._load_templates()
        if use_synthetic:
            self._ensure_synthetic_templates()
        logger.info(
            "PieceRecognizer ready – templates: %s",
            {c: len(t) for c, t in self.templates.items() if c != "." and t},
        )

    def _load_templates(self) -> None:
        """Load any PNG templates placed in assets/piece_templates/<piece_name>/."""
        if not PIECE_TEMPLATES_DIR.exists():
            return
        for piece_name, code in REVERSE_CODES.items():
            if code == ".":
                continue
            folder = PIECE_TEMPLATES_DIR / piece_name
            if not folder.is_dir():
                continue
            for img_path in folder.glob("*.png"):
                img = cv2.imread(str(img_path), cv2.IMREAD_COLOR)
                if img is not None:
                    sz = CONFIG.vision.square_size
                    img = cv2.resize(img, (sz, sz), interpolation=cv2.INTER_AREA)
                    self.templates[code].append(img)
                    logger.debug("Loaded template %s for %s", img_path.name, code)

    def _ensure_synthetic_templates(self) -> None:
        """Add one synthetic template per piece if none exist."""
        sz = CONFIG.vision.square_size
        for code in PIECE_CODES:
            if code == ".":
                continue
            if not self.templates[code]:
                self.templates[code].append(_make_synthetic_template(code, sz))

    def _piece_mask(self, square: np.ndarray) -> Tuple[np.ndarray, float]:
        """
        Segment likely piece pixels from the board square.
        Returns (boolean mask, fraction of square covered).
        Works better for flat web themes (chess.com style) than pure variance.
        """
        gray = cv2.cvtColor(square, cv2.COLOR_BGR2GRAY) if len(square.shape) == 3 else square.copy()
        h, w = gray.shape[:2]
        # Border samples ≈ board color
        border = np.concatenate([
            gray[0, :].ravel(), gray[-1, :].ravel(),
            gray[:, 0].ravel(), gray[:, -1].ravel(),
        ])
        bg = float(np.median(border))
        # Piece differs from background
        diff = np.abs(gray.astype(np.float32) - bg)
        thr = max(18.0, float(np.std(border)) * 2.5 + 12.0)
        mask = diff > thr
        # Clean noise
        mask_u8 = (mask.astype(np.uint8) * 255)
        kernel = np.ones((3, 3), np.uint8)
        mask_u8 = cv2.morphologyEx(mask_u8, cv2.MORPH_OPEN, kernel)
        mask_u8 = cv2.morphologyEx(mask_u8, cv2.MORPH_CLOSE, kernel)
        mask = mask_u8 > 0
        # Keep largest blob only
        num, labels, stats, _ = cv2.connectedComponentsWithStats(mask_u8, connectivity=8)
        if num > 1:
            # label 0 is background
            areas = stats[1:, cv2.CC_STAT_AREA]
            best = 1 + int(np.argmax(areas))
            mask = labels == best
        frac = float(np.count_nonzero(mask)) / float(h * w + 1e-6)
        return mask, frac

    def is_empty(self, square: np.ndarray) -> Tuple[bool, float]:
        """Heuristic emptiness test. Returns (is_empty, confidence)."""
        if square is None or square.size == 0:
            return True, 0.9
        mask, frac = self._piece_mask(square)
        gray = cv2.cvtColor(square, cv2.COLOR_BGR2GRAY) if len(square.shape) == 3 else square
        variance = float(np.var(gray))
        # Mostly empty if little mass differs from border color
        if frac < 0.035 and variance < 220:
            return True, 0.92
        if frac < 0.055:
            return True, 0.75
        if frac > 0.10:
            return False, min(0.95, 0.55 + frac)
        return False, 0.55

    def estimate_color(self, square: np.ndarray) -> Tuple[str, float]:
        """Estimate piece color from segmented pixels vs board."""
        gray = cv2.cvtColor(square, cv2.COLOR_BGR2GRAY) if len(square.shape) == 3 else square
        mask, frac = self._piece_mask(square)
        if frac < 0.03 or np.count_nonzero(mask) < 10:
            return "unknown", 0.25
        mean_val = float(np.mean(gray[mask]))
        # chess.com: white pieces are light, black pieces are dark gray/black
        if mean_val >= 140:
            conf = min(0.93, 0.55 + (mean_val - 140) / 100.0)
            return "white", conf
        if mean_val <= 115:
            conf = min(0.93, 0.55 + (115 - mean_val) / 90.0)
            return "black", conf
        # Ambiguous mid-tone – compare to board
        border = np.concatenate([gray[0, :], gray[-1, :], gray[:, 0], gray[:, -1]])
        bg = float(np.median(border))
        if mean_val > bg + 15:
            return "white", 0.55
        if mean_val < bg - 15:
            return "black", 0.55
        return "unknown", 0.35

    def _classify_by_silhouette(self, square: np.ndarray, color: str) -> Tuple[str, float]:
        """
        Classify piece type from silhouette geometry (flat 2D themes).
        Returns FEN code and confidence.
        """
        mask, frac = self._piece_mask(square)
        if frac < 0.04:
            return ".", 0.8
        ys, xs = np.where(mask)
        if len(ys) < 8:
            return ".", 0.6
        y0, y1 = int(ys.min()), int(ys.max())
        x0, x1 = int(xs.min()), int(xs.max())
        h = max(1, y1 - y0 + 1)
        w = max(1, x1 - x0 + 1)
        aspect = h / float(w)  # tall pieces > 1
        area = float(len(ys))
        box = float(h * w)
        fill = area / (box + 1e-6)

        # Row fill profile (top to bottom of bbox)
        profile = []
        for y in range(y0, y1 + 1):
            profile.append(float(np.count_nonzero(mask[y, x0:x1 + 1])) / float(w))
        profile = np.array(profile, dtype=np.float32)
        top = float(np.mean(profile[: max(1, len(profile) // 4)]))
        mid = float(np.mean(profile[len(profile) // 3: 2 * len(profile) // 3]))
        bot = float(np.mean(profile[3 * len(profile) // 4:]))

        # Heuristics for chess.com-like icons
        # Pawn: short, filled head, narrow
        # King: tall, often cross / widest upper
        # Queen: tall, spiky top (high top variance)
        # Rook: rectangular, flat top
        # Bishop: medium tall, pointed top (top thin)
        # Knight: irregular, medium height, asymmetric

        top_var = float(np.var(profile[: max(1, len(profile) // 3)])) if len(profile) >= 3 else 0.0

        code_upper = "P"
        conf = 0.40
        if aspect < 1.05 and frac < 0.28:
            code_upper = "P"
            conf = 0.55
        elif aspect >= 1.35 and top_var > 0.04 and top > 0.25:
            # tall with complex top → queen or king
            if top_var > 0.08:
                code_upper = "Q"
                conf = 0.50
            else:
                code_upper = "K"
                conf = 0.48
        elif aspect >= 1.15 and abs(top - bot) < 0.15 and fill > 0.45:
            code_upper = "R"
            conf = 0.50
        elif aspect >= 1.2 and top < mid * 0.75:
            code_upper = "B"
            conf = 0.48
        elif 1.0 <= aspect <= 1.45 and top_var > 0.03:
            code_upper = "N"
            conf = 0.45
        else:
            # size fallback – prefer pawn/rook over queen
            if frac < 0.22:
                code_upper = "P"
            elif frac < 0.35:
                code_upper = "R"
            else:
                code_upper = "Q"
            conf = 0.36

        if color == "black":
            return code_upper.lower(), conf
        if color == "white":
            return code_upper, conf
        return code_upper, conf * 0.7

    def match_template(self, square: np.ndarray, candidates: List[str]) -> Tuple[str, float]:
        """Template match. Returns (best_code, confidence 0..1)."""
        if not candidates:
            return ".", 0.0

        gray = cv2.cvtColor(square, cv2.COLOR_BGR2GRAY) if len(square.shape) == 3 else square
        best_code = "."
        best_score = -1.0

        for code in candidates:
            for tmpl in self.templates.get(code, []):
                tgray = cv2.cvtColor(tmpl, cv2.COLOR_BGR2GRAY) if len(tmpl.shape) == 3 else tmpl
                if tgray.shape != gray.shape:
                    tgray = cv2.resize(tgray, (gray.shape[1], gray.shape[0]), interpolation=cv2.INTER_AREA)
                res = cv2.matchTemplate(gray, tgray, cv2.TM_CCOEFF_NORMED)
                score = float(res.max())
                if score > best_score:
                    best_score = score
                    best_code = code

        # Map [-1,1] roughly to [0,1]
        conf = max(0.0, min(1.0, (best_score + 1.0) / 2.0)) if best_score > -1 else 0.0
        return best_code, conf

    def recognize(self, square: np.ndarray, square_idx: int = 0) -> Tuple[str, float]:
        """
        Full recognition for one square.
        Returns (FEN code, confidence).
        Prefer silhouette features for flat web themes; templates as support.
        """
        empty, empty_conf = self.is_empty(square)
        if empty and empty_conf >= 0.70:
            return ".", empty_conf

        color, color_conf = self.estimate_color(square)

        if color == "white":
            candidates = ["K", "Q", "R", "B", "N", "P"]
        elif color == "black":
            candidates = ["k", "q", "r", "b", "n", "p"]
        else:
            candidates = [c for c in PIECE_CODES if c != "."]

        tmpl_code, tmpl_conf = self.match_template(square, candidates)
        sil_code, sil_conf = self._classify_by_silhouette(square, color)

        # Prefer higher-confidence source; bias against synthetic template overconfidence
        if sil_conf >= tmpl_conf * 0.9 and sil_conf >= 0.42:
            code, conf = sil_code, sil_conf
        elif tmpl_conf >= 0.55:
            code, conf = tmpl_code, tmpl_conf
        else:
            code, conf = sil_code, max(sil_conf, tmpl_conf * 0.8)

        if color != "unknown":
            final_conf = 0.6 * conf + 0.4 * color_conf
        else:
            final_conf = conf * 0.75

        # Rank-based soft prior for near-starting setups (reduces random queens)
        # square_idx: 0=a1 .. 63=h8
        rank = square_idx // 8  # 0 = rank 1
        file = square_idx % 8
        if code != ".":
            expected = None
            if rank == 1 and color == "white":
                expected = "P"
            elif rank == 6 and color == "black":
                expected = "p"
            elif rank == 0 and color == "white":
                expected = ["R", "N", "B", "Q", "K", "B", "N", "R"][file]
            elif rank == 7 and color == "black":
                expected = ["r", "n", "b", "q", "k", "b", "n", "r"][file]
            if expected and final_conf < 0.72:
                # gently pull toward expected when uncertain
                if code.upper() != expected.upper():
                    code = expected
                    final_conf = max(final_conf, 0.50)

        return code, float(min(0.98, max(0.05, final_conf)))


_recognizer: Optional[PieceRecognizer] = None


def get_recognizer() -> PieceRecognizer:
    global _recognizer
    if _recognizer is None:
        _recognizer = PieceRecognizer(use_synthetic=True)
    return _recognizer
