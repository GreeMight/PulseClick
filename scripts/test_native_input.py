"""Controlled integration check for real Win32 mouse and keyboard input."""
import sys
import time
from pathlib import Path
import tkinter as tk

root_dir = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(root_dir))
from pulseclick.native import InputController, enable_dpi_awareness, user32

enable_dpi_awareness()
root = tk.Tk()
root.title("PulseClick native input test")
root.geometry("420x240+120+120")
root.attributes("-topmost", True)
clicks = 0


def on_click():
    global clicks
    clicks += 1


button = tk.Button(root, text="Test click", command=on_click, width=24, height=3)
button.pack(pady=25)
entry = tk.Entry(root, font=("Segoe UI", 16))
entry.pack(pady=15)
root.update()
controller = InputController()
original = controller.get_cursor_position()
try:
    root.lift()
    root.focus_force()
    root.update()
    time.sleep(0.3)
    root.update()
    controller.click(
        button.winfo_rootx() + button.winfo_width() // 2,
        button.winfo_rooty() + button.winfo_height() // 2,
        "left", 40, lambda ms: time.sleep(ms / 1000),
    )
    root.update()
    assert clicks == 1, f"Expected one button click, got {clicks}"

    entry.focus_set()
    root.update()
    wait = lambda ms: time.sleep(ms / 1000)
    controller.press_key(ord("A"), 40, wait)
    root.update()
    # The same physical key produces A or Ф depending on the active layout.
    assert len(entry.get()) == 1 and entry.get().isalpha(), f"Unexpected entry text: {entry.get()!r}"

    entry.delete(0, tk.END)
    controller.press_keys([16, ord("A")], "combo", 60, 0, wait)
    root.update()
    assert len(entry.get()) == 1 and entry.get().isupper(), f"Combo failed: {entry.get()!r}"

    entry.delete(0, tk.END)
    controller.press_keys([ord("W"), ord("A")], "sequence", 30, 40, wait)
    root.update()
    assert len(entry.get()) == 2, f"Sequence failed: {entry.get()!r}"

    # Roblox-style movement: W and Shift must both remain down during the hold.
    held_states = []

    def observe_combo(milliseconds):
        held_states.append((
            bool(user32.GetAsyncKeyState(ord("W")) & 0x8000),
            bool(user32.GetAsyncKeyState(16) & 0x8000),
        ))
        time.sleep(milliseconds / 1000)

    controller.press_keys([ord("W"), 16], "combo", 200, 0, observe_combo)
    assert held_states == [(True, True)], f"W+Shift was not held: {held_states!r}"
    assert not user32.GetAsyncKeyState(ord("W")) & 0x8000, "W remained down"
    assert not user32.GetAsyncKeyState(16) & 0x8000, "Shift remained down"
    print(f"Real Win32 click, combo and sequence: OK (text: {entry.get()!r})")
    print("Real W+Shift hold and release: OK")
finally:
    controller.set_cursor_position(*original)
    root.destroy()
