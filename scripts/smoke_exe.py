"""Launch only this packaged build and visually verify its new radial mini UI."""
import ctypes
from ctypes import wintypes

try:
    ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
except (AttributeError, OSError):
    pass

import json
import os
from pathlib import Path
import subprocess
import time

from PIL import ImageGrab

root = Path(__file__).resolve().parent.parent
executable = (root / "dist" / "PulseClick.exe").resolve()
profile = root / "build" / "exe-smoke-profile.json"
profile.write_text(json.dumps({
    "actions": [],
    "settings": {
        "language": "ru",
        "mini_widget_enabled": True,
        "mini_style": "nova",
        "mini_interface": "radial",
        "mini_full_access": True,
        "mini_animation": "none",
        "mini_size": 72,
        "mini_x": 40,
        "mini_y": 40,
    },
}, ensure_ascii=False), encoding="utf-8")
env = os.environ.copy()
env["PULSECLICK_PROFILE_PATH"] = str(profile)
process = subprocess.Popen([str(executable)], cwd=str(executable.parent), env=env)

user32 = ctypes.WinDLL("user32")
kernel32 = ctypes.WinDLL("kernel32")
user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.c_void_p]
user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
user32.IsWindowVisible.argtypes = [wintypes.HWND]
user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
user32.SetForegroundWindow.argtypes = [wintypes.HWND]
user32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int,
                                ctypes.c_int, ctypes.c_int, wintypes.UINT]
user32.GetCursorPos.argtypes = [ctypes.c_void_p]
user32.SetCursorPos.argtypes = [ctypes.c_int, ctypes.c_int]
user32.mouse_event.argtypes = [wintypes.DWORD, wintypes.DWORD, wintypes.DWORD,
                               wintypes.DWORD, ctypes.POINTER(ctypes.c_ulong)]
user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
user32.SendMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
kernel32.OpenProcess.restype = wintypes.HANDLE
kernel32.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
CALLBACK = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)


class RECT(ctypes.Structure):
    _fields_ = [("left", wintypes.LONG), ("top", wintypes.LONG),
                ("right", wintypes.LONG), ("bottom", wintypes.LONG)]


def belongs_to_build(hwnd) -> bool:
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    handle = kernel32.OpenProcess(0x1000, False, pid.value)
    if not handle:
        return False
    try:
        size = wintypes.DWORD(32768)
        buffer = ctypes.create_unicode_buffer(size.value)
        if not kernel32.QueryFullProcessImageNameW(handle, 0, buffer, ctypes.byref(size)):
            return False
        return os.path.normcase(os.path.normpath(buffer.value)) == os.path.normcase(str(executable))
    finally:
        kernel32.CloseHandle(handle)


def windows():
    found = []

    def visit(hwnd, _lparam):
        if user32.IsWindowVisible(hwnd) and belongs_to_build(hwnd):
            rect = RECT()
            if user32.GetWindowRect(hwnd, ctypes.byref(rect)):
                title = ctypes.create_unicode_buffer(512)
                user32.GetWindowTextW(hwnd, title, len(title))
                found.append({
                    "hwnd": hwnd, "title": title.value, "rect": rect,
                    "width": rect.right - rect.left, "height": rect.bottom - rect.top,
                })
        return True

    callback = CALLBACK(visit)
    user32.EnumWindows(callback, 0)
    return found


def wait_window(predicate, description: str):
    for _ in range(40):
        match = next((item for item in windows() if predicate(item)), None)
        if match:
            return match
        if process.poll() is not None:
            raise RuntimeError(f"Executable exited early with code {process.returncode}")
        time.sleep(0.25)
    raise RuntimeError(f"{description} was not found; visible build windows: {windows()}")


def capture(item, name: str):
    user32.ShowWindow(item["hwnd"], 9)
    user32.SetWindowPos(item["hwnd"], -1, 0, 0, 0, 0, 0x0001 | 0x0002)
    user32.SetForegroundWindow(item["hwnd"])
    time.sleep(0.5)
    rect = RECT()
    if not user32.GetWindowRect(item["hwnd"], ctypes.byref(rect)):
        raise RuntimeError(f"Could not read bounds for {name}")
    image = ImageGrab.grab(bbox=(rect.left, rect.top, rect.right, rect.bottom), all_screens=True)
    target = root / "build" / name
    image.save(target)
    print(f"Captured {name}: {rect.right - rect.left}x{rect.bottom - rect.top}")


try:
    main = wait_window(
        lambda item: item["title"] == "PulseClick — умный авто-кликер" and item["width"] > 900,
        "Main window owned by the packaged build",
    )
    mini = wait_window(
        lambda item: 250 <= item["width"] <= 500 and 70 <= item["height"] <= 200,
        "Nova mini widget owned by the packaged build",
    )
    capture(main, "pulseclick-exe.png")
    capture(mini, "pulseclick-exe-mini.png")

    # Click the verified topmost widget, then immediately restore pointer position.
    point = wintypes.POINT()
    user32.GetCursorPos(ctypes.byref(point))
    rect = mini["rect"]
    try:
        user32.SetForegroundWindow(mini["hwnd"])
        user32.SetCursorPos(rect.left + mini["width"] // 2, rect.top + mini["height"] // 2)
        time.sleep(0.2)
        user32.mouse_event(0x0002, 0, 0, 0, None)
        user32.mouse_event(0x0004, 0, 0, 0, None)
    finally:
        user32.SetCursorPos(point.x, point.y)
    radial = wait_window(
        lambda item: 500 <= item["width"] <= 750 and 400 <= item["height"] <= 650,
        "Radial panel owned by the packaged build",
    )
    capture(radial, "pulseclick-exe-radial.png")

    # A real wheel event must reveal and rotate the central selection arrow.
    rect = radial["rect"]
    try:
        user32.SetForegroundWindow(radial["hwnd"])
        user32.SetCursorPos(rect.left + radial["width"] // 2, rect.top + 70)
        time.sleep(0.15)
        user32.mouse_event(0x0800, 0, 0, ctypes.c_ulong(-120).value, None)
        time.sleep(0.35)
    finally:
        user32.SetCursorPos(point.x, point.y)
    capture(radial, "pulseclick-exe-radial-arrow.png")

    # Clicking a point outside the visible menu must dismiss the real EXE panel.
    try:
        user32.SetCursorPos(5, 5)
        user32.mouse_event(0x0002, 0, 0, 0, None)
        time.sleep(0.12)
        user32.mouse_event(0x0004, 0, 0, 0, None)
        time.sleep(0.5)
    finally:
        user32.SetCursorPos(point.x, point.y)
    still_open = any(item["hwnd"] == radial["hwnd"] for item in windows())
    assert not still_open, "Radial panel did not close after an outside click"
    print("Outside click closed the packaged radial panel")

    # Full access opens a compact pointer tool directly from the radial node.
    rect = mini["rect"]
    time.sleep(0.5)
    user32.SetForegroundWindow(mini["hwnd"])
    user32.SetCursorPos(rect.left + mini["width"] // 2, rect.top + mini["height"] // 2)
    time.sleep(0.2)
    user32.mouse_event(0x0002, 0, 0, 0, None)
    time.sleep(0.12)
    user32.mouse_event(0x0004, 0, 0, 0, None)
    radial = wait_window(
        lambda item: 500 <= item["width"] <= 750 and 400 <= item["height"] <= 650,
        "Reopened radial panel owned by the packaged build",
    )
    time.sleep(0.35)
    rect = radial["rect"]
    user32.SetForegroundWindow(radial["hwnd"])
    user32.SetCursorPos(rect.left + 457, rect.top + 415)
    user32.mouse_event(0x0002, 0, 0, 0, None)
    user32.mouse_event(0x0004, 0, 0, 0, None)
    tool = wait_window(
        lambda item: 370 <= item["width"] <= 410 and 460 <= item["height"] <= 490,
        "Compact pointer tool owned by the packaged build",
    )
    capture(tool, "pulseclick-exe-pointer-tool.png")
    user32.SetCursorPos(main["rect"].left + 200, main["rect"].top + 600)
    time.sleep(0.2)
    user32.mouse_event(0x0002, 0, 0, 0, None)
    time.sleep(0.12)
    user32.mouse_event(0x0004, 0, 0, 0, None)
    for _ in range(16):
        time.sleep(0.25)
        if not any(item["hwnd"] == tool["hwnd"] for item in windows()):
            break
    assert not any(item["hwnd"] == tool["hwnd"] for item in windows()), \
        "Compact pointer tool did not close after an outside click"
    user32.SetCursorPos(point.x, point.y)
    print("Packaged full-access pointer tool opened and closed correctly")

    user32.PostMessageW(main["hwnd"], 0x0010, 0, 0)
    process.wait(timeout=10)
    print(f"Packaged mini UI passed; closed gracefully with code {process.returncode}")
finally:
    if process.poll() is None:
        # PyInstaller may have a child process; stop only this spawned test tree.
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(process.pid)],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
        process.wait(timeout=5)
