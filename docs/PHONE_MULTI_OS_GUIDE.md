# KAIN_OS Phone Compatibility and Deployment Status

**Status:** No physical phone has been tested. The `kain-phone` profile is an ARM64 QEMU virtual machine, not a device image. `dist/KAIN_OS_Launcher.apk` is an Android app and does not replace Android or boot from USB.

## Verified today

- ARM64 kernel/userspace profile boots in QEMU. This validates the virtual `virt` machine only; it does not validate a Pixel, Fairphone, PinePhone, tablet, or other phone.
- The launcher APK is available for an owner-authorized Android install. Its runtime, signature provenance, and support across Android vendors are not certified by the QEMU results.
- `dist/pendrive/phone_pendrive/fastboot_images/` contains signed synthetic test payloads. The generated `.sh` and `.bat` scripts refuse to flash them. They are not a phone OS.

## Not available

- No device-specific KAIN phone ROM, kernel/DTB/vendor integration, or verified phone recovery image is built.
- No generic USB-thumb-drive boot path exists for Android phones. Boot behavior depends on each device's firmware and hardware.
- Calls, SMS, emergency calling, camera, cellular data, suspend, and phone-specific touch/audio are not verified on physical hardware.
- Android DSU requires a compatible GSI and device support; this repository does not provide a KAIN GSI.

## Supported boundary

Use the launcher only on a device you own or are authorized to administer, through the normal Android installation flow. For a native port, use a supported upstream device project and its official documentation. Manufacturer bootloader locks and firmware restrictions are security boundaries; this project does not bypass them. Unlocking a bootloader can erase data and change device security/DRM behavior, so no unlock or flashing procedure is provided here.

See [KAIN_KEY.md](KAIN_KEY.md), [DEVICE_COMPLETENESS.md](DEVICE_COMPLETENESS.md), and [REMAINING_GAPS.md](REMAINING_GAPS.md) for the complete tested matrix and open work.
