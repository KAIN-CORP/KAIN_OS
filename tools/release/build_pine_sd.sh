#!/usr/bin/env bash
# Build regular disk image files only. No mounts, loop devices or sudo.
set -euo pipefail
cd "$(dirname "$0")/../.."
export PATH=/usr/sbin:/usr/bin:/sbin:/bin
br=${KAIN_ARM_BUILD:-$HOME/kain-build/br-output/phone}
linux=$br/build/linux-6.6.37
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
out=$(mktemp -d "$PWD/dist/pine-XXXXXXXX")
echo "Output: $out"
mkdir "$work/compositor"
cp -r compositor/{Makefile,src,protocols} "$work/compositor/"
make -B -C "$work/compositor" CC="$br/host/bin/aarch64-linux-gcc" \
    PKG_CONFIG="$br/host/bin/pkg-config" WAYLAND_SCANNER="$br/host/bin/wayland-scanner"
export KAIN_COMPOSITOR="$work/compositor/kain-compositor"
export KAIN_XKB="$br/target/usr/share/X11/xkb"
if [[ ! -f "$KAIN_XKB/rules/evdev" ]]; then
    # Existing ARM build caches predate BR2_PACKAGE_XKEYBOARD_CONFIG.
    export KAIN_XKB="${br%/*}/desktop/target/usr/share/X11/xkb"
fi
test -f "$KAIN_XKB/rules/evdev"
deb=u-boot-sunxi_2025.01-3+deb13u1_arm64.deb
if [[ -n ${SUNXI_DEB:-} ]]; then
    cp "$SUNXI_DEB" "$work/loader.deb"
else
    curl -fSL "https://deb.debian.org/debian/pool/main/u/u-boot/$deb" -o "$work/loader.deb"
fi
echo "9d092a12efc2bac8502a5ee8380ab6f9afba756e47fa034636023aa54db4ca62  $work/loader.deb" | sha256sum -c -
dpkg-deb -x "$work/loader.deb" "$work/pkg"
cp "$work/pkg/usr/share/doc/u-boot-sunxi/copyright" "$out/U-Boot-copyright"
for symbol in MMC_SUNXI MMC_BLOCK EXT4_FS SUN50I_A64_CCU PINCTRL_SUN50I_A64; do
    grep -qx "CONFIG_$symbol=y" "$linux/.config"
done

# Both tablet revisions need panel modules omitted by the virt config.
for panel in panel-feixin-k101-im2ba02 panel-ilitek-ili9881c; do
    cp "$linux/drivers/gpu/drm/panel/$panel.c" "$work/"
    echo "obj-m += $panel.o" >> "$work/Makefile"
done
grep -q 'feixin,k101-im2byl02' "$work/panel-ilitek-ili9881c.c"
make -C "$linux" ARCH=arm64 CROSS_COMPILE="$br/host/bin/aarch64-linux-" M="$work" modules

build_board() {
    local board=$1 model=$2 profile=$3 source=$4 id=$5
    local tmp="$work/$model" img="$work/$model.img"
    local spl="$work/pkg/usr/lib/u-boot/$board/u-boot-sunxi-with-spl.bin"
    local boot="$tmp/tree" root="$tmp/root.ext4"
    mkdir -p "$boot/extlinux"
    cmp "$source/Image" "$br/images/Image"
    cp "$source/Image" "$boot/Image"
    cp "$linux/arch/arm64/boot/dts/allwinner/sun50i-a64-$model.dtb" "$boot/board.dtb"
    local dt="$boot/board.dtb"
    fdtget "$dt" / model
    # Keep Linux away from built-in storage on this development image.
    fdtput -t s "$dt" /soc/mmc@1c11000 status disabled
    test "$(fdtget "$dt" /soc/mmc@1c11000 status)" = disabled
    test "$(fdtget "$dt" /soc/mmc@1c0f000 status)" = okay
    cat > "$boot/extlinux/extlinux.conf" <<EOF
default kain
timeout 10
label kain
  menu label KAIN_OS $model development
  linux /Image
  fdt /board.dtb
  append root=PARTUUID=$id-02 rootwait rw console=ttyS0,115200 console=tty0 KAIN_PROFILE=$profile init=/sbin/kain-pine
EOF
    mke2fs -q -t ext2 -L KAINBOOT -d "$boot" -F "$tmp/boot.ext2" 64M
    cp "$source/rootfs.ext4" "$root"
    bash tools/release/stage_mobile_shell.sh "$root"
    cat > "$tmp/init" <<'EOF'
#!/bin/sh
export PATH=/sbin:/bin:/usr/sbin:/usr/bin
mount -t proc proc /proc
mount -t sysfs sysfs /sys
if [ -f /sbin/feixin.ko ]; then
    insmod /sbin/feixin.ko || echo "KAIN panel driver failed" >/dev/console
else
    modprobe panel-sitronix-st7703
fi
for driver in pwm-sun4i pwm_bl phy-sun6i-mipi-dphy sun6i_mipi_dsi sun8i-mixer sun4i-tcon sun4i-drm goodix_ts; do
    modprobe "$driver" || echo "KAIN driver unavailable: $driver" >/dev/console
done
echo "KAIN mobile init: $KAIN_PROFILE" >/dev/ttyS0
umount /sys
umount /proc
exec /sbin/kain-init
EOF
    chmod 755 "$tmp/init"
    debugfs -w -R "write $tmp/init /sbin/kain-pine" "$root"
    debugfs -R "cat /sbin/kain-pine" "$root" | cmp - "$tmp/init"
    if [[ $board == pinetab ]]; then
        local panel=panel-feixin-k101-im2ba02
        if [[ $model == pinetab-early-adopter ]]; then
            panel=panel-ilitek-ili9881c
        fi
        debugfs -w -R "write $work/$panel.ko /sbin/feixin.ko" "$root"
        debugfs -R "cat /sbin/feixin.ko" "$root" | cmp - "$work/$panel.ko"
    fi
    debugfs -w -R "symlink /bin/udevadm /sbin/udevadm" "$root"
    debugfs -R "stat /bin/udevadm" "$root" | grep /sbin/udevadm
    e2fsck -fn "$root"
    e2fsck -fn "$tmp/boot.ext2"
    # MBR, 8 MiB bootloader reservation, 64 MiB boot, then the guest root.
    test "$(stat -c%s "$spl")" -le $((8*1024*1024-8192))
    truncate -s $((72*1024*1024+$(stat -c%s "$root"))) "$img"
    sfdisk "$img" <<EOF
label: dos
label-id: 0x$id
start=16384, size=131072, type=83, bootable
start=147456, type=83
EOF
    dd if="$spl" of="$img" bs=8192 seek=1 conv=notrunc status=none
    dd if="$tmp/boot.ext2" of="$img" bs=1M seek=8 conv=notrunc status=none
    dd if="$root" of="$img" bs=1M seek=72 conv=notrunc status=none
    sfdisk --verify "$img"
    cmp -n "$(stat -c%s "$spl")" "$spl" "$img" 0 8192
    cmp -n 67108864 "$tmp/boot.ext2" "$img" 0 8388608
    cmp "$root" "$img" 0 75497472
    (cd "$work" && sha256sum "$model.img" >> "$out/SHA256SUMS")
    cp "$img" "$out/"
}
if [[ ${1:-all} == all ]]; then
    build_board pinephone pinephone-1.2 phone images/kain-phone 4b504831
    build_board pinetab pinetab tablet images/kain-tablet/aarch64 4b544231
elif [[ $1 != pinetab-early-adopter ]]; then
    echo "Expected all or pinetab-early-adopter" >&2
    exit 2
fi
build_board pinetab pinetab-early-adopter tablet images/kain-tablet/aarch64 4b544232
(cd "$out" && sha256sum -c SHA256SUMS)
echo "Development images only. Physical boot has not been verified."
