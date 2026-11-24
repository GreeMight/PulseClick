"""Verify real Fishing and pointer modes in the packaged EXE on a safe target."""
from __future__ import annotations

import ctypes
from ctypes import wintypes
import os
from pathlib import Path
import subprocess
import sys
import time
import tkinter as tk

import numpy as np
from PIL import Image, ImageTk

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from pulseclick.models import Action, FishingTarget, Profile, Settings
from pulseclick.native import INPUT, INPUTUNION, KEYBDINPUT, InputController, KEYEVENTF_KEYUP, VK_ESCAPE, VK_F8, enable_dpi_awareness
from pulseclick.storage import save_profile

BUILD = ROOT / "build"
BUILD.mkdir(exist_ok=True)
rng = np.random.default_rng(20261121)
rgba = rng.integers(0, 256, size=(12, 12, 4), dtype=np.uint8)
rgba[:, :, 3] = 255
rgba[0, 0, 3] = rgba[0, -1, 3] = rgba[-1, 0, 3] = rgba[-1, -1, 3] = 0
template_image = Image.fromarray(rgba)
template = BUILD / "exe-fishing-target.png"
template_image.save(template)
profile = BUILD / "exe-fishing-profile.json"
save_profile(Profile(
    actions=[Action(kind="pointer", hold_ms=20)],
    settings=Settings(
        interval_ms=30, infinite=True, start_delay_ms=0,
        minimize_on_start=False, restore_cursor=False,
        restore_window_on_stop=False, completion_toast=False,
        fishing_confidence=90, fishing_scan_ms=100,
        fishing_cooldown_ms=60000, fishing_hold_ms=20,
    ),
    fishing_targets=[FishingTarget(path=str(template), name="Тестовый поплавок")],
), profile)

enable_dpi_awareness()
env = os.environ.copy()
env["PULSECLICK_PROFILE_PATH"] = str(profile)
process = subprocess.Popen([str(ROOT / "dist" / "PulseClick.exe")], cwd=str(ROOT / "dist"), env=env)
user32 = ctypes.WinDLL("user32")
user32.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
user32.FindWindowW.restype = wintypes.HWND
user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]

target = tk.Tk()
target.title("PulseClick — packaged Fishing verification")
target.geometry("420x300+70+70")
target.attributes("-topmost", True)
target.configure(bg="#101020")
counts = {"fishing": 0, "first": 0, "second": 0}
photo = ImageTk.PhotoImage(template_image.resize((18, 18), Image.Resampling.LANCZOS), master=target)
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
controller = InputController()


def pump(seconds=0.1):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        status.configure(text=f"Поиск: {counts['fishing']}  •  курсор: {counts['first']} / {counts['second']}")
        target.update()
        time.sleep(0.005)


def external_key(code):
    down = INPUT(type=1, union=INPUTUNION(ki=KEYBDINPUT(code, 0, 0, 0, 0)))
    up = INPUT(type=1, union=INPUTUNION(ki=KEYBDINPUT(code, 0, KEYEVENTF_KEYUP, 0, 0)))
    InputController._send([down])
    time.sleep(0.05)
    InputController._send([up])


def wait_for(key, minimum, timeout=12):
    deadline = time.monotonic() + timeout
    while counts[key] < minimum and time.monotonic() < deadline:
        pump(0.03)
        if process.poll() is not None:
            raise RuntimeError(f"EXE exited: {process.returncode}")
    assert counts[key] >= minimum, f"No packaged click for {key}: {counts}"


def assert_stable(key):
    pump(0.4)
    value = counts[key]
    pump(0.6)
    assert counts[key] == value, f"Packaged clicks continued after stop: {value} -> {counts[key]}"


def select_tab(window, fishing):
    rectangle = wintypes.RECT()
    user32.GetWindowRect(window, ctypes.byref(rectangle))
    width = rectangle.right - rectangle.left
    height = rectangle.bottom - rectangle.top
    relative_x = 0.925 if fishing else 0.683
    point = (
        rectangle.left + round(width * relative_x),
        rectangle.top + round(height * 0.181),
    )
    print(f"Selecting {'Fishing' if fishing else 'Profile'} at {point}; rect={rectangle.left, rectangle.top, width, height}")
    controller.click(*point, "left", 30, lambda ms: time.sleep(ms / 1000))
    pump(0.25)
    from PIL import ImageGrab
    ImageGrab.grab(all_screens=True).save(BUILD / f"exe-fishing-tab-{fishing}.png")


window = None
try:
    for _ in range(70):
        pump(0.1)
        window = user32.FindWindowW(None, "PulseClick — умный авто-кликер")
        if window:
            break
        if process.poll() is not None:
            raise RuntimeError(f"EXE exited early: {process.returncode}")
    assert window, "Packaged window not found"
    pump(4.0)  # The one-file build may still be rendering after its title appears.

    select_tab(window, True)
    external_key(VK_F8)
    wait_for("fishing", 1)
    external_key(VK_F8)
    assert_stable("fishing")
    print("Packaged EXE: OpenCV found the real image, clicked it, F8 stopped: OK")

    external_key(VK_F8)
    wait_for("fishing", 2)
    external_key(VK_ESCAPE)
    assert_stable("fishing")
    print("Packaged EXE: Fishing restart and Esc stop: OK")

    select_tab(window, False)
    target.update_idletasks()
    controller.set_cursor_position(first.winfo_rootx() + first.winfo_width() // 2, first.winfo_rooty() + first.winfo_height() // 2)
    external_key(VK_F8)
    wait_for("first", 2)
    controller.set_cursor_position(second.winfo_rootx() + second.winfo_width() // 2, second.winfo_rooty() + second.winfo_height() // 2)
    wait_for("second", 2)
    external_key(VK_ESCAPE)
    assert_stable("second")
    print("Packaged EXE: pointer clicks followed the mouse and Esc stopped: OK")

    user32.PostMessageW(window, 0x0010, 0, 0)
    process.wait(timeout=10)
    assert process.returncode == 0, process.returncode
    print("Packaged EXE closed gracefully: OK")
finally:
    if process.poll() is None:
        external_key(VK_ESCAPE)
        subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"], check=False, capture_output=True)
        process.wait(timeout=5)
    target.destroy()
