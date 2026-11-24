"""Create original PulseClick artwork: a violet starfield and four-point logo."""
from pathlib import Path
import math
import random

from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
ASSETS.mkdir(exist_ok=True)

W, H = 1600, 1000
image = Image.new("RGB", (W, H))
pixels = image.load()
for y in range(H):
    for x in range(W):
        vertical = y / H
        base = (10 + int(4 * vertical), 6 + int(2 * vertical), 24 + int(8 * vertical))
        glows = (
            (0.18, 0.02, 0.42, (59, 25, 105)),
            (0.86, 0.22, 0.35, (43, 19, 84)),
            (0.55, 1.05, 0.55, (30, 12, 62)),
        )
        values = list(base)
        for gx, gy, radius, color in glows:
            distance = math.sqrt(((x / W - gx) * 1.2) ** 2 + (y / H - gy) ** 2)
            strength = max(0.0, 1.0 - distance / radius) ** 2 * 0.58
            for channel in range(3):
                values[channel] += int(color[channel] * strength)
        pixels[x, y] = tuple(min(255, value) for value in values)

random.seed(27)
stars = Image.new("RGBA", (W, H), (0, 0, 0, 0))
draw = ImageDraw.Draw(stars)
for _ in range(185):
    x, y = random.randrange(W), random.randrange(H)
    radius = random.choice((1, 1, 1, 1, 2))
    alpha = random.randrange(25, 105)
    draw.ellipse((x - radius, y - radius, x + radius, y + radius), fill=(209, 190, 255, alpha))
for x, y, radius in ((128, 142, 5), (1410, 174, 4), (1090, 780, 5), (310, 830, 4)):
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse((x - 22, y - 22, x + 22, y + 22), fill=(159, 110, 255, 100))
    stars = Image.alpha_composite(stars, glow.filter(ImageFilter.GaussianBlur(16)))
    draw = ImageDraw.Draw(stars)
    draw.line((x - radius, y, x + radius, y), fill=(225, 211, 255, 160), width=1)
    draw.line((x, y - radius, x, y + radius), fill=(225, 211, 255, 160), width=1)
image = Image.alpha_composite(image.convert("RGBA"), stars)
image.save(ASSETS / "background.png", optimize=True)

SIZE = 512
logo = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
base = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
bd = ImageDraw.Draw(base)
bd.rounded_rectangle((22, 22, 490, 490), radius=142, fill=(31, 18, 62, 255), outline=(139, 92, 246, 255), width=7)
for cx, cy, color in ((160, 140, (139, 92, 246, 85)), (370, 390, (80, 41, 155, 100))):
    layer = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    ImageDraw.Draw(layer).ellipse((cx - 150, cy - 150, cx + 150, cy + 150), fill=color)
    base = Image.alpha_composite(base, layer.filter(ImageFilter.GaussianBlur(65)))
mask = Image.new("L", (SIZE, SIZE), 0)
ImageDraw.Draw(mask).rounded_rectangle((22, 22, 490, 490), radius=142, fill=255)
logo.paste(base, (0, 0), mask)

star = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
sd = ImageDraw.Draw(star)
cx = cy = SIZE // 2
points = []
for index in range(16):
    angle = -math.pi / 2 + index * math.pi / 8
    radius = 174 if index % 4 == 0 else (55 if index % 2 == 0 else 43)
    points.append((cx + math.cos(angle) * radius, cy + math.sin(angle) * radius))
sd.polygon(points, fill=(237, 229, 255, 255))
glow = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
ImageDraw.Draw(glow).polygon(points, fill=(167, 139, 250, 190))
logo = Image.alpha_composite(logo, glow.filter(ImageFilter.GaussianBlur(28)))
logo = Image.alpha_composite(logo, star)
logo.save(ASSETS / "pulseclick.png", optimize=True)
logo.save(ASSETS / "pulseclick.ico", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
for path in (ASSETS / "background.png", ASSETS / "pulseclick.png", ASSETS / "pulseclick.ico"):
    print(path.name, path.stat().st_size)
