"""Measure the stair and terrace supports separately from facing masonry."""
import argparse
import json
from itertools import pairwise
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from shapely.geometry import box
import trimesh as tm

from study_v11_0a_masonry import Slice, ledger, mesh_sha, placed_mesh, stone_cut
from study_v11_0b_masonry import polygons


def section(scene, name, height):
    return stone_cut(Slice(placed_mesh(scene,name)),height)[0]


def measure(source,output):
    expected=ledger('v10.9e','export-full-h1.json')['sha256']
    assert mesh_sha(source)==expected
    full=tm.load(source,force='scene',process=False)
    stairs={}
    for index,orientation in enumerate(('south','east','north','west')):
        node=f'access_stair_{index}'
        mesh=placed_mesh(full,node)
        flight=mesh.split()
        stairs[orientation]={
            'node':node,'closed_tread_and_landing_solids':len(flight),
            'distinct_riser_and_landing_heights_m':np.unique(np.round(mesh.vertices[:,2],5)).tolist(),
            'bounds_m':mesh.bounds.tolist(),'terminal_approach_datum_m':float(mesh.bounds[1,2]),
        }
    jagati=section(full,'access_base_jagati',1.4298)
    above=section(full,'access_base_jadyakumbha',1.4302)
    flags=jagati.difference(above)
    study=box(8.2,-23.5,12.8,-21.2)
    # Study the unfigured south terrace only where its original support is solid.
    candidate=flags.intersection(study)
    assert candidate.area>1.
    result={'approved_source_sha256':expected,'stairs':stairs,'terrace_datum_m':1.43,
        'platform_area_at_lower_section_m2':jagati.area,'covered_area_at_upper_section_m2':above.area,
        'exposed_rim_terrace_at_interface_m2':flags.area,
        'flat_south_paving_study_zone_m2':candidate.area,
        'status':'Separate evidence and support-plane study. No tread or paving grooves in the complete base export.'}
    (output/'tread-and-paving-support.json').write_text(json.dumps(result,indent=2)+'\n')

    paper='#f7f2e8'
    ink='#352d26'
    fill='#d9c4a9'
    marked='#9e583d'
    fig,(stair,deck)=plt.subplots(1,2,figsize=(12,5.9),facecolor=paper,layout='constrained')
    fig.suptitle('Stair treads and terrace paving · independent support studies',fontsize=16,color=ink,weight='bold')
    south=placed_mesh(full,'access_stair_0')
    flights=sorted([m.bounds for m in south.split()],key=lambda bounds:bounds[0,1])
    for lo,hi in flights:
        stair.plot([lo[1],hi[1]],[hi[2],hi[2]],color=ink,lw=1.4)
    for (_,last),(first,nxt) in pairwise(flights):
        stair.plot([first[1],first[1]],[last[2],nxt[2]],color=ink,lw=1.4)
    stair.axhline(1.43,ls=':',lw=.8,color=marked)
    stair.text(-27.8,1.52,'Lower jagatī datum',color=marked,fontsize=9)
    stair.text(-22.3,5.26,'Established threshold datum · 5.14 m',color=ink,fontsize=9)
    stair.set(title='Modelled south flight · retained tread and riser edges',
              xlabel='Native y (m)',ylabel='Height (m)',ylim=(0.,5.75))
    for polygon in polygons(flags):
        xy=np.asarray(polygon.exterior.coords)
        deck.fill(xy[:,0],xy[:,1],fc=fill,ec=ink,lw=.7)
        for opening in polygon.interiors:
            hole=np.asarray(opening.coords)
            deck.fill(hole[:,0],hole[:,1],fc=paper,ec=ink,lw=.7)
    for polygon in polygons(candidate):
        xyz=np.asarray(polygon.exterior.coords)
        deck.fill(xyz[:,0],xyz[:,1],fc=marked,alpha=.45)
    deck.set(xlim=(0,26),ylim=(-26,0),aspect='equal',
             title='Southeast terrace · separate paving study area',
             xlabel='Native x east (m)',ylabel='Native y (m)')
    for ax in (stair,deck):
        ax.set_facecolor(paper)
        ax.spines[['right','top']].set_visible(False)
    fig.savefig(output/'v11.0c-stair-and-paving-study.webp',dpi=145,facecolor=paper)
    plt.close(fig)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('approved',type=Path)
    parser.add_argument('output',type=Path)
    args=parser.parse_args()
    measure(args.approved,args.output)
