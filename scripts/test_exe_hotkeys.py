"""Verify F8/Esc in the packaged EXE using a safe local text-entry target."""
import ctypes
from ctypes import wintypes
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import tkinter as tk
from PIL import ImageGrab

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pulseclick.native import (
    INPUT, INPUTUNION, KEYBDINPUT, InputController, KEYEVENTF_KEYUP,
    VK_ESCAPE, VK_F8, enable_dpi_awareness,
)

ROOT = Path(__file__).resolve().parent.parent
PROFILE = ROOT / "build" / "exe-hotkeys-profile.json"
PROFILE.write_text(json.dumps({
    "version": 2,
    "settings": {
        "interval_ms": 20,
        "cycles": 1,
        "infinite": True,
        "start_delay_ms": 0,
        "minimize_on_start": False,
        "restore_cursor": False,
        "mini_widget_enabled": False,
        "capture_hotkey": 0x75,
        "start_hotkey": 0x77,
        "stop_hotkey": 0x1B,
        "capture_hotkey_name": "F6",
        "start_hotkey_name": "F8",
        "stop_hotkey_name": "Esc",
    },
    "actions": [{
        "kind": "key", "name": "Безопасная проверка", "key_code": 65,
        "key_name": "A", "repeats": 1, "hold_ms": 0, "enabled": True,
    }],
}, ensure_ascii=False, indent=2), encoding="utf-8")

enable_dpi_awareness()
env = os.environ.copy()
env["PULSECLICK_PROFILE_PATH"] = str(PROFILE)
process = subprocess.Popen([str(ROOT / "dist" / "PulseClick.exe")], cwd=str(ROOT / "dist"), env=env)
user32 = ctypes.WinDLL("user32")
user32.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
user32.FindWindowW.restype = wintypes.HWND
user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
user32.SetForegroundWindow.argtypes = [wintypes.HWND]
user32.SetForegroundWindow.restype = wintypes.BOOL
user32.GetForegroundWindow.argtypes = []
user32.GetForegroundWindow.restype = wintypes.HWND
user32.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
user32.GetAncestor.restype = wintypes.HWND
user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
user32.GetWindowThreadProcessId.restype = wintypes.DWORD
user32.AttachThreadInput.argtypes = [wintypes.DWORD, wintypes.DWORD, wintypes.BOOL]
user32.AttachThreadInput.restype = wintypes.BOOL
kernel32 = ctypes.WinDLL("kernel32")
kernel32.GetCurrentThreadId.argtypes = []
kernel32.GetCurrentThreadId.restype = wintypes.DWORD

target = tk.Tk()
target.title("PulseClick — безопасная проверка клавиш")
target.geometry("520x150+60+60")
target.attributes("-topmost", True)
tk.Label(target, text="Сюда тестовый EXE отправляет обычную клавишу A.\nКлики мыши не выполняются.").pack(pady=(15, 5))
entry = tk.Entry(target, font=("Segoe UI", 14))
entry.pack(fill="x", padx=20, pady=8)


def pump(seconds=0.1):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        target.update()
        time.sleep(0.005)


def external_key(code):
    down = INPUT(type=1, union=INPUTUNION(ki=KEYBDINPUT(code, 0, 0, 0, 0)))
    up = INPUT(type=1, union=INPUTUNION(ki=KEYBDINPUT(code, 0, KEYEVENTF_KEYUP, 0, 0)))
    InputController._send([down])
    time.sleep(0.04)
    InputController._send([up])


def focus_target():
    if window:
        user32.ShowWindow(window, 6)  # Keep the larger main window from taking focus.
    target.lift()
    target.focus_force()
    entry.focus_set()
    pump(0.12)
    target.update_idletasks()
    root_hwnd = user32.GetAncestor(target.winfo_id(), 2)  # GA_ROOT
    foreground = user32.GetForegroundWindow()
    foreground_thread = user32.GetWindowThreadProcessId(foreground, None)
    current_thread = kernel32.GetCurrentThreadId()
    attached = bool(foreground_thread and foreground_thread != current_thread and
                    user32.AttachThreadInput(current_thread, foreground_thread, True))
    try:
        user32.SetForegroundWindow(root_hwnd)
    finally:
        if attached:
            user32.AttachThreadInput(current_thread, foreground_thread, False)
    InputController().click(
        entry.winfo_rootx() + entry.winfo_width() // 2,
        entry.winfo_rooty() + entry.winfo_height() // 2,
        "left", 30, lambda ms: time.sleep(ms / 1000),
    )
    entry.focus_set()
    pump(0.15)
    assert user32.GetForegroundWindow() == root_hwnd, "Safe target is not foreground"
    assert target.focus_get() == entry, "Safe entry did not receive keyboard focus"


def wait_growth(minimum):
    deadline = time.monotonic() + 6
    while len(entry.get()) < minimum and time.monotonic() < deadline:
        pump(0.03)
        if process.poll() is not None:
            raise RuntimeError(f"EXE exited during input test: {process.returncode}")
    assert len(entry.get()) >= minimum, f"Scenario did not type into safe target: {entry.get()!r}"


def assert_stopped():
    pump(0.35)
    count = len(entry.get())
    pump(0.65)
    assert len(entry.get()) == count, f"Input continued after stop: {count} -> {len(entry.get())}"


window = None
try:
    for _ in range(50):
        pump(0.1)
        window = user32.FindWindowW(None, "PulseClick — умный авто-кликер")
        if window:
            break
        if process.poll() is not None:
            raise RuntimeError(f"EXE exited early: {process.returncode}")
    assert window, "Main EXE window not found"
    pump(1.0)

    focus_target()
    external_key(VK_F8)
    wait_growth(6)
    external_key(VK_F8)
    assert_stopped()
    print("Packaged EXE: external F8 starts and stops an infinite scenario: OK")

    focus_target()
    before = len(entry.get())
    external_key(VK_F8)
    wait_growth(before + 6)
    external_key(VK_ESCAPE)
    assert_stopped()
    print("Packaged EXE: repeated F8 restart and external Esc stop: OK")

    user32.PostMessageW(window, 0x0010, 0, 0)
    process.wait(timeout=8)
    assert process.returncode == 0, process.returncode
    print("Packaged EXE closed gracefully after hotkey tests: OK")
finally:
    if process.poll() is None:
        external_key(VK_ESCAPE)
        # PyInstaller one-file has a parent bootloader and a child app process.
        # Clean the whole test tree so a failed test cannot leave a second hook.
        subprocess.run(
            ["taskkill", "/PID", str(process.pid), "/T", "/F"],
            check=False, capture_output=True,
        )
        process.wait(timeout=5)
    target.destroy()
