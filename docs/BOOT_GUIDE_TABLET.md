# KAIN_OS Step-by-Step Boot Guide — TABLET (`x86_64` 2-in-1 / `ARM64` Slate)

## Status Banner
- **QEMU Virtual Machine Boot (Tablet `aarch64` & `x86_64` Profiles):** **`VERIFIED-ON-VM`** — Dedicated dual-arch Tablet images (`images/kain-tablet/aarch64/` at `820x1180` and `images/kain-tablet/x86_64/` at `1180x820`) compile cleanly via [build_tablet_qemu.sh](file:///d:/KAIN%20CORP/KAIN_OS/tools/release/build_tablet_qemu.sh) and boot `kain-slate` with two-pane Slate layouts (`clips=0 overlaps=0`).
- **Bare-Metal Real Tablet Boot:** **`UNVERIFIED`** — **Cannot boot KAIN_OS natively on a physical tablet today.**
- **What IS still missing before physical Tablet hardware can boot:**
  1. `boot/bootloader/tablet_bootloader.py` only emits sample text configs (`grub_tablet.cfg` with placeholder `vmlinuz-6.8.0-kain`, `boot.cmd` uncompiled without `mkimage -T script` or board `.dtb`), and no hybrid live `.iso` / board image exists.
  2. No `wlr_touch` multi-touch gestures, no `wlr_tablet_tool` active stylus support, no on-screen touch keyboard (`Squeekboard`/`Maliit`), no `iio-sensor-proxy` auto-rotation, and no Wi-Fi/BT/audio packages inside `rootfs.ext4`.

---

> ## **CRITICAL SAFETY WARNINGS — READ BEFORE TOUCHING REAL HARDWARE**
> 1. **BACK UP DATA FIRST:** Never repartition an x86 Windows tablet or unlock an ARM/Android tablet bootloader without backing up every personal file externally.
> 2. **NEVER PICK THE WRONG DISK:** On an x86 tablet, writing an image to Disk `0` (internal eMMC/SSD) instead of your USB drive destroys Windows and recovery partitions instantly.
> 3. **ARM TABLET BOOTLOADER UNLOCK WIPES EVERYTHING:** Running `fastboot flashing unlock` on an Android/ARM tablet performs an immediate factory reset.
> 4. **DO NOT FLASH TODAY:** Wait until a real tablet `.iso` or board-specific `boot.img` + `.dtb` exists and is verified in QEMU first. Ask before touching physical hardware.

---

## 1. What You Need

| Item | Requirement / Version |
| :--- | :--- |
| **Host PC** | Windows 11 + WSL2 `Ubuntu-24.04.5 LTS` |
| **QEMU Emulation** | `QEMU 11.1.0` (`qemu-system-x86_64.exe` for x86 tablets, `qemu-system-aarch64.exe` for ARM64 tablets) |
| **USB Hub + Flash Drive (for x86 UEFI Tablets)** | USB-C OTG powered hub + physical USB keyboard (required in BIOS before touch drivers load) + **>= 8 GB USB flash drive** |
| **USB Data Cable (for ARM Tablets)** | USB-C cable + `adb 1.0.41` / `fastboot 37.0.2` (`Google.PlatformTools`) + `u-boot-tools` (`mkimage`, not yet tested) |

---

## 2. Part A: Test in a VM / Simulator First

### Step A1 — Preview the KAIN_OS Tablet UI Simulator on Windows (`VERIFIED` host preview, NOT Linux OS)
```powershell
python tools\shot.py --profile tablet_820x1180 --screen home
python tools\simulator\kain_live_desktop.py
```
**Expected result:** Opens the Windows Tk simulator and saves `screens/tablet_820x1180_home.png` showing the split-view tablet mockup + Stylus Pad.

### Step A2 — Build & Boot Dedicated KAIN_OS Tablet in QEMU (`VERIFIED-ON-VM`)
1. **Build dual-arch Tablet images (`VERIFIED-ON-VM`, ~55s incremental):**
   ```powershell
   wsl -d Ubuntu-24.04 --cd "d:\KAIN CORP\KAIN_OS" -- bash tools/release/build_tablet_qemu.sh
   ```
2. **Boot ARM64 Portrait Tablet (`820x1180`, `VERIFIED-ON-VM`):**
   ```powershell
   python tools\qemu\qemu_bench.py --profile kain-tablet --arch aarch64 --gui
   ```
   *(Remove `--gui` to capture `images\screenshots\kain_tablet_aarch64_820x1180_qemu.png` and `evidence\phase1\kain_tablet_aarch64_serial.log`.)*
3. **Boot x86_64 Landscape Tablet (`1180x820`, `VERIFIED-ON-VM`):**
   ```powershell
   python tools\qemu\qemu_bench.py --profile kain-tablet --arch x86_64 --gui
   ```
   *(Remove `--gui` to capture `images\screenshots\kain_tablet_x86_64_1180x820_qemu.png` and `evidence\phase1\kain_tablet_x86_64_serial.log`.)*
- **Inspect generated tablet bootloader config templates (`UNVERIFIED` text files only):**
  ```powershell
  python -c "from pathlib import Path; from boot.bootloader.tablet_bootloader import build_tablet_bootloader_artifacts; print(build_tablet_bootloader_artifacts(Path('build/tablet_boot_preview')))"
  ```
**Expected result:** Both QEMU tablet variants boot to `kain-slate login: root`, report `KAIN_SHELL_LAYOUT profile=TABLET_SLATE clips=0 overlaps=0`, render the dual-pane Slate UI cleanly at `820x1180` and `1180x820`, and pass `kain-bootcheck` + `kain-sandbox`.

---

## 3. Part B: Real Hardware Reference Flow — `UNVERIFIED` (Do Not Execute Until Tablet Image Exists)

Depending on your tablet hardware, tablets boot via one of two paths:

### Path B1: x86_64 UEFI Tablet (e.g., Surface / Lenovo x86 2-in-1) — `UNVERIFIED`
1. **Confirm Target USB Drive:**
   ```powershell
   Get-Disk | Format-Table Number, FriendlyName, BusType, @{Name="SizeGB";Expression={[math]::Round($_.Size/1GB,2)}}
   ```
   Confirm `BusType` is `USB` and capacity matches your flash drive.
2. **Write Tablet UEFI ISO (once created):** Use Rufus (`GPT` + `UEFI (non CSM)`) targeting ONLY the verified USB drive number. **`[UNVERIFIED — no tablet ISO built yet]`**
3. **Enter Boot Menu / Disable Secure Boot:**
   - Connect USB keyboard + USB drive via a powered USB-C hub.
   - Power on while holding **Volume-Up** (or tapping **`F12`/`Fn+F12`** on Lenovo 2-in-1s) to enter UEFI Setup -> disable **Secure Boot** -> set USB EFI first -> save & exit (`F10`).
   - Hold **Volume-Down** (or tap **`F12`**) at power-on to pick the USB drive from Boot Menu.

### Path B2: ARM64 Tablet (U-Boot / Fastboot) — `UNVERIFIED`
1. **U-Boot SD/eMMC Image (`tablet_bootloader.py` target, `UNVERIFIED`):**
   - Compile `boot.cmd` into `boot.scr` with `mkimage -A arm64 -T script -d boot.cmd boot.scr` (requires a real board `.dtb` device tree blob and `initramfs.cpio.gz` — neither exists yet in repo).
   - Flash resulting GPT image to SD card / eMMC with explicit target verification (`lsblk` before `dd`).
2. **Fastboot ARM Tablet (`UNVERIFIED`):**
   - Reboot into bootloader (`adb reboot bootloader` or hold **Power + Volume-Down**).
   - Unlock bootloader (`fastboot flashing unlock` — **wipes all data**), then flash real device-matched `boot.img`, `dtbo.img`, `vendor_boot.img`, and `rootfs.img`.
3. **Optional Android Launcher APK Test (`KAIN_OS_Launcher.apk` — Skin only, not replacement OS):**
   ```powershell
   adb devices
   adb install -r dist\KAIN_OS_Launcher.apk
   ```
   Press Home and select **KAIN_OS** (works in Android tablet `>=600dp` layout on top of stock Android).

### Step B3 — Hardware & Recovery Checks (Once Bootable Image Exists) **`[UNVERIFIED]`**
- **Touch & Stylus Check:** Run `evtest` inside a root console and tap/draw with finger and pen to confirm `ABS_MT_POSITION_X/Y` (touch) and `BTN_TOOL_PEN` / `ABS_PRESSURE` (stylus) events reach `libinput`.
- **Keyboard Dock Check:** Attach/detach physical keyboard folio and inspect `evtest` for `SW_TABLET_MODE` switch event (dock auto-switch in Linux `kain-compositor` is currently **`MISSING`**).
- **Recovery Entry & Restore:**
  - Hold **Power + Volume-Up** during boot to enter recovery mode (per `tablet_bootloader.py` spec — hardware GPIO pin `42` is a template value and must match your real board!).
  - To return an x86 tablet to Windows: unplug USB drive, re-enable Secure Boot in UEFI if desired, and boot Windows normally.
  - To return an ARM Android tablet to stock: re-flash the manufacturer's stock `boot.img` / firmware package via `fastboot`.

---

## 4. Troubleshooting Table

| Symptom | Likely Cause | Fix |
| :--- | :--- | :--- |
| Cannot create tablet USB or boot image | No tablet kernel/rootfs/ISO pipeline exists yet | Use Part A (`kain_live_desktop.py` simulator or `--profile kain-phone` / `kain-desktop` in QEMU); build `kain_tablet_defconfig` first before hardware tests. |
| No touch response in GRUB or UEFI menu | Tablet firmware lacks GOP touch driver or hub unpowered | Plug a physical USB keyboard into a powered USB-C hub during boot. |
| Screen stuck sideways (`1280x720` clipped) | Fixed SHM size in `kain_shell.c` & missing `iio-sensor-proxy` | Needs responsive `xdg_toplevel::configure` rewrite + `iio-sensor-proxy` output rotation in `compositor/src/main.c`. |
| Stylus ignored on Linux desktop | Kernel missing Wacom/I2C-HID pen driver or compositor lacks `wlr_tablet_tool` | Bundle pen driver in kernel config and wire `wlr_tablet_tool` in `compositor/src/main.c`. |

---

## 5. Final Verification Checklist (`Tablet`)

| Check | VM (`QEMU`) | Real Tablet Hardware | Notes |
| :--- | :--- | :--- | :--- |
| Boot reached (`PID 1` + shell) | **`VERIFIED-ON-VM`** (`aarch64` & `x86_64` `kain-slate`) | **`UNVERIFIED`** | Both `Image` and `bzImage` boot to `kain-slate login: root` |
| Display (Tablet portrait `820x1180` & landscape `1180x820`) | **`VERIFIED-ON-VM`** (`clips=0 overlaps=0`, no rotation sensor) | **`UNVERIFIED`** | `kain-shell` adapts cleanly to `820x1180` & `1180x820`; `iio-sensor-proxy` missing |
| Input (Multi-touch, Stylus, Keyboard Dock) | **`MISSING`** (`qemu-xhci` USB kbd/tablet only in VM) | **`UNVERIFIED`** | Missing `wlr_touch` gestures, `wlr_tablet_tool`, `Squeekboard` |
| Wi-Fi / Bluetooth / Audio / Camera | **`MISSING`** (`eth0` wired only in VM) | **`UNVERIFIED`** | Not yet added to Buildroot image |
| Battery telemetry | **`MISSING`** | **`UNVERIFIED`** | Untested on hardware PMIC |
| Built-in apps open | **`VERIFIED-ON-VM`** (Slint `kain-shell` + 9 native Slint apps; `WebKitGTK` source unbuilt) | **`UNVERIFIED`** | `Terminal`, `Messages`, `Settings`, `Files`, `Notes`, `Phone`, `Camera`, `Clock`, `Calculator` run cleanly in `820x1180`/`1180x820` |
| Reboot works | **`VERIFIED-ON-VM`** | **`UNVERIFIED`** | Clean ACPI/QEMU shutdown & reboot |
