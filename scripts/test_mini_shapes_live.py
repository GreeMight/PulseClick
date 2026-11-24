"""Visual verification of transparent mini-widget shapes and center-cropped images."""
import os
from pathlib import Path
import sys
import time

import customtkinter as ctk
from PIL import Image, ImageDraw, ImageGrab

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
PROFILE = ROOT / "build" / "mini-shapes-live-profile.json"
PROFILE.unlink(missing_ok=True)
os.environ["PULSECLICK_PROFILE_PATH"] = str(PROFILE)

from pulseclick.native import enable_dpi_awareness
from pulseclick.ui import PulseClickApp

enable_dpi_awareness()
ctk.set_window_scaling(1.0)
ctk.set_widget_scaling(1.0)
app = PulseClickApp()
app.withdraw()
backdrop = ctk.CTkToplevel(app)
backdrop.overrideredirect(True)
backdrop.configure(fg_color="#F8FAFC")
backdrop.geometry("420x190+100+100")
backdrop.resizable(False, False)


def pump(seconds=0.25):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        app.update()
        time.sleep(0.008)


try:
    source = Image.new("RGB", (480, 160), "#EF4444")
    draw = ImageDraw.Draw(source)
    draw.rectangle((160, 0, 319, 159), fill="#06B6D4")
    draw.ellipse((195, 35, 284, 124), fill="#FDE047")
    source_path = ROOT / "build" / "mini-crop-source.png"
    source.save(source_path)

    app.settings.mini_image_path = str(source_path)
    app.settings.mini_size = 88
    app.settings.mini_animation = "none"
    app.settings.mini_accent = "#8B5CF6"
    app._set_mini_enabled(True)
    backdrop.deiconify()
    backdrop.attributes("-topmost", True)
    backdrop.lift()
    backdrop.update()
    pump(0.4)

    shots = []
    for shape in ("circle", "rounded", "square"):
        app.settings.mini_shape = shape
        app.mini_widget.apply_appearance()
        x, y = 180, 140
        app.settings.mini_x, app.settings.mini_y = x, y
        app.mini_widget.show()
        app.mini_widget.badge.geometry(f"88x88+{x}+{y}")
        app.mini_widget.badge.lift()
        pump(0.35)
        margin = 12
        bx, by = app.mini_widget.badge.winfo_rootx(), app.mini_widget.badge.winfo_rooty()
        bw, bh = app.mini_widget.badge.winfo_width(), app.mini_widget.badge.winfo_height()
        shot = ImageGrab.grab(
            bbox=(bx - margin, by - margin, bx + bw + margin, by + bh + margin),
            all_screens=True,
        ).convert("RGB")
        shot.save(ROOT / "build" / f"mini-{shape}-debug.png")
        for point in ((1, 1), (shot.width - 2, 1), (1, shot.height - 2), (shot.width - 2, shot.height - 2)):
            red, green, blue = shot.getpixel(point)
            assert min(red, green, blue) > 225, (shape, point, shot.getpixel(point))
        center = shot.getpixel((shot.width // 2, shot.height // 2))
        assert max(center) - min(center) > 50, (shape, center)
        shots.append((shape, shot))
        print(f"{shape}: transparent outer corners and filled center-cropped image: OK")

    sheet = Image.new("RGB", (shots[0][1].width * 3 * 3, shots[0][1].height * 3 + 34), "#111827")
    draw = ImageDraw.Draw(sheet)
    for index, (shape, shot) in enumerate(shots):
        enlarged = shot.resize((shot.width * 3, shot.height * 3), Image.Resampling.NEAREST)
        sheet.paste(enlarged, (index * enlarged.width, 34))
        draw.text((index * enlarged.width + 12, 10), shape, fill="white")
    sheet.save(ROOT / "build" / "mini-shapes-live.png")
finally:
    try:
        backdrop.destroy()
    except Exception:
        pass
    app._on_close()
