"""
KAIN_OS Quick Reply Manager — Section 32
Enables replying to messages directly from the notification shade.
"""

from __future__ import annotations

import threading
import tkinter as tk
import tkinter.font as tkfont
from typing import Callable, Dict, List, Optional


SMART_SUGGESTIONS: List[str] = [
    "👍",
    "On my way!",
    "Call you back?",
    "Sounds good!",
]


class QuickReplyWidget(tk.Toplevel):
    """
    A compact floating reply compose window that appears near the
    notification shade.  Provides smart suggestion chips and a text entry.
    """

    def __init__(
        self,
        parent: tk.Misc,
        notification_id: str,
        app_id: str,
        on_send: Callable[[str, str, str], None],  # (notification_id, app_id, text)
        on_dismiss: Callable[[], None],
    ) -> None:
        super().__init__(parent)
        self.notification_id = notification_id
        self.app_id          = app_id
        self._on_send        = on_send
        self._on_dismiss     = on_dismiss

        self.title("Quick Reply")
        self.resizable(False, False)
        self.attributes("-topmost", True)
        self.configure(bg="#1c1c1e")
        self._build_ui()
        self.protocol("WM_DELETE_WINDOW", self._dismiss)

    # ── Build UI ──────────────────────────────────────────────────────────────

    def _build_ui(self) -> None:
        pad = dict(padx=8, pady=4)

        # Header
        header = tk.Label(
            self,
            text=f"Reply  ·  {self.app_id}",
            bg="#1c1c1e", fg="#8e8e93",
            font=("SF Pro Display", 11),
        )
        header.pack(fill="x", **pad)

        # Suggestion chips
        chip_frame = tk.Frame(self, bg="#1c1c1e")
        chip_frame.pack(fill="x", padx=8, pady=(0, 4))
        for suggestion in SMART_SUGGESTIONS:
            btn = tk.Button(
                chip_frame,
                text=suggestion,
                bg="#2c2c2e", fg="#ffffff",
                activebackground="#3a3a3c",
                font=("SF Pro Display", 10),
                relief="flat", bd=0,
                padx=8, pady=4,
                cursor="hand2",
                command=lambda s=suggestion: self._send(s),
            )
            btn.pack(side="left", padx=3)

        # Text entry
        entry_frame = tk.Frame(self, bg="#2c2c2e", bd=1, relief="flat")
        entry_frame.pack(fill="x", padx=8, pady=(0, 4))

        self._entry = tk.Text(
            entry_frame,
            height=2,
            bg="#2c2c2e", fg="#ffffff",
            insertbackground="#ffffff",
            font=("SF Pro Display", 12),
            relief="flat", bd=0, padx=6, pady=6,
            wrap="word",
        )
        self._entry.pack(fill="x")
        self._entry.bind("<Return>", self._on_return)
        self._entry.bind("<Shift-Return>", lambda e: None)  # allow newline

        # Buttons
        btn_frame = tk.Frame(self, bg="#1c1c1e")
        btn_frame.pack(fill="x", padx=8, pady=(0, 8))

        tk.Button(
            btn_frame, text="Cancel",
            bg="#2c2c2e", fg="#8e8e93",
            activebackground="#3a3a3c",
            font=("SF Pro Display", 11),
            relief="flat", bd=0, padx=10, pady=4,
            cursor="hand2",
            command=self._dismiss,
        ).pack(side="left")

        tk.Button(
            btn_frame, text="Send ↑",
            bg="#0a84ff", fg="#ffffff",
            activebackground="#0070e0",
            font=("SF Pro Display", 11, "bold"),
            relief="flat", bd=0, padx=10, pady=4,
            cursor="hand2",
            command=lambda: self._send(self._entry.get("1.0", "end-1c")),
        ).pack(side="right")

        self._entry.focus_set()

    # ── Actions ───────────────────────────────────────────────────────────────

    def _on_return(self, event: tk.Event) -> str:
        text = self._entry.get("1.0", "end-1c").strip()
        if text:
            self._send(text)
        return "break"  # prevent newline

    def _send(self, text: str) -> None:
        text = text.strip()
        if not text:
            return
        self._on_send(self.notification_id, self.app_id, text)
        self._dismiss()

    def _dismiss(self) -> None:
        self._on_dismiss()
        self.destroy()


# ─── QuickReplyManager ────────────────────────────────────────────────────────

class QuickReplyManager:
    """
    Manages quick-reply sessions from the notification shade.

    Usage:
        manager = QuickReplyManager(tk_root)
        manager.draft_reply(notification_id, app_id)
    """

    def __init__(self, tk_root: tk.Misc) -> None:
        self._root    = tk_root
        self._drafts: Dict[str, str]  = {}   # notification_id → draft text
        self._active_widgets: Dict[str, QuickReplyWidget] = {}
        self._sent_log: List[Dict[str, str]] = []
        self._on_send_callbacks: List[Callable[[str, str, str], None]] = []

    def add_send_listener(self, cb: Callable[[str, str, str], None]) -> None:
        """Register callback(notification_id, app_id, text) for sent replies."""
        self._on_send_callbacks.append(cb)

    def draft_reply(
        self,
        notification_id: str,
        app_id: str,
    ) -> Optional[QuickReplyWidget]:
        """
        Open a quick-reply compose widget for the given notification.
        Only one widget per notification_id at a time.
        Returns the widget (or None if headless / no display).
        """
        if notification_id in self._active_widgets:
            self._active_widgets[notification_id].lift()
            return self._active_widgets[notification_id]

        try:
            widget = QuickReplyWidget(
                parent=self._root,
                notification_id=notification_id,
                app_id=app_id,
                on_send=self._handle_send,
                on_dismiss=lambda: self._active_widgets.pop(notification_id, None),
            )
            self._active_widgets[notification_id] = widget
            return widget
        except Exception as exc:
            print(f"[QuickReplyManager] Cannot open widget: {exc}")
            return None

    def _handle_send(self, notification_id: str, app_id: str, text: str) -> None:
        entry = {
            "notification_id": notification_id,
            "app_id":          app_id,
            "text":            text,
        }
        self._sent_log.append(entry)
        self._drafts.pop(notification_id, None)
        for cb in self._on_send_callbacks:
            try:
                cb(notification_id, app_id, text)
            except Exception:
                pass

    def get_suggestions(self) -> List[str]:
        """Return the static smart suggestion list."""
        return list(SMART_SUGGESTIONS)

    def get_sent_log(self) -> List[Dict[str, str]]:
        return list(self._sent_log)
