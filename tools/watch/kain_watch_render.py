#!/usr/bin/env python3
"""
KAIN Watch Render — Smartwatch face renderer for Zephyr/Watch profile.
Phase 9 | TASK-025
Requires: Pillow
"""
import os
import math
from datetime import datetime

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:
    import subprocess, sys
    subprocess.check_call([sys.executable, "-m", "pip", "install", "Pillow", "-q"])
    from PIL import Image, ImageDraw, ImageFont

OUT_PATH = os.path.join(os.path.dirname(__file__), "..", "..", "evidence", "phase9", "watch_emulator.png")
os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)

SIZE   = 390
CX, CY = SIZE // 2, SIZE // 2
NOVA   = (124, 92, 255)   # #7C5CFF
WHITE  = (255, 255, 255)
GRAY   = (160, 160, 160)
BLACK  = (0, 0, 0)
RED    = (255, 80, 80)
GREEN  = (80, 220, 100)

def load_font(size, bold=False):
    candidates = [
        "C:/Windows/Fonts/segoeui.ttf",
        "C:/Windows/Fonts/arial.ttf",
        "C:/Windows/Fonts/verdana.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    ]
    for path in candidates:
        try:
            return ImageFont.truetype(path, size)
        except Exception:
            pass
    return ImageFont.load_default()

def draw_arc_ring(draw, cx, cy, radius, width, start, end, color, segments=200):
    """Draw a smooth arc ring using line segments."""
    for i in range(segments):
        a0 = math.radians(start + (end - start) * i / segments)
        a1 = math.radians(start + (end - start) * (i + 1) / segments)
        for w in range(width):
            r = radius - w
            x0 = cx + r * math.cos(a0)
            y0 = cy + r * math.sin(a0)
            x1 = cx + r * math.cos(a1)
            y1 = cy + r * math.sin(a1)
            draw.line([(x0, y0), (x1, y1)], fill=color, width=2)

def render_watch():
    img  = Image.new("RGB", (SIZE, SIZE), BLACK)
    draw = ImageDraw.Draw(img)

    # ── Outer bezel (dark circle) ──────────────────────────────────────────
    bezel_r = SIZE // 2 - 2
    draw.ellipse(
        [CX - bezel_r, CY - bezel_r, CX + bezel_r, CY + bezel_r],
        fill=(12, 12, 18), outline=(40, 40, 60), width=3
    )

    # ── Nova accent ring ───────────────────────────────────────────────────
    ring_r     = bezel_r - 8
    ring_width = 6
    draw_arc_ring(draw, CX, CY, ring_r, ring_width, -90, 270, NOVA)

    # ── Battery arc (top right, 84%) ───────────────────────────────────────
    batt_r     = ring_r - 14
    batt_width = 4
    batt_pct   = 84
    draw_arc_ring(draw, CX, CY, batt_r, batt_width, -90, -90 + 360 * batt_pct / 100, GREEN, segments=120)

    # ── Tick marks ────────────────────────────────────────────────────────
    for i in range(60):
        angle = math.radians(i * 6 - 90)
        is_hour = i % 5 == 0
        inner = ring_r - ring_width - (12 if is_hour else 6)
        outer = ring_r - ring_width - 2
        x0 = CX + inner * math.cos(angle)
        y0 = CY + inner * math.sin(angle)
        x1 = CX + outer * math.cos(angle)
        y1 = CY + outer * math.sin(angle)
        color = WHITE if is_hour else (80, 80, 100)
        draw.line([(x0, y0), (x1, y1)], fill=color, width=2 if is_hour else 1)

    # ── Digital time ──────────────────────────────────────────────────────
    now       = datetime.now()
    time_str  = now.strftime("%H:%M")
    time_font = load_font(72, bold=True)
    bbox = draw.textbbox((0, 0), time_str, font=time_font)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]
    draw.text((CX - tw // 2, CY - th // 2 - 30), time_str, font=time_font, fill=WHITE)

    # ── Date ──────────────────────────────────────────────────────────────
    date_str  = now.strftime("%a, %b %d")
    date_font = load_font(22)
    bbox = draw.textbbox((0, 0), date_str, font=date_font)
    dw = bbox[2] - bbox[0]
    draw.text((CX - dw // 2, CY + 42), date_str, font=date_font, fill=GRAY)

    # ── Heart rate ────────────────────────────────────────────────────────
    hr_font  = load_font(26)
    hr_label = load_font(16)
    draw.text((CX - 80, CY + 80), "♥", font=load_font(28), fill=RED)
    draw.text((CX - 50, CY + 83), "72 BPM", font=hr_font, fill=WHITE)
    draw.text((CX - 50, CY + 112), "HEART RATE", font=hr_label, fill=GRAY)

    # ── Steps ─────────────────────────────────────────────────────────────
    step_font = load_font(26)
    draw.text((CX + 10, CY + 80), "🚶", font=load_font(26), fill=NOVA)
    draw.text((CX + 40, CY + 83), "4,821", font=step_font, fill=WHITE)
    draw.text((CX + 40, CY + 112), "STEPS", font=hr_label, fill=GRAY)

    # ── Battery % text ────────────────────────────────────────────────────
    batt_font = load_font(18)
    draw.text((CX - 18, CY - 115), "84%", font=batt_font, fill=GREEN)

    # ── KAIN_OS logo text ─────────────────────────────────────────────────
    logo_font = load_font(20)
    logo_str  = "KAIN_OS"
    bbox = draw.textbbox((0, 0), logo_str, font=logo_font)
    lw = bbox[2] - bbox[0]
    draw.text((CX - lw // 2, CY - 90), logo_str, font=logo_font, fill=NOVA)

    # ── Zephyr badge ──────────────────────────────────────────────────────
    badge_font = load_font(14)
    draw.text((CX - 32, CY + 148), "Zephyr RTOS", font=badge_font, fill=(100, 100, 150))

    img.save(OUT_PATH, "PNG")
    print(f"Watch face rendered → {OUT_PATH}")

if __name__ == "__main__":
    render_watch()
