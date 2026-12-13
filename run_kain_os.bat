@echo off
REM =====================================================================
REM KAIN_OS — Windows Simulator Launcher (not a bare-metal OS boot)
REM Apache-2.0 | KAIN_OS Project
REM =====================================================================
TITLE KAIN_OS Windows Simulator

echo ===================================================================
echo             LAUNCHING KAIN_OS WINDOWS SIMULATOR
echo   Typewriter Boot * Sound Chime * Dynamic Island * Obsidian v3
echo ===================================================================
echo.

where python >nul 2>nul
if %ERRORLEVEL% NEQ 0 (
    echo [ERROR] Python is not installed or not in system PATH.
    echo Please install Python 3.10+ to run KAIN_OS.
    pause
    exit /b 1
)

start "" python "%~dp0tools\simulator\kain_live_desktop.py"

echo [SUCCESS] KAIN_OS simulator window has been launched.
echo Enjoy testing the Typewriter boot chime, Dynamic Island, Control Center, and Apps.
echo.
timeout /t 3 >nul
exit /b 0
