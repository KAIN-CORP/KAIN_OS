# x86_64 Live USB — Verified Scope

## Current status

The x86_64 hybrid ISO and raw USB image booted to the KAIN_OS login/shell in QEMU/OVMF UEFI. This is VM evidence. No physical laptop boot, Secure Boot configuration, internal-disk install, or recovery flow has been verified.

The image does not override firmware restrictions. On a compatible PC, firmware must support USB boot and the owner must select the USB device from its boot menu. This is a live session, not a universal automatic boot mechanism.

## Artifacts

- Raw USB image: `images/kain-desktop/kain-os-x86_64-live.img`
- Hybrid ISO: `images/kain-desktop/kain-os-x86_64-live.iso`
- Release copies and checksums: `images/release/`
- QEMU audit evidence: `build/qa_live_uefi_20261212/` and `build/qa_release_iso_uefi_20261212/`

Use a trusted image writer to write the raw image to a USB drive, verify the selected target, then choose that USB drive in the PC's firmware boot menu. Writing a raw image erases the selected USB drive. Do not select an internal disk. For a physical test, use a machine you own or are authorized to test and record the model, firmware settings, boot result, display/input/network behavior, and recovery result.

## QEMU verification

```powershell
python tools\qemu\qemu_bench.py --profile kain-live-uefi --wait 75 --output-dir build\qa_live_manual
```

The command writes its screenshot and serial logs to the requested output directory. A passing QEMU boot does not prove physical hardware compatibility.

## Fingerprint and authentication

- **Target Lenovo 83KF:** Lenovo PSREF model `83KF003PKG` lists **no fingerprint reader**. The `kain-hwreport` tool now prints the detected reader or `NO FINGERPRINT READER FOUND` and writes it to the USB report.
- **`kain-authd`:** the credential/biometric core passes 25 host tests, but it is **not in this image** and has no PAM/polkit/D-Bus wiring. Do not expect a lock-screen fingerprint prompt.
- **Hardware:** if your exact unit shows a reader in `lsusb`, match its USB ID at <https://fprint.freedesktop.org/supported-devices.html> and report it.

## Not available yet

- Graphical installer or verified internal-disk installation.
- Secure Boot signing/enrollment, production key trust, and verified root filesystem.
- Physical laptop driver validation, suspend/resume, hardware-specific Wi-Fi/Bluetooth/audio/camera, and a tested recovery procedure.
- Universal boot across phones, tablets, TVs, or PCs whose firmware blocks/removes USB boot.

See [KAIN_KEY.md](KAIN_KEY.md), [DEVICE_COMPLETENESS.md](DEVICE_COMPLETENESS.md), and [QA_AUDIT_2026-12-12.md](QA_AUDIT_2026-12-12.md).
