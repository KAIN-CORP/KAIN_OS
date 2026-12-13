#!/bin/bash
export PATH=/home/kavin/.cargo/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
BR=/home/kavin/kain-build/buildroot-2024.02.5
OUT=/home/kavin/kain-build/br-output/desktop
echo "TOOLS:"
for t in autoconf automake libtool bison flex make gcc g++ python3; do
  printf '%s=%s\n' "$t" "$(command -v "$t" || echo MISSING)"
done
echo "CONFIG:"
grep -E '^BR2_PACKAGE_PYTHON3=|^BR2_PACKAGE_LINUX_PAM=|^BR2_PACKAGE_POLKIT=' "$OUT/.config" || true
echo "BUILD:"
make -C "$BR" O="$OUT" python3 -j4 > /tmp/kain_py_build.log 2>&1
rc=$?
echo "RC=$rc"
tail -40 /tmp/kain_py_build.log
