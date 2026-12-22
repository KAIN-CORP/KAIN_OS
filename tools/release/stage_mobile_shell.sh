#!/usr/bin/env bash
# Only operate on the private regular-file copy created by the image builder.
set -euo pipefail
root=$1
bin=apps/slint/dist/aarch64/kain-apps
[[ -f "$root" && ! -L "$root" && -f "$bin" ]]
readelf -h "$bin" | grep -q AArch64
scratch=$(mktemp -d)
trap 'rm -rf -- "$scratch"' EXIT
umask 077
debugfs -R "cat /etc/shadow" "$root" > "$scratch/shadow"
grep -q '^root:' "$scratch/shadow"
sed -i 's/^root:[^:]*:/root:!:/' "$scratch/shadow"
debugfs -w -f - "$root" <<EOF
rm /etc/shadow
write $scratch/shadow /etc/shadow
set_inode_field /etc/shadow mode 0100600
rm /usr/bin/kain-apps
write $bin /usr/bin/kain-apps
set_inode_field /usr/bin/kain-apps mode 0100755
symlink /usr/bin/kain-saveit /usr/bin/kain-apps
EOF
debugfs -R "cat /etc/shadow" "$root" | cmp - "$scratch/shadow"
debugfs -R "cat /usr/bin/kain-apps" "$root" | cmp - "$bin"
debugfs -R "stat /usr/bin/kain-apps" "$root" | grep 'Mode:  *0755'
if [[ -n ${KAIN_COMPOSITOR:-} ]]; then
    debugfs -w -f - "$root" <<EOF
rm /usr/bin/kain-compositor
write $KAIN_COMPOSITOR /usr/bin/kain-compositor
set_inode_field /usr/bin/kain-compositor mode 0100755
EOF
    debugfs -R "cat /usr/bin/kain-compositor" "$root" | cmp - "$KAIN_COMPOSITOR"
    if ! debugfs -R 'stat /usr/share/X11/xkb/rules/evdev' "$root" | grep -q 'Inode:'; then
        # XKB data is architecture independent. Dereference the rules aliases.
        (
            cd "$KAIN_XKB"
            echo 'mkdir /usr/share/X11'
            echo 'mkdir /usr/share/X11/xkb'
            find -L . -mindepth 1 -type d -printf 'mkdir "/usr/share/X11/xkb/%P"\n'
            find -L . -type f -printf 'write "%p" "/usr/share/X11/xkb/%P"\n'
        ) > "$scratch/xkb.commands"
        (cd "$KAIN_XKB" && debugfs -w -f "$scratch/xkb.commands" "$root" > /dev/null)
    fi
    for item in rules/evdev symbols/us keycodes/evdev; do
        debugfs -R "cat /usr/share/X11/xkb/$item" "$root" | cmp - "$KAIN_XKB/$item"
    done
fi
echo "Verified locked root credential and ARM64 shell"
