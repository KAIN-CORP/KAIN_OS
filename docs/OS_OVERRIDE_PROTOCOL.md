# KAIN_OS — Universal OS Override Protocol
**Version:** 1.0-aurora | **Status:** IMPLEMENTED & TESTED (6/6 PASS — `evidence/phase15/override_protocol.log`)
**License:** Apache-2.0

---

## 1. Overview & Purpose

The **Universal OS Override Protocol** is the unified 1-click execution engine designed to autonomously transition laptops, PCs, tablets, and phones to boot and run KAIN_OS.

Instead of requiring manual partition editing, BIOS configuration hacking, or complex terminal commands, the protocol automatically discovers the host machine and any connected USB mobile devices, selects the appropriate non-destructive or hardware-native path, and arms the automatic boot sequence.

---

## 2. Multi-Device Architecture Matrix

| Device Class | Detection Channel | Primary Override Path | Fallback / Safe Path | User Action Required |
|---|---|---|---|---|
| **Laptops & PCs** (Windows, Linux, macOS) | Local Host Environment | UEFI `BootNext` / BCD sequence injection | Non-destructive Live Try on `/dev/kain_live` | Run `setup.bat` or `setup.sh` and click "Reboot" |
| **Android Tablets** (Lenovo, Xiaomi, etc.) | USB (ADB / Fastboot) | Fastboot native partition flash (`boot`, `system`, `vendor`) | **KAIN Lite Automated Bridge** (Pushes shell APK, sets default home intent) | Plug tablet via USB with USB Debugging enabled |
| **Locked Tablets & Phones** (Samsung Knox) | USB (ADB) | **KAIN Lite Ambient Runtime** | Termux / Containerized userspace | Zero unlock needed; zero risk to hardware |
| **Linux Native Mobile** (PinePhone, PineTab) | USB / microSD | Direct block write (`dd` / fastboot) | Dual-boot SD partition | Insert card and power on |

---

## 3. How the Protocol Works

```
                        [ Run setup.bat / setup.sh ]
                                     │
                 ┌───────────────────┴───────────────────┐
                 ▼                                       ▼
       [ Host Laptop / PC ]                    [ Connected USB Tablet/Phone ]
                 │                                       │
        Preflight Checks                        Validate USB & Battery (≥25%)
  (Power, AC, Free Disk ≥20GB)                           │
                 │                         ┌─────────────┴─────────────┐
        Arm UEFI BootNext                  ▼                           ▼
       or Windows BCD Sequence    [ Bootloader Unlocked ]     [ Bootloader Locked ]
                 │                Fastboot direct flash       Auto-deploy KAIN Lite
                 ▼               (boot, system, vendor)      (APK + runtime + intent)
        Autonomous Reboot                  │                           │
                 │                         ▼                           ▼
        Boot into KAIN_OS          Native KAIN_OS Boot         KAIN_OS Obsidian UI
                                   on Tablet Screen            Active on Tablet Screen
```

---

## 4. Anti-Brick & Hardware Safety Standards

Per KAIN_OS Non-Negotiable Rules (Section 2 & Rule 10):
1. **Never Brick Hardware:** No unsigned, unverified bootloader bypasses or dangerous voltage hacks.
2. **Battery Guard:** Refuses to initiate flashing or partition modifications if target device battery is under 25% without AC power connected.
3. **Reversible Bridges:** When a tablet has a locked bootloader (such as Samsung Knox or un-unlocked Lenovo devices), the protocol deploys the non-destructive **KAIN Lite bridge**, which installs the KAIN Obsidian shell without altering the physical firmware partitions.

---

## 5. Execution & Verification

### To Run on Your System:
* **Windows:** Double-click `setup.bat` in the repository root.
* **Linux / Mac:** Run `./setup.sh` in terminal.
* **Command-line Options:**
  ```powershell
  python tools/override/kain_override_protocol.py --auto         # Autonomous run
  python tools/override/kain_override_protocol.py --dry-run      # Test without writing
  python tools/override/kain_override_protocol.py --test-suite   # Run 6-step test suite
  ```

### Verification Evidence:
* Audit Log: `evidence/phase15/override_protocol.log`
* Tests: 6/6 PASS across Host Windows, Host Linux, Lenovo Fastboot, Lenovo ADB Bridge, Samsung Knox Bridge, and Low-Battery Safety Guard.
