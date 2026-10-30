#!/usr/bin/env bash
# KAIN_OS — QEMU Phone Profile Launch Script
# Boots KAIN_OS in a 768×1280 phone form factor (ARM64 virt)
# Usage: ./tools/qemu/launch-phone.sh

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/../.." && pwd)"
IMAGES_DIR="$ROOT_DIR/images/kain-phone"

KERNEL="$IMAGES_DIR/Image"
ROOTFS="$IMAGES_DIR/rootfs.ext4"
DTB="$IMAGES_DIR/virt.dtb"

MEMORY="1G"
CORES="4"

echo "============================================"
echo "  KAIN_OS Phone QEMU (ARM64)"
echo "  Resolution: 768x1280"
echo "============================================"

exec qemu-system-aarch64 \
    -machine virt,gic-version=3 \
    -cpu cortex-a72 \
    -smp "$CORES" \
    -m "$MEMORY" \
    -kernel "$KERNEL" \
    -drive file="$ROOTFS",format=raw,if=virtio \
    -append "root=/dev/vda rw console=ttyAMA0 quiet \
        KAIN_PROFILE=phone KAIN_W=768 KAIN_H=1280" \
    -device virtio-gpu,xres=768,yres=1280 \
    -display gtk \
    -device virtio-net-pci,netdev=net0 \
    -netdev user,id=net0,hostfwd=tcp::2223-:22 \
    -device virtio-rng-pci \
    -device virtio-keyboard-pci \
    -device virtio-mouse-pci \
    -rtc base=utc \
    -no-reboot \
    -serial stdio
