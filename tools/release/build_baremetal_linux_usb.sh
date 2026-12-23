#!/usr/bin/env bash
# build_baremetal_linux_usb.sh — Compile Linux 6.12 LTS kernel (bzImage + rootfs.ext4) via Buildroot,
# build initramfs (live_init + overlayfs), kain-init + C daemons + Wayland compositor/shell/apps,
# overlay Lenovo 83KF hardware firmware (BE200 / i915-xe / IBT / SOF), and produce:
#   - images/kain-desktop/kain-os-x86_64-live.img  (GPT + FAT32 ESP + ext4 KAIN_LIVE_ROOT)
#   - images/kain-desktop/kain-os-x86_64-live.iso  (Hybrid UEFI ISO9660 + zstd squashfs)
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
FW_EXTRA="$BUILD_BASE/fw-extra"
IMG_DIR="$ROOT_DIR/images/kain-desktop"
BUILD_JOBS="${KAIN_BUILD_JOBS:-4}"
if [[ ! "$BUILD_JOBS" =~ ^[1-9][0-9]*$ ]]; then
    echo "[ERROR] KAIN_BUILD_JOBS must be a positive integer (got: $BUILD_JOBS)." >&2
    exit 2
fi
PENDRIVE_DIR="$ROOT_DIR/dist/pendrive/laptop_pendrive"

echo "============================================================"
echo "  KAIN_OS Bare-Metal Linux 6.12 LTS & UEFI Live Builder"
echo "============================================================"

if [[ "$(uname -s)" != "Linux" ]]; then
    echo "[ERROR] This script must run under Linux or WSL2 Ubuntu."
    exit 1
fi

# Ensure LF line endings on scripts & configs synced from Windows
sed -i 's/\r$//' "$ROOT_DIR/build/board/post-build.sh" \
    "$ROOT_DIR/build/configs/kain_desktop_defconfig" \
    "$ROOT_DIR/kernel/configs/kain-kernel.config" \
    "$ROOT_DIR/boot/initramfs/live_init.c" \
    "$ROOT_DIR/boot/initramfs/Makefile" \
    "$ROOT_DIR/services/power/power_daemon.c" \
    "$ROOT_DIR/services/init/units/"*.toml 2>/dev/null || true
chmod +x "$ROOT_DIR/build/board/post-build.sh"

# 1. Build native Linux PID 1 (kain-init), A/B updater, C system daemons, and live initramfs PID 1
echo "[1/7] Building kain-init, kain-update, C daemons, and live_init initramfs..."
make -C "$ROOT_DIR/services/init" all
make -C "$ROOT_DIR/services/updates" all
make -C "$ROOT_DIR/services/power" clean
make -C "$ROOT_DIR/services/power" all
make -C "$ROOT_DIR/services/networking" clean
make -C "$ROOT_DIR/services/networking" all
make -C "$ROOT_DIR/services/notifications" clean
make -C "$ROOT_DIR/services/notifications" all
make -C "$ROOT_DIR/services/accessibility" clean
make -C "$ROOT_DIR/services/accessibility" all
make -C "$ROOT_DIR/security/permissions" clean
make -C "$ROOT_DIR/security/permissions" all
make -C "$ROOT_DIR/tools/continuum" clean
make -C "$ROOT_DIR/tools/continuum" all
make -C "$ROOT_DIR/boot/splash" clean
make -C "$ROOT_DIR/boot/splash" all
make -C "$ROOT_DIR/boot/initramfs" clean
make -C "$ROOT_DIR/boot/initramfs" all

# Pack minimal initramfs.cpio.gz
mkdir -p "$IMG_DIR"
INITRAMFS_STAGE="$BUILD_BASE/initramfs-stage"
rm -rf "$INITRAMFS_STAGE"
mkdir -p "$INITRAMFS_STAGE"/{dev,proc,sys,mnt/ro,mnt/rw,mnt/iso,newroot}
install -m 0755 "$ROOT_DIR/boot/initramfs/init" "$INITRAMFS_STAGE/init"
(cd "$INITRAMFS_STAGE" && find . -print0 | cpio --null -ov --format=newc 2>/dev/null | gzip -9 > "$IMG_DIR/initramfs.cpio.gz")
echo "[OK] Packed initramfs: $(du -h "$IMG_DIR/initramfs.cpio.gz" | cut -f1)"

# 2. Fetch/cache upstream Lenovo 83KF firmware (BE200 Wi-Fi 7, IBT BT, i915 MTL/ARL, Xe, SOF audio)
echo "[2/7] Staging upstream Lenovo 83KF firmware cache in $FW_EXTRA..."
mkdir -p "$FW_EXTRA/intel/iwlwifi" "$FW_EXTRA/i915" "$FW_EXTRA/xe"
FW_BASE_URL="https://git.kernel.org/pub/scm/linux/kernel/git/firmware/linux-firmware.git/plain"
fetch_fw() {
    local rel="$1"
    local dst="$FW_EXTRA/$rel"
    mkdir -p "$(dirname "$dst")"
    if [[ ! -s "$dst" ]]; then
        curl -fsSL --retry 2 --max-time 25 -o "$dst.tmp" "${FW_BASE_URL}/${rel}" && mv -f "$dst.tmp" "$dst" || rm -f "$dst.tmp"
    fi
}
for f in \
    intel/iwlwifi/iwlwifi-gl-c0-fm-c0-92.ucode intel/iwlwifi/iwlwifi-gl-c0-fm-c0-94.ucode \
    intel/iwlwifi/iwlwifi-gl-c0-fm-c0-96.ucode intel/iwlwifi/iwlwifi-gl-c0-fm-c0-97.ucode \
    intel/iwlwifi/iwlwifi-gl-c0-fm-c0-98.ucode intel/iwlwifi/iwlwifi-gl-c0-fm-c0-100.ucode \
    intel/iwlwifi/iwlwifi-gl-c0-fm-c0.pnvm \
    intel/ibt-0190-0291-pci.sfi intel/ibt-0190-0291-pci.ddc intel/ibt-0190-0291-iml.sfi \
    intel/ibt-0190-0291-usb.sfi intel/ibt-0190-0291-usb.ddc \
    intel/ibt-0040-0041.sfi intel/ibt-0040-0041.ddc \
    i915/mtl_dmc.bin i915/mtl_dmc_ver2_10.bin i915/mtl_guc_70.bin i915/mtl_huc_gsc.bin i915/mtl_gsc_1.bin \
    xe/lnl_guc_70.bin xe/lnl_gsc_1.bin xe/bmg_guc_70.bin
do
    fetch_fw "$f"
done
# Kernel iwlwifi searches root /lib/firmware/iwlwifi-gl-* directly (upstream symlinks to intel/iwlwifi/)
for f in "$FW_EXTRA"/intel/iwlwifi/iwlwifi-gl-*; do
    [[ -s "$f" ]] && cp -af "$f" "$FW_EXTRA/$(basename "$f")" || true
done

if [[ ! -d "$FW_EXTRA/intel/sof" ]]; then
    SOF_TAR="$BUILD_BASE/sof-bin-2026.09.2.tar.gz"
    if [[ ! -s "$SOF_TAR" ]]; then
        curl -fsSL --retry 2 --max-time 60 -o "$SOF_TAR.tmp" \
            "https://github.com/thesofproject/sof-bin/releases/download/v2026.09.2/sof-bin-2026.09.2.tar.gz" \
            && mv -f "$SOF_TAR.tmp" "$SOF_TAR" || rm -f "$SOF_TAR.tmp"
    fi
    if [[ -s "$SOF_TAR" ]]; then
        SOF_TMP="$BUILD_BASE/sof-extract"
        rm -rf "$SOF_TMP" && mkdir -p "$SOF_TMP"
        tar -xzf "$SOF_TAR" -C "$SOF_TMP" --strip-components=1
        mkdir -p "$FW_EXTRA/intel"
        for sub in sof sof-tplg sof-ipc4 sof-ipc4-tplg; do
            if [[ -d "$SOF_TMP/$sub" ]]; then
                cp -af "$SOF_TMP/$sub" "$FW_EXTRA/intel/$sub"
            fi
        done
        rm -rf "$SOF_TMP"
    fi
fi
export KAIN_FW_EXTRA_DIR="$FW_EXTRA"

# 3. Ensure Buildroot tarball is extracted on Linux ext4
echo "[3/7] Preparing Buildroot ${BR_VERSION} in $BR_DIR..."
mkdir -p "$BUILD_BASE" "$BR_OUT" "$EXT_DIR/configs" "$EXT_DIR/board" "$BUILD_BASE/kernel/configs"
if [[ ! -f "$BR_DIR/Makefile" ]]; then
    TAR_PATH="$BUILD_BASE/buildroot-${BR_VERSION}.tar.gz"
    curl -C - -fSL --retry 3 -o "$TAR_PATH" "https://buildroot.org/downloads/buildroot-${BR_VERSION}.tar.gz"
    tar -xf "$TAR_PATH" -C "$BUILD_BASE"
fi

# 4. Stage BR2_EXTERNAL tree and configure Buildroot
mkdir -p "$EXT_DIR/configs" "$EXT_DIR/board" "$EXT_DIR/packages"
cp -f "$ROOT_DIR/kernel/configs/kain-kernel.config" "$EXT_DIR/configs/kain-kernel.config"
cp -f "$ROOT_DIR/kernel/configs/kain-kernel.config" "$BUILD_BASE/kernel/configs/kain-kernel.config"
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

echo "[4/7] Configuring Buildroot defconfig..."
export KAIN_OS_ROOT="$ROOT_DIR"
make -C "$BR_DIR" O="$BR_OUT" BR2_EXTERNAL="$EXT_DIR" \
    BR2_DEFCONFIG="$EXT_DIR/configs/kain_desktop_defconfig" defconfig
# Keep memory-heavy CMake packages such as WebKitGTK within a predictable
# per-package job limit. The outer make job count alone does not control Ninja.
sed -i "s/^BR2_JLEVEL=.*/BR2_JLEVEL=$BUILD_JOBS/" "$BR_OUT/.config"
make -C "$BR_DIR" O="$BR_OUT" BR2_EXTERNAL="$EXT_DIR" olddefconfig

if [[ "${CONFIG_ONLY:-0}" == "1" ]]; then
    echo "[CONFIG-ONLY] Defconfig complete at $BR_OUT/.config"
    exit 0
fi

echo "[5/7] Compiling Linux 6.12.121 + Buildroot packages + Wayland userspace..."
if [[ ! -f "$BR_OUT/build/host-libopenssl-3.2.2/.stamp_host_installed" ]]; then
    rm -rf "$BR_OUT/build/host-libopenssl-3.2.2"
    make -C "$BR_DIR" O="$BR_OUT" BR2_EXTERNAL="$EXT_DIR" host-libopenssl -j1
fi

KERNEL_STAMP="$BR_OUT/.kain_kernel_stamp"
CUR_KSTAMP="$(sha256sum "$ROOT_DIR/kernel/configs/kain-kernel.config" | sha256sum | cut -d' ' -f1)"
PREV_KSTAMP="$(cat "$KERNEL_STAMP" 2>/dev/null || true)"
if [[ "${KAIN_FORCE_KERNEL_REBUILD:-0}" == "1" ]] || [[ -f "$BR_OUT/images/bzImage" && "$CUR_KSTAMP" != "$PREV_KSTAMP" ]]; then
    echo "[5a/7] Kernel/defconfig updated; syncing Buildroot linux target..."
    rm -rf "$BR_OUT/build/linux-6.12."* 2>/dev/null || true
    make -C "$BR_DIR" O="$BR_OUT" BR2_EXTERNAL="$EXT_DIR" BR2_JLEVEL="$BUILD_JOBS" linux-reconfigure -j"$BUILD_JOBS" || true
fi

PKG_STAMP="$BR_OUT/.kain_pkg_flags_stamp"
CUR_PSTAMP="$(grep -E '^BR2_PACKAGE_(WEBKITGTK|ENCHANT|HUNSPELL|GSTREAMER1|GST1_|PIPEWIRE|WIREPLUMBER|QPDF|POPPLER|LIBRAW|FFMPEG|AT_SPI2_CORE|LIBVA|DAV1D|PYTHON3|LINUX_PAM|POLKIT)' "$BR_OUT/.config" | sort | sha256sum | cut -d' ' -f1)"
PREV_PSTAMP="$(cat "$PKG_STAMP" 2>/dev/null || true)"
if [[ "$CUR_PSTAMP" != "$PREV_PSTAMP" ]]; then
    echo "[5/7] Buildroot package flags changed; cleaning webkitgtk & enchant..."
    make -C "$BR_DIR" O="$BR_OUT" BR2_EXTERNAL="$EXT_DIR" webkitgtk-dirclean enchant-dirclean 2>/dev/null || true
fi

echo "[5/7] Compiling Buildroot target libraries (incl. GTK3 Wayland + WebKitGTK 2.44 + GStreamer + PipeWire + hunspell)..."
make -C "$BR_DIR" O="$BR_OUT" BR2_EXTERNAL="$EXT_DIR" BR2_JLEVEL="$BUILD_JOBS" -j"$BUILD_JOBS"
echo "$CUR_PSTAMP" > "$PKG_STAMP"

if [[ -x "$BR_OUT/host/bin/x86_64-linux-gcc" && -d "$BR_OUT/host/x86_64-buildroot-linux-gnu/sysroot" ]]; then
    echo "[5b/7] Building kain-compositor, kain-shell, apps (incl. kain-web, kain-files), and security binaries against Buildroot sysroot..."
    BR_CC="$BR_OUT/host/bin/x86_64-linux-gcc"
    BR_PKG="$BR_OUT/host/bin/pkg-config"
    BR_SCAN="$BR_OUT/host/bin/wayland-scanner"
    cp -f "$BR_OUT/host/x86_64-buildroot-linux-gnu/sysroot/usr/share/wayland-protocols/stable/xdg-shell/xdg-shell.xml" \
        "$ROOT_DIR/compositor/protocols/xdg-shell.xml" 2>/dev/null || true
    cp -f "$BR_OUT/host/x86_64-buildroot-linux-gnu/sysroot/usr/share/wayland-protocols/unstable/wlr-layer-shell-unstable-v1.xml" \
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
        echo "[WARN] webkit2gtk-4.1 pkg-config not found in Buildroot staging; skipping kain-web."
    fi
    make -C "$ROOT_DIR/security/sandbox" clean
    make -C "$ROOT_DIR/security/sandbox" CC="$BR_CC" all
    make -C "$ROOT_DIR/security/firewall" clean
    make -C "$ROOT_DIR/security/firewall" CC="$BR_CC" all
    make -C "$ROOT_DIR/security/boot" clean
    make -C "$ROOT_DIR/security/boot" CC="$BR_CC" all
    bash "$ROOT_DIR/apps/slint/build-target.sh" x86_64 -p kain-apps -p kain-files -p kain-settings
fi

make -C "$BR_DIR" O="$BR_OUT" BR2_EXTERNAL="$EXT_DIR" BR2_JLEVEL="$BUILD_JOBS" -j"$BUILD_JOBS"
echo "$CUR_KSTAMP" > "$KERNEL_STAMP"

# 6. Label ext4, build squashfs, stage GRUB2 UEFI BOOTX64.EFI
echo "[6/7] Packaging labeled rootfs.ext4, rootfs.squashfs, and UEFI GRUB2..."
cp -f "$BR_OUT/images/bzImage" "$IMG_DIR/bzImage"
cp -f "$BR_OUT/images/rootfs.ext4" "$IMG_DIR/rootfs.ext4"
/sbin/e2label "$IMG_DIR/rootfs.ext4" "KAIN_LIVE_ROOT" 2>/dev/null || e2label "$IMG_DIR/rootfs.ext4" "KAIN_LIVE_ROOT"
/sbin/resize2fs -M "$IMG_DIR/rootfs.ext4" 2>/dev/null || true
/sbin/e2fsck -fy "$IMG_DIR/rootfs.ext4" >/dev/null 2>&1 || true
/sbin/e2fsck -fn "$IMG_DIR/rootfs.ext4" >/dev/null

# SquashFS for hybrid ISO (generated by Buildroot mkusers/fakeroot)
cp -f "$BR_OUT/images/rootfs.squashfs" "$IMG_DIR/rootfs.squashfs"
python3 "$SCRIPT_DIR/check_live_accounts.py" "$IMG_DIR/rootfs.ext4" "$IMG_DIR/rootfs.squashfs"

# Stage ESP / ISO files
ESP_STAGE="$BUILD_BASE/esp-stage"
rm -rf "$ESP_STAGE"
mkdir -p "$ESP_STAGE/EFI/BOOT" "$ESP_STAGE/boot/grub"
cp -f "$IMG_DIR/bzImage" "$ESP_STAGE/boot/bzImage"
cp -f "$IMG_DIR/initramfs.cpio.gz" "$ESP_STAGE/boot/initramfs.cpio.gz"

python3 "$ROOT_DIR/boot/bootloader/desktop_grub2.py" \
    --boot-dir "$ESP_STAGE/boot" \
    --out-dir "$ESP_STAGE/boot/grub" \
    --timeout 5 --live

grub-mkstandalone \
    --format=x86_64-efi \
    --output="$ESP_STAGE/EFI/BOOT/BOOTX64.EFI" \
    --locales="" --fonts="" --themes="" \
    "boot/grub/grub.cfg=$ESP_STAGE/boot/grub/grub.cfg"

# Mirror boot files into pendrive staging for backward compatibility with existing scripts
mkdir -p "$PENDRIVE_DIR/boot" "$PENDRIVE_DIR/EFI/BOOT"
cp -f "$IMG_DIR/bzImage" "$PENDRIVE_DIR/boot/bzImage"
cp -f "$IMG_DIR/initramfs.cpio.gz" "$PENDRIVE_DIR/boot/initramfs.cpio.gz"
cp -f "$IMG_DIR/rootfs.ext4" "$PENDRIVE_DIR/boot/rootfs.ext4"
cp -f "$ESP_STAGE/EFI/BOOT/BOOTX64.EFI" "$PENDRIVE_DIR/EFI/BOOT/BOOTX64.EFI"
cp -f "$ESP_STAGE/boot/grub/grub.cfg" "$PENDRIVE_DIR/EFI/BOOT/grub.cfg"

# 7. Assemble Hybrid GPT Live USB Disk (.img) and Hybrid Live ISO (.iso) on fast Linux ext4
echo "[7/7] Building GPT Live USB .img and Hybrid Live .iso..."
LIVE_IMG="$IMG_DIR/kain-os-x86_64-live.img"
LIVE_IMG_TMP="$BUILD_BASE/kain-os-x86_64-live.img.tmp"
ESP_IMG="$BUILD_BASE/esp.fat32"
ESP_MB=160
ESP_SECTORS=$((ESP_MB * 2048))
P1_START=2048
P2_START=$((P1_START + ESP_SECTORS))
ROOTFS_BYTES=$(stat -c%s "$IMG_DIR/rootfs.ext4")
ROOTFS_SECTORS=$(((ROOTFS_BYTES + 511) / 512))
TOTAL_SECTORS=$((P2_START + ROOTFS_SECTORS + 4096))

rm -f "$LIVE_IMG_TMP" "$ESP_IMG"
truncate -s $((ESP_MB * 1024 * 1024)) "$ESP_IMG"
mkfs.vfat -F 32 -n "KAIN_EFI" "$ESP_IMG" >/dev/null
mmd -i "$ESP_IMG" ::/EFI ::/EFI/BOOT ::/boot ::/boot/grub ::/boot/grub/themes ::/boot/grub/themes/obsidian_neon
mcopy -i "$ESP_IMG" "$ESP_STAGE/EFI/BOOT/BOOTX64.EFI" ::/EFI/BOOT/BOOTX64.EFI
mcopy -i "$ESP_IMG" "$ESP_STAGE/boot/bzImage" ::/boot/bzImage
mcopy -i "$ESP_IMG" "$ESP_STAGE/boot/initramfs.cpio.gz" ::/boot/initramfs.cpio.gz
mcopy -i "$ESP_IMG" "$ESP_STAGE/boot/grub/grub.cfg" ::/boot/grub/grub.cfg
mcopy -s -i "$ESP_IMG" "$ESP_STAGE/boot/grub/themes/obsidian_neon/"* ::/boot/grub/themes/obsidian_neon/ 2>/dev/null || true

truncate -s $((TOTAL_SECTORS * 512)) "$LIVE_IMG_TMP"
sgdisk --clear \
    --new=1:${P1_START}:+${ESP_SECTORS} --typecode=1:EF00 --change-name=1:"KAIN_EFI" \
    --new=2:${P2_START}:+${ROOTFS_SECTORS} --typecode=2:8300 --change-name=2:"KAIN_LIVE_ROOT" \
    "$LIVE_IMG_TMP" >/dev/null

# P1_START (2048) = 1 MiB, P2_START (329728) = 161 MiB -> use bs=1M for fast ext4 copy
dd if="$ESP_IMG" of="$LIVE_IMG_TMP" bs=1M seek=$((P1_START / 2048)) conv=notrunc status=none
dd if="$IMG_DIR/rootfs.ext4" of="$LIVE_IMG_TMP" bs=1M seek=$((P2_START / 2048)) conv=notrunc status=none
rm -f "$ESP_IMG"
mv -f "$LIVE_IMG_TMP" "$LIVE_IMG"

# Build Hybrid ISO9660 via grub-mkrescue on ext4 then copy to IMG_DIR
ISO_STAGE="$BUILD_BASE/iso-stage"
ISO_TMP="$BUILD_BASE/kain-os-x86_64-live.iso.tmp"
rm -rf "$ISO_STAGE" "$ISO_TMP"
mkdir -p "$ISO_STAGE/boot/grub" "$ISO_STAGE/live"
cp -af "$ESP_STAGE/boot/"* "$ISO_STAGE/boot/"
cp -f "$IMG_DIR/rootfs.squashfs" "$ISO_STAGE/live/rootfs.squashfs"
grub-mkrescue -o "$ISO_TMP" "$ISO_STAGE" >/dev/null 2>&1 || grub-mkrescue -o "$ISO_TMP" "$ISO_STAGE"
mv -f "$ISO_TMP" "$IMG_DIR/kain-os-x86_64-live.iso"

(cd "$IMG_DIR" && sha256sum bzImage initramfs.cpio.gz rootfs.ext4 rootfs.squashfs kain-os-x86_64-live.img kain-os-x86_64-live.iso > SHA256SUMS)

echo "[SUCCESS] KAIN_OS Live Hardware Artifacts Ready:"
ls -lh "$IMG_DIR/bzImage" "$IMG_DIR/initramfs.cpio.gz" "$IMG_DIR/rootfs.ext4" "$IMG_DIR/rootfs.squashfs" \
       "$IMG_DIR/kain-os-x86_64-live.img" "$IMG_DIR/kain-os-x86_64-live.iso"
