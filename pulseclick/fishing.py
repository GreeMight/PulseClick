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

Region = tuple[int, int, int, int]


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
    group_id: str = ""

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
    edges: np.ndarray


@dataclass(frozen=True)
class _LoadedTarget:
    target: FishingTarget
    rgb: np.ndarray
    gray: np.ndarray
    alpha: np.ndarray | None
    scales: tuple[float, ...]
    variants: dict[float, _TemplateVariant]
    color_hist: np.ndarray | None
    color_channels: tuple[int, ...]
    color_ranges: tuple[float, ...]
    orb_keypoints: tuple
    orb_descriptors: np.ndarray | None
    click_ratio_x: float = 0.5
    click_ratio_y: float = 0.5


class ImageMatcher:
    """Color candidates, contour/template checks and an ORB safety net."""

    COARSE_SCALES = (
        0.1, 0.15, 0.22, 0.3, 0.4, 0.5, 0.65, 0.8, 1.0,
        1.2, 1.5, 1.85, 2.25, 2.7, 3.25, 3.9, 4.6, 5.0,
    )

    def __init__(self, targets: list[FishingTarget]) -> None:
        enabled: list[FishingTarget] = []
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
            enabled.append(target)
        if not enabled:
            raise ValueError("Нет включённых изображений для поиска.")

        self.brightness_tolerance = 35
        self.orb_enabled = True
        self._orb = cv2.ORB_create(
            nfeatures=1400, scaleFactor=1.15, nlevels=8,
            edgeThreshold=12, fastThreshold=12,
        )
        self._descriptor_matcher = cv2.BFMatcher(cv2.NORM_HAMMING)
        self._targets: list[_LoadedTarget] = []
        for target in enabled:
            path = Path(target.path)
            with Image.open(path) as opened:
                rgba = opened.convert("RGBA")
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
                    center_x = float(visible_x.mean())
                    center_y = float(visible_y.mean())
                    nearest = int(np.argmin(
                        (visible_x.astype(np.float64) - center_x) ** 2
                        + (visible_y.astype(np.float64) - center_y) ** 2
                    ))
                    click_ratio_x = float(visible_x[nearest]) / rgba.width
                    click_ratio_y = float(visible_y[nearest]) / rgba.height

            visible_mask = np.full(gray.shape, 255, dtype=np.uint8)
            if mask is not None:
                visible_mask = np.where(mask >= 128, 255, 0).astype(np.uint8)
            hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)
            colored_mask = cv2.bitwise_and(
                visible_mask, visible_mask,
                mask=np.where((hsv[:, :, 1] >= 42) & (hsv[:, :, 2] >= 25), 255, 0).astype(np.uint8),
            )
            visible_count = max(1, cv2.countNonZero(visible_mask))
            if cv2.countNonZero(colored_mask) >= max(8, visible_count // 20):
                color_hist = cv2.calcHist(
                    [hsv], [0, 1], colored_mask, [24, 16], [0, 180, 0, 256],
                )
                color_channels = (0, 1)
                color_ranges = (0.0, 180.0, 0.0, 256.0)
            elif float(gray.std()) >= 1.0:
                # Hue is unstable on gray objects. A smoothed brightness index
                # still supplies candidates; final chromaticity checks veto guesses.
                color_hist = cv2.calcHist([hsv], [2], visible_mask, [32], [0, 256])
                color_channels = (2,)
                color_ranges = (0.0, 256.0)
            else:
                color_hist = None
                color_channels = ()
                color_ranges = ()
            if color_hist is not None:
                maximum = float(color_hist.max())
                color_hist = color_hist / maximum if maximum > 0 else None

            orb_mask = visible_mask if mask is not None else None
            orb_keypoints, orb_descriptors = self._orb.detectAndCompute(gray, orb_mask)
            loaded = _LoadedTarget(
                target, rgb, gray, mask, self.COARSE_SCALES, {},
                color_hist, color_channels, color_ranges,
                tuple(orb_keypoints or ()), orb_descriptors,
                click_ratio_x, click_ratio_y,
            )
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
        edges = cv2.Canny(gray, 55, 145)
        if alpha is not None:
            edges = cv2.bitwise_and(edges, np.where(alpha >= 96, 255, 0).astype(np.uint8))
        variant = _TemplateVariant(scale, width, height, rgb, gray, alpha, edges)
        loaded.variants[key] = variant
        return variant

    @staticmethod
    def _merge_regions(regions: list[Region], bounds: tuple[int, int]) -> list[Region]:
        merged = list(regions)
        changed = True
        while changed:
            changed = False
            result: list[Region] = []
            while merged:
                current = merged.pop()
                for index, other in enumerate(result):
                    left = max(current[0], other[0])
                    top = max(current[1], other[1])
                    right = min(current[2], other[2])
                    bottom = min(current[3], other[3])
                    if right >= left and bottom >= top:
                        current = (
                            min(current[0], other[0]), min(current[1], other[1]),
                            max(current[2], other[2]), max(current[3], other[3]),
                        )
                        result.pop(index)
                        changed = True
                        break
                result.append(current)
            merged = result
        width, height = bounds
        return [
            (max(0, x0), max(0, y0), min(width, x1), min(height, y1))
            for x0, y0, x1, y1 in merged if x1 > x0 and y1 > y0
        ]

    def _candidate_regions(self, screen_rgb: np.ndarray, loaded: _LoadedTarget) -> list[Region]:
        """Generate a small set of color-supported areas before template work."""
        screen_height, screen_width = screen_rgb.shape[:2]
        full = (0, 0, screen_width, screen_height)
        if loaded.color_hist is None:
            return [full]
        screen_hsv = cv2.cvtColor(screen_rgb, cv2.COLOR_RGB2HSV)
        back_projection = cv2.calcBackProject(
            [screen_hsv], list(loaded.color_channels), loaded.color_hist,
            list(loaded.color_ranges), 1.0,
        )
        mask = np.where(back_projection >= 0.075, 255, 0).astype(np.uint8)
        if loaded.color_channels == (2,) and self.brightness_tolerance > 20:
            # Broaden only the candidate stage under changing illumination; the
            # independent final color score remains strict.
            radius = min(9, 1 + self.brightness_tolerance // 20)
            mask = cv2.dilate(mask, np.ones((radius, radius), np.uint8))
        minor = max(2, min(loaded.rgb.shape[:2]))
        kernel_size = max(3, min(21, int(minor * 0.18) | 1))
        kernel = np.ones((kernel_size, kernel_size), np.uint8)
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)
        mask = cv2.dilate(mask, np.ones((3, 3), np.uint8), iterations=1)
        if cv2.countNonZero(mask) > screen_width * screen_height * 0.72:
            return [full]
        count, _labels, stats, _centroids = cv2.connectedComponentsWithStats(mask, 8)
        minimum_area = max(5, int(loaded.rgb.shape[0] * loaded.rgb.shape[1] * 0.0015))
        candidates = []
        margin_x = max(8, round(loaded.rgb.shape[1] * 0.45))
        margin_y = max(8, round(loaded.rgb.shape[0] * 0.45))
        for label in range(1, count):
            x, y, width, height, area = (int(value) for value in stats[label])
            if area < minimum_area:
                continue
            candidates.append((
                float(area), x - margin_x, y - margin_y,
                x + width + margin_x, y + height + margin_y,
            ))
        if not candidates:
            # Strong resampling of a tiny patch can erase its original color
            # bins. For larger templates an empty color index is a useful veto:
            # never turn a clear miss into a multi-second full-scale scan.
            if loaded.rgb.shape[0] * loaded.rgb.shape[1] <= 2500:
                return [full]
            return []
        candidates.sort(reverse=True)
        regions = self._merge_regions(
            [candidate[1:] for candidate in candidates[:8]], (screen_width, screen_height),
        )
        return regions[:5]

    def _color_confidence(
        self, screen_rgb: np.ndarray, template_rgb: np.ndarray, alpha: np.ndarray | None,
        location: tuple[int, int], width: int, height: int,
    ) -> float:
        x, y = location
        roi = screen_rgb[y:y + height, x:x + width].astype(np.float32)
        template = template_rgb.astype(np.float32)
        visible = np.ones(template.shape[:2], dtype=bool)
        if alpha is not None:
            visible = alpha >= 32
            if not np.any(visible):
                visible[:] = True
        screen_luma = roi.mean(axis=2)
        template_luma = template.mean(axis=2)
        # A global/local lighting shift is estimated from the candidate itself,
        # not by blindly widening every RGB channel.
        shift = float(np.median((screen_luma - template_luma)[visible]))
        corrected = np.clip(template + shift, 0, 255)
        value_difference = np.abs(roi - corrected).mean(axis=2)
        screen_sum = roi.sum(axis=2, keepdims=True) + 1.0
        template_sum = corrected.sum(axis=2, keepdims=True) + 1.0
        chroma_difference = np.abs(
            roi / screen_sum - corrected / template_sum,
        ).mean(axis=2) * 255.0
        tolerance = max(0, min(100, self.brightness_tolerance)) * 0.12
        value_difference = np.maximum(0.0, value_difference - tolerance)
        difference = value_difference * 0.72 + chroma_difference * 0.28
        similarity = 1.0 - float(np.mean(difference[visible])) / 255.0
        return max(0.0, min(1.0, 0.5 + similarity * 0.5))

    @staticmethod
    def _contour_confidence(
        screen_gray: np.ndarray, variant: _TemplateVariant, location: tuple[int, int],
    ) -> float:
        template_edges = variant.edges
        # Canny contours on tiny resampled patches are unstable and otherwise
        # reward a smaller false submatch over the correct object.
        if (variant.width * variant.height < 144 or min(variant.width, variant.height) < 12
                or cv2.countNonZero(template_edges) < 6):
            return 1.0
        x, y = location
        roi = screen_gray[y:y + variant.height, x:x + variant.width]
        screen_edges = cv2.Canny(roi, 55, 145)
        if variant.alpha is not None:
            screen_edges = cv2.bitwise_and(
                screen_edges, np.where(variant.alpha >= 96, 255, 0).astype(np.uint8),
            )
        if cv2.countNonZero(screen_edges) < 3:
            return 0.0
        tolerance = max(1.5, min(4.0, min(variant.width, variant.height) * 0.055))
        distance_to_screen = cv2.distanceTransform(
            np.where(screen_edges > 0, 0, 255).astype(np.uint8), cv2.DIST_L2, 3,
        )
        precision = float(np.mean(distance_to_screen[template_edges > 0] <= tolerance))
        distance_to_template = cv2.distanceTransform(
            np.where(template_edges > 0, 0, 255).astype(np.uint8), cv2.DIST_L2, 3,
        )
        recall = float(np.mean(distance_to_template[screen_edges > 0] <= tolerance))
        return max(0.0, min(1.0, precision * 0.7 + recall * 0.3))

    def _match_at_scale(
        self, screen_rgb: np.ndarray, loaded: _LoadedTarget, scale: float,
        region: Region | None = None,
    ) -> FishingMatch | None:
        if region is None:
            region = (0, 0, screen_rgb.shape[1], screen_rgb.shape[0])
        region_x, region_y, right, bottom = region
        search_rgb = screen_rgb[region_y:bottom, region_x:right]
        original_height, original_width = loaded.rgb.shape[:2]
        expected_width = max(2, round(original_width * scale))
        expected_height = max(2, round(original_height * scale))
        if (search_rgb.size == 0 or expected_width > search_rgb.shape[1]
                or expected_height > search_rgb.shape[0]):
            return None
        variant = self._get_variant(loaded, scale)
        width, height = variant.width, variant.height
        rgb, gray, alpha = variant.rgb, variant.gray, variant.alpha
        if alpha is not None:
            method = cv2.TM_SQDIFF_NORMED
            result = cv2.matchTemplate(search_rgb, rgb, method, mask=alpha)
        elif float(gray.std()) >= 0.001 and width * height > 144:
            method = cv2.TM_CCOEFF_NORMED
            result = cv2.matchTemplate(search_rgb, rgb, method)
        else:
            method = cv2.TM_SQDIFF_NORMED
            result = cv2.matchTemplate(search_rgb, rgb, method)
        score, location = self._best_result(result, method)
        if not math.isfinite(score):
            return None
        color_confidence = self._color_confidence(
            search_rgb, rgb, alpha, location, width, height,
        )
        search_gray = cv2.cvtColor(search_rgb, cv2.COLOR_RGB2GRAY)
        contour_confidence = self._contour_confidence(search_gray, variant, location)
        # Contours are a real veto, not a bonus that can rescue a weak template.
        contour_cap = 0.7 + contour_confidence * 0.3
        confidence = max(0.0, min(1.0, min(score, color_confidence, contour_cap)))
        return FishingMatch(
            target_id=loaded.target.id,
            name=loaded.target.name or Path(loaded.target.path).name,
            confidence=confidence,
            x=region_x + int(location[0]), y=region_y + int(location[1]),
            width=width, height=height, scale=float(variant.scale),
            click_ratio_x=loaded.click_ratio_x, click_ratio_y=loaded.click_ratio_y,
            group_id=loaded.target.group_id,
        )

    @staticmethod
    def _better(best: FishingMatch | None, candidate: FishingMatch | None) -> FishingMatch | None:
        if candidate is not None and (best is None or candidate.confidence > best.confidence):
            return candidate
        return best

    def _match_regions_at_scale(
        self, screen_rgb: np.ndarray, loaded: _LoadedTarget, scale: float,
        regions: list[Region], stopped: Callable[[], bool],
    ) -> FishingMatch | None:
        best = None
        for region in regions:
            if stopped():
                return None
            best = self._better(best, self._match_at_scale(screen_rgb, loaded, scale, region))
        return best

    def _orb_fallback(
        self, screen_rgb: np.ndarray, threshold: float, stopped: Callable[[], bool],
    ) -> FishingMatch | None:
        """Use geometrically verified local features only after template failure."""
        if not self.orb_enabled:
            return None
        gray = cv2.cvtColor(screen_rgb, cv2.COLOR_RGB2GRAY)
        screen_keypoints, screen_descriptors = self._orb.detectAndCompute(gray, None)
        if screen_descriptors is None or len(screen_keypoints) < 8:
            return None
        screen_points = np.float32([point.pt for point in screen_keypoints])
        best = None
        for loaded in self._targets:
            if stopped():
                return None
            if loaded.orb_descriptors is None or len(loaded.orb_keypoints) < 8:
                continue
            pairs = self._descriptor_matcher.knnMatch(
                loaded.orb_descriptors, screen_descriptors, k=2,
            )
            good = [
                first for first, second in pairs
                if first.distance < 0.78 * second.distance and first.distance <= 70
            ]
            if len(good) < 8:
                continue
            template_points = np.float32([
                loaded.orb_keypoints[item.queryIdx].pt for item in good
            ])
            matched_screen_points = np.float32([
                screen_points[item.trainIdx] for item in good
            ])
            homography, inlier_mask = cv2.findHomography(
                template_points, matched_screen_points, cv2.RANSAC, 4.0,
            )
            if homography is None or inlier_mask is None:
                continue
            inliers = int(inlier_mask.sum())
            inlier_ratio = inliers / len(good)
            if inliers < 8 or inlier_ratio < 0.38:
                continue
            height, width = loaded.gray.shape
            corners = np.float32([[0, 0], [width, 0], [width, height], [0, height]])
            projected = cv2.perspectiveTransform(corners.reshape(-1, 1, 2), homography).reshape(-1, 2)
            if not np.isfinite(projected).all():
                continue
            x0, y0 = np.floor(projected.min(axis=0)).astype(int)
            x1, y1 = np.ceil(projected.max(axis=0)).astype(int)
            match_width, match_height = int(x1 - x0), int(y1 - y0)
            if match_width < 3 or match_height < 3:
                continue
            scale_x, scale_y = match_width / width, match_height / height
            if not (0.08 <= scale_x <= 5.2 and 0.08 <= scale_y <= 5.2):
                continue
            if max(scale_x, scale_y) / max(0.001, min(scale_x, scale_y)) > 1.3:
                continue
            if x1 <= 0 or y1 <= 0 or x0 >= screen_rgb.shape[1] or y0 >= screen_rgb.shape[0]:
                continue
            clipped_x0, clipped_y0 = max(0, int(x0)), max(0, int(y0))
            clipped_x1 = min(screen_rgb.shape[1], int(x1))
            clipped_y1 = min(screen_rgb.shape[0], int(y1))
            clipped_width, clipped_height = clipped_x1 - clipped_x0, clipped_y1 - clipped_y0
            if clipped_width < 3 or clipped_height < 3:
                continue
            resized_rgb = self._resize(loaded.rgb, clipped_width, clipped_height)
            resized_alpha = (
                self._resize(loaded.alpha, clipped_width, clipped_height)
                if loaded.alpha is not None else None
            )
            color = self._color_confidence(
                screen_rgb, resized_rgb, resized_alpha,
                (clipped_x0, clipped_y0), clipped_width, clipped_height,
            )
            orb_score = min(0.995, 0.5 + inliers * 0.025 + inlier_ratio * 0.25)
            confidence = min(orb_score, color)
            if confidence < threshold:
                continue
            center_source = np.float32([[
                width * loaded.click_ratio_x, height * loaded.click_ratio_y,
            ]]).reshape(-1, 1, 2)
            projected_center = cv2.perspectiveTransform(center_source, homography).reshape(2)
            click_x = float(projected_center[0] - clipped_x0) / max(1, clipped_width)
            click_y = float(projected_center[1] - clipped_y0) / max(1, clipped_height)
            best = self._better(best, FishingMatch(
                target_id=loaded.target.id,
                name=loaded.target.name or Path(loaded.target.path).name,
                confidence=confidence, x=clipped_x0, y=clipped_y0,
                width=clipped_width, height=clipped_height,
                scale=(scale_x + scale_y) * 0.5,
                click_ratio_x=click_x, click_ratio_y=click_y,
                group_id=loaded.target.group_id,
            ))
        return best

    def find(
        self, screenshot: Image.Image, confidence: int,
        should_stop: Callable[[], bool] | None = None,
    ) -> FishingMatch | None:
        screen_rgb = np.asarray(screenshot.convert("RGB"), dtype=np.uint8)
        threshold = max(50, min(99, int(confidence))) / 100.0
        stopped = should_stop or (lambda: False)
        best: FishingMatch | None = None
        region_map: dict[str, list[Region]] = {}
        for loaded in self._targets:
            if stopped():
                return None
            regions = self._candidate_regions(screen_rgb, loaded)
            region_map[loaded.target.id] = regions
            candidate = self._match_regions_at_scale(
                screen_rgb, loaded, 1.0, regions, stopped,
            )
            best = self._better(best, candidate)
        if best is not None and best.confidence >= threshold:
            return best

        for loaded in self._targets:
            regions = region_map[loaded.target.id]
            if not regions:
                continue
            matches: dict[float, FishingMatch] = {}

            def evaluate(scale: float) -> FishingMatch | None:
                key = round(scale, 5)
                if key not in matches:
                    candidate = self._match_regions_at_scale(
                        screen_rgb, loaded, key, regions, stopped,
                    )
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
            seeds = sorted(
                set(ranked[:3] + local_peaks),
                key=lambda scale: matches[scale].confidence, reverse=True,
            )[:8]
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
            if local_best is None and matches:
                local_best = max(matches.values(), key=lambda match: match.confidence)
            best = self._better(best, local_best)
        if best is not None and best.confidence >= threshold:
            return best
        if stopped():
            return None
        return self._orb_fallback(screen_rgb, threshold, stopped)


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
