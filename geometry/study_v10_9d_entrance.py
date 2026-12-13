"""Refine the south doorway on the approved H1 export, with isolated review assets."""
import argparse
from itertools import combinations
import json
from pathlib import Path

import numpy as np
from shapely import union_all
from shapely.geometry import box
import trimesh as tm

from bijamandal_v9_4_first_bhumi import T
from study_v10_8a_first_bhumi import placed_mesh
from study_v10_9b_devakostha import ROOT, course, intervals, mesh_sha, overlaps, sections
from study_v10_9c_south_entrance import AREA_TOLERANCE, AXIS, SLOT, candidates, stairs

CHECKS = ROOT / 'geometry/verification'
PREFIX = 'portal_0_'
BANDS = range(1, 6)
FEET_REMOVED = tuple(f'{PREFIX}jamb_{band}_lower_panels' for band in range(1, 5))
TRIM_REMOVED = tuple(
    f'{PREFIX}jamb_{band}_{detail}'
    for band in BANDS
    for detail in (('spiral_foliage',) if band % 2 else ('figure_frames', 'lintel_flowers'))
) + tuple(f'{PREFIX}{name}' for name in (
    '05_niche_architrave_0', '05_niche_architrave_1',
    '06_lalatabimba_frame', '07_lalatabimba_recess', '08_floral_fascia',
))
COLOR = (190, 151, 115, 255)
CROWN0 = 10.2775
BAND_WIDTH = .249


def ledger(version, filename):
    return json.loads((CHECKS / version / filename).read_text())


def stones(scene, names):
    return {name: placed_mesh(scene, name) for name in names}


def facing(x, z, radius, rear, color=COLOR):
    """Triangulate both sides of a swept facing so mitred U corners stay solid."""
    x, z, radius, rear = np.broadcast_arrays(x, z, radius, rear)
    n = x.size
    ids = np.arange(n).reshape(x.shape)
    a, b = ids[:-1, :-1].ravel(), ids[:-1, 1:].ravel()
    c, d = ids[1:, :-1].ravel(), ids[1:, 1:].ravel()
    surface = np.vstack((np.column_stack((a, b, d)), np.column_stack((a, d, c))))
    ring = np.r_[ids[0, :-1], ids[:-1, -1], ids[-1, :0:-1], ids[:0:-1, 0]]
    next_id = np.roll(ring, -1)
    walls = np.vstack((np.column_stack((next_id, ring, ring+n)),
                       np.column_stack((next_id, ring+n, next_id+n))))
    vertices = np.vstack([np.column_stack((x.ravel(), -r.ravel(), z.ravel())) for r in (radius, rear)])
    mesh = tm.Trimesh(vertices, np.vstack((surface, surface[:, ::-1]+n, walls)), process=False)
    if mesh.volume < 0:
        mesh.invert()
    assert mesh.is_volume and mesh.body_count == 1
    mesh.visual.face_colors = color
    return mesh


def roll(value, centre, width):
    return np.exp(-((value-centre)/width)**2)


def foliate(u, phase, richness):
    """An undulating stem with pointed leaflets within continuous edge mouldings."""
    stem = .22*np.sin(phase)
    ribs = roll(u, stem, .085)
    # The two leaflets open off opposite sides of the same stem.
    opening = .51*np.sin(phase)**2
    branch = np.sign(np.sin(phase))
    leaf = stem+branch*opening
    sheath = roll(u, leaf, .095+.085*np.sin(phase)**2)
    leaflet = (np.sin(phase)**4)*sheath
    bead = roll(u, -stem*.7, .14)*roll(np.cos(phase), -.97, .17)
    return richness*(.46*ribs+.55*leaflet+.23*bead)


def jamb(band, host_radius):
    # Span between the retained raised fillets. The tops use their inherited .62 rise.
    centre_x = 1.305+(band-.5)*BAND_WIDTH
    spring = CROWN0+(band-.5)*BAND_WIDTH*.62
    first = 6.241
    leg = spring-first
    top = 2*centre_x
    flank = np.linspace(0., leg, round(leg/.018)+1)
    stations = np.r_[flank, np.linspace(leg, leg+top, round(top/.018)+1)[1:],
                     leg+top+flank[1:]]
    offset = np.linspace(-.080, .080, 21)
    delta, distance = np.meshgrid(offset, stations)
    u = delta/.080
    longitudinal = np.minimum(distance, stations[-1]-distance)
    if band == 5:
        # The inner edge of the retained stambha capital occupies the outer margin.
        return_to_capital = np.clip((longitudinal-(10.17-first))/.23, 0, 1)
        delta = delta*(1-.54*return_to_capital)-.036*return_to_capital
    left = distance <= leg
    right = distance >= leg+top
    across = (distance-leg)/top
    x = np.where(left, -centre_x-delta, np.where(right, centre_x+delta,
                 (2*across-1)*(centre_x+delta)))
    z = np.where(left, first+(leg+.62*delta)*distance/leg,
                 np.where(right, first+(leg+.62*delta)*(2*leg+top-distance)/leg,
                          spring+.62*delta))
    ends = np.minimum(longitudinal/.11, 1.)
    moulding = .016*roll(np.abs(u), .88, .095)
    if band in (2, 4):
        # Panel frames carry no figures. The crown continues as the same framed strip.
        repeat = .48 if band == 2 else .56
        panel = np.abs(np.cos(np.pi*longitudinal/repeat))
        border = .034*roll(np.abs(u), .70, .105)+.033*roll(panel, .990, .026)
        ornament = .009+np.maximum(border, moulding)
    elif band == 5:
        twist = 3.0*u-2*np.pi*longitudinal/.194
        ornament = .010+moulding+.032*np.clip(1-u*u, 0, 1)*(.5+.5*np.sin(twist))**3
    else:
        richness = .090 if band == 3 else .065
        period = .335 if band == 3 else .273
        ornament = .009+moulding+foliate(u, 2*np.pi*longitudinal/period, richness)
    return facing(x, z, host_radius+.004+ends*ornament, host_radius-.014)


def lalata():
    # The back steps into nested lintels. The face remains continuously carved
    # around a single, unfigured field. Depths refer to the reconstruction.
    z0, z1 = 10.354, 10.890
    rear_z = [z0, 10.415, 10.449, 10.569, 10.599, 10.726, 10.754, z1]
    rear_r = [19.523, 19.521, 19.336, 19.336, 19.152, 19.152, 18.973, 18.973]
    z = np.unique(np.r_[np.linspace(z0, z1, 83), rear_z])
    x, zz = np.meshgrid(np.linspace(-.36, .36, 85), z)
    z_middle = (z0+z1)/2
    field = ((np.abs(x)/.245)**6+(np.abs(zz-z_middle)/.174)**6)**(1/6)
    lip = .111*roll(field, 1.19, .117)+.034*roll(field, 1.43, .084)
    # Shallow diagonal spandrel cuts are strongest where the two mouldings turn.
    flare = .017*roll(field, 1.42, .21)*np.sin(13*np.arctan2(zz-z_middle, x))**2
    front = 19.660+lip+flare
    return facing(x, zz, front, np.interp(zz, rear_z, rear_r))


def fascia(host_radius, sill, head, tier):
    xs = np.linspace(-2.62, 2.62, 391)
    levels = np.linspace(sill+.017, head-.018, 37)
    x, z = np.meshgrid(xs, levels)
    u = 2*(z-sill)/(head-sill)-1
    edge = .048*roll(np.abs(u), .83, .089)+.019*roll(np.abs(u), .59, .10)
    span = np.clip((2.62-np.abs(x))/.06, 0, 1)
    if tier == 0:
        detail = foliate(u, 2*np.pi*x/.44, .151)
    else:
        v = (np.abs((x+.283) % .566-.283)/.283)**5
        blank = (v+(np.abs(u)/.63)**5)**.2
        detail = .068*roll(blank, 1.05, .105) + .027*roll(blank, 1.25, .077)
    return facing(x, z, host_radius+.012+span*(edge+detail), host_radius-.016)


def build(scene):
    items, hosts = {}, {}
    for band in BANDS:
        name = f'south_complete_band_{band}'
        host = f'{PREFIX}jamb_{band}_stone'
        items[name] = jamb(band, -placed_mesh(scene, host).bounds[0, 1])
        hosts[name] = {host: 'mitred facing bed'}
    core = 'south_complete_lalatabimba'
    items[core] = lalata()
    hosts[core] = {f'{PREFIX}jamb_{i}_stone': 'stepped blank-field backing' for i in range(1, 5)}
    # The pre-existing axial raised fillets are buried only within the applied centre frame.
    for i in range(1, 5):
        for edge in range(2):
            key = f'{PREFIX}jamb_{i}_fillet_{edge}'
            hosts[core][key] = 'concealed fillet behind centre frame'
    for tier, (number, low, high) in enumerate([(3, 11.410, 11.830), (6, 11.9725, 12.400)]):
        host = f'{PREFIX}lintel_{number:02}'
        name = f'south_complete_frieze_{tier+1}'
        items[name] = fascia(-placed_mesh(scene, host).bounds[0, 1], low, high, tier)
        hosts[name] = {host: 'rebated lintel fascia'}
    name = 'south_complete_receiving_courses'
    items[name] = course([
        (-.008, 2.767, 19.064), (.016, 2.779, 19.092), (.050, 2.779, 19.092),
        (.086, 2.750, 19.031), (.132, 2.750, 18.991), (.181, 2.716, 18.902),
        (.250, 2.712, 18.876), (.335, 2.68, 18.806), (.406, 2.68, 18.801),
        (.477, 2.64, 18.715), (1.034, 2.64, 18.685), (1.106, 2.66, 18.737),
        (1.163, 2.71, 18.741), (1.206, 2.73, 18.692), (1.262, 2.73, 18.574),
        (1.328, 2.76, 18.507), (1.402, 2.79, 18.505), (1.449, 2.79, 18.505),
    ], 12.634, rear=18.394, color=COLOR[:3])
    hosts[name] = {
        'access_facade_0': 'shallow rear bed in the retained portal fascia',
        f'{PREFIX}lintel_09': 'lower bearing on the retained lintel',
        'bhadra_portal_cap_0': 'concealed upper bearing beneath the retained cap',
    }
    for side, sign in [('left', -1), ('right', 1)]:
        name = f'south_complete_threshold_{side}'
        items[name] = course([
            (0., .43, 19.354), (.013, .46, 19.373), (.027, .46, 19.381),
            (.041, .437, 19.378), (.061, .417, 19.354), (.077, .407, 19.331),
        ], 5.309, centre=sign*2.08, rear=19.301, color=COLOR[:3])
        hosts[name] = {f'{PREFIX}02_threshold_2': 'retained sill flank below the tread'}
    return items, hosts


def write_parts(path, parts):
    scene = tm.Scene()
    for name, mesh in parts.items():
        scene.add_geometry(mesh, node_name=name, geom_name=name, transform=T)
    scene.export(path)


def verify_contacts(items, feet, fixed, hosts):
    local_at = sections({**items, **feet})
    fixed_at = sections(fixed)
    records = []
    tests = 0

    def check(name, mesh, other, target, outer_at, category):
        nonlocal tests
        if not overlaps(mesh.bounds, target.bounds):
            return
        area = volume = 0.
        peak, limits = None, []
        for midpoint, span in intervals(mesh, target):
            # The active overlap can begin inside a polygonal bevel between vertex levels.
            for z, weight in [(midpoint-.3873*span, 5/18), (midpoint, 4/9),
                              (midpoint+.3873*span, 5/18)]:
                hit = local_at(name, z).intersection(outer_at(other, z))
                tests += 1
                if hit.area <= AREA_TOLERANCE:
                    continue
                if category is None:
                    raise ValueError(f'{name} intersects {other} at {z:.6f} m: {hit.area:.9f} m² {hit.bounds}')
                if name == 'south_complete_lalatabimba':
                    assert hit.bounds[0] >= -.361 and hit.bounds[2] <= .361
                    # The furthest contacting stone is at least 14 mm behind the blank face.
                    assert hit.bounds[1] >= -19.646 and 10.353 < z < 10.891, (other, z, hit.bounds)
                if other == 'bhadra_portal_cap_0':
                    assert 14.079 < z < 14.084 and hit.bounds[1] >= -18.551
                volume += weight*span*hit.area
                if hit.area > area:
                    area, peak = hit.area, [float(z), *hit.bounds]
                limits.append(z)
        if peak is not None:
            records.append({'insert':name, 'contact_with':other, 'class':category,
                            'peak_contact_section_m2':area, 'sampled_contact_volume_m3':volume,
                            'peak_z_m_and_xy_bounds_m':peak,
                            'observed_height_range_m':[float(min(limits)), float(max(limits))]})

    for name, mesh in items.items():
        for other, host in fixed.items():
            check(name, mesh, other, host, fixed_at, hosts[name].get(other))
        for other, foot in feet.items():
            check(name, mesh, other, foot, local_at, None)
    for (first, a), (second, b) in combinations(items.items(), 2):
        within_centre = second == 'south_complete_lalatabimba' and first.startswith('south_complete_band_')
        if within_centre:
            check(second, b, first, a, local_at, 'concealed ornament behind centre frame')
        else:
            check(first, a, second, b, local_at, None)
    observed = {name: {row['contact_with'] for row in records if row['insert'] == name} for name in items}
    required = {name: {host for host, cls in beds.items() if not cls.startswith('concealed')}
                for name, beds in hosts.items()}
    for name, beds in required.items():
        assert beds <= observed[name], (name, beds-observed[name])
    return records, tests


def course_bearings(items, fixed):
    name = 'south_complete_receiving_courses'
    references = [('portal_0_lintel_09', 12.628), ('bhadra_portal_cap_0', 14.081)]
    at = sections({name:items[name], **{key:fixed[key] for key, _ in references}})
    result = []
    for host, z in references:
        footprint = at(name,z)
        overlap = footprint.intersection(at(host,z))
        coverage = overlap.area/footprint.area
        assert coverage > .999, (host, coverage)
        result.append({'host':host,'section_m':z,'projected_new_stone_m2':footprint.area,
                       'overlap_m2':overlap.area,'coverage':coverage})
    return result


def verify_passage(scene, items, feet, removed):
    window = np.asarray([[-1.60, -20.12, 5.40], [1.60, -6.90, 11.32]])
    fixed = candidates(scene, window, omit=(*removed, *FEET_REMOVED))
    at = sections({**fixed, **feet})
    retiring, trial = sections(removed), sections(items)
    extent = box(*window[0, :2], *window[1, :2])
    # Inspect the interior side wherever a revised shape actually reaches the strip.
    # The complete above-head profiles are retained for the annotated sections.
    relevant = [key for key, mesh in items.items() if overlaps(mesh.bounds,window)]
    events = []
    for name in relevant:
        triangles = items[name].triangles
        lowest, highest = triangles.min(axis=1), triangles.max(axis=1)
        reaches_clearance = (lowest[:, 0] < 1.30) & (highest[:, 0] > -1.30) & (lowest[:, 2] < 10.289)
        events.extend(triangles[reaches_clearance, :, 2].ravel())
    decorative_events = np.unique(np.clip(events, 5.407, 10.289))
    levels = np.unique(np.r_[np.linspace(5.407, 10.265, 105),
                            np.arange(10.266, 10.2905, .0005), np.linspace(10.315, 11.305, 35),
                            decorative_events-1e-5, decorative_events+1e-5])
    rows = []
    for z in levels[(levels >= 5.407) & (levels <= 11.315)]:
        retained = union_all([at(k, z).intersection(extent) for k in fixed.keys() | feet.keys()], grid_size=1e-8)
        baseline = union_all([retained, *[retiring(k, z) for k in removed]], grid_size=1e-8).intersection(extent)
        study = union_all([retained, *[trial(k, z) for k in relevant]], grid_size=1e-8).intersection(extent)
        prior_hit, new_hit = baseline.intersection(SLOT), study.intersection(SLOT)
        width = lambda stone: 2*extent.bounds[2] if stone.is_empty else min(2*extent.bounds[2], 2*stone.distance(AXIS))
        rows.append({'height_m':float(z), 'prior_centred_width_m':width(baseline), 'study_centred_width_m':width(study),
                     'prior_strip_stone_m2':prior_hit.area, 'study_strip_stone_m2':new_hit.area,
                     'strip_change_m2':prior_hit.symmetric_difference(new_hit).area})
    i = next(i for i, row in enumerate(rows) if row['prior_strip_stone_m2'] > AREA_TOLERANCE)
    j = next(i for i, row in enumerate(rows) if row['study_strip_stone_m2'] > AREA_TOLERANCE)
    assert i == j and i > 0
    clear = rows[:i]
    assert all(row['strip_change_m2'] <= AREA_TOLERANCE and
               abs(row['prior_centred_width_m']-row['study_centred_width_m']) < 1e-6 for row in clear)
    head = [rows[i-1]['height_m'], rows[i]['height_m']]
    assert 10.276 < head[0] < head[1] < 10.279
    wall = 'access_wall_shell_openings'
    shell_test = box(-1.30,-15.88,1.30,-6.91)
    structural_levels = (11.3049, 11.3051)
    lower, upper = [at(wall,z).intersection(shell_test).area for z in structural_levels]
    assert lower < AREA_TOLERANCE and abs(upper-shell_test.area) < AREA_TOLERANCE
    return {'structural_slot_probe':{'levels_m':structural_levels,
                                    'wall_stone_areas_m2':[lower,upper],
                                    'tested_radial_window_m':[6.91,15.88]},
            'clear_strip_m':2.600, 'minimum_centred_clear_width_m':min(r['study_centred_width_m'] for r in clear),
            'clear_radius_range_m':[6.90,20.12], 'first_carved_head_contact_bracket_m':head,
            'structural_slot_top_datum_m':11.305, 'max_clear_strip_change_m2':max(r['strip_change_m2'] for r in clear),
            'sections':rows}


def export_figures(source, names, path):
    figure_scene = tm.Scene()
    for name in names:
        matrix, key = source.graph[name]
        figure_scene.add_geometry(source.geometry[key], geom_name=name, node_name=name, transform=matrix)
    figure_scene.export(path)
    readback = tm.load(path, force='scene', process=False)
    for name in names:
        prior, later = (placed_mesh(s, name) for s in (source, readback))
        np.testing.assert_array_equal(prior.faces, later.faces)
        np.testing.assert_allclose(prior.vertices, later.vertices, atol=3e-6, rtol=0.)


def study(h1, feet_path, output):
    for path, version, audit, field in [
        (h1, 'v10.8d', 'export-full-h1.json', 'sha256'),
        (feet_path, 'v10.9c', 'south-entrance-audit.json', 'isolated_insert_sha256'),
    ]:
        assert mesh_sha(path) == ledger(version, audit)[field], path
    source = tm.load(h1, force='scene', process=False)
    approved_feet = tm.load(feet_path, force='scene', process=False)
    feet = stones(approved_feet, approved_feet.graph.nodes_geometry)
    assert len(feet) == 8
    items, hosts = build(source)
    output.mkdir(parents=True, exist_ok=True)
    insertion = output / 'south-complete-surround.glb'
    write_parts(insertion, items)
    study_scene = tm.load(insertion, force='scene', process=False)
    imported = stones(study_scene, items)
    for name, mesh in imported.items():
        assert mesh.is_volume and mesh.body_count == 1, name
        np.testing.assert_array_equal(mesh.faces, items[name].faces)
        np.testing.assert_allclose(mesh.vertices, items[name].vertices, atol=3e-6, rtol=0)
    removed = stones(source, TRIM_REMOVED)
    figures = sorted(n for n in source.graph.nodes_geometry if n.startswith(f'{PREFIX}figures_'))
    assert len(figures) == 6
    figure_path = output / 'south-inherited-figurative-overlays.glb'
    export_figures(source, figures, figure_path)
    bounds = tm.util.concatenate(list(imported.values())).bounds
    assert bounds[0, 1] >= -19.797 and bounds[1, 2] <= 14.084
    fixed = candidates(source, bounds, omit=(*FEET_REMOVED, *TRIM_REMOVED, *figures))
    contacts, cases = verify_contacts(imported, feet, fixed, hosts)
    print(f'Classified {len(contacts)} contacts over {cases} pair-section tests', flush=True)
    report = {
        'source_full_h1_sha256':mesh_sha(h1), 'approved_jamb_feet_sha256':mesh_sha(feet_path),
        'isolated_surround_sha256':mesh_sha(insertion), 'archived_south_figural_overlay_sha256':mesh_sha(figure_path),
        'preserved_feet_nodes':list(feet), 'superseded_foot_panels_from_v10_9c':list(FEET_REMOVED),
        'superseded_study_trim':list(TRIM_REMOVED), 'archived_figural_nodes':figures,
        'clearance_audit_reference':'v10.9c (accepted feet present in both variants)',
        'tested_retained_nodes':sorted(fixed), 'pair_section_tests':cases, 'classified_contacts':contacts,
        'unclassified_intersections':0, 'course_bearings':course_bearings(imported, fixed),
        'parts':{name:{'bounds_native_m':m.bounds.tolist(), 'triangles':len(m.faces), 'volume_m3':m.volume}
                 for name, m in imported.items()},
        'passage':verify_passage(source, imported, feet, removed),
        'south_stair_bodies':stairs(source),
    }
    (output/'south-complete-entrance-audit.json').write_text(json.dumps(report, indent=2)+'\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('full_h1', type=Path)
    parser.add_argument('approved_feet', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    study(args.full_h1, args.approved_feet, args.output)


if __name__ == '__main__':
    main()
