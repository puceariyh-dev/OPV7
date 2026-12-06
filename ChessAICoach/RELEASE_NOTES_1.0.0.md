# ChessAICoach v1.0.0 — Release notes & stabilization

## Stabilization fixes (pre-Windows-report hardening)

These address common Windows failure modes. **They are not a substitute for on-device verification.**

### 1. Overlay DPI misalignment
- **Root cause:** MSS captures *physical* pixels; Tk window geometry on scaled displays often uses *logical* pixels. Placing the overlay at raw MSS coordinates shifts arrows under 125%/150% DPI.
- **Files:** `overlay/transparent_overlay.py`
- **Change:** `windows_dpi_scale()`; `set_region()` converts physical → logical for Tk geometry; stores both `region_physical` and `region`.
- **Reproduce:** Windows display scale ≠ 100%, select board, show overlay, compare arrow to squares.
- **Test:** Automated coordinate unit tests unchanged. **Windows visual test still required.**

### 2. Click-through HWND
- **Root cause:** `winfo_id()` can be a child HWND; extended styles must be applied on the top-level window.
- **Files:** `overlay/transparent_overlay.py`
- **Change:** `GetAncestor(..., GA_ROOT)` before `SetWindowLongW`.
- **Reproduce:** Show overlay, try clicking through to the chess app.
- **Test:** Windows only.

### 3. Stockfish path / shutdown
- **Root cause:** Path probing could fail on odd filesystem errors; `quit()` alone may leave processes on crash paths.
- **Files:** `engine/stockfish_manager.py`
- **Change:** Safer `is_file` handling; defensive transport close after failed quit; clear version on stop.
- **Defaults preserved:** Threads=1, Hash=32 MB.

### 4. Frozen / portable paths
- **Root cause:** Config next to `.py` breaks under PyInstaller.
- **Files:** `config.py`
- **Change:** `ROOT_DIR` uses `sys.executable` parent when `sys.frozen`.

## What still needs real Windows verification
- Region selector on multi-monitor setups  
- Overlay alignment at 100% / 125% / 150% DPI  
- Click-through with different GPU drivers  
- Stockfish start from `stockfish.exe` beside the app  
- Full session: capture → recognize → sync → move → analyze → overlay → exit cleanup  

## How to report issues
Include: Windows version, display scale %, single/multi monitor, chess app name, steps, log excerpt from `logs/`, screenshot if overlay-related.
