"""Assemble review plates from matched renders and the measured v10.9e H1 cuts."""
import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageOps
from shapely import union_all
from shapely.geometry import box
import trimesh as tm

from kutastambha_v10_3 import Slice
from render_kutastambha_v10_3 import INK, LINE, MUTED, PAPER, font, title
from render_v10_9d_entrance import APPROACH, BG, CUT, EW_SECTION, ROUTE, arrow, cut, polygons
from study_v10_8a_first_bhumi import placed_mesh
from study_v10_9a_cardinal import NORTH_SECTION
from study_v10_9c_south_entrance import candidates
from study_v10_9b_devakostha import mesh_sha
from verify_v10_5b_mahanasi import stone_cut

VERSIONS=('v10.8d','v10.9e')
FACES=('south','east','north','west')


def save(sheet, output, name):
    sheet.save(output/f'{name}.webp',quality=91,method=6)


def label(draw, position, text, size=21):
    draw.text(position,text,font=font(size,serif=True),fill=INK)


def photo(sheet, draw, captures, position, size, version, hyp, material, view):
    x,y=position
    asset=captures/f'{version}-{hyp}-{material}-{view}.png'
    with Image.open(asset) as source:
        image=ImageOps.contain(source.convert('RGB'),size,Image.Resampling.LANCZOS)
    sheet.paste(image,(x+(size[0]-image.width)//2,y+(size[1]-image.height)//2))
    draw.rectangle((x,y,x+size[0]-1,y+size[1]-1),outline=LINE)


def comparisons(output):
    captures=output/'browser'
    for hyp,height in zip(('h1','h2','h3'),('82.49','85.76','96.29')):
        sheet=Image.new('RGB',(1350,1405),PAPER)
        d=ImageDraw.Draw(sheet)
        title(d,f'{hyp.upper()} · {height} m',
              'Sarvatobhadra study · four matching reconstructed entrances · architectural clay')
        for i,view in enumerate(('temple','oblique')):
            x=55+i*631
            label(d,(x,136),['South elevation','Southeast oblique'][i],24)
            for j,version in enumerate(VERSIONS):
                y=190+j*605
                photo(sheet,d,captures,(x,y),(608,580),version,hyp,'clay',view)
                d.rectangle((x+12,y+12,x+206,y+46),fill=PAPER)
                label(d,(x+21,y+18),['v10.8d · Released','v10.9e · Integrated'][j],18)
        save(sheet,output,f'v10.9e-{hyp}-full-comparison')

    sheet=Image.new('RGB',(1720,1040),PAPER)
    d=ImageDraw.Draw(sheet)
    title(d,'Four cardinal approaches','H1 · matched orthographic sandstone views · identical doorway and devakoṣṭha placement by rotation')
    for i,face in enumerate(FACES):
        x=51+i*410
        label(d,(x,137),face.title(),24)
        for j,version in enumerate(VERSIONS):
            y=177+j*429
            photo(sheet,d,captures,(x,y),(388,380),version,'h1','weathered',face)
            d.rectangle((x+10,y+10,x+118,y+39),fill=PAPER)
            label(d,(x+19,y+14),version,17)
    save(sheet,output,'v10.9e-four-cardinal-faces')

    sheet=Image.new('RGB',(1456,1411),PAPER)
    d=ImageDraw.Draw(sheet)
    title(d,'Doorway and cardinal wall shrine','H1 · weathered sandstone · matched lighting and cameras at each face')
    for i,face in enumerate(('south','west')):
        x=53+i*680
        label(d,(x,137),face.title()+' oblique',24)
        for j,version in enumerate(VERSIONS):
            y=177+j*612
            photo(sheet,d,captures,(x,y),(664,588),version,'h1','weathered',face+'-oblique')
            d.rectangle((x+11,y+11,x+119,y+40),fill=PAPER)
            label(d,(x+20,y+15),version,17)
    save(sheet,output,'v10.9e-cardinal-closeups')


def passage_plate(output):
    report=json.loads((output/'export-full-h1.json').read_text())
    file=output/report['file']
    assert mesh_sha(file)==report['sha256']
    scene=tm.load(file,force='scene',process=False)
    sheet=Image.new('RGB',(1500,885),PAPER)
    d=ImageDraw.Draw(sheet)
    title(d,'Four entrances and the sanctum','H1 · adopted sarvatobhadra reconstruction hypothesis · actual exported cuts')
    d.rectangle((53,139,665,769),fill=BG,outline=LINE)
    label(d,(74,156),'Plan at 7.640 m',24)
    plan=lambda x,y:(358+x*8.4,462-y*8.4)
    stair_names=[f'access_stair_{q}' for q in range(4)]
    for name in stair_names:
        bodies=placed_mesh(scene,name).split(only_watertight=True)
        stairs=union_all([box(*m.bounds[0,:2],*m.bounds[1,:2]) for m in bodies])
        polygons(d,stairs,plan,'#eae1d2',LINE)
    all_visible=candidates(scene,np.asarray([[-28.3,-28.3,-.004],[28.3,28.3,19.95]]))
    supports={name:mesh for name,mesh in all_visible.items() if name.startswith(('access_','portal_','bhadra_'))}
    wall=union_all([stone_cut(Slice(m),7.64)[0] for m in supports.values()],grid_size=1e-8)
    polygons(d,wall,plan,CUT,'#6e5c47')
    for axis,face in [((0,-1),'S'),((1,0),'E'),((0,1),'N'),((-1,0),'W')]:
        a=np.asarray(axis)
        arrow(d,plan(*(a*28.7)),plan(*(a*20.8)),APPROACH)
        arrow(d,plan(*(a*18.9)),plan(*(a*3.4)),ROUTE)
        d.text(plan(*(a*31.0)),face,font=font(17,weight='bold'),fill=INK,anchor='mm')
    d.text((70,741),'Terrace approach',font=font(17,weight='bold'),fill=APPROACH)
    d.text((283,741),'Sanctum route',font=font(17,weight='bold'),fill=ROUTE)

    for i,(matrix,heading) in enumerate([(NORTH_SECTION,'South to north'),(EW_SECTION,'West to east')]):
        top=139+319*i
        d.rectangle((701,top,1446,top+310),fill=BG,outline=LINE)
        label(d,(721,top+17),heading,24)
        profile,_=cut(supports,matrix,box(-28.30,0,28.30,19.92))
        pos=lambda x,z:(1073+x*12.5,top+268-z*10.2)
        polygons(d,profile,pos,CUT,'#735c49')
        for side in [-1,1]:
            arrow(d,pos(side*28,1.5),pos(side*21.3,4.3),APPROACH)
            arrow(d,pos(side*19.4,7.64),pos(side*2.8,7.64),ROUTE)
        for z in (5.14,11.305):
            d.line([pos(-23,z),pos(23,z)],fill='#bca78f')
        d.text((722,top+281),'Axial cut · 5.140 m terrace · 11.305 m structural slot',font=font(16),fill=MUTED)
    d.text((58,803),'The excavation record identifies seven southern steps. The full stair profiles and four sanctum routes follow the adopted model.',
           font=font(18),fill=INK)
    d.text((58,839),'The historical number of sanctum entrances remains unresolved.',font=font(18),fill=MUTED)
    save(sheet,output,'v10.9e-through-passages')


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('output',type=Path)
    out=cli.parse_args().output
    comparisons(out)
    passage_plate(out)
