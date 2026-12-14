"""Test and constrain the v11.0c display normals independently of masonry geometry."""
import argparse
import json
import struct
from pathlib import Path

import numpy as np
from shapely import distance, multipoints, points
from shapely.geometry.polygon import orient
import trimesh as tm

from study_moulding_display_normals import normalize
from study_v11_0a_masonry import T, mesh_sha, placed_mesh
from study_v11_0b_masonry import BED_FRACTIONS,polygons,read_slabs

HEMISPHERE_MARGIN=.15
NEAR_ARCHITECTURAL_EDGE=.007
CORNER_SAMPLE_RADIUS=.015
GROOVE_MEASUREMENT_THRESHOLD=.00012
DEGENERATE_FACE_AREA_M2=5e-10


def approved():
    home=Path(__file__).resolve().parent/'verification/v11.0c/diagnosis'
    return json.loads((home/'display-jointed-normals.json').read_text())


def read_display(path):
    """Read the saved GLB normal accessor without recomputing vertex normals."""
    payload = path.read_bytes()
    magic, version, size, json_size, kind = struct.unpack_from('<4sIIII', payload, 0)
    assert (magic, version, size, kind) == (b'glTF', 2, len(payload), 0x4E4F534A)
    root = json.loads(payload[20:20+json_size])
    binary = 28+json_size
    arrays = {5123:'<u2',5125:'<u4',5126:'<f4'}
    entries = {'SCALAR':1,'VEC3':3}

    def accessor(index):
        a = root['accessors'][index]
        view = root['bufferViews'][a['bufferView']]
        assert view['buffer']==0 and 'sparse' not in a
        width = entries[a['type']]
        kind = np.dtype(arrays[a['componentType']])
        assert view.get('byteStride',kind.itemsize*width)==kind.itemsize*width
        begin = binary+view.get('byteOffset',0)+a.get('byteOffset',0)
        return np.frombuffer(payload,dtype=kind,offset=begin,count=width*a['count']).reshape(-1,width)

    result={}
    for node in root['nodes']:
        if 'mesh' not in node:
            continue
        part, = root['meshes'][node['mesh']]['primitives']
        attr = part['attributes']
        positions = accessor(attr['POSITION']).astype(float)
        normals = accessor(attr['NORMAL']).astype(float)
        faces = accessor(part['indices']).reshape(-1,3).astype(np.int64)
        result[node['name']] = (tm.Trimesh(positions,faces,process=False), normals)
    return result


def true_normals(triangles):
    across = np.cross(triangles[:,1]-triangles[:,0],triangles[:,2]-triangles[:,0])
    areas = np.linalg.norm(across,axis=1)/2
    return normalize(across),areas>DEGENERATE_FACE_AREA_M2


def stock_faces(mesh, source, name):
    slabs=read_slabs(source,name)
    endpoints=np.asarray([slab.top for slab in slabs])
    centres=mesh.triangles_center
    locations=np.minimum(np.searchsorted(endpoints,centres[:,2]),len(slabs)-1)
    slope=mesh.face_normals
    groove=np.zeros(len(centres),dtype=bool)
    projecting=np.zeros(len(centres),dtype=bool)
    recessed=np.zeros(len(centres),dtype=bool)
    vertical_or_v=np.abs(slope[:,2])<.99999
    for i,section in enumerate(slabs):
        in_slab=np.flatnonzero((locations==i)&vertical_or_v)
        delta=distance(section.source.boundary,points(centres[in_slab,:2]))
        groove[in_slab]=delta>GROOVE_MEASUREMENT_THRESHOLD
        for region in polygons(section.source):
            outline=orient(region.simplify(2.5e-6,preserve_topology=True),1.).exterior.coords
            corners=np.asarray(outline)[:-1,:2]
            incoming=corners-np.roll(corners,1,axis=0)
            outgoing=np.roll(corners,-1,axis=0)-corners
            turns=(incoming[:,0]*outgoing[:,1]-incoming[:,1]*outgoing[:,0])
            turns/=np.linalg.norm(incoming,axis=1)*np.linalg.norm(outgoing,axis=1)
            samples=points(centres[in_slab,:2])
            for mask,sign in [(projecting,1),(recessed,-1)]:
                vertices=corners[sign*turns>.15]
                if len(vertices):
                    mask[in_slab] |= distance(multipoints(vertices),samples)<CORNER_SAMPLE_RADIUS
    soffit=slope[:,2]<-.99999
    ledge=slope[:,2]>.99999
    band_limit=np.min(abs(centres[:,2,None]-source.bounds[None,:,2]),axis=1)<NEAR_ARCHITECTURAL_EDGE
    return {'groove':groove,'soffit':soffit,'ledge':ledge,'band_edge':band_limit,
            'projecting_corner_sample':projecting,'recessed_corner_sample':recessed}


def clamp(display, encoded, source, name):
    test=stock_faces(display,source,name)
    triangles=display.triangles
    face,valid=true_normals(triangles)
    invalid_geometric_faces=int((~valid).sum())
    face[~valid]=[0.,0.,1.]
    normal=encoded[display.faces].copy()
    length=np.linalg.norm(normal,axis=2)
    assert np.all(np.isfinite(normal))
    normal=np.where((length<.00001)[...,None],face[:,None,:],normal/np.maximum(length[...,None],1e-12))
    cosine=(normal*face[:,None,:]).sum(axis=2)
    fixed=normal.copy()
    # Protect actual V flanks from receiving the shallow fictive host slope.
    # Preserve geometrics on the true architectural receiving and trim edges.
    protected=test['groove'] | test['band_edge'] | (name=='jagati')
    fixed[protected]=np.repeat(face[protected,None,:],3,axis=1)
    limited=(cosine<HEMISPHERE_MARGIN)&~protected[:,None]
    d=face[np.broadcast_to(np.arange(len(face))[:,None],cosine.shape)[limited]]
    old=normal[limited]
    away=old - cosine[limited,None]*d
    zero=np.linalg.norm(away,axis=1)<1e-10
    if np.any(zero):
        basis=np.tile([0.,0.,1.],(zero.sum(),1))
        basis[np.abs(d[zero,2])>.8]=[1.,0.,0.]
        away[zero]=np.cross(d[zero],basis)
    fixed[limited]=HEMISPHERE_MARGIN*d+np.sqrt(1-HEMISPHERE_MARGIN**2)*normalize(away)
    # Preserve the reviewed display's vertex positions and oriented triangles.
    # Only split coincident vertices as needed to retain distinct normals.
    packed=np.c_[triangles.reshape(-1,3),fixed.reshape(-1,3)]
    _,first,mapped=np.unique(np.round(packed,8),axis=0,return_index=True,return_inverse=True)
    vertices=packed[first]
    mesh=tm.Trimesh(vertices[:,:3],mapped.reshape(-1,3),vertex_normals=vertices[:,3:],process=False)
    mesh.visual.face_colors=display.visual.face_colors[0]
    assert np.allclose(mesh.triangles,triangles,atol=1e-8,rtol=0)
    guarded=(vertices[:,3:][mesh.faces]*face[:,None,:]).sum(axis=2)
    assert float(guarded.min())>=HEMISPHERE_MARGIN-1e-7
    assert np.allclose(guarded[protected],1,atol=1e-7,rtol=0)
    measures={}
    for label,selected in {**test,'all':np.ones(len(face),bool)}.items():
        measures[label]={'faces':int(selected.sum()),
             'area_m2':float(display.area_faces[selected].sum()),
             'prior_hemisphere_violation_area_m2':float(display.area_faces[selected & (cosine.min(axis=1)<0)].sum()),
             'after_hemisphere_violation_area_m2':float(display.area_faces[selected & (guarded.min(axis=1)<0)].sum()),
             'least_dot':float(guarded[selected].min()) if np.any(selected) else None}
    measures['prior_degenerate_export_faces'] = invalid_geometric_faces
    return mesh,measures,test


def run(architecture,display,output):
    records=approved()
    assert mesh_sha(architecture)==records['source']
    assert mesh_sha(display)==records['display_sha256']
    stock=tm.load(architecture,force='scene',process=False)
    review=read_display(display)
    candidate=tm.Scene()
    reports={}
    masks={}
    for name in ('jagati',*BED_FRACTIONS):
        node='access_base_'+name
        original=placed_mesh(stock,node)
        before,encoded=review[node]
        corrected,checks,masks[name]=clamp(before,encoded,original,name)
        candidate.add_geometry(corrected,node_name=node,geom_name=node,transform=T)
        reports[name]=checks
    target=output/'bounded-display-v11.0c.glb'
    candidate.export(target,include_normals=True)
    reopened=read_display(target)
    for name in ('jagati',*BED_FRACTIONS):
        node='access_base_'+name
        before,_=review[node]
        after,normals=reopened[node]
        assert np.array_equal(before.triangles,after.triangles)
        geometric,valid=true_normals(after.triangles)
        dot=(normals[after.faces]*geometric[:,None,:]).sum(axis=2)
        assert dot[valid].min()>.14998,(name,float(dot[valid].min()))
        reports[name]['reloaded_minimum_dot']=float(dot[valid].min())
        for label,selection in masks[name].items():
            selected=selection & valid
            if selected.any():
                least_dot=float(dot[selected].min())
                reports[name][label]['stored_minimum_dot']=least_dot
                if label in ('groove','band_edge'):
                    assert least_dot>.99999,(name,label,least_dot)
        reports[name]['area_m2_below_degenerate_face_threshold']=float(after.area_faces[~valid].sum())
    (output/'bounded-normal-measurements.json').write_text(json.dumps({
        'classification':'review display geometry only',
        'source_approved_architecture_sha256':records['source'],
        'prior_display_sha256':records['display_sha256'],
        'bounded_display_sha256':mesh_sha(target),'min_hemisphere_dot':HEMISPHERE_MARGIN,
        'classification_threshold_mm':GROOVE_MEASUREMENT_THRESHOLD*1000,
        'projecting_and_recessed_corner_classification_radius_mm':CORNER_SAMPLE_RADIUS*1000,
        'architecture_band_edge_classification_radius_mm':NEAR_ARCHITECTURAL_EDGE*1000,
        'bands':reports,'reloaded_triangle_positions_unchanged':True,
    },indent=2)+'\n')


if __name__=='__main__':
    parse=argparse.ArgumentParser(description=__doc__)
    for part in ('architecture','display','output'):
        parse.add_argument(part,type=Path)
    args=parse.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    run(args.architecture,args.display,args.output)
