from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from pulseclick.models import (
    DEFAULT_CAPTURE_HOTKEY, DEFAULT_START_HOTKEY, DEFAULT_STOP_HOTKEY,
    Action, FishingTarget, Profile, Settings,
)
from pulseclick.storage import load_profile, save_profile


class StorageTests(unittest.TestCase):
    def test_profile_round_trip(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "profile.json"
            profile = Profile(
                actions=[Action(x=-300, y=900, repeats=7), Action(kind="key", key_code=13, key_name="Enter")],
                settings=Settings(
                    interval_ms=42, cycles=9, infinite=False,
                    mini_widget_enabled=True, mini_x=800, mini_y=120,
                    window_opacity=67, window_image_path="C:/tmp/background.png",
                    capture_hotkey=ord("J"), capture_hotkey_name="J",
                ),
            )
            save_profile(profile, path)
            loaded = load_profile(path)
            self.assertEqual(loaded.actions[0].x, -300)
            self.assertEqual(loaded.actions[0].repeats, 7)
            self.assertEqual(loaded.actions[1].key_name, "Enter")
            self.assertEqual(loaded.settings.interval_ms, 42)
            self.assertEqual(loaded.settings.cycles, 9)
            self.assertTrue(loaded.settings.mini_widget_enabled)
            self.assertEqual((loaded.settings.mini_x, loaded.settings.mini_y), (800, 120))
            self.assertEqual(loaded.settings.window_opacity, 67)
            self.assertEqual(loaded.settings.window_image_path, "C:/tmp/background.png")
            self.assertEqual(loaded.settings.capture_hotkey_name, "J")

    def test_multi_key_modes_and_timings_round_trip(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "profile.json"
            profile = Profile(actions=[
                Action(
                    kind="key", key_codes=[17, 87], key_names=["Ctrl", "W"],
                    key_mode="combo", hold_ms=90, repeats=3, repeat_delay_ms=250,
                ),
                Action(
                    kind="key", key_codes=[87, 65, 83, 68], key_names=["W", "A", "S", "D"],
                    key_mode="sequence", key_gap_ms=75, hold_ms=40,
                ),
            ])
            save_profile(profile, path)
            loaded = load_profile(path)
            combo, sequence = loaded.actions
            self.assertEqual(combo.key_sequence, [17, 87])
            self.assertEqual(combo.key_labels, ["Ctrl", "W"])
            self.assertEqual(combo.display_name, "Ctrl + W")
            self.assertEqual((combo.hold_ms, combo.repeats, combo.repeat_delay_ms), (90, 3, 250))
            self.assertEqual(sequence.key_sequence, [87, 65, 83, 68])
            self.assertEqual(sequence.key_mode, "sequence")
            self.assertEqual(sequence.key_gap_ms, 75)
            self.assertEqual(sequence.display_name, "W → A → S → D")

    def test_legacy_single_key_and_reserved_codes_in_sequences(self):
        legacy = Action.from_dict({"kind": "key", "key_code": 87, "key_name": "W"})
        self.assertEqual(legacy.key_sequence, [87])
        self.assertEqual(legacy.key_labels, ["W"])
        filtered = Action.from_dict({
            "kind": "key", "key_codes": [17, 0x77, 87, 17],
            "key_names": ["Ctrl", "F8", "W", "Ctrl"], "key_mode": "combo",
        })
        self.assertEqual(filtered.key_sequence, [17, 87])
        self.assertEqual(filtered.key_labels, ["Ctrl", "W"])

    def test_malformed_profile_returns_safe_default(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "broken.json"
            path.write_text("not-json", encoding="utf-8")
            loaded = load_profile(path)
            self.assertEqual(loaded.actions, [])
            self.assertEqual(loaded.settings.interval_ms, 150)

    def test_reserved_hotkey_cannot_come_from_profile(self):
        action = Action.from_dict({"kind": "key", "key_code": 0x77, "key_name": "F8"})
        self.assertEqual(action.kind, "click")
        self.assertEqual(action.key_code, 0)

    def test_duplicate_hotkeys_fall_back_to_unique_defaults(self):
        settings = Settings.from_dict({
            "capture_hotkey": 90, "start_hotkey": 90, "stop_hotkey": 88,
        })
        self.assertEqual(settings.capture_hotkey, DEFAULT_CAPTURE_HOTKEY)
        self.assertEqual(settings.start_hotkey, DEFAULT_START_HOTKEY)
        self.assertEqual(settings.stop_hotkey, DEFAULT_STOP_HOTKEY)

    def test_custom_reserved_key_is_filtered_from_actions(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "profile.json"
            save_profile(Profile(
                actions=[Action(kind="key", key_code=ord("J"), key_name="J")],
                settings=Settings(capture_hotkey=ord("J"), capture_hotkey_name="J"),
            ), path)
            loaded = load_profile(path)
            self.assertEqual(loaded.actions[0].kind, "click")
            self.assertEqual(loaded.actions[0].key_code, 0)

    def test_pointer_and_fishing_targets_round_trip_with_five_item_limit(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "profile.json"
            targets = [FishingTarget(path=f"image-{index}.png", name=f"Image {index}") for index in range(7)]
            settings = Settings(fishing_confidence=91, fishing_scan_ms=450, fishing_cooldown_ms=1200)
            save_profile(Profile([Action(kind="pointer", button="middle")], settings, targets), path)
            loaded = load_profile(path)
            self.assertEqual(loaded.actions[0].kind, "pointer")
            self.assertEqual(loaded.actions[0].button, "middle")
            self.assertEqual(len(loaded.fishing_targets), 5)
            self.assertEqual(loaded.fishing_targets[4].name, "Image 4")
            self.assertEqual(loaded.settings.fishing_confidence, 91)
            self.assertEqual(loaded.settings.fishing_scan_ms, 450)
            self.assertEqual(loaded.settings.fishing_cooldown_ms, 1200)


    def test_last_known_good_backup_recovers_damaged_primary(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "profile.json"
            save_profile(Profile(settings=Settings(interval_ms=111)), path)
            save_profile(Profile(settings=Settings(interval_ms=222)), path)
            self.assertTrue(path.with_suffix(".bak").is_file())
            path.write_text("damaged", encoding="utf-8")
            recovered = load_profile(path)
            self.assertEqual(recovered.settings.interval_ms, 111)
            self.assertFalse(list(Path(directory).glob("*.tmp")))

    def test_damaged_current_profile_does_not_replace_valid_backup(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "profile.json"
            save_profile(Profile(settings=Settings(interval_ms=111)), path)
            save_profile(Profile(settings=Settings(interval_ms=222)), path)
            backup = path.with_suffix(".bak").read_bytes()
            path.write_text("broken", encoding="utf-8")
            save_profile(Profile(settings=Settings(interval_ms=333)), path)
            self.assertEqual(path.with_suffix(".bak").read_bytes(), backup)
            self.assertEqual(load_profile(path).settings.interval_ms, 333)


if __name__ == "__main__":
    unittest.main()
