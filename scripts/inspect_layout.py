import os
import sys
from pathlib import Path

root_dir = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(root_dir))
os.environ["PULSECLICK_PROFILE_PATH"] = str(root_dir / "build" / "layout-check-profile.json")

from pulseclick.ui import PulseClickApp

app = PulseClickApp()
app.update_idletasks()


def walk(widget, depth=0):
    if depth <= 3:
        print("  " * depth, widget.__class__.__name__, "h=", widget.winfo_height(), "req=", widget.winfo_reqheight(), "y=", widget.winfo_y())
    if depth < 2:
        for child in widget.winfo_children():
            walk(child, depth + 1)


def report():
    app.update()
    walk(app)
    print("ROOT", app.winfo_geometry(), "req", app.winfo_reqwidth(), app.winfo_reqheight())
    for child in app.winfo_children():
        print("ROOT CHILD", child, "mapped", child.winfo_ismapped(), "y", child.winfo_y(), "h", child.winfo_height())
    app._on_close()


app.after(1000, report)
app.mainloop()
