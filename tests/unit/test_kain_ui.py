#!/usr/bin/env python3
"""Unit tests for the KAIN App SDK component library (no display required for token logic;
canvas rendering tested when a display is available)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import sdk.kain_ui as kain_ui  # noqa: E402


def test_grid_snap():
    assert kain_ui.Space.snap(7) == 8
    assert kain_ui.Space.snap(9) == 8
    assert kain_ui.Space.snap(10) == 8 or kain_ui.Space.snap(10) == 12
    assert kain_ui.Space.snap(3) == 4
    assert kain_ui.Space.snap(4) == 4


def test_truncate_ellipsis():
    assert kain_ui.truncate_ellipsis("hello", 10) == "hello"
    out = kain_ui.truncate_ellipsis("hello world this is long", 8)
    assert out.endswith("…")
    assert len(out) == 8
    assert kain_ui.truncate_ellipsis("x", 1) == "…"


def test_breakpoints():
    bp = kain_ui.Breakpoint
    assert bp.device_class(390) == "phone"
    assert bp.device_class(820) == "tablet"
    assert bp.device_class(1920) == "laptop"
    assert bp.device_class(390) != bp.device_class(820)
    assert bp.columns(390) == 4
    assert bp.columns(820) == 8
    assert bp.columns(1920) == 12


def test_device_profiles_match_required_sizes():
    assert kain_ui.DEVICE_PROFILES["phone"] == (390, 844)
    assert kain_ui.DEVICE_PROFILES["tablet"] == (820, 1180)
    assert kain_ui.DEVICE_PROFILES["laptop"] == (1920, 1080)


def test_palette_light_dark():
    d = kain_ui.palette("obsidian_neon", dark=True)
    l = kain_ui.palette("obsidian_neon", dark=False)
    assert d.dark and not l.dark
    assert d.primary.lower() in ("#7c5cff", "#7C5CFF")
    assert d.neon_cyan.lower() == "#00d2ff"
    assert d.background != l.background


def test_safe_area():
    assert kain_ui.safe_area_for("phone").top >= 0
    assert kain_ui.safe_area_for("laptop") == kain_ui.LAPTOP_SAFE


def test_system_storage(tmp_path=None):
    base = ROOT / "build" / "test_kain_ui_storage"
    s = kain_ui.system.AppStorage("testapp", base=base)
    s.set("k", {"a": 1})
    assert s.get("k") == {"a": 1}
    assert "k" in s.keys()
    s.delete("k")
    assert s.get("k") is None


def test_permissions_honest():
    pm = kain_ui.system.PermissionManager("testapp", kain_ui.system.AppStorage("testapp", base=ROOT / "build" / "test_kain_ui_storage"))
    r = pm.request("camera")
    assert r.status in ("denied", "granted")
    assert pm.request("camera", simulate=True).status == "simulated"
    assert pm.request("nonsense").status == "unavailable"
    pm.grant("camera")
    assert pm.check("camera").granted is True


def test_notifications_and_ipc():
    st = kain_ui.system.AppStorage("testapp", base=ROOT / "build" / "test_kain_ui_storage")
    seen = []
    nc = kain_ui.system.NotificationCenter("testapp", st, sink=lambda n: seen.append(n))
    nc.post("Hi", "Body", actions=["Open"])
    assert seen and seen[0].title == "Hi"
    assert nc.history()
    bus = kain_ui.system.IpcBus("testapp")
    got = []
    bus.subscribe("t", got.append)
    bus.publish("t", 1)
    assert got == [1]
    bus.handle("add", lambda p: p + 1)
    assert bus.request("add", 41) == 42


def test_share_never_silently_delivers():
    sh = kain_ui.system.share("secret", target="KAIN Chat")
    assert sh["delivered"] is False
    assert "KAIN Chat" in sh["targets"]


def test_canvas_rendering_when_display_available():
    try:
        import tkinter as tk
    except Exception:
        return
    try:
        root = tk.Tk()
    except Exception:
        return  # headless environment; token tests still validate
    root.withdraw()
    try:
        canvas = tk.Canvas(root, width=390, height=844)
        canvas.pack()
        p = kain_ui.palette("obsidian_neon", dark=True)
        r = kain_ui.Rect(0, 0, 390, 844)
        body = kain_ui.app_bar(canvas, r, "KAIN Settings", p, trailing=["⋯"])
        kain_ui.search_bar(canvas, kain_ui.Rect(body.x, body.y, body.w, 60), p)
        kain_ui.list_item(canvas, kain_ui.Rect(body.x, body.y + 60, body.w, 56), "Wi-Fi", p, subtitle="Connected", trailing="On")
        kain_ui.bottom_nav(canvas, body, [("⌂", "Home"), ("▦", "Apps"), ("⚙", "Settings")], 2, p)
        kain_ui.fab(canvas, body, p, "+")
        kain_ui.empty_state(canvas, kain_ui.Rect(0, 200, 390, 400), p, title="No items")
        kain_ui.loading_state(canvas, kain_ui.Rect(0, 200, 390, 400), p)
        kain_ui.error_state(canvas, kain_ui.Rect(0, 200, 390, 400), p)
        kain_ui.dialog(canvas, r, "Title", "Message", p)
        kain_ui.bottom_sheet(canvas, r, "Sheet", p, items=["A", "B"])
        kain_ui.toast(canvas, r, "Saved", p, kind="success")
        kain_ui.chip(canvas, 16, 16, "Chip", p, selected=True)
        kain_ui.avatar(canvas, 50, 50, "Kain User", p)
        root.update_idletasks(); root.update()
        assert len(canvas.find_all()) > 10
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
