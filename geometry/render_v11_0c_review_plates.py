"""Compose the masonry review and summarize measured renderer and image checks."""
import argparse
import json
from pathlib import Path
from statistics import median

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import binary_fill_holes, gaussian_filter1d

PAPER='#f6f1e7'
INK='#392c21'
LINE='#d5c8b6'
GRADES={'clay':'Architectural clay','fresh':'Fresh sandstone','weathered':'Weathered sandstone'}


def font(size):
    return ImageFont.load_default(size=size)


def plate(path,title,caption,rows,width=520,height=322):
    cols=max(len(files) for _,files in rows)
    out=Image.new('RGB',(cols*(width+14)+50,96+len(rows)*(height+38)),PAPER)
    draw=ImageDraw.Draw(out)
    draw.text((30,15),title,font=font(32),fill=INK)
    draw.text((30,58),caption,font=font(16),fill=INK)
    for row,(label,files) in enumerate(rows):
        y=96+row*(height+38)
        draw.text((30,y),label,font=font(17),fill=INK)
        for col,file in enumerate(files):
            x=30+col*(width+14)
            with Image.open(file) as original:
                cell=original.convert('RGB')
                cell.thumbnail((width,height),Image.Resampling.LANCZOS)
                out.paste(cell,(x+(width-cell.width)//2,y+24+(height-cell.height)//2))
            draw.rectangle((x,y+24,x+width,y+24+height),outline=LINE)
    out.save(path,quality=88,method=6)


def masks(path):
    rgb=np.array(Image.open(path).convert('RGB'),dtype=float)
    return binary_fill_holes(np.linalg.norm(rgb-np.array([246,241,231]),axis=2)>19)


def complete(root):
    captures=root/'captures'
    choices=('retained','jointed')
    for view,label in [('ground','Ground level'),('corner','Ratha and terrace corner'),('opposite','Northwest approach')]:
        plate(root/f'v11.0c-{view}.webp',f'Complete base · {label}',
              'H1 · approved surface at left · v11.0c masonry at right · matched review lighting normals',
              [(grade,[captures/f'h1-{view}-{key}-{variant}.png' for variant in choices])
                for key,grade in GRADES.items()])
    for key,grade in GRADES.items():
        plate(root/f'v11.0c-full-{key}.webp',f'Complete base · {grade}',
              'Approved v10.9e at left · v11.0c review derivative at right',
              [(f'{h.upper()} whole-temple oblique',[captures/f'{h}-full-{key}-{variant}.png' for variant in choices])
                for h in ('h1','h2','h3')])
    browser=json.loads((root/'complete-base-browser.json').read_text())
    shape=[]
    for before in browser['screenshots']:
        if before['variant']!='retained':
            continue
        other=before['file'].replace('-retained.png','-jointed.png')
        first,second=[masks(captures/file) for file in (before['file'],other)]
        shape.append({'view':before['view'],'material':before['material'],'hypothesis':before['h'],
                      'silhouette_change_pixels':int((first^second).sum()),
                      'iou':float((first&second).sum()/(first|second).sum())})
    summary=[]
    for h in ('h1','h2','h3'):
        for key in ('clay','weathered'):
            for version in choices:
                records=[raw for raw in browser['bench'] if raw['h']==h and raw['material']==key and raw['variant']==version]
                times=[value for raw in records for value in raw['performance']['gpuMs']]
                summary.append({'h':h,'material':key,'variant':version,'direct_GPU_samples':len(times),
                          'median_ms':median(times),'p95_ms':float(np.quantile(times,.95)),
                          'draw_calls':records[0]['calls'],'submitted_triangles':records[0]['triangles'],
                          'tracked_geometry_buffers_bytes':records[0]['bufferBytes'],'bounds_m':records[0]['bounds']})
    (root/'complete-base-screen-and-timing.json').write_text(json.dumps({
        'silhouettes':shape,'summaries':summary,
    },indent=2)+'\n')


def diagnosis(root):
    base=root/'diagnosis'
    def pic(form,grade='clay',depth='log',dpr=1,clip='default',side='double',motion='static'):
        return base/f'{form}-{grade}-{depth}-{dpr}-{clip}-{side}-{motion}.png'
    pairs=[
        ('Source stock                              Exposed boundary after removing coincident caps',
         [pic('stock'),pic('boundary')]),
        ('Tight linear depth                    Nine times the raster samples',
         [pic('stock',depth='linear',clip='tight'),pic('stock',dpr=3)]),
        ('Flat normals                                 Actual export wireframe',
         [pic('stock','normals'),pic('stock','wires')]),
        ('Unlit geometry                            Profile-aware review normals',
         [pic('stock','plain'),pic('analytical')]),
    ]
    if (base/'review-at-live-camera.png').exists():
        pairs.append(('Live viewer                                  Review using the captured live camera',
                      [base/'live-approved.png',base/'review-at-live-camera.png']))
    plate(root/'v11.0c-moulding-diagnosis.webp','What produces the moulding bands?',
          'Matched cameras · no ambient occlusion or shadows in the controlled tests',
          pairs,width=540,height=332)

    src=np.array(Image.open(pic('stock')).convert('RGB'),dtype=float)
    cases=[]
    identities=[('coincident caps removed',pic('boundary')),('tighter linear depth',pic('stock',depth='linear',clip='tight')),
      ('3× resolution',pic('stock',dpr=3)),('front faces only',pic('stock',side='front')),
      ('corrected lighting normals',pic('analytical'))]
    # Contrast on the exposed mouldings above the terrace, away from the outer silhouette.
    def horizontal_line_energy(rgb):
        patch=rgb[110:295,420:895] @ [.2126,.7152,.0722]
        return float(np.mean(np.abs(patch-gaussian_filter1d(patch,2.25,axis=0))))
    for title,f in identities:
        with Image.open(f) as im:
            rgb=np.array(im.convert('RGB').resize((1070,670),Image.Resampling.LANCZOS),dtype=float)
        diff=np.abs(rgb-src)
        cases.append({'condition':title,'mean_RGB_difference_from_stock':float(diff.mean()),
                      'pixels_with_any_channel_shift_above_8':int(np.any(diff>8,axis=2).sum()),
                      'profile_patch_fine_line_energy':horizontal_line_energy(rgb)})
    (base/'diagnosis-summary.json').write_text(json.dumps({
        'source_patch_fine_line_energy':horizontal_line_energy(src),
        'patch_xyxy_px':[420,110,895,295],'conditions':cases,
        'live_match':(base/'review-at-live-camera.png').exists(),
    },indent=2)+'\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('review',type=Path)
    args=parser.parse_args()
    diagnosis(args.review)
    complete(args.review)
