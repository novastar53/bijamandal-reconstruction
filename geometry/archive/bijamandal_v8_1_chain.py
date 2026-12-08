"""V8.1 continuous ratha loft, comparative morphology, not measured reconstruction.
Requires v7.2 module and associated reference CSVs. Z-up internally, Y-up GLB.
"""
from pathlib import Path
import numpy as np, trimesh as tm
from scipy.interpolate import PchipInterpolator
from shapely.geometry import Polygon,box
from shapely.geometry.polygon import orient
from shapely import constrained_delaunay_triangles
from PIL import Image,ImageDraw,ImageFont
import bijamandal_v7_2 as old
D=Path(__file__).resolve().parent
WALL=old.BASE+old.V; COR=WALL+old.J; START=old.START; TOP=old.SHOULDER
_,plan=old.plans(); RZ=old.TRACE['roof_base_model_z_m']; RH=old.SCHEDULE['smoothed_roof_height_m']
# t, width/nominal roof width, outward depth/nominal width, front roundness
ROOF=np.array([[0,1,.54,.36],[.04,1.04,.56,.5],[.12,1.03,.58,1],[.29,.98,.56,1],[.48,.86,.51,1],[.66,.71,.43,1],[.80,.49,.31,.8],[.86,.42,.26,.4],[.90,.65,.35,.8],[.95,.64,.35,.8],[1,.39,.23,.13]])
SHAFT=np.array([[0,.39,.23,.13],[.06,.65,.34,.05],[.14,.71,.36,.04],[.23,.56,.29,.05],[.56,.56,.29,.05],[.70,.64,.34,.05],[.80,.85,.44,.05],[.87,.80,.42,.05],[.94,.95,.50,.1],[1,1,.54,.36]])
WP=np.array([[0,.86,.40,.05],[.04,.99,.48,.05],[.09,.77,.36,.05],[.16,.73,.32,.07],[.78,.73,.32,.07],[.85,.82,.39,.05],[.91,.91,.46,.05],[.95,.79,.42,.05],[1,.88,.46,.05]])
CP=np.array([[0,.88,.46,.05],[.02,1.02,.53,.05],[.14,1.02,.53,.05],[.16,1.16,.61,.05],[.20,1.16,.61,.05],[.22,.94,.48,.05],[.40,.94,.48,.05],[.43,1.12,.60,.05],[.47,1.12,.60,.05],[.49,1.02,.50,.05],[.66,1.02,.50,.05],[.69,1.15,.60,.05],[.73,1.15,.60,.05],[.75,1.02,.53,.05],[.97,1.02,.53,.05],[1,1,.54,.36]])
def scale(z):
 t=np.clip((z-START)/(TOP-START),0,1);q=np.clip((z-COR)/(START-COR),0,1);q=np.interp(q,[0,.16,.20,.44,.48,.70,.74,1],[0,0,.34,.34,.69,.69,1,1])
 return 1-(1-old.taper(START))*q if z<START else old.taper(START)*(1-.46194*t*t)
def loft(rings,zs):
 n=len(rings[0]);v=np.concatenate([np.c_[r,np.full(n,z)] for r,z in zip(rings,zs)]).tolist();f=[]
 for j in range(len(zs)-1):
  for i in range(n):
   a=j*n+i;b=j*n+(i+1)%n;f.extend([[a,b,b+n],[a,b+n,a+n]])
 for j in [0,len(zs)-1]:
  for tr in constrained_delaunay_triangles(Polygon(rings[j])).geoms:
   pts=np.array(orient(tr,1).exterior.coords)[:3];k=len(v);v.extend(np.c_[pts,np.full(3,zs[j])]);f.append([k,k+1,k+2] if j else [k,k+2,k+1])
 m=tm.Trimesh(v,f,process=True);m.fix_normals();return m
def chain(kind,a,n,corner=False):
 u=np.array([-n[1],n[0]]);idx='ABC'.index(kind);widths=old.REF_WIDTHS[:,idx]*old.REF_SCALE;face=1.5755 if kind=='C' else 1.8042
 if corner:face*=.68;widths*=.45
 widths=np.minimum(widths,face*1.64*np.array([scale(z)/scale(START) for z in RZ]));stations={}
 def seg(z0,z1,p,w):
  for t,b,d,r in p:stations[round(z0+(z1-z0)*t,8)]=(b*w,d*w,r)
 seg(WALL,COR,WP,face);cp=CP.copy();cp[0,1:3]=WP[-1,1:3]*face/widths[0];seg(COR,START,cp,widths[0])
 for i,(z,h,w) in enumerate(zip(RZ,RH,widths)):
  if i:
   sp=SHAFT.copy();sp[0,1:3]=ROOF[-1,1:3]*widths[i-1]/w;seg(RZ[i-1]+RH[i-1],z,sp,w)
  seg(z,z+h,ROOF,w)
 end=np.array([[0,*ROOF[-1,1:]],[.25,.55,.31,.05],[.45,.62,.32,.05],[.75,.43,.18,.05],[1,.35,.13,.04]])
 seg(RZ[-1]+RH[-1],TOP,end,widths[-1]);zz=np.array(sorted(stations));vv=np.array([stations[z] for z in zz]);zs=np.unique(np.r_[np.linspace(zz[0],zz[-1],820),zz]);vals=PchipInterpolator(zz,vv,axis=0)(zs)
 xs=np.linspace(-1,1,33);square=np.interp(xs,[-1,-.93,-.80,-.75,-.45,-.39,-.15,0,.15,.39,.45,.75,.80,.93,1],[.10,.42,.42,.78,.78,.91,.91,1,.91,.91,.78,.78,.42,.42,.10]);curve=np.maximum(0,1-xs**2)**.36;rings=[];records=[]
 for z,(w,d,r) in zip(zs,vals):
  sc=scale(z);ctr=a*sc; mod=1.0
  for rb,rh in zip(RZ,RH):
   tt=(z-rb)/rh
   if .10<tt<.80:mod-=.032*sum(np.exp(-((tt-k)/.013)**2) for k in [.18,.32,.46,.60,.73]);break
  front=mod*d*((1-r)*square+r*curve)*(1-.035*r*(1-np.cos(8*np.pi*xs))/2);poly=np.r_[np.c_[xs*w/2,front],[[w/2,-1.9*sc],[-w/2,-1.9*sc]]];rings.append(ctr+poly[:,0,None]*u+poly[:,1,None]*n);records.append((z,w,d,*ctr))
 m=loft(rings,zs);assert m.is_watertight and m.is_winding_consistent and len(m.split(only_watertight=False))==1;old.color(m,(190,151,117));return m,np.array(records)
def render(parts,name,az,el,zlo=WALL,zhi=TOP,res=(1000,1450),title='Continuous ratha'):
 az,el=np.radians([az,el]);view=np.array([np.cos(el)*np.cos(az),np.cos(el)*np.sin(az),np.sin(el)]);right=np.array([-np.sin(az),np.cos(az),0]);up=np.cross(view,right);basis=np.stack([right,up,view],1);W,H=res
 arr=np.concatenate([m.vertices[(m.vertices[:,2]>=zlo-.01)&(m.vertices[:,2]<=zhi+.01)]@basis for m in parts]);lo,hi=arr[:,:2].min(0),arr[:,:2].max(0);sc=min((W-120)/(hi[0]-lo[0]),(H-170)/(hi[1]-lo[1]));mid=(lo+hi)/2;canvas=np.full((H,W,3),[244,240,232],dtype=np.uint8);buf=np.full((H,W),-1e20);light=view*.45+np.array([-.45,-.55,.8]);light/=np.linalg.norm(light)
 for m in parts:
  vs=np.asarray(m.vertices);fs=np.asarray(m.faces);norm=np.asarray(m.face_normals);pr=vs@basis;vis=np.flatnonzero((norm@view>1e-8)&(vs[fs,2].min(1)>=zlo-.01)&(vs[fs,2].max(1)<=zhi+.01));pix=np.c_[(pr[:,0]-mid[0])*sc+W/2,-(pr[:,1]-mid[1])*sc+H/2+8];rgb=np.clip(m.visual.face_colors[:,:3]*(.40+.60*np.clip(norm@light,0,1))[:,None],0,255).astype(np.uint8);old.paint(pix,pr[:,2].copy(),fs,rgb,vis,canvas,buf)
 im=Image.fromarray(canvas);d=ImageDraw.Draw(im);font=lambda n:ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',n);d.text((30,22),'BIJAMANDAL / V8.1',font=font(29),fill='#59442f');d.text((30,61),title,font=font(20),fill='#59442f');d.text((30,H-40),'Comparative study | detailed ornament omitted',font=font(16),fill='#59442f');im.save(D/name)
def main():
 refs=old.facet_chains(plan);chains=[(k,a,np.array([np.sin(ang),-np.cos(ang)])) for k,a,ang in refs];M=np.array([[0,-1],[-1,0]]);chains += [(k,M@a,M@n) for k,a,n in reversed(chains[:3])];scene=tm.Scene();meshes=[];records=[]
 for i,(k,a,n) in enumerate(chains):
  m,r=chain(k,a,n,i==3);meshes.append(m);scene.add_geometry(m,geom_name=f'R{i}_{k}',node_name=f'R{i}_{k}',transform=old.DOWN);records.extend(np.c_[np.full(len(r),i),r]);print(i,len(m.faces),m.is_watertight,flush=True)
 q=orient(plan.intersection(box(0,-100,100,0)),1);xy=np.asarray(q.exterior.coords)[:-1];zs=np.unique(np.r_[np.linspace(WALL,TOP,330),COR+old.C*CP[:,0],COR,START]);core=loft([xy*scale(z)*(.95+.055*np.interp((z-COR)/old.C,CP[:,0],(CP[:,1]-.88)/.28) if COR<=z<=START else .95) for z in zs],zs);old.color(core,(163,130,103));scene.add_geometry(core,geom_name='recessed_backing_core',transform=old.DOWN)
 scene.export(D/'bijamandal_v8_1_quadrant.glb');single=tm.Scene();single.add_geometry(meshes[2],geom_name='principal_ratha_continuous',transform=old.DOWN);single.export(D/'bijamandal_v8_1_chain.glb');np.savetxt(D/'bijamandal_v8_1_profiles.csv',records,delimiter=',',header='chain,z_m,width_m,front_depth_m,anchor_x_m,anchor_y_m',comments='')
 render([meshes[2]],'bijamandal_v8_1_chain.png',-65,1,res=(660,1450),title='Principal ratha | one closed mesh');render([core,*meshes],'bijamandal_v8_1_quadrant.png',-62,7,title='Seven continuous rathas | quadrant study');render([core,*meshes],'bijamandal_v8_1_junction.png',-89,1,zhi=44.1,res=(1100,1100),title='Wall, cornice and lower three bhumis');check=tm.load(D/'bijamandal_v8_1_quadrant.glb',force='scene');print('export verified',len(check.geometry),check.bounds,flush=True)
if __name__=='__main__':main()
