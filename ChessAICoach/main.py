#!/usr/bin/env python3
"""
Chess AI Coach – Lightweight Windows Chess Teaching Assistant
Entry point.
"""

from __future__ import annotations

import sys
from pathlib import Path

# Ensure project root is on sys.path
ROOT = Path(__file__).parent.resolve()
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ui.main_window import main

if __name__ == "__main__":
    main()
