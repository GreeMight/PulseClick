from __future__ import annotations

from types import SimpleNamespace
import time
import unittest

import customtkinter as ctk

from pulseclick.i18n import translate
from pulseclick.key_editor import KeyActionEditor
from pulseclick.models import Action, Settings


class KeyEditorTests(unittest.TestCase):
    def setUp(self):
        ctk.set_window_scaling(1.0)
        ctk.set_widget_scaling(1.0)
        self.root = ctk.CTk()
        self.root.withdraw()
        self.root.settings = Settings()
        self.root.editor_open = False
        self.root.t = lambda key, /, **values: translate("ru", key, **values)
        self.saved = []
        self.editor = KeyActionEditor(self.root, Action(kind="key"), self.saved.append)
        self.editor.update()

    def tearDown(self):
        if self.editor.winfo_exists():
            self.editor._close()
        time.sleep(0.12)
        self.root.update()
        self.root.destroy()

    @staticmethod
    def key(code, keysym):
        return SimpleNamespace(keycode=code, keysym=keysym)

    def test_records_unique_keys_and_saves_combo_timings(self):
        original_id = self.editor.original.id
        self.editor._listen_for_keys()
        for event in (
            self.key(17, "Control_L"), self.key(87, "w"),
            self.key(87, "w"), self.key(16, "Shift_L"),
        ):
            self.assertEqual(self.editor._capture_key(event), "break")
        self.editor._capture_key(self.key(0x77, "F8"))
        self.assertEqual(self.editor.key_codes, [17, 87, 16])
        self.assertIn("F8", self.editor.error_label.cget("text"))
        self.editor.name_var.set("Игровая комбинация")
        self.editor.hold_var.set("120")
        self.editor.gap_var.set("35")
        self.editor.repeats_var.set("4")
        self.editor.repeat_delay_var.set("500")
        self.editor._save()
        self.assertEqual(len(self.saved), 1)
        action = self.saved[0]
        self.assertEqual(action.id, original_id)
        self.assertEqual(action.key_sequence, [17, 87, 16])
        self.assertEqual(action.key_mode, "combo")
        self.assertEqual((action.hold_ms, action.key_gap_ms, action.repeats, action.repeat_delay_ms),
                         (120, 35, 4, 500))
        self.assertFalse(self.root.editor_open)

    def test_sequence_mode_and_validation_errors(self):
        self.editor._listen_for_keys()
        self.editor._capture_key(self.key(87, "w"))
        self.editor._capture_key(self.key(65, "a"))
        self.editor.mode_var.set(self.root.t("keys.sequence"))
        self.editor._mode_changed()
        self.assertEqual(self.editor.key_button.cget("text"), "W → A")
        self.editor.hold_var.set("not-a-number")
        self.editor._save()
        self.assertEqual(self.saved, [])
        self.assertEqual(self.editor.error_label.cget("text"), self.root.t("error.keys_number"))
        self.editor.hold_var.set("50")
        self.editor.key_codes.clear()
        self.editor.key_names.clear()
        self.editor._save()
        self.assertEqual(self.editor.error_label.cget("text"), self.root.t("error.keys_empty"))


if __name__ == "__main__":
    unittest.main()
