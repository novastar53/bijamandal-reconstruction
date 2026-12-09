"""Assemble original Three.js captures into matched four-column review plates."""

from pathlib import Path

from matplotlib import font_manager
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
CAPTURES = ROOT / "viewer/generated/stone-material-study/captures"
FIGURES = ROOT / "docs/figures"

PRESETS = [("clay", "Architectural clay", ""),
           ("basalt", "Black basalt", "Alternative visualisation"),
           ("weathered", "Weathered dark sandstone", "Appearance guided by site photographs"),
           ("fresh", "Freshly carved sandstone", "")]


def font(size, serif=False):
    return ImageFont.truetype(font_manager.findfont("DejaVu Serif" if serif else "DejaVu Sans"), size)


def plate(title, subheading, rows, filename):
    w, h, margin, gap = 548, 427, 36, 14
    image = Image.new("RGB", (2*margin + 4*w + 3*gap, 186 + len(rows)*(h+48)), "#f4efe6")
    draw = ImageDraw.Draw(image)
    draw.text((margin, 22), title, font=font(41, True), fill="#362b21")
    draw.text((margin, 76), subheading, font=font(19), fill="#6b5b4b")
    for col, (preset, label, note) in enumerate(PRESETS):
        x = margin + col*(w+gap)
        draw.text((x, 119), label, font=font(24, True), fill="#362b21")
        if note:
            draw.text((x, 153), note, font=font(14), fill="#6b5b4b")
        for row, (view, caption) in enumerate(rows):
            y = 186 + row*(h+48)
            if caption and col == 0:
                draw.text((x, y+2), caption, font=font(21, True), fill="#362b21")
            picture = Image.open(CAPTURES / f"{view}-{preset}.png").convert("RGB").resize((w,h), Image.Resampling.LANCZOS)
            image.paste(picture, (x, y+30))
            draw.rectangle((x, y+30, x+w-1, y+30+h-1), outline="#d9c9b7")
    image.save(FIGURES / filename, optimize=True)


if __name__ == "__main__":
    plate("Bijamaṇḍal · stone surface comparison", "Released v10.5d H1 · matched orthographic framing",
          [("temple", "")], "stone-study-full-temple.png")
    plate("Stone surface study · carving at close range", "Same geometry, camera and scale within each row",
          [("mahanasi", "Mahānāsī"), ("jala", "Gavākṣa jāla"), ("kutastambha", "Kūṭastambha")],
          "stone-study-carving-details.png")
