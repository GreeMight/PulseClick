"""Profile, settings and appearance tabs for the main window."""
from __future__ import annotations

import customtkinter as ctk

from .i18n import LANGUAGES
from .surfaces import SurfaceLabel, SurfaceSwitch
from .theme import (
    BORDER, FONT, GREEN, LAVENDER, MUTED, PANEL_ALT, PURPLE,
    PURPLE_HOVER, ROW_HOVER, TEXT,
)


def _panel_color(parent) -> str:
    color = parent.cget("fg_color")
    return color if color != "transparent" else parent.cget("bg_color")


def _label(parent, text, size=12, color=MUTED, bold=False, wrap=270):
    label = SurfaceLabel(parent, text=text, text_color=color, wraplength=wrap,
                         fg_color="transparent", bg_color=_panel_color(parent),
                         font=ctk.CTkFont(FONT, size, "bold" if bold else "normal"))
    label.pack(anchor="w", padx=16, pady=(0, 6))
    return label


def _button(parent, text, command, primary=False, height=36):
    button = ctk.CTkButton(
        parent, text=text, command=command, height=height, corner_radius=12,
        fg_color=PURPLE if primary else PANEL_ALT, bg_color=_panel_color(parent),
        hover_color=PURPLE_HOVER if primary else ROW_HOVER,
        border_width=0 if primary else 1, border_color=BORDER,
        text_color="white" if primary else TEXT, font=ctk.CTkFont(FONT, 12, "bold"),
    )
    button.pack(fill="x", padx=16, pady=(0, 8))
    return button


def _option(parent, variable, values, command):
    menu = ctk.CTkOptionMenu(
        parent, variable=variable, values=values, command=command,
        fg_color=PANEL_ALT, bg_color=_panel_color(parent),
        button_color=PURPLE, button_hover_color=PURPLE_HOVER,
        dropdown_fg_color=PANEL_ALT, dropdown_hover_color=PURPLE,
        text_color=TEXT, font=ctk.CTkFont(FONT, 12), height=35,
    )
    menu.pack(fill="x", padx=16, pady=(0, 10))
    return menu


def _switch(parent, text, variable, command=None):
    switch = SurfaceSwitch(
        parent, text=text, variable=variable, command=command,
        fg_color=BORDER, progress_color=PURPLE, button_color=TEXT,
        bg_color=_panel_color(parent), text_color=TEXT, font=ctk.CTkFont(FONT, 12),
    )
    switch.pack(anchor="w", padx=16, pady=(0, 12))
    return switch


def _scroll(app, tab):
    frame = ctk.CTkScrollableFrame(
        tab, fg_color=app.panel_color, bg_color=app.panel_color,
        scrollbar_fg_color=PANEL_ALT,
        scrollbar_button_color=BORDER, scrollbar_button_hover_color=PURPLE,
    )
    frame.pack(fill="both", expand=True, padx=2, pady=2)
    return frame


def build_right_panel(app, right) -> None:
    app.section_tabs = ctk.CTkTabview(
        right, fg_color=app.panel_color, bg_color=app.panel_color,
        segmented_button_fg_color=PANEL_ALT,
        segmented_button_selected_color=PURPLE,
        segmented_button_selected_hover_color=PURPLE_HOVER,
        segmented_button_unselected_color=PANEL_ALT,
        segmented_button_unselected_hover_color=ROW_HOVER,
        text_color=TEXT, corner_radius=15, border_width=0,
        command=app._section_changed,
    )
    app.section_tabs.pack(fill="both", expand=True, padx=8, pady=8)
    names = [
        app.t("tabs.profile"), app.t("tabs.settings"),
        app.t("tabs.customization"), app.t("tabs.fishing"),
    ]
    for name in names:
        app.section_tabs.add(name)
    app.section_tabs.set(names[0])
    _profile_tab(app, app.section_tabs.tab(names[0]))
    _settings_tab(app, app.section_tabs.tab(names[1]))
    _customization_tab(app, app.section_tabs.tab(names[2]))
    _fishing_tab(app, app.section_tabs.tab(names[3]))
    for name in names:
        tab = app.section_tabs.tab(name)
        tab.bind("<Map>", lambda _event: app._schedule_background_refresh(), add=True)
        tab.bind("<Configure>", lambda _event: app._schedule_background_refresh(), add=True)
    app._section_changed()


def _profile_tab(app, tab) -> None:
    panel = _scroll(app, tab)
    _label(panel, app.t("run.title"), 17, TEXT, True)
    profile_buttons = ctk.CTkFrame(
        panel, fg_color=app.panel_color, bg_color=app.panel_color,
    )
    profile_buttons.pack(fill="x", padx=12, pady=(0, 8))
    profile_buttons.grid_columnconfigure((0, 1), weight=1)
    ctk.CTkButton(profile_buttons, text=app.t("profile.open"), height=32, fg_color=PANEL_ALT,
                  bg_color=app.panel_color, border_width=1, border_color=BORDER,
                  hover_color=ROW_HOVER, text_color=MUTED,
                  command=app._open_profile).grid(row=0, column=0, sticky="ew", padx=(0, 4))
    ctk.CTkButton(profile_buttons, text=app.t("profile.save"), height=32, fg_color=PANEL_ALT,
                  bg_color=app.panel_color, border_width=1, border_color=BORDER,
                  hover_color=ROW_HOVER, text_color=TEXT,
                  command=app._save_profile_as).grid(row=0, column=1, sticky="ew", padx=(4, 0))
    app._setting_entry(panel, app.t("run.interval"), app.interval_var, padx=16)
    _label(panel, app.t("run.repeat_mode"), bold=True)
    app.cycle_mode = ctk.CTkSegmentedButton(
        panel, values=[app.t("run.cycles_mode"), app.t("run.infinite_mode")],
        variable=app.cycle_mode_var, fg_color=PANEL_ALT, bg_color=app.panel_color,
        selected_color=PURPLE, selected_hover_color=PURPLE_HOVER,
        unselected_color=PANEL_ALT, unselected_hover_color=ROW_HOVER, text_color=TEXT,
        font=ctk.CTkFont(FONT, 12), command=app._cycle_mode_changed,
    )
    app.cycle_mode.pack(fill="x", padx=16, pady=(0, 10))
    _label(panel, app.t("run.cycles"), bold=True)
    app.cycles_entry = ctk.CTkEntry(
        panel, textvariable=app.cycles_var, height=35, fg_color=PANEL_ALT,
        bg_color=app.panel_color, border_color=BORDER, text_color=TEXT,
    )
    app.cycles_entry.pack(fill="x", padx=16, pady=(0, 10))
    app._setting_entry(panel, app.t("run.delay"), app.delay_var, padx=16)
    app.current_action_label = _label(panel, app.t("run.waiting"), 11)
    app.progressbar = ctk.CTkProgressBar(
        panel, fg_color=PANEL_ALT, bg_color=app.panel_color, progress_color=PURPLE, height=7,
    )
    app.progressbar.pack(fill="x", padx=16, pady=(2, 6))
    app.progressbar.set(0)
    app.progress_label = _label(panel, app.t("run.zero"), 11)
    app.start_button = ctk.CTkButton(
        panel, height=50, corner_radius=15, fg_color=PURPLE, bg_color=app.panel_color,
        hover_color=PURPLE_HOVER, text_color="white",
        font=ctk.CTkFont(FONT, 15, "bold"), command=app._toggle_run,
    )
    app.start_button.pack(fill="x", padx=16, pady=(8, 16))


def _settings_tab(app, tab) -> None:
    panel = _scroll(app, tab)
    _label(panel, app.t("tabs.settings"), 17, TEXT, True)
    _label(panel, app.t("settings.hint"), 11)
    _label(panel, app.t("settings.language"), bold=True)
    _option(panel, app.language_var, list(LANGUAGES.values()), app._language_selected)
    _switch(panel, app.t("settings.minimize"), app.minimize_var, app._general_settings_changed)
    _switch(panel, app.t("settings.restore_cursor"), app.restore_var, app._general_settings_changed)
    _switch(panel, app.t("settings.restore_window"), app.restore_window_var, app._general_settings_changed)
    _switch(panel, app.t("settings.completion_toast"), app.completion_toast_var, app._general_settings_changed)
    app.mini_switch = _switch(panel, app.t("settings.mini"), app.mini_var,
                              lambda: app._set_mini_enabled(bool(app.mini_var.get())))
    _label(panel, app.t("settings.mini_interface"), bold=True)
    _option(panel, app.mini_interface_var, app.option_labels("mini_interface"), app._appearance_changed)
    app.mini_full_access_switch = _switch(
        panel, app.t("settings.mini_full_access"), app.mini_full_access_var,
        app._general_settings_changed,
    )
    _label(panel, app.t("settings.mini_full_access_hint"), 10, LAVENDER)
    _label(panel, app.t("settings.safety"), 11, GREEN)


def _customization_tab(app, tab) -> None:
    panel = _scroll(app, tab)
    _label(panel, app.t("custom.window_title"), 17, TEXT, True)
    app.window_image_caption = _label(panel, app.t("custom.window_default"), 10)
    _button(panel, app.t("custom.window_upload"), app._choose_window_image, primary=True)
    _button(panel, app.t("custom.window_reset"), app._reset_window_image)
    opacity_header = ctk.CTkFrame(panel, fg_color=app.panel_color, bg_color=app.panel_color)
    opacity_header.pack(fill="x", padx=(16, 30), pady=(2, 4))
    opacity_header.grid_columnconfigure(0, weight=1)
    SurfaceLabel(
        opacity_header, text=app.t("custom.window_opacity"), text_color=MUTED,
        fg_color="transparent", bg_color=app.panel_color,
        font=ctk.CTkFont(FONT, 12, "bold"),
    ).grid(row=0, column=0, sticky="w")
    app.window_opacity_value = SurfaceLabel(
        opacity_header, text=f"{app.settings.window_opacity}%", text_color=LAVENDER,
        fg_color="transparent", bg_color=app.panel_color,
        font=ctk.CTkFont(FONT, 12, "bold"), width=42, anchor="e",
    )
    app.window_opacity_value.grid(row=0, column=1, sticky="e")
    ctk.CTkSlider(
        panel, from_=0, to=100, number_of_steps=100, variable=app.window_opacity_var,
        command=app._window_opacity_changed, fg_color=PANEL_ALT, bg_color=app.panel_color,
        progress_color=PURPLE, button_color=PURPLE, button_hover_color=PURPLE_HOVER,
    ).pack(fill="x", padx=(16, 30), pady=(0, 4))
    _label(panel, app.t("custom.window_hint"), 10, LAVENDER)

    _label(panel, app.t("custom.mini_title"), 17, TEXT, True)
    app.mini_image_caption = _label(panel, app.t("custom.no_image"), 10)
    _button(panel, app.t("custom.upload_mini"), app._choose_mini_image, primary=True)
    _button(panel, app.t("custom.reset_mini"), app._reset_mini_image)
    _label(panel, app.t("custom.style"), bold=True)
    _option(panel, app.mini_style_var, app.option_labels("mini_style"), app._appearance_changed)
    _label(panel, app.t("custom.shape"), bold=True)
    _option(panel, app.mini_shape_var, app.option_labels("mini_shape"), app._appearance_changed)
    _label(panel, app.t("custom.animation"), bold=True)
    _option(panel, app.mini_animation_var, app.option_labels("mini_animation"), app._appearance_changed)
    _label(panel, app.t("custom.accent"), bold=True)
    _option(panel, app.mini_accent_var, app.option_labels("color"), app._appearance_changed)
    _label(panel, app.t("custom.size"), bold=True)
    _option(panel, app.mini_size_var, ["42", "58", "72", "88"], app._appearance_changed)

    _label(panel, app.t("cursor.title"), 17, TEXT, True)
    _switch(panel, app.t("cursor.enabled"), app.cursor_enabled_var, app._appearance_changed)
    _label(panel, app.t("cursor.style"), bold=True)
    _option(panel, app.cursor_style_var, app.option_labels("cursor_style"), app._appearance_changed)
    _button(panel, app.t("cursor.upload"), app._choose_cursor_image)
    _label(panel, app.t("cursor.color"), bold=True)
    _option(panel, app.cursor_color_var, app.option_labels("color"), app._appearance_changed)
    _label(panel, app.t("cursor.size"), bold=True)
    _option(panel, app.cursor_size_var, ["24", "32", "36", "48", "64"], app._appearance_changed)
    _label(panel, app.t("cursor.hint"), 10, LAVENDER)


def _fishing_tab(app, tab) -> None:
    panel = _scroll(app, tab)
    _label(panel, app.t("fishing.title"), 17, TEXT, True)
    _label(panel, app.t("fishing.hint"), 11)
    app.fishing_add_button = _button(panel, app.t("fishing.add"), app._add_fishing_targets, primary=True)
    app.fishing_count_label = _label(panel, app.t("fishing.count", count=len(app.fishing_targets)), 11, LAVENDER)
    app.fishing_scroll = ctk.CTkScrollableFrame(
        panel, height=160, fg_color=PANEL_ALT, bg_color=app.panel_color, corner_radius=12,
        scrollbar_fg_color=app.panel_color, scrollbar_button_color=BORDER,
        scrollbar_button_hover_color=PURPLE,
    )
    app.fishing_scroll.pack(fill="x", padx=12, pady=(2, 12))

    confidence_header = ctk.CTkFrame(panel, fg_color=app.panel_color, bg_color=app.panel_color)
    confidence_header.pack(fill="x", padx=(16, 30), pady=(2, 4))
    confidence_header.grid_columnconfigure(0, weight=1)
    SurfaceLabel(
        confidence_header, text=app.t("fishing.confidence"), text_color=MUTED,
        fg_color="transparent", bg_color=app.panel_color,
        font=ctk.CTkFont(FONT, 12, "bold"),
    ).grid(row=0, column=0, sticky="w")
    app.fishing_confidence_value = SurfaceLabel(
        confidence_header, text=f"{app.settings.fishing_confidence}%", text_color=LAVENDER,
        fg_color="transparent", bg_color=app.panel_color,
        font=ctk.CTkFont(FONT, 12, "bold"), width=42, anchor="e",
    )
    app.fishing_confidence_value.grid(row=0, column=1, sticky="e")
    ctk.CTkSlider(
        panel, from_=50, to=99, number_of_steps=49, variable=app.fishing_confidence_var,
        command=app._fishing_confidence_changed, fg_color=PANEL_ALT, bg_color=app.panel_color,
        progress_color=PURPLE, button_color=PURPLE, button_hover_color=PURPLE_HOVER,
    ).pack(fill="x", padx=(16, 30), pady=(0, 12))
    app._setting_entry(panel, app.t("fishing.scan"), app.fishing_scan_var, padx=16)
    app._setting_entry(panel, app.t("fishing.cooldown"), app.fishing_cooldown_var, padx=16)
    app._setting_entry(panel, app.t("fishing.hold"), app.fishing_hold_var, padx=16)
    app.fishing_status_label = _label(panel, app.t("fishing.waiting"), 11)
    app.fishing_start_button = ctk.CTkButton(
        panel, text=app.t("fishing.start", key=app.settings.start_hotkey_name),
        height=50, corner_radius=15, fg_color=PURPLE, bg_color=app.panel_color,
        hover_color=PURPLE_HOVER, text_color="white",
        font=ctk.CTkFont(FONT, 14, "bold"), command=app._toggle_run,
    )
    app.fishing_start_button.pack(fill="x", padx=16, pady=(8, 16))
