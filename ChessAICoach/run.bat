@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Run setup_and_run.bat first to install dependencies.
  pause
  exit /b 1
)
call ".venv\Scripts\activate.bat"
python main.py
if errorlevel 1 pause
