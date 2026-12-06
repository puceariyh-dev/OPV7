# Chess AI Coach – Beginner Quick Start

## 1. Install

- Install Python 3.11+ from https://www.python.org/ (tick “Add to PATH”).
- Open a terminal in the `ChessAICoach` folder:

```text
python -m pip install -r requirements.txt
```

- Download Stockfish for Windows: https://stockfishchess.org/download/  
  Put `stockfish.exe` inside the `ChessAICoach` folder.

## 2. Launch

```text
python main.py
```

## 3. First session

1. **Select Board Region** – drag a tight rectangle around the chessboard, press Enter.  
2. **Recognize Now** – check the piece labels; correct any wrong squares.  
3. **Sync Position from Board** – locks the internal game to what you see.  
4. **Analyze Now** – Stockfish suggests a move; read the **COACH** steps.  
5. **Show Overlay (F8)** – green arrow on the real board.  
6. Play a move on the board; when detected, **Confirm** if asked.  
7. The coach updates for the new position.

## 4. Keys

| Key | Action |
|-----|--------|
| F8 | Show / hide overlay |
| F10 | Next candidate move |
| Esc | Hide overlay |

## 5. Tips

- Recalibrate if the chess window moves.  
- Use **Flip Orientation** if the board looks upside-down.  
- Prefer **BEGINNER** mode on slow PCs (1 thread, shallow search).  
- Low-confidence squares: fix them before trusting analysis.
