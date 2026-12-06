"""Transparent neon radial mini application connected to PulseClick commands."""
from __future__ import annotations

import math
import time
import tkinter as tk

from PIL import Image, ImageDraw, ImageTk

from .floating import font, icon, tracked_text
from .mini_styles import flatten_mini_transparency
from .radial_effects import ClickRipple

TRANSPARENT = "#010203"
WHITE = "#F5F2FF"
MUTED = "#C4BCD3"
CYAN = "#6DF7F3"


class RadialMiniPanel:
    WIDTH = 720
    HEIGHT = 540

    def __init__(self, app, mini) -> None:
        self.app = app
        self.mini = mini
        self.panel = tk.Toplevel(app)
        self.panel.withdraw()
        self.panel.overrideredirect(True)
        self.panel.attributes("-topmost", True)
        self.panel.configure(bg=TRANSPARENT)
        self.panel.attributes("-transparentcolor", TRANSPARENT)
        self.panel.geometry(f"{self.WIDTH}x{self.HEIGHT}")
        self.panel.resizable(False, False)
        self.panel.protocol("WM_DELETE_WINDOW", self.close)
        self.canvas = tk.Canvas(
            self.panel, width=self.WIDTH, height=self.HEIGHT, bg=TRANSPARENT,
            highlightthickness=0, borderwidth=0,
        )
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Button-1>", self._clicked)
        self.canvas.bind("<Motion>", self._hovered)
        self.canvas.bind("<Leave>", lambda _event: self._set_hover(None))
        self.canvas.bind("<MouseWheel>", self._wheel)
        self.canvas.bind("<Button-4>", self._wheel)
        self.canvas.bind("<Button-5>", self._wheel)
        self.panel.bind("<KeyPress-Return>", self._confirm_selection)
        self.panel.bind("<KeyPress-Escape>", self._escape)
        self._hover = None
        self._photos = {}
        self._arrow_photos = {}
        self._arrow_item = None
        self._ripples = set()
        self._selected = None
        self._arrow_angle = None
        self._arrow_target = None
        self._arrow_after = None
        self._animation_started = 0.0
        self._animation_from = 0.0
        self._selection_order = (
            "settings", "profile", "fishing", "keys",
            "pointer", "main", "appearance", "capture",
        )
        self._positions = {
            "settings": (263, 104), "profile": (457, 104),
            "capture": (205, 186), "fishing": (515, 186),
            "appearance": (205, 330), "keys": (515, 330),
            "main": (263, 415), "pointer": (457, 415),
        }
        self._hit_regions = {"run": (244, 142, 476, 374), "close": (315, 483, 405, 520)}
        for kind, (x, y) in self._positions.items():
            self._hit_regions[kind] = (x - 50, y - 50, x + 50, y + 50)
        self.refresh()

    def _nodes(self):
        return (
            ("settings", "settings", self.app.t("tabs.settings")),
            ("profile", "profile", self.app.t("tabs.profile")),
            ("capture", "capture", self.app.t("mini.capture_short")),
            ("fishing", "fishing", self.app.t("tabs.fishing")),
            ("appearance", "appearance", self.app.t("tabs.customization")),
            ("keys", "keys", self.app.t("mini.keys")),
            ("main", "main", self.app.t("mini.main_window")),
            ("pointer", "pointer", self.app.t("mini.pointer_short")),
        )

    def refresh(self) -> None:
        if not self.panel.winfo_exists():
            return
        settings = self.app.settings
        # The large scene changes only on interaction; the tiny arrow overlay
        # animates independently and never triggers a full-menu rerender.
        key = (settings.language, settings.mini_accent, self.app.engine.is_running,
               settings.interval_ms, self._hover, self._selected,
               settings.capture_hotkey_name, settings.start_hotkey_name,
               settings.stop_hotkey_name)
        photo = self._photos.get(key)
        if photo is None:
            self.last_render = self._render(include_arrow=False)
            photo = ImageTk.PhotoImage(self.last_render, master=self.panel)
            if len(self._photos) >= 18:
                self._photos.clear()
            self._photos[key] = photo
        if not hasattr(self, "_image_item"):
            self._image_item = self.canvas.create_image(0, 0, image=photo, anchor="nw")
        else:
            self.canvas.itemconfigure(self._image_item, image=photo)
        self._refresh_arrow()

    def _refresh_arrow(self) -> None:
        if self._arrow_angle is None:
            if self._arrow_item is not None:
                self.canvas.itemconfigure(self._arrow_item, state="hidden")
            return
        angle = round(self._arrow_angle * 2) / 2
        photo = self._arrow_photos.get(angle)
        if photo is None:
            scale = 2
            s = lambda value: int(round(value * scale))
            box = lambda values: tuple(s(value) for value in values)
            image = Image.new("RGBA", (s(108), s(108)), (0, 0, 0, 0))
            self._draw_arrow(ImageDraw.Draw(image), 54, 54, angle, s, box)
            photo = ImageTk.PhotoImage(
                flatten_mini_transparency(image.resize((108, 108), Image.Resampling.LANCZOS)),
                master=self.panel,
            )
            if len(self._arrow_photos) >= 24:
                self._arrow_photos.clear()
            self._arrow_photos[angle] = photo
        if self._arrow_item is None:
            self._arrow_item = self.canvas.create_image(360, 258, image=photo)
        else:
            self.canvas.itemconfigure(self._arrow_item, image=photo, state="normal")
        self.canvas.tag_raise(self._arrow_item)

    def _render(self, include_arrow: bool = True):
        scale = 2
        s = lambda value: int(round(value * scale))
        box = lambda values: tuple(s(value) for value in values)
        image = Image.new("RGBA", (s(self.WIDTH), s(self.HEIGHT)), (0, 0, 0, 0))
        draw = ImageDraw.Draw(image)
        running = self.app.engine.is_running
        cx, cy = 360, 258

        # Fine radial guides and ticks, with no rectangular backdrop.
        for radius, color, width in ((190, "#403752", 1), (174, "#66507E", 1), (155, "#7D80A8", 1)):
            draw.ellipse(box((cx - radius, cy - radius, cx + radius, cy + radius)),
                         outline=color, width=s(width))
        for index in range(96):
            angle = index * math.tau / 96
            inner = 187 if index % 4 else 182
            outer = 191 if index % 4 else 195
            color = "#7A6E8D" if index % 4 else "#B5A4CA"
            draw.line((s(cx + math.cos(angle) * inner), s(cy + math.sin(angle) * inner),
                       s(cx + math.cos(angle) * outer), s(cy + math.sin(angle) * outer)),
                      fill=color, width=s(1))
        for index in range(16):
            angle = index * math.tau / 16
            draw.line((s(cx + math.cos(angle) * 135), s(cy + math.sin(angle) * 135),
                       s(cx + math.cos(angle) * 180), s(cy + math.sin(angle) * 180)),
                      fill="#3B3855", width=s(1))
        for index in range(40):
            angle = index * math.tau / 40
            radius = 151
            x, y = cx + math.cos(angle) * radius, cy + math.sin(angle) * radius
            tangent = (-math.sin(angle), math.cos(angle))
            radial = (math.cos(angle), math.sin(angle))
            points = [
                (x + tangent[0] * 5 - radial[0] * 4, y + tangent[1] * 5 - radial[1] * 4),
                (x - tangent[0] * 5 - radial[0] * 4, y - tangent[1] * 5 - radial[1] * 4),
                (x + radial[0] * 7, y + radial[1] * 7),
            ]
            draw.polygon([(s(px), s(py)) for px, py in points],
                         fill="#79E6E9" if index % 2 else "#B9A7D8")

        # Layered cyan reactor, subtle outer glow and segmented circuit tracks.
        for radius, color, width in ((138, "#152832", 2), (135, "#1C4350", 2), (132, "#347985", 1)):
            draw.ellipse(box((cx - radius, cy - radius, cx + radius, cy + radius)),
                         outline=color, width=s(width))
        for radius, fill, outline, width in (
            (130, "#173D4A", "#8CF8F4", 2), (122, "#1B5360", "#2E8E9B", 2),
            (110, "#255C69", "#68D6D9", 2), (96, "#262B39", "#4A939D", 2),
            (84, "#20212E", "#4A4B5B", 2),
        ):
            draw.ellipse(box((cx - radius, cy - radius, cx + radius, cy + radius)),
                         fill=fill, outline=outline, width=s(width))
        for start, end, color, width in (
            (202, 314, "#70F4F0", 3), (22, 134, "#4AA8B7", 2),
            (145, 183, "#B49AE8", 2), (325, 363, "#B49AE8", 2),
        ):
            draw.arc(box((cx - 127, cy - 127, cx + 127, cy + 127)),
                     start=start, end=end, fill=color, width=s(width))
        for radius in (61, 70, 79):
            for start in (8, 68, 128, 188, 248, 308):
                draw.arc(box((cx - radius, cy - radius, cx + radius, cy + radius)),
                         start=start, end=start + 38, fill="#50515D", width=s(2))
        for index in range(12):
            angle = index * math.tau / 12
            x1, y1 = cx + math.cos(angle) * 51, cy + math.sin(angle) * 51
            x2, y2 = cx + math.cos(angle) * 80, cy + math.sin(angle) * 80
            draw.line((s(x1), s(y1), s(x2), s(y2)), fill="#41434F", width=s(2))
            draw.ellipse(box((x2 - 2, y2 - 2, x2 + 2, y2 + 2)), fill="#8A9AA5")
        run_hover = self._hover == "run"
        draw.ellipse(box((cx - 49, cy - 49, cx + 49, cy + 49)),
                     outline="#315E70" if run_hover else "#244957", width=s(2))
        draw.ellipse(box((cx - 46, cy - 46, cx + 46, cy + 46)), fill="#142832",
                     outline="#F4F2FF" if run_hover else CYAN, width=s(2))
        draw.ellipse(box((cx - 39, cy - 39, cx + 39, cy + 39)), outline="#9868DD", width=s(2))
        # The selector is always visible; wheel or hover rotates it to a node.
        if include_arrow:
            arrow_angle = self._arrow_angle if self._arrow_angle is not None else -58.0
            self._draw_arrow(draw, cx, cy, arrow_angle, s, box)
        if self._selected is None:
            icon(draw, "stop" if running else "run", s(cx), s(cy), s(14),
                 "#FB7185" if running else WHITE, s(2))
        tracked_text(draw, (s(cx), s(cy + 42)),
                     self.app.t("radial.stop" if running else "radial.run").upper(),
                     s(11), WHITE, s(1.7), True, "center")
        draw.text((s(cx), s(cy + 62)), self.app.t("radial.interval", value=self.app.settings.interval_ms),
                  font=font(s(10)), fill="#BCE8EC", anchor="ma")

        node_colors = {
            "settings": "#C3B7EA", "profile": "#B38AF4", "capture": "#BE82EF",
            "fishing": "#FF6CBA", "appearance": "#A78BFA", "keys": "#EE80E7",
            "main": "#D7C8FF", "pointer": "#FF8D91",
        }
        for kind, symbol, label in self._nodes():
            x, y = self._positions[kind]
            hovered = self._hover == kind
            selected = self._selected == kind
            active = hovered or selected
            color = "#FFFFFF" if active else node_colors[kind]
            fill = "#352441" if active else "#1D1A2B"
            if active:
                draw.ellipse(box((x - 52, y - 52, x + 52, y + 52)), outline="#31566F", width=s(2))
                for start in (190, 310):
                    draw.arc(box((x - 50, y - 50, x + 50, y + 50)),
                             start=start, end=start + 42, fill=CYAN, width=s(2))
            for radius, outline, width in ((48, "#3A3153", 1), (44, color, 2), (39, "#66527E", 1)):
                draw.ellipse(box((x - radius, y - radius, x + radius, y + radius)),
                             fill=fill if radius == 39 else None, outline=outline, width=s(width))
            if selected:
                for start in (198, 18):
                    draw.arc(box((x - 48, y - 48, x + 48, y + 48)), start=start, end=start + 124,
                             fill=CYAN, width=s(2))
            for index in range(24):
                angle = index * math.tau / 24
                inner, outer = 34, 39 if index % 3 else 41
                draw.line((s(x + math.cos(angle) * inner), s(y + math.sin(angle) * inner),
                           s(x + math.cos(angle) * outer), s(y + math.sin(angle) * outer)),
                          fill=color if index % 3 else "#FFFFFF", width=s(2 if index % 3 == 0 else 1))
            draw.ellipse(box((x - 29, y - 29, x + 29, y + 29)), fill="#242032", outline=color, width=s(1))
            icon(draw, symbol, s(x), s(y), s(25), WHITE if active else color, s(1.5))

            left = x < cx
            label_x = x - 61 if left else x + 61
            tracked_text(draw, (s(label_x), s(y - 4)), label.upper(), s(12),
                         WHITE if active else MUTED, s(1.35), False,
                         "right" if left else "left", s(1), "#171220")
            if left:
                draw.line((s(label_x - 112), s(y + 15), s(label_x + 2), s(y + 15)),
                          fill=color, width=s(2 if active else 1))
            else:
                draw.line((s(label_x - 2), s(y + 15), s(label_x + 112), s(y + 15)),
                          fill=color, width=s(2 if active else 1))

        close_color = WHITE if self._hover == "close" else MUTED
        draw.text((s(333), s(493)), "X", font=font(s(18), True), fill=close_color)
        tracked_text(draw, (s(358), s(504)), self.app.t("mini.close").upper(), s(11), close_color,
                     s(1.6), False, "left", s(1), "#171220")
        settings = self.app.settings
        hotkeys = f"{settings.capture_hotkey_name} · {self.app.t('mini.capture_short')}    " \
                  f"{settings.start_hotkey_name} · {self.app.t('mini.start_short')}    " \
                  f"{settings.stop_hotkey_name} · {self.app.t('mini.stop_short')}"
        draw.text((s(cx), s(528)), hotkeys, font=font(s(9)), fill="#A79BB9", anchor="mm",
                  stroke_width=s(1), stroke_fill="#171220")
        return flatten_mini_transparency(image.resize((self.WIDTH, self.HEIGHT), Image.Resampling.LANCZOS))

    @staticmethod
    def _draw_arrow(draw, cx, cy, angle_degrees, s, box) -> None:
        """Draw the reference-style circular cyan pointer toward the selection."""
        angle = math.radians(angle_degrees)
        draw.arc(box((cx - 30, cy - 30, cx + 30, cy + 30)),
                 start=angle_degrees + 48, end=angle_degrees + 278,
                 fill=CYAN, width=s(4))
        radial = (math.cos(angle), math.sin(angle))
        tangent = (-math.sin(angle), math.cos(angle))
        tip = (cx + radial[0] * 37, cy + radial[1] * 37)
        base = (cx + radial[0] * 17, cy + radial[1] * 17)
        points = [
            tip,
            (base[0] + tangent[0] * 10, base[1] + tangent[1] * 10),
            (base[0] + radial[0] * 5, base[1] + radial[1] * 5),
            (base[0] - tangent[0] * 10, base[1] - tangent[1] * 10),
        ]
        draw.polygon([(s(x), s(y)) for x, y in points], fill=CYAN)
        draw.ellipse(box((cx - 4, cy - 4, cx + 4, cy + 4)), fill="#B9A7D8")

    def _region(self, x: int, y: int):
        for kind, (x1, y1, x2, y2) in self._hit_regions.items():
            if x1 <= x <= x2 and y1 <= y <= y2:
                return kind
        return None

    def _clicked(self, event) -> None:
        kind = self._region(event.x, event.y)
        if kind:
            self._spawn_ripple(event.x, event.y)
            self.activate(kind)

    def _spawn_ripple(self, x: int, y: int) -> None:
        ripple = ClickRipple(
            self.panel, self.panel.winfo_rootx() + x, self.panel.winfo_rooty() + y,
            on_close=lambda: None,
        )
        self._ripples.add(ripple)
        ripple.on_close = lambda current=ripple: self._ripples.discard(current)

    def _hovered(self, event) -> None:
        self._set_hover(self._region(event.x, event.y))

    def _set_hover(self, kind) -> None:
        if kind == self._hover:
            return
        self._hover = kind
        self.canvas.configure(cursor="hand2" if kind else "")
        if kind in self._positions:
            self._select(kind)
        else:
            self.refresh()

    def _wheel(self, event) -> str:
        direction = 1 if getattr(event, "num", None) == 5 or getattr(event, "delta", 0) < 0 else -1
        order = self._selection_order
        if self._selected not in order:
            index = 0 if direction > 0 else len(order) - 1
        else:
            index = (order.index(self._selected) + direction) % len(order)
        self._select(order[index])
        return "break"

    def _select(self, kind: str) -> None:
        if kind not in self._positions:
            return
        self._cancel_arrow_animation()
        x, y = self._positions[kind]
        target = math.degrees(math.atan2(y - 258, x - 360))
        first_selection = self._arrow_angle is None
        if first_selection:
            # Do not make the user wait for a decorative sweep before feedback.
            current = target
        else:
            current = self._arrow_angle
            target = current + (target - current + 180.0) % 360.0 - 180.0
        self._selected = kind
        self._arrow_angle = current
        self._arrow_target = target
        self._animation_from = current
        self._animation_started = time.monotonic()
        self.refresh()
        if not first_selection and abs(target - current) > 0.01:
            self._arrow_after = self.panel.after(16, self._animate_arrow)

    def _animate_arrow(self) -> None:
        self._arrow_after = None
        if self._selected is None or self._arrow_target is None:
            return
        progress = min(1.0, (time.monotonic() - self._animation_started) / 0.10)
        eased = 1.0 - (1.0 - progress) ** 3
        self._arrow_angle = self._animation_from + (self._arrow_target - self._animation_from) * eased
        # Repaint only the 108 px pointer, never the complete 720 x 540 scene.
        self._refresh_arrow()
        if progress < 1.0:
            self._arrow_after = self.panel.after(16, self._animate_arrow)
        else:
            self._arrow_angle = self._arrow_target
            self._refresh_arrow()

    def _cancel_arrow_animation(self) -> None:
        if self._arrow_after is not None:
            try:
                self.panel.after_cancel(self._arrow_after)
            except tk.TclError:
                pass
            self._arrow_after = None

    def _confirm_selection(self, _event=None) -> str:
        if self._selected:
            self._spawn_ripple(*self._positions[self._selected])
            self.activate(self._selected)
        return "break"

    def _escape(self, _event=None) -> str:
        if self._selected:
            self._cancel_arrow_animation()
            self._selected = None
            self._arrow_angle = None
            self._arrow_target = None
            self.refresh()
        else:
            self.close()
        return "break"

    def activate(self, kind: str) -> None:
        if kind == "run":
            self.app._mini_toggle_run()
        elif kind == "close":
            self.close()
        elif (kind in {"capture", "keys", "pointer", "fishing"}
              and self.app.settings.mini_full_access):
            self.mini.open_tool(kind)
        elif kind == "capture":
            self.close()
            self.app._start_capture()
        elif kind == "keys":
            self.close()
            self.app._restore_window()
            self.app._add_key()
        elif kind == "pointer":
            self.close()
            self.app._restore_window()
            self.app._add_pointer()
        elif kind == "main":
            self.close()
            self.app._restore_window()
        else:
            self.open_main_section(kind)

    def open_main_section(self, section: str) -> None:
        keys = {"profile": "tabs.profile", "settings": "tabs.settings",
                "appearance": "tabs.customization", "fishing": "tabs.fishing"}
        if section not in keys:
            return
        self.close()
        self.app._restore_window()
        self.app.section_tabs.set(self.app.t(keys[section]))
        self.app._section_changed()

    def toggle(self) -> None:
        if self.panel.winfo_viewable():
            self.close()
            return
        self.refresh()
        self.panel.deiconify()
        self.panel.update_idletasks()
        x = self.mini.badge.winfo_rootx() + self.mini.badge.winfo_width() // 2 - self.WIDTH // 2
        y = self.mini.badge.winfo_rooty() + self.mini.badge.winfo_height() // 2 - self.HEIGHT // 2
        from .native import user32
        left, top = user32.GetSystemMetrics(76), user32.GetSystemMetrics(77)
        virtual_width, virtual_height = user32.GetSystemMetrics(78), user32.GetSystemMetrics(79)
        x = max(left + 8, min(x, left + virtual_width - self.WIDTH - 8))
        y = max(top + 8, min(y, top + virtual_height - self.HEIGHT - 8))
        self.panel.geometry(f"+{x}+{y}")
        self.panel.lift()
        self.panel.focus_force()

    def close(self) -> None:
        self._cancel_arrow_animation()
        self._selected = None
        self._arrow_angle = None
        self._arrow_target = None
        if self.panel.winfo_exists():
            self.panel.withdraw()

    def destroy(self) -> None:
        self._cancel_arrow_animation()
        for ripple in tuple(self._ripples):
            ripple.close()
        self._ripples.clear()
        self._photos.clear()
        self._arrow_photos.clear()
        if self.panel.winfo_exists():
            self.panel.destroy()
