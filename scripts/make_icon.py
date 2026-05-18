"""Generate the WaveForge app icon — run during CI build."""
import os
from PIL import Image, ImageDraw

os.makedirs("assets", exist_ok=True)

size = 256
img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
d = ImageDraw.Draw(img)
d.ellipse([4, 4, 252, 252], fill=(9, 11, 16, 255))

heights = [20, 35, 55, 70, 85, 95, 85, 70, 55, 35, 20]
bw, gap, n = 10, 4, len(heights)
tw = n * bw + (n - 1) * gap
x0 = (size - tw) // 2
cy = size // 2

for i, h in enumerate(heights):
    x = x0 + i * (bw + gap)
    d.rectangle([x, cy - h, x + bw, cy + h], fill=(233, 69, 96, 220))

img.save(
    "assets/icon.ico",
    format="ICO",
    sizes=[(256, 256), (128, 128), (64, 64), (32, 32), (16, 16)],
)
print("Icon created successfully.")
