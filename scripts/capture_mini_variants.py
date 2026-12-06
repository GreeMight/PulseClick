"""Capture the real mini widgets, radial menus and settings for visual QA."""
from __future__ import annotations

import os
from pathlib import Path
import sys
import time

import customtkinter as ctk
from PIL import Image, ImageDraw, ImageFont, ImageGrab

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
BUILD = ROOT / "build"
BUILD.mkdir(exist_ok=True)
PROFILE = BUILD / "mini-variants-visual-profile.json"
PROFILE.unlink(missing_ok=True)
os.environ["PULSECLICK_PROFILE_PATH"] = str(PROFILE)

from pulseclick.mini_styles import MINI_STYLES
from pulseclick.native import enable_dpi_awareness
from pulseclick.ui import PulseClickApp

enable_dpi_awareness()
ctk.set_window_scaling(1.0)
ctk.set_widget_scaling(1.0)
app = PulseClickApp()
app.withdraw()
backdrop = ctk.CTkToplevel(app)
backdrop._deactivate_windows_window_header_manipulation = True
backdrop.overrideredirect(True)
backdrop.attributes("-topmost", True)
backdrop.configure(fg_color="#F8FAFC")
backdrop.geometry("1000x800+40+40")


def pump(seconds: float = 0.3) -> None:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        app.update()
        time.sleep(0.008)


def grab(window, name: str) -> Image.Image:
    window.lift()
    pump()
    x, y = window.winfo_rootx(), window.winfo_rooty()
    width, height = window.winfo_width(), window.winfo_height()
    assert window.winfo_viewable(), name
    assert width > 10 and height > 10, (name, width, height)
    image = ImageGrab.grab(bbox=(x, y, x + width, y + height), all_screens=True).convert("RGB")
    image.save(BUILD / name)
    return image


def label_font(size: int):
    try:
        return ImageFont.truetype("segoeuib.ttf", size)
    except OSError:
        return ImageFont.load_default()


try:
    app.settings.mini_widget_enabled = True
    app.settings.mini_style = "badge"
    app.settings.mini_size = 72
    app.settings.mini_animation = "none"
    app.settings.mini_accent = "#8B5CF6"
    app.settings.mini_image_path = ""
    app._set_mini_enabled(True)
    backdrop.deiconify()
    pump(0.5)

    # The original icon remains available alongside every wide variant.
    app.mini_widget.badge.geometry("+145+118")
    classic = grab(app.mini_widget.badge, "mini-classic-live.png")
    shots = []
    for style in MINI_STYLES:
        app.settings.mini_style = style
        app.mini_widget.apply_appearance()
        app.mini_widget.badge.geometry("+120+102")
        shot = grab(app.mini_widget.badge, f"mini-{style}-live.png")
        # Verify transparent outer pixels against the known desktop backdrop.
        for point in ((0, 0), (shot.width - 1, 0), (0, shot.height - 1), (shot.width - 1, shot.height - 1)):
            red, green, blue = shot.getpixel(point)
            assert min(red, green, blue) > 225, (style, point, shot.getpixel(point))
        shots.append((style, shot))
        print(f"{style}: live transparency OK")

    sheet = Image.new("RGB", (760, 55 + ((len(shots) + 1) // 2) * 145), "#0B1020")
    draw = ImageDraw.Draw(sheet)
    for index, (style, shot) in enumerate(shots):
        column, row = index % 2, index // 2
        x, y = 25 + column * 370, 42 + row * 145
        draw.text((x, y - 28), style.upper(), fill="#E9E4F5", font=label_font(17))
        sheet.paste(shot, (x, y))
    sheet.save(BUILD / "mini-variants-live.png")

    source = Image.new("RGB", (480, 160), "#EF4444")
    source_draw = ImageDraw.Draw(source)
    source_draw.rectangle((160, 0, 319, 159), fill="#06B6D4")
    source_draw.ellipse((195, 35, 284, 124), fill="#FDE047")
    source_path = BUILD / "mini-variant-custom-source.png"
    source.save(source_path)
    app.settings.mini_style = "capsule"
    app.settings.mini_image_path = str(source_path)
    app.mini_widget.apply_appearance()
    app.mini_widget.badge.geometry("+120+102")
    grab(app.mini_widget.badge, "mini-custom-image-live.png")
    app.settings.mini_image_path = ""

    app.settings.mini_style = "nova"
    frame_shots = []
    for frame in ("solid", "double", "corners", "dash"):
        app.settings.mini_frame = frame
        app.mini_widget.apply_appearance()
        shot = grab(app.mini_widget.badge, f"mini-frame-{frame}-live.png")
        frame_shots.append((frame, shot))
    app.settings.mini_frame = "solid"

    animation_shots = []
    for effect in ("none", "pulse", "glow", "flow", "chase", "rainbow", "breathe", "spark", "wave"):
        app.settings.mini_animation = effect
        app.mini_widget.apply_appearance()
        pump(0.28)
        shot = grab(app.mini_widget.badge, f"mini-animation-{effect}-live.png")
        animation_shots.append((effect, shot))
    app.settings.mini_animation = "none"

    for name, entries in (("mini-frames-live.png", frame_shots), ("mini-animations-live.png", animation_shots)):
        rows = (len(entries) + 1) // 2
        sheet = Image.new("RGB", (760, 55 + rows * 145), "#F8FAFC")
        draw = ImageDraw.Draw(sheet)
        for index, (label, shot) in enumerate(entries):
            column, row = index % 2, index // 2
            x, y = 25 + column * 370, 42 + row * 145
            draw.text((x, y - 28), label.upper(), fill="#3F3155", font=label_font(17))
            sheet.paste(shot, (x, y))
        sheet.save(BUILD / name)
    print("All frame styles and animation modes captured live")

    app.settings.mini_interface = "classic"
    app.mini_widget.toggle_panel()
    grab(app.mini_widget.panel, "mini-compact-panel-live.png")
    app.mini_widget.close_panel()

    app.settings.mini_interface = "radial"
    app.mini_widget.badge.geometry("+1280+100")
    app.mini_widget.toggle_panel()
    radial = app.mini_widget.radial_panel
    grab(radial.panel, "mini-radial-ru-live.png")
    radial._wheel(type("WheelEvent", (), {"delta": -120})())
    pump(0.35)
    grab(radial.panel, "mini-radial-arrow-live.png")
    radial._escape()
    for section, expected_tab in (
        ("profile", "tabs.profile"),
        ("settings", "tabs.settings"),
        ("appearance", "tabs.customization"),
        ("fishing", "tabs.fishing"),
    ):
        radial.open_main_section(section)
        pump(0.18)
        assert app.section_tabs.get() == app.t(expected_tab), section
        assert not radial.panel.winfo_viewable(), section
    print("radial: all four section destinations OK")

    app.withdraw()
    app.settings.mini_full_access = True
    app.mini_full_access_var.set(True)
    backdrop.geometry("1000x900+0+0")
    app.mini_widget.badge.geometry("+430+330")
    tool_shots = []
    for kind in ("capture", "pointer", "keys", "fishing"):
        app.mini_widget.open_tool(kind)
        tool = app.mini_widget.tool_panel
        if kind == "keys":
            tool.key_codes = [17, 65, 66]
            tool.key_names = ["Left Ctrl", "A", "B"]
            tool.mode_var.set(app.t("keys.sequence"))
            tool.key_button.configure(text=tool._keys_text())
        shot = grab(tool.window, f"mini-tool-{kind}-live.png")
        for point in ((0, 0), (shot.width - 1, 0), (0, shot.height - 1), (shot.width - 1, shot.height - 1)):
            red, green, blue = shot.getpixel(point)
            assert min(red, green, blue) > 225, (kind, point, shot.getpixel(point))
        tool_shots.append((kind, shot))
        app.mini_widget.close_panel()
    tools_sheet = Image.new("RGB", (840, 1500), "#F8FAFC")
    tools_draw = ImageDraw.Draw(tools_sheet)
    for index, (kind, shot) in enumerate(tool_shots):
        column, row = index % 2, index // 2
        x, y = 10 + column * 420, 35 + row * 730
        tools_draw.text((x + 8, y - 26), kind.upper(), fill="#3F3155", font=label_font(17))
        tools_sheet.paste(shot, (x, y))
    tools_sheet.save(BUILD / "mini-compact-tools-live.png")
    print("Four compact full-access tools captured with transparent corners")

    app._set_mini_enabled(False)
    backdrop.withdraw()
    app.deiconify()
    app.geometry("1200x820+60+40")
    app.section_tabs.set(app.t("tabs.settings"))
    app._section_changed()
    pump(0.55)
    grab(app, "settings-mini-interface-ru.png")
    app.section_tabs.set(app.t("tabs.customization"))
    app._section_changed()
    pump(0.55)
    grab(app, "customization-mini-style-ru.png")

    app.language_var.set("English")
    app._language_selected("English")
    pump(0.5)
    app.section_tabs.set(app.t("tabs.settings"))
    app._section_changed()
    pump(0.55)
    grab(app, "settings-mini-interface-en.png")

    app.withdraw()
    app.settings.mini_widget_enabled = True
    app.settings.mini_style = "halo"
    app.settings.mini_size = 72
    app.settings.mini_interface = "radial"
    app.settings.mini_animation = "none"
    app.settings.mini_x, app.settings.mini_y = 1280, 100
    app._set_mini_enabled(True)
    app.mini_widget.show()
    app.mini_widget.toggle_panel()
    pump(0.25)
    grab(app.mini_widget.radial_panel.panel, "mini-radial-en-live.png")
    print("Russian and English settings and radial menus captured")
finally:
    try:
        backdrop.destroy()
    except Exception:
        pass
    app._on_close()
