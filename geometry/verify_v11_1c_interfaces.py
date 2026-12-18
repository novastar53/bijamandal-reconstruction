"""Compare complete horizontal H1 contact polygons in native metres."""
import argparse
import json
from pathlib import Path

import numpy as np
import shapely
import trimesh

from bijamandal_v10_0_access import EXTRA, FRAME_SLOT, H, PASSAGE, cut, inputs, profiles
from study_v11_0a_masonry import ledger, mesh_sha, placed_mesh


def cap(mesh, top):
    z = mesh.bounds[int(top), 2]
    triangles = mesh.triangles
    flat = triangles[np.max(abs(triangles[:, :, 2] - z), axis=1) < 1e-6]
    return shapely.union_all(shapely.polygons(flat[:, :, :2]))


def compare(lower, upper):
    contact = lower.intersection(upper)
    return dict(lower_m2=lower.area, upper_m2=upper.area, contact_m2=contact.area,
                unsupported_upper_m2=upper.difference(lower).area,
                exposed_lower_m2=lower.difference(upper).area)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("full_h1", type=Path)
    parser.add_argument("authority_h1", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    files = {"v11.0f": args.full_h1, "v10.9e": args.authority_h1, "v11.1c": args.candidate}
    expected = {"v11.0f": ledger("v11.0f", "masonry-exports.json")["reports"][0]["sha256"],
                "v10.9e": ledger("v10.9e", "export-full-h1.json")["sha256"]}
    _, _, datum, sanctum = inputs()
    upper = datum.difference(PASSAGE.union(FRAME_SLOT).union(sanctum))
    pairs = [("khura", "kumbha", H, datum.difference(cut(H-1e-6)), upper),
             ("kumbha", "kalasa", H+EXTRA*.64, upper, upper)]
    traced = profiles(True)
    for (n,low),(m,high) in zip(traced,traced[1:]):
        height = low[-1,0]
        a = datum.buffer(low[-1,1], join_style=2, mitre_limit=2).difference(cut(height-1e-6))
        b = datum.buffer(high[0,1], join_style=2, mitre_limit=2).difference(cut(height+1e-6))
        pairs.append((n,m,height,a,b))
    authority = trimesh.load(args.authority_h1,force="scene",process=False)
    platform = cap(placed_mesh(authority,"access_base_jagati"),True)
    a = traced[0][1][0]
    pairs.append(("jagati",traced[0][0],a[0],platform,
                  datum.buffer(a[1],join_style=2,mitre_limit=2).difference(cut(a[0]+1e-6))))
    wall = cap(placed_mesh(authority,"access_wall_shell_openings"),False)
    pairs.append(("kalasa","wall_shell_openings",H+EXTRA,upper,wall))
    result = {}
    for name, path in files.items():
        if name in expected:
            assert mesh_sha(path) == expected[name], path
        scene = trimesh.load(path, force="scene", process=False)
        for lower, higher, height, source_lower, source_upper in pairs:
            key = lower + "/" + higher
            row = result.setdefault(key, dict(elevation_m=height, source=compare(source_lower, source_upper)))
            meshes = [placed_mesh(scene, ("access_" if n.startswith("wall") else "access_base_")+n) for n in (lower, higher)]
            for mesh, top in zip(meshes, (True, False)):
                assert abs(mesh.bounds[int(top), 2] - height) < 1e-6
            a, b = cap(meshes[0], True), cap(meshes[1], False)
            contact, target = a.intersection(b), source_lower.intersection(source_upper)
            row[name] = dict(**compare(a, b), source_contact_gain_m2=target.difference(contact).area,
                             source_contact_loss_m2=contact.difference(target).area,
                             lower_discrepancy_m2=a.symmetric_difference(source_lower).area,
                             upper_discrepancy_m2=b.symmetric_difference(source_upper).area,
                             lower_boundary_error_m=a.boundary.hausdorff_distance(source_lower.boundary),
                             upper_boundary_error_m=b.boundary.hausdorff_distance(source_upper.boundary))
            if name=="v11.1c":
                assert a.symmetric_difference(source_lower).area < .0002,(key,"lower")
                assert b.symmetric_difference(source_upper).area < .0002,(key,"upper")
    args.output.write_text(json.dumps(result, indent=2)+"\n")


if __name__ == "__main__":
    main()
