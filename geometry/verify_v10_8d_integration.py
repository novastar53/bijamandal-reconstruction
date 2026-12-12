"""Measure actual exported first-bhūmi roofs and summit components in model coordinates."""
import argparse
from itertools import combinations
import json
from pathlib import Path

import numpy as np
import trimesh as tm
from shapely import Polygon, build_area, get_coordinates, linestrings, union_all

from bijamandal_v9_plan import build_plan
from bijamandal_v10_2_hypotheses import FIRST_BOTTOM, FIRST_TOP
from finish_v10_8d_roof_surfaces import localize, visible
from kutastambha_v10_3 import Slice
from prepare_v10_8b_crown import ASSEMBLY_HEIGHTS, bearing, rim
from study_v10_8a_first_bhumi import CANOPY_BOTTOM, EPS, cut, merge_sections, placed_mesh
from study_v10_8c_first_bhumi import exact_face, inner_half, pose

ROOFS = tuple([f'S{q}-{j}' for q in range(1, 5) for j in range(2, 7)] +
              [f'N{q}-{j}' for q in range(1, 5) for j in range(1, 5)])
CROWN = ('vedi_skandha', 'griva', 'amalaka', *(f'cap_course_{i}' for i in range(1, 5)),
         'kalasa', 'bijapuraka')
CONTEXT = {
    'jangha': ('access_wall_shell_openings',),
    'bhadra': tuple(f'bhadra_transition_course_{j}_{q}' for j in (1, 2, 3) for q in range(4)),
    'mahanasi': ('mahanasi_v10_5d_east', 'mahanasi_v10_5d_north',
                 'mahanasi_v10_5d_west', 'mahanasi_v10_5d_south'),
    'mahanasi_seat': tuple(f'mahanasi_seat_{q}' for q in range(4)),
    'lata_spine': tuple(f'lata_spine_{q}' for q in range(4)),
    'lata_jala': tuple(f'gavaksha_jala_{d}' for d in ('east', 'north', 'west', 'south')),
    'lata_rails': tuple(f'lata_rail_{s}_{j}_{q}' for s in (-1, 1) for j in range(3) for q in range(4)),
    'second_bhumi': tuple(f'kutastambha_b2_{n}' for n in ROOFS),
}
TOL = 2e-5


def subset(mesh, start, stop):
    return mesh.submesh([np.arange(start, stop)], append=True, repair=False)


def section(shape, z):
    return cut(shape, z) if shape.bottom.min() < z < shape.top.max() else Polygon()


def bearing_face(mesh, z):
    # Union actual horizontal triangles so holes in the wall cap stay open.
    triangles = mesh.triangles
    on_datum = np.isclose(triangles[:, :, 2], z, rtol=0, atol=8e-6).all(axis=1)
    return merge_sections([Polygon(face[:, :2]) for face in triangles[on_datum]])


def noded_section(shape, z):
    # Legacy web simplification left T-junctions in some section linework.
    # Node the actual segments with a 0.1 µm planar tolerance before polygonizing.
    segments = shape.segments(z)
    return build_area(union_all(linestrings(segments), grid_size=1e-7)) if len(segments) else Polygon()


def audit(path, study, rows, hypothesis):
    scene = tm.load(path, force='scene', process=False)
    crown = {name: placed_mesh(scene, f'crown_{name}') for name in CROWN}
    joints = [bearing(a, crown[a], b, crown[b]) for a, b in zip(CROWN, CROWN[1:])]
    peak = crown['bijapuraka'].bounds[1, 2]
    assert abs(peak - ASSEMBLY_HEIGHTS[hypothesis]) < .005
    crown_height = peak - crown['vedi_skandha'].bounds[1, 2]
    assert abs(crown_height - 18.157895) < 1e-5
    disc = crown['amalaka']
    r = np.linalg.norm(disc.vertices[:, :2], axis=1)
    assert abs(2*r.max() - 16) < 1e-5
    ring = disc.vertices[np.isclose(disc.vertices[:, 2], disc.vertices[r.argmax(), 2], rtol=0, atol=5e-6)]
    radii = np.linalg.norm(ring[:, :2], axis=1)
    valleys = ring[np.isclose(radii, radii.min(), rtol=0, atol=2e-6), :2]
    stations = np.arctan2(valleys[:, 1], valleys[:, 0]) * 36 / (2 * np.pi) - .5
    ribs = len(np.unique(stations.round().astype(int) % 36))
    assert ribs == 36 and np.max(np.abs(stations - stations.round())) < 1e-4
    assert abs(8 - radii.min() - .576) < 1e-5
    vedi_seat, _ = rim(crown['vedi_skandha'], True)
    seat_diameter = float(2*np.linalg.norm(get_coordinates(vedi_seat), axis=1).max())
    assert abs(seat_diameter - 13.80) < 1e-5, seat_diameter

    canopy = placed_mesh(scene, 'cornice')
    canopy_cap, datum = exact_face(canopy, True)
    assert abs(datum - FIRST_BOTTOM) < 3e-6
    context = {role: [Slice(placed_mesh(scene, name)) for name in names] for role, names in CONTEXT.items()}
    tier_backing = placed_mesh(scene, 'tier_backing')
    upper_backing = placed_mesh(scene, 'upper_backing')
    wall = placed_mesh(scene, 'access_wall_shell_openings')
    backing = Slice(tier_backing)
    seats = {}
    for role, lower, upper, z in (
        ('wall_to_canopy', wall, canopy, CANOPY_BOTTOM),
        ('canopy_to_first_bhumi_backing', canopy, tier_backing, FIRST_BOTTOM),
        ('first_to_second_bhumi_backing', tier_backing, upper_backing, FIRST_TOP),
    ):
        a, b = bearing_face(lower, z), bearing_face(upper, z)
        seats[role] = dict(datum_m=z, bearing_m2=a.intersection(b).area, smaller_seat_m2=min(a.area, b.area))
        assert seats[role]['bearing_m2'] > .999 * seats[role]['smaller_seat_m2'] > 0, (role, seats[role])

    checks, sections, bodies = {}, {}, {}
    for name in ROOFS:
        mesh = placed_mesh(scene, name)
        template = study[name[0] + '4' + name[2:]]
        parts = {key: subset(mesh, *indices) for key, indices in template['triangle_ranges'].items()}
        for part in parts.values():
            assert part.is_watertight and part.is_winding_consistent and part.volume > 0
        body = parts['body']
        sole, base = exact_face(body, False)
        top, top_z = exact_face(body, True)
        assert abs(base - FIRST_BOTTOM) < 3e-6 and abs(top_z - FIRST_TOP) < 3e-6
        support = sole.intersection(canopy_cap)
        excess = sole.difference(canopy_cap)
        outward = pose(rows[name])[:2, 1]
        projection = get_coordinates(sole) @ outward
        rear = inner_half(outward, projection.min() + .30*np.ptp(projection))
        rear_unsupported = excess.intersection(rear).area
        assert rear_unsupported < TOL
        assert support.area/sole.area > (.87 if name.startswith('S') else .999)
        next_mesh = placed_mesh(scene, 'kutastambha_b2_' + name)
        next_roof = bearing_face(next_mesh, FIRST_TOP)
        next_overlap = top.intersection(next_roof).area
        assert next_overlap > .998 * next_roof.area > 0, (name, next_overlap, next_roof.area)
        local = localize(parts, rows[name])
        limits = local['body'].bounds
        exteriors = np.array([m.bounds for m in local.values()])
        beyond = np.maximum(limits[0] - exteriors[:, 0].min(axis=0), exteriors[:, 1].max(axis=0) - limits[1])
        assert max(beyond) < 3e-6, (name, beyond)
        front = visible(local, (0, 1, 0), density=175)
        oblique = visible(local, (.38, 1, .12), density=175)
        assert all(v['coverage'] > .995 for v in front.values())
        assert oblique['gavaksha_recess']['coverage'] > .995
        checks[name] = dict(underside_m2=sole.area, lower_bearing_m2=support.area,
                            intentional_outward_overhang_m2=excess.area, unsupported_rear_m2=rear_unsupported,
                            upper_seat_m2=next_roof.area, upper_bearing_m2=next_overlap,
                            beyond_bare_body_local_xyz_m=beyond.tolist(),
                            front_visibility=front, oblique_visibility=oblique,
                            intended_part_contacts_m2={key: 0. for key in parts if key != 'body'})
        sections[name] = {key: Slice(part) for key, part in parts.items()}
        bodies[name] = mesh.bounds

    # Keep authored breakpoints and samples just inside each short relief's
    # limits. Check all four retained cardinal faces, including the entrance.
    sample_names = ('S4-4', 'N4-2')
    heights = set(np.linspace(FIRST_BOTTOM + EPS, FIRST_TOP - EPS, 31))
    for name in sample_names:
        for key, part in sections[name].items():
            lo, hi = part.bottom.min(), part.top.max()
            heights.update((lo + EPS, (lo + hi)/2, hi - EPS))
            if key == 'body':
                for z in np.unique(np.round(np.r_[part.bottom, part.top], 5)):
                    heights.update((z - EPS, z + EPS))
    heights = sorted(z for z in heights if FIRST_BOTTOM < z < FIRST_TOP)
    rivals = [(a, b) for a, b in combinations(ROOFS, 2)
              if not np.any(np.maximum(bodies[a][0, :2], bodies[b][0, :2]) >
                            np.minimum(bodies[a][1, :2], bodies[b][1, :2]) + .25)]
    other_maxima = {key: [0., None] for key in CONTEXT}
    peer_overlap, peer_gap, backing_overlap = 0., float('inf'), {name: 0. for name in ROOFS}
    for z in heights:
        host = noded_section(backing, z)
        assert host.area > 600, ('Incomplete backing section', z, host.area)
        peers = {}
        for name, parts in sections.items():
            areas = {key: section(shape, z) for key, shape in parts.items()}
            body = areas['body']
            full = merge_sections(list(areas.values()))
            peers[name] = full.difference(host)
            backing_overlap[name] = max(backing_overlap[name], body.intersection(host).area)
            contacts = checks[name]['intended_part_contacts_m2']
            for key in contacts:
                if not areas[key].is_empty:
                    base = body
                    if key.startswith('gavaksha_'):
                        base = merge_sections([body, *(area for other, area in areas.items()
                                                       if other.startswith('gavaksha_') and other != key)])
                    elif key.startswith('ratha_'):
                        base = merge_sections([body, *(area for other, area in areas.items()
                                                       if other.startswith('_'.join(key.split('_')[:2]) + '_') and other != key)])
                    contacts[key] = max(contacts[key], areas[key].intersection(base).area)
        for a, b in rivals:
            if peers[a].is_empty or peers[b].is_empty:
                continue
            peer_overlap = max(peer_overlap, peers[a].intersection(peers[b]).area)
            peer_gap = min(peer_gap, peers[a].distance(peers[b]))
        exposed = merge_sections(list(peers.values()))
        for key, shapes in context.items():
            area = exposed.intersection(merge_sections([section(s, z) for s in shapes])).area
            if area > other_maxima[key][0]:
                other_maxima[key] = [area, z]
    assert min(backing_overlap.values()) > TOL
    unattached = {name: [key for key, area in row['intended_part_contacts_m2'].items() if area <= 1e-7]
                  for name, row in checks.items()}
    assert not any(unattached.values()), (unattached, peer_overlap, other_maxima)
    assert peer_overlap < TOL, peer_overlap
    assert all(a < TOL for key, (a, _) in other_maxima.items() if key not in ('mahanasi_seat',)), other_maxima
    return {
        'asset': path.name, 'temple_height_m': float(peak), 'crown_height_m': float(crown_height),
        'vedi_diameter_m': seat_diameter, 'amalaka_diameter_m': float(2*r.max()),
        'amalaka_ribs': ribs, 'amalaka_groove_m': float(8 - radii.min()),
        'crown_joints': joints, 'canopy_and_backing_seats': seats,
        'roof_assemblies': checks, 'evaluated_elevations_m': heights, 'body_backing_peak_overlap_m2': backing_overlap,
        'max_exposed_peer_overlap_m2': peer_overlap, 'minimum_sampled_peer_gap_m': peer_gap,
        'retained_context_overlap_m2_and_elevation_m': other_maxima,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('working', type=Path)
    parser.add_argument('targets', nargs='*')
    args = parser.parse_args()
    rows = {r['id']: r for r in build_plan()['rows']}
    study = json.loads((args.working/'surface-audit.json').read_text())
    for target in args.targets or [f'{form}-{h}' for form in ('full', 'decoded') for h in ASSEMBLY_HEIGHTS]:
        form, hypothesis = target.split('-')
        report = audit(args.working/f'{form}-v10.8d-{hypothesis}.glb', study, rows, hypothesis)
        (args.working/f'audit-{target}.json').write_text(json.dumps(report, indent=2)+'\n')
        print(target, len(report['roof_assemblies']), len(report['crown_joints']), len(report['evaluated_elevations_m']), flush=True)


if __name__ == '__main__':
    main()
