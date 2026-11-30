#!/usr/bin/env python3
"""
layout_engine.py — KAIN_OS Unified Responsive Layout & Design Token Engine
Apache-2.0 | KAIN CORP

Computes non-overlapping, DPI-aware geometry for Phone (Pulse), Tablet (Slate),
and Laptop/Desktop (Horizon) across arbitrary viewport dimensions and scaling.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable


DESIGN_TOKENS = {
    "spacing_xs": 4,
    "spacing_sm": 8,
    "spacing_md": 16,
    "spacing_lg": 24,
    "radius_sm": 8,
    "radius_md": 14,
    "radius_lg": 22,
    "top_bar_h": 38,
    "status_strip_h": 32,
}


@dataclass(frozen=True)
class Rect:
    x: int
    y: int
    w: int
    h: int

    @property
    def x2(self) -> int:
        return self.x + self.w

    @property
    def y2(self) -> int:
        return self.y + self.h

    def intersects(self, other: "Rect") -> bool:
        return not (self.x2 <= other.x or other.x2 <= self.x or self.y2 <= other.y or other.y2 <= self.y)


def truncate_ellipsis(text: str, max_px: int, measure_fn: Callable[[str], int]) -> str:
    """Truncates text with '…' so its measured pixel width never exceeds max_px."""
    if max_px <= 0:
        return ""
    if measure_fn(text) <= max_px:
        return text
    ell = "…"
    lo, hi = 0, len(text)
    best = ""
    while lo <= hi:
        mid = (lo + hi) // 2
        cand = text[:mid] + ell
        if measure_fn(cand) <= max_px:
            best = cand
            lo = mid + 1
        else:
            hi = mid - 1
    return best or ell


def compute_mobile_grid(px: int, py: int, pw: int, ph: int, cols: int = 4, rows: int = 4) -> dict:
    """Computes guaranteed non-overlapping Mobile widget + icon grid + dock rects."""
    pad = max(14, int(pw * 0.048))
    gap = max(10, int(pw * 0.032))
    safe_top = py + 54
    dock_h = 68
    dock_rect = Rect(px + 14, py + ph - dock_h - 20, pw - 28, dock_h)

    widget_w = (pw - pad * 2 - gap) // 2
    widget_h = min(96, max(74, int(ph * 0.13)))
    widgets = [
        Rect(px + pad, safe_top, widget_w, widget_h),
        Rect(px + pad + widget_w + gap, safe_top, widget_w, widget_h),
    ]

    grid_top = safe_top + widget_h + 18
    avail_grid_h = max(200, dock_rect.y - grid_top - 12)
    cell_w = (pw - pad * 2 - (cols - 1) * gap) // cols
    cell_h = max(62, min(82, avail_grid_h // rows))
    icon_sz = max(38, min(48, cell_w - 10, cell_h - 22))

    icons: list[Rect] = []
    for i in range(cols * rows):
        r, c = divmod(i, cols)
        cx = px + pad + c * (cell_w + gap)
        cy = grid_top + r * cell_h
        if cy + cell_h <= dock_rect.y - 4:
            icons.append(Rect(cx, cy, cell_w, cell_h))

    return {
        "widgets": widgets,
        "icons": icons,
        "icon_sz": icon_sz,
        "dock": dock_rect,
    }


def clamp_laptop_window(x: int, y: int, w: int, h: int, screen_w: int, screen_h: int) -> Rect:
    """Clamps a desktop window so it never overlaps the top bar/status strip or dock."""
    min_x = 104
    min_y = 74
    max_y2 = max(min_y + 220, screen_h - 86)
    cw = min(w, max(320, screen_w - min_x - 16))
    ch = min(h, max(220, max_y2 - min_y))
    cx = max(min_x, min(x, screen_w - cw - 12))
    cy = max(min_y, min(y, max_y2 - ch))
    return Rect(cx, cy, cw, ch)
