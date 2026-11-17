"""
KAIN_OS IconEngine — Section 32 Personalization
Generates squircle/circle/rounded-square/hexagon app icons using PIL.
"""

from __future__ import annotations

import math
import os
from enum import Enum
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

try:
    from PIL import Image, ImageDraw, ImageFilter, ImageFont
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False


class IconStyle(str, Enum):
    SQUIRCLE        = "SQUIRCLE"        # iOS style
    CIRCLE          = "CIRCLE"          # Android style
    ROUNDED_SQUARE  = "ROUNDED_SQUARE"  # Windows 11 style
    HEXAGON         = "HEXAGON"         # Watch style


# ---------------------------------------------------------------------------
# Built-in icon definitions: 20 apps
# Each entry: (gradient_top, gradient_bottom, label_char/emoji)
# ---------------------------------------------------------------------------
_ICON_DEFS: Dict[str, Tuple[str, str, str]] = {
    "browser":    ("#0D47A1", "#42A5F5", "🌐"),
    "settings":   ("#22222A", "#636366", "⚙"),
    "files":      ("#FF6F00", "#FFD54F", "📁"),
    "terminal":   ("#0A0A0C", "#1A1A20", "⌨"),
    "calculator": ("#1B5E20", "#66BB6A", "🧮"),
    "phone":      ("#1A237E", "#5C6BC0", "📞"),
    "music":      ("#4A148C", "#AB47BC", "🎵"),
    "taskmgr":    ("#B71C1C", "#EF5350", "📊"),
    "security":   ("#006064", "#00ACC1", "🛡"),
    "store":      ("#4527A0", "#7E57C2", "🏪"),
    "camera":     ("#212121", "#616161", "📷"),
    "gallery":    ("#880E4F", "#E91E63", "🖼"),
    "notes":      ("#F57F17", "#FFCA28", "📝"),
    "clock":      ("#0D47A1", "#29B6F6", "🕐"),
    "calendar":   ("#B71C1C", "#EF5350", "📅"),
    "mail":       ("#1565C0", "#42A5F5", "✉"),
    "maps":       ("#1B5E20", "#4CAF50", "🗺"),
    "weather":    ("#0277BD", "#29B6F6", "⛅"),
    "voice":      ("#4A148C", "#CE93D8", "🎙"),
    "translate":  ("#006064", "#4DD0E1", "🌍"),
}


def _hex_to_rgb(hex_color: str) -> Tuple[int, int, int]:
    h = hex_color.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def _lerp(a: int, b: int, t: float) -> int:
    return int(a + (b - a) * t)


def _render_gradient_square(size: int, color_top: str, color_bottom: str) -> "Image.Image":
    """Render a vertical gradient square."""
    img = Image.new("RGB", (size, size))
    draw = ImageDraw.Draw(img)
    c1 = _hex_to_rgb(color_top)
    c2 = _hex_to_rgb(color_bottom)
    for y in range(size):
        t = y / max(size - 1, 1)
        r = _lerp(c1[0], c2[0], t)
        g = _lerp(c1[1], c2[1], t)
        b = _lerp(c1[2], c2[2], t)
        draw.line([(0, y), (size, y)], fill=(r, g, b))
    return img


def _squircle_mask(size: int, n: float = 4.0) -> "Image.Image":
    """
    Generate a squircle mask: |x|^n + |y|^n = r^n
    n=4 gives the iOS-style superellipse.
    """
    mask = Image.new("L", (size, size), 0)
    draw = ImageDraw.Draw(mask)
    cx = cy = size / 2
    r = size / 2 - 1
    # Sample per-pixel (accurate)
    pixels = mask.load()
    for x in range(size):
        for y in range(size):
            dx = abs((x - cx) / r)
            dy = abs((y - cy) / r)
            if dx ** n + dy ** n <= 1.0:
                pixels[x, y] = 255
    return mask


def _circle_mask(size: int) -> "Image.Image":
    mask = Image.new("L", (size, size), 0)
    draw = ImageDraw.Draw(mask)
    draw.ellipse([1, 1, size - 2, size - 2], fill=255)
    return mask


def _rounded_square_mask(size: int, radius_pct: float = 0.22) -> "Image.Image":
    mask = Image.new("L", (size, size), 0)
    draw = ImageDraw.Draw(mask)
    r = int(size * radius_pct)
    draw.rounded_rectangle([1, 1, size - 2, size - 2], radius=r, fill=255)
    return mask


def _hexagon_mask(size: int) -> "Image.Image":
    mask = Image.new("L", (size, size), 0)
    draw = ImageDraw.Draw(mask)
    cx = cy = size / 2
    r = size / 2 - 2
    pts = [
        (cx + r * math.cos(math.radians(60 * i - 30)),
         cy + r * math.sin(math.radians(60 * i - 30)))
        for i in range(6)
    ]
    draw.polygon(pts, fill=255)
    return mask


def _apply_tint(img: "Image.Image", accent_hex: str, strength: float = 0.35) -> "Image.Image":
    """Overlay a semi-transparent accent color tint."""
    tint_rgb = _hex_to_rgb(accent_hex)
    tint = Image.new("RGB", img.size, tint_rgb)
    return Image.blend(img.convert("RGB"), tint, alpha=strength)


class IconEngine:
    """
    Generates KAIN_OS app icons using PIL.

    Usage::

        engine = IconEngine()
        photo_image = engine.render_icon("browser", size=64)   # → ImageTk.PhotoImage
        engine.export_icon_pack("/tmp/kain_icons")
    """

    def __init__(self):
        self._cache: Dict[str, Any] = {}

    def _get_mask(self, size: int, style: IconStyle) -> "Image.Image":
        key = f"{size}:{style}"
        if key not in self._cache:
            if style == IconStyle.SQUIRCLE:
                self._cache[key] = _squircle_mask(size)
            elif style == IconStyle.CIRCLE:
                self._cache[key] = _circle_mask(size)
            elif style == IconStyle.ROUNDED_SQUARE:
                self._cache[key] = _rounded_square_mask(size)
            elif style == IconStyle.HEXAGON:
                self._cache[key] = _hexagon_mask(size)
        return self._cache[key]

    def render_icon_pil(self, app_id: str, size: int = 64,
                        style: IconStyle = IconStyle.SQUIRCLE) -> "Image.Image":
        """
        Render an app icon as a PIL Image (RGBA).
        """
        if not PIL_AVAILABLE:
            raise RuntimeError("Pillow not installed — pip install Pillow")

        icon_def = _ICON_DEFS.get(app_id)
        if icon_def is None:
            # Fallback: grey square
            icon_def = ("#363636", "#636366", "?")

        color_top, color_bottom, glyph = icon_def
        base = _render_gradient_square(size, color_top, color_bottom)

        # Draw glyph (emoji / char)
        draw = ImageDraw.Draw(base)
        font_size = max(8, int(size * 0.48))
        try:
            font = ImageFont.truetype("seguiemj.ttf", font_size)
        except Exception:
            try:
                font = ImageFont.truetype("arial.ttf", font_size)
            except Exception:
                font = ImageFont.load_default()

        bbox = draw.textbbox((0, 0), glyph, font=font)
        tw = bbox[2] - bbox[0]
        th = bbox[3] - bbox[1]
        tx = (size - tw) // 2
        ty = (size - th) // 2
        draw.text((tx, ty), glyph, font=font, fill=(255, 255, 255, 220))

        # Apply subtle inner shadow / glow
        glow = base.filter(ImageFilter.GaussianBlur(radius=max(1, size // 32)))
        base = Image.blend(base, glow, alpha=0.15)

        # Apply shape mask
        mask = self._get_mask(size, IconStyle(style))
        result = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        result.paste(base.convert("RGBA"), (0, 0), mask)

        return result

    def render_icon(self, app_id: str, size: int = 64,
                    style: str = "SQUIRCLE") -> Any:
        """
        Render icon and return as ImageTk.PhotoImage (for tkinter).
        Falls back to PIL Image if tkinter is unavailable.
        """
        img = self.render_icon_pil(app_id, size, IconStyle(style))
        try:
            from PIL import ImageTk
            return ImageTk.PhotoImage(img)
        except Exception:
            return img  # return PIL Image if tkinter not available

    def render_tinted_icon(self, app_id: str, accent_color: str,
                           size: int = 64, style: str = "SQUIRCLE") -> Any:
        """
        Render an accent-tinted variant of an app icon.
        Returns ImageTk.PhotoImage (or PIL Image fallback).
        """
        img = self.render_icon_pil(app_id, size, IconStyle(style))
        # Tint the RGB pixels while preserving alpha
        rgb = img.convert("RGB")
        tinted = _apply_tint(rgb, accent_color, strength=0.30)
        result = Image.new("RGBA", img.size)
        result.paste(tinted.convert("RGBA"), mask=img.split()[3])
        try:
            from PIL import ImageTk
            return ImageTk.PhotoImage(result)
        except Exception:
            return result

    def export_icon_pack(self, directory: str) -> None:
        """
        Export all 20 built-in icons as PNG files to directory.
        Each style variant is exported in a subdirectory.
        """
        if not PIL_AVAILABLE:
            raise RuntimeError("Pillow not installed")
        base_dir = Path(directory)
        sizes = [24, 48, 64, 128, 256]
        styles = list(IconStyle)
        for style in styles:
            style_dir = base_dir / style.value.lower()
            style_dir.mkdir(parents=True, exist_ok=True)
            for app_id in _ICON_DEFS:
                for sz in sizes:
                    img = self.render_icon_pil(app_id, sz, style)
                    out = style_dir / f"{app_id}_{sz}.png"
                    img.save(str(out), "PNG")
        print(f"[IconEngine] Exported {len(_ICON_DEFS) * len(sizes) * len(styles)} icons to {directory}")

    @property
    def app_ids(self):
        return list(_ICON_DEFS.keys())
