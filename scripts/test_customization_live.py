"""Live visual and native verification for the new customization tabs."""
import os
from pathlib import Path
import sys
import time

import customtkinter as ctk
from PIL import Image, ImageGrab

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ["PULSECLICK_PROFILE_PATH"] = str(ROOT / "build" / "customization-live-profile.json")
Path(os.environ["PULSECLICK_PROFILE_PATH"]).unlink(missing_ok=True)

from pulseclick.models import Action
from pulseclick.native import enable_dpi_awareness
from pulseclick.ui import PulseClickApp

enable_dpi_awareness()
ctk.set_window_scaling(1.0)
ctk.set_widget_scaling(1.0)
app = PulseClickApp()


def pump(seconds=0.2):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        app.update()
        time.sleep(0.008)


def screenshot(name):
    app.update_idletasks()
    x, y = app.winfo_rootx(), app.winfo_rooty()
    ImageGrab.grab(bbox=(x, y, x + app.winfo_width(), y + app.winfo_height()),
                   all_screens=True).save(ROOT / "build" / name, quality=82)


class FakeController:
    def get_cursor_position(self):
        return 0, 0
    def set_cursor_position(self, x, y):
        pass
    def click(self, x, y, button, hold_ms, wait):
        wait(hold_ms)


try:
    app.geometry("1200x820+80+40")
    pump(0.5)
    app.section_tabs.set(app.t("tabs.customization"))
    icon = ROOT / "build" / "custom-mini.png"
    Image.new("RGBA", (128, 128), (103, 232, 249, 255)).save(icon)
    app.settings.mini_image_path = str(icon)
    app.settings.mini_shape = "circle"
    app.settings.mini_animation = "pulse"
    app.settings.mini_size = 72
    app.settings.mini_accent = "#67E8F9"
    app._sync_settings_ui()
    app._appearance_changed()
    app._set_mini_enabled(True)
    pump(0.35)
    screenshot("custom-tabs-ru.jpg")
    print("Russian customization tab and animated custom mini icon: OK")

    app._language_selected("English")
    pump(0.35)
    app.section_tabs.set(app.t("tabs.customization"))
    pump(0.2)
    screenshot("custom-tabs-en.jpg")
    assert app.t("cursor.enabled") == "Temporary cursor"
    print("Live English switch and rebuilt tabs: OK")

    app.engine.controller = FakeController()
    app.settings.cursor_enabled = True
    app.settings.cursor_style = "diamond"
    app.settings.cursor_color = "#67E8F9"
    app.settings.cursor_size = 36
    app.settings.start_delay_ms = 0
    app.settings.restore_cursor = False
    app.settings.infinite = True
    assert app.engine.start([Action(x=1, y=1)], app.settings)
    deadline = time.monotonic() + 2
    while not app.cursor_manager.active and time.monotonic() < deadline:
        pump(0.02)
    assert app.cursor_manager.active, app.cursor_manager.last_error
    # Deliberately block Tk: the worker must still restore the original cursor.
    time.sleep(0.35)
    app.engine.request_stop()
    app.engine.wait(2)
    assert not app.cursor_manager.active
    assert not app.engine.is_running
    print("Temporary native cursor restored by worker while UI is blocked: OK")
finally:
    app.cursor_manager.restore()
    app._on_close()
