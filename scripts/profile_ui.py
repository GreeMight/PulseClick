"""Measure synchronous UI work without including intentional event-loop waits."""
from __future__ import annotations

import argparse
from collections import defaultdict
import json
import os
from pathlib import Path
import sys
import time

import customtkinter as ctk
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
BUILD = ROOT / "build"
BUILD.mkdir(exist_ok=True)
PROFILE = BUILD / "ui-performance-profile.json"
IMAGE = BUILD / "ui-performance-mini.png"

from pulseclick.models import Profile, Settings
from pulseclick.native import enable_dpi_awareness
from pulseclick.storage import save_profile


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default="ui-performance-baseline.json")
    args = parser.parse_args()
    PROFILE.unlink(missing_ok=True)
    PROFILE.with_suffix(".bak").unlink(missing_ok=True)
    image = Image.new("RGBA", (1400, 1000), "#18263B")
    draw = ImageDraw.Draw(image)
    for index in range(20):
        draw.ellipse((index * 55, 100, index * 55 + 500, 900), outline="#67E8F9", width=8)
    image.save(IMAGE)
    save_profile(Profile(settings=Settings(
        ui_mode="modern", mini_widget_enabled=True,
        mini_animation="flow", mini_size=84, mini_image_path=str(IMAGE),
    )), PROFILE)
    os.environ["PULSECLICK_PROFILE_PATH"] = str(PROFILE)
    enable_dpi_awareness()
    ctk.set_window_scaling(1.0)
    ctk.set_widget_scaling(1.0)
    from pulseclick.surfaces import SurfaceCompositor
    from pulseclick.ui import PulseClickApp

    app = PulseClickApp()
    app.geometry("1200x820+30+30")
    measurements = defaultdict(list)

    def instrument(owner, name, label):
        original = getattr(owner, name)
        def measured(*call_args, **kwargs):
            started = time.perf_counter()
            try:
                return original(*call_args, **kwargs)
            finally:
                measurements[label].append((time.perf_counter() - started) * 1000)
        setattr(owner, name, measured)

    def pump(seconds=0.48):
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            app.update()
            time.sleep(0.004)

    pump(0.8)
    instrument(app, "_section_changed", "section_changed")
    instrument(app, "_set_running_ui", "set_running_ui")
    instrument(app, "_apply_dynamic_theme", "apply_dynamic_theme")
    instrument(app, "_appearance_changed", "appearance_changed")
    instrument(app, "_refresh_background_surfaces", "refresh_background_surfaces")
    instrument(app, "_sync_tk_cursor", "sync_tk_cursor")
    instrument(app, "_autosave", "autosave")
    instrument(app.mini_widget, "set_running", "mini_set_running")
    instrument(app.mini_widget, "apply_appearance", "mini_apply_appearance")
    instrument(app.mini_widget, "_prepare_animation_frames", "prepare_animation_frames")
    instrument(app.mini_widget, "_build_remaining_animation_frames", "build_remaining_animation_frame")
    instrument(SurfaceCompositor, "refresh", "surface_compositor_refresh")

    scenarios = {}
    sections = ("settings", "customization", "fishing", "battle", "profile", "settings")
    for section in sections:
        measurements.clear()
        started = time.perf_counter()
        app._select_modern_section(section)
        synchronous_ms = (time.perf_counter() - started) * 1000
        pump()
        scenarios[f"tab:{section}"] = snapshot(measurements, synchronous_ms)

    for kind, first, second in (
        ("animation", "pulse", "rainbow"),
        ("color", "#67E8F9", "#FB7185"),
        ("widget", "orbit", "capsule"),
        ("cursor", "crosshair", "diamond"),
    ):
        measurements.clear()
        if kind == "animation":
            app.mini_animation_var.set(app.option_label("mini_animation", first))
        elif kind == "color":
            app.mini_accent_var.set(app.option_label("color", first))
        elif kind == "widget":
            app.mini_style_var.set(app.option_label("mini_style", first))
        else:
            app.cursor_enabled_var.set(True)
            app.cursor_style_var.set(app.option_label("cursor_style", first))
        started = time.perf_counter()
        app._appearance_changed()
        synchronous_ms = (time.perf_counter() - started) * 1000
        pump(0.12)
        scenarios[f"change:{kind}:1"] = snapshot(measurements, synchronous_ms)
        measurements.clear()
        if kind == "animation":
            app.mini_animation_var.set(app.option_label("mini_animation", second))
        elif kind == "color":
            app.mini_accent_var.set(app.option_label("color", second))
        elif kind == "widget":
            app.mini_style_var.set(app.option_label("mini_style", second))
        else:
            app.cursor_style_var.set(app.option_label("cursor_style", second))
        started = time.perf_counter()
        app._appearance_changed()
        synchronous_ms = (time.perf_counter() - started) * 1000
        pump(0.12)
        scenarios[f"change:{kind}:2"] = snapshot(measurements, synchronous_ms)

    report = {
        "python": sys.version,
        "window": [app.winfo_width(), app.winfo_height()],
        "image": [image.width, image.height],
        "scenarios": scenarios,
    }
    destination = BUILD / args.output
    destination.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    print(f"Saved {destination}")
    app._on_close()


def snapshot(measurements, synchronous_ms):
    calls = {}
    for label, values in measurements.items():
        calls[label] = {
            "count": len(values),
            "total_ms": round(sum(values), 3),
            "max_ms": round(max(values), 3),
            "values_ms": [round(value, 3) for value in values],
        }
    return {"synchronous_ms": round(synchronous_ms, 3), "calls": calls}


if __name__ == "__main__":
    main()
