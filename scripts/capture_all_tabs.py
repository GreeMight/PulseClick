"""Capture every tab with default/custom backgrounds and the mini widget."""
import os
from pathlib import Path
import sys
import time

import customtkinter as ctk
from PIL import Image, ImageDraw, ImageGrab

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
BUILD = ROOT / "build"
BUILD.mkdir(exist_ok=True)
os.environ["PULSECLICK_PROFILE_PATH"] = str(BUILD / "all-tabs-profile.json")
Path(os.environ["PULSECLICK_PROFILE_PATH"]).unlink(missing_ok=True)

from pulseclick.native import enable_dpi_awareness
from pulseclick.theme import BG
from pulseclick.ui import PulseClickApp

enable_dpi_awareness()
ctk.set_window_scaling(1.0)
ctk.set_widget_scaling(1.0)
app = PulseClickApp()


def pump(seconds=0.25):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        app.update()
        time.sleep(0.006)


def capture_window(window, name, lift=True):
    if lift:
        window.attributes("-topmost", True)
        window.lift()
        window.focus_force()
    pump(0.2)
    window.update_idletasks()
    x, y = window.winfo_rootx(), window.winfo_rooty()
    ImageGrab.grab(
        bbox=(x, y, x + window.winfo_width(), y + window.winfo_height()),
        all_screens=True,
    ).save(BUILD / name)


def capture(name):
    capture_window(app, name)


def capture_tabs(prefix):
    root_image = app._background_image
    for key, filename in (
        ("tabs.profile", "tab-profile.png"),
        ("tabs.settings", "tab-settings.png"),
        ("tabs.customization", "tab-customization-top.png"),
        ("tabs.fishing", "tab-fishing.png"),
    ):
        app.section_tabs.set(app.t(key))
        app._section_changed()
        if key == "tabs.customization":
            app.window_opacity_value.master.master._parent_canvas.yview_moveto(0.0)
        pump(0.25)
        assert app._background_image is root_image, "Root image changed while switching tabs"
        capture(f"{prefix}{filename}")
    app.section_tabs.set(app.t("tabs.customization"))
    scroll = app.window_opacity_value.master.master
    scroll._parent_canvas.yview_moveto(1.0)
    scroll._parent_canvas.update_idletasks()
    pump(0.35)
    assert app._background_image is root_image, "Root image changed while scrolling"
    capture(f"{prefix}tab-customization-bottom.png")


try:
    app.geometry("1200x820+40+20")
    pump(0.6)
    capture_tabs("")

    photo = Image.new("RGB", (1600, 1000), "#22D3EE")
    draw = ImageDraw.Draw(photo)
    draw.rectangle((800, 0, 1599, 499), fill="#F472B6")
    draw.rectangle((0, 500, 799, 999), fill="#FDE047")
    draw.rectangle((800, 500, 1599, 999), fill="#34D399")
    for x, y, radius in ((280, 250, 170), (800, 500, 240), (1330, 740, 150)):
        draw.ellipse((x - radius, y - radius, x + radius, y + radius), outline="white", width=22)
    photo_path = BUILD / "window-layer-test.png"
    photo.save(photo_path)
    app.settings.window_image_path = str(photo_path)
    app._apply_window_background()
    app._window_opacity_changed(0)
    pump(0.4)
    assert app._surface_compositor._opacity == 0
    assert app._surface_compositor._composite is not None
    capture_tabs("custom-0-")

    app.section_tabs.set(app.t("tabs.customization"))
    app.window_opacity_value.master.master._parent_canvas.yview_moveto(0.0)
    app._window_opacity_changed(50)
    pump(0.35)
    capture("custom-50-tab-customization-top.png")
    app._window_opacity_changed(100)
    pump(0.35)
    capture("custom-100-tab-customization-top.png")

    app.attributes("-topmost", False)
    app.settings.mini_shape = "circle"
    app.settings.mini_animation = "none"
    app.settings.mini_size = 88
    app.settings.mini_x = max(0, app.winfo_screenwidth() - 440)
    app.settings.mini_y = 90
    app._set_mini_enabled(True)
    app.mini_widget.show()
    app.mini_widget.apply_appearance()
    pump(0.3)
    capture_window(app.mini_widget.badge, "mini-badge.png")
    app.mini_widget.toggle_panel()
    pump(0.3)
    capture_window(app.mini_widget.panel, "mini-panel.png")
    app.mini_widget.panel.attributes("-topmost", False)
finally:
    app._on_close()
