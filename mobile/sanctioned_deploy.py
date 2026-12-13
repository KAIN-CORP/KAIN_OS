#!/usr/bin/env python3
"""
sanctioned_deploy.py — Sanctioned Multi-OS Phone Deployment Planner & CLI for KAIN_OS.

Implements R3 (Zero-Bypass Policy):
Supports alternative OS deployment on phones exclusively through documented,
sanctioned mechanisms:
  1. Official OEM Bootloader Unlock (`fastboot flashing unlock` via Developer Options)
  2. Android DSU (Dynamic System Updates) Loader (`com.android.dynsystem`)
  3. postmarketOS / Halium (`pmbootstrap`) for unlockable reference devices
  4. `KAIN_OS_Launcher.apk` / unprivileged user-space container on locked stock Android

Never emits, references, or invokes hardware-bypass flashing modes, bootloader
unlock bypasses, Knox trips, or privilege-escalation exploits.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

ROOT_DIR = Path(__file__).resolve().parents[1]
DEFAULT_APK_PATH = ROOT_DIR / "dist" / "KAIN_OS_Launcher.apk"
LAUNCHER_COMPONENT = "com.kaincorp.launcher/.MainActivity"


@dataclass(frozen=True)
class SanctionedPath:
    id: str
    title: str
    mechanism: str
    requires_unlocked_bootloader: bool
    wipes_userdata: bool
    preserves_stock_os: bool
    requirements: tuple[str, ...]
    summary: str


@dataclass(frozen=True)
class VendorLockConstraint:
    vendor_or_platform: str
    lock_mechanism: str
    bare_metal_possible: bool
    sanctioned_path: str
    notes: str


@dataclass(frozen=True)
class ReferenceDeviceSpec:
    codename: str
    display_name: str
    vendor: str
    chipset: str
    bootloader_unlock_cmd: str | None
    dsu_capable: bool
    pmbootstrap_device: str | None
    locked_reason: str | None = None
    recommended_path: str = "oem_unlock_fastboot"


@dataclass(frozen=True)
class DeploymentPlan:
    device: str
    eligible_for_bare_metal: bool
    recommended_path: str
    backup_confirmed: bool
    wipe_confirmed: bool
    destructive_execution_authorized: bool
    warnings: tuple[str, ...]
    steps: tuple[str, ...]
    fallback_mode: str | None = None


@dataclass(frozen=True)
class DsuCommandSpec:
    gsi_url: str
    userdata_gb: int
    userdata_bytes: int
    system_size_bytes: int
    adb_command: str
    status_command: str
    notes: tuple[str, ...]


@dataclass(frozen=True)
class PmbootstrapPlan:
    device: str
    display_name: str
    out_dir: str
    commands: tuple[str, ...]
    overlay_manifest_path: str
    plan_doc_path: str


@dataclass(frozen=True)
class LauncherInstallResult:
    apk_path: str
    sha256: str
    dry_run: bool
    adb_available: bool
    installed: bool
    commands: tuple[str, ...]
    message: str


SANCTIONED_PATHS: tuple[SanctionedPath, ...] = (
    SanctionedPath(
        id="oem_unlock_fastboot",
        title="Official OEM Bootloader Unlock + Fastboot",
        mechanism="Developer Options -> OEM unlocking + `fastboot flashing unlock`",
        requires_unlocked_bootloader=True,
        wipes_userdata=True,
        preserves_stock_os=False,
        requirements=(
            "Retail/factory-unlocked bootloader-unlockable Android device",
            "Explicit owner confirmation of Developer Options -> OEM unlocking",
            "Full offline backup completed before unlock (unlock wipes userdata)",
        ),
        summary=(
            "Uses the manufacturer's documented fastboot unlock protocol to flash "
            "signed KAIN_OS or AOSP-compatible images on reference unlocked hardware."
        ),
    ),
    SanctionedPath(
        id="android_dsu_loader",
        title="Android DSU (Dynamic System Updates) Loader",
        mechanism="Android 10+ `com.android.dynsystem` GSI dual-boot slot",
        requires_unlocked_bootloader=False,
        wipes_userdata=False,
        preserves_stock_os=True,
        requirements=(
            "Android 10 (API 29) or newer with Dynamic Partitions + DSU support",
            "USB Debugging enabled (`adb`) and signed/DSU-compatible GSI image",
            "Note: Some OEM builds require an unlocked bootloader or signed OEM GSI",
        ),
        summary=(
            "Boots an alternate GSI image temporarily in a dynamic userdata partition "
            "without wiping or replacing the stock Android system partition."
        ),
    ),
    SanctionedPath(
        id="pmos_halium",
        title="postmarketOS / Halium (`pmbootstrap`)",
        mechanism="Upstream mainline/Halium Linux image build + official fastboot flash",
        requires_unlocked_bootloader=True,
        wipes_userdata=True,
        preserves_stock_os=False,
        requirements=(
            "Unlockable reference device supported by postmarketOS/Halium",
            "Unlocked bootloader via official OEM procedure",
            "Linux host / WSL2 with `pmbootstrap` installed",
        ),
        summary=(
            "Builds a reproducible Linux + Wayland rootfs and kernel package via "
            "`pmbootstrap` with KAIN Wayland compositor/shell overlay."
        ),
    ),
    SanctionedPath(
        id="apk_launcher_container",
        title="KAIN_OS_Launcher.apk / User-Space Container",
        mechanism="Signed Android Home Launcher APK (`com.kaincorp.launcher`) + Web/Container mode",
        requires_unlocked_bootloader=False,
        wipes_userdata=False,
        preserves_stock_os=True,
        requirements=(
            "Any stock Android 8.0+ (API 26+) device (including locked/Knox/carrier phones)",
            "iOS/iPadOS devices use KAIN Web Edition (PWA) or unprivileged user-space runtime",
        ),
        summary=(
            "Delivers the KAIN Obsidian Neon home shell and tools safely in user-space "
            "without touching the bootloader, tripping Knox e-fuses, or voiding DRM."
        ),
    ),
)


VENDOR_LOCK_CONSTRAINTS: tuple[VendorLockConstraint, ...] = (
    VendorLockConstraint(
        vendor_or_platform="Samsung Galaxy (Knox & US Snapdragon Carrier Models)",
        lock_mechanism="Hardware Knox e-fuse (0x0 -> 0x1 permanent trip) + disabled OEM Unlock on US/Canada Snapdragon models",
        bare_metal_possible=False,
        sanctioned_path="apk_launcher_container",
        notes=(
            "US/Canada carrier-locked and Snapdragon models omit OEM unlocking entirely. "
            "Even on Exynos/international units where OEM unlock exists, unlocking permanently "
            "trips the Knox e-fuse, disabling Samsung Pay/Pass/Secure Folder and downgrading Widevine L1."
        ),
    ),
    VendorLockConstraint(
        vendor_or_platform="Huawei / Honor (Post-2018 Kirin/HarmonyOS)",
        lock_mechanism="OEM bootloader unlock code program permanently discontinued",
        bare_metal_possible=False,
        sanctioned_path="apk_launcher_container",
        notes="Bootloader unlock codes are no longer issued by the vendor; bare-metal OS replacement is not possible.",
    ),
    VendorLockConstraint(
        vendor_or_platform="Apple iPhone / iPad (iOS / iPadOS)",
        lock_mechanism="Hardware Secure Enclave + BootROM / iBoot verified signature chain",
        bare_metal_possible=False,
        sanctioned_path="apk_launcher_container",
        notes="Apple mobile hardware does not expose an unlockable third-party OS bootloader; use KAIN Web / PWA mode.",
    ),
    VendorLockConstraint(
        vendor_or_platform="Xiaomi / Redmi / POCO (Mi Unlock / HyperOS)",
        lock_mechanism="Account-bound Mi Unlock eligibility check + mandatory 72h–168h+ wait period (stricter under HyperOS)",
        bare_metal_possible=True,
        sanctioned_path="oem_unlock_fastboot",
        notes=(
            "Only eligible after official Mi Unlock approval and waiting period on supported "
            "non-carrier global units; locked units must stay on KAIN_OS_Launcher.apk."
        ),
    ),
    VendorLockConstraint(
        vendor_or_platform="Carrier-Locked Google Pixel / Motorola (Verizon, AT&T, etc.)",
        lock_mechanism="Carrier CID/SIM policy disables 'OEM unlocking' toggle in Developer Options",
        bare_metal_possible=False,
        sanctioned_path="apk_launcher_container",
        notes=(
            "Carrier-locked Pixels/Motos grey out OEM unlocking until carrier SIM/policy unlock "
            "(Verizon Pixels often remain permanently non-unlockable). Use KAIN_OS_Launcher.apk."
        ),
    ),
    VendorLockConstraint(
        vendor_or_platform="DRM & Integrity Impact (All Unlockable Android Devices)",
        lock_mechanism="Widevine L1 key revocation + Google Play Integrity (`MEETS_STRONG_INTEGRITY` failure)",
        bare_metal_possible=True,
        sanctioned_path="oem_unlock_fastboot",
        notes=(
            "Unlocking the bootloader can downgrade Netflix/Prime DRM from Widevine L1 to L3 "
            "and fail Play Integrity checks for banking/payment apps."
        ),
    ),
)


REFERENCE_DEVICES: dict[str, ReferenceDeviceSpec] = {
    "panther": ReferenceDeviceSpec(
        codename="panther",
        display_name="Google Pixel 7 (Factory Unlocked)",
        vendor="Google",
        chipset="Google Tensor G2 (GS201)",
        bootloader_unlock_cmd="fastboot flashing unlock",
        dsu_capable=True,
        pmbootstrap_device=None,
        recommended_path="oem_unlock_fastboot",
    ),
    "shiba": ReferenceDeviceSpec(
        codename="shiba",
        display_name="Google Pixel 8 (Factory Unlocked)",
        vendor="Google",
        chipset="Google Tensor G3 (Zuma)",
        bootloader_unlock_cmd="fastboot flashing unlock",
        dsu_capable=True,
        pmbootstrap_device=None,
        recommended_path="oem_unlock_fastboot",
    ),
    "fp5": ReferenceDeviceSpec(
        codename="fp5",
        display_name="Fairphone 5",
        vendor="Fairphone",
        chipset="Qualcomm QCM6490",
        bootloader_unlock_cmd="fastboot flashing unlock",
        dsu_capable=True,
        pmbootstrap_device="fairphone-fp5",
        recommended_path="pmos_halium",
    ),
    "fairphone-fp5": ReferenceDeviceSpec(
        codename="fairphone-fp5",
        display_name="Fairphone 5 (postmarketOS)",
        vendor="Fairphone",
        chipset="Qualcomm QCM6490",
        bootloader_unlock_cmd="fastboot flashing unlock",
        dsu_capable=True,
        pmbootstrap_device="fairphone-fp5",
        recommended_path="pmos_halium",
    ),
    "oneplus-enchilada": ReferenceDeviceSpec(
        codename="oneplus-enchilada",
        display_name="OnePlus 6 (enchilada)",
        vendor="OnePlus",
        chipset="Qualcomm SDM845",
        bootloader_unlock_cmd="fastboot oem unlock",
        dsu_capable=False,
        pmbootstrap_device="oneplus-enchilada",
        recommended_path="pmos_halium",
    ),
    "google-sargo": ReferenceDeviceSpec(
        codename="google-sargo",
        display_name="Google Pixel 3a (sargo, Factory Unlocked)",
        vendor="Google",
        chipset="Qualcomm SDM670",
        bootloader_unlock_cmd="fastboot flashing unlock",
        dsu_capable=True,
        pmbootstrap_device="google-sargo",
        recommended_path="pmos_halium",
    ),
    "pine64-pinephone": ReferenceDeviceSpec(
        codename="pine64-pinephone",
        display_name="PINE64 PinePhone",
        vendor="PINE64",
        chipset="Allwinner A64",
        bootloader_unlock_cmd=None,
        dsu_capable=False,
        pmbootstrap_device="pine64-pinephone",
        recommended_path="pmos_halium",
    ),
    "pine64-pinephonepro": ReferenceDeviceSpec(
        codename="pine64-pinephonepro",
        display_name="PINE64 PinePhone Pro",
        vendor="PINE64",
        chipset="Rockchip RK3399S",
        bootloader_unlock_cmd=None,
        dsu_capable=False,
        pmbootstrap_device="pine64-pinephonepro",
        recommended_path="pmos_halium",
    ),
}


LOCKED_DEVICE_KEYWORDS: dict[str, str] = {
    "iphone": "Apple iPhone uses Secure Enclave + locked BootROM; bare-metal OS flashing is impossible. Use KAIN Web / PWA mode.",
    "ipad": "Apple iPad uses Secure Enclave + locked BootROM; bare-metal OS flashing is impossible. Use KAIN Web / PWA mode.",
    "ios": "Apple iOS devices cannot unlock bootloaders for third-party OSes. Use KAIN Web / PWA mode.",
    "ipados": "Apple iPadOS devices cannot unlock bootloaders for third-party OSes. Use KAIN Web / PWA mode.",
    "samsung": "Samsung devices enforce Knox e-fuse protection and US Snapdragon models disable OEM unlock. Use KAIN_OS_Launcher.apk.",
    "knox": "Knox-protected Samsung devices must not trip the Knox e-fuse or attempt native partition flash. Use KAIN_OS_Launcher.apk.",
    "sm-": "Samsung SM-* models are routed to KAIN_OS_Launcher.apk to preserve Knox 0x0 and avoid US carrier lock failures.",
    "huawei": "Huawei discontinued official bootloader unlock codes; bare-metal flashing is unsupported. Use KAIN_OS_Launcher.apk.",
    "honor": "Honor devices without official bootloader unlock are unsupported for bare-metal flashing. Use KAIN_OS_Launcher.apk.",
    "verizon": "Verizon carrier-locked phones permanently disable OEM unlocking. Use KAIN_OS_Launcher.apk.",
    "att": "AT&T carrier-locked phones disable OEM unlocking. Use KAIN_OS_Launcher.apk.",
    "carrier-locked": "Carrier-locked phones disable OEM unlocking. Use KAIN_OS_Launcher.apk.",
    "locked": "Locked stock Android devices cannot flash bare-metal OS partitions without a sanctioned OEM unlock. Use KAIN_OS_Launcher.apk.",
}


PMBOOTSTRAP_TARGETS: tuple[str, ...] = (
    "oneplus-enchilada",
    "google-sargo",
    "fairphone-fp5",
    "pine64-pinephone",
    "pine64-pinephonepro",
)


def _ensure_safe_url(url: str) -> str:
    parsed = urlparse(url.strip())
    if parsed.scheme not in ("https", "http", "file"):
        raise ValueError(f"Unsupported GSI URL scheme '{parsed.scheme}'; expected https://, http://, or file://")
    if parsed.scheme in ("https", "http") and not parsed.netloc:
        raise ValueError("GSI URL must include a valid host")
    if parsed.scheme == "file" and not parsed.path:
        raise ValueError("file:// GSI URL must include a file path")
    if re.search(r"[;&|`$<>]", url):
        raise ValueError("GSI URL contains unsafe shell characters")
    return url.strip()


def _normalize_device_key(device: str) -> str:
    return device.strip().lower().replace("_", "-")


def list_sanctioned_paths() -> dict[str, Any]:
    return {
        "policy": "R3_ZERO_BYPASS_SANCTIONED_ONLY",
        "sanctioned_paths": [asdict(p) for p in SANCTIONED_PATHS],
        "vendor_lock_constraints": [asdict(v) for v in VENDOR_LOCK_CONSTRAINTS],
        "pmbootstrap_reference_devices": list(PMBOOTSTRAP_TARGETS),
        "fastboot_reference_devices": ["panther", "shiba", "FP5"],
    }


def evaluate_device_plan(
    device: str,
    *,
    backup_confirmed: bool = False,
    confirm_wipe: bool = False,
) -> DeploymentPlan:
    raw = device.strip()
    key = _normalize_device_key(raw)

    if not key:
        raise ValueError("Device codename or mode must not be empty")

    # Mode-only shortcuts
    if key in ("dsu", "dsu-loader"):
        return DeploymentPlan(
            device=raw,
            eligible_for_bare_metal=False,
            recommended_path="android_dsu_loader",
            backup_confirmed=backup_confirmed,
            wipe_confirmed=confirm_wipe,
            destructive_execution_authorized=False,
            warnings=(
                "Android DSU Loader requires Android 10+ with Dynamic Partitions and USB Debugging.",
                "Some OEM builds still require an unlocked bootloader or OEM-signed GSI.",
            ),
            steps=(
                "Enable Developer options -> USB debugging on Android 10+ device.",
                "Generate DSU command: `python mobile/sanctioned_deploy.py dsu-command --gsi-url <https-gsi-url> --userdata-gb 8`.",
                "Run the emitted `adb shell am start-activity -n com.android.dynsystem/com.android.dynsystem.VerificationActivity ...` command and confirm in Android notification.",
            ),
        )

    if key in ("launcher", "apk", "container", "apk-launcher-container", "locked-android"):
        return DeploymentPlan(
            device=raw,
            eligible_for_bare_metal=False,
            recommended_path="apk_launcher_container",
            backup_confirmed=backup_confirmed,
            wipe_confirmed=False,
            destructive_execution_authorized=False,
            warnings=(
                "User-space launcher/container mode preserves stock Android, userdata, Knox 0x0, and Widevine L1.",
            ),
            steps=(
                "Verify APK: `python mobile/sanctioned_deploy.py install-launcher --dry-run`.",
                "Install over USB debugging: `python mobile/sanctioned_deploy.py install-launcher` (or tap `KAIN_OS_Launcher.apk` over USB-OTG).",
                "Select KAIN_OS as your Default Home app in Android Settings.",
            ),
            fallback_mode="apk_launcher_container",
        )

    # Check explicit locked / carrier-restricted / iOS patterns first
    for kw, reason in LOCKED_DEVICE_KEYWORDS.items():
        if kw in key:
            is_apple = kw in ("iphone", "ipad", "ios", "ipados")
            fallback = "web_pwa_container" if is_apple else "apk_launcher_container"
            steps = (
                (
                    "Open KAIN Web Edition (PWA) or an unprivileged user-space container runtime on iOS/iPadOS.",
                    "Do NOT attempt bootloader unlocks or unofficial image flashing on Apple hardware.",
                )
                if is_apple
                else (
                    "Bare-metal partition flashing is REJECTED for this locked/restricted device.",
                    "Use sanctioned user-space deployment: `python mobile/sanctioned_deploy.py install-launcher`.",
                    "Verify `dist/KAIN_OS_Launcher.apk` SHA-256 and set `com.kaincorp.launcher/.MainActivity` as Home Launcher.",
                )
            )
            return DeploymentPlan(
                device=raw,
                eligible_for_bare_metal=False,
                recommended_path=fallback,
                backup_confirmed=backup_confirmed,
                wipe_confirmed=False,
                destructive_execution_authorized=False,
                warnings=(reason,),
                steps=steps,
                fallback_mode=fallback,
            )

    spec = REFERENCE_DEVICES.get(key)
    if spec is None:
        return DeploymentPlan(
            device=raw,
            eligible_for_bare_metal=False,
            recommended_path="apk_launcher_container",
            backup_confirmed=backup_confirmed,
            wipe_confirmed=False,
            destructive_execution_authorized=False,
            warnings=(
                f"Device '{raw}' is not in the verified unlockable reference matrix.",
                "Bare-metal flash plans are restricted to verified unlockable reference devices (panther, shiba, fairphone-fp5, oneplus-enchilada, google-sargo, pine64-pinephone, pine64-pinephonepro).",
                "For any locked, carrier-branded, or unverified Android phone, use KAIN_OS_Launcher.apk.",
            ),
            steps=(
                "If your phone is Android 8.0+, deploy `dist/KAIN_OS_Launcher.apk` safely via `install-launcher`.",
                "If your phone is Android 10+ with DSU support, inspect `dsu-command`.",
            ),
            fallback_mode="apk_launcher_container",
        )

    # Unlockable reference hardware
    is_pine = spec.codename.startswith("pine64-")
    warnings = [
        "Unlocking an Android bootloader WIPES all userdata and may downgrade Widevine L1 to L3 and fail Play Integrity.",
        "PLAN ONLY: No destructive fastboot erase/flash commands are executed automatically.",
    ]
    if not backup_confirmed:
        warnings.append("Full offline backup NOT confirmed (--backup-confirmed missing). Back up photos, 2FA, and stock boot/init_boot/vendor_boot before proceeding.")
    if not confirm_wipe:
        warnings.append("Destructive wipe NOT authorized (--confirm-wipe not passed). Plan output is read-only.")

    if is_pine:
        steps = (
            f"Verify `{spec.display_name}` target via `pmbootstrap-plan --device {spec.pmbootstrap_device} --out-dir build/pmos/{spec.pmbootstrap_device}`.",
            "Flash generated image to a microSD card first (`pmbootstrap install --sdcard /dev/sdX`) to preserve internal eMMC.",
            "Boot KAIN Wayland shell overlay from microSD and verify display/modem hardware.",
        )
    elif spec.recommended_path == "pmos_halium" and spec.pmbootstrap_device:
        steps = (
            "Complete a full offline backup and pass `--backup-confirmed`.",
            f"Enable Developer Options -> OEM unlocking + USB debugging on {spec.display_name}.",
            f"Reboot to bootloader (`adb reboot bootloader`) and run `{spec.bootloader_unlock_cmd}` (explicit owner confirmation on phone).",
            f"Generate reproducible postmarketOS/Halium plan: `python mobile/sanctioned_deploy.py pmbootstrap-plan --device {spec.pmbootstrap_device} --out-dir build/pmos/{spec.pmbootstrap_device}`.",
        )
    else:
        steps = (
            "Complete a full offline backup and pass `--backup-confirmed`.",
            f"Enable Developer Options -> OEM unlocking + USB debugging on {spec.display_name}.",
            f"Reboot to bootloader (`adb reboot bootloader`) and run `{spec.bootloader_unlock_cmd}` (explicit owner confirmation on phone).",
            "Build real ARM64 Linux/AOSP system images (note: `dist/pendrive/phone_pendrive/fastboot_images/` contains signed staging stubs requiring `--allow-stub-flash` guard acknowledgement).",
            "Optionally test an Android GSI non-destructively first via `dsu-command`.",
        )

    authorized = bool(backup_confirmed and confirm_wipe)
    return DeploymentPlan(
        device=spec.codename,
        eligible_for_bare_metal=True,
        recommended_path=spec.recommended_path,
        backup_confirmed=backup_confirmed,
        wipe_confirmed=confirm_wipe,
        destructive_execution_authorized=authorized,
        warnings=tuple(warnings),
        steps=steps,
        fallback_mode="apk_launcher_container",
    )


def build_dsu_command(gsi_url: str, userdata_gb: int = 8, system_gb: int = 4) -> DsuCommandSpec:
    clean_url = _ensure_safe_url(gsi_url)
    if userdata_gb < 2 or userdata_gb > 128:
        raise ValueError("userdata_gb must be between 2 and 128 GiB")
    if system_gb < 1 or system_gb > 32:
        raise ValueError("system_gb must be between 1 and 32 GiB")

    userdata_bytes = userdata_gb * 1024 * 1024 * 1024
    system_bytes = system_gb * 1024 * 1024 * 1024
    adb_cmd = (
        "adb shell am start-activity "
        "-n com.android.dynsystem/com.android.dynsystem.VerificationActivity "
        "-a android.os.image.action.START_INSTALL "
        f'-d "{clean_url}" '
        f"--el KEY_SYSTEM_SIZE {system_bytes} "
        f"--el KEY_USERDATA_SIZE {userdata_bytes}"
    )
    status_cmd = "adb shell gsi_tool status"
    notes = (
        "Requires Android 10 (API 29)+ with Dynamic Partitions and USB Debugging enabled.",
        "Confirm the Dynamic System Updates installation prompt directly on the phone screen.",
        "Non-destructive: boots the GSI in a dynamic userdata allocation and preserves stock OS on reboot.",
        "Uses only the official Android `com.android.dynsystem` API (zero bypass).",
    )
    return DsuCommandSpec(
        gsi_url=clean_url,
        userdata_gb=userdata_gb,
        userdata_bytes=userdata_bytes,
        system_size_bytes=system_bytes,
        adb_command=adb_cmd,
        status_command=status_cmd,
        notes=notes,
    )


def generate_pmbootstrap_plan(device: str, out_dir: Path) -> PmbootstrapPlan:
    key = _normalize_device_key(device)
    if key == "fp5":
        key = "fairphone-fp5"
    if key not in PMBOOTSTRAP_TARGETS:
        for kw, reason in LOCKED_DEVICE_KEYWORDS.items():
            if kw in key:
                raise ValueError(f"Device '{device}' is locked/ineligible for pmbootstrap: {reason}")
        raise ValueError(
            f"Unsupported pmbootstrap target '{device}'. Supported unlockable reference devices: {', '.join(PMBOOTSTRAP_TARGETS)}. "
            "For locked Android phones, use `install-launcher` (KAIN_OS_Launcher.apk)."
        )

    spec = REFERENCE_DEVICES[key]
    out_dir.mkdir(parents=True, exist_ok=True)

    is_pine = key.startswith("pine64-")
    flash_step = (
        "pmbootstrap flasher flash_rootfs --partition userdata && pmbootstrap flasher flash_kernel"
        if not is_pine
        else "pmbootstrap install --sdcard /dev/sdX  # Insert microSD card and verify device node first"
    )

    commands = (
        "pipx install pmbootstrap  # or distro package manager",
        f"pmbootstrap init --work .pmbootstrap-work  # Select device: {key}, UI: wayland / weston or cage",
        "pmbootstrap status",
        "pmbootstrap install --no-fde  # Or omit --no-fde for LUKS2 full-disk encryption",
        flash_step,
    )

    overlay_manifest = {
        "schema": "kain.pmos.overlay.v1",
        "device": key,
        "display_name": spec.display_name,
        "chipset": spec.chipset,
        "bootloader_unlock_cmd": spec.bootloader_unlock_cmd or "Open hardware (no lock)",
        "wayland_profile": "phone",
        "env": {
            "KAIN_PROFILE": "phone",
            "KAIN_THEME": "obsidian_neon",
            "WLR_LIBINPUT_NO_DEVICES": "0",
        },
        "components": [
            "compositor/kain-compositor",
            "apps/slint/kain-apps (kain-shell)",
            "security/sandbox/kain-sandbox",
            "security/firewall/kain-firewall",
        ],
        "policy": "SANCTIONED_OEM_UNLOCK_AND_PMBOOTSTRAP_ONLY",
    }
    overlay_path = out_dir / "kain-wayland-overlay.json"
    overlay_path.write_text(json.dumps(overlay_manifest, indent=2) + "\n", encoding="utf-8")

    plan_doc_path = out_dir / "README_PMBOOTSTRAP_PLAN.md"
    unlock_note = (
        f"Official OEM unlock required first (`{spec.bootloader_unlock_cmd}` after full backup)."
        if spec.bootloader_unlock_cmd
        else "Open hardware platform (microSD boot supported directly without OEM lock)."
    )
    plan_doc_path.write_text(
        "\n".join(
            [
                f"# KAIN_OS postmarketOS / Halium Plan — {spec.display_name} (`{key}`)",
                "",
                f"- **Chipset:** {spec.chipset}",
                f"- **Unlock Requirement:** {unlock_note}",
                "- **Policy:** Sanctioned upstream `pmbootstrap` workflow only (zero exploits/bypasses).",
                "",
                "## Reproducible Build Steps",
                "```bash",
                *commands,
                "```",
                "",
                "## KAIN Wayland Overlay",
                f"See `{overlay_path.name}` for `KAIN_PROFILE=phone` environment and compositor/shell units.",
                "",
            ]
        ),
        encoding="utf-8",
    )

    return PmbootstrapPlan(
        device=key,
        display_name=spec.display_name,
        out_dir=str(out_dir),
        commands=commands,
        overlay_manifest_path=str(overlay_path),
        plan_doc_path=str(plan_doc_path),
    )


def install_launcher(apk_path: Path = DEFAULT_APK_PATH, *, dry_run: bool = False) -> LauncherInstallResult:
    if not apk_path.is_file():
        raise FileNotFoundError(
            f"Launcher APK not found at {apk_path}. Build it first with: python mobile/kain_launcher_android/build_apk.py"
        )

    h = hashlib.sha256()
    with open(apk_path, "rb") as fp:
        while chunk := fp.read(65536):
            h.update(chunk)
    digest = h.hexdigest()

    commands = (
        f'adb install -r "{apk_path}"',
        f"adb shell cmd package set-home-activity {LAUNCHER_COMPONENT}",
        f"adb shell am start -n {LAUNCHER_COMPONENT}",
    )

    adb_bin = shutil.which("adb")
    if dry_run:
        return LauncherInstallResult(
            apk_path=str(apk_path),
            sha256=digest,
            dry_run=True,
            adb_available=bool(adb_bin),
            installed=False,
            commands=commands,
            message="DRY-RUN: Verified APK SHA-256; printed adb install commands without executing.",
        )

    if not adb_bin:
        return LauncherInstallResult(
            apk_path=str(apk_path),
            sha256=digest,
            dry_run=False,
            adb_available=False,
            installed=False,
            commands=commands,
            message="adb executable not found on PATH. Install Android platform-tools or use USB-OTG APK tap.",
        )

    proc = subprocess.run([adb_bin, "install", "-r", str(apk_path)], capture_output=True, text=True)
    ok = proc.returncode == 0
    detail = (proc.stdout + "\n" + proc.stderr).strip()
    return LauncherInstallResult(
        apk_path=str(apk_path),
        sha256=digest,
        dry_run=False,
        adb_available=True,
        installed=ok,
        commands=commands,
        message=detail or ("APK installed via adb." if ok else "adb install failed."),
    )


def _print_output(data: dict[str, Any], as_json: bool) -> None:
    if as_json:
        print(json.dumps(data, indent=2))
        return
    for key, val in data.items():
        if isinstance(val, list):
            print(f"{key}:")
            for item in val:
                if isinstance(item, dict):
                    summary = item.get("title") or item.get("vendor_or_platform") or str(item)
                    print(f"  - {summary}")
                    for k2, v2 in item.items():
                        if k2 not in ("title", "vendor_or_platform"):
                            print(f"      {k2}: {v2}")
                else:
                    print(f"  - {item}")
        else:
            print(f"{key}: {val}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="KAIN_OS Sanctioned Multi-OS Phone Deployment CLI (R3 Zero-Bypass Policy)"
    )
    parser.add_argument("--list-paths", action="store_true", help="List all 4 sanctioned paths and vendor lock constraints")
    parser.add_argument("--json", action="store_true", help="Emit structured JSON output")

    sub = parser.add_subparsers(dest="command")

    p_list = sub.add_parser("list-paths", help="List all 4 sanctioned paths and vendor lock constraints")
    p_list.add_argument("--json", action="store_true", help="Emit JSON output")

    p_plan = sub.add_parser("plan", help="Evaluate device eligibility and produce a safe non-destructive plan")
    p_plan.add_argument("--device", required=True, help="Target device codename or mode (e.g., panther, fairphone-fp5, samsung, iphone, dsu)")
    p_plan.add_argument("--backup-confirmed", action="store_true", help="Confirm offline backup has been completed")
    p_plan.add_argument("--confirm-wipe", action="store_true", help="Acknowledge bootloader unlock wipes userdata")
    p_plan.add_argument("--json", action="store_true", help="Emit JSON output")

    p_dsu = sub.add_parser("dsu-command", help="Generate validated Android 10+ DSU Loader adb command")
    p_dsu.add_argument("--gsi-url", required=True, help="HTTPS/HTTP/file URL to signed GSI zip/img")
    p_dsu.add_argument("--userdata-gb", type=int, default=8, help="Dynamic userdata allocation in GiB (default: 8)")
    p_dsu.add_argument("--system-gb", type=int, default=4, help="Dynamic system allocation in GiB (default: 4)")
    p_dsu.add_argument("--json", action="store_true", help="Emit JSON output")

    p_pm = sub.add_parser("pmbootstrap-plan", help="Generate reproducible postmarketOS/Halium build plan & overlay")
    p_pm.add_argument("--device", required=True, help=f"One of: {', '.join(PMBOOTSTRAP_TARGETS)}")
    p_pm.add_argument("--out-dir", required=True, help="Directory to write overlay manifest and README")
    p_pm.add_argument("--json", action="store_true", help="Emit JSON output")

    p_apk = sub.add_parser("install-launcher", help="Verify KAIN_OS_Launcher.apk SHA-256 and install via adb")
    p_apk.add_argument("--apk", type=Path, default=DEFAULT_APK_PATH, help="Path to KAIN_OS_Launcher.apk")
    p_apk.add_argument("--dry-run", action="store_true", help="Verify SHA-256 and print adb command without executing")
    p_apk.add_argument("--json", action="store_true", help="Emit JSON output")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    as_json = bool(getattr(args, "json", False))

    if args.list_paths or args.command == "list-paths":
        _print_output(list_sanctioned_paths(), as_json)
        return 0

    if args.command == "plan":
        try:
            plan = evaluate_device_plan(
                args.device,
                backup_confirmed=args.backup_confirmed,
                confirm_wipe=args.confirm_wipe,
            )
            _print_output(asdict(plan), as_json)
            return 0
        except ValueError as exc:
            print(f"[ERROR] {exc}", file=sys.stderr)
            return 2

    if args.command == "dsu-command":
        try:
            spec = build_dsu_command(args.gsi_url, userdata_gb=args.userdata_gb, system_gb=args.system_gb)
            _print_output(asdict(spec), as_json)
            return 0
        except ValueError as exc:
            print(f"[ERROR] {exc}", file=sys.stderr)
            return 2

    if args.command == "pmbootstrap-plan":
        try:
            pm = generate_pmbootstrap_plan(args.device, Path(args.out_dir))
            _print_output(asdict(pm), as_json)
            return 0
        except ValueError as exc:
            print(f"[ERROR] {exc}", file=sys.stderr)
            return 2

    if args.command == "install-launcher":
        try:
            res = install_launcher(args.apk, dry_run=args.dry_run)
            _print_output(asdict(res), as_json)
            return 0 if (res.dry_run or res.installed) else 1
        except FileNotFoundError as exc:
            print(f"[ERROR] {exc}", file=sys.stderr)
            return 2

    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
