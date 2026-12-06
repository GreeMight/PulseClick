"""Always-on-top draggable launcher with custom images and edge animation."""
from __future__ import annotations

import ctypes
from collections import OrderedDict
import math
from pathlib import Path
import tkinter as tk

import customtkinter as ctk
from PIL import Image, ImageChops, ImageDraw, ImageOps, ImageTk

from .gif_frames import load_mini_image_frames
from .mini_styles import (
    draw_badge_animation, draw_badge_frame, flatten_mini_transparency,
    mini_click_action, mini_dimensions, render_mini_widget,
)
from .theme import (
    BORDER, FONT, GREEN, LAVENDER, MUTED, PANEL, PANEL_ALT, PURPLE,
    PURPLE_HOVER, RED, RED_HOVER, ROW_HOVER, TEXT,
)

TRANSPARENT_COLOR = "#010203"
_MINI_SOURCE_CACHE = OrderedDict()


def _load_cached_mini_image(path: Path):
    """Reuse decoded pixels when only a colour, frame or animation changes."""
    stat = path.stat()
    key = (str(path.resolve()), stat.st_mtime_ns, stat.st_size)
    cached = _MINI_SOURCE_CACHE.get(key)
    if cached is not None:
        _MINI_SOURCE_CACHE.move_to_end(key)
        return cached
    frames, durations = load_mini_image_frames(path)
    _MINI_SOURCE_CACHE[key] = (frames, durations)
    _MINI_SOURCE_CACHE.move_to_end(key)
    while len(_MINI_SOURCE_CACHE) > 4:
        _MINI_SOURCE_CACHE.popitem(last=False)
    return frames, durations


def _rgb(color: str) -> tuple[int, int, int]:
    try:
        value = color.lstrip("#")
        return tuple(int(value[index:index + 2], 16) for index in (0, 2, 4))
    except (ValueError, IndexError):
        return 139, 92, 246


def _mix(first: str, second: str, amount: float) -> str:
    a, b = _rgb(first), _rgb(second)
    return "#" + "".join(f"{round(a[i] + (b[i] - a[i]) * amount):02X}" for i in range(3))


def render_mini_image(source: Image.Image, size: int, shape: str) -> Image.Image:
    """Center-crop to a square, fill it, then cut the selected antialiased shape."""
    inner = max(20, int(size) - 8)
    image = ImageOps.fit(
        source.convert("RGBA"), (inner, inner),
        method=Image.Resampling.LANCZOS, centering=(0.5, 0.5),
    )
    scale = 4
    mask = Image.new("L", (inner * scale, inner * scale), 0)
    draw = ImageDraw.Draw(mask)
    bounds = (0, 0, inner * scale - 1, inner * scale - 1)
    if shape == "circle":
        draw.ellipse(bounds, fill=255)
    elif shape == "rounded":
        radius = max(0, max(12, size // 3) - 4) * scale
        draw.rounded_rectangle(bounds, radius=radius, fill=255)
    else:
        draw.rectangle(bounds, fill=255)
    mask = mask.resize((inner, inner), Image.Resampling.LANCZOS)
    image.putalpha(ImageChops.multiply(image.getchannel("A"), mask))
    return image


def render_mini_badge(
    source: Image.Image | None,
    size: int,
    shape: str,
    accent: str,
    border_width: int = 1,
    background: str = PANEL_ALT,
    animation: str = "none",
    phase: float = 0.0,
    frame: str = "solid",
) -> Image.Image:
    """Render the complete icon so no child widget can leave rectangular corners."""
    scale = 4
    high_size = int(size) * scale
    high = Image.new("RGBA", (high_size, high_size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(high)
    bounds = (0, 0, high_size - 1, high_size - 1)
    base_accent = _mix(accent, background, 0.58) if frame in {"corners", "dash"} else accent
    shape_args = {"fill": background, "outline": base_accent, "width": max(1, border_width * scale)}
    if shape == "circle":
        draw.ellipse(bounds, **shape_args)
    elif shape == "rounded":
        draw.rounded_rectangle(bounds, radius=max(12, size // 3) * scale, **shape_args)
    else:
        draw.rectangle(bounds, **shape_args)
    if source is None:
        center = high_size / 2
        outer = high_size * 0.28
        inner = outer * 0.22
        points = []
        for index in range(8):
            angle = -math.pi / 2 + index * math.pi / 4
            radius = outer if index % 2 == 0 else inner
            points.append((center + math.cos(angle) * radius, center + math.sin(angle) * radius))
        draw.polygon(points, fill=LAVENDER)
    draw_badge_animation(high, size, shape, accent, animation, phase)
    draw_badge_frame(high, size, shape, accent, frame, scale)
    badge = high.resize((size, size), Image.Resampling.LANCZOS)
    if source is not None:
        icon = render_mini_image(source, size, shape)
        badge.alpha_composite(icon, (4, 4))
    return flatten_mini_transparency(badge)


class MiniWidget:
    ICON_SIZE = 58

    def __init__(self, app) -> None:
        self.app = app
        self._closed = False
        self._dragging = False
        self._press = (0, 0)
        self._origin = (0, 0)
        self._animation_after = None
        self._outside_after = None
        self._outside_button_down = False
        self._animation_phase = 0.0
        self._icon_image = None
        self._source_image = None
        self.radial_panel = None
        self.tool_panel = None

        self.badge = ctk.CTkToplevel(app)
        self.badge._deactivate_windows_window_header_manipulation = True
        self.badge.withdraw()
        self.badge.overrideredirect(True)
        self.badge.attributes("-topmost", True)
        self.badge.configure(fg_color=TRANSPARENT_COLOR)
        self.badge.attributes("-transparentcolor", TRANSPARENT_COLOR)
        width, height = mini_dimensions(app.settings.mini_size, app.settings.mini_style)
        self.badge.geometry(f"{width}x{height}")
        self.badge.resizable(False, False)
        self.icon_label = tk.Label(
            self.badge, text="", bg=TRANSPARENT_COLOR, borderwidth=0,
            highlightthickness=0, padx=0, pady=0, cursor="hand2",
        )
        self.icon_label.pack(fill="both", expand=True)
        # Bind only the label. It fills the badge, while a binding on the
        # Toplevel is also present in the label's bindtags and would run every
        # press/release twice (opening and immediately closing the panel).
        self.icon_label.bind("<Button-1>", self._on_press)
        self.icon_label.bind("<B1-Motion>", self._on_drag)
        self.icon_label.bind("<ButtonRelease-1>", self._on_release)

        from .sidebar import SidebarMiniPanel
        self.sidebar = SidebarMiniPanel(app, self)
        self.panel = self.sidebar.panel
        self.body = self.sidebar.body
        self.interval_var = self.sidebar.interval_var
        self.cycles_var = self.sidebar.cycles_var
        self.refresh_hotkeys()
        self.apply_appearance()
        self.app._apply_typography(self.panel)

    def t(self, name: str, /, **values) -> str:
        return self.app.t(name, **values)

    def _entry(self, parent, label: str, variable: ctk.StringVar, column: int) -> None:
        box = ctk.CTkFrame(parent, fg_color=PANEL, bg_color=PANEL)
        box.grid(row=0, column=column, sticky="ew", padx=(0, 4) if column == 0 else (4, 0))
        ctk.CTkLabel(box, text=label, text_color=MUTED,
                     fg_color="transparent", bg_color=PANEL,
                     font=ctk.CTkFont(FONT, 10)).pack(anchor="w")
        ctk.CTkEntry(box, textvariable=variable, height=32, fg_color=PANEL_ALT,
                     bg_color=PANEL, border_color=BORDER, text_color=TEXT,
                     font=ctk.CTkFont(FONT, 12)).pack(fill="x")

    def apply_appearance(self) -> None:
        if self._closed:
            return
        settings = self.app.settings
        size = int(settings.mini_size)
        appearance_key = (
            size, settings.mini_style, settings.mini_shape, settings.mini_frame,
            settings.mini_animation, settings.mini_accent, settings.mini_image_path,
            self.app.engine.is_running,
        )
        frames = getattr(self, "_animation_frames", [])
        if getattr(self, "_appearance_key", None) == appearance_key:
            # A repeated signal must not restart the animation or touch pixels.
            if self.badge.winfo_viewable() and len(frames) > 1 and not self._animation_after:
                self._animation_after = self.badge.after(self._animation_durations[0], self._animate)
            return
        width, height = mini_dimensions(size, settings.mini_style)
        self.badge.geometry(f"{width}x{height}")
        self._appearance_key = appearance_key
        image_path = Path(settings.mini_image_path) if settings.mini_image_path else None
        self._source_image = None
        self._source_frames = []
        self._source_durations = []
        if image_path and image_path.is_file():
            try:
                frames, durations = _load_cached_mini_image(image_path)
                self._source_frames = frames
                self._source_durations = durations
                self._source_image = frames[0]
            except Exception:
                # A stale or damaged profile path must never break the widget.
                self._source_frames = []
                self._source_durations = []
                self._source_image = None
        self._prepare_animation_frames()
        if self._animation_after:
            try:
                self.badge.after_cancel(self._animation_after)
            except Exception:
                pass
            self._animation_after = None
        frames = self._animation_frames
        if self.badge.winfo_viewable() and len(frames) > 1:
            self._animation_after = self.badge.after(self._animation_durations[0], self._animate)

    def _create_icon(self, border_width=1, accent=None, background=PANEL_ALT, source=None, phase=0.0):
        settings = self.app.settings
        size = int(settings.mini_size)
        actual_source = self._source_image if source is None else source
        running = self.app.engine.is_running
        if settings.mini_style != "badge":
            image = render_mini_widget(
                size, settings.mini_style, accent or settings.mini_accent,
                self.t("mini.active") if running else self.t("mini.idle"),
                actual_source, running, settings.mini_animation, phase,
                frame=settings.mini_frame,
            )
        else:
            image = render_mini_badge(
                actual_source, size, settings.mini_shape,
                accent or settings.mini_accent, border_width, background,
                settings.mini_animation, phase, frame=settings.mini_frame,
            )
        return ImageTk.PhotoImage(image, master=self.badge)

    def _prepare_animation_frames(self) -> None:
        """Show frame zero now; build the rest during Tk idle time."""
        self._cancel_animation_frame_build()
        generation = self._frame_build_generation
        settings = self.app.settings
        plan = []
        source_frames = getattr(self, "_source_frames", [])
        edge_motion = settings.mini_animation in {"flow", "chase", "rainbow", "spark", "wave"}
        if len(source_frames) > 1:
            # GIF timing owns the cycle; a selected travelling edge can follow it.
            for index, source in enumerate(source_frames):
                phase = index / len(source_frames) if edge_motion else 0.0
                plan.append(({"source": source, "phase": phase}, self._source_durations[index]))
        elif settings.mini_animation == "none":
            plan.append(({}, 90))
        else:
            # A short sampled cycle is visually smooth without Pillow rendering
            # and CTkImage allocation on every timer tick.
            steps = 16 if edge_motion else 12
            duration = 75 if edge_motion else 90
            for index in range(steps):
                linear_phase = index / steps
                wave = (math.sin(index * math.tau / steps) + 1) / 2
                if settings.mini_animation == "pulse":
                    options = {
                        "border_width": 1 + round(wave * 2),
                        "accent": _mix(settings.mini_accent, "#FFFFFF", wave * 0.45),
                        "phase": wave,
                    }
                elif settings.mini_animation in {"glow", "breathe"}:
                    strength = 0.12 if settings.mini_animation == "glow" else 0.22
                    options = {
                        "border_width": 1 + round(wave * (1 if settings.mini_animation == "breathe" else 0)),
                        "accent": _mix(BORDER, settings.mini_accent, 0.25 + wave * 0.75),
                        "background": _mix(PANEL_ALT, settings.mini_accent, wave * strength),
                        "phase": wave,
                    }
                else:
                    options = {"border_width": 2, "phase": linear_phase}
                plan.append((options, duration))
        options, duration = plan[0]
        self._animation_frames = [self._create_icon(**options)]
        self._animation_durations = [duration]
        self._animation_index = 0
        self._icon_image = self._animation_frames[0]
        self.icon_label.configure(image=self._icon_image, text="")
        if len(plan) > 1:
            self._frame_build_after = self.badge.after_idle(
                self._build_remaining_animation_frames, generation, plan, 1,
            )

    def _cancel_animation_frame_build(self) -> None:
        self._frame_build_generation = getattr(self, "_frame_build_generation", 0) + 1
        callback = getattr(self, "_frame_build_after", None)
        if callback:
            try:
                self.badge.after_cancel(callback)
            except Exception:
                pass
        self._frame_build_after = None

    def _build_remaining_animation_frames(self, generation: int, plan: list, index: int) -> None:
        self._frame_build_after = None
        if self._closed or generation != self._frame_build_generation:
            return
        options, duration = plan[index]
        self._animation_frames.append(self._create_icon(**options))
        self._animation_durations.append(duration)
        next_index = index + 1
        if next_index < len(plan):
            # One frame per idle callback keeps input and painting responsive.
            self._frame_build_after = self.badge.after_idle(
                self._build_remaining_animation_frames, generation, plan, next_index,
            )
            return
        if self.badge.winfo_viewable() and not self._animation_after:
            self._animation_after = self.badge.after(self._animation_durations[0], self._animate)

    def _render_icon(self, border_width=1, accent=None, background=PANEL_ALT) -> None:
        self._icon_image = self._create_icon(border_width, accent, background)
        self.icon_label.configure(image=self._icon_image, text="")

    def _set_default_icon(self, size: int) -> None:
        self._source_image = None
        self._source_frames = []
        self._source_durations = []
        self._appearance_key = None
        self._prepare_animation_frames()

    def _animate(self) -> None:
        self._animation_after = None
        if self._closed or not self.badge.winfo_viewable():
            return
        frames = getattr(self, "_animation_frames", None)
        if not frames:
            self._prepare_animation_frames()
            frames = self._animation_frames
        if len(frames) <= 1:
            return
        self._animation_index = (getattr(self, "_animation_index", 0) + 1) % len(frames)
        self._icon_image = frames[self._animation_index]
        self.icon_label.configure(image=self._icon_image, text="")
        delay = self._animation_durations[self._animation_index]
        self._animation_after = self.badge.after(delay, self._animate)

    def _default_position(self) -> tuple[int, int]:
        width, _height = mini_dimensions(self.app.settings.mini_size, self.app.settings.mini_style)
        return max(0, self.app.winfo_screenwidth() - width - 24), 140

    def show(self) -> None:
        if self._closed:
            return
        x, y = self.app.settings.mini_x, self.app.settings.mini_y
        if x == -1 and y == -1:
            x, y = self._default_position()
        self.badge.geometry(f"+{int(x)}+{int(y)}")
        self.badge.deiconify()
        self.badge.lift()
        self.apply_appearance()

    def hide(self) -> None:
        self.close_panel()
        self.badge.withdraw()
        if self._animation_after:
            try:
                self.badge.after_cancel(self._animation_after)
            except Exception:
                pass
            self._animation_after = None

    def close_tool(self) -> None:
        panel, self.tool_panel = self.tool_panel, None
        if panel is not None:
            panel.close()

    def close_panel(self) -> None:
        self._stop_outside_watch()
        self.app._cancel_hotkey_remap()
        self.panel.withdraw()
        if self.radial_panel is not None:
            self.radial_panel.close()
        self.close_tool()

    @staticmethod
    def _left_button_down() -> bool:
        from .native import user32
        return bool(user32.GetAsyncKeyState(0x01) & 0x8000)

    @staticmethod
    def _cursor_position() -> tuple[int, int]:
        from .native import POINT, user32
        point = POINT()
        if not user32.GetCursorPos(ctypes.byref(point)):
            return 0, 0
        return point.x, point.y

    @staticmethod
    def _inside_window(window, x: int, y: int) -> bool:
        return (window.winfo_rootx() <= x < window.winfo_rootx() + window.winfo_width()
                and window.winfo_rooty() <= y < window.winfo_rooty() + window.winfo_height())

    def _inside_open_panel(self, panel, x: int, y: int) -> bool:
        # The badge handles its own release-to-toggle action without reopening.
        if self._inside_window(self.badge, x, y):
            return True
        if not self._inside_window(panel, x, y):
            return False
        if self.tool_panel is not None and panel == self.tool_panel.window:
            return True
        owner = self.radial_panel if self.radial_panel is not None and panel == self.radial_panel.panel else self.sidebar
        image = getattr(owner, "last_render", None)
        if image is None:
            return True
        local_x = int((x - panel.winfo_rootx()) * image.width / max(1, panel.winfo_width()))
        local_y = int((y - panel.winfo_rooty()) * image.height / max(1, panel.winfo_height()))
        if not (0 <= local_x < image.width and 0 <= local_y < image.height):
            return False
        return image.getpixel((local_x, local_y))[3] >= 128

    def _start_outside_watch(self) -> None:
        self._stop_outside_watch()
        self._outside_armed = False
        self._outside_button_down = self._left_button_down()
        self._outside_after = self.badge.after(120, self._outside_click_tick)

    def _stop_outside_watch(self) -> None:
        if self._outside_after is not None:
            try:
                self.badge.after_cancel(self._outside_after)
            except Exception:
                pass
            self._outside_after = None

    def _outside_click_tick(self) -> None:
        self._outside_after = None
        if self._closed:
            return
        panel = None
        if self.tool_panel is not None and self.tool_panel.window.winfo_viewable():
            panel = self.tool_panel.window
        elif self.radial_panel is not None and self.radial_panel.panel.winfo_viewable():
            panel = self.radial_panel.panel
        elif self.panel.winfo_viewable():
            panel = self.panel
        if panel is None:
            return
        down = self._left_button_down()
        if not getattr(self, "_outside_armed", False):
            # Ignore the press/release gesture that opened the panel.
            self._outside_button_down = down
            if not down:
                self._outside_armed = True
            self._outside_after = self.badge.after(35, self._outside_click_tick)
            return
        if down and not self._outside_button_down:
            x, y = self._cursor_position()
            if not self._inside_open_panel(panel, x, y):
                self.close_panel()
                return
        self._outside_button_down = down
        self._outside_after = self.badge.after(35, self._outside_click_tick)

    def toggle_panel(self) -> None:
        self.close_tool()
        if self.app.settings.mini_interface == "radial":
            self.app._cancel_hotkey_remap()
            self.panel.withdraw()
            if self.radial_panel is None:
                from .radial import RadialMiniPanel
                self.radial_panel = RadialMiniPanel(self.app, self)
            self.radial_panel.toggle()
            self._start_outside_watch()
            return
        if self.radial_panel is not None:
            self.radial_panel.close()
        if self.panel.winfo_viewable():
            self.close_panel()
            return
        self.refresh_settings()
        self.refresh_hotkeys()
        self.panel.deiconify()
        self.panel.update_idletasks()
        width = max(self.panel.winfo_width(), self.panel.winfo_reqwidth())
        height = max(self.panel.winfo_height(), self.panel.winfo_reqheight())
        x = self.badge.winfo_rootx() + self.badge.winfo_width() - width
        y = self.badge.winfo_rooty()
        from .native import user32
        left, top = user32.GetSystemMetrics(76), user32.GetSystemMetrics(77)
        virtual_width, virtual_height = user32.GetSystemMetrics(78), user32.GetSystemMetrics(79)
        x = max(left + 8, min(x, left + virtual_width - width - 8))
        y = max(top + 8, min(y, top + virtual_height - height - 8))
        self.panel.geometry(f"+{x}+{y}")
        self.panel.lift()
        self.panel.focus_force()
        self._start_outside_watch()

    def open_tool(self, kind: str) -> None:
        if kind not in {"capture", "keys", "pointer", "fishing"}:
            return
        self.app._cancel_hotkey_remap()
        self.panel.withdraw()
        if self.radial_panel is not None:
            self.radial_panel.close()
        self.close_tool()
        from .mini_tools import MiniToolPanel
        self.tool_panel = MiniToolPanel(self.app, self, kind)
        self.tool_panel.show()
        self._start_outside_watch()

    def extra_windows(self):
        windows = []
        if self.radial_panel is not None:
            windows.append(self.radial_panel.panel)
        if self.tool_panel is not None:
            windows.append(self.tool_panel.window)
        return tuple(windows)

    def _on_press(self, event) -> None:
        self._press = (event.x_root, event.y_root)
        self._origin = (self.badge.winfo_rootx(), self.badge.winfo_rooty())
        self._last_position = self._origin
        self._dragging = False

    def _on_drag(self, event) -> None:
        dx, dy = event.x_root - self._press[0], event.y_root - self._press[1]
        if not self._dragging and abs(dx) + abs(dy) < 4:
            return
        self._dragging = True
        self._last_position = (self._origin[0] + dx, self._origin[1] + dy)
        self.badge.geometry(f"+{self._last_position[0]}+{self._last_position[1]}")

    def _on_release(self, event) -> None:
        if self._dragging:
            self.app._mini_moved(*self._last_position)
        else:
            action = mini_click_action(
                self.app.settings.mini_style,
                int(getattr(event, "x", -1)), int(getattr(event, "y", -1)),
                self.badge.winfo_width(), self.badge.winfo_height(),
            )
            if action == "run":
                self.close_panel()
                self.app._mini_toggle_run()
            else:
                self.toggle_panel()
        self._dragging = False

    def set_running(self, running: bool) -> None:
        running = bool(running)
        if getattr(self, "_running_state", None) == running:
            return
        self._running_state = running
        self.sidebar.set_running(running)
        # apply_appearance() includes the running state in its cache key. Do not
        # invalidate that key here: tab changes must never rebuild every frame.
        self.apply_appearance()
        if self.radial_panel is not None:
            self.radial_panel.refresh()
        if self.tool_panel is not None:
            self.tool_panel.refresh()

    def refresh_settings(self) -> None:
        self.sidebar.refresh_settings()

    def refresh_hotkeys(self) -> None:
        self.sidebar._remap_kind = None
        if self.app.remap_active is None:
            self.sidebar._notice = self.t("mini.remap_hint")
            self.sidebar._notice_color = MUTED
        self.sidebar.refresh_hotkeys()
        if self.radial_panel is not None:
            self.radial_panel.refresh()

    def set_remap(self, kind: str) -> None:
        self.sidebar.set_remap(kind)

    def set_notice(self, text: str, error: bool = False) -> None:
        self.sidebar.set_notice(text, error)

    def destroy(self) -> None:
        if self._closed:
            return
        self._closed = True
        self._stop_outside_watch()
        self._cancel_animation_frame_build()
        if self._animation_after:
            try:
                self.badge.after_cancel(self._animation_after)
            except Exception:
                pass
            self._animation_after = None
        self.close_tool()
        if self.radial_panel is not None:
            try:
                self.radial_panel.destroy()
            except Exception:
                pass
        for window in (self.panel, self.badge):
            try:
                window.destroy()
            except Exception:
                pass
