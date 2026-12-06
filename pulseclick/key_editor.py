"""Record and configure simultaneous or timed multi-key actions."""
from __future__ import annotations

import customtkinter as ctk

from .models import Action
from .theme import (
    BORDER, FONT, LAVENDER, MUTED, PANEL, PANEL_ALT, PURPLE, PURPLE_HOVER,
    RED, ROW_HOVER, TEXT, friendly_key_name,
)


class KeyActionEditor(ctk.CTkToplevel):
    def __init__(self, master, action: Action | None, on_save) -> None:
        super().__init__(master)
        self.master_app = master
        self.original = action
        self.on_save = on_save
        source = action or Action(kind="key")
        self.key_codes = source.key_sequence
        self.key_names = source.key_labels
        self.recording = False
        self.master_app.editor_open = True

        self.title(self.master_app.t("keys.title"))
        self.geometry("560x720")
        self.resizable(True, True)
        self.configure(fg_color=PANEL)
        self.transient(master)
        self.protocol("WM_DELETE_WINDOW", self._close)

        self.name_var = ctk.StringVar(value=source.name)
        self.hold_var = ctk.StringVar(value=str(source.hold_ms))
        self.gap_var = ctk.StringVar(value=str(source.key_gap_ms))
        self.repeats_var = ctk.StringVar(value=str(source.repeats))
        self.repeat_delay_var = ctk.StringVar(value=str(source.repeat_delay_ms))
        self.mode_var = ctk.StringVar(value=self.master_app.t(
            "keys.sequence" if source.key_mode == "sequence" else "keys.combo"
        ))

        body = ctk.CTkScrollableFrame(self, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=28, pady=(22, 0))
        self._label(body, "keys.title", 22, TEXT, bold=True)
        self._label(body, "keys.subtitle", 12, MUTED, wrap=490, pady=(3, 14))
        self._entry(body, "keys.name", self.name_var)

        self.key_button = ctk.CTkButton(
            body, text=self._keys_text(), height=54, fg_color=PANEL_ALT, hover_color=ROW_HOVER,
            border_width=1, border_color=PURPLE, text_color=LAVENDER,
            font=ctk.CTkFont(FONT, 15, "bold"), command=self._listen_for_keys,
        )
        self.key_button.pack(fill="x", pady=(0, 6))
        self._label(body, "keys.help", 11, MUTED, wrap=490, pady=(0, 6))
        reserved = ", ".join(master.settings.reserved_key_codes.values())
        self._text(body, self.master_app.t("keys.reserved", keys=reserved), 11, MUTED, pady=(0, 10))
        self.bind("<KeyPress>", self._capture_key)

        self._label(body, "keys.mode", 12, MUTED, bold=True, pady=(0, 5))
        ctk.CTkOptionMenu(
            body, values=[self.master_app.t("keys.combo"), self.master_app.t("keys.sequence")],
            variable=self.mode_var, fg_color=PANEL_ALT, button_color=PURPLE,
            button_hover_color=PURPLE_HOVER, dropdown_fg_color=PANEL_ALT,
            dropdown_hover_color=PURPLE, text_color=TEXT, command=self._mode_changed,
            font=ctk.CTkFont(FONT, 13), height=38,
        ).pack(fill="x", pady=(0, 12))

        timings = ctk.CTkFrame(body, fg_color="transparent")
        timings.pack(fill="x")
        timings.grid_columnconfigure((0, 1), weight=1)
        self._grid_entry(timings, "keys.hold", self.hold_var, 0, 0)
        self._grid_entry(timings, "keys.gap", self.gap_var, 0, 1)
        self._grid_entry(timings, "keys.repeats", self.repeats_var, 1, 0)
        self._grid_entry(timings, "keys.repeat_delay", self.repeat_delay_var, 1, 1)
        self._label(body, "keys.timing_hint", 11, LAVENDER, wrap=490, pady=(0, 4))

        self.error_label = ctk.CTkLabel(
            self, text="", text_color=RED, fg_color="transparent",
            font=ctk.CTkFont(FONT, 11), wraplength=500,
        )
        self.error_label.pack(fill="x", padx=28, pady=(2, 0))
        buttons = ctk.CTkFrame(self, fg_color="transparent")
        buttons.pack(fill="x", padx=28, pady=16)
        ctk.CTkButton(
            buttons, text=self.master_app.t("keys.cancel"), fg_color="transparent",
            hover_color=ROW_HOVER, border_width=1, border_color=BORDER,
            text_color=MUTED, height=42, command=self._close,
        ).pack(side="left", fill="x", expand=True, padx=(0, 6))
        ctk.CTkButton(
            buttons, text=self.master_app.t("keys.save"), fg_color=PURPLE,
            hover_color=PURPLE_HOVER, text_color="white", height=42,
            font=ctk.CTkFont(FONT, 13, "bold"), command=self._save,
        ).pack(side="left", fill="x", expand=True, padx=(6, 0))
        apply_typography = getattr(self.master_app, "_apply_typography", None)
        if apply_typography is not None:
            apply_typography(self)
        self.after(80, self._place_and_focus)

    def _label(self, parent, key, size, color, bold=False, wrap=0, pady=(0, 0)):
        return self._text(parent, self.master_app.t(key), size, color, bold, wrap, pady)

    def _text(self, parent, text, size, color, bold=False, wrap=0, pady=(0, 0)):
        label = ctk.CTkLabel(
            parent, text=text, text_color=color, fg_color="transparent", justify="left",
            wraplength=wrap, font=ctk.CTkFont(FONT, size, "bold" if bold else "normal"),
        )
        label.pack(anchor="w", pady=pady)
        return label

    def _entry(self, parent, label_key, variable):
        self._label(parent, label_key, 12, MUTED, bold=True, pady=(0, 5))
        ctk.CTkEntry(
            parent, textvariable=variable, height=38, fg_color=PANEL_ALT,
            border_color=BORDER, text_color=TEXT, font=ctk.CTkFont(FONT, 13),
        ).pack(fill="x", pady=(0, 11))

    def _grid_entry(self, parent, label_key, variable, row, column):
        box = ctk.CTkFrame(parent, fg_color="transparent")
        box.grid(row=row, column=column, sticky="ew", padx=(0, 5) if column == 0 else (5, 0))
        self._label(box, label_key, 11, MUTED, bold=True, pady=(0, 5))
        ctk.CTkEntry(
            box, textvariable=variable, height=38, fg_color=PANEL_ALT,
            border_color=BORDER, text_color=TEXT, font=ctk.CTkFont(FONT, 13),
        ).pack(fill="x", pady=(0, 10))

    def _place_and_focus(self):
        try:
            self.update_idletasks()
            available_height = max(420, self.winfo_screenheight() - 60)
            if not getattr(self, "_height_adjusted", False):
                actual_height = self.winfo_height()
                if actual_height > available_height:
                    scale = actual_height / 720
                    self.geometry(f"560x{max(420, int(available_height / scale))}")
                    self.update_idletasks()
                self._height_adjusted = True
            x = self.master.winfo_rootx() + (self.master.winfo_width() - self.winfo_width()) // 2
            y = self.master.winfo_rooty() + 20
            y = min(y, self.winfo_screenheight() - self.winfo_height() - 20)
            position_scale = max(0.1, self.winfo_width() / 560)
            self.geometry(f"+{round(max(0, x) / position_scale)}+{round(max(0, y) / position_scale)}")
            self.lift()
            self.grab_set()
            self.focus_force()
            self.after(60, self._keep_on_screen)
        except Exception:
            pass

    def _keep_on_screen(self):
        try:
            x = min(max(0, self.winfo_rootx()), max(0, self.winfo_screenwidth() - self.winfo_width()))
            y = min(max(0, self.winfo_rooty()), max(0, self.winfo_screenheight() - self.winfo_height() - 10))
            if self.winfo_height() > self.winfo_screenheight() * 0.85:
                y = 0
            position_scale = max(0.1, self.winfo_width() / 560)
            self.geometry(f"+{round(x / position_scale)}+{round(y / position_scale)}")
        except Exception:
            pass

    def _keys_text(self):
        if not self.key_codes:
            return self.master_app.t("keys.empty")
        separator = " + " if self.mode_var.get() == self.master_app.t("keys.combo") else " → "
        return separator.join(self.key_names)

    def _mode_changed(self, _value=None):
        self.key_button.configure(text=self._keys_text())

    def _listen_for_keys(self):
        self.key_codes.clear()
        self.key_names.clear()
        self.recording = True
        self.error_label.configure(text="")
        self.key_button.configure(text=self.master_app.t("keys.recording"))
        self.key_button.focus_set()

    def _capture_key(self, event):
        if not self.recording:
            return None
        code = int(event.keycode)
        if not 1 <= code <= 254:
            return "break"
        name = friendly_key_name(event.keysym)
        if 48 <= code <= 57 or 65 <= code <= 90:
            name = chr(code)
        elif 0x70 <= code <= 0x87:
            name = f"F{code - 0x6F}"
        reserved = self.master_app.settings.reserved_key_codes
        if code in reserved:
            self.error_label.configure(text=self.master_app.t("error.keys_reserved", key=reserved[code]))
            return "break"
        if code not in self.key_codes and len(self.key_codes) < 32:
            self.key_codes.append(code)
            self.key_names.append(name)
            self.key_button.configure(text=self._keys_text())
        return "break"

    def _number(self, value, label_key, minimum, maximum):
        label = self.master_app.t(label_key)
        try:
            number = int(value.strip())
        except ValueError as exc:
            raise ValueError(self.master_app.t("error.keys_number")) from exc
        if not minimum <= number <= maximum:
            raise ValueError(self.master_app.t(
                "error.keys_range", label=label, minimum=minimum, maximum=maximum,
            ))
        return number

    def _save(self):
        try:
            if not self.key_codes:
                raise ValueError(self.master_app.t("error.keys_empty"))
            hold = self._number(self.hold_var.get(), "keys.hold", 0, 60000)
            gap = self._number(self.gap_var.get(), "keys.gap", 0, 60000)
            repeats = self._number(self.repeats_var.get(), "keys.repeats", 1, 100000)
            repeat_delay = self._number(self.repeat_delay_var.get(), "keys.repeat_delay", 0, 3600000)
            mode = "combo" if self.mode_var.get() == self.master_app.t("keys.combo") else "sequence"
            action = Action(
                id=self.original.id if self.original else Action().id,
                kind="key", name=self.name_var.get().strip()[:80],
                key_code=self.key_codes[0], key_name=self.key_names[0],
                key_codes=list(self.key_codes), key_names=list(self.key_names),
                key_mode=mode, key_gap_ms=gap, repeat_delay_ms=repeat_delay,
                repeats=repeats, hold_ms=hold,
                enabled=self.original.enabled if self.original else True,
            )
        except ValueError as exc:
            self.error_label.configure(text=str(exc))
            return
        self.on_save(action)
        self._close()

    def _close(self):
        self.recording = False
        self.master_app.editor_open = False
        try:
            self.grab_release()
        except Exception:
            pass
        self.destroy()
