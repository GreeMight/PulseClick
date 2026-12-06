"""Data contracts for PulseClick profiles and automation settings."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Collection, Mapping
from uuid import uuid4

from .text_style import (
    DEFAULT_FONT_COLOR, DEFAULT_FONT_FAMILY, normalize_font_color, normalize_font_family,
)


RESERVED_KEY_CODES = {0x1B: "Esc", 0x75: "F6", 0x77: "F8"}
DEFAULT_CAPTURE_HOTKEY = 0x75
DEFAULT_START_HOTKEY = 0x77
DEFAULT_STOP_HOTKEY = 0x1B


def _int(value: Any, default: int, minimum: int, maximum: int) -> int:
    try:
        return max(minimum, min(maximum, int(value)))
    except (TypeError, ValueError):
        return default


def _bool(value: Any, default: bool) -> bool:
    return value if isinstance(value, bool) else default


def _fallback_key_name(code: int) -> str:
    if 48 <= code <= 57 or 65 <= code <= 90:
        return chr(code)
    if 0x70 <= code <= 0x87:
        return f"F{code - 0x6F}"
    return {
        8: "Backspace", 9: "Tab", 13: "Enter", 16: "Shift", 17: "Ctrl", 18: "Alt",
        27: "Esc", 32: "Space", 37: "←", 38: "↑", 39: "→", 40: "↓", 46: "Delete",
    }.get(code, f"VK {code}")


@dataclass
class Action:
    kind: str = "click"
    name: str = ""
    x: int = 0
    y: int = 0
    button: str = "left"
    key_code: int = 0
    key_name: str = ""
    key_codes: list[int] = field(default_factory=list)
    key_names: list[str] = field(default_factory=list)
    key_mode: str = "combo"
    key_gap_ms: int = 50
    repeat_delay_ms: int = 0
    repeats: int = 1
    hold_ms: int = 50
    enabled: bool = True
    id: str = field(default_factory=lambda: uuid4().hex)

    @property
    def key_sequence(self) -> list[int]:
        if self.key_codes:
            return list(self.key_codes)
        return [self.key_code] if self.key_code else []

    @property
    def key_labels(self) -> list[str]:
        labels = []
        for index, code in enumerate(self.key_sequence):
            name = self.key_names[index] if index < len(self.key_names) else ""
            if not name and index == 0:
                name = self.key_name
            labels.append(name or _fallback_key_name(code))
        return labels

    @property
    def display_name(self) -> str:
        if self.name:
            return self.name
        if self.kind == "pointer":
            return "Клик по текущему курсору"
        if self.kind == "click":
            return "Точка клика"
        separator = " + " if self.key_mode == "combo" else " → "
        return separator.join(self.key_labels) or "Клавиша"

    @property
    def details(self) -> str:
        button_names = {"left": "ЛКМ", "right": "ПКМ", "middle": "СКМ"}
        if self.kind == "pointer":
            return f"Текущая позиция  •  {button_names.get(self.button, 'ЛКМ')}  •  {self.repeats} кл.  •  {self.hold_ms} мс"
        if self.kind == "click":
            return f"{button_names.get(self.button, 'ЛКМ')}  •  X {self.x}, Y {self.y}  •  {self.repeats} кл.  •  {self.hold_ms} мс"
        mode = "Сочетание" if self.key_mode == "combo" else "Последовательность"
        details = f"{mode}  •  {self.repeats} повт.  •  удержание {self.hold_ms} мс"
        if self.key_mode == "sequence" and len(self.key_sequence) > 1:
            details += f"  •  между клавишами {self.key_gap_ms} мс"
        if self.repeat_delay_ms:
            details += f"  •  между повторами {self.repeat_delay_ms} мс"
        return details

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(
        cls,
        data: dict[str, Any],
        reserved_codes: Mapping[int, str] | Collection[int] | None = None,
    ) -> "Action":
        reserved = RESERVED_KEY_CODES if reserved_codes is None else reserved_codes
        reserved_set = set(reserved)
        kind = data.get("kind") if data.get("kind") in {"click", "pointer", "key"} else "click"
        button = data.get("button") if data.get("button") in {"left", "right", "middle"} else "left"
        legacy_code = _int(data.get("key_code"), 0, 0, 255)
        legacy_name = str(data.get("key_name", ""))[:40]
        codes: list[int] = []
        names: list[str] = []
        raw_codes = data.get("key_codes", [])
        raw_names = data.get("key_names", [])
        if not isinstance(raw_names, list):
            raw_names = []
        if kind == "key" and isinstance(raw_codes, list):
            for index, value in enumerate(raw_codes[:32]):
                code = _int(value, 0, 0, 255)
                if 1 <= code <= 254 and code not in reserved_set and code not in codes:
                    codes.append(code)
                    names.append(str(raw_names[index])[:40] if index < len(raw_names) else "")
        if kind == "key" and not codes and 1 <= legacy_code <= 254 and legacy_code not in reserved_set:
            codes = [legacy_code]
            names = [legacy_name]
        if kind == "key" and not codes:
            kind = "click"
        labels = [(names[index] if index < len(names) else "") or _fallback_key_name(code)
                  for index, code in enumerate(codes)]
        key_mode = data.get("key_mode") if data.get("key_mode") in {"combo", "sequence"} else "combo"
        return cls(
            kind=kind,
            name=str(data.get("name", ""))[:80],
            x=_int(data.get("x"), 0, -100000, 100000),
            y=_int(data.get("y"), 0, -100000, 100000),
            button=button,
            key_code=codes[0] if codes else 0,
            key_name=labels[0] if labels else "",
            key_codes=codes,
            key_names=labels,
            key_mode=key_mode,
            key_gap_ms=_int(data.get("key_gap_ms"), 50, 0, 60000),
            repeat_delay_ms=_int(data.get("repeat_delay_ms"), 0, 0, 3600000),
            repeats=_int(data.get("repeats"), 1, 1, 100000),
            hold_ms=_int(data.get("hold_ms"), 50, 0, 60000),
            enabled=_bool(data.get("enabled"), True),
            id=str(data.get("id") or uuid4().hex)[:64],
        )


@dataclass
class FishingTarget:
    path: str = ""
    name: str = ""
    enabled: bool = True
    id: str = field(default_factory=lambda: uuid4().hex)
    group_id: str = "group-1"
    group_name: str = ""
    group_enabled: bool = True

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "FishingTarget":
        path = str(data.get("path", ""))[:1024]
        # Version 4 and older stored one flat five-image list. Those images
        # remain enabled together as the first group after the migration.
        group_id = str(data.get("group_id") or "group-1")[:64]
        return cls(
            path=path,
            name=str(data.get("name") or Path(path).name)[:120],
            enabled=_bool(data.get("enabled"), True),
            id=str(data.get("id") or uuid4().hex)[:64],
            group_id=group_id,
            group_name=str(data.get("group_name", ""))[:120],
            group_enabled=_bool(data.get("group_enabled"), True),
        )


@dataclass
class Settings:
    interval_ms: int = 150
    cycles: int = 1
    infinite: bool = False
    start_delay_ms: int = 1500
    minimize_on_start: bool = True
    restore_cursor: bool = True
    mini_widget_enabled: bool = False
    mini_full_access: bool = False
    update_notifications: bool = True
    update_last_check: int = 0
    update_latest_version: str = ""
    update_release_url: str = ""
    update_dismissed_version: str = ""
    mini_x: int = -1
    mini_y: int = -1
    language: str = "ru"
    ui_mode: str = "modern"
    font_family: str = DEFAULT_FONT_FAMILY
    font_color: str = DEFAULT_FONT_COLOR
    completion_toast: bool = True
    window_opacity: int = 100
    window_image_path: str = ""
    mini_image_path: str = ""
    mini_style: str = "badge"
    mini_interface: str = "classic"
    mini_shape: str = "rounded"
    mini_frame: str = "solid"
    mini_animation: str = "pulse"
    mini_accent: str = "#8B5CF6"
    mini_size: int = 58
    cursor_enabled: bool = False
    cursor_style: str = "arrow"
    cursor_custom_path: str = ""
    cursor_color: str = "#8B5CF6"
    cursor_size: int = 36
    fishing_confidence: int = 85
    fishing_scan_ms: int = 350
    fishing_cooldown_ms: int = 1000
    fishing_hold_ms: int = 50
    fishing_confirmations: int = 2
    fishing_brightness: int = 35
    fishing_orb: bool = True
    fishing_region_x: int = 0
    fishing_region_y: int = 0
    fishing_region_width: int = 0
    fishing_region_height: int = 0
    fishing_move_enabled: bool = False
    fishing_move_steer: bool = True
    fishing_move_forward_key: int = 87
    fishing_move_left_key: int = 65
    fishing_move_right_key: int = 68
    fishing_move_forward_name: str = "W"
    fishing_move_left_name: str = "A"
    fishing_move_right_name: str = "D"
    fishing_move_pulse_ms: int = 250
    fishing_move_duration_ms: int = 2000
    fishing_move_deadzone: int = 12
    fishing_interaction_mode: str = "click"
    fishing_interact_key: int = 69
    fishing_interact_name: str = "E"
    capture_hotkey: int = DEFAULT_CAPTURE_HOTKEY
    start_hotkey: int = DEFAULT_START_HOTKEY
    stop_hotkey: int = DEFAULT_STOP_HOTKEY
    capture_hotkey_name: str = "F6"
    start_hotkey_name: str = "F8"
    stop_hotkey_name: str = "Esc"

    @property
    def reserved_key_codes(self) -> dict[int, str]:
        return {
            self.capture_hotkey: self.capture_hotkey_name,
            self.start_hotkey: self.start_hotkey_name,
            self.stop_hotkey: self.stop_hotkey_name,
        }

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Settings":
        capture = _int(data.get("capture_hotkey"), DEFAULT_CAPTURE_HOTKEY, 1, 254)
        start = _int(data.get("start_hotkey"), DEFAULT_START_HOTKEY, 1, 254)
        stop = _int(data.get("stop_hotkey"), DEFAULT_STOP_HOTKEY, 1, 254)
        if len({capture, start, stop}) != 3:
            capture, start, stop = DEFAULT_CAPTURE_HOTKEY, DEFAULT_START_HOTKEY, DEFAULT_STOP_HOTKEY
            capture_name, start_name, stop_name = "F6", "F8", "Esc"
        else:
            capture_name = str(data.get("capture_hotkey_name") or "F6")[:40]
            start_name = str(data.get("start_hotkey_name") or "F8")[:40]
            stop_name = str(data.get("stop_hotkey_name") or "Esc")[:40]
        language = str(data.get("language", "ru"))
        if language not in {"ru", "en"}:
            language = "ru"
        ui_mode = str(data.get("ui_mode", "modern"))
        if ui_mode not in {"classic", "modern"}:
            ui_mode = "modern"
        mini_style = str(data.get("mini_style", "badge"))
        if mini_style not in {
            "badge", "orbit", "capsule", "crystal", "halo", "comet", "nova",
            "nebula", "dock", "quantum", "angular",
        }:
            mini_style = "badge"
        mini_interface = str(data.get("mini_interface", "classic"))
        if mini_interface not in {"classic", "radial"}:
            mini_interface = "classic"
        mini_shape = str(data.get("mini_shape", "rounded"))
        if mini_shape not in {"rounded", "circle", "square"}:
            mini_shape = "rounded"
        mini_frame = str(data.get("mini_frame", "solid"))
        if mini_frame not in {"solid", "double", "corners", "dash"}:
            mini_frame = "solid"
        mini_animation = str(data.get("mini_animation", "pulse"))
        if mini_animation not in {
            "none", "pulse", "glow", "flow", "chase", "rainbow", "breathe", "spark", "wave",
        }:
            mini_animation = "none"
        cursor_style = str(data.get("cursor_style", "arrow"))
        if cursor_style not in {"arrow", "crosshair", "circle", "diamond", "custom"}:
            cursor_style = "arrow"
        mini_accent = str(data.get("mini_accent", "#8B5CF6"))
        cursor_color = str(data.get("cursor_color", "#8B5CF6"))
        interaction_mode = str(data.get("fishing_interaction_mode", "click"))
        if interaction_mode not in {"click", "key", "key_click"}:
            interaction_mode = "click"

        def movement_key(raw, default: int) -> int:
            code = _int(raw, default, 1, 254)
            if code in {capture, start, stop}:
                code = default
            if code in {capture, start, stop}:
                code = next(
                    candidate for candidate in (87, 65, 68, 69)
                    if candidate not in {capture, start, stop}
                )
            return code

        return cls(
            interval_ms=_int(data.get("interval_ms"), 150, 0, 3600000),
            cycles=_int(data.get("cycles"), 1, 1, 1000000),
            infinite=_bool(data.get("infinite"), False),
            start_delay_ms=_int(data.get("start_delay_ms"), 1500, 0, 60000),
            minimize_on_start=_bool(data.get("minimize_on_start"), True),
            restore_cursor=_bool(data.get("restore_cursor"), True),
            mini_widget_enabled=_bool(data.get("mini_widget_enabled"), False),
            mini_full_access=_bool(data.get("mini_full_access"), False),
            update_notifications=_bool(data.get("update_notifications"), True),
            update_last_check=_int(data.get("update_last_check"), 0, 0, 4102444800),
            update_latest_version=str(data.get("update_latest_version", ""))[:40],
            update_release_url=str(data.get("update_release_url", ""))[:2048],
            update_dismissed_version=str(data.get("update_dismissed_version", ""))[:40],
            mini_x=_int(data.get("mini_x"), -1, -100000, 100000),
            mini_y=_int(data.get("mini_y"), -1, -100000, 100000),
            language=language,
            ui_mode=ui_mode,
            font_family=normalize_font_family(data.get("font_family")),
            font_color=normalize_font_color(data.get("font_color")),
            completion_toast=_bool(data.get("completion_toast"), True),
            window_opacity=_int(data.get("window_opacity"), 100, 0, 100),
            window_image_path=str(data.get("window_image_path", ""))[:1024],
            mini_image_path=str(data.get("mini_image_path", ""))[:1024],
            mini_style=mini_style,
            mini_interface=mini_interface,
            mini_shape=mini_shape,
            mini_frame=mini_frame,
            mini_animation=mini_animation,
            mini_accent=mini_accent if mini_accent.startswith("#") and len(mini_accent) == 7 else "#8B5CF6",
            mini_size=_int(data.get("mini_size"), 58, 42, 96),
            cursor_enabled=_bool(data.get("cursor_enabled"), False),
            cursor_style=cursor_style,
            cursor_custom_path=str(data.get("cursor_custom_path", ""))[:1024],
            cursor_color=cursor_color if cursor_color.startswith("#") and len(cursor_color) == 7 else "#8B5CF6",
            cursor_size=_int(data.get("cursor_size"), 36, 16, 64),
            fishing_confidence=_int(data.get("fishing_confidence"), 85, 50, 99),
            fishing_scan_ms=_int(data.get("fishing_scan_ms"), 350, 100, 10000),
            fishing_cooldown_ms=_int(data.get("fishing_cooldown_ms"), 1000, 0, 60000),
            fishing_hold_ms=_int(data.get("fishing_hold_ms"), 50, 0, 5000),
            fishing_confirmations=_int(data.get("fishing_confirmations"), 2, 1, 5),
            fishing_brightness=_int(data.get("fishing_brightness"), 35, 0, 100),
            fishing_orb=_bool(data.get("fishing_orb"), True),
            fishing_region_x=_int(data.get("fishing_region_x"), 0, -100000, 100000),
            fishing_region_y=_int(data.get("fishing_region_y"), 0, -100000, 100000),
            fishing_region_width=_int(data.get("fishing_region_width"), 0, 0, 100000),
            fishing_region_height=_int(data.get("fishing_region_height"), 0, 0, 100000),
            fishing_move_enabled=_bool(data.get("fishing_move_enabled"), False),
            fishing_move_steer=_bool(data.get("fishing_move_steer"), True),
            fishing_move_forward_key=movement_key(data.get("fishing_move_forward_key"), 87),
            fishing_move_left_key=movement_key(data.get("fishing_move_left_key"), 65),
            fishing_move_right_key=movement_key(data.get("fishing_move_right_key"), 68),
            fishing_move_forward_name=str(data.get("fishing_move_forward_name") or "W")[:40],
            fishing_move_left_name=str(data.get("fishing_move_left_name") or "A")[:40],
            fishing_move_right_name=str(data.get("fishing_move_right_name") or "D")[:40],
            fishing_move_pulse_ms=_int(data.get("fishing_move_pulse_ms"), 250, 50, 2000),
            fishing_move_duration_ms=_int(data.get("fishing_move_duration_ms"), 2000, 0, 60000),
            fishing_move_deadzone=_int(data.get("fishing_move_deadzone"), 12, 0, 45),
            fishing_interaction_mode=interaction_mode,
            fishing_interact_key=movement_key(data.get("fishing_interact_key"), 69),
            fishing_interact_name=str(data.get("fishing_interact_name") or "E")[:40],
            capture_hotkey=capture,
            start_hotkey=start,
            stop_hotkey=stop,
            capture_hotkey_name=capture_name,
            start_hotkey_name=start_name,
            stop_hotkey_name=stop_name,
        )


@dataclass
class BattleConfig:
    indicator_path: str = ""
    auto_path: str = ""
    confidence: int = 85
    scan_ms: int = 350
    end_misses: int = 3
    battle_start_delay_ms: int = 400
    post_battle_delay_ms: int = 800

    @property
    def is_ready(self) -> bool:
        return bool(self.indicator_path and self.auto_path)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "BattleConfig":
        return cls(
            indicator_path=str(data.get("indicator_path", ""))[:1024],
            auto_path=str(data.get("auto_path", ""))[:1024],
            confidence=_int(data.get("confidence"), 85, 50, 99),
            scan_ms=_int(data.get("scan_ms"), 350, 100, 10000),
            end_misses=_int(data.get("end_misses"), 3, 1, 20),
            battle_start_delay_ms=_int(data.get("battle_start_delay_ms"), 400, 0, 60000),
            post_battle_delay_ms=_int(data.get("post_battle_delay_ms"), 800, 0, 60000),
        )


@dataclass
class Profile:
    actions: list[Action] = field(default_factory=list)
    settings: Settings = field(default_factory=Settings)
    fishing_targets: list[FishingTarget] = field(default_factory=list)
    battle_config: BattleConfig = field(default_factory=BattleConfig)

    def to_dict(self) -> dict[str, Any]:
        targets: list[FishingTarget] = []
        group_counts: dict[str, int] = {}
        for target in self.fishing_targets:
            count = group_counts.get(target.group_id, 0)
            if target.group_id not in group_counts and len(group_counts) >= 5:
                continue
            if count >= 5:
                continue
            group_counts[target.group_id] = count + 1
            targets.append(target)
        return {
            "version": 5,
            "settings": self.settings.to_dict(),
            "actions": [action.to_dict() for action in self.actions],
            "fishing_targets": [target.to_dict() for target in targets],
            "battle_config": self.battle_config.to_dict(),
        }
