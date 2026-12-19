"""Measure intersections of each revised band with the retained H1 access assembly."""
import argparse
import json
from pathlib import Path

import manifold3d as mf
import numpy as np
import trimesh
from build_v11_1c_mouldings import source_profiles
from study_v10_9c_south_entrance import candidates
from study_v11_0a_masonry import placed_mesh


def solid(mesh):
    data=mf.Mesh64(mesh.vertices,mesh.faces.astype(np.uint64))
    data.merge()
    result=mf.Manifold(data)
    assert result.status()==mf.Error.NoError
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for arg in ['deployed','candidate','output']:
        parser.add_argument(arg,type=Path)
    args=parser.parse_args()
    before,after=[trimesh.load(p,force='scene',process=False) for p in (args.deployed,args.candidate)]
    changed={'access_base_'+n for n in source_profiles()}
    retained=candidates(after,np.array([[-24,-24,1.43],[24,24,10.342632]]),omit=changed)
    bodies={k:solid(m) for k,m in retained.items()}
    contacts=[]
    pairs=0
    for name in sorted(changed):
        old,new=[solid(placed_mesh(scene,name)) for scene in (before,after)]
        for key,body in bodies.items():
            lo,hi=retained[key].bounds
            if min(hi[2],new.bounding_box()[5])-max(lo[2],new.bounding_box()[2])<1e-5:
                continue
            pairs+=1
            a,b=(old^body).volume(),(new^body).volume()
            if max(a,b)>1e-7:
                contacts.append(dict(band=name,other=key,deployed_m3=a,candidate_m3=b))
    args.output.write_text(json.dumps(dict(pairs_tested=pairs,contacts=contacts),indent=2)+'\n')
    assert all(r['deployed_m3']>1e-7 for r in contacts if r['candidate_m3']>1e-7)


if __name__=='__main__':
    main()
