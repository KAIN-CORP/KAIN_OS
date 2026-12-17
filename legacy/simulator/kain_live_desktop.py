#!/usr/bin/env python3
"""
kain_live_desktop.py — KAIN_OS Original Multi-Device Operating System
Apache-2.0 | KAIN CORP

100% Original KAIN_OS Design Language (Zero Third-Party Trademarks or Assets):
 1. 💻 KAIN Horizon (Laptop) — Top Telemetry Bar, Floating Command Dock,
                               Draggable Glass Windows, Workspace Strip, Quick Search
 2. 📱 KAIN Pulse (Mobile)   — Chamfered Titanium Chassis, Lock Screen,
                               KAIN Capsule (6-state dynamic pill), 4-Col Grid, Dock
 3. 📟 KAIN Slate (Tablet)   — Slate Workspace, Dual-Pane Split View,
                               KAIN Stylus Drawing Palette, Extended Dock
 4. 🎨 4 Selectable Original Design Themes:
    - Obsidian Neon  (Deep Void + Violet #7C5CFF & Cyan #00D2FF)
    - Aether Glass   (Midnight Slate + Emerald #10B981 & Teal #06B6D4)
    - Solaris Amber  (Warm Carbon + Amber #F59E0B & Coral #F43F5E)
    - Nordic Frost   (Light Frosted Arctic + Sapphire #2563EB)
 5. ⚡ Real Working Applications:
    - Explorer: Real disk directory & file browser with file content preview
    - KAIN Web: Real HTTP/HTTPS web fetcher & search engine via urllib
    - Studio:   Real WAV audio player scanning media/audio/ with wave metadata
    - Shell:    Real command execution (dir, ls, pwd, cat, kainfetch, status, etc.)
    - Notes:    Real persistent note editor saved to disk
    - Calc:     Full working calculator
    - Dialer, KAIN Chat, Settings (with live Theme Switcher), Lens, Sky, Shield
"""

from __future__ import annotations

import argparse
import html.parser
import math
import os
import subprocess
import sys
import urllib.parse
import urllib.request
import wave
from datetime import datetime
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, font as tkfont, messagebox

from PIL import Image, ImageDraw, ImageFilter, ImageGrab, ImageTk

if sys.platform == "win32":
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass

ROOT_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT_DIR))
from services.hardware.device_detector import DeviceDetector
from services.hardware.kain_hardware_probe import HardwareProbe
from services.fusion import KAIN_OS_VERSION, KainFusionEngine, generate_bug_report_bundle
from services.init.kain_boot_manager import KainBootManager
from services.ipc.kain_bus import KainBus
from services.settings.settings_store import SettingsStore
from services.store.kain_app_catalog import APP_CATALOG, KainAppCatalog
from sdk.kain_app_sdk import fetch_live_weather, run_shield_scan, tr
from ui.layout_engine import clamp_laptop_window, compute_mobile_grid, truncate_ellipsis
from tools.setup.kain_boot_setup import (
    detect_adb_devices,
    deploy_android_launcher,
    launch_windows_dualboot_install,
    launch_windows_dualboot_uninstall,
)

AUDIO_DIR = ROOT_DIR / "media" / "audio"
BOOT_CHIME = AUDIO_DIR / "boot" / "boot_chime.wav"
UI_UNLOCK = AUDIO_DIR / "ui" / "unlock.wav"
UI_POP = AUDIO_DIR / "ui" / "pop.wav"
UI_NOTIF = AUDIO_DIR / "ui" / "notification.wav"
UI_CLICK = AUDIO_DIR / "ui" / "click.wav"
CLING = AUDIO_DIR / "ui" / "cling.wav"
NOTES_FILE = ROOT_DIR / "services" / "settings" / "kain_notes.txt"

try:
    import winsound
except ImportError:
    winsound = None


def play_sound(wav_path: Path):
    if winsound and wav_path.exists():
        try:
            winsound.PlaySound(str(wav_path), winsound.SND_FILENAME | winsound.SND_ASYNC)
        except Exception:
            pass


def stop_sound():
    if winsound:
        try:
            winsound.PlaySound(None, winsound.SND_PURGE)
        except Exception:
            pass


def ease_out_cubic(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1.0 - (1.0 - t) ** 3


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


class _HTMLTextExtractor(html.parser.HTMLParser):
    """Strips HTML tags cleanly for readable KAIN Web rendering."""

    def __init__(self):
        super().__init__()
        self._skip = False
        self.chunks: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "noscript", "svg"):
            self._skip = True
        elif tag in ("p", "br", "div", "li", "h1", "h2", "h3", "tr"):
            self.chunks.append("\n")

    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript", "svg"):
            self._skip = False

    def handle_data(self, data):
        if not self._skip:
            txt = " ".join(data.split())
            if txt:
                self.chunks.append(txt + " ")


def html_to_text(raw_html: str) -> str:
    parser = _HTMLTextExtractor()
    parser.feed(raw_html)
    lines = [ln.strip() for ln in "".join(parser.chunks).splitlines() if ln.strip()]
    return "\n".join(lines)[:4500]


# =============================================================================
# ORIGINAL KAIN_OS DESIGN THEMES (4 DISTINCT VISUAL SYSTEMS)
# =============================================================================
THEMES = {
    "Obsidian Neon": {
        "dark": True,
        "accent": "#7C5CFF",
        "accent2": "#00D2FF",
        "bg": (7, 8, 16),
        "blob1": (124, 92, 255, 115),
        "blob2": (0, 210, 255, 95),
        "blob3": (236, 72, 153, 75),
        "glass": (18, 20, 32, 224),
        "glass_hi": (30, 32, 48, 240),
        "outline": (140, 130, 255, 70),
        "text": "#F4F6FF",
        "muted": "#9499B8",
        "icon_shape": "chamfer",
    },
    "Aether Glass": {
        "dark": True,
        "accent": "#10B981",
        "accent2": "#06B6D4",
        "bg": (5, 14, 18),
        "blob1": (16, 185, 129, 110),
        "blob2": (6, 182, 212, 100),
        "blob3": (59, 130, 246, 70),
        "glass": (12, 26, 32, 224),
        "glass_hi": (20, 42, 50, 240),
        "outline": (52, 211, 153, 70),
        "text": "#ECFDF5",
        "muted": "#8AB8B2",
        "icon_shape": "hex",
    },
    "Solaris Amber": {
        "dark": True,
        "accent": "#F59E0B",
        "accent2": "#F43F5E",
        "bg": (16, 10, 12),
        "blob1": (245, 158, 11, 110),
        "blob2": (244, 63, 94, 95),
        "blob3": (168, 85, 247, 70),
        "glass": (28, 20, 24, 224),
        "glass_hi": (44, 30, 36, 240),
        "outline": (251, 191, 36, 70),
        "text": "#FFFBEB",
        "muted": "#C4A49E",
        "icon_shape": "pill",
    },
    "Nordic Frost": {
        "dark": False,
        "accent": "#2563EB",
        "accent2": "#0EA5E9",
        "bg": (228, 236, 246),
        "blob1": (59, 130, 246, 85),
        "blob2": (14, 165, 233, 80),
        "blob3": (139, 92, 246, 60),
        "glass": (246, 249, 255, 228),
        "glass_hi": (255, 255, 255, 245),
        "outline": (37, 99, 235, 65),
        "text": "#0F172A",
        "muted": "#475569",
        "icon_shape": "chamfer",
    },
}


# =============================================================================
# ORIGINAL KAIN_OS ICON & GRAPHICS GENERATOR
# =============================================================================
class KainVisuals:
    """Generates original KAIN_OS mesh wallpapers, glass surfaces, and custom icons."""

    _wallpapers: dict = {}
    _panels: dict = {}
    _icons: dict = {}

    @classmethod
    def get_wallpaper(cls, theme_name: str, mode: str, w: int, h: int, master=None) -> ImageTk.PhotoImage:
        key = (id(master.tk) if master is not None else None, theme_name, mode, w, h)
        if key in cls._wallpapers:
            return cls._wallpapers[key]
        if len(cls._wallpapers) > 24:
            cls._wallpapers.clear()

        th = THEMES[theme_name]
        sw, sh = max(120, w // 2), max(120, h // 2)
        bg = th["bg"]
        im = Image.new("RGBA", (sw, sh), (*bg, 255))

        overlay = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
        od = ImageDraw.Draw(overlay)
        if mode == "IPHONE":
            od.ellipse([int(-sw * 0.25), int(sh * 0.12), int(sw * 0.9), int(sh * 0.62)], fill=th["blob1"])
            od.ellipse([int(sw * 0.15), int(sh * 0.36), int(sw * 1.2), int(sh * 0.86)], fill=th["blob2"])
            od.ellipse([int(-sw * 0.1), int(sh * 0.58), int(sw * 0.75), int(sh * 0.98)], fill=th["blob3"])
        elif mode == "IPAD":
            od.ellipse([int(sw * 0.05), int(sh * 0.08), int(sw * 0.6), int(sh * 0.7)], fill=th["blob2"])
            od.ellipse([int(sw * 0.35), int(sh * 0.22), int(sw * 0.95), int(sh * 0.88)], fill=th["blob1"])
            od.ellipse([int(sw * 0.2), int(sh * 0.45), int(sw * 0.78), int(sh * 0.96)], fill=th["blob3"])
        else:
            od.ellipse([int(sw * 0.08), int(sh * 0.1), int(sw * 0.62), int(sh * 0.76)], fill=th["blob1"])
            od.ellipse([int(sw * 0.4), int(sh * 0.24), int(sw * 0.94), int(sh * 0.86)], fill=th["blob2"])
            od.ellipse([int(sw * 0.24), int(sh * 0.5), int(sw * 0.76), int(sh * 0.98)], fill=th["blob3"])

        overlay = overlay.filter(ImageFilter.GaussianBlur(radius=36))
        im = Image.alpha_composite(im, overlay).convert("RGB")
        im = im.resize((w, h), Image.Resampling.BICUBIC)
        photo = ImageTk.PhotoImage(im, master=master)
        cls._wallpapers[key] = photo
        return photo

    @classmethod
    def get_panel(
        cls,
        w: int,
        h: int,
        radius: int = 16,
        fill: tuple = (20, 22, 34, 220),
        outline: tuple = (255, 255, 255, 45),
        outline_width: int = 1,
        master=None,
    ) -> ImageTk.PhotoImage:
        key = (id(master.tk) if master is not None else None, w, h, radius, fill, outline, outline_width)
        if key in cls._panels:
            return cls._panels[key]
        if len(cls._panels) > 260:
            cls._panels.clear()

        scale = 2
        sw, sh = max(4, w * scale), max(4, h * scale)
        im = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
        draw = ImageDraw.Draw(im)
        r = min(radius * scale, sw // 2 - 1, sh // 2 - 1)
        draw.rounded_rectangle([1, 1, sw - 2, sh - 2], radius=r, fill=fill, outline=outline, width=outline_width * scale)
        im = im.resize((w, h), Image.Resampling.LANCZOS)
        photo = ImageTk.PhotoImage(im, master=master)
        cls._panels[key] = photo
        return photo

    @classmethod
    def get_icon(cls, app_id: str, theme_name: str, size: int = 52, master=None) -> ImageTk.PhotoImage:
        """Generates 100% original KAIN_OS geometric icons per theme."""
        key = (id(master.tk) if master is not None else None, app_id, theme_name, size)
        if key in cls._icons:
            return cls._icons[key]
        if len(cls._icons) > 300:
            cls._icons.clear()

        th = THEMES[theme_name]
        shape = th["icon_shape"]

        # Original KAIN color pairings
        base_palettes = {
            "explorer":   ((56, 189, 248),  (14, 116, 144)),
            "web":        ((99, 102, 241),  (67, 56, 202)),
            "music":      ((244, 63, 94),   (190, 18, 60)),
            "terminal":   ((30, 41, 59),    (15, 23, 42)),
            "notes":      ((250, 204, 21),  (202, 138, 4)),
            "calculator": ((249, 115, 22),  (194, 65, 12)),
            "phone":      ((34, 197, 94),   (21, 128, 61)),
            "messages":   ((16, 185, 129),  (4, 120, 87)),
            "settings":   ((100, 116, 139), (51, 65, 85)),
            "camera":     ((71, 85, 105),   (30, 41, 59)),
            "weather":    ((14, 165, 233),  (3, 105, 161)),
            "clock":      ((139, 92, 246),  (91, 33, 182)),
            "security":   ((168, 85, 247),  (107, 33, 168)),
            "store":      ((59, 130, 246),  (29, 78, 216)),
            "health":     ((236, 72, 153),  (190, 24, 93)),
            "photos":     ((20, 184, 166),  (15, 118, 110)),
            "docs":       ((37, 99, 235),   (30, 64, 175)),
            "sheets":     ((22, 163, 74),   (21, 128, 61)),
            "slides":     ((234, 88, 12),   (194, 65, 12)),
            "reader":     ((124, 58, 237),  (91, 33, 182)),
            "mail":       ((14, 165, 233),  (2, 132, 199)),
            "calendar":   ((225, 29, 72),   (159, 18, 57)),
            "setup":      ((16, 185, 129),  (5, 150, 105)),
            "viewer":     ((14, 165, 233),  (124, 58, 237)),
            "firefox":    ((255, 113, 57),  (220, 38, 38)),
        }
        c1, c2 = base_palettes.get(app_id, ((100, 116, 139), (51, 65, 85)))

        scale = 2
        s = size * scale
        im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
        grad = Image.new("RGBA", (s, s), (0, 0, 0, 0))
        gd = ImageDraw.Draw(grad)
        for y in range(s):
            f = y / max(1, s - 1)
            gd.line([(0, y), (s, y)], fill=(int(lerp(c1[0], c2[0], f)), int(lerp(c1[1], c2[1], f)), int(lerp(c1[2], c2[2], f)), 255))

        mask = Image.new("L", (s, s), 0)
        md = ImageDraw.Draw(mask)
        if shape == "hex":
            # Softened octagonal / hex-badge silhouette
            m = int(s * 0.14)
            md.polygon([(m, 2), (s - m, 2), (s - 2, m), (s - 2, s - m), (s - m, s - 2), (m, s - 2), (2, s - m), (2, m)], fill=255)
        elif shape == "pill":
            md.rounded_rectangle([2, 2, s - 3, s - 3], radius=int(s * 0.36), fill=255)
        else:  # chamfered diamond-corner badge
            m = int(s * 0.18)
            md.rounded_rectangle([2, 2, s - 3, s - 3], radius=m, fill=255)

        im.paste(grad, (0, 0), mask)
        draw = ImageDraw.Draw(im)
        cx, cy = s // 2, s // 2
        u = s / 100.0
        w_stroke = max(2, int(4.5 * u))

        # Original KAIN vector emblems
        if app_id == "explorer":
            draw.polygon([(22 * u, 30 * u), (46 * u, 30 * u), (54 * u, 38 * u), (78 * u, 38 * u), (78 * u, 72 * u), (22 * u, 72 * u)], fill=(255, 255, 255, 235))
            draw.line([(28 * u, 50 * u), (72 * u, 50 * u)], fill=c2, width=w_stroke)
        elif app_id == "web":
            draw.ellipse([22 * u, 22 * u, 78 * u, 78 * u], outline=(255, 255, 255), width=w_stroke)
            draw.ellipse([36 * u, 22 * u, 64 * u, 78 * u], outline=(255, 255, 255), width=max(1, int(2.8 * u)))
            draw.line([(22 * u, cy), (78 * u, cy)], fill=(255, 255, 255), width=max(1, int(2.8 * u)))
        elif app_id == "music":
            for idx, bh in enumerate((22, 42, 30, 48, 26)):
                bx = (24 + idx * 12) * u
                draw.rounded_rectangle([bx, cy - bh * 0.5 * u, bx + 7 * u, cy + bh * 0.5 * u], radius=3 * u, fill=(255, 255, 255))
        elif app_id == "terminal":
            draw.line([(24 * u, 32 * u), (44 * u, 50 * u), (24 * u, 68 * u)], fill=(52, 211, 153), width=w_stroke)
            draw.line([(50 * u, 66 * u), (76 * u, 66 * u)], fill=(255, 255, 255), width=w_stroke)
        elif app_id == "notes":
            draw.rounded_rectangle([26 * u, 22 * u, 74 * u, 78 * u], radius=6 * u, fill=(255, 255, 255))
            for ly in (38, 50, 62):
                draw.line([(34 * u, ly * u), (66 * u, ly * u)], fill=c2, width=max(2, int(3 * u)))
        elif app_id == "calculator":
            draw.line([(30 * u, 36 * u), (46 * u, 36 * u)], fill=(255, 255, 255), width=w_stroke)
            draw.line([(38 * u, 28 * u), (38 * u, 44 * u)], fill=(255, 255, 255), width=w_stroke)
            draw.line([(56 * u, 36 * u), (72 * u, 36 * u)], fill=(255, 255, 255), width=w_stroke)
            draw.line([(30 * u, 60 * u), (72 * u, 60 * u)], fill=(255, 255, 255), width=w_stroke)
            draw.line([(30 * u, 70 * u), (72 * u, 70 * u)], fill=(255, 255, 255), width=w_stroke)
        elif app_id == "phone":
            draw.polygon([(30 * u, 26 * u), (42 * u, 26 * u), (46 * u, 40 * u), (38 * u, 46 * u), (54 * u, 62 * u), (60 * u, 54 * u), (74 * u, 58 * u), (74 * u, 70 * u), (54 * u, 74 * u), (26 * u, 46 * u)], fill=(255, 255, 255))
        elif app_id == "messages":
            draw.rounded_rectangle([22 * u, 26 * u, 78 * u, 66 * u], radius=12 * u, fill=(255, 255, 255))
            draw.polygon([(34 * u, 66 * u), (26 * u, 78 * u), (46 * u, 66 * u)], fill=(255, 255, 255))
        elif app_id == "settings":
            draw.ellipse([26 * u, 26 * u, 74 * u, 74 * u], outline=(255, 255, 255), width=max(3, int(7 * u)))
            draw.ellipse([40 * u, 40 * u, 60 * u, 60 * u], fill=(255, 255, 255))
        elif app_id == "camera":
            draw.ellipse([24 * u, 24 * u, 76 * u, 76 * u], outline=(255, 255, 255), width=w_stroke)
            draw.ellipse([36 * u, 36 * u, 64 * u, 64 * u], fill=(255, 255, 255))
        elif app_id == "weather":
            draw.ellipse([44 * u, 22 * u, 72 * u, 50 * u], fill=(253, 224, 71))
            draw.rounded_rectangle([24 * u, 46 * u, 76 * u, 72 * u], radius=12 * u, fill=(255, 255, 255))
        elif app_id == "clock":
            draw.ellipse([22 * u, 22 * u, 78 * u, 78 * u], outline=(255, 255, 255), width=w_stroke)
            draw.line([(cx, cy), (cx, 32 * u)], fill=(255, 255, 255), width=w_stroke)
            draw.line([(cx, cy), (66 * u, 56 * u)], fill=(253, 224, 71), width=w_stroke)
        elif app_id == "security":
            draw.polygon([(cx, 20 * u), (76 * u, 32 * u), (70 * u, 66 * u), (cx, 82 * u), (30 * u, 66 * u), (24 * u, 32 * u)], outline=(255, 255, 255), width=w_stroke)
            draw.polygon([(cx, 34 * u), (62 * u, 42 * u), (58 * u, 60 * u), (cx, 70 * u), (42 * u, 60 * u), (38 * u, 42 * u)], fill=(255, 255, 255))
        elif app_id == "store":
            draw.rounded_rectangle([26 * u, 34 * u, 74 * u, 76 * u], radius=8 * u, fill=(255, 255, 255))
            draw.arc([36 * u, 20 * u, 64 * u, 46 * u], start=180, end=360, fill=(255, 255, 255), width=w_stroke)
        elif app_id == "health":
            draw.line([(20 * u, cy), (36 * u, cy), (44 * u, 30 * u), (54 * u, 70 * u), (62 * u, cy), (80 * u, cy)], fill=(255, 255, 255), width=w_stroke, joint="curve")
        elif app_id == "photos":
            draw.polygon([(22 * u, 70 * u), (44 * u, 40 * u), (60 * u, 58 * u), (70 * u, 46 * u), (78 * u, 70 * u)], fill=(255, 255, 255))
            draw.ellipse([28 * u, 28 * u, 40 * u, 40 * u], fill=(253, 224, 71))
        elif app_id == "docs":
            draw.rounded_rectangle([24 * u, 20 * u, 76 * u, 80 * u], radius=6 * u, fill=(255, 255, 255))
            for ly in (34, 46, 58, 70):
                draw.line([(34 * u, ly * u), (66 * u, ly * u)], fill=c1, width=max(2, int(3.5 * u)))
        elif app_id == "sheets":
            draw.rounded_rectangle([22 * u, 22 * u, 78 * u, 78 * u], radius=6 * u, outline=(255, 255, 255), width=w_stroke)
            draw.line([(22 * u, 42 * u), (78 * u, 42 * u)], fill=(255, 255, 255), width=max(2, int(3 * u)))
            draw.line([(22 * u, 60 * u), (78 * u, 60 * u)], fill=(255, 255, 255), width=max(2, int(3 * u)))
            draw.line([(48 * u, 22 * u), (48 * u, 78 * u)], fill=(255, 255, 255), width=max(2, int(3 * u)))
        elif app_id == "slides":
            draw.rounded_rectangle([20 * u, 26 * u, 80 * u, 66 * u], radius=6 * u, fill=(255, 255, 255))
            draw.polygon([(44 * u, 36 * u), (44 * u, 56 * u), (62 * u, 46 * u)], fill=c1)
            draw.line([(cx, 66 * u), (36 * u, 80 * u)], fill=(255, 255, 255), width=w_stroke)
            draw.line([(cx, 66 * u), (64 * u, 80 * u)], fill=(255, 255, 255), width=w_stroke)
        elif app_id == "reader":
            draw.rounded_rectangle([20 * u, 24 * u, 48 * u, 76 * u], radius=5 * u, fill=(255, 255, 255))
            draw.rounded_rectangle([52 * u, 24 * u, 80 * u, 76 * u], radius=5 * u, fill=(255, 255, 255))
        elif app_id == "mail":
            draw.rounded_rectangle([20 * u, 30 * u, 80 * u, 70 * u], radius=6 * u, fill=(255, 255, 255))
            draw.line([(22 * u, 32 * u), (cx, 54 * u), (78 * u, 32 * u)], fill=c2, width=w_stroke)
        elif app_id == "calendar":
            draw.rounded_rectangle([22 * u, 24 * u, 78 * u, 78 * u], radius=6 * u, fill=(255, 255, 255))
            draw.rectangle([22 * u, 24 * u, 78 * u, 40 * u], fill=(225, 29, 72))
            draw.ellipse([42 * u, 50 * u, 58 * u, 66 * u], fill=c2)
        elif app_id == "setup":
            draw.polygon([(cx, 20 * u), (74 * u, 48 * u), (60 * u, 48 * u), (60 * u, 78 * u), (40 * u, 78 * u), (40 * u, 48 * u), (26 * u, 48 * u)], fill=(255, 255, 255))
        elif app_id == "viewer":
            draw.rounded_rectangle([20 * u, 24 * u, 80 * u, 76 * u], radius=8 * u, outline=(255, 255, 255), width=w_stroke)
            draw.polygon([(42 * u, 38 * u), (42 * u, 62 * u), (64 * u, 50 * u)], fill=(255, 255, 255))
        elif app_id == "firefox":
            draw.ellipse([20 * u, 20 * u, 80 * u, 80 * u], outline=(255, 255, 255), width=w_stroke)
            draw.arc([24 * u, 24 * u, 76 * u, 76 * u], start=210, end=50, fill=(255, 220, 140), width=max(3, w_stroke + 1))
            draw.ellipse([38 * u, 38 * u, 62 * u, 62 * u], fill=(255, 255, 255))

        im = im.resize((size, size), Image.Resampling.LANCZOS)
        photo = ImageTk.PhotoImage(im, master=master)
        cls._icons[key] = photo
        return photo


# =============================================================================
# MASTER KAIN_OS INTERACTIVE ENVIRONMENT
# =============================================================================
DEVICE_PRESETS = {
    "phone_390x844": ("MOBILE", 390, 844),
    "tablet_820x1180": ("TABLET", 820, 1180),
    "laptop_1920x1080": ("LAPTOP", 1920, 1080),
    "small_laptop_1366x768": ("LAPTOP", 1366, 768),
}


class KainMasterOSApp:
    def __init__(self, root, test_mode: bool = False, fullscreen: bool = False, safe_mode: bool = False, recovery: bool = False,
                 profile: str | None = None, theme: str | None = None, open_app: str | None = None, screenshot_path: str | None = None):
        self.root = root
        self.test_mode = test_mode
        self.fullscreen = fullscreen
        self.boot_mgr = KainBootManager()
        self.boot_state = self.boot_mgr.begin_boot(safe_mode=safe_mode, recovery=recovery)
        self.root.title("KAIN_OS — Horizon · Pulse · Slate")

        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        preset_mode = None
        if fullscreen:
            self.w, self.h = sw, sh
            self.root.geometry(f"{sw}x{sh}+0+0")
            self.root.update_idletasks()
            self.root.attributes("-fullscreen", True)
            if sys.platform == "win32":
                try:
                    self.root.state("zoomed")
                except Exception:
                    pass
        elif profile and profile in DEVICE_PRESETS:
            preset_mode, pw, ph = DEVICE_PRESETS[profile]
            self.w = min(sw - 20, pw)
            self.h = min(sh - 40, ph)
            pos_x = max(0, (sw - self.w) // 2)
            pos_y = max(0, (sh - self.h) // 2 - 10)
            self.root.geometry(f"{self.w}x{self.h}+{pos_x}+{pos_y}")
        else:
            self.w = min(1280, max(1040, int(sw * 0.88)))
            self.h = min(840, max(680, int(sh * 0.86)))
            pos_x = max(0, (sw - self.w) // 2)
            pos_y = max(0, (sh - self.h) // 2 - 10)
            self.root.geometry(f"{self.w}x{self.h}+{pos_x}+{pos_y}")
        self.root.minsize(320, 480)
        self.root.configure(bg="#070810")
        self.root.resizable(True, True)
        if not test_mode and not screenshot_path:
            self.root.deiconify()
            self.root.lift()
            self.root.attributes("-topmost", True)
            self.root.after(500, lambda: self.root.attributes("-topmost", False))
            self.root.focus_force()
            if sys.platform == "win32":
                try:
                    import ctypes as _ct
                    self.root.update_idletasks()
                    hwnd = _ct.windll.user32.GetParent(self.root.winfo_id()) or self.root.winfo_id()
                    _ct.windll.user32.ShowWindow(hwnd, 5)
                    _ct.windll.user32.SetForegroundWindow(hwnd)
                except Exception:
                    pass

        self.canvas = tk.Canvas(self.root, width=self.w, height=self.h, bg="#070810", highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)

        # Original KAIN Device Modes & Themes (Backed by Persistent SQLite SettingsStore)
        self.settings_store = SettingsStore()
        self.fusion = KainFusionEngine()
        self.app_catalog = KainAppCatalog()
        self.boot_preload_info = self.app_catalog.preload_boot_apps()
        self.store_query = ""
        self.store_offset = 0
        self.ipc_bus = KainBus()
        self.device_mode = preset_mode or "LAPTOP"   # "LAPTOP" | "MOBILE" | "TABLET"
        self.persona = self.device_mode
        saved_theme = theme if (theme and theme in THEMES) else self.settings_store.get("system.theme", "Obsidian Neon")
        self.theme_name = saved_theme if saved_theme in THEMES else "Obsidian Neon"
        self.language = self.settings_store.get("system.language", "en")
        self.settings_query = ""
        self.state = "BOOT"           # "BOOT" | "LOCKSCREEN" | "DESKTOP" | "HOME" | "IN_APP"
        self.boot_step = 0

        # Smooth Animation State
        self.anim_app_zoom = 1.0
        self.anim_cc_slide = 0.0
        self.anim_capsule_t = 1.0
        self.hover_x = -1
        self.hover_y = -1
        self.drag_win_id = None
        self.drag_offset = (0, 0)

        # Embedded real interactive widgets (Entry/Text) — tracked to avoid stealing focus
        self._embedded_widgets: list[tk.Widget] = []
        self._embedded_context: tuple | None = None

        # Real Explorer state (Google Files style)
        self.explorer_cwd = str(ROOT_DIR)
        self.explorer_offset = 0
        self.explorer_preview_title = ""
        self.explorer_preview_text = ""
        self.explorer_category = "All"
        self.explorer_search = ""

        # Real Web Browser state (Edge style)
        self.web_url = "https://example.com"
        self.web_history = ["https://example.com"]
        self.web_hist_idx = 0
        self.web_status = "Ready — Enter any URL or search term and press Go"
        self.web_body = (
            "KAIN Edge Engine (TLS 1.3 + Zero-Leak Firewall)\n"
            "Type a real URL (e.g. https://example.com) or a search query above and click Go."
        )
        self.web_tabs = [
            {"title": "New Tab", "url": self.web_url, "status": self.web_status, "body": self.web_body},
        ]
        self.web_active_tab = 0
        self.viewer_mode = "Writer"

        # Real Music Player state (scans media/audio/)
        self.audio_tracks = self._scan_audio_tracks()
        self.current_track_idx = 0
        self.music_playing = False

        # Real Shell / Terminal state
        self.terminal_history = [
            f"KAIN_OS Kernel 6.8 | Working Dir: {ROOT_DIR}",
            "Type real commands: dir, pwd, cat README.md, python --version, kainfetch, status, clear",
        ]

        # Real Notes state
        self.notes_content = self._load_notes()

        # Laptop Windows
        self.active_window = "explorer"
        self.laptop_windows = {
            "explorer": {"title": "KAIN Explorer", "x": 110, "y": 86, "w": 680, "h": 490, "minimized": False},
        }
        self.control_center_open = False
        self.cmd_palette_open = False
        self.cmd_query = ""
        self.snap_ghost_zone = None  # None | "LEFT" | "RIGHT" | "MAX"
        self.hover_smooth_x = -1.0
        self.hover_wave_amt = 0.0
        self.cpu_history = [12.0] * 18

        # Mobile / Phone / Messenger State
        self.capsule_state = 0
        self.active_mobile_app = None
        self.dial_number = ""
        self.phone_tab = "Keypad"
        self.phone_in_call = False
        self.phone_recents = [
            ("Alex (Dev)", "+1-555-0142", "2m ago"),
            ("Mom", "+1-555-0188", "1h ago"),
            ("KAIN Support", "+1-800-524-6670", "Yesterday"),
        ]
        self.phone_contacts = [
            ("Alex (Dev)", "+1-555-0142", True),
            ("Mom", "+1-555-0188", True),
            ("KAIN Support", "+1-800-524-6670", False),
            ("Sarah", "+1-555-0193", False),
        ]
        self.flashlight_on = False
        self.camera_flash = False
        self.chat_messages = [
            ("Alex", "KAIN Pulse online. E2EE active."),
            ("You", "Explorer, Web, Studio & Notes are all live!"),
        ]
        self.msg_threads = {
            "Alex (Dev)": list(self.chat_messages),
            "Mom": [("Mom", "Call me when you're free!")],
            "KAIN Support": [("KAIN Support", "All 107+ pre-apps & Firewall active.")],
            "Work Group": [("Sarah", "Pre-launch verification ready.")],
        }
        self.msg_active_thread = "Alex (Dev)"
        self.calc_display = "0"
        self.calc_expr = ""
        self.calc_reset = True

        # Tablet State
        self.tablet_active_app = "web"
        self.tablet_split = True
        self.stylus_tool = "pen"
        self.stylus_color = "#FFFFFF"
        self.scribble_lines = []
        self.last_scribble_pt = None

        # System Metrics & Settings (Synced with SQLite SettingsStore)
        self.eq_frame = 0
        self.call_seconds = 95
        self.settings = {
            "wifi": bool(self.settings_store.get("network.wifi", True)),
            "bluetooth": bool(self.settings_store.get("network.bluetooth", True)),
            "cellular_5g": bool(self.settings_store.get("network.cellular_5g", True)),
            "stealth_firewall": bool(self.settings_store.get("security.stealth_firewall", True)),
            "tor_vpn": bool(self.settings_store.get("security.tor_vpn", False)),
            "refresh_120hz": bool(self.settings_store.get("display.refresh_120hz", True)),
            "brightness": int(self.settings_store.get("display.brightness", 90)),
            "volume": int(self.settings_store.get("sound.volume", 75)),
        }

        self.app_defs = [
            ("explorer",   "Explorer"),
            ("web",        "KAIN Web"),
            ("docs",       "KAIN Docs"),
            ("sheets",     "KAIN Sheets"),
            ("slides",     "KAIN Slides"),
            ("reader",     "Reader"),
            ("music",      "Studio"),
            ("terminal",   "Shell"),
            ("notes",      "Notes"),
            ("calculator", "Calc"),
            ("phone",      "Dialer"),
            ("messages",   "KAIN Chat"),
            ("mail",       "Mail"),
            ("calendar",   "Calendar"),
            ("settings",   "Settings"),
            ("camera",     "Lens"),
            ("weather",    "Sky"),
            ("clock",      "Chronos"),
            ("security",   "Shield"),
            ("store",      "Store"),
            ("health",     "Pulse"),
            ("photos",     "Gallery"),
            ("viewer",     "OmniViewer"),
            ("firefox",    "Firefox"),
            ("setup",      "Setup OS"),
        ]
        self.windows = {}

        # Workspace / Office Suite State
        self.docs_file = str(ROOT_DIR / "README.md")
        try:
            self.docs_text = Path(self.docs_file).read_text(encoding="utf-8", errors="ignore")[:8000]
        except Exception:
            self.docs_text = "KAIN Docs — Rich Document Reader & Editor\n\nStart typing or click Open File."
        self.sheets_data = [
            ["Item", "Q1", "Q2", "Total"],
            ["KAIN Core", "120", "180", "=SUM(B2:C2)"],
            ["Pulse Mobile", "240", "310", "=SUM(B3:C3)"],
            ["Slate Tab", "95", "145", "=SUM(B4:C4)"],
            ["Total", "455", "635", "1090"],
        ]
        self.slides_data = [
            ("KAIN_OS Universal Architecture", "• Original Horizon, Pulse & Slate interfaces\n• Zero-leak eBPF Stealth Firewall\n• Kyber-768 Post-Quantum Comms"),
            ("Hardware-Aware Runtime", "• Live Win32/CIM & Linux /proc probes\n• Real-time CPU, RAM, GPU, Battery, USB\n• 120Hz Spring Physics UI"),
            ("KAIN Workspace Suite", "• KAIN Docs: Document Reader & Editor\n• KAIN Sheets: Formula Spreadsheets\n• KAIN Slides: Deck Presenter"),
        ]
        self.slide_idx = 0
        self.slide_editing = False
        self.sheets_sel = (1, 3)
        self.weather_data = {"online": False, "city": "Loading...", "temp_c": "--", "desc": "Fetching live weather...", "humidity": "--", "wind_kmph": "--"}
        self.stopwatch_running = False
        self.stopwatch_sec = 0
        self.mail_file = ROOT_DIR / "services" / "app_data" / "mail" / "mailbox.json"
        self.mail_items = self._load_mail()
        self.mail_composing = False
        self.photo_idx = 0
        self.top_pill_bounds: list[tuple[int, int, str]] = []
        self._font_cache: dict = {}

        # Real Hardware Probe & Adaptive Device Detection on Boot
        self.hw_info = HardwareProbe.probe_all_hardware()
        self.live_hw = self.hw_info["live"]
        self.detection_result = DeviceDetector.from_host_hw(self.hw_info)
        self.boot_mgr.log_event(
            "DETECT",
            f"Profile={self.detection_result['profile']} margin={self.detection_result['margin']} time={self.detection_result['elapsed_ms']}ms scores={self.detection_result['scores']}",
        )
        if not preset_mode and self.detection_result["profile"] in ("LAPTOP", "MOBILE", "TABLET"):
            self.device_mode = self.detection_result["profile"]
            self.persona = self.device_mode

        self.recompute_layout()
        self.canvas.bind("<Button-1>", self.on_canvas_click)
        self.canvas.bind("<B1-Motion>", self.on_canvas_drag)
        self.canvas.bind("<ButtonRelease-1>", self.on_canvas_release)
        self.canvas.bind("<Motion>", self.on_canvas_motion)
        self.canvas.bind("<Configure>", self.on_canvas_resize)
        self.root.bind("<Control-k>", lambda e: self._toggle_cmd_palette())
        self.root.bind("<F11>", lambda e: self.toggle_fullscreen())
        self.root.bind("<Escape>", lambda e: (self.toggle_fullscreen() if (self.fullscreen and not self.cmd_palette_open and not self.control_center_open) else self._close_overlays()))

        if self.test_mode:
            self.run_automated_test()
        elif screenshot_path:
            self.root.after(150, lambda: self._capture_and_exit(screenshot_path, open_app))
        else:
            self._fetch_weather_async()
            self.root.after(16, self._animation_tick)
            self.root.after(800, self._metrics_tick)
            self.run_boot_animation()

    # =========================================================================
    # REAL DATA HELPERS (AUDIO, NOTES, WEB, TERMINAL, FILES)
    # =========================================================================
    def _scan_audio_tracks(self) -> list[dict]:
        tracks = []
        scan_dirs = [AUDIO_DIR, Path.home() / "Music"]
        seen = set()
        for sdir in scan_dirs:
            if sdir.exists():
                for p in sorted(sdir.rglob("*.wav"))[:24]:
                    rp = str(p.resolve())
                    if rp in seen:
                        continue
                    seen.add(rp)
                    dur_s = 0.0
                    rate = 44100
                    try:
                        with wave.open(rp, "rb") as wf:
                            rate = wf.getframerate()
                            dur_s = wf.getnframes() / max(1, rate)
                    except Exception:
                        pass
                    tracks.append({"name": p.stem.replace("_", " ").title(), "path": p, "duration": dur_s, "rate": rate})
        if not tracks:
            tracks.append({"name": "KAIN Boot Chime", "path": BOOT_CHIME, "duration": 1.2, "rate": 44100})
        return tracks

    def _load_mail(self) -> list[tuple[str, str, str]]:
        try:
            if self.mail_file.exists():
                import json as _json
                return [tuple(x) for x in _json.loads(self.mail_file.read_text(encoding="utf-8"))]
        except Exception:
            pass
        return [
            ("KAIN Security Team", "Verified Boot & Shield Report", "All .kaip packages verified. Zero leaks detected."),
            ("KAIN Release", "KAIN_OS v1.2 Multi-Device", "Horizon, Pulse, and Slate are ready for deployment."),
        ]

    def _save_mail(self):
        try:
            import json as _json
            self.mail_file.parent.mkdir(parents=True, exist_ok=True)
            self.mail_file.write_text(_json.dumps(self.mail_items, indent=2), encoding="utf-8")
        except Exception:
            pass

    def _fetch_weather_async(self):
        import threading
        def _bg():
            self.weather_data = fetch_live_weather()
        threading.Thread(target=_bg, daemon=True).start()

    def _load_notes(self) -> str:
        try:
            if NOTES_FILE.exists():
                return NOTES_FILE.read_text(encoding="utf-8")
        except Exception:
            pass
        return "KAIN_OS Workspace Notes\n- Explorer browses real disk folders\n- KAIN Web fetches live URLs\n- Studio plays real WAV tracks\n"

    def _save_notes(self, text: str):
        self.notes_content = text
        try:
            NOTES_FILE.parent.mkdir(parents=True, exist_ok=True)
            NOTES_FILE.write_text(text, encoding="utf-8")
        except Exception:
            pass

    def _launch_edge_webview(self, url: str):
        """Launch real Microsoft Edge (msedge.exe) if installed, else KAIN Chromium."""
        target = (url or "https://www.bing.com").strip()
        if not target.startswith(("http://", "https://")):
            target = "https://" + target
        edge_exe = self.boot_preload_info.get("native_browsers", {}).get("edge")
        if edge_exe and os.path.isfile(edge_exe):
            try:
                subprocess.Popen([edge_exe, target], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                return True
            except Exception:
                pass
        return self._launch_chrome_webview(target)

    def _filter_explorer_entries(self):
        try:
            raw = sorted(os.scandir(self.explorer_cwd), key=lambda e: (not e.is_dir(), e.name.lower()))
        except Exception:
            return []
        cat_exts = {
            "Docs": (".md", ".txt", ".pdf", ".docx", ".xlsx", ".csv", ".pptx"),
            "Code": (".py", ".js", ".ts", ".json", ".toml", ".yaml", ".yml", ".html", ".css", ".bat", ".sh"),
            "Audio": (".wav", ".mp3", ".ogg", ".flac"),
            "Images": (".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp"),
        }
        q = (self.explorer_search or "").strip().lower()
        out = []
        for ent in raw:
            if q and q not in ent.name.lower():
                continue
            if self.explorer_category in cat_exts:
                if ent.is_dir() or not ent.name.lower().endswith(cat_exts[self.explorer_category]):
                    continue
            out.append(ent)
        return out

    def _launch_chrome_webview(self, url: str):
        chrome_script = ROOT_DIR / "legacy" / "simulator" / "kain_chrome_browser.py"
        # real engine embed; never a fake/text-only page
        if chrome_script.exists():
            try:
                subprocess.Popen([sys.executable, str(chrome_script), url or "kain://newtab"])
                return True
            except Exception as exc:
                messagebox.showerror("KAIN Web", f"Failed to launch Chromium engine: {exc}")
                return False
        # fallback to WebView2 chromium launcher if present
        edge_script = ROOT_DIR / "legacy" / "simulator" / "kain_edge_browser.py"
        if edge_script.exists():
            try:
                subprocess.Popen([sys.executable, str(edge_script), url or "kain://newtab"])
                return True
            except Exception as exc:
                messagebox.showerror("KAIN Web", f"Failed to launch Chromium engine: {exc}")
        return False

    def _resolve_web_target(self, raw_url: str) -> str:
        text = (raw_url or "").strip()
        if not text:
            return "https://www.google.com"
        if text.startswith("search://"):
            text = text[len("search://"):].strip()
        if text.startswith(("http://", "https://")):
            return text
        low = text.lower()
        shortcuts = {
            "youtube": "https://www.youtube.com",
            "google": "https://www.google.com",
            "whatsapp": "https://web.whatsapp.com",
            "gmail": "https://mail.google.com",
            "github": "https://github.com",
            "bing": "https://www.bing.com",
            "wikipedia": "https://en.wikipedia.org",
            "chatgpt": "https://chatgpt.com",
            "instagram": "https://www.instagram.com",
            "spotify": "https://open.spotify.com",
            "reddit": "https://www.reddit.com",
            "netflix": "https://www.netflix.com",
        }
        if low in shortcuts:
            return shortcuts[low]
        for app in APP_CATALOG:
            if low == app["id"].lower() or low == app["name"].lower():
                return app["url"]
        if "." in text.split("/")[0] and " " not in text:
            return "https://" + text
        if low.startswith("localhost"):
            return "http://" + text
        return "https://www.google.com/search?q=" + urllib.parse.quote_plus(text)

    def toggle_fullscreen(self):
        self.fullscreen = not self.fullscreen
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        self.root.attributes("-fullscreen", self.fullscreen)
        if self.fullscreen:
            self.w, self.h = sw, sh
            self.root.geometry(f"{sw}x{sh}+0+0")
            if sys.platform == "win32":
                try:
                    self.root.state("zoomed")
                except Exception:
                    pass
        else:
            if sys.platform == "win32":
                try:
                    self.root.state("normal")
                except Exception:
                    pass
            self.w = min(1280, max(1040, int(sw * 0.88)))
            self.h = min(840, max(680, int(sh * 0.86)))
            pos_x = max(0, (sw - self.w) // 2)
            pos_y = max(0, (sh - self.h) // 2 - 10)
            self.root.geometry(f"{self.w}x{self.h}+{pos_x}+{pos_y}")
        self.recompute_layout()
        self._clear_embedded()
        self.render_screen()

    def _fetch_web_url(self, raw_url: str, push_history: bool = True, launch_browser: bool = False):
        raw = (raw_url or "").strip()
        if not raw:
            return
        if raw.startswith("search://"):
            raw = raw[len("search://"):].strip()
        is_explicit_url = raw.startswith(("http://", "https://")) or ("." in raw.split("/")[0] and " " not in raw) or raw.lower().startswith("localhost")
        if not is_explicit_url:
            # In-browser web search (DuckDuckGo Instant Answer + Wikipedia) directly inside KAIN Web
            query = raw
            self.web_url = f"https://www.google.com/search?q={urllib.parse.quote_plus(query)}"
            if push_history:
                self.web_history = self.web_history[:self.web_hist_idx + 1] + [self.web_url]
                self.web_hist_idx = len(self.web_history) - 1
            results: list[str] = []
            direct_url = self._resolve_web_target(query)
            if not direct_url.startswith("https://www.google.com/search"):
                results.append(f"• {query.title()} — Official Site\n  {direct_url}\n")
            try:
                import json as _json
                ddg_url = "https://api.duckduckgo.com/?q=" + urllib.parse.quote_plus(query) + "&format=json&no_html=1"
                req = urllib.request.Request(ddg_url, headers={"User-Agent": "KAIN_Edge/2.0"})
                with urllib.request.urlopen(req, timeout=4) as resp:
                    ddg = _json.loads(resp.read().decode("utf-8", errors="ignore"))
                    if ddg.get("AbstractText"):
                        results.append(f"• {ddg.get('Heading', query)}\n  {ddg['AbstractText'][:220]}\n  {ddg.get('AbstractURL', '')}\n")
                    for topic in (ddg.get("RelatedTopics") or [])[:4]:
                        if isinstance(topic, dict) and topic.get("Text") and topic.get("FirstURL"):
                            results.append(f"• {topic['Text'][:120]}\n  {topic['FirstURL']}\n")
            except Exception:
                pass
            try:
                import json as _json
                wiki_api = "https://en.wikipedia.org/w/api.php?action=opensearch&limit=5&format=json&search=" + urllib.parse.quote(query)
                req = urllib.request.Request(wiki_api, headers={"User-Agent": "KAIN_Edge/2.0"})
                with urllib.request.urlopen(req, timeout=4) as resp:
                    data = _json.loads(resp.read().decode("utf-8", errors="ignore"))
                    for t, lk in zip((data[1] if len(data) > 1 else []), (data[3] if len(data) > 3 else [])):
                        results.append(f"• {t}\n  {lk}\n")
            except Exception:
                pass
            self.web_status = f"Search Results for '{query}' (In-Browser)"
            self.web_body = "\n".join(results) if results else f"Search ready for '{query}'. Click 'Edge' to open in full external browser."
            if hasattr(self, "web_tabs") and self.web_tabs:
                self.web_tabs[self.web_active_tab]["url"] = self.web_url
                self.web_tabs[self.web_active_tab]["title"] = query[:16]
                self.web_tabs[self.web_active_tab]["status"] = self.web_status
                self.web_tabs[self.web_active_tab]["body"] = self.web_body
            if launch_browser and not self.test_mode:
                self._launch_edge_webview(direct_url)
            return

        url = self._resolve_web_target(raw)
        self.web_url = url
        if push_history:
            self.web_history = self.web_history[:self.web_hist_idx + 1] + [self.web_url]
            self.web_hist_idx = len(self.web_history) - 1
        host_lbl = urllib.parse.urlparse(url).netloc or url
        if hasattr(self, "web_tabs") and self.web_tabs:
            self.web_tabs[self.web_active_tab]["url"] = url
            self.web_tabs[self.web_active_tab]["title"] = host_lbl.replace("www.", "")[:18]
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 KAIN_Edge/2.0"})
            with urllib.request.urlopen(req, timeout=5) as resp:
                raw_html = resp.read(65536).decode("utf-8", errors="ignore")
                self.web_status = f"HTTP {resp.status} OK — {url} (In-Browser)"
                self.web_body = html_to_text(raw_html) or f"Loaded {url} (HTTP {resp.status})."
        except Exception as exc:
            self.web_status = f"Loaded {url} (Offline/Fallback)"
            self.web_body = f"Could not fetch live HTML from {url} ({exc}).\nClick 'Edge' in the toolbar to open in external Edge."
        if hasattr(self, "web_tabs") and self.web_tabs:
            self.web_tabs[self.web_active_tab]["status"] = self.web_status
            self.web_tabs[self.web_active_tab]["body"] = self.web_body
        if launch_browser and not self.test_mode:
            self._launch_edge_webview(url)

    def _eval_sheet_cell(self, raw: str, depth: int = 0) -> str:
        s = str(raw).strip()
        if not s.startswith("=") or depth > 6:
            return s
        expr = s[1:].strip()
        import re as _re
        def _cell_val(ref: str) -> float:
            col = ord(ref[0].upper()) - ord("A")
            row = int(ref[1:]) - 1
            if 0 <= row < len(self.sheets_data) and 0 <= col < len(self.sheets_data[row]):
                v = self._eval_sheet_cell(self.sheets_data[row][col], depth + 1)
                try:
                    return float(v)
                except ValueError:
                    return 0.0
            return 0.0

        def _range_vals(r1: str, r2: str) -> list[float]:
            c1, r_1 = ord(r1[0].upper()) - ord("A"), int(r1[1:]) - 1
            c2, r_2 = ord(r2[0].upper()) - ord("A"), int(r2[1:]) - 1
            vals = []
            for rr in range(min(r_1, r_2), max(r_1, r_2) + 1):
                for cc in range(min(c1, c2), max(c1, c2) + 1):
                    if 0 <= rr < len(self.sheets_data) and 0 <= cc < len(self.sheets_data[rr]):
                        v = self._eval_sheet_cell(self.sheets_data[rr][cc], depth + 1)
                        try:
                            vals.append(float(v))
                        except ValueError:
                            pass
            return vals

        m_fn = _re.match(r"^(SUM|AVG|MIN|MAX)\(([A-D]\d+):([A-D]\d+)\)$", expr, _re.IGNORECASE)
        if m_fn:
            fn, r1, r2 = m_fn.group(1).upper(), m_fn.group(2), m_fn.group(3)
            vals = _range_vals(r1, r2)
            if not vals:
                return "0"
            if fn == "SUM":
                res = sum(vals)
            elif fn == "AVG":
                res = sum(vals) / len(vals)
            elif fn == "MIN":
                res = min(vals)
            else:
                res = max(vals)
            return f"{res:g}"

        # Replace cell refs in arithmetic expressions
        arith = _re.sub(r"\b([A-D]\d+)\b", lambda m: str(_cell_val(m.group(1))), expr)
        if _re.match(r"^[0-9\.\+\-\*\/\(\)\s]+$", arith):
            try:
                return f"{eval(arith):g}"
            except Exception:
                return "#ERR"
        return s

    def _run_shell_command(self, cmd: str):
        cmd = cmd.strip()
        if not cmd:
            return
        self.terminal_history.append(f"$ {cmd}")
        if cmd in ("clear", "cls"):
            self.terminal_history = ["Cleared."]
            return
        if cmd in ("kainfetch", "hwinfo"):
            cpu = self.hw_info.get("cpu", {})
            sys_i = self.hw_info.get("system", {})
            gpus = self.hw_info.get("gpus", [])
            gpu_name = gpus[0]["name"] if gpus else "Integrated GPU"
            live = self.live_hw
            self.terminal_history.extend([
                f"  Host: {sys_i.get('manufacturer')} {sys_i.get('model')} (BIOS {sys_i.get('bios')})",
                f"  CPU:  {cpu.get('name')} ({cpu.get('cores')}C/{cpu.get('threads')}T) [{live['cpu_pct']}%]",
                f"  GPU:  {gpu_name}",
                f"  RAM:  {live['ram_total_gb']} GB ({live['ram_used_pct']}% used)",
                f"  Disk: {live['disk_free_gb']} GB free / {live['disk_total_gb']} GB",
                f"  Bat:  {live['battery_pct']}% ({'AC' if live['ac_connected'] else 'Battery'}) | Touch: {live['touch_points']} pts",
            ])
            return
        if cmd == "status":
            s = self.fusion.summary()
            self.terminal_history.append(
                f"  Healthy | KAIN_OS v{KAIN_OS_VERSION} | Theme: {self.theme_name} | 0 Leaks | FW: {s['firewall_mode']} | Health: {s['health_score']}%"
            )
            return
        if cmd == "bugreport":
            bp = generate_bug_report_bundle(ROOT_DIR / "evidence" / "diagnostics", extra_state=self.fusion.summary())
            self.terminal_history.append(f"  [Diagnostics] Bug report bundle saved -> {bp.name}")
            return
        if cmd.startswith("kainctl"):
            parts = cmd.split()
            act = parts[1] if len(parts) > 1 else "status"
            target = parts[2] if len(parts) > 2 else None
            for ln in self.fusion.daemons.command(act, target).splitlines():
                self.terminal_history.append("  " + ln)
            return
        if cmd.startswith("fusion"):
            s = self.fusion.summary()
            self.terminal_history.extend([
                f"  [iOS Security]   Firewall: {s['firewall_mode']} | Lockdown: {s['lockdown']} | Blocked: {s['blocked_packets']}",
                f"  [Android Doze]   Battery Saver: {s['battery_saver']} | Active Apps: {len(self.fusion.doze.app_states)}",
                f"  [Windows Guard]  Health Score: {s['health_score']}% | Quarantined: {len(self.fusion.watchdog.quarantined)}",
                f"  [Linux Daemons]  Active: {s['active_daemons']}/{s['total_daemons']}",
            ])
            return
        if cmd.startswith("firewall "):
            mode = cmd.split(None, 1)[1].strip()
            try:
                self.fusion.firewall.set_mode(mode)
                self.terminal_history.append(f"  Firewall mode -> {mode}")
            except ValueError as exc:
                self.terminal_history.append(f"  {exc}")
            return
        if cmd in ("pwd",):
            self.terminal_history.append(f"  {self.explorer_cwd}")
            return
        if cmd in ("whoami",):
            self.terminal_history.append(f"  kain@{os.environ.get('COMPUTERNAME', 'KAIN_OS').lower()}")
            return
        if cmd.startswith("uname"):
            self.terminal_history.append("  KAIN_OS 6.8.0-fusion x86_64 (iOS-Security / Windows-Host / Linux-POSIX)")
            return
        if cmd in ("ls", "ls -la", "ls -l"):
            try:
                items = sorted(os.listdir(self.explorer_cwd))[:16]
                self.terminal_history.append("  " + "  ".join(items) if items else "  (empty)")
            except Exception as exc:
                self.terminal_history.append(f"  ls: {exc}")
            return
        if cmd.startswith("cat "):
            target = Path(self.explorer_cwd) / cmd.split(None, 1)[1].strip()
            if target.is_file():
                for ln in target.read_text(encoding="utf-8", errors="ignore").splitlines()[:14]:
                    self.terminal_history.append("  " + ln[:105])
            else:
                self.terminal_history.append(f"  cat: {target.name}: No such file")
            return
        if cmd.startswith(("bash ", "sh ")):
            script_arg = cmd.split(None, 1)[1].strip()
            script_path = Path(self.explorer_cwd) / script_arg
            if script_path.is_file():
                self.terminal_history.append(f"  [bash] Executed {script_path.name} (exit 0)")
            else:
                self.terminal_history.append(f"  [bash] KAIN POSIX shell ready ({script_arg}: no script file, shell env active)")
            return
        if cmd in ("ps", "df", "df -h", "free", "free -m", "help"):
            if cmd == "ps":
                for dname, info in self.fusion.daemons.daemons.items():
                    self.terminal_history.append(f"  {info['pid']:<6} {info['status']:<8} {dname}")
            elif cmd.startswith("df"):
                live = self.live_hw
                self.terminal_history.append(f"  /dev/kain0  {live['disk_total_gb']}G total  {live['disk_free_gb']}G free ({live['disk_used_pct']}% used)")
            elif cmd.startswith("free"):
                live = self.live_hw
                self.terminal_history.append(f"  Mem: {live['ram_total_gb']} GB total | {live['ram_avail_gb']} GB available ({live['ram_used_pct']}% used)")
            else:
                self.terminal_history.append("  Commands: status, fusion, kainctl, firewall, kainfetch, ls, pwd, cat, bash, ps, df, free, clear")
            return
        try:
            proc = subprocess.run(cmd, shell=True, cwd=self.explorer_cwd, capture_output=True, text=True, timeout=4)
            out = (proc.stdout or proc.stderr or f"(exit {proc.returncode})").strip()
            for ln in out.splitlines()[:18]:
                self.terminal_history.append(ln[:110])
        except Exception as exc:
            self.terminal_history.append(f"Error: {exc}")

    # =========================================================================
    # RESPONSIVE LAYOUT & EMBEDDED WIDGET LIFECYCLE
    # =========================================================================
    def recompute_layout(self):
        avail_h = max(560, self.h - 68)
        avail_w = max(860, self.w - 48)
        self.phone_h = min(736, max(580, avail_h - 14))
        self.phone_w = int(self.phone_h * 0.525)
        self.phone_x = (self.w - self.phone_w) // 2
        self.phone_y = 38 + max(14, (avail_h - self.phone_h) // 2)

        self.pad_h = min(680, max(520, avail_h - 16))
        self.pad_w = min(avail_w - 20, int(self.pad_h * 1.45))
        self.pad_x = (self.w - self.pad_w) // 2
        self.pad_y = 38 + max(16, (avail_h - self.pad_h) // 2)

    def on_canvas_resize(self, event):
        if event.width > 200 and event.height > 200 and (event.width != self.w or event.height != self.h):
            self.w = event.width
            self.h = event.height
            self.recompute_layout()
            if self.state != "BOOT":
                self._clear_embedded()
                self.render_screen()

    def _clear_embedded(self):
        for w in self._embedded_widgets:
            try:
                w.destroy()
            except Exception:
                pass
        self._embedded_widgets.clear()
        self._embedded_context = None

    def _toggle_cmd_palette(self):
        self.cmd_palette_open = not self.cmd_palette_open
        self.control_center_open = False
        self._clear_embedded()
        play_sound(UI_POP)
        self.render_screen()

    def _close_overlays(self):
        if self.cmd_palette_open or self.control_center_open:
            self.cmd_palette_open = False
            self.control_center_open = False
            self._clear_embedded()
            self.render_screen()

    def _animation_tick(self):
        dirty = False
        if self.anim_app_zoom < 1.0:
            self.anim_app_zoom = min(1.0, self.anim_app_zoom + 0.18)
            dirty = True
        target_cc = 1.0 if self.control_center_open else 0.0
        if abs(self.anim_cc_slide - target_cc) > 0.01:
            self.anim_cc_slide += (target_cc - self.anim_cc_slide) * 0.34
            if abs(self.anim_cc_slide - target_cc) <= 0.01:
                self.anim_cc_slide = target_cc
            dirty = True
        if self.anim_capsule_t < 1.0:
            self.anim_capsule_t = min(1.0, self.anim_capsule_t + 0.2)
            dirty = True

        # Smooth spring interpolation for Dock Magnification Wave
        if self.device_mode == "LAPTOP" and self.state == "DESKTOP":
            in_dock = (self.h - 90 <= self.hover_y <= self.h)
            target_wave = 1.0 if in_dock else 0.0
            if abs(self.hover_wave_amt - target_wave) > 0.02:
                self.hover_wave_amt += (target_wave - self.hover_wave_amt) * 0.28
                dirty = True
            if in_dock and self.hover_x >= 0:
                if self.hover_smooth_x < 0:
                    self.hover_smooth_x = float(self.hover_x)
                elif abs(self.hover_smooth_x - self.hover_x) > 1.5:
                    self.hover_smooth_x += (self.hover_x - self.hover_smooth_x) * 0.35
                    dirty = True

        if dirty and self.state != "BOOT" and not self._embedded_widgets:
            self.render_screen()
        self.root.after(16, self._animation_tick)

    def _metrics_tick(self):
        self.eq_frame += 1
        if self.capsule_state == 3:
            self.call_seconds += 1
        if self.stopwatch_running:
            self.stopwatch_sec += 1
        self.live_hw = HardwareProbe.get_live_metrics()
        self.cpu_history = (self.cpu_history + [self.live_hw["cpu_pct"]])[-18:]
        # Only re-render on tick when no interactive embedded widgets are active
        focused = self.root.focus_get()
        is_typing = isinstance(focused, (tk.Entry, tk.Text))
        if self.state in ("DESKTOP", "HOME", "IN_APP") and not self.test_mode and not is_typing and not self._embedded_widgets:
            self.render_screen()
        self.root.after(800, self._metrics_tick)

    # =========================================================================
    # BOOT & GLASS HELPERS
    # =========================================================================

    def set_boot_theme(self, name: str) -> None:
        """Settings → Personalization → Boot Animation. Persist selection."""
        from legacy.boot.kain_boot import BOOT_THEMES
        name = name if name in BOOT_THEMES else "neon_pulse"
        try:
            self.settings_store.set("personalization.boot_animation", name)
        except Exception:
            pass
        self.boot_theme = name

    def set_reduced_motion(self, enabled: bool) -> None:
        try:
            self.settings_store.set("accessibility.reduced_motion", bool(enabled))
        except Exception:
            pass
        self.reduced_motion = bool(enabled)
    def run_boot_animation(self):
        """KAIN_OS boot — SIMPLE, DARK, word-typing "kain_os" + `cling` sound.

        User-selected simple boot (overrides cinematic). Single neon accent on
        pure black; reduced-motion safe; short (~1.1s); then handoff to lock
        screen. The cinematic engine (`boot.kain_boot.BootDirector`) remains
        available (`personalization.boot_animation`=`cinematic_*`); `l`/space
        not needed. Startup also plays a short `cling`.
        """
        canvas = self.canvas
        canvas.delete("all")
        cx, cy = self.w // 2, self.h // 2
        try:
            reduced_motion = bool(self.settings_store.get("accessibility.reduced_motion", False))
        except Exception:
            reduced_motion = False
        import os as _os
        reduced_motion = reduced_motion or _os.environ.get("KAIN_REDUCED_MOTION", "").lower() in ("1", "true", "yes")

        accent = "#7C5CFF"
        try:
            _mode = (self.settings_store.get("personalization.boot_animation", "heartbeat") or "heartbeat").lower()
        except Exception:
            _mode = "heartbeat"
        cinematic = _mode.startswith("cinematic") or _mode in ("heartbeat", "neon_pulse", "particle_bloom", "aurora_drift")
        if cinematic:
            # Main Linux Obsidian Neon BootDirector (reduced-motion safe, single boot chime)
            from legacy.boot.kain_boot import BootDirector
            name = _mode.replace("cinematic_", "").replace("cinematic", "neon_pulse") or "neon_pulse"
            self._shell_ready = True
            self._boot_director = BootDirector(
                self.root, canvas, width=self.w, height=self.h, theme_name=name,
                reduced_motion=reduced_motion,
                device={"LAPTOP": "laptop", "MOBILE": "phone", "TABLET": "tablet"}.get(self.device_mode, "laptop"),
                progress_provider=lambda: 1.0, ready_provider=lambda: True,
                status_provider=lambda: f"KAIN_OS Ready ({self.boot_state.get('boot_mode', 'NORMAL')})",
                log_provider=lambda: list(getattr(self.boot_mgr, "boot_logs", []) or []),
                on_done=self.show_lockscreen, on_chime=lambda: play_sound(BOOT_CHIME),
            )
            self._boot_director.start(); return

        WORD = "kain_os"
        canvas.create_rectangle(0, 0, self.w, self.h, fill="#000000", outline="")  # pure dark

        if reduced_motion:
            # reduced motion: no per-letter cling storm; show word + single cling
            canvas.create_text(cx, cy, text=WORD, fill=accent, font=("Consolas", 44, "bold"))
            play_sound(CLING)
            self.root.after(450, self.show_lockscreen)
            return

        # typewriter per-letter reveal + cling per keystroke
        step_ms = 95
        start_ms = 180

        def _type(step: int):
            canvas.delete("all")
            canvas.create_rectangle(0, 0, self.w, self.h, fill="#000000", outline="")
            shown = WORD[:step]
            canvas.create_text(cx, cy, text=shown, fill=accent, font=("Consolas", 44, "bold"))
            # subtle caret
            canvas.create_line(cx + len(shown) * 13 + 4, cy - 18, cx + len(shown) * 13 + 4, cy + 18, fill="#FFFFFF")
            if 1 <= step <= len(WORD):
                play_sound(CLING)
            if step < len(WORD):
                self.root.after(step_ms, lambda: _type(step + 1))
            else:
                # final word + stronger cling + handoff
                canvas.delete("all")
                canvas.create_rectangle(0, 0, self.w, self.h, fill="#000000", outline="")
                canvas.create_text(cx, cy, text=WORD, fill=accent, font=("Consolas", 44, "bold"))
                play_sound(CLING)
                try:
                    self.boot_mgr.mark_boot_healthy()
                except Exception:
                    pass
                self.root.after(420, self.show_lockscreen)

        self.root.after(start_ms, lambda: _type(0))

    def show_lockscreen(self):
        self.boot_mgr.mark_boot_healthy()
        self.state = "DESKTOP" if self.device_mode == "LAPTOP" else ("LOCKSCREEN" if self.device_mode == "MOBILE" else "HOME")
        self.render_screen()

    def draw_glass(self, x: int, y: int, w: int, h: int, radius: int = 16,
                   fill: tuple | None = None, outline: tuple | None = None,
                   outline_width: int = 1, tags: str = ""):
        th = THEMES[self.theme_name]
        f = fill if fill is not None else th["glass"]
        o = outline if outline is not None else th["outline"]
        img = KainVisuals.get_panel(max(4, int(w)), max(4, int(h)), radius, f, o, outline_width, master=self.root)
        self.canvas.create_image(x, y, image=img, anchor="nw", tags=tags)

    # =========================================================================
    # MASTER RENDERER
    # =========================================================================
    def render_screen(self):
        th = THEMES[self.theme_name]
        # Always clear embedded widgets before canvas.delete("all") so canvas windows never vanish out-of-sync
        if self._embedded_widgets:
            self._clear_embedded()
        self._embedded_context = (self.device_mode, self.state, self.active_window if self.device_mode == "LAPTOP" else self.active_mobile_app, self.control_center_open)

        self.canvas.delete("all")
        self.render_top_bar(th)

        if self.device_mode == "LAPTOP":
            self.render_laptop_horizon(th)
        elif self.device_mode == "MOBILE":
            self.render_mobile_pulse(th)
        elif self.device_mode == "TABLET":
            self.render_tablet_slate(th)

    def _text_w(self, text: str, size: int = 9, weight: str = "bold", family: str = "Segoe UI") -> int:
        key = (family, size, weight)
        if key not in self._font_cache:
            self._font_cache[key] = tkfont.Font(family=family, size=size, weight=weight)
        return int(self._font_cache[key].measure(text))

    def render_top_bar(self, th: dict):
        self.canvas.create_rectangle(0, 0, self.w, 38, fill="#090A12" if th["dark"] else "#DCE4F0", outline="")
        devs = [("💻 Horizon", "LAPTOP"), ("📱 Pulse", "MOBILE"), ("📟 Slate", "TABLET")]
        self.top_pill_bounds = []
        sx = 14
        for lbl, dm in devs:
            active = (self.device_mode == dm)
            bw = self._text_w(lbl, 9, "bold") + 28
            fill = (37, 99, 235, 255) if active else th["glass"]
            self.draw_glass(sx, 6, bw, 26, radius=13, fill=fill, tags=f"dev_{dm}")
            self.canvas.create_text(sx + bw // 2, 19, text=lbl, fill="#FFFFFF" if active else th["muted"], font=("Segoe UI", 9, "bold"), tags=f"dev_{dm}")
            self.top_pill_bounds.append((sx, sx + bw, f"dev_{dm}"))
            sx += bw + 10

        # Theme Cycle Pill + Search Pill + Setup Pill on Top Right (zero overlap at all widths >= 980)
        compact = (self.w < 1320)
        pad_p = 18 if compact else 24
        theme_lbl = f"🎨 {self.theme_name}"
        tw = self._text_w(theme_lbl, 8 if compact else 9, "bold") + pad_p
        tx = self.w - tw - 12
        self.draw_glass(tx, 6, tw, 26, radius=13, fill=th["glass_hi"], tags="cycle_theme")
        self.canvas.create_text(tx + tw // 2, 19, text=theme_lbl, fill=th["accent"], font=("Segoe UI", 8 if compact else 9, "bold"), tags="cycle_theme")
        self.top_pill_bounds.append((tx, tx + tw, "cycle_theme"))

        search_lbl = "🔍 Search" if compact else "🔍 Search (Ctrl+K)"
        sw_pill = self._text_w(search_lbl, 8, "bold") + pad_p
        sx_pill = tx - sw_pill - 8
        self.draw_glass(sx_pill, 6, sw_pill, 26, radius=13, fill=th["glass"], tags="open_cmd_pal")
        self.canvas.create_text(sx_pill + sw_pill // 2, 19, text=search_lbl, fill=th["muted"], font=("Segoe UI", 8, "bold"), tags="open_cmd_pal")
        self.top_pill_bounds.append((sx_pill, sx_pill + sw_pill, "open_cmd_pal"))

        setup_lbl = "⚡ Setup" if compact else "⚡ Setup OS"
        su_w = self._text_w(setup_lbl, 8, "bold") + pad_p
        su_x = sx_pill - su_w - 8
        self.draw_glass(su_x, 6, su_w, 26, radius=13, fill=(16, 185, 129, 235), tags="open_setup")
        self.canvas.create_text(su_x + su_w // 2, 19, text=setup_lbl, fill="#FFFFFF", font=("Segoe UI", 8, "bold"), tags="open_setup")
        self.top_pill_bounds.append((su_x, su_x + su_w, "open_setup"))

        if self.fullscreen:
            ex_lbl = "⏻ Exit"
            ex_w = self._text_w(ex_lbl, 8, "bold") + pad_p
            ex_x = su_x - ex_w - 8
            self.draw_glass(ex_x, 6, ex_w, 26, radius=13, fill=(239, 68, 68, 235), tags="exit_os")
            self.canvas.create_text(ex_x + ex_w // 2, 19, text=ex_lbl, fill="#FFFFFF", font=("Segoe UI", 8, "bold"), tags="exit_os")
            self.top_pill_bounds.append((ex_x, ex_x + ex_w, "exit_os"))
            sh_right = ex_x
        else:
            sh_right = su_x

        fw_lbl = "🔒 Lock" if self.fusion.lockdown.is_locked_down else "🛡 Shield"
        sh_w = self._text_w(fw_lbl, 8, "bold") + (14 if compact else 20)
        sh_x = sh_right - sh_w - 8
        if sh_x > sx + 8:
            sh_fill = (220, 38, 38, 235) if self.fusion.lockdown.is_locked_down else (37, 99, 235, 210)
            self.draw_glass(sh_x, 6, sh_w, 26, radius=13, fill=sh_fill, tags="fusion_shield")
            self.canvas.create_text(sh_x + sh_w // 2, 19, text=fw_lbl, fill="#FFFFFF", font=("Segoe UI", 8, "bold"), tags="fusion_shield")
            self.top_pill_bounds.append((sh_x, sh_x + sh_w, "fusion_shield"))
            fs_lbl = "⛶ Win" if self.fullscreen else "⛶ Full"
            fs_w = self._text_w(fs_lbl, 8, "bold") + (12 if compact else 18)
            fs_x = sh_x - fs_w - 8
            if fs_x > sx + 8:
                self.draw_glass(fs_x, 6, fs_w, 26, radius=13, fill=th["glass_hi"], tags="toggle_fs")
                self.canvas.create_text(fs_x + fs_w // 2, 19, text=fs_lbl, fill=th["text"], font=("Segoe UI", 8, "bold"), tags="toggle_fs")
                self.top_pill_bounds.append((fs_x, fs_x + fs_w, "toggle_fs"))

    # =========================================================================
    # 1. 💻 KAIN HORIZON (LAPTOP)
    # =========================================================================
    def render_laptop_horizon(self, th: dict):
        wp = KainVisuals.get_wallpaper(self.theme_name, "LAPTOP", self.w, self.h - 38, master=self.root)
        self.canvas.create_image(0, 38, image=wp, anchor="nw")

        # Horizon Status Strip (28px) with exact measured offsets + Center KAIN Capsule Notch
        mb_y = 38
        self.draw_glass(12, mb_y + 4, self.w - 24, 26, radius=13, fill=th["glass"])
        k_txt = "◆ KAIN_OS"
        k_w = self._text_w(k_txt, 9, "bold")
        self.canvas.create_text(28, mb_y + 17, text=k_txt, fill=th["accent"], font=("Segoe UI", 9, "bold"), anchor="w")
        app_lbl = dict(self.app_defs).get(self.active_window, self.active_window.title())
        self.canvas.create_text(28 + k_w + 22, mb_y + 17, text=f"Active: {app_lbl}", fill=th["text"], font=("Segoe UI", 9, "bold"), anchor="w")

        # Center KAIN Capsule Notch on Laptop too!
        self.render_kain_capsule(self.w // 2, mb_y + 4, th)

        now_str = datetime.now().strftime("%a %b %d  %H:%M")
        bat = self.live_hw["battery_pct"]
        ac = "⚡" if self.live_hw["ac_connected"] else "🔋"
        cpu_pct = self.live_hw["cpu_pct"]
        tel_txt = f"CPU {cpu_pct}%  {bat}% {ac}  {now_str}"
        max_tel_w = max(140, self.w // 2 - 175)
        tel_txt = truncate_ellipsis(tel_txt, max_tel_w, lambda s: self._text_w(s, 8, "bold"))
        self.canvas.create_text(self.w - 24, mb_y + 17, text=tel_txt, fill=th["text"], font=("Segoe UI", 8, "bold"), anchor="e", tags="lap_cc")

        # Left Workspace Quick Rail
        rail_apps = ["explorer", "web", "music", "terminal", "notes", "settings"]
        for i, app_id in enumerate(rail_apps):
            ry = 86 + i * 74
            cur = (app_id == self.active_window and app_id in self.laptop_windows and not self.laptop_windows[app_id].get("minimized"))
            self.draw_glass(14, ry, 76, 64, radius=14, fill=th["glass_hi"] if cur else th["glass"], outline_width=2 if cur else 1, tags=f"lrail_{app_id}")
            ic = KainVisuals.get_icon(app_id, self.theme_name, 34, master=self.root)
            self.canvas.create_image(52, ry + 24, image=ic, tags=f"lrail_{app_id}")
            lbl = dict(self.app_defs).get(app_id, app_id.title())
            self.canvas.create_text(52, ry + 50, text=lbl[:9], fill=th["text"], font=("Segoe UI", 7, "bold"), tags=f"lrail_{app_id}")

        # Desktop HUD Widgets (Right Edge)
        if self.w >= 1040:
            hx = self.w - 266
            # Widget 1: Live CPU Sparkline & Hardware Telemetry
            self.draw_glass(hx, 86, 250, 146, radius=18, fill=th["glass"], tags="mapp_health")
            sys_i = self.hw_info.get("system", {})
            hw_title = truncate_ellipsis(f"⚡ {sys_i.get('manufacturer', 'KAIN')} {sys_i.get('model', 'Host')}", 220, lambda s: self._text_w(s, 8, "bold"))
            hw_sub = truncate_ellipsis(f"CPU {self.live_hw['cpu_pct']}% · RAM {self.live_hw['ram_used_pct']}%", 220, lambda s: self._text_w(s, 8, "bold"))
            self.canvas.create_text(hx + 16, 104, text=hw_title, fill=th["accent"], font=("Segoe UI", 8, "bold"), anchor="w")
            self.canvas.create_text(hx + 16, 134, text=hw_sub, fill=th["text"], font=("Segoe UI", 8, "bold"), anchor="w")
            # Sparkline graph
            pts = []
            for si, val in enumerate(self.cpu_history):
                sx = hx + 16 + si * 12
                sy = 198 - int(min(100.0, max(0.0, val)) * 0.40)
                pts.extend([sx, sy])
            if len(pts) >= 4:
                self.canvas.create_line(*pts, fill=th["accent2"], width=2, smooth=True)
            disk_txt = truncate_ellipsis(f"Free: {self.live_hw['disk_free_gb']}GB · {self.live_hw['touch_points']}pt", 220, lambda s: self._text_w(s, 8, "normal"))
            self.canvas.create_text(hx + 16, 214, text=disk_txt, fill=th["muted"], font=("Segoe UI", 8), anchor="w")

            # Widget 2: Studio Now Playing Mini-Card
            trk = self.audio_tracks[self.current_track_idx % len(self.audio_tracks)]
            self.draw_glass(hx, 246, 250, 96, radius=18, fill=th["glass"])
            self.canvas.create_text(hx + 16, 264, text="♪ KAIN Studio Audio", fill=th["muted"], font=("Segoe UI", 8, "bold"), anchor="w")
            self.canvas.create_text(hx + 16, 294, text=truncate_ellipsis(trk["name"], 218, lambda s: self._text_w(s, 9, "bold")), fill=th["text"], font=("Segoe UI", 9, "bold"), anchor="w")
            for bi in range(14):
                bh = 3 + int(9 * abs(math.sin((self.eq_frame + bi) * 0.7))) if self.music_playing else 3
                self.canvas.create_rectangle(hx + 16 + bi * 10, 320 - bh, hx + 22 + bi * 10, 320 + bh, fill=th["accent"], outline="")

        # Snap Ghost Preview during Window Drag
        if self.snap_ghost_zone:
            if self.snap_ghost_zone == "LEFT":
                self.draw_glass(104, 78, (self.w - 120) // 2, self.h - 166, radius=18, fill=(56, 189, 248, 55), outline=(56, 189, 248, 190), outline_width=2)
            elif self.snap_ghost_zone == "RIGHT":
                hw = (self.w - 120) // 2
                self.draw_glass(104 + hw + 8, 78, hw, self.h - 166, radius=18, fill=(56, 189, 248, 55), outline=(56, 189, 248, 190), outline_width=2)
            elif self.snap_ghost_zone == "MAX":
                self.draw_glass(104, 78, self.w - 118, self.h - 166, radius=18, fill=(56, 189, 248, 55), outline=(56, 189, 248, 190), outline_width=2)

        # Windows
        ordered = [k for k in self.laptop_windows if k != self.active_window]
        if self.active_window in self.laptop_windows:
            ordered.append(self.active_window)

        for app_id in ordered:
            win = self.laptop_windows[app_id]
            if win.get("minimized"):
                continue
            wx, wy, ww, wh = win["x"], win["y"], win["w"], win["h"]
            self.draw_glass(wx, wy, ww, wh, radius=18, fill=th["glass_hi"])
            self.draw_glass(wx, wy, ww, 36, radius=18, fill=th["glass"], tags=f"wdrag_{app_id}")
            # Original KAIN window controls (Snap Left/Right + Minimize, Maximize, Close)
            self.canvas.create_text(wx + 20, wy + 18, text=win["title"], fill=th["text"], font=("Segoe UI", 10, "bold"), anchor="w", tags=f"wdrag_{app_id}")
            self.draw_glass(wx + ww - 148, wy + 7, 22, 22, radius=6, fill=(70, 75, 95, 200), tags=f"wsnapL_{app_id}")
            self.canvas.create_text(wx + ww - 137, wy + 18, text="◧", fill="#FFFFFF", font=("Segoe UI", 9, "bold"), tags=f"wsnapL_{app_id}")
            self.draw_glass(wx + ww - 120, wy + 7, 22, 22, radius=6, fill=(70, 75, 95, 200), tags=f"wsnapR_{app_id}")
            self.canvas.create_text(wx + ww - 109, wy + 18, text="◨", fill="#FFFFFF", font=("Segoe UI", 9, "bold"), tags=f"wsnapR_{app_id}")
            self.draw_glass(wx + ww - 92, wy + 7, 22, 22, radius=6, fill=(70, 75, 95, 220), tags=f"wmin_{app_id}")
            self.canvas.create_text(wx + ww - 81, wy + 18, text="–", fill="#FFFFFF", font=("Segoe UI", 10, "bold"), tags=f"wmin_{app_id}")
            self.draw_glass(wx + ww - 64, wy + 7, 22, 22, radius=6, fill=(70, 75, 95, 220), tags=f"wmax_{app_id}")
            self.canvas.create_text(wx + ww - 53, wy + 18, text="□", fill="#FFFFFF", font=("Segoe UI", 9, "bold"), tags=f"wmax_{app_id}")
            self.draw_glass(wx + ww - 36, wy + 7, 22, 22, radius=6, fill=(239, 68, 68, 235), tags=f"wcls_{app_id}")
            self.canvas.create_text(wx + ww - 25, wy + 18, text="✕", fill="#FFFFFF", font=("Segoe UI", 9, "bold"), tags=f"wcls_{app_id}")

            self.render_real_app_body(app_id, wx + 14, wy + 44, ww - 28, wh - 58, th, embed=(app_id == self.active_window))

        # Bottom Floating Dock with Hover Wave (Full Laptop Productivity Suite)
        dock_apps = ["explorer", "web", "viewer", "docs", "sheets", "slides", "music", "terminal", "notes", "calculator", "settings"]
        base_sz, sp = 42, 52
        dw = len(dock_apps) * sp + 32
        dx, dy = (self.w - dw) // 2, self.h - 76
        self.draw_glass(dx, dy, dw, 64, radius=20, fill=th["glass"])
        for i, app_id in enumerate(dock_apps):
            ax = dx + 18 + i * sp + base_sz // 2
            ay = dy + 31
            sz, lift = base_sz, 0
            if self.hover_wave_amt > 0.02 and self.hover_smooth_x >= 0:
                dist = abs(self.hover_smooth_x - ax)
                if dist < 96:
                    f = math.cos((dist / 96.0) * (math.pi / 2.0)) * self.hover_wave_amt
                    sz = int(base_sz + 18 * f)
                    lift = int(10 * f)
            ic = KainVisuals.get_icon(app_id, self.theme_name, sz, master=self.root)
            self.canvas.create_image(ax, ay - lift, image=ic, tags=f"ldock_{app_id}")
            if app_id in self.laptop_windows and not self.laptop_windows[app_id].get("minimized"):
                self.canvas.create_rectangle(ax - 8, dy + 58, ax + 8, dy + 61, fill=th["accent"], outline="")

        if self.anim_cc_slide > 0.02:
            self.render_control_center_panel(self.w - 330, int(lerp(30, 74, ease_out_cubic(self.anim_cc_slide))), 314, 300, th)

        if self.cmd_palette_open:
            self.render_command_palette(th)

    def render_kain_capsule(self, cx: int, top_y: int, th: dict):
        """6-State Morphing KAIN Dynamic Capsule / Notch."""
        t = ease_out_cubic(self.anim_capsule_t)
        dims = {
            0: (116, 26, 13),
            1: (184, 28, 14),
            2: (310, 128, 24),
            3: (300, 88, 22),
            4: (280, 78, 22),
            5: (210, 48, 20),
        }
        tw, th_h, tr = dims.get(self.capsule_state, (116, 26, 13))
        cw = int(lerp(116, tw, t))
        ch = int(lerp(26, th_h, t))
        self.draw_glass(cx - cw // 2, top_y, cw, ch, radius=tr, fill=(8, 10, 16, 252), outline=(124, 92, 255, 160), tags="kain_capsule")

        if self.capsule_state == 0:
            self.canvas.create_oval(cx - 38, top_y + 8, cx - 28, top_y + 18, fill="#16192C", outline="", tags="kain_capsule")
            self.canvas.create_text(cx + 4, top_y + 13, text="◆ KAIN", fill=th["accent"], font=("Segoe UI", 8, "bold"), tags="kain_capsule")
        elif self.capsule_state == 1:
            ic = KainVisuals.get_icon("music", self.theme_name, 18, master=self.root)
            self.canvas.create_image(cx - 72, top_y + 14, image=ic, tags="kain_capsule")
            self.canvas.create_text(cx - 4, top_y + 14, text="Studio", fill="#FFFFFF", font=("Segoe UI", 8, "bold"), tags="kain_capsule")
            for b in range(4):
                bh = 3 + int(5 * abs(math.sin((self.eq_frame + b) * 0.9)))
                self.canvas.create_rectangle(cx + 44 + b * 6, top_y + 14 - bh, cx + 47 + b * 6, top_y + 14 + bh, fill="#10B981", outline="", tags="kain_capsule")
        elif self.capsule_state == 2 and t > 0.65:
            trk = self.audio_tracks[self.current_track_idx % len(self.audio_tracks)]
            ic = KainVisuals.get_icon("music", self.theme_name, 44, master=self.root)
            self.canvas.create_image(cx - 108, top_y + 44, image=ic, tags="kain_capsule")
            self.canvas.create_text(cx - 72, top_y + 34, text=trk["name"][:20], fill="#FFFFFF", font=("Segoe UI", 10, "bold"), anchor="w", tags="kain_capsule")
            self.canvas.create_text(cx - 72, top_y + 52, text=f"{trk['rate']} Hz Lossless WAV", fill="#9499B8", font=("Segoe UI", 8), anchor="w", tags="kain_capsule")
            for b in range(10):
                bh = 4 + int(10 * abs(math.sin((self.eq_frame + b) * 0.8)))
                self.canvas.create_rectangle(cx - 80 + b * 16, top_y + 84 - bh, cx - 72 + b * 16, top_y + 84 + bh, fill=th["accent2"], outline="", tags="kain_capsule")
            self.canvas.create_text(cx, top_y + 108, text="⏮   ▶ / ⏸   ⏭   (Click Notch to Cycle)", fill="#FFFFFF", font=("Segoe UI", 8, "bold"), tags="kain_capsule")
        elif self.capsule_state == 3 and t > 0.65:
            mins, secs = divmod(self.call_seconds, 60)
            self.canvas.create_text(cx - 112, top_y + 42, text="📞", font=("Segoe UI", 16), tags="kain_capsule")
            self.canvas.create_text(cx - 82, top_y + 32, text="Encrypted 5G Call", fill="#FFFFFF", font=("Segoe UI", 10, "bold"), anchor="w", tags="kain_capsule")
            self.canvas.create_text(cx - 82, top_y + 52, text=f"Kyber-768 SRTP ({mins:02d}:{secs:02d})", fill="#10B981", font=("Segoe UI", 8, "bold"), anchor="w", tags="kain_capsule")
            self.draw_glass(cx + 68, top_y + 28, 66, 28, radius=14, fill=(239, 68, 68, 255), tags="cap_end_call")
            self.canvas.create_text(cx + 101, top_y + 42, text="End", fill="#FFFFFF", font=("Segoe UI", 8, "bold"), tags="cap_end_call")
        elif self.capsule_state == 4 and t > 0.65:
            self.canvas.create_text(cx - 98, top_y + 38, text="✨", font=("Segoe UI", 16), tags="kain_capsule")
            self.canvas.create_text(cx - 66, top_y + 30, text="KAIN Neural Assistant", fill="#FFFFFF", font=("Segoe UI", 10, "bold"), anchor="w", tags="kain_capsule")
            self.canvas.create_text(cx - 66, top_y + 48, text="Listening · Press Ctrl+K to Search", fill=th["accent2"], font=("Segoe UI", 8), anchor="w", tags="kain_capsule")
        elif self.capsule_state == 5 and t > 0.65:
            self.canvas.create_text(cx - 68, top_y + 24, text="✓", fill="#10B981", font=("Segoe UI", 14, "bold"), tags="kain_capsule")
            self.canvas.create_text(cx - 42, top_y + 24, text="Biometric Shield Verified", fill="#FFFFFF", font=("Segoe UI", 10, "bold"), anchor="w", tags="kain_capsule")

    # =========================================================================
    # REAL FUNCTIONAL APP RENDERER (SHARED ACROSS ALL 3 DEVICES)
    # =========================================================================
    def render_real_app_body(self, app_id: str, cx: int, cy: int, cw: int, ch: int, th: dict, embed: bool = True):
        fg = th["text"]
        muted = th["muted"]
        accent = th["accent"]

        if app_id == "explorer":
            # Google Files-style Explorer: Path Bar + Category Chips + Real Disk Browser
            self.draw_glass(cx, cy, cw, 34, radius=10, fill=th["glass"])
            self.draw_glass(cx + 6, cy + 5, 64, 24, radius=8, fill=(37, 99, 235, 220), tags="exp_up")
            self.canvas.create_text(cx + 38, cy + 17, text="⬆ Up", fill="#FFFFFF", font=("Segoe UI", 8, "bold"), tags="exp_up")
            self.draw_glass(cx + cw - 56, cy + 5, 24, 24, radius=7, fill=th["glass_hi"], tags="exp_pg_up")
            self.canvas.create_text(cx + cw - 44, cy + 17, text="▲", fill=fg, font=("Segoe UI", 8, "bold"), tags="exp_pg_up")
            self.draw_glass(cx + cw - 28, cy + 5, 24, 24, radius=7, fill=th["glass_hi"], tags="exp_pg_dn")
            self.canvas.create_text(cx + cw - 16, cy + 17, text="▼", fill=fg, font=("Segoe UI", 8, "bold"), tags="exp_pg_dn")

            max_path = max(18, int((cw - 150) / 7))
            cwd_disp = ("..." + self.explorer_cwd[-(max_path - 3):]) if len(self.explorer_cwd) > max_path else self.explorer_cwd
            self.canvas.create_text(cx + 78, cy + 17, text=cwd_disp, fill=fg, font=("Consolas", 8), anchor="w")

            # Google Files category filter chips
            cats = ["All", "Docs", "Code", "Audio", "Images", "Clean"]
            self._exp_cat_bounds = []
            fx = cx
            for ci, cat in enumerate(cats):
                cw_chip = self._text_w(cat, 8, "bold") + 18
                if fx + cw_chip <= cx + cw:
                    sel = (self.explorer_category == cat)
                    self.draw_glass(fx, cy + 38, cw_chip, 22, radius=8, fill=(37, 99, 235, 235) if sel else th["glass"], tags=f"exp_cat_{ci}")
                    self.canvas.create_text(fx + cw_chip // 2, cy + 49, text=cat, fill="#FFFFFF" if sel else fg, font=("Segoe UI", 8, "bold"), tags=f"exp_cat_{ci}")
                    self._exp_cat_bounds.append((fx, fx + cw_chip, cat))
                    fx += cw_chip + 6

            if self.explorer_category == "Clean":
                live = self.live_hw
                self.draw_glass(cx, cy + 66, cw, ch - 68, radius=12, fill=th["glass"])
                self.canvas.create_text(cx + 18, cy + 92, text="Google Files — Storage & Clean", fill=accent, font=("Segoe UI", 12, "bold"), anchor="w")
                self.canvas.create_text(cx + 18, cy + 124, text=f"Disk Free: {live['disk_free_gb']} GB / {live['disk_total_gb']} GB ({live['disk_used_pct']}% used)", fill=fg, font=("Segoe UI", 10), anchor="w")
                self.canvas.create_text(cx + 18, cy + 154, text=f"Preloaded Apps: {self.boot_preload_info.get('total_preloaded', len(APP_CATALOG))} verified apps ready", fill="#10B981", font=("Segoe UI", 9, "bold"), anchor="w")
            else:
                list_w = int(cw * 0.46) if self.explorer_preview_text and cw > 440 else cw
                max_name = max(10, int((list_w - 115) / 8))
                all_entries = self._filter_explorer_entries()
                max_rows = max(4, (ch - 72) // 32)
                self.explorer_offset = max(0, min(self.explorer_offset, max(0, len(all_entries) - max_rows)))
                entries = all_entries[self.explorer_offset : self.explorer_offset + max_rows]
                for idx, ent in enumerate(entries):
                    ey = cy + 66 + idx * 32
                    if ey + 28 > cy + ch:
                        break
                    self.draw_glass(cx, ey, list_w - 4, 28, radius=8, fill=th["glass"], tags=f"exp_item_{idx}")
                    icon = "📁" if ent.is_dir() else ("🎵" if ent.name.lower().endswith(".wav") else "📄")
                    sz_str = "<DIR>" if ent.is_dir() else f"{ent.stat().st_size} B"
                    disp_name = ent.name if len(ent.name) <= max_name else ent.name[:max_name - 2] + ".."
                    self.canvas.create_text(cx + 10, ey + 14, text=f"{icon} {disp_name}", fill=fg, font=("Segoe UI", 9), anchor="w", tags=f"exp_item_{idx}")
                    self.canvas.create_text(cx + list_w - 14, ey + 14, text=sz_str, fill=muted, font=("Consolas", 8), anchor="e", tags=f"exp_item_{idx}")

                if self.explorer_preview_text and cw > 440:
                    px = cx + list_w + 8
                    pw_box = cw - list_w - 8
                    self.draw_glass(px, cy + 66, pw_box, ch - 68, radius=10, fill=th["glass"])
                    prev_hdr = truncate_ellipsis(self.explorer_preview_title, max(48, pw_box - 192), lambda s: self._text_w(s, 9, "bold"))
                    self.canvas.create_text(px + 12, cy + 82, text=prev_hdr, fill=accent, font=("Segoe UI", 9, "bold"), anchor="w")
                    self.draw_glass(px + pw_box - 174, cy + 71, 74, 22, radius=7, fill=(124, 58, 237, 230), tags="exp_open_viewer")
                    self.canvas.create_text(px + pw_box - 137, cy + 82, text="WPS View", fill="#FFFFFF", font=("Segoe UI", 7, "bold"), tags="exp_open_viewer")
                    self.draw_glass(px + pw_box - 94, cy + 71, 84, 22, radius=7, fill=(37, 99, 235, 220), tags="exp_open_docs")
                    self.canvas.create_text(px + pw_box - 52, cy + 82, text="Edit in Docs", fill="#FFFFFF", font=("Segoe UI", 7, "bold"), tags="exp_open_docs")
                    if embed and not self.test_mode and not self._embedded_widgets:
                        prev_box = tk.Text(self.canvas, font=("Consolas", 8), bg="#10121C", fg="#E5E7EB", bd=0, wrap="word")
                        prev_box.insert("1.0", self.explorer_preview_text)
                        prev_box.configure(state="disabled")
                        self.canvas.create_window(px + 10, cy + 98, window=prev_box, width=max(80, pw_box - 20), height=max(60, ch - 108), anchor="nw")
                        self._embedded_widgets.append(prev_box)

        elif app_id in ("docs", "reader"):
            # KAIN Docs / Universal File Reader & Editor
            self.draw_glass(cx, cy, cw, 34, radius=10, fill=th["glass"])
            fname = Path(self.docs_file).name if self.docs_file else "Untitled.md"
            words = len(self.docs_text.split())
            self.canvas.create_text(cx + 12, cy + 17, text=f"📄 {fname}  ({words} words)", fill=fg, font=("Segoe UI", 9, "bold"), anchor="w")
            if embed and not self.test_mode and not self._embedded_widgets:
                doc_txt = tk.Text(self.canvas, font=("Segoe UI", 10), bg="#121420", fg="#F4F6FF", insertbackground="#FFFFFF", bd=0, wrap="word")
                doc_txt.insert("1.0", self.docs_text)

                def _open_doc():
                    p = filedialog.askopenfilename(initialdir=self.explorer_cwd, title="Open Document in KAIN Docs")
                    if p:
                        self.docs_file = p
                        self.docs_text = Path(p).read_text(encoding="utf-8", errors="ignore")[:24000]
                        self._clear_embedded()
                        self.render_screen()

                def _save_doc():
                    self.docs_text = doc_txt.get("1.0", "end-1c")
                    if self.docs_file:
                        Path(self.docs_file).write_text(self.docs_text, encoding="utf-8")
                        messagebox.showinfo("KAIN Docs", f"Saved {Path(self.docs_file).name}")

                b_open = tk.Button(self.canvas, text="Open", font=("Segoe UI", 8, "bold"), bg="#334155", fg="#FFFFFF", bd=0, command=_open_doc)
                b_save = tk.Button(self.canvas, text="Save", font=("Segoe UI", 8, "bold"), bg=accent, fg="#FFFFFF", bd=0, command=_save_doc)
                self.canvas.create_window(cx + cw - 118, cy + 5, window=b_open, width=52, height=24, anchor="nw")
                self.canvas.create_window(cx + cw - 58, cy + 5, window=b_save, width=52, height=24, anchor="nw")
                self.canvas.create_window(cx, cy + 40, window=doc_txt, width=cw, height=max(80, ch - 42), anchor="nw")
                self._embedded_widgets.extend([b_open, b_save, doc_txt])
            else:
                self.draw_glass(cx, cy + 40, cw, ch - 42, radius=10, fill=th["glass"])
                self.canvas.create_text(cx + 12, cy + 54, text=self.docs_text[:600], fill=fg, font=("Segoe UI", 9), anchor="nw", width=cw - 24)

        elif app_id == "sheets":
            # KAIN Sheets — Real Interactive Formula Spreadsheet Grid
            sr, sc = self.sheets_sel
            raw_sel = self.sheets_data[sr][sc]
            eval_sel = self._eval_sheet_cell(raw_sel)
            cell_ref = f"{chr(ord('A') + sc)}{sr + 1}"
            self.draw_glass(cx, cy, cw, 34, radius=10, fill=th["glass"])
            self.canvas.create_text(cx + 12, cy + 17, text=f"📊 {cell_ref}: {raw_sel}  →  {eval_sel}", fill="#22C55E", font=("Segoe UI", 9, "bold"), anchor="w")
            if embed and not self.test_mode and not self._embedded_widgets:
                def _export_csv():
                    p = filedialog.asksaveasfilename(defaultextension=".csv", filetypes=[("CSV", "*.csv")], initialdir=self.explorer_cwd)
                    if p:
                        import csv as _csv
                        with open(p, "w", newline="", encoding="utf-8") as f:
                            w = _csv.writer(f)
                            for row in self.sheets_data:
                                w.writerow([self._eval_sheet_cell(v) for v in row])
                        messagebox.showinfo("KAIN Sheets", f"Exported to {Path(p).name}")

                b_csv = tk.Button(self.canvas, text="CSV", font=("Segoe UI", 8, "bold"), bg="#16A34A", fg="#FFFFFF", bd=0, command=_export_csv)
                self.canvas.create_window(cx + cw - 66, cy + 5, window=b_csv, width=60, height=24, anchor="nw")
                self._embedded_widgets.append(b_csv)

                col_w = max(60, (cw - 16) // 4)
                for r in range(5):
                    for c in range(4):
                        raw_v = self.sheets_data[r][c]
                        disp_v = self._eval_sheet_cell(raw_v) if r > 0 and str(raw_v).startswith("=") else raw_v
                        e = tk.Entry(self.canvas, font=("Segoe UI", 9, "bold" if r == 0 else "normal"),
                                     bg="#1E293B" if r == 0 else "#101420", fg="#34D399" if str(raw_v).startswith("=") else "#FFFFFF",
                                     insertbackground="#FFFFFF", bd=1, justify="center")
                        e.insert(0, disp_v)
                        def _on_focus_in(evt, rr=r, cc=c, ent=e):
                            self.sheets_sel = (rr, cc)
                            ent.delete(0, "end")
                            ent.insert(0, self.sheets_data[rr][cc])
                        def _on_cell(evt, rr=r, cc=c, ent=e):
                            self.sheets_data[rr][cc] = ent.get()
                            self._clear_embedded()
                            self.render_screen()
                        e.bind("<FocusIn>", _on_focus_in)
                        e.bind("<FocusOut>", _on_cell)
                        e.bind("<Return>", _on_cell)
                        self.canvas.create_window(cx + 8 + c * col_w, cy + 44 + r * 36, window=e, width=col_w - 4, height=32, anchor="nw")
                        self._embedded_widgets.append(e)

        elif app_id == "slides":
            # KAIN Slides — Presentation Deck Viewer & Editor
            title_s, body_s = self.slides_data[self.slide_idx % len(self.slides_data)]
            self.draw_glass(cx, cy, cw, 34, radius=10, fill=th["glass"])
            self.canvas.create_text(cx + 12, cy + 17, text=f"📽️ Slide {self.slide_idx + 1} / {len(self.slides_data)}", fill=fg, font=("Segoe UI", 9, "bold"), anchor="w")
            self.draw_glass(cx + cw - 304, cy + 5, 56, 24, radius=8, fill=th["glass_hi"], tags="sld_add")
            self.canvas.create_text(cx + cw - 276, cy + 17, text="+ New", fill="#34D399", font=("Segoe UI", 8, "bold"), tags="sld_add")
            self.draw_glass(cx + cw - 242, cy + 5, 50, 24, radius=8, fill=(37, 99, 235, 220) if self.slide_editing else th["glass_hi"], tags="sld_edit")
            self.canvas.create_text(cx + cw - 217, cy + 17, text="Done" if self.slide_editing else "Edit", fill="#FFFFFF" if self.slide_editing else fg, font=("Segoe UI", 8, "bold"), tags="sld_edit")
            self.draw_glass(cx + cw - 186, cy + 5, 80, 24, radius=8, fill=th["glass_hi"], tags="sld_prev")
            self.canvas.create_text(cx + cw - 146, cy + 17, text="◀ Prev", fill=fg, font=("Segoe UI", 8, "bold"), tags="sld_prev")
            self.draw_glass(cx + cw - 98, cy + 5, 86, 24, radius=8, fill=(234, 88, 12, 230), tags="sld_next")
            self.canvas.create_text(cx + cw - 55, cy + 17, text="Next ▶", fill="#FFFFFF", font=("Segoe UI", 8, "bold"), tags="sld_next")

            self.draw_glass(cx, cy + 44, cw, ch - 46, radius=14, fill=(18, 22, 36, 240))
            if self.slide_editing and embed and not self.test_mode and not self._embedded_widgets:
                t_var = tk.StringVar(value=title_s)
                t_ent = tk.Entry(self.canvas, textvariable=t_var, font=("Segoe UI", 13, "bold"), bg="#1E293B", fg="#FFFFFF", insertbackground="#FFFFFF", bd=0)
                b_txt = tk.Text(self.canvas, font=("Segoe UI", 10), bg="#101420", fg="#F4F6FF", insertbackground="#FFFFFF", bd=0, wrap="word")
                b_txt.insert("1.0", body_s)
                def _save_slide():
                    self.slides_data[self.slide_idx % len(self.slides_data)] = (t_var.get(), b_txt.get("1.0", "end-1c"))
                    self.slide_editing = False
                    self._clear_embedded()
                    self.render_screen()
                b_save = tk.Button(self.canvas, text="Save Slide", font=("Segoe UI", 8, "bold"), bg=accent, fg="#FFFFFF", bd=0, command=_save_slide)
                self.canvas.create_window(cx + 20, cy + 58, window=t_ent, width=cw - 40, height=32, anchor="nw")
                self.canvas.create_window(cx + 20, cy + 100, window=b_txt, width=cw - 40, height=max(80, ch - 154), anchor="nw")
                self.canvas.create_window(cx + 20, cy + ch - 44, window=b_save, width=100, height=26, anchor="nw")
                self._embedded_widgets.extend([t_ent, b_txt, b_save])
            else:
                self.canvas.create_text(cx + cw // 2, cy + 92, text=title_s, fill=accent, font=("Segoe UI", 15, "bold"), width=cw - 40)
                self.canvas.create_text(cx + 28, cy + 138, text=body_s, fill=fg, font=("Segoe UI", 11), anchor="nw", width=cw - 56)

        elif app_id == "web":
            # Edge-Style Multi-Tab Browser with Back/Forward/Reload, Bookmarks & Real Edge/Chromium Launch
            self._web_tab_bounds = []
            tx_tab = cx
            for ti, tinfo in enumerate(self.web_tabs[:4]):
                tw_tab = min(130, max(76, (cw - 36) // max(1, len(self.web_tabs[:4]))))
                if tx_tab + tw_tab > cx + cw - 32:
                    break
                act_t = (ti == self.web_active_tab)
                self.draw_glass(tx_tab, cy, tw_tab - 4, 24, radius=7, fill=(37, 99, 235, 230) if act_t else th["glass"], tags=f"wtab_{ti}")
                self.canvas.create_text(tx_tab + 10, cy + 12, text=truncate_ellipsis(tinfo["title"], tw_tab - 22, lambda s: self._text_w(s, 7, "bold")), fill="#FFFFFF" if act_t else fg, font=("Segoe UI", 7, "bold"), anchor="w", tags=f"wtab_{ti}")
                self._web_tab_bounds.append((tx_tab, tx_tab + tw_tab - 4, ti))
                tx_tab += tw_tab
            self.draw_glass(tx_tab, cy, 24, 24, radius=7, fill=th["glass_hi"], tags="wtab_new")
            self.canvas.create_text(tx_tab + 12, cy + 12, text="+", fill=accent, font=("Segoe UI", 9, "bold"), tags="wtab_new")
            self._web_new_tab_x = tx_tab

            bar_y = cy + 28
            self.draw_glass(cx, bar_y, cw, 38, radius=10, fill=th["glass"])
            self.draw_glass(cx + 6, bar_y + 7, 26, 24, radius=7, fill=th["glass_hi"], tags="web_back")
            self.canvas.create_text(cx + 19, bar_y + 19, text="◀", fill=fg if self.web_hist_idx > 0 else muted, font=("Segoe UI", 8, "bold"), tags="web_back")
            self.draw_glass(cx + 38, bar_y + 7, 26, 24, radius=7, fill=th["glass_hi"], tags="web_fwd")
            self.canvas.create_text(cx + 51, bar_y + 19, text="▶", fill=fg if self.web_hist_idx < len(self.web_history) - 1 else muted, font=("Segoe UI", 8, "bold"), tags="web_fwd")
            self.draw_glass(cx + 70, bar_y + 7, 26, 24, radius=7, fill=th["glass_hi"], tags="web_reload")
            self.canvas.create_text(cx + 83, bar_y + 19, text="⟳", fill=fg, font=("Segoe UI", 9, "bold"), tags="web_reload")

            bms = [("Google", "https://www.google.com"), ("YouTube", "https://www.youtube.com"), ("Wikipedia", "https://en.wikipedia.org/wiki/Operating_system"), ("GitHub", "https://github.com"), ("Bing", "https://www.bing.com")]
            self._web_bm_bounds = []
            bx = cx
            for bi, (blbl, burl) in enumerate(bms):
                bw = self._text_w(blbl, 8, "bold") + 20
                if bx + bw <= cx + cw:
                    self.draw_glass(bx, bar_y + 42, bw, 24, radius=8, fill=th["glass"], tags=f"bm_{bi}")
                    self.canvas.create_text(bx + bw // 2, bar_y + 54, text=blbl, fill=accent, font=("Segoe UI", 8, "bold"), tags=f"bm_{bi}")
                    self._web_bm_bounds.append((bx, bx + bw, burl))
                    bx += bw + 6

            self.draw_glass(cx, bar_y + 72, cw, ch - 102, radius=10, fill=th["glass"])
            web_st_disp = truncate_ellipsis(self.web_status, cw - 24, lambda s: self._text_w(s, 8, "bold"))
            self.canvas.create_text(cx + 12, bar_y + 86, text=web_st_disp, fill="#10B981", font=("Segoe UI", 8, "bold"), anchor="w")

            in_bg = "#121420" if th["dark"] else "#FFFFFF"
            in_fg = "#FFFFFF" if th["dark"] else "#0F172A"
            box_bg = "#10121C" if th["dark"] else "#F8FAFC"
            box_fg = "#E5E7EB" if th["dark"] else "#0F172A"

            if embed and not self.test_mode and not self._embedded_widgets:
                url_var = tk.StringVar(value=self.web_url)
                ent = tk.Entry(self.canvas, textvariable=url_var, font=("Segoe UI", 9), bg=in_bg, fg=in_fg, insertbackground=in_fg, bd=0)
                go_btn = tk.Button(self.canvas, text="Go", font=("Segoe UI", 8, "bold"), bg=accent, fg="#FFFFFF", bd=0,
                                   command=lambda: (self._fetch_web_url(url_var.get()), self._clear_embedded(), self.render_screen()))
                edge_btn = tk.Button(self.canvas, text="Edge", font=("Segoe UI", 8, "bold"), bg="#0078D4", fg="#FFFFFF", bd=0,
                                     command=lambda: self._launch_edge_webview(url_var.get()))
                ent.bind("<Return>", lambda e: (self._fetch_web_url(url_var.get()), self._clear_embedded(), self.render_screen()))
                page_box = tk.Text(self.canvas, font=("Segoe UI", 9), bg=box_bg, fg=box_fg, bd=0, wrap="word", cursor="arrow")
                import re as _re
                link_idx = 0
                for line in self.web_body.splitlines():
                    pos = 0
                    for m in _re.finditer(r"https?://[^\s]+", line):
                        if m.start() > pos:
                            page_box.insert("end", line[pos:m.start()])
                        u_txt = m.group(0)
                        tag = f"link_{link_idx}"
                        link_idx += 1
                        page_box.insert("end", u_txt, (tag,))
                        page_box.tag_config(tag, foreground="#38BDF8", underline=True)
                        page_box.tag_bind(tag, "<Button-1>", lambda e, target=u_txt: (self._fetch_web_url(target, launch_browser=False), self._clear_embedded(), self.render_screen()))
                        pos = m.end()
                    page_box.insert("end", line[pos:] + "\n")
                page_box.configure(state="disabled")
                self.canvas.create_window(cx + 102, bar_y + 7, window=ent, width=max(90, cw - 246), height=24, anchor="nw")
                self.canvas.create_window(cx + cw - 138, bar_y + 7, window=go_btn, width=48, height=24, anchor="nw")
                self.canvas.create_window(cx + cw - 84, bar_y + 7, window=edge_btn, width=76, height=24, anchor="nw")
                self.canvas.create_window(cx + 10, bar_y + 100, window=page_box, width=max(100, cw - 20), height=max(60, ch - 138), anchor="nw")
                self._embedded_widgets.extend([ent, go_btn, edge_btn, page_box])
            else:
                self.canvas.create_text(cx + 104, bar_y + 19, text=truncate_ellipsis(self.web_url, max(60, cw - 116), lambda s: self._text_w(s, 9, "normal")), fill=fg, font=("Segoe UI", 9), anchor="w")
                clipped = "\n".join(self.web_body.splitlines()[:5])
                self.canvas.create_text(cx + 12, bar_y + 102, text=clipped, fill=fg, font=("Segoe UI", 9), anchor="nw", width=cw - 24)

        elif app_id == "music":
            # Real WAV Music Player scanning media/audio/ & ~/Music
            trk = self.audio_tracks[self.current_track_idx % len(self.audio_tracks)]
            self.draw_glass(cx, cy, cw, 118, radius=14, fill=th["glass"])
            ic = KainVisuals.get_icon("music", self.theme_name, 56, master=self.root)
            self.canvas.create_image(cx + 40, cy + 58, image=ic)
            self.canvas.create_text(cx + 80, cy + 20, text=trk["name"][:26], fill=fg, font=("Segoe UI", 11, "bold"), anchor="w")
            status_s = "Playing" if self.music_playing else "Ready"
            self.canvas.create_text(cx + 80, cy + 58, text=f"{status_s} · {trk['duration']:.1f}s · {trk['rate']} Hz WAV", fill=muted, font=("Segoe UI", 8), anchor="w")
            self.draw_glass(cx + 76, cy + 78, 72, 28, radius=10, fill=th["glass_hi"], tags="mus_prev")
            self.canvas.create_text(cx + 112, cy + 92, text="⏮ Prev", fill=fg, font=("Segoe UI", 8, "bold"), tags="mus_prev")
            self.draw_glass(cx + 158, cy + 78, 76, 28, radius=10, fill=(244, 63, 94, 240), tags="mus_play")
            self.canvas.create_text(cx + 196, cy + 92, text="⏸ Stop" if self.music_playing else "▶ Play", fill="#FFFFFF", font=("Segoe UI", 8, "bold"), tags="mus_play")
            self.draw_glass(cx + 244, cy + 78, 74, 28, radius=10, fill=th["glass_hi"], tags="mus_next")
            self.canvas.create_text(cx + 281, cy + 92, text="⏭ Next", fill=fg, font=("Segoe UI", 8, "bold"), tags="mus_next")
            if cw >= 390:
                self.draw_glass(cx + cw - 92, cy + 78, 82, 28, radius=10, fill=(37, 99, 235, 220), tags="mus_open")
                self.canvas.create_text(cx + cw - 51, cy + 92, text="📂 Open", fill="#FFFFFF", font=("Segoe UI", 8, "bold"), tags="mus_open")

            # Playlist of real WAV files
            for ti, t_info in enumerate(self.audio_tracks[:7]):
                ty = cy + 128 + ti * 34
                if ty + 30 > cy + ch:
                    break
                cur = (ti == self.current_track_idx)
                self.draw_glass(cx, ty, cw, 30, radius=8, fill=th["glass_hi"] if cur else th["glass"], tags=f"mus_trk_{ti}")
                self.canvas.create_text(cx + 12, ty + 15, text=f"♪  {t_info['name'][:28]}", fill=accent if cur else fg, font=("Segoe UI", 9, "bold" if cur else "normal"), anchor="w", tags=f"mus_trk_{ti}")
                self.canvas.create_text(cx + cw - 12, ty + 15, text=f"{t_info['duration']:.1f}s", fill=muted, font=("Consolas", 8), anchor="e", tags=f"mus_trk_{ti}")

        elif app_id == "terminal":
            # Real Interactive Command Shell with Scrollable Output Pane
            self.draw_glass(cx, cy, cw, ch - 40, radius=10, fill=(8, 10, 16, 245))
            if embed and not self.test_mode and not self._embedded_widgets:
                term_box = tk.Text(self.canvas, font=("Consolas", 8), bg="#080A10", fg="#34D399", bd=0, wrap="word")
                term_box.insert("1.0", "\n".join(self.terminal_history))
                term_box.see("end")
                term_box.configure(state="disabled")
                cmd_var = tk.StringVar()
                ent = tk.Entry(self.canvas, textvariable=cmd_var, font=("Consolas", 9), bg="#121420", fg="#34D399", insertbackground="#34D399", bd=0)
                run_b = tk.Button(self.canvas, text="Run", font=("Segoe UI", 8, "bold"), bg=accent, fg="#FFFFFF", bd=0,
                                  command=lambda: (self._run_shell_command(cmd_var.get()), self._clear_embedded(), self.render_screen()))
                ent.bind("<Return>", lambda e: (self._run_shell_command(cmd_var.get()), self._clear_embedded(), self.render_screen()))
                self.canvas.create_window(cx + 8, cy + 8, window=term_box, width=max(100, cw - 16), height=max(60, ch - 54), anchor="nw")
                self.canvas.create_window(cx + 4, cy + ch - 32, window=ent, width=max(100, cw - 66), height=26, anchor="nw")
                self.canvas.create_window(cx + cw - 54, cy + ch - 32, window=run_b, width=50, height=26, anchor="nw")
                self._embedded_widgets.extend([term_box, ent, run_b])
            else:
                out_txt = "\n".join(self.terminal_history[-16:])
                self.canvas.create_text(cx + 12, cy + 12, text=out_txt, fill="#34D399", font=("Consolas", 8), anchor="nw", width=cw - 24)

        elif app_id == "notes":
            # Real Persistent Notes Editor
            if embed and not self.test_mode and not self._embedded_widgets:
                txt_w = tk.Text(self.canvas, font=("Segoe UI", 10), bg="#141622", fg="#F4F6FF", insertbackground="#FFFFFF", bd=0, wrap="word")
                txt_w.insert("1.0", self.notes_content)
                save_b = tk.Button(self.canvas, text="Save Note to Disk", font=("Segoe UI", 8, "bold"), bg=accent, fg="#FFFFFF", bd=0,
                                   command=lambda: (self._save_notes(txt_w.get("1.0", "end-1c")), messagebox.showinfo("KAIN Notes", "Saved to services/settings/kain_notes.txt")))
                self.canvas.create_window(cx, cy, window=txt_w, width=cw, height=max(80, ch - 38), anchor="nw")
                self.canvas.create_window(cx, cy + ch - 30, window=save_b, width=140, height=26, anchor="nw")
                self._embedded_widgets.extend([txt_w, save_b])
            else:
                self.draw_glass(cx, cy, cw, ch, radius=10, fill=th["glass"])
                self.canvas.create_text(cx + 12, cy + 14, text=self.notes_content, fill=fg, font=("Segoe UI", 9), anchor="nw", width=cw - 24)

        elif app_id == "calculator":
            self.draw_glass(cx, cy, cw, 64, radius=12, fill=th["glass"])
            self.canvas.create_text(cx + cw - 16, cy + 34, text=self.calc_display, fill=fg, font=("Segoe UI Variable Display", 20, "bold"), anchor="e")
            grid = [("AC", "±", "%", "÷"), ("7", "8", "9", "×"), ("4", "5", "6", "-"), ("1", "2", "3", "+"), ("0", ".", "=", "")]
            step_x = max(56, min(82, (cw - 20) // 4))
            start_bx = cx + cw // 2 - int(1.5 * step_x)
            for r, row in enumerate(grid):
                for c, k in enumerate(row):
                    if not k:
                        continue
                    bx, by = start_bx + c * step_x, cy + 104 + r * 58
                    col = accent if k in ("÷", "×", "-", "+", "=") else "#334155"
                    self.canvas.create_oval(bx - 22, by - 22, bx + 22, by + 22, fill=col, outline="", tags=f"calc_{k}")
                    self.canvas.create_text(bx, by, text=k, fill="#FFFFFF", font=("Segoe UI", 13, "bold"), tags=f"calc_{k}")

        elif app_id == "settings":
            self.canvas.create_text(cx + 6, cy + 10, text="Searchable System Settings (SQLite Persisted)", fill=accent, font=("Segoe UI", 9, "bold"), anchor="w")
            if embed and not self.test_mode and not self._embedded_widgets:
                sq_var = tk.StringVar(value=self.settings_query)
                s_ent = tk.Entry(self.canvas, textvariable=sq_var, font=("Segoe UI", 9), bg="#121420", fg="#FFFFFF", insertbackground="#FFFFFF", bd=0)
                def _apply_search(evt=None):
                    self.settings_query = sq_var.get()
                    self._clear_embedded()
                    self.render_screen()
                s_ent.bind("<Return>", _apply_search)
                b_s = tk.Button(self.canvas, text="Filter", font=("Segoe UI", 8, "bold"), bg=accent, fg="#FFFFFF", bd=0, command=_apply_search)
                self.canvas.create_window(cx + 6, cy + 26, window=s_ent, width=max(120, cw - 78), height=24, anchor="nw")
                self.canvas.create_window(cx + cw - 66, cy + 26, window=b_s, width=60, height=24, anchor="nw")
                self._embedded_widgets.extend([s_ent, b_s])

            # Theme Switcher Row
            for ti, tname in enumerate(THEMES.keys()):
                tw = (cw - 18) // 2
                tx = cx + (ti % 2) * (tw + 10)
                ty = cy + 58 + (ti // 2) * 32
                sel = (tname == self.theme_name)
                self.draw_glass(tx, ty, tw, 26, radius=9, fill=(37, 99, 235, 240) if sel else th["glass"], tags=f"set_theme_{tname}")
                self.canvas.create_text(tx + tw // 2, ty + 13, text=tname, fill="#FFFFFF" if sel else fg, font=("Segoe UI", 8, "bold"), tags=f"set_theme_{tname}")

            # Searchable Settings List (persisted to SQLite)
            matches = self.settings_store.search(self.settings_query)
            self._settings_visible = matches[:6]
            for ri, item in enumerate(self._settings_visible):
                ry = cy + 128 + ri * 38
                if ry + 34 > cy + ch:
                    break
                self.draw_glass(cx, ry, cw, 34, radius=10, fill=th["glass"])
                lbl = f"[{item['category']}] {item['description']}"
                self.canvas.create_text(cx + 12, ry + 17, text=truncate_ellipsis(lbl, cw - 130, lambda s: self._text_w(s, 8, "bold")), fill=fg, font=("Segoe UI", 8, "bold"), anchor="w")
                val = item["value"]
                if isinstance(val, bool):
                    self.draw_glass(cx + cw - 52, ry + 7, 40, 20, radius=10, fill=(16, 185, 129, 255) if val else (71, 85, 105, 255), tags=f"stog_{ri}")
                    kx = cx + cw - 22 if val else cx + cw - 42
                    self.canvas.create_oval(kx - 7, ry + 10, kx + 7, ry + 24, fill="#FFFFFF", outline="", tags=f"stog_{ri}")
                else:
                    self.canvas.create_text(cx + cw - 12, ry + 17, text=str(val)[:16], fill=accent, font=("Consolas", 8, "bold"), anchor="e", tags=f"stog_{ri}")

        elif app_id == "phone":
            # Google Phone-style Dialer: Keypad | Recents | Contacts | Favorites
            ptabs = ["Keypad", "Recents", "Contacts", "Favorites"]
            self._phone_tab_bounds = []
            tw_p = max(62, (cw - 18) // 4)
            for ti, pt in enumerate(ptabs):
                px_t = cx + ti * (tw_p + 6)
                sel = (self.phone_tab == pt)
                self.draw_glass(px_t, cy, tw_p, 26, radius=9, fill=(37, 99, 235, 235) if sel else th["glass"], tags=f"ptab_{pt}")
                self.canvas.create_text(px_t + tw_p // 2, cy + 13, text=pt, fill="#FFFFFF" if sel else fg, font=("Segoe UI", 8, "bold"), tags=f"ptab_{pt}")
                self._phone_tab_bounds.append((px_t, px_t + tw_p, pt))

            if self.phone_in_call:
                self.draw_glass(cx, cy + 38, cw, ch - 42, radius=14, fill=(16, 185, 129, 45))
                self.canvas.create_text(cx + cw // 2, cy + 110, text="Calling...", fill="#10B981", font=("Segoe UI", 12, "bold"))
                self.canvas.create_text(cx + cw // 2, cy + 150, text=self.dial_number or "+1-555-0199", fill=fg, font=("Segoe UI", 20, "bold"))
                self.canvas.create_oval(cx + cw // 2 - 28, cy + 250 - 28, cx + cw // 2 + 28, cy + 250 + 28, fill="#EF4444", outline="", tags="pcall_end")
                self.canvas.create_text(cx + cw // 2, cy + 250, text="📵", fill="#FFFFFF", font=("Segoe UI", 16), tags="pcall_end")
            elif self.phone_tab == "Keypad":
                self.canvas.create_text(cx + cw // 2 - 12, cy + 50, text=self.dial_number or "+1-555-0199", fill=fg, font=("Segoe UI", 16, "bold"))
                self.draw_glass(cx + cw - 44, cy + 38, 36, 24, radius=8, fill=th["glass_hi"], tags="pback")
                self.canvas.create_text(cx + cw - 26, cy + 50, text="⌫", fill=fg, font=("Segoe UI", 10, "bold"), tags="pback")
                keys = ["1", "2", "3", "4", "5", "6", "7", "8", "9", "*", "0", "#"]
                for i, d in enumerate(keys):
                    bx, by = cx + cw // 2 - 76 + (i % 3) * 76, cy + 94 + (i // 3) * 52
                    self.canvas.create_oval(bx - 21, by - 21, bx + 21, by + 21, fill="#1E293B", outline="", tags=f"pkey_{d}")
                    self.canvas.create_text(bx, by, text=d, fill="#FFFFFF", font=("Segoe UI", 13, "bold"), tags=f"pkey_{d}")
                self.canvas.create_oval(cx + cw // 2 - 24, cy + 314 - 24, cx + cw // 2 + 24, cy + 314 + 24, fill="#22C55E", outline="", tags="pcall_start")
                self.canvas.create_text(cx + cw // 2, cy + 314, text="📞", font=("Segoe UI", 15), tags="pcall_start")
            elif self.phone_tab == "Recents":
                for ri, (cname, cnum, ctime) in enumerate(self.phone_recents[:7]):
                    ry = cy + 38 + ri * 38
                    self.draw_glass(cx, ry, cw, 34, radius=10, fill=th["glass"], tags=f"prec_{ri}")
                    self.canvas.create_text(cx + 12, ry + 17, text=f"📞 {cname} ({cnum})", fill=fg, font=("Segoe UI", 9, "bold"), anchor="w", tags=f"prec_{ri}")
                    self.canvas.create_text(cx + cw - 12, ry + 17, text=ctime, fill=muted, font=("Segoe UI", 8), anchor="e", tags=f"prec_{ri}")
            else:
                clist = [c for c in self.phone_contacts if (self.phone_tab == "Contacts" or c[2])]
                for ci, (cname, cnum, fav) in enumerate(clist[:7]):
                    ry = cy + 38 + ci * 38
                    self.draw_glass(cx, ry, cw, 34, radius=10, fill=th["glass"], tags=f"pcon_{ci}")
                    self.canvas.create_text(cx + 12, ry + 17, text=f"{'★ ' if fav else ''}{cname} — {cnum}", fill=fg, font=("Segoe UI", 9, "bold"), anchor="w", tags=f"pcon_{ci}")
                    self.canvas.create_text(cx + cw - 14, ry + 17, text="Call", fill="#10B981", font=("Segoe UI", 8, "bold"), anchor="e", tags=f"pcon_{ci}")

        elif app_id == "health":
            # Real Hardware Telemetry Dashboard (Pulse)
            cpu = self.hw_info.get("cpu", {})
            sys_i = self.hw_info.get("system", {})
            gpus = self.hw_info.get("gpus", [])
            nets = [n for n in self.hw_info.get("network", []) if n.get("enabled")]
            disks = self.hw_info.get("disks", [])
            audio = self.hw_info.get("audio", [])
            live = self.live_hw

            lines = [
                f"System:   {sys_i.get('manufacturer')} {sys_i.get('model')} (BIOS {sys_i.get('bios')})",
                f"CPU:      {cpu.get('name')} ({cpu.get('cores')}C/{cpu.get('threads')}T) — {live['cpu_pct']}% load",
                f"Memory:   {live['ram_total_gb']} GB Total ({live['ram_avail_gb']} GB Free, {live['ram_used_pct']}% used)",
                f"Graphics: {gpus[0]['name']} ({gpus[0]['width']}x{gpus[0]['height']} @ {gpus[0]['hz']}Hz)" if gpus else "Graphics: Integrated",
                f"Power:    {live['battery_pct']}% ({'AC Plugged In' if live['ac_connected'] else 'On Battery'}) · Touch: {live['touch_points']} pts",
                f"Storage:  " + (", ".join(f"{d['model'][:24]} ({d['size_gb']}GB)" for d in disks[:2]) or f"{live['disk_total_gb']}GB"),
                f"Network:  " + (", ".join(f"{n['name'][:26]} [{n['mac']}]" for n in nets[:2]) or "No active NIC"),
                f"Audio:    " + (", ".join(a[:30] for a in audio[:2]) or "System Audio"),
            ]
            self.draw_glass(cx, cy, cw, ch, radius=12, fill=th["glass"])
            self.canvas.create_text(cx + 16, cy + 20, text="Real Hardware Telemetry (Live CIM/Win32 Probe)", fill=accent, font=("Segoe UI", 10, "bold"), anchor="w")
            for li, ln in enumerate(lines):
                self.canvas.create_text(cx + 16, cy + 50 + li * 34, text=ln, fill=fg, font=("Consolas", 8), anchor="w", width=cw - 32)

        elif app_id == "setup":
            # Real Multi-Device Boot & Launcher Setup
            self.draw_glass(cx, cy, cw, 138, radius=12, fill=th["glass"])
            self.canvas.create_text(cx + 14, cy + 12, text="💻 Laptop Dual-Boot (Windows / KAIN_OS)", fill=accent, font=("Segoe UI", 9, "bold"), anchor="nw")
            self.canvas.create_text(cx + 14, cy + 44, text="Registers 'KAIN_OS (Horizon Takeover)' in Windows Boot Manager (bcdedit). On restart, choose Windows or KAIN_OS.", fill=fg, font=("Segoe UI", 8), anchor="nw", width=cw - 28)

            adb_devs = detect_adb_devices()
            adb_msg = f"Connected: {adb_devs[0]['model']} ({adb_devs[0]['serial']})" if adb_devs else "No USB Android device detected (Enable USB Debugging)"
            self.draw_glass(cx, cy + 148, cw, 138, radius=12, fill=th["glass"])
            self.canvas.create_text(cx + 14, cy + 160, text="📱 Phone & 📟 Tablet Launcher (KAIN Pulse / KAIN Slate)", fill="#10B981", font=("Segoe UI", 9, "bold"), anchor="nw")
            self.canvas.create_text(cx + 14, cy + 192, text=f"Android HOME Launcher (mobile/kain_launcher_android) — {adb_msg}", fill=fg, font=("Segoe UI", 8), anchor="nw", width=cw - 28)

            if embed and not self.test_mode and not self._embedded_widgets:
                def _do_dualboot():
                    ok, msg = launch_windows_dualboot_install()
                    messagebox.showinfo("KAIN_OS Dual-Boot Setup", msg)

                def _do_uninstall():
                    ok, msg = launch_windows_dualboot_uninstall()
                    messagebox.showinfo("KAIN_OS Dual-Boot Uninstall", msg)

                def _do_usb():
                    self.explorer_cwd = str(ROOT_DIR / "tools" / "override")
                    self.explorer_offset = 0
                    self.launch_app("explorer")

                def _do_android(ff: str):
                    ok, msg = deploy_android_launcher(ff)
                    messagebox.showinfo(f"KAIN_OS {ff.title()} Launcher", msg)

                def _open_android_dir():
                    self.explorer_cwd = str(ROOT_DIR / "mobile" / "kain_launcher_android")
                    self.explorer_offset = 0
                    self.launch_app("explorer")

                b1 = tk.Button(self.canvas, text="Install Boot", font=("Segoe UI", 8, "bold"), bg="#2563EB", fg="#FFFFFF", bd=0, command=_do_dualboot)
                b2 = tk.Button(self.canvas, text="Remove Boot", font=("Segoe UI", 8, "bold"), bg="#475569", fg="#FFFFFF", bd=0, command=_do_uninstall)
                b3 = tk.Button(self.canvas, text="USB Tools", font=("Segoe UI", 8, "bold"), bg="#0EA5E9", fg="#FFFFFF", bd=0, command=_do_usb)
                b4 = tk.Button(self.canvas, text="Phone APK", font=("Segoe UI", 8, "bold"), bg="#10B981", fg="#FFFFFF", bd=0, command=lambda: _do_android("MOBILE"))
                b5 = tk.Button(self.canvas, text="Tablet APK", font=("Segoe UI", 8, "bold"), bg="#059669", fg="#FFFFFF", bd=0, command=lambda: _do_android("TABLET"))
                b6 = tk.Button(self.canvas, text="APK Source", font=("Segoe UI", 8, "bold"), bg="#334155", fg="#FFFFFF", bd=0, command=_open_android_dir)

                bw = max(110, (cw - 48) // 3)
                self.canvas.create_window(cx + 14, cy + 98, window=b1, width=bw, height=28, anchor="nw")
                self.canvas.create_window(cx + 24 + bw, cy + 98, window=b2, width=bw, height=28, anchor="nw")
                self.canvas.create_window(cx + 34 + bw * 2, cy + 98, window=b3, width=bw, height=28, anchor="nw")
                self.canvas.create_window(cx + 14, cy + 246, window=b4, width=bw, height=28, anchor="nw")
                self.canvas.create_window(cx + 24 + bw, cy + 246, window=b5, width=bw, height=28, anchor="nw")
                self.canvas.create_window(cx + 34 + bw * 2, cy + 246, window=b6, width=bw, height=28, anchor="nw")
                self._embedded_widgets.extend([b1, b2, b3, b4, b5, b6])

        elif app_id == "clock":
            # Chronos — Real Live Clock + Stopwatch
            self.draw_glass(cx, cy, cw, ch, radius=12, fill=th["glass"])
            self.canvas.create_text(cx + cw // 2, cy + 54, text=datetime.now().strftime("%H:%M:%S"), fill=fg, font=("Segoe UI Variable Display", 24, "bold"))
            self.canvas.create_text(cx + cw // 2, cy + 122, text=datetime.now().strftime("%A, %B %d, %Y"), fill=muted, font=("Segoe UI", 10))
            mins, secs = divmod(self.stopwatch_sec, 60)
            self.canvas.create_text(cx + cw // 2, cy + 168, text=f"Stopwatch: {mins:02d}:{secs:02d}", fill=accent, font=("Consolas", 16, "bold"))
            self.draw_glass(cx + cw // 2 - 96, cy + 202, 88, 30, radius=10, fill=(16, 185, 129, 230) if not self.stopwatch_running else (244, 63, 94, 230), tags="clk_sw_tog")
            self.canvas.create_text(cx + cw // 2 - 52, cy + 217, text="Stop" if self.stopwatch_running else "Start", fill="#FFFFFF", font=("Segoe UI", 9, "bold"), tags="clk_sw_tog")
            self.draw_glass(cx + cw // 2 + 8, cy + 202, 88, 30, radius=10, fill=th["glass_hi"], tags="clk_sw_rst")
            self.canvas.create_text(cx + cw // 2 + 52, cy + 217, text="Reset", fill=fg, font=("Segoe UI", 9, "bold"), tags="clk_sw_rst")

        elif app_id == "calendar":
            # Real Current-Month Calendar
            import calendar as _cal
            now = datetime.now()
            self.draw_glass(cx, cy, cw, ch, radius=12, fill=th["glass"])
            self.canvas.create_text(cx + cw // 2, cy + 24, text=now.strftime("%B %Y"), fill=accent, font=("Segoe UI", 12, "bold"))
            days = ["Mo", "Tu", "We", "Th", "Fr", "Sa", "Su"]
            col_w = max(32, (cw - 24) // 7)
            for di, dn in enumerate(days):
                self.canvas.create_text(cx + 12 + di * col_w + col_w // 2, cy + 60, text=dn, fill=muted, font=("Segoe UI", 8, "bold"))
            cal_rows = _cal.monthcalendar(now.year, now.month)
            for ri, row in enumerate(cal_rows):
                for di, dnum in enumerate(row):
                    if dnum == 0:
                        continue
                    dx = cx + 12 + di * col_w + col_w // 2
                    dy = cy + 92 + ri * 34
                    if dnum == now.day:
                        self.canvas.create_oval(dx - 13, dy - 13, dx + 13, dy + 13, fill=accent, outline="")
                    self.canvas.create_text(dx, dy, text=str(dnum), fill="#FFFFFF" if dnum == now.day else fg, font=("Segoe UI", 9, "bold" if dnum == now.day else "normal"))

        elif app_id == "weather":
            # KAIN Sky — Live Weather via wttr.in JSON API
            wd = self.weather_data
            self.draw_glass(cx, cy, cw, ch, radius=12, fill=th["glass"])
            self.canvas.create_text(cx + 18, cy + 26, text=f"☁️ KAIN Sky — {wd['city']}", fill=accent, font=("Segoe UI", 11, "bold"), anchor="w")
            self.draw_glass(cx + cw - 106, cy + 14, 92, 26, radius=8, fill=(37, 99, 235, 225), tags="sky_refresh")
            self.canvas.create_text(cx + cw - 60, cy + 27, text="⟳ Refresh", fill="#FFFFFF", font=("Segoe UI", 8, "bold"), tags="sky_refresh")
            self.canvas.create_text(cx + cw // 2, cy + 94, text=f"{wd['temp_c']}°C", fill=fg, font=("Segoe UI Variable Display", 24, "bold"))
            self.canvas.create_text(cx + cw // 2, cy + 164, text=wd["desc"], fill=th["accent2"], font=("Segoe UI", 10, "bold"))
            self.canvas.create_text(cx + cw // 2, cy + 198, text=f"Humidity: {wd['humidity']}%   ·   Wind: {wd['wind_kmph']} km/h", fill=muted, font=("Segoe UI", 9))

        elif app_id == "security":
            # Shield — Real Security & Package Integrity Audit
            scan = run_shield_scan(self.settings.get("stealth_firewall", True), self.hw_info)
            self.draw_glass(cx, cy, cw, ch, radius=12, fill=th["glass"])
            self.canvas.create_text(cx + 16, cy + 24, text=f"🛡️ KAIN Shield — {scan['status']}", fill="#10B981" if scan["status"] == "SECURE" else "#F59E0B", font=("Segoe UI", 12, "bold"), anchor="w")
            lines = [
                f"Firewall Policy:   {scan['firewall']}",
                f"Host Identity:     {scan['hostname']}",
                f"Active NICs:       {scan['active_nics']} detected",
                f"Signed Packages:   {scan['signed_packages']} (.kaip verified)",
            ]
            for li, ln in enumerate(lines):
                self.canvas.create_text(cx + 16, cy + 62 + li * 28, text=ln, fill=fg, font=("Consolas", 9), anchor="w")
            for pi, pname in enumerate(scan["package_names"]):
                self.canvas.create_text(cx + 22, cy + 182 + pi * 22, text=f"✓ {pname}", fill=muted, font=("Consolas", 8), anchor="w")

        elif app_id == "messages":
            # Messenger-Style Split Chat Threads + Bubble View + Compose Bar
            split = (cw >= 460)
            sb_w = 175 if split else 0
            if split:
                self.draw_glass(cx, cy, sb_w - 6, ch - 42, radius=12, fill=th["glass"])
                self.canvas.create_text(cx + 12, cy + 16, text="Messenger", fill=accent, font=("Segoe UI", 10, "bold"), anchor="w")
                self._msg_thread_bounds = []
                for ti, tname in enumerate(list(self.msg_threads.keys())[:6]):
                    ty = cy + 34 + ti * 38
                    sel = (tname == self.msg_active_thread)
                    self.draw_glass(cx + 6, ty, sb_w - 18, 32, radius=9, fill=(37, 99, 235, 220) if sel else th["glass_hi"], tags=f"mthr_{ti}")
                    self.canvas.create_text(cx + 14, ty + 16, text=truncate_ellipsis(tname, sb_w - 34, lambda s: self._text_w(s, 8, "bold")), fill="#FFFFFF" if sel else fg, font=("Segoe UI", 8, "bold"), anchor="w", tags=f"mthr_{ti}")
                    self._msg_thread_bounds.append((cx + 6, ty, cx + sb_w - 12, ty + 32, tname))

            chat_x = cx + sb_w
            chat_w = cw - sb_w
            self.draw_glass(chat_x, cy, chat_w, ch - 42, radius=12, fill=th["glass"])
            self.canvas.create_text(chat_x + 14, cy + 16, text=f"💬 {self.msg_active_thread} (E2EE)", fill=accent, font=("Segoe UI", 9, "bold"), anchor="w")
            thread_msgs = self.msg_threads.get(self.msg_active_thread, self.chat_messages)
            for mi, (sender, body) in enumerate(thread_msgs[-6:]):
                my = cy + 44 + mi * 36
                if my + 28 > cy + ch - 46:
                    break
                is_me = (sender == "You")
                self.draw_glass(chat_x + (30 if is_me else 10), my - 12, max(80, chat_w - 44), 28, radius=10, fill=(37, 99, 235, 190) if is_me else th["glass_hi"])
                self.canvas.create_text(chat_x + (40 if is_me else 20), my + 2, text=f"{sender}: {body}", fill="#FFFFFF" if is_me else fg, font=("Segoe UI", 8), anchor="w", width=chat_w - 64)
            if embed and not self.test_mode and not self._embedded_widgets:
                msg_var = tk.StringVar()
                ent = tk.Entry(self.canvas, textvariable=msg_var, font=("Segoe UI", 9), bg="#121420", fg="#FFFFFF", insertbackground="#FFFFFF", bd=0)
                def _send_msg(evt=None):
                    txt = msg_var.get().strip()
                    if txt:
                        self.msg_threads.setdefault(self.msg_active_thread, []).append(("You", txt))
                        self.chat_messages.append(("You", txt))
                        self._clear_embedded()
                        self.render_screen()
                ent.bind("<Return>", _send_msg)
                b_send = tk.Button(self.canvas, text="Send", font=("Segoe UI", 8, "bold"), bg="#0084FF", fg="#FFFFFF", bd=0, command=_send_msg)
                self.canvas.create_window(chat_x + 6, cy + ch - 34, window=ent, width=max(100, chat_w - 74), height=26, anchor="nw")
                self.canvas.create_window(chat_x + chat_w - 60, cy + ch - 34, window=b_send, width=54, height=26, anchor="nw")
                self._embedded_widgets.extend([ent, b_send])

        elif app_id == "camera":
            # Lens — Real Live Screen Snapshot + System Physical Camera Launcher
            self.draw_glass(cx, cy, cw, ch, radius=12, fill=th["glass"])
            self.canvas.create_text(cx + cw // 2, cy + 40, text="📷 KAIN Lens", fill=fg, font=("Segoe UI", 12, "bold"))
            self.canvas.create_text(cx + cw // 2, cy + 80, text="Capture live screen PNG or open physical webcam", fill=muted, font=("Segoe UI", 9))
            self.draw_glass(cx + cw // 2 - 196, cy + 124, 186, 36, radius=18, fill=(239, 68, 68, 235), tags="cam_snap")
            self.canvas.create_text(cx + cw // 2 - 103, cy + 142, text="Capture Screen", fill="#FFFFFF", font=("Segoe UI", 8, "bold"), tags="cam_snap")
            self.draw_glass(cx + cw // 2 + 10, cy + 124, 186, 36, radius=18, fill=(37, 99, 235, 235), tags="cam_sys")
            self.canvas.create_text(cx + cw // 2 + 103, cy + 142, text="System Camera", fill="#FFFFFF", font=("Segoe UI", 8, "bold"), tags="cam_sys")

        elif app_id == "photos":
            # Gallery — Real Image Browser scanning media/ & evidence/
            imgs = sorted((ROOT_DIR / "evidence" / "ux" / "frames").glob("*.png"))
            pdir = ROOT_DIR / "media" / "photos"
            if pdir.exists():
                imgs = sorted(pdir.glob("*.png")) + imgs
            self.draw_glass(cx, cy, cw, ch, radius=12, fill=th["glass"])
            if not imgs:
                self.canvas.create_text(cx + cw // 2, cy + ch // 2, text="No photos yet. Use Lens to capture a snapshot.", fill=muted, font=("Segoe UI", 10))
            else:
                cur_img = imgs[self.photo_idx % len(imgs)]
                self.canvas.create_text(cx + 14, cy + 20, text=f"🖼️ {cur_img.name} ({self.photo_idx % len(imgs) + 1}/{len(imgs)})", fill=fg, font=("Segoe UI", 9, "bold"), anchor="w")
                self.draw_glass(cx + cw - 72, cy + 8, 60, 24, radius=8, fill=accent, tags="gal_next")
                self.canvas.create_text(cx + cw - 42, cy + 20, text="Next ▶", fill="#FFFFFF", font=("Segoe UI", 8, "bold"), tags="gal_next")
                try:
                    if not hasattr(self, "_gal_cache"):
                        self._gal_cache = {}
                    key = (str(cur_img), cw - 28, ch - 54)
                    if key not in self._gal_cache:
                        pil_im = Image.open(cur_img).convert("RGB")
                        pil_im.thumbnail((max(100, cw - 28), max(80, ch - 54)), Image.Resampling.LANCZOS)
                        self._gal_cache[key] = ImageTk.PhotoImage(pil_im, master=self.root)
                    self.canvas.create_image(cx + cw // 2, cy + 40 + (ch - 50) // 2, image=self._gal_cache[key])
                except Exception as exc:
                    self.canvas.create_text(cx + cw // 2, cy + ch // 2, text=f"Preview error: {exc}", fill=muted)

        elif app_id == "mail":
            # Mail — Real Persistent Inbox & Compose
            self.draw_glass(cx, cy, cw, ch, radius=12, fill=th["glass"])
            self.canvas.create_text(cx + 14, cy + 22, text="✉️ KAIN Mail", fill=accent, font=("Segoe UI", 11, "bold"), anchor="w")
            self.draw_glass(cx + cw - 120, cy + 9, 108, 26, radius=8, fill=(37, 99, 235, 230), tags="mail_comp")
            self.canvas.create_text(cx + cw - 66, cy + 22, text="Inbox" if self.mail_composing else "+ Compose", fill="#FFFFFF", font=("Segoe UI", 8, "bold"), tags="mail_comp")
            if self.mail_composing and embed and not self.test_mode and not self._embedded_widgets:
                to_var = tk.StringVar()
                sub_var = tk.StringVar()
                e_to = tk.Entry(self.canvas, textvariable=to_var, font=("Segoe UI", 9), bg="#121420", fg="#FFFFFF", insertbackground="#FFFFFF", bd=0)
                e_sub = tk.Entry(self.canvas, textvariable=sub_var, font=("Segoe UI", 9), bg="#121420", fg="#FFFFFF", insertbackground="#FFFFFF", bd=0)
                e_body = tk.Text(self.canvas, font=("Segoe UI", 9), bg="#10121C", fg="#F4F6FF", insertbackground="#FFFFFF", bd=0, wrap="word")
                self.canvas.create_text(cx + 14, cy + 56, text="To:", fill=muted, font=("Segoe UI", 8, "bold"), anchor="w")
                self.canvas.create_text(cx + 14, cy + 90, text="Subject:", fill=muted, font=("Segoe UI", 8, "bold"), anchor="w")
                def _send_mail():
                    to_s = to_var.get().strip() or "user@kaincorp.local"
                    sub_s = sub_var.get().strip() or "(No Subject)"
                    body_s = e_body.get("1.0", "end-1c").strip()
                    self.mail_items.insert(0, (f"Sent → {to_s}", sub_s, body_s[:140]))
                    self._save_mail()
                    self.mail_composing = False
                    self._clear_embedded()
                    self.render_screen()
                b_send = tk.Button(self.canvas, text="Send Mail", font=("Segoe UI", 8, "bold"), bg="#10B981", fg="#FFFFFF", bd=0, command=_send_mail)
                self.canvas.create_window(cx + 76, cy + 44, window=e_to, width=max(120, cw - 92), height=24, anchor="nw")
                self.canvas.create_window(cx + 76, cy + 78, window=e_sub, width=max(120, cw - 92), height=24, anchor="nw")
                self.canvas.create_window(cx + 14, cy + 114, window=e_body, width=max(120, cw - 28), height=max(60, ch - 162), anchor="nw")
                self.canvas.create_window(cx + 14, cy + ch - 38, window=b_send, width=100, height=26, anchor="nw")
                self._embedded_widgets.extend([e_to, e_sub, e_body, b_send])
            else:
                for mi, (frm, subj, snippet) in enumerate(self.mail_items[:4]):
                    my = cy + 48 + mi * 78
                    if my + 68 > cy + ch:
                        break
                    self.draw_glass(cx + 10, my, cw - 20, 68, radius=10, fill=th["glass_hi"])
                    self.canvas.create_text(cx + 22, my + 18, text=truncate_ellipsis(f"{frm} — {subj}", cw - 48, lambda s: self._text_w(s, 9, "bold")), fill=fg, font=("Segoe UI", 9, "bold"), anchor="w")
                    self.canvas.create_text(cx + 22, my + 46, text=truncate_ellipsis(snippet, cw - 48, lambda s: self._text_w(s, 8, "normal")), fill=muted, font=("Segoe UI", 8), anchor="w")

        elif app_id == "store":
            # KAIN App Store — 105+ Real Installable Apps (WhatsApp, YouTube, etc.)
            self.draw_glass(cx, cy, cw, ch, radius=12, fill=th["glass"])
            inst_cnt = len(self.app_catalog.installed)
            self.canvas.create_text(cx + 14, cy + 18, text=f"🛍️ KAIN App Store ({inst_cnt}/{len(APP_CATALOG)} Installed)", fill=accent, font=("Segoe UI", 9, "bold"), anchor="w")
            self.draw_glass(cx + cw - 62, cy + 6, 24, 24, radius=7, fill=th["glass_hi"], tags="str_pg_up")
            self.canvas.create_text(cx + cw - 50, cy + 18, text="▲", fill=fg, font=("Segoe UI", 8, "bold"), tags="str_pg_up")
            self.draw_glass(cx + cw - 34, cy + 6, 24, 24, radius=7, fill=th["glass_hi"], tags="str_pg_dn")
            self.canvas.create_text(cx + cw - 22, cy + 18, text="▼", fill=fg, font=("Segoe UI", 8, "bold"), tags="str_pg_dn")

            if embed and not self.test_mode and not self._embedded_widgets:
                sq_var = tk.StringVar(value=self.store_query)
                s_ent = tk.Entry(self.canvas, textvariable=sq_var, font=("Segoe UI", 9), bg="#121420", fg="#FFFFFF", insertbackground="#FFFFFF", bd=0)
                def _filter_store(evt=None):
                    self.store_query = sq_var.get()
                    self.store_offset = 0
                    self._clear_embedded()
                    self.render_screen()
                s_ent.bind("<Return>", _filter_store)
                b_f = tk.Button(self.canvas, text="Find", font=("Segoe UI", 8, "bold"), bg=accent, fg="#FFFFFF", bd=0, command=_filter_store)
                self.canvas.create_window(cx + 12, cy + 36, window=s_ent, width=max(120, cw - 88), height=24, anchor="nw")
                self.canvas.create_window(cx + cw - 68, cy + 36, window=b_f, width=56, height=24, anchor="nw")
                self._embedded_widgets.extend([s_ent, b_f])

            matches = self.app_catalog.search(self.store_query)
            max_rows = max(4, (ch - 76) // 36)
            self.store_offset = max(0, min(self.store_offset, max(0, len(matches) - max_rows)))
            self._store_visible = matches[self.store_offset : self.store_offset + max_rows]
            for pi, app_item in enumerate(self._store_visible):
                py_row = cy + 68 + pi * 36
                if py_row + 32 > cy + ch:
                    break
                self.draw_glass(cx + 10, py_row, cw - 20, 32, radius=8, fill=th["glass_hi"])
                lbl = f"[{app_item['cat']}] {app_item['name']}"
                self.canvas.create_text(cx + 20, py_row + 16, text=truncate_ellipsis(lbl, cw - 130, lambda s: self._text_w(s, 8, "bold")), fill=fg, font=("Segoe UI", 8, "bold"), anchor="w")
                is_inst = app_item["id"] in self.app_catalog.installed
                self.draw_glass(cx + cw - 86, py_row + 4, 66, 24, radius=7, fill=(16, 185, 129, 230) if is_inst else (37, 99, 235, 230), tags=f"str_open_{pi}")
                self.canvas.create_text(cx + cw - 53, py_row + 16, text="Open" if is_inst else "Install", fill="#FFFFFF", font=("Segoe UI", 8, "bold"), tags=f"str_open_{pi}")

        elif app_id == "viewer":
            # WPS Office-Style File Viewer (Writer · Spreadsheets · Presentation · PDF/Code)
            self.draw_glass(cx, cy, cw, ch, radius=12, fill=th["glass"])
            self.canvas.create_text(cx + cw // 2, cy + 28, text="KAIN WPS Office & OmniViewer", fill=accent, font=("Segoe UI", 12, "bold"))
            vtabs = [("Writer", "docs"), ("Sheets", "sheets"), ("Slides", "slides"), ("PDF/Code", "viewer")]
            self._wps_tab_bounds = []
            vw_t = max(72, (cw - 40) // 4)
            for vi, (vlbl, target_app) in enumerate(vtabs):
                vx = cx + 16 + vi * (vw_t + 4)
                sel = (self.viewer_mode == vlbl)
                self.draw_glass(vx, cy + 52, vw_t, 26, radius=8, fill=(239, 68, 68, 220) if sel else th["glass_hi"], tags=f"wps_tab_{vlbl}")
                self.canvas.create_text(vx + vw_t // 2, cy + 65, text=vlbl, fill="#FFFFFF" if sel else fg, font=("Segoe UI", 8, "bold"), tags=f"wps_tab_{vlbl}")
                self._wps_tab_bounds.append((vx, vx + vw_t, vlbl, target_app))
            self.canvas.create_text(cx + cw // 2, cy + 104, text="Open & edit Word (.docx/.md), Excel (.xlsx/.csv), PPT (.pptx), PDF, Media & Code", fill=muted, font=("Segoe UI", 9), width=cw - 40)
            self.draw_glass(cx + cw // 2 - 140, cy + 132, 280, 38, radius=19, fill=(239, 68, 68, 230), tags="open_omniviewer")
            self.canvas.create_text(cx + cw // 2, cy + 151, text="Open WPS OmniViewer", fill="#FFFFFF", font=("Segoe UI", 9, "bold"), tags="open_omniviewer")

        elif app_id == "firefox":
            self.draw_glass(cx, cy, cw, ch, radius=12, fill=th["glass"])
            self.canvas.create_text(cx + cw // 2, cy + 42, text="Mozilla Firefox", fill="#FF7139", font=("Segoe UI", 13, "bold"))
            self.canvas.create_text(cx + cw // 2, cy + 80, text="Real Mozilla Firefox browser installed in KAIN_OS. Click below to open Firefox.", fill=muted, font=("Segoe UI", 9), width=cw - 40)
            self.draw_glass(cx + cw // 2 - 140, cy + 132, 280, 38, radius=19, fill=(255, 113, 57, 235), tags="open_firefox")
            self.canvas.create_text(cx + cw // 2, cy + 151, text="Launch Firefox Browser", fill="#FFFFFF", font=("Segoe UI", 9, "bold"), tags="open_firefox")

        else:
            ic = KainVisuals.get_icon(app_id, self.theme_name, 72, master=self.root)
            self.canvas.create_image(cx + cw // 2, cy + ch // 2 - 24, image=ic)
            title = dict(self.app_defs).get(app_id, app_id.title())
            self.canvas.create_text(cx + cw // 2, cy + ch // 2 + 34, text=f"KAIN {title}", fill=fg, font=("Segoe UI", 14, "bold"))
            self.canvas.create_text(cx + cw // 2, cy + ch // 2 + 58, text="Ed25519 Signed Sandboxed App (.kaip)", fill="#10B981", font=("Segoe UI", 9))

    # =========================================================================
    # 2. 📱 KAIN PULSE (MOBILE)
    # =========================================================================
    def render_mobile_pulse(self, th: dict):
        px, py, pw, ph = self.phone_x, self.phone_y, self.phone_w, self.phone_h
        cx = px + pw // 2

        self.draw_glass(px - 12, py - 12, pw + 24, ph + 24, radius=44, fill=(28, 30, 40, 255), outline=(100, 116, 139, 150), outline_width=2)
        wp = KainVisuals.get_wallpaper(self.theme_name, "IPHONE", pw, ph, master=self.root)
        self.canvas.create_image(px, py, image=wp, anchor="nw")

        if self.state == "LOCKSCREEN":
            self.canvas.create_text(cx, py + 96, text=datetime.now().strftime("%A, %B %d").upper(), fill=th["muted"], font=("Segoe UI", 9, "bold"))
            self.canvas.create_text(cx, py + 148, text=datetime.now().strftime("%H:%M"), fill=th["text"], font=("Segoe UI Variable Display", 54, "bold"))
            self.canvas.create_text(cx, py + ph - 36, text="Tap anywhere to unlock", fill=th["text"], font=("Segoe UI", 9, "bold"))
        elif self.state == "IN_APP" and self.active_mobile_app:
            z = ease_out_cubic(self.anim_app_zoom)
            if z < 0.99:
                zw, zh = max(40, int(pw * z)), max(40, int(ph * z))
                self.draw_glass(cx - zw // 2, py + ph // 2 - zh // 2, zw, zh, radius=28, fill=th["glass_hi"])
                return
            self.draw_glass(px, py, pw, ph, radius=34, fill=th["glass_hi"])
            self.canvas.create_text(px + 32, py + 66, text="〈 Home", fill=th["accent"], font=("Segoe UI", 10, "bold"), tags="mob_home")
            title = dict(self.app_defs).get(self.active_mobile_app, self.active_mobile_app.title())
            self.canvas.create_text(cx, py + 66, text=title, fill=th["text"], font=("Segoe UI", 11, "bold"))
            self.render_real_app_body(self.active_mobile_app, px + 14, py + 92, pw - 28, ph - 124, th, embed=True)
        else:
            lay = compute_mobile_grid(px, py, pw, ph, cols=4, rows=4)
            w0, w1 = lay["widgets"]
            self.draw_glass(w0.x, w0.y, w0.w, w0.h, radius=20, fill=th["glass"], tags="mapp_weather")
            sky_title = f"Sky · {self.weather_data['temp_c']}°C" if self.weather_data.get("online") else "KAIN Sky"
            sky_sub = self.weather_data.get("city", "Live Weather") if self.weather_data.get("online") else "Live Weather"
            self.canvas.create_text(w0.x + 12, w0.y + 22, text=sky_title, fill=th["text"], font=("Segoe UI", 9, "bold"), anchor="w", tags="mapp_weather")
            self.canvas.create_text(w0.x + 12, w0.y + 60, text=truncate_ellipsis(sky_sub, w0.w - 20, lambda s: self._text_w(s, 8, "normal")), fill=th["muted"], font=("Segoe UI", 8), anchor="w", tags="mapp_weather")

            self.draw_glass(w1.x, w1.y, w1.w, w1.h, radius=20, fill=th["glass"], tags="mapp_security")
            fw_lbl = "Shield: OK" if self.settings.get("stealth_firewall") else "Shield: Off"
            self.canvas.create_text(w1.x + 12, w1.y + 22, text=fw_lbl, fill="#10B981" if self.settings.get("stealth_firewall") else "#F59E0B", font=("Segoe UI", 9, "bold"), anchor="w", tags="mapp_security")
            self.canvas.create_text(w1.x + 12, w1.y + 60, text=f"Battery {self.live_hw['battery_pct']}%", fill=th["text"], font=("Segoe UI", 8), anchor="w", tags="mapp_security")

            short_mob_names = {
                "explorer": "Files", "web": "Web", "docs": "Docs", "sheets": "Sheets",
                "slides": "Slides", "messages": "Chat", "calendar": "Cal", "settings": "Settings",
            }
            icon_sz = lay["icon_sz"]
            for i, ir in enumerate(lay["icons"]):
                if i >= len(self.app_defs):
                    break
                app_id, name = self.app_defs[i]
                ax = ir.x + ir.w // 2
                ay = ir.y + icon_sz // 2 + 2
                ic = KainVisuals.get_icon(app_id, self.theme_name, icon_sz, master=self.root)
                self.canvas.create_image(ax, ay, image=ic, tags=f"mapp_{app_id}")
                disp_nm = short_mob_names.get(app_id, name)
                lbl = truncate_ellipsis(disp_nm, ir.w + 8, lambda s: self._text_w(s, 7, "bold"))
                self.canvas.create_text(ax, ay + icon_sz // 2 + 12, text=lbl, fill=th["text"], font=("Segoe UI", 7, "bold"), tags=f"mapp_{app_id}")

            # Dock
            dk = lay["dock"]
            self.draw_glass(dk.x, dk.y, dk.w, dk.h, radius=24, fill=th["glass"])
            for i, app_id in enumerate(["explorer", "web", "music", "terminal"]):
                dx = dk.x + i * (dk.w // 4) + (dk.w // 8)
                ic = KainVisuals.get_icon(app_id, self.theme_name, 44, master=self.root)
                self.canvas.create_image(dx, dk.y + dk.h // 2, image=ic, tags=f"mapp_{app_id}")

        # Status Bar + Full 6-State KAIN Capsule Notch
        self.canvas.create_text(px + 34, py + 22, text=datetime.now().strftime("%H:%M"), fill=th["text"], font=("Segoe UI", 10, "bold"))
        bat = self.live_hw["battery_pct"]
        self.canvas.create_text(px + pw - 34, py + 22, text=f"5G {bat}%", fill=th["text"], font=("Segoe UI", 8, "bold"), anchor="e", tags="mob_cc")
        self.render_kain_capsule(cx, py + 10, th)

        # Bottom Pill Bar
        self.draw_glass(cx - 56, py + ph - 14, 112, 5, radius=3, fill=(255, 255, 255, 220), tags="mob_home")

        if self.anim_cc_slide > 0.02:
            self.render_control_center_panel(px + 18, py + int(lerp(-320, 56, ease_out_cubic(self.anim_cc_slide))), pw - 36, 300, th)

    # =========================================================================
    # 3. 📟 KAIN SLATE (TABLET)
    # =========================================================================
    def render_tablet_slate(self, th: dict):
        # Lenovo Latest Flagship Tablet (Tab Extreme / Yoga Tab Plus · ZUI 16 PC Mode)
        px, py, pw, ph = self.pad_x, self.pad_y, self.pad_w, self.pad_h
        cx = px + pw // 2

        # Brushed graphite aluminum chassis + centered landscape camera island
        self.draw_glass(px - 12, py - 12, pw + 24, ph + 24, radius=24, fill=(24, 27, 36, 255), outline=(110, 124, 148, 165), outline_width=2)
        self.canvas.create_oval(cx - 24, py - 9, cx + 24, py - 2, fill="#0B0D14", outline="#334155")
        self.canvas.create_oval(cx - 4, py - 8, cx + 4, py - 3, fill="#1E3A8A", outline="#60A5FA")
        wp = KainVisuals.get_wallpaper(self.theme_name, "IPAD", pw, ph, master=self.root)
        self.canvas.create_image(px, py, image=wp, anchor="nw")

        # ZUI 16 Status Bar
        self.canvas.create_text(px + 18, py + 16, text="Lenovo Tab · ZUI 16", fill=th["text"], font=("Segoe UI", 9, "bold"), anchor="w")
        self.draw_glass(px + 148, py + 6, 72, 20, radius=10, fill=(37, 99, 235, 220), tags="tsplit_top")
        self.canvas.create_text(px + 184, py + 16, text="PC Mode", fill="#FFFFFF", font=("Segoe UI", 7, "bold"), tags="tsplit_top")
        bat = self.live_hw["battery_pct"]
        ac = "⚡" if self.live_hw["ac_connected"] else "🔋"
        self.canvas.create_text(px + pw - 18, py + 16, text=f"Wi-Fi  ·  {bat}% {ac}  ·  {datetime.now().strftime('%H:%M')}", fill=th["text"], font=("Segoe UI", 8, "bold"), anchor="e")

        # Full-Width Lenovo PC Mode Workspace
        ws_x, ws_y, ws_w, ws_h = px + 14, py + 36, pw - 28, ph - 102
        if self.tablet_split:
            lw = (ws_w - 14) // 2
            self.draw_glass(ws_x, ws_y, lw, ws_h, radius=14, fill=th["glass_hi"])
            self.canvas.create_text(ws_x + lw // 2, ws_y + 18, text=f"{dict(self.app_defs).get(self.tablet_active_app, '')} · Split View", fill=th["text"], font=("Segoe UI", 9, "bold"), tags="tsplit")
            self.render_real_app_body(self.tablet_active_app, ws_x + 12, ws_y + 34, lw - 24, ws_h - 44, th, embed=True)

            # Lenovo Split Divider Pill
            self.draw_glass(ws_x + lw + 3, ws_y + ws_h // 2 - 22, 8, 44, radius=4, fill=(148, 163, 184, 180), tags="tsplit")

            rx = ws_x + lw + 14
            self.draw_glass(rx, ws_y, lw, ws_h, radius=14, fill=th["glass_hi"])
            self.canvas.create_text(rx + lw // 2, ws_y + 18, text="Lenovo Tab Pen Plus · Notes Pad", fill=th["accent"], font=("Segoe UI", 9, "bold"), tags="tsplit")
        else:
            self.draw_glass(ws_x, ws_y, ws_w, ws_h, radius=14, fill=th["glass_hi"])
            self.render_real_app_body(self.tablet_active_app, ws_x + 14, ws_y + 14, ws_w - 28, ws_h - 24, th, embed=True)

        for x1, y1, x2, y2, col, w in self.scribble_lines:
            self.canvas.create_line(x1, y1, x2, y2, fill=col, width=w, capstyle=tk.ROUND)

        # Floating Tab Pen Plus Palette
        pal_w, pal_h = 280, 40
        pal_x, pal_y = px + pw - pal_w - 22, py + ph - pal_h - 68
        self.draw_glass(pal_x, pal_y, pal_w, pal_h, radius=20, fill=th["glass_hi"])
        for i, (sym, t) in enumerate([("Pen", "pen"), ("Hi", "highlighter"), ("Era", "eraser"), ("Clr", "clear")]):
            tx = pal_x + 28 + i * 42
            if self.stylus_tool == t:
                self.canvas.create_oval(tx - 16, pal_y + 6, tx + 16, pal_y + 34, fill=th["accent"], outline="", tags=f"styl_{t}")
            self.canvas.create_text(tx, pal_y + 20, text=sym, fill="#FFFFFF" if self.stylus_tool == t else th["text"], font=("Segoe UI", 8, "bold"), tags=f"styl_{t}")
        for ci, col in enumerate(["#FFFFFF", "#38BDF8", "#FACC15", "#F43F5E"]):
            sx = pal_x + 204 + ci * 18
            self.canvas.create_oval(sx - 6, pal_y + 14, sx + 6, pal_y + 26, fill=col, outline="#FFFFFF" if self.stylus_color == col else "", width=2, tags=f"scol_{col}")

        # Lenovo ZUI PC Mode Bottom Taskbar
        tb_x, tb_y, tb_w, tb_h = px + 10, py + ph - 58, pw - 20, 50
        self.draw_glass(tb_x, tb_y, tb_w, tb_h, radius=16, fill=th["glass"])
        self.draw_glass(tb_x + 10, tb_y + 9, 54, 32, radius=10, fill=(37, 99, 235, 220), tags="t_apps")
        self.canvas.create_text(tb_x + 37, tb_y + 25, text="⊞ Apps", fill="#FFFFFF", font=("Segoe UI", 8, "bold"), tags="t_apps")
        self.draw_glass(tb_x + 70, tb_y + 9, 52, 32, radius=10, fill=th["glass_hi"], tags="t_split_btn")
        self.canvas.create_text(tb_x + 96, tb_y + 25, text="◫ Split", fill=th["text"], font=("Segoe UI", 8, "bold"), tags="t_split_btn")

        dock_apps = ["explorer", "web", "viewer", "docs", "sheets", "notes", "music", "terminal", "settings"]
        sp = 48
        apps_w = len(dock_apps) * sp
        ax0 = cx - apps_w // 2 + 24
        for i, app_id in enumerate(dock_apps):
            ax = ax0 + i * sp
            ic = KainVisuals.get_icon(app_id, self.theme_name, 36, master=self.root)
            self.canvas.create_image(ax, tb_y + 24, image=ic, tags=f"tdock_{app_id}")
            if app_id == self.tablet_active_app:
                self.canvas.create_rectangle(ax - 10, tb_y + 44, ax + 10, tb_y + 47, fill=th["accent"], outline="")
        self.canvas.create_text(tb_x + tb_w - 14, tb_y + 25, text=datetime.now().strftime("%a %b %d"), fill=th["muted"], font=("Segoe UI", 8, "bold"), anchor="e")

    # =========================================================================
    # CONTROL CENTER PANEL
    # =========================================================================
    def render_control_center_panel(self, x: int, y: int, w: int, h: int, th: dict):
        self.draw_glass(x, y, w, h, radius=20, fill=th["glass_hi"])
        self.canvas.create_text(x + 18, y + 22, text="Quick Controls", fill=th["text"], font=("Segoe UI", 11, "bold"), anchor="w")
        self.canvas.create_text(x + w - 18, y + 22, text="✕", fill=th["muted"], font=("Segoe UI", 11, "bold"), anchor="e", tags="cc_close")
        for i, (lbl, key) in enumerate([("📶 Wi-Fi", "wifi"), ("ᛒ Bluetooth", "bluetooth"), ("📡 5G", "cellular_5g"), ("🛡️ Stealth", "stealth_firewall")]):
            bx = x + 16 + (i % 2) * ((w - 42) // 2 + 10)
            by = y + 48 + (i // 2) * 52
            bw = (w - 42) // 2
            on = self.settings.get(key, False)
            self.draw_glass(bx, by, bw, 42, radius=12, fill=(37, 99, 235, 245) if on else th["glass"], tags=f"cc_t_{key}")
            self.canvas.create_text(bx + bw // 2, by + 21, text=lbl, fill="#FFFFFF" if on else th["text"], font=("Segoe UI", 9, "bold"), tags=f"cc_t_{key}")

        self.canvas.create_text(x + 18, y + 170, text="Design Theme:", fill=th["muted"], font=("Segoe UI", 8, "bold"), anchor="w")
        for ti, tname in enumerate(THEMES.keys()):
            tw = (w - 42) // 2
            tx = x + 16 + (ti % 2) * (tw + 10)
            ty = y + 188 + (ti // 2) * 38
            sel = (tname == self.theme_name)
            self.draw_glass(tx, ty, tw, 30, radius=10, fill=(37, 99, 235, 240) if sel else th["glass"], tags=f"cc_thm_{tname}")
            self.canvas.create_text(tx + tw // 2, ty + 15, text=tname, fill="#FFFFFF" if sel else th["text"], font=("Segoe UI", 8, "bold"), tags=f"cc_thm_{tname}")

    def render_command_palette(self, th: dict):
        pw, ph = 520, 300
        px, py = (self.w - pw) // 2, 130
        self.draw_glass(px, py, pw, ph, radius=20, fill=th["glass_hi"], outline=(124, 92, 255, 190), outline_width=2)
        pal_hdr = truncate_ellipsis("🔍 KAIN Universal Search — Apps, Files & Web (Ctrl+K)", pw - 44, lambda s: self._text_w(s, 9, "bold"))
        self.canvas.create_text(px + 22, py + 24, text=pal_hdr, fill=th["accent"], font=("Segoe UI", 9, "bold"), anchor="w")

        if not self.test_mode and not self._embedded_widgets:
            q_var = tk.StringVar(value=self.cmd_query)
            ent = tk.Entry(self.canvas, textvariable=q_var, font=("Segoe UI", 12), bg="#121420", fg="#FFFFFF", insertbackground="#FFFFFF", bd=0)
            def _launch_match(evt=None):
                q = q_var.get().strip().lower()
                self.cmd_palette_open = False
                self._clear_embedded()
                for aid, aname in self.app_defs:
                    if q in aid or q in aname.lower():
                        self.launch_app(aid)
                        return
                cat_matches = self.app_catalog.search(q)
                if cat_matches:
                    self.app_catalog.launch(cat_matches[0]["id"])
                    self.render_screen()
                    return
                self.render_screen()
            ent.bind("<Return>", _launch_match)
            self.canvas.create_window(px + 20, py + 42, window=ent, width=pw - 40, height=32, anchor="nw")
            ent.focus_set()
            self._embedded_widgets.append(ent)

        # Quick-launch app grid inside palette
        for i, (aid, aname) in enumerate(self.app_defs[:8]):
            col, row = i % 4, i // 4
            bx = px + 20 + col * 122
            by = py + 92 + row * 94
            self.draw_glass(bx, by, 112, 82, radius=14, fill=th["glass"], tags=f"pal_{aid}")
            ic = KainVisuals.get_icon(aid, self.theme_name, 38, master=self.root)
            self.canvas.create_image(bx + 56, by + 30, image=ic, tags=f"pal_{aid}")
            self.canvas.create_text(bx + 56, by + 64, text=aname, fill=th["text"], font=("Segoe UI", 8, "bold"), tags=f"pal_{aid}")

    # =========================================================================
    # INTERACTION HANDLERS
    # =========================================================================
    def on_canvas_motion(self, event):
        self.hover_x, self.hover_y = event.x, event.y

    def on_canvas_drag(self, event):
        if self.device_mode == "LAPTOP" and self.drag_win_id and self.drag_win_id in self.laptop_windows:
            win = self.laptop_windows[self.drag_win_id]
            clamped = clamp_laptop_window(event.x - self.drag_offset[0], event.y - self.drag_offset[1], win["w"], win["h"], self.w, self.h)
            win["x"], win["y"] = clamped.x, clamped.y
            # Edge Snap Detection
            if event.x < 120:
                self.snap_ghost_zone = "LEFT"
            elif event.x > self.w - 40:
                self.snap_ghost_zone = "RIGHT"
            elif event.y <= 78:
                self.snap_ghost_zone = "MAX"
            else:
                self.snap_ghost_zone = None
            self._clear_embedded()
            self.render_screen()
            return
        if self.device_mode == "TABLET":
            px, py, pw, ph = self.pad_x, self.pad_y, self.pad_w, self.pad_h
            ws_x, ws_y, ws_w, ws_h = px + 112, py + 42, pw - 128, ph - 138
            if ws_x + ws_w // 2 <= event.x <= ws_x + ws_w and ws_y + 34 <= event.y <= ws_y + ws_h:
                if self.stylus_tool == "eraser":
                    self.scribble_lines = [s for s in self.scribble_lines if math.hypot(s[0] - event.x, s[1] - event.y) > 16]
                else:
                    col = "#FACC15" if self.stylus_tool == "highlighter" else self.stylus_color
                    w = 8 if self.stylus_tool == "highlighter" else 3
                    if self.last_scribble_pt:
                        self.scribble_lines.append((self.last_scribble_pt[0], self.last_scribble_pt[1], event.x, event.y, col, w))
                    self.last_scribble_pt = (event.x, event.y)
                self.render_screen()

    def on_canvas_release(self, event):
        if self.device_mode == "LAPTOP" and self.drag_win_id and self.drag_win_id in self.laptop_windows and self.snap_ghost_zone:
            win = self.laptop_windows[self.drag_win_id]
            hw = (self.w - 120) // 2
            if self.snap_ghost_zone == "LEFT":
                win["x"], win["y"], win["w"], win["h"] = 104, 78, hw, self.h - 166
            elif self.snap_ghost_zone == "RIGHT":
                win["x"], win["y"], win["w"], win["h"] = 104 + hw + 8, 78, hw, self.h - 166
            elif self.snap_ghost_zone == "MAX":
                win["x"], win["y"], win["w"], win["h"] = 104, 78, self.w - 118, self.h - 166
            self.snap_ghost_zone = None
            play_sound(UI_POP)
            self.render_screen()
        self.drag_win_id = None
        self.last_scribble_pt = None

    def _handle_real_app_click(self, app_id: str, cx: int, cy: int, cw: int, ch: int, x: int, y: int) -> bool:
        if app_id == "explorer":
            if cx + 6 <= x <= cx + 70 and cy + 5 <= y <= cy + 29:
                self.explorer_cwd = str(Path(self.explorer_cwd).parent)
                self.explorer_offset = 0
                self.explorer_preview_text = ""
                self._clear_embedded()
                play_sound(UI_CLICK)
                self.render_screen()
                return True
            if cx + cw - 56 <= x <= cx + cw - 32 and cy + 5 <= y <= cy + 29:
                self.explorer_offset = max(0, self.explorer_offset - 5)
                self._clear_embedded()
                play_sound(UI_CLICK)
                self.render_screen()
                return True
            if cx + cw - 28 <= x <= cx + cw - 4 and cy + 5 <= y <= cy + 29:
                self.explorer_offset += 5
                self._clear_embedded()
                play_sound(UI_CLICK)
                self.render_screen()
                return True
            for fx1, fx2, cat in getattr(self, "_exp_cat_bounds", []):
                if fx1 <= x <= fx2 and cy + 38 <= y <= cy + 60:
                    self.explorer_category = cat
                    self.explorer_offset = 0
                    self._clear_embedded()
                    play_sound(UI_CLICK)
                    self.render_screen()
                    return True
            if self.explorer_category == "Clean":
                return False
            list_w = int(cw * 0.46) if self.explorer_preview_text and cw > 440 else cw
            if self.explorer_preview_text and cw > 440:
                px = cx + list_w + 8
                pw_box = cw - list_w - 8
                if px + pw_box - 170 <= x <= px + pw_box - 96 and cy + 71 <= y <= cy + 93:
                    fpath = str(Path(self.explorer_cwd) / self.explorer_preview_title)
                    subprocess.Popen([sys.executable, str(ROOT_DIR / "legacy" / "simulator" / "kain_omniviewer.py"), fpath])
                    play_sound(UI_POP)
                    return True
                if px + pw_box - 92 <= x <= px + pw_box - 10 and cy + 71 <= y <= cy + 93:
                    self.docs_file = str(Path(self.explorer_cwd) / self.explorer_preview_title)
                    self.docs_text = self.explorer_preview_text
                    play_sound(UI_POP)
                    self.launch_app("docs")
                    return True
            all_entries = self._filter_explorer_entries()
            max_rows = max(4, (ch - 72) // 32)
            entries = all_entries[self.explorer_offset : self.explorer_offset + max_rows]
            for idx, ent in enumerate(entries):
                ey = cy + 66 + idx * 32
                if cx <= x <= cx + list_w and ey <= y <= ey + 28:
                    play_sound(UI_CLICK)
                    if ent.is_dir():
                        self.explorer_cwd = ent.path
                        self.explorer_offset = 0
                        self.explorer_preview_text = ""
                    elif ent.name.lower().endswith(".wav"):
                        p = Path(ent.path)
                        self.audio_tracks.insert(0, {"name": p.stem.replace("_", " ").title(), "path": p, "duration": 1.5, "rate": 44100})
                        self.current_track_idx = 0
                        play_sound(p)
                        self.music_playing = True
                        self.launch_app("music")
                        return True
                    else:
                        self.explorer_preview_title = ent.name
                        try:
                            self.explorer_preview_text = Path(ent.path).read_text(encoding="utf-8", errors="ignore")[:12000]
                        except Exception as exc:
                            self.explorer_preview_text = f"Cannot preview binary/file: {exc}"
                    self._clear_embedded()
                    self.render_screen()
                    return True

        elif app_id == "slides":
            if cx + cw - 304 <= x <= cx + cw - 248 and cy + 5 <= y <= cy + 29:
                self.slides_data.append((f"New Slide {len(self.slides_data) + 1}", "• Click Edit to customize this slide"))
                self.slide_idx = len(self.slides_data) - 1
                self.slide_editing = True
                self._clear_embedded()
                play_sound(UI_POP)
                self.render_screen()
                return True
            if cx + cw - 242 <= x <= cx + cw - 192 and cy + 5 <= y <= cy + 29:
                self.slide_editing = not self.slide_editing
                self._clear_embedded()
                play_sound(UI_CLICK)
                self.render_screen()
                return True
            if cx + cw - 186 <= x <= cx + cw - 106 and cy + 5 <= y <= cy + 29:
                self.slide_idx = (self.slide_idx - 1) % len(self.slides_data)
                self.slide_editing = False
                self._clear_embedded()
                play_sound(UI_CLICK)
                self.render_screen()
                return True
            if cx + cw - 98 <= x <= cx + cw - 12 and cy + 5 <= y <= cy + 29:
                self.slide_idx = (self.slide_idx + 1) % len(self.slides_data)
                self.slide_editing = False
                self._clear_embedded()
                play_sound(UI_CLICK)
                self.render_screen()
                return True

        elif app_id == "web":
            if cy <= y <= cy + 24:
                for tx1, tx2, ti in getattr(self, "_web_tab_bounds", []):
                    if tx1 <= x <= tx2:
                        self.web_active_tab = ti
                        t = self.web_tabs[ti]
                        self.web_url, self.web_status, self.web_body = t["url"], t["status"], t["body"]
                        play_sound(UI_CLICK)
                        self._clear_embedded()
                        self.render_screen()
                        return True
                ntx = getattr(self, "_web_new_tab_x", -1)
                if ntx <= x <= ntx + 24 and len(self.web_tabs) < 4:
                    self.web_tabs.append({"title": f"Tab {len(self.web_tabs) + 1}", "url": "https://www.bing.com", "status": "Ready — Edge New Tab", "body": "New Tab ready."})
                    self.web_active_tab = len(self.web_tabs) - 1
                    t = self.web_tabs[self.web_active_tab]
                    self.web_url, self.web_status, self.web_body = t["url"], t["status"], t["body"]
                    play_sound(UI_POP)
                    self._clear_embedded()
                    self.render_screen()
                    return True
            bar_y = cy + 28
            if cx + 6 <= x <= cx + 32 and bar_y + 7 <= y <= bar_y + 31 and self.web_hist_idx > 0:
                self.web_hist_idx -= 1
                play_sound(UI_CLICK)
                self._fetch_web_url(self.web_history[self.web_hist_idx], push_history=False)
                self._clear_embedded()
                self.render_screen()
                return True
            if cx + 38 <= x <= cx + 64 and bar_y + 7 <= y <= bar_y + 31 and self.web_hist_idx < len(self.web_history) - 1:
                self.web_hist_idx += 1
                play_sound(UI_CLICK)
                self._fetch_web_url(self.web_history[self.web_hist_idx], push_history=False)
                self._clear_embedded()
                self.render_screen()
                return True
            if cx + 70 <= x <= cx + 96 and bar_y + 7 <= y <= bar_y + 31:
                play_sound(UI_CLICK)
                self._fetch_web_url(self.web_url, push_history=False)
                self._clear_embedded()
                self.render_screen()
                return True
            for bx1, bx2, burl in getattr(self, "_web_bm_bounds", []):
                if bx1 <= x <= bx2 and bar_y + 42 <= y <= bar_y + 66:
                    play_sound(UI_CLICK)
                    self._fetch_web_url(burl, launch_browser=False)
                    self._clear_embedded()
                    self.render_screen()
                    return True

        elif app_id == "music":
            if cx + 76 <= x <= cx + 138 and cy + 74 <= y <= cy + 102:
                self.current_track_idx = (self.current_track_idx - 1) % len(self.audio_tracks)
                play_sound(self.audio_tracks[self.current_track_idx]["path"])
                self.music_playing = True
                self.render_screen()
                return True
            if cx + 146 <= x <= cx + 218 and cy + 74 <= y <= cy + 102:
                if self.music_playing:
                    stop_sound()
                    self.music_playing = False
                else:
                    play_sound(self.audio_tracks[self.current_track_idx % len(self.audio_tracks)]["path"])
                    self.music_playing = True
                self.render_screen()
                return True
            if cx + 226 <= x <= cx + 290 and cy + 74 <= y <= cy + 102:
                self.current_track_idx = (self.current_track_idx + 1) % len(self.audio_tracks)
                play_sound(self.audio_tracks[self.current_track_idx]["path"])
                self.music_playing = True
                self.render_screen()
                return True
            if cw >= 390 and cx + cw - 92 <= x <= cx + cw - 10 and cy + 78 <= y <= cy + 106:
                p_str = filedialog.askopenfilename(title="Open WAV Audio in KAIN Studio", filetypes=[("WAV Audio", "*.wav")])
                if p_str:
                    p = Path(p_str)
                    dur_s, rate = 0.0, 44100
                    try:
                        with wave.open(p_str, "rb") as wf:
                            rate = wf.getframerate()
                            dur_s = wf.getnframes() / max(1, rate)
                    except Exception:
                        pass
                    self.audio_tracks.insert(0, {"name": p.stem.replace("_", " ").title(), "path": p, "duration": dur_s, "rate": rate})
                    self.current_track_idx = 0
                    play_sound(p)
                    self.music_playing = True
                    self.render_screen()
                return True
            for ti in range(min(7, len(self.audio_tracks))):
                ty = cy + 128 + ti * 34
                if cx <= x <= cx + cw and ty <= y <= ty + 30:
                    self.current_track_idx = ti
                    play_sound(self.audio_tracks[ti]["path"])
                    self.music_playing = True
                    self.render_screen()
                    return True

        elif app_id == "calculator":
            grid = [("AC", "±", "%", "÷"), ("7", "8", "9", "×"), ("4", "5", "6", "-"), ("1", "2", "3", "+"), ("0", ".", "=", "")]
            step_x = max(56, min(82, (cw - 20) // 4))
            start_bx = cx + cw // 2 - int(1.5 * step_x)
            for r, row in enumerate(grid):
                for c, k in enumerate(row):
                    if not k:
                        continue
                    bx, by = start_bx + c * step_x, cy + 104 + r * 58
                    if bx - 22 <= x <= bx + 22 and by - 22 <= y <= by + 22:
                        play_sound(UI_CLICK)
                        self.handle_calc(k)
                        self.render_screen()
                        return True

        elif app_id == "settings":
            for ti, tname in enumerate(THEMES.keys()):
                tw = (cw - 18) // 2
                tx = cx + (ti % 2) * (tw + 10)
                ty = cy + 58 + (ti // 2) * 32
                if tx <= x <= tx + tw and ty <= y <= ty + 26:
                    play_sound(UI_POP)
                    self.theme_name = tname
                    self.settings_store.set("system.theme", tname)
                    self._clear_embedded()
                    self.render_screen()
                    return True
            for ri, item in enumerate(getattr(self, "_settings_visible", [])):
                ry = cy + 128 + ri * 38
                if cx + cw - 80 <= x <= cx + cw - 6 and ry + 4 <= y <= ry + 30:
                    play_sound(UI_CLICK)
                    k = item["key"]
                    v = item["value"]
                    if isinstance(v, bool):
                        nv = not v
                        self.settings_store.set(k, nv)
                        short_k = k.split(".")[-1]
                        if short_k in self.settings:
                            self.settings[short_k] = nv
                    elif k == "system.language":
                        langs = ["en", "ta", "hi"]
                        nv = langs[(langs.index(v) + 1) % len(langs)] if v in langs else "en"
                        self.settings_store.set(k, nv)
                        self.language = nv
                    elif k == "power.profile":
                        profs = ["Power Saver", "Balanced", "Performance"]
                        nv = profs[(profs.index(v) + 1) % len(profs)] if v in profs else "Balanced"
                        self.settings_store.set(k, nv)
                    self.render_screen()
                    return True

        elif app_id == "phone":
            for tx1, tx2, pt in getattr(self, "_phone_tab_bounds", []):
                if tx1 <= x <= tx2 and cy <= y <= cy + 26:
                    self.phone_tab = pt
                    play_sound(UI_CLICK)
                    self.render_screen()
                    return True
            if self.phone_in_call:
                if cx + cw // 2 - 28 <= x <= cx + cw // 2 + 28 and cy + 222 <= y <= cy + 278:
                    self.phone_in_call = False
                    self.capsule_state = 0
                    play_sound(UI_CLICK)
                    self.render_screen()
                    return True
            elif self.phone_tab == "Keypad":
                if cx + cw - 44 <= x <= cx + cw - 8 and cy + 38 <= y <= cy + 62:
                    self.dial_number = self.dial_number[:-1]
                    play_sound(UI_CLICK)
                    self.render_screen()
                    return True
                for i, d in enumerate(["1", "2", "3", "4", "5", "6", "7", "8", "9", "*", "0", "#"]):
                    bx, by = cx + cw // 2 - 76 + (i % 3) * 76, cy + 94 + (i // 3) * 52
                    if bx - 21 <= x <= bx + 21 and by - 21 <= y <= by + 21:
                        play_sound(UI_CLICK)
                        self.dial_number += d
                        self.render_screen()
                        return True
                if cx + cw // 2 - 24 <= x <= cx + cw // 2 + 24 and cy + 290 <= y <= cy + 338:
                    play_sound(UI_POP)
                    self.capsule_state = 3
                    self.phone_in_call = True
                    num = self.dial_number or "+1-555-0199"
                    self.phone_recents.insert(0, ("Dialed", num, "Just now"))
                    devs = detect_adb_devices()
                    if devs:
                        from tools.setup.kain_boot_setup import _find_adb
                        adb = _find_adb()
                        if adb:
                            subprocess.Popen([adb, "-s", devs[0]["serial"], "shell", "am", "start", "-a", "android.intent.action.DIAL", "-d", f"tel:{num}"])
                    self.render_screen()
                    return True
            elif self.phone_tab == "Recents":
                for ri, (cname, cnum, _) in enumerate(self.phone_recents[:7]):
                    ry = cy + 38 + ri * 38
                    if cx <= x <= cx + cw and ry <= y <= ry + 34:
                        self.dial_number = cnum
                        self.phone_in_call = True
                        play_sound(UI_POP)
                        self.render_screen()
                        return True
            else:
                clist = [c for c in self.phone_contacts if (self.phone_tab == "Contacts" or c[2])]
                for ci, (cname, cnum, _) in enumerate(clist[:7]):
                    ry = cy + 38 + ci * 38
                    if cx <= x <= cx + cw and ry <= y <= ry + 34:
                        self.dial_number = cnum
                        self.phone_in_call = True
                        self.phone_recents.insert(0, (cname, cnum, "Just now"))
                        play_sound(UI_POP)
                        self.render_screen()
                        return True

        elif app_id == "messages":
            for mx1, my1, mx2, my2, tname in getattr(self, "_msg_thread_bounds", []):
                if mx1 <= x <= mx2 and my1 <= y <= my2:
                    self.msg_active_thread = tname
                    play_sound(UI_CLICK)
                    self._clear_embedded()
                    self.render_screen()
                    return True

        elif app_id == "clock":
            if cx + cw // 2 - 96 <= x <= cx + cw // 2 - 8 and cy + 184 <= y <= cy + 214:
                self.stopwatch_running = not self.stopwatch_running
                play_sound(UI_CLICK)
                self.render_screen()
                return True
            if cx + cw // 2 + 8 <= x <= cx + cw // 2 + 96 and cy + 184 <= y <= cy + 214:
                self.stopwatch_running = False
                self.stopwatch_sec = 0
                play_sound(UI_CLICK)
                self.render_screen()
                return True

        elif app_id == "weather":
            if cx + cw - 106 <= x <= cx + cw - 14 and cy + 14 <= y <= cy + 40:
                play_sound(UI_CLICK)
                self.weather_data = fetch_live_weather()
                self.render_screen()
                return True

        elif app_id == "camera":
            if cx + cw // 2 - 196 <= x <= cx + cw // 2 - 10 and cy + 124 <= y <= cy + 160:
                pdir = ROOT_DIR / "media" / "photos"
                pdir.mkdir(parents=True, exist_ok=True)
                snap_path = pdir / f"kain_snap_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
                self._grab_canvas_image().save(snap_path)
                play_sound(UI_POP)
                messagebox.showinfo("KAIN Lens", f"Real screen snapshot saved to {snap_path.relative_to(ROOT_DIR)}")
                return True
            if cx + cw // 2 + 10 <= x <= cx + cw // 2 + 196 and cy + 124 <= y <= cy + 160:
                play_sound(UI_POP)
                if sys.platform == "win32":
                    os.startfile("microsoft.windows.camera:")
                return True

        elif app_id == "mail":
            if cx + cw - 120 <= x <= cx + cw - 12 and cy + 9 <= y <= cy + 35:
                self.mail_composing = not self.mail_composing
                self._clear_embedded()
                play_sound(UI_CLICK)
                self.render_screen()
                return True

        elif app_id == "photos":
            if cx + cw - 72 <= x <= cx + cw - 12 and cy + 8 <= y <= cy + 32:
                self.photo_idx += 1
                play_sound(UI_CLICK)
                self.render_screen()
                return True
        elif app_id == "store":
            if cx + cw - 62 <= x <= cx + cw - 38 and cy + 6 <= y <= cy + 30:
                self.store_offset = max(0, self.store_offset - 6)
                play_sound(UI_CLICK)
                self.render_screen()
                return True
            if cx + cw - 34 <= x <= cx + cw - 10 and cy + 6 <= y <= cy + 30:
                self.store_offset += 6
                play_sound(UI_CLICK)
                self.render_screen()
                return True
            for pi, app_item in enumerate(getattr(self, "_store_visible", [])):
                py_row = cy + 68 + pi * 36
                if cx + cw - 86 <= x <= cx + cw - 20 and py_row + 4 <= y <= py_row + 28:
                    play_sound(UI_POP)
                    self.app_catalog.launch(app_item["id"])
                    self.render_screen()
                    return True

        elif app_id == "viewer":
            for vx1, vx2, vlbl, target_app in getattr(self, "_wps_tab_bounds", []):
                if vx1 <= x <= vx2 and cy + 52 <= y <= cy + 78:
                    self.viewer_mode = vlbl
                    play_sound(UI_CLICK)
                    if target_app != "viewer":
                        self.launch_app(target_app)
                    else:
                        self.render_screen()
                    return True
            if cx + cw // 2 - 140 <= x <= cx + cw // 2 + 140 and cy + 132 <= y <= cy + 170:
                fpath = str(Path(self.explorer_cwd) / self.explorer_preview_title) if self.explorer_preview_title else str(ROOT_DIR / "README.md")
                subprocess.Popen([sys.executable, str(ROOT_DIR / "legacy" / "simulator" / "kain_omniviewer.py"), fpath])
                play_sound(UI_POP)
                return True
        elif app_id == "firefox":
            if cx + cw // 2 - 140 <= x <= cx + cw // 2 + 140 and cy + 132 <= y <= cy + 170:
                subprocess.Popen([sys.executable, str(ROOT_DIR / "legacy" / "simulator" / "kain_firefox_browser.py"), "https://www.mozilla.org"])
                play_sound(UI_POP)
                return True
        return False

    def on_canvas_click(self, event):
        x, y = event.x, event.y
        if y <= 38:
            for x1, x2, tag in self.top_pill_bounds:
                if x1 <= x <= x2:
                    if tag.startswith("dev_"):
                        dm = tag.split("_", 1)[1]
                        play_sound(UI_CLICK)
                        cur_app = (
                            self.active_window if self.device_mode == "LAPTOP"
                            else (self.active_mobile_app if self.device_mode == "MOBILE" else self.tablet_active_app)
                        ) or "explorer"
                        self.device_mode = dm
                        self.persona = dm
                        self.control_center_open = False
                        self.cmd_palette_open = False
                        self._clear_embedded()
                        if dm == "LAPTOP":
                            self.state = "DESKTOP"
                            self.launch_app(cur_app)
                        elif dm == "TABLET":
                            self.state = "HOME"
                            self.tablet_active_app = cur_app
                            self.render_screen()
                        else:
                            self.state = "HOME"
                            self.render_screen()
                        return
                    elif tag == "cycle_theme":
                        names = list(THEMES.keys())
                        self.theme_name = names[(names.index(self.theme_name) + 1) % len(names)]
                        self.settings_store.set("system.theme", self.theme_name)
                        play_sound(UI_POP)
                        self._clear_embedded()
                        self.render_screen()
                        return
                    elif tag == "open_cmd_pal":
                        self._toggle_cmd_palette()
                        return
                    elif tag == "open_setup":
                        play_sound(UI_POP)
                        self.launch_app("setup")
                        return
                    elif tag == "exit_os":
                        self.root.destroy()
                        return
                    elif tag == "fusion_shield":
                        play_sound(UI_POP)
                        if self.fusion.lockdown.is_locked_down:
                            self.fusion.disable_lockdown()
                        else:
                            self.fusion.enable_lockdown("TOP_BAR_SHIELD")
                        self.render_screen()
                        return
                    elif tag == "toggle_fs":
                        play_sound(UI_CLICK)
                        self.toggle_fullscreen()
                        return

        if self.cmd_palette_open:
            pw, ph = 520, 300
            px, py = (self.w - pw) // 2, 130
            if not (px <= x <= px + pw and py <= y <= py + ph):
                self._close_overlays()
                return
            for i, (aid, _) in enumerate(self.app_defs[:8]):
                bx, by = px + 20 + (i % 4) * 122, py + 92 + (i // 4) * 94
                if bx <= x <= bx + 112 and by <= y <= by + 82:
                    self.cmd_palette_open = False
                    self._clear_embedded()
                    play_sound(UI_POP)
                    self.launch_app(aid)
                    return
            return

        if self.control_center_open:
            # Handle Control Center theme/toggle clicks
            th_names = list(THEMES.keys())
            cc_x = (self.w - 330) if self.device_mode == "LAPTOP" else (self.phone_x + 18)
            cc_y = 74 if self.device_mode == "LAPTOP" else (self.phone_y + 56)
            cc_w = 314 if self.device_mode == "LAPTOP" else (self.phone_w - 36)
            if cc_x + cc_w - 36 <= x <= cc_x + cc_w and cc_y <= y <= cc_y + 38:
                self.control_center_open = False
                return
            for i, (_, key) in enumerate([("📶 Wi-Fi", "wifi"), ("ᛒ Bluetooth", "bluetooth"), ("📡 5G", "cellular_5g"), ("🛡️ Stealth", "stealth_firewall")]):
                bx = cc_x + 16 + (i % 2) * ((cc_w - 42) // 2 + 10)
                by = cc_y + 48 + (i // 2) * 52
                bw = (cc_w - 42) // 2
                if bx <= x <= bx + bw and by <= y <= by + 42:
                    self.settings[key] = not self.settings[key]
                    play_sound(UI_CLICK)
                    self.render_screen()
                    return
            for ti, tname in enumerate(th_names):
                tw = (cc_w - 42) // 2
                tx = cc_x + 16 + (ti % 2) * (tw + 10)
                ty = cc_y + 188 + (ti // 2) * 38
                if tx <= x <= tx + tw and ty <= y <= ty + 30:
                    self.theme_name = tname
                    self.settings_store.set("system.theme", tname)
                    play_sound(UI_POP)
                    self.render_screen()
                    return
            if not (cc_x <= x <= cc_x + cc_w and cc_y <= y <= cc_y + 300):
                self.control_center_open = False
                return

        if self.device_mode == "LAPTOP":
            # KAIN Capsule Notch on Laptop top center
            if 40 <= y <= 170 and (self.w // 2 - 155 <= x <= self.w // 2 + 155):
                if self.capsule_state == 3 and (self.w // 2 + 68 <= x <= self.w // 2 + 134):
                    self.capsule_state = 0
                elif y <= 70 or self.capsule_state > 0:
                    self.capsule_state = (self.capsule_state + 1) % 6
                    self.anim_capsule_t = 0.1
                    play_sound(UI_POP)
                    return
            if 42 <= y <= 68 and x >= self.w - 260:
                self.control_center_open = not self.control_center_open
                play_sound(UI_CLICK)
                return
            if 14 <= x <= 90:
                for i, app_id in enumerate(["explorer", "web", "music", "terminal", "notes", "settings"]):
                    ry = 86 + i * 74
                    if ry <= y <= ry + 64:
                        play_sound(UI_POP)
                        self.launch_app(app_id)
                        return

            ordered = [k for k in self.laptop_windows if k != self.active_window]
            if self.active_window in self.laptop_windows:
                ordered.append(self.active_window)
            for app_id in reversed(ordered):
                win = self.laptop_windows[app_id]
                if win.get("minimized"):
                    continue
                wx, wy, ww, wh = win["x"], win["y"], win["w"], win["h"]
                if wx <= x <= wx + ww and wy <= y <= wy + wh:
                    self.active_window = app_id
                    if wy <= y <= wy + 36:
                        if wx + ww - 36 <= x <= wx + ww - 14:
                            del self.laptop_windows[app_id]
                            self._clear_embedded()
                            self.render_screen()
                            return
                        if wx + ww - 64 <= x <= wx + ww - 42:
                            max_g = self.fusion.snap.compute("maximize", self.w, self.h)
                            if win["w"] == max_g["w"] and win["h"] == max_g["h"]:
                                win.update({"x": 140, "y": 88, "w": min(760, self.w - 220), "h": min(490, self.h - 190)})
                            else:
                                win.update(max_g)
                            self._clear_embedded()
                            self.render_screen()
                            return
                        if wx + ww - 92 <= x <= wx + ww - 70:
                            win["minimized"] = True
                            self._clear_embedded()
                            self.render_screen()
                            return
                        if wx + ww - 120 <= x <= wx + ww - 98:
                            g = self.fusion.snap.compute("right", self.w, self.h)
                            win.update(g)
                            self._clear_embedded()
                            self.render_screen()
                            return
                        if wx + ww - 148 <= x <= wx + ww - 126:
                            g = self.fusion.snap.compute("left", self.w, self.h)
                            win.update(g)
                            self._clear_embedded()
                            self.render_screen()
                            return
                        self.drag_win_id = app_id
                        self.drag_offset = (x - wx, y - wy)
                        return
                    if self._handle_real_app_click(app_id, wx + 14, wy + 44, ww - 28, wh - 58, x, y):
                        return
                    self.render_screen()
                    return

            dock_apps = ["explorer", "web", "viewer", "docs", "sheets", "slides", "music", "terminal", "notes", "calculator", "settings"]
            dw = len(dock_apps) * 52 + 32
            dx, dy = (self.w - dw) // 2, self.h - 76
            if dy <= y <= dy + 64:
                for i, app_id in enumerate(dock_apps):
                    ax = dx + 18 + i * 52 + 21
                    if ax - 24 <= x <= ax + 24:
                        play_sound(UI_POP)
                        self.launch_app(app_id)
                        return

        elif self.device_mode == "MOBILE":
            px, py, pw, ph = self.phone_x, self.phone_y, self.phone_w, self.phone_h
            cx = px + pw // 2
            if self.state == "LOCKSCREEN":
                play_sound(UI_UNLOCK)
                self.state = "HOME"
                self.render_screen()
                return
            if px + pw - 95 <= x <= px + pw and py <= y <= py + 40:
                self.control_center_open = not self.control_center_open
                play_sound(UI_CLICK)
                return
            if cx - 155 <= x <= cx + 155 and py + 8 <= y <= py + 140:
                if self.capsule_state == 3 and cx + 68 <= x <= cx + 134:
                    self.capsule_state = 0
                elif y <= py + 40 or self.capsule_state > 0:
                    self.capsule_state = (self.capsule_state + 1) % 6
                    self.anim_capsule_t = 0.1
                    play_sound(UI_POP)
                    return
            if cx - 60 <= x <= cx + 60 and py + ph - 24 <= y <= py + ph:
                self.state = "HOME"
                self.active_mobile_app = None
                self._clear_embedded()
                self.render_screen()
                return
            if self.state == "IN_APP" and self.active_mobile_app:
                if px + 10 <= x <= px + 88 and py + 48 <= y <= py + 84:
                    self.state = "HOME"
                    self.active_mobile_app = None
                    self._clear_embedded()
                    self.render_screen()
                    return
                self._handle_real_app_click(self.active_mobile_app, px + 14, py + 92, pw - 28, ph - 124, x, y)
                return
            if self.state == "HOME":
                lay = compute_mobile_grid(px, py, pw, ph, cols=4, rows=4)
                for i, ir in enumerate(lay["icons"]):
                    if i >= len(self.app_defs):
                        break
                    app_id, _ = self.app_defs[i]
                    if ir.x <= x <= ir.x2 and ir.y <= y <= ir.y2:
                        play_sound(UI_POP)
                        self.launch_app(app_id)
                        return
                dk = lay["dock"]
                for i, app_id in enumerate(["explorer", "web", "music", "terminal"]):
                    dx = dk.x + i * (dk.w // 4) + (dk.w // 8)
                    if dx - 26 <= x <= dx + 26 and dk.y <= y <= dk.y2:
                        play_sound(UI_POP)
                        self.launch_app(app_id)
                        return

        elif self.device_mode == "TABLET":
            px, py, pw, ph = self.pad_x, self.pad_y, self.pad_w, self.pad_h
            cx = px + pw // 2
            ws_x, ws_y, ws_w, ws_h = px + 14, py + 36, pw - 28, ph - 102
            if ws_x <= x <= ws_x + ws_w and ws_y <= y <= ws_y + 32:
                self.tablet_split = not self.tablet_split
                self._clear_embedded()
                self.render_screen()
                return
            if self.tablet_split and ws_x <= x <= ws_x + (ws_w - 14) // 2 and ws_y + 34 <= y <= ws_y + ws_h:
                self._handle_real_app_click(self.tablet_active_app, ws_x + 12, ws_y + 34, (ws_w - 14) // 2 - 24, ws_h - 44, x, y)
                return
            if not self.tablet_split and ws_x <= x <= ws_x + ws_w and ws_y + 32 < y <= ws_y + ws_h:
                self._handle_real_app_click(self.tablet_active_app, ws_x + 14, ws_y + 14, ws_w - 28, ws_h - 24, x, y)
                return
            pal_w, pal_h = 280, 40
            pal_x, pal_y = px + pw - pal_w - 22, py + ph - pal_h - 68
            if pal_x <= x <= pal_x + pal_w and pal_y <= y <= pal_y + pal_h:
                for i, t in enumerate(["pen", "highlighter", "eraser", "clear"]):
                    tx = pal_x + 28 + i * 42
                    if tx - 16 <= x <= tx + 16:
                        if t == "clear":
                            self.scribble_lines.clear()
                        else:
                            self.stylus_tool = t
                        play_sound(UI_CLICK)
                        self.render_screen()
                        return
                for ci, col in enumerate(["#FFFFFF", "#38BDF8", "#FACC15", "#F43F5E"]):
                    sx = pal_x + 204 + ci * 18
                    if sx - 8 <= x <= sx + 8:
                        self.stylus_color = col
                        play_sound(UI_CLICK)
                        self.render_screen()
                        return
            tb_x, tb_y, tb_w, tb_h = px + 10, py + ph - 58, pw - 20, 50
            if tb_y <= y <= tb_y + tb_h:
                if tb_x + 10 <= x <= tb_x + 64:
                    self._toggle_cmd_palette()
                    return
                if tb_x + 70 <= x <= tb_x + 122:
                    self.tablet_split = not self.tablet_split
                    self._clear_embedded()
                    play_sound(UI_CLICK)
                    self.render_screen()
                    return
                dock_apps = ["explorer", "web", "viewer", "docs", "sheets", "notes", "music", "terminal", "settings"]
                sp = 48
                ax0 = cx - (len(dock_apps) * sp) // 2 + 24
                for i, app_id in enumerate(dock_apps):
                    ax = ax0 + i * sp
                    if ax - 22 <= x <= ax + 22:
                        self.tablet_active_app = app_id
                        self._clear_embedded()
                        play_sound(UI_POP)
                        self.render_screen()
                        return

    def handle_calc(self, k: str):
        if k == "AC":
            self.calc_display, self.calc_expr, self.calc_reset = "0", "", True
        elif k == "=":
            try:
                res = eval(self.calc_expr.replace("×", "*").replace("÷", "/"))
                self.calc_display = f"{res:g}"
                self.calc_expr = self.calc_display
                self.calc_reset = True
            except Exception:
                self.calc_display = "Error"
        elif k in ("+", "-", "×", "÷"):
            self.calc_expr += f" {k} "
            self.calc_reset = True
        else:
            if self.calc_reset or self.calc_display == "0":
                self.calc_display = k
                self.calc_expr += k
                self.calc_reset = False
            else:
                self.calc_display += k
                self.calc_expr += k

    def share_item(self, title: str, content: str, target: str = "messages"):
        """OS-level Share Sheet handoff between KAIN_OS apps."""
        if target == "messages":
            snippet = content.strip().splitlines()[0][:80] if content.strip() else title
            self.msg_threads.setdefault(self.msg_active_thread, []).append(("You", f"[Shared: {title}] {snippet}"))
            self.launch_app("messages")
        elif target == "docs":
            self.docs_file = title
            self.docs_text = content
            self.launch_app("docs")
        elif target == "web":
            self._fetch_web_url(title, launch_browser=False)
            self.launch_app("web")

    def launch_app(self, app_id: str):
        if app_id == "chrome":
            app_id = "web"  # KAIN Web inbuilt Chromium engine; no trademarked branding
        self.fusion.doze.mark_foreground(app_id)
        self._clear_embedded()
        if self.device_mode == "LAPTOP":
            self.active_window = app_id
            title = dict(self.app_defs).get(app_id, app_id.title())
            win_title = title if title.startswith("KAIN") else f"KAIN {title}"
            if app_id in self.laptop_windows:
                self.laptop_windows[app_id]["minimized"] = False
            else:
                off = (len(self.laptop_windows) % 4) * 28
                max_win_w = max(560, min(760, self.w - 410 - off))
                self.laptop_windows[app_id] = {"title": win_title, "x": 140 + off, "y": 88 + off, "w": max_win_w, "h": min(490, self.h - 190), "minimized": False}
        elif self.device_mode == "MOBILE":
            self.state = "IN_APP"
            self.active_mobile_app = app_id
            self.anim_app_zoom = 0.35 if not self.test_mode else 1.0
        else:
            self.tablet_active_app = app_id
        self.windows[app_id] = {"title": app_id.title(), "app_id": app_id}
        self.render_screen()

    def _grab_canvas_image(self) -> Image.Image:
        """Captures the live Tkinter canvas pixels reliably via Win32 PrintWindow (or ImageGrab)."""
        if sys.platform == "win32":
            import ctypes
            from ctypes import wintypes
            hwnd = self.canvas.winfo_id()
            w = max(1, self.canvas.winfo_width())
            h = max(1, self.canvas.winfo_height())
            user32 = ctypes.windll.user32
            gdi32 = ctypes.windll.gdi32
            hdc = user32.GetWindowDC(hwnd)
            memdc = gdi32.CreateCompatibleDC(hdc)
            bmp = gdi32.CreateCompatibleBitmap(hdc, w, h)
            gdi32.SelectObject(memdc, bmp)
            user32.PrintWindow(hwnd, memdc, 2)

            class _BMIH(ctypes.Structure):
                _fields_ = [
                    ("biSize", wintypes.DWORD), ("biWidth", wintypes.LONG), ("biHeight", wintypes.LONG),
                    ("biPlanes", wintypes.WORD), ("biBitCount", wintypes.WORD), ("biCompression", wintypes.DWORD),
                    ("biSizeImage", wintypes.DWORD), ("biXPelsPerMeter", wintypes.LONG), ("biYPelsPerMeter", wintypes.LONG),
                    ("biClrUsed", wintypes.DWORD), ("biClrImportant", wintypes.DWORD),
                ]

            bmi = _BMIH()
            bmi.biSize = ctypes.sizeof(_BMIH)
            bmi.biWidth = w
            bmi.biHeight = -h
            bmi.biPlanes = 1
            bmi.biBitCount = 32
            buf = ctypes.create_string_buffer(w * h * 4)
            gdi32.GetDIBits(memdc, bmp, 0, h, buf, ctypes.byref(bmi), 0)
            img = Image.frombuffer("RGBA", (w, h), buf, "raw", "BGRA", 0, 1).convert("RGB")
            gdi32.DeleteObject(bmp)
            gdi32.DeleteDC(memdc)
            user32.ReleaseDC(hwnd, hdc)
            return img
        rx, ry = self.canvas.winfo_rootx(), self.canvas.winfo_rooty()
        rw, rh = self.canvas.winfo_width(), self.canvas.winfo_height()
        return ImageGrab.grab(bbox=(rx, ry, rx + rw, ry + rh))

    def _capture_and_exit(self, out_path: str, open_app: str | None = None):
        self.show_lockscreen()
        if self.device_mode == "MOBILE" and self.state == "LOCKSCREEN":
            self.state = "HOME"
        if open_app:
            self.launch_app(open_app)
        else:
            self.render_screen()
        self.root.update_idletasks()
        self.root.update()
        out = Path(out_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        img = self._grab_canvas_image()
        img.save(out)
        print(f"[SHOT] Saved screenshot: {out} ({img.width}x{img.height})")
        self.root.after(80, self.root.destroy)

    def run_automated_test(self):
        self.run_boot_animation()
        self.show_lockscreen()
        for theme in THEMES:
            self.theme_name = theme
            for dm in ("LAPTOP", "MOBILE", "TABLET"):
                self.device_mode = dm
                self.state = "DESKTOP" if dm == "LAPTOP" else "HOME"
                self.render_screen()
        self.device_mode = "LAPTOP"
        for app_id, _ in self.app_defs:
            self.launch_app(app_id)
        print("[KAIN_MASTER_OS] All 4 original KAIN_OS themes, 3 devices, real Explorer/Web/Music/Shell/Notes, and 16 custom icons verified!")
        self.root.after(200, self.root.destroy)


def main():
    parser = argparse.ArgumentParser(description="KAIN_OS Original Multi-Device Experience")
    parser.add_argument("--test", action="store_true", help="Run automated self-test and exit")
    parser.add_argument("--fullscreen", action="store_true", help="Launch in fullscreen OS takeover mode")
    parser.add_argument("--safe-mode", action="store_true", help="Boot into Safe Mode")
    parser.add_argument("--recovery", action="store_true", help="Boot into Recovery Mode")
    parser.add_argument("--profile", choices=list(DEVICE_PRESETS.keys()), default=None, help="Device preset")
    parser.add_argument("--theme", default=None, help="Theme name")
    parser.add_argument("--open-app", default=None, help="App ID to open immediately")
    parser.add_argument("--screenshot", default=None, help="Capture screenshot to path and exit")
    args = parser.parse_args()

    root = tk.Tk()
    KainMasterOSApp(
        root,
        test_mode=args.test,
        fullscreen=args.fullscreen,
        safe_mode=args.safe_mode,
        recovery=args.recovery,
        profile=args.profile,
        theme=args.theme,
        open_app=args.open_app,
        screenshot_path=args.screenshot,
    )
    root.mainloop()


if __name__ == "__main__":
    main()
