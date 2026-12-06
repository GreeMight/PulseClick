from __future__ import annotations

import os
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch

import customtkinter as ctk
from PIL import Image

from pulseclick.storage import load_profile


class FishingUITests(unittest.TestCase):
    def setUp(self):
        ctk.set_window_scaling(1.0)
        ctk.set_widget_scaling(1.0)
        self.temp = tempfile.TemporaryDirectory()
        self.old_path = os.environ.get("PULSECLICK_PROFILE_PATH")
        self.profile_path = Path(self.temp.name) / "profile.json"
        os.environ["PULSECLICK_PROFILE_PATH"] = str(self.profile_path)
        from pulseclick.ui import PulseClickApp
        self.app = PulseClickApp()
        self.app.update()

    def tearDown(self):
        time.sleep(0.15)
        self.app.update()
        self.app._on_close()
        if self.old_path is None:
            os.environ.pop("PULSECLICK_PROFILE_PATH", None)
        else:
            os.environ["PULSECLICK_PROFILE_PATH"] = self.old_path
        self.temp.cleanup()

    def test_upload_limit_active_mode_settings_and_profile_persistence(self):
        paths = []
        for index in range(6):
            path = Path(self.temp.name) / f"target-{index}.png"
            Image.new("RGB", (24, 18), (20 + index * 20, 90, 180)).save(path)
            paths.append(str(path))
        with patch("pulseclick.ui.filedialog.askopenfilenames", return_value=paths):
            self.app._add_fishing_targets()
        self.app.update()
        self.assertEqual(len(self.app.fishing_targets), 5)
        self.assertEqual(len(load_profile(self.profile_path).fishing_targets), 5)

        self.app.section_tabs.set(self.app.t("tabs.fishing"))
        self.app._section_changed()
        self.app.fishing_scan_var.set("450")
        self.app.fishing_cooldown_var.set("1200")
        self.app.fishing_hold_var.set("70")
        self.app.fishing_confidence_var.set(91)
        self.app.fishing_confirm_var.set("3")
        self.app._fishing_confirmations_changed()
        self.app.delay_var.set("0")
        with patch.object(self.app.engine, "start_fishing", return_value=True) as start:
            self.app._start_fishing()
        self.assertEqual(self.app.active_mode, "fishing")
        self.assertEqual(self.app.running_mode, "fishing")
        settings = start.call_args.args[1]
        self.assertEqual((settings.fishing_scan_ms, settings.fishing_cooldown_ms, settings.fishing_hold_ms), (450, 1200, 70))
        self.assertEqual(settings.fishing_confidence, 91)
        self.assertEqual(settings.fishing_confirmations, 3)
        self.app._set_running_ui(False)

        self.app._delete_fishing_target(self.app.fishing_targets[0])
        self.app._add_pointer()
        loaded = load_profile(self.profile_path)
        self.assertEqual(len(loaded.fishing_targets), 4)
        self.assertEqual(loaded.actions[-1].kind, "pointer")
        self.assertEqual(loaded.settings.fishing_confirmations, 3)


if __name__ == "__main__":
    unittest.main()
