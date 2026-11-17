"""
task_switcher.py — KAIN_OS Alt+Tab Task Switcher Subsystem
Windows 11 / macOS App Switcher parity: Fast visual app switcher with thumbnails.
"""

from __future__ import annotations
from typing import Callable, Dict, List, Optional
import tkinter as tk


class TaskSwitcher:
    """Manages Alt+Tab / Win+Tab quick application switching."""

    def __init__(self, on_select: Optional[Callable[[str], None]] = None):
        self.on_select = on_select
        self.is_active = False
        self._window_list: List[Dict[str, str]] = []
        self._selected_index: int = 0

    def start_switch(self, windows: List[Dict[str, str]]) -> None:
        if not windows:
            return
        self.is_active = True
        self._window_list = list(windows)
        self._selected_index = (self._selected_index + 1) % len(self._window_list)

    def next(self) -> Dict[str, str]:
        if not self._window_list:
            return {}
        self._selected_index = (self._selected_index + 1) % len(self._window_list)
        return self.get_selected()

    def prev(self) -> Dict[str, str]:
        if not self._window_list:
            return {}
        self._selected_index = (self._selected_index - 1) % len(self._window_list)
        return self.get_selected()

    def get_selected(self) -> Dict[str, str]:
        if not self._window_list:
            return {}
        return self._window_list[self._selected_index]

    def confirm(self) -> Optional[str]:
        if not self.is_active or not self._window_list:
            self.is_active = False
            return None
        win = self._window_list[self._selected_index]
        self.is_active = False
        if self.on_select and "id" in win:
            self.on_select(win["id"])
        return win.get("id")

    def dismiss(self) -> None:
        self.is_active = False
