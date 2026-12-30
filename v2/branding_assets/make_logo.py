"""Render the Studio owner's original horizontal app mark as a transparent PNG."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
W, H = 1200, 400
INK = "#173D35"
ORANGE = "#D86C39"
CREAM = "#FFFDF7"
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

image = Image.new("RGBA", (W, H), (0, 0, 0, 0))
draw = ImageDraw.Draw(image)
draw.rounded_rectangle((16, 18, 1184, 382), radius=86, fill=CREAM)
draw.rounded_rectangle((25, 27, 1175, 373), radius=76, outline="#D7DDD5", width=3)

# The ascending path is an original study-to-career mark, drawn as simple geometry.
draw.rounded_rectangle((69, 76, 330, 324), radius=62, fill=INK)
draw.line([(115, 260), (176, 210), (226, 228), (283, 131)], fill=ORANGE, width=19, joint="curve")
for x, y in ((115, 260), (176, 210), (226, 228), (283, 131)):
    draw.ellipse((x-12, y-12, x+12, y+12), fill=CREAM)
draw.polygon([(275, 119), (301, 118), (299, 150)], fill=ORANGE)

headline = ImageFont.truetype(FONT, 52)
signature = ImageFont.truetype(FONT, 84)
draw.text((380, 80), "LEVEL UP YOUR CAREER", font=headline, fill=INK, stroke_width=0)
draw.text((379, 169), "WITH JAI", font=signature, fill=INK, stroke_width=0)
draw.rounded_rectangle((381, 281, 622, 291), radius=5, fill=ORANGE)

image.save(ROOT / "level-up-with-jai.png", optimize=True)
