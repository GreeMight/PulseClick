"""Capture Fishing movement settings and its key-binding dialog."""
from __future__ import annotations

import ctypes
import os
from pathlib import Path
import sys
import time

from PIL import ImageGrab

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
PROFILE = ROOT / "build" / "movement-preview-profile.json"
os.environ["PULSECLICK_PROFILE_PATH"] = str(PROFILE)

import customtkinter as ctk

from pulseclick.models import Profile, Settings
from pulseclick.storage import save_profile

ctk.set_window_scaling(1.0)
ctk.set_widget_scaling(1.0)
save_profile(Profile(settings=Settings(
    ui_mode="modern", fishing_move_enabled=True,
    fishing_move_duration_ms=2000, fishing_interaction_mode="key_click",
    font_family="Georgia", font_color="#F472B6",
)), PROFILE)

from pulseclick.ui import PulseClickApp

app = PulseClickApp()


def pump(seconds=0.25):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        app.update()
        time.sleep(0.005)


def capture(widget, name):
    widget.deiconify()
    widget.lift()
    widget.focus_force()
    # Keep the captured window above a game or another always-on-top window.
    ctypes.windll.user32.SetWindowPos(widget.winfo_id(), -1, 0, 0, 0, 0, 0x0001 | 0x0002)
    pump(0.5)
    app.update_idletasks()
    x, y = widget.winfo_rootx(), widget.winfo_rooty()
    width, height = widget.winfo_width(), widget.winfo_height()
    image = ImageGrab.grab(bbox=(x, y, x + width, y + height), all_screens=True)
    path = ROOT / "build" / name
    image.save(path)
    print(f"{path}: {width}x{height}")


def find_scrollable(widget):
    for child in widget.winfo_children():
        if isinstance(child, ctk.CTkScrollableFrame):
            return child
        found = find_scrollable(child)
        if found is not None:
            return found
    return None


try:
    app.geometry("1200x820+40+20")
    app._select_modern_section("fishing")
    pump(0.6)
    capture(app, "pulseclick-movement-main.png")
    tab = app.section_tabs.tab(app.t("tabs.fishing"))
    panel = find_scrollable(tab)
    panel._parent_canvas.yview_moveto(0.36)
    pump(0.4)
    capture(app, "pulseclick-movement-section.png")

    app._open_fishing_movement()
    dialog = app.fishing_movement_dialog
    pump(0.8)
    capture(dialog, "pulseclick-movement-dialog.png")
    body = find_scrollable(dialog)
    body._parent_canvas.yview_moveto(1.0)
    pump(0.4)
    capture(dialog, "pulseclick-movement-timing.png")
    dialog._close()
    pump(0.1)
finally:
    app._on_close()
