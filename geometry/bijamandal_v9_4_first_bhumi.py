"""Comparative first bhumi, Hardy 2023 pp.278–282. Z up internally, GLB Y up.
Roof dimensions and faceting inferred; missing vedibandha and interior deferred.
"""
from pathlib import Path
import json,math,inspect
import numpy as np,trimesh as tm
from shapely.geometry import Polygon,LineString
from bijamandal_v9_plan import build_plan
from bijamandal_v9_2_base import inputs,rings,loft
import bijamandal_v9_3_jangha as wall
from bijamandal_v9_3_jangha import Z1,T,Ti,D,Image,ImageDraw,ImageFont,raster
import matplotlib.pyplot as plt
H=3*23/19; Z2=Z1+H; Z3=Z2+H
CP=np.array([(0,0),(.04,.10),(.07,.10),(.12,.32),(.19,.32),(.25,.06),(.30,.06),(.36,.48),(.44,.48),(.48,.24),(.55,.08),(.61,.08),(.66,.29),(.72,.29),(.77,.10),(.83,.10),(.90,.26),(.95,.26),(1,.04)])
P=np.array([(0,.80,.82),(.035,.80,.82),(.04,.96,.96),(.09,.96,.96),(.105,.83,.85),(.14,.83,.85),(.16,1,1),(.20,1,1),(.23,.89,.92),(.25,.91,.93),(.32,.94,.94),(.42,.92,.93),(.52,.85,.87),(.62,.74,.80),(.71,.63,.70),(.78,.51,.62),(.82,.48,.60),(.835,.60,.69),(.875,.60,.69),(.895,.43,.51),(.92,.43,.50),(1,.38,.46)])
Q=np.array([[-.36,-.5],[.36,-.5],[.5,-.16],[.5,.03],[.41,.03],[.41,.19],[.25,.19],[.25,.32],[.12,.32],[.12,.44],[0,.5],[-.12,.44],[-.12,.32],[-.25,.32],[-.25,.19],[-.41,.19],[-.41,.03],[-.5,.03],[-.5,-.16]])
if not Polygon(Q).exterior.is_ccw:Q=Q[::-1]
def rad(poly,n):
 a=poly.boundary.intersection(LineString([(0,0),tuple(n*40)]));return max(np.dot(np.array(g.coords[0]),n) for g in (a.geoms if hasattr(a,'geoms') else [a]))
def roof(row,t,c,adj):
 a=math.radians(row['angle_deg']);n=np.array([math.cos(a),math.sin(a)]);u=np.array([-n[1],n[0]]);small=row['kind']=='optional embedded nandi';w=(1.02 if small else 2.8)*adj*np.interp(t,P[:,0],P[:,1]);d=(1.45 if small else 2.45)*np.interp(t,P[:,0],P[:,2]);mid=(rad(c,n)-(.20 if small else -.08)*d)*n
 return (mid+Q[:,0,None]*w*u+Q[:,1,None]*d*n)[::-1]
def caploft(rr,z,color):
 n=len(rr[0]);k=len(rr);v=np.concatenate([np.c_[p,np.full(n,h)] for p,h in zip(rr,z)]);f=[];i=np.arange(n);j=(i+1)%n
 for q in range(k-1):
  a=i+q*n;b=j+q*n;f.extend([np.c_[a,b,b+n],np.c_[a,b+n,a+n]])
 v=np.vstack([v,[*np.mean(rr[0],0),z[0]],[*np.mean(rr[-1],0),z[-1]]]);f.extend([np.c_[np.full(n,k*n),j,i],np.c_[np.full(n,k*n+1),i+(k-1)*n,j+(k-1)*n]])
 m=tm.Trimesh(v,np.vstack(f),process=False);assert m.is_watertight and m.is_winding_consistent and m.volume>0;m.visual.face_colors=np.tile([*color,255],(len(m.faces),1));return m
# Reuse the same orthographic renderer as v9.3 with new filenames.
trimesh=tm
exec(inspect.getsource(wall.render).replace('V9.3','V9.4').replace('v9_3_','v9_4_').replace('open sanctum | missing upper base and portals deferred','first bhumi | missing upper base and portals deferred'))
def main():
 _,canon,upper,sanctum=inputs();rows=sorted([r for r in build_plan()['rows'] if r['kind'] in ('karna','intermediate','optional embedded nandi')],key=lambda r:r['angle_deg']);tt=np.unique(np.r_[np.linspace(0,1,61),P[:,0]]);tt=tt[np.r_[True,np.diff(tt)>1e-7]];cs=[upper.buffer(-(.72+.32*t),join_style=2,mitre_limit=2) for t in tt];assert all(c.is_valid and c.geom_type=='Polygon' and c.contains(sanctum) for c in cs)
 for adj in [1,.95,.9,.85,.8,.75,.7]:
  rr=[[roof(r,t,c,adj) for r in rows] for t,c in zip(tt,cs)];checks=[]
  for t,c,r0 in zip(tt,cs,rr):
   pp=[Polygon(x) for x in r0];ex=[p.difference(c) for p in pp];assert all(p.is_valid for p in pp) and all(not p.is_empty for p in ex)
   pairs=[(i,j) for i in range(len(ex)) for j in range(i) if min(i-j,len(ex)-(i-j))<=3];gap=min(ex[i].distance(ex[j]) for i,j in pairs);ov=max(ex[i].intersection(ex[j]).area for i,j in pairs);attach=min(p.intersection(c).area for p in pp);full=max(pp[i].intersection(pp[j]).area for i,j in pairs);checks.append([Z2+t*H,gap,ov,attach,full])
  checks=np.array(checks);print('width scale',adj,'gap',checks[:,1].min(),'overlap',checks[:,2].max(),'attachment',checks[:,3].min(),flush=True)
  if checks[:,1].min()>.035 and checks[:,2].max()<1e-8 and checks[:,3].min()>1e-5:break
 assert checks[:,2].max()<1e-8 and checks[:,1].min()>0 and checks[:,3].min()>0
 top=upper.buffer(CP[-1,1],join_style=2,mitre_limit=2);seat=[Polygon(p).intersection(top).area/Polygon(p).area for p in rr[0]];cp=[upper.buffer(d,join_style=2,mitre_limit=2) if d else upper for _,d in CP];aa=[np.arange(360)*2*np.pi/360]
 for p in [*cp,*cs]:
  x=np.asarray(p.exterior.coords)[:-1];aa.append(np.mod(np.arctan2(x[:,1],x[:,0]),2*np.pi))
 a=np.sort(np.concatenate(aa));theta=a[np.r_[True,np.diff(a)>1e-7]];sc=tm.Scene();old=tm.load(D/'bijamandal_v9_3_base_wall.glb',force='scene')
 for name,m in old.geometry.items():sc.geometry['old_'+name]=m
 for node in old.graph.nodes_geometry:
  mat,name=old.graph[node];sc.graph.update(frame_to='old_'+node,matrix=mat,geometry='old_'+name)
 meshes={'cornice':loft([rings(p,theta) for p in cp],Z1+CP[:,0]*H,(183,145,108)),'tier_backing':loft([rings(p,theta) for p in cs],Z2+tt*H,(166,128,98))}
 for i,r in enumerate(rows):meshes[r['id']]=caploft([rs[i] for rs in rr],Z2+tt*H,(195,155,113) if r['kind']!='optional embedded nandi' else (186,146,109))
 detail=tm.Scene()
 for name,m in meshes.items():
  sc.add_geometry(m,geom_name=name,node_name=name,transform=T);detail.add_geometry(m,geom_name=name,node_name=name,transform=T)
 sc.export(D/'bijamandal_v9_4_first_bhumi.glb');re=tm.load(D/'bijamandal_v9_4_first_bhumi.glb',force='scene');assert np.allclose(re.extents,[51,Z3,51],atol=1e-4)
 info=dict(principal=20,nandi=16,sampled_sections=len(tt),min_exposed_gap_m=float(checks[:,1].min()),max_exposed_overlap_m2=float(checks[:,2].max()),min_core_attachment_m2=float(checks[:,3].min()),max_full_overlap_m2=float(checks[:,4].max()),min_seat_fraction=min(seat),width_multiplier=adj,principal_width_m=2.8*adj,nandi_width_m=1.02*adj,new_meshes=len(meshes),watertight_new=sum(m.is_watertight for m in meshes.values()),height_m=Z3,unique_meshes=len(re.geometry),note='Solid backing and cornice blockout; no portals, additional vedibandha or cardinal pediments. Sampled tests of nearby chains only.')
 print(info,flush=True);(D/'bijamandal_v9_4_checks.json').write_text(json.dumps(info,indent=2));np.savetxt(D/'bijamandal_v9_4_sections.csv',checks,delimiter=',',header='z_m,min_exposed_gap_m,max_exposed_overlap_m2,min_core_attachment_m2,max_full_overlap_m2',comments='')
 fig,axs=plt.subplots(1,2,figsize=(11,6),layout='constrained')
 for ax,t in zip(axs,[.16,.52]):
  k=np.argmin(abs(tt-t));c=cs[k];ax.fill(*np.array(c.exterior.coords).T,color='#c4a781',ec='#735b42')
  for r,p in zip(rows,rr[k]):
   ex=Polygon(p).difference(c)
   for e in ([ex] if ex.geom_type=='Polygon' else ex.geoms):
    if e.geom_type=='Polygon':ax.fill(*np.array(e.exterior.coords).T,fc='#557c69' if r['kind']=='optional embedded nandi' else '#b87943',ec='#584631',lw=.6)
  ax.set_aspect('equal');ax.set_xlim(-19,19);ax.set_ylim(-19,19);ax.set_title(f'Roof fraction {tt[k]:.2f}');ax.set_xlabel('m');ax.grid(alpha=.12)
 fig.suptitle('V9.4 | Principal roofs (ochre), embedded nandis (green)');fig.savefig(D/'bijamandal_v9_4_plan.png',dpi=160);plt.close(fig)
 render(re,36,19,'oblique','First bhumi on canonical wall and base');render(re,0,0,'front','Cardinal elevation | first bhumi');render(detail,38,25,'detail','Cornice and miniature roofs | isolated study')
if __name__=='__main__':main()
