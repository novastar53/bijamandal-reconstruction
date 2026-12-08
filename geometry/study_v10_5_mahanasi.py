"""Generate isolated v10.5 reliefs and one east cardinal-face study per recess."""

import argparse
import re
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import trimesh as tm
from PIL import Image, ImageDraw
from shapely.geometry import MultiPoint
from shapely.ops import unary_union

from bijamandal_v9_4_first_bhumi import T, Ti
from bijamandal_v9_7_latas import MAH, MAW, MAZ, radius
from bijamandal_v10_0_access import EXTRA
from kutastambha_v10_3 import Slice
from mahanasi_v10_5 import (APERTURE_CENTRE, BORE_DEPTHS, CUP_LIP, ELEVATION_FRAME,
                           monumental_gavaksha, outline, shrine_supports)
from render_kutastambha_v10_3 import BACK, FRONT, INK, LINE, MUTED, OBLIQUE, PAPER, SIDE, font, project, render, title
from study_v10_3b_kutastambhas import native_mesh
from study_v10_4_gavaksha import save_json
from study_v10_4c_lata import east_render

ROOT = Path(__file__).resolve().parents[1]
GENERATED = ROOT / "viewer/generated"
BOTTOM, TOP = MAZ + EXTRA, MAZ + EXTRA + MAH
FIRST_CHAIN = re.compile(r"^[SN][1-4]-[1-6]$")


def reframe(parts):
    placed = {}
    for name, mesh in parts.items():
        stone = mesh.copy()
        x, y, z = mesh.vertices.T
        level = BOTTOM + z * MAH
        radial = np.fromiter((radius(height - EXTRA) for height in level), dtype=float, count=len(level))
        stone.vertices = np.c_[radial + .38 + MAW * y, -MAW * x, level]
        placed[name] = stone
    return placed


def extract_context(archive):
    parts = {}
    for node in archive.graph.nodes_geometry:
        if not (node.startswith(("bhadra_", "tier_backing", "upper_backing", "cornice", "kutastambha_b2_"))
                or FIRST_CHAIN.match(node) or node == "gavaksha_jala_east"
                or (node.startswith(("lata_spine", "lata_rail_")) and node.endswith("_0"))):
            continue
        transform, key = archive.graph[node]
        world = tm.transform_points(tm.bounds.corners(archive.geometry[key].bounds), Ti @ transform)
        lo, hi = world.min(axis=0), world.max(axis=0)
        if hi[0] < 13.8 or hi[1] < -6.3 or lo[1] > 6.3 or hi[2] < 21.65 or lo[2] > 30.5:
            continue
        mesh = native_mesh(archive, node)
        color = np.median(mesh.visual.face_colors, axis=0).astype(np.uint8)
        for origin, normal in (((14., 0, 0), (1, 0, 0)), ((0, -6.3, 0), (0, 1, 0)),
                               ((0, 6.3, 0), (0, -1, 0)), ((0, 0, 21.65), (0, 0, 1)),
                               ((0, 0, 30.5), (0, 0, -1))):
            if not len(mesh.faces):
                break
            mesh = mesh.slice_plane(origin, normal)
        if len(mesh.faces):
            mesh.visual.face_colors = color
            parts[node] = mesh
    return parts


def section_union(slices, z):
    return unary_union([mesh.footprint(z) for mesh in slices])


def measure(archive, context, groups):
    seat = Slice(native_mesh(archive, "mahanasi_seat_0"))
    lata = Slice(context["gavaksha_jala_east"])
    neighbours = [Slice(mesh) for key, mesh in context.items() if FIRST_CHAIN.match(key) or key.startswith("kutastambha_b2_")]
    trials = {}
    for name, parts in groups.items():
        sections = [Slice(mesh) for mesh in parts.values()]
        neck = Slice(parts["return_to_lata"])
        rows = []
        for z in np.linspace(BOTTOM + .04, TOP - .04, 100):
            face = section_union(sections, z)
            support = seat.footprint(z)
            external = face.difference(support)
            adjacent = []
            for neighbour in neighbours:
                segments = neighbour.segments(z)
                if len(segments):
                    adjacent.append(MultiPoint(segments.reshape(-1, 2)).convex_hull)
            gap = min((external.distance(other) for other in adjacent), default=None) if not external.is_empty else None
            rows.append({"elevation_m": float(z), "bearing_area_m2": float(face.intersection(support).area),
                         "minimum_gap_to_conservative_neighbour_hull_m": gap})
        end = []
        for z in np.linspace(TOP - .267, TOP - .021, 9):
            link = neck.footprint(z)
            end.append({"elevation_m": float(z), "contact_with_lata_m2": float(link.intersection(lata.footprint(z)).area)})
        trials[name] = {"bounds_m": tm.util.concatenate(list(parts.values())).bounds.tolist(), "sections": rows,
                        "neck_to_lata": end, "minimum_neighbour_gap_m": min(r["minimum_gap_to_conservative_neighbour_hull_m"] for r in rows if r["minimum_gap_to_conservative_neighbour_hull_m"] is not None),
                        "minimum_sampled_bearing_area_m2": min(row["bearing_area_m2"] for row in rows),
                        "number_of_positive_lata_contacts": sum(r["contact_with_lata_m2"] > 0 for r in end),
                        "mesh_parts": {key: {"watertight": mesh.is_watertight, "positive_volume": mesh.is_volume} for key, mesh in parts.items()}}
    return trials


def components_plate(path, groups):
    w, h = 381, 337
    plate = Image.new("RGB", (1244, 930), PAPER)
    draw = ImageDraw.Draw(plate)
    title(draw, "Mahānāsī · isolated stone components", "Normalized studies · onion frame, unfigured bowl, monster crest and streaming ears")
    for i, (caption, parts) in enumerate(groups.items()):
        y = 164 + i * 371
        draw.text((47, y - 27), caption, font=font(20, serif=True), fill=INK)
        mesh = tm.util.concatenate(list(parts.values()))
        for col, (label, view) in enumerate((("Front", FRONT), ("Oblique", OBLIQUE), ("Side", SIDE))):
            x = 46 + col * (w + 10)
            plate.paste(render(mesh, view, (w, h), 292), (x, y))
            draw.rectangle((x, y, x + w - 1, y + h - 1), outline=LINE)
            draw.text((x + 10, y + 8), label, font=font(14), fill=MUTED)
    plate.save(path, optimize=True)


def cardinal_plate(path, context, cases):
    w, h = 399, 381
    sheet = Image.new("RGB", (1310, 1007), PAPER)
    draw = ImageDraw.Draw(sheet)
    title(draw, "East cardinal shrine · H1 context", "Same cameras · retained bhadra, adjacent kūṭastambhas and v10.4c jāla")
    for column, (name, meshes) in enumerate(cases.items()):
        x = 46 + column * (w + 12)
        draw.text((x, 130), name, font=font(20, serif=True), fill=INK)
        assembled = tm.util.concatenate([*context.values(), *meshes.values()])
        for i, (label, view) in enumerate((("East elevation", (1., 0., 0.)), ("Oblique", (1., .37, .17)))):
            y = 164 + i * 412
            point = tm.Trimesh(vertices=[[17., 0, 26.0]], faces=[], process=False)
            origin = project(point, view)[0][0, :2]
            sheet.paste(east_render(assembled, view, (w, h), 31, origin), (x, y))
            draw.rectangle((x, y, x + w - 1, y + h - 1), outline=LINE)
            draw.text((x + 10, y + 8), label, font=font(14), fill=MUTED)
    sheet.save(path, optimize=True)


def section_plate(path, shallow, deep):
    fig, (front, section) = plt.subplots(1, 2, figsize=(12.2, 6.0), layout="constrained", facecolor=PAPER)
    fig.suptitle("Monumental gavākṣa · aperture and recess", fontsize=20, color=INK)
    outer, opening = outline()
    for line, color, text in ((outer, "#825235", "Onion envelope"), (opening, "#335772", "Open foot and aperture")):
        front.plot(*line.exterior.xy, color=color, lw=2, label=text)
    front.axhline(APERTURE_CENTRE[1], color="#8c7b60", ls="--", lw=.8, label="Horizontal cut")
    front.set(xlabel="Across the shrine (u)", ylabel="Elevation (u)", xlim=(-.5, .5), ylim=(0, 1))
    front.set_aspect("equal")
    for name, meshes, color in (("Shallow cup", shallow, "#335772"), ("Deep cup", deep, "#a5633a")):
        cut = Slice(meshes["recessed_cup"]).segments(APERTURE_CENTRE[1]+.000013)
        for i, line in enumerate(cut):
            section.plot(*line.T, color=color, lw=1.6, label=name if i == 0 else None)
    section.axhline(CUP_LIP, color="#8c7b60", ls="--", lw=.8, label="Lip datum")
    section.set(xlabel="Across the aperture (u)", ylabel="Outward depth (u)", title="Horizontal cut through the cup")
    for ax in (front, section):
        ax.set_facecolor(np.array(BACK)/255)
        ax.grid(alpha=.2)
        ax.legend(frameon=False)
    fig.supxlabel("Dimensions are model units. The monument photographs supply comparative morphology and relationships.", fontsize=9, color=MUTED)
    fig.savefig(path, dpi=148)
    plt.close(fig)


def export(parts, path, pose):
    scene = tm.Scene()
    for name, part in parts.items():
        mesh = part.copy()
        mesh.apply_transform(pose)
        scene.add_geometry(mesh, geom_name=name, node_name=name)
    scene.export(path)
    saved = tm.load(path, force="scene")
    assert set(saved.graph.nodes_geometry) == set(parts) and np.allclose(saved.bounds, scene.bounds, atol=2e-5)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, default=GENERATED / "bijamandal_v10_4c-h1.glb")
    parser.add_argument("--output", type=Path, default=GENERATED / "v10.5-study")
    parser.add_argument("--figures", type=Path, default=ROOT / "docs/figures")
    parser.add_argument("--checks", type=Path, default=ROOT / "geometry/verification/v10.5-study")
    options = parser.parse_args()
    for path in (options.output, options.figures, options.checks):
        path.mkdir(parents=True, exist_ok=True)
    archive = tm.load(options.archive, force="scene")
    assert np.isclose(archive.extents[1], 82.49, atol=2e-5)
    context = extract_context(archive)
    reference = {name: native_mesh(archive, name) for name in archive.graph.nodes_geometry
                 if name.startswith("mahanasi_") and name.endswith("_0")}
    ornaments, placed = {}, {}
    for name, depth in BORE_DEPTHS.items():
        ornaments[name] = monumental_gavaksha(depth)
        assembled = {**shrine_supports(), **ornaments[name]}
        placed[name] = reframe(assembled)
        export(assembled, options.output / f"cardinal-shrine-{name}.glb", ELEVATION_FRAME)
        export({**context, **placed[name]}, options.output / f"east-context-{name}.glb", T)
    isolated = {"Monumental gavākṣa · deep recess": ornaments["deep"],
                "Supporting courses, barrel and latā neck": shrine_supports()}
    components_plate(options.figures / "v10.5-isolated-components.png", isolated)
    cardinal_plate(options.figures / "v10.5-east-cardinal-comparison.png", context,
                   {"v10.4c retained reference": reference, "v10.5 shallow recess": placed["shallow"],
                    "v10.5 deep recess": placed["deep"]})
    section_plate(options.figures / "v10.5-recess-sections.png", ornaments["shallow"], ornaments["deep"])
    save_json(options.checks / "cardinal-interface-trials.json", {"baseline": "v10.4c H1", "archived_envelope_height_m": MAH,
              "archived_envelope_width_m": MAW, "height_range_m": [BOTTOM, TOP], "units_note": "All values describe prototype geometry",
              "trials": measure(archive, context, placed)})


if __name__ == "__main__":
    main()
