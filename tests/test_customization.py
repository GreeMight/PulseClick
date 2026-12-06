from __future__ import annotations

import os
from pathlib import Path
import tempfile
import time
import unittest

import customtkinter as ctk
from PIL import Image

from pulseclick.i18n import RU, EN
from pulseclick.models import Action, Profile, Settings
from pulseclick.storage import save_profile


class CustomizationTests(unittest.TestCase):
    def setUp(self):
        ctk.set_window_scaling(1.0)
        ctk.set_widget_scaling(1.0)
        self.temp = tempfile.TemporaryDirectory()
        self.old_path = os.environ.get("PULSECLICK_PROFILE_PATH")
        self.profile_path = Path(self.temp.name) / "profile.json"
        os.environ["PULSECLICK_PROFILE_PATH"] = str(self.profile_path)
        save_profile(Profile(settings=Settings(ui_mode="classic")), self.profile_path)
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

    def test_locale_catalogues_have_parity(self):
        self.assertEqual(set(RU), set(EN))

    def test_language_switch_is_live_and_persistent(self):
        self.app._language_selected("English")
        self.app.update()
        self.assertEqual(self.app.settings.language, "en")
        self.assertIn("smart auto-clicker", self.app.title())
        self.assertIn("Start", self.app.start_button.cget("text"))
        self.assertEqual(self.app.t("tabs.customization"), "Customization")
        self.app._language_selected("Русский")
        self.app.update()
        self.assertEqual(self.app.settings.language, "ru")
        self.assertIn("Запустить", self.app.start_button.cget("text"))

    def test_custom_mini_image_shape_size_and_animation(self):
        from pulseclick.mini import TRANSPARENT_COLOR

        image_path = Path(self.temp.name) / "icon.png"
        Image.new("RGBA", (96, 64), (103, 232, 249, 220)).save(image_path)
        self.app._set_mini_enabled(True)
        self.app.settings.mini_image_path = str(image_path)
        self.app.settings.mini_shape = "circle"
        self.app.settings.mini_animation = "pulse"
        self.app.settings.mini_size = 72
        self.app.mini_widget.apply_appearance()
        self.app.mini_widget.show()
        self.app.update()
        self.assertIsNotNone(self.app.mini_widget._icon_image)
        self.assertIsNotNone(self.app.mini_widget._source_image)
        self.assertEqual(self.app.mini_widget.icon_label.cget("text"), "")
        from PIL import ImageTk
        self.assertIsInstance(self.app.mini_widget._icon_image, ImageTk.PhotoImage)
        self.assertEqual(
            (self.app.mini_widget._icon_image.width(), self.app.mini_widget._icon_image.height()),
            (72, 72),
        )
        self.assertEqual(self.app.mini_widget.icon_label.cget("bg"), TRANSPARENT_COLOR)
        self.assertEqual(str(self.app.mini_widget.badge.attributes("-transparentcolor")), TRANSPARENT_COLOR)
        self.app.update()
        self.assertTrue(self.app.mini_widget._animation_after)

    def test_wide_image_is_center_cropped_and_fills_each_shape(self):
        from pulseclick.mini import render_mini_image

        source = Image.new("RGBA", (240, 80), (103, 232, 249, 255))
        for shape in ("circle", "rounded", "square"):
            with self.subTest(shape=shape):
                image = render_mini_image(source, 72, shape)
                self.assertEqual(image.size, (64, 64))
                expected_corner = 255 if shape == "square" else 0
                self.assertEqual(image.getpixel((0, 0))[3], expected_corner)
                self.assertEqual(image.getpixel((32, 32)), (103, 232, 249, 255))
                self.assertGreater(image.getpixel((32, 2))[3], 0)
                self.assertGreater(image.getpixel((2, 32))[3], 0)

    def test_window_background_opacity_and_persistence(self):
        from PIL import ImageColor, ImageTk
        from pulseclick.storage import load_profile
        from pulseclick.theme import PANEL

        image_path = Path(self.temp.name) / "window.png"
        Image.new("RGB", (240, 80), (240, 80, 120)).save(image_path)
        self.app.settings.window_image_path = str(image_path)
        self.app._apply_window_background()
        self.app._refresh_window_image_caption()
        background = self.app._background_image
        self.app._window_opacity_changed(0)
        self.app.update()
        self.app._refresh_background_surfaces()
        self.assertEqual(self.app.settings.window_opacity, 0)
        self.assertAlmostEqual(float(self.app.attributes("-alpha")), 1.0)
        self.assertIn("window.png", self.app.window_image_caption.cget("text"))
        pixel = self.app._surface_compositor._composite.getpixel((800, 500))
        self.assertLess(pixel[0], 180)
        self.assertLess(pixel[1], 60)
        self.assertIs(self.app._background_image, background)
        self.assertEqual(self.app.left_panel.cget("fg_color"), PANEL)
        self.assertEqual(self.app.right_panel.cget("fg_color"), PANEL)
        profile_scroll = self.app.current_action_label.master
        record = self.app._surface_compositor._records[id(profile_scroll)]
        crop = ImageTk.getimage(record[2]).convert("RGB")
        x, y, _width, _height = self.app._surface_compositor._geometry(profile_scroll)
        self.assertEqual(crop.getpixel((100, 100)), self.app._surface_compositor._composite.getpixel((x + 100, y + 100)))

        self.app._window_opacity_changed(100)
        self.assertTrue(self.app._autosave_after)
        self.app._refresh_background_surfaces()
        self.assertIs(self.app._background_image, background)
        self.assertEqual(self.app.left_panel.cget("fg_color"), PANEL)
        self.assertEqual(self.app.right_panel.cget("fg_color"), PANEL)
        self.assertEqual(self.app.current_action_label.cget("bg_color"), PANEL)
        self.assertEqual(profile_scroll._parent_canvas.cget("bg"), PANEL)
        self.assertEqual(self.app._surface_compositor._composite.getpixel((800, 500)), ImageColor.getrgb(PANEL))
        self.assertAlmostEqual(float(self.app.attributes("-alpha")), 1.0)
        self.app._flush_autosave()
        self.assertEqual(load_profile(Path(os.environ["PULSECLICK_PROFILE_PATH"])).settings.window_opacity, 100)
        self.app._reset_window_image()
        self.assertEqual(self.app.settings.window_image_path, "")

    def test_clear_all_actions_requires_confirmation_and_saves(self):
        from unittest.mock import patch
        from pulseclick.storage import load_profile

        self.app.actions.extend([Action(x=10, y=20), Action(kind="key", key_code=13, key_name="Enter")])
        with patch("pulseclick.ui.messagebox.askyesno", return_value=False):
            self.app._clear_actions()
        self.assertEqual(len(self.app.actions), 2)
        with patch("pulseclick.ui.messagebox.askyesno", return_value=True):
            self.app._clear_actions()
        self.assertEqual(self.app.actions, [])
        self.assertEqual(load_profile(Path(os.environ["PULSECLICK_PROFILE_PATH"])).actions, [])

    def test_plain_text_labels_have_no_background_boxes(self):
        from pulseclick.theme import BG, PANEL

        for label, background in (
            (self.app.summary_label, PANEL),
            (self.app.status_label, BG),
            (self.app.hotkeys_label, BG),
            (self.app.current_action_label, PANEL),
            (self.app.progress_label, PANEL),
        ):
            with self.subTest(label=label.cget("text")):
                self.assertEqual(label.cget("fg_color"), "transparent")
                self.assertEqual(label.cget("bg_color"), background)
                self.assertEqual(label._canvas.itemcget(label._surface_text_id, "text"), label.cget("text"))
                self.assertEqual(label._label.tk.call("winfo", "viewable", label._label._w), 1)

    def test_switches_headers_and_empty_scenario_have_no_black_boxes(self):
        from pulseclick.theme import BG, PANEL

        self.assertEqual(self.app.mini_switch.cget("bg_color"), PANEL)
        switch = self.app.mini_switch
        self.assertEqual(switch._bg_canvas.itemcget(switch._surface_text_id, "text"), switch.cget("text"))
        initial = bool(self.app.mini_var.get())
        switch.toggle()
        self.assertEqual(bool(self.app.mini_var.get()), not initial)
        switch.toggle()
        self.assertEqual(bool(self.app.mini_var.get()), initial)
        self.assertEqual(self.app.window_opacity_value.master.cget("bg_color"), PANEL)
        self.assertEqual(self.app.fishing_confidence_value.master.cget("bg_color"), PANEL)
        for label in self.app.header.winfo_children():
            if isinstance(label, ctk.CTkLabel):
                self.assertEqual(label.cget("bg_color"), BG)
        empty = next(
            child for child in self.app.actions_scroll.winfo_children()
            if isinstance(child, ctk.CTkFrame)
        )
        self.assertEqual(empty.cget("bg_color"), "#100A22")
        for label in empty.winfo_children():
            self.assertEqual(label.cget("fg_color"), "transparent")
            self.assertEqual(label.cget("bg_color"), "#100A22")

        def descendants(widget):
            yield widget
            for child in widget.winfo_children():
                yield from descendants(child)

        for widget in descendants(self.app.mini_widget.body):
            if isinstance(widget, (ctk.CTkLabel, ctk.CTkButton, ctk.CTkEntry, ctk.CTkFrame)):
                self.assertEqual(widget.cget("bg_color"), PANEL, str(widget))

    def test_background_and_mini_animation_reuse_rendered_images(self):
        from unittest.mock import patch

        self.app.update()
        self.app._refresh_background_surfaces()
        background = self.app._background_image
        self.app._refresh_background_surfaces()
        self.assertIs(self.app._background_image, background)

        self.app.settings.mini_animation = "pulse"
        self.app.mini_widget.apply_appearance()
        self.app.mini_widget.show()
        self.app.update()
        self.assertEqual(len(self.app.mini_widget._animation_frames), 12)
        if self.app.mini_widget._animation_after:
            self.app.mini_widget.badge.after_cancel(self.app.mini_widget._animation_after)
            self.app.mini_widget._animation_after = None
        with patch("pulseclick.mini.render_mini_badge", side_effect=AssertionError("unexpected render")):
            self.app.mini_widget._animate()

    def test_scroll_areas_use_aligned_crops_and_refresh_after_scrolling(self):
        from PIL import ImageTk
        from pulseclick.theme import PANEL, PANEL_ALT

        self.assertFalse(hasattr(self.app, "_panel_surfaces"))
        self.app._window_opacity_changed(0)
        self.app.section_tabs.set(self.app.t("tabs.customization"))
        self.app._section_changed()
        self.app.update()
        scroll = self.app.window_opacity_value.master.master
        canvas = scroll._parent_canvas
        background = self.app._background_image
        self.app._refresh_background_surfaces()
        before = ImageTk.getimage(self.app._surface_compositor._records[id(scroll)][2]).tobytes()
        canvas.yview_moveto(1.0)
        self.app.update()
        self.app._refresh_background_surfaces()
        after = ImageTk.getimage(self.app._surface_compositor._records[id(scroll)][2]).tobytes()
        self.assertNotEqual(before, after)
        self.assertIs(self.app._background_image, background)
        self.assertEqual(scroll.cget("fg_color"), PANEL)
        self.assertEqual(canvas.cget("bg"), PANEL)
        for area in (self.app.actions_scroll, scroll):
            self.assertTrue(any(area._parent_canvas.type(item) == "image" for item in area._parent_canvas.find_all()))
            surface = area._pulseclick_surface_label
            self.assertTrue(any(surface.type(item) == "image" for item in surface.find_all()))

        self.app.section_tabs.set(self.app.t("tabs.fishing"))
        self.app._section_changed()
        self.app.update()
        self.app._refresh_background_surfaces()
        self.assertEqual(self.app.fishing_scroll.cget("fg_color"), PANEL_ALT)
        fishing_canvas = self.app.fishing_scroll._parent_canvas
        self.assertTrue(any(fishing_canvas.type(item) == "image" for item in fishing_canvas.find_all()))

    def test_tab_switches_and_idle_refreshes_reuse_surface_photos(self):
        from unittest.mock import patch

        self.app._window_opacity_changed(0)
        for tab in ("tabs.customization", "tabs.settings", "tabs.customization"):
            self.app.section_tabs.set(self.app.t(tab))
            self.app._section_changed()
            time.sleep(0.18)
            self.app.update()
            self.app._refresh_background_surfaces()
        self.app._refresh_background_surfaces()
        with patch("pulseclick.surfaces.ImageTk.PhotoImage", wraps=__import__("PIL.ImageTk", fromlist=["PhotoImage"]).PhotoImage) as photo:
            self.app._refresh_background_surfaces()
            self.app._refresh_background_surfaces()
            self.assertEqual(photo.call_count, 0)

    def test_animated_gif_loops_with_none_edge_animation_and_real_durations(self):
        from unittest.mock import patch
        from PIL import ImageTk

        frames = [Image.new("RGBA", (48, 48), color) for color in (
            (255, 0, 0, 255), (0, 255, 0, 255),
        )]
        path = Path(self.temp.name) / "mini.gif"
        frames[0].save(path, save_all=True, append_images=frames[1:], duration=[80, 120], loop=0)
        self.app.settings.mini_image_path = str(path)
        self.app.settings.mini_animation = "none"
        self.app._set_mini_enabled(True)
        mini = self.app.mini_widget
        mini.apply_appearance()
        mini.show()
        self.app.update()
        self.assertEqual(len(mini._animation_frames), 2)
        self.assertEqual(mini._animation_durations, [80, 120])
        self.assertTrue(mini._animation_after)
        first = ImageTk.getimage(mini._animation_frames[0]).convert("RGB")
        second = ImageTk.getimage(mini._animation_frames[1]).convert("RGB")
        self.assertNotEqual(first.getpixel((30, 30)), second.getpixel((30, 30)))
        if mini._animation_after:
            mini.badge.after_cancel(mini._animation_after)
            mini._animation_after = None
        with patch.object(mini.badge, "after", wraps=mini.badge.after) as timer:
            mini._animate()
            self.assertEqual(mini._animation_index, 1)
            self.assertEqual(timer.call_args.args[0], 120)
            mini.badge.after_cancel(mini._animation_after)
            mini._animation_after = None
            mini._animate()
            self.assertEqual(mini._animation_index, 0)
            self.assertEqual(timer.call_args.args[0], 80)

    def test_long_gif_is_rejected_before_copying_or_changing_profile(self):
        from unittest.mock import patch

        frames = [Image.new("RGB", (16, 16), color) for color in ("red", "green", "blue")]
        path = Path(self.temp.name) / "too-long.gif"
        frames[0].save(path, save_all=True, append_images=frames[1:], duration=[2000] * 3, loop=0)
        self.app.settings.mini_image_path = ""
        with patch("pulseclick.ui.filedialog.askopenfilename", return_value=str(path)), patch.object(self.app, "toast") as toast:
            self.app._choose_mini_image()
        self.assertEqual(self.app.settings.mini_image_path, "")
        self.assertFalse((Path(self.temp.name) / "assets").exists())
        toast.assert_called_once_with(self.app.t("error.gif_too_long"), error=True)

    def test_missing_or_damaged_mini_image_falls_back_to_default_icon(self):
        self.app.settings.mini_image_path = str(Path(self.temp.name) / "missing.gif")
        self.app.settings.mini_animation = "none"
        self.app.mini_widget.apply_appearance()
        self.assertIsNone(self.app.mini_widget._source_image)
        self.assertEqual(len(self.app.mini_widget._animation_frames), 1)
        damaged = Path(self.temp.name) / "damaged.gif"
        damaged.write_bytes(b"not a gif")
        self.app.settings.mini_image_path = str(damaged)
        self.app.mini_widget.apply_appearance()
        self.assertIsNone(self.app.mini_widget._source_image)
        self.assertEqual(len(self.app.mini_widget._animation_frames), 1)

    def test_tk_widgets_receive_and_restore_the_real_custom_cursor(self):
        from pulseclick.models import Settings

        settings = Settings(cursor_enabled=True, cursor_style="diamond", cursor_size=36)
        self.app.settings.cursor_enabled = True
        self.app.settings.cursor_style = "diamond"
        self.assertTrue(self.app.cursor_manager.apply(settings), self.app.cursor_manager.last_error)
        self.app._sync_tk_cursor()
        self.assertTrue(str(self.app.cget("cursor")).startswith("@"))
        self.assertTrue(str(self.app.start_button.cget("cursor")).startswith("@"))
        self.app.cursor_manager.restore()
        self.app._sync_tk_cursor()
        self.assertFalse(str(self.app.cget("cursor")).startswith("@"))
        self.assertFalse(str(self.app.start_button.cget("cursor")).startswith("@"))

    def test_idle_clicker_always_restores_the_system_cursor(self):
        class FakeCursor:
            active = False
            def __init__(self):
                self.events = []
            def apply(self, _settings):
                self.events.append("apply")
                return True
            def restore(self):
                self.events.append("restore")
        class FakeOverlay:
            def __init__(self):
                self.events = []
            def apply(self, _settings):
                self.events.append("apply")
                return True
            def start(self):
                self.events.append("start")
            def stop(self):
                self.events.append("stop")
            def close(self):
                self.events.append("close")

        fake_cursor = FakeCursor()
        fake_overlay = FakeOverlay()
        self.app.cursor_manager = fake_cursor
        self.app.cursor_overlay = fake_overlay
        self.app.cursor_enabled_var.set(True)
        self.app._appearance_changed()
        self.assertFalse(self.app.engine.is_running)
        self.assertEqual(fake_cursor.events, ["restore"])
        self.assertEqual(fake_overlay.events, ["apply", "stop"])

        fake_cursor.events.clear()
        fake_overlay.events.clear()
        self.app.cursor_enabled_var.set(False)
        self.app._appearance_changed()
        self.assertEqual(fake_cursor.events, ["restore"])
        self.assertEqual(fake_overlay.events, ["stop"])

    def test_cursor_activity_is_restored_by_worker(self):
        class FakeCursor:
            def __init__(self):
                self.events = []
            def apply(self, _settings):
                self.events.append("apply")
            def restore(self):
                self.events.append("restore")
        class FakeController:
            def get_cursor_position(self):
                return 0, 0
            def set_cursor_position(self, x, y):
                pass
            def click(self, x, y, button, hold_ms, wait):
                wait(0)
        fake_cursor = FakeCursor()
        self.app.cursor_manager = fake_cursor
        self.app.engine.controller = FakeController()
        self.app.settings.start_delay_ms = 0
        self.app.settings.restore_cursor = False
        self.app.settings.infinite = False
        self.app.settings.cycles = 1
        self.assertTrue(self.app.engine.start([Action(x=1, y=1)], self.app.settings))
        self.app.engine.wait(2)
        self.assertEqual(fake_cursor.events, ["apply", "restore"])

    def test_animation_frames_are_prepared_incrementally_and_old_build_is_cancelled(self):
        from unittest.mock import patch

        self.app._set_mini_enabled(True)
        mini = self.app.mini_widget
        self.app.mini_animation_var.set(self.app.option_label("mini_animation", "flow"))
        with patch.object(mini, "_create_icon", wraps=mini._create_icon) as create_icon:
            self.app._appearance_changed()
            self.assertEqual(create_icon.call_count, 1)
            self.assertEqual(len(mini._animation_frames), 1)
            self.assertIsNotNone(mini._icon_image)
            self.app.mini_animation_var.set(self.app.option_label("mini_animation", "pulse"))
            self.app._appearance_changed()
            self.assertEqual(create_icon.call_count, 2)
            self.pump_for_test()
        self.assertEqual(len(mini._animation_frames), 12)
        # One immediate frame from the cancelled flow build plus 12 pulse frames.
        self.assertEqual(create_icon.call_count, 13)

    def test_cursor_and_mini_changes_only_update_their_own_subsystem(self):
        from unittest.mock import patch

        mini = self.app.mini_widget
        with patch.object(mini, "apply_appearance") as appearance:
            self.app.cursor_enabled_var.set(True)
            self.app._appearance_changed()
            appearance.assert_not_called()
        with (
            patch.object(self.app.cursor_overlay, "apply") as overlay,
            patch.object(self.app.cursor_manager, "restore") as restore,
            patch.object(self.app, "_sync_tk_cursor") as sync_cursor,
        ):
            self.app.mini_accent_var.set(self.app.option_label("color", "#67E8F9"))
            self.app._appearance_changed()
            overlay.assert_not_called()
            restore.assert_not_called()
            sync_cursor.assert_not_called()

    def pump_for_test(self, seconds=0.12):
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            self.app.update()
            time.sleep(0.004)


if __name__ == "__main__":
    unittest.main()
