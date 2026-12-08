"""Conjectural v8.2 quadrant: one continuous section, 7 reserved projection cells.
Uses previous v8.1 dimensional profile; no independent attached ratha solids.
Requires v8.1 profile CSV and v8.1/v7.2 generator dependencies for rendering.
Units metres, internal Z-up. This is a geometric test, not surveyed archaeology.
"""
from pathlib import Path
import numpy as np
import trimesh as tm
from shapely.geometry import Polygon
from shapely.geometry.polygon import orient
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import bijamandal_v8_1_chain as prev
D=Path(__file__).resolve().parent
P=np.genfromtxt(D/'bijamandal_v8_1_profiles.csv',names=True,delimiter=',')
START,TOP,WALL=prev.START,prev.TOP,prev.WALL
# Coordinates along diagonal of quadrant. Slots deliberately wider near the principal pair.
EDGES=np.array([-10.45,-7.60,-4.80,-1.30,1.30,4.80,7.60,10.45])
CENTERS=(EDGES[:-1]+EDGES[1:])/2
GAP=.40 # reference-plane reserved recess, scales with envelope
KIND=['C','B','A','corner','A','B','C']
SQ=np.array([[-1,0],[-.96,.12],[-.84,.12],[-.80,.42],[-.66,.42],[-.62,.75],[-.44,.75],[-.40,1],[.40,1],[.44,.75],[.62,.75],[.66,.42],[.80,.42],[.84,.12],[.96,.12],[1,0]])

def to_xy(u,v):
 return np.c_[(u+v)/np.sqrt(2),(u-v)/np.sqrt(2)]
def section(z):
 s=float(prev.scale(z));end=17/np.sqrt(2); uu=[-end,-10.85,-10.60,EDGES[0]];vv=[end,17*np.sqrt(2)-10.85,11.45,11.15]; spans=[]; depths=[]; anchors=[]
 # Shape is a single-valued boundary in diagonal coordinates. Every cell is disjoint.
 for i,(l,r,c) in enumerate(zip(EDGES[:-1],EDGES[1:],CENTERS)):
  a=P[P['chain']==i];w=np.interp(z,a['z_m'],a['width_m']);d=np.interp(z,a['z_m'],a['front_depth_m']);
  # Convert prior frontal widths to a diagonal projected envelope, with bounded corner cell.
  w=min((r-l-GAP)*s,max(.48*s,w*.92)); half=w/(2*s)
  depth=max(.42*s,d*1.13);base=11.15
  # Use faceted shafts and round roofs, smoothly interpolated by location in the tier.
  blend=0.
  for rb,rh in zip(prev.RZ,prev.RH):
   t=(z-rb)/rh
   if 0<=t<=1:blend=np.clip(min(t/.12,(1-t)/.10),0,1);break
  t=np.linspace(-1,1,49); fac=np.interp(t,SQ[:,0],SQ[:,1]); rnd=np.maximum(0,1-t*t)**.43
  shape=(1-blend)*fac+blend*rnd
  # Cardinal-oriented panels tilt slightly to evoke orthogonal stepped profiles.
  # At cell ends shape=0, guaranteeing recessed lanes.
  tilt=0.16*np.sign(-c)*t*(1-t*t)
  rel=depth/s*np.maximum(0,shape+tilt*shape)
  left=c-half;right=c+half
  uu.extend([left,*list(c+half*t[1:-1]),right,r]);vv.extend([base,*list(base+rel[1:-1]),base,base]);
  spans.append((left*s,right*s));depths.append(float(rel.max()*s));anchors.append(to_xy(np.array([c*s]),np.array([(base+rel[len(t)//2])*s]))[0])
 uu.extend([10.60,10.85,end]);vv.extend([11.45,17*np.sqrt(2)-10.85,end])
 u=np.array(uu)*s;v=np.array(vv)*s
 assert np.all(np.diff(u)>0) and np.all(v>=abs(u)-1e-8)
 xy=to_xy(u,v);xy=np.r_[xy,[[0.,0.]]];poly=Polygon(xy)
 assert poly.is_valid and poly.area>0
 clear=np.array(spans[1:])[:,0]-np.array(spans[:-1])[:,1]
 assert np.all(clear>0)
 return xy,clear,depths,np.array(anchors),np.array(spans)

def main():
 # All profile stations and dense samples, not just one section at each tier.
 zs=np.unique(np.r_[np.linspace(WALL,TOP,501),P['z_m'],prev.RZ,prev.RZ+prev.RH]);zs=zs[(zs>=WALL)&(zs<=TOP)];zs=zs[np.r_[True,np.diff(zs)>1e-5]];zs[-1]=TOP
 rings=[]; rows=[]
 for z in zs:
  xy,g,d,a,sp=section(z);rings.append(xy);rows.append([z,Polygon(xy).is_valid,*g,*d])
 rows=np.asarray(rows);np.savetxt(D/'bijamandal_v8_2_clearance.csv',rows,delimiter=',',header='z_m,valid_polygon,'+','.join(f'gap_R{i}_R{i+1}_m' for i in range(6))+','+','.join(f'projection_R{i}_depth_m' for i in range(7)),comments='')
 # Compare against original plan and display several of the seven roofs.
 sample=[WALL,prev.RZ[0]+prev.RH[0]*.12,prev.RZ[2]+prev.RH[2]*.12,prev.RZ[6]+prev.RH[6]*.12]
 fig,axes=plt.subplots(2,2,figsize=(10,10),layout='constrained')
 for ax,z,lab in zip(axes.flat,sample,['Wall base','Bhūmi 1 — roof','Bhūmi 3 — roof','Bhūmi 7 — roof']):
  xy,g,d,a,sp=section(z);closed=np.r_[xy,xy[:1]];ax.fill(closed[:,0],closed[:,1],color='#d7b68d',edgecolor='#72583b',lw=1.3)
  for i,(x,y) in enumerate(a):ax.annotate(KIND[i] if i!=3 else 'K',(x,y),xytext=(3,-9),textcoords='offset points',fontsize=9,color='#653c22',weight='bold')
  # visualize diagonal recessed bands at inner edge; actual clearance measured in u.
  for i in range(6):
   lo=sp[i,1];hi=sp[i+1,0];s=float(prev.scale(z));q=to_xy(np.array([lo,hi]),np.array([11.15*s,11.15*s]));ax.plot(q[:,0],q[:,1],color='#277a72',lw=3,solid_capstyle='butt')
  ax.set_title(f'{lab} | z = {z:.2f} m\nMinimum diagonal gap: {min(g):.2f} m',fontsize=11);ax.set_aspect('equal');ax.set_xlabel('x (m)');ax.set_ylabel('y (m)');ax.grid(alpha=.15)
 fig.suptitle('BIJAMANDAL v8.2 — unified quadrant cross-sections\nGreen: reserved recessed channels; K: corner projection',fontsize=15)
 fig.savefig(D/'bijamandal_v8_2_sections.png',dpi=170);plt.close(fig)
 # Loft only after section validation. CCW ordering is consistent across sections.
 m=prev.loft(rings,zs);print('mesh check',m.is_watertight,m.is_winding_consistent,len(m.faces),flush=True);assert m.is_watertight and m.is_winding_consistent;assert len(m.split(only_watertight=False))==1
 prev.old.color(m,(190,151,117));scene=tm.Scene();scene.add_geometry(m,geom_name='unified_quadrant',transform=prev.old.DOWN);scene.export(D/'bijamandal_v8_2_quadrant.glb')
 check=tm.load(D/'bijamandal_v8_2_quadrant.glb',force='scene');print('sections',len(zs),'min gap',rows[:,2:8].min(),'min relief depth',rows[:,8:].min(),'faces',len(m.faces),'watertight',m.is_watertight,'bounds',check.bounds,flush=True)
 # Renderer is shared from v8.1; correct its version label on the output.
 prev.render([m],'bijamandal_v8_2_quadrant.png',-45,7,res=(1050,1450),title='Unified quadrant | seven separated projections')
 prev.render([m],'bijamandal_v8_2_junction.png',-45,5,zhi=44.1,res=(1100,1050),title='Lower bhumis | recessed channels')
 from PIL import Image,ImageDraw,ImageFont
 for name in ['quadrant','junction']:
  f=D/f'bijamandal_v8_2_{name}.png';im=Image.open(f);dr=ImageDraw.Draw(im);dr.rectangle((24,16,560,57),fill=(244,240,232));dr.text((30,22),'BIJAMANDAL / V8.2',font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',29),fill='#59442f');im.save(f)
if __name__=='__main__':main()
