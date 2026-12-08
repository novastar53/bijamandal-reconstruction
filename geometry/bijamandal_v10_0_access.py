"""V10.0 comparative four-entrance hypothesis; threshold at surviving platform top.
Requires v9.8 GLB, portal_v1 GLB, v9.2 and v9.3 source dependencies."""
from pathlib import Path
import json,inspect
import numpy as np,trimesh as tm
from shapely.geometry import box
from shapely.geometry.polygon import orient
from shapely.affinity import rotate
from shapely.ops import unary_union
from shapely import constrained_delaunay_triangles
from bijamandal_v9_2_base import inputs,profiles,H,L
from bijamandal_v9_3_jangha import T,Ti,PROFILE
D=Path(__file__).parent; EXTRA=5*23/19-.85; WALL_BOTTOM=H+EXTRA; FLOOR=H; HEIGHT=77.2873684210526+EXTRA
PH=9.0; PW_SCALE=7.5; CLEAR=PW_SCALE*.348; DOORH=PH*.685; SW=3.8; LAND=-20.12; END=-16.5
flights=[(5,L,.54),(13,H-L,.36)]
START=-28.2
steps=[];y=START;z=0
for k,(n,h,d) in enumerate(flights):
 for i in range(n):
  z+=h/n;steps.append((y,y+d,z,k));y+=d
 if k<1:steps.append((y,y+.7,z,k));y+=.7
steps.append((y,END,FLOOR,2))
def polys(g):return [g] if g.geom_type=='Polygon' else [p for p in g.geoms if p.geom_type=='Polygon' and p.area>1e-9]
def color(m,c):m.visual.face_colors=np.tile([*c,255],(len(m.faces),1));return m
def extrude(g,z0,z1,c):
 out=[]
 for p in polys(g):
  p=orient(p,1);v=[];f=[]
  for tri in constrained_delaunay_triangles(p).geoms:
   a=np.asarray(orient(tri,1).exterior.coords)[:3]
   for z,rev in [(z0,True),(z1,False)]:
    k=len(v);v.extend(np.c_[a,np.full(3,z)]);f.append([k,k+2,k+1] if rev else [k,k+1,k+2])
  for ring in [p.exterior,*p.interiors]:
   a=np.asarray(ring.coords)
   for u,w in zip(a[:-1],a[1:]):
    k=len(v);v.extend([[*u,z0],[*w,z0],[*w,z1],[*u,z1]]);f.extend([[k,k+1,k+2],[k,k+2,k+3]])
  m=tm.Trimesh(v,f,process=True);m.fix_normals();assert m.is_watertight and m.volume>0;out.append(color(m,c))
 return out
def axial(g):return unary_union([rotate(g,90*k,origin=(0,0)) for k in range(4)])
def cut(z):return axial(box(-SW/2,-50,SW/2,next((a for a,b,h,k in steps if h>=z-1e-9),END)))
PASSAGE=axial(box(-CLEAR/2,-40,CLEAR/2,-6.8))
FRAME_SLOT=axial(box(-2.85,-40,2.85,-15.9))
FRAME_FRONT=-18.42
def main():
 lower,_,upper,sanctum=inputs();sc=tm.load(D/'bijamandal_v9_8_crowned.glb',force='scene');out=tm.Scene();new=tm.Scene();checks=[]
 shift=np.eye(4);shift[1,3]=EXTRA
 for node in sc.graph.nodes_geometry:
  mat,key=sc.graph[node]
  if key.startswith('old_base_') or key=='old_wall_canonical_wall_shell':continue
  out.geometry[key]=sc.geometry[key];out.graph.update(frame_to=node,matrix=shift@mat,geometry=key)
 def add(name,m):
  for s in [out,new]:s.add_geometry(m,geom_name=name,node_name=name,transform=T)
 low=np.array([(0,0),(.16,0),(.17,-.14),(.42,-.14),(.43,-.30),(1,-.30),(1.01,-.12),(L,-.12)])
 bands=[('jagati',low,lower,(144,115,90))]+[(n,p,upper,[(175,140,111),(165,128,101),(182,146,116)][i%3]) for i,(n,p) in enumerate(profiles(True))]
 mid=H+EXTRA*.64
 for n,pr,a,b,c in [('kumbha',[(0,0),(.05,.15),(.1,.15),(.24,-.22),(.42,-.26),(.54,-.12),(.67,.28),(.71,.28),(.84,-.12),(.91,-.12),(1,0)],H,mid,(169,132,103)),('kalasa',[(0,0),(.1,.08),(.2,-.20),(.34,-.32),(.48,-.20),(.68,.32),(.76,.32),(.9,.10),(1,0)],mid,WALL_BOTTOM,(183,145,112))]:
  p=np.array(pr);p[:,0]=a+(b-a)*p[:,0];bands.append((n,p,upper,c))
 count=0
 for n,p,datum,c in bands:
  a,b=p[0,0],p[-1,0];zz=np.unique(np.r_[p[:,0],np.linspace(a,b,max(2,int((b-a)/.14)+1)),[h for _,_,h,_ in steps if a+1e-7<h<b-1e-7]]);zz=zz[np.r_[True,np.diff(zz)>1e-7]];ms=[]
  for a,b in zip(zz[:-1],zz[1:]):
   z=(a+b)/2;g=datum.buffer(float(np.interp(z,p[:,0],p[:,1])),join_style=2,mitre_limit=2);slot=cut(z) if z<H else PASSAGE.union(FRAME_SLOT).union(sanctum);g=g.difference(slot);assert g.is_valid;checks.append(g.intersection(slot).area);ms+=extrude(g,a,b,c)
  add('access_base_'+n,tm.util.concatenate(ms));count+=len(ms)
 print('base',count,flush=True)
 wh=8*23/19;zs=WALL_BOTTOM+PROFILE[:,0]*wh;zz=np.unique(np.r_[zs,FLOOR+DOORH,FLOOR+PH]);slot=PASSAGE;ms=[]
 for a,b in zip(zz[:-1],zz[1:]):
  z=(a+b)/2;g=upper.buffer(float(np.interp(z,zs,PROFILE[:,1])),join_style=2,mitre_limit=2).difference(sanctum)
  if z<FLOOR+PH:g=g.difference(FRAME_SLOT)
  if z<FLOOR+DOORH:g=g.difference(slot);assert g.intersection(slot).area<1e-8
  ms+=extrude(g,a,b,(176,140,109))
 wallcount=len(ms);add('access_wall_shell_openings',tm.util.concatenate(ms))
 stairs=[];cheeks=[]
 def block(w,a,b,h,x,c):
  m=tm.creation.box(extents=[w,b-a,h]);m.apply_translation([x,(a+b)/2,h/2]);return color(m,c)
 for i,(a,b,h,k) in enumerate(steps):
  stairs.append(block(10.8-2*min(i,4)*.35 if k==0 else SW,a,b,h,0,(171,136,109) if i%2 else (178,141,111)))
  if k==1:
   for s in [-1,1]:cheeks.append(block(.65,a,b,h+.32,s*(SW/2+.325),(159,124,96)))
 facade=box(-2.85,FRAME_FRONT,2.85,-15.9).difference(box(-CLEAR/2,FRAME_FRONT-.1,CLEAR/2,-15.8));frame=extrude(facade,FLOOR,FLOOR+DOORH,(174,137,105))+extrude(box(-2.85,FRAME_FRONT,2.85,-15.9),FLOOR+DOORH,FLOOR+PH,(174,137,105))
 portal=tm.load(D/'portal_v1.glb',force='scene');scale=np.diag([PW_SCALE,PH,PW_SCALE,1.]);loc=np.eye(4);loc[:3,3]=[0,FRAME_FRONT,FLOOR]
 for q in range(4):
  r=tm.transformations.rotation_matrix(q*np.pi/2,[0,0,1]);
  for name,m in [('stair',tm.util.concatenate(stairs)),('cheek',tm.util.concatenate(cheeks)),('facade',tm.util.concatenate(frame))]:
   for s in [out,new]:
    if q==0:s.geometry['access_'+name]=m
    s.graph.update(frame_to=f'access_{name}_{q}',matrix=T@r,geometry='access_'+name)
  for node in portal.graph.nodes_geometry:
   mat,key=portal.graph[node];name='portal_'+key
   for s in [out,new]:
    if q==0:s.geometry[name]=portal.geometry[key]
    s.graph.update(frame_to=f'portal_{q}_{node}',matrix=T@r@loc@scale@Ti@mat,geometry=name)
 out.export(D/'bijamandal_v10_0_access.glb');new.export(D/'bijamandal_v10_0_lower_only.glb');re=tm.load(D/'bijamandal_v10_0_access.glb',force='scene');assert abs(re.extents[1]-HEIGHT)<1e-4
 info=dict(bounds_m=re.extents.tolist(),height_m=HEIGHT,jagati_m=51,missing_vedibandha_m=EXTRA,door_floor_m=FLOOR,door_clear_width_m=CLEAR,nominal_door_clear_height_m=DOORH-.035*PH,risers=[5,13],riser_heights_m=[L/5,(H-L)/13],wall_bottom_m=WALL_BOTTOM,portal_height_m=PH,portal_width_m=.76*PW_SCALE,clear_head_above_wall_bottom_m=FLOOR+DOORH-WALL_BOTTOM,stair_start_m=START,stair_end_m=END,base_course_solids=count,wall_course_solids=wallcount,base_slot_sections_checked=len(checks),max_base_slot_overlap_m2=max(checks),note='Four open passages, lowered sanctum and portal shape are conjectural. Individually closed stacked courses, not unioned. Interior unfinished; no exhaustive collision or engineering analysis.')
 (D/'bijamandal_v10_0_checks.json').write_text(json.dumps(info,indent=2));print(info,flush=True)
def render(k):
 import bijamandal_v9_7_latas as prev
 src=inspect.getsource(prev.render).replace('V9.7','V10.0').replace('v9_7_','v10_0_').replace('Comparative model | crown, portals and upper base deferred','Comparative reconstruction | lowered threshold and four entrances conjectural').replace('[-25.5,25.5]','[-28.3,28.3]').replace("if suffix=='detail' and not node.endswith('_0'):continue","if False:continue").replace('lo=np.array([-4.,17.]);hi=np.array([4.,30.])','lo=np.array([-15.,0.]);hi=np.array([15.,25.])')
 ns=dict(vars(prev));ns['TOP']=HEIGHT;exec(src,ns);s=tm.load(D/'bijamandal_v10_0_access.glb',force='scene');ns['render'](s,*((0,0,k,'Cardinal elevation | complete massing') if k=='front' else (30,16,k,'Restored two-flight stairs and lowered portals') if k=='oblique' else (0,0,k,'Lower approach | recessed stairs and portal')))
if __name__=='__main__':
 import sys
 if len(sys.argv)==1:main()
 else:render(sys.argv[1])
