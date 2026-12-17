#!/bin/bash
# Boot the KAIN image in QEMU with the in-VM auth attack test enabled.
set -u
ROOT="D:/KAIN CORP/KAIN_OS"
VM="$ROOT/build/vm_images"
IMG="${IMG:-$VM/rootfs-auth.ext4}"
KERNEL="${KERNEL:-$VM/bzImage-auth}"
LOG="${LOG:-$ROOT/evidence/phase5b/kain_auth_serial.log}"
RUN_IMG="${RUN_IMG:-$VM/rootfs-auth-run.ext4}"
QEMU="/c/Program Files/qemu/qemu-system-x86_64.exe"

mkdir -p "$(dirname "$LOG")"
[ -f "$KERNEL" ] || { echo "missing $KERNEL"; exit 1; }
[ -f "$IMG" ] || { echo "missing $IMG"; exit 1; }
cp -f "$IMG" "$RUN_IMG"

timeout 300 "$QEMU" \
  -m 2048 -smp 2 -machine q35 \
  -kernel "$KERNEL" \
  -drive file="$RUN_IMG",format=raw,if=virtio \
  -append "console=ttyS0 root=/dev/vda rw kain.selftest=1" \
  -display none -monitor none -no-reboot -serial "file:$LOG" \
  >/dev/null 2>&1
rc=$?
echo "QEMU exit=$rc log=$LOG"
grep -aE "KAIN-AUTHTEST|kain-authd|kain-authd-dbus|kain-init" "$LOG" | tail -60
