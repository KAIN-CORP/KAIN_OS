#!/bin/bash
# Build the KAIN_OS x86_64 image from the tree in this repository.
# The repo's build/ directory is the BR2_EXTERNAL tree, so no manual sync and
# no post-build image patching are needed.
set -euo pipefail

BR=${BR:-$HOME/kain-build/buildroot-2024.02.5}
OUT=${OUT:-$HOME/kain-build/br-output/desktop}
KAIN_OS_ROOT=${KAIN_OS_ROOT:-"$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"}
# Cap default parallelism: webkitgtk C++ units need ~2 GB each and a 16-way
# build exhausts a 16 GB machine (cc1plus killed).
NCPU=$(nproc)
[ "$NCPU" -gt 6 ] && NCPU=6
JOBS=${JOBS:-$NCPU}

# Buildroot rejects a PATH entry with a space, tab or newline (WSL adds the
# Windows PATH, which has them). Keep only clean entries.
CLEAN_PATH=""
while IFS= read -r p; do
    case "$p" in
        ""|*[[:space:]]*) continue ;;
    esac
    CLEAN_PATH="${CLEAN_PATH:+$CLEAN_PATH:}$p"
done < <(printf '%s\n' "${PATH//:/$'\n'}")
export PATH="$CLEAN_PATH"

if [ "${1:-}" = "--clean" ]; then
    echo "[KAIN] Removing $OUT for a clean build"
    rm -rf "$OUT"
fi

[ -d "$BR" ] || { echo "[KAIN] Buildroot not found at $BR"; exit 1; }
[ -f "$KAIN_OS_ROOT/build/external.desc" ] || { echo "[KAIN] $KAIN_OS_ROOT/build is not an external tree"; exit 1; }

# Buildroot's make cannot handle spaces in BR2_EXTERNAL. When the repo path has
# a space, use a space-free symlink to it instead.
EXT="$KAIN_OS_ROOT/build"
case "$EXT" in
    *" "*)
        LINK="${KAIN_EXT_LINK:-$HOME/.kain-os-external}"
        ln -sfn "$EXT" "$LINK"
        echo "[KAIN] Path has spaces; using symlink $LINK -> $EXT"
        EXT="$LINK"
        ;;
esac

echo "[KAIN] External tree: $EXT"
make -C "$BR" O="$OUT" BR2_EXTERNAL="$EXT" kain_desktop_defconfig
make -C "$BR" O="$OUT" -j"$JOBS"

echo "[KAIN] Images:"
ls -l "$OUT/images/bzImage" "$OUT/images/rootfs.ext2" 2>/dev/null || ls -l "$OUT/images/"
