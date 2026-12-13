# KAIN Key — Current USB Boot Status

**Current state:** A real x86_64 UEFI live image exists and has been tested in QEMU with the image attached as USB storage. The multi-partition KAIN Key design, helper application, Secure Boot enrollment flow, and broad hardware support remain prototypes or plans. They are not included in the verified USB boot result.

## Verified live image

Image: `images/kain-desktop/kain-os-x86_64-live.img`  
Checksum: `images/kain-desktop/SHA256SUMS`  
Fresh verification: QEMU/OVMF UEFI USB-storage boot reached login, started the live shell, and reported 0 clips and 0 overlaps at 1366×768. Evidence is in `build/qa_live_uefi_20261212/`.

The image is for x86_64 PCs whose firmware allows external USB boot. On real computers, use the firmware's one-time boot menu and authorized firmware settings. The machine will not always select USB automatically; boot order and Secure Boot policy are controlled by its firmware. Secure Boot with this image has not been verified. A successful QEMU test does not prove bare-metal compatibility.

### Make a live USB

1. Verify the downloaded image against `images/kain-desktop/SHA256SUMS`.
2. Write the raw `.img` to a USB drive with a raw image writer. This erases the selected USB drive; verify the target before writing.
3. Turn off the PC, insert the USB drive, power on, and select it from the firmware boot menu.
4. Select the live/try mode. The live root uses a RAM overlay and leaves the internal disk alone by default.
5. Shut down KAIN_OS before removing the USB drive.

The files in `dist/pendrive/laptop_pendrive/` are not a bootable disk image. Its Windows launcher starts the host simulator. Use the `.img` above for the tested QEMU USB boot path.

## Device compatibility boundary

| Device | Current path | Evidence / limitation |
|---|---|---|
| x86_64 laptop or PC | UEFI live USB image | QEMU USB boot verified; physical systems are untested and may need drivers or firmware. |
| x86_64 HTPC / TV profile | Bootable only where PC firmware supports the x86_64 USB image | TV interface profile passes QEMU layout checks; no physical TV/CEC certification. |
| x86_64 tablet / 2-in-1 | Same PC boot path when firmware permits it | QEMU layout only; touch, stylus, rotation, and board support need device testing. |
| ARM tablet | Board-specific image and boot firmware | QEMU profile exists; not a generic USB image and not physically validated. |
| Android phone | Device-specific port with official owner-authorized OEM unlock, or Android DSU where supported | No generic phone USB boot; a launcher on locked devices is an Android app, not KAIN_OS replacing Android. |
| PinePhone / Raspberry Pi | Board-specific image and boot flow | Separate ARM targets; do not use the x86_64 live USB image. Physical status is unverified. |
| iPhone/iPad or locked device | No bare-metal KAIN_OS USB boot | Use a compatible web/launcher experience where available; no lock bypass is supported. |

Manufacturer boot restrictions are security boundaries. KAIN_OS supports firmware-authorized USB boot and documented device-owner unlock procedures only; it does not bypass bootloaders, Secure Boot, or vendor access controls.

## Planned KAIN Key design (not implemented as one verified product)

The following previously proposed features are not evidence of a shippable KAIN Key image: a hybrid BIOS/UEFI partition layout, Microsoft-signed shim and enrolled MOK, encrypted persistence partition, automatic boot-entry helper for Windows/macOS/Linux, PXE helper, and universal hardware detection. The phase 12 test log validates simulations and configuration checks, not those flows on a physical USB drive.

## Required work before broader release claims

- Reproducible clean build of the live disk image and a documented release-key/checksum verification process.
- Physical tests on named x86_64 laptops, tablets, and HTPCs, including Secure Boot policy and recovery behavior.
- Device-specific ARM builds and tests on each named supported phone/tablet/SBC.
- A safe, reviewed installer and recovery path before offering internal-disk installation.

See `docs/DEVICE_COMPLETENESS.md`, `docs/REMAINING_GAPS.md`, and `docs/QA_AUDIT_2026-12-12.md` for current subsystem and test status.
