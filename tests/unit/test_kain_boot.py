#!/usr/bin/env python3
"""Tests for KAIN_OS cinematic boot animation (no display needed for pure logic;
rendering tested when a display is available)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from boot.kain_boot import (  # noqa: E402
    BOOT_THEMES, HANDOFF_MS, MIN_BOOT_MS, BootDirector, BootTheme, DIAMOND,
    diamond_points, render_boot,
)


def test_three_candidates_present():
    assert BOOT_THEMES == ("neon_pulse", "particle_bloom", "aurora_drift")
    for name in BOOT_THEMES:
        p = ROOT / "boot" / "themes" / name / "theme.json"
        assert p.exists(), p
        t = BootTheme.load(name)
        assert t.name == name
        assert t.label


def test_theme_load_unknown_falls_back():
    assert BootTheme.load("nope").name == "neon_pulse"


def test_diamond_mark_original():
    pts = diamond_points(50, 50, 100)
    assert len(pts) == 4
    # diamond: top, right, bottom, left
    assert pts[0][1] < pts[1][1] and pts[2][1] > pts[1][1]
    assert DIAMOND[0] == (0.5, 0.06)


def test_min_boot_and_handoff_timing():
    assert MIN_BOOT_MS >= 2000
    assert HANDOFF_MS > 0


def test_render_stages_when_display_available():
    try:
        import tkinter as tk
    except Exception:
        return
    try:
        root = tk.Tk()
    except Exception:
        return
    root.withdraw()
    try:
        c = tk.Canvas(root, width=390, height=844); c.pack()
        theme = BootTheme.load("neon_pulse")
        # stage 1 power-on
        render_boot(c, 390, 844, elapsed_ms=100, progress=0.0, status="x", theme=theme)
        assert len(c.find_all()) >= 1
        c_count_stage1 = len(c.find_all())
        # stage 2 logo
        render_boot(c, 390, 844, elapsed_ms=1500, progress=0.0, status="x", theme=theme)
        assert len(c.find_all()) > c_count_stage1
        # stage 3 loading after 2.5s
        render_boot(c, 390, 844, elapsed_ms=3200, progress=0.5, status="Loading apps…", theme=theme)
        assert len(c.find_all()) > 0
        # reduced motion
        render_boot(c, 390, 844, elapsed_ms=1500, progress=0.5, status="x", theme=theme, reduced_motion=True)
        assert len(c.find_all()) >= 1
        # shutdown
        render_boot(c, 390, 844, elapsed_ms=0, progress=1.0, status="", theme=theme, shutdown=True)
        assert len(c.find_all()) >= 1
        # low battery + charging
        render_boot(c, 390, 844, elapsed_ms=3000, progress=0.5, status="x", theme=theme, low_battery=True)
        assert len(c.find_all()) >= 1
        # all three device sizes render without error
        for w, h in [(390, 844), (820, 1180), (1920, 1080)]:
            render_boot(c, w, h, elapsed_ms=2000, progress=0.4, status="x", theme=theme, device="phone")
        root.update_idletasks(); root.update()
    finally:
        root.destroy()


def test_boot_director_real_progress_and_min_time():
    try:
        import tkinter as tk
    except Exception:
        return
    try:
        root = tk.Tk(); root.withdraw()
    except Exception:
        return
    try:
        c = tk.Canvas(root, width=390, height=844); c.pack()
        done = {"v": False}; chime = {"v": False}
        # NOT ready + not min time => not done
        d = BootDirector(root, c, width=390, height=844, ready_provider=lambda: False,
                         progress_provider=lambda: 0.3, on_done=lambda: done.__setitem__("v", True),
                         on_chime=lambda: chime.__setitem__("v", True))
        d.started = d.started - 100  # ~0ms elapsed
        d._tick()
        assert done["v"] is False
        # ready but not min time => still not done
        d2 = BootDirector(root, c, width=390, height=844, ready_provider=lambda: True,
                          progress_provider=lambda: 1.0, on_done=lambda: done.__setitem__("v", True))
        d2._tick()
        assert done["v"] is False
    finally:
        root.destroy()


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    failed = 0
    for fn in fns:
        try:
            fn(); print("PASS", fn.__name__)
        except Exception as e:  # noqa
            failed += 1; print("FAIL", fn.__name__, repr(e))
    sys.exit(1 if failed else 0)
