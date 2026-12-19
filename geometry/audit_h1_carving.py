"""Check the exported H1 incision against the reopened corrected kumbha."""
import argparse
import json
from pathlib import Path

import numpy as np
import pymeshlab
import trimesh


def load(path):
    scene = trimesh.load(path, force="scene", process=False)
    _, key = scene.graph["access_base_kumbha"]
    return scene.geometry[key]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("study", type=Path)
    args = parser.parse_args()
    old = load(args.study / "substrate/full-v11.1c-h1.glb")
    new = load(args.study / "full-h1-carving.glb")
    assert np.array_equal(new.vertices[:len(old.vertices)], old.vertices)
    # Canonicalize cyclic permutations while preserving winding.
    def faces(m):
        a = m.faces
        rows = a[np.arange(len(a))[:, None], (a.argmin(axis=1)[:, None] + np.arange(3)) % 3]
        return set(map(tuple, rows))
    before, after = faces(old), faces(new)
    removed = before - after
    assert len(removed) == 1 and len(after) == len(new.faces)
    tri = old.vertices[list(removed.pop())]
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
    clearance = min(np.linalg.norm(np.cross(b-a, point-a))/np.linalg.norm(b-a)
                    for a,b in zip(tri,np.roll(tri,-1,axis=0)) for point in added[:,:4].reshape(-1,3))
    print(json.dumps(dict(old_faces=len(old.faces),new_faces=len(new.faces),
                          body_count=welded.body_count,depths_mm=(depths[:,4]*1000).tolist(),
                          removed_volume_cm3=loss*1e6,min_host_edge_margin_mm=clearance*1000,
                          self_intersecting_faces=0,welded_watertight=True),indent=2))


if __name__=="__main__":
    main()
