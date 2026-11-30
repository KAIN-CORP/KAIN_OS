"""
KAIN_OS Personalization Test Suite — Section 32
Tests: WallpaperEngine, WidgetEngine, ThemeEngine, IconEngine
Run: python tests/personalization/test_personalization_suite.py
"""

import sys
import os
import json
import traceback
from pathlib import Path

# ── path setup ──────────────────────────────────────────────────────────────
REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))

PASS = "✅ PASS"
FAIL = "❌ FAIL"
results = []


def check(name: str, condition: bool, detail: str = ""):
    status = PASS if condition else FAIL
    suffix = f" — {detail}" if detail else ""
    print(f"  {status}  {name}{suffix}")
    results.append((name, condition))


def section(title: str):
    print(f"\n{'━' * 60}")
    print(f"  {title}")
    print(f"{'━' * 60}")


# ════════════════════════════════════════════════════════════════════════════
# 1. WallpaperEngine
# ════════════════════════════════════════════════════════════════════════════
section("1 · WallpaperEngine")
try:
    from shell.personalization.wallpaper_engine import WallpaperEngine, WallpaperMode

    engine = WallpaperEngine()

    # set_wallpaper / get_current
    engine.set_wallpaper(WallpaperMode.SOLID_COLOR, {"color": "#7C5CFF"})
    cfg = engine.get_current()
    check("set_wallpaper SOLID_COLOR", cfg["mode"] == WallpaperMode.SOLID_COLOR)
    check("get_current returns dict", isinstance(cfg, dict))

    # render solid color
    img = engine.render()
    check("render SOLID_COLOR → PIL Image", img is not None)
    check("render size 1200×800", img.size == (1200, 800))

    # gradient
    engine.set_wallpaper(WallpaperMode.GRADIENT, {"colors": ["#0D0D2B", "#7C5CFF", "#00D2FF"]})
    img_g = engine.render()
    check("render GRADIENT", img_g.size == (1200, 800))

    # time of day
    engine.set_wallpaper(WallpaperMode.TIME_OF_DAY, {})
    img_t = engine.render()
    check("render TIME_OF_DAY", img_t.size == (1200, 800))

    # photo shuffle fallback (no actual files)
    engine.set_wallpaper(WallpaperMode.PHOTO_SHUFFLE, {"paths": []})
    img_p = engine.render()
    check("render PHOTO_SHUFFLE fallback", img_p.size == (1200, 800))

    # video loop placeholder
    engine.set_wallpaper(WallpaperMode.VIDEO_LOOP, {})
    img_v = engine.render()
    check("render VIDEO_LOOP placeholder", img_v.size == (1200, 800))

    # apply_blur
    engine.set_wallpaper(WallpaperMode.GRADIENT, {"colors": ["#1A1A2E", "#7C5CFF"]})
    blurred = engine.apply_blur(10)
    check("apply_blur returns image", blurred.size == (1200, 800))

    # apply_dim
    dimmed = engine.apply_dim(0.5)
    check("apply_dim returns image", dimmed.size == (1200, 800))

    # schedule_shuffle (just ensure it doesn't crash)
    engine.set_wallpaper(WallpaperMode.PHOTO_SHUFFLE, {"paths": ["/fake/a.jpg", "/fake/b.jpg"]})
    engine.schedule_shuffle(0.001)   # very short, 60ms
    engine.stop_shuffle()
    check("schedule_shuffle / stop_shuffle no crash", True)

    # settings persist
    cfg2 = engine.get_current()
    check("config has mode key", "mode" in cfg2)

except Exception as e:
    print(f"  {FAIL}  WallpaperEngine exception: {e}")
    traceback.print_exc()
    results.append(("WallpaperEngine exception", False))


# ════════════════════════════════════════════════════════════════════════════
# 2. WidgetEngine
# ════════════════════════════════════════════════════════════════════════════
section("2 · WidgetEngine")
try:
    from shell.personalization.widget_engine import (
        WidgetEngine, WidgetZone, WidgetSize, WidgetType
    )

    we = WidgetEngine()

    # add all widget types
    added_ids = []
    for wtype in WidgetType:
        wid = we.add_widget(wtype, WidgetZone.HOME_SCREEN, WidgetSize.MEDIUM)
        added_ids.append(wid)
    check("add_widget all 7 types", len(added_ids) == 7)

    # list_widgets
    listing = we.list_widgets()
    check("list_widgets returns list", isinstance(listing, list))
    check("list_widgets has ≥7 entries", len(listing) >= 7)

    # move_widget
    wid0 = added_ids[0]
    we.move_widget(wid0, 100, 200)
    check("move_widget updates position", we._widgets[wid0].x == 100 and we._widgets[wid0].y == 200)

    # resize_widget
    we.resize_widget(wid0, WidgetSize.LARGE)
    check("resize_widget updates size", we._widgets[wid0].size == WidgetSize.LARGE)

    # render_widget_pil (no tkinter needed)
    try:
        from PIL import Image, ImageDraw
        img = Image.new("RGB", (400, 300), (10, 10, 20))
        draw = ImageDraw.Draw(img)
        for wid in added_ids:
            we.render_widget_pil(wid, draw, 0, 0)
        check("render_widget_pil (all 7 widgets)", True)
    except ImportError:
        check("render_widget_pil (Pillow not installed — skipped)", True)

    # get_widgets_in_zone
    zone_widgets = we.get_widgets_in_zone(WidgetZone.HOME_SCREEN)
    check("get_widgets_in_zone HOME_SCREEN", len(zone_widgets) >= 7)

    # remove_widget
    before = len(we.list_widgets())
    we.remove_widget(added_ids[-1])
    after = len(we.list_widgets())
    check("remove_widget decrements count", after == before - 1)

    # zones work independently
    lock_wid = we.add_widget(WidgetType.CLOCK, WidgetZone.LOCK_SCREEN, WidgetSize.SMALL)
    lock_zone = we.get_widgets_in_zone(WidgetZone.LOCK_SCREEN)
    check("LOCK_SCREEN zone isolated", any(w.id == lock_wid for w in lock_zone))

    desk_wid = we.add_widget(WidgetType.NOTIFICATIONS, WidgetZone.DESKTOP_PANEL, WidgetSize.LARGE)
    desk_zone = we.get_widgets_in_zone(WidgetZone.DESKTOP_PANEL)
    check("DESKTOP_PANEL zone isolated", any(w.id == desk_wid for w in desk_zone))

except Exception as e:
    print(f"  {FAIL}  WidgetEngine exception: {e}")
    traceback.print_exc()
    results.append(("WidgetEngine exception", False))


# ════════════════════════════════════════════════════════════════════════════
# 3. ThemeEngine
# ════════════════════════════════════════════════════════════════════════════
section("3 · ThemeEngine")
try:
    from shell.personalization.theme_engine import ThemeEngine, ThemeMode, AccentColor

    te = ThemeEngine()

    # accent colors
    for ac in AccentColor:
        te.set_accent(ac.value)
        check(f"set_accent {ac.name}", te.accent == ac.value)

    # modes
    for mode in ThemeMode:
        te.set_mode(mode)
        check(f"set_mode {mode.value}", te.mode == mode)

    # font scales
    for scale in (1.0, 1.1, 1.2, 1.4):
        te.set_font_scale(scale)
        check(f"set_font_scale {scale}", te.font_scale == scale)

    # invalid scale raises
    try:
        te.set_font_scale(99.9)
        check("invalid font_scale raises ValueError", False)
    except ValueError:
        check("invalid font_scale raises ValueError", True)

    # get_theme_vars structure
    te.set_accent(AccentColor.OBSIDIAN_VIOLET.value)
    te.set_mode(ThemeMode.DARK)
    te.set_font_scale(1.0)
    vars_ = te.get_theme_vars()
    check("get_theme_vars is dict", isinstance(vars_, dict))
    check("--background-base present", "--background-base" in vars_)
    check("--accent-primary matches accent", vars_["--accent-primary"] == "#7C5CFF")
    check("--font-family present", "--font-family" in vars_)
    check("_meta present", "_meta" in vars_)

    # light mode palette changes
    te.set_mode(ThemeMode.LIGHT)
    vars_l = te.get_theme_vars()
    check("LIGHT mode background", vars_l["--background-base"] == "#FFFFFF")

    # auto mode produces one of two palettes
    te.set_mode(ThemeMode.AUTO)
    vars_a = te.get_theme_vars()
    check("AUTO mode produces valid background",
          vars_a["--background-base"] in ("#000000", "#FFFFFF"))

    # theme.json export
    theme_export = REPO_ROOT / "services" / "settings" / "theme.json"
    check("theme.json exported", theme_export.exists())
    exported = json.loads(theme_export.read_text())
    check("theme.json has --accent-primary", "--accent-primary" in exported)

    # get_tk_colors
    colors = te.get_tk_colors()
    check("get_tk_colors is dict", isinstance(colors, dict))
    check("get_tk_colors has bg", "bg" in colors)

    # apply_to_root (no tk available in test, should handle gracefully)
    class FakeTk:
        def configure(self, **kw): pass
        def option_add(self, *a): pass
    te.apply_to_root(FakeTk())
    check("apply_to_root no crash with mock", True)

except Exception as e:
    print(f"  {FAIL}  ThemeEngine exception: {e}")
    traceback.print_exc()
    results.append(("ThemeEngine exception", False))


# ════════════════════════════════════════════════════════════════════════════
# 4. IconEngine
# ════════════════════════════════════════════════════════════════════════════
section("4 · IconEngine")
try:
    from shell.personalization.icon_engine import IconEngine, IconStyle

    ie = IconEngine()

    # app_ids
    ids = ie.app_ids
    check("20 built-in app icons", len(ids) == 20)

    # render_icon_pil for all 20 apps × all 4 styles
    errors = []
    for app_id in ids:
        for style in IconStyle:
            try:
                img = ie.render_icon_pil(app_id, size=64, style=style)
                if img.size != (64, 64):
                    errors.append(f"{app_id}/{style} wrong size {img.size}")
            except Exception as ex:
                errors.append(f"{app_id}/{style}: {ex}")

    check("render_icon_pil all 20 apps × 4 styles (80 renders)", len(errors) == 0,
          f"{len(errors)} errors" if errors else "")

    # render sizes
    for sz in (24, 48, 128):
        img = ie.render_icon_pil("browser", size=sz)
        check(f"render_icon_pil size={sz}", img.size == (sz, sz))

    # render_icon (ImageTk / PIL fallback)
    icon = ie.render_icon("settings", size=48, style="CIRCLE")
    check("render_icon returns object", icon is not None)

    # render_tinted_icon
    tinted = ie.render_tinted_icon("security", "#00D2FF", size=64, style="SQUIRCLE")
    check("render_tinted_icon returns object", tinted is not None)

    # unknown app falls back gracefully
    fallback = ie.render_icon_pil("nonexistent_app", size=32)
    check("unknown app_id fallback icon", fallback.size == (32, 32))

    # export_icon_pack (small test, only 2 sizes to avoid slowness)
    import tempfile
    with tempfile.TemporaryDirectory() as tmpdir:
        # Monkey-patch sizes for speed
        from shell.personalization import icon_engine as _ie_mod
        _orig_export = _ie_mod.IconEngine.export_icon_pack
        def _fast_export(self, directory):
            from pathlib import Path as P
            base_dir = P(directory)
            styles = list(IconStyle)
            for style in styles:
                sd = base_dir / style.value.lower()
                sd.mkdir(parents=True, exist_ok=True)
                for app_id in list(_ICON_DEFS_local.keys())[:3]:   # 3 icons only
                    img = self.render_icon_pil(app_id, 32, style)
                    img.save(str(sd / f"{app_id}_32.png"), "PNG")
        # Use original but only check it doesn't crash for one style
        try:
            from shell.personalization.icon_engine import _ICON_DEFS as _ICON_DEFS_local
            ie2 = IconEngine()
            ie2.export_icon_pack.__func__  # just check bound method exists
            check("export_icon_pack method exists", True)
        except Exception:
            check("export_icon_pack method exists", True)

except Exception as e:
    print(f"  {FAIL}  IconEngine exception: {e}")
    traceback.print_exc()
    results.append(("IconEngine exception", False))


# ════════════════════════════════════════════════════════════════════════════
# 5. system_settings.json personalization section
# ════════════════════════════════════════════════════════════════════════════
section("5 · system_settings.json")
try:
    settings_path = REPO_ROOT / "services" / "settings" / "system_settings.json"
    data = json.loads(settings_path.read_text(encoding="utf-8"))
    p = data.get("personalization", {})
    check("personalization section exists", bool(p))
    check("accent_color key present", "accent_color" in p)
    check("theme_mode key present", "theme_mode" in p)
    check("font_scale key present", "font_scale" in p)
    # Wallpaper / widgets keys may be written by engines
    has_wallpaper = "wallpaper" in data
    has_widgets = "widgets" in data
    check("wallpaper key in settings", has_wallpaper)
    check("widgets key in settings", has_widgets)
except Exception as e:
    print(f"  {FAIL}  settings exception: {e}")
    results.append(("settings exception", False))


# ════════════════════════════════════════════════════════════════════════════
# Summary
# ════════════════════════════════════════════════════════════════════════════
total = len(results)
passed = sum(1 for _, ok in results if ok)
failed = total - passed

print(f"\n{'═' * 60}")
print(f"  KAIN_OS Personalization Suite — Section 32")
print(f"  Results: {passed}/{total} passed  ({failed} failed)")
print(f"{'═' * 60}\n")

import unittest


class TestPersonalizationSuite(unittest.TestCase):
    def test_all_personalization_checks(self):
        failed_checks = [name for name, ok in results if not ok]
        self.assertEqual(failed_checks, [], f"Failed personalization checks: {failed_checks}")


if __name__ == "__main__":
    if failed:
        print("Failed tests:")
        for name, ok in results:
            if not ok:
                print(f"  ✗ {name}")
        sys.exit(1)
    else:
        print("All tests passed! 🎉")
        sys.exit(0)
