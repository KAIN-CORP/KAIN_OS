"""
KAIN_OS WidgetEngine — Section 32 Personalization
Manages home-screen / lock-screen / desktop widgets with tkinter canvas rendering.
"""

from __future__ import annotations

import json
import math
import time
import uuid
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional

SETTINGS_PATH = Path(__file__).resolve().parents[2] / "services" / "settings" / "system_settings.json"


class WidgetZone(str, Enum):
    HOME_SCREEN = "HOME_SCREEN"
    LOCK_SCREEN = "LOCK_SCREEN"
    DESKTOP_PANEL = "DESKTOP_PANEL"


class WidgetSize(str, Enum):
    SMALL = "SMALL"      # 2×2
    MEDIUM = "MEDIUM"    # 4×2
    LARGE = "LARGE"      # 4×4


_SIZE_PX: Dict[str, tuple] = {
    WidgetSize.SMALL:  (120, 120),
    WidgetSize.MEDIUM: (260, 120),
    WidgetSize.LARGE:  (260, 260),
}


class WidgetType(str, Enum):
    CLOCK = "ClockWidget"
    WEATHER = "WeatherWidget"
    BATTERY = "BatteryWidget"
    MUSIC = "MusicWidget"
    CALENDAR = "CalendarWidget"
    SECURITY_STATUS = "SecurityStatusWidget"
    NOTIFICATIONS = "NotificationsWidget"


# ══════════════════════════════════════════════════════════════════════════════
# Widget base + built-ins
# ══════════════════════════════════════════════════════════════════════════════

class _WidgetBase:
    """Abstract widget renderer."""

    def __init__(self, widget_id: str, size: WidgetSize, zone: WidgetZone,
                 x: int = 0, y: int = 0, refresh_interval_seconds: int = 60):
        self.id = widget_id
        self.type = self.__class__.__name__
        self.size = size
        self.zone = zone
        self.x = x
        self.y = y
        self.refresh_interval_seconds = refresh_interval_seconds

    def render_canvas(self, canvas: Any, cx: int, cy: int) -> None:
        """Draw widget at (cx, cy) on a tkinter Canvas. Override in subclasses."""
        raise NotImplementedError

    def render_pil(self, draw: Any, cx: int, cy: int) -> None:
        """Draw widget at (cx, cy) using a PIL ImageDraw. Override in subclasses."""
        raise NotImplementedError

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "type": self.type,
            "size": self.size,
            "zone": self.zone,
            "x": self.x,
            "y": self.y,
            "refresh_interval_seconds": self.refresh_interval_seconds,
        }


class ClockWidget(_WidgetBase):
    def __init__(self, **kw):
        super().__init__(refresh_interval_seconds=1, **kw)

    def render_canvas(self, canvas, cx, cy):
        w, h = _SIZE_PX[self.size]
        now = datetime.now()
        time_str = now.strftime("%H:%M")
        date_str = now.strftime("%a, %d %b")
        canvas.create_rectangle(cx, cy, cx + w, cy + h,
                                 fill="#12121A", outline="#7C5CFF", width=2)
        canvas.create_text(cx + w // 2, cy + h // 3,
                            text=time_str, fill="#F2F2F5",
                            font=("Segoe UI", 28, "bold"))
        canvas.create_text(cx + w // 2, cy + 2 * h // 3,
                            text=date_str, fill="#9A9AA5",
                            font=("Segoe UI", 11))

    def render_pil(self, draw, cx, cy):
        w, h = _SIZE_PX[self.size]
        now = datetime.now()
        draw.rectangle([cx, cy, cx + w, cy + h], fill=(18, 18, 26), outline=(124, 92, 255))
        draw.text((cx + 10, cy + 20), now.strftime("%H:%M"), fill=(242, 242, 245))
        draw.text((cx + 10, cy + 60), now.strftime("%a, %d %b"), fill=(154, 154, 165))


class WeatherWidget(_WidgetBase):
    def __init__(self, **kw):
        super().__init__(refresh_interval_seconds=900, **kw)
        self._data = {"temp": 22, "condition": "Partly Cloudy", "icon": "⛅"}

    def render_canvas(self, canvas, cx, cy):
        w, h = _SIZE_PX[self.size]
        canvas.create_rectangle(cx, cy, cx + w, cy + h,
                                 fill="#0D1A2E", outline="#00D2FF", width=2)
        canvas.create_text(cx + w // 2, cy + 25,
                            text=self._data["icon"], font=("Segoe UI Emoji", 24))
        canvas.create_text(cx + w // 2, cy + 65,
                            text=f"{self._data['temp']}°C", fill="#F2F2F5",
                            font=("Segoe UI", 20, "bold"))
        canvas.create_text(cx + w // 2, cy + 90,
                            text=self._data["condition"], fill="#9A9AA5",
                            font=("Segoe UI", 10))

    def render_pil(self, draw, cx, cy):
        w, h = _SIZE_PX[self.size]
        draw.rectangle([cx, cy, cx + w, cy + h], fill=(13, 26, 46), outline=(0, 210, 255))
        draw.text((cx + 10, cy + 10), self._data["icon"], fill=(242, 242, 245))
        draw.text((cx + 10, cy + 50), f"{self._data['temp']}°C", fill=(242, 242, 245))
        draw.text((cx + 10, cy + 80), self._data["condition"], fill=(154, 154, 165))


class BatteryWidget(_WidgetBase):
    def __init__(self, **kw):
        super().__init__(refresh_interval_seconds=60, **kw)
        self._level = 84
        self._charging = False

    def render_canvas(self, canvas, cx, cy):
        w, h = _SIZE_PX[self.size]
        canvas.create_rectangle(cx, cy, cx + w, cy + h,
                                 fill="#0A0A14", outline="#34C759", width=2)
        label = f"{'⚡' if self._charging else '🔋'} {self._level}%"
        canvas.create_text(cx + w // 2, cy + h // 2,
                            text=label, fill="#F2F2F5",
                            font=("Segoe UI", 16, "bold"))
        bar_w = int((w - 20) * self._level / 100)
        bar_color = "#FF453A" if self._level < 20 else "#FF9F0A" if self._level < 40 else "#34C759"
        canvas.create_rectangle(cx + 10, cy + h - 25, cx + 10 + bar_w, cy + h - 15,
                                 fill=bar_color, outline="")

    def render_pil(self, draw, cx, cy):
        w, h = _SIZE_PX[self.size]
        draw.rectangle([cx, cy, cx + w, cy + h], fill=(10, 10, 20), outline=(52, 199, 89))
        draw.text((cx + 10, cy + 40), f"{self._level}%", fill=(242, 242, 245))


class MusicWidget(_WidgetBase):
    def __init__(self, **kw):
        super().__init__(refresh_interval_seconds=5, **kw)
        self._track = "Aurora Drift"
        self._artist = "KAIN Audio"
        self._playing = True

    def render_canvas(self, canvas, cx, cy):
        w, h = _SIZE_PX[self.size]
        canvas.create_rectangle(cx, cy, cx + w, cy + h,
                                 fill="#12001A", outline="#9B82FF", width=2)
        status = "▶" if self._playing else "⏸"
        canvas.create_text(cx + w // 2, cy + 25,
                            text=f"{status} Now Playing", fill="#9B82FF",
                            font=("Segoe UI", 10))
        canvas.create_text(cx + w // 2, cy + 55,
                            text=self._track, fill="#F2F2F5",
                            font=("Segoe UI", 13, "bold"))
        canvas.create_text(cx + w // 2, cy + 75,
                            text=self._artist, fill="#9A9AA5",
                            font=("Segoe UI", 10))

    def render_pil(self, draw, cx, cy):
        w, h = _SIZE_PX[self.size]
        draw.rectangle([cx, cy, cx + w, cy + h], fill=(18, 0, 26), outline=(155, 130, 255))
        draw.text((cx + 10, cy + 20), self._track, fill=(242, 242, 245))
        draw.text((cx + 10, cy + 50), self._artist, fill=(154, 154, 165))


class CalendarWidget(_WidgetBase):
    def __init__(self, **kw):
        super().__init__(refresh_interval_seconds=3600, **kw)

    def render_canvas(self, canvas, cx, cy):
        w, h = _SIZE_PX[self.size]
        now = datetime.now()
        canvas.create_rectangle(cx, cy, cx + w, cy + h,
                                 fill="#001A0A", outline="#34C759", width=2)
        canvas.create_text(cx + w // 2, cy + 20,
                            text=now.strftime("%B %Y"), fill="#34C759",
                            font=("Segoe UI", 11, "bold"))
        canvas.create_text(cx + w // 2, cy + h // 2,
                            text=str(now.day), fill="#F2F2F5",
                            font=("Segoe UI", 36, "bold"))
        canvas.create_text(cx + w // 2, cy + h - 25,
                            text=now.strftime("%A"), fill="#9A9AA5",
                            font=("Segoe UI", 10))

    def render_pil(self, draw, cx, cy):
        w, h = _SIZE_PX[self.size]
        now = datetime.now()
        draw.rectangle([cx, cy, cx + w, cy + h], fill=(0, 26, 10), outline=(52, 199, 89))
        draw.text((cx + 10, cy + 20), now.strftime("%B %Y"), fill=(52, 199, 89))
        draw.text((cx + 10, cy + 60), str(now.day), fill=(242, 242, 245))


class SecurityStatusWidget(_WidgetBase):
    def __init__(self, **kw):
        super().__init__(refresh_interval_seconds=30, **kw)
        self._status = "Secure"
        self._vpn = True
        self._firewall = True

    def render_canvas(self, canvas, cx, cy):
        w, h = _SIZE_PX[self.size]
        canvas.create_rectangle(cx, cy, cx + w, cy + h,
                                 fill="#000D1A", outline="#00D2FF", width=2)
        canvas.create_text(cx + w // 2, cy + 22,
                            text="🛡 Security", fill="#00D2FF",
                            font=("Segoe UI", 11, "bold"))
        canvas.create_text(cx + w // 2, cy + 50,
                            text=self._status, fill="#34C759",
                            font=("Segoe UI", 16, "bold"))
        canvas.create_text(cx + w // 2, cy + 75,
                            text=f"VPN: {'ON' if self._vpn else 'OFF'}  FW: {'ON' if self._firewall else 'OFF'}",
                            fill="#9A9AA5", font=("Segoe UI", 9))

    def render_pil(self, draw, cx, cy):
        w, h = _SIZE_PX[self.size]
        draw.rectangle([cx, cy, cx + w, cy + h], fill=(0, 13, 26), outline=(0, 210, 255))
        draw.text((cx + 10, cy + 20), self._status, fill=(52, 199, 89))
        draw.text((cx + 10, cy + 50), f"VPN: {self._vpn}", fill=(154, 154, 165))


class NotificationsWidget(_WidgetBase):
    def __init__(self, **kw):
        super().__init__(refresh_interval_seconds=10, **kw)
        self._notifications = [
            {"app": "KAIN Mail", "msg": "3 new messages"},
            {"app": "Security", "msg": "VPN connected"},
        ]

    def render_canvas(self, canvas, cx, cy):
        w, h = _SIZE_PX[self.size]
        canvas.create_rectangle(cx, cy, cx + w, cy + h,
                                 fill="#0A0A0C", outline="#636366", width=2)
        canvas.create_text(cx + w // 2, cy + 18,
                            text="Notifications", fill="#9A9AA5",
                            font=("Segoe UI", 10))
        for i, n in enumerate(self._notifications[:3]):
            y_pos = cy + 40 + i * 28
            canvas.create_text(cx + 15, y_pos, anchor="w",
                                text=f"• {n['app']}: {n['msg']}",
                                fill="#F2F2F5", font=("Segoe UI", 9))

    def render_pil(self, draw, cx, cy):
        w, h = _SIZE_PX[self.size]
        draw.rectangle([cx, cy, cx + w, cy + h], fill=(10, 10, 12), outline=(99, 99, 102))
        for i, n in enumerate(self._notifications[:3]):
            draw.text((cx + 10, cy + 20 + i * 25), f"• {n['msg']}", fill=(242, 242, 245))


# Widget type registry
_WIDGET_REGISTRY: Dict[str, type] = {
    WidgetType.CLOCK: ClockWidget,
    WidgetType.WEATHER: WeatherWidget,
    WidgetType.BATTERY: BatteryWidget,
    WidgetType.MUSIC: MusicWidget,
    WidgetType.CALENDAR: CalendarWidget,
    WidgetType.SECURITY_STATUS: SecurityStatusWidget,
    WidgetType.NOTIFICATIONS: NotificationsWidget,
}


# ══════════════════════════════════════════════════════════════════════════════
# WidgetEngine
# ══════════════════════════════════════════════════════════════════════════════

class WidgetEngine:
    """
    Manages a collection of widgets across zones.

    Usage::

        engine = WidgetEngine()
        wid = engine.add_widget(WidgetType.CLOCK, WidgetZone.HOME_SCREEN, WidgetSize.MEDIUM)
        engine.move_widget(wid, 100, 50)
        # In a tkinter app:
        engine.render_widget(wid, canvas, 100, 50)
    """

    def __init__(self):
        self._widgets: Dict[str, _WidgetBase] = {}
        self._load_config()

    # ------------------------------------------------------------------ config
    def _load_config(self) -> None:
        try:
            data = json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))
            saved = data.get("widgets", {})
            for wid, cfg in saved.items():
                self._restore_widget(wid, cfg)
        except Exception:
            pass

    def _restore_widget(self, wid: str, cfg: Dict[str, Any]) -> None:
        type_name = cfg.get("type", "")
        for wtype, cls in _WIDGET_REGISTRY.items():
            if cls.__name__ == type_name or wtype == type_name:
                w = cls(
                    widget_id=wid,
                    size=WidgetSize(cfg.get("size", WidgetSize.MEDIUM)),
                    zone=WidgetZone(cfg.get("zone", WidgetZone.HOME_SCREEN)),
                    x=cfg.get("x", 0),
                    y=cfg.get("y", 0),
                    refresh_interval_seconds=cfg.get("refresh_interval_seconds", 60),
                )
                self._widgets[wid] = w
                break

    def _save_config(self) -> None:
        try:
            data = json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))
        except Exception:
            data = {}
        data["widgets"] = {wid: w.to_dict() for wid, w in self._widgets.items()}
        SETTINGS_PATH.write_text(json.dumps(data, indent=2), encoding="utf-8")

    # ------------------------------------------------------------------ CRUD
    def add_widget(self, widget_type: WidgetType, zone: WidgetZone,
                   size: WidgetSize = WidgetSize.MEDIUM,
                   x: int = 0, y: int = 0) -> str:
        """Add a widget; returns its unique ID."""
        cls = _WIDGET_REGISTRY.get(widget_type)
        if cls is None:
            raise ValueError(f"Unknown widget type: {widget_type}")
        wid = str(uuid.uuid4())[:8]
        widget = cls(widget_id=wid, size=size, zone=zone, x=x, y=y)
        self._widgets[wid] = widget
        self._save_config()
        return wid

    def remove_widget(self, widget_id: str) -> None:
        """Remove a widget by ID."""
        self._widgets.pop(widget_id, None)
        self._save_config()

    def move_widget(self, widget_id: str, x: int, y: int) -> None:
        """Reposition a widget."""
        w = self._widgets.get(widget_id)
        if w:
            w.x = x
            w.y = y
            self._save_config()

    def resize_widget(self, widget_id: str, size: WidgetSize) -> None:
        """Change widget size."""
        w = self._widgets.get(widget_id)
        if w:
            w.size = size
            self._save_config()

    def render_widget(self, widget_id: str, canvas: Any, x: int, y: int) -> None:
        """Draw widget at (x, y) on a tkinter Canvas object."""
        w = self._widgets.get(widget_id)
        if w:
            w.render_canvas(canvas, x, y)

    def render_widget_pil(self, widget_id: str, draw: Any, x: int, y: int) -> None:
        """Draw widget at (x, y) using a PIL ImageDraw object."""
        w = self._widgets.get(widget_id)
        if w:
            w.render_pil(draw, x, y)

    def get_widgets_in_zone(self, zone: WidgetZone) -> List[_WidgetBase]:
        """Return all widgets belonging to a given zone."""
        return [w for w in self._widgets.values() if w.zone == zone]

    def list_widgets(self) -> List[Dict[str, Any]]:
        """Return serialised list of all widgets."""
        return [w.to_dict() for w in self._widgets.values()]
