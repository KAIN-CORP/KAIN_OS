# Boot KAIN_OS from microSD on selected A64 devices

**Development builds only · 22 December 2026 · UNVERIFIED on hardware**

Use only the [tested development image directory](../dist/pine-xnLL0YCn/). Each image is 584 MiB. Earlier build directories are intermediate outputs. Confirm the board revision before selecting a file. If you cannot identify it, stop here.

| Exact device | Image | LCD driver |
|---|---|---|
| Original PinePhone A64 revision 1.2 | pinephone-1.2.img | ST7703 |
| Original PineTab A64 Early Adopter | pinetab-early-adopter.img | ILI9881C |
| PineTab A64 development sample | pinetab.img | Feixin K101-IM2BA02 |

These files exclude PinePhone Pro, PineTab2, PineTab-V, iPhones and general Android hardware. Never use fastboot, internal storage or the synthetic pendrive payloads. The Linux device trees disable the eMMC controller. Firmware executes before Linux, so this does not guarantee isolation. There is no verified boot chain. The root password is locked in these builds. Earlier builds allowed passwordless serial login. The graphical session still starts automatically as root and these images have no enrolled user authentication. Keep the device offline, leave out the SIM, and use no personal data. Never rely on this build for emergency calls.

## Before inserting a card

1. Back up the device and the spare card. Choose a removable microSD card of at least 1 GB. Writing an image erases that entire card.
2. In PowerShell at the repository root, check the file against the recorded build digest. Change only the file name to match the board.

```powershell
$folder = 'dist\pine-xnLL0YCn'
$name = 'pinetab-early-adopter.img'
$expected = Get-Content 'evidence\M0-05\SHA256SUMS' | Where-Object { $_.EndsWith("  $name") }
if (-not $expected -or (Get-FileHash (Join-Path $folder $name)).Hash -ne $expected.Split(' ')[0]) { throw 'Wrong or damaged image' }
```

3. Use an image writer with verification, select the matching .img as the source and identify the removable card by model and capacity. Never select Disk 0, an NVMe drive, an internal disk or a phone. Cancel if uncertain. Write the full image, verify, decline any Windows format prompt and safely eject the card.
4. With the target powered off, insert the card and power on. The [original PinePhone](https://pine64.org/documentation/PinePhone/Installation/Boot_priority/) and [PineTab](https://pine64.org/documentation/PineTab/_full/) support booting from microSD. Do not run the guest installer.
5. Photograph the first screen or record the last visible error. Record board revision, image checksum, elapsed time and whether display and touch work. If there is no visible display, do not assume the board is off. Power down fully before removing the card. Remove it to return to the previous boot path.

## What was tested

**VERIFIED-ON-HOST** · [Build](../evidence/home/boards.log), [hashes](../evidence/M0-05/SHA256SUMS). Each MBR has the combined Allwinner SPL and U-Boot at 8 KiB, a 64 MiB ext2 boot partition starting at 8 MiB, and a 512 MiB ext4 root starting at 72 MiB. The builder compares the shell and shadow file after writing them to the staged root.

**VERIFIED-ON-VM** · [Phone](../evidence/M0-06/pinephone-1.2/kain_aarch64_phone_qemu.png), [tablet](../evidence/M0-05/pinetab/kain_aarch64_phone_qemu.png), [Early Adopter](../evidence/M0-05/pinetab-early-adopter/kain_aarch64_phone_qemu.png). QEMU virt loaded the phone test kernel directly, mounted partition two by PARTUUID in a disposable overlay and ran the mobile init script and KAIN shell. This skips BootROM, SPL, U-Boot, the physical LCD and board DTB. The launcher now shows a four-column app grid. Serial login prompted for a password in all three VMs.

**UNVERIFIED** · Physical startup, touch, charging, thermal limits, suspend, radio, modem, camera, audio, updates and recovery. Hardware verification remains 0%.

## Rebuild and repeat

Use Ubuntu WSL with the matching Linux 6.6.37 Buildroot phone output, cross compiler, e2fsprogs, util-linux, device-tree-compiler and curl. The builder requires existing images under images/kain-phone and images/kain-tablet/aarch64. It creates a fresh output directory, prints its name and never selects a block device. Substitute the printed directory in the VM commands after rebuilding.

```powershell
wsl.exe -- bash apps/slint/build-target.sh aarch64 -p kain-apps
wsl.exe -- bash tools/release/build_pine_sd.sh
python tools/qemu/check_pine_sd.py dist/pine-xnLL0YCn pinephone-1.2
python tools/qemu/check_pine_sd.py dist/pine-xnLL0YCn pinetab-early-adopter
python tools/qemu/check_pine_sd.py dist/pine-xnLL0YCn pinetab
```
