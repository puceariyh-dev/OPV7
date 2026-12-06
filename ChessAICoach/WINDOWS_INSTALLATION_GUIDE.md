# ChessAICoach v1.0.0 — Windows Installation Guide

This guide is for a **Windows 64-bit** PC (including dual-monitor setups).  
You do **not** need to be an experienced Python developer.

**Your hardware is more than enough** (i5-4570, 16 GB RAM, GTX 1050 Ti).  
The app still uses **lightweight defaults**: Stockfish **1 thread**, **32 MB** hash, no cloud AI, no GPU requirement.

---

## Step 1 — Extract the project

1. Download `ChessAICoach_v1.0.0.zip`.
2. Right-click the ZIP → **Extract All…**
3. Choose a simple path, for example:

```text
C:\ChessAICoach
```

Avoid paths with unusual characters if possible.

4. After extraction you should see a folder that contains at least:

```text
ChessAICoach\
  main.py
  config.py
  requirements.txt
  README.md
  QUICKSTART.md
  WINDOWS_INSTALLATION_GUIDE.md
  build_windows.md
  RELEASE_NOTES_1.0.0.md
  capture\
  vision\
  chesslib\
  engine\
  overlay\
  coach\
  ui\
  tests\
  assets\
  logs\
```

---

## Step 2 — Install Python

### Recommended version

- **Python 3.11 or 3.12** (64-bit)  
- Python **3.11+** is required by the project

### Download

1. Open: https://www.python.org/downloads/windows/
2. Download the **Windows installer (64-bit)** for 3.11 or 3.12.

### Install

1. Run the installer.
2. **Important:** enable **“Add python.exe to PATH”** (checkbox at the bottom).
3. Click **Install Now**.
4. When finished, close the installer.

### Verify

1. Press `Win + R`, type `cmd`, press Enter.
2. Run:

```text
python --version
```

You should see something like `Python 3.11.x` or `Python 3.12.x`.

Also try:

```text
py --version
```

If `python` is not found but `py` works, use `py` instead of `python` in the commands below.

---

## Step 3 — Install dependencies (virtual environment)

### Open Command Prompt in the project folder

**Option A**

1. Open File Explorer to `C:\ChessAICoach` (or wherever you extracted).
2. Click the address bar, type `cmd`, press Enter.

**Option B**

```text
cd /d C:\ChessAICoach
```

### Create and activate a virtual environment

```text
python -m venv .venv
.venv\Scripts\activate
```

Your prompt should start with `(.venv)`.

### Install packages

```text
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Wait until it finishes without red error traces.

---

## Step 4 — Install and configure Stockfish

**Stockfish is not included in the ZIP** (separate program, GPL license).

### Download

1. Open: https://stockfishchess.org/download/
2. Under **Windows**, download a modern 64-bit build (AVX2 if your CPU supports it; otherwise the generic modern binary).
3. Extract the downloaded archive.

### Place the executable

Copy the engine file into the ChessAICoach folder and rename it if needed to:

```text
C:\ChessAICoach\stockfish.exe
```

### How detection works

On start/analysis the app looks for:

- `stockfish.exe` next to the project / frozen app  
- `engines\stockfish.exe`  
- PATH / common install locations  
- `engine.path` inside `user_config.json` (created after first run)

### Custom path (if auto-detect fails)

1. Run the app once (it may create `user_config.json`).
2. Edit `user_config.json` and set:

```json
"engine": {
  "path": "C:\\ChessAICoach\\stockfish.exe",
  "threads": 1,
  "hash_mb": 32
}
```

Keep **threads: 1** and **hash_mb: 32** unless you intentionally change them.

### Verify Stockfish

1. Launch the app (Step 5).
2. Click **Analyze Now**.
3. If the engine is found, the status area should show a Stockfish name/version and a best move.
4. If not, the log / engine status will say Stockfish was not found — fix the path and try again.

---

## Step 5 — First launch

With the virtual environment activated and the folder current:

```text
cd /d C:\ChessAICoach
.venv\Scripts\activate
python main.py
```

### Successful launch

You should see a dark desktop window titled **Chess AI Coach v1.0.0** with panels for:

- Board capture / monitoring  
- Board preview  
- Position / game / Stockfish / coach / overlay controls  
- Move history and log at the bottom  

If the window never appears, see Troubleshooting.

---

## Step 6 — Configure the chessboard

Use an **offline game**, **permitted analysis board**, or **training board**.

1. Open your chess board on one of your two monitors.
2. In ChessAICoach click **Select Board Region**.
3. Drag a **tight** rectangle around the 64 squares only (not clocks or side panels).
4. Press **Enter** to confirm (Esc cancels).
5. Click **Recognize Now**.
6. Check the preview labels. Correct mistakes with **Manual Correction** (square like `e4`, piece code `N` / `q` / `.`).
7. If the board looks upside-down, click **Flip Orientation**.
8. Click **Sync Position from Board**.
9. Confirm the **FEN** line looks sensible (starting position begins with `rnbqkbnr/pppppppp/...` if you synced a new game).

**Manual region (optional):** type `Left Top Width Height` in physical pixels and click **Apply Coordinates**.

---

## Step 7 — Configure the overlay

1. After a successful **Analyze Now**, click **Show Overlay (F8)**.
2. A transparent window should sit over the selected region with an arrow.
3. **Hide Overlay** or **Esc** hides it.
4. **F10** cycles alternative engine moves (one arrow at a time).

### Dual monitors

- Select the region on the monitor where the chess board actually is.
- Overlay uses the calibrated rectangle; if you move the chess window, **Recalibrate Region**.

### Display scaling (125% / 150%)

Windows scaling can shift overlays. The app converts physical (screen capture) coordinates to Tk logical pixels. If arrows are still off:

1. Recalibrate tightly.  
2. Try Windows display scale **100%** on that monitor for testing.  
3. Report scale % + screenshot if it remains wrong.

### Click-through

The overlay tries to pass mouse clicks to the chess app underneath (Windows only). If clicks are blocked, hide the overlay (Esc) while you move pieces.

---

## Step 8 — Beginner workflow

1. Open offline / training chess board.  
2. Start ChessAICoach (`python main.py`).  
3. **Select Board Region** → **Recognize Now** → fix low-confidence squares.  
4. **Sync Position from Board**.  
5. **Start** monitoring (optional continuous capture).  
6. **Analyze Now** — read **Best move**, evaluation, and **COACH** steps.  
7. **Show Overlay (F8)** to see the arrow on the board.  
8. Play a move on the board; when detected, **Confirm** if asked (exact matches may auto-apply).  
9. Wait for the new analysis and updated explanation.  

Use only where analysis is allowed.

---

## Keyboard shortcuts

Verified against `ui/main_window.py` and `overlay/transparent_overlay.py`.

| Shortcut | Action | When it works |
|----------|--------|----------------|
| **F8** | Show / hide overlay | Main app window has focus |
| **F9** | Toggle arrow drawing on overlay | Main app window has focus |
| **F10** | Next Stockfish candidate move | Main app window has focus |
| **Esc** | Hide overlay | Main app **or** overlay window has focus |

These are **not** global system hotkeys. Click the ChessAICoach window first.

---

## Troubleshooting

| Problem | What to try |
|---------|-------------|
| `python` is not recognized | Reinstall Python with **Add to PATH**, or use `py` instead of `python`. New Command Prompt after install. |
| Dependency install fails | Ensure `.venv` is active; upgrade pip; retry `pip install -r requirements.txt`. |
| Stockfish not found | Put `stockfish.exe` in `C:\ChessAICoach\`; or set `engine.path` in `user_config.json`. |
| Stockfish fails to start | Use a 64-bit Windows build; Windows may block unsigned files — unblock in file Properties. |
| App does not open | Run from cmd to see errors; confirm `python main.py` inside the project folder with venv active. |
| Board not recognized | Tighter region; better lighting/theme; Flip Orientation; manual square correction. |
| Wrong pieces | Correct squares manually; optionally add PNGs under `assets\piece_templates\<piece_name>\`. |
| Overlay on wrong monitor | Reselect region on the correct monitor. |
| Overlay misaligned | Recalibrate; check display scale; see Step 7. |
| Not click-through | Hide overlay while moving pieces; GPU/driver differences exist. |
| App freezes | Pause monitoring; Stop Analysis; use BEGINNER mode. |
| Unexpected close | Check `logs\coach_YYYYMMDD.log` and send the last error lines. |

### Logs

Folder:

```text
C:\ChessAICoach\logs\
```

Files like `coach_20261207.log`. When reporting a bug, include the last 30–50 lines plus Windows version and display scale %.

---

## Optional — build a Windows executable

See **build_windows.md**. A packaged `.exe` is **not** included in this delivery and has **not** been tested on your PC. Prefer `python main.py` until packaging is verified on Windows.

---

## Still requires verification on your PC

- Overlay alignment on both monitors and at your display scaling  
- Recognition quality on your specific chess theme  
- Click-through with your GPU drivers  
- Full-session stability (long games)  

Automated tests in `tests\` cover chess logic and Stockfish integration on development machines; they do not replace your Windows visual checks.
