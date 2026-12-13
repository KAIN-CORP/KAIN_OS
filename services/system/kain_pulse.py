#!/usr/bin/env python3
"""
kain_pulse.py — KAIN Pulse system-health view: live snapshot + ECG-style strip
data + plain-word anomaly explanations. Readings come from the real
HardwareProbe (host) or caller-supplied metrics; missing sensors are reported
as unknown, never invented. VERIFIED-ON-VM for logic/tests.

Apache-2.0 | KAIN CORP (original code)
"""

from __future__ import annotations

import statistics
import time
from typing import Optional

def snapshot(metrics: Optional[dict] = None) -> dict:
    if metrics is None:
        try:
            from services.hardware.kain_hardware_probe import HardwareProbe
            metrics = HardwareProbe.get_live_metrics()
        except Exception:
            metrics = {}
    def num(key):
        v = metrics.get(key)
        return v if isinstance(v, (int, float)) else None
    return {
        "ts": time.time(),
        "cpu_pct": num("cpu_pct"),
        "ram_used_pct": num("ram_used_pct"),
        "disk_used_pct": num("disk_used_pct"),
        "battery_pct": metrics.get("battery_pct") if metrics.get("has_battery") else None,
        "battery_plugged": bool(metrics.get("ac_connected")) if "ac_connected" in metrics else None,
        "temperature_c": num("temperature_c"),
        "network_mbps": num("network_mbps"),
    }


def strip_series(history: list[dict], key: str, points: int = 60) -> list[Optional[float]]:
    vals = [h.get(key) for h in history]
    vals = [v if isinstance(v, (int, float)) else None for v in vals]
    return vals[-points:]


def explain(history: list[dict]) -> list[dict]:
    """Plain-word anomaly explanations with confidence. Single samples are
    'observed'; sustained/spike patterns raise confidence."""
    out: list[dict] = []
    if not history:
        return out
    last = history[-1]
    def series(key):
        return [h[key] for h in history if isinstance(h.get(key), (int, float))]

    cpu = series("cpu_pct")
    if cpu:
        if cpu[-1] >= 90:
            sustained = len(cpu) >= 3 and all(v >= 85 for v in cpu[-3:])
            out.append({"metric": "cpu_pct", "level": "high" if sustained else "elevated",
                        "confidence": "high" if sustained else "medium",
                        "message": f"CPU at {cpu[-1]:.0f}%{' sustained over recent samples — check for a busy app (Task Manager)' if sustained else ' — momentary spike, likely fine if it settles'}"})
        if len(cpu) >= 10:
            mean = statistics.mean(cpu[:-1]); sd = statistics.pstdev(cpu[:-1]) or 1.0
            if cpu[-1] > mean + 3 * sd and cpu[-1] >= 50:
                out.append({"metric": "cpu_pct", "level": "spike", "confidence": "medium",
                            "message": f"CPU spiked to {cpu[-1]:.0f}% (usual ~{mean:.0f}%)"})
    ram = series("ram_used_pct")
    if ram and ram[-1] >= 92:
        out.append({"metric": "ram_used_pct", "level": "high", "confidence": "medium",
                    "message": f"Memory {ram[-1]:.0f}% used — apps may slow or swap; close unused apps"})
    disk = series("disk_used_pct")
    if disk and disk[-1] >= 90:
        out.append({"metric": "disk_used_pct", "level": "high", "confidence": "high",
                    "message": f"Disk {disk[-1]:.0f}% full — run Storage Doctor suggestions before it blocks updates"})
    bat = last.get("battery_pct")
    if isinstance(bat, (int, float)) and bat <= 15 and not last.get("battery_plugged"):
        out.append({"metric": "battery_pct", "level": "low", "confidence": "high",
                    "message": f"Battery low at {bat:.0f}% and not charging — plug in or enable saver"})
    temp = series("temperature_c")
    if temp and temp[-1] >= 85:
        out.append({"metric": "temperature_c", "level": "high", "confidence": "medium",
                    "message": f"Temperature {temp[-1]:.0f}°C — check vents/fan; sustained heat can throttle performance"})
    if not out:
        out.append({"metric": "overall", "level": "ok", "confidence": "high",
                    "message": "All sampled metrics within normal ranges"})
    return out
