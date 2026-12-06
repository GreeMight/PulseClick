"""Apply typography without replacing font sizes or widget scaling state."""
from __future__ import annotations

import customtkinter as ctk

from .text_style import DEFAULT_FONT_COLOR, normalize_font_color, normalize_font_family


def apply_typography(root, family: str, color: str) -> None:
    """Restyle a widget tree in place.

    Existing CTkFont instances are retained and only their family is changed.
    Their point size, weight, slant and scaling callbacks therefore stay intact.
    """
    family = normalize_font_family(family)
    color = normalize_font_color(color)
    seen_fonts: set[int] = set()

    def visit(widget) -> None:
        try:
            children = widget.winfo_children()
        except Exception:
            return

        for option in ("font", "dropdown_font"):
            try:
                font = widget.cget(option)
            except Exception:
                continue
            if not isinstance(font, ctk.CTkFont) or id(font) in seen_fonts:
                continue
            seen_fonts.add(id(font))
            try:
                if str(font.cget("family")).casefold() != family.casefold():
                    # Do not create a new font or touch its size: CustomTkinter
                    # continues to apply its normal DPI/widget scaling here.
                    font.configure(family=family)
            except Exception:
                continue

        changes = {}
        originals = getattr(widget, "_pulseclick_original_text_colors", None)
        if originals is None:
            originals = widget._pulseclick_original_text_colors = {}
        for option in ("text_color", "dropdown_text_color"):
            try:
                current = widget.cget(option)
            except Exception:
                continue
            if option not in originals:
                originals[option] = current
            # The standard palette keeps its hierarchy. A custom RGB choice
            # intentionally covers all text; resetting restores original roles.
            target = originals[option] if color == DEFAULT_FONT_COLOR else color
            if isinstance(current, str) and isinstance(target, str) and current.upper() == target.upper():
                continue
            if current == target:
                continue
            changes[option] = target
        if changes:
            try:
                widget.configure(**changes)
            except Exception:
                pass

        for child in children:
            visit(child)

    visit(root)
