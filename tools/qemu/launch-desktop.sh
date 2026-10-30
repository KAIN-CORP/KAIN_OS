#!/usr/bin/env bash
# KAIN_OS — QEMU Desktop Profile Launch Script
# Boots KAIN_OS as a 1920×1080 desktop in QEMU
# Usage: ./tools/qemu/launch-desktop.sh [--screenshot] [--headless]

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/../.." && pwd)"
IMAGES_DIR="$ROOT_DIR/images/kain-desktop"

KERNEL="$IMAGES_DIR/bzImage"
ROOTFS="$IMAGES_DIR/rootfs.ext4"

# ─── Defaults ─────────────────────────────────────────────────────────────────
SCREENSHOT=0
HEADLESS=0
MEMORY="2G"
CORES="4"
DISPLAY_W=1920
DISPLAY_H=1080

# Parse arguments
for arg in "$@"; do
    case $arg in
        --screenshot) SCREENSHOT=1 ;;
        --headless)   HEADLESS=1 ;;
        --memory=*)   MEMORY="${arg#*=}" ;;
        --cores=*)    CORES="${arg#*=}" ;;
        --phone)      DISPLAY_W=768;  DISPLAY_H=1280 ;;
        --tablet)     DISPLAY_W=1600; DISPLAY_H=2560 ;;
    esac
done

# ─── Validate images ──────────────────────────────────────────────────────────
if [ ! -f "$KERNEL" ]; then
    echo "[QEMU] ERROR: Kernel image not found: $KERNEL"
    echo "[QEMU] Run 'make buildroot-build' first."
    exit 1
fi
if [ ! -f "$ROOTFS" ]; then
    echo "[QEMU] ERROR: Rootfs not found: $ROOTFS"
    exit 1
fi

# ─── Display options ──────────────────────────────────────────────────────────
if [ $HEADLESS -eq 1 ]; then
    DISPLAY_OPTS="-nographic -serial stdio"
elif command -v Xephyr &>/dev/null; then
    # Nested X window for clean separation
    DISPLAY_OPTS="-display sdl,gl=on"
else
    DISPLAY_OPTS="-display gtk,gl=on"
fi

# ─── GPU options ──────────────────────────────────────────────────────────────
# Try virgl (hardware-accelerated) first, fall back to software
if glxinfo 2>/dev/null | grep -q "OpenGL version"; then
    GPU_OPTS="-device virtio-gpu-gl,hostmem=256M -display gtk,gl=on"
    echo "[QEMU] Using virgl (hardware-accelerated GPU)"
else
    GPU_OPTS="-device virtio-gpu,xres=${DISPLAY_W},yres=${DISPLAY_H}"
    echo "[QEMU] Using virtio-gpu (software rendering)"
fi

# ─── Screenshot setup ─────────────────────────────────────────────────────────
SCREENSHOT_OPTS=""
if [ $SCREENSHOT -eq 1 ]; then
    SCREENSHOT_DIR="$ROOT_DIR/images/screenshots"
    mkdir -p "$SCREENSHOT_DIR"
    SCREENSHOT_FILE="$SCREENSHOT_DIR/kain-desktop-$(date +%Y%m%d-%H%M%S).ppm"
    # We'll use QEMU monitor to take screenshot after boot
    QEMU_MONITOR="-monitor unix:/tmp/kain-qemu-monitor.sock,server,nowait"
    echo "[QEMU] Screenshot will be saved to: $SCREENSHOT_FILE"
fi

echo "============================================"
echo "  KAIN_OS Desktop QEMU"
echo "  Memory: $MEMORY | Cores: $CORES"
echo "  Resolution: ${DISPLAY_W}x${DISPLAY_H}"
echo "============================================"

# ─── Launch QEMU ──────────────────────────────────────────────────────────────
exec qemu-system-x86_64 \
    -machine q35,accel=kvm:tcg \
    -cpu host,+sse4.2 \
    -smp "$CORES" \
    -m "$MEMORY" \
    -kernel "$KERNEL" \
    -drive file="$ROOTFS",format=raw,if=virtio \
    -append "root=/dev/vda rw console=ttyS0 quiet loglevel=3 \
        KAIN_PROFILE=desktop KAIN_W=${DISPLAY_W} KAIN_H=${DISPLAY_H}" \
    $GPU_OPTS \
    -device virtio-net-pci,netdev=net0 \
    -netdev user,id=net0,hostfwd=tcp::2222-:22 \
    -device virtio-rng-pci \
    -device virtio-balloon-pci \
    -device virtio-keyboard-pci \
    -device virtio-mouse-pci \
    -rtc base=utc \
    -no-reboot \
    ${QEMU_MONITOR:-} \
    ${SCREENSHOT_OPTS:-}
