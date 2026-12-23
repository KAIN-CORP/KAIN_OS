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
BUILD_JOBS="${KAIN_BUILD_JOBS:-4}"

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

mkdir -p "$BUILD_BASE" "$BR_OUT" "$EXT_DIR/configs" "$EXT_DIR/board" "$EXT_DIR/packages" "$BUILD_BASE/kernel/configs" "$IMG_DIR"
export BR2_DL_DIR="$BR_DIR/dl"

# Sync external Buildroot tree
cp -f "$ROOT_DIR/kernel/configs/kain-kernel-arm64.config" "$EXT_DIR/configs/kain-kernel-arm64.config"
cp -f "$ROOT_DIR/kernel/configs/kain-kernel-arm64.config" "$BUILD_BASE/kernel/configs/kain-kernel-arm64.config"
cp -f "$ROOT_DIR/build/configs/"*_defconfig "$EXT_DIR/configs/"
cp -f "$ROOT_DIR/build/board/post-build.sh" "$EXT_DIR/board/post-build.sh"
cp -f "$ROOT_DIR/build/Config.in" "$EXT_DIR/Config.in"
cp -f "$ROOT_DIR/build/external.mk" "$EXT_DIR/external.mk"
cp -f "$ROOT_DIR/build/external.desc" "$EXT_DIR/external.desc"
rm -rf "$EXT_DIR/packages"
cp -af "$ROOT_DIR/build/packages" "$EXT_DIR/packages"
sed -i 's/\r$//' "$EXT_DIR/Config.in" "$EXT_DIR/external.mk" "$EXT_DIR/external.desc" \
    "$EXT_DIR/board/post-build.sh" "$EXT_DIR/configs/"*_defconfig \
    "$EXT_DIR/packages/"*/*.in "$EXT_DIR/packages/"*/*.mk 2>/dev/null || true
if [[ -d "$ROOT_DIR/build/rootfs-overlay" ]]; then
    rm -rf "$EXT_DIR/rootfs-overlay"
    cp -af "$ROOT_DIR/build/rootfs-overlay" "$EXT_DIR/rootfs-overlay"
fi
chmod +x "$EXT_DIR/board/post-build.sh"

export KAIN_OS_ROOT="$ROOT_DIR"
export KAIN_TARGET_ARCH="aarch64"
export KAIN_RUST_TARGET="aarch64-unknown-linux-gnu"
export KAIN_PROFILE_VARIANT="${KAIN_PROFILE_VARIANT:-default}"

echo "[1/4] Configuring Buildroot ARM64 defconfig..."
make -C "$BR_DIR" O="$BR_OUT" BR2_EXTERNAL="$EXT_DIR" \
    BR2_DEFCONFIG="$EXT_DIR/configs/kain_phone_defconfig" defconfig
sed -i "s/^BR2_JLEVEL=.*/BR2_JLEVEL=$BUILD_JOBS/" "$BR_OUT/.config"
make -C "$BR_DIR" O="$BR_OUT" BR2_EXTERNAL="$EXT_DIR" olddefconfig

if [[ ! -f "$BR_OUT/build/host-libopenssl-3.2.2/.stamp_host_installed" ]]; then
    rm -rf "$BR_OUT/build/host-libopenssl-3.2.2"
    make -C "$BR_DIR" O="$BR_OUT" BR2_EXTERNAL="$EXT_DIR" host-libopenssl -j1
fi

PKG_STAMP="$BR_OUT/.kain_pkg_flags_stamp"
CUR_PSTAMP="$(grep -E '^BR2_PACKAGE_(WEBKITGTK|ENCHANT|HUNSPELL|GSTREAMER1|GST1_|PIPEWIRE|WIREPLUMBER|QPDF|POPPLER|LIBRAW|FFMPEG|AT_SPI2_CORE|DAV1D|PYTHON3|LINUX_PAM|POLKIT)' "$BR_OUT/.config" | sort | sha256sum | cut -d' ' -f1)"
PREV_PSTAMP="$(cat "$PKG_STAMP" 2>/dev/null || true)"
if [[ "$CUR_PSTAMP" != "$PREV_PSTAMP" ]]; then
    echo "[2/4] ARM64 package flags changed; cleaning webkitgtk & enchant..."
    make -C "$BR_DIR" O="$BR_OUT" BR2_EXTERNAL="$EXT_DIR" webkitgtk-dirclean enchant-dirclean 2>/dev/null || true
fi

echo "[2/4] Building ARM64 sysroot, libraries, & kernel Image..."
make -C "$BR_DIR" O="$BR_OUT" BR2_EXTERNAL="$EXT_DIR" BR2_JLEVEL="$BUILD_JOBS" -j"$BUILD_JOBS"
echo "$CUR_PSTAMP" > "$PKG_STAMP"

BR_CC="$BR_OUT/host/bin/aarch64-linux-gcc"
BR_PKG="$BR_OUT/host/bin/pkg-config"
BR_SCAN="$BR_OUT/host/bin/wayland-scanner"

echo "[3/4] Cross-compiling native ARM64 kain-init, kain-update, daemons, compositor, kain-web, and Slint apps..."
export CARGO_TARGET_AARCH64_UNKNOWN_LINUX_GNU_LINKER="$BR_CC"
make -C "$ROOT_DIR/services/init" TARGET="aarch64-unknown-linux-gnu" all
make -C "$ROOT_DIR/services/updates" TARGET="aarch64-unknown-linux-gnu" all

for dir in services/power services/networking services/notifications services/accessibility security/permissions tools/continuum security/firewall security/boot boot/splash; do
    make -C "$ROOT_DIR/$dir" clean
    make -C "$ROOT_DIR/$dir" CC="$BR_CC" LDFLAGS="" all
done

make -C "$ROOT_DIR/security/sandbox" clean
make -C "$ROOT_DIR/security/sandbox" CC="$BR_CC" all
bash "$ROOT_DIR/apps/slint/build-target.sh" aarch64 -p kain-apps -p kain-files -p kain-settings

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
if "$BR_PKG" --exists gtk+-3.0 webkit2gtk-4.1; then
    make -C "$ROOT_DIR/apps/web" clean
    make -C "$ROOT_DIR/apps/web" CC="$BR_CC" PKG_CONFIG="$BR_PKG" all
else
    echo "[WARN] webkit2gtk-4.1 pkg-config not found in ARM64 Buildroot staging; skipping kain-web."
fi

echo "[4/4] Packaging ARM64 Image + rootfs.ext4..."
if [[ -f "$BR_OUT/images/Image" && "$ROOT_DIR/kernel/configs/kain-kernel-arm64.config" -nt "$BR_OUT/images/Image" ]]; then
    make -C "$BR_DIR" O="$BR_OUT" BR2_EXTERNAL="$EXT_DIR" BR2_JLEVEL="$BUILD_JOBS" linux-reconfigure -j"$BUILD_JOBS"
fi
make -C "$BR_DIR" O="$BR_OUT" BR2_EXTERNAL="$EXT_DIR" BR2_JLEVEL="$BUILD_JOBS" -j"$BUILD_JOBS"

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

copy_verified "$BR_OUT/images/Image" "$IMG_DIR/Image"
copy_verified "$BR_OUT/images/rootfs.ext4" "$IMG_DIR/rootfs.ext4"
/sbin/e2fsck -fn "$IMG_DIR/rootfs.ext4" >/dev/null

echo "[SUCCESS] ARM64 phone images staged:"
ls -lh "$IMG_DIR/Image" "$IMG_DIR/rootfs.ext4"
