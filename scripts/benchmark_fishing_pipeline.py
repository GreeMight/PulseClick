"""Measure full-HD Fishing detection without touching the desktop."""
from pathlib import Path
import sys
import tempfile
import time

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from pulseclick.fishing import ImageMatcher
from pulseclick.models import FishingTarget

with tempfile.TemporaryDirectory() as directory:
    rng = np.random.default_rng(20261206)
    template = Image.fromarray(rng.integers(20, 240, size=(70, 90, 3), dtype=np.uint8))
    path = Path(directory) / "benchmark.png"
    template.save(path)
    matcher = ImageMatcher([FishingTarget(path=str(path))])
    matcher.orb_enabled = False
    scene = Image.new("RGB", (1920, 1080), (20, 24, 28))
    resized = template.resize((120, 93), Image.Resampling.LANCZOS)
    scene.paste(resized, (1400, 600))
    for label, image in (("hit", scene), ("miss", Image.new("RGB", scene.size, (20, 24, 28)))):
        started = time.perf_counter()
        match = matcher.find(image, 90)
        elapsed = time.perf_counter() - started
        print(f"{label}: {elapsed:.3f}s, match={match is not None}")
