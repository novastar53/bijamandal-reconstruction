"""Pin the two cardinal study inserts to their intended hosts for a later H1–H3 review."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from shutil import copyfile

import numpy as np
import trimesh as tm

from study_v10_8a_first_bhumi import placed_mesh
from study_v10_9d_entrance import ledger, mesh_sha


def digest_geometry(scene, name):
    mesh = placed_mesh(scene, name)
    digest = sha256()
    matrix, _ = scene.graph[name]
    for array, dtype in [(matrix,'<f8'), (mesh.vertices,'<f8'), (mesh.faces,'<i8')]:
        digest.update(np.asarray(array,dtype=dtype,order='C').tobytes())
    return digest.hexdigest()


def prepare(models, west, feet, output):
    south = json.loads((output/'south-complete-entrance-audit.json').read_text())
    west_audit = ledger('v10.9b','devakostha-audit.json')
    inputs = [
        (west, 'west-devakostha.glb', west_audit['isolated_devakostha_sha256']),
        (feet, 'south-jamb-feet.glb', south['approved_jamb_feet_sha256']),
        (output/'south-complete-surround.glb', 'south-complete-surround.glb', south['isolated_surround_sha256']),
        (output/'south-inherited-figurative-overlays.glb', 'south-inherited-figurative-overlays.glb',
         south['archived_south_figural_overlay_sha256']),
    ]
    for asset, filename, expected in inputs:
        assert mesh_sha(asset) == expected, asset
        destination = output/filename
        if asset.resolve() != destination.resolve():
            copyfile(asset,destination)
            assert mesh_sha(destination) == expected
    west_removed = west_audit['removed_from_west_previews_only']
    south_removed = south['superseded_foot_panels_from_v10_9c']+south['superseded_study_trim']
    assert not set(west_removed).intersection(south_removed)
    checked = []
    baseline = None
    for i,(model,height) in enumerate(zip(models,(82.49,85.76,96.29)),1):
        key = f'h{i}'
        expected = ledger('v10.8d',f'export-full-{key}.json')['sha256']
        assert mesh_sha(model) == expected, model
        scene = tm.load(model,force='scene',process=False)
        names = sorted(n for n in scene.graph.nodes_geometry if n.startswith(
            ('access_', 'portal_', 'bhadra_')) or n in ('cornice','mahanasi_v10_5d_south',
                'mahanasi_v10_5d_west','mahanasi_seat_2','mahanasi_seat_3'))
        assert set(west_removed+south_removed).issubset(names)
        exact = {name:digest_geometry(scene,name) for name in names}
        if baseline is None:
            baseline = exact
        else:
            assert exact.keys() == baseline.keys()
            assert exact == baseline, [name for name in exact if baseline[name]!=exact[name]]
        top = float(scene.bounds[1,1])
        assert round(top,2) == height
        checked.append({'hypothesis':key.upper(),'approved_full_v10_8d_sha256':expected,
                        'unmodified_height_m':top})
    report = {
        'status':'Independent placements prepared for combined architectural review',
        'native_placement':{'west_devakostha':'west / access index 3 / native -X',
                            'south_surround_and_feet':'south / access index 0 / native -Y'},
        'preserved_hosts_geometry_and_node_transform_sha256':baseline,
        'approved_source_models':checked,
        'approved_west_nodes_to_replace_in_later_study':west_removed,
        'south_nodes_proposed_for_replacement_after_review':south_removed,
        'local_review_assets':[{'file':file,'sha256':expected} for _,file,expected in inputs],
        'speculative_overlay_policy':'Separate archive asset only; preserve original source models.',
        'combined_model_exported':False,
    }
    (output/'cardinal-integration-preflight.json').write_text(json.dumps(report,indent=2)+'\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('models',type=Path,nargs=3)
    parser.add_argument('approved_west',type=Path)
    parser.add_argument('approved_feet',type=Path)
    parser.add_argument('output',type=Path)
    args = parser.parse_args()
    prepare(args.models, args.approved_west, args.approved_feet,args.output)


if __name__ == '__main__':
    main()
