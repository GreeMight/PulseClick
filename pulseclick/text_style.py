"""Validated typography choices shared by profiles and UI controls."""
from __future__ import annotations

import re
from typing import Any

DEFAULT_FONT_FAMILY = "Segoe UI"
DEFAULT_FONT_COLOR = "#F6F0FF"

# These Windows font families include Cyrillic glyphs and have deliberately
# different personalities without requiring downloads or network access.
FONT_FAMILIES = (
    "Segoe UI",
    "Arial",
    "Tahoma",
    "Verdana",
    "Trebuchet MS",
    "Georgia",
    "Cambria",
    "Times New Roman",
    "Consolas",
    "Courier New",
    "Comic Sans MS",
)

_COLOR_PATTERN = re.compile(r"#[0-9A-Fa-f]{6}\Z")


def normalize_font_family(value: Any) -> str:
    """Return a supported family, ignoring case differences in saved JSON."""
    requested = str(value or "")
    return next(
        (family for family in FONT_FAMILIES if family.casefold() == requested.casefold()),
        DEFAULT_FONT_FAMILY,
    )


def normalize_font_color(value: Any, default: str = DEFAULT_FONT_COLOR) -> str:
    """Accept only opaque six-digit RGB colors and store canonical uppercase HEX."""
    color = str(value or "").strip()
    if not _COLOR_PATTERN.fullmatch(color):
        return default
    return color.upper()


def hex_to_rgb(color: str) -> tuple[int, int, int]:
    color = normalize_font_color(color)
    return tuple(int(color[index:index + 2], 16) for index in (1, 3, 5))


def rgb_to_hex(red: Any, green: Any, blue: Any) -> str:
    channels = []
    for value in (red, green, blue):
        try:
            channel = round(float(value))
        except (TypeError, ValueError):
            channel = 0
        channels.append(max(0, min(255, channel)))
    return "#" + "".join(f"{channel:02X}" for channel in channels)
