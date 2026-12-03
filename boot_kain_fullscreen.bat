@echo off
TITLE KAIN_OS Temporary Fullscreen Boot
cd /d "%~dp0"
start "" pythonw "%~dp0tools\simulator\kain_live_desktop.py" --fullscreen
exit /b 0
