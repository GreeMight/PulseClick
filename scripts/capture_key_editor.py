"""Capture the real multi-key editor through the application's Add keys action."""
import argparse
import os
from pathlib import Path
import sys
import time
from types import SimpleNamespace

import customtkinter as ctk
from PIL import ImageGrab

root_dir = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(root_dir))

from pulseclick.key_editor import KeyActionEditor
from pulseclick.native import enable_dpi_awareness
from pulseclick.ui import PulseClickApp

parser = argparse.ArgumentParser()
parser.add_argument("--language", choices=("ru", "en"), default="ru")
parser.add_argument("--scale", type=float, default=1.0)
args = parser.parse_args()
os.environ["PULSECLICK_PROFILE_PATH"] = str(root_dir / "build" / f"key-editor-{args.language}-profile.json")
enable_dpi_awareness()
ctk.set_window_scaling(args.scale)
ctk.set_widget_scaling(args.scale)
app = PulseClickApp()
if app.settings.language != args.language:
    app._language_selected("English" if args.language == "en" else "Русский")
app.update()


def capture():
    app._add_key()
    editor = next(child for child in app.winfo_children() if isinstance(child, KeyActionEditor))
    editor._listen_for_keys()
    events = [(17, "Control_L"), (16, "Shift_L"), (87, "w")] if args.language == "ru" else [
        (87, "w"), (65, "a"), (83, "s"), (68, "d"),
    ]
    for code, keysym in events:
        editor._capture_key(SimpleNamespace(keycode=code, keysym=keysym))
    if args.language == "en":
        editor.mode_var.set(app.t("keys.sequence"))
        editor._mode_changed()
    editor.name_var.set("Движение и действие" if args.language == "ru" else "Movement sequence")
    editor.hold_var.set("120")
    editor.gap_var.set("80")
    editor.repeats_var.set("4")
    editor.repeat_delay_var.set("500")
    editor._place_and_focus()
    editor.attributes("-topmost", True)
    editor.update()
    time.sleep(0.5)
    app.update_idletasks()
    app.update()
    editor._keep_on_screen()
    editor.update()
    x, y = editor.winfo_rootx(), editor.winfo_rooty()
    width, height = editor.winfo_width(), editor.winfo_height()
    target = root_dir / "build" / f"key-editor-{args.language}-{int(args.scale * 100)}.png"
    ImageGrab.grab(bbox=(x, y, x + width, y + height), all_screens=True).save(target)
    print(
        f"Captured {target.name}: {width}x{height}; screen "
        f"{app.winfo_screenwidth()}x{app.winfo_screenheight()}; bottom={y + height}"
    )
    app._on_close()


app.after(1500, capture)
app.mainloop()
