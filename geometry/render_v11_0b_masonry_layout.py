"""Draw the planned head joints and bed heights from the shared layout record."""
import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from shapely.geometry import box

from bijamandal_v9_2_base import inputs

PAPER = '#f7f2e8'
INK = '#302821'
BED = '#a34e35'
PLINTH = '#745240'
LOWER = '#957a5a'
UPPER = '#6f7781'


def draw(root):
    record = json.loads((root/'quadrant/quadrant-layout.json').read_text())
    bands = record['bands']
    fig, (plan, heights) = plt.subplots(1, 2, figsize=(12,6.1),
        gridspec_kw={'width_ratios':[1.28,1]}, layout='constrained', facecolor=PAPER)
    fig.suptitle('v11.0b · Southeast base masonry layout', fontsize=17, color=INK, weight='bold')
    lower, _, upper, _ = inputs()
    quadrant = box(0,-40,40,0)
    for shape,color,label in [(lower,LOWER,'Lower platform plan datum'),
                              (upper,UPPER,'Upper plan datum')]:
        xy = np.asarray(shape.intersection(quadrant).exterior.coords)
        plan.plot(xy[:,0],xy[:,1],color=color,lw=1.25,label=label)
    for name,color,label in [('jagati',BED,'Jagatī head centres'),
                             ('khura',PLINTH,'Khura head centres'),
                             ('kumbha',UPPER,'Kumbha head centres')]:
        points = np.asarray([item['xy_m'] for item in bands[name]['heads']])
        plan.scatter(points[:,0],points[:,1],s=6,alpha=.66,color=color,label=label,zorder=3)
    guard = record['guards_m']['jagati']
    plan.axvspan(0,guard,color=UPPER,alpha=.09)
    plan.axhspan(-guard,0,color=UPPER,alpha=.09,label='Lower stair-side guard')
    plan.set(xlim=(0,26.5),ylim=(-26.5,0),xlabel='Native x east (m)', ylabel='Native y (m)')
    plan.set_aspect('equal')
    plan.set_title('Projected head positions from selected bands',loc='left',fontsize=10,color=INK)
    plan.legend(loc='lower left',frameon=False,fontsize=8)

    for name,band in bands.items():
        zs = band['moulding_stations_m']
        heights.vlines(.32,zs[0],zs[-1],color=PLINTH,lw=9,alpha=.10)
        heights.hlines(zs,.12,.31,color=PLINTH,lw=.38,alpha=.55)
        heights.hlines(band['provisional_interior_beds_m'],.37,.64,color=BED,lw=1.3)
        heights.text(.69,(zs[-1]+zs[0])/2, name,fontsize=9,va='center',color=INK)
    heights.text(.12,-.43,'Profile stations',fontsize=8,color=PLINTH)
    heights.text(.38,-.43,'Provisional beds',fontsize=8,color=BED)
    heights.set(xlim=(.02,1.2),ylim=(-.60,10.6),ylabel='Height above established base (m)',xticks=[])
    heights.set_title('Moulding stations and masonry beds',loc='left',fontsize=10,color=INK)
    for ax in (plan,heights):
        ax.set_facecolor(PAPER)
        ax.spines[['right','top']].set_visible(False)
    fig.savefig(root/'v11.0b-masonry-layout.webp',dpi=155,facecolor=PAPER)
    plt.close(fig)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('review',type=Path)
    draw(parser.parse_args().review)
