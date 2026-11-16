@echo off
REM =====================================================================
REM KAIN_OS Universal OS Override & Auto-Boot Setup Launcher
REM Apache-2.0 | KAIN_OS Project
REM =====================================================================
TITLE KAIN_OS Universal OS Override Setup

echo ===================================================================
echo             KAIN_OS UNIVERSAL OS OVERRIDE PROTOCOL
echo   Automated Boot Override for Laptop, Desktop, Tablet, and Phone
echo ===================================================================
echo.

where python >nul 2>nul
if %ERRORLEVEL% NEQ 0 (
    echo [ERROR] Python is not installed or not in system PATH.
    echo Please install Python 3.10+ to run the autonomous setup wizard.
    pause
    exit /b 1
)

python "%~dp0tools\override\kain_override_protocol.py" %*

if %ERRORLEVEL% EQU 0 (
    echo.
    echo ===================================================================
    echo [SUCCESS] OS Override Protocol executed successfully.
    echo ===================================================================
) else (
    echo.
    echo ===================================================================
    echo [WARNING] Setup encountered errors or safety stops. Review log.
    echo ===================================================================
)

pause
