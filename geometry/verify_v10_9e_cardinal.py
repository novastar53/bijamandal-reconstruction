"""Audit the twelve cardinal assemblies on full and decoded optimized v10.9e exports."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
from shapely import union_all
from shapely.geometry import LineString, box
import trimesh as tm

from study_v10_8a_first_bhumi import placed_mesh
from study_v10_9b_devakostha import CORE, air_report, contacts, mesh_sha, sections
from study_v10_9c_south_entrance import AREA_TOLERANCE, attachment, candidates
from study_v10_9d_entrance import course_bearings, ledger, verify_contacts

FACES = ('south', 'east', 'north', 'west')
HEIGHTS = (82.49, 85.76, 96.29)
PORTAL_WINDOW = np.asarray([[-2.90, -20.12, 5.30], [2.90, -16.90, 14.09]])
NICHE_WINDOW = np.asarray([[-1.79, -18.29, 16.06], [1.79, -17.45, 19.92]])
OPENING_WINDOW = np.asarray([[-1.60, -20.12, 5.40], [1.60, .005, 11.32]])
SHIFT = ((1, 0), (0, 1), (-1, 0), (0, -1))


def inverse_rotation(face):
    cos, sin = SHIFT[face]
    return np.asarray([[cos,sin,0,0],[-sin,cos,0,0],[0,0,1,0],[0,0,0,1]], dtype=float)


def local_key(name, face):
    portal = f'portal_{face}_'
    if name.startswith(portal):
        return 'portal_0_'+name.removeprefix(portal)
    if name == f'bhadra_niche_backing_{face}':
        return 'bhadra_niche_backing_3'
    for stem in ('access_facade', 'bhadra_portal_cap', 'access_stair', 'access_cheek'):
        if name == f'{stem}_{face}':
            return f'{stem}_0'
    return name


def local_context(scene, face, window, omit=()):
    inverse = inverse_rotation(face)
    corners = tm.transform_points(tm.bounds.corners(window), inverse.T)
    world = np.asarray([corners.min(axis=0),corners.max(axis=0)])
    native = candidates(scene,world,omit=omit)
    return {local_key(name,face): mesh.apply_transform(inverse) for name,mesh in native.items()}


def parts(scene, face):
    prefixes = f'portal_{face}_v10_9e_', f'bhadra_devakostha_{FACES[face]}_'
    inverse = inverse_rotation(face)
    groups = [{}, {}, {}]
    nodes = []
    for node in scene.graph.nodes_geometry:
        if node.startswith(prefixes[0]):
            suffix = node.removeprefix(prefixes[0])
            foot = suffix.startswith('jamb_')
            groups[foot]['south_'+('' if foot else 'complete_')+suffix] = placed_mesh(scene,node).apply_transform(inverse)
        elif node.startswith(prefixes[1]):
            groups[2][node.removeprefix(prefixes[1])] = placed_mesh(scene,node).apply_transform(inverse)
        else:
            continue
        nodes.append(node)
    assert [len(group) for group in groups] == [11,8,10]
    assert all(m.is_volume and m.body_count == 1 for group in groups for m in group.values())
    return (*groups, nodes)


def exact_context_digest(*groups):
    # A same-face result can only be transferred to another hypothesis when all
    # audited native vertices and triangle topology in this window are identical.
    digest = sha256()
    for meshes in groups:
        for name, mesh in sorted(meshes.items()):
            digest.update(name.encode('utf-8')+b'\0')
            for array, typ in [(mesh.vertices,'<f8'), (mesh.faces,'<i8')]:
                digest.update(np.asarray(array.shape,dtype='<i8').tobytes())
                digest.update(np.asarray(array,dtype=typ).tobytes())
    return digest.hexdigest()


def passage(stone):
    at = sections(stone)
    strip = box(-1.30,-20.12,1.30,0.)
    extent = box(*OPENING_WINDOW[0,:2],*OPENING_WINDOW[1,:2])
    axis = LineString([(0.,-20.12),(0.,0.)])
    levels = np.unique(np.r_[np.linspace(5.407,10.265,105), np.arange(10.266,10.289,.0005)])
    width, first, clear_max = [], None, 0.
    for z in levels:
        solid = union_all([at(name,z).intersection(extent) for name in stone],grid_size=1e-8)
        occupied = solid.intersection(strip).area
        if occupied > AREA_TOLERANCE:
            first = float(z)
            break
        clear_max = max(clear_max,occupied)
        width.append(min(3.2,2*axis.distance(solid)))
    assert first is not None and 10.276 < float(levels[len(width)-1]) < first < 10.279
    assert min(width) >= 2.60999, min(width)
    shell = 'access_wall_shell_openings'
    probe = box(-1.30,-15.88,1.30,-6.91)
    structural = [at(shell,z).intersection(probe).area for z in (11.3049,11.3051)]
    assert structural[0] <= AREA_TOLERANCE and abs(structural[1]-probe.area) <= AREA_TOLERANCE
    return {'first_carved_head_contact_bracket_m':[float(levels[len(width)-1]),first],
            'structural_wall_slot_top_bracket_m':[11.3049,11.3051],
            'minimum_centred_width_m':float(min(width)), 'verified_clear_strip_width_m':2.600,
            'tested_radial_extent_to_sanctum_axis_m':[0.,20.12],
            'clear_horizontal_sections':len(width),
            'maximum_occupied_area_below_head_in_test_strip_m2':clear_max}


def niche_details(items, fixed, rise):
    local_at, fixed_at = sections(items), sections(fixed)
    internal, host = contacts(items,fixed,local_at,fixed_at)
    air = air_report(items,fixed,local_at,fixed_at,*rise)
    bottom = float(items['pedestal'].bounds[0,2])
    foot = local_at('pedestal',bottom+.00003)
    support = union_all([fixed_at(name,bottom-.00003) for name in CORE],grid_size=1e-8)
    seated = foot.intersection(support)
    continuous = seated.intersection(LineString([(-1.64,-17.51),(1.64,-17.51)])).length
    assert seated.area >= .16 and continuous >= 3.279
    assert abs(air['connected_air_volume_m3']-1.357) < .008
    return {'internal_contacts':internal, 'retained_host_contacts':host,
            'pedestal_footprint_m2':foot.area, 'pedestal_bearing_m2':seated.area,
            'intentional_pedestal_overhang_m2':foot.area-seated.area, 'rear_bearing_width_m':continuous,
            # Integration repeats the full sampling schedule. The original
            # study audit retains the detailed section outlines.
            'air':{key:value for key,value in air.items() if key not in ('sections','outline_examples')}}


def interfaces(scene, face, doorway, niche):
    minimum = min(mesh.bounds[0,2] for mesh in niche.values())
    maximum = max(mesh.bounds[1,2] for mesh in niche.values())
    portal = max(mesh.bounds[1,2] for mesh in doorway.values())
    assert minimum-portal > 1.98
    compass = FACES[face]
    tower = (face+3)%4
    surrounds = ('cornice',f'mahanasi_v10_5d_{compass}',f'mahanasi_seat_{tower}',
                 f'gavaksha_jala_{compass}',f'lata_spine_{tower}')
    clearance = {name: float(placed_mesh(scene,name).bounds[0,2]-maximum) for name in surrounds}
    assert min(clearance.values()) > .119
    stair = placed_mesh(scene,f'access_stair_{face}').apply_transform(inverse_rotation(face))
    bodies = sorted(stair.split(only_watertight=True),key=lambda body:body.bounds[0,1])
    # The archived optimized stair preserves the 20 geometry bodies as well.
    assert len(bodies) == 20
    heights = [float(x.bounds[1,2]) for x in bodies]
    tops = [round(h,5) for h in heights]
    rises = np.diff(np.r_[0.,heights])
    assert abs(heights[-1]-5.14) < 2e-6
    assert np.flatnonzero(np.abs(rises)<1e-5).tolist() == [5,19]
    return {'portal_to_niche_vertical_gap_m':float(minimum-portal), 'upper_interface_vertical_gaps_m':clearance,
            'stair_body_count':len(bodies), 'stair_top_levels_m':tops,
            'flights_risers':[5,13], 'landing_tread_run_m':float(np.ptp(bodies[5].bounds[:,1])),
            'retained_structural_nodes':[f'access_stair_{face}',f'access_cheek_{face}',f'access_facade_{face}',
                                         f'bhadra_portal_cap_{face}',f'bhadra_sill_courses_{face}',
                                         'access_wall_shell_openings']}


def face_audit(job):
    output, decoded, fmt, face = job
    west_comparison = ledger('v10.9b','devakostha-audit.json')
    rise = west_comparison['air']['opening_z_m']
    direct, result = {}, []
    accepted = ledger('v10.9d','south-complete-entrance-audit.json')
    for hypothesis, height in zip(('h1','h2','h3'),HEIGHTS):
        admission = json.loads((output/f'export-{fmt}-{hypothesis}.json').read_text())
        original = output/admission['file']
        assert mesh_sha(original) == admission['sha256']
        path = original if fmt=='full' else decoded/f'decoded-v10.9e-{hypothesis}.glb'
        scene = tm.load(path,force='scene',process=False)
        assert round(float(scene.bounds[1,1]),2)==height
        assert len(scene.graph.nodes_geometry)==admission['retained_mesh_nodes']+116
        assert set(admission['removed_node_names']).isdisjoint(scene.graph.nodes_geometry)
        assert all('_figures_' not in name for name in scene.graph.nodes_geometry if name.startswith('portal_'))
        doorway, feet, niche, nodes = parts(scene,face)
        # Use the accepted insert order for the earlier contact classification.
        doorway = {name:doorway[name] for name in accepted['parts']}
        lower = local_context(scene,face,PORTAL_WINDOW,omit=nodes)
        upper = local_context(scene,face,NICHE_WINDOW,omit=nodes)
        opening = local_context(scene,face,OPENING_WINDOW)
        fingerprint = exact_context_digest(doorway,feet,niche,lower,upper,opening)
        if fingerprint not in direct:
            rules = {name:{} for name in doorway}
            for row in accepted['classified_contacts']:
                if row['contact_with'] not in doorway:
                    rules[row['insert']][row['contact_with']] = row['class']
            portal_contacts, contact_cuts = verify_contacts(doorway,feet,lower,rules)
            feet_beds = {name:f"portal_0_jamb_{name.split('_')[2]}_stone" for name in feet}
            assert len(portal_contacts)==27, len(portal_contacts)
            direct[fingerprint] = {
                'evaluated_in':hypothesis.upper(),
                'doorway_contact_cuts':contact_cuts,'doorway_classified_contacts':portal_contacts,
                'doorway_course_bearings':course_bearings(doorway,lower),
                'feet_classified_contacts':attachment(feet,feet_beds,lower),
                'passage':passage(opening),
                'devakostha':niche_details(niche,upper,rise),
            }
        group = direct[fingerprint]
        row = {'hypothesis':hypothesis.upper(),'face':FACES[face],
               'tested_glb_sha256':admission['sha256'], 'measured_model_height_m':float(scene.bounds[1,1]),
               'cardinal_part_count':len(nodes),'exact_context_sha256':fingerprint,
               'contact_and_clearance_repeated_in':group['evaluated_in'],
               **interfaces(scene,face,doorway,niche)}
        result.append(row)
        print(fmt,FACES[face],hypothesis,'contact source',group['evaluated_in'],flush=True)
    return fmt,result,direct


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path)
    parser.add_argument('decoded_web',type=Path)
    parser.add_argument('--format',choices=('full','web'))
    parser.add_argument('--workers',type=int,default=4)
    args=parser.parse_args()
    formats=(args.format,) if args.format else ('full','web')
    jobs=[(args.output,args.decoded_web,fmt,face) for fmt in formats for face in range(4)]
    records={fmt:{'placements':[],'audited_contexts':{}} for fmt in formats}
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        for fmt,positions,details in pool.map(face_audit,jobs):
            records[fmt]['placements'].extend(positions)
            records[fmt]['audited_contexts'].update(details)
    for fmt,report in records.items():
        assert len(report['placements']) == 12
        (args.output/f'geometry-audit-{fmt}.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':
    main()
