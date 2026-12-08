"""Generate and validate the isolated v10.4 GLBs, plates and control-point data."""

import argparse
from dataclasses import asdict
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
from matplotlib.path import Path as PlotPath
import numpy as np
from shapely import affinity, union_all
import trimesh
from PIL import Image, ImageDraw

import gavaksha_v10_4 as study
from gavaksha_v1 import build_component as legacy_jala
from render_kutastambha_v10_3 import BACK, FRONT, INK, LINE, MUTED, OBLIQUE, PAPER, SIDE, font, render, title

ROOT = Path(__file__).resolve().parents[1]
PREFIX = "v10.4-"
COLORS = ("#35526b", "#8d552c", "#527454", "#805d86", "#9d4246", "#287b79", "#554438")
OBSERVED = "#31566e"
INFERRED = "#a16a38"


def figure49_measurements():
    """Image landmarks recorded on the drawing. Coordinates have no physical scale."""
    baselines = [169, 321, 471]
    staggered = [245, 396]
    repeat = float(np.diff(baselines).mean())
    metrics = {
        "Central field": (538 - 94, study.FIELD_WIDTH),
        "Central repeat": (repeat, study.REPEAT),
        "Stagger": (float(np.mean(np.asarray(staggered) - baselines[:2])), study.STAGGER),
        "Complete motif, including terminal ears": (426 - 207, study.MOTIF_WIDTH),
        "Ornamental strip, left": (94 - 54, study.BORDER_WIDTH),
        "Ornamental strip, right": (574 - 538, study.BORDER_WIDTH),
    }
    return {
        "source": "Hardy (2007), p. 83, Fig. 49, lower-right comparative drawing",
        "method": "Manual image landmarks. Pixel origin is the upper left of the crop. No physical scale.",
        "raster": {"dpi": 230, "pdf_page_number": 19, "crop_left_top_right_bottom": [770, 1360, 1405, 2005]},
        "landmarks_px": {"central_baselines_y": baselines, "staggered_baselines_y": staggered,
                         "interior_border_edges_x": [94, 538], "exterior_border_edges_x": [54, 574],
                         "terminal_ear_extents_x": [207, 426], "main_envelope_extents_x": [223, 399]},
        "landmark_selection_uncertainty_px": {"baseline": 3, "border_edge": 4, "terminal_ear": 6},
        "calibration_px_per_unit": round(repeat / study.REPEAT, 4),
        "main_envelope_width_excluding_ears_units": round((399 - 223) * study.REPEAT / repeat, 3),
        "ratios": {key: {"drawing_px": round(px, 2), "drawing_units": round(px * study.REPEAT / repeat, 3),
                         "design_units": units} for key, (px, units) in metrics.items()},
    }


def save_json(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")


def draw_construction(ax, paths, name, limits, *, mirrored=True):
    for i, ribbon in enumerate(paths):
        color = COLORS[i]
        left = ribbon.outline()
        regions = (left, study.mirror(left)) if mirrored else (left,)
        for shape in regions:
            ax.fill(*shape.exterior.xy, color=color, alpha=.12)
        vertices = [ribbon.start] + [point for curve in ribbon.curves for point in curve]
        codes = [PlotPath.MOVETO] + [PlotPath.CURVE4] * (len(vertices) - 1)
        ax.add_patch(mpatches.PathPatch(PlotPath(vertices, codes), fill=False, lw=1.6,
                                       edgecolor=color, label=f"{ribbon.name}  ·  {ribbon.width:.2f}u"))
        start = np.asarray(ribbon.start)
        for curve in ribbon.curves:
            p1, p2, end = np.asarray(curve)
            ax.plot(*np.array([start, p1]).T, color=color, lw=.7, ls=":")
            ax.plot(*np.array([p2, end]).T, color=color, lw=.7, ls=":")
            ax.scatter(*np.array([p1, p2]).T, marker="s", color=color, s=9)
            ax.scatter(*end, facecolors=PAPER, edgecolors=color, s=20, zorder=5)
            start = end
        ax.scatter(*ribbon.start, facecolors=PAPER, edgecolors=color, s=20, zorder=5)
    if mirrored:
        ax.axvline(0, color="#baaa97", lw=.9, ls="--")
    ax.set(xlim=limits[:2], ylim=limits[2:], title=name, xlabel="x (normalized units)", ylabel="z (normalized units)")
    ax.set_aspect("equal")
    ax.legend(loc="upper center", bbox_to_anchor=(.5, -.115), frameon=False,
              ncol=2 if mirrored else 1, fontsize=8)
    ax.grid(alpha=.21)


def construction_plate(destination):
    fig, axes = plt.subplots(1, 3, figsize=(15.4, 7.6), width_ratios=(1.34, 1, .56),
                             facecolor=PAPER, layout="constrained")
    for ax in axes:
        ax.set_facecolor(BACK_RGB)
    fig.suptitle("Normalized cubic Bézier construction", fontsize=22, color=INK)
    draw_construction(axes[0], study.LINEAR, "A · Linear Bhūmija gavākṣa", (-3.19, 3.19, -.10, 4.20))
    draw_construction(axes[1], study.PIPAL, "C · Bijamaṇḍal pipal leaf", (-2.32, 2.32, -.1, 5.0))
    draw_construction(axes[2], study.BORDER, "D · Border scrolls", (-.52, .52, -.08, .98), mirrored=False)
    fig.get_layout_engine().set(rect=(0, .055, 1, .945))
    fig.text(.5, .019, "Circles mark curve ends. Squares mark control handles. The linear and pipal motifs are mirrored. u = one quarter of a central jāla repeat.",
             ha="center", fontsize=9, color=MUTED)
    fig.savefig(destination, dpi=154)
    plt.close(fig)


BACK_RGB = np.array(BACK) / 255


def render_plate(destination, heading, subtitle, rows, scales, cell=(398, 342)):
    w, h = cell
    plate = Image.new("RGB", (3 * w + 138, 139 + len(rows) * (h + 55)), PAPER)
    draw = ImageDraw.Draw(plate)
    title(draw, heading, subtitle)
    for row, ((label, mesh), scale) in enumerate(zip(rows, scales, strict=True)):
        y = 152 + row * (h + 55)
        draw.text((53, y - 28), label, font=font(19, serif=True), fill=INK)
        for column, (view_name, direction) in enumerate((("Front", FRONT), ("Side", SIDE), ("Oblique", OBLIQUE))):
            x = 52 + (w + 16) * column
            plate.paste(render(mesh, direction, (w, h - 26), scale), (x, y + 22))
            draw.rectangle((x, y, x + w - 1, y + h - 1), outline=LINE)
            draw.text((x + 12, y + 11), view_name, font=font(15, weight="bold"), fill=MUTED)
            if column == 0:
                baseline = y + h - 22
                draw.line((x + 12, baseline, x + 12 + scale, baseline), fill=MUTED, width=2)
                draw.text((x + 12, baseline - 17), "1 u", font=font(11), fill=MUTED)
    plate.save(destination, optimize=True)


def matched_panel_plate(destination, revised):
    legacy = trimesh.util.concatenate(list(legacy_jala(pitch=4).values()))
    legacy.apply_transform(trimesh.transformations.rotation_matrix(np.pi, (0, 0, 1)))
    legacy.visual.face_colors = [190, 160, 122, 255]
    plate = Image.new("RGB", (1352, 646), PAPER)
    draw = ImageDraw.Draw(plate)
    title(draw, "Flat jāla · three central repeats", "Same orthographic scale and finish · 4 u per vertical repeat")
    for col, (name, mesh) in enumerate((("Existing standalone jāla study", legacy), ("v10.4 · middle relief", revised))):
        x = 52 + col * 632
        y = 160
        draw.text((x, y - 30), name, font=font(21, serif=True), fill=INK)
        plate.paste(render(mesh, FRONT, (616, 428), 30), (x, y))
        draw.rectangle((x, y, x + 615, y + 427), outline=LINE)
    draw.text((54, 608), "The legacy study is shown at a 4 u repeat. v10.4 follows Fig. 49’s spacing and adds projecting outer courses.",
              font=font(16), fill=MUTED)
    plate.save(destination, optimize=True)


def section_plate(destination, grids):
    fig, axes = plt.subplots(2, 2, figsize=(13.2, 7.9), facecolor=PAPER, layout="constrained")
    fig.suptitle("Sections through the ornament", fontsize=22, color=INK)
    summaries = {}
    for ax in axes.flat:
        ax.set_facecolor(BACK_RGB)
        ax.grid(alpha=.3)
        ax.axhline(0, color="#8d8174", lw=.8, ls=":")
        ax.set_ylabel("Outward depth (u)")
    for (name, depth), color in zip(study.DEPTHS.items(), COLORS, strict=False):
        x, z, front = grids[f"jala-{name}"]
        idx = int(np.abs(z - 5.15).argmin())
        axes[0, 0].plot(x, front[idx], color=color, lw=1.45, label=f"{name.title()} · {depth:.2f} u peak")
        summaries[f"jala-{name}"] = {"z": float(z[idx]), "section_min_depth": float(front[idx].min()),
                                     "section_max_depth": float(front[idx].max())}
    axes[0, 0].axhline(-study.BACKING, color=MUTED, lw=.9)
    axes[0, 0].set(title=f"Jāla · horizontal cut at z = {z[idx]:.2f} u", xlabel="Across panel x (u)")
    axes[0, 0].legend(frameon=False, loc="lower left", ncol=2, fontsize=8)
    for ax, name, axis, point, heading in (
        (axes[0, 1], "linear-complete", "z", 1.48, "Linear gavākṣa · through the ribs"),
        (axes[1, 0], "pipal-leaf", "z", 2.20, "Pipal leaf · through the shoulders"),
        (axes[1, 1], "cardinal-border", "x", .88, "Cardinal border · through outer courses"),
    ):
        x, z, front = grids[name]
        if axis == "z":
            index = int(np.abs(z - point).argmin())
            cut, abscissa, ordinate, across = z[index], x, front[index], "x"
        else:
            index = int(np.abs(x - point).argmin())
            cut, abscissa, ordinate, across = x[index], z, front[:, index], "z"
        ax.plot(abscissa, ordinate, lw=1.6, color=COLORS[0])
        ax.fill_between(abscissa, -study.BACKING, ordinate, color="#c3a378", alpha=.48)
        ax.set(title=heading, xlabel=f"{across} (u) at {axis} = {cut:.2f} u")
        summaries[name] = {axis: float(cut), "section_min_depth": float(ordinate.min()),
                           "section_max_depth": float(ordinate.max())}
    axes[0, 0].set_ylim(-.62, .68)
    fig.supxlabel("Depth 0 marks the recessed stone face. The shared backing ends at −0.52 u. Depths are design trials without physical scale.", color=MUTED, fontsize=10)
    fig.savefig(destination, dpi=154)
    plt.close(fig)
    return summaries


def diagram_motif(ax, x, z, complete, hand, color):
    parts = study.complete() if complete else study.partial()
    for shape in parts.values():
        shape = study.mirror(shape) if hand == "right" else shape
        for polygon in study.polygon_members(shape):
            u, v = np.asarray(polygon.exterior.coords).T
            ax.fill(u + x, v + z, color=color, alpha=.70, linewidth=0)


def topology_plate(destination):
    fig, axes = plt.subplots(1, 2, figsize=(12.5, 7.6), facecolor=PAPER, layout="constrained")
    fig.suptitle("Bijamaṇḍal latā fragment · comparison of motif relationships", fontsize=20, color=INK)
    left, right = axes
    for ax in axes:
        ax.set_facecolor(BACK_RGB)
        ax.set_aspect("equal")
        ax.set(xlim=(-8.0, 8.0), ylim=(-.6, 12.8))
        ax.set_xticks([])
        ax.set_yticks([])
        ax.axvline(0, color="#a6aaa6", lw=.8, ls=":")
    left.set_title("Fig. 48 · surviving arrangement, schematic", fontsize=12)
    right.set_title("Fig. 49 · three-repeat reconstruction", fontsize=12)
    for x, z in ((0, 0), (0, 4)):
        left.add_patch(mpatches.Ellipse((x, z + 1.2), 3.1, 2.45, fill=False, ec=OBSERVED, lw=2.2))
        left.text(x, z + 1.2, "C", color=OBSERVED, va="center", ha="center", fontweight="bold")
    for x, z in ((-4.3, .9), (4.3, .9), (-2.8, 3.0), (2.8, 3.0), (-4.3, 5.0), (4.3, 5.0), (-2.8, 7.1), (2.8, 7.1)):
        left.scatter(x, z, ec=OBSERVED, fc=BACK_RGB, marker="<" if x < 0 else ">", s=95, lw=1.6)
    for x, z in ((-3.1, 2.4), (3.4, 2.4), (-3.5, 4.5), (3.5, 4.5)):
        left.add_patch(mpatches.Rectangle((x - .36, z - .25), .72, .50, fill=False, ec=OBSERVED, lw=1))
    left.axhspan(8.35, 12.7, color="#ded6cb", alpha=.34)
    left.text(0, 10.25, "Third complete repeat\nadded from the comparative pattern", ha="center", va="center", color=MUTED, fontsize=10)
    left.text(0, 8.58, "Photograph does not resolve a complete upper repeat", ha="center", va="bottom", color=MUTED, fontsize=8)
    for name, x, z in study.placements():
        diagram_motif(right, x, z, name == "complete", "right" if name.startswith("right") else "left", INFERRED)
    for y in range(0, 13, 2):
        right.axhline(y, color="#c6b8a7", lw=.7, ls="--", zorder=0)
    for x in (-7.82, -7, -6, 6, 7, 7.82):
        right.plot([x, x], [0, 12], color=INFERRED, lw=.9)
    right.annotate("12 u central field", xy=(-6, -.22), xytext=(6, -.22),
                   arrowprops={"arrowstyle": "<->", "color": INFERRED}, ha="right", va="top", color=INFERRED, fontsize=9)
    fig.supxlabel("C  Complete axial motif     ◁ ▷  Staggered partials     □  Rectangular fields     ·     Diagram at left shows relationships without scale or a fragment outline.",
                  fontsize=10, color=MUTED)
    fig.savefig(destination, dpi=151)
    plt.close(fig)


def validate(name, mesh, grid):
    x, z, front = grid
    assert mesh.is_volume and mesh.body_count == 1, name
    assert front.min() == 0 and front.max() > 0, name
    assert np.isclose(mesh.bounds[0, 1], -study.BACKING), name
    return {"bounds_xyz": mesh.bounds.round(6).tolist(), "faces": len(mesh.faces),
            "watertight": mesh.is_watertight, "winding_consistent": mesh.is_winding_consistent,
            "connected_stone_bodies": mesh.body_count, "volume_units_cubed": float(mesh.volume),
            "maximum_sample_interval": round(float(max(x[1] - x[0], z[1] - z[0])), 6),
            "recess_to_peak": round(float(front.max()), 6), "backing_depth": study.BACKING,
            "recess_fraction": round(float(np.count_nonzero(front == 0) / front.size), 5)}


def export(mesh, destination):
    exportable = mesh.copy()
    # GLB Y is up and +Z faces the viewer's Front camera. Keep x left to right.
    exportable.apply_transform(np.eye(4)[[0, 2, 1, 3]])
    exportable.export(destination)
    reloaded = trimesh.load(destination, force="mesh", process=False)
    # Compare serialized bounds and topology in glTF coordinates before viewer upload.
    assert np.allclose(reloaded.bounds, exportable.bounds, atol=1e-6)
    assert len(reloaded.faces) == len(mesh.faces) and reloaded.is_volume


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--models", type=Path, default=ROOT / "viewer/generated/v10.4-review")
    parser.add_argument("--figures", type=Path, default=ROOT / "docs/figures")
    parser.add_argument("--checks", type=Path, default=ROOT / "geometry/verification/v10.4-review")
    args = parser.parse_args()
    for directory in (args.models, args.figures, args.checks):
        directory.mkdir(parents=True, exist_ok=True)

    save_json(args.checks / "figure49-landmarks.json", figure49_measurements())
    save_json(args.checks / "construction-controls.json", {
        "basis": "cubic Bézier, x across, z up, width in normalized units",
        "linear_left": [asdict(path) for path in study.LINEAR],
        "pipal_left": [asdict(path) for path in study.PIPAL],
        "border": [asdict(path) for path in study.BORDER],
        "jala_placements": list(study.placements()),
    })
    meshes, grids, checks = {}, {}, {}
    for name, mesh, grid in study.built_study():
        checks[name] = validate(name, mesh, grid)
        export(mesh, args.models / f"{name}.glb")
        meshes[name], grids[name] = mesh, grid
    normalized = [grids[f"jala-{name}"][2] / depth for name, depth in study.DEPTHS.items()]
    assert all(np.allclose(front, normalized[0], atol=1e-12) for front in normalized[1:])
    placement = list(study.placements())
    assert [z for name, _, z in placement if name == "complete"] == [0, 4, 8]
    assert [(x, z) for name, x, z in placement if name == "left partial"] == [(-4, 0), (-2, 2), (-4, 4), (-2, 6), (-4, 8)]
    assert [(x, z) for name, x, z in placement if name == "right partial"] == [(4, 0), (2, 2), (4, 4), (2, 6), (4, 8)]

    complete_face = union_all(list(study.complete().values()))
    partial_face = union_all(list(study.partial().values()))
    overlap = [complete_face.intersection(affinity.translate(partial_face, -2, z)).area
               for z in (-study.STAGGER, study.STAGGER)]
    assert min(overlap) > .05

    def destination(name):
        return args.figures / (PREFIX + name + ".png")

    construction_plate(destination("construction"))
    render_plate(destination("isolated"), "Linear Bhūmija gavākṣa · isolated components",
                 "Matched orthographic views · single connected stone relief per component",
                 [("A · Complete motif", meshes["linear-complete"]), ("A · Left partial at the inner seam", meshes["linear-partial"])], [58, 58])
    render_plate(destination("pipal-border"), "Pipal-leaf relief and cardinal border",
                 "Matched orthographic views · after Bijamaṇḍal and Un",
                 [("C · Independent pipal-leaf relief", meshes["pipal-leaf"]), ("D · Scroll strip and projecting courses", meshes["cardinal-border"])], [52, 52])
    render_plate(destination("jala-depths"), "Interlocking jāla · three depth trials",
                 "Orthographic views at the same scale · uniform stone colour and lighting",
                 [(f"{name.title()} · {depth:.2f} u", meshes[f"jala-{name}"]) for name, depth in study.DEPTHS.items()], [22] * 3)
    matched_panel_plate(destination("jala-front"), meshes["jala-middle"])
    topology_plate(destination("fragment-comparison"))
    checks["sections"] = section_plate(destination("sections"), grids)
    checks["jala_pattern"] = {"nominal_field_width": study.FIELD_WIDTH, "panel_height": 3 * study.REPEAT,
                             "central_motif_repeat": study.REPEAT, "stagger": study.STAGGER,
                             "complete_placements": 3, "partial_placements": 10,
                             "inboard_partial_overlap_with_adjacent_whole_units_squared": [round(n, 6) for n in overlap],
                             "normalized_front_identical_across_depth_trials": True}
    save_json(args.checks / "geometry-checks.json", checks)
    print(f"Verified and exported {len(meshes)} single-shell GLBs to {args.models}")


if __name__ == "__main__":
    main()
