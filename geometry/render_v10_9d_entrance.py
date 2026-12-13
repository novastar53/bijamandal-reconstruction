"""Draw the measured H1 doorway and compare access interpretations on common cuts."""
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
from study_v10_9a_cardinal import NORTH_SECTION, assembly, canvas
from study_v10_9d_entrance import FEET_REMOVED, TRIM_REMOVED, mesh_sha, stones
from study_v10_9c_south_entrance import candidates
from verify_v10_5b_mahanasi import stone_cut

ACCENT = '#97523b'
ROUTE = '#9f4938'
APPROACH = '#426d72'
CUT = '#e3d4bf'
BG = '#faf7f0'
EW_SECTION = np.asarray([[1,0,0,0],[0,0,1,0],[0,-1,0,0],[0,0,0,1]])


def save(plate, out, name):
    plate.save(out/f'v10.9d-{name}.webp', quality=91, method=6)


def labels(draw, items, transform, anchor_x):
    for x, z, y, label in items:
        point = transform(x, z)
        elbow_x = anchor_x-19 if anchor_x > point[0] else anchor_x+15
        draw.line([point,(elbow_x,y),(anchor_x,y)], fill=ACCENT, width=2)
        draw.ellipse((point[0]-4,point[1]-4,point[0]+4,point[1]+4),fill=ACCENT)
        left = anchor_x+11 if anchor_x > point[0] else anchor_x-11
        draw.text((left,y),label,font=font(17),fill=INK,anchor='lm' if left > anchor_x else 'rm')


def elevation(parts, out):
    image=Image.new('RGB',(1500,1050),PAPER)
    d=ImageDraw.Draw(image)
    title(d,'South doorway elevation','H1 · five mitred bands · approved v10.9c feet and engaged outer stambhas')
    origin=np.array([749.,564.])
    datum=9.74
    ppu=89
    w,h=568,850
    panel=canvas(parts,(0,-1,0),(w,h),ppu,(0,-19.2,datum))
    image.paste(panel,(round(origin[0]-w/2),round(origin[1]-h/2)))
    transform=lambda x,z:tuple(origin+np.array([x,datum-z])*ppu)
    for j in range(1,6):
        x=1.305+(j-.5)*.249
        d.line([(transform(x,7.2)[0],807),(1021+34*(j-1),882)],fill=ACCENT,width=1)
        d.text((1021+34*(j-1),897),str(j),font=font(17,weight='bold'),anchor='mm',fill=ACCENT)
    labels(d, [
        (2.50,14.08,195,'Retained bhadra cap'),
        (1.54,13.75,256,'Setback receiving courses'),
        (1.84,12.19,341,'Upper recessed panels'),
        (1.76,11.59,401,'Foliate lintel frieze'),
        (.31,10.63,473,'Unfigured lalāṭabimba'),
        (1.32,10.278,549,'Carved head ≈ 10.278 m'),
        (2.62,9.55,621,'Retained outer stambha'),
    ], transform, 1072)
    labels(d, [
        (-1.65,8.97,542,'Recessed vertical registers'),
        (-1.91,8.10,624,'Principal foliate band'),
        (-1.44,5.93,854,'Accepted jamb feet'),
        (-2.08,5.35,918,'Dressed threshold flanks'),
    ], transform, 416)
    start=transform(-1.30,6.55);end=transform(1.30,6.55)
    pale=ACCENT
    d.line([start,end], fill=pale,width=2)
    for x in (start[0],end[0]):
        d.line([(x,start[1]-8),(x,start[1]+8)],fill=pale,width=2)
    d.text(((start[0]+end[0])/2,start[1]+16),'2.600 m clear test strip',font=font(16),fill=pale,anchor='mt')
    d.line([(72,985),(72+2*ppu,985)], fill=INK, width=2)
    for x in (72, 72+2*ppu):
        d.line([(x,979),(x,991)],fill=INK,width=2)
    d.text((72+ppu,996),'2 m',fill=MUTED,font=font(16),anchor='mt')
    d.text((437,1006),'Bands 1–5 from the aperture outward · both sides are mirrored',font=font(17),fill=MUTED)
    save(image,out,'annotated-elevation')


def polygons(draw, geom, pos, fill, outline=None):
    if geom.geom_type == 'Polygon':
        draw.polygon([pos(*p) for p in geom.exterior.coords], fill=fill, outline=outline)
        for hole in geom.interiors:
            draw.polygon([pos(*p) for p in hole.coords], fill=BG, outline=outline)
    elif hasattr(geom,'geoms'):
        for piece in geom.geoms:
            polygons(draw,piece,pos,fill,outline)


def arrow(draw, start, end, color):
    a,b=np.asarray(start),np.asarray(end)
    direction=(b-a)/np.linalg.norm(b-a)
    normal=np.array([-direction[1],direction[0]])
    tail=b-11*direction
    draw.line([tuple(a),tuple(tail)],fill=color,width=3)
    draw.polygon([tuple(b),tuple(tail+5*normal),tuple(tail-5*normal)],fill=color)


def cut(meshes, parent, limits):
    solid, revised = [], []
    for name, mesh in meshes.items():
        # Adjacent structural bodies have coincident section edges. Cut them
        # separately so polygonization retains every stair and wall course.
        parts = mesh.split(only_watertight=True) if name.startswith('access_') else [mesh.copy()]
        section = [stone_cut(Slice(body.apply_transform(parent)),.001)[0].intersection(limits)
                   for body in parts]
        (revised if name.startswith('south_') else solid).extend(section)
    return union_all(solid,grid_size=1e-7), union_all(revised,grid_size=1e-7)


def access_plans(scene, meshes, out):
    image=Image.new('RGB',(1540,1210),PAPER)
    d=ImageDraw.Draw(image)
    title(d,'Terrace access and sanctum access','Same H1 geometry in both readings · routes remain under architectural review')
    aperture=7.640
    structure = {
        name:mesh for name,mesh in candidates(scene,np.asarray([[-30,-30,aperture-.005],[30,30,aperture+.005]])).items()
        if name.startswith(('access_base_','access_facade_','portal_')) and '_figures_' not in name
    }
    stair_meshes = stones(scene,[f'access_stair_{i}' for i in range(4)])
    outlines = [union_all([box(*body.bounds[0,:2],*body.bounds[1,:2])
                           for body in mesh.split(only_watertight=True)])
                for mesh in stair_meshes.values()]
    plan=union_all([stone_cut(Slice(m),aperture)[0] for m in structure.values()],grid_size=1e-7)
    plan=plan.union(union_all([stone_cut(Slice(m),aperture)[0] for n,m in meshes.items()
                              if n.startswith('south_complete_band_')],grid_size=1e-7))
    south_north = cut(meshes,NORTH_SECTION,box(-28.3,0,28.3,15.0))
    west_east = cut(meshes,EW_SECTION,box(-28.3,0,28.3,15.0))
    for index,(left,heading) in enumerate([(52,'A · One principal sanctum entrance'),(796,'B · Multiple cardinal passages')]):
        d.rectangle((left,140,left+690,641),fill=BG,outline=LINE)
        d.text((left+20,156),heading,font=font(27,serif=True),fill=INK)
        d.text((left+21,193),'Horizontal cut at 7.640 m · route overlay',font=font(16),fill=MUTED)
        pos=lambda x,y:(left+344+x*6.57,423-y*6.57)
        for outline in outlines:
            polygons(d,outline,pos,'#eae1d2',LINE)
        polygons(d,plan,pos,CUT,'#6e5c47')
        circle=[pos(-25.5,25.5),pos(25.5,-25.5)]
        d.rectangle((*circle[0],*circle[1]),outline=LINE)
        for axis,short in [((0,1),'N'),((1,0),'E'),((0,-1),'S'),((-1,0),'W')]:
            a=np.asarray(axis)
            arrow(d,pos(*(a*29)),pos(*(a*21)),APPROACH)
            label=pos(*(a*30.7))
            alignment='rm' if short=='W' else 'lm' if short=='E' else 'mm'
            d.text(label,short,font=font(16,weight='bold'),fill=INK,anchor=alignment)
            if index or short=='S':
                arrow(d,pos(*(a*17)),pos(*(a*4.2)),ROUTE)
        d.text((left+14,596),'West stair retained',font=font(16),fill=APPROACH)
        note='South principal route trial' if index==0 else 'Four through routes in this trial'
        d.text((left+671,619),note,font=font(16),fill=MUTED,anchor='ra')
        for row,(name,cuts) in enumerate([('South ← S–N axis → North',south_north),('West ← W–E axis → East',west_east)]):
            top=660+row*210
            d.rectangle((left,top,left+690,top+194),fill=BG,outline=LINE)
            d.text((left+19,top+12),name,font=font(18,weight='bold'),fill=INK)
            section=lambda q,z:(left+344+q*11.35,top+168-z*8.35)
            polygons(d,cuts[0],section,CUT,'#735c49')
            polygons(d,cuts[1],section,'#d6a18a',ACCENT)
            for sign in (-1,1):
                arrow(d,section(sign*28.8,2.2),section(sign*21.4,4.3),APPROACH)
                if index or (row==0 and sign<0):
                    arrow(d,section(sign*19.1,6.45),section(sign*3.1,6.45),ROUTE)
            d.line([section(-25,5.14),section(25,5.14)],fill='#b2a08b')
            d.text((left+19,top+176),'Axial section through retained stairs, wall and sanctum void',font=font(14),fill=MUTED)
    d.text((57,1092),'Terrace approach',font=font(17,weight='bold'),fill=APPROACH)
    d.text((254,1092),'Sanctum route under study',font=font(17,weight='bold'),fill=ROUTE)
    d.text((579,1092),'Unmarked openings remain present with route assignment unresolved.',font=font(17),fill=MUTED)
    d.text((57,1128),'Excavation records seven southern steps. The model has five lower and thirteen upper risers with a 0.70 m landing.',
           font=font(17),fill=INK)
    d.text((57,1163),'The west stair remains a project constraint. The original west connection to the sanctum is unresolved.',
           font=font(17),fill=INK)
    save(image,out,'access-hypotheses')


def doorway_section(meshes, out):
    image=Image.new('RGB',(1500,911),PAPER)
    d=ImageDraw.Draw(image)
    title(d,'South stair, doorway and passage','H1 · true sections through exported solids · native metres above model datum')
    center, profile = cut(meshes,NORTH_SECTION,box(-28.30,0,-1.5,14.38))
    d.rectangle((61,137,1439,530),fill=BG,outline=LINE)
    pos=lambda y,z:(83+(y+28.3)*48.5,504-z*23.1)
    polygons(d,center,pos,CUT,'#705f4c')
    polygons(d,profile,pos,'#d6a18a',ACCENT)
    d.line([pos(-19.9,8.35),pos(-7.08,8.35)],fill=APPROACH,width=2)
    for y,z,label,tx,ty in [
        (-26.66,1.14,'5 modelled lower risers',80,405),
        (-25.14,1.43,'0.70 m landing',144,352),
        (-22.65,3.14,'13 modelled upper risers',246,309),
        (-19.98,5.14,'Terrace / platform 5.140 m',265,267),
        (-19.14,10.278,'Carved head ≈ 10.278 m',191,207),
        (-13.9,11.305,'Structural slot datum 11.305 m',925,174),
        (-19.07,5.403,'Retained sill top 5.4025 m',558,407),
        (-7.0,8.35,'Sanctum opening',1141,275),
    ]:
        point=pos(y,z)
        d.line([point,(tx,ty+10)],fill=ACCENT,width=1)
        d.ellipse((point[0]-3,point[1]-3,point[0]+3,point[1]+3),fill=ACCENT)
        d.text((tx,ty),label,font=font(16),fill=INK)
    d.text((80,512),'South axial section · 1 mm off the centreline · vertical scale compressed',font=font(15),fill=MUTED)
    d.text((63,559),'Horizontal sections · same radial extent and scale',font=font(23,serif=True),fill=INK)
    names=[(5.35,'Threshold flanks below the tread'),(8.35,'Open passage and jamb bands'),(10.39,'Stone at the carved head')]
    xt=np.asarray([[-2.97,-20.12],[2.97,-6.90]])
    world=box(*xt[0],*xt[1])
    for i,(z,label) in enumerate(names):
        left=61+461*i
        d.rectangle((left,598,left+433,834),fill=BG,outline=LINE)
        d.text((left+10,610),f'{z:.2f} m · {label}',font=font(16),fill=INK)
        pos2=lambda x,y:(left+15+(y+20.12)*30.3,737-x*23.2)
        clear=box(-1.30,-20.12,1.30,-6.90)
        polygons(d,clear,pos2,'#edeade')
        ret=[]; revised=[]
        for name,mesh in meshes.items():
            if mesh.bounds[0,2] < z < mesh.bounds[1,2]:
                piece=stone_cut(Slice(mesh),z)[0].intersection(world)
                (revised if name.startswith('south_') else ret).append(piece)
        polygons(d,union_all(ret,grid_size=1e-7),pos2,CUT,'#705f4c')
        polygons(d,union_all(revised,grid_size=1e-7),pos2,'#d6a18a',ACCENT)
        d.text((left+14,811),'Outside',font=font(14),fill=MUTED)
        d.text((left+417,811),'Sanctum',font=font(14),fill=MUTED,anchor='ra')
    d.text((69,863),'Pale corridor denotes the 2.600 m test strip. Terracotta denotes the study facing and threshold dressings.',
           font=font(17),fill=MUTED)
    save(image,out,'doorway-sections')


def matched_renders(out):
    variants = ('approved-feet','complete-surround')
    shots = out/'browser'
    for material, label in [('clay','Architectural clay'),('weathered','Weathered sandstone')]:
        for kind, view1,view2,sub in [
            ('closeups','shrineFront','shrineOblique','South doorway'),
            ('context','templeFront','templeOblique','Full H1 context'),
        ]:
            size=(543,527)
            image=Image.new('RGB',(1250,1310),PAPER)
            d=ImageDraw.Draw(image)
            title(d,sub,label+' · retained v10.8d H1 with approved jamb feet · matched cameras and lighting')
            for i, variant in enumerate(variants):
                x=56+593*i
                d.text((x,134),('v10.9c · approved jamb feet','v10.9d · complete surround')[i],font=font(24,serif=True),fill=INK)
                for j,view in enumerate((view1,view2)):
                    y=171+556*j
                    photo=Image.open(shots/f'{variant}-{material}-{view}.png').convert('RGB')
                    image.paste(ImageOps.contain(photo,size,Image.Resampling.LANCZOS),(x,y))
                    d.rectangle((x,y,x+size[0]-1,y+size[1]-1),outline=LINE)
                    d.rectangle((x+10,y+10,x+98,y+38),fill=PAPER)
                    d.text((x+14,y+14), 'Frontal' if j==0 else 'Oblique',font=font(15,weight='bold'),fill=INK)
            save(image,out,f'{kind}-{material}')
    pair=Image.new('RGB',(1470,850),PAPER)
    d=ImageDraw.Draw(pair)
    title(d,'Doorway head and receiving courses','H1 · identical oblique views · accepted feet on both render inputs')
    for i,(mat,label) in enumerate([('clay','Architectural clay'),('weathered','Weathered sandstone')]):
        x=52+705*i
        photo=Image.open(shots/f'complete-surround-{mat}-headOblique.png').convert('RGB')
        d.text((x,133),label,font=font(23,serif=True),fill=INK)
        pair.paste(ImageOps.contain(photo,(664,643),Image.Resampling.LANCZOS),(x,172))
    save(pair,out,'head-detail')


def technical(h1, feet_path, out):
    audit=json.loads((out/'south-complete-entrance-audit.json').read_text())
    insertion=out/'south-complete-surround.glb'
    for path, field in [(h1,'source_full_h1_sha256'),(feet_path,'approved_jamb_feet_sha256'),
                        (insertion,'isolated_surround_sha256')]:
        assert mesh_sha(path)==audit[field]
    source=tm.load(h1,force='scene',process=False)
    feet=stones(tm.load(feet_path,force='scene',process=False),audit['preserved_feet_nodes'])
    insert=stones(tm.load(insertion,force='scene',process=False),audit['parts'])
    removed=set(FEET_REMOVED+TRIM_REMOVED)
    portal,_=assembly(source,'south')
    portal={name:m for name,m in portal.items() if name not in removed and
            (name.startswith('portal_0_') or name in ('access_facade_0','bhadra_portal_cap_0','access_stair_0',
                                                      'access_cheek_0','bhadra_sill_courses_0'))}
    elevation({**portal,**feet,**insert},out)
    axes = candidates(source,np.asarray([[-28.40,-28.40,-.005],[28.4,28.4,14.4]]),omit=removed)
    axes = {k:m for k,m in axes.items() if '_figures_' not in k and
            (k.startswith(('access_', 'portal_')) or k.startswith('bhadra_portal_cap'))}
    meshes={**axes,**feet,**insert}
    doorway_section(meshes,out)
    access_plans(source,meshes,out)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('full_h1',type=Path)
    parser.add_argument('approved_feet',type=Path)
    parser.add_argument('output',type=Path)
    parser.add_argument('--browser-plates',action='store_true')
    args=parser.parse_args()
    if args.browser_plates:
        matched_renders(args.output)
    else:
        technical(args.full_h1,args.approved_feet,args.output)


if __name__=='__main__':
    main()
