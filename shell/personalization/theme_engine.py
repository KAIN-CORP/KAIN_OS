"""
KAIN_OS ThemeEngine — Section 32 Personalization
Manages accent colors, dark/light/auto mode, font scales, and exports theme variables.
"""

from __future__ import annotations

import json
import platform
import sys
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any, Dict, Optional

SETTINGS_PATH = Path(__file__).resolve().parents[2] / "services" / "settings" / "system_settings.json"
THEME_EXPORT_PATH = Path(__file__).resolve().parents[2] / "services" / "settings" / "theme.json"


class AccentColor(str, Enum):
    OBSIDIAN_VIOLET = "#7C5CFF"
    CYBER_CYAN      = "#00D2FF"
    EMERALD         = "#34C759"
    AMBER           = "#FF9F0A"
    CRIMSON         = "#FF453A"
    ARCTIC_WHITE    = "#F5F5F7"
    GRAPHITE        = "#636366"


class ThemeMode(str, Enum):
    DARK  = "DARK"
    LIGHT = "LIGHT"
    AUTO  = "AUTO"


# Font families per platform
def _system_font() -> str:
    if platform.system() == "Windows":
        return "Segoe UI"
    elif platform.system() == "Darwin":
        return "SF Pro Display"
    else:
        return "Inter"


_VALID_SCALES = (1.0, 1.1, 1.2, 1.4)

# Dark-mode colour palette
_DARK_PALETTE = {
    "--background-base":     "#000000",
    "--surface-0":           "#0A0A0C",
    "--surface-1":           "#121216",
    "--surface-2":           "#1A1A20",
    "--surface-3":           "#22222A",
    "--border-subtle":       "#262630",
    "--border-interactive":  "#363644",
    "--text-primary":        "#F2F2F5",
    "--text-secondary":      "#9A9AA5",
    "--text-muted":          "#5A5A68",
}

# Light-mode colour palette
_LIGHT_PALETTE = {
    "--background-base":     "#FFFFFF",
    "--surface-0":           "#F5F5F7",
    "--surface-1":           "#EAEAEE",
    "--surface-2":           "#DFDFE5",
    "--surface-3":           "#D4D4DC",
    "--border-subtle":       "#D2D2D8",
    "--border-interactive":  "#B0B0BC",
    "--text-primary":        "#0A0A0C",
    "--text-secondary":      "#4A4A58",
    "--text-muted":          "#7A7A8A",
}


def _hex_to_rgba_css(hex_color: str, alpha: float = 1.0) -> str:
    h = hex_color.lstrip("#")
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return f"rgba({r},{g},{b},{alpha:.2f})"


class ThemeEngine:
    """
    Central theme controller for KAIN_OS.

    Usage::

        theme = ThemeEngine()
        theme.set_accent(AccentColor.CYBER_CYAN)
        theme.set_mode(ThemeMode.DARK)
        vars = theme.get_theme_vars()   # dict of CSS-style variables
        theme.apply_to_root(tk_root)    # apply to a tkinter Tk window
    """

    def __init__(self):
        self._accent: str = AccentColor.OBSIDIAN_VIOLET
        self._mode: ThemeMode = ThemeMode.DARK
        self._font_family: str = _system_font()
        self._font_scale: float = 1.0
        self._load_config()

    # ------------------------------------------------------------------ config
    def _load_config(self) -> None:
        try:
            data = json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))
            p = data.get("personalization", {})
            self._accent = p.get("accent_color", AccentColor.OBSIDIAN_VIOLET)
            raw_mode = p.get("theme_mode", "DARK")
            # Tolerate legacy string values from system_settings.json
            if "DARK" in raw_mode.upper() or "OBSIDIAN" in raw_mode.upper() or "BLACK" in raw_mode.upper():
                self._mode = ThemeMode.DARK
            elif "LIGHT" in raw_mode.upper():
                self._mode = ThemeMode.LIGHT
            else:
                self._mode = ThemeMode.AUTO
            self._font_scale = float(p.get("font_scale", 1.0))
        except Exception:
            pass

    def _save_config(self) -> None:
        try:
            data = json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))
        except Exception:
            data = {}
        p = data.setdefault("personalization", {})
        p["accent_color"] = self._accent
        p["theme_mode"] = self._mode
        p["font_scale"] = self._font_scale
        SETTINGS_PATH.write_text(json.dumps(data, indent=2), encoding="utf-8")
        # Also export live theme.json
        THEME_EXPORT_PATH.write_text(json.dumps(self.get_theme_vars(), indent=2), encoding="utf-8")

    # ------------------------------------------------------------------ setters
    def set_accent(self, color_hex: str) -> None:
        """Set accent color (hex string or AccentColor enum)."""
        # Accept both "#7C5CFF" and "OBSIDIAN_VIOLET"
        if not color_hex.startswith("#"):
            # Try to resolve enum name
            try:
                color_hex = AccentColor[color_hex.upper()].value
            except KeyError:
                raise ValueError(f"Unknown accent: {color_hex}")
        self._accent = color_hex
        self._save_config()

    def set_mode(self, mode: ThemeMode) -> None:
        """Set light/dark/auto mode."""
        self._mode = ThemeMode(mode)
        self._save_config()

    def set_font_scale(self, scale: float) -> None:
        """Set font scale. Valid: 1.0, 1.1, 1.2, 1.4."""
        if scale not in _VALID_SCALES:
            raise ValueError(f"scale must be one of {_VALID_SCALES}")
        self._font_scale = scale
        self._save_config()

    # ------------------------------------------------------------------ getters
    def _effective_mode(self) -> ThemeMode:
        if self._mode == ThemeMode.AUTO:
            hour = datetime.now().hour
            return ThemeMode.LIGHT if 7 <= hour < 19 else ThemeMode.DARK
        return self._mode

    def get_theme_vars(self) -> Dict[str, Any]:
        """
        Return a dict of all style/CSS variables reflecting current theme state.
        Keys follow CSS custom property convention: --some-variable.
        """
        mode = self._effective_mode()
        palette = _DARK_PALETTE if mode == ThemeMode.DARK else _LIGHT_PALETTE

        vars_: Dict[str, Any] = {
            # Resolved meta
            "_meta": {
                "mode": mode,
                "accent": self._accent,
                "font_family": self._font_family,
                "font_scale": self._font_scale,
                "effective_mode": mode,
            },
            # Palette
            **palette,
            # Accent overrides
            "--accent-primary":          self._accent,
            "--accent-primary-rgba10":   _hex_to_rgba_css(self._accent, 0.10),
            "--accent-primary-rgba20":   _hex_to_rgba_css(self._accent, 0.20),
            "--border-active":           self._accent,
            # Typography
            "--font-family":             self._font_family,
            "--font-size-base":          f"{round(14 * self._font_scale)}px",
            "--font-size-sm":            f"{round(12 * self._font_scale)}px",
            "--font-size-lg":            f"{round(18 * self._font_scale)}px",
            "--font-size-xl":            f"{round(24 * self._font_scale)}px",
            "--font-size-2xl":           f"{round(32 * self._font_scale)}px",
            "--font-scale":              self._font_scale,
            # Semantic colors
            "--status-success":          "#34C759",
            "--status-warning":          "#FF9F0A",
            "--status-danger":           "#FF453A",
            "--status-info":             "#00D2FF",
            # Radius
            "--radius-sm":               "8px",
            "--radius-md":               "14px",
            "--radius-lg":               "20px",
            "--radius-xl":               "28px",
            "--radius-full":             "9999px",
            # Spacing
            "--spacing-xs":              "4px",
            "--spacing-sm":              "8px",
            "--spacing-md":              "16px",
            "--spacing-lg":              "24px",
            "--spacing-xl":              "40px",
            # Motion
            "--motion-fast":             "120ms",
            "--motion-normal":           "250ms",
            "--motion-slow":             "400ms",
            "--motion-easing":           "cubic-bezier(0.4, 0, 0.2, 1)",
            # Elevation (box-shadow)
            "--shadow-sm":               "0 1px 4px rgba(0,0,0,.24)",
            "--shadow-md":               "0 4px 16px rgba(0,0,0,.32)",
            "--shadow-lg":               "0 8px 32px rgba(0,0,0,.48)",
        }
        return vars_

    def get_tk_colors(self) -> Dict[str, str]:
        """
        Return a simplified {role: hex} dict for direct tkinter widget configuration.
        """
        v = self.get_theme_vars()
        return {
            "bg":        v["--background-base"],
            "fg":        v["--text-primary"],
            "accent":    v["--accent-primary"],
            "surface":   v["--surface-1"],
            "border":    v["--border-interactive"],
            "muted":     v["--text-muted"],
            "success":   v["--status-success"],
            "warning":   v["--status-warning"],
            "danger":    v["--status-danger"],
        }

    def apply_to_root(self, tk_root: Any) -> None:
        """
        Apply theme colors to a tkinter Tk root window.
        tk_root must be a tkinter.Tk instance.
        """
        colors = self.get_tk_colors()
        try:
            tk_root.configure(bg=colors["bg"])
            # Set a custom option database for consistent child widget defaults
            tk_root.option_add("*Background", colors["bg"])
            tk_root.option_add("*Foreground", colors["fg"])
            tk_root.option_add("*Font", f"{self._font_family} {round(14 * self._font_scale)}")
        except Exception as e:
            print(f"[ThemeEngine] apply_to_root warning: {e}")

    @property
    def accent(self) -> str:
        return self._accent

    @property
    def mode(self) -> ThemeMode:
        return self._mode

    @property
    def font_family(self) -> str:
        return self._font_family

    @property
    def font_scale(self) -> float:
        return self._font_scale
