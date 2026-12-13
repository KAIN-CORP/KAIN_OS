#!/bin/bash
set -e
IMG=/home/kavin/kain-build/br-output/desktop/images/rootfs.ext2
SRC="/mnt/d/KAIN CORP/KAIN_OS/services/auth"
CC=/home/kavin/kain-build/br-output/desktop/host/bin/x86_64-linux-gcc
S=/home/kavin/kain-build/br-output/desktop/host/x86_64-buildroot-linux-gnu/sysroot

"$CC" -O2 -o /tmp/kain-pamtest "$SRC/kain-pamtest.c" -I"$S/usr/include" -L"$S/usr/lib" -lpam
"$CC" -O2 -o /tmp/kain-authd-dbus "$SRC/kain-authd-dbus.c" \
    -I"$S/usr/include/dbus-1.0" -I"$S/usr/lib/dbus-1.0/include" -L"$S/usr/lib" -ldbus-1
printf '%s\n' \
    'name = "kain-authd-dbus"' \
    'description = "KAIN_OS Authentication D-Bus front end"' \
    'exec = "/usr/bin/kain-authd-dbus"' \
    'restart = "always"' \
    'after = ["kain-authd", "kain-dbus"]' > /tmp/kain-authd-dbus.toml

put() {
    src=$1; dst=$2; mode=$3
    cp -f "$src" /tmp/_kain_patch_file
    debugfs -w -R "rm $dst" "$IMG" >/dev/null 2>&1 || true
    debugfs -w -R "write /tmp/_kain_patch_file $dst" "$IMG" >/dev/null
    debugfs -w -R "sif $dst mode $mode" "$IMG" >/dev/null
    echo "patched $dst"
}

put /tmp/kain-pamtest /usr/bin/kain-pamtest 0100755
put /tmp/kain-authd-dbus /usr/bin/kain-authd-dbus 0100755
put /tmp/kain-authd-dbus.toml /etc/kain/services/kain-authd-dbus.toml 0100644
put "$SRC/kain-authctl.py" /usr/lib/kain/auth/kain-authctl.py 0100644
put "$SRC/kain-auth-selftest.sh" /usr/bin/kain-auth-selftest 0100755
echo done
