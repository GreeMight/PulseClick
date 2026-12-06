"""Short-lived, click-through water ripple for the transparent radial menu."""
from __future__ import annotations

import math
import time
import tkinter as tk

from PIL import Image, ImageDraw, ImageTk

from .mini_styles import flatten_mini_transparency


TRANSPARENT = "#010203"


def _blend(first: str, second: str, amount: float) -> str:
    amount = max(0.0, min(1.0, amount))
    a = tuple(int(first[index:index + 2], 16) for index in (1, 3, 5))
    b = tuple(int(second[index:index + 2], 16) for index in (1, 3, 5))
    return "#" + "".join(f"{round(x + (y - x) * amount):02X}" for x, y in zip(a, b))


def render_ripple(progress: float, size: int = 132) -> Image.Image:
    """Render expanding, slightly irregular rings without external assets."""
    progress = max(0.0, min(1.0, progress))
    scale = 2
    image = Image.new("RGBA", (size * scale, size * scale), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    center = size * scale / 2
    for ring in range(3):
        local = progress + ring * 0.13
        if local >= 1.0:
            continue
        radius = (9 + local * 49) * scale
        amplitude = (2.8 - ring * 0.45) * (1.0 - local) * scale
        points = []
        for index in range(97):
            angle = index * math.tau / 96
            wave = math.sin(angle * (6 + ring) + progress * 15 + ring) * amplitude
            r = radius + wave
            points.append((center + math.cos(angle) * r, center + math.sin(angle) * r))
        color = _blend(("#A5F3FC", "#67E8F9", "#A78BFA")[ring], "#182638", local * 0.72)
        width = max(scale, round((3 - ring * 0.5) * (1.0 - local) * scale))
        if local < 0.76:
            draw.line(points, fill=color, width=width, joint="curve")
        else:
            # Late rings break into droplets instead of requiring alpha fading.
            for start in range(0, 96, 12):
                draw.line(points[start:start + 7], fill=color, width=width, joint="curve")
    return flatten_mini_transparency(image.resize((size, size), Image.Resampling.LANCZOS))


class ClickRipple:
    DURATION = 0.42
    SIZE = 132

    def __init__(self, master: tk.Misc, screen_x: int, screen_y: int, on_close=None) -> None:
        self.on_close = on_close
        self._closed = False
        self._after = None
        self._photo = None
        self.window = tk.Toplevel(master)
        self.window.withdraw()
        self.window.overrideredirect(True)
        self.window.attributes("-topmost", True)
        self.window.configure(bg=TRANSPARENT)
        self.window.attributes("-transparentcolor", TRANSPARENT)
        self.window.geometry(
            f"{self.SIZE}x{self.SIZE}+{screen_x - self.SIZE // 2}+{screen_y - self.SIZE // 2}"
        )
        self.canvas = tk.Canvas(
            self.window, width=self.SIZE, height=self.SIZE, bg=TRANSPARENT,
            highlightthickness=0, borderwidth=0,
        )
        self.canvas.pack(fill="both", expand=True)
        self.window.update_idletasks()
        self._make_click_through()
        self._started = time.monotonic()
        self._tick()
        self.window.deiconify()

    def _make_click_through(self) -> None:
        try:
            from .native import user32
            hwnd = self.window.winfo_id()
            style = user32.GetWindowLongW(hwnd, -20)
            user32.SetWindowLongW(hwnd, -20, style | 0x00000020 | 0x00080000 | 0x08000000)
        except Exception:
            pass

    def _tick(self) -> None:
        if self._closed:
            return
        progress = (time.monotonic() - self._started) / self.DURATION
        if progress >= 1.0:
            self.close()
            return
        self._photo = ImageTk.PhotoImage(render_ripple(progress, self.SIZE), master=self.window)
        if not hasattr(self, "_image"):
            self._image = self.canvas.create_image(0, 0, image=self._photo, anchor="nw")
        else:
            self.canvas.itemconfigure(self._image, image=self._photo)
        self._after = self.window.after(24, self._tick)

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        if self._after is not None:
            try:
                self.window.after_cancel(self._after)
            except tk.TclError:
                pass
            self._after = None
        callback, self.on_close = self.on_close, None
        try:
            self.window.destroy()
        finally:
            if callback:
                callback()
