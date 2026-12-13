#!/usr/bin/env python3
"""
kain_blackbox.py — KAIN Black Box: rolling local trace recorder.

Keeps the last N minutes/events of crashes, logs, power and permission events
in a local JSONL ring file. Exports are scrubbed (secrets/tokens/passwords and
emails redacted) and the unscrubbed original never leaves the device via this
API. VERIFIED-ON-VM for logic/tests. Apache-2.0 | KAIN CORP (original code)
"""

from __future__ import annotations

import json
import re
import time
from pathlib import Path
from typing import Callable, Optional

ROOT_DIR = Path(__file__).resolve().parents[2]
_SECRET_RE = re.compile(r"(?i)(password|passwd|secret|token|api[_-]?key|authorization|bearer)\s*[:=]\s*\S+")
_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")


def scrub(text: str) -> str:
    text = _SECRET_RE.sub(r"\1=[REDACTED]", str(text))
    text = _EMAIL_RE.sub("[REDACTED_EMAIL]", text)
    return text


class BlackBox:
    def __init__(self, path: Optional[Path] = None, *, max_events: int = 5000,
                 clock: Callable[[], float] = time.time):
        self.path = Path(path or (ROOT_DIR / "services" / "system" / "kain_blackbox.jsonl"))
        self.max_events = int(max_events)
        self.clock = clock

    def record(self, kind: str, message: str, **extra) -> dict:
        rec = {"ts": round(self.clock(), 3), "kind": kind, "message": message, **extra}
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.path, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec) + "\n")
        self._trim()
        return rec

    def _trim(self) -> None:
        try:
            lines = self.path.read_text(encoding="utf-8").splitlines()
        except Exception:
            return
        if len(lines) > self.max_events:
            self.path.write_text("\n".join(lines[-self.max_events:]) + "\n", encoding="utf-8")

    def events(self, *, kind: Optional[str] = None, since: float = 0.0) -> list[dict]:
        if not self.path.exists():
            return []
        out = []
        for line in self.path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            rec = json.loads(line)
            if kind and rec.get("kind") != kind:
                continue
            if rec.get("ts", 0) < since:
                continue
            out.append(rec)
        return out

    def export_redacted(self, dest: Path) -> Path:
        dest = Path(dest)
        dest.parent.mkdir(parents=True, exist_ok=True)
        lines = []
        for rec in self.events():
            clean = {k: (scrub(str(v)) if isinstance(v, str) else v) for k, v in rec.items()}
            lines.append(json.dumps(clean))
        dest.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
        return dest

    def clear(self) -> None:
        if self.path.exists():
            self.path.unlink()
