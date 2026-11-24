"""Temporary Windows cursors with exact restoration of every standard shape."""
from __future__ import annotations

import hashlib
from pathlib import Path
import struct
import threading

from PIL import Image, ImageDraw

from .native import user32
from .storage import default_profile_path

OCR_NORMAL = 32512
OCR_IBEAM = 32513
OCR_WAIT = 32514
OCR_CROSS = 32515
OCR_UP = 32516
OCR_SIZENWSE = 32642
OCR_SIZENESW = 32643
OCR_SIZEWE = 32644
OCR_SIZENS = 32645
OCR_SIZEALL = 32646
OCR_NO = 32648
OCR_HAND = 32649
OCR_APPSTARTING = 32650
CURSOR_IDS = (
    OCR_NORMAL, OCR_IBEAM, OCR_WAIT, OCR_CROSS, OCR_UP,
    OCR_SIZENWSE, OCR_SIZENESW, OCR_SIZEWE, OCR_SIZENS,
    OCR_SIZEALL, OCR_NO, OCR_HAND, OCR_APPSTARTING,
)
SPI_SETCURSORS = 0x0057


def _draw_builtin(style: str, color: str, size: int) -> tuple[Image.Image, tuple[int, int]]:
    scale = 4
    side = size * scale
    image = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    width = max(3, scale * 2)
    if style == "crosshair":
        center = side // 2
        radius = int(side * 0.34)
        draw.ellipse((center - radius, center - radius, center + radius, center + radius),
                     outline=color, width=width)
        gap = int(side * 0.12)
        edge = int(side * 0.46)
        draw.line((center, center - edge, center, center - gap), fill=color, width=width)
        draw.line((center, center + gap, center, center + edge), fill=color, width=width)
        draw.line((center - edge, center, center - gap, center), fill=color, width=width)
        draw.line((center + gap, center, center + edge, center), fill=color, width=width)
        draw.ellipse((center - scale, center - scale, center + scale, center + scale), fill=color)
        hotspot = (size // 2, size // 2)
    elif style == "circle":
        pad = scale * 3
        draw.ellipse((pad, pad, side - pad - 1, side - pad - 1), fill=color,
                     outline="#FFFFFF", width=max(2, scale))
        hotspot = (size // 2, size // 2)
    elif style == "diamond":
        points = [(side // 2, scale * 2), (side - scale * 2, side // 2),
                  (side // 2, side - scale * 2), (scale * 2, side // 2)]
        draw.polygon(points, fill=color, outline="#FFFFFF")
        draw.line(points + [points[0]], fill="#FFFFFF", width=max(2, scale), joint="curve")
        hotspot = (size // 2, size // 2)
    else:
        points = [(side * 0.16, side * 0.08), (side * 0.18, side * 0.78),
                  (side * 0.38, side * 0.60), (side * 0.53, side * 0.91),
                  (side * 0.67, side * 0.84), (side * 0.53, side * 0.54),
                  (side * 0.82, side * 0.49)]
        points = [(round(x), round(y)) for x, y in points]
        draw.polygon(points, fill=color, outline="#FFFFFF")
        draw.line(points + [points[0]], fill="#FFFFFF", width=max(2, scale), joint="curve")
        hotspot = (max(0, round(size * 0.16)), max(0, round(size * 0.08)))
    return image.resize((size, size), Image.Resampling.LANCZOS), hotspot


def _write_cur(image: Image.Image, hotspot: tuple[int, int], path: Path) -> Path:
    """Write a 32-bit DIB .cur, including an AND mask for transparent pixels."""
    image = image.convert("RGBA")
    width, height = image.size
    pixels = image.load()
    xor = bytearray()
    mask = bytearray()
    mask_stride = ((width + 31) // 32) * 4
    for y in range(height - 1, -1, -1):
        mask_row = bytearray(mask_stride)
        for x in range(width):
            red, green, blue, alpha = pixels[x, y]
            xor.extend((blue, green, red, alpha))
            if alpha < 128:
                mask_row[x // 8] |= 0x80 >> (x % 8)
        mask.extend(mask_row)
    header = struct.pack(
        "<IIIHHIIIIII", 40, width, height * 2, 1, 32, 0,
        len(xor) + len(mask), 0, 0, 0, 0,
    )
    data = header + bytes(xor) + bytes(mask)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("wb") as stream:
        stream.write(struct.pack("<HHH", 0, 2, 1))
        stream.write(struct.pack(
            "<BBBBHHII", width if width < 256 else 0, height if height < 256 else 0,
            0, 0, int(hotspot[0]), int(hotspot[1]), len(data), 22,
        ))
        stream.write(data)
    return path


def cursor_visual(settings) -> tuple[Image.Image, tuple[int, int]]:
    """Return the same RGBA image and hotspot used by native and overlay cursors."""
    if settings.cursor_style == "custom":
        source = Path(settings.cursor_custom_path)
        if not source.is_file():
            raise FileNotFoundError("Custom cursor file is missing")
        with Image.open(source) as opened:
            image = opened.convert("RGBA")
            # Pillow exposes the hotspot of many .cur files. ANI readers usually
            # do not, so the safe fallback is the conventional top-left hotspot.
            hotspot = getattr(opened, "hotspot", None) or (0, 0)
        image.thumbnail((settings.cursor_size, settings.cursor_size), Image.Resampling.LANCZOS)
        canvas = Image.new("RGBA", (settings.cursor_size, settings.cursor_size), (0, 0, 0, 0))
        canvas.alpha_composite(image, ((settings.cursor_size - image.width) // 2,
                                      (settings.cursor_size - image.height) // 2))
        hotspot = (max(0, min(canvas.width - 1, int(hotspot[0]))),
                   max(0, min(canvas.height - 1, int(hotspot[1]))))
        return canvas, hotspot
    return _draw_builtin(settings.cursor_style, settings.cursor_color, settings.cursor_size)


def cursor_file(settings) -> Path:
    """Create or reuse a cursor file for the current appearance settings."""
    cache = default_profile_path().parent / "assets"
    if settings.cursor_style == "custom":
        source = Path(settings.cursor_custom_path)
        if not source.is_file():
            raise FileNotFoundError("Custom cursor file is missing")
        if source.suffix.lower() in {".cur", ".ani"}:
            return source
        canvas, hotspot = cursor_visual(settings)
        identity = f"{source.resolve()}|{source.stat().st_mtime_ns}|{settings.cursor_size}"
    else:
        canvas, hotspot = _draw_builtin(settings.cursor_style, settings.cursor_color, settings.cursor_size)
        identity = f"{settings.cursor_style}|{settings.cursor_color}|{settings.cursor_size}"
    target = cache / f"cursor-{hashlib.sha256(identity.encode('utf-8')).hexdigest()[:16]}.cur"
    if not target.exists():
        _write_cur(canvas, hotspot, target)
    return target


class CursorManager:
    """Replace every common Windows pointer and restore exact original copies."""

    def __init__(self) -> None:
        self._originals: dict[int, int] = {}
        self._custom: int | None = None
        self._active = False
        self._lock = threading.RLock()
        self.last_error = ""

    @property
    def active(self) -> bool:
        with self._lock:
            return self._active

    def apply(self, settings) -> bool:
        # The worker and Tk can request opposite states at the same time.
        # Serialize the whole replacement so no saved system cursor is lost.
        with self._lock:
            self.restore()
            if not settings.cursor_enabled:
                return True
            try:
                path = cursor_file(settings)
                custom = user32.LoadCursorFromFileW(str(path))
                if not custom:
                    raise OSError("LoadCursorFromFileW failed")
                self._custom = custom
                for cursor_id in CURSOR_IDS:
                    system_cursor = user32.LoadCursorW(None, cursor_id)
                    original = user32.CopyIcon(system_cursor) if system_cursor else 0
                    if not original:
                        raise OSError(f"CopyCursor failed for {cursor_id}")
                    replacement = user32.CopyIcon(custom)
                    if not replacement:
                        user32.DestroyCursor(original)
                        raise OSError(f"CopyCursor replacement failed for {cursor_id}")
                    if not user32.SetSystemCursor(replacement, cursor_id):
                        user32.DestroyCursor(replacement)
                        user32.DestroyCursor(original)
                        raise OSError(f"SetSystemCursor failed for {cursor_id}")
                    # SetSystemCursor owns and destroys the replacement on success.
                    self._originals[cursor_id] = original
                self._active = True
                user32.SetCursor(custom)
                self.last_error = ""
                return True
            except Exception as exc:
                self.last_error = str(exc) or exc.__class__.__name__
                self.restore()
                return False

    def restore(self) -> None:
        with self._lock:
            originals, self._originals = self._originals, {}
            custom, self._custom = self._custom, None
            self._active = False
            restore_failed = False
            for cursor_id, original in originals.items():
                if not original:
                    continue
                # A successful call also consumes the saved copy; do not destroy it twice.
                if not user32.SetSystemCursor(original, cursor_id):
                    user32.DestroyCursor(original)
                    restore_failed = True
            normal = user32.LoadCursorW(None, OCR_NORMAL)
            if normal:
                user32.SetCursor(normal)
            if custom:
                user32.DestroyCursor(custom)
            if restore_failed:
                user32.SystemParametersInfoW(SPI_SETCURSORS, 0, None, 0)

    def reset_to_system_scheme(self) -> None:
        """Recover the user's saved Windows scheme after an interrupted prior run."""
        with self._lock:
            self.restore()
            user32.SystemParametersInfoW(SPI_SETCURSORS, 0, None, 0)
            normal = user32.LoadCursorW(None, OCR_NORMAL)
            if normal:
                user32.SetCursor(normal)
