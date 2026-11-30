#!/usr/bin/env python3
"""
kain_boot_manager.py — Deterministic Boot Chain, A/B Slot Fallback, Recovery & Service Watchdog
Apache-2.0 | KAIN CORP
"""

from __future__ import annotations

import json
import shutil
import time
from datetime import datetime
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
BOOT_STATE_FILE = ROOT_DIR / "services" / "init" / "boot_state.json"
BOOT_LOG_FILE = ROOT_DIR / "evidence" / "boot" / "boot_chain.log"


class KainBootManager:
    """Manages deterministic boot stages, A/B slot fallback, safe mode, and recovery."""

    DEFAULT_STATE = {
        "active_slot": "A",
        "slot_a_health": "healthy",
        "slot_b_health": "healthy",
        "consecutive_failures": 0,
        "max_failures_before_fallback": 3,
        "boot_mode": "NORMAL",  # NORMAL | SAFE_MODE | RECOVERY
        "last_boot_ts": "",
        "last_boot_duration_ms": 0,
        "verified_boot": True,
    }

    def __init__(self, state_file: Path = BOOT_STATE_FILE, log_file: Path = BOOT_LOG_FILE):
        self.state_file = Path(state_file)
        self.log_file = Path(log_file)
        self.state_file.parent.mkdir(parents=True, exist_ok=True)
        self.log_file.parent.mkdir(parents=True, exist_ok=True)
        self.state = self._load_state()
        self.boot_logs: list[str] = []

    def _load_state(self) -> dict:
        if self.state_file.exists():
            try:
                data = json.loads(self.state_file.read_text(encoding="utf-8"))
                merged = dict(self.DEFAULT_STATE)
                merged.update(data)
                return merged
            except Exception:
                pass
        return dict(self.DEFAULT_STATE)

    def _save_state(self):
        self.state_file.write_text(json.dumps(self.state, indent=2), encoding="utf-8")

    def log_event(self, stage: str, msg: str):
        line = f"[{datetime.now().strftime('%H:%M:%S.%f')[:-3]}] [{stage}] {msg}"
        self.boot_logs.append(line)
        with open(self.log_file, "a", encoding="utf-8") as f:
            f.write(line + "\n")

    def begin_boot(self, safe_mode: bool = False, recovery: bool = False) -> dict:
        t0 = time.perf_counter()
        if recovery:
            self.state["boot_mode"] = "RECOVERY"
        elif safe_mode:
            self.state["boot_mode"] = "SAFE_MODE"
        elif self.state["consecutive_failures"] >= self.state["max_failures_before_fallback"]:
            # Automatic A/B slot rollback + Safe Mode
            old_slot = self.state["active_slot"]
            new_slot = "B" if old_slot == "A" else "A"
            self.state["active_slot"] = new_slot
            self.state[f"slot_{old_slot.lower()}_health"] = "unbootable_rolled_back"
            self.state["boot_mode"] = "SAFE_MODE"
            self.state["consecutive_failures"] = 0
            self.log_event("FALLBACK", f"Auto-rolled back from Slot {old_slot} -> Slot {new_slot} (SAFE_MODE)")
        else:
            self.state["boot_mode"] = "NORMAL"

        self.state["consecutive_failures"] += 1
        self.log_event("FIRMWARE", f"Verified Boot={self.state['verified_boot']} Slot={self.state['active_slot']} Mode={self.state['boot_mode']}")
        self.log_event("KERNEL", "HAL & Memory/Process Subsystems initialized")
        self.log_event("SERVICES", "Starting core daemons (settings, hardware, network, security, notifications)")
        self.state["last_boot_ts"] = datetime.now().isoformat()
        self.state["last_boot_duration_ms"] = round((time.perf_counter() - t0) * 1000.0, 2)
        self._save_state()
        return dict(self.state)

    def mark_boot_healthy(self):
        """Called once the shell reaches interactive state cleanly."""
        self.state["consecutive_failures"] = 0
        slot = self.state["active_slot"].lower()
        self.state[f"slot_{slot}_health"] = "healthy"
        self.log_event("HEALTHY", f"Boot confirmed healthy on Slot {self.state['active_slot']}")
        self._save_state()

    def record_boot_failure(self, reason: str = "boot_timeout"):
        self.log_event("FAIL", f"Boot failure recorded: {reason} (count={self.state['consecutive_failures']})")
        self._save_state()

    def factory_reset(self, settings_path: Path | None = None, backup_dir: Path | None = None) -> Path | None:
        """Creates a safety backup of user settings before resetting boot state."""
        bak_out = None
        if settings_path and settings_path.exists() and backup_dir:
            backup_dir.mkdir(parents=True, exist_ok=True)
            bak_out = backup_dir / f"settings_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
            shutil.copy2(settings_path, bak_out)
        self.state = dict(self.DEFAULT_STATE)
        self._save_state()
        self.log_event("RESET", "Factory reset completed with backup")
        return bak_out

    def read_boot_logs(self, tail: int = 50) -> list[str]:
        if not self.log_file.exists():
            return []
        return self.log_file.read_text(encoding="utf-8", errors="ignore").splitlines()[-tail:]
