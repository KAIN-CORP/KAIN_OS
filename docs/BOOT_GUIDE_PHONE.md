# KAIN_OS Step-by-Step Boot Guide — PHONE (`ARM64` / `aarch64`)

## Status Banner
- **QEMU Virtual Machine Boot (`aarch64`):** **`VERIFIED-ON-VM`** — Compiles `ARM64` Linux `6.6.37` (`Image`, `42 MB`), Buildroot `rootfs.ext4` (`512 MB`), ARM64 `kain-init`, `kain-compositor`, `kain-shell`, `kain-sandbox`, `kain-firewall`, `kain-network`, and boots cleanly with responsive portrait UI (`390x844` and `768x1280`, `clips=0 overlaps=0`) in `qemu-system-aarch64`.
- **Real Physical Phone Bare-Metal Flash:** **`UNVERIFIED`** — **Cannot flash a physical phone safely with standalone KAIN_OS today.** What is missing:
  1. `boot/bootloader/mobile_aosp_fastboot.py` only creates **synthetic zero-padded placeholder files** (`boot.img`, `system.img`), NOT a real hardware kernel, device tree (`.dtb`), `vendor_boot.img`, or Android vendor blobs.
  2. Real phone hardware bring-up requires building via **`pmbootstrap` (postmarketOS)** or **Droidian/Halium** for a specific supported phone chipset.
  3. Cellular voice/SMS/VoLTE (`ModemManager`/`oFono`), `ModemManager` emergency calls (`112`/`911`), Wi-Fi, Bluetooth, camera (`libcamera`), phone audio (`UCM2`), touch IME (`Squeekboard`), and `Waydroid` are not yet built into `images/kain-phone/rootfs.ext4`.

---

> ## **CRITICAL SAFETY WARNINGS — READ BEFORE TOUCHING YOUR PHONE**
> 1. **BACK UP ALL PHONE DATA FIRST:** Unlocking a phone bootloader (`fastboot flashing unlock`) **immediately factory-resets the phone and permanently erases 100% of photos, messages, apps, keys, and internal storage**.
> 2. **WARRANTY & DRM WARNING:** Unlocking the bootloader may **void your hardware warranty**, disable Google Play Integrity / banking / UPI apps, and trip hardware tamper fuses (permanently altering Knox/Widevine L1 on some brands). **NEVER use your primary daily phone.**
> 3. **NEVER RUN UNVERIFIED FLASH COMMANDS:** Flashing the wrong partition (or a stub `boot.img`) can **soft-brick or hard-brick** your phone. Always verify you have the exact **factory stock firmware zip** for your phone's exact model/codename and PC fastboot drivers before unlocking.
> 4. **ASK BEFORE FLASHING:** I will not run any `fastboot flash` command without your explicit backup check and confirmation.

---

## 1. Supported Reference Hardware List
*(Note: The filename `docs/DEVICE_SUPPORT.md` does not exist yet in the repository. Supported hardware targets come from [DEVICES.md](file:///d:/KAIN%20CORP/KAIN_OS/docs/DEVICES.md) and [MOBILE_FASTBOOT_INSTALL.md](file:///d:/KAIN%20CORP/KAIN_OS/docs/MOBILE_FASTBOOT_INSTALL.md):)*

| Target Device | SoC / Chipset | Current Status in Repo | Notes |
| :--- | :--- | :--- | :--- |
| **QEMU ARM64 Virtual Phone** | `virt,gic-version=3` / `cortex-a72` | **`VERIFIED-ON-VM`** | Built & booted (`images/kain-phone/Image` + `rootfs.ext4`) |
| **PinePhone Pro** | Rockchip RK3399S | **`UNVERIFIED`** (`TIER 1` planned in `DEVICES.md`) | No physical hardware build/test yet; mainline Linux friendly |
| **PinePhone (Original)** | Allwinner A64 | **`UNVERIFIED`** (`TIER 1` planned in `DEVICES.md`) | No physical hardware build/test yet |
| **Librem 5** | NXP i.MX 8M | **`UNVERIFIED`** (`TIER 2` community planned) | Open modem firmware, untested |
| **OnePlus 6 / 6T** | Snapdragon 845 (`enchilada`/`fajita`) | **`UNVERIFIED`** (`TIER 2` Halium/pmOS candidate) | Mainline postmarketOS well supported; needs `pmbootstrap` build |
| **Fairphone 5** (`FP5`) | Qualcomm QCM6490 | **`UNVERIFIED`** (listed in `MOBILE_FASTBOOT_INSTALL.md`) | Unlockable bootloader; needs Halium/pmOS kernel + blobs |
| **Google Pixel 7 / 8** (`panther` / `shiba`) | Tensor G2 / G3 | **`UNVERIFIED`** (listed in `mobile_aosp_fastboot.py`) | Stub packager only; mainline Linux phone support immature compared to Pixel 3a/OnePlus 6 |

---

## 2. What You Need (Exact Versions)

| Item | Requirement / Version Tested |
| :--- | :--- |
| **Host PC** | Windows 11 + **WSL2 `Ubuntu-24.04.5 LTS`** |
| **ARM64 Emulator (Part A)** | **QEMU `11.1.0`** (`C:\Program Files\qemu\qemu-system-aarch64.exe`) |
| **Cross-Toolchain (WSL2)** | `aarch64-linux-gnu-gcc 13.3.0`, `rust 1.100.1` (`aarch64-unknown-linux-gnu`), Buildroot `2024.02.5` Bootlin `aarch64--glibc--stable` |
| **Phone Flash Tools (Part B)** | **Android Platform Tools** (`adb 1.0.41`, `fastboot 37.0.2-16765528`), USB-C **data** cable (not charge-only), plus `pmbootstrap` (for real hardware Linux build, **`UNVERIFIED`**) |
| **Stock Firmware Backup** | Official factory ROM zip + stock `boot.img` / `vendor_boot.img` / `dtbo.img` for your exact device |

---

## 3. Part A: Test KAIN_OS Phone (`aarch64`) in QEMU First (`VERIFIED-ON-VM`)

### Step A1 — Verify ARM64 Tools (`VERIFIED`)
```powershell
& "C:\Program Files\qemu\qemu-system-aarch64.exe" --version
adb version
fastboot --version
```
**Expected result:** Shows QEMU `11.1.0`, `adb 1.0.41`, `fastboot 37.0.2`.

### Step A2 — Build ARM64 Kernel & Phone Rootfs (`VERIFIED-ON-VM`)
*(Skip if `images\kain-phone\Image` and `images\kain-phone\rootfs.ext4` already exist. First clean build takes ~1–3 hours depending on download speed; incremental rebuilds take ~1 minute.)*
```powershell
wsl -d Ubuntu-24.04 --cd "d:\KAIN CORP\KAIN_OS" -- bash tools/release/build_arm64_phone_qemu.sh
```
**Expected result:** Ends with:
```text
[SUCCESS] ARM64 phone images staged:
-rwxrwxrwx ... /mnt/d/KAIN CORP/KAIN_OS/images/kain-phone/Image         (42M)
-rwxrwxrwx ... /mnt/d/KAIN CORP/KAIN_OS/images/kain-phone/rootfs.ext4   (512M)
```

### Step A3 — Boot KAIN_OS Phone interactively in QEMU (`VERIFIED-ON-VM`)
```powershell
python tools\qemu\qemu_bench.py --profile kain-phone --gui --wait 60
```
**What you see on screen:**
1. A portrait (`768x1280`) QEMU window opens.
2. After ~8–12 seconds, `kain-compositor` maps `kain-shell` showing `Linux 6.6.37 aarch64`, `kain-compositor`, and live system telemetry (horizontally clipped at `768px` width due to `kain_shell.c`'s fixed `1280x720` surface).

### Step A4 — Run Automated ARM64 Verification & Capture Screenshot (`VERIFIED-ON-VM`)
```powershell
python tools\qemu\qemu_bench.py --profile kain-phone --wait 60
```
**Expected output:**
```text
[VERIFIED-ON-VM] kain-phone: screenshot=D:\KAIN CORP\KAIN_OS\images\screenshots\kain_aarch64_phone_qemu.png serial=D:\KAIN CORP\KAIN_OS\evidence\phase1\kain_aarch64_serial.log login_seen=True
```
Verify `evidence\phase1\kain_aarch64_serial.log` shows `Linux kain-phone 6.6.37 ... aarch64`, `[PASS] Kernel LSMs: capability,landlock,yama`, `[PASS] Kernel netfilter table 'inet kain_shield' active`, `eth0 ... ip=10.0.2.15`, and `cat: can't open '/etc/shadow': Permission denied`.

*(Stock Alpine ARM64 comparison screenshot: `python tools\qemu\qemu_bench.py --arch aarch64` -> `images\screenshots\qemu_aarch64_boot.png` — `VERIFIED-ON-VM`.)*

---

## 4. Part B: Real Phone Hardware — `UNVERIFIED` (Do NOT Run With Stub Files)

> **Important Distinction:**
> - If you only want to try the **KAIN UI Launcher inside your existing Android OS** safely without wiping or unlocking anything (`PARTIAL`, launcher skin only), plug in USB with **USB Debugging** enabled and run:
>   ```powershell
>   adb devices
>   adb install -r dist\KAIN_OS_Launcher.apk
>   ```
>   *(On Xiaomi/MIUI, also enable **Install via USB** in Developer Options, or copy `dist\KAIN_OS_Launcher.apk` to `/sdcard/Download/` and tap it.)*
> - If you want to replace Android with **real bare-metal KAIN_OS Linux**, follow the flow below **ONLY after** building a real device image via `pmbootstrap`/Halium (**do NOT flash the synthetic stub files in `dist\pendrive\phone_pendrive\fastboot_images\` onto real hardware**).

### Step B1 — Prepare & Back Up Stock Firmware **`[UNVERIFIED]`**
1. Back up all photos, contacts, WhatsApp/chat backups, and 2FA authenticators off the phone.
2. Download the official **stock factory firmware package** for your exact device model (so you can unbrick / restore anytime).
3. On the phone: **Settings -> About phone** -> tap **Build number** 7 times -> **Settings -> System -> Developer options** -> enable **OEM unlocking** and **USB debugging**.

### Step B2 — Unlock Bootloader (ERASES PHONE) **`[UNVERIFIED]`**
1. Connect phone via USB data cable and verify PC sees it:
   ```powershell
   adb devices
   adb reboot bootloader
   fastboot devices
   ```
   Confirm `fastboot devices` shows your device serial number.
2. Unlock bootloader (**THIS WIPES ALL DATA AND MAY VOID WARRANTY**):
   ```powershell
   fastboot flashing unlock
   ```
   *(Some older Xiaomi/Motorola/OnePlus devices use `fastboot oem unlock` or require an OEM unlock token — do not guess; follow your exact vendor procedure.)*
3. Press **Volume Up/Down + Power** on the phone to confirm **Unlock the bootloader**. The phone will wipe and reboot.

### Step B3 — Build Real Device Images With `pmbootstrap` (`postmarketOS` Target) **`[UNVERIFIED]`**
*(Required because `images/kain-phone/Image` is built for QEMU `virt`, not a real SoC, and `mobile_aosp_fastboot.py` only emits placeholders.)*
1. Inside WSL2 Ubuntu, install `pmbootstrap` (`pip3 install --user pmbootstrap` / `apt install pmbootstrap`).
2. Run `pmbootstrap init` and select your supported device (for example `oneplus-enchilada`, `google-sargo`, `fairphone-fp5`, or `pine64-pinephone`).
3. Build real board-specific images (`pmbootstrap install`): produces real hardware **`boot.img`**, **`dtbo.img` / `vendor_boot.img`** (if A/B v3/v4 header), and **`rootfs.img`**, which can then be layered with KAIN_OS packages (`kain-compositor`, `kain-shell`, `kain-sandbox`, `kain-firewall`).

### Step B4 — Flash Real Hardware Partitions (`fastboot` / `pmbootstrap flasher`) **`[UNVERIFIED]`**
*(Never run on real hardware without matching your device's exact partition scheme and checksums!)*
1. Verify SHA-256 checksums of your built images first (`sha256sum -c SHA256SUMS`).
2. Put phone back into fastboot (`adb reboot bootloader` or **Power + Volume-Down**).
3. Flash partitions cleanly (exact partitions depend on your device — check `pmbootstrap flasher` or [MOBILE_FASTBOOT_INSTALL.md](file:///d:/KAIN%20CORP/KAIN_OS/docs/MOBILE_FASTBOOT_INSTALL.md)):
   ```powershell
   pmbootstrap flasher flash_kernel
   pmbootstrap flasher flash_rootfs
   # Or manually on standard Android/Halium partitions once real images exist:
   # fastboot flash boot boot.img
   # fastboot flash dtbo dtbo.img          # (Only if device has dtbo partition)
   # fastboot flash vendor_boot vendor_boot.img  # (Only on GKI/AOSP v3+ devices)
   # fastboot flash userdata rootfs.img    # (Or flash system/super per target)
   # fastboot reboot
   ```
4. **First Boot Check:** Screen displays bootloader unlocked warning -> kernel splash -> Wayland compositor/shell (or serial UART log if bringing up a new board).

### Step B5 — How to Restore Stock Android / Factory ROM **`[UNVERIFIED]`**
1. Power off phone -> hold **Power + Volume-Down** to re-enter fastboot (`fastboot devices`).
2. Extract your saved official stock factory zip from Step B1 and run its stock flash script (e.g., Pixel `flash-all.bat`, Fairphone `flash_fp5_factory.command`, or manual: `fastboot flash boot stock_boot.img`, `fastboot flash vendor_boot stock_vendor_boot.img`, `fastboot flash dtbo stock_dtbo.img`, `fastboot flash system/super ...`).
3. Only after verifying stock Android boots completely, you may optionally re-lock (`fastboot flashing lock` — **never** lock bootloader while custom binaries remain flashed or it will brick!).

---

## 5. Troubleshooting Table

| Symptom | Likely Cause | Fix |
| :--- | :--- | :--- |
| `fastboot devices` returns empty output | Charge-only cable or missing Windows USB Fastboot/WinUSB driver | Swap to a shielded USB data cable; install Google USB / OEM fastboot driver in Device Manager. |
| `adb install` fails with `INSTALL_FAILED_USER_RESTRICTED` | MIUI/ColorOS blocks USB APK install by default | Enable **Install via USB** in Developer Options, or copy APK to `/sdcard/Download/`. |
| Phone bootloops after flashing stub `boot.img` | Attempted to flash `mobile_aosp_fastboot.py` placeholder onto a real phone | **Re-flash stock `boot.img` via `fastboot` immediately.** Only flash real `pmbootstrap`/Halium board images. |
| Portrait screen cropped in QEMU (`kain_aarch64_phone_qemu.png`) | `kain_shell.c` renders hardcoded `1280x720` SHM buffer | Expected current UI limit (`UNFINISHED`); needs `xdg_toplevel::configure` portrait resizing. |
| No calls / SMS / 4G/5G | `kain_modem_daemon.py` is Python sim; `ModemManager`/`oFono` not in `rootfs.ext4` | Expected today (`MISSING` telephony stack); add `ModemManager` + SIM/hardware modem before real phone field test. |

---

## 6. Final Verification Checklist (`Phone ARM64`)

| Check | QEMU Status (`VERIFIED-ON-VM`) | Physical Phone (`UNVERIFIED`) | Notes |
| :--- | :--- | :--- | :--- |
| Boot reached (`PID 1` + shell) | **PASS** (`VERIFIED-ON-VM`) | `UNVERIFIED` | `Linux kain-phone 6.6.37 aarch64` + `/usr/bin/kain-bootcheck` |
| Display (`Wayland` + `wlroots`) | **PASS** (`VERIFIED-ON-VM` `390x844` & `768x1280`, `clips=0`) | `UNVERIFIED` | Dynamic `xdg_toplevel::configure` portrait layout verified in `shell_verify_390x844.png` & `768x1280.png` |
| Touch input & touch IME keyboard | **`MISSING`** (USB kbd/tablet only in VM) | `UNVERIFIED` | Needs `Squeekboard`/`Maliit` + touch gestures |
| Cellular (Calls / SMS / Data / 112-911) | **`MISSING`** (`Placeholder` Python sim only) | `UNVERIFIED` | Needs `ModemManager`/`oFono` + VoLTE + regulator emergency verification |
| Wi-Fi / Bluetooth / GPS / NFC / Camera | **`MISSING`** (`eth0` wired VM only) | `UNVERIFIED` | Needs `iwd`, `bluez`, `geoclue`, `libcamera`, blobs |
| Audio | **`MISSING`** | `UNVERIFIED` | Needs `PipeWire` + ALSA `UCM2` |
| Battery telemetry | **`N/A in VM`** | `UNVERIFIED` | Untested on hardware PMIC |
| Apps open (Wayland + Android/Waydroid) | **PARTIAL** (`VERIFIED-ON-VM` Slint `kain-shell` + 9 Slint apps; `WebKitGTK` source & `Waydroid` `MISSING`) | `UNVERIFIED` | Optional `KAIN_OS_Launcher.apk` runs on stock Android only |
| Reboot works | **PASS** (`VERIFIED-ON-VM`) | `UNVERIFIED` | Clean ACPI/reboot in QEMU |
