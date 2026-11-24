"""Click-through topmost visual cursor that follows the physical mouse."""
from __future__ import annotations

import ctypes
from ctypes import wintypes
import threading
import time

import customtkinter as ctk

from .cursor_service import cursor_visual
from .mini import TRANSPARENT_COLOR
from .native import POINT, user32


GWL_EXSTYLE = -20
WS_EX_TRANSPARENT = 0x00000020
WS_EX_LAYERED = 0x00080000
WS_EX_NOACTIVATE = 0x08000000
WS_EX_TOOLWINDOW = 0x00000080
SW_HIDE = 0
SW_SHOW = 5
HWND_TOPMOST = ctypes.c_void_p(-1)
SWP_NOSIZE = 0x0001
SWP_NOACTIVATE = 0x0010
SWP_SHOWWINDOW = 0x0040

user32.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
user32.GetWindowLongW.restype = ctypes.c_long
user32.SetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_long]
user32.SetWindowLongW.restype = ctypes.c_long
user32.SetWindowPos.argtypes = [
    wintypes.HWND, ctypes.c_void_p, ctypes.c_int, ctypes.c_int,
    ctypes.c_int, ctypes.c_int, wintypes.UINT,
]
user32.SetWindowPos.restype = wintypes.BOOL
user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
user32.ShowWindow.restype = wintypes.BOOL
user32.ShowWindowAsync.argtypes = [wintypes.HWND, ctypes.c_int]
user32.ShowWindowAsync.restype = wintypes.BOOL
user32.IsWindow.argtypes = [wintypes.HWND]
user32.IsWindow.restype = wintypes.BOOL
user32.GetParent.argtypes = [wintypes.HWND]
user32.GetParent.restype = wintypes.HWND


class CursorOverlay:
    """Tk is touched only on the main thread; positioning is native and independent."""

    def __init__(self, master) -> None:
        self.window = ctk.CTkToplevel(master)
        self.window.title("PulseClick Cursor Overlay")
        self.window.geometry("32x32-1000-1000")
        self.window.overrideredirect(True)
        self.window.attributes("-topmost", True)
        self.window.configure(fg_color=TRANSPARENT_COLOR)
        self.window.attributes("-transparentcolor", TRANSPARENT_COLOR)
        self.window.resizable(False, False)
        self.label = ctk.CTkLabel(
            self.window, text="", fg_color=TRANSPARENT_COLOR,
            bg_color=TRANSPARENT_COLOR, width=0, height=0,
        )
        self.label.pack(fill="both", expand=True)
        self.window.update_idletasks()
        child_hwnd = int(self.window.winfo_id())
        self.hwnd = int(user32.GetParent(child_hwnd) or child_hwnd)
        self._image = None
        self._hotspot = (0, 0)
        self._size = 32
        self._active = False
        self._closed = False
        self._wake = threading.Event()
        self._state_lock = threading.Lock()
        self.last_error = ""
        self._configure_native_window()
        # Keep Tk's window state mapped; native ShowWindow controls visibility.
        user32.ShowWindow(self.hwnd, SW_HIDE)
        self._thread = threading.Thread(target=self._follow_loop, name="PulseClickCursorOverlay", daemon=True)
        self._thread.start()

    def _configure_native_window(self) -> None:
        style = int(user32.GetWindowLongW(self.hwnd, GWL_EXSTYLE))
        required = WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW
        if style & required != required:
            user32.SetWindowLongW(self.hwnd, GWL_EXSTYLE, style | required)

    def apply(self, settings) -> bool:
        """Prepare a new image in advance; safe to call while the worker is active."""
        if self._closed:
            return False
        try:
            image, hotspot = cursor_visual(settings)
            width, height = image.size
            self._image = ctk.CTkImage(image, image, size=(width, height))
            self._hotspot = hotspot
            self._size = max(width, height)
            self.label.configure(image=self._image)
            self.window.geometry(f"{width}x{height}")
            self._configure_native_window()
            self.last_error = ""
            return True
        except Exception as exc:
            self.last_error = str(exc) or exc.__class__.__name__
            self.stop()
            return False

    def start(self) -> None:
        if self._closed or self._image is None:
            return
        with self._state_lock:
            self._active = True
        self._configure_native_window()
        self._wake.set()

    def stop(self) -> None:
        with self._state_lock:
            self._active = False
        self._wake.clear()
        # Unlike a Tk callback, this remains effective while the UI is blocked.
        if self.hwnd and user32.IsWindow(self.hwnd):
            user32.ShowWindowAsync(self.hwnd, SW_HIDE)

    def _follow_loop(self) -> None:
        while not self._closed:
            self._wake.wait(0.25)
            if self._closed:
                break
            if not self._active:
                continue
            point = POINT()
            if not user32.GetCursorPos(ctypes.byref(point)):
                time.sleep(0.008)
                continue
            with self._state_lock:
                active = self._active
                hotspot = self._hotspot
            if not active:
                continue
            user32.SetWindowPos(
                self.hwnd, HWND_TOPMOST,
                int(point.x) - hotspot[0], int(point.y) - hotspot[1],
                0, 0, SWP_NOSIZE | SWP_NOACTIVATE | SWP_SHOWWINDOW,
            )
            time.sleep(0.008)

    def close(self) -> None:
        if self._closed:
            return
        self.stop()
        self._closed = True
        self._wake.set()
        if self._thread is not threading.current_thread():
            self._thread.join(1)
        self.window.destroy()
