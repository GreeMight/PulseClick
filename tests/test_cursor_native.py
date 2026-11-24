from __future__ import annotations

import os
from pathlib import Path
import tempfile
import unittest

from PIL import Image

from pulseclick.cursor_service import CURSOR_IDS, CursorManager, cursor_file
from pulseclick.models import Settings
from pulseclick.native import user32


class NativeCursorTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.old_path = os.environ.get("PULSECLICK_PROFILE_PATH")
        os.environ["PULSECLICK_PROFILE_PATH"] = str(Path(self.temp.name) / "profile.json")
        self.managers: list[CursorManager] = []

    def tearDown(self):
        for manager in self.managers:
            manager.restore()
        if self.old_path is None:
            os.environ.pop("PULSECLICK_PROFILE_PATH", None)
        else:
            os.environ["PULSECLICK_PROFILE_PATH"] = self.old_path
        self.temp.cleanup()

    def manager(self) -> CursorManager:
        manager = CursorManager()
        self.managers.append(manager)
        return manager

    def test_every_builtin_replaces_the_real_current_cursor_and_restores(self):
        for style in ("arrow", "crosshair", "circle", "diamond"):
            with self.subTest(style=style):
                manager = self.manager()
                settings = Settings(cursor_enabled=True, cursor_style=style, cursor_size=36)
                self.assertTrue(manager.apply(settings), manager.last_error)
                custom = manager._custom
                self.assertTrue(manager.active)
                self.assertIsNotNone(custom)
                self.assertEqual(user32.GetCursor(), custom)
                self.assertEqual(set(manager._originals), set(CURSOR_IDS))
                manager.restore()
                self.assertFalse(manager.active)
                self.assertNotEqual(user32.GetCursor(), custom)
                self.assertEqual(manager._originals, {})

    def test_uploaded_png_becomes_the_real_current_cursor(self):
        source = Path(self.temp.name) / "cursor.png"
        Image.new("RGBA", (64, 32), (103, 232, 249, 230)).save(source)
        manager = self.manager()
        settings = Settings(
            cursor_enabled=True, cursor_style="custom",
            cursor_custom_path=str(source), cursor_size=40,
        )
        self.assertTrue(manager.apply(settings), manager.last_error)
        custom = manager._custom
        self.assertEqual(user32.GetCursor(), custom)
        manager.restore()
        self.assertNotEqual(user32.GetCursor(), custom)

    def test_system_scheme_reset_recovers_after_original_handles_are_lost(self):
        manager = self.manager()
        settings = Settings(cursor_enabled=True, cursor_style="diamond", cursor_size=36)
        self.assertTrue(manager.apply(settings), manager.last_error)
        custom = manager._custom
        for original in manager._originals.values():
            user32.DestroyCursor(original)
        manager._originals.clear()
        manager.reset_to_system_scheme()
        self.assertFalse(manager.active)
        self.assertNotEqual(user32.GetCursor(), custom)

    def test_cur_file_contains_transparency_mask(self):
        path = cursor_file(Settings(cursor_style="arrow", cursor_size=36))
        data = path.read_bytes()
        width, height = data[6], data[7]
        xor_size = width * height * 4
        xor = data[62:62 + xor_size]
        mask = data[62 + xor_size:]
        self.assertTrue(mask)
        self.assertTrue(any(mask), "Transparent pixels must be present in the AND mask")
        self.assertTrue(any(alpha == 0 for alpha in xor[3::4]))
        self.assertTrue(any(alpha == 255 for alpha in xor[3::4]))


if __name__ == "__main__":
    unittest.main()
