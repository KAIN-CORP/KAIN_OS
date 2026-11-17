"""
snap_layout.py — KAIN_OS Snap Layouts Subsystem
Windows 11 Snap Layouts parity: Hover flyout offering preset window snap grids.
"""

from __future__ import annotations
from typing import Callable, Dict, List, Optional, Tuple
import tkinter as tk


class SnapLayoutOverlay:
    """
    Renders the Windows 11 style Snap Layout flyout menu.
    Allows user to select 50/50, 66/33, 3-column, or 4-quadrant snap splits.
    """

    LAYOUTS = {
        "two_equal": {
            "name": "Side by Side (50/50)",
            "zones": ["LEFT_HALF", "RIGHT_HALF"],
        },
        "two_priority": {
            "name": "Priority Left (66/33)",
            "zones": ["LEFT_TWO_THIRDS", "RIGHT_ONE_THIRD"],
        },
        "four_grid": {
            "name": "Four Corners",
            "zones": ["TOP_LEFT", "TOP_RIGHT", "BOTTOM_LEFT", "BOTTOM_RIGHT"],
        },
        "maximize": {
            "name": "Full Screen",
            "zones": ["FULL"],
        },
    }

    def __init__(self, canvas: Optional[tk.Canvas] = None, on_snap_select: Optional[Callable[[str], None]] = None):
        self.canvas = canvas
        self.on_snap_select = on_snap_select
        self.is_visible = False
        self._items: List[int] = []

    def show(self, x: int, y: int) -> None:
        if not self.canvas:
            self.is_visible = True
            return

        self.hide()
        self.is_visible = True

        # Draw popover background
        bg = self.canvas.create_rectangle(
            x, y, x + 240, y + 150,
            fill="#1E1E2E", outline="#3B4252", width=2,
            tags="snap_flyout"
        )
        self._items.append(bg)

        # Title
        title = self.canvas.create_text(
            x + 120, y + 16,
            text="Snap Layouts", fill="#E5E9F0",
            font=("Segoe UI", 9, "bold"),
            tags="snap_flyout"
        )
        self._items.append(title)

        # Draw preview boxes
        # Box 1: Left 50%
        b1 = self.canvas.create_rectangle(
            x + 15, y + 35, x + 110, y + 80,
            fill="#2E3440", outline="#88C0D0", width=1,
            tags="snap_flyout"
        )
        t1 = self.canvas.create_text(x + 62, y + 57, text="50 / 50", fill="#ECEFF4", font=("Segoe UI", 8), tags="snap_flyout")
        self._items.extend([b1, t1])

        # Box 2: Four corners
        b2 = self.canvas.create_rectangle(
            x + 125, y + 35, x + 220, y + 80,
            fill="#2E3440", outline="#81A1C1", width=1,
            tags="snap_flyout"
        )
        t2 = self.canvas.create_text(x + 172, y + 57, text="2 × 2 Grid", fill="#ECEFF4", font=("Segoe UI", 8), tags="snap_flyout")
        self._items.extend([b2, t2])

        # Box 3: 66/33 Priority
        b3 = self.canvas.create_rectangle(
            x + 15, y + 90, x + 110, y + 135,
            fill="#2E3440", outline="#B48EAD", width=1,
            tags="snap_flyout"
        )
        t3 = self.canvas.create_text(x + 62, y + 112, text="66 / 33 Focus", fill="#ECEFF4", font=("Segoe UI", 8), tags="snap_flyout")
        self._items.extend([b3, t3])

        # Box 4: Maximize
        b4 = self.canvas.create_rectangle(
            x + 125, y + 90, x + 220, y + 135,
            fill="#2E3440", outline="#A3BE8C", width=1,
            tags="snap_flyout"
        )
        t4 = self.canvas.create_text(x + 172, y + 112, text="Maximize", fill="#ECEFF4", font=("Segoe UI", 8), tags="snap_flyout")
        self._items.extend([b4, t4])

    def hide(self) -> None:
        self.is_visible = False
        if self.canvas and self._items:
            for item in self._items:
                try:
                    self.canvas.delete(item)
                except Exception:
                    pass
            self._items.clear()
            self.canvas.delete("snap_flyout")
