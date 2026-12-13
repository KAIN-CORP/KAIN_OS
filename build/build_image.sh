#!/bin/bash
set -e
export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
export KAIN_OS_ROOT="/mnt/d/KAIN CORP/KAIN_OS"
BR=/home/kavin/kain-build/buildroot-2024.02.5
OUT=/home/kavin/kain-build/br-output/desktop
CFG=$OUT/.config

sed -i '/^BR2_PACKAGE_TPM2_/d;/^BR2_PACKAGE_POLKIT=/d' "$CFG"
for opt in BR2_PACKAGE_LINUX_PAM=y; do
  key=${opt%%=*}
  grep -q "^$key=" "$CFG" || echo "$opt" >> "$CFG"
done

make -C "$BR" O="$OUT" olddefconfig
make -C "$BR" O="$OUT" -j4
