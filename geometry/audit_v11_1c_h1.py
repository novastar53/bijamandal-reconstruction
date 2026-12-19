"""Read the H1 candidate back, testing mesh topology, scheduled cuts and the four passages."""
import argparse
import json
from pathlib import Path

import numpy as np
import pymeshlab as ml
import trimesh
from shapely.geometry.polygon import orient

from build_v11_1c_mouldings import ROOT, access, source_profiles
from study_v11_0a_masonry import placed_mesh
from verify_v10_9e_cardinal import OPENING_WINDOW, local_context, passage

ROTATIONS = [np.array([[1,0],[0,1]]), np.array([[0,-1],[1,0]]),
             np.array([[-1,0],[0,-1]]), np.array([[0,1],[-1,0]])]


def validate_heads(mesh, datum, table, layout):
    beds=np.asarray(layout['provisional_interior_beds_m'])
    groups={}
    for head in layout['heads']:
        a,b=head['course_m']
        for z in [(a+b)/2]+[end+sign*mm/1000 for end,sign in [(a,1),(b,-1)]
                              if end in beds for mm in [.75,1.5,2.25,3.5]]:
            groups.setdefault(z,[]).append(head)
    worst,count,location=0.,0,None
    for z,heads in groups.items():
        lines=trimesh.intersections.mesh_plane(mesh,[0,0,1],[0,0,z])[:,:,:2]
        off=np.interp(z,*table.T)
        ring=np.asarray(orient(datum.buffer(off,join_style=2,mitre_limit=2),1).exterior.coords)
        edges=np.diff(ring,axis=0)
        lengths=np.linalg.norm(edges,axis=1)
        axes=edges/lengths[:,None]
        bed=max(0,1-min(abs(z-beds))/.003) if beds.size else 0
        for head in heads:
            delta=head['xy_m']-ring[:-1]
            u=np.einsum('ij,ij->i',delta,axes)
            distance=np.linalg.norm(delta-u[:,None]*axes,axis=1)
            distance[(axes@head['direction']<.9995)|(u<.003)|(u>lengths-.003)]=np.inf
            i=np.argmin(distance)
            assert distance[i]<1.4
            center=ring[i]+u[i]*axes[i]
            for rotation in ROTATIONS:
                tangent=rotation@axes[i]
                normal=tangent[::-1]*[-1,1]
                local=(lines-rotation@center)@np.column_stack([tangent,normal])
                for x in np.array([-3.5,-2.25,-1.5,0,1.5,2.25,3.5])/1000:
                    left,right=local[:,0],local[:,1]
                    d=right-left
                    hit=(np.abs(d[:,0])>1e-12)&((left[:,0]-x)*(right[:,0]-x)<=0)
                    depths=left[hit,1]+(x-left[hit,0])*d[hit,1]/d[hit,0]
                    expected=.004*min(1, bed+max(0,1-abs(x)/.003))
                    residual=min(abs(depths-expected))
                    if residual>worst:
                        worst=residual
                        location=dict(z=z,xy=head['xy_m'],lateral_m=x,expected_m=expected)
                    count+=1
    return dict(samples=count,max_error_mm=worst*1000,worst_sample=location)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("full_h1",type=Path)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    scene=trimesh.load(args.full_h1,force='scene',process=False)
    layout=json.loads((ROOT/'verification/v11.0b/quadrant-layout.json').read_text())['bands']
    datum=access.inputs()[2]
    result={}
    for name,table in source_profiles().items():
        mesh=placed_mesh(scene,'access_base_'+name)
        ms=ml.MeshSet()
        ms.add_mesh(ml.Mesh(mesh.vertices,mesh.faces))
        ms.compute_selection_by_self_intersections_per_face()
        result[name]=dict(triangles=len(mesh.faces),bodies=mesh.body_count,watertight=mesh.is_watertight,
                          consistent_winding=mesh.is_winding_consistent,positive_volume=bool(mesh.volume>0),
                          degenerate=int(sum(~mesh.nondegenerate_faces())),
                          self_intersections=int(ms.current_mesh().face_selection_array().sum()),
                          heads=validate_heads(mesh,datum,table,layout[name]))
        print(name,result[name]['heads'],flush=True)
    result['passages']=[passage(local_context(scene,i,OPENING_WINDOW)) for i in range(4)]
    args.output.write_text(json.dumps(result,indent=2,default=lambda x:x.item())+'\n')
    assert all(row['watertight'] and row['consistent_winding'] and row['positive_volume']
               and not row['degenerate'] and not row['self_intersections']
               and row['heads']['max_error_mm']<.004 for n,row in result.items() if n!='passages')


if __name__=='__main__':
    main()
