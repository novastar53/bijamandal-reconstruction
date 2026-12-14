"""Produce matched moulding-normal review plates and pixel-change checks."""
import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image

from render_v11_0c_review_plates import plate


def run(root):
    def stack(*labels):
        return [root/(label+'.png') for label in labels]
    plate(root/'v11.0d-normal-surfaces.webp','Moulding lighting normals · exposed surfaces',
          'Closed study · previous display · bounded display. Matched weathered sandstone.',
          [(label,stack(*[f'{version}-{pose}' for version in ['solid','prior','bounded']]))
           for label,pose in [('Ground view','ground'),('Projecting and recessed returns','return'),
                              ('Exposed ledge','ledge'),('Soffit','soffit')]],width=475,height=300)
    plate(root/'v11.0d-normal-lighting.webp','Moulding lighting normals · daylight and post-processing',
          'Bounded display with weathered sandstone. Perspective above, orthographic below.',
          [('Perspective · effects off, shadows, ambient occlusion, both',
            stack('bounded-perspective-plain','perspective-shadow','perspective-ao','perspective-both')),
           ('Orthographic · effects off, shadows, ambient occlusion, both',
            stack('bounded-orthographic-plain','orthographic-shadow','orthographic-ao','orthographic-both')),
           ('Clay, fresh sandstone and alternative basalt',
            stack('bounded-clay','bounded-fresh','bounded-basalt'))],width=390,height=275)
    def compare(first,second):
        with Image.open(root/(first+'.png')) as image:
            a=np.array(image.convert('RGB'),dtype=np.int16)
        with Image.open(root/(second+'.png')) as image:
            b=np.array(image.convert('RGB'),dtype=np.int16)
        difference=abs(a-b)
        return {'reference':first,'case':second,'pixels_changed_above_4_RGB':int((difference.max(axis=2)>4).sum()),
                'mean_absolute_rgb_difference':float(difference.mean())}
    changes=[]
    for view in ('perspective','orthographic'):
        for effect in ('shadow','ao','both'):
            result=compare(f'bounded-{view}-plain',f'{view}-{effect}')
            assert result['pixels_changed_above_4_RGB']>0
            changes.append(result)
    for pose in ('ground','return','ledge','soffit'):
        changes.append(compare('prior-'+pose,'bounded-'+pose))
    (root/'normal-image-checks.json').write_text(json.dumps(changes,indent=2)+'\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path)
    run(parser.parse_args().output)
