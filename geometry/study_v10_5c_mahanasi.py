"""Generate matched v10.5c aperture studies for one east H1 cardinal face."""

import argparse
import hashlib
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import trimesh as tm
from shapely import union_all

from bijamandal_v9_4_first_bhumi import T
from kutastambha_v10_3 import Slice
from mahanasi_v10_5c import APERTURE_COMPONENTS, APERTURES, accepted_components, components, dimensions, onion_frame
from render_kutastambha_v10_3 import INK, LINE, MUTED, PAPER
from study_v10_3b_kutastambhas import native_mesh
from study_v10_4_gavaksha import save_json
from study_v10_5_mahanasi import BOTTOM, ELEVATION_FRAME, GENERATED, MAH, ROOT, TOP, cardinal_plate, export, extract_context, reframe
from study_v10_5b_mahanasi import comparative_detail, draw_shape, sections
from verify_v10_5b_mahanasi import BOWL, SEAT, THROAT, measure, stone_cut

LABELS = {"A": "A · Existing opening", "B": "B · Intermediate opening", "C": "C · Source-led opening"}
COLORS = {"A": "#746289", "B": "#9c4a2c", "C": "#256879"}
# Right inner rim of the drawing, with the same crest-to-sill scale as v10.5b.
FIGURE_24G = {"Aperture crown": (137, 164), "Right inner spring": (181, 214), "Sill": (259, 278)}


def aperture_plate(path):
    fig, ax = plt.subplots(figsize=(7.8, 7.1), layout="constrained", facecolor=PAPER)
    fig.suptitle("Mahānāsī · aperture proportions", fontsize=21, color=INK)
    ax.plot(*onion_frame().exterior.xy, color="#7f7367", lw=1.5, label="Retained onion gable")
    for aperture in APERTURES:
        ax.plot(*aperture.outline.exterior.xy, lw=2.05, color=COLORS[aperture.name], label=LABELS[aperture.name])
    landmarks = {}
    for i, (name, (px, py)) in enumerate(FIGURE_24G.items()):
        x, z = (px - 137)*.81/260, .155 + (278 - py)*.81/260
        landmarks[name] = [x, z]
        ax.scatter(x, z, marker="+", color=INK, s=65, zorder=4, label="Figure 24g" if i == 0 else None)
        dx, dz = (.021, .013) if i else (-.057, -.027)
        ax.annotate(name, (x, z), (x+dx, z+dz), fontsize=8.5, color=INK,
                    ha="left" if i else "right", arrowprops={"arrowstyle": "-", "color": LINE})
    ax.set(xlim=(-.49, .56), ylim=(.015, .93), xlabel="Across the cardinal face (u)", ylabel="Elevation (u)")
    ax.axvline(0, color=LINE, lw=.8, zorder=0)
    ax.set_facecolor(PAPER)
    ax.set_aspect("equal")
    ax.legend(frameon=False, loc="lower center", ncol=2, fontsize=8.5)
    fig.supxlabel("The three openings use the same gable and sill datum. The drawing landmarks have no physical scale.",
                  fontsize=8, color=MUTED)
    fig.savefig(path, dpi=155)
    plt.close(fig)
    return landmarks


def matched_sections(path, cases, retained):
    fig, axes = plt.subplots(2, 3, figsize=(14, 10.5), layout="constrained", facecolor=PAPER)
    fig.suptitle("East cardinal shrine · matched assembled sections", fontsize=21, color=INK)
    comparisons = ((True, .000137, "Vertical · centreline"), (False, BOTTOM + .386*MAH, "Horizontal · shared level"))
    for col, (aperture, meshes) in enumerate(cases):
        for row, (vertical, level, caption) in enumerate(comparisons):
            ax = axes[row, col]
            for nodes, color, edge in ((retained, "#c8c0af", "#766e61"), (meshes, "#bc8966", "#815139")):
                for name, mesh in nodes.items():
                    axis = 1 if vertical else 2
                    if not mesh.bounds[0, axis] < level < mesh.bounds[1, axis]:
                        continue
                    cut = mesh
                    if vertical:
                        cut = tm.Trimesh(vertices=mesh.vertices[:, [0, 2, 1]], faces=mesh.faces, process=False)
                    shape, _ = stone_cut(Slice(cut), level)
                    colors = ("#875c48", "#57392f") if name in (BOWL, THROAT) else (color, edge)
                    draw_shape(ax, shape, *colors, alpha=.78)
            if not vertical:
                bore = union_all([stone_cut(Slice(meshes[name]), level)[0] for name in (BOWL, THROAT)])
                draw_shape(ax, aperture.air(level, bore), "#9ec9cf", "#346774", alpha=.55)
            ax.set(xlim=(14.65, 18.55), ylim=(BOTTOM-.14, TOP+.31) if vertical else (-2.95, 2.95),
                   xlabel="Radial distance east (m)", ylabel=("Elevation (m)" if vertical else "Across face (m)") if col == 0 else "")
            ax.set_title(f"{LABELS[aperture.name]}\n{caption}", fontsize=11, color=INK)
            ax.set_facecolor(PAPER)
            ax.set_aspect("equal")
            ax.grid(alpha=.17)
    fig.supxlabel("Light stone · retained H1     |     Dark stone · shrine trial     |     Blue · protected air at the same absolute elevation",
                  fontsize=9, color=INK)
    fig.savefig(path, dpi=141)
    plt.close(fig)


def fingerprint(path):
    with path.open("rb") as data:
        return hashlib.file_digest(data, "sha256").hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive-dir", type=Path, default=GENERATED)
    parser.add_argument("--output", type=Path, default=GENERATED / "v10.5c-study")
    parser.add_argument("--figures", type=Path, default=ROOT / "docs/figures")
    parser.add_argument("--checks", type=Path, default=ROOT / "geometry/verification/v10.5c-study")
    args = parser.parse_args()
    for path in (args.output, args.figures, args.checks):
        path.mkdir(parents=True, exist_ok=True)
    archives = {}
    for name, height in (("H2", 85.76), ("H3", 96.29), ("H1", 82.49)):
        source = args.archive_dir / f"bijamandal_v10_4c-{name.lower()}.glb"
        archive = tm.load(source, force="scene")
        actual = float(archive.extents[1])
        assert abs(actual - height) < .005, (name, actual, height)
        archives[name] = {"height_m": actual, "sha256": fingerprint(source)}
    context = extract_context(archive)
    context[SEAT] = native_mesh(archive, SEAT)
    baseline = accepted_components()
    placed_baseline = reframe(baseline)
    figure = lambda name: args.figures / f"v10.5c-{name}.png"
    landmarks = aperture_plate(figure("aperture-landmarks"))
    groups = {case.name: components(case, baseline) for case in APERTURES}
    world = {name: reframe(model) for name, model in groups.items()}
    cardinal_plate(figure("east-cardinal-comparison"), context, {LABELS[name]: meshes for name, meshes in world.items()})
    comparative_detail(figure("raking-light"), {LABELS[name]: meshes for name, meshes in groups.items()})
    records = {}
    for case in (APERTURES[1], APERTURES[0], APERTURES[2]):
        name = case.name
        fixed = sorted(set(baseline) - APERTURE_COMPONENTS)
        for part in fixed:
            assert np.array_equal(groups[name][part].vertices, baseline[part].vertices), part
            assert np.array_equal(groups[name][part].faces, baseline[part].faces), part
        tested, retained = measure(archive, groups[name], world[name], placed_baseline, opening_air=case.air)
        assert len(tested["excluded_east_carving_for_local_substitution"]) == 19
        records[name] = {"opening": dimensions(case), "identical_retained_components": fixed, **tested}
        export(groups[name], args.output / f"shrine-{name.lower()}.glb", ELEVATION_FRAME)
        export({**context, **world[name]}, args.output / f"east-{name.lower()}.glb", T)
        save_json(args.checks / f"aperture-{name.lower()}.json", records[name])
        print(f"Verified {LABELS[name]} on {len(tested['horizontal_planes'])} horizontal planes", flush=True)
    matched_sections(figure("matched-sections"), [(case, world[case.name]) for case in APERTURES], retained)
    sections(figure("b-assembled-sections"), world["B"], retained, revision="v10.5c B", opening_air=APERTURES[1].air,
             cut_u=APERTURES[1].centre[1]+.0001)
    save_json(args.checks / "comparison.json", {"retained_archives": archives, "figure_24g_landmarks_u": landmarks,
              "variants": {name: record["opening"] for name, record in records.items()}})


if __name__ == "__main__":
    main()
