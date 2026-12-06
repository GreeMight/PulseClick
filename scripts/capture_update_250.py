"""Capture the 2.5 update banner and the live click ripple for visual QA."""
from __future__ import annotations

import os
from pathlib import Path
import sys
import time

import customtkinter as ctk
from PIL import ImageGrab

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
BUILD = ROOT / "build"
PROFILE = BUILD / "update-250-visual-profile.json"
PROFILE.unlink(missing_ok=True)
os.environ["PULSECLICK_PROFILE_PATH"] = str(PROFILE)

from pulseclick.native import enable_dpi_awareness
from pulseclick.ui import PulseClickApp
from pulseclick.updates import ReleaseInfo

enable_dpi_awareness()
ctk.set_window_scaling(1.0)
ctk.set_widget_scaling(1.0)
app = PulseClickApp()
app.geometry("1200x820+60+40")


def pump(seconds: float) -> None:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        app.update()
        time.sleep(0.006)


def grab(window, name: str) -> None:
    window.deiconify()
    window.lift()
    app.update()
    x, y = window.winfo_rootx(), window.winfo_rooty()
    width, height = window.winfo_width(), window.winfo_height()
    assert window.winfo_viewable() and width > 10 and height > 10, name
    ImageGrab.grab(bbox=(x, y, x + width, y + height), all_screens=True).save(BUILD / name)
    print(f"Captured {name}: {width}x{height}")


try:
    pump(0.5)
    release = ReleaseInfo(
        "2.6.0", "v2.6.0",
        "https://github.com/GreeMight/PulseClick/releases/tag/v2.6.0",
    )
    app._update_request_finished(release, manual=True)
    pump(0.25)
    assert app.update_banner is not None and app.update_banner.winfo_viewable()
    app.attributes("-topmost", True)
    pump(0.15)
    grab(app, "update-banner-live.png")
    app.attributes("-topmost", False)

    app.withdraw()
    app.settings.mini_widget_enabled = True
    app.settings.mini_style = "angular"
    app.settings.mini_interface = "radial"
    app.settings.mini_animation = "none"
    app.settings.mini_x, app.settings.mini_y = 1150, 80
    app._set_mini_enabled(True)
    app.mini_widget.show()
    app.mini_widget.toggle_panel()
    pump(0.3)
    radial = app.mini_widget.radial_panel
    radial._spawn_ripple(360, 258)
    pump(0.13)
    ripple = next(iter(radial._ripples))
    grab(ripple.window, "radial-ripple-live.png")
    pump(0.5)
    assert not radial._ripples
    print("Update banner and short-lived ripple rendered correctly")
finally:
    app._on_close()
