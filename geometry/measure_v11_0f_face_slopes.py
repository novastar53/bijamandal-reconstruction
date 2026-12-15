"""Measure the face-space equivalents of the projected 6 × 4 mm working profile."""
import argparse
from pathlib import Path

import numpy as np

from plan_v11_0f_tower_courses import BACKINGS, Backing, Course, read, write
from study_v11_0f_complete_sikhara import IndexedSurface, Profile


def measure(root):
    work=root/'working'
    summary={}
    for h in ('h1','h2','h3'):
        key='full-'+h
        program=read(root/f'course-schedule-{h}.json')
        meta=read(work/(key+'-input.json'))
        cases={}
        for node in BACKINGS:
            source=Backing(work,key,node,meta)
            host=IndexedSurface(source.xyz,source.faces)
            for tier in range(1,len(program['tower_datums_m'])):
                for kind in ('bed','head'):
                    available=[Course.restore(x) for x in program['planned_seams']
                               if x['tier']==tier and x['quadrant']=='SE' and x['seam']['kind']==kind and x['node']==node]
                    if not available:
                        continue
                    row=available[len(available)//2]
                    seam=row.seam
                    u,z=seam.lateral,seam.height
                    probe=Profile(host,row)
                    radii=probe.sample([[u-.001,z],[u+.001,z],[u,z-.001],[u,z+.001]])
                    du=(radii[1]-radii[0])/.002
                    dz=(radii[3]-radii[2])/.002
                    width=6*np.hypot(1.,dz if kind=='bed' else du)
                    depth=4/np.sqrt(1.+du**2+dz**2)
                    assert np.isfinite(width) and np.isfinite(depth)
                    cases[seam.label]={'bhumi':tier,'kind':kind,'profile_face_width_mm':width,
                                       'profile_face_normal_depth_mm':depth}
        summary[h]=cases
    write(root/'face-slope-samples.json',summary)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('study',type=Path)
    measure(p.parse_args().study)
