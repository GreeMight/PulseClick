"""Capture the Fishing tab for visual layout verification."""
import os
from pathlib import Path
import sys
import time

import customtkinter as ctk
import numpy as np
from PIL import Image, ImageGrab

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
BUILD = ROOT / "build"
os.environ["PULSECLICK_PROFILE_PATH"] = str(BUILD / "fishing-visual-profile.json")
Path(os.environ["PULSECLICK_PROFILE_PATH"]).unlink(missing_ok=True)

from pulseclick.models import FishingTarget
from pulseclick.native import enable_dpi_awareness
from pulseclick.ui import PulseClickApp

enable_dpi_awareness()
ctk.set_window_scaling(1.0)
ctk.set_widget_scaling(1.0)
app = PulseClickApp()
try:
    app.geometry("1200x820+60+30")
    app.deiconify()
    app.attributes("-topmost", True)
    app.lift()
    rng = np.random.default_rng(15)
    for index, name in enumerate(("Поплавок", "Рыба", "Добыча")):
        path = BUILD / f"fishing-preview-{index}.png"
        Image.fromarray(rng.integers(20, 240, size=(48, 64, 3), dtype=np.uint8)).save(path)
        app.fishing_targets.append(FishingTarget(path=str(path), name=name))
    app._refresh_fishing_targets()
    app.section_tabs.set(app.t("tabs.fishing"))
    app._section_changed()
    deadline = time.monotonic() + 0.8
    while time.monotonic() < deadline:
        app.update()
        time.sleep(0.008)
    app.update_idletasks()
    x, y = app.winfo_rootx(), app.winfo_rooty()
    ImageGrab.grab(bbox=(x, y, x + app.winfo_width(), y + app.winfo_height()), all_screens=True).save(BUILD / "fishing-window.png")
    outer_panel = app.fishing_scroll.master
    while outer_panel is not None and not hasattr(outer_panel, "_parent_canvas"):
        outer_panel = getattr(outer_panel, "master", None)
    outer_panel._parent_canvas.yview_moveto(1.0)
    app._schedule_background_refresh()
    deadline = time.monotonic() + 1.0
    while time.monotonic() < deadline:
        app.update()
        time.sleep(0.008)
    ImageGrab.grab(bbox=(x, y, x + app.winfo_width(), y + app.winfo_height()), all_screens=True).save(BUILD / "fishing-window-bottom.png")
    print(BUILD / "fishing-window.png")
    print(BUILD / "fishing-window-bottom.png")
finally:
    app._on_close()
