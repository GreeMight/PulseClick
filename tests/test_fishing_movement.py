from __future__ import annotations

import threading
import time
import unittest
from unittest.mock import patch

from PIL import Image

from pulseclick.engine import AutomationEngine
from pulseclick.fishing import FishingMatch
from pulseclick.models import FishingTarget, Settings
from tests.test_engine import FakeController


def wait_until(predicate, timeout=2.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(0.01)
    return bool(predicate())


class FishingMovementSettingsTests(unittest.TestCase):
    def test_defaults_preserve_legacy_click_behavior(self):
        settings = Settings.from_dict({})
        self.assertFalse(settings.fishing_move_enabled)
        self.assertTrue(settings.fishing_move_steer)
        self.assertEqual(settings.fishing_interaction_mode, "click")
        self.assertEqual(settings.fishing_move_forward_key, ord("W"))
        self.assertEqual(settings.fishing_interact_key, ord("E"))

    def test_movement_settings_round_trip_and_validation(self):
        source = Settings(
            fishing_move_enabled=True, fishing_move_steer=False,
            fishing_move_forward_key=ord("I"), fishing_move_forward_name="I",
            fishing_move_left_key=ord("J"), fishing_move_left_name="J",
            fishing_move_right_key=ord("L"), fishing_move_right_name="L",
            fishing_move_pulse_ms=400, fishing_move_duration_ms=3500,
            fishing_move_deadzone=18, fishing_interaction_mode="key_click",
            fishing_interact_key=ord("P"), fishing_interact_name="P",
        )
        loaded = Settings.from_dict(source.to_dict())
        self.assertEqual(loaded, source)

        invalid = Settings.from_dict({
            "fishing_move_forward_key": 27, "fishing_move_pulse_ms": 1,
            "fishing_move_duration_ms": 999999, "fishing_move_deadzone": 90,
            "fishing_interaction_mode": "unknown",
        })
        self.assertEqual(invalid.fishing_move_forward_key, 87)
        self.assertEqual(invalid.fishing_move_pulse_ms, 50)
        self.assertEqual(invalid.fishing_move_duration_ms, 60000)
        self.assertEqual(invalid.fishing_move_deadzone, 45)
        self.assertEqual(invalid.fishing_interaction_mode, "click")

    def test_steering_uses_target_position_and_deadzone(self):
        settings = Settings(fishing_move_deadzone=12)
        keys = AutomationEngine._fishing_movement_keys
        self.assertEqual(keys(settings, 50, 100), [87])
        self.assertEqual(keys(settings, 10, 100), [87, 65])
        self.assertEqual(keys(settings, 90, 100), [87, 68])
        settings.fishing_move_steer = False
        self.assertEqual(keys(settings, 10, 100), [87])


class FishingMovementEngineTests(unittest.TestCase):
    def setUp(self):
        self.controller = FakeController()
        self.engine = AutomationEngine(controller=self.controller)
        self.finished = threading.Event()
        self.result = []
        self.engine.on_finished = lambda *args: (self.result.append(args), self.finished.set())
        self.target = FishingTarget(path="unused.png", id="move-target", group_id="move-group")

    def run_with(self, settings, matcher, ready):
        with patch("pulseclick.fishing.ImageMatcher", matcher), patch(
            "pulseclick.fishing.capture_virtual_screen",
            return_value=(Image.new("RGB", (100, 100)), (0, 0)),
        ):
            self.assertTrue(self.engine.start_fishing([self.target], settings))
            self.assertTrue(wait_until(ready), f"No expected input: {self.controller.events}")
            self.engine.request_stop()
            self.assertTrue(self.finished.wait(2))
            self.engine.wait(1)
        self.assertFalse(self.engine.is_running)
        self.assertIsNone(self.result[0][2])

    def test_short_pulses_reacquire_then_press_interaction_without_click(self):
        class Matcher:
            def __init__(self, _targets):
                pass

            def find(self, _screenshot, _confidence, should_stop=None):
                return FishingMatch("move-target", "Shop", 0.98, 40, 40, 20, 20, group_id="move-group")

        settings = Settings(
            start_delay_ms=0, restore_cursor=False, fishing_scan_ms=100,
            fishing_confirmations=1, fishing_cooldown_ms=60000, fishing_hold_ms=0,
            fishing_move_enabled=True, fishing_move_duration_ms=500,
            fishing_move_pulse_ms=200, fishing_interaction_mode="key",
        )
        self.run_with(settings, Matcher, lambda: any(e[0] == "key" for e in self.controller.events))
        pulses = [event for event in self.controller.events if event[0] == "keys"]
        self.assertEqual([event[3] for event in pulses], [200, 200, 100])
        self.assertTrue(all(event[1] == (87,) for event in pulses))
        self.assertIn(("key", 69, 0), self.controller.events)
        self.assertFalse(any(event[0] == "click" for event in self.controller.events))
        self.assertEqual(self.result[0][0], 1)

    def test_key_and_click_mode_preserves_absolute_roi_coordinates(self):
        class Matcher:
            def __init__(self, _targets):
                pass

            def find(self, _screenshot, _confidence, should_stop=None):
                return FishingMatch("move-target", "Shop", 0.98, 20, 10, 20, 10, group_id="move-group")

        settings = Settings(
            start_delay_ms=0, restore_cursor=False, fishing_scan_ms=100,
            fishing_confirmations=1, fishing_cooldown_ms=60000, fishing_hold_ms=0,
            fishing_move_enabled=True, fishing_move_duration_ms=0,
            fishing_interaction_mode="key_click",
            fishing_region_x=10, fishing_region_y=20,
            fishing_region_width=90, fishing_region_height=80,
        )
        self.run_with(settings, Matcher, lambda: any(e[0] == "click" for e in self.controller.events))
        self.assertEqual(self.controller.events[0], ("key", 69, 0))
        self.assertEqual(self.controller.events[1], ("click", 40, 35, "left", 0))

    def test_losing_target_restarts_approach_instead_of_spending_elapsed_time(self):
        class Matcher:
            calls = 0

            def __init__(self, _targets):
                pass

            def find(self, _screenshot, _confidence, should_stop=None):
                Matcher.calls += 1
                if Matcher.calls == 2:
                    return None
                return FishingMatch("move-target", "Shop", 0.98, 40, 40, 20, 20, group_id="move-group")

        settings = Settings(
            start_delay_ms=0, restore_cursor=False, fishing_scan_ms=100,
            fishing_confirmations=1, fishing_cooldown_ms=60000, fishing_hold_ms=0,
            fishing_move_enabled=True, fishing_move_duration_ms=400,
            fishing_move_pulse_ms=200, fishing_interaction_mode="key",
        )
        self.run_with(settings, Matcher, lambda: any(e[0] == "key" for e in self.controller.events))
        pulses = [event for event in self.controller.events if event[0] == "keys"]
        self.assertEqual([event[3] for event in pulses], [200, 200, 200])

    def test_stop_during_long_pulse_never_performs_interaction(self):
        class Matcher:
            def __init__(self, _targets):
                pass

            def find(self, _screenshot, _confidence, should_stop=None):
                return FishingMatch("move-target", "Shop", 0.98, 40, 40, 20, 20, group_id="move-group")

        settings = Settings(
            start_delay_ms=0, restore_cursor=False, fishing_scan_ms=100,
            fishing_confirmations=1, fishing_move_enabled=True,
            fishing_move_duration_ms=60000, fishing_move_pulse_ms=2000,
            fishing_interaction_mode="key_click",
        )
        self.run_with(settings, Matcher, lambda: bool(self.controller.events))
        self.assertEqual(len(self.controller.events), 1)
        self.assertEqual(self.controller.events[0][0], "keys")
        self.assertEqual(self.result[0][0], 0)
        self.assertTrue(self.result[0][1])


if __name__ == "__main__":
    unittest.main()
