"""
KAIN Key "Start KAIN" Helper — UI Screenshot Renderer
Renders the helper app's main screen as seen by a Windows/macOS/Linux user
who opens the helper from the USB drive.
Apache-2.0 | KAIN_OS Project
"""
import os, sys, math
from pathlib import Path
from datetime import datetime

ROOT = Path(__file__).resolve().parents[2]
OUT  = ROOT / "evidence" / "phase12" / "start_kain_helper.png"

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:
    print("pip install Pillow"); sys.exit(1)

W, H = 900, 620
img = Image.new("RGB", (W, H), "#000000")
d   = ImageDraw.Draw(img)

NOVA  = "#7C5CFF"; NOVA_D = "#4A3399"; WHITE = "#FFFFFF"
GREY  = "#8888AA"; SURF  = "#0A0A0C"; SURF2 = "#121216"
GREEN = "#44FF88"; AMBER = "#FFAA00"; RED   = "#FF4455"

def font(size, bold=False):
    for p in (["C:/Windows/Fonts/segoeuib.ttf" if bold else "C:/Windows/Fonts/segoeui.ttf",
                "C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/arial.ttf"]):
        if os.path.exists(p):
            try: return ImageFont.truetype(p, size)
            except: pass
    return ImageFont.load_default()

cx = W // 2

# Window chrome
d.rectangle([0, 0, W, H], fill=SURF)
d.rectangle([0, 0, W, 40], fill=SURF2)
d.text((16, 20), "●  ●  ●", fill="#444455", font=font(14), anchor="lm")
d.text((cx, 20), "Start KAIN  —  KAIN_OS USB Drive", fill=GREY, font=font(14), anchor="mm")
d.rectangle([0, 40, W, 42], fill=NOVA_D)

# Logo
d.text((cx, 110), "K", fill=WHITE, font=font(72, bold=True), anchor="mm")
d.text((cx, 162), "KAIN_OS", fill=NOVA,  font=font(22, bold=True), anchor="mm")

# Explanation text
lines = [
    "This will restart your computer into KAIN_OS running from this USB drive.",
    "Nothing on your internal drive will be changed.",
    "When you're done, remove the USB and restart — your original OS returns.",
]
for i, line in enumerate(lines):
    d.text((cx, 210 + i*28), line, fill=GREY, font=font(16), anchor="mm")

# Step list
steps = [
    (GREEN,  "✓",  "USB drive detected and verified"),
    (GREEN,  "✓",  "Battery: 84%  — AC power: connected"),
    (AMBER,  "⚠",  "Secure Boot: ON  — MOK will be enrolled on first boot"),
    (WHITE,  "○",  "Restart into KAIN_OS  (one-time boot entry will be set)"),
]
for i, (col, sym, text) in enumerate(steps):
    y = 320 + i * 48
    d.rounded_rectangle([cx-370, y-16, cx+370, y+20], radius=8, fill=SURF2)
    d.text((cx-340, y+2), f"{sym}  {text}", fill=col, font=font(16), anchor="lm")

# Permission note
d.rectangle([cx-370, 530, cx+370, 532], fill=SURF2)
d.text((cx, 548), "Administrator permission required. Click below to continue.", fill=GREY, font=font(14), anchor="mm")

# Buttons
d.rounded_rectangle([cx-200, 570, cx-20, 608], radius=10, fill=SURF2, outline=GREY, width=1)
d.text((cx-110, 589), "Cancel", fill=GREY, font=font(16), anchor="mm")

d.rounded_rectangle([cx+20, 570, cx+280, 608], radius=10, fill=NOVA)
d.text((cx+150, 589), "Restart into KAIN_OS  →", fill=WHITE, font=font(16, bold=True), anchor="mm")

img.save(str(OUT), "PNG")
print(f"Start KAIN helper UI → {OUT}")
