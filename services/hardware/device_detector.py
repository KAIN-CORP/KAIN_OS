#!/usr/bin/env python3
"""
device_detector.py — KAIN_OS Universal Weighted Device Detection & Profile Simulator
Apache-2.0 | KAIN CORP
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class DeviceSignals:
    diagonal_in: float = 14.0
    width_px: int = 1920
    height_px: int = 1080
    has_touch: bool = False
    has_stylus: bool = False
    has_keyboard: bool = True
    has_pointer: bool = True
    has_cellular: bool = False
    has_wrist_sensors: bool = False
    has_can_bus: bool = False
    detachable_keyboard: bool = False
    external_displays: int = 0
    ram_gb: float = 8.0
    is_vm: bool = False


SIMULATED_PROFILES: dict[str, DeviceSignals] = {
    "phone": DeviceSignals(diagonal_in=6.3, width_px=1080, height_px=2340, has_touch=True, has_keyboard=False, has_pointer=False, has_cellular=True, ram_gb=6.0),
    "tablet": DeviceSignals(diagonal_in=11.0, width_px=2560, height_px=1600, has_touch=True, has_stylus=True, has_keyboard=False, has_pointer=False, ram_gb=8.0),
    "laptop": DeviceSignals(diagonal_in=14.5, width_px=3000, height_px=1876, has_touch=True, has_keyboard=True, has_pointer=True, ram_gb=31.5),
    "convertible_undocked": DeviceSignals(diagonal_in=12.4, width_px=2560, height_px=1600, has_touch=True, has_stylus=True, has_keyboard=False, has_pointer=False, detachable_keyboard=True),
    "convertible_docked": DeviceSignals(diagonal_in=12.4, width_px=2560, height_px=1600, has_touch=True, has_stylus=True, has_keyboard=True, has_pointer=True, detachable_keyboard=True),
    "phone_dex": DeviceSignals(diagonal_in=6.3, width_px=1920, height_px=1080, has_touch=True, has_keyboard=True, has_pointer=True, has_cellular=True, external_displays=1),
    "watch": DeviceSignals(diagonal_in=1.9, width_px=450, height_px=450, has_touch=True, has_keyboard=False, has_pointer=False, has_wrist_sensors=True, ram_gb=2.0),
    "tv": DeviceSignals(diagonal_in=55.0, width_px=3840, height_px=2160, has_touch=False, has_keyboard=False, has_pointer=False, ram_gb=4.0),
    "auto": DeviceSignals(diagonal_in=10.2, width_px=1920, height_px=720, has_touch=True, has_keyboard=False, has_pointer=False, has_can_bus=True, ram_gb=4.0),
    "vm": DeviceSignals(diagonal_in=15.6, width_px=1920, height_px=1080, has_touch=False, has_keyboard=True, has_pointer=True, is_vm=True, ram_gb=4.0),
}


class DeviceDetector:
    """Fast (<1s), deterministic weighted scoring engine for universal KAIN_OS profile selection."""

    @staticmethod
    def score(sig: DeviceSignals) -> dict[str, int]:
        scores = {"MOBILE": 0, "TABLET": 0, "LAPTOP": 0, "WATCH": 0, "TV": 0, "AUTO": 0}

        if sig.has_cellular:
            scores["MOBILE"] += 50
        if sig.has_touch:
            scores["MOBILE"] += 30
            scores["TABLET"] += 35
        if sig.diagonal_in <= 7.0:
            scores["MOBILE"] += 35
        elif 7.0 < sig.diagonal_in <= 13.5:
            scores["TABLET"] += 35
        elif sig.diagonal_in >= 32.0 and not sig.has_touch and not sig.has_keyboard:
            scores["TV"] += 70

        if sig.has_stylus:
            scores["TABLET"] += 20
        if sig.has_keyboard:
            scores["LAPTOP"] += 45
            if not sig.has_cellular:
                scores["MOBILE"] -= 40
            if not sig.detachable_keyboard:
                scores["TABLET"] -= 25
        if sig.has_pointer:
            scores["LAPTOP"] += 35
        if sig.diagonal_in >= 11.0 and (sig.has_keyboard or sig.has_pointer):
            scores["LAPTOP"] += 25
        if sig.external_displays > 0 and sig.has_cellular and (sig.has_keyboard or sig.has_pointer):
            scores["LAPTOP"] += 50  # DeX-style desktop dock

        if sig.diagonal_in <= 2.5 and sig.has_wrist_sensors:
            scores["WATCH"] += 90
        if sig.has_can_bus:
            scores["AUTO"] += 95

        return scores

    @classmethod
    def detect_and_score(cls, sig: DeviceSignals) -> dict[str, Any]:
        t0 = time.perf_counter()
        scores = cls.score(sig)
        ranked = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)
        winner, top_score = ranked[0]
        second_score = ranked[1][1]
        margin = top_score - second_score
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 3)
        return {
            "profile": winner,
            "scores": scores,
            "margin": margin,
            "needs_user_choice": margin < 15,
            "low_ram_mode": sig.ram_gb < 3.0,
            "elapsed_ms": elapsed_ms,
        }

    @classmethod
    def from_host_hw(cls, hw_info: dict) -> dict[str, Any]:
        live = hw_info.get("live", {})
        gpus = hw_info.get("gpus", [])
        w = gpus[0].get("width", 1920) if gpus else 1920
        h = gpus[0].get("height", 1080) if gpus else 1080
        touch_pts = int(live.get("touch_points", 0))
        sig = DeviceSignals(
            diagonal_in=14.0,
            width_px=w,
            height_px=h,
            has_touch=touch_pts > 0,
            has_keyboard=True,
            has_pointer=True,
            has_cellular=False,
            ram_gb=float(live.get("ram_total_gb", 8.0)),
        )
        return cls.detect_and_score(sig)

    @classmethod
    def simulate(cls, name: str) -> dict[str, Any]:
        if name not in SIMULATED_PROFILES:
            raise KeyError(f"Unknown simulated profile: {name}")
        return cls.detect_and_score(SIMULATED_PROFILES[name])
