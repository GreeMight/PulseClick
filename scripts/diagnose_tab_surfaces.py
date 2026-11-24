import os
import sys
import time
from pathlib import Path

import customtkinter as ctk
from PIL import ImageGrab, ImageTk

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ["PULSECLICK_PROFILE_PATH"] = str(ROOT / "build" / "diagnose-tabs.json")

from pulseclick.ui import PulseClickApp

ctk.set_window_scaling(1.0)
ctk.set_widget_scaling(1.0)
app = PulseClickApp()


def pump(seconds=0.35):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        app.update()
        time.sleep(0.005)


try:
    app.geometry("1200x820+40+20")
    pump()
    app.settings.window_image_path = str(ROOT / "build" / "window-layer-test.png")
    app._apply_window_background()
    app._window_opacity_changed(0)
    pump()
    for key in ("tabs.customization", "tabs.profile", "tabs.settings", "tabs.fishing"):
        app.section_tabs.set(app.t(key))
        app._section_changed()
        pump()
        x, y = app.winfo_rootx(), app.winfo_rooty()
        ImageGrab.grab(bbox=(x, y, x + app.winfo_width(), y + app.winfo_height()), all_screens=True).save(ROOT / "build" / f"diagnose-{key}-before.png")
        app._refresh_background_surfaces()
        pump(0.1)
        ImageGrab.grab(bbox=(x, y, x + app.winfo_width(), y + app.winfo_height()), all_screens=True).save(ROOT / "build" / f"diagnose-{key}-after.png")
        print("\nTAB", key)
        for name, widget in (
            ("actions", app.actions_scroll),
            ("profile", app.current_action_label.master),
            ("settings", app.mini_switch.master),
            ("custom", app.window_opacity_value.master.master),
            ("fishing_outer", app.fishing_confidence_value.master.master),
            ("fishing_inner", app.fishing_scroll),
        ):
            if not widget.winfo_viewable():
                continue
            record = app._surface_compositor._records.get(id(widget))
            geometry = app._surface_compositor._geometry(widget)
            print(name, "geom", geometry, "record", bool(record), "children", [(type(c).__name__, c.winfo_manager()) for c in widget.winfo_children()][:4])
            if record:
                image = ImageTk.getimage(record[2]).convert("RGB")
                x = min(100, image.width - 1)
                y = min(100, image.height - 1)
                print(" photo", image.size, image.getpixel((x, y)), "expected", app._surface_compositor._composite.getpixel((geometry[0] + x, geometry[1] + y)))
            surface = getattr(widget, "_pulseclick_surface_label", None)
            if surface:
                print(" child surface", surface.winfo_width(), surface.winfo_height(), "stack", surface.tk.call("winfo", "children", widget))
finally:
    app._on_close()
