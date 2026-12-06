@echo off
setlocal EnableExtensions
cd /d "%~dp0"

title ChessAICoach v1.0.0 - Setup and Run
echo ============================================
echo  ChessAICoach v1.0.0 - Setup and Run
echo ============================================
echo.

REM ---- 1) Find Python ----
set "PY="
where python >nul 2>&1 && set "PY=python"
if not defined PY (
  where py >nul 2>&1 && set "PY=py -3"
)
if not defined PY (
  echo [ERROR] Python was not found.
  echo Install Python 3.11 or 3.12 from:
  echo   https://www.python.org/downloads/windows/
  echo Enable "Add python.exe to PATH", then run this file again.
  pause
  exit /b 1
)

echo [OK] Using: %PY%
%PY% --version
echo.

REM ---- 2) Virtual environment ----
if not exist ".venv\Scripts\python.exe" (
  echo [..] Creating virtual environment .venv ...
  %PY% -m venv .venv
  if errorlevel 1 (
    echo [ERROR] Could not create .venv
    pause
    exit /b 1
  )
)

call ".venv\Scripts\activate.bat"
echo [OK] Virtual environment active
echo.

REM ---- 3) Install dependencies ----
echo [..] Installing packages from requirements.txt ...
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
if errorlevel 1 (
  echo [ERROR] pip install failed. Check your internet connection and try again.
  pause
  exit /b 1
)
echo [OK] Dependencies installed
echo.

REM ---- 4) Stockfish ----
set "SF_LOCAL=%~dp0stockfish.exe"
set "SF_USER=C:\Users\REDX\Desktop\New folder (38)\stockfish\stockfish-windows-x86-64-universal.exe"

if exist "%SF_LOCAL%" (
  echo [OK] Found stockfish.exe in project folder
  set "SF_PATH=%SF_LOCAL%"
) else if exist "%SF_USER%" (
  echo [OK] Found your Stockfish download
  echo [..] Copying to project folder as stockfish.exe ...
  copy /Y "%SF_USER%" "%SF_LOCAL%" >nul
  if exist "%SF_LOCAL%" (
    set "SF_PATH=%SF_LOCAL%"
    echo [OK] Copied to stockfish.exe
  ) else (
    set "SF_PATH=%SF_USER%"
    echo [WARN] Copy failed; will use original path
  )
) else (
  echo [WARN] Stockfish not found at:
  echo   %SF_USER%
  echo Download from https://stockfishchess.org/download/
  echo and place the .exe here as stockfish.exe
  set "SF_PATH="
)
echo.

if defined SF_PATH (
  python tools\write_engine_path.py "%SF_PATH%"
)

REM ---- 5) Launch ----
echo ============================================
echo  Starting Chess AI Coach ...
echo  Close the app window to exit.
echo ============================================
echo.
python main.py
set "EC=%ERRORLEVEL%"
echo.
if not "%EC%"=="0" (
  echo [ERROR] App exited with code %EC%
  echo Check the logs folder for details.
  pause
)
endlocal
exit /b %EC%
