"""Pillow-rendered PulseClick launcher variants.

Every variant is rendered as one transparent RGBA image. Tk sees a single
label, so irregular silhouettes do not acquire rectangular child backgrounds.
"""
from __future__ import annotations

from functools import lru_cache
import math

from PIL import Image, ImageDraw, ImageFont, ImageOps


MINI_STYLES = ("orbit", "capsule", "crystal", "halo", "comet", "nova")
BASE_WIDTH = 306
BASE_HEIGHT = 104


def mini_dimensions(size: int, style: str) -> tuple[int, int]:
    """Return actual badge geometry while preserving the legacy square icon."""
    size = max(42, min(96, int(size)))
    if style == "badge":
        return size, size
    width = round(size * 4.35)
    height = round(width * BASE_HEIGHT / BASE_WIDTH)
    return width, height


def flatten_mini_transparency(image: Image.Image) -> Image.Image:
    """Use the binary transparency supported by Windows ``transparentcolor``.

    Semi-transparent glow pixels are blended by Tk against a nearly black
    background and become a visible halo. Keep only solid pixels and give every
    cut-out pixel the exact RGB value used by the native transparency key.
    """
    image = image.convert("RGBA")
    alpha = image.getchannel("A").point(lambda value: 255 if value >= 128 else 0)
    cutout = Image.new("RGB", image.size, (1, 2, 3))
    flattened = Image.composite(image.convert("RGB"), cutout, alpha)
    flattened.putalpha(alpha)
    return flattened


def _color(value: str, alpha: int = 255) -> tuple[int, int, int, int]:
    try:
        raw = value.lstrip("#")
        return tuple(int(raw[index:index + 2], 16) for index in (0, 2, 4)) + (alpha,)
    except (ValueError, IndexError):
        return 139, 92, 246, alpha


def _mix(first: str, second: str, amount: float) -> str:
    a, b = _color(first), _color(second)
    return "#" + "".join(f"{round(a[i] + (b[i] - a[i]) * amount):02X}" for i in range(3))


def _dense_path(points, step=3.0):
    dense = []
    for start, end in zip(points, points[1:] + points[:1]):
        distance = math.hypot(end[0] - start[0], end[1] - start[1])
        count = max(1, int(distance / step))
        for index in range(count):
            amount = index / count
            dense.append((start[0] + (end[0] - start[0]) * amount,
                          start[1] + (end[1] - start[1]) * amount))
    dense.append(dense[0])
    return dense


def _rounded_path(bounds, radius):
    x1, y1, x2, y2 = bounds
    radius = min(radius, (x2 - x1) / 2, (y2 - y1) / 2)
    corners = ((x2 - radius, y1 + radius, -90), (x2 - radius, y2 - radius, 0),
               (x1 + radius, y2 - radius, 90), (x1 + radius, y1 + radius, 180))
    points = []
    for cx, cy, start in corners:
        for index in range(13):
            angle = math.radians(start + index * 90 / 12)
            points.append((cx + math.cos(angle) * radius, cy + math.sin(angle) * radius))
    return _dense_path(points)


def _ellipse_path(bounds):
    x1, y1, x2, y2 = bounds
    cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
    rx, ry = (x2 - x1) / 2, (y2 - y1) / 2
    return [(cx + math.cos(index * math.tau / 128) * rx,
             cy + math.sin(index * math.tau / 128) * ry) for index in range(129)]


def _wide_outline_paths(style):
    if style == "crystal":
        return [_dense_path([(0, 52), (28, 12), (278, 12), (306, 52),
                             (278, 92), (28, 92)])]
    specs = {
        "orbit": [((73, 26, 298, 92), 12), ((14, 4, 94, 84), 40)],
        "capsule": [((4, 14, 302, 90), 38)],
        "halo": [((87, 24, 302, 88), 32)],
        "comet": [((56, 24, 302, 88), 9)],
        "nova": [((14, 12, 300, 92), 16), ((25, 20, 89, 84), 12)],
    }
    return [_rounded_path(bounds, radius) for bounds, radius in specs.get(style, [])]


def _palette_color(palette, position):
    position = position % 1.0
    scaled = position * len(palette)
    index = int(scaled) % len(palette)
    return _mix(palette[index], palette[(index + 1) % len(palette)], scaled - int(scaled))


def _draw_animated_paths(image, paths, accent, animation, phase, scale):
    if animation not in {"flow", "chase", "rainbow"}:
        return
    draw = ImageDraw.Draw(image)
    s = lambda value: int(round(value * scale))
    rainbow = ("#F472B6", "#FBBF24", "#6EE7B7", "#67E8F9", "#8B5CF6")
    flow = (accent, "#67E8F9", "#F472B6", "#FBBF24", "#F6F0FF")
    for points in paths:
        count = len(points) - 1
        if count < 2:
            continue
        if animation == "chase":
            draw.line([(s(x), s(y)) for x, y in points], fill=accent, width=s(2), joint="curve")
            for offset, color in ((0.0, accent), (0.5, "#67E8F9")):
                center = int((phase + offset) % 1.0 * count)
                segment = [points[(center + index) % count] for index in range(-8, 9)]
                draw.line([(s(x), s(y)) for x, y in segment], fill=color, width=s(3), joint="curve")
                x, y = points[center]
                draw.ellipse((s(x - 3), s(y - 3), s(x + 3), s(y + 3)), fill="#F6F0FF")
            continue
        for index in range(count):
            if animation == "flow":
                color = flow[(index // 4 + int(phase * count / 4)) % len(flow)]
            else:
                color = _palette_color(rainbow, phase + index / count)
            draw.line((s(points[index][0]), s(points[index][1]),
                       s(points[index + 1][0]), s(points[index + 1][1])),
                      fill=color, width=s(2))


def draw_badge_animation(image, size, shape, accent, animation, phase):
    """Overlay a solid, transparency-safe animated outline on a legacy badge."""
    if shape == "circle":
        paths = [_ellipse_path((1, 1, size - 2, size - 2))]
    elif shape == "rounded":
        paths = [_rounded_path((1, 1, size - 2, size - 2), max(12, size // 3))]
    else:
        paths = [_dense_path([(1, 1), (size - 2, 1), (size - 2, size - 2), (1, size - 2)])]
    _draw_animated_paths(image, paths, accent, animation, phase, 4)


@lru_cache(maxsize=48)
def _font(size: int, bold: bool = False):
    names = ("segoeuib.ttf", "Segoe UI Bold") if bold else ("segoeui.ttf", "Segoe UI")
    for name in names:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    return ImageFont.load_default()


def render_mini_widget(
    size: int,
    style: str,
    accent: str,
    status: str,
    source: Image.Image | None = None,
    running: bool = False,
    animation: str = "none",
    phase: float = 0.0,
) -> Image.Image:
    """Render one of six wide launchers at the geometry used by the profile."""
    if style not in MINI_STYLES:
        raise ValueError(f"Unknown mini-widget style: {style}")
    width, height = mini_dimensions(size, style)
    scale = 3
    s = lambda value: int(round(value * scale))
    box = lambda values: tuple(s(value) for value in values)
    image = Image.new("RGBA", (BASE_WIDTH * scale, BASE_HEIGHT * scale), (0, 0, 0, 0))
    wave = max(0.0, min(1.0, phase))
    edge = _mix(accent, "#FFFFFF", wave * 0.42) if animation == "pulse" else accent
    line_width = s(1 + (round(wave * 2) if animation == "pulse" else 1))
    panel = (15, 10, 37, 244)
    white = (248, 246, 255, 255)
    muted = (166, 157, 190, 255)
    green = (98, 245, 182, 255)

    # Small deterministic stars keep the artwork legible without external assets.
    stars = ImageDraw.Draw(image)
    for x, y, radius in ((108, 14, 1), (287, 13, 1), (19, 91, 1), (282, 94, 1)):
        stars.ellipse(box((x - radius, y - radius, x + radius, y + radius)), fill=_color(edge, 150))

    def shape(kind, coordinates, fill=panel, outline=edge, width_px=1, radius=12, glow=7):
        layer = Image.new("RGBA", image.size, (0, 0, 0, 0))
        draw = ImageDraw.Draw(layer)
        args = {"fill": fill, "outline": outline, "width": max(1, line_width if width_px == 1 else s(width_px))}
        if kind == "rounded":
            draw.rounded_rectangle(box(coordinates), radius=s(radius), **args)
        elif kind == "ellipse":
            draw.ellipse(box(coordinates), **args)
        elif kind == "polygon":
            draw.polygon([tuple(s(v) for v in point) for point in coordinates], fill=fill)
            draw.line([tuple(s(v) for v in point) for point in coordinates + [coordinates[0]]], fill=outline, width=args["width"], joint="curve")
        # Soft outer glow is intentionally omitted: Tk's binary transparency
        # turns those translucent pixels into a dark band on Windows.
        image.alpha_composite(layer)

    def text(x, y, value, font_size=12, color=white, bold=False, anchor=None):
        ImageDraw.Draw(image).text(
            (s(x), s(y)), value, font=_font(s(font_size), bold), fill=color, anchor=anchor,
        )

    def pointer(cx, cy, color=white, factor=1.0):
        points = [(-11, -19), (15, 3), (4, 5), (10, 17), (5, 20), (-1, 8), (-10, 16)]
        ImageDraw.Draw(image).polygon(
            [(s(cx + x * factor), s(cy + y * factor)) for x, y in points], fill=color,
        )

    def emblem(bounds, shape_name="circle", dark=False):
        x1, y1, x2, y2 = bounds
        if source is not None:
            inner = ImageOps.fit(
                source.convert("RGBA"), (s(x2 - x1), s(y2 - y1)),
                method=Image.Resampling.LANCZOS,
            )
            mask = Image.new("L", inner.size, 0)
            mask_draw = ImageDraw.Draw(mask)
            mask_bounds = (0, 0, inner.width - 1, inner.height - 1)
            if shape_name == "circle":
                mask_draw.ellipse(mask_bounds, fill=255)
            elif shape_name == "diamond":
                mask_draw.polygon([(inner.width // 2, 0), (inner.width - 1, inner.height // 2),
                                   (inner.width // 2, inner.height - 1), (0, inner.height // 2)], fill=255)
            else:
                mask_draw.rounded_rectangle(mask_bounds, radius=s(10), fill=255)
            inner.putalpha(mask)
            image.alpha_composite(inner, (s(x1), s(y1)))
        else:
            pointer((x1 + x2) / 2, (y1 + y2) / 2, (19, 12, 39, 255) if dark else white, 0.9)

    def copy(x, y):
        text(x, y, "PulseClick", 15, white, True)
        dot_color = green if running else (127, 119, 148, 255)
        ImageDraw.Draw(image).ellipse(box((x, y + 26, x + 6, y + 32)), fill=dot_color)
        text(x + 12, y + 22, status, 10, green if running else muted)

    def action(x=215, y=31):
        shape("ellipse", (x, y, x + 40, y + 40), fill=(38, 23, 75, 230), width_px=1, glow=3)
        # A geometric play symbol stays clear at small sizes.
        ImageDraw.Draw(image).polygon(
            [(s(x + 16), s(y + 11)), (s(x + 29), s(y + 20)), (s(x + 16), s(y + 29))],
            fill=white,
        )

    def gear(x, y):
        # Draw the icon geometrically: the default UI font has no gear glyph.
        draw = ImageDraw.Draw(image)
        for index in range(8):
            angle = index * math.tau / 8
            x1, y1 = x + math.cos(angle) * 6, y + math.sin(angle) * 6
            x2, y2 = x + math.cos(angle) * 9, y + math.sin(angle) * 9
            draw.line((s(x1), s(y1), s(x2), s(y2)), fill=muted, width=s(2))
        draw.ellipse(box((x - 5, y - 5, x + 5, y + 5)), fill=panel, outline=muted, width=s(2))
        draw.ellipse(box((x - 1.5, y - 1.5, x + 1.5, y + 1.5)), fill=muted)

    def led(x, y):
        shape("ellipse", (x - 4, y - 4, x + 4, y + 4), fill=green, outline=green, glow=5)

    if style == "orbit":
        shape("rounded", (73, 26, 298, 92), radius=12)
        shape("ellipse", (2, 35, 114, 69), fill=(0, 0, 0, 0), width_px=2, glow=4)
        shape("ellipse", (14, 4, 94, 84), fill=(18, 12, 48, 250), radius=40, glow=8)
        emblem((27, 17, 81, 71))
        copy(112, 34)
        gear(278, 72)
        led(84, 7)
    elif style == "capsule":
        shape("rounded", (4, 14, 302, 90), radius=38)
        emblem((18, 26, 64, 72))
        copy(78, 28)
        action()
        gear(278, 51)
    elif style == "crystal":
        shape("polygon", [(0, 52), (28, 12), (278, 12), (306, 52), (278, 92), (28, 92)], glow=7)
        shape("polygon", [(50, 14), (84, 48), (50, 82), (16, 48)], fill=(33, 20, 68, 250), glow=7)
        emblem((29, 27, 71, 69), "diamond")
        copy(102, 28)
        action(207, 31)
        gear(278, 51)
    elif style == "halo":
        shape("rounded", (87, 24, 302, 88), radius=32)
        shape("ellipse", (10, 6, 90, 86), fill=(15, 10, 39, 255), width_px=2, glow=8)
        arc = ImageDraw.Draw(image)
        arc.arc(box((14, 10, 86, 82)), start=195, end=350, fill=_color(edge), width=s(4))
        arc.arc(box((14, 10, 86, 82)), start=15, end=128, fill=(103, 232, 249, 255), width=s(3))
        emblem((27, 23, 73, 69))
        copy(108, 33)
        gear(277, 55)
        led(79, 9)
    elif style == "comet":
        shape("rounded", (56, 24, 302, 88), radius=9)
        arc = ImageDraw.Draw(image)
        arc.arc(box((2, 2, 296, 92)), start=188, end=346, fill=_color(edge, 180), width=s(1))
        star = []
        for index in range(16):
            angle = -math.pi / 2 + index * math.pi / 8
            radius = 34 if index % 2 == 0 else 11
            star.append((38 + math.cos(angle) * radius, 48 + math.sin(angle) * radius))
        ImageDraw.Draw(image).polygon([tuple(s(v) for v in point) for point in star], fill=_color(edge))
        emblem((24, 34, 52, 62), "rounded", dark=True)
        copy(86, 30)
        action(210, 31)
        gear(278, 51)
    elif style == "nova":
        shape("rounded", (14, 12, 300, 92), radius=16)
        shape("rounded", (25, 20, 89, 84), fill=(29, 18, 63, 250), radius=12, glow=8)
        emblem((36, 29, 78, 71), "rounded")
        copy(108, 30)
        gear(278, 69)
        led(80, 13)

    _draw_animated_paths(image, _wide_outline_paths(style), accent, animation, phase, scale)
    resized = image.resize((width, height), Image.Resampling.LANCZOS)
    return flatten_mini_transparency(resized)
