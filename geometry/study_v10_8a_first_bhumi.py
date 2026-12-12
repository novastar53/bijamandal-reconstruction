"""Build only the v10.8a isolation and east–south review assets. Internal units are metres."""
import argparse
from itertools import combinations
import json
from pathlib import Path

import numpy as np
import trimesh as tm
from PIL import Image, ImageDraw
from scipy.interpolate import PchipInterpolator
from shapely import LineString, Polygon, union_all

from bijamandal_v9_2_base import inputs
from bijamandal_v9_4_first_bhumi import CP, H, P, Q, T, Ti, caploft, rad
from bijamandal_v9_plan import build_plan
from bijamandal_v10_2_hypotheses import FIRST_BOTTOM, FIRST_TOP
from kutastambha_v10_3 import Slice, gavaksha
from render_kutastambha_v10_3 import INK, LINE, MUTED, PAPER, font, project, render, title
from review_v10_3_quadrant import write_csv
from verify_v10_5b_mahanasi import stone_cut

CANOPY_BOTTOM = FIRST_BOTTOM - H
ROOT = Path(__file__).resolve().parents[1]
# Height / cheek width / depth, each as a fraction of the established roof envelope.
PRINCIPAL = np.array([
    (0, .80, .82), (.035, .80, .82), (.055, .94, .95), (.09, .94, .95),
    (.13, .83, .86), (.16, 1, 1), (.19, .99, .99), (.24, .93, .94),
    (.33, .92, .93), (.43, .87, .90), (.53, .79, .83), (.63, .68, .76),
    (.73, .55, .67), (.81, .46, .58), (.832, .45, .55), (.850, .54, .65),
    (.875, .53, .63), (.905, .41, .49), (.95, .39, .47), (1, .38, .46),
])
NANDI = np.array([
    (0, .80, .82), (.038, .80, .82), (.060, .90, .92), (.094, .91, .94),
    (.13, .85, .88), (.172, .98, .99), (.204, .99, .99), (.25, .95, .96),
    (.37, .93, .92), (.47, .89, .88), (.57, .82, .85), (.68, .73, .77),
    (.77, .58, .68), (.83, .46, .59), (.855, .51, .61), (.884, .50, .60),
    (.922, .41, .50), (1, .38, .46),
])
# Chhādya through the major drip at .44, then the narrower varaṇḍikā courses.
# The first and last boundaries are the retained datum and receiving seat.
CORNICE = np.array([
    (0, 0), (.04, .10), (.07, .10), (.135, .26), (.185, .26), (.245, .08),
    (.30, .06), (.36, .42), (.395, .48), (.43, .48), (.49, .20),
    (.55, .08), (.61, .08), (.66, .26), (.72, .26), (.77, .10),
    (.83, .10), (.90, .25), (.95, .26), (1, .04),
])
STUDY_ROOFS = ('S4-2', 'N4-1', 'S4-3', 'N4-2', 'S4-4', 'N4-3', 'S4-5', 'N4-4', 'S4-6')
CLAY = (181, 144, 109)
NEW_ROOF = (194, 149, 104)
NEW_NANDI = (197, 156, 119)
EPS = .00012
AREA_TOLERANCE = 2e-5


def placed_mesh(scene, node):
    matrix, key = scene.graph[node]
    mesh = scene.geometry[key].copy()
    mesh.apply_transform(Ti @ matrix)
    return mesh


def crop(mesh, planes):
    for normal, distance in planes:
        greater = mesh.vertices @ normal >= distance
        if not greater.any():
            return None
        if not greater.all():
            mesh = mesh.slice_plane(distance * np.array(normal), normal)
    return mesh if len(mesh.faces) else None


def roof_profile(row, base, variant):
    small = row['id'].startswith('N')
    data = (NANDI if small else PRINCIPAL) if variant else P
    angle = np.radians(row['angle_deg'])
    outward = np.array([np.cos(angle), np.sin(angle)])
    tangent = np.array([-np.sin(angle), np.cos(angle)])
    profile = PchipInterpolator(data[:, 0], data[:, 1:], axis=0) if variant else None
    width, depth = (1.02, 1.45) if small else (2.8, 2.45)
    study_plan = Q.copy()
    if variant and small:
        # Broader frontage on the emerging side. The buried rear seat stays fixed.
        study_plan[study_plan[:, 1] > .10, 1] = np.interp(
            study_plan[study_plan[:, 1] > .10, 1], [.10, .19, .32, .44, .50],
            [.10, .24, .38, .47, .50],
        )

    def section(t):
        w, d = (profile(t) if variant else [np.interp(t, data[:, 0], data[:, i]) for i in (1, 2)]) * np.array([width, depth])
        core = base.buffer(-(.72 + .32 * t), join_style=2, mitre_limit=2)
        centre = rad(core, outward) + (-.20 if small else .08) * d
        blend = min(1., t / .14, (1. - t) / .14)
        xy = Q + (study_plan - Q) * blend
        return xy * [w, d] + [0., centre]

    heights = np.unique(np.round(np.r_[data[:, 0], np.linspace(0, 1, 69)], 9))
    rr = [section(t) for t in heights]
    body = caploft(rr, FIRST_BOTTOM + H * heights, NEW_NANDI if small else NEW_ROOF)
    parts = {'body': body}
    if variant:
        # Reuse the accepted recessed field and arch roll at this roof's local scale.
        # Only the ornament follows the roof face. Each roof has its own envelope.
        gavaksha(parts, 'gavaksha', 0., FIRST_BOTTOM + H * (.255 if small else .265),
                 .36 if small else .53, H * (.15 if small else .19), -.075, .052 if small else .077)
        for part, relief in parts.items():
            if part == 'body':
                continue
            vertices = relief.vertices.copy()
            for vertex in vertices:
                t = (vertex[2] - FIRST_BOTTOM) / H
                plan = Polygon(section(t))
                x = vertex[0]
                lines = plan.intersection(LineString([(x, -40), (x, 40)]))
                # At this x the front end is the exterior stone face.
                vertex[1] += lines.bounds[3]
            relief.vertices = vertices
    axes = np.eye(4)
    axes[:2, 0] = tangent
    axes[:2, 1] = outward
    for mesh in parts.values():
        mesh.apply_transform(axes)
    return parts, heights


def canopy_controls():
    steps, released = CP.T
    rounded = np.minimum(PchipInterpolator(*CORNICE.T)(steps), released)
    # Preserve the catalogue of ring heights and the last receiving courses.
    return steps, np.where(steps >= .83, released, rounded)


def canopy(legacy):
    mesh = legacy.copy()
    shift = canopy_controls()[1] - CP[:, 1]
    vertices = mesh.vertices.copy()
    rings = np.abs(vertices[:, 2, None] - (CANOPY_BOTTOM+H*CP[:,0])[None,:]).argmin(axis=1)
    radius = np.linalg.norm(vertices[:, :2], axis=1)
    rim = radius > 1.
    vertices[rim,:2] *= (1.+shift[rings[rim]]/radius[rim])[:,None]
    mesh.vertices = vertices
    return paint(mesh, CLAY)


def isolated_cornice():
    from bijamandal_v10_0_access import extrude
    levels, offsets = canopy_controls()
    trace = np.c_[offsets, (levels-1)*H]
    profile = Polygon([[-.42,-H], *trace, [-.42,0.]])
    meshes = extrude(profile, -1.3, 1.3, CLAY)
    mesh = tm.util.concatenate(meshes)
    change = np.eye(4)
    change[:3, :3] = [[0.,0.,1.],[1.,0.,0.],[0.,1.,0.]]
    mesh.apply_transform(change)
    return mesh


def cut(mesh_slice, z):
    area, _ = stone_cut(mesh_slice, z)
    return area if area.is_valid else area.buffer(0)


def merge_sections(areas):
    return union_all(areas, grid_size=2e-7)


def contact_sample(old_parts, new_parts, core, context, heights):
    old = {name: Slice(mesh) for name, mesh in old_parts.items()}
    new = {name: {part: Slice(mesh) for part, mesh in parts.items()} for name, parts in new_parts.items()}
    core = Slice(core)
    fixed = {name: Slice(mesh) for name, mesh in context.items()}
    results = []
    for z in heights:
        support = cut(core, z) if FIRST_BOTTOM < z < FIRST_TOP else Polygon()
        existing = {name: cut(section, z) for name, section in old.items()}
        slices = {name: {key: cut(section, z) for key, section in sections.items()} for name, sections in new.items()}
        trial = {name: merge_sections(list(sections.values())) for name, sections in slices.items()}
        exposed = {name: geometry.difference(support) for name, geometry in trial.items()
                   if name != 'cornice' and not geometry.is_empty}
        pairs = list(combinations(exposed.values(), 2))
        row = {'elevation_m': float(z),
               'min_peer_gap_m': min((a.distance(b) for a, b in pairs), default=None),
               'max_peer_overlap_m2': max((a.intersection(b).area for a, b in pairs), default=0.),
               'min_backing_overlap_m2': min((slices[name]['body'].intersection(support).area for name in exposed), default=None),
               'retained': {}, 'ornament_contacts_m2': {}}
        for name, sections in slices.items():
            if 'gavaksha_moulding' in sections and not sections['gavaksha_moulding'].is_empty:
                fieldkey = 'gavaksha_field'
                field = sections[fieldkey]
                rim = sections['gavaksha_moulding']
                body = sections['body']
                row['ornament_contacts_m2'][name] = [
                    field.intersection(body).area, rim.intersection(body).area, rim.intersection(field).area]
        for kind, names in GROUPS.items():
            shared = [cut(fixed[name], z) for name in names if name in fixed and fixed[name].bottom.min() < z < fixed[name].top.max()]
            if not shared:
                continue
            stone = merge_sections(shared)
            if stone.is_empty:
                continue
            baseline = merge_sections(list(existing.values())).intersection(stone)
            current = merge_sections(list(trial.values())).intersection(stone)
            row['retained'][kind] = {'baseline_overlap_m2': baseline.area, 'trial_overlap_m2': current.area,
                                     'trial_increase_m2': max(0., current.area - baseline.area),
                                     'outside_baseline_contact_m2': current.difference(baseline, grid_size=2e-7).area}
        results.append(row)
    return results


GROUPS = {
    'jangha': ('access_wall_shell_openings',),
    'cardinal_bhadra': tuple(f'bhadra_transition_course_{j}_{i}' for j in (1, 2, 3) for i in (0, 1)),
    'mahanasi': ('mahanasi_v10_5d_east', 'mahanasi_v10_5d_south'),
    'mahanasi_seat': ('mahanasi_seat_0', 'mahanasi_seat_3'),
    'lata_spine': ('lata_spine_0', 'lata_spine_3'),
    'lata_jala': ('gavaksha_jala_east', 'gavaksha_jala_south'),
    'lata_rails': tuple(f'lata_rail_{s}_{j}_{i}' for s in (-1, 1) for j in range(3) for i in (0, 3)),
    'second_bhumi': tuple(f'kutastambha_b2_{name}' for name in STUDY_ROOFS),
    'upper_backing': ('upper_backing',),
}


def seating(old_parts, new_parts, wall, retained):
    records = []
    z = FIRST_TOP
    for name in STUDY_ROOFS:
        target = cut(Slice(retained['kutastambha_b2_' + name]), z + EPS)
        baseline = cut(Slice(old_parts[name]), z - EPS)
        trial = cut(Slice(new_parts[name]['body']), z - EPS)
        records.append({'id': name, 'elevation_m': z, 'seat_area_m2': target.area,
                        'baseline_overlap_m2': baseline.intersection(target).area,
                        'trial_overlap_m2': trial.intersection(target).area,
                        'seat_profile_difference_m2': trial.symmetric_difference(baseline).area})
    for name, z, base in [('wall_to_canopy', CANOPY_BOTTOM, wall), ('canopy_to_tier_backing', FIRST_BOTTOM, retained['tier_backing'])]:
        lower, upper = ((base, new_parts['cornice']['body']) if name == 'wall_to_canopy' else
                        (new_parts['cornice']['body'], base))
        a = cut(Slice(lower), z - EPS)
        b = cut(Slice(upper), z + EPS)
        records.append({'id': name, 'elevation_m': z, 'seat_area_m2': min(a.area, b.area),
                        'trial_overlap_m2': a.intersection(b).area})
    canopy_top = cut(Slice(new_parts['cornice']['body']), FIRST_BOTTOM-EPS)
    for name in STUDY_ROOFS:
        roof = cut(Slice(new_parts[name]['body']), FIRST_BOTTOM+EPS)
        records.append({'id': 'canopy_to_'+name, 'elevation_m': FIRST_BOTTOM,
                        'seat_area_m2': roof.area, 'trial_overlap_m2': roof.intersection(canopy_top).area})
    upper = cut(Slice(retained['upper_backing']), FIRST_TOP + EPS)
    lower = cut(Slice(retained['tier_backing']), FIRST_TOP - EPS)
    records.append({'id': 'backing_to_second_bhumi', 'elevation_m': FIRST_TOP,
                    'seat_area_m2': min(upper.area, lower.area), 'trial_overlap_m2': upper.intersection(lower).area})
    return records


def paint(mesh, color):
    mesh.visual = tm.visual.ColorVisuals(mesh=mesh, face_colors=np.tile([*color,255],(len(mesh.faces),1)))
    return mesh


def fit(mesh, direction, size, scale=None, origin=None):
    vertices, _ = project(mesh, direction)
    lo, hi = vertices[:, :2].min(axis=0), vertices[:, :2].max(axis=0)
    scale = scale or min((np.array(size) - 38) / (hi - lo))
    return render(mesh, direction, size, scale, (lo + hi) / 2 if origin is None else origin, ambient=.64)


def isolated_plate(parts, old, destination):
    page = Image.new('RGB', (1420, 1200), PAPER)
    draw = ImageDraw.Draw(page)
    title(draw, 'First-bhūmi roof components', 'v10.8a · matched front, side and oblique model views')
    order = [('S4-4', 'Principal kūṭa'), ('N4-2', 'Embedded nandī')]
    for j, (name, label) in enumerate(order):
        row = build_plan()['rows']
        a = np.radians(next(r['angle_deg'] for r in row if r['id'] == name))
        n = np.array([np.cos(a), np.sin(a), 0])
        u = np.array([-n[1], n[0], 0])
        y = 140 + j * 365
        draw.text((52, y), label, font=font(23, serif=True), fill=INK)
        for i, (which, mesh, direction) in enumerate([
            ('Released front', old[name], n), ('Study front', parts[name], n),
            ('Study side', parts[name], u), ('Study oblique', parts[name], n + .65*u + [0, 0, .28]),
        ]):
            size = (318, 305)
            x = 52 + 332*i
            page.paste(fit(mesh, direction, size, 70.), (x, y+39))
            draw.rectangle((x, y+39, x+size[0]-1, y+39+size[1]-1), outline=LINE)
            draw.text((x+11, y+50), which, font=font(16), fill=MUTED)
    draw.text((52, 882), 'Canopy and varaṇḍikā · normalized height and metre offset', font=font(22, serif=True), fill=INK)
    for array, color, label in [(CP, '#8daaa3', 'Released'), (np.column_stack(canopy_controls()), '#9b6239', 'Study profile')]:
        points = [(72+260*x/.48, 1126-205*z) for z, x in array]
        draw.line(points, fill=color, width=3)
        for x, y in points:
            draw.ellipse((x-2, y-2, x+2, y+2), fill=color)
        draw.text((372, 973 if label=='Released' else 1008), label, font=font(17), fill=color)
    page.paste(fit(isolated_cornice(), (1, 1, .33), (594, 250)), (748, 908))
    draw.text((763, 922), 'Moulding section extruded across a 2.6 m sample', font=font(17), fill=MUTED)
    page.save(destination, optimize=True)


def quadrant_plate(base, trial, destination):
    page = Image.new('RGB', (1490, 970), PAPER)
    draw = ImageDraw.Draw(page)
    title(draw, 'East–south first-bhūmi quadrant', 'H1 comparison · retained jaṅghā, cardinal features and second-bhūmi context')
    for j, (view, label) in enumerate([((1, -1, .46), 'Oblique'), ((0, -1, .025), 'South elevation')]):
        projections = np.concatenate([project(mesh, view)[0][:, :2] for mesh in (base, trial)])
        lo, hi = projections.min(axis=0), projections.max(axis=0)
        for i, (name, mesh) in enumerate([('v10.6e released', base), ('v10.8a trial', trial)]):
            x, y = 50+i*704, 130+j*388
            size = (685, 365)
            page.paste(fit(mesh, view, size, min((np.array(size)-48)/(hi-lo)), (lo+hi)/2), (x,y))
            draw.rectangle((x,y,x+size[0]-1,y+size[1]-1), outline=LINE)
            draw.text((x+12,y+11), name+' · '+label, font=font(17), fill=MUTED)
    draw.text((52, 930), 'Comparison crop from the lower wall to the second-bhūmi seat and shaft. No output is a full model.',
              font=font(16), fill=MUTED)
    page.save(destination, optimize=True)


def localized_component(mesh, angle, x):
    # Present the isolated components at equal height with their frontal axes aligned.
    pose = np.eye(4)
    angle = np.radians(angle)
    pose[:2,:2] = [[-np.sin(angle),np.cos(angle)],[np.cos(angle),np.sin(angle)]]
    mesh = mesh.copy()
    mesh.apply_transform(pose)
    mid = mesh.bounds.mean(axis=0)
    mesh.apply_translation([x-mid[0],-mid[1],-mesh.bounds[0,2]])
    return mesh


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('baseline', type=Path, help='full-detail v10.6e H1 GLB')
    parser.add_argument('output', type=Path)
    parser.add_argument('--figures', type=Path, default=ROOT/'docs/figures')
    parser.add_argument('--checks', type=Path, default=ROOT/'geometry/verification/v10.8a')
    args = parser.parse_args()
    for directory in (args.output, args.figures, args.checks):
        directory.mkdir(parents=True, exist_ok=True)
    scene = tm.load(args.baseline, force='scene', process=False)
    assert np.isclose(scene.bounds[1, 1], 82.49, atol=2e-5)
    plan = {row['id']: row for row in build_plan()['rows']}
    _, _, tower, _ = inputs()
    old = {key: placed_mesh(scene, key) for key in ('cornice', *STUDY_ROOFS)}
    core = placed_mesh(scene, 'tier_backing')
    wall = placed_mesh(scene, 'access_wall_shell_openings')
    trial_parts = {'cornice': {'body': canopy(old['cornice'])}}
    for name in STUDY_ROOFS:
        trial_parts[name], _ = roof_profile(plan[name], tower, True)
    individual = {name: tm.util.concatenate(list(parts.values())) for name, parts in trial_parts.items()}
    context = {name: placed_mesh(scene, name) for names in GROUPS.values() for name in names}
    context['tier_backing'] = core
    jamb_tops = []
    for node in scene.graph.nodes_geometry:
        if node.startswith('jangha_v10_6e_S4-'):
            matrix,key = scene.graph[node]
            jamb_tops.append(tm.transform_points(scene.geometry[key].bounding_box.vertices, Ti@matrix)[:,2].max())
    assert jamb_tops and max(jamb_tops) < CANOPY_BOTTOM
    seats = seating(old, trial_parts, wall, context)
    schedule = np.unique(np.round(np.r_[CANOPY_BOTTOM+H*np.linspace(.003, .998, 52),
                                       FIRST_BOTTOM+H*np.linspace(.003, .998, 69),
                                       (CANOPY_BOTTOM+H*CORNICE[:,0])[1:-1]-EPS,
                                       (CANOPY_BOTTOM+H*CORNICE[:,0])[1:-1]+EPS,
                                       FIRST_BOTTOM+H*np.unique(np.r_[PRINCIPAL[1:-1,0], NANDI[1:-1,0]])-EPS,
                                       FIRST_BOTTOM+H*np.unique(np.r_[PRINCIPAL[1:-1,0], NANDI[1:-1,0]])+EPS,
                                       FIRST_TOP+EPS, 28.088, 28.16, 28.40], 7))
    rows = contact_sample(old, trial_parts, core, context, schedule)
    checks = {
        'hypothesis': 'H1', 'model_height_m': float(scene.bounds[1,1]), 'interval_m': [CANOPY_BOTTOM,FIRST_BOTTOM,FIRST_TOP],
        'module_proportions': [5,8,3,3], 'roofs': list(STUDY_ROOFS), 'sampled_elevations': len(rows),
        'minimum_peer_gap_m': min(row['min_peer_gap_m'] for row in rows if row['min_peer_gap_m'] is not None),
        'maximum_peer_overlap_m2': max(row['max_peer_overlap_m2'] for row in rows),
        'minimum_backing_overlap_m2': min(row['min_backing_overlap_m2'] for row in rows if row['min_backing_overlap_m2'] is not None),
        'retained_maxima_m2': {kind: {key: max((r['retained'][kind][key] for r in rows if kind in r['retained']), default=0.)
                                     for key in ('baseline_overlap_m2','trial_overlap_m2','trial_increase_m2','outside_baseline_contact_m2')} for kind in GROUPS},
        'ornament_contacts_max_m2': {name: np.max([r['ornament_contacts_m2'][name] for r in rows if name in r['ornament_contacts_m2']], axis=0).tolist()
                                     for name in STUDY_ROOFS},
        'lata_vertical_clearance_m': {kind: min(context[name].bounds[0,2] for name in names)-FIRST_TOP
                                     for kind,names in GROUPS.items() if kind.startswith('lata')},
        'jangha_detail_vertical_clearance_m': CANOPY_BOTTOM-max(jamb_tops),
        'seats': seats, 'closed_trial_parts': sum(len(parts) for parts in trial_parts.values()),
    }
    for parts in trial_parts.values():
        assert all(mesh.is_watertight and mesh.is_winding_consistent and mesh.volume > 0 for mesh in parts.values())
    assert checks['minimum_backing_overlap_m2'] > .05
    assert checks['maximum_peer_overlap_m2'] < AREA_TOLERANCE
    assert all(min(areas) > 1e-4 for areas in checks['ornament_contacts_max_m2'].values())
    for kind, compared in checks['retained_maxima_m2'].items():
        assert compared['outside_baseline_contact_m2'] < .002, (kind, compared)
    assert all(row['trial_overlap_m2'] > .01 for row in seats)
    assert all(row['seat_profile_difference_m2'] < .002 for row in seats[:9])
    profile_rows = []
    for component, released, proposed in [('principal', P, PRINCIPAL), ('nandi', P, NANDI)]:
        for status, controls in [('baseline',released), ('trial',proposed)]:
            profile_rows.extend({'component':component, 'profile':status, 'height_fraction':h,
                                 'width_fraction':w, 'depth_fraction':d, 'offset_m':''} for h,w,d in controls)
    for status, controls in [('baseline', CP), ('trial', np.column_stack(canopy_controls()))]:
        profile_rows.extend({'component':'chhadya' if h<=.44 else 'varandika', 'profile':status,
                             'height_fraction':h, 'width_fraction':'', 'depth_fraction':'', 'offset_m':offset}
                            for h,offset in controls)
    write_csv(args.checks/'profiles.csv',profile_rows)
    write_csv(args.checks/'sections.csv', [{**r, 'retained': json.dumps(r['retained']), 'ornament_contacts_m2': json.dumps(r['ornament_contacts_m2'])} for r in rows])
    # Review only. Crop actual retained geometry, keeping research binaries outside Git.
    visual_context = {}
    planes = [((1,0,0),0.), ((0,-1,0),0.), ((0,0,1),16.5), ((0,0,-1),-32.5)]
    for node in scene.graph.nodes_geometry:
        if node in old:
            continue
        matrix, key = scene.graph[node]
        bounds = tm.transform_points(scene.geometry[key].bounding_box.vertices, Ti @ matrix)
        if bounds[:,0].max() < 0 or bounds[:,1].min() > 0 or bounds[:,2].max() < 16.5 or bounds[:,2].min() > 32.5:
            continue
        clip = crop(context.get(node) or placed_mesh(scene, node), planes)
        if clip is not None:
            visual_context[node] = paint(clip,(167,144,120))
    base_roofs = [paint(crop(part, planes), CLAY if name == 'cornice' else NEW_NANDI if name.startswith('N') else NEW_ROOF)
                  for name,part in old.items()]
    base = tm.util.concatenate(list(visual_context.values())+base_roofs)
    view_pieces = {name: crop(part,planes) for name,part in individual.items()}
    paint(view_pieces['cornice'], CLAY)
    visual_trial = {**visual_context, **view_pieces}
    render_trial = tm.util.concatenate(list(visual_trial.values()))
    quadrant_plate(base, render_trial, args.figures/'v10.8a-first-bhumi-quadrant.png')
    isolated_plate(individual, old, args.figures/'v10.8a-first-bhumi-components.png')
    checks['exports'] = {}
    principal, nandi = 'S4-4', 'N4-2'
    isolated = {
        'principal': localized_component(individual[principal],plan[principal]['angle_deg'],-3.5),
        'nandi': localized_component(individual[nandi],plan[nandi]['angle_deg'],0.),
        'canopy-varandika-sample': localized_component(isolated_cornice(),90.,3.5),
    }
    for name,meshes in [('first-bhumi-quadrant',visual_trial), ('first-bhumi-isolated',isolated)]:
        output = tm.Scene()
        for part, mesh in meshes.items():
            output.add_geometry(mesh, node_name=part, geom_name=part, transform=T)
        target = args.output/(name+'.glb')
        output.export(target)
        check = tm.load(target, force='scene', process=False)
        assert len(check.geometry) == len(meshes) and np.allclose(check.bounds, output.bounds, atol=3e-6)
        face_count = sum(len(mesh.faces) for mesh in check.geometry.values())
        assert face_count == sum(len(mesh.faces) for mesh in meshes.values())
        checks['exports'][name] = {'component_nodes':len(meshes), 'faces':face_count,
                                   'bounds_y_up_m':check.bounds.tolist()}
    (args.checks/'quadrant.json').write_text(json.dumps(checks, indent=2)+'\n')


if __name__ == '__main__':
    main()
