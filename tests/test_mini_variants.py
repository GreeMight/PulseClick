from __future__ import annotations

from pathlib import Path
import tempfile
import unittest

from PIL import Image

from pulseclick.mini_styles import MINI_STYLES, mini_dimensions, render_mini_widget
from pulseclick.models import Profile, Settings
from pulseclick.storage import load_profile, save_profile


class MiniVariantTests(unittest.TestCase):
    def test_all_six_variants_render_at_live_geometry_with_transparency(self):
        for style in MINI_STYLES:
            with self.subTest(style=style):
                image = render_mini_widget(58, style, "#8B5CF6", "Выключен")
                self.assertEqual(image.size, mini_dimensions(58, style))
                self.assertEqual(image.mode, "RGBA")
                self.assertGreater(image.getpixel((image.width // 2, image.height // 2))[3], 0)
                self.assertLess(image.getpixel((0, 0))[3], 24)
                self.assertEqual(image.getchannel("A").getextrema()[1], 255)

    def test_variants_have_only_native_binary_transparency_and_no_dark_halo(self):
        from pulseclick.mini import render_mini_badge

        images = [render_mini_widget(72, style, "#8B5CF6", "Выключен") for style in MINI_STYLES]
        images.extend(render_mini_badge(None, 72, shape, "#8B5CF6") for shape in ("rounded", "circle", "square"))
        for image in images:
            with self.subTest(size=image.size):
                alpha = image.getchannel("A").tobytes()
                self.assertTrue(set(alpha).issubset({0, 255}))
                rgb = image.convert("RGB").tobytes()
                for index, opacity in enumerate(alpha):
                    if opacity == 0:
                        self.assertEqual(tuple(rgb[index * 3:index * 3 + 3]), (1, 2, 3))

    def test_variants_accept_custom_image_and_animation_phase(self):
        source = Image.new("RGBA", (160, 80), (103, 232, 249, 220))
        for style in MINI_STYLES:
            with self.subTest(style=style):
                image = render_mini_widget(
                    72, style, "#67E8F9", "Активен", source=source,
                    running=True, animation="pulse", phase=0.8,
                )
                self.assertEqual(image.size, mini_dimensions(72, style))
                self.assertGreater(image.getchannel("A").getextrema()[1], 0)

    def test_new_edge_animations_move_and_remain_transparency_safe(self):
        from pulseclick.mini import render_mini_badge

        for animation in ("flow", "chase", "rainbow"):
            with self.subTest(animation=animation):
                first = render_mini_widget(72, "nova", "#8B5CF6", "Выключен", animation=animation, phase=0.0)
                second = render_mini_widget(72, "nova", "#8B5CF6", "Выключен", animation=animation, phase=0.25)
                self.assertNotEqual(first.tobytes(), second.tobytes())
                for shape in ("rounded", "circle", "square"):
                    badge = render_mini_badge(None, 72, shape, "#8B5CF6", animation=animation, phase=0.25)
                    self.assertTrue(set(badge.getchannel("A").tobytes()).issubset({0, 255}))
                restored = Settings.from_dict({"mini_animation": animation})
                self.assertEqual(restored.mini_animation, animation)

    def test_legacy_badge_geometry_is_unchanged(self):
        self.assertEqual(mini_dimensions(58, "badge"), (58, 58))

    def test_style_and_interface_round_trip_and_validation(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "profile.json"
            save_profile(Profile(settings=Settings(
                mini_style="nova", mini_interface="radial", mini_full_access=True,
            )), path)
            loaded = load_profile(path)
            self.assertEqual(loaded.settings.mini_style, "nova")
            self.assertEqual(loaded.settings.mini_interface, "radial")
            self.assertTrue(loaded.settings.mini_full_access)
        fallback = Settings.from_dict({
            "mini_style": "unknown", "mini_interface": "unknown", "mini_full_access": "yes",
        })
        self.assertEqual(fallback.mini_style, "badge")
        self.assertEqual(fallback.mini_interface, "classic")
        self.assertFalse(fallback.mini_full_access)


if __name__ == "__main__":
    unittest.main()
