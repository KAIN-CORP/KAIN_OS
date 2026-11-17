#!/bin/sh
# KAIN_OS Universal Pendrive Auto-Detect & Override for Linux / Android / macOS / Smart TV
echo "=============================================================================="
echo "      KAIN_OS UNIVERSAL PENDRIVE PLUG-AND-PLAY AUTO-OVERRIDE SYSTEM"
echo "=============================================================================="

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"

if command -v python3 >/dev/null 2>&1; then
    python3 tools/override/kain_usb_autorun.py "$@"
elif command -v python >/dev/null 2>&1; then
    python tools/override/kain_usb_autorun.py "$@"
else
    echo "[!] Python runtime not detected. Executing native binary / kexec..."
    ./tools/splash/kain_splash_renderer || true
fi
