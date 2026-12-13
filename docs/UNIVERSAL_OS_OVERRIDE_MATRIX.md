# KAIN_OS Device Compatibility Matrix

**Current result:** KAIN_OS is not a universal pendrive OS. Only the x86_64 live ISO/raw USB image has a tested live-boot path, and that evidence is from QEMU/OVMF. No listed profile has physical-device verification.

| Device class | Current artifact/path | Evidence | Status and limits |
|---|---|---|---|
| x86_64 laptop/desktop | Live ISO and raw USB image | QEMU/OVMF UEFI boot to login; layout matrix | VM verified. Physical hardware, Secure Boot, drivers, install, and recovery remain unverified. Firmware must allow USB boot. |
| ARM64 phone profile | QEMU `virt` image | QEMU boot/profile and layout tests | VM only. Not a device image and not compatible with a phone merely because it is ARM64. |
| Android phone | Optional launcher APK | Artifact present | Runs as an app on stock Android; not a replacement OS or USB boot path. |
| Tablet | ARM64/x86_64 QEMU profiles | QEMU boots and layout tests | VM only; no physical tablet BSP, firmware, touch, or recovery validation. |
| TV | x86_64 TV UI profile | QEMU 1920×1080 layout and app checks | VM only; no physical HDMI-CEC, 4K/HDR, remote, or TV hardware validation. |
| Raspberry Pi / PinePhone | No release image | Prior release placeholders removed | Not available. Do not write QEMU profile images or synthetic payloads to these devices. |
| Apple mobile devices / locked Android devices | No native boot path | Platform restrictions and project scope | No bootloader or firmware restriction bypass. |

## Boot restrictions and user control

PC firmware must expose and permit USB boot. Mobile devices require manufacturer-supported, device-specific boot support; KAIN_OS does not bypass locked bootloaders or Secure Boot. No automatic boot-entry modification or unattended override is implemented. Use only the supported x86_64 live image on compatible hardware and select it through the firmware boot menu.

See [KAIN_KEY.md](KAIN_KEY.md), [DEVICE_COMPLETENESS.md](DEVICE_COMPLETENESS.md), [PHONE_MULTI_OS_GUIDE.md](PHONE_MULTI_OS_GUIDE.md), and [QA_AUDIT_2026-12-12.md](QA_AUDIT_2026-12-12.md).
