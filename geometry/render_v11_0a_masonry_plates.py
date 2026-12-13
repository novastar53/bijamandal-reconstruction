"""Lay out the matched masonry renders and draw the trial bond and source sections."""
import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageOps

from render_kutastambha_v10_3 import INK, LINE, MUTED, PAPER, font, title

BG='#f8f4eb'
STONE='#ddd0ba'
ACCENT='#a75f46'
MODES=(('plain','Retained face'),('shader','Shader joints'),
       ('groove','Shallow V-joints'),('blocks','Explicit blocks'))
MATERIALS=(('clay','Architectural clay'),('fresh','Fresh sandstone'),('weathered','Weathered sandstone'))


def save(sheet,out,name):
    sheet.save(out/f'v11.0a-{name}.webp',quality=91,method=6)


def matrix(out,key,name):
    sheet=Image.new('RGB',(1700,1199),PAPER)
    d=ImageDraw.Draw(sheet)
    title(d,name+' masonry study','v11.0a · matched isolated views · fixed camera and lighting for each material')
    for i,(method,label) in enumerate(MODES):
        x=52+403*i
        d.text((x,136),label,fill=INK,font=font(24,serif=True))
        for j,(material,display) in enumerate(MATERIALS):
            y=183+j*326
            path=out/'captures'/f'{key}-{material}-{method}.png'
            with Image.open(path) as img:
                same=ImageOps.contain(img.convert('RGB'),(380,265),Image.Resampling.LANCZOS)
            sheet.paste(same,(x,y))
            d.rectangle((x,y,x+379,y+264),outline=LINE)
            if i==0:
                d.text((x+3,y+278),display,fill=MUTED,font=font(18,weight='bold'))
    save(sheet,out,key+'-materials')


def architecture(out,panels):
    sheet=Image.new('RGB',(1510,946),PAPER)
    d=ImageDraw.Draw(sheet)
    title(d,'Course datums and trial joints','Isolated faces traced from the approved v10.9e H1 export · dimensions in model metres')
    sizing={'jagati':('Jagatī · straight south platform face',54,665,152,103),
            'vedibandha':('Vedībandha · southeast kumbha return',772,680,152,150)}
    for key,panel in panels.items():
        name,left,span,top,ppu=sizing[key]
        d.rectangle((left,top,left+span,690),fill=BG,outline=LINE)
        d.text((left+17,top+15),name,fill=INK,font=font(23,serif=True))
        d.text((left+19,top+56),'Elevation · proposed bedding and head joints',fill=MUTED,font=font(16))
        course_rows=panel['course_block_bounds_local_m']
        width=panel['face_span_native_m'][1]-panel['face_span_native_m'][0]
        beds=panel['bed_datums_native_m']
        cx=left+178 if key=='jagati' else left+168
        floor=568
        point=lambda x,z:(cx+ppu*x,floor-ppu*z)
        for (lo,hi,edges),height in zip(course_rows,np.diff(beds)):
            for a,b in zip(edges,edges[1:]):
                d.rectangle((*point(a,hi),*point(b,lo)),fill=STONE,outline=ACCENT,width=2)
                d.text(point((a+b)/2,(lo+hi)/2),f'{b-a:.2f}',font=font(13),fill=INK,anchor='mm')
            d.text(point(width/2+.06,(lo+hi)/2),f'{height:.3f} m',font=font(13),fill=MUTED,anchor='lm')
        d.text((cx,601),f'{width:.2f} m developed face',fill=MUTED,font=font(16),anchor='mt')
        d.text((cx,631),f'{beds[0]:.3f}–{beds[-1]:.3f} m elevation',fill=MUTED,font=font(15),anchor='mt')
        d.text((left+span-25,top+56),'Retained source section',fill=MUTED,font=font(16),anchor='ra')
        profile=np.array(panel['profile_native_z_and_outward_m'])
        depth_min=profile[:,2].min()
        rec=lambda radius,z:(left+span-149+(radius-depth_min)*ppu,floor-(z-beds[0])*ppu)
        outline=[rec(q,z) for a,b,q in profile for z in (a,b)]
        behind=[rec(depth_min-.30,z) for z in (beds[-1],beds[0])]
        d.polygon(outline+behind,fill='#eadcc8',outline=MUTED)
        d.line(outline,fill=INK,width=2)
        for z in beds[1:-1]:
            d.line([rec(depth_min-.33,z),rec(profile[:,2].max()+.16,z)],fill=ACCENT,width=1)
        d.text((left+span-25,629),'Outward →',fill=MUTED,font=font(15),anchor='ra')
    d.text((55,722),'Joint trials',font=font(26,serif=True),fill=INK)
    labels=(('Shader','14 mm head trace · 12 mm bed trace','Surface colour and normals use the same mesh.'),
            ('Shallow V','10 mm maximum recessed geometry','The stone face stays continuous.'),
            ('Explicit blocks','9 mm open gap · 5 mm bevel','The test backing sits 24 mm behind the face.'))
    for i,(name,dim,note) in enumerate(labels):
        x=55+i*493
        d.rectangle((x,770,x+470,904),fill=BG,outline=LINE)
        d.text((x+15,785),name,font=font(23,serif=True),fill=INK)
        d.text((x+15,828),dim,font=font(16,weight='bold'),fill=ACCENT)
        d.text((x+15,863),note,font=font(15),fill=MUTED)
    save(sheet,out,'course-and-joint-datums')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path)
    args=parser.parse_args()
    record=json.loads((args.output/'masonry-geometry-audit.json').read_text())
    matrix(args.output,'jagati','Jagatī')
    matrix(args.output,'vedibandha','Vedībandha')
    architecture(args.output,record['panels'])
