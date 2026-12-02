#!/usr/bin/env python3
"""
kain_ui.components — KAIN App SDK shared component library.

Every built-in app uses these components so spacing, alignment, truncation,
theming, empty/loading/error states stay consistent across phone, tablet and
desktop. Components render onto a tk.Canvas (the KAIN live shell draws apps on
a canvas) and are pure enough to unit-test. Original KAIN styling; no
third-party assets.

Apache-2.0 | KAIN CORP
"""

from __future__ import annotations

import tkinter as tk
from dataclasses import dataclass, field
from typing import Callable, Iterable, Optional

from .tokens import (
    Motion, Palette, Radius, Space, Type, palette as get_palette, truncate_ellipsis,
)

FONT_UI = "Segoe UI"
FONT_MONO = "Consolas"


def _font(size: int, weight: str = "normal", mono: bool = False) -> tuple:
    return (FONT_MONO if mono else FONT_UI, size, weight)


@dataclass
class Rect:
    x: int
    y: int
    w: int
    h: int

    @property
    def right(self) -> int:
        return self.x + self.w

    @property
    def bottom(self) -> int:
        return self.y + self.h

    @property
    def cx(self) -> int:
        return self.x + self.w // 2

    @property
    def cy(self) -> int:
        return self.y + self.h // 2

    def inset(self, p: int) -> "Rect":
        return Rect(self.x + p, self.y + p, max(0, self.w - 2 * p), max(0, self.h - 2 * p))


# ── Primitives ───────────────────────────────────────────────────────────────
def rounded_rect(c: tk.Canvas, r: Rect, fill: str, outline: str = "", radius: int = Radius.M, width: int = 1, tags: str = "kain") -> int:
    radius = max(0, min(radius, r.w // 2, r.h // 2))
    pts = [
        r.x + radius, r.y, r.right - radius, r.y, r.right, r.y, r.right, r.y + radius,
        r.right, r.bottom - radius, r.right, r.bottom, r.right - radius, r.bottom,
        r.x + radius, r.bottom, r.x, r.bottom, r.x, r.bottom - radius, r.x, r.y + radius, r.x, r.y,
    ]
    return c.create_polygon(pts, smooth=True, fill=fill, outline=outline, width=width, tags=tags)


def text(c: tk.Canvas, x: int, y: int, value: str, size: int = Type.BODY, color: str = "#FFFFFF",
         anchor: str = "w", weight: str = "normal", mono: bool = False, max_len: Optional[int] = None, tags: str = "kain") -> int:
    if max_len is not None:
        value = truncate_ellipsis(value, max_len)
    return c.create_text(x, y, text=value, fill=color, font=_font(size, weight, mono), anchor=anchor, tags=tags)


# ── Components ───────────────────────────────────────────────────────────────
def app_bar(c: tk.Canvas, r: Rect, title: str, p: Palette, *, leading: Optional[str] = None,
            trailing: Iterable[str] = (), subtitle: Optional[str] = None) -> Rect:
    """Top app bar on the 4/8-pt grid. Returns the body rect below it."""
    h = 56 if not subtitle else 72
    bar = Rect(r.x, r.y, r.w, h)
    rounded_rect(c, bar, p.surface, p.outline_variant, radius=0)
    x = bar.x + Space.L
    if leading:
        text(c, x, bar.cy, leading, Type.H2, p.on_surface, anchor="center", tags="kain-appbar-leading")
        x += Space.XXL
    max_title = max(8, (bar.w - (x - bar.x) - Space.XXL * (1 + len(list(trailing)))) // 8)
    text(c, x, bar.cy if not subtitle else bar.y + 24, title, Type.H3, p.on_surface, weight="bold",
         max_len=max_title, tags="kain-appbar-title")
    if subtitle:
        text(c, x, bar.y + 50, subtitle, Type.CAPTION, p.on_surface_variant, max_len=max_title, tags="kain-appbar-subtitle")
    tx = bar.right - Space.L
    for label in list(trailing):
        text(c, tx, bar.cy, label, Type.H3, p.primary, anchor="center", tags="kain-appbar-trailing")
        tx -= Space.XXL
    c.create_line(bar.x, bar.bottom, bar.right, bar.bottom, fill=p.outline_variant, tags="kain")
    return Rect(r.x, r.y + h, r.w, r.h - h)


def bottom_nav(c: tk.Canvas, r: Rect, items: list[tuple[str, str]], selected: int, p: Palette, height: int = 64) -> Rect:
    """Bottom navigation bar (phone/tablet). items = [(icon, label)]."""
    bar = Rect(r.x, r.bottom - height, r.w, height)
    rounded_rect(c, bar, p.surface, p.outline_variant, radius=0)
    c.create_line(bar.x, bar.y, bar.right, bar.y, fill=p.outline_variant, tags="kain")
    n = max(1, len(items))
    slot = bar.w // n
    for i, (icon, label) in enumerate(items):
        cx = bar.x + slot * i + slot // 2
        active = i == selected
        color = p.primary if active else p.on_surface_variant
        if active:
            rounded_rect(c, Rect(cx - 28, bar.y + 6, 56, 28), p.surface_variant, "", radius=Radius.PILL)
        text(c, cx, bar.y + 22, icon, Type.H3, color, anchor="center", tags="kain-nav-icon")
        text(c, cx, bar.y + 46, label, Type.CAPTION, color, anchor="center", max_len=max(4, slot // 7), tags="kain-nav-label")
    return Rect(r.x, r.y, r.w, r.h - height)


def list_item(c: tk.Canvas, r: Rect, title: str, p: Palette, *, subtitle: Optional[str] = None,
              leading: Optional[str] = None, trailing: Optional[str] = None, selected: bool = False, height: int = 56) -> None:
    item = Rect(r.x, r.y, r.w, height)
    if selected:
        rounded_rect(c, item.inset(Space.XS), p.surface_variant, "", radius=Radius.M)
    x = item.x + Space.L
    if leading:
        rounded_rect(c, Rect(x, item.cy - 18, 36, 36), p.surface_variant, "", radius=Radius.PILL)
        text(c, x + 18, item.cy, leading, Type.BODY, p.primary, anchor="center", tags="kain-list-leading")
        x += 36 + Space.M
    text_right = item.right - Space.L - (Space.XXL if trailing else 0)
    max_len = max(6, (text_right - x) // 7)
    ty = item.cy if not subtitle else item.cy - 9
    text(c, x, ty, title, Type.BODY, p.on_surface, weight="bold", max_len=max_len, tags="kain-list-title")
    if subtitle:
        text(c, x, item.cy + 10, subtitle, Type.BODY_SM, p.on_surface_variant, max_len=max_len, tags="kain-list-subtitle")
    if trailing:
        text(c, item.right - Space.L, item.cy, trailing, Type.BODY_SM, p.on_surface_variant, anchor="e", max_len=12, tags="kain-list-trailing")
    c.create_line(item.x + Space.L, item.bottom, item.right - Space.L, item.bottom, fill=p.outline_variant, tags="kain")


def search_bar(c: tk.Canvas, r: Rect, p: Palette, placeholder: str = "Search", query: str = "", height: int = 44) -> Rect:
    bar = Rect(r.x + Space.L, r.y + Space.S, r.w - 2 * Space.L, height)
    rounded_rect(c, bar, p.surface_variant, p.outline_variant, radius=Radius.PILL)
    text(c, bar.x + Space.L, bar.cy, "⌕", Type.H3, p.on_surface_variant, anchor="center", tags="kain-search-icon")
    shown = query if query else placeholder
    color = p.on_surface if query else p.on_surface_variant
    text(c, bar.x + Space.XXL, bar.cy, shown, Type.BODY, color, max_len=max(6, (bar.w - Space.XXL - Space.L) // 7), tags="kain-search-text")
    if query:
        text(c, bar.right - Space.L, bar.cy, "✕", Type.BODY, p.on_surface_variant, anchor="center", tags="kain-search-clear")
    return Rect(r.x, r.y + height + Space.L, r.w, r.h - height - Space.L)


def fab(c: tk.Canvas, r: Rect, p: Palette, label: str = "+", size: int = 56, margin: int = Space.L) -> Rect:
    box = Rect(r.right - size - margin, r.bottom - size - margin, size, size)
    # soft glow
    rounded_rect(c, box.inset(-4), p.primary, "", radius=Radius.PILL)
    rounded_rect(c, box, p.primary, "", radius=Radius.PILL)
    text(c, box.cx, box.cy, label, Type.H2, p.on_primary, anchor="center", weight="bold", tags="kain-fab")
    return box


def chip(c: tk.Canvas, x: int, y: int, label: str, p: Palette, *, selected: bool = False, icon: Optional[str] = None) -> int:
    label = truncate_ellipsis(label, 18)
    w = 16 + len(label) * 7 + (18 if icon else 0)
    fill = p.primary if selected else p.surface_variant
    fg = p.on_primary if selected else p.on_surface
    rounded_rect(c, Rect(x, y, w, 30), fill, p.outline_variant, radius=Radius.PILL)
    tx = x + 12
    if icon:
        text(c, tx + 6, y + 15, icon, Type.BODY_SM, fg, anchor="center")
        tx += 18
    text(c, tx, y + 15, label, Type.BODY_SM, fg, tags="kain-chip")
    return w


def avatar(c: tk.Canvas, cx: int, cy: int, name: str, p: Palette, size: int = 40, color: Optional[str] = None) -> None:
    initials = "".join(part[0].upper() for part in name.split()[:2]) or "?"
    rounded_rect(c, Rect(cx - size // 2, cy - size // 2, size, size), color or p.primary, "", radius=Radius.PILL)
    text(c, cx, cy, initials, max(10, size // 2 - 2), p.on_primary, anchor="center", weight="bold", tags="kain-avatar")


def button(c: tk.Canvas, r: Rect, label: str, p: Palette, *, kind: str = "filled", enabled: bool = True) -> None:
    if kind == "filled":
        fill, fg, outline = (p.primary if enabled else p.outline_variant), (p.on_primary if enabled else p.on_surface_variant), ""
    elif kind == "tonal":
        fill, fg, outline = p.surface_variant, p.on_surface, ""
    elif kind == "outlined":
        fill, fg, outline = p.surface, p.primary if enabled else p.outline, p.outline
    else:  # text
        fill, fg, outline = "", p.primary if enabled else p.on_surface_variant, ""
    if fill:
        rounded_rect(c, r, fill, outline, radius=Radius.L)
    elif outline:
        rounded_rect(c, r, p.surface, outline, radius=Radius.L)
    text(c, r.cx, r.cy, label, Type.BODY, fg, anchor="center", weight="bold", max_len=max(4, r.w // 8), tags="kain-button")


def card(c: tk.Canvas, r: Rect, p: Palette, *, elevated: bool = True, radius: int = Radius.L) -> Rect:
    rounded_rect(c, r, p.surface_elevated if elevated else p.surface, p.outline_variant, radius=radius)
    return r.inset(Space.L)


def dialog(c: tk.Canvas, canvas_rect: Rect, title: str, message: str, p: Palette,
           *, confirm: str = "OK", cancel: Optional[str] = "Cancel", width: int = 360) -> Rect:
    """Modal dialog. Scrim + centered card. Returns confirm button rect."""
    rounded_rect(c, canvas_rect, p.scrim, "", radius=0, tags="kain-scrim")
    w = min(width, canvas_rect.w - 2 * Space.XL)
    h = 180
    box = Rect(canvas_rect.cx - w // 2, canvas_rect.cy - h // 2, w, h)
    rounded_rect(c, box, p.surface_elevated, p.outline, radius=Radius.XL, tags="kain-dialog")
    text(c, box.x + Space.XL, box.y + Space.XL, title, Type.H3, p.on_surface, weight="bold", max_len=w // 8, tags="kain-dialog-title")
    text(c, box.x + Space.XL, box.y + Space.XL + 28, message, Type.BODY, p.on_surface_variant, max_len=w // 7, tags="kain-dialog-msg")
    by = box.bottom - Space.L - 40
    if cancel:
        button(c, Rect(box.right - Space.L - 96 - Space.S - 96, by, 96, 40), cancel, p, kind="text")
    confirm_rect = Rect(box.right - Space.L - 96, by, 96, 40)
    button(c, confirm_rect, confirm, p, kind="filled")
    return confirm_rect


def bottom_sheet(c: tk.Canvas, canvas_rect: Rect, title: str, p: Palette, *, height: int = 320, items: Iterable[str] = ()) -> Rect:
    rounded_rect(c, canvas_rect, p.scrim, "", radius=0, tags="kain-scrim")
    sheet = Rect(canvas_rect.x, canvas_rect.bottom - height, canvas_rect.w, height)
    rounded_rect(c, sheet, p.surface_elevated, p.outline_variant, radius=Radius.XXL, tags="kain-sheet")
    # drag handle
    c.create_line(sheet.cx - 18, sheet.y + 10, sheet.cx + 18, sheet.y + 10, fill=p.outline, width=4, capstyle="round", tags="kain")
    text(c, sheet.x + Space.L, sheet.y + 32, title, Type.H3, p.on_surface, weight="bold", max_len=sheet.w // 8, tags="kain-sheet-title")
    y = sheet.y + 56
    for it in items:
        text(c, sheet.x + Space.L, y + 16, it, Type.BODY, p.on_surface, max_len=(sheet.w - 2 * Space.L) // 7, tags="kain-sheet-item")
        c.create_line(sheet.x + Space.L, y + 30, sheet.right - Space.L, y + 30, fill=p.outline_variant, tags="kain")
        y += 44
    return sheet


def context_menu(c: tk.Canvas, x: int, y: int, items: list[str], p: Palette, *, canvas_rect: Optional[Rect] = None, width: int = 200) -> Rect:
    h = 12 + len(items) * 36
    box = Rect(x, y, width, h)
    if canvas_rect:
        box.x = min(box.x, canvas_rect.right - width - Space.S)
        box.y = min(box.y, canvas_rect.bottom - h - Space.S)
    rounded_rect(c, box, p.surface_elevated, p.outline, radius=Radius.L, tags="kain-menu")
    iy = box.y + 6
    for it in items:
        text(c, box.x + Space.L, iy + 16, it, Type.BODY, p.on_surface, max_len=(width - 2 * Space.L) // 7, tags="kain-menu-item")
        iy += 36
    return box


def toast(c: tk.Canvas, canvas_rect: Rect, message: str, p: Palette, *, kind: str = "info") -> None:
    color = {"info": p.primary, "success": p.success, "error": p.error, "warning": p.warning}.get(kind, p.primary)
    w = min(canvas_rect.w - 2 * Space.XL, max(200, len(message) * 7 + 48))
    box = Rect(canvas_rect.cx - w // 2, canvas_rect.bottom - Space.XXL - 56, w, 48)
    rounded_rect(c, box, p.surface_elevated, color, radius=Radius.L, tags="kain-toast")
    c.create_line(box.x, box.y + 4, box.x, box.bottom - 4, fill=color, width=4, tags="kain")
    text(c, box.x + Space.L, box.cy, message, Type.BODY, p.on_surface, max_len=(w - 2 * Space.L) // 7, tags="kain-toast-msg")


# ── Empty / loading / error states ───────────────────────────────────────────
def empty_state(c: tk.Canvas, r: Rect, p: Palette, *, icon: str = "▢", title: str = "Nothing here yet",
                message: str = "", action_label: Optional[str] = None) -> None:
    cx, cy = r.cx, r.cy - (24 if action_label else 0)
    text(c, cx, cy - 28, icon, Type.DISPLAY, p.on_surface_variant, anchor="center", tags="kain-empty-icon")
    text(c, cx, cy + 12, title, Type.H3, p.on_surface, anchor="center", weight="bold", max_len=max(8, r.w // 8), tags="kain-empty-title")
    if message:
        text(c, cx, cy + 36, message, Type.BODY_SM, p.on_surface_variant, anchor="center", max_len=max(10, r.w // 6), tags="kain-empty-msg")
    if action_label:
        button(c, Rect(cx - 80, cy + 56, 160, 40), action_label, p, kind="filled")


def loading_state(c: tk.Canvas, r: Rect, p: Palette, *, message: str = "Loading…", phase: float = 0.0) -> None:
    cx, cy = r.cx, r.cy
    # spinner: rotating neon arc
    span = 90
    start = (phase * 360) % 360
    c.create_arc(cx - 18, cy - 28, cx + 18, cy + 8, start=start, extent=span, style="arc", outline=p.primary, width=3, tags="kain-spinner")
    c.create_arc(cx - 18, cy - 28, cx + 18, cy + 8, start=start + 180, extent=span, style="arc", outline=p.surface_variant, width=3, tags="kain-spinner-track")
    text(c, cx, cy + 24, message, Type.BODY_SM, p.on_surface_variant, anchor="center", max_len=max(8, r.w // 6), tags="kain-loading-msg")


def error_state(c: tk.Canvas, r: Rect, p: Palette, *, title: str = "Something went wrong",
                message: str = "", retry_label: str = "Retry") -> None:
    cx, cy = r.cx, r.cy
    text(c, cx, cy - 30, "⚠", Type.DISPLAY, p.error, anchor="center", tags="kain-error-icon")
    text(c, cx, cy + 8, title, Type.H3, p.on_surface, anchor="center", weight="bold", max_len=max(8, r.w // 8), tags="kain-error-title")
    if message:
        text(c, cx, cy + 32, message, Type.BODY_SM, p.on_surface_variant, anchor="center", max_len=max(10, r.w // 6), tags="kain-error-msg")
    button(c, Rect(cx - 70, cy + 52, 140, 40), retry_label, p, kind="outlined")


def share_sheet(c: tk.Canvas, canvas_rect: Rect, p: Palette, *, title: str = "Share",
                targets: list[tuple[str, str]] = ()) -> Rect:
    return bottom_sheet(c, canvas_rect, title, p, height=240, items=[label for _, label in targets] or ["Copy link", "KAIN Chat", "KAIN Mail"])
