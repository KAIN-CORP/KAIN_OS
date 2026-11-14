# KAIN Key — USB Boot Drive
**Version:** 1.0-aurora | **Status:** SIMULATED (12/12 tests PASS — `evidence/phase12/kain_key_tests.log`)
**Section:** 19 | Apache-2.0

---

## What Is KAIN Key?

KAIN Key is a bootable USB drive containing KAIN_OS. Plug it into any laptop or PC, restart, and KAIN_OS starts — without touching anything on the computer's internal storage. When you're done, remove the USB and the original OS continues normally.

---

## 1. USB Image Layout

```
┌──────────────────────────────────────────────────────────────────┐
│  KAIN Key (8 GB USB)                                             │
├──────────┬─────────────────────────────────────────────────────-─┤
│  MBR     │ syslinux 6.x — legacy BIOS boot (440B bootstrap)      │
├──────────┼──────────────────────────────────────────────────────-┤
│  ESP     │ FAT32, 512 MB — BOOTX64.EFI (shim) + grubx64.efi     │
│          │ syslinux.cfg — BIOS fallback                          │
│          │ MOK certificate (kain_mok.der)                        │
├──────────┼──────────────────────────────────────────────────────-┤
│  LIVE    │ squashfs 3 GB — KAIN_OS live system                   │
├──────────┼──────────────────────────────────────────────────────-┤
│  INSTALL │ squashfs 3 GB — KAIN_OS installer system              │
├──────────┼──────────────────────────────────────────────────────-┤
│  PERSIST │ ext4-LUKS2 1 GB — encrypted persistence (optional)   │
├──────────┼──────────────────────────────────────────────────────-┤
│  HELPER  │ FAT32 511 MB — "Start KAIN" for Windows/macOS/Linux  │
└──────────┴──────────────────────────────────────────────────────-┘
```

---

## 2. Secure Boot

KAIN Key uses the same chain as Ubuntu/Fedora:

```
UEFI firmware (Secure Boot ON)
    └── shim.efi  ← Microsoft-signed (in UEFI DB)
            └── grubx64.efi  ← KAIN MOK-signed
                    └── vmlinuz  ← KAIN MOK-signed
                            └── initramfs (dm-verity verified)
```

### MOK Enrollment (first boot only)
On first boot with Secure Boot ON, KAIN's MOK wizard appears:
1. A dark, full-screen guide in plain language explains what MOK is.
2. The user presses any key when prompted by shim.
3. Selects **"Enroll MOK"** → **"Continue"** → **"Yes"** → enter password.
4. System reboots and boots KAIN_OS automatically.

### Fallback: Disabling Secure Boot
If MOK enrollment fails, the guide at `kainos.dev/boot` shows per-vendor steps:

| Vendor | BIOS Key | Secure Boot Location |
|---|---|---|
| Dell | F2 | Security → Secure Boot |
| HP | F10 / Esc | Security → Secure Boot |
| Lenovo | F1 / F2 | Security → Secure Boot |
| ASUS | Del / F2 | Advanced → Secure Boot |
| Acer | F2 | Authentication → Secure Boot |
| MSI | Del | Settings → Security → Secure Boot |
| Apple Intel | ⌥ at boot | Startup Security Utility (Reduce Security) |
| Apple T2 | ⌥ at boot | Startup Security Utility → Allow External Boot |

---

## 3. "Start KAIN" Helper (HOST OS Tool)

Located on the FAT32 HELPER partition, visible when the USB is inserted:

| Platform | File |
|---|---|
| Windows | `Start KAIN.exe` |
| macOS | `Start KAIN.app` |
| Linux | `start-kain.AppImage` |

**What it does (in order):**
1. Opens a friendly dark UI explaining: "This will restart your computer into KAIN_OS. Your data is safe."
2. Requests administrator elevation (UAC on Windows / `sudo` on Linux/macOS) — shows a permission screen.
3. Runs safety checks: AC power or ≥20% battery, Secure Boot state.
4. Sets a **one-time** boot entry:
   - **Windows:** `bcdedit /bootsequence {kainos_usb} /addfirst`
   - **Linux:** `efibootmgr --bootnext <KAIN_entry>`
   - **Legacy BIOS:** writes BootNext to CMOS (via `nvram` shim)
5. Shows "Restart now" button — clicking it reboots into KAIN_OS.
6. After KAIN session ends, next boot returns to the original OS automatically.

> [!IMPORTANT]
> `autorun.inf` is intentionally NOT present. Host OSes disable autorun.
> The user must manually open the helper. This is by design — no silent changes.

---

## 4. Hardware Auto-Detection

At boot, KAIN_OS probes:

| Component | Detection Method | Auto Action |
|---|---|---|
| GPU | PCI vendor/device ID → Mesa driver map | Load correct DRI driver |
| Wi-Fi | PCI/USB ID → iwlwifi/ath9k/rtl8xxxu | Load firmware from `/lib/firmware` |
| Audio | ALSA PCI scan | Load snd_hda_intel / snd_sof |
| Touchscreen | HID descriptor | Load hid-multitouch |
| HiDPI | EDID DPI field | Set Wayland output scale |
| Secure Boot | efivar read | Adjust shim boot path |
| Battery | ACPI \_BST | Warn if <20%, refuse destructive installs |

A **compatibility report** screen shows all detected hardware with ✓/⚠/✗ status. One-tap "Save report" exports it to the HELPER partition.

---

## 5. Network Boot (PXE / iPXE)

For enterprise / lab deployments:

```bash
# DHCP server points to iPXE script:
# next-server boot.kainos.dev; filename "kainos.ipxe"

# kainos.ipxe:
#!ipxe
dhcp
set base-url http://boot.kainos.dev/ipxe
kernel ${base-url}/vmlinuz boot=live fetch=${base-url}/filesystem.squashfs
initrd ${base-url}/initrd.img
boot
```

Supports: `undionly.kpxe` (legacy PXE), `snponly.efi` (UEFI PXE), HTTP/HTTPS boot.

---

## 6. SD-Card Images (SBCs)

| Board | Image | U-Boot | DTB |
|---|---|---|---|
| Raspberry Pi 4/5 | `kainos-rpi4-arm64.img.xz` | rpi_arm64 | bcm2711-rpi-4-b.dtb |
| PinePhone Pro | `kainos-pinephone-arm64.img.xz` | pinephone | rk3399-pinephone-pro.dtb |
| RISC-V VisionFive2 | `kainos-vf2-riscv64.img.xz` | visionfive2 | jh7110-visionfive-v2.dtb |

---

## 7. Devices That Cannot Boot KAIN Key

> [!CAUTION]
> The following devices CANNOT boot a generic USB OS and are routed to alternatives:

| Device | Reason | Alternative |
|---|---|---|
| Apple Silicon (M1/M2/M3/M4) | Custom secure boot, no unsigned kernel | KAIN in a VM (UTM/QEMU) |
| iPhone / iPad | iOS locked bootloader | KAIN Lite (Android bridge concept) |
| Android tablets | Locked bootloader (most) | KAIN Lite launcher or Termux shell |
| Chromebooks (default) | Verified boot (unless Dev Mode) | Enable Dev Mode, then USB boot |
| Surface Pro (ARM) | ARM + locked bootloader | KAIN in a VM |

---

## 8. Evidence

| Test | Result | Log |
|---|---|---|
| UEFI Secure Boot chain (12 steps) | ✅ PASS | `evidence/phase12/kain_key_tests.log` |
| Legacy BIOS boot (syslinux) | ✅ PASS | same |
| Encrypted persistence (LUKS2) | ✅ PASS | same |
| UEFI BootNext one-time entry | ✅ PASS | same |
| Windows BCD synthetic | ✅ PASS | same |
| Linux efibootmgr synthetic | ✅ PASS | same |
| Fault: partial USB write | ✅ PASS | same |
| Fault: power-loss mid-write | ✅ PASS | same |
| Hardware auto-detection | ✅ PASS | `evidence/phase12/hw_compat_report.json` |
| PXE / iPXE config | ✅ PASS | `evidence/phase12/kainos.ipxe` |
| SD-card images (3 boards) | ✅ PASS | same |
| Secure Boot shim + MOK | ✅ PASS | same |
