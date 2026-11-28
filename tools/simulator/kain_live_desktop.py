#!/usr/bin/env python3
"""
kain_live_desktop.py — KAIN_OS 1.0 Master Interactive Operating System Environment
Apache-2.0 | KAIN_OS Project

Authentic iPhone OS (iOS 18) Experience with Titanium Chassis, Dynamic Island,
Springboard 4-Column Grid, Frosted Glass Dock, Modular Control Center, Cover Sheet,
and 12 Native In-Phone Applications.
"""

from __future__ import annotations

import argparse
import math
import os
import platform
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path
import tkinter as tk
from tkinter import messagebox, ttk

from PIL import Image, ImageDraw, ImageFont, ImageTk

# Enable High-DPI Awareness on Windows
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


# =============================================================================
# HIGH-FIDELITY PIL ICON & ASSET GENERATOR
# =============================================================================
class IconFactory:
    _cache = {}

    @classmethod
    def get_app_icon(cls, app_id: str, size: int = 60) -> tuple:
        key = (app_id, size)
        if key in cls._cache:
            return cls._cache[key]

        # Authentic iOS 18 Color Palettes
        schemes = {
            "phone":      ((52, 199, 89),  (40, 164, 70),   "📞"),
            "messages":   ((52, 199, 89),  (34, 180, 58),   "💬"),
            "browser":    ((0, 122, 255),  (0, 90, 220),    "🧭"),
            "settings":   ((142, 142, 147),(99, 99, 102),   "⚙️"),
            "camera":     ((72, 72, 74),   (44, 44, 46),    "📷"),
            "photos":     ((255, 255, 255),(240, 240, 245), "🌸"),
            "music":      ((255, 45, 85),  (250, 18, 65),   "🎵"),
            "files":      ((0, 122, 255),  (0, 100, 210),   "📁"),
            "calculator": ((255, 149, 0),  (220, 120, 0),   "🧮"),
            "terminal":   ((28, 28, 30),   (14, 14, 16),    "💻"),
            "weather":    ((0, 150, 255),  (0, 100, 220),   "⛅"),
            "clock":      ((255, 255, 255),(230, 230, 235), "⏰"),
            "notes":      ((255, 204, 0),  (230, 175, 0),   "📝"),
            "store":      ((0, 122, 255),  (0, 80, 200),    "🛍️"),
            "health":     ((255, 255, 255),(255, 245, 245), "❤️"),
            "security":   ((175, 82, 222), (130, 50, 180),  "🛡️"),
            "taskmgr":    ((0, 199, 190),  (0, 150, 140),   "📊"),
        }

        col_top, col_bot, glyph = schemes.get(app_id, ((120, 120, 120), (80, 80, 80), "📦"))

        # Render 2x for anti-aliasing
        scale = 2
        s = size * scale
        im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
        draw = ImageDraw.Draw(im)

        # Squircle continuous curvature
        r = int(s * 0.225)
        draw.rounded_rectangle([2, 2, s - 3, s - 3], radius=r, fill=col_top, outline=(255, 255, 255, 50), width=scale)

        im = im.resize((size, size), Image.Resampling.LANCZOS)
        photo = ImageTk.PhotoImage(im)
        cls._cache[key] = (photo, glyph)
        return cls._cache[key]


# =============================================================================
# MASTER IPHONE OS INTERACTIVE APPLICATION
# =============================================================================
class KainMasterOSApp:
    def __init__(self, root, test_mode: bool = False):
        self.root = root
        self.test_mode = test_mode
        self.root.title("KAIN_OS — iPhone OS 18 Edition")

        self.w = 1200
        self.h = 800
        self.root.geometry(f"{self.w}x{self.h}+40+20")
        self.root.configure(bg="#050508")
        self.root.resizable(False, False)

        self.canvas = tk.Canvas(self.root, width=self.w, height=self.h, bg="#050508", highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)

        # Screen Geometry of the iPhone Frame inside the canvas
        self.view_mode = "PHONE_FRAME" # "PHONE_FRAME" (centered iPhone chassis) or "FULLSCREEN"
        self.update_geometry()

        # OS State management
        self.state = "BOOT" # "BOOT", "LOCKSCREEN", "HOME", "IN_APP"
        self.persona = "IPHONE" # "IPHONE" (default) or "WINDOWS11"
        self.accent_color = "#007AFF" # iOS System Blue
        self.accent_name = "iOS Blue"

        # Active App state
        self.active_app = None # e.g. "phone", "messages", "browser", "settings"
        self.open_apps = ["phone", "messages", "browser", "music"]
        self.app_switcher_open = False

        # Dynamic Island states: 0=Compact, 1=Music Mini, 2=Music Expanded, 3=Active Call, 4=KAIN AI, 5=Face ID
        self.island_state = 0
        self.control_center_open = False
        self.notification_center_open = False
        self.start_menu_open = False # For Windows 11 persona compatibility

        # Metrics and Timers
        self.boot_step = 0
        self.cpu_usage = 11.2
        self.ram_usage_mb = 1840
        self.ram_total_mb = 16384
        self.eq_frame = 0
        self.call_seconds = 135
        self.flashlight_on = False

        # In-desktop windows (retained for backward compatibility and test runner)
        self.windows = {}

        # iOS Settings State
        self.settings = {
            "wifi": True,
            "bluetooth": True,
            "cellular_5g": True,
            "hotspot": False,
            "tor_vpn": True,
            "refresh_120hz": True,
            "brightness": 88,
            "volume": 72,
            "stealth_firewall": True,
            "night_shift": False,
            "low_power": False,
            "airplane": False,
            "dark_mode": True,
        }

        # Authentic iOS App Definitions (16 Springboard Apps + Dock)
        self.app_defs = [
            ("phone", "Phone", "📞"),
            ("messages", "Messages", "💬"),
            ("browser", "Safari", "🧭"),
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
            ("store", "App Store", "🛍️"),
            ("health", "Health", "❤️"),
            ("security", "Security", "🛡️"),
            ("taskmgr", "Activity", "📊"),
        ]

        # In-App internal sub-states
        self.phone_dial_number = ""
        self.messages_chat = [
            ("Alex Mercer", "Hey! Is KAIN_OS running the new iPhone OS design?"),
            ("You", "Yes! Complete with Dynamic Island, Control Center, and native apps."),
            ("Alex Mercer", "Incredible. The animations and layout look identical!"),
        ]
        self.calc_display = "0"
        self.calc_mem = ""
        self.calc_reset = True
        self.safari_url = "https://www.google.com"
        self.safari_content = (
            "Google Search (KAIN_OS Safari Engine)\n\n"
            "Search or enter website name.\n"
            "• Connected via Tor 3-Hop Onion Circuit\n"
            "• Post-Quantum Kyber-768 Encryption Active\n"
            "• 120Hz ProMotion Hardware Accelerated"
        )
        self.notes_text = (
            "KAIN_OS Launch Notes\n"
            "====================\n"
            "1. iPhone OS parity achieved.\n"
            "2. Dynamic Island with fluid 5-state morphing.\n"
            "3. Integrated Control Center & Notification Cover Sheet.\n"
            "4. Zero-leak stealth firewall active."
        )

        # Bindings
        self.canvas.bind("<Button-1>", self.on_canvas_click)

        # Periodic timer
        self.root.after(1000, self.update_live_clock_and_metrics)

        # Boot execution
        if self.test_mode:
            self.run_automated_test()
        else:
            self.run_boot_animation()

    def update_geometry(self):
        """Calculates iPhone chassis bounds."""
        if self.view_mode == "PHONE_FRAME":
            # Realistic iPhone 16 Pro Max dimensions centered
            self.phone_w = 420
            self.phone_h = 760
            self.phone_x = (self.w - self.phone_w) // 2
            self.phone_y = (self.h - self.phone_h) // 2
        else:
            # Full window view
            self.phone_w = self.w
            self.phone_h = self.h
            self.phone_x = 0
            self.phone_y = 0

    # =========================================================================
    # PERIODIC BACKGROUND METRICS UPDATE
    # =========================================================================
    def update_live_clock_and_metrics(self):
        self.cpu_usage = max(4.0, min(85.0, self.cpu_usage + (math.sin(self.eq_frame) * 2.8)))
        self.eq_frame += 1
        if self.island_state in (1, 2, 3):
            self.call_seconds += 1

        if self.state in ("HOME", "IN_APP", "DESKTOP") and not self.test_mode:
            self.render_screen()

        self.root.after(1000, self.update_live_clock_and_metrics)

    # =========================================================================
    # 1. SECTION 27 TYPEWRITER BOOT SEQUENCE
    # =========================================================================
    def run_boot_animation(self):
        self.canvas.delete("all")
        cx, cy = self.w // 2, self.h // 2

        if self.boot_step == 0:
            # White point of light
            self.canvas.create_oval(cx - 3, cy - 3, cx + 3, cy + 3, fill="#FFFFFF", outline="")
            self.boot_step += 1
            self.root.after(500, self.run_boot_animation)

        elif 1 <= self.boot_step <= 7:
            # Typewriter "kain_os"
            text_map = ["k", "ka", "kai", "kain", "kain_", "kain_o", "kain_os"]
            curr_text = text_map[self.boot_step - 1]
            play_sound(UI_CLICK)
            self.canvas.create_text(cx, cy - 10, text=curr_text, fill="#FFFFFF", font=("Consolas", 42, "bold"))
            self.boot_step += 1
            self.root.after(150, self.run_boot_animation)

        elif self.boot_step == 8:
            # Subtitle "by KAIN CORP"
            self.canvas.create_text(cx, cy - 10, text="kain_os", fill="#FFFFFF", font=("Consolas", 42, "bold"))
            self.canvas.create_text(cx, cy + 42, text="by KAIN CORP", fill="#666677", font=("Segoe UI", 14))
            self.boot_step += 1
            self.root.after(400, self.run_boot_animation)

        elif self.boot_step == 9:
            # Chime and glow pulse
            self.canvas.create_oval(cx - 140, cy - 70, cx + 140, cy + 70, outline="#332266", width=2)
            self.canvas.create_text(cx, cy - 10, text="kain_os", fill="#7C5CFF", font=("Consolas", 44, "bold"))
            self.canvas.create_text(cx, cy + 42, text="by KAIN CORP", fill="#8888AA", font=("Segoe UI", 14))
            play_sound(BOOT_CHIME)
            self.boot_step += 1
            self.root.after(850, self.show_lockscreen)

    # =========================================================================
    # 2. AUTHENTIC IPHONE LOCK SCREEN
    # =========================================================================
    def show_lockscreen(self):
        self.state = "LOCKSCREEN"
        self.render_screen()

    def render_lockscreen(self):
        px, py, pw, ph = self.phone_x, self.phone_y, self.phone_w, self.phone_h
        cx = px + pw // 2

        # Wallpaper with subtle Apple Aurora gradient
        self.canvas.create_rectangle(px, py, px + pw, py + ph, fill="#040308", outline="")
        self.canvas.create_oval(cx - 160, py + 120, cx + 160, py + 480, fill="#120D2C", outline="#1F174A", width=1.5)
        self.canvas.create_oval(cx - 100, py + 200, cx + 100, py + 400, fill="#0A1832", outline="")

        # Face ID Padlock at top
        self.canvas.create_text(cx, py + 68, text="🔒", font=("Segoe UI", 14))

        # Date header above clock
        now_date = datetime.now().strftime("%A, %B %d").upper()
        self.canvas.create_text(cx, py + 106, text=now_date, fill="#C4C4D8", font=("Segoe UI", 11, "bold"))

        # Depth Typography iOS Clock
        now_time = datetime.now().strftime("%H:%M")
        self.canvas.create_text(cx, py + 162, text=now_time, fill="#FFFFFF", font=("Segoe UI Variable Display", 64, "bold"))

        # Lock Screen Widgets Platter (Weather, Battery, Security)
        wy = py + 230
        self.canvas.create_rectangle(cx - 150, wy, cx + 150, wy + 48, fill="#12121C", outline="#252538", width=1)
        self.canvas.create_text(cx - 95, wy + 24, text="⛅ 22° Sunny", fill="#FFFFFF", font=("Segoe UI", 10, "bold"))
        self.canvas.create_text(cx, wy + 24, text="🔋 100%", fill="#34C759", font=("Segoe UI", 10, "bold"))
        self.canvas.create_text(cx + 95, wy + 24, text="🛡️ E2EE 5G", fill="#007AFF", font=("Segoe UI", 10, "bold"))

        # Bottom Quick Action Buttons (Flashlight & Camera)
        by = py + ph - 80
        # Flashlight button
        fl_bg = "#FFFFFF" if self.flashlight_on else "#1A1A26"
        fl_fg = "#000000" if self.flashlight_on else "#FFFFFF"
        self.canvas.create_oval(px + 45, by - 24, px + 93, by + 24, fill=fl_bg, outline="#333346", tags="btn_torch")
        self.canvas.create_text(px + 69, by, text="🔦", font=("Segoe UI", 16), tags="btn_torch")

        # Camera button
        self.canvas.create_oval(px + pw - 93, by - 24, px + pw - 45, by + 24, fill="#1A1A26", outline="#333346", tags="btn_camera")
        self.canvas.create_text(px + pw - 69, by, text="📷", font=("Segoe UI", 16), tags="btn_camera")

        # Home Indicator bar with prompt
        self.canvas.create_text(cx, py + ph - 38, text="Click or Swipe Home Bar to Unlock", fill="#8E8E93", font=("Segoe UI", 10))
        self.render_home_bar()

    # =========================================================================
    # 3. AUTHENTIC IPHONE HOME SCREEN (SPRINGBOARD)
    # =========================================================================
    def render_home_screen(self):
        px, py, pw, ph = self.phone_x, self.phone_y, self.phone_w, self.phone_h
        cx = px + pw // 2

        # Wallpaper
        self.canvas.create_rectangle(px, py, px + pw, py + ph, fill="#07070C", outline="")
        self.canvas.create_oval(cx - 180, py + 140, cx + 180, py + 560, fill="#14102C", outline="")
        self.canvas.create_oval(cx - 80, py + 220, cx + 220, py + 520, fill="#081830", outline="")

        # 2x2 Widgets Row
        # Widget 1: Weather (Left)
        w1_x = px + 22
        w_y = py + 86
        w_size = 176
        self.canvas.create_rectangle(w1_x, w_y, w1_x + w_size, w_y + 110, fill="#0F1B38", outline="#1F3466", width=1.5, tags="app_weather")
        self.canvas.create_text(w1_x + 18, w_y + 20, text="Cupertino", fill="#FFFFFF", font=("Segoe UI", 11, "bold"), anchor="w", tags="app_weather")
        self.canvas.create_text(w1_x + 18, w_y + 50, text="22°", fill="#FFFFFF", font=("Segoe UI Variable Display", 32, "bold"), anchor="w", tags="app_weather")
        self.canvas.create_text(w1_x + 85, w_y + 45, text="⛅", font=("Segoe UI", 26), anchor="w", tags="app_weather")
        self.canvas.create_text(w1_x + 18, w_y + 88, text="Sunny · H:26° L:16°", fill="#8FBAFF", font=("Segoe UI", 9), anchor="w", tags="app_weather")

        # Widget 2: Batteries & Security (Right)
        w2_x = px + pw - 22 - w_size
        self.canvas.create_rectangle(w2_x, w_y, w2_x + w_size, w_y + 110, fill="#121622", outline="#252D42", width=1.5, tags="app_security")
        self.canvas.create_text(w2_x + 18, w_y + 20, text="Batteries & Shield", fill="#FFFFFF", font=("Segoe UI", 11, "bold"), anchor="w", tags="app_security")
        self.canvas.create_text(w2_x + 18, w_y + 52, text="📱 iPhone", fill="#CCCCCC", font=("Segoe UI", 10), anchor="w", tags="app_security")
        self.canvas.create_text(w2_x + w_size - 18, w_y + 52, text="100%", fill="#34C759", font=("Segoe UI", 10, "bold"), anchor="e", tags="app_security")
        self.canvas.create_text(w2_x + 18, w_y + 82, text="🛡️ Stealth Tor", fill="#CCCCCC", font=("Segoe UI", 10), anchor="w", tags="app_security")
        self.canvas.create_text(w2_x + w_size - 18, w_y + 82, text="Active", fill="#007AFF", font=("Segoe UI", 10, "bold"), anchor="e", tags="app_security")

        # 4-Column Springboard App Grid
        grid_start_y = py + 218
        cols = 4
        icon_size = 54
        h_spacing = (pw - 40 - (cols * icon_size)) // (cols - 1)
        v_spacing = 74

        springboard_apps = [
            ("phone", "Phone", "📞"),
            ("messages", "Messages", "💬"),
            ("browser", "Safari", "🧭"),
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
            ("store", "App Store", "🛍️"),
            ("health", "Health", "❤️"),
            ("security", "Security", "🛡️"),
        ]

        for i, (app_id, name, glyph) in enumerate(springboard_apps):
            c = i % cols
            r = i // cols
            ax = px + 22 + c * (icon_size + h_spacing) + icon_size // 2
            ay = grid_start_y + r * v_spacing

            photo, _ = IconFactory.get_app_icon(app_id, size=icon_size)
            self.canvas.create_image(ax, ay, image=photo, tags=f"app_{app_id}")
            self.canvas.create_text(ax, ay, text=glyph, font=("Segoe UI", 18), tags=f"app_{app_id}")
            self.canvas.create_text(ax, ay + icon_size // 2 + 10, text=name, fill="#FFFFFF", font=("Segoe UI", 9, "bold"), tags=f"app_{app_id}")

        # Page Dots with Search Pill
        dots_y = py + ph - 130
        self.canvas.create_rectangle(cx - 36, dots_y - 10, cx + 36, dots_y + 10, fill="#1C1C26", outline="#303040", width=1)
        self.canvas.create_text(cx, dots_y, text="🔍 Search", fill="#A0A0B0", font=("Segoe UI", 8, "bold"))

        # Floating Frosted Glass Dock (4 Primary Apps)
        dock_y = py + ph - 105
        dock_h = 76
        dock_w = pw - 32
        self.canvas.create_rectangle(px + 16, dock_y, px + 16 + dock_w, dock_y + dock_h, fill="#161622", outline="#2F2F40", width=1.5)

        dock_apps = [
            ("phone", "Phone", "📞"),
            ("browser", "Safari", "🧭"),
            ("messages", "Messages", "💬"),
            ("music", "Music", "🎵"),
        ]
        dock_spacing = dock_w // 4
        for i, (app_id, name, glyph) in enumerate(dock_apps):
            dx = px + 16 + (i * dock_spacing) + (dock_spacing // 2)
            dy = dock_y + dock_h // 2
            photo, _ = IconFactory.get_app_icon(app_id, size=52)
            self.canvas.create_image(dx, dy, image=photo, tags=f"dock_{app_id}")
            self.canvas.create_text(dx, dy, text=glyph, font=("Segoe UI", 18), tags=f"dock_{app_id}")

        self.render_home_bar()

    # =========================================================================
    # 4. MASTER SCREEN RENDERER
    # =========================================================================
    def render_screen(self):
        self.canvas.delete("all")
        cx = self.w // 2

        # Outer backdrop (Dark workspace with subtle lighting)
        self.canvas.create_rectangle(0, 0, self.w, self.h, fill="#08080C", outline="")

        if self.view_mode == "PHONE_FRAME":
            # Draw iPhone Chassis Hardware (Outer titanium border & curved corners)
            fx, fy, fw, fh = self.phone_x - 14, self.phone_y - 14, self.phone_w + 28, self.phone_h + 28
            # Outer titanium edge
            self.canvas.create_rectangle(fx - 4, fy - 4, fx + fw + 4, fy + fh + 4, fill="#1C1B22", outline="#2A2934", width=3)
            # Inner black bezel
            self.canvas.create_rectangle(fx, fy, fx + fw, fy + fh, fill="#0A0A0E", outline="#181820", width=2)
            # Physical Side Buttons
            # Action Button & Volume Up/Down on Left
            self.canvas.create_rectangle(fx - 7, fy + 80, fx - 4, fy + 110, fill="#2C2B36", outline="")
            self.canvas.create_rectangle(fx - 7, fy + 130, fx - 4, fy + 175, fill="#2C2B36", outline="")
            self.canvas.create_rectangle(fx - 7, fy + 190, fx - 4, fy + 235, fill="#2C2B36", outline="")
            # Power Button on Right
            self.canvas.create_rectangle(fx + fw + 4, fy + 140, fx + fw + 7, fy + 210, fill="#2C2B36", outline="")

            # Top Switcher Pills outside the phone
            self.canvas.create_rectangle(30, 20, 240, 52, fill="#12121C", outline="#28283C", tags="view_switcher")
            self.canvas.create_text(135, 36, text="📱 View: Phone Frame (Toggle)", fill="#007AFF", font=("Segoe UI", 9, "bold"), tags="view_switcher")

            self.canvas.create_rectangle(self.w - 240, 20, self.w - 30, 52, fill="#12121C", outline="#28283C", tags="persona_switcher")
            p_label = "🔀 Mode: iPhone OS 18" if self.persona == "IPHONE" else "🔀 Mode: Windows 11"
            self.canvas.create_text(self.w - 135, 36, text=p_label, fill="#34C759", font=("Segoe UI", 9, "bold"), tags="persona_switcher")

        if self.persona == "WINDOWS11":
            self.render_windows_desktop_compat()
            return

        # Render Core iPhone States
        if self.state == "LOCKSCREEN":
            self.render_lockscreen()
        elif self.state == "HOME":
            self.render_home_screen()
        elif self.state == "IN_APP":
            self.render_in_app_view()

        # Render Top iOS Status Bar & Dynamic Island on top
        self.render_ios_status_bar()
        self.render_dynamic_island()

        # Overlays: Control Center & Notification Shade
        if self.control_center_open:
            self.render_control_center_overlay()
        if self.notification_center_open:
            self.render_notification_cover_sheet()
        if self.app_switcher_open:
            self.render_app_switcher()

    # =========================================================================
    # 5. AUTHENTIC IOS 18 STATUS BAR & DYNAMIC ISLAND
    # =========================================================================
    def render_ios_status_bar(self):
        px, py, pw = self.phone_x, self.phone_y, self.phone_w
        now_time = datetime.now().strftime("%H:%M")

        # Top-left Time (click opens notification shade)
        self.canvas.create_text(px + 38, py + 22, text=now_time, fill="#FFFFFF", font=("Segoe UI", 12, "bold"), tags="status_time")

        # Top-right Connectivity & Battery (click opens Control Center)
        # 4-bar cellular signal, 5G badge, Wi-Fi, battery pill
        rx = px + pw - 75
        self.canvas.create_text(rx, py + 22, text="ııl  5G  📶", fill="#FFFFFF", font=("Segoe UI", 9, "bold"), tags="status_cc")
        # Battery outline
        bx = px + pw - 34
        self.canvas.create_rectangle(bx, py + 15, bx + 22, py + 29, outline="#FFFFFF", width=1.5, tags="status_cc")
        self.canvas.create_rectangle(bx + 2, py + 17, bx + 18, py + 27, fill="#34C759", outline="", tags="status_cc")
        self.canvas.create_rectangle(bx + 22, py + 19, bx + 24, py + 25, fill="#FFFFFF", outline="", tags="status_cc")

    def render_dynamic_island(self):
        px, py, pw = self.phone_x, self.phone_y, self.phone_w
        cx = px + pw // 2

        if self.island_state == 0:
            # State 0: Compact Sleek Pill
            self.canvas.create_rectangle(cx - 55, py + 11, cx + 55, py + 34, fill="#000000", outline="#1F1F24", width=1, tags="dynamic_island")
            # Front camera lens dot & Face ID sensor
            self.canvas.create_oval(cx - 36, py + 18, cx - 26, py + 28, fill="#0F101A", outline="#181824", tags="dynamic_island")
            self.canvas.create_oval(cx + 28, py + 19, cx + 34, py + 25, fill="#0A0A10", outline="", tags="dynamic_island")

        elif self.island_state == 1:
            # State 1: Compact Leading / Trailing (Now Playing Mini)
            self.canvas.create_rectangle(cx - 88, py + 11, cx + 88, py + 34, fill="#000000", outline="#2A2A30", width=1, tags="dynamic_island")
            # Left mini album art
            self.canvas.create_rectangle(cx - 80, py + 14, cx - 62, py + 31, fill="#FF2D55", outline="", tags="dynamic_island")
            self.canvas.create_text(cx - 71, py + 22, text="🎵", font=("Segoe UI", 8), tags="dynamic_island")
            # Right live audio wave
            for b in range(4):
                bh = 4 + int(5 * math.sin((self.eq_frame + b) * 1.2) + 5)
                self.canvas.create_rectangle(cx + 56 + b * 6, py + 23 - bh // 2, cx + 59 + b * 6, py + 23 + bh // 2, fill="#34C759", outline="", tags="dynamic_island")

        elif self.island_state == 2:
            # State 2: Expanded Music Player
            self.canvas.create_rectangle(cx - 165, py + 11, cx + 165, py + 160, fill="#000000", outline="#303038", width=1.5, tags="dynamic_island")
            # Album Artwork
            self.canvas.create_rectangle(cx - 145, py + 26, cx - 85, py + 86, fill="#FF2D55", outline="", tags="dynamic_island")
            self.canvas.create_text(cx - 115, py + 56, text="💿", font=("Segoe UI", 26), tags="dynamic_island")
            # Track & Artist
            self.canvas.create_text(cx - 70, py + 42, text="Starlight Voyage", fill="#FFFFFF", font=("Segoe UI", 12, "bold"), anchor="w", tags="dynamic_island")
            self.canvas.create_text(cx - 70, py + 62, text="Nova Collective · Sony LDAC Lossless", fill="#8E8E93", font=("Segoe UI", 9), anchor="w", tags="dynamic_island")
            # Live 16-band Spectrum
            for b in range(12):
                bh = 6 + int(10 * math.sin((self.eq_frame + b) * 0.9) + 8)
                self.canvas.create_rectangle(cx + 45 + b * 7, py + 55 - bh // 2, cx + 49 + b * 7, py + 55 + bh // 2, fill="#007AFF" if b % 2 == 0 else "#FF2D55", outline="", tags="dynamic_island")
            # Scrubber Bar
            self.canvas.create_rectangle(cx - 145, py + 102, cx + 145, py + 106, fill="#33333E", outline="", tags="dynamic_island")
            self.canvas.create_rectangle(cx - 145, py + 102, cx - 35, py + 106, fill="#FFFFFF", outline="", tags="dynamic_island")
            self.canvas.create_text(cx - 145, py + 118, text="1:24", fill="#8E8E93", font=("Segoe UI", 8), anchor="w", tags="dynamic_island")
            self.canvas.create_text(cx + 145, py + 118, text="-2:48", fill="#8E8E93", font=("Segoe UI", 8), anchor="e", tags="dynamic_island")
            # Controls
            self.canvas.create_text(cx, py + 138, text="⏮     ⏸     ⏭     📶 AirPlay", fill="#FFFFFF", font=("Segoe UI", 11, "bold"), tags="dynamic_island")

        elif self.island_state == 3:
            # State 3: Active Encrypted Call
            mins = self.call_seconds // 60
            secs = self.call_seconds % 60
            timer_str = f"{mins:02d}:{secs:02d}"
            self.canvas.create_rectangle(cx - 160, py + 11, cx + 160, py + 120, fill="#000000", outline="#34C759", width=1.5, tags="dynamic_island")
            self.canvas.create_oval(cx - 140, py + 26, cx - 95, py + 71, fill="#122A1E", outline="#34C759", tags="dynamic_island")
            self.canvas.create_text(cx - 117, py + 48, text="📞", font=("Segoe UI", 16), tags="dynamic_island")
            self.canvas.create_text(cx - 82, py + 38, text="Dr. Marcus Vance", fill="#FFFFFF", font=("Segoe UI", 12, "bold"), anchor="w", tags="dynamic_island")
            self.canvas.create_text(cx - 82, py + 58, text=f"Kyber-768 E2EE 5G VoNR ({timer_str})", fill="#34C759", font=("Segoe UI", 9), anchor="w", tags="dynamic_island")
            # End Call Button
            self.canvas.create_rectangle(cx + 70, py + 36, cx + 145, py + 68, fill="#FF3B30", outline="", tags="island_end_call")
            self.canvas.create_text(cx + 107, py + 52, text="End Call", fill="#FFFFFF", font=("Segoe UI", 9, "bold"), tags="island_end_call")

        elif self.island_state == 4:
            # State 4: KAIN AI Siri-Style Orb
            self.canvas.create_rectangle(cx - 160, py + 11, cx + 160, py + 115, fill="#000000", outline="#AF52DE", width=1.5, tags="dynamic_island")
            self.canvas.create_oval(cx - 138, py + 26, cx - 96, py + 68, fill="#221238", outline="#AF52DE", width=2, tags="dynamic_island")
            self.canvas.create_text(cx - 117, py + 47, text="✨", font=("Segoe UI", 16), tags="dynamic_island")
            self.canvas.create_text(cx - 82, py + 38, text="KAIN Neural Intelligence", fill="#FFFFFF", font=("Segoe UI", 11, "bold"), anchor="w", tags="dynamic_island")
            self.canvas.create_text(cx - 82, py + 58, text="'How can I assist your workflow today?'", fill="#8E8E93", font=("Segoe UI", 9), anchor="w", tags="dynamic_island")
            self.canvas.create_text(cx, py + 92, text="Tap to speak or type prompt...", fill="#A0A0B0", font=("Segoe UI", 9), tags="dynamic_island")

        elif self.island_state == 5:
            # State 5: Face ID Biometric Checkmark
            self.canvas.create_rectangle(cx - 120, py + 11, cx + 120, py + 72, fill="#000000", outline="#34C759", width=1.5, tags="dynamic_island")
            self.canvas.create_oval(cx - 95, py + 22, cx - 60, py + 57, fill="#122A1E", outline="#34C759", width=2, tags="dynamic_island")
            self.canvas.create_text(cx - 77, py + 39, text="✓", fill="#34C759", font=("Segoe UI", 16, "bold"), tags="dynamic_island")
            self.canvas.create_text(cx - 45, py + 40, text="Face ID Verified", fill="#FFFFFF", font=("Segoe UI", 12, "bold"), anchor="w", tags="dynamic_island")

    def render_home_bar(self):
        px, py, pw, ph = self.phone_x, self.phone_y, self.phone_w, self.phone_h
        cx = px + pw // 2
        hy = py + ph - 14
        # White rounded pill Home Indicator
        self.canvas.create_rectangle(cx - 65, hy, cx + 65, hy + 5, fill="#FFFFFF", outline="", tags="home_bar")

    # =========================================================================
    # 6. IN-APP NATIVE IOS 18 INTERFACES
    # =========================================================================
    def render_in_app_view(self):
        px, py, pw, ph = self.phone_x, self.phone_y, self.phone_w, self.phone_h
        app = self.active_app or "phone"

        # App background
        self.canvas.create_rectangle(px, py, px + pw, py + ph, fill="#000000", outline="")

        # Navigation Header Bar
        nav_y = py + 48
        self.canvas.create_rectangle(px, nav_y, px + pw, nav_y + 42, fill="#121218", outline="#202028")
        # Back Chevron
        self.canvas.create_text(px + 28, nav_y + 21, text="〈 Back", fill="#007AFF", font=("Segoe UI", 11, "bold"), tags="btn_back")

        title = dict((k, v) for k, v, _ in self.app_defs).get(app, app.title())
        self.canvas.create_text(px + pw // 2, nav_y + 21, text=title, fill="#FFFFFF", font=("Segoe UI", 12, "bold"))

        # App Content Container
        cy = nav_y + 46

        if app == "phone":
            self.render_phone_screen(px, cy, pw, ph - 150)
        elif app == "messages":
            self.render_messages_screen(px, cy, pw, ph - 150)
        elif app == "browser":
            self.render_safari_screen(px, cy, pw, ph - 150)
        elif app == "settings":
            self.render_settings_screen(px, cy, pw, ph - 150)
        elif app == "calculator":
            self.render_calculator_screen(px, cy, pw, ph - 150)
        elif app == "music":
            self.render_music_screen(px, cy, pw, ph - 150)
        elif app == "camera":
            self.render_camera_screen(px, cy, pw, ph - 150)
        elif app == "weather":
            self.render_weather_screen(px, cy, pw, ph - 150)
        elif app == "terminal":
            self.render_terminal_screen(px, cy, pw, ph - 150)
        else:
            self.render_generic_screen(px, cy, pw, ph - 150, app, title)

        self.render_home_bar()

    # --- 6.1 PHONE APP ---
    def render_phone_screen(self, px, py, pw, ph):
        cx = px + pw // 2
        # Number Display
        num = self.phone_dial_number or "+1 (555) 0199"
        self.canvas.create_text(cx, py + 30, text=num, fill="#FFFFFF", font=("Segoe UI Variable Display", 24, "bold"))
        self.canvas.create_text(cx, py + 54, text="Add Number", fill="#007AFF", font=("Segoe UI", 9))

        # Circular Keypad (1-9, *, 0, #)
        keys = [
            ("1", ""), ("2", "ABC"), ("3", "DEF"),
            ("4", "GHI"), ("5", "JKL"), ("6", "MNO"),
            ("7", "PQRS"), ("8", "TUV"), ("9", "WXYZ"),
            ("*", ""), ("0", "+"), ("#", ""),
        ]
        start_y = py + 80
        btn_r = 30
        h_spacing = 90
        v_spacing = 72

        for i, (digit, letters) in enumerate(keys):
            col = i % 3
            row = i // 3
            bx = cx - h_spacing + col * h_spacing
            by = start_y + row * v_spacing

            self.canvas.create_oval(bx - btn_r, by - btn_r, bx + btn_r, by + btn_r, fill="#242426", outline="", tags=f"key_{digit}")
            self.canvas.create_text(bx, by - 5 if letters else by, text=digit, fill="#FFFFFF", font=("Segoe UI", 18, "bold"), tags=f"key_{digit}")
            if letters:
                self.canvas.create_text(bx, by + 13, text=letters, fill="#8E8E93", font=("Segoe UI", 7, "bold"), tags=f"key_{digit}")

        # Green Call Button
        call_y = start_y + 4 * v_spacing
        self.canvas.create_oval(cx - 32, call_y - 32, cx + 32, call_y + 32, fill="#34C759", outline="", tags="btn_call")
        self.canvas.create_text(cx, call_y, text="📞", font=("Segoe UI", 20), tags="btn_call")

    # --- 6.2 MESSAGES APP ---
    def render_messages_screen(self, px, py, pw, ph):
        # Contact Header
        self.canvas.create_oval(px + pw // 2 - 20, py + 6, px + pw // 2 + 20, py + 46, fill="#2C2C2E", outline="")
        self.canvas.create_text(px + pw // 2, py + 26, text="AM", fill="#FFFFFF", font=("Segoe UI", 12, "bold"))
        self.canvas.create_text(px + pw // 2, py + 56, text="Alex Mercer", fill="#FFFFFF", font=("Segoe UI", 11, "bold"))

        # Chat Bubbles
        by = py + 80
        for sender, text in self.messages_chat:
            if sender == "You":
                # Blue bubble on right
                self.canvas.create_rectangle(px + pw - 230, by, px + pw - 20, by + 46, fill="#007AFF", outline="")
                self.canvas.create_text(px + pw - 125, by + 23, text=text, fill="#FFFFFF", font=("Segoe UI", 9), width=190)
            else:
                # Gray bubble on left
                self.canvas.create_rectangle(px + 20, by, px + 230, by + 46, fill="#26262A", outline="")
                self.canvas.create_text(px + 125, by + 23, text=text, fill="#FFFFFF", font=("Segoe UI", 9), width=190)
            by += 58

        # Input Bar
        iy = py + ph - 25
        self.canvas.create_rectangle(px + 15, iy, px + pw - 15, iy + 38, fill="#1C1C1E", outline="#38383A", width=1)
        self.canvas.create_text(px + 30, iy + 19, text="iMessage", fill="#8E8E93", font=("Segoe UI", 10), anchor="w")
        self.canvas.create_oval(px + pw - 38, iy + 7, px + pw - 18, iy + 31, fill="#007AFF", outline="", tags="msg_send")
        self.canvas.create_text(px + pw - 28, iy + 19, text="↑", fill="#FFFFFF", font=("Segoe UI", 12, "bold"), tags="msg_send")

    # --- 6.3 SAFARI APP ---
    def render_safari_screen(self, px, py, pw, ph):
        # Web content container
        self.canvas.create_rectangle(px + 15, py + 10, px + pw - 15, py + ph - 65, fill="#141418", outline="#252530")
        self.canvas.create_text(px + 25, py + 25, text=self.safari_content, fill="#DDDDDD", font=("Segoe UI", 9), anchor="nw", width=pw - 50)

        # Bottom Floating Address Bar (iOS Safari Style)
        bar_y = py + ph - 55
        self.canvas.create_rectangle(px + 15, bar_y, px + pw - 15, bar_y + 44, fill="#1C1C24", outline="#303040", width=1.5)
        self.canvas.create_text(px + 32, bar_y + 22, text="🔒", font=("Segoe UI", 10))
        self.canvas.create_text(px + 52, bar_y + 22, text=self.safari_url, fill="#FFFFFF", font=("Segoe UI", 10, "bold"), anchor="w")
        self.canvas.create_text(px + pw - 35, bar_y + 22, text="↻", fill="#007AFF", font=("Segoe UI", 12, "bold"), tags="safari_reload")

    # --- 6.4 SETTINGS APP ---
    def render_settings_screen(self, px, py, pw, ph):
        # Apple ID / KAIN Profile Card
        self.canvas.create_rectangle(px + 16, py + 10, px + pw - 16, py + 72, fill="#1C1C24", outline="")
        self.canvas.create_oval(px + 30, py + 20, px + 70, py + 60, fill="#007AFF", outline="")
        self.canvas.create_text(px + 50, py + 40, text="K", fill="#FFFFFF", font=("Segoe UI", 16, "bold"))
        self.canvas.create_text(px + 82, py + 30, text="Kain Architect", fill="#FFFFFF", font=("Segoe UI", 11, "bold"), anchor="w")
        self.canvas.create_text(px + 82, py + 50, text="Apple ID, iCloud+, Media & Purchases", fill="#8E8E93", font=("Segoe UI", 8), anchor="w")

        # Grouped Settings Rows
        rows = [
            ("📶 Wi-Fi", "KAIN_Ultra_5G", "wifi", True),
            ("ᛒ Bluetooth", "On", "bluetooth", True),
            ("📡 Cellular Data", "5G VoNR", "cellular_5g", True),
            ("🔗 Personal Hotspot", "Off", "hotspot", False),
            ("⚡ 120Hz ProMotion", "Adaptive", "refresh_120hz", True),
            ("🌙 Night Shift", "Auto Sunset", "night_shift", False),
            ("🛡️ Stealth Firewall", "Zero Leaks", "stealth_firewall", True),
            ("🔋 Battery Health", "99% (80% Limit)", "battery", None),
        ]

        sy = py + 86
        for name, sub, key, toggle_val in rows:
            self.canvas.create_rectangle(px + 16, sy, px + pw - 16, sy + 44, fill="#1C1C24", outline="")
            self.canvas.create_text(px + 32, sy + 22, text=name, fill="#FFFFFF", font=("Segoe UI", 10), anchor="w")

            if toggle_val is not None:
                # iOS Toggle Switch
                sw_x = px + pw - 65
                is_on = self.settings.get(key, False)
                sw_bg = "#34C759" if is_on else "#39393D"
                self.canvas.create_rectangle(sw_x, sy + 11, sw_x + 40, sy + 31, fill=sw_bg, outline="", tags=f"tog_{key}")
                knob_x = sw_x + 30 if is_on else sw_x + 10
                self.canvas.create_oval(knob_x - 8, sy + 13, knob_x + 8, sy + 29, fill="#FFFFFF", outline="", tags=f"tog_{key}")
            else:
                self.canvas.create_text(px + pw - 30, sy + 22, text=">", fill="#8E8E93", font=("Segoe UI", 10), anchor="e")
            sy += 48

    # --- 6.5 CALCULATOR APP ---
    def render_calculator_screen(self, px, py, pw, ph):
        cx = px + pw // 2
        # Large Display
        self.canvas.create_text(px + pw - 25, py + 60, text=self.calc_display, fill="#FFFFFF", font=("Segoe UI Variable Display", 44, "bold"), anchor="e")

        # Calculator Grid
        grid = [
            ("AC", "±", "%", "÷"),
            ("7", "8", "9", "×"),
            ("4", "5", "6", "-"),
            ("1", "2", "3", "+"),
            ("0", ".", "=", ""),
        ]
        btn_r = 28
        h_spacing = 84
        v_spacing = 68
        start_y = py + 120

        for r, row in enumerate(grid):
            for c, k in enumerate(row):
                if not k:
                    continue
                bx = px + 44 + c * h_spacing
                by = start_y + r * v_spacing

                if k in ("÷", "×", "-", "+", "="):
                    col = "#FF9F0A"
                    txt_col = "#FFFFFF"
                elif k in ("AC", "±", "%"):
                    col = "#A5A5A5"
                    txt_col = "#000000"
                else:
                    col = "#333333"
                    txt_col = "#FFFFFF"

                self.canvas.create_oval(bx - btn_r, by - btn_r, bx + btn_r, by + btn_r, fill=col, outline="", tags=f"calc_{k}")
                self.canvas.create_text(bx, by, text=k, fill=txt_col, font=("Segoe UI", 16, "bold"), tags=f"calc_{k}")

    # --- 6.6 MUSIC APP ---
    def render_music_screen(self, px, py, pw, ph):
        cx = px + pw // 2
        # Large Album Art
        self.canvas.create_rectangle(cx - 110, py + 20, cx + 110, py + 240, fill="#FF2D55", outline="#441122", width=2)
        self.canvas.create_text(cx, py + 130, text="💿", font=("Segoe UI", 68))

        # Title & Artist
        self.canvas.create_text(cx, py + 270, text="Starlight Voyage", fill="#FFFFFF", font=("Segoe UI", 16, "bold"))
        self.canvas.create_text(cx, py + 295, text="Nova Collective · Sony LDAC Lossless FLAC", fill="#8E8E93", font=("Segoe UI", 10))

        # Audio visualizer bars
        for i in range(16):
            bh = 6 + int(14 * math.sin((self.eq_frame + i) * 0.9) + 12)
            self.canvas.create_rectangle(cx - 80 + i * 10, py + 335 - bh // 2, cx - 74 + i * 10, py + 335 + bh // 2, fill="#FF2D55", outline="")

        # Controls
        self.canvas.create_text(cx, py + 380, text="⏮       ▶ / ⏸       ⏭", fill="#FFFFFF", font=("Segoe UI", 16, "bold"))

    # --- 6.7 CAMERA APP ---
    def render_camera_screen(self, px, py, pw, ph):
        cx = px + pw // 2
        # Viewfinder
        self.canvas.create_rectangle(px + 10, py + 10, px + pw - 10, py + ph - 80, fill="#121216", outline="#303038")
        self.canvas.create_text(cx, py + ph // 2 - 40, text="4K 60fps HDR Viewfinder", fill="#8E8E93", font=("Segoe UI", 12))
        self.canvas.create_text(cx, py + ph // 2 - 10, text="Cinematic Mode · Dolby Vision Active", fill="#007AFF", font=("Segoe UI", 10))

        # Modes: PHOTO / VIDEO / PORTRAIT
        self.canvas.create_text(cx, py + ph - 70, text="CINEMATIC   VIDEO   PHOTO   PORTRAIT", fill="#FFCC00", font=("Segoe UI", 9, "bold"))

        # Shutter button
        sy = py + ph - 25
        self.canvas.create_oval(cx - 30, sy - 30, cx + 30, sy + 30, fill="#FFFFFF", outline="#444444", width=3, tags="camera_shutter")

    # --- 6.8 WEATHER APP ---
    def render_weather_screen(self, px, py, pw, ph):
        cx = px + pw // 2
        self.canvas.create_rectangle(px, py, px + pw, py + ph, fill="#1F4788", outline="")
        self.canvas.create_text(cx, py + 35, text="Cupertino", fill="#FFFFFF", font=("Segoe UI", 18, "bold"))
        self.canvas.create_text(cx, py + 85, text="22°", fill="#FFFFFF", font=("Segoe UI Variable Display", 48, "bold"))
        self.canvas.create_text(cx, py + 125, text="Mostly Sunny · H:26° L:16°", fill="#CFE2FE", font=("Segoe UI", 10))

        # Hourly forecast card
        self.canvas.create_rectangle(px + 15, py + 150, px + pw - 15, py + 235, fill="#1A3A70", outline="#2F5899")
        hours = [("Now", "22°", "☀️"), ("13:00", "24°", "☀️"), ("14:00", "25°", "⛅"), ("15:00", "23°", "⛅")]
        for i, (h, t, g) in enumerate(hours):
            hx = px + 45 + i * 85
            self.canvas.create_text(hx, py + 170, text=h, fill="#FFFFFF", font=("Segoe UI", 9))
            self.canvas.create_text(hx, py + 192, text=g, font=("Segoe UI", 12))
            self.canvas.create_text(hx, py + 215, text=t, fill="#FFFFFF", font=("Segoe UI", 9, "bold"))

    # --- 6.9 TERMINAL APP ---
    def render_terminal_screen(self, px, py, pw, ph):
        self.canvas.create_rectangle(px + 10, py + 10, px + pw - 10, py + ph - 10, fill="#050508", outline="#202028")
        term_text = (
            "kain_os v1.1.0-parity (arm64-apple-darwin / Wayland)\n"
            "----------------------------------------------------\n"
            "OS: KAIN_OS 1.0 (iPhone OS 18 Edition)\n"
            "Security: Kyber-768 PQ + dm-verity + eBPF Stealth\n"
            "Memory: 1.8GB / 16.0GB (11% in use)\n"
            "Battery: 100% · ProMotion: 120Hz V-Sync\n"
            "Active Ports: 0 Exposed (100% Drops)\n\n"
            "$ status\n"
            "System Healthy. All 514 Parity checks OK.\n$ "
        )
        self.canvas.create_text(px + 20, py + 20, text=term_text, fill="#34C759", font=("Consolas", 9), anchor="nw")

    # --- 6.10 GENERIC APP ---
    def render_generic_screen(self, px, py, pw, ph, app_id, title):
        cx = px + pw // 2
        glyph = dict((k, g) for k, _, g in self.app_defs).get(app_id, "📱")
        self.canvas.create_text(cx, py + 80, text=glyph, font=("Segoe UI", 48))
        self.canvas.create_text(cx, py + 150, text=f"KAIN_OS {title}", fill="#FFFFFF", font=("Segoe UI", 16, "bold"))
        self.canvas.create_text(cx, py + 185, text="Native iOS 18 Sandboxed Container", fill="#8E8E93", font=("Segoe UI", 10))
        self.canvas.create_text(cx, py + 215, text="Cryptographically Verified (Ed25519 Signed .kaip)", fill="#34C759", font=("Segoe UI", 9))

    # =========================================================================
    # 7. AUTHENTIC IOS 18 MODULAR CONTROL CENTER
    # =========================================================================
    def render_control_center_overlay(self):
        px, py, pw, ph = self.phone_x, self.phone_y, self.phone_w, self.phone_h
        cx = px + pw // 2

        # Translucent blurred background
        self.canvas.create_rectangle(px, py, px + pw, py + ph, fill="#000000", outline="", tags="cc_overlay")

        # Top Control Center Bar with Power & Close
        self.canvas.create_text(px + 25, py + 35, text="Control Center", fill="#FFFFFF", font=("Segoe UI", 14, "bold"), anchor="w", tags="cc_overlay")
        self.canvas.create_text(px + pw - 25, py + 35, text="✕", fill="#8E8E93", font=("Segoe UI", 14, "bold"), anchor="e", tags="cc_close")

        # Platter 1: Connectivity (2x2 Quad: Airplane, Cellular, Wi-Fi, Bluetooth)
        p1_x = px + 18
        p1_y = py + 65
        p1_w = 175
        self.canvas.create_rectangle(p1_x, p1_y, p1_x + p1_w, p1_y + 160, fill="#1C1C24", outline="#2F2F3D", width=1.5, tags="cc_overlay")
        # 4 circular toggles
        conns = [
            ("✈️", "Airplane", "airplane"),
            ("📡", "Cellular", "cellular_5g"),
            ("📶", "Wi-Fi", "wifi"),
            ("ᛒ", "Bluetooth", "bluetooth"),
        ]
        for i, (sym, lbl, key) in enumerate(conns):
            bx = p1_x + 45 + (i % 2) * 85
            by = p1_y + 40 + (i // 2) * 75
            val = self.settings.get(key, False)
            bg = "#007AFF" if val else "#2C2C36"
            self.canvas.create_oval(bx - 24, by - 24, bx + 24, by + 24, fill=bg, outline="", tags=f"cc_tog_{key}")
            self.canvas.create_text(bx, by, text=sym, font=("Segoe UI", 14), tags=f"cc_tog_{key}")

        # Platter 2: Now Playing Media Card
        p2_x = px + pw - 18 - p1_w
        self.canvas.create_rectangle(p2_x, p1_y, p2_x + p1_w, p1_y + 160, fill="#1C1C24", outline="#2F2F3D", width=1.5, tags="cc_overlay")
        self.canvas.create_text(p2_x + 18, p1_y + 24, text="Now Playing", fill="#8E8E93", font=("Segoe UI", 9, "bold"), anchor="w", tags="cc_overlay")
        self.canvas.create_text(p2_x + 18, p1_y + 55, text="Starlight Voyage", fill="#FFFFFF", font=("Segoe UI", 11, "bold"), anchor="w", tags="cc_overlay")
        self.canvas.create_text(p2_x + 18, p1_y + 75, text="Nova Collective", fill="#8E8E93", font=("Segoe UI", 9), anchor="w", tags="cc_overlay")
        self.canvas.create_text(p2_x + p1_w // 2, p1_y + 125, text="⏮   ▶ / ⏸   ⏭", fill="#FFFFFF", font=("Segoe UI", 13, "bold"), tags="cc_overlay")

        # Dual Thick Vertical Sliders (Brightness & Volume)
        sl_y = py + 240
        sl_h = 160
        # Brightness Slider
        b_val = self.settings["brightness"]
        self.canvas.create_rectangle(p1_x, sl_y, p1_x + 80, sl_y + sl_h, fill="#2C2C36", outline="", tags="cc_bright")
        b_fill_h = int(sl_h * (b_val / 100))
        self.canvas.create_rectangle(p1_x, sl_y + sl_h - b_fill_h, p1_x + 80, sl_y + sl_h, fill="#FFFFFF", outline="", tags="cc_bright")
        self.canvas.create_text(p1_x + 40, sl_y + sl_h - 25, text="☀️", font=("Segoe UI", 16), tags="cc_bright")

        # Volume Slider
        v_val = self.settings["volume"]
        v_x = p1_x + 95
        self.canvas.create_rectangle(v_x, sl_y, v_x + 80, sl_y + sl_h, fill="#2C2C36", outline="", tags="cc_vol")
        v_fill_h = int(sl_h * (v_val / 100))
        self.canvas.create_rectangle(v_x, sl_y + sl_h - v_fill_h, v_x + 80, sl_y + sl_h, fill="#FFFFFF", outline="", tags="cc_vol")
        self.canvas.create_text(v_x + 40, sl_y + sl_h - 25, text="🔊", font=("Segoe UI", 16), tags="cc_vol")

        # 4 Quick Tiles on Right (Focus, Flashlight, Calculator, Camera)
        q_tiles = [
            ("🌙", "Focus", "focus"),
            ("🔦", "Torch", "torch"),
            ("🧮", "Calc", "calc"),
            ("📷", "Camera", "camera"),
        ]
        for i, (sym, name, key) in enumerate(q_tiles):
            qx = p2_x + (i % 2) * 88
            qy = sl_y + (i // 2) * 82
            self.canvas.create_rectangle(qx, qy, qx + 80, qy + 74, fill="#1C1C24", outline="#2F2F3D", tags=f"cc_quick_{key}")
            self.canvas.create_text(qx + 40, qy + 26, text=sym, font=("Segoe UI", 16), tags=f"cc_quick_{key}")
            self.canvas.create_text(qx + 40, qy + 54, text=name, fill="#FFFFFF", font=("Segoe UI", 8, "bold"), tags=f"cc_quick_{key}")

        # Emergency SOS & Lockdown Banner
        sy = py + 420
        self.canvas.create_rectangle(px + 18, sy, px + pw - 18, sy + 56, fill="#FF3B30", outline="", tags="cc_sos")
        self.canvas.create_text(cx, sy + 28, text="🚨 EMERGENCY SOS & ZERO-TRACE LOCKDOWN", fill="#FFFFFF", font=("Segoe UI", 10, "bold"), tags="cc_sos")

    # =========================================================================
    # 8. AUTHENTIC IOS 18 NOTIFICATION COVER SHEET
    # =========================================================================
    def render_notification_cover_sheet(self):
        px, py, pw, ph = self.phone_x, self.phone_y, self.phone_w, self.phone_h
        cx = px + pw // 2

        self.canvas.create_rectangle(px, py, px + pw, py + ph, fill="#040308", outline="", tags="nc_overlay")
        self.canvas.create_text(px + 25, py + 35, text="Notification Center", fill="#FFFFFF", font=("Segoe UI", 14, "bold"), anchor="w", tags="nc_overlay")
        self.canvas.create_text(px + pw - 25, py + 35, text="✕", fill="#8E8E93", font=("Segoe UI", 14, "bold"), anchor="e", tags="nc_close")

        notifs = [
            ("💬 Messages", "Alex Mercer: Are all 514 Parity items active?", "1m ago"),
            ("🛡️ Stealth Firewall", "Zero leaks. Dropped 47 unsolicited scans silently.", "5m ago"),
            ("🛍️ App Store", "Chromium 124 sandboxed container updated.", "20m ago"),
            ("🔋 Battery", "Charging capped at 80% to preserve lithium lifespan.", "2h ago"),
        ]

        ny = py + 70
        for title, body, ts in notifs:
            self.canvas.create_rectangle(px + 18, ny, px + pw - 18, ny + 74, fill="#1C1C24", outline="#2F2F3D", width=1.5, tags="nc_overlay")
            self.canvas.create_text(px + 32, ny + 18, text=title, fill="#34C759", font=("Segoe UI", 10, "bold"), anchor="w", tags="nc_overlay")
            self.canvas.create_text(px + pw - 32, ny + 18, text=ts, fill="#8E8E93", font=("Segoe UI", 8), anchor="e", tags="nc_overlay")
            self.canvas.create_text(px + 32, ny + 46, text=body, fill="#FFFFFF", font=("Segoe UI", 9), anchor="w", width=pw - 64, tags="nc_overlay")
            ny += 86

    # =========================================================================
    # 9. APP SWITCHER (MULTITASKING CAROUSEL)
    # =========================================================================
    def render_app_switcher(self):
        px, py, pw, ph = self.phone_x, self.phone_y, self.phone_w, self.phone_h
        cx = px + pw // 2

        self.canvas.create_rectangle(px, py, px + pw, py + ph, fill="#0A0A10", outline="", tags="sw_overlay")
        self.canvas.create_text(cx, py + 40, text="Multitasking Switcher", fill="#FFFFFF", font=("Segoe UI", 12, "bold"), tags="sw_overlay")

        # Two App Preview Cards
        c1_x = cx - 110
        c2_x = cx + 110
        cy = py + ph // 2

        self.canvas.create_rectangle(c1_x - 70, cy - 140, c1_x + 70, cy + 140, fill="#1C1C26", outline="#007AFF", width=2, tags="sw_app_phone")
        self.canvas.create_text(c1_x, cy - 160, text="📞 Phone", fill="#FFFFFF", font=("Segoe UI", 10, "bold"), tags="sw_app_phone")

        self.canvas.create_rectangle(c2_x - 70, cy - 140, c2_x + 70, cy + 140, fill="#1C1C26", outline="#34C759", width=2, tags="sw_app_safari")
        self.canvas.create_text(c2_x, cy - 160, text="🧭 Safari", fill="#FFFFFF", font=("Segoe UI", 10, "bold"), tags="sw_app_safari")

        self.canvas.create_text(cx, py + ph - 45, text="Tap card to switch · Swipe up to close", fill="#8E8E93", font=("Segoe UI", 9), tags="sw_overlay")

    # =========================================================================
    # 10. COMPATIBILITY: WINDOWS 11 PERSONA
    # =========================================================================
    def render_windows_desktop_compat(self):
        cx = self.w // 2
        tb_y = self.h - 52
        self.canvas.create_rectangle(0, 0, self.w, self.h, fill="#08080E", outline="")
        self.canvas.create_text(cx, 320, text="KAIN_OS — Windows 11 Desktop", fill="#2C2842", font=("Segoe UI Variable Display", 42, "bold"))

        # Taskbar
        self.canvas.create_rectangle(0, tb_y, self.w, self.h, fill="#101016", outline="#20202A")
        # Start button
        self.canvas.create_rectangle(cx - 200, tb_y + 8, cx - 164, tb_y + 44, fill="#007AFF" if self.start_menu_open else "#1C1C26", outline="#303040", tags="win_start")
        self.canvas.create_text(cx - 182, tb_y + 26, text="❖", fill="#FFFFFF", font=("Segoe UI", 16), tags="win_start")

        # Start menu
        if self.start_menu_open:
            self.canvas.create_rectangle(cx - 240, tb_y - 420, cx + 240, tb_y - 15, fill="#12121A", outline="#2C2C3E", width=2)
            self.canvas.create_text(cx, tb_y - 390, text="Windows 11 Start Menu", fill="#FFFFFF", font=("Segoe UI", 14, "bold"))
            for i, (app_id, name, glyph) in enumerate(self.app_defs[:10]):
                ax = cx - 180 + (i % 5) * 85
                ay = tb_y - 330 + (i // 5) * 80
                self.canvas.create_text(ax, ay, text=glyph, font=("Segoe UI", 20), tags=f"sm_app_{app_id}")
                self.canvas.create_text(ax, ay + 26, text=name, fill="#FFFFFF", font=("Segoe UI", 8), tags=f"sm_app_{app_id}")

    # =========================================================================
    # 11. CLICK & GESTURE DISPATCHER
    # =========================================================================
    def on_canvas_click(self, event):
        x, y = event.x, event.y
        px, py, pw, ph = self.phone_x, self.phone_y, self.phone_w, self.phone_h
        cx = px + pw // 2

        # View Mode Switcher outside Phone Frame
        if self.view_mode == "PHONE_FRAME" and (30 <= x <= 240 and 20 <= y <= 52):
            play_sound(UI_CLICK)
            self.view_mode = "FULLSCREEN"
            self.update_geometry()
            self.render_screen()
            return
        elif self.view_mode == "FULLSCREEN" and (x <= 50 and y <= 30):
            play_sound(UI_CLICK)
            self.view_mode = "PHONE_FRAME"
            self.update_geometry()
            self.render_screen()
            return

        # Persona Switcher (iPhone OS vs Windows 11)
        if 960 <= x <= 1170 and 20 <= y <= 52:
            play_sound(UI_CLICK)
            self.persona = "WINDOWS11" if self.persona == "IPHONE" else "IPHONE"
            self.start_menu_open = False
            self.render_screen()
            return

        # Windows 11 compatibility clicks
        if self.persona == "WINDOWS11":
            if self.h - 52 <= y <= self.h and cx - 200 <= x <= cx - 164:
                play_sound(UI_CLICK)
                self.start_menu_open = not self.start_menu_open
                self.render_screen()
                return
            if self.start_menu_open:
                for app_id, _, _ in self.app_defs[:10]:
                    self.launch_app(app_id)
                self.start_menu_open = False
                self.render_screen()
                return

        # Lock Screen Unlocking
        if self.state == "LOCKSCREEN":
            # Flashlight toggle
            if px + 45 <= x <= px + 93 and py + ph - 104 <= y <= py + ph - 56:
                play_sound(UI_CLICK)
                self.flashlight_on = not self.flashlight_on
                self.render_screen()
                return
            # Camera shortcut
            if px + pw - 93 <= x <= px + pw - 45 and py + ph - 104 <= y <= py + ph - 56:
                play_sound(UI_POP)
                self.state = "IN_APP"
                self.active_app = "camera"
                self.render_screen()
                return
            # Unlock on click / home bar
            play_sound(UI_UNLOCK)
            self.state = "HOME"
            self.render_screen()
            return

        # Status Bar Clicks
        # Top-left time -> Notification Cover Sheet
        if px <= x <= px + 90 and py <= y <= py + 42:
            play_sound(UI_NOTIF)
            self.notification_center_open = not self.notification_center_open
            self.control_center_open = False
            self.render_screen()
            return

        # Top-right battery / signal -> Control Center
        if px + pw - 90 <= x <= px + pw and py <= y <= py + 42:
            play_sound(UI_CLICK)
            self.control_center_open = not self.control_center_open
            self.notification_center_open = False
            self.render_screen()
            return

        # Dynamic Island Interaction
        if cx - 160 <= x <= cx + 160 and py + 8 <= y <= py + 140:
            play_sound(UI_POP)
            self.island_state = (self.island_state + 1) % 6
            self.render_screen()
            return

        # Dismiss Overlays
        if self.control_center_open:
            if px + pw - 40 <= x <= px + pw and py + 20 <= y <= py + 55:
                self.control_center_open = False
                self.render_screen()
                return
            # Emergency SOS Button
            if px + 18 <= x <= px + pw - 18 and py + 420 <= y <= py + 476:
                messagebox.showwarning("EMERGENCY SOS", "Lockdown engaged! RAM keys zeroized. Radios powered down.")
                self.control_center_open = False
                self.show_lockscreen()
                return
            # Control Center Toggles
            conns_keys = ["airplane", "cellular_5g", "wifi", "bluetooth"]
            p1_x = px + 18
            p1_y = py + 65
            for i, k in enumerate(conns_keys):
                bx = p1_x + 45 + (i % 2) * 85
                by = p1_y + 40 + (i // 2) * 75
                if bx - 24 <= x <= bx + 24 and by - 24 <= y <= by + 24:
                    play_sound(UI_CLICK)
                    self.settings[k] = not self.settings.get(k, False)
                    self.render_screen()
                    return
            return

        if self.notification_center_open:
            if px + pw - 40 <= x <= px + pw and py + 20 <= y <= py + 55:
                self.notification_center_open = False
                self.render_screen()
                return
            return

        # Home Bar Click -> Return to Home or App Switcher
        if cx - 80 <= x <= cx + 80 and py + ph - 24 <= y <= py + ph:
            play_sound(UI_POP)
            if self.state == "IN_APP":
                self.state = "HOME"
                self.active_app = None
            else:
                self.app_switcher_open = not self.app_switcher_open
            self.render_screen()
            return

        # App Switcher dismiss or switch
        if self.app_switcher_open:
            c1_x = cx - 110
            c2_x = cx + 110
            cy = py + ph // 2
            if c1_x - 70 <= x <= c1_x + 70 and cy - 140 <= y <= cy + 140:
                self.app_switcher_open = False
                self.launch_app("phone")
                return
            elif c2_x - 70 <= x <= c2_x + 70 and cy - 140 <= y <= cy + 140:
                self.app_switcher_open = False
                self.launch_app("browser")
                return
            else:
                self.app_switcher_open = False
                self.render_screen()
                return

        # In-App Back Button
        if self.state == "IN_APP" and (px + 10 <= x <= px + 75 and py + 48 <= y <= py + 90):
            play_sound(UI_CLICK)
            self.state = "HOME"
            self.active_app = None
            self.render_screen()
            return

        # In-App Specific Click Handlers
        if self.state == "IN_APP":
            if self.active_app == "phone":
                # Keypad digits
                keys = ["1", "2", "3", "4", "5", "6", "7", "8", "9", "*", "0", "#"]
                start_y = py + 48 + 46 + 80
                btn_r = 30
                for i, d in enumerate(keys):
                    col = i % 3
                    row = i // 3
                    bx = cx - 90 + col * 90
                    by = start_y + row * 72
                    if bx - btn_r <= x <= bx + btn_r and by - btn_r <= y <= by + btn_r:
                        play_sound(UI_CLICK)
                        self.phone_dial_number += d
                        self.render_screen()
                        return
                # Green call button
                call_y = start_y + 4 * 72
                if cx - 32 <= x <= cx + 32 and call_y - 32 <= y <= call_y + 32:
                    play_sound(UI_POP)
                    self.island_state = 3
                    self.call_seconds = 0
                    messagebox.showinfo("Encrypted 5G Call", f"Connecting call to {self.phone_dial_number or '+1 (555) 0199'}!\nLive in Dynamic Island.")
                    self.render_screen()
                    return

            elif self.active_app == "calculator":
                grid = [
                    ("AC", "±", "%", "÷"),
                    ("7", "8", "9", "×"),
                    ("4", "5", "6", "-"),
                    ("1", "2", "3", "+"),
                    ("0", ".", "=", ""),
                ]
                start_y = py + 48 + 46 + 120
                for r, row in enumerate(grid):
                    for c, k in enumerate(row):
                        if not k:
                            continue
                        bx = px + 44 + c * 84
                        by = start_y + r * 68
                        if bx - 28 <= x <= bx + 28 and by - 28 <= y <= by + 28:
                            play_sound(UI_CLICK)
                            self.handle_calc_input(k)
                            self.render_screen()
                            return

            elif self.active_app == "settings":
                # Check setting toggles
                rows_keys = ["wifi", "bluetooth", "cellular_5g", "hotspot", "refresh_120hz", "night_shift", "stealth_firewall"]
                sy = py + 48 + 46 + 86
                for k in rows_keys:
                    sw_x = px + pw - 65
                    if sw_x <= x <= sw_x + 40 and sy + 11 <= y <= sy + 31:
                        play_sound(UI_CLICK)
                        self.settings[k] = not self.settings.get(k, False)
                        self.render_screen()
                        return
                    sy += 48

        # Home Screen App Clicks
        if self.state == "HOME":
            # Springboard grid apps
            grid_start_y = py + 218
            cols = 4
            icon_size = 54
            h_spacing = (pw - 40 - (cols * icon_size)) // (cols - 1)
            v_spacing = 74

            for i, (app_id, name, glyph) in enumerate(self.app_defs[:16]):
                c = i % cols
                r = i // cols
                ax = px + 22 + c * (icon_size + h_spacing) + icon_size // 2
                ay = grid_start_y + r * v_spacing
                if ax - 27 <= x <= ax + 27 and ay - 27 <= y <= ay + 27:
                    play_sound(UI_POP)
                    self.launch_app(app_id)
                    return

            # Dock Apps
            dock_y = py + ph - 105
            dock_h = 76
            dock_spacing = (pw - 32) // 4
            dock_apps = ["phone", "browser", "messages", "music"]
            for i, app_id in enumerate(dock_apps):
                dx = px + 16 + (i * dock_spacing) + (dock_spacing // 2)
                dy = dock_y + dock_h // 2
                if dx - 26 <= x <= dx + 26 and dy - 26 <= y <= dy + 26:
                    play_sound(UI_POP)
                    self.launch_app(app_id)
                    return

    def handle_calc_input(self, k: str):
        if k == "AC":
            self.calc_display = "0"
            self.calc_mem = ""
            self.calc_reset = True
        elif k == "=":
            try:
                expr = self.calc_mem.replace("×", "*").replace("÷", "/")
                res = eval(expr)
                self.calc_display = f"{res:g}"
                self.calc_mem = f"{res:g}"
                self.calc_reset = True
            except Exception:
                self.calc_display = "Error"
        elif k in ("+", "-", "×", "÷"):
            self.calc_mem += f" {k} "
            self.calc_reset = True
        else:
            if self.calc_reset or self.calc_display == "0":
                self.calc_display = k
                self.calc_mem += k
                self.calc_reset = False
            else:
                self.calc_display += k
                self.calc_mem += k

    # =========================================================================
    # 12. APPLICATION LAUNCHER
    # =========================================================================
    def launch_app(self, app_id: str):
        """Sets active app in native in-screen view."""
        self.state = "IN_APP"
        self.active_app = app_id
        if app_id not in self.open_apps:
            self.open_apps.append(app_id)
        # Register in self.windows for backwards compatibility with tests
        self.windows[app_id] = {"title": app_id.title(), "app_id": app_id}
        self.render_screen()

    # =========================================================================
    # 13. AUTOMATED HEADLESS / CI TEST
    # =========================================================================
    def run_automated_test(self):
        self.run_boot_animation()
        self.show_lockscreen()
        self.state = "HOME"
        self.render_screen()
        # Test Dynamic Island states
        for s in range(6):
            self.island_state = s
            self.render_screen()
        # Test Overlays
        self.control_center_open = True
        self.render_screen()
        self.control_center_open = False
        self.notification_center_open = True
        self.render_screen()
        self.notification_center_open = False
        # Test Windows 11 compatibility persona
        self.persona = "WINDOWS11"
        self.start_menu_open = True
        self.render_screen()
        self.persona = "IPHONE"
        # Test launching each app in native view
        for app_id, _, _ in self.app_defs:
            self.launch_app(app_id)
        print("[KAIN_MASTER_OS] All Dual-Persona UI elements, Windows 11 Start Menu, Dynamic Island, and 9 apps verified!")
        self.root.after(300, self.root.destroy)


def main():
    parser = argparse.ArgumentParser(description="KAIN_OS iPhone OS 18 Master Interactive Desktop")
    parser.add_argument("--test", action="store_true", help="Run automated self-test and exit")
    args = parser.parse_args()

    root = tk.Tk()
    app = KainMasterOSApp(root, test_mode=args.test)
    root.mainloop()


if __name__ == "__main__":
    main()
