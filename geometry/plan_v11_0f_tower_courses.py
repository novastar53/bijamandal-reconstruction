"""Locate provisional beds and heads on exposed backing of the actual Bhūmija tiers."""
from dataclasses import dataclass
from itertools import pairwise
import hashlib
import json
from pathlib import Path

import numpy as np
from shapely import build_area, linestrings, make_valid, union_all
from shapely.geometry import LineString, Point, Polygon, box
from shapely.geometry.polygon import orient
import trimesh as tm

from bijamandal_v10_2_hypotheses import Elevation, FIRST_BOTTOM, FIRST_TOP, MODULE, PARAMETERS
from study_v11_0a_masonry import Slice, placed_mesh, stone_cut
from study_v11_0b_masonry import polygons
from study_v11_0d_jangha_masonry import Edge, visible_runs
from study_v11_0e_sikhara_masonry import Seam, bed, head

GUARD_M = .027
END_LAND_M = .063
MIN_BED_M = .255
MIN_HEAD_FIELD_M = .46
DIRS = ('SE','NE','NW','SW')
BACKINGS = ('tier_backing','upper_backing')


def read(path):
    return json.loads(path.read_text())


def write(path,obj):
    path.write_text(json.dumps(obj,indent=2)+'\n')


def checksum(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


@dataclass(frozen=True)
class Course:
    tier: int
    quadrant: str
    node: str
    xy: tuple
    tangent: tuple
    seam: Seam

    @property
    def t(self):
        return np.asarray(self.tangent)

    @property
    def n(self):
        x,y=self.tangent
        return np.asarray([y,-x])

    def xy_at(self,u,r=0.):
        return np.asarray(self.xy)+u*self.t+r*self.n

    def record(self):
        return {**vars(self),'seam':vars(self.seam)}

    @staticmethod
    def restore(record):
        r={**record,'seam':Seam(**record['seam'])}
        return Course(**r)


class Backing:
    def __init__(self,work,key,node,metadata):
        part=metadata['meshes'][node]
        stem=work/(key+'-'+node+'-original')
        files=[stem.with_suffix('.f32'),stem.with_suffix('.u32')]
        assert [checksum(f) for f in files]==[part['positionSHA256'],part['indexSHA256']]
        self.local=np.fromfile(files[0],dtype='<f4').reshape(-1,3)
        self.faces=np.fromfile(files[1],dtype='<u4').reshape(-1,3)
        self.offset=np.asarray(part['translation'])
        self.xyz=self.local.astype(float)+self.offset
        self.cuts=Slice(tm.Trimesh(self.xyz,self.faces,process=False))
        self.cache={}

    def section(self,z):
        z=round(z,8)
        if z not in self.cache:
            self.cache[z]=make_valid(stone_cut(self.cuts,z)[0])
        return self.cache[z]


class Surroundings:
    def __init__(self,path,expected):
        assert checksum(path)==expected
        scene=tm.load(path,force='scene',process=False)
        self.parts={}
        self.cache={}
        for name in sorted(scene.graph.nodes_geometry):
            shape=placed_mesh(scene,name)
            self.parts[name]=(shape.bounds,Slice(shape))

    def get(self,name,z):
        z=round(z,8)
        key=name,z
        if key not in self.cache:
            bounds,cut=self.parts[name]
            if bounds[0,2]+1e-7<z<bounds[1,2]-1e-7:
                area,line=stone_cut(cut,z)
                if area.is_empty and not line.is_empty:
                    segments=cut.segments(z)
                    area=build_area(union_all(linestrings(segments),grid_size=1e-7))
                region=make_valid(area).buffer(1e-6)
                if not line.is_empty:
                    region=region.union(line.buffer(1e-6))
            else:
                region=Polygon()
            self.cache[key]=region
        return self.cache[key]

    def mask(self,z,area=None,expand=0.):
        parts=[]
        for name,(b,_) in self.parts.items():
            if b[0,2]<z<b[1,2] and (area is None or area.intersects(box(*b[0,:2],*b[1,:2]))):
                item=self.get(name,z)
                if not item.is_empty:
                    parts.append(item)
        return union_all(parts).buffer(expand) if parts else Polygon()


def elevation(h):
    row=next(r for r in PARAMETERS['hypotheses'] if r['id'].endswith(h))
    model=Elevation(row['bhumis'],row['diminution'],row['vedi'])
    datums=np.r_[FIRST_BOTTOM,FIRST_TOP,FIRST_TOP+np.cumsum(np.asarray(model.tier_units)*MODULE)]
    return datums,model.height


def frame_edges(section):
    quad=box(.01,-45,45,-.01)
    for piece in polygons(section):
        external=np.asarray(orient(piece.simplify(1.8e-5,preserve_topology=True),1.).exterior.coords)
        for a,b in pairwise(external):
            size=float(np.linalg.norm(b-a))
            if size<MIN_BED_M+2*END_LAND_M or not quad.covers(LineString([a,b])):
                continue
            t=(b-a)/size
            yield Edge(a,b,t,np.asarray([-t[1],t[0]]),size,True)


def front(section,xy,n):
    """Return the face and backing interval along the physical section ray."""
    ray=LineString([xy-.55*n,xy+.36*n])
    cut=section.intersection(ray)
    parts=[cut] if cut.geom_type=='LineString' else getattr(cut,'geoms',())
    crossings=[]
    for line in parts:
        if line.geom_type=='LineString' and not line.is_empty:
            span=(np.asarray(line.coords)-xy)@n
            if span.max()-span.min()>.043 and abs(span.max())<.34:
                crossings.append((float(span.max()),float(span.min())))
    return max(crossings,default=None)


def works(stock,guard,levels,xy,n,expand=GUARD_M):
    for z in levels:
        result=front(stock.section(z),xy,n)
        if result is None:
            return False
        radius,rear=result
        start=xy+n*(radius-.008)
        stop=xy+n*(radius+.14)
        if guard(z).distance(LineString([start,stop]))<expand or radius-rear<.048:
            return False
    return True


def turned(row,i):
    t=np.linalg.matrix_power(np.array([[0,-1],[1,0]]),i)
    s=row.seam
    new=Seam(DIRS[i]+s.label[2:],s.kind,s.u0,s.u1,s.z0,s.z1)
    return Course(row.tier,DIRS[i],row.node,tuple(t@row.xy),tuple(t@row.tangent),new)


def plan(work,h):
    key='full-'+h
    meta=read(work/(key+'-input.json'))
    stock={node:Backing(work,key,node,meta) for node in BACKINGS}
    guard=Surroundings(work/(key+'-guards.glb'),meta['guardSHA256'])
    datums,height=elevation(h)
    area=box(-.08,-45,45,.08)

    masks={}
    def mask(z):
        z=round(z,8)
        if z not in masks:
            masks[z]=guard.mask(z,area=area)
        return masks[z]

    program=[]
    recorded=[]
    for number,(lo,hi) in enumerate(pairwise(datums),1):
        node=BACKINGS[int(number>1)]
        host=stock[node]
        if number==1:
            courses=(25.600,26.140)
        elif number==2:
            courses=(29.500,30.150)
        else:
            # Bands are related to the articulated shaft register. The available
            # block width and all terminations come from the actual backing.
            courses=(lo+.298*(hi-lo),lo+.425*(hi-lo))
        tier_rows=[]
        omitted={'short_or_carved_spans':0,'head_without_supported_clear_field':0}
        lower_runs=[]
        for i,z in enumerate(courses):
            center=host.section(z)
            across=[z-.0031,z,z+.0031]
            cover=union_all([mask(e) for e in across]).buffer(GUARD_M)
            for edge in frame_edges(center):
                found=False
                for start,end in visible_runs(edge,cover,center):
                    start,end=max(END_LAND_M,start),min(edge.metres-END_LAND_M,end)
                    if end-start<MIN_BED_M:
                        continue
                    if not all(works(host,mask,across,edge.xy(u),-edge.inward)
                               for u in [start,(start+end)/2,end]):
                        continue
                    label=f'SE-B{number:02d}-{len(tier_rows)+1:02d}'
                    mark=bed(label,(start,end),z)
                    row=Course(number,'SE',node,tuple(edge.a),tuple(edge.tangent),mark)
                    tier_rows.append(row)
                    if i==0:
                        lower_runs.append((edge,start,end))
                    found=True
                omitted['short_or_carved_spans']+=not found

        ha,hb=courses[0]+.025,courses[1]-.026
        levels=np.linspace(ha,hb,7).tolist()
        for edge,start,end in lower_runs:
            if end-start<MIN_HEAD_FIELD_M:
                omitted['head_without_supported_clear_field']+=1
                continue
            # Stagger relative to the exposed bounded stone, following the
            # actual ratha. A longer cut still stops before the return.
            phase=[.39,.61,.48][(number+len(tier_rows))%3]
            for fraction in (phase,.53,.34,.66):
                u=start+(end-start)*fraction
                if all(works(host,mask,levels,edge.xy(u+side),-edge.inward)
                       for side in (0.,-.004,.004)):
                    key=f'SE-H{number:02d}-{len(tier_rows)+1:02d}'
                    tier_rows.append(Course(number,'SE',node,tuple(edge.a),tuple(edge.tangent),head(key,u,(ha,hb))))
                    break
            else:
                omitted['head_without_supported_clear_field']+=1

        assert any(r.seam.kind=='bed' for r in tier_rows) and any(r.seam.kind=='head' for r in tier_rows), (h,number,omitted)
        for turn in range(4):
            program.extend(turned(row,turn) for row in tier_rows)
        recorded.append({'bhumi':number,'bounds_m':[lo,hi],'bed_elevations_m':courses,
          'bed_runs_per_quadrant':sum(s.seam.kind=='bed' for s in tier_rows),
          'head_joints_per_quadrant':sum(s.seam.kind=='head' for s in tier_rows),
          'bed_length_per_quadrant_m':sum(s.seam.u1-s.seam.u0 for s in tier_rows if s.seam.kind=='bed'),
          **omitted})
        print(h,'bhūmi',number,'SE',len(tier_rows),'joints, protected stops',omitted,flush=True)

    proof={'hypothesis':h,'tower_datums_m':datums.tolist(),'original_height_m':height,
       'course_registers':recorded,'planned_seams':[s.record() for s in program],
       'protected_fabric':['cardinal latā and rails','continuous gavākṣa jāla','mahānāsī and śālā',
         'principal and embedded carved kūṭastambhas','receiving seats','summit interface',
         'unexposed backing and unverified short or obstructed returns']}
    return proof
