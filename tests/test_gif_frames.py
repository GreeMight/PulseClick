from __future__ import annotations

from pathlib import Path
import tempfile
import unittest

from PIL import Image

from pulseclick.gif_frames import (
    GifTooLongError,
    MAX_GIF_FRAMES,
    load_mini_image_frames,
    sample_gif_timeline,
)


class GifFrameTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def save_gif(self, name, frames, durations, **options):
        path = self.root / name
        frames[0].save(
            path, save_all=True, append_images=frames[1:], duration=durations,
            loop=0, optimize=False, **options,
        )
        return path

    def test_static_image_keeps_single_frame_contract(self):
        path = self.root / "static.png"
        Image.new("RGBA", (20, 10), (10, 20, 30, 255)).save(path)
        frames, durations = load_mini_image_frames(path)
        self.assertEqual(len(frames), 1)
        self.assertEqual(durations, [])
        self.assertEqual(frames[0].getpixel((0, 0)), (10, 20, 30, 255))

    def test_gif_preserves_frame_content_and_individual_durations(self):
        frames = [Image.new("RGBA", (12, 12), color) for color in (
            (255, 0, 0, 255), (0, 255, 0, 255), (0, 0, 255, 255),
        )]
        path = self.save_gif("timing.gif", frames, [80, 120, 200])
        loaded, durations = load_mini_image_frames(path)
        self.assertEqual(durations, [80, 120, 200])
        self.assertEqual([frame.getpixel((5, 5))[:3] for frame in loaded], [
            (255, 0, 0), (0, 255, 0), (0, 0, 255),
        ])

    def test_zero_duration_uses_safe_default(self):
        frames = [Image.new("RGB", (8, 8), color) for color in ("red", "blue")]
        path = self.save_gif("zero.gif", frames, [0, 0])
        _loaded, durations = load_mini_image_frames(path)
        self.assertEqual(durations, [100, 100])

    def test_gif_longer_than_five_seconds_is_rejected(self):
        frames = [Image.new("RGB", (8, 8), color) for color in ("red", "green", "blue")]
        path = self.save_gif("long.gif", frames, [2000, 2000, 2000])
        with self.assertRaises(GifTooLongError) as caught:
            load_mini_image_frames(path)
        self.assertGreaterEqual(caught.exception.duration_ms, 6000)

    def test_uniform_sampling_caps_frames_without_shortening_cycle(self):
        frames = [Image.new("RGBA", (4, 4), (index, 0, 0, 255)) for index in range(120)]
        durations = [40] * 120
        sampled, sampled_durations = sample_gif_timeline(frames, durations)
        self.assertEqual(len(sampled), MAX_GIF_FRAMES)
        self.assertEqual(len(sampled_durations), MAX_GIF_FRAMES)
        self.assertEqual(sum(sampled_durations), 4800)
        self.assertTrue(all(duration > 0 for duration in sampled_durations))

    def test_disposal_does_not_accumulate_previous_frames(self):
        palette = [0, 0, 0, 255, 0, 0, 0, 255, 0, 0, 0, 255] + [0, 0, 0] * 252
        frames = []
        for pixels in (1, 2, 3):
            frame = Image.new("P", (12, 12), 0 if pixels != 1 else 1)
            frame.putpalette(palette)
            if pixels != 1:
                for x in range(3, 9):
                    for y in range(3, 9):
                        frame.putpixel((x, y), pixels)
            frames.append(frame)
        path = self.save_gif("disposal.gif", frames, [100, 100, 100], transparency=0, disposal=2)
        loaded, _durations = load_mini_image_frames(path)
        self.assertEqual(loaded[1].getpixel((5, 5))[:3], (0, 255, 0))
        self.assertEqual(loaded[1].getpixel((0, 0))[3], 0)
        self.assertEqual(loaded[2].getpixel((5, 5))[:3], (0, 0, 255))
        self.assertEqual(loaded[2].getpixel((0, 0))[3], 0)


if __name__ == "__main__":
    unittest.main()
