"""Reference-style floating sidebar with real PulseClick commands."""
from __future__ import annotations

import tkinter as tk

from PIL import Image, ImageDraw, ImageTk

from .floating import font, icon, star_points, tracked_text
from .mini_styles import flatten_mini_transparency

TRANSPARENT = "#010203"
WHITE = "#F8F5FF"
MUTED = "#B8AEC6"
ACCENT = "#E315D4"
PANEL = "#17161F"


class SidebarMiniPanel:
    WIDTH = 420
    HEIGHT = 570

    def __init__(self, app, mini) -> None:
        self.app = app
        self.mini = mini
        self._hover = None
        self._notice = app.t("mini.remap_hint")
        self._notice_color = MUTED
        self._remap_kind = None
        self._photos = {}
        self.panel = tk.Toplevel(app)
        self.panel.withdraw()
        self.panel.overrideredirect(True)
        self.panel.attributes("-topmost", True)
        self.panel.configure(bg=TRANSPARENT)
        self.panel.attributes("-transparentcolor", TRANSPARENT)
        self.panel.geometry(f"{self.WIDTH}x{self.HEIGHT}")
        self.panel.resizable(False, False)
        self.panel.protocol("WM_DELETE_WINDOW", self.close)
        self.panel.bind("<Key>", self.app._capture_remap_key)
        self.body = tk.Canvas(
            self.panel, width=self.WIDTH, height=self.HEIGHT, bg=TRANSPARENT,
            highlightthickness=0, borderwidth=0, cursor="",
        )
        self.body.pack(fill="both", expand=True)
        self.body.bind("<Button-1>", self._clicked)
        self.body.bind("<Motion>", self._hovered)
        self.body.bind("<Leave>", lambda _event: self._set_hover(None))

        self.interval_var = tk.StringVar(value=str(app.settings.interval_ms))
        self.cycles_var = tk.StringVar(value=str(app.settings.cycles))
        self.interval_entry = self._entry(self.interval_var, 175, 99, 76)
        self.cycles_entry = self._entry(self.cycles_var, 325, 99, 52)
        self._regions = {
            "close": (366, 18, 408, 64),
            "run": (88, 174, 400, 224),
            "capture": (88, 237, 400, 278),
            "keys": (88, 285, 400, 326),
            "pointer": (88, 333, 400, 374),
            "fishing": (88, 381, 400, 422),
            "hotkey_capture": (88, 469, 187, 502),
            "hotkey_start": (192, 469, 295, 502),
            "hotkey_stop": (300, 469, 400, 502),
            "main": (88, 518, 236, 548),
            "hide": (292, 518, 400, 548),
            "rail_profile": (8, 79, 66, 137),
            "rail_capture": (8, 148, 66, 206),
            "rail_keys": (8, 217, 66, 275),
            "rail_pointer": (8, 286, 66, 344),
            "rail_fishing": (8, 355, 66, 413),
            "rail_settings": (8, 424, 66, 482),
            "rail_appearance": (8, 493, 66, 551),
        }
        self.refresh()

    def _entry(self, variable, x, y, width):
        entry = tk.Entry(
            self.body, textvariable=variable, justify="center", relief="flat",
            bg="#27232F", fg=WHITE, insertbackground=WHITE, borderwidth=0,
            highlightthickness=0, font=("Segoe UI", 11),
        )
        self.body.create_window(x, y + 15, width=width, height=25, window=entry, tags=("control",))
        entry.bind("<Return>", lambda _event: self.app._apply_mini_settings())
        entry.bind("<FocusOut>", lambda _event: self.app._apply_mini_settings())
        return entry

    def refresh_settings(self):
        self.interval_var.set(str(self.app.settings.interval_ms))
        self.cycles_var.set(str(self.app.settings.cycles))

    def refresh_hotkeys(self):
        self.refresh()

    def set_running(self, _running):
        self.refresh()

    def set_remap(self, kind):
        self._remap_kind = kind
        self._notice = self.app.t("mini.remap_wait")
        self._notice_color = "#E9D5FF"
        self.refresh()

    def set_notice(self, text, error=False):
        self._notice = text
        self._notice_color = "#FB7185" if error else "#6EE7B7"
        self.refresh()

    def _set_hover(self, kind):
        if kind == self._hover:
            return
        self._hover = kind
        self.body.configure(cursor="hand2" if kind else "")
        self.refresh()

    def _region(self, x, y):
        return next((kind for kind, (x1, y1, x2, y2) in reversed(self._regions.items())
                     if x1 <= x <= x2 and y1 <= y <= y2), None)

    def _hovered(self, event):
        self._set_hover(self._region(event.x, event.y))

    def _clicked(self, event):
        kind = self._region(event.x, event.y)
        if kind:
            self.activate(kind)

    def activate(self, kind):
        if kind == "close":
            self.close()
        elif kind == "run":
            self.app._mini_toggle_run()
        elif (kind.removeprefix("rail_") in {"capture", "keys", "pointer", "fishing"}
              and self.app.settings.mini_full_access):
            self.mini.open_tool(kind.removeprefix("rail_"))
        elif kind in {"capture", "rail_capture"}:
            self.close()
            self.app._start_capture()
        elif kind in {"keys", "rail_keys"}:
            self.close()
            self.app._restore_window()
            self.app._add_key()
        elif kind in {"pointer", "rail_pointer"}:
            self.close()
            self.app._restore_window()
            self.app._add_pointer()
        elif kind == "hide":
            self.app._set_mini_enabled(False)
        elif kind.startswith("hotkey_"):
            self.app._begin_hotkey_remap(kind.removeprefix("hotkey_"))
        else:
            section = kind.removeprefix("rail_")
            if section == "main":
                self.close()
                self.app._restore_window()
            else:
                self.open_main_section(section)

    def open_main_section(self, section):
        keys = {"profile": "tabs.profile", "settings": "tabs.settings",
                "appearance": "tabs.customization", "fishing": "tabs.fishing"}
        if section not in keys:
            return
        self.close()
        self.app._restore_window()
        self.app.section_tabs.set(self.app.t(keys[section]))
        self.app._section_changed()

    def refresh(self):
        if not self.panel.winfo_exists():
            return
        settings = self.app.settings
        key = (
            settings.language, settings.mini_accent, self.app.engine.is_running, self._hover,
            self._notice, self._notice_color, self._remap_kind,
            settings.capture_hotkey_name, settings.start_hotkey_name, settings.stop_hotkey_name,
        )
        photo = self._photos.get(key)
        if photo is None:
            self.last_render = self._render()
            photo = ImageTk.PhotoImage(self.last_render, master=self.panel)
            if len(self._photos) >= 20:
                self._photos.clear()
            self._photos[key] = photo
        if not hasattr(self, "_image_item"):
            self._image_item = self.body.create_image(0, 0, image=photo, anchor="nw")
        else:
            self.body.itemconfigure(self._image_item, image=photo)
        self.body.tag_lower(self._image_item)
        self.body.tag_raise("control")

    def _render(self):
        scale = 2
        s = lambda value: int(round(value * scale))
        box = lambda values: tuple(s(value) for value in values)
        image = Image.new("RGBA", (s(self.WIDTH), s(self.HEIGHT)), (0, 0, 0, 0))
        draw = ImageDraw.Draw(image)
        accent = self.app.settings.mini_accent
        running = self.app.engine.is_running

        # Separate rounded silhouettes follow the reference; everything outside is transparent.
        draw.rounded_rectangle(box((0, 0, 75, 569)), radius=s(28), fill="#111118", outline="#302A3A", width=s(1))
        draw.rounded_rectangle(box((67, 0, 419, 569)), radius=s(28), fill=PANEL, outline="#494050", width=s(1))
        draw.rounded_rectangle(box((82, 84, 401, 137)), radius=s(16), fill="#23212A", outline="#4B4351", width=s(1))

        # The two logos and the navigation rail.
        for x in (18, 87):
            draw.rounded_rectangle(box((x, 19, x + 43, 63)), radius=s(13), fill=ACCENT, outline="#F7B5EF", width=s(1))
            draw.polygon(star_points(s(x + 21.5), s(41), s(13), s(6)), fill=WHITE)
        draw.text((s(143), s(20)), "PulseClick", font=font(s(18), True), fill=WHITE)
        draw.text((s(143), s(47)), self.app.t("mini.workspace"), font=font(s(11)), fill=MUTED)
        draw.line((s(384), s(35), s(391), s(42), s(398), s(35)), fill=MUTED, width=s(2))

        rail = (("rail_profile", "profile"), ("rail_capture", "capture"), ("rail_keys", "keys"),
                ("rail_pointer", "pointer"), ("rail_fishing", "fishing"),
                ("rail_settings", "settings"), ("rail_appearance", "appearance"))
        for (kind, symbol), y in zip(rail, (108, 177, 246, 315, 384, 453, 522)):
            active = kind == "rail_profile"
            hovered = self._hover == kind
            if active or hovered:
                draw.rounded_rectangle(box((13, y - 25, 62, y + 25)), radius=s(14),
                                       fill=ACCENT if active else "#30243B", outline="#D88ED4", width=s(1))
            icon(draw, symbol, s(37), s(y), s(21), WHITE if active or hovered else MUTED, s(1.5))

        # Search-shaped parameter bar, repurposed for the app's actual settings.
        icon(draw, "settings", s(106), s(109), s(18), MUTED, s(1.3))
        draw.text((s(130), s(91)), self.app.t("mini.interval"), font=font(s(8), True), fill=MUTED)
        draw.text((s(288), s(91)), self.app.t("mini.cycles"), font=font(s(8), True), fill=MUTED)
        draw.line((s(266), s(96), s(266), s(125)), fill="#4B4351", width=s(1))

        tracked_text(draw, (s(88), s(158)), self.app.t("mini.main_menu").upper(), s(10), WHITE, s(1.7), True)
        run_hover = self._hover == "run"
        draw.rounded_rectangle(box((88, 174, 400, 224)), radius=s(15),
                               fill="#F021D7" if run_hover else ACCENT,
                               outline="#FF9BEE", width=s(1))
        icon(draw, "stop" if running else "run", s(114), s(199), s(22), WHITE, s(2))
        draw.text((s(143), s(186)), self.app.t("radial.stop" if running else "radial.run"),
                  font=font(s(15), True), fill=WHITE)
        draw.text((s(319), s(190)), self.app.settings.start_hotkey_name,
                  font=font(s(10), True), fill="#FFE4FA")

        rows = (("capture", "capture", "mini.capture"), ("keys", "keys", "mini.keys"),
                ("pointer", "pointer", "mini.pointer_short"), ("fishing", "fishing", "tabs.fishing"))
        for (kind, symbol, label), y in zip(rows, (257, 305, 353, 401)):
            hovered = self._hover == kind
            if hovered:
                draw.rounded_rectangle(box((88, y - 20, 400, y + 20)), radius=s(11), fill="#292331")
            icon(draw, symbol, s(109), s(y), s(20), WHITE if hovered else MUTED, s(1.4))
            draw.text((s(140), s(y - 10)), self.app.t(label), font=font(s(12)), fill=WHITE if hovered else MUTED)

        tracked_text(draw, (s(88), s(450)), self.app.t("mini.hotkeys").upper(), s(8), MUTED, s(1.3), True)
        hotkeys = (("hotkey_capture", "capture", 88, 187), ("hotkey_start", "start", 192, 295),
                   ("hotkey_stop", "stop", 300, 400))
        for kind, name, x1, x2 in hotkeys:
            active = self._remap_kind == name
            hovered = self._hover == kind
            draw.rounded_rectangle(box((x1, 469, x2, 502)), radius=s(9),
                                   fill="#3B2447" if active or hovered else "#24202C",
                                   outline=accent if active else "#4A4052", width=s(1))
            key_name = getattr(settings := self.app.settings, f"{name}_hotkey_name")
            label = self.app.t(f"mini.{name}_short")
            draw.text((s((x1 + x2) / 2), s(477)), f"{key_name} · {label}", font=font(s(8), True),
                      fill=WHITE if active or hovered else MUTED, anchor="ma")

        for kind, label, x in (("main", "mini.main_window", 88), ("hide", "mini.hide", 400)):
            color = WHITE if self._hover == kind else MUTED
            draw.text((s(x), s(527)), self.app.t(label), font=font(s(10)),
                      fill=color, anchor="la" if kind == "main" else "ra")
        notice = self._notice
        while notice and draw.textlength(notice, font=font(s(8))) > s(310):
            notice = notice[:-2]
        draw.text((s(88), s(553)), notice, font=font(s(8)), fill=self._notice_color)
        return flatten_mini_transparency(image.resize((self.WIDTH, self.HEIGHT), Image.Resampling.LANCZOS))

    def close(self):
        self._remap_kind = None
        if self.panel.winfo_exists():
            self.panel.withdraw()

    def destroy(self):
        self._photos.clear()
        if self.panel.winfo_exists():
            self.panel.destroy()
