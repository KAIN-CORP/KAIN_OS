#!/usr/bin/env python3
"""
settings_store.py — KAIN_OS Persistent SQLite Settings Database with Schema Migrations & Live HAL Sync
Apache-2.0 | KAIN CORP
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parents[2]
DB_PATH = ROOT_DIR / "services" / "settings" / "kain_settings.db"

SCHEMA_VERSION = 2

DEFAULTS: dict[str, tuple[Any, str, str]] = {
    "system.version": ("1.0.0", "About & Updates", "KAIN_OS Semantic Version"),
    "system.release_channel": ("Stable", "About & Updates", "OTA Release Channel (Dev / Beta / Stable)"),
    "system.theme": ("Obsidian Neon", "Appearance", "Active OS visual theme"),
    "system.language": ("en", "Language & Region", "Primary UI language (en, ta, hi)"),
    "system.timezone": ("Local", "Date & Time", "System timezone"),
    "system.24h_clock": (True, "Date & Time", "Use 24-hour clock format"),
    "network.wifi": (True, "Network & Internet", "Wi-Fi adapter enabled"),
    "network.bluetooth": (True, "Connected Devices", "Bluetooth radio enabled"),
    "network.cellular_5g": (True, "Network & Internet", "Mobile 5G/4G data (Android/WWAN)"),
    "network.airplane_mode": (False, "Network & Internet", "Disable all wireless radios"),
    "network.private_dns": ("dns.quad9.net", "Network & Internet", "Encrypted DoH/DoT resolver"),
    "security.stealth_firewall": (True, "Privacy & Security", "Per-app zero-leak firewall"),
    "security.tor_vpn": (False, "Privacy & Security", "Route traffic over Tor/VPN"),
    "security.lockdown_mode": (False, "Privacy & Security", "Strict lockdown security profile"),
    "security.telemetry_opt_in": (False, "Privacy & Security", "Crash telemetry (strictly opt-in)"),
    "display.refresh_120hz": (True, "Display & Brightness", "Prefer 120Hz adaptive refresh rate"),
    "display.brightness": (90, "Display & Brightness", "Screen brightness percentage"),
    "display.night_light": (False, "Display & Brightness", "Warm color temperature filter"),
    "sound.volume": (75, "Sound & Haptics", "Master audio output volume"),
    "sound.haptics": (True, "Sound & Haptics", "Tactile feedback and UI sounds"),
    "power.profile": ("Balanced", "Battery & Power", "Power governor (Saver / Balanced / Performance)"),
    "accessibility.high_contrast": (False, "Accessibility", "High-contrast WCAG AA+ outlines"),
    "accessibility.reduce_motion": (False, "Accessibility", "Minimize spring animations"),
    "accessibility.large_text": (False, "Accessibility", "Increase UI font scaling"),
    "developer.usb_debugging": (True, "Developer Options", "Allow ADB & developer diagnostics"),
}


class SettingsStore:
    """SQLite-backed settings store with migrations and live hardware query."""

    def __init__(self, db_path: Path = DB_PATH):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self._migrate()

    def _migrate(self):
        cur = self._conn.cursor()
        cur.execute("CREATE TABLE IF NOT EXISTS meta (k TEXT PRIMARY KEY, v TEXT)")
        cur.execute(
            "CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value_json TEXT, category TEXT, description TEXT)"
        )
        cur.execute("SELECT v FROM meta WHERE k='schema_version'")
        row = cur.fetchone()
        ver = int(row[0]) if row else 0
        if ver < SCHEMA_VERSION:
            for k, (val, cat, desc) in DEFAULTS.items():
                cur.execute(
                    "INSERT OR IGNORE INTO settings(key, value_json, category, description) VALUES (?, ?, ?, ?)",
                    (k, json.dumps(val), cat, desc),
                )
            cur.execute("INSERT OR REPLACE INTO meta(k, v) VALUES ('schema_version', ?)", (str(SCHEMA_VERSION),))
            self._conn.commit()

    def get(self, key: str, default: Any = None) -> Any:
        cur = self._conn.cursor()
        cur.execute("SELECT value_json FROM settings WHERE key=?", (key,))
        row = cur.fetchone()
        if row is not None:
            return json.loads(row[0])
        if key in DEFAULTS:
            return DEFAULTS[key][0]
        return default

    def set(self, key: str, value: Any, category: str = "General", description: str = ""):
        if key in DEFAULTS:
            _, cat, desc = DEFAULTS[key]
            category = category if category != "General" else cat
            description = description or desc
        cur = self._conn.cursor()
        cur.execute(
            "INSERT OR REPLACE INTO settings(key, value_json, category, description) VALUES (?, ?, ?, ?)",
            (key, json.dumps(value), category, description),
        )
        self._conn.commit()

    def search(self, query: str) -> list[dict]:
        q = query.strip().lower()
        cur = self._conn.cursor()
        cur.execute("SELECT key, value_json, category, description FROM settings ORDER BY category, key")
        out = []
        for k, vj, cat, desc in cur.fetchall():
            if not q or q in k.lower() or q in cat.lower() or q in desc.lower():
                out.append({"key": k, "value": json.loads(vj), "category": cat, "description": desc})
        return out

    def schema_version(self) -> int:
        cur = self._conn.cursor()
        cur.execute("SELECT v FROM meta WHERE k='schema_version'")
        row = cur.fetchone()
        return int(row[0]) if row else 0

    def close(self):
        self._conn.close()
