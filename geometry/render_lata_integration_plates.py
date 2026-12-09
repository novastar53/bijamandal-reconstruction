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


def mahanasi_closeups(detail, labels, hypothesis, figures):
    import numpy as np
    import trimesh as tm
    from bijamandal_v9_4_first_bhumi import Ti
    from bijamandal_v10_3_integration import rotations
    from render_kutastambha_v10_3 import project
    from study_v10_4c_lata import east_render

    generated = ROOT / "viewer/generated"
    close = ((14., -6.4, 21.3), (22., 6.4, 31.4))
    view = (1., .19, .17)
    target = tm.Trimesh(vertices=[[16.8, 0., 26.35]], faces=[], process=False)
    origin = project(target, view)[0][0, :2]
    sources = (generated / f"bijamandal_v10_4c-{hypothesis}.glb",
               generated / f"v10.5d-study/bijamandal_v10_5d-{hypothesis}.glb")
    for row, path in enumerate(sources):
        scene = tm.load(path, force="scene")
        for col, rotation in enumerate(rotations()):
            parts = []
            frame = rotation.T @ Ti
            for node in scene.graph.nodes_geometry:
                pose, geom = scene.graph[node]
                mesh = scene.geometry[geom]
                transform = frame @ pose
                corners = tm.transform_points(tm.bounds.corners(mesh.bounds), transform)
                if np.any(corners.max(axis=0) < close[0]) or np.any(corners.min(axis=0) > close[1]):
                    continue
                mesh = mesh.copy()
                mesh.apply_transform(transform)
                triangles = mesh.triangles
                mask = np.all(triangles.max(axis=1) >= close[0], axis=1) & np.all(triangles.min(axis=1) <= close[1], axis=1)
                if np.any(mask):
                    mesh.update_faces(mask)
                    mesh.remove_unreferenced_vertices()
                    color = np.median(mesh.visual.face_colors, axis=0).astype(np.uint8)
                    for axis, normal in enumerate(np.eye(3)):
                        if len(mesh.faces) and mesh.bounds[0, axis] < close[0][axis]:
                            mesh = mesh.slice_plane(normal*close[0][axis], normal)
                        if len(mesh.faces) and mesh.bounds[1, axis] > close[1][axis]:
                            mesh = mesh.slice_plane(normal*close[1][axis], -normal)
                    if len(mesh.faces):
                        if not mesh.visual.defined:
                            mesh.visual.face_colors = color
                        parts.append(mesh)
            image = east_render(tm.util.concatenate(parts), view, (467, 391), 39.1, origin)
            x, y = 45 + 483*col, 164 + 410*row
            detail.paste(image, (x, y))
            labels.rectangle((x, y, x+466, y+390), outline=LINE)
    detail.save(figures / f"v10.5d-{hypothesis}-cardinal-details.png", optimize=True)


def mahanasi_plates(figures, captures):
    versions = ("v10.4c", "v10.5d")
    page = Image.new("RGB", (1997, 2019), PAPER)
    draw = ImageDraw.Draw(page)
    title(draw, "Bijamaṇḍal · integrated mahānāsīs", "Deployed v10.4c and the v10.5d review models at matched scales")
    columns = [(version, view) for view in ("elevation", "oblique") for version in versions]
    for col, (version, view) in enumerate(columns):
        draw.text((45 + 483*col, 122), f"{version} {view}", font=font(20, serif=True), fill=INK)
    for row, hypothesis in enumerate(("h1", "h2", "h3")):
        y = 175 + row*603
        draw.text((45, y-27), hypothesis.upper(), font=font(20, serif=True), fill=MUTED)
        for col, (version, view) in enumerate(columns):
            card(page, draw, captures / f"{version}-{hypothesis}-{view}.png", 45+483*col, y)
        detail = Image.new("RGB", (1997, 1015), PAPER)
        labels = ImageDraw.Draw(detail)
        title(labels, f"{hypothesis.upper()} · cardinal shrines",
              "Upper row · deployed v10.4c   |   Lower row · approved B aperture in the v10.5d review")
        for col, face in enumerate(("east", "north", "west", "south")):
            x = 45 + col*483
            labels.text((x, 131), face.title(), font=font(20, serif=True), fill=INK)
        mahanasi_closeups(detail, labels, hypothesis, figures)
    page.save(figures / "v10.5d-full-comparison.png", optimize=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("density", "full", "mahanasi"))
    parser.add_argument("--captures", type=Path)
    parser.add_argument("--figures", type=Path, default=ROOT / "docs/figures")
    args = parser.parse_args()
    captures = args.captures or (CAPTURES if args.stage != "mahanasi" else CAPTURES.parents[1] / "v10.5d-study/captures")
    if args.stage == "density":
        with (ROOT / "geometry/verification/v10.4c-integration/density-trials.csv").open() as file:
            rows = list(csv.DictReader(file))
        for label in ("H1", "H2", "H3"):
            density_plate(args.figures, captures, label, [row for row in rows if row["hypothesis"] == label])
    elif args.stage == "full":
        full_plate(args.figures, captures)
    else:
        mahanasi_plates(args.figures, captures)


if __name__ == "__main__":
    main()
