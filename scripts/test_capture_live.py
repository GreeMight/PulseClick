"""End-to-end capture check with real Win32 mouse and keyboard events."""
import os
from pathlib import Path
import sys
import time

import customtkinter as ctk
from PIL import ImageGrab

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pulseclick.native import InputController, VK_ESCAPE, enable_dpi_awareness
from pulseclick.ui import PulseClickApp

profile_path = ROOT / "build" / "capture-live-profile.json"
profile_path.unlink(missing_ok=True)
os.environ["PULSECLICK_PROFILE_PATH"] = str(profile_path)
enable_dpi_awareness()
ctk.set_window_scaling(1.0)
ctk.set_widget_scaling(1.0)
app = PulseClickApp()
controller = InputController()
original = controller.get_cursor_position()


def pump(seconds=0.2):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        app.update()
        time.sleep(0.01)


def wait(milliseconds):
    pump(milliseconds / 1000)


try:
    app.geometry("1200x820+80+40")
    pump(0.5)
    app._start_capture()
    pump(0.3)
    assert app.capture_overlay is not None
    ImageGrab.grab(all_screens=True).save(ROOT / "build" / "capture-live.png")

    points = ((850, 360), (990, 470), (1130, 580))
    for x, y in points:
        controller.click(x, y, "left", 40, wait)
        pump(0.15)
        assert not app.engine.is_running
        assert app.state() != "iconic"
    assert len(app._captured_batch) == 3, len(app._captured_batch)
    assert len(app.actions) == 0

    controller.click(1200, 650, "right", 40, wait)
    pump(0.3)
    assert not app._capture_active
    assert app.capture_overlay is None
    assert [(action.x, action.y) for action in app.actions] == list(points)
    assert not app.engine.is_running
    print("Real multi-point selection and RMB save: OK")

    app._start_capture()
    pump(0.2)
    controller.click(900, 400, "left", 30, wait)
    pump(0.1)
    controller.press_key(VK_ESCAPE, 40, wait)
    pump(0.3)
    assert not app._capture_active
    assert app.capture_overlay is None
    assert len(app.actions) == 3
    print("Real Escape cancellation without data loss: OK")

    app._set_mini_enabled(True)
    pump(0.3)
    badge = app.mini_widget.badge
    controller.click(
        badge.winfo_rootx() + badge.winfo_width() // 2,
        badge.winfo_rooty() + badge.winfo_height() // 2,
        "left", 40, wait,
    )
    pump(0.3)
    assert app.mini_widget.panel.winfo_viewable(), "One real icon click must open the panel"
    panel = app.mini_widget.panel
    x, y = panel.winfo_rootx(), panel.winfo_rooty()
    ImageGrab.grab(
        bbox=(x, y, x + panel.winfo_width(), y + panel.winfo_height()), all_screens=True,
    ).save(ROOT / "build" / "mini-live.png")
    print("Single real icon click opens mini panel: OK")

    app._begin_hotkey_remap("capture")
    controller.press_key(ord("J"), 40, wait)
    pump(0.2)
    assert app.settings.capture_hotkey == ord("J")
    assert app.settings.capture_hotkey_name == "J"
    print("Real hotkey remapping: OK")
finally:
    controller.set_cursor_position(*original)
    app._on_close()
