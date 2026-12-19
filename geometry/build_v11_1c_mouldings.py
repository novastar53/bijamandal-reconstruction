"""Build complete connected H1 mouldings from horizontal source sections."""
import argparse
import ast
import json
from itertools import pairwise
from pathlib import Path

import manifold3d as mf
import numpy as np
import trimesh
from shapely.geometry import Polygon, box
from shapely.geometry.polygon import orient

import bijamandal_v10_0_access as access
from study_v11_0b_masonry import DEPTH, GUARDS, HALF
from study_v11_0a_masonry import T

ROOT = Path(__file__).resolve().parent
QUARTER = box(0, -40, 40, 0)


def source_profiles():
    # Read the very same station tables used by access.main.
    tree = ast.parse(Path(access.__file__).read_text())
    tables = {node.elts[0].value: np.array(ast.literal_eval(node.elts[1]))
              for node in ast.walk(tree) if isinstance(node, ast.Tuple) and len(node.elts) == 5
              and getattr(node.elts[0], 'value', None) in ('kumbha', 'kalasa')}
    mid = access.H + access.EXTRA*.64
    for name, a, b in [('kumbha', access.H, mid), ('kalasa', mid, access.WALL_BOTTOM)]:
        tables[name][:, 0] = a + (b-a)*tables[name][:, 0]
    return dict(access.profiles(True)) | tables


def matched_faces(raw, name, heads):
    edges = np.roll(raw, -1, axis=0)-raw
    lengths = np.linalg.norm(edges, axis=1)
    tangents = edges / lengths[:, None]
    inward = tangents[:, ::-1] * [-1, 1]
    middle = raw+edges/2
    active = (middle[:, 0] > GUARDS['upper']) & (-middle[:, 1] > GUARDS['upper'])
    active &= np.linalg.norm(middle, axis=1)>12.25
    positions = [[] for _ in raw]
    for head in heads:
        delta = head['xy_m']-raw
        u = np.einsum('ij,ij->i', delta, tangents)
        distances = np.abs(np.einsum('ij,ij->i', delta, inward))
        valid = active & (tangents @ head['direction'] > .9995) & (u>HALF) & (u<lengths-HALF)
        distances[~valid] = np.inf
        i = distances.argmin()
        assert distances[i] < 1.4, (name, head)
        positions[i].append(u[i])
    return lengths, tangents, inward, active, positions


def section(datum, slot, name, offset, bed, heads, end_weight):
    shape = datum.buffer(offset, join_style=2, mitre_limit=2).difference(slot).intersection(QUARTER)
    assert shape.geom_type == 'Polygon' and not shape.interiors
    raw = np.asarray(orient(shape.simplify(1e-10), 1).exterior.coords)[:-1]
    # Split at the same guard boundaries as the deployed joint layout.
    vertices = []
    for a,b in zip(raw,np.roll(raw,-1,axis=0)):
        vertices.append(a)
        for t in sorted({(v-a[k])/(b[k]-a[k]) for k,v in enumerate((2.88,-2.88))
                         if abs(b[k]-a[k])>1e-10 and 1e-9<(v-a[k])/(b[k]-a[k])<1-1e-9}):
            vertices.append(a+t*(b-a))
    raw = np.array(vertices)
    lengths, tangents, normals, active, positions = matched_faces(raw,name,heads)
    result = []
    for i, a in enumerate(raw):
        miter = np.zeros(2)
        if active[i] and active[i-1]:
            miter = (normals[i]+normals[i-1])/(1+normals[i]@normals[i-1])
            miter *= min(1, 2.45/np.linalg.norm(miter))
        result.append(a + miter*DEPTH*bed)
        if active[i]:
            fade = min(.1, lengths[i]*.2)
            columns = [(fade,bed),(lengths[i]-fade,bed)]
            for u in positions[i]:
                for k in (-1,-bed,0,bed,1):
                    columns.append((u+k*HALF, min(1,bed+min(end_weight,1-abs(k)))))
                if end_weight < 1:
                    for k in (1-end_weight,end_weight-1):
                        columns.append((u+k*HALF, min(1,bed+end_weight)))
            for u,depth in sorted(columns):
                result.append(a+u*tangents[i]+depth*DEPTH*normals[i])
    ring = np.array(result)
    ring = ring[np.linalg.norm(ring-np.roll(ring,1,axis=0),axis=1)>1e-9]
    assert Polygon(ring).is_valid, (name,offset,bed)
    # Begin on the western boundary (the north end of that boundary).
    ids = np.flatnonzero(ring[:,0]<ring[:,0].min()+1e-8)
    return np.roll(ring,-ids[ring[ids,1].argmax()],axis=0)


def strip(a,b,lo,hi):
    # Match successive vertices by perimeter distance. Identical edge directions
    # on the two section planes get a planar quad.
    n,m=len(a),len(b)
    def perimeter(r):
        s=np.r_[0,np.cumsum(np.linalg.norm(np.roll(r,-1,axis=0)-r,axis=1))]
        return s/s[-1]
    s,t=perimeter(a),perimeter(b)
    faces=[]
    i=j=0
    while i<n or j<m:
        if j==m or (i<n and s[i+1]<t[j+1]):
            faces.append([i%n,(i+1)%n,n+j%m])
            i+=1
        else:
            faces.append([i%n,n+(j+1)%m,n+j%m])
            j+=1
    for ring,base,reverse in [(a,0,True),(b,n,False)]:
        cap=mf.triangulate([ring])
        faces.extend((cap[:,::-1] if reverse else cap)+base)
    v=np.vstack([np.c_[a,np.full(n,lo)],np.c_[b,np.full(m,hi)]])
    solid=mf.Manifold(mf.Mesh64(v,np.array(faces,dtype=np.uint64)))
    assert solid.status()==mf.Error.NoError,(lo,hi,solid.status())
    return solid


def ruled_strip(a,b,lo,hi):
    vertices=[]
    ends=[]
    faces=[]
    for ring,height in [(a,lo),(b,hi)]:
        ring=ring.round(10)
        unique,inverse=np.unique(ring,axis=0,return_inverse=True)
        index=inverse+len(vertices)
        vertices.extend(np.c_[unique,np.full(len(unique),height)])
        ends.append(index)
        keep=index!=np.roll(index,1)
        order=index[keep]
        tris=order[mf.triangulate([ring[keep]])]
        faces.extend(tris[:,::-1] if height==lo else tris)
    a,b=ends
    for tri in (np.c_[a,np.roll(a,-1),np.roll(b,-1)],np.c_[a,np.roll(b,-1),b]):
        faces.extend(tri[np.all(tri!=np.roll(tri,1,axis=1),axis=1)])
    return mf.Manifold(mf.Mesh64(np.array(vertices),np.array(faces,dtype=np.uint64)))


def finish_band(vertices, faces, name):
    """Cancel residual internal loft caps at the precision used by the GLB."""
    positions = np.asarray(vertices, dtype=np.float32)
    unique, first, inverse = np.unique(positions, axis=0, return_index=True, return_inverse=True)
    welded = inverse[faces]
    _, face_groups, counts = np.unique(
        np.sort(welded, axis=1), axis=0, return_inverse=True, return_counts=True,
    )
    duplicates = np.flatnonzero(counts[face_groups] > 1)
    if not len(duplicates):
        return trimesh.Trimesh(positions, faces, process=False)

    if counts.max() != 2:
        raise ValueError(f'{name}: expected pairs of coincident cap faces')
    paired = duplicates[np.argsort(face_groups[duplicates])].reshape(-1, 2)
    a, b, c = welded[paired].transpose(2, 0, 1)
    winding = (a > b) ^ (a > c) ^ (b > c)
    if np.any(winding[:, 0] == winding[:, 1]):
        raise ValueError(f'{name}: coincident faces must have opposite winding')
    elevations = unique[welded[paired[:, 0]], 2]
    if (np.any(np.ptp(elevations, axis=1) != 0)
            or elevations.min() <= positions[:, 2].min()
            or elevations.max() >= positions[:, 2].max()):
        raise ValueError(f'{name}: coincident faces must be on internal horizontal partitions')

    # The face pairs enclose zero signed volume. Use the first occurrence of
    # each exact point to keep the retained vertex order and triangle winding.
    remaining = first[welded[counts[face_groups] == 1]]
    surface = trimesh.Trimesh(positions, remaining, process=False)
    surface.remove_unreferenced_vertices()
    if not (surface.is_watertight and surface.is_winding_consistent and surface.volume > 0):
        raise ValueError(f'{name}: cap removal must leave a closed, consistently wound solid')
    return surface


def band(name, table, layout, datum, sanctum):
    bottom,top=table[[0,-1],0]
    beds=np.array(layout['provisional_interior_beds_m'])
    levels=np.unique(np.r_[table[:,0],bottom+HALF,top-HALF,
                           [z+d for z in beds for d in (-HALF,0,HALF)],
                           [z for _,_,z,_ in access.steps if bottom+1e-8<z<top-1e-8]])
    layers=[]
    for lo,hi in pairwise(levels):
        mid=(lo+hi)/2
        heads=[h for h in layout['heads'] if h['course_m'][0]-1e-7<mid<h['course_m'][1]+1e-7]
        slot=access.cut(mid) if mid<access.H else access.PASSAGE.union(access.FRAME_SLOT).union(sanctum)
        def ring(z):
            bed=max(0,1-min(abs(z-beds))/HALF) if beds.size else 0
            return section(datum,Polygon(),name,np.interp(z,*table.T),bed,heads,
                           np.clip(min(z-bottom,top-z)/HALF,0,1))
        def loft(lo,hi,a,b):
            p,q=ring(.75*lo+.25*hi),ring(.25*lo+.75*hi)
            solid=None
            if len(p)==len(q):
                x,y=(3*p-q)/2,(3*q-p)/2
                if all(Polygon(v).boundary.hausdorff_distance(Polygon(w).boundary)<1e-8
                       for v,w in [(x,a),(y,b)]):
                    solid=ruled_strip(x,y,lo,hi)
            if solid is None or solid.status()!=mf.Error.NoError:
                solid=ruled_strip(a,b,lo,hi) if len(a)==len(b) else strip(a,b,lo,hi)
            mid=(lo+hi)/2
            c=ring(mid)
            sliced=solid.slice(mid).to_polygons()
            if len(sliced)!=1 or Polygon(c).boundary.hausdorff_distance(Polygon(sliced[0]).boundary)>.00015:
                assert hi-lo>1e-7,(name,lo,hi)
                return loft(lo,mid,a,c)+loft(mid,hi,c,b)
            return [solid]
        layer=mf.Manifold.batch_boolean(loft(lo,hi,ring(lo),ring(hi)),mf.OpType.Add)
        clips=[]
        for polygon in access.polys(slot):
            loops=[np.array(r.coords)[:-1] for r in [orient(polygon,1).exterior,*orient(polygon,1).interiors]]
            clips.append(mf.CrossSection(loops).extrude(hi-lo+2).translate([0,0,lo-1]))
        layers.append(layer-mf.Manifold.batch_boolean(clips,mf.OpType.Add))
    quarter=mf.Manifold.batch_boolean(layers,mf.OpType.Add)
    total=mf.Manifold.batch_boolean([quarter.rotate([0,0,90*k]) for k in range(4)],mf.OpType.Add)
    assert total.status()==mf.Error.NoError
    # Remove edges that collapse at GLB precision before reading the mesh back.
    packed=total.simplify(1e-9).to_mesh()
    clean=mf.Manifold(packed).with_precision(2e-6).simplify(2e-6).remove_degenerates()
    if bottom >= access.H:
        # Keep narrow junction flanks on the long, steep upper profile faces.
        packed = total.to_mesh()
        clean = mf.Manifold(packed).with_precision(1e-8).remove_degenerates()
    mesh=clean.to_mesh()
    return finish_band(mesh.vert_properties[:,:3],mesh.tri_verts,name)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path)
    args=parser.parse_args()
    layout=json.loads((ROOT/'verification/v11.0b/quadrant-layout.json').read_text())
    _,_,datum,sanctum=access.inputs()
    for name,table in source_profiles().items():
        mesh=band(name,table,layout['bands'][name],datum,sanctum)
        scene=trimesh.Scene()
        scene.add_geometry(mesh,node_name='access_base_'+name, transform=T)
        scene.export(args.output/(name+'.glb'))
        print(name,len(mesh.faces),flush=True)


if __name__=='__main__':
    main()
