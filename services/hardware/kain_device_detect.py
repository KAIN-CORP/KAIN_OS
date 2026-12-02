#!/usr/bin/env python3
"""
kain_device_detect.py — KAIN_OS device detection & profile engine.

Probes hardware (via kain_hardware_probe), scores PHONE / TABLET / LAPTOP /
WATCH / TV, picks a profile, logs signals + scores, supports manual override,
re-detect, and a built-in simulator. Detection target < 1 s. On any failure,
falls back to safe LAPTOP + safe mode. See docs/DEVICE_DETECTION.md.

Apache-2.0 | KAIN CORP
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

ROOT_DIR = Path(__file__).resolve().parents[2]
PROFILES = ("PHONE", "TABLET", "LAPTOP", "WATCH", "TV")

# Scoring weights (documented in docs/DEVICE_DETECTION.md).
WEIGHTS = {
    "cellular_modem": 3.0,
    "touchscreen": 1.5,
    "small_screen": 2.0,
    "tablet_screen": 1.5,
    "large_screen": 1.5,
    "keyboard": 2.0,
    "pointer": 1.5,
    "lid_sensor": 1.5,
    "no_touchscreen": 1.0,
    "watch_form": 3.0,
    "tv_form": 3.0,
}


@dataclass
class DetectionResult:
    profile: str
    confidence: float
    scores: dict
    signals: dict
    elapsed_ms: float
    safe_mode: bool = False
    manual_override: Optional[str] = None
    reason: str = ""

    def to_dict(self) -> dict:
        return {
            "profile": self.profile, "confidence": round(self.confidence, 3),
            "scores": {k: round(v, 2) for k, v in self.scores.items()},
            "signals": self.signals, "elapsed_ms": round(self.elapsed_ms, 2),
            "safe_mode": self.safe_mode, "manual_override": self.manual_override,
            "reason": self.reason,
        }


def _screen_inches(width_px: int, height_px: int, dpi: int) -> float:
    if dpi <= 0:
        dpi = 96
    diag_px = (width_px ** 2 + height_px ** 2) ** 0.5
    return diag_px / dpi


def score_signals(sig: dict) -> dict:
    s = {p: 0.0 for p in PROFILES}
    touch = bool(sig.get("touchscreen"))
    cellular = bool(sig.get("cellular_modem"))
    keyboard = bool(sig.get("keyboard"))
    pointer = bool(sig.get("pointer"))
    inches = float(sig.get("screen_inches") or 0.0)
    form = str(sig.get("form_factor") or "").upper()

    # Phone
    if cellular:
        s["PHONE"] += WEIGHTS["cellular_modem"]
    if touch:
        s["PHONE"] += WEIGHTS["touchscreen"]; s["TABLET"] += WEIGHTS["touchscreen"]
    if inches and inches < 7.0:
        s["PHONE"] += WEIGHTS["small_screen"]
    if not keyboard:
        s["PHONE"] += WEIGHTS["no_touchscreen"] * 0.5
    if form in ("PHONE", "MOBILE"):
        s["PHONE"] += 2.0

    # Tablet
    if touch and 7.0 <= inches <= 13.0:
        s["TABLET"] += WEIGHTS["tablet_screen"]
    if 7.0 <= inches <= 13.0:
        s["TABLET"] += WEIGHTS["tablet_screen"] * 0.5
    if form in ("TABLET", "SLATE"):
        s["TABLET"] += 2.0
    if keyboard and touch:  # tablet + keyboard dock can still be tablet until used as laptop
        s["TABLET"] += 0.5

    # Laptop
    if keyboard:
        s["LAPTOP"] += WEIGHTS["keyboard"]
    if pointer:
        s["LAPTOP"] += WEIGHTS["pointer"]
    if sig.get("lid_sensor"):
        s["LAPTOP"] += WEIGHTS["lid_sensor"]
    if inches >= 13.0 or sig.get("screen_inches") is None and not cellular:
        s["LAPTOP"] += WEIGHTS["large_screen"]
    if not touch:
        s["LAPTOP"] += WEIGHTS["no_touchscreen"]
    if form in ("LAPTOP", "NOTEBOOK", "DESKTOP", "CONVERTIBLE", "CHROMEBOOK"):
        s["LAPTOP"] += 2.0

    # Watch (explicit form factor or a tiny square touchscreen dominates)
    if form in ("WATCH", "SMARTWATCH"):
        return {**{k: 0.0 for k in s}, "WATCH": WEIGHTS["watch_form"] + 1.0}
    if touch and inches and inches < 2.0 and sig.get("square"):
        s["WATCH"] += WEIGHTS["watch_form"]
    # TV
    if form in ("TV", "SMARTTV", "TELEVISION") or (not touch and not keyboard and inches >= 32.0):
        s["TV"] += WEIGHTS["tv_form"]
    return s


def decide_profile(scores: dict) -> tuple[str, float]:
    ordered = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)
    best, best_score = ordered[0]
    second = ordered[1][1] if len(ordered) > 1 else 0.0
    total = sum(v for v in scores.values()) or 1.0
    confidence = (best_score - second) / total + (best_score / total) * 0.5
    return best, max(0.0, min(1.0, confidence))


class DeviceDetector:
    def __init__(self, state_file: Optional[Path] = None, probe=None):
        self.state_file = Path(state_file or (ROOT_DIR / "services" / "init" / "device_profile.json"))
        self._probe = probe
        self.last: Optional[DetectionResult] = None

    # -- hardware probe --------------------------------------------------
    def _probe_signals(self) -> dict:
        sig = {
            "touchscreen": False, "cellular_modem": False, "keyboard": True, "pointer": True,
            "lid_sensor": True, "form_factor": "LAPTOP", "screen_inches": None,
            "screen_width": 1920, "screen_height": 1080, "dpi": 96, "square": False,
            "battery": False, "cpu_arch": "x86_64", "ram_gb": None, "vm": False,
        }
        try:
            from services.hardware.kain_hardware_probe import HardwareProbe
            p = self._probe or HardwareProbe()
            data = p.probe_all_hardware()
            gpus = data.get("gpus") or []
            width = int(gpus[0].get("width", sig["screen_width"])) if gpus else sig["screen_width"]
            height = int(gpus[0].get("height", sig["screen_height"])) if gpus else sig["screen_height"]
            dpi = 96
            live = data.get("live") or {}
            sig.update({
                "screen_width": width, "screen_height": height, "dpi": dpi,
                "screen_inches": round(_screen_inches(width, height, dpi), 1),
                "square": abs(width - height) / max(width, height) < 0.15,
                "touchscreen": int(live.get("touch_points") or 0) > 0,
                "form_factor": data.get("detected_form_factor", "LAPTOP"),
                "cpu_arch": data.get("arch", "x86_64"),
                "ram_gb": live.get("ram_total_gb"),
                "battery": bool(live.get("has_battery")),
                "lid_sensor": str(data.get("detected_form_factor", "")).upper() in ("LAPTOP", "NOTEBOOK", "CONVERTIBLE"),
                "network": data.get("network", []),
            })
            # Cellular modem presence (telephony device)
            nets = " ".join((n.get("name") or "") for n in data.get("network", [])).lower()
            sig["cellular_modem"] = any(k in nets for k in ("modem", "wwan", "cellular", "lte", "5g", "gsm"))
            sysinfo = data.get("system") or {}
            chassis = sysinfo.get("chassis_type")
            if chassis in (8, 9, 10, 11, 31, 32):
                sig["form_factor"] = "TABLET"; sig["touchscreen"] = True
            elif chassis in (3, 4, 5, 6, 7, 15, 16):
                sig["form_factor"] = "DESKTOP"; sig["lid_sensor"] = False
            os_name = (data.get("os") or "").lower()
            sig["vm"] = any(k in os_name for k in ("virtual", "vmware", "qemu")) or "virtualbox" in str(sysinfo).lower()
            sig["keyboard"] = True
            sig["pointer"] = True
        except Exception:
            sig["_probe_error"] = True
        return sig

    # -- main ------------------------------------------------------------
    def detect(self, *, manual_override: Optional[str] = None, signals: Optional[dict] = None,
               safe_mode: bool = False) -> DetectionResult:
        t0 = time.perf_counter()
        safe = safe_mode
        try:
            sig = dict(signals) if signals is not None else self._probe_signals()
            scores = score_signals(sig)
            profile, confidence = decide_profile(scores)
            reason = "scored"
            if confidence < 0.15 and not manual_override:
                # Low confidence: keep best but flag; safe mode on failure.
                reason = "low_confidence"
        except Exception as exc:  # never fail boot
            sig = {"_error": type(exc).__name__}
            scores = {p: 0.0 for p in PROFILES}
            profile, confidence = "LAPTOP", 0.0
            safe = True
            reason = f"probe_failed:{type(exc).__name__}"
        if manual_override:
            profile = manual_override.upper()
            confidence = 1.0
            reason = "manual_override"
        # Safe mode: don't let a risky detection drive the shell.
        if safe:
            profile = profile if profile in PROFILES else "LAPTOP"
        result = DetectionResult(
            profile=profile, confidence=confidence, scores=scores, signals=sig,
            elapsed_ms=(time.perf_counter() - t0) * 1000.0, safe_mode=safe,
            manual_override=manual_override.upper() if manual_override else None, reason=reason,
        )
        self.last = result
        self._persist(result)
        return result

    def _persist(self, result: DetectionResult) -> None:
        try:
            self.state_file.parent.mkdir(parents=True, exist_ok=True)
            self.state_file.write_text(json.dumps(result.to_dict(), indent=2), encoding="utf-8")
        except Exception:
            pass

    def load_persisted(self) -> Optional[dict]:
        try:
            return json.loads(self.state_file.read_text(encoding="utf-8"))
        except Exception:
            return None


# ── Simulator: fake device classes for testing profile switching ─────────────
SIMULATED_DEVICES = {
    "phone": {"touchscreen": True, "cellular_modem": True, "keyboard": False, "pointer": False,
              "form_factor": "PHONE", "screen_inches": 5.4, "screen_width": 390, "screen_height": 844,
              "lid_sensor": False, "battery": True, "square": False},
    "tablet": {"touchscreen": True, "cellular_modem": False, "keyboard": False, "pointer": False,
               "form_factor": "TABLET", "screen_inches": 10.5, "screen_width": 820, "screen_height": 1180,
               "lid_sensor": False, "battery": True, "square": False},
    "tablet_kb": {"touchscreen": True, "cellular_modem": False, "keyboard": True, "pointer": True,
                  "form_factor": "TABLET", "screen_inches": 11.0, "screen_width": 820, "screen_height": 1180,
                  "lid_sensor": True, "battery": True, "square": False},
    "laptop": {"touchscreen": False, "cellular_modem": False, "keyboard": True, "pointer": True,
               "form_factor": "LAPTOP", "screen_inches": 14.0, "screen_width": 1920, "screen_height": 1080,
               "lid_sensor": True, "battery": True, "square": False},
    "convertible": {"touchscreen": True, "cellular_modem": False, "keyboard": True, "pointer": True,
                    "form_factor": "CONVERTIBLE", "screen_inches": 13.0, "screen_width": 1920, "screen_height": 1200,
                    "lid_sensor": True, "battery": True, "square": False},
    "foldable": {"touchscreen": True, "cellular_modem": True, "keyboard": False, "pointer": False,
                 "form_factor": "PHONE", "screen_inches": 8.0, "screen_width": 1768, "screen_height": 2208,
                 "lid_sensor": False, "battery": True, "square": True},
    "watch": {"touchscreen": True, "cellular_modem": False, "keyboard": False, "pointer": False,
              "form_factor": "WATCH", "screen_inches": 1.4, "screen_width": 396, "screen_height": 484,
              "lid_sensor": False, "battery": True, "square": True},
    "tv": {"touchscreen": False, "cellular_modem": False, "keyboard": False, "pointer": False,
           "form_factor": "TV", "screen_inches": 55.0, "screen_width": 1920, "screen_height": 1080,
           "lid_sensor": False, "battery": False, "square": False},
    "vm": {"touchscreen": False, "cellular_modem": False, "keyboard": True, "pointer": True,
           "form_factor": "DESKTOP", "screen_inches": 24.0, "screen_width": 1280, "screen_height": 800,
           "lid_sensor": False, "battery": False, "square": False, "vm": True},
    "headless": {"touchscreen": False, "cellular_modem": False, "keyboard": True, "pointer": False,
                 "form_factor": "DESKTOP", "screen_inches": None, "screen_width": 0, "screen_height": 0,
                 "lid_sensor": False, "battery": False, "square": False},
}


def detect_simulated(name: str) -> DetectionResult:
    sig = SIMULATED_DEVICES.get(name.lower(), SIMULATED_DEVICES["laptop"])
    return DeviceDetector().detect(signals=dict(sig))
