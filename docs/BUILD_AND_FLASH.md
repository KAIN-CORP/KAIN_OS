# KAIN_OS Build & Flash Guide (`docs/BUILD_AND_FLASH.md`)

## 1. Launch KAIN_OS Desktop / Multi-Device Shell (Windows / Linux)

```powershell
python tools/simulator/kain_live_desktop.py
```
Or run `setup.bat` / `run_kain_os.bat`.

## 2. Install Windows Dual-Boot (PC / Laptop)

1. Open **KAIN_OS** and click **⚡ Setup OS → Install Dual-Boot** (or run `python tools/setup/kain_boot_setup.py --install-dualboot`).
2. Approve the UAC Administrator prompt.
3. Restart your PC and choose **Windows** or **KAIN_OS (Horizon Takeover)** in Windows Boot Manager.
4. To restore default Windows boot: click **Remove Dual-Boot** (`Uninstall_KAIN_OS_DualBoot.ps1`).

## 3. Build & Install Android Phone / Tablet Launcher (`KAIN_OS_Launcher.apk`)

```powershell
python mobile/kain_launcher_android/build_apk.py
adb install -r dist/KAIN_OS_Launcher.apk
```
*(On Xiaomi/MIUI devices, enable **Developer options → Install via USB** or tap `KAIN_OS_Launcher.apk` in `/sdcard/Download/`.)*

## 4. Standalone Linux Buildroot / QEMU (Linux / WSL2)

```bash
make all
make qemu        # Desktop
make qemu-phone  # Phone
```
