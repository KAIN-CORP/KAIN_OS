"""mobile_aosp_fastboot.py — KAIN_OS Mobile AOSP Bootloader & Fastboot Image Packager.

Implements Section 3 of the KAIN_OS Bootloader Specification:
  a. Explicit bootloader-unlockable Android reference hardware targets (no closed/locked devices)
  b. Based on AOSP bootloader (Little Kernel / LK / ABL fastboot-compatible)
  c. Packages & cryptographically signs KAIN_OS Mobile flashable images (boot.img + system.img)
  d. Generates synthetic signed test fixtures and a refusal script; no flashable phone ROM exists
"""

from __future__ import annotations

import hashlib
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path

_ROOT_DIR = Path(__file__).resolve().parents[2]
if str(_ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(_ROOT_DIR))

from security.crypto.kaip_signer import KaipPackageSigner


@dataclass(frozen=True)
class ReferenceMobileTarget:
    codename: str
    device_name: str
    chipset: str
    bootloader_base: str
    unlock_command: str


REFERENCE_HARDWARE: tuple[ReferenceMobileTarget, ...] = (
    ReferenceMobileTarget(
        codename="panther",
        device_name="Google Pixel 7",
        chipset="Google Tensor G2 (GS201)",
        bootloader_base="AOSP ABL / Fastboot-compatible",
        unlock_command="fastboot flashing unlock",
    ),
    ReferenceMobileTarget(
        codename="shiba",
        device_name="Google Pixel 8",
        chipset="Google Tensor G3 (Zuma)",
        bootloader_base="AOSP ABL / Fastboot-compatible",
        unlock_command="fastboot flashing unlock",
    ),
    ReferenceMobileTarget(
        codename="FP5",
        device_name="Fairphone 5",
        chipset="Qualcomm QCM6490",
        bootloader_base="AOSP Little Kernel (LK) / ABL Fastboot",
        unlock_command="fastboot flashing unlock",
    ),
)

USER_INSTALL_FLOW = (
    "Enable Developer Options -> OEM unlocking and USB debugging in the existing Android OS.",
    "Reboot to bootloader (`adb reboot bootloader`) and unlock explicitly: `fastboot flashing unlock` (your own informed action).",
    "This repository contains signed synthetic staging payloads only; it has no bootable phone ROM to flash.",
    "For phones, use the launcher, Android DSU where supported, or an upstream device-specific port.",
    "Complete Android first-boot Onboarding in the existing OS; the synthetic KAIN payload does not boot.",
)


def build_mobile_flash_images(out_dir: Path, target_codename: str = "panther") -> dict[str, Path]:
    """Create signed synthetic phone test payloads; never package them as a flashable ROM."""
    target = next((t for t in REFERENCE_HARDWARE if t.codename == target_codename), REFERENCE_HARDWARE[0])
    out_dir.mkdir(parents=True, exist_ok=True)

    boot_img = out_dir / "boot.img"
    # Standard Android boot image v2/v4 header magic ('ANDROID!') + Obsidian Neon + cmdline
    cmdline = (
        f"androidboot.hardware={target.codename} androidboot.selinux=enforcing "
        f"androidboot.kain.profile=mobile KAIN_THEME=obsidian_neon "
        f"kain.first_boot.onboarding=1 kain.recovery.combo=power_volup"
    ).encode("utf-8")
    boot_payload = b"ANDROID!" + cmdline.ljust(512, b"\x00") + b"\x00" * 65536
    boot_img.write_bytes(boot_payload)

    system_img = out_dir / "system.img"
    sys_meta = (
        f"KAIN_OS_MOBILE_EXT4_SYSTEM\n"
        f"TARGET={target.device_name} ({target.chipset})\n"
        f"BOOTLOADER_BASE={target.bootloader_base}\n"
        f"RECOVERY_ENTRY=KAIN_OS_Mobile_Recovery\n"
        f"ONBOARDING_WIZARD=1\n"
    ).encode("utf-8")
    system_img.write_bytes(sys_meta.ljust(4096, b"\x00") + b"\x00" * 131072)

    sha_lines = []
    for p in (boot_img, system_img):
        h = hashlib.sha256(p.read_bytes()).hexdigest()
        sha_lines.append(f"{h}  {p.name}")
    sha_file = out_dir / "SHA256SUMS"
    sha_text = "\n".join(sha_lines) + "\n"
    sha_file.write_bytes(sha_text.encode("utf-8"))

    # Sign manifest with platform Ed25519 key (custom-ROM style signing)
    signer = KaipPackageSigner()
    from cryptography.hazmat.primitives import serialization
    priv_pem = signer.key_dir / "developer_ed25519.pem"
    pub_pem = signer.key_dir / "developer_ed25519_pub.pem"
    priv_key = serialization.load_pem_private_key(priv_pem.read_bytes(), password=None)
    sig_bytes = priv_key.sign(sha_file.read_bytes())
    sig_file = out_dir / "SHA256SUMS.sig"
    sig_file.write_bytes(sig_bytes)

    pub_copy = out_dir / "release_ed25519_pub.pem"
    if pub_pem.exists():
        shutil.copy2(pub_pem, pub_copy)

    flash_sh = out_dir / "flash_kain_mobile.sh"
    flash_sh.write_text(
        f"""#!/usr/bin/env bash
echo "KAIN_OS has no bootable ROM for {target.device_name} ({target.codename})." >&2
echo "boot.img and system.img here are synthetic test payloads; flashing is disabled." >&2
echo "Use the KAIN launcher, Android DSU where supported, or a device-specific upstream port." >&2
exit 2
""",
        encoding="utf-8",
        newline="\n",
    )

    return {
        "boot_img": boot_img,
        "system_img": system_img,
        "sha256sums": sha_file,
        "sig": sig_file,
        "pub_key": pub_copy,
        "flash_sh": flash_sh,
    }


def check_fastboot_backend() -> str | None:
    return shutil.which("fastboot")
