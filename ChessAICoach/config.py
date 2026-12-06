"""
Central configuration for Chess AI Coach.
Optimized for low-end hardware (4GB RAM, dual-core, integrated graphics).
"""

from pathlib import Path

APP_VERSION = "1.0.0"
from dataclasses import dataclass, field
from typing import Tuple, Optional
import json

# Project paths
def _root() -> Path:
    import sys
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent.resolve()
    return Path(__file__).parent.resolve()

ROOT_DIR = _root()
ASSETS_DIR = ROOT_DIR / "assets"
PIECE_TEMPLATES_DIR = ASSETS_DIR / "piece_templates"
LOGS_DIR = ROOT_DIR / "logs"
CONFIG_FILE = ROOT_DIR / "user_config.json"

# Ensure directories exist
LOGS_DIR.mkdir(exist_ok=True)
PIECE_TEMPLATES_DIR.mkdir(parents=True, exist_ok=True)


@dataclass
class CaptureConfig:
    """Screen capture settings."""
    interval_ms: int = 400          # ~2.5 FPS – change detection only
    region: Optional[Tuple[int, int, int, int]] = None  # left, top, width, height
    preview_scale: float = 0.5
    change_threshold: float = 8.0   # mean absolute difference threshold


@dataclass
class VisionConfig:
    """Computer vision / recognition settings."""
    square_size: int = 64           # normalized square size for recognition
    confidence_threshold: float = 0.55
    board_min_size: int = 200       # minimum board side in pixels
    max_board_size: int = 1200
    use_color_fallback: bool = True


@dataclass
class EngineConfig:
    """Stockfish engine settings – low resource defaults."""
    path: str = "stockfish"         # will be resolved at runtime
    threads: int = 1
    hash_mb: int = 32
    depth: int = 10
    movetime_ms: int = 800
    multipv: int = 3                # candidate moves
    skill_level: int = 10           # 0-20, lower = weaker for teaching


@dataclass
class AnalysisMode:
    name: str
    depth: int
    movetime_ms: int
    multipv: int
    skill_level: int


BEGINNER_MODE = AnalysisMode("BEGINNER", depth=8, movetime_ms=400, multipv=1, skill_level=5)
NORMAL_MODE = AnalysisMode("NORMAL", depth=12, movetime_ms=1000, multipv=3, skill_level=12)
ADVANCED_MODE = AnalysisMode("ADVANCED", depth=16, movetime_ms=2000, multipv=5, skill_level=18)


@dataclass
class UIConfig:
    theme: str = "dark"
    overlay_always_on_top: bool = True
    overlay_opacity: float = 0.75
    show_cpu_usage: bool = True
    font_family: str = "Segoe UI"
    font_size: int = 12


@dataclass
class AppConfig:
    capture: CaptureConfig = field(default_factory=CaptureConfig)
    vision: VisionConfig = field(default_factory=VisionConfig)
    engine: EngineConfig = field(default_factory=EngineConfig)
    ui: UIConfig = field(default_factory=UIConfig)
    analysis_mode: str = "BEGINNER"  # BEGINNER | NORMAL | ADVANCED
    auto_analyze: bool = True
    teach_mode: bool = True

    def save(self, path: Path = CONFIG_FILE) -> None:
        data = {
            "capture": {
                "interval_ms": self.capture.interval_ms,
                "region": list(self.capture.region) if self.capture.region else None,
                "preview_scale": self.capture.preview_scale,
                "change_threshold": self.capture.change_threshold,
            },
            "vision": {
                "square_size": self.vision.square_size,
                "confidence_threshold": self.vision.confidence_threshold,
            },
            "engine": {
                "path": self.engine.path,
                "threads": self.engine.threads,
                "hash_mb": self.engine.hash_mb,
                "depth": self.engine.depth,
                "movetime_ms": self.engine.movetime_ms,
                "multipv": self.engine.multipv,
                "skill_level": self.engine.skill_level,
            },
            "ui": {
                "theme": self.ui.theme,
                "overlay_always_on_top": self.ui.overlay_always_on_top,
                "overlay_opacity": self.ui.overlay_opacity,
            },
            "analysis_mode": self.analysis_mode,
            "auto_analyze": self.auto_analyze,
            "teach_mode": self.teach_mode,
        }
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)

    @classmethod
    def load(cls, path: Path = CONFIG_FILE) -> "AppConfig":
        cfg = cls()
        if not path.exists():
            return cfg
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if "capture" in data:
                c = data["capture"]
                cfg.capture.interval_ms = c.get("interval_ms", cfg.capture.interval_ms)
                r = c.get("region")
                cfg.capture.region = tuple(r) if r else None
                cfg.capture.preview_scale = c.get("preview_scale", cfg.capture.preview_scale)
                cfg.capture.change_threshold = c.get("change_threshold", cfg.capture.change_threshold)
            if "vision" in data:
                v = data["vision"]
                cfg.vision.square_size = v.get("square_size", cfg.vision.square_size)
                cfg.vision.confidence_threshold = v.get("confidence_threshold", cfg.vision.confidence_threshold)
            if "engine" in data:
                e = data["engine"]
                cfg.engine.path = e.get("path", cfg.engine.path)
                cfg.engine.threads = e.get("threads", cfg.engine.threads)
                cfg.engine.hash_mb = e.get("hash_mb", cfg.engine.hash_mb)
                cfg.engine.depth = e.get("depth", cfg.engine.depth)
                cfg.engine.movetime_ms = e.get("movetime_ms", cfg.engine.movetime_ms)
                cfg.engine.multipv = e.get("multipv", cfg.engine.multipv)
                cfg.engine.skill_level = e.get("skill_level", cfg.engine.skill_level)
            if "ui" in data:
                u = data["ui"]
                cfg.ui.theme = u.get("theme", cfg.ui.theme)
                cfg.ui.overlay_always_on_top = u.get("overlay_always_on_top", cfg.ui.overlay_always_on_top)
                cfg.ui.overlay_opacity = u.get("overlay_opacity", cfg.ui.overlay_opacity)
            cfg.analysis_mode = data.get("analysis_mode", cfg.analysis_mode)
            cfg.auto_analyze = data.get("auto_analyze", cfg.auto_analyze)
            cfg.teach_mode = data.get("teach_mode", cfg.teach_mode)
        except Exception:
            pass
        return cfg


def get_analysis_mode(name: str) -> AnalysisMode:
    modes = {
        "BEGINNER": BEGINNER_MODE,
        "NORMAL": NORMAL_MODE,
        "ADVANCED": ADVANCED_MODE,
    }
    return modes.get(name.upper(), BEGINNER_MODE)


# Global config instance (loaded once)
CONFIG = AppConfig.load()
