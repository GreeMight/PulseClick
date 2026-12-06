"""Capture the auto-battle tab without coordinate-based mouse automation."""
import os
from pathlib import Path
import sys
import tempfile
import time

from PIL import ImageGrab

root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(root))
with tempfile.TemporaryDirectory(dir=root / "build") as directory:
    os.environ["PULSECLICK_PROFILE_PATH"] = str(Path(directory) / "profile.json")
    from pulseclick.ui import PulseClickApp

    app = PulseClickApp()
    try:
        app.update()
        time.sleep(0.4)
        app.section_tabs.set(app.t("tabs.battle"))
        app._section_changed()
        app.update()
        time.sleep(0.6)
        app.update()
        assert app.active_mode == "battle"
        assert app.battle_start_button.winfo_exists()
        x, y = app.winfo_rootx(), app.winfo_rooty()
        width, height = app.winfo_width(), app.winfo_height()
        image = ImageGrab.grab(
            bbox=(x, y, x + width, y + height), all_screens=True,
        )
        target = root / "build" / "pulseclick-battle-ui.png"
        image.save(target)
        print(f"Captured {target.name}: {width}x{height}; active mode: {app.active_mode}")
    finally:
        app._on_close()
