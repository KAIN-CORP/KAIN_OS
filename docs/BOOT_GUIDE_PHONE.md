# Phone Profile — QEMU Guide and Hardware Status

## Status

- **QEMU:** The ARM64 generic `virt` profile has boot evidence. This tests KAIN_OS under emulation, not phone hardware.
- **Physical phone:** The [PinePhone 1.2 microSD build](MOBILE_SD_BOOT.md) uses a board-specific device tree and bootloader. Physical boot remains unverified.
- **Android launcher:** `dist/KAIN_OS_Launcher.apk` is an optional app on stock Android. It does not replace Android or boot from USB.

## Run the existing QEMU profile

From the repository root, run:

```powershell
python tools\qemu\qemu_bench.py --profile kain-phone --wait 60 --output-dir build\qa_phone_manual
```

Inspect the generated serial log and screenshot under `build/qa_phone_manual/`. These results are virtual hardware only. The ARM `virt` image is not a Pixel, Fairphone, PinePhone, or tablet image.

## Fingerprint and authentication

- The reference phone is PinePhone 1.2. No physical biometric reader has been verified. Some devices that Ubuntu Touch lists as supported still report "The fingerprint reader doesn't work yet" (Nothing Phone 1).
- `kain-authd` exists as a host-tested service with a **virtual** reader. It is not packaged in the ARM64 QEMU image and no physical reader has been tested.

## Known phone gaps

- Hardware driver verification, firmware review, recovery integration and physical testing.
- Cellular, calls, SMS, emergency calling, Wi-Fi/Bluetooth, camera, sensors, battery, suspend, and handset audio.
- Touch gestures, on-screen keyboard, rotation, and handset display/GPU support.
- Verified boot, encryption, safe installer, and device-specific recovery/update path.

The files under `dist/pendrive/phone_pendrive/fastboot_images/` are synthetic test payloads. Their generated scripts refuse to flash them. Do not run them on hardware. Use the launcher on stock Android if desired, or follow a supported upstream device project for that device. KAIN_OS does not bypass manufacturer boot restrictions.
