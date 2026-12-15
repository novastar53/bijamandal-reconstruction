"""Compose matched complete-wall review plates and summarize the GPU comparison."""
import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image

from render_v11_0c_review_plates import masks, plate


def run(root):
    b=json.loads((root/'complete-wall-browser.json').read_text())
    folder=root/'captures'
    def pair(view,material):
        return [folder/f'{view}-{material}-{state}.png' for state in ('retained','jointed')]
    def comparison(path,title,caption,rows,*,trim=False):
        if trim:
            cases=[f for _,files in rows for f in files]
            union=np.logical_or.reduce([masks(file) for file in cases])
            yy,xx=np.nonzero(union)
            margin=28
            region=(max(0,int(xx.min())-margin),max(0,int(yy.min())-margin),
                    min(union.shape[1],int(xx.max())+margin),min(union.shape[0],int(yy.max())+margin))
            cropped=root/'plate-crops'
            cropped.mkdir(exist_ok=True)
            for file in cases:
                with Image.open(file) as original:
                    original.crop(region).save(cropped/file.name)
            rows=[(label,[cropped/file.name for file in files]) for label,files in rows]
        plate(root/path,title,caption,rows,width=540,height=345)
    legend='Approved v11.0c base and wall at left · complete wall trial at right'
    comparison('v11.0d-complete-elevations.webp','Complete wall · matched elevations',legend,
        [(h.upper(),pair(h+'-front','clay')) for h in ('h1','h2','h3')],trim=True)
    comparison('v11.0d-complete-obliques.webp','Complete wall · matched obliques',legend,
        [(h.upper(),pair(h+'-oblique','clay')) for h in ('h1','h2','h3')],trim=True)
    comparison('v11.0d-complete-quadrants.webp','H1 · cardinal transitions and ratha returns',legend,
        [(label,pair('h1-wall-'+q,'weathered')) for q,label in [
            ('se','Southeast'),('ne','Northeast'),('nw','Northwest'),('sw','Southwest')]])
    shape=[]
    for row in b['captures']:
        if row['variant']!='retained':
            continue
        before,after=(masks(path) for path in pair(row['view'],row['material']))
        shape.append({'view':row['view'],'material':row['material'],'changed_pixels':int((before^after).sum())})
    timing=[]
    data=b['direct_GPU_timing']
    for key in sorted({(r['view'],r['viewport']['width'],r['material'],r['variant']) for r in data}):
        view,width,material,variant=key
        trials=[r for r in data if (r['view'],r['viewport']['width'],r['material'],r['variant'])==key]
        samples=[t for r in trials for t in r['performance']['gpuMs']]
        middle,p95,p99=np.quantile(samples,[.50,.95,.99])
        r=trials[0]
        timing.append({'camera':view,'viewport':r['viewport'],'material':material,'variant':variant,
            'samples':len(samples),'median_GPU_ms':middle,'p95_GPU_ms':p95,'p99_GPU_ms':p99,
            'draw_calls':r['calls'],'submitted_triangles':r['triangles'],'tracked_gl_buffers_bytes':r['bufferBytes']})
    ans={'capture_browser':b['browser'],'gpu_adapter':b['captures'][0]['adapter'],
         'paired_silhouette_masks':shape,'direct_gpu_timing':timing,
         'capture_count':len(b['captures'])}
    (root/'complete-wall-browser-summary.json').write_text(json.dumps(ans,indent=2)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('output',type=Path)
    run(p.parse_args().output)
