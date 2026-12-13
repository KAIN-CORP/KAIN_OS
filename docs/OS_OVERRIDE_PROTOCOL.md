# KAIN_OS Boot and Device Support — Actual Status

This file replaces an earlier proposal that described automatic boot-entry changes and phone flashing paths as implemented. Those claims were not supported by the code or hardware evidence.

## Verified paths

| Target | What is verified | What it does not prove |
|---|---|---|
| x86_64 PC | Live ISO and raw USB image booted to login in QEMU with OVMF UEFI. | Physical laptop support, Secure Boot, or booting every PC. Firmware must permit and select USB boot. |
| Phone-sized ARM64 profile | Generic ARM `virt` image boots in QEMU. | Compatibility with any physical phone or bootloader. |
| Android | Optional KAIN launcher APK artifact exists. | Native OS replacement, USB boot, universal installation, or vendor compatibility. |
| Tablet and TV profiles | UI profiles/resolutions passed QEMU tests. | Physical tablet or TV hardware support. |

## Not implemented

- No automatic UEFI `BootNext`, Windows BCD modification, BIOS changes, or unattended reboot workflow is part of the supported setup flow.
- No generic cross-device USB boot mechanism exists. Phone/tablet/TV firmware commonly requires a board-specific boot path.
- No device-specific KAIN phone ROM is available. Synthetic phone payload scripts refuse to flash.
- No locked-bootloader or firmware-restriction bypass is implemented or supported.

For the verified x86_64 live image, use a compatible PC's firmware boot menu and the instructions in [KAIN_KEY.md](KAIN_KEY.md). Writing the image erases the selected USB drive. For other device classes, see [DEVICE_COMPLETENESS.md](DEVICE_COMPLETENESS.md) and [REMAINING_GAPS.md](REMAINING_GAPS.md).
