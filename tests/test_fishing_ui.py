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


    def test_groups_brightness_orb_and_region_are_persistent(self):
        first_paths = []
        second_paths = []
        for index in range(10):
            path = Path(self.temp.name) / f"grouped-{index}.png"
            Image.new("RGB", (20, 20), (20 + index * 15, 80, 160)).save(path)
            (first_paths if index < 5 else second_paths).append(str(path))
        with patch("pulseclick.ui.filedialog.askopenfilenames", return_value=first_paths):
            self.app._add_fishing_targets()
        self.app._create_fishing_group()
        with patch("pulseclick.ui.filedialog.askopenfilenames", return_value=second_paths):
            self.app._add_fishing_targets()
        self.app.update()
        groups = self.app._fishing_groups()
        self.assertEqual(len(groups), 2)
        self.assertEqual([len(group["targets"]) for group in groups.values()], [5, 5])

        first_group = next(iter(groups))
        self.app._toggle_fishing_group(first_group, False)
        self.assertFalse(self.app._fishing_groups()[first_group]["enabled"])
        self.app.fishing_brightness_var.set(64)
        self.app.fishing_orb_var.set(False)
        self.app._fishing_region_selected(-300, 120, 640, 480)
        self.app._apply_fishing_settings_from_ui()
        self.app._autosave()
        loaded = load_profile(self.profile_path)
        self.assertEqual(loaded.settings.fishing_brightness, 64)
        self.assertFalse(loaded.settings.fishing_orb)
        self.assertEqual(loaded.settings.fishing_region_x, -300)
        self.assertEqual(loaded.settings.fishing_region_width, 640)
        self.assertEqual(len(loaded.fishing_targets), 10)

    def test_region_selection_minimizes_before_overlay_and_restores_after_cancel(self):
        self.app._select_fishing_region()
        self.app.update()
        self.assertEqual(self.app.state(), "iconic")
        self.assertIsNone(self.app.region_overlay)
        self.assertTrue(self.app._region_active)

        for _ in range(20):
            time.sleep(0.03)
            self.app.update()
            if self.app.region_overlay is not None:
                break
        overlay = self.app.region_overlay
        self.assertIsNotNone(overlay)
        overlay._escape()
        self.app.update()
        self.assertNotEqual(self.app.state(), "iconic")
        self.assertFalse(self.app._region_active)
        self.assertFalse(self.app.editor_open)

    def test_engine_finish_does_not_restore_minimized_window(self):
        self.app.running_mode = "actions"
        self.app.iconify()
        self.app.update()
        self.assertEqual(self.app.state(), "iconic")
        with patch.object(self.app, "_restore_window") as restore:
            self.app._on_engine_finished(0, True, None)
            self.app.update()
        restore.assert_not_called()
        self.assertEqual(self.app.state(), "iconic")

    def test_movement_dialog_binds_custom_keys_and_persists(self):
        self.app._open_fishing_movement()
        dialog = self.app.fishing_movement_dialog
        self.app.update()
        self.assertTrue(self.app.editor_open)

        dialog.enabled_var.set(True)
        dialog.steer_var.set(True)
        dialog.duration_var.set("1250")
        dialog.pulse_var.set("150")
        dialog.deadzone_var.set("9")
        dialog.mode_var.set(self.app.t("fishing.action_key"))
        dialog._mode_changed()

        dialog._listen("forward")
        event = type("KeyEvent", (), {"keycode": 85, "keysym": "u"})()
        self.assertEqual(dialog._capture_key(event), "break")
        dialog._listen("interact")
        event = type("KeyEvent", (), {"keycode": 80, "keysym": "p"})()
        self.assertEqual(dialog._capture_key(event), "break")

        # Reserved global stop key is rejected without replacing Left/A.
        dialog._listen("left")
        event = type("KeyEvent", (), {"keycode": 27, "keysym": "Escape"})()
        self.assertEqual(dialog._capture_key(event), "break")
        self.assertEqual(dialog.settings.fishing_move_left_key, 65)
        dialog._close()
        self.app.update()

        # Reopen after cancellation and save the detached, validated copy.
        self.app._open_fishing_movement()
        dialog = self.app.fishing_movement_dialog
        dialog.enabled_var.set(True)
        dialog.duration_var.set("1250")
        dialog.pulse_var.set("150")
        dialog.deadzone_var.set("9")
        dialog.mode_var.set(self.app.t("fishing.action_key"))
        dialog._listen("forward")
        event = type("KeyEvent", (), {"keycode": 85, "keysym": "u"})()
        dialog._capture_key(event)
        dialog._listen("interact")
        event = type("KeyEvent", (), {"keycode": 80, "keysym": "p"})()
        dialog._capture_key(event)
        dialog._save()
        self.app.update()

        loaded = load_profile(self.profile_path).settings
        self.assertTrue(loaded.fishing_move_enabled)
        self.assertEqual(loaded.fishing_move_forward_key, 85)
        self.assertEqual(loaded.fishing_move_forward_name, "U")
        self.assertEqual(loaded.fishing_interact_key, 80)
        self.assertEqual(loaded.fishing_interaction_mode, "key")
        self.assertEqual(loaded.fishing_move_duration_ms, 1250)
        self.assertEqual(loaded.fishing_move_pulse_ms, 150)
        self.assertEqual(loaded.fishing_move_deadzone, 9)
        self.assertFalse(self.app.editor_open)


if __name__ == "__main__":
    unittest.main()
