"""Compare full H1 horizontal sections with the nominal jointed source footprint."""
import argparse
import json
from pathlib import Path

import manifold3d as mf
import numpy as np
import shapely
import trimesh
from shapely.affinity import rotate
from shapely.geometry import Polygon

from build_v11_1c_mouldings import ROOT, access, section, source_profiles
from study_v11_0a_masonry import placed_mesh


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('candidate',type=Path)
    parser.add_argument('output',type=Path)
    args=parser.parse_args()
    scene=trimesh.load(args.candidate,force='scene',process=False)
    layout=json.loads((ROOT/'verification/v11.0b/quadrant-layout.json').read_text())['bands']
    _,_,datum,sanctum=access.inputs()
    result={}
    for name,p in source_profiles().items():
        mesh=placed_mesh(scene,'access_base_'+name)
        solid=mf.Manifold(mf.Mesh64(mesh.vertices,mesh.faces.astype(np.uint64)))
        bedrows=np.asarray(layout[name]['provisional_interior_beds_m'])
        stations=np.unique(np.r_[p[:,0],bedrows,[z for _,_,z,_ in access.steps if p[0,0]<z<p[-1,0]]])
        levels=np.unique(np.r_[stations[1:-1]+.000013,(stations[:-1]+stations[1:])/2,
                               [z+d for z in bedrows for d in [-.0023,.0017]]])
        max_out=max_missing=max_area=0.
        for z in levels:
            slot=access.cut(z) if z<access.H else access.PASSAGE.union(access.FRAME_SLOT).union(sanctum)
            heads=[h for h in layout[name]['heads'] if h['course_m'][0]<=z<=h['course_m'][1]]
            bed=max(0,1-min(abs(z-bedrows))/.003) if bedrows.size else 0
            r=section(datum,Polygon(),name,np.interp(z,*p.T),bed,heads,np.clip(min(z-p[0,0],p[-1,0]-z)/.003,0,1))
            target=shapely.union_all([rotate(Polygon(r),90*k,origin=(0,0)) for k in range(4)]).difference(slot)
            contours=solid.slice(z).to_polygons()
            actual=shapely.build_area(shapely.MultiLineString([np.vstack([c,c[0]]) for c in contours]))
            max_out=max(max_out,actual.difference(target.buffer(.001)).area)
            max_missing=max(max_missing,target.difference(actual.buffer(.001)).area)
            max_area=max(max_area,actual.symmetric_difference(target).area)
        result[name]=dict(sections=len(levels),maximum_symmetric_difference_m2=max_area,
                          max_extra_area_beyond_1mm_m2=max_out,max_missing_area_beyond_1mm_m2=max_missing)
    args.output.write_text(json.dumps(result,indent=2)+'\n')
    assert all(max(r['max_extra_area_beyond_1mm_m2'],r['max_missing_area_beyond_1mm_m2'])<1e-9 for r in result.values()),result


if __name__=='__main__':
    main()
