#!/bin/bash
set -u
CC=/home/kavin/kain-build/br-output/desktop/host/bin/x86_64-linux-gcc
S=/home/kavin/kain-build/br-output/desktop/host/x86_64-buildroot-linux-gnu/sysroot
T=/home/kavin/kain-build/br-output/desktop/target
SRC="/mnt/d/KAIN CORP/KAIN_OS/services/auth"

echo "== pamtest =="
"$CC" -O2 -Wall -o "$T/usr/bin/kain-pamtest" "$SRC/kain-pamtest.c" \
    -I"$S/usr/include" -L"$S/usr/lib" -lpam
echo "pamtest rc=$?"
ls -l "$T/usr/bin/kain-pamtest" 2>&1

echo "== dbus =="
"$CC" -O2 -Wall -o "$T/usr/bin/kain-authd-dbus" "$SRC/kain-authd-dbus.c" \
    -I"$S/usr/include/dbus-1.0" -I"$S/usr/lib/dbus-1.0/include" \
    -L"$S/usr/lib" -ldbus-1
echo "dbus rc=$?"
ls -l "$T/usr/bin/kain-authd-dbus" 2>&1

if [ -x "$T/usr/bin/kain-authd-dbus" ]; then
    printf '%s\n' \
        'name = "kain-authd-dbus"' \
        'description = "KAIN_OS Authentication D-Bus front end"' \
        'exec = "/usr/bin/kain-authd-dbus"' \
        'restart = "always"' \
        'after = ["kain-authd", "kain-dbus"]' \
        > "$T/etc/kain/services/kain-authd-dbus.toml"
    echo "unit written"
fi
