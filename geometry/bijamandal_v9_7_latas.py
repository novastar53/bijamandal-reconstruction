"""V9.7 comparative cardinal relief; run alongside v9.6, its dependencies and v1 relief GLBs. Metres, Z-up internally."""
import inspect,json
import numpy as np,trimesh as tm
from shapely.geometry import Polygon,box
from shapely.affinity import scale,rotate
from shapely.ops import unary_union
from bijamandal_v9_4_first_bhumi import P,Z2,Z3,H,rad,roof,caploft,D,T,Ti
from bijamandal_v9_6_seven_bhumi import taper,span,heights,S,shape
from bijamandal_v9_2_base import inputs
from bijamandal_v9_plan import build_plan
import bijamandal_v9_3_jangha as wall
from bijamandal_v9_3_jangha import Image,ImageDraw,ImageFont,raster
trimesh=tm
exec(inspect.getsource(wall.render).replace('V9.3','V9.7').replace('v9_3_','v9_7_').replace('open sanctum | missing upper base and portals deferred','cardinal relief | crown, portals and upper base deferred'))
_,_,upper,_=inputs();base=upper.buffer(-1.04,join_style=2,mitre_limit=2);TOP=Z2+span
MAZ=Z2-.12; MAH=4.9; MAW=5.05; LZ=MAZ+MAH-.35; LW=3.55; N=10
R=rad(base,np.array([1.,0.]))
def f(z):return float(taper(max(z,Z3)))
def radius(z):return R*f(z) if z>=Z3 else R+.32*np.clip((Z3-z)/H,0,1)
def core(z):return scale(base,xfact=f(z),yfact=f(z),origin=(0,0)) if z>=Z3 else upper.buffer(-(.72+.32*np.clip((z-Z2)/H,0,1)),join_style=2,mitre_limit=2)
def cross(width,r,b):
 w=width/2
 return np.array([[b,-w],[r-.30,-w],[r-.30,-.80*w],[r,-.80*w],[r,.80*w],[r-.30,.80*w],[r-.30,w],[b,w]])
def load_asset(fn):
 sc=tm.load(D/fn,force='scene');out={}
 for node in sc.graph.nodes_geometry:
  mat,key=sc.graph[node];m=sc.geometry[key].copy();m.apply_transform(Ti@mat);out[node]=m
 return out
def instances(sc,tag,m):
 sc.geometry[tag]=m
 for q in range(4):sc.graph.update(frame_to=f'{tag}_{q}',matrix=T@tm.transformations.rotation_matrix(q*np.pi/2,[0,0,1]),geometry=tag)
def warp(m,z0,z1,width,dep,srcw,srch,kind):
 v=m.vertices.copy();zz=z0+v[:,2]/srch*(z1-z0);fac=np.array([f(z) for z in zz]) if kind=='lata' else np.ones(len(zz));rr=np.array([radius(z) for z in zz]);off=.06 if kind=='lata' else .56;v[:,:]=np.c_[rr+off-v[:,1]*dep*fac,v[:,0]*width/srcw*fac,zz];m.vertices=v;m.fix_normals();return m

def validate():
 rows=sorted([r for r in build_plan()['rows'] if r['kind'] in ('karna','intermediate','optional embedded nandi')],key=lambda r:r['angle_deg'])
 checks=[];zs=np.unique(np.r_[np.linspace(Z2,Z3,79),np.loadtxt(D/'bijamandal_v9_6_sections.csv',delimiter=',',skiprows=1)[:,0],LZ,MAZ+MAH]);edges=Z3+np.r_[0,np.cumsum(heights)]
 for z in zs:
  c=core(z)
  if z<=Z3+1e-8:rr=[roof(r,np.clip((z-Z2)/H,0,1),c,1) for r in rows]
  else:
   k=min(5,np.searchsorted(edges,z,side='right')-1);t=np.clip((z-edges[k])/heights[k],0,1);target=[.96,.888,.816,.744,.672,.600][k];last=[1,.96,.888,.816,.744,.672][k]
   if t<=.5:w,d=[np.interp(2*t,S[:,0],S[:,i]) for i in [1,2]];factor=last+(target-last)*2*t
   else:w,d=[np.interp(2*t-1,P[:,0],P[:,i]) for i in [1,2]];factor=target
   g=factor*taper(z);rr=[shape(r,c,(1.02 if r['kind']=='optional embedded nandi' else 2.8)*g*w,(1.45 if r['kind']=='optional embedded nandi' else 2.45)*g*d) for r in rows]
  env=[];r0=radius(z)
  if z<=MAZ+MAH+1e-8:env.append(box(r0-5.5,-MAW/2,r0+.56+.124*5.,MAW/2))
  if z>=LZ-1e-8:env.append(box(r0-5.5*f(z),-LW/2*f(z),r0+.06+.142*1.7*f(z),LW/2*f(z)))
  if not env:continue
  e=unary_union(env);ex=[Polygon(p).difference(c) for p in rr];allenv=[rotate(e,q*90,origin=(0,0)).difference(c) for q in range(4)];gap=min(a.distance(b) for a in allenv for b in ex);ov=max(a.intersection(b).area for a in allenv for b in ex);checks.append([z,gap,ov,e.intersection(c).area])
 a=np.array(checks);print('cardinal envelope checks',len(a),a[:,1].min(),a[:,2].max(),a[:,3].min(),flush=True);return a

def main():
 checks=validate();assert checks[:,2].max()<1e-8 and checks[:,3].min()>0
 sc=tm.load(D/'bijamandal_v9_6_seven_bhumi.glb',force='scene');detail=tm.Scene();new=[]
 for tag,z0,z1,w in [('mahanasi_seat',MAZ,MAZ+MAH,MAW),('lata_spine',LZ,TOP,LW)]:
  zs=np.linspace(z0,z1,150);rr=[]
  for z in zs:
   fac=f(z) if tag=='lata_spine' else 1;ww=w*fac if tag=='lata_spine' else w*(1-.29*np.clip((z-z0)/(z1-z0),0,1)**2);rr.append(cross(ww,radius(z)+(.13 if tag=='mahanasi_seat' else 0),radius(z)-5.45*fac))
  m=caploft(rr,zs,(174,137,103));new.append(m);instances(sc,tag,m);instances(detail,tag,m)
 for side in [-1,1]:
  for j,(off,ww,depth) in enumerate([(1.68,.13,.07),(1.86,.17,-.13),(2.01,.13,-.27)]):
   off*=.83;ww*=.83;zs=np.linspace(LZ,TOP,150);rr=[]
   for z in zs:
    g=f(z);r=radius(z);y=side*off*g;h=ww*g/2;rr.append(np.array([[r-.65*g,y-h],[r+depth*g,y-h],[r+depth*g,y+h],[r-.65*g,y+h]]))
   m=caploft(rr,zs,(188,148,109));new.append(m);instances(sc,f'lata_rail_{side}_{j}',m);instances(detail,f'lata_rail_{side}_{j}',m)
 tiles=load_asset('gavaksha_v1.glb');ped=load_asset('mahanasi_v1.glb')
 for k in range(N):
  z0=LZ+(TOP-LZ)*k/N;z1=LZ+(TOP-LZ)*(k+1)/N
  for name,src in tiles.items():
   m=warp(src.copy(),z0,z1,2.72,1.7,3.55,3,'lata');tag=f'lata_{k:02}_{name}';instances(sc,tag,m);instances(detail,tag,m)
 for name,src in ped.items():
  src=src.copy()
  if 'recessed_bowl' in name:
   v=src.vertices.copy();d=-v[:,1];v[:,1]=-np.interp(d,[-.109,.035],[-.075,.035]);src.vertices=v
  m=warp(src,MAZ,MAZ+MAH,MAW,5.,1,.91,'mahanasi');tag=f'mahanasi_{name}';instances(sc,tag,m);instances(detail,tag,m)
 out=D/'bijamandal_v9_7_cardinal_relief.glb';sc.export(out);detail.export(D/'bijamandal_v9_7_relief_only.glb');re=tm.load(out,force='scene');print('bounds',re.extents,'meshes',len(re.geometry),flush=True);assert np.allclose(re.extents,[51,TOP,51],atol=1e-4)
 np.savetxt(D/'bijamandal_v9_7_clearance.csv',checks,delimiter=',',header='z_m,min_conservative_exposed_gap_m,max_envelope_overlap_m2,backing_envelope_core_intersection_m2',comments='')
 info=dict(height_m=TOP,tiles_per_lata=N,motifs_rows_per_lata=3*N,mahanasi_width_m=MAW,mahanasi_height_m=MAH,lata_backing_base_width_m=LW,lata_panel_width_m=2.72,sampled_sections=len(checks),min_envelope_gap_m=float(checks[:,1].min()),max_envelope_overlap_m2=float(checks[:,2].max()),min_envelope_attachment_m2=float(checks[:,3].min()),watertight_new_backings=sum(m.is_watertight for m in new),new_backings=len(new),unique_meshes=len(re.geometry),instances=len(re.graph.nodes_geometry),note='Conservative section envelopes tested against analytic chain polygons, not exhaustive triangle intersections. Original reliefs not all watertight. Fourfold symmetry conjectural. Crown, upper vedi and portals deferred.')
 (D/'bijamandal_v9_7_checks.json').write_text(json.dumps(info,indent=2));print(info,flush=True)
# Render one mesh at a time with a common depth buffer, avoiding concatenation.
from numba import njit
src=inspect.getsource(raster.py_func).split('def raster',1)[1]
src='def paint'+src.replace('visible,canvas):','visible,canvas,buf):',1).replace(';buf=np.full((H,W),-1e20)','',1)
exec(src);paint=njit(paint)
def render(scene,az,el,suffix,title):
 az,el=np.radians([az,el]);view=np.array([np.cos(el)*np.cos(az),np.cos(el)*np.sin(az),np.sin(el)]);right=np.array([-np.sin(az),np.cos(az),0]);up=np.cross(view,right);basis=np.stack([right,up,view],1)
 if suffix=='detail':
  # one cardinal composition, cropped around pediment and low ornament
  lo=np.array([-4.,17.]);hi=np.array([4.,30.]);view=np.array([1.,0.,0.]);right=np.array([0.,1.,0.]);up=np.array([0.,0.,1.]);basis=np.stack([right,up,view],1)
 else:
  points=np.array([[x,y,z] for x in [-25.5,25.5] for y in [-25.5,25.5] for z in [0,TOP]]);p=points@basis;lo=p[:,:2].min(0);hi=p[:,:2].max(0)
 W,HH=1450,1450;ss=min((W-100)/(hi[0]-lo[0]),(HH-210)/(hi[1]-lo[1]));mid=(lo+hi)/2;canvas=np.full((HH,W,3),[246,243,236],np.uint8);buf=np.full((HH,W),-1e20);light=view*.72+right*.36+np.array([0,0,.85]);light/=np.linalg.norm(light)
 for node in scene.graph.nodes_geometry:
  if suffix=='detail' and not node.endswith('_0'):continue
  mat,key=scene.graph[node];m=scene.geometry[key];mat=Ti@mat;lin=mat[:3,:3];v=np.asarray(m.vertices);proj=v@(lin.T@basis)+mat[:3,3]@basis
  if suffix=='detail' and (proj[:,1].min()>hi[1] or proj[:,1].max()<lo[1]):continue
  nn=m.face_normals@np.linalg.inv(lin);nn/=np.maximum(np.linalg.norm(nn,axis=1)[:,None],1e-9);visible=np.flatnonzero(nn@view>1e-8);pix=proj[:,:2].copy();pix[:,0]=(pix[:,0]-mid[0])*ss+W/2;pix[:,1]=-(pix[:,1]-mid[1])*ss+HH/2;shade=.48+.52*np.clip(nn@light,0,1);rgb=np.clip(m.visual.face_colors[:,:3]*shade[:,None],0,255).astype(np.uint8);paint(pix,proj[:,2].copy(),m.faces,rgb,visible,canvas,buf)
 im=Image.fromarray(canvas);d=ImageDraw.Draw(im);font=lambda n:ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',n);d.rectangle((0,0,W,92),fill=(246,243,236));d.rectangle((0,HH-42,W,HH),fill=(246,243,236));d.text((32,20),'BIJAMANDAL / V9.7',font=font(30),fill=(62,50,38));d.text((32,56),title,font=font(21),fill=(88,72,54));d.text((32,HH-34),'Comparative model | crown, portals and upper base deferred',font=font(18),fill=(88,72,54));im.save(D/f'bijamandal_v9_7_{suffix}.png');print('render',suffix,flush=True)
if __name__=='__main__':
 import sys
 if len(sys.argv)>1:
  k=sys.argv[1];sc=tm.load(D/('bijamandal_v9_7_relief_only.glb' if k=='detail' else 'bijamandal_v9_7_cardinal_relief.glb'),force='scene');render(sc,*( (0,0,k,'Cardinal elevation | gavaksha jala and mahanasi') if k=='front' else (30,16,k,'Cardinal relief on seven-tier tower') if k=='oblique' else (15,8,k,'Isolated cardinal relief and supporting masonry')))
 else:main()
