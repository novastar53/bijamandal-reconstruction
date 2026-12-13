"""Extract two v10.9e moulding faces and compare isolated masonry treatments in metres."""
import argparse
from dataclasses import dataclass
from itertools import pairwise
import json
from pathlib import Path

import numpy as np
from shapely import polygons, union_all
from shapely.geometry import LineString
import trimesh as tm

from bijamandal_v10_0_access import EXTRA
from bijamandal_v9_2_base import H
from bijamandal_v9_4_first_bhumi import T
from kutastambha_v10_3 import Slice
from render_kutastambha_v10_3 import project
from study_v10_8a_first_bhumi import placed_mesh
from study_v10_9b_devakostha import mesh_sha
from study_v10_9d_entrance import ledger
from verify_v10_5b_mahanasi import stone_cut

FIT=3e-6
STONE=(179,142,111,255)
BACKING=.024
HEAD_WIDTH=.014
BED_WIDTH=.012
GROOVE=.010
BLOCK_GAP=.009
BEVEL=.005


@dataclass(frozen=True)
class Panel:
    source: str
    tangent: tuple[float,float]
    outward: tuple[float,float]
    span: tuple[float,float]
    radius: tuple[float,float]
    beds: tuple[float,...]
    joint_fractions: tuple[tuple[float,...],...]


KUMBHA_HEIGHT=EXTRA*.64
PANELS={
    'jagati':Panel('access_base_jagati',(1.,0.),(0.,-1.),(5.55,8.60),(25.00,25.61),
                   (0.,.17,.43,1.01,1.43),((.41,.77),(.24,.58),(.37,.73),(.20,.53,.83))),
    'vedibandha':Panel('access_base_kumbha',(0.,-1.),(1.,0.),(9.71,11.10),(10.74,12.15),
                       tuple(H+factor*KUMBHA_HEIGHT for factor in (0.,.10,.24,.42,.54)),
                       ((.44,),(.62,),(.34,),(.56,))),
}


def profile(mesh,panel):
    """Read the actual flat strips within the selected face throughout every height interval."""
    slice_=Slice(mesh)
    basis=np.asarray([panel.tangent,panel.outward])
    low,high=panel.beds[0],panel.beds[-1]
    datums=np.unique(np.round(mesh.vertices[:,2],7))
    levels=np.r_[low,datums[(datums>low+FIT)&(datums<high-FIT)],high]
    first,last=panel.span
    rows=[]
    for bottom,top in pairwise(levels):
        planar=slice_.segments((bottom+top)*.5) @ basis.T
        r=planar[:,:,1].mean(axis=1)
        at_radius=(np.ptp(planar[:,:,1],axis=1)<FIT) & (r>panel.radius[0]) & (r<panel.radius[1])
        groups={}
        for segment,depth in zip(planar[at_radius],r[at_radius]):
            u0,u1=sorted(segment[:,0])
            if u1>first and u0<last and u1>u0:
                groups.setdefault(round(float(depth),5),[]).append((u0,u1))
        planes=[]
        for depth,intervals in groups.items():
            end=first
            for a,b in sorted(intervals):
                if a>end+FIT:
                    break
                end=max(end,b)
            if end>=last-FIT:
                planes.append(depth)
        if not planes:
            raise ValueError(f'{panel.source} at {(bottom+top)*.5:.6f} m lacks a continuous seat across {panel.span}')
        radius=max(planes)
        if rows and rows[-1][2]==radius:
            rows[-1][1]=top
        else:
            rows.append([bottom,top,radius])
    return np.asarray(rows)


def layout(panel):
    width=panel.span[1]-panel.span[0]
    beds=np.asarray(panel.beds)-panel.beds[0]
    rows=[]
    for z0,z1,fractions in zip(beds[:-1],beds[1:],panel.joint_fractions):
        ends=np.r_[-width/2,width*(np.asarray(fractions)-.5),width/2]
        rows.append((z0,z1,ends))
    return width,beds,rows


def stations(slabs,z0,z1,features=()):
    """Keep both stone faces of each exported transition at a shared elevation."""
    station=[]
    for a,b,radius in slabs:
        start,end=max(a,z0),min(b,z1)
        if end-start<FIT:
            continue
        z=np.unique(np.r_[start,[v for v in features if start+FIT<v<end-FIT],end])
        station.extend((height,radius) for height in z)
    levels,radii=np.asarray(station).T
    # Keep a four-micrometre ramp just inside each larger source step.
    # This gives the isolated backing a manifold side at a vertical return.
    for j in np.flatnonzero(np.diff(levels)==0):
        if radii[j] < radii[j+1]:
            levels[j+1]+=.000004
        else:
            levels[j]-=.000004
    assert np.all(np.diff(levels)>0)
    return levels,radii


def solid(x,z,front,rear,color=STONE):
    """Closed front and rear grids with edge caps and clean profile breaks."""
    xx,zz=np.meshgrid(x,z)
    r=np.broadcast_to(front,xx.shape)
    behind=np.broadcast_to(rear,xx.shape)
    grid=np.arange(xx.size).reshape(xx.shape)
    a,b=grid[:-1,:-1].ravel(),grid[:-1,1:].ravel()
    c,d=grid[1:,:-1].ravel(),grid[1:,1:].ravel()
    skin=np.vstack((np.column_stack((a,b,d)),np.column_stack((a,d,c))))
    ring=np.r_[grid[0,:-1],grid[:-1,-1],grid[-1,:0:-1],grid[:0:-1,0]]
    nxt=np.roll(ring,-1)
    N=xx.size
    walls=np.vstack((np.column_stack((nxt,ring,ring+N)),np.column_stack((nxt,ring+N,nxt+N))))
    vertices=np.vstack([np.column_stack((xx.ravel(),-depth.ravel(),zz.ravel())) for depth in (r,behind)])
    m=tm.Trimesh(vertices,np.vstack((skin,skin[:,::-1]+N,walls)),process=False)
    m.merge_vertices(digits_vertex=8)
    m.update_faces(m.nondegenerate_faces(height=1e-9))
    m.remove_unreferenced_vertices()
    if m.volume<0:
        m.invert()
    assert m.is_volume and m.body_count==1
    m.visual.face_colors=color
    return m


def baseline(slabs,width):
    z,r=stations(slabs,slabs[0,0],slabs[-1,1])
    return solid([-width/2,width/2],z,r[:,None],slabs[:,2].min()-.085)


def groove_mesh(slabs,width,beds,layout_rows):
    centres=np.unique(np.concatenate([edges[1:-1] for _,_,edges in layout_rows]))
    x=np.sort(np.r_[-width/2,width/2,centres,centres-HEAD_WIDTH/2,centres+HEAD_WIDTH/2])
    internal=beds[1:-1]
    z,r=stations(slabs,beds[0],beds[-1],np.r_[internal,internal-BED_WIDTH/2,internal+BED_WIDTH/2])
    across,level=np.meshgrid(x,z)
    recess=np.zeros_like(across)
    for bottom,top,row in layout_rows:
        proximity=np.min(np.abs(across[...,None]-row[1:-1]),axis=-1)
        vertical=np.maximum(0.,1.-proximity/(HEAD_WIDTH/2))
        ends=np.minimum((level-bottom)/(BED_WIDTH/2),(top-level)/(BED_WIDTH/2)).clip(0,1)
        recess=np.maximum(recess,vertical*ends)
    horizontal=np.maximum(0.,1.-np.min(np.abs(level[...,None]-internal),axis=-1)/(BED_WIDTH/2))
    lateral_margin=(width/2-np.abs(across)).clip(0,HEAD_WIDTH)/(HEAD_WIDTH)
    recess=np.maximum(recess,horizontal*lateral_margin)
    return solid(x,z,r[:,None]-GROOVE*recess,slabs[:,2].min()-.085)


def blocks(slabs,width,beds,layout_rows):
    z,r=stations(slabs,beds[0],beds[-1])
    members={'recessed_bed':solid([-width/2,width/2],z,r[:,None]-BACKING,slabs[:,2].min()-.085)}
    for course,(bottom,top,edges) in enumerate(layout_rows):
        base=bottom+(BLOCK_GAP/2 if course else 0.)
        crown=top-(BLOCK_GAP/2 if course<len(layout_rows)-1 else 0.)
        zz,rr=stations(slabs,base,crown,[base+BEVEL,crown-BEVEL])
        for i,(start,end) in enumerate(pairwise(edges)):
            left=start+(BLOCK_GAP/2 if i else 0.)
            right=end-(BLOCK_GAP/2 if i<len(edges)-2 else 0.)
            x=np.sort(np.r_[left,right,left+BEVEL,right-BEVEL])
            xx,level=np.meshgrid(x,zz)
            sides=np.minimum(xx-left,right-xx)/BEVEL
            caps=np.minimum(level-base,crown-level)/BEVEL
            r_surface=rr[:,None]-BEVEL*np.maximum(0.,1.-np.minimum(sides,caps))
            members[f'course_{course+1}_block_{i+1}']=solid(x,zz,r_surface,rr[:,None]-BACKING)
    return members


def glb(path,parts):
    context=tm.Scene()
    for name,mesh in parts.items():
        context.add_geometry(mesh,node_name=name,geom_name=name,transform=T)
    context.export(path)
    restored=tm.load(path,force='scene',process=False)
    result={name:placed_mesh(restored,name) for name in parts}
    assert all(mesh.is_volume for mesh in result.values())
    return result


def silhouette(meshes,direction):
    outlines=[]
    for m in meshes.values():
        coords,_=project(m,direction)
        triangles=coords[m.faces]
        a,b=np.moveaxis(triangles[:,1:,:2]-triangles[:,:1,:2],1,0)
        area=np.abs(a[:,0]*b[:,1]-a[:,1]*b[:,0])
        outlines.extend(polygons(triangles[area>1e-9,:,:2]))
    return union_all(outlines,grid_size=1e-7)


def sample_faces(original,changed,slabs,layout_rows,direction_key):
    reference=Slice(next(iter(original.values())))
    candidates=[Slice(part) for part in changed.values()]
    levels=set(np.linspace(.006,slabs[-1,1]-.006,80))
    xs=set(np.linspace(layout_rows[0][2][0]+.003,layout_rows[0][2][-1]-.003,123))
    for a,b,row in layout_rows:
        levels.update((a+.003,(a+b)/2,b-.003))
        if a>0:
            levels.update((a-.0002,a+.0002))
        xs.update(row[1:-1])
    levels=np.asarray(sorted(levels))
    probes=[LineString([(x,-10),(x,10)]) for x in sorted(xs)]
    deviations=[]
    for z in levels:
        base=stone_cut(reference,z)[0]
        trial=union_all([stone_cut(s,z)[0] for s in candidates],grid_size=1e-8)
        assert not base.is_empty and not trial.is_empty,(direction_key,z)
        for line in probes:
            a,b=base.intersection(line),trial.intersection(line)
            assert not a.is_empty and not b.is_empty,(direction_key,z,line)
            delta=b.bounds[1]-a.bounds[1]
            assert -FIT<=delta<=BACKING+FIT,(direction_key,z,delta)
            deviations.append(delta)
    return {'samples':len(deviations),'maximum_recess_m':float(max(deviations)),
            'max_unintended_outward_m':max(0.,float(-min(deviations))),
            'rms_deviation_m':float(np.sqrt(np.mean(np.square(deviations))))}


def generate(source,output):
    expected=ledger('v10.9e','export-full-h1.json')['sha256']
    assert mesh_sha(source)==expected
    source_scene=tm.load(source,force='scene',process=False)
    audit={'baseline_full_h1_sha256':expected,'panels':{}}
    for key,panel in PANELS.items():
        source_profile=profile(placed_mesh(source_scene,panel.source),panel)
        slabs=source_profile.copy()
        slabs[:,:2]-=panel.beds[0]
        slabs[:,2]-=np.min(slabs[:,2])
        width,beds,rows=layout(panel)
        parts={
            'plain':{'stone':baseline(slabs,width)},
            'groove':{'stone':groove_mesh(slabs,width,beds,rows)},
            'blocks':blocks(slabs,width,beds,rows),
        }
        data={}
        for mode,meshes in parts.items():
            path=output/f'{key}-{mode}.glb'
            data[mode]={'file':path.name}
            parts[mode]=glb(path,meshes)
            data[mode].update(sha256=mesh_sha(path),bytes=path.stat().st_size,mesh_nodes=len(meshes),
                              triangles=sum(len(part.faces) for part in parts[mode].values()))
        base=parts['plain']
        shapes=[silhouette(base,view) for view in [(0.,-1.,0.),(.60,-1.,.25)]]
        for mode in ('groove','blocks'):
            evidence=data[mode]
            evidence['surface_comparison']=sample_faces(base,parts[mode],slabs,rows,key+mode)
            evidence['front_and_oblique_silhouette_change_m2']=[
                shape.symmetric_difference(silhouette(parts[mode],view)).area
                for shape,view in zip(shapes,[(0.,-1.,0.),(.60,-1.,.25)])]
            assert evidence['front_and_oblique_silhouette_change_m2'][0] < 2e-6
        data['shader']={**data['plain'],'mesh_nodes':1,'surface_comparison':{'maximum_recess_m':0.,
            'max_unintended_outward_m':0.,'rms_deviation_m':0.},'front_and_oblique_silhouette_change_m2':[0.,0.]}
        audit['panels'][key]={
            'approved_mesh_node':panel.source,'tangent_native_xy':panel.tangent,'outward_native_xy':panel.outward,
            'face_span_native_m':panel.span,'profile_native_z_and_outward_m':source_profile.tolist(),
            'bed_datums_native_m':panel.beds,'local_bed_levels_m':beds.tolist(),
            'course_block_bounds_local_m':[[z0,z1,edges.tolist()] for z0,z1,edges in rows],
            'tested_joint_dimensions_m':{'shader_head_width':HEAD_WIDTH,'shader_bed_width':BED_WIDTH,
               'V_groove_peak_depth':GROOVE,'explicit_gap':BLOCK_GAP,'explicit_chamfer':BEVEL,
               'explicit_backing_recess':BACKING},'derivatives':data,
        }
        print(key,width,'m wide',[(mode,val['triangles']) for mode,val in data.items()],flush=True)
    assert mesh_sha(source)==expected
    (output/'masonry-geometry-audit.json').write_text(json.dumps(audit,indent=2)+'\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('full_h1',type=Path)
    parser.add_argument('output',type=Path)
    args=parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    generate(args.full_h1,args.output)
