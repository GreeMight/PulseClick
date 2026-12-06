"""Aurora workspace: calm colors, persistent navigation and spacious cards."""
from __future__ import annotations

from . import __version__

import customtkinter as ctk
from PIL import Image, ImageDraw, ImageFilter, ImageOps

from .surfaces import SurfaceCompositor, SurfaceLabel
from .theme import (
    BG, BORDER, CYAN, FONT, GREEN, LAVENDER, MUTED, PANEL, PANEL_ALT,
    PURPLE, PURPLE_HOVER, RED, ROW, ROW_HOVER, TEXT,
)

AURORA_BG = "#070D18"
AURORA_PANEL = "#101A2B"
AURORA_PANEL_ALT = "#18263B"
AURORA_ROW = "#142135"
AURORA_ROW_HOVER = "#223752"
AURORA_BORDER = "#304865"
AURORA_TEXT = "#F2F6FC"
AURORA_MUTED = "#93A7C3"
AURORA_ACCENT = "#6E7CFF"
AURORA_ACCENT_HOVER = "#8995FF"
AURORA_LAVENDER = "#BAC5FF"
AURORA_CYAN = "#5EEAD4"
AURORA_GREEN = "#4ADE80"

PALETTE_MAP = {
    BG: AURORA_BG,
    PANEL: AURORA_PANEL,
    PANEL_ALT: AURORA_PANEL_ALT,
    ROW: AURORA_ROW,
    ROW_HOVER: AURORA_ROW_HOVER,
    BORDER: AURORA_BORDER,
    TEXT: AURORA_TEXT,
    MUTED: AURORA_MUTED,
    PURPLE: AURORA_ACCENT,
    PURPLE_HOVER: AURORA_ACCENT_HOVER,
    LAVENDER: AURORA_LAVENDER,
    CYAN: AURORA_CYAN,
    GREEN: AURORA_GREEN,
    "#100A22": "#0C1525",
    "#342354": AURORA_BORDER,
    "#342056": "#26345F",
    "#17332E": "#12352E",
    "#183345": "#12313A",
    "#49233F": "#3D2A43",
    "#8F7BB5": AURORA_MUTED,
}

COLOR_OPTIONS = (
    "fg_color", "bg_color", "hover_color", "border_color", "text_color",
    "button_color", "button_hover_color", "dropdown_fg_color",
    "dropdown_hover_color", "progress_color", "selected_color",
    "selected_hover_color", "unselected_color", "unselected_hover_color",
    "scrollbar_fg_color", "scrollbar_button_color",
    "scrollbar_button_hover_color", "segmented_button_fg_color",
    "segmented_button_selected_color", "segmented_button_selected_hover_color",
    "segmented_button_unselected_color", "segmented_button_unselected_hover_color",
)


class ModernUIMixin:
    def _modern_background(self) -> Image.Image:
        gradient = Image.linear_gradient("L").resize((1600, 1000))
        image = ImageOps.colorize(gradient, black="#0D1627", white="#060B14").convert("RGBA")
        glow = Image.new("RGBA", image.size, (0, 0, 0, 0))
        draw = ImageDraw.Draw(glow)
        draw.ellipse((1020, -300, 1740, 420), fill=(104, 119, 255, 95))
        draw.ellipse((-330, 650, 440, 1330), fill=(38, 190, 184, 52))
        draw.ellipse((480, 260, 970, 760), fill=(83, 65, 160, 26))
        glow = glow.filter(ImageFilter.GaussianBlur(125))
        return Image.alpha_composite(image, glow).convert("RGB")

    def _apply_dynamic_theme(self, widget) -> None:
        if self.settings.ui_mode == "modern":
            self._restyle_modern_tree(widget)
        self._apply_typography(widget)

    def _restyle_modern_tree(self, widget) -> None:
        try:
            changes = {}
            for option in COLOR_OPTIONS:
                try:
                    value = widget.cget(option)
                except Exception:
                    continue
                if isinstance(value, str) and value in PALETTE_MAP:
                    changes[option] = PALETTE_MAP[value]
            if changes:
                widget.configure(**changes)
            children = widget.winfo_children()
        except Exception:
            return
        for child in children:
            self._restyle_modern_tree(child)

    def _select_modern_section(self, section: str) -> None:
        self.section_tabs.set(self.t(f"tabs.{section}"))
        self._section_changed()

    def _sync_modern_navigation(self) -> None:
        buttons = getattr(self, "modern_nav_buttons", None)
        if (
            self.settings.ui_mode != "modern" or not buttons
            or not hasattr(self, "section_tabs")
        ):
            return
        selected = self.section_tabs.get()
        for section, button in buttons.items():
            try:
                if not button.winfo_exists():
                    continue
                active = selected == self.t(f"tabs.{section}")
                button.configure(
                    fg_color=AURORA_ACCENT if active else "transparent",
                    hover_color=AURORA_ACCENT_HOVER if active else AURORA_ROW_HOVER,
                    text_color=self._font_text_color("#FFFFFF" if active else AURORA_MUTED),
                )
            except Exception:
                continue

    def _build_modern_ui(self) -> None:
        from .main_sections import build_right_panel

        self._background_refresh_after = None
        self.panel_color = AURORA_PANEL
        self._surface_compositor = SurfaceCompositor(self)
        self._background_label = SurfaceLabel(self, text="", fg_color="transparent", bg_color=AURORA_BG)
        self._background_label.place(x=0, y=0, relwidth=1, relheight=1)
        self._background_label.lower()
        self._apply_window_background()
        self.grid_columnconfigure(0, weight=0)
        self.grid_columnconfigure(1, weight=1)
        self.grid_columnconfigure(2, weight=0)
        self.grid_rowconfigure(1, weight=1)

        navigation = ctk.CTkFrame(
            self, width=194, fg_color=AURORA_PANEL, bg_color=AURORA_BG,
            corner_radius=24, border_width=1, border_color=AURORA_BORDER,
        )
        navigation.grid(row=0, column=0, rowspan=2, sticky="nsew", padx=(18, 8), pady=(18, 8))
        navigation.grid_propagate(False)
        self.modern_navigation = navigation
        SurfaceLabel(
            navigation, text="PULSECLICK", text_color=AURORA_TEXT,
            fg_color="transparent", bg_color=AURORA_PANEL,
            font=ctk.CTkFont(FONT, 20, "bold"),
        ).pack(anchor="w", padx=20, pady=(24, 1))
        SurfaceLabel(
            navigation, text=f"AURORA  /  {__version__}", text_color=AURORA_CYAN,
            fg_color="transparent", bg_color=AURORA_PANEL,
            font=ctk.CTkFont(FONT, 10, "bold"),
        ).pack(anchor="w", padx=20, pady=(0, 28))
        SurfaceLabel(
            navigation, text=self.t("modern.navigation"), text_color=AURORA_MUTED,
            fg_color="transparent", bg_color=AURORA_PANEL,
            font=ctk.CTkFont(FONT, 10, "bold"),
        ).pack(anchor="w", padx=20, pady=(0, 8))

        self.header = ctk.CTkFrame(self, fg_color=AURORA_BG, bg_color=AURORA_BG, height=84, corner_radius=0)
        self.header.grid(row=0, column=1, columnspan=2, sticky="ew", pady=(4, 4))
        SurfaceLabel(
            self.header, text=self.t("modern.workspace"), text_color=AURORA_TEXT,
            fg_color="transparent", bg_color=AURORA_BG,
            font=ctk.CTkFont(FONT, 23, "bold"),
        ).pack(anchor="w", padx=22, pady=(17, 0))
        SurfaceLabel(
            self.header, text=self.t("modern.subtitle"), text_color=AURORA_MUTED,
            fg_color="transparent", bg_color=AURORA_BG,
            font=ctk.CTkFont(FONT, 11),
        ).pack(anchor="w", padx=22)

        left = ctk.CTkFrame(
            self, fg_color=AURORA_PANEL, bg_color=AURORA_BG,
            corner_radius=24, border_width=1, border_color=AURORA_BORDER,
        )
        left.grid(row=1, column=1, sticky="nsew", padx=(8, 8), pady=8)
        left.grid_columnconfigure(0, weight=1)
        left.grid_rowconfigure(2, weight=1)
        self.left_panel = left

        title_bar = ctk.CTkFrame(left, fg_color=AURORA_PANEL, bg_color=AURORA_PANEL)
        title_bar.grid(row=0, column=0, sticky="ew", padx=20, pady=(20, 10))
        title_bar.grid_columnconfigure(1, weight=1)
        SurfaceLabel(
            title_bar, text=self.t("scenario.title"), text_color=AURORA_TEXT,
            fg_color="transparent", bg_color=AURORA_PANEL,
            font=ctk.CTkFont(FONT, 18, "bold"),
        ).grid(row=0, column=0, sticky="w")
        self.clear_actions_button = ctk.CTkButton(
            title_bar, text=self.t("scenario.clear"), command=self._clear_actions,
            width=92, height=30, fg_color="transparent", bg_color=AURORA_PANEL,
            hover_color="#3D2A43", border_width=1, border_color=AURORA_BORDER,
            text_color=AURORA_MUTED, font=ctk.CTkFont(FONT, 10, "bold"),
        )
        self.clear_actions_button.grid(row=0, column=2, sticky="e", padx=(0, 10))
        self.status_badge = SurfaceLabel(
            title_bar, text=self.t("run.ready"), text_color=AURORA_GREEN,
            bg_color=AURORA_PANEL, fg_color="#12352E", corner_radius=10,
            width=98, height=30, font=ctk.CTkFont(FONT, 10, "bold"),
        )
        self.status_badge.grid(row=0, column=3, sticky="e")

        add_bar = ctk.CTkFrame(left, fg_color=AURORA_PANEL, bg_color=AURORA_PANEL)
        add_bar.grid(row=1, column=0, sticky="ew", padx=20, pady=(0, 14))
        add_bar.grid_columnconfigure((0, 1), weight=1)
        self.add_point_button = ctk.CTkButton(
            add_bar, height=46, fg_color=AURORA_ACCENT, bg_color=AURORA_PANEL,
            corner_radius=14, hover_color=AURORA_ACCENT_HOVER, text_color="white",
            font=ctk.CTkFont(FONT, 13, "bold"), command=self._toggle_capture,
        )
        self.add_point_button.grid(row=0, column=0, sticky="ew", padx=(0, 5))
        self.add_key_button = ctk.CTkButton(
            add_bar, text=self.t("scenario.add_key"), height=46, fg_color=AURORA_PANEL_ALT,
            bg_color=AURORA_PANEL, hover_color=AURORA_ROW_HOVER, border_width=1,
            border_color=AURORA_BORDER, corner_radius=14, text_color=AURORA_TEXT,
            font=ctk.CTkFont(FONT, 13, "bold"), command=self._add_key,
        )
        self.add_key_button.grid(row=0, column=1, sticky="ew", padx=(5, 0))
        self.add_pointer_button = ctk.CTkButton(
            add_bar, text=self.t("scenario.add_pointer"), height=40, fg_color=AURORA_PANEL_ALT,
            bg_color=AURORA_PANEL, hover_color=AURORA_ROW_HOVER, border_width=1,
            border_color=AURORA_BORDER, corner_radius=13, text_color=AURORA_CYAN,
            font=ctk.CTkFont(FONT, 12, "bold"), command=self._add_pointer,
        )
        self.add_pointer_button.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(8, 0))

        self.actions_scroll = ctk.CTkScrollableFrame(
            left, fg_color="#0C1525", bg_color=AURORA_PANEL, corner_radius=16,
            scrollbar_fg_color=AURORA_PANEL_ALT, scrollbar_button_color=AURORA_BORDER,
            scrollbar_button_hover_color=AURORA_ACCENT,
        )
        self.actions_scroll.grid(row=2, column=0, sticky="nsew", padx=16, pady=(0, 10))
        self.summary_label = SurfaceLabel(
            left, text="", text_color=AURORA_MUTED, fg_color="transparent",
            bg_color=AURORA_PANEL, font=ctk.CTkFont(FONT, 11),
        )
        self.summary_label.grid(row=3, column=0, sticky="w", padx=22, pady=(0, 16))

        right = ctk.CTkFrame(
            self, fg_color=AURORA_PANEL, bg_color=AURORA_BG, width=420, height=630,
            corner_radius=24, border_width=1, border_color=AURORA_BORDER,
        )
        right.grid(row=1, column=2, sticky="ns", padx=(0, 18), pady=8)
        right.grid_propagate(False)
        self.right_panel = right
        build_right_panel(self, right, hide_segmented=True)

        self.modern_nav_buttons = {}
        for section, icon in (
            ("profile", "⌂"), ("settings", "⚙"), ("customization", "✦"),
            ("fishing", "◉"), ("battle", "⚔"),
        ):
            button = ctk.CTkButton(
                navigation, text=f"{icon}   {self.t(f'tabs.{section}')}", anchor="w",
                height=44, corner_radius=12, fg_color="transparent", bg_color=AURORA_PANEL,
                hover_color=AURORA_ROW_HOVER, text_color=AURORA_MUTED,
                font=ctk.CTkFont(FONT, 12, "bold"),
                command=lambda selected=section: self._select_modern_section(selected),
            )
            button.pack(fill="x", padx=12, pady=3)
            self.modern_nav_buttons[section] = button
        SurfaceLabel(
            navigation, text=f"{self.settings.start_hotkey_name} — start / stop\n{self.settings.stop_hotkey_name} — stop",
            text_color=AURORA_MUTED, fg_color="transparent", bg_color=AURORA_PANEL,
            font=ctk.CTkFont(FONT, 10),
        ).pack(side="bottom", anchor="w", padx=20, pady=20)

        footer = ctk.CTkFrame(self, fg_color=AURORA_BG, bg_color=AURORA_BG, height=38, corner_radius=0)
        footer.grid(row=2, column=0, columnspan=3, sticky="ew")
        footer.grid_columnconfigure(0, weight=1)
        self.status_label = SurfaceLabel(
            footer, text=self.t("footer.hint"), text_color=AURORA_MUTED,
            fg_color="transparent", bg_color=AURORA_BG, font=ctk.CTkFont(FONT, 11),
        )
        self.status_label.grid(row=0, column=0, sticky="w", padx=(22, 0))
        self.hotkeys_label = SurfaceLabel(
            footer, text="", text_color=AURORA_MUTED, fg_color="transparent",
            bg_color=AURORA_BG, font=ctk.CTkFont(FONT, 10),
        )
        self.hotkeys_label.grid(row=0, column=1, sticky="e", padx=(0, 22))

        self._refresh_hotkey_ui()
        self._localize_static_widgets(self)
        self._restyle_modern_tree(self)
        self._refresh_window_image_caption()
        self._refresh_mini_image_caption()
        self._sync_modern_navigation()
        self._apply_window_opacity()
