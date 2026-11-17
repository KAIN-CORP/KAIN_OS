@echo off
setlocal
title KAIN_OS Universal Pendrive Auto-Detect & Override
color 0B

echo ==============================================================================
echo       KAIN_OS UNIVERSAL PENDRIVE PLUG-AND-PLAY AUTO-OVERRIDE SYSTEM
echo ==============================================================================
echo Scanning device hardware...
echo.

where python >nul 2>nul
if %errorlevel% neq 0 (
    echo [!] Python 3 not found on target host.
    echo Running standalone EFI/BIOS bootloader fallback...
    start setup.bat
    exit /b
)

python tools\override\kain_usb_autorun.py %*
if %errorlevel% equ 0 (
    echo.
    echo [✓] Hardware identified and KAIN_OS environment initialized.
) else (
    echo.
    echo [!] Falling back to interactive setup...
    call setup.bat
)
pause
