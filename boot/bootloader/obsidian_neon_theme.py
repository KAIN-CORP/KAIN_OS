"""obsidian_neon_theme.py — Shared Obsidian Neon Bootloader Theme across Desktop, Tablet, and Mobile."""

from __future__ import annotations

from pathlib import Path

OBSIDIAN_NEON_PALETTE = {
    "background": "#070810",
    "surface": "#0E101C",
    "accent": "#7C5CFF",
    "secondary": "#00D2FF",
    "text": "#F8FAFC",
    "muted": "#94A3B8",
    "recovery_accent": "#F59E0B",
}


def generate_grub_theme_txt(touch_mode: bool = False) -> str:
    """Return GRUB2 theme.txt matching KAIN_OS Obsidian Neon aesthetic."""
    item_h = 64 if touch_mode else 38
    item_sp = 14 if touch_mode else 8
    font_sz = 20 if touch_mode else 16
    title = "KAIN_OS Slate (Touch Bootloader)" if touch_mode else "KAIN_OS Horizon Bootloader"
    return f"""# KAIN_OS Obsidian Neon GRUB2 Theme
desktop-color: "{OBSIDIAN_NEON_PALETTE['background']}"
title-text: "{title}"
title-color: "{OBSIDIAN_NEON_PALETTE['accent']}"
title-font: "DejaVu Sans Bold {font_sz + 4}"
terminal-box: "terminal_box_*.png"
terminal-font: "DejaVu Sans Mono 14"

+ boot_menu {{
    left = 18%
    top = 26%
    width = 64%
    height = 52%
    item_color = "{OBSIDIAN_NEON_PALETTE['muted']}"
    selected_item_color = "{OBSIDIAN_NEON_PALETTE['text']}"
    selected_item_pixmap_style = "select_*.png"
    icon_width = {36 if touch_mode else 24}
    icon_height = {36 if touch_mode else 24}
    item_height = {item_h}
    item_padding = 12
    item_spacing = {item_sp}
    scrollbar = false
}}

+ progress_bar {{
    id = "__timeout__"
    left = 22%
    top = 82%
    width = 56%
    height = 14
    fg_color = "{OBSIDIAN_NEON_PALETTE['secondary']}"
    bg_color = "{OBSIDIAN_NEON_PALETTE['surface']}"
    border_color = "{OBSIDIAN_NEON_PALETTE['accent']}"
    text = "@TIMEOUT_NOTIFICATION_LONG@"
    text_color = "{OBSIDIAN_NEON_PALETTE['text']}"
}}

+ label {{
    left = 18%
    top = 88%
    width = 64%
    align = "center"
    color = "{OBSIDIAN_NEON_PALETTE['muted']}"
    text = "{'Tap entry or press Power + Vol-Up for Recovery' if touch_mode else 'Enter: Boot  |  Down: KAIN_OS (recovery mode)  |  Esc: Console'}"
}}
"""


def write_shared_theme(out_dir: Path, touch_mode: bool = False) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    theme_path = out_dir / "theme.txt"
    theme_path.write_text(generate_grub_theme_txt(touch_mode=touch_mode), encoding="utf-8")
    return theme_path
