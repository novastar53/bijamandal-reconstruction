"""Section the v10.5b trial and the complete retained H1 scene in model coordinates."""

from collections import defaultdict
from itertools import combinations

import numpy as np
import trimesh as tm
from shapely import build_area, get_parts, multilinestrings, polygonize, union_all
from shapely.errors import GEOSException
from shapely.geometry import box

from bijamandal_v9_4_first_bhumi import Ti
from bijamandal_v10_0_access import EXTRA
from kutastambha_v10_3 import Slice
from mahanasi_v10_5b import APERTURE_CENTRE, APERTURE_RX, APERTURE_RZ, CUP_LIP, DEEP_RECESS
from study_v10_3b_kutastambhas import native_mesh
from study_v10_5_mahanasi import BOTTOM, FIRST_CHAIN, MAH, MAW, TOP, radius

SEAT = "mahanasi_seat_0"
SILL = "profiled sill and plinth"
BOWL = "recessed bowl"
THROAT = "inset throat"
AREA_TOLERANCE = 1e-7  # m² for world tests, u² for component contacts
LENGTH_TOLERANCE = 1e-6  # m
LOWER_BEARINGS = {"cornice", "bhadra_transition_course_3_1"}


def stone_cut(section, z):
    """Build areas with interior rings preserved, and keep the raw boundary for open archives."""
    outline = multilinestrings(section.segments(z).round(9))
    try:
        area = build_area(outline)
    except GEOSException:
        # Older compound archival meshes can have crossing segments at their seams.
        noded = union_all(get_parts(outline), grid_size=1e-8)
        area = union_all(get_parts(polygonize(get_parts(noded))))
    return area, outline


def interface(name):
    if name.startswith("mahanasi_seat_"):
        return "retained seat"
    if name.startswith(("tier_backing", "upper_backing")):
        return "tower backing"
    if name.startswith(("gavaksha_jala_", "lata_rail_", "lata_spine_")):
        return "latā"
    if FIRST_CHAIN.fullmatch(name) or name.startswith("kutastambha_"):
        return "kūṭastambhas"
    return "other retained architecture"


def archive_sections(archive, bounds, *, excluded=None, to_cardinal=None):
    """Broad phase over every retained node, then uncropped world-space triangles."""
    if excluded is None:
        excluded = {name for name in archive.graph.nodes_geometry
                    if name.startswith("mahanasi_") and name.endswith("_0") and name != SEAT}
    if to_cardinal is None:
        to_cardinal = np.eye(4)
    sections = {}
    margin = 3.
    tested = 0
    for name in sorted(archive.graph.nodes_geometry):
        if name in excluded:
            continue
        tested += 1
        transform, geometry = archive.graph[name]
        corners = tm.transform_points(tm.bounds.corners(archive.geometry[geometry].bounds), to_cardinal @ Ti @ transform)
        low, high = corners.min(axis=0), corners.max(axis=0)
        if high[2] <= bounds[0, 2] or low[2] >= bounds[1, 2]:
            continue
        if np.any(high[:2] < bounds[0, :2] - margin) or np.any(low[:2] > bounds[1, :2] + margin):
            continue
        mesh = native_mesh(archive, name)
        mesh.apply_transform(to_cardinal)
        sections[name] = mesh
    return sections, {"retained_nodes_considered": tested, "broad_phase_candidates": len(sections),
                      "excluded_east_carving_for_local_substitution": sorted(excluded),
                      "minimum_xy_separation_for_horizontally_culled_nodes_m": margin}


def protected_air(z, bowl_and_throat):
    """Return the portion of the accepted opening connected to the exterior."""
    height = (z - BOTTOM)/MAH
    offset = (height - APERTURE_CENTRE[1])/APERTURE_RZ
    oval_width = APERTURE_RX*np.sqrt(max(0., 1-offset**2))
    throat_width = .086 if .147 < height < .285 else 0.
    return exterior_air(z, bowl_and_throat, max(oval_width, throat_width), bool(oval_width))


def exterior_air(z, bowl_and_throat, half_width_u, through_oval):
    """Subtract the cut stone from an inset opening extended to the exterior."""
    half_width = MAW * (half_width_u - .006)
    if half_width <= 0:
        return box(0., 0., 0., 0.)
    datum = radius(z - EXTRA) + .38
    front = datum + MAW * .20
    floor = CUP_LIP - DEEP_RECESS * (1.01 if through_oval else .83)
    air = box(datum + MAW*floor, -half_width, front, half_width).difference(bowl_and_throat)
    polygons = air.geoms if hasattr(air, "geoms") else (air,)
    return union_all([p for p in polygons if not p.is_empty and p.bounds[2] >= front - LENGTH_TOLERANCE])


def attachment(components):
    shells, bounds, report = {}, {}, {}
    for name, mesh in components.items():
        pieces = mesh.split(only_watertight=False)
        report[name] = {"closed_outward_volume": bool(mesh.is_volume), "shell_count": len(pieces),
                        "triangles": len(mesh.faces)}
        for index, piece in enumerate(pieces, 1):
            label = f"{name} #{index}"
            shells[label], bounds[label] = Slice(piece), piece.bounds
    joined, links = defaultdict(set), []
    for a, b in combinations(shells, 2):
        low, high = np.maximum(bounds[a][0], bounds[b][0]), np.minimum(bounds[a][1], bounds[b][1])
        if np.any(high - low <= 0):
            continue
        maximum = max(stone_cut(shells[a], z)[0].intersection(stone_cut(shells[b], z)[0]).area
                      for z in np.linspace(low[2], high[2], 13)[1:-1])
        if maximum > AREA_TOLERANCE:
            joined[a].add(b)
            joined[b].add(a)
            links.append({"a": a, "b": b, "max_shared_section_u2": maximum})
    reached, queue = set(), [f"{SILL} #1"]
    while queue:
        item = queue.pop()
        if item not in reached:
            reached.add(item)
            queue.extend(joined[item] - reached)
    return {"components": report, "shells": len(shells), "contacts": links,
            "shells_unconnected_to_sill": sorted(shells.keys() - reached)}


def check_interfaces(reports, rows, lower_bearings=LOWER_BEARINGS):
    unexpected = {}
    for name, record in reports.items():
        span = record["contact_height_range_m"]
        if span is None or record["group"] in ("retained seat", "tower backing"):
            continue
        if name in lower_bearings and span[1] <= BOTTOM + .12:
            continue
        if record["group"] == "latā" and span[0] >= TOP - .35:
            continue
        unexpected[name] = span
    clearance = min(row["minimum_sampled_kutastambha_clearance_m"] for row in rows
                    if row["minimum_sampled_kutastambha_clearance_m"] is not None)
    return {"unexpected_retained_contacts": unexpected,
            "minimum_sampled_kutastambha_clearance_m": clearance,
            "min_sampled_seat_bearing_m2": min(row["seat_bearing_m2"] for row in rows),
            "lata_bearing_planes": sum(row["lata_bearing_m2"] > AREA_TOLERANCE for row in rows),
            "max_retained_stone_in_air_m2": max(row["retained_stone_in_air_m2"] for row in rows),
            "max_retained_edges_in_air_m": max(row["retained_edges_in_air_m"] for row in rows)}


def measure(archive, components, placed, previous, *, opening_air=protected_air, retained=None,
            seat_name=SEAT, lower_bearings=LOWER_BEARINGS, connections=None):
    old = tm.util.concatenate(list(previous.values())).bounds
    bounds = tm.util.concatenate(list(placed.values())).bounds
    assert np.all(bounds[0] >= old[0] - 2e-5) and np.all(bounds[1] <= old[1] + 2e-5), (bounds, old)
    native, audit = retained if retained is not None else archive_sections(archive, bounds)
    trial_sections = {name: Slice(mesh) for name, mesh in placed.items()}
    kept_sections = {name: Slice(mesh) for name, mesh in native.items()}
    adjusted = np.concatenate([mesh.bounds[:, 2] for mesh in placed.values()])
    elevations = np.unique(np.r_[np.linspace(BOTTOM + .00011, TOP - .00011, 181),
                                adjusted - .00011, adjusted + .00011])
    elevations = elevations[(elevations > BOTTOM) & (elevations < TOP)]
    rows, interfaces, bore_intrusions = [], {}, {}
    for z in elevations:
        parts = {name: stone_cut(section, z)[0] for name, section in trial_sections.items()}
        stone = union_all(list(parts.values()))
        bowl = union_all([parts[BOWL], parts[THROAT]])
        air = opening_air(z, bowl)
        wall = union_all([polygon for name, polygon in parts.items() if name not in (BOWL, THROAT)])
        internal = wall.intersection(air).area
        row = {"elevation_m": float(z), "protected_air_m2": air.area,
               "trial_stone_in_air_m2": internal, "retained_stone_in_air_m2": 0.,
               "retained_edges_in_air_m": 0., "seat_bearing_m2": 0.,
               "lata_bearing_m2": 0., "minimum_sampled_kutastambha_clearance_m": None}
        if internal > AREA_TOLERANCE:
            for name, shape in parts.items():
                if name not in (BOWL, THROAT) and shape.intersection(air).area > AREA_TOLERANCE:
                    bore_intrusions[name] = max(bore_intrusions.get(name, 0.), shape.intersection(air).area)
        for name, section in kept_sections.items():
            region, edges = stone_cut(section, z)
            if edges.is_empty:
                continue
            label = interface(name)
            shared = region.intersection(stone).area
            edge_inside = edges.intersection(stone).length
            report = interfaces.setdefault(name, {"group": label, "max_shared_section_m2": 0.,
                                                  "max_boundary_in_trial_m": 0., "contact_height_range_m": None})
            if shared > AREA_TOLERANCE or edge_inside > LENGTH_TOLERANCE:
                report["max_shared_section_m2"] = max(report["max_shared_section_m2"], shared)
                report["max_boundary_in_trial_m"] = max(report["max_boundary_in_trial_m"], edge_inside)
                prior = report["contact_height_range_m"]
                report["contact_height_range_m"] = [prior[0] if prior else float(z), float(z)]
            if name == seat_name:
                row["seat_bearing_m2"] = shared
            if label == "latā":
                row["lata_bearing_m2"] += shared
            if label == "kūṭastambhas":
                gap = stone.distance(region if not region.is_empty else edges)
                previous_gap = row["minimum_sampled_kutastambha_clearance_m"]
                row["minimum_sampled_kutastambha_clearance_m"] = min(previous_gap, gap) if previous_gap is not None else gap
            if not air.is_empty:
                area = air.intersection(region).area
                length = air.intersection(edges).length
                row["retained_stone_in_air_m2"] += area
                row["retained_edges_in_air_m"] += length
                if area > AREA_TOLERANCE or length > LENGTH_TOLERANCE:
                    report["max_area_in_protected_air_m2"] = max(report.get("max_area_in_protected_air_m2", 0.), area)
                    report["max_boundary_in_protected_air_m"] = max(report.get("max_boundary_in_protected_air_m", 0.), length)
        rows.append(row)
    summary = check_interfaces(interfaces, rows, lower_bearings)
    connected = connections if connections is not None else attachment(components)
    assert all(part["closed_outward_volume"] for part in connected["components"].values()), connected
    assert not connected["shells_unconnected_to_sill"], connected["shells_unconnected_to_sill"]
    assert not bore_intrusions, bore_intrusions
    assert summary["max_retained_stone_in_air_m2"] <= AREA_TOLERANCE, summary
    assert summary["max_retained_edges_in_air_m"] <= LENGTH_TOLERANCE, summary
    assert not summary["unexpected_retained_contacts"], summary
    assert summary["min_sampled_seat_bearing_m2"] > AREA_TOLERANCE, summary
    assert summary["lata_bearing_planes"] > 0, summary
    return {**audit, **summary, "accepted_envelope_bounds_m": old.tolist(), "trial_bounds_m": bounds.tolist(),
            "aperture_depth_u": DEEP_RECESS, "aperture_depth_in_model_m": DEEP_RECESS * MAW,
            "envelope_height_m": MAH, "envelope_nominal_width_m": MAW,
            "open_air_at_test_planes": sum(row["protected_air_m2"] > AREA_TOLERANCE for row in rows),
            "trial_bore_intrusions_m2": bore_intrusions, "retained_contacts": interfaces,
            "assembly": connected, "horizontal_planes": rows}, native
