#!/usr/bin/env bash
# Rebuild disposable laptop media from the existing live images for regression
# testing. Use the normal Buildroot pipeline for distribution.
set -euo pipefail
umask 077
repo=$(cd "$(dirname "$0")/../.." && pwd)
cd "$repo"
src=images/kain-desktop
base=kain-os-x86_64-live
for file in "$src/$base.img" "$src/$base.iso"; do
    [[ -f "$file" && ! -L "$file" ]] || exit 1
done
work=$(mktemp -d /tmp/kain-live.XXXXXXXX)
cleanup() {
    # xorriso restores read-only theme directories from the ISO.
    [[ "$work" == /tmp/kain-live.???????? && -d "$work" && ! -L "$work" ]] || return 1
    chmod -R u+rwX -- "$work"
    rm -rf -- "$work"
}
trap cleanup EXIT
mkdir -p dist
out=$(mktemp -d "$repo/dist/desktop-XXXXXXXX")
echo "Output: $out"
cp "$src/$base.img" "$work/$base.img"
cd "$work"
python3 - "$base.img" <<'PY'
import json, subprocess, sys
from pathlib import Path
disk = sys.argv[1]
layout = json.loads(subprocess.check_output(["sfdisk","-J",disk]))["partitiontable"]
part = layout["partitions"][1]
if layout["label"] != "gpt" or layout["sectorsize"] != 512 or part["name"] != "KAIN_LIVE_ROOT":
    raise ValueError("Unexpected live partition table")
offset, size = part["start"]*512, part["size"]*512
if offset <= 0 or size <= 0 or offset + size > Path(disk).stat().st_size:
    raise ValueError("Bad root partition bounds")
Path("offset").write_text(str(offset))
with open(disk,"rb") as source, open("rootfs.ext4","xb") as dest:
    source.seek(offset)
    while size:
        data = source.read(min(size, 4*1024*1024))
        if not data:
            raise EOFError()
        dest.write(data)
        size -= len(data)
PY
cp "$repo/build/board/login.pam" login.pam
debugfs -R 'dump /etc/shadow accounts' rootfs.ext4
# Lock root and any other account with an empty password. No credential output.
sed -i -e 's/^root:[^:]*:/root:*:/' -e 's/^\([^:]*\)::/\1:*:/' accounts
printf '%s\n' 'rm /etc/shadow' 'write accounts /etc/shadow' 'set_inode_field /etc/shadow mode 0100600' 'set_inode_field /etc/shadow uid 0' 'set_inode_field /etc/shadow gid 0' > operations
printf '%s\n' 'rm /etc/pam.d/login' 'write login.pam /etc/pam.d/login' 'set_inode_field /etc/pam.d/login mode 0100644' 'set_inode_field /etc/pam.d/login uid 0' 'set_inode_field /etc/pam.d/login gid 0' >> operations
debugfs -w -f operations rootfs.ext4
e2fsck -fn rootfs.ext4
dd if=rootfs.ext4 of="$base.img" bs=4M oflag=seek_bytes seek="$(cat offset)" conv=notrunc status=none
cmp -n "$(stat -c%s rootfs.ext4)" -i "0:$(cat offset)" rootfs.ext4 "$base.img"
xorriso -osirrox on -indev "$repo/$src/$base.iso" -extract /live/rootfs.squashfs original.squashfs
fakeroot bash -eu <<'SH'
unsquashfs -no-progress -processors 2 -d root original.squashfs
test -f root/etc/shadow && test ! -L root/etc/shadow || exit 1
sed -i -e 's/^root:[^:]*:/root:*:/' -e 's/^\([^:]*\)::/\1:*:/' root/etc/shadow
install -m 0644 -o 0 -g 0 login.pam root/etc/pam.d/login
chmod 600 root/etc/shadow
chown 0:0 root/etc/shadow
mksquashfs root rootfs.squashfs -processors 2 -comp xz -noappend -no-progress
SH
python3 "$repo/tools/release/check_live_accounts.py" rootfs.ext4 rootfs.squashfs
# Regenerate boot metadata instead of replaying obsolete GPT offsets.
mkdir -p iso/boot/grub iso/live
for entry in boot/bzImage boot/initramfs.cpio.gz boot/grub/grub.cfg boot/grub/themes; do
    xorriso -osirrox on -indev "$repo/$src/$base.iso" -extract "/$entry" "iso/$entry"
done
ln rootfs.squashfs iso/live/rootfs.squashfs
grub-mkrescue -o "$base.iso" iso
xorriso -osirrox on -indev "$base.iso" -extract /live/rootfs.squashfs checked.squashfs
cmp rootfs.squashfs checked.squashfs
sha256sum "$base.img" "$base.iso" > SHA256SUMS
cp "$base.img" "$base.iso" SHA256SUMS "$out/"
(cd "$out" && sha256sum -c SHA256SUMS)
