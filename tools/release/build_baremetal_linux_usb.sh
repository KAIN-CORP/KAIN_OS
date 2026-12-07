#!/usr/bin/env bash
# build_baremetal_linux_usb.sh — Compile raw Linux kernel (bzImage + rootfs.ext4) via Buildroot,
# build UEFI BOOTX64.EFI with Obsidian Neon GRUB2, stage onto dist/pendrive/laptop_pendrive/,
# and optionally verify boot in QEMU + OVMF.
# Must be run inside Linux / WSL2 Ubuntu.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/../.." && pwd)"
BUILD_DIR="$ROOT_DIR/build"
BR_DIR="$BUILD_DIR/buildroot"
BR_OUT="$BUILD_DIR/br-output/desktop"
EXT_DIR="$BUILD_DIR/br-external"
IMG_DIR="$ROOT_DIR/images/kain-desktop"
PENDRIVE_DIR="$ROOT_DIR/dist/pendrive/laptop_pendrive"

echo "============================================================"
echo "  KAIN_OS Bare-Metal Linux & UEFI USB Builder (WSL2 / Linux)"
echo "============================================================"

if [[ "$(uname -s)" != "Linux" ]]; then
    echo "[ERROR] This script must run under Linux or WSL2 Ubuntu."
    exit 1
fi

for cmd in make gcc g++ python3 bc bison flex cpio unzip rsync; do
    if ! command -v "$cmd" >/dev/null 2>&1; then
        echo "[SETUP] Installing Linux build toolchain via apt..."
        sudo apt-get update
        sudo apt-get install -y build-essential bc bison flex libssl-dev libelf-dev \
            cpio unzip rsync wget curl python3 grub-efi-amd64-bin grub-pc-bin \
            mtools dosfstools xorriso qemu-system-x86 ovmf
        break
    fi
done

# 1. Stage BR2_EXTERNAL tree so $(BR2_EXTERNAL_KAIN_PATH)/configs/kain-kernel.config resolves cleanly
mkdir -p "$EXT_DIR/configs"
cp "$ROOT_DIR/kernel/configs/kain-kernel.config" "$EXT_DIR/configs/kain-kernel.config"
cat > "$EXT_DIR/external.desc" <<'EOF'
name: KAIN
desc: KAIN_OS External Buildroot Tree
EOF
: > "$EXT_DIR/Config.in"
: > "$EXT_DIR/external.mk"

# 2. Download & configure Buildroot
bash "$ROOT_DIR/build/scripts/download-buildroot.sh"
make -C "$BR_DIR" O="$BR_OUT" BR2_EXTERNAL="$EXT_DIR" \
    BR2_DEFCONFIG="$ROOT_DIR/build/configs/kain_desktop_defconfig" defconfig
make -C "$BR_DIR" O="$BR_OUT" BR2_EXTERNAL="$EXT_DIR" -j"$(nproc)"

# 3. Copy compiled bzImage + rootfs.ext4
mkdir -p "$IMG_DIR" "$PENDRIVE_DIR/boot" "$PENDRIVE_DIR/EFI/BOOT"
cp -f "$BR_OUT/images/bzImage" "$IMG_DIR/bzImage"
cp -f "$BR_OUT/images/rootfs.ext4" "$IMG_DIR/rootfs.ext4"
cp -f "$IMG_DIR/bzImage" "$PENDRIVE_DIR/boot/bzImage"
cp -f "$IMG_DIR/rootfs.ext4" "$PENDRIVE_DIR/boot/rootfs.ext4"

# 4. Generate GRUB2 UEFI config, Obsidian Neon theme, and BOOTX64.EFI
python3 "$ROOT_DIR/boot/bootloader/desktop_grub2.py" \
    --boot-dir "$PENDRIVE_DIR/boot" \
    --out-dir "$PENDRIVE_DIR/EFI/BOOT" \
    --timeout 5

if command -v grub-mkstandalone >/dev/null 2>&1; then
    grub-mkstandalone \
        --format=x86_64-efi \
        --output="$PENDRIVE_DIR/EFI/BOOT/BOOTX64.EFI" \
        --locales="" --fonts="" \
        "boot/grub/grub.cfg=$PENDRIVE_DIR/EFI/BOOT/grub.cfg"
    echo "[OK] Built UEFI bootloader: $PENDRIVE_DIR/EFI/BOOT/BOOTX64.EFI"
fi

echo "[SUCCESS] Bare-metal kernel, rootfs, and UEFI BOOTX64.EFI staged into:"
echo "          $PENDRIVE_DIR"
echo "To test in QEMU UEFI VM:"
echo "  qemu-system-x86_64 -machine q35 -m 2G -kernel \"$IMG_DIR/bzImage\" -drive file=\"$IMG_DIR/rootfs.ext4\",format=raw,if=virtio -append \"root=/dev/vda rw console=ttyS0\""
