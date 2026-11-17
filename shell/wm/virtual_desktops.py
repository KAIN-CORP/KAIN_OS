"""
virtual_desktops.py — KAIN_OS Virtual Desktops Subsystem
Windows 11 / macOS Spaces parity: Multi-desktop workspace management.
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import Dict, List, Optional
import uuid


@dataclass
class VirtualDesktop:
    id: str
    name: str
    wallpaper: Optional[str] = None
    window_ids: List[str] = field(default_factory=list)


class VirtualDesktopManager:
    """Manages virtual desktops (workspaces) and window routing."""

    def __init__(self):
        self._desktops: Dict[str, VirtualDesktop] = {}
        self._order: List[str] = []
        self._active_index: int = 0

        # Initialize with default Desktop 1 and Desktop 2
        d1 = self.create_desktop("Desktop 1")
        d2 = self.create_desktop("Desktop 2")
        self._active_id = d1.id

    def create_desktop(self, name: Optional[str] = None, wallpaper: Optional[str] = None) -> VirtualDesktop:
        d_id = f"vdesk-{uuid.uuid4().hex[:6]}"
        desk_name = name or f"Desktop {len(self._order) + 1}"
        desktop = VirtualDesktop(id=d_id, name=desk_name, wallpaper=wallpaper)
        self._desktops[d_id] = desktop
        self._order.append(d_id)
        return desktop

    def remove_desktop(self, desktop_id: str) -> bool:
        if len(self._order) <= 1 or desktop_id not in self._desktops:
            return False  # Cannot delete the only remaining desktop

        idx = self._order.index(desktop_id)
        # Migrate windows to another desktop
        target_idx = max(0, idx - 1)
        target_id = self._order[target_idx]
        target_desk = self._desktops[target_id]
        target_desk.window_ids.extend(self._desktops[desktop_id].window_ids)

        del self._desktops[desktop_id]
        self._order.remove(desktop_id)

        if self._active_id == desktop_id:
            self._active_index = min(self._active_index, len(self._order) - 1)
            self._active_id = self._order[self._active_index]
        else:
            self._active_index = self._order.index(self._active_id)
        return True

    def get_active_desktop(self) -> VirtualDesktop:
        return self._desktops[self._active_id]

    def set_active_desktop(self, desktop_id: str) -> bool:
        if desktop_id in self._desktops:
            self._active_id = desktop_id
            self._active_index = self._order.index(desktop_id)
            return True
        return False

    def next_desktop(self) -> VirtualDesktop:
        self._active_index = (self._active_index + 1) % len(self._order)
        self._active_id = self._order[self._active_index]
        return self.get_active_desktop()

    def prev_desktop(self) -> VirtualDesktop:
        self._active_index = (self._active_index - 1) % len(self._order)
        self._active_id = self._order[self._active_index]
        return self.get_active_desktop()

    def assign_window(self, window_id: str, desktop_id: Optional[str] = None) -> None:
        target_id = desktop_id or self._active_id
        if target_id not in self._desktops:
            return
        # Remove from other desktops
        for d in self._desktops.values():
            if window_id in d.window_ids:
                d.window_ids.remove(window_id)
        self._desktops[target_id].window_ids.append(window_id)

    def remove_window(self, window_id: str) -> None:
        for d in self._desktops.values():
            if window_id in d.window_ids:
                d.window_ids.remove(window_id)

    def is_window_visible(self, window_id: str) -> bool:
        active_desk = self.get_active_desktop()
        return window_id in active_desk.window_ids

    def list_desktops(self) -> List[VirtualDesktop]:
        return [self._desktops[d_id] for d_id in self._order]
