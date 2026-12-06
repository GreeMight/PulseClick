"""CustomTkinter desktop interface for PulseClick."""
from __future__ import annotations

from pathlib import Path
import queue
import shutil
from uuid import uuid4
from tkinter import filedialog, messagebox

import customtkinter as ctk
from PIL import Image, ImageOps

from . import __version__
from .battle_ui import BattleUIMixin
from .capture_overlay import PointCaptureOverlay, RegionCaptureOverlay
from .cursor_overlay import CursorOverlay
from .cursor_service import CursorManager, cursor_file
from .engine import AutomationEngine
from .i18n import LANGUAGES, translate
from .key_editor import KeyActionEditor
from .main_sections import build_right_panel
from .mini import MiniWidget
from .modern_ui import AURORA_BG, AURORA_PANEL, ModernUIMixin
from .models import Action, FishingTarget, Profile
from .native import GlobalHotkeyHook
from .storage import default_profile_path, load_profile, save_profile
from .surfaces import SurfaceCompositor, SurfaceLabel
from .text_style import FONT_FAMILIES, normalize_font_color, normalize_font_family
from .typography import apply_typography
from .update_ui import UpdateUIMixin
from .theme import (
    BG, BORDER, CYAN, FONT, GREEN, LAVENDER, MUTED, PANEL, PANEL_ALT,
    PURPLE, PURPLE_HOVER, RED, RED_HOVER, ROW, ROW_HOVER, TEXT,
    friendly_key_name, resource_path,
)

BUTTON_NAMES = {"left": "Левая кнопка", "right": "Правая кнопка", "middle": "Средняя кнопка"}
BUTTON_CODES = {value: key for key, value in BUTTON_NAMES.items()}


class ActionEditor(ctk.CTkToplevel):
    def __init__(self, master: "PulseClickApp", action: Action | None, on_save) -> None:
        super().__init__(master)
        self.master_app = master
        self.original = action
        self.on_save = on_save
        self.kind = action.kind if action else "click"
        self.key_code = action.key_code if action else 0
        self.key_name = action.key_name if action else ""
        self.master_app.editor_open = True

        self.title("Новая точка" if action is None and self.kind == "click" else "Настройка действия")
        self.geometry({"click": "500x650", "pointer": "500x560", "key": "500x590"}[self.kind])
        self.resizable(False, False)
        self.configure(fg_color=PANEL)
        self.transient(master)
        self.protocol("WM_DELETE_WINDOW", self._close)
        self.after(80, self._place_and_focus)

        self.name_var = ctk.StringVar(value=action.name if action else "")
        self.x_var = ctk.StringVar(value=str(action.x) if action else "0")
        self.y_var = ctk.StringVar(value=str(action.y) if action else "0")
        self.repeats_var = ctk.StringVar(value=str(action.repeats) if action else "1")
        self.hold_var = ctk.StringVar(value=str(action.hold_ms) if action else "50")
        self.button_var = ctk.StringVar(value=BUTTON_NAMES[action.button] if action else BUTTON_NAMES["left"])

        titles = {"click": "Точка клика", "pointer": "Клик по курсору", "key": "Нажатие клавиши"}
        SurfaceLabel(
            self, text=titles[self.kind], font=ctk.CTkFont(FONT, 24, "bold"), text_color=TEXT,
        ).pack(anchor="w", padx=30, pady=(28, 4))
        SurfaceLabel(
            self, text="Настройте действие — оно выполнится в общей очереди.",
            font=ctk.CTkFont(FONT, 12), text_color=MUTED,
        ).pack(anchor="w", padx=30, pady=(0, 20))

        form = ctk.CTkFrame(self, fg_color="transparent")
        form.pack(fill="both", expand=True, padx=30)
        self._entry(form, "Название (необязательно)", self.name_var)
        if self.kind == "click":
            coordinates = ctk.CTkFrame(form, fg_color="transparent")
            coordinates.pack(fill="x", pady=(0, 12))
            coordinates.grid_columnconfigure((0, 1), weight=1)
            left = ctk.CTkFrame(coordinates, fg_color="transparent")
            left.grid(row=0, column=0, sticky="ew", padx=(0, 6))
            self._entry(left, "Координата X", self.x_var)
            right = ctk.CTkFrame(coordinates, fg_color="transparent")
            right.grid(row=0, column=1, sticky="ew", padx=(6, 0))
            self._entry(right, "Координата Y", self.y_var)
        if self.kind in {"click", "pointer"}:
            SurfaceLabel(form, text="Кнопка мыши", font=ctk.CTkFont(FONT, 12, "bold"),
                         text_color=MUTED).pack(anchor="w", pady=(0, 6))
            ctk.CTkOptionMenu(
                form, values=list(BUTTON_NAMES.values()), variable=self.button_var,
                fg_color=PANEL_ALT, button_color=PURPLE, button_hover_color=PURPLE_HOVER,
                dropdown_fg_color=PANEL_ALT, dropdown_hover_color=PURPLE,
                text_color=TEXT, font=ctk.CTkFont(FONT, 13), height=40,
            ).pack(fill="x", pady=(0, 12))
        else:
            SurfaceLabel(form, text="Клавиша", font=ctk.CTkFont(FONT, 12, "bold"),
                         text_color=MUTED).pack(anchor="w", pady=(0, 6))
            self.key_button = ctk.CTkButton(
                form, text=self.key_name or "Нажмите любую клавишу…",
                height=52, fg_color=PANEL_ALT, hover_color=ROW_HOVER,
                border_width=1, border_color=PURPLE, text_color=LAVENDER,
                font=ctk.CTkFont(FONT, 16, "bold"), command=self._listen_for_key,
            )
            self.key_button.pack(fill="x", pady=(0, 6))
            reserved = ", ".join(master.settings.reserved_key_codes.values())
            SurfaceLabel(
                form, text=f"Зарезервированы программой: {reserved}.",
                font=ctk.CTkFont(FONT, 11), text_color=MUTED,
            ).pack(anchor="w", pady=(0, 12))
            self.bind("<Key>", self._capture_key)

        self._entry(form, "Количество кликов" if self.kind in {"click", "pointer"} else "Количество нажатий", self.repeats_var)
        self._entry(form, "Время удержания, мс", self.hold_var)
        self.error_label = SurfaceLabel(self, text="", text_color=RED,
                                        font=ctk.CTkFont(FONT, 12), wraplength=430)
        self.error_label.pack(fill="x", padx=30, pady=(4, 0))

        buttons = ctk.CTkFrame(self, fg_color="transparent")
        buttons.pack(fill="x", padx=30, pady=22)
        ctk.CTkButton(
            buttons, text="Отмена", fg_color="transparent", hover_color=ROW_HOVER,
            border_width=1, border_color=BORDER, text_color=MUTED, height=42,
            command=self._close,
        ).pack(side="left", fill="x", expand=True, padx=(0, 6))
        ctk.CTkButton(
            buttons, text="Сохранить", fg_color=PURPLE, hover_color=PURPLE_HOVER,
            text_color="white", height=42, font=ctk.CTkFont(FONT, 13, "bold"), command=self._save,
        ).pack(side="left", fill="x", expand=True, padx=(6, 0))
        self.master_app._apply_typography(self)

    def _place_and_focus(self) -> None:
        try:
            x = self.master.winfo_rootx() + (self.master.winfo_width() - 500) // 2
            y = self.master.winfo_rooty() + 50
            self.geometry(f"+{max(0, x)}+{max(0, y)}")
            self.grab_set()
            self.focus_force()
        except Exception:
            pass

    def _entry(self, parent, label: str, variable: ctk.StringVar) -> None:
        SurfaceLabel(parent, text=label, font=ctk.CTkFont(FONT, 12, "bold"),
                     text_color=MUTED).pack(anchor="w", pady=(0, 6))
        ctk.CTkEntry(parent, textvariable=variable, height=40, fg_color=PANEL_ALT,
                     border_color=BORDER, text_color=TEXT,
                     font=ctk.CTkFont(FONT, 13)).pack(fill="x", pady=(0, 12))

    def _listen_for_key(self) -> None:
        self.key_button.configure(text="Ожидаю нажатие…")
        self.key_button.focus_set()

    def _capture_key(self, event) -> str:
        self.key_code = int(event.keycode)
        self.key_name = friendly_key_name(event.keysym)
        self.key_button.configure(text=self.key_name)
        return "break"

    @staticmethod
    def _number(value: str, label: str, minimum: int, maximum: int) -> int:
        try:
            number = int(value.strip())
        except ValueError as exc:
            raise ValueError(f"«{label}» должно быть целым числом.") from exc
        if not minimum <= number <= maximum:
            raise ValueError(f"«{label}»: допустимо от {minimum} до {maximum}.")
        return number

    def _save(self) -> None:
        try:
            repeats = self._number(self.repeats_var.get(), "Количество", 1, 100000)
            hold = self._number(self.hold_var.get(), "Время удержания", 0, 60000)
            if self.kind in {"click", "pointer"}:
                if self.kind == "click":
                    x = self._number(self.x_var.get(), "Координата X", -100000, 100000)
                    y = self._number(self.y_var.get(), "Координата Y", -100000, 100000)
                else:
                    x = y = 0
                key_code, key_name, button = 0, "", BUTTON_CODES[self.button_var.get()]
            else:
                x = y = 0
                button = "left"
                key_code, key_name = self.key_code, self.key_name
                if not key_code:
                    raise ValueError("Нажмите клавишу для этого действия.")
                reserved = self.master_app.settings.reserved_key_codes
                if key_code in reserved:
                    raise ValueError(f"{reserved[key_code]} используется программой. Выберите другую клавишу.")
            action = Action(
                id=self.original.id if self.original else Action().id,
                kind=self.kind, name=self.name_var.get().strip()[:80],
                x=x, y=y, button=button, key_code=key_code, key_name=key_name,
                repeats=repeats, hold_ms=hold,
                enabled=self.original.enabled if self.original else True,
            )
        except ValueError as exc:
            self.error_label.configure(text=str(exc))
            return
        self.on_save(action)
        self._close()

    def _close(self) -> None:
        self.master_app.editor_open = False
        try:
            self.grab_release()
        except Exception:
            pass
        self.destroy()


class PulseClickApp(UpdateUIMixin, ModernUIMixin, BattleUIMixin, ctk.CTk):
    def __init__(self) -> None:
        # Text labels sit directly on the composited window/panel artwork.
        # Only explicit badges (status, action icons) should paint a background.
        ctk.ThemeManager.theme["CTkLabel"]["fg_color"] = "transparent"
        super().__init__()
        ctk.set_appearance_mode("dark")
        self.title("PulseClick — умный авто-кликер")
        self.geometry("1200x820")
        self.minsize(1120, 800)
        self.configure(fg_color=BG)
        self.editor_open = False
        self._closing = False
        self._toast_after: str | None = None
        self._tab_refresh_after: list[str] = []
        self._capture_active = False
        self._captured_batch: list[Action] = []
        self.capture_overlay: PointCaptureOverlay | None = None
        self.region_overlay: RegionCaptureOverlay | None = None
        self._region_open_after: str | None = None
        self._region_active = False
        self._fishing_pending_group: tuple[str, str] | None = None
        self._fishing_group_labels: dict[str, str] = {}
        self.remap_active: str | None = None
        self.mini_widget: MiniWidget | None = None

        profile = load_profile()
        self.actions = profile.actions
        self.fishing_targets = profile.fishing_targets
        self.settings = profile.settings
        self._init_battle(profile)
        self.active_mode = "actions"
        self.running_mode: str | None = None
        self._fishing_thumbnails = []
        self.title(self.t("app.title"))

        self.interval_var = ctk.StringVar()
        self.cycles_var = ctk.StringVar()
        self.delay_var = ctk.StringVar()
        self.cycle_mode_var = ctk.StringVar()
        self.minimize_var = ctk.BooleanVar()
        self.restore_var = ctk.BooleanVar()
        self.mini_var = ctk.BooleanVar()
        self.mini_full_access_var = ctk.BooleanVar()
        self.update_notifications_var = ctk.BooleanVar()
        self.language_var = ctk.StringVar()
        self.ui_mode_var = ctk.StringVar()
        self.font_family_var = ctk.StringVar()
        self.completion_toast_var = ctk.BooleanVar()
        self.window_opacity_var = ctk.DoubleVar()
        self.mini_style_var = ctk.StringVar()
        self.mini_interface_var = ctk.StringVar()
        self.mini_shape_var = ctk.StringVar()
        self.mini_frame_var = ctk.StringVar()
        self.mini_animation_var = ctk.StringVar()
        self.mini_accent_var = ctk.StringVar()
        self.mini_size_var = ctk.StringVar()
        self.cursor_enabled_var = ctk.BooleanVar()
        self.cursor_style_var = ctk.StringVar()
        self.cursor_color_var = ctk.StringVar()
        self.cursor_size_var = ctk.StringVar()
        self.fishing_confidence_var = ctk.DoubleVar()
        self.fishing_scan_var = ctk.StringVar()
        self.fishing_cooldown_var = ctk.StringVar()
        self.fishing_hold_var = ctk.StringVar()
        self.fishing_confirm_var = ctk.StringVar()
        self.fishing_brightness_var = ctk.DoubleVar()
        self.fishing_orb_var = ctk.BooleanVar()
        self.fishing_group_var = ctk.StringVar()
        self.fishing_region_var = ctk.StringVar()
        self.fishing_move_enabled_var = ctk.BooleanVar()
        self.fishing_move_summary_var = ctk.StringVar()
        self.fishing_movement_dialog = None
        self._sync_settings_ui()

        # Worker and native-hook threads never call Tk directly. They only put
        # callbacks into this queue; the main thread drains it when responsive.
        self._ui_events: queue.Queue = queue.Queue()
        self.cursor_manager = CursorManager()
        # A previously terminated process may have left its temporary pointer
        # installed globally. Idle startup always returns to the user's scheme.
        self.cursor_manager.reset_to_system_scheme()
        self.cursor_overlay = CursorOverlay(self)
        if self.settings.cursor_enabled:
            self.cursor_overlay.apply(self.settings)
        self.engine = AutomationEngine(dispatcher=self._ui_events.put)
        self.engine.on_status = self._on_engine_status
        self.engine.on_progress = self._on_engine_progress
        self.engine.on_finished = self._on_engine_finished
        self.engine.on_battle_progress = self._on_battle_progress
        self.engine.on_activity = self._engine_activity
        self.engine.translate = self.t
        self.hooks = GlobalHotkeyHook(self._hook_hotkey)
        self.hook_error: str | None = None
        try:
            self.hooks.start()
        except OSError as exc:
            self.hook_error = str(exc)

        self._ui_drain_after = self.after(40, self._drain_ui_events)
        self._build_ui()
        self._cycle_mode_changed()
        self._refresh_actions()
        self._refresh_fishing_targets()
        self.mini_widget = MiniWidget(self)
        if self.settings.mini_widget_enabled:
            self.after(250, self.mini_widget.show)
        self._centered = False
        self.bind("<Configure>", self._center_on_first_real_size)
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        icon = resource_path("pulseclick.ico")
        if icon.exists():
            self.after(200, lambda: self._set_icon(icon))
        if self.hook_error:
            self.after(500, lambda: self.toast("Глобальные горячие клавиши недоступны. Кнопки окна работают.", error=True))
        self._initialize_updates()

    def _set_icon(self, icon: Path) -> None:
        if self._closing:
            return
        try:
            self.iconbitmap(str(icon))
        except Exception:
            pass

    def _center_on_first_real_size(self, event) -> None:
        if event.widget is self:
            self._schedule_background_refresh()
        if self._centered or event.widget is not self or self.winfo_width() < 1000:
            return
        self._centered = True
        self._center_window()

    def _center_window(self) -> None:
        self.update_idletasks()
        width, height = self.winfo_width(), self.winfo_height()
        x = max(0, (self.winfo_screenwidth() - width) // 2)
        y = max(0, (self.winfo_screenheight() - height - 40) // 2)
        self.geometry(f"+{x}+{y}")

    def _schedule_background_refresh(self, _event=None) -> None:
        if self._closing:
            return
        previous = getattr(self, "_background_refresh_after", None)
        if previous:
            try:
                self.after_cancel(previous)
            except Exception:
                pass
        self._background_refresh_after = self.after(45, self._refresh_background_surfaces)

    def _cancel_tab_refreshes(self) -> None:
        for callback_id in self._tab_refresh_after:
            try:
                self.after_cancel(callback_id)
            except Exception:
                pass
        self._tab_refresh_after.clear()

    def _calculated_panel_color(self) -> str:
        # SurfaceCompositor supplies the actual opacity as pixels so nested
        # canvases never create mismatched bands.
        return AURORA_PANEL if self.settings.ui_mode == "modern" else PANEL

    def _apply_panel_palette(self) -> None:
        self.panel_color = self._calculated_panel_color()

    def _apply_window_background(self) -> None:
        """Load one root image; panels never receive crops of this artwork."""
        custom_path = Path(self.settings.window_image_path)
        use_custom = bool(self.settings.window_image_path) and custom_path.is_file()
        if not hasattr(self, "_background_label"):
            return
        try:
            if use_custom:
                background = custom_path
            else:
                background = resource_path("background.png")
            if self.settings.ui_mode == "modern" and not use_custom:
                image = self._modern_background()
            else:
                if not background.exists():
                    return
                with Image.open(background) as opened:
                    image = ImageOps.fit(
                        opened.convert("RGB"), (1600, 1000),
                        method=Image.Resampling.LANCZOS, centering=(0.5, 0.5),
                    )
            if use_custom:
                base_color = AURORA_BG if self.settings.ui_mode == "modern" else BG
                image = Image.blend(image, Image.new("RGB", image.size, base_color), 0.45)
            self._background_source = image
            self._background_fit_cache = {}
            self._background_image_key = None
            self._refresh_background_surfaces()
        except Exception:
            if use_custom:
                self.settings.window_image_path = ""
                self._apply_window_background()

    def _refresh_background_surfaces(self) -> None:
        """Project one continuous composition into every exposed work surface."""
        self._background_refresh_after = None
        if self._closing or getattr(self, "_in_background_refresh", False):
            return
        self._in_background_refresh = True
        try:
            self._apply_panel_palette()
            source = getattr(self, "_background_source", None)
            if source is None:
                return
            width, height = self.winfo_width(), self.winfo_height()
            if width < 100 or height < 100:
                return
            background_key = (id(source), width, height)
            cache = getattr(self, "_background_fit_cache", None)
            if cache is None:
                cache = self._background_fit_cache = {}
            background = cache.get(background_key)
            if background is None:
                if len(cache) >= 4:
                    cache.clear()
                background = ImageOps.fit(source, (width, height), method=Image.Resampling.LANCZOS)
                cache[background_key] = background
            self._background_source_display = background
            if getattr(self, "_background_image_key", None) != background_key:
                self._background_image = ctk.CTkImage(background, background, size=(width, height))
                self._background_label.configure(image=self._background_image)
                self._background_image_key = background_key
            if not hasattr(self, "_surface_compositor"):
                self._surface_compositor = SurfaceCompositor(self)
            self._surface_compositor.refresh(background, self.settings.window_opacity)
        finally:
            self._in_background_refresh = False

    def _apply_window_opacity(self) -> None:
        opacity = max(0, min(100, int(self.settings.window_opacity)))
        self.settings.window_opacity = opacity
        # The native window stays opaque: only the artwork of large panels
        # changes, so the desktop itself is never revealed.
        try:
            self.attributes("-alpha", 1.0)
        except Exception:
            pass
        if hasattr(self, "window_opacity_value"):
            self.window_opacity_value.configure(text=f"{opacity}%")
        self._schedule_background_refresh()

    def _build_ui(self) -> None:
        if self.settings.ui_mode == "modern":
            self._build_modern_ui()
            self._apply_typography()
            return
        self._background_refresh_after = None
        self.panel_color = self._calculated_panel_color()
        self._surface_compositor = SurfaceCompositor(self)
        self._background_label = SurfaceLabel(self, text="", fg_color="transparent", bg_color=BG)
        self._background_label.place(x=0, y=0, relwidth=1, relheight=1)
        self._background_label.lower()
        self._apply_window_background()
        self.grid_columnconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=0)
        self.grid_columnconfigure(2, weight=0)
        self.grid_rowconfigure(1, weight=1)

        self.header = ctk.CTkFrame(self, fg_color=BG, bg_color=BG, height=82, corner_radius=0)
        self.header.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 8))
        self.header.grid_columnconfigure(3, weight=1)
        star_path = resource_path("pulseclick-star.png")
        try:
            with Image.open(star_path) as opened:
                star = opened.convert("RGBA")
            self._star_image = ctk.CTkImage(star, star, size=(50, 50))
            SurfaceLabel(
                self.header, text="", image=self._star_image, width=50, height=50,
                fg_color="transparent", bg_color=BG,
            ).grid(row=0, column=0, rowspan=2, padx=(28, 13))
        except Exception:
            SurfaceLabel(
                self.header, text="★", width=50, height=50, fg_color="transparent", bg_color=BG,
                text_color=LAVENDER, font=ctk.CTkFont(FONT, 38, "bold"),
            ).grid(row=0, column=0, rowspan=2, padx=(28, 13))
        SurfaceLabel(self.header, text="PULSECLICK", text_color=TEXT,
                     fg_color="transparent", bg_color=BG,
                     font=ctk.CTkFont(FONT, 22, "bold")).grid(row=0, column=1, sticky="sw")
        SurfaceLabel(self.header, text="Кликай. Автоматически.", text_color=MUTED,
                     fg_color="transparent", bg_color=BG,
                     font=ctk.CTkFont(FONT, 11)).grid(row=1, column=1, sticky="nw")
        SurfaceLabel(self.header, text=f"v{__version__}", text_color=MUTED,
                     fg_color="transparent", bg_color=BG,
                     font=ctk.CTkFont(FONT, 11, "bold")).grid(
            row=0, column=3, rowspan=2, sticky="e", padx=(0, 28),
        )

        left = ctk.CTkFrame(
            self, fg_color=self.panel_color, bg_color=BG,
            corner_radius=22, border_width=0,
        )
        left.grid(row=1, column=0, sticky="nsew", padx=(28, 12), pady=8)
        left.grid_columnconfigure(0, weight=1)
        left.grid_rowconfigure(2, weight=1)
        self.left_panel = left

        title_bar = ctk.CTkFrame(left, fg_color=self.panel_color, bg_color=self.panel_color)
        title_bar.grid(row=0, column=0, sticky="ew", padx=20, pady=(20, 10))
        title_bar.grid_columnconfigure(1, weight=1)
        SurfaceLabel(title_bar, text="Сценарий действий", text_color=TEXT,
                     fg_color="transparent", bg_color=self.panel_color,
                     font=ctk.CTkFont(FONT, 18, "bold")).grid(row=0, column=0, sticky="w")
        self.clear_actions_button = ctk.CTkButton(
            title_bar, text=self.t("scenario.clear"), command=self._clear_actions,
            width=100, height=28, fg_color="transparent", bg_color=self.panel_color,
            hover_color="#49233F", border_width=1, border_color=BORDER, text_color=MUTED,
            font=ctk.CTkFont(FONT, 10, "bold"),
        )
        self.clear_actions_button.grid(row=0, column=2, sticky="e", padx=(0, 10))
        self.status_badge = SurfaceLabel(
            title_bar, text="●  ГОТОВ", text_color=GREEN, bg_color=self.panel_color,
            fg_color="#17332E", corner_radius=9, width=98, height=28,
            font=ctk.CTkFont(FONT, 10, "bold"),
        )
        self.status_badge.grid(row=0, column=3, sticky="e")

        add_bar = ctk.CTkFrame(left, fg_color=self.panel_color, bg_color=self.panel_color)
        add_bar.grid(row=1, column=0, sticky="ew", padx=20, pady=(0, 14))
        add_bar.grid_columnconfigure((0, 1), weight=1)
        self.add_point_button = ctk.CTkButton(
            add_bar, height=46, fg_color=PURPLE, bg_color=self.panel_color, corner_radius=14,
            hover_color=PURPLE_HOVER, text_color="white", font=ctk.CTkFont(FONT, 13, "bold"),
            command=self._toggle_capture,
        )
        self.add_point_button.grid(row=0, column=0, sticky="ew", padx=(0, 5))
        self.add_key_button = ctk.CTkButton(
            add_bar, text="⌨  Добавить клавишу", height=46, fg_color=PANEL_ALT,
            bg_color=self.panel_color, hover_color=ROW_HOVER, border_width=1,
            border_color=BORDER, corner_radius=14, text_color=TEXT,
            font=ctk.CTkFont(FONT, 13, "bold"), command=self._add_key,
        )
        self.add_key_button.grid(row=0, column=1, sticky="ew", padx=(5, 0))
        self.add_pointer_button = ctk.CTkButton(
            add_bar, text=self.t("scenario.add_pointer"), height=40, fg_color=PANEL_ALT,
            bg_color=self.panel_color, hover_color=ROW_HOVER, border_width=1,
            border_color=BORDER, corner_radius=13, text_color=CYAN,
            font=ctk.CTkFont(FONT, 12, "bold"), command=self._add_pointer,
        )
        self.add_pointer_button.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(8, 0))

        self.actions_scroll = ctk.CTkScrollableFrame(
            left, fg_color="#100A22", bg_color=self.panel_color, corner_radius=15,
            scrollbar_fg_color=PANEL_ALT, scrollbar_button_color=BORDER,
            scrollbar_button_hover_color=PURPLE,
        )
        self.actions_scroll.grid(row=2, column=0, sticky="nsew", padx=16, pady=(0, 10))
        self.summary_label = SurfaceLabel(left, text="", text_color=MUTED,
                                          fg_color="transparent", bg_color=self.panel_color,
                                          font=ctk.CTkFont(FONT, 11))
        self.summary_label.grid(row=3, column=0, sticky="w", padx=22, pady=(0, 16))

        right = ctk.CTkFrame(
            self, fg_color=self.panel_color, bg_color=BG, width=410, height=630,
            corner_radius=22, border_width=0,
        )
        right.grid(row=1, column=1, sticky="ns", padx=(0, 28), pady=8)
        right.grid_propagate(False)
        self.right_panel = right
        build_right_panel(self, right)

        footer = ctk.CTkFrame(self, fg_color=BG, bg_color=BG, height=38, corner_radius=0)
        footer.grid(row=2, column=0, columnspan=2, sticky="ew")
        footer.grid_columnconfigure(0, weight=1)
        self.status_label = SurfaceLabel(footer, text="ЛКМ — добавить точки, ПКМ — завершить и сохранить набор.",
                                         text_color=MUTED, fg_color="transparent", bg_color=BG,
                                         font=ctk.CTkFont(FONT, 12))
        self.status_label.grid(row=0, column=0, sticky="w", padx=(28, 0))
        self.hotkeys_label = SurfaceLabel(footer, text="", text_color="#8F7BB5",
                                          fg_color="transparent", bg_color=BG,
                                          font=ctk.CTkFont(FONT, 11))
        self.hotkeys_label.grid(row=0, column=1, sticky="e", padx=(0, 28))
        self._refresh_hotkey_ui()
        self._localize_static_widgets(self)
        self._refresh_window_image_caption()
        self._refresh_mini_image_caption()
        self._apply_window_opacity()
        self._apply_typography()

    def _section_changed(self) -> None:
        if not hasattr(self, "section_tabs"):
            return
        selected = self.section_tabs.get()
        self.active_mode = next((
            mode for mode in ("fishing", "battle")
            if selected == self.t(f"tabs.{mode}")
        ), "actions")
        self._sync_modern_navigation()
        self._cancel_tab_refreshes()
        self._tab_refresh_after.append(self.after_idle(self._refresh_background_surfaces))
        # CTkTabview removes the previously visible tab after 100 ms. Keep one
        # deferred verification pass instead of redrawing every surface 4 times.
        self._tab_refresh_after.append(self.after(180, self._refresh_background_surfaces))

    def t(self, name: str, /, **values) -> str:
        return translate(self.settings.language, name, **values)

    def _localize_static_widgets(self, parent) -> None:
        from .i18n import RU
        reverse = {text: key for key, text in RU.items()}
        for widget in parent.winfo_children():
            try:
                text = widget.cget("text")
                if text in reverse:
                    widget.configure(text=self.t(reverse[text]))
            except Exception:
                pass
            self._localize_static_widgets(widget)

    def option_map(self, kind: str) -> dict[str, str]:
        codes = {
            "ui_mode": {
                "modern": "custom.ui_mode_modern", "classic": "custom.ui_mode_classic",
            },
            "mini_style": {
                "badge": "custom.style_badge", "orbit": "custom.style_orbit",
                "capsule": "custom.style_capsule", "crystal": "custom.style_crystal",
                "halo": "custom.style_halo", "comet": "custom.style_comet", "nova": "custom.style_nova",
                "nebula": "custom.style_nebula", "dock": "custom.style_dock",
                "quantum": "custom.style_quantum", "angular": "custom.style_angular",
            },
            "mini_interface": {"classic": "mini.interface_classic", "radial": "mini.interface_radial"},
            "mini_shape": {"rounded": "custom.shape_rounded", "circle": "custom.shape_circle", "square": "custom.shape_square"},
            "mini_frame": {
                "solid": "custom.frame_solid", "double": "custom.frame_double",
                "corners": "custom.frame_corners", "dash": "custom.frame_dash",
            },
            "mini_animation": {
                "none": "custom.anim_none", "pulse": "custom.anim_pulse", "glow": "custom.anim_glow",
                "flow": "custom.anim_flow", "chase": "custom.anim_chase", "rainbow": "custom.anim_rainbow",
                "breathe": "custom.anim_breathe", "spark": "custom.anim_spark", "wave": "custom.anim_wave",
            },
            "cursor_style": {"arrow": "cursor.arrow", "crosshair": "cursor.crosshair", "circle": "cursor.circle", "diamond": "cursor.diamond", "custom": "cursor.custom"},
            "color": {
                "#8B5CF6": "color.purple", "#67E8F9": "color.cyan", "#6EE7B7": "color.green",
                "#FB7185": "color.red", "#F6F0FF": "color.white", "#60A5FA": "color.blue",
                "#FBBF24": "color.amber", "#F472B6": "color.fuchsia",
            },
        }
        return {code: self.t(key) for code, key in codes[kind].items()}

    def option_labels(self, kind: str) -> list[str]:
        return list(self.option_map(kind).values())

    def option_label(self, kind: str, code: str) -> str:
        options = self.option_map(kind)
        return options.get(code, next(iter(options.values())))

    def option_code(self, kind: str, label: str) -> str:
        options = self.option_map(kind)
        return next((code for code, text in options.items() if text == label), next(iter(options)))

    def font_family_options(self) -> list[str]:
        return list(FONT_FAMILIES)

    def _font_text_color(self, default: str) -> str:
        # Standard theme roles stay intact until an explicit custom RGB color.
        return self.settings.font_color if self.settings.font_color != "#F6F0FF" else default

    def _apply_typography(self, widget=None) -> None:
        roots = [self] if widget is None else [widget]
        for root in roots:
            apply_typography(root, self.settings.font_family, self.settings.font_color)
        self._refresh_font_color_preview()
        if widget is None:
            self._sync_modern_navigation()
            self._schedule_background_refresh()

    def _refresh_font_color_preview(self) -> None:
        if not hasattr(self, "font_color_preview"):
            return
        color = self.settings.font_color
        self.font_color_preview.configure(border_color=color)
        self.font_color_preview_label.configure(text_color=color)
        font = self.font_color_preview_label.cget("font")
        if isinstance(font, ctk.CTkFont):
            font.configure(family=self.settings.font_family)
        self.font_color_value.configure(text=color)

    def _font_family_selected(self, selected: str) -> None:
        family = normalize_font_family(selected)
        self.font_family_var.set(family)
        if family == self.settings.font_family:
            return
        self.settings.font_family = family
        self._apply_typography()
        self._autosave()

    def _open_font_color_dialog(self) -> None:
        from .font_dialog import FontColorDialog

        dialog = getattr(self, "_font_color_dialog", None)
        if dialog is not None and dialog.winfo_exists():
            dialog.lift()
            dialog.focus_force()
            return
        self._font_color_dialog = FontColorDialog(
            self, self.settings.font_color, self.settings.font_family,
            self._font_color_selected,
        )

    def _font_color_selected(self, color: str) -> None:
        self.settings.font_color = normalize_font_color(color)
        self._apply_typography()
        self._autosave()

    def _language_selected(self, display: str) -> None:
        language = next((code for code, name in LANGUAGES.items() if name == display), "ru")
        if language == self.settings.language:
            return
        previous_mode = self.active_mode
        self.settings.language = language
        self._cancel_tab_refreshes()
        self._sync_settings_ui()
        self.title(self.t("app.title"))
        show_mini = bool(self.settings.mini_widget_enabled)
        if self.mini_widget:
            old_mini, self.mini_widget = self.mini_widget, None
            old_mini.destroy()
        for child in self.winfo_children():
            child.destroy()
        self._build_ui()
        self._cycle_mode_changed()
        self._refresh_actions()
        self._refresh_fishing_targets()
        self._refresh_mini_image_caption()
        previous_tab = previous_mode if previous_mode in {"fishing", "battle"} else "profile"
        self.section_tabs.set(self.t(f"tabs.{previous_tab}"))
        self._section_changed()
        self.mini_widget = MiniWidget(self)
        if show_mini:
            self.after(60, self.mini_widget.show)
        self._set_running_ui(self.engine.is_running)
        self._refresh_update_banner()
        self._autosave()

    def _interface_mode_changed(self, *_args) -> None:
        mode = self.option_code("ui_mode", self.ui_mode_var.get())
        if mode == self.settings.ui_mode:
            return
        if self.engine.is_running:
            self.ui_mode_var.set(self.option_label("ui_mode", self.settings.ui_mode))
            self.toast(self.t("error.stop_first"), error=True)
            return
        previous_tab = self.section_tabs.get()
        self.settings.ui_mode = mode
        self._cancel_tab_refreshes()
        show_mini = bool(self.settings.mini_widget_enabled)
        if self.mini_widget:
            old_mini, self.mini_widget = self.mini_widget, None
            old_mini.destroy()
        for child in self.winfo_children():
            child.destroy()
        self.configure(fg_color=AURORA_BG if mode == "modern" else BG)
        self._build_ui()
        self._cycle_mode_changed()
        self._refresh_actions()
        self._refresh_fishing_targets()
        self._refresh_mini_image_caption()
        if previous_tab in self.section_tabs._tab_dict:
            self.section_tabs.set(previous_tab)
        self._section_changed()
        self.mini_widget = MiniWidget(self)
        if show_mini:
            self.after(60, self.mini_widget.show)
        self._set_running_ui(False)
        self._refresh_update_banner()
        self._autosave()

    def _general_settings_changed(self, *_args) -> None:
        try:
            self._apply_settings_from_ui()
            self._autosave()
        except ValueError as exc:
            self.toast(str(exc), error=True)

    def _window_opacity_changed(self, value=None) -> None:
        raw_value = self.window_opacity_var.get() if value is None else value
        self.settings.window_opacity = max(0, min(100, round(float(raw_value))))
        if hasattr(self, "window_opacity_value"):
            self.window_opacity_value.configure(text=f"{self.settings.window_opacity}%")
        # Slider gestures coalesce into one redraw and one disk write.
        self._schedule_background_refresh()
        self._schedule_autosave()

    def _schedule_autosave(self) -> None:
        if self._closing:
            return
        previous = getattr(self, "_autosave_after", None)
        if previous:
            try:
                self.after_cancel(previous)
            except Exception:
                pass
        self._autosave_after = self.after(300, self._flush_autosave)

    def _flush_autosave(self) -> None:
        self._autosave_after = None
        if not self._closing:
            self._autosave()

    def _refresh_window_image_caption(self) -> None:
        if hasattr(self, "window_image_caption"):
            path = Path(self.settings.window_image_path)
            text = (self.t("custom.image_selected", name=path.name)
                    if self.settings.window_image_path else self.t("custom.window_default"))
            self.window_image_caption.configure(text=text)

    def _choose_window_image(self) -> None:
        path = filedialog.askopenfilename(
            parent=self, title=self.t("custom.window_upload"),
            filetypes=[("Images", "*.png *.jpg *.jpeg *.bmp *.gif *.webp")],
        )
        if not path:
            return
        try:
            with Image.open(path) as image:
                image.verify()
            destination = self._copy_asset(path, "window")
        except Exception:
            self.toast(self.t("error.image"), error=True)
            return
        self.settings.window_image_path = str(destination)
        self._apply_window_background()
        self._refresh_window_image_caption()
        self._autosave()
        self.toast(self.t("status.window_image"))

    def _reset_window_image(self) -> None:
        self.settings.window_image_path = ""
        self._apply_window_background()
        self._refresh_window_image_caption()
        self._autosave()
        self.toast(self.t("status.window_image_reset"))

    def _appearance_changed(self, *_args, force_mini: bool = False, force_cursor: bool = False) -> None:
        previous_mini = (
            self.settings.mini_style, self.settings.mini_interface, self.settings.mini_shape,
            self.settings.mini_frame, self.settings.mini_animation, self.settings.mini_accent,
            self.settings.mini_size, self.settings.mini_image_path,
        )
        previous_cursor = (
            self.settings.cursor_enabled, self.settings.cursor_style,
            self.settings.cursor_color, self.settings.cursor_size, self.settings.cursor_custom_path,
        )
        self.settings.mini_style = self.option_code("mini_style", self.mini_style_var.get())
        self.settings.mini_interface = self.option_code("mini_interface", self.mini_interface_var.get())
        self.settings.mini_shape = self.option_code("mini_shape", self.mini_shape_var.get())
        self.settings.mini_frame = self.option_code("mini_frame", self.mini_frame_var.get())
        self.settings.mini_animation = self.option_code("mini_animation", self.mini_animation_var.get())
        self.settings.mini_accent = self.option_code("color", self.mini_accent_var.get())
        self.settings.mini_size = int(self.mini_size_var.get())
        self.settings.cursor_enabled = bool(self.cursor_enabled_var.get())
        self.settings.cursor_style = self.option_code("cursor_style", self.cursor_style_var.get())
        self.settings.cursor_color = self.option_code("color", self.cursor_color_var.get())
        self.settings.cursor_size = int(self.cursor_size_var.get())
        current_mini = (
            self.settings.mini_style, self.settings.mini_interface, self.settings.mini_shape,
            self.settings.mini_frame, self.settings.mini_animation, self.settings.mini_accent,
            self.settings.mini_size, self.settings.mini_image_path,
        )
        current_cursor = (
            self.settings.cursor_enabled, self.settings.cursor_style,
            self.settings.cursor_color, self.settings.cursor_size, self.settings.cursor_custom_path,
        )
        mini_changed = force_mini or current_mini != previous_mini
        if self.mini_widget and mini_changed:
            if previous_mini[1] != self.settings.mini_interface:
                self.mini_widget.close_panel()
            self.mini_widget.apply_appearance()
            if self.mini_widget.radial_panel is not None:
                self.mini_widget.radial_panel.refresh()
        if force_cursor or current_cursor != previous_cursor:
            visual_ready = self.cursor_overlay.apply(self.settings) if self.settings.cursor_enabled else True
            cursor_active = self.engine.is_running and self.settings.cursor_enabled and visual_ready
            if cursor_active:
                self.cursor_overlay.start()
                if self.cursor_manager.apply(self.settings) is False:
                    self.toast(self.t("error.cursor"), error=True)
            else:
                # The custom pointer is valid only during an active run. Restoring
                # here also fixes a pointer left behind by an interrupted last run.
                self.cursor_overlay.stop()
                self.cursor_manager.restore()
                if self.engine.is_running and self.settings.cursor_enabled and not visual_ready:
                    self.toast(self.t("error.cursor"), error=True)
            self._sync_tk_cursor()
        if mini_changed:
            self._refresh_mini_image_caption()
        self._autosave()

    def _cursor_widgets(self):
        roots = [self]
        if self.mini_widget:
            roots.extend((self.mini_widget.badge, self.mini_widget.panel))
            roots.extend(self.mini_widget.extra_windows())
        for root in roots:
            yield root
            for child in root.winfo_children():
                yield from self._cursor_descendants(child)

    def _cursor_descendants(self, widget):
        for child in widget.winfo_children():
            yield child
            yield from self._cursor_descendants(child)

    def _sync_tk_cursor(self) -> None:
        """Apply the real .cur to Tk widgets, including hand/I-beam children."""
        originals = getattr(self, "_tk_cursor_originals", None)
        if originals is None:
            originals = self._tk_cursor_originals = {}
        active = self.cursor_manager.active and self.settings.cursor_enabled
        if active:
            try:
                cursor = "@" + cursor_file(self.settings).as_posix()
            except Exception:
                return
            for widget in self._cursor_widgets():
                try:
                    if widget not in originals:
                        originals[widget] = widget.cget("cursor") or ""
                    widget.configure(cursor=cursor)
                except Exception:
                    continue
            return
        for widget, cursor in list(originals.items()):
            try:
                if widget.winfo_exists():
                    widget.configure(cursor=cursor)
            except Exception:
                pass
        originals.clear()

    def _engine_activity(self, active: bool) -> None:
        if active:
            if self.settings.cursor_enabled:
                self.cursor_overlay.start()
            if self.cursor_manager.apply(self.settings) is False:
                self._ui_events.put(lambda: self.toast(self.t("error.cursor"), error=True))
        else:
            # Native hiding does not wait for the Tk event loop.
            self.cursor_overlay.stop()
            self.cursor_manager.restore()
        self._ui_events.put(self._sync_tk_cursor)

    def _refresh_mini_image_caption(self) -> None:
        if hasattr(self, "mini_image_caption"):
            path = Path(self.settings.mini_image_path)
            text = self.t("custom.image_selected", name=path.name) if self.settings.mini_image_path else self.t("custom.no_image")
            self.mini_image_caption.configure(text=text)

    def _choose_mini_image(self) -> None:
        path = filedialog.askopenfilename(parent=self, title=self.t("custom.upload_mini"),
                                          filetypes=[("Images", "*.png *.jpg *.jpeg *.bmp *.gif *.webp")])
        if not path:
            return
        from .gif_frames import GifTooLongError, load_mini_image_frames

        try:
            load_mini_image_frames(path)
            destination = self._copy_asset(path, "mini")
        except GifTooLongError:
            self.toast(self.t("error.gif_too_long"), error=True)
            return
        except Exception:
            self.toast(self.t("error.image"), error=True)
            return
        self.settings.mini_image_path = str(destination)
        self._appearance_changed(force_mini=True)
        self.toast(self.t("status.mini_image"))

    def _reset_mini_image(self) -> None:
        self.settings.mini_image_path = ""
        self._appearance_changed(force_mini=True)

    def _choose_cursor_image(self) -> None:
        path = filedialog.askopenfilename(parent=self, title=self.t("cursor.upload"),
                                          filetypes=[("Cursor / Images", "*.cur *.ani *.png *.jpg *.jpeg *.bmp *.gif *.webp")])
        if not path:
            return
        try:
            if Path(path).suffix.lower() not in {".cur", ".ani"}:
                with Image.open(path) as image:
                    image.verify()
            destination = self._copy_asset(path, "cursor")
        except Exception:
            self.toast(self.t("error.image"), error=True)
            return
        self.settings.cursor_custom_path = str(destination)
        self.settings.cursor_style = "custom"
        self.cursor_style_var.set(self.option_label("cursor_style", "custom"))
        self._appearance_changed(force_cursor=True)
        self.toast(self.t("status.cursor_image"))

    def _copy_asset(self, source: str, prefix: str) -> Path:
        source_path = Path(source)
        folder = default_profile_path().parent / "assets"
        folder.mkdir(parents=True, exist_ok=True)
        destination = folder / f"{prefix}-{uuid4().hex[:12]}{source_path.suffix.lower()}"
        shutil.copy2(source_path, destination)
        return destination

    def _setting_entry(self, parent, label: str, variable: ctk.StringVar, padx: int = 22) -> ctk.CTkEntry:
        background = parent.cget("fg_color")
        SurfaceLabel(parent, text=label, text_color=MUTED, wraplength=185,
                     fg_color="transparent", bg_color=background,
                     anchor="w", justify="left",
                     font=ctk.CTkFont(FONT, 12, "bold")).pack(
            fill="x", padx=(padx, padx + 14), pady=(0, 4),
        )
        entry = ctk.CTkEntry(parent, textvariable=variable, height=35, fg_color=PANEL_ALT,
                             bg_color=background, border_color=BORDER, text_color=TEXT,
                             font=ctk.CTkFont(FONT, 13))
        entry.pack(fill="x", padx=padx, pady=(0, 8))
        return entry

    def _sync_settings_ui(self) -> None:
        self.interval_var.set(str(self.settings.interval_ms))
        self.cycles_var.set(str(self.settings.cycles))
        self.delay_var.set(f"{self.settings.start_delay_ms / 1000:g}")
        self.cycle_mode_var.set(self.t("run.infinite_mode") if self.settings.infinite else self.t("run.cycles_mode"))
        self.minimize_var.set(self.settings.minimize_on_start)
        self.restore_var.set(self.settings.restore_cursor)
        self.mini_var.set(self.settings.mini_widget_enabled)
        self.mini_full_access_var.set(self.settings.mini_full_access)
        self.update_notifications_var.set(self.settings.update_notifications)
        self.language_var.set(LANGUAGES[self.settings.language])
        self.ui_mode_var.set(self.option_label("ui_mode", self.settings.ui_mode))
        self.font_family_var.set(self.settings.font_family)
        self.completion_toast_var.set(self.settings.completion_toast)
        self.window_opacity_var.set(self.settings.window_opacity)
        self.mini_style_var.set(self.option_label("mini_style", self.settings.mini_style))
        self.mini_interface_var.set(self.option_label("mini_interface", self.settings.mini_interface))
        self.mini_shape_var.set(self.option_label("mini_shape", self.settings.mini_shape))
        self.mini_frame_var.set(self.option_label("mini_frame", self.settings.mini_frame))
        self.mini_animation_var.set(self.option_label("mini_animation", self.settings.mini_animation))
        self.mini_accent_var.set(self.option_label("color", self.settings.mini_accent))
        self.mini_size_var.set(str(self.settings.mini_size))
        self.cursor_enabled_var.set(self.settings.cursor_enabled)
        self.cursor_style_var.set(self.option_label("cursor_style", self.settings.cursor_style))
        self.cursor_color_var.set(self.option_label("color", self.settings.cursor_color))
        self.cursor_size_var.set(str(self.settings.cursor_size))
        self.fishing_confidence_var.set(self.settings.fishing_confidence)
        self.fishing_scan_var.set(str(self.settings.fishing_scan_ms))
        self.fishing_cooldown_var.set(str(self.settings.fishing_cooldown_ms))
        self.fishing_hold_var.set(str(self.settings.fishing_hold_ms))
        self.fishing_confirm_var.set(str(self.settings.fishing_confirmations))
        self.fishing_brightness_var.set(self.settings.fishing_brightness)
        self.fishing_orb_var.set(self.settings.fishing_orb)
        self.fishing_move_enabled_var.set(self.settings.fishing_move_enabled)
        self._sync_fishing_region_label()
        self._sync_fishing_movement_summary()
        self._sync_battle_settings_ui()

    def _sync_fishing_movement_summary(self) -> None:
        if self.settings.fishing_move_enabled:
            action = self.t({
                "key": "fishing.action_key",
                "key_click": "fishing.action_key_click",
            }.get(self.settings.fishing_interaction_mode, "fishing.action_click"))
            text = self.t(
                "fishing.move_summary", forward=self.settings.fishing_move_forward_name,
                left=self.settings.fishing_move_left_name, right=self.settings.fishing_move_right_name,
                seconds=f"{self.settings.fishing_move_duration_ms / 1000:.1f}", action=action,
            )
        else:
            text = self.t("fishing.move_summary_off")
        self.fishing_move_summary_var.set(text)
        if hasattr(self, "fishing_move_summary_label"):
            self.fishing_move_summary_label.configure(text=text)

    def _fishing_move_changed(self, *_args) -> None:
        self.settings.fishing_move_enabled = bool(self.fishing_move_enabled_var.get())
        self._sync_fishing_movement_summary()
        self._schedule_autosave()

    def _open_fishing_movement(self) -> None:
        dialog = self.fishing_movement_dialog
        if dialog is not None and dialog.winfo_exists():
            dialog.lift()
            dialog.focus_force()
            return
        if self.engine.is_running or self._capture_active or self._region_active or self.editor_open:
            self.toast(self.t("error.stop_first"), error=True)
            return
        from .movement_dialog import FishingMovementDialog
        self.fishing_movement_dialog = FishingMovementDialog(self, self._fishing_movement_saved)

    def _fishing_movement_saved(self, settings: Settings) -> None:
        self.settings = settings
        self._sync_settings_ui()
        self._autosave()
        self.toast(self.t("fishing.movement_saved"))

    def _fishing_confidence_changed(self, value=None) -> None:
        raw_value = self.fishing_confidence_var.get() if value is None else value
        self.settings.fishing_confidence = max(50, min(99, round(float(raw_value))))
        if hasattr(self, "fishing_confidence_value"):
            self.fishing_confidence_value.configure(text=f"{self.settings.fishing_confidence}%")
        self._schedule_autosave()

    def _fishing_brightness_changed(self, value=None) -> None:
        raw_value = self.fishing_brightness_var.get() if value is None else value
        self.settings.fishing_brightness = max(0, min(100, round(float(raw_value))))
        if hasattr(self, "fishing_brightness_value"):
            self.fishing_brightness_value.configure(text=str(self.settings.fishing_brightness))
        self._schedule_autosave()

    def _fishing_orb_changed(self, *_args) -> None:
        self.settings.fishing_orb = bool(self.fishing_orb_var.get())
        self._schedule_autosave()

    def _fishing_confirmations_changed(self, *_args) -> None:
        self.settings.fishing_confirmations = max(1, min(5, int(self.fishing_confirm_var.get())))
        self._schedule_autosave()

    def _apply_fishing_settings_from_ui(self) -> None:
        try:
            scan = int(self.fishing_scan_var.get().strip())
            cooldown = int(self.fishing_cooldown_var.get().strip())
            hold = int(self.fishing_hold_var.get().strip())
            confirmations = int(self.fishing_confirm_var.get().strip())
        except ValueError as exc:
            raise ValueError(self.t("error.fishing_numbers")) from exc
        if (
            not 100 <= scan <= 10000 or not 0 <= cooldown <= 60000
            or not 0 <= hold <= 5000 or not 1 <= confirmations <= 5
        ):
            raise ValueError(self.t("error.fishing_numbers"))
        self._fishing_confidence_changed()
        self._fishing_brightness_changed()
        self._fishing_orb_changed()
        self.settings.fishing_scan_ms = scan
        self.settings.fishing_cooldown_ms = cooldown
        self.settings.fishing_hold_ms = hold
        self.settings.fishing_confirmations = confirmations

    def _refresh_hotkey_ui(self) -> None:
        capture = self.settings.capture_hotkey_name
        start = self.settings.start_hotkey_name
        stop = self.settings.stop_hotkey_name
        if hasattr(self, "add_point_button"):
            self.add_point_button.configure(text=self.t("scenario.add_points", key=capture))
        if hasattr(self, "start_button") and not self.engine.is_running:
            self.start_button.configure(text=self.t("run.start", key=start))
        if hasattr(self, "fishing_start_button") and not self.engine.is_running:
            self.fishing_start_button.configure(text=self.t("fishing.start", key=start))
        if hasattr(self, "battle_start_button") and not self.engine.is_running:
            self.battle_start_button.configure(text=self.t("battle.start", key=start))
        if hasattr(self, "hotkeys_label"):
            self.hotkeys_label.configure(text=self.t("footer.hotkeys", capture=capture, start=start, stop=stop))
        if self.mini_widget:
            self.mini_widget.refresh_hotkeys()

    def _cycle_mode_changed(self, *_args) -> None:
        finite = self.cycle_mode_var.get() == self.t("run.cycles_mode")
        self.cycles_entry.configure(state="normal" if finite else "disabled")

    def _apply_settings_from_ui(self) -> None:
        try:
            interval = int(self.interval_var.get().strip())
            cycles = int(self.cycles_var.get().strip())
            delay = float(self.delay_var.get().strip().replace(",", "."))
        except ValueError as exc:
            raise ValueError(self.t("error.numbers")) from exc
        if not 0 <= interval <= 3600000:
            raise ValueError(self.t("error.interval"))
        if not 1 <= cycles <= 1000000:
            raise ValueError(self.t("error.cycles"))
        if not 0 <= delay <= 60:
            raise ValueError(self.t("error.delay"))
        self.settings.interval_ms = interval
        self.settings.cycles = cycles
        self.settings.infinite = self.cycle_mode_var.get() == self.t("run.infinite_mode")
        self.settings.start_delay_ms = round(delay * 1000)
        self.settings.minimize_on_start = bool(self.minimize_var.get())
        self.settings.restore_cursor = bool(self.restore_var.get())
        self.settings.mini_widget_enabled = bool(self.mini_var.get())
        self.settings.mini_full_access = bool(self.mini_full_access_var.get())
        self.settings.update_notifications = bool(self.update_notifications_var.get())
        self.settings.completion_toast = bool(self.completion_toast_var.get())

    def _refresh_actions(self) -> None:
        for child in self.actions_scroll.winfo_children():
            child.destroy()
        if not self.actions:
            empty = ctk.CTkFrame(
                self.actions_scroll, fg_color="#100A22", bg_color="#100A22",
            )
            empty.pack(fill="both", expand=True, pady=70)
            SurfaceLabel(
                empty, text="✦", text_color=PURPLE,
                fg_color="transparent", bg_color="#100A22",
                font=ctk.CTkFont(FONT, 42, "bold"),
            ).pack()
            SurfaceLabel(
                empty, text=self.t("scenario.empty"), text_color=TEXT,
                fg_color="transparent", bg_color="#100A22",
                font=ctk.CTkFont(FONT, 16, "bold"),
            ).pack(pady=(6, 4))
            SurfaceLabel(
                empty, text=self.t("scenario.empty_hint", key=self.settings.capture_hotkey_name),
                text_color=MUTED, justify="center", font=ctk.CTkFont(FONT, 12),
                fg_color="transparent", bg_color="#100A22",
            ).pack()
        for index, action in enumerate(self.actions):
            self._action_row(index, action)
        self._update_summary()
        self._apply_dynamic_theme(self.actions_scroll)

    def _action_row(self, index: int, action: Action) -> None:
        row = ctk.CTkFrame(self.actions_scroll, fg_color=ROW, bg_color="#100A22",
                           corner_radius=13, height=76, border_width=1, border_color="#342354")
        row.pack(fill="x", padx=4, pady=4)
        row.grid_columnconfigure(2, weight=1)
        enabled_var = ctk.BooleanVar(value=action.enabled)
        ctk.CTkCheckBox(row, text="", variable=enabled_var, width=24, height=24,
                        fg_color=PURPLE, bg_color=ROW, hover_color=PURPLE_HOVER,
                        border_color=BORDER,
                        command=lambda a=action, v=enabled_var: self._toggle_action(a, v.get())).grid(
            row=0, column=0, rowspan=2, padx=(12, 8), pady=14)
        badge = SurfaceLabel(row, text={"click": "●", "pointer": "◉", "key": "⌨"}[action.kind], width=34, height=34,
                             corner_radius=11, fg_color="#342056" if action.kind == "click" else "#183345",
                             bg_color=ROW, text_color=LAVENDER if action.kind == "click" else CYAN,
                             font=ctk.CTkFont(FONT, 16, "bold"))
        badge.grid(row=0, column=1, rowspan=2, padx=(0, 10))
        color = TEXT if action.enabled else MUTED
        SurfaceLabel(row, text=f"{index + 1}.  {action.display_name}", text_color=color,
                     fg_color="transparent", bg_color=ROW,
                     font=ctk.CTkFont(FONT, 13, "bold"), anchor="w").grid(row=0, column=2, sticky="ew", pady=(13, 0))
        SurfaceLabel(row, text=action.details, text_color=MUTED,
                     fg_color="transparent", bg_color=ROW,
                     font=ctk.CTkFont(FONT, 11), anchor="w").grid(row=1, column=2, sticky="ew", pady=(0, 13))
        controls = ctk.CTkFrame(row, fg_color=ROW, bg_color=ROW)
        controls.grid(row=0, column=3, rowspan=2, padx=8)
        for text, command, hover in (
            ("↑", lambda i=index: self._move_action(i, -1), ROW_HOVER),
            ("↓", lambda i=index: self._move_action(i, 1), ROW_HOVER),
            ("✎", lambda a=action: self._edit_action(a), ROW_HOVER),
            ("×", lambda a=action: self._delete_action(a), "#49233F"),
        ):
            ctk.CTkButton(controls, text=text, width=30, height=32, fg_color="transparent",
                          bg_color=ROW, hover_color=hover, text_color=MUTED,
                          font=ctk.CTkFont(FONT, 14, "bold"),
                          command=command).pack(side="left", padx=1)

    def _update_summary(self) -> None:
        active = [action for action in self.actions if action.enabled]
        operations = sum(action.repeats for action in active)
        suffix = self.t("scenario.infinite") if self.settings.infinite else self.t("scenario.cycles", count=self.settings.cycles)
        self.summary_label.configure(text=self.t("scenario.summary", active=len(active), total=len(self.actions), operations=operations, mode=suffix))

    def _toggle_action(self, action: Action, enabled: bool) -> None:
        action.enabled = enabled
        self._refresh_actions()
        self._autosave()

    def _move_action(self, index: int, delta: int) -> None:
        new_index = index + delta
        if 0 <= new_index < len(self.actions):
            self.actions[index], self.actions[new_index] = self.actions[new_index], self.actions[index]
            self._refresh_actions()
            self._autosave()

    def _delete_action(self, action: Action) -> None:
        self.actions = [item for item in self.actions if item.id != action.id]
        self._refresh_actions()
        self._autosave()
        self.toast(self.t("status.action_deleted"))

    def _clear_actions(self) -> None:
        if self.engine.is_running:
            self.toast(self.t("error.stop_first"), error=True)
            return
        if self._capture_active:
            self.toast(self.t("error.capture_first"), error=True)
            return
        if not self.actions:
            return
        confirmed = messagebox.askyesno(
            self.t("scenario.clear_title"), self.t("scenario.clear_confirm"), parent=self,
        )
        if not confirmed:
            return
        self.actions.clear()
        self._refresh_actions()
        self._autosave()
        self.toast(self.t("status.actions_cleared"))

    def _edit_action(self, action: Action) -> None:
        if self.engine.is_running:
            self.toast(self.t("error.stop_first"), error=True)
            return
        if self.editor_open:
            return
        editor = KeyActionEditor if action.kind == "key" else ActionEditor
        editor(self, action, self._save_edited_action)

    def _save_edited_action(self, edited: Action) -> None:
        for index, action in enumerate(self.actions):
            if action.id == edited.id:
                self.actions[index] = edited
                break
        self._refresh_actions()
        self._autosave()
        self.toast(self.t("status.saved"))

    def _add_key(self) -> None:
        if self.engine.is_running or self.editor_open:
            return
        KeyActionEditor(self, Action(kind="key"), self._append_action)

    def _add_pointer(self) -> None:
        if self.engine.is_running:
            return
        self._append_action(Action(kind="pointer"))
        self.toast(self.t("status.pointer_added"))

    def _append_action(self, action: Action) -> None:
        self.actions.append(action)
        self._refresh_actions()
        self._autosave()
        self.toast("Действие добавлено в конец сценария.")

    def _toggle_capture(self) -> None:
        if self._capture_active:
            self._finish_capture()
        else:
            self._start_capture()

    def _start_capture(self) -> None:
        if self._capture_active:
            return
        if self.engine.is_running or self.editor_open:
            self.toast("Остановите сценарий и закройте редактор перед выбором точек.", error=True)
            return
        self._cancel_hotkey_remap()
        if self.mini_widget:
            self.mini_widget.close_panel()
        self._close_capture_overlay()
        self._captured_batch.clear()
        self._capture_active = True
        self.capture_overlay = PointCaptureOverlay(
            self, self._point_captured, self._finish_capture, self._cancel_capture,
        )
        self.status_badge.configure(text=self.t("run.selecting"), text_color=CYAN, fg_color="#183345")
        self.add_point_button.configure(text=self.t("scenario.capturing"), fg_color=RED, hover_color=RED_HOVER)
        self.status_label.configure(text=self.t("status.capture"))

    def _close_capture_overlay(self) -> None:
        overlay, self.capture_overlay = self.capture_overlay, None
        if overlay:
            overlay.close()

    def _reset_capture_ui(self) -> None:
        self._close_capture_overlay()
        self._restore_window()
        self.add_point_button.configure(
            text=self.t("scenario.add_points", key=self.settings.capture_hotkey_name),
            fg_color=PURPLE, hover_color=PURPLE_HOVER,
        )
        self.status_badge.configure(text=self.t("run.ready"), text_color=self._font_text_color(GREEN), fg_color="#17332E")

    def _cancel_capture(self) -> None:
        if not self._capture_active:
            self._close_capture_overlay()
            return
        self._capture_active = False
        self._captured_batch.clear()
        self._reset_capture_ui()
        self.status_label.configure(text="Выбор отменён. Точки текущего набора не добавлены.")

    def _point_captured(self, x: int, y: int) -> None:
        if not self._capture_active:
            return
        self._captured_batch.append(Action(kind="click", x=x, y=y))
        if self.capture_overlay:
            self.capture_overlay.set_count(len(self._captured_batch))
        # No save, engine start, cursor movement or window close happens here.

    def _finish_capture(self) -> None:
        if not self._capture_active:
            return
        self._capture_active = False
        batch = list(self._captured_batch)
        self._captured_batch.clear()
        first_number = len(self.actions) + 1
        for offset, action in enumerate(batch):
            action.name = f"Точка {first_number + offset}"
        self.actions.extend(batch)
        self._reset_capture_ui()
        if batch:
            self._refresh_actions()
            self._autosave()
            self.status_label.configure(
                text=f"Сохранено точек: {len(batch)}. Теперь можно запускать сценарий кнопкой или {self.settings.start_hotkey_name}."
            )
        else:
            self.status_label.configure(text="Выбор завершён без добавления точек.")

    def _fishing_groups(self) -> dict[str, dict]:
        groups: dict[str, dict] = {}
        for target in self.fishing_targets:
            if target.group_id not in groups:
                index = len(groups) + 1
                groups[target.group_id] = {
                    "name": target.group_name or self.t("fishing.group_default", index=index),
                    "enabled": target.group_enabled,
                    "targets": [],
                }
            groups[target.group_id]["targets"].append(target)
        return groups

    def _fishing_group_menu_values(self) -> list[str]:
        values: list[str] = []
        labels: dict[str, str] = {}
        groups = self._fishing_groups()
        for index, (group_id, group) in enumerate(groups.items(), 1):
            label = group["name"]
            if label in labels:
                label = f"{label} #{index}"
            labels[label] = group_id
            values.append(label)
        if self._fishing_pending_group is not None:
            group_id, label = self._fishing_pending_group
            if group_id not in groups:
                labels[label] = group_id
                values.append(label)
        if not values:
            label = self.t("fishing.group_default", index=1)
            labels[label] = "group-1"
            values.append(label)
        self._fishing_group_labels = labels
        return values

    def _refresh_fishing_group_menu(self) -> None:
        values = self._fishing_group_menu_values()
        if self.fishing_group_var.get() not in values:
            self.fishing_group_var.set(values[0])
        if hasattr(self, "fishing_group_menu"):
            self.fishing_group_menu.configure(values=values)

    def _fishing_group_selected(self, _value=None) -> None:
        self._fishing_pending_group = None

    def _create_fishing_group(self) -> None:
        if self.engine.is_running:
            self.toast(self.t("error.stop_first"), error=True)
            return
        groups = self._fishing_groups()
        if len(groups) >= 5 or self._fishing_pending_group is not None:
            self.toast(self.t("error.fishing_group_limit"), error=True)
            return
        group_id = f"group-{uuid4().hex[:12]}"
        name = self.t("fishing.group_default", index=len(groups) + 1)
        self._fishing_pending_group = (group_id, name)
        self._refresh_fishing_group_menu()
        self.fishing_group_var.set(name)
        self.toast(self.t("fishing.group_created"))

    def _selected_fishing_group(self) -> tuple[str, str]:
        if not self._fishing_group_labels:
            self._refresh_fishing_group_menu()
        selected = self.fishing_group_var.get()
        if selected not in self._fishing_group_labels:
            self._refresh_fishing_group_menu()
            selected = self.fishing_group_var.get()
        return self._fishing_group_labels[selected], selected.split(" #")[0]

    def _add_fishing_targets(self) -> None:
        if self.engine.is_running:
            self.toast(self.t("error.stop_first"), error=True)
            return
        group_id, group_name = self._selected_fishing_group()
        groups = self._fishing_groups()
        if group_id not in groups and len(groups) >= 5:
            self.toast(self.t("error.fishing_group_limit"), error=True)
            return
        current = len(groups.get(group_id, {}).get("targets", []))
        remaining = 5 - current
        if remaining <= 0:
            self.toast(self.t("error.fishing_limit"), error=True)
            return
        paths = filedialog.askopenfilenames(
            parent=self, title=self.t("fishing.add"),
            filetypes=[("Images", "*.png *.jpg *.jpeg *.bmp *.gif *.webp")],
        )
        if not paths:
            return
        added = 0
        invalid = 0
        for path in paths[:remaining]:
            try:
                with Image.open(path) as image:
                    image.verify()
                destination = self._copy_asset(path, "fishing")
            except Exception:
                invalid += 1
                continue
            self.fishing_targets.append(FishingTarget(
                path=str(destination), name=Path(path).name, enabled=True,
                group_id=group_id, group_name=group_name, group_enabled=True,
            ))
            added += 1
        if added and self._fishing_pending_group is not None:
            if self._fishing_pending_group[0] == group_id:
                self._fishing_pending_group = None
        if len(paths) > remaining:
            self.toast(self.t("error.fishing_limit"), error=True)
        elif invalid:
            self.toast(self.t("error.fishing_image"), error=True)
        elif added:
            self.toast(self.t("fishing.loaded", count=added))
        self._refresh_fishing_targets()
        self._autosave()

    def _refresh_fishing_targets(self) -> None:
        groups = self._fishing_groups()
        self._refresh_fishing_group_menu()
        if not hasattr(self, "fishing_scroll"):
            return
        self._fishing_thumbnails = []
        for child in self.fishing_scroll.winfo_children():
            child.destroy()
        self.fishing_count_label.configure(text=self.t(
            "fishing.group_count", groups=len(groups), count=len(self.fishing_targets),
        ))
        for group_id, group in groups.items():
            header = ctk.CTkFrame(
                self.fishing_scroll, fg_color="transparent", bg_color=PANEL_ALT,
            )
            header.pack(fill="x", padx=4, pady=(7, 0))
            group_enabled = ctk.BooleanVar(value=group["enabled"])
            ctk.CTkCheckBox(
                header, text="", variable=group_enabled, width=22, height=22,
                fg_color=PURPLE, bg_color=PANEL_ALT, hover_color=PURPLE_HOVER,
                border_color=BORDER,
                command=lambda selected=group_id, var=group_enabled: self._toggle_fishing_group(selected, var.get()),
            ).pack(side="left", padx=(5, 3))
            SurfaceLabel(
                header, text=self.t("fishing.group_samples", name=group["name"], count=len(group["targets"])),
                text_color=TEXT if group["enabled"] else MUTED,
                fg_color="transparent", bg_color=PANEL_ALT,
                font=ctk.CTkFont(FONT, 11, "bold"),
            ).pack(side="left", padx=4, pady=4)
            for target in group["targets"]:
                row = ctk.CTkFrame(self.fishing_scroll, fg_color=ROW, bg_color=PANEL_ALT,
                                   corner_radius=10, height=66)
                row.pack(fill="x", padx=3, pady=3)
                row.grid_columnconfigure(2, weight=1)
                enabled_var = ctk.BooleanVar(value=target.enabled)
                ctk.CTkCheckBox(
                    row, text="", variable=enabled_var, width=22, height=22,
                    fg_color=PURPLE, bg_color=ROW, hover_color=PURPLE_HOVER, border_color=BORDER,
                    command=lambda item=target, var=enabled_var: self._toggle_fishing_target(item, var.get()),
                ).grid(row=0, column=0, padx=(8, 4), pady=12)
                dimensions = ""
                try:
                    with Image.open(target.path) as opened:
                        source = opened.convert("RGBA")
                        dimensions = f"{opened.width} × {opened.height} px"
                        contained = ImageOps.contain(source, (46, 46), method=Image.Resampling.LANCZOS)
                        preview = Image.new("RGBA", (46, 46), (12, 21, 37, 255))
                        preview.paste(
                            contained, ((46 - contained.width) // 2, (46 - contained.height) // 2),
                            contained,
                        )
                    thumbnail = ctk.CTkImage(preview, preview, size=(46, 46))
                    self._fishing_thumbnails.append(thumbnail)
                    SurfaceLabel(row, text="", image=thumbnail, width=46, height=46,
                                 fg_color="transparent", bg_color=ROW).grid(row=0, column=1, padx=4)
                except Exception:
                    SurfaceLabel(row, text="?", width=46, height=46, text_color=RED,
                                 fg_color="transparent", bg_color=ROW).grid(row=0, column=1, padx=4)
                name = target.name or Path(target.path).name
                short_name = name if len(name) <= 25 else name[:22] + "…"
                SurfaceLabel(
                    row, text=short_name + (f"\n{dimensions}" if dimensions else ""),
                    text_color=TEXT if target.enabled and target.group_enabled else MUTED,
                    anchor="w", justify="left", fg_color="transparent", bg_color=ROW,
                    font=ctk.CTkFont(FONT, 10, "bold"),
                ).grid(row=0, column=2, sticky="ew", padx=5)
                ctk.CTkButton(
                    row, text="×", width=30, height=32, fg_color="transparent", bg_color=ROW,
                    hover_color="#49233F", text_color=MUTED,
                    font=ctk.CTkFont(FONT, 15, "bold"),
                    command=lambda item=target: self._delete_fishing_target(item),
                ).grid(row=0, column=3, padx=(2, 7))
        self._apply_dynamic_theme(self.fishing_scroll)

    def _toggle_fishing_group(self, group_id: str, enabled: bool) -> None:
        if self.engine.is_running:
            self._refresh_fishing_targets()
            return
        for target in self.fishing_targets:
            if target.group_id == group_id:
                target.group_enabled = bool(enabled)
        self._refresh_fishing_targets()
        self._autosave()

    def _toggle_fishing_target(self, target: FishingTarget, enabled: bool) -> None:
        if self.engine.is_running:
            self._refresh_fishing_targets()
            return
        target.enabled = bool(enabled)
        self._refresh_fishing_targets()
        self._autosave()

    def _delete_fishing_target(self, target: FishingTarget) -> None:
        if self.engine.is_running:
            self.toast(self.t("error.stop_first"), error=True)
            return
        self.fishing_targets = [item for item in self.fishing_targets if item.id != target.id]
        self._refresh_fishing_targets()
        self._autosave()
        self.toast(self.t("fishing.deleted"))

    def _sync_fishing_region_label(self) -> None:
        if self.settings.fishing_region_width >= 8 and self.settings.fishing_region_height >= 8:
            text = self.t(
                "fishing.region_value", x=self.settings.fishing_region_x,
                y=self.settings.fishing_region_y, width=self.settings.fishing_region_width,
                height=self.settings.fishing_region_height,
            )
        else:
            text = self.t("fishing.region_full")
        self.fishing_region_var.set(text)
        if hasattr(self, "fishing_region_label"):
            self.fishing_region_label.configure(text=text)

    def _select_fishing_region(self) -> None:
        if self.engine.is_running or self._capture_active:
            self.toast(self.t("error.capture_first"), error=True)
            return
        if self._region_active:
            return
        self._cancel_hotkey_remap()
        if self.mini_widget:
            self.mini_widget.close_panel()
        self._region_active = True
        self.editor_open = True
        # Let Windows finish the minimize transition before placing the
        # full-screen selection surface above the desktop.
        self.iconify()
        self._region_open_after = self.after(180, self._open_fishing_region_overlay)

    def _open_fishing_region_overlay(self) -> None:
        self._region_open_after = None
        if self._closing or not self._region_active:
            return
        self.region_overlay = RegionCaptureOverlay(
            self, self._fishing_region_selected, self._fishing_region_cancelled,
        )

    def _fishing_region_selected(self, x: int, y: int, width: int, height: int) -> None:
        self.settings.fishing_region_x = x
        self.settings.fishing_region_y = y
        self.settings.fishing_region_width = width
        self.settings.fishing_region_height = height
        self._region_active = False
        self.editor_open = False
        self.region_overlay = None
        self._restore_window()
        self._sync_fishing_region_label()
        self._autosave()
        self.toast(self.t("fishing.region_selected", width=width, height=height))

    def _fishing_region_cancelled(self) -> None:
        self._region_active = False
        self.editor_open = False
        self.region_overlay = None
        self._restore_window()
        self.toast(self.t("fishing.region_cancelled"))

    def _clear_fishing_region(self) -> None:
        self.settings.fishing_region_width = 0
        self.settings.fishing_region_height = 0
        self._sync_fishing_region_label()
        self._autosave()

    def _close_region_overlay(self) -> None:
        if self._region_open_after:
            try:
                self.after_cancel(self._region_open_after)
            except Exception:
                pass
            self._region_open_after = None
        overlay, self.region_overlay = self.region_overlay, None
        self._region_active = False
        self.editor_open = False
        if overlay:
            overlay.close()

    def _drain_ui_events(self) -> None:
        if self._closing:
            return
        # A busy worker must not starve paint, input and stop-button events.
        for _ in range(24):
            try:
                callback = self._ui_events.get_nowait()
            except queue.Empty:
                break
            try:
                callback()
            except Exception:
                # A UI callback must not prevent later stop/finish notifications.
                continue
        delay = 8 if not self._ui_events.empty() else 40
        self._ui_drain_after = self.after(delay, self._drain_ui_events)

    def _hook_hotkey(self, key_code: int) -> bool:
        if self.editor_open or self.remap_active:
            return False
        if key_code == self.settings.capture_hotkey:
            if not self._capture_active and not self.engine.is_running:
                self._ui_events.put(self._start_capture)
            return True
        if key_code == self.settings.start_hotkey:
            if not self._capture_active:
                if self.engine.is_running:
                    # Cancellation is synchronous and does not depend on Tk.
                    self.engine.request_stop()
                    self._ui_events.put(self._emergency_stop)
                else:
                    self._ui_events.put(self._toggle_run)
            return True
        if key_code == self.settings.stop_hotkey and (self.engine.is_running or self._capture_active):
            self.engine.request_stop()
            self._ui_events.put(self._emergency_stop)
            return True
        return False

    def _toggle_run(self) -> None:
        if self._capture_active:
            self.toast("Сначала завершите выбор точек правой кнопкой мыши.", error=True)
            return
        if self.engine.is_running:
            self.engine.stop()
        elif self.active_mode == "fishing":
            self._start_fishing()
        elif self.active_mode == "battle":
            self._start_battle()
        else:
            self._start_run()

    def _start_run(self) -> None:
        if self._capture_active:
            self.toast("Сначала завершите выбор точек правой кнопкой мыши.", error=True)
            return
        try:
            self._apply_settings_from_ui()
        except ValueError as exc:
            self.toast(str(exc), error=True)
            return
        if not any(action.enabled for action in self.actions):
            self.toast("Добавьте или включите хотя бы одно действие.", error=True)
            return
        self._autosave()
        if not self.engine.start(self.actions, self.settings):
            return
        self.running_mode = "actions"
        self.progressbar.set(0)
        self.progress_label.configure(text="0 выполнено")
        self._set_running_ui(True)
        if self.settings.minimize_on_start:
            self.after(250, self._minimize_for_run)

    def _start_fishing(self) -> None:
        if self._capture_active or self._region_active:
            self.toast(self.t("error.capture_first"), error=True)
            return
        try:
            self._apply_settings_from_ui()
            self._apply_fishing_settings_from_ui()
        except ValueError as exc:
            self.toast(str(exc), error=True)
            return
        if not any(target.enabled and target.group_enabled for target in self.fishing_targets):
            self.toast(self.t("error.fishing_empty"), error=True)
            return
        self._autosave()
        if not self.engine.start_fishing(self.fishing_targets, self.settings):
            return
        self.running_mode = "fishing"
        self.fishing_status_label.configure(text=self.t("fishing.searching"))
        self.progressbar.set(0)
        self.progress_label.configure(text=self.t("fishing.clicks", count=0))
        self._set_running_ui(True)
        if self.settings.minimize_on_start:
            self.after(250, self._minimize_for_run)

    def _minimize_for_run(self) -> None:
        if not self._closing and self.engine.is_running:
            self.iconify()

    def _set_running_ui(self, running: bool) -> None:
        if not running:
            self.running_mode = None
        state = "disabled" if running else "normal"
        self.add_key_button.configure(state=state)
        self.add_point_button.configure(state=state)
        self.add_pointer_button.configure(state=state)
        self.clear_actions_button.configure(state=state)
        actions_running = running and self.running_mode == "actions"
        fishing_running = running and self.running_mode == "fishing"
        battle_running = running and self.running_mode == "battle"
        self.start_button.configure(
            text=self.t("run.stop" if actions_running else "run.start", key=self.settings.start_hotkey_name),
            fg_color=RED if actions_running else PURPLE,
            hover_color=RED_HOVER if actions_running else PURPLE_HOVER,
            state="normal" if not running or actions_running else "disabled",
        )
        if hasattr(self, "fishing_start_button"):
            self.fishing_add_button.configure(state=state)
            self.fishing_new_group_button.configure(state=state)
            self.fishing_region_button.configure(state=state)
            self.fishing_region_clear_button.configure(state=state)
            self.fishing_group_menu.configure(state=state)
            self.fishing_move_switch.configure(state=state)
            self.fishing_move_button.configure(state=state)
            self.fishing_start_button.configure(
                text=self.t("fishing.stop" if fishing_running else "fishing.start", key=self.settings.start_hotkey_name),
                fg_color=RED if fishing_running else PURPLE,
                hover_color=RED_HOVER if fishing_running else PURPLE_HOVER,
                state="normal" if not running or fishing_running else "disabled",
            )
        if hasattr(self, "battle_start_button"):
            for button in self.battle_choose_buttons + self.battle_clear_buttons:
                button.configure(state=state)
            self.battle_start_button.configure(
                text=self.t("battle.stop" if battle_running else "battle.start", key=self.settings.start_hotkey_name),
                fg_color=RED if battle_running else PURPLE,
                hover_color=RED_HOVER if battle_running else PURPLE_HOVER,
                state="normal" if not running or battle_running else "disabled",
            )
        if running:
            self.status_badge.configure(text=self.t("run.running"), text_color=self._font_text_color(CYAN), fg_color="#183345")
        else:
            self.status_badge.configure(text=self.t("run.ready"), text_color=self._font_text_color(GREEN), fg_color="#17332E")
        self._apply_dynamic_theme(self.right_panel)
        if self.mini_widget:
            self.mini_widget.set_running(running)

    def _emergency_stop(self) -> None:
        if self._capture_active:
            self._cancel_capture()
        if self.engine.is_running:
            self.engine.stop()

    def _on_engine_status(self, text: str) -> None:
        if not self._closing:
            self.status_label.configure(text=text)
            if self.running_mode == "fishing" and hasattr(self, "fishing_status_label"):
                self.fishing_status_label.configure(text=text)
            if self.running_mode == "battle" and hasattr(self, "battle_status_label"):
                self.battle_status_label.configure(text=text)

    def _on_engine_progress(self, completed: int, total: int | None, cycle: int, action_name: str) -> None:
        if self._closing:
            return
        if self.running_mode == "fishing":
            self.progress_label.configure(text=self.t("fishing.clicks", count=completed))
            return
        self.current_action_label.configure(text=self.t("progress.current", name=action_name))
        if self.running_mode == "battle":
            return
        if total:
            self.progressbar.set(min(1.0, completed / total))
            self.progress_label.configure(text=self.t("progress.finite", completed=completed, total=total, cycle=cycle))
        else:
            self.progress_label.configure(text=self.t("progress.infinite", completed=completed, cycle=cycle))

    def _on_engine_finished(self, completed: int, stopped: bool, error: str | None) -> None:
        if self._closing:
            return
        finished_mode = self.running_mode
        self.cursor_overlay.stop()
        self.cursor_manager.restore()
        self._sync_tk_cursor()
        self._set_running_ui(False)
        self.current_action_label.configure(text=self.t("run.waiting"))
        if finished_mode == "fishing" and hasattr(self, "fishing_status_label"):
            self.fishing_status_label.configure(text=self.t("fishing.clicks", count=completed))
        if finished_mode == "battle" and hasattr(self, "battle_status_label"):
            self.battle_status_label.configure(text=self.t("battle.waiting"))
        if error:
            self._last_engine_error = error
            self.status_label.configure(text=self.t("error.execution"))
            messagebox.showerror("PulseClick", self.t("error.execution"), parent=self)
        elif stopped:
            self.status_label.configure(text=self.t("finished.stopped", completed=completed))
        else:
            self.progressbar.set(1)
            self.status_label.configure(text=self.t("finished.done", completed=completed))
        if self.settings.completion_toast:
            self.toast(self.t("finished.toast", completed=completed), error=bool(error))

    def _restore_window(self) -> None:
        if self._closing:
            return
        try:
            self.deiconify()
            self.lift()
            self.attributes("-topmost", True)
            self.after(150, self._release_topmost)
        except Exception:
            pass

    def _release_topmost(self) -> None:
        if not self._closing:
            try:
                self.attributes("-topmost", False)
            except Exception:
                pass

    def _set_mini_enabled(self, enabled: bool) -> None:
        self.settings.mini_widget_enabled = bool(enabled)
        self.mini_var.set(bool(enabled))
        if self.mini_widget:
            if enabled:
                self.mini_widget.show()
            else:
                self.mini_widget.hide()
        self._autosave()

    def _mini_moved(self, x: int, y: int) -> None:
        self.settings.mini_x, self.settings.mini_y = int(x), int(y)
        self._autosave()

    def _apply_mini_settings(self) -> bool:
        self.interval_var.set(self.mini_widget.interval_var.get())
        self.cycles_var.set(self.mini_widget.cycles_var.get())
        try:
            self._apply_settings_from_ui()
        except ValueError as exc:
            if self.mini_widget:
                self.mini_widget.set_notice(str(exc), error=True)
            self.toast(str(exc), error=True)
            return False
        self._update_summary()
        self._autosave()
        if self.mini_widget:
            self.mini_widget.set_notice("Параметры сохранены.")
        return True

    def _mini_toggle_run(self) -> None:
        if self._apply_mini_settings():
            self._toggle_run()

    def _begin_hotkey_remap(self, kind: str) -> None:
        if self.engine.is_running or self._capture_active or self.editor_open:
            if self.mini_widget:
                self.mini_widget.set_notice("Сейчас переназначение недоступно.", error=True)
            return
        self.remap_active = kind
        if self.mini_widget:
            self.mini_widget.panel.deiconify()
            self.mini_widget.panel.lift()
            self.mini_widget.panel.focus_force()
            self.mini_widget.set_remap(kind)

    def _capture_remap_key(self, event) -> str | None:
        if not self.remap_active:
            return None
        kind = self.remap_active
        code = int(event.keycode)
        name = friendly_key_name(event.keysym)
        # Hotkeys use virtual-key codes, so Latin labels stay stable when the
        # active Windows keyboard layout is Russian or another non-Latin one.
        if 48 <= code <= 57 or 65 <= code <= 90:
            name = chr(code)
        elif 0x70 <= code <= 0x87:
            name = f"F{code - 0x6F}"
        other_codes = {
            key: value for key, value in self.settings.reserved_key_codes.items()
            if key != getattr(self.settings, f"{kind}_hotkey")
        }
        if not 1 <= code <= 254:
            self.mini_widget.set_notice("Эта клавиша не поддерживается.", error=True)
            return "break"
        if code in other_codes:
            self.mini_widget.set_notice(f"{name} уже назначена другой команде.", error=True)
            return "break"
        if any(action.kind == "key" and code in action.key_sequence for action in self.actions):
            self.mini_widget.set_notice(f"{name} уже используется в сценарии.", error=True)
            return "break"
        fishing_keys = {
            self.settings.fishing_move_forward_key, self.settings.fishing_move_left_key,
            self.settings.fishing_move_right_key, self.settings.fishing_interact_key,
        }
        if code in fishing_keys:
            self.mini_widget.set_notice(f"{name} уже используется в настройках рыбалки.", error=True)
            return "break"
        setattr(self.settings, f"{kind}_hotkey", code)
        setattr(self.settings, f"{kind}_hotkey_name", name)
        self.remap_active = None
        self._refresh_hotkey_ui()
        self._refresh_actions()
        self._autosave()
        if self.mini_widget:
            self.mini_widget.set_notice(f"Сохранено: {name}.")
        return "break"

    def _cancel_hotkey_remap(self) -> None:
        was_active = self.remap_active is not None
        self.remap_active = None
        if was_active and self.mini_widget:
            self.mini_widget.refresh_hotkeys()

    def _open_profile(self) -> None:
        if self.engine.is_running:
            self.toast(self.t("error.stop_first"), error=True)
            return
        path = filedialog.askopenfilename(
            parent=self, title=self.t("profile.open_title"),
            filetypes=[(self.t("profile.file_type"), "*.json"), (self.t("profile.all_files"), "*.*")],
        )
        if not path:
            return
        previous_language = self.settings.language
        profile = load_profile(Path(path))
        self.actions = profile.actions
        self.fishing_targets = profile.fishing_targets
        self.settings = profile.settings
        self.battle_config = profile.battle_config
        if self.settings.language != previous_language:
            language = self.settings.language
            self.settings.language = previous_language
            self._language_selected(LANGUAGES[language])
        else:
            self._sync_settings_ui()
            self._cycle_mode_changed()
            self._refresh_hotkey_ui()
            self._refresh_actions()
            self._refresh_fishing_targets()
            self._refresh_battle_images()
            self._set_mini_enabled(self.settings.mini_widget_enabled)
            self._apply_window_background()
            self._apply_window_opacity()
            self._refresh_window_image_caption()
        self.toast(self.t("status.profile_opened", count=len(self.actions)))

    def _save_profile_as(self) -> None:
        try:
            self._apply_settings_from_ui()
            self._apply_fishing_settings_from_ui()
            self._apply_battle_settings_from_ui()
        except ValueError as exc:
            self.toast(str(exc), error=True)
            return
        path = filedialog.asksaveasfilename(
            parent=self, title=self.t("profile.save_title"), defaultextension=".json",
            initialfile="pulseclick-profile.json", filetypes=[(self.t("profile.file_type"), "*.json")],
        )
        if not path:
            return
        try:
            save_profile(Profile(
                self.actions, self.settings, self.fishing_targets, self.battle_config,
            ), Path(path))
            self.toast(self.t("status.profile_saved"))
        except OSError as exc:
            self.toast(self.t("error.save", error=exc), error=True)

    def _autosave(self) -> None:
        previous = getattr(self, "_autosave_after", None)
        if previous:
            try:
                self.after_cancel(previous)
            except Exception:
                pass
            self._autosave_after = None
        try:
            save_profile(Profile(
                self.actions, self.settings, self.fishing_targets, self.battle_config,
            ), default_profile_path())
        except OSError:
            pass

    def toast(self, text: str, error: bool = False) -> None:
        if self._closing:
            return
        self.status_label.configure(
            text=text, text_color=self._font_text_color(RED if error else MUTED),
        )
        if self._toast_after:
            try:
                self.after_cancel(self._toast_after)
            except Exception:
                pass
        self._toast_after = self.after(5000, self._clear_toast)

    def _clear_toast(self) -> None:
        if not self._closing:
            self.status_label.configure(text_color=self._font_text_color(MUTED))

    def _on_close(self) -> None:
        if self._closing:
            return
        self._closing = True
        self._cancel_tab_refreshes()
        for attribute in (
            "_ui_drain_after", "_background_refresh_after",
            "_toast_after", "_autosave_after", "_update_after",
        ):
            callback_id = getattr(self, attribute, None)
            if callback_id:
                try:
                    self.after_cancel(callback_id)
                except Exception:
                    pass
                setattr(self, attribute, None)
        self._capture_active = False
        self.remap_active = None
        self._close_capture_overlay()
        self._close_region_overlay()
        if self.mini_widget:
            self.mini_widget.destroy()
        self.hooks.close()
        self.engine.stop()
        self.cursor_manager.restore()
        try:
            self._apply_settings_from_ui()
            self._apply_fishing_settings_from_ui()
            self._apply_battle_settings_from_ui()
        except ValueError:
            pass
        self._autosave()
        self.engine.wait(1.0)
        self.cursor_overlay.close()
        # CustomTkinter's appearance/DPI trackers also use delayed callbacks.
        # Cancel every remaining timer in this interpreter before destroying it,
        # so no stale command can fire in a subsequently created window.
        try:
            for callback_id in self.tk.call("after", "info"):
                self.after_cancel(callback_id)
        except Exception:
            pass
        self.destroy()
