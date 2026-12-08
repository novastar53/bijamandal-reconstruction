"""Bijamandal v8: one quadrant, shared ratha trajectories. Comparative prototype.
Requires v7.2 generator, component GLBs, and its supporting CSVs beside this file.
Crown, stairs, portals and cardinal ornament intentionally omitted from this test.
"""
from pathlib import Path
import csv
import numpy as np
import trimesh as tm
from shapely.geometry import box,Polygon
from shapely.geometry.polygon import orient
from shapely import constrained_delaunay_triangles
from PIL import Image,ImageDraw,ImageFont
import bijamandal_v7_2 as old
D=Path(__file__).resolve().parent
BASE,V,J,C,START,TOP=old.BASE,old.V,old.J,old.C,old.START,old.SHOULDER
WALL=BASE+V; COR=WALL+J
S=tm.Scene(); parts=[]
_,p=old.plans(); quarter=p.intersection(box(0,-100,100,0))
roof_z=np.array(old.TRACE['roof_base_model_z_m']);roof_h=np.array(old.SCHEDULE['smoothed_roof_height_m'])
widths=old.REF_WIDTHS*old.REF_SCALE
chains=[]
for k,a,ang in old.facet_chains(p):chains.append((k,a,np.array([np.sin(ang),-np.cos(ang)])))
for k,a,n in reversed(chains[:3]):
 M=np.array([[0,-1],[-1,0]]);chains.append((k,M@a,M@n))
def s(z):
 z=np.asarray(z);t=np.clip((z-START)/(TOP-START),0,1);q=np.clip((z-COR)/(START-COR),0,1);q=q*q*(3-2*q)
 return np.where(z<START,1-(1-old.taper(START))*q,old.taper(START)*(1-.46194*t*t))
def add(name,m,c=None):
 if c is not None:old.color(m,c)
 if len(m.faces):parts.append((name,m));S.add_geometry(m,geom_name=name,node_name=name,transform=old.DOWN)
def loft(rings,zs):
 n=len(rings[0]);verts=np.concatenate([np.c_[r,np.full(n,z)] for r,z in zip(rings,zs)]).tolist();faces=[]
 for j in range(len(zs)-1):
  for i in range(n):
   a=j*n+i;b=j*n+(i+1)%n;faces.extend([[a,b,b+n],[a,b+n,a+n]])
 for j in [0,len(zs)-1]:
  for tr in constrained_delaunay_triangles(Polygon(rings[j])).geoms:
   pts=np.array(orient(tr,1).exterior.coords)[:3];k=len(verts);verts.extend(np.c_[pts,np.full(3,zs[j])]);faces.append([k,k+1,k+2] if j else [k,k+2,k+1])
 m=tm.Trimesh(verts,faces,process=True);m.fix_normals();return m
for name,m in old.read('adhisthana_v1.glb').items():add('base_'+name,old.trim(old.trim(m,0,0,1),1,0,-1),(170,134,105))
xy=np.asarray(orient(quarter,1).exterior.coords)[:-1];zs=np.unique(np.r_[np.linspace(WALL,TOP,200),COR,START,roof_z,roof_z+roof_h]);core=loft([xy*s(z) for z in zs],zs);add('continuous_quadrant_core',core,(162,125,98))
for i in range(7):
 z0=COR+i*C/7;z1=z0+C/7;f=[1.024,1.042,1.017,1.037,1.018,1.048,1.025][i]
 # Horizontal ledges rather than an undifferentiated sloping face.
 mid=(z0+z1)/2; a=s(z0)*f; b=s(z1)*f
 add(f'cornice_{i}',loft([xy*a,xy*a,xy*b,xy*b],[z0,mid,mid,z1]),(180,143,112))
wall_src=old.read('jangha_v1.glb');src={}
for k in 'ABC':
 src[k]={'roof':{},'shaft':{}}
 for name,m in old.read(f'kutastambha_v3_{k}.glb').items():
  for key,sign in [('roof',1),('shaft',-1)]:
   mm=old.trim(m.copy(),2,.5,sign)
   if len(mm.faces):src[k][key][name]=mm
rows=[];supports=[];contacts=[]
def section_polygon(mesh,z):
 sec=mesh.section(plane_origin=[0,0,z],plane_normal=[0,0,1]);
 if sec is None:return Polygon()
 from shapely.ops import polygonize,unary_union
 from shapely.geometry import LineString
 polys=list(polygonize([LineString(q[:,:2]) for q in sec.discrete if len(q)>3]));return unary_union(polys) if polys else Polygon()
for j,(k,a,n) in enumerate(chains):
 u=np.array([-n[1],n[0]]);idx={'A':0,'B':1,'C':2}[k];corner=j==3;target=widths[:,idx]*(.32 if corner else (.80 if k=='A' else 1));face=(1.5755 if k=='C' else 1.8042)*(.52 if corner else 1)
 target=np.minimum(target,face*(.75 if corner else 1.55)*s(roof_z)/s(START));kn=np.r_[WALL,COR,START,roof_z[1:],TOP];wv=np.r_[face,face,target[0],target[1:],target[-1]*.75]
 def ww(z):return np.interp(z,kn,wv)
 def ctr(z):return s(z)[...,None]*a+(.19*ww(z))[...,None]*n
 rz=np.unique(np.r_[np.linspace(WALL,TOP,220),COR,START,roof_z,roof_z+roof_h]);rings=[]
 for z in rz:
  w=ww(z);sc=s(z);center=ctr(z);half=.32*w;back=-1.45*sc-.19*w;front=.10*w
  poly=np.array([[-half,back],[half,back],[half,front-.13*w],[.83*half,front-.13*w],[.83*half,front],[-.83*half,front],[-.83*half,front-.13*w],[-half,front-.13*w]])
  rings.append(center+poly[:,0,None]*u+poly[:,1,None]*n)
 rib=loft(rings,rz);supports.append(rib);add(f'R{j}_continuous_support',rib,(164,127,100))
 for name,m in wall_src.items():
  mm=m.copy();v=mm.vertices.copy();z=WALL+J*v[:,2];xy2=ctr(z)+v[:,0,None]*(face/.35)*u+(-v[:,1,None]*3.4+.25)*n
  mm.vertices=np.c_[xy2,z];add(f'R{j}_wall_{name}',mm)
 nom={'A':.49,'B':.38,'C':.29}[k]
 for i,(rb,rh,tw) in enumerate(zip(roof_z,roof_h,target)):
  bot=START if i==0 else roof_z[i-1]+roof_h[i-1]
  for key,(low,high,z0,z1) in [('roof',(.5,1,rb,rb+rh)),('shaft',(0,.5,bot,rb))]:
   if z1-z0<.001:continue
   for name,m in src[k][key].items():
    mm=m.copy();v=mm.vertices.copy();z=z0+(v[:,2]-low)/(high-low)*(z1-z0);xy2=ctr(z)+v[:,0,None]*(tw/nom)*u-v[:,1,None]*(tw/nom)*n
    mm.vertices=np.c_[xy2,z];add(f'R{j}_T{i+1}_{key}_{name}',mm)
    if key=='roof' and name.startswith('04_'):
     zz=rb+rh*.18; asec=section_polygon(mm,zz); bsec=section_polygon(rib,zz); contacts.append((j,i+1,asec.intersection(bsec).area,asec.area))
  cp=ctr(rb);rows.append([j,k,i+1,*a,*n,rb,rh,tw,*cp])
assert core.is_watertight and all(m.is_watertight for m in supports)
assert len(rows)==49
print('roof/support sections',len(contacts), 'positive',sum(c[2]>1e-5 for c in contacts), 'minimum overlap',min(c[2] for c in contacts),flush=True)
with open(D/'bijamandal_v8_junction_checks.csv','w') as f:
 w=csv.writer(f);w.writerow(['ratha','tier','intersection_m2','roof_section_m2']);w.writerows(contacts)
with open(D/'bijamandal_v8_quadrant_trajectories.csv','w') as f:
 w=csv.writer(f);w.writerow(['ratha','variant','tier','anchor_x','anchor_y','normal_x','normal_y','roof_base_z','roof_height','roof_width','axis_x_at_base','axis_y_at_base']);w.writerows(rows)
S.export(D/'bijamandal_v8_quadrant.glb');print('exported',S.bounds,len(parts),flush=True)
def render(az,el,name,zlo=0,zhi=TOP):
 az,el=np.radians([az,el]);view=np.array([np.cos(el)*np.cos(az),np.cos(el)*np.sin(az),np.sin(el)]);right=np.array([-np.sin(az),np.cos(az),0]);up=np.cross(view,right);basis=np.stack([right,up,view],1)
 W,Hp=1100,1550 if zlo==0 else 1100;extent=26 if zlo==0 else 18
 corners=np.array([[x,y,z] for x in [0,extent] for y in [-extent,0] for z in [zlo,zhi]]);pr=corners@basis;lo,hi=pr[:,:2].min(0),pr[:,:2].max(0);sc=min((W-100)/(hi[0]-lo[0]),(Hp-160)/(hi[1]-lo[1]));mid=(lo+hi)/2
 canvas=np.full((Hp,W,3),[242,238,230],dtype=np.uint8);buf=np.full((Hp,W),-1e20);light=view*.42+np.array([.35,-.45,.85]);light/=np.linalg.norm(light)
 for label,m in parts:
  if m.bounds[1,2]<zlo or m.bounds[0,2]>zhi:continue
  verts=np.asarray(m.vertices);faces=np.asarray(m.faces);norm=np.asarray(m.face_normals);pr=verts@basis;vis=np.flatnonzero((norm@view>1e-8)&(verts[faces,2].min(1)>=zlo-.01)&(verts[faces,2].max(1)<=zhi+.01));pix=np.empty((len(verts),2));pix[:,0]=(pr[:,0]-mid[0])*sc+W/2;pix[:,1]=-(pr[:,1]-mid[1])*sc+Hp/2+12
  rgb=np.clip(m.visual.face_colors[:,:3]*(.36+.64*np.clip(norm@light,0,1))[:,None],0,255).astype(np.uint8);old.paint(pix,pr[:,2].copy(),faces,rgb,vis,canvas,buf)
 im=Image.fromarray(canvas);d=ImageDraw.Draw(im);font=lambda n:ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',n)
 d.text((30,22),'BIJAMANDAL / V8 QUADRANT',font=font(29),fill='#59442f');d.text((30,61),name.replace('_',' ').title()+' | continuous ratha study',font=font(21),fill='#59442f');d.text((30,Hp-36),'Comparative reconstruction | crown, stairs and cardinal ornament omitted',font=font(16),fill='#59442f');im.save(D/f'bijamandal_v8_{name}.png')
render(-45,11,'quadrant');render(-90,0,'junction',10.9,39.0)
print('renders done',flush=True)
