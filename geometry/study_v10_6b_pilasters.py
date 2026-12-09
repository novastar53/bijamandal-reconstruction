"""Compare single and paired pilaster accents on the preserved east–north wall."""

import argparse
from pathlib import Path

import numpy as np
import trimesh as tm
from PIL import Image, ImageDraw

from bijamandal_v9_4_first_bhumi import T
from kutastambha_v10_3 import Slice
from render_kutastambha_v10_3 import INK, LINE, PAPER, font, title
from study_v10_3b_kutastambhas import native_mesh
from study_v10_4_gavaksha import save_json
from study_v10_5_mahanasi import GENERATED, ROOT, export
from study_v10_6a_jangha import TRIALS, framing, pipal_trials, quadrant_view, wall_node
from verify_v10_5b_mahanasi import stone_cut


def shoulder_accent(waist):
    """Keep the carving vocabulary and add a smaller accent above the waist."""
    centre = waist.bounds.mean(axis=0)
    scale = .76
    offset = np.array([0., 0., .36])
    transform = np.eye(4)
    transform[:3, :3] *= scale
    transform[:3, 3] = centre * (1. - scale) + offset
    return waist.copy().apply_transform(transform)


def check_contact(accent, mount, wall):
    nearby = {name: Slice(mesh) for name, mesh in wall.items()
              if np.all(mesh.bounds[1] >= accent.bounds[0]) and np.all(mesh.bounds[0] <= accent.bounds[1])}
    cut = Slice(accent)
    bearing = []
    other = {}
    low, high = accent.bounds[:, 2]
    levels = np.linspace(low, high, 39)[1:-1] + .000013
    for height in levels:
        section, _ = stone_cut(cut, height)
        for name, mesh in nearby.items():
            overlap = section.intersection(stone_cut(mesh, height)[0]).area
            if name == mount:
                bearing.append(overlap)
            elif overlap > 1e-7:
                other[name] = max(overlap, other.get(name, 0))
    assert len(bearing) == len(levels) and min(bearing) > 0 and not other, (mount, other)
    assert accent.is_volume and accent.body_count == 1, mount
    return {"mount": mount, "section_count": len(bearing), "minimum_shaft_overlap_m2": min(bearing),
            "other_overlap_m2": other, "world_bounds_m": accent.bounds.tolist()}


def comparison_plate(path, quadrant, waist, shoulder, mounts):
    card = Image.new("RGB", (1580, 1150), PAPER)
    draw = ImageDraw.Draw(card)
    title(draw, "East–north jaṅghā · pilaster accents",
          "v10.6b study · matched views of the retained karṇa and pratiratha cheeks")
    variants = [("Retained wall", {}), ("A · Waist accent", waist), ("B · Waist and shoulder", {**waist, **shoulder})]
    for index, (label, overlay) in enumerate(variants):
        x = 40 + 508 * index
        draw.text((x, 132), label, font=font(23, serif=True), fill=INK)
        rows = [(158, (490, 402), {**quadrant, **overlay}, (1., .65, .30), (8.2, 8.2, 14.7), 19.2)]
        for i, bay in enumerate(TRIALS):
            shaft = mounts[bay]
            key = f"v10.6a-pipal-{bay}"
            accents = {name: mesh for name, mesh in overlay.items() if name.endswith(bay)}
            aim = waist[key].bounds.mean(axis=0)
            aim[2] += .17
            normal = aim[:2] / np.linalg.norm(aim[:2])
            rows.append((608 + i * 267, (490, 235), {"retained shaft": shaft, **accents},
                         (*normal, .035), aim, 315.))
        for y, size, meshes, view, centre, scale in rows:
            card.paste(framing(meshes, view, centre, size, scale), (x, y))
            draw.rectangle((x, y, x+size[0]-1, y+size[1]-1), outline=LINE)
    draw.text((40, 574), "Karṇa shaft · S1-4-1", font=font(20, serif=True), fill=INK)
    draw.text((40, 846), "Pratiratha shaft · S1-3-1", font=font(20, serif=True), fill=INK)
    card.save(path, optimize=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path,
                        default=GENERATED / "v10.5d-study/bijamandal_v10_5d-h1.glb")
    parser.add_argument("--output", type=Path, default=GENERATED / "v10.6b-study")
    parser.add_argument("--figures", type=Path, default=ROOT / "docs/figures")
    parser.add_argument("--checks", type=Path, default=ROOT / "geometry/verification/v10.6b")
    args = parser.parse_args()
    for dest in (args.output, args.figures, args.checks):
        dest.mkdir(parents=True, exist_ok=True)
    scene = tm.load(args.archive, force="scene")
    assert abs(scene.extents[1] - 82.49) < .005
    wall = {name: native_mesh(scene, name) for name in sorted(scene.graph.nodes_geometry) if wall_node(name)}
    _, waist, waist_checks = pipal_trials(scene, wall)
    assert len(wall) == 761
    shoulder, checks, mounts = {}, {}, {}
    for bay in TRIALS:
        mount = f"old_wall_{bay}_02_pilaster_shaft"
        mounts[bay] = wall[mount]
        original = waist[f"v10.6a-pipal-{bay}"]
        accent = shoulder_accent(original)
        gap = accent.bounds[0, 2] - original.bounds[1, 2]
        assert gap > 0, bay
        checks[bay] = {**check_contact(accent, mount, wall), "vertical_gap_to_waist_m": gap}
        shoulder[f"v10.6b-pipal-shoulder-{bay}"] = accent
    quadrant = quadrant_view(wall)
    comparison_plate(args.figures / "v10.6b-pilaster-comparison.png", quadrant, waist, shoulder, mounts)
    export({**quadrant, **waist}, args.output / "waist-only.glb", T)
    export({**quadrant, **waist, **shoulder}, args.output / "waist-and-shoulder.glb", T)
    save_json(args.checks / "pilaster-contacts.json", {
        "source": args.archive.name, "retained_wall_nodes": len(wall), "shoulder_size_ratio": .76,
        "shoulder_centre_rise_m": .36, "waist": waist_checks, "shoulder": checks,
    })


if __name__ == "__main__":
    main()
