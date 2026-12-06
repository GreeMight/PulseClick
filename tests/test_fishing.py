from __future__ import annotations

import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
from PIL import Image

from pulseclick.engine import AutomationEngine
from pulseclick.fishing import ImageMatcher
from pulseclick.models import FishingTarget, Settings
from tests.test_engine import FakeController


class ImageMatcherTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        rng = np.random.default_rng(42)
        self.screen_pixels = rng.integers(0, 256, size=(180, 260, 3), dtype=np.uint8)
        self.fragment = self.screen_pixels[47:87, 91:151].copy()
        self.path = Path(self.temp.name) / "fragment.png"
        Image.fromarray(self.fragment).save(self.path)
        self.target = FishingTarget(path=str(self.path), name="Bobber")

    def tearDown(self):
        self.temp.cleanup()

    def test_finds_exact_fragment_center(self):
        matcher = ImageMatcher([self.target])
        match = matcher.find(Image.fromarray(self.screen_pixels), 90)
        self.assertIsNotNone(match)
        self.assertEqual(match.center, (121, 67))
        self.assertEqual((match.width, match.height), (60, 40))
        self.assertGreater(match.confidence, 0.999)

    def test_low_similarity_never_returns_a_click_target(self):
        rng = np.random.default_rng(7)
        other = rng.integers(0, 256, size=(180, 260, 3), dtype=np.uint8)
        match = ImageMatcher([self.target]).find(Image.fromarray(other), 99)
        self.assertIsNone(match)

    def _save_target(self, image, name="target.png"):
        path = Path(self.temp.name) / name
        image.save(path)
        return FishingTarget(path=str(path), name=name)

    def test_finds_small_twelve_pixel_fragment(self):
        template = Image.fromarray(self.screen_pixels[30:42, 180:192].copy())
        match = ImageMatcher([self._save_target(template)]).find(Image.fromarray(self.screen_pixels), 95)
        self.assertIsNotNone(match)
        self.assertEqual(match.center, (186, 36))
        self.assertEqual((match.width, match.height), (12, 12))

    def test_transparent_padding_and_edges_do_not_pollute_matching(self):
        rgba = np.zeros((50, 60, 4), dtype=np.uint8)
        rng = np.random.default_rng(123)
        rgba[10:40, 15:45, :3] = rng.integers(30, 240, size=(30, 30, 3), dtype=np.uint8)
        rgba[10:40, 15:45, 3] = 255
        # Transparent corners around the opaque object are ignored by the mask.
        rgba[10:15, 15:20, 3] = 0
        template = Image.fromarray(rgba)
        screen = np.full((180, 260, 3), 17, dtype=np.uint8)
        screen[70:100, 100:130] = rgba[10:40, 15:45, :3]
        target = self._save_target(template, "transparent.png")
        match = ImageMatcher([target]).find(Image.fromarray(screen), 95)
        self.assertIsNotNone(match)
        self.assertEqual(match.center, (115, 85))

    def test_finds_object_one_and_a_half_times_larger(self):
        template = Image.fromarray(self.fragment)
        enlarged = template.resize((90, 60), Image.Resampling.LANCZOS)
        screen = np.full((180, 260, 3), 20, dtype=np.uint8)
        pixels = np.asarray(enlarged)
        screen[55:115, 80:170] = pixels
        match = ImageMatcher([self._save_target(template, "scaled.png")]).find(Image.fromarray(screen), 90)
        self.assertIsNotNone(match)
        self.assertEqual((match.width, match.height), (90, 60))
        self.assertEqual(match.center, (125, 85))

    def _scaled_scene(self, template, scale, location, screen_size=(360, 280)):
        size = (
            max(2, round(template.width * scale)),
            max(2, round(template.height * scale)),
        )
        resized = template.resize(size, Image.Resampling.LANCZOS)
        scene = Image.new("RGB", screen_size, (20, 24, 28))
        scene.paste(resized, location)
        return resized, scene

    def test_finds_large_template_enlarged_two_point_two_times(self):
        rng = np.random.default_rng(2026)
        template = Image.fromarray(rng.integers(0, 256, size=(70, 90, 3), dtype=np.uint8))
        resized, scene = self._scaled_scene(template, 2.2, (70, 50))
        target = self._save_target(template, "large-2-2.png")
        match = ImageMatcher([target]).find(scene, 90)
        self.assertIsNotNone(match)
        self.assertEqual((match.width, match.height), resized.size)
        self.assertEqual(match.center, (70 + resized.width // 2, 50 + resized.height // 2))

    def test_finds_template_reduced_to_zero_point_four_five(self):
        rng = np.random.default_rng(450)
        template = Image.fromarray(rng.integers(0, 256, size=(70, 90, 3), dtype=np.uint8))
        resized, scene = self._scaled_scene(template, 0.45, (110, 70), (320, 240))
        target = self._save_target(template, "small-0-45.png")
        match = ImageMatcher([target]).find(scene, 90)
        self.assertIsNotNone(match)
        self.assertEqual((match.width, match.height), resized.size)
        self.assertEqual(match.center, (110 + resized.width // 2, 70 + resized.height // 2))

    def test_finds_nonstandard_intermediate_scale(self):
        template = Image.fromarray(self.fragment)
        resized, scene = self._scaled_scene(template, 1.33, (30, 90), (180, 260))
        target = self._save_target(template, "intermediate-1-33.png")
        match = ImageMatcher([target]).find(scene, 90)
        self.assertIsNotNone(match)
        self.assertEqual((match.width, match.height), resized.size)
        self.assertEqual(match.center, (30 + resized.width // 2, 90 + resized.height // 2))

    def test_scaled_search_does_not_click_an_unrelated_scene(self):
        rng = np.random.default_rng(987)
        unrelated = rng.integers(0, 256, size=(360, 400, 3), dtype=np.uint8)
        self.assertIsNone(ImageMatcher([self.target]).find(Image.fromarray(unrelated), 90))

    def test_finds_extreme_reduction_and_enlargement(self):
        cases = (
            (0.2, (50, 40), (100, 60), (240, 180), 2002),
            (4.0, (30, 24), (50, 35), (260, 200), 4004),
        )
        for scale, template_size, location, screen_size, seed in cases:
            with self.subTest(scale=scale):
                rng = np.random.default_rng(seed)
                pixels = rng.integers(0, 256, size=(*template_size[::-1], 3), dtype=np.uint8)
                template = Image.fromarray(pixels)
                resized, scene = self._scaled_scene(template, scale, location, screen_size)
                target = self._save_target(template, f"extreme-{scale}.png")
                match = ImageMatcher([target]).find(scene, 95)
                self.assertIsNotNone(match)
                self.assertEqual((match.width, match.height), resized.size)
                self.assertEqual(
                    match.center,
                    (location[0] + resized.width // 2, location[1] + resized.height // 2),
                )
                self.assertAlmostEqual(match.scale, scale, delta=0.03)

    def test_irregular_transparent_target_clicks_visible_centroid(self):
        rgba = np.zeros((40, 40, 4), dtype=np.uint8)
        rgba[4:36, 4:13] = (65, 180, 235, 255)
        rgba[12:36, 28:36] = (235, 110, 65, 255)
        template = Image.fromarray(rgba)
        self.assertEqual(template.getpixel((20, 20))[3], 0)
        scene = Image.new("RGB", (150, 140), (18, 22, 28))
        scene.paste(template, (70, 50), template)
        target = self._save_target(template, "visible-centroid.png")

        match = ImageMatcher([target]).find(scene, 95)

        self.assertIsNotNone(match)
        self.assertNotEqual(match.center, (90, 70))
        click_x, click_y = match.center[0] - 70, match.center[1] - 50
        self.assertGreaterEqual(template.getpixel((click_x, click_y))[3], 128)
        visible_y, visible_x = np.nonzero(rgba[:, :, 3] >= 128)
        nearest = int(np.argmin(
            (visible_x - visible_x.mean()) ** 2 + (visible_y - visible_y.mean()) ** 2
        ))
        self.assertEqual((click_x, click_y), (int(visible_x[nearest]), int(visible_y[nearest])))
        self.assertEqual((match.width, match.height), (32, 32))
        self.assertAlmostEqual(match.click_ratio_x, float(visible_x[nearest] - 4) / 32)
        self.assertAlmostEqual(match.click_ratio_y, float(visible_y[nearest] - 4) / 32)

    def test_stop_predicate_interrupts_search(self):
        matcher = ImageMatcher([self.target])
        self.assertIsNone(matcher.find(Image.fromarray(self.screen_pixels), 90, should_stop=lambda: True))

    def test_flat_template_is_supported_without_false_high_confidence_match(self):
        flat = Image.new("RGB", (16, 16), (40, 80, 120))
        target = self._save_target(flat, "flat.png")
        screen = Image.new("RGB", (180, 260), (10, 20, 30))
        screen.paste(flat, (120, 70))
        match = ImageMatcher([target]).find(screen, 95)
        self.assertIsNotNone(match)
        self.assertEqual(match.center, (128, 78))
        other = Image.new("RGB", (180, 260), (200, 210, 220))
        self.assertIsNone(ImageMatcher([target]).find(other, 99))


class FishingEngineTests(unittest.TestCase):
    def test_clicks_only_when_match_is_found_and_stops(self):
        controller = FakeController()
        engine = AutomationEngine(controller=controller)
        finished = threading.Event()
        engine.on_finished = lambda *args: finished.set()
        target = FishingTarget(path="unused.png", name="Bobber", enabled=True, id="target-1")
        settings = Settings(
            start_delay_ms=0, restore_cursor=False, fishing_confidence=85,
            fishing_scan_ms=100, fishing_cooldown_ms=1000, fishing_hold_ms=0,
        )

        class FakeMatcher:
            def __init__(self, _targets):
                pass

            def find(self, _screenshot, _confidence, should_stop=None):
                from pulseclick.fishing import FishingMatch
                return FishingMatch("target-1", "Bobber", 0.96, 30, 40, 20, 10)

        with patch("pulseclick.fishing.ImageMatcher", FakeMatcher), patch(
            "pulseclick.fishing.capture_virtual_screen",
            return_value=(Image.new("RGB", (100, 100)), (-10, 20)),
        ):
            self.assertTrue(engine.start_fishing([target], settings))
            self.assertTrue(controller.first_action.wait(2))
            engine.request_stop()
            self.assertTrue(finished.wait(2))
            engine.wait(1)

        self.assertEqual(controller.events, [("click", 30, 65, "left", 0)])
        self.assertFalse(engine.is_running)

    def test_transient_match_does_not_pass_two_frame_confirmation(self):
        from pulseclick.fishing import FishingMatch

        controller = FakeController()
        engine = AutomationEngine(controller=controller)
        finished = threading.Event()
        engine.on_finished = lambda *args: finished.set()
        target = FishingTarget(path="unused.png", enabled=True, id="target-1")

        class FakeMatcher:
            calls = 0

            def __init__(self, _targets):
                pass

            def find(self, _screenshot, _confidence, should_stop=None):
                FakeMatcher.calls += 1
                if FakeMatcher.calls == 1:
                    return FishingMatch("target-1", "Bobber", 0.96, 30, 40, 20, 10)
                return None

        settings = Settings(
            start_delay_ms=0, restore_cursor=False, fishing_scan_ms=1,
            fishing_confirmations=2, fishing_hold_ms=0,
        )
        with patch("pulseclick.fishing.ImageMatcher", FakeMatcher), patch(
            "pulseclick.fishing.capture_virtual_screen",
            return_value=(Image.new("RGB", (100, 100)), (0, 0)),
        ):
            self.assertTrue(engine.start_fishing([target], settings))
            self.assertFalse(controller.first_action.wait(0.08))
            engine.request_stop()
            self.assertTrue(finished.wait(2))
            engine.wait(1)

        self.assertGreaterEqual(FakeMatcher.calls, 2)
        self.assertEqual(controller.events, [])

    def test_stable_match_clicks_once_after_two_confirmations(self):
        from pulseclick.fishing import FishingMatch

        controller = FakeController()
        engine = AutomationEngine(controller=controller)
        finished = threading.Event()
        engine.on_finished = lambda *args: finished.set()
        target = FishingTarget(path="unused.png", enabled=True, id="target-1")

        class FakeMatcher:
            calls = 0

            def __init__(self, _targets):
                pass

            def find(self, _screenshot, _confidence, should_stop=None):
                FakeMatcher.calls += 1
                return FishingMatch("target-1", "Bobber", 0.96, 30, 40, 20, 10)

        settings = Settings(
            start_delay_ms=0, restore_cursor=False, fishing_scan_ms=1,
            fishing_confirmations=2, fishing_cooldown_ms=60000, fishing_hold_ms=0,
        )
        with patch("pulseclick.fishing.ImageMatcher", FakeMatcher), patch(
            "pulseclick.fishing.capture_virtual_screen",
            return_value=(Image.new("RGB", (100, 100)), (0, 0)),
        ):
            self.assertTrue(engine.start_fishing([target], settings))
            self.assertTrue(controller.first_action.wait(2))
            engine.request_stop()
            self.assertTrue(finished.wait(2))
            engine.wait(1)

        self.assertGreaterEqual(FakeMatcher.calls, 2)
        self.assertEqual(controller.events, [("click", 40, 45, "left", 0)])

    def test_no_match_means_no_click(self):
        controller = FakeController()
        engine = AutomationEngine(controller=controller)
        finished = threading.Event()
        engine.on_finished = lambda *args: finished.set()
        target = FishingTarget(path="unused.png", enabled=True)

        class FakeMatcher:
            def __init__(self, _targets):
                pass

            def find(self, _screenshot, _confidence, should_stop=None):
                return None

        with patch("pulseclick.fishing.ImageMatcher", FakeMatcher), patch(
            "pulseclick.fishing.capture_virtual_screen",
            return_value=(Image.new("RGB", (100, 100)), (0, 0)),
        ):
            self.assertTrue(engine.start_fishing(
                [target], Settings(start_delay_ms=0, restore_cursor=False, fishing_scan_ms=100),
            ))
            self.assertFalse(controller.first_action.wait(0.25))
            engine.request_stop()
            self.assertTrue(finished.wait(2))
        self.assertEqual(controller.events, [])


if __name__ == "__main__":
    unittest.main()
