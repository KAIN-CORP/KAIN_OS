#!/usr/bin/env python3
"""
KAIN App SDK — shared component library + theming (Obsidian Neon).

One codebase, adaptive across phone / tablet / desktop; light + dark; a strict
4-pt/8-pt grid; safe areas; empty / loading / error states; keyboard + touch
accessible. Apps also get IPC, storage, permissions, notifications and a share
sheet via `kain_app_sdk.AppContext` + `kain_ui.system`.

Apache-2.0 | KAIN CORP
"""

from .tokens import (
    Breakpoint, DEVICE_PROFILES, LAPTOP_SAFE, Motion, PHONE_SAFE, Palette, Radius,
    SafeArea, Space, TABLET_SAFE, Type, GRID_UNIT, OBSIDIAN_NEON_DARK,
    OBSIDIAN_NEON_LIGHT, palette, safe_area_for, truncate_ellipsis,
)
from .components import (
    Rect, app_bar, avatar, bottom_nav, bottom_sheet, button, card, chip,
    context_menu, dialog, empty_state, error_state, fab, list_item, loading_state,
    rounded_rect, search_bar, share_sheet, text, toast,
)
from . import system

__all__ = [
    "Breakpoint", "DEVICE_PROFILES", "GRID_UNIT", "LAPTOP_SAFE", "Motion",
    "OBSIDIAN_NEON_DARK", "OBSIDIAN_NEON_LIGHT", "PHONE_SAFE", "Palette", "Radius",
    "Rect", "SafeArea", "Space", "TABLET_SAFE", "Type", "app_bar", "avatar",
    "bottom_nav", "bottom_sheet", "button", "card", "chip", "context_menu",
    "dialog", "empty_state", "error_state", "fab", "list_item", "loading_state",
    "palette", "rounded_rect", "safe_area_for", "search_bar", "share_sheet",
    "system", "text", "toast", "truncate_ellipsis",
]
