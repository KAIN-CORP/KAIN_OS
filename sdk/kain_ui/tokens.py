#!/usr/bin/env python3
"""
kain_ui.tokens — KAIN App SDK design tokens (Obsidian Neon identity).

A consistent 4-pt / 8-pt spacing grid, typography scale, radii, motion and
breakpoints shared by every built-in app. Light and dark themes. Original
KAIN assets only — no third-party logos, icons or trademarked names.

Apache-2.0 | KAIN CORP
"""

from __future__ import annotations

from dataclasses import dataclass

# ── Spacing: strict 4-pt grid; 8-pt for major rhythm ─────────────────────────
GRID_UNIT = 4

class Space:
    NONE = 0
    XXS = 2      # half-step, hairlines only
    XS = 4       # 1u
    S = 8        # 2u
    M = 12       # 3u
    L = 16       # 4u
    XL = 24      # 6u
    XXL = 32     # 8u
    XXXL = 48    # 12u
    HUGE = 64    # 16u

    @classmethod
    def snap(cls, value: int, unit: int = GRID_UNIT) -> int:
        """Snap an arbitrary pixel value to the 4-pt grid (fixes alignment)."""
        return int(round(value / unit)) * unit


# ── Safe areas (notches, home indicators, rounded corners) ───────────────────
@dataclass(frozen=True)
class SafeArea:
    top: int = 0
    right: int = 0
    bottom: int = 0
    left: int = 0

    def pad(self, base: int) -> tuple[int, int, int, int]:
        return (base + self.top, base + self.right, base + self.bottom, base + self.left)


PHONE_SAFE = SafeArea(top=24, right=0, bottom=24, left=0)      # status bar + home indicator
TABLET_SAFE = SafeArea(top=24, right=0, bottom=16, left=0)
LAPTOP_SAFE = SafeArea(top=0, right=0, bottom=0, left=0)


# ── Breakpoints: one codebase reflows phone / tablet / desktop ───────────────
class Breakpoint:
    PHONE_MAX = 600          # <600  => phone
    TABLET_MAX = 900         # 600-900 => tablet ; >=900 => laptop/desktop
    TV_MIN = 3000

    @classmethod
    def device_class(cls, width: int) -> str:
        if width < cls.PHONE_MAX:
            return "phone"
        if width < cls.TABLET_MAX:
            return "tablet"
        if width >= cls.TV_MIN:
            return "tv"
        return "laptop"

    @classmethod
    def columns(cls, width: int) -> int:
        c = cls.device_class(width)
        return {"phone": 4, "tablet": 8, "laptop": 12, "tv": 12}[c]


# Reference device sizes used for the live-view verification loop.
DEVICE_PROFILES = {
    "phone": (390, 844),
    "tablet": (820, 1180),
    "laptop": (1920, 1080),
}


# ── Radii ────────────────────────────────────────────────────────────────────
class Radius:
    NONE = 0
    S = 4
    M = 8
    L = 12
    XL = 16
    XXL = 24
    PILL = 999


# ── Typography scale (points); text truncates with ellipsis, never overlaps ──
class Type:
    DISPLAY = 32
    H1 = 24
    H2 = 20
    H3 = 16
    BODY = 14
    BODY_SM = 12
    CAPTION = 11
    OVERLINE = 10
    MONO = 13

    @classmethod
    def for_device(cls, name: str, device: str) -> int:
        base = getattr(cls, name)
        if device == "phone":
            return max(10, base - 1)
        if device == "tv":
            return base + 4
        return base


def truncate_ellipsis(text: str, max_len: int) -> str:
    """Single-line truncation with ellipsis (no overlapping/clipped labels)."""
    if max_len <= 1:
        return "…"
    if len(text) <= max_len:
        return text
    return text[: max_len - 1].rstrip() + "…"


# ── Color palette ────────────────────────────────────────────────────────────
@dataclass(frozen=True)
class Palette:
    name: str
    dark: bool
    background: str
    surface: str
    surface_variant: str
    surface_elevated: str
    on_background: str
    on_surface: str
    on_surface_variant: str
    primary: str
    on_primary: str
    secondary: str
    on_secondary: str
    accent: str
    on_accent: str
    error: str
    on_error: str
    warning: str
    success: str
    outline: str
    outline_variant: str
    scrim: str
    # Neon identity
    neon_violet: str
    neon_cyan: str
    neon_pink: str
    # Boot gradient
    boot_gradient_start: str
    boot_gradient_end: str


OBSIDIAN_NEON_DARK = Palette(
    name="Obsidian Neon", dark=True,
    background="#0B0A12", surface="#14121F", surface_variant="#1C1930",
    surface_elevated="#241F3A", on_background="#F2F0FF", on_surface="#F2F0FF",
    on_surface_variant="#A9A4C4", primary="#7C5CFF", on_primary="#FFFFFF",
    secondary="#00D2FF", on_secondary="#06121A", accent="#FF6FB5", on_accent="#1A0E16",
    error="#FF5C7A", on_error="#1A0A10", warning="#FFC857", success="#3DFFC2",
    outline="#3A3552", outline_variant="#2A2540", scrim="#050409",
    neon_violet="#7C5CFF", neon_cyan="#00D2FF", neon_pink="#FF6FB5",
    boot_gradient_start="#7C5CFF", boot_gradient_end="#FF6FB5",
)

OBSIDIAN_NEON_LIGHT = Palette(
    name="Obsidian Neon (Light)", dark=False,
    background="#F6F4FF", surface="#FFFFFF", surface_variant="#EFEBFF",
    surface_elevated="#FFFFFF", on_background="#15121F", on_surface="#15121F",
    on_surface_variant="#5B557A", primary="#5B3DFF", on_primary="#FFFFFF",
    secondary="#0094B8", on_secondary="#FFFFFF", accent="#E0468F", on_accent="#FFFFFF",
    error="#D8264A", on_error="#FFFFFF", warning="#B27A00", success="#0E9E73",
    outline="#D8D2F0", outline_variant="#E8E3FA", scrim="#F6F4FF",
    neon_violet="#5B3DFF", neon_cyan="#0094B8", neon_pink="#E0468F",
    boot_gradient_start="#5B3DFF", boot_gradient_end="#E0468F",
)


def palette(name: str = "obsidian_neon", dark: bool = True) -> Palette:
    if name in ("obsidian_neon", "Obsidian Neon"):
        return OBSIDIAN_NEON_DARK if dark else OBSIDIAN_NEON_LIGHT
    # Unknown themes fall back to Obsidian Neon (never an unstyled app).
    return OBSIDIAN_NEON_DARK if dark else OBSIDIAN_NEON_LIGHT


# ── Motion ───────────────────────────────────────────────────────────────────
class Motion:
    FAST = 90
    BASE = 180
    SLOW = 320
    # Reduced-motion fallback duration (simple fade only).
    REDUCED = 120
    FRAME_MS = 16            # ~60 fps target
    MIN_BOOT_MS = 2500       # logo reveal always visible at least ~2.5 s
    HANDOFF_MS = 450


def safe_area_for(device: str) -> SafeArea:
    return {"phone": PHONE_SAFE, "tablet": TABLET_SAFE}.get(device, LAPTOP_SAFE)
