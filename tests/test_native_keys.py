from __future__ import annotations

import unittest
from unittest.mock import patch

from pulseclick.native import (
    InputController, KEYEVENTF_EXTENDEDKEY, KEYEVENTF_KEYUP, KEYEVENTF_SCANCODE,
)


class NativeKeyTests(unittest.TestCase):
    def test_scan_code_flag_matches_the_win32_contract(self):
        # 0x0004 is KEYEVENTF_UNICODE; hardware scan codes require 0x0008.
        self.assertEqual(KEYEVENTF_SCANCODE, 0x0008)

    def test_w_uses_real_scan_code(self):
        with patch("pulseclick.native.user32.MapVirtualKeyW", return_value=0x11):
            event = InputController._key_input(ord("W"))
        self.assertEqual(event.type, 1)
        self.assertEqual(event.union.ki.wVk, ord("W"))
        self.assertEqual(event.union.ki.wScan, 0x11)
        self.assertEqual(event.union.ki.dwFlags, KEYEVENTF_SCANCODE)

    def test_extended_arrow_uses_extended_scan_code_flags(self):
        with patch("pulseclick.native.user32.MapVirtualKeyW", return_value=0xE04D):
            event = InputController._key_input(0x27, KEYEVENTF_KEYUP)
        self.assertEqual(event.union.ki.wScan, 0x4D)
        self.assertEqual(
            event.union.ki.dwFlags,
            KEYEVENTF_KEYUP | KEYEVENTF_SCANCODE | KEYEVENTF_EXTENDEDKEY,
        )

    def test_arrow_is_extended_even_without_high_byte_from_windows(self):
        with patch("pulseclick.native.user32.MapVirtualKeyW", return_value=0x4D):
            event = InputController._key_input(0x27)
        self.assertEqual(event.union.ki.wScan, 0x4D)
        self.assertTrue(event.union.ki.dwFlags & KEYEVENTF_EXTENDEDKEY)
        self.assertTrue(event.union.ki.dwFlags & KEYEVENTF_SCANCODE)

    def test_combo_releases_every_key_in_reverse_order_when_interrupted(self):
        controller = InputController()
        batches = []

        def capture(inputs):
            batches.append([
                (item.union.ki.wScan, bool(item.union.ki.dwFlags & KEYEVENTF_KEYUP))
                for item in inputs
            ])

        def interrupted_wait(_milliseconds):
            raise RuntimeError("stop")

        with patch.object(InputController, "_send", side_effect=capture), \
                patch("pulseclick.native.user32.MapVirtualKeyW", side_effect=lambda code, _mode: code):
            with self.assertRaisesRegex(RuntimeError, "stop"):
                controller.press_keys([17, 87, 16], "combo", 100, 0, interrupted_wait)
        self.assertEqual(batches, [
            [(17, False), (87, False), (16, False)],
            [(16, True), (87, True), (17, True)],
        ])


if __name__ == "__main__":
    unittest.main()
