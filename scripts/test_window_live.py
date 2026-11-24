"""Live visual verification for the custom main window and clear-all command."""
import os
from pathlib import Path
import sys
import time
from unittest.mock import patch

import customtkinter as ctk
from PIL import Image, ImageDraw, ImageGrab

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
BUILD = ROOT / "build"
BUILD.mkdir(exist_ok=True)
os.environ["PULSECLICK_PROFILE_PATH"] = str(BUILD / "window-live-profile.json")
Path(os.environ["PULSECLICK_PROFILE_PATH"]).unlink(missing_ok=True)

from pulseclick.models import Action
from pulseclick.native import enable_dpi_awareness
from pulseclick.ui import PulseClickApp

enable_dpi_awareness()
ctk.set_window_scaling(1.0)
ctk.set_widget_scaling(1.0)
app = PulseClickApp()


def pump(seconds=0.25):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        app.update()
        time.sleep(0.008)


def screenshot(name):
    app.update_idletasks()
    x, y = app.winfo_rootx(), app.winfo_rooty()
    ImageGrab.grab(
        bbox=(x, y, x + app.winfo_width(), y + app.winfo_height()), all_screens=True,
    ).save(BUILD / name)


try:
    app.geometry("1200x820+60+30")
    photo = Image.new("RGB", (1200, 500), (38, 20, 70))
    draw = ImageDraw.Draw(photo)
    for x in range(photo.width):
        color = (
            round(139 + (103 - 139) * x / photo.width),
            round(92 + (232 - 92) * x / photo.width),
            round(246 + (249 - 246) * x / photo.width),
        )
        draw.line((x, 0, x, photo.height), fill=color, width=1)
    for x, y, radius in ((220, 180, 100), (780, 260, 150), (1060, 100, 65)):
        draw.ellipse((x - radius, y - radius, x + radius, y + radius), outline=(246, 240, 255), width=12)
    photo_path = BUILD / "window-photo.png"
    photo.save(photo_path)

    app.settings.window_image_path = str(photo_path)
    app._apply_window_background()
    app._refresh_window_image_caption()
    app._window_opacity_changed(100)
    app.actions.extend([
        Action(name="Точка 1", x=100, y=200),
        Action(name="Точка 2", x=300, y=400),
        Action(kind="key", key_code=13, key_name="Enter"),
    ])
    app._refresh_actions()
    app.section_tabs.set(app.t("tabs.customization"))
    pump(0.6)
    screenshot("window-custom-100.png")
    assert float(app.attributes("-alpha")) == 1.0

    app._window_opacity_changed(0)
    pump(0.4)
    screenshot("window-custom-0.png")
    assert float(app.attributes("-alpha")) == 1.0
    from pulseclick.theme import BG
    assert app.left_panel.cget("fg_color") == BG
    assert app.right_panel.cget("fg_color") == BG
    assert app.current_action_label.cget("bg_color") == BG
    assert app.current_action_label.master._parent_canvas.cget("bg") == BG
    assert not hasattr(app, "_panel_surfaces")

    app._window_opacity_changed(50)
    pump(0.4)
    screenshot("window-custom-50.png")
    assert float(app.attributes("-alpha")) == 1.0

    app._window_opacity_changed(100)
    with patch("pulseclick.ui.messagebox.askyesno", return_value=True):
        app._clear_actions()
    pump(0.2)
    assert app.actions == []
    print("Panel opacity 0/50/100%, opaque window, custom background and clear-all: OK")
finally:
    pump(0.15)
    app._on_close()
