#!/bin/sh
# KAIN in-VM auth proof init (runs as PID 1 in QEMU; evidence to ttyS0).
mount -t proc proc /proc 2>/dev/null
mount -t sysfs sys /sys 2>/dev/null
mount -t devtmpfs dev /dev 2>/dev/null
export PATH=/usr/bin:/bin:/usr/sbin:/sbin
echo "=== KAIN AUTH PROOF INIT (boot_id=$(cat /proc/sys/kernel/random/boot_id 2>/dev/null)) ==="
echo "=== uid=$(id -u) user=$(id -un 2>/dev/null) kernel=$(uname -r) ==="
/usr/bin/kain-auth-proof
RC=$?
echo "=== KAIN AUTH PROOF EXIT rc=$RC ==="
poweroff -f 2>/dev/null
