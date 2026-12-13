"""Audit as-modelled cardinal access geometry on the unmodified v10.8d H1 archive."""
import argparse
import json
from pathlib import Path

import numpy as np
from shapely.geometry import box
import trimesh as tm

from bijamandal_v10_0_access import CLEAR, DOORH, FLOOR
from bijamandal_v9_4_first_bhumi import T
from study_v10_9b_devakostha import ROOT, mesh_sha, sections
from study_v10_8a_first_bhumi import placed_mesh

DIRECTIONS = ('south', 'east', 'north', 'west')
FACADE_DEPTH = (-18.75, -6.90)
HALF_TEST_WIDTH = 1.30


def inspect(scene, q):
    to_native = tm.transformations.rotation_matrix(q*np.pi/2, (0,0,1))
    to_section = to_native.T
    stair = placed_mesh(scene, f'access_stair_{q}').apply_transform(to_section)
    direction = to_native[:3,:3] @ (0,-1,0)
    passage_names = [name for name in scene.graph.nodes_geometry if
                     name.startswith((f'portal_{q}_','access_base_')) or
                     name in ('access_wall_shell_openings', f'access_facade_{q}')]
    passage = {name: placed_mesh(scene,name).apply_transform(to_section) for name in passage_names}
    at = sections(passage)
    slot = box(-HALF_TEST_WIDTH,FACADE_DEPTH[0],HALF_TEST_WIDTH,FACADE_DEPTH[1])
    samples = []
    for height in (FLOOR+.15,FLOOR+.35,FLOOR+2.50,FLOOR+4.70,FLOOR+DOORH+.01):
        hits = {}
        for name in passage:
            area = at(name,height).intersection(slot).area
            if area > 1e-6:
                hits[name] = area
        samples.append({'height_m': height,'model_stone_in_slot_m2':hits})
    assert all(not row['model_stone_in_slot_m2'] for row in samples[1:4])
    assert any('threshold' in key for key in samples[0]['model_stone_in_slot_m2'])
    assert 'access_wall_shell_openings' in samples[-1]['model_stone_in_slot_m2']
    return {'face':DIRECTIONS[q],'access_index':q,'lata_index':(q-1)%4,
            'outward_xyz_native':direction.round(6).tolist(),
            'outward_xyz_glb':(T[:3,:3]@direction).round(6).tolist(),
            'stair_bounds_in_local_section_xyz_m':stair.bounds.round(6).tolist(),
            'portal_and_host_nodes_sampled':len(passage),'slot_sections':samples}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('approved_full_h1',type=Path)
    ap.add_argument('report',type=Path)
    args=ap.parse_args()
    digest=mesh_sha(args.approved_full_h1)
    assert digest==json.loads((ROOT/'geometry/verification/v10.8d/export-full-h1.json').read_text())['sha256']
    scene=tm.load(args.approved_full_h1,force='scene',process=False)
    faces=[inspect(scene,q) for q in range(4)]
    for row in faces[1:]:
        np.testing.assert_allclose(row['stair_bounds_in_local_section_xyz_m'],
                                   faces[0]['stair_bounds_in_local_section_xyz_m'],rtol=0,atol=1e-6)
    result={'source_sha256':digest,'entrance_camera_outward_glb':[0,0,1],
            'approach_datum_m':FLOOR,'nominal_clear_width_m':CLEAR,'nominal_structural_head_m':FLOOR+DOORH,
            'test_slot_half_width_m':HALF_TEST_WIDTH,'test_slot_native_y_m':list(FACADE_DEPTH),
            'faces':faces}
    args.report.write_text(json.dumps(result,indent=2)+'\n')


if __name__=='__main__':
    main()
