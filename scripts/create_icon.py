"""Build the PulseClick application icon from assets/pulseclick.png."""
from pathlib import Path

from PIL import Image, ImageDraw


ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
SOURCE = ASSETS / "pulseclick.png"
ICON = ASSETS / "pulseclick.ico"
SIZES = (16, 24, 32, 48, 64, 128, 256)


with Image.open(SOURCE) as source:
    image = source.convert("RGBA")

if image.width != image.height:
    raise ValueError(f"Icon source must be square, got {image.width}x{image.height}")
if image.width < 256 or image.height < 256:
    raise ValueError("Icon source must be at least 256x256 pixels")

image.save(ICON, format="ICO", sizes=[(size, size) for size in SIZES])

# A local contact sheet makes small-size legibility easy to inspect.
build = ROOT / "build"
build.mkdir(exist_ok=True)
preview = Image.new("RGB", (940, 360), "#171321")
draw = ImageDraw.Draw(preview)
draw.text((32, 24), "PulseClick icon sizes", fill="#F6F0FF")
x = 32
for size in SIZES:
    resized = image.resize((size, size), Image.Resampling.LANCZOS)
    y = 64 + (256 - size) // 2
    preview.paste(resized, (x, y), resized)
    draw.text((x + size // 2, 338), f"{size}px", fill="#B7A9D0", anchor="mm")
    x += size + 24
preview.save(build / "icon-preview.png")

with Image.open(ICON) as icon:
    embedded = sorted(icon.info.get("sizes", []))
print(f"Created {ICON}")
print(f"Embedded sizes: {embedded}")
print(f"Preview: {build / 'icon-preview.png'}")
