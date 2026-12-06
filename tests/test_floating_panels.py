from __future__ import annotations

import os
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch

import customtkinter as ctk


class FloatingPanelTests(unittest.TestCase):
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
        time.sleep(0.12)
        self.app.update()
        self.app._on_close()
        if self.old_path is None:
            os.environ.pop("PULSECLICK_PROFILE_PATH", None)
        else:
            os.environ["PULSECLICK_PROFILE_PATH"] = self.old_path
        self.temp.cleanup()

    def assert_transparent_corners(self, image):
        for point in ((0, 0), (image.width - 1, 0), (0, image.height - 1),
                      (image.width - 1, image.height - 1)):
            self.assertEqual(image.getpixel(point), (1, 2, 3, 0))

    def test_sidebar_is_transparent_and_calls_all_actions(self):
        self.app.settings.mini_interface = "classic"
        self.app._set_mini_enabled(True)
        self.app.mini_widget.toggle_panel()
        sidebar = self.app.mini_widget.sidebar
        self.assertTrue(sidebar.panel.winfo_viewable())
        self.assertEqual(str(sidebar.panel.attributes("-transparentcolor")), "#010203")
        self.assert_transparent_corners(sidebar._render())
        for kind, method in (("capture", "_start_capture"), ("keys", "_add_key"),
                             ("pointer", "_add_pointer"), ("run", "_mini_toggle_run")):
            with self.subTest(action=kind), patch.object(self.app, method) as command:
                sidebar.activate(kind)
                command.assert_called_once_with()
        with patch.object(self.app, "_begin_hotkey_remap") as remap:
            sidebar.activate("hotkey_start")
            remap.assert_called_once_with("start")
        sidebar.open_main_section("fishing")
        self.assertEqual(self.app.active_mode, "fishing")

    def test_radial_has_eight_functions_and_transparent_corners(self):
        self.app.settings.mini_interface = "radial"
        self.app._set_mini_enabled(True)
        self.app.mini_widget.toggle_panel()
        radial = self.app.mini_widget.radial_panel
        self.assertEqual(len(radial._nodes()), 8)
        self.assertEqual(str(radial.panel.attributes("-transparentcolor")), "#010203")
        self.assert_transparent_corners(radial._render())
        center = radial._render().crop((320, 216, 400, 300))
        self.assertTrue(any(pixel[:3] == (109, 247, 243) and pixel[3] == 255
                            for pixel in center.getdata()))
        for kind, method in (("keys", "_add_key"), ("pointer", "_add_pointer"),
                             ("run", "_mini_toggle_run"), ("capture", "_start_capture")):
            with self.subTest(action=kind), patch.object(self.app, method) as command:
                radial.activate(kind)
                command.assert_called_once_with()
        radial.open_main_section("settings")
        self.assertEqual(self.app.active_mode, "actions")

    def test_radial_wheel_selects_nodes_and_animates_central_arrow(self):
        self.app.settings.mini_interface = "radial"
        self.app._set_mini_enabled(True)
        self.app.mini_widget.toggle_panel()
        radial = self.app.mini_widget.radial_panel
        wheel_down = type("WheelEvent", (), {"delta": -120})()
        radial._wheel(wheel_down)
        self.assertEqual(radial._selected, "settings")
        self.assertIsNone(radial._arrow_after)
        self.assertAlmostEqual(radial._arrow_angle, radial._arrow_target, places=3)
        radial._wheel(wheel_down)
        self.assertEqual(radial._selected, "profile")
        deadline = time.monotonic() + 1.0
        while radial._arrow_after is not None and time.monotonic() < deadline:
            self.app.update()
            time.sleep(0.01)
        self.assertIsNone(radial._arrow_after)
        self.assertAlmostEqual(radial._arrow_angle, radial._arrow_target, places=3)
        self.assert_transparent_corners(radial._render())
        radial._set_hover("fishing")
        self.assertEqual(radial._selected, "fishing")
        radial.close()
        self.assertIsNone(radial._selected)
        self.assertIsNone(radial._arrow_after)

    def test_radial_click_spawns_short_lived_ripple_without_delaying_action(self):
        self.app.settings.mini_interface = "radial"
        self.app._set_mini_enabled(True)
        self.app.mini_widget.toggle_panel()
        radial = self.app.mini_widget.radial_panel
        with patch.object(self.app, "_mini_toggle_run") as toggle:
            radial._clicked(type("ClickEvent", (), {"x": 360, "y": 258})())
        toggle.assert_called_once_with()
        self.assertEqual(len(radial._ripples), 1)
        ripple = next(iter(radial._ripples))
        self.assertTrue(ripple.window.winfo_viewable())
        deadline = time.monotonic() + 0.9
        while radial._ripples and time.monotonic() < deadline:
            self.app.update()
            time.sleep(0.01)
        self.assertFalse(radial._ripples)
        self.assertTrue(ripple._closed)

    def test_outside_click_closes_both_mini_interfaces(self):
        self.app._set_mini_enabled(True)
        mini = self.app.mini_widget
        for interface in ("radial", "classic"):
            with self.subTest(interface=interface):
                self.app.settings.mini_interface = interface
                mini.toggle_panel()
                panel = mini.radial_panel.panel if interface == "radial" else mini.panel
                self.assertTrue(panel.winfo_viewable())
                mini._stop_outside_watch()
                mini._outside_armed = True
                mini._outside_button_down = False
                with patch.object(mini, "_left_button_down", return_value=True), \
                        patch.object(mini, "_cursor_position", return_value=(0, 0)):
                    mini._outside_click_tick()
                self.assertFalse(panel.winfo_viewable())
                self.assertIsNone(mini._outside_after)

    def test_full_access_routes_both_interfaces_without_main_window(self):
        self.app._set_mini_enabled(True)
        self.app.settings.mini_full_access = True
        mini = self.app.mini_widget
        for interface in ("classic", "radial"):
            self.app.settings.mini_interface = interface
            owner = mini.sidebar if interface == "classic" else None
            if interface == "radial":
                mini.toggle_panel()
                owner = mini.radial_panel
            with self.subTest(interface=interface), \
                    patch.object(mini, "open_tool") as open_tool, \
                    patch.object(self.app, "_restore_window") as restore:
                for kind in ("capture", "keys", "pointer", "fishing"):
                    owner.activate(kind)
                    open_tool.assert_called_with(kind)
                self.assertEqual(open_tool.call_count, 4)
                restore.assert_not_called()

    def test_compact_tools_are_transparent_and_replace_each_other(self):
        self.app._set_mini_enabled(True)
        mini = self.app.mini_widget
        for kind in ("capture", "pointer", "keys", "fishing"):
            with self.subTest(kind=kind):
                previous = mini.tool_panel
                mini.open_tool(kind)
                self.app.update()
                tool = mini.tool_panel
                self.assertEqual(tool.kind, kind)
                self.assertTrue(tool.winfo_viewable())
                self.assertEqual(str(tool.attributes("-transparentcolor")), "#010203")
                self.assertFalse(mini.panel.winfo_viewable())
                if previous is not None:
                    self.assertFalse(previous.winfo_exists())
        mini.close_panel()
        self.assertIsNone(mini.tool_panel)

    def test_pointer_tool_adds_configured_action(self):
        self.app._set_mini_enabled(True)
        self.app.mini_widget.open_tool("pointer")
        tool = self.app.mini_widget.tool_panel
        tool.button_var.set(self.app.t("mini_tool.right"))
        tool.repeats_var.set("3")
        tool.hold_var.set("120")
        tool._add_pointer()
        action = self.app.actions[-1]
        self.assertEqual((action.kind, action.button, action.repeats, action.hold_ms),
                         ("pointer", "right", 3, 120))

    def test_key_tool_records_combinations_and_timing(self):
        self.app._set_mini_enabled(True)
        self.app.mini_widget.open_tool("keys")
        tool = self.app.mini_widget.tool_panel
        tool._listen_for_keys()
        for code, keysym in ((17, "Control_L"), (65, "a"), (66, "b")):
            tool._capture_key(type("KeyEvent", (), {"keycode": code, "keysym": keysym})())
        tool._capture_key(type("KeyEvent", (), {"keycode": 0x77, "keysym": "F8"})())
        self.assertEqual(tool.key_codes, [17, 65, 66])
        tool.mode_var.set(self.app.t("keys.sequence"))
        tool.hold_var.set("80")
        tool.gap_var.set("90")
        tool.repeats_var.set("4")
        tool.repeat_delay_var.set("500")
        tool._save_keys()
        action = self.app.actions[-1]
        self.assertEqual(action.key_sequence, [17, 65, 66])
        self.assertEqual(action.key_mode, "sequence")
        self.assertEqual((action.hold_ms, action.key_gap_ms, action.repeats, action.repeat_delay_ms),
                         (80, 90, 4, 500))
        self.assertFalse(self.app.editor_open)

    def test_fishing_tool_applies_settings_and_starts_directly(self):
        self.app._set_mini_enabled(True)
        self.app.mini_widget.open_tool("fishing")
        tool = self.app.mini_widget.tool_panel
        tool.confidence_var.set("91")
        tool.scan_var.set("450")
        tool.cooldown_var.set("1200")
        tool.hold_var.set("70")
        with patch.object(self.app, "_start_fishing") as start:
            tool._run_fishing()
            start.assert_called_once_with()
        self.assertEqual(self.app.settings.fishing_confidence, 91)
        self.assertEqual(self.app.settings.fishing_scan_ms, 450)
        self.assertEqual(self.app.settings.fishing_cooldown_ms, 1200)
        self.assertEqual(self.app.settings.fishing_hold_ms, 70)
        tool.scan_var.set("20")
        with patch.object(self.app, "_start_fishing") as start:
            tool._run_fishing()
            start.assert_not_called()

    def test_outside_click_closes_compact_tool(self):
        self.app._set_mini_enabled(True)
        mini = self.app.mini_widget
        mini.open_tool("pointer")
        tool = mini.tool_panel
        mini._stop_outside_watch()
        mini._outside_armed = True
        mini._outside_button_down = False
        outside = (tool.winfo_rootx() + tool.winfo_width() + 30, tool.winfo_rooty() + 20)
        with patch.object(mini, "_left_button_down", return_value=True), \
                patch.object(mini, "_cursor_position", return_value=outside):
            mini._outside_click_tick()
        self.assertIsNone(mini.tool_panel)
        self.assertFalse(tool.winfo_exists())
        self.assertIsNone(mini._outside_after)


if __name__ == "__main__":
    unittest.main()
