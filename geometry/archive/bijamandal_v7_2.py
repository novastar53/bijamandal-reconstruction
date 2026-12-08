"""Bijamandal v7.2: conjectural exterior assembled from the eight component GLBs.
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
PROFILE=np.genfromtxt(D/'bijamandal_v7_smooth_profile.csv',delimiter=',',names=True)
TRACE=np.genfromtxt(D/'bijamandal_v7_tier_trace.csv',delimiter=',',names=True)
SCHEDULE=np.genfromtxt(D/'kutastambha_v3_tier_schedule.csv',delimiter=',',names=True)
def taper(z):return np.interp(z,PROFILE['model_z_m'],PROFILE['width_m_if_34m_cornice'])/34
# Approximate pixel measurements from Hardy fig. 2.74, image(6).webp.
REF_X=514.; REF_SCALE=34/430
REF_CENTERS=np.array([[398,439,464],[402,445,466],[414,447,468],[425,456,472],[438,461,480],[448,466,482],[458,474,486]],float)
REF_WIDTHS=np.array([[43,24,19],[43,24,19],[38,23,17],[34,21,16],[31,19,15],[24,16,13],[19,14,11]],float)
CORE=.87
ANCHOR=.91
def core_mesh(p):
 from shapely.geometry import Polygon
 from shapely.geometry.polygon import orient
 p=orient(p,1);xy=np.array(p.exterior.coords)[:-1];n=len(xy);zs=np.linspace(START,SHOULDER,120)
 verts=np.concatenate([np.c_[xy*CORE*taper(z),np.full(n,z)] for z in zs]).tolist();faces=[]
 for j in range(len(zs)-1):
  for i in range(n):
   a=j*n+i;b=j*n+(i+1)%n;faces.extend([[a,b,b+n],[a,b+n,a+n]])
 for j in (0,len(zs)-1):
  for tri in constrained_delaunay_triangles(Polygon(xy*CORE*taper(zs[j]))).geoms:
   q=np.array(orient(tri,1).exterior.coords)[:3];k=len(verts);verts.extend(np.c_[q,np.full(3,zs[j])]);faces.append([k,k+1,k+2] if j else [k,k+2,k+1])
 m=tm.Trimesh(verts,faces,process=True);m.fix_normals();return m

def facet_chains(p):
 xy=np.asarray(p.exterior.coords);arr=[]
 for a,b in zip(xy[:-1],xy[1:]):
  c=(a+b)/2
  if c[0]>0 and c[1]<0 and c[0]<-c[1] and abs(a[1]-b[1])<1e-6 and abs(a[0]-b[0])>1.5:arr.append(c)
 arr=sorted(arr,key=lambda a:a[0]);assert len(arr)==3,arr
 corner=max((q for q in xy if q[0]>0 and q[1]<0 and abs(q[0]+q[1])<1e-6),key=lambda q:np.linalg.norm(q))
 return [('C',arr[0],0),('B',arr[1],0),('A',arr[2],0),('A',corner,np.pi/4)]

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
 wall=prev['04_jangha_core'];unique('wall_shell',notch(wall,2.05,5.0));unique('cornice',prev['10_cornice'],(179,143,112));unique('shikhara_core',core_mesh(p),(157,122,96));print('Core watertight',A['shikhara_core']['mesh'].is_watertight,flush=True);collar=tm.creation.cylinder(radius=17*taper(SHOULDER)*.88,height=1.15,sections=100);collar.apply_translation([0,0,SHOULDER-.575]);unique('vedi',collar)
 for name,file in [('crown','crown_v1.glb'),('jangha','jangha_v1.glb'),('portal','portal_v1.glb'),('mahanasi','mahanasi_v1.glb')]:asset(name,read(file))
 instance('crown','crown',xyz=(0,0,SHOULDER),sc=(.91*34*taper(SHOULDER)/17,.91*34*taper(SHOULDER)/17,1));angles=[np.deg2rad(q*90+i*11.25) for q in range(4) for i in range(1,8)];print('Wall and portals',flush=True)
 for i,a in enumerate(angles):
  v=np.array([np.cos(a),np.sin(a)]);r=rad(p,a);w=1.45 if i%7 in (0,6) else 1.8;instance('jangha',f'wall_{i}',xyz=(*(v*(r-.04)),BASE+V),angle=a+np.pi/2,sc=(w/.35,4.,J))
 for q in range(4):
  a=q*np.pi/2;v=np.array([np.cos(a),np.sin(a)]);instance('portal',f'portal_{q}',xyz=(*(v*17.4),BASE+.30),angle=a+np.pi/2,sc=(5.6/.76,4.3,12.7))
 print('Kuta tiers',flush=True);placements=[]
 # Separate roof and shaft assets preserve instancing and avoid stretching the roof to fill the tier.
 for kind in 'ABC':
  src=read(f'kutastambha_v3_{kind}.glb');rr={};ss={}
  for key,m in src.items():
   if m.bounds[1,2]>.500001:
    mm=trim(m.copy(),2,.5,1)
    if len(mm.faces):mm.apply_translation([0,0,-.5]);rr[key]=mm
   if m.bounds[0,2]<.499999:
    mm=trim(m.copy(),2,.5,-1)
    if len(mm.faces):ss[key]=mm
  asset('roof_'+kind,rr);asset('shaft_'+kind,ss)
 for i in range(7):
  rb=float(TRACE['roof_base_model_z_m'][i]);rh=float(SCHEDULE['smoothed_roof_height_m'][i]);bottom=START if i==0 else float(TRACE['roof_base_model_z_m'][i-1]+SCHEDULE['smoothed_roof_height_m'][i-1]);nom={'A':.49,'B':.38,'C':.29};emb={'A':.19,'B':.28,'C':.36}
  for j,(kind,anchor,angle) in enumerate(facet_chains(p)):
   idx={'A':0,'B':1,'C':2}[kind]; target_x=(REF_X-REF_CENTERS[i,idx])*REF_SCALE
   tw=REF_WIDTHS[i,idx]*REF_SCALE
   w=max(tw*1.18,float(SCHEDULE[f'{kind}_width_m'][i])*.8);embed=emb[kind]
   if j==3:
    target_x=(REF_X-REF_CENTERS[i,0])*REF_SCALE+REF_WIDTHS[i,0]*REF_SCALE*.28
    tw=REF_WIDTHS[i,0]*REF_SCALE*.48;w=tw*1.12;embed=.31
   if j==2:w=min(w,tw*1.08)
   tangent_scale=tw/w
   for q in range(4):
    for mirror in ([False,True] if j!=3 else [False]):
     a=q*np.pi/2;R=np.array([[np.cos(a),-np.sin(a)],[np.sin(a),np.cos(a)]]);M=np.diag([-1 if mirror else 1,1]);pos=R@M@anchor;ang=a+(-angle if mirror else angle);normal=np.array([np.sin(ang),-np.cos(ang)]);scale=w/nom[kind];tag=f'tier_{i+1}_{j}_{q}_{int(mirror)}';tt=taper(rb+.35*rh); depth0=-anchor[1]*ANCHOR*tt
     if j==3:local=np.array([target_x,-target_x])
     else:local=np.array([target_x,-max(depth0+(.5-embed)*w,target_x+(.95 if kind=='A' else .55)*tw)])
     rpos=R@M@local
     instance('roof_'+kind,tag+'_roof',xyz=(*rpos,rb),angle=ang,sc=(scale*tangent_scale,scale,2*rh))
     if i>0:
      spos=rpos.copy()
      instance('shaft_'+kind,tag+'_shaft',xyz=(*spos,bottom),angle=ang,sc=(scale*tangent_scale,scale,2*(rb-bottom)))
     placements.append((i+1,kind,j,q,mirror,*rpos,rb,rh,w*tangent_scale,w,embed))
  print('Tier',i+1,flush=True)
 assert len(placements)==196
 # Recessed attachment masonry for the repositioned chains.
 ribs=[]
 for i,kind,j,q,mir,x,y,z,rh,tw,rw,embed in placements:
  a=q*np.pi/2+(np.pi/4 if j==3 else 0)
  outward=np.array([np.sin(a),-np.cos(a)]);center=np.array([x,y]);inner=center-outward*(rw*.5+3.8);outer=center-outward*(rw*.5-.15)
  bottom=START if i==1 else float(TRACE['roof_base_model_z_m'][i-2]+SCHEDULE['smoothed_roof_height_m'][i-2]);top=z+rh*.72
  m=tm.creation.box([max(.25,tw*.68),np.linalg.norm(outer-inner),max(.1,top-bottom)]);m.apply_transform(tm.transformations.rotation_matrix(a,[0,0,1]));m.apply_translation([*((inner+outer)/2),(top+bottom)/2]);ribs.append(m)
 unique('faceted_shrine_backings',tm.util.concatenate(ribs),(157,122,96))
 import csv
 with open(D/'bijamandal_v7_2_chain_placement.csv','w') as file:
  w=csv.writer(file);w.writerow(['bhumi','variant','facet_index','quarter','reflected','roof_center_x_m','roof_center_y_m','roof_base_z_m','roof_height_m','tangential_width_m','radial_width_m','nominal_embedment_fraction']);w.writerows(placements)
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
 for q in range(4):backs.append(spine(q*np.pi/2,17-.10,3.55,12.8,START,SHOULDER))
 unique('integrated_tower_spines',tm.util.concatenate(backs),(161,126,101))
 # Continuous edge ribs on cardinal lata, following the same taper.
 edge=[]
 for q in range(4):
  a=q*np.pi/2;v=np.array([np.cos(a),np.sin(a)]);u=np.array([-v[1],v[0]])
  for sign in [-1,1]:
   for off,out,th in [(1.67,17.02,.18),(1.95,16.74,.26),(2.21,16.48,.17)]:
    vs=[];fs=[];zs=np.linspace(START,SHOULDER,70)
    for z in zs:
     t=taper(z)
     for dx,dy in [(-1,-1),(1,-1),(1,1),(-1,1)]:vs.append([*((sign*off+dx*th/2)*t*u+(out+dy*th/2)*t*v),z])
    for k in range(len(zs)-1):
     for j in range(4):
      i=k*4+j;n=k*4+(j+1)%4;fs.extend([[i,n,n+4],[i,n+4,i+4]])
    k=len(vs)-4;fs.extend([[0,2,1],[0,3,2],[k,k+1,k+2],[k,k+2,k+3]])
    m=tm.Trimesh(vs,fs,process=True);m.fix_normals();edge.append(m)
 unique('lata_edge_mouldings',tm.util.concatenate(edge),(183,147,113))
 # Shallow shoulder mouldings, retaining seven bhumis.
 from shapely.affinity import scale as pscale
 for i,(z,h,mult) in enumerate([(70.7,.30,1.025),(71.15,.25,1.02),(71.70,.33,1.025),(72.05,.22,1.015),(72.60,.34,1.02)]):
  pp=pscale(p,CORE*taper(z)*mult,CORE*taper(z)*mult,origin=(0,0))
  m=loft(pp,[(z,0),(z+h,0)],(178,141,110));unique(f'shoulder_moulding_{i}',m,(178,141,110))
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
  a=z0+(SHOULDER-.20-z0)*k/10;b=z0+(SHOULDER-.20-z0)*(k+1)/10;d={}
  for key,m in tiles.items():
   mm=m.copy();v=mm.vertices.copy();zz=a+v[:,2]/3*(b-a);t=taper(zz);v[:,0]*=3.5/3.55*t;v[:,1]*=.65*t;v[:,1]-=17*t;v[:,2]=zz;mm.vertices=v;d[key]=mm
  name=f'lata_{k:02}';asset(name,d)
  for q in range(4):instance(name,f'lata_{q}_panel_{k}',angle=q*np.pi/2)
 for q in range(4):
  a=q*np.pi/2;v=np.array([np.cos(a),np.sin(a)]);instance('mahanasi',f'mahanasi_{q}',xyz=(*(v*(17*taper(START)-.1)),START-.05),angle=a+np.pi/2,sc=(6.0,4.5,5.0/.91))
 print('Export',flush=True);S.export(D/'bijamandal_v7_2.glb');print('bounds',S.bounds,'unique',len(S.geometry),'nodes',len(S.graph.nodes_geometry),flush=True)
 for az,el,suffix in [(-90,0,'elevation'),(-62,14,'perspective')]:render(az,el,suffix)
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
 print('Rendering',suffix,flush=True);az,el=np.radians([az,el]);view=np.array([np.cos(el)*np.cos(az),np.cos(el)*np.sin(az),np.sin(el)]);right=np.array([-np.sin(az),np.cos(az),0]);up=np.cross(view,right);basis=np.stack([right,up,view],1);W,Hp=1500,1850
 corners=np.array([[x,y,z] for x in [-28.2,28.2] for y in [-28.2,28.2] for z in [0,H]]);pr=corners@basis;lo,hi=pr[:,:2].min(0),pr[:,:2].max(0);s=min((W-140)/(hi[0]-lo[0]),(Hp-210)/(hi[1]-lo[1]));mid=(lo+hi)/2;canvas=np.full((Hp,W,3),[242,238,230],dtype=np.uint8);buf=np.full((Hp,W),-1e20);light=view*.4+np.array([-.36,-.50,.85]);light/=np.linalg.norm(light);cache={}
 for name,T in P:
  if name not in cache:
   m=tm.util.concatenate(list(A[name].values()));cache[name]=(np.asarray(m.vertices),np.asarray(m.faces),np.asarray(m.face_normals),np.asarray(m.visual.face_colors[:,:3]))
  verts,faces,norm,colors=cache[name];lin=T[:3,:3];proj=verts@(lin.T@basis)+T[:3,3]@basis;nn=norm@np.linalg.inv(lin);nn/=np.maximum(np.linalg.norm(nn,axis=1)[:,None],1e-9);visible=np.flatnonzero(nn@view>1e-8);pix=np.empty((len(verts),2));pix[:,0]=(proj[:,0]-mid[0])*s+W/2;pix[:,1]=-(proj[:,1]-mid[1])*s+Hp/2+10;shade=.38+.62*np.clip(nn@light,0,1);rgb=np.clip(colors*shade[:,None],0,255).astype(np.uint8);paint(pix,proj[:,2].copy(),faces,rgb,visible,canvas,buf)
 im=Image.fromarray(canvas);dr=ImageDraw.Draw(im);f=lambda n:ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',n);dr.text((30,22),'BIJAMANDAL / V7.2',font=f(34),fill=(73,55,39));dr.text((30,62),suffix.capitalize()+' | 83.34 m nominal height',font=f(24),fill=(90,73,56));dr.text((30,Hp-35),'Conjectural Paramara reconstruction | metres',font=f(18),fill=(90,73,56));im.save(D/f'bijamandal_v7_2_{suffix}.png')
if __name__=='__main__':run()
