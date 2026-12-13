# KAIN_OS Mobile Image Status

KAIN_OS does **not** currently provide a flashable Android or native Linux phone image. The reference-device list in `boot/bootloader/mobile_aosp_fastboot.py` is planning metadata, not a supported hardware list.

`build_mobile_flash_images()` creates synthetic signed test payloads with Android magic/header-like bytes for packaging tests. They contain no phone kernel, device tree, vendor boot files, drivers, or working system. The generated scripts intentionally exit with an error and never run `fastboot flash`. Do not use these payloads on a phone.

The `kain-phone` image under `images/kain-phone/` targets QEMU's generic ARM `virt` machine. It is not compatible with Pixel, Fairphone, PinePhone, or other physical hardware simply because the CPU architecture matches.

## Current supported phone path

The optional `dist/KAIN_OS_Launcher.apk` runs as an app on stock Android. Install it only through the device's normal owner-authorized app installation flow and inspect the APK's current signing details before distribution. It does not unlock the bootloader, replace Android, or boot from USB.

For a future native phone port, first select one exact device and complete its upstream board bring-up, kernel/device-tree/vendor integration, recovery, and physical test plan. Follow that device project's official documentation. This repository currently has no such validated port. Locked bootloaders and firmware restrictions are not bypassed.
