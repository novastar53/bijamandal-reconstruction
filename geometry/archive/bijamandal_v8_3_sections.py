"""Comparative orthogonal quadrant, metres, Z-up. Requires v8.1 and dependencies."""
from pathlib import Path
import numpy as np
import trimesh as tm
from shapely.geometry import Polygon,LineString
from scipy.interpolate import PchipInterpolator
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import bijamandal_v8_1_chain as prev
D=Path(__file__).resolve().parent
WALL,COR,START,TOP=prev.WALL,prev.COR,prev.START,prev.TOP
# Common profile for all seven projections, including the corner.
CENTERS=np.array([[2.68+i*1.94,-(2.68+(6-i)*1.94)] for i in range(7)])
stations={}
def seg(z0,z1,p):
    for t,h,r in p: stations[round(z0+(z1-z0)*t,8)]=(h,r)
seg(WALL,COR,[(0,.66,0),(.04,.78,0),(.09,.65,0),(.16,.58,0),(.78,.58,0),(.86,.68,0),(.92,.77,0),(.96,.69,0),(1,.74,0)])
seg(COR,START,[(0,.74,0),(.08,.83,0),(.18,.83,0),(.23,.67,0),(.42,.67,0),(.47,.83,0),(.54,.83,0),(.59,.72,0),(.76,.72,0),(.84,.85,0),(.94,.85,0),(1,.82,0)])
roof=[(0,.82,0),(.04,.85,.35),(.12,.85,1),(.32,.83,1),(.50,.77,1),(.67,.68,1),(.79,.55,.9),(.85,.48,.5),(.90,.61,.7),(.95,.60,.7),(1,.43,0)]
shaft=[(0,.43,0),(.07,.57,0),(.15,.64,0),(.23,.54,0),(.60,.54,0),(.75,.65,0),(.86,.74,0),(.94,.80,0),(1,.82,0)]
for i,(z,h) in enumerate(zip(prev.RZ,prev.RH)):
    if i: seg(prev.RZ[i-1]+prev.RH[i-1],z,shaft)
    seg(z,z+h,roof)
seg(prev.RZ[-1]+prev.RH[-1],TOP,[(0,.43,0),(.22,.57,0),(.45,.65,0),(.73,.54,0),(1,.48,0)])
ZZ=np.array(sorted(stations));F=PchipInterpolator(ZZ,np.array([stations[z] for z in ZZ]),axis=0)
FAC=np.array([[.48,-1],[.48,-.84],[.70,-.84],[.70,-.70],[.84,-.70],[.84,-.48],[1,-.48]])
a=np.linspace(-np.pi/2,0,len(FAC));ROUND=np.c_[-.10+1.10*np.cos(a),.10+1.10*np.sin(a)]
def section(z):
    sc=float(prev.scale(z));h,b=F(np.clip(z,ZZ[0],ZZ[-1]));local=np.r_[ [[-1,-1]], (1-b)*FAC+b*ROUND, [[1,1]] ]*h
    lobes=[p+local for p in CENTERS];out=[np.array([0.,-17.]),np.array([1.30,-17.])];channels=[]
    for i,l in enumerate(lobes):
        e=out[-1];end=l[0];r=.33
        if i:
            mids=[e+[-r,0],np.array([e[0]-r,end[1]+r]),end+[0,r]]
            channels.append(np.array([e,*mids,end])*sc)
        else: mids=[np.array([e[0],end[1]+r]),end+[0,r]]
        out.extend([*mids,*l])
    e=out[-1];out.extend([e+[-.33,0],np.array([e[0]-.33,-1.30]),np.array([17.,-1.30]),np.array([17.,0.]),np.array([0.,0.])]);xy=np.asarray(out)*sc
    p=Polygon(xy);assert p.is_valid and p.area>0,(z,p.wkt)
    shapes=[LineString(l*sc) for l in lobes];g=np.array([shapes[i].distance(shapes[i+1]) for i in range(6)])
    assert np.all(g>0) and all(np.linalg.norm(np.diff(c,axis=0),axis=1).min()>0 for c in channels)
    d=float(np.max((local[:,0]-local[:,1])/np.sqrt(2))*sc)
    return xy,g,d,channels,np.array(lobes)*sc

def main():
    zs=np.unique(np.r_[np.linspace(WALL,TOP,1251),ZZ]);zs=zs[(zs>=WALL)&(zs<=TOP)];zs=zs[np.r_[True,np.diff(zs)>1e-5]];zs[-1]=TOP
    rings=[];rows=[]
    for z in zs:
        xy,g,d,ch,l=section(z);rings.append(xy);rows.append([z,1,*g,d])
    rows=np.asarray(rows);np.savetxt(D/'bijamandal_v8_3_clearance.csv',rows,delimiter=',',header='z_m,valid_polygon,'+','.join(f'gap_R{i}_R{i+1}_m' for i in range(6))+',common_local_depth_m',comments='')
    fig,axs=plt.subplots(2,2,figsize=(10,10),layout='constrained')
    for ax,z,lab in zip(axs.flat,[WALL+1.8,prev.RZ[0]+prev.RH[0]*.12,prev.RZ[2]+prev.RH[2]*.12,prev.RZ[6]+prev.RH[6]*.12],['Wall shaft','Bhūmi 1 roof','Bhūmi 3 roof','Bhūmi 7 roof']):
        xy,g,d,ch,ls=section(z);ax.fill(*xy.T,facecolor='#d7b68d',edgecolor='#72583b',lw=1.4)
        for c in ch:ax.plot(*c.T,color='#277a72',lw=2.6,solid_capstyle='butt')
        for i,l in enumerate(ls):
            p=l[np.argmax(l[:,0]-l[:,1])];ax.annotate(f'R{i}',p,xytext=(5,-7),textcoords='offset points',fontsize=9,color='#653c22')
        ax.set_title(f'{lab} | z = {z:.2f} m\nMinimum exposed gap {min(g):.2f} m; common depth {d:.2f} m',fontsize=10);ax.set_aspect('equal');ax.set_xlabel('x (m)');ax.set_ylabel('y (m)');ax.grid(alpha=.15)
    fig.suptitle('BIJAMANDAL v8.3 | Orthogonal stepped quadrant\nSeven equal local projections; green = recessed connectors',fontsize=15);fig.savefig(D/'bijamandal_v8_3_sections.png',dpi=160);plt.close(fig)
    m=prev.loft(rings,zs);print('mesh',m.is_watertight,m.is_winding_consistent,len(m.faces),flush=True);assert m.is_watertight and m.is_winding_consistent and len(m.split(only_watertight=False))==1
    prev.old.color(m,(190,151,117));s=tm.Scene();s.add_geometry(m,geom_name='orthogonal_quadrant',transform=prev.old.DOWN);s.export(D/'bijamandal_v8_3_quadrant.glb')
    reload=tm.load(D/'bijamandal_v8_3_quadrant.glb',force='scene');print('checked',len(zs),rows[:,2:8].min(),reload.bounds,flush=True)
    from PIL import Image,ImageDraw,ImageFont
    for name,az,el,zhi,res in [('quadrant',-45,7,TOP,(1050,1450)),('junction',-65,5,44.1,(1100,1050)),('oblique',-72,9,TOP,(1050,1450))]:
        filename=f'bijamandal_v8_3_{name}.png';prev.render([m],filename,az,el,zhi=zhi,res=res,title='Orthogonal stepped rathas | equal local relief');im=Image.open(D/filename);dr=ImageDraw.Draw(im);dr.rectangle((24,16,560,57),fill=(244,240,232));dr.text((30,22),'BIJAMANDAL / V8.3',font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',29),fill='#59442f');im.save(D/filename)
if __name__=='__main__':main()
