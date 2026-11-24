"""Win32 input and a dedicated, UI-independent global hotkey listener."""
from __future__ import annotations

import ctypes
from ctypes import wintypes
import threading
from typing import Callable


user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

ULONG_PTR = ctypes.c_size_t
LRESULT = ctypes.c_longlong if ctypes.sizeof(ctypes.c_void_p) == 8 else ctypes.c_long
HOOKPROC = ctypes.WINFUNCTYPE(LRESULT, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)

WH_KEYBOARD_LL = 13
WM_KEYDOWN = 0x0100
WM_KEYUP = 0x0101
WM_SYSKEYDOWN = 0x0104
WM_SYSKEYUP = 0x0105
WM_QUIT = 0x0012
LLKHF_INJECTED = 0x00000010

MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004
MOUSEEVENTF_RIGHTDOWN = 0x0008
MOUSEEVENTF_RIGHTUP = 0x0010
MOUSEEVENTF_MIDDLEDOWN = 0x0020
MOUSEEVENTF_MIDDLEUP = 0x0040
KEYEVENTF_EXTENDEDKEY = 0x0001
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_SCANCODE = 0x0004
MAPVK_VK_TO_VSC_EX = 4

VK_F6 = 0x75
VK_F8 = 0x77
VK_ESCAPE = 0x1B
# Only input produced by this application carries this tag. External tools and
# accessibility software can still use the emergency hotkeys.
PULSECLICK_INPUT_TAG = 0x504C434B


class POINT(ctypes.Structure):
    _fields_ = [("x", wintypes.LONG), ("y", wintypes.LONG)]


class KBDLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [
        ("vkCode", wintypes.DWORD),
        ("scanCode", wintypes.DWORD),
        ("flags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", wintypes.LONG), ("dy", wintypes.LONG),
        ("mouseData", wintypes.DWORD), ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD), ("dwExtraInfo", ULONG_PTR),
    ]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", wintypes.WORD), ("wScan", wintypes.WORD),
        ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [("uMsg", wintypes.DWORD), ("wParamL", wintypes.WORD), ("wParamH", wintypes.WORD)]


class INPUTUNION(ctypes.Union):
    _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT), ("hi", HARDWAREINPUT)]


class INPUT(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("union", INPUTUNION)]


class MSG(ctypes.Structure):
    _fields_ = [
        ("hwnd", wintypes.HWND), ("message", wintypes.UINT),
        ("wParam", wintypes.WPARAM), ("lParam", wintypes.LPARAM),
        ("time", wintypes.DWORD), ("pt", POINT),
    ]


user32.SetWindowsHookExW.argtypes = [ctypes.c_int, HOOKPROC, wintypes.HINSTANCE, wintypes.DWORD]
user32.SetWindowsHookExW.restype = wintypes.HHOOK
user32.UnhookWindowsHookEx.argtypes = [wintypes.HHOOK]
user32.UnhookWindowsHookEx.restype = wintypes.BOOL
user32.CallNextHookEx.argtypes = [wintypes.HHOOK, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM]
user32.CallNextHookEx.restype = LRESULT
user32.GetCursorPos.argtypes = [ctypes.POINTER(POINT)]
user32.GetCursorPos.restype = wintypes.BOOL
user32.GetAsyncKeyState.argtypes = [ctypes.c_int]
user32.GetAsyncKeyState.restype = wintypes.SHORT
user32.SetCursorPos.argtypes = [ctypes.c_int, ctypes.c_int]
user32.SetCursorPos.restype = wintypes.BOOL
user32.SendInput.argtypes = [wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int]
user32.SendInput.restype = wintypes.UINT
user32.MapVirtualKeyW.argtypes = [wintypes.UINT, wintypes.UINT]
user32.MapVirtualKeyW.restype = wintypes.UINT
user32.GetMessageW.argtypes = [ctypes.POINTER(MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT]
user32.GetMessageW.restype = wintypes.INT
user32.TranslateMessage.argtypes = [ctypes.POINTER(MSG)]
user32.TranslateMessage.restype = wintypes.BOOL
user32.DispatchMessageW.argtypes = [ctypes.POINTER(MSG)]
user32.DispatchMessageW.restype = LRESULT
user32.PostThreadMessageW.argtypes = [wintypes.DWORD, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
user32.PostThreadMessageW.restype = wintypes.BOOL
kernel32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
kernel32.GetModuleHandleW.restype = wintypes.HMODULE
kernel32.GetCurrentThreadId.argtypes = []
kernel32.GetCurrentThreadId.restype = wintypes.DWORD
user32.LoadCursorW.argtypes = [wintypes.HINSTANCE, ctypes.c_void_p]
user32.LoadCursorW.restype = ctypes.c_void_p
user32.LoadCursorFromFileW.argtypes = [wintypes.LPCWSTR]
user32.LoadCursorFromFileW.restype = ctypes.c_void_p
user32.CopyIcon.argtypes = [ctypes.c_void_p]
user32.CopyIcon.restype = ctypes.c_void_p
user32.SetSystemCursor.argtypes = [ctypes.c_void_p, wintypes.DWORD]
user32.SetSystemCursor.restype = wintypes.BOOL
user32.DestroyCursor.argtypes = [ctypes.c_void_p]
user32.DestroyCursor.restype = wintypes.BOOL
user32.SetCursor.argtypes = [ctypes.c_void_p]
user32.SetCursor.restype = ctypes.c_void_p
user32.GetCursor.argtypes = []
user32.GetCursor.restype = ctypes.c_void_p
user32.SystemParametersInfoW.argtypes = [wintypes.UINT, wintypes.UINT, ctypes.c_void_p, wintypes.UINT]
user32.SystemParametersInfoW.restype = wintypes.BOOL


def enable_dpi_awareness() -> None:
    """Use physical screen pixels, including multi-monitor negative coordinates."""
    try:
        user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
    except (AttributeError, OSError):
        try:
            user32.SetProcessDPIAware()
        except (AttributeError, OSError):
            pass


class InputController:
    """Synchronous input sender; one instance is used by the single worker."""

    def get_cursor_position(self) -> tuple[int, int]:
        point = POINT()
        if not user32.GetCursorPos(ctypes.byref(point)):
            raise ctypes.WinError(ctypes.get_last_error())
        return point.x, point.y

    def set_cursor_position(self, x: int, y: int) -> None:
        if not user32.SetCursorPos(int(x), int(y)):
            raise ctypes.WinError(ctypes.get_last_error())

    @staticmethod
    def _send(inputs: list[INPUT]) -> None:
        if not inputs:
            return
        array = (INPUT * len(inputs))(*inputs)
        sent = user32.SendInput(len(inputs), array, ctypes.sizeof(INPUT))
        if sent != len(inputs):
            raise ctypes.WinError(ctypes.get_last_error())

    @staticmethod
    def _mouse_input(flags: int) -> INPUT:
        return INPUT(type=0, union=INPUTUNION(mi=MOUSEINPUT(0, 0, 0, flags, 0, PULSECLICK_INPUT_TAG)))

    @staticmethod
    def _key_input(key_code: int, flags: int = 0) -> INPUT:
        # DirectInput games commonly ignore virtual-key-only SendInput events.
        # A real scan code makes WASD and modifiers visible to those games.
        mapped = int(user32.MapVirtualKeyW(int(key_code), MAPVK_VK_TO_VSC_EX))
        scan_code = mapped & 0xFF
        if scan_code:
            extended_codes = {
                0x21, 0x22, 0x23, 0x24, 0x25, 0x26, 0x27, 0x28,
                0x2D, 0x2E, 0x5B, 0x5C, 0x5D, 0x6F, 0xA3, 0xA5,
            }
            if mapped & 0xFF00 or int(key_code) in extended_codes:
                flags |= KEYEVENTF_EXTENDEDKEY
            return INPUT(type=1, union=INPUTUNION(
                ki=KEYBDINPUT(key_code, scan_code, flags | KEYEVENTF_SCANCODE, 0, PULSECLICK_INPUT_TAG),
            ))
        return INPUT(type=1, union=INPUTUNION(
            ki=KEYBDINPUT(key_code, 0, flags, 0, PULSECLICK_INPUT_TAG),
        ))

    def click(self, x: int, y: int, button: str, hold_ms: int, wait: Callable[[int], bool]) -> None:
        self.set_cursor_position(x, y)
        down_flags, up_flags = {
            "left": (MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP),
            "right": (MOUSEEVENTF_RIGHTDOWN, MOUSEEVENTF_RIGHTUP),
            "middle": (MOUSEEVENTF_MIDDLEDOWN, MOUSEEVENTF_MIDDLEUP),
        }[button]
        self._send([self._mouse_input(down_flags)])
        try:
            wait(hold_ms)
        finally:
            self._send([self._mouse_input(up_flags)])

    def press_key(self, key_code: int, hold_ms: int, wait: Callable[[int], bool]) -> None:
        self._send([self._key_input(key_code)])
        try:
            wait(hold_ms)
        finally:
            self._send([self._key_input(key_code, KEYEVENTF_KEYUP)])

    def press_keys(
        self,
        key_codes: list[int],
        mode: str,
        hold_ms: int,
        gap_ms: int,
        wait: Callable[[int], bool],
    ) -> None:
        """Press a simultaneous chord or a timed sequence without stuck keys."""
        codes = list(dict.fromkeys(int(code) for code in key_codes if 1 <= int(code) <= 254))
        if not codes:
            return
        if len(codes) == 1:
            self.press_key(codes[0], hold_ms, wait)
            return
        if mode == "combo":
            self._send([self._key_input(code) for code in codes])
            try:
                wait(hold_ms)
            finally:
                self._send([self._key_input(code, KEYEVENTF_KEYUP) for code in reversed(codes)])
            return
        for index, code in enumerate(codes):
            self.press_key(code, hold_ms, wait)
            if wait(0):
                break
            if index + 1 < len(codes) and wait(gap_ms):
                break


class GlobalHotkeyHook:
    """Keyboard hook with its own native message loop, independent of Tk."""

    def __init__(self, on_hotkey: Callable[[int], bool]) -> None:
        self.on_hotkey = on_hotkey
        self._keyboard_hook: int | None = None
        self._keyboard_callback = HOOKPROC(self._keyboard_proc)
        self._physical_keys: set[int] = set()
        self._handled_keys: set[int] = set()
        self._thread: threading.Thread | None = None
        self._thread_id: int | None = None
        self._ready = threading.Event()
        self._start_error: int | None = None

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._ready.clear()
        self._start_error = None
        self._thread = threading.Thread(target=self._message_loop, name="PulseClickHotkeys", daemon=True)
        self._thread.start()
        if not self._ready.wait(4):
            raise OSError("Не удалось запустить слушатель горячих клавиш.")
        if self._start_error:
            raise ctypes.WinError(self._start_error)

    def _message_loop(self) -> None:
        self._thread_id = int(kernel32.GetCurrentThreadId())
        module = kernel32.GetModuleHandleW(None)
        self._keyboard_hook = user32.SetWindowsHookExW(
            WH_KEYBOARD_LL, self._keyboard_callback, module, 0,
        )
        if not self._keyboard_hook:
            self._start_error = ctypes.get_last_error()
        self._ready.set()
        if self._keyboard_hook:
            message = MSG()
            while True:
                result = user32.GetMessageW(ctypes.byref(message), None, 0, 0)
                if result <= 0:
                    break
                user32.TranslateMessage(ctypes.byref(message))
                user32.DispatchMessageW(ctypes.byref(message))
        if self._keyboard_hook:
            user32.UnhookWindowsHookEx(self._keyboard_hook)
            self._keyboard_hook = None
        self._physical_keys.clear()
        self._handled_keys.clear()

    def _keyboard_proc(self, code: int, message: int, data: int) -> int:
        if code >= 0 and message in {WM_KEYDOWN, WM_SYSKEYDOWN, WM_KEYUP, WM_SYSKEYUP}:
            info = ctypes.cast(data, ctypes.POINTER(KBDLLHOOKSTRUCT)).contents
            key = int(info.vkCode)
            own_input = int(info.dwExtraInfo) == PULSECLICK_INPUT_TAG
            if own_input:
                return user32.CallNextHookEx(self._keyboard_hook, code, message, data)
            if message in {WM_KEYUP, WM_SYSKEYUP}:
                self._physical_keys.discard(key)
                self._handled_keys.discard(key)
            else:
                if key in self._physical_keys:
                    if key in self._handled_keys:
                        return 1
                    return user32.CallNextHookEx(self._keyboard_hook, code, message, data)
                self._physical_keys.add(key)
                try:
                    handled = self.on_hotkey(key)
                except Exception:
                    handled = False
                if handled:
                    self._handled_keys.add(key)
                    return 1
        return user32.CallNextHookEx(self._keyboard_hook, code, message, data)

    def close(self) -> None:
        if self._thread_id:
            user32.PostThreadMessageW(self._thread_id, WM_QUIT, 0, 0)
        if self._thread and self._thread is not threading.current_thread():
            self._thread.join(2)
        if self._keyboard_hook:
            user32.UnhookWindowsHookEx(self._keyboard_hook)
            self._keyboard_hook = None
        self._physical_keys.clear()
        self._handled_keys.clear()
