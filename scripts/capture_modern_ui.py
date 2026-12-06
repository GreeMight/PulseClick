"""Exercise and capture both main-window interface modes."""
from __future__ import annotations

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
PROFILE = BUILD / "modern-ui-visual-profile.json"
PROFILE.unlink(missing_ok=True)
PROFILE.with_suffix(".bak").unlink(missing_ok=True)
os.environ["PULSECLICK_PROFILE_PATH"] = str(PROFILE)

from pulseclick.models import FishingTarget
from pulseclick.native import enable_dpi_awareness
from pulseclick.ui import PulseClickApp

enable_dpi_awareness()
ctk.set_window_scaling(1.0)
ctk.set_widget_scaling(1.0)
app = PulseClickApp()
app.geometry("1280x860+40+30")


def pump(seconds: float = 0.45) -> None:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        app.update()
        time.sleep(0.008)


def capture(name: str) -> None:
    app.lift()
    pump()
    x, y = app.winfo_rootx(), app.winfo_rooty()
    width, height = app.winfo_width(), app.winfo_height()
    image = ImageGrab.grab(bbox=(x, y, x + width, y + height), all_screens=True)
    image.save(BUILD / name)
    print(f"Captured {name}: {width}x{height}")


try:
    pump(0.7)
    assert app.settings.ui_mode == "modern"
    assert len(app.modern_nav_buttons) == 5
    capture("modern-workspace-ru.png")

    wide = Image.new("RGB", (180, 36), "#14263B")
    draw = ImageDraw.Draw(wide)
    draw.rounded_rectangle((2, 2, 177, 33), radius=12, fill="#6E7CFF")
    draw.ellipse((14, 9, 32, 27), fill="#5EEAD4")
    tall = Image.new("RGB", (28, 120), "#18263B")
    ImageDraw.Draw(tall).rounded_rectangle((4, 4, 23, 115), radius=8, fill="#5EEAD4")
    small = Image.new("RGB", (16, 16), "#FB7185")
    paths = []
    for image, name in ((wide, "wide-control.png"), (tall, "small-vertical.png"), (small, "tiny-icon.png")):
        path = BUILD / name
        image.save(path)
        paths.append(path)
    app.fishing_targets = [FishingTarget(path=str(path), name=path.name) for path in paths]
    app._select_modern_section("fishing")
    app._refresh_fishing_targets()
    assert app.active_mode == "fishing"
    capture("modern-fishing-ru.png")

    for section in ("profile", "settings", "customization", "battle"):
        app._select_modern_section(section)
        pump(0.12)
        assert app.section_tabs.get() == app.t(f"tabs.{section}")
    print("All five modern navigation destinations OK")

    app._select_modern_section("customization")
    app.ui_mode_var.set(app.option_label("ui_mode", "classic"))
    app._interface_mode_changed()
    pump(0.6)
    assert app.settings.ui_mode == "classic"
    assert all(not button.winfo_exists() for button in app.modern_nav_buttons.values())
    selected_tab = app.section_tabs.tab(app.section_tabs.get())
    assert app.section_tabs.get() == app.t("tabs.customization")
    assert selected_tab.winfo_manager() == "grid"
    assert selected_tab.winfo_viewable() and selected_tab.winfo_children()
    assert selected_tab.winfo_width() > 200 and selected_tab.winfo_height() > 400
    print("Classic selected tab remains visible after the interface switch")
    capture("classic-workspace-ru.png")

    app.ui_mode_var.set(app.option_label("ui_mode", "modern"))
    app._interface_mode_changed()
    app._language_selected("English")
    pump(0.6)
    assert app.settings.ui_mode == "modern"
    assert app.t("modern.workspace") == "Workspace"
    capture("modern-workspace-en.png")
finally:
    app._on_close()
