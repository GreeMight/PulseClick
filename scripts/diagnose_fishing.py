"""Compare template metrics on true and false scaled scenes."""
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import cv2
import numpy as np
from PIL import Image

from pulseclick.fishing import ImageMatcher
from pulseclick.models import FishingTarget


def best(screen, template, method):
    result = cv2.matchTemplate(screen, template, method)
    minimum, maximum, *_ = cv2.minMaxLoc(result)
    return 1 - minimum if method == cv2.TM_SQDIFF_NORMED else maximum


def scene_for(template, scale, location, screen_size):
    size = (round(template.width * scale), round(template.height * scale))
    resized = template.resize(size, Image.Resampling.LANCZOS)
    scene = Image.new("RGB", screen_size, (20, 24, 28))
    scene.paste(resized, location)
    return resized, scene


with tempfile.TemporaryDirectory() as temp:
    rng = np.random.default_rng(450)
    template = Image.fromarray(rng.integers(0, 256, size=(70, 90, 3), dtype=np.uint8))
    path = Path(temp) / "target.png"
    template.save(path)
    matcher = ImageMatcher([FishingTarget(path=str(path))])
    loaded = matcher._targets[0]
    for label, actual_scale, location, size in (
        ("large", 2.2, (70, 50), (360, 280)),
        ("small", 0.45, (110, 70), (320, 240)),
    ):
        resized, scene = scene_for(template, actual_scale, location, size)
        rgb = np.asarray(scene)
        gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
        print("\n", label, resized.size)
        rows = []
        for scale in matcher.COARSE_SCALES + (actual_scale,):
            variant = matcher._get_variant(loaded, scale)
            if variant.width > rgb.shape[1] or variant.height > rgb.shape[0]:
                continue
            rows.append((scale, (
                round(best(gray, variant.gray, cv2.TM_SQDIFF_NORMED), 4),
                round(best(rgb, variant.rgb, cv2.TM_SQDIFF_NORMED), 4),
                round(best(rgb, variant.rgb, cv2.TM_CCOEFF_NORMED), 4),
            )))
        print("scale: gray SQDIFF, RGB SQDIFF, RGB CCOEFF")
        for row in rows:
            print(row)
    unrelated = rng.integers(0, 256, size=(360, 400, 3), dtype=np.uint8)
    gray = cv2.cvtColor(unrelated, cv2.COLOR_RGB2GRAY)
    print("\nunrelated")
    for scale in matcher.COARSE_SCALES:
        variant = matcher._get_variant(loaded, scale)
        print(scale, (
            round(best(gray, variant.gray, cv2.TM_SQDIFF_NORMED), 4),
            round(best(unrelated, variant.rgb, cv2.TM_SQDIFF_NORMED), 4),
            round(best(unrelated, variant.rgb, cv2.TM_CCOEFF_NORMED), 4),
        ))
