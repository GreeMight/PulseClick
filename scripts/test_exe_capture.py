"""Exercise the packaged app through its real window and Win32 input."""
import ctypes
from ctypes import wintypes
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from PIL import ImageGrab

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from pulseclick.native import InputController, enable_dpi_awareness

PROFILE = ROOT / "build" / "exe-capture-profile.json"
PROFILE.unlink(missing_ok=True)
PROFILE.parent.mkdir(parents=True, exist_ok=True)
PROFILE.write_text(json.dumps({"actions": [], "settings": {"mini_widget_enabled": True}}), encoding="utf-8")
env = os.environ.copy()
env["PULSECLICK_PROFILE_PATH"] = str(PROFILE)
enable_dpi_awareness()
controller = InputController()
original = controller.get_cursor_position()
process = subprocess.Popen([str(ROOT / "dist" / "PulseClick.exe")], cwd=str(ROOT / "dist"), env=env)
user32 = ctypes.WinDLL("user32")
user32.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
user32.FindWindowW.restype = wintypes.HWND
user32.ClientToScreen.argtypes = [wintypes.HWND, ctypes.c_void_p]
user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]


def wait(milliseconds):
    time.sleep(milliseconds / 1000)


def client_point(window, x, y):
    point = wintypes.POINT(x, y)
    if not user32.ClientToScreen(window, ctypes.byref(point)):
        raise RuntimeError("ClientToScreen failed")
    return point.x, point.y


try:
    window = None
    for _ in range(40):
        time.sleep(0.25)
        window = user32.FindWindowW(None, "PulseClick — умный авто-кликер")
        if window:
            break
        if process.poll() is not None:
            raise RuntimeError(f"EXE exited early: {process.returncode}")
    if not window:
        raise RuntimeError("Main EXE window not found")
    user32.ShowWindow(window, 9)
    user32.SetForegroundWindow(window)
    time.sleep(1.2)
    ImageGrab.grab(all_screens=True).save(ROOT / "build" / "exe-capture-before.png")

    start_point = client_point(window, 300, 218)
    print(f"Capture start click: {start_point}")
    controller.click(*start_point, "left", 40, wait)
    time.sleep(0.4)
    ImageGrab.grab(all_screens=True).save(ROOT / "build" / "exe-capture-overlay.png")
    points = ((850, 360), (990, 470), (1130, 580))
    for x, y in points:
        controller.click(x, y, "left", 40, wait)
        time.sleep(0.12)
        assert process.poll() is None, "EXE closed while selecting points"
    controller.click(1200, 650, "right", 40, wait)
    time.sleep(0.6)
    data = json.loads(PROFILE.read_text(encoding="utf-8"))
    assert [(item["x"], item["y"]) for item in data["actions"]] == list(points), data
    assert process.poll() is None
    print("Packaged EXE multi-point capture and RMB save: OK")

    data = json.loads(PROFILE.read_text(encoding="utf-8"))
    assert data["settings"]["mini_widget_enabled"] is True
    controller.click(1868, 176, "left", 40, wait)
    time.sleep(0.6)
    assert process.poll() is None
    ImageGrab.grab(all_screens=True).save(ROOT / "build" / "exe-mini-live.png")
    print("Packaged EXE mini widget enabled and clicked: OK")
    controller.click(1868, 176, "left", 40, wait)  # Close the compact panel.
    time.sleep(0.3)

    user32.PostMessageW(window, 0x0010, 0, 0)
    process.wait(timeout=8)
    assert process.returncode == 0, process.returncode
    print("Packaged EXE closed gracefully after using mini panel: OK")
finally:
    controller.set_cursor_position(*original)
    if process.poll() is None:
        subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"], check=False, capture_output=True)
        process.wait(timeout=5)
