"""Place the new components in bhūmis 6 and 7 of the same quadrant in H1–H3."""

import csv
import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import shapely
import trimesh as tm
from shapely.affinity import rotate, scale
from shapely.geometry import MultiPoint, Polygon, box
from shapely.geometry.polygon import orient
from shapely.ops import unary_union

from bijamandal_v9_2_base import inputs
from bijamandal_v9_4_first_bhumi import P, caploft, rad
from bijamandal_v9_6_seven_bhumi import S, shape
from bijamandal_v9_7_latas import LW
from bijamandal_v9_plan import build_plan
from bijamandal_v10_2_hypotheses import Elevation, FIRST_TOP, MODULE, PARAMETERS
from kutastambha_v10_3 import Slice, build_shrine, section_footprint
from render_kutastambha_v10_3 import quadrant_plate

TIERS = (6, 7)
TRIAL = {"principal": .30, "nandi": .10}
# P is at its full eave width at .16 of the old roof half.
EAVE = .5 + .5 * .16
TOLERANCE = 1e-7


@dataclass(frozen=True)
class Tier:
    number: int
    bottom: float
    height: float
    last: float
    target: float

    def height_at(self, fraction):
        return self.bottom + fraction * self.height


def schedule(elevation):
    heights = np.asarray(elevation.tier_units) * MODULE
    targets = np.linspace(.96, .60, len(heights))
    return [
        Tier(number, FIRST_TOP + sum(heights[:index]), height, last, target)
        for index, (number, height, last, target) in enumerate(
            zip(range(2, elevation.bhumis + 1), heights, np.r_[1., targets[:-1]], targets),
        )
    ]


def kind(row):
    return "nandi" if row["kind"] == "optional embedded nandi" else "principal"


def legacy_size(shrine, tier, elevation, fraction):
    """Evaluate the existing P/S width and depth at normalized tier height."""
    fraction = np.asarray(fraction)
    upper = fraction > .5
    widths, depths = [
        np.where(upper, np.interp(2*fraction - 1, P[:, 0], P[:, col]),
                 np.interp(2*fraction, S[:, 0], S[:, col])) for col in (1, 2)
    ]
    target = np.where(upper, tier.target, tier.last + (tier.target - tier.last) * 2 * fraction)
    scale_at_height = target * elevation.taper(tier.height_at(fraction))
    w0, d0 = (1.02, 1.45) if shrine == "nandi" else (2.8, 2.45)
    return w0 * widths * scale_at_height, d0 * depths * scale_at_height


def test_widths(tier, elevation, shrine):
    width, depth = legacy_size(shrine, tier, elevation, EAVE)
    # Retain the quadratic taper. Give some width back by reducing the
    # independent tier-width reduction. Do not widen depth or move the ratha.
    trial_width = width * (tier.target + TRIAL[shrine] * (1 - tier.target)) / tier.target
    return width, trial_width, depth


def compass(row):
    angle = np.radians(row["angle_deg"])
    radial = np.array([np.cos(angle), np.sin(angle)])
    tangential = np.array([radial[1], -radial[0]])
    return radial, tangential


def place_shrine(row, tier, elevation, base, *, builder=build_shrine):
    shrine = kind(row)
    _, width, depth = test_widths(tier, elevation, shrine)
    lower = tuple(.80 * np.asarray(legacy_size(shrine, tier, elevation, 0.)))
    upper = tuple(.80 * np.asarray(legacy_size(shrine, tier, elevation, 1.)))
    parts = builder(shrine, height=tier.height, width=width, depth=depth,
                    bottom_seat=lower, top_seat=upper)
    n, u = compass(row)
    base_radius = rad(base, n)
    for mesh in parts.values():
        x, y, local_height = mesh.vertices.T
        fraction = np.clip(local_height / tier.height, 0, 1)
        z = tier.height_at(fraction)
        _, old_depth = legacy_size(shrine, tier, elevation, fraction)
        old_center = base_radius * elevation.taper(z) + (-.20 if shrine == "nandi" else .08) * old_depth
        mesh.vertices = np.c_[x[:, None] * u + (old_center + y)[:, None] * n, z]
    return parts


def is_support(part):
    return (
        part in {"lower_bearing", "plinth_mouldings", "shaft", "capital",
                 "roof_neck", "ribbed_crest", "upper_bearing"}
        or part in {"roof_1", "roof_2", "roof_3"}
    )


def as_section(shrine_slices, z):
    all_segments = []
    supports = []
    for name, mesh_slice in shrine_slices.items():
        segments = mesh_slice.segments(z)
        if not len(segments):
            continue
        all_segments.append(segments)
        if is_support(name):
            supports.append(section_footprint(segments))
    if not supports:
        raise ValueError(f"Missing structural section at {z:.6f} m")
    return MultiPoint(np.concatenate(all_segments).reshape(-1, 2)).convex_hull, unary_union(supports)


def validate_sections(placements, rows, tier, elevation, base):
    slices = {key: {name: Slice(mesh) for name, mesh in parts.items()} for key, parts in placements.items()}
    sections = []
    cardinal_radius = rad(base, np.array([1., 0.]))
    # Include each significant solid's transition as well as regularly spaced
    # planes. Use samples just off a ring to avoid coplanar triangle ambiguity.
    fractions = np.linspace(.0125, .9875, 40)
    for shrine in ("principal", "nandi"):
        key = next(row["id"] for row in rows if kind(row) == shrine)
        parts = placements[key]
        levels = np.unique(np.concatenate([
            np.round((mesh.vertices[:, 2] - tier.bottom) / tier.height, 6)
            for name, mesh in parts.items() if is_support(name)
        ]))
        fractions = np.union1d(fractions, np.clip(levels + .00017, .001, .999))

    for fraction in fractions:
        z = tier.height_at(fraction)
        taper = elevation.taper(z)
        core = scale(base, taper, taper, origin=(0, 0))
        face = cardinal_radius * taper
        lata = box(face - 5.5 * taper, -LW / 2 * taper,
                   face + .06 + .142 * 1.7 * taper, LW / 2 * taper)
        relief = unary_union([lata, rotate(lata, 90, origin=(0, 0))]).difference(core)
        exposed, attachments, principal_clearances = [], [], []
        for row in rows:
            envelope, support = as_section(slices[row["id"]], z)
            attachments.append(support.intersection(core).area)
            outside = envelope.difference(core)
            if not outside.is_empty:
                exposed.append(outside)
                if kind(row) == "principal":
                    principal_clearances.append(outside.area)
        rows_with_exposure = len(exposed)
        if rows_with_exposure != len(rows):
            raise ValueError(f"A modeled ratha is fully buried at {z:.6f} m")
        chain_gap = min(a.distance(b) for i, a in enumerate(exposed) for b in exposed[:i])
        relief_gap = min(section.distance(relief) for section in exposed)
        attachment = min(attachments)
        if chain_gap < TOLERANCE or relief_gap < TOLERANCE or attachment < TOLERANCE:
            raise ValueError(
                f"Bhūmi {tier.number} at {z:.5f} m: chain gap {chain_gap:.5f}, "
                f"latā gap {relief_gap:.5f}, attachment {attachment:.5f}."
            )
        sections.append({
            "bhumi": tier.number,
            "elevation_m": round(z, 8),
            "exposed_chains": rows_with_exposure,
            "min_chain_clearance_m": round(chain_gap, 8),
            "min_lata_clearance_m": round(relief_gap, 8),
            "min_structural_attachment_m2": round(attachment, 8),
            "min_exposed_principal_m2": round(min(principal_clearances), 8) if principal_clearances else None,
        })
    return sections


def contact_polygon(mesh, z):
    section = mesh.vertices[np.isclose(mesh.vertices[:, 2], z, atol=1e-8, rtol=0), :2]
    return MultiPoint(section).convex_hull


def check_joint(above, below, seam):
    areas, deviations = [], []
    for key, parts in below.items():
        a = contact_polygon(parts["upper_bearing"], seam)
        b = contact_polygon(above[key]["lower_bearing"], seam)
        areas.append(a.intersection(b).area)
        deviations.append(a.boundary.hausdorff_distance(b.boundary))
    if min(areas) <= TOLERANCE or max(deviations) > TOLERANCE:
        raise ValueError("The adjoining tier bearings do not meet.")
    return {"elevation_m": round(seam, 8), "minimum_contact_area_m2": round(min(areas), 8),
            "maximum_bearing_deviation_m": round(max(deviations), 10)}


def backing(base, elevation, lower, upper):
    """Review cut of the same v10.2 core, bounded by the two cardinal axes."""
    quadrant = orient(base.intersection(box(0, 0, 50, 50)), 1)
    boundary = np.asarray(quadrant.exterior.coords)[:-1]
    heights = np.linspace(lower, upper, 75)
    n = len(boundary)
    i, j = np.arange(n), (np.arange(n) + 1) % n
    taper = elevation.taper(heights)
    v = [np.c_[boundary * factor, np.full(n, z)] for z, factor in zip(heights, taper)]
    f = []
    for index in range(len(heights) - 1):
        a, b = i + n * index, j + n * index
        f.extend([np.c_[a, b, b + n], np.c_[a, b + n, a + n]])
    offset = len(heights) * n
    triangles = shapely.constrained_delaunay_triangles(quadrant)
    for index, (z, factor) in enumerate([(lower, taper[0]), (upper, taper[-1])]):
        for tri in triangles.geoms:
            points = np.asarray(orient(tri, 1).exterior.coords)[:3] * factor
            v.append(np.c_[points, [z] * 3])
            f.append(np.array([[offset, offset + 1, offset + 2] if index else [offset, offset + 2, offset + 1]]))
            offset += 3
    mesh = tm.Trimesh(np.concatenate(v), np.concatenate(f), process=True)
    if not mesh.is_watertight or not mesh.is_winding_consistent or mesh.volume <= 0:
        raise ValueError("Open or invalid quadrant backing")
    mesh.visual.face_colors = (153, 114, 84, 255)
    return mesh


def baseline_chains(elevation, tiers, base, rows):
    parts = {}
    fractions = np.unique(np.r_[np.linspace(0, 1, 41), S[:, 0] / 2, (1 + P[:, 0]) / 2])
    fractions = fractions[np.r_[True, np.diff(fractions) > TOLERANCE]]
    for tier in tiers:
        z = tier.height_at(fractions)
        cores = [scale(base, value, value, origin=(0, 0)) for value in elevation.taper(z)]
        for row in rows:
            width, depth = legacy_size(kind(row), tier, elevation, fractions)
            points = [shape(row, core, w, d) for core, w, d in zip(cores, width, depth)]
            color = (186, 146, 109) if kind(row) == "nandi" else (195, 155, 113)
            parts[f"{tier.number}_{row['id']}"] = caploft(points, z, color)
    return parts


def merged_at_zero(parts, origin):
    mesh = tm.util.concatenate(list(parts.values()))
    mesh.apply_translation([0, 0, -origin])
    return mesh


def build_quadrants(output, figures, export_parts):
    _, _, articulated, _ = inputs()
    base = articulated.buffer(-1.04, join_style=2, mitre_limit=2)
    rows = sorted([row for row in build_plan()["rows"] if row["kind"] in {
        "karna", "intermediate", "optional embedded nandi",
    } and 0 < row["angle_deg"] < 90], key=lambda row: row["angle_deg"])
    results, proportions, render_models, comparison = {}, [], [], []
    for spec in PARAMETERS["hypotheses"]:
        elevation = Elevation(spec["bhumis"], spec["diminution"], spec["vedi"])
        tiers = schedule(elevation)
        archive_report = Path(__file__).parent / "verification" / "v10.2" / (spec["id"] + "-checks.json")
        original = json.loads(archive_report.read_text())
        if not np.allclose(
            [elevation.height, *(tier.height for tier in tiers)],
            [original["calculated_height_m"], *original["bhumi_2_onward_m"]],
            atol=TOLERANCE, rtol=0,
        ):
            raise ValueError(f"{spec['id']} differs from the recorded v10.2 elevation.")
        for tier in tiers:
            for shrine in TRIAL:
                old, width, depth = test_widths(tier, elevation, shrine)
                proportions.append({
                    "model": spec["id"], "bhumi": tier.number, "component": shrine,
                    "height_m": round(tier.height, 8), "legacy_eave_width_m": round(old, 8),
                    "trial_eave_width_m": round(width, 8), "depth_m": round(depth, 8),
                    "legacy_width_to_height": round(old / tier.height, 8),
                    "trial_width_to_height": round(width / tier.height, 8),
                })
        review = [tier for tier in tiers if tier.number in TIERS]
        lower, upper = review
        top = upper.height_at(1)
        name = spec["id"].rsplit("-", 1)[-1].upper()
        core = backing(base, elevation, lower.bottom, top)
        preview = {"v10_2_core_quadrant": core}
        parts_by_tier, sections = [], []
        for tier in review:
            placed = {row["id"]: place_shrine(row, tier, elevation, base) for row in rows}
            for row, parts in placed.items():
                for part, mesh in parts.items():
                    if not mesh.is_watertight or not mesh.is_winding_consistent or mesh.volume <= 0:
                        raise ValueError(f"Invalid placed part at {name}, bhūmi {tier.number}: {row} {part}")
                    preview[f"{tier.number}_{row}_{part}"] = mesh
            sections.extend(validate_sections(placed, rows, tier, elevation, base))
            parts_by_tier.append(placed)
        joint = check_joint(parts_by_tier[1], parts_by_tier[0], upper.bottom)
        export_parts(preview, output / f"{name.lower()}-quadrant-bhumis-6-7.glb")
        write_csv(output / f"{name.lower()}-sections.csv", sections)
        displayed = merged_at_zero(preview, lower.bottom)
        render_models.append((name, f"{lower.bottom:.2f}–{top:.2f} m above the project datum", displayed))
        if name == "H1":
            old = {"v10_2_core_quadrant": core, **baseline_chains(elevation, review, base, rows)}
            comparison = [
                ("v10.2 baseline", "Same nine ratha positions per bhūmi", merged_at_zero(old, lower.bottom)),
                ("v10.3 trial", "Stepped roofs and matched tier bearings", displayed),
            ]
        results[name] = {
            "archived_total_height_m": original["calculated_height_m"],
            "bhumi_boundaries_m": [round(z, 8) for z in (lower.bottom, upper.bottom, top)],
            "quadrant_azimuth_deg": [0, 90],
            "principal_per_tier": sum(kind(row) == "principal" for row in rows),
            "embedded_nandi_per_tier": sum(kind(row) == "nandi" for row in rows),
            "ratha_ids": [row["id"] for row in rows],
            "sections_checked": len(sections),
            "minimum_chain_clearance_m": min(section["min_chain_clearance_m"] for section in sections),
            "minimum_lata_clearance_m": min(section["min_lata_clearance_m"] for section in sections),
            "minimum_structural_attachment_m2": min(section["min_structural_attachment_m2"] for section in sections),
            "tier_joint": joint,
        }
        print(name, json.dumps(results[name]), flush=True)
    write_csv(output / "eave-proportions.csv", proportions)
    (output / "quadrant-checks.json").write_text(json.dumps(results, indent=2) + "\n")
    quadrant_plate(render_models, figures / "v10.3-quadrant-hypotheses.png")
    quadrant_plate(comparison, figures / "v10.3-quadrant-baseline-comparison.png")


def write_csv(path, rows):
    with path.open("w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=rows[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
