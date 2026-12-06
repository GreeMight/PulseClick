"""Virtual-screen image detection for the Fishing mode."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
import math
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageGrab

from .models import FishingTarget
from .native import user32

# Leave enough CPU capacity for desktop input and the Tk event loop.
cv2.setNumThreads(2)


@dataclass(frozen=True)
class FishingMatch:
    target_id: str
    name: str
    confidence: float
    x: int
    y: int
    width: int
    height: int
    scale: float = 1.0
    click_ratio_x: float = 0.5
    click_ratio_y: float = 0.5

    @property
    def center(self) -> tuple[int, int]:
        # Transparent, irregular images are clicked on their visible centroid,
        # not on an empty corner of their rectangular bounding box.
        offset_x = max(0, min(self.width - 1, round(self.width * self.click_ratio_x)))
        offset_y = max(0, min(self.height - 1, round(self.height * self.click_ratio_y)))
        return self.x + offset_x, self.y + offset_y


@dataclass(frozen=True)
class _TemplateVariant:
    scale: float
    width: int
    height: int
    rgb: np.ndarray
    gray: np.ndarray
    alpha: np.ndarray | None


@dataclass(frozen=True)
class _LoadedTarget:
    target: FishingTarget
    rgb: np.ndarray
    gray: np.ndarray
    alpha: np.ndarray | None
    scales: tuple[float, ...]
    variants: dict[float, _TemplateVariant]
    click_ratio_x: float = 0.5
    click_ratio_y: float = 0.5


class ImageMatcher:
    """Match transparent and differently scaled fragments without weak guesses."""

    # Small screenshots of large controls and enlarged high-DPI fragments are
    # both supported. Variants are created lazily to keep memory use bounded.
    COARSE_SCALES = (
        0.1, 0.15, 0.22, 0.3, 0.4, 0.5, 0.65, 0.8, 1.0,
        1.2, 1.5, 1.85, 2.25, 2.7, 3.25, 3.9, 4.6, 5.0,
    )

    def __init__(self, targets: list[FishingTarget]) -> None:
        enabled = [target for target in targets if target.enabled][:5]
        if not enabled:
            raise ValueError("Нет включённых изображений для поиска.")
        self._targets: list[_LoadedTarget] = []
        for target in enabled:
            path = Path(target.path)
            with Image.open(path) as opened:
                rgba = opened.convert("RGBA")
                # Transparent padding carries no visual information and otherwise
                # prevents a template from fitting around the actual object.
                alpha_box = rgba.getchannel("A").getbbox()
                if alpha_box is None:
                    raise ValueError(f"Изображение полностью прозрачное: {path.name}")
                rgba = rgba.crop(alpha_box)
                if rgba.width < 2 or rgba.height < 2:
                    raise ValueError(f"Изображение слишком маленькое: {path.name}")
                pixels = np.array(rgba, dtype=np.uint8)
            rgb = pixels[:, :, :3].copy()
            gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
            alpha = pixels[:, :, 3]
            mask = alpha if int(alpha.min()) < 250 else None
            click_ratio_x = click_ratio_y = 0.5
            if mask is not None:
                visible_y, visible_x = np.nonzero(mask >= 128)
                if len(visible_x):
                    # The mathematical centroid of an L/U-shaped object may be
                    # transparent. Snap it to the nearest visible pixel so the
                    # resulting click always lands on the actual control.
                    center_x = float(visible_x.mean())
                    center_y = float(visible_y.mean())
                    nearest = int(np.argmin(
                        (visible_x.astype(np.float64) - center_x) ** 2
                        + (visible_y.astype(np.float64) - center_y) ** 2
                    ))
                    click_ratio_x = float(visible_x[nearest]) / rgba.width
                    click_ratio_y = float(visible_y[nearest]) / rgba.height
            loaded = _LoadedTarget(
                target, rgb, gray, mask, self.COARSE_SCALES, {},
                click_ratio_x, click_ratio_y,
            )
            # The original size is by far the most common and is always ready.
            self._get_variant(loaded, 1.0)
            self._targets.append(loaded)

    @staticmethod
    def _best_result(result: np.ndarray, method: int) -> tuple[float, tuple[int, int]]:
        minimum, maximum, minimum_location, maximum_location = cv2.minMaxLoc(result)
        if method == cv2.TM_SQDIFF_NORMED:
            score, location = 1.0 - float(minimum), minimum_location
        else:
            score, location = float(maximum), maximum_location
        return score, location

    @staticmethod
    def _resize(pixels: np.ndarray, width: int, height: int) -> np.ndarray:
        interpolation = cv2.INTER_AREA if width < pixels.shape[1] or height < pixels.shape[0] else cv2.INTER_CUBIC
        return cv2.resize(pixels, (width, height), interpolation=interpolation)

    def _get_variant(self, loaded: _LoadedTarget, scale: float) -> _TemplateVariant:
        key = round(float(scale), 4)
        cached = loaded.variants.get(key)
        if cached is not None:
            return cached
        original_height, original_width = loaded.rgb.shape[:2]
        width = max(2, round(original_width * scale))
        height = max(2, round(original_height * scale))
        # Very small neighboring scales often produce identical dimensions.
        for variant in loaded.variants.values():
            if (variant.width, variant.height) == (width, height):
                loaded.variants[key] = variant
                return variant
        if scale == 1.0:
            rgb, gray, alpha = loaded.rgb, loaded.gray, loaded.alpha
        else:
            rgb = self._resize(loaded.rgb, width, height)
            gray = self._resize(loaded.gray, width, height)
            alpha = self._resize(loaded.alpha, width, height) if loaded.alpha is not None else None
        variant = _TemplateVariant(scale, width, height, rgb, gray, alpha)
        loaded.variants[key] = variant
        return variant

    @staticmethod
    def _color_confidence(
        screen_rgb: np.ndarray, template_rgb: np.ndarray, alpha: np.ndarray | None,
        location: tuple[int, int], width: int, height: int,
    ) -> float:
        x, y = location
        roi = screen_rgb[y:y + height, x:x + width]
        difference = np.abs(roi.astype(np.int16) - template_rgb.astype(np.int16)).mean(axis=2)
        if alpha is not None:
            visible = alpha >= 32
            if np.any(visible):
                difference = difference[visible]
        similarity = 1.0 - float(np.mean(difference)) / 255.0
        # Correlation alone can prefer a similarly textured but differently
        # colored control. An independent color check vetoes that weak guess,
        # while still allowing reasonable brightness/contrast changes in games.
        return max(0.0, min(1.0, 0.5 + similarity * 0.5))

    def _match_at_scale(
        self, screen_rgb: np.ndarray, loaded: _LoadedTarget, scale: float,
    ) -> FishingMatch | None:
        original_height, original_width = loaded.rgb.shape[:2]
        expected_width = max(2, round(original_width * scale))
        expected_height = max(2, round(original_height * scale))
        if expected_width > screen_rgb.shape[1] or expected_height > screen_rgb.shape[0]:
            return None
        variant = self._get_variant(loaded, scale)
        width, height = variant.width, variant.height
        rgb, gray, alpha = variant.rgb, variant.gray, variant.alpha
        if alpha is not None:
            # OpenCV supports an 8-bit mask for SQDIFF/CCORR_NORMED. Transparent
            # pixels are excluded instead of being compared against black.
            method = cv2.TM_SQDIFF_NORMED
            result = cv2.matchTemplate(screen_rgb, rgb, method, mask=alpha)
        elif float(gray.std()) >= 0.001 and width * height > 144:
            # Correlation is selective on normal fragments, but becomes unstable
            # when only a few resampled pixels remain. Small opaque templates use
            # normalized pixel differences plus the independent color veto below.
            method = cv2.TM_CCOEFF_NORMED
            result = cv2.matchTemplate(screen_rgb, rgb, method)
        else:
            method = cv2.TM_SQDIFF_NORMED
            result = cv2.matchTemplate(screen_rgb, rgb, method)
        score, location = self._best_result(result, method)
        if not math.isfinite(score):
            return None
        color_confidence = self._color_confidence(screen_rgb, rgb, alpha, location, width, height)
        confidence = max(0.0, min(1.0, min(score, color_confidence)))
        return FishingMatch(
            target_id=loaded.target.id,
            name=loaded.target.name or Path(loaded.target.path).name,
            confidence=confidence,
            x=int(location[0]), y=int(location[1]), width=width, height=height,
            scale=float(variant.scale),
            click_ratio_x=loaded.click_ratio_x, click_ratio_y=loaded.click_ratio_y,
        )

    @staticmethod
    def _better(best: FishingMatch | None, candidate: FishingMatch | None) -> FishingMatch | None:
        if candidate is not None and (best is None or candidate.confidence > best.confidence):
            return candidate
        return best

    def find(
        self, screenshot: Image.Image, confidence: int,
        should_stop: Callable[[], bool] | None = None,
    ) -> FishingMatch | None:
        screen_rgb = np.asarray(screenshot.convert("RGB"), dtype=np.uint8)
        threshold = max(50, min(99, int(confidence))) / 100.0
        stopped = should_stop or (lambda: False)
        best: FishingMatch | None = None
        for loaded in self._targets:
            if stopped():
                return None
            candidate = self._match_at_scale(screen_rgb, loaded, 1.0)
            best = self._better(best, candidate)
        if best is not None and best.confidence >= threshold:
            return best

        for loaded in self._targets:
            matches: dict[float, FishingMatch] = {}

            def evaluate(scale: float) -> FishingMatch | None:
                key = round(scale, 5)
                if key not in matches:
                    candidate = self._match_at_scale(screen_rgb, loaded, key)
                    if candidate is not None:
                        matches[key] = candidate
                return matches.get(key)

            for scale in loaded.scales:
                if stopped():
                    return None
                candidate = evaluate(scale)
                if candidate is not None and candidate.confidence >= max(threshold, 0.999):
                    return candidate
            if not matches:
                continue
            ranked = sorted(matches, key=lambda scale: matches[scale].confidence, reverse=True)
            local_peaks = []
            for index, scale in enumerate(loaded.scales):
                if scale not in matches:
                    continue
                score = matches[scale].confidence
                previous = (
                    matches[loaded.scales[index - 1]].confidence
                    if index > 0 and loaded.scales[index - 1] in matches else -1.0
                )
                following = (
                    matches[loaded.scales[index + 1]].confidence
                    if index + 1 < len(loaded.scales) and loaded.scales[index + 1] in matches else -1.0
                )
                if score >= previous and score >= following:
                    local_peaks.append(scale)
            # A tiny false correlation can outrank the correct neighborhood.
            # Local scale peaks preserve the latter for refinement.
            seeds = sorted(set(ranked[:3] + local_peaks), key=lambda scale: matches[scale].confidence, reverse=True)[:8]
            # Refine promising neighborhoods with pixel-aware absolute steps.
            # This covers intermediate sizes without a huge global scale grid.
            for seed in seeds:
                seed_index = min(
                    range(len(loaded.scales)),
                    key=lambda index: abs(loaded.scales[index] - seed),
                )
                lower = loaded.scales[max(0, seed_index - 1)]
                upper = loaded.scales[min(len(loaded.scales) - 1, seed_index + 1)]
                evaluated = {seed: matches[seed]}
                for offset in (-0.15, -0.1, -0.05, 0.05, 0.1, 0.15):
                    if stopped():
                        return None
                    scale = seed + offset
                    if lower <= scale <= upper:
                        candidate = evaluate(scale)
                        if candidate is not None:
                            evaluated[scale] = candidate
                            if candidate.confidence >= max(threshold, 0.999):
                                return candidate
                for step in (0.025, 0.01):
                    center = max(evaluated, key=lambda scale: evaluated[scale].confidence)
                    for scale in (center - step, center + step):
                        if stopped():
                            return None
                        if lower <= scale <= upper:
                            candidate = evaluate(scale)
                            if candidate is not None:
                                evaluated[scale] = candidate
                                if candidate.confidence >= max(threshold, 0.999):
                                    return candidate
            eligible = sorted(
                (match for match in matches.values() if match.confidence >= threshold),
                key=lambda match: match.confidence, reverse=True,
            )
            local_best = None
            for candidate in eligible:
                center_x, center_y = candidate.center
                area = candidate.width * candidate.height
                contained_by_larger = any(
                    other is not candidate
                    and other.width * other.height >= area * 1.2
                    and other.confidence >= candidate.confidence - 0.08
                    and other.x <= center_x < other.x + other.width
                    and other.y <= center_y < other.y + other.height
                    for other in eligible
                )
                if not contained_by_larger:
                    local_best = candidate
                    break
            # A tiny resampled patch can resemble a subregion of the real control.
            # Prefer a similarly confident larger match that spatially contains it.
            if local_best is None:
                local_best = max(matches.values(), key=lambda match: match.confidence)
            best = self._better(best, local_best)
        return best if best is not None and best.confidence >= threshold else None


def capture_virtual_screen() -> tuple[Image.Image, tuple[int, int]]:
    """Capture all monitors in physical pixels, including negative coordinates."""
    left = int(user32.GetSystemMetrics(76))
    top = int(user32.GetSystemMetrics(77))
    width = int(user32.GetSystemMetrics(78))
    height = int(user32.GetSystemMetrics(79))
    if width <= 0 or height <= 0:
        raise OSError("Не удалось определить размер виртуального экрана.")
    screenshot = ImageGrab.grab(
        bbox=(left, top, left + width, top + height), all_screens=True,
    )
    return screenshot, (left, top)
