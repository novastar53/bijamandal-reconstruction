"""Reproduce the reviewed isolates and test three narrower V-joints."""
import argparse
import json
from pathlib import Path

import numpy as np
import trimesh as tm

from study_v11_0a_masonry import (
    PANELS, baseline, glb, layout, mesh_sha, profile, sample_faces, silhouette, placed_mesh, ledger,
    solid, stations,
)


def cut_profile(slabs, width, beds, rows, joint_width, depth):
    half = joint_width / 2
    centres = np.unique(np.concatenate([edges[1:-1] for _, _, edges in rows]))
    internal = beds[1:-1]
    margins = [-width/2, -width/2 + joint_width, width/2 - joint_width, width/2]
    x = np.unique(np.r_[margins, centres, centres-half, centres+half])
    z, r = stations(slabs, beds[0], beds[-1], np.r_[internal, internal-half, internal+half])
    across, level = np.meshgrid(x, z)
    recess = np.zeros_like(across)
    for bottom, top, edges in rows:
        offset = np.min(np.abs(across[..., None] - edges[1:-1]), axis=-1)
        height_weight = np.clip(np.minimum(level-bottom, top-level) / half, 0, 1)
        recess = np.maximum(recess, np.maximum(0, 1-offset/half) * height_weight)
    distance_to_bed = np.min(np.abs(level[..., None] - internal), axis=-1)
    margin = np.clip((width/2 - np.abs(across)) / joint_width, 0, 1)
    recess = np.maximum(recess, np.maximum(0, 1-distance_to_bed/half) * margin)
    return solid(x, z, r[:, None]-depth*recess, slabs[:, 2].min()-.085)


def generate(source, earlier, output):
    approved = ledger('v10.9e','export-full-h1.json')['sha256']
    assert mesh_sha(source) == approved
    full = tm.load(source, force='scene', process=False)
    previous = json.loads((earlier / 'masonry-geometry-audit.json').read_text())
    views = [(0., -1., 0.), (.60, -1., .25)]
    report = {'baseline_full_h1_sha256': approved, 'panels': {}}
    for key, panel in PANELS.items():
        raw_profile = profile(placed_mesh(full, panel.source), panel)
        slabs = raw_profile.copy()
        slabs[:, :2] -= panel.beds[0]
        slabs[:, 2] -= slabs[:, 2].min()
        width, beds, rows = layout(panel)
        original = {'stone':baseline(slabs,width)}
        silhouettes = [silhouette(original, view) for view in views]
        old = previous['panels'][key]
        cases = {}
        for form in ('plain','groove'):
            spec = old['derivatives'][form]
            source_file = earlier / spec['file']
            assert mesh_sha(source_file) == spec['sha256']
            cases['retained' if form == 'plain' else 'existing'] = {**spec,
                'file': (output / spec['file']).name,
                'head_width_mm':0 if form == 'plain' else 14,
                'bed_width_mm':0 if form == 'plain' else 12,
                'depth_mm':0 if form == 'plain' else 10}
            (output / spec['file']).write_bytes(source_file.read_bytes())
        for width_mm, depth_mm in ((3,2),(6,4),(10,6)):
            path = output / f'{key}-v{width_mm}-{depth_mm}.glb'
            form = cut_profile(slabs, width, beds, rows, width_mm/1000, depth_mm/1000)
            restored = glb(path,{'stone':form})
            comparison = sample_faces(original, restored, slabs, rows, path.stem)
            assert comparison['maximum_recess_m'] <= depth_mm/1000 + .000025, (key, width_mm, comparison)
            shape_change = [ref.symmetric_difference(silhouette(restored,view)).area
                            for ref,view in zip(silhouettes,views)]
            assert shape_change[0] < 2e-6
            cases[f'v{width_mm}-{depth_mm}'] = {'file':path.name,'triangles':len(form.faces),
                'head_width_mm':width_mm,'bed_width_mm':width_mm,'depth_mm':depth_mm,
                'sha256':mesh_sha(path),'surface_comparison':comparison,
                'front_and_oblique_silhouette_change_m2':shape_change}
        report['panels'][key] = {'span_m':width, 'derivatives':cases}
        print(key, 'verified', len(cases), 'cases', flush=True)
    assert mesh_sha(source) == approved
    (output / 'v-joint-geometry.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__ == '__main__':
    parse = argparse.ArgumentParser(description=__doc__)
    for name in ('source','earlier','output'):
        parse.add_argument(name,type=Path)
    args = parse.parse_args()
    args.output.mkdir(exist_ok=True,parents=True)
    generate(args.source,args.earlier,args.output)
