#!/usr/bin/env python3
"""
kain_daily_sprint.py — Unattended Daily 09:00-21:00 Engineering Sprint & Gap Tracker.

Runs incremental build/freshness checks, unit & pendrive tests, optional QEMU VM
verification, and deterministically updates:
  - evidence/automation/sprint_state.json
  - evidence/automation/sprint_history.jsonl
  - docs/REMAINING_GAPS.md

Apache-2.0 | KAIN CORP
"""

from __future__ import annotations

import argparse
import ctypes
import json
import os
import re
import shutil
import subprocess
import sys
import time
from dataclasses import asdict, dataclass
from datetime import datetime, time as dt_time
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parents[2]
DEFAULT_LOCK_PATH = ROOT_DIR / "build" / "automation" / "sprint.lock"
DEFAULT_STATE_PATH = ROOT_DIR / "evidence" / "automation" / "sprint_state.json"
DEFAULT_HISTORY_PATH = ROOT_DIR / "evidence" / "automation" / "sprint_history.jsonl"
DEFAULT_GAPS_PATH = ROOT_DIR / "docs" / "REMAINING_GAPS.md"

WINDOW_START = dt_time(9, 0)
WINDOW_END = dt_time(21, 0)

LAYOUT_RE = re.compile(
    r"KAIN_SHELL_LAYOUT\s+profile=(\S+)\s+size=(\d+)x(\d+)\s+rects=(\d+)\s+clips=(\d+)\s+overlaps=(\d+)"
)


@dataclass(frozen=True)
class ProfileSpec:
    profile: str
    arch: str
    qemu_profile: str
    qemu_args: tuple[str, ...]
    serial_log_rel: str
    screenshot_rel: str
    expected_layout_profile: str
    expected_res: str


VM_PROFILE_SPECS: tuple[ProfileSpec, ...] = (
    ProfileSpec(
        profile="kain-desktop",
        arch="x86_64",
        qemu_profile="kain-desktop",
        qemu_args=("--profile", "kain-desktop"),
        serial_log_rel="evidence/phase1/kain_x86_64_serial.log",
        screenshot_rel="images/screenshots/kain_x86_64_qemu_boot.png",
        expected_layout_profile="LAPTOP_HORIZON",
        expected_res="1280x720",
    ),
    ProfileSpec(
        profile="kain-live-uefi",
        arch="x86_64",
        qemu_profile="kain-live-uefi",
        qemu_args=("--profile", "kain-live-uefi"),
        serial_log_rel="evidence/phase1/kain_live_uefi_serial.log",
        screenshot_rel="images/screenshots/kain_live_uefi_ovmf.png",
        expected_layout_profile="LAPTOP_HORIZON",
        expected_res="1366x768",
    ),
    ProfileSpec(
        profile="kain-tablet-aarch64",
        arch="aarch64",
        qemu_profile="kain-tablet",
        qemu_args=("--profile", "kain-tablet", "--arch", "aarch64"),
        serial_log_rel="evidence/phase1/kain_tablet_aarch64_serial.log",
        screenshot_rel="images/screenshots/kain_tablet_aarch64_820x1180_qemu.png",
        expected_layout_profile="TABLET_SLATE",
        expected_res="820x1180",
    ),
    ProfileSpec(
        profile="kain-tablet-x86_64",
        arch="x86_64",
        qemu_profile="kain-tablet",
        qemu_args=("--profile", "kain-tablet", "--arch", "x86_64"),
        serial_log_rel="evidence/phase1/kain_tablet_x86_64_serial.log",
        screenshot_rel="images/screenshots/kain_tablet_x86_64_1180x820_qemu.png",
        expected_layout_profile="TABLET_SLATE",
        expected_res="1180x820",
    ),
    ProfileSpec(
        profile="kain-phone",
        arch="aarch64",
        qemu_profile="kain-phone",
        qemu_args=("--profile", "kain-phone"),
        serial_log_rel="evidence/phase1/kain_aarch64_serial.log",
        screenshot_rel="images/screenshots/kain_aarch64_phone_qemu.png",
        expected_layout_profile="PHONE_PULSE",
        expected_res="768x1280",
    ),
    ProfileSpec(
        profile="kain-tv",
        arch="x86_64",
        qemu_profile="kain-tv",
        qemu_args=("--profile", "kain-tv"),
        serial_log_rel="evidence/phase1/kain_tv_x86_64_serial.log",
        screenshot_rel="images/screenshots/kain_tv_x86_64_1920x1080_qemu.png",
        expected_layout_profile="TV_10FT",
        expected_res="1920x1080",
    ),
)


def is_within_window(now: datetime | None = None) -> bool:
    """Return True when local time is in [09:00, 21:00)."""
    current = now or datetime.now()
    t = current.time()
    return WINDOW_START <= t < WINDOW_END


def is_pid_alive(pid: int) -> bool:
    """Check whether a process ID is currently alive on Windows or POSIX."""
    if pid <= 0:
        return False
    if sys.platform == "win32":
        PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
        STILL_ACTIVE = 259
        kernel32 = ctypes.windll.kernel32
        handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, int(pid))
        if not handle:
            err = ctypes.GetLastError()
            # ERROR_ACCESS_DENIED (5) means a live process exists that we can't open
            return err == 5
        try:
            exit_code = ctypes.c_ulong(0)
            if kernel32.GetExitCodeProcess(handle, ctypes.byref(exit_code)):
                return exit_code.value == STILL_ACTIVE
            return True
        finally:
            kernel32.CloseHandle(handle)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False
    return True


def acquire_lock(lock_path: Path = DEFAULT_LOCK_PATH) -> tuple[bool, dict[str, Any]]:
    """Acquire an exclusive PID lockfile; reclaim stale locks safely."""
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "pid": os.getpid(),
        "started_at": datetime.now().astimezone().isoformat(timespec="seconds"),
    }
    for _ in range(2):
        try:
            fd = os.open(str(lock_path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            try:
                os.write(fd, json.dumps(payload, indent=2).encode("utf-8"))
            finally:
                os.close(fd)
            return True, payload
        except FileExistsError:
            existing: dict[str, Any] = {}
            try:
                existing = json.loads(lock_path.read_text(encoding="utf-8"))
            except Exception:
                existing = {}
            existing_pid = int(existing.get("pid", 0) or 0)
            if existing_pid > 0 and existing_pid != os.getpid() and is_pid_alive(existing_pid):
                return False, existing
            # Stale or unreadable lock: remove and retry once
            try:
                lock_path.unlink(missing_ok=True)
            except OSError:
                return False, existing
    return False, {}


def release_lock(lock_path: Path = DEFAULT_LOCK_PATH) -> None:
    """Release lockfile only if owned by the current PID (or unreadable)."""
    if not lock_path.exists():
        return
    try:
        data = json.loads(lock_path.read_text(encoding="utf-8"))
        owner_pid = int(data.get("pid", 0) or 0)
        if owner_pid not in (0, os.getpid()):
            return
    except Exception:
        pass
    try:
        lock_path.unlink(missing_ok=True)
    except OSError:
        pass


def append_history(history_path: Path, entry: dict[str, Any]) -> None:
    history_path.parent.mkdir(parents=True, exist_ok=True)
    with open(history_path, "a", encoding="utf-8") as fp:
        fp.write(json.dumps(entry, sort_keys=True) + "\n")


def _newest_mtime(paths: list[Path]) -> float:
    newest = 0.0
    for p in paths:
        if p.is_file():
            newest = max(newest, p.stat().st_mtime)
        elif p.is_dir():
            for child in p.rglob("*"):
                if child.is_file():
                    newest = max(newest, child.stat().st_mtime)
    return newest


def check_apk_freshness(root_dir: Path = ROOT_DIR) -> dict[str, Any]:
    apk_path = root_dir / "dist" / "KAIN_OS_Launcher.apk"
    sources = [
        root_dir / "mobile" / "kain_launcher_android" / "build_apk.py",
        root_dir / "mobile" / "kain_launcher_android" / "app" / "src" / "main",
    ]
    src_mtime = _newest_mtime(sources)
    exists = apk_path.is_file() and apk_path.stat().st_size > 0
    stale = (not exists) or (src_mtime > apk_path.stat().st_mtime)
    return {
        "path": str(apk_path.relative_to(root_dir)).replace("\\", "/"),
        "exists": exists,
        "size_bytes": apk_path.stat().st_size if exists else 0,
        "stale": stale,
    }


def check_pendrive_freshness(root_dir: Path = ROOT_DIR) -> dict[str, Any]:
    laptop_sums = root_dir / "dist" / "pendrive" / "laptop_pendrive" / "SHA256SUMS"
    phone_sums = root_dir / "dist" / "pendrive" / "phone_pendrive" / "SHA256SUMS"
    phone_sig = root_dir / "dist" / "pendrive" / "phone_pendrive" / "fastboot_images" / "SHA256SUMS.sig"
    exists = laptop_sums.is_file() and phone_sums.is_file() and phone_sig.is_file()
    oldest_out = min(
        (p.stat().st_mtime for p in (laptop_sums, phone_sums, phone_sig) if p.is_file()),
        default=0.0,
    )
    sources = [
        root_dir / "tools" / "release" / "build_device_pendrives.py",
        root_dir / "boot" / "bootloader" / "mobile_aosp_fastboot.py",
        root_dir / "boot" / "bootloader" / "desktop_grub2.py",
        root_dir / "dist" / "KAIN_OS_Launcher.apk",
    ]
    src_mtime = _newest_mtime(sources)
    stale = (not exists) or (src_mtime > oldest_out)
    return {
        "exists": exists,
        "laptop_sha256sums": laptop_sums.is_file(),
        "phone_sha256sums": phone_sums.is_file(),
        "phone_fastboot_sig": phone_sig.is_file(),
        "stale": stale,
    }


def check_image_freshness(root_dir: Path = ROOT_DIR) -> dict[str, dict[str, Any]]:
    src_mtime = _newest_mtime([
        root_dir / "apps" / "slint" / "crates",
        root_dir / "compositor" / "src",
        root_dir / "services" / "init" / "src",
        root_dir / "build" / "board" / "post-build.sh",
    ])
    targets: dict[str, tuple[Path, Path, str]] = {
        "desktop": (
            root_dir / "images" / "kain-desktop" / "bzImage",
            root_dir / "images" / "kain-desktop" / "rootfs.ext4",
            "tools/release/build_baremetal_linux_usb.sh",
        ),
        "phone": (
            root_dir / "images" / "kain-phone" / "Image",
            root_dir / "images" / "kain-phone" / "rootfs.ext4",
            "tools/release/build_arm64_phone_qemu.sh",
        ),
        "tablet_aarch64": (
            root_dir / "images" / "kain-tablet" / "aarch64" / "Image",
            root_dir / "images" / "kain-tablet" / "aarch64" / "rootfs.ext4",
            "tools/release/build_tablet_qemu.sh",
        ),
        "tablet_x86_64": (
            root_dir / "images" / "kain-tablet" / "x86_64" / "bzImage",
            root_dir / "images" / "kain-tablet" / "x86_64" / "rootfs.ext4",
            "tools/release/build_tablet_qemu.sh",
        ),
        "tv_x86_64": (
            root_dir / "images" / "kain-tv" / "x86_64" / "bzImage",
            root_dir / "images" / "kain-tv" / "x86_64" / "rootfs.ext4",
            "tools/release/build_tv_qemu.sh",
        ),
    }
    report: dict[str, dict[str, Any]] = {}
    for name, (kernel_p, rootfs_p, script_rel) in targets.items():
        present = kernel_p.is_file() and rootfs_p.is_file()
        img_mtime = rootfs_p.stat().st_mtime if rootfs_p.is_file() else 0.0
        report[name] = {
            "present": present,
            "kernel": str(kernel_p.relative_to(root_dir)).replace("\\", "/"),
            "rootfs": str(rootfs_p.relative_to(root_dir)).replace("\\", "/"),
            "rootfs_mb": round(rootfs_p.stat().st_size / (1024 * 1024), 1) if rootfs_p.is_file() else 0.0,
            "stale": (not present) or (src_mtime > img_mtime),
            "rebuild_script": script_rel,
        }
    return report


def check_wsl2_available() -> bool:
    if sys.platform != "win32":
        return False
    wsl = shutil.which("wsl.exe") or shutil.which("wsl")
    if not wsl:
        return False
    try:
        res = subprocess.run(
            [wsl, "-l", "-q"],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            timeout=10,
            check=False,
        )
        out = res.stdout.decode("utf-16-le", errors="ignore") + res.stdout.decode("utf-8", errors="ignore")
        return res.returncode == 0 and "Ubuntu-24.04" in out
    except Exception:
        return False


def scan_vm_evidence(root_dir: Path = ROOT_DIR) -> dict[str, dict[str, Any]]:
    """Inspect on-disk serial logs and screenshots for every QEMU profile."""
    results: dict[str, dict[str, Any]] = {}
    for spec in VM_PROFILE_SPECS:
        ser_path = root_dir / spec.serial_log_rel
        png_path = root_dir / spec.screenshot_rel
        ser_exists = ser_path.is_file() and ser_path.stat().st_size > 0
        png_exists = png_path.is_file() and png_path.stat().st_size > 0
        layout_line = ""
        layout_ok = False
        actual_profile = ""
        actual_res = ""
        clips = -1
        overlaps = -1
        if ser_exists:
            txt = ser_path.read_text(encoding="utf-8", errors="ignore")
            matches = LAYOUT_RE.findall(txt)
            if matches:
                prof, w, h, rects, c_s, o_s = matches[-1]
                clips, overlaps = int(c_s), int(o_s)
                actual_profile = prof
                actual_res = f"{w}x{h}"
                layout_line = (
                    f"KAIN_SHELL_LAYOUT profile={prof} size={w}x{h} "
                    f"rects={rects} clips={clips} overlaps={overlaps}"
                )
                layout_ok = (
                    clips == 0
                    and overlaps == 0
                    and prof == spec.expected_layout_profile
                    and actual_res == spec.expected_res
                )
        verified_vm = ser_exists and png_exists and layout_ok
        results[spec.profile] = {
            "profile": spec.profile,
            "arch": spec.arch,
            "status": "VERIFIED-ON-VM" if verified_vm else "UNVERIFIED",
            "hardware_status": "UNVERIFIED",
            "serial_log": spec.serial_log_rel,
            "serial_exists": ser_exists,
            "screenshot": spec.screenshot_rel,
            "screenshot_exists": png_exists,
            "layout_line": layout_line,
            "layout_ok": layout_ok,
            "actual_profile": actual_profile,
            "actual_res": actual_res,
            "clips": clips,
            "overlaps": overlaps,
        }
    return results


def _count_tasks(root_dir: Path) -> dict[str, int]:
    tasks_path = root_dir / "TASKS.jsonl"
    if not tasks_path.is_file():
        return {"total": 0, "done": 0}
    total = 0
    done = 0
    for line in tasks_path.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
            total += 1
            if str(obj.get("status", "")).upper() == "DONE":
                done += 1
        except json.JSONDecodeError:
            continue
    return {"total": total, "done": done}


def _run_subprocess(
    cmd: list[str],
    cwd: Path,
    timeout_sec: int,
    label: str,
) -> dict[str, Any]:
    t0 = time.monotonic()
    print(f"[SPRINT] Running {label}: {' '.join(cmd)}")
    try:
        res = subprocess.run(
            cmd,
            cwd=str(cwd),
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout_sec,
            check=False,
        )
        dur = round(time.monotonic() - t0, 2)
        if res.stdout:
            print(res.stdout.rstrip())
        if res.stderr:
            print(res.stderr.rstrip(), file=sys.stderr)
        return {
            "label": label,
            "returncode": res.returncode,
            "ok": res.returncode == 0,
            "duration_sec": dur,
            "stdout_tail": "\n".join(res.stdout.splitlines()[-12:]),
            "stderr_tail": "\n".join(res.stderr.splitlines()[-12:]),
        }
    except subprocess.TimeoutExpired:
        dur = round(time.monotonic() - t0, 2)
        print(f"[SPRINT] TIMEOUT ({timeout_sec}s) in {label}", file=sys.stderr)
        return {
            "label": label,
            "returncode": 124,
            "ok": False,
            "duration_sec": dur,
            "stdout_tail": "",
            "stderr_tail": f"Timed out after {timeout_sec}s",
        }


def generate_remaining_gaps_markdown(state: dict[str, Any]) -> str:
    """Deterministically generate docs/REMAINING_GAPS.md from verified sprint state."""
    vm_profiles: dict[str, dict[str, Any]] = state.get("vm_profiles", {})
    pytest_info: dict[str, Any] = state.get("pytest", {})
    apk_info: dict[str, Any] = state.get("artifacts", {}).get("apk", {})
    pendrive_info: dict[str, Any] = state.get("artifacts", {}).get("pendrive", {})
    images_info: dict[str, Any] = state.get("artifacts", {}).get("images", {})

    lines = [
        "# KAIN_OS Honest Remaining Gaps Report",
        "",
        f"> **Last Verified Sprint Run:** `{state.get('last_run_at', 'unknown')}`  ",
        f"> **Pytest Gate (`make test`):** `{pytest_info.get('summary', 'not run')}`  ",
        "> **Physical Hardware Status (`VERIFIED-ON-HARDWARE`):** **None (0%) across Laptop, Tablet, Phone, and TV.**",
        "",
        "---",
        "",
        "## 1. Current Verified Baseline (`VERIFIED-ON-VM` vs `UNVERIFIED-ON-HARDWARE`)",
        "",
        "| Target Profile | Arch | VM Status | Hardware Status | Layout & Resolution | Evidence on Disk |",
        "| :--- | :--- | :---: | :---: | :--- | :--- |",
    ]
    for p in VM_PROFILE_SPECS:
        info = vm_profiles.get(p.profile, {})
        vm_status = info.get("status", "UNVERIFIED")
        hw_status = info.get("hardware_status", "UNVERIFIED")
        layout = info.get("layout_line") or f"Expected `{p.expected_layout_profile}` `{p.expected_res}`"
        ev = f"`{p.serial_log_rel}` + `{p.screenshot_rel}`"
        lines.append(
            f"| **{p.profile}** | `{p.arch}` | `{vm_status}` | `{hw_status}` | `{layout}` | {ev} |"
        )

    lines.extend([
        "",
        f"- **Android Launcher APK (`{apk_info.get('path', 'dist/KAIN_OS_Launcher.apk')}`):** "
        f"`{'PRESENT' if apk_info.get('exists') else 'MISSING'}` ({apk_info.get('size_bytes', 0)} bytes, user-space skin on stock Android).",
        f"- **Pendrive Artifacts (`dist/pendrive/`):** "
        f"`{'READY' if pendrive_info.get('exists') else 'INCOMPLETE'}` "
        f"(Laptop `SHA256SUMS`: `{pendrive_info.get('laptop_sha256sums', False)}`, "
        f"Phone `SHA256SUMS`: `{pendrive_info.get('phone_sha256sums', False)}`, "
        f"Ed25519 `.sig`: `{pendrive_info.get('phone_fastboot_sig', False)}`).",
        f"- **Staged OS Images (`images/`):** "
        + ", ".join(
            f"`{k}`={'OK' if v.get('present') else 'MISSING'} ({v.get('rootfs_mb', 0)} MB)"
            for k, v in sorted(images_info.items())
        ),
        "",
        "---",
        "",
        "## 2. Incomplete OS Subsystems (Code / Buildroot / Integration Gaps)",
        "",
        "1. **Cellular Telephony & Emergency Calling (`ModemManager` / `oFono` / VoLTE / 112/911):** "
        "No `ModemManager`, `oFono`, `libqmi`, `mmsd`, carrier IMS/VoLTE profile, or certified `112`/`911` emergency calling exists in `rootfs.ext4`. `kain-phone` and `kain-messages` honestly expose `[MODEM SIM]` fallback when no hardware WWAN exists.",
        "2. **Android App Runtime (`Waydroid` / Binder IPC):** "
        "`CONFIG_ANDROID_BINDER_IPC`, LXC container plumbing, and Waydroid/ART images are not built into `kain_phone_defconfig` or `kain_desktop_defconfig`.",
        "3. **Verified Boot (`dm-verity`) & Full-Disk Encryption (`LUKS2` TPM2 Unlock):** "
        "QEMU rootfs mounts read-write ext4 (`live_init` uses OverlayFS for live USB), without a `dm-verity` root hash tree, UEFI Secure Boot `MOK`/`sbctl` enrollment, or initramfs `LUKS2` TPM2 auto-unlock.",
        "4. **Runtime Sandboxing & Portal Wiring (`xdg-desktop-portal` + `kain-sandbox`):** "
        "`kain-sandbox` (`Landlock ABI v3` + `libseccomp` + namespaces) is verified via CLI, but `kain-shell` / `kain-compositor` do not yet automatically wrap every launched app through `kain-sandbox`, and `xdg-desktop-portal` D-Bus permission prompts are not wired.",
        "5. **Touch Input, Stylus, On-Screen Keyboard & Auto-Rotation:** "
        "Missing `wlr_touch` multi-touch gestures, `wlr_tablet_tool` stylus pressure/tilt routing, `SW_TABLET_MODE` keyboard-dock switching in `compositor/src/main.c`, `squeekboard`/`maliit` (`text-input-v3`) touch IME, and `iio-sensor-proxy` accelerometer rotation.",
        "6. **Bare-Metal NVMe Installer & Production A/B OTA:** "
        "No Linux graphical NVMe partitioner (`parted`/`mkfs.vfat`/`cryptsetup` A/B layout); `kain-update` currently uses QEMU `/var/kain-update/slot-metadata.toml` fallback without HTTP/TLS delta download or real `grubenv`/NVMe block flashing.",
        "7. **System Services & Accessibility (`AT-SPI2` / `whisper.cpp` / `PipeWire` Mixer / `KAIN Continuum`):** "
        "`AT-SPI2` Orca/Piper TTS screen reader and local `whisper.cpp` captions are not staged in Buildroot; `kain-power` deep-sleep S3/S0ix suspend, `org.freedesktop.Notifications` IPC, UnifiedPush, interactive `iwd`/`bluetoothctl` pairing UI in `kain-settings`, `libcamera` viewfinder, and native Linux `KAIN Continuum` mDNS/QUIC daemon remain incomplete.",
        "8. **Secondary Productivity Suite (Host Python/Tk Only):** "
        "Apps such as `Mail`, `Calendar`, `Docs`, `Sheets`, `Slides`, `Music`, `Maps`, `Store`, `Health`, `Reader`, `Weather`, and `Shield GUI` exist only in the Windows host simulator (`tools/simulator/kain_live_desktop.py`) and are not native Linux Wayland apps.",
        "",
        "---",
        "",
        "## 3. TV / HDMI-CEC / 4K@120Hz Gaming Gaps",
        "",
        "1. **Physical HDMI-CEC (`/dev/cec0`):** QEMU `virtio-gpu-pci` exposes no CEC adapter; `kain-shell` TV mode honestly reports `HDMI-CEC: N/A (QEMU virtio)`. Real `libcec` / `cec-ctl` remote pass-through requires physical HDMI hardware.",
        "2. **4K@120Hz, VRR (FreeSync/G-Sync) & HDR10/Dolby Vision:** QEMU renders via software `pixman` (`1920x1080`). Real 4K@120Hz DRM atomic modeset, VRR, and HDR10 metadata require bare-metal AMD/Intel/NVIDIA GPU drivers and HDMI 2.1 display sink validation.",
        "3. **KAIN Cast Receiver & Gaming Store:** Chromecast/AirPlay 2 receiver (`KAIN Cast`), Steam Flatpak + Proton + Vulkan gaming mode, and Wi-Fi Direct phone-to-TV screen mirroring are documented in `docs/KAIN_TV.md` as `PLANNED` / unimplemented.",
        "4. **Hardware Gamepad & IR Remote Testing:** Only `usb-kbd` D-pad arrow/Enter navigation is verified in QEMU; `libinput` gamepads (Xbox/DualSense) and IR/BLE TV remotes are untested on physical hardware.",
        "",
        "---",
        "",
        "## 4. Pending `VERIFIED-ON-HARDWARE` Checks (Require Physical Devices)",
        "",
        "1. **Laptop Bare-Metal Live USB (`kain-os-x86_64-live.img`):** Boot on physical target (e.g., Lenovo `83KF`) to validate Intel `Arc 140T` (`i915`/`xe`), `BE200` Wi-Fi (`8086:272B`), Bluetooth (`ibt-0190-0291`), SOF ALC287 audio, I2C touchpad, ACPI lid/battery/thermal, and `kain-hwreport` export.",
        "2. **Physical Tablet (`x86_64` 2-in-1 or `ARM64` Slate):** Board `.dtb` / UEFI USB boot, capacitive touchscreen, active stylus, and accelerometer verification.",
        "3. **Physical Unlockable Reference Phone (e.g., Pixel 3a/7/8, OnePlus 6, Fairphone 5, PinePhone):** Run `pmbootstrap` / official unlocked fastboot with owner backup + explicit confirmation, test DSI panel, modem/SIM/VoLTE, audio UCM2, camera ISP, and battery PMIC.",
        "4. **Physical TV / HTPC (`x86_64` Mini-PC or SBC):** Boot TV profile over HDMI on a living-room 1080p/4K television to validate audio over HDMI, CEC remote keys, and GPU modesetting.",
        "",
        "---",
        "",
        "## 5. Vendor / Carrier / Platform Bootloader Lock Limitations (R3 Policy)",
        "",
        "KAIN_OS uses **sanctioned mechanisms only** (`mobile/sanctioned_deploy.py`, `docs/PHONE_MULTI_OS_GUIDE.md`) and **never** attempts bootloader exploits, EDL/BROM bypasses, or DRM circumvention:",
        "",
        "- **Samsung Galaxy (US/Canada Snapdragon & Knox):** OEM Unlock is omitted on US/Canada Snapdragon units; unlocking international Exynos models permanently trips the hardware **Knox e-fuse (`0x0 -> 0x1`)**, disabling Samsung Pay/Pass/Secure Folder. Locked units must use `KAIN_OS_Launcher.apk` (`apk_launcher_container`).",
        "- **Huawei / Honor (Post-2018):** Official bootloader unlock code program is discontinued; bare-metal alternate OS replacement is blocked.",
        "- **Apple iPhone / iPad (`iOS` / `iPadOS`):** Hardware Secure Enclave + iBoot verified boot chain does not allow third-party bare-metal bootloaders; use KAIN Web / PWA.",
        "- **Carrier-Locked Pixel / Motorola (Verizon, AT&T, etc.):** Carrier policy disables `OEM unlocking` in Developer Options.",
        "- **Xiaomi / HyperOS:** Requires official Mi Unlock account approval and mandatory wait periods; unapproved units stay on `KAIN_OS_Launcher.apk`.",
        "- **Widevine L1 & Play Integrity:** Even on factory-unlocked phones, unlocking the bootloader typically downgrades DRM to Widevine **L3** and fails `MEETS_STRONG_INTEGRITY`.",
        "- **Synthetic Fastboot Staging Stubs:** `dist/pendrive/phone_pendrive/fastboot_images/` holds signed staging stubs for packaging/Ed25519 verification only (guarded by `--allow-stub-flash`), not a bootable device ROM.",
        "",
    ])
    return "\n".join(lines)


def _should_verify_vm(
    verify_vm_flag: bool,
    state_path: Path,
    vm_interval_hours: float,
) -> bool:
    if verify_vm_flag:
        return True
    if not state_path.is_file():
        return True
    try:
        prev = json.loads(state_path.read_text(encoding="utf-8"))
        last_vm = prev.get("last_vm_verified_at")
        if not last_vm:
            return True
        prev_dt = datetime.fromisoformat(last_vm)
        elapsed_hours = (datetime.now().astimezone() - prev_dt).total_seconds() / 3600.0
        return elapsed_hours >= vm_interval_hours
    except Exception:
        return True


def run_sprint(
    *,
    force: bool = False,
    verify_vm: bool = False,
    dry_run: bool = False,
    rebuild_stale: bool = False,
    vm_interval_hours: float = 6.0,
    root_dir: Path = ROOT_DIR,
    lock_path: Path = DEFAULT_LOCK_PATH,
    state_path: Path = DEFAULT_STATE_PATH,
    history_path: Path = DEFAULT_HISTORY_PATH,
    gaps_path: Path = DEFAULT_GAPS_PATH,
    now: datetime | None = None,
    skip_pytest_in_dry_run: bool = True,
) -> tuple[int, dict[str, Any]]:
    current_dt = now or datetime.now().astimezone()
    run_ts = current_dt.isoformat(timespec="seconds")
    window_active = is_within_window(current_dt)

    # 1. Time-window guard (09:00-21:00 local)
    if not force and not window_active:
        outcome = {
            "timestamp": run_ts,
            "status": "SKIPPED_OUTSIDE_WINDOW",
            "window_active": False,
            "forced": False,
            "dry_run": dry_run,
            "reason": "Local time is outside 09:00-21:00 window (pass --force to override).",
        }
        if not dry_run:
            append_history(history_path, outcome)
        print(f"[SPRINT] SKIPPED_OUTSIDE_WINDOW ({run_ts})")
        return 0, outcome

    # 2. Exclusive PID lockfile guard
    if not dry_run:
        acquired, holder = acquire_lock(lock_path)
        if not acquired:
            outcome = {
                "timestamp": run_ts,
                "status": "SKIPPED_ALREADY_RUNNING",
                "window_active": window_active,
                "forced": force,
                "dry_run": False,
                "holder": holder,
            }
            append_history(history_path, outcome)
            print(f"[SPRINT] SKIPPED_ALREADY_RUNNING (holder={holder})")
            return 0, outcome

    try:
        actions_taken: list[str] = []
        planned_actions: list[str] = []

        # 3. Complete repository test gate (must match the public `make test` gate)
        if dry_run and skip_pytest_in_dry_run:
            pytest_result = {
                "ok": True,
                "returncode": 0,
                "duration_sec": 0.0,
                "summary": "planned (dry-run)",
            }
            planned_actions.append("pytest tests -q")
        else:
            py_res = _run_subprocess(
                [sys.executable, "-m", "pytest", "tests", "-q"],
                cwd=root_dir,
                timeout_sec=300,
                label="pytest",
            )
            last_line = py_res["stdout_tail"].splitlines()[-1] if py_res["stdout_tail"] else f"rc={py_res['returncode']}"
            pytest_result = {
                "ok": py_res["ok"],
                "returncode": py_res["returncode"],
                "duration_sec": py_res["duration_sec"],
                "summary": last_line,
            }
            actions_taken.append(f"pytest:{last_line}")

        # 4. Artifact freshness: APK + Pendrives
        apk_info = check_apk_freshness(root_dir)
        if apk_info["stale"]:
            if dry_run:
                planned_actions.append("rebuild dist/KAIN_OS_Launcher.apk via mobile/kain_launcher_android/build_apk.py")
            else:
                apk_res = _run_subprocess(
                    [sys.executable, "mobile/kain_launcher_android/build_apk.py"],
                    cwd=root_dir,
                    timeout_sec=180,
                    label="build_apk",
                )
                actions_taken.append(f"rebuild_apk:ok={apk_res['ok']}")
                apk_info = check_apk_freshness(root_dir)

        pendrive_info = check_pendrive_freshness(root_dir)
        if pendrive_info["stale"]:
            if dry_run:
                planned_actions.append("rebuild dist/pendrive/ via tools/release/build_device_pendrives.py")
            else:
                pd_res = _run_subprocess(
                    [sys.executable, "tools/release/build_device_pendrives.py"],
                    cwd=root_dir,
                    timeout_sec=180,
                    label="build_pendrives",
                )
                actions_taken.append(f"rebuild_pendrives:ok={pd_res['ok']}")
                pendrive_info = check_pendrive_freshness(root_dir)

        # 5. Staged OS image freshness (+ optional incremental WSL2 rebuild)
        images_info = check_image_freshness(root_dir)
        stale_images = [k for k, v in images_info.items() if v["stale"]]
        wsl_ok = check_wsl2_available()
        if stale_images and rebuild_stale:
            if dry_run:
                planned_actions.append(f"wsl2 incremental rebuild for: {', '.join(stale_images)}")
            elif wsl_ok:
                ran_scripts: set[str] = set()
                for name in stale_images:
                    script_rel = images_info[name]["rebuild_script"]
                    if script_rel in ran_scripts:
                        continue
                    ran_scripts.add(script_rel)
                    wsl_bin = shutil.which("wsl.exe") or "wsl"
                    reb = _run_subprocess(
                        [wsl_bin, "-d", "Ubuntu-24.04", "--cd", str(root_dir), "--", "bash", script_rel],
                        cwd=root_dir,
                        timeout_sec=900,
                        label=f"wsl:{script_rel}",
                    )
                    actions_taken.append(f"rebuild:{script_rel}:ok={reb['ok']}")
                images_info = check_image_freshness(root_dir)

        # 6. QEMU VM verification (on --verify-vm or elapsed interval)
        do_vm = _should_verify_vm(verify_vm, state_path, vm_interval_hours)
        vm_runs: list[dict[str, Any]] = []
        last_vm_verified_at: str | None = None
        if state_path.is_file():
            try:
                last_vm_verified_at = json.loads(state_path.read_text(encoding="utf-8")).get("last_vm_verified_at")
            except Exception:
                last_vm_verified_at = None

        if do_vm:
            if dry_run:
                planned_actions.append("qemu_bench.py verification for desktop, live-uefi, tablet (aarch64/x86_64), phone, tv")
            else:
                for spec in VM_PROFILE_SPECS:
                    q_res = _run_subprocess(
                        [sys.executable, "tools/qemu/qemu_bench.py", *spec.qemu_args],
                        cwd=root_dir,
                        timeout_sec=180,
                        label=f"qemu:{spec.profile}",
                    )
                    vm_runs.append({
                        "profile": spec.profile,
                        "ok": q_res["ok"],
                        "duration_sec": q_res["duration_sec"],
                    })
                    actions_taken.append(f"qemu:{spec.profile}:ok={q_res['ok']}")
                if all(r["ok"] for r in vm_runs):
                    last_vm_verified_at = datetime.now().astimezone().isoformat(timespec="seconds")

        # 7. Scan on-disk evidence & tasks
        vm_profiles = scan_vm_evidence(root_dir)
        tasks_summary = _count_tasks(root_dir)
        all_vm_ok = all(v["status"] == "VERIFIED-ON-VM" for v in vm_profiles.values())

        state: dict[str, Any] = {
            "last_run_at": run_ts,
            "last_vm_verified_at": last_vm_verified_at or (run_ts if all_vm_ok else None),
            "status": "COMPLETED" if (pytest_result["ok"] and all_vm_ok) else "COMPLETED_WITH_ISSUES",
            "window_active": window_active,
            "forced": force,
            "dry_run": dry_run,
            "wsl2_available": wsl_ok,
            "pytest": pytest_result,
            "pytest_passed": bool(pytest_result["ok"]),
            "tasks": tasks_summary,
            "vm_profiles": vm_profiles,
            "vm_runs": vm_runs,
            "artifacts": {
                "apk": apk_info,
                "pendrive": pendrive_info,
                "images": images_info,
            },
            "actions_taken": actions_taken,
            "planned_actions": planned_actions,
            "remaining_gaps_count": {
                "os_subsystems": 8,
                "tv_cec_gaming": 4,
                "hardware_checks": 4,
                "vendor_locks": 7,
            },
        }

        gaps_md = generate_remaining_gaps_markdown(state)

        if not dry_run:
            state_path.parent.mkdir(parents=True, exist_ok=True)
            state_path.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
            gaps_path.parent.mkdir(parents=True, exist_ok=True)
            gaps_path.write_text(gaps_md, encoding="utf-8")
            append_history(
                history_path,
                {
                    "timestamp": run_ts,
                    "status": state["status"],
                    "window_active": window_active,
                    "forced": force,
                    "pytest_ok": pytest_result["ok"],
                    "pytest_summary": pytest_result["summary"],
                    "vm_verified_count": sum(1 for v in vm_profiles.values() if v["status"] == "VERIFIED-ON-VM"),
                    "vm_total_count": len(vm_profiles),
                    "actions_taken": actions_taken,
                },
            )
            print(f"[SPRINT] Wrote {state_path}, {history_path}, and {gaps_path}")
        else:
            print("[SPRINT] DRY-RUN complete (no files modified).")

        rc = 0 if pytest_result["ok"] else 1
        return rc, state
    finally:
        if not dry_run:
            release_lock(lock_path)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="KAIN_OS Daily 09:00-21:00 Automation Sprint Runner"
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Bypass the 09:00-21:00 local time window guard",
    )
    parser.add_argument(
        "--verify-vm",
        action="store_true",
        help="Run QEMU VM verification across laptop, tablet, phone, and TV profiles",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate checks and print planned updates without mutating artifacts or docs",
    )
    parser.add_argument(
        "--rebuild-stale",
        action="store_true",
        help="Run WSL2 Ubuntu-24.04 incremental rebuilds if staged OS images are stale",
    )
    parser.add_argument(
        "--vm-interval-hours",
        type=float,
        default=6.0,
        help="Hours between automatic QEMU VM verifications when --verify-vm is not forced (default: 6.0)",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print structured JSON sprint summary to stdout",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    rc, result = run_sprint(
        force=args.force,
        verify_vm=args.verify_vm,
        dry_run=args.dry_run,
        rebuild_stale=args.rebuild_stale,
        vm_interval_hours=args.vm_interval_hours,
    )
    if args.json:
        print(json.dumps(result, indent=2))
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
