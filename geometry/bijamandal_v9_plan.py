"""Bijamandal v9.0: canonical Shatasringa plan study.
Based on Hardy (2023), plate 9.6 and pp. 278–280. Not a site survey.
Usage: python bijamandal_v9_plan.py --out . [--reference image.webp]
Dependencies: numpy, shapely, matplotlib, pillow.
Coordinates: metres, +x east, +y north. 23 m square at khura.
"""
import argparse, csv, json, math
from pathlib import Path
import numpy as np
from shapely.geometry import Polygon, Point, box, mapping
from shapely.affinity import rotate
from shapely.ops import unary_union
import matplotlib.pyplot as plt
from matplotlib.patches import Circle
from PIL import Image

def build_plan(W=23.0, nandi_width=.76, nandi_depth=.65):
    b=W/19; R=W/math.sqrt(2)
    squares=[rotate(box(-W/2,-W/2,W/2,W/2),i*90/7,origin=(0,0)) for i in range(7)]
    star=unary_union(squares)
    # Bhadra width 5 exterior modules; depth/step dimensions approximated
    # visually from the supplied plate, not specified by the quoted verses.
    B=np.array([[-2.5,10.8],[2.5,10.8],[2.5,13.8],[1.5,13.8],
                [1.5,14.4],[.9,14.4],[.9,14.7],[.3,14.7],
                [.3,14.9],[-.3,14.9],[-.3,14.7],[-.9,14.7],
                [-.9,14.4],[-1.5,14.4],[-1.5,13.8],[-2.5,13.8]])*b
    bhadras=[rotate(Polygon(B),i*90,origin=(0,0)) for i in range(4)]
    canonical=unary_union([star,*bhadras])
    sanctum=box(-.3*W,-.3*W,.3*W,.3*W)
    rows=[]; nandis=[]
    # Five surviving star tips in each quadrant. The tips at +/-6.4286 deg
    # from each cardinal axis are covered by the corresponding bhadra.
    for q in range(4):
        for j in range(7):
            deg=q*90+(j+.5)*90/7
            a=math.radians(deg)
            x,y=R*np.array([math.cos(a),math.sin(a)])
            role='subsumed by bhadra' if j in (0,6) else ('karna' if j==3 else 'intermediate')
            rows.append(dict(id=f'S{q+1}-{j+1}',kind=role,angle_deg=deg,x_m=x,y_m=y))
        for j in range(1,5):
            deg=q*90+(j+1)*90/7
            a=math.radians(deg)
            n=np.array([math.cos(a),math.sin(a)]); t=np.array([-n[1],n[0]])
            # Analytic valley of two intersecting rotated-square edges.
            r=W/(2*math.cos(math.radians(45-90/14)))
            v=r*n
            # Pointed, optional nandi in the reentrant angle; model hypothesis.
            p=Polygon([v-.35*b*n-nandi_width*b/2*t,
                       v+nandi_depth*b*n,
                       v-.35*b*n+nandi_width*b/2*t])
            nandis.append(p)
            rows.append(dict(id=f'N{q+1}-{j}',kind='optional embedded nandi',
                             angle_deg=deg,x_m=v[0],y_m=v[1]))
        a=q*math.pi/2
        rows.append(dict(id=f'B{q+1}',kind='cardinal bhadra',angle_deg=q*90,
                         x_m=14.9*b*math.cos(a),y_m=14.9*b*math.sin(a)))
    articulated=unary_union([canonical,*nandis])
    assert all(p.is_valid and p.geom_type=='Polygon' for p in [canonical,articulated])
    assert canonical.contains(sanctum) and articulated.contains(sanctum)
    assert all(p.intersection(canonical).area>0 and p.difference(canonical).area>0 for p in nandis)
    return dict(W=W,b=b,R=R,squares=squares,star=star,bhadras=bhadras,
                canonical=canonical,sanctum=sanctum,nandis=nandis,articulated=articulated,rows=rows)

def plot_plan(ax,p,face='#d8c3a6',edge='#564a3c',lw=1.3):
    xy=np.asarray(p.exterior.coords)
    ax.fill(*xy.T,facecolor=face,edgecolor=edge,linewidth=lw)
def format_ax(ax):
    ax.set_aspect('equal'); ax.set_xlim(-24,24);ax.set_ylim(-24,24)
    ax.set_xlabel('east / west (m)');ax.set_ylabel('north / south (m)')
    ax.grid(alpha=.12);ax.set_axisbelow(True)
def render(d,out,reference=None):
    fig,axs=plt.subplots(1,3,figsize=(15,5.7),layout='constrained')
    W,b,R=d['W'],d['b'],d['R']
    a=axs[0]
    plot_plan(a,d['star'],face='#e5d6c0')
    for sq in d['squares']:
        xy=np.asarray(sq.exterior.coords);a.plot(*xy.T,color='#716e66',alpha=.65,lw=.75)
    a.add_patch(Circle((0,0),R,fill=False,ls='--',lw=1,color='#625b51'))
    for row in d['rows']:
        if row['id'].startswith('S'):
            a.add_patch(Circle((row['x_m'],row['y_m']),1.5*b,fill=False,lw=.7,color='#a46d43'))
    a.set_title('1  Parivartana construction\n7 squares · 28 points · 3-bhaga circles')
    a=axs[1];plot_plan(a,d['canonical']);plot_plan(a,d['sanctum'],face='white')
    for r in d['rows']:
        if r['kind'] in ('karna','intermediate'):
            a.plot(r['x_m'],r['y_m'],'o',ms=4,color='#a24f34')
        elif r['kind']=='subsumed by bhadra':
            a.plot(r['x_m'],r['y_m'],'x',ms=5,color='#766d62')
    a.set_title('2  Canonical plan\n20 exposed star tips + 4 bhadras')
    a=axs[2];plot_plan(a,d['articulated']);plot_plan(a,d['sanctum'],face='white')
    for p in d['nandis']:
        ext=p.difference(d['canonical'])
        plot_plan(a,ext,face='#b8c5b1',edge='#536f56',lw=1)
    a.set_title('3  Optional articulation\n16 interior nandis (hypothesis)')
    for a in axs:format_ax(a)
    fig.suptitle('Bijamandal v9.0 | Shatasringa geometric study',fontsize=17)
    fig.savefig(out/'bijamandal_v9_plan.png',dpi=180,bbox_inches='tight');plt.close(fig)
    if reference:
        im=Image.open(reference)
        # Manually registered from the specific supplied 1081 x 1218 image.
        if im.size!=(1081,1218):raise ValueError('Reference image dimensions differ')
        fig,ax=plt.subplots(figsize=(7,7),layout='constrained')
        ax.imshow(im,extent=[0,1081,1218,0])
        for p in [d['canonical'],d['sanctum']]:
            xy=np.asarray(p.exterior.coords)
            ax.plot(801+xy[:,0]*(250/W),927.5-xy[:,1]*(250/W),color='#c3322b',lw=1.2)
        ax.set_xlim(595,1010);ax.set_ylim(1135,720);ax.axis('off')
        ax.set_title('Canonical outline over Hardy plate 9.6\nManual registration; not a survey fit')
        fig.savefig(out/'bijamandal_v9_overlay.png',dpi=200,bbox_inches='tight');plt.close(fig)

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--out',default='.');ap.add_argument('--width',type=float,default=23);ap.add_argument('--reference')
    args=ap.parse_args();out=Path(args.out);out.mkdir(exist_ok=True,parents=True)
    d=build_plan(args.width)
    with open(out/'bijamandal_v9_anchors.csv','w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(d['rows'][0]));w.writeheader();w.writerows(d['rows'])
    features=[]
    for k in ['star','canonical','articulated','sanctum']:
        features.append(dict(type='Feature',properties={'name':k,'units':'m','local_coordinates':True},geometry=mapping(d[k])))
    with open(out/'bijamandal_v9_plan.json','w') as f:
        json.dump(dict(type='FeatureCollection',features=features),f,indent=2)
    render(d,out,args.reference)
    print('canonical valid:',d['canonical'].is_valid,'articulated valid:',d['articulated'].is_valid)
    print('canonical width:',d['canonical'].bounds[2]-d['canonical'].bounds[0])
    print('minimum nandi pair separation:',min(p.distance(q) for i,p in enumerate(d['nandis']) for q in d['nandis'][i+1:]))
    print('star tip classifications:',{k:sum(r['kind']==k for r in d['rows']) for k in set(r['kind'] for r in d['rows'])})
if __name__=='__main__':main()
