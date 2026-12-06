"""Capture the typography settings and RGB studio from the live source UI."""
from __future__ import annotations

import os
from pathlib import Path
import sys
import time

from PIL import ImageGrab

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
PROFILE = ROOT / "build" / "typography-preview-profile.json"
os.environ["PULSECLICK_PROFILE_PATH"] = str(PROFILE)

import customtkinter as ctk

from pulseclick.models import Profile, Settings
from pulseclick.storage import save_profile

ctk.set_window_scaling(1.0)
ctk.set_widget_scaling(1.0)
save_profile(Profile(settings=Settings(ui_mode="modern")), PROFILE)

from pulseclick.ui import PulseClickApp

app = PulseClickApp()


def pump(seconds=0.25):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        app.update()
        time.sleep(0.005)


def capture(widget, name):
    app.update_idletasks()
    x, y = widget.winfo_rootx(), widget.winfo_rooty()
    width, height = widget.winfo_width(), widget.winfo_height()
    image = ImageGrab.grab(bbox=(x, y, x + width, y + height), all_screens=True)
    path = ROOT / "build" / name
    image.save(path)
    print(f"{path}: {width}x{height}")


try:
    app.geometry("1200x820+40+20")
    app._select_modern_section("customization")
    app._font_family_selected("Georgia")
    app._font_color_selected("#67E8F9")
    pump(0.5)
    capture(app, "pulseclick-typography-main.png")

    app._open_font_color_dialog()
    dialog = app._font_color_dialog
    dialog._set_color("#F472B6")
    pump(0.4)
    capture(dialog, "pulseclick-typography-rgb.png")
    dialog._close()
    pump(0.1)
finally:
    app._on_close()
