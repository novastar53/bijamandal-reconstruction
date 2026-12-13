"""Rotate the approved SE bedding and head layout around the complete base."""
import argparse
import json
from pathlib import Path

import numpy as np
import trimesh as tm
from shapely.affinity import rotate
from shapely.geometry import box
from shapely import union_all

from study_v11_0a_masonry import FIT, T, Slice, ledger, mesh_sha, placed_mesh, stone_cut
from study_v11_0b_masonry import (
    BED_FRACTIONS, GUARDS, HALF, DEPTH, TOL, audit_export, course_beds, loft, read_slabs, match_head,
)

ROTATIONS=tuple(np.asarray([[np.cos(np.pi/2*r),-np.sin(np.pi/2*r)],
                            [np.sin(np.pi/2*r), np.cos(np.pi/2*r)]]).round(14) for r in range(4))
NAMES=('jagati',*BED_FRACTIONS)
SE=box(0,-40,40,0)


def editable_perimeter(name):
    guard=GUARDS['jagati' if name=='jagati' else 'upper']
    eligible=box(guard,-40,40,-guard)
    return union_all([rotate(eligible,90*r,origin=(0,0)) for r in range(4)])


def rotate_heads(slabs, plans, name):
    margin=.40 if name=='jagati' else .27
    assignments=[[] for _ in slabs]
    for plan in plans:
        bottom,top=plan['course_m']
        active=[i for i,s in enumerate(slabs) if bottom<s.top-FIT and top>s.bottom+FIT]
        assert len(active)==plan['source_slabs']
        for quadrant,matrix in enumerate(ROTATIONS):
            point=matrix @ plan['xy_m']
            tangent=matrix @ plan['direction']
            for i in active:
                matched=match_head(slabs[i],point,tangent,margin)
                assert matched,(name,point.tolist(),quadrant,bottom)
                _,ring,edge,along=matched
                assignments[i].append((ring,edge,along,bottom,top))
    return assignments


def compare_quadrants(scene, earlier, geometry):
    verification={}
    for name,(_,slabs,samples) in geometry.items():
        node='masonry_'+name
        new=Slice(placed_mesh(scene,node))
        accepted=Slice(placed_mesh(earlier,node))
        highest=0.
        prior=0.
        number=0
        for elevations in samples:
            for z in elevations:
                shape,_=stone_cut(new,z)
                old,_=stone_cut(accepted,z)
                se=shape.intersection(SE)
                comparison=old.intersection(SE)
                prior=max(prior,se.difference(comparison.buffer(TOL)).area,
                          comparison.difference(se.buffer(TOL)).area)
                assert prior<1e-7,(name,z,prior)
                for turn in [90,180,270]:
                    same=rotate(shape,-turn,origin=(0,0)).intersection(SE)
                    highest=max(highest,se.difference(same.buffer(TOL)).area,same.difference(se.buffer(TOL)).area)
                    assert highest<1e-7,(name,z,turn,highest)
                    number+=1
        verification[name]={'max_change_from_approved_quadrant_m2_beyond_tolerance':prior,
                            'max_rotated_area_difference_m2_beyond_tolerance':highest,
                            'rotated_section_comparisons':number}
    return verification


def exact_approved_sources(source_dir):
    sc={}
    hashes={}
    for h in ('h1','h2','h3'):
        path=source_dir/('full-v10.9e-'+h+'.glb')
        expected=ledger('v10.9e','export-full-'+h+'.json')['sha256']
        assert mesh_sha(path)==expected
        model=tm.load(path,force='scene',process=False)
        hashes[h]=expected
        base={}
        for name in NAMES:
            m=placed_mesh(model,'access_base_'+name)
            base[name]=(m.vertices.copy(),m.faces.copy())
        if not sc:
            sc=base
            source=model
        else:
            for name,(v,f) in base.items():
                assert np.array_equal(v,sc[name][0]),(h,name,'positions')
                assert np.array_equal(f,sc[name][1]),(h,name,'topology')
    return source,hashes


def generate(source_dir, earlier_path, earlier_glb, output):
    approved_layout=json.loads(earlier_path.read_text())
    assert approved_layout['baselines']=='v10.9e H1'
    assert approved_layout['midface_depth_m']==DEPTH and approved_layout['joint_width_m']==2*HALF
    source,hashes=exact_approved_sources(source_dir)
    scene=tm.Scene()
    geometry={}
    for name in NAMES:
        approved=placed_mesh(source,'access_base_'+name)
        slab_rows=read_slabs(approved,name,all_faces=True)
        earlier=approved_layout['bands'][name]
        beds,_=course_beds(slab_rows,name)
        assert np.array_equal(beds[1:-1],earlier['provisional_interior_beds_m'])
        assignments=rotate_heads(slab_rows,earlier['heads'],name)
        solids,samples,corners=[],[],[]
        for slab,joints in zip(slab_rows,assignments):
            parts, stats, z=loft(slab,beds,joints)
            solids.extend(parts)
            corners.extend(stats)
            samples.append(np.unique(np.r_[(z[1:]+z[:-1])/2,z[1:-1],
                                          slab.bottom+.00007,slab.top-.00007]))
        current=tm.util.concatenate(solids)
        assert np.allclose(current.bounds,approved.bounds,rtol=0,atol=TOL)
        current.visual.face_colors=approved.visual.face_colors[0]
        scene.add_geometry(current,node_name='masonry_'+name,geom_name='masonry_'+name,transform=T)
        geometry[name]=({'original_triangles':len(approved.faces),'original_node':'access_base_'+name,
                   'slabs':len(slab_rows),'individually_closed_solids':len(solids),
                   'bed_joint_count':len(beds)-2,'joined_bed_corners':sum(n for n,_ in corners),
                   'head_joint_count':4*len(earlier['heads']),
                   'maximum_inward_mitre_m':max(d for _,d in corners)},slab_rows,samples)
        print(name,len(current.faces),'triangles',flush=True)
    path=output/'v11.0c-complete-base.glb'
    scene.export(path)
    sections,bearings=audit_export(geometry,path,perimeter=editable_perimeter)
    comparison=compare_quadrants(tm.load(path,force='scene',process=False),
                                tm.load(earlier_glb,force='scene',process=False),geometry)
    (output/'complete-base-geometry.json').write_text(json.dumps({
        'full_source_hashes':hashes,'base_sha256':mesh_sha(path),'base_bytes':path.stat().st_size,
        'layout_source_sha256':mesh_sha(earlier_path),'accepted_quadrant_glb_sha256':mesh_sha(earlier_glb),
        'rotations_native_xy':[r.tolist() for r in ROTATIONS],
        'joint_width_mm':6,'depth_mm':4,'position_tolerance_m':TOL,
        'bands':sections,'bearing_interfaces':bearings,'quadrant_checks':comparison,
    },indent=2)+'\n')
    print('Audited all four quarters and their retained approaches.',flush=True)


if __name__=='__main__':
    parse=argparse.ArgumentParser(description=__doc__)
    for arg in ('source_directory','layout','accepted_quadrant','output'):
        parse.add_argument(arg,type=Path)
    args=parse.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    generate(args.source_directory,args.layout,args.accepted_quadrant,args.output)
