"""Summarize fixed-geometry shader timings and compare the visual diagnostics."""
import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image

from render_v11_0c_review_plates import INK, PAPER, masks, plate


def rows(root,record):
    result=[]
    frames=record['results']
    for camera in ('overview','close','cardinal'):
        for material in ('weathered','fresh'):
            for shader in ('reference','albedoOnly','axisBudget'):
                selected=[p for p in frames if (p['view'],p['material'],p['shader'])==(camera,material,shader)]
                times=[t for p in selected for t in p['performance']['gpuMs']]
                median,p95,p99=np.quantile(times,[.5,.95,.99])
                result.append({'camera':camera,'material':material,'shader':shader,
                    'median_gpu_ms':median,'p95_gpu_ms':p95,'p99_gpu_ms':p99,'queries':len(times),
                    'draw_calls':selected[0]['calls'],'triangles':selected[0]['triangles']})
    image_checks=[]
    for grade in ('weathered','fresh'):
        for camera in ('close','cardinal','overview'):
            base=root/'captures'/f'reference-{camera}-{grade}.png'
            ref=np.asarray(Image.open(base).convert('RGB'),dtype=float)
            active=masks(base)
            for test in ('albedoOnly','axisBudget'):
                p=root/'captures'/f'{test}-{camera}-{grade}.png'
                other=np.asarray(Image.open(p).convert('RGB'),dtype=float)
                difference=abs(other-ref)[active]
                image_checks.append({'camera':camera,'material':grade,'shader':test,
                    'mean_absolute_foreground_rgb':float(difference.mean()),
                    'p95_absolute_foreground_rgb':float(np.quantile(difference,.95)),
                    'foreground_pixels_changing_by_more_than_8':int((difference.max(axis=1)>8).sum()),
                    'changed_silhouette_mask_pixels':int((active^masks(p)).sum())})
    orbit=[{'ratio':r['scale'],'next':r['next'],'buffer':r['drawingBuffer'],
            'median_gpu_ms':np.median(r['performance']['gpuMs'])} for r in record['adaptive']]
    doc={'sourceSHA256':record['sourceHash'],'browser':record['browser'],
         'adapter':frames[0]['adapter'],'tests':result,'image_comparisons':image_checks,
         'adaptive_orbit':orbit,'settled_full_resolution_image_identical':record['settled_image_identical'],
         'fixed_reduced_resolution':[
             {'ratio':r['resolution'],'median_gpu_ms':np.median(r['performance']['gpuMs']),
              'buffer':r['drawingBuffer']} for r in record['comparisons']]}
    (root/'sandstone-summary.json').write_text(json.dumps(doc,indent=2)+'\n')
    return doc


def render(root,doc):
    labels={'overview':'Whole temple','close':'Southeast close-up','cardinal':'Cardinal shrine'}
    fig,axes=plt.subplots(1,2,figsize=(11,4.4),facecolor=PAPER)
    fig.subplots_adjust(top=.75,bottom=.17,wspace=.34)
    fig.text(.095,.90,'Sandstone GPU cost at fixed geometry',fontsize=20,fontweight='bold',color=INK)
    fig.text(.095,.83,'Chrome and Apple M3 Pro. Direct median GPU time in milliseconds.',fontsize=11,color=INK)
    shades=['#463429','#997257','#29756e']
    for i,test in enumerate(('reference','albedoOnly','axisBudget')):
        values=[r['median_gpu_ms'] for camera in labels for r in doc['tests']
                if r['camera']==camera and r['material']=='weathered' and r['shader']==test]
        axes[0].bar(np.arange(3)+.23*(i-1),values,.20,color=shades[i],
                    label=['Reference','Albedo diagnostic','Axis budget'][i])
    axes[0].set_xticks(np.arange(3),labels.values(),fontsize=8)
    axes[0].legend(fontsize=7,frameon=False)
    axes[0].set(title='Weathered sandstone at 1,280 × 820',ylabel='Median GPU time (ms)')
    orbit=doc['adaptive_orbit']
    axes[1].plot(range(1,len(orbit)+1),[r['median_gpu_ms'] for r in orbit],'.-',color=shades[2])
    for i,row in enumerate(orbit,1):
        if i==len(orbit):
            break
        axes[1].text(i,row['median_gpu_ms']+3,f"{row['ratio']:.0%}",fontsize=8,ha='center')
    axes[1].set(title='Resolution while orbiting',xlabel='Timed orbit batch',ylabel='Median GPU time (ms)',ylim=(0,92))
    for ax in axes:
        ax.set_facecolor(PAPER)
        ax.grid(axis='y',color='#d7cabe',linewidth=.6)
        ax.set_axisbelow(True)
    fig.savefig(root/'sandstone-gpu-study.webp',dpi=150,pil_kwargs={'quality':91,'method':6})
    plt.close(fig)
    p=root/'captures'
    plate(root/'sandstone-visual-comparison.webp','Review-only sandstone shader cases',
          'Reference, albedo-only diagnostic and axis budget from left to right.',
          [(label,[p/f'{s}-{c}-{g}.png' for s in ('reference','albedoOnly','axisBudget')])
           for c,g,label in [('close','weathered','Weathered sandstone · close'),
                             ('close','fresh','Fresh sandstone · close'),
                             ('cardinal','weathered','Weathered sandstone · cardinal shrine')]],
          width=420,height=275)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('output',type=Path)
    args=p.parse_args()
    browser=json.loads((args.output/'sandstone-browser.json').read_text())
    render(args.output,rows(args.output,browser))
