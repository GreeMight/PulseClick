"""Create the transparent violet-to-cyan PulseClick header star."""
from pathlib import Path
import math

from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
SIZE = 256
SCALE = 4
SIDE = SIZE * SCALE
CENTER = SIDE / 2
points = []
for index in range(10):
    angle = -math.pi / 2 + index * math.pi / 5
    radius = (108 if index % 2 == 0 else 47) * SCALE
    points.append((CENTER + math.cos(angle) * radius, CENTER + math.sin(angle) * radius))

mask = Image.new("L", (SIDE, SIDE), 0)
ImageDraw.Draw(mask).polygon(points, fill=255)
glow = Image.new("RGBA", (SIDE, SIDE), (0, 0, 0, 0))
glow_mask = mask.filter(ImageFilter.GaussianBlur(14 * SCALE))
glow_color = Image.new("RGBA", (SIDE, SIDE), (139, 92, 246, 0))
glow_color.putalpha(glow_mask.point(lambda alpha: round(alpha * 0.42)))
glow = Image.alpha_composite(glow, glow_color)

gradient = Image.new("RGBA", (SIDE, SIDE), (0, 0, 0, 0))
pixels = gradient.load()
left, right = min(x for x, _ in points), max(x for x, _ in points)
for x in range(SIDE):
    amount = max(0.0, min(1.0, (x - left) / (right - left)))
    color = tuple(round(a + (b - a) * amount) for a, b in zip((167, 139, 250), (103, 232, 249)))
    for y in range(SIDE):
        pixels[x, y] = (*color, 255)
gradient.putalpha(mask)
result = Image.alpha_composite(glow, gradient)
outline = ImageDraw.Draw(result)
outline.line(points + [points[0]], fill=(230, 224, 255, 220), width=2 * SCALE, joint="curve")
result = result.resize((SIZE, SIZE), Image.Resampling.LANCZOS)
target = ROOT / "assets" / "pulseclick-star.png"
result.save(target, optimize=True)
print(f"{target.name}: {result.size}, {target.stat().st_size} bytes, corner alpha={result.getpixel((0, 0))[3]}")
