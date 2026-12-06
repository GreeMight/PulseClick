from __future__ import annotations

import threading
import time
import unittest

from pulseclick.engine import AutomationEngine
from pulseclick.models import Action, Settings


class FakeController:
    def __init__(self) -> None:
        self.events: list[tuple] = []
        self.first_action = threading.Event()

    def get_cursor_position(self) -> tuple[int, int]:
        return 11, 22

    def set_cursor_position(self, x: int, y: int) -> None:
        self.events.append(("move", x, y))

    def click(self, x: int, y: int, button: str, hold_ms: int, wait) -> None:
        self.events.append(("click", x, y, button, hold_ms))
        self.first_action.set()
        wait(hold_ms)

    def press_key(self, key_code: int, hold_ms: int, wait) -> None:
        self.events.append(("key", key_code, hold_ms))
        self.first_action.set()
        wait(hold_ms)

    def press_keys(self, key_codes, mode: str, hold_ms: int, gap_ms: int, wait) -> None:
        self.events.append(("keys", tuple(key_codes), mode, hold_ms, gap_ms))
        self.first_action.set()
        wait(hold_ms)


class EngineTests(unittest.TestCase):
    def run_engine(self, actions, settings, controller=None):
        controller = controller or FakeController()
        engine = AutomationEngine(controller=controller)
        finished = threading.Event()
        self.result = None

        def on_finished(completed, stopped, error):
            self.result = (completed, stopped, error)
            finished.set()

        engine.on_finished = on_finished
        self.assertTrue(engine.start(actions, settings))
        self.assertTrue(finished.wait(3), "Engine did not finish")
        return controller, self.result

    def test_clicks_and_keys_are_strictly_sequential(self):
        actions = [
            Action(kind="click", x=100, y=200, repeats=2),
            Action(kind="key", key_code=ord("A"), key_name="A", repeats=1),
        ]
        controller, result = self.run_engine(
            actions, Settings(interval_ms=0, cycles=2, start_delay_ms=0, restore_cursor=False)
        )
        self.assertEqual(result, (6, False, None))
        kinds = [event[0] for event in controller.events]
        self.assertEqual(kinds, ["click", "click", "key", "click", "click", "key"])

    def test_disabled_actions_do_not_start(self):
        engine = AutomationEngine(controller=FakeController())
        self.assertFalse(engine.start([Action(enabled=False)], Settings()))

    def test_pointer_action_uses_current_position_every_time(self):
        controller, result = self.run_engine(
            [Action(kind="pointer", button="right", repeats=2)],
            Settings(interval_ms=0, cycles=1, start_delay_ms=0, restore_cursor=False),
        )
        self.assertEqual(result, (2, False, None))
        self.assertEqual(controller.events, [
            ("click", 11, 22, "right", 50),
            ("click", 11, 22, "right", 50),
        ])

    def test_combo_and_sequence_pass_all_keys_and_timings(self):
        for mode in ("combo", "sequence"):
            with self.subTest(mode=mode):
                controller, result = self.run_engine(
                    [Action(
                        kind="key", key_codes=[17, 87, 16], key_names=["Ctrl", "W", "Shift"],
                        key_mode=mode, hold_ms=80, key_gap_ms=25,
                    )],
                    Settings(interval_ms=0, start_delay_ms=0, restore_cursor=False),
                )
                self.assertEqual(result, (1, False, None))
                self.assertEqual(controller.events, [
                    ("keys", (17, 87, 16), mode, 80, 25),
                ])

    def test_repeat_delay_is_applied_between_key_repetitions(self):
        controller = FakeController()
        engine = AutomationEngine(controller=controller)
        waits = []
        original_wait = engine._wait

        def tracked_wait(milliseconds):
            waits.append(milliseconds)
            return original_wait(milliseconds)

        engine._wait = tracked_wait
        finished = threading.Event()
        result = []
        engine.on_finished = lambda *args: (result.append(args), finished.set())
        self.assertTrue(engine.start(
            [Action(
                kind="key", key_codes=[17, 87], key_mode="combo",
                hold_ms=70, repeats=2, repeat_delay_ms=125,
            )],
            Settings(interval_ms=10, start_delay_ms=0, restore_cursor=False),
        ))
        self.assertTrue(finished.wait(3))
        self.assertEqual(result, [(2, False, None)])
        self.assertEqual(waits, [70, 125, 10, 70, 10])

    def test_stop_interrupts_long_interval(self):
        controller = FakeController()
        engine = AutomationEngine(controller=controller)
        finished = threading.Event()
        engine.on_finished = lambda *args: finished.set()
        self.assertTrue(engine.start(
            [Action(repeats=100)],
            Settings(interval_ms=5000, start_delay_ms=0, restore_cursor=False),
        ))
        self.assertTrue(controller.first_action.wait(1))
        engine.stop()
        self.assertTrue(finished.wait(2))
        engine.wait(1)
        self.assertFalse(engine.is_running)
        self.assertEqual(len(controller.events), 1)

    def test_cursor_is_restored_after_finish(self):
        controller, result = self.run_engine(
            [Action(x=500, y=600)],
            Settings(interval_ms=0, start_delay_ms=0, restore_cursor=True),
        )
        self.assertEqual(result, (1, False, None))
        self.assertEqual(controller.events[-1], ("move", 11, 22))

    def test_infinite_mode_stops_cleanly(self):
        controller = FakeController()
        engine = AutomationEngine(controller=controller)
        engine.start(
            [Action(kind="key", key_code=ord("B"))],
            Settings(interval_ms=0, infinite=True, start_delay_ms=0, restore_cursor=False),
        )
        self.assertTrue(controller.first_action.wait(1))
        engine.stop()
        engine.wait(2)
        self.assertFalse(engine.is_running)
        self.assertGreaterEqual(len(controller.events), 1)


    def test_running_scenario_owns_an_immutable_key_list_snapshot(self):
        controller = FakeController()
        engine = AutomationEngine(controller=controller)
        action = Action(
            kind="key", key_codes=[17, 87], key_names=["Ctrl", "W"],
            key_mode="combo", hold_ms=10,
        )
        self.assertTrue(engine.start(
            [action], Settings(infinite=True, interval_ms=100, start_delay_ms=0, restore_cursor=False),
        ))
        self.assertTrue(controller.first_action.wait(1))
        action.key_codes[0] = 65
        action.key_names[0] = "Changed"
        engine.stop()
        engine.wait(2)
        self.assertEqual(controller.events[0], ("keys", (17, 87), "combo", 10, 50))


if __name__ == "__main__":
    unittest.main()
