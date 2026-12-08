"""Review v10.3b locally against the archived v10.2 meshes and the v10.3 trial."""

import argparse
import json
from functools import lru_cache
from itertools import combinations
from pathlib import Path

import numpy as np
import trimesh as tm
from shapely.affinity import rotate, scale, translate
from shapely.geometry import MultiPoint, Polygon, box
from shapely.ops import unary_union

from bijamandal_v9_2_base import inputs, rings
from bijamandal_v9_4_first_bhumi import Ti, caploft, rad
from bijamandal_v9_7_latas import LZ, LW, MAH, MAW, MAZ, radius as archived_radius
from bijamandal_v9_plan import build_plan
from bijamandal_v10_0_access import EXTRA
from bijamandal_v10_2_hypotheses import FIRST_TOP, PARAMETERS, Elevation
from kutastambha_v10_3 import Slice
from kutastambha_v10_3b import refined_shrine
from render_kutastambha_v10_3 import quadrant_plate
from render_kutastambha_v10_3b import section_plate
from review_v10_3_quadrant import (
    backing, check_joint, compass, kind, merged_at_zero, place_shrine,
    schedule, write_csv,
)
from study_v10_3_kutastambhas import ROOT, build_isolated, export_parts

ARCHIVES = ROOT / "viewer/generated"
OUTPUT = ARCHIVES / "v10.3b-review"
TOL = 1e-7
ARCHIVE_CUT = 2e-5  # Metres. Avoid cutting through the archived float32 cap plane.
REGULAR_CUTS = np.linspace(.0125, .9875, 40)
NOTES = {
    "principal": "Continuous curved roof · domed pavilions · recessed gavākṣas",
    "nandi": "Emergent shoulders · deep gables · paired pilasters",
}


@lru_cache(maxsize=32)
def template(role, **dimensions):
    return refined_shrine(role, **dimensions)


def build_refined(role, **dimensions):
    return {name: mesh.copy() for name, mesh in template(role, **dimensions).items()}


def support(name):
    return name in {
        "lower_bearing", "plinth_mouldings", "shaft", "capital", "curved_roof", "roof_neck",
        "roof_collar", "ribbed_crest", "upper_bearing", "springing_eave",
    }


def native_mesh(archive, key):
    matrix, geometry = archive.graph[key]
    mesh = archive.geometry[geometry].copy()
    mesh.apply_transform(Ti @ matrix)
    return mesh


def crop_northeast(mesh):
    for normal in ((1, 0, 0), (0, 1, 0)):
        mesh = mesh.slice_plane((0, 0, 0), normal)
    return mesh


def cardinal_envelope(z, taper, base_radius):
    radial = base_radius * taper
    envelopes = []
    if z >= LZ + EXTRA:
        envelopes.append(box(radial - 5.5*taper, -LW/2*taper,
                             radial + .06 + .142*1.7*taper, LW/2*taper))
    if z <= MAZ + MAH + EXTRA:
        r = archived_radius(z - EXTRA)
        envelopes.append(box(r - 5.5, -MAW/2, r + .56 + .124*5, MAW/2))
    return unary_union([rotate(envelope, angle, origin=(0, 0))
                        for envelope in envelopes for angle in (0, 90)])


def actual_stone(slices, z):
    return unary_union([part.footprint(z) for part in slices.values()])


def section_schedule(placements, rows, tier):
    fractions = list(REGULAR_CUTS)
    scheduled_types = set()
    count = 0
    for row in rows:
        role = kind(row)
        n, u = compass(row)
        for name, mesh in placements[row["id"]].items():
            v = mesh.vertices
            z = (v[:, 2] - tier.bottom) / tier.height
            if support(name):
                if role not in scheduled_types:
                    fractions.extend(np.unique(z).round(6) + .00017)
                continue
            count += 1
            low, high = z.min(), z.max()
            # Each carved gable, arch roll, recess, pilaster and pavilion
            # contributes interior cuts and cuts just inside its extents.
            if role not in scheduled_types:
                fractions.extend(low + (high - low) * np.array([.03, .25, .50, .75, .97]))
            for axis in (n, u, -u):
                extremum = z[np.argmax(v[:, :2] @ axis)]
                fractions.append(np.clip(extremum + .00013, low + .00013, high - .00013))
        scheduled_types.add(role)
    fractions = np.clip(np.asarray(fractions), .0002, .9998)
    # Remove effectively coincident planes while retaining every part's scheduled cuts.
    return np.unique(fractions.round(5)), count


def cut_clearances(placements, rows, tier, elevation, base, *, quadrant_boundary=False):
    all_slices = {
        key: {name: Slice(mesh) for name, mesh in parts.items()} for key, parts in placements.items()
    }
    fractions, decorative_count = section_schedule(placements, rows, tier)
    base_radius = rad(base, np.array([1., 0.]))
    results = []
    for fraction in fractions:
        z = tier.height_at(fraction)
        factor = elevation.taper(z)
        core = scale(base, factor, factor, origin=(0, 0))
        cardinal = cardinal_envelope(z, factor, base_radius).difference(core)
        outside, attachments, nandis = [], [], []
        for row in rows:
            meshes = all_slices[row["id"]]
            component = unary_union([mesh.footprint(z) for name, mesh in meshes.items() if support(name)])
            decoration = unary_union([mesh.footprint(z) for name, mesh in meshes.items() if not support(name)])
            full = component.union(decoration)
            attachments.append(component.intersection(core).area)
            visible = full.difference(core)
            if visible.is_empty or visible.area < TOL:
                raise ValueError(f"{row['id']} is fully concealed at {z:.6f} m in bhūmi {tier.number}")
            outside.append(visible)
            if kind(row) == "nandi":
                nandis.append(visible.area / full.area)
        chain = min(a.distance(b) for a, b in combinations(outside, 2))
        latas = None if cardinal.is_empty else min(a.distance(cardinal) for a in outside)
        # The other quadrants are exact rotations. Across a shared cardinal
        # plane two exposed footprints must each cross at least this margin.
        margin = min(min(section.bounds[:2]) for section in outside) if quadrant_boundary else None
        if chain <= TOL or min(attachments) <= TOL or (latas is not None and latas <= TOL) or (
            margin is not None and margin <= TOL
        ):
            raise ValueError(f"Bhūmi {tier.number}, {z:.6f} m: chain gap {chain:.7f}, "
                             f"attachment {min(attachments):.7f}, cardinal gap {latas}, quadrant margin {margin}")
        results.append({
            "bhumi": tier.number, "height_m": round(z, 8),
            "chain_clearance_m": round(chain, 8),
            "cardinal_clearance_m": None if latas is None else round(latas, 8),
            "attachment_m2": round(min(attachments), 8),
            "smallest_nandi_exposed_share": round(min(nandis), 8),
        })
        if quadrant_boundary:
            results[-1]["minimum_cross_quadrant_gap_bound_m"] = round(2 * margin, 8)
    return results, decorative_count


def bearing_face(mesh, z):
    """Read a planar bearing face without filling concave corners."""
    triangles = mesh.triangles
    on_plane = np.all(np.isclose(triangles[:, :, 2], z, rtol=0, atol=TOL), axis=1)
    return unary_union([Polygon(coords[:, :2]) for coords in triangles[on_plane]])


def fit_bearing(mesh, seat, z):
    """Bevel the end ring into the prior collar using common radial samples."""
    levels = np.unique(mesh.vertices[:, 2].round(9))
    outlines = []
    for level in levels:
        xy = mesh.vertices[np.isclose(mesh.vertices[:, 2], level, rtol=0, atol=TOL), :2]
        outlines.append(seat if abs(level - z) < TOL else MultiPoint(xy).convex_hull)
    center = seat.centroid
    if not all(outline.contains(center) for outline in outlines):
        raise ValueError("The fitted stone does not share the collar's center.")
    local = [translate(outline, xoff=-center.x, yoff=-center.y) for outline in outlines]
    xy = np.concatenate([np.asarray(outline.exterior.coords)[:-1] for outline in local])
    theta = np.sort(np.arctan2(xy[:, 1], xy[:, 0]))
    theta = theta[np.r_[True, np.diff(theta) > 1e-9]]
    profiles = [rings(outline, theta) + [center.x, center.y] for outline in local]
    return caploft(profiles, levels, tuple(mesh.visual.face_colors[0, :3]))


def fit_archived_junction(archive, placements, rows, z, side, *, fit=True):
    """Fit the trial end only; measure contact against the retained mesh cap."""
    results = []
    vedi = None
    if side == "vedi":
        old = native_mesh(archive, "crown_vedi_skandha")
        plane = float(old.bounds[0, 2])
        vedi = Slice(old).footprint(plane + ARCHIVE_CUT)
    for row in rows:
        key = row["id"]
        if side == "first":
            original = native_mesh(archive, key)
            plane = float(original.bounds[1, 2])
            footprint = Slice(original).footprint(plane - ARCHIVE_CUT)
            part = "lower_bearing"
        else:
            footprint = vedi
            part = "upper_bearing"
        mesh = placements[key][part]
        seat = bearing_face(mesh, z)
        standard_area = seat.area
        overhang = seat.difference(footprint).area
        if fit and overhang > TOL:
            fitted = seat.intersection(footprint.buffer(-ARCHIVE_CUT, join_style=2))
            if fitted.geom_type != "Polygon" or fitted.area <= TOL:
                raise ValueError(f"Could not fit a continuous bearing at {side} for {key}.")
            placements[key][part] = fit_bearing(mesh, fitted, z)
            seat = bearing_face(placements[key][part], z)
        contact = seat.intersection(footprint).area
        uncovered = seat.difference(footprint).area
        gap = abs(plane - z)
        if contact <= TOL or gap > 1e-5 or uncovered > TOL:
            raise ValueError(f"Invalid retained contact at {side} for {key}: "
                             f"{contact} m² covered, {uncovered} m² unsupported, {gap} m plane gap.")
        results.append({
            "junction": side, "ratha": key, "height_m": round(z, 8),
            "standard_bearing_m2": round(standard_area, 8),
            "unfitted_overhang_m2": round(overhang, 8),
            "new_bearing_m2": round(seat.area, 8), "supported_m2": round(contact, 8),
            "unsupported_m2": round(uncovered, 8), "supported_share": round(contact / seat.area, 8),
            "archive_plane_difference_m": round(gap, 9),
        })
    return results


def build_preview(placements, elevation, tiers, base, extras=None):
    parts = {"v10_2_core_quadrant": backing(base, elevation, tiers[0].bottom, tiers[-1].height_at(1))}
    for tier, shrines in zip(tiers, placements):
        for key, parts_of_shrine in shrines.items():
            for part, mesh in parts_of_shrine.items():
                parts[f"b{tier.number}_{key}_{part}"] = mesh
    return parts | (extras or {})


def placement_set(rows, tiers, elevation, base, *, revised=True):
    args = {"builder": build_refined} if revised else {}
    placements = [{row["id"]: place_shrine(row, tier, elevation, base, **args) for row in rows} for tier in tiers]
    for level in placements:
        for key, parts in level.items():
            for name, mesh in parts.items():
                if not (mesh.is_watertight and mesh.is_winding_consistent and mesh.volume > 0):
                    raise ValueError(f"Invalid placed stone: {key} {name}")
    return placements


def report_case(case, spec, tiers, placements, rows, elevation, base, archive, output, junction):
    retained = []
    if junction == "first":
        retained = fit_archived_junction(archive, placements[0], rows, FIRST_TOP, "first")
    elif junction == "vedi":
        retained = fit_archived_junction(archive, placements[-1], rows, elevation.tower_top, "vedi")
    sections = []
    tier_samples = []
    for tier, level in zip(tiers, placements):
        data, details = cut_clearances(level, rows, tier, elevation, base)
        sections.extend(data)
        tier_samples.append({"bhumi": tier.number, "planes": len(data), "decorative_parts_scheduled": details})
    joints = [check_joint(above, below, tier.bottom)
              for tier, above, below in zip(tiers[1:], placements[1:], placements)]
    if retained:
        write_csv(output / f"{case}-bearings.csv", retained)
    write_csv(output / f"{case}-sections.csv", sections)
    clearances = [row["cardinal_clearance_m"] for row in sections if row["cardinal_clearance_m"] is not None]
    summary = {
        "hypothesis": spec["id"],
        "tower_height_m": round(elevation.height, 8),
        "tier_boundaries_m": [round(tiers[0].bottom, 8), *[round(tier.height_at(1), 8) for tier in tiers]],
        "tier_sampling": tier_samples, "sampled_sections": len(sections),
        "minimum_chain_clearance_m": min(row["chain_clearance_m"] for row in sections),
        "minimum_cardinal_clearance_m": min(clearances) if clearances else None,
        "minimum_attachment_m2": min(row["attachment_m2"] for row in sections),
        "minimum_visible_nandi_share": min(row["smallest_nandi_exposed_share"] for row in sections),
        "matched_bearings": joints,
        "retained_junction": None if not retained else {
            "surface": junction,
            "largest_unfitted_overhang_m2": max(row["unfitted_overhang_m2"] for row in retained),
            "minimum_supported_share": min(row["supported_share"] for row in retained),
            "maximum_unsupported_m2": max(row["unsupported_m2"] for row in retained),
            "maximum_plane_difference_m": max(row["archive_plane_difference_m"] for row in retained),
        },
    }
    print(case, json.dumps(summary), flush=True)
    return summary


def comparison_sections(case, rows, tier, archived, older, revised, output, figures):
    """Compare actual triangles of v10.2, v10.3a, v10.3b and the retained core."""
    core_slice = Slice(native_mesh(archived, "upper_backing"))
    sections, records = [], []
    for fraction, label in [(.34, "Shaft and blind niche"), (.69, "Roof and gabled pavilion")]:
        z = tier.height_at(fraction)
        core = core_slice.footprint(z)
        comparative = {}
        for version, placements in [("v10.2", None), ("v10.3a", older), ("v10.3b", revised)]:
            parts = {}
            for row in rows:
                key = row["id"]
                if placements is None:
                    full = Slice(native_mesh(archived, key + "_upper_chain")).footprint(z)
                else:
                    full = actual_stone({name: Slice(mesh) for name, mesh in placements[key].items()}, z)
                visible = full.difference(core)
                parts[key] = (kind(row), full.intersection(core), visible)
                records.append({
                    "section": label, "height_m": round(z, 8), "model": version, "ratha": key, "role": kind(row),
                    "full_m2": round(full.area, 8), "embedded_m2": round(full.intersection(core).area, 8),
                    "exposed_m2": round(visible.area, 8), "exposed_share": round(visible.area / full.area, 8),
                })
            comparative[version] = parts
        sections.append((label, z, core, comparative))
    write_csv(output / f"{case.lower()}-triangle-embedment.csv", records)
    section_plate(sections, figures / f"v10.3b-{case.lower()}-horizontal-embedment.png",
                  hypothesis=case, bhumi=tier.number)


def build_studies(output, figures, archive_dir):
    _, _, articulated, _ = inputs()
    base = articulated.buffer(-1.04, join_style=2, mitre_limit=2)
    rows = sorted([row for row in build_plan()["rows"]
                   if row["kind"] in {"karna", "intermediate", "optional embedded nandi"}
                   and 0 < row["angle_deg"] < 90], key=lambda row: row["angle_deg"])
    summary = {}
    first_plate = []
    for spec in PARAMETERS["hypotheses"]:
        name = spec["id"].rsplit("-", 1)[-1]
        archive = tm.load(archive_dir / f"bijamandal_v10_2-{name}.glb", force="scene")
        old_report = ROOT / "geometry/verification/v10.2" / f"{spec['id']}-checks.json"
        legacy = json.loads(old_report.read_text())
        elevation = Elevation(spec["bhumis"], spec["diminution"], spec["vedi"])
        tiers = schedule(elevation)
        if not np.allclose(
            [elevation.height, archive.extents[1], *(tier.height for tier in tiers)],
            [legacy["calculated_height_m"]]*2 + legacy["bhumi_2_onward_m"], atol=1e-5, rtol=0,
        ):
            raise ValueError(f"The v10.2 reference height or tier schedule differs for {name}")
        tier_two = tiers[:1]
        placed = placement_set(rows, tier_two, elevation, base)
        case = f"{name}-first-junction"
        summary[case] = report_case(case, spec, tier_two, placed, rows, elevation, base, archive, output, "first")
        first = {row["id"]: native_mesh(archive, row["id"]) for row in rows}
        first["retained_first_core"] = crop_northeast(native_mesh(archive, "tier_backing"))
        preview = build_preview(placed, elevation, tier_two, base, first)
        export_parts(preview, output / (case + ".glb"))
        first_bottom = min(mesh.bounds[0, 2] for mesh in first.values())
        first_plate.append((name.upper(), f"Full model height {elevation.height:.2f} m",
                            merged_at_zero(preview, first_bottom)))

        pair = tiers[-2:]
        case = f"{name}-bhumis-{pair[0].number}-{pair[1].number}"
        placed = placement_set(rows, pair, elevation, base)
        older = placement_set(rows, pair, elevation, base, revised=False)
        retained = {"retained_vedi": crop_northeast(native_mesh(archive, "crown_vedi_skandha"))}
        summary[case] = report_case(case, spec, pair, placed, rows, elevation, base, archive, output,
                                    "vedi")
        refined_preview = build_preview(placed, elevation, pair, base, retained)
        older_preview = build_preview(older, elevation, pair, base, retained)
        export_parts(refined_preview, output / (case + ".glb"))
        quadrant_plate([
            ("v10.3a", "Reviewed trial · same ratha centerlines", merged_at_zero(older_preview, pair[0].bottom)),
            ("v10.3b", "Curved roof and emergent nandīs", merged_at_zero(refined_preview, pair[0].bottom)),
        ], figures / f"v10.3b-{case}.png",
            subtitle=f"{name.upper()} · Bhūmis {pair[0].number}–{pair[1].number} and retained vedī · Matched views")
        if name in ("h1", "h3"):
            index = 0 if name == "h1" else 1
            comparison_sections(name.upper(), rows, pair[index], archive, older[index], placed[index], output, figures)
    quadrant_plate(first_plate, figures / "v10.3b-first-bhumi-junction.png",
                   subtitle=f"H1–H3 · Retained first-bhūmi core in gray · Joint at {FIRST_TOP:.2f} m")
    (output / "junction-and-clearance-checks.json").write_text(json.dumps(summary, indent=2) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", nargs="?", choices=("isolated", "quadrants", "all"), default="all")
    parser.add_argument("--output-dir", type=Path, default=OUTPUT)
    parser.add_argument("--figures-dir", type=Path)
    parser.add_argument("--archives-dir", type=Path, default=ARCHIVES)
    args = parser.parse_args()
    figures = args.figures_dir or args.output_dir
    args.output_dir.mkdir(parents=True, exist_ok=True)
    figures.mkdir(parents=True, exist_ok=True)
    if args.stage in ("isolated", "all"):
        build_isolated(args.output_dir, figures, builder=refined_shrine, version="v10.3b", notes=NOTES)
    if args.stage in ("quadrants", "all"):
        build_studies(args.output_dir, figures, args.archives_dir)


if __name__ == "__main__":
    main()
