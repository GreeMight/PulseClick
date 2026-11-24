"""Verify the packaged click-through cursor overlay and native hotkey hiding."""
import ctypes
from ctypes import wintypes
import os
from pathlib import Path
import subprocess
import sys
import time
import tkinter as tk

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from pulseclick.models import Action, Profile, Settings
from pulseclick.native import (
    INPUT, INPUTUNION, KEYBDINPUT, KEYEVENTF_KEYUP, InputController,
    MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP, MOUSEINPUT,
    VK_ESCAPE, VK_F8, enable_dpi_awareness,
)
from pulseclick.storage import save_profile

BUILD = ROOT / "build"
BUILD.mkdir(exist_ok=True)
profile = BUILD / "exe-cursor-profile.json"
save_profile(Profile(
    actions=[Action(kind="key", name="Safe cursor test", key_code=65, key_name="A")],
    settings=Settings(
        interval_ms=100, infinite=True, start_delay_ms=0,
        minimize_on_start=False, restore_cursor=False,
        restore_window_on_stop=False, completion_toast=False,
        cursor_enabled=True, cursor_style="diamond",
        cursor_color="#67E8F9", cursor_size=40,
    ),
), profile)
enable_dpi_awareness()
env = os.environ.copy()
env["PULSECLICK_PROFILE_PATH"] = str(profile)
process = subprocess.Popen([str(ROOT / "dist" / "PulseClick.exe")], cwd=str(ROOT / "dist"), env=env)
user32 = ctypes.WinDLL("user32", use_last_error=True)
user32.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
user32.FindWindowW.restype = wintypes.HWND
user32.IsWindowVisible.argtypes = [wintypes.HWND]
user32.IsWindowVisible.restype = wintypes.BOOL
user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)


class ICONINFO(ctypes.Structure):
    _fields_ = [("fIcon", wintypes.BOOL), ("xHotspot", wintypes.DWORD),
                ("yHotspot", wintypes.DWORD), ("hbmMask", wintypes.HBITMAP),
                ("hbmColor", wintypes.HBITMAP)]


class BITMAP(ctypes.Structure):
    _fields_ = [("bmType", wintypes.LONG), ("bmWidth", wintypes.LONG),
                ("bmHeight", wintypes.LONG), ("bmWidthBytes", wintypes.LONG),
                ("bmPlanes", wintypes.WORD), ("bmBitsPixel", wintypes.WORD),
                ("bmBits", ctypes.c_void_p)]


user32.GetIconInfo.argtypes = [ctypes.c_void_p, ctypes.POINTER(ICONINFO)]
user32.GetIconInfo.restype = wintypes.BOOL
gdi32.GetObjectW.argtypes = [wintypes.HBITMAP, ctypes.c_int, ctypes.c_void_p]
gdi32.GetObjectW.restype = ctypes.c_int
gdi32.GetBitmapBits.argtypes = [wintypes.HBITMAP, wintypes.LONG, ctypes.c_void_p]
gdi32.GetBitmapBits.restype = wintypes.LONG
gdi32.DeleteObject.argtypes = [wintypes.HBITMAP]
gdi32.DeleteObject.restype = wintypes.BOOL


def cursor_pixels(handle):
    """Compare cursor appearance, not HCURSOR values that Windows may reuse."""
    info = ICONINFO()
    assert user32.GetIconInfo(ctypes.c_void_p(handle), ctypes.byref(info))
    try:
        source = info.hbmColor or info.hbmMask
        bitmap = BITMAP()
        assert gdi32.GetObjectW(source, ctypes.sizeof(bitmap), ctypes.byref(bitmap))
        size = bitmap.bmWidthBytes * bitmap.bmHeight
        pixels = ctypes.create_string_buffer(size)
        assert gdi32.GetBitmapBits(source, size, pixels) == size
        return pixels.raw
    finally:
        if info.hbmMask:
            gdi32.DeleteObject(info.hbmMask)
        if info.hbmColor:
            gdi32.DeleteObject(info.hbmColor)


target = tk.Tk()
target.title("PulseClick — packaged cursor verification")
target.geometry("400x190+80+80")
target.attributes("-topmost", True)
clicks = {"count": 0}
button = tk.Button(target, text="Click-through target", font=("Segoe UI", 15))
button.pack(expand=True, fill="both", padx=35, pady=35)
button.bind("<Button-1>", lambda _event: clicks.__setitem__("count", clicks["count"] + 1))
controller = InputController()


def pump(seconds):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        target.update()
        time.sleep(0.005)


def external_key(code):
    InputController._send([INPUT(type=1, union=INPUTUNION(ki=KEYBDINPUT(code, 0, 0, 0, 0)))])
    time.sleep(0.04)
    InputController._send([INPUT(type=1, union=INPUTUNION(ki=KEYBDINPUT(code, 0, KEYEVENTF_KEYUP, 0, 0)))])


def overlay_visible(expected, timeout=6):
    deadline = time.monotonic() + timeout
    hwnd = 0
    while time.monotonic() < deadline:
        pump(0.03)
        hwnd = user32.FindWindowW(None, "PulseClick Cursor Overlay")
        if hwnd and bool(user32.IsWindowVisible(hwnd)) == expected:
            return hwnd
        if process.poll() is not None:
            raise RuntimeError(f"EXE exited: {process.returncode}")
    raise AssertionError(f"Overlay visibility did not become {expected}: hwnd={hwnd}")


window = None
try:
    for _ in range(70):
        pump(0.1)
        window = user32.FindWindowW(None, "PulseClick — умный авто-кликер")
        if window:
            break
    assert window, "Packaged main window not found"
    pump(3)
    external_key(VK_F8)
    hwnd = overlay_visible(True)
    pump(0.2)
    running_pixels = cursor_pixels(user32.GetCursor())
    target.update_idletasks()
    x = button.winfo_rootx() + button.winfo_width() // 2
    y = button.winfo_rooty() + button.winfo_height() // 2
    controller.set_cursor_position(x, y)
    rect = wintypes.RECT()
    deadline = time.monotonic() + 4
    while time.monotonic() < deadline:
        pump(0.03)
        user32.GetWindowRect(hwnd, ctypes.byref(rect))
        if abs(rect.left - (x - 20)) <= 2 and abs(rect.top - (y - 20)) <= 2:
            break
    actual_cursor = controller.get_cursor_position()
    assert abs(rect.left - (x - 20)) <= 2 and abs(rect.top - (y - 20)) <= 2, (
        rect.left, rect.top, x, y, actual_cursor,
    )
    InputController._send([
        INPUT(type=0, union=INPUTUNION(mi=MOUSEINPUT(0, 0, 0, MOUSEEVENTF_LEFTDOWN, 0, 0))),
        INPUT(type=0, union=INPUTUNION(mi=MOUSEINPUT(0, 0, 0, MOUSEEVENTF_LEFTUP, 0, 0))),
    ])
    pump(0.3)
    assert clicks["count"] == 1, f"Overlay intercepted the click: {clicks}"
    external_key(VK_F8)
    overlay_visible(False)
    pump(0.2)
    assert cursor_pixels(user32.GetCursor()) != running_pixels, "Native cursor stayed custom after F8 stop"
    external_key(VK_F8)
    overlay_visible(True)
    pump(0.2)
    running_pixels = cursor_pixels(user32.GetCursor())
    external_key(VK_ESCAPE)
    overlay_visible(False)
    pump(0.2)
    assert cursor_pixels(user32.GetCursor()) != running_pixels, "Native cursor stayed custom after Esc stop"
    print("Packaged EXE: overlay and native cursor follow, pass clicks, F8/Esc restore: OK")
    user32.PostMessageW(window, 0x0010, 0, 0)
    process.wait(timeout=10)
    assert process.returncode == 0
finally:
    if window and process.poll() is None:
        user32.PostMessageW(window, 0x0010, 0, 0)
    try:
        process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"], check=False, capture_output=True)
        process.wait(timeout=5)
    try:
        target.destroy()
    except Exception:
        pass
