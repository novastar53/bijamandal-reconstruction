"""Reference and trial viewpoints and three isolated, render-only wall assemblies."""
import argparse
import json
from pathlib import Path

import numpy as np
import trimesh as tm

from study_v11_0a_masonry import T,mesh_sha,placed_mesh
from study_v11_0d_jangha_masonry import WALL,approved_record

LAYOUT = {
    'pilaster':{'bay':'S4-2-1','roles':('foot','upper-facing','capital'),
                'limits':[[3.12,-15.62,10.36],[5.38,-13.8,20.015]],
                'camera':{'eye':[6.25,14.65,31.45],'focus':[4.36,15.3,14.74]}},
    'niche':{'bay':'S4-4-2','roles':('niche-','pediment','recess-back','colonnette'),
             'limits':[[10.88,-11.32,11.45],[11.72,-9.77,15.89]],
             'camera':{'eye':[19.45,13.42,12.45],'focus':[11.37,13.60,10.49]}},
    'ratha':{'bay':'S4-4-','roles':(),
             'limits':[[8.7,-12.0,10.44],[12.02,-8.70,16.08]],
             'camera':{'eye':[20.54,13.39,20.66],'focus':[10.72,13.25,10.80]}},
}


def crop(mesh, bounds):
    for axis in range(3):
        direction=np.eye(3)[axis]
        mesh=mesh.slice_plane(direction*bounds[0][axis],direction)
        mesh=mesh.slice_plane(direction*bounds[1][axis],-direction)
    return mesh


def matrix_pose(eye,focus):
    return {'eye':eye,'focus':focus}


def prepare(source,replacement,output):
    assert mesh_sha(source)==approved_record()['sha256']
    exposure=json.loads((output/'southeast-wall-sections.json').read_text())
    assert mesh_sha(replacement)==exposure['replacement_shell_sha256']
    original=tm.load(source,force='scene',process=False)
    changed=tm.load(replacement,force='scene',process=False)
    results={}
    case_files={'retained':'approved-v11.0c-h1.glb','jointed':'web-v11.0d-h1-southeast.glb'}
    for title,camera in [('southeast',matrix_pose([34.,17.,37.],[8.9,13.8,9.2])),
                         ('ground',matrix_pose([37.5,4.4,42.5],[10.,12.7,10.4])),
                         ('receiving',matrix_pose([24.,18.1,27.],[10.65,17.7,11.5]))]:
        results[title]={'pose':camera,'files':case_files}
    for name,view in LAYOUT.items():
        files = {}
        for mode,wall in [('retained',original),('jointed',changed)]:
            local=tm.Scene()
            clipped=crop(placed_mesh(wall,WALL),view['limits'])
            local.add_geometry(clipped,geom_name=WALL,node_name=WALL,transform=T)
            for node in sorted(original.graph.nodes_geometry):
                bay=view['bay']
                match=node.startswith('jangha_v10_6e_'+bay)
                role=node.split('--')[-1]
                legacy=node.startswith('old_wall_'+bay) and name=='pilaster'
                if (match and (not view['roles'] or role.startswith(view['roles']))) or legacy:
                    part=placed_mesh(original,node)
                    if name=='ratha':
                        part=crop(part,view['limits'])
                    if len(part.faces):
                        local.add_geometry(part,node_name=node,geom_name=node,transform=T)
            path=output/f'isolated-{name}-{mode}.glb'
            local.export(path)
            files[mode]=path.name
        results[name]={'pose':view['camera'],'files':files}
    (output/'wall-review-views.json').write_text(json.dumps({'views':results},indent=2)+'\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for arg in ('full_v11_0c','wall_replacement','output'):
        parser.add_argument(arg,type=Path)
    args=parser.parse_args()
    prepare(args.full_v11_0c,args.wall_replacement,args.output)
