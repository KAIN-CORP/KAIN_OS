"""
kain_accessibility_manager.py – KAIN_OS Section 32
Full P0 Accessibility Suite: VoiceOver/TalkBack, Magnifier, Display Accommodations,
Hearing, Motor, Vision, Live Captions.

iOS 18 / Android 15 / Apple Watch class accessibility.
"""

from __future__ import annotations

import json
import logging
import os
import platform
import subprocess
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

SETTINGS_PATH = Path(__file__).resolve().parents[2] / "services" / "settings" / "system_settings.json"

COLOR_FILTER_MODES = {"NONE", "GRAYSCALE", "PROTANOPIA", "DEUTERANOPIA", "TRITANOPIA"}
SOUND_TYPES = {"DOORBELL", "ALARM", "DOG_BARK", "SIREN", "BABY_CRY"}


# ---------------------------------------------------------------------------
# TTS helper
# ---------------------------------------------------------------------------

def _speak_tts(text: str) -> None:
    """Invoke the system TTS engine without blocking."""
    try:
        if platform.system() == "Windows":
            ps_script = (
                "Add-Type -AssemblyName System.Speech; "
                f"$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
                f"$s.Speak('{text.replace(chr(39), '')}');"
            )
            subprocess.Popen(
                ["powershell", "-Command", ps_script],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        else:
            subprocess.Popen(
                ["espeak", text],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
    except FileNotFoundError:
        logger.debug("TTS binary not available; text: %s", text)


# ---------------------------------------------------------------------------
# Magnifier overlay (Tk-based, 300×300 zoom box)
# ---------------------------------------------------------------------------

class MagnifierOverlay:
    """Renders a 300×300 zoom box following the mouse cursor.

    When a Tk canvas is provided the overlay attempts to draw on it;
    otherwise it logs the zoom event (useful for headless tests).
    """

    def __init__(
        self,
        canvas: Any = None,
        zoom_factor: float = 2.0,
        follow_pointer: bool = True,
    ) -> None:
        self.canvas = canvas
        self.zoom_factor = zoom_factor
        self.follow_pointer = follow_pointer
        self._running = False
        self._thread: Optional[threading.Thread] = None
        logger.info(
            "MagnifierOverlay init: zoom=%.1fx follow_pointer=%s",
            zoom_factor,
            follow_pointer,
        )

    def start(self) -> None:
        self._running = True
        if self.canvas and self.follow_pointer:
            self._thread = threading.Thread(target=self._track_loop, daemon=True)
            self._thread.start()
        logger.info("MagnifierOverlay started")

    def stop(self) -> None:
        self._running = False
        logger.info("MagnifierOverlay stopped")

    def render_at(self, x: int, y: int) -> Dict[str, Any]:
        """Render the zoom box centred at (x, y). Returns render metadata."""
        region = {
            "x": x - 75,
            "y": y - 75,
            "w": 150,
            "h": 150,
        }
        overlay = {
            "x": x - 150,
            "y": y - 150,
            "w": 300,
            "h": 300,
            "zoom": self.zoom_factor,
        }
        if self.canvas:
            try:
                self.canvas.delete("magnifier")
                self.canvas.create_rectangle(
                    overlay["x"],
                    overlay["y"],
                    overlay["x"] + overlay["w"],
                    overlay["y"] + overlay["h"],
                    outline="yellow",
                    width=2,
                    tags="magnifier",
                )
            except Exception:
                pass
        return {"region": region, "overlay": overlay}

    def _track_loop(self) -> None:
        while self._running:
            try:
                x = self.canvas.winfo_pointerx() - self.canvas.winfo_rootx()
                y = self.canvas.winfo_pointery() - self.canvas.winfo_rooty()
                self.canvas.after(0, lambda _x=x, _y=y: self.render_at(_x, _y))
            except Exception:
                pass
            time.sleep(0.05)


# ---------------------------------------------------------------------------
# Live Caption overlay (simulated)
# ---------------------------------------------------------------------------

class LiveCaptionOverlay:
    """400×60 px overlay at the bottom of the canvas; auto-scrolls caption text."""

    SAMPLE_CAPTIONS = [
        "KAIN_OS live caption active.",
        "Transcribing audio in real time…",
        "No speech detected.",
        "Background noise filtered.",
    ]

    def __init__(self, canvas: Any = None) -> None:
        self.canvas = canvas
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._index = 0
        logger.info("LiveCaptionOverlay init")

    def start(self) -> None:
        self._running = True
        self._thread = threading.Thread(target=self._update_loop, daemon=True)
        self._thread.start()
        logger.info("LiveCaptionOverlay started")

    def stop(self) -> None:
        self._running = False
        logger.info("LiveCaptionOverlay stopped")

    def _update_loop(self) -> None:
        while self._running:
            text = self.SAMPLE_CAPTIONS[self._index % len(self.SAMPLE_CAPTIONS)]
            self._render(text)
            self._index += 1
            time.sleep(3)

    def _render(self, text: str) -> None:
        if self.canvas:
            try:
                h = self.canvas.winfo_height() or 600
                self.canvas.delete("caption_overlay")
                self.canvas.create_rectangle(
                    0, h - 60, 400, h,
                    fill="#000000cc",
                    tags="caption_overlay",
                )
                self.canvas.create_text(
                    200, h - 30,
                    text=text,
                    fill="white",
                    font=("Helvetica", 12),
                    tags="caption_overlay",
                )
            except Exception:
                pass
        logger.debug("LiveCaption: %s", text)


# ---------------------------------------------------------------------------
# AssistiveTouch overlay menu
# ---------------------------------------------------------------------------

class AssistiveTouchMenu:
    """Virtual floating button with Home, Reachability, Screenshot, Lock, Volume."""

    ACTIONS = ["Home", "Reachability", "Screenshot", "Lock", "Volume Up", "Volume Down"]

    def __init__(self, canvas: Any = None) -> None:
        self.canvas = canvas
        self.visible = False
        logger.info("AssistiveTouchMenu init")

    def show(self) -> None:
        self.visible = True
        logger.info("AssistiveTouch menu shown: %s", self.ACTIONS)
        if self.canvas:
            try:
                self._draw()
            except Exception:
                pass

    def hide(self) -> None:
        self.visible = False
        if self.canvas:
            try:
                self.canvas.delete("assistive_touch")
            except Exception:
                pass

    def activate(self, action: str) -> str:
        """Simulate activating an AssistiveTouch action."""
        if action not in self.ACTIONS:
            return f"Unknown action: {action}"
        logger.info("AssistiveTouch action: %s", action)
        return f"ACTION:{action}"

    def _draw(self) -> None:
        self.canvas.delete("assistive_touch")
        self.canvas.create_oval(20, 20, 70, 70, fill="#44444488", tags="assistive_touch")
        self.canvas.create_text(45, 45, text="⊕", fill="white", font=("Helvetica", 18),
                                tags="assistive_touch")


# ---------------------------------------------------------------------------
# AccessibilityManager
# ---------------------------------------------------------------------------

class AccessibilityManager:
    """
    KAIN_OS Accessibility Manager.

    Covers all P0 accessibility features matching iOS 18 Accessibility + Android 15
    TalkBack + Accessibility Suite.
    """

    # Feature registry with defaults
    _DEFAULT_FEATURES: Dict[str, Any] = {
        # Vision
        "screen_reader": False,
        "bold_text": False,
        "larger_text_scale": 1.0,
        "button_shapes": False,
        "on_off_labels": False,
        "reduce_motion": False,
        "increase_contrast": False,
        "reduce_transparency": False,
        # Display
        "color_filter": "NONE",
        "inverted_colors": False,
        # Hearing
        "mono_audio": False,
        "loud_sounds_limit_db": 85,
        # Motor
        "touch_hold_duration_ms": 500,
        "touch_ignore_repeat": True,
        "tap_assistance": True,
        "assistive_touch": False,
        # Captions
        "live_captions": False,
        # Magnifier
        "magnifier": False,
        "magnifier_zoom_factor": 2.0,
    }

    def __init__(self, settings_path: Optional[Path] = None) -> None:
        self._settings_path = settings_path or SETTINGS_PATH
        self._features: Dict[str, Any] = dict(self._DEFAULT_FEATURES)
        self._magnifier: Optional[MagnifierOverlay] = None
        self._caption_overlay: Optional[LiveCaptionOverlay] = None
        self._assistive_touch: Optional[AssistiveTouchMenu] = None
        self._load_settings()

    # ------------------------------------------------------------------
    # Persistence
    # ------------------------------------------------------------------

    def _load_settings(self) -> None:
        try:
            with open(self._settings_path) as f:
                data = json.load(f)
            saved = data.get("accessibility", {})
            self._features.update(saved)
            logger.info("Accessibility settings loaded from %s", self._settings_path)
        except FileNotFoundError:
            logger.debug("No settings file found; using defaults")
        except json.JSONDecodeError as e:
            logger.error("Settings JSON parse error: %s", e)

    def _save_settings(self) -> None:
        try:
            self._settings_path.parent.mkdir(parents=True, exist_ok=True)
            data: Dict[str, Any] = {}
            if self._settings_path.exists():
                with open(self._settings_path) as f:
                    data = json.load(f)
            data["accessibility"] = self._features
            with open(self._settings_path, "w") as f:
                json.dump(data, f, indent=2)
        except Exception as e:
            logger.error("Failed to save accessibility settings: %s", e)

    # ------------------------------------------------------------------
    # Generic feature toggle
    # ------------------------------------------------------------------

    def enable(self, feature_name: str) -> None:
        """Enable a boolean accessibility feature."""
        if feature_name not in self._features:
            raise KeyError(f"Unknown feature: {feature_name!r}")
        self._features[feature_name] = True
        logger.info("Accessibility feature ENABLED: %s", feature_name)
        self._save_settings()

    def disable(self, feature_name: str) -> None:
        """Disable a boolean accessibility feature."""
        if feature_name not in self._features:
            raise KeyError(f"Unknown feature: {feature_name!r}")
        self._features[feature_name] = False
        logger.info("Accessibility feature DISABLED: %s", feature_name)
        self._save_settings()

    def is_enabled(self, feature_name: str) -> bool:
        val = self._features.get(feature_name, False)
        return bool(val)

    def get_status(self) -> Dict[str, Any]:
        """Return current state of all accessibility features."""
        return dict(self._features)

    # ------------------------------------------------------------------
    # a) VoiceOver / TalkBack screen reader
    # ------------------------------------------------------------------

    def speak_element(
        self,
        widget_desc: str,
        role: str = "GENERIC",
        value: str = "",
    ) -> str:
        """Announce a UI element via the system TTS."""
        if not self._features.get("screen_reader"):
            return "screen_reader:disabled"
        text = f"{widget_desc}. {role}. {value}".strip(". ")
        logger.info("VoiceOver/TalkBack: %s", text)
        _speak_tts(text)
        return f"spoken:{text}"

    # ------------------------------------------------------------------
    # b) Magnifier
    # ------------------------------------------------------------------

    def init_magnifier(
        self,
        canvas: Any = None,
        zoom_factor: float = 2.0,
        follow_pointer: bool = True,
    ) -> MagnifierOverlay:
        self._magnifier = MagnifierOverlay(canvas, zoom_factor, follow_pointer)
        self._features["magnifier_zoom_factor"] = zoom_factor
        if self._features.get("magnifier"):
            self._magnifier.start()
        self._save_settings()
        return self._magnifier

    # ------------------------------------------------------------------
    # c) Display Accommodations
    # ------------------------------------------------------------------

    def color_filter(self, mode: str) -> None:
        """Apply a colour-deficiency filter.

        Args:
            mode: One of NONE | GRAYSCALE | PROTANOPIA | DEUTERANOPIA | TRITANOPIA
        """
        if mode not in COLOR_FILTER_MODES:
            raise ValueError(f"Invalid color_filter mode: {mode!r}. Valid: {COLOR_FILTER_MODES}")
        self._features["color_filter"] = mode
        logger.info("Color filter set to: %s", mode)
        self._save_settings()

    def apply_inverted_colors(self, canvas: Any = None) -> str:
        """Toggle colour inversion on `canvas` (Smart Invert simulation)."""
        self._features["inverted_colors"] = not self._features.get("inverted_colors", False)
        state = "ON" if self._features["inverted_colors"] else "OFF"
        logger.info("Inverted colours: %s", state)
        if canvas:
            try:
                bg = canvas.cget("bg")
                new_bg = "#ffffff" if bg in ("#000000", "black") else "#000000"
                canvas.config(bg=new_bg)
            except Exception:
                pass
        self._save_settings()
        return state

    def apply_reduce_transparency(self, canvas: Any = None) -> str:
        """Toggle reduce-transparency mode."""
        self._features["reduce_transparency"] = not self._features.get("reduce_transparency", False)
        state = "ON" if self._features["reduce_transparency"] else "OFF"
        logger.info("Reduce transparency: %s", state)
        self._save_settings()
        return state

    # ------------------------------------------------------------------
    # d) Hearing
    # ------------------------------------------------------------------

    def mono_audio(self, enabled: bool) -> None:
        """Enable/disable mono audio mixing."""
        self._features["mono_audio"] = enabled
        logger.info("Mono audio: %s", "ON" if enabled else "OFF")
        self._save_settings()

    def reduce_loud_sounds(self, limit_db: int = 85) -> None:
        """Cap audio output at limit_db decibels."""
        self._features["loud_sounds_limit_db"] = limit_db
        logger.info("Reduce loud sounds: limit=%d dB", limit_db)
        self._save_settings()

    def sound_recognition_alert(self, sound_type: str) -> Dict[str, str]:
        """Simulate a sound recognition notification.

        Args:
            sound_type: One of DOORBELL | ALARM | DOG_BARK | SIREN | BABY_CRY
        """
        if sound_type not in SOUND_TYPES:
            raise ValueError(f"Invalid sound_type: {sound_type!r}. Valid: {SOUND_TYPES}")
        notification = {
            "type": "SOUND_RECOGNITION",
            "sound": sound_type,
            "timestamp": str(time.time()),
            "message": f"Sound detected: {sound_type.replace('_', ' ').title()}",
        }
        logger.info("Sound recognition alert: %s", notification)
        return notification

    # ------------------------------------------------------------------
    # e) Motor
    # ------------------------------------------------------------------

    def touch_accommodations(
        self,
        hold_duration_ms: int = 500,
        ignore_repeat: bool = True,
        tap_assistance: bool = True,
    ) -> None:
        self._features["touch_hold_duration_ms"] = hold_duration_ms
        self._features["touch_ignore_repeat"] = ignore_repeat
        self._features["tap_assistance"] = tap_assistance
        logger.info(
            "Touch accommodations: hold=%dms ignore_repeat=%s tap_assistance=%s",
            hold_duration_ms, ignore_repeat, tap_assistance,
        )
        self._save_settings()

    def init_assistive_touch(self, canvas: Any = None) -> AssistiveTouchMenu:
        self._assistive_touch = AssistiveTouchMenu(canvas)
        self._features["assistive_touch"] = True
        if self._features.get("assistive_touch"):
            self._assistive_touch.show()
        self._save_settings()
        return self._assistive_touch

    # ------------------------------------------------------------------
    # f) Vision
    # ------------------------------------------------------------------

    def bold_text(self, enabled: bool) -> None:
        self._features["bold_text"] = enabled
        logger.info("Bold text: %s", "ON" if enabled else "OFF")
        self._save_settings()

    def larger_text(self, scale: float) -> None:
        if not (0.5 <= scale <= 3.0):
            raise ValueError("Text scale must be between 0.5 and 3.0")
        self._features["larger_text_scale"] = scale
        logger.info("Larger text scale: %.1f", scale)
        self._save_settings()

    def button_shapes(self, enabled: bool) -> None:
        self._features["button_shapes"] = enabled
        logger.info("Button shapes: %s", "ON" if enabled else "OFF")
        self._save_settings()

    def on_off_labels(self, enabled: bool) -> None:
        self._features["on_off_labels"] = enabled
        logger.info("On/Off labels: %s", "ON" if enabled else "OFF")
        self._save_settings()

    def reduce_motion(self, enabled: bool) -> None:
        self._features["reduce_motion"] = enabled
        logger.info("Reduce motion: %s", "ON" if enabled else "OFF")
        self._save_settings()

    def increase_contrast(self, enabled: bool) -> None:
        self._features["increase_contrast"] = enabled
        logger.info("Increase contrast: %s", "ON" if enabled else "OFF")
        self._save_settings()

    # ------------------------------------------------------------------
    # g) Live Captions
    # ------------------------------------------------------------------

    def init_live_captions(self, canvas: Any = None) -> LiveCaptionOverlay:
        self._caption_overlay = LiveCaptionOverlay(canvas)
        self._features["live_captions"] = True
        self._caption_overlay.start()
        self._save_settings()
        return self._caption_overlay
