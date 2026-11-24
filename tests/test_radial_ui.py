from __future__ import annotations

import os
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch

import customtkinter as ctk

from pulseclick.mini_styles import mini_dimensions
from pulseclick.storage import load_profile


class RadialMiniUITests(unittest.TestCase):
    def setUp(self):
        ctk.set_window_scaling(1.0)
        ctk.set_widget_scaling(1.0)
        self.temp = tempfile.TemporaryDirectory()
        self.old_path = os.environ.get("PULSECLICK_PROFILE_PATH")
        os.environ["PULSECLICK_PROFILE_PATH"] = str(Path(self.temp.name) / "profile.json")
        from pulseclick.ui import PulseClickApp
        self.app = PulseClickApp()
        self.app.update()

    def tearDown(self):
        time.sleep(0.1)
        self.app.update()
        self.app._on_close()
        if self.old_path is None:
            os.environ.pop("PULSECLICK_PROFILE_PATH", None)
        else:
            os.environ["PULSECLICK_PROFILE_PATH"] = self.old_path
        self.temp.cleanup()

    def test_live_style_and_interface_selection_is_persistent(self):
        self.app._set_mini_enabled(True)
        self.app.mini_style_var.set(self.app.option_label("mini_style", "capsule"))
        self.app.mini_interface_var.set(self.app.option_label("mini_interface", "radial"))
        self.app._appearance_changed()
        self.app.update()
        expected_width, expected_height = mini_dimensions(58, "capsule")
        self.assertEqual(self.app.settings.mini_style, "capsule")
        self.assertEqual(self.app.settings.mini_interface, "radial")
        self.assertEqual(self.app.mini_widget._icon_image.width(), expected_width)
        self.assertEqual(self.app.mini_widget._icon_image.height(), expected_height)
        saved = load_profile(Path(os.environ["PULSECLICK_PROFILE_PATH"]))
        self.assertEqual(saved.settings.mini_style, "capsule")
        self.assertEqual(saved.settings.mini_interface, "radial")

        self.app.mini_widget.toggle_panel()
        time.sleep(0.1)
        self.app.update()
        self.assertIsNotNone(self.app.mini_widget.radial_panel)
        self.assertTrue(self.app.mini_widget.radial_panel.panel.winfo_viewable())
        self.assertFalse(self.app.mini_widget.panel.winfo_viewable())
        self.app.mini_widget.radial_panel.open_main_section("fishing")
        self.app.update()
        self.assertEqual(self.app.active_mode, "fishing")
        self.assertFalse(self.app.mini_widget.radial_panel.panel.winfo_viewable())

    def test_radial_actions_call_real_capture_and_run_commands(self):
        self.app.settings.mini_interface = "radial"
        self.app._set_mini_enabled(True)
        self.app.mini_widget.toggle_panel()
        radial = self.app.mini_widget.radial_panel
        with patch.object(self.app, "_start_capture") as capture:
            radial.activate("capture")
            capture.assert_called_once_with()
        with patch.object(self.app, "_mini_toggle_run") as run:
            radial.activate("run")
            run.assert_called_once_with()

    def test_compact_panel_remains_available(self):
        self.app.settings.mini_interface = "classic"
        self.app._set_mini_enabled(True)
        self.app.mini_widget.toggle_panel()
        time.sleep(0.1)
        self.app.update()
        self.assertTrue(self.app.mini_widget.panel.winfo_viewable())
        self.assertIsNone(self.app.mini_widget.radial_panel)


if __name__ == "__main__":
    unittest.main()
