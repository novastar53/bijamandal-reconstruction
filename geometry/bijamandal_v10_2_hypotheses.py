"""Regenerate the Bhūmija elevation above the preserved v10.1 first bhūmi."""

import argparse
import csv
import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import shapely
import trimesh as tm
from shapely.affinity import rotate, scale
from shapely.geometry import MultiPoint, Polygon
from shapely.ops import unary_union

from bijamandal_v9_2_base import inputs, loft, rings
from bijamandal_v9_4_first_bhumi import P, T, Z2, Z3, caploft, rad, roof
from bijamandal_v9_6_seven_bhumi import S, shape
from bijamandal_v9_7_latas import LZ, LW, MAH, MAW, MAZ, N, cross, instances
from bijamandal_v9_7_latas import radius as archived_radius
from bijamandal_v9_8_crown import BANDS, SHOULDER, VEDI_PROFILE
from bijamandal_v9_plan import build_plan
from bijamandal_v10_0_access import EXTRA
from bijamandal_v10_1_bhadras import OUTPUT as BASELINE
from gavaksha_v1 import build_component as build_gavaksha

PARAMETERS = json.loads(Path(__file__).with_suffix(".json").read_text())
MODULE = PARAMETERS["verticalModule"]["heightM"] / PARAMETERS["verticalModule"]["divisions"]
FIRST_BOTTOM = Z2 + EXTRA
FIRST_TOP = Z3 + EXTRA
LATA_BOTTOM = LZ + EXTRA
CROWN_HEIGHT = sum(band[1] for band in BANDS) * MODULE
EPS = 1e-7
DIMENSION_TOLERANCE = 1e-4


@dataclass(frozen=True)
class Elevation:
    """Fixed first bhūmi, then a 5-bhāga second bhūmi and an arithmetic series."""

    bhumis: int
    diminution: float
    vedi: float

    @property
    def tier_units(self):
        return tuple(5 - index * self.diminution for index in range(self.bhumis - 1))

    @property
    def tower_top(self):
        return FIRST_TOP + sum(self.tier_units) * MODULE

    @property
    def crown_bottom(self):
        return self.tower_top + self.vedi * MODULE

    @property
    def height(self):
        return self.crown_bottom + CROWN_HEIGHT

    def taper(self, height):
        span = self.tower_top - FIRST_BOTTOM
        normalized = (height - FIRST_BOTTOM) / span
        first_joint = (FIRST_TOP - FIRST_BOTTOM) / span
        return (1 - 0.46194 * normalized**2) / (1 - 0.46194 * first_joint**2)


def sample_radius(poly, count):
    xy = np.asarray(poly.exterior.coords)[:-1]
    angles = np.sort(np.r_[np.linspace(0, 2 * np.pi, count, endpoint=False),
                          np.mod(np.arctan2(xy[:, 1], xy[:, 0]), 2 * np.pi)])
    return angles[np.r_[True, np.diff(angles) > EPS]]


def upper_tiers(elevation, base, rows):
    samples = []
    start = FIRST_TOP
    last_width = 1.0
    cuts = np.union1d(np.linspace(0, 1, 41), np.r_[S[:, 0] / 2, (1 + P[:, 0]) / 2])
    cuts = cuts[np.r_[True, np.diff(cuts) > EPS]]
    targets = np.linspace(0.96, 0.6, len(elevation.tier_units))
    for tier, (units, target) in enumerate(zip(elevation.tier_units, targets), start=2):
        height = units * MODULE
        for fraction in cuts:
            z = start + fraction * height
            taper = elevation.taper(z)
            core = scale(base, taper, taper, origin=(0, 0))
            if fraction <= 0.5:
                width, depth = [np.interp(2 * fraction, S[:, 0], S[:, col]) for col in (1, 2)]
                width_factor = last_width + (target - last_width) * 2 * fraction
            else:
                width, depth = [np.interp(2 * fraction - 1, P[:, 0], P[:, col]) for col in (1, 2)]
                width_factor = target
            fac = width_factor * taper
            chains = [
                shape(row, core, width * fac * (1.02 if row["kind"] == "optional embedded nandi" else 2.8),
                      depth * fac * (1.45 if row["kind"] == "optional embedded nandi" else 2.45))
                for row in rows
            ]
            if samples and abs(z - samples[-1][0]) < EPS:
                if np.max(np.abs(np.asarray(chains) - samples[-1][3])) >= EPS:
                    raise ValueError(f"Tier {tier} does not join the preceding tier.")
                continue
            samples.append((z, tier, core, np.asarray(chains)))
        start += height
        last_width = target

    first = np.asarray([roof(row, 1, base, 1) for row in rows])
    joint = float(np.max(np.abs(first - samples[0][3])))
    if joint >= EPS:
        raise ValueError("Upper tiers do not meet the preserved first bhūmi.")
    angles = sample_radius(base, 720)
    z = [sample[0] for sample in samples]
    meshes = {
        "upper_backing": loft([rings(core, angles) for _, _, core, _ in samples], z, (166, 128, 98)),
    }
    for index, row in enumerate(rows):
        color = (186, 146, 109) if row["kind"] == "optional embedded nandi" else (195, 155, 113)
        meshes[row["id"] + "_upper_chain"] = caploft(
            [chains[index] for _, _, _, chains in samples], z, color,
        )
    return meshes, samples, joint


def make_latas(elevation, radius, relief_pattern):
    """Build new radial backing and evaluate the relief pattern in new tile intervals."""
    zs = np.linspace(LATA_BOTTOM, elevation.tower_top, 150)
    factors = elevation.taper(zs)
    faces = radius * factors
    meshes = {
        "lata_spine": caploft(
            [cross(LW * factor, face, face - 5.45 * factor) for face, factor in zip(faces, factors)],
            zs, (174, 137, 103),
        ),
    }
    for sign in (-1, 1):
        for index, (offset, width, depth) in enumerate([(1.68, .13, .07), (1.86, .17, -.13), (2.01, .13, -.27)]):
            profiles = []
            for face, factor in zip(faces, factors):
                center = sign * offset * .83 * factor
                half = width * .83 * factor / 2
                back, front = face - .65 * factor, face + depth * factor
                profiles.append(np.array([[back, center-half], [front, center-half],
                                          [front, center+half], [back, center+half]]))
            meshes[f"lata_rail_{sign}_{index}"] = caploft(profiles, zs, (188, 148, 109))

    tile_count = round(N * len(elevation.tier_units) / 6)
    tile_edges = np.linspace(LATA_BOTTOM, elevation.tower_top, tile_count + 1)
    for index, (start, end) in enumerate(zip(tile_edges[:-1], tile_edges[1:])):
        for name, pattern in relief_pattern.items():
            mesh = pattern.copy()
            x, y, height = pattern.vertices.T
            z = start + height / 3 * (end - start)
            factor = elevation.taper(z)
            mesh.vertices = np.c_[radius * factor + .06 - y * 1.7 * factor,
                                  x * 2.72 / 3.55 * factor, z]
            mesh.fix_normals()
            meshes[f"lata_{index:02}_{name}"] = mesh
    return meshes, tile_count


def section_checks(elevation, radius, samples):
    """Sample the actual chain profiles and conservative cardinal relief envelopes."""
    left, right = np.tril_indices(len(samples[0][3]), k=-1)
    results = []
    for z, tier, core, chains in samples:
        profiles = np.asarray([Polygon(points) for points in chains])
        exposed = shapely.difference(profiles, core)
        if not core.is_valid or not shapely.is_valid(profiles).all() or shapely.is_empty(exposed).any():
            raise ValueError(f"Invalid backing or exposed chain profile at {z:.4f} m.")
        attachments = shapely.area(shapely.intersection(profiles, core))
        chain_gap = float(np.min(shapely.distance(exposed[left], exposed[right])))
        factor = elevation.taper(z)
        face = radius * factor
        envelopes = []
        if z >= LATA_BOTTOM:
            envelopes.append(shapely.box(face - 5.5 * factor, -LW / 2 * factor,
                                         face + .06 + .142 * 1.7 * factor, LW / 2 * factor))
        if z <= MAZ + MAH + EXTRA:
            # The original mahānāsī retains the archive's curvature through its short overlap.
            original = archived_radius(z - EXTRA)
            envelopes.append(shapely.box(original - 5.5, -MAW / 2,
                                         original + .56 + .124 * 5, MAW / 2))
        cardinal_gap = cardinal_attachment = None
        if envelopes:
            envelope = unary_union(envelopes)
            cardinal = np.asarray([rotate(envelope, angle, origin=(0, 0)) for angle in range(0, 360, 90)])
            cardinal_gap = float(shapely.distance(shapely.difference(cardinal, core)[:, None], exposed).min())
            cardinal_attachment = float(shapely.area(shapely.intersection(cardinal, core)).min())
        if chain_gap <= EPS or attachments.min() <= EPS or (
            envelopes and (cardinal_gap <= EPS or cardinal_attachment <= EPS)
        ):
            raise ValueError(f"Insufficient chain or cardinal clearance at {z:.4f} m (bhūmi {tier}).")
        results.append({
            "elevation_m": round(z, 8),
            "bhumi": tier,
            "chain_clearance_m": round(chain_gap, 8),
            "chain_attachment_m2": round(float(attachments.min()), 8),
            "cardinal_clearance_m": None if cardinal_gap is None else round(cardinal_gap, 8),
            "cardinal_attachment_m2": None if cardinal_attachment is None else round(cardinal_attachment, 8),
        })
    return results


def make_vedi(elevation, terminal_core, terminal_chains, latas):
    footprints = [terminal_core, *(Polygon(chain) for chain in terminal_chains)]
    for mesh in latas.values():
        edge = mesh.vertices[np.abs(mesh.vertices[:, 2] - elevation.tower_top) < DIMENSION_TOLERANCE, :2]
        hull = MultiPoint(edge).convex_hull
        if hull.geom_type == "Polygon":
            footprints.extend(rotate(hull, angle, origin=(0, 0)) for angle in range(0, 360, 90))
    union = unary_union(footprints)
    platform = union.buffer(.035, join_style=2, mitre_limit=2)
    if platform.geom_type != "Polygon":
        raise ValueError("The terminal backing and supports do not form one vedī seat.")
    xy = rings(platform, sample_radius(platform, 960))
    radii = np.linalg.norm(xy, axis=1)
    direction = xy / radii[:, None]
    profiles = [direction * (radii * (1 - t) + SHOULDER / 2 * t)[:, None] for _, t in VEDI_PROFILE]
    z = [elevation.tower_top + f * elevation.vedi * MODULE for f, _ in VEDI_PROFILE]
    uncovered = union.difference(Polygon(xy)).area
    if uncovered > EPS:
        raise ValueError(f"The vedī leaves {uncovered:.6g} m² of its supporting footprint exposed.")
    return loft(profiles, z, (181, 142, 105)), uncovered


def preserve_baseline(archive, elevation):
    """Reuse all lower geometry and the mahānāsīs, and translate the intact crown."""
    scene = tm.Scene()
    preserved = {}
    crown = {}
    archived_vedi = archive.geometry["crown_vedi_skandha"]
    archived_vedi_transform, _ = archive.graph["crown_vedi_skandha"]
    original_crown_bottom = tm.transform_points(archived_vedi.vertices, archived_vedi_transform)[:, 1].max()
    shift = tm.transformations.translation_matrix([0, elevation.crown_bottom - original_crown_bottom, 0])
    for node in archive.graph.nodes_geometry:
        matrix, key = archive.graph[node]
        if key in ("upper_backing", "crown_vedi_skandha") or key.endswith("_upper_chain") or key.startswith("lata_"):
            continue
        scene.geometry[key] = archive.geometry[key]
        if key.startswith("crown_"):
            matrix = shift @ matrix
            crown[node] = (matrix, key)
        else:
            preserved[node] = (matrix, key)
        scene.graph.update(frame_to=node, matrix=matrix, geometry=key)
    return scene, preserved, crown


def verify_export(scene, archive, preserved, crown, elevation, shared):
    bounds = archive.bounds.copy()
    bounds[1, 1] = elevation.height
    if not np.allclose(scene.bounds, bounds, atol=DIMENSION_TOLERANCE, rtol=0):
        raise ValueError(f"Unexpected total bounds: {scene.bounds!r}")
    for node, (expected_matrix, expected_key) in {**preserved, **crown}.items():
        matrix, key = scene.graph[node]
        original = archive.geometry[expected_key]
        current = scene.geometry[key]
        if key != expected_key or not np.allclose(matrix, expected_matrix, rtol=0, atol=EPS) or not (
            np.array_equal(original.vertices, current.vertices)
            and np.array_equal(original.faces, current.faces)
            and np.array_equal(original.visual.vertex_colors, current.visual.vertex_colors)
        ):
            raise ValueError(f"Preserved mesh or placement changed at {node}.")
    shared["preserved_baseline_nodes"] = len(preserved)
    shared["translated_crown_nodes"] = len(crown)
    vedi = scene.geometry["crown_vedi_skandha"]
    z = vedi.vertices[:, 2]
    top = vedi.vertices[np.isclose(z, z.max(), atol=EPS, rtol=0), :2]
    skandha = 2 * np.linalg.norm(top, axis=1).max()
    crown_top = max(float(tm.transform_points(scene.geometry[key].vertices, matrix)[:, 1].max())
                    for matrix, key in crown.values())
    if not np.allclose([skandha, z.min(), z.max(), crown_top - z.max()],
                       [SHOULDER, elevation.tower_top, elevation.crown_bottom, CROWN_HEIGHT],
                       atol=DIMENSION_TOLERANCE, rtol=0):
        raise ValueError("The exported vedī, skandha or crown does not match the specification.")
    shared["verified_skandha_width_m"] = round(float(skandha), 6)


def build_one(spec, archive, base, rows, relief_pattern, shared, output_dir, checks_dir):
    elevation = Elevation(spec["bhumis"], spec["diminution"], spec["vedi"])
    if round(elevation.height, 2) != spec["targetHeightM"]:
        raise ValueError(f"Incorrect target height for {spec['id']}: {elevation.height:.5f} m")
    radius = rad(base, np.array([1., 0.]))
    upper, samples, joint = upper_tiers(elevation, base, rows)
    latas, tile_count = make_latas(elevation, radius, relief_pattern)
    checks = section_checks(elevation, radius, samples)
    _, _, terminal_core, terminal_chains = samples[-1]
    vedi, uncovered = make_vedi(elevation, terminal_core, terminal_chains, latas)

    scene, preserved, crown = preserve_baseline(archive, elevation)
    for key, mesh in {**upper, "crown_vedi_skandha": vedi}.items():
        scene.add_geometry(mesh, geom_name=key, node_name=key, transform=T)
    for key, mesh in latas.items():
        instances(scene, key, mesh)
    scene.metadata["elevation_hypothesis"] = spec
    destination = output_dir / f"bijamandal_{spec['id'].replace('.', '_')}.glb"
    scene.export(destination)
    exported = tm.load(destination, force="scene")
    verified = shared.copy()
    verify_export(exported, archive, preserved, crown, elevation, verified)
    with (checks_dir / (spec["id"] + "-sections.csv")).open("w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=checks[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(checks)
    report = {
        "id": spec["id"],
        "bhumi_count": elevation.bhumis,
        "diminution_bhaga": elevation.diminution,
        "bhumi_1_height_m": round(FIRST_TOP - FIRST_BOTTOM, 8),
        "bhumi_2_onward_bhaga": elevation.tier_units,
        "bhumi_2_onward_m": [round(unit * MODULE, 8) for unit in elevation.tier_units],
        "vedi_bhaga": elevation.vedi,
        "tower_top_m": round(elevation.tower_top, 8),
        "vedi_height_m": round(elevation.vedi * MODULE, 8),
        "skandha_elevation_m": round(elevation.crown_bottom, 8),
        "crown_height_m": round(CROWN_HEIGHT, 8),
        "target_height_m": spec["targetHeightM"],
        "calculated_height_m": round(elevation.height, 8),
        "exported_extents_m": exported.extents.round(6).tolist(),
        "fixed_geometry": verified,
        "sampled_sections": len(checks),
        "minimum_chain_clearance_m": min(row["chain_clearance_m"] for row in checks),
        "minimum_cardinal_clearance_m": min(row["cardinal_clearance_m"] for row in checks
                                            if row["cardinal_clearance_m"] is not None),
        "minimum_chain_attachment_m2": min(row["chain_attachment_m2"] for row in checks),
        "minimum_cardinal_attachment_m2": min(row["cardinal_attachment_m2"] for row in checks
                                              if row["cardinal_attachment_m2"] is not None),
        "tier_1_joint_coordinate_error_m": joint,
        "uncovered_vedi_footprint_m2": round(uncovered, 10),
        "lata_tiles_per_face": tile_count,
    }
    (checks_dir / (spec["id"] + "-checks.json")).write_text(json.dumps(report, indent=2) + "\n")
    print(f"{spec['id']}: {elevation.height:.5f} m, {len(checks)} clearance sections → {destination}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("hypotheses", nargs="*", metavar="H1|H2|H3")
    parser.add_argument("--baseline", type=Path, default=BASELINE)
    parser.add_argument("--output-dir", type=Path, default=BASELINE.parent)
    parser.add_argument("--checks-dir", type=Path, default=BASELINE.parent / "checks-v10.2")
    args = parser.parse_args()
    wanted = {name.lower() for name in args.hypotheses}
    if wanted - {"h1", "h2", "h3"}:
        parser.error("select H1, H2 or H3")
    archive = tm.load(args.baseline, force="scene")
    if not any(name.startswith("bhadra_") for name in archive.geometry) or not np.isclose(
        archive.extents[1], 82.49, atol=DIMENSION_TOLERANCE, rtol=0,
    ):
        parser.error("--baseline must be the full-detail v10.1 scene with the cardinal bhadras")
    lower, _, articulated, sanctum = inputs()
    plan = build_plan()
    base = articulated.buffer(-1.04, join_style=2, mitre_limit=2)
    rows = sorted((row for row in plan["rows"] if row["kind"] in
                   ("karna", "intermediate", "optional embedded nandi")), key=lambda row: row["angle_deg"])
    shared = {
        "vertical_module_m": MODULE,
        "construction_square_m": plan["W"],
        "jagati_width_m": lower.bounds[2] - lower.bounds[0],
        "garbhagriha_width_m": sanctum.bounds[2] - sanctum.bounds[0],
        "first_bhumi_bottom_m": round(FIRST_BOTTOM, 8),
        "first_bhumi_top_m": round(FIRST_TOP, 8),
    }
    if not np.allclose([shared[key] for key in ("construction_square_m", "jagati_width_m", "garbhagriha_width_m")],
                       [23, 51, 13.8], atol=DIMENSION_TOLERANCE, rtol=0):
        raise ValueError("The common plan has changed.")
    args.output_dir.mkdir(parents=True, exist_ok=True)
    args.checks_dir.mkdir(parents=True, exist_ok=True)
    relief_pattern = build_gavaksha()
    for spec in PARAMETERS["hypotheses"]:
        if not wanted or spec["id"].split("-")[-1] in wanted:
            build_one(spec, archive, base, rows, relief_pattern, shared, args.output_dir, args.checks_dir)


if __name__ == "__main__":
    main()
