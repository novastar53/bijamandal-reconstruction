"""Summarize paired hardware trials and assemble matched H3 screenshots."""
import argparse
import csv
import gzip
from io import StringIO
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

PAPER, INK, LINE = '#f6f0e7', '#3a332b', '#ccbdad'
MATERIALS = {'clay':'Architectural clay','weathered':'Weathered dark sandstone',
             'fresh':'Freshly carved sandstone','basalt':'Black basalt · alternative visualization'}
CASES = [(view,mode) for view in ('front','oblique') for mode in ('original','proxy')]


def quantiles(values):
    return dict(zip(('median','p95','p99'),[float(x) for x in np.quantile(values,[.5,.95,.99])]))


def runtime(path):
    data=json.loads(path.read_text())
    for label in ('originalCensus','legacyCensus','sharedCensus'):
        data.pop(label)
    return data


def performance(directory, destination):
    tests=json.loads((directory/'timing-trials.json').read_text())
    trials=tests.pop('trials')
    metrics=('frameMs','gpuMs','submitMs')
    measurements = []
    pooled = {}
    for mode in ('original','proxy'):
        frames=[f for trial in trials if trial['mode']==mode for f in trial['frames']]
        pooled[mode]={key:quantiles([frame[key] for frame in frames if key in frame]) for key in metrics}
        pooled[mode].update({'samples':len(frames),'gpuSamples':sum('gpuMs' in frame for frame in frames)})
        for trial in (trial for trial in trials if trial['mode']==mode):
            entry={key:val for key,val in trial.items() if key!='frames'}
            entry['measurements']={key:quantiles([frame[key] for frame in trial['frames'] if key in frame])
                                   for key in metrics}
            measurements.append(entry)
    paired=[]
    for pair in tests['pairs']:
        full, proxy=[next(t for t in measurements if t['pair']==pair['index'] and t['mode']==variant)
                     for variant in ('original','proxy')]
        paired.append({'pair':pair['index'],
                       'gpu_median_delta_ms':proxy['measurements']['gpuMs']['median']-full['measurements']['gpuMs']['median'],
                       'frame_median_delta_ms':proxy['measurements']['frameMs']['median']-full['measurements']['frameMs']['median']})
    tests.update({'pooled':pooled,'trials':measurements,'paired':paired})
    raw=destination/'frame-timings.csv.gz'
    with raw.open('wb') as stream:
        with gzip.GzipFile(filename='',fileobj=stream,mode='wb',mtime=0) as compressed:
            header=('pair','mode','index','frameMs','gpuMs','submitMs','calls','triangles')
            rows=[header]
            for trial in trials:
                for index,frame in enumerate(trial['frames'],start=1):
                    rows.append((trial['pair'],trial['mode'],index,*(frame.get(key,'') for key in header[3:])))
            buffer=StringIO()
            csv.writer(buffer,lineterminator='\n').writerows(rows)
            compressed.write(buffer.getvalue().encode())
    return tests


def pictures(directory, destination):
    margin, gap, width, height=32,16,258,403
    page = Image.new('RGB',(2*margin+3*gap+4*width,1870),PAPER)
    draw=ImageDraw.Draw(page)
    title=ImageFont.load_default(size=30)
    label=ImageFont.load_default(size=17)
    draw.text((margin,21),'H3 shared geometry experiment',font=title,fill=INK)
    draw.text((margin,63),'Approved and proxy geometry at the same 145 m orthographic viewing span',font=label,fill=INK)
    metrics={}
    for row,(name,caption) in enumerate(MATERIALS.items()):
        store={}
        y=137+433*row
        draw.text((margin,y-28),caption,fill=INK,font=label)
        for col,(view,mode) in enumerate(CASES):
            x=margin+col*(width+gap)
            im=Image.open(directory/'captures'/f'{name}-{view}-{mode}.png').convert('RGB')
            array=np.asarray(im).astype(np.int16)
            store[(view,mode)]=array
            page.paste(im.crop((430,135,850,790)).resize((width,height),Image.Resampling.LANCZOS),(x,y))
            draw.rectangle((x,y,x+width,y+height),outline=LINE)
            if row==0:
                draw.rectangle((x+3,y+5,x+width-3,y+30),fill=PAPER)
                marker='Approved' if mode=='original' else 'Shared proxy'
                draw.text((x+9,y+8),f'{view.capitalize()} · {marker}',fill=INK,font=label)
        for view in ('front','oblique'):
            first,second = [store[(view,mode)] for mode in ('original','proxy')]
            before,after=[np.any(array<248,axis=2) for array in (first,second)]
            union=before|after
            rgb_delta=abs(first[union]-second[union])
            metrics[f'{name}-{view}']={'silhouette_iou':float((before&after).sum()/union.sum()),
                 'peak_rgb_difference':int(rgb_delta.max()),'mean_abs_rgb_difference':float(rgb_delta.mean()),
                 'pixel_fraction_max_channel_over_12':float((rgb_delta.max(axis=1)>12).mean())}
    page.save(destination/'h3-lod-stone-presets.png',optimize=True)
    return {'orthographic_span_m':145,'silhouette_background_cutoff':248,'matched':metrics}


def save(path, data):
    path.write_text(json.dumps(data,indent=2)+'\n')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory',type=Path)
    args=parser.parse_args()
    results=args.directory/'review'
    results.mkdir(exist_ok=True)
    save(results/'performance.json',performance(args.directory,results))
    save(results/'runtime-checks.json',runtime(args.directory/'runtime-checks.json'))
    save(results/'views.json',pictures(args.directory,results))


if __name__=='__main__':
    main()
