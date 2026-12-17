"""
KAIN_OS Boot & Transition Animations — Section 21
Renders all animation key-frames as PNG screenshots.
Apache-2.0 | KAIN_OS Project
Status: SIMULATED (Pillow renders; real GPU compositor needed for 120 Hz playback)

Frames rendered:
  F-01  KAIN Key boot menu (dark, large logo, 5-second countdown ring)
  F-02  "Ignition" kernel-start animation (K morph + light sweep)
  F-03  Live-mode welcome: "Try KAIN / Install KAIN" choice
  F-04  Hardware-check screen (animated checklist)
  F-05  Installer progress (accent ring + reassuring text)
  F-06  First-boot setup welcome
  F-07  Form-factor transition (phone → tablet Continuum)
"""

import os, sys, math
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT  = ROOT / "evidence" / "phase14"
OUT.mkdir(parents=True, exist_ok=True)

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:
    print("pip install Pillow"); sys.exit(1)

# ── Colour palette ───────────────────────────────────────────────
BG      = "#000000"
SURFACE = "#0A0A0C"
SURF2   = "#121216"
NOVA    = "#7C5CFF"
NOVA_D  = "#4A3399"
WHITE   = "#FFFFFF"
GREY    = "#8888AA"
GREYLT  = "#AAAACC"
RED     = "#FF4455"
GREEN   = "#44FF88"
AMBER   = "#FFAA00"

W, H = 1280, 720   # 720p — matches QEMU default

def new_img():
    img = Image.new("RGB", (W, H), BG)
    return img, ImageDraw.Draw(img)

def font(size, bold=False):
    for path in ["C:/Windows/Fonts/segoeuib.ttf" if bold else "C:/Windows/Fonts/segoeui.ttf",
                 "C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/arial.ttf"]:
        if os.path.exists(path):
            try: return ImageFont.truetype(path, size)
            except: pass
    return ImageFont.load_default()

cx, cy = W//2, H//2

results = []
def save(img, name, label):
    p = OUT / name
    img.save(str(p), "PNG")
    results.append((label, str(p)))
    print(f"  Rendered: {name}")

# ── F-01: KAIN Key boot menu ─────────────────────────────────────
print("\n── F-01: KAIN Key boot menu")
img, d = new_img()

# Background: subtle radial gradient
for y in range(H):
    r_val = int(10 + (y/H) * 6)
    for x in range(0, W, 4):
        img.putpixel((x, y), (r_val, r_val, int(r_val*1.2)))

# Top bar
d.rectangle([0, 0, W, 4], fill=NOVA)

# KAIN logo — large K
d.text((cx, cy-160), "KAIN", fill=WHITE, font=font(96, bold=True), anchor="mm")
d.text((cx, cy-80),  "OS",   fill=NOVA,  font=font(48, bold=True), anchor="mm")

# Countdown ring (5 s = 72° remaining arc, clockwise)
ring_r = 48
d.arc([cx-ring_r, cy+40, cx+ring_r, cy+40+ring_r*2],
      start=-90, end=-90+288, fill=NOVA,  width=5)   # 80% = 288°
d.arc([cx-ring_r, cy+40, cx+ring_r, cy+40+ring_r*2],
      start=-90+288, end=270, fill=GREY, width=2)
d.text((cx, cy+40+ring_r), "4", fill=WHITE, font=font(32, bold=True), anchor="mm")
d.text((cx, cy+120), "Auto-booting in 4 seconds…", fill=GREY, font=font(16), anchor="mm")

# Menu items
menu = [("›  Try KAIN_OS",     NOVA,  cy+180),
        ("   Install KAIN_OS", WHITE, cy+218),
        ("   Boot from disk",  GREY,  cy+256)]
for text, col, y in menu:
    d.text((cx, y), text, fill=col, font=font(20), anchor="mm")

# QR placeholder
qr_x, qr_y = W-120, H-120
d.rectangle([qr_x-40, qr_y-40, qr_x+40, qr_y+40], outline=GREY, width=2)
d.text((qr_x, qr_y), "QR", fill=GREY, font=font(14), anchor="mm")
d.text((qr_x, qr_y+52), "kainos.dev/boot", fill=GREY, font=font(11), anchor="mm")

# Brand strip
d.text((16, H-20), "KAIN_OS 1.0 Aurora  |  kainos.dev", fill=GREY, font=font(12))
save(img, "F01_boot_menu.png", "Boot menu")

# ── F-02: Ignition kernel-start ──────────────────────────────────
print("── F-02: Ignition kernel-start")
img, d = new_img()

# Nova pulsing ring
for i, (r, alpha) in enumerate([(180, 60), (140, 90), (100, 130), (60, 180)]):
    a = max(10, 255 - alpha*2)
    color = (int(0x7C * a/255), int(0x5C * a/255), int(0xFF * a/255))
    d.ellipse([cx-r, cy-r, cx+r, cy+r], outline=color, width=max(1,4-i))

# K lettermark (central)
d.text((cx, cy), "K", fill=WHITE, font=font(120, bold=True), anchor="mm")

# Light sweep — simulated as a bright arc
d.arc([cx-80, cy-80, cx+80, cy+80], start=30, end=90, fill="#FFFFFF", width=6)

# Version text
d.text((cx, cy+140), "KAIN_OS", fill=NOVA,  font=font(24, bold=True), anchor="mm")
d.text((cx, cy+170), "1.0 Aurora", fill=GREY, font=font(16), anchor="mm")

# Bottom progress bar (thin)
bar_w = 400; bar_h = 3; bar_x = cx - bar_w//2; bar_y = H - 60
d.rectangle([bar_x, bar_y, bar_x+bar_w, bar_y+bar_h], fill=SURF2)
d.rectangle([bar_x, bar_y, bar_x+int(bar_w*0.42), bar_y+bar_h], fill=NOVA)
d.text((cx, H-40), "Starting KAIN_OS…", fill=GREY, font=font(14), anchor="mm")
save(img, "F02_ignition.png", "Ignition animation")

# ── F-03: Live-mode welcome ──────────────────────────────────────
print("── F-03: Live-mode welcome")
img, d = new_img()
d.text((cx, cy-180), "Welcome to KAIN_OS",  fill=WHITE, font=font(52, bold=True), anchor="mm")
d.text((cx, cy-120), "You are running KAIN_OS live from USB. Nothing on this computer\nhas been changed. Explore freely.", fill=GREY, font=font(18), anchor="mm")

# Two big choice cards
for label, sub, col, x_off in [
    ("Try KAIN_OS",    "No changes to your computer",   NOVA,  -200),
    ("Install KAIN_OS","Make KAIN_OS your permanent OS", WHITE, +200),
]:
    bx = cx + x_off
    d.rounded_rectangle([bx-150, cy+10, bx+150, cy+130], radius=16, fill=SURF2, outline=col if label.startswith("Try") else GREY, width=2)
    d.text((bx, cy+55), label, fill=col if label.startswith("Try") else WHITE, font=font(22, bold=True), anchor="mm")
    d.text((bx, cy+90), sub,   fill=GREY, font=font(14), anchor="mm")

d.text((cx, cy+170), "Light sweep animation plays on the K as you move your cursor over each card.", fill=GREY, font=font(13), anchor="mm")
save(img, "F03_live_welcome.png", "Live-mode welcome")

# ── F-04: Hardware-check screen ──────────────────────────────────
print("── F-04: Hardware-check screen")
img, d = new_img()
d.text((cx, 60), "Checking your hardware…", fill=WHITE, font=font(32, bold=True), anchor="mm")
d.text((cx, 100), "This takes just a moment. Everything is safe.", fill=GREY, font=font(16), anchor="mm")

checks = [
    ("CPU",          "Intel Core i5-1235U",        GREEN,  PASS := "✓"),
    ("GPU",          "Intel Iris Xe — full accel",  GREEN,  "✓"),
    ("Wi-Fi",        "Intel AX211 (iwlwifi)",       GREEN,  "✓"),
    ("Audio",        "Intel HDA (ALC295)",          GREEN,  "✓"),
    ("Touchscreen",  "10-point multitouch",         GREEN,  "✓"),
    ("HiDPI",        "2× scale auto-detected",      GREEN,  "✓"),
    ("Secure Boot",  "ON — shim enrolled",          AMBER,  "⚠"),
    ("Battery",      "84% — AC connected",          GREEN,  "✓"),
]
for i, (hw, detail, col, sym) in enumerate(checks):
    y = 160 + i * 48
    d.rounded_rectangle([cx-440, y, cx+440, y+36], radius=8, fill=SURF2)
    d.text((cx-400, y+18), f"{sym}  {hw}", fill=col,  font=font(16, bold=True), anchor="lm")
    d.text((cx+440-8, y+18), detail,       fill=GREYLT, font=font(14),          anchor="rm")

# "Save report" button
d.rounded_rectangle([cx-80, H-70, cx+80, H-30], radius=10, fill=NOVA_D, outline=NOVA, width=1)
d.text((cx, H-50), "Save report", fill=WHITE, font=font(16), anchor="mm")
save(img, "F04_hw_check.png", "Hardware-check screen")

# ── F-05: Installer progress ─────────────────────────────────────
print("── F-05: Installer progress")
img, d = new_img()
d.text((cx, cy-220), "Installing KAIN_OS", fill=WHITE, font=font(44, bold=True), anchor="mm")

# Progress ring (accent) — 68% done
ring_r2 = 110
d.arc([cx-ring_r2, cy-ring_r2, cx+ring_r2, cy+ring_r2],
      start=-90, end=-90 + int(360*0.68), fill=NOVA, width=10)
d.arc([cx-ring_r2, cy-ring_r2, cx+ring_r2, cy+ring_r2],
      start=-90+int(360*0.68), end=270, fill=SURF2, width=10)
d.text((cx, cy),   "68%", fill=WHITE, font=font(52, bold=True), anchor="mm")
d.text((cx, cy+56),"~3 min remaining", fill=GREY, font=font(16), anchor="mm")

reassure = [
    "Your files are safe.",
    "We are setting up a secure, encrypted partition.",
    "KAIN_OS will coexist with your existing system.",
]
for i, msg in enumerate(reassure):
    d.text((cx, cy+130+i*28), msg, fill=GREYLT, font=font(15), anchor="mm")

d.text((cx, H-30), "Do not unplug AC power or remove the USB drive.", fill=AMBER, font=font(13), anchor="mm")
save(img, "F05_installer_progress.png", "Installer progress")

# ── F-06: First-boot setup welcome ──────────────────────────────
print("── F-06: First-boot setup welcome")
img, d = new_img()

# Nova glow circle
for r in [260, 220, 180]:
    alpha = max(0, 255 - (260-r)*3)
    c = (int(0x7C*alpha/255), int(0x5C*alpha/255), int(0xFF*alpha/255))
    d.ellipse([cx-r, cy-120-r, cx+r, cy-120+r], outline=c, width=1)
d.text((cx, cy-120), "K", fill=WHITE, font=font(100, bold=True), anchor="mm")

d.text((cx, cy+20),  "Welcome.",        fill=WHITE, font=font(56, bold=True), anchor="mm")
d.text((cx, cy+80),  "KAIN_OS is ready. Let's personalise your experience.", fill=GREY, font=font(18), anchor="mm")

d.rounded_rectangle([cx-120, cy+150, cx+120, cy+200], radius=14, fill=NOVA)
d.text((cx, cy+175), "Get Started  →", fill=WHITE, font=font(20, bold=True), anchor="mm")

d.text((cx, H-24), "Open source · Private by default · Yours", fill=GREY, font=font(13), anchor="mm")
save(img, "F06_first_boot.png", "First-boot welcome")

# ── F-07: Continuum transition (phone → tablet) ──────────────────
print("── F-07: Continuum form-factor transition")
img, d = new_img()

# Phone outline (left)
px, py = 220, cy
d.rounded_rectangle([px-54, py-110, px+54, py+110], radius=18, outline=GREY, width=2, fill=SURF2)
d.rounded_rectangle([px-46, py-100, px+46, py+100], radius=12, fill=BG)
d.text((px, py), "📱", fill=WHITE, font=font(28), anchor="mm")
d.text((px, py+70), "Phone", fill=GREY, font=font(14), anchor="mm")

# Arrow
d.text((cx, cy), "→", fill=NOVA, font=font(60, bold=True), anchor="mm")
d.text((cx, cy+56), "KAIN Continuum", fill=NOVA, font=font(14), anchor="mm")

# Tablet outline (right)
tx, ty = W-280, cy
d.rounded_rectangle([tx-110, ty-80, tx+110, ty+80], radius=16, outline=NOVA, width=3, fill=SURF2)
d.rounded_rectangle([tx-98,  ty-68, tx+98,  ty+68], radius=10, fill=BG)
d.text((tx, ty), "🖥", fill=WHITE, font=font(32), anchor="mm")
d.text((tx, ty+56), "Tablet / Desktop", fill=GREY, font=font(14), anchor="mm")

d.text((cx, cy-180), "Session continues on your tablet", fill=WHITE, font=font(28, bold=True), anchor="mm")
d.text((cx, cy-140), "All open apps, files and clipboard transfer instantly.", fill=GREY, font=font(16), anchor="mm")
save(img, "F07_continuum_transition.png", "Continuum transition")

# ── Summary ──────────────────────────────────────────────────────
print(f"\n  {'='*50}")
print(f"  Rendered {len(results)}/7 animation frames")
for label, path in results:
    print(f"  ✓  {label:<32}  → {Path(path).name}")
print(f"\nANIMATIONS: ALL FRAMES RENDERED")
