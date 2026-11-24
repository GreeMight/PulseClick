"""Diagnose cursor refresh across a worker and a Tk foreground window."""
import os
from pathlib import Path
import sys
import threading
import time
import tkinter as tk
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from pulseclick.cursor_service import CursorManager, OCR_NORMAL, OCR_IBEAM
from pulseclick.models import Settings
from pulseclick.native import InputController, enable_dpi_awareness, user32

os.environ["PULSECLICK_PROFILE_PATH"] = str(Path(__file__).resolve().parent.parent / "build" / "cursor-thread-profile.json")
enable_dpi_awareness()
root = tk.Tk()
root.title("Cursor thread test")
root.geometry("500x200+100+100")
entry = tk.Entry(root, font=("Segoe UI", 16))
entry.pack(expand=True, fill="x", padx=30)
entry.focus_set()
manager = CursorManager()
controller = InputController()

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
    pump(0.1)
    print("current", user32.GetCursor(), "normal", user32.LoadCursorW(None, OCR_NORMAL), "beam", user32.LoadCursorW(None, OCR_IBEAM))

try:
    pump(0.3)
    print("BEFORE")
    refresh()
    worker = threading.Thread(target=lambda: print("apply", manager.apply(Settings(cursor_enabled=True, cursor_style="diamond")), manager.last_error))
    worker.start()
    worker.join()
    print("AFTER WORKER", manager._custom)
    refresh()
    user32.SendMessageW(root.winfo_id(), 0x20, root.winfo_id(), 1)
    pump(0.1)
    print("AFTER WM_SETCURSOR", user32.GetCursor())
    user32.SetCursor(user32.LoadCursorW(None, OCR_NORMAL))
    pump(0.1)
    print("AFTER EXPLICIT SETCURSOR", user32.GetCursor())
finally:
    manager.restore()
    root.destroy()
