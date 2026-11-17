"""
kain_window_manager.py — KAIN_OS Multi-Window Manager
Provides desktop-class window management with Windows 11 / macOS Sequoia parity.

Features:
  - Draggable, resizable windows on a tkinter Canvas
  - Traffic-light (macOS) and Windows-style title-bar controls
  - Snap Layouts (LEFT_HALF, RIGHT_HALF, TOP_LEFT, TOP_RIGHT,
                   BOTTOM_LEFT, BOTTOM_RIGHT, FULL)
  - Snap-zone ghost overlay while dragging
  - Z-order stack management
  - Virtual desktop routing
  - Alt+Tab / Super+Arrow keyboard shortcuts
  - render_all_windows() and render_window_thumbnails()
"""

from __future__ import annotations

import tkinter as tk
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Tuple
import uuid


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
SNAP_ZONES = {
    "FULL":         (0.0,  0.0,  1.0,  1.0),
    "LEFT_HALF":    (0.0,  0.0,  0.5,  1.0),
    "RIGHT_HALF":   (0.5,  0.0,  0.5,  1.0),
    "TOP_LEFT":     (0.0,  0.0,  0.5,  0.5),
    "TOP_RIGHT":    (0.5,  0.0,  0.5,  0.5),
    "BOTTOM_LEFT":  (0.0,  0.5,  0.5,  0.5),
    "BOTTOM_RIGHT": (0.5,  0.5,  0.5,  0.5),
    "LEFT_TWO_THIRDS":  (0.0,  0.0, 2/3,  1.0),
    "RIGHT_ONE_THIRD":  (2/3,  0.0, 1/3,  1.0),
}

TITLEBAR_H = 32          # pixels
RESIZE_GRIP = 8          # px — resize handle border
SNAP_THRESHOLD = 60      # px from edge/centre to trigger ghost
ACCENT_COLOR = "#0078D4"  # Windows-11 accent blue
GHOST_COLOR = "#0078D455" # translucent ghost (approximated with stipple)
MIN_WIN_W = 240
MIN_WIN_H = 150

TRAFFIC_LIGHT = {
    "close":    {"normal": "#FF5F57", "hover": "#FF2D2D"},
    "minimize": {"normal": "#FFBD2E", "hover": "#FFAA00"},
    "maximize": {"normal": "#28C840", "hover": "#1AAD2D"},
}


# ---------------------------------------------------------------------------
# Data model
# ---------------------------------------------------------------------------
@dataclass
class WindowState:
    id: str
    title: str
    app_id: str
    x: int
    y: int
    w: int
    h: int
    is_minimized: bool = False
    is_maximized: bool = False
    is_always_on_top: bool = False
    z_index: int = 0
    snap_zone: Optional[str] = None
    virtual_desktop_id: Optional[str] = None
    # pre-maximise geometry for restore
    _saved_geom: Optional[Tuple[int, int, int, int]] = field(
        default=None, repr=False
    )
    content_builder_fn: Optional[Callable] = field(default=None, repr=False)

    # tkinter widget references (populated at render time)
    _frame: Optional[tk.Frame] = field(default=None, repr=False)
    _drag_start: Optional[Tuple[int, int]] = field(default=None, repr=False)
    _resize_start: Optional[Tuple] = field(default=None, repr=False)


# ---------------------------------------------------------------------------
# WindowManager
# ---------------------------------------------------------------------------
class WindowManager:
    """
    Manages multiple floating windows on a tkinter Canvas (1200×800).

    Usage::

        wm = WindowManager(canvas, screen_w=1200, screen_h=800)
        win_id = wm.open_window("files", "File Manager", builder_fn)
        wm.snap_window(win_id, "LEFT_HALF")
        wm.render_all_windows(canvas)
    """

    def __init__(
        self,
        canvas: Optional[tk.Canvas] = None,
        screen_w: int = 1200,
        screen_h: int = 800,
        style: str = "macos",          # "macos" | "windows"
        taskbar_h: int = 48,
    ):
        self.canvas = canvas
        self.screen_w = screen_w
        self.screen_h = screen_h
        self.style = style
        self.taskbar_h = taskbar_h
        self.work_h = screen_h - taskbar_h   # usable area height

        self._windows: Dict[str, WindowState] = {}   # id → state
        self._z_stack: List[str] = []                 # ordered by z (front=last)
        self._active_id: Optional[str] = None
        self._snap_ghost_id: Optional[int] = None    # canvas item id of ghost
        self._snap_ghost_zone: Optional[str] = None
        self._next_z = 0
        self._cascade_x = 60
        self._cascade_y = 60

        # keyboard state
        self._tab_cycle_idx: int = 0

        if canvas:
            self._bind_global_keys(canvas)

    # ------------------------------------------------------------------
    # Public API — window lifecycle
    # ------------------------------------------------------------------

    def open_window(
        self,
        app_id: str,
        title: str,
        content_builder_fn: Optional[Callable] = None,
        x: Optional[int] = None,
        y: Optional[int] = None,
        w: int = 640,
        h: int = 480,
    ) -> str:
        """Create and register a new window. Returns the window_id."""
        win_id = str(uuid.uuid4())[:8]
        # Cascade position
        cx = x if x is not None else self._cascade_x
        cy = y if y is not None else self._cascade_y
        self._cascade_x = (self._cascade_x + 30) % (self.screen_w - w - 60)
        self._cascade_y = (self._cascade_y + 30) % (self.work_h - h - 60)

        self._next_z += 1
        state = WindowState(
            id=win_id,
            title=title,
            app_id=app_id,
            x=cx,
            y=cy,
            w=w,
            h=h,
            z_index=self._next_z,
            content_builder_fn=content_builder_fn,
        )
        self._windows[win_id] = state
        self._z_stack.append(win_id)
        self._active_id = win_id

        if self.canvas:
            self._create_window_frame(state)

        return win_id

    def close_window(self, win_id: str) -> bool:
        state = self._windows.pop(win_id, None)
        if state is None:
            return False
        if state._frame:
            state._frame.destroy()
        if win_id in self._z_stack:
            self._z_stack.remove(win_id)
        if self._active_id == win_id:
            self._active_id = self._z_stack[-1] if self._z_stack else None
        return True

    def minimize_window(self, win_id: str) -> bool:
        state = self._windows.get(win_id)
        if not state:
            return False
        state.is_minimized = True
        if state._frame:
            state._frame.place_forget()
        return True

    def maximize_window(self, win_id: str) -> bool:
        state = self._windows.get(win_id)
        if not state:
            return False
        if not state.is_maximized:
            state._saved_geom = (state.x, state.y, state.w, state.h)
            state.x, state.y = 0, 0
            state.w, state.h = self.screen_w, self.work_h
            state.is_maximized = True
            state.snap_zone = None
            self._place_frame(state)
        return True

    def restore_window(self, win_id: str) -> bool:
        state = self._windows.get(win_id)
        if not state:
            return False
        if state.is_minimized:
            state.is_minimized = False
            self._place_frame(state)
        elif state.is_maximized and state._saved_geom:
            state.x, state.y, state.w, state.h = state._saved_geom
            state._saved_geom = None
            state.is_maximized = False
            state.snap_zone = None
            self._place_frame(state)
        return True

    def snap_window(self, win_id: str, zone: str) -> bool:
        """Snap a window to a named snap zone."""
        state = self._windows.get(win_id)
        if not state or zone not in SNAP_ZONES:
            return False
        if state.is_maximized:
            state.is_maximized = False
        # Save geometry before first snap
        if state.snap_zone is None and not state.is_maximized:
            state._saved_geom = (state.x, state.y, state.w, state.h)

        rx, ry, rw, rh = SNAP_ZONES[zone]
        state.x = int(rx * self.screen_w)
        state.y = int(ry * self.work_h)
        state.w = int(rw * self.screen_w)
        state.h = int(rh * self.work_h)
        state.snap_zone = zone
        state.is_minimized = False
        self._place_frame(state)
        return True

    def bring_to_front(self, win_id: str) -> bool:
        state = self._windows.get(win_id)
        if not state:
            return False
        if win_id in self._z_stack:
            self._z_stack.remove(win_id)
        self._z_stack.append(win_id)
        self._next_z += 1
        state.z_index = self._next_z
        self._active_id = win_id
        if state._frame:
            state._frame.lift()
        return True

    def send_to_back(self, win_id: str) -> bool:
        state = self._windows.get(win_id)
        if not state:
            return False
        if win_id in self._z_stack:
            self._z_stack.remove(win_id)
        self._z_stack.insert(0, win_id)
        state.z_index = 0
        if state._frame:
            state._frame.lower()
        return True

    def move_to_virtual_desktop(self, win_id: str, desktop_id: str) -> bool:
        state = self._windows.get(win_id)
        if not state:
            return False
        state.virtual_desktop_id = desktop_id
        return True

    # ------------------------------------------------------------------
    # Rendering
    # ------------------------------------------------------------------

    def render_all_windows(self, canvas: tk.Canvas) -> None:
        """Redraw all non-minimized windows in z-order onto canvas (legacy path)."""
        # With tkinter Frame-based approach the frames handle themselves.
        # This method re-raises them in correct z-order.
        for win_id in self._z_stack:
            state = self._windows.get(win_id)
            if state and not state.is_minimized and state._frame:
                state._frame.lift()

    def render_window_thumbnails(
        self,
        canvas: tk.Canvas,
        thumb_w: int = 200,
        thumb_h: int = 130,
        columns: int = 4,
    ) -> List[Tuple[str, int, int, int, int]]:
        """
        Draw thumbnail placeholders for all windows (used by TaskSwitcher /
        Mission Control). Returns list of (win_id, x, y, w, h) for hit-testing.
        Results: coloured rounded rect with title label.
        """
        visible = [
            self._windows[wid]
            for wid in self._z_stack
            if wid in self._windows and not self._windows[wid].is_minimized
        ]
        thumbnails = []
        pad = 20
        for i, state in enumerate(visible):
            col = i % columns
            row = i // columns
            tx = pad + col * (thumb_w + pad)
            ty = pad + row * (thumb_h + pad)
            # draw shadow
            canvas.create_rectangle(
                tx + 4, ty + 4,
                tx + thumb_w + 4, ty + thumb_h + 4,
                fill="#00000044", outline="", tags="thumb_shadow"
            )
            fill = ACCENT_COLOR if state.id == self._active_id else "#2D2D2D"
            canvas.create_rectangle(
                tx, ty, tx + thumb_w, ty + thumb_h,
                fill=fill, outline="#555555", width=1, tags="thumb"
            )
            canvas.create_text(
                tx + thumb_w // 2, ty + thumb_h // 2,
                text=state.title[:24],
                fill="white", font=("Segoe UI", 10), tags="thumb_label"
            )
            thumbnails.append((state.id, tx, ty, thumb_w, thumb_h))
        return thumbnails

    # ------------------------------------------------------------------
    # Keyboard shortcuts
    # ------------------------------------------------------------------

    def _bind_global_keys(self, canvas: tk.Canvas) -> None:
        root = canvas.winfo_toplevel()
        root.bind("<Alt-Tab>",       self._on_alt_tab)
        root.bind("<Alt-F4>",        self._on_alt_f4)
        root.bind("<Super-Left>",    lambda e: self._snap_active("LEFT_HALF"))
        root.bind("<Super-Right>",   lambda e: self._snap_active("RIGHT_HALF"))
        root.bind("<Super-Up>",      self._on_super_up)
        root.bind("<Super-Down>",    self._on_super_down)
        # Also bind Win key variants as <Meta-...>
        root.bind("<Meta-Left>",     lambda e: self._snap_active("LEFT_HALF"))
        root.bind("<Meta-Right>",    lambda e: self._snap_active("RIGHT_HALF"))
        root.bind("<Meta-Up>",       self._on_super_up)
        root.bind("<Meta-Down>",     self._on_super_down)

    def _snap_active(self, zone: str) -> None:
        if self._active_id:
            self.snap_window(self._active_id, zone)

    def _on_alt_tab(self, event) -> None:
        visible = [
            wid for wid in self._z_stack
            if not self._windows[wid].is_minimized
        ]
        if not visible:
            return
        self._tab_cycle_idx = (self._tab_cycle_idx + 1) % len(visible)
        self.bring_to_front(visible[self._tab_cycle_idx])

    def _on_alt_f4(self, event) -> None:
        if self._active_id:
            self.close_window(self._active_id)

    def _on_super_up(self, event) -> None:
        if self._active_id:
            self.maximize_window(self._active_id)

    def _on_super_down(self, event) -> None:
        if self._active_id:
            state = self._windows.get(self._active_id)
            if state and state.is_maximized:
                self.restore_window(self._active_id)
            elif state and not state.is_minimized:
                self.minimize_window(self._active_id)

    # ------------------------------------------------------------------
    # Snap ghost overlay
    # ------------------------------------------------------------------

    def show_snap_ghost(self, zone: str) -> None:
        """Show a translucent ghost overlay for the given snap zone."""
        if not self.canvas:
            return
        self._clear_snap_ghost()
        rx, ry, rw, rh = SNAP_ZONES.get(zone, (0, 0, 0, 0))
        x1 = int(rx * self.screen_w)
        y1 = int(ry * self.work_h)
        x2 = x1 + int(rw * self.screen_w)
        y2 = y1 + int(rh * self.work_h)
        self._snap_ghost_id = self.canvas.create_rectangle(
            x1, y1, x2, y2,
            fill=ACCENT_COLOR,
            outline=ACCENT_COLOR,
            stipple="gray25",
            width=3,
            tags="snap_ghost",
        )
        self._snap_ghost_zone = zone

    def hide_snap_ghost(self) -> None:
        self._clear_snap_ghost()

    def _clear_snap_ghost(self) -> None:
        if self.canvas and self._snap_ghost_id is not None:
            try:
                self.canvas.delete(self._snap_ghost_id)
            except tk.TclError:
                pass
            self._snap_ghost_id = None
            self._snap_ghost_zone = None

    def _detect_snap_zone(self, x: int, y: int) -> Optional[str]:
        """Return a snap zone name if (x,y) is near a snap region, else None."""
        t = SNAP_THRESHOLD
        near_left   = x < t
        near_right  = x > self.screen_w - t
        near_top    = y < t
        near_bottom = y > self.work_h - t
        near_centre_x = abs(x - self.screen_w // 2) < t

        if near_left and near_top:
            return "TOP_LEFT"
        if near_right and near_top:
            return "TOP_RIGHT"
        if near_left and near_bottom:
            return "BOTTOM_LEFT"
        if near_right and near_bottom:
            return "BOTTOM_RIGHT"
        if near_top:
            return "FULL"
        if near_left:
            return "LEFT_HALF"
        if near_right:
            return "RIGHT_HALF"
        return None

    # ------------------------------------------------------------------
    # Frame construction (tkinter widgets placed on canvas)
    # ------------------------------------------------------------------

    def _create_window_frame(self, state: WindowState) -> None:
        if not self.canvas:
            return
        root = self.canvas.winfo_toplevel()

        frame = tk.Frame(
            root,
            bd=0,
            relief="flat",
            bg="#1E1E1E",
            highlightbackground="#444",
            highlightthickness=1,
        )
        state._frame = frame

        # Title bar
        titlebar = tk.Frame(frame, bg="#2D2D2D", height=TITLEBAR_H)
        titlebar.pack(fill="x", side="top")
        titlebar.pack_propagate(False)

        if self.style == "macos":
            self._build_traffic_lights(titlebar, state)
        else:
            self._build_windows_controls(titlebar, state)

        # Title label
        tk.Label(
            titlebar, text=state.title,
            bg="#2D2D2D", fg="#CCCCCC",
            font=("Segoe UI", 10),
        ).pack(side="left", padx=8)

        # Content area
        content = tk.Frame(frame, bg="#252526")
        content.pack(fill="both", expand=True)
        if state.content_builder_fn:
            state.content_builder_fn(content)

        # Drag via title bar
        titlebar.bind("<ButtonPress-1>",   lambda e, s=state: self._drag_start(e, s))
        titlebar.bind("<B1-Motion>",       lambda e, s=state: self._drag_motion(e, s))
        titlebar.bind("<ButtonRelease-1>", lambda e, s=state: self._drag_end(e, s))

        # Resize grip (bottom-right corner)
        grip = tk.Frame(frame, bg="#444", width=RESIZE_GRIP, height=RESIZE_GRIP, cursor="size_nw_se")
        grip.place(relx=1.0, rely=1.0, anchor="se")
        grip.bind("<ButtonPress-1>",   lambda e, s=state: self._resize_start(e, s))
        grip.bind("<B1-Motion>",       lambda e, s=state: self._resize_motion(e, s))
        grip.bind("<ButtonRelease-1>", lambda e, s=state: self._resize_end(e, s))

        # Click to focus
        frame.bind("<ButtonPress-1>", lambda e, wid=state.id: self.bring_to_front(wid))

        self._place_frame(state)

    def _build_traffic_lights(self, titlebar: tk.Frame, state: WindowState) -> None:
        for name, colors in TRAFFIC_LIGHT.items():
            btn = tk.Canvas(titlebar, width=14, height=14, bg="#2D2D2D",
                            highlightthickness=0, cursor="hand2")
            btn.pack(side="left", padx=(8 if name == "close" else 2, 0), pady=8)
            btn.create_oval(1, 1, 13, 13, fill=colors["normal"], outline="")
            btn.bind("<Enter>", lambda e, b=btn, c=colors: b.itemconfig(1, fill=c["hover"]))
            btn.bind("<Leave>", lambda e, b=btn, c=colors: b.itemconfig(1, fill=c["normal"]))
            if name == "close":
                btn.bind("<ButtonRelease-1>", lambda e, wid=state.id: self.close_window(wid))
            elif name == "minimize":
                btn.bind("<ButtonRelease-1>", lambda e, wid=state.id: self.minimize_window(wid))
            elif name == "maximize":
                btn.bind("<ButtonRelease-1>", lambda e, wid=state.id: self._toggle_maximize(wid))

    def _build_windows_controls(self, titlebar: tk.Frame, state: WindowState) -> None:
        for symbol, action_name, fg in [
            ("─", "minimize", "#CCCCCC"),
            ("□", "maximize", "#CCCCCC"),
            ("✕", "close",    "#CCCCCC"),
        ]:
            btn = tk.Label(
                titlebar, text=symbol, bg="#2D2D2D", fg=fg,
                font=("Segoe UI", 11), padx=10, cursor="hand2"
            )
            btn.pack(side="right")
            btn.bind("<Enter>", lambda e, b=btn, n=action_name:
                     b.config(bg="#FF0000" if n == "close" else "#505050"))
            btn.bind("<Leave>", lambda e, b=btn: b.config(bg="#2D2D2D"))
            if action_name == "close":
                btn.bind("<ButtonRelease-1>", lambda e, wid=state.id: self.close_window(wid))
            elif action_name == "minimize":
                btn.bind("<ButtonRelease-1>", lambda e, wid=state.id: self.minimize_window(wid))
            elif action_name == "maximize":
                btn.bind("<ButtonRelease-1>", lambda e, wid=state.id: self._toggle_maximize(wid))

    def _toggle_maximize(self, win_id: str) -> None:
        state = self._windows.get(win_id)
        if state and state.is_maximized:
            self.restore_window(win_id)
        else:
            self.maximize_window(win_id)

    def _place_frame(self, state: WindowState) -> None:
        if state._frame and not state.is_minimized:
            state._frame.place(x=state.x, y=state.y, width=state.w, height=state.h)

    # ------------------------------------------------------------------
    # Drag and resize handlers
    # ------------------------------------------------------------------

    def _drag_start(self, event, state: WindowState) -> None:
        self.bring_to_front(state.id)
        state._drag_start = (event.x_root, event.y_root)

    def _drag_motion(self, event, state: WindowState) -> None:
        if state._drag_start is None:
            return
        # Un-snap/un-maximize on drag
        if state.is_maximized:
            state.is_maximized = False
            if state._saved_geom:
                state.w, state.h = state._saved_geom[2], state._saved_geom[3]
        state.snap_zone = None

        dx = event.x_root - state._drag_start[0]
        dy = event.y_root - state._drag_start[1]
        state._drag_start = (event.x_root, event.y_root)
        state.x = max(0, min(state.x + dx, self.screen_w - state.w))
        state.y = max(0, min(state.y + dy, self.work_h - TITLEBAR_H))
        self._place_frame(state)

        # Snap ghost
        zone = self._detect_snap_zone(event.x_root, event.y_root)
        if zone != self._snap_ghost_zone:
            if zone:
                self.show_snap_ghost(zone)
            else:
                self.hide_snap_ghost()

    def _drag_end(self, event, state: WindowState) -> None:
        state._drag_start = None
        if self._snap_ghost_zone:
            zone = self._snap_ghost_zone
            self.hide_snap_ghost()
            self.snap_window(state.id, zone)

    def _resize_start(self, event, state: WindowState) -> None:
        state._resize_start = (event.x_root, event.y_root, state.w, state.h)

    def _resize_motion(self, event, state: WindowState) -> None:
        if state._resize_start is None:
            return
        ox, oy, ow, oh = state._resize_start
        dx = event.x_root - ox
        dy = event.y_root - oy
        state.w = max(MIN_WIN_W, ow + dx)
        state.h = max(MIN_WIN_H, oh + dy)
        state.snap_zone = None
        state.is_maximized = False
        self._place_frame(state)

    def _resize_end(self, event, state: WindowState) -> None:
        state._resize_start = None

    # ------------------------------------------------------------------
    # Utilities
    # ------------------------------------------------------------------

    def get_window(self, win_id: str) -> Optional[WindowState]:
        return self._windows.get(win_id)

    def get_all_windows(self) -> List[WindowState]:
        return list(self._windows.values())

    def active_window(self) -> Optional[WindowState]:
        return self._windows.get(self._active_id) if self._active_id else None

    def __repr__(self) -> str:
        return (
            f"<WindowManager windows={len(self._windows)} "
            f"active={self._active_id} style={self.style}>"
        )
