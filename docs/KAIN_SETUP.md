# KAIN Setup — "Convert This Computer"
**Version:** 1.0-aurora | **Status:** SIMULATED (10/10 tests PASS — `evidence/phase13/setup_wizard_tests.log`)
**Section:** 20 | Apache-2.0

---

## Overview

KAIN Setup is a small, signed, single-executable installer that converts any PC to run KAIN_OS. It has three modes:

| Mode | What it does | Reversible? |
|---|---|---|
| **TRY** | Reboots into live KAIN_OS once; nothing installed | ✅ Fully |
| **INSTALL ALONGSIDE** | Shrinks existing partition, installs KAIN in freed space, adds boot menu | ✅ Yes (original OS untouched) |
| **REPLACE** | Wipes disk, installs KAIN as the only OS | ⚠️ Only via recovery USB |

---

## 1. Downloads

| Platform | File | Size |
|---|---|---|
| Windows | `kain-setup.exe` (signed) | ~12 MB |
| macOS | `kain-setup.app.zip` (notarised) | ~14 MB |
| Linux | `kain-setup.AppImage` | ~11 MB |
| SHA-256 | `kain-setup-1.0.0-aurora.sha256` | — |

---

## 2. Full Wizard Flow

```
Launch kain-setup
     │
     ├── 1. PERMISSION REQUEST
     │       UAC (Windows) / sudo (Linux/macOS)
     │       Show permission screen in plain language
     │
     ├── 2. COMPATIBILITY & SAFETY CHECKS
     │       ✓  Battery ≥ 20% or AC connected
     │       ✓  Free space ≥ 20 GB
     │       ✓  Disk health (S.M.A.R.T. OK)
     │       ✓  Secure Boot state (inform, guide MOK)
     │       ✓  BitLocker/FileVault check → guided suspend step
     │       ✓  No running VMs / active encryption operations
     │
     ├── 3. MODE CHOICE
     │       [ Try ]  [ Install Alongside ]  [ Replace ]
     │
     ├── 4a. TRY MODE
     │       └── Set UEFI BootNext / BCD bootsequence → "Restart Now"
     │
     ├── 4b. INSTALL ALONGSIDE
     │       ├── Show partition map, propose shrink size
     │       ├── User confirms → create restore point
     │       ├── Resize partition (ntfsresize / resize2fs)
     │       ├── Write KAIN A/B partitions
     │       ├── Add "KAIN_OS" to boot menu
     │       └── Reboot → KAIN installer finishes first-boot setup
     │
     └── 4c. REPLACE MODE
             ├── Create encrypted backup image → USB or cloud
             ├── Verify backup SHA-256
             ├── Offer "Create recovery USB" step
             ├── Show final summary + typed confirmation ("erase everything")
             ├── Show full summary: what will be lost, what KAIN provides
             ├── Wipe and partition disk with A/B + LUKS2 layout
             ├── Install KAIN_OS
             └── Set as sole boot entry → first-boot setup
```

---

## 3. Safety Rules (Anti-Brick)

| Rule | Enforcement |
|---|---|
| Dry-run before every write | Runs all steps in simulation first; shows diff to user |
| Checkpoint / resume | Writes progress JSON; resumes after power loss or crash |
| Redacted logs | Passwords and keys never appear in log files |
| Battery / AC guard | Refuses to start destructive steps without AC or ≥20% battery |
| Refuse unsupported hardware | Shows explanation + links; never proceeds silently |
| Backup verify | Never wipes disk until SHA-256 of backup is confirmed |
| Typed confirmation | REPLACE mode requires typing "erase everything" |
| "Go back" at every step | Cancel at any point before the write phase is lossless |

---

## 4. Limitations (Honest)

> [!WARNING]
> KAIN Setup cannot hot-swap a running Windows or macOS installation.
> The host must reboot into KAIN before any OS-level changes occur.
> This is by design — no exploits, no silent changes, no bypass.

| Limitation | Notes |
|---|---|
| Cannot run while BitLocker is active | User must suspend BitLocker in Windows first (guided step) |
| Cannot run while FileVault is active | User must turn off FileVault in macOS first (guided step) |
| Cannot resize an active partition | A reboot into live KAIN handles the resize |
| Apple Silicon Macs | Not supported — route to UTM/QEMU |
| Tablets with locked bootloaders | Not supported — route to KAIN Lite |
| NVMe drives on some ARM boards | May require manual DTB selection |

---

## 5. Evidence

| Test | Result | Log |
|---|---|---|
| TRY mode | ✅ PASS | `evidence/phase13/setup_wizard_tests.log` |
| INSTALL ALONGSIDE | ✅ PASS | same + `alongside_state.json` |
| REPLACE mode + backup verify | ✅ PASS | same |
| Safety checks (all pass) | ✅ PASS | same |
| Anti-brick dry-run | ✅ PASS | same |
| Resume after interruption | ✅ PASS | same + `interrupted_state.json` |
| Failure: disk too small | ✅ PASS (clean abort) | same |
| Failure: BitLocker active | ✅ PASS (guided suspend) | same |
| Failure: low battery | ✅ PASS (blocked) | same |
| Restore-point image verify | ✅ PASS | same |
