"""Measure repeatable UI work before and after rendering optimizations."""
import json
import os
from pathlib import Path
import statistics
import sys
import time

import customtkinter as ctk

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
BUILD = ROOT / "build"
os.environ["PULSECLICK_PROFILE_PATH"] = str(BUILD / "benchmark-profile.json")
Path(os.environ["PULSECLICK_PROFILE_PATH"]).unlink(missing_ok=True)

from pulseclick.native import enable_dpi_awareness
from pulseclick.ui import PulseClickApp


def timed(call, count):
    samples = []
    for index in range(count):
        started = time.perf_counter()
        call(index)
        samples.append((time.perf_counter() - started) * 1000)
    return {
        "median_ms": round(statistics.median(samples), 3),
        "mean_ms": round(statistics.mean(samples), 3),
        "max_ms": round(max(samples), 3),
        "samples": count,
    }


enable_dpi_awareness()
ctk.set_window_scaling(1.0)
ctk.set_widget_scaling(1.0)
app = PulseClickApp()
try:
    app.geometry("1200x820+40+20")
    for _ in range(30):
        app.update()
        time.sleep(0.005)
    app.update_idletasks()
    app.mini_widget.show()
    app.update()
    result = {
        "background_repeated": timed(lambda _i: app._refresh_background_surfaces(), 12),
        "opacity_updates": timed(lambda i: app._window_opacity_changed(35 + i % 50), 12),
        "mini_animation": timed(lambda _i: app.mini_widget._animate(), 24),
    }
    output = BUILD / "ui-benchmark.json"
    output.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))
finally:
    app._on_close()
