@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo Python environment not found. See README.md for setup.
    pause
    exit /b 1
)
set "PATH=%~dp0.venv\Scripts;%PATH%"
echo Starting bot. Keep this window open and press Ctrl+C to stop.
".venv\Scripts\python.exe" bot.py
pause
