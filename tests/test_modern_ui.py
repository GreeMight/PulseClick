from __future__ import annotations

import os
from pathlib import Path
import tempfile
import time
import unittest

import customtkinter as ctk

from pulseclick.models import Profile, Settings
from pulseclick.modern_ui import AURORA_ACCENT
from pulseclick.storage import load_profile, save_profile


class ModernUITests(unittest.TestCase):
    def setUp(self):
        ctk.set_window_scaling(1.0)
        ctk.set_widget_scaling(1.0)
        self.temp = tempfile.TemporaryDirectory()
        self.old_path = os.environ.get("PULSECLICK_PROFILE_PATH")
        self.profile_path = Path(self.temp.name) / "profile.json"
        os.environ["PULSECLICK_PROFILE_PATH"] = str(self.profile_path)
        save_profile(Profile(settings=Settings(
            ui_mode="modern", mini_widget_enabled=True,
        )), self.profile_path)
        from pulseclick.ui import PulseClickApp
        self.app = PulseClickApp()
        self.pump(0.3)

    def pump(self, seconds=0.16):
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            self.app.update()
            time.sleep(0.005)

    def tearDown(self):
        self.pump(0.05)
        self.app._on_close()
        if self.old_path is None:
            os.environ.pop("PULSECLICK_PROFILE_PATH", None)
        else:
            os.environ["PULSECLICK_PROFILE_PATH"] = self.old_path
        self.temp.cleanup()

    def select_mode(self, mode):
        self.app.ui_mode_var.set(self.app.option_label("ui_mode", mode))
        self.app._interface_mode_changed()
        self.pump()

    def assert_selected_tab_visible(self):
        selected = self.app.section_tabs.tab(self.app.section_tabs.get())
        self.assertEqual(selected.winfo_manager(), "grid")
        self.assertTrue(selected.winfo_viewable())
        self.assertTrue(selected.winfo_children())
        self.assertGreater(selected.winfo_width(), 200)
        self.assertGreater(selected.winfo_height(), 400)

    def test_all_five_navigation_destinations_open_visible_content(self):
        self.assertEqual(set(self.app.modern_nav_buttons), {
            "profile", "settings", "customization", "fishing", "battle",
        })
        self.assertEqual(self.app.section_tabs._segmented_button.winfo_manager(), "")
        for section in ("profile", "settings", "customization", "fishing", "battle"):
            with self.subTest(section=section):
                self.app._select_modern_section(section)
                self.pump()
                self.assertEqual(self.app.section_tabs.get(), self.app.t(f"tabs.{section}"))
                self.assert_selected_tab_visible()

    def test_modern_classic_modern_round_trip_preserves_tab_and_replaces_mini(self):
        self.app._select_modern_section("customization")
        self.pump()
        old_mini = self.app.mini_widget
        old_nav = dict(self.app.modern_nav_buttons)

        self.select_mode("classic")

        self.assertEqual(self.app.settings.ui_mode, "classic")
        self.assertEqual(self.app.section_tabs.get(), self.app.t("tabs.customization"))
        self.assert_selected_tab_visible()
        self.assertTrue(all(not button.winfo_exists() for button in old_nav.values()))
        self.assertFalse(old_mini.badge.winfo_exists())
        self.assertIsNot(self.app.mini_widget, old_mini)

        self.select_mode("modern")

        self.assertEqual(self.app.settings.ui_mode, "modern")
        self.assertEqual(self.app.section_tabs.get(), self.app.t("tabs.customization"))
        self.assert_selected_tab_visible()
        self.assertTrue(all(button.winfo_exists() for button in self.app.modern_nav_buttons.values()))
        self.assertEqual(load_profile(self.profile_path).settings.ui_mode, "modern")

    def test_language_rebuild_keeps_aurora_colors_and_replaces_mini(self):
        old_mini = self.app.mini_widget
        old_nav = dict(self.app.modern_nav_buttons)

        self.app._language_selected("English")
        self.pump()

        self.assertEqual(self.app.settings.language, "en")
        self.assertEqual(self.app.settings.ui_mode, "modern")
        self.assertIn("Profile", self.app.modern_nav_buttons["profile"].cget("text"))
        self.assertEqual(self.app.start_button.cget("fg_color"), AURORA_ACCENT)
        self.assertTrue(all(not button.winfo_exists() for button in old_nav.values()))
        self.assertFalse(old_mini.badge.winfo_exists())
        self.assertTrue(self.app.mini_widget.badge.winfo_exists())
        self.assertEqual(load_profile(self.profile_path).settings.language, "en")
    def test_tab_switch_does_not_reapply_running_state_or_mini_frames(self):
        from unittest.mock import patch

        with (
            patch.object(self.app, "_set_running_ui") as running_ui,
            patch.object(self.app, "_apply_dynamic_theme") as dynamic_theme,
            patch.object(self.app.mini_widget, "set_running") as mini_running,
            patch.object(self.app.mini_widget, "_prepare_animation_frames") as prepare_frames,
        ):
            self.app._select_modern_section("settings")
            self.assertEqual(len(self.app._tab_refresh_after), 2)
            self.pump()
        running_ui.assert_not_called()
        dynamic_theme.assert_not_called()
        mini_running.assert_not_called()
        prepare_frames.assert_not_called()
        self.assert_selected_tab_visible()

    def test_repeated_mini_running_state_is_a_noop(self):
        from unittest.mock import patch

        mini = self.app.mini_widget
        mini.set_running(False)
        with (
            patch.object(mini.sidebar, "set_running") as sidebar,
            patch.object(mini, "_prepare_animation_frames") as prepare_frames,
            patch.object(mini, "apply_appearance") as appearance,
        ):
            mini.set_running(False)
        sidebar.assert_not_called()
        prepare_frames.assert_not_called()
        appearance.assert_not_called()


if __name__ == "__main__":
    unittest.main()
