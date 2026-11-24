"""Capture a real animated mini widget on a white background."""
import os
from pathlib import Path
import sys
import time

import customtkinter as ctk
import tkinter as tk
from PIL import Image, ImageDraw, ImageGrab

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
BUILD = ROOT / "build"
BUILD.mkdir(exist_ok=True)
os.environ["PULSECLICK_PROFILE_PATH"] = str(BUILD / "gif-mini-profile.json")
Path(os.environ["PULSECLICK_PROFILE_PATH"]).unlink(missing_ok=True)

from pulseclick.ui import PulseClickApp

ctk.set_window_scaling(1.0)
ctk.set_widget_scaling(1.0)

frames = []
for color, label in (("#F43F5E", "1"), ("#22C55E", "2"), ("#3B82F6", "3"), ("#EAB308", "4")):
    frame = Image.new("RGBA", (96, 96), color)
    ImageDraw.Draw(frame).text((42, 32), label, fill="white", stroke_width=1)
    frames.append(frame)
gif_path = BUILD / "mini-loop.gif"
frames[0].save(
    gif_path, save_all=True, append_images=frames[1:], duration=[250] * 4,
    loop=0, optimize=False,
)

app = PulseClickApp()
white = None
try:
    app.withdraw()
    white = tk.Toplevel(app)
    white.configure(bg="white")
    white.overrideredirect(True)
    white.geometry("280x280+420+220")
    white.attributes("-topmost", True)
    white.deiconify()
    white.lift()
    white.focus_force()
    app.update()
    app.settings.mini_image_path = str(gif_path)
    app.settings.mini_animation = "none"
    app.settings.mini_shape = "circle"
    app.settings.mini_size = 88
    app.settings.mini_x = 496
    app.settings.mini_y = 296
    app._set_mini_enabled(True)
    app.mini_widget.apply_appearance()
    app.mini_widget.show()

    observed = []
    captured = set()

    def pump(seconds):
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            app.update()
            index = app.mini_widget._animation_index
            if not observed or observed[-1] != index:
                observed.append(index)
            if index in (0, 1) and index not in captured:
                app.update_idletasks()
                x = app.mini_widget.badge.winfo_rootx() - 20
                y = app.mini_widget.badge.winfo_rooty() - 20
                screenshot = ImageGrab.grab(bbox=(x, y, x + 128, y + 128), all_screens=True)
                screenshot.save(BUILD / f"mini-gif-frame-{index}.png")
                assert screenshot.getpixel((0, 0)) == (255, 255, 255), f"Transparent corner is not white: {screenshot.getpixel((0, 0))}"
                captured.add(index)
            time.sleep(0.01)

    pump(0.72)
    assert observed.count(0) >= 1 and 1 in observed, observed
    assert len(captured) == 2, captured
    pump(0.65)
    assert 0 in observed[2:], f"GIF did not loop: {observed}"
    print({"frames": len(app.mini_widget._animation_frames), "durations": app.mini_widget._animation_durations, "observed": observed})
    for name in ("mini-loop.gif", "mini-gif-frame-0.png", "mini-gif-frame-1.png"):
        path = BUILD / name
        print(path.name, path.stat().st_size, "bytes")
finally:
    if white is not None:
        try:
            white.destroy()
        except Exception:
            pass
    app._on_close()
