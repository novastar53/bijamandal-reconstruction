"""Measure matched H3 screenshots and make a compact review plate."""
import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('working', type=Path)
    args = parser.parse_args()
    page = Image.new('RGB',(1400,1060),'#f6f0e7')
    d = ImageDraw.Draw(page)
    title = ImageFont.load_default(size=34)
    label = ImageFont.load_default(size=19)
    d.text((34,22),'H3 geometry LOD study',font=title,fill='#352b21')
    d.text((36,67),'Approved geometry and experimental proxy at identical viewing scales',font=label,fill='#504638')
    report = {}
    for row,(view,span) in enumerate([('distant',145),('close',25)]):
        pics = [Image.open(args.working/f'{kind}-{view}.png').convert('RGB') for kind in ('full','proxy')]
        source, proxy = [np.asarray(p).astype(np.int16) for p in pics]
        baseline, candidate = [np.any(a<248,axis=2) for a in (source,proxy)]
        mask = baseline | candidate
        error = abs(source[mask] - proxy[mask])
        report[view] = dict(vertical_span_m=span, union_pixels=int(mask.sum()),
                            silhouette_iou=float((baseline&candidate).sum()/mask.sum()),
                            mae_rgb=float(error.mean()), pixels_over_12_fraction=float((error.max(axis=1)>12).mean()),
                            threshold_channel=12, background_cutoff=248)
        for col,(name,im) in enumerate(zip(('Approved H3','Experimental proxy'),pics)):
            x,y=35+673*col,141+456*row
            d.text((x,y-29),f'{name} · {span} m viewing span',font=label,fill='#504638')
            page.paste(im.resize((656,430),Image.Resampling.LANCZOS),(x,y))
            d.rectangle((x,y,x+655,y+429),outline='#d3c6b6')
    (args.working/'screen-error.json').write_text(json.dumps(report,indent=2)+'\n')
    page.save(args.working/'h3-lod-comparison.png',optimize=True)


if __name__ == '__main__':
    main()
