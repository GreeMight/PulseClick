from __future__ import annotations

import os
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch

import customtkinter as ctk
from PIL import Image

from pulseclick.models import Action
from pulseclick.storage import load_profile


class BattleUITests(unittest.TestCase):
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

    def test_templates_validation_start_and_profile_persistence(self):
        self.app.actions.append(Action(kind="key", key_code=87, key_name="W"))
        self.app.delay_var.set("0")
        self.app.section_tabs.set(self.app.t("tabs.battle"))
        self.app._section_changed()
        with patch.object(self.app.engine, "start_battle", return_value=True) as start:
            self.app._start_battle()
            start.assert_not_called()

        paths = []
        for name, color in (("battle.png", (240, 80, 80)), ("auto.png", (80, 180, 240))):
            path = Path(self.temp.name) / name
            Image.new("RGB", (32, 20), color).save(path)
            paths.append(str(path))
        with patch("pulseclick.battle_ui.filedialog.askopenfilename", side_effect=paths):
            self.app._choose_battle_image("indicator")
            self.app._choose_battle_image("auto")
        self.app.battle_confidence_var.set(91)
        self.app.battle_scan_var.set("475")
        self.app.battle_end_misses_var.set("5")
        self.app.battle_start_delay_var.set("650")
        self.app.battle_post_delay_var.set("1200")
        with patch.object(self.app.engine, "start_battle", return_value=True) as start:
            self.app._start_battle()
        self.assertEqual(self.app.active_mode, "battle")
        self.assertEqual(self.app.running_mode, "battle")
        config = start.call_args.args[1]
        self.assertEqual(config.confidence, 91)
        self.assertEqual(config.scan_ms, 475)
        self.assertEqual(config.end_misses, 5)
        self.assertEqual(config.battle_start_delay_ms, 650)
        self.assertEqual(config.post_battle_delay_ms, 1200)
        self.assertTrue(Path(config.indicator_path).is_file())
        self.assertTrue(Path(config.auto_path).is_file())
        loaded = load_profile(self.profile_path)
        self.assertEqual(loaded.battle_config, config)
        self.app._set_running_ui(False)


if __name__ == "__main__":
    unittest.main()
