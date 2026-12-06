"""
Local learning progress – JSON file, no account.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, Any
from config import ROOT_DIR

PROGRESS_FILE = ROOT_DIR / "learning_progress.json"


class LearningProgress:
    def __init__(self, path: Path = PROGRESS_FILE):
        self.path = path
        self.data: Dict[str, Any] = {
            "level": "BEGINNER",
            "lessons_completed": [],
            "practice_correct": 0,
            "practice_total": 0,
            "moves_explained": 0,
        }
        self.load()

    def load(self) -> None:
        if self.path.exists():
            try:
                self.data.update(json.loads(self.path.read_text(encoding="utf-8")))
            except Exception:
                pass

    def save(self) -> None:
        try:
            self.path.write_text(json.dumps(self.data, indent=2), encoding="utf-8")
        except Exception:
            pass

    def complete_lesson(self, lesson_id: str) -> None:
        if lesson_id not in self.data["lessons_completed"]:
            self.data["lessons_completed"].append(lesson_id)
            self.save()

    def record_practice(self, correct: bool) -> None:
        self.data["practice_total"] += 1
        if correct:
            self.data["practice_correct"] += 1
        self.save()

    def record_explanation(self) -> None:
        self.data["moves_explained"] += 1
        self.save()

    def set_level(self, level: str) -> None:
        if level in ("BEGINNER", "INTERMEDIATE", "ADVANCED"):
            self.data["level"] = level
            self.save()

    def reset(self) -> None:
        self.data = {
            "level": "BEGINNER",
            "lessons_completed": [],
            "practice_correct": 0,
            "practice_total": 0,
            "moves_explained": 0,
        }
        self.save()

    def summary(self) -> str:
        d = self.data
        acc = 0
        if d["practice_total"]:
            acc = int(100 * d["practice_correct"] / d["practice_total"])
        return (
            f"Level: {d['level']} | Lessons: {len(d['lessons_completed'])} | "
            f"Practice accuracy: {acc}% ({d['practice_correct']}/{d['practice_total']}) | "
            f"Moves explained: {d['moves_explained']}"
        )
