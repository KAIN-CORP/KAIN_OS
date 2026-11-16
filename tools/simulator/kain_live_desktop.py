#!/usr/bin/env python3
"""
kain_live_desktop.py — KAIN_OS Interactive Live Desktop & Simulation Environment
Apache-2.0 | KAIN_OS Project

Runs a live interactive window directly on Windows/Linux desktop:
  1. Section 27 "Typewriter" boot animation with audio chime and pulsing underscore.
  2. Dissolves to the KAIN_OS Lock Screen (PIN / Biometric unlock).
  3. Interactive KAIN_OS Obsidian v3 Desktop & Tablet Interface:
     - Dynamic Island: morphs between Compact, Lossless Music, Encrypted Call, Face ID.
     - iOS-style Glass Control Center: Wi-Fi 6E, Bluetooth LDAC, 5G, Hotspot, Brightness, Volume, Lockdown.
     - Grouped Notification Center: System alerts, VPN status, SIM VoNR carrier messages.
     - Real Interactive Apps: Chrome Browser, System Settings, Phone & SMS, KAIN Store, Terminal, Files, Hardware Boot Guide.
  4. Supports --test mode for automated CI/CD verification without human interaction.
"""

import os
import sys
import time
import argparse
import tkinter as tk
from tkinter import messagebox, ttk
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
AUDIO_CHIME = ROOT_DIR / "media" / "audio" / "boot" / "boot_chime.wav"

try:
    import winsound
except ImportError:
    winsound = None


class KainLiveDesktopApp:
    def __init__(self, root, test_mode: bool = False):
        self.root = root
        self.test_mode = test_mode
        self.root.title("KAIN_OS 1.0 — Obsidian v3 Live Desktop Environment")
        self.w = 1100
        self.h = 720
        self.root.geometry(f"{self.w}x{self.h}+80+40")
        self.root.configure(bg="#000000")
        self.root.resizable(False, False)

        self.canvas = tk.Canvas(self.root, width=self.w, height=self.h, bg="#000000", highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)

        self.state = "BOOT" # "BOOT", "LOCKSCREEN", "DESKTOP"
        self.boot_step = 0
        self.island_state = 0 # 0=Compact, 1=Music, 2=Active Call, 3=FaceID Check
        self.control_center_open = False
        self.notification_center_open = False
        
        # Interactive settings state
        self.settings = {
            "wifi": True,
            "bluetooth": True,
            "cellular_5g": True,
            "hotspot": False,
            "tor_vpn": True,
            "refresh_120hz": True,
            "brightness": 85,
            "volume": 70,
            "dark_mode": True
        }

        # Bind user inputs
        self.canvas.bind("<Button-1>", self.on_canvas_click)

        # Start boot sequence
        if self.test_mode:
            self.run_automated_test()
        else:
            self.run_boot_animation()

    # =========================================================================
    # 1. BOOT SEQUENCE ("TYPEWRITER")
    # =========================================================================
    def run_boot_animation(self):
        self.canvas.delete("all")
        cx, cy = self.w // 2, self.h // 2

        if self.boot_step == 0:
            # 0.2s White point of light
            self.canvas.create_oval(cx - 3, cy - 3, cx + 3, cy + 3, fill="#FFFFFF", outline="")
            self.boot_step += 1
            self.root.after(600, self.run_boot_animation)

        elif 1 <= self.boot_step <= 7:
            # Monospace typewriter animation "kain_os"
            text_map = ["k", "ka", "kai", "kain", "kain_", "kain_o", "kain_os"]
            curr_text = text_map[self.boot_step - 1]
            self.canvas.create_text(cx, cy - 10, text=curr_text, fill="#FFFFFF", font=("Consolas", 42, "bold"))
            self.boot_step += 1
            self.root.after(180, self.run_boot_animation)

        elif self.boot_step == 8:
            # Subtitle "by KAIN CORP"
            self.canvas.create_text(cx, cy - 10, text="kain_os", fill="#FFFFFF", font=("Consolas", 42, "bold"))
            self.canvas.create_text(cx, cy + 45, text="by KAIN CORP", fill="#666677", font=("Segoe UI", 14))
            self.boot_step += 1
            self.root.after(500, self.run_boot_animation)

        elif self.boot_step == 9:
            # Accent bloom and chime sound
            self.canvas.create_oval(cx - 130, cy - 65, cx + 130, cy + 65, outline="#4A3399", width=2)
            self.canvas.create_text(cx, cy - 10, text="kain_os", fill="#7C5CFF", font=("Consolas", 44, "bold"))
            self.canvas.create_text(cx, cy + 45, text="by KAIN CORP", fill="#8888AA", font=("Segoe UI", 14))
            
            # Play chime sound
            if winsound and AUDIO_CHIME.exists():
                try:
                    winsound.PlaySound(str(AUDIO_CHIME), winsound.SND_FILENAME | winsound.SND_ASYNC)
                except Exception:
                    pass

            self.boot_step += 1
            self.root.after(1000, self.show_lockscreen)

    # =========================================================================
    # 2. LOCK SCREEN
    # =========================================================================
    def show_lockscreen(self):
        self.state = "LOCKSCREEN"
        self.canvas.delete("all")
        cx = self.w // 2

        # Wallpaper subtle gradient
        self.canvas.create_rectangle(0, 0, self.w, self.h, fill="#08080C", outline="")
        
        # Clock & Date
        self.canvas.create_text(cx, 130, text="09:41", fill="#FFFFFF", font=("Segoe UI", 68, "bold"))
        self.canvas.create_text(cx, 210, text="Monday, 16 November · KAIN_OS Secure", fill="#8888AA", font=("Segoe UI", 16))

        # Unlock Pad / Button
        self.canvas.create_rectangle(cx - 160, 410, cx + 160, 475, fill="#181824", outline="#7C5CFF", width=2)
        self.canvas.create_text(cx, 442, text="🔓 Click to Unlock Desktop", fill="#FFFFFF", font=("Segoe UI", 15, "bold"))

        # Biometric indicator
        self.canvas.create_text(cx, 520, text="👆 Ultrasonic Fingerprint & 3D Face ID Active", fill="#666688", font=("Segoe UI", 12))
        self.canvas.create_text(cx, 550, text="Security: AES-256-XTS LUKS2 Vault Encrypted", fill="#444455", font=("Segoe UI", 10))

    # =========================================================================
    # 3. INTERACTIVE DESKTOP
    # =========================================================================
    def show_desktop(self):
        self.state = "DESKTOP"
        self.canvas.delete("all")

        # Background (Pure OLED Black with subtle ambient ring)
        self.canvas.create_rectangle(0, 0, self.w, self.h, fill="#050508", outline="")
        cx = self.w // 2
        self.canvas.create_oval(cx - 200, 210, cx + 200, 490, outline="#141122", width=2)
        self.canvas.create_text(cx, 315, text="KAIN_OS", fill="#1A162B", font=("Segoe UI", 52, "bold"))
        self.canvas.create_text(cx, 370, text="Obsidian v3 · Privacy & Performance Redefined", fill="#383452", font=("Segoe UI", 13))

        # Top Status Bar
        self.canvas.create_rectangle(0, 0, self.w, 48, fill="#0D0D12", outline="#1E1E26")
        self.canvas.create_text(45, 24, text="KAIN_OS 1.0", fill="#FFFFFF", font=("Segoe UI", 13, "bold"))
        
        # Status icons
        tor_status = "🛡️ Tor" if self.settings["tor_vpn"] else "⚠️ Clear"
        wifi_status = "📶 6E" if self.settings["wifi"] else "📶 Off"
        self.canvas.create_text(self.w - 200, 24, text=f"{wifi_status} · {tor_status} · 100% 🔋", fill="#8888AA", font=("Segoe UI", 11))
        
        # Notification Bell Icon (Top Right)
        self.canvas.create_rectangle(self.w - 110, 8, self.w - 68, 40, fill="#161622", outline="#303045")
        self.canvas.create_text(self.w - 89, 24, text="🔔 3", fill="#FFFFFF", font=("Segoe UI", 11, "bold"))

        # Control Center Icon (Top Right)
        self.canvas.create_rectangle(self.w - 60, 8, self.w - 16, 40, fill="#1A1A26", outline="#7C5CFF")
        self.canvas.create_text(self.w - 38, 24, text="⚙️", font=("Segoe UI", 13))

        # =====================================================================
        # DYNAMIC ISLAND PILL (Top Center)
        # =====================================================================
        if self.island_state == 0:
            # State 0: Compact Capsule
            self.canvas.create_rectangle(cx - 80, 8, cx + 80, 40, fill="#000000", outline="#7C5CFF", width=2, tags="island")
            self.canvas.create_oval(cx - 60, 20, cx - 52, 28, fill="#7C5CFF", outline="")
            self.canvas.create_text(cx - 15, 24, text="KAIN PILL", fill="#FFFFFF", font=("Segoe UI", 11, "bold"), tags="island")
            self.canvas.create_oval(cx + 52, 20, cx + 60, 28, fill="#44FF88", outline="") # Green mic indicator

        elif self.island_state == 1:
            # State 1: Expanded Lossless Music Player
            self.canvas.create_rectangle(cx - 200, 8, cx + 200, 140, fill="#000000", outline="#7C5CFF", width=2, tags="island")
            self.canvas.create_rectangle(cx - 180, 22, cx - 125, 77, fill="#1E1E2C", outline="#7C5CFF", tags="island")
            self.canvas.create_text(cx - 152, 50, text="🎵", font=("Segoe UI", 22), tags="island")
            self.canvas.create_text(cx - 110, 38, text="Starlight Voyage · 24-bit FLAC", fill="#FFFFFF", font=("Segoe UI", 13, "bold"), anchor="w", tags="island")
            self.canvas.create_text(cx - 110, 58, text="Nova Collective (Sony LDAC 990kbps)", fill="#8888AA", font=("Segoe UI", 11), anchor="w", tags="island")
            # Waveform visualizer
            for i in range(12):
                h = 10 + (i % 4) * 8
                self.canvas.create_rectangle(cx + 80 + i * 8, 55 - h // 2, cx + 84 + i * 8, 55 + h // 2, fill="#7C5CFF", outline="", tags="island")
            self.canvas.create_text(cx, 110, text="⏮   ⏸   ⏭   📶 Cast: Sony WH-1000XM5", fill="#FFFFFF", font=("Segoe UI", 12, "bold"), tags="island")

        elif self.island_state == 2:
            # State 2: Active Encrypted Call
            self.canvas.create_rectangle(cx - 190, 8, cx + 190, 110, fill="#000000", outline="#44FF88", width=2, tags="island")
            self.canvas.create_oval(cx - 165, 26, cx - 135, 56, fill="#44FF88", outline="", tags="island")
            self.canvas.create_text(cx - 150, 41, text="📞", font=("Segoe UI", 14), tags="island")
            self.canvas.create_text(cx - 120, 34, text="Alex Mercer · +1-555-0199", fill="#FFFFFF", font=("Segoe UI", 13, "bold"), anchor="w", tags="island")
            self.canvas.create_text(cx - 120, 54, text="Kyber-768 Post-Quantum E2EE (02:45)", fill="#44FF88", font=("Segoe UI", 11), anchor="w", tags="island")
            self.canvas.create_text(cx + 120, 44, text="🛑 End", fill="#FF4455", font=("Segoe UI", 12, "bold"), tags="island")

        elif self.island_state == 3:
            # State 3: 3D Face ID Authentication Checkmark
            self.canvas.create_rectangle(cx - 140, 8, cx + 140, 68, fill="#000000", outline="#44FF88", width=2, tags="island")
            self.canvas.create_oval(cx - 110, 18, cx - 74, 54, fill="#122A1E", outline="#44FF88", width=2, tags="island")
            self.canvas.create_text(cx - 92, 36, text="✓", fill="#44FF88", font=("Segoe UI", 16, "bold"), tags="island")
            self.canvas.create_text(cx - 60, 36, text="Face ID Verified", fill="#FFFFFF", font=("Segoe UI", 13, "bold"), anchor="w", tags="island")

        # =====================================================================
        # BOTTOM DOCK BAR & APPS
        # =====================================================================
        dock_y = self.h - 96
        self.canvas.create_rectangle(cx - 320, dock_y, cx + 320, dock_y + 76, fill="#0F0F16", outline="#252535", width=2)

        self.apps = [
            ("🌐", "Chrome", cx - 265, dock_y + 38),
            ("📁", "Files", cx - 180, dock_y + 38),
            ("⚙️", "Settings", cx - 95, dock_y + 38),
            ("📞", "Phone", cx - 10, dock_y + 38),
            ("🛍️", "Store", cx + 75, dock_y + 38),
            ("💻", "Terminal", cx + 160, dock_y + 38),
            ("⚡", "Install/Boot", cx + 245, dock_y + 38)
        ]

        for icon, label, ax, ay in self.apps:
            self.canvas.create_rectangle(ax - 28, ay - 28, ax + 28, ay + 28, fill="#191924", outline="#2F2F42", tags=f"app_{label}")
            self.canvas.create_text(ax, ay, text=icon, font=("Segoe UI", 18), tags=f"app_{label}")

        # Render drawables if toggled open
        if self.control_center_open:
            self.render_control_center_drawer()
        if self.notification_center_open:
            self.render_notification_center_drawer()

    # =========================================================================
    # CONTROL CENTER DRAWER
    # =========================================================================
    def render_control_center_drawer(self):
        cc_w, cc_h = 340, 520
        cc_x, cc_y = self.w - cc_w - 20, 54
        self.canvas.create_rectangle(cc_x, cc_y, cc_x + cc_w, cc_y + cc_h, fill="#101018", outline="#7C5CFF", width=2, tags="cc")
        self.canvas.create_text(cc_x + 20, cc_y + 24, text="Control Center", fill="#FFFFFF", font=("Segoe UI", 15, "bold"), anchor="w", tags="cc")
        self.canvas.create_text(cc_x + cc_w - 20, cc_y + 24, text="×", fill="#8888AA", font=("Segoe UI", 16, "bold"), anchor="e", tags="cc_close")

        # 6 Toggles
        toggles = [
            ("📶 Wi-Fi 6E", self.settings["wifi"], "wifi"),
            ("ᛒ Bluetooth", self.settings["bluetooth"], "bluetooth"),
            ("📡 5G VoNR", self.settings["cellular_5g"], "cellular_5g"),
            ("🔗 Hotspot", self.settings["hotspot"], "hotspot"),
            ("🛡️ Tor VPN", self.settings["tor_vpn"], "tor_vpn"),
            ("⚡ 120Hz Hz", self.settings["refresh_120hz"], "refresh_120hz")
        ]
        for i, (name, val, key) in enumerate(toggles):
            tx = cc_x + 20 + (i % 2) * 155
            ty = cc_y + 55 + (i // 2) * 55
            bg_col = "#7C5CFF" if val else "#242436"
            fg_col = "#FFFFFF" if val else "#888899"
            self.canvas.create_rectangle(tx, ty, tx + 145, ty + 46, fill=bg_col, outline="", tags=f"toggle_{key}")
            self.canvas.create_text(tx + 72, ty + 23, text=name, fill=fg_col, font=("Segoe UI", 11, "bold"), tags=f"toggle_{key}")

        # Sliders
        b_val = self.settings["brightness"]
        self.canvas.create_text(cc_x + 20, cc_y + 240, text=f"☀️ Brightness: {b_val}% (ProMotion Adaptive)", fill="#FFFFFF", font=("Segoe UI", 11), anchor="w", tags="cc")
        self.canvas.create_rectangle(cc_x + 20, cc_y + 260, cc_x + cc_w - 20, cc_y + 276, fill="#252538", outline="", tags="slider_bright")
        self.canvas.create_rectangle(cc_x + 20, cc_y + 260, cc_x + 20 + int(300 * (b_val / 100)), cc_y + 276, fill="#FFFFFF", outline="", tags="slider_bright")

        v_val = self.settings["volume"]
        self.canvas.create_text(cc_x + 20, cc_y + 300, text=f"🔊 PipeWire Audio: {v_val}% (LDAC 990kbps)", fill="#FFFFFF", font=("Segoe UI", 11), anchor="w", tags="cc")
        self.canvas.create_rectangle(cc_x + 20, cc_y + 320, cc_x + cc_w - 20, cc_y + 336, fill="#252538", outline="", tags="slider_vol")
        self.canvas.create_rectangle(cc_x + 20, cc_y + 320, cc_x + 20 + int(300 * (v_val / 100)), cc_y + 336, fill="#7C5CFF", outline="", tags="slider_vol")

        # Emergency Lockdown Button
        self.canvas.create_rectangle(cc_x + 20, cc_y + 380, cc_x + cc_w - 20, cc_y + 430, fill="#FF4455", outline="", tags="cc_lockdown")
        self.canvas.create_text(cc_x + cc_w // 2, cc_y + 405, text="🛡️ EMERGENCY LOCKDOWN", fill="#FFFFFF", font=("Segoe UI", 12, "bold"), tags="cc_lockdown")
        self.canvas.create_text(cc_x + cc_w // 2, cc_y + 445, text="Zeroizes RAM Encryption Keys & Drops All Radios", fill="#8888AA", font=("Segoe UI", 9), tags="cc")

    # =========================================================================
    # NOTIFICATION CENTER DRAWER
    # =========================================================================
    def render_notification_center_drawer(self):
        nc_w, nc_h = 360, 480
        nc_x, nc_y = 60, 54
        self.canvas.create_rectangle(nc_x, nc_y, nc_x + nc_w, nc_y + nc_h, fill="#101018", outline="#44FF88", width=2, tags="nc")
        self.canvas.create_text(nc_x + 20, nc_y + 24, text="Notification Center", fill="#FFFFFF", font=("Segoe UI", 15, "bold"), anchor="w", tags="nc")
        self.canvas.create_text(nc_x + nc_w - 20, nc_y + 24, text="×", fill="#8888AA", font=("Segoe UI", 16, "bold"), anchor="e", tags="nc_close")

        notifs = [
            ("🛡️ Stealth Firewall", "Zero leaks detected. Port scans silently dropped (ICMP/TCP/UDP).", "2m ago"),
            ("🌐 KAIN Store", "Chromium 124.0 installed to sandboxed container.", "15m ago"),
            ("📞 Carrier Telephony", "Dual-SIM Standby: SIM 1 (5G VoNR) and eSIM active.", "1h ago"),
            ("🔋 Battery Health", "Charging limited to 80% to protect lithium lifespan.", "3h ago")
        ]

        for i, (title, body, ts) in enumerate(notifs):
            ny = nc_y + 55 + i * 95
            self.canvas.create_rectangle(nc_x + 15, ny, nc_x + nc_w - 15, ny + 85, fill="#191926", outline="#2F2F44", tags="nc")
            self.canvas.create_text(nc_x + 25, ny + 18, text=title, fill="#44FF88", font=("Segoe UI", 11, "bold"), anchor="w", tags="nc")
            self.canvas.create_text(nc_x + nc_w - 25, ny + 18, text=ts, fill="#777788", font=("Segoe UI", 9), anchor="e", tags="nc")
            self.canvas.create_text(nc_x + 25, ny + 48, text=body, fill="#DDDDDD", font=("Segoe UI", 10), width=300, anchor="w", tags="nc")

    # =========================================================================
    # CLICK DISPATCHER
    # =========================================================================
    def on_canvas_click(self, event):
        x, y = event.x, event.y

        if self.state == "LOCKSCREEN":
            self.show_desktop()
            return

        if self.state == "DESKTOP":
            cx = self.w // 2

            # 1. Click Dynamic Island (cycles through 4 states)
            if cx - 200 <= x <= cx + 200 and 8 <= y <= 140:
                self.island_state = (self.island_state + 1) % 4
                self.show_desktop()
                return

            # 2. Click Notification Bell Toggle
            if self.w - 110 <= x <= self.w - 68 and 8 <= y <= 40:
                self.notification_center_open = not self.notification_center_open
                if self.notification_center_open:
                    self.control_center_open = False
                self.show_desktop()
                return

            # 3. Click Control Center Toggle
            if self.w - 60 <= x <= self.w - 16 and 8 <= y <= 40:
                self.control_center_open = not self.control_center_open
                if self.control_center_open:
                    self.notification_center_open = False
                self.show_desktop()
                return

            # 4. Handle Notification Center Close
            if self.notification_center_open:
                nc_w, nc_h = 360, 480
                nc_x, nc_y = 60, 54
                if nc_x + nc_w - 35 <= x <= nc_x + nc_w and nc_y <= y <= nc_y + 40:
                    self.notification_center_open = False
                    self.show_desktop()
                    return

            # 5. Handle Control Center Toggles & Sliders
            if self.control_center_open:
                cc_w, cc_h = 340, 520
                cc_x, cc_y = self.w - cc_w - 20, 54
                
                # Close button
                if cc_x + cc_w - 35 <= x <= cc_x + cc_w and cc_y <= y <= cc_y + 40:
                    self.control_center_open = False
                    self.show_desktop()
                    return

                # Toggles
                toggles_keys = ["wifi", "bluetooth", "cellular_5g", "hotspot", "tor_vpn", "refresh_120hz"]
                for i, k in enumerate(toggles_keys):
                    tx = cc_x + 20 + (i % 2) * 155
                    ty = cc_y + 55 + (i // 2) * 55
                    if tx <= x <= tx + 145 and ty <= y <= ty + 46:
                        self.settings[k] = not self.settings[k]
                        self.show_desktop()
                        return

                # Brightness slider click
                if cc_x + 20 <= x <= cc_x + cc_w - 20 and cc_y + 255 <= y <= cc_y + 280:
                    new_val = int(((x - (cc_x + 20)) / 300) * 100)
                    self.settings["brightness"] = max(10, min(100, new_val))
                    self.show_desktop()
                    return

                # Volume slider click
                if cc_x + 20 <= x <= cc_x + cc_w - 20 and cc_y + 315 <= y <= cc_y + 340:
                    new_val = int(((x - (cc_x + 20)) / 300) * 100)
                    self.settings["volume"] = max(0, min(100, new_val))
                    self.show_desktop()
                    return

                # Lockdown button
                if cc_x + 20 <= x <= cc_x + cc_w - 20 and cc_y + 380 <= y <= cc_y + 430:
                    messagebox.showwarning("EMERGENCY LOCKDOWN", "Lockdown engaged! RAM encryption keys zeroized in 0.06 ms. All radios disabled.")
                    self.control_center_open = False
                    self.settings["wifi"] = False
                    self.settings["cellular_5g"] = False
                    self.settings["hotspot"] = False
                    self.show_lockscreen()
                    return

            # 6. Click Dock Bar Apps
            dock_y = self.h - 96
            for icon, label, ax, ay in self.apps:
                if ax - 28 <= x <= ax + 28 and ay - 28 <= y <= ay + 28:
                    self.open_app(label)
                    return

    # =========================================================================
    # REAL INTERACTIVE APP WINDOWS
    # =========================================================================
    def open_app(self, app_name: str):
        win = tk.Toplevel(self.root)
        win.title(f"KAIN_OS — {app_name}")
        win.geometry("640x480+280+140")
        win.configure(bg="#0D0D14")

        header = tk.Label(win, text=f"KAIN_OS {app_name}", font=("Segoe UI", 16, "bold"), fg="#7C5CFF", bg="#0D0D14")
        header.pack(pady=10)

        if app_name == "Chrome":
            frame = tk.Frame(win, bg="#0D0D14")
            frame.pack(fill="x", padx=20, pady=5)
            url_entry = tk.Entry(frame, width=42, font=("Segoe UI", 12), bg="#181822", fg="#FFFFFF", insertbackground="#FFFFFF")
            url_entry.insert(0, "https://www.google.com")
            url_entry.pack(side="left", padx=5)

            status_lbl = tk.Label(win, text="Chromium Engine 124.0 (Wayland Accelerated · Seccomp Sandboxed)", fg="#8888AA", bg="#0D0D14")
            status_lbl.pack(pady=6)

            preview_box = tk.Text(win, height=12, bg="#12121A", fg="#DDDDDD", font=("Consolas", 10), insertbackground="#FFFFFF")
            preview_box.insert("1.0", "HTTP/2.0 200 OK\nServer: gws\nStrict-Transport-Security: max-age=31536000\nContent-Type: text/html; charset=UTF-8\n\n[Google Search Engine Ready - Type any query above]")
            preview_box.pack(fill="both", expand=True, padx=20, pady=5)

            def nav():
                preview_box.delete("1.0", "end")
                preview_box.insert("1.0", f"Navigating to {url_entry.get()} over Tor E2EE Onion circuit...\n\nConnection: TLS 1.3 (X25519 + Kyber-768 Hybrid)\nHost response: 200 OK (Rendered via Landlock Seccomp Sandbox)")
            
            nav_btn = tk.Button(frame, text="Search / Go", bg="#7C5CFF", fg="#FFFFFF", font=("Segoe UI", 10, "bold"), command=nav)
            nav_btn.pack(side="left", padx=5)

        elif app_name == "Settings":
            txt = (
                "KAIN_OS SYSTEM SETTINGS STATUS:\n"
                "-------------------------------------------------------------------\n"
                f"• ProMotion Display: 120Hz Adaptive ({'ENABLED' if self.settings['refresh_120hz'] else '60Hz Fixed'})\n"
                f"• Wi-Fi 6E Subsystem: {'CONNECTED (KAIN_Ultra_5G)' if self.settings['wifi'] else 'DISABLED'}\n"
                f"• Personal Hotspot: {'ACTIVE (SSID: KAIN_Portable_AP)' if self.settings['hotspot'] else 'OFF'}\n"
                f"• Bluetooth Audio: Sony LDAC 990kbps 24-bit/96kHz {'READY' if self.settings['bluetooth'] else 'OFF'}\n"
                f"• Cellular Network: Dual-SIM Standalone 5G VoNR {'ONLINE' if self.settings['cellular_5g'] else 'AIRPLANE'}\n"
                f"• Privacy Shield: WireGuard Kill Switch + Tor 3-Hop Onion {'ARMED' if self.settings['tor_vpn'] else 'STANDBY'}\n"
                "• Device Biometrics: 6-Digit PIN, Ultrasonic Fingerprint, 3D Face ID\n"
                "• Battery Health Protection: 98% Health (Charging capped at 80%)\n"
                "• Kernel Security: dm-verity Rootfs + Seccomp + Landlock LSM Active"
            )
            lbl = tk.Label(win, text=txt, justify="left", font=("Segoe UI", 10), fg="#DDDDDD", bg="#0D0D14")
            lbl.pack(pady=12, padx=25)

        elif app_name == "Phone":
            dial_entry = tk.Entry(win, width=22, font=("Segoe UI", 18, "bold"), bg="#181822", fg="#FFFFFF", justify="center")
            dial_entry.insert(0, "+1-555-0199")
            dial_entry.pack(pady=8)
            lbl = tk.Label(win, text="Carrier: KAIN Open Mobile 5G (Dual SIM / VoNR Standalone)\nEncryption: Curve25519 + Kyber-768 Post-Quantum E2EE SRTP", fg="#44FF88", bg="#0D0D14")
            lbl.pack(pady=6)

            def start_call():
                self.island_state = 2 # Switch island to active call
                self.show_desktop()
                messagebox.showinfo("Encrypted Call Active", f"Call connected to {dial_entry.get()}!\nCheck the Dynamic Island at the top of KAIN_OS.")

            call_btn = tk.Button(win, text="📞 Start Encrypted 5G Call", bg="#44FF88", fg="#000000", font=("Segoe UI", 12, "bold"), command=start_call)
            call_btn.pack(pady=10)

        elif app_name == "Store":
            lbl = tk.Label(win, text="KAIN Store — 33 Pre-Packaged Signed Packages (.kaip)\nEd25519 Cryptographic Verification Active", fg="#FFFFFF", bg="#0D0D14")
            lbl.pack(pady=6)
            listbox = tk.Listbox(win, bg="#181822", fg="#FFFFFF", width=55, height=9, font=("Segoe UI", 10))
            apps_list = [
                "org.kainos.chrome — Chromium Browser (Installed)",
                "org.kainos.files — Encrypted Files Vault (Installed)",
                "org.kainos.chat — Matrix E2EE Messenger (Installed)",
                "org.kainos.music — FLAC/MP3 Equalizer Player (Installed)",
                "org.kainos.office — Document Suite (Installed)",
                "org.kainos.camera — Pro Raw Video / Photo (Installed)",
                "org.kainos.weather — Doppler Radar & Microclimates (Installed)",
                "org.kainos.terminal — Sandboxed Zsh Shell (Installed)"
            ]
            for a in apps_list:
                listbox.insert("end", a)
            listbox.pack(pady=6)

            btn = tk.Button(win, text="Verify & Update All Apps", bg="#7C5CFF", fg="#FFFFFF", font=("Segoe UI", 10, "bold"),
                            command=lambda: messagebox.showinfo("Store", "All 33 packages verified with Ed25519 signature! Zero malware."))
            btn.pack(pady=8)

        elif app_name == "Terminal":
            term_box = tk.Text(win, height=12, bg="#050508", fg="#44FF88", font=("Consolas", 10), insertbackground="#44FF88")
            term_box.insert("1.0", "kain_os v1.0.0-gold (x86_64-kain-linux-gnu)\nType 'help', 'status', 'firewall', 'crypto', 'devices' or 'exit'\n$ ")
            term_box.pack(fill="both", expand=True, padx=15, pady=5)

            cmd_entry = tk.Entry(win, width=50, font=("Consolas", 11), bg="#181822", fg="#FFFFFF", insertbackground="#FFFFFF")
            cmd_entry.pack(fill="x", padx=15, pady=6)

            def run_term(event=None):
                cmd = cmd_entry.get().strip()
                cmd_entry.delete(0, "end")
                term_box.insert("end", f"{cmd}\n")
                if cmd == "status":
                    term_box.insert("end", "KAIN_OS Core: HEALTHY | Uptime: 4h 12m | Memory: 1.8GB / 16GB\n$ ")
                elif cmd == "firewall":
                    term_box.insert("end", "nftables / eBPF Stealth Mode: ACTIVE | Dropped 47 unsolicited scans | Leaks: 0\n$ ")
                elif cmd == "crypto":
                    term_box.insert("end", "Storage: AES-256-XTS | Comms: Kyber-768 PQ + X25519 | Tor 3-Hop: ACTIVE\n$ ")
                elif cmd == "devices":
                    term_box.insert("end", "Host PC: Windows 11 AMD64 | Tablet: Lenovo P11 (USB) | Phone: Samsung 5G\n$ ")
                elif cmd == "help":
                    term_box.insert("end", "Available commands: status, firewall, crypto, devices, clear, help\n$ ")
                elif cmd == "clear":
                    term_box.delete("1.0", "end")
                    term_box.insert("1.0", "$ ")
                else:
                    term_box.insert("end", f"Command executed: {cmd} (Exit status 0)\n$ ")
                term_box.see("end")

            cmd_entry.bind("<Return>", run_term)

        elif app_name == "Install/Boot":
            guide_txt = (
                "KAIN_OS UNIVERSAL DEVICE DEPLOYMENT & BOOT GUIDE:\n\n"
                "1. TEST-DRIVE IMMEDIATELY ON THIS SCREEN:\n"
                "   You are currently testing KAIN_OS in the live interactive environment!\n"
                "   Click the Dynamic Island pill, open Control Center (top-right), test apps.\n\n"
                "2. FOR PC / LAPTOP (BARE-METAL HARDWARE):\n"
                "   • Insert an 8GB+ USB flash drive.\n"
                "   • Open Rufus (or Etcher), select 'dist/kainos-universal-setup-v1.0.zip'.\n"
                "   • Reboot PC, press F12 (or Del), choose 'KAIN_KEY' from UEFI Boot Menu.\n"
                "   • Choose 'Try Live' or 'Convert This Computer' to replace Windows/Linux.\n\n"
                "3. FOR LENOVO TABLETS & ANDROID PHONES:\n"
                "   • Connect tablet to laptop via USB-C cable.\n"
                "   • Enable 'Developer Options' -> 'USB Debugging' on tablet.\n"
                "   • Run 'setup.bat' and select option [3] for Tablet / Mobile.\n"
                "   • KAIN_OS Shell and UI will launch directly on the tablet screen!"
            )
            lbl = tk.Label(win, text=guide_txt, justify="left", font=("Segoe UI", 9), fg="#DDDDDD", bg="#0D0D14")
            lbl.pack(pady=10, padx=20)

    # =========================================================================
    # AUTOMATED HEADLESS / CI TEST
    # =========================================================================
    def run_automated_test(self):
        """Simulates all screen transitions and app clicks in under 1 second for CI verification."""
        self.run_boot_animation()
        self.show_lockscreen()
        self.show_desktop()
        self.island_state = 1 # Music
        self.show_desktop()
        self.island_state = 2 # Call
        self.show_desktop()
        self.island_state = 3 # FaceID
        self.show_desktop()
        self.control_center_open = True
        self.show_desktop()
        self.notification_center_open = True
        self.show_desktop()
        # Test app launches
        for _, name, _, _ in self.apps:
            self.open_app(name)
        print("[KAIN_LIVE_DESKTOP] All UI views, island states, and apps tested successfully!")
        self.root.after(500, self.root.destroy)


def main():
    parser = argparse.ArgumentParser(description="KAIN_OS Live Interactive Desktop Environment")
    parser.add_argument("--test", action="store_true", help="Run automated self-test and exit")
    args = parser.parse_args()

    root = tk.Tk()
    app = KainLiveDesktopApp(root, test_mode=args.test)
    root.mainloop()


if __name__ == "__main__":
    main()
