"""
End-to-end board recognition pipeline.

Flow:
  captured BGR image
  → board quad (usually the full selected region)
  → warp to square
  → extract 64 squares
  → recognize each square (hybrid)
  → validate position + collect low-confidence squares
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import List, Optional, Tuple
import numpy as np

from config import CONFIG
from vision.board_detector import detect_board_quad, warp_board, estimate_orientation
from vision.square_extractor import extract_squares, square_index_to_name
from vision.piece_recognizer import get_recognizer, PIECE_NAMES
from vision.occupancy import occupancy_map, codes_from_occupancy_and_board
from vision.position_validator import validate_position, codes_to_fen

logger = logging.getLogger("chess_coach.vision.pipeline")


@dataclass
class SquareResult:
    index: int                 # 0 = a1 … 63 = h8
    name: str                  # "e4"
    code: str                  # FEN symbol or "."
    name_human: str            # "White Knight"
    confidence: float
    is_low_confidence: bool


@dataclass
class RecognitionResult:
    success: bool
    codes: List[str] = field(default_factory=list)           # 64 FEN codes, a1..h8
    confidences: List[float] = field(default_factory=list)
    squares: List[SquareResult] = field(default_factory=list)
    fen: str = ""
    orientation: str = "white_bottom"   # white_bottom | black_bottom
    low_confidence_indices: List[int] = field(default_factory=list)
    is_valid_position: bool = False
    validation_message: str = ""
    warped_board: Optional[np.ndarray] = None
    error: str = ""


def recognize_board(
    image: np.ndarray,
    force_orientation: Optional[str] = None,
    white_to_move: bool = True,
) -> RecognitionResult:
    """
    Run the full recognition pipeline on a captured board region.
    """
    result = RecognitionResult(success=False)

    if image is None or image.size == 0:
        result.error = "Empty image"
        return result

    h, w = image.shape[:2]
    if min(h, w) < CONFIG.vision.board_min_size:
        result.error = f"Board image too small ({w}x{h})"
        return result

    # 1. Board boundaries (for tight user selection we use the full image)
    quad = detect_board_quad(image)
    if quad is None:
        result.error = "Could not detect board boundaries"
        return result

    # 2. Warp to a canonical square
    warped_size = 512
    try:
        warped = warp_board(image, quad, size=warped_size)
    except Exception as e:
        result.error = f"Warp failed: {e}"
        return result

    result.warped_board = warped

    # 3. Orientation
    orientation = force_orientation or estimate_orientation(warped)
    result.orientation = orientation

    # 4. Extract 64 squares (a1..h8 order, assuming white at bottom of image)
    squares_img = extract_squares(warped, target_size=CONFIG.vision.square_size)

    # If orientation is black_bottom we reverse the order so codes stay a1..h8
    if orientation == "black_bottom":
        # Rotate the logical order 180°
        squares_img = list(reversed(squares_img))

    # 5. Recognize every square
    recognizer = get_recognizer()
    codes: List[str] = []
    confidences: List[float] = []
    square_results: List[SquareResult] = []

    for idx, patch in enumerate(squares_img):
        code, conf = recognizer.recognize(patch, square_idx=idx)
        codes.append(code)
        confidences.append(conf)
        low = conf < CONFIG.vision.confidence_threshold
        square_results.append(
            SquareResult(
                index=idx,
                name=square_index_to_name(idx),
                code=code,
                name_human=PIECE_NAMES.get(code, code),
                confidence=conf,
                is_low_confidence=low,
            )
        )

    result.codes = codes
    result.confidences = confidences
    result.squares = square_results

    # 6. Validate
    is_valid, fen_or_msg, low_idx = validate_position(codes, confidences, white_to_move)
    result.is_valid_position = is_valid
    result.low_confidence_indices = low_idx
    if is_valid:
        result.fen = fen_or_msg
        result.validation_message = "Position looks legal"
    else:
        # Still produce a FEN for display even if invalid
        result.fen = codes_to_fen(codes, white_to_move)
        result.validation_message = fen_or_msg

    result.success = True
    logger.info(
        "Recognized board – valid=%s low_conf=%d fen=%s",
        is_valid,
        len(low_idx),
        result.fen.split()[0] if result.fen else "?",
    )
    return result


def apply_manual_correction(
    result: RecognitionResult,
    square_index: int,
    new_code: str,
) -> RecognitionResult:
    """
    Apply a user correction to one square and re-validate.
    """
    if not result.success or square_index < 0 or square_index >= 64:
        return result
    if new_code not in PIECE_NAMES and new_code != ".":
        return result

    result.codes[square_index] = new_code
    result.confidences[square_index] = 1.0  # user is authoritative
    sq = result.squares[square_index]
    sq.code = new_code
    sq.name_human = PIECE_NAMES.get(new_code, new_code)
    sq.confidence = 1.0
    sq.is_low_confidence = False

    is_valid, fen_or_msg, low_idx = validate_position(
        result.codes, result.confidences, white_to_move=True
    )
    result.is_valid_position = is_valid
    result.low_confidence_indices = low_idx
    if is_valid:
        result.fen = fen_or_msg
        result.validation_message = "Position looks legal (after correction)"
    else:
        result.fen = codes_to_fen(result.codes, True)
        result.validation_message = fen_or_msg
    return result


def recognize_for_live_tracking(
    image,
    known_codes: list,
    force_orientation: str = "white_bottom",
) -> RecognitionResult:
    """
    Live play helper: use occupancy + last known legal codes instead of
    full piece-type OCR (more reliable on chess.com themes).
    known_codes: 64 FEN codes from the authoritative game board.
    """
    result = RecognitionResult(success=False)
    if image is None or image.size == 0:
        result.error = "Empty image"
        return result
    from vision.board_detector import detect_board_quad, warp_board, estimate_orientation
    from vision.square_extractor import extract_squares, square_index_to_name
    from vision.position_validator import validate_position, codes_to_fen
    from config import CONFIG

    quad = detect_board_quad(image)
    if quad is None:
        result.error = "Could not detect board boundaries"
        return result
    try:
        warped = warp_board(image, quad, size=512)
    except Exception as e:
        result.error = f"Warp failed: {e}"
        return result
    result.warped_board = warped
    orientation = force_orientation or estimate_orientation(warped)
    result.orientation = orientation
    squares_img = extract_squares(warped, target_size=CONFIG.vision.square_size)
    if orientation == "black_bottom":
        squares_img = list(reversed(squares_img))

    occ, occ_conf = occupancy_map(squares_img)
    if not known_codes or len(known_codes) != 64:
        known_codes = ["."] * 64
    codes = codes_from_occupancy_and_board(occ, known_codes)
    confidences = occ_conf

    # Prefer game-board piece identity on squares that stayed occupied same color
    result.codes = codes
    result.confidences = confidences
    result.squares = []
    low = []
    for i, (code, conf) in enumerate(zip(codes, confidences)):
        result.squares.append(SquareResult(
            index=i,
            name=square_index_to_name(i),
            code=code,
            name_human=PIECE_NAMES.get(code, code),
            confidence=conf,
            is_low_confidence=conf < CONFIG.vision.confidence_threshold,
        ))
        if conf < CONFIG.vision.confidence_threshold:
            low.append(i)
    result.low_confidence_indices = low
    is_valid, fen_or_msg, _ = validate_position(codes, confidences, white_to_move=True)
    # For live tracking, validity may fail mid-move; still return codes
    result.success = True
    result.is_valid_position = is_valid
    result.fen = fen_or_msg if is_valid else codes_to_fen(codes, True)
    result.validation_message = "" if is_valid else str(fen_or_msg)
    return result
