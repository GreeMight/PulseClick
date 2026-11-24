import os
from pathlib import Path
import sys
import time
import ctypes
from ctypes import wintypes
import customtkinter as ctk

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from pulseclick.native import enable_dpi_awareness
from pulseclick.ui import PulseClickApp

os.environ["PULSECLICK_PROFILE_PATH"] = str(ROOT / "build" / "inspect-mini-profile.json")
enable_dpi_awareness()
ctk.set_window_scaling(1.0)
ctk.set_widget_scaling(1.0)
app = PulseClickApp()
app._set_mini_enabled(True)
app.update()
app.mini_widget.toggle_panel()
for _ in range(30):
    app.update()
    time.sleep(0.02)
panel = app.mini_widget.panel
print("PANEL", panel.winfo_geometry(), "width", panel.winfo_width(), "req", panel.winfo_reqwidth())
for child in panel.winfo_children():
    print("CHILD", child, child.winfo_geometry(), "req", child.winfo_reqwidth(), child.winfo_reqheight())
    for grandchild in child.winfo_children():
        print("  ITEM", grandchild, grandchild.winfo_geometry(), "req", grandchild.winfo_reqwidth(), grandchild.winfo_reqheight())
app._on_close()
