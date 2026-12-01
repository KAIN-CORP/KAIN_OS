#!/usr/bin/env python3
"""
tools/drive.py — Drive KAIN_OS UI actions (profile, app, click, keys, screenshot)
Apache-2.0 | KAIN CORP
"""

import argparse
import sys
import tkinter as tk
from pathlib import Path
from PIL import ImageGrab

ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR))
from tools.simulator.kain_live_desktop import KainMasterOSApp


def main():
    parser = argparse.ArgumentParser(description="Drive KAIN_OS UI programmatically")
    parser.add_argument("--profile", default="laptop_1920x1080")
    parser.add_argument("--theme", default=None)
    parser.add_argument("--app", default=None)
    parser.add_argument("--click", default=None, help="x,y click coordinate")
    parser.add_argument("--type", dest="text", default=None, help="Send Return or text to focused widget")
    parser.add_argument("--out", default=None, help="Save screenshot after driving")
    args = parser.parse_args()

    root = tk.Tk()
    app = KainMasterOSApp(root, test_mode=False, profile=args.profile, theme=args.theme)
    app.show_lockscreen()
    if app.device_mode == "MOBILE" and app.state == "LOCKSCREEN":
        app.state = "HOME"
    if args.app:
        app.launch_app(args.app)
    else:
        app.render_screen()
    root.update_idletasks()
    root.update()

    if args.click:
        cx, cy = (int(v) for v in args.click.split(","))
        evt = type("Evt", (), {"x": cx, "y": cy})()
        app.on_canvas_click(evt)
        root.update_idletasks()
        root.update()

    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        app._grab_canvas_image().save(out)
        print(f"[DRIVE] Saved: {out}")

    root.destroy()


if __name__ == "__main__":
    main()
