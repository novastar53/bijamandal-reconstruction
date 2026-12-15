"""Isolated two-bhūmi seam trial on the approved H1 tower backing."""
import argparse
from dataclasses import dataclass
import json
from pathlib import Path

import numpy as np
from shapely import constrained_delaunay_triangles, get_coordinates, get_parts, make_valid, polygonize, union_all
from shapely.geometry import LineString, Point, Polygon
import trimesh as tm

from bijamandal_v10_2_hypotheses import FIRST_BOTTOM, FIRST_TOP, MODULE
from study_v11_0a_masonry import Slice, T, mesh_sha, placed_mesh, stone_cut
from study_v11_0b_masonry import polygons

APPROVED = 'f59a693cc746cc46eeae2efcfcaf2c71d84196e6d3de57bdb4070536edc70f8f'
HALF = .003
DEPTH = .004
HEAD_FADE = .038
BED_FADE = .046
CONTACT = .000015
SECOND_TOP = FIRST_TOP+5*MODULE


@dataclass(frozen=True)
class Seam:
    label: str
    kind: str
    u0: float
    u1: float
    z0: float
    z1: float

    @property
    def lateral(self):
        return (self.u0+self.u1)/2

    @property
    def height(self):
        return (self.z0+self.z1)/2

    def lines(self):
        u0,u1,z0,z1=self.u0,self.u1,self.z0,self.z1
        if self.kind=='bed':
            f=BED_FADE
            path=[(u0,self.height),(u0+f,z0),(u1-f,z0),(u1,self.height),(u1-f,z1),(u0+f,z1)]
            breaks=[LineString([(u0,self.height),(u1,self.height)]),
                    *[LineString([(u,z0),(u,z1)]) for u in (u0+f,u1-f)]]
        else:
            f=HEAD_FADE
            path=[(self.lateral,z0),(u1,z0+f),(u1,z1-f),(self.lateral,z1),(u0,z1-f),(u0,z0+f)]
            breaks=[LineString([(self.lateral,z0),(self.lateral,z1)]),
                    *[LineString([(u0,z),(u1,z)]) for z in (z0+f,z1-f)]]
        return [Polygon(path).boundary,*breaks]

    def recess(self,u,z):
        if self.kind=='bed':
            flank=1-abs(z-self.height)/HALF
            run=np.clip(np.minimum(u-self.u0,self.u1-u)/BED_FADE,0,1)
        else:
            flank=1-abs(u-self.lateral)/HALF
            run=np.clip(np.minimum(z-self.z0,self.z1-z)/HEAD_FADE,0,1)
        return DEPTH*np.maximum(0,np.clip(flank,0,1)+run-1)


def bed(label,bounds,z):
    return Seam(label,'bed',*bounds,z-HALF,z+HALF)


def head(label,u,bounds):
    return Seam(label,'head',u-HALF,u+HALF,*bounds)


@dataclass
class Template:
    label: str
    node: str
    xy: tuple[float,float]
    seams: tuple[Seam,...]

    def __post_init__(self):
        self.t=np.array([.9009688679,-.4338837391,0.])
        self.t/=np.linalg.norm(self.t)
        self.n=np.array([self.t[1],-self.t[0],0.])
        self.center=np.array([*self.xy,0.])
        self.lower=min(j.z0 for j in self.seams)
        self.upper=max(j.z1 for j in self.seams)

    def coords(self,xyz):
        delta=xyz-self.center
        return np.stack([delta@self.t,delta[...,2],delta@self.n],axis=-1)

    def world(self,u,z,radius):
        return self.center+u*self.t+[0.,0.,z]+radius*self.n


TRIALS=(
    Template('bhumi-1','tier_backing',(3.46418,-13.44327),
             (bed('T1-B1',(-.27,.31),25.60),head('T1-H1',-.07,(25.66,26.07)),
              bed('T1-B2',(-.30,.30),26.14))),
    Template('bhumi-2','upper_backing',(3.55171,-13.24616),
             (bed('T2-B1',(-.37,.44),29.50),head('T2-H1',.09,(29.57,30.04)),
              bed('T2-B2',(-.37,.40),30.15))),
)


def restore_parts(network,base):
    polygons=get_parts(polygonize(get_parts(network)))
    built=get_parts(constrained_delaunay_triangles(polygons))
    if not len(built):
        raise ValueError('Could not re-triangulate the original face around a proposed seam')
    assert abs(sum(region.area for region in polygons)-base.area)<4e-10
    return get_coordinates(built).reshape(-1,4,2)[:,:3].copy()


def map_surface(mesh,template):
    """Split the source triangle on the seam breaks, then recess its local surface."""
    xyz=mesh.vertices
    uvw=template.coords(xyz)
    faces=mesh.faces
    tri=uvw[faces]
    lo,hi=tri.min(axis=1),tri.max(axis=1)
    runs={}
    for seam in template.seams:
        mask=(lo[:,0]<=seam.u1)&(hi[:,0]>=seam.u0)&(lo[:,1]<=seam.z1)&(hi[:,1]>=seam.z0)
        mask&=(lo[:,2]>-.27)&(hi[:,2]<.27)
        for face in np.flatnonzero(mask):
            runs.setdefault(face,[]).append(seam)

    new_xyz=[]
    pieces=[]
    keep=np.ones(len(faces),dtype=bool)
    known={tuple(xyz[j].round(8)):j for j in np.unique(faces[list(runs)])}
    for i,seams in runs.items():
        local=tri[i,:,:2]
        a,b,c=local
        basis=np.array([b-a,c-a]).T
        determinant=float(np.linalg.det(basis))
        if determinant<=1e-11:
            continue
        boundary=Polygon(local)
        lines=[piece for seam in seams for line in seam.lines()
               if not (piece:=line.intersection(boundary)).is_empty and piece.length>1e-11]
        inside=any(seam.recess(*local.mean(axis=0))>1e-12 for seam in seams)
        if not lines and not inside:
            continue
        keep[i]=False
        wire=union_all([boundary.boundary,*lines],grid_size=1e-10)
        partition=restore_parts(wire,boundary)
        aa,bb=np.diff(partition,axis=1).transpose((1,0,2))
        signed=aa[:,0]*bb[:,1]-aa[:,1]*bb[:,0]
        partition[signed<0]=partition[signed<0][:,[0,2,1]]
        inverse=np.linalg.inv(basis)
        for child in partition:
            mapped=[]
            for point in child:
                weights=(point-a)@inverse.T
                ordered=np.array([1-weights.sum(),*weights])
                original=ordered@xyz[faces[i]]
                drop=max(s.recess(*point) for s in seams)
                result=original-drop*template.n
                key=tuple(result.round(8))
                index=known.get(key)
                if index is None:
                    index=len(xyz)+len(new_xyz)
                    new_xyz.append(result)
                    known[key]=index
                mapped.append(index)
            if len(set(mapped))==3:
                pieces.append(mapped)
    assert len(new_xyz)>50
    combined=np.vstack([faces[keep],np.asarray(pieces)])
    candidate=tm.Trimesh(vertices=np.vstack([xyz,new_xyz]),faces=combined,process=False)
    candidate.visual.face_colors=mesh.visual.face_colors[0]
    assert np.array_equal(candidate.triangles[:keep.sum()],mesh.triangles[keep])
    assert np.allclose(candidate.bounds,mesh.bounds,atol=2e-6,rtol=0)
    return candidate,keep


class Probe:
    def __init__(self,mesh,template):
        points=template.coords(mesh.triangles)
        lower,upper=points.min(axis=1),points.max(axis=1)
        f=(lower[:,0]<.65)&(upper[:,0]>-.65)&(lower[:,1]<template.upper+.36)&(upper[:,1]>template.lower-.36)
        f&=(lower[:,2]>-.31)&(upper[:,2]<.31)
        trial=points[f]
        self.low,self.high=trial[:,:,:2].min(axis=1),trial[:,:,:2].max(axis=1)
        self.trial=trial

    def hit(self,u,z):
        uv=np.array([u,z])
        select=(self.low-1e-8<=uv).all(axis=1)&(self.high+1e-8>=uv).all(axis=1)
        tris=self.trial[select]
        xy=tris[:,:,:2]
        a,b,c=xy.transpose((1,0,2))
        m=b-a
        n=c-a
        det=m[:,0]*n[:,1]-m[:,1]*n[:,0]
        good=abs(det)>1e-12
        assert good.any(),(u,z)
        m,n,vec,det,tris=m[good],n[good],uv-a[good],det[good],tris[good]
        w=(vec[:,0]*n[:,1]-vec[:,1]*n[:,0])/det
        v=(m[:,0]*vec[:,1]-m[:,1]*vec[:,0])/det
        inside=(w>=-1e-6)&(v>=-1e-6)&(w+v<=1+1e-6)
        assert inside.any(),(u,z)
        return float(np.max(((1-w-v)*tris[:,0,2]+w*tris[:,1,2]+v*tris[:,2,2])[inside]))


class Guards:
    def __init__(self,source):
        self.meshes={}
        self.cache={}
        world=np.linalg.inv(T)
        for name in sorted(source.graph.nodes_geometry):
            if name in {t.node for t in TRIALS}:
                continue
            matrix,key=source.graph[name]
            exact_box=tm.transform_points(tm.bounds.corners(source.geometry[key].bounds),world@matrix)
            lo,hi=exact_box.min(axis=0),exact_box.max(axis=0)
            if hi[0]<1.4 or lo[0]>5.9 or hi[1]<-15.9 or lo[1]>-11.8 or hi[2]<24.9 or lo[2]>30.8:
                continue
            part=placed_mesh(source,name)
            self.meshes[name]=part.bounds,Slice(part)

    def at(self,z):
        key=round(z,8)
        if key not in self.cache:
            sections={}
            for name,(bounds,shape) in self.meshes.items():
                if bounds[0,2]+1e-6<z<bounds[1,2]-1e-6:
                    area,line=stone_cut(shape,z)
                    occupied=make_valid(area).buffer(.000002)
                    if not line.is_empty:
                        occupied=occupied.union(line.buffer(.000002))
                    sections[name]=occupied
            self.cache[key]=sections
        return self.cache[key]

    def clearance(self,template,u,z,radius):
        point=template.world(u,z,radius)
        ray=LineString([point[:2]-.006*template.n[:2],point[:2]+.14*template.n[:2]])
        values=[(shape.distance(ray),name) for name,shape in self.at(z).items() if not shape.is_empty]
        return min(values,default=(.14,'no classified crossing at this height'))


def checks(original,derivative,template,guards):
    stock=Probe(original,template)
    cut=Probe(derivative,template)
    profiles={}
    metrics={}
    closest=(1.,None)
    for seam in template.seams:
        fade=HEAD_FADE if seam.kind=='head' else BED_FADE
        lower,upper=(seam.z0,seam.z1) if seam.kind=='head' else (seam.u0,seam.u1)
        steps=[lower,lower+fade*.5,lower+fade,(lower+upper)/2,upper-fade,upper-fade*.5,upper]
        entries=[]
        for position in steps:
            fraction=max(0.,min((position-lower)/fade,(upper-position)/fade,1.))
            offsets=np.linspace(-HALF,HALF,7)*(fraction or 1.)
            if seam.kind=='bed':
                coords=[(position,seam.height+delta) for delta in offsets]
            else:
                coords=[(seam.lateral+delta,position) for delta in offsets]
            before,after,target=[],[],[]
            for u,z in coords:
                depth=stock.hit(u,z)
                before.append(depth)
                after.append(cut.hit(u,z))
                target.append(float(seam.recess(u,z)))
                closest=min(closest,guards.clearance(template,u,z,depth))
            observed=np.array(before)-after
            assert np.max(abs(observed-target))<.00003,(template.node,seam.label,position,observed,target)
            peak=observed[3]
            width=None
            if fraction>0:
                a,b=np.polyfit(offsets[1:3],observed[1:3],1),np.polyfit(offsets[-3:-1],observed[-3:-1],1)
                width=float(a[1]/a[0]-b[1]/b[0])
                assert abs(width-2*HALF*fraction)<.00004
            entries.append({'along_m':position,'section_offsets_mm':(offsets*1000).tolist(),
                 'measured_recess_mm':(observed*1000).tolist(),'measured_width_mm':None if width is None else width*1000,
                 'sample_positions_native_m':[template.world(u,z,d).tolist() for (u,z),d in zip(coords,before)]})
        profiles[seam.label]=entries
        u,z = seam.lateral,seam.height
        du=(stock.hit(u+.001,z)-stock.hit(u-.001,z))/.002
        dz=(stock.hit(u,z+.001)-stock.hit(u,z-.001))/.002
        width_dir=dz if seam.kind=='bed' else du
        middle=entries[len(entries)//2]
        metrics[seam.label]={
            'measured_local_face_width_mm':middle['measured_width_mm']*np.hypot(1.,width_dir),
            'measured_face_normal_depth_mm':middle['measured_recess_mm'][3]/np.sqrt(1.+du**2+dz**2),
            'local_taper_per_m':dz,
        }
    assert closest[0]>.023,(template.label,closest)
    scale=[]
    for z in np.linspace(template.lower-.08,template.upper+.08,7):
        sample=[stock.hit(u,z) for u in (-.20,0.,.20)]
        scale.append({'z_m':z,'radius_from_datum_m':sample,
            'return_deviation_from_lateral_chord_m':abs(sample[1]-(sample[0]+sample[2])/2)})
    z=template.seams[0].height
    center=template.world(0,z,stock.hit(0,z))[:2]
    outline=stone_cut(Slice(original),z)[0]
    ring=min((piece.exterior for piece in polygons(outline)),key=lambda r:r.distance(Point(center)))
    station=ring.project(Point(center))
    turns=[]
    for offset in (-1.6,-1.2,-.8,-.4,0,.4,.8,1.2,1.6):
        def at(s):
            return np.asarray(ring.interpolate((station+s)%ring.length).coords)[0]
        direction=at(offset+.018)-at(offset-.018)
        angle=float(np.degrees(np.arccos(np.clip(abs(direction @ template.t[:2])/np.linalg.norm(direction),0,1))))
        turns.append({'surface_arc_offset_m':offset,'native_xy_m':at(offset).tolist(),
                      'local_tangent_deflection_deg':angle})
    return {'sections':profiles,'joint_metrics_at_full_depth':metrics,
            'minimum_clearance_to_architecture_m':closest[0],
            'nearest_checked_component':closest[1],'retained_taper_samples':scale,
            'adjacent_ratha_return_trace':turns}


def capture_sources(scene,derivatives,root):
    full=tm.Scene()
    changed=tm.Scene()
    for template in TRIALS:
        original=placed_mesh(scene,template.node)
        full.add_geometry(original,node_name=template.node,geom_name=template.node,transform=T)
        changed.add_geometry(derivatives[template.node],node_name=template.node,geom_name=template.node,transform=T)
    full.export(root/'retained-sikhara-backing.glb')
    changed.export(root/'jointed-sikhara-backing.glb')


def bearing_overlap(scene,replacement):
    epsilon=.00016
    checks=[]
    for bottom,top,z in [
        ('cornice','tier_backing',FIRST_BOTTOM),
        ('tier_backing','upper_backing',FIRST_TOP),
        ('S4-2','kutastambha_b2_S4-2',FIRST_TOP),
        ('N4-1','kutastambha_b2_N4-1',FIRST_TOP),
    ]:
        original=[placed_mesh(scene,name) for name in (bottom,top)]
        pairs=[]
        for shells in (original,[replacement.get(n,mesh) for n,mesh in zip((bottom,top),original)]):
            a,b=(stone_cut(Slice(s),z+sign*epsilon)[0] for s,sign in zip(shells,(-1,1)))
            pairs.append(a.intersection(b))
        assert pairs[0].area>1e-5,(bottom,top)
        change=pairs[0].symmetric_difference(pairs[1]).area
        assert change<1e-8
        checks.append({'lower':bottom,'upper':top,'datum_m':z,
                       'before_m2':pairs[0].area,'after_m2':pairs[1].area,'sample_area_change_m2':change})
    return checks


def views(scene,revisions,root):
    def bounds_in_model(node):
        matrix,key=scene.graph[node]
        corners=tm.transform_points(tm.bounds.corners(scene.geometry[key].bounds),np.linalg.inv(T)@matrix)
        return np.array([corners.min(axis=0),corners.max(axis=0)])

    def export_clip(label,box,params,filtered=None):
        files={}
        for state in ['retained','jointed']:
            drawing=tm.Scene()
            for name in sorted(scene.graph.nodes_geometry):
                if filtered and name not in filtered:
                    continue
                lo,hi=bounds_in_model(name)
                if np.any(hi<box[0]) or np.any(lo>box[1]):
                    continue
                mesh=revisions.get(name) if state=='jointed' else None
                if mesh is None:
                    mesh=placed_mesh(scene,name)
                for axis,direction in enumerate(np.eye(3)):
                    mesh=mesh.slice_plane(direction*box[0,axis],direction)
                    mesh=mesh.slice_plane(direction*box[1,axis],-direction)
                if len(mesh.faces):
                    drawing.add_geometry(mesh,node_name=name,geom_name=name,transform=T)
            path=root/f'isolated-{label}-{state}.glb'
            drawing.export(path)
            files[state]=path.name
        return {'pose':params,'files':files}
    config={'southeast':{'pose':{'eye':[37.,31.,49.],'focus':[8.,27.2,5.6]},
        'files':{'retained':'context-retained.glb','jointed':'context-jointed.glb'}},
        'full':{'pose':{'eye':[120.,69.,148.],'focus':[0.,42.,0.]},
        'files':{'retained':'context-retained.glb','jointed':'context-jointed.glb'}}}
    config['band-elevation']=export_clip('bands',np.array([[0,-19,23.6],[16.,-.02,34.60]]),
        {'eye':[4.6,29.,48.],'focus':[4.6,29.,10.],'orthographic':True})
    for template in TRIALS:
        x,y=template.xy
        a,b=template.lower,template.upper
        first=template.label=='bhumi-1'
        names={template.node, 'S4-2' if first else 'kutastambha_b2_S4-2',
               'N4-1' if first else 'kutastambha_b2_N4-1'}
        params={'eye':[x-1.4,(a+b)/2+.36,-y+4.6],'focus':[x,(a+b)/2,-y]}
        config[template.label]=export_clip(template.label,
            np.array([[x-1.65,y-1.45,a-.46],[x+1.65,y+1.10,b+.46]]),params,names)
        carved=names-{template.node}
        spans=np.asarray([bounds_in_model(name) for name in carved])
        limits=np.asarray([spans[:,0].min(axis=0)-.02,spans[:,1].max(axis=0)+.02])
        mid=limits.mean(axis=0)
        focus=[mid[0],mid[2],-mid[1]]
        span=float(np.max(limits[1]-limits[0]))
        pose={'eye':(np.asarray(focus)+span*np.array([.52,.3,2.20])).tolist(),'focus':focus}
        label='carved-'+template.label
        config[label]=export_clip(label,limits,pose,carved)
    (root/'wall-review-views.json').write_text(json.dumps({'views':config},indent=2)+'\n')


def keep_records(scene,derivatives,source,root,guards):
    result={}
    interface={}
    for template in TRIALS:
        original=placed_mesh(scene,template.node)
        trial=derivatives[template.node]
        serial=placed_mesh(tm.load(root/'jointed-sikhara-backing.glb',force='scene',process=False),template.node)
        assert original.is_watertight and serial.is_watertight
        assert np.array_equal(serial.faces,trial.faces)
        assert np.allclose(serial.vertices,trial.vertices,atol=2e-6,rtol=0)
        run=checks(original,serial,template,guards)
        zlo,zhi=original.bounds[:,2]
        samples=[zlo+.00025,zhi-.00025]
        if template.node=='upper_backing':
            samples.extend([SECOND_TOP-.00025,SECOND_TOP+.00025])
        old,altered=Slice(original),Slice(serial)
        checks_at=[]
        for z in samples:
            a,b=(stone_cut(part,z)[0] for part in (old,altered))
            assert a.area>120
            delta=max(a.difference(b.buffer(CONTACT)).area,b.difference(a.buffer(CONTACT)).area)
            assert delta<1e-8,(z,delta)
            checks_at.append({'z_m':z,'original_area_m2':a.area,'trial_area_m2':b.area,'difference_outside_15um_m2':delta})
        interface[template.node]=checks_at
        result[template.label]={
            'node':template.node,'nominal_head_fade_m':HEAD_FADE,'nominal_bed_fade_m':BED_FADE,
            'seams':[vars(s) for s in template.seams],'original_triangles':len(original.faces),
            'trial_triangles':len(serial.faces),'source_mesh_watertight':original.is_watertight,
            'trial_mesh_watertight':serial.is_watertight,'retained_bounds_m':original.bounds.tolist(),**run}
    record={'source_h1_full_sha256':mesh_sha(source),
        'exported_backing':{name:mesh_sha(root/name) for name in ['retained-sikhara-backing.glb','jointed-sikhara-backing.glb']},
        'sampled_receiving_and_top_interfaces':interface,'sampled_bearing_overlaps':bearing_overlap(scene,derivatives),'tested_guard_templates':sorted(guards.meshes),
        'tier_datums_m':[FIRST_BOTTOM,FIRST_TOP,SECOND_TOP],'trials':result}
    (root/'sikhara-study.json').write_text(json.dumps(record,indent=2)+'\n')


def layout(source,output):
    output.mkdir(parents=True,exist_ok=True)
    assert mesh_sha(source)==APPROVED
    scene=tm.load(source,force='scene',process=False)
    guards=Guards(scene)
    revisions={}
    for template in TRIALS:
        source_mesh=placed_mesh(scene,template.node)
        revised,keep=map_surface(source_mesh,template)
        revisions[template.node]=revised
        print(template.label,int(keep.sum()),'original triangles preserved',len(revised.faces),'total',flush=True)
    capture_sources(scene,revisions,output)
    keep_records(scene,revisions,source,output,guards)
    views(scene,revisions,output)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('approved_h1_full',type=Path)
    p.add_argument('output',type=Path)
    a=p.parse_args()
    layout(a.approved_h1_full,a.output)
