"""Movement and interaction key bindings for image-guided fishing."""
from __future__ import annotations

from dataclasses import replace

import customtkinter as ctk

from .theme import (
    BORDER, LAVENDER, MUTED, PANEL, PANEL_ALT, PURPLE, PURPLE_HOVER,
    RED, ROW_HOVER, TEXT, friendly_key_name,
)


class FishingMovementDialog(ctk.CTkToplevel):
    """Edit a detached settings copy; Cancel never changes the active profile."""

    KEY_FIELDS = ("forward", "left", "right", "interact")

    def __init__(self, master, on_save) -> None:
        super().__init__(master)
        self.master_app = master
        self.on_save = on_save
        self.settings = replace(master.settings)
        self.recording: str | None = None
        self._closed = False
        self.master_app.editor_open = True

        self.title(master.t("fishing.movement_dialog"))
        self.geometry("560x720")
        self.resizable(False, False)
        self.configure(fg_color=PANEL)
        self.transient(master)
        self.protocol("WM_DELETE_WINDOW", self._close)

        body = ctk.CTkScrollableFrame(
            self, fg_color="transparent", bg_color=PANEL,
            scrollbar_fg_color=PANEL_ALT, scrollbar_button_color=BORDER,
            scrollbar_button_hover_color=PURPLE,
        )
        body.pack(fill="both", expand=True, padx=24, pady=(20, 0))
        self._label(body, "fishing.movement_dialog", 22, TEXT, bold=True)
        self._label(body, "fishing.movement_dialog_hint", 11, MUTED, wrap=480, pady=(3, 14))

        self.enabled_var = ctk.BooleanVar(value=self.settings.fishing_move_enabled)
        self.steer_var = ctk.BooleanVar(value=self.settings.fishing_move_steer)
        ctk.CTkSwitch(
            body, text=master.t("fishing.move"), variable=self.enabled_var,
            fg_color=BORDER, progress_color=PURPLE, button_color=TEXT,
            text_color=TEXT, font=ctk.CTkFont(master.settings.font_family, 12, "bold"),
        ).pack(anchor="w", pady=(0, 12))
        ctk.CTkSwitch(
            body, text=master.t("fishing.move_steer"), variable=self.steer_var,
            fg_color=BORDER, progress_color=PURPLE, button_color=TEXT,
            text_color=TEXT, font=ctk.CTkFont(master.settings.font_family, 12),
        ).pack(anchor="w", pady=(0, 12))

        self.key_buttons: dict[str, ctk.CTkButton] = {}
        for field in self.KEY_FIELDS:
            if field == "interact":
                self._label(body, "fishing.interaction", 15, TEXT, bold=True, pady=(10, 8))
                self.mode_var = ctk.StringVar(value=self._mode_label(self.settings.fishing_interaction_mode))
                ctk.CTkOptionMenu(
                    body, variable=self.mode_var, values=[
                        master.t("fishing.action_click"), master.t("fishing.action_key"),
                        master.t("fishing.action_key_click"),
                    ], command=self._mode_changed,
                    fg_color=PANEL_ALT, button_color=PURPLE, button_hover_color=PURPLE_HOVER,
                    dropdown_fg_color=PANEL_ALT, dropdown_hover_color=PURPLE,
                    text_color=TEXT, font=ctk.CTkFont(master.settings.font_family, 12), height=38,
                ).pack(fill="x", pady=(0, 10))
            self._label(body, f"fishing.key_{field}", 11, MUTED, bold=True, pady=(0, 4))
            button = ctk.CTkButton(
                body, text=self._key_text(field), command=lambda name=field: self._listen(name),
                height=44, fg_color=PANEL_ALT, hover_color=ROW_HOVER,
                border_width=1, border_color=PURPLE, text_color=LAVENDER,
                font=ctk.CTkFont(master.settings.font_family, 13, "bold"),
            )
            button.pack(fill="x", pady=(0, 10))
            self.key_buttons[field] = button

        self._label(body, "fishing.move_timing", 15, TEXT, bold=True, pady=(8, 8))
        self.duration_var = ctk.StringVar(value=str(self.settings.fishing_move_duration_ms))
        self.pulse_var = ctk.StringVar(value=str(self.settings.fishing_move_pulse_ms))
        self.deadzone_var = ctk.StringVar(value=str(self.settings.fishing_move_deadzone))
        self._entry(body, "fishing.move_duration", self.duration_var)
        self._entry(body, "fishing.move_pulse", self.pulse_var)
        self._entry(body, "fishing.move_deadzone", self.deadzone_var)
        self._label(body, "fishing.move_safety", 10, LAVENDER, wrap=480, pady=(2, 6))

        self.error_label = ctk.CTkLabel(
            self, text="", text_color=RED, fg_color=PANEL, bg_color=PANEL,
            font=ctk.CTkFont(master.settings.font_family, 11), wraplength=500,
        )
        self.error_label.pack(fill="x", padx=26, pady=(3, 0))
        footer = ctk.CTkFrame(self, fg_color=PANEL, bg_color=PANEL, corner_radius=0)
        footer.pack(fill="x", padx=26, pady=14)
        footer.grid_columnconfigure((0, 1), weight=1)
        ctk.CTkButton(
            footer, text=master.t("custom.cancel"), height=42, fg_color=PANEL_ALT,
            hover_color=ROW_HOVER, text_color=TEXT,
            font=ctk.CTkFont(master.settings.font_family, 12, "bold"), command=self._close,
        ).grid(row=0, column=0, sticky="ew", padx=(0, 5))
        ctk.CTkButton(
            footer, text=master.t("custom.apply"), height=42, fg_color=PURPLE,
            hover_color=PURPLE_HOVER, text_color="white",
            font=ctk.CTkFont(master.settings.font_family, 12, "bold"), command=self._save,
        ).grid(row=0, column=1, sticky="ew", padx=(5, 0))

        self.bind("<KeyPress>", self._capture_key)
        self._mode_changed()
        apply_typography = getattr(self.master_app, "_apply_typography", None)
        if apply_typography is not None:
            apply_typography(self)
        self.after(80, self._place_and_focus)

    def _label(self, parent, key, size, color, bold=False, wrap=0, pady=(0, 0)):
        label = ctk.CTkLabel(
            parent, text=self.master_app.t(key), text_color=color, fg_color="transparent",
            justify="left", anchor="w", wraplength=wrap,
            font=ctk.CTkFont(self.settings.font_family, size, "bold" if bold else "normal"),
        )
        label.pack(fill="x", anchor="w", pady=pady)
        return label

    def _entry(self, parent, key, variable):
        self._label(parent, key, 11, MUTED, bold=True, pady=(0, 4))
        ctk.CTkEntry(
            parent, textvariable=variable, height=38, fg_color=PANEL_ALT,
            border_color=BORDER, text_color=TEXT,
            font=ctk.CTkFont(self.settings.font_family, 12),
        ).pack(fill="x", pady=(0, 10))

    def _mode_label(self, mode: str) -> str:
        return self.master_app.t({
            "key": "fishing.action_key", "key_click": "fishing.action_key_click",
        }.get(mode, "fishing.action_click"))

    def _mode_changed(self, _value=None) -> None:
        if not hasattr(self, "key_buttons") or "interact" not in self.key_buttons:
            return
        needs_key = self.mode_var.get() != self.master_app.t("fishing.action_click")
        self.key_buttons["interact"].configure(state="normal" if needs_key else "disabled")

    def _key_text(self, field: str) -> str:
        code = getattr(self.settings, f"fishing_{field}_key" if field == "interact" else f"fishing_move_{field}_key")
        name = getattr(self.settings, f"fishing_{field}_name" if field == "interact" else f"fishing_move_{field}_name")
        return f"{name}  ·  VK {code}"

    def _refresh_keys(self) -> None:
        for field, button in self.key_buttons.items():
            text = self.master_app.t("fishing.key_recording") if self.recording == field else self._key_text(field)
            button.configure(text=text, border_color=LAVENDER if self.recording == field else PURPLE)

    def _listen(self, field: str) -> None:
        self.recording = field
        self.error_label.configure(text="")
        self._refresh_keys()
        self.key_buttons[field].focus_set()

    def _capture_key(self, event):
        if self.recording is None:
            return None
        field = self.recording
        code = int(event.keycode)
        name = friendly_key_name(event.keysym)
        if 48 <= code <= 57 or 65 <= code <= 90:
            name = chr(code)
        elif 0x70 <= code <= 0x87:
            name = f"F{code - 0x6F}"
        if not 1 <= code <= 254:
            self.error_label.configure(text=self.master_app.t("error.fishing_key"))
            return "break"
        reserved = self.settings.reserved_key_codes
        if code in reserved:
            self.error_label.configure(text=self.master_app.t("error.keys_reserved", key=reserved[code]))
            return "break"
        for other in self.KEY_FIELDS:
            if other == field:
                continue
            attribute = f"fishing_{other}_key" if other == "interact" else f"fishing_move_{other}_key"
            if getattr(self.settings, attribute) == code:
                self.error_label.configure(text=self.master_app.t("error.fishing_key_duplicate", key=name))
                return "break"
        prefix = "fishing_interact" if field == "interact" else f"fishing_move_{field}"
        setattr(self.settings, f"{prefix}_key", code)
        setattr(self.settings, f"{prefix}_name", name)
        self.recording = None
        self.error_label.configure(text="")
        self._refresh_keys()
        return "break"

    @staticmethod
    def _number(value: str, minimum: int, maximum: int) -> int:
        number = int(value.strip())
        if not minimum <= number <= maximum:
            raise ValueError
        return number

    def _save(self) -> None:
        try:
            duration = self._number(self.duration_var.get(), 0, 60000)
            pulse = self._number(self.pulse_var.get(), 50, 2000)
            deadzone = self._number(self.deadzone_var.get(), 0, 45)
        except (TypeError, ValueError):
            self.error_label.configure(text=self.master_app.t("error.fishing_movement_numbers"))
            return
        labels = {
            self.master_app.t("fishing.action_click"): "click",
            self.master_app.t("fishing.action_key"): "key",
            self.master_app.t("fishing.action_key_click"): "key_click",
        }
        self.settings.fishing_move_enabled = bool(self.enabled_var.get())
        self.settings.fishing_move_steer = bool(self.steer_var.get())
        self.settings.fishing_move_duration_ms = duration
        self.settings.fishing_move_pulse_ms = pulse
        self.settings.fishing_move_deadzone = deadzone
        self.settings.fishing_interaction_mode = labels[self.mode_var.get()]
        self.recording = None
        self.on_save(self.settings)
        self._close()

    def _place_and_focus(self) -> None:
        if self._closed or not self.winfo_exists():
            return
        try:
            self.update_idletasks()
            master = self.master_app
            x = master.winfo_rootx() + max(0, (master.winfo_width() - self.winfo_width()) // 2)
            y = master.winfo_rooty() + max(0, (master.winfo_height() - self.winfo_height()) // 2)
            x = min(max(0, x), max(0, self.winfo_screenwidth() - self.winfo_width()))
            y = min(max(0, y), max(0, self.winfo_screenheight() - self.winfo_height()))
            position_scale = max(0.1, self.winfo_width() / 560)
            self.geometry(f"+{round(x / position_scale)}+{round(y / position_scale)}")
            self.lift()
            self.focus_force()
            self.grab_set()
        except Exception:
            pass

    def _close(self) -> None:
        if self._closed:
            return
        self._closed = True
        self.recording = None
        self.master_app.editor_open = False
        try:
            self.grab_release()
        except Exception:
            pass
        self.destroy()
