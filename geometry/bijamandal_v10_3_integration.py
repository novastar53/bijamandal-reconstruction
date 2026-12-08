"""Integrate the reviewed kūṭastambhas into the three archived v10.2 models."""

import argparse
import json
from pathlib import Path

import numpy as np
import trimesh as tm

from bijamandal_v9_2_base import inputs
from bijamandal_v9_4_first_bhumi import T
from bijamandal_v9_plan import build_plan
from bijamandal_v10_2_hypotheses import DIMENSION_TOLERANCE, Elevation, PARAMETERS
from review_v10_3_quadrant import check_joint, schedule, write_csv
from study_v10_3b_kutastambhas import ARCHIVES, ROOT, cut_clearances, fit_archived_junction, placement_set

CHECKS = ROOT / "geometry/verification/v10.3"
REPLACED_SUFFIX = "_upper_chain"


def rotations():
    return [tm.transformations.rotation_matrix(index * np.pi / 2, [0, 0, 1]) for index in range(4)]


def corresponding_id(identifier, quadrant):
    return f"{identifier[0]}{quadrant + 1}{identifier[2:]}"


def copy_archive(archive, expected_chains):
    scene = tm.Scene(base_frame=archive.graph.base_frame)
    removed = set()
    kept = set()
    for node in archive.graph.nodes_geometry:
        transform, geometry = archive.graph[node]
        if geometry.endswith(REPLACED_SUFFIX):
            removed.add(node)
            continue
        scene.geometry[geometry] = archive.geometry[geometry]
        scene.graph.update(frame_to=node, matrix=transform, geometry=geometry)
        kept.add(node)
    if removed != expected_chains:
        raise ValueError("Unexpected upper chain roster in the v10.2 archive.")
    scene.metadata.update(archive.metadata)
    scene.metadata["component_revision"] = "v10.3"
    return scene, kept


def archive_interfaces(archive, rows, quadrants, lower, upper, tiers):
    records = []
    # Fit only the prototype quadrant. Check its rotations against the real
    # bearing surfaces in the other three quadrants to preserve instancing.
    endpoints = (
        ("first", lower, tiers[0].bottom, "lower_bearing"),
        ("vedi", upper, tiers[-1].height_at(1), "upper_bearing"),
    )
    for side, placements, z, bearing in endpoints:
        records.extend(fit_archived_junction(archive, placements, rows, z, side))
        for quadrant, rotation in enumerate(rotations()[1:], start=1):
            rotated = {}
            for key, meshes in placements.items():
                copy = meshes[bearing].copy()
                copy.apply_transform(rotation)
                rotated[corresponding_id(key, quadrant)] = {bearing: copy}
            records.extend(fit_archived_junction(archive, rotated, quadrants[quadrant], z, side, fit=False))
    return records


def verify_export(archive, exported, kept, expected_instances, elevation):
    if not np.allclose(exported.bounds, archive.bounds, atol=DIMENSION_TOLERANCE, rtol=0):
        raise ValueError(f"v10.3 changes the archived model bounds: {exported.extents}")
    actual_nodes = set(exported.graph.nodes_geometry)
    if actual_nodes != kept | expected_instances.keys():
        raise ValueError("The saved model changed the expected node roster.")
    verified = set()
    for node in kept:
        old_pose, old_key = archive.graph[node]
        pose, key = exported.graph[node]
        if key != old_key or not np.allclose(pose, old_pose, atol=1e-7, rtol=0):
            raise ValueError(f"Archived placement changed at {node}")
        if key in verified:
            continue
        old, new = archive.geometry[key], exported.geometry[key]
        if not (np.array_equal(old.vertices, new.vertices) and np.array_equal(old.faces, new.faces)
                and np.array_equal(old.visual.vertex_colors, new.visual.vertex_colors)):
            raise ValueError(f"Archived geometry changed at {key}")
        verified.add(key)
    for node, (expected_pose, expected_key, low, high) in expected_instances.items():
        pose, key = exported.graph[node]
        if key != expected_key or not np.allclose(pose, expected_pose, rtol=0, atol=1e-7):
            raise ValueError(f"New ratha instance moved at {node}")
        z = tm.transform_points(exported.geometry[key].bounds, pose)[:, 1]
        if not np.allclose(sorted(z), [low, high], atol=DIMENSION_TOLERANCE, rtol=0):
            raise ValueError(f"New ratha model crosses its tier elevations at {node}")
    if not np.isclose(exported.extents[1], elevation.height, atol=DIMENSION_TOLERANCE, rtol=0):
        raise ValueError("Exported height does not match the hypothesis.")


def build(spec, archive_dir, output, checks):
    suffix = spec["id"].rsplit("-", 1)[1]
    label = f"v10.3-{suffix}"
    archive = tm.load(archive_dir / f"bijamandal_v10_2-{suffix}.glb", force="scene")
    legacy_path = ROOT / "geometry/verification/v10.2" / f"{spec['id']}-checks.json"
    legacy = json.loads(legacy_path.read_text())
    elevation = Elevation(spec["bhumis"], spec["diminution"], spec["vedi"])
    tiers = schedule(elevation)
    if not np.allclose(
        [archive.extents[1], *(tier.height for tier in tiers)],
        [legacy["calculated_height_m"], *legacy["bhumi_2_onward_m"]],
        atol=DIMENSION_TOLERANCE, rtol=0,
    ):
        raise ValueError("The archive does not match its recorded dimensions.")
    base = inputs()[2].buffer(-1.04, join_style=2, mitre_limit=2)
    plan_rows = sorted([row for row in build_plan()["rows"]
                        if row["kind"] in ("karna", "intermediate", "optional embedded nandi")],
                       key=lambda row: row["angle_deg"])
    quadrants = [[row for row in plan_rows if 90*i < row["angle_deg"] < 90*(i+1)] for i in range(4)]
    rows = quadrants[0]
    for i, group in enumerate(quadrants):
        if any(row["id"] != corresponding_id(original["id"], i)
               or abs(row["angle_deg"] - original["angle_deg"] - i * 90) > 1e-8
               for row, original in zip(group, rows, strict=True)):
            raise ValueError("The archive plan no longer has the expected rotational symmetry.")

    expected_chains = {row["id"] + REPLACED_SUFFIX for row in plan_rows}
    scene, kept = copy_archive(archive, expected_chains)
    low = placement_set(rows, tiers[:1], elevation, base)[0]
    high = placement_set(rows, tiers[-1:], elevation, base)[0]
    endpoints = archive_interfaces(archive, rows, quadrants, low, high, tiers)
    instances, section_rows, tier_reports, joints = {}, [], [], []
    previous = None
    for i, tier in enumerate(tiers):
        if i == 0:
            parts = low
        elif i == len(tiers) - 1:
            parts = high
        else:
            parts = placement_set(rows, [tier], elevation, base)[0]
        if previous is not None:
            joints.append(check_joint(parts, previous, tier.bottom))
        data, count = cut_clearances(parts, rows, tier, elevation, base, quadrant_boundary=True)
        section_rows.extend(data)
        tier_reports.append({"bhumi": tier.number, "bottom_m": round(tier.bottom, 8),
                             "top_m": round(tier.height_at(1), 8), "section_count": len(data),
                             "decorative_placements_per_quadrant": count})
        for ratha, stones in parts.items():
            key = f"kutastambha_b{tier.number}_{ratha}"
            scene.geometry[key] = tm.util.concatenate(list(stones.values()))
            for j, rotation in enumerate(rotations()):
                node = f"kutastambha_b{tier.number}_{corresponding_id(ratha, j)}"
                transform = T @ rotation
                scene.graph.update(frame_to=node, matrix=transform, geometry=key)
                instances[node] = (transform, key, tier.bottom, tier.height_at(1))
        print(f"{label} · bhūmi {tier.number} · {len(data)} sampled sections", flush=True)
        previous = parts

    destination = output / f"bijamandal_v10_3-{suffix}.glb"
    scene.export(destination)
    exported = tm.load(destination, force="scene")
    verify_export(archive, exported, kept, instances, elevation)
    report = {
        "hypothesis": label,
        "baseline": spec["id"],
        "archived_nodes_retained": len(kept),
        "refined_component_instances": len(instances),
        "unique_refined_components": len(instances) // 4,
        "exported_extents_m": exported.extents.round(6).tolist(),
        "tiers": tier_reports,
        "section_count": len(section_rows),
        "minimum_chain_clearance_m": min(row["chain_clearance_m"] for row in section_rows),
        "minimum_cross_quadrant_gap_bound_m": min(row["minimum_cross_quadrant_gap_bound_m"] for row in section_rows),
        "minimum_cardinal_clearance_m": min(row["cardinal_clearance_m"] for row in section_rows
                                           if row["cardinal_clearance_m"] is not None),
        "minimum_attachment_m2": min(row["attachment_m2"] for row in section_rows),
        "minimum_visible_nandi_share": min(row["smallest_nandi_exposed_share"] for row in section_rows),
        "retained_bearings_checked": len(endpoints),
        "minimum_retained_bearing_coverage": min(row["supported_share"] for row in endpoints),
        "internal_joints": joints,
    }
    write_csv(checks / f"{label}-sections.csv", section_rows)
    write_csv(checks / f"{label}-bearings.csv", endpoints)
    (checks / f"{label}-checks.json").write_text(json.dumps(report, indent=2) + "\n")
    print(f"{label}: {len(instances)} components; {exported.extents[1]:.2f} m", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("hypotheses", nargs="*", metavar="h1|h2|h3", type=str.lower)
    parser.add_argument("--archives-dir", type=Path, default=ARCHIVES)
    parser.add_argument("--output-dir", type=Path, default=ARCHIVES)
    parser.add_argument("--checks-dir", type=Path, default=CHECKS)
    args = parser.parse_args()
    if set(args.hypotheses) - {"h1", "h2", "h3"}:
        parser.error("choose h1, h2 or h3")
    args.output_dir.mkdir(parents=True, exist_ok=True)
    args.checks_dir.mkdir(parents=True, exist_ok=True)
    for spec in PARAMETERS["hypotheses"]:
        if not args.hypotheses or spec["id"].rsplit("-", 1)[1] in args.hypotheses:
            build(spec, args.archives_dir, args.output_dir, args.checks_dir)


if __name__ == "__main__":
    main()
