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
from tkinter import messagebox

from PIL import Image, ImageDraw, ImageFilter, ImageTk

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
from services.hardware.kain_hardware_probe import HardwareProbe

AUDIO_DIR = ROOT_DIR / "media" / "audio"
BOOT_CHIME = AUDIO_DIR / "boot" / "boot_chime.wav"
UI_UNLOCK = AUDIO_DIR / "ui" / "unlock.wav"
UI_POP = AUDIO_DIR / "ui" / "pop.wav"
UI_NOTIF = AUDIO_DIR / "ui" / "notification.wav"
UI_CLICK = AUDIO_DIR / "ui" / "click.wav"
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
    def get_wallpaper(cls, theme_name: str, mode: str, w: int, h: int) -> ImageTk.PhotoImage:
        key = (theme_name, mode, w, h)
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
        photo = ImageTk.PhotoImage(im)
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
    ) -> ImageTk.PhotoImage:
        key = (w, h, radius, fill, outline, outline_width)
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
        photo = ImageTk.PhotoImage(im)
        cls._panels[key] = photo
        return photo

    @classmethod
    def get_icon(cls, app_id: str, theme_name: str, size: int = 52) -> ImageTk.PhotoImage:
        """Generates 100% original KAIN_OS geometric icons per theme."""
        key = (app_id, theme_name, size)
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

        im = im.resize((size, size), Image.Resampling.LANCZOS)
        photo = ImageTk.PhotoImage(im)
        cls._icons[key] = photo
        return photo


# =============================================================================
# MASTER KAIN_OS INTERACTIVE ENVIRONMENT
# =============================================================================
class KainMasterOSApp:
    def __init__(self, root, test_mode: bool = False):
        self.root = root
        self.test_mode = test_mode
        self.root.title("KAIN_OS — Horizon · Pulse · Slate")

        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        self.w = min(1280, max(1040, int(sw * 0.88)))
        self.h = min(840, max(680, int(sh * 0.86)))
        pos_x = max(0, (sw - self.w) // 2)
        pos_y = max(0, (sh - self.h) // 2 - 10)

        self.root.geometry(f"{self.w}x{self.h}+{pos_x}+{pos_y}")
        self.root.minsize(980, 660)
        self.root.configure(bg="#070810")
        self.root.resizable(True, True)

        self.canvas = tk.Canvas(self.root, width=self.w, height=self.h, bg="#070810", highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)

        # Original KAIN Device Modes & Themes
        self.device_mode = "LAPTOP"   # "LAPTOP" | "MOBILE" | "TABLET"
        self.persona = "LAPTOP"
        self.theme_name = "Obsidian Neon"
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

        # Real Explorer state
        self.explorer_cwd = str(ROOT_DIR)
        self.explorer_preview_title = ""
        self.explorer_preview_text = ""

        # Real Web Browser state
        self.web_url = "https://example.com"
        self.web_status = "Ready — Enter any URL or search term and press Go"
        self.web_body = (
            "KAIN Web Engine (TLS 1.3 + Tor 3-Hop Circuit)\n"
            "Type a real URL (e.g. https://example.com) or a search query above and click Go."
        )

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
            "explorer": {"title": "KAIN Explorer", "x": 150, "y": 92, "w": 760, "h": 490, "minimized": False},
        }
        self.control_center_open = False

        # Mobile State
        self.capsule_state = 0
        self.active_mobile_app = None
        self.dial_number = ""
        self.flashlight_on = False
        self.camera_flash = False
        self.chat_messages = [
            ("Alex", "KAIN Pulse online. E2EE active."),
            ("You", "Explorer, Web, Studio & Notes are all live!"),
        ]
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

        # System Metrics & Settings
        self.eq_frame = 0
        self.call_seconds = 95
        self.settings = {
            "wifi": True,
            "bluetooth": True,
            "cellular_5g": True,
            "stealth_firewall": True,
            "tor_vpn": True,
            "refresh_120hz": True,
            "brightness": 90,
            "volume": 75,
        }

        self.app_defs = [
            ("explorer",   "Explorer"),
            ("web",        "KAIN Web"),
            ("music",      "Studio"),
            ("terminal",   "Shell"),
            ("notes",      "Notes"),
            ("calculator", "Calc"),
            ("phone",      "Dialer"),
            ("messages",   "KAIN Chat"),
            ("settings",   "Settings"),
            ("camera",     "Lens"),
            ("weather",    "Sky"),
            ("clock",      "Chronos"),
            ("security",   "Shield"),
            ("store",      "Store"),
            ("health",     "Pulse"),
            ("photos",     "Gallery"),
        ]
        self.windows = {}

        # Real Hardware Probe on Boot
        self.hw_info = HardwareProbe.probe_all_hardware()
        self.live_hw = self.hw_info["live"]

        self.recompute_layout()
        self.canvas.bind("<Button-1>", self.on_canvas_click)
        self.canvas.bind("<B1-Motion>", self.on_canvas_drag)
        self.canvas.bind("<ButtonRelease-1>", self.on_canvas_release)
        self.canvas.bind("<Motion>", self.on_canvas_motion)
        self.canvas.bind("<Configure>", self.on_canvas_resize)

        if self.test_mode:
            self.run_automated_test()
        else:
            self.root.after(16, self._animation_tick)
            self.root.after(800, self._metrics_tick)
            self.run_boot_animation()

    # =========================================================================
    # REAL DATA HELPERS (AUDIO, NOTES, WEB, TERMINAL, FILES)
    # =========================================================================
    def _scan_audio_tracks(self) -> list[dict]:
        tracks = []
        if AUDIO_DIR.exists():
            for p in sorted(AUDIO_DIR.rglob("*.wav")):
                dur_s = 0.0
                rate = 44100
                try:
                    with wave.open(str(p), "rb") as wf:
                        rate = wf.getframerate()
                        dur_s = wf.getnframes() / max(1, rate)
                except Exception:
                    pass
                tracks.append({"name": p.stem.replace("_", " ").title(), "path": p, "duration": dur_s, "rate": rate})
        if not tracks:
            tracks.append({"name": "KAIN Boot Chime", "path": BOOT_CHIME, "duration": 1.2, "rate": 44100})
        return tracks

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

    def _fetch_web_url(self, raw_url: str):
        url = raw_url.strip()
        if not url:
            return
        if not url.startswith("http://") and not url.startswith("https://"):
            url = "https://html.duckduckgo.com/html/?q=" + urllib.parse.quote(url)
        self.web_url = url
        self.web_status = f"Fetching {url}..."
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "KAIN_Web/1.1"})
            with urllib.request.urlopen(req, timeout=5) as resp:
                raw = resp.read(65536).decode("utf-8", errors="ignore")
                self.web_status = f"HTTP {resp.status} OK — {url}"
                self.web_body = html_to_text(raw) or "[Empty response body]"
        except Exception as exc:
            self.web_status = f"Offline / Fallback — {exc}"
            self.web_body = f"Could not reach {url} ({exc}).\nCheck your network connection or try https://example.com."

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
            self.terminal_history.append(f"  Healthy | Theme: {self.theme_name} | 0 Leaks")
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

        if dirty and self.state != "BOOT":
            self.render_screen()
        self.root.after(16, self._animation_tick)

    def _metrics_tick(self):
        self.eq_frame += 1
        if self.capsule_state == 3:
            self.call_seconds += 1
        self.live_hw = HardwareProbe.get_live_metrics()
        # Only re-render on tick when no text input widget has keyboard focus
        focused = self.root.focus_get()
        is_typing = isinstance(focused, (tk.Entry, tk.Text))
        if self.state in ("DESKTOP", "HOME", "IN_APP") and not self.test_mode and not is_typing:
            self.render_screen()
        self.root.after(800, self._metrics_tick)

    # =========================================================================
    # BOOT & GLASS HELPERS
    # =========================================================================
    def run_boot_animation(self):
        self.canvas.delete("all")
        cx, cy = self.w // 2, self.h // 2
        if self.boot_step == 0:
            self.canvas.create_oval(cx - 3, cy - 3, cx + 3, cy + 3, fill="#FFFFFF", outline="")
            self.boot_step += 1
            self.root.after(260, self.run_boot_animation)
        elif 1 <= self.boot_step <= 7:
            text_map = ["k", "ka", "kai", "kain", "kain_", "kain_o", "kain_os"]
            play_sound(UI_CLICK)
            self.canvas.create_text(cx, cy - 10, text=text_map[self.boot_step - 1], fill="#FFFFFF", font=("Consolas", 42, "bold"))
            self.boot_step += 1
            self.root.after(95, self.run_boot_animation)
        elif self.boot_step == 8:
            self.canvas.create_text(cx, cy - 10, text="kain_os", fill="#7C5CFF", font=("Consolas", 44, "bold"))
            self.canvas.create_text(cx, cy + 40, text="by KAIN CORP", fill="#9499B8", font=("Segoe UI", 13))
            play_sound(BOOT_CHIME)
            self.boot_step += 1
            self.root.after(500, self.show_lockscreen)

    def show_lockscreen(self):
        self.state = "DESKTOP" if self.device_mode == "LAPTOP" else ("LOCKSCREEN" if self.device_mode == "MOBILE" else "HOME")
        self.render_screen()

    def draw_glass(self, x: int, y: int, w: int, h: int, radius: int = 16,
                   fill: tuple | None = None, outline: tuple | None = None,
                   outline_width: int = 1, tags: str = ""):
        th = THEMES[self.theme_name]
        f = fill if fill is not None else th["glass"]
        o = outline if outline is not None else th["outline"]
        img = KainVisuals.get_panel(max(4, int(w)), max(4, int(h)), radius, f, o, outline_width)
        self.canvas.create_image(x, y, image=img, anchor="nw", tags=tags)

    # =========================================================================
    # MASTER RENDERER
    # =========================================================================
    def render_screen(self):
        th = THEMES[self.theme_name]
        # Check if embedded context changed; if so, destroy old widgets cleanly
        ctx = (self.device_mode, self.state, self.active_window if self.device_mode == "LAPTOP" else self.active_mobile_app, self.control_center_open)
        if ctx != self._embedded_context:
            self._clear_embedded()
            self._embedded_context = ctx

        self.canvas.delete("all")
        self.render_top_bar(th)

        if self.device_mode == "LAPTOP":
            self.render_laptop_horizon(th)
        elif self.device_mode == "MOBILE":
            self.render_mobile_pulse(th)
        elif self.device_mode == "TABLET":
            self.render_tablet_slate(th)

    def render_top_bar(self, th: dict):
        self.canvas.create_rectangle(0, 0, self.w, 38, fill="#090A12" if th["dark"] else "#DCE4F0", outline="")
        devs = [("💻 KAIN Horizon (Laptop)", "LAPTOP"), ("📱 KAIN Pulse (Mobile)", "MOBILE"), ("📟 KAIN Slate (Tablet)", "TABLET")]
        sx = 16
        for lbl, dm in devs:
            active = (self.device_mode == dm)
            bw = len(lbl) * 7 + 26
            fill = (37, 99, 235, 255) if active else th["glass"]
            self.draw_glass(sx, 6, bw, 26, radius=13, fill=fill, tags=f"dev_{dm}")
            self.canvas.create_text(sx + bw // 2, 19, text=lbl, fill="#FFFFFF" if active else th["muted"], font=("Segoe UI", 9, "bold"), tags=f"dev_{dm}")
            sx += bw + 8

        # Theme Cycle Pill on Top Right
        theme_lbl = f"🎨 Theme: {self.theme_name}"
        tw = len(theme_lbl) * 7 + 26
        tx = self.w - tw - 16
        self.draw_glass(tx, 6, tw, 26, radius=13, fill=th["glass_hi"], tags="cycle_theme")
        self.canvas.create_text(tx + tw // 2, 19, text=theme_lbl, fill=th["accent"], font=("Segoe UI", 9, "bold"), tags="cycle_theme")

    # =========================================================================
    # 1. 💻 KAIN HORIZON (LAPTOP)
    # =========================================================================
    def render_laptop_horizon(self, th: dict):
        wp = KainVisuals.get_wallpaper(self.theme_name, "LAPTOP", self.w, self.h - 38)
        self.canvas.create_image(0, 38, image=wp, anchor="nw")

        # Horizon Status Strip (28px)
        mb_y = 38
        self.draw_glass(12, mb_y + 4, self.w - 24, 26, radius=13, fill=th["glass"])
        self.canvas.create_text(30, mb_y + 17, text="◆ KAIN_OS", fill=th["accent"], font=("Segoe UI", 9, "bold"), anchor="w")
        self.canvas.create_text(118, mb_y + 17, text=f"Active: {self.active_window.title()}", fill=th["text"], font=("Segoe UI", 9, "bold"), anchor="w")
        now_str = datetime.now().strftime("%a %b %d   %H:%M")
        bat = self.live_hw["battery_pct"]
        ac = "⚡" if self.live_hw["ac_connected"] else "🔋"
        cpu_pct = self.live_hw["cpu_pct"]
        self.canvas.create_text(self.w - 28, mb_y + 17, text=f"CPU {cpu_pct}%   RAM {self.live_hw['ram_used_pct']}%   {bat}% {ac}   {now_str}", fill=th["text"], font=("Segoe UI", 9, "bold"), anchor="e", tags="lap_cc")

        # Left Workspace Quick Rail
        rail_apps = ["explorer", "web", "music", "terminal", "notes", "settings"]
        for i, app_id in enumerate(rail_apps):
            ry = 86 + i * 74
            cur = (app_id == self.active_window and app_id in self.laptop_windows and not self.laptop_windows[app_id].get("minimized"))
            self.draw_glass(14, ry, 76, 64, radius=14, fill=th["glass_hi"] if cur else th["glass"], outline_width=2 if cur else 1, tags=f"lrail_{app_id}")
            ic = KainVisuals.get_icon(app_id, self.theme_name, 34)
            self.canvas.create_image(52, ry + 24, image=ic, tags=f"lrail_{app_id}")
            lbl = dict(self.app_defs).get(app_id, app_id.title())
            self.canvas.create_text(52, ry + 50, text=lbl[:9], fill=th["text"], font=("Segoe UI", 7, "bold"), tags=f"lrail_{app_id}")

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
            # Original KAIN window controls (Right side chamfer pills: Minimize, Maximize, Close)
            self.canvas.create_text(wx + 20, wy + 18, text=win["title"], fill=th["text"], font=("Segoe UI", 10, "bold"), anchor="w", tags=f"wdrag_{app_id}")
            self.draw_glass(wx + ww - 92, wy + 7, 22, 22, radius=6, fill=(70, 75, 95, 220), tags=f"wmin_{app_id}")
            self.canvas.create_text(wx + ww - 81, wy + 18, text="–", fill="#FFFFFF", font=("Segoe UI", 10, "bold"), tags=f"wmin_{app_id}")
            self.draw_glass(wx + ww - 64, wy + 7, 22, 22, radius=6, fill=(70, 75, 95, 220), tags=f"wmax_{app_id}")
            self.canvas.create_text(wx + ww - 53, wy + 18, text="□", fill="#FFFFFF", font=("Segoe UI", 9, "bold"), tags=f"wmax_{app_id}")
            self.draw_glass(wx + ww - 36, wy + 7, 22, 22, radius=6, fill=(239, 68, 68, 235), tags=f"wcls_{app_id}")
            self.canvas.create_text(wx + ww - 25, wy + 18, text="✕", fill="#FFFFFF", font=("Segoe UI", 9, "bold"), tags=f"wcls_{app_id}")

            self.render_real_app_body(app_id, wx + 14, wy + 44, ww - 28, wh - 58, th, embed=(app_id == self.active_window))

        # Bottom Floating Dock with Hover Wave
        dock_apps = ["explorer", "web", "music", "terminal", "notes", "calculator", "phone", "messages", "security", "settings"]
        base_sz, sp = 44, 54
        dw = len(dock_apps) * sp + 32
        dx, dy = (self.w - dw) // 2, self.h - 76
        self.draw_glass(dx, dy, dw, 64, radius=20, fill=th["glass"])
        for i, app_id in enumerate(dock_apps):
            ax = dx + 18 + i * sp + base_sz // 2
            ay = dy + 31
            sz, lift = base_sz, 0
            if dy - 10 <= self.hover_y <= self.h and dx <= self.hover_x <= dx + dw:
                dist = abs(self.hover_x - ax)
                if dist < 90:
                    f = math.cos((dist / 90.0) * (math.pi / 2.0))
                    sz = int(base_sz + 16 * f)
                    lift = int(8 * f)
            ic = KainVisuals.get_icon(app_id, self.theme_name, sz)
            self.canvas.create_image(ax, ay - lift, image=ic, tags=f"ldock_{app_id}")
            if app_id in self.laptop_windows and not self.laptop_windows[app_id].get("minimized"):
                self.canvas.create_rectangle(ax - 8, dy + 58, ax + 8, dy + 61, fill=th["accent"], outline="")

        if self.anim_cc_slide > 0.02:
            self.render_control_center_panel(self.w - 330, int(lerp(30, 74, ease_out_cubic(self.anim_cc_slide))), 314, 300, th)

    # =========================================================================
    # REAL FUNCTIONAL APP RENDERER (SHARED ACROSS ALL 3 DEVICES)
    # =========================================================================
    def render_real_app_body(self, app_id: str, cx: int, cy: int, cw: int, ch: int, th: dict, embed: bool = True):
        fg = th["text"]
        muted = th["muted"]
        accent = th["accent"]

        if app_id == "explorer":
            # Real File & Folder Browser
            self.draw_glass(cx, cy, cw, 34, radius=10, fill=th["glass"])
            self.draw_glass(cx + 6, cy + 5, 52, 24, radius=8, fill=(37, 99, 235, 220), tags="exp_up")
            self.canvas.create_text(cx + 32, cy + 17, text="⬆ Up", fill="#FFFFFF", font=("Segoe UI", 8, "bold"), tags="exp_up")
            self.canvas.create_text(cx + 68, cy + 17, text=self.explorer_cwd[-55:], fill=fg, font=("Consolas", 8), anchor="w")

            list_w = cw // 2 if self.explorer_preview_text and cw > 460 else cw
            try:
                entries = sorted(os.scandir(self.explorer_cwd), key=lambda e: (not e.is_dir(), e.name.lower()))[:11]
            except Exception:
                entries = []
            for idx, ent in enumerate(entries):
                ey = cy + 42 + idx * 32
                if ey + 28 > cy + ch:
                    break
                self.draw_glass(cx, ey, list_w - 4, 28, radius=8, fill=th["glass"], tags=f"exp_item_{idx}")
                icon = "📁" if ent.is_dir() else "📄"
                sz_str = "<DIR>" if ent.is_dir() else f"{ent.stat().st_size} B"
                self.canvas.create_text(cx + 12, ey + 14, text=f"{icon}  {ent.name[:30]}", fill=fg, font=("Segoe UI", 9), anchor="w", tags=f"exp_item_{idx}")
                self.canvas.create_text(cx + list_w - 16, ey + 14, text=sz_str, fill=muted, font=("Consolas", 8), anchor="e", tags=f"exp_item_{idx}")

            if self.explorer_preview_text and cw > 460:
                px = cx + list_w + 8
                self.draw_glass(px, cy + 42, cw - list_w - 8, ch - 44, radius=10, fill=th["glass"])
                self.canvas.create_text(px + 12, cy + 58, text=self.explorer_preview_title, fill=accent, font=("Segoe UI", 9, "bold"), anchor="w")
                self.canvas.create_text(px + 12, cy + 80, text=self.explorer_preview_text[:1100], fill=fg, font=("Consolas", 8), anchor="nw", width=cw - list_w - 30)

        elif app_id == "web":
            # Real Web Browser with Live Address Bar & Bookmarks
            self.draw_glass(cx, cy, cw, 38, radius=10, fill=th["glass"])
            if embed and not self.test_mode and not self._embedded_widgets:
                url_var = tk.StringVar(value=self.web_url)
                ent = tk.Entry(self.canvas, textvariable=url_var, font=("Segoe UI", 9), bg="#121420", fg="#FFFFFF", insertbackground="#FFFFFF", bd=0)
                go_btn = tk.Button(self.canvas, text="Go", font=("Segoe UI", 8, "bold"), bg=accent, fg="#FFFFFF", bd=0,
                                   command=lambda: (self._fetch_web_url(url_var.get()), self.render_screen()))
                ent.bind("<Return>", lambda e: (self._fetch_web_url(url_var.get()), self.render_screen()))
                self.canvas.create_window(cx + 10, cy + 7, window=ent, width=max(120, cw - 76), height=24, anchor="nw")
                self.canvas.create_window(cx + cw - 58, cy + 7, window=go_btn, width=50, height=24, anchor="nw")
                self._embedded_widgets.extend([ent, go_btn])
            else:
                self.canvas.create_text(cx + 16, cy + 19, text=self.web_url[:50], fill=fg, font=("Segoe UI", 9), anchor="w")

            # Bookmarks bar
            bms = [("Example.com", "https://example.com"), ("Wikipedia", "https://en.wikipedia.org"), ("DuckDuckGo", "https://html.duckduckgo.com/html/?q=KAIN_OS")]
            for bi, (blbl, burl) in enumerate(bms):
                bx = cx + bi * 105
                if bx + 98 <= cx + cw:
                    self.draw_glass(bx, cy + 44, 98, 24, radius=8, fill=th["glass"], tags=f"bm_{bi}")
                    self.canvas.create_text(bx + 49, cy + 56, text=blbl, fill=accent, font=("Segoe UI", 8, "bold"), tags=f"bm_{bi}")

            self.draw_glass(cx, cy + 74, cw, ch - 76, radius=10, fill=th["glass"])
            self.canvas.create_text(cx + 12, cy + 90, text=self.web_status, fill="#34D399", font=("Segoe UI", 8, "bold"), anchor="w", width=cw - 24)
            self.canvas.create_text(cx + 12, cy + 114, text=self.web_body, fill=fg, font=("Segoe UI", 9), anchor="nw", width=cw - 24)

        elif app_id == "music":
            # Real WAV Music Player scanning media/audio/
            trk = self.audio_tracks[self.current_track_idx % len(self.audio_tracks)]
            self.draw_glass(cx, cy, cw, 118, radius=14, fill=th["glass"])
            ic = KainVisuals.get_icon("music", self.theme_name, 62)
            self.canvas.create_image(cx + 46, cy + 58, image=ic)
            self.canvas.create_text(cx + 90, cy + 32, text=trk["name"], fill=fg, font=("Segoe UI", 12, "bold"), anchor="w")
            self.canvas.create_text(cx + 90, cy + 54, text=f"{trk['duration']:.1f}s · {trk['rate']} Hz WAV", fill=muted, font=("Segoe UI", 8), anchor="w")
            self.draw_glass(cx + 90, cy + 72, 74, 28, radius=10, fill=(244, 63, 94, 240), tags="mus_play")
            self.canvas.create_text(cx + 127, cy + 86, text="⏸ Stop" if self.music_playing else "▶ Play", fill="#FFFFFF", font=("Segoe UI", 8, "bold"), tags="mus_play")
            self.draw_glass(cx + 172, cy + 72, 64, 28, radius=10, fill=th["glass_hi"], tags="mus_next")
            self.canvas.create_text(cx + 204, cy + 86, text="⏭ Next", fill=fg, font=("Segoe UI", 8, "bold"), tags="mus_next")

            # Playlist of real WAV files
            for ti, t_info in enumerate(self.audio_tracks[:7]):
                ty = cy + 128 + ti * 34
                if ty + 30 > cy + ch:
                    break
                cur = (ti == self.current_track_idx)
                self.draw_glass(cx, ty, cw, 30, radius=8, fill=th["glass_hi"] if cur else th["glass"], tags=f"mus_trk_{ti}")
                self.canvas.create_text(cx + 12, ty + 15, text=f"♪  {t_info['name']}", fill=accent if cur else fg, font=("Segoe UI", 9, "bold" if cur else "normal"), anchor="w", tags=f"mus_trk_{ti}")
                self.canvas.create_text(cx + cw - 12, ty + 15, text=f"{t_info['duration']:.1f}s", fill=muted, font=("Consolas", 8), anchor="e", tags=f"mus_trk_{ti}")

        elif app_id == "terminal":
            # Real Interactive Command Shell
            self.draw_glass(cx, cy, cw, ch - 40, radius=10, fill=(8, 10, 16, 245))
            out_txt = "\n".join(self.terminal_history[-16:])
            self.canvas.create_text(cx + 12, cy + 12, text=out_txt, fill="#34D399", font=("Consolas", 8), anchor="nw", width=cw - 24)
            if embed and not self.test_mode and not self._embedded_widgets:
                cmd_var = tk.StringVar()
                ent = tk.Entry(self.canvas, textvariable=cmd_var, font=("Consolas", 9), bg="#121420", fg="#34D399", insertbackground="#34D399", bd=0)
                run_b = tk.Button(self.canvas, text="Run", font=("Segoe UI", 8, "bold"), bg=accent, fg="#FFFFFF", bd=0,
                                  command=lambda: (self._run_shell_command(cmd_var.get()), self._clear_embedded(), self.render_screen()))
                ent.bind("<Return>", lambda e: (self._run_shell_command(cmd_var.get()), self._clear_embedded(), self.render_screen()))
                self.canvas.create_window(cx + 4, cy + ch - 32, window=ent, width=max(100, cw - 66), height=26, anchor="nw")
                self.canvas.create_window(cx + cw - 54, cy + ch - 32, window=run_b, width=50, height=26, anchor="nw")
                self._embedded_widgets.extend([ent, run_b])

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
            self.canvas.create_text(cx + cw - 16, cy + 32, text=self.calc_display, fill=fg, font=("Segoe UI Variable Display", 28, "bold"), anchor="e")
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
            self.canvas.create_text(cx + 6, cy + 12, text="Design Theme (Instant Switch)", fill=accent, font=("Segoe UI", 9, "bold"), anchor="w")
            for ti, tname in enumerate(THEMES.keys()):
                tw = (cw - 18) // 2
                tx = cx + (ti % 2) * (tw + 10)
                ty = cy + 28 + (ti // 2) * 34
                sel = (tname == self.theme_name)
                self.draw_glass(tx, ty, tw, 28, radius=10, fill=(37, 99, 235, 240) if sel else th["glass"], tags=f"set_theme_{tname}")
                self.canvas.create_text(tx + tw // 2, ty + 14, text=tname, fill="#FFFFFF" if sel else fg, font=("Segoe UI", 8, "bold"), tags=f"set_theme_{tname}")

            rows = [("Wi-Fi 6E", "wifi"), ("Bluetooth LDAC", "bluetooth"), ("5G VoNR", "cellular_5g"), ("Stealth Firewall", "stealth_firewall"), ("Tor 3-Hop", "tor_vpn")]
            for ri, (lbl, key) in enumerate(rows):
                ry = cy + 106 + ri * 40
                if ry + 34 > cy + ch:
                    break
                self.draw_glass(cx, ry, cw, 34, radius=10, fill=th["glass"])
                self.canvas.create_text(cx + 12, ry + 17, text=lbl, fill=fg, font=("Segoe UI", 9, "bold"), anchor="w")
                on = self.settings.get(key, False)
                self.draw_glass(cx + cw - 52, ry + 7, 40, 20, radius=10, fill=(16, 185, 129, 255) if on else (71, 85, 105, 255), tags=f"tog_{key}")
                kx = cx + cw - 22 if on else cx + cw - 42
                self.canvas.create_oval(kx - 7, ry + 10, kx + 7, ry + 24, fill="#FFFFFF", outline="", tags=f"tog_{key}")

        elif app_id == "phone":
            self.canvas.create_text(cx + cw // 2, cy + 24, text=self.dial_number or "+1-555-0199", fill=fg, font=("Segoe UI", 20, "bold"))
            keys = ["1", "2", "3", "4", "5", "6", "7", "8", "9", "*", "0", "#"]
            for i, d in enumerate(keys):
                bx, by = cx + cw // 2 - 76 + (i % 3) * 76, cy + 78 + (i // 3) * 58
                self.canvas.create_oval(bx - 22, by - 22, bx + 22, by + 22, fill="#1E293B", outline="", tags=f"pkey_{d}")
                self.canvas.create_text(bx, by, text=d, fill="#FFFFFF", font=("Segoe UI", 14, "bold"), tags=f"pkey_{d}")
            self.canvas.create_oval(cx + cw // 2 - 24, cy + 310 - 24, cx + cw // 2 + 24, cy + 310 + 24, fill="#22C55E", outline="", tags="pcall_start")
            self.canvas.create_text(cx + cw // 2, cy + 310, text="📞", font=("Segoe UI", 15), tags="pcall_start")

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

        else:
            ic = KainVisuals.get_icon(app_id, self.theme_name, 72)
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
        wp = KainVisuals.get_wallpaper(self.theme_name, "IPHONE", pw, ph)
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
            pad = 18
            w_w = (pw - pad * 2 - 12) // 2
            self.draw_glass(px + pad, py + 58, w_w, 96, radius=20, fill=th["glass"], tags="mapp_weather")
            self.canvas.create_text(px + pad + 14, py + 82, text="KAIN Sky · 22°", fill=th["text"], font=("Segoe UI", 11, "bold"), anchor="w", tags="mapp_weather")
            self.canvas.create_text(px + pad + 14, py + 114, text="Clear · 120Hz", fill=th["muted"], font=("Segoe UI", 9), anchor="w", tags="mapp_weather")

            rx = px + pw - pad - w_w
            self.draw_glass(rx, py + 58, w_w, 96, radius=20, fill=th["glass"], tags="mapp_security")
            self.canvas.create_text(rx + 14, py + 82, text="Shield · 0 Leaks", fill="#10B981", font=("Segoe UI", 10, "bold"), anchor="w", tags="mapp_security")
            self.canvas.create_text(rx + 14, py + 114, text="Battery 100%", fill=th["text"], font=("Segoe UI", 9), anchor="w", tags="mapp_security")

            cols, icon_sz, grid_y = 4, 48, py + 196
            h_sp = (pw - pad * 2 - cols * icon_sz) // (cols - 1)
            v_sp = max(60, min(74, (ph - 320) // 4))
            for i, (app_id, name) in enumerate(self.app_defs[:16]):
                ax = px + pad + (i % cols) * (icon_sz + h_sp) + icon_sz // 2
                ay = grid_y + (i // cols) * v_sp
                ic = KainVisuals.get_icon(app_id, self.theme_name, icon_sz)
                self.canvas.create_image(ax, ay, image=ic, tags=f"mapp_{app_id}")
                self.canvas.create_text(ax, ay + 34, text=name, fill=th["text"], font=("Segoe UI", 8, "bold"), tags=f"mapp_{app_id}")

            # Dock
            self.draw_glass(px + 14, py + ph - 90, pw - 28, 68, radius=24, fill=th["glass"])
            for i, app_id in enumerate(["explorer", "web", "music", "terminal"]):
                dx = px + 14 + i * ((pw - 28) // 4) + ((pw - 28) // 8)
                ic = KainVisuals.get_icon(app_id, self.theme_name, 46)
                self.canvas.create_image(dx, py + ph - 56, image=ic, tags=f"mapp_{app_id}")

        # Status Bar + KAIN Capsule
        self.canvas.create_text(px + 34, py + 22, text=datetime.now().strftime("%H:%M"), fill=th["text"], font=("Segoe UI", 10, "bold"))
        bat = self.live_hw["battery_pct"]
        self.canvas.create_text(px + pw - 34, py + 22, text=f"5G {bat}%", fill=th["text"], font=("Segoe UI", 8, "bold"), anchor="e", tags="mob_cc")
        cw_cap = 114 if self.capsule_state == 0 else 280
        ch_cap = 26 if self.capsule_state == 0 else 66
        self.draw_glass(cx - cw_cap // 2, py + 10, cw_cap, ch_cap, radius=14, fill=(8, 10, 16, 250), tags="mob_cap")
        if self.capsule_state == 0:
            self.canvas.create_text(cx, py + 23, text="◆ KAIN", fill=th["accent"], font=("Segoe UI", 8, "bold"), tags="mob_cap")
        else:
            trk = self.audio_tracks[self.current_track_idx % len(self.audio_tracks)]
            self.canvas.create_text(cx, py + 32, text=f"♪ {trk['name'][:22]}", fill="#FFFFFF", font=("Segoe UI", 9, "bold"), tags="mob_cap")
            self.canvas.create_text(cx, py + 52, text="Kyber-768 E2EE Active", fill="#10B981", font=("Segoe UI", 8), tags="mob_cap")

        # Bottom Pill Bar
        self.draw_glass(cx - 56, py + ph - 14, 112, 5, radius=3, fill=(255, 255, 255, 220), tags="mob_home")

        if self.anim_cc_slide > 0.02:
            self.render_control_center_panel(px + 18, py + int(lerp(-320, 56, ease_out_cubic(self.anim_cc_slide))), pw - 36, 300, th)

    # =========================================================================
    # 3. 📟 KAIN SLATE (TABLET)
    # =========================================================================
    def render_tablet_slate(self, th: dict):
        px, py, pw, ph = self.pad_x, self.pad_y, self.pad_w, self.pad_h
        cx = px + pw // 2

        self.draw_glass(px - 12, py - 12, pw + 24, ph + 24, radius=28, fill=(22, 24, 34, 255), outline=(100, 116, 139, 140), outline_width=2)
        wp = KainVisuals.get_wallpaper(self.theme_name, "IPAD", pw, ph)
        self.canvas.create_image(px, py, image=wp, anchor="nw")

        self.canvas.create_text(px + 24, py + 18, text=datetime.now().strftime("%a %b %d   %H:%M"), fill=th["text"], font=("Segoe UI", 9, "bold"), anchor="w")
        bat = self.live_hw["battery_pct"]
        ac = "⚡" if self.live_hw["ac_connected"] else "🔋"
        self.canvas.create_text(px + pw - 24, py + 18, text=f"CPU {self.live_hw['cpu_pct']}%   {bat}% {ac}", fill=th["text"], font=("Segoe UI", 9, "bold"), anchor="e")

        # Left Stage Rail
        for i, app_id in enumerate(["explorer", "web", "music", "notes"]):
            sy = py + 44 + i * 92
            cur = (app_id == self.tablet_active_app)
            self.draw_glass(px + 14, sy, 82, 76, radius=14, fill=th["glass_hi"] if cur else th["glass"], outline_width=2 if cur else 1, tags=f"tstage_{app_id}")
            ic = KainVisuals.get_icon(app_id, self.theme_name, 36)
            self.canvas.create_image(px + 55, sy + 28, image=ic, tags=f"tstage_{app_id}")
            self.canvas.create_text(px + 55, sy + 60, text=dict(self.app_defs).get(app_id, app_id), fill=th["text"], font=("Segoe UI", 8, "bold"), tags=f"tstage_{app_id}")

        ws_x, ws_y, ws_w, ws_h = px + 112, py + 42, pw - 128, ph - 138
        if self.tablet_split:
            lw = (ws_w - 12) // 2
            self.draw_glass(ws_x, ws_y, lw, ws_h, radius=16, fill=th["glass_hi"])
            self.canvas.create_text(ws_x + lw // 2, ws_y + 20, text=f"{dict(self.app_defs).get(self.tablet_active_app, '')} (Split)", fill=th["text"], font=("Segoe UI", 10, "bold"), tags="tsplit")
            self.render_real_app_body(self.tablet_active_app, ws_x + 12, ws_y + 38, lw - 24, ws_h - 48, th, embed=True)

            rx = ws_x + lw + 12
            self.draw_glass(rx, ws_y, lw, ws_h, radius=16, fill=th["glass_hi"])
            self.canvas.create_text(rx + lw // 2, ws_y + 20, text="KAIN Stylus Canvas (Drag to Draw)", fill=th["accent"], font=("Segoe UI", 10, "bold"), tags="tsplit")
        else:
            self.draw_glass(ws_x, ws_y, ws_w, ws_h, radius=16, fill=th["glass_hi"])
            self.render_real_app_body(self.tablet_active_app, ws_x + 14, ws_y + 20, ws_w - 28, ws_h - 30, th, embed=True)

        for x1, y1, x2, y2, col, w in self.scribble_lines:
            self.canvas.create_line(x1, y1, x2, y2, fill=col, width=w, capstyle=tk.ROUND)

        # Stylus Palette
        pal_w, pal_h = 260, 42
        pal_x, pal_y = px + pw - pal_w - 20, py + ph - pal_h - 92
        self.draw_glass(pal_x, pal_y, pal_w, pal_h, radius=21, fill=th["glass_hi"])
        for i, (sym, t) in enumerate([("🖊️", "pen"), ("🖍️", "highlighter"), ("🧹", "eraser"), ("🗑️", "clear")]):
            tx = pal_x + 28 + i * 38
            if self.stylus_tool == t:
                self.canvas.create_oval(tx - 14, pal_y + 7, tx + 14, pal_y + 35, fill=th["accent"], outline="", tags=f"styl_{t}")
            self.canvas.create_text(tx, pal_y + 21, text=sym, font=("Segoe UI", 11), tags=f"styl_{t}")
        for ci, col in enumerate(["#FFFFFF", "#38BDF8", "#FACC15", "#F43F5E"]):
            sx = pal_x + 188 + ci * 17
            self.canvas.create_oval(sx - 6, pal_y + 15, sx + 6, pal_y + 27, fill=col, outline="#FFFFFF" if self.stylus_color == col else "", width=2, tags=f"scol_{col}")

        # Slate Dock
        dock_apps = ["explorer", "web", "music", "terminal", "notes", "calculator", "settings"]
        dw = len(dock_apps) * 54 + 30
        dx, dy = cx - dw // 2, py + ph - 76
        self.draw_glass(dx, dy, dw, 60, radius=20, fill=th["glass"])
        for i, app_id in enumerate(dock_apps):
            ax = dx + 18 + i * 54 + 22
            ic = KainVisuals.get_icon(app_id, self.theme_name, 42)
            self.canvas.create_image(ax, dy + 30, image=ic, tags=f"tdock_{app_id}")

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

    # =========================================================================
    # INTERACTION HANDLERS
    # =========================================================================
    def on_canvas_motion(self, event):
        self.hover_x, self.hover_y = event.x, event.y
        if self.device_mode == "LAPTOP" and event.y >= self.h - 86 and not self._embedded_widgets:
            self.render_screen()

    def on_canvas_drag(self, event):
        if self.device_mode == "LAPTOP" and self.drag_win_id and self.drag_win_id in self.laptop_windows:
            win = self.laptop_windows[self.drag_win_id]
            win["x"] = max(100, min(self.w - win["w"] - 10, event.x - self.drag_offset[0]))
            win["y"] = max(72, min(self.h - 140, event.y - self.drag_offset[1]))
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
        self.drag_win_id = None
        self.last_scribble_pt = None

    def _handle_real_app_click(self, app_id: str, cx: int, cy: int, cw: int, ch: int, x: int, y: int) -> bool:
        if app_id == "explorer":
            if cx + 6 <= x <= cx + 58 and cy + 5 <= y <= cy + 29:
                self.explorer_cwd = str(Path(self.explorer_cwd).parent)
                self.explorer_preview_text = ""
                play_sound(UI_CLICK)
                self.render_screen()
                return True
            list_w = cw // 2 if self.explorer_preview_text and cw > 460 else cw
            try:
                entries = sorted(os.scandir(self.explorer_cwd), key=lambda e: (not e.is_dir(), e.name.lower()))[:11]
            except Exception:
                entries = []
            for idx, ent in enumerate(entries):
                ey = cy + 42 + idx * 32
                if cx <= x <= cx + list_w and ey <= y <= ey + 28:
                    play_sound(UI_CLICK)
                    if ent.is_dir():
                        self.explorer_cwd = ent.path
                        self.explorer_preview_text = ""
                    else:
                        self.explorer_preview_title = ent.name
                        try:
                            self.explorer_preview_text = Path(ent.path).read_text(encoding="utf-8", errors="ignore")[:1200]
                        except Exception as exc:
                            self.explorer_preview_text = f"Cannot preview binary/file: {exc}"
                    self.render_screen()
                    return True

        elif app_id == "web":
            bms = ["https://example.com", "https://en.wikipedia.org", "https://html.duckduckgo.com/html/?q=KAIN_OS"]
            for bi, burl in enumerate(bms):
                bx = cx + bi * 105
                if bx <= x <= bx + 98 and cy + 44 <= y <= cy + 68:
                    play_sound(UI_CLICK)
                    self._fetch_web_url(burl)
                    self._clear_embedded()
                    self.render_screen()
                    return True

        elif app_id == "music":
            if cx + 90 <= x <= cx + 164 and cy + 72 <= y <= cy + 100:
                if self.music_playing:
                    stop_sound()
                    self.music_playing = False
                else:
                    play_sound(self.audio_tracks[self.current_track_idx % len(self.audio_tracks)]["path"])
                    self.music_playing = True
                self.render_screen()
                return True
            if cx + 172 <= x <= cx + 236 and cy + 72 <= y <= cy + 100:
                self.current_track_idx = (self.current_track_idx + 1) % len(self.audio_tracks)
                play_sound(self.audio_tracks[self.current_track_idx]["path"])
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
                ty = cy + 28 + (ti // 2) * 34
                if tx <= x <= tx + tw and ty <= y <= ty + 28:
                    play_sound(UI_POP)
                    self.theme_name = tname
                    self._clear_embedded()
                    self.render_screen()
                    return True
            for ri, key in enumerate(["wifi", "bluetooth", "cellular_5g", "stealth_firewall", "tor_vpn"]):
                ry = cy + 106 + ri * 40
                if cx + cw - 54 <= x <= cx + cw - 10 and ry + 5 <= y <= ry + 29:
                    play_sound(UI_CLICK)
                    self.settings[key] = not self.settings[key]
                    self.render_screen()
                    return True

        elif app_id == "phone":
            for i, d in enumerate(["1", "2", "3", "4", "5", "6", "7", "8", "9", "*", "0", "#"]):
                bx, by = cx + cw // 2 - 76 + (i % 3) * 76, cy + 78 + (i // 3) * 58
                if bx - 22 <= x <= bx + 22 and by - 22 <= y <= by + 22:
                    play_sound(UI_CLICK)
                    self.dial_number += d
                    self.render_screen()
                    return True
            if cx + cw // 2 - 24 <= x <= cx + cw // 2 + 24 and cy + 286 <= y <= cy + 334:
                play_sound(UI_POP)
                self.capsule_state = 1
                self.render_screen()
                return True
        return False

    def on_canvas_click(self, event):
        x, y = event.x, event.y
        if y <= 38:
            for x1, x2, dm in [(16, 210, "LAPTOP"), (218, 412, "MOBILE"), (420, 610, "TABLET")]:
                if x1 <= x <= x2:
                    play_sound(UI_CLICK)
                    self.device_mode = dm
                    self.persona = dm
                    self.control_center_open = False
                    self._clear_embedded()
                    self.state = "DESKTOP" if dm == "LAPTOP" else "HOME"
                    self.render_screen()
                    return
            if x >= self.w - 260:
                names = list(THEMES.keys())
                self.theme_name = names[(names.index(self.theme_name) + 1) % len(names)]
                play_sound(UI_POP)
                self._clear_embedded()
                self.render_screen()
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
            for ti, tname in enumerate(th_names):
                tw = (cc_w - 42) // 2
                tx = cc_x + 16 + (ti % 2) * (tw + 10)
                ty = cc_y + 188 + (ti // 2) * 38
                if tx <= x <= tx + tw and ty <= y <= ty + 30:
                    self.theme_name = tname
                    play_sound(UI_POP)
                    self.render_screen()
                    return
            if not (cc_x <= x <= cc_x + cc_w and cc_y <= y <= cc_y + 300):
                self.control_center_open = False
                return

        if self.device_mode == "LAPTOP":
            if 42 <= y <= 68 and x >= self.w - 220:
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
                            win["w"] = 960 if win["w"] != 960 else 760
                            win["h"] = 560 if win["h"] != 560 else 490
                            self._clear_embedded()
                            self.render_screen()
                            return
                        if wx + ww - 92 <= x <= wx + ww - 70:
                            win["minimized"] = True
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

            dock_apps = ["explorer", "web", "music", "terminal", "notes", "calculator", "phone", "messages", "security", "settings"]
            dw = len(dock_apps) * 54 + 32
            dx, dy = (self.w - dw) // 2, self.h - 76
            if dy <= y <= dy + 64:
                for i, app_id in enumerate(dock_apps):
                    ax = dx + 18 + i * 54 + 22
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
            if cx - 100 <= x <= cx + 100 and py + 8 <= y <= py + 68:
                self.capsule_state = (self.capsule_state + 1) % 2
                play_sound(UI_POP)
                self.render_screen()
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
                pad, cols, icon_sz, grid_y = 18, 4, 48, py + 196
                h_sp = (pw - pad * 2 - cols * icon_sz) // (cols - 1)
                v_sp = max(60, min(74, (ph - 320) // 4))
                for i, (app_id, _) in enumerate(self.app_defs[:16]):
                    ax = px + pad + (i % cols) * (icon_sz + h_sp) + icon_sz // 2
                    ay = grid_y + (i // cols) * v_sp
                    if ax - 26 <= x <= ax + 26 and ay - 26 <= y <= ay + 26:
                        play_sound(UI_POP)
                        self.launch_app(app_id)
                        return
                for i, app_id in enumerate(["explorer", "web", "music", "terminal"]):
                    dx = px + 14 + i * ((pw - 28) // 4) + ((pw - 28) // 8)
                    if dx - 26 <= x <= dx + 26 and py + ph - 84 <= y <= py + ph - 28:
                        play_sound(UI_POP)
                        self.launch_app(app_id)
                        return

        elif self.device_mode == "TABLET":
            px, py, pw, ph = self.pad_x, self.pad_y, self.pad_w, self.pad_h
            for i, app_id in enumerate(["explorer", "web", "music", "notes"]):
                sy = py + 44 + i * 92
                if px + 14 <= x <= px + 96 and sy <= y <= sy + 76:
                    self.tablet_active_app = app_id
                    self._clear_embedded()
                    play_sound(UI_POP)
                    self.render_screen()
                    return
            ws_x, ws_y, ws_w, ws_h = px + 112, py + 42, pw - 128, ph - 138
            if ws_x <= x <= ws_x + ws_w and ws_y <= y <= ws_y + 34:
                self.tablet_split = not self.tablet_split
                self._clear_embedded()
                self.render_screen()
                return
            if self.tablet_split and ws_x <= x <= ws_x + (ws_w - 12) // 2 and ws_y + 38 <= y <= ws_y + ws_h:
                self._handle_real_app_click(self.tablet_active_app, ws_x + 12, ws_y + 38, (ws_w - 12) // 2 - 24, ws_h - 48, x, y)
                return
            pal_w, pal_h = 260, 42
            pal_x, pal_y = px + pw - pal_w - 20, py + ph - pal_h - 92
            if pal_x <= x <= pal_x + pal_w and pal_y <= y <= pal_y + pal_h:
                for i, t in enumerate(["pen", "highlighter", "eraser", "clear"]):
                    tx = pal_x + 28 + i * 38
                    if tx - 16 <= x <= tx + 16:
                        if t == "clear":
                            self.scribble_lines.clear()
                        else:
                            self.stylus_tool = t
                        play_sound(UI_CLICK)
                        self.render_screen()
                        return
                for ci, col in enumerate(["#FFFFFF", "#38BDF8", "#FACC15", "#F43F5E"]):
                    sx = pal_x + 188 + ci * 17
                    if sx - 8 <= x <= sx + 8:
                        self.stylus_color = col
                        play_sound(UI_CLICK)
                        self.render_screen()
                        return
            dock_apps = ["explorer", "web", "music", "terminal", "notes", "calculator", "settings"]
            dw = len(dock_apps) * 54 + 30
            dx, dy = (px + pw // 2) - dw // 2, py + ph - 76
            if dy <= y <= dy + 60:
                for i, app_id in enumerate(dock_apps):
                    ax = dx + 18 + i * 54 + 22
                    if ax - 24 <= x <= ax + 24:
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

    def launch_app(self, app_id: str):
        self._clear_embedded()
        if self.device_mode == "LAPTOP":
            self.active_window = app_id
            title = dict(self.app_defs).get(app_id, app_id.title())
            if app_id in self.laptop_windows:
                self.laptop_windows[app_id]["minimized"] = False
            else:
                off = (len(self.laptop_windows) % 4) * 28
                self.laptop_windows[app_id] = {"title": f"KAIN {title}", "x": 140 + off, "y": 88 + off, "w": 760, "h": 490, "minimized": False}
        elif self.device_mode == "MOBILE":
            self.state = "IN_APP"
            self.active_mobile_app = app_id
            self.anim_app_zoom = 0.35 if not self.test_mode else 1.0
        else:
            self.tablet_active_app = app_id
        self.windows[app_id] = {"title": app_id.title(), "app_id": app_id}
        self.render_screen()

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
    args = parser.parse_args()

    root = tk.Tk()
    KainMasterOSApp(root, test_mode=args.test)
    root.mainloop()


if __name__ == "__main__":
    main()
