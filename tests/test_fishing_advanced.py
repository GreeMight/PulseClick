from __future__ import annotations

import json
from pathlib import Path
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

import cv2
import numpy as np
from PIL import Image

from pulseclick.engine import AutomationEngine
from pulseclick.fishing import FishingMatch, ImageMatcher
from pulseclick.models import FishingTarget, Profile, Settings
from pulseclick.storage import load_profile, save_profile
from tests.test_engine import FakeController


class AdvancedImageMatcherTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.temp.cleanup()

    def save_target(self, image: Image.Image, name: str, group_id: str = "group-1") -> FishingTarget:
        path = Path(self.temp.name) / f"{name}.png"
        image.save(path)
        return FishingTarget(
            path=str(path), name=name, group_id=group_id,
            group_name=name.split("-")[0],
        )

    def test_uniform_and_local_brightness_changes_are_supported(self):
        rng = np.random.default_rng(671)
        fragment = rng.integers(15, 210, size=(48, 64, 3), dtype=np.uint8)
        template = Image.fromarray(fragment)
        target = self.save_target(template, "lighting")
        for local in (False, True):
            with self.subTest(local=local):
                scene = np.full((150, 210, 3), 18, dtype=np.uint8)
                changed = fragment.astype(np.int16)
                if local:
                    changed += np.linspace(0, 52, fragment.shape[1], dtype=np.int16)[None, :, None]
                else:
                    changed += 45
                scene[55:103, 90:154] = np.clip(changed, 0, 255).astype(np.uint8)
                matcher = ImageMatcher([target])
                matcher.brightness_tolerance = 70
                match = matcher.find(Image.fromarray(scene), 85)
                self.assertIsNotNone(match)
                self.assertEqual(match.center, (122, 79))

    def test_similar_colors_do_not_override_a_different_contour(self):
        template_pixels = np.full((64, 64, 3), (25, 85, 180), dtype=np.uint8)
        cv2.circle(template_pixels, (32, 32), 18, (235, 240, 245), 5)
        other_pixels = np.full((64, 64, 3), (25, 85, 180), dtype=np.uint8)
        cv2.rectangle(other_pixels, (7, 27), (57, 37), (235, 240, 245), -1)
        target = self.save_target(Image.fromarray(template_pixels), "circle")
        matcher = ImageMatcher([target])
        self.assertIsNone(matcher.find(Image.fromarray(other_pixels), 95))

    def test_variants_of_one_group_are_alternatives_not_requirements(self):
        rng = np.random.default_rng(909)
        missing = Image.fromarray(rng.integers(0, 256, size=(35, 45, 3), dtype=np.uint8))
        present_pixels = rng.integers(0, 256, size=(42, 54, 3), dtype=np.uint8)
        present = Image.fromarray(present_pixels)
        scene = Image.new("RGB", (180, 160), (20, 24, 28))
        scene.paste(present, (80, 60))
        targets = [
            self.save_target(missing, "shared-missing", "shared"),
            self.save_target(present, "shared-present", "shared"),
        ]
        match = ImageMatcher(targets).find(scene, 90)
        self.assertIsNotNone(match)
        self.assertEqual(match.name, "shared-present")
        self.assertEqual(match.group_id, "shared")

    def test_orb_is_a_real_fallback_and_can_be_disabled(self):
        rng = np.random.default_rng(7331)
        template = Image.fromarray(rng.integers(0, 256, size=(70, 90, 3), dtype=np.uint8))
        resized = template.resize((144, 112), Image.Resampling.LANCZOS)
        scene = Image.new("RGB", (280, 220), (18, 22, 26))
        scene.paste(resized, (70, 50))
        target = self.save_target(template, "features")
        matcher = ImageMatcher([target])
        with patch.object(ImageMatcher, "_match_regions_at_scale", return_value=None):
            match = matcher.find(scene, 80)
            self.assertIsNotNone(match)
            self.assertEqual(match.group_id, "group-1")
            self.assertLess(abs(match.center[0] - 142), 12)
            self.assertLess(abs(match.center[1] - 106), 12)
            matcher.orb_enabled = False
            self.assertIsNone(matcher.find(scene, 80))


class AdvancedFishingEngineTests(unittest.TestCase):
    def make_engine(self):
        controller = FakeController()
        engine = AutomationEngine(controller=controller)
        finished = threading.Event()
        engine.on_finished = lambda *args: finished.set()
        return controller, engine, finished

    def test_roi_crop_restores_absolute_click_coordinates(self):
        controller, engine, finished = self.make_engine()
        target = FishingTarget(path="unused.png", id="roi-target")

        class FakeMatcher:
            sizes = []

            def __init__(self, _targets):
                pass

            def find(self, screenshot, _confidence, should_stop=None):
                FakeMatcher.sizes.append(screenshot.size)
                return FishingMatch("roi-target", "ROI", 0.98, 20, 10, 20, 10)

        settings = Settings(
            start_delay_ms=0, restore_cursor=False, fishing_confirmations=1,
            fishing_region_x=-60, fishing_region_y=-20,
            fishing_region_width=100, fishing_region_height=80,
        )
        with patch("pulseclick.fishing.ImageMatcher", FakeMatcher), patch(
            "pulseclick.fishing.capture_virtual_screen",
            return_value=(Image.new("RGB", (200, 150)), (-100, -50)),
        ):
            self.assertTrue(engine.start_fishing([target], settings))
            self.assertTrue(controller.first_action.wait(2))
            engine.request_stop()
            self.assertTrue(finished.wait(2))
        self.assertEqual(FakeMatcher.sizes[0], (100, 80))
        self.assertEqual(controller.events[0], ("click", -30, -5, "left", 50))

    def test_object_outside_roi_never_clicks(self):
        controller, engine, finished = self.make_engine()
        with tempfile.TemporaryDirectory() as directory:
            rng = np.random.default_rng(818)
            fragment = Image.fromarray(rng.integers(0, 256, size=(30, 40, 3), dtype=np.uint8))
            path = Path(directory) / "outside.png"
            fragment.save(path)
            scene = Image.new("RGB", (220, 150), (20, 24, 28))
            scene.paste(fragment, (10, 20))
            settings = Settings(
                start_delay_ms=0, restore_cursor=False, fishing_confirmations=1,
                fishing_scan_ms=100, fishing_orb=False,
                fishing_region_x=120, fishing_region_y=0,
                fishing_region_width=80, fishing_region_height=100,
            )
            with patch("pulseclick.fishing.capture_virtual_screen", return_value=(scene, (0, 0))):
                self.assertTrue(engine.start_fishing(
                    [FishingTarget(path=str(path))], settings,
                ))
                self.assertFalse(controller.first_action.wait(0.35))
                engine.request_stop()
                self.assertTrue(finished.wait(2))
        self.assertEqual(controller.events, [])

    def test_position_jump_restarts_frame_confirmation(self):
        controller, engine, finished = self.make_engine()
        target = FishingTarget(path="unused.png", id="moving")

        class FakeMatcher:
            calls = 0

            def __init__(self, _targets):
                pass

            def find(self, _screenshot, _confidence, should_stop=None):
                FakeMatcher.calls += 1
                x = 10 if FakeMatcher.calls == 1 else 90
                return FishingMatch("moving", "Moving", 0.97, x, 100, 20, 20)

        settings = Settings(
            start_delay_ms=0, restore_cursor=False, fishing_scan_ms=1,
            fishing_confirmations=3, fishing_cooldown_ms=60000,
        )
        with patch("pulseclick.fishing.ImageMatcher", FakeMatcher), patch(
            "pulseclick.fishing.capture_virtual_screen",
            return_value=(Image.new("RGB", (180, 180)), (0, 0)),
        ):
            engine.start_fishing([target], settings)
            self.assertTrue(controller.first_action.wait(2))
            engine.request_stop()
            self.assertTrue(finished.wait(2))
        self.assertGreaterEqual(FakeMatcher.calls, 4)
        self.assertEqual(len(controller.events), 1)
        self.assertEqual(controller.events[0][:3], ("click", 100, 110))

    def test_group_variants_share_cooldown(self):
        controller, engine, finished = self.make_engine()
        targets = [
            FishingTarget(path="one.png", id="one", group_id="same"),
            FishingTarget(path="two.png", id="two", group_id="same"),
        ]

        class FakeMatcher:
            calls = 0

            def __init__(self, _targets):
                pass

            def find(self, _screenshot, _confidence, should_stop=None):
                FakeMatcher.calls += 1
                target_id = "one" if FakeMatcher.calls % 2 else "two"
                return FishingMatch(target_id, "Shared", 0.97, 20, 20, 20, 20, group_id="same")

        settings = Settings(
            start_delay_ms=0, restore_cursor=False, fishing_scan_ms=1,
            fishing_confirmations=1, fishing_cooldown_ms=60000, fishing_hold_ms=0,
        )
        with patch("pulseclick.fishing.ImageMatcher", FakeMatcher), patch(
            "pulseclick.fishing.capture_virtual_screen",
            return_value=(Image.new("RGB", (100, 100)), (0, 0)),
        ):
            engine.start_fishing(targets, settings)
            self.assertTrue(controller.first_action.wait(2))
            time.sleep(0.08)
            engine.request_stop()
            self.assertTrue(finished.wait(2))
        self.assertGreater(FakeMatcher.calls, 2)
        self.assertEqual(len(controller.events), 1)

    def test_disabled_group_does_not_start(self):
        _controller, engine, _finished = self.make_engine()
        target = FishingTarget(path="unused.png", group_enabled=False)
        self.assertFalse(engine.start_fishing([target], Settings()))


class FishingStorageMigrationTests(unittest.TestCase):
    def test_legacy_flat_targets_move_to_first_group(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "profile.json"
            path.write_text(json.dumps({
                "version": 4,
                "fishing_targets": [
                    {"path": f"{index}.png", "name": f"Old {index}"}
                    for index in range(5)
                ],
            }), encoding="utf-8")
            loaded = load_profile(path)
            self.assertEqual(len(loaded.fishing_targets), 5)
            self.assertEqual({target.group_id for target in loaded.fishing_targets}, {"group-1"})
            self.assertTrue(all(target.group_enabled for target in loaded.fishing_targets))

    def test_five_groups_of_five_are_the_hard_limit(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "profile.json"
            targets = [
                FishingTarget(
                    path=f"{group}-{sample}.png", group_id=f"group-{group}",
                    group_name=f"Group {group}",
                )
                for group in range(6) for sample in range(6)
            ]
            save_profile(Profile(fishing_targets=targets), path)
            raw = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(raw["version"], 5)
            loaded = load_profile(path)
            self.assertEqual(len(loaded.fishing_targets), 25)
            self.assertEqual(len({target.group_id for target in loaded.fishing_targets}), 5)
            for group_id in {target.group_id for target in loaded.fishing_targets}:
                self.assertEqual(sum(target.group_id == group_id for target in loaded.fishing_targets), 5)

    def test_new_settings_are_validated_and_preserved(self):
        settings = Settings.from_dict({
            "fishing_confirmations": 5, "fishing_brightness": 63,
            "fishing_orb": False, "fishing_region_x": -1920,
            "fishing_region_y": 40, "fishing_region_width": 800,
            "fishing_region_height": 600,
        })
        self.assertEqual(settings.fishing_confirmations, 5)
        self.assertEqual(settings.fishing_brightness, 63)
        self.assertFalse(settings.fishing_orb)
        self.assertEqual(
            (settings.fishing_region_x, settings.fishing_region_y,
             settings.fishing_region_width, settings.fishing_region_height),
            (-1920, 40, 800, 600),
        )


if __name__ == "__main__":
    unittest.main()
