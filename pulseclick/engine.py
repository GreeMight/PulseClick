"""Single-worker automation engine: clicks and keys can never overlap."""
from __future__ import annotations

import threading
from dataclasses import replace
from typing import Callable

from .models import Action, FishingTarget, Settings
from .native import InputController


class AutomationEngine:
    def __init__(
        self,
        controller: InputController | None = None,
        dispatcher: Callable[[Callable[[], None]], None] | None = None,
    ) -> None:
        self.controller = controller or InputController()
        self._dispatch = dispatcher or (lambda callback: callback())
        from .i18n import translate
        self.translate = lambda name, /, **values: translate("ru", name, **values)
        self._stop_event = threading.Event()
        self._state_lock = threading.Lock()
        self._running = False
        self._worker: threading.Thread | None = None

        self.on_status: Callable[[str], None] = lambda text: None
        self.on_progress: Callable[[int, int | None, int, str], None] = lambda *args: None
        self.on_finished: Callable[[int, bool, str | None], None] = lambda *args: None
        # Native activity hook: used for temporary cursor appearance. It runs
        # on the worker, never through Tk, so restoration survives a frozen UI.
        self.on_activity: Callable[[bool], None] = lambda active: None

    def _notify_activity(self, active: bool) -> None:
        try:
            self.on_activity(active)
        except Exception:
            pass

    @property
    def is_running(self) -> bool:
        with self._state_lock:
            return self._running

    def start(self, actions: list[Action], settings: Settings) -> bool:
        enabled_actions = [replace(action) for action in actions if action.enabled]
        if not enabled_actions:
            return False
        return self._start_worker(self._run, enabled_actions, settings)

    def start_fishing(self, targets: list[FishingTarget], settings: Settings) -> bool:
        enabled_targets = [replace(target) for target in targets if target.enabled][:5]
        if not enabled_targets:
            return False
        return self._start_worker(self._run_fishing, enabled_targets, settings)

    def _start_worker(self, target: Callable, items: list, settings: Settings) -> bool:
        with self._state_lock:
            if self._running:
                return False
            self._running = True
            self._stop_event.clear()
            self._worker = threading.Thread(
                target=target,
                args=(items, replace(settings)),
                name="PulseClickWorker",
                daemon=True,
            )
            self._worker.start()
        return True

    def request_stop(self) -> None:
        """Set the cancellation flag without touching Tk or any UI callback."""
        self._stop_event.set()

    def stop(self) -> None:
        self.request_stop()
        if self.is_running:
            self._emit(self.on_status, self.translate("engine.stopping"))

    def wait(self, timeout: float | None = None) -> None:
        worker = self._worker
        if worker and worker is not threading.current_thread():
            worker.join(timeout)

    def _emit(self, callback: Callable, *args) -> None:
        self._dispatch(lambda: callback(*args))

    def _wait(self, milliseconds: int) -> bool:
        """Return True when cancellation was requested."""
        if milliseconds <= 0:
            return self._stop_event.is_set()
        return self._stop_event.wait(milliseconds / 1000.0)

    def _run(self, actions: list[Action], settings: Settings) -> None:
        completed = 0
        stopped = False
        error: str | None = None
        original_position: tuple[int, int] | None = None
        operations_per_cycle = sum(action.repeats for action in actions)
        total = None if settings.infinite else settings.cycles * operations_per_cycle
        cycle = 0

        try:
            self._notify_activity(True)
            if settings.restore_cursor:
                original_position = self.controller.get_cursor_position()

            remaining = settings.start_delay_ms
            while remaining > 0 and not self._stop_event.is_set():
                self._emit(self.on_status, self.translate("engine.countdown", seconds=f"{remaining / 1000:.1f}", key=settings.stop_hotkey_name))
                step = min(100, remaining)
                if self._wait(step):
                    break
                remaining -= step

            while not self._stop_event.is_set() and (settings.infinite or cycle < settings.cycles):
                cycle += 1
                for action in actions:
                    if self._stop_event.is_set():
                        break
                    for repeat_index in range(action.repeats):
                        if self._stop_event.is_set():
                            break
                        self._emit(self.on_status, self.translate("engine.running", name=action.display_name, cycle=cycle))
                        if action.kind in {"click", "pointer"}:
                            if action.kind == "pointer":
                                x, y = self.controller.get_cursor_position()
                            else:
                                x, y = action.x, action.y
                            self.controller.click(x, y, action.button, action.hold_ms, self._wait)
                        else:
                            codes = action.key_sequence
                            if len(codes) == 1:
                                self.controller.press_key(codes[0], action.hold_ms, self._wait)
                            else:
                                self.controller.press_keys(
                                    codes, action.key_mode, action.hold_ms, action.key_gap_ms, self._wait,
                                )
                        completed += 1
                        self._emit(self.on_progress, completed, total, cycle, action.display_name)
                        if (action.kind == "key" and repeat_index + 1 < action.repeats
                                and self._wait(action.repeat_delay_ms)):
                            break
                        if self._wait(settings.interval_ms):
                            break
                if not settings.infinite and cycle >= settings.cycles:
                    break

            stopped = self._stop_event.is_set()
        except Exception as exc:  # Native failures must return control to the UI.
            error = str(exc) or exc.__class__.__name__
        finally:
            self._notify_activity(False)
            if settings.restore_cursor and original_position is not None:
                try:
                    self.controller.set_cursor_position(*original_position)
                except Exception as exc:
                    if error is None:
                        error = f"Не удалось вернуть курсор: {exc}"
            with self._state_lock:
                self._running = False
            self._emit(self.on_finished, completed, stopped, error)


    def _run_fishing(self, targets: list[FishingTarget], settings: Settings) -> None:
        import time
        from .fishing import ImageMatcher, capture_virtual_screen

        completed = 0
        stopped = False
        error: str | None = None
        original_position: tuple[int, int] | None = None
        cycle = 0
        last_clicks: dict[str, float] = {}

        try:
            self._notify_activity(True)
            if settings.restore_cursor:
                original_position = self.controller.get_cursor_position()

            remaining = settings.start_delay_ms
            while remaining > 0 and not self._stop_event.is_set():
                self._emit(self.on_status, self.translate("engine.countdown", seconds=f"{remaining / 1000:.1f}", key=settings.stop_hotkey_name))
                step = min(100, remaining)
                if self._wait(step):
                    break
                remaining -= step

            matcher = ImageMatcher(targets)
            while not self._stop_event.is_set():
                cycle += 1
                screenshot, origin = capture_virtual_screen()
                match = matcher.find(
                    screenshot, settings.fishing_confidence,
                    should_stop=self._stop_event.is_set,
                )
                if match is None:
                    self._emit(self.on_status, self.translate("fishing.searching"))
                else:
                    match_x, match_y = match.center
                    x, y = origin[0] + match_x, origin[1] + match_y
                    self._emit(self.on_status, self.translate(
                        "fishing.found", name=match.name,
                        confidence=round(match.confidence * 100),
                    ))
                    now = time.monotonic()
                    last_click = last_clicks.get(match.target_id, float("-inf"))
                    if (now - last_click) * 1000 >= settings.fishing_cooldown_ms:
                        self.controller.click(x, y, "left", settings.fishing_hold_ms, self._wait)
                        last_clicks[match.target_id] = time.monotonic()
                        completed += 1
                        self._emit(self.on_progress, completed, None, cycle, match.name)
                if self._wait(settings.fishing_scan_ms):
                    break
            stopped = self._stop_event.is_set()
        except Exception as exc:
            error = str(exc) or exc.__class__.__name__
        finally:
            self._notify_activity(False)
            if settings.restore_cursor and original_position is not None:
                try:
                    self.controller.set_cursor_position(*original_position)
                except Exception as exc:
                    if error is None:
                        error = f"Не удалось вернуть курсор: {exc}"
            with self._state_lock:
                self._running = False
            self._emit(self.on_finished, completed, stopped, error)
