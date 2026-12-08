"""Compose matched review plates from the local Three.js captures."""

import argparse
import csv
from pathlib import Path

from PIL import Image, ImageDraw

from render_kutastambha_v10_3 import INK, LINE, MUTED, PAPER, font, title

ROOT = Path(__file__).resolve().parents[1]
CAPTURES = ROOT / "viewer/generated/v10.4c-density-review/captures"


def card(page, draw, path, x, y):
    image = Image.open(path).convert("RGB")
    page.paste(image, (x, y))
    draw.rectangle((x, y, x + image.width - 1, y + image.height - 1), outline=LINE)


def density_plate(figures, captures, label, rows):
    page = Image.new("RGB", (2008, 1701), PAPER)
    draw = ImageDraw.Draw(page)
    title(draw, f"{label} · east latā density trials",
          "Same camera for each row · accepted curvature and retained v10.3 kūṭastambhas")
    for y, text in ((774, "Lower detail · mahānāsī and bhūmi 2"), (1217, "Upper detail · terminal bhūmi and vedī")):
        draw.text((47, y), text, font=font(16, weight="bold"), fill=MUTED)
    for column, row in enumerate(rows):
        x = 47 + 644 * column
        tag = f"{label.lower()}-{row['repeats']}"
        draw.text((x, 127), f"{row['repeats']} repeats", font=font(26, serif=True), fill=INK)
        draw.text((x, 164), f"Motif width ÷ repeat height  {float(row['mean_width_over_height']):.3f}",
                  font=font(17), fill=MUTED)
        for view, y in (("elevation", 193), ("lower", 798), ("upper", 1242)):
            card(page, draw, captures / f"{tag}-{view}.png", x, y)
    page.save(figures / f"v10.4c-density-{label.lower()}.png", optimize=True)


def full_plate(figures, captures):
    page = Image.new("RGB", (1997, 2019), PAPER)
    draw = ImageDraw.Draw(page)
    title(draw, "Bijamaṇḍal · four cardinal latās", "v10.3 archive and integrated v10.4c review models · matched cameras within each view")
    labels = ("v10.3 east elevation", "v10.4c east elevation", "v10.3 oblique", "v10.4c oblique")
    for column, label in enumerate(labels):
        draw.text((45 + column * 483, 122), label, font=font(20, serif=True), fill=INK)
    for index, label in enumerate(("H1", "H2", "H3")):
        y = 175 + index * 603
        draw.text((45, y - 27), label, font=font(20, serif=True), fill=MUTED)
        for column, (version, view) in enumerate((("v10.3", "elevation"), ("v10.4c", "elevation"),
                                                  ("v10.3", "oblique"), ("v10.4c", "oblique"))):
            x = 45 + column * 483
            card(page, draw, captures / f"{version}-{label.lower()}-{view}.png", x, y)
    page.save(figures / "v10.4c-four-face-comparison.png", optimize=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("density", "full"))
    parser.add_argument("--captures", type=Path, default=CAPTURES)
    parser.add_argument("--figures", type=Path, default=ROOT / "docs/figures")
    args = parser.parse_args()
    if args.stage == "density":
        with (ROOT / "geometry/verification/v10.4c-integration/density-trials.csv").open() as file:
            rows = list(csv.DictReader(file))
        for label in ("H1", "H2", "H3"):
            density_plate(args.figures, args.captures, label, [row for row in rows if row["hypothesis"] == label])
    else:
        full_plate(args.figures, args.captures)


if __name__ == "__main__":
    main()
