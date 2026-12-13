#!/usr/bin/env bash
# build_tv_qemu.sh — Produce KAIN_OS TV 10-Foot UI images in images/kain-tv/
# Reuses already-built Buildroot sysroots + kernels from br-output/desktop (and optional br-output/phone),
# builds kain-apps + kain-compositor with KAIN_PROFILE_VARIANT=tv (kain-tv), and restores base images.

set -euo pipefail

export PATH="$HOME/.cargo/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/../.." && pwd)"
BUILD_BASE="${KAIN_BUILD_DIR:-$HOME/kain-build}"
BR_DIR="$BUILD_BASE/buildroot-2024.02.5"
EXT_DIR="$BUILD_BASE/br-external"

export KAIN_OS_ROOT="$ROOT_DIR"

sed -i 's/\r$//' "$ROOT_DIR/build/board/post-build.sh"
chmod +x "$ROOT_DIR/build/board/post-build.sh"
cp -f "$ROOT_DIR/build/board/post-build.sh" "$EXT_DIR/board/post-build.sh"
export KAIN_FW_EXTRA_DIR="${KAIN_FW_EXTRA_DIR:-$BUILD_BASE/fw-extra}"
export KAIN_FONTS_DIR="${KAIN_FONTS_DIR:-$BUILD_BASE/fonts}"

# 1. Stage TV x86_64 variant (primary)
BR_DESK="$BUILD_BASE/br-output/desktop"
if [[ ! -f "$BR_DESK/images/bzImage" || ! -x "$BR_DESK/host/bin/x86_64-linux-gcc" ]]; then
    echo "[ERROR] Missing Buildroot desktop sysroot/kernel at $BR_DESK. Run tools/release/build_baremetal_linux_usb.sh first."
    exit 1
fi

echo "[TV 1/2] Building x86_64 kain-apps + kain-compositor & packaging images/kain-tv/x86_64..."
mkdir -p "$ROOT_DIR/images/kain-tv/x86_64"
BR_CC="$BR_DESK/host/bin/x86_64-linux-gcc"
BR_PKG="$BR_DESK/host/bin/pkg-config"
BR_SCAN="$BR_DESK/host/bin/wayland-scanner"

cp -f "$BR_DESK/host/x86_64-buildroot-linux-gnu/sysroot/usr/share/wayland-protocols/stable/xdg-shell/xdg-shell.xml" \
    "$ROOT_DIR/compositor/protocols/xdg-shell.xml" 2>/dev/null || true
cp -f "$BR_DESK/host/x86_64-buildroot-linux-gnu/sysroot/usr/share/wayland-protocols/unstable/wlr-layer-shell-unstable-v1.xml" \
    "$ROOT_DIR/compositor/protocols/wlr-layer-shell-unstable-v1.xml" 2>/dev/null || true

make -C "$ROOT_DIR/compositor" clean
make -C "$ROOT_DIR/compositor" CC="$BR_CC" PKG_CONFIG="$BR_PKG" WAYLAND_SCANNER="$BR_SCAN" all
bash "$ROOT_DIR/apps/slint/build-target.sh" x86_64 -p kain-apps

export KAIN_TARGET_ARCH="x86_64"
export KAIN_RUST_TARGET="x86_64-unknown-linux-musl"
export KAIN_PROFILE_VARIANT="tv"
make -C "$BR_DIR" O="$BR_DESK" BR2_EXTERNAL="$EXT_DIR" target-finalize rootfs-ext2 -j"$(nproc)"
cp -f "$BR_DESK/images/bzImage" "$ROOT_DIR/images/kain-tv/x86_64/bzImage"
cp -f "$BR_DESK/images/rootfs.ext4" "$ROOT_DIR/images/kain-tv/x86_64/rootfs.ext4"

# Restore desktop rootfs variant so images/kain-desktop stays in default desktop mode
export KAIN_PROFILE_VARIANT="default"
make -C "$BR_DIR" O="$BR_DESK" BR2_EXTERNAL="$EXT_DIR" target-finalize rootfs-ext2 -j"$(nproc)"
cp -f "$BR_DESK/images/rootfs.ext4" "$ROOT_DIR/images/kain-desktop/rootfs.ext4"
/sbin/e2label "$ROOT_DIR/images/kain-desktop/rootfs.ext4" "KAIN_LIVE_ROOT" 2>/dev/null || e2label "$ROOT_DIR/images/kain-desktop/rootfs.ext4" "KAIN_LIVE_ROOT" 2>/dev/null || true
(
    cd "$ROOT_DIR/images/kain-desktop"
    files=()
    for f in bzImage initramfs.cpio.gz rootfs.ext4 rootfs.squashfs kain-os-x86_64-live.img kain-os-x86_64-live.iso; do
        [[ -f "$f" ]] && files+=("$f")
    done
    if [[ ${#files[@]} -gt 0 ]]; then
        sha256sum "${files[@]}" > SHA256SUMS.tmp && mv -f SHA256SUMS.tmp SHA256SUMS
    fi
)

# 2. Optional TV ARM64 variant if br-output/phone sysroot is available
BR_PHONE="$BUILD_BASE/br-output/phone"
if [[ -f "$BR_PHONE/images/Image" && -x "$BR_PHONE/host/bin/aarch64-linux-gcc" ]]; then
    echo "[TV 2/2] Building aarch64 kain-apps + kain-compositor & packaging images/kain-tv/aarch64..."
    mkdir -p "$ROOT_DIR/images/kain-tv/aarch64"
    BR_CC="$BR_PHONE/host/bin/aarch64-linux-gcc"
    BR_PKG="$BR_PHONE/host/bin/pkg-config"
    BR_SCAN="$BR_PHONE/host/bin/wayland-scanner"
    export CARGO_TARGET_AARCH64_UNKNOWN_LINUX_GNU_LINKER="$BR_CC"

    make -C "$ROOT_DIR/compositor" clean
    make -C "$ROOT_DIR/compositor" CC="$BR_CC" PKG_CONFIG="$BR_PKG" WAYLAND_SCANNER="$BR_SCAN" all
    bash "$ROOT_DIR/apps/slint/build-target.sh" aarch64 -p kain-apps

    export KAIN_TARGET_ARCH="aarch64"
    export KAIN_RUST_TARGET="aarch64-unknown-linux-gnu"
    export KAIN_PROFILE_VARIANT="tv"
    make -C "$BR_DIR" O="$BR_PHONE" BR2_EXTERNAL="$EXT_DIR" target-finalize rootfs-ext2 -j"$(nproc)"
    cp -f "$BR_PHONE/images/Image" "$ROOT_DIR/images/kain-tv/aarch64/Image"
    cp -f "$BR_PHONE/images/rootfs.ext4" "$ROOT_DIR/images/kain-tv/aarch64/rootfs.ext4"

    # Restore phone rootfs variant
    export KAIN_PROFILE_VARIANT="default"
    make -C "$BR_DIR" O="$BR_PHONE" BR2_EXTERNAL="$EXT_DIR" target-finalize rootfs-ext2 -j"$(nproc)"
    cp -f "$BR_PHONE/images/rootfs.ext4" "$ROOT_DIR/images/kain-phone/rootfs.ext4"
fi

echo "[SUCCESS] TV 10-foot QEMU images staged:"
ls -lh "$ROOT_DIR/images/kain-tv/x86_64/"*
if [[ -d "$ROOT_DIR/images/kain-tv/aarch64" ]]; then
    ls -lh "$ROOT_DIR/images/kain-tv/aarch64/"*
fi
