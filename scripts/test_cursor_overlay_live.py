"""Verify the click-through cursor overlay, native following and hotkey hiding."""
from __future__ import annotations

import ctypes
from ctypes import wintypes
import os
from pathlib import Path
import sys
import tempfile
import time
import tkinter as tk

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import customtkinter as ctk
from pulseclick.models import Action, Profile, Settings
from pulseclick.native import (
    INPUT, INPUTUNION, InputController, KEYBDINPUT, KEYEVENTF_KEYUP,
    MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP, MOUSEINPUT,
    VK_ESCAPE, VK_F8, enable_dpi_awareness,
)
from pulseclick.storage import save_profile
from pulseclick.ui import PulseClickApp


def external_key(code):
    InputController._send([INPUT(type=1, union=INPUTUNION(ki=KEYBDINPUT(code, 0, 0, 0, 0)))])
    time.sleep(0.04)
    InputController._send([INPUT(type=1, union=INPUTUNION(ki=KEYBDINPUT(code, 0, KEYEVENTF_KEYUP, 0, 0)))])


def main():
    enable_dpi_awareness()
    ctk.set_window_scaling(1.0)
    ctk.set_widget_scaling(1.0)
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
    user32.FindWindowW.restype = wintypes.HWND
    user32.IsWindowVisible.argtypes = [wintypes.HWND]
    user32.IsWindowVisible.restype = wintypes.BOOL
    with tempfile.TemporaryDirectory(dir=ROOT / "build") as directory:
        profile_path = Path(directory) / "profile.json"
        settings = Settings(
            interval_ms=100, infinite=True, start_delay_ms=0,
            minimize_on_start=False, restore_cursor=False,
            restore_window_on_stop=False, completion_toast=False,
            cursor_enabled=True, cursor_style="diamond", cursor_size=40,
            cursor_color="#67E8F9",
        )
        save_profile(Profile(actions=[Action(kind="key", key_code=65, key_name="A")], settings=settings), profile_path)
        os.environ["PULSECLICK_PROFILE_PATH"] = str(profile_path)
        app = PulseClickApp()
        target = tk.Toplevel(app)
        target.title("PulseClick — safe cursor overlay test")
        target.geometry("360x180+80+80")
        target.attributes("-topmost", True)
        clicks = {"count": 0}
        button = tk.Button(target, text="Click-through target", font=("Segoe UI", 14))
        button.pack(expand=True, fill="both", padx=30, pady=30)
        button.bind("<Button-1>", lambda _event: clicks.__setitem__("count", clicks["count"] + 1))

        def pump(seconds=0.1):
            deadline = time.monotonic() + seconds
            while time.monotonic() < deadline:
                app.update()
                time.sleep(0.005)

        def overlay_visible(expected, timeout=3):
            deadline = time.monotonic() + timeout
            hwnd = 0
            while time.monotonic() < deadline:
                pump(0.03)
                hwnd = user32.FindWindowW(None, "PulseClick Cursor Overlay")
                if hwnd and bool(user32.IsWindowVisible(hwnd)) == expected:
                    return hwnd
            raise AssertionError(f"Overlay visibility did not become {expected}: hwnd={hwnd}")

        controller = InputController()
        try:
            app.geometry("1200x820+500+100")
            pump(0.5)
            external_key(VK_F8)
            hwnd = overlay_visible(True)
            x = button.winfo_rootx() + button.winfo_width() // 2
            y = button.winfo_rooty() + button.winfo_height() // 2
            controller.set_cursor_position(x, y)
            pump(0.25)
            rect = wintypes.RECT()
            user32.GetWindowRect(hwnd, ctypes.byref(rect))
            # Diamond hotspot is exactly its center.
            assert abs(rect.left - (x - 20)) <= 2 and abs(rect.top - (y - 20)) <= 2, (rect.left, rect.top, x, y)
            InputController._send([
                INPUT(type=0, union=INPUTUNION(mi=MOUSEINPUT(0, 0, 0, MOUSEEVENTF_LEFTDOWN, 0, 0))),
                INPUT(type=0, union=INPUTUNION(mi=MOUSEINPUT(0, 0, 0, MOUSEEVENTF_LEFTUP, 0, 0))),
            ])
            pump(0.3)
            assert clicks["count"] == 1, f"Overlay intercepted the click: {clicks}"
            external_key(VK_F8)
            overlay_visible(False)
            external_key(VK_F8)
            overlay_visible(True)
            external_key(VK_ESCAPE)
            overlay_visible(False)
            assert app.cursor_manager.active is False
            print("Cursor overlay follows exactly, passes clicks, F8/Esc hide and restore: OK")
        finally:
            if app.engine.is_running:
                external_key(VK_ESCAPE)
                app.engine.wait(2)
            app._on_close()


if __name__ == "__main__":
    main()
