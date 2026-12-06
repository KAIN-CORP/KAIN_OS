"""kain_fusion_engine.py — KAIN_OS Unified Multi-OS Fusion Core.

Combines the strongest architectural pillars from:
  - iOS / macOS: Zero-trust PermissionBroker, Stealth Firewall, Privacy Indicators, Lockdown Mode
  - Android:     kain:// Intent & Deep-Link Router, Adaptive Doze & Memory Guard
  - Windows:     Snap Layout Geometry Engine, Crash-Isolated App Watchdog, Health Score
  - Linux:       kainctl Service/Daemon Lifecycle Manager, Immutable Verified Core
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any, Callable
from urllib.parse import parse_qs, urlparse

from security.lockdown.lockdown_manager import LockdownManager
from security.permissions.permission_broker import PermissionBroker


DEFAULT_TRACKER_DOMAINS = frozenset({
    "doubleclick.net",
    "googlesyndication.com",
    "google-analytics.com",
    "scorecardresearch.com",
    "mixpanel.com",
    "segment.io",
    "analytics.tiktok.com",
    "pixel.facebook.com",
    "ads.twitter.com",
    "telemetry.microsoft.com",
})

UNTRUSTED_INBOUND_PORTS = frozenset({21, 22, 23, 25, 135, 139, 445, 3389, 5353, 8080})


@dataclass
class FirewallDecision:
    allowed: bool
    action: str  # ALLOW, DROP, BLOCK_TRACKER, LOCKDOWN_DROP, BLOCK_DNS_LEAK
    reason: str
    direction: str
    protocol: str
    port: int | None
    host: str


class FusionFirewall:
    """iOS-grade Zero-Trust Stealth Firewall & Tracker Blocker."""

    VALID_MODES = ("balanced", "strict_ios", "stealth_lockdown")

    def __init__(self, mode: str = "strict_ios") -> None:
        self.mode = mode if mode in self.VALID_MODES else "strict_ios"
        self.block_trackers = True
        self.dns_over_https_only = True
        self.custom_allowlist: set[str] = set()
        self.custom_denylist: set[str] = set()
        self.blocked_count = 0
        self.allowed_count = 0
        self.audit_log: list[FirewallDecision] = []

    def set_mode(self, mode: str) -> str:
        if mode not in self.VALID_MODES:
            raise ValueError(f"Unsupported firewall mode: {mode}")
        self.mode = mode
        return self.mode

    def allow_host(self, host: str) -> None:
        h = host.strip().lower()
        if h:
            self.custom_denylist.discard(h)
            self.custom_allowlist.add(h)

    def block_host(self, host: str) -> None:
        h = host.strip().lower()
        if h:
            self.custom_allowlist.discard(h)
            self.custom_denylist.add(h)

    def _is_tracker(self, host: str) -> bool:
        h = host.lower().strip(".")
        return any(h == td or h.endswith("." + td) for td in DEFAULT_TRACKER_DOMAINS)

    def evaluate_packet(
        self,
        direction: str,
        protocol: str,
        port: int | None = None,
        host: str = "",
        app_id: str = "system",
    ) -> FirewallDecision:
        dir_u = direction.upper()
        proto_u = protocol.upper()
        host_l = (host or "").strip().lower()

        def _record(allowed: bool, action: str, reason: str) -> FirewallDecision:
            if allowed:
                self.allowed_count += 1
            else:
                self.blocked_count += 1
            dec = FirewallDecision(
                allowed=allowed,
                action=action,
                reason=reason,
                direction=dir_u,
                protocol=proto_u,
                port=port,
                host=host_l,
            )
            self.audit_log.append(dec)
            if len(self.audit_log) > 200:
                self.audit_log = self.audit_log[-200:]
            return dec

        if self.mode == "stealth_lockdown":
            if host_l in ("127.0.0.1", "localhost") and dir_u == "OUTBOUND":
                return _record(True, "ALLOW", "Loopback allowed in lockdown")
            return _record(False, "LOCKDOWN_DROP", f"Stealth lockdown dropped {dir_u} {proto_u}")

        if dir_u == "INBOUND":
            if proto_u in ("ICMP", "ICMP_PING"):
                return _record(False, "DROP", "Stealth mode drops unsolicited ICMP ping")
            if port in UNTRUSTED_INBOUND_PORTS or self.mode == "strict_ios":
                if host_l not in ("127.0.0.1", "localhost"):
                    return _record(False, "DROP", f"Zero-trust inbound drop on port {port}")

        # Outbound rules
        if self.dns_over_https_only and proto_u == "UDP" and port == 53:
            if host_l not in ("127.0.0.1", "localhost"):
                return _record(False, "BLOCK_DNS_LEAK", "Plain UDP:53 blocked; DoH enforced")

        if host_l in self.custom_denylist:
            return _record(False, "DROP", f"Host {host_l} in custom denylist")

        if host_l and host_l not in self.custom_allowlist and self.block_trackers and self._is_tracker(host_l):
            return _record(False, "BLOCK_TRACKER", f"Blocked tracker domain {host_l}")

        return _record(True, "ALLOW", f"Verified egress for {app_id}")


class PrivacyIndicatorTracker:
    """iOS-style live privacy dots (Camera=green, Mic=orange, Location=blue)."""

    DOT_COLORS = {
        "camera": "#22C55E",
        "audio_record": "#F97316",
        "location": "#3B82F6",
    }

    def __init__(self, broker: PermissionBroker) -> None:
        self.broker = broker
        self.active_sensors: dict[str, str] = {}  # capability -> app_id

    def start_sensor(self, app_id: str, capability: str) -> bool:
        if capability not in self.DOT_COLORS:
            return False
        if not self.broker.check_permission(app_id, capability):
            return False
        self.active_sensors[capability] = app_id
        return True

    def stop_sensor(self, capability: str) -> None:
        self.active_sensors.pop(capability, None)

    def active_dots(self) -> list[dict[str, str]]:
        return [
            {"capability": cap, "app_id": app_id, "color": self.DOT_COLORS[cap]}
            for cap, app_id in self.active_sensors.items()
        ]


@dataclass
class IntentResult:
    ok: bool
    target: str
    action: str
    params: dict[str, Any] = field(default_factory=dict)
    error: str = ""


class IntentRouter:
    """Android-style kain:// deep-link and cross-app intent dispatcher."""

    SUPPORTED_ACTIONS = ("open", "browse", "settings", "dial", "note", "firewall")

    def dispatch(self, uri: str) -> IntentResult:
        parsed = urlparse((uri or "").strip())
        if parsed.scheme != "kain":
            return IntentResult(ok=False, target="", action="", error="Invalid scheme; expected kain://")
        action = (parsed.netloc or "").lower()
        if action not in self.SUPPORTED_ACTIONS:
            return IntentResult(ok=False, target="", action=action, error=f"Unsupported intent action: {action}")
        target = parsed.path.lstrip("/")
        qs = {k: v[0] if len(v) == 1 else v for k, v in parse_qs(parsed.query).items()}
        if action == "browse" and not target and "url" in qs:
            target = str(qs["url"])
        return IntentResult(ok=True, target=target, action=action, params=qs)


class AdaptiveDozeManager:
    """Android-style adaptive battery & background app Doze optimizer."""

    def __init__(self, max_active_bg: int = 4) -> None:
        self.max_active_bg = max(1, max_active_bg)
        self.battery_saver = False
        self.app_states: dict[str, str] = {}  # app_id -> ACTIVE | DOZE | QUARANTINED
        self.last_used: dict[str, float] = {}

    def mark_foreground(self, app_id: str) -> None:
        self.app_states[app_id] = "ACTIVE"
        self.last_used[app_id] = time.monotonic()
        self.rebalance(foreground_app=app_id)

    def mark_background(self, app_id: str) -> None:
        if self.app_states.get(app_id) != "QUARANTINED":
            self.app_states[app_id] = "DOZE" if self.battery_saver else "ACTIVE"
        self.rebalance(foreground_app=None)

    def quarantine(self, app_id: str) -> None:
        self.app_states[app_id] = "QUARANTINED"

    def rebalance(self, foreground_app: str | None = None) -> list[str]:
        dozed: list[str] = []
        active_bg = [
            aid for aid, st in self.app_states.items()
            if st == "ACTIVE" and aid != foreground_app
        ]
        limit = 1 if self.battery_saver else self.max_active_bg
        if len(active_bg) > limit:
            active_bg.sort(key=lambda aid: self.last_used.get(aid, 0.0))
            for aid in active_bg[: len(active_bg) - limit]:
                self.app_states[aid] = "DOZE"
                dozed.append(aid)
        return dozed


class SnapLayoutEngine:
    """Windows 11-style non-overlapping window snap geometry calculator."""

    LAYOUTS = ("left", "right", "maximize", "center", "top_left", "top_right", "bottom_left", "bottom_right")

    @staticmethod
    def compute(
        layout: str,
        screen_w: int,
        screen_h: int,
        top_bar_h: int = 42,
        dock_h: int = 86,
        pad: int = 12,
    ) -> dict[str, int]:
        if layout not in SnapLayoutEngine.LAYOUTS:
            raise ValueError(f"Unknown snap layout: {layout}")
        usable_x = pad
        usable_y = top_bar_h + pad
        usable_w = max(320, screen_w - 2 * pad)
        usable_h = max(240, screen_h - top_bar_h - dock_h - 2 * pad)
        half_w = max(160, (usable_w - pad) // 2)
        half_h = max(120, (usable_h - pad) // 2)

        if layout == "maximize":
            return {"x": usable_x, "y": usable_y, "w": usable_w, "h": usable_h}
        if layout == "left":
            return {"x": usable_x, "y": usable_y, "w": half_w, "h": usable_h}
        if layout == "right":
            return {"x": usable_x + half_w + pad, "y": usable_y, "w": usable_w - half_w - pad, "h": usable_h}
        if layout == "top_left":
            return {"x": usable_x, "y": usable_y, "w": half_w, "h": half_h}
        if layout == "top_right":
            return {"x": usable_x + half_w + pad, "y": usable_y, "w": usable_w - half_w - pad, "h": half_h}
        if layout == "bottom_left":
            return {"x": usable_x, "y": usable_y + half_h + pad, "w": half_w, "h": usable_h - half_h - pad}
        if layout == "bottom_right":
            return {
                "x": usable_x + half_w + pad,
                "y": usable_y + half_h + pad,
                "w": usable_w - half_w - pad,
                "h": usable_h - half_h - pad,
            }
        # center
        cw = min(760, usable_w)
        ch = min(500, usable_h)
        return {"x": usable_x + (usable_w - cw) // 2, "y": usable_y + (usable_h - ch) // 2, "w": cw, "h": ch}


class StabilityWatchdog:
    """Windows/Android-style crash isolation & OS health watchdog."""

    def __init__(self, fault_threshold: int = 3) -> None:
        self.fault_threshold = fault_threshold
        self.fault_counts: dict[str, int] = {}
        self.quarantined: set[str] = set()
        self.last_errors: dict[str, str] = {}

    def run_isolated(self, app_id: str, fn: Callable[..., Any], *args: Any, **kwargs: Any) -> tuple[bool, Any]:
        if app_id in self.quarantined:
            return False, f"{app_id} is quarantined after repeated faults"
        try:
            return True, fn(*args, **kwargs)
        except Exception as exc:
            count = self.fault_counts.get(app_id, 0) + 1
            self.fault_counts[app_id] = count
            self.last_errors[app_id] = str(exc)
            if count >= self.fault_threshold:
                self.quarantined.add(app_id)
            return False, str(exc)

    def reset_app(self, app_id: str) -> None:
        self.fault_counts.pop(app_id, None)
        self.quarantined.discard(app_id)
        self.last_errors.pop(app_id, None)

    def health_score(self) -> int:
        penalty = len(self.quarantined) * 15 + sum(self.fault_counts.values()) * 3
        return max(0, min(100, 100 - penalty))


class ServiceDaemonManager:
    """Linux-style systemd/kainctl daemon lifecycle controller."""

    CORE_DAEMONS = (
        "kain-firewalld",
        "kain-ipc-bus",
        "kain-audio",
        "kain-doze",
        "kain-watchdog",
        "kain-bridge",
        "kain-verified-boot",
    )

    def __init__(self) -> None:
        self.daemons: dict[str, dict[str, Any]] = {
            name: {"status": "active", "restarts": 0, "pid": 1000 + idx}
            for idx, name in enumerate(self.CORE_DAEMONS)
        }

    def command(self, action: str, name: str | None = None) -> str:
        act = (action or "status").lower()
        if act == "status" and not name:
            lines = [f"{k:<20} {v['status']:<10} pid={v['pid']} restarts={v['restarts']}" for k, v in self.daemons.items()]
            return "\n".join(lines)
        if not name or name not in self.daemons:
            return f"Unknown daemon: {name}"
        if act == "status":
            v = self.daemons[name]
            return f"{name}: {v['status']} (pid={v['pid']}, restarts={v['restarts']})"
        if act == "start":
            self.daemons[name]["status"] = "active"
            return f"Started {name}"
        if act == "stop":
            self.daemons[name]["status"] = "inactive"
            return f"Stopped {name}"
        if act == "restart":
            self.daemons[name]["status"] = "active"
            self.daemons[name]["restarts"] += 1
            self.daemons[name]["pid"] += 100
            return f"Restarted {name}"
        return f"Unsupported kainctl action: {act}"


class KainFusionEngine:
    """Top-level KAIN_OS Fusion Engine uniting iOS, Android, Windows & Linux."""

    def __init__(self, permission_db: str | None = None) -> None:
        self.permissions = PermissionBroker(db_path=permission_db) if permission_db else PermissionBroker()
        self.lockdown = LockdownManager()
        self.firewall = FusionFirewall(mode="strict_ios")
        self.privacy = PrivacyIndicatorTracker(self.permissions)
        self.intents = IntentRouter()
        self.doze = AdaptiveDozeManager()
        self.snap = SnapLayoutEngine()
        self.watchdog = StabilityWatchdog()
        self.daemons = ServiceDaemonManager()

    def enable_lockdown(self, source: str = "UI_TOGGLE") -> dict[str, Any]:
        res = self.lockdown.trigger_emergency_lockdown(source)
        self.firewall.set_mode("stealth_lockdown")
        self.privacy.active_sensors.clear()
        return res

    def disable_lockdown(self) -> None:
        self.lockdown.is_locked_down = False
        self.firewall.set_mode("strict_ios")

    def summary(self) -> dict[str, Any]:
        active_daemons = sum(1 for d in self.daemons.daemons.values() if d["status"] == "active")
        return {
            "firewall_mode": self.firewall.mode,
            "lockdown": self.lockdown.is_locked_down,
            "blocked_packets": self.firewall.blocked_count,
            "allowed_packets": self.firewall.allowed_count,
            "health_score": self.watchdog.health_score(),
            "active_daemons": active_daemons,
            "total_daemons": len(self.daemons.daemons),
            "battery_saver": self.doze.battery_saver,
            "privacy_dots": self.privacy.active_dots(),
        }
