# Laptop console regression · 22 December 2026

These files are for headless VM development only. The graphical session still starts with system privileges. Keep them isolated and use no personal data. The test does not cover physical startup, Secure Boot, encryption, enrollment or desktop session isolation.

## Reproduce the check

Use the original local laptop IMG and ISO in images/kain-desktop. The repacker expects regular files and writes into a fresh dist directory. The original kernel, desktop programs and configuration predate the current source. This is an incremental packaging check. A clean Buildroot build remains outstanding.

In Ubuntu WSL the commands require Python 3, e2fsprogs, util-linux, fakeroot, squashfs-tools, xorriso and grub-mkrescue with UEFI support. From PowerShell at the repository root run

```powershell
wsl.exe -- bash tools/release/repack_locked_live.sh
```

Use the new directory printed by the script as the first argument below. This local run used desktop-7NCVo13h. Each rerun may have different hashes. The test needs Windows Python 3.11 or later with Pillow, QEMU x86_64 and OVMF.

```powershell
python tools/qemu/check_locked_live.py dist/desktop-7NCVo13h evidence/M0-03/locked/recheck
```

The VM opens the image read-only. It submits only the login name, rejects an unexpected root shell and waits for a password prompt and the shell map event. Never enter a password in this test. Inspect both captures and serial logs. The headless check cannot prove which other authentication paths work.

## Evidence

- VERIFIED-ON-HOST · [Initial account check](../evidence/M0-03/locked/before.txt) failed on both formats. [Repack log](../evidence/M0-03/locked/repack.log) records filesystem verification and final hash checks. [Tests](../evidence/M0-03/locked/tests.log) cover malformed records, missing or unlocked accounts, and challenge handling.
- VERIFIED-ON-VM · [Shadow-only regression](../evidence/M0-03/locked/shadow-serial.log) shows root was accepted without a password even after locking the account field. The login policy still granted access on serial terminals. Reject desktop-rEQtdLfv and all older live media.
- The revised policy uses required Unix authentication and account checks for console login. The separate PIN service is outside this test. The release builder now rejects filesystems whose console rules differ from build/board/login.pam.

- VERIFIED-ON-VM · [Both desktop captures](../evidence/M0-03/locked/mapped/review.png) show the older diagnostic desktop. [IMG serial](../evidence/M0-03/locked/mapped/kain_live_uefi_serial.log) and [ISO serial](../evidence/M0-03/locked/mapped/kain_live_uefi_iso_serial.log) show a password challenge and shell mapping. The [hashes](../evidence/M0-03/locked/SHA256SUMS) identify the two local files. Neither run entered a root shell.
