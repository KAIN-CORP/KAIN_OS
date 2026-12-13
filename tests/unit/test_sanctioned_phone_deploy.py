#!/usr/bin/env python3
"""
test_sanctioned_phone_deploy.py — Verify R3 zero-bypass sanctioned multi-OS phone
deployment CLI/API, locked-device rejections, stub-flash safety guards, and
repo-wide policy compliance across phone scripts and documentation.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from mobile import sanctioned_deploy as sd
from tools.override.kain_override_protocol import OSOverrideEngine


def test_list_paths_cli_and_api():
    data = sd.list_sanctioned_paths()
    assert data["policy"] == "R3_ZERO_BYPASS_SANCTIONED_ONLY"
    ids = {p["id"] for p in data["sanctioned_paths"]}
    assert ids == {
        "oem_unlock_fastboot",
        "android_dsu_loader",
        "pmos_halium",
        "apk_launcher_container",
    }

    proc = subprocess.run(
        [sys.executable, str(ROOT_DIR / "mobile" / "sanctioned_deploy.py"), "--list-paths", "--json"],
        cwd=str(ROOT_DIR),
        capture_output=True,
        text=True,
        check=True,
    )
    parsed = json.loads(proc.stdout)
    assert parsed["policy"] == "R3_ZERO_BYPASS_SANCTIONED_ONLY"
    assert len(parsed["sanctioned_paths"]) == 4
    assert len(parsed["vendor_lock_constraints"]) >= 5


def test_plan_eligible_vs_locked_and_vendor_restricted_devices():
    # Unlockable reference device without wipe confirmation remains read-only
    p_panther = sd.evaluate_device_plan("panther", backup_confirmed=True, confirm_wipe=False)
    assert p_panther.eligible_for_bare_metal is True
    assert p_panther.recommended_path == "oem_unlock_fastboot"
    assert p_panther.destructive_execution_authorized is False

    p_panther_ok = sd.evaluate_device_plan("panther", backup_confirmed=True, confirm_wipe=True)
    assert p_panther_ok.eligible_for_bare_metal is True
    assert p_panther_ok.destructive_execution_authorized is True

    p_fp5 = sd.evaluate_device_plan("fairphone-fp5")
    assert p_fp5.eligible_for_bare_metal is True
    assert p_fp5.recommended_path == "pmos_halium"

    # Locked / Knox / carrier / Huawei / Apple devices must NEVER plan bare-metal flash
    for dev, expected_fallback in (
        ("samsung", "apk_launcher_container"),
        ("knox", "apk_launcher_container"),
        ("SM-G998B", "apk_launcher_container"),
        ("verizon-pixel", "apk_launcher_container"),
        ("att-moto", "apk_launcher_container"),
        ("huawei-p40", "apk_launcher_container"),
        ("locked-android", "apk_launcher_container"),
        ("iphone15", "web_pwa_container"),
        ("ipad-pro", "web_pwa_container"),
        ("ios", "web_pwa_container"),
    ):
        plan = sd.evaluate_device_plan(dev, backup_confirmed=True, confirm_wipe=True)
        assert plan.eligible_for_bare_metal is False, f"{dev} should not be eligible for bare metal"
        assert plan.destructive_execution_authorized is False
        assert plan.recommended_path == expected_fallback
        assert plan.fallback_mode == expected_fallback

    # CLI check for locked device
    proc = subprocess.run(
        [sys.executable, str(ROOT_DIR / "mobile" / "sanctioned_deploy.py"), "plan", "--device", "samsung", "--json"],
        cwd=str(ROOT_DIR),
        capture_output=True,
        text=True,
        check=True,
    )
    cli_plan = json.loads(proc.stdout)
    assert cli_plan["eligible_for_bare_metal"] is False
    assert cli_plan["recommended_path"] == "apk_launcher_container"


def test_dsu_command_generation_and_input_validation():
    spec = sd.build_dsu_command("https://example.org/kain-gsi-arm64.img.gz", userdata_gb=8, system_gb=4)
    assert "com.android.dynsystem/com.android.dynsystem.VerificationActivity" in spec.adb_command
    assert "android.os.image.action.START_INSTALL" in spec.adb_command
    assert "--el KEY_USERDATA_SIZE 8589934592" in spec.adb_command
    assert "--el KEY_SYSTEM_SIZE 4294967296" in spec.adb_command

    with pytest.raises(ValueError):
        sd.build_dsu_command("javascript:alert(1)")
    with pytest.raises(ValueError):
        sd.build_dsu_command("https://example.org/gsi.img;rm -rf /")


def test_pmbootstrap_plan_writes_overlay_and_rejects_locked(tmp_path: Path):
    plan = sd.generate_pmbootstrap_plan("fairphone-fp5", tmp_path / "fp5")
    overlay_file = Path(plan.overlay_manifest_path)
    doc_file = Path(plan.plan_doc_path)
    assert overlay_file.is_file()
    assert doc_file.is_file()

    overlay = json.loads(overlay_file.read_text(encoding="utf-8"))
    assert overlay["device"] == "fairphone-fp5"
    assert overlay["policy"] == "SANCTIONED_OEM_UNLOCK_AND_PMBOOTSTRAP_ONLY"
    assert overlay["env"]["KAIN_PROFILE"] == "phone"

    with pytest.raises(ValueError):
        sd.generate_pmbootstrap_plan("samsung", tmp_path / "bad")
    with pytest.raises(ValueError):
        sd.generate_pmbootstrap_plan("iphone", tmp_path / "bad2")


def test_install_launcher_dry_run_verifies_apk_sha256():
    apk = ROOT_DIR / "dist" / "KAIN_OS_Launcher.apk"
    assert apk.is_file(), "dist/KAIN_OS_Launcher.apk must exist on disk"

    res = sd.install_launcher(apk_path=apk, dry_run=True)
    assert res.dry_run is True
    assert res.installed is False
    assert len(res.sha256) == 64
    assert any("KAIN_OS_Launcher.apk" in c for c in res.commands)
    assert any("com.kaincorp.launcher/.MainActivity" in c for c in res.commands)


def test_override_protocol_apk_and_knox_guard():
    proto_src = (ROOT_DIR / "tools" / "override" / "kain_override_protocol.py").read_text(encoding="utf-8")
    assert "dist/KAIN_OS_Launcher.apk" in proto_src
    assert "com.kaincorp.launcher/.MainActivity" in proto_src
    assert "packages/kain-shell-tablet-1.0.apk" not in proto_src
    assert "org.kainos.shell/.MainActivity" not in proto_src

    engine = OSOverrideEngine(dry_run=True)
    knox_phone = {
        "name": "Galaxy Test Phone",
        "vendor": "Samsung",
        "bootloader": "knox_secured",
        "battery_pct": 90,
    }
    ok = engine.execute_mobile_override(knox_phone, force_native=True)
    assert ok is True
    actions = {r["action"]: r for r in engine.results}
    assert "PARTITION_FLASH" not in actions, "Locked/Knox device must never flash partitions"
    assert actions["POLICY_GUARD"]["status"] == "WARN"
    assert "dist/KAIN_OS_Launcher.apk" in actions["SHELL_INSTALL"]["detail"]
    assert "com.kaincorp.launcher/.MainActivity" in actions["HOME_OVERRIDE"]["detail"]


def test_stub_flash_guards_and_r3_policy_compliance():
    # Synthetic phone payloads are never flashable, even with a force flag.
    for rel in (
        "dist/pendrive/phone_pendrive/fastboot_images/flash_kain_mobile.sh",
        "dist/pendrive/phone_pendrive/fastboot_images/flash_kain_mobile.bat",
    ):
        p = ROOT_DIR / rel
        assert p.is_file(), f"Missing fastboot stub script: {rel}"
        txt = p.read_text(encoding="utf-8")
        assert "--allow-stub-flash" not in txt
        assert "SYNTHETIC" in txt.upper()
        assert "fastboot flash" not in txt.lower()
        assert "exit /b 2" in txt.lower() or "exit 2" in txt.lower()
        if p.suffix == ".sh":
            assert b"\r" not in p.read_bytes(), "POSIX refusal script must use LF line endings"

    fastboot_py = (ROOT_DIR / "boot" / "bootloader" / "mobile_aosp_fastboot.py").read_text(encoding="utf-8")
    pendrives_py = (ROOT_DIR / "tools" / "release" / "build_device_pendrives.py").read_text(encoding="utf-8")
    assert "--allow-stub-flash" not in fastboot_py
    assert "--allow-stub-flash" not in pendrives_py
    assert not re.search(r"\bfastboot\s+flash\b", fastboot_py.lower())

    # Zero exploit/bypass policy scan across sanctioned phone scripts and docs
    real_status = (ROOT_DIR / "docs" / "REAL_OS_STATUS.md").read_text(encoding="utf-8")
    assert "EDL/fastboot" not in real_status

    forbidden_patterns = (
        re.compile(r"\bmtkclient\b", re.IGNORECASE),
        re.compile(r"\bcheckm8\b", re.IGNORECASE),
        re.compile(r"\bpalera1n\b", re.IGNORECASE),
        re.compile(r"\bdirtycow\b", re.IGNORECASE),
        re.compile(r"\bedl\b.{0,40}\b(flash|program|sahara|firehose)\b", re.IGNORECASE),
        re.compile(r"\bbrom\b.{0,40}\b(exploit|bypass|payload)\b", re.IGNORECASE),
        re.compile(r"\bfrp\s*bypass\b", re.IGNORECASE),
        re.compile(r"\bknox\s*(bypass|reset|spoof)\b", re.IGNORECASE),
        re.compile(r"\bunlock\s+code\s+generator\b", re.IGNORECASE),
    )

    audited_files = (
        "mobile/sanctioned_deploy.py",
        "tools/override/kain_override_protocol.py",
        "boot/bootloader/mobile_aosp_fastboot.py",
        "tools/release/build_device_pendrives.py",
        "docs/PHONE_MULTI_OS_GUIDE.md",
        "docs/REAL_OS_STATUS.md",
        "docs/UNIVERSAL_OS_OVERRIDE_MATRIX.md",
    )
    for rel in audited_files:
        text = (ROOT_DIR / rel).read_text(encoding="utf-8")
        for pat in forbidden_patterns:
            assert pat.search(text) is None, f"Forbidden exploit/bypass pattern {pat.pattern!r} found in {rel}"
