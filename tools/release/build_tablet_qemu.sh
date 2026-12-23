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
BUILD_JOBS="${KAIN_BUILD_JOBS:-4}"

export KAIN_OS_ROOT="$ROOT_DIR"

sed -i 's/\r$//' "$ROOT_DIR/build/board/post-build.sh"
chmod +x "$ROOT_DIR/build/board/post-build.sh"
mkdir -p "$EXT_DIR/configs" "$EXT_DIR/board" "$EXT_DIR/packages"
cp -f "$ROOT_DIR/build/board/post-build.sh" "$EXT_DIR/board/post-build.sh"
cp -f "$ROOT_DIR/build/Config.in" "$EXT_DIR/Config.in"
cp -f "$ROOT_DIR/build/external.mk" "$EXT_DIR/external.mk"
cp -f "$ROOT_DIR/build/external.desc" "$EXT_DIR/external.desc"
rm -rf "$EXT_DIR/packages"
cp -af "$ROOT_DIR/build/packages" "$EXT_DIR/packages"
cp -f "$ROOT_DIR/build/configs/"*_defconfig "$EXT_DIR/configs/"
sed -i 's/\r$//' "$EXT_DIR/Config.in" "$EXT_DIR/external.mk" "$EXT_DIR/external.desc" \
    "$EXT_DIR/board/post-build.sh" "$EXT_DIR/configs/"*_defconfig \
    "$EXT_DIR/packages/"*/*.in "$EXT_DIR/packages/"*/*.mk 2>/dev/null || true
chmod +x "$EXT_DIR/board/post-build.sh"
if [[ -d "$ROOT_DIR/build/rootfs-overlay" ]]; then
    rm -rf "$EXT_DIR/rootfs-overlay"
    cp -af "$ROOT_DIR/build/rootfs-overlay" "$EXT_DIR/rootfs-overlay"
fi
export KAIN_FW_EXTRA_DIR="${KAIN_FW_EXTRA_DIR:-$BUILD_BASE/fw-extra}"
export KAIN_FONTS_DIR="${KAIN_FONTS_DIR:-$BUILD_BASE/fonts}"

copy_verified() {
    local src="$1"
    local dst="$2"
    local tmp="${dst}.tmp.$$"
    local src_size dst_size src_sha dst_sha
    if [[ ! -s "$src" ]]; then
        echo "[ERROR] Source artifact missing or empty: $src" >&2
        exit 1
    fi
    cp -f "$src" "$tmp"
    mv -f "$tmp" "$dst"
    src_size="$(stat -c%s "$src")"
    dst_size="$(stat -c%s "$dst")"
    if [[ "$src_size" -ne "$dst_size" ]]; then
        echo "[ERROR] Byte-size mismatch copying $src ($src_size) -> $dst ($dst_size)" >&2
        exit 1
    fi
    src_sha="$(sha256sum "$src" | cut -d' ' -f1)"
    dst_sha="$(sha256sum "$dst" | cut -d' ' -f1)"
    if [[ "$src_sha" != "$dst_sha" ]]; then
        echo "[ERROR] SHA256 mismatch copying $src ($src_sha) -> $dst ($dst_sha)" >&2
        exit 1
    fi
    echo "[VERIFIED] $(basename "$dst"): ${dst_size} bytes (sha256=${dst_sha:0:12}...)"
}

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
    make -C "$ROOT_DIR/services/updates" TARGET="aarch64-unknown-linux-gnu" all
    make -C "$ROOT_DIR/compositor" clean && make -C "$ROOT_DIR/compositor" CC="$BR_CC" PKG_CONFIG="$BR_PKG" WAYLAND_SCANNER="$BR_SCAN" all
    make -C "$ROOT_DIR/shell/wayland" clean && make -C "$ROOT_DIR/shell/wayland" CC="$BR_CC" PKG_CONFIG="$BR_PKG" WAYLAND_SCANNER="$BR_SCAN" all
    make -C "$ROOT_DIR/apps/wayland" clean && make -C "$ROOT_DIR/apps/wayland" CC="$BR_CC" PKG_CONFIG="$BR_PKG" WAYLAND_SCANNER="$BR_SCAN" all
    if "$BR_PKG" --exists gtk+-3.0 webkit2gtk-4.1; then
        make -C "$ROOT_DIR/apps/web" clean && make -C "$ROOT_DIR/apps/web" CC="$BR_CC" PKG_CONFIG="$BR_PKG" all
    fi
    for dir in services/power services/networking services/notifications services/accessibility security/permissions tools/continuum security/firewall security/boot boot/splash; do
        make -C "$ROOT_DIR/$dir" clean && make -C "$ROOT_DIR/$dir" CC="$BR_CC" LDFLAGS="" all
    done
    make -C "$ROOT_DIR/security/sandbox" clean && make -C "$ROOT_DIR/security/sandbox" CC="$BR_CC" all
    bash "$ROOT_DIR/apps/slint/build-target.sh" aarch64 -p kain-apps -p kain-files -p kain-settings

    export KAIN_TARGET_ARCH="aarch64"
    export KAIN_RUST_TARGET="aarch64-unknown-linux-gnu"
    export KAIN_PROFILE_VARIANT="tablet"
    make -C "$BR_DIR" O="$BR_PHONE" BR2_EXTERNAL="$EXT_DIR" BR2_JLEVEL="$BUILD_JOBS" target-finalize rootfs-ext2 -j"$BUILD_JOBS"
    copy_verified "$BR_PHONE/images/Image" "$ROOT_DIR/images/kain-tablet/aarch64/Image"
    copy_verified "$BR_PHONE/images/rootfs.ext4" "$ROOT_DIR/images/kain-tablet/aarch64/rootfs.ext4"
    /sbin/e2fsck -fn "$ROOT_DIR/images/kain-tablet/aarch64/rootfs.ext4" >/dev/null

    # Restore phone rootfs variant
    export KAIN_PROFILE_VARIANT="default"
    make -C "$BR_DIR" O="$BR_PHONE" BR2_EXTERNAL="$EXT_DIR" BR2_JLEVEL="$BUILD_JOBS" target-finalize rootfs-ext2 -j"$BUILD_JOBS"
    copy_verified "$BR_PHONE/images/rootfs.ext4" "$ROOT_DIR/images/kain-phone/rootfs.ext4"
    /sbin/e2fsck -fn "$ROOT_DIR/images/kain-phone/rootfs.ext4" >/dev/null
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
    make -C "$ROOT_DIR/services/updates" all
    make -C "$ROOT_DIR/boot/splash" clean && make -C "$ROOT_DIR/boot/splash" all
    make -C "$ROOT_DIR/compositor" clean && make -C "$ROOT_DIR/compositor" CC="$BR_CC" PKG_CONFIG="$BR_PKG" WAYLAND_SCANNER="$BR_SCAN" all
    make -C "$ROOT_DIR/shell/wayland" clean && make -C "$ROOT_DIR/shell/wayland" CC="$BR_CC" PKG_CONFIG="$BR_PKG" WAYLAND_SCANNER="$BR_SCAN" all
    make -C "$ROOT_DIR/apps/wayland" clean && make -C "$ROOT_DIR/apps/wayland" CC="$BR_CC" PKG_CONFIG="$BR_PKG" WAYLAND_SCANNER="$BR_SCAN" all
    if "$BR_PKG" --exists gtk+-3.0 webkit2gtk-4.1; then
        make -C "$ROOT_DIR/apps/web" clean && make -C "$ROOT_DIR/apps/web" CC="$BR_CC" PKG_CONFIG="$BR_PKG" all
    fi
    make -C "$ROOT_DIR/services/power" clean && make -C "$ROOT_DIR/services/power" all
    make -C "$ROOT_DIR/services/networking" clean && make -C "$ROOT_DIR/services/networking" all
    make -C "$ROOT_DIR/services/notifications" clean && make -C "$ROOT_DIR/services/notifications" all
    make -C "$ROOT_DIR/services/accessibility" clean && make -C "$ROOT_DIR/services/accessibility" all
    make -C "$ROOT_DIR/security/permissions" clean && make -C "$ROOT_DIR/security/permissions" all
    make -C "$ROOT_DIR/tools/continuum" clean && make -C "$ROOT_DIR/tools/continuum" all
    make -C "$ROOT_DIR/security/sandbox" clean && make -C "$ROOT_DIR/security/sandbox" CC="$BR_CC" all
    make -C "$ROOT_DIR/security/firewall" clean && make -C "$ROOT_DIR/security/firewall" CC="$BR_CC" all
    make -C "$ROOT_DIR/security/boot" clean && make -C "$ROOT_DIR/security/boot" CC="$BR_CC" all
    bash "$ROOT_DIR/apps/slint/build-target.sh" x86_64 -p kain-apps -p kain-files -p kain-settings

    export KAIN_TARGET_ARCH="x86_64"
    export KAIN_RUST_TARGET="x86_64-unknown-linux-musl"
    export KAIN_PROFILE_VARIANT="tablet"
    make -C "$BR_DIR" O="$BR_DESK" BR2_EXTERNAL="$EXT_DIR" BR2_JLEVEL="$BUILD_JOBS" target-finalize rootfs-ext2 -j"$BUILD_JOBS"
    copy_verified "$BR_DESK/images/bzImage" "$ROOT_DIR/images/kain-tablet/x86_64/bzImage"
    copy_verified "$BR_DESK/images/rootfs.ext4" "$ROOT_DIR/images/kain-tablet/x86_64/rootfs.ext4"
    /sbin/e2fsck -fn "$ROOT_DIR/images/kain-tablet/x86_64/rootfs.ext4" >/dev/null

    # Restore desktop rootfs variant
    export KAIN_PROFILE_VARIANT="default"
    make -C "$BR_DIR" O="$BR_DESK" BR2_EXTERNAL="$EXT_DIR" BR2_JLEVEL="$BUILD_JOBS" target-finalize rootfs-ext2 -j"$BUILD_JOBS"
    copy_verified "$BR_DESK/images/rootfs.ext4" "$ROOT_DIR/images/kain-desktop/rootfs.ext4"
    /sbin/e2label "$ROOT_DIR/images/kain-desktop/rootfs.ext4" "KAIN_LIVE_ROOT" 2>/dev/null || e2label "$ROOT_DIR/images/kain-desktop/rootfs.ext4" "KAIN_LIVE_ROOT" 2>/dev/null || true
    /sbin/e2fsck -fn "$ROOT_DIR/images/kain-desktop/rootfs.ext4" >/dev/null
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
