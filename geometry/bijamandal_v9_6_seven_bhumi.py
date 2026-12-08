"""Comparative seven-tier study; requires v9.4 GLB and source bundle. Rebuilds upper tiers to correct taper normalization. Z up internally."""
import json,math,inspect
import numpy as np,trimesh as tm
from shapely.geometry import Polygon
from shapely.affinity import scale
import bijamandal_v9_4_first_bhumi as prev
import bijamandal_v9_3_jangha as wall
from bijamandal_v9_2_base import inputs,rings,loft
from bijamandal_v9_plan import build_plan
from bijamandal_v9_4_first_bhumi import P,Q,caploft,rad,Z2,Z3,H,T,Ti,D
from bijamandal_v9_3_jangha import Image,ImageDraw,ImageFont,raster
trimesh=tm
exec(inspect.getsource(wall.render).replace('V9.3','V9.6').replace('v9_3_','v9_6_').replace('open sanctum | missing upper base and portals deferred','seven tiers | crown, cardinal ornament and upper base deferred'))
S=np.array([[0,.38,.46],[.035,.38,.46],[.06,.46,.52],[.10,.46,.52],[.13,.40,.46],[.22,.39,.45],[.60,.39,.45],[.69,.43,.48],[.73,.54,.57],[.79,.54,.57],[.81,.48,.51],[.86,.64,.66],[.90,.64,.66],[.94,.75,.76],[1,.80,.82]])
heights=[2*H*x/5 for x in (5,4.625,4.25,3.875,3.5,3.125)];span=H+sum(heights)
def taper(z):return (1-.46194*((z-Z2)/span)**2)/(1-.46194*((Z3-Z2)/span)**2)
def shape(row,c,w,d):
 a=math.radians(row['angle_deg']);n=np.array([math.cos(a),math.sin(a)]);u=np.array([-n[1],n[0]]);small=row['kind']=='optional embedded nandi';mid=(rad(c,n)-(.20 if small else -.08)*d)*n
 return (mid+Q[:,0,None]*w*u+Q[:,1,None]*d*n)[::-1]
def main():
 _,_,upper,_=inputs();base=upper.buffer(-1.04,join_style=2,mitre_limit=2)
 rows=sorted([r for r in build_plan()['rows'] if r['kind'] in ('karna','intermediate','optional embedded nandi')],key=lambda r:r['angle_deg'])
 samples=[];z0=Z3;last=1.
 for k,h in enumerate(heights):
  target=[.96,.888,.816,.744,.672,.600][k];tt=np.unique(np.r_[np.linspace(0,1,41),S[:,0]*.5,.5+P[:,0]*.5]);tt=tt[np.r_[True,np.diff(tt)>1e-8]]
  for t in tt:
   z=z0+t*h;c=scale(base,xfact=taper(z),yfact=taper(z),origin=(0,0));assert c.is_valid
   if t<=.5:w,d=[np.interp(2*t,S[:,0],S[:,i]) for i in [1,2]];factor=last+(target-last)*2*t
   else:w,d=[np.interp(2*t-1,P[:,0],P[:,i]) for i in [1,2]];factor=target
   f=factor*taper(z);rr=[shape(r,c,(1.02 if r['kind']=='optional embedded nandi' else 2.8)*f*w,(1.45 if r['kind']=='optional embedded nandi' else 2.45)*f*d) for r in rows]
   if samples and abs(z-samples[-1][0])<1e-7:
    assert max(np.max(abs(p-q)) for p,q in zip(rr,samples[-1][2]))<1e-7;continue
   samples.append((z,c,rr,k+2))
  z0+=h;last=target
 oldrings=[prev.roof(r,1,base,1) for r in rows];joint=max(np.max(abs(p-q)) for p,q in zip(oldrings,samples[0][2]));assert joint<1e-7
 checks=[]
 for z,c,rr,k in samples:
  pp=[Polygon(p) for p in rr];ex=[p.difference(c) for p in pp];assert all(p.is_valid for p in pp) and all(not p.is_empty for p in ex)
  pairs=[(i,j) for i in range(len(ex)) for j in range(i)];gap=min(ex[i].distance(ex[j]) for i,j in pairs);over=max(ex[i].intersection(ex[j]).area for i,j in pairs);attach=min(p.intersection(c).area for p in pp);checks.append([z,k,gap,over,attach])
 checks=np.array(checks);print('checks',len(checks),checks[:,2].min(),checks[:,3].max(),checks[:,4].min(),flush=True);assert checks[:,2].min()>0 and checks[:,3].max()<1e-9 and checks[:,4].min()>0
 zz=[s[0] for s in samples];xy=np.asarray(base.exterior.coords)[:-1];theta=np.sort(np.r_[np.linspace(0,2*np.pi,720,endpoint=False),np.mod(np.arctan2(xy[:,1],xy[:,0]),2*np.pi)]);theta=theta[np.r_[True,np.diff(theta)>1e-7]]
 meshes={'upper_backing':loft([rings(c,theta) for _,c,_,_ in samples],zz,(166,128,98))}
 for i,r in enumerate(rows):meshes[r['id']+'_upper_chain']=caploft([s[2][i] for s in samples],zz,(195,155,113) if r['kind']!='optional embedded nandi' else (186,146,109))
 sc=tm.load(D/'bijamandal_v9_4_first_bhumi.glb',force='scene');detail=tm.Scene()
 for node in sc.graph.nodes_geometry:
  mat,name=sc.graph[node]
  if name in ('cornice','tier_backing') or name in {r['id'] for r in rows}:detail.add_geometry(sc.geometry[name].copy(),geom_name=name,node_name=node,transform=mat)
 for name,m in meshes.items():sc.add_geometry(m,geom_name=name,node_name=name,transform=T);detail.add_geometry(m,geom_name=name,node_name=name,transform=T)
 output=D/'bijamandal_v9_6_seven_bhumi.glb';sc.export(output);re=tm.load(output,force='scene');assert np.allclose(re.extents,[51,zz[-1],51],atol=1e-4)
 info=dict(height_m=zz[-1],tier_heights=heights,first_roof_height=H,upper_core_width_m=float(samples[-1][1].bounds[2]-samples[-1][1].bounds[0]),taper_at_top=taper(zz[-1]),sampled_sections=len(checks),min_clearance_m=float(checks[:,2].min()),max_exposed_overlap_m2=float(checks[:,3].max()),min_attachment_m2=float(checks[:,4].min()),first_junction_max_coordinate_error_m=float(joint),new_meshes=len(meshes),watertight_new=sum(m.is_watertight for m in meshes.values()),note='All pairs checked at sampled sections; not exhaustive mesh collision. Solid upper core; no cardinal latas, portals or missing vedibandha.')
 (D/'bijamandal_v9_6_checks.json').write_text(json.dumps(info,indent=2));np.savetxt(D/'bijamandal_v9_6_sections.csv',checks,delimiter=',',header='z_m,bhumi,min_exposed_gap_m,max_exposed_overlap_m2,min_core_attachment_m2',comments='');print(info,flush=True)

if __name__=='__main__':
 import sys
 # Run each render in a separate invocation to bound peak memory.
 if len(sys.argv)>1 and sys.argv[1] in ('front','oblique'):
  kind=sys.argv[1];sc=tm.load(D/'bijamandal_v9_6_seven_bhumi.glb',force='scene')
  az,el,title=(0,0,'Cardinal elevation | seven-tier study') if kind=='front' else (36,19,'Seven bhumis | continuous architectural chains')
  render(sc,az,el,kind,title)
 else:main()
