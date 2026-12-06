from __future__ import annotations

import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch

from pulseclick.battle import BattleObservation, BattleState
from pulseclick.engine import AutomationEngine
from pulseclick.models import Action, BattleConfig, Profile, Settings
from pulseclick.storage import load_profile, save_profile


class BattleStateTests(unittest.TestCase):
    def test_exploration_continues_without_marker(self):
        state = BattleState(BattleConfig(end_misses=3))
        decision = state.observe(False)
        self.assertFalse(decision.in_battle)
        self.assertFalse(decision.entered)
        self.assertIsNone(decision.auto_center)

    def test_auto_battle_is_clicked_only_once(self):
        state = BattleState(BattleConfig())
        entered = state.observe(True, (100, 200))
        self.assertTrue(entered.entered)
        self.assertEqual(entered.auto_center, (100, 200))
        for _ in range(5):
            decision = state.observe(True, (100, 200))
            self.assertTrue(decision.in_battle)
            self.assertIsNone(decision.auto_center)

    def test_short_marker_flicker_does_not_resume_exploration(self):
        state = BattleState(BattleConfig(end_misses=3))
        state.observe(True, (100, 200))
        self.assertTrue(state.observe(False).in_battle)
        self.assertTrue(state.observe(True).in_battle)
        self.assertEqual(state.missed_scans, 0)
        self.assertTrue(state.observe(False).in_battle)
        self.assertTrue(state.observe(False).in_battle)
        ended = state.observe(False)
        self.assertTrue(ended.exited)
        self.assertFalse(ended.in_battle)
        self.assertEqual(state.battles_completed, 1)

    def test_missing_auto_button_never_leaves_battle(self):
        state = BattleState(BattleConfig(end_misses=3))
        for _ in range(8):
            decision = state.observe(True)
            self.assertTrue(decision.in_battle)
            self.assertIsNone(decision.auto_center)
        self.assertFalse(state.auto_clicked)


class FakeController:
    def __init__(self):
        self.events = []

    def get_cursor_position(self):
        return 0, 0

    def set_cursor_position(self, x, y):
        self.events.append(("move", x, y))

    def click(self, x, y, button, hold_ms, wait):
        self.events.append(("click", x, y, button, hold_ms))

    def press_key(self, key_code, hold_ms, wait):
        self.events.append(("key", key_code))

    def press_keys(self, key_codes, mode, hold_ms, gap_ms, wait):
        self.events.append(("keys", tuple(key_codes)))


class ScriptedMonitor:
    def __init__(self, observations, on_empty):
        self.observations = iter(observations)
        self.on_empty = on_empty

    def scan(self, need_auto, should_stop):
        try:
            return next(self.observations)
        except StopIteration:
            self.on_empty()
            return BattleObservation(False)


class BattleEngineTests(unittest.TestCase):
    def test_engine_pauses_actions_clicks_auto_and_resumes_same_sequence(self):
        controller = FakeController()
        engine = AutomationEngine(controller=controller)
        finished = threading.Event()
        result = []
        battle_progress = []
        engine.on_finished = lambda *args: (result.append(args), finished.set())
        engine.on_battle_progress = lambda *args: battle_progress.append(args)
        monitor = ScriptedMonitor([
            BattleObservation(False),
            BattleObservation(True),
            BattleObservation(True, (50, 60)),
            BattleObservation(False),
            BattleObservation(False),
        ], engine.request_stop)
        config = BattleConfig(
            indicator_path="indicator.png", auto_path="auto.png", scan_ms=100,
            end_misses=1, battle_start_delay_ms=0, post_battle_delay_ms=0,
        )
        with patch("pulseclick.battle.ScreenBattleMonitor", return_value=monitor):
            self.assertTrue(engine.start_battle(
                [Action(kind="click", x=1, y=2)], config,
                Settings(interval_ms=0, start_delay_ms=0, restore_cursor=False),
            ))
            self.assertTrue(finished.wait(3), "Battle engine did not finish")
        self.assertEqual(result, [(3, True, None)])
        self.assertEqual(controller.events, [
            ("click", 1, 2, "left", 50),
            ("click", 50, 60, "left", 50),
            ("click", 1, 2, "left", 50),
        ])
        self.assertEqual(battle_progress[-1], (1, 3))


class BattleStorageTests(unittest.TestCase):
    def test_battle_configuration_round_trip_and_legacy_default(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "profile.json"
            config = BattleConfig(
                indicator_path="C:/assets/battle.png", auto_path="C:/assets/auto.png",
                confidence=92, scan_ms=475, end_misses=5,
                battle_start_delay_ms=650, post_battle_delay_ms=1200,
            )
            save_profile(Profile(battle_config=config), path)
            raw = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(raw["version"], 4)
            loaded = load_profile(path)
            self.assertEqual(loaded.battle_config, config)

            path.write_text(json.dumps({"version": 3, "actions": []}), encoding="utf-8")
            legacy = load_profile(path)
            self.assertEqual(legacy.battle_config, BattleConfig())


if __name__ == "__main__":
    unittest.main()
