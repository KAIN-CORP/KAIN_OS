#!/usr/bin/env python3
"""
kain_safe_install.py — KAIN Safe Install: plain-language sandbox profiles and
trial sandboxes with fake data. Nothing is executed by this module; it renders
the manifest's sandbox profile in plain words and creates an isolated trial
directory seeded with clearly-fake data so users can inspect behaviour first.

VERIFIED-ON-VM for rendering/trial-dir creation. Enforcement (bubblewrap /
Flatpak portals) is wired on the Linux image, not here.

Apache-2.0 | KAIN CORP (original code; no third-party branding)
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

from sdk.kain_ui.system import SHARE_TARGETS

_PERMISSION_WORDS = {
    "camera": "use the camera",
    "microphone": "use the microphone",
    "location": "know your location",
    "contacts": "read your contacts",
    "sms": "read/send SMS",
    "phone": "place/read calls",
    "storage": "read/write your files",
    "notifications": "show notifications",
    "bluetooth": "use Bluetooth",
    "calendar": "read/write your calendar",
    "health": "read health data",
    "clipboard": "read the clipboard",
    "internet": "use the internet",
    "network": "use the network (Wi-Fi / mobile data / LAN)",
    "background": "run in the background",
}


def describe_manifest(manifest: dict) -> list[str]:
    lines: list[str] = []
    name = manifest.get("name") or manifest.get("app_id") or "this app"
    lines.append(f"{name} asks to:")
    perms = manifest.get("permissions") or manifest.get("capabilities") or []
    if not perms:
        lines.append("  • (nothing sensitive declared)")
    for p in perms:
        word = _PERMISSION_WORDS.get(str(p).lower(), str(p))
        lines.append(f"  • {word}  [{p}]")
    network = manifest.get("network")
    if isinstance(network, str):
        lines.append(f"Network: {network}")
    elif network:
        lines.append(f"Network: {network}")
    if manifest.get("background"):
        lines.append("Runs in the background: yes")
    files = manifest.get("files") or manifest.get("file_access")
    if files:
        lines.append(f"Files: {files}")
    lines.append(f"Share targets available: {', '.join(SHARE_TARGETS[:3])}…")
    lines.append("Trial mode: run first in a sandbox with fake data before granting real access.")
    return lines


def trial_risks(manifest: dict) -> list[str]:
    risks = []
    perms = {str(p).lower() for p in (manifest.get("permissions") or [])}
    if "location" in perms:
        risks.append("location: precise location can reveal where you live/work — prefer approximate/while-using")
    if "microphone" in perms or "camera" in perms:
        risks.append("sensors: expect visible camera/mic indicators; deny when not actively needed")
    if "storage" in perms:
        risks.append("files: broad file access can read documents/photos — prefer scoped folders")
    if "internet" in perms or "network" in perms or manifest.get("network"):
        risks.append("network: can contact servers — check the per-app network policy before enabling")
    if manifest.get("background"):
        risks.append("background: can wake the device and drain battery — review in Battery & Pulse")
    return risks or ["no elevated risks detected in the declared manifest"]


def create_trial_sandbox(app_id: str, manifest: dict, base: Optional[Path] = None) -> Path:
    """Create an isolated trial directory with fake seed data. Executes nothing."""
    base = Path(base or (Path(__file__).resolve().parents[1] / "services" / "app_data" / "_trial"))
    trial = base / app_id
    (trial / "home").mkdir(parents=True, exist_ok=True)
    (trial / "home" / "README_FAKE_DATA.txt").write_text(
        "KAIN Safe Install trial sandbox.\nAll files here are FAKE seed data for inspection only.\n", encoding="utf-8")
    (trial / "home" / "sample_note.txt").write_text("fake trial note — not user data\n", encoding="utf-8")
    profile = {
        "app_id": app_id,
        "manifest": manifest,
        "plain_language": describe_manifest(manifest),
        "risks": trial_risks(manifest),
        "trial_data": "fake-seed-only",
        "executed": False,
    }
    (trial / "profile.json").write_text(json.dumps(profile, indent=2), encoding="utf-8")
    return trial
