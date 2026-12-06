"""Transparent, hook-free screen overlay for safe multi-point capture."""
from __future__ import annotations

import tkinter as tk
from typing import Callable

import customtkinter as ctk

from .native import user32


class PointCaptureOverlay:
    """Cover the virtual desktop and receive selection clicks as ordinary Tk events."""

    def __init__(self, master, on_point: Callable[[int, int], None],
                 on_finish: Callable[[], None], on_cancel: Callable[[], None]) -> None:
        self.master = master
        self.on_point = on_point
        self.on_finish = on_finish
        self.on_cancel = on_cancel
        self._closed = False

        left = user32.GetSystemMetrics(76)
        top = user32.GetSystemMetrics(77)
        width = user32.GetSystemMetrics(78)
        height = user32.GetSystemMetrics(79)

        self.overlay = tk.Toplevel(master)
        self.overlay.overrideredirect(True)
        self.overlay.configure(bg="#0B0618", cursor="crosshair")
        self.overlay.attributes("-alpha", 0.035, "-topmost", True)
        self.overlay.geometry(f"{width}x{height}+{left}+{top}")
        self.overlay.bind("<Button-1>", self._left_click)
        self.overlay.bind("<Button-3>", self._right_click)
        self.overlay.bind("<Escape>", self._escape)

        self.panel = ctk.CTkToplevel(master)
        self.panel.overrideredirect(True)
        self.panel.attributes("-topmost", True)
        self.panel.configure(fg_color="#17102D")
        self.panel.geometry("390x118")
        self.panel.resizable(False, False)
        frame = ctk.CTkFrame(self.panel, fg_color="#17102D", corner_radius=18,
                             border_width=1, border_color="#8B5CF6")
        frame.pack(fill="both", expand=True)
        ctk.CTkLabel(frame, text=master.t("capture.title"), text_color="#F6F0FF",
                     font=ctk.CTkFont("Segoe UI", 17, "bold")).pack(pady=(12, 0))
        self.count_label = ctk.CTkLabel(
            frame, text=master.t("capture.count", count=0),
            text_color="#C4B5FD", font=ctk.CTkFont("Segoe UI", 12),
        )
        self.count_label.pack(pady=(4, 8))
        done = ctk.CTkButton(frame, text=master.t("capture.done"), width=92, height=28, corner_radius=12,
                             fg_color="#8B5CF6", hover_color="#A78BFA", command=self._finish)
        done.pack(side="left", padx=(94, 6), pady=(0, 10))
        cancel = ctk.CTkButton(frame, text=master.t("capture.cancel"), width=92, height=28, corner_radius=12,
                               fg_color="#2C1C4E", hover_color="#493068", command=self._cancel)
        cancel.pack(side="left", padx=(6, 0), pady=(0, 10))
        self.panel.bind("<Button-3>", self._right_click)
        self.panel.bind("<Escape>", self._escape)

        master.update_idletasks()
        panel_x = master.winfo_screenwidth() // 2 - 195
        self.panel.geometry(f"+{max(0, panel_x)}+24")
        self.overlay.deiconify()
        self.panel.deiconify()
        self.panel.lift()
        self.overlay.focus_force()

    def _left_click(self, event) -> str:
        self.on_point(int(event.x_root), int(event.y_root))
        return "break"

    def _right_click(self, _event=None) -> str:
        self._finish()
        return "break"

    def _escape(self, _event=None) -> str:
        self._cancel()
        return "break"

    def _finish(self) -> None:
        if not self._closed:
            self.on_finish()

    def _cancel(self) -> None:
        if not self._closed:
            self.on_cancel()

    def set_count(self, count: int) -> None:
        if not self._closed:
            self.count_label.configure(text=self.master.t("capture.count", count=count))

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        for window in (self.panel, self.overlay):
            try:
                window.destroy()
            except tk.TclError:
                pass


class RegionCaptureOverlay:
    """Drag a physical-pixel rectangle anywhere on the virtual desktop."""

    def __init__(
        self, master, on_region: Callable[[int, int, int, int], None],
        on_cancel: Callable[[], None],
    ) -> None:
        self.master = master
        self.on_region = on_region
        self.on_cancel = on_cancel
        self._closed = False
        self._start: tuple[int, int] | None = None
        self._rectangle = None
        left = user32.GetSystemMetrics(76)
        top = user32.GetSystemMetrics(77)
        width = user32.GetSystemMetrics(78)
        height = user32.GetSystemMetrics(79)
        self.overlay = tk.Toplevel(master)
        self.overlay.overrideredirect(True)
        self.overlay.attributes("-alpha", 0.28, "-topmost", True)
        self.overlay.geometry(f"{width}x{height}+{left}+{top}")
        self.canvas = tk.Canvas(
            self.overlay, bg="#0B0618", highlightthickness=0, cursor="crosshair",
        )
        self.canvas.pack(fill="both", expand=True)
        self.canvas.create_text(
            width // 2, 30, text=master.t("capture.region_hint"),
            fill="#F6F0FF", font=("Segoe UI", 15, "bold"),
        )
        self.canvas.bind("<ButtonPress-1>", self._press)
        self.canvas.bind("<B1-Motion>", self._drag)
        self.canvas.bind("<ButtonRelease-1>", self._release)
        self.canvas.bind("<Button-3>", self._escape)
        self.canvas.bind("<Escape>", self._escape)
        self.overlay.bind("<Escape>", self._escape)
        self.canvas.focus_force()

    def _press(self, event) -> str:
        self._start = (int(event.x), int(event.y))
        if self._rectangle is not None:
            self.canvas.delete(self._rectangle)
        self._rectangle = self.canvas.create_rectangle(
            event.x, event.y, event.x, event.y,
            outline="#A78BFA", width=3, dash=(7, 4),
        )
        return "break"

    def _drag(self, event) -> str:
        if self._start is not None and self._rectangle is not None:
            self.canvas.coords(self._rectangle, self._start[0], self._start[1], event.x, event.y)
        return "break"

    def _release(self, event) -> str:
        if self._start is None or self._closed:
            return "break"
        start_x, start_y = self._start
        self._start = None
        left, right = sorted((start_x, int(event.x)))
        top, bottom = sorted((start_y, int(event.y)))
        if right - left >= 8 and bottom - top >= 8:
            origin_x = int(self.overlay.winfo_rootx())
            origin_y = int(self.overlay.winfo_rooty())
            self.on_region(origin_x + left, origin_y + top, right - left, bottom - top)
            self.close()
        return "break"

    def _escape(self, _event=None) -> str:
        if not self._closed:
            self.on_cancel()
            self.close()
        return "break"

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        try:
            self.overlay.destroy()
        except tk.TclError:
            pass
