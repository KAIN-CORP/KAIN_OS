#!/usr/bin/env python3
"""
Host tests for the feature modules added alongside kain-authd:
permission broker, Pulse, Black Box, Time Machine, Safe Install.

These prove the local policy/logic only. They do not prove portal, PipeWire,
btrfs or sandbox enforcement on the Linux image.
"""

import json
import sys
from pathlib import Path

import pytest

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT_DIR))

from security.privacy.kain_permission_broker import PermissionBroker  # noqa: E402
from services.system import kain_pulse  # noqa: E402
from services.system.kain_blackbox import BlackBox  # noqa: E402
from services.backup.kain_time_machine import TimeMachine  # noqa: E402
from sdk.kain_safe_install import (  # noqa: E402
    create_trial_sandbox,
    describe_manifest,
    trial_risks,
)


class Clock:
    def __init__(self, start=1_800_000_000.0):
        self.now = start

    def __call__(self):
        return self.now


def test_permission_grant_once_is_consumed_and_revoked(tmp_path):
    clock = Clock()
    b = PermissionBroker(tmp_path / "g.json", tmp_path / "t.jsonl", clock=clock)
    b.grant("org.kainos.camera", "camera", scope="once")
    assert b.is_granted("org.kainos.camera", "camera")
    assert b.record_access("org.kainos.camera", "camera", resource="viewfinder")
    assert not b.is_granted("org.kainos.camera", "camera")

    b.grant("org.kainos.chat", "microphone", scope="while_using")
    assert b.revoke("org.kainos.chat", "microphone") == 1
    assert not b.is_granted("org.kainos.chat", "microphone")

    events = [e["event"] for e in b.timeline()]
    assert "grant" in events and "access" in events and "revoke" in events


def test_permission_auto_revoke_unused(tmp_path):
    clock = Clock()
    b = PermissionBroker(tmp_path / "g.json", tmp_path / "t.jsonl", clock=clock)
    b.grant("org.kainos.maps", "location", scope="while_using")
    clock.now += 91 * 86400
    revoked = b.auto_revoke_unused(90)
    assert revoked == ["org.kainos.maps::location"]
    assert not b.is_granted("org.kainos.maps", "location")


def test_privacy_receipt_and_honest_indicator(tmp_path):
    clock = Clock()
    b = PermissionBroker(tmp_path / "g.json", tmp_path / "t.jsonl", clock=clock)
    assert b.indicator_state("camera")["active"] is None
    assert b.indicator_state("camera")["source"] == "unknown"
    b.set_indicator_provider({"camera": True}, source="pipewire-test")
    assert b.indicator_state("camera")["active"] is True

    b.grant("org.kainos.camera", "camera", scope="while_using")
    b.record_access("org.kainos.camera", "camera")
    b.record_access("org.kainos.camera", "camera")
    receipt = b.privacy_receipt(0, clock.now + 1)
    assert receipt["total_accesses"] == 2
    assert "org.kainos.camera: 2 accesses" in receipt["summary_lines"][0]


def test_pulse_snapshot_and_plain_word_anomaly():
    snap = kain_pulse.snapshot({
        "cpu_pct": 96, "ram_used_pct": 95, "disk_used_pct": 93,
        "battery_pct": 10, "has_battery": True, "ac_connected": False,
        "temperature_c": 88,
    })
    assert snap["cpu_pct"] == 96
    history = [
        {"cpu_pct": 95, "ram_used_pct": 95, "disk_used_pct": 93,
         "battery_pct": 10, "battery_plugged": False, "temperature_c": 88}
        for _ in range(4)
    ]
    explained = {e["metric"]: e for e in kain_pulse.explain(history)}
    assert explained["cpu_pct"]["level"] == "high"
    assert "CPU" in explained["cpu_pct"]["message"]
    assert explained["disk_used_pct"]["level"] == "high"
    assert explained["battery_pct"]["level"] == "low"

    unknown = kain_pulse.snapshot({"has_battery": False})
    assert unknown["battery_pct"] is None


def test_blackbox_scrubs_secrets_on_export(tmp_path):
    box = BlackBox(tmp_path / "blackbox.jsonl", max_events=20, clock=Clock())
    box.record("crash", "password=SuperSecret123 token=abc.def user@example.com")
    box.record("power", "battery dropped")

    dest = box.export_redacted(tmp_path / "export.jsonl")
    text = dest.read_text(encoding="utf-8")
    assert "SuperSecret123" not in text
    assert "abc.def" not in text
    assert "user@example.com" not in text
    assert "[REDACTED]" in text

    small = BlackBox(tmp_path / "ring.jsonl", max_events=3, clock=Clock())
    for i in range(5):
        small.record("noise", f"event {i}")
    assert len(small.events()) == 3  # ring trimmed


def test_time_machine_snapshot_tamper_and_rollback(tmp_path):
    tm = TimeMachine(tmp_path / "snaps")
    settings = tmp_path / "settings.conf"
    settings.write_text("theme=obsidian\nfocus=on\n", encoding="utf-8")

    snap = tm.snapshot(settings, label="before_update")
    assert tm.verify(snap["id"])
    settings.write_text("theme=broken\n", encoding="utf-8")
    assert tm.verify(snap["id"])  # snapshot itself is unchanged

    tm.rollback(snap["id"], settings)
    assert "theme=obsidian" in settings.read_text(encoding="utf-8")

    # Tamper with the snapshot payload: verification must fail.
    payload = tm.store / snap["id"] / "settings.conf"
    payload.write_text("tampered", encoding="utf-8")
    assert tm.verify(snap["id"]) is False
    with pytest.raises(ValueError):
        tm.rollback(snap["id"], settings)


def test_safe_install_plain_language_trial_and_risks(tmp_path):
    manifest = {
        "name": "Sketchy Tool",
        "permissions": ["camera", "location", "storage"],
        "network": "internet",
        "background": True,
    }
    lines = describe_manifest(manifest)
    assert any("use the camera" in line for line in lines)
    assert any("know your location" in line for line in lines)
    assert "Trial mode" in "\n".join(lines)
    risks = trial_risks(manifest)
    assert any(r.startswith("location:") for r in risks)
    assert any(r.startswith("network:") for r in risks)

    trial = create_trial_sandbox("org.example.sketchy", manifest, base=tmp_path / "trials")
    assert (trial / "README_FAKE_DATA.txt").exists() or (trial / "home" / "README_FAKE_DATA.txt").exists()
    profile = json.loads((trial / "profile.json").read_text(encoding="utf-8"))
    assert profile["executed"] is False
    assert profile["trial_data"] == "fake-seed-only"
