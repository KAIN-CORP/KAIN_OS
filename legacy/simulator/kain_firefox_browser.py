"""KAIN_OS Real Firefox Browser Launcher.

Discovers the installed Mozilla Firefox binary on Windows and launches URLs
or web apps directly in Firefox, falling back cleanly to kain_chrome_browser.py
if Firefox is not present.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

DEFAULT_URL = "https://www.google.com"


def find_firefox_exe() -> str | None:
    """Return the path to firefox.exe if installed on this host, else None."""
    which_ff = shutil.which("firefox")
    if which_ff and os.path.isfile(which_ff):
        return which_ff

    local_app_data = os.environ.get("LOCALAPPDATA", "")
    candidates = [
        r"C:\Program Files\Mozilla Firefox\firefox.exe",
        r"C:\Program Files (x86)\Mozilla Firefox\firefox.exe",
    ]
    if local_app_data:
        candidates.append(
            os.path.join(local_app_data, "Mozilla Firefox", "firefox.exe")
        )
        candidates.append(
            os.path.join(local_app_data, "Programs", "Mozilla Firefox", "firefox.exe")
        )
        candidates.append(
            os.path.join(local_app_data, "Microsoft", "WindowsApps", "firefox.exe")
        )

    for path in candidates:
        if os.path.isfile(path):
            return path
    return None


def normalize_url(raw: str) -> str:
    """Normalize a user-entered URL or search query for Firefox."""
    text = (raw or "").strip()
    if not text:
        return DEFAULT_URL
    if text.startswith(("http://", "https://", "file://", "about:")):
        return text
    if " " in text or ("." not in text and not text.startswith("localhost")):
        from urllib.parse import quote_plus
        return f"https://www.google.com/search?q={quote_plus(text)}"
    if text.startswith("localhost"):
        return f"http://{text}"
    return f"https://{text}"


def launch_firefox(url: str = DEFAULT_URL) -> int:
    """Launch a URL in real Mozilla Firefox, or fall back to KAIN Chrome launcher."""
    target = normalize_url(url)
    ff_exe = find_firefox_exe()
    if ff_exe:
        subprocess.Popen(
            [ff_exe, target],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        return 0

    chrome_launcher = Path(__file__).with_name("kain_chrome_browser.py")
    if chrome_launcher.is_file():
        subprocess.Popen(
            [sys.executable, str(chrome_launcher), target],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        return 0
    return 1


def _run_tests() -> int:
    assert normalize_url("") == DEFAULT_URL
    assert normalize_url("https://www.mozilla.org") == "https://www.mozilla.org"
    assert normalize_url("youtube.com") == "https://youtube.com"
    assert normalize_url("localhost:8080") == "http://localhost:8080"
    assert normalize_url("kain os").startswith("https://www.google.com/search?q=")
    ff_path = find_firefox_exe()
    print(f"kain_firefox_browser self-test OK (firefox_exe={ff_path})")
    return 0


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if "--test" in args:
        return _run_tests()
    url = args[0] if args else DEFAULT_URL
    return launch_firefox(url)


if __name__ == "__main__":
    raise SystemExit(main())
