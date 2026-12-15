"""Rotate the checksum-pinned v11.0d southeast schedule onto the retained wall."""
import argparse
from collections import Counter, defaultdict
from dataclasses import fields, replace
import gzip
import json
from pathlib import Path
import re

import numpy as np
from shapely import union_all
from shapely.affinity import rotate
from shapely.geometry import LineString, box
import trimesh as tm

from study_v11_0a_masonry import T, Slice, mesh_sha, placed_mesh
from study_v11_0d_jangha_masonry import (
    APPROACH_GUARD, DEPTH, FADE, FIT, HALF, TOL, WALL, QUADRANT, Joint, Protected,
    engrave_slab, measure_joints, read_wall, section_stock,
)

CORNERS = ('SE','NE','NW','SW')
BAY = re.compile(r'^jangha_v10_6e_(S[1-4]-[2-6]-[12])--(.+)$')
LEDGERS = Path(__file__).resolve().parent/'verification'
REGIONS = tuple(rotate(QUADRANT,90*i,origin=(0,0)) for i in range(4))
IN_SCOPE = union_all(REGIONS)


def decode_json(path):
    return json.loads(path.read_text())


def write_json(path,data):
    path.write_text(json.dumps(data,indent=2)+'\n')


def anchors():
    source = decode_json(LEDGERS/'v11.0c/complete-base-exports.json')
    pinned = decode_json(LEDGERS/'v11.0d/southeast-wall-exports.json')['reports']
    return {(r['format'],r['h']):r for r in source}, {r['format']:r for r in pinned}


def exterior_edge(slabs,joint):
    return slabs[joint.slab].zones[joint.region][0][joint.face]


def matrix(turn):
    return np.linalg.matrix_power(np.array([[0,-1],[1,0]]),turn)


def rotated_schedule(slabs,rows):
    """Reuse the approved local depths and station distances on actual wall edges."""
    result = {}
    correspondence = {}
    for turn,quadrant in enumerate(CORNERS):
        frame = matrix(turn)
        mapped = []
        errors = []
        for record in rows:
            joint = Joint(**{f.name:record[f.name] for f in fields(Joint)})
            source = exterior_edge(slabs,joint)
            ends = np.array([source.a,source.b]) @ frame.T
            if turn == 0:
                edge = source
                region,face = joint.region,joint.face
                start,stop = joint.s0,joint.s1
            else:
                options = [
                    (region,face,edge) for region,rings in enumerate(slabs[joint.slab].zones)
                    for face,edge in enumerate(rings[0])
                    if np.max(np.linalg.norm(ends-np.array([edge.a,edge.b]),axis=1))<TOL
                ]
                assert len(options)==1,(quadrant,joint.key,len(options))
                region,face,edge = options[0]
                a,b = np.array([source.xy(joint.s0),source.xy(joint.s1)]) @ frame.T
                start,stop = (a-edge.a)@edge.tangent,(b-edge.a)@edge.tangent
                if abs(start)<FIT:
                    start=0.
                if abs(stop-edge.metres)<FIT:
                    stop=edge.metres
                assert 0.<=start<stop<=edge.metres
            errors.extend(np.linalg.norm(ends-np.array([edge.a,edge.b]),axis=1))
            item = replace(joint,key=f'{quadrant}-{joint.key}',region=region,face=face,s0=start,s1=stop)
            points = [edge.xy(start),edge.xy(stop)]
            assert REGIONS[turn].buffer(TOL).covers(LineString(points))
            if item.type=='head':
                assert abs(stop-start-2*HALF)<1e-7
            mapped.append(item)
        result[quadrant]=mapped
        correspondence[quadrant]=max(errors)
    return result,correspondence


def role(name):
    bay = BAY.fullmatch(name)
    if bay:
        suffix = bay[2]
        if 'pedestal' in suffix:
            return 'pedestal'
        if suffix.startswith('pediment'):
            return 'niche pediment'
        if suffix.startswith(('colonnette','niche-','recess-back')):
            return 'niche framing'
        return 'pilaster'
    if name.startswith(('portal_','access_facade')):
        return 'cardinal entrance or jamb'
    if 'devakostha' in name:
        return 'cardinal devakoṣṭha'
    if name.startswith(('old_wall_', 'bhadra_')):
        return 'ratha facing or retained moulding'
    return 'lower or upper interface'


def inspect_guards(scene,wall,only=None):
    objects = {}
    cavities = defaultdict(list)
    inventory = {}
    lo,hi = wall.bounds[:,2]
    world = np.linalg.inv(T)
    for name in sorted(scene.graph.nodes_geometry):
        if name==WALL or (only is not None and name not in only):
            continue
        transform,key = scene.graph[name]
        geometry = scene.geometry[key]
        native_box = tm.transform_points(tm.bounds.corners(geometry.bounds),world@transform)
        heights = native_box[:,2]
        if heights.max()<lo-.02 or heights.min()>hi+.02:
            continue
        body = placed_mesh(scene,name)
        kind = role(name)
        objects[name] = body.bounds, Slice(body)
        inventory[name] = {'role':kind,'bounds_native_m':body.bounds.tolist()}
        match = BAY.fullmatch(name)
        if match:
            inventory[name]['wall_face']=match[1]
            if kind in ('niche framing','niche pediment','pedestal'):
                cavities[match[1]].append(body.bounds)
    cavity_guards = {}
    for bay,bounds in sorted(cavities.items()):
        volume = np.asarray(bounds)
        low,high = volume[:,0].min(axis=0),volume[:,1].max(axis=0)
        cavity_guards[bay]=(box(*low[:2],*high[:2]),float(low[2]),float(high[2]))
    assert len(cavity_guards)==40,(len(cavity_guards),list(cavity_guards))
    assert sum('wall_face' in r for r in inventory.values())==520
    return Protected(objects,cavity_guards),inventory


def make_wall(original,slabs,plan,path):
    sections = defaultdict(list)
    for stock in original.split(only_watertight=False):
        low,high = stock.bounds[:,2]
        index, = [i for i,s in enumerate(slabs) if abs(s.bottom-low)<FIT and abs(s.top-high)<FIT]
        sections[index].append(stock)
    marks = defaultdict(list)
    for joint in plan:
        marks[joint.slab].append(joint)
    solids=[]
    for index,slab in enumerate(slabs):
        trial = engrave_slab(slab,marks[index])[0] if marks[index] else sections[index]
        solids.extend(trial)
    wall = tm.util.concatenate(solids)
    wall.visual.face_colors=original.visual.face_colors[0]
    fixture=tm.Scene()
    fixture.add_geometry(wall,node_name=WALL,geom_name=WALL,transform=T)
    fixture.export(path)
    return len(solids)


def area_outside(a,b):
    return max(a.difference(b.buffer(TOL)).area,b.difference(a.buffer(TOL)).area)


def bearing_checks(scene,slabs,old,new):
    report=[]
    for floor,label,node,wall_shift,seat_shift in [
        (slabs[0].bottom,'lower vedībandha bearing','access_base_kalasa',.00012,-.00012),
        (slabs[-1].top,'upper receiving course','cornice',-.00012,.003),
    ]:
        seat=section_stock(Slice(placed_mesh(scene,node)),floor+seat_shift)
        before,after=(section_stock(c,floor+wall_shift).intersection(seat) for c in (old,new))
        assert seat.area>1 and before.area>1
        assert area_outside(before,after)<1e-8
        quadrants=[]
        for i,label2 in enumerate(CORNERS):
            half=rotate(box(0,-40,40,0),i*90,origin=(0,0))
            quadrants.append({'quadrant':label2,'original_m2':before.intersection(half).area,
                              'derived_m2':after.intersection(half).area})
        report.append({'interface':label,'retained_node':node,'datum_m':floor,
            'original_m2':before.area,'derived_m2':after.area,'quadrants':quadrants})
    return report


def audit(scene,source,derived,accepted,slabs,plan,native_inventory=None):
    guard,inventory=inspect_guards(scene,source,native_inventory)
    old,new,seed=Slice(source),Slice(derived),Slice(accepted)
    assert derived.is_volume and derived.body_count==accepted.body_count
    assert np.allclose(source.bounds,derived.bounds,atol=TOL,rtol=0)
    all_rows = [joint for quadrant in CORNERS for joint in plan[quadrant]]
    active_z = sorted({(r.z0,r.z1) for r in plan['SE']})
    comparison = {'SE_to_approved_m2':0.,'rotated_quadrants_m2':{q:0. for q in CORNERS[1:]},'levels':0}
    def compare(z,before,after):
        if not any(lo-TOL<=z<=hi+TOL for lo,hi in active_z):
            return
        # Compare the revised outer surfaces after rotation and also check the
        # entire cuttable SE area against the independently reviewed shell.
        lookup=after.intersection(REGIONS[0])
        reference=section_stock(seed,z).intersection(REGIONS[0])
        mismatch=area_outside(lookup,reference)
        assert mismatch<1e-8,(z,'accepted southeast',mismatch)
        comparison['SE_to_approved_m2']=max(comparison['SE_to_approved_m2'],mismatch)
        for turn,q in enumerate(CORNERS[1:],1):
            side=rotate(after.intersection(REGIONS[turn]),-90*turn,origin=(0,0))
            mismatch=area_outside(lookup,side)
            assert mismatch<1e-8,(z,q,mismatch)
            comparison['rotated_quadrants_m2'][q]=max(comparison['rotated_quadrants_m2'][q],mismatch)
        comparison['levels']+=1
    joints,result=measure_joints(old,new,slabs,all_rows,guard,allowed=IN_SCOPE,observe=compare)
    assert comparison['levels']>80
    return inventory,{'guarded_assemblies':len(guard.recesses),
        'protected_components_by_class':dict(Counter(r['role'] for r in inventory.values())),
        'wall_faces':sorted(guard.recesses),'bounds_native_m':derived.bounds.tolist(),
        'source_wall_triangles':len(source.faces),'derived_wall_triangles':len(derived.faces),
        'source_decoded_mesh_bodies':source.body_count,'wall_closed_solids':derived.body_count,'sections':result,'joint_checks':joints,
        'quadrant_continuity':comparison,
        'bearings':bearing_checks(scene,slabs,old,new)}


def report(path,data):
    with path.open('wb') as dest, gzip.GzipFile(fileobj=dest,mode='wb',filename='',mtime=0) as stream:
        stream.write((json.dumps(data,separators=(',',':'))+'\n').encode())


def summary(data):
    ranges = [r for j in data['joint_checks'] for r in j['sections']]
    plateaus = [r for r in ranges if abs(r['target_width_m']-2*HALF)<1e-8]
    corners = data['sections']['joined_corner_samples']
    sections = {k:v for k,v in data['sections'].items() if k!='joined_corner_samples'}
    keep = {k:v for k,v in data.items() if k not in ('joint_checks','sections')}
    width=[r['measured_width_m']*1000 for r in plateaus]
    depth=[r['measured_peak_m']*1000 for r in plateaus]
    return {**keep,'sections':sections,'joint_sections':len(ranges),
        'sampled_miters':len(corners),'worst_miter_error_um':max(r['miter_boundary_error_m'] for r in corners)*1e6,
        'full_joint_width_range_mm':[min(width),max(width)],
        'full_joint_depth_range_mm':[min(depth),max(depth)],
        'minimum_actual_backing_mm':min(r['proof_of_stone_behind_recess_m']*1000 for r in ranges)}


def context(archive,approved,record):
    work=tm.load(archive/record['target'],force='scene',process=False)
    source=placed_mesh(work,WALL)
    seed=placed_mesh(tm.load(approved/'southeast-wall-shell.glb',force='scene',process=False),WALL)
    slabs=read_wall(source)
    schedule=decode_json(approved/'southeast-wall-layout.json')
    assert schedule['source_model_sha256']==record['sha256']
    plan,correspondence=rotated_schedule(slabs,schedule['joints'])
    return work,source,seed,slabs,plan,correspondence


def run(args):
    archive,approved,root=args.v11_0c,args.v11_0d_se,args.output
    root.mkdir(parents=True,exist_ok=True)
    retained,reviewed=anchors()
    accepted=decode_json(approved/'southeast-wall-sections.json')
    for variant,record in reviewed.items():
        assert mesh_sha(approved/record['target'])==record['sha256']
    assert mesh_sha(approved/'southeast-wall-shell.glb')==accepted['replacement_shell_sha256']
    h1=retained['full','h1']
    assert mesh_sha(archive/h1['target'])==h1['sha256']
    scene,source,seed,slabs,plan,errors=context(archive,approved,h1)
    ordered = [r for q in CORNERS for r in plan[q]]
    target=root/'complete-wall-shell.glb'
    if args.decoded:
        decoded=decode_json(root/'complete-wall-exports.json')
        shell=placed_mesh(tm.load(target,force='scene',process=False),WALL)
        base=decode_json(root/'complete-wall-layout.json')
        for item in decoded['guard_fixtures']:
            file=root/item['file']
            assert mesh_sha(file)==item['sha256']
            fixture=tm.load(file,force='scene',process=False)
            inventory,data=audit(fixture,placed_mesh(fixture,WALL),shell,seed,slabs,plan,base['protected_nodes'])
            assert len(inventory)==len(base['protected_nodes'])
            key=item['audit_key']
            report(root/f'complete-wall-sections-{key}.json.gz',data)
            write_json(root/f'complete-wall-summary-{key}.json',summary(data))
            print('Reopened',key,len(inventory),'protected placements',data['sections']['section_levels'],'levels',flush=True)
        return
    count=make_wall(source,slabs,ordered,target)
    derivative=placed_mesh(tm.load(target,force='scene',process=False),WALL)
    assert derivative.body_count==count==source.body_count
    inventory,data=audit(scene,source,derivative,seed,slabs,plan)
    print('Verified',len(ordered),'joints at',data['sections']['section_levels'],'levels',flush=True)
    entries=[]
    for row in ordered:
        edge=exterior_edge(slabs,row)
        entries.append({**vars(row),'native_xy_m':[edge.xy(row.s0).tolist(),edge.xy(row.s1).tolist()],
                        'inward_xy':edge.inward.tolist()})
    write_json(root/'complete-wall-layout.json',{
        'approved_southeast_sha256':reviewed['full']['sha256'],'retained_wall_source_sha256':h1['sha256'],
        'complete_wall_shell_sha256':mesh_sha(target),'joint_width_m':2*HALF,'joint_depth_m':DEPTH,
        'explicit_fade_m':FADE,'source_face_alignment_error_m':errors,
        'preserved_cardinal_strip_half_width_m':APPROACH_GUARD,
        'protected_nodes':inventory,'joints':entries})
    report(root/'complete-wall-sections-full-h1.json.gz',data)
    write_json(root/'complete-wall-summary-full-h1.json',summary(data))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('v11_0c','v11_0d_se','output'):
        parser.add_argument(name,type=Path)
    parser.add_argument('--decoded',action='store_true')
    run(parser.parse_args())
