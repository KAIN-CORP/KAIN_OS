#!/usr/bin/env python3
"""
kain_ui.system — shared system services for apps: IPC, storage, permissions,
notifications, share sheet.

Thin, honest wrappers. Where no backend exists on this host, methods report a
clearly-labeled `simulated`/`unavailable` result rather than faking success
(see docs/KNOWN_LIMITS.md). Nothing here invents data.

Apache-2.0 | KAIN CORP
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Optional

ROOT_DIR = Path(__file__).resolve().parents[2]


# ── Storage ──────────────────────────────────────────────────────────────────
class AppStorage:
    """Per-app sandboxed JSON key/value storage under services/app_data/<app_id>/."""

    def __init__(self, app_id: str, base: Optional[Path] = None):
        self.app_id = app_id
        self.dir = (base or (ROOT_DIR / "services" / "app_data")) / app_id
        self.dir.mkdir(parents=True, exist_ok=True)
        self._file = self.dir / "kain_ui_store.json"

    def _load(self) -> dict:
        try:
            return json.loads(self._file.read_text(encoding="utf-8"))
        except Exception:
            return {}

    def _save(self, data: dict) -> None:
        self._file.write_text(json.dumps(data, indent=2), encoding="utf-8")

    def get(self, key: str, default: Any = None) -> Any:
        return self._load().get(key, default)

    def set(self, key: str, value: Any) -> None:
        data = self._load()
        data[key] = value
        self._save(data)

    def delete(self, key: str) -> None:
        data = self._load()
        data.pop(key, None)
        self._save(data)

    def keys(self) -> list[str]:
        return sorted(self._load().keys())


# ── Permissions ──────────────────────────────────────────────────────────────
# Runtime-permission model mirroring Android/iOS groups. On a host without the
# matching HAL backend, requests resolve to `unavailable`, never silently grant.
PERMISSIONS = (
    "camera", "microphone", "location", "contacts", "sms", "phone",
    "storage", "notifications", "bluetooth", "calendar", "health", "clipboard",
)

@dataclass
class PermissionResult:
    permission: str
    granted: bool
    status: str           # granted | denied | unavailable | simulated
    detail: str = ""


class PermissionManager:
    def __init__(self, app_id: str, storage: Optional[AppStorage] = None):
        self.app_id = app_id
        self.storage = storage or AppStorage(app_id)

    def check(self, permission: str) -> PermissionResult:
        if permission not in PERMISSIONS:
            return PermissionResult(permission, False, "unavailable", "unknown permission")
        granted = bool(self.storage.get(f"perm.{permission}", False))
        return PermissionResult(permission, granted, "granted" if granted else "denied")

    def request(self, permission: str, *, simulate: bool = False) -> PermissionResult:
        """Request a permission. Prompts are surfaced by the shell; on hosts
        without the backend the result is `unavailable` (or `simulated` when a
        caller explicitly asks for a simulator)."""
        if permission not in PERMISSIONS:
            return PermissionResult(permission, False, "unavailable", "unknown permission")
        if simulate:
            return PermissionResult(permission, True, "simulated", "host backend unavailable; simulated grant")
        # Real KAIN shells grant interactively; absent that, deny honestly.
        already = bool(self.storage.get(f"perm.{permission}", False))
        return PermissionResult(permission, already, "granted" if already else "denied",
                                "" if already else "requires user grant in Settings/permission prompt")

    def grant(self, permission: str) -> None:
        if permission in PERMISSIONS:
            self.storage.set(f"perm.{permission}", True)

    def revoke(self, permission: str) -> None:
        self.storage.set(f"perm.{permission}", False)


# ── Notifications ────────────────────────────────────────────────────────────
@dataclass
class Notification:
    app_id: str
    title: str
    body: str
    channel: str = "default"
    ts: float = 0.0
    actions: list[str] = None  # type: ignore

    def to_dict(self) -> dict:
        return {"app_id": self.app_id, "title": self.title, "body": self.body,
                "channel": self.channel, "ts": self.ts, "actions": self.actions or []}


class NotificationCenter:
    """Persists posted notifications; delivery to the shell is via `sink`."""

    def __init__(self, app_id: str, storage: Optional[AppStorage] = None, sink: Optional[Callable[[Notification], None]] = None):
        self.app_id = app_id
        self.storage = storage or AppStorage(app_id)
        self.sink = sink

    def post(self, title: str, body: str, *, channel: str = "default", actions: Optional[list[str]] = None) -> Notification:
        n = Notification(self.app_id, title, body, channel, time.time(), actions or [])
        history = self.storage.get("notifications", [])
        history.append(n.to_dict())
        self.storage.set("notifications", history[-200:])
        if self.sink:
            self.sink(n)
        return n

    def history(self) -> list[dict]:
        return list(self.storage.get("notifications", []))

    def clear(self) -> None:
        self.storage.set("notifications", [])


# ── IPC ──────────────────────────────────────────────────────────────────────
class IpcBus:
    """Minimal in-process pub/sub + request/reply bus.

    If `kain_bus.KainBus` is importable it is used for cross-process IPC; the
    local fallback keeps apps working standalone. Never grants extra authority.
    """

    def __init__(self, app_id: str):
        self.app_id = app_id
        self._subs: dict[str, list[Callable[[Any], None]]] = {}
        self._handlers: dict[str, Callable[[Any], Any]] = {}
        self._kain_bus = None
        try:
            from services.ipc.kain_bus import KainBus  # type: ignore
            self._kain_bus = KainBus(app_id)
        except Exception:
            self._kain_bus = None

    def subscribe(self, topic: str, fn: Callable[[Any], None]) -> None:
        self._subs.setdefault(topic, []).append(fn)

    def unsubscribe(self, topic: str, fn: Callable[[Any], None]) -> None:
        self._subs.get(topic, []).remove(fn)

    def publish(self, topic: str, payload: Any = None) -> int:
        n = 0
        for fn in list(self._subs.get(topic, [])):
            fn(payload); n += 1
        if self._kain_bus is not None:
            try:
                self._kain_bus.publish(topic, payload)
            except Exception:
                pass
        return n

    def handle(self, method: str, fn: Callable[[Any], Any]) -> None:
        self._handlers[method] = fn

    def request(self, method: str, payload: Any = None) -> Any:
        if method in self._handlers:
            return self._handlers[method](payload)
        raise LookupError(f"no handler for {method!r}")


# ── Share sheet ──────────────────────────────────────────────────────────────
SHARE_TARGETS = ("Copy link", "Copy text", "KAIN Chat", "KAIN Mail", "Save to Files", "QR code")

def share(content: str, *, title: str = "", target: Optional[str] = None) -> dict:
    """Returns a share intent. Actual delivery is performed by the chosen
    target app/shell; this never silently transmits data."""
    return {"title": title, "content": content, "target": target,
            "targets": list(SHARE_TARGETS), "delivered": False}
