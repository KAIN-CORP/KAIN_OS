# KAIN_OS First Real Hardware Boot Guide — Lenovo 83KF (UEFI Live USB)

> **HONEST STATUS BANNER**
> - Image build + OVMF UEFI VM boot (`images/kain-desktop/kain-os-x86_64-live.img` GPT USB disk & `images/kain-desktop/kain-os-x86_64-live.iso` Hybrid ISO): **`VERIFIED-ON-VM`** ([kain_live_uefi_ovmf.png](../images/screenshots/kain_live_uefi_ovmf.png), [kain_live_uefi_iso_ovmf.png](../images/screenshots/kain_live_uefi_iso_ovmf.png), [kain_live_uefi_serial.log](../evidence/phase1/kain_live_uefi_serial.log))
> - Lenovo 83KF real bare-metal USB boot: **`UNVERIFIED`** (awaiting user flash & hardware test — we never write to your physical disks automatically)

---

## 1. CRITICAL SAFETY WARNINGS (READ BEFORE RUNNING ANY DISK COMMAND)

> **STOP AND VERIFY YOUR TARGET DISK BY MODEL AND SIZE.**
> Your Lenovo 83KF internal Windows SSD is **Disk 0**:
> `WD PC SN7100S SDFPMSL-1T00-1101` (~**953.87 GiB / 1.02 TB NVMe**)
>
> **NEVER write to Disk 0 or any drive ~954 GiB / 1 TB.**
> Plug in a **spare USB flash drive (4 GB to 64 GB)** whose model shows your USB brand (SanDisk, Samsung, Kingston, etc.) and whose size matches that USB stick only. Back up anything currently on the USB stick — flashing overwrites the entire USB drive.
>
> **INTERNAL SSD PROTECTION:** KAIN_OS Live boots into an in-memory **OverlayFS RAM layer** over a read-only `KAIN_LIVE_ROOT` partition. It **never formats, mounts read-write, or alters your Windows NVMe SSD**.

---

## 2. Detected Target Hardware (`LENOVO 83KF`)

Probed from your Windows host hardware registry:

| Component | Exact Hardware Model / ID | Linux 6.12 LTS Driver & Firmware Included | Real Hardware Status |
| :--- | :--- | :--- | :--- |
| **Laptop Model** | Lenovo `83KF` (Yoga Pro 7i Aura Edition Gen 10) | UEFI GPT + `BOOTX64.EFI` (GRUB2) | `UNVERIFIED` on metal |
| **CPU** | Intel Core Ultra 9 285H (Arrow Lake-H) | `CONFIG_X86_64=y`, `CONFIG_SMP=y`, `schedutil` | `UNVERIFIED` on metal |
| **GPU** | Intel Arc 140T (`8086:7D51`) | `CONFIG_DRM_I915=y` + `CONFIG_DRM_XE=m` + `CONFIG_DRM_SIMPLEDRM=y` + Mesa `iris` + `mtl_*` / `lnl_*` GuC/DMC | `UNVERIFIED` on metal |
| **Wi-Fi 7** | Intel Wi-Fi 7 BE200 (`8086:272B`) | `iwlwifi` (`=m`) + `iwd` (`EnableNetworkConfiguration=true`) + `iwlwifi-gl-c0-fm-c0-*` | `UNVERIFIED` on metal |
| **Bluetooth** | Intel BE200 BT (`8086:272B` companion) | `btusb` / `btintel` + `bluetoothd` + `ibt-0190-0291-*` | `UNVERIFIED` on metal |
| **Audio** | Intel SST (`8086:7728`) + Realtek ALC287 | `SND_SOC_SOF_PCI=m`, `SND_SOC_SOF_METEORLAKE=m`, `SND_HDA_INTEL=y`, PipeWire + WirePlumber + `sof-bin` | `UNVERIFIED` on metal |
| **Input / Power** | I2C-HID Touchpad, ACPI Battery, Backlight | `CONFIG_I2C_HID_ACPI=y`, `CONFIG_HID_MULTITOUCH=y`, `UPower`, `kain-power` | `UNVERIFIED` on metal |
| **Fingerprint** | **None listed** for PSREF model `83KF003PKG` | Not staged. `kain-hwreport` detects a reader if your unit has one | `NOT PRESENT` (check `lsusb` on your exact unit) |
| **Internal Disk** | `WD PC SN7100S SDFPMSL-1T00-1101` (1 TB NVMe) | Untouched by live boot (`KAIN_LIVE_ROOT` overlayfs) | `PROTECTED` |

---

## 3. Image Files Built

After running `bash tools/release/build_baremetal_linux_usb.sh` in WSL2, your bootable artifacts are in:
- **GPT Hybrid Live USB Disk Image (Recommended for Rufus / raw write):**
  `D:\KAIN CORP\KAIN_OS\images\kain-desktop\kain-os-x86_64-live.img`
- **Hybrid UEFI Live ISO (Alternative):**
  `D:\KAIN CORP\KAIN_OS\images\kain-desktop\kain-os-x86_64-live.iso`
- **Checksums:**
  `D:\KAIN CORP\KAIN_OS\images\kain-desktop\SHA256SUMS`

Partition layout of `kain-os-x86_64-live.img`:
1. **Partition 1 (`KAIN_EFI`, FAT32, 160 MiB, `EF00`)**: `/EFI/BOOT/BOOTX64.EFI`, `/boot/bzImage` (Linux 6.12.121), `/boot/initramfs.cpio.gz`, `/boot/grub/grub.cfg`
2. **Partition 2 (`KAIN_LIVE_ROOT`, ext4, `8300`)**: Immutable Buildroot rootfs + `kain-init` + `kain-compositor` + `kain-shell` + `kain-settings` + `kain-files` + `dbus` + `iwd` + `bluetoothd` + `upowerd` + `pipewire` + `wireplumber` + upstream Lenovo 83KF firmware.

---

## 4. Step-by-Step: Verify Target USB & Flash Safely (Windows)

### Step A — Identify Your USB Drive Before Flashing
Plug in your spare USB flash drive and run this PowerShell command as normal user:

```powershell
Get-Disk | Select-Object Number, FriendlyName, BusType, @{Name="SizeGB";Expression={[math]::Round($_.Size/1GB,2)}} | Format-Table -AutoSize
```

**Verify output before doing anything else:**
- Disk `0` MUST be `WD PC SN7100S...`, `BusType = NVMe`, `SizeGB ~ 953.87` -> **DO NOT TOUCH**.
- Look for a row with **`BusType = USB`** and **`SizeGB` matching your spare USB drive** (for example `14.9`, `28.9`, `57.7`).
- If you do NOT see a `BusType = USB` row matching your USB drive, **STOP**.

### Step B — Flash `kain-os-x86_64-live.img` (Two Safe Methods)

#### Option 1: Rufus (Recommended GUI — Safest on Windows)
1. Download **Rufus 4.x** (portable `.exe` from `https://rufus.ie`).
2. Plug in your spare USB drive and start Rufus.
3. Under **Device**, confirm ONLY your USB stick appears (never check "List USB Hard Drives" or pick `WD PC SN7100S`).
4. Click **SELECT**, choose `D:\KAIN CORP\KAIN_OS\images\kain-desktop\kain-os-x86_64-live.img`.
5. Click **START**, accept the single USB erase confirmation, and wait for **READY**.
6. Safely eject the USB drive.

#### Option 2: PowerShell Raw Write (ONLY if you are 100% certain of Disk Number)
Wait until Step A confirms e.g. `Number = 2, BusType = USB`. Replace `<USB_NUMBER>` carefully:

```powershell
# RUN IN ELEVATED ADMINISTRATOR POWERSHELL ONLY AFTER CONFIRMING BusType = USB
$UsbNumber = <USB_NUMBER>   # e.g. 2 — NEVER 0!
$disk = Get-Disk -Number $UsbNumber
if ($disk.BusType -ne "USB" -or $disk.Size -gt 200GB) { throw "ABORT: Not a safe small USB drive! $($disk.FriendlyName)" }

# Clear old partitions on the USB stick and write raw GPT image
Clear-Disk -Number $UsbNumber -RemoveData -RemoveOEM -Confirm:$true
$src = "D:\KAIN CORP\KAIN_OS\images\kain-desktop\kain-os-x86_64-live.img"
$devPath = "\\.\PhysicalDrive$UsbNumber"
$fsIn = [System.IO.File]::OpenRead($src)
$fsOut = [System.IO.File]::OpenWrite($devPath)
try { $fsIn.CopyTo($fsOut) } finally { $fsOut.Dispose(); $fsIn.Dispose() }
Write-Host "Flashed safely to $devPath"
```

---

## 5. Booting Your Lenovo 83KF from USB

### Step 1 — Open Lenovo UEFI Setup & Disable Secure Boot (Temporarily)
`BOOTX64.EFI` is not yet Microsoft-signed, so UEFI Secure Boot must be disabled for this first test:
1. From Windows, hold **Shift** and click **Restart** -> **Troubleshoot** -> **Advanced options** -> **UEFI Firmware Settings** -> **Restart** (or power on and tap **`F2`** / **`Fn+F2`** repeatedly on the Lenovo logo).
2. In UEFI Setup (`InsydeH2O` / Lenovo BIOS):
   - Go to **Security** -> set **Secure Boot** = **Disabled**.
   - *(Leave BitLocker/Windows untouched; wait — if Windows uses BitLocker Device Encryption, pausing protection or having your Microsoft BitLocker recovery key handy at `aka.ms/myrecoverykey` is recommended before changing Secure Boot! When you re-enable Secure Boot later, Windows resumes normally.)*
3. Press **`F10`** -> **Yes** to Save and Exit.

### Step 2 — Choose Your USB Stick in the Lenovo Boot Menu
1. On the Lenovo splash screen, tap **`F12`** (or **`Fn+F12`**, or power on via the recessed **Novo pinhole** if present).
2. Select your **USB Flash Drive** (`EFI USB Device (...)`) and press **Enter**.

### Step 3 — Expected Screens & Boot Sequence
1. **GRUB2 Menu (5s countdown, Obsidian Neon dark theme):**
   - **KAIN_OS Live (UEFI / Hardware)** — default
   - **KAIN_OS Live (Safe Graphics / nomodeset)** — pick this ONLY if the screen goes blank after GRUB!
   - **KAIN_OS Live (Verbose Debug Boot)** — prints every kernel & `live_init` line to the screen.
2. **Kernel + Live Overlay (`6.12.121` -> `initramfs`):**
   - `[KAIN-LIVE-INIT] Mounted ext4 KAIN_LIVE_ROOT from /dev/sdX2`
   - `[KAIN-LIVE-INIT] OverlayFS mounted on /newroot (internal disks untouched).`
3. **KAIN_OS Wayland Desktop Shell:**
   - Top **Horizon / Pulse / Slate** bar (`12`–`38` px Obsidian Neon styling), dock at the bottom, floating status card, `kain-settings` / `kain-files` launchable from the terminal or dock, plus Alt+Ctrl+F2 (`tty2` if needed) / serial debug.

---

## 6. What to Photograph & Automatic Hardware Report (`kain-hwreport`)

On boot (and whenever you run `/usr/bin/kain-hwreport` in `KAIN Terminal`), KAIN_OS prints a **one-page hardware & missing-firmware diagnostic report** (GPU, Wi-Fi chip, Bluetooth, Audio/SOF, Touchpad, Battery, and `dmesg` missing firmware check) **and automatically saves it as `/kain-hwreport.txt` on your USB stick's FAT32 `KAIN_EFI` partition** (Windows reads it directly when you plug the USB back in!).

If booted, please take photos with your phone and share along with `kain-hwreport.txt` from the USB drive:
1. The **GRUB2 menu screen**.
2. Either:
   - The **KAIN_OS Wayland Desktop screen** (and test touching the **touchpad** and pressing **keys**), OR
   - If it stops early, boot **KAIN_OS Live (Verbose Debug Boot)** and photograph the last visible lines on screen so we fix the exact driver/service immediately.

---

## 7. Returning Safely to Windows

1. Press and hold the power button for 5 seconds (or run `poweroff` in a terminal).
2. Unplug the USB flash drive.
3. Turn on the laptop -> Windows 11 boots normally from `WD PC SN7100S`.
4. *(Optional)* Press `F2` during power-on and re-enable **Secure Boot** if desired.

---

## 8. Fingerprint check on first KAIN boot (addendum 2026-12-13)

`kain-hwreport.txt` now contains a **Fingerprint / Biometrics (libfprint)**
section with a one-line verdict (`SUPPORTED_USB` / `SUPPORTED_SPI` /
`NO_READER_DETECTED`) plus fprintd/D-Bus presence. On the Lenovo 83KF unit
probed under Windows, no fingerprint reader was enumerated (IR camera + TPM
only), so expect `NO_READER_DETECTED` unless Linux exposes a reader Windows
did not. **Do not enrol fingerprints until the report shows a supported
reader**; the VM virtual fingerprint fixture is for testing only. See
`docs/FEATURE_RESEARCH.md` §5.
