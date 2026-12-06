"""Compact floating tools opened directly from PulseClick mini menus."""
from __future__ import annotations

from pathlib import Path
import tkinter as tk

import customtkinter as ctk

from .models import Action
from .theme import (
    BORDER, CYAN, FONT, GREEN, LAVENDER, MUTED, PANEL, PANEL_ALT, PURPLE,
    PURPLE_HOVER, RED, RED_HOVER, ROW_HOVER, TEXT, friendly_key_name,
)

TRANSPARENT = "#010203"


class MiniToolPanel(tk.Toplevel):
    """One small always-on-top tool window with fully transparent outer corners."""

    SIZES = {
        "capture": (380, 290),
        "pointer": (380, 475),
        "keys": (400, 610),
        "fishing": (400, 790),
    }
    SYMBOLS = {"capture": "＋", "pointer": "◉", "keys": "⌨", "fishing": "◎"}
    TITLES = {
        "capture": "mini.capture_short", "pointer": "mini.pointer_short",
        "keys": "mini.keys", "fishing": "tabs.fishing",
    }

    def __init__(self, app, mini, kind: str) -> None:
        if kind not in self.SIZES:
            raise ValueError(f"Unknown mini tool: {kind}")
        super().__init__(app)
        self.app = app
        self.mini = mini
        self.kind = kind
        self.window = self
        self._closed = False
        self._target_signature = None
        self._deactivate_windows_window_header_manipulation = True
        self.withdraw()
        self.overrideredirect(True)
        self.attributes("-topmost", True)
        self.configure(bg=TRANSPARENT)
        self.attributes("-transparentcolor", TRANSPARENT)
        self.resizable(False, False)
        self.protocol("WM_DELETE_WINDOW", self.close)

        width, height = self.SIZES[kind]
        self.geometry(f"{width}x{height}")
        self.body = ctk.CTkFrame(
            self, fg_color=PANEL, bg_color=TRANSPARENT, corner_radius=22,
            border_width=1, border_color=app.settings.mini_accent,
        )
        self.body.pack(fill="both", expand=True)
        header = ctk.CTkFrame(self.body, fg_color="transparent", bg_color=PANEL, height=48)
        header.pack(fill="x", padx=16, pady=(12, 4))
        ctk.CTkLabel(
            header, text=self.SYMBOLS[kind], width=34, height=34,
            fg_color=PANEL_ALT, bg_color=PANEL, corner_radius=11,
            text_color=CYAN if kind == "pointer" else LAVENDER,
            font=ctk.CTkFont(FONT, 17, "bold"),
        ).pack(side="left")
        ctk.CTkLabel(
            header, text=app.t(self.TITLES[kind]), fg_color="transparent", bg_color=PANEL,
            text_color=TEXT, font=ctk.CTkFont(FONT, 18, "bold"),
        ).pack(side="left", padx=(10, 0))
        ctk.CTkButton(
            header, text="×", width=32, height=32, command=self.close,
            fg_color="transparent", bg_color=PANEL, hover_color=ROW_HOVER,
            text_color=MUTED, font=ctk.CTkFont(FONT, 20, "bold"),
        ).pack(side="right")

        self.content = ctk.CTkFrame(self.body, fg_color="transparent", bg_color=PANEL)
        self.content.pack(fill="both", expand=True, padx=18, pady=(2, 16))
        self.error_label = None
        self.run_button = None
        if kind == "capture":
            self._build_capture()
        elif kind == "pointer":
            self._build_pointer()
        elif kind == "keys":
            self._build_keys()
        else:
            self._build_fishing()
        self.refresh()
        self.app._apply_typography(self)

    def _label(self, parent, text, size=12, color=MUTED, bold=False, wrap=0, pady=(0, 7)):
        label = ctk.CTkLabel(
            parent, text=text, text_color=color, fg_color="transparent", bg_color=PANEL,
            justify="left", anchor="w", wraplength=wrap,
            font=ctk.CTkFont(FONT, size, "bold" if bold else "normal"),
        )
        label.pack(anchor="w", pady=pady)
        return label

    def _button(self, parent, text, command, primary=False, height=38, pady=(0, 8)):
        button = ctk.CTkButton(
            parent, text=text, command=command, height=height, corner_radius=12,
            fg_color=PURPLE if primary else PANEL_ALT, bg_color=PANEL,
            hover_color=PURPLE_HOVER if primary else ROW_HOVER,
            border_width=0 if primary else 1, border_color=BORDER,
            text_color="white" if primary else TEXT,
            font=ctk.CTkFont(FONT, 12, "bold"),
        )
        button.pack(fill="x", pady=pady)
        return button

    def _grid_entry(self, parent, label, variable, row, column):
        box = ctk.CTkFrame(parent, fg_color="transparent", bg_color=PANEL)
        box.grid(row=row, column=column, sticky="ew", padx=(0, 5) if column == 0 else (5, 0))
        self._label(box, label, 10, MUTED, True, pady=(0, 4))
        ctk.CTkEntry(
            box, textvariable=variable, height=34, fg_color=PANEL_ALT, bg_color=PANEL,
            border_color=BORDER, text_color=TEXT, font=ctk.CTkFont(FONT, 12),
        ).pack(fill="x", pady=(0, 8))

    def _error(self, parent):
        self.error_label = ctk.CTkLabel(
            parent, text="", text_color=RED, fg_color="transparent", bg_color=PANEL,
            wraplength=350, justify="left", font=ctk.CTkFont(FONT, 10),
        )
        self.error_label.pack(fill="x", pady=(0, 4))

    def _number(self, value, label_key, minimum, maximum):
        try:
            number = int(value.strip())
        except ValueError as exc:
            raise ValueError(self.app.t("error.keys_number")) from exc
        if not minimum <= number <= maximum:
            raise ValueError(self.app.t(
                "error.keys_range", label=self.app.t(label_key), minimum=minimum, maximum=maximum,
            ))
        return number

    def _build_capture(self):
        self.count_label = self._label(
            self.content, "", 12, LAVENDER, True, pady=(2, 10),
        )
        self._label(
            self.content, self.app.t("mini_tool.capture_hint"), 12, MUTED, wrap=330,
            pady=(0, 12),
        )
        self._button(
            self.content, self.app.t("mini.capture"), self.app._start_capture, primary=True,
        )
        self.run_button = self._button(
            self.content, "", self._run_actions, height=42, pady=(4, 0),
        )

    def _build_pointer(self):
        self._label(
            self.content, self.app.t("mini_tool.pointer_hint"), 11, MUTED, wrap=330,
            pady=(0, 10),
        )
        self.button_var = ctk.StringVar(value=self.app.t("mini_tool.left"))
        self._label(self.content, self.app.t("mini_tool.mouse_button"), 11, MUTED, True)
        ctk.CTkOptionMenu(
            self.content, variable=self.button_var,
            values=[self.app.t(f"mini_tool.{name}") for name in ("left", "right", "middle")],
            fg_color=PANEL_ALT, bg_color=PANEL, button_color=PURPLE,
            button_hover_color=PURPLE_HOVER, dropdown_fg_color=PANEL_ALT,
            dropdown_hover_color=PURPLE, text_color=TEXT, height=35,
            font=ctk.CTkFont(FONT, 12),
        ).pack(fill="x", pady=(0, 10))
        fields = ctk.CTkFrame(self.content, fg_color="transparent", bg_color=PANEL)
        fields.pack(fill="x")
        fields.grid_columnconfigure((0, 1), weight=1)
        self.repeats_var = ctk.StringVar(value="1")
        self.hold_var = ctk.StringVar(value="50")
        self._grid_entry(fields, self.app.t("keys.repeats"), self.repeats_var, 0, 0)
        self._grid_entry(fields, self.app.t("keys.hold_short"), self.hold_var, 0, 1)
        self._error(self.content)
        self._button(
            self.content, self.app.t("mini_tool.add_pointer"), self._add_pointer, primary=True,
        )
        self.run_button = self._button(
            self.content, "", self._run_actions, height=40, pady=(2, 0),
        )

    def _build_keys(self):
        self.recording = False
        self.key_codes = []
        self.key_names = []
        self._label(self.content, self.app.t("keys.subtitle"), 11, MUTED, wrap=350, pady=(0, 8))
        self.key_button = self._button(
            self.content, self.app.t("keys.empty"), self._listen_for_keys,
            primary=True, height=46,
        )
        self._label(self.content, self.app.t("mini_tool.keys_help"), 10, MUTED, wrap=330, pady=(0, 6))
        reserved = ", ".join(self.app.settings.reserved_key_codes.values())
        self._label(self.content, self.app.t("keys.reserved", keys=reserved), 10, MUTED, wrap=350)
        self.bind("<KeyPress>", self._capture_key)
        self.mode_var = ctk.StringVar(value=self.app.t("keys.combo"))
        ctk.CTkOptionMenu(
            self.content, variable=self.mode_var,
            values=[self.app.t("keys.combo"), self.app.t("keys.sequence")],
            command=self._mode_changed, fg_color=PANEL_ALT, bg_color=PANEL,
            button_color=PURPLE, button_hover_color=PURPLE_HOVER,
            dropdown_fg_color=PANEL_ALT, dropdown_hover_color=PURPLE,
            text_color=TEXT, height=34, font=ctk.CTkFont(FONT, 11),
        ).pack(fill="x", pady=(0, 9))
        fields = ctk.CTkFrame(self.content, fg_color="transparent", bg_color=PANEL)
        fields.pack(fill="x")
        fields.grid_columnconfigure((0, 1), weight=1)
        self.hold_var = ctk.StringVar(value="50")
        self.gap_var = ctk.StringVar(value="50")
        self.repeats_var = ctk.StringVar(value="1")
        self.repeat_delay_var = ctk.StringVar(value="0")
        self._grid_entry(fields, self.app.t("keys.hold_short"), self.hold_var, 0, 0)
        self._grid_entry(fields, self.app.t("keys.gap_short"), self.gap_var, 0, 1)
        self._grid_entry(fields, self.app.t("keys.repeats"), self.repeats_var, 1, 0)
        self._grid_entry(fields, self.app.t("keys.repeat_delay_short"), self.repeat_delay_var, 1, 1)
        self._error(self.content)
        self._button(
            self.content, self.app.t("mini_tool.save_action"), self._save_keys,
            primary=True, height=40, pady=(0, 0),
        )

    def _build_fishing(self):
        self._label(self.content, self.app.t("mini_tool.fishing_hint"), 10, MUTED, wrap=330, pady=(0, 7))
        self.group_menu = ctk.CTkOptionMenu(
            self.content, variable=self.app.fishing_group_var,
            values=self.app._fishing_group_menu_values(), command=self.app._fishing_group_selected,
            fg_color=PANEL_ALT, bg_color=PANEL, button_color=PURPLE,
            button_hover_color=PURPLE_HOVER, dropdown_fg_color=PANEL_ALT,
            dropdown_hover_color=PURPLE, text_color=TEXT, height=33,
            font=ctk.CTkFont(FONT, 11),
        )
        self.group_menu.pack(fill="x", pady=(0, 7))
        self._button(self.content, self.app.t("fishing.add"), self._add_targets, primary=True, height=35)
        self._button(
            self.content, self.app.t("fishing.region_select"),
            self.app._select_fishing_region, height=33,
        )
        self.fishing_count_label = self._label(self.content, "", 10, LAVENDER, True, pady=(0, 3))
        self.targets_frame = ctk.CTkScrollableFrame(
            self.content, height=80, fg_color=PANEL_ALT, bg_color=PANEL, corner_radius=10,
            scrollbar_fg_color=PANEL, scrollbar_button_color=BORDER,
            scrollbar_button_hover_color=PURPLE,
        )
        self.targets_frame.pack(fill="x", pady=(0, 8))
        self.targets_frame._parent_frame.configure(height=100)
        self.targets_frame._parent_frame.pack_propagate(False)
        self.targets_frame._parent_frame.grid_propagate(False)
        fields = ctk.CTkFrame(self.content, fg_color="transparent", bg_color=PANEL)
        fields.pack(fill="x")
        fields.grid_columnconfigure((0, 1), weight=1)
        self.confidence_var = ctk.StringVar(value=str(self.app.settings.fishing_confidence))
        self.scan_var = ctk.StringVar(value=str(self.app.settings.fishing_scan_ms))
        self.cooldown_var = ctk.StringVar(value=str(self.app.settings.fishing_cooldown_ms))
        self.hold_var = ctk.StringVar(value=str(self.app.settings.fishing_hold_ms))
        self.brightness_var = ctk.StringVar(value=str(self.app.settings.fishing_brightness))
        self.confirm_var = ctk.StringVar(value=str(self.app.settings.fishing_confirmations))
        self._grid_entry(fields, self.app.t("fishing.confidence"), self.confidence_var, 0, 0)
        self._grid_entry(fields, self.app.t("fishing.scan"), self.scan_var, 0, 1)
        self._grid_entry(fields, self.app.t("fishing.cooldown_short"), self.cooldown_var, 1, 0)
        self._grid_entry(fields, self.app.t("fishing.hold"), self.hold_var, 1, 1)
        self._grid_entry(fields, self.app.t("fishing.brightness"), self.brightness_var, 2, 0)
        self._grid_entry(fields, self.app.t("fishing.confirmation"), self.confirm_var, 2, 1)
        self._error(self.content)
        self._button(self.content, self.app.t("mini_tool.apply"), self._apply_fishing, height=34)
        self.run_button = self._button(
            self.content, "", self._run_fishing, primary=True, height=40, pady=(0, 0),
        )

    def _add_pointer(self):
        if self.app.engine.is_running:
            self.error_label.configure(text=self.app.t("error.stop_first"))
            return
        try:
            repeats = self._number(self.repeats_var.get(), "keys.repeats", 1, 100000)
            hold = self._number(self.hold_var.get(), "keys.hold", 0, 60000)
        except ValueError as exc:
            self.error_label.configure(text=str(exc))
            return
        labels = {self.app.t(f"mini_tool.{name}"): name for name in ("left", "right", "middle")}
        self.app._append_action(Action(
            kind="pointer", button=labels.get(self.button_var.get(), "left"),
            repeats=repeats, hold_ms=hold,
        ))
        self.error_label.configure(text="")

    def _run_actions(self):
        if self.app.engine.is_running:
            if self.app.running_mode == "actions":
                self.app.engine.stop()
            else:
                self.app.toast(self.app.t("error.stop_first"), error=True)
            return
        self.app._start_run()

    def _keys_text(self):
        if not self.key_codes:
            return self.app.t("keys.recording" if self.recording else "keys.empty")
        separator = " + " if self.mode_var.get() == self.app.t("keys.combo") else " → "
        return separator.join(self.key_names)

    def _listen_for_keys(self):
        if self.recording:
            self._stop_recording()
            return
        self.key_codes.clear()
        self.key_names.clear()
        self.recording = True
        self.app.editor_open = True
        self.error_label.configure(text="")
        self.key_button.configure(text=self.app.t("keys.recording"))
        self.key_button.focus_set()

    def _stop_recording(self):
        self.recording = False
        self.app.editor_open = False
        if self.error_label is not None:
            self.key_button.configure(text=self._keys_text())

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
        reserved = self.app.settings.reserved_key_codes
        if code in reserved:
            self.error_label.configure(text=self.app.t("error.keys_reserved", key=reserved[code]))
            return "break"
        if code not in self.key_codes and len(self.key_codes) < 32:
            self.key_codes.append(code)
            self.key_names.append(name)
            self.key_button.configure(text=self._keys_text())
        return "break"

    def _mode_changed(self, _value=None):
        self.key_button.configure(text=self._keys_text())

    def _save_keys(self):
        try:
            if not self.key_codes:
                raise ValueError(self.app.t("error.keys_empty"))
            hold = self._number(self.hold_var.get(), "keys.hold", 0, 60000)
            gap = self._number(self.gap_var.get(), "keys.gap", 0, 60000)
            repeats = self._number(self.repeats_var.get(), "keys.repeats", 1, 100000)
            repeat_delay = self._number(self.repeat_delay_var.get(), "keys.repeat_delay", 0, 3600000)
        except ValueError as exc:
            self.error_label.configure(text=str(exc))
            return
        self._stop_recording()
        self.app._append_action(Action(
            kind="key", key_code=self.key_codes[0], key_name=self.key_names[0],
            key_codes=list(self.key_codes), key_names=list(self.key_names),
            key_mode="combo" if self.mode_var.get() == self.app.t("keys.combo") else "sequence",
            key_gap_ms=gap, repeat_delay_ms=repeat_delay, repeats=repeats, hold_ms=hold,
        ))
        self.error_label.configure(text="")

    def _add_targets(self):
        self.app._add_fishing_targets()
        self.refresh()

    def _toggle_target(self, target, enabled):
        self.app._toggle_fishing_target(target, enabled)
        self._target_signature = None
        self.refresh()

    def _delete_target(self, target):
        self.app._delete_fishing_target(target)
        self._target_signature = None
        self.refresh()

    def _apply_fishing(self):
        try:
            confidence = int(self.confidence_var.get().strip())
            scan = int(self.scan_var.get().strip())
            cooldown = int(self.cooldown_var.get().strip())
            hold = int(self.hold_var.get().strip())
            brightness = int(self.brightness_var.get().strip())
            confirmations = int(self.confirm_var.get().strip())
        except ValueError:
            self.error_label.configure(text=self.app.t("error.fishing_numbers"))
            return False
        if not (50 <= confidence <= 99 and 100 <= scan <= 10000
                and 0 <= cooldown <= 60000 and 0 <= hold <= 5000
                and 0 <= brightness <= 100 and 1 <= confirmations <= 5):
            self.error_label.configure(text=self.app.t("error.fishing_numbers"))
            return False
        self.app.fishing_confidence_var.set(confidence)
        self.app.fishing_scan_var.set(str(scan))
        self.app.fishing_cooldown_var.set(str(cooldown))
        self.app.fishing_hold_var.set(str(hold))
        self.app.fishing_brightness_var.set(brightness)
        self.app.fishing_confirm_var.set(str(confirmations))
        self.app._apply_fishing_settings_from_ui()
        self.app._autosave()
        self.error_label.configure(text="")
        return True

    def _run_fishing(self):
        if self.app.engine.is_running:
            if self.app.running_mode == "fishing":
                self.app.engine.stop()
            else:
                self.app.toast(self.app.t("error.stop_first"), error=True)
            return
        if self._apply_fishing():
            self.app._start_fishing()

    def refresh(self):
        if self._closed or not self.winfo_exists():
            return
        if hasattr(self, "count_label"):
            self.count_label.configure(text=self.app.t("mini_tool.actions", count=len(self.app.actions)))
        if self.run_button is not None:
            running = self.app.engine.is_running
            if self.kind == "fishing":
                active = running and self.app.running_mode == "fishing"
                text = self.app.t("fishing.stop" if active else "fishing.start", key=self.app.settings.start_hotkey_name)
            else:
                active = running and self.app.running_mode == "actions"
                text = self.app.t("mini_tool.stop_scenario" if active else "mini_tool.run_scenario")
            self.run_button.configure(
                text=text, fg_color=RED if active else PURPLE,
                hover_color=RED_HOVER if active else PURPLE_HOVER,
            )
        if self.kind == "fishing":
            signature = tuple(
                (target.id, target.enabled, target.group_enabled, target.group_id, target.name)
                for target in self.app.fishing_targets
            )
            self.group_menu.configure(values=self.app._fishing_group_menu_values())
            self.fishing_count_label.configure(text=self.app.t(
                "fishing.group_count", groups=len(self.app._fishing_groups()), count=len(signature),
            ))
            if signature != self._target_signature:
                self._target_signature = signature
                for child in self.targets_frame.winfo_children():
                    child.destroy()
                for target in self.app.fishing_targets:
                    row = ctk.CTkFrame(
                        self.targets_frame, fg_color=PANEL, bg_color=PANEL_ALT,
                        corner_radius=8, height=34,
                    )
                    row.pack(fill="x", padx=2, pady=2)
                    enabled = ctk.BooleanVar(value=target.enabled)
                    ctk.CTkCheckBox(
                        row, text="", variable=enabled, width=20, height=20,
                        fg_color=PURPLE, bg_color=PANEL, hover_color=PURPLE_HOVER,
                        border_color=BORDER,
                        command=lambda item=target, var=enabled: self._toggle_target(item, var.get()),
                    ).pack(side="left", padx=(6, 2), pady=5)
                    name = target.name or Path(target.path).name
                    ctk.CTkLabel(
                        row, text=name if len(name) <= 25 else name[:22] + "…",
                        text_color=TEXT if target.enabled else MUTED,
                        fg_color="transparent", bg_color=PANEL, anchor="w",
                        font=ctk.CTkFont(FONT, 10, "bold"),
                    ).pack(side="left", fill="x", expand=True, padx=3)
                    ctk.CTkButton(
                        row, text="×", width=25, height=25, fg_color="transparent", bg_color=PANEL,
                        hover_color=ROW_HOVER, text_color=MUTED,
                        command=lambda item=target: self._delete_target(item),
                    ).pack(side="right", padx=3)

    def show(self):
        self.deiconify()
        self.update_idletasks()
        badge = self.mini.badge
        width, height = self.winfo_width(), self.winfo_height()
        x = badge.winfo_rootx() + badge.winfo_width() + 12
        y = badge.winfo_rooty() + badge.winfo_height() // 2 - height // 2
        from .native import user32
        left, top = user32.GetSystemMetrics(76), user32.GetSystemMetrics(77)
        virtual_width, virtual_height = user32.GetSystemMetrics(78), user32.GetSystemMetrics(79)
        if x + width > left + virtual_width - 8:
            x = badge.winfo_rootx() - width - 12
        x = max(left + 8, min(x, left + virtual_width - width - 8))
        y = max(top + 8, min(y, top + virtual_height - height - 8))
        self.geometry(f"+{x}+{y}")
        self.lift()
        self.focus_force()

    def close(self):
        if self._closed:
            return
        if self.kind == "keys" and self.recording:
            self._stop_recording()
        self._closed = True
        if self.mini.tool_panel is self:
            self.mini.tool_panel = None
        self.destroy()
