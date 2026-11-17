"""
KAIN_OS Notification Manager — Section 32
iOS 18 / Android 15 quality notification system.
"""

from __future__ import annotations

import json
import os
import threading
import time
import uuid
from dataclasses import dataclass, field, asdict
from datetime import datetime
from enum import Enum
from typing import Any, Callable, Dict, List, Optional


# ─── Enums ────────────────────────────────────────────────────────────────────

class Priority(str, Enum):
    CRITICAL = "CRITICAL"   # Bypasses DND; full-screen intent
    HIGH     = "HIGH"       # Heads-up notification
    NORMAL   = "NORMAL"     # Standard
    LOW      = "LOW"        # No sound / vibration
    MIN      = "MIN"        # Never vibrates; drawer only


class Channel(str, Enum):
    SYSTEM_ALERTS = "system_alerts"
    CALLS         = "calls"
    MESSAGES      = "messages"
    MEDIA         = "media"
    DOWNLOADS     = "downloads"
    SECURITY      = "security"
    WEATHER       = "weather"
    REMINDERS     = "reminders"


# ─── Data classes ─────────────────────────────────────────────────────────────

@dataclass
class NotificationAction:
    name: str
    label: str
    icon: Optional[str] = None


@dataclass
class Notification:
    app_id:      str
    title:       str
    body:        str
    priority:    Priority          = Priority.NORMAL
    category:    str               = ""
    channel:     Channel           = Channel.SYSTEM_ALERTS
    actions:     List[NotificationAction] = field(default_factory=list)
    icon:        Optional[str]     = None
    group_key:   Optional[str]     = None
    badge_count: int               = 0
    is_ongoing:  bool              = False
    is_silent:   bool              = False
    # Filled by manager on post
    id:          str               = field(default_factory=lambda: str(uuid.uuid4()))
    timestamp:   str               = field(default_factory=lambda: datetime.utcnow().isoformat())
    snoozed_until: Optional[float] = None   # epoch seconds


# ─── NotificationManager ──────────────────────────────────────────────────────

EVIDENCE_DIR = os.path.join(
    os.path.dirname(__file__), "..", "..", "evidence", "notifications"
)


class NotificationManager:
    """
    Central hub for all KAIN_OS notifications.

    Thread-safe.  Persists a JSON log to evidence/notifications/.
    """

    def __init__(self, evidence_dir: str = EVIDENCE_DIR):
        self._lock      = threading.Lock()
        self._store: Dict[str, Notification] = {}            # id → Notification
        self._listeners: List[Callable[[str, Notification], None]] = []
        self._evidence_dir = os.path.abspath(evidence_dir)
        os.makedirs(self._evidence_dir, exist_ok=True)
        self._log_path = os.path.join(self._evidence_dir, "notification_log.json")
        self._load_log()

    # ── Persistence ──────────────────────────────────────────────────────────

    def _load_log(self) -> None:
        if os.path.exists(self._log_path):
            try:
                with open(self._log_path, "r", encoding="utf-8") as fh:
                    raw = json.load(fh)
                for item in raw:
                    n = self._dict_to_notification(item)
                    self._store[n.id] = n
            except Exception:
                pass  # corrupt log — start fresh

    def _save_log(self) -> None:
        try:
            entries = [self._notification_to_dict(n) for n in self._store.values()]
            with open(self._log_path, "w", encoding="utf-8") as fh:
                json.dump(entries, fh, indent=2)
        except Exception as exc:
            print(f"[NotificationManager] log write error: {exc}")

    @staticmethod
    def _notification_to_dict(n: Notification) -> dict:
        d = asdict(n)
        d["priority"] = n.priority.value
        d["channel"]  = n.channel.value
        d["actions"]  = [asdict(a) for a in n.actions]
        return d

    @staticmethod
    def _dict_to_notification(d: dict) -> Notification:
        actions = [NotificationAction(**a) for a in d.pop("actions", [])]
        d["priority"] = Priority(d.get("priority", Priority.NORMAL))
        d["channel"]  = Channel(d.get("channel",  Channel.SYSTEM_ALERTS))
        d["actions"]  = actions
        return Notification(**d)

    # ── Listener registration ────────────────────────────────────────────────

    def add_listener(self, cb: Callable[[str, Notification], None]) -> None:
        """Register a callback(event_name, notification)."""
        with self._lock:
            self._listeners.append(cb)

    def _emit(self, event: str, notification: Notification) -> None:
        for cb in self._listeners:
            try:
                cb(event, notification)
            except Exception:
                pass

    # ── Core API ─────────────────────────────────────────────────────────────

    def post(self, notification: Notification) -> str:
        """
        Post a notification.

        Priority rules:
        - CRITICAL: always shown (DND bypass handled by DND engine caller).
        - MIN: stored but never vibrates; shade-only.
        Returns the notification id.
        """
        with self._lock:
            self._store[notification.id] = notification
            self._save_log()
        self._emit("posted", notification)
        return notification.id

    def get(self, notification_id: str) -> Optional[Notification]:
        with self._lock:
            return self._store.get(notification_id)

    def all_notifications(self) -> List[Notification]:
        with self._lock:
            now = time.time()
            return [
                n for n in self._store.values()
                if n.snoozed_until is None or n.snoozed_until <= now
            ]

    def cancel(self, notification_id: str) -> bool:
        """Remove a single notification."""
        with self._lock:
            n = self._store.pop(notification_id, None)
            if n:
                self._save_log()
                self._emit("cancelled", n)
                return True
        return False

    def cancel_all(self, app_id: str) -> int:
        """Cancel all notifications from an app. Returns count removed."""
        with self._lock:
            to_remove = [nid for nid, n in self._store.items() if n.app_id == app_id]
            for nid in to_remove:
                n = self._store.pop(nid)
                self._emit("cancelled", n)
            if to_remove:
                self._save_log()
        return len(to_remove)

    def group_notifications(self, group_key: str) -> List[Notification]:
        """Return all notifications sharing a group_key, sorted oldest-first."""
        with self._lock:
            grouped = [n for n in self._store.values() if n.group_key == group_key]
        return sorted(grouped, key=lambda n: n.timestamp)

    def snooze(self, notification_id: str, minutes: int) -> bool:
        """
        Snooze a notification for *minutes*.
        It will re-appear in all_notifications() after the period elapses.
        """
        with self._lock:
            n = self._store.get(notification_id)
            if n is None:
                return False
            n.snoozed_until = time.time() + minutes * 60
            self._save_log()
        self._emit("snoozed", n)
        return True

    def perform_action(self, notification_id: str, action_name: str) -> bool:
        """
        Execute a named action on a notification.
        In a full KAIN_OS build this would IPC to the originating app.
        Here we log the action and cancel the notification unless it's ongoing.
        """
        with self._lock:
            n = self._store.get(notification_id)
            if n is None:
                return False
            matched = any(a.name == action_name for a in n.actions)
            if not matched:
                return False
        self._emit("action_performed", n)
        # Auto-dismiss non-ongoing notifications after action
        if not n.is_ongoing:
            self.cancel(notification_id)
        return True

    # ── Helpers ──────────────────────────────────────────────────────────────

    def get_by_app(self, app_id: str) -> List[Notification]:
        with self._lock:
            return [n for n in self._store.values() if n.app_id == app_id]

    def clear_all(self) -> None:
        with self._lock:
            self._store.clear()
            self._save_log()

    def __len__(self) -> int:
        return len(self._store)
