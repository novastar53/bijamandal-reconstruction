"""Assemble the consolidated geometry audit, planned course drawing and matched renders."""
import argparse
import gzip
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image

from render_v11_0c_review_plates import INK, PAPER, masks, plate

BED='#9a563a'
HEAD='#267875'
RULE='#dbcdbe'


def save(fig,path):
    fig.savefig(path,dpi=150,pil_kwargs={'quality':91,'method':6})
    plt.close(fig)


def course_drawing(root):
    fig,axs=plt.subplots(1,3,figsize=(12,7.4),sharey=True,facecolor=PAPER)
    fig.subplots_adjust(top=.79,bottom=.115,left=.07,right=.975,wspace=.15)
    fig.text(.067,.934,'Proposed tower backing courses',fontsize=22,weight='bold',color=INK)
    fig.text(.067,.882,'One quadrant of each reconstruction. The same rule follows the exposed fields on all four sides.',
             fontsize=10.5,color=INK)
    for h,ax in zip(['h1','h2','h3'],axs):
        record=json.loads((root/f'course-schedule-{h}.json').read_text())
        ax.set_facecolor(PAPER)
        ax.set(title=h.upper(),xlim=(0,90),ylim=(22,76),
               xlabel='Southeast quadrant angle')
        ax.set_xticks([0,22.5,45,67.5,90])
        ax.set_xticklabels(['S','22.5°','45°','67.5°','E'],fontsize=8)
        for z in record['tower_datums_m']:
            ax.axhline(z,color=RULE,lw=.8)
        for row in record['planned_seams']:
            if row['quadrant']!='SE':
                continue
            s=row['seam']
            xy=np.asarray(row['xy'])+np.array([s['u0'],s['u1']])[:,None]*row['tangent']
            theta=np.degrees(np.arctan2(xy[:,0],-xy[:,1]))
            if s['kind']=='bed':
                ax.plot(theta,[(s['z0']+s['z1'])/2]*2,color=BED,lw=1.1)
            else:
                ax.plot([theta.mean()]*2,[s['z0'],s['z1']],color=HEAD,lw=.85)
        for spine in ax.spines.values():
            spine.set_color(RULE)
    axs[0].set_ylabel('Elevation (m)')
    fig.text(.07,.043,'Bed runs',color=BED,fontsize=9)
    fig.text(.18,.043,'Head joints',color=HEAD,fontsize=9)
    fig.text(.30,.043,'Horizontal guide lines mark bhūmi datums. Breaks reserve carved fields, seats and short returns.',
             color=INK,fontsize=9)
    save(fig,root/'v11.0f-tower-course-drawing.webp')


def sections(root):
    fig,axs=plt.subplots(2,3,figsize=(12,7.4),facecolor=PAPER)
    fig.subplots_adjust(top=.80,bottom=.12,left=.07,right=.97,hspace=.58,wspace=.36)
    fig.text(.07,.939,'Measured backing joints and terminations',fontsize=21,weight='bold',color=INK)
    fig.text(.07,.886,'Reopened local-coordinate positions. The V profile is provisional.',fontsize=11,color=INK)
    for row,(h,tier) in enumerate([('h1',1),('h3',9)]):
        with gzip.open(root/f'tower-joint-sections-full-{h}.json.gz','rt') as f:
            seams=json.load(f)['seams']
        current=[s for s in seams if s['bhumi']==tier and s['quadrant']=='SE']
        bed=next(s for s in current if s['kind']=='bed')
        head=next(s for s in current if s['kind']=='head')
        for ax in axs[row]:
            ax.set_facecolor(PAPER); ax.grid(color=RULE,lw=.5)
            ax.tick_params(labelsize=8)
            for spine in ax.spines.values():
                spine.set_color(RULE)
        for item,idx,color,caption in [(bed,3,BED,'Full bed'),(head,1,HEAD,'Half head fade')]:
            s=item['stations'][idx]
            offsets=np.asarray(s['sample_uv_m'])[:,1 if item['kind']=='bed' else 0]
            axs[row,0].plot((offsets-offsets[3])*1000,s['recess_mm'],'.-',color=color,label=caption)
        axs[row,0].set(title=f'{h.upper()} · bhūmi {tier}',xlabel='Across seam (mm)',ylabel='Recess (mm)',ylim=(-.15,4.55))
        axs[row,0].legend(fontsize=7,frameon=False)
        for j,item in enumerate([head,bed],1):
            s=item['stations']
            distance=np.array([r['along_m'] for r in s])
            x=(distance-distance[0])*1000
            depth=[r['recess_mm'][3] for r in s]
            fade=38 if j==1 else 46
            axs[row,j].plot(x,depth,'.-',color=HEAD if j==1 else BED)
            axs[row,j].axvspan(0,fade,color=BED,alpha=.13)
            axs[row,j].axvspan(x[-1]-fade,x[-1],color=BED,alpha=.13)
            axs[row,j].set(title=f"{item['id']} · {fade} mm fades",xlabel='Along joint (mm)',ylabel='Recess (mm)',ylim=(-.15,4.55))
    save(fig,root/'v11.0f-tower-joint-sections.webp')


def context(root,report):
    captures=root/'captures'
    def pair(view,material='clay',lighting='diffuse'):
        return [captures/f'{view}-{material}-{lighting}-{state}.png' for state in ('retained','jointed')]
    def figure(path,title,rows,crop=False):
        if crop:
            images=[p for _,paths in rows for p in paths]
            y,x=np.nonzero(np.logical_or.reduce([masks(p) for p in images]))
            out=root/'plate-crops';out.mkdir(exist_ok=True)
            shape=masks(images[0]).shape
            bounds=(max(0,int(x.min())-22),max(0,int(y.min())-22),
                    min(shape[1],int(x.max())+22),min(shape[0],int(y.max())+22))
            for file in images:
                with Image.open(file) as original:
                    original.crop(bounds).save(out/file.name)
            rows=[(label,[out/p.name for p in images]) for label,images in rows]
        plate(root/path,title,'Approved base and wall at left · consolidated masonry at right · matched cameras.',
              rows,width=590,height=372)
    for view,title in [('elevation','Matched complete elevations'),('oblique','Matched complete obliques')]:
        figure(f'v11.0f-masonry-{view}s.webp',title,[(h.upper(),pair(h+'-'+view)) for h in ['h1','h2','h3']],crop=True)
    figure('v11.0f-masonry-details.webp','Lower, middle and upper tower masonry',[
        ('H1 lower tower · weathered sandstone',pair('h1-lower','weathered')),
        ('H1 cardinal backing · raking daylight',pair('h1-cardinal','weathered','rake')),
        ('H2 middle tower · raking daylight',pair('h2-middle','weathered','rake')),
        ('H3 upper tower · weathered sandstone',pair('h3-upper','weathered')),
    ])
    figure('v11.0f-masonry-joints.webp','Head and bed joints at backing returns',[
        ('H1 · Tier 1 · head SE-H01-26',pair('h1-joints','weathered','rake')),
        ('H2 · Tier 5 · head SE-H05-31',pair('h2-joints','weathered','rake')),
        ('H3 · Tier 9 · head SE-H09-31',pair('h3-joints','weathered','rake')),
    ])
    silhouette=[]
    for before in report['observations']:
        if before['variant']!='retained':
            continue
        paths=pair(before['view'],before['material'],before['lighting'])
        a,b=(masks(x) for x in paths)
        silhouette.append({'view':before['view'],'material':before['material'],'lighting':before['lighting'],
           'changed_mask_pixels':int((a^b).sum()),'foreground_pixels':int((a|b).sum()),'heights_m':before['bounds'][1][1]})
    return silhouette


def main(root):
    browser=json.loads((root/'masonry-browser.json').read_text())
    course_drawing(root)
    sections(root)
    comparison=context(root,browser)
    buffers=[{'view':row['view'],'variant':row['variant'],'bounds':row['bounds'],
              'triangles':row['triangles'],'draw_calls':row['calls'],
              'tracked_geometry_buffer_bytes':row['bufferBytes']}
             for row in browser['observations'] if row['view'].endswith('-elevation')]
    (root/'masonry-screen-checks.json').write_text(json.dumps({
        'browser':browser['browser'],'viewport':browser['viewport'],
        'adapter':browser['observations'][0]['adapter'],
        'matched_frames':len(browser['observations']),'silhouette_masks':comparison,
        'elevation_draws':buffers,
        'candidate_LOD_browser_checks':browser['lodTrials'],
    },indent=2)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('study',type=Path)
    main(p.parse_args().study)
