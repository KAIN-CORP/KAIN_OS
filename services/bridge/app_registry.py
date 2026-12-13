#!/usr/bin/env python3
"""
app_registry.py — Built-in app registry: identities, categories, permissions.

The registry is the single source of truth for what each app is allowed to ask
for. Built-in apps receive their declared permissions on first run; the user
can revoke them afterwards from Settings > Privacy > Permission manager, and
that decision is persisted (an empty list is a deliberate decision, not a reset).

Apache-2.0 | KAIN CORP
"""

PERMISSIONS: dict[str, str] = {
    "storage": "Keep its own settings and data on this device",
    "files.read": "Read files you open or that live in shared folders",
    "files.write": "Create, rename, move and delete files",
    "network": "Access the network and the internet",
    "notifications": "Show notifications",
    "camera": "Use the camera",
    "microphone": "Use the microphone",
    "location": "Use your location",
    "contacts": "Read and change your contacts",
    "calls": "Place and manage phone calls",
    "messages": "Read and send messages",
    "shell": "Run commands on this device",
    "system.controls": "Change system settings such as brightness, volume and power",
    "clipboard": "Read and write the clipboard",
    "screen": "Capture the screen",
    "sensors": "Read motion and environmental sensors",
    "accounts": "Access stored account credentials",
    "install": "Install, update and remove apps",
}

# id, name, category, permissions, blurb
BUILTIN_APPS: list[dict] = [
    {"id": "settings", "name": "Settings", "category": "system", "permissions": ["storage", "system.controls", "files.read", "network", "install", "clipboard"], "blurb": "Personalise KAIN_OS and manage hardware, privacy and updates."},
    {"id": "files", "name": "Files", "category": "productivity", "permissions": ["storage", "files.read", "files.write"], "blurb": "Browse, search and organise files, drives and shared folders."},
    {"id": "phone", "name": "Phone", "category": "communication", "permissions": ["storage", "calls", "contacts", "microphone", "network"], "blurb": "Calls, call history, contacts, blocking and voicemail."},
    {"id": "messages", "name": "Messages", "category": "communication", "permissions": ["storage", "messages", "contacts", "network", "notifications", "camera"], "blurb": "SMS and KAIN Chat conversations with attachments."},
    {"id": "web", "name": "KAIN Web", "category": "internet", "permissions": ["storage", "network", "files.read", "files.write", "camera", "microphone", "location"], "blurb": "The web in the Edge WebView2 engine with tabs, collections and tracking prevention."},
    {"id": "mail", "name": "Mail", "category": "communication", "permissions": ["storage", "network", "contacts", "files.read", "files.write", "notifications", "accounts"], "blurb": "IMAP and SMTP mail with a unified inbox."},
    {"id": "calendar", "name": "Calendar", "category": "productivity", "permissions": ["storage", "network", "notifications"], "blurb": "Events, reminders, recurring schedules and invitations."},
    {"id": "contacts", "name": "Contacts", "category": "communication", "permissions": ["storage", "contacts"], "blurb": "Contacts, groups, favourites and vCard import/export."},
    {"id": "camera", "name": "Camera", "category": "media", "permissions": ["storage", "camera", "microphone", "files.write"], "blurb": "Photo, video, portrait and night modes."},
    {"id": "lens", "name": "Lens", "category": "media", "permissions": ["storage", "camera", "network", "clipboard"], "blurb": "Search what you see: text, codes, documents and objects."},
    {"id": "photos", "name": "Photos", "category": "media", "permissions": ["storage", "files.read", "files.write", "location"], "blurb": "Timeline, albums, search and a non-destructive editor."},
    {"id": "notes", "name": "Notes", "category": "productivity", "permissions": ["storage", "camera", "microphone", "notifications"], "blurb": "Notes, checklists, sketches and reminders."},
    {"id": "clock", "name": "Clock", "category": "tools", "permissions": ["storage", "notifications"], "blurb": "Alarms, world clock, stopwatch and timers."},
    {"id": "calculator", "name": "Calculator", "category": "tools", "permissions": ["storage"], "blurb": "Basic, scientific and programmer modes with converters."},
    {"id": "terminal", "name": "Terminal", "category": "developer", "permissions": ["storage", "shell", "files.read", "files.write", "network"], "blurb": "A real command shell with tabs and themes."},
    {"id": "maps", "name": "Maps", "category": "travel", "permissions": ["storage", "network", "location", "microphone"], "blurb": "OpenStreetMap maps, directions and offline areas."},
    {"id": "music", "name": "Music", "category": "media", "permissions": ["storage", "files.read", "network", "notifications"], "blurb": "Your library, playlists and lyrics."},
    {"id": "video", "name": "Video", "category": "media", "permissions": ["storage", "files.read", "network", "notifications"], "blurb": "Video and podcasts with subtitles."},
    {"id": "studio", "name": "Studio", "category": "media", "permissions": ["storage", "files.read", "files.write", "camera", "microphone"], "blurb": "Trim and export audio and video."},
    {"id": "docs", "name": "Docs", "category": "productivity", "permissions": ["storage", "files.read", "files.write"], "blurb": "Documents with styles, tables and export."},
    {"id": "sheets", "name": "Sheets", "category": "productivity", "permissions": ["storage", "files.read", "files.write"], "blurb": "Spreadsheets with formulas and charts."},
    {"id": "slides", "name": "Slides", "category": "productivity", "permissions": ["storage", "files.read", "files.write"], "blurb": "Presentations with themes and presenter mode."},
    {"id": "reader", "name": "Reader", "category": "productivity", "permissions": ["storage", "files.read", "files.write"], "blurb": "PDF and EPUB with bookmarks and annotations."},
    {"id": "recorder", "name": "Recorder", "category": "media", "permissions": ["storage", "microphone", "files.write"], "blurb": "Voice recordings with trim and share."},
    {"id": "tasks", "name": "Task Manager", "category": "system", "permissions": ["storage", "shell"], "blurb": "Live CPU, memory, disk and network per process."},
    {"id": "shield", "name": "Shield", "category": "system", "permissions": ["storage", "shell", "network", "files.read"], "blurb": "Malware, permission and network-leak checks that reflect real scans."},
    {"id": "store", "name": "App Store", "category": "system", "permissions": ["storage", "network", "install", "files.read", "files.write"], "blurb": "Browse, install and update signed KAIN packages."},
    {"id": "weather", "name": "KAIN Sky", "category": "travel", "permissions": ["storage", "network", "location", "notifications"], "blurb": "Live weather, hourly and 10-day forecasts and alerts."},
    {"id": "wallet", "name": "Wallet", "category": "finance", "permissions": ["storage", "network", "notifications"], "blurb": "Cards, passes and tickets."},
    {"id": "health", "name": "Health", "category": "fitness", "permissions": ["storage", "sensors", "location"], "blurb": "Steps, sleep, heart rate and screen time."},
    {"id": "passwords", "name": "Passwords", "category": "security", "permissions": ["storage", "network", "clipboard", "accounts"], "blurb": "An encrypted vault with passkeys and breach checks."},
    {"id": "assistant", "name": "KAIN Assistant", "category": "system", "permissions": ["storage", "network", "microphone", "contacts", "calendar", "files.read", "notifications"], "blurb": "Voice commands and on-device search."},
    {"id": "connect", "name": "KAIN Connect", "category": "system", "permissions": ["storage", "network", "clipboard", "notifications"], "blurb": "Handoff, shared clipboard and nearby devices."},
    {"id": "backup", "name": "Backup & Restore", "category": "system", "permissions": ["storage", "files.read", "files.write", "network"], "blurb": "Back up and restore your KAIN data."},
    {"id": "setup", "name": "Setup OS", "category": "system", "permissions": ["storage", "shell", "network", "files.read", "system.controls"], "blurb": "Install KAIN_OS on this device or a USB drive."},
]

BY_ID: dict[str, dict] = {app["id"]: app for app in BUILTIN_APPS}


def defaults_for(app_id: str) -> list[str]:
    app = BY_ID.get(app_id)
    return list(app["permissions"]) if app else []


def describe() -> list[dict]:
    return [dict(app) for app in BUILTIN_APPS]
