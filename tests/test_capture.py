from __future__ import annotations

import os
from pathlib import Path
from types import SimpleNamespace
import tempfile
import time
import unittest

import customtkinter as ctk

from pulseclick.models import Action


class UICaptureTests(unittest.TestCase):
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
        time.sleep(0.35)
        self.app.update()
        self.app._on_close()
        if self.old_path is None:
            os.environ.pop("PULSECLICK_PROFILE_PATH", None)
        else:
            os.environ["PULSECLICK_PROFILE_PATH"] = self.old_path
        self.temp.cleanup()

    def test_batch_is_saved_only_on_right_click_and_start_is_blocked(self):
        self.app._start_capture()
        overlay = self.app.capture_overlay
        self.assertIsNotNone(overlay)
        for x, y in ((10, 20), (30, 40), (50, 60), (-300, 500)):
            overlay._left_click(SimpleNamespace(x_root=x, y_root=y))
        self.app.update()
        self.assertEqual(len(self.app.actions), 0)
        self.assertEqual(len(self.app._captured_batch), 4)
        self.assertTrue(self.app._capture_active)
        self.assertTrue(self.app._hook_hotkey(self.app.settings.start_hotkey))
        self.app.update()
        self.assertFalse(self.app.engine.is_running)

        overlay._right_click()
        self.app.update()
        self.assertFalse(self.app._capture_active)
        self.assertIsNone(self.app.capture_overlay)
        self.assertEqual(len(self.app.actions), 4)
        self.assertEqual([action.x for action in self.app.actions], [10, 30, 50, -300])
        self.assertFalse(self.app.engine.is_running)

    def test_escape_cancel_discards_unfinished_batch(self):
        self.app._start_capture()
        self.app._point_captured(111, 222)
        self.app.capture_overlay._escape()
        time.sleep(0.35)
        self.app.update()
        self.assertNotEqual(self.app.state(), "iconic")
        self.assertEqual(len(self.app.actions), 0)
        self.assertEqual(self.app._captured_batch, [])
        self.assertFalse(self.app._capture_active)
        self.assertIsNone(self.app.capture_overlay)
        self.assertFalse(self.app.engine.is_running)

    def test_fast_finish_has_no_delayed_minimize(self):
        self.app._start_capture()
        self.app._point_captured(500, 600)
        self.app._finish_capture()
        time.sleep(0.4)
        self.app.update()
        self.assertNotEqual(self.app.state(), "iconic")
        self.assertEqual(len(self.app.actions), 1)

    def test_mini_click_opens_panel_and_drag_saves_position(self):
        self.app._set_mini_enabled(True)
        self.app.update()
        mini = self.app.mini_widget
        mini._on_press(SimpleNamespace(x_root=500, y_root=400))
        mini._on_release(SimpleNamespace())
        self.app.update()
        self.assertTrue(mini.panel.winfo_viewable())
        mini.close_panel()

        old_position = (mini.badge.winfo_rootx(), mini.badge.winfo_rooty())
        mini._on_press(SimpleNamespace(x_root=500, y_root=400))
        mini._on_drag(SimpleNamespace(x_root=540, y_root=435))
        mini._on_release(SimpleNamespace())
        self.app.update()
        self.assertEqual((self.app.settings.mini_x, self.app.settings.mini_y),
                         (old_position[0] + 40, old_position[1] + 35))
        self.assertFalse(mini.panel.winfo_viewable())

    def test_wide_mini_run_button_and_profile_icon_have_separate_actions(self):
        from unittest.mock import patch
        from pulseclick.mini_styles import MINI_ACTION_BOUNDS

        self.app._set_mini_enabled(True)
        self.app.settings.mini_style = "capsule"
        mini = self.app.mini_widget
        mini.apply_appearance()
        mini.show()
        self.app.update()
        width, height = mini.badge.winfo_width(), mini.badge.winfo_height()
        x1, y1, x2, y2 = MINI_ACTION_BOUNDS["capsule"]
        run_x = round((x1 + x2) / 2 * width / 306)
        run_y = round((y1 + y2) / 2 * height / 104)
        root_x, root_y = mini.badge.winfo_rootx(), mini.badge.winfo_rooty()
        with patch.object(self.app, "_mini_toggle_run") as run, \
                patch.object(mini, "toggle_panel") as toggle:
            mini.icon_label.event_generate(
                "<Button-1>", x=run_x, y=run_y, rootx=root_x + run_x, rooty=root_y + run_y,
            )
            mini.icon_label.event_generate(
                "<ButtonRelease-1>", x=run_x, y=run_y, rootx=root_x + run_x, rooty=root_y + run_y,
            )
            self.app.update()
            self.assertEqual(run.call_count, 1)
            toggle.assert_not_called()

            profile_x, profile_y = round(50 * width / 306), round(50 * height / 104)
            mini._on_press(SimpleNamespace(
                x_root=root_x + profile_x, y_root=root_y + profile_y,
                x=profile_x, y=profile_y,
            ))
            mini._on_release(SimpleNamespace(x=profile_x, y=profile_y))
            self.assertEqual(toggle.call_count, 1)
            self.assertEqual(run.call_count, 1)

    def test_real_tk_click_event_toggles_mini_panel_exactly_once(self):
        from unittest.mock import patch

        self.app._set_mini_enabled(True)
        mini = self.app.mini_widget
        mini.show()
        self.app.update()
        x = mini.badge.winfo_rootx() + 10
        y = mini.badge.winfo_rooty() + 10
        with patch.object(mini, "toggle_panel") as toggle:
            mini.icon_label.event_generate("<Button-1>", x=10, y=10, rootx=x, rooty=y)
            mini.icon_label.event_generate("<ButtonRelease-1>", x=10, y=10, rootx=x, rooty=y)
            self.app.update()
        self.assertEqual(toggle.call_count, 1)

    def test_remap_rejects_hotkey_and_action_conflicts(self):
        self.app._set_mini_enabled(True)
        self.app.mini_widget.toggle_panel()
        self.app._begin_hotkey_remap("capture")
        event = SimpleNamespace(keycode=ord("J"), keysym="j")
        self.assertEqual(self.app._capture_remap_key(event), "break")
        self.assertEqual(self.app.settings.capture_hotkey, ord("J"))
        self.assertEqual(self.app.settings.capture_hotkey_name, "J")
        self.assertIsNone(self.app.remap_active)

        original_start = self.app.settings.start_hotkey
        self.app._begin_hotkey_remap("start")
        self.app._capture_remap_key(SimpleNamespace(keycode=ord("J"), keysym="j"))
        self.assertEqual(self.app.settings.start_hotkey, original_start)
        self.assertEqual(self.app.remap_active, "start")
        self.app._cancel_hotkey_remap()

        self.app.actions.append(Action(kind="key", key_code=ord("K"), key_name="K"))
        self.app._begin_hotkey_remap("stop")
        self.app._capture_remap_key(SimpleNamespace(keycode=ord("K"), keysym="k"))
        self.assertNotEqual(self.app.settings.stop_hotkey, ord("K"))
        self.app._cancel_hotkey_remap()

    def test_mini_settings_are_applied_to_main_window(self):
        self.app._set_mini_enabled(True)
        mini = self.app.mini_widget
        mini.interval_var.set("275")
        mini.cycles_var.set("12")
        self.assertTrue(self.app._apply_mini_settings())
        self.assertEqual(self.app.settings.interval_ms, 275)
        self.assertEqual(self.app.settings.cycles, 12)
        self.assertEqual(self.app.interval_var.get(), "275")


if __name__ == "__main__":
    unittest.main()
