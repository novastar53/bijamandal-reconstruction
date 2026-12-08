"""Bijamandal v6.0: conjectural exterior assembled from the eight component GLBs.
Run beside the component files. Z-up internally, Y-up GLB. Additional recessed
stairs and unassigned interior are comparative design choices, not survey data.
"""
from pathlib import Path
import numpy as np, trimesh as tm
from shapely.geometry import box,LineString
from shapely.affinity import scale
from shapely.ops import unary_union,polygonize
from shapely import constrained_delaunay_triangles
from PIL import Image,ImageDraw,ImageFont
from numba import njit
from adhisthana_v1 import plans,loft
from sopana_v1 import stepped_prism
D=Path(__file__).resolve().parent; B=23/19; V=5*B; J=8*B; C=3*B; BASE=5.14; START=BASE+V+J+C; H=83.34; SHOULDER=H-9.8; TOP=SHOULDER-1.2
TIER=np.array([3*B,5,4.625,4.25,3.875,3.5,3.125]);TIER[1:]*=(TOP-START-TIER[0])/TIER[1:].sum()
UP=tm.transformations.rotation_matrix(np.pi/2,[1,0,0]); DOWN=np.linalg.inv(UP); S=tm.Scene(); A={}; P=[]
def read(file):
 s=tm.load(D/file,force='scene');d={}
 for node in s.graph.nodes_geometry:
  T,key=s.graph[node];m=s.geometry[key].copy();m.apply_transform(UP@T);d[node]=m
 return d
def asset(name,meshes):
 A[name]=meshes
 for k,m in meshes.items():S.geometry[name+'/'+k]=m
def instance(name,tag,xyz=(0,0,0),angle=0,sc=(1,1,1)):
 T=tm.transformations.translation_matrix(xyz)@tm.transformations.rotation_matrix(angle,[0,0,1])@np.diag([*sc,1]);P.append((name,T))
 for k in A[name]:S.graph.update(frame_to=tag+'/'+k,frame_from=S.graph.base_frame,matrix=DOWN@T,geometry=name+'/'+k)
def color(m,c):m.visual.face_colors=np.tile([*c,255],(len(m.faces),1));return m
def unique(name,m,c=(166,130,103)):asset(name,{'mesh':color(m,c)});instance(name,name)
def trim(m,axis,limit,sgn):
 if not len(m.faces):return m
 d=(m.vertices[:,axis]-limit)*sgn
 if d.min()>=-1e-7:return m
 if d.max()<=1e-7:return tm.Trimesh()
 norm=np.zeros(3);norm[axis]=sgn;org=np.zeros(3);org[axis]=limit
 seg=tm.intersections.mesh_plane(m,norm,org);out=tm.intersections.slice_mesh_plane(m,norm,org,cap=False)
 if out is None or not len(out.faces):return tm.Trimesh()
 ax=[i for i in range(3) if i!=axis];vv=[];ff=[]
 for p in polygonize([LineString(np.round(s[:,ax],6)) for s in seg if np.linalg.norm(s[0]-s[1])>1e-7]):
  for tr in constrained_delaunay_triangles(p).geoms:
   q=np.array(tr.exterior.coords)[:3];v=np.empty((3,3));v[:,axis]=limit;v[:,ax]=q;k=len(vv);vv.extend(v);f=[k,k+1,k+2]
   if np.dot(np.cross(v[1]-v[0],v[2]-v[0]),norm)>0:f=f[::-1]
   ff.append(f)
 if ff:
  cap=tm.Trimesh(vv,ff,process=True);cap.visual.face_colors=np.tile(m.visual.face_colors[0],(len(cap.faces),1));out=tm.util.concatenate([out,cap]);out.merge_vertices()
 return out
def notch(m,w,r):
 pieces=[]
 for i,(xl,xh) in enumerate([(-100,-w),(-w,w),(w,100)]):
  a=trim(trim(m,0,xl,1),0,xh,-1)
  for j,(yl,yh) in enumerate([(-100,-w),(-w,w),(w,100)]):
   b=trim(trim(a,1,yl,1),1,yh,-1)
   if i==1 and j!=1:b=trim(b,1,-r if j==0 else r,1 if j==0 else -1)
   if j==1 and i!=1:b=trim(b,0,-r if i==0 else r,1 if i==0 else -1)
   if len(b.faces):pieces.append(b)
 return tm.util.concatenate(pieces)
def rad(p,a):
 v=np.array([np.cos(a),np.sin(a)]);g=p.boundary.intersection(LineString([(0,0),tuple(v*100)]));return max(np.linalg.norm(np.array(x.coords)[0]) for x in (g.geoms if hasattr(g,'geoms') else [g]) if not x.is_empty)
def taper(z):return 1-.4*np.clip((z-START)/(SHOULDER-START),0,1)**1.85
def run():
 _,p=plans();print('Base',flush=True);g=read('adhisthana_v1.glb')
 for k,m in g.items():
  i=int(k[:2]);
  if i>=2:g[k]=color(notch(m,1.91,18.18 if i<=6 else 9.4),[(167,130,103),(173,137,109),(177,141,112)][i%3])
 asset('adhisthana',g);instance('adhisthana','base');asset('stairs',read('sopana_v1_cardinal.glb'));instance('stairs','four_stairs')
 asset('extra_flight',{'mesh':color(stepped_prism(-1.9,1.9,-18.2,-9.4,BASE,V,22),(180,143,111))})
 for q in range(4):instance('extra_flight',f'extra_{q}',angle=q*np.pi/2)
 # Reuse the already-developed faceted core and cornice, not the low-detail ornament.
 prev=read('bijamandal_v5_1.glb');print('Core groups',list(prev),flush=True)
 wall=prev['04_jangha_core'];unique('wall_shell',notch(wall,2.05,5.0));unique('cornice',prev['10_cornice'],(179,143,112));unique('shikhara_core',prev['11_shikhara_core'],(157,122,96));unique('vedi',prev['16_vedi'])
 for name,file in [('crown','crown_v1.glb'),('jangha','jangha_v1.glb'),('portal','portal_v1.glb'),('kuta','kutastambha_v2.glb'),('mahanasi','mahanasi_v1.glb')]:asset(name,read(file))
 instance('crown','crown',xyz=(0,0,SHOULDER));angles=[np.deg2rad(q*90+i*11.25) for q in range(4) for i in range(1,8)];print('Wall and portals',flush=True)
 for i,a in enumerate(angles):
  v=np.array([np.cos(a),np.sin(a)]);r=rad(p,a);w=1.45 if i%7 in (0,6) else 1.8;instance('jangha',f'wall_{i}',xyz=(*(v*(r-.04)),BASE+V),angle=a+np.pi/2,sc=(w/.35,4.,J))
 for q in range(4):
  a=q*np.pi/2;v=np.array([np.cos(a),np.sin(a)]);instance('portal',f'portal_{q}',xyz=(*(v*17.4),BASE+.30),angle=a+np.pi/2,sc=(5.6/.76,4.3,12.7))
 print('Kuta tiers',flush=True);roof={}
 for k,m in A['kuta'].items():
  if m.bounds[1,2]>.5:
   mm=trim(m.copy(),2,.5,1)
   if len(mm.faces):mm.apply_translation([0,0,-.5]);roof[k]=color(mm,tuple(np.asarray(m.visual.face_colors[0,:3]).astype(int)))
 asset('kuta_roof',roof);
 # Compact exposed pillar and elongated roof: a Bhojpur-inspired integration variant.
 for m in A['kuta'].values():
  v=m.vertices.copy();zv=v[:,2];v[:,2]=np.where(zv<=.5,zv*.60,.30+(zv-.5)*1.40);m.vertices=v
 z=START
 for k,h in enumerate(TIER):
  for i,a in enumerate(angles):
   v=np.array([np.cos(a),np.sin(a)]);t=taper(z+h*.5);r=rad(p,a)*t;w=min(2.70*t,.70*h if k else 2.30*t);depth=w*.95;radius=r+.44;instance('kuta_roof' if k==0 else 'kuta',f'tier_{k+1}_chain_{i+1}',xyz=(*(v*radius),z),angle=a+np.pi/2,sc=(w/.48,depth/.48,h*(2 if k==0 else 1)))
  z+=h

 # Solid tapering spines behind the detailed reliefs; hide gaps without burying carving.
 def spine(a,outer,width,inner,z0,z1):
  v=np.array([np.cos(a),np.sin(a)]);u=np.array([-v[1],v[0]]);verts=[];faces=[];zs=np.linspace(z0,z1,36)
  for zz in zs:
   t=taper(zz);rr=outer*t;ii=inner*t;ww=width*t/2
   for x,y in [(-ww,ii),(ww,ii),(ww,rr),(-ww,rr)]:verts.append([*(x*u+y*v),zz])
  for i in range(len(zs)-1):
   for j in range(4):k=i*4+j;l=i*4+(j+1)%4;faces.extend([[k,l,l+4],[k,l+4,k+4]])
  faces.extend([[0,2,1],[0,3,2],[len(verts)-4,len(verts)-3,len(verts)-2],[len(verts)-4,len(verts)-2,len(verts)-1]])
  m=tm.Trimesh(verts,faces,process=True);m.fix_normals();return m
 backs=[]
 for i,a in enumerate(angles):
  r=rad(p,a);backs.append(spine(a,r-.85,1.25,.65*r,START,TOP))
 for q in range(4):backs.append(spine(q*np.pi/2,17-.10,3.55,11.5,START,SHOULDER))
 unique('integrated_tower_spines',tm.util.concatenate(backs),(161,126,101))
 # Projecting cardinal masonry connects portal frames with the wall shell.
 supports=[]
 for q in range(4):
  T=tm.transformations.rotation_matrix(q*np.pi/2,[0,0,1]);
  for side in [-1,1]:
   m=tm.creation.box([.72,3.0,J]);m.apply_translation([side*2.44,-15.5,BASE+V+J/2]);m.apply_transform(T);supports.append(m)
  m=tm.creation.box([5.0,3.0,2.75]);m.apply_translation([0,-15.5,BASE+V+J-1.375]);m.apply_transform(T);supports.append(m)
 unique('cardinal_bhadra_masonry',tm.util.concatenate(supports),(166,130,103))
 print('Latas',flush=True);tiles=read('gavaksha_v1.glb');z0=START+4.5
 for k in range(10):
  a=z0+(TOP-z0)*k/10;b=z0+(TOP-z0)*(k+1)/10;d={}
  for key,m in tiles.items():
   mm=m.copy();v=mm.vertices.copy();zz=a+v[:,2]/3*(b-a);t=taper(zz);v[:,0]*=3.5/3.55*t;v[:,1]*=.65*t;v[:,1]-=17*t;v[:,2]=zz;mm.vertices=v;d[key]=mm
  name=f'lata_{k:02}';asset(name,d)
  for q in range(4):instance(name,f'lata_{q}_panel_{k}',angle=q*np.pi/2)
 for q in range(4):
  a=q*np.pi/2;v=np.array([np.cos(a),np.sin(a)]);instance('mahanasi',f'mahanasi_{q}',xyz=(*(v*16.85),START-.05),angle=a+np.pi/2,sc=(6.0,4.5,5.0/.91))
 print('Export',flush=True);S.export(D/'bijamandal_v6.glb');print('bounds',S.bounds,'unique',len(S.geometry),'nodes',len(S.graph.nodes_geometry),flush=True)
 for az,el,suffix in [(-62,14,'perspective'),(-90,0,'elevation'),(-55,46,'aerial')]:render(az,el,suffix)
@njit(cache=True)
def paint(pix,depth,faces,colors,visible,canvas,buf):
 H,W=canvas.shape[:2]
 for j in visible:
  i0,i1,i2=faces[j];x0,y0=pix[i0];x1,y1=pix[i1];x2,y2=pix[i2];d0,d1,d2=depth[i0],depth[i1],depth[i2];det=(y1-y2)*(x0-x2)+(x2-x1)*(y0-y2)
  if abs(det)<.012:continue
  for y in range(max(0,int(np.floor(min(y0,y1,y2)))),min(H,int(np.ceil(max(y0,y1,y2)))+1)):
   for x in range(max(0,int(np.floor(min(x0,x1,x2)))),min(W,int(np.ceil(max(x0,x1,x2)))+1)):
    a=((y1-y2)*(x+.5-x2)+(x2-x1)*(y+.5-y2))/det;b=((y2-y0)*(x+.5-x2)+(x0-x2)*(y+.5-y2))/det;c=1-a-b
    if min(a,b,c)>=-1e-6:
     z=a*d0+b*d1+c*d2
     if z>buf[y,x]:buf[y,x]=z;canvas[y,x]=colors[j]
def render(az,el,suffix):
 print('Rendering',suffix,flush=True);az,el=np.radians([az,el]);view=np.array([np.cos(el)*np.cos(az),np.cos(el)*np.sin(az),np.sin(el)]);right=np.array([-np.sin(az),np.cos(az),0]);up=np.cross(view,right);basis=np.stack([right,up,view],1);W,Hp=1400,1600
 corners=np.array([[x,y,z] for x in [-28.2,28.2] for y in [-28.2,28.2] for z in [0,H]]);pr=corners@basis;lo,hi=pr[:,:2].min(0),pr[:,:2].max(0);s=min((W-100)/(hi[0]-lo[0]),(Hp-155)/(hi[1]-lo[1]));mid=(lo+hi)/2;canvas=np.full((Hp,W,3),[242,238,230],dtype=np.uint8);buf=np.full((Hp,W),-1e20);light=view*.4+np.array([-.36,-.50,.85]);light/=np.linalg.norm(light);cache={}
 for name,T in P:
  if name not in cache:
   m=tm.util.concatenate(list(A[name].values()));cache[name]=(np.asarray(m.vertices),np.asarray(m.faces),np.asarray(m.face_normals),np.asarray(m.visual.face_colors[:,:3]))
  verts,faces,norm,colors=cache[name];lin=T[:3,:3];proj=verts@(lin.T@basis)+T[:3,3]@basis;nn=norm@np.linalg.inv(lin);nn/=np.maximum(np.linalg.norm(nn,axis=1)[:,None],1e-9);visible=np.flatnonzero(nn@view>1e-8);pix=np.empty((len(verts),2));pix[:,0]=(proj[:,0]-mid[0])*s+W/2;pix[:,1]=-(proj[:,1]-mid[1])*s+Hp/2+10;shade=.38+.62*np.clip(nn@light,0,1);rgb=np.clip(colors*shade[:,None],0,255).astype(np.uint8);paint(pix,proj[:,2].copy(),faces,rgb,visible,canvas,buf)
 im=Image.fromarray(canvas);dr=ImageDraw.Draw(im);f=lambda n:ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',n);dr.text((30,22),'BIJAMANDAL / V6.0',font=f(27),fill=(73,55,39));dr.text((30,62),suffix.capitalize()+' | 83.34 m nominal height',font=f(20),fill=(90,73,56));dr.text((30,Hp-35),'Conjectural Paramara reconstruction | metres',font=f(18),fill=(90,73,56));im.save(D/f'bijamandal_v6_{suffix}.png')
if __name__=='__main__':run()
