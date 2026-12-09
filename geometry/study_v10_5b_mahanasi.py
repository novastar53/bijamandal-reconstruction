"""Render and verify the one-face v10.5b mahānāsī architectural study."""

import argparse
import hashlib
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import trimesh as tm
from PIL import Image, ImageDraw
from shapely import polygons, union_all

from bijamandal_v9_4_first_bhumi import T
from bijamandal_v10_0_access import EXTRA
from kutastambha_v10_3 import Slice
from mahanasi_v10_5 import monumental_gavaksha, outline, shrine_supports
from mahanasi_v10_5b import DEEP_RECESS, ELEVATION_FRAME, components, onion_frame
from render_kutastambha_v10_3 import FRONT, INK, LINE, MUTED, PAPER, SIDE, font, project, render, title
from study_v10_3b_kutastambhas import native_mesh
from study_v10_4_gavaksha import save_json
from study_v10_5_mahanasi import BOTTOM, GENERATED, MAH, MAW, ROOT, TOP, cardinal_plate, export, extract_context, radius, reframe
from verify_v10_5b_mahanasi import BOWL, SEAT, THROAT, interface, measure, protected_air, stone_cut

FIGURE_PREFIX = "v10.5b-"
RELIEF_LIGHT = (-.86, .23, .42)


def normalize(mesh):
    result = mesh.copy()
    radial, tangential, height = result.vertices.T
    datum = np.array([radius(z - EXTRA) for z in height]) + .38
    result.vertices = np.c_[-tangential/MAW, (radial - datum)/MAW, (height - BOTTOM)/MAH]
    return result


def comparative_detail(path, cases):
    w, h = 463, 446
    page = Image.new("RGB", (1510, 1108), PAPER)
    draw = ImageDraw.Draw(page)
    title(draw, "Mahānāsī · sculpture and relief", "Matched normalized close-ups · elevation and oblique raking light")
    for col, (name, meshes) in enumerate(cases.items()):
        x = 46 + col*(w + 14)
        draw.text((x, 134), name, font=font(22, serif=True), fill=INK)
        model = tm.util.concatenate(list(meshes.values()))
        for row, (caption, view, lamp) in enumerate((
            ("Elevation", FRONT, None), ("Oblique, low-angle light", (.40, 1, .15), RELIEF_LIGHT)
        )):
            y = 165 + row*(h + 14)
            centre = tm.Trimesh(vertices=[[0., .016, .54]], faces=[], process=False)
            origin = project(centre, view)[0][0, :2]
            page.paste(render(model, view, (w, h), 373, origin, light_direction=lamp,
                              ambient=.35 if lamp else .51), (x, y))
            draw.rectangle((x, y, x+w-1, y+h-1), outline=LINE)
            draw.text((x+10, y+10), caption, font=font(14), fill=MUTED)
    page.save(path, optimize=True)


def ornament_plate(path, trial):
    w, h = 460, 361
    page = Image.new("RGB", (1500, 940), PAPER)
    draw = ImageDraw.Draw(page)
    title(draw, "Finial and lateral ornament", "Isolated v10.5b carving · enlarged independently")
    for row, (caption, parts, scale) in enumerate((
        ("Monster face and paired mane", ("sculpted monster face", "finial mane", "finial mane fluting"), 1200),
        ("Flowing lateral stone and carved veins · both sides", ("flowing lateral stone", "returning lateral veins"), 412)
    )):
        y = 153 + row*400
        draw.text((46, y-26), caption, font=font(19, serif=True), fill=INK)
        mesh = tm.util.concatenate([trial[key] for key in parts])
        for col, (label, view, lamp) in enumerate((
            ("Front", FRONT, None), ("Oblique, low-angle light", (.64, 1, .24), RELIEF_LIGHT), ("Side", SIDE, None)
        )):
            x = 46 + col*(w+14)
            page.paste(render(mesh, view, (w, h), scale, light_direction=lamp,
                              ambient=.35 if lamp else .51), (x, y))
            draw.rectangle((x, y, x+w-1, y+h-1), outline=LINE)
            draw.text((x+10, y+8), label, font=font(14), fill=MUTED)
    page.save(path, optimize=True)


def silhouettes(path, original):
    triangles = polygons(original.triangles[:, :, [0, 2]])
    visible = [polygon for polygon in triangles if polygon.area > 1e-10]
    legacy = union_all(visible, grid_size=1e-7)
    old, aperture = outline()
    new = onion_frame()
    fig, ax = plt.subplots(figsize=(8.25, 7.6), layout="constrained", facecolor=PAPER)
    fig.suptitle("Mahānāsī · normalized silhouette comparison", fontsize=20, color=INK)
    for shape, color, label in ((legacy, "#7b6e61", "v10.4c onion gable"),
                                (old, "#806aa3", "v10.5 surround"),
                                (new, "#9a4b2d", "v10.5b surround"),
                                (aperture, "#2f7181", "Accepted experimental aperture")):
        polygons_in_shape = shape.geoms if hasattr(shape, "geoms") else (shape,)
        for i, polygon in enumerate(polygons_in_shape):
            ax.plot(*polygon.exterior.xy, color=color, lw=1.6, label=label if i == 0 else None)
    # Sparse observations read from the right half of the drawing. One common scale,
    # set using crest and sill, makes the open differences in aperture size visible.
    points = {"Crest top": (137, 18), "Right crest lobe": (181, 75),
              "Axial neck": (149, 95), "Shoulder": (201, 124),
              "Rim at widest": (232, 189), "Right lateral fold": (279, 186),
              "Aperture crown": (137, 164), "Aperture spring": (181, 214), "Sill": (259, 278)}
    to_normalized = lambda x, y: ((x - 137)*.81/260, .155 + (278 - y)*.81/260)
    for i, (label, point) in enumerate(points.items()):
        x, z = to_normalized(*point)
        ax.scatter(x, z, marker="+", color=INK, s=53, label="Figure 24g landmarks" if i == 0 else None, zorder=5)
        dx = -.011 if label == "Aperture crown" else .013
        ax.text(x+dx, z+.012, label, color=INK, size=8, ha="right" if dx < 0 else "left")
    ax.axvline(0, color=LINE, lw=.8)
    ax.set(xlim=(-.53, .58), ylim=(.02, 1.03), xlabel="Across shrine (u)", ylabel="Elevation (u)")
    ax.set_aspect("equal")
    ax.legend(frameon=False, loc="lower left", fontsize=8, ncol=2)
    fig.supxlabel("Single drawing scale, registered from crest to sill. Landmark positions are comparative, not physical measurements.",
                  fontsize=8.5, color=MUTED)
    fig.savefig(path, dpi=158)
    plt.close(fig)
    return {"v10.4c_gable_bounds_u": list(legacy.bounds), "v10.5_surround_bounds_u": list(old.bounds),
            "v10.5b_surround_bounds_u": list(new.bounds),
            "figure_24g_landmarks_normalized": {k: to_normalized(*p) for k, p in points.items()}}


def draw_shape(ax, shape, color, edge, alpha=1.):
    members = shape.geoms if hasattr(shape, "geoms") else (shape,)
    for polygon in members:
        if polygon.geom_type != "Polygon" or polygon.is_empty:
            continue
        ax.fill(*polygon.exterior.xy, color=color, alpha=alpha, ec=edge, lw=.65)
        for ring in polygon.interiors:
            ax.fill(*ring.xy, color=PAPER, ec=edge, lw=.65)


def sections(path, placed, retained, *, revision="v10.5b", opening_air=protected_air, cut_u=.4521):
    fig, axes = plt.subplots(2, 2, figsize=(13.5, 10), layout="constrained", facecolor=PAPER)
    fig.suptitle("East cardinal shrine · assembled H1 sections", fontsize=21, color=INK)
    for index, (ax, label, plane, value) in enumerate((
        (axes[0, 0], "Vertical · cardinal centreline", "vertical", .000137),
        (axes[0, 1], "Vertical · through barrel springing", "vertical", 1.93),
        (axes[1, 0], "Horizontal · through the unfigured recess", "horizontal", BOTTOM + cut_u*MAH),
        (axes[1, 1], "Horizontal · latā transition", "horizontal", BOTTOM + .9517*MAH),
    )):
        vertical = plane == "vertical"
        # Full native meshes are supplied. Cropping happens only on the drawing axes.
        for source, meshes in (("retained", retained), ("trial", placed)):
            for name, mesh in meshes.items():
                if source == "retained" and not (interface(name) != "other retained architecture"
                                                  or name.startswith(("bhadra_transition", "cornice"))):
                    continue
                normal = 1 if vertical else 2
                if not mesh.bounds[0, normal] < value < mesh.bounds[1, normal]:
                    continue
                cut_mesh = tm.Trimesh(vertices=mesh.vertices[:, [0, 2, 1]], faces=mesh.faces, process=False) if vertical else mesh
                shape, boundary = stone_cut(Slice(cut_mesh), value)
                colors = (("#cec5b3", "#766e61") if source == "retained"
                          else (("#ba8965", "#815139") if name not in (BOWL, THROAT) else ("#875c48", "#57392f")))
                draw_shape(ax, shape, *colors, alpha=.82)
                if source == "retained" and shape.is_empty:
                    for segment in boundary.geoms:
                        ax.plot(*segment.xy, color=colors[1], lw=.24)
        if index == 2:
            floor = union_all([stone_cut(Slice(placed[name]), value)[0] for name in (BOWL, THROAT)])
            draw_shape(ax, opening_air(value, floor), "#9ec9cf", "#346774", alpha=.48)
        ax.set_aspect("equal")
        ax.set_facecolor(PAPER)
        ax.grid(alpha=.17)
        ax.set_title(label, fontsize=12, color=INK)
        ax.set(xlabel="Radial distance east (m)", ylabel="Elevation (m)" if vertical else "Across the face (m)",
               xlim=(14.65, 18.6), ylim=(BOTTOM - .12, TOP + .6) if vertical else (-2.95, 2.95))
    fig.supxlabel(f"Light stone  ·  retained H1      |      Dark stone  ·  {revision} trial      |      Blue  ·  protected open recess",
                  fontsize=10, color=INK)
    fig.savefig(path, dpi=142)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, default=GENERATED / "bijamandal_v10_4c-h1.glb")
    parser.add_argument("--output", type=Path, default=GENERATED / "v10.5b-study")
    parser.add_argument("--figures", type=Path, default=ROOT / "docs/figures")
    parser.add_argument("--checks", type=Path, default=ROOT / "geometry/verification/v10.5b-study")
    args = parser.parse_args()
    for path in (args.output, args.figures, args.checks):
        path.mkdir(parents=True, exist_ok=True)
    archive = tm.load(args.archive, force="scene")
    assert np.isclose(archive.extents[1], 82.49, atol=2e-5)
    original = {name: native_mesh(archive, name) for name in archive.graph.nodes_geometry
                if name.startswith("mahanasi_") and name.endswith("_0") and name != SEAT}
    previous = {**shrine_supports(), **monumental_gavaksha(DEEP_RECESS)}
    trial = components()
    for current, accepted in ((BOWL, "recessed_cup"), (THROAT, "inset_aperture_throat")):
        assert np.array_equal(trial[current].vertices, previous[accepted].vertices)
        assert np.array_equal(trial[current].faces, previous[accepted].faces)
    placed = reframe(trial)
    context = extract_context(archive)
    context[SEAT] = native_mesh(archive, SEAT)
    original_normalized = {name: normalize(mesh) for name, mesh in original.items()}
    figure = lambda name: args.figures / (FIGURE_PREFIX + name + ".png")
    comparative_detail(figure("raking-light"), {"v10.4c deployed geometry": original_normalized,
                        "v10.5 deep aperture": previous, "v10.5b refined shrine": trial})
    ornament_plate(figure("isolated-ornament"), trial)
    landmarks = silhouettes(figure("silhouette"), original_normalized["mahanasi_01_onion_gable_0"])
    cardinal_plate(figure("east-cardinal-comparison"), context, {"v10.4c deployed geometry": original,
                    "v10.5 deep aperture": reframe(previous), "v10.5b refined shrine": placed})
    verification, retained = measure(archive, trial, placed, reframe(previous))
    sections(figure("assembled-sections"), placed, retained)
    export(trial, args.output / "cardinal-shrine.glb", ELEVATION_FRAME)
    export({**context, **placed}, args.output / "east-context.glb", T)
    with args.archive.open("rb") as source:
        archive_sha256 = hashlib.file_digest(source, "sha256").hexdigest()
    save_json(args.checks / "cardinal-shrine.json", {"baseline": "v10.4c H1", "height_m": float(archive.extents[1]),
              "archive_sha256": archive_sha256, "silhouettes": landmarks,
              "identical_accepted_bowl_and_throat_triangles": True, **verification})


if __name__ == "__main__":
    main()
