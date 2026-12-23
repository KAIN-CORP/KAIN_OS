#!/usr/bin/env bash
# KAIN_OS Buildroot Downloade
# Downloads and prepares Buildroot for the KAIN_OS build system.
# Run from the repo root via `make buildroot-download`

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/../.." && pwd)"
BUILD_DIR="$ROOT_DIR/build"
BR_DIR="$BUILD_DIR/buildroot"
BR_VERSION="2024.02.5"
BR_URL="https://buildroot.org/downloads/buildroot-${BR_VERSION}.tar.gz"
BR_SHA256="4d1b53037b30476ab11d7606ecbdba05b13f70c9eaa19c438e89b251672f406a"

echo "============================================"
echo "  KAIN_OS: Buildroot ${BR_VERSION} setup"
echo "============================================"

if [ -f "$BR_DIR/Makefile" ]; then
    echo "[BR] Buildroot directory already exists at: $BR_DIR"
    if [ -f "${KAIN_BUILD_DIR:-$HOME/kain-build}/buildroot-${BR_VERSION}.tar.gz" ]; then
        echo "${BR_SHA256}  ${KAIN_BUILD_DIR:-$HOME/kain-build}/buildroot-${BR_VERSION}.tar.gz" | sha256sum -c -
    fi
    echo "[BR] Skipping download. Run 'rm -rf $BR_DIR' to force re-download."
    exit 0
fi

echo "[BR] Downloading Buildroot ${BR_VERSION}..."
mkdir -p "$BUILD_DIR"
TMP_TAR="/tmp/buildroot-${BR_VERSION}.tar.gz"

if [ -f "${KAIN_BUILD_DIR:-$HOME/kain-build}/buildroot-${BR_VERSION}.tar.gz" ]; then
    cp -f "${KAIN_BUILD_DIR:-$HOME/kain-build}/buildroot-${BR_VERSION}.tar.gz" "$TMP_TAR"
elif ! curl -L --progress-bar -o "$TMP_TAR" "$BR_URL"; then
    echo "[BR] curl failed. Trying wget..."
    wget -q --show-progress -O "$TMP_TAR" "$BR_URL" || {
        echo "[BR] ERROR: Could not download Buildroot. Check network connectivity."
        exit 1
    }
fi

echo "[BR] Verifying SHA-256 (${BR_SHA256})..."
echo "${BR_SHA256}  ${TMP_TAR}" | sha256sum -c -

echo "[BR] Extracting..."
tar -xf "$TMP_TAR" -C "$BUILD_DIR"
mv "$BUILD_DIR/buildroot-${BR_VERSION}" "$BR_DIR"
rm -f "$TMP_TAR"

echo "[BR] Applying KAIN_OS Buildroot overlays..."
# Copy our custom package definitions into Buildroot
cp -r "$ROOT_DIR/build/buildroot/package" "$BR_DIR/" 2>/dev/null || true
cp -r "$ROOT_DIR/build/buildroot/configs" "$BR_DIR/configs/kain/" 2>/dev/null || true
cp -r "$ROOT_DIR/build/buildroot/board" "$BR_DIR/board/kain/" 2>/dev/null || true

echo "[BR] Buildroot ready at: $BR_DIR"
