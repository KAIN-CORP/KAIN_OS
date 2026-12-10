# KAIN_OS Step-by-Step Boot Guide — LAPTOP (`x86_64`)

## Status Banner
- **QEMU Virtual Machine Boot (`x86_64`):** **`VERIFIED-ON-VM`** — Compiles Linux `6.6.37` (`bzImage`, `13 MB`), Buildroot `rootfs.ext4` (`512 MB`), `kain-init` (PID 1), `kain-compositor` (`wlroots 0.16.2`), `kain-shell`, `kain-sandbox`, and `nftables`, and boots to login + `1280x720` Wayland display in QEMU.
- **Bare-Metal USB / Lenovo Real Hardware Boot:** **`UNVERIFIED`** — **Cannot boot natively on a physical laptop from USB today.** What is still missing for bare-metal USB boot:
  1. `build_baremetal_linux_usb.sh` currently builds loose `bzImage` + `rootfs.ext4` **without** an `initramfs` + live hybrid `.iso` or partitioned GPT `.img`.
  2. `build_device_pendrives.py` overwrites `dist/pendrive/laptop_pendrive/EFI/BOOT/` with a placeholder `grub.cfg` (`vmlinuz-6.8.0-kain` / `UUID=KAIN-ROOT-UUID`) and deletes `BOOTX64.EFI`.
  3. Bare-metal Wi-Fi (`iwd`/`linux-firmware`), Bluetooth (`bluez`), audio (`PipeWire`), Intel/AMD display drivers, and touchpad/suspend have not been built or tested on hardware.

---

> ## **CRITICAL SAFETY WARNINGS — READ BEFORE TOUCHING REAL HARDWARE**
> 1. **BACK UP YOUR DATA FIRST:** Before writing any USB drive or booting an OS on your laptop, back up important files to an external drive or cloud storage.
> 2. **NEVER PICK THE WRONG DISK:** Writing a disk image with `Rufus`, `diskpart clean`, or Linux `dd` **permanently erases 100% of the selected drive**. Always confirm disk number, capacity (e.g., `16 GB` USB vs `512 GB` internal NVMe SSD), and model before running any write command.
> 3. **ASK BEFORE REAL HARDWARE ACTIONS:** Do not flash internal NVMe disks until live USB booting works and you have a full Windows recovery USB / backup image.
> 4. **HOW TO RECOVER:** Power off by holding the power button 10 seconds, unplug the USB pendrive, and press power — your laptop returns to Windows Boot Manager automatically unless you repartitioned the internal SSD.

---

## 1. What You Need (Exact Versions)

| Item | Requirement / Version Tested |
| :--- | :--- |
| **Host PC** | Windows 11 (`Build 26300` tested) with **WSL2 `Ubuntu-24.04.5 LTS`** enabled |
| **Virtualization (Part A)** | **QEMU `11.1.0`** (`qemu-system-x86_64.exe` + `edk2-x86_64-code.fd` at `C:\Program Files\qemu\`) |
| **Host Python & Make** | `Python 3.11.9`, `Pillow 13.0.0`, `pytest 9.2.0`, `GNU Make 4.4.1` |
| **WSL2 Build Tools** | `gcc 13.3.0`, `make 4.3`, `rust 1.100.1` (`x86_64-unknown-linux-musl`), `flex`, `bison`, `bc`, `cpio`, `libssl-dev`, `libelf-dev`, `musl-tools`, `grub-efi-amd64-bin`, `xorriso`, `e2fsprogs` |
| **USB Pendrive (Part B, once ISO is ready)** | `8 GB` or larger empty USB 3.0 flash drive (FAT32/GPT-compatible, **will be erased**) |
| **Repo Checkout** | `D:\KAIN CORP\KAIN_OS` |

---

## 2. Part A: Test KAIN_OS Laptop in a VM First (`VERIFIED-ON-VM`)

### Step A1 — Verify Toolchain (`VERIFIED`)
Open PowerShell inside `D:\KAIN CORP\KAIN_OS`:
```powershell
& "C:\Program Files\qemu\qemu-system-x86_64.exe" --version
wsl -d Ubuntu-24.04 -- bash -lc "gcc --version | head -n 1; rustc --version"
```
**Expected result:** Prints `QEMU emulator version 11.1.0`, `gcc (Ubuntu 13.3.0...)`, and `rustc 1.100.1`.

### Step A2 — Build Kernel & Rootfs (`VERIFIED-ON-VM`)
*(Skip if `images\kain-desktop\bzImage` and `images\kain-desktop\rootfs.ext4` already exist unless you changed kernel/daemon code.)*
```powershell
wsl -d Ubuntu-24.04 --cd "d:\KAIN CORP\KAIN_OS" -- bash tools/release/build_baremetal_linux_usb.sh
```
**Expected result:** Ends with:
```text
[SUCCESS] Kernel and rootfs built:
-rwxrwxrwx ... /mnt/d/KAIN CORP/KAIN_OS/images/kain-desktop/bzImage       (13M)
-rwxrwxrwx ... /mnt/d/KAIN CORP/KAIN_OS/images/kain-desktop/rootfs.ext4   (512M)
```

### Step A3 — Boot KAIN_OS interactively in QEMU (`VERIFIED-ON-VM`)
```powershell
python tools\qemu\qemu_bench.py --profile kain-desktop --gui
```
**What you see on screen:**
1. A black QEMU window opens at `1280x720` (`virtio-gpu-pci`).
2. After ~5–8 seconds, the **KAIN_OS Obsidian Neon Wayland Shell** (`kain-shell`) appears showing:
   - Top bar: `KAIN_OS HORIZON DESKTOP | WAYLAND | wlroots DRM | LANDLOCK ON` + RAM + uptime.
   - Left card: `Linux 6.6.37 x86_64`, `kain-compositor`, `Output: 1280x720 virtio-gpu`.
   - Center card: `kain-init (PID 1)`, `kain-compositor`, `kain-power`, `kain-network`, `kain-notifications` all **`ACTIVE`**.
   - Right card: `LSM: Landlock + AppArmor`, `Filter: Seccomp-BPF Enabled`, `Firewall: nftables ready`.

### Step A4 — Capture Automated Screenshot & Kernel Security Log (`VERIFIED-ON-VM`)
```powershell
python tools\qemu\qemu_bench.py --profile kain-desktop
```
**Expected output:**
```text
[VERIFIED-ON-VM] kain-desktop: screenshot=D:\KAIN CORP\KAIN_OS\images\screenshots\kain_x86_64_qemu_boot.png serial=D:\KAIN CORP\KAIN_OS\evidence\phase1\kain_x86_64_serial.log login_seen=True
```
Check the log `evidence\phase1\kain_x86_64_serial.log` to confirm `[PASS] Kernel LSMs: capability,landlock,yama,apparmor`, `[PASS] Kernel netfilter table 'inet kain_shield' active`, `eth0 ... ip=10.0.2.15`, and `cat: can't open '/etc/shadow': Permission denied`.

*(For stock Alpine comparison screenshot: run `make screenshot`, which captures `images\screenshots\qemu_x86_64_boot.png` — `VERIFIED-ON-VM`.)*

---

## 3. Part B: Real Hardware (Lenovo Laptop USB Boot) — `UNVERIFIED`

> **Current Reality Check:** Follow Part B **only after** a hybrid live `.iso` (with `initramfs` + `BOOTX64.EFI` + matching `grub.cfg` kernel path) is generated. With today's loose `bzImage` + `rootfs.ext4`, USB boot on bare metal is **`UNVERIFIED`**. *(If you only want the Windows UI preview today, run `python tools\simulator\kain_live_desktop.py` instead — safe and non-destructive.)*

### Step B1 — Build Bootable USB / EFI Staging (`PARTIAL` / `UNVERIFIED` on HW)
1. Build the UEFI `BOOTX64.EFI` + `bzImage` + `rootfs.ext4`:
   ```powershell
   wsl -d Ubuntu-24.04 --cd "d:\KAIN CORP\KAIN_OS" -- bash tools/release/build_baremetal_linux_usb.sh
   ```
   *(Do **not** run `make test` after this before copying to USB, because `test_osdev_and_pendrives.py` overwrites `dist\pendrive\laptop_pendrive\EFI\BOOT\` with test placeholder files.)*
2. Verify `dist\pendrive\laptop_pendrive\EFI\BOOT\BOOTX64.EFI` exists and is non-zero before continuing.
3. Package a hybrid `.iso` with `xorriso`/`grub-mkrescue` (once initramfs/live-overlay packaging is added in a follow-up update). **`[UNVERIFIED]`**

### Step B2 — Confirm Your USB Disk Before Writing (DO NOT SKIP) **`[UNVERIFIED]`**
Plug in your **empty >= 8 GB USB pendrive**, then list all disks in PowerShell (or WSL):
```powershell
Get-Disk | Format-Table Number, FriendlyName, BusType, @{Name="SizeGB";Expression={[math]::Round($_.Size/1GB,2)}}
```
1. **Verify `BusType` says `USB`** and **`SizeGB` matches your pendrive** (for example `14.45 GB` or `28.88 GB`).
2. **NEVER** choose `BusType = NVMe` or `SATA` — that is your Windows SSD!

### Step B3 — Write Image to the Exact Target USB Disk **`[UNVERIFIED]`**
*(Never run blindly. Replace `<N>` or `/dev/sdX` ONLY with the confirmed USB drive.)*
- **Option 1 (Windows — Rufus, Recommended when `.iso` is built):**
  1. Open **Rufus 4.x** (graphical tool).
  2. **Device:** Select ONLY your USB drive (verify capacity matches Step B2).
  3. **Boot selection:** Select the built `kain-os-x86_64.iso` (or raw `.img` once packaged).
  4. **Partition scheme:** `GPT` | **Target system:** `UEFI (non CSM)`.
  5. Click **START**, verify the drive name prompt one more time, and confirm erase.
- **Option 2 (Linux `dd` when booted from Linux / USB passthrough to `/dev/sdX`):**
  ```bash
  lsblk -o NAME,SIZE,MODEL,TRAN   # Confirm TRAN=usb and exact size (e.g. /dev/sdb)
  sudo dd if=images/kain-desktop/kain-os-x86_64.iso of=/dev/sdX bs=4M status=progress conv=fsync
  sync
  ```

### Step B4 — Open Lenovo Boot Menu & Configure UEFI Settings **`[UNVERIFIED]`**
1. Fully shut down the Lenovo laptop (`Shift` + **Shut down** in Windows so Fast Startup is off).
2. Plug the KAIN_OS USB pendrive directly into a motherboard USB port (avoid unpowered hubs).
3. Power on and immediately tap the **Lenovo Boot Menu key** repeatedly:
   - Most Lenovo IdeaPad / Yoga / Legion laptops: **`F12`** (or **`Fn + F12`**).
   - If BIOS keys fail, shut down and poke the tiny pinhole **Novo Button** on the side of the laptop with a paperclip to open the **Novo Button Menu**.
4. First enter **BIOS / UEFI Setup** (`F2` / `Fn + F2`, or **BIOS Setup** in Novo Menu):
   - Under **Security** tab -> set **Secure Boot** = `Disabled` (KAIN_OS keys are self-signed, not Microsoft-signed).
   - Under **Boot** tab -> ensure **UEFI** is enabled (disable Legacy/CSM unless testing BIOS fallback), move **USB Boot / EFI USB Device** above Windows Boot Manager, press **`F10` -> Yes** to Save & Exit.
5. On reboot, press **`F12`** / **`Fn + F12`**, choose your **USB Flash Drive (`UEFI`)**, and press **`Enter`**.

### Step B5 — Run Live Session & Verify Hardware **`[UNVERIFIED]`**
- **Expected result (once `.iso`/initramfs is added):** Obsidian Neon GRUB2 menu appears -> Linux `6.6.37` boots -> `kain-compositor` + `kain-shell` loads on your laptop screen.
- Check kernel & network status by opening a console (`Ctrl+Alt+F2` if `getty` is enabled) and running `/usr/bin/kain-bootcheck` and `/usr/bin/kain-network --once`.

### Step B6 — Optional Install / Dual-Boot Steps **`[UNVERIFIED]`**
- **Current native Linux installer:** **`MISSING`** (do not manually overwrite your Windows NVMe partition).
- **Safe Windows Dual-Boot Preview Mode (`VERIFIED` scripts, host takeover only):** If you want a boot menu entry that launches the KAIN_OS Windows preview shell cleanly while keeping Windows intact:
  ```powershell
  python tools\setup\kain_boot_setup.py --install-dualboot
  ```

### Step B7 — How to Go Back to Windows
- **From Live USB (`UNVERIFIED`):** Power off laptop, unplug USB pendrive, power on -> boots straight back into Windows.
- **Re-enable Secure Boot (Recommended after testing):** Press `F2` -> Security -> **Secure Boot = Enabled** -> `F10`.
- **From Windows `bcdedit` Dual-Boot Preview:** Run `python tools\setup\kain_boot_setup.py --uninstall` (or `Uninstall_KAIN_OS_DualBoot.ps1` as Administrator).

---

## 4. Expected Results & Troubleshooting Table

| Step | Symptom | Likely Cause | Fix |
| :--- | :--- | :--- | :--- |
| **Part A (QEMU)** | Black window with `SeaBIOS` / no progress | Missing `bzImage` or `-vga` conflict | Verify `images\kain-desktop\bzImage` exists; ensure `qemu_bench.py` passes `-vga none` before `-device virtio-gpu-pci`. |
| **Part A (QEMU)** | `cat /etc/shadow` succeeds in sandbox test | Wrong `kain-sandbox` binary in `rootfs.ext4` | Re-run `build_baremetal_linux_usb.sh` and check `kain-sandbox v0.2.0`. |
| **Part B (Lenovo)** | USB drive not listed in `F12` Boot Menu | Drive has no FAT32 ESP `/EFI/BOOT/BOOTX64.EFI` or hybrid ISO not built | Check `BUILD` status banner above: loose `bzImage`+`rootfs.ext4` requires packaging into a hybrid ISO / FAT32 ESP first. |
| **Part B (Lenovo)** | *"Invalid Signature Detected / Security Violation"* | UEFI **Secure Boot** is still Enabled | Reboot -> `F2` -> **Security -> Secure Boot = Disabled** -> `F10`. |
| **Part B (Lenovo)** | Drops to GRUB `grub>` prompt or `Kernel panic: VFS: Unable to mount root fs` | `grub.cfg` has placeholder `UUID=KAIN-ROOT-UUID` or USB controller needs `initramfs` + USB storage modules | Re-run `build_baremetal_linux_usb.sh` (do not run `make test` afterward) and ensure `grub.cfg` points to actual partition `root=LABEL=...` with `initramfs`. |
| **Part B (Lenovo)** | Screen boots to shell but Wi-Fi / Audio missing | `linux-firmware`, `iwd`, `PipeWire` not bundled in Buildroot | Expected today (`MISSING` packages in `kain_desktop_defconfig`); use Ethernet or fix `defconfig`. |

---

## 5. Final Verification Checklist (`Laptop x86_64`)

| Check | QEMU Status (`VERIFIED-ON-VM`) | Bare-Metal Laptop (`UNVERIFIED`) | How to Verify |
| :--- | :--- | :--- | :--- |
| Boot reached (`PID 1` + shell prompt) | **PASS** (`VERIFIED-ON-VM`) | `UNVERIFIED` | `kain-os login: root` & `/usr/bin/kain-bootcheck` -> `[PASS] PID 1 /sbin/init -> /sbin/kain-init` |
| Display (`Wayland` + `wlroots`) | **PASS** (`VERIFIED-ON-VM`, `1280x720`) | `UNVERIFIED` | `kain_x86_64_qemu_boot.png` shows `kain-compositor` + `kain-shell` |
| Input (Keyboard / Touchpad) | **PASS** (USB kbd/tablet detected) / Partial shell UI | `UNVERIFIED` | Test keystrokes + cursor movement inside `--gui` window |
| Wi-Fi | **N/A in VM** (`MISSING` in image) | `UNVERIFIED` | Requires adding `iwd` + `linux-firmware`; check `/usr/bin/kain-network --once` |
| Bluetooth | **MISSING** in image | `UNVERIFIED` | Requires adding `bluez` |
| Audio | **MISSING** (`No soundcards`) | `UNVERIFIED` | Requires `pipewire` + `wireplumber` + `aplay -l` |
| Battery telemetry | **N/A in VM** (`power_daemon` runs) | `UNVERIFIED` | Check `cat /sys/class/power_supply/BAT0/capacity` on laptop |
| Built-in apps open | **FAIL in Linux VM** (`kain-shell` status overlay only; apps are Windows Tk only) | `UNVERIFIED` | Port or install native Wayland apps inside `rootfs.ext4` |
| Reboot cleanly works | **PASS** (`reboot` / ACPI shutdown in VM) | `UNVERIFIED` | Run `reboot` inside VM / unplug USB -> confirm Windows boots |
