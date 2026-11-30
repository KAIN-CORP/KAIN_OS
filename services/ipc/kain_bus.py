#!/usr/bin/env python3
"""
kain_bus.py — KAIN_OS Permission-Checked IPC Message Bus & App Intents Router
Apache-2.0 | KAIN CORP
"""

from __future__ import annotations

from collections import defaultdict
from typing import Callable


class PermissionDeniedError(PermissionError):
    pass


class KainBus:
    """In-process + service IPC bus with explicit permission manifest checks."""

    def __init__(self):
        self._handlers: dict[str, list[Callable[[dict], object]]] = defaultdict(list)
        self._grants: dict[str, set[str]] = defaultdict(set)

    def grant(self, app_id: str, permission: str):
        self._grants[app_id].add(permission)

    def revoke(self, app_id: str, permission: str):
        self._grants[app_id].discard(permission)

    def has_permission(self, app_id: str, permission: str) -> bool:
        return permission in self._grants.get(app_id, set())

    def subscribe(self, topic: str, handler: Callable[[dict], object]):
        self._handlers[topic].append(handler)

    def publish(self, sender_app: str, topic: str, payload: dict, required_permission: str | None = None) -> list:
        if required_permission and not self.has_permission(sender_app, required_permission):
            raise PermissionDeniedError(f"App '{sender_app}' lacks permission '{required_permission}' for '{topic}'")
        results = []
        for fn in self._handlers.get(topic, []):
            results.append(fn({"sender": sender_app, "topic": topic, "payload": payload}))
        return results
