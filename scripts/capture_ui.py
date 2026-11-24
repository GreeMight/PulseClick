"""Render the real application window for a visual smoke check."""
import os
import sys
from pathlib import Path
import customtkinter as ctk
from PIL import ImageGrab

root_dir = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(root_dir))

from pulseclick.models import Action
from pulseclick.native import enable_dpi_awareness
from pulseclick.ui import PulseClickApp
os.environ["PULSECLICK_PROFILE_PATH"] = str(root_dir / "build" / "visual-check-profile.json")
enable_dpi_awareness()
ctk.set_window_scaling(1.0)
ctk.set_widget_scaling(1.0)
app = PulseClickApp()
app.actions = [
    Action(name="Кнопка подтверждения", x=842, y=516, repeats=3),
    Action(kind="key", name="Отправить форму", key_code=13, key_name="Enter", hold_ms=40),
    Action(name="Следующая карточка", x=1120, y=640, button="right", repeats=2),
    Action(kind="key", name="Вернуться назад", key_code=37, key_name="←"),
]
app._refresh_actions()
app.status_label.configure(text="Готово к запуску. Все действия выполняются последовательно.")


def capture():
    app.update_idletasks()
    app.update()
    print("SCREEN", app.winfo_screenwidth(), app.winfo_screenheight(), "BEFORE", app.winfo_geometry())
    app._center_window()
    app.update()
    print("AFTER", app.winfo_geometry())
    x, y = app.winfo_rootx(), app.winfo_rooty()
    width, height = app.winfo_width(), app.winfo_height()
    print("CAPTURE", x, y, width, height, app.winfo_geometry())
    for child in app.winfo_children():
        print("CHILD", child, child.winfo_y(), child.winfo_height(), child.winfo_ismapped())
    image = ImageGrab.grab(bbox=(x, y, x + width, y + height), all_screens=True)
    image.save(root_dir / "build" / "pulseclick-ui.png")
    app._on_close()


app.after(1800, capture)
app.mainloop()
