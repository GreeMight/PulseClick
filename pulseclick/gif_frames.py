"""Safe, bounded GIF decoding for the mini widget."""
from __future__ import annotations

from bisect import bisect_right
from pathlib import Path

from PIL import Image, ImageSequence

MAX_GIF_DURATION_MS = 5000
MAX_GIF_FRAMES = 60
DEFAULT_GIF_FRAME_MS = 100


class GifTooLongError(ValueError):
    def __init__(self, duration_ms: int) -> None:
        self.duration_ms = duration_ms
        super().__init__(f"GIF duration {duration_ms} ms exceeds {MAX_GIF_DURATION_MS} ms")


def sample_gif_timeline(
    frames: list[Image.Image], durations: list[int], limit: int = MAX_GIF_FRAMES,
) -> tuple[list[Image.Image], list[int]]:
    """Uniformly sample a timeline while preserving its exact total duration."""
    if len(frames) != len(durations) or not frames:
        raise ValueError("GIF frames and durations must be non-empty and aligned")
    if len(frames) <= limit:
        return frames, durations
    total = sum(durations)
    starts = []
    elapsed = 0
    for duration in durations:
        starts.append(elapsed)
        elapsed += duration
    edges = [round(index * total / limit) for index in range(limit + 1)]
    sampled_frames = []
    sampled_durations = []
    for index in range(limit):
        start, end = edges[index], edges[index + 1]
        source_index = max(0, bisect_right(starts, start) - 1)
        sampled_frames.append(frames[source_index])
        sampled_durations.append(end - start)
    return sampled_frames, sampled_durations


def load_mini_image_frames(path: str | Path) -> tuple[list[Image.Image], list[int]]:
    """Return RGBA frames and GIF timing; static images have an empty timing list."""
    with Image.open(path) as source:
        if source.format != "GIF" or not getattr(source, "is_animated", False):
            return [source.convert("RGBA").copy()], []
        frames = []
        durations = []
        for frame in ImageSequence.Iterator(source):
            # Pillow seeks through the GIF disposal state before yielding the
            # next frame, so this copy is the fully composited canvas.
            frames.append(frame.convert("RGBA").copy())
            duration = int(frame.info.get("duration", source.info.get("duration", 0)) or 0)
            durations.append(duration if duration > 0 else DEFAULT_GIF_FRAME_MS)
        total = sum(durations)
        if total > MAX_GIF_DURATION_MS:
            raise GifTooLongError(total)
        return sample_gif_timeline(frames, durations)
