#!/usr/bin/env bash
# build_baremetal_linux_usb.sh — Compile raw Linux kernel (bzImage + rootfs.ext4) via Buildroot,
# compile kain-init + C system daemons, build UEFI BOOTX64.EFI with GRUB2, and stage into images/kain-desktop/.
# Must be run inside Linux or WSL2 Ubuntu.

set -euo pipefail

export PATH="$HOME/.cargo/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/../.." && pwd)"
BUILD_BASE="${KAIN_BUILD_DIR:-$HOME/kain-build}"
BR_VERSION="2024.02.5"
BR_DIR="$BUILD_BASE/buildroot-${BR_VERSION}"
BR_OUT="$BUILD_BASE/br-output/desktop"
EXT_DIR="$BUILD_BASE/br-external"
IMG_DIR="$ROOT_DIR/images/kain-desktop"
PENDRIVE_DIR="$ROOT_DIR/dist/pendrive/laptop_pendrive"

echo "============================================================"
echo "  KAIN_OS Bare-Metal Linux & UEFI Builder (WSL2 / Linux)"
echo "============================================================"

if [[ "$(uname -s)" != "Linux" ]]; then
    echo "[ERROR] This script must run under Linux or WSL2 Ubuntu."
    exit 1
fi

# Ensure LF line endings on scripts & configs synced from Windows
sed -i 's/\r$//' "$ROOT_DIR/build/board/post-build.sh" \
    "$ROOT_DIR/build/configs/kain_desktop_defconfig" \
    "$ROOT_DIR/kernel/configs/kain-kernel.config" \
    "$ROOT_DIR/services/init/units/"*.toml 2>/dev/null || true
chmod +x "$ROOT_DIR/build/board/post-build.sh"

# 1. Build native Linux PID 1 (kain-init), A/B updater (kain-update), and C system daemons
echo "[1/5] Building kain-init, kain-update (Rust musl static) and C daemons..."
make -C "$ROOT_DIR/services/init" all
make -C "$ROOT_DIR/services/updates" all
make -C "$ROOT_DIR/services/power" clean
make -C "$ROOT_DIR/services/power" all
make -C "$ROOT_DIR/services/networking" clean
make -C "$ROOT_DIR/services/networking" all
make -C "$ROOT_DIR/services/notifications" clean
make -C "$ROOT_DIR/services/notifications" all

# 2. Ensure Buildroot tarball is extracted on Linux ext4
echo "[2/5] Preparing Buildroot ${BR_VERSION} in $BR_DIR..."
mkdir -p "$BUILD_BASE" "$BR_OUT" "$EXT_DIR/configs" "$EXT_DIR/board"
if [[ ! -f "$BR_DIR/Makefile" ]]; then
    TAR_PATH="$BUILD_BASE/buildroot-${BR_VERSION}.tar.gz"
    curl -C - -fSL --retry 3 -o "$TAR_PATH" "https://buildroot.org/downloads/buildroot-${BR_VERSION}.tar.gz"
    tar -xf "$TAR_PATH" -C "$BUILD_BASE"
fi

# 3. Stage BR2_EXTERNAL tree
cp -f "$ROOT_DIR/kernel/configs/kain-kernel.config" "$EXT_DIR/configs/kain-kernel.config"
cp -f "$ROOT_DIR/build/configs/kain_desktop_defconfig" "$EXT_DIR/configs/kain_desktop_defconfig"
cp -f "$ROOT_DIR/build/board/post-build.sh" "$EXT_DIR/board/post-build.sh"
chmod +x "$EXT_DIR/board/post-build.sh"
printf "name: KAIN\ndesc: KAIN_OS External Buildroot Tree\n" > "$EXT_DIR/external.desc"
: > "$EXT_DIR/Config.in"
: > "$EXT_DIR/external.mk"

# 4. Configure and build Buildroot (Linux bzImage + rootfs.ext4)
echo "[3/5] Configuring Buildroot defconfig..."
export KAIN_OS_ROOT="$ROOT_DIR"
make -C "$BR_DIR" O="$BR_OUT" BR2_EXTERNAL="$EXT_DIR" \
    BR2_DEFCONFIG="$EXT_DIR/configs/kain_desktop_defconfig" defconfig

if [[ "${CONFIG_ONLY:-0}" == "1" ]]; then
    echo "[CONFIG-ONLY] Defconfig complete at $BR_OUT/.config"
    exit 0
fi

echo "[4/5] Compiling Linux kernel + Buildroot rootfs.ext4..."
# Build host-libopenssl single-threaded if not yet installed to avoid OpenSSL 3.2.2 parallel ar/ranlib race
if [[ ! -f "$BR_OUT/build/host-libopenssl-3.2.2/.stamp_host_installed" ]]; then
    rm -rf "$BR_OUT/build/host-libopenssl-3.2.2"
    make -C "$BR_DIR" O="$BR_OUT" BR2_EXTERNAL="$EXT_DIR" host-libopenssl -j1
fi

# Rebuild Linux kernel cleanly whenever kernel config fragment changed
if [[ -f "$BR_OUT/images/bzImage" && "$ROOT_DIR/kernel/configs/kain-kernel.config" -nt "$BR_OUT/images/bzImage" ]]; then
    echo "[4a/5] Kernel config updated; rebuilding Linux bzImage..."
    make -C "$BR_DIR" O="$BR_OUT" BR2_EXTERNAL="$EXT_DIR" linux-reconfigure -j"$(nproc)"
fi

# Build base sysroot & kernel first if Buildroot cross-toolchain is not staged yet
if [[ ! -x "$BR_OUT/host/bin/x86_64-linux-gcc" ]]; then
    make -C "$BR_DIR" O="$BR_OUT" BR2_EXTERNAL="$EXT_DIR" -j"$(nproc)"
fi

# Compile kain-compositor (wlroots 0.16.2) & kain-shell (Wayland client) against Buildroot target sysroot
if [[ -x "$BR_OUT/host/bin/x86_64-linux-gcc" && -d "$BR_OUT/host/x86_64-buildroot-linux-gnu/sysroot" ]]; then
    echo "[4b/5] Building kain-compositor and kain-shell against Buildroot sysroot..."
    BR_CC="$BR_OUT/host/bin/x86_64-linux-gcc"
    BR_PKG="$BR_OUT/host/bin/pkg-config"
    BR_SCAN="$BR_OUT/host/bin/wayland-scanner"
    cp -f "$BR_OUT/host/x86_64-buildroot-linux-gnu/sysroot/usr/share/wayland-protocols/stable/xdg-shell/xdg-shell.xml" \
        "$ROOT_DIR/compositor/protocols/xdg-shell.xml" 2>/dev/null || true
    cp -f "$BR_OUT/build/wlroots-0.16.2/protocol/wlr-layer-shell-unstable-v1.xml" \
        "$ROOT_DIR/compositor/protocols/wlr-layer-shell-unstable-v1.xml" 2>/dev/null || true
    make -C "$ROOT_DIR/compositor" clean
    make -C "$ROOT_DIR/compositor" CC="$BR_CC" PKG_CONFIG="$BR_PKG" WAYLAND_SCANNER="$BR_SCAN" all
    make -C "$ROOT_DIR/shell/wayland" clean
    make -C "$ROOT_DIR/shell/wayland" CC="$BR_CC" PKG_CONFIG="$BR_PKG" WAYLAND_SCANNER="$BR_SCAN" all
    make -C "$ROOT_DIR/apps/wayland" clean
    make -C "$ROOT_DIR/apps/wayland" CC="$BR_CC" PKG_CONFIG="$BR_PKG" WAYLAND_SCANNER="$BR_SCAN" all
    make -C "$ROOT_DIR/security/sandbox" clean
    make -C "$ROOT_DIR/security/sandbox" CC="$BR_CC" all
    make -C "$ROOT_DIR/security/firewall" clean
    make -C "$ROOT_DIR/security/firewall" CC="$BR_CC" all
    make -C "$ROOT_DIR/security/boot" clean
    make -C "$ROOT_DIR/security/boot" CC="$BR_CC" all
fi

make -C "$BR_DIR" O="$BR_OUT" BR2_EXTERNAL="$EXT_DIR" -j"$(nproc)"

# 5. Stage output images & UEFI GRUB2 bootloade
echo "[5/5] Staging bzImage + rootfs.ext4 + BOOTX64.EFI..."
mkdir -p "$IMG_DIR" "$PENDRIVE_DIR/boot" "$PENDRIVE_DIR/EFI/BOOT"
cp -f "$BR_OUT/images/bzImage" "$IMG_DIR/bzImage"
cp -f "$BR_OUT/images/rootfs.ext4" "$IMG_DIR/rootfs.ext4"
cp -f "$IMG_DIR/bzImage" "$PENDRIVE_DIR/boot/bzImage"
cp -f "$IMG_DIR/rootfs.ext4" "$PENDRIVE_DIR/boot/rootfs.ext4"

python3 "$ROOT_DIR/boot/bootloader/desktop_grub2.py" \
    --boot-dir "$PENDRIVE_DIR/boot" \
    --out-dir "$PENDRIVE_DIR/EFI/BOOT" \
    --timeout 5 || true

if command -v grub-mkstandalone >/dev/null 2>&1; then
    grub-mkstandalone \
        --format=x86_64-efi \
        --output="$PENDRIVE_DIR/EFI/BOOT/BOOTX64.EFI" \
        --locales="" --fonts="" \
        "boot/grub/grub.cfg=$PENDRIVE_DIR/EFI/BOOT/grub.cfg" || true
    echo "[OK] Built UEFI bootloader: $PENDRIVE_DIR/EFI/BOOT/BOOTX64.EFI"
fi

echo "[SUCCESS] Kernel and rootfs built:"
ls -lh "$IMG_DIR/bzImage" "$IMG_DIR/rootfs.ext4"
