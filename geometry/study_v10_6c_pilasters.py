"""Local v10.6c review. Build and check two pilaster-niche bays against the archived wall."""

import argparse
from collections import defaultdict
from functools import lru_cache
from pathlib import Path

import numpy as np
import trimesh as tm
from shapely import affinity, union_all
from shapely.geometry import LineString, Polygon

from bijamandal_v9_4_first_bhumi import T, Ti
from gavaksha_v10_4 import stone_mesh
from gavaksha_v10_4b import complete, pipal
from kutastambha_v10_3 import Slice
from study_v10_3b_kutastambhas import native_mesh
from study_v10_4_gavaksha import save_json
from study_v10_4b_gavaksha import PIPAL_BOUNDS, build_grid
from study_v10_5_mahanasi import GENERATED, ROOT, export
from study_v10_6a_jangha import HEIGHTS, WALL, compare_wall_archive, quadrant_view, wall_node
from verify_v10_5b_mahanasi import stone_cut

BAYS = {"karna": "S1-4-1", "pratiratha": "S1-3-1"}
TRIALS = (.35, .55, .75)
QUADRANT_WIDTHS = {"karna": .55, "pratiratha": .35}
WAIST = .667
PALETTE = {"body": (174, 138, 106, 255), "relief": (186, 151, 117, 255), "recess": (159, 123, 94, 255)}
# Local mesh axes follow the source panel: across, upright, outward.
# Generators in the archaeology workspace use across, outward, upright instead.
PANEL_AXES = np.eye(4)[[0, 2, 1, 3]]


def colour(mesh, tone="body"):
    mesh.visual.face_colors = np.tile(PALETTE[tone], (len(mesh.faces), 1))
    return mesh


def courses(profile, *, centre=0., tone="body"):
    """Closed chamfered courses. Each row gives height, half-width and depth limits."""
    vertices = []
    for level, width, back, front in profile:
        bevel = min(.004, (front - back) * .23)
        ring = [(-width + bevel, back), (width - bevel, back), (width, back + bevel),
                (width, front - bevel), (width - bevel, front), (-width + bevel, front),
                (-width, front - bevel), (-width, back + bevel)]
        vertices.extend((x + centre, level, normal) for x, normal in ring)
    faces = []
    for step in range(len(profile) - 1):
        for k in range(8):
            a, b = 8 * step + k, 8 * step + (k + 1) % 8
            faces.extend(((a, b + 8, b), (a, a + 8, b + 8)))
    end = 8 * (len(profile) - 1)
    for k in range(1, 7):
        faces.extend(((0, k, k + 1), (end, end + k + 1, end + k)))
    mesh = tm.Trimesh(vertices=vertices, faces=faces, process=True)
    assert mesh.is_volume
    return colour(mesh, tone)


def slab(x0, x1, y0, y1, rear, top, tone="body"):
    return courses([(y0, (x1-x0)/2, rear, top), (y1, (x1-x0)/2, rear, top)],
                   centre=(x0+x1)/2, tone=tone)


@lru_cache
def relief_source(kind):
    if kind == "pipal":
        design, bounds = pipal(), PIPAL_BOUNDS
    else:
        design, bounds = complete(), (-3., 0., 3., 4.06)
    mesh = stone_mesh(*build_grid(design.layers(), bounds, .038)).apply_transform(PANEL_AXES)
    assert mesh.is_volume and mesh.body_count == 1
    return mesh


def fit_relief(kind, centre, width, low, high, rear, front):
    mesh = relief_source(kind).copy()
    original = mesh.bounds
    low_corner = (centre-width/2, low, rear)
    target = np.array([width, high-low, front-rear])
    mesh.apply_translation(-original[0])
    mesh.apply_scale(target / np.diff(original, axis=0)[0])
    return colour(mesh.apply_translation(low_corner), "relief")


def shaft_face(shaft):
    depth = shaft.bounds[1, 2]
    mask = np.all(np.isclose(shaft.triangles[:, :, 2], depth), axis=1)
    front = shaft.triangles[mask]
    assert len(front) and np.all(shaft.face_normals[mask, 2] > .999)
    face = union_all([Polygon(triangle[:, :2]) for triangle in front])
    sampled = [face.intersection(LineString([(-1., v), (1., v)]))
               for v in np.linspace(.603, .735, 9)]
    assert all(c.geom_type == "LineString" for c in sampled)
    left = max(s.bounds[0] for s in sampled)
    right = min(s.bounds[2] for s in sampled)
    centre = (left+right)/2
    assert abs(centre) < 1e-7
    return float(centre), float(right-left), float(depth)


def facing_depth(geometry, xy):
    """Intersections along the face normal by projecting actual triangles."""
    tri = geometry.triangles
    u = tri[:, 1] - tri[:, 0]
    v = tri[:, 2] - tri[:, 0]
    determinant = u[:, 0]*v[:, 1] - u[:, 1]*v[:, 0]
    indices = np.flatnonzero(np.abs(determinant) > 1e-12)
    u, v, det, origin = u[indices], v[indices], determinant[indices], tri[indices, 0]
    delta = xy - origin[:, :2]
    s = (delta[:, 0]*v[:, 1] - delta[:, 1]*v[:, 0])/det
    t = (u[:, 0]*delta[:, 1] - u[:, 1]*delta[:, 0])/det
    within = (s >= -1e-7) & (t >= -1e-7) & (s+t <= 1.+1e-7)
    depth = origin[within, 2] + s[within]*u[within, 2] + t[within]*v[within, 2]
    return max(depth, default=-np.inf)


def components(shaft, role, fraction, axis_lengths):
    centre, usable, front = shaft_face(shaft)
    kind = "pipal" if role == "karna" else "gavaksha"
    width = usable * fraction
    leaf_height = width * axis_lengths[0] / axis_lengths[1] * (1.24 if role == "karna" else 1.16)
    rise = (.065 if role == "karna" else .055)
    c = {}
    c["shaft"] = shaft
    c["pedestal"] = courses([
        (0., .169, -.025, .069), (.012, .169, -.025, .069), (.022, .150, -.025, .049),
        (.041, .147, -.025, .046), (.056, .158, -.025, .064), (.070, .143, -.025, .048),
        (.088, .135, -.025, .039), (.100, .130, -.025, .041)])
    c["capital"] = courses([
        (.878, .124, -.024, .030), (.896, .127, -.024, .040),
        (.906, .138, -.024, rise-.020), (.923, .153, -.024, rise-.006),
        (.936, .155, -.024, rise), (.950, .148, -.024, rise-.004),
        (.960, .154, -.024, rise-.002), (.971, .163, -.024, rise+.008),
        (1., .168, -.024, rise+.008)])
    for sign in (-1, 1):
        side = "e" if sign == 1 else "w"
        c[f"shaft-fillet-{side}"] = courses([
            (.092, .006, .021, .036), (.12, .004, .021, .032),
            (.56, .004, .021, .032), (.59, .0035, .021, .031),
            (.862, .0035, .021, .031), (.890, .006, .021, .038)], centre=sign*.109)
        c[f"colonnette-{side}"] = courses([
            (.134, .019, .012, .058), (.153, .019, .012, .058), (.160, .015, .014, .050),
            (.178, .016, .014, .051), (.193, .013, .016, .046), (.378, .012, .016, .047),
            (.397, .015, .014, .054), (.411, .018, .013, .061), (.425, .020, .012, .065),
            (.437, .019, .012, .062)], centre=sign*.096)
        c[f"niche-reveal-{side}"] = courses([
            (.147, .018, -.010, .035), (.176, .017, -.010, .035),
            (.418, .017, -.010, .037), (.442, .018, -.010, .042)], centre=sign*.090)
    c["niche-pedestal"] = courses([
        (.112, .116, -.005, .045), (.125, .121, -.005, .054),
        (.137, .117, -.005, .057), (.157, .113, -.005, .048)])
    c["recess-back"] = slab(-.115, .115, .124, .455, -.018, .006, "recess")
    c["niche-architrave"] = courses([
        (.427, .117, .014, .052), (.440, .120, .014, .063),
        (.453, .118, .014, .062), (.464, .112, .013, .050)])
    c["pediment-seat"] = courses([
        (.452, .111, .010, .050), (.464, .113, .010, .057),
        (.473, .107, .010, .051), (.536, .095, .010, .040),
        (.552, .102, .010, .048), (.562, .107, .010, .053)])
    c["miniature-pediment"] = fit_relief(kind, centre, .163 if role=="karna" else .176,
                                        .469, .544, .033, .072)
    c["waist-tablet"] = courses([
        (.595, .103, .018, front+.006), (.605, .110, .018, front+.017),
        (.616, .105, .018, front+.017), (.719, .105, .018, front+.017),
        (.730, .110, .018, front+.015), (.740, .102, .018, front+.006)])
    c["waist-leaf"] = fit_relief("pipal", centre, width, WAIST-leaf_height/2, WAIST+leaf_height/2,
                                front+.012, front+(.044 if role=="karna" else .037))
    return c


def transformed(mesh, matrix):
    return mesh.copy().apply_transform(matrix)


def aabb_overlap(a, b):
    return np.all(a[1] > b[0]) and np.all(b[1] > a[0])


def adjacent_sections(parts, retained, expect):
    """Measure contacts on horizontal slices in local coordinates, with metre area conversion later."""
    native = {key: transformed(mesh, Ti) for key, mesh in parts.items()}
    context = {key: transformed(mesh, Ti) for key, mesh in retained.items()}
    contacts, interferences = {}, {}
    for key, mesh in native.items():
        near = {other: value for other, value in (native | context).items()
                if other != key and aabb_overlap(mesh.bounds, value.bounds)}
        if not near:
            continue
        against = {name: Slice(other) for name, other in near.items()}
        section = Slice(mesh)
        low, high = mesh.bounds[:, 2]
        levels = list(np.linspace(low, high, 35)[1:-1])
        for other in near.values():
            bottom = max(low, other.bounds[0, 2])
            top = min(high, other.bounds[1, 2])
            levels.extend(np.linspace(bottom, top, 7)[1:-1])
        maximum = defaultdict(float)
        for height in levels:
            shape = stone_cut(section, height + .0000003)[0]
            if shape.is_empty:
                continue
            for name, cut in against.items():
                contour = stone_cut(cut, height + .0000003)[0]
                if contour.is_empty:
                    continue
                area = shape.intersection(contour).area
                maximum[name] = max(maximum[name], area)

        contacts[key] = {name: area for name, area in maximum.items() if area > 1e-9 and name in expect.get(key, set())}
        interferences[key] = {name: area for name, area in maximum.items() if area > 1e-8 and name in context and name != WALL}
    return contacts, {name: overlaps for name, overlaps in interferences.items() if overlaps}


def neighbour_clearance(parts, context, lengths):
    own = [Slice(transformed(mesh, Ti)) for mesh in parts.values()]
    other = {name: Slice(transformed(mesh, Ti)) for name, mesh in context.items() if name != WALL}
    def to_metres(section):
        return affinity.scale(section, xfact=lengths[0], yfact=lengths[2], origin=(0, 0))
    gaps = {}
    for level in np.linspace(.025, .975, 39):
        section = to_metres(union_all([stone_cut(part, level)[0] for part in own]))
        for name, candidate in other.items():
            outline = stone_cut(candidate, level)[0]
            if not outline.is_empty:
                gap = section.distance(to_metres(outline))
                gaps[name] = min(gap, gaps.get(name, np.inf))
    closest = sorted(gaps.items(), key=lambda item: item[1])[:3]
    assert closest and closest[0][1] > .0001
    return dict(closest)


def verify(parts, context, lengths, role, trial):
    contacts_required = {
        "pedestal": {"shaft"}, "capital": {"shaft"},
        "shaft-fillet-e": {"shaft"}, "shaft-fillet-w": {"shaft"},
        "colonnette-e": {"shaft", "niche-pedestal", "niche-architrave"},
        "colonnette-w": {"shaft", "niche-pedestal", "niche-architrave"},
        "niche-reveal-e": {"recess-back", "colonnette-e", "shaft"},
        "niche-reveal-w": {"recess-back", "colonnette-w", "shaft"},
        "niche-pedestal": {"shaft"}, "recess-back": {"niche-pedestal", WALL},
        "niche-architrave": {"colonnette-e", "colonnette-w"},
        "pediment-seat": {"shaft", "niche-architrave"}, "miniature-pediment": {"pediment-seat"},
        "waist-tablet": {"shaft"}, "waist-leaf": {"waist-tablet"},
    }
    contacts, interferences = adjacent_sections(parts, context, contacts_required)
    missing = [part for part, requirements in contacts_required.items() if not requirements <= contacts.get(part, {}).keys()]
    assert not missing and not interferences, (role, trial, missing, interferences, contacts)
    for key in parts:
        assert parts[key].is_volume, (role, trial, key)
    recess_shell = context[WALL]
    assert facing_depth(recess_shell, (0., .28)) < .009
    depth = np.array([
        max(facing_depth(mesh, (x, y)) for mesh in (parts | {WALL: recess_shell}).values())
        for x in np.linspace(-.060, .060, 7) for y in np.linspace(.173, .402, 12)])
    assert np.isfinite(depth).all() and depth.max() < .012, (role, trial, depth.max())
    assert parts["waist-leaf"].bounds[0,1] > parts["pediment-seat"].bounds[1,1]
    assert parts["capital"].bounds[0,1] > parts["waist-tablet"].bounds[1,1]
    return {
        "recess_clearance_to_niche_lip_m": float((.048-depth.max())*lengths[2]),
        "recess_rays": len(depth),
        "recess_max_face_depth_m": float(depth.max()*lengths[2]),
        "projected_ornament_width_m": float(parts["waist-leaf"].extents[0]*lengths[0]),
        "projected_ornament_height_m": float(parts["waist-leaf"].extents[1]*lengths[1]),
        "intentional_sampled_contact_m2": {key: {other: area*lengths[0]*lengths[2] for other, area in values.items()}
                                            for key, values in contacts.items() if values},
        "unintended_neighbor_overlap": interferences,
        "closed_components": len(parts),
    }


def verify_quadrant_exports(folder, replaced_count):
    retained = tm.load(folder/"quadrant-retained.glb", force="scene")
    revised = tm.load(folder/"quadrant-trial.glb", force="scene")
    baseline = set(retained.graph.nodes_geometry)
    candidate = set(revised.graph.nodes_geometry)
    assert len(baseline-candidate) == replaced_count
    for name in baseline & candidate:
        old_pose, old_key = retained.graph[name]
        new_pose, new_key = revised.graph[name]
        a, b = retained.geometry[old_key], revised.geometry[new_key]
        assert np.array_equal(old_pose, new_pose), name
        assert np.array_equal(a.vertices, b.vertices) and np.array_equal(a.faces, b.faces), name
    for name in candidate-baseline:
        _, key = revised.graph[name]
        assert name.startswith("v10.6c-") and revised.geometry[key].is_volume, name
    return {"common_nodes_unchanged": len(baseline & candidate), "removed_local_trim_nodes": replaced_count,
            "new_closed_nodes": len(candidate-baseline)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archives", type=Path, default=GENERATED/"v10.5d-study")
    parser.add_argument("--output", type=Path, default=GENERATED/"v10.6c-study")
    parser.add_argument("--checks", type=Path, default=ROOT/"geometry/verification/v10.6c")
    args = parser.parse_args()
    for folder in (args.output, args.checks):
        folder.mkdir(parents=True, exist_ok=True)
    def load(index):
        return tm.load(args.archives/f"bijamandal_v10_5d-h{index}.glb", force="scene")
    scene = load(1)
    names = {name for name in scene.graph.nodes_geometry if wall_node(name)}
    for index, height in enumerate(HEIGHTS, 1):
        archive = scene if index == 1 else load(index)
        assert abs(archive.extents[1]-height) < .005
        compare_wall_archive(scene, archive, names)
    wall = {key: native_mesh(scene, key) for key in sorted(names)}
    quadrant = quadrant_view(wall)
    revised = dict(quadrant)
    records = {}
    views = {}
    replaced_count = 0
    for role, bay in BAYS.items():
        prefix = f"old_wall_{bay}_"
        shaft_node = prefix + "02_pilaster_shaft"
        pose, key = scene.graph[shaft_node]
        shaft = scene.geometry[key]
        matrix = Ti @ pose
        inverse = np.linalg.inv(matrix)
        lengths = np.linalg.norm(matrix[:3,:3], axis=0)
        centre, width, face_depth = shaft_face(shaft)
        world_normal = matrix[:3, 2] / lengths[2]
        assert abs(world_normal[2]) < 1e-7 and world_normal @ matrix[:3, 3] > 0
        previous = facing_depth(scene.geometry[scene.graph[prefix+"12_upper_panel"][1]], (centre, WAIST))
        assert previous > face_depth
        replaced = [name for name in quadrant if name.startswith(prefix) and name != shaft_node]
        assert len(replaced) == 11
        replaced_count += len(replaced)
        for name in replaced:
            revised.pop(name)
        sweep = transformed(slab(-.46, .46, -.015, 1.015, -.51, .45), matrix).bounds
        world_context = {name: mesh for name, mesh in wall.items() if not name.startswith(prefix)
                         and aabb_overlap(sweep, mesh.bounds)}
        context = {name: transformed(mesh, inverse) for name, mesh in world_context.items()}
        legacy_extent = tm.util.concatenate([scene.geometry[scene.graph[name][1]] for name in (replaced + [shaft_node])]).bounds
        records[role] = {
            "archive_face_centre_world_m": (matrix @ [centre, WAIST, face_depth, 1.])[:3].tolist(),
            "outward_normal_world": world_normal.tolist(),
            "width_axis_world": (matrix[:3,0]/lengths[0]).tolist(),
            "usable_face_width_m": float(width*lengths[0]), "prior_central_cover_projection_m": float((previous-face_depth)*lengths[2]),
            "archived_trim_removed_in_review": sorted(replaced),
            "trials": {},
        }
        views[role] = {"centre": (T @ matrix @ [centre, .50, face_depth, 1.])[:3].tolist(),
                       "normal": (T[:3,:3] @ matrix[:3,2]/lengths[2]).tolist(),
                       "across": (T[:3,:3] @ matrix[:3,0]/lengths[0]).tolist(),
                       "waist": (T @ matrix @ [centre, WAIST, face_depth, 1.])[:3].tolist()}
        for ratio in TRIALS:
            parts = components(shaft, role, ratio, lengths)
            extent = tm.util.concatenate(list(parts.values())).bounds
            assert np.all(extent[0] >= legacy_extent[0] - 1e-6) and np.all(extent[1] <= legacy_extent[1] + 1e-6)
            result = verify(parts, context, lengths, role, ratio)
            result["nearest_neighbour_section_clearances_m"] = neighbour_clearance(parts, context, lengths)
            result["within_archived_bay_envelope"] = True
            records[role]["trials"][str(ratio)] = result
            world = {f"v10.6c-{role}-{name}": transformed(mesh, matrix) for name, mesh in parts.items()}
            export(world, args.output/f"{role}-{int(ratio*100)}.glb", T)
            if ratio == QUADRANT_WIDTHS[role]:
                chosen = {name: mesh for name, mesh in world.items() if not name.endswith("-shaft")}
                revised.update(chosen)
                export({name: mesh for name, mesh in world.items() if "niche-" in name or "colonnette" in name
                        or "pediment" in name or name.endswith("-recess-back")}, args.output/f"{role}-niche.glb", T)
    export(quadrant, args.output/"quadrant-retained.glb", T)
    export(revised, args.output/"quadrant-trial.glb", T)
    save_json(args.output/"views.json", views)
    save_json(args.checks/"pilaster-niche-checks.json", {
        "retained_heights_m": HEIGHTS, "archived_wall_nodes_identical": len(names),
        "glb_round_trip": verify_quadrant_exports(args.output, replaced_count),
        "edited_faces": len(BAYS), "quadrant_trials": QUADRANT_WIDTHS,
        "bays": records,
    })


if __name__ == "__main__":
    main()
