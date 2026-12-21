# Tablet Profiles — QEMU Verification and Hardware Status

## Current status

The [original PineTab microSD builds](MOBILE_SD_BOOT.md) cover the development sample and Early Adopter revision. Both root partitions reached the shell under ARM64 QEMU. No physical tablet boot is verified. The separate x86 tablet login probe failed.

| QEMU profile | Tested display size | Physical support |
|---|---:|---|
| ARM64 tablet | 820×1180 | Unverified on hardware |
| x86_64 tablet | 1180×820 | Unverified; use the x86_64 live image only on compatible PC firmware, not as a tablet guarantee |

## Run the existing virtual profile

```powershell
python tools\qemu\qemu_bench.py --profile kain-tablet --arch aarch64 --res 820x1180 --wait 60 --output-dir build\qa_tablet_arm64_manual
python tools\qemu\qemu_bench.py --profile kain-tablet --arch x86_64 --res 1180x820 --wait 60 --output-dir build\qa_tablet_x86_manual
```

These commands verify QEMU only. They do not test touch, stylus, keyboard docks, rotation sensors, tablet firmware, battery, wireless, or suspend/resume.

## Fingerprint and authentication

- No physical tablet is owned or tested. Fingerprint unlock is **UNVERIFIED / NOT PRESENT** for tablets; the virtual reader in `services/auth/` is the only tested path.
- `kain-authd` is host-tested but not packaged in these images.

## Not available

- Generic tablet USB boot or a physical tablet installer.
- Verified tablet drivers and recovery.
- Touch gestures, stylus routing, on-screen keyboard, auto-rotation, and physical power management.

Manufacturer boot restrictions are not bypassed. See [UNIVERSAL_OS_OVERRIDE_MATRIX.md](UNIVERSAL_OS_OVERRIDE_MATRIX.md), [DEVICE_COMPLETENESS.md](DEVICE_COMPLETENESS.md), and [REMAINING_GAPS.md](REMAINING_GAPS.md).
