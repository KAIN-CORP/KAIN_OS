#!/usr/bin/env bash
# KAIN_OS — Zephyr Watch Profile QEMU Launcher
# Boots the Zephyr-based watch profile in QEMU
# Usage: ./tools/qemu/launch-watch.sh

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/../.." && pwd)"
WATCH_DIR="$ROOT_DIR/watch/zephyr"
ZEPHYR_WEST="$HOME/.local/bin/west"

echo "============================================"
echo "  KAIN_OS Watch Profile (Zephyr)"
echo "  Emulating: qemu_x86 @ 240x240"
echo "============================================"

# Check for Zephyr SDK
if ! command -v west &>/dev/null; then
    echo "[WATCH] west not found. Installing Zephyr SDK..."
    pip3 install west
fi

# Build and run with west
if [ -f "$WATCH_DIR/CMakeLists.txt" ]; then
    echo "[WATCH] Building Zephyr watch app..."
    cd "$WATCH_DIR"
    west build -b qemu_x86 . -- -DCONF_FILE=prj.conf
    echo "[WATCH] Launching in QEMU..."
    west build -t run
else
    echo "[WATCH] Watch project not yet built. See Phase 7."
    echo "[WATCH] Expected CMakeLists.txt at: $WATCH_DIR/CMakeLists.txt"
    exit 1
fi
