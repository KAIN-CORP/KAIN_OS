@echo off
setlocal
title KAIN_OS Tools

echo ================================================================
echo KAIN_OS — Simulator and Supported Install Paths
echo ================================================================
echo This menu does not alter PC boot settings or bypass device locks.
echo The simulator runs as an app inside Windows; it is not bare metal.
echo.
echo [1] Run the KAIN_OS Windows simulator
echo [2] Show the x86_64 UEFI live USB instructions
echo [3] Install the KAIN Android launcher over authorized ADB
echo [Q] Exit
echo.
choice /c 123Q /n /m "Select an option: "
if errorlevel 4 exit /b 0
if errorlevel 3 goto android
if errorlevel 2 goto usb
if errorlevel 1 goto simulator

:simulator
where python >nul 2>nul
if errorlevel 1 (
    echo Python 3 is required to run the simulator.
    pause
    exit /b 1
)
python "%~dp0tools\simulator\kain_live_desktop.py"
exit /b %ERRORLEVEL%

:usb
echo.
echo Real x86_64 live image: images\release\kain_os_v0.1.0_x86_64_live.iso
echo Write the ISO with a raw image writer, then select the USB from the
echo PC firmware's one-time boot menu. Writing erases the selected USB.
echo This image has QEMU UEFI evidence only; physical hardware is untested.
echo Android phones, locked tablets, and TVs do not share this generic PC image.
echo See docs\KAIN_KEY.md and docs\QA_AUDIT_2026-12-12.md.
pause
exit /b 0

:android
if not exist "%~dp0KAIN_OS_Launcher.apk" (
    echo KAIN_OS_Launcher.apk is missing from this package.
    pause
    exit /b 1
)
echo This installs a launcher app on stock Android. It does not replace Android.
echo Confirm USB debugging is enabled and this is your device.
set /p INSTALL_OK="Type INSTALL to run adb install: "
if /I not "%INSTALL_OK%"=="INSTALL" exit /b 0
where python >nul 2>nul
if errorlevel 1 (
    echo Python 3 is required.
    pause
    exit /b 1
)
python "%~dp0mobile\sanctioned_deploy.py" install-launcher --apk "%~dp0KAIN_OS_Launcher.apk"
pause
exit /b %ERRORLEVEL%
