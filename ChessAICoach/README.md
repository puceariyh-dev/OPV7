# Chess AI Coach v1.0.0

**Offline beginner chess teacher for Windows**

Capture a chessboard from the screen → recognize pieces → detect moves → analyze with Stockfish → show arrows → explain every recommendation in plain language.

Designed for **4 GB RAM / dual-core** PCs. No cloud AI, no GPU required.

---

## Features (Phases 1–7)

- Screen region capture with change detection  
- Hybrid piece recognition + confidence + manual correction  
- Legal move detection (captures, castling, en passant, promotion)  
- Game history, FEN/PGN, undo/reset  
- Stockfish analysis (Beginner / Normal / Advanced)  
- Transparent overlay arrows (F8)  
- Step-by-step beginner coaching  
- Piece lessons, opening tips, practice exercises  
- Local learning progress  

---

## Requirements

- Windows 10 or 11  
- Python 3.11+  
- Stockfish Windows binary (separate download)

```text
python -m pip install -r requirements.txt
```

### Stockfish

1. https://stockfishchess.org/download/  
2. Place `stockfish.exe` in this folder (or set `engine.path` in `user_config.json`)

---

## Run

```text
python main.py
```

See **QUICKSTART.md** for a 5-minute first session.

Optional packaging: **build_windows.md**

---

## Workflow

1. Select Board Region  
2. Recognize Now → correct low-confidence squares  
3. Sync Position from Board  
4. Analyze Now → read COACH steps  
5. F8 overlay on the real board  
6. Play → Confirm moves → repeat  

---

## Default low-resource settings

| Setting | Value |
|---------|--------|
| Capture interval | 400 ms |
| Recognition | on change only |
| Stockfish threads | 1 |
| Hash | 32 MB |
| Beginner depth | ~8 |

---

## Automated test report (dev environment)

| Suite | Result |
|-------|--------|
| Phase 2 recognition pipeline | Passed |
| Phase 3 move detection / history | Passed |
| Phase 4 Stockfish (real binary) | Passed |
| Phase 6 teaching / progress | Passed |
| Integration (move→analyze→teach) | Passed |

**Not executable in this Linux CI environment (require Windows GUI):**

- Fullscreen region selector visual UX  
- Transparent overlay on a real chess window  
- Click-through / multi-monitor overlay  
- Packaged `.exe` smoke test  

Those must be verified on a Windows machine before production use.

---

## Performance (dev, Stockfish 17, 1 thread, 32 MB)

| Metric | Measured |
|--------|----------|
| Engine start | ~0.22 s |
| Beginner analysis (start pos) | ~0.03–0.25 s |
| RSS after engine load | ~24 MB (process slice; full app higher with UI) |

Idle capture uses change detection; analysis is single-task and cancellable.

---

## Project structure

```
ChessAICoach/
  main.py
  config.py
  capture/ vision/ chesslib/ engine/ overlay/ coach/ ui/
  tests/
  assets/piece_templates/
  logs/
  QUICKSTART.md  README.md  INSTALL.txt  build_windows.md
```

---

## Troubleshooting

| Problem | What to try |
|---------|-------------|
| No Stockfish | Put `stockfish.exe` in the app folder |
| Wrong pieces | Correct squares; add theme templates under `assets/piece_templates/` |
| Overlay misaligned | Recalibrate region; Flip Orientation |
| High CPU | Use BEGINNER mode; Pause monitoring when idle |
| Bad move detected | Reject pending move; Sync Position again |

---

## Known limitations

- Recognition accuracy depends on board theme; synthetic templates are approximate – real PNG templates help.  
- Overlay follows the calibrated rectangle only (recalibrate if the window moves).  
- Teaching text is rule-based (not an LLM).  
- Windows overlay click-through varies by system.  
- PyInstaller build must be produced and tested on Windows (not done in this environment).  

---

## License notes

Stockfish is GPL software – comply with its license when distributing binaries.  
Application code structure is provided as-is for personal offline training use.
