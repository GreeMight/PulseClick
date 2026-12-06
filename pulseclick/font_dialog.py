"""Compact RGB color studio for PulseClick interface typography."""
from __future__ import annotations

import customtkinter as ctk

from .text_style import (
    DEFAULT_FONT_COLOR, hex_to_rgb, normalize_font_color, rgb_to_hex,
)
from .theme import (
    BORDER, LAVENDER, MUTED, PANEL, PANEL_ALT, PURPLE, PURPLE_HOVER,
    ROW_HOVER, TEXT,
)


class FontColorDialog(ctk.CTkToplevel):
    PRESETS = (
        "#FFFFFF", "#67E8F9", "#6EE7B7", "#FBBF24",
        "#FB7185", "#F472B6", "#60A5FA", "#C4B5FD",
    )
    CHANNELS = (("R", "#FB7185"), ("G", "#6EE7B7"), ("B", "#60A5FA"))

    def __init__(self, master, initial_color: str, font_family: str, on_apply) -> None:
        super().__init__(master)
        self.master_app = master
        self.on_apply = on_apply
        self.color = normalize_font_color(initial_color)
        self.font_family = font_family
        self._syncing = False
        self._closed = False
        self.title(master.t("custom.font_color_dialog"))
        self.geometry("500x690")
        self.resizable(False, False)
        self.configure(fg_color=PANEL)
        self.transient(master)
        self.protocol("WM_DELETE_WINDOW", self._close)

        body = ctk.CTkFrame(self, fg_color="transparent", bg_color=PANEL)
        body.pack(fill="both", expand=True, padx=26, pady=22)
        ctk.CTkLabel(
            body, text=master.t("custom.font_color_dialog"), text_color=TEXT,
            fg_color="transparent", font=ctk.CTkFont(font_family, 22, "bold"), anchor="w",
        ).pack(fill="x")
        ctk.CTkLabel(
            body, text=master.t("custom.font_color_hint"), text_color=MUTED,
            fg_color="transparent", font=ctk.CTkFont(font_family, 11),
            justify="left", anchor="w", wraplength=430,
        ).pack(fill="x", pady=(3, 14))

        self.preview = ctk.CTkFrame(
            body, height=112, fg_color=PANEL_ALT, bg_color=PANEL,
            corner_radius=16, border_width=1, border_color=BORDER,
        )
        self.preview.pack(fill="x", pady=(0, 16))
        self.preview.pack_propagate(False)
        self.preview_strip = ctk.CTkFrame(
            self.preview, height=5, fg_color=self.color, corner_radius=3,
        )
        self.preview_strip.pack(fill="x", padx=16, pady=(10, 3))
        preview_row = ctk.CTkFrame(self.preview, fg_color="transparent", bg_color=PANEL_ALT)
        preview_row.pack(fill="both", expand=True, padx=18, pady=(0, 10))
        self.preview_aa = ctk.CTkLabel(
            preview_row, text="Aa", width=72, text_color=self.color,
            fg_color="transparent", font=ctk.CTkFont(font_family, 32, "bold"),
        )
        self.preview_aa.pack(side="left", padx=(0, 10))
        self.preview_text = ctk.CTkLabel(
            preview_row, text=master.t("custom.font_preview"), text_color=self.color,
            fg_color="transparent", font=ctk.CTkFont(font_family, 13),
            justify="left", anchor="w",
        )
        self.preview_text.pack(side="left", fill="x", expand=True)

        self.channel_vars: dict[str, ctk.IntVar] = {}
        self.entry_vars: dict[str, ctk.StringVar] = {}
        self.value_entries: dict[str, ctk.CTkEntry] = {}
        rgb = hex_to_rgb(self.color)
        for index, (channel, channel_color) in enumerate(self.CHANNELS):
            value = rgb[index]
            variable = ctk.IntVar(value=value)
            entry_variable = ctk.StringVar(value=str(value))
            self.channel_vars[channel] = variable
            self.entry_vars[channel] = entry_variable

            row = ctk.CTkFrame(body, fg_color="transparent", bg_color=PANEL)
            row.pack(fill="x", pady=(0, 8))
            header = ctk.CTkFrame(row, fg_color="transparent", bg_color=PANEL)
            header.pack(fill="x")
            ctk.CTkLabel(
                header, text="", width=10, height=10, corner_radius=5,
                fg_color=channel_color, bg_color=PANEL,
            ).pack(side="left", padx=(2, 8))
            ctk.CTkLabel(
                header, text=channel, text_color=TEXT, fg_color="transparent",
                font=ctk.CTkFont(font_family, 12, "bold"),
            ).pack(side="left")
            entry = ctk.CTkEntry(
                header, width=58, height=28, textvariable=entry_variable,
                justify="center", fg_color=PANEL_ALT, border_color=BORDER,
                text_color=TEXT, font=ctk.CTkFont("Consolas", 12, "bold"),
            )
            entry.pack(side="right")
            entry.bind("<Return>", lambda _event, name=channel: self._entry_changed(name))
            entry.bind("<FocusOut>", lambda _event, name=channel: self._entry_changed(name))
            self.value_entries[channel] = entry
            ctk.CTkSlider(
                row, from_=0, to=255, number_of_steps=255, variable=variable,
                command=lambda raw, name=channel: self._slider_changed(name, raw),
                fg_color="#2B2840", progress_color=channel_color,
                button_color=channel_color, button_hover_color=channel_color,
                bg_color=PANEL, height=18,
            ).pack(fill="x", padx=(2, 0), pady=(2, 0))

        ctk.CTkLabel(
            body, text=master.t("custom.font_presets"), text_color=MUTED,
            fg_color="transparent", font=ctk.CTkFont(font_family, 11, "bold"), anchor="w",
        ).pack(fill="x", pady=(3, 7))
        presets = ctk.CTkFrame(body, fg_color="transparent", bg_color=PANEL)
        presets.pack(fill="x", pady=(0, 12))
        for index, color in enumerate(self.PRESETS):
            button = ctk.CTkButton(
                presets, text="", width=42, height=30, corner_radius=9,
                fg_color=color, hover_color=color, border_width=2,
                border_color=PANEL_ALT, command=lambda value=color: self._set_color(value),
            )
            button.grid(row=0, column=index, padx=(0 if index == 0 else 5, 0), sticky="w")
            button.bind("<Enter>", lambda _event, item=button, value=color: item.configure(border_color=LAVENDER))
            button.bind("<Leave>", lambda _event, item=button, value=color: item.configure(border_color=PANEL_ALT))

        hex_row = ctk.CTkFrame(body, fg_color="transparent", bg_color=PANEL)
        hex_row.pack(fill="x")
        ctk.CTkLabel(
            hex_row, text="HEX", text_color=MUTED, fg_color="transparent",
            font=ctk.CTkFont(font_family, 11, "bold"),
        ).pack(side="left")
        self.hex_var = ctk.StringVar(value=self.color)
        self.hex_entry = ctk.CTkEntry(
            hex_row, width=120, height=34, textvariable=self.hex_var,
            justify="center", fg_color=PANEL_ALT, border_color=BORDER,
            text_color=self.color, font=ctk.CTkFont("Consolas", 13, "bold"),
        )
        self.hex_entry.pack(side="right")
        self.hex_entry.bind("<Return>", self._hex_changed)
        self.hex_entry.bind("<FocusOut>", self._hex_changed)
        self.hex_var.trace_add("write", lambda *_args: self._hex_changed())

        self.error_label = ctk.CTkLabel(
            body, text="", text_color="#FB7185", fg_color="transparent",
            font=ctk.CTkFont(font_family, 10), height=18,
        )
        self.error_label.pack(fill="x", pady=(2, 4))

        footer = ctk.CTkFrame(body, fg_color="transparent", bg_color=PANEL)
        footer.pack(fill="x", side="bottom")
        footer.grid_columnconfigure((0, 1), weight=1)
        ctk.CTkButton(
            footer, text=master.t("custom.font_color_reset"), height=38,
            fg_color="transparent", hover_color=ROW_HOVER, border_width=1,
            border_color=BORDER, text_color=MUTED, font=ctk.CTkFont(font_family, 11),
            command=lambda: self._set_color(DEFAULT_FONT_COLOR),
        ).grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 8))
        ctk.CTkButton(
            footer, text=master.t("custom.cancel"), height=40, fg_color=PANEL_ALT,
            hover_color=ROW_HOVER, text_color=TEXT, font=ctk.CTkFont(font_family, 12, "bold"),
            command=self._close,
        ).grid(row=1, column=0, sticky="ew", padx=(0, 5))
        ctk.CTkButton(
            footer, text=master.t("custom.apply"), height=40, fg_color=PURPLE,
            hover_color=PURPLE_HOVER, text_color="white", font=ctk.CTkFont(font_family, 12, "bold"),
            command=self._apply,
        ).grid(row=1, column=1, sticky="ew", padx=(5, 0))

        self.after(80, self._place_and_focus)

    def _place_and_focus(self) -> None:
        if self._closed or not self.winfo_exists():
            return
        master = self.master_app
        x = master.winfo_rootx() + max(0, (master.winfo_width() - self.winfo_reqwidth()) // 2)
        y = master.winfo_rooty() + max(0, (master.winfo_height() - self.winfo_reqheight()) // 2)
        self.geometry(f"+{x}+{max(0, y)}")
        self.lift()
        self.focus_force()

    def set_font_family(self, family: str) -> None:
        self.font_family = family
        for widget in (self.preview_aa, self.preview_text):
            font = widget.cget("font")
            if isinstance(font, ctk.CTkFont):
                font.configure(family=family)

    def _slider_changed(self, channel: str, raw) -> None:
        if self._syncing:
            return
        value = max(0, min(255, round(float(raw))))
        self.channel_vars[channel].set(value)
        self.entry_vars[channel].set(str(value))
        self._set_color(rgb_to_hex(*(self.channel_vars[name].get() for name, _ in self.CHANNELS)))

    def _entry_changed(self, channel: str) -> None:
        if self._syncing:
            return
        try:
            value = int(self.entry_vars[channel].get().strip())
            if not 0 <= value <= 255:
                raise ValueError
        except ValueError:
            self.entry_vars[channel].set(str(self.channel_vars[channel].get()))
            return
        self.channel_vars[channel].set(value)
        self._set_color(rgb_to_hex(*(self.channel_vars[name].get() for name, _ in self.CHANNELS)))

    def _hex_changed(self, _event=None) -> None:
        if self._syncing:
            return
        raw = self.hex_var.get().strip()
        color = normalize_font_color(raw, default="")
        if not color:
            self.error_label.configure(text=self.master_app.t("custom.font_hex_error"))
            return
        if raw != color:
            self._syncing = True
            self.hex_var.set(color)
            self._syncing = False
        self._set_color(color)

    def _set_color(self, color: str) -> None:
        color = normalize_font_color(color)
        self._syncing = True
        try:
            self.color = color
            rgb = hex_to_rgb(color)
            for index, (channel, _channel_color) in enumerate(self.CHANNELS):
                self.channel_vars[channel].set(rgb[index])
                self.entry_vars[channel].set(str(rgb[index]))
            self.hex_var.set(color)
            self.error_label.configure(text="")
            self.preview_strip.configure(fg_color=color)
            self.preview.configure(border_color=color)
            self.preview_aa.configure(text_color=color)
            self.preview_text.configure(text_color=color)
            self.hex_entry.configure(text_color=color, border_color=color)
        finally:
            self._syncing = False

    def _apply(self) -> None:
        color = self.color
        self.on_apply(color)
        self._close()

    def _close(self) -> None:
        if self._closed:
            return
        self._closed = True
        self.destroy()
