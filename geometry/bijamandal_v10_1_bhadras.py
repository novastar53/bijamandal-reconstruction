"""Add four comparative cardinal aedicules to the checked-in v10.0 scene."""

import argparse
import json
from pathlib import Path

import numpy as np
import trimesh as tm
from shapely.affinity import scale, translate
from shapely.geometry import Polygon, box

from bijamandal_v10_0_access import DOORH, EXTRA, FLOOR, FRAME_FRONT, PASSAGE, PH, T, extrude
from bijamandal_v9_3_jangha import Z1
from bijamandal_v9_7_latas import MAW, MAZ, cross, radius
from mahanasi_v1 import onion, opening

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "viewer/models/bijamandal_v10_0_access.glb"
OUTPUT = ROOT / "viewer/generated/bijamandal_v10_1.glb"
PORTAL_TOP = FLOOR + PH
PEDIMENT_FOOT = MAZ + EXTRA
PORTAL_FACE = -FRAME_FRONT
PEDIMENT_FACE = radius(MAZ) + 0.56

STONE = (176, 140, 109)
PALE = (193, 155, 117)
SHADE = (142, 109, 84)


def build_bhadra():
    """Model one south-facing elevation in the historical Z-up coordinates."""
    parts = {}

    def add(name, outline, back, front, color=STONE):
        # Extrude the elevation (width, height), then face it toward native -Y.
        solids = extrude(outline, back, front, color)
        mesh = tm.util.concatenate(solids)
        mesh.apply_transform(tm.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
        parts[name] = mesh

    sill = PORTAL_TOP - 0.06
    niche_base = sill + 1.68
    neck = PEDIMENT_FOOT - 0.83
    # Stepped wall, recessed field, and shallow pilasters continue the doorframe.
    add("portal_cap", box(-2.86, sill, 2.86, sill + 0.26), 15.25, PORTAL_FACE + 0.13, PALE)
    add("sill_courses", box(-2.56, sill + 0.20, 2.56, niche_base), 15.25, 18.11)
    add("niche_backing", box(-2.44, niche_base - 0.06, 2.44, neck + 0.08), 15.25, 17.55, SHADE)

    # End the smaller gavākṣa just below the existing cornice so its crest is visible.
    gable_profile = onion()
    gable_scale = (Z1 + EXTRA - 0.12 - niche_base) / gable_profile.bounds[3]

    def arch(profile):
        return translate(scale(profile, 4.4, gable_scale, origin=(0, 0)), yoff=niche_base)

    gable = arch(gable_profile)
    aperture = arch(opening()).intersection(gable)
    add("gavaksha_field", gable.difference(aperture), 17.48, 18.04)
    add("gavaksha_borders", gable.difference(gable.buffer(-0.16)).difference(aperture),
        18.00, 18.20, PALE)
    add("gavaksha_archivolt", aperture.buffer(0.22).difference(aperture).intersection(gable),
        18.00, 18.28, PALE)

    for side in (-1, 1):
        def pier(width, low, high):
            center = side * 2.10
            return box(center - width / 2, low, center + width / 2, high)

        tag = "left" if side < 0 else "right"
        add(f"{tag}_pilaster", pier(0.42, sill + 0.36, neck), 17.45, 18.21)
        add(f"{tag}_pilaster_base", pier(0.77, sill + 0.30, sill + 0.72), 17.45, 18.39, PALE)
        add(f"{tag}_capital", pier(0.74, neck - 0.53, neck), 17.45, 18.36, PALE)

    for index, (lo, hi, width, face) in enumerate([
        (neck - 0.06, neck + 0.24, 5.42, 18.23),
        (neck + 0.24, neck + 0.52, 5.16, 17.84),
        (neck + 0.52, PEDIMENT_FOOT + 0.09, MAW, PEDIMENT_FACE + 0.06),
    ]):
        add(f"transition_course_{index + 1}", box(-width / 2, lo, width / 2, hi),
            15.25, face, PALE if index != 1 else STONE)
    return parts


def build(archive, output):
    with archive.open("rb") as model_file:
        if model_file.read(4) != b"glTF":
            raise ValueError(f"{archive} is not a hydrated GLB. Run git lfs pull.")
    scene = tm.load(archive, force="scene")
    baseline_bounds = scene.bounds.copy()
    baseline_nodes = set(scene.graph.nodes_geometry)
    parts = build_bhadra()

    # Sample the full radial envelope for each part below the existing clear head.
    # This deliberately overestimates intrusions and checks all four passages.
    passage_overlap = []
    for direction in range(4):
        rotation = tm.transformations.rotation_matrix(direction * np.pi / 2, [0, 0, 1])
        for part, mesh in parts.items():
            if not (mesh.is_watertight and mesh.volume > 0):
                raise ValueError(f"Invalid solid: {part}")
            name = f"bhadra_{part}"
            scene.geometry[name] = mesh
            scene.graph.update(frame_to=f"{name}_{direction}", matrix=T @ rotation, geometry=name)
            if mesh.bounds[0, 2] < FLOOR + DOORH:
                xy = tm.transform_points(mesh.vertices, rotation)[:, :2]
                passage_overlap.append(PASSAGE.intersection(box(*xy.min(0), *xy.max(0))).area)

    if any(area > 1e-8 for area in passage_overlap):
        raise ValueError("Cardinal detail intrudes into an entrance passage.")
    if not np.allclose(scene.bounds, baseline_bounds, atol=1e-4):
        raise ValueError("Cardinal detail changes the baseline model extents.")
    transition = parts["transition_course_3"].bounds
    # Rotate the first legacy seat footprint from east (+X) onto south (-Y).
    seat_r = radius(MAZ)
    seat = Polygon(cross(MAW, seat_r + 0.13, seat_r - 5.45)[:, ::-1] * [1, -1])
    if seat.intersection(box(*transition[0, :2], *transition[1, :2])).area <= 0:
        raise ValueError("Transition course fails to reach the mahānāsī seat.")
    output.parent.mkdir(parents=True, exist_ok=True)
    scene.export(output)
    exported = tm.load(output, force="scene")
    expected = baseline_nodes | {f"bhadra_{part}_{q}" for part in parts for q in range(4)}
    if set(exported.graph.nodes_geometry) != expected or not np.allclose(exported.bounds, baseline_bounds, atol=1e-4):
        raise ValueError("Export changed the model bounds or node roster.")
    report = {
        "bounds_m": exported.extents.round(4).tolist(),
        "cardinal_compositions": 4,
        "closed_parts_per_face": len(parts),
        "portal_top_m": round(PORTAL_TOP, 4),
        "mahanasi_foot_m": round(PEDIMENT_FOOT, 4),
        "minimum_new_detail_height_m": round(min(m.bounds[0, 2] for m in parts.values()), 4),
        "clear_head_m": round(FLOOR + DOORH, 4),
        "max_passage_overlap_m2": max(passage_overlap, default=0),
    }
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, default=ARCHIVE)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    build(args.archive, args.output)
