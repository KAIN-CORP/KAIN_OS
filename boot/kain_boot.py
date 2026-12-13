#!/usr/bin/env python3
"""
kain_boot.py — KAIN_OS cinematic boot animation (Obsidian Neon).

Multi-stage, GPU-friendly (Tk canvas / CSS / WebGL capable), reduced-motion
aware, real-progress driven, original KAIN diamond mark. No third-party assets
or copied CodePen code; techniques (neon stroke draw, particle convergence,
gradient bloom, shimmer) are implemented originally. See THIRD_PARTY_NOTICES.md.

Stages:
  1 power-on   0.0-0.6s  black; single neon-purple point pulses
  2 logo       0.6-2.5s  diamond mark draws; particles converge; pink-cyan
                         bloom; "KAIN" wordmark + letter-spacing + shimmer
  3 loading    2.5s..    slim neon arc/bar tied to REAL boot progress +
                         status text + optional detailed log (hold key)
  4 handoff    ...       logo shrinks/fades; gradient wallpaper cross-fades;
                         shell slides up; startup chime (KAIN Studio Audio
                         Boot Chime)

Apache-2.0 | KAIN CORP
"""

from __future__ import annotations

import json
import math
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional

ROOT_DIR = Path(__file__).resolve().parents[1]
THEMES_DIR = ROOT_DIR / "boot" / "themes"

VIOLET = "#7C5CFF"
PINK = "#FF6FB5"
CYAN = "#00D2FF"
BLACK = "#000000"
WALLPAPER_TOP = "#0B0A12"
WALLPAPER_BOTTOM = "#140B24"

MIN_BOOT_MS = 2500          # logo reveal always visible ~2.5s
HANDOFF_MS = 450
POWER_ON_MS = 600

# KAIN diamond mark geometry (original glyph; "◆ KAIN"). Normalized 0..1.
DIAMOND = [(0.5, 0.06), (0.94, 0.5), (0.5, 0.94), (0.06, 0.5)]
GLYPH_PATH_LEN = 1.0

BOOT_THEMES = ("heartbeat", "neon_pulse", "particle_bloom", "aurora_drift")

# ── Heartbeat boot (ported from boot/themes/heartbeat/index.html) ───────────
HEARTBEAT_STAGES = [
    (0.00, "Initializing monitor"), (0.15, "Starting services"),
    (0.40, "Securing system"), (0.62, "Connecting network"),
    (0.82, "Loading apps"), (1.00, "Ready"),
]


def _mulberry32(seed: int):
    a = seed & 0xFFFFFFFF
    def rnd() -> float:
        nonlocal a
        a = (a + 0x6D2B79F5) & 0xFFFFFFFF
        t = a
        t = ((t ^ (t >> 15)) * (t | 1)) & 0xFFFFFFFF
        t = (t ^ (t + (((t ^ (t >> 7)) * (t | 61)) & 0xFFFFFFFF))) & 0xFFFFFFFF
        return ((t ^ (t >> 14)) & 0xFFFFFFFF) / 4294967296.0
    return rnd


def _heartbeat_model() -> list[tuple[float, float, float, float]]:
    rng = _mulberry32(7); beats = []; t_r = 1.15
    while t_r < 24:
        resp = math.sin(2 * math.pi * t_r / 4.6)
        rr = 0.83 * (1 + 0.045 * resp + 0.024 * (rng() - 0.5))
        beats.append((t_r, rr, math.sqrt(rr / 0.83), 1 + 0.04 * resp + 0.03 * (rng() - 0.5)))
        t_r += rr
    return beats


_HEART_BEATS = _heartbeat_model()


def _gauss(d: float, m: float, s: float) -> float:
    x = d - m
    return math.exp(-(x * x) / (2 * s * s))


def _sstep(x: float) -> float:
    x = max(0.0, min(1.0, x)); return x * x * (3 - 2 * x)


def _ecg_sig(tau: float) -> float:
    """P/Q/R/S/T ECG model (same shape as the HTML theme)."""
    v = 0.7 * _sstep((tau - 0.12) / 0.012) * (1 - _sstep((tau - 0.42) / 0.012))
    for t, _rr, ts, a in _HEART_BEATS:
        d = tau - t
        if d < -0.45 or d > 0.75:
            continue
        v += a * (0.14 * _gauss(d, -0.19, 0.022) - 0.10 * _gauss(d, -0.032, 0.0085)
                  + 1.0 * _gauss(d, 0, 0.0125) - 0.20 * _gauss(d, 0.031, 0.011)
                  + 0.30 * _gauss(d, 0.27 * ts, 0.043 * ts))
    v += 0.028 * math.sin(6.2832 * 0.22 * tau) + 0.012 * math.sin(6.2832 * 0.61 * tau + 1.3)
    v += 0.006 * math.sin(tau * 131.7) + 0.004 * math.sin(tau * 377.3 + 2.1) + 0.003 * math.sin(tau * 811 + 0.4)
    return v


def _heartbeat_color(f: float) -> str:
    stops = [(139, 92, 246), (236, 72, 153), (34, 211, 238)]
    f = max(0.0, min(1.0, f)) * 2
    i = 1 if f >= 1 else 0
    k = f - i
    a, b = stops[i], stops[i + 1]
    return "#%02X%02X%02X" % (round(a[0] + (b[0] - a[0]) * k),
                             round(a[1] + (b[1] - a[1]) * k),
                             round(a[2] + (b[2] - a[2]) * k))


def _render_heartbeat(canvas, w: int, h: int, *, elapsed_ms: int, progress: float,
                      status: str, reduced_motion: bool, handoff_t: float) -> None:
    canvas.delete("all")
    canvas.create_rectangle(0, 0, w, h, fill="#000000", outline="")
    t = elapsed_ms / 1000.0
    base_y = h * 0.52
    amp = min(h * 0.21, 160)
    mm = max(6.0, min(w, h) / 52.0)
    px_per_sec = w / 3.2

    # ECG paper grid (5mm major)
    for i, x in enumerate(range(0, w + 1, int(mm))):
        if i % 5 == 0:
            canvas.create_line(x, 0, x, h, fill="#0E0A1A")
    for i, y in enumerate(range(0, h + 1, int(mm))):
        if i % 5 == 0:
            canvas.create_line(0, y, w, y, fill="#0E0A1A")

    tau_now = 9.0 if reduced_motion else (t - 0.5)
    step = max(3, w // 320)
    pts = []
    for x in range(0, w + 1, step):
        tau = tau_now - (w - x) / px_per_sec
        if tau < 0:
            continue
        pts.append((x, base_y - amp * _ecg_sig(tau)))
    if len(pts) > 1:
        # soft glow underlay, then gradient-colored trace
        flat = [c for p in pts for c in p]
        canvas.create_line(*flat, fill="#2A1230", width=6, smooth=True)
        for i in range(len(pts) - 1):
            (x1, y1), (x2, y2) = pts[i], pts[i + 1]
            canvas.create_line(x1, y1, x2, y2, fill=_heartbeat_color(x1 / max(1, w)), width=2)
        hx, hy = pts[-1]
        canvas.create_oval(hx - 8, hy - 8, hx + 8, hy + 8, outline="#F472B6", width=2)
        canvas.create_oval(hx - 3, hy - 3, hx + 3, hy + 3, fill="#FFFFFF", outline="")

    # HUD: ECG lead + bpm
    bpm = "--"
    for bt, rr, _ts, _a in _HEART_BEATS:
        if bt <= tau_now:
            bpm = str(round(60 / rr))
    canvas.create_text(w * 0.05, 64, text="ECG · LEAD II · 25 mm/s", fill="#A78BFA",
                       font=("Segoe UI", 9), anchor="w")
    canvas.create_text(w * 0.05, 92, text="♥", fill="#EC4899", font=("Segoe UI", 20, "bold"), anchor="w")
    canvas.create_text(w * 0.05 + 28, 94, text=f"{bpm}", fill="#EC4899", font=("Segoe UI", 30), anchor="w")
    canvas.create_text(w * 0.05 + 28 + len(bpm) * 18 + 8, 100, text="bpm", fill="#A78BFA",
                       font=("Segoe UI", 9), anchor="w")

    # progress bar + real stage status
    bar_x0, bar_x1 = w * 0.15, w * 0.85
    bar_y = h - 30
    canvas.create_rectangle(bar_x0, bar_y, bar_x1, bar_y + 2, fill="#1E1230", outline="")
    fill_w = (bar_x1 - bar_x0) * max(0.0, min(1.0, progress))
    if fill_w > 0:
        canvas.create_rectangle(bar_x0, bar_y, bar_x0 + fill_w * 0.5, bar_y + 2, fill="#8B5CF6", outline="")
        canvas.create_rectangle(bar_x0 + fill_w * 0.5, bar_y, bar_x0 + fill_w, bar_y + 2, fill="#EC4899", outline="")
    stage = status or "Initializing monitor"
    if not status:
        for threshold, label in HEARTBEAT_STAGES:
            if progress >= threshold:
                stage = label
    canvas.create_text(w / 2, h - 48, text=stage.upper(), fill="#A78BFA", font=("Segoe UI", 10), anchor="center")

    # ignition: final beat becomes the brand
    ig = 1.0 if reduced_motion else max(0.0, min(1.0, (progress - 0.86) / 0.14))
    if ig > 0:
        fade = 1.0 - max(0.0, min(1.0, handoff_t))
        cx, cy = w / 2, h / 2
        radius = min(w, h) * (0.2 + 0.18 * ig)
        for k in range(5, 0, -1):
            rr = radius * k / 5
            canvas.create_oval(cx - rr, cy - rr, cx + rr, cy + rr,
                               outline=_mix("#EC4899", "#000000", 0.55 + 0.08 * k), width=1)
        size = int(min(w, h) * (0.075 + 0.01 * ig) * (1 - 0.4 * (1 - fade)))
        canvas.create_text(cx, cy, text="◆ KAIN", fill=_mix("#EC4899", "#000000", 1 - fade),
                           font=("Segoe UI", size, "bold"), anchor="center")
        canvas.create_text(cx, cy + size * 0.9, text="OBSIDIAN NEON", fill="#A78BFA",
                           font=("Segoe UI", max(8, size // 5)), anchor="center")


def _mix(a: str, b: str, t: float) -> str:
    t = max(0.0, min(1.0, t))
    ar, ag, ab = _hex(a); br, bg, bb = _hex(b)
    return "#%02X%02X%02X" % (round(_lerp(ar, br, t)), round(_lerp(ag, bg, t)), round(_lerp(ab, bb, t)))


@dataclass
class BootTheme:
    name: str
    label: str
    background: str = BLACK
    accent: str = VIOLET
    secondary: str = CYAN
    bloom: bool = True
    particles: bool = False
    aurora: bool = False
    progress_style: str = "arc"   # arc | bar
    shimmer: bool = True
    letter_spacing: bool = True

    @classmethod
    def load(cls, name: str) -> "BootTheme":
        if name not in BOOT_THEMES:
            name = "neon_pulse"
        path = THEMES_DIR / name / "theme.json"
        data = {}
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            pass
        data.setdefault("name", name)
        data.setdefault("label", name.replace("_", " ").title())
        known = {f for f in cls.__dataclass_fields__}  # type: ignore[attr-defined]
        return cls(**{k: v for k, v in data.items() if k in known})


def ease_out_cubic(x: float) -> float:
    x = max(0.0, min(1.0, x)); return 1 - (1 - x) ** 3

def ease_in_out(x: float) -> float:
    x = max(0.0, min(1.0, x)); return x * x * (3 - 2 * x)


def _lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def diamond_points(cx: float, cy: float, size: float) -> list[tuple[float, float]]:
    return [(cx + (x - 0.5) * size, cy + (y - 0.5) * size) for x, y in DIAMOND]


# ── Rendering (Tk canvas). Pure + reduced-motion aware. ──────────────────────
def render_boot(canvas, w: int, h: int, *, elapsed_ms: int, progress: float, status: str,
                theme: BootTheme, reduced_motion: bool = False, ready: bool = False,
                log_lines: Optional[list[str]] = None, show_log: bool = False,
                handoff_t: float = 0.0, device: str = "laptop", battery_charging: bool = False,
                low_battery: bool = False, shutdown: bool = False) -> None:
    canvas.delete("all")
    cx, cy = w // 2, h // 2
    t = elapsed_ms / 1000.0

    if shutdown:
        _render_shutdown(canvas, w, h, elapsed_ms, theme, reduced_motion); return

    # Heartbeat theme (ported from boot/themes/heartbeat/index.html).
    if theme.name == "heartbeat" and not low_battery:
        _render_heartbeat(canvas, w, h, elapsed_ms=elapsed_ms, progress=progress,
                          status=status, reduced_motion=reduced_motion, handoff_t=handoff_t)
        return

    # wallpaper base
    canvas.create_rectangle(0, 0, w, h, fill=BLACK, outline="")

    if low_battery:
        _render_low_battery(canvas, w, h, theme); return

    if reduced_motion:
        # Simple fade only.
        alpha_stage = ease_in_out(min(1.0, t / 0.6))
        canvas.create_rectangle(0, 0, w, h, fill=WALLPAPER_TOP, outline="", stipple="gray50" if alpha_stage < 0.5 else "")
        _draw_logo(canvas, cx, cy, min(w, h) * 0.16, reveal=1.0, theme=theme, shimmer=False, reduced=True)
        _draw_wordmark(canvas, cx, cy + min(w, h) * 0.16, "KAIN", theme, reduced=True)
        if t >= POWER_ON_MS / 1000.0 + MIN_BOOT_MS / 1000.0 or ready:
            _draw_progress(canvas, w, h, cx, cy, progress, status, theme, reduced=True)
        return

    # ── Stage 1: power-on (0.0-0.6s) ────────────────────────────────────────
    if t < POWER_ON_MS / 1000.0:
        pulse = 0.5 + 0.5 * math.sin(t * 18.0)
        r = 3 + 3 * pulse
        canvas.create_oval(cx - r, cy - r, cx + r, cy + r, fill=VIOLET, outline="")
        # glow
        gr = 8 + 10 * pulse
        canvas.create_oval(cx - gr, cy - gr, cx + gr, cy + gr, outline=VIOLET, width=1)
        return

    # gradient wallpaper fades in during handoff
    wp_alpha = ease_in_out(min(1.0, handoff_t)) if handoff_t > 0 else 0.0
    _draw_wallpaper(canvas, w, h, theme, strength=0.25 + 0.75 * wp_alpha, reduced_motion=reduced_motion, t=t)

    logo_t = (t - POWER_ON_MS / 1000.0)
    logo_size = min(w, h) * 0.16
    scale = 1.0
    opacity_phase = 1.0
    if handoff_t > 0:
        scale = _lerp(1.0, 0.6, ease_in_out(handoff_t))
        opacity_phase = _lerp(1.0, 0.0, ease_in_out(handoff_t))

    # ── Stage 2: logo reveal ─────────────────────────────────────────────────
    reveal = ease_out_cubic(min(1.0, logo_t / 1.2))  # diamond draws itself ~1.2s
    # converging particles / light streaks
    if theme.particles or theme.name == "particle_bloom":
        _draw_particles(canvas, cx, cy, logo_size, logo_t, theme)
    elif not theme.particles:
        _draw_light_streaks(canvas, cx, cy, logo_size, logo_t, theme)

    # pink-cyan bloom expands behind
    if theme.bloom:
        bloom_t = ease_out_cubic(min(1.0, logo_t / 1.6))
        br = logo_size * _lerp(0.5, 2.4, bloom_t) * scale
        _draw_bloom(canvas, cx, cy, br, theme, opacity_phase)

    _draw_logo(canvas, cx, cy, logo_size * scale, reveal=reveal, theme=theme,
               shimmer=theme.shimmer, t=t, opacity=opacity_phase)

    word_y = cy + logo_size * 1.05 * scale
    if logo_t > 0.5:
        wt = ease_out_cubic(min(1.0, (logo_t - 0.5) / 0.7))
        _draw_wordmark(canvas, cx, word_y, "KAIN", theme, appear=wt, t=t, opacity=opacity_phase,
                       letter_spacing=theme.letter_spacing)

    # ── Stage 3: loading (2.5s+ until truly ready) ───────────────────────────
    if t >= (POWER_ON_MS + MIN_BOOT_MS) / 1000.0 or ready:
        _draw_progress(canvas, w, h, cx, cy, progress, status, theme, reduced=False, opacity=opacity_phase)

    if show_log and log_lines:
        _draw_log(canvas, w, h, log_lines)

    # charging / low-battery boot indicator
    if battery_charging:
        _draw_charging(canvas, w, h, theme)

    # ── Stage 4: handoff wallpaper slide ─────────────────────────────────────
    if handoff_t > 0 and wp_alpha > 0:
        canvas.create_rectangle(0, h * (1.0 - ease_in_out(handoff_t)), w, h, fill=WALLPAPER_BOTTOM, outline="")


def _draw_wallpaper(canvas, w, h, theme: BootTheme, strength: float, reduced_motion: bool, t: float) -> None:
    if strength <= 0:
        return
    # layered bands approximate a pink-cyan/violet mesh gradient on canvas
    bands = 24
    for i in range(bands):
        f = i / (bands - 1)
        col = _gradient_color(theme, f, t if theme.aurora and not reduced_motion else 0.0)
        y0 = h * i / bands; y1 = h * (i + 1) / bands + 1
        canvas.create_rectangle(0, y0, w, y1, fill=col, outline="", stipple="gray50" if strength < 0.6 else "")
    canvas.create_rectangle(0, 0, w, h, fill=BLACK, outline="", stipple="gray75" if strength < 0.9 else "")


def _gradient_color(theme: BootTheme, f: float, t: float = 0.0) -> str:
    # pink -> violet -> cyan aurora; slight time drift for aurora theme
    drift = math.sin(t * 0.4 + f * 3.14) * 0.05 if t else 0.0
    f = max(0.0, min(1.0, f + drift))
    if f < 0.5:
        return _mix(PINK, theme.accent, f / 0.5)
    return _mix(theme.accent, theme.secondary, (f - 0.5) / 0.5)


def _mix(a: str, b: str, t: float) -> str:
    t = max(0.0, min(1.0, t))
    ar, ag, ab = _hex(a); br, bg, bb = _hex(b)
    return "#%02X%02X%02X" % (round(_lerp(ar, br, t)), round(_lerp(ag, bg, t)), round(_lerp(ab, bb, t)))


def _hex(c: str) -> tuple[int, int, int]:
    c = c.lstrip("#")
    return int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16)


def _draw_bloom(canvas, cx, cy, r, theme: BootTheme, opacity: float) -> None:
    rings = 6
    for i in range(rings, 0, -1):
        rr = r * i / rings
        col = _mix(theme.accent, theme.secondary, i / rings)
        canvas.create_oval(cx - rr, cy - rr, cx + rr, cy + rr, outline=col, width=1, fill="")


def _draw_logo(canvas, cx, cy, size, *, reveal: float, theme: BootTheme, shimmer: bool = False,
               t: float = 0.0, opacity: float = 1.0, reduced: bool = False) -> None:
    pts = diamond_points(cx, cy, size)
    # full outline (faint)
    canvas.create_polygon(*[c for p in pts for c in p], outline=theme.accent, fill="", width=1,
                          smooth=False)
    # self-drawing glowing stroke: reveal along perimeter
    per = _perimeter(pts)
    drawn = per * max(0.0, min(1.0, reveal))
    _draw_partial_polyline(canvas, pts + [pts[0]], drawn, theme.secondary, width=3)
    if reveal >= 1.0:
        canvas.create_polygon(*[c for p in pts for c in p], outline=theme.accent, fill="", width=2)
        # inner diamond
        inner = diamond_points(cx, cy, size * 0.42)
        canvas.create_polygon(*[c for p in inner for c in p], outline=theme.secondary, fill="", width=1)
    if shimmer and not reduced and reveal >= 1.0:
        phase = (t * 0.8) % 1.0
        sx = cx + (phase - 0.5) * size
        canvas.create_line(sx, cy - size * 0.5, sx + size * 0.2, cy + size * 0.5, fill="#FFFFFF", width=2)


def _perimeter(pts: list[tuple[float, float]]) -> float:
    loop = pts + [pts[0]]
    return sum(math.dist(loop[i], loop[i + 1]) for i in range(len(loop) - 1))


def _draw_partial_polyline(canvas, pts, length, color, width=2) -> None:
    acc = 0.0
    for i in range(len(pts) - 1):
        x1, y1 = pts[i]; x2, y2 = pts[i + 1]
        seg = math.dist((x1, y1), (x2, y2))
        if acc + seg <= length:
            canvas.create_line(x1, y1, x2, y2, fill=color, width=width); acc += seg
        else:
            rem = length - acc
            if rem > 0 and seg > 0:
                f = rem / seg
                canvas.create_line(x1, y1, _lerp(x1, x2, f), _lerp(y1, y2, f), fill=color, width=width)
            break


def _draw_light_streaks(canvas, cx, cy, size, t, theme: BootTheme) -> None:
    n = 12
    for i in range(n):
        ang = (i / n) * 2 * math.pi + t * 1.5
        d0 = size * _lerp(2.2, 0.7, ease_out_cubic(min(1.0, t / 1.4)))
        x1 = cx + math.cos(ang) * d0; y1 = cy + math.sin(ang) * d0
        x2 = cx + math.cos(ang) * d0 * 0.85; y2 = cy + math.sin(ang) * d0 * 0.85
        col = theme.secondary if i % 2 else theme.accent
        canvas.create_line(x1, y1, x2, y2, fill=col, width=2)


def _draw_particles(canvas, cx, cy, size, t, theme: BootTheme) -> None:
    n = 48
    conv = ease_out_cubic(min(1.0, t / 1.4))
    for i in range(n):
        ang = (i / n) * 2 * math.pi + t * 0.6
        # deterministic per-particle orbit
        seed = (i * 2654435761 % 1000) / 1000.0
        d0 = size * _lerp(3.0, 0.55, conv) * (0.6 + seed)
        x = cx + math.cos(ang + seed * 6) * d0; y = cy + math.sin(ang + seed * 6) * d0
        r = 1.5 * (1.0 - conv) + 0.5
        col = theme.secondary if i % 3 == 0 else (PINK if i % 3 == 1 else theme.accent)
        canvas.create_oval(x - r, y - r, x + r, y + r, fill=col, outline="")


def _draw_wordmark(canvas, cx, y, word, theme: BootTheme, *, appear: float = 1.0, t: float = 0.0,
                   opacity: float = 1.0, letter_spacing: bool = True, reduced: bool = False) -> None:
    size = 28
    spacing = _lerp(14, 6, ease_out_cubic(appear)) if letter_spacing and not reduced else 6
    total_w = len(word) * size * 0.62 + spacing * (len(word) - 1)
    x = cx - total_w / 2
    shimmer_on = (math.sin(t * 3.0) * 0.5 + 0.5) if not reduced else 0.0
    for idx, ch in enumerate(word):
        col = "#FFFFFF"
        if not reduced and shimmer_on > 0.7 and idx == int(t * 3) % len(word):
            col = theme.secondary
        canvas.create_text(x, y, text=ch, fill=col, font=("Segoe UI", size, "bold"), anchor="w")
        x += size * 0.62 + spacing


def _progress_geometry(w: int, h: int, theme: BootTheme, reduced: bool = False) -> tuple[float, float, float]:
    """Return progress indicator center, radius, and status top without overlap."""
    size = min(w, h) * 0.16
    base_y = h / 2 + size * 1.9
    ring = theme.progress_style != "bar" and not reduced
    radius = size * 0.55 if ring else 0.0
    status_y = base_y + radius + 12 if ring else base_y + 22
    return base_y, radius, status_y


def _draw_progress(canvas, w, h, cx, cy, progress: float, status: str, theme: BootTheme,
                   reduced: bool, opacity: float = 1.0) -> None:
    progress = max(0.0, min(1.0, progress))
    base_y, r, status_y = _progress_geometry(w, h, theme, reduced)
    if theme.progress_style == "bar" or reduced:
        bw = min(w * 0.5, 320); bh = 4
        x = cx - bw / 2
        canvas.create_rectangle(x, base_y, x + bw, base_y + bh, fill=theme.accent, outline="", stipple="gray50")
        canvas.create_rectangle(x, base_y, x + bw * progress, base_y + bh, fill=theme.secondary, outline="")
    else:
        # track
        canvas.create_arc(cx - r, base_y - r, cx + r, base_y + r, start=0, extent=359.9, style="arc",
                          outline=theme.accent, width=3)
        # slim neon progress arc
        canvas.create_arc(cx - r, base_y - r, cx + r, base_y + r, start=90, extent=-359.9 * progress,
                          style="arc", outline=theme.secondary, width=3)
    canvas.create_text(cx, status_y, text=status, fill="#C9C4E0", font=("Segoe UI", 11), anchor="n")


def _draw_log(canvas, w, h, lines: list[str]) -> None:
    pad = 16
    canvas.create_rectangle(0, h * 0.55, w, h, fill="#000000", outline="", stipple="gray50")
    y = h * 0.57
    for line in lines[-14:]:
        canvas.create_text(pad, y, text=line[:160], fill="#9BE7FF", font=("Consolas", 10), anchor="nw")
        y += 14


def _draw_charging(canvas, w, h, theme: BootTheme) -> None:
    canvas.create_text(w - 16, 16, text="⚡ charging", fill=theme.secondary, font=("Segoe UI", 10, "bold"), anchor="ne")


def _render_shutdown(canvas, w, h, elapsed_ms, theme: BootTheme, reduced_motion: bool) -> None:
    t = elapsed_ms / 1000.0
    canvas.create_rectangle(0, 0, w, h, fill=BLACK, outline="")
    cx, cy = w // 2, h // 2
    if reduced_motion:
        _draw_logo(canvas, cx, cy, min(w, h) * 0.16, reveal=1.0, theme=theme, reduced=True); return
    # logo shrinks + fades; ring collapses
    scale = _lerp(1.0, 0.2, ease_in_out(min(1.0, t / 0.8)))
    fade = 1.0 - ease_in_out(min(1.0, t / 1.0))
    _draw_logo(canvas, cx, cy, min(w, h) * 0.16 * scale, reveal=1.0, theme=theme, opacity=fade)
    canvas.create_text(cx, cy + min(w, h) * 0.16 + 24, text="Shutting down", fill="#9BE7FF", font=("Segoe UI", 12), anchor="n")


def _render_low_battery(canvas, w, h, theme: BootTheme) -> None:
    canvas.create_rectangle(0, 0, w, h, fill=BLACK, outline="")
    cx, cy = w // 2, h // 2
    # battery outline + low fill
    bw, bh = 120, 56
    canvas.create_rectangle(cx - bw / 2, cy - bh / 2, cx + bw / 2, cy + bh / 2, outline=theme.secondary, width=3)
    canvas.create_rectangle(cx + bw / 2, cy - 8, cx + bw / 2 + 8, cy + 8, fill=theme.secondary, outline="")
    canvas.create_rectangle(cx - bw / 2 + 6, cy - bh / 2 + 6, cx - bw / 2 + 6 + 18, cy + bh / 2 - 6, fill="#FF5C7A", outline="")
    canvas.create_text(cx, cy + bh, text="Low battery — connect charger", fill="#FF8AA3", font=("Segoe UI", 12, "bold"), anchor="n")


# ── Driver tied to REAL boot progress ────────────────────────────────────────
class BootDirector:
    """Drives `render_boot` on a Tk canvas at ~60 fps using real readiness.

    `progress_provider() -> float in [0,1]` and `ready_provider() -> bool` are
    backed by the real boot manager / app initialization, NOT a fake timer.
    The animation ends the instant the system is ready AND min 2.5s elapsed.
    """

    def __init__(self, root, canvas, *, width: int, height: int, theme_name: str = "neon_pulse",
                 reduced_motion: bool = False, device: str = "laptop",
                 progress_provider: Optional[Callable[[], float]] = None,
                 ready_provider: Optional[Callable[[], bool]] = None,
                 status_provider: Optional[Callable[[], str]] = None,
                 log_provider: Optional[Callable[[], list[str]]] = None,
                 on_done: Optional[Callable[[], None]] = None,
                 on_chime: Optional[Callable[[], None]] = None,
                 battery_charging: bool = False, low_battery: bool = False,
                 min_boot_ms: int = MIN_BOOT_MS):
        self.root = root; self.canvas = canvas
        self.w = width; self.h = height
        self.theme = BootTheme.load(theme_name)
        self.reduced_motion = reduced_motion
        self.device = device
        self.progress_provider = progress_provider or (lambda: 0.0)
        self.ready_provider = ready_provider or (lambda: False)
        self.status_provider = status_provider or (lambda: "Starting services…")
        self.log_provider = log_provider or (lambda: [])
        self.on_done = on_done; self.on_chime = on_chime
        self.battery_charging = battery_charging; self.low_battery = low_battery
        self.min_boot_ms = min_boot_ms
        self.started = time.perf_counter()
        self.show_log = False
        self._handoff_started: Optional[float] = None
        self._done = False
        self._chime_played = False

    def start(self) -> None:
        self.started = time.perf_counter()
        self._schedule()

    def toggle_log(self) -> None:
        self.show_log = not self.show_log

    def _schedule(self) -> None:
        try:
            self.root.after(16, self._tick)
        except Exception:
            pass

    def _tick(self) -> None:
        if self._done:
            return
        elapsed = int((time.perf_counter() - self.started) * 1000.0)
        try:
            progress = float(self.progress_provider())
        except Exception:
            progress = 0.0
        progress = max(0.0, min(1.0, progress))
        try:
            ready = bool(self.ready_provider())
        except Exception:
            ready = False
        status = self.status_provider()
        min_elapsed = elapsed >= self.min_boot_ms

        # handoff begins when ready AND min time reached
        if ready and min_elapsed and self._handoff_started is None:
            self._handoff_started = time.perf_counter()
            if not self._chime_played:
                self._chime_played = True
                if self.on_chime:
                    self.on_chime()

        handoff_t = 0.0
        if self._handoff_started is not None:
            handoff_t = (time.perf_counter() - self._handoff_started) * 1000.0 / HANDOFF_MS
            # force progress complete at handoff
            progress = 1.0

        try:
            render_boot(self.canvas, self.w, self.h, elapsed_ms=elapsed, progress=progress,
                        status=status, theme=self.theme, reduced_motion=self.reduced_motion,
                        ready=ready, log_lines=self.log_provider(), show_log=self.show_log,
                        handoff_t=handoff_t, device=self.device,
                        battery_charging=self.battery_charging, low_battery=self.low_battery)
        except Exception:
            pass

        handoff_ms = 0 if self.reduced_motion else HANDOFF_MS
        if self._handoff_started is not None and (time.perf_counter() - self._handoff_started) * 1000.0 >= handoff_ms:
            self._done = True
            if self.on_done:
                self.on_done()
            return
        self._schedule()


def shutdown_animation(canvas, w: int, h: int, *, theme_name: str = "neon_pulse",
                       reduced_motion: bool = False) -> None:
    """Render a single shutdown frame (call repeatedly / schedule for animation)."""
    render_boot(canvas, w, h, elapsed_ms=0, progress=1.0, status="", theme=BootTheme.load(theme_name),
                reduced_motion=reduced_motion, shutdown=True)
