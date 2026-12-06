from __future__ import annotations

import os
from pathlib import Path
import tempfile
import time
import unittest

import customtkinter as ctk

from pulseclick.models import Profile, Settings
from pulseclick.storage import load_profile, save_profile
from pulseclick.text_style import (
    DEFAULT_FONT_COLOR, DEFAULT_FONT_FAMILY, FONT_FAMILIES,
    hex_to_rgb, normalize_font_color, normalize_font_family, rgb_to_hex,
)


class TextStyleTests(unittest.TestCase):
    def test_rgb_hex_conversion_and_clamping(self):
        self.assertEqual(hex_to_rgb("#12aBcF"), (18, 171, 207))
        self.assertEqual(rgb_to_hex(18, 171, 207), "#12ABCF")
        self.assertEqual(rgb_to_hex(-10, 128.4, 999), "#0080FF")
        self.assertEqual(normalize_font_color(" #a1b2c3 "), "#A1B2C3")
        self.assertEqual(normalize_font_color("red"), DEFAULT_FONT_COLOR)
        self.assertEqual(normalize_font_color("#12345"), DEFAULT_FONT_COLOR)

    def test_font_family_validation_and_profile_round_trip(self):
        self.assertEqual(normalize_font_family("tImEs NeW rOmAn"), "Times New Roman")
        self.assertEqual(normalize_font_family("Missing font"), DEFAULT_FONT_FAMILY)
        self.assertIn("Consolas", FONT_FAMILIES)
        settings = Settings.from_dict({"font_family": "Unknown", "font_color": "invalid"})
        self.assertEqual(settings.font_family, DEFAULT_FONT_FAMILY)
        self.assertEqual(settings.font_color, DEFAULT_FONT_COLOR)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "profile.json"
            save_profile(Profile(settings=Settings(
                font_family="Georgia", font_color="#12ABCF",
            )), path)
            loaded = load_profile(path)
            self.assertEqual(loaded.settings.font_family, "Georgia")
            self.assertEqual(loaded.settings.font_color, "#12ABCF")


class TypographyUITests(unittest.TestCase):
    def setUp(self):
        ctk.set_window_scaling(1.0)
        ctk.set_widget_scaling(1.0)
        self.temp = tempfile.TemporaryDirectory()
        self.old_path = os.environ.get("PULSECLICK_PROFILE_PATH")
        self.profile_path = Path(self.temp.name) / "profile.json"
        os.environ["PULSECLICK_PROFILE_PATH"] = str(self.profile_path)
        save_profile(Profile(settings=Settings(ui_mode="modern")), self.profile_path)
        from pulseclick.ui import PulseClickApp
        self.app = PulseClickApp()
        self.pump(0.2)

    def pump(self, seconds=0.12):
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            self.app.update()
            time.sleep(0.004)

    def tearDown(self):
        dialog = getattr(self.app, "_font_color_dialog", None)
        if dialog is not None and dialog.winfo_exists():
            dialog._close()
        self.pump(0.05)
        self.app._on_close()
        ctk.set_widget_scaling(1.0)
        ctk.set_window_scaling(1.0)
        if self.old_path is None:
            os.environ.pop("PULSECLICK_PROFILE_PATH", None)
        else:
            os.environ["PULSECLICK_PROFILE_PATH"] = self.old_path
        self.temp.cleanup()

    def test_family_change_preserves_point_size_weight_and_widget_scaling(self):
        button = self.app.start_button
        font = button.cget("font")
        original_size = font.cget("size")
        original_weight = font.cget("weight")
        ctk.set_widget_scaling(1.5)
        self.pump()
        scaled_font = button._apply_font_scaling(font)
        scaled_size = scaled_font[1]

        self.app._font_family_selected("Times New Roman")
        self.pump()

        self.assertIs(button.cget("font"), font)
        self.assertEqual(font.cget("family"), "Times New Roman")
        self.assertEqual(font.cget("size"), original_size)
        self.assertEqual(font.cget("weight"), original_weight)
        self.assertEqual(button._apply_font_scaling(font)[1], scaled_size)
        self.assertEqual(self.app.font_color_preview_label.cget("font").cget("family"), "Times New Roman")

    def test_custom_color_covers_text_and_reset_restores_theme_roles(self):
        muted_before = self.app.summary_label.cget("text_color")
        self.app._font_color_selected("#12ABCF")
        self.pump()
        for widget in (
            self.app.summary_label, self.app.start_button,
            self.app.modern_nav_buttons["profile"], self.app.status_label,
        ):
            self.assertEqual(widget.cget("text_color"), "#12ABCF")
        self.assertEqual(
            self.app.summary_label._canvas.itemcget(self.app.summary_label._surface_text_id, "fill"),
            "#12ABCF",
        )
        self.app.toast("Custom color")
        self.assertEqual(self.app.status_label.cget("text_color"), "#12ABCF")
        self.app._clear_toast()
        self.assertEqual(self.app.status_label.cget("text_color"), "#12ABCF")
        self.app._set_running_ui(True)
        self.assertEqual(self.app.status_badge.cget("text_color"), "#12ABCF")
        self.app._set_running_ui(False)
        self.app._flush_autosave()
        self.assertEqual(load_profile(self.profile_path).settings.font_color, "#12ABCF")

        self.app._font_color_selected(DEFAULT_FONT_COLOR)
        self.pump()
        self.assertEqual(self.app.summary_label.cget("text_color"), muted_before)

    def test_rgb_dialog_entries_sliders_hex_and_apply(self):
        self.app._open_font_color_dialog()
        dialog = self.app._font_color_dialog
        dialog._set_color("#123ABC")
        self.assertEqual(hex_to_rgb(dialog.color), (18, 58, 188))
        self.assertEqual(tuple(dialog.channel_vars[name].get() for name in ("R", "G", "B")), (18, 58, 188))
        self.assertEqual(dialog.preview_aa.cget("text_color"), "#123ABC")

        dialog.entry_vars["R"].set("255")
        dialog._entry_changed("R")
        self.assertEqual(dialog.color, "#FF3ABC")
        dialog._slider_changed("G", 128)
        self.assertEqual(dialog.color, "#FF80BC")
        dialog.hex_var.set("broken")
        self.assertEqual(dialog.color, "#FF80BC")
        self.assertTrue(dialog.error_label.cget("text"))
        dialog.hex_var.set("#010203")
        self.assertEqual(dialog.color, "#010203")
        self.assertFalse(dialog.error_label.cget("text"))

        self.app._font_family_selected("Georgia")
        self.assertEqual(dialog.preview_aa.cget("font").cget("family"), "Georgia")
        dialog._apply()
        self.pump()
        self.assertFalse(dialog.winfo_exists())
        self.assertEqual(self.app.settings.font_color, "#010203")
        self.assertEqual(self.app.settings.font_family, "Georgia")


if __name__ == "__main__":
    unittest.main()
