"""
KAIN_OS Do-Not-Disturb Engine — Section 32
iOS 18 / Android 15 quality DND and Focus mode system.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field, asdict
from datetime import datetime, time as dtime
from enum import Enum
from typing import Any, Dict, List, Optional, TYPE_CHECKING

if TYPE_CHECKING:
    from kain_notification_manager import Notification, Priority


# ─── Enums ────────────────────────────────────────────────────────────────────

class DndMode(str, Enum):
    OFF            = "OFF"
    PRIORITY_ONLY  = "PRIORITY_ONLY"
    ALARMS_ONLY    = "ALARMS_ONLY"
    TOTAL_SILENCE  = "TOTAL_SILENCE"
    CUSTOM         = "CUSTOM"


class AllowCallsFrom(str, Enum):
    EVERYONE  = "EVERYONE"
    CONTACTS  = "CONTACTS"
    FAVORITES = "FAVORITES"
    NOBODY    = "NOBODY"


class FocusProfile(str, Enum):
    PERSONAL = "PERSONAL"
    WORK     = "WORK"
    SLEEP    = "SLEEP"
    DRIVING  = "DRIVING"
    FITNESS  = "FITNESS"
    GAMING   = "GAMING"
    READING  = "READING"


DAYS = ["MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN"]


# ─── Data classes ─────────────────────────────────────────────────────────────

@dataclass
class DndScheduleEntry:
    days:       List[str]  # subset of DAYS
    start_time: str        # "HH:MM"
    end_time:   str        # "HH:MM"
    mode:       DndMode    = DndMode.PRIORITY_ONLY


@dataclass
class AppException:
    app_id:          str
    allow_calls_from: AllowCallsFrom = AllowCallsFrom.CONTACTS
    always_allow:    bool            = False
    always_block:    bool            = False


@dataclass
class FocusProfileConfig:
    name:                FocusProfile
    allowed_apps:        List[str]       = field(default_factory=list)
    allowed_contacts:    List[str]       = field(default_factory=list)
    custom_home_screen_id: Optional[str] = None
    wallpaper_id:          Optional[str] = None
    dnd_mode:            DndMode         = DndMode.PRIORITY_ONLY


# ─── Default focus profiles ───────────────────────────────────────────────────

DEFAULT_PROFILES: Dict[FocusProfile, FocusProfileConfig] = {
    FocusProfile.PERSONAL: FocusProfileConfig(
        name=FocusProfile.PERSONAL,
        allowed_apps=["phone", "messages", "calendar", "mail"],
        dnd_mode=DndMode.OFF,
    ),
    FocusProfile.WORK: FocusProfileConfig(
        name=FocusProfile.WORK,
        allowed_apps=["mail", "calendar", "slack", "teams", "phone"],
        dnd_mode=DndMode.PRIORITY_ONLY,
    ),
    FocusProfile.SLEEP: FocusProfileConfig(
        name=FocusProfile.SLEEP,
        allowed_apps=["phone"],
        allowed_contacts=["FAVORITES"],
        wallpaper_id="sleep_dark",
        dnd_mode=DndMode.ALARMS_ONLY,
    ),
    FocusProfile.DRIVING: FocusProfileConfig(
        name=FocusProfile.DRIVING,
        allowed_apps=["maps", "phone", "music"],
        dnd_mode=DndMode.PRIORITY_ONLY,
    ),
    FocusProfile.FITNESS: FocusProfileConfig(
        name=FocusProfile.FITNESS,
        allowed_apps=["health", "music", "maps"],
        dnd_mode=DndMode.PRIORITY_ONLY,
    ),
    FocusProfile.GAMING: FocusProfileConfig(
        name=FocusProfile.GAMING,
        allowed_apps=["phone"],
        dnd_mode=DndMode.PRIORITY_ONLY,
    ),
    FocusProfile.READING: FocusProfileConfig(
        name=FocusProfile.READING,
        allowed_apps=["reader", "notes", "browser"],
        dnd_mode=DndMode.PRIORITY_ONLY,
    ),
}


# ─── DoNotDisturbEngine ───────────────────────────────────────────────────────

class DoNotDisturbEngine:
    """
    Evaluates whether a notification should be shown based on:
    - Current DND mode
    - Active schedule
    - Per-app exceptions
    - Active Focus profile
    """

    def __init__(self) -> None:
        self._mode:           DndMode                              = DndMode.OFF
        self._schedule:       List[DndScheduleEntry]               = []
        self._app_exceptions: Dict[str, AppException]              = {}
        self._profiles:       Dict[FocusProfile, FocusProfileConfig] = dict(DEFAULT_PROFILES)
        self._active_focus:   Optional[FocusProfile]               = None

    # ── Mode control ─────────────────────────────────────────────────────────

    def set_mode(self, mode: DndMode) -> None:
        self._mode = mode

    def get_mode(self) -> DndMode:
        return self._effective_mode()

    def _effective_mode(self) -> DndMode:
        """Return the DND mode in effect right now (schedule may override)."""
        scheduled = self._check_schedule()
        if scheduled is not None:
            return scheduled
        # Focus profile may supply its own DND
        if self._active_focus:
            profile = self._profiles.get(self._active_focus)
            if profile and self._mode == DndMode.OFF:
                return profile.dnd_mode
        return self._mode

    # ── Schedule ─────────────────────────────────────────────────────────────

    def set_schedule(self, schedule: List[DndScheduleEntry]) -> None:
        self._schedule = list(schedule)

    def _check_schedule(self) -> Optional[DndMode]:
        """Return the schedule-mandated mode if a schedule is active, else None."""
        now     = datetime.now()
        weekday = DAYS[now.weekday()]
        now_t   = now.time()

        for entry in self._schedule:
            if weekday not in entry.days:
                continue
            start = dtime(*map(int, entry.start_time.split(":")))
            end   = dtime(*map(int, entry.end_time.split(":")))
            # Handle overnight ranges (e.g. 22:00 → 07:00)
            if start <= end:
                active = start <= now_t <= end
            else:
                active = now_t >= start or now_t <= end
            if active:
                return entry.mode
        return None

    # ── App exceptions ───────────────────────────────────────────────────────

    def set_app_exception(self, exc: AppException) -> None:
        self._app_exceptions[exc.app_id] = exc

    def remove_app_exception(self, app_id: str) -> None:
        self._app_exceptions.pop(app_id, None)

    # ── Focus profiles ───────────────────────────────────────────────────────

    def activate_focus(self, profile_name: str) -> FocusProfileConfig:
        """
        Activate a named focus profile.
        Returns the activated FocusProfileConfig.
        """
        fp = FocusProfile(profile_name)
        self._active_focus = fp
        profile = self._profiles.get(fp, FocusProfileConfig(name=fp))
        return profile

    def deactivate_focus(self) -> None:
        self._active_focus = None

    def get_active_focus(self) -> Optional[FocusProfileConfig]:
        if self._active_focus is None:
            return None
        return self._profiles.get(self._active_focus)

    def update_profile(self, config: FocusProfileConfig) -> None:
        self._profiles[config.name] = config

    # ── Core evaluation ──────────────────────────────────────────────────────

    def is_notification_allowed(self, notification: "Notification") -> bool:  # type: ignore[name-defined]
        """
        Return True if the notification should be shown to the user.

        Rules (highest-priority first):
        1. CRITICAL priority always passes.
        2. Per-app always_block wins over always_allow.
        3. Per-app always_allow passes.
        4. Active Focus: if app not in allowed_apps → block (unless CRITICAL).
        5. DND mode filtering.
        """
        try:
            from .kain_notification_manager import Priority
        except ImportError:
            from services.notifications.kain_notification_manager import Priority

        # Rule 1: CRITICAL bypasses everything
        if notification.priority == Priority.CRITICAL:
            return True

        app_exc = self._app_exceptions.get(notification.app_id)

        # Rule 2 & 3: per-app exceptions
        if app_exc:
            if app_exc.always_block:
                return False
            if app_exc.always_allow:
                return True

        # Rule 4: Focus profile app filter
        if self._active_focus:
            profile = self._profiles.get(self._active_focus)
            if profile and profile.allowed_apps:
                if notification.app_id not in profile.allowed_apps:
                    return False
                return True  # Explicitly permitted by active Focus profile

        mode = self._effective_mode()

        # Rule 5: DND mode
        if mode == DndMode.OFF:
            return True

        if mode == DndMode.TOTAL_SILENCE:
            return False

        if mode == DndMode.ALARMS_ONLY:
            return notification.category in ("alarm", "timer")

        if mode == DndMode.PRIORITY_ONLY:
            return notification.priority in (Priority.CRITICAL, Priority.HIGH)

        if mode == DndMode.CUSTOM:
            # Custom: allow if there's an app exception set, else block
            return app_exc is not None and not app_exc.always_block

        return True

    # ── Serialisation helpers ─────────────────────────────────────────────────

    def to_dict(self) -> dict:
        return {
            "mode":          self._mode.value,
            "active_focus":  self._active_focus.value if self._active_focus else None,
            "schedule": [
                {
                    "days":       e.days,
                    "start_time": e.start_time,
                    "end_time":   e.end_time,
                    "mode":       e.mode.value,
                }
                for e in self._schedule
            ],
            "app_exceptions": {
                aid: asdict(exc) for aid, exc in self._app_exceptions.items()
            },
        }

    def from_dict(self, d: dict) -> None:
        self._mode = DndMode(d.get("mode", DndMode.OFF.value))
        af = d.get("active_focus")
        self._active_focus = FocusProfile(af) if af else None
        self._schedule = [
            DndScheduleEntry(
                days=e["days"],
                start_time=e["start_time"],
                end_time=e["end_time"],
                mode=DndMode(e["mode"]),
            )
            for e in d.get("schedule", [])
        ]
        self._app_exceptions = {
            aid: AppException(
                app_id=exc["app_id"],
                allow_calls_from=AllowCallsFrom(exc.get("allow_calls_from", "CONTACTS")),
                always_allow=exc.get("always_allow", False),
                always_block=exc.get("always_block", False),
            )
            for aid, exc in d.get("app_exceptions", {}).items()
        }
