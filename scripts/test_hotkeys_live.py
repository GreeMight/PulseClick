"""Verify F8/Esc cancellation through the real dedicated Win32 hook thread."""
import os
from pathlib import Path
import sys
import threading
import time

import customtkinter as ctk

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pulseclick.models import Action, Settings
from pulseclick.native import (
    INPUT, INPUTUNION, KEYBDINPUT, InputController, KEYEVENTF_KEYUP,
    VK_ESCAPE, VK_F8, enable_dpi_awareness,
)
from pulseclick.ui import PulseClickApp

os.environ["PULSECLICK_PROFILE_PATH"] = str(ROOT / "build" / "hotkeys-live-profile.json")
enable_dpi_awareness()
ctk.set_window_scaling(1.0)
ctk.set_widget_scaling(1.0)


class FakeController:
    def __init__(self):
        self.first_action = threading.Event()
        self.completed = 0

    def get_cursor_position(self):
        return 0, 0

    def set_cursor_position(self, x, y):
        pass

    def click(self, x, y, button, hold_ms, wait):
        self.completed += 1
        self.first_action.set()
        wait(hold_ms)

    def press_key(self, key_code, hold_ms, wait):
        self.completed += 1
        self.first_action.set()
        wait(hold_ms)


def external_key(code):
    """Untagged input: equivalent to another device/tool, not PulseClick itself."""
    down = INPUT(type=1, union=INPUTUNION(ki=KEYBDINPUT(code, 0, 0, 0, 0)))
    up = INPUT(type=1, union=INPUTUNION(ki=KEYBDINPUT(code, 0, KEYEVENTF_KEYUP, 0, 0)))
    InputController._send([down])
    time.sleep(0.04)
    InputController._send([up])


app = PulseClickApp()
fake = FakeController()
app.engine.controller = fake
app.actions = [Action(x=10, y=10)]
app.settings.infinite = True
app.settings.start_delay_ms = 0
app.settings.minimize_on_start = False
app.settings.restore_cursor = False
app.settings.interval_ms = 0
app.engine.on_status = lambda text: None
app.engine.on_progress = lambda *args: None
app.engine.on_finished = lambda *args: print("FINISHED", args, flush=True)
original_hotkey = app.hooks.on_hotkey
def traced_hotkey(key):
    print("HOOK", key, threading.current_thread().name, flush=True)
    return original_hotkey(key)
app.hooks.on_hotkey = traced_hotkey


def pump(seconds=0.2):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        app.update()
        time.sleep(0.005)


def start_and_wait():
    assert app.engine.start(app.actions, app.settings), (app.engine.is_running, app.actions, app.settings)
    pump(0.15)
    assert fake.first_action.wait(1), (fake.completed, app.engine.is_running, app.settings)
    fake.first_action.clear()
    assert app.engine.is_running
    pump(0.05)


def wait_stopped():
    deadline = time.monotonic() + 2
    while app.engine.is_running and time.monotonic() < deadline:
        app.update()
        time.sleep(0.005)
    assert not app.engine.is_running, "Hotkey did not stop the engine"
    pump(0.1)


try:
    app.geometry("1200x820+80+40")
    pump(0.4)

    start_and_wait()
    external_key(VK_F8)
    wait_stopped()
    print("External F8 stops an infinite scenario: OK")

    start_and_wait()
    external_key(VK_ESCAPE)
    wait_stopped()
    print("External Esc stops an infinite scenario: OK")
    print("KEY STATE BEFORE BLOCK", app.hooks._physical_keys, app.hooks._handled_keys, flush=True)

    start_and_wait()
    sender = threading.Thread(target=lambda: (time.sleep(0.15), external_key(VK_ESCAPE)))
    sender.start()
    # Deliberately block Tk. The dedicated hotkey thread must still cancel the
    # worker before the UI processes another callback.
    time.sleep(0.6)
    sender.join()
    print("BLOCKED STATE", app.engine.is_running, app.engine._stop_event.is_set(), flush=True)
    assert not app.engine.is_running, "Stop depended on the blocked UI thread"
    pump(0.1)
    print("Esc stops the worker while the UI thread is blocked: OK")

    start_and_wait()
    tagged = InputController()
    tagged.press_key(VK_F8, 30, lambda ms: time.sleep(ms / 1000))
    pump(0.25)
    assert app.engine.is_running, "PulseClick's own tagged input triggered a command"
    app.engine.request_stop()
    wait_stopped()
    print("PulseClick's own input remains isolated from hotkeys: OK")

    for index in range(12):
        start_and_wait()
        print("CYCLE", index, "BEFORE", app.hooks._physical_keys, app.hooks._handled_keys, flush=True)
        external_key(VK_F8)
        try:
            wait_stopped()
        except AssertionError:
            print("CYCLE FAILURE", index, app.hooks._physical_keys, app.hooks._handled_keys,
                  app.engine.is_running, app.engine._stop_event.is_set(), flush=True)
            raise
        print("CYCLE", index, "AFTER", app.hooks._physical_keys, app.hooks._handled_keys, flush=True)
    print("Repeated F8 start/stop stress test: OK")
finally:
    app._on_close()
