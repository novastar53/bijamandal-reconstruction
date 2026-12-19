"""Assemble original Three.js captures into matched material and lighting review plates."""

from pathlib import Path

from matplotlib import font_manager
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
CAPTURES = ROOT / "viewer/generated/stone-material-study/captures"
FIGURES = ROOT / "docs/figures"

PRESETS = [("clay", "Architectural clay", ""),
           ("basalt", "Black basalt", "Surviving architectural stone"),
           ("weathered", "Weathered dark sandstone", "Appearance guided by site photographs"),
           ("fresh", "Freshly carved sandstone", "")]


def font(size, serif=False):
    return ImageFont.truetype(font_manager.findfont("DejaVu Serif" if serif else "DejaVu Sans"), size)


def plate(title, subheading, columns, rows, filename):
    w, h, margin, gap = 520, 405, 36, 14
    image = Image.new("RGB", (2*margin + len(columns)*w + (len(columns)-1)*gap, 186 + len(rows)*(h+48)), "#f4efe6")
    draw = ImageDraw.Draw(image)
    draw.text((margin, 22), title, font=font(41, True), fill="#362b21")
    draw.text((margin, 76), subheading, font=font(19), fill="#6b5b4b")
    for col, (key, label, note) in enumerate(columns):
        x = margin + col*(w+gap)
        draw.text((x, 119), label, font=font(24, True), fill="#362b21")
        if note:
            draw.text((x, 153), note, font=font(14), fill="#6b5b4b")
        for row, (pattern, caption) in enumerate(rows):
            y = 186 + row*(h+48)
            if caption and col == 0:
                draw.text((x, y+2), caption, font=font(21, True), fill="#362b21")
            picture = Image.open(CAPTURES / (pattern.format(column=key) + ".png")).convert("RGB")
            picture = picture.resize((w, h), Image.Resampling.LANCZOS)
            image.paste(picture, (x, y+30))
            draw.rectangle((x, y+30, x+w-1, y+30+h-1), outline="#d9c9b7")
    image.save(FIGURES / filename, quality=92, method=6)


if __name__ == "__main__":
    plate("Bijamaṇḍal · full-temple material and daylight comparison",
          "Released v10.5d H3 · matched orthographic framing · clay uses its original light",
          PRESETS, [("temple-{column}-diffuse", "Diffuse daylight · Standard"),
                    ("temple-{column}-oblique", "Oblique sunlight · High quality")],
          "stone-refinement-temple.webp")
    subjects = [("mahanasi", "Mahānāsī"), ("jala", "Gavākṣa jāla"),
                ("kutastambha", "Kūṭastambhas"), ("jangha", "Jaṅghā")]
    for profile, title in [("diffuse", "Diffuse daylight · Standard"), ("oblique", "Oblique sunlight · High quality")]:
        plate(title, "Released v10.5d H3 · matched cameras within each row · clay uses its original light",
              PRESETS, [(f"{view}-{{column}}-{profile}", caption) for view, caption in subjects],
              f"stone-refinement-{profile}.webp")
    plate("Surface texture scale at the cardinal jāla",
          "Same carving and diffuse light throughout · tile lengths in metres in the reconstruction",
          [("finer", "Finer texture", "0.55 × selected tile"), ("selected", "Selected texture", ""),
           ("coarser", "Coarser texture", "1.70 × selected tile")],
          [("scale-basalt-{column}", "Black basalt · 0.50 / 0.91 / 1.55 m"),
           ("scale-weathered-{column}", "Weathered sandstone · 0.75 / 1.36 / 2.31 m"),
           ("scale-fresh-{column}", "Fresh sandstone · 0.44 / 0.80 / 1.36 m")],
          "stone-refinement-scale.webp")
    plate("Shadows and ambient occlusion",
          "Fresh sandstone · identical oblique sunlight and geometry in each row",
          [("standard", "Standard", ""), ("shadows", "Shadows only", ""),
           ("occlusion", "Ambient occlusion only", ""), ("high", "High quality", "Both effects")],
          [("effects-mahanasi-{column}", "Mahānāsī"), ("effects-jangha-{column}", "Jaṅghā")],
          "stone-refinement-effects.webp")
