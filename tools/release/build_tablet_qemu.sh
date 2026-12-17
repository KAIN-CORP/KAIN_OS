#!/usr/bin/env bash
# build_tablet_qemu.sh — Produce KAIN_OS Tablet images (aarch64 + x86_64) in images/kain-tablet/
# Reuses already-built Buildroot sysroots + kernels from br-output/phone and br-output/desktop,
# compiles arch-specific KAIN binaries with KAIN_PROFILE_VARIANT=tablet (kain-slate), and restores base images.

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

# 1. Stage Tablet ARM64 variant
BR_PHONE="$BUILD_BASE/br-output/phone"
if [[ -f "$BR_PHONE/images/Image" && -x "$BR_PHONE/host/bin/aarch64-linux-gcc" ]]; then
    echo "[TABLET 1/2] Packaging images/kain-tablet/aarch64..."
    mkdir -p "$ROOT_DIR/images/kain-tablet/aarch64"
    BR_CC="$BR_PHONE/host/bin/aarch64-linux-gcc"
    BR_PKG="$BR_PHONE/host/bin/pkg-config"
    BR_SCAN="$BR_PHONE/host/bin/wayland-scanner"
    export CARGO_TARGET_AARCH64_UNKNOWN_LINUX_GNU_LINKER="$BR_CC"
    make -C "$ROOT_DIR/services/init" TARGET="aarch64-unknown-linux-gnu" all
    make -C "$ROOT_DIR/compositor" clean && make -C "$ROOT_DIR/compositor" CC="$BR_CC" PKG_CONFIG="$BR_PKG" WAYLAND_SCANNER="$BR_SCAN" all
    make -C "$ROOT_DIR/shell/wayland" clean && make -C "$ROOT_DIR/shell/wayland" CC="$BR_CC" PKG_CONFIG="$BR_PKG" WAYLAND_SCANNER="$BR_SCAN" all
    make -C "$ROOT_DIR/apps/wayland" clean && make -C "$ROOT_DIR/apps/wayland" CC="$BR_CC" PKG_CONFIG="$BR_PKG" WAYLAND_SCANNER="$BR_SCAN" all
    for dir in services/power services/networking services/notifications services/accessibility security/permissions tools/continuum security/firewall security/boot boot/splash; do
        make -C "$ROOT_DIR/$dir" clean && make -C "$ROOT_DIR/$dir" CC="$BR_CC" LDFLAGS="" all
    done
    make -C "$ROOT_DIR/security/sandbox" clean && make -C "$ROOT_DIR/security/sandbox" CC="$BR_CC" all
    bash "$ROOT_DIR/apps/slint/build-target.sh" aarch64 -p kain-apps

    export KAIN_TARGET_ARCH="aarch64"
    export KAIN_RUST_TARGET="aarch64-unknown-linux-gnu"
    export KAIN_PROFILE_VARIANT="tablet"
    make -C "$BR_DIR" O="$BR_PHONE" BR2_EXTERNAL="$EXT_DIR" target-finalize rootfs-ext2 -j"$(nproc)"
    cp -f "$BR_PHONE/images/Image" "$ROOT_DIR/images/kain-tablet/aarch64/Image"
    cp -f "$BR_PHONE/images/rootfs.ext4" "$ROOT_DIR/images/kain-tablet/aarch64/rootfs.ext4"

    # Restore phone rootfs variant
    export KAIN_PROFILE_VARIANT="default"
    make -C "$BR_DIR" O="$BR_PHONE" BR2_EXTERNAL="$EXT_DIR" target-finalize rootfs-ext2 -j"$(nproc)"
    cp -f "$BR_PHONE/images/rootfs.ext4" "$ROOT_DIR/images/kain-phone/rootfs.ext4"
fi

# 2. Stage Tablet x86_64 variant
BR_DESK="$BUILD_BASE/br-output/desktop"
if [[ -f "$BR_DESK/images/bzImage" && -x "$BR_DESK/host/bin/x86_64-linux-gcc" ]]; then
    echo "[TABLET 2/2] Packaging images/kain-tablet/x86_64..."
    mkdir -p "$ROOT_DIR/images/kain-tablet/x86_64"
    BR_CC="$BR_DESK/host/bin/x86_64-linux-gcc"
    BR_PKG="$BR_DESK/host/bin/pkg-config"
    BR_SCAN="$BR_DESK/host/bin/wayland-scanner"
    make -C "$ROOT_DIR/services/init" all
    make -C "$ROOT_DIR/boot/splash" clean && make -C "$ROOT_DIR/boot/splash" all
    make -C "$ROOT_DIR/compositor" clean && make -C "$ROOT_DIR/compositor" CC="$BR_CC" PKG_CONFIG="$BR_PKG" WAYLAND_SCANNER="$BR_SCAN" all
    make -C "$ROOT_DIR/shell/wayland" clean && make -C "$ROOT_DIR/shell/wayland" CC="$BR_CC" PKG_CONFIG="$BR_PKG" WAYLAND_SCANNER="$BR_SCAN" all
    make -C "$ROOT_DIR/apps/wayland" clean && make -C "$ROOT_DIR/apps/wayland" CC="$BR_CC" PKG_CONFIG="$BR_PKG" WAYLAND_SCANNER="$BR_SCAN" all
    make -C "$ROOT_DIR/services/power" clean && make -C "$ROOT_DIR/services/power" all
    make -C "$ROOT_DIR/services/networking" clean && make -C "$ROOT_DIR/services/networking" all
    make -C "$ROOT_DIR/services/notifications" clean && make -C "$ROOT_DIR/services/notifications" all
    make -C "$ROOT_DIR/services/accessibility" clean && make -C "$ROOT_DIR/services/accessibility" all
    make -C "$ROOT_DIR/security/permissions" clean && make -C "$ROOT_DIR/security/permissions" all
    make -C "$ROOT_DIR/tools/continuum" clean && make -C "$ROOT_DIR/tools/continuum" all
    make -C "$ROOT_DIR/security/sandbox" clean && make -C "$ROOT_DIR/security/sandbox" CC="$BR_CC" all
    make -C "$ROOT_DIR/security/firewall" clean && make -C "$ROOT_DIR/security/firewall" CC="$BR_CC" all
    make -C "$ROOT_DIR/security/boot" clean && make -C "$ROOT_DIR/security/boot" CC="$BR_CC" all
    bash "$ROOT_DIR/apps/slint/build-target.sh" x86_64 -p kain-apps

    export KAIN_TARGET_ARCH="x86_64"
    export KAIN_RUST_TARGET="x86_64-unknown-linux-musl"
    export KAIN_PROFILE_VARIANT="tablet"
    make -C "$BR_DIR" O="$BR_DESK" BR2_EXTERNAL="$EXT_DIR" target-finalize rootfs-ext2 -j"$(nproc)"
    cp -f "$BR_DESK/images/bzImage" "$ROOT_DIR/images/kain-tablet/x86_64/bzImage"
    cp -f "$BR_DESK/images/rootfs.ext4" "$ROOT_DIR/images/kain-tablet/x86_64/rootfs.ext4"

    # Restore desktop rootfs variant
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
fi

echo "[SUCCESS] Tablet QEMU images staged:"
ls -lh "$ROOT_DIR/images/kain-tablet/aarch64/"* "$ROOT_DIR/images/kain-tablet/x86_64/"*
