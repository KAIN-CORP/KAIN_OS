@echo off
REM =====================================================================
REM KAIN_OS Universal Setup & Device Launcher
REM Apache-2.0 | KAIN_OS Project
REM =====================================================================
TITLE KAIN_OS Universal Setup

echo ===================================================================
echo             KAIN_OS UNIVERSAL SETUP & DEPLOYMENT WIZARD
echo   Autonomous Operating System for PC, Laptop, Tablet, and Phone
echo ===================================================================
echo.

where python >nul 2>nul
if %ERRORLEVEL% NEQ 0 (
    echo [ERROR] Python is not installed or not in system PATH.
    echo Please install Python 3.10+ to run the autonomous setup wizard.
    pause
    exit /b 1
)

echo CHOOSE HOW YOU WANT TO RUN KAIN_OS:
echo -------------------------------------------------------------------
echo  [1] TEST-DRIVE KAIN_OS LIVE ON YOUR SCREEN NOW (Interactive GUI)
echo  [2] BARE-METAL PC / LAPTOP BOOTLOADER OVERRIDE
echo  [3] DEPLOY KAIN_OS TO CONNECTED ANDROID TABLET / PHONE (USB)
echo  [4] CREATE BOOTABLE USB DRIVE (KAIN Key for USB Boot)
echo  [5] RUN FULL SECURITY, STEALTH FIREWALL & CRYPTO DIAGNOSTICS
echo  [6] AUTO-DETECT PLUGGED DEVICE & RUN PENDRIVE OVERRIDE (TV/Tablet/Phone/PC)
echo  [Q] Exit Setup
echo -------------------------------------------------------------------
echo.
set /p choice="Enter your choice [1-6, default=1]: "
if "%choice%"=="" set choice=1

if "%choice%"=="1" (
    echo.
    echo [LAUNCH] Starting KAIN_OS Live Desktop Environment...
    start "" python "%~dp0tools\simulator\kain_live_desktop.py"
    echo [SUCCESS] KAIN_OS is now running on your screen!
    pause
    exit /b 0
)

if "%choice%"=="2" (
    python "%~dp0tools\override\kain_override_protocol.py" --select 1
    pause
    exit /b 0
)

if "%choice%"=="3" (
    python "%~dp0tools\override\kain_override_protocol.py" --select 2
    pause
    exit /b 0
)

if "%choice%"=="4" (
    python "%~dp0tools\override\kain_override_protocol.py" --select 4
    pause
    exit /b 0
)

if "%choice%"=="5" (
    echo.
    echo Running Master Security & Subsystem Diagnostics...
    python "%~dp0security\firewall\kain_firewall_audit.py"
    pause
    exit /b 0
)

if "%choice%"=="6" (
    echo.
    echo Running Universal Pendrive Auto-Detect Override...
    python "%~dp0tools\override\kain_usb_autorun.py"
    pause
    exit /b 0
)

if /I "%choice%"=="Q" (
    exit /b 0
)

REM Fallback: launch live desktop
start "" python "%~dp0tools\simulator\kain_live_desktop.py"
