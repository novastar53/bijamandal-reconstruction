"""Engrave the complete tower schedules in the approved wall files' local backing meshes."""
import argparse
from collections import defaultdict
import gzip
import json
from pathlib import Path

import numpy as np
from shapely import constrained_delaunay_triangles, get_coordinates, get_parts, make_valid, polygonize, union_all
from shapely.geometry import LineString, Polygon, box
from shapely.strtree import STRtree
import trimesh as tm

from plan_v11_0f_tower_courses import (
    BACKINGS, DIRS, Backing, Course, Surroundings, checksum, plan, read, write,
)
from study_v11_0a_masonry import Slice, stone_cut
from study_v11_0e_sikhara_masonry import BED_FADE, CONTACT, HALF, HEAD_FADE

UNIT=Polygon([(0.,0.),(1.,0.),(0.,1.)])
RADIUS=(-.55,.36)
LEDGER=Path(__file__).resolve().parent/'verification/v11.0d-complete/complete-wall-exports.json'


def uv_r(xyz,row):
    delta=xyz[...,:2]-row.xy
    return np.stack([delta@row.t,xyz[...,2],delta@row.n],axis=-1)


class IndexedSurface:
    """Restrict triangle clipping and profile rays to the relevant height and plan strip."""
    def __init__(self,xyz,faces):
        self.xyz=xyz
        self.faces=faces
        all_points=xyz[faces]
        self.lo=all_points.min(axis=1)
        self.hi=all_points.max(axis=1)
        self.max_height=float(np.max(self.hi[:,2]-self.lo[:,2]))
        self.order=np.argsort(self.lo[:,2])
        self.levels=self.lo[self.order,2]

    def choose(self,row):
        s=row.seam
        lo,hi=np.searchsorted(self.levels,[s.z0-.013-self.max_height,s.z1+.013])
        at=self.order[lo:hi]
        limits=np.asarray([row.xy_at(u,r) for u in (s.u0-.012,s.u1+.012) for r in RADIUS])
        keep=(self.hi[at,2]>=s.z0-.013)
        keep&=(self.hi[at,:2]>=limits.min(axis=0)).all(axis=1)
        keep&=(self.lo[at,:2]<=limits.max(axis=0)).all(axis=1)
        return at[keep]

    def patches(self,row,minimum_facing=.60):
        at=self.choose(row)
        local=uv_r(self.xyz[self.faces[at]],row)
        a,b,c=local.transpose(1,0,2)
        across=np.cross(b-a,c-a)
        size=np.linalg.norm(across,axis=1)
        # A nearly end-on return belongs to a different architectural face.
        facing=(size>1e-11)&(across[:,2]/np.maximum(size,1e-11)>minimum_facing)
        return at[facing],local[facing]


class Profile:
    def __init__(self,mesh,row):
        _,self.surface=mesh.patches(row,minimum_facing=.15)
        self.lo=self.surface[:,:,:2].min(axis=1)
        self.hi=self.surface[:,:,:2].max(axis=1)

    def sample(self,points):
        values=[]
        for query in np.asarray(points):
            keep=((self.lo-2e-8<=query)&(self.hi+2e-8>=query)).all(axis=1)
            t=self.surface[keep]
            a,b,c=t[:,:,:2].transpose(1,0,2)
            u=b-a
            v=c-a
            d=u[:,0]*v[:,1]-u[:,1]*v[:,0]
            good=abs(d)>1e-13
            u,v,d,t,x=u[good],v[good],d[good],t[good],query-a[good]
            s=(x[:,0]*v[:,1]-x[:,1]*v[:,0])/d
            r=(u[:,0]*x[:,1]-u[:,1]*x[:,0])/d
            inside=(s>=-1e-6)&(r>=-1e-6)&(s+r<=1+1e-6)
            if not np.any(inside):
                values.append(np.nan)
                continue
            radius=(1-s-r)*t[:,0,2]+s*t[:,1,2]+r*t[:,2,2]
            values.append(radius[inside].max())
        return np.asarray(values)


def triangle_network(triangle,rows):
    cuts=[]
    pieces=[]
    for row in rows:
        projected=uv_r(triangle,row)[:,:2]
        a,b,c=projected
        basis=np.array([b-a,c-a]).T
        inverse=np.linalg.inv(basis)
        lines=[]
        for line in row.seam.lines():
            local=(get_coordinates(line)-a)@inverse.T
            segment=LineString(local).intersection(UNIT)
            if segment.length>1e-11:
                lines.append(segment)
        if row.seam.recess(*projected.mean(axis=0))>1e-12 or lines:
            pieces.append(row)
            cuts.extend(lines)
    if not pieces:
        return None,None
    wire=union_all([UNIT.boundary,*cuts],grid_size=1e-10)
    domains=get_parts(polygonize(get_parts(wire)))
    assert abs(sum(shape.area for shape in domains)-.5)<1e-8
    polygons=get_parts(constrained_delaunay_triangles(domains))
    coords=get_coordinates(polygons).reshape(-1,4,2)[:,:3].copy()
    a,b=np.diff(coords,axis=1).transpose(1,0,2)
    reverse=a[:,0]*b[:,1]-a[:,1]*b[:,0]<0
    coords[reverse]=coords[reverse][:,[0,2,1]]
    return coords,pieces


def contact_key(weights,vertices,face,point):
    # Keys on an original edge use the existing vertex indices and the same
    # interpolated parameter in both adjacent faces. Original vertices stay in place.
    active=np.flatnonzero(weights>2e-8)
    if len(active)==1:
        return ('vertex',int(vertices[active[0]]))
    if len(active)==2:
        first,last=sorted(active,key=lambda k:vertices[k])
        return ('edge',int(vertices[first]),int(vertices[last]),round(float(weights[last]),8))
    return ('face',face,*point.round(9))


def barycentric(point):
    w=np.array([1.-point.sum(),*point])
    w[abs(w)<2e-8]=0.
    return w/w.sum()


def push(shape,native,program):
    displacement=np.zeros(3)
    for row in program:
        u,z,_=uv_r(native,row)
        value=float(row.seam.recess(u,z))
        if value>5e-9:
            assert np.linalg.norm(displacement)<5e-9,(shape,row.seam.label)
            displacement[:2]=value*row.n
    return displacement


def cancel_collapsed_pairs(patch):
    canonical=np.sort(patch,axis=1)
    _,ids,counts=np.unique(canonical,axis=0,return_inverse=True,return_counts=True)
    keep=np.ones(len(patch),dtype=bool)
    for group in np.flatnonzero(counts>1):
        indices=np.flatnonzero(ids==group)
        faces=patch[indices]
        flip=(faces[:,0]>faces[:,1]).astype(int)+(faces[:,1]>faces[:,2])+(faces[:,0]>faces[:,2])
        even=indices[flip%2==0]
        odd=indices[flip%2==1]
        pairs=min(len(even),len(odd))
        assert abs(len(even)-len(odd))<=1
        keep[even[:pairs]]=False
        keep[odd[:pairs]]=False
    return patch[keep]


def engrave(source,rows):
    indexed=IndexedSurface(source.xyz,source.faces)
    touches=defaultdict(list)
    for row in rows:
        seam=row.seam
        at,values=indexed.patches(row)
        lo,hi=values.min(axis=1),values.max(axis=1)
        relevant=(hi[:,0]>=seam.u0)&(lo[:,0]<=seam.u1)&(hi[:,1]>=seam.z0)&(lo[:,1]<=seam.z1)
        relevant&=(lo[:,2]<RADIUS[1])&(hi[:,2]>RADIUS[0])
        for i in at[relevant]:
            touches[int(i)].append(row)
    keep=np.ones(len(source.faces),dtype=bool)
    extra=[]
    children=[]
    seen={}
    for idx,stamps in sorted(touches.items()):
        face=source.faces[idx]
        native=source.xyz[face]
        coords,program=triangle_network(native,stamps)
        if coords is None:
            continue
        keep[idx]=False
        for triangle in coords:
            result=[]
            for point in triangle:
                w=barycentric(point)
                base=w@native
                key=contact_key(w,face,idx,point)
                local=w@source.local[face].astype(float)
                displacement=push(idx,base,program)
                if key[0]=='vertex' and not displacement.any():
                    j=key[1]
                else:
                    j=seen.get(key)
                    if j is None:
                        j=len(source.local)+len(extra)
                        seen[key]=j
                        extra.append(local-displacement)
                result.append(j)
            if len(set(result))==3:
                children.append(result)
    assert extra and children
    # Remove splits that coalesce at the GLB's float32 precision. Keep the
    # existing local vertex accessor intact, even when a split reuses a point.
    existing=len(source.local)
    zone=np.unique(source.faces[list(touches)])
    matching={tuple(source.local[i]):int(i) for i in zone}
    additions=[]
    remap=np.arange(existing+len(extra),dtype='<u4')
    for i,vertex in enumerate(np.asarray(extra,dtype='<f4')):
        key=tuple(vertex)
        hit=matching.get(key)
        if hit is None:
            hit=existing+len(additions)
            matching[key]=hit
            additions.append(vertex)
        remap[existing+i]=hit
    patch=remap[np.asarray(children,dtype='<u4')]
    patch=cancel_collapsed_pairs(patch[(patch!=np.roll(patch,1,axis=1)).all(axis=1)])
    new=np.vstack([source.local,np.asarray(additions,dtype='<f4')])
    faces=np.vstack([source.faces[keep],patch])
    assert np.array_equal(source.local,new[:len(source.local)])
    assert np.array_equal(source.faces[keep],faces[:keep.sum()])
    return new,faces,keep


class NeighbourIndex:
    def __init__(self,guard):
        self.guard=guard
        self.names=list(guard.parts)
        self.tree=STRtree([box(*value[0][0,:2],*value[0][1,:2]) for value in guard.parts.values()])

    def clearance(self,z,line):
        tested=[]
        for i in self.tree.query(line.buffer(.045)):
            name=self.names[i]
            occupied=self.guard.get(name,z)
            if not occupied.is_empty:
                tested.append((float(occupied.distance(line)),name))
        return min(tested,default=(.045,'beyond local 45 mm guard search'))


def sample_sections(row,source,trial,neighbours):
    before,after=Profile(source,row),Profile(trial,row)
    j=row.seam
    a,b=(j.u0,j.u1) if j.kind=='bed' else (j.z0,j.z1)
    fade=BED_FADE if j.kind=='bed' else HEAD_FADE
    tested=[]
    closest=(.045,'beyond local 45 mm guard search')
    for along in (a,a+fade*.5,a+fade,(a+b)/2,b-fade,b-fade*.5,b):
        fraction=max(0.,min((along-a)/fade,(b-along)/fade,1.))
        offs=np.linspace(-HALF,HALF,7)*(fraction if fraction>1e-4 else 1.)
        points=np.array([(along,j.height+v) if j.kind=='bed' else (j.lateral+v,along) for v in offs])
        starting=before.sample(points)
        ending=after.sample(points)
        assert np.isfinite(starting).all() and np.isfinite(ending).all(),(j.label,'missing sampled face',along,points.tolist(),starting.tolist(),ending.tolist())
        measured=starting-ending
        proposed=j.recess(points[:,0],points[:,1])
        error=float(np.max(abs(measured-proposed)))
        assert error<.000045,(j.label,along,measured.tolist(),proposed.tolist())
        for (u,z),r in zip(points[::3],starting[::3]):
            ray=LineString([row.xy_at(u,r-.008),row.xy_at(u,r+.14)])
            closest=min(closest,neighbours.clearance(z,ray))
        width=None
        if fraction>.001:
            aLine,bLine=np.polyfit(offs[1:3],measured[1:3],1),np.polyfit(offs[-3:-1],measured[-3:-1],1)
            width=float(aLine[1]/aLine[0]-bLine[1]/bLine[0])
            assert abs(width-2*HALF*fraction)<.000045,(j.label,width)
        tested.append({'along_m':along,'sample_uv_m':points.tolist(),
                       'recess_mm':(measured*1000).tolist(),'width_mm':None if width is None else width*1000,
                       'maximum_recipe_error_um':error*1e6})
    assert closest[0]>.017,(j.label,closest)
    return {'id':j.label,'quadrant':row.quadrant,'bhumi':row.tier,'kind':j.kind,
            'min_sampled_ornament_clearance_mm':closest[0]*1000,'nearby_guard':closest[1],
            'stations':tested}


def footprint(slicer,z):
    return make_valid(stone_cut(slicer,z)[0])


def difference(a,b):
    return max(a.difference(b.buffer(CONTACT)).area,b.difference(a.buffer(CONTACT)).area)


def overlap_audit(datums,sources,trials,guards):
    checks=[]
    for i,z in enumerate(datums):
        eps=.00019
        above=BACKINGS[int(i>0)]
        below=BACKINGS[int(i>1)]
        old=[]
        new=[]
        for node,sample in [(below,z-eps),(above,z+eps)]:
            if i==0 and sample<z:
                a=b=guards.get('cornice',sample)
            elif i==len(datums)-1 and sample>z:
                a=b=guards.get('crown_vedi_skandha',sample)
            else:
                a=sources[node].section(sample)
                b=footprint(trials[node],sample)
            assert a.area>1 and b.area>1,(i,sample,a.area,b.area)
            assert difference(a,b)<2e-8,(i,sample)
            old.append(a)
            new.append(b)
        bearing=old[0].intersection(old[1])
        revised=new[0].intersection(new[1])
        assert bearing.area>1 and difference(bearing,revised)<2e-8
        roof_names=[]
        if 0<i<len(datums)-1:
            prefix=f'kutastambha_b{i+1}_'
            roof_names=[name for name in guards.parts if name.startswith(prefix)]
            assert len(roof_names)==36,(prefix,len(roof_names))
        checked_seats=[]
        for name in roof_names:
            support=guards.get(name,z+eps)
            assert support.area>1e-7,(i,name,z)
            a=support.intersection(old[1])
            b=support.intersection(new[1])
            assert difference(a,b)<1e-8,(name,i)
            checked_seats.append({'name':name,'unchanged_backing_contact_area_m2':a.area})
        checks.append({'datum_m':float(z),'original_bearing_m2':bearing.area,
            'candidate_bearing_m2':revised.area,'recipients':checked_seats})
    return checks


def boundary_counter(vertices,faces):
    mesh=tm.Trimesh(vertices,faces,process=False)
    # The check welds equivalent point indices in a separate audit copy.
    # Authoring and output keep the original accessors' floats and transforms.
    mesh.merge_vertices(digits_vertex=6)
    mesh.update_faces((mesh.faces!=np.roll(mesh.faces,1,axis=1)).all(axis=1))
    _,counts=np.unique(mesh.edges_sorted,axis=0,return_counts=True)
    return {'open_edges':int((counts==1).sum()),'nonmanifold_edges':int((counts>2).sum())}


def verify_web(work,folder,key,h,record,pin,meta,donor):
    """The exact full-detail buffers carry the profile proof into the web derivative."""
    source_key='full-'+h
    metric=read(folder/('geometry-'+source_key+'.json'))
    section_data=folder/('tower-joint-sections-'+source_key+'.json.gz')
    assert checksum(section_data)==metric['section_data_sha256']
    with gzip.open(section_data,'rt') as stream:
        published=json.load(stream)
    sampled={r['id']:r for r in published['seams']}
    guards=Surroundings(work/(key+'-guards.glb'),meta['guardSHA256'])
    neighbours=NeighbourIndex(guards)
    sources={}
    trials={}
    checks=[]
    for node in BACKINGS:
        source=Backing(work,source_key,node,donor)
        sources[node]=source
        props=metric['meshes'][node]
        stem=work/(source_key+'-'+node)
        f=stem.with_name(stem.name+'-patched.f32')
        i=stem.with_name(stem.name+'-patched.u32')
        assert checksum(f)==props['authored_position_sha256']
        assert checksum(i)==props['authored_index_sha256']
        vertices=np.fromfile(f,dtype='<f4').reshape(-1,3).astype(float)+source.offset
        faces=np.fromfile(i,dtype='<u4').reshape(-1,3)
        trials[node]=Slice(tm.Trimesh(vertices,faces,process=False))
        host=IndexedSurface(source.xyz,source.faces)
        for item in record['planned_seams']:
            if item['node']!=node:
                continue
            row=Course.restore(item)
            independent=sampled[row.seam.label]
            profiles=Profile(host,row)
            points=np.array([s['sample_uv_m'][i] for s in independent['stations'] for i in (0,3,6)])
            distance=profiles.sample(points)
            assert np.isfinite(distance).all(),row.seam.label
            closest=(.045,'beyond local 45 mm guard search')
            for (u,z),r in zip(points,distance):
                ray=LineString([row.xy_at(u,r-.008),row.xy_at(u,r+.14)])
                closest=min(closest,neighbours.clearance(z,ray))
            assert closest[0]>.017,(key,row.seam.label,closest)
            checks.append({'id':row.seam.label,'closest_guard_mm_capped_at_45':closest[0]*1000,
                'nearby_guard':closest[1],'samples':len(points)})
        print(key,node,'canonical profiles and optimized guards checked',flush=True)
    bearings=overlap_audit(record['tower_datums_m'],sources,trials,guards)
    target=folder/('tower-joint-sections-'+key+'.json.gz')
    with target.open('wb') as f,gzip.GzipFile(filename='',fileobj=f,mode='wb',mtime=0) as stream:
        stream.write((json.dumps({'canonical_section_file':section_data.name,'canonical_section_sha256':checksum(section_data),
             'optimized_guard_samples':checks,'interfaces':bearings},separators=(',',':'))+'\n').encode())
    write(folder/('geometry-'+key+'.json'),{
        **metric,'source':pin['file'],'source_sha256':pin['sha256'],'backing_coordinate_source':source_key,
        'guard_nodes':len(guards.parts),
        'minimum_sampled_ornament_guard_mm_capped_at_45':min(r['closest_guard_mm_capped_at_45'] for r in checks),
        'reseated_actual_optimized_guard_ray_count':sum(r['samples'] for r in checks),
        'receiving_overlap_areas_m2':[{'datum_m':r['datum_m'],'before':r['original_bearing_m2'],
                                      'after':r['candidate_bearing_m2']} for r in bearings],
        'section_data_sha256':checksum(target)})
    print(key,'actual decoded seat checks at',len(bearings),'datums',flush=True)


def hypothesis(work,folder,key,h,record):
    pin=next(r for r in read(LEDGER)['reports'] if r['h']==h and r['format']==key.split('-')[0])
    meta=read(work/(key+'-input.json'))
    source_key='full-'+h
    donor=read(work/(source_key+'-input.json'))
    keep_legacy={name:meta['meshes'][name]['matrix']==donor['meshes'][name]['matrix'] for name in BACKINGS}
    assert all(keep_legacy.values()),keep_legacy
    if key.startswith('web'):
        verify_web(work,folder,key,h,record,pin,meta,donor)
        return
    guards=Surroundings(work/(key+'-guards.glb'),meta['guardSHA256'])
    neighbours=NeighbourIndex(guards)
    proof={}
    report=[]
    sources={}
    trials={}
    for node in BACKINGS:
        source=Backing(work,source_key,node,donor)
        sources[node]=source
        rows=[Course.restore(x) for x in record['planned_seams'] if x['node']==node]
        stem=work/(source_key+'-'+node)
        f,i=stem.with_name(stem.name+'-patched.f32'),stem.with_name(stem.name+'-patched.u32')
        vertices,faces,keep=engrave(source,rows)
        kept=int(keep.sum())
        vertices.tofile(f)
        faces.tofile(i)
        xyz=vertices.astype(float)+source.offset
        assert np.array_equal(source.xyz.min(axis=0),xyz.min(axis=0))
        assert np.array_equal(source.xyz.max(axis=0),xyz.max(axis=0))
        previous=boundary_counter(source.local,source.faces)
        revised=boundary_counter(vertices,faces)
        assert previous==revised,(key,node,previous,revised)
        before,after=IndexedSurface(source.xyz,source.faces),IndexedSurface(xyz,faces)
        for row in rows:
            report.append(sample_sections(row,before,after,neighbours))
        trials[node]=Slice(tm.Trimesh(xyz,faces,process=False))
        proof[node]={'retained_local_prefix_vertices':len(source.local),
          'unchanged_oriented_source_triangles':kept,'source_triangles':len(source.faces),
          'trial_triangles':len(faces),'before_edge_topology':previous,'after_edge_topology':revised,
          'authored_position_sha256':checksum(f),'authored_index_sha256':checksum(i)}
        print(key,node,len(rows),'reopened-profile targets',proof[node]['trial_triangles'],flush=True)
    bearings=overlap_audit(record['tower_datums_m'],sources,trials,guards)
    stats=[station for trial in report for station in trial['stations']]
    plateau=[x['width_mm'] for x in stats if x['width_mm'] is not None and x['width_mm']>5.]
    targetfiles=folder/('tower-joint-sections-'+key+'.json.gz')
    with targetfiles.open('wb') as f,gzip.GzipFile(filename='',fileobj=f,mode='wb',mtime=0) as stream:
        stream.write((json.dumps({'seams':report,'interfaces':bearings},separators=(',',':'))+'\n').encode())
    write(folder/('geometry-'+key+'.json'),{
        'source':pin['file'],'source_sha256':pin['sha256'],'backing_coordinate_source':source_key,'meshes':proof,'guard_nodes':len(guards.parts),
        'seam_count':len(report),'profile_sections':len(stats),
        'minimum_sampled_ornament_guard_mm_capped_at_45':min(r['min_sampled_ornament_clearance_mm'] for r in report),
        'measured_plateau_width_mm':[min(plateau),max(plateau)],
        'max_depth_recipe_error_um':max(r['maximum_recipe_error_um'] for r in stats),
        'tier_interface_count':len(bearings),'upper_assembly_seats_checked':sum(len(r['recipients']) for r in bearings),
        'receiving_overlap_areas_m2':[{'datum_m':r['datum_m'],'before':r['original_bearing_m2'],'after':r['candidate_bearing_m2']} for r in bearings],
        'section_data_sha256':checksum(targetfiles)})
    print(key,'retained bearings at',len(bearings),'datums',flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('study',type=Path)
    p.add_argument('hypothesis',choices=['h1','h2','h3'])
    p.add_argument('--format',choices=['full','web','both'],default='both')
    p.add_argument('--plan',action='store_true')
    a=p.parse_args()
    work=a.study/'working'
    output=a.study/('course-schedule-'+a.hypothesis+'.json')
    if a.plan or not output.exists():
        write(output,plan(work,a.hypothesis))
    if not a.plan:
        for kind in (['full','web'] if a.format=='both' else [a.format]):
            hypothesis(work,a.study,kind+'-'+a.hypothesis,a.hypothesis,read(output))
