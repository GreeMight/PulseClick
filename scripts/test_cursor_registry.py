"""Test a reversible Windows cursor-scheme refresh in a real Tk window."""
import ctypes
from ctypes import wintypes
import os
from pathlib import Path
import sys
import time
import tkinter as tk
import winreg

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from pulseclick.cursor_service import cursor_file
from pulseclick.models import Settings
from pulseclick.native import InputController, enable_dpi_awareness, user32

os.environ["PULSECLICK_PROFILE_PATH"] = str(ROOT / "build" / "cursor-registry-profile.json")
enable_dpi_awareness()
root = tk.Tk()
root.title("Cursor registry test")
root.geometry("500x200+100+100")
entry = tk.Entry(root, font=("Segoe UI", 16))
entry.pack(expand=True, fill="x", padx=30)
entry.focus_set()
controller = InputController()
path = cursor_file(Settings(cursor_style="diamond", cursor_color="#67E8F9", cursor_size=40))
key_path = r"Control Panel\Cursors"
names = ("Arrow", "Hand", "IBeam", "Cross", "Wait", "UpArrow", "SizeNWSE", "SizeNESW", "SizeWE", "SizeNS", "SizeAll", "No", "AppStarting")
backup = {}
SPI_SETCURSORS = 0x57
SPIF_SENDCHANGE = 0x02
user32.SendMessageTimeoutW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPCWSTR, wintypes.UINT, wintypes.UINT, ctypes.POINTER(ctypes.c_size_t)]
user32.SendMessageTimeoutW.restype = ctypes.c_size_t

def reload_cursors():
    ok = user32.SystemParametersInfoW(SPI_SETCURSORS, 0, None, SPIF_SENDCHANGE)
    result = ctypes.c_size_t()
    user32.SendMessageTimeoutW(0xFFFF, 0x1A, SPI_SETCURSORS, "WindowMetrics", 2, 1000, ctypes.byref(result))
    print("reload", ok)

def pump(seconds):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        root.update()
        time.sleep(0.005)

def refresh():
    x, y = controller.get_cursor_position()
    controller.set_cursor_position(x + 100, y + 70)
    pump(0.1)
    controller.set_cursor_position(x, y)
    pump(0.15)
    print("current", user32.GetCursor())

try:
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_READ | winreg.KEY_SET_VALUE) as key:
        for name in names:
            try:
                backup[name] = winreg.QueryValueEx(key, name)
            except FileNotFoundError:
                backup[name] = None
        pump(0.3)
        print("BEFORE")
        refresh()
        for name in names:
            winreg.SetValueEx(key, name, 0, winreg.REG_SZ, str(path))
        reload_cursors()
        print("AFTER REGISTRY")
        refresh()
finally:
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_SET_VALUE) as key:
        for name, saved in backup.items():
            if saved is None:
                try:
                    winreg.DeleteValue(key, name)
                except FileNotFoundError:
                    pass
            else:
                value, kind = saved
                winreg.SetValueEx(key, name, 0, kind, value)
    reload_cursors()
    print("RESTORED")
    refresh()
    root.destroy()
