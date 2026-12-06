# Building a Windows executable (optional)

On a **Windows** machine with Python installed:

```text
python -m pip install -r requirements.txt pyinstaller
pyinstaller --noconfirm --windowed --name ChessAICoach ^
  --add-data "assets;assets" ^
  main.py
```

Then copy `stockfish.exe` next to `dist/ChessAICoach/ChessAICoach.exe`.

**Notes**
- Do not embed Stockfish inside the EXE; keep it as an external file the user can update.
- `user_config.json`, `logs/`, and `learning_progress.json` are created next to the executable at runtime – ensure the app uses paths relative to the executable when frozen:

```python
# already using Path(__file__).parent in config.ROOT_DIR
# for frozen builds, prefer:
# ROOT_DIR = Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).parent
```

The source layout is portable: copy the whole `ChessAICoach` folder, install requirements, add Stockfish, run `python main.py`.
