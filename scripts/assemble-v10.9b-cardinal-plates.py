"""Lay out matched west cardinal renders and draw sections of the verified export."""
import argparse
import json
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.patches import Polygon as Patch
from PIL import Image, ImageDraw, ImageFont
from shapely.geometry import shape

PAPER = '#f5efe4'
INK = '#362b21'
MUTED = '#6e5a48'


def sheet(captures, output, scale):
    cell=(363,352)
    margin, gap = 30, 16
    page = Image.new('RGB',(2*margin+4*cell[0]+3*gap,913),PAPER)
    d=ImageDraw.Draw(page)
    rich=ImageFont.load_default(size=33)
    label=ImageFont.load_default(size=19)
    note=ImageFont.load_default(size=16)
    d.text((margin,26), 'West cardinal bhadra · '+('complete H1' if scale=='temple' else 'niche and mouldings'),
           fill=INK,font=rich)
    d.text((margin,70),'v10.8d reference and continuous-storey refinement · identical orthographic cameras',
           fill=MUTED,font=label)
    for row, (surface,surface_label) in enumerate((('clay','Architectural clay'),
                                                  ('weathered','Weathered sandstone · oblique daylight'))):
        y=145+374*row
        d.text((margin,y-21),surface_label,fill=MUTED,font=note)
        for col,(angle,version,label_text) in enumerate((
            ('Front','released','West elevation · released'), ('Front','continuous-storey','West elevation · study'),
            ('Oblique','released','Southwest oblique · released'),('Oblique','continuous-storey','Southwest oblique · study'),
        )):
            x=margin+col*(cell[0]+gap)
            im=Image.open(captures/f'{version}-{surface}-{scale}{angle}.png').convert('RGB')
            page.paste(im.resize(cell,Image.Resampling.LANCZOS),(x,y))
            d.rectangle((x,y,x+cell[0],y+cell[1]),outline='#bda996')
            if row==0:
                d.rectangle((x+6,y+5,x+255,y+31),fill=PAPER)
                d.text((x+13,y+8),label_text,fill=INK,font=note)
    page.save(output,optimize=True)


def plot_shape(ax, description, color, edge='#807462'):
    polygon=shape(description)
    shapes=list(polygon.geoms) if hasattr(polygon,'geoms') else [polygon]
    for part in shapes:
        if part.geom_type=='Polygon' and not part.is_empty:
            ax.add_patch(Patch(part.exterior.coords,closed=True,facecolor=color,edgecolor=edge,lw=.6))
            for interior in part.interiors:
                ax.add_patch(Patch(interior.coords,closed=True,facecolor=PAPER,edgecolor=edge,lw=.5))


def tint(name):
    if name in ('cornice','access_wall_shell_openings','bhadra_niche_backing_3'):
        return '#b6aea0'
    return '#a97d56' if name=='lining' else '#c79a72'


def draw_sections(report,out):
    recess=report['air']
    figure=plt.figure(figsize=(13.5,8.7),facecolor=PAPER,layout='constrained')
    grid=figure.add_gridspec(3,2,width_ratios=(2.45,1))
    for index, sample in enumerate(recess['outline_examples']):
        ax=figure.add_subplot(grid[index,0])
        for name,data in sample['section_stone'].items():
            plot_shape(ax,data,tint(name))
        plot_shape(ax,sample['connected_air'],'#a7cbd1','#437583')
        ax.axhline(-recess['mouth_reference_outward_m'],color='#437583',lw=1,ls=':')
        ax.set(xlim=(-1.8,1.8),ylim=(-18.34,-17.47),aspect='equal',ylabel='Local Y (m)',
               title=f"Jamb section at z = {sample['z_m']:.3f} m")
        if index==2:
            ax.set_xlabel('Local transverse offset (m)')
    ax=figure.add_subplot(grid[:,1])
    for name,data in report['axial_section_radial_height_m'].items():
        plot_shape(ax,data,tint(name))
    sill,head=recess['opening_z_m']
    mouth=recess['mouth_reference_outward_m']
    back=mouth-recess['axis_depth_range_m'][0]
    ax.add_patch(Patch(((back,sill),(mouth,sill),(mouth,head),(back,head)),
                       closed=True,facecolor='#a7cbd1',edgecolor='#437583',lw=.8))
    ax.axvline(mouth,color='#437583',lw=1,ls=':')
    ax.set(xlim=(17.46,18.34),ylim=(15.94,20.12),aspect='equal',title='Axial section',
           ylabel='Elevation (m)',xlabel='Outward radius (m)')
    figure.suptitle('Devakoṣṭha cavity in the approved H1 wall',color=INK,fontsize=20)
    figure.legend([Patch(((0,0),(1,0),(1,1)),color=color) for color in ('#a7cbd1','#c79a72','#b6aea0')],
                  ['Connected air inside mouth','New stone','Retained stone'],
                  loc='outside lower center',ncols=3,frameon=False)
    for axis in figure.axes:
        axis.set_facecolor(PAPER)
    figure.savefig(out,dpi=145,facecolor=PAPER)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path)
    args=parser.parse_args()
    for subject in ('temple','shrine'):
        sheet(args.output/'captures',args.output/f'cardinal-{subject}.png',subject)
    audit=json.loads((args.output/'devakostha-audit.json').read_text())
    draw_sections(audit,args.output/'cardinal-sections.png')


if __name__=='__main__':
    main()
