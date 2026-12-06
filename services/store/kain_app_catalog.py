#!/usr/bin/env python3
"""
kain_app_catalog.py — KAIN_OS 105+ Real App Catalog & PWA/Chrome App Installer
Apache-2.0 | KAIN CORP
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
INSTALLED_FILE = ROOT_DIR / "services" / "store" / "installed_apps.json"

# 105 Real Installable Apps (Communication, Media, Productivity, Dev, AI, Cloud, Education, Games)
APP_CATALOG: list[dict[str, str]] = [
    # Communication & Social (15)
    {"id": "whatsapp", "name": "WhatsApp", "cat": "Social", "url": "https://web.whatsapp.com", "color": "#25D366"},
    {"id": "telegram", "name": "Telegram", "cat": "Social", "url": "https://web.telegram.org", "color": "#0088CC"},
    {"id": "discord", "name": "Discord", "cat": "Social", "url": "https://discord.com/app", "color": "#5865F2"},
    {"id": "slack", "name": "Slack", "cat": "Social", "url": "https://app.slack.com", "color": "#4A154B"},
    {"id": "teams", "name": "Microsoft Teams", "cat": "Social", "url": "https://teams.microsoft.com", "color": "#6264A7"},
    {"id": "zoom", "name": "Zoom", "cat": "Social", "url": "https://app.zoom.us/wc", "color": "#2D8CFF"},
    {"id": "meet", "name": "Google Meet", "cat": "Social", "url": "https://meet.google.com", "color": "#00897B"},
    {"id": "instagram", "name": "Instagram", "cat": "Social", "url": "https://www.instagram.com", "color": "#E4405F"},
    {"id": "x_twitter", "name": "X (Twitter)", "cat": "Social", "url": "https://x.com", "color": "#1DA1F2"},
    {"id": "reddit", "name": "Reddit", "cat": "Social", "url": "https://www.reddit.com", "color": "#FF4500"},
    {"id": "linkedin", "name": "LinkedIn", "cat": "Social", "url": "https://www.linkedin.com", "color": "#0A66C2"},
    {"id": "snapchat", "name": "Snapchat", "cat": "Social", "url": "https://web.snapchat.com", "color": "#FFFC00"},
    {"id": "pinterest", "name": "Pinterest", "cat": "Social", "url": "https://www.pinterest.com", "color": "#E60023"},
    {"id": "mastodon", "name": "Mastodon", "cat": "Social", "url": "https://mastodon.social", "color": "#6364FF"},
    {"id": "messenger", "name": "Messenger", "cat": "Social", "url": "https://www.messenger.com", "color": "#00B2FF"},

    # Media, Video & Music (15)
    {"id": "youtube", "name": "YouTube", "cat": "Media", "url": "https://www.youtube.com", "color": "#FF0000"},
    {"id": "yt_music", "name": "YouTube Music", "cat": "Media", "url": "https://music.youtube.com", "color": "#FF0000"},
    {"id": "spotify", "name": "Spotify", "cat": "Media", "url": "https://open.spotify.com", "color": "#1DB954"},
    {"id": "netflix", "name": "Netflix", "cat": "Media", "url": "https://www.netflix.com", "color": "#E50914"},
    {"id": "prime_video", "name": "Prime Video", "cat": "Media", "url": "https://www.primevideo.com", "color": "#00A8E1"},
    {"id": "hotstar", "name": "JioHotstar", "cat": "Media", "url": "https://www.hotstar.com", "color": "#0E4DA4"},
    {"id": "twitch", "name": "Twitch", "cat": "Media", "url": "https://www.twitch.tv", "color": "#9146FF"},
    {"id": "soundcloud", "name": "SoundCloud", "cat": "Media", "url": "https://soundcloud.com", "color": "#FF5500"},
    {"id": "apple_music", "name": "Apple Music", "cat": "Media", "url": "https://music.apple.com", "color": "#FA243C"},
    {"id": "vimeo", "name": "Vimeo", "cat": "Media", "url": "https://vimeo.com", "color": "#1AB7EA"},
    {"id": "dailymotion", "name": "Dailymotion", "cat": "Media", "url": "https://www.dailymotion.com", "color": "#0066DC"},
    {"id": "crunchyroll", "name": "Crunchyroll", "cat": "Media", "url": "https://www.crunchyroll.com", "color": "#F47521"},
    {"id": "pocketcasts", "name": "Pocket Casts", "cat": "Media", "url": "https://play.pocketcasts.com", "color": "#F43E37"},
    {"id": "tunein", "name": "TuneIn Radio", "cat": "Media", "url": "https://tunein.com", "color": "#14D8CC"},
    {"id": "plex", "name": "Plex", "cat": "Media", "url": "https://app.plex.tv", "color": "#E5A00D"},

    # Productivity & Office (18)
    {"id": "gmail", "name": "Gmail", "cat": "Office", "url": "https://mail.google.com", "color": "#EA4335"},
    {"id": "outlook", "name": "Outlook", "cat": "Office", "url": "https://outlook.live.com", "color": "#0078D4"},
    {"id": "protonmail", "name": "Proton Mail", "cat": "Office", "url": "https://mail.proton.me", "color": "#6D4AFF"},
    {"id": "gdrive", "name": "Google Drive", "cat": "Office", "url": "https://drive.google.com", "color": "#4285F4"},
    {"id": "gdocs", "name": "Google Docs", "cat": "Office", "url": "https://docs.google.com", "color": "#4285F4"},
    {"id": "gsheets", "name": "Google Sheets", "cat": "Office", "url": "https://sheets.google.com", "color": "#0F9D58"},
    {"id": "gslides", "name": "Google Slides", "cat": "Office", "url": "https://slides.google.com", "color": "#F4B400"},
    {"id": "gcal", "name": "Google Calendar", "cat": "Office", "url": "https://calendar.google.com", "color": "#1A73E8"},
    {"id": "notion", "name": "Notion", "cat": "Office", "url": "https://www.notion.so", "color": "#334155"},
    {"id": "trello", "name": "Trello", "cat": "Office", "url": "https://trello.com", "color": "#0079BF"},
    {"id": "asana", "name": "Asana", "cat": "Office", "url": "https://app.asana.com", "color": "#F06A6A"},
    {"id": "clickup", "name": "ClickUp", "cat": "Office", "url": "https://app.clickup.com", "color": "#7B68EE"},
    {"id": "linear", "name": "Linear", "cat": "Office", "url": "https://linear.app", "color": "#5E6AD2"},
    {"id": "jira", "name": "Jira", "cat": "Office", "url": "https://www.atlassian.com/software/jira", "color": "#0052CC"},
    {"id": "onedrive", "name": "OneDrive", "cat": "Office", "url": "https://onedrive.live.com", "color": "#0078D4"},
    {"id": "dropbox", "name": "Dropbox", "cat": "Office", "url": "https://www.dropbox.com", "color": "#0061FF"},
    {"id": "todoist", "name": "Todoist", "cat": "Office", "url": "https://todoist.com/app", "color": "#E44332"},
    {"id": "evernote", "name": "Evernote", "cat": "Office", "url": "https://www.evernote.com", "color": "#00A82D"},

    # Developer & Cloud Tools (18)
    {"id": "github", "name": "GitHub", "cat": "Dev", "url": "https://github.com", "color": "#334155"},
    {"id": "gitlab", "name": "GitLab", "cat": "Dev", "url": "https://gitlab.com", "color": "#FC6D26"},
    {"id": "stackoverflow", "name": "Stack Overflow", "cat": "Dev", "url": "https://stackoverflow.com", "color": "#F48024"},
    {"id": "vscode_web", "name": "VS Code Web", "cat": "Dev", "url": "https://vscode.dev", "color": "#007ACC"},
    {"id": "codepen", "name": "CodePen", "cat": "Dev", "url": "https://codepen.io", "color": "#1E293B"},
    {"id": "replit", "name": "Replit", "cat": "Dev", "url": "https://replit.com", "color": "#F26207"},
    {"id": "codesandbox", "name": "CodeSandbox", "cat": "Dev", "url": "https://codesandbox.io", "color": "#151515"},
    {"id": "vercel", "name": "Vercel", "cat": "Dev", "url": "https://vercel.com", "color": "#1E293B"},
    {"id": "netlify", "name": "Netlify", "cat": "Dev", "url": "https://app.netlify.com", "color": "#00C7B7"},
    {"id": "cloudflare", "name": "Cloudflare", "cat": "Dev", "url": "https://dash.cloudflare.com", "color": "#F38020"},
    {"id": "dockerhub", "name": "Docker Hub", "cat": "Dev", "url": "https://hub.docker.com", "color": "#2496ED"},
    {"id": "npm", "name": "npm Registry", "cat": "Dev", "url": "https://www.npmjs.com", "color": "#CB3837"},
    {"id": "pypi", "name": "PyPI", "cat": "Dev", "url": "https://pypi.org", "color": "#3775A9"},
    {"id": "mdn", "name": "MDN Web Docs", "cat": "Dev", "url": "https://developer.mozilla.org", "color": "#0F172A"},
    {"id": "regex101", "name": "Regex101", "cat": "Dev", "url": "https://regex101.com", "color": "#2563EB"},
    {"id": "postman", "name": "Postman Web", "cat": "Dev", "url": "https://web.postman.co", "color": "#FF6C37"},
    {"id": "supabase", "name": "Supabase", "cat": "Dev", "url": "https://supabase.com/dashboard", "color": "#3ECF8E"},
    {"id": "firebase", "name": "Firebase", "cat": "Dev", "url": "https://console.firebase.google.com", "color": "#FFCA28"},

    # AI & Research (10)
    {"id": "chatgpt", "name": "ChatGPT", "cat": "AI", "url": "https://chatgpt.com", "color": "#10A37F"},
    {"id": "claude", "name": "Claude", "cat": "AI", "url": "https://claude.ai", "color": "#D97757"},
    {"id": "gemini", "name": "Google Gemini", "cat": "AI", "url": "https://gemini.google.com", "color": "#4285F4"},
    {"id": "perplexity", "name": "Perplexity", "cat": "AI", "url": "https://www.perplexity.ai", "color": "#20808D"},
    {"id": "huggingface", "name": "Hugging Face", "cat": "AI", "url": "https://huggingface.co", "color": "#FFD21E"},
    {"id": "kaggle", "name": "Kaggle", "cat": "AI", "url": "https://www.kaggle.com", "color": "#20BEFF"},
    {"id": "colab", "name": "Google Colab", "cat": "AI", "url": "https://colab.research.google.com", "color": "#F9AB00"},
    {"id": "poe", "name": "Poe AI", "cat": "AI", "url": "https://poe.com", "color": "#7C5CFF"},
    {"id": "grok", "name": "Grok", "cat": "AI", "url": "https://grok.com", "color": "#1E293B"},
    {"id": "deepseek", "name": "DeepSeek", "cat": "AI", "url": "https://chat.deepseek.com", "color": "#4D6BFE"},

    # Design & Creative (8)
    {"id": "figma", "name": "Figma", "cat": "Design", "url": "https://www.figma.com", "color": "#F24E1E"},
    {"id": "canva", "name": "Canva", "cat": "Design", "url": "https://www.canva.com", "color": "#00C4CC"},
    {"id": "photopea", "name": "Photopea", "cat": "Design", "url": "https://www.photopea.com", "color": "#18A497"},
    {"id": "excalidraw", "name": "Excalidraw", "cat": "Design", "url": "https://excalidraw.com", "color": "#6965DB"},
    {"id": "miro", "name": "Miro", "cat": "Design", "url": "https://miro.com", "color": "#FFD02F"},
    {"id": "tldraw", "name": "tldraw", "cat": "Design", "url": "https://www.tldraw.com", "color": "#2563EB"},
    {"id": "coolors", "name": "Coolors", "cat": "Design", "url": "https://coolors.co", "color": "#0066FF"},
    {"id": "unsplash", "name": "Unsplash", "cat": "Design", "url": "https://unsplash.com", "color": "#111827"},

    # Education, Engineering & Knowledge (11)
    {"id": "wikipedia", "name": "Wikipedia", "cat": "Learn", "url": "https://en.wikipedia.org", "color": "#334155"},
    {"id": "khanacademy", "name": "Khan Academy", "cat": "Learn", "url": "https://www.khanacademy.org", "color": "#14BF96"},
    {"id": "coursera", "name": "Coursera", "cat": "Learn", "url": "https://www.coursera.org", "color": "#0056D2"},
    {"id": "edx", "name": "edX", "cat": "Learn", "url": "https://www.edx.org", "color": "#02262B"},
    {"id": "leetcode", "name": "LeetCode", "cat": "Learn", "url": "https://leetcode.com", "color": "#FFA116"},
    {"id": "hackerrank", "name": "HackerRank", "cat": "Learn", "url": "https://www.hackerrank.com", "color": "#00EA64"},
    {"id": "duolingo", "name": "Duolingo", "cat": "Learn", "url": "https://www.duolingo.com", "color": "#58CC02"},
    {"id": "overleaf", "name": "Overleaf", "cat": "Learn", "url": "https://www.overleaf.com", "color": "#47A141"},
    {"id": "wolfram", "name": "WolframAlpha", "cat": "Learn", "url": "https://www.wolframalpha.com", "color": "#DD1100"},
    {"id": "desmos", "name": "Desmos", "cat": "Learn", "url": "https://www.desmos.com/calculator", "color": "#2F72DC"},
    {"id": "geogebra", "name": "GeoGebra", "cat": "Learn", "url": "https://www.geogebra.org", "color": "#6161FF"},

    # Maps, Travel, Shopping, Finance & Games (10)
    {"id": "gmaps", "name": "Google Maps", "cat": "Maps", "url": "https://maps.google.com", "color": "#34A853"},
    {"id": "osm", "name": "OpenStreetMap", "cat": "Maps", "url": "https://www.openstreetmap.org", "color": "#7EBC6F"},
    {"id": "gtranslate", "name": "Google Translate", "cat": "Tools", "url": "https://translate.google.com", "color": "#4285F4"},
    {"id": "amazon", "name": "Amazon", "cat": "Shop", "url": "https://www.amazon.in", "color": "#FF9900"},
    {"id": "flipkart", "name": "Flipkart", "cat": "Shop", "url": "https://www.flipkart.com", "color": "#2874F0"},
    {"id": "paypal", "name": "PayPal", "cat": "Finance", "url": "https://www.paypal.com", "color": "#003087"},
    {"id": "tradingview", "name": "TradingView", "cat": "Finance", "url": "https://www.tradingview.com", "color": "#2962FF"},
    {"id": "chess", "name": "Chess.com", "cat": "Games", "url": "https://www.chess.com", "color": "#7FA650"},
    {"id": "lichess", "name": "Lichess", "cat": "Games", "url": "https://lichess.org", "color": "#334155"},
    {"id": "geforce_now", "name": "GeForce NOW", "cat": "Games", "url": "https://play.geforcenow.com", "color": "#76B900"},
    {"id": "firefox", "name": "Firefox", "cat": "Web", "url": "https://www.mozilla.org", "color": "#FF7139"},
    {"id": "edge", "name": "Microsoft Edge", "cat": "Web", "url": "https://www.bing.com", "color": "#0078D4"},
]


class KainAppCatalog:
    """Manages installation, search, and Chrome/Chromium launching for 105+ KAIN_OS apps."""

    def __init__(self, installed_file: Path = INSTALLED_FILE):
        self.installed_file = Path(installed_file)
        self.installed_file.parent.mkdir(parents=True, exist_ok=True)
        self.installed: set[str] = self._load()

    def _load(self) -> set[str]:
        if self.installed_file.exists():
            try:
                return set(json.loads(self.installed_file.read_text(encoding="utf-8")))
            except Exception:
                pass
        # Pre-install WhatsApp & YouTube by default
        default_set = {"whatsapp", "youtube", "spotify", "gmail", "github", "chatgpt"}
        self._save(default_set)
        return default_set

    def _save(self, data: set[str] | None = None):
        target = self.installed if data is None else data
        self.installed_file.write_text(json.dumps(sorted(target), indent=2), encoding="utf-8")

    def install(self, app_id: str) -> bool:
        if any(a["id"] == app_id for a in APP_CATALOG):
            self.installed.add(app_id)
            self._save()
            return True
        return False

    def uninstall(self, app_id: str) -> bool:
        if app_id in self.installed:
            self.installed.discard(app_id)
            self._save()
            return True
        return False

    def install_all(self) -> int:
        for a in APP_CATALOG:
            self.installed.add(a["id"])
        self._save()
        return len(self.installed)

    def preload_boot_apps(self) -> dict[str, object]:
        """Pre-download/register all catalog apps at OS boot and detect native host browsers."""
        count = self.install_all()
        import os
        local_app = os.environ.get("LOCALAPPDATA", "")
        native: dict[str, str] = {}
        edge_candidates = [
            r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        ]
        for p in edge_candidates:
            if os.path.isfile(p):
                native["edge"] = p
                break
        chrome_candidates = [
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        ]
        if local_app:
            chrome_candidates.append(os.path.join(local_app, "Google", "Chrome", "Application", "chrome.exe"))
        for p in chrome_candidates:
            if os.path.isfile(p):
                native["chrome"] = p
                break
        ff_candidates = [
            r"C:\Program Files\Mozilla Firefox\firefox.exe",
            r"C:\Program Files (x86)\Mozilla Firefox\firefox.exe",
        ]
        if local_app:
            ff_candidates.append(os.path.join(local_app, "Microsoft", "WindowsApps", "firefox.exe"))
        for p in ff_candidates:
            if os.path.isfile(p):
                native["firefox"] = p
                break
        return {"total_preloaded": count, "native_browsers": native}

    def search(self, query: str = "") -> list[dict[str, str]]:
        q = query.strip().lower()
        if not q:
            return list(APP_CATALOG)
        return [
            a for a in APP_CATALOG
            if q in a["id"].lower() or q in a["name"].lower() or q in a["cat"].lower()
        ]

    def get(self, app_id: str) -> dict[str, str] | None:
        return next((a for a in APP_CATALOG if a["id"] == app_id), None)

    def launch(self, app_id: str) -> bool:
        app = self.get(app_id)
        if not app:
            return False
        self.install(app_id)
        if app_id == "firefox":
            firefox_script = ROOT_DIR / "tools" / "simulator" / "kain_firefox_browser.py"
            subprocess.Popen([sys.executable, str(firefox_script), app["url"]])
            return True
        chrome_script = ROOT_DIR / "tools" / "simulator" / "kain_chrome_browser.py"
        subprocess.Popen([sys.executable, str(chrome_script), app["url"]])
        return True
