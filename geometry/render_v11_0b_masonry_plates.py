"""Compose matched masonry plates and compare displayed highlights and silhouettes."""
import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import binary_erosion, binary_fill_holes

PAPER, INK, LINE = '#f7f2e8', '#302821', '#d7c6b1'
LABELS = {'clay':'Architectural clay', 'fresh':'Freshly carved sandstone',
          'weathered':'Weathered dark sandstone', 'diffuse':'Diffuse daylight', 'rake':'Raking daylight'}
TITLES = {'jagati':'Jagatī','vedibandha':'Vedībandha'}


def font(size):
    return ImageFont.load_default(size=size)


def images(root, names):
    return [Image.open(root/'captures'/name).convert('RGB') for name in names]


def write_board(output,root,title,subtitle,columns,rows,cell):
    width,height=cell
    margin,gap=32,14
    board=Image.new('RGB',(2*margin+len(columns)*width+(len(columns)-1)*gap,
                            120+len(rows)*(height+39)),PAPER)
    draw=ImageDraw.Draw(board)
    draw.text((margin,19),title,font=font(31),fill=INK)
    draw.text((margin,63),subtitle,font=font(17),fill=INK)
    for col,label in enumerate(columns):
        draw.text((margin+col*(width+gap),97),label,font=font(17),fill=INK)
    for row,(label,names,crop) in enumerate(rows):
        y=127+row*(height+39)
        for column,image in enumerate(images(root,names)):
            x=margin+column*(width+gap)
            if crop:
                image=image.crop(crop)
            fitted=min(width/image.width,height/image.height)
            image=image.resize((round(image.width*fitted),round(image.height*fitted)),Image.Resampling.LANCZOS)

            px=x+(width-image.width)//2
            py=y+(height-image.height)//2
            board.paste(image,(px,py))
            draw.rectangle((x,y,x+width,y+height),outline=LINE)
        draw.text((margin,y+height+5),label,font=font(16),fill=INK)
    board.save(output,quality=88,method=6)


def joints(root):
    forms=['retained','existing','v3-2','v6-4','v10-6']
    for panel,label in TITLES.items():
        rows=[]
        for material in ('clay','fresh','weathered'):
            for lighting in ('diffuse','rake'):
                names=[f'{panel}-{material}-{lighting}-{form}.png' for form in forms]
                rows.append((f'{LABELS[material]} · {LABELS[lighting]}',names,None))
        write_board(root/f'v11.0a-{panel}-v-joints.webp',root,f'{label} V-joint depth trials',
                    'Matched geometry and cameras · widths and depths are provisional model millimetres',
                    ['Retained face','Earlier · 14/12 × 10','3 × 2','6 × 4','10 × 6'],rows,(295,185))

    spec=json.loads((root/'joints/joints-render-audit.json').read_text())
    clips={}
    changes=[]
    for row in spec['rows']:
        panel, variant, material, lighting = (row[key] for key in ('panel','variant','material','lighting'))
        if variant=='retained':
            continue
        diagnostic=row.get('diagnostic')
        suffix=f'-{diagnostic}' if diagnostic else ''
        plain,candidate=images(root,[f'{panel}-{material}-{lighting}-retained{suffix}.png',row['file']])
        arrays=[np.asarray(i,dtype=float) for i in (plain,candidate)]
        base,trial=arrays
        outside=base[0,0]
        interior=binary_erosion(np.linalg.norm(base-outside,axis=2)>23,iterations=5)
        delta=(trial-base) @ np.asarray([.2126,.7152,.0722])
        metric=delta[interior]
        changes.append({'panel':panel,'material':material,'lighting':lighting,
                        'variant':variant,'diagnostic':diagnostic,'interior_pixels':int(interior.sum()),
                        'brighter_than_8':int((metric>8).sum()),
                        'darker_than_8':int((metric < -8).sum()),
                        'p99_of_changed_pixels':float(np.quantile(metric[np.abs(metric)>2],.99))
                          if np.any(abs(metric)>2) else 0})
        if material=='fresh' and lighting=='rake' and variant=='existing' and not diagnostic:
            # Use the same high-contrast patch for all comparisons in each isolate.
            y,x=np.where(interior & (delta>15))
            points=(np.abs(x-base.shape[1]/2)+np.abs(y-base.shape[0]/2)).argsort()
            cx,cy=(int(x[points[0]]),int(y[points[0]])) if len(points) else (535,330)
            cx,cy=round(np.clip(cx,125,945)),round(np.clip(cy,88,580))
            clips[panel]=(cx-125,cy-88,cx+125,cy+88)
    (root/'joints/joint-highlight-measurements.json').write_text(json.dumps(changes,indent=2)+'\n')
    rows=[]
    for panel,label in TITLES.items():
        for form in ('existing','v6-4'):
            names=[f'{panel}-fresh-rake-{form}{version}.png' for version in ('','-self-shadow','-sky-only','-fixed-map')]
            rows.append((label + (' · earlier depth' if form=='existing' else ' · 6 × 4 mm'),names,clips[panel]))
    write_board(root/'v11.0a-sandstone-edge-diagnostic.webp',root,'Light on the V-joint flanks',
                'Fresh sandstone · same camera · isolate shadowing, direct light and the texture projection',
                ['Raking daylight','Tight self-shadow','Sky and bounce only','Fixed face mapping'],rows,(320,225))


def quadrant(root):
    for view,heading in [('ground','Ground level'),('full','Complete H1 context'),('quadrant','Cropped base quadrant')]:
        for light in ['diffuse','rake'] if view != 'quadrant' else ['diffuse']:
            rows=[]
            for material in ('clay','fresh','weathered'):
                if light=='rake' and material=='clay':
                    continue
                names=[f'{view}-{material}-{light}-{variant}.png' for variant in ('retained','jointed')]
                rows.append((LABELS[material],names,None))
            write_board(root/f'v11.0b-{view}-{light}.webp',root,f'Southeast base masonry · {heading}',
                        LABELS[light]+' · approved v10.9e H1 and isolated v11.0b study',
                        ['Approved H1','Provisional 6 × 4 mm V-joints'],rows,(550,345))
    detail=[(LABELS['weathered'],[f'corner-weathered-rake-{variant}.png'
             for variant in ('retained','jointed')],None)]
    write_board(root/'v11.0b-ratha-corner.webp',root,'Jagatī corner and moulding returns',
                'Raking daylight · matching views of the trial corner and terrace edge',
                ['Approved H1','Provisional 6 × 4 mm V-joints'],detail,(550,345))

    report=json.loads((root/'quadrant/quadrant-render-audit.json').read_text())
    masks=[]
    for row in report['rows']:
        if row['variant']!='retained':
            continue
        sequence=images(root,[row['file'],row['file'].replace('-retained.png','-jointed.png')])
        x,y=[np.array(i,dtype=float) for i in sequence]
        ref,new=[binary_fill_holes(np.linalg.norm(data-np.array([246,241,231]),axis=2)>20) for data in (x,y)]
        masks.append({'view':row['view'],'lighting':row['lighting'],'material':row['material'],
                      'retained_pixels':int(ref.sum()),'trial_pixels':int(new.sum()),
                      'silhouette_pixel_difference':int((ref^new).sum()),
                      'cross_iou':float((ref&new).sum()/(ref|new).sum())})
    (root/'quadrant/screen-silhouettes.json').write_text(json.dumps(masks,indent=2)+'\n')


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root',type=Path)
    parser.add_argument('study',choices=('joints','quadrant'))
    args=parser.parse_args()
    {'joints':joints,'quadrant':quadrant}[args.study](args.root)
