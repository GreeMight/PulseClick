"""Verify mini-widget click and drag with native Windows mouse input."""
import ctypes
import os
from pathlib import Path
import sys
import time

import customtkinter as ctk

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ["PULSECLICK_PROFILE_PATH"] = str(ROOT / "build" / "mini-mouse-profile.json")
Path(os.environ["PULSECLICK_PROFILE_PATH"]).unlink(missing_ok=True)

from pulseclick.native import enable_dpi_awareness
from pulseclick.ui import PulseClickApp

enable_dpi_awareness()
ctk.set_window_scaling(1.0)
ctk.set_widget_scaling(1.0)
user32 = ctypes.windll.user32
app = PulseClickApp()


class POINT(ctypes.Structure):
    _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]


original = POINT()
user32.GetCursorPos(ctypes.byref(original))


def move(x, y):
    user32.SetCursorPos(int(x), int(y))
    app.update()
    time.sleep(0.04)


def pump(seconds=0.2):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        app.update()
        time.sleep(0.01)


try:
    app.geometry("1200x820+20+20")
    pump()
    app.settings.mini_x = 600
    app.settings.mini_y = 300
    app.settings.mini_size = 72
    app.settings.mini_animation = "none"
    app._set_mini_enabled(True)
    mini = app.mini_widget
    mini.show()
    mini.badge.deiconify()
    mini.badge.lift()
    pump()

    x = mini.badge.winfo_rootx() + mini.badge.winfo_width() // 2
    y = mini.badge.winfo_rooty() + mini.badge.winfo_height() // 2
    move(x, y)
    user32.mouse_event(0x0002, 0, 0, 0, 0)
    time.sleep(0.08)
    user32.mouse_event(0x0004, 0, 0, 0, 0)
    pump()
    assert mini.panel.winfo_viewable(), "A native click did not open the mini panel"
    mini.close_panel()
    pump()

    old_position = (mini.badge.winfo_rootx(), mini.badge.winfo_rooty())
    move(x, y)
    user32.mouse_event(0x0002, 0, 0, 0, 0)
    for step in range(1, 6):
        move(x + step * 8, y + step * 5)
    user32.mouse_event(0x0004, 0, 0, 0, 0)
    pump()
    assert (app.settings.mini_x, app.settings.mini_y) == (old_position[0] + 40, old_position[1] + 25)
    assert not mini.panel.winfo_viewable(), "A drag unexpectedly opened the mini panel"
    print("Native mini-widget click opens once; drag saves position without opening: OK")
finally:
    user32.mouse_event(0x0004, 0, 0, 0, 0)
    user32.SetCursorPos(original.x, original.y)
    app._on_close()
