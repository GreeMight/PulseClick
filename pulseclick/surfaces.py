"""Continuous, window-aligned panel compositing for CustomTkinter.

Tk widgets cannot alpha-blend over a sibling widget.  This module instead gives
 every exposed surface a crop of the *same* window-sized composition.  Text is
painted on a canvas (without a rectangular Tk.Label background), while controls
keep their normal opaque shapes above the composition.
"""
from __future__ import annotations

import tkinter as tk

import customtkinter as ctk
from PIL import Image, ImageDraw, ImageTk

from .theme import PANEL, PANEL_ALT, ROW


SURFACE_COLORS = {PANEL, "#100A22", PANEL_ALT}
TAG = "pulseclick_surface"


class SurfaceLabel(ctk.CTkLabel):
    """A CTkLabel whose plain text has no rectangular native-label backdrop."""

    def __init__(self, *args, **kwargs):
        self._surface_text_id = None
        super().__init__(*args, **kwargs)
        self._canvas.bind("<Configure>", lambda _event=None: self._sync_surface_text(), add=True)
        self._sync_surface_text()

    @property
    def _uses_canvas_text(self) -> bool:
        return self._fg_color == "transparent" and self._image is None

    def _draw(self, no_color_updates=False):
        super()._draw(no_color_updates)
        self._sync_surface_text()

    def configure(self, require_redraw=False, **kwargs):
        super().configure(require_redraw=require_redraw, **kwargs)
        self._sync_surface_text()

    def _update_font(self):
        super()._update_font()
        self._sync_surface_text()

    def _sync_surface_text(self) -> None:
        if not hasattr(self, "_canvas") or not self._canvas.winfo_exists():
            return
        if not self._uses_canvas_text:
            if self._surface_text_id is not None:
                self._canvas.delete(self._surface_text_id)
                self._surface_text_id = None
            self._label.grid()
            self._create_grid()
            return

        # Keep the native Label managed for requested-size calculation, but
        # below the canvas so its opaque background is never visible.
        self._label.lower(self._canvas)
        self._canvas.itemconfig("inner_parts", fill="", outline="")
        self._canvas.itemconfig("border_parts", fill="", outline="")
        if self._surface_text_id is None:
            self._surface_text_id = self._canvas.create_text(
                0, 0, text="", anchor=self._anchor, tags=("pulseclick_surface_text",),
            )
        # A zero-width CTkLabel normally relies on its native child to request
        # space.  Mirror that request into the canvas which now paints text.
        requested_width = (
            self._apply_widget_scaling(self._desired_width)
            if self._desired_width else self._label.winfo_reqwidth()
        )
        requested_height = max(
            self._apply_widget_scaling(self._desired_height), self._label.winfo_reqheight(),
        )
        if float(self._canvas.cget("width")) != requested_width:
            self._canvas.configure(width=requested_width)
        if float(self._canvas.cget("height")) != requested_height:
            self._canvas.configure(height=requested_height)
        width = max(1, self._canvas.winfo_width())
        height = max(1, self._canvas.winfo_height())
        pad = self._apply_widget_scaling(min(self._corner_radius, round(self._current_height / 2)))
        anchor = self._anchor
        x = pad if anchor.endswith("w") else width - pad if anchor.endswith("e") else width / 2
        y = pad if anchor.startswith("n") else height - pad if anchor.startswith("s") else height / 2
        state = str(self._label.cget("state"))
        color = self._text_color_disabled if state == "disabled" else self._text_color
        self._canvas.coords(self._surface_text_id, x, y)
        self._canvas.itemconfigure(
            self._surface_text_id,
            text=self._text,
            fill=self._apply_appearance_mode(color),
            font=self._apply_font_scaling(self._font),
            anchor=anchor,
            justify=self._label.cget("justify"),
            width=self._apply_widget_scaling(self._wraplength),
            state="disabled" if state == "disabled" else "normal",
        )
        self._canvas.tag_raise(self._surface_text_id)


class SurfaceSwitch(ctk.CTkSwitch):
    """A switch whose text and outer canvas have no opaque rectangles."""

    def __init__(self, *args, **kwargs):
        self._surface_text_id = None
        super().__init__(*args, **kwargs)
        self._text_label.lower(self._bg_canvas)
        self._bg_canvas.bind("<Configure>", lambda _event=None: self._sync_surface_text(), add=True)
        self._bg_canvas.bind("<Button-1>", self.toggle)
        self._bg_canvas.bind("<Enter>", self._on_enter)
        self._bg_canvas.bind("<Leave>", self._on_leave)
        self._sync_surface_text()

    def _draw(self, no_color_updates=False):
        super()._draw(no_color_updates)
        self._sync_surface_text()

    def configure(self, require_redraw=False, **kwargs):
        super().configure(require_redraw=require_redraw, **kwargs)
        self._sync_surface_text()

    def _update_font(self):
        super()._update_font()
        self._sync_surface_text()

    def _sync_surface_text(self) -> None:
        if not hasattr(self, "_bg_canvas") or not self._bg_canvas.winfo_exists():
            return
        self._text_label.lower(self._bg_canvas)
        if self._surface_text_id is None:
            self._surface_text_id = self._bg_canvas.create_text(
                0, 0, text="", anchor="w", tags=("pulseclick_surface_text",),
            )
        x = self._apply_widget_scaling(self._switch_width + 6)
        y = max(1, self._bg_canvas.winfo_height()) / 2
        color = self._text_color_disabled if self._state == tk.DISABLED else self._text_color
        self._bg_canvas.coords(self._surface_text_id, x, y)
        self._bg_canvas.itemconfigure(
            self._surface_text_id,
            text=self._text_label.cget("text"),
            fill=self._apply_appearance_mode(color),
            font=self._apply_font_scaling(self._font),
            state="disabled" if self._state == tk.DISABLED else "normal",
        )
        self._bg_canvas.tag_raise(self._surface_text_id)


class SurfaceCompositor:
    """Project one root composition into visible panels, labels and controls."""

    def __init__(self, app) -> None:
        self.app = app
        self._records: dict[int, tuple[object, object, object]] = {}
        self._signatures: dict[int, tuple] = {}
        self._background_key = None
        self._opacity = None
        self._composite = None
        self._refreshing = False

    def refresh(self, background: Image.Image, opacity: int) -> None:
        if self._refreshing:
            return
        self._refreshing = True
        try:
            opacity = max(0, min(100, int(opacity)))
            key = (id(background), background.size)
            if key != self._background_key or opacity != self._opacity:
                panel_color = self.app._calculated_panel_color()
                overlay = Image.new("RGB", background.size, panel_color)
                self._composite = Image.blend(background.convert("RGB"), overlay, opacity / 100)
                self._background_key = key
                self._opacity = opacity
            self.app.update_idletasks()
            for panel_name in ("left_panel", "right_panel"):
                panel = getattr(self.app, panel_name, None)
                if panel is not None and panel.winfo_exists():
                    self._paint_tree(panel, False)
            # Hidden tab images stay warm in the cache; only destroyed widgets
            # are released. This prevents visible reloads when switching tabs.
            alive = []
            for key, record in self._records.items():
                try:
                    if record[0].winfo_exists():
                        alive.append(key)
                    else:
                        self._signatures.pop(key, None)
                except Exception:
                    self._signatures.pop(key, None)
            self._records = {key: self._records[key] for key in alive}
        finally:
            self._refreshing = False

    def _surface_frame(self, widget) -> bool:
        if widget in (getattr(self.app, "left_panel", None), getattr(self.app, "right_panel", None)):
            return True
        try:
            color = widget.cget("fg_color")
        except Exception:
            return False
        dynamic_colors = {
            self.app.panel_color,
            getattr(self.app, "panel_color", PANEL),
        }
        if self.app.settings.ui_mode == "modern":
            from .modern_ui import AURORA_PANEL_ALT
            dynamic_colors.update((AURORA_PANEL_ALT, "#0C1525"))
        return color in SURFACE_COLORS or color in dynamic_colors

    def _in_current_tab(self, widget) -> bool:
        tabs = getattr(self.app, "section_tabs", None)
        if tabs is None:
            return False
        try:
            current = tabs.tab(tabs.get())
            node = widget
            while node is not None and node is not self.app:
                if node is current:
                    return True
                node = getattr(node, "master", None)
        except Exception:
            pass
        return False

    def _visible(self, widget) -> bool:
        return bool(widget.winfo_viewable()) or self._in_current_tab(widget)

    def _paint_tree(self, widget, solid_ancestor: bool) -> None:
        if not widget.winfo_exists() or not self._visible(widget):
            return

        is_scroll = isinstance(widget, ctk.CTkScrollableFrame)
        is_tab = isinstance(widget, ctk.CTkTabview)
        is_frame = isinstance(widget, ctk.CTkFrame) and not is_scroll
        surface = (is_scroll or is_tab or is_frame) and self._surface_frame(widget)
        solid = solid_ancestor or ((is_scroll or is_frame) and not surface)

        if not solid_ancestor:
            if is_scroll:
                # CTkScrollableFrame is a Tk.Frame embedded in a canvas.  Both
                # its exposed frame and its parent frame/canvas need the crop.
                self._paint_plain_frame(widget)
                self._paint_canvas(widget._parent_frame._canvas, above=True)
                self._paint_canvas(widget._parent_canvas, above=False)
            elif is_tab:
                self._paint_canvas(widget._canvas, above=True)
            elif is_frame and surface:
                radius = widget.cget("corner_radius") if widget in (
                    getattr(self.app, "left_panel", None), getattr(self.app, "right_panel", None),
                ) else 0
                self._paint_canvas(widget._canvas, above=True, radius=radius)
            elif isinstance(widget, SurfaceLabel) and widget._uses_canvas_text:
                self._paint_canvas(widget._canvas, above=True, text_id=widget._surface_text_id)
            elif isinstance(widget, SurfaceSwitch):
                self._paint_canvas(widget._bg_canvas, above=True, text_id=widget._surface_text_id)
                self._paint_canvas(widget._canvas, above=False)
            elif hasattr(widget, "_canvas") and not isinstance(widget, ctk.CTkLabel):
                # Keep button/entry/slider artwork opaque, but replace the
                # rectangular canvas visible around its rounded shape.
                self._paint_canvas(widget._canvas, above=False)

        try:
            children = widget.winfo_children()
        except Exception:
            return
        for child in children:
            # Internal native labels/canvases are handled through their owner.
            if isinstance(widget, SurfaceLabel) or child is getattr(widget, "_canvas", None):
                continue
            self._paint_tree(child, solid)

    def _geometry(self, widget) -> tuple[int, int, int, int] | None:
        try:
            width, height = int(widget.winfo_width()), int(widget.winfo_height())
            if width < 2 or height < 2 or not self._visible(widget):
                return None
            x = int(widget.winfo_rootx() - self.app.winfo_rootx())
            y = int(widget.winfo_rooty() - self.app.winfo_rooty())
            return x, y, width, height
        except Exception:
            return None

    def _crop(self, widget, radius: int = 0) -> tuple[Image.Image, int, int, int, int] | None:
        geometry = self._geometry(widget)
        if geometry is None or self._composite is None:
            return None
        x, y, width, height = geometry
        root_width, root_height = self._composite.size
        left, top = max(0, x), max(0, y)
        right, bottom = min(root_width, x + width), min(root_height, y + height)
        if right <= left or bottom <= top:
            return None
        crop = Image.new("RGB", (width, height), self.app.panel_color)
        crop.paste(self._composite.crop((left, top, right, bottom)), (left - x, top - y))
        if radius and widget in (getattr(self.app, "left_panel", None), getattr(self.app, "right_panel", None)):
            # Only the two outer panels have rounded cut-outs.  Nested surfaces
            # reuse the same pixels, so no seams appear between tabs or scrolls.
            root_image = getattr(self.app, "_background_source_display", None)
            if root_image is not None:
                base = Image.new("RGB", (width, height), self.app.panel_color)
                base.paste(root_image.crop((left, top, right, bottom)), (left - x, top - y))
                scale = 2
                mask = Image.new("L", (width * scale, height * scale), 0)
                ImageDraw.Draw(mask).rounded_rectangle(
                    (0, 0, width * scale - 1, height * scale - 1),
                    radius=max(0, int(radius)) * scale, fill=255,
                )
                mask = mask.resize((width, height), Image.Resampling.LANCZOS)
                crop = Image.composite(crop, base, mask)
        return crop, x, y, width, height

    def _store(self, canvas, item, photo) -> None:
        self._records[id(canvas)] = (canvas, item, photo)

    def _paint_canvas(self, canvas, above: bool, radius: int = 0, text_id=None) -> None:
        key = id(canvas)
        geometry = self._geometry(canvas)
        if geometry is None:
            return
        signature = (self._background_key, self._opacity, geometry, int(radius))
        previous = self._records.get(key)
        if previous is not None and previous[0] is canvas and self._signatures.get(key) == signature:
            try:
                if canvas.type(previous[1]) == "image":
                    return
            except Exception:
                pass
        result = self._crop(canvas, radius)
        if result is None:
            return
        crop, _x, _y, width, height = result
        photo = ImageTk.PhotoImage(crop, master=canvas)
        if previous is not None and previous[0] is canvas:
            item = previous[1]
            try:
                canvas.itemconfigure(item, image=photo)
            except Exception:
                item = None
        else:
            item = None
        if item is None:
            canvas.delete(TAG)
            item = canvas.create_image(0, 0, image=photo, anchor="nw", tags=(TAG,))
        canvas.coords(item, 0, 0)
        if above:
            canvas.tag_raise(item)
            if text_id is not None:
                canvas.tag_raise(text_id)
        else:
            canvas.tag_lower(item)
        self._store(canvas, item, photo)
        self._signatures[key] = signature

    def _paint_plain_frame(self, frame) -> None:
        key = id(frame)
        geometry = self._geometry(frame)
        if geometry is None:
            return
        signature = (self._background_key, self._opacity, geometry)
        previous = self._records.get(key)
        if previous is not None and previous[0] is frame and self._signatures.get(key) == signature:
            try:
                if previous[1].winfo_exists() and previous[1].find_all():
                    return
            except Exception:
                pass
        result = self._crop(frame)
        if result is None:
            return
        crop, _x, _y, _width, _height = result
        photo = ImageTk.PhotoImage(crop, master=self.app)
        surface = getattr(frame, "_pulseclick_surface_label", None)
        if surface is None or not surface.winfo_exists():
            surface = tk.Canvas(frame, borderwidth=0, highlightthickness=0, bg=self.app.panel_color)
            surface.place(x=0, y=0, relwidth=1, relheight=1)
            surface.tk.call("lower", surface._w)
            frame._pulseclick_surface_label = surface
            self._watch_scrolling(frame)
        else:
            surface.delete("all")
        surface.create_image(0, 0, image=photo, anchor="nw")
        surface.tk.call("lower", surface._w)
        self._records[key] = (frame, surface, photo)
        self._signatures[key] = signature

    def _watch_scrolling(self, frame) -> None:
        canvas = frame._parent_canvas
        scrollbar = frame._scrollbar
        original_y = canvas.cget("yscrollcommand")
        original_x = canvas.cget("xscrollcommand")

        def command(_original, first, last):
            scrollbar.set(first, last)
            self.app._schedule_background_refresh()

        if original_y or str(canvas.cget("orient")) == "vertical":
            canvas.configure(yscrollcommand=lambda first, last: command(original_y, first, last))
        if original_x:
            canvas.configure(xscrollcommand=lambda first, last: command(original_x, first, last))
