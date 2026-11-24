"""Shared visual language for the main window and floating controls."""
from __future__ import annotations

import sys
from pathlib import Path

BG = "#0B0618"
PANEL = "#17102D"
PANEL_ALT = "#211641"
ROW = "#1D1436"
ROW_HOVER = "#2C1C4E"
BORDER = "#5B3A91"
TEXT = "#F6F0FF"
MUTED = "#B7A6D4"
PURPLE = "#8B5CF6"
PURPLE_HOVER = "#A78BFA"
LAVENDER = "#C4B5FD"
CYAN = "#67E8F9"
GREEN = "#6EE7B7"
RED = "#FB7185"
RED_HOVER = "#E11D48"
FONT = "Segoe UI"

KEY_NAMES = {
    "Return": "Enter", "Escape": "Esc", "space": "Space", "Tab": "Tab",
    "BackSpace": "Backspace", "Delete": "Delete", "Insert": "Insert",
    "Prior": "Page Up", "Next": "Page Down", "Home": "Home", "End": "End",
    "Up": "↑", "Down": "↓", "Left": "←", "Right": "→",
    "Shift_L": "Left Shift", "Shift_R": "Right Shift",
    "Control_L": "Left Ctrl", "Control_R": "Right Ctrl",
    "Alt_L": "Left Alt", "Alt_R": "Right Alt",
    "Win_L": "Left Win", "Win_R": "Right Win",
    "Caps_Lock": "Caps Lock", "Num_Lock": "Num Lock", "Scroll_Lock": "Scroll Lock",
    "Pause": "Pause", "Print": "Print Screen", "Menu": "Menu",
}


def resource_path(name: str) -> Path:
    root = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
    return root / "assets" / name


def friendly_key_name(keysym: str) -> str:
    if keysym in KEY_NAMES:
        return KEY_NAMES[keysym]
    if keysym.startswith("F") and keysym[1:].isdigit():
        return keysym
    if len(keysym) == 1:
        return keysym.upper()
    return keysym.replace("_", " ")[:40]
