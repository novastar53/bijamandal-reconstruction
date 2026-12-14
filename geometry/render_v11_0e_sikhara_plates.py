"""Render a measured tower elevation, sections and matched trial views."""
import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image

from render_v11_0c_review_plates import INK, PAPER, masks, plate

BED='#974f35'
HEAD='#23706b'
RULE='#dbcfc2'


def save(fig,path):
    fig.savefig(path,dpi=150,pil_kwargs={'quality':91,'method':6})
    plt.close(fig)


def elevation(root,data):
    path=root/'captures/band-elevation-clay-diffuse-jointed.png'
    rgb=np.array(Image.open(path).convert('RGB'))
    h,w=rgb.shape[:2]
    # Orthographic image bounds from the recorded camera and the viewer's 36° field of view.
    half=38*np.tan(np.deg2rad(18))
    limits=(4.6-half*w/h,4.6+half*w/h,29-half,29+half)
    fig,ax=plt.subplots(figsize=(12,6.1),facecolor=PAPER)
    fig.subplots_adjust(top=.82,bottom=.12,left=.10,right=.965)
    ax.set_facecolor(PAPER)
    ax.imshow(rgb,extent=limits)
    ax.set(xlim=(-.5,19.3),ylim=(22.4,35.7),xlabel='Native east coordinate (m)',ylabel='Elevation (m)')
    for spine in ax.spines.values():
        spine.set_color(RULE)
    fig.text(.071,.93,'First two bhūmis · H1 masonry study',fontsize=21,weight='bold',color=INK)
    fig.text(.071,.873,'Six proposed joints on plain backing. Carved units and receiving courses are retained.',fontsize=11,color=INK)
    for height,description in zip(data['tier_datums_m'],['First bhūmi seat','First to second bhūmi','Second bhūmi top']):
        ax.hlines(height,-.35,15.1,color='#6f5a47',linestyles='dashed',lw=1)
        ax.text(14.7,height,description+'\n'+f'{height:.3f} m',va='center',fontsize=8,color=INK,
                bbox={'facecolor':PAPER,'edgecolor':'none','pad':3.0})
    for trial in data['trials'].values():
        for seam in trial['seams']:
            j=trial['sections'][seam['label']][3]['sample_positions_native_m'][3]
            color=BED if seam['kind']=='bed' else HEAD
            ax.scatter(j[0],j[2],c=color,s=20,zorder=4,edgecolors=PAPER,lw=.5)
        j=trial['sections'][trial['seams'][0]['label']][3]['sample_positions_native_m'][3]
        ax.annotate('Proposed backing joints',xy=(j[0],j[2]),xytext=(-.25,j[2]+.36),color=INK,fontsize=8,
                    arrowprops={'arrowstyle':'-','lw':.6,'color':BED},
                    bbox={'facecolor':PAPER,'edgecolor':'none','pad':2})
    save(fig,root/'v11.0e-sikhara-elevation.webp')


def sections(root,record):
    fig,axs=plt.subplots(2,3,figsize=(12,7.3),facecolor=PAPER)
    fig.subplots_adjust(top=.80,bottom=.11,wspace=.36,hspace=.55,left=.07,right=.975)
    fig.text(.069,.936,'Measured tower seams and adjacent returns',fontsize=21,weight='bold',color=INK)
    fig.text(.069,.885,'Sections from the reopened study meshes. Joint widths and depths are provisional.',fontsize=11,color=INK)
    for row,(label,trial) in enumerate(record['trials'].items()):
        for ax in axs[row]:
            ax.set_facecolor(PAPER); ax.grid(color=RULE,linewidth=.5)
            ax.tick_params(labelsize=8,colors=INK)
            for spine in ax.spines.values():
                spine.set_color(RULE)
        bed,head,_=trial['seams']
        forms=trial['sections']
        full=forms[bed['label']][3]
        half=forms[head['label']][1]
        end=forms[head['label']][0]
        for section,color,name in [(full,BED,'Full bed'),(half,HEAD,'Half head fade'),(end,'#796b5e','Head start')]:
            axs[row,0].plot(section['section_offsets_mm'],section['measured_recess_mm'],
                            color=color,marker='.',label=name)
        axs[row,0].set(title=f"Bhūmi {row+1} · cross section",xlabel='Across seam (mm)',ylabel='Recess (mm)',ylim=(-.2,4.6))
        if row==0:
            axs[row,0].legend(loc='upper left',fontsize=7,frameon=False)
        sequence=forms[head['label']]
        along=(np.array([r['along_m'] for r in sequence])-head['z0'])*1000
        depth=[r['measured_recess_mm'][3] for r in sequence]
        axs[row,1].plot(along,depth,color=HEAD,marker='.')
        axs[row,1].axvspan(0,38,color=BED,alpha=.19)
        axs[row,1].axvspan(along[-1]-38,along[-1],color=BED,alpha=.19)
        axs[row,1].set(title=f"{head['label']} · 38 mm fades",xlabel='Above joint start (mm)',ylabel='Recess (mm)',ylim=(-.2,4.6))
        return_trace=trial['adjacent_ratha_return_trace']
        axs[row,2].plot([r['surface_arc_offset_m'] for r in return_trace],
                        [r['local_tangent_deflection_deg'] for r in return_trace],'.-',color=HEAD)
        axs[row,2].axvspan(bed['u0'],bed['u1'],color=BED,alpha=.19)
        axs[row,2].set(title='Ratha return, plan',xlabel='Distance along backing (m)',ylabel='Turn from local face (°)')
    save(fig,root/'v11.0e-sikhara-sections.webp')


def picture_pairs(root):
    base=root/'captures'
    folder=root/'plate-crops'
    folder.mkdir(exist_ok=True)
    def pair(view,material='weathered',lighting='diffuse',trim=False):
        paths=[base/f'{view}-{material}-{lighting}-{state}.png' for state in ('retained','jointed')]
        if not trim:
            return paths
        union=np.logical_or.reduce([masks(file) for file in paths])
        y,x=np.nonzero(union)
        box=(max(0,int(x.min())-24),max(0,int(y.min())-24),
             min(union.shape[1],int(x.max())+24),min(union.shape[0],int(y.max())+24))
        for file in paths:
            with Image.open(file) as source:
                source.crop(box).save(folder/file.name)
        return [folder/file.name for file in paths]
    text='Approved surfaces at left · H1 joint trial at right · matched scale and lighting'
    plate(root/'v11.0e-sikhara-context.webp','Tower masonry · H1 context',text,[
        ('Full temple in diffuse daylight',pair('full',trim=True)),
        ('Southeast tower and cardinal interface',pair('southeast')),
        ('Lower tower in raking daylight',pair('southeast',lighting='rake'))],width=600,height=379)
    plate(root/'v11.0e-sikhara-components.webp','Backing and complete carved units',text,[
        ('First-tier backing, sectional crop',pair('bhumi-1')),
        ('Second-tier backing, sectional crop',pair('bhumi-2')),
        ('First-tier principal and embedded roofs',pair('carved-bhumi-1',trim=True)),
        ('Second-tier assemblies and their supports',pair('carved-bhumi-2',trim=True))],
        width=570,height=350)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('output',type=Path)
    root=p.parse_args().output
    record=json.loads((root/'sikhara-study.json').read_text())
    elevation(root,record)
    sections(root,record)
    picture_pairs(root)
