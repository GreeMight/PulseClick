"""Verify the actual desktop shortcut launches the real application window."""
import ctypes
from ctypes import wintypes
import hashlib
import os
from pathlib import Path
import time

try:
    ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
except (AttributeError, OSError):
    pass

from PIL import ImageGrab

root = Path(__file__).resolve().parent.parent
desktop = Path.home() / "Desktop"
exe = desktop / "PulseClick.exe"
shortcut = desktop / "PulseClick.lnk"
image = desktop / "PulseClick.png"
assert exe.is_file(), exe
assert image.is_file(), image
launcher = shortcut if shortcut.is_file() else exe
assert hashlib.sha256(exe.read_bytes()).hexdigest() == hashlib.sha256((root / "dist" / "PulseClick.exe").read_bytes()).hexdigest()

user32 = ctypes.WinDLL("user32")
user32.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
user32.FindWindowW.restype = wintypes.HWND
user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.c_void_p]
user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]

os.startfile(str(launcher))
window = None
for _ in range(40):
    time.sleep(0.5)
    window = user32.FindWindowW(None, "PulseClick — умный авто-кликер")
    if window:
        break
if not window:
    raise RuntimeError("Desktop launcher did not open the PulseClick window")

user32.ShowWindow(window, 9)
user32.SetForegroundWindow(window)
user32.SetWindowPos(window, -1, 0, 0, 0, 0, 0x0003)
time.sleep(4.0)


class RECT(ctypes.Structure):
    _fields_ = [("left", wintypes.LONG), ("top", wintypes.LONG),
                ("right", wintypes.LONG), ("bottom", wintypes.LONG)]


rect = RECT()
if not user32.GetWindowRect(window, ctypes.byref(rect)):
    raise RuntimeError("Could not read the desktop app window")
shot = ImageGrab.grab(bbox=(rect.left, rect.top, rect.right, rect.bottom), all_screens=True)
shot.save(root / "build" / "pulseclick-desktop.png")
user32.SetWindowPos(window, -2, 0, 0, 0, 0, 0x0003)
print(f"Desktop launcher opened PulseClick successfully: {rect.right - rect.left}x{rect.bottom - rect.top}")
user32.PostMessageW(window, 0x0010, 0, 0)
time.sleep(2)
if user32.FindWindowW(None, "PulseClick — умный авто-кликер"):
    raise RuntimeError("The verification window did not close")
print("Verification window closed; no app was left running")
