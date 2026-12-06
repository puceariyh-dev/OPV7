@echo off
cd /d "%~dp0"
echo Looking for Stockfish...

set "SRC1=C:\Users\REDX\Desktop\New folder (38)\stockfish\stockfish-windows-x86-64-universal.exe"
set "SRC2=C:\Users\REDX\Desktop\New folder (38)\stockfish\stockfish.exe"

if exist "%SRC1%" (
  copy /Y "%SRC1%" "%~dp0stockfish.exe"
  echo Copied universal build to stockfish.exe
  goto done
)
if exist "%SRC2%" (
  copy /Y "%SRC2%" "%~dp0stockfish.exe"
  echo Copied stockfish.exe
  goto done
)

echo.
echo Could not find Stockfish at the usual path.
echo 1. Open File Explorer
echo 2. Find stockfish-windows-x86-64-universal.exe
echo 3. Copy it into this folder:
echo    %~dp0
echo 4. Rename it to: stockfish.exe
echo.
pause
exit /b 1

:done
echo.
echo Stockfish is ready at:
echo   %~dp0stockfish.exe
echo.
echo Now run run.bat and click Analyze Now.
pause
