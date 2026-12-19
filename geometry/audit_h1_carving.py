"""Check the exported H1 incision against the reopened corrected kumbha."""
import argparse
import json
from pathlib import Path

import numpy as np
import pymeshlab
import trimesh
import shapely as sh


def load(path):
    scene = trimesh.load(path, force="scene", process=False)
    _, key = scene.graph["access_base_kumbha"]
    return scene.geometry[key]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("study", type=Path)
    parser.add_argument("--centred", action="store_true")
    parser.add_argument("--hypothesis", choices=["h1","h2","h3"], default="h1")
    args = parser.parse_args()
    old = load(args.study / f"substrate/full-v11.1c-{args.hypothesis}.glb")
    new = load(args.study / f"full-{args.hypothesis}-carving.glb")
    assert np.array_equal(new.vertices[:len(old.vertices)], old.vertices)
    # Canonicalize cyclic permutations while preserving winding.
    def faces(m):
        a = m.faces
        rows = a[np.arange(len(a))[:, None], (a.argmin(axis=1)[:, None] + np.arange(3)) % 3]
        return set(map(tuple, rows))
    before, after = faces(old), faces(new)
    removed = before - after
    assert len(removed) == (2 if args.centred else 1) and len(after) == len(new.faces)
    tri = old.vertices[list(next(iter(removed)))]
    n = np.cross(tri[1]-tri[0], tri[2]-tri[0])
    n /= np.linalg.norm(n)
    added = new.vertices[len(old.vertices):].reshape(3,5,3)
    depths = -(added-tri[0]) @ n
    assert np.max(abs(depths[:,:4])) < 1e-6
    assert np.allclose(depths[:,4], .008, atol=1e-6)
    assert np.allclose(new.bounds, old.bounds, atol=0, rtol=0)
    welded = new.copy()
    _, rows, inverse = np.unique(welded.vertices,axis=0,return_index=True,return_inverse=True)
    welded = trimesh.Trimesh(welded.vertices[rows], inverse[welded.faces], process=False)
    assert welded.is_volume and welded.is_winding_consistent and welded.nondegenerate_faces().all()
    assert welded.body_count == old.body_count == 4
    assert len(np.unique(np.sort(welded.faces,axis=1),axis=0)) == len(welded.faces)
    check = pymeshlab.MeshSet()
    check.add_mesh(pymeshlab.Mesh(welded.vertices,welded.faces))
    check.compute_selection_by_self_intersections_per_face()
    assert not check.current_mesh().face_selection_array().any()
    loss = old.volume-new.volume
    assert abs(loss-3*.140*.070*.008/6)<trimesh.triangles.area(tri[None])[0]*1e-6, loss
    horizontal = np.array([1.,0.,0.])
    axes = np.column_stack([horizontal,np.cross(n,horizontal)])
    project = lambda points: (points-tri[0]) @ axes
    field = sh.union_all([sh.Polygon(project(old.vertices[list(f)])) for f in removed])
    patch = [sh.Polygon(project(new.vertices[list(f)])) for f in after-before]
    covered = sh.union_all(patch)
    assert field.symmetric_difference(covered).area < 1e-9
    assert sum(p.area for p in patch)-covered.area < 1e-9
    rims = [sh.Polygon(project(points[:4])) for points in added]
    clearance = min(field.boundary.distance(r) for r in rims)
    placement = {}
    if args.centred:
        cy = rims[1].centroid.y
        span = field.intersection(sh.LineString([(-10,cy),(10,cy)])).bounds
        margins = [rims[0].bounds[0]-span[0],span[2]-rims[-1].bounds[2],
                   rims[1].bounds[1]-field.bounds[1],field.bounds[3]-rims[1].bounds[3]]
        assert max(abs(margins[0]-margins[1]),abs(margins[2]-margins[3])) < 1e-6
        placement["left_right_below_above_mm"] = (np.array(margins)*1000).tolist()
    print(json.dumps(dict(**placement,old_faces=len(old.faces),new_faces=len(new.faces),
                          body_count=welded.body_count,depths_mm=(depths[:,4]*1000).tolist(),
                          removed_volume_cm3=loss*1e6,min_host_edge_margin_mm=clearance*1000,
                          self_intersecting_faces=0,welded_watertight=True),indent=2))


if __name__=="__main__":
    main()
