#!/usr/bin/env bash
# KAIN_OS supported desktop simulator and explicit Android launcher installer.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APK="$SCRIPT_DIR/KAIN_OS_Launcher.apk"
DEPLOY="$SCRIPT_DIR/mobile/sanctioned_deploy.py"

cat <<'MENU'
KAIN_OS — Simulator and Supported Install Paths
This menu does not change PC boot settings or bypass device locks.
The simulator runs as an app; it is not a bare-metal OS boot.

[1] Run the KAIN_OS simulator
[2] Show x86_64 UEFI live USB instructions
[3] Install KAIN Android launcher over authorized ADB
[q] Exit
MENU
read -r -p 'Select an option: ' choice

case "$choice" in
  1)
    exec python3 "$SCRIPT_DIR/tools/simulator/kain_live_desktop.py"
    ;;
  2)
    cat <<'INFO'
Real x86_64 live image: images/release/kain_os_v0.1.0_x86_64_live.iso
Write it with a raw image writer, then select the USB from the PC firmware's
one-time boot menu. Writing erases the selected USB. This image has QEMU UEFI
evidence only; physical hardware is untested. Phone, tablet, and TV support is
device-specific. See docs/KAIN_KEY.md and docs/QA_AUDIT_2026-12-12.md.
INFO
    ;;
  3)
    [[ -f "$APK" ]] || { echo "KAIN_OS_Launcher.apk missing from this package." >&2; exit 1; }
    [[ -f "$DEPLOY" ]] || { echo "mobile/sanctioned_deploy.py missing from this package." >&2; exit 1; }
    echo "This installs a launcher app on stock Android; it does not replace Android."
    read -r -p 'Confirm this is your device and USB debugging is enabled (type INSTALL): ' confirm
    [[ "$confirm" == "INSTALL" ]] || exit 0
    exec python3 "$DEPLOY" install-launcher --apk "$APK"
    ;;
  q|Q|'') exit 0 ;;
  *) echo "Unknown option." >&2; exit 2 ;;
esac
