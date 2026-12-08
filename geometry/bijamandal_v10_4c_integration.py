"""Compare continuous latā densities and verify the review-only four-face models."""

import argparse
import re
from pathlib import Path

import numpy as np
import trimesh as tm

from bijamandal_v9_2_base import inputs
from bijamandal_v9_4_first_bhumi import T, rad
from bijamandal_v10_2_hypotheses import LATA_BOTTOM, PARAMETERS, Elevation
from bijamandal_v10_3_integration import rotations, verify_export
from gavaksha_v10_4 import MOTIF_WIDTH, REPEAT
from lata_v10_4c import DETAIL, STANDARD, WEB, METRES_PER_UNIT, Ornament, Pitch, periodic_layers, strip
from review_v10_3_quadrant import schedule, write_csv
from study_v10_4_gavaksha import save_json
from study_v10_4c_lata import (Context, check_sections, check_seams_and_interfaces,
                              repeat_rows, validate_mesh)

ROOT = Path(__file__).resolve().parents[1]
GENERATED = ROOT / "viewer/generated"
REVIEW = GENERATED / "v10.4c-density-review"
CHECKS = ROOT / "geometry/verification/v10.4c-integration"
TRIALS = {"h1": (30, 42, 54), "h2": (30, 44, 58), "h3": (39, 55, 74)}
ACCEPTED_REPEATS = {"h1": 54, "h2": 58, "h3": 74}
CARDINALS = ("east", "north", "west", "south")
ORNAMENT = "gavaksha_jala"
LEGACY = re.compile(r"^lata_\d+_\d+_")


def density_rows(elevation, suffix):
    result = []
    for repeats in TRIALS[suffix]:
        pitch = Pitch.for_elevation(elevation, "diminishing", repeats=repeats)
        ends = pitch.height(np.arange(repeats + 1) * REPEAT)
        heights = np.diff(ends)
        widths = MOTIF_WIDTH * METRES_PER_UNIT * elevation.taper((ends[:-1] + ends[1:]) / 2)
        aspect = widths / heights
        result.append({"hypothesis": suffix.upper(), "repeats": repeats,
                       "first_height_m": float(heights[0]), "last_height_m": float(heights[-1]),
                       "first_width_m": float(widths[0]), "last_width_m": float(widths[-1]),
                       "mean_width_over_height": float(aspect.mean()),
                       "mean_absolute_error_from_flat_aspect": float(abs(aspect - MOTIF_WIDTH / REPEAT).mean())})
    return result


def export_east(grid, path, *, validate=None):
    mesh = grid.mesh()
    if validate is not None:
        validate_mesh(mesh, grid, *validate)
    scene = tm.Scene()
    scene.add_geometry(mesh, geom_name=ORNAMENT, node_name=f"{ORNAMENT}_east", transform=T)
    scene.export(path)


def integrated_archive(archive, mesh, elevation, destination):
    scene = tm.Scene(base_frame=archive.graph.base_frame)
    kept, removed, expected = set(), [], {}
    for node in archive.graph.nodes_geometry:
        pose, key = archive.graph[node]
        if LEGACY.match(key):
            removed.append(node)
            continue
        scene.geometry[key] = archive.geometry[key]
        scene.graph.update(frame_to=node, matrix=pose, geometry=key)
        kept.add(node)
    if not removed or len(removed) % len(CARDINALS):
        raise ValueError("The superseded latā ornament was not found on all four faces.")
    scene.geometry[ORNAMENT] = mesh
    scene.metadata.update(archive.metadata)
    scene.metadata["component_revision"] = "v10.4c"
    for direction, rotation in zip(CARDINALS, rotations(), strict=True):
        pose = T @ rotation
        node = f"{ORNAMENT}_{direction}"
        scene.graph.update(frame_to=node, matrix=pose, geometry=ORNAMENT)
        expected[node] = (pose, ORNAMENT, LATA_BOTTOM, elevation.tower_top)
    scene.export(destination)
    exported = tm.load(destination, force="scene")
    verify_export(archive, exported, kept, expected, elevation)
    decoded = exported.geometry[ORNAMENT]
    if not (decoded.is_volume and decoded.is_watertight and decoded.is_winding_consistent
            and np.array_equal(decoded.faces, mesh.faces)
            and np.allclose(decoded.vertices, mesh.vertices, atol=1e-5, rtol=0)):
        raise ValueError("The integrated archive changed the shared ornament shell.")
    return {"retained_nodes": len(kept), "retained_meshes": len(scene.geometry)-1,
            "removed_nodes": len(removed), "added_instances": len(expected), "unique_ornament_meshes": 1,
            "height_m": float(exported.extents[1]), "dimensions_m": exported.extents.tolist(),
            "preserved_raw_baseline_geometry_and_transforms_verified": True, "raw_glb_bytes": destination.stat().st_size}


def face_checks(name, pitch, grid, web, high, web_ornament, archive, elevation, base, tiers, detail_bounds, checks):
    report, sections, continuity = {}, [], []
    for quarter, direction in enumerate(CARDINALS):
        context = Context(archive, elevation, quarter)
        records = check_sections(pitch, grid, context, base, tiers, detail_bounds)
        web_records = check_sections(pitch, web, context, base, tiers, detail_bounds)
        seams, interfaces = check_seams_and_interfaces(pitch, grid, context, tiers, high)
        web_seams, web_interfaces = check_seams_and_interfaces(pitch, web, context, tiers, web_ornament)
        for variant, rs, joints in (("archive", records, seams), ("web", web_records, web_seams)):
            sections.extend({"cardinal": direction, "resolution": variant, **r} for r in rs)
            continuity.extend({"cardinal": direction, "resolution": variant, **r} for r in joints)
        report[direction] = {"sections_per_resolution": len(records), "continuity_planes": len(seams),
                             "minimum_clearance_m": min(r["shrine_gap_bound_m"] for r in [*records, *web_records]),
                             "minimum_spine_overlap_m2": min(r["panel_spine_intersection_m2"] for r in [*records, *web_records]),
                             "minimum_inner_rail_overlap_m2": min(min(r["left_inner_rail_intersection_m2"], r["right_inner_rail_intersection_m2"]) for r in [*records, *web_records]),
                             "minimum_mahanasi_overlap_m2": min(r["mahanasi_seat_intersection_m2"] for r in [*records, *web_records] if r["mahanasi_seat_intersection_m2"] is not None),
                             "interfaces": interfaces, "web_interfaces": web_interfaces}
    write_csv(checks / f"{name}-all-cardinal-sections.csv", sections)
    write_csv(checks / f"{name}-continuity.csv", continuity)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("density", "integrate", "web"))
    parser.add_argument("--archives", type=Path, default=GENERATED)
    parser.add_argument("--output", type=Path, default=GENERATED)
    parser.add_argument("--study", type=Path, default=REVIEW)
    parser.add_argument("--checks", type=Path, default=CHECKS)
    args = parser.parse_args()
    for target in (args.output, args.study, args.checks):
        target.mkdir(parents=True, exist_ok=True)
    base = inputs()[2].buffer(-1.04, join_style=2, mitre_limit=2)
    radius = rad(base, np.array([1., 0.]))
    layers = periodic_layers()
    web_ornament = Ornament(WEB, layers)
    high, detail = (Ornament(STANDARD, layers), Ornament(DETAIL, layers)) if args.stage == "integrate" else (None, None)
    densities, locals_, integrated = [], [], {}
    for spec in PARAMETERS["hypotheses"]:
        suffix = spec["id"].rsplit("-", 1)[1]
        elevation = Elevation(spec["bhumis"], spec["diminution"], spec["vedi"])
        tiers = schedule(elevation)
        planes = [tier.bottom for tier in tiers]
        rows = density_rows(elevation, suffix)
        densities.extend(rows)
        if args.stage == "density":
            for row in rows:
                count = row["repeats"]
                pitch = Pitch.for_elevation(elevation, "diminishing", repeats=count)
                grid = strip(elevation, pitch, radius, web_ornament, planes)
                export_east(grid, args.study / f"{suffix}-{count}-east.glb")
            print(f"{suffix}: exported all three east-face density trials", flush=True)
            continue

        count = ACCEPTED_REPEATS[suffix]
        preferred = next(row for row in rows if row["repeats"] == count)
        pitch = Pitch.for_elevation(elevation, "diminishing", repeats=count)
        web = strip(elevation, pitch, radius, web_ornament, planes)
        if args.stage == "web":
            export_east(web, args.study / f"{suffix}-{count}-east.glb", validate=(radius, elevation))
            print(f"{suffix}: prepared production ornament with {count} repeats", flush=True)
            continue
        grid = strip(elevation, pitch, radius, high, planes)
        detail_bounds = ((LATA_BOTTOM, pitch.height(REPEAT * 4)),
                         (pitch.height(REPEAT * (pitch.repeats - 4)), elevation.tower_top))
        archive = tm.load(args.archives / f"bijamandal_v10_3-{suffix}.glb", force="scene")
        if not np.isclose(archive.extents[1], elevation.height, atol=3e-5, rtol=0):
            raise ValueError(f"Invalid v10.3 archive for {suffix}")
        mesh, web_mesh = grid.mesh(), web.mesh()
        exported = {"archive_strip": validate_mesh(mesh, grid, radius, elevation),
                    "web_strip": validate_mesh(web_mesh, web, radius, elevation)}
        exported.update(integrated_archive(archive, mesh, elevation, args.output / f"bijamandal_v10_4c-{suffix}.glb"))
        for view, bounds in zip(("lower", "upper"), detail_bounds, strict=True):
            region = strip(elevation, pitch, radius, detail, planes, bounds)
            region_mesh = region.mesh()
            exported[f"{view}_detail"] = validate_mesh(region_mesh, region, radius, elevation)
            scene = tm.Scene()
            scene.add_geometry(region_mesh, geom_name=ORNAMENT, node_name=f"{ORNAMENT}_east", transform=T)
            scene.export(args.study / f"{suffix}-{view}-detail.glb")
        scenes = face_checks(suffix, pitch, grid, web, high, web_ornament, archive, elevation, base, tiers, detail_bounds, args.checks)
        locals_.extend(repeat_rows(suffix.upper(), pitch, grid))
        integrated[suffix] = {"selection": preferred, "export": exported, "cardinals": scenes}
        print(f"{suffix}: verified {pitch.repeats} repeats across all four cardinal faces", flush=True)
    if args.stage != "web":
        write_csv(args.checks / "density-trials.csv", densities)
    if integrated:
        write_csv(args.checks / "selected-local-repeats.csv", locals_)
        save_json(args.checks / "integration-checks.json", integrated)


if __name__ == "__main__":
    main()
