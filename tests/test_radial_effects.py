from __future__ import annotations

import unittest

from pulseclick.radial_effects import render_ripple


class RadialEffectTests(unittest.TestCase):
    def test_ripple_frames_are_transparent_and_contain_visible_rings(self):
        for progress in (0.0, 0.5, 0.95):
            with self.subTest(progress=progress):
                image = render_ripple(progress)
                self.assertEqual(image.size, (132, 132))
                self.assertEqual(image.mode, "RGBA")
                self.assertEqual(image.getpixel((0, 0)), (1, 2, 3, 0))
                self.assertGreater(image.getchannel("A").getextrema()[1], 0)
                self.assertTrue(set(image.getchannel("A").tobytes()).issubset({0, 255}))

    def test_ripple_is_clamped_and_changes_over_time(self):
        first = render_ripple(-1.0)
        last = render_ripple(2.0)
        self.assertEqual(first.tobytes(), render_ripple(0.0).tobytes())
        self.assertEqual(last.tobytes(), render_ripple(1.0).tobytes())
        self.assertNotEqual(first.tobytes(), last.tobytes())


if __name__ == "__main__":
    unittest.main()
