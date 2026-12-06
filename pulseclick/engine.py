"""Single-worker automation engine: clicks and keys can never overlap."""
from __future__ import annotations

import threading
from dataclasses import replace
from typing import Callable

from .models import Action, BattleConfig, FishingTarget, Settings
from .native import InputController


def _snapshot_action(action: Action) -> Action:
    """Detach mutable key lists from edits made while a scenario is running."""
    return replace(action, key_codes=list(action.key_codes), key_names=list(action.key_names))


def _snapshot_actions(actions: list[Action]) -> list[Action]:
    return [_snapshot_action(action) for action in actions if action.enabled]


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
        self.on_battle_progress: Callable[[int, int], None] = lambda *args: None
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
        enabled_actions = _snapshot_actions(actions)
        if not enabled_actions:
            return False
        return self._start_worker(self._run, enabled_actions, settings)

    def start_fishing(self, targets: list[FishingTarget], settings: Settings) -> bool:
        enabled_targets: list[FishingTarget] = []
        group_counts: dict[str, int] = {}
        for target in targets:
            if not target.enabled or not target.group_enabled:
                continue
            count = group_counts.get(target.group_id, 0)
            if target.group_id not in group_counts and len(group_counts) >= 5:
                continue
            if count >= 5:
                continue
            group_counts[target.group_id] = count + 1
            enabled_targets.append(replace(target))
        if not enabled_targets:
            return False
        return self._start_worker(self._run_fishing, enabled_targets, settings)

    def start_battle(
        self,
        actions: list[Action],
        config: BattleConfig,
        settings: Settings,
    ) -> bool:
        enabled_actions = _snapshot_actions(actions)
        if not enabled_actions or not config.is_ready:
            return False
        return self._start_worker(
            self._run_battle, (enabled_actions, replace(config)), settings,
        )

    def _start_worker(self, target: Callable, items, settings: Settings) -> bool:
        with self._state_lock:
            if self._running:
                return False
            self._running = True
            self._stop_event.clear()
            worker = threading.Thread(
                target=target,
                args=(items, replace(settings)),
                name="PulseClickWorker",
                daemon=True,
            )
            self._worker = worker
            try:
                worker.start()
            except Exception:
                self._worker = None
                self._running = False
                self._stop_event.set()
                raise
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
        try:
            self._dispatch(lambda: callback(*args))
        except Exception:
            # A closing UI queue must not strand the worker or skip native cleanup.
            pass

    def _wait(self, milliseconds: int) -> bool:
        """Return True when cancellation was requested."""
        if milliseconds <= 0:
            return self._stop_event.is_set()
        return self._stop_event.wait(milliseconds / 1000.0)

    def _countdown(self, settings: Settings) -> bool:
        remaining = settings.start_delay_ms
        while remaining > 0 and not self._stop_event.is_set():
            self._emit(self.on_status, self.translate(
                "engine.countdown", seconds=f"{remaining / 1000:.1f}",
                key=settings.stop_hotkey_name,
            ))
            step = min(100, remaining)
            if self._wait(step):
                break
            remaining -= step
        return self._stop_event.is_set()

    def _execute_action(self, action: Action) -> None:
        if action.kind in {"click", "pointer"}:
            if action.kind == "pointer":
                x, y = self.controller.get_cursor_position()
            else:
                x, y = action.x, action.y
            self.controller.click(x, y, action.button, action.hold_ms, self._wait)
            return
        codes = action.key_sequence
        if len(codes) == 1:
            self.controller.press_key(codes[0], action.hold_ms, self._wait)
        else:
            self.controller.press_keys(
                codes, action.key_mode, action.hold_ms, action.key_gap_ms, self._wait,
            )

    def _finish_run(
        self,
        settings: Settings,
        original_position: tuple[int, int] | None,
        completed: int,
        stopped: bool,
        error: str | None,
    ) -> None:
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
            self._countdown(settings)

            while not self._stop_event.is_set() and (settings.infinite or cycle < settings.cycles):
                cycle += 1
                for action in actions:
                    if self._stop_event.is_set():
                        break
                    for repeat_index in range(action.repeats):
                        if self._stop_event.is_set():
                            break
                        self._emit(self.on_status, self.translate("engine.running", name=action.display_name, cycle=cycle))
                        self._execute_action(action)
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
            self._finish_run(settings, original_position, completed, stopped, error)

    @staticmethod
    def _fishing_movement_keys(
        settings: Settings, target_x: int, view_width: int,
    ) -> list[int]:
        """Choose one short forward/steering pulse from the target position."""
        reserved = {settings.capture_hotkey, settings.start_hotkey, settings.stop_hotkey}

        def safe_key(code, default: int) -> int:
            try:
                code = int(code)
            except (TypeError, ValueError):
                code = default
            if not 1 <= code <= 254 or code in reserved:
                code = default
            if code in reserved:
                code = next(candidate for candidate in (87, 65, 68, 69) if candidate not in reserved)
            return code

        forward = safe_key(settings.fishing_move_forward_key, 87)
        codes = [forward]
        if settings.fishing_move_steer:
            width = max(1, int(view_width))
            center = width / 2
            tolerance = width * max(0, min(45, settings.fishing_move_deadzone)) / 100
            if target_x < center - tolerance:
                codes.append(safe_key(settings.fishing_move_left_key, 65))
            elif target_x > center + tolerance:
                codes.append(safe_key(settings.fishing_move_right_key, 68))
        return list(dict.fromkeys(codes))

    def _perform_fishing_action(self, x: int, y: int, settings: Settings) -> None:
        mode = settings.fishing_interaction_mode
        if mode in {"key", "key_click"}:
            self.controller.press_key(
                settings.fishing_interact_key, settings.fishing_hold_ms, self._wait,
            )
        if mode in {"click", "key_click"}:
            self.controller.click(x, y, "left", settings.fishing_hold_ms, self._wait)

    def _run_fishing(self, targets: list[FishingTarget], settings: Settings) -> None:
        import time
        from .fishing import ImageMatcher, capture_virtual_screen

        completed = 0
        stopped = False
        error: str | None = None
        original_position: tuple[int, int] | None = None
        cycle = 0
        last_clicks: dict[str, float] = {}
        pending_match = None
        pending_identity: str | None = None
        pending_hits = 0
        approach_identity: str | None = None
        approach_elapsed_ms = 0
        target_groups = {target.id: target.group_id for target in targets}

        try:
            self._notify_activity(True)
            if settings.restore_cursor:
                original_position = self.controller.get_cursor_position()
            self._countdown(settings)

            matcher = ImageMatcher(targets)
            # Keep the original one-argument constructor/find contract so older
            # integrations and test doubles remain valid.
            matcher.brightness_tolerance = settings.fishing_brightness
            matcher.orb_enabled = settings.fishing_orb
            while not self._stop_event.is_set():
                cycle += 1
                screenshot, origin = capture_virtual_screen()
                view, view_origin = screenshot, origin
                if settings.fishing_region_width >= 8 and settings.fishing_region_height >= 8:
                    left = max(origin[0], settings.fishing_region_x)
                    top = max(origin[1], settings.fishing_region_y)
                    right = min(
                        origin[0] + screenshot.width,
                        settings.fishing_region_x + settings.fishing_region_width,
                    )
                    bottom = min(
                        origin[1] + screenshot.height,
                        settings.fishing_region_y + settings.fishing_region_height,
                    )
                    if right - left < 8 or bottom - top < 8:
                        view = None
                    else:
                        view = screenshot.crop((
                            left - origin[0], top - origin[1],
                            right - origin[0], bottom - origin[1],
                        ))
                        view_origin = (left, top)
                if view is None:
                    match = None
                    self._emit(self.on_status, self.translate("fishing.region_empty"))
                else:
                    match = matcher.find(
                        view, settings.fishing_confidence,
                        should_stop=self._stop_event.is_set,
                    )
                if match is None:
                    pending_match = None
                    pending_identity = None
                    pending_hits = 0
                    approach_identity = None
                    approach_elapsed_ms = 0
                    if view is not None:
                        self._emit(self.on_status, self.translate("fishing.searching"))
                else:
                    identity = match.group_id or target_groups.get(match.target_id, match.target_id)
                    required = max(1, min(5, settings.fishing_confirmations))
                    stable = pending_match is not None and pending_identity == identity
                    if stable:
                        previous_x, previous_y = pending_match.center
                        current_x, current_y = match.center
                        distance = ((current_x - previous_x) ** 2 + (current_y - previous_y) ** 2) ** 0.5
                        size_change = max(
                            abs(match.width - pending_match.width) / max(1, pending_match.width),
                            abs(match.height - pending_match.height) / max(1, pending_match.height),
                        )
                        left = max(match.x, pending_match.x)
                        top = max(match.y, pending_match.y)
                        right = min(match.x + match.width, pending_match.x + pending_match.width)
                        bottom = min(match.y + match.height, pending_match.y + pending_match.height)
                        intersection = max(0, right - left) * max(0, bottom - top)
                        union = (
                            match.width * match.height
                            + pending_match.width * pending_match.height - intersection
                        )
                        iou = intersection / max(1, union)
                        scale_change = abs(match.scale - pending_match.scale) / max(0.01, pending_match.scale)
                        confidence_change = abs(match.confidence - pending_match.confidence)
                        stable = (
                            (iou >= 0.55 or (
                                distance <= max(5.0, min(match.width, match.height) * 0.18)
                                and size_change <= 0.18
                            ))
                            and scale_change <= 0.18 and confidence_change <= 0.15
                        )
                    pending_hits = pending_hits + 1 if stable else 1
                    pending_match = match
                    pending_identity = identity
                    if pending_hits < required:
                        self._emit(self.on_status, self.translate(
                            "fishing.confirming", name=match.name,
                            current=pending_hits, required=required,
                        ))
                    else:
                        match_x, match_y = match.center
                        x, y = view_origin[0] + match_x, view_origin[1] + match_y
                        self._emit(self.on_status, self.translate(
                            "fishing.found", name=match.name,
                            confidence=round(match.confidence * 100),
                        ))
                        now = time.monotonic()
                        last_click = last_clicks.get(identity, float("-inf"))
                        if (now - last_click) * 1000 < settings.fishing_cooldown_ms:
                            approach_identity = None
                            approach_elapsed_ms = 0
                        else:
                            if approach_identity != identity:
                                approach_identity = identity
                                approach_elapsed_ms = 0
                            duration = settings.fishing_move_duration_ms
                            if settings.fishing_move_enabled and approach_elapsed_ms < duration:
                                pulse = min(settings.fishing_move_pulse_ms, duration - approach_elapsed_ms)
                                keys = self._fishing_movement_keys(settings, match_x, view.width)
                                self.controller.press_keys(keys, "combo", pulse, 0, self._wait)
                                approach_elapsed_ms += pulse
                                self._emit(self.on_status, self.translate(
                                    "fishing.moving", name=match.name,
                                    seconds=f"{max(0, duration - approach_elapsed_ms) / 1000:.1f}",
                                ))
                                # Reacquire after every pulse. A disappeared target or
                                # Esc/F8 prevents both the next pulse and interaction.
                                if self._wait(settings.fishing_scan_ms):
                                    break
                                continue
                            self._perform_fishing_action(x, y, settings)
                            last_clicks[identity] = time.monotonic()
                            completed += 1
                            pending_match = None
                            pending_identity = None
                            pending_hits = 0
                            approach_identity = None
                            approach_elapsed_ms = 0
                            self._emit(self.on_progress, completed, None, cycle, match.name)
                if self._wait(settings.fishing_scan_ms):
                    break
            stopped = self._stop_event.is_set()
        except Exception as exc:
            error = str(exc) or exc.__class__.__name__
        finally:
            self._finish_run(settings, original_position, completed, stopped, error)

    def _run_battle(
        self,
        items: tuple[list[Action], BattleConfig],
        settings: Settings,
    ) -> None:
        from .battle import BattleState, ScreenBattleMonitor

        actions, config = items
        completed = 0
        stopped = False
        error: str | None = None
        original_position: tuple[int, int] | None = None
        action_index = 0
        repeat_index = 0
        cycle = 1

        try:
            self._notify_activity(True)
            if settings.restore_cursor:
                original_position = self.controller.get_cursor_position()
            self._countdown(settings)
            state = BattleState(config)
            monitor = ScreenBattleMonitor(config)
            self._emit(self.on_battle_progress, 0, completed)

            while not self._stop_event.is_set():
                observation = monitor.scan(
                    need_auto=state.in_battle and not state.auto_clicked,
                    should_stop=self._stop_event.is_set,
                )
                if self._stop_event.is_set():
                    break
                decision = state.observe(observation.indicator_found, observation.auto_center)

                if decision.entered:
                    self._emit(self.on_status, self.translate("battle.detected"))
                    if self._wait(config.battle_start_delay_ms):
                        break
                    continue

                if decision.auto_center is not None:
                    x, y = decision.auto_center
                    self._emit(self.on_status, self.translate("battle.enabling_auto"))
                    self.controller.click(x, y, "left", 50, self._wait)
                    completed += 1
                    self._emit(self.on_progress, completed, None, cycle, self.translate("battle.auto_name"))
                    self._emit(self.on_battle_progress, state.battles_completed, completed)
                    if self._wait(config.scan_ms):
                        break
                    continue

                if decision.exited:
                    self._emit(self.on_status, self.translate(
                        "battle.finished", count=state.battles_completed,
                    ))
                    self._emit(self.on_battle_progress, state.battles_completed, completed)
                    if self._wait(config.post_battle_delay_ms):
                        break
                    continue

                if decision.in_battle:
                    self._emit(self.on_status, self.translate(
                        "battle.waiting_auto" if not state.auto_clicked else "battle.in_progress",
                    ))
                    if self._wait(config.scan_ms):
                        break
                    continue

                # Exactly one recorded repetition runs between screen checks.
                # Once combat appears, no queued movement can leak into its UI.
                action = actions[action_index]
                self._emit(self.on_status, self.translate(
                    "battle.exploring", name=action.display_name, cycle=cycle,
                ))
                self._execute_action(action)
                completed += 1
                self._emit(self.on_progress, completed, None, cycle, action.display_name)
                self._emit(self.on_battle_progress, state.battles_completed, completed)

                more_repeats = repeat_index + 1 < action.repeats
                if more_repeats:
                    repeat_index += 1
                    delay = action.repeat_delay_ms if action.kind == "key" else settings.interval_ms
                else:
                    repeat_index = 0
                    action_index += 1
                    if action_index >= len(actions):
                        action_index = 0
                        cycle += 1
                    delay = settings.interval_ms
                if self._wait(max(delay, config.scan_ms)):
                    break

            stopped = self._stop_event.is_set()
        except Exception as exc:
            error = str(exc) or exc.__class__.__name__
        finally:
            self._finish_run(settings, original_position, completed, stopped, error)
