"""Compare closed source slabs with their exact exposed boundary for rendering diagnosis."""
import argparse
import json
from pathlib import Path

import numpy as np
import trimesh as tm
from shapely.geometry import Polygon
from shapely.geometry.polygon import orient

from study_v11_0a_masonry import T, ledger, mesh_sha, placed_mesh
from study_v11_0b_masonry import BED_FRACTIONS, read_slabs, polygons, cap


def horizontal_surface(polygon, z, reverse):
    # cap() triangulates a closed ring. Keep any holes when present.
    if not polygon.interiors:
        yield from cap(np.asarray(polygon.exterior.coords)[:-1],z,reverse)
        return
    from shapely import constrained_delaunay_triangles
    for part in constrained_delaunay_triangles(polygon).geoms:
        xy = np.asarray(orient(part,1).exterior.coords)[:3,:2]
        yield np.c_[xy[[0,2,1]] if reverse else xy,np.full(3,z)]


def exposed_outline(slabs):
    """Same horizontal section at every source slab. Remove internal horizontal faces."""
    faces = []
    covered_area = 0.
    tread_area = 0.
    first,last = slabs[0],slabs[-1]
    intervals = [(slab.bottom,slab.top,slab.source.simplify(2.5e-6)) for slab in slabs]
    for _,_,p in intervals:
        assert p.is_valid
    for lo,hi,outline in intervals:
        for part in polygons(outline):
            p = orient(part,1)
            for ring in [p.exterior,*p.interiors]:
                a = np.asarray(ring.coords)[:-1,:2]
                b = np.roll(a,-1,axis=0)
                av,bv = np.c_[a,np.full(len(a),lo)],np.c_[b,np.full(len(a),lo)]
                aw,bw = np.c_[a,np.full(len(a),hi)],np.c_[b,np.full(len(a),hi)]
                faces.extend(np.stack([av,bv,bw],axis=1))
                faces.extend(np.stack([av,bw,aw],axis=1))
    previous = Polygon()
    for lo,_,outline in intervals:
        covered_area += previous.intersection(outline).area
        lower_terrace = previous.difference(outline)
        upper_soffit = outline.difference(previous)
        tread_area += lower_terrace.area + upper_soffit.area
        for p in polygons(lower_terrace):
            faces.extend(horizontal_surface(p,lo,False))
        for p in polygons(upper_soffit):
            faces.extend(horizontal_surface(p,lo,True))
        previous = outline
    for p in polygons(previous):
        faces.extend(horizontal_surface(p,last.top,False))
    array = np.asarray(faces)
    assert np.all(np.isfinite(array))
    mesh = tm.Trimesh(array.reshape(-1,3),
                      np.arange(array.size//3).reshape(-1,3),process=False)
    mesh.merge_vertices(digits_vertex=7)
    mesh.update_faces(mesh.nondegenerate_faces(height=1e-8))
    mesh.remove_unreferenced_vertices()
    assert np.allclose(mesh.bounds[:,2],[first.bottom,last.top],atol=1e-6)
    return mesh,covered_area,tread_area


def generate(source, output):
    approved = ledger('v10.9e','export-full-h1.json')['sha256']
    assert mesh_sha(source)==approved
    archive = tm.load(source,force='scene',process=False)
    stock = tm.Scene()
    skin = tm.Scene()
    bands = {}
    for name in ('jagati',*BED_FRACTIONS):
        node = 'access_base_'+name
        original = placed_mesh(archive,node)
        stock.add_geometry(original,geom_name=node,node_name=node,transform=T)
        slabs = read_slabs(original,name)
        surface,covered,exposed = exposed_outline(slabs)
        surface.visual.face_colors = original.visual.face_colors[0]
        skin.add_geometry(surface,geom_name=node,node_name=node,transform=T)
        stations = [s.top-s.bottom for s in slabs]
        bands[name] = {'slabs':len(slabs),'old_triangles':len(original.faces),
                       'boundary_only_triangles':len(surface.faces),
                       'moulding_station_spacing_mm':[1000*float(n) for n in np.quantile(stations,[0,.5,1])],
                       'overlapping_internal_cap_area_m2':covered,
                       'interior_profile_ledge_and_soffit_area_m2':exposed}
    for target,name in ((stock,'stock'),(skin,'boundary')):
        target.export(output/(name+'.glb'))
    assert mesh_sha(source)==approved
    (output/'source-profile.json').write_text(json.dumps({
        'approved_sha256':approved,'stock_sha256':mesh_sha(output/'stock.glb'),
        'boundary_sha256':mesh_sha(output/'boundary.glb'),'bands':bands},indent=2)+'\n')


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source',type=Path)
    parser.add_argument('output',type=Path)
    args=parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    generate(args.source,args.output)
