"""A checksum-pinned southeast jaṅghā masonry study in native metres."""
import argparse
from dataclasses import dataclass
from itertools import pairwise
import json
from pathlib import Path
import re

import numpy as np
from shapely import constrained_delaunay_triangles, get_coordinates, get_parts, hausdorff_distance, polygonize, union_all
from shapely.geometry import LineString, Point, Polygon, box
from shapely.geometry.polygon import orient
import trimesh as tm

from study_v11_0a_masonry import FIT, T, Slice, mesh_sha, placed_mesh, stone_cut
from study_v11_0b_masonry import polygons

WALL = 'access_wall_shell_openings'
HALF = .003
DEPTH = .004
FADE = .038
TOL = .000015
MIN_SAMPLED_BACKING = 10 * DEPTH
PROTECTION = .024
APPROACH_GUARD = 2.85
PLAIN_CORNER_RESERVE = .12
BEDS = (
    ('pedestal-bed',11.575),
    ('sill-field-bed',12.115),
    ('upper-ornament-bed',15.84),
    ('upper-shaft-bed',17.08),
    ('capital-field-bed',18.55),
)
HEAD_COURSES = (
    ('lower-plain-course',11.590,12.100),
    ('niche-side-course',12.130,14.095),
    ('lower-upper-field-course',15.855,17.065),
    ('upper-field-course',17.095,18.535),
)
QUADRANT = box(APPROACH_GUARD,-40,40,-APPROACH_GUARD)
BAY_NODE = re.compile(r'^jangha_v10_6e_(S4-[2-6]-[12])--(.+)$')


@dataclass
class Edge:
    a: np.ndarray
    b: np.ndarray
    tangent: np.ndarray
    inward: np.ndarray
    metres: float
    eligible: bool

    def xy(self, s, setback=0.):
        return self.a + s*self.tangent + setback*self.inward


@dataclass
class Slab:
    bottom: float
    top: float
    plan: object
    zones: list


@dataclass
class Joint:
    key: str
    type: str
    role: str
    slab: int
    region: int
    face: int
    s0: float
    s1: float
    z0: float
    z1: float
    join_start: bool = False
    join_end: bool = False


def approved_record():
    p = Path(__file__).resolve().parent / 'verification/v11.0c/complete-base-exports.json'
    return next(row for row in json.loads(p.read_text()) if row['h']=='h1' and row['format']=='full')


def edges(ring, exterior):
    vertices=np.asarray(ring.coords)[:,:2]
    records=[]
    for a,b in pairwise(vertices):
        d=b-a
        size=float(np.linalg.norm(d))
        assert size>FIT
        t=d/size
        mid=(a+b)/2
        eligible = exterior and QUADRANT.buffer(FIT).covers(LineString([a,b])) and np.linalg.norm(mid)>12.1
        records.append(Edge(a,b,t,np.array([-t[1],t[0]]),size,eligible))
    return records


def read_wall(mesh):
    ordinates=np.unique(np.round(mesh.vertices[:,2],7))
    cutter=Slice(mesh)
    slabs=[]
    for bottom,top in pairwise(ordinates):
        assert top-bottom>FIT
        shape,_=stone_cut(cutter,(bottom+top)/2)
        zones=[]
        for piece in polygons(shape):
            plain=orient(piece.simplify(2.5e-6,preserve_topology=True),1.)
            assert plain.is_valid
            zones.append([edges(plain.exterior,True),*[edges(hole,False) for hole in plain.interiors]])
        slabs.append(Slab(bottom,top,shape,zones))
    return slabs


def layer_role(name):
    found=BAY_NODE.match(name)
    if found:
        part = found[2]
        if part.startswith('pediment'):
            return 'Niche pediment'
        if 'pedestal' in part:
            return 'Sculptural support'
        if part.startswith(('colonnette','niche-','recess-back')):
            return 'Niche frame and backing'
        return 'Pilaster assembly'
    if name.startswith('portal_'):
        return 'Cardinal doorway'
    if 'devakostha_' in name:
        return 'Cardinal devakoṣṭha'
    if name.startswith(('bhadra_', 'old_wall_')):
        return 'Retained moulding or wall facing'
    return 'Architectural interface'


def inventory(scene, wall):
    holders={}
    inventory=[]
    windows={}
    near=box(1.,-19.2,19.2,-1.)
    eligible_prefix=('jangha_v10_6e_S4-','bhadra_', 'portal_0_','portal_1_',
                     'old_wall_S4-', 'access_facade_0','access_facade_1',
                     'mahanasi','nadhi','cornice','lata_spine', 'tier_backing')
    for name in sorted(scene.graph.nodes_geometry):
        if not name.startswith(eligible_prefix):
            continue
        mesh=placed_mesh(scene,name)
        a,b=mesh.bounds
        if b[2] < wall.bounds[0,2]-.02 or a[2] > wall.bounds[1,2]+.02 or not near.intersects(box(*a[:2],*b[:2])):
            continue
        holders[name]=(mesh.bounds,Slice(mesh))
        part=BAY_NODE.match(name)
        role=layer_role(name)
        if part and role in ('Niche frame and backing','Sculptural support','Niche pediment'):
            windows.setdefault(part[1],[]).append(mesh.bounds)
        inventory.append({'node':name,'role':role,'native_bounds_m':mesh.bounds.tolist(),
            'assembly_id':part[1] if part else name,'stone_unit_id':name,
            'treatment':'keep the approved carved component and its established contacts'})
    guards={}
    for name,bounds in windows.items():
        data=np.asarray(bounds)
        lo,hi=data[:,0].min(axis=0),data[:,1].max(axis=0)
        guards[name]=(box(*lo[:2],*hi[:2]),float(lo[2]),float(hi[2]))
    assert len(guards)==10,sorted(guards)
    assert sum(bool(BAY_NODE.match(row['node'])) for row in inventory)==130
    return holders,guards,inventory


class Protected:
    def __init__(self, objects, recesses):
        self.objects=objects
        self.recesses=recesses
        self.cache={}

    def raw_at(self,z):
        slot=round(float(z),7)
        if slot not in self.cache:
            parts=[]
            for bounds,cutter in self.objects.values():
                if bounds[0,2]+FIT < z < bounds[1,2]-FIT:
                    part,_ = stone_cut(cutter,z)
                    if not part.is_empty:
                        parts.append(part)
            parts.extend(shape for shape,lo,hi in self.recesses.values() if lo-FIT<z<hi+FIT)
            self.cache[slot]=union_all(parts,grid_size=1e-6)
        return self.cache[slot]

    def mask(self,zs):
        return union_all([self.raw_at(z) for z in zs],grid_size=1e-6).buffer(PROTECTION)


def sections(lo,hi,objects,recesses):
    # Endpoints of short protected components supplement the regular spacing.
    values=set(np.linspace(lo,hi,max(5,int((hi-lo)/.045)+2)))
    for bounds,_ in objects.values():
        for event in bounds[:,2]:
            values.update([float(event+delta) for delta in (-.00008,.00008) if lo<event+delta<hi])
    for _,a,b in recesses.values():
        values.update(z for z in (a-.00008,a+.00008,b-.00008,b+.00008) if lo<z<hi)
    return sorted(values)


def visible_runs(edge, mask, host):
    e=edge.metres
    swept=Polygon([edge.xy(0.,-.145),edge.xy(e,-.145),edge.xy(e,.025),edge.xy(0.,.025)])
    occupied=mask.intersection(swept)
    forbidden=[]
    if not occupied.is_empty:
        for piece in polygons(occupied):
            xy = np.asarray(piece.exterior.coords)[:,:2]
            projection=(xy-edge.a)@edge.tangent
            forbidden.append((max(0.,float(projection.min())-.012),min(e,float(projection.max())+.012)))
    free=[]
    mark=0.
    for left,right in sorted(forbidden):
        if left-mark>.098:
            free.append((mark,left))
        mark=max(mark,right)
    if e-mark>.098:
        free.append((mark,e))
    # Clip the proposed runs where an inset face line leaves the source wall.
    # A 52 mm reserve allows for the 4 mm cut and the 40 mm backing check.
    for setback in (.016,.034,.052):
        inset=LineString([edge.xy(0.,setback),edge.xy(e,setback)])
        support=host.intersection(inset)
        parts=[support] if support.geom_type=='LineString' else getattr(support,'geoms',())
        backing=[]
        for part in parts:
            if not part.is_empty and part.geom_type=='LineString':
                values=(np.asarray(part.coords)-edge.a)@edge.tangent
                backing.append((max(0.,float(values.min())),min(e,float(values.max()))))
        free=[(max(a,c),min(b,d)) for a,b in free for c,d in backing if min(b,d)-max(a,c)>.098]
    return free


def role_for_face(edge):
    if min(abs(edge.a[0]),abs(edge.a[1]),abs(edge.b[0]),abs(edge.b[1]))<3.22:
        return 'cardinal return clear of jamb'
    if edge.metres<1.0:
        return 'short ratha return'
    return 'plain backing beside carved units'


def plan(slabs, protected):
    bed_joints=[]
    head_joints=[]
    for label,z in BEDS:
        k=next(i for i,r in enumerate(slabs) if r.bottom+HALF<z<r.top-HALF)
        mask=protected.mask(sections(z-HALF,z+HALF,protected.objects,protected.recesses))
        for i,[ring,*_holes] in enumerate(slabs[k].zones):
            rows=[]
            for j,face in enumerate(ring):
                if not face.eligible:
                    continue
                for a,b in visible_runs(face,mask,slabs[k].plan):
                    rows.append(Joint('', 'bed', label, k,i,j,a,b,z-HALF,z+HALF))
            starts={r.face:r for r in rows if r.s0<FIT}
            ends={r.face:r for r in rows if r.s1>ring[r.face].metres-FIT}
            for row in rows:
                edge=ring[row.face]
                left=(row.face-1)%len(ring)
                right=(row.face+1)%len(ring)
                if row.s0<FIT and left in ends and np.dot(edge.inward,ring[left].inward)>-.62:
                    row.join_start=True
                if row.s1>edge.metres-FIT and right in starts and np.dot(edge.inward,ring[right].inward)>-.62:
                    row.join_end=True
            for row in rows:
                # A bed either passes continuously onto the adjoining return,
                # or deliberately ends in the plain stone before the corner.
                if row.s0<FIT and not row.join_start:
                    row.s0+=.037
                if row.s1>ring[row.face].metres-FIT and not row.join_end:
                    row.s1-=.037
                if row.s1-row.s0>.058:
                    row.key=f'B{len(bed_joints)+1:02}'
                    bed_joints.append(row)

    prior=[]
    for label,bottom,top in HEAD_COURSES:
        k = next(i for i,r in enumerate(slabs) if r.bottom + FIT < bottom < top < r.top - FIT)
        mask=protected.mask(sections(bottom,top,protected.objects,protected.recesses))
        current=[]
        for i,[ring,*_holes] in enumerate(slabs[k].zones):
            for j,face in enumerate(ring):
                if not face.eligible:
                    continue
                for lo,hi in visible_runs(face,mask,slabs[k].plan):
                    lo=max(PLAIN_CORNER_RESERVE,lo+.028)
                    hi=min(face.metres-PLAIN_CORNER_RESERVE,hi-.028)
                    if hi-lo<.24:
                        continue
                    # Two alternate positions in the actual clear field.
                    # The phase belongs to the wall register, not a global grid.
                    phase=.41 if len(prior)%2==0 else .62
                    x=lo+phase*(hi-lo)
                    point=face.xy(x)
                    if any(np.linalg.norm(point-other)<.14 for other in prior):
                        x=lo+(1-phase)*(hi-lo)
                        point=face.xy(x)
                    if any(np.linalg.norm(point-other)<.14 for other in prior):
                        continue
                    face_role=role_for_face(face)
                    current.append(point)
                    head_joints.append(Joint(f'H{len(head_joints)+1:02}','head',label+' · '+face_role,
                                             k,i,j,x-HALF,x+HALF,bottom,top))
        prior.extend(current)
    assert bed_joints and head_joints
    return bed_joints+head_joints


def fade_length(joint):
    return min(.046,(joint.s1-joint.s0)/3)


def map_outline(joint):
    a,b,c,d=(joint.s0,joint.s1,joint.z0,joint.z1)
    if joint.type=='head':
        middle=(a+b)/2
        return [(middle,c),(b,c+FADE),(b,d-FADE),(middle,d),(a,d-FADE),(a,c+FADE)]
    fade=fade_length(joint)
    middle=(c+d)/2
    # An unjoined end reduces the depth and mouth to a single point.
    return [(a,c if joint.join_start else middle),(a+fade,c),(b-fade,c),
            (b,c if joint.join_end else middle),(b,d if joint.join_end else middle),
            (b-fade,d),(a+fade,d),(a,d if joint.join_start else middle)]


def breakpoints(edge,rows):
    stations={0.,round(edge.metres,9)}
    for joint in rows:
        stations.update(round(s,9) for s,_ in map_outline(joint))
        if joint.join_start:
            stations.add(.012)
        if joint.join_end:
            stations.add(round(edge.metres-.012,9))
    result=[]
    for station in sorted(stations|{round((j.s0+j.s1)/2,9) for j in rows if j.type=='head'}):
        if not result or station-result[-1]>FIT:
            result.append(station)
    result[-1]=round(edge.metres,9)
    return result


def mitre(edge,other):
    return (edge.inward+other.inward)/(1.+np.dot(edge.inward,other.inward))


def wall_faces(ring,face,rows,z):
    edge=ring[face]
    ss=breakpoints(edge,rows)
    horizontal=[LineString([(0.,v),(ss[-1],v)]) for v in z]
    vertical=[LineString([(u,z[0]),(u,z[-1])]) for u in ss]
    boundaries=[]
    for joint in rows:
        outline=np.round(map_outline(joint),9)
        columns=np.asarray(ss)
        nearest=np.abs(columns[:,None]-outline[None,:,0]).argmin(axis=0)
        assert np.max(abs(columns[nearest]-outline[:,0]))<FIT
        outline[:,0]=columns[nearest]
        boundaries.append(LineString(np.r_[outline,outline[:1]]))
    # A trim outline may cross a tessellation station belonging to another
    # course. Node that crossing explicitly or the lip broadens there.
    network=union_all(horizontal+vertical+boundaries,grid_size=1e-9)
    areas=get_parts(polygonize(get_parts(network)))
    faces=get_parts(constrained_delaunay_triangles(areas))
    param=get_coordinates(faces).reshape(-1,4,2)[:,:3].copy()
    a,b=np.diff(param,axis=1).transpose((1,0,2))
    reverse=a[:,0]*b[:,1]-a[:,1]*b[:,0]<0
    param[reverse]=param[reverse][:,[0,2,1]]
    s,height=param.transpose(2,0,1)
    relief=np.zeros_like(s)
    for joint in rows:
        relief=np.maximum(relief,depth_series(joint,s,height))
    inward=np.broadcast_to(edge.inward,(*s.shape,2)).copy()
    at_start=s<FIT
    at_end=s>edge.metres-FIT
    if any(j.join_start for j in rows):
        inward[at_start]=mitre(edge,ring[face-1])
    if any(j.join_end for j in rows):
        inward[at_end]=mitre(edge,ring[(face+1)%len(ring)])
    xy=edge.a+s[...,None]*edge.tangent
    xy[at_start]=edge.a
    xy[at_end]=edge.b
    xy+=relief[...,None]*inward
    cap=[edge.a,*[edge.xy(v) for v in ss[1:-1]]]
    return np.concatenate([xy,height[...,None]],axis=2),cap


def depth_series(joint,s,levels):
    if joint.type=='head':
        transverse=np.clip(1.-np.abs(s-(joint.s0+joint.s1)/2)/HALF,0.,1.)
        longitudinal=np.clip(np.minimum(levels-joint.z0,joint.z1-levels)/FADE,0.,1.)
    else:
        fade=fade_length(joint)
        start=1. if joint.join_start else (s-joint.s0)/fade
        end=1. if joint.join_end else (joint.s1-s)/fade
        transverse=np.clip(np.minimum(start,end),0.,1.)
        longitudinal=np.clip(1.-np.abs(levels-(joint.z0+joint.z1)/2)/HALF,0.,1.)
    # A tapered mouth and a tapered depth use planar flanks all the way to the tip.
    return DEPTH*np.maximum(0.,transverse+longitudinal-1.)


def make_cap(polygon, z, reverse):
    tris=[]
    for face in constrained_delaunay_triangles(polygon).geoms:
        xy=np.asarray(orient(face,1).exterior.coords)[:3,:2]
        tris.append(np.c_[xy[[0,2,1]] if reverse else xy,np.full(3,z)])
    return tris


def engrave_slab(slab, rows):
    stations=[slab.bottom,slab.top]
    for joint in rows:
        if joint.type=='head':
            stations.extend([joint.z0,joint.z0+FADE,joint.z1-FADE,joint.z1])
        else:
            stations.extend([joint.z0,(joint.z0+joint.z1)/2,joint.z1])
    z=np.unique(np.round(stations,9))
    solids=[]
    for i,rings in enumerate(slab.zones):
        walls=[]
        caps=[]
        face_joints={}
        for joint in rows:
            if joint.region==i:
                face_joints.setdefault(joint.face,[]).append(joint)
        for ring_number,ring in enumerate(rings):
            rim=[]
            for face,_edge in enumerate(ring):
                marks=face_joints.get(face,[]) if ring_number==0 else []
                triangles,stations=wall_faces(ring,face,marks,z)
                walls.extend(triangles)
                rim.extend(stations)
            caps.append(rim)
        polygon=Polygon(caps[0],holes=caps[1:])
        assert polygon.is_valid
        assert polygon.difference(slab.plan.buffer(TOL)).area<1e-9
        walls.extend(make_cap(polygon,z[0],True))
        walls.extend(make_cap(polygon,z[-1],False))
        array=np.asarray(walls)
        solid=tm.Trimesh(array.reshape(-1,3),np.arange(array.size//3).reshape(-1,3),process=False)
        solid.merge_vertices(digits_vertex=8)
        solid.update_faces(solid.nondegenerate_faces(height=1e-8))
        solid.remove_unreferenced_vertices()
        assert solid.is_volume,(slab.bottom,slab.top,solid.is_watertight,solid.is_winding_consistent,solid.volume)
        solids.append(solid)
    return solids,z


def section_stock(cutter,z):
    return stone_cut(cutter,z)[0]


def surface_measure(shape, edge, s):
    start=edge.xy(s)
    ray=LineString([edge.xy(s,-.055),edge.xy(s,.18)])
    occupied=shape.intersection(ray)
    if occupied.is_empty:
        raise ValueError(f'No supporting wall behind {start.tolist()}')
    from shapely import get_coordinates
    segments=[occupied] if occupied.geom_type=='LineString' else occupied.geoms
    for segment in segments:
        if segment.geom_type != 'LineString':
            continue
        actual=(get_coordinates(segment) - start) @ edge.inward
        # At a recessed return a ray can cross a second piece of visible
        # stone first. Measure the interval attached to this face's backing.
        if actual.min()<.025<actual.max():
            return float(actual.min()),float(actual.max())
    raise ValueError(f'No continuous bearing behind {start.tolist()}')


def fit_width(offsets, depths):
    # Fit the two straight section flanks using interior samples. The end
    # stations independently check that the fit never hides a displaced lip.
    first=np.polyfit(offsets[1:3],depths[1:3],1)
    last=np.polyfit(offsets[-3:-1],depths[-3:-1],1)
    return float(-last[1]/last[0]+first[1]/first[0])


def measure_joints(original, exported, slabs, joints, protected, *, allowed=QUADRANT, observe=None):
    offered=set()
    reference_cache={}
    exported_cache={}
    def states(level):
        z=round(float(level),8)
        if z not in reference_cache:
            reference_cache[z]=section_stock(original,z)
            exported_cache[z]=section_stock(exported,z)
        offered.add(z)
        return reference_cache[z],exported_cache[z]

    xs=np.asarray([-.003,-.002,-.001,0.,.001,.002,.003])
    report=[]
    for j in joints:
        edge=slabs[j.slab].zones[j.region][0][j.face]
        middle=(j.s0+j.s1)/2
        zmid=(j.z0+j.z1)/2
        if j.type=='head':
            stations=[
                ('start',j.z0),('fade-in',j.z0+FADE/2),('full-depth start',j.z0+FADE),
                ('lower plateau',j.z0+FADE+.18*(j.z1-j.z0-2*FADE)),
                ('mid plateau',zmid),('upper plateau',j.z1-FADE-.18*(j.z1-j.z0-2*FADE)),
                ('full-depth end',j.z1-FADE),('fade-out',j.z1-FADE/2),('end',j.z1),
            ]
            columns=[]
            for name,z in stations:
                factor=float(depth_series(j,middle,np.asarray([z]))[0]/DEPTH)
                offsets=xs*(factor if factor>0 else 1.)
                columns.append((name,offsets,factor,[(middle+x,z) for x in offsets]))
        else:
            span=j.s1-j.s0
            fade=min(.046,span/3)
            stations=[('start',j.s0),('start transition',j.s0+fade/2),
                      ('lower plateau',j.s0+fade),
                      ('mid plateau',(j.s0+j.s1)/2),
                      ('upper plateau',j.s1-fade),
                      ('end transition',j.s1-fade/2),('end',j.s1)]
            columns=[]
            for name,s in stations:
                # Check the straight face clear of a joined miter's bisector.
                s=min(edge.metres-.012,max(.012,s))
                factor=float(depth_series(j,s,np.asarray([zmid]))[0]/DEPTH)
                offsets=xs*(factor if factor>0 else 1.)
                columns.append((name,offsets,factor,[(s,zmid+x) for x in offsets]))
        measurements=[]
        for label,offsets,factor,coords in columns:
            expected=[]
            actual=[]
            remaining=[]
            for s,z in coords:
                old,new=states(z)
                front,_=surface_measure(old,edge,s)
                trial,rear=surface_measure(new,edge,s)
                actual.append(trial-front)
                remaining.append(rear-trial)
                nominal=float(depth_series(j,s,np.asarray([z]))[0])
                expected.append(nominal)
            deviation=max(np.abs(np.asarray(actual)-expected))
            # Straight faces and returns are checked away from the mitre.
            mitre=j.type=='bed' and ((label=='start' and j.join_start) or (label=='end' and j.join_end))
            assert deviation<.000040,(j.key,label,actual,expected)
            peak=float(actual[3])
            width=fit_width(offsets,actual) if peak>.0004 else None
            assert width is None or abs(width-2*HALF*factor)<.00004,(j.key,label,width)
            assert min(remaining)>MIN_SAMPLED_BACKING,(j.key,label,remaining)
            plan_xy = [edge.xy(s).tolist() for s,_ in coords]
            measurements.append({'station':label,'coordinates_native_m':[[*a,float(z)] for a,(_,z) in zip(plan_xy,coords)],
                'sample_offsets_m':offsets.tolist(),'measured_recess_m':actual,'target_recess_m':expected,
                'measured_width_m':width,'target_width_m':2*HALF*factor,'measured_peak_m':peak,'proof_of_stone_behind_recess_m':min(remaining),
                'max_point_error_m':float(deviation),'joined_mitre':bool(mitre)})
        report.append({'joint':j.key,'kind':j.type,'role':j.role,'sections':measurements})

    corners=[]
    for joint in joints:
        if not joint.join_start:
            continue
        ring=slabs[joint.slab].zones[joint.region][0]
        edge,neighbor=ring[joint.face],ring[joint.face-1]
        inward=(edge.inward+neighbor.inward)/(1.+np.dot(edge.inward,neighbor.inward))
        z=(joint.z0+joint.z1)/2
        _,new=states(z)
        expected=edge.a+DEPTH*inward
        error=new.boundary.distance(Point(expected))
        assert error < .000035,(joint.key,error)
        corners.append({'joint':joint.key,'target_native_xyz_m':[*expected,z],
                        'mitre_bisector_recess_m':float(DEPTH*np.linalg.norm(inward)),
                        'miter_boundary_error_m':error,'outward_turn':float(np.linalg.det(np.stack([neighbor.tangent,edge.tangent])))})
    lower=float(slabs[0].bottom)
    upper=float(slabs[-1].top)
    for slab in slabs:
        offered.update((float(slab.bottom+.00009),float(slab.top-.00009),(slab.bottom+slab.top)/2))
    offered.update([lower+.00018,10.5,10.88,11.20,11.30480,11.30520,11.50,
                    12.085,13.2,14.481,14.70,15.80,17.15,18.63,19.72,upper-.00018])
    # Every stored section is away from a coplanar source slab cap.
    interval_ends={float(s.bottom) for s in slabs}|{upper}
    # Add the exposed trim termini either side of their contact planes.
    offered.update(sections(lower,upper,protected.objects,protected.recesses))
    levels=sorted({round(z,8) for z in offered
                   if lower<z<upper and min(abs(z-e) for e in interval_ends)>FIT})
    outward=change_outside=contacts=maximum_deviation=0.
    maximum_deviation_z=None
    guard_categories={'niche envelopes':0.,'jamb and cardinal faces':0.}
    opening=0.
    protected_crossings=0
    from shapely.affinity import rotate
    void=box(-1.300,-21.,1.300,-6.91)
    allowed_tolerance=allowed.buffer(TOL)
    for z in levels:
        old,new=states(z)
        assert old.is_valid and new.is_valid
        out=new.difference(old.buffer(TOL)).area
        removed=old.difference(new.buffer(TOL))
        outside=removed.difference(allowed_tolerance).area
        others=protected.raw_at(z)
        contact=removed.intersection(others).area
        if not removed.is_empty:
            deviation=float(hausdorff_distance(old.boundary,new.boundary,densify=.10))
            if deviation>maximum_deviation:
                maximum_deviation=deviation
                maximum_deviation_z=z
            recess=union_all([shape for shape,lo,hi in protected.recesses.values() if lo<z<hi])
            guard_categories['niche envelopes']=max(guard_categories['niche envelopes'],removed.intersection(recess).area)
            guard_categories['jamb and cardinal faces']=max(guard_categories['jamb and cardinal faces'],outside)
        outward=max(outward,out)
        change_outside=max(change_outside,outside)
        contacts=max(contacts,contact)
        assert out<1e-8 and outside<1e-8 and contact<1e-8,(z,out,outside,contact)
        if lower < z < 11.305-FIT:
            for turn in (0,90,180,270):
                path=rotate(void,turn,origin=(0,0))
                change=removed.intersection(path).area
                opening=max(opening,change)
                assert abs(old.intersection(path).area-new.intersection(path).area)<1e-8
                assert new.intersection(path).area < 1e-8,(z,turn)
                protected_crossings+=1
        if observe is not None:
            observe(z,old,new)
    return report,{
        'section_levels':len(levels),'max_unintended_added_area_m2_beyond_tolerance':outward,
        'max_other_quadrant_or_protected_approach_loss_m2':change_outside,
        'max_loss_of_existing_wall_contact_or_cavity_envelope_m2':contacts,
        'max_passage_change_m2':opening,'independent_cardinal_passage_sections':protected_crossings,
        'max_sampled_plan_boundary_hausdorff_m':maximum_deviation,
        'max_sampled_plan_boundary_hausdorff_height_m':maximum_deviation_z,
        'classified_guard_loss_m2':guard_categories,
        'joined_corner_samples':corners,
    }


def plain_units(slabs,joints,protected):
    """Schedule the exposed stock between the provisional seams and carved assemblies."""
    entries=[]
    for course,lower,upper in HEAD_COURSES:
        index=next(i for i,slab in enumerate(slabs) if slab.bottom<lower<upper<slab.top)
        slab=slabs[index]
        mask=protected.mask(sections(lower,upper,protected.objects,protected.recesses))
        for region,rings in enumerate(slab.zones):
            for face,edge in enumerate(rings[0]):
                if not edge.eligible:
                    continue
                marks=[joint for joint in joints if joint.type=='head' and joint.z0==lower
                       and (joint.region,joint.face)==(region,face)]
                for lo,hi in visible_runs(edge,mask,slab.plan):
                    internal=sorted((joint.s0+joint.s1)/2 for joint in marks if lo<joint.s0<joint.s1<hi)
                    for left,right in pairwise([lo,*internal,hi]):
                        entries.append({'stone_unit_id':f'P{len(entries)+1:03}',
                            'register':course,'role':role_for_face(edge),
                            'clear_run_native_xy_m':[edge.xy(left).tolist(),edge.xy(right).tolist()],
                            'clear_face_length_m':right-left,'head_station_limits_m':[lower,upper],
                            'status':'provisional exposed zone in a solid wall, with no inferred block thickness'})
    return entries


def independent_fade():
    # The accepted lower jagatī source slab has only its 0 and 0.143 m
    # planes before the next level. The old 3 mm fade was evaluated there.
    old_lower=.143
    return {
        'study':'v11.0c accepted jagatī, unchanged',
        'x_native_m':6.4204,'source_slab_m':[0.,old_lower],
        'nominal_intended_fade_m':.003,
        'independent_depth_mm_at_0.08137':2.28,
        'interpolated_depth_mm_at_0.08137':4*.08137/old_lower,
        'independent_depth_mm_at_0.14613':4.00,
        'cause':'The original intended end fade was evaluated only at the slab ends. The mesh interpolates the depth over the entire first 143 mm slab.',
        'new_wall_fade_m':FADE,'new_wall_explicit_stations':
          ['commencement','full depth after fade','start of terminal fade','termination'],
    }


def generate(source,output):
    approved=approved_record()
    assert mesh_sha(source)==approved['sha256']
    scene=tm.load(source,force='scene',process=False)
    original=placed_mesh(scene,WALL)
    slabs=read_wall(original)
    blockers,windows,items=inventory(scene,original)
    protected=Protected(blockers,windows)
    rows=plan(slabs,protected)
    print('Planned',sum(r.type=='bed' for r in rows),'bed runs and',
          sum(r.type=='head' for r in rows),'head joints',flush=True)
    original_solids={}
    for layer in original.split(only_watertight=False):
        lo,hi=layer.bounds[:,2]
        k=next(i for i,s in enumerate(slabs) if abs(s.bottom-lo)<FIT and abs(s.top-hi)<FIT)
        original_solids.setdefault(k,[]).append(layer)
    edited=[]
    for i,slab in enumerate(slabs):
        marks=[j for j in rows if j.slab==i]
        solids,z=engrave_slab(slab,marks) if marks else (original_solids[i],[])
        edited.extend(solids)
    wall=tm.util.concatenate(edited)
    wall.visual.face_colors=original.visual.face_colors[0]
    replacement=tm.Scene()
    replacement.add_geometry(wall,geom_name=WALL,node_name=WALL,transform=T)
    file=output/'southeast-wall-shell.glb'
    replacement.export(file)
    reread=placed_mesh(tm.load(file,force='scene',process=False),WALL)
    assert reread.is_volume and reread.body_count==len(edited)
    assert np.allclose(original.bounds,reread.bounds,atol=TOL,rtol=0)
    source_cut,revised_cut=Slice(original),Slice(reread)
    evidence,tests=measure_joints(source_cut,revised_cut,slabs,rows,protected)

    bearings={}
    for title,name,wall_stratum,seat_stratum in [
        ('lower wall bearing','access_base_kalasa',slabs[0].bottom+.00012,slabs[0].bottom-.00012),
        ('upper receiving contact','cornice',slabs[-1].top-.00012,slabs[-1].top+.003),
    ]:
        a,b=section_stock(source_cut,wall_stratum),section_stock(revised_cut,wall_stratum)
        equal=a.symmetric_difference(b).area
        assert equal < .00035
        if name in scene.graph.nodes_geometry:
            seat=section_stock(Slice(placed_mesh(scene,name)),seat_stratum)
            if not seat.is_empty:
                before=a.intersection(seat)
                after=b.intersection(seat)
                assert before.difference(after.buffer(TOL)).area<1e-8
            else:
                raise AssertionError(f'Empty bearing section {name} at {seat_stratum} m')
            bearings[title]={'retained_node':name,'wall_height_m':wall_stratum,'seat_height_m':seat_stratum,
                'approved_area_m2':before.area,'jointed_area_m2':after.area,'section_difference_m2':equal}
        else:
            raise AssertionError(f'Missing bearing node {name}')
    assert mesh_sha(source)==approved['sha256']
    data=[]
    for joint in rows:
        edge=slabs[joint.slab].zones[joint.region][0][joint.face]
        data.append({**vars(joint),'surface_start_xy_m':edge.xy(joint.s0).tolist(),
                     'surface_end_xy_m':edge.xy(joint.s1).tolist(),'face_axis_xy':edge.tangent.tolist(),
                     'normal_xy':(-edge.inward).tolist(),
                     'edge_role':role_for_face(edge),'minimum_normal_setback_m':float(DEPTH),
                     'carved_interfaces': 'protected by sampled meshes, niche envelopes and a 24 mm guard'})
    (output/'southeast-wall-layout.json').write_text(json.dumps({
        'h1_base':'approved v11.0c study derived from frozen v10.9e',
        'source_model_sha256':approved['sha256'],'quadrant':'southeast, S4-2 through S4-6',
        'nominal_joint_width_mm':6,'nominal_full_depth_mm':4,'head_fade_m':FADE,
        'unmodified_stair_and_jamb_guard_xy_m':APPROACH_GUARD,'joints':data,
        'stone_units':items,'plain_facing_zones':plain_units(slabs,rows,protected)},indent=2)+'\n')
    (output/'southeast-wall-sections.json').write_text(json.dumps({
        'source_full_sha256':approved['sha256'],'replacement_shell_sha256':mesh_sha(file),
        'source_wall_triangles':len(original.faces),'review_shell_triangles':len(reread.faces),
        'source_slabs':len(slabs),'rebuilt_slabs':len({joint.slab for joint in rows}),
        'closed_solids':reread.body_count,'comparisons':tests,'bearing_checks':bearings,
        'joint_checks':evidence,'minimum_sampled_backing_threshold_m':MIN_SAMPLED_BACKING,
        'historical_head_fade_diagnosis':independent_fade(),
    },indent=2)+'\n')
    print('Verified',len(rows),'joints,',tests['section_levels'],'levels and',reread.body_count,'closed solids.',flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('source','output'):
        p.add_argument(name,type=Path)
    a=p.parse_args()
    a.output.mkdir(parents=True,exist_ok=True)
    generate(a.source,a.output)
