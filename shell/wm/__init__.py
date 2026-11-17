# shell/wm — KAIN_OS Window Manager subsystem
from .kain_window_manager import WindowManager, WindowState
from .virtual_desktops import VirtualDesktopManager
from .task_switcher import TaskSwitcher
from .snap_layout import SnapLayoutOverlay

__all__ = [
    "WindowManager",
    "WindowState",
    "VirtualDesktopManager",
    "TaskSwitcher",
    "SnapLayoutOverlay",
]
