"""Inventory the released wall and test the approved pipal relief on two existing pilasters."""

import argparse
from collections import Counter, defaultdict
from pathlib import Path
import re

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import numpy as np
import trimesh as tm
from PIL import Image, ImageDraw
from shapely import union_all

from bijamandal_v9_4_first_bhumi import T, Ti
from bijamandal_v9_plan import build_plan
from gavaksha_v10_4 import stone_mesh
from gavaksha_v10_4b import pipal
from kutastambha_v10_3 import Slice
from render_kutastambha_v10_3 import INK, LINE, MUTED, PAPER, font, project, title
from review_v10_3_quadrant import write_csv
from study_v10_3b_kutastambhas import native_mesh
from study_v10_4_gavaksha import save_json
from study_v10_4b_gavaksha import PIPAL_BOUNDS, build_grid
from study_v10_4c_lata import east_render
from study_v10_5_mahanasi import GENERATED, ROOT, export
from study_v10_5b_mahanasi import draw_shape
from verify_v10_5b_mahanasi import stone_cut

WALL = "access_wall_shell_openings"
BAY = re.compile(r"old_wall_(S\d-\d-\d)_(\d\d)_(.*)$")
TRIALS = ("S1-4-1", "S1-3-1")
COLORS = {"Bhadra": "#375975", "Karṇa": "#903f2c", "Pratiratha": "#a5783f", "Nandī": "#3c6b64"}
HEIGHTS = (82.49, 85.76, 96.29)


def wall_node(name):
    return name == WALL or name.startswith(("old_wall_", "bhadra_", "portal_", "access_facade_"))


def component_class(name):
    bay = BAY.fullmatch(name)
    if bay:
        number = int(bay[2])
        if number in (2, 3, 4):
            return "Pilaster"
        if number in (5, 6, 7, 8, 20):
            return "Niche frame"
        return "Upper panel and ornament"
    if name == WALL:
        return "Faceted wall shell and intervening fields"
    if name.startswith("bhadra_"):
        return "Bhadra façade"
    return "Inherited entrance"


def archive_inventory(scene, names):
    groups = defaultdict(list)
    for name in sorted(names):
        _, key = scene.graph[name]
        groups[key].append(name)
    rows = []
    for key, instances in sorted(groups.items()):
        meshes = [native_mesh(scene, name) for name in instances]
        low = np.min([mesh.bounds[0, 2] for mesh in meshes])
        high = np.max([mesh.bounds[1, 2] for mesh in meshes])
        rows.append({"mesh": key, "role": component_class(instances[0]), "instances": len(instances),
                     "triangles_per_mesh": len(meshes[0].faces), "lower_elevation_m": round(float(low), 5),
                     "upper_elevation_m": round(float(high), 5), "example_node": instances[0]})
    return rows


def compare_wall_archive(reference, candidate, names):
    assert names == {name for name in candidate.graph.nodes_geometry if wall_node(name)}
    checked = set()
    for name in names:
        pose, key = reference.graph[name]
        other_pose, other_key = candidate.graph[name]
        assert key == other_key and np.array_equal(pose, other_pose), name
        if key not in checked:
            a, b = reference.geometry[key], candidate.geometry[key]
            assert np.array_equal(a.vertices, b.vertices) and np.array_equal(a.faces, b.faces), key
            checked.add(key)


def pipal_trials(scene, meshes):
    original = stone_mesh(*build_grid(pipal().layers(), PIPAL_BOUNDS, .026))
    assert original.is_volume and original.body_count == 1
    # Approved relief coordinates are across, outward and upright. Map them to
    # the inherited GLB panel frame of across, upright and outward.
    local = np.array([[-.033/4.48, 0., 0., .104], [0., 0., .18/(9.1032*5.55), .600],
                      [0., .010, 0., .025], [0., 0., 0., 1.]])
    candidates, table = {}, {}
    for bay in TRIALS:
        name = f"old_wall_{bay}_02_pilaster_shaft"
        pose, _ = scene.graph[name]
        fitted = original.copy()
        fitted.apply_transform(Ti @ pose @ local)
        assert fitted.is_volume
        nearby = {key: Slice(mesh) for key, mesh in meshes.items() if
                  np.all(mesh.bounds[1] >= fitted.bounds[0]) and np.all(mesh.bounds[0] <= fitted.bounds[1])}
        stone = Slice(fitted)
        zmin, zmax = fitted.bounds[:, 2]
        overlap, others = [], Counter()
        # Offset the cuts slightly so a plane cannot coincide with a relief grid row.
        for level in np.linspace(zmin, zmax, 39)[1:-1] + .000013:
            section = stone_cut(stone, level)[0]
            for key, archived in nearby.items():
                area = section.intersection(stone_cut(archived, level)[0]).area
                if key == name:
                    overlap.append(area)
                elif area > 1e-7:
                    others[key] = max(others[key], area)
        assert min(overlap) > 0 and not others, (bay, dict(others))
        identifiers = f"v10.6a-pipal-{bay}"
        candidates[identifiers] = fitted
        table[bay] = {"mount": name, "trial_height_m": float(zmax-zmin),
                      "trial_width_along_face_m": float(np.linalg.norm(pose[:3, 0])*.033),
                      "minimum_sampled_shaft_overlap_m2": min(overlap),
                      "other_overlap_m2": dict(others), "section_count": len(overlap),
                      "world_bounds_m": fitted.bounds.tolist()}
    return original, candidates, table


def framing(meshes, view, centre, size, scale):
    target = tm.Trimesh(vertices=[centre], faces=[], process=False)
    anchor = project(target, view)[0][0, :2]
    return east_render(tm.util.concatenate(list(meshes.values())), view, size, scale, anchor)


def elevation_plate(path, meshes):
    centre, view, scale = (16., 0., 14.65), (1., 0., 0.), 32.
    canvas = framing(meshes, view, centre, (1216, 578), scale)
    card = Image.new("RGB", (1380, 865), PAPER)
    draw = ImageDraw.Draw(card)
    title(draw, "East jaṅghā · existing wall", "v10.5d archive · the bhadra rises above the common wall line")
    offset = (82, 201)
    card.paste(canvas, offset)
    draw.rectangle((82, 201, 1297, 778), outline=LINE)
    points = [
        ("Cardinal bhadra", (16.9, 0., 20.8), (595, 149)),
        ("Karṇa bay", (11.32, 11., 17.25), (151, 794)),
        ("Pratiratha bay", (13.4, -7.7, 16.2), (871, 797)),
        ("Nandī projection", (13.8, -6.8, 13.0), (1134, 796)),
        ("Niche frame", (14., 5.6, 13.6), (486, 805)),
        ("Pilaster and capital", (14.5, -4.35, 18.8), (966, 156)),
        ("Intervening field", (15.0, 6.15, 15.7), (209, 155)),
        ("Retained portal", (18.42, 0.52, 12.0), (650, 802)),
    ]
    point_mesh = tm.Trimesh(vertices=[centre, *(xyz for _, xyz, _ in points)], faces=[], process=False)
    projected, _ = project(point_mesh, view)
    for (label, _, dest), point in zip(points, projected[1:, :2] - projected[0, :2], strict=True):
        pixel = (offset[0] + 608 + point[0]*scale, offset[1] + 289 - point[1]*scale)
        draw.line((dest[0]+3, dest[1]+13, *pixel), fill="#765944", width=2)
        draw.ellipse((pixel[0]-4, pixel[1]-4, pixel[0]+4, pixel[1]+4), fill="#765944")
        draw.text(dest, label, font=font(15, serif=True), fill=INK, stroke_width=3, stroke_fill=PAPER)
    card.save(path, optimize=True)


def section_plate(path, meshes, anchors):
    fig, axes = plt.subplots(1, 3, figsize=(15, 6.0), layout="constrained", facecolor=PAPER)
    fig.suptitle("East–north wall quadrant · horizontal sections", fontsize=20, color=INK)
    shell = Slice(meshes[WALL])
    detail = {name: Slice(mesh) for name, mesh in meshes.items() if BAY.fullmatch(name) or name.startswith("bhadra_")}
    for ax, level, title_ in zip(axes, (10.85013, 15.90013, 19.70013),
                                 ("Entrance spring zone", "Through wall fields and niche framing", "Pilaster capitals and upper fields"), strict=True):
        wall, _ = stone_cut(shell, level)
        draw_shape(ax, wall, "#d6c0a7", "#846c56")
        relief = union_all([stone_cut(mesh, level)[0] for mesh in detail.values()])
        draw_shape(ax, relief, "#a56c4c", "#7c4b3d")
        for point in anchors:
            x, y, role = (point[k] for k in ("x_m", "y_m", "role"))
            if abs(x) < 1e-9:
                x = .055
            ax.plot(x, y, "o", ms=4, color=COLORS[role])
            if point["id"] in ("B1", "S1-2", "S1-4", "N1-3"):
                dx, dy = {"B1": (-2, 1.48), "S1-2": (-.75, -1.30),
                          "S1-4": (.5, .57), "N1-3": (-1.75, -.15)}[point["id"]]
                ax.annotate(point["id"], (x, y), (x+dx, y+dy), fontsize=8, color=COLORS[role],
                            arrowprops={"arrowstyle": "-", "color": COLORS[role], "lw": .6})
        ax.set(xlim=(-.65, 19.1), ylim=(-.65, 19.1), xlabel="East (m)", ylabel="North (m)",
               title=f"{level:.2f} m · {title_}")
        ax.set_aspect("equal")
        ax.set_facecolor(PAPER)
        ax.grid(alpha=.16)
    legend = [Line2D([], [], marker="o", linestyle="", color=color, label=role) for role, color in COLORS.items()]
    fig.legend(handles=legend, loc="outside lower center", ncol=4, frameon=False)
    fig.supxlabel("Light stone · shell   |   Dark stone · existing ornament", fontsize=9, color=MUTED)
    fig.savefig(path, dpi=150)
    plt.close(fig)


def quadrant_view(meshes):
    clipped = {}
    for name, mesh in meshes.items():
        if np.any(mesh.bounds[1, :2] <= 0):
            continue
        crop = mesh
        for axis in np.eye(3)[:2]:
            if len(crop.faces) and crop.bounds.min(axis=0) @ axis < 0:
                crop = crop.slice_plane((0, 0, 0), axis)
        if len(crop.faces):
            if not crop.visual.defined:
                crop.visual.face_colors = np.median(mesh.visual.face_colors, axis=0).astype(np.uint8)
            clipped[name] = crop
    return clipped


def quadrant_plate(path, quadrant, overlays, motif, mounts):
    card = Image.new("RGB", (1450, 1130), PAPER)
    draw = ImageDraw.Draw(card)
    title(draw, "East–north quadrant · pilaster waist trial",
          "Existing wall and two mounts using the approved v10.4b pipal-leaf relief")
    view, centre = (1., .65, .30), (8.2, 8.2, 14.7)
    for i, (label, model) in enumerate((("Existing quadrant", quadrant), ("Quadrant with two pipal trials", {**quadrant, **overlays}))):
        x = 50 + 680*i
        draw.text((x, 135), label, font=font(21, serif=True), fill=INK)
        card.paste(framing(model, view, centre, (648, 466), 23.3), (x, 168))
        draw.rectangle((x, 168, x+647, 633), outline=LINE)
    draw.text((50, 672), "Pipal relief and shallow embedment on the two retained shafts", font=font(20, serif=True), fill=INK)
    for i, (key, relief) in enumerate(overlays.items()):
        shaft = mounts[key.removeprefix("v10.6a-pipal-")]
        centre = relief.bounds.mean(axis=0)
        target = tm.Trimesh(vertices=[centre], faces=[], process=False)
        axis = centre[:2]/np.linalg.norm(centre[:2])
        view = (*axis, .10)
        origin = project(target, view)[0][0, :2]
        image = east_render(tm.util.concatenate((shaft, relief)), view, (416, 356), 1250., origin)
        x = 50 + 438*i
        card.paste(image, (x, 722))
        draw.rectangle((x, 722, x+415, 1078), outline=LINE)
        draw.text((x+8, 729), key.removeprefix("v10.6a-pipal-"), font=font(15), fill=INK,
                  stroke_width=3, stroke_fill=PAPER)
    centre = motif.bounds.mean(axis=0)
    card.paste(framing({"approved pipal": motif}, (0., 1., 0.), centre, (416, 356), 55.), (926, 722))
    draw.rectangle((926, 722, 1341, 1078), outline=LINE)
    draw.text((937, 729), "Approved v10.4b source motif", font=font(15), fill=INK)
    card.save(path, optimize=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archives", type=Path, default=GENERATED / "v10.5d-study")
    parser.add_argument("--output", type=Path, default=GENERATED / "v10.6a-study")
    parser.add_argument("--figures", type=Path, default=ROOT / "docs/figures")
    parser.add_argument("--checks", type=Path, default=ROOT / "geometry/verification/v10.6a")
    args = parser.parse_args()
    for dest in (args.output, args.figures, args.checks):
        dest.mkdir(parents=True, exist_ok=True)
    archive = lambda index: tm.load(args.archives / f"bijamandal_v10_5d-h{index}.glb", force="scene")
    baseline = archive(1)
    names = {name for name in baseline.graph.nodes_geometry if wall_node(name)}
    for index, height in enumerate(HEIGHTS, 1):
        scene = baseline if index == 1 else archive(index)
        assert abs(scene.extents[1] - height) < .005
        compare_wall_archive(baseline, scene, names)
    meshes = {name: native_mesh(baseline, name) for name in sorted(names)}
    plan = build_plan()
    roles = {"cardinal bhadra": "Bhadra", "karna": "Karṇa",
             "intermediate": "Pratiratha", "optional embedded nandi": "Nandī"}
    anchors = [{**point, "role": roles[point["kind"]]} for point in plan["rows"] if point["kind"] in roles]
    bays = {BAY.fullmatch(name)[1] for name in names if BAY.fullmatch(name)}
    rows = archive_inventory(baseline, names)
    original, overlays, tests = pipal_trials(baseline, meshes)
    quadrant = quadrant_view(meshes)
    mounts = {bay: meshes[f"old_wall_{bay}_02_pilaster_shaft"] for bay in TRIALS}
    elevation_plate(args.figures / "v10.6a-annotated-wall.png", meshes)
    section_plate(args.figures / "v10.6a-wall-sections.png", meshes, [point for point in anchors if 0 <= point["angle_deg"] <= 90])
    quadrant_plate(args.figures / "v10.6a-quadrant.png", quadrant, overlays, original, mounts)
    export({**quadrant, **overlays}, args.output / "east-north-quadrant.glb", T)
    write_csv(args.checks / "wall-inventory.csv", rows)
    write_csv(args.checks / "plan-anchors.csv", anchors)
    save_json(args.checks / "quadrant-checks.json", {
        "source": "v10.5d full-detail archives", "fixed_wall_node_count": len(names),
        "wall_meshes_identical_across_hypotheses": True, "retained_heights_m": HEIGHTS,
        "wall_shell_limits_m": meshes[WALL].bounds[:, 2].tolist(),
        "plan_anchor_counts": dict(Counter(point["role"] for point in anchors)),
        "inherited_panel_faces": len(bays),
        "legacy_pilaster_and_niche_meshes": sum(name.startswith("old_wall_") for name in names),
        "pipal_source": "v10.4b Fig. 34 component", "pipal_trial_mounts": tests,
    })


if __name__ == "__main__":
    main()
