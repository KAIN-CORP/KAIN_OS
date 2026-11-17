"""
KAIN_OS WallpaperEngine — Section 32 Personalization
Renders wallpapers as 1200×800 PIL Images.
Modes: SOLID_COLOR, GRADIENT, TIME_OF_DAY, PHOTO_SHUFFLE, VIDEO_LOOP
"""

from __future__ import annotations

import json
import math
import os
import threading
import time
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional

try:
    from PIL import Image, ImageDraw, ImageFilter
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False

SETTINGS_PATH = Path(__file__).resolve().parents[2] / "services" / "settings" / "system_settings.json"
WIDTH, HEIGHT = 1200, 800


class WallpaperMode(str, Enum):
    SOLID_COLOR = "SOLID_COLOR"
    GRADIENT = "GRADIENT"
    TIME_OF_DAY = "TIME_OF_DAY"
    PHOTO_SHUFFLE = "PHOTO_SHUFFLE"
    VIDEO_LOOP = "VIDEO_LOOP"


# Dawn / day / dusk / night gradient palettes
_TIME_PALETTES: Dict[str, List[str]] = {
    "dawn":  ["#1A0533", "#6B2FA0", "#FF7043", "#FFD54F"],
    "day":   ["#0D47A1", "#1976D2", "#42A5F5", "#E3F2FD"],
    "dusk":  ["#1A0A2E", "#6A1B9A", "#E91E63", "#FF8A65"],
    "night": ["#000000", "#0A0A18", "#0D0D2B", "#1A1A3A"],
}


def _hex_to_rgb(hex_color: str) -> tuple:
    h = hex_color.lstrip("#")
    return tuple(int(h[i:i+2], 16) for i in (0, 2, 4))


def _time_of_day_slot() -> str:
    hour = datetime.now().hour
    if 5 <= hour < 9:
        return "dawn"
    elif 9 <= hour < 17:
        return "day"
    elif 17 <= hour < 21:
        return "dusk"
    else:
        return "night"


def _render_gradient(colors: List[str], w: int = WIDTH, h: int = HEIGHT) -> "Image.Image":
    """Render a vertical multi-stop gradient."""
    if not PIL_AVAILABLE:
        raise RuntimeError("Pillow not installed")
    img = Image.new("RGB", (w, h))
    draw = ImageDraw.Draw(img)
    stops = len(colors)
    segment = h / (stops - 1)
    for i in range(stops - 1):
        c1 = _hex_to_rgb(colors[i])
        c2 = _hex_to_rgb(colors[i + 1])
        y_start = int(i * segment)
        y_end = int((i + 1) * segment)
        for y in range(y_start, y_end):
            t = (y - y_start) / max(y_end - y_start, 1)
            r = int(c1[0] + (c2[0] - c1[0]) * t)
            g = int(c1[1] + (c2[1] - c1[1]) * t)
            b = int(c1[2] + (c2[2] - c1[2]) * t)
            draw.line([(0, y), (w, y)], fill=(r, g, b))
    return img


class WallpaperEngine:
    """
    Manages KAIN_OS wallpaper rendering and configuration.

    Usage::

        engine = WallpaperEngine()
        engine.set_wallpaper(WallpaperMode.GRADIENT, {"colors": ["#1A0533", "#7C5CFF"]})
        img = engine.render()          # → PIL.Image 1200×800
    """

    def __init__(self):
        self._config: Dict[str, Any] = {}
        self._photo_paths: List[str] = []
        self._photo_index: int = 0
        self._shuffle_timer: Optional[threading.Timer] = None
        self._load_config()

    # ------------------------------------------------------------------ config
    def _load_config(self) -> None:
        try:
            data = json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))
            self._config = data.get("wallpaper", {})
        except Exception:
            self._config = {}
        if not self._config:
            self._config = {
                "mode": WallpaperMode.GRADIENT,
                "params": {"colors": ["#0D0D2B", "#7C5CFF", "#00D2FF"]},
            }

    def _save_config(self) -> None:
        try:
            data = json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))
        except Exception:
            data = {}
        data["wallpaper"] = self._config
        SETTINGS_PATH.write_text(json.dumps(data, indent=2), encoding="utf-8")

    # ------------------------------------------------------------------ public API
    def set_wallpaper(self, mode: WallpaperMode | str, params: Optional[Dict[str, Any]] = None) -> None:
        """Configure and persist a new wallpaper mode."""
        if isinstance(mode, WallpaperMode):
            mode_val = mode.value
        elif isinstance(mode, str):
            mode_val = mode.split(".")[-1]
        else:
            mode_val = str(mode)

        self._config["mode"] = mode_val
        self._config["params"] = params or {}
        if mode_val == WallpaperMode.PHOTO_SHUFFLE.value:
            self._photo_paths = (params or {}).get("paths", [])
            self._photo_index = 0
        self._save_config()

    def get_current(self) -> Dict[str, Any]:
        """Return current wallpaper configuration dict."""
        return dict(self._config)

    def render(self) -> "Image.Image":
        """Render the current wallpaper to a 1200×800 PIL Image."""
        if not PIL_AVAILABLE:
            raise RuntimeError("Pillow not installed — pip install Pillow")
        raw_mode = self._config.get("mode", WallpaperMode.GRADIENT.value)
        if isinstance(raw_mode, WallpaperMode):
            mode = raw_mode
        else:
            raw_val = str(raw_mode).split(".")[-1]
            try:
                mode = WallpaperMode(raw_val)
            except ValueError:
                mode = WallpaperMode.GRADIENT
        params = self._config.get("params", {})
        return self._render_mode(mode, params)

    def _render_mode(self, mode: WallpaperMode, params: Dict[str, Any]) -> "Image.Image":
        if mode == WallpaperMode.SOLID_COLOR:
            color = params.get("color", "#000000")
            return Image.new("RGB", (WIDTH, HEIGHT), _hex_to_rgb(color))

        elif mode == WallpaperMode.GRADIENT:
            colors = params.get("colors", ["#0D0D2B", "#7C5CFF"])
            return _render_gradient(colors)

        elif mode == WallpaperMode.TIME_OF_DAY:
            slot = _time_of_day_slot()
            palette = _TIME_PALETTES[slot]
            img = _render_gradient(palette)
            # Overlay subtle star field in night/dawn
            if slot in ("night", "dawn"):
                img = self._add_stars(img)
            return img

        elif mode == WallpaperMode.PHOTO_SHUFFLE:
            paths = params.get("paths", [])
            if paths:
                path = paths[self._photo_index % len(paths)]
                try:
                    photo = Image.open(path).convert("RGB")
                    photo = photo.resize((WIDTH, HEIGHT), Image.LANCZOS)
                    return photo
                except Exception:
                    pass
            # Fallback gradient
            return _render_gradient(["#1A1A2E", "#16213E"])

        elif mode == WallpaperMode.VIDEO_LOOP:
            # Placeholder — returns a stylised frame
            img = _render_gradient(["#0D0D2B", "#00D2FF"])
            draw = ImageDraw.Draw(img)
            draw.text((WIDTH // 2 - 120, HEIGHT // 2 - 20),
                      "▶  VIDEO_LOOP (placeholder)", fill=(255, 255, 255))
            return img

        return Image.new("RGB", (WIDTH, HEIGHT), (10, 10, 20))

    def _add_stars(self, img: "Image.Image") -> "Image.Image":
        """Overlay a simple randomised star field."""
        import random
        draw = ImageDraw.Draw(img)
        rng = random.Random(42)
        for _ in range(300):
            x = rng.randint(0, WIDTH)
            y = rng.randint(0, HEIGHT // 2)
            brightness = rng.randint(160, 255)
            r = rng.choice([1, 1, 1, 2])
            draw.ellipse([x - r, y - r, x + r, y + r],
                         fill=(brightness, brightness, brightness))
        return img

    # ------------------------------------------------------------------ effects
    def apply_depth_effect(self, subject_layer: "Image.Image") -> "Image.Image":
        """
        Composite a subject layer over the blurred wallpaper for depth-of-field.
        subject_layer must be RGBA.
        """
        bg = self.render()
        bg_blur = bg.filter(ImageFilter.GaussianBlur(radius=16))
        if subject_layer.mode != "RGBA":
            subject_layer = subject_layer.convert("RGBA")
        bg_blur.paste(subject_layer, (0, 0), subject_layer)
        return bg_blur

    def apply_blur(self, amount: float) -> "Image.Image":
        """Return wallpaper with Gaussian blur applied (amount = blur radius)."""
        img = self.render()
        return img.filter(ImageFilter.GaussianBlur(radius=max(0, amount)))

    def apply_dim(self, amount: float) -> "Image.Image":
        """
        Dim the wallpaper. amount in [0.0, 1.0] — 0.0 = no dim, 1.0 = fully black.
        """
        img = self.render().convert("RGBA")
        overlay_alpha = int(min(255, max(0, amount * 255)))
        overlay = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, overlay_alpha))
        result = Image.alpha_composite(img, overlay)
        return result.convert("RGB")

    # ------------------------------------------------------------------ shuffle
    def schedule_shuffle(self, interval_minutes: float) -> None:
        """Start auto-shuffling PHOTO_SHUFFLE wallpaper every interval_minutes."""
        if self._shuffle_timer:
            self._shuffle_timer.cancel()
        interval_seconds = interval_minutes * 60

        def _advance():
            self._photo_index += 1
            self._save_config()
            # reschedule
            self.schedule_shuffle(interval_minutes)

        self._shuffle_timer = threading.Timer(interval_seconds, _advance)
        self._shuffle_timer.daemon = True
        self._shuffle_timer.start()

    def stop_shuffle(self) -> None:
        """Stop the shuffle timer."""
        if self._shuffle_timer:
            self._shuffle_timer.cancel()
            self._shuffle_timer = None
