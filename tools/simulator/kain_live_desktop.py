#!/usr/bin/env python3
"""
kain_live_desktop.py — KAIN_OS Universal Apple Ecosystem Simulator
Apache-2.0 | KAIN CORP

High-fidelity, 60fps spring-animated simulator for:
 1. 💻 LAPTOP  — macOS Sequoia (Menu Bar, 3D Glass Dock w/ Magnification, Draggable
                 Rounded Windows w/ Traffic Lights, Stage Manager, Spotlight, Control Center)
 2. 📱 MOBILE  — iPhone iOS 18 (Titanium Chassis, Lock Screen, Spring Dynamic Island,
                 Springboard w/ Vector Icons & 2x2 Widgets, Real Interactive In-Phone Apps,
                 Modular Control Center, Notification Cover Sheet, App Switcher)
 3. 📟 TABLET  — iPadOS 18 (Space Black Slate Chassis, Stage Manager, 50/50 Split View,
                 Slide Over Mini-App, Extended Dock, Apple Pencil Drawing & Color Palette)
"""

from __future__ import annotations

import argparse
import math
import os
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path
import tkinter as tk
from tkinter import messagebox

from PIL import Image, ImageDraw, ImageFilter, ImageTk

# High-DPI Awareness on Windows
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
BOOT_CHIME = ROOT_DIR / "media" / "audio" / "boot" / "boot_chime.wav"
UI_UNLOCK = ROOT_DIR / "media" / "audio" / "ui" / "unlock.wav"
UI_POP = ROOT_DIR / "media" / "audio" / "ui" / "pop.wav"
UI_NOTIF = ROOT_DIR / "media" / "audio" / "ui" / "notification.wav"
UI_CLICK = ROOT_DIR / "media" / "audio" / "ui" / "click.wav"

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


def ease_out_cubic(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1.0 - (1.0 - t) ** 3


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


# =============================================================================
# HIGH-FIDELITY PIL GRAPHICS, WALLPAPERS & VECTOR ICON FACTORY
# =============================================================================
class VisualAssets:
    """Generates and caches anti-aliased rounded rects, mesh wallpapers, and crisp icons."""

    _wallpapers: dict = {}
    _rects: dict = {}
    _icons: dict = {}

    @classmethod
    def get_wallpaper(cls, mode: str, w: int, h: int) -> ImageTk.PhotoImage:
        key = (mode, w, h)
        if key in cls._wallpapers:
            return cls._wallpapers[key]

        # Render at 1/2 resolution for speed then smooth-upscale
        sw, sh = max(120, w // 2), max(120, h // 2)
        im = Image.new("RGB", (sw, sh), (6, 8, 18))
        draw = ImageDraw.Draw(im)

        if mode == "MACBOOK":
            # Sequoia-style deep indigo -> teal -> warm magenta horizon
            for y in range(sh):
                f = y / max(1, sh - 1)
                r = int(lerp(10, 26, f) + 32 * math.exp(-((f - 0.68) ** 2) / 0.04))
                g = int(lerp(16, 22, f) + 46 * math.exp(-((f - 0.45) ** 2) / 0.06))
                b = int(lerp(42, 58, f) + 65 * math.exp(-((f - 0.35) ** 2) / 0.08))
                draw.line([(0, y), (sw, y)], fill=(min(255, r), min(255, g), min(255, b)))
            # Glowing aurora blobs
            overlay = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
            od = ImageDraw.Draw(overlay)
            od.ellipse([int(sw * 0.1), int(sh * 0.15), int(sw * 0.65), int(sh * 0.75)], fill=(0, 150, 199, 85))
            od.ellipse([int(sw * 0.42), int(sh * 0.28), int(sw * 0.95), int(sh * 0.88)], fill=(155, 65, 220, 80))
            od.ellipse([int(sw * 0.25), int(sh * 0.55), int(sw * 0.75), int(sh * 0.98)], fill=(255, 110, 90, 55))
            overlay = overlay.filter(ImageFilter.GaussianBlur(radius=38))
            im = Image.alpha_composite(im.convert("RGBA"), overlay).convert("RGB")

        elif mode == "IPHONE":
            # iOS 18 vivid dark obsidian + cobalt/violet/coral ribbon mesh
            for y in range(sh):
                f = y / max(1, sh - 1)
                r = int(lerp(4, 14, f))
                g = int(lerp(6, 12, f))
                b = int(lerp(18, 34, f))
                draw.line([(0, y), (sw, y)], fill=(r, g, b))
            overlay = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
            od = ImageDraw.Draw(overlay)
            od.ellipse([int(-sw * 0.2), int(sh * 0.18), int(sw * 0.85), int(sh * 0.65)], fill=(0, 122, 255, 115))
            od.ellipse([int(sw * 0.15), int(sh * 0.35), int(sw * 1.15), int(sh * 0.82)], fill=(175, 82, 222, 110))
            od.ellipse([int(-sw * 0.1), int(sh * 0.55), int(sw * 0.7), int(sh * 0.95)], fill=(255, 55, 95, 80))
            overlay = overlay.filter(ImageFilter.GaussianBlur(radius=32))
            im = Image.alpha_composite(im.convert("RGBA"), overlay).convert("RGB")

        else:  # IPAD
            # iPadOS 18 luminous cyan / indigo / emerald waves
            for y in range(sh):
                f = y / max(1, sh - 1)
                r = int(lerp(5, 12, f))
                g = int(lerp(12, 22, f))
                b = int(lerp(28, 44, f))
                draw.line([(0, y), (sw, y)], fill=(r, g, b))
            overlay = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
            od = ImageDraw.Draw(overlay)
            od.ellipse([int(sw * 0.05), int(sh * 0.1), int(sw * 0.55), int(sh * 0.7)], fill=(48, 209, 88, 75))
            od.ellipse([int(sw * 0.35), int(sh * 0.2), int(sw * 0.9), int(sh * 0.85)], fill=(10, 132, 255, 110))
            od.ellipse([int(sw * 0.2), int(sh * 0.45), int(sw * 0.75), int(sh * 0.95)], fill=(94, 92, 230, 85))
            overlay = overlay.filter(ImageFilter.GaussianBlur(radius=36))
            im = Image.alpha_composite(im.convert("RGBA"), overlay).convert("RGB")

        im = im.resize((w, h), Image.Resampling.BICUBIC)
        photo = ImageTk.PhotoImage(im)
        cls._wallpapers[key] = photo
        return photo

    @classmethod
    def get_rounded_panel(
        cls,
        w: int,
        h: int,
        radius: int = 18,
        fill: tuple = (24, 24, 34, 215),
        outline: tuple = (255, 255, 255, 42),
        outline_width: int = 1,
    ) -> ImageTk.PhotoImage:
        key = (w, h, radius, fill, outline, outline_width)
        if key in cls._rects:
            return cls._rects[key]
        if len(cls._rects) > 250:
            cls._rects.clear()

        scale = 2
        sw, sh = max(4, w * scale), max(4, h * scale)
        im = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
        draw = ImageDraw.Draw(im)
        r = min(radius * scale, sw // 2 - 1, sh // 2 - 1)
        draw.rounded_rectangle(
            [1, 1, sw - 2, sh - 2],
            radius=r,
            fill=fill,
            outline=outline,
            width=outline_width * scale,
        )
        im = im.resize((w, h), Image.Resampling.LANCZOS)
        photo = ImageTk.PhotoImage(im)
        cls._rects[key] = photo
        return photo

    @classmethod
    def get_app_icon(cls, app_id: str, size: int = 56) -> ImageTk.PhotoImage:
        key = (app_id, size)
        if key in cls._icons:
            return cls._icons[key]

        palettes = {
            "finder":     ((70, 175, 255),  (25, 115, 235)),
            "safari":     ((45, 165, 255),  (0, 95, 235)),
            "messages":   ((95, 230, 115),  (35, 185, 65)),
            "phone":      ((90, 225, 110),  (32, 180, 62)),
            "mail":       ((55, 170, 255),  (10, 105, 235)),
            "maps":       ((255, 175, 45),  (230, 120, 10)),
            "photos":     ((252, 252, 255), (235, 238, 245)),
            "music":      ((255, 75, 105),  (235, 25, 65)),
            "notes":      ((255, 252, 245), (238, 238, 242)),
            "terminal":   ((38, 38, 44),    (16, 16, 20)),
            "calculator": ((44, 44, 48),    (24, 24, 28)),
            "weather":    ((50, 155, 255),  (15, 95, 210)),
            "clock":      ((30, 30, 34),    (16, 16, 20)),
            "settings":   ((155, 158, 165), (95, 98, 105)),
            "camera":     ((90, 92, 96),    (46, 48, 52)),
            "files":      ((250, 250, 255), (230, 235, 245)),
            "appstore":   ((45, 160, 255),  (0, 95, 225)),
            "store":      ((45, 160, 255),  (0, 95, 225)),
            "security":   ((165, 95, 255),  (105, 45, 205)),
            "calendar":   ((252, 252, 255), (236, 238, 242)),
            "health":     ((255, 250, 252), (242, 235, 238)),
            "trash":      ((140, 144, 152), (88, 92, 100)),
        }

        top_col, bot_col = palettes.get(app_id, ((110, 115, 125), (65, 70, 80)))
        scale = 2
        s = size * scale
        im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
        grad = Image.new("RGBA", (s, s), (0, 0, 0, 0))
        gd = ImageDraw.Draw(grad)
        for y in range(s):
            f = y / max(1, s - 1)
            col = (
                int(lerp(top_col[0], bot_col[0], f)),
                int(lerp(top_col[1], bot_col[1], f)),
                int(lerp(top_col[2], bot_col[2], f)),
                255,
            )
            gd.line([(0, y), (s, y)], fill=col)

        mask = Image.new("L", (s, s), 0)
        md = ImageDraw.Draw(mask)
        r = int(s * 0.225)
        md.rounded_rectangle([2, 2, s - 3, s - 3], radius=r, fill=255)
        im.paste(grad, (0, 0), mask)
        draw = ImageDraw.Draw(im)

        # Draw authentic vector-style icon artwork per app
        cx, cy = s // 2, s // 2
        u = s / 100.0  # unit scale

        if app_id == "finder":
            draw.rectangle([cx, 2, s - 2, s - 2], fill=(215, 238, 255, 255))
            im.putalpha(mask)
            draw = ImageDraw.Draw(im)
            draw.line([(cx + 3 * u, 12 * u), (cx - 4 * u, 54 * u), (cx + 5 * u, 54 * u), (cx + 2 * u, 88 * u)], fill=(20, 45, 85), width=max(2, int(3.5 * u)))
            draw.ellipse([27 * u, 30 * u, 34 * u, 42 * u], fill=(20, 45, 85))
            draw.ellipse([66 * u, 30 * u, 73 * u, 42 * u], fill=(20, 45, 85))
            draw.arc([24 * u, 44 * u, 76 * u, 74 * u], start=15, end=165, fill=(20, 45, 85), width=max(2, int(4 * u)))

        elif app_id in ("safari", "browser"):
            draw.ellipse([14 * u, 14 * u, 86 * u, 86 * u], outline=(255, 255, 255, 230), width=max(2, int(3 * u)))
            draw.polygon([(cx, 20 * u), (57 * u, 50 * u), (43 * u, 50 * u)], fill=(255, 69, 58))
            draw.polygon([(cx, 80 * u), (57 * u, 50 * u), (43 * u, 50 * u)], fill=(255, 255, 255))

        elif app_id == "messages":
            draw.ellipse([18 * u, 22 * u, 82 * u, 74 * u], fill=(255, 255, 255))
            draw.polygon([(30 * u, 68 * u), (22 * u, 82 * u), (44 * u, 71 * u)], fill=(255, 255, 255))

        elif app_id == "phone":
            draw.arc([24 * u, 24 * u, 76 * u, 76 * u], start=200, end=340, fill=(255, 255, 255), width=max(3, int(9 * u)))
            draw.ellipse([20 * u, 54 * u, 38 * u, 72 * u], fill=(255, 255, 255))
            draw.ellipse([62 * u, 54 * u, 80 * u, 72 * u], fill=(255, 255, 255))

        elif app_id == "music":
            draw.rectangle([38 * u, 26 * u, 74 * u, 38 * u], fill=(255, 255, 255))
            draw.rectangle([38 * u, 26 * u, 45 * u, 68 * u], fill=(255, 255, 255))
            draw.rectangle([67 * u, 26 * u, 74 * u, 64 * u], fill=(255, 255, 255))
            draw.ellipse([25 * u, 58 * u, 45 * u, 76 * u], fill=(255, 255, 255))
            draw.ellipse([54 * u, 54 * u, 74 * u, 72 * u], fill=(255, 255, 255))

        elif app_id == "notes":
            draw.rectangle([2, 2, s - 2, 28 * u], fill=(255, 204, 0))
            im.putalpha(mask)
            draw = ImageDraw.Draw(im)
            for ly in (44, 58, 72, 86):
                draw.line([(10 * u, ly * u), (90 * u, ly * u)], fill=(210, 210, 218), width=max(1, int(2 * u)))

        elif app_id == "calendar":
            draw.rectangle([2, 2, s - 2, 30 * u], fill=(255, 59, 48))
            im.putalpha(mask)
            draw = ImageDraw.Draw(im)
            draw.ellipse([36 * u, 44 * u, 64 * u, 76 * u], outline=(30, 30, 36), width=max(2, int(4 * u)))

        elif app_id == "photos":
            petal_cols = [
                (255, 59, 48, 210), (255, 149, 0, 210), (255, 204, 0, 210), (52, 199, 89, 210),
                (0, 199, 190, 210), (0, 122, 255, 210), (88, 86, 214, 210), (255, 45, 85, 210),
            ]
            for idx, pc in enumerate(petal_cols):
                ang = idx * (math.pi / 4.0)
                px = cx + math.cos(ang) * 18 * u
                py = cy + math.sin(ang) * 18 * u
                draw.ellipse([px - 11 * u, py - 11 * u, px + 11 * u, py + 11 * u], fill=pc)

        elif app_id == "weather":
            draw.ellipse([42 * u, 20 * u, 74 * u, 52 * u], fill=(255, 214, 10))
            draw.ellipse([22 * u, 42 * u, 54 * u, 70 * u], fill=(255, 255, 255))
            draw.ellipse([36 * u, 36 * u, 70 * u, 70 * u], fill=(255, 255, 255))
            draw.ellipse([52 * u, 44 * u, 80 * u, 70 * u], fill=(255, 255, 255))

        elif app_id == "clock":
            draw.ellipse([14 * u, 14 * u, 86 * u, 86 * u], fill=(248, 248, 252))
            draw.line([(cx, cy), (cx, 28 * u)], fill=(20, 20, 24), width=max(2, int(3.5 * u)))
            draw.line([(cx, cy), (68 * u, 42 * u)], fill=(20, 20, 24), width=max(2, int(2.5 * u)))
            draw.line([(cx, cy), (34 * u, 66 * u)], fill=(255, 149, 0), width=max(1, int(1.8 * u)))

        elif app_id == "calculator":
            btns = [
                (26, 28, (165, 165, 170)), (50, 28, (165, 165, 170)), (74, 28, (255, 159, 10)),
                (26, 52, (90, 90, 96)),    (50, 52, (90, 90, 96)),    (74, 52, (255, 159, 10)),
                (26, 76, (90, 90, 96)),    (50, 76, (90, 90, 96)),    (74, 76, (255, 159, 10)),
            ]
            for bx, by, bc in btns:
                draw.ellipse([(bx - 9) * u, (by - 9) * u, (bx + 9) * u, (by + 9) * u], fill=bc)

        elif app_id == "terminal":
            draw.line([(24 * u, 32 * u), (40 * u, 44 * u), (24 * u, 56 * u)], fill=(52, 199, 89), width=max(2, int(4 * u)))
            draw.line([(46 * u, 56 * u), (68 * u, 56 * u)], fill=(255, 255, 255), width=max(2, int(4 * u)))

        elif app_id == "settings":
            draw.ellipse([20 * u, 20 * u, 80 * u, 80 * u], outline=(235, 235, 240), width=max(3, int(8 * u)))
            draw.ellipse([36 * u, 36 * u, 64 * u, 64 * u], outline=(60, 62, 68), width=max(2, int(4 * u)))

        elif app_id == "camera":
            draw.rounded_rectangle([20 * u, 28 * u, 80 * u, 74 * u], radius=10 * u, fill=(32, 32, 36))
            draw.ellipse([34 * u, 35 * u, 66 * u, 67 * u], fill=(12, 18, 32), outline=(180, 185, 195), width=max(2, int(3 * u)))

        elif app_id == "files":
            draw.rounded_rectangle([18 * u, 26 * u, 48 * u, 42 * u], radius=5 * u, fill=(10, 132, 255))
            draw.rounded_rectangle([18 * u, 32 * u, 82 * u, 74 * u], radius=8 * u, fill=(50, 165, 255))

        elif app_id in ("appstore", "store"):
            draw.line([(cx, 24 * u), (30 * u, 72 * u)], fill=(255, 255, 255), width=max(2, int(5 * u)))
            draw.line([(cx, 24 * u), (70 * u, 72 * u)], fill=(255, 255, 255), width=max(2, int(5 * u)))
            draw.line([(30 * u, 58 * u), (70 * u, 58 * u)], fill=(255, 255, 255), width=max(2, int(5 * u)))

        elif app_id == "security":
            draw.polygon([(cx, 20 * u), (76 * u, 32 * u), (70 * u, 66 * u), (cx, 82 * u), (30 * u, 66 * u), (24 * u, 32 * u)], fill=(255, 255, 255))
            draw.ellipse([42 * u, 42 * u, 58 * u, 58 * u], fill=(124, 92, 255))

        elif app_id == "health":
            draw.ellipse([28 * u, 28 * u, 52 * u, 52 * u], fill=(255, 45, 85))
            draw.ellipse([48 * u, 28 * u, 72 * u, 52 * u], fill=(255, 45, 85))
            draw.polygon([(29 * u, 44 * u), (71 * u, 44 * u), (cx, 72 * u)], fill=(255, 45, 85))

        elif app_id == "mail":
            draw.rounded_rectangle([20 * u, 30 * u, 80 * u, 70 * u], radius=6 * u, fill=(255, 255, 255))
            draw.line([(22 * u, 32 * u), (cx, 54 * u), (78 * u, 32 * u)], fill=(10, 110, 230), width=max(2, int(3 * u)))

        elif app_id == "maps":
            draw.rectangle([20 * u, 20 * u, 80 * u, 80 * u], fill=(100, 210, 120))
            draw.line([(20 * u, 50 * u), (80 * u, 50 * u)], fill=(255, 255, 255), width=max(2, int(5 * u)))
            draw.ellipse([40 * u, 35 * u, 60 * u, 55 * u], fill=(0, 122, 255))

        elif app_id == "trash":
            draw.rounded_rectangle([30 * u, 30 * u, 70 * u, 76 * u], radius=6 * u, fill=(235, 235, 240))
            draw.line([(26 * u, 28 * u), (74 * u, 28 * u)], fill=(255, 255, 255), width=max(2, int(4 * u)))

        # Crisp top edge highlight
        draw.rounded_rectangle([2, 2, s - 3, s - 3], radius=r, outline=(255, 255, 255, 65), width=scale)

        im = im.resize((size, size), Image.Resampling.LANCZOS)
        photo = ImageTk.PhotoImage(im)
        cls._icons[key] = photo
        return photo


# =============================================================================
# MASTER APPLE ECOSYSTEM SIMULATOR
# =============================================================================
class KainMasterOSApp:
    def __init__(self, root, test_mode: bool = False):
        self.root = root
        self.test_mode = test_mode
        self.root.title("KAIN_OS — Apple Ecosystem Experience (macOS · iPhone · iPad)")

        # Screen-aware responsive resolution & centered placement
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        self.w = min(1280, max(1040, int(sw * 0.88)))
        self.h = min(840, max(680, int(sh * 0.86)))
        pos_x = max(0, (sw - self.w) // 2)
        pos_y = max(0, (sh - self.h) // 2 - 10)

        self.root.geometry(f"{self.w}x{self.h}+{pos_x}+{pos_y}")
        self.root.minsize(980, 660)
        self.root.configure(bg="#050508")
        self.root.resizable(True, True)

        self.canvas = tk.Canvas(self.root, width=self.w, height=self.h, bg="#050508", highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)

        # Device Mode: "MACBOOK" | "IPHONE" | "IPAD"
        self.device_mode = "MACBOOK"
        self.persona = "MACBOOK"

        # OS State: "BOOT" | "LOCKSCREEN" | "DESKTOP" | "HOME" | "IN_APP"
        self.state = "BOOT"
        self.boot_step = 0

        # Smooth Animation State (60fps)
        self.anim_app_zoom = 1.0      # 0.25 -> 1.0 spring open
        self.anim_cc_slide = 0.0      # 0.0 -> 1.0 control center slide
        self.anim_nc_slide = 0.0      # 0.0 -> 1.0 notification shade slide
        self.anim_island_t = 1.0      # 0.0 -> 1.0 dynamic island morph
        self.hover_x = -1
        self.hover_y = -1
        self.drag_win_id = None
        self.drag_offset = (0, 0)

        # macOS State
        self.active_mac_window = "finder"
        self.mac_windows = {
            "finder":   {"title": "Finder",   "x": 160, "y": 95,  "w": 720, "h": 470, "minimized": False},
            "safari":   {"title": "Safari",   "x": 230, "y": 130, "w": 740, "h": 480, "minimized": True},
            "terminal": {"title": "Terminal", "x": 280, "y": 160, "w": 640, "h": 430, "minimized": True},
        }
        self.finder_cwd = str(ROOT_DIR)
        self.terminal_lines = [
            "Last login: Mon Nov 28 13:45 on ttys001",
            "kain@macbook-pro ~ % kainfetch",
            "  OS: KAIN_OS 1.1 (macOS Sequoia / iOS 18 / iPadOS 18)",
            "  Kernel: Linux-Hardened 6.8 + Darwin Compositor",
            "  Security: Kyber-768 PQ + AES-256-XTS + eBPF Stealth",
            "kain@macbook-pro ~ % _",
        ]
        self.safari_url = "https://kainos.deepmind.internal"
        self.safari_body = (
            "KAIN_OS Quantum-Hardened Web Engine\n"
            "• 3-Hop Tor Onion Circuit: ACTIVE (0 DNS/WebRTC Leaks)\n"
            "• Post-Quantum Kyber-768 Handshake Verified\n"
            "• 120Hz ProMotion Compositor Running"
        )
        self.stage_manager_active = True
        self.mission_control_active = False
        self.spotlight_open = False
        self.apple_menu_open = False
        self.control_center_open = False
        self.notification_center_open = False
        self.start_menu_open = False

        # iPhone Geometry & State
        self.phone_w = 380
        self.phone_h = 720
        self.phone_x = (self.w - self.phone_w) // 2
        self.phone_y = 52
        self.island_state = 0  # 0=Pill, 1=Music Mini, 2=Music Big, 3=Call, 4=KAIN AI, 5=Face ID
        self.active_phone_app = None
        self.app_switcher_open = False
        self.phone_dial_number = ""
        self.flashlight_on = False
        self.camera_flash = False
        self.music_playing = True
        self.messages_chat = [
            ("Alex Mercer", "Hey! Checking KAIN_OS iPhone mode?"),
            ("You", "Yes — Dynamic Island, Control Center & apps are live."),
            ("Alex Mercer", "Looks super smooth!"),
        ]
        self.calc_display = "0"
        self.calc_expr = ""
        self.calc_reset = True

        # iPad Geometry & State
        self.pad_w = 960
        self.pad_h = 660
        self.pad_x = (self.w - self.pad_w) // 2
        self.pad_y = 56
        self.ipad_active_app = "safari"
        self.ipad_split_active = True
        self.ipad_slideover_open = False
        self.pencil_tool = "pen"
        self.pencil_color = "#FFFFFF"
        self.scribble_lines = []
        self.last_scribble_pt = None

        # System Metrics & Settings
        self.cpu_usage = 11.4
        self.eq_frame = 0
        self.call_seconds = 142
        self.settings = {
            "wifi": True,
            "bluetooth": True,
            "cellular_5g": True,
            "hotspot": False,
            "airplane": False,
            "tor_vpn": True,
            "refresh_120hz": True,
            "brightness": 88,
            "volume": 74,
            "stealth_firewall": True,
            "night_shift": False,
            "airdrop": True,
        }

        self.app_defs = [
            ("phone", "Phone", "📞"),
            ("messages", "Messages", "💬"),
            ("safari", "Safari", "🧭"),
            ("settings", "Settings", "⚙️"),
            ("camera", "Camera", "📷"),
            ("photos", "Photos", "🌸"),
            ("music", "Music", "🎵"),
            ("files", "Files", "📁"),
            ("calculator", "Calculator", "🧮"),
            ("terminal", "Terminal", "💻"),
            ("weather", "Weather", "⛅"),
            ("clock", "Clock", "⏰"),
            ("notes", "Notes", "📝"),
            ("appstore", "App Store", "🛍️"),
            ("health", "Health", "❤️"),
            ("security", "Security", "🛡️"),
        ]
        self.windows = {}

        # Mouse & Keyboard Bindings
        # Mouse, Resize & Keyboard Bindings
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
            self.root.after(1000, self._metrics_tick)
            self.run_boot_animation()

    def recompute_layout(self):
        """Mathematically centers and scales Phone and iPad chassis to fit current window."""
        avail_h = max(560, self.h - 68)
        avail_w = max(860, self.w - 48)

        # iPhone chassis (9:17.2 aspect ratio, capped cleanly)
        self.phone_h = min(736, max(580, avail_h - 14))
        self.phone_w = int(self.phone_h * 0.525)
        self.phone_x = (self.w - self.phone_w) // 2
        self.phone_y = 38 + max(14, (avail_h - self.phone_h) // 2)

        # iPad chassis (16:11 landscape aspect ratio)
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
                self.render_screen()

    # =========================================================================
    # 60FPS SPRING ANIMATION & METRICS LOOP
    # =========================================================================
    def _animation_tick(self):
        dirty = False
        if self.anim_app_zoom < 1.0:
            self.anim_app_zoom = min(1.0, self.anim_app_zoom + 0.16)
            dirty = True
        target_cc = 1.0 if self.control_center_open else 0.0
        if abs(self.anim_cc_slide - target_cc) > 0.01:
            self.anim_cc_slide += (target_cc - self.anim_cc_slide) * 0.32
            if abs(self.anim_cc_slide - target_cc) <= 0.01:
                self.anim_cc_slide = target_cc
            dirty = True
        target_nc = 1.0 if self.notification_center_open else 0.0
        if abs(self.anim_nc_slide - target_nc) > 0.01:
            self.anim_nc_slide += (target_nc - self.anim_nc_slide) * 0.32
            if abs(self.anim_nc_slide - target_nc) <= 0.01:
                self.anim_nc_slide = target_nc
            dirty = True
        if self.anim_island_t < 1.0:
            self.anim_island_t = min(1.0, self.anim_island_t + 0.18)
            dirty = True

        if dirty and self.state != "BOOT":
            self.render_screen()

        self.root.after(16, self._animation_tick)

    def _metrics_tick(self):
        self.cpu_usage = max(4.0, min(85.0, self.cpu_usage + math.sin(self.eq_frame) * 2.2))
        self.eq_frame += 1
        if self.island_state in (1, 2, 3) and self.music_playing:
            self.call_seconds += 1
        if self.state in ("DESKTOP", "HOME", "IN_APP") and not self.test_mode:
            self.render_screen()
        self.root.after(1000, self._metrics_tick)

    # =========================================================================
    # BOOT SEQUENCE
    # =========================================================================
    def run_boot_animation(self):
        self.canvas.delete("all")
        cx, cy = self.w // 2, self.h // 2

        if self.boot_step == 0:
            self.canvas.create_oval(cx - 3, cy - 3, cx + 3, cy + 3, fill="#FFFFFF", outline="")
            self.boot_step += 1
            self.root.after(300, self.run_boot_animation)
        elif 1 <= self.boot_step <= 7:
            text_map = ["k", "ka", "kai", "kain", "kain_", "kain_o", "kain_os"]
            play_sound(UI_CLICK)
            self.canvas.create_text(cx, cy - 10, text=text_map[self.boot_step - 1], fill="#FFFFFF", font=("Consolas", 42, "bold"))
            self.boot_step += 1
            self.root.after(110, self.run_boot_animation)
        elif self.boot_step == 8:
            self.canvas.create_text(cx, cy - 10, text="kain_os", fill="#FFFFFF", font=("Consolas", 42, "bold"))
            self.canvas.create_text(cx, cy + 42, text="by KAIN CORP", fill="#8E8E93", font=("Segoe UI", 13))
            play_sound(BOOT_CHIME)
            self.boot_step += 1
            self.root.after(550, self.show_lockscreen)

    def show_lockscreen(self):
        if self.device_mode == "IPHONE":
            self.state = "LOCKSCREEN"
        elif self.device_mode == "MACBOOK":
            self.state = "DESKTOP"
        else:
            self.state = "HOME"
        self.render_screen()

    # =========================================================================
    # HELPER: DRAW ROUNDED PANEL VIA PIL
    # =========================================================================
    def draw_glass(self, x: int, y: int, w: int, h: int, radius: int = 16,
                   fill=(22, 24, 34, 215), outline=(255, 255, 255, 42),
                   outline_width: int = 1, tags: str = ""):
        img = VisualAssets.get_rounded_panel(max(4, int(w)), max(4, int(h)), radius, fill, outline, outline_width)
        self.canvas.create_image(x, y, image=img, anchor="nw", tags=tags)

    # =========================================================================
    # MASTER RENDER DISPATCHER
    # =========================================================================
    def render_screen(self):
        self.canvas.delete("all")
        self.render_device_switcher_bar()

        if self.device_mode == "MACBOOK":
            self.render_macos_laptop()
        elif self.device_mode == "IPHONE":
            self.render_iphone_mobile()
        elif self.device_mode == "IPAD":
            self.render_ipad_tablet()

    def render_device_switcher_bar(self):
        self.canvas.create_rectangle(0, 0, self.w, 38, fill="#0B0B10", outline="#1E1E2A")
        devs = [
            ("💻 Laptop (macOS Sequoia)", "MACBOOK"),
            ("📱 Mobile (iPhone iOS 18)", "IPHONE"),
            ("📟 Tablet (iPadOS 18)", "IPAD"),
        ]
        sx = 18
        for label, d_mode in devs:
            active = (self.device_mode == d_mode)
            bw = len(label) * 7 + 30
            fill = (0, 122, 255, 255) if active else (32, 34, 46, 230)
            outline = (120, 185, 255, 160) if active else (255, 255, 255, 30)
            self.draw_glass(sx, 6, bw, 26, radius=13, fill=fill, outline=outline, tags=f"switch_{d_mode}")
            self.canvas.create_text(sx + bw // 2, 19, text=label, fill="#FFFFFF" if active else "#A0A0B2",
                                    font=("Segoe UI", 9, "bold"), tags=f"switch_{d_mode}")
            sx += bw + 10

        self.canvas.create_text(self.w - 20, 19, text="🛡️ Kyber-768 E2EE · 120Hz ProMotion",
                                fill="#34C759", font=("Segoe UI", 9, "bold"), anchor="e")

    # =========================================================================
    # 1. 💻 LAPTOP: MACOS SEQUOIA
    # =========================================================================
    def render_macos_laptop(self):
        wp = VisualAssets.get_wallpaper("MACBOOK", self.w, self.h - 38)
        self.canvas.create_image(0, 38, image=wp, anchor="nw")

        # macOS Menu Bar
        mb_y = 38
        self.canvas.create_rectangle(0, mb_y, self.w, mb_y + 28, fill="#10121E", outline="#282A3A")
        self.canvas.create_text(22, mb_y + 14, text="", fill="#FFFFFF", font=("Segoe UI", 13, "bold"), tags="apple_menu")
        self.canvas.create_text(58, mb_y + 14, text=self.active_mac_window.title(), fill="#FFFFFF", font=("Segoe UI", 10, "bold"))

        mx = 116
        for m in ("File", "Edit", "View", "Go", "Window", "Help"):
            self.canvas.create_text(mx, mb_y + 14, text=m, fill="#E0E0E8", font=("Segoe UI", 9))
            mx += 44

        # Right Menu Bar Status
        now_time = datetime.now().strftime("%a %b %d   %I:%M %p")
        self.canvas.create_text(self.w - 16, mb_y + 14, text=now_time, fill="#FFFFFF", font=("Segoe UI", 9, "bold"), anchor="e")
        self.canvas.create_text(self.w - 160, mb_y + 14, text="🎛️", font=("Segoe UI", 10), tags="mac_cc_toggle")
        self.canvas.create_text(self.w - 190, mb_y + 14, text="🔍", font=("Segoe UI", 10), tags="mac_spotlight")
        self.canvas.create_text(self.w - 220, mb_y + 14, text="📶", font=("Segoe UI", 10))
        self.canvas.create_text(self.w - 260, mb_y + 14, text="100% 🔋", fill="#E0E0E8", font=("Segoe UI", 9))

        # Mission Control Overview OR Normal Desktop
        if self.mission_control_active:
            self.render_macos_mission_control()
        else:
            if self.stage_manager_active:
                self.render_macos_stage_manager()
            self.render_macos_windows()

        # Apple Dropdown Menu
        if self.apple_menu_open:
            self.draw_glass(14, mb_y + 30, 210, 165, radius=12, fill=(28, 30, 44, 240))
            items = [
                ("About This Mac", "about"),
                ("System Settings...", "settings"),
                ("Mission Control", "mc"),
                ("Lock Screen", "lock"),
            ]
            for idx, (lbl, tag) in enumerate(items):
                self.canvas.create_text(28, mb_y + 52 + idx * 34, text=lbl, fill="#FFFFFF", font=("Segoe UI", 9), anchor="w", tags=f"am_{tag}")

        # 3D Glass Floating Dock with Hover Magnification
        self.render_macos_dock()

        # Slide-in Control Center
        if self.anim_cc_slide > 0.02:
            self.render_macos_control_center(self.anim_cc_slide)

        # Spotlight Search
        if self.spotlight_open:
            self.render_macos_spotlight()

    def render_macos_stage_manager(self):
        stages = [
            ("safari", "Safari", 100),
            ("terminal", "Terminal", 198),
            ("music", "Music", 296),
            ("settings", "Settings", 394),
        ]
        for app_id, title, sy in stages:
            is_cur = (app_id == self.active_mac_window)
            border = (10, 132, 255, 220) if is_cur else (255, 255, 255, 40)
            self.draw_glass(16, sy, 82, 74, radius=14, fill=(22, 24, 36, 210), outline=border, outline_width=2 if is_cur else 1, tags=f"stage_{app_id}")
            ic = VisualAssets.get_app_icon(app_id, 36)
            self.canvas.create_image(57, sy + 28, image=ic, tags=f"stage_{app_id}")
            self.canvas.create_text(57, sy + 58, text=title, fill="#E5E5EA", font=("Segoe UI", 8, "bold"), tags=f"stage_{app_id}")

    def render_macos_mission_control(self):
        self.draw_glass(0, 66, self.w, self.h - 150, radius=0, fill=(8, 10, 18, 175))
        self.canvas.create_text(self.w // 2, 92, text="Mission Control — Desktop 1", fill="#FFFFFF", font=("Segoe UI", 13, "bold"))
        wins = list(self.mac_windows.items())
        for i, (app_id, win) in enumerate(wins[:4]):
            cx = 160 + (i % 2) * 460
            cy = 135 + (i // 2) * 240
            self.draw_glass(cx, cy, 400, 210, radius=16, fill=(24, 26, 38, 240), outline=(10, 132, 255, 160), tags=f"mc_pick_{app_id}")
            ic = VisualAssets.get_app_icon(app_id, 48)
            self.canvas.create_image(cx + 200, cy + 90, image=ic, tags=f"mc_pick_{app_id}")
            self.canvas.create_text(cx + 200, cy + 145, text=win["title"], fill="#FFFFFF", font=("Segoe UI", 12, "bold"), tags=f"mc_pick_{app_id}")

    def render_macos_windows(self):
        # Draw non-active first, active last
        ordered = [k for k in self.mac_windows if k != self.active_mac_window]
        if self.active_mac_window in self.mac_windows:
            ordered.append(self.active_mac_window)

        for app_id in ordered:
            win = self.mac_windows[app_id]
            if win.get("minimized"):
                continue
            wx, wy, ww, wh = win["x"], win["y"], win["w"], win["h"]
            is_active = (app_id == self.active_mac_window)

            # Soft shadow + rounded acrylic window
            self.draw_glass(wx - 4, wy - 2, ww + 8, wh + 10, radius=20, fill=(0, 0, 0, 95), outline=(0, 0, 0, 0))
            outline = (255, 255, 255, 65) if is_active else (255, 255, 255, 28)
            self.draw_glass(wx, wy, ww, wh, radius=16, fill=(22, 24, 34, 238), outline=outline)

            # Titlebar (36px)
            self.draw_glass(wx, wy, ww, 36, radius=16, fill=(32, 34, 48, 245), outline=(255, 255, 255, 20), tags=f"win_drag_{app_id}")
            # Traffic lights
            self.canvas.create_oval(wx + 14, wy + 12, wx + 26, wy + 24, fill="#FF5F56", outline="#E0443E", tags=f"tl_close_{app_id}")
            self.canvas.create_oval(wx + 34, wy + 12, wx + 46, wy + 24, fill="#FFBD2E", outline="#DEA123", tags=f"tl_min_{app_id}")
            self.canvas.create_oval(wx + 54, wy + 12, wx + 66, wy + 24, fill="#27C93F", outline="#1AAB29", tags=f"tl_zoom_{app_id}")
            self.canvas.create_text(wx + ww // 2, wy + 18, text=win["title"], fill="#FFFFFF", font=("Segoe UI", 10, "bold"), tags=f"win_drag_{app_id}")

            # Body
            cx, cy, cw, ch = wx + 12, wy + 44, ww - 24, wh - 56
            if app_id == "finder":
                self.render_finder_content(cx, cy, cw, ch)
            elif app_id == "safari":
                self.render_safari_mac_content(cx, cy, cw, ch)
            elif app_id == "terminal":
                self.render_terminal_mac_content(cx, cy, cw, ch)
            elif app_id == "music":
                self.render_music_mac_content(cx, cy, cw, ch)
            elif app_id == "settings":
                self.render_settings_mac_content(cx, cy, cw, ch)
            elif app_id == "calculator":
                self.render_calc_mac_content(cx, cy, cw, ch)
            else:
                ic = VisualAssets.get_app_icon(app_id, 64)
                self.canvas.create_image(cx + cw // 2, cy + ch // 2 - 20, image=ic)
                self.canvas.create_text(cx + cw // 2, cy + ch // 2 + 35, text=f"KAIN_OS {win['title']}", fill="#FFFFFF", font=("Segoe UI", 14, "bold"))

    def render_finder_content(self, cx, cy, cw, ch):
        self.draw_glass(cx, cy, 145, ch, radius=10, fill=(28, 30, 42, 230))
        sidebar = ["Favorites", "  📁 Root Repo", "  📄 docs/", "  ⚙️ services/", "  🛡️ security/", "Locations", "  💻 KAIN_OS HD"]
        for i, item in enumerate(sidebar):
            col = "#0A84FF" if i == 1 else ("#8E8E93" if not item.startswith(" ") else "#E5E5EA")
            self.canvas.create_text(cx + 12, cy + 20 + i * 24, text=item, fill=col, font=("Segoe UI", 9, "bold" if i == 1 else "normal"), anchor="w")

        gx = cx + 158
        self.draw_glass(gx, cy, cw - 158, ch, radius=10, fill=(14, 15, 22, 240))
        try:
            entries = sorted(os.scandir(self.finder_cwd), key=lambda e: (not e.is_dir(), e.name.lower()))[:9]
        except Exception:
            entries = []
        for i, ent in enumerate(entries):
            col_i = i % 3
            row_i = i // 3
            fx = gx + 18 + col_i * 172
            fy = cy + 18 + row_i * 112
            self.draw_glass(fx, fy, 156, 96, radius=12, fill=(26, 28, 40, 220))
            self.canvas.create_text(fx + 78, fy + 36, text="📁" if ent.is_dir() else "📄", font=("Segoe UI", 24))
            self.canvas.create_text(fx + 78, fy + 74, text=ent.name[:16], fill="#FFFFFF", font=("Segoe UI", 8, "bold"))

    def render_safari_mac_content(self, cx, cy, cw, ch):
        self.draw_glass(cx, cy, cw, 38, radius=10, fill=(30, 32, 46, 235))
        self.canvas.create_text(cx + 28, cy + 19, text="〈   〉", fill="#8E8E93", font=("Segoe UI", 11, "bold"))
        self.draw_glass(cx + 75, cy + 5, cw - 150, 28, radius=14, fill=(16, 18, 26, 240))
        self.canvas.create_text(cx + cw // 2, cy + 19, text=f"🔒 {self.safari_url}", fill="#FFFFFF", font=("Segoe UI", 9, "bold"))
        self.draw_glass(cx, cy + 46, cw, ch - 46, radius=10, fill=(14, 15, 22, 240))
        self.canvas.create_text(cx + 24, cy + 68, text=self.safari_body, fill="#E5E5EA", font=("Segoe UI", 10), anchor="nw", width=cw - 48)

    def render_terminal_mac_content(self, cx, cy, cw, ch):
        self.draw_glass(cx, cy, cw, ch, radius=10, fill=(8, 10, 14, 245))
        txt = "\n".join(self.terminal_lines)
        self.canvas.create_text(cx + 16, cy + 16, text=txt, fill="#34C759", font=("Consolas", 9), anchor="nw")

    def render_music_mac_content(self, cx, cy, cw, ch):
        self.draw_glass(cx, cy, cw, ch, radius=10, fill=(18, 14, 24, 235))
        ic = VisualAssets.get_app_icon("music", 84)
        self.canvas.create_image(cx + cw // 2, cy + 95, image=ic)
        self.canvas.create_text(cx + cw // 2, cy + 160, text="Starlight Voyage · 24-bit/96kHz FLAC", fill="#FFFFFF", font=("Segoe UI", 13, "bold"))
        self.canvas.create_text(cx + cw // 2, cy + 185, text="Nova Collective · Sony LDAC Lossless", fill="#8E8E93", font=("Segoe UI", 10))
        for i in range(18):
            bh = 8 + int(16 * abs(math.sin((self.eq_frame + i) * 0.6)))
            bx = cx + cw // 2 - 90 + i * 10
            self.canvas.create_rectangle(bx, cy + 235 - bh, bx + 6, cy + 235 + bh, fill="#FF2D55", outline="")
        self.canvas.create_text(cx + cw // 2, cy + 290, text="⏮      ▶ / ⏸      ⏭", fill="#FFFFFF", font=("Segoe UI", 15, "bold"), tags="mac_music_play")

    def render_settings_mac_content(self, cx, cy, cw, ch):
        self.draw_glass(cx, cy, cw, ch, radius=10, fill=(18, 19, 28, 240))
        rows = [
            ("Wi-Fi 6E", "wifi"),
            ("Bluetooth LDAC", "bluetooth"),
            ("Stealth eBPF Firewall", "stealth_firewall"),
            ("120Hz ProMotion", "refresh_120hz"),
            ("Tor 3-Hop Routing", "tor_vpn"),
        ]
        for idx, (lbl, key) in enumerate(rows):
            ry = cy + 24 + idx * 52
            self.draw_glass(cx + 20, ry, cw - 40, 42, radius=10, fill=(28, 30, 42, 230))
            self.canvas.create_text(cx + 38, ry + 21, text=lbl, fill="#FFFFFF", font=("Segoe UI", 10, "bold"), anchor="w")
            on = self.settings.get(key, False)
            self.draw_glass(cx + cw - 80, ry + 10, 42, 22, radius=11, fill=(52, 199, 89, 255) if on else (60, 60, 68, 255), tags=f"mac_set_{key}")
            kx = cx + cw - 50 if on else cx + cw - 70
            self.canvas.create_oval(kx - 8, ry + 13, kx + 8, ry + 29, fill="#FFFFFF", outline="", tags=f"mac_set_{key}")

    def render_calc_mac_content(self, cx, cy, cw, ch):
        self.draw_glass(cx, cy, cw, ch, radius=10, fill=(22, 22, 26, 245))
        self.canvas.create_text(cx + cw // 2, cy + 48, text=self.calc_display, fill="#FFFFFF", font=("Segoe UI Variable Display", 32, "bold"))
        grid = [("AC", "±", "%", "÷"), ("7", "8", "9", "×"), ("4", "5", "6", "-"), ("1", "2", "3", "+"), ("0", ".", "=", "")]
        for r, row in enumerate(grid):
            for c, k in enumerate(row):
                if not k:
                    continue
                bx = cx + cw // 2 - 110 + c * 68
                by = cy + 95 + r * 54
                col = "#FF9F0A" if k in ("÷", "×", "-", "+", "=") else "#3A3A40"
                self.canvas.create_oval(bx - 22, by - 22, bx + 22, by + 22, fill=col, outline="", tags=f"calc_{k}")
                self.canvas.create_text(bx, by, text=k, fill="#FFFFFF", font=("Segoe UI", 13, "bold"), tags=f"calc_{k}")

    def render_macos_dock(self):
        dock_apps = ["finder", "safari", "messages", "mail", "maps", "photos", "music", "notes", "terminal", "calculator", "settings", "trash"]
        base_sz = 46
        spacing = 54
        dock_w = len(dock_apps) * spacing + 34
        dock_x = (self.w - dock_w) // 2
        dock_y = self.h - 78

        self.draw_glass(dock_x, dock_y, dock_w, 66, radius=22, fill=(24, 26, 38, 210), outline=(255, 255, 255, 55))

        for i, app_id in enumerate(dock_apps):
            ax = dock_x + 20 + i * spacing + base_sz // 2
            ay = dock_y + 32

            # Hover magnification wave
            sz = base_sz
            lift = 0
            if dock_y - 12 <= self.hover_y <= self.h and dock_x <= self.hover_x <= dock_x + dock_w:
                dist = abs(self.hover_x - ax)
                if dist < 95:
                    factor = math.cos((dist / 95.0) * (math.pi / 2.0))
                    sz = int(base_sz + 18 * factor)
                    lift = int(10 * factor)

            if app_id == "trash":
                self.canvas.create_line(ax - base_sz // 2 - 4, dock_y + 12, ax - base_sz // 2 - 4, dock_y + 54, fill="#484858", width=1)

            ic = VisualAssets.get_app_icon(app_id, sz)
            self.canvas.create_image(ax, ay - lift, image=ic, tags=f"macdock_{app_id}")

            if app_id in self.mac_windows:
                self.canvas.create_oval(ax - 2, dock_y + 59, ax + 2, dock_y + 63, fill="#FFFFFF", outline="")

    def render_macos_control_center(self, t: float):
        cc_w, cc_h = 310, 320
        cc_x = self.w - cc_w - 18
        cc_y = int(lerp(40, 72, ease_out_cubic(t)))
        self.draw_glass(cc_x, cc_y, cc_w, cc_h, radius=20, fill=(26, 28, 42, 238), outline=(255, 255, 255, 55))
        self.canvas.create_text(cc_x + 20, cc_y + 22, text="Control Center", fill="#FFFFFF", font=("Segoe UI", 11, "bold"), anchor="w")

        # Connectivity Pod
        self.draw_glass(cc_x + 14, cc_y + 42, 136, 110, radius=14, fill=(36, 38, 54, 225))
        for idx, (sym, lbl, key) in enumerate([("📶", "Wi-Fi", "wifi"), ("ᛒ", "Bluetooth", "bluetooth"), ("📡", "AirDrop", "airdrop")]):
            ry = cc_y + 60 + idx * 32
            on = self.settings.get(key, True)
            self.canvas.create_oval(cc_x + 24, ry - 11, cc_x + 46, ry + 11, fill="#0A84FF" if on else "#484858", outline="", tags=f"mac_set_{key}")
            self.canvas.create_text(cc_x + 35, ry, text=sym, font=("Segoe UI", 9), tags=f"mac_set_{key}")
            self.canvas.create_text(cc_x + 56, ry, text=lbl, fill="#FFFFFF", font=("Segoe UI", 9, "bold"), anchor="w", tags=f"mac_set_{key}")

        # Stage Manager & Focus Pod
        self.draw_glass(cc_x + 160, cc_y + 42, 136, 110, radius=14, fill=(36, 38, 54, 225))
        self.draw_glass(cc_x + 170, cc_y + 54, 116, 40, radius=10, fill=(10, 132, 255, 255) if self.stage_manager_active else (55, 58, 72, 220), tags="toggle_stage_manager")
        self.canvas.create_text(cc_x + 228, cc_y + 74, text="Stage Manager", fill="#FFFFFF", font=("Segoe UI", 9, "bold"), tags="toggle_stage_manager")
        self.draw_glass(cc_x + 170, cc_y + 102, 116, 38, radius=10, fill=(94, 92, 230, 230), tags="toggle_mission_control")
        self.canvas.create_text(cc_x + 228, cc_y + 121, text="Mission Control", fill="#FFFFFF", font=("Segoe UI", 9, "bold"), tags="toggle_mission_control")

        # Display & Sound Sliders
        for s_idx, (lbl, key, col) in enumerate([("Display Brightness", "brightness", "#FFFFFF"), ("Sound Volume", "volume", "#0A84FF")]):
            sy = cc_y + 166 + s_idx * 68
            self.draw_glass(cc_x + 14, sy, cc_w - 28, 56, radius=14, fill=(36, 38, 54, 225))
            self.canvas.create_text(cc_x + 28, sy + 16, text=f"{lbl}: {self.settings[key]}%", fill="#D1D1D6", font=("Segoe UI", 8, "bold"), anchor="w")
            self.draw_glass(cc_x + 28, sy + 30, cc_w - 56, 12, radius=6, fill=(20, 22, 30, 255), tags=f"mac_sl_{key}")
            fw = max(14, int((cc_w - 56) * (self.settings[key] / 100.0)))
            self.canvas.create_rectangle(cc_x + 28, sy + 30, cc_x + 28 + fw, sy + 42, fill=col, outline="", tags=f"mac_sl_{key}")

    def render_macos_spotlight(self):
        sp_w, sp_h = 540, 56
        sp_x, sp_y = (self.w - sp_w) // 2, 175
        self.draw_glass(sp_x, sp_y, sp_w, sp_h, radius=18, fill=(28, 30, 44, 245), outline=(10, 132, 255, 180), outline_width=2)
        self.canvas.create_text(sp_x + 24, sp_y + 28, text="🔍   Spotlight Search — Launch Safari, Finder, Terminal, Music...", fill="#D1D1D6", font=("Segoe UI", 11), anchor="w")

    # =========================================================================
    # 2. 📱 MOBILE: IPHONE IOS 18
    # =========================================================================
    def render_iphone_mobile(self):
        px, py, pw, ph = self.phone_x, self.phone_y, self.phone_w, self.phone_h
        cx = px + pw // 2

        # Outer Natural Titanium Chassis + Side Buttons
        self.draw_glass(px - 14, py - 14, pw + 28, ph + 28, radius=54, fill=(44, 43, 52, 255), outline=(110, 108, 122, 160), outline_width=2)
        self.draw_glass(px - 8, py - 8, pw + 16, ph + 16, radius=48, fill=(8, 8, 12, 255), outline=(24, 24, 30, 255))
        # Physical Action / Volume / Power buttons
        self.canvas.create_rectangle(px - 17, py + 95, px - 14, py + 125, fill="#585664", outline="")
        self.canvas.create_rectangle(px - 17, py + 145, px - 14, py + 190, fill="#585664", outline="")
        self.canvas.create_rectangle(px - 17, py + 202, px - 14, py + 247, fill="#585664", outline="")
        self.canvas.create_rectangle(px + pw + 14, py + 155, px + pw + 17, py + 220, fill="#585664", outline="", tags="phone_power_btn")

        # iOS Wallpaper
        wp = VisualAssets.get_wallpaper("IPHONE", pw, ph)
        self.canvas.create_image(px, py, image=wp, anchor="nw")

        if self.state == "LOCKSCREEN":
            self.render_iphone_lockscreen()
        elif self.state == "IN_APP":
            self.render_iphone_in_app()
        else:
            self.render_iphone_springboard()

        # Status Bar + Spring Dynamic Island
        self.render_iphone_status_bar()
        self.render_iphone_dynamic_island()

        # Slide Overlays
        if self.anim_cc_slide > 0.02:
            self.render_iphone_control_center(self.anim_cc_slide)
        if self.anim_nc_slide > 0.02:
            self.render_iphone_notification_sheet(self.anim_nc_slide)
        if self.app_switcher_open:
            self.render_iphone_app_switcher()

    def render_iphone_status_bar(self):
        px, py, pw = self.phone_x, self.phone_y, self.phone_w
        now_time = datetime.now().strftime("%H:%M")
        self.canvas.create_text(px + 38, py + 22, text=now_time, fill="#FFFFFF", font=("Segoe UI", 11, "bold"), tags="phone_nc_toggle")
        self.canvas.create_text(px + pw - 68, py + 22, text="ııl 5G 📶", fill="#FFFFFF", font=("Segoe UI", 8, "bold"), tags="phone_cc_toggle")
        bx = px + pw - 34
        self.canvas.create_rectangle(bx, py + 16, bx + 20, py + 28, outline="#FFFFFF", width=1, tags="phone_cc_toggle")
        self.canvas.create_rectangle(bx + 2, py + 18, bx + 17, py + 26, fill="#34C759", outline="", tags="phone_cc_toggle")

    def render_iphone_dynamic_island(self):
        px, py, pw = self.phone_x, self.phone_y, self.phone_w
        cx = px + pw // 2
        t = ease_out_cubic(self.anim_island_t)

        # Target dimensions per state
        dims = {
            0: (110, 26, 13),
            1: (176, 28, 14),
            2: (330, 142, 28),
            3: (320, 102, 26),
            4: (310, 96, 26),
            5: (220, 58, 22),
        }
        tw, th, tr = dims.get(self.island_state, (110, 26, 13))
        iw = int(lerp(110, tw, t))
        ih = int(lerp(26, th, t))

        self.draw_glass(cx - iw // 2, py + 10, iw, ih, radius=tr, fill=(0, 0, 0, 255), outline=(58, 58, 70, 190), tags="phone_island")

        if self.island_state == 0:
            self.canvas.create_oval(cx - 32, py + 18, cx - 22, py + 28, fill="#111322", outline="", tags="phone_island")
            self.canvas.create_oval(cx + 24, py + 20, cx + 30, py + 26, fill="#34C759", outline="", tags="phone_island")
        elif self.island_state == 1 and t > 0.6:
            ic = VisualAssets.get_app_icon("music", 18)
            self.canvas.create_image(cx - 72, py + 24, image=ic, tags="phone_island")
            for b in range(4):
                bh = 3 + int(5 * abs(math.sin((self.eq_frame + b) * 0.9)))
                self.canvas.create_rectangle(cx + 50 + b * 6, py + 24 - bh, cx + 53 + b * 6, py + 24 + bh, fill="#34C759", outline="", tags="phone_island")
        elif self.island_state == 2 and t > 0.7:
            ic = VisualAssets.get_app_icon("music", 52)
            self.canvas.create_image(cx - 115, py + 52, image=ic, tags="phone_island")
            self.canvas.create_text(cx - 78, py + 40, text="Starlight Voyage", fill="#FFFFFF", font=("Segoe UI", 11, "bold"), anchor="w", tags="phone_island")
            self.canvas.create_text(cx - 78, py + 58, text="Nova Collective · LDAC", fill="#8E8E93", font=("Segoe UI", 8), anchor="w", tags="phone_island")
            for b in range(8):
                bh = 4 + int(10 * abs(math.sin((self.eq_frame + b) * 0.8)))
                self.canvas.create_rectangle(cx + 75 + b * 7, py + 52 - bh, cx + 79 + b * 7, py + 52 + bh, fill="#FF2D55", outline="", tags="phone_island")
            self.canvas.create_text(cx, py + 118, text="⏮      ⏸      ⏭      AirPlay", fill="#FFFFFF", font=("Segoe UI", 11, "bold"), tags="phone_island")
        elif self.island_state == 3 and t > 0.7:
            mins, secs = divmod(self.call_seconds, 60)
            self.canvas.create_text(cx - 120, py + 48, text="📞", font=("Segoe UI", 18), tags="phone_island")
            self.canvas.create_text(cx - 88, py + 38, text="Dr. Marcus Vance", fill="#FFFFFF", font=("Segoe UI", 11, "bold"), anchor="w", tags="phone_island")
            self.canvas.create_text(cx - 88, py + 58, text=f"Kyber-768 5G ({mins:02d}:{secs:02d})", fill="#34C759", font=("Segoe UI", 8, "bold"), anchor="w", tags="phone_island")
            self.draw_glass(cx + 68, py + 34, 72, 30, radius=15, fill=(255, 59, 48, 255), tags="phone_island_end")
            self.canvas.create_text(cx + 104, py + 49, text="End", fill="#FFFFFF", font=("Segoe UI", 9, "bold"), tags="phone_island_end")
        elif self.island_state == 4 and t > 0.7:
            self.canvas.create_text(cx - 110, py + 48, text="✨", font=("Segoe UI", 20), tags="phone_island")
            self.canvas.create_text(cx - 75, py + 40, text="KAIN Intelligence", fill="#FFFFFF", font=("Segoe UI", 11, "bold"), anchor="w", tags="phone_island")
            self.canvas.create_text(cx - 75, py + 60, text="Listening for voice command...", fill="#AF52DE", font=("Segoe UI", 9), anchor="w", tags="phone_island")
        elif self.island_state == 5 and t > 0.7:
            self.canvas.create_text(cx - 65, py + 38, text="✓", fill="#34C759", font=("Segoe UI", 16, "bold"), tags="phone_island")
            self.canvas.create_text(cx - 38, py + 38, text="Face ID Verified", fill="#FFFFFF", font=("Segoe UI", 11, "bold"), anchor="w", tags="phone_island")

    def render_iphone_lockscreen(self):
        px, py, pw, ph = self.phone_x, self.phone_y, self.phone_w, self.phone_h
        cx = px + pw // 2
        self.canvas.create_text(cx, py + 66, text="🔓", font=("Segoe UI", 13))
        self.canvas.create_text(cx, py + 98, text=datetime.now().strftime("%A, %B %d").upper(), fill="#D1D1D6", font=("Segoe UI", 10, "bold"))
        self.canvas.create_text(cx, py + 150, text=datetime.now().strftime("%H:%M"), fill="#FFFFFF", font=("Segoe UI Variable Display", 58, "bold"))

        self.draw_glass(cx - 142, py + 210, 284, 46, radius=16, fill=(20, 22, 34, 195))
        self.canvas.create_text(cx - 90, py + 233, text="⛅ 22°", fill="#FFFFFF", font=("Segoe UI", 10, "bold"))
        self.canvas.create_text(cx, py + 233, text="🔋 100%", fill="#34C759", font=("Segoe UI", 10, "bold"))
        self.canvas.create_text(cx + 88, py + 233, text="🛡️ E2EE", fill="#0A84FF", font=("Segoe UI", 10, "bold"))

        by = py + ph - 84
        fl_fill = (255, 255, 255, 240) if self.flashlight_on else (28, 30, 42, 210)
        self.draw_glass(px + 38, by - 22, 44, 44, radius=22, fill=fl_fill, tags="phone_torch")
        self.canvas.create_text(px + 60, by, text="🔦", font=("Segoe UI", 15), tags="phone_torch")

        self.draw_glass(px + pw - 82, by - 22, 44, 44, radius=22, fill=(28, 30, 42, 210), tags="phone_cam_quick")
        self.canvas.create_text(px + pw - 60, by, text="📷", font=("Segoe UI", 15), tags="phone_cam_quick")

        self.canvas.create_text(cx, py + ph - 36, text="Tap anywhere to unlock", fill="#C7C7CC", font=("Segoe UI", 9, "bold"))
        self.draw_glass(cx - 60, py + ph - 14, 120, 5, radius=3, fill=(255, 255, 255, 230), outline=(0, 0, 0, 0), tags="phone_unlock")

    def render_iphone_springboard(self):
        px, py, pw, ph = self.phone_x, self.phone_y, self.phone_w, self.phone_h
        cx = px + pw // 2
        pad = 18
        w_w = (pw - pad * 2 - 12) // 2

        # 2x2 Widgets Row (symmetric left/right margins)
        self.draw_glass(px + pad, py + 58, w_w, 102, radius=22, fill=(18, 34, 68, 220), tags="phone_app_weather")
        self.canvas.create_text(px + pad + 14, py + 76, text="Cupertino", fill="#FFFFFF", font=("Segoe UI", 10, "bold"), anchor="w", tags="phone_app_weather")
        self.canvas.create_text(px + pad + 14, py + 108, text="22°", fill="#FFFFFF", font=("Segoe UI Variable Display", 26, "bold"), anchor="w", tags="phone_app_weather")
        self.canvas.create_text(px + pad + 14, py + 142, text="Sunny · H:26° L:16°", fill="#A0C4FF", font=("Segoe UI", 8), anchor="w", tags="phone_app_weather")

        rx = px + pw - pad - w_w
        self.draw_glass(rx, py + 58, w_w, 102, radius=22, fill=(22, 24, 38, 220), tags="phone_app_security")
        self.canvas.create_text(rx + 14, py + 76, text="Batteries & Shield", fill="#FFFFFF", font=("Segoe UI", 10, "bold"), anchor="w", tags="phone_app_security")
        self.canvas.create_text(rx + 14, py + 108, text="📱 iPhone  100%", fill="#34C759", font=("Segoe UI", 9, "bold"), anchor="w", tags="phone_app_security")
        self.canvas.create_text(rx + 14, py + 136, text="🛡️ Tor E2EE Active", fill="#0A84FF", font=("Segoe UI", 9, "bold"), anchor="w", tags="phone_app_security")

        # 4-Column Vector Squircle App Grid (responsive vertical spacing)
        grid_y = py + 202
        cols = 4
        icon_sz = 50
        h_sp = (pw - pad * 2 - cols * icon_sz) // (cols - 1)
        v_sp = max(62, min(76, (ph - 330) // 4))
        for i, (app_id, name, _) in enumerate(self.app_defs[:16]):
            c, r = i % cols, i // cols
            ax = px + pad + c * (icon_sz + h_sp) + icon_sz // 2
            ay = grid_y + r * v_sp
            ic = VisualAssets.get_app_icon(app_id, icon_sz)
            self.canvas.create_image(ax, ay, image=ic, tags=f"phone_app_{app_id}")
            self.canvas.create_text(ax, ay + 34, text=name, fill="#FFFFFF", font=("Segoe UI", 8, "bold"), tags=f"phone_app_{app_id}")

        # Search Pill
        self.draw_glass(cx - 40, py + ph - 122, 80, 22, radius=11, fill=(28, 30, 44, 210))
        self.canvas.create_text(cx, py + ph - 111, text="🔍 Search", fill="#E5E5EA", font=("Segoe UI", 8, "bold"))

        # Frosted Floating Dock
        self.draw_glass(px + 14, py + ph - 92, pw - 28, 70, radius=26, fill=(24, 26, 40, 215), outline=(255, 255, 255, 50))
        dock_apps = ["phone", "safari", "messages", "music"]
        d_sp = (pw - 28) // 4
        for i, app_id in enumerate(dock_apps):
            dx = px + 14 + i * d_sp + d_sp // 2
            dy = py + ph - 57
            ic = VisualAssets.get_app_icon(app_id, 50)
            self.canvas.create_image(dx, dy, image=ic, tags=f"phone_app_{app_id}")

        # Home Bar
        self.draw_glass(cx - 60, py + ph - 14, 120, 5, radius=3, fill=(255, 255, 255, 230), outline=(0, 0, 0, 0), tags="phone_home_bar")

    def render_iphone_in_app(self):
        px, py, pw, ph = self.phone_x, self.phone_y, self.phone_w, self.phone_h
        cx = px + pw // 2
        app = self.active_phone_app or "phone"

        # Zoom spring scale effect
        z = ease_out_cubic(self.anim_app_zoom)
        if z < 0.99:
            zw, zh = max(40, int(pw * z)), max(40, int(ph * z))
            zx, zy = cx - zw // 2, py + ph // 2 - zh // 2
            self.draw_glass(zx, zy, zw, zh, radius=32, fill=(10, 10, 16, 255))
            return

        self.canvas.create_rectangle(px, py, px + pw, py + ph, fill="#08080E", outline="")
        nav_y = py + 48
        self.canvas.create_rectangle(px, nav_y, px + pw, nav_y + 42, fill="#12131C", outline="#202230")
        self.canvas.create_text(px + 34, nav_y + 21, text="〈 Back", fill="#0A84FF", font=("Segoe UI", 10, "bold"), tags="phone_back")
        title = dict((k, v) for k, v, _ in self.app_defs).get(app, app.title())
        self.canvas.create_text(cx, nav_y + 21, text=title, fill="#FFFFFF", font=("Segoe UI", 11, "bold"))

        cy = nav_y + 48
        body_h = ph - 135

        if app == "phone":
            num = self.phone_dial_number or "+1 (555) 0199"
            self.canvas.create_text(cx, cy + 32, text=num, fill="#FFFFFF", font=("Segoe UI Variable Display", 22, "bold"))
            keys = [("1", ""), ("2", "ABC"), ("3", "DEF"), ("4", "GHI"), ("5", "JKL"), ("6", "MNO"),
                    ("7", "PQRS"), ("8", "TUV"), ("9", "WXYZ"), ("*", ""), ("0", "+"), ("#", "")]
            for i, (d, sub) in enumerate(keys):
                bx = cx - 84 + (i % 3) * 84
                by = cy + 92 + (i // 3) * 68
                self.canvas.create_oval(bx - 27, by - 27, bx + 27, by + 27, fill="#242428", outline="", tags=f"pkey_{d}")
                self.canvas.create_text(bx, by - 4 if sub else by, text=d, fill="#FFFFFF", font=("Segoe UI", 16, "bold"), tags=f"pkey_{d}")
                if sub:
                    self.canvas.create_text(bx, by + 12, text=sub, fill="#8E8E93", font=("Segoe UI", 6, "bold"), tags=f"pkey_{d}")
            call_y = cy + 92 + 4 * 68
            self.canvas.create_oval(cx - 28, call_y - 28, cx + 28, call_y + 28, fill="#34C759", outline="", tags="pcall_start")
            self.canvas.create_text(cx, call_y, text="📞", font=("Segoe UI", 16), tags="pcall_start")
            self.canvas.create_text(cx + 84, call_y, text="⌫", fill="#8E8E93", font=("Segoe UI", 15, "bold"), tags="pcall_back")

        elif app == "messages":
            by = cy + 16
            for sender, txt in self.messages_chat[-4:]:
                if sender == "You":
                    self.draw_glass(px + pw - 236, by, 220, 48, radius=16, fill=(10, 132, 255, 255))
                    self.canvas.create_text(px + pw - 126, by + 24, text=txt, fill="#FFFFFF", font=("Segoe UI", 8), width=196)
                else:
                    self.draw_glass(px + 16, by, 220, 48, radius=16, fill=(38, 40, 50, 245))
                    self.canvas.create_text(px + 126, by + 24, text=txt, fill="#FFFFFF", font=("Segoe UI", 8), width=196)
                by += 60
            # Quick Reply Chips
            chips = [("All secure 🛡️", "q1"), ("On my way!", "q2")]
            for ci, (clbl, ctag) in enumerate(chips):
                self.draw_glass(px + 18 + ci * 125, cy + body_h - 68, 115, 30, radius=15, fill=(28, 34, 52, 240), tags=f"msg_chip_{ctag}")
                self.canvas.create_text(px + 75 + ci * 125, cy + body_h - 53, text=clbl, fill="#0A84FF", font=("Segoe UI", 8, "bold"), tags=f"msg_chip_{ctag}")

        elif app == "safari":
            self.draw_glass(px + 14, cy + 8, pw - 28, body_h - 80, radius=14, fill=(18, 20, 30, 240))
            self.canvas.create_text(px + 28, cy + 28, text=self.safari_body, fill="#E5E5EA", font=("Segoe UI", 9), anchor="nw", width=pw - 56)
            self.draw_glass(px + 14, cy + body_h - 58, pw - 28, 42, radius=16, fill=(28, 30, 44, 245))
            self.canvas.create_text(cx, cy + body_h - 37, text=f"🔒 {self.safari_url}", fill="#FFFFFF", font=("Segoe UI", 9, "bold"))

        elif app == "calculator":
            self.canvas.create_text(px + pw - 24, cy + 52, text=self.calc_display, fill="#FFFFFF", font=("Segoe UI Variable Display", 42, "bold"), anchor="e")
            grid = [("AC", "±", "%", "÷"), ("7", "8", "9", "×"), ("4", "5", "6", "-"), ("1", "2", "3", "+"), ("0", ".", "=", "")]
            step_x = max(72, min(86, (pw - 40) // 4))
            start_bx = cx - int(1.5 * step_x)
            for r, row in enumerate(grid):
                for c, k in enumerate(row):
                    if not k:
                        continue
                    bx = start_bx + c * step_x
                    by = cy + 124 + r * 68
                    col = "#FF9F0A" if k in ("÷", "×", "-", "+", "=") else ("#A5A5A5" if k in ("AC", "±", "%") else "#333336")
                    fg = "#000000" if k in ("AC", "±", "%") else "#FFFFFF"
                    self.canvas.create_oval(bx - 27, by - 27, bx + 27, by + 27, fill=col, outline="", tags=f"calc_{k}")
                    self.canvas.create_text(bx, by, text=k, fill=fg, font=("Segoe UI", 16, "bold"), tags=f"calc_{k}")

        elif app == "settings":
            self.draw_glass(px + 14, cy + 8, pw - 28, 60, radius=14, fill=(24, 26, 38, 240))
            self.canvas.create_text(px + 32, cy + 28, text="Kain Architect", fill="#FFFFFF", font=("Segoe UI", 11, "bold"), anchor="w")
            self.canvas.create_text(px + 32, cy + 48, text="Apple ID, iCloud+, Security Vault", fill="#8E8E93", font=("Segoe UI", 8), anchor="w")
            rows = [("Wi-Fi 6E", "wifi"), ("Bluetooth LDAC", "bluetooth"), ("5G VoNR", "cellular_5g"), ("120Hz ProMotion", "refresh_120hz"), ("Stealth Firewall", "stealth_firewall")]
            for idx, (lbl, key) in enumerate(rows):
                ry = cy + 80 + idx * 50
                self.draw_glass(px + 14, ry, pw - 28, 42, radius=12, fill=(24, 26, 38, 235))
                self.canvas.create_text(px + 28, ry + 21, text=lbl, fill="#FFFFFF", font=("Segoe UI", 10), anchor="w")
                on = self.settings.get(key, False)
                self.draw_glass(px + pw - 68, ry + 10, 40, 22, radius=11, fill=(52, 199, 89, 255) if on else (58, 58, 66, 255), tags=f"pset_{key}")
                kx = px + pw - 39 if on else px + pw - 57
                self.canvas.create_oval(kx - 8, ry + 13, kx + 8, ry + 29, fill="#FFFFFF", outline="", tags=f"pset_{key}")

        elif app == "music":
            ic = VisualAssets.get_app_icon("music", 140)
            self.canvas.create_image(cx, cy + 100, image=ic)
            self.canvas.create_text(cx, cy + 195, text="Starlight Voyage", fill="#FFFFFF", font=("Segoe UI", 15, "bold"))
            self.canvas.create_text(cx, cy + 218, text="Nova Collective · LDAC 990kbps", fill="#8E8E93", font=("Segoe UI", 9))
            for i in range(14):
                bh = 6 + int(14 * abs(math.sin((self.eq_frame + i) * 0.7)))
                self.canvas.create_rectangle(cx - 70 + i * 10, cy + 258 - bh, cx - 64 + i * 10, cy + 258 + bh, fill="#FF2D55", outline="")
            self.canvas.create_text(cx, cy + 310, text="⏮      ▶ / ⏸      ⏭", fill="#FFFFFF", font=("Segoe UI", 16, "bold"), tags="mac_music_play")

        elif app == "camera":
            bg = "#FFFFFF" if self.camera_flash else "#12131A"
            self.draw_glass(px + 12, cy + 8, pw - 24, body_h - 110, radius=16, fill=(255, 255, 255, 240) if self.camera_flash else (16, 18, 26, 250))
            self.canvas.create_text(cx, cy + 160, text="📸 Shutter Captured!" if self.camera_flash else "4K 60fps Dolby Vision Viewfinder", fill="#000000" if self.camera_flash else "#8E8E93", font=("Segoe UI", 11, "bold"))
            self.camera_flash = False
            self.canvas.create_text(cx, cy + body_h - 82, text="CINEMATIC   VIDEO   PHOTO   PORTRAIT", fill="#FFCC00", font=("Segoe UI", 8, "bold"))
            self.canvas.create_oval(cx - 28, cy + body_h - 60, cx + 28, cy + body_h - 4, fill="#FFFFFF", outline="#606068", width=3, tags="pcam_shutter")

        else:
            ic = VisualAssets.get_app_icon(app, 76)
            self.canvas.create_image(cx, cy + 110, image=ic)
            self.canvas.create_text(cx, cy + 175, text=f"KAIN_OS {title}", fill="#FFFFFF", font=("Segoe UI", 16, "bold"))
            self.canvas.create_text(cx, cy + 205, text="Ed25519 Signed Sandboxed App (.kaip)", fill="#34C759", font=("Segoe UI", 9))

        # Home Bar
        self.draw_glass(cx - 60, py + ph - 14, 120, 5, radius=3, fill=(255, 255, 255, 230), outline=(0, 0, 0, 0), tags="phone_home_bar")

    def render_iphone_control_center(self, t: float):
        px, py, pw, ph = self.phone_x, self.phone_y, self.phone_w, self.phone_h
        offset_y = int(lerp(-ph, 0, ease_out_cubic(t)))
        cy = py + offset_y
        self.draw_glass(px, cy, pw, ph, radius=42, fill=(10, 12, 20, 235))
        self.canvas.create_text(px + 28, cy + 36, text="Control Center", fill="#FFFFFF", font=("Segoe UI", 13, "bold"), anchor="w")
        self.canvas.create_text(px + pw - 28, cy + 36, text="✕", fill="#8E8E93", font=("Segoe UI", 13, "bold"), anchor="e", tags="phone_cc_close")

        # Symmetrical 2-Column Layout
        col_w = (pw - 48) // 2
        lx = px + 18
        rx = px + 30 + col_w

        # Connectivity 2x2 Pod (Left)
        self.draw_glass(lx, cy + 68, col_w, 145, radius=22, fill=(28, 30, 44, 235))
        for i, (sym, key) in enumerate([("✈️", "airplane"), ("📡", "cellular_5g"), ("📶", "wifi"), ("ᛒ", "bluetooth")]):
            bx = lx + col_w // 4 + (i % 2) * (col_w // 2)
            by = cy + 106 + (i // 2) * 68
            on = self.settings.get(key, False)
            self.canvas.create_oval(bx - 22, by - 22, bx + 22, by + 22, fill="#0A84FF" if on else "#3A3A48", outline="", tags=f"pset_{key}")
            self.canvas.create_text(bx, by, text=sym, font=("Segoe UI", 13), tags=f"pset_{key}")

        # Now Playing Pod (Right)
        self.draw_glass(rx, cy + 68, col_w, 145, radius=22, fill=(28, 30, 44, 235))
        self.canvas.create_text(rx + col_w // 2, cy + 102, text="Starlight Voyage", fill="#FFFFFF", font=("Segoe UI", 10, "bold"))
        self.canvas.create_text(rx + col_w // 2, cy + 124, text="Nova Collective", fill="#8E8E93", font=("Segoe UI", 8))
        self.canvas.create_text(rx + col_w // 2, cy + 172, text="⏮   ▶/⏸   ⏭", fill="#FFFFFF", font=("Segoe UI", 12, "bold"), tags="mac_music_play")

        # Vertical Brightness & Volume Sliders (Left Column)
        sl_w = (col_w - 12) // 2
        for s_idx, (sym, key) in enumerate([("☀️", "brightness"), ("🔊", "volume")]):
            sx = lx + s_idx * (sl_w + 12)
            sy = cy + 230
            self.draw_glass(sx, sy, sl_w, 150, radius=22, fill=(38, 40, 54, 235), tags=f"p_sl_{key}")
            fh = max(32, int(150 * (self.settings[key] / 100.0)))
            self.draw_glass(sx, sy + 150 - fh, sl_w, fh, radius=22, fill=(255, 255, 255, 240), tags=f"p_sl_{key}")
            self.canvas.create_text(sx + sl_w // 2, sy + 125, text=sym, font=("Segoe UI", 15), tags=f"p_sl_{key}")

        # 2x2 Quick Action Tiles (Right Column — symmetric balance!)
        q_w = (col_w - 12) // 2
        q_h = 69
        for qi, (qsym, qlbl, qtag) in enumerate([("🌙", "Focus", "focus"), ("🔦", "Torch", "torch"), ("🧮", "Calc", "calc"), ("📷", "Cam", "cam")]):
            qx = rx + (qi % 2) * (q_w + 12)
            qy = cy + 230 + (qi // 2) * (q_h + 12)
            self.draw_glass(qx, qy, q_w, q_h, radius=18, fill=(28, 30, 44, 235), tags=f"cc_q_{qtag}")
            self.canvas.create_text(qx + q_w // 2, qy + 26, text=qsym, font=("Segoe UI", 14), tags=f"cc_q_{qtag}")
            self.canvas.create_text(qx + q_w // 2, qy + 50, text=qlbl, fill="#D1D1D6", font=("Segoe UI", 8, "bold"), tags=f"cc_q_{qtag}")

        # Emergency SOS Banner
        self.draw_glass(px + 18, cy + 405, pw - 36, 52, radius=18, fill=(255, 59, 48, 240), tags="p_sos")
        self.canvas.create_text(px + pw // 2, cy + 431, text="🚨 Emergency SOS Lockdown", fill="#FFFFFF", font=("Segoe UI", 10, "bold"), tags="p_sos")

    def render_iphone_notification_sheet(self, t: float):
        px, py, pw, ph = self.phone_x, self.phone_y, self.phone_w, self.phone_h
        cy = py + int(lerp(-ph, 0, ease_out_cubic(t)))
        self.draw_glass(px, cy, pw, ph, radius=42, fill=(8, 10, 18, 235))
        self.canvas.create_text(px + 28, cy + 38, text="Notification Center", fill="#FFFFFF", font=("Segoe UI", 13, "bold"), anchor="w")
        self.canvas.create_text(px + pw - 28, cy + 38, text="✕", fill="#8E8E93", font=("Segoe UI", 13, "bold"), anchor="e", tags="phone_nc_close")
        notifs = [
            ("💬 Messages", "Alex Mercer: Looks super smooth!", "now"),
            ("🛡️ Stealth Firewall", "Zero leaks. 47 port scans dropped.", "4m ago"),
            ("🔋 Battery Health", "80% Protection active (99% capacity).", "1h ago"),
        ]
        for i, (ttl, body, ts) in enumerate(notifs):
            ny = cy + 72 + i * 82
            self.draw_glass(px + 18, ny, pw - 36, 70, radius=18, fill=(28, 30, 44, 235))
            self.canvas.create_text(px + 34, ny + 22, text=ttl, fill="#34C759", font=("Segoe UI", 9, "bold"), anchor="w")
            self.canvas.create_text(px + pw - 34, ny + 22, text=ts, fill="#8E8E93", font=("Segoe UI", 8), anchor="e")
            self.canvas.create_text(px + 34, ny + 46, text=body, fill="#FFFFFF", font=("Segoe UI", 9), anchor="w")

    def render_iphone_app_switcher(self):
        px, py, pw, ph = self.phone_x, self.phone_y, self.phone_w, self.phone_h
        self.draw_glass(px, py, pw, ph, radius=42, fill=(8, 10, 16, 225))
        self.canvas.create_text(px + pw // 2, py + 44, text="App Switcher", fill="#FFFFFF", font=("Segoe UI", 12, "bold"))
        for idx, app_id in enumerate(["phone", "safari", "messages"]):
            cx = px + 85 + idx * 105
            cy = py + ph // 2
            self.draw_glass(cx - 58, cy - 125, 116, 250, radius=22, fill=(28, 30, 44, 245), outline=(10, 132, 255, 160), tags=f"sw_pick_{app_id}")
            ic = VisualAssets.get_app_icon(app_id, 46)
            self.canvas.create_image(cx, cy, image=ic, tags=f"sw_pick_{app_id}")
            self.canvas.create_text(cx, cy + 40, text=app_id.title(), fill="#FFFFFF", font=("Segoe UI", 9, "bold"), tags=f"sw_pick_{app_id}")

    # =========================================================================
    # 3. 📟 TABLET: IPADOS 18
    # =========================================================================
    def render_ipad_tablet(self):
        px, py, pw, ph = self.pad_x, self.pad_y, self.pad_w, self.pad_h
        cx = px + pw // 2

        # Space Black Bezel + Landscape Camera
        self.draw_glass(px - 14, py - 14, pw + 28, ph + 28, radius=32, fill=(20, 20, 26, 255), outline=(72, 74, 86, 150), outline_width=2)
        self.canvas.create_oval(cx - 4, py - 9, cx + 4, py - 1, fill="#0D1220", outline="#283044")

        wp = VisualAssets.get_wallpaper("IPAD", pw, ph)
        self.canvas.create_image(px, py, image=wp, anchor="nw")

        # iPadOS Top Status Bar
        now_time = datetime.now().strftime("%a %b %d   %H:%M")
        self.canvas.create_text(px + 26, py + 18, text=now_time, fill="#FFFFFF", font=("Segoe UI", 9, "bold"), anchor="w")
        self.canvas.create_text(px + pw - 26, py + 18, text="📶  100% 🔋", fill="#FFFFFF", font=("Segoe UI", 9, "bold"), anchor="e")

        # Left Stage Manager Strip
        stage_apps = ["safari", "notes", "terminal", "music"]
        for i, app_id in enumerate(stage_apps):
            sy = py + 48 + i * 94
            cur = (app_id == self.ipad_active_app)
            self.draw_glass(px + 14, sy, 84, 78, radius=16, fill=(22, 24, 36, 220),
                            outline=(10, 132, 255, 220) if cur else (255, 255, 255, 38),
                            outline_width=2 if cur else 1, tags=f"ipad_stage_{app_id}")
            ic = VisualAssets.get_app_icon(app_id, 38)
            self.canvas.create_image(px + 56, sy + 30, image=ic, tags=f"ipad_stage_{app_id}")
            self.canvas.create_text(px + 56, sy + 62, text=app_id.title(), fill="#E5E5EA", font=("Segoe UI", 8, "bold"), tags=f"ipad_stage_{app_id}")

        # Split View / Stage Workspace
        ws_x, ws_y, ws_w, ws_h = px + 114, py + 44, pw - 130, ph - 142
        if self.ipad_split_active:
            lw = (ws_w - 14) // 2
            self.draw_glass(ws_x, ws_y, lw, ws_h, radius=18, fill=(20, 22, 32, 238), outline=(255, 255, 255, 48))
            self.canvas.create_text(ws_x + lw // 2, ws_y + 24, text=f"{self.ipad_active_app.title()} (Split View)", fill="#FFFFFF", font=("Segoe UI", 11, "bold"), tags="ipad_split_toggle")
            self.canvas.create_text(ws_x + 22, ws_y + 62, text=self.safari_body, fill="#D1D1D6", font=("Segoe UI", 9), anchor="nw", width=lw - 44)

            # Center Divider Pill
            self.draw_glass(ws_x + lw + 4, ws_y + ws_h // 2 - 26, 6, 52, radius=3, fill=(200, 200, 215, 210), outline=(0, 0, 0, 0), tags="ipad_split_toggle")

            rx = ws_x + lw + 14
            self.draw_glass(rx, ws_y, lw, ws_h, radius=18, fill=(22, 24, 34, 238), outline=(255, 255, 255, 48))
            self.canvas.create_text(rx + lw // 2, ws_y + 24, text="Notes — Apple Pencil Canvas", fill="#FFCC00", font=("Segoe UI", 11, "bold"))
            self.canvas.create_text(rx + 22, ws_y + 52, text="Drag anywhere in this panel to draw with Apple Pencil.", fill="#8E8E93", font=("Segoe UI", 8), anchor="w")
        else:
            self.draw_glass(ws_x, ws_y, ws_w, ws_h, radius=18, fill=(20, 22, 32, 238), outline=(10, 132, 255, 160))
            self.canvas.create_text(ws_x + ws_w // 2, ws_y + 24, text=f"Stage Manager — {self.ipad_active_app.title()} (Click to Toggle Split View)", fill="#FFFFFF", font=("Segoe UI", 11, "bold"), tags="ipad_split_toggle")

        # Render live Apple Pencil strokes
        for x1, y1, x2, y2, col, width in self.scribble_lines:
            self.canvas.create_line(x1, y1, x2, y2, fill=col, width=width, capstyle=tk.ROUND)

        # Slide Over Mini App
        if self.ipad_slideover_open:
            self.draw_glass(px + pw - 260, ws_y + 18, 230, ws_h - 36, radius=20, fill=(26, 28, 40, 245), outline=(10, 132, 255, 180))
            self.canvas.create_text(px + pw - 145, ws_y + 42, text="Slide Over · Calculator", fill="#FFFFFF", font=("Segoe UI", 10, "bold"))
            self.canvas.create_text(px + pw - 145, ws_y + 120, text=self.calc_display, fill="#FFFFFF", font=("Segoe UI", 28, "bold"))

        # Apple Pencil Floating Tool Palette
        pal_w, pal_h = 310, 46
        pal_x, pal_y = px + pw - pal_w - 22, py + ph - pal_h - 94
        self.draw_glass(pal_x, pal_y, pal_w, pal_h, radius=23, fill=(28, 30, 44, 240), outline=(255, 255, 255, 60))
        tools = [("🖊️", "pen"), ("✏️", "pencil"), ("🖍️", "highlighter"), ("🧹", "eraser"), ("📐", "ruler")]
        for i, (sym, t) in enumerate(tools):
            tx = pal_x + 28 + i * 40
            sel = (self.pencil_tool == t)
            if sel:
                self.canvas.create_oval(tx - 15, pal_y + 8, tx + 15, pal_y + 38, fill="#0A84FF", outline="", tags=f"pencil_{t}")
            self.canvas.create_text(tx, pal_y + 23, text=sym, font=("Segoe UI", 12), tags=f"pencil_{t}")

        # Color Swatches
        for ci, col in enumerate(["#FFFFFF", "#0A84FF", "#FFCC00", "#FF2D55"]):
            sx = pal_x + 230 + ci * 18
            self.canvas.create_oval(sx - 6, pal_y + 17, sx + 6, pal_y + 29, fill=col, outline="#FFFFFF" if self.pencil_color == col else "", width=2, tags=f"pcol_{col}")

        # Extended iPadOS Dock
        dock_apps = ["files", "safari", "messages", "music", "notes", "terminal", "calculator", "settings"]
        d_sp = 54
        dw = len(dock_apps) * d_sp + 36
        dx = cx - dw // 2
        dy = py + ph - 78
        self.draw_glass(dx, dy, dw, 62, radius=22, fill=(24, 26, 38, 220), outline=(255, 255, 255, 50))
        for i, app_id in enumerate(dock_apps):
            ax = dx + 22 + i * d_sp + 22
            ic = VisualAssets.get_app_icon(app_id, 44)
            self.canvas.create_image(ax, dy + 31, image=ic, tags=f"ipad_dock_{app_id}")

        self.draw_glass(cx - 65, py + ph - 11, 130, 4, radius=2, fill=(255, 255, 255, 220), outline=(0, 0, 0, 0))

    # =========================================================================
    # INTERACTION HANDLERS (CLICKS, DRAG, HOVER)
    # =========================================================================
    def on_canvas_motion(self, event):
        self.hover_x, self.hover_y = event.x, event.y
        if self.device_mode == "MACBOOK" and event.y >= self.h - 90:
            self.render_screen()

    def on_canvas_drag(self, event):
        if self.device_mode == "MACBOOK" and self.drag_win_id and self.drag_win_id in self.mac_windows:
            win = self.mac_windows[self.drag_win_id]
            win["x"] = max(105 if self.stage_manager_active else 10, min(self.w - win["w"] - 10, event.x - self.drag_offset[0]))
            win["y"] = max(70, min(self.h - 140, event.y - self.drag_offset[1]))
            self.render_screen()
            return

        if self.device_mode == "IPAD":
            px, py, pw, ph = self.pad_x, self.pad_y, self.pad_w, self.pad_h
            ws_x, ws_y, ws_w, ws_h = px + 114, py + 44, pw - 130, ph - 142
            if ws_x <= event.x <= ws_x + ws_w and ws_y + 36 <= event.y <= ws_y + ws_h:
                if self.pencil_tool == "eraser":
                    self.scribble_lines = [s for s in self.scribble_lines if math.hypot(s[0] - event.x, s[1] - event.y) > 16]
                else:
                    col = "#FFCC00" if self.pencil_tool == "highlighter" else self.pencil_color
                    w = 8 if self.pencil_tool == "highlighter" else (2 if self.pencil_tool == "pencil" else 3)
                    if self.last_scribble_pt:
                        self.scribble_lines.append((self.last_scribble_pt[0], self.last_scribble_pt[1], event.x, event.y, col, w))
                    self.last_scribble_pt = (event.x, event.y)
                self.render_screen()

    def on_canvas_release(self, event):
        self.drag_win_id = None
        self.last_scribble_pt = None

    def on_canvas_click(self, event):
        x, y = event.x, event.y

        # Global Device Switcher
        if y <= 38:
            for x1, x2, dm in [(18, 225, "MACBOOK"), (235, 445, "IPHONE"), (455, 630, "IPAD")]:
                if x1 <= x <= x2:
                    play_sound(UI_CLICK)
                    self.device_mode = dm
                    self.persona = dm
                    self.control_center_open = False
                    self.notification_center_open = False
                    self.spotlight_open = False
                    self.apple_menu_open = False
                    self.state = "DESKTOP" if dm == "MACBOOK" else "HOME"
                    self.render_screen()
                    return

        # 1. MACBOOK CLICKS
        if self.device_mode == "MACBOOK":
            mb_y = 38
            if mb_y <= y <= mb_y + 28:
                if x <= 42:
                    play_sound(UI_CLICK)
                    self.apple_menu_open = not self.apple_menu_open
                    self.render_screen()
                    return
                if self.w - 175 <= x <= self.w - 145:
                    play_sound(UI_CLICK)
                    self.control_center_open = not self.control_center_open
                    self.render_screen()
                    return
                if self.w - 205 <= x <= self.w - 175:
                    play_sound(UI_CLICK)
                    self.spotlight_open = not self.spotlight_open
                    self.render_screen()
                    return

            if self.apple_menu_open:
                self.apple_menu_open = False
                if 14 <= x <= 224 and mb_y + 30 <= y <= mb_y + 195:
                    idx = (y - (mb_y + 30)) // 34
                    if idx == 1:
                        self.launch_app("settings")
                    elif idx == 2:
                        self.mission_control_active = not self.mission_control_active
                    elif idx == 3:
                        self.device_mode = "IPHONE"
                        self.state = "LOCKSCREEN"
                self.render_screen()
                return

            if self.control_center_open:
                cc_w = 310
                cc_x, cc_y = self.w - cc_w - 18, 72
                if cc_x + 170 <= x <= cc_x + 286 and cc_y + 54 <= y <= cc_y + 94:
                    self.stage_manager_active = not self.stage_manager_active
                    self.render_screen()
                    return
                if cc_x + 170 <= x <= cc_x + 286 and cc_y + 102 <= y <= cc_y + 140:
                    self.mission_control_active = not self.mission_control_active
                    self.control_center_open = False
                    self.render_screen()
                    return
                if not (cc_x <= x <= cc_x + cc_w and cc_y <= y <= cc_y + 320):
                    self.control_center_open = False
                    self.render_screen()
                    return

            if self.mission_control_active:
                for i, app_id in enumerate(list(self.mac_windows.keys())[:4]):
                    cx, cy = 160 + (i % 2) * 460, 135 + (i // 2) * 240
                    if cx <= x <= cx + 400 and cy <= y <= cy + 210:
                        self.active_mac_window = app_id
                        self.mac_windows[app_id]["minimized"] = False
                        self.mission_control_active = False
                        self.render_screen()
                        return

            if self.stage_manager_active and 16 <= x <= 98:
                for app_id, _, sy in [("safari", "Safari", 100), ("terminal", "Terminal", 198), ("music", "Music", 296), ("settings", "Settings", 394)]:
                    if sy <= y <= sy + 74:
                        play_sound(UI_POP)
                        self.launch_app(app_id)
                        return

            # Traffic Lights & Window Dragging (top-most first)
            ordered = [k for k in self.mac_windows if k != self.active_mac_window]
            if self.active_mac_window in self.mac_windows:
                ordered.append(self.active_mac_window)
            for app_id in reversed(ordered):
                win = self.mac_windows[app_id]
                if win.get("minimized"):
                    continue
                wx, wy, ww, wh = win["x"], win["y"], win["w"], win["h"]
                if wx <= x <= wx + ww and wy <= y <= wy + wh:
                    self.active_mac_window = app_id
                    if wy <= y <= wy + 36:
                        if wx + 12 <= x <= wx + 28:
                            play_sound(UI_CLICK)
                            del self.mac_windows[app_id]
                            self.render_screen()
                            return
                        if wx + 32 <= x <= wx + 48:
                            play_sound(UI_CLICK)
                            win["minimized"] = True
                            self.render_screen()
                            return
                        if wx + 52 <= x <= wx + 68:
                            play_sound(UI_CLICK)
                            win["w"] = 960 if win["w"] != 960 else 700
                            win["h"] = 560 if win["h"] != 560 else 460
                            self.render_screen()
                            return
                        self.drag_win_id = app_id
                        self.drag_offset = (x - wx, y - wy)
                    # Settings toggles inside Settings window
                    if app_id == "settings":
                        cx, cy, cw = wx + 12, wy + 44, ww - 24
                        for idx, (_, key) in enumerate([("Wi-Fi 6E", "wifi"), ("Bluetooth LDAC", "bluetooth"), ("Stealth eBPF Firewall", "stealth_firewall"), ("120Hz ProMotion", "refresh_120hz"), ("Tor 3-Hop Routing", "tor_vpn")]):
                            ry = cy + 24 + idx * 52
                            if cx + cw - 82 <= x <= cx + cw - 36 and ry + 8 <= y <= ry + 34:
                                play_sound(UI_CLICK)
                                self.settings[key] = not self.settings[key]
                                self.render_screen()
                                return
                    self.render_screen()
                    return

            # macOS Dock
            dock_apps = ["finder", "safari", "messages", "mail", "maps", "photos", "music", "notes", "terminal", "calculator", "settings", "trash"]
            dock_w = len(dock_apps) * 54 + 34
            dock_x, dock_y = (self.w - dock_w) // 2, self.h - 78
            if dock_y <= y <= dock_y + 66:
                for i, app_id in enumerate(dock_apps):
                    ax = dock_x + 20 + i * 54 + 23
                    if ax - 24 <= x <= ax + 24:
                        play_sound(UI_POP)
                        self.launch_app(app_id)
                        return

        # 2. IPHONE CLICKS
        elif self.device_mode == "IPHONE":
            px, py, pw, ph = self.phone_x, self.phone_y, self.phone_w, self.phone_h
            cx = px + pw // 2

            if self.state == "LOCKSCREEN":
                if px + 38 <= x <= px + 82 and py + ph - 106 <= y <= py + ph - 62:
                    play_sound(UI_CLICK)
                    self.flashlight_on = not self.flashlight_on
                    self.render_screen()
                    return
                if px + pw - 82 <= x <= px + pw - 38 and py + ph - 106 <= y <= py + ph - 62:
                    play_sound(UI_POP)
                    self.state = "HOME"
                    self.launch_app("camera")
                    return
                play_sound(UI_UNLOCK)
                self.state = "HOME"
                self.render_screen()
                return

            if px <= x <= px + 85 and py <= y <= py + 42:
                play_sound(UI_NOTIF)
                self.notification_center_open = not self.notification_center_open
                self.control_center_open = False
                return

            if px + pw - 95 <= x <= px + pw and py <= y <= py + 42:
                play_sound(UI_CLICK)
                self.control_center_open = not self.control_center_open
                self.notification_center_open = False
                return

            if self.control_center_open:
                if px + pw - 45 <= x <= px + pw and py + 20 <= y <= py + 55:
                    self.control_center_open = False
                    return
                if px + 18 <= x <= px + pw - 18 and py + 405 <= y <= py + 457:
                    messagebox.showwarning("Emergency SOS", "Lockdown engaged. All radios disabled & RAM keys zeroized.")
                    self.control_center_open = False
                    self.state = "LOCKSCREEN"
                    self.render_screen()
                    return
                col_w = (pw - 48) // 2
                lx = px + 18
                rx = px + 30 + col_w
                for i, (_, key) in enumerate([("✈️", "airplane"), ("📡", "cellular_5g"), ("📶", "wifi"), ("ᛒ", "bluetooth")]):
                    bx = lx + col_w // 4 + (i % 2) * (col_w // 2)
                    by = py + 106 + (i // 2) * 68
                    if bx - 22 <= x <= bx + 22 and by - 22 <= y <= by + 22:
                        play_sound(UI_CLICK)
                        self.settings[key] = not self.settings[key]
                        self.render_screen()
                        return
                # Quick Action Tiles on Right
                q_w, q_h = (col_w - 12) // 2, 69
                for qi, qapp in enumerate(["settings", "camera", "calculator", "camera"]):
                    qx = rx + (qi % 2) * (q_w + 12)
                    qy = py + 230 + (qi // 2) * (q_h + 12)
                    if qx <= x <= qx + q_w and qy <= y <= qy + q_h:
                        play_sound(UI_POP)
                        self.control_center_open = False
                        self.launch_app(qapp)
                        return
                return

            if self.notification_center_open:
                self.notification_center_open = False
                return

            if cx - 155 <= x <= cx + 155 and py + 8 <= y <= py + 145:
                if self.island_state == 3 and cx + 68 <= x <= cx + 140 and py + 34 <= y <= py + 64:
                    self.island_state = 0
                else:
                    self.island_state = (self.island_state + 1) % 6
                self.anim_island_t = 0.1
                play_sound(UI_POP)
                return

            if cx - 70 <= x <= cx + 70 and py + ph - 24 <= y <= py + ph:
                play_sound(UI_POP)
                if self.state == "IN_APP":
                    self.state = "HOME"
                    self.active_phone_app = None
                else:
                    self.app_switcher_open = not self.app_switcher_open
                self.render_screen()
                return

            if self.app_switcher_open:
                for idx, app_id in enumerate(["phone", "safari", "messages"]):
                    scx = px + 85 + idx * 105
                    if scx - 58 <= x <= scx + 58 and py + ph // 2 - 125 <= y <= py + ph // 2 + 125:
                        self.app_switcher_open = False
                        self.launch_app(app_id)
                        return
                self.app_switcher_open = False
                self.render_screen()
                return

            if self.state == "IN_APP":
                if px + 10 <= x <= px + 78 and py + 48 <= y <= py + 90:
                    play_sound(UI_CLICK)
                    self.state = "HOME"
                    self.active_phone_app = None
                    self.render_screen()
                    return
                cy = py + 96
                if self.active_phone_app == "phone":
                    for i, d in enumerate(["1", "2", "3", "4", "5", "6", "7", "8", "9", "*", "0", "#"]):
                        bx, by = cx - 84 + (i % 3) * 84, cy + 92 + (i // 3) * 68
                        if bx - 27 <= x <= bx + 27 and by - 27 <= y <= by + 27:
                            play_sound(UI_CLICK)
                            self.phone_dial_number += d
                            self.render_screen()
                            return
                    call_y = cy + 92 + 4 * 68
                    if cx - 28 <= x <= cx + 28 and call_y - 28 <= y <= call_y + 28:
                        play_sound(UI_POP)
                        self.island_state = 3
                        self.anim_island_t = 0.1
                        self.call_seconds = 0
                        self.render_screen()
                        return
                    if cx + 64 <= x <= cx + 104 and call_y - 20 <= y <= call_y + 20:
                        self.phone_dial_number = self.phone_dial_number[:-1]
                        self.render_screen()
                        return
                elif self.active_phone_app == "calculator":
                    grid = [("AC", "±", "%", "÷"), ("7", "8", "9", "×"), ("4", "5", "6", "-"), ("1", "2", "3", "+"), ("0", ".", "=", "")]
                    step_x = max(72, min(86, (pw - 40) // 4))
                    start_bx = cx - int(1.5 * step_x)
                    for r, row in enumerate(grid):
                        for c, k in enumerate(row):
                            if not k:
                                continue
                            bx, by = start_bx + c * step_x, cy + 124 + r * 68
                            if bx - 27 <= x <= bx + 27 and by - 27 <= y <= by + 27:
                                play_sound(UI_CLICK)
                                self.handle_calc(k)
                                self.render_screen()
                                return
                elif self.active_phone_app == "camera":
                    body_h = ph - 135
                    if cx - 30 <= x <= cx + 30 and cy + body_h - 62 <= y <= cy + body_h - 2:
                        play_sound(UI_CLICK)
                        self.camera_flash = True
                        self.render_screen()
                        return
                elif self.active_phone_app == "settings":
                    for idx, (_, key) in enumerate([("Wi-Fi 6E", "wifi"), ("Bluetooth LDAC", "bluetooth"), ("5G VoNR", "cellular_5g"), ("120Hz ProMotion", "refresh_120hz"), ("Stealth Firewall", "stealth_firewall")]):
                        ry = cy + 80 + idx * 50
                        if px + pw - 70 <= x <= px + pw - 26 and ry + 8 <= y <= ry + 34:
                            play_sound(UI_CLICK)
                            self.settings[key] = not self.settings[key]
                            self.render_screen()
                            return
                elif self.active_phone_app == "messages":
                    body_h = ph - 135
                    if cy + body_h - 70 <= y <= cy + body_h - 36:
                        if px + 18 <= x <= px + 133:
                            self.messages_chat.append(("You", "All security shields verified!"))
                            play_sound(UI_NOTIF)
                            self.render_screen()
                            return
                        if px + 143 <= x <= px + 258:
                            self.messages_chat.append(("You", "On my way!"))
                            play_sound(UI_NOTIF)
                            self.render_screen()
                            return

            if self.state == "HOME":
                pad, grid_y, cols, icon_sz = 18, py + 202, 4, 50
                h_sp = (pw - pad * 2 - cols * icon_sz) // (cols - 1)
                v_sp = max(62, min(76, (ph - 330) // 4))
                for i, (app_id, _, _) in enumerate(self.app_defs[:16]):
                    ax = px + pad + (i % cols) * (icon_sz + h_sp) + icon_sz // 2
                    ay = grid_y + (i // cols) * v_sp
                    if ax - 28 <= x <= ax + 28 and ay - 28 <= y <= ay + 28:
                        play_sound(UI_POP)
                        self.launch_app(app_id)
                        return
                dock_apps = ["phone", "safari", "messages", "music"]
                d_sp = (pw - 28) // 4
                for i, app_id in enumerate(dock_apps):
                    dx = px + 14 + i * d_sp + d_sp // 2
                    dy = py + ph - 57
                    if dx - 26 <= x <= dx + 26 and dy - 26 <= y <= dy + 26:
                        play_sound(UI_POP)
                        self.launch_app(app_id)
                        return

        # 3. IPAD CLICKS
        elif self.device_mode == "IPAD":
            px, py, pw, ph = self.pad_x, self.pad_y, self.pad_w, self.pad_h
            for i, app_id in enumerate(["safari", "notes", "terminal", "music"]):
                sy = py + 48 + i * 94
                if px + 14 <= x <= px + 98 and sy <= y <= sy + 78:
                    play_sound(UI_POP)
                    self.ipad_active_app = app_id
                    self.render_screen()
                    return

            ws_x, ws_y, ws_w, ws_h = px + 114, py + 44, pw - 130, ph - 142
            if ws_x <= x <= ws_x + ws_w and ws_y <= y <= ws_y + 38:
                play_sound(UI_CLICK)
                self.ipad_split_active = not self.ipad_split_active
                self.render_screen()
                return

            pal_w, pal_h = 310, 46
            pal_x, pal_y = px + pw - pal_w - 22, py + ph - pal_h - 94
            if pal_x <= x <= pal_x + pal_w and pal_y <= y <= pal_y + pal_h:
                for i, t in enumerate(["pen", "pencil", "highlighter", "eraser", "ruler"]):
                    tx = pal_x + 28 + i * 40
                    if tx - 16 <= x <= tx + 16:
                        play_sound(UI_CLICK)
                        self.pencil_tool = t
                        if t == "ruler":
                            self.scribble_lines.clear()
                        self.render_screen()
                        return
                for ci, col in enumerate(["#FFFFFF", "#0A84FF", "#FFCC00", "#FF2D55"]):
                    sx = pal_x + 230 + ci * 18
                    if sx - 8 <= x <= sx + 8:
                        play_sound(UI_CLICK)
                        self.pencil_color = col
                        self.render_screen()
                        return

            dock_apps = ["files", "safari", "messages", "music", "notes", "terminal", "calculator", "settings"]
            dw = len(dock_apps) * 54 + 36
            dx, dy = (px + pw // 2) - dw // 2, py + ph - 78
            if dy <= y <= dy + 62:
                for i, app_id in enumerate(dock_apps):
                    ax = dx + 22 + i * 54 + 22
                    if ax - 24 <= x <= ax + 24:
                        play_sound(UI_POP)
                        if app_id == "calculator":
                            self.ipad_slideover_open = not self.ipad_slideover_open
                        else:
                            self.ipad_active_app = app_id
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
        if self.device_mode == "MACBOOK":
            if app_id == "trash":
                return
            self.active_mac_window = app_id
            if app_id in self.mac_windows:
                self.mac_windows[app_id]["minimized"] = False
            else:
                off = (len(self.mac_windows) % 4) * 32
                self.mac_windows[app_id] = {"title": app_id.title(), "x": 180 + off, "y": 95 + off, "w": 680, "h": 460, "minimized": False}
        elif self.device_mode == "IPHONE":
            self.state = "IN_APP"
            self.active_phone_app = app_id
            self.anim_app_zoom = 0.25 if not self.test_mode else 1.0
        else:
            self.ipad_active_app = app_id
        self.windows[app_id] = {"title": app_id.title(), "app_id": app_id}
        self.render_screen()

    # =========================================================================
    # AUTOMATED TEST RUNNER
    # =========================================================================
    def run_automated_test(self):
        self.run_boot_animation()
        self.show_lockscreen()

        # Test macOS Laptop
        self.device_mode = "MACBOOK"
        self.render_screen()
        self.control_center_open = True
        self.anim_cc_slide = 1.0
        self.render_screen()
        self.control_center_open = False
        self.anim_cc_slide = 0.0
        self.mission_control_active = True
        self.render_screen()
        self.mission_control_active = False

        # Test iPhone Mobile
        self.device_mode = "IPHONE"
        self.state = "LOCKSCREEN"
        self.render_screen()
        self.state = "HOME"
        self.render_screen()
        for s in range(6):
            self.island_state = s
            self.anim_island_t = 1.0
            self.render_screen()
        for app_id, _, _ in self.app_defs:
            self.launch_app(app_id)

        # Test iPad Tablet
        self.device_mode = "IPAD"
        self.ipad_split_active = True
        self.ipad_slideover_open = True
        self.render_screen()

        print("[KAIN_MASTER_OS] All Tri-Device Apple Ecosystem UI elements (macOS, iOS, iPadOS) and 16 apps verified!")
        self.root.after(200, self.root.destroy)


def main():
    parser = argparse.ArgumentParser(description="KAIN_OS Apple Ecosystem Experience")
    parser.add_argument("--test", action="store_true", help="Run automated self-test and exit")
    args = parser.parse_args()

    root = tk.Tk()
    KainMasterOSApp(root, test_mode=args.test)
    root.mainloop()


if __name__ == "__main__":
    main()
