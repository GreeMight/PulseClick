"""Shared Pillow typography and geometric icons for floating PulseClick panels."""
from __future__ import annotations

from functools import lru_cache
import math

from PIL import ImageDraw, ImageFont


@lru_cache(maxsize=64)
def font(size: int, bold: bool = False):
    for name in (("segoeuib.ttf", "Segoe UI Bold") if bold else ("segoeui.ttf", "Segoe UI")):
        try:
            return ImageFont.truetype(name, max(1, int(size)))
        except OSError:
            pass
    return ImageFont.load_default()


def tracked_text(draw, xy, text, size, fill, tracking=0, bold=False, anchor="left",
                 stroke_width=0, stroke_fill=None):
    """Draw uppercase labels with reference-style letter spacing."""
    x, y = xy
    face = font(size, bold)
    widths = [draw.textlength(character, font=face) for character in text]
    total = sum(widths) + max(0, len(text) - 1) * tracking
    if anchor == "right":
        x -= total
    elif anchor == "center":
        x -= total / 2
    for character, width in zip(text, widths):
        draw.text((round(x), round(y)), character, font=face, fill=fill, anchor="lm",
                  stroke_width=stroke_width, stroke_fill=stroke_fill)
        x += width + tracking


def star_points(cx, cy, outer, inner, count=4, rotation=-math.pi / 2):
    points = []
    for index in range(count * 2):
        angle = rotation + index * math.pi / count
        radius = outer if index % 2 == 0 else inner
        points.append((cx + math.cos(angle) * radius, cy + math.sin(angle) * radius))
    return points


def icon(draw, kind, cx, cy, size, fill, width=2):
    """Draw crisp UI icons without depending on emoji font availability."""
    w = max(1, int(width))
    r = size / 2
    if kind == "run":
        draw.polygon([(cx - r * 0.35, cy - r * 0.65), (cx + r * 0.65, cy),
                      (cx - r * 0.35, cy + r * 0.65)], fill=fill)
    elif kind == "stop":
        draw.rounded_rectangle((cx - r * 0.55, cy - r * 0.55, cx + r * 0.55, cy + r * 0.55),
                               radius=max(1, int(r * 0.12)), fill=fill)
    elif kind == "settings":
        for index in range(8):
            angle = index * math.tau / 8
            draw.line((cx + math.cos(angle) * r * 0.62, cy + math.sin(angle) * r * 0.62,
                       cx + math.cos(angle) * r, cy + math.sin(angle) * r), fill=fill, width=w)
        draw.ellipse((cx - r * 0.62, cy - r * 0.62, cx + r * 0.62, cy + r * 0.62),
                     outline=fill, width=w)
        draw.ellipse((cx - r * 0.18, cy - r * 0.18, cx + r * 0.18, cy + r * 0.18), fill=fill)
    elif kind == "profile":
        draw.rounded_rectangle((cx - r * 0.72, cy - r * 0.9, cx + r * 0.72, cy + r * 0.9),
                               radius=max(1, int(r * 0.18)), outline=fill, width=w)
        for offset in (-0.42, 0, 0.42):
            draw.line((cx - r * 0.4, cy + r * offset, cx + r * 0.42, cy + r * offset),
                      fill=fill, width=w)
    elif kind == "capture":
        for sx, sy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
            draw.line((cx + sx * r * 0.4, cy + sy * r * 0.8,
                       cx + sx * r * 0.8, cy + sy * r * 0.8,
                       cx + sx * r * 0.8, cy + sy * r * 0.4), fill=fill, width=w)
        draw.line((cx - r * 0.45, cy, cx + r * 0.45, cy), fill=fill, width=w)
        draw.line((cx, cy - r * 0.45, cx, cy + r * 0.45), fill=fill, width=w)
    elif kind == "fishing":
        draw.ellipse((cx - r * 0.85, cy - r * 0.85, cx + r * 0.85, cy + r * 0.85), outline=fill, width=w)
        draw.ellipse((cx - r * 0.42, cy - r * 0.42, cx + r * 0.42, cy + r * 0.42), outline=fill, width=w)
        draw.ellipse((cx - r * 0.1, cy - r * 0.1, cx + r * 0.1, cy + r * 0.1), fill=fill)
    elif kind == "appearance":
        draw.polygon(star_points(cx, cy, r * 0.92, r * 0.3), fill=fill)
    elif kind == "keys":
        draw.rounded_rectangle((cx - r, cy - r * 0.64, cx + r, cy + r * 0.64),
                               radius=max(1, int(r * 0.18)), outline=fill, width=w)
        for row in (-0.28, 0.08):
            for column in (-0.58, 0, 0.58):
                draw.ellipse((cx + column * r - w / 2, cy + row * r - w / 2,
                              cx + column * r + w / 2, cy + row * r + w / 2), fill=fill)
        draw.line((cx - r * 0.45, cy + r * 0.4, cx + r * 0.45, cy + r * 0.4), fill=fill, width=w)
    elif kind == "main":
        draw.polygon([(cx - r, cy - r * 0.05), (cx, cy - r), (cx + r, cy - r * 0.05)],
                     outline=fill)
        draw.line((cx - r, cy - r * 0.05, cx, cy - r, cx + r, cy - r * 0.05), fill=fill, width=w)
        draw.line((cx - r * 0.72, cy - r * 0.18, cx - r * 0.72, cy + r * 0.85,
                   cx + r * 0.72, cy + r * 0.85, cx + r * 0.72, cy - r * 0.18), fill=fill, width=w)
        draw.line((cx - r * 0.15, cy + r * 0.85, cx - r * 0.15, cy + r * 0.2,
                   cx + r * 0.2, cy + r * 0.2, cx + r * 0.2, cy + r * 0.85), fill=fill, width=w)
    elif kind == "pointer":
        points = [(-0.55, -0.95), (0.72, 0.12), (0.18, 0.2), (0.5, 0.85),
                  (0.18, 1.0), (-0.12, 0.36), (-0.58, 0.72)]
        draw.polygon([(cx + x * r, cy + y * r) for x, y in points], fill=fill)
    elif kind == "hide":
        draw.line((cx - r * 0.75, cy, cx + r * 0.75, cy), fill=fill, width=w)
    elif kind == "close":
        draw.line((cx - r * 0.55, cy - r * 0.55, cx + r * 0.55, cy + r * 0.55), fill=fill, width=w)
        draw.line((cx + r * 0.55, cy - r * 0.55, cx - r * 0.55, cy + r * 0.55), fill=fill, width=w)
