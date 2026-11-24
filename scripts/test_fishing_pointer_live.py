"""Safe real-screen verification for Fishing and current-pointer clicks."""
from __future__ import annotations

import json
import os
from pathlib import Path
import sys
import tempfile
import time
import tkinter as tk

import numpy as np
from PIL import Image, ImageTk

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import customtkinter as ctk
from pulseclick.models import Action, FishingTarget, Profile, Settings
from pulseclick.native import INPUT, INPUTUNION, KEYBDINPUT, InputController, KEYEVENTF_KEYUP, VK_ESCAPE, VK_F8, enable_dpi_awareness
from pulseclick.storage import save_profile
from pulseclick.ui import PulseClickApp


def external_key(code: int) -> None:
    down = INPUT(type=1, union=INPUTUNION(ki=KEYBDINPUT(code, 0, 0, 0, 0)))
    up = INPUT(type=1, union=INPUTUNION(ki=KEYBDINPUT(code, 0, KEYEVENTF_KEYUP, 0, 0)))
    InputController._send([down])
    time.sleep(0.05)
    InputController._send([up])


def main() -> None:
    enable_dpi_awareness()
    ctk.set_window_scaling(1.0)
    ctk.set_widget_scaling(1.0)
    with tempfile.TemporaryDirectory(dir=ROOT / "build") as directory:
        folder = Path(directory)
        rng = np.random.default_rng(20261121)
        rgba = rng.integers(0, 256, size=(12, 12, 4), dtype=np.uint8)
        rgba[:, :, 3] = 255
        rgba[0, 0, 3] = rgba[0, -1, 3] = rgba[-1, 0, 3] = rgba[-1, -1, 3] = 0
        template_image = Image.fromarray(rgba)
        template_path = folder / "bobber.png"
        template_image.save(template_path)
        profile_path = folder / "profile.json"
        settings = Settings(
            interval_ms=30, infinite=True, start_delay_ms=0,
            minimize_on_start=False, restore_cursor=False,
            restore_window_on_stop=False, completion_toast=False,
            fishing_confidence=90, fishing_scan_ms=100,
            fishing_cooldown_ms=60000, fishing_hold_ms=20,
        )
        save_profile(Profile(
            actions=[Action(kind="pointer", hold_ms=20)],
            settings=settings,
            fishing_targets=[FishingTarget(path=str(template_path), name="Тестовый поплавок")],
        ), profile_path)
        os.environ["PULSECLICK_PROFILE_PATH"] = str(profile_path)

        app = PulseClickApp()
        target = tk.Toplevel(app)
        target.title("PulseClick — безопасный тест поиска")
        target.geometry("420x300+70+70")
        target.attributes("-topmost", True)
        target.configure(bg="#101020")
        counts = {"fishing": 0, "first": 0, "second": 0}
        displayed = template_image.resize((18, 18), Image.Resampling.LANCZOS)
        photo = ImageTk.PhotoImage(displayed, master=target)
        bobber = tk.Label(target, image=photo, bd=0, highlightthickness=0)
        bobber.pack(pady=(20, 8))
        bobber.bind("<Button-1>", lambda _event: counts.__setitem__("fishing", counts["fishing"] + 1))
        status = tk.Label(target, text="0", fg="white", bg="#101020", font=("Segoe UI", 12))
        status.pack()
        first = tk.Button(target, text="Первая позиция", font=("Segoe UI", 12))
        first.pack(pady=4)
        second = tk.Button(target, text="Вторая позиция", font=("Segoe UI", 12))
        second.pack(pady=4)
        first.bind("<Button-1>", lambda _event: counts.__setitem__("first", counts["first"] + 1))
        second.bind("<Button-1>", lambda _event: counts.__setitem__("second", counts["second"] + 1))

        def pump(seconds: float = 0.1) -> None:
            deadline = time.monotonic() + seconds
            while time.monotonic() < deadline:
                status.configure(text=f"Поиск: {counts['fishing']}  •  курсор: {counts['first']} / {counts['second']}")
                app.update()
                time.sleep(0.005)

        def wait_for(key: str, minimum: int, timeout: float = 8) -> None:
            deadline = time.monotonic() + timeout
            while counts[key] < minimum and time.monotonic() < deadline:
                pump(0.03)
            assert counts[key] >= minimum, f"No real click for {key}: {counts}"

        def assert_stable(key: str) -> None:
            pump(0.35)
            value = counts[key]
            pump(0.5)
            assert counts[key] == value, f"Clicks continued after stop: {value} -> {counts[key]}"

        try:
            app.section_tabs.set(app.t("tabs.fishing"))
            app._section_changed()
            pump(0.8)
            external_key(VK_F8)
            wait_for("fishing", 1)
            external_key(VK_F8)
            assert_stable("fishing")
            print("Real screen: image found, center clicked once, F8 stopped: OK")

            external_key(VK_F8)
            wait_for("fishing", 2)
            external_key(VK_ESCAPE)
            assert_stable("fishing")
            print("Real screen: repeated search and Esc stop: OK")

            app.section_tabs.set(app.t("tabs.profile"))
            app._section_changed()
            app.update_idletasks()
            InputController().set_cursor_position(
                first.winfo_rootx() + first.winfo_width() // 2,
                first.winfo_rooty() + first.winfo_height() // 2,
            )
            external_key(VK_F8)
            wait_for("first", 2)
            InputController().set_cursor_position(
                second.winfo_rootx() + second.winfo_width() // 2,
                second.winfo_rooty() + second.winfo_height() // 2,
            )
            wait_for("second", 2)
            external_key(VK_ESCAPE)
            assert_stable("second")
            print("Real input: pointer clicks followed the mouse and Esc stopped: OK")
        finally:
            if app.engine.is_running:
                external_key(VK_ESCAPE)
                app.engine.wait(2)
            app._on_close()


if __name__ == "__main__":
    main()
