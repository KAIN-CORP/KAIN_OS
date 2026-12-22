#!/usr/bin/env bash
set -euo pipefail

export PATH="$HOME/.cargo/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ARCH="${1:-x86_64}"
BUILD_BASE="${KAIN_BUILD_DIR:-$HOME/kain-build}"

if [[ "$ARCH" == "aarch64" ]]; then
    BR_OUT="$BUILD_BASE/br-output/phone"
    RUST_TARGET="aarch64-unknown-linux-gnu"
    CC_BIN="$BR_OUT/host/bin/aarch64-linux-gcc"
    STRIP_BIN="$BR_OUT/host/bin/aarch64-linux-strip"
    SYSROOT="$BR_OUT/host/aarch64-buildroot-linux-gnu/sysroot"
else
    BR_OUT="$BUILD_BASE/br-output/desktop"
    RUST_TARGET="x86_64-unknown-linux-gnu"
    CC_BIN="$BR_OUT/host/bin/x86_64-linux-gcc"
    STRIP_BIN="$BR_OUT/host/bin/x86_64-linux-strip"
    SYSROOT="$BR_OUT/host/x86_64-buildroot-linux-gnu/sysroot"
fi

if [[ ! -x "$CC_BIN" ]] || [[ ! -d "$SYSROOT" ]]; then
    echo "[ERROR] Missing Buildroot sysroot/compiler for $ARCH at $BR_OUT"
    exit 1
fi

export CARGO_TARGET_DIR="${CARGO_TARGET_DIR:-$BUILD_BASE/slint-target}"
export PKG_CONFIG_SYSROOT_DIR="$SYSROOT"
export PKG_CONFIG_PATH="$SYSROOT/usr/lib/pkgconfig:$SYSROOT/usr/share/pkgconfig"
export PKG_CONFIG_LIBDIR="$PKG_CONFIG_PATH"
export PKG_CONFIG_ALLOW_CROSS=1

if [[ "$ARCH" == "aarch64" ]]; then
    export CARGO_TARGET_AARCH64_UNKNOWN_LINUX_GNU_LINKER="$CC_BIN"
else
    export CARGO_TARGET_X86_64_UNKNOWN_LINUX_GNU_LINKER="$CC_BIN"
fi
export CC="$CC_BIN"
export AR="${CC_BIN%-gcc}-ar"

echo "[SLINT] Building workspace for $RUST_TARGET (sysroot=$SYSROOT)..."
cd "$SCRIPT_DIR"
cargo build --release --target "$RUST_TARGET" "${@:2}"

OUT_DIR="$SCRIPT_DIR/dist/$ARCH"
mkdir -p "$OUT_DIR"
for bin in kain-apps kain-settings kain-files; do
    SRC="$CARGO_TARGET_DIR/$RUST_TARGET/release/$bin"
    if [[ -f "$SRC" ]]; then
        cp -f "$SRC" "$OUT_DIR/$bin"
        "$STRIP_BIN" "$OUT_DIR/$bin" 2>/dev/null || true
    fi
done
ls -lh "$OUT_DIR"
