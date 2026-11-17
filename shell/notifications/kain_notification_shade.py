"""
KAIN_OS Notification Shade — Section 32
Animated pull-down notification shade rendered on a tkinter canvas.
iPhone-style UX with Quick Settings strip, groups, snooze, and dismiss.
"""

from __future__ import annotations

import sys
import os
import time
import tkinter as tk
from tkinter import ttk
from typing import Any, Callable, Dict, List, Optional, Tuple

# Allow imports from services/notifications when run standalone
_SVC_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "services", "notifications")
if _SVC_DIR not in sys.path:
    sys.path.insert(0, _SVC_DIR)

from kain_notification_manager import Notification, NotificationManager, Priority
from kain_dnd_engine import DoNotDisturbEngine, DndMode
from kain_quick_reply import QuickReplyManager

# ─── Palette ──────────────────────────────────────────────────────────────────

SHADE_BG        = "#0d0d0f"
SHADE_FG        = "#f2f2f7"
CARD_BG         = "#1c1c1e"
CARD_BG_HOVER   = "#2c2c2e"
ACCENT_BLUE     = "#0a84ff"
ACCENT_GREEN    = "#30d158"
ACCENT_RED      = "#ff453a"
ACCENT_ORANGE   = "#ff9f0a"
MUTED_FG        = "#8e8e93"
QS_ACTIVE_BG    = "#0a84ff"
QS_INACTIVE_BG  = "#2c2c2e"
QS_FG           = "#ffffff"
SHADE_WIDTH     = 420
HEADER_H        = 56
QS_H            = 90
CARD_H          = 72
CARD_H_EXP      = 130
ANIM_STEPS      = 20
ANIM_DELAY_MS   = 12

PRIORITY_COLOR: Dict[str, str] = {
    Priority.CRITICAL: ACCENT_RED,
    Priority.HIGH:     ACCENT_ORANGE,
    Priority.NORMAL:   ACCENT_BLUE,
    Priority.LOW:      MUTED_FG,
    Priority.MIN:      MUTED_FG,
}

QUICK_SETTINGS = [
    {"id": "wifi",     "label": "Wi-Fi",    "icon": "⌾"},
    {"id": "bt",       "label": "Bluetooth","icon": "⬡"},
    {"id": "flash",    "label": "Flashlight","icon": "⬤"},
    {"id": "rotation", "label": "Rotation", "icon": "↺"},
    {"id": "dnd",      "label": "DND",      "icon": "☽"},
]


# ─── NotificationCard ─────────────────────────────────────────────────────────

class NotificationCard:
    """Renders a single notification row on the shade canvas."""

    def __init__(
        self,
        canvas: tk.Canvas,
        notification: Notification,
        x: int,
        y: int,
        width: int,
        on_dismiss:       Callable[[str], None],
        on_snooze:        Callable[[str, int], None],
        on_action:        Callable[[str, str], None],
        on_quick_reply:   Callable[[str, str], None],
        on_toggle_expand: Callable[[str], None],
        expanded: bool = False,
    ) -> None:
        self.canvas        = canvas
        self.notification  = notification
        self.x, self.y     = x, y
        self.width         = width
        self.expanded      = expanded
        self.height        = CARD_H_EXP if expanded else CARD_H

        self._on_dismiss       = on_dismiss
        self._on_snooze        = on_snooze
        self._on_action        = on_action
        self._on_quick_reply   = on_quick_reply
        self._on_toggle_expand = on_toggle_expand

        self._item_ids: List[int] = []
        self._draw()

    # ── Drawing ───────────────────────────────────────────────────────────────

    def _draw(self) -> None:
        self._clear()
        n   = self.notification
        x, y, w, h = self.x, self.y, self.width, self.height
        pad = 12

        # Card background (rounded rectangle approximated with rectangle + arcs)
        r = 12
        ids = []

        def rr(x1: int, y1: int, x2: int, y2: int, **kw) -> None:
            ids.append(self.canvas.create_rectangle(x1 + r, y1, x2 - r, y2, **kw))
            ids.append(self.canvas.create_rectangle(x1, y1 + r, x2, y2 - r, **kw))
            ids.append(self.canvas.create_arc(x1,      y1,      x1+2*r, y1+2*r, start=90,  extent=90,  **kw))
            ids.append(self.canvas.create_arc(x2-2*r,  y1,      x2,     y1+2*r, start=0,   extent=90,  **kw))
            ids.append(self.canvas.create_arc(x1,      y2-2*r,  x1+2*r, y2,     start=180, extent=90,  **kw))
            ids.append(self.canvas.create_arc(x2-2*r,  y2-2*r,  x2,     y2,     start=270, extent=90,  **kw))

        rr(x, y, x + w, y + h, fill=CARD_BG, outline="")

        # Priority stripe
        pcolor = PRIORITY_COLOR.get(n.priority, ACCENT_BLUE)
        ids.append(self.canvas.create_rectangle(x, y + r, x + 4, y + h - r, fill=pcolor, outline=""))

        # App label + timestamp
        ts = n.timestamp[:16].replace("T", " ")
        ids.append(self.canvas.create_text(
            x + pad + 8, y + 14,
            text=f"{n.app_id}  ·  {ts}",
            anchor="nw", fill=MUTED_FG,
            font=("SF Pro Display", 9),
        ))

        # Title
        ids.append(self.canvas.create_text(
            x + pad + 8, y + 26,
            text=n.title,
            anchor="nw", fill=SHADE_FG,
            font=("SF Pro Display", 11, "bold"),
            width=w - pad * 2 - 50,
        ))

        # Body (abbreviated when collapsed)
        body_max = 80 if not self.expanded else 300
        body = n.body if len(n.body) <= body_max else n.body[:body_max] + "…"
        ids.append(self.canvas.create_text(
            x + pad + 8, y + 42,
            text=body,
            anchor="nw", fill=MUTED_FG,
            font=("SF Pro Display", 10),
            width=w - pad * 2 - 30,
        ))

        # Dismiss (×) button
        dismiss_id = self.canvas.create_text(
            x + w - 14, y + 14,
            text="×", anchor="ne",
            fill=MUTED_FG, font=("SF Pro Display", 16),
            tags=("clickable",),
        )
        ids.append(dismiss_id)
        self.canvas.tag_bind(dismiss_id, "<Button-1>",
                             lambda e: self._on_dismiss(n.id))

        # Expand toggle
        exp_id = self.canvas.create_text(
            x + w - 14, y + h - 14,
            text="▲" if self.expanded else "▼",
            anchor="se", fill=MUTED_FG,
            font=("SF Pro Display", 10),
            tags=("clickable",),
        )
        ids.append(exp_id)
        self.canvas.tag_bind(exp_id, "<Button-1>",
                             lambda e: self._on_toggle_expand(n.id))

        if self.expanded:
            self._draw_expanded_controls(x, y, w, h, pad, ids)

        self._item_ids = ids

    def _draw_expanded_controls(
        self, x: int, y: int, w: int, h: int, pad: int, ids: List[int]
    ) -> None:
        n = self.notification
        btn_y = y + h - 36

        # Action buttons
        bx = x + pad + 8
        for action in n.actions[:3]:
            btn = self.canvas.create_rectangle(
                bx, btn_y, bx + 80, btn_y + 24,
                fill="#2c2c2e", outline=ACCENT_BLUE, width=1,
            )
            lbl = self.canvas.create_text(
                bx + 40, btn_y + 12,
                text=action.label,
                fill=ACCENT_BLUE, font=("SF Pro Display", 9),
            )
            ids.extend([btn, lbl])
            self.canvas.tag_bind(btn, "<Button-1>",
                                 lambda e, aname=action.name: self._on_action(n.id, aname))
            self.canvas.tag_bind(lbl, "<Button-1>",
                                 lambda e, aname=action.name: self._on_action(n.id, aname))
            bx += 88

        # Quick reply button (messages channel)
        from kain_notification_manager import Channel
        if n.channel == Channel.MESSAGES or "message" in n.category.lower():
            rpl = self.canvas.create_text(
                x + w - 30, btn_y + 12,
                text="↩ Reply", fill=ACCENT_GREEN,
                font=("SF Pro Display", 9), anchor="center",
                tags=("clickable",),
            )
            ids.append(rpl)
            self.canvas.tag_bind(rpl, "<Button-1>",
                                 lambda e: self._on_quick_reply(n.id, n.app_id))

        # Snooze menu
        snz_lbl = self.canvas.create_text(
            x + pad + 8, btn_y - 20,
            text="Snooze:", fill=MUTED_FG,
            font=("SF Pro Display", 9), anchor="nw",
        )
        ids.append(snz_lbl)
        for mins, label in [(5, "5m"), (15, "15m"), (60, "1h")]:
            snz_btn = self.canvas.create_text(
                x + pad + 55 + (mins // 5) * 28, btn_y - 20,
                text=label, fill=ACCENT_ORANGE,
                font=("SF Pro Display", 9), anchor="nw",
                tags=("clickable",),
            )
            ids.append(snz_btn)
            self.canvas.tag_bind(snz_btn, "<Button-1>",
                                 lambda e, m=mins: self._on_snooze(n.id, m))

    def _clear(self) -> None:
        for iid in self._item_ids:
            try:
                self.canvas.delete(iid)
            except Exception:
                pass
        self._item_ids = []

    def move_to(self, y: int) -> None:
        dy = y - self.y
        for iid in self._item_ids:
            self.canvas.move(iid, 0, dy)
        self.y = y

    def destroy(self) -> None:
        self._clear()


# ─── NotificationShade ────────────────────────────────────────────────────────

class NotificationShade:
    """
    Animated pull-down notification shade rendered as a tkinter Canvas overlay.

    Usage:
        shade = NotificationShade(root_window, manager, dnd_engine, quick_reply_mgr)
        shade.toggle()      # pull down / push up
    """

    def __init__(
        self,
        root:           tk.Tk,
        manager:        NotificationManager,
        dnd_engine:     DoNotDisturbEngine,
        quick_reply:    QuickReplyManager,
        x_offset:       int = 0,
        y_offset:       int = 0,
    ) -> None:
        self._root        = root
        self._manager     = manager
        self._dnd         = dnd_engine
        self._qr          = quick_reply
        self._x           = x_offset
        self._y           = y_offset

        self._visible     = False
        self._anim_target = 0
        self._anim_cur    = -600
        self._expanded:   Dict[str, bool] = {}
        self._qs_state:   Dict[str, bool] = {qs["id"]: False for qs in QUICK_SETTINGS}
        self._cards:      Dict[str, NotificationCard] = {}

        self._build_window()
        # Register for new notifications
        self._manager.add_listener(self._on_notification_event)

    # ── Window / canvas setup ─────────────────────────────────────────────────

    def _build_window(self) -> None:
        self._win = tk.Toplevel(self._root)
        self._win.overrideredirect(True)
        self._win.attributes("-topmost", True)
        self._win.attributes("-alpha", 0.97)
        self._win.configure(bg=SHADE_BG)

        screen_h = self._win.winfo_screenheight()
        self._shade_full_h = min(screen_h * 2 // 3, 700)

        self._win.geometry(
            f"{SHADE_WIDTH}x{self._shade_full_h}"
            f"+{self._x}+{-self._shade_full_h}"
        )

        self._canvas = tk.Canvas(
            self._win,
            width=SHADE_WIDTH,
            height=self._shade_full_h,
            bg=SHADE_BG, highlightthickness=0,
        )
        self._canvas.pack(fill="both", expand=True)

        self._draw_static_header()
        self._draw_quick_settings()
        self._refresh_cards()

    def _draw_static_header(self) -> None:
        """Draw the top bar with time / date and clear-all button."""
        self._canvas.delete("header")
        now_str = time.strftime("%H:%M")
        date_str = time.strftime("%A, %d %B")

        self._canvas.create_text(
            16, 16, text=now_str,
            anchor="nw", fill=SHADE_FG,
            font=("SF Pro Display", 22, "bold"),
            tags="header",
        )
        self._canvas.create_text(
            16, 42, text=date_str,
            anchor="nw", fill=MUTED_FG,
            font=("SF Pro Display", 10),
            tags="header",
        )
        clear_btn = self._canvas.create_text(
            SHADE_WIDTH - 16, 28,
            text="Clear All", anchor="ne",
            fill=ACCENT_BLUE, font=("SF Pro Display", 10),
            tags=("header", "clickable"),
        )
        self._canvas.tag_bind(clear_btn, "<Button-1>", lambda e: self._clear_all())

    def _draw_quick_settings(self) -> None:
        """Draw the five Quick Settings tiles below the header."""
        self._canvas.delete("qs")
        y_top = HEADER_H + 4
        tile_w = SHADE_WIDTH // len(QUICK_SETTINGS)

        for i, qs in enumerate(QUICK_SETTINGS):
            active = self._qs_state[qs["id"]]
            bx = i * tile_w + 6
            by = y_top + 6
            bw = tile_w - 12
            bh = QS_H - 18
            bg_col = QS_ACTIVE_BG if active else QS_INACTIVE_BG

            rect = self._canvas.create_rectangle(
                bx, by, bx + bw, by + bh,
                fill=bg_col, outline="", tags="qs",
            )
            icon = self._canvas.create_text(
                bx + bw // 2, by + bh // 2 - 8,
                text=qs["icon"], fill=QS_FG,
                font=("SF Pro Display", 16), tags="qs",
            )
            lbl = self._canvas.create_text(
                bx + bw // 2, by + bh - 8,
                text=qs["label"], fill=QS_FG,
                font=("SF Pro Display", 7), tags="qs",
            )
            for item in (rect, icon, lbl):
                self._canvas.tag_bind(
                    item, "<Button-1>",
                    lambda e, qid=qs["id"]: self._toggle_qs(qid),
                )

    # ── Notification cards ────────────────────────────────────────────────────

    def _refresh_cards(self) -> None:
        """Re-render all notification cards."""
        self._canvas.delete("cards")

        # Clear old card objects
        for card in self._cards.values():
            card.destroy()
        self._cards = {}

        notifications = self._manager.all_notifications()
        # Sort: CRITICAL first, then by timestamp desc
        def sort_key(n: Notification):
            pmap = {Priority.CRITICAL: 0, Priority.HIGH: 1,
                    Priority.NORMAL: 2, Priority.LOW: 3, Priority.MIN: 4}
            return (pmap.get(n.priority, 2), n.timestamp)

        notifications = sorted(notifications, key=sort_key)

        y = HEADER_H + QS_H + 8
        for n in notifications:
            expanded = self._expanded.get(n.id, False)
            card = NotificationCard(
                canvas          = self._canvas,
                notification    = n,
                x               = 8,
                y               = y,
                width           = SHADE_WIDTH - 16,
                on_dismiss      = self._dismiss_notification,
                on_snooze       = self._snooze_notification,
                on_action       = self._perform_action,
                on_quick_reply  = self._open_quick_reply,
                on_toggle_expand= self._toggle_expand,
                expanded        = expanded,
            )
            self._cards[n.id] = card
            y += card.height + 6

        # Empty state
        if not notifications:
            self._canvas.create_text(
                SHADE_WIDTH // 2,
                HEADER_H + QS_H + 60,
                text="No notifications",
                fill=MUTED_FG,
                font=("SF Pro Display", 13),
                tags="cards",
            )

    # ── Animation ─────────────────────────────────────────────────────────────

    def toggle(self) -> None:
        if self._visible:
            self._animate_up()
        else:
            self._draw_static_header()
            self._draw_quick_settings()
            self._refresh_cards()
            self._animate_down()

    def _animate_down(self) -> None:
        self._visible = True
        self._anim_cur = -self._shade_full_h
        self._anim_target = 0
        self._do_animate()

    def _animate_up(self) -> None:
        self._anim_target = -self._shade_full_h
        self._anim_cur = 0
        self._do_animate(reverse=True)

    def _do_animate(self, reverse: bool = False, step: int = 0) -> None:
        total = self._shade_full_h
        progress = step / ANIM_STEPS
        # Ease-out cubic
        t = 1 - (1 - progress) ** 3
        cur_y = int(-total + t * total) if not reverse else int(-t * total)

        self._win.geometry(
            f"{SHADE_WIDTH}x{self._shade_full_h}"
            f"+{self._x}+{cur_y}"
        )

        if step < ANIM_STEPS:
            self._root.after(ANIM_DELAY_MS, lambda: self._do_animate(reverse, step + 1))
        else:
            final_y = 0 if not reverse else -self._shade_full_h
            self._win.geometry(
                f"{SHADE_WIDTH}x{self._shade_full_h}+{self._x}+{final_y}"
            )
            if reverse:
                self._visible = False

    # ── Event handlers ────────────────────────────────────────────────────────

    def _dismiss_notification(self, nid: str) -> None:
        self._manager.cancel(nid)
        self._expanded.pop(nid, None)
        self._refresh_cards()

    def _snooze_notification(self, nid: str, minutes: int) -> None:
        self._manager.snooze(nid, minutes)
        self._expanded.pop(nid, None)
        self._refresh_cards()

    def _perform_action(self, nid: str, action_name: str) -> None:
        self._manager.perform_action(nid, action_name)
        self._refresh_cards()

    def _open_quick_reply(self, nid: str, app_id: str) -> None:
        self._qr.draft_reply(nid, app_id)

    def _toggle_expand(self, nid: str) -> None:
        self._expanded[nid] = not self._expanded.get(nid, False)
        self._refresh_cards()

    def _toggle_qs(self, qs_id: str) -> None:
        self._qs_state[qs_id] = not self._qs_state[qs_id]
        if qs_id == "dnd":
            if self._qs_state["dnd"]:
                self._dnd.set_mode(DndMode.PRIORITY_ONLY)
            else:
                self._dnd.set_mode(DndMode.OFF)
        self._draw_quick_settings()

    def _clear_all(self) -> None:
        self._manager.clear_all()
        self._expanded.clear()
        self._refresh_cards()

    def _on_notification_event(self, event: str, notification: Notification) -> None:
        """Called by NotificationManager when something changes."""
        if self._visible:
            self._root.after(0, self._refresh_cards)

    # ── Public helpers ────────────────────────────────────────────────────────

    def show(self) -> None:
        if not self._visible:
            self.toggle()

    def hide(self) -> None:
        if self._visible:
            self.toggle()


# ─── Standalone demo ──────────────────────────────────────────────────────────

def _run_demo() -> None:
    import sys
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "services", "notifications"))
    from kain_notification_manager import Notification, NotificationManager, Priority, Channel
    from kain_dnd_engine import DoNotDisturbEngine
    from kain_quick_reply import QuickReplyManager

    root = tk.Tk()
    root.title("KAIN_OS Desktop")
    root.configure(bg="#000000")
    root.geometry("420x720+0+0")

    mgr = NotificationManager()
    dnd = DoNotDisturbEngine()
    qrm = QuickReplyManager(root)

    shade = NotificationShade(root, mgr, dnd, qrm)

    # Seed some notifications
    from kain_notification_manager import NotificationAction
    n1 = Notification(app_id="messages", title="Alice", body="Are you free tonight?",
                      priority=Priority.HIGH, channel=Channel.MESSAGES,
                      actions=[NotificationAction("reply", "Reply"), NotificationAction("dismiss", "Dismiss")],
                      group_key="messages")
    n2 = Notification(app_id="mail", title="New mail", body="Your invoice is ready",
                      priority=Priority.NORMAL, channel=Channel.MESSAGES)
    n3 = Notification(app_id="kain_security", title="Security Alert",
                      body="New sign-in from Paris, France",
                      priority=Priority.CRITICAL, channel=Channel.SECURITY)
    mgr.post(n1); mgr.post(n2); mgr.post(n3)

    btn = tk.Button(root, text="▼ Notifications",
                    bg="#1c1c1e", fg="#ffffff",
                    font=("SF Pro Display", 11), relief="flat",
                    command=shade.toggle)
    btn.pack(side="top", pady=8)

    root.mainloop()


if __name__ == "__main__":
    _run_demo()
