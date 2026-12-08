"""Export and compare the revised flat relief. Source-image diagnostics are local only."""

import argparse
import json
from pathlib import Path
import subprocess
import tempfile

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage
from scipy.interpolate import RegularGridInterpolator
from shapely import contains_xy, union_all
from shapely.geometry import box

import gavaksha_v10_4 as baseline
import gavaksha_v10_4b as design
from render_kutastambha_v10_3 import BACK, FRONT, INK, LINE, MUTED, OBLIQUE, PAPER, font, render, title
from study_v10_4_gavaksha import export, save_json

ROOT = Path(__file__).resolve().parents[1]
PREFIX = "v10.4b-"
LIVE = .08
PITCHES = (.055, design.PITCH, .025)
BEVELS = (.055, design.BEVEL, .135)
PIPAL_BOUNDS = (-2.24, 0, 2.24, 5.55)
PARTIAL_BOUNDS = (-2.34, -.04, .24, 2.8)
WHOLE_BOUNDS = (-3.18, -.08, 3.18, 4.10)


def build_grid(layers, bounds=design.PANEL_BOUNDS, pitch=design.PITCH, bevel=design.BEVEL):
    return baseline.relief_grid(layers, bounds, design.DEPTH, pitch, bevel_width=bevel)


def positive(layers):
    # Exclude the low seat below the recessed rectangular bays from the raised plan.
    return union_all([shape for shape, level in layers if level >= .4])


def junctions(motifs, joinery, main):
    connections = {}
    complete = [(z, land) for kind, _, z, land, _ in motifs if kind == "complete"]
    for kind, x, z, land, _ in motifs:
        if kind == "complete":
            continue
        tag = f"x{x:+g}-z{z:g}"
        if abs(x) == 2:
            for level, other in complete:
                if abs(z - level) == baseline.STAGGER:
                    connections[f"{tag}-to-axial-z{level:g}"] = land.intersection(other).intersection(main)
        else:
            connections[f"{tag}-to-course-pier"] = land.intersection(joinery)
    for z in (4., 8.):
        # A raised patch must bridge both sides of the shared repeat boundary.
        connections[f"axial-crest-foot-z{z:g}"] = main.intersection(box(-.57, z - .12, .57, z + .12))
    assert len(connections) == 16 and min(shape.area for shape in connections.values()) > .08
    return connections


def raster_connectivity(grid, connections):
    x, z, height = grid
    xx, zz = np.meshgrid(x, z)
    active = (height >= LIVE) & (np.abs(xx) <= 6)
    labels, count = ndimage.label(active)
    populations = np.bincount(labels[active])
    largest = int(populations.argmax())
    main = labels == largest
    spacing_area = (x[1] - x[0]) * (z[1] - z[0])
    joints = {name: float(np.count_nonzero(contains_xy(shape, xx, zz) & main) * spacing_area)
              for name, shape in connections.items()}
    return {"raised_components": count, "largest_component_fraction": float(main.sum() / active.sum()),
            "coverage_in_central_field": float(active.sum() / np.count_nonzero(np.abs(xx) <= 6)),
            "joint_area_in_largest_component_u2": joints}


def sensitivity(layers, connections):
    fine = build_grid(layers, pitch=PITCHES[-1])
    fine_x, fine_z, fine_height = fine
    comparison_points = np.stack(np.meshgrid(fine_z, fine_x, indexing="ij"), axis=-1)
    report = []
    for pitch in PITCHES:
        for bevel in BEVELS:
            grid = build_grid(layers, pitch=pitch, bevel=bevel)
            x, z, height = grid
            mesh = baseline.stone_mesh(*grid)
            assert mesh.is_volume and mesh.body_count == 1 and np.isclose(height.max(), design.DEPTH)
            sampled = RegularGridInterpolator((z, x), height)(comparison_points)
            differences = sampled - fine_height
            connectivity = raster_connectivity(grid, connections)
            assert min(connectivity["joint_area_in_largest_component_u2"].values()) > .01
            report.append({"requested_pitch_u": pitch, "maximum_mesh_interval_u": float(max(x[1] - x[0], z[1] - z[0])),
                           "bevel_u": bevel, "faces": len(mesh.faces), "watertight_single_stone": True,
                           "peak_u": float(height.max()), "volume_u3": float(mesh.volume),
                           "rms_depth_delta_from_fine_nominal_u": float(np.sqrt(np.mean(differences**2))),
                           "max_depth_delta_from_fine_nominal_u": float(np.max(np.abs(differences))), **connectivity})
    return report


def compare_mask(reference, model, window):
    r, m = reference[window], model[window]
    return {"samples": int(window.sum()), "reference_positive_fraction": float(r.mean()),
            "model_positive_fraction": float(m.mean()), "agreement": float((m == r).mean()),
            "positive_iou": float((m & r).sum() / (m | r).sum()),
            "negative_iou": float((~m & ~r).sum() / (~m | ~r).sum())}


def source_masks(pdf, panels, figures, checks, private):
    calibration = json.loads((ROOT / "geometry/verification/v10.4-review/figure49-landmarks.json").read_text())
    with tempfile.TemporaryDirectory(prefix="gavaksha-source-") as workspace:
        out = Path(workspace) / "fig49"
        subprocess.run(["pdftoppm", "-f", "19", "-l", "19", "-r", "230", "-singlefile", "-gray", str(pdf), str(out)], check=True)
        crop = calibration["raster"]["crop_left_top_right_bottom"]
        gray = np.asarray(Image.open(out.with_suffix(".pgm")).crop(crop))

    # The source landmarks fix alignment before scoring either design.
    row, col = np.indices(gray.shape)
    x, z = (col - 316) * 12 / 444, (471 - row) * 4 / 151
    developed = (abs(x) < 5.96) & (z > .04) & (z < 11.88)
    developed &= ((z < 10.28) | (abs(x) < 3.03)) & ((z < 10.9) | (abs(x) < 1.06))
    axial = developed & (abs(x) < 2.16) & (z % 4 > .23) & (z % 4 < 2.59)
    model_masks = {name: contains_xy(positive(layers), x, z) for name, layers in panels.items()}
    all_checks = {}
    for threshold in (98, 125, 157):
        # Opening removes isolated pen lines from the dark infill mask. It uses no photograph.
        ref = ~ndimage.binary_opening(gray < threshold, iterations=2)
        all_checks[str(threshold)] = {name: {"developed_field": compare_mask(ref, mask, developed),
                                             "three_axial_window_belts": compare_mask(ref, mask, axial)}
                                      for name, mask in model_masks.items()}
    save_json(checks / "figure49-mask-checks.json", {
        "reference": "Hardy Fig. 49 drawing, developed central field. No photographic pixels.",
        "registration": "x = (col - 316) * 12/444, z = (471 - row) * 4/151. No fitted offset or rotation.",
        "developed_window": "Central field with unfinished lower outlines and blank top corners excluded. See source_masks().",
        "axial_window": "x within ±2.16 u, z within .23–2.59 u above each central baseline.",
        "nominal_ink_threshold": 125, "opening_iterations": 2,
        "classification": "Dark infill is recessed. Light paper within the evaluated area is treated as stone, including lightly outlined courses. Model plan excludes the low bay seats.",
        "statistics_by_threshold": all_checks,
    })
    mask_plate(figures / (PREFIX + "masks.png"), model_masks, developed, all_checks["125"])
    if private:
        ref = ~ndimage.binary_opening(gray < 125, iterations=2)
        new = model_masks["v10.4b"]
        overlay = np.full((*gray.shape, 3), (110, 110, 110), dtype=np.uint8)
        overlay[developed & ref & new] = (234, 230, 204)
        overlay[developed & ~ref & ~new] = (45, 53, 58)
        overlay[developed & ref & ~new] = (177, 91, 61)
        overlay[developed & ~ref & new] = (70, 136, 154)
        crops = [Image.fromarray(np.uint8(np.where(developed, mask * 235, 110))).convert("RGB")
                 for mask in (ref, *model_masks.values())]
        crops.append(Image.fromarray(overlay))
        sheet = Image.new("RGB", (1890, 621), PAPER)
        draw = ImageDraw.Draw(sheet)
        title(draw, "Private Figure 49 registration", "Grey marks excluded pixels. Rust marks reference stone only. Blue marks model stone only.")
        for i, (label, im) in enumerate(zip(("Figure 49 mask", "v10.4 plan", "v10.4b plan", "Revised alignment"), crops, strict=True)):
            px = 21 + i * 469
            draw.text((px, 128), label, font=font(17), fill=INK)
            sheet.paste(im.crop((92, 21, 540, 472)), (px, 150))
        sheet.save(private / "figure49-aligned-masks.png")


def mask_plate(destination, masks, window, results):
    plate = Image.new("RGB", (1110, 697), PAPER)
    draw = ImageDraw.Draw(plate)
    title(draw, "Raised stone and recessed fields", "Model masks in the same Figure 49 comparison window · raised stone shown light")
    for i, (name, model) in enumerate(masks.items()):
        x = 52 + 517 * i
        values = np.where(window, np.where(model, 236, 51), 151)
        patch = Image.fromarray(np.uint8(values)).crop((92, 21, 540, 472)).convert("RGB")
        plate.paste(patch, (x, 163))
        draw.text((x, 132), name, font=font(21, serif=True), fill=INK)
        stats = results[name]["developed_field"]
        draw.text((x, 635), f"Figure 49 overlap · Stone {stats['positive_iou']:.1%} · Recess {stats['negative_iou']:.1%}", font=font(17), fill=MUTED)
    plate.save(destination, optimize=True)


def raking(grid, cell, scale):
    x, z, front = grid
    dz, dx = np.gradient(front, z, x)
    angle = np.deg2rad(14)
    key = (-np.cos(angle), np.sin(angle))
    diffuse = np.clip((-dx * key[0] + key[1]) / np.sqrt(1 + dx**2 + dz**2), 0, 1)
    horizon = front + np.tan(angle) * (x - x[0])
    shade = np.maximum.accumulate(horizon, axis=1) - horizon > .009
    shading = .41 + .59 * np.where(shade, 0, diffuse)
    rgb = np.uint8(np.clip(shading[::-1, :, None] * [215, 184, 148], 0, 255))
    w, h = np.rint(np.array([np.ptp(x), np.ptp(z)]) * scale).astype(int)
    surface = Image.fromarray(rgb).resize((w, h), Image.Resampling.BILINEAR)
    canvas = Image.new("RGB", cell, BACK)
    canvas.paste(surface, ((cell[0] - w) // 2, (cell[1] - h) // 2))
    return canvas


def matched_plate(destination, heading, subtitle, rows, scale, *, cell=(480, 398)):
    w, h = cell
    plate = Image.new("RGB", (3*w + 136, 134 + (h + 52) * len(rows)), PAPER)
    draw = ImageDraw.Draw(plate)
    title(draw, heading, subtitle)
    for r, (label, grid) in enumerate(rows):
        mesh = baseline.stone_mesh(*grid)
        y = 154 + r * (h + 52)
        draw.text((53, y - 31), label, font=font(21, serif=True), fill=INK)
        for col, (view, angle) in enumerate((("Front", FRONT), ("Oblique", OBLIQUE), ("Front · raking light", None))):
            x = 52 + col * (w + 16)
            shape = (w, h - 24)
            patch = render(mesh, angle, shape, scale) if angle else raking(grid, shape, scale)
            plate.paste(patch, (x, y + 23))
            draw.rectangle((x, y, x + w - 1, y + h - 1), outline=LINE)
            draw.text((x + 13, y + 6), view, font=font(15, weight="bold"), fill=MUTED)
    plate.save(destination, optimize=True)


def sections(destination, sets):
    fig, axes = plt.subplots(2, 2, figsize=(12.4, 8), layout="constrained", facecolor=PAPER)
    fig.suptitle("Sections through the stone", fontsize=22, color=INK)
    stats = {}
    for ax, (label, key, axis, at) in zip(axes.flat, (
        ("Jāla · through the arches and rectangular bays", "jala", "z", 5.20),
        ("Jāla · through the crest curls and inner pendant", "jala", "x", -.34),
        ("Pipal leaf · through the returning ribs", "pipal", "z", 2.63),
        ("Jāla · through a course pier and treads", "jala", "x", -3.50),
    ), strict=True):
        ax.set_facecolor(np.array(BACK) / 255)
        for row, (name, grid) in enumerate(sets[key]):
            x, z, height = grid
            fixed, varying = (z, x) if axis == "z" else (x, z)
            field = height if axis == "z" else height.T
            i = int(np.searchsorted(fixed, at, side="right") - 1)
            weight = (at - fixed[i]) / (fixed[i + 1] - fixed[i])
            profile = (1 - weight) * field[i] + weight * field[i + 1]
            ax.plot(varying, profile, lw=1.35, color=("#896e5c", "#31566e")[row], label=name)
            stats.setdefault(label, {})[name] = {"axis": axis, "cut_u": at, "min_u": float(profile.min()), "max_u": float(profile.max())}
        ax.fill_between(varying, -baseline.BACKING, profile, color="#c1a682", alpha=.36)
        ax.axhline(0, color="#8d8174", lw=.7, ls=":")
        ax.set(title=label, xlabel=f"{'x' if axis == 'z' else 'z'} (u) at {axis} = {at:g} u", ylabel="Outward depth (u)", ylim=(-.60, .38))
        ax.grid(alpha=.25)
    axes[0][0].legend(frameon=False, loc="lower right")
    fig.supxlabel("The recess datum is 0 u. The backing ends at −0.52 u. The 0.34 u peak is a model choice.", color=MUTED, fontsize=10)
    fig.savefig(destination, dpi=146)
    plt.close(fig)
    return stats


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-pdf", type=Path)
    parser.add_argument("--private-review", type=Path, help="Write aligned source masks outside the repository")
    parser.add_argument("--models", type=Path, default=ROOT / "viewer/generated/v10.4b-review")
    parser.add_argument("--figures", type=Path, default=ROOT / "docs/figures")
    parser.add_argument("--checks", type=Path, default=ROOT / "geometry/verification/v10.4b-review")
    args = parser.parse_args()
    if args.private_review and (not args.source_pdf or args.private_review.resolve().is_relative_to(ROOT)):
        parser.error("--private-review requires --source-pdf and a directory outside the repository")
    for directory in (args.models, args.figures, args.checks, args.private_review):
        if directory:
            directory.mkdir(parents=True, exist_ok=True)

    layers, motifs, joinery, face = design.panel()
    assert len(list(baseline.polygon_members(face))) == 1
    connections = junctions(motifs, joinery, face)
    previous = baseline.jala_layers()
    old_jala = build_grid(previous, bevel=.096)
    revised_jala = build_grid(layers)
    old_pipal = build_grid([(shape, .93) for shape in baseline.pipal_leaf().values()], PIPAL_BOUNDS, .026, .096)
    revised_pipal = build_grid(design.pipal().layers(), PIPAL_BOUNDS, .026)
    assets = {"jala-middle": revised_jala, "pipal-leaf": revised_pipal,
              "linear-complete": build_grid(design.complete().layers(), WHOLE_BOUNDS, .026),
              "partial-inboard": build_grid(design.partial(inboard=True).layers(), PARTIAL_BOUNDS, .026),
              "partial-outboard": build_grid(design.partial(inboard=False).layers(), PARTIAL_BOUNDS, .026)}
    glbs = {}
    for name, grid in assets.items():
        mesh = baseline.stone_mesh(*grid)
        assert mesh.is_volume and mesh.body_count == 1
        export(mesh, args.models / f"{name}.glb")
        glbs[name] = {"vertices": len(mesh.vertices), "faces": len(mesh.faces), "watertight": True,
                      "bounds_xyz": mesh.bounds.tolist(), "peak_u": float(grid[2].max())}

    def figure(name):
        return args.figures / (PREFIX + name + ".png")

    jala_rows = [("v10.4 · review baseline", old_jala), ("v10.4b · revised stone and recessed fields", revised_jala)]
    matched_plate(figure("jala"), "Flat jāla · matched morphology study", "Three central repeats · common 0.34 u peak and view scale · light at 14° in the right column", jala_rows, 26)
    pipal_rows = [("v10.4 · review baseline", old_pipal), ("v10.4b · Bijamaṇḍal leaf from Figure 34", revised_pipal)]
    matched_plate(figure("pipal"), "Bijamaṇḍal pipal leaf", "Matched orthographic views · lobed crown, return ribs, central drop and basal bud", pipal_rows, 48, cell=(406, 340))
    matched_plate(figure("components"), "Linear gavākṣa · complete and partial forms", "Purpose-built partials have a socket pier for the adjoining courses and motifs", [
        ("Complete motif", assets["linear-complete"]), ("Inboard partial", assets["partial-inboard"]),
        ("Outboard partial", assets["partial-outboard"])], 68, cell=(480, 345))
    cuts = sections(figure("sections"), {"jala": jala_rows, "pipal": pipal_rows})
    field = box(-6, 0, 6, 12)
    save_json(args.checks / "geometry-checks.json", {
        "panel_grid_u": [baseline.FIELD_WIDTH, baseline.REPEAT, baseline.STAGGER, baseline.MOTIF_WIDTH, baseline.BORDER_WIDTH], "depth_u": design.DEPTH, "backing_u": baseline.BACKING,
        "ornamental_plan_coverage": {"v10.4": positive(previous).intersection(field).area / field.area,
                                     "v10.4b": positive(layers).intersection(field).area / field.area},
        "connected_central_stone_plan_faces": 1, "live_relief_cutoff_u": LIVE,
        "junction_overlap_plan_u2": {name: shape.area for name, shape in connections.items()},
        "joints": {"outer_partials_to_bays": 6, "inner_partial_to_axial_overlaps": 8, "axial_crest_foot_joints": 2},
        "nominal_connectivity": raster_connectivity(revised_jala, connections), "sections": cuts,
        "glbs": glbs, "sensitivity": sensitivity(layers, connections),
    })
    if args.source_pdf:
        source_masks(args.source_pdf, {"v10.4": previous, "v10.4b": layers}, args.figures, args.checks, args.private_review)
    print(f"Verified {len(assets)} flat reliefs and {len(PITCHES) * len(BEVELS)} sensitivity builds.")


if __name__ == "__main__":
    main()
