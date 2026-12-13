#!/usr/bin/env python3
"""
kain_permission_broker.py — KAIN permission broker with timeline + receipts.

Models xdg-desktop-portal-style grants (once / while_using / always), records
every access to a timeline, produces plain-language daily Privacy receipts,
auto-revokes unused grants, and reports camera/mic/location indicators from
an injected provider state. On hosts where no kernel/PipeWire indicator
provider is wired, indicator state is honestly `unknown` — never faked.

This module is the policy core; enforcement on the Linux image goes through
the portal + sandbox + auditd. VERIFIED-ON-VM for the policy logic + tests.

Apache-2.0 | KAIN CORP (original code)
"""

from __future__ import annotations

import hashlib
import json
import re
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional

ROOT_DIR = Path(__file__).resolve().parents[2]
SCOPES = ("once", "while_using", "always")
SENSITIVE = ("camera", "microphone", "location", "contacts", "files", "clipboard", "bluetooth", "sensors")


@dataclass
class Grant:
    app_id: str
    permission: str
    scope: str
    granted_at: float
    expires_at: float = 0.0
    purpose: str = ""
    last_access_at: float = 0.0


class PermissionBroker:
    def __init__(self, store_path: Optional[Path] = None, timeline_path: Optional[Path] = None,
                 *, clock: Callable[[], float] = time.time):
        self.store_path = Path(store_path or (ROOT_DIR / "security" / "privacy" / "kain_permissions.json"))
        self.timeline_path = Path(timeline_path or (ROOT_DIR / "security" / "privacy" / "kain_timeline.jsonl"))
        self.clock = clock
        self._grants: dict[str, Grant] = {}
        self._indicators: dict[str, bool] = {}
        self._indicator_source = "unknown"
        self._load()

    # -- persistence --------------------------------------------------------
    def _load(self) -> None:
        try:
            if self.store_path.exists():
                data = json.loads(self.store_path.read_text(encoding="utf-8"))
                for key, g in data.items():
                    self._grants[key] = Grant(**g)
        except Exception:
            self._grants = {}

    def _save(self) -> None:
        self.store_path.parent.mkdir(parents=True, exist_ok=True)
        self.store_path.write_text(json.dumps(
            {k: vars_attr(v) for k, v in self._grants.items()}, indent=2), encoding="utf-8")

    @staticmethod
    def _key(app_id: str, permission: str) -> str:
        return f"{app_id}::{permission}"

    def _timeline_append(self, event: dict) -> None:
        rec = {"ts": round(self.clock(), 3), **event}
        rec["hash"] = hashlib.sha256(json.dumps(rec, sort_keys=True).encode()).hexdigest()
        self.timeline_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.timeline_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec) + "\n")

    def timeline(self, *, app_id: Optional[str] = None, permission: Optional[str] = None,
                 since: float = 0.0, until: float = float("inf")) -> list[dict]:
        if not self.timeline_path.exists():
            return []
        out = []
        for line in self.timeline_path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            rec = json.loads(line)
            if app_id and rec.get("app_id") != app_id:
                continue
            if permission and rec.get("permission") != permission:
                continue
            if not (since <= rec.get("ts", 0) <= until):
                continue
            out.append(rec)
        return out

    # -- indicator provider (honest unknown when unwired) --------------------
    def set_indicator_provider(self, state: dict[str, bool], source: str = "provider") -> None:
        self._indicators = dict(state)
        self._indicator_source = source

    def indicator_state(self, permission: str) -> dict:
        if permission not in self._indicators:
            return {"permission": permission, "active": None, "source": "unknown",
                    "note": "no kernel/PipeWire indicator provider wired on this host"}
        return {"permission": permission, "active": bool(self._indicators[permission]),
                "source": self._indicator_source}

    # -- grants -------------------------------------------------------------
    def is_granted(self, app_id: str, permission: str) -> bool:
        g = self._grants.get(self._key(app_id, permission))
        if not g:
            return False
        if g.expires_at and self.clock() > g.expires_at:
            del self._grants[self._key(app_id, permission)]
            self._save()
            return False
        return True

    def grant(self, app_id: str, permission: str, *, scope: str = "while_using",
              purpose: str = "", ttl_once_sec: float = 600.0) -> Grant:
        if scope not in SCOPES:
            raise ValueError(f"scope must be one of {SCOPES}")
        now = self.clock()
        expires = now + ttl_once_sec if scope == "once" else 0.0
        g = Grant(app_id, permission, scope, now, expires, purpose, now)
        self._grants[self._key(app_id, permission)] = g
        self._save()
        self._timeline_append({"event": "grant", "app_id": app_id, "permission": permission,
                               "scope": scope, "purpose": purpose})
        return g

    def revoke(self, app_id: str, permission: Optional[str] = None) -> int:
        keys = [k for k in self._grants if k.startswith(app_id + "::") and (permission is None or k.endswith("::" + permission))]
        for k in keys:
            del self._grants[k]
        if keys:
            self._save()
            self._timeline_append({"event": "revoke", "app_id": app_id, "permission": permission or "*"})
        return len(keys)

    def record_access(self, app_id: str, permission: str, *, resource: str = "",
                      allowed: Optional[bool] = None) -> bool:
        granted = self.is_granted(app_id, permission) if allowed is None else bool(allowed)
        g = self._grants.get(self._key(app_id, permission))
        if g:
            g.last_access_at = self.clock()
            self._save()
            if g.scope == "once":
                # one-time: consume after first recorded access
                del self._grants[self._key(app_id, permission)]
                self._save()
        ind = self.indicator_state(permission)
        self._timeline_append({"event": "access", "app_id": app_id, "permission": permission,
                               "resource": resource, "allowed": granted,
                               "indicator_active": ind["active"]})
        return granted

    def auto_revoke_unused(self, max_idle_days: float = 90.0) -> list[str]:
        now = self.clock()
        revoked = []
        for key, g in list(self._grants.items()):
            last = g.last_access_at or g.granted_at
            if now - last > max_idle_days * 86400:
                revoked.append(key)
                del self._grants[key]
                self._timeline_append({"event": "auto_revoke", "app_id": g.app_id,
                                       "permission": g.permission, "idle_days": round((now - last) / 86400, 1)})
        if revoked:
            self._save()
        return revoked

    def grants(self) -> list[dict]:
        return [vars_attr(g) for g in self._grants.values()]

    # -- privacy receipts ---------------------------------------------------
    def privacy_receipt(self, day_start: float, day_end: float) -> dict:
        events = [e for e in self.timeline(since=day_start, until=day_end) if e.get("event") == "access"]
        by_app: dict[str, dict] = {}
        for e in events:
            app = e.get("app_id", "?")
            perm = e.get("permission", "?")
            slot = by_app.setdefault(app, {"accesses": 0, "permissions": {}, "first": e["ts"], "last": e["ts"]})
            slot["accesses"] += 1
            slot["permissions"][perm] = slot["permissions"].get(perm, 0) + 1
            slot["first"] = min(slot["first"], e["ts"]); slot["last"] = max(slot["last"], e["ts"])
        lines = []
        for app in sorted(by_app):
            s = by_app[app]
            perms = ", ".join(f"{p} ×{n}" for p, n in sorted(s["permissions"].items()))
            lines.append(f"{app}: {s['accesses']} accesses ({perms})")
        return {"from": day_start, "to": day_end, "total_accesses": len(events),
                "apps": by_app, "summary_lines": lines or ["No recorded accesses in this period."]}


def vars_attr(g: Grant) -> dict:
    return {"app_id": g.app_id, "permission": g.permission, "scope": g.scope,
            "granted_at": g.granted_at, "expires_at": g.expires_at,
            "purpose": g.purpose, "last_access_at": g.last_access_at}
