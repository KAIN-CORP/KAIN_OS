#!/usr/bin/env bash
# build_arm64_phone_qemu.sh — Compile KAIN_OS ARM64 (aarch64) Linux 6.6 kernel (Image),
# Buildroot rootfs.ext4, and native ARM64 kain-init/daemons/compositor/Wayland shell
# for QEMU virt phone verification (NO real phone flashing without user approval).

set -euo pipefail

export PATH="$HOME/.cargo/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/../.." && pwd)"
BUILD_BASE="${KAIN_BUILD_DIR:-$HOME/kain-build}"
BR_VERSION="2024.02.5"
BR_DIR="$BUILD_BASE/buildroot-${BR_VERSION}"
BR_OUT="$BUILD_BASE/br-output/phone"
EXT_DIR="$BUILD_BASE/br-external"
IMG_DIR="$ROOT_DIR/images/kain-phone"

echo "============================================================"
echo "  KAIN_OS ARM64 Phone QEMU Image Builder (WSL2 / Linux)"
echo "============================================================"

if [[ "$(uname -s)" != "Linux" ]]; then
    echo "[ERROR] Must run under Linux or WSL2 Ubuntu."
    exit 1
fi

sed -i 's/\r$//' "$ROOT_DIR/build/board/post-build.sh" \
    "$ROOT_DIR/build/configs/kain_phone_defconfig" \
    "$ROOT_DIR/kernel/configs/kain-kernel-arm64.config" \
    "$ROOT_DIR/services/init/units/"*.toml 2>/dev/null || true
chmod +x "$ROOT_DIR/build/board/post-build.sh"

mkdir -p "$BUILD_BASE" "$BR_OUT" "$EXT_DIR/configs" "$EXT_DIR/board" "$IMG_DIR"
export BR2_DL_DIR="$BR_DIR/dl"

# Sync external Buildroot tree
cp -f "$ROOT_DIR/kernel/configs/kain-kernel-arm64.config" "$EXT_DIR/configs/kain-kernel-arm64.config"
cp -f "$ROOT_DIR/build/configs/kain_phone_defconfig" "$EXT_DIR/configs/kain_phone_defconfig"
cp -f "$ROOT_DIR/build/board/post-build.sh" "$EXT_DIR/board/post-build.sh"
chmod +x "$EXT_DIR/board/post-build.sh"
printf "name: KAIN\ndesc: KAIN_OS External Buildroot Tree\n" > "$EXT_DIR/external.desc"
: > "$EXT_DIR/Config.in"
: > "$EXT_DIR/external.mk"

export KAIN_OS_ROOT="$ROOT_DIR"
export KAIN_TARGET_ARCH="aarch64"
export KAIN_RUST_TARGET="aarch64-unknown-linux-gnu"

echo "[1/4] Configuring Buildroot ARM64 defconfig..."
make -C "$BR_DIR" O="$BR_OUT" BR2_EXTERNAL="$EXT_DIR" \
    BR2_DEFCONFIG="$EXT_DIR/configs/kain_phone_defconfig" defconfig

if [[ ! -f "$BR_OUT/build/host-libopenssl-3.2.2/.stamp_host_installed" ]]; then
    rm -rf "$BR_OUT/build/host-libopenssl-3.2.2"
    make -C "$BR_DIR" O="$BR_OUT" BR2_EXTERNAL="$EXT_DIR" host-libopenssl -j1
fi

if [[ ! -x "$BR_OUT/host/bin/aarch64-linux-gcc" || ! -d "$BR_OUT/host/aarch64-buildroot-linux-gnu/sysroot" ]]; then
    echo "[2/4] Building ARM64 sysroot & kernel Image..."
    make -C "$BR_DIR" O="$BR_OUT" BR2_EXTERNAL="$EXT_DIR" -j"$(nproc)"
fi

BR_CC="$BR_OUT/host/bin/aarch64-linux-gcc"
BR_PKG="$BR_OUT/host/bin/pkg-config"
BR_SCAN="$BR_OUT/host/bin/wayland-scanner"

echo "[3/4] Cross-compiling native ARM64 kain-init, kain-update, daemons, compositor, and Wayland shell..."
export CARGO_TARGET_AARCH64_UNKNOWN_LINUX_GNU_LINKER="$BR_CC"
make -C "$ROOT_DIR/services/init" TARGET="aarch64-unknown-linux-gnu" all
make -C "$ROOT_DIR/services/updates" TARGET="aarch64-unknown-linux-gnu" all

for dir in services/power services/networking services/notifications security/firewall security/boot boot/splash; do
    make -C "$ROOT_DIR/$dir" clean
    make -C "$ROOT_DIR/$dir" CC="$BR_CC" LDFLAGS="" all
done

make -C "$ROOT_DIR/security/sandbox" clean
make -C "$ROOT_DIR/security/sandbox" CC="$BR_CC" all
bash "$ROOT_DIR/apps/slint/build-target.sh" aarch64 -p kain-apps

cp -f "$BR_OUT/host/aarch64-buildroot-linux-gnu/sysroot/usr/share/wayland-protocols/stable/xdg-shell/xdg-shell.xml" \
    "$ROOT_DIR/compositor/protocols/xdg-shell.xml" 2>/dev/null || true
cp -f "$BR_OUT/build/wlroots-0.16.2/protocol/wlr-layer-shell-unstable-v1.xml" \
    "$ROOT_DIR/compositor/protocols/wlr-layer-shell-unstable-v1.xml" 2>/dev/null || true

make -C "$ROOT_DIR/compositor" clean
make -C "$ROOT_DIR/compositor" CC="$BR_CC" PKG_CONFIG="$BR_PKG" WAYLAND_SCANNER="$BR_SCAN" all
make -C "$ROOT_DIR/shell/wayland" clean
make -C "$ROOT_DIR/shell/wayland" CC="$BR_CC" PKG_CONFIG="$BR_PKG" WAYLAND_SCANNER="$BR_SCAN" all
make -C "$ROOT_DIR/apps/wayland" clean
make -C "$ROOT_DIR/apps/wayland" CC="$BR_CC" PKG_CONFIG="$BR_PKG" WAYLAND_SCANNER="$BR_SCAN" all

echo "[4/4] Packaging ARM64 Image + rootfs.ext4..."
if [[ -f "$BR_OUT/images/Image" && "$ROOT_DIR/kernel/configs/kain-kernel-arm64.config" -nt "$BR_OUT/images/Image" ]]; then
    make -C "$BR_DIR" O="$BR_OUT" BR2_EXTERNAL="$EXT_DIR" linux-reconfigure -j"$(nproc)"
fi
make -C "$BR_DIR" O="$BR_OUT" BR2_EXTERNAL="$EXT_DIR" -j"$(nproc)"

cp -f "$BR_OUT/images/Image" "$IMG_DIR/Image"
cp -f "$BR_OUT/images/rootfs.ext4" "$IMG_DIR/rootfs.ext4"

echo "[SUCCESS] ARM64 phone images staged:"
ls -lh "$IMG_DIR/Image" "$IMG_DIR/rootfs.ext4"
