"""kain_release.py — KAIN_OS 1.0.0 Release Metadata, Channels & Diagnostics Bug-Report Bundle."""

from __future__ import annotations

import json
import zipfile
from datetime import datetime
from pathlib import Path
from typing import Any

from services.hardware.kain_hardware_probe import HardwareProbe
from services.init.kain_boot_manager import KainBootManager

KAIN_OS_VERSION = "1.0.0"
RELEASE_CHANNELS = ("Stable", "Beta", "Dev")


def generate_bug_report_bundle(out_dir: Path, extra_state: dict[str, Any] | None = None) -> Path:
    """Create a sanitized diagnostics zip bundle (logs + device state, zero personal files)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    bundle_path = out_dir / f"kain_os_bugreport_{KAIN_OS_VERSION}_{ts}.zip"

    boot_mgr = KainBootManager()
    hw = HardwareProbe.probe_all_hardware()
    report = {
        "kain_os_version": KAIN_OS_VERSION,
        "generated_at": datetime.now().isoformat(),
        "boot_state": boot_mgr.state,
        "boot_logs_tail": boot_mgr.read_boot_logs(tail=40),
        "hardware": {
            "os": hw.get("os"),
            "arch": hw.get("arch"),
            "cpu": hw.get("cpu"),
            "live": hw.get("live"),
            "detected_form_factor": hw.get("detected_form_factor"),
        },
        "runtime": extra_state or {},
    }

    with zipfile.ZipFile(bundle_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("diagnostics.json", json.dumps(report, indent=2))
    return bundle_path
