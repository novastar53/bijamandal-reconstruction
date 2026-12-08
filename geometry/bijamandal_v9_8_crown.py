"""Comparative v9.8: Udayesvara-derived vertical subdivisions, conjectural radial profiles.
Requires v9.7 GLB, crown_v1.py, and v9.7 renderer dependencies. Metres; GLB Y-up.
"""
from pathlib import Path
import numpy as np, trimesh as tm, json, inspect
from shapely.geometry import MultiPoint, Polygon
from shapely.ops import unary_union
from crown_v1 import turned_profile
from bijamandal_v9_2_base import rings,loft
from bijamandal_v9_4_first_bhumi import T,Ti
import bijamandal_v9_7_latas as prev
D=Path(__file__).resolve().parent
TOP=57.49526315789474; B=23*2.4/38; SHOULDER=13.8; DIAM=16.0
VEDI_PROFILE=[(0,0),(.09,0),(.13,.07),(.22,.10),(.28,.10),(.38,.24),(.48,.39),(.56,.39),(.68,.64),(.82,.86),(.90,1),(1,1)]
# Each band: label, vertical units, profile (fraction of band height, fraction of maximum radius, rib depth fraction), ribs
# Radial proportions estimated from Plate 9.9 image; not text prescriptions.
A=SHOULDER/DIAM
BANDS=[('griva',2,[(0,A,0),(.12,A,0),(.17,.77,0),(.22,.77,0),(.27,.74,0),(.65,.74,0),(.70,.80,0),(.83,.80,0),(.90,.79,0),(1,.83,0)],0),
('amalaka',1.5,[(0,.83,0),(.12,.91,.035),(.33,.99,.085),(.52,1,.09),(.73,.97,.075),(.9,.89,.025),(1,.83,0)],40),
('cap_course_1',1,[(0,.83,0),(.12,.86,0),(.27,.85,.025),(.55,.78,.035),(.85,.70,.012),(1,.70,0)],32),
('cap_course_2',1,[(0,.70,0),(.12,.73,0),(.27,.72,.025),(.55,.65,.03),(.85,.57,.012),(1,.57,0)],28),
('cap_course_3',1,[(0,.57,0),(.12,.60,0),(.27,.59,.025),(.55,.50,.03),(.85,.41,.012),(1,.41,0)],24),
('cap_course_4',1,[(0,.41,0),(.12,.44,0),(.27,.43,.014),(.60,.34,.015),(.85,.24,0),(1,.24,0)],20),
('kalasa',3,[(0,.24,0),(.07,.24,0),(.12,.17,0),(.24,.16,0),(.40,.21,0),(.55,.23,0),(.69,.21,0),(.81,.15,0),(.93,.10,0),(1,.10,0)],0),
('bijapuraka',2,[(0,.10,0),(.10,.10,0),(.19,.07,0),(.30,.09,0),(.48,.09,0),(.63,.055,0),(.75,.048,0),(.9,.025,0),(1,.002,0)],0)]

def main():
 sc=tm.load(D/'bijamandal_v9_7_cardinal_relief.glb',force='scene'); pieces=[]
 for node in sc.graph.nodes_geometry:
  mat,key=sc.graph[node]; v=tm.transform_points(sc.geometry[key].vertices,Ti@mat);sel=v[np.abs(v[:,2]-TOP)<1e-4,:2]
  if len(sel)>2:
   p=MultiPoint(sel).convex_hull
   # retain actual perimeter of backing rather than its convex hull
   if key=='upper_backing':
    core=prev.core(TOP);pieces.append(core)
   elif p.geom_type=='Polygon':pieces.append(p)
 union=unary_union(pieces); poly=union.buffer(.035,join_style=2,mitre_limit=2)
 if poly.geom_type!='Polygon':raise ValueError('Top not connected')
 # Vedi base spans the terminal backing and collars, then resolves to canonical shoulder.
 angles=np.sort(np.r_[np.linspace(0,2*np.pi,960,endpoint=False),np.mod(np.arctan2(*np.asarray(poly.exterior.coords)[:-1,::-1].T),2*np.pi)])
 angles=angles[np.r_[True,np.diff(angles)>1e-7]];xy=rings(poly,angles);r=np.linalg.norm(xy,axis=1);u=xy/r[:,None]
 # Same angular sampling, smooth transition with sharp horizontal band definitions.
 rr=[u*(r*(1-t)+SHOULDER/2*t)[:,None] for h,t in VEDI_PROFILE];zz=[TOP+h*1.125*B for h,t in VEDI_PROFILE]
 # final circular boundary shared with griva to sub-millimetric radial accuracy
 G={'vedi_skandha':loft(rr,zz,(181,142,105))}; z=zz[-1]; dims=[dict(part='vedi_skandha',height_m=1.125*B,bottom_m=TOP,top_m=z)]
 for j,(name,units,p,n) in enumerate(BANDS):
  h=units*B;m=turned_profile(p,DIAM,h,n,(184,145,110) if j%2==0 else (176,137,102));m.apply_translation([0,0,z]);G[name]=m;dims.append(dict(part=name,height_m=h,bottom_m=z,top_m=z+h));z+=h
 out=tm.Scene()
 for name,m in G.items():
  assert m.is_watertight and m.is_winding_consistent and m.volume>0
  for s in (sc,out):s.add_geometry(m.copy(),geom_name='crown_'+name,node_name='crown_'+name,transform=T)
 sc.export(D/'bijamandal_v9_8_crowned.glb');out.export(D/'bijamandal_v9_8_crown_only.glb');re=tm.load(D/'bijamandal_v9_8_crowned.glb',force='scene'); assert np.allclose(re.extents,[51,z,51],atol=1e-4)
 top_section=Polygon(xy); uncovered=union.difference(top_section).area
 info=dict(height_m=z,additional_height_m=z-TOP,shoulder_diameter_m=SHOULDER,amalaka_diameter_m=DIAM,vedi_base_width_m=float(top_section.bounds[2]-top_section.bounds[0]),top_footprint_uncovered_m2=uncovered,new_watertight=sum(m.is_watertight for m in G.values()),new_meshes=len(G),bounds_m=re.extents.tolist(),bands=dims,missing_vedibandha_m=5*23/19-.85,with_missing_vedibandha_m=z+5*23/19-.85,note='Crown radial proportions approximate; vedi transitions existing wide tower backing to 6/10 shoulder. Top footprint check uses analytic backing and convex hulls of top mesh vertices. No full collision/structural analysis.')
 (D/'bijamandal_v9_8_checks.json').write_text(json.dumps(info,indent=2));print(info,flush=True)

if __name__=='__main__':
 import sys
 if len(sys.argv)==1:main()
 else:
  # Existing raster renderer, adapted bounds and labels for v9.8.
  src=inspect.getsource(prev.render).replace('V9.7','V9.8').replace('v9_7_','v9_8_').replace('Comparative model | crown, portals and upper base deferred','Comparative model | portals, stairs and missing lower base deferred')
  ns=dict(vars(prev));ns['TOP']=TOP+13.625*B;exec(src,ns);s=tm.load(D/'bijamandal_v9_8_crowned.glb',force='scene');k=sys.argv[1];ns['render'](s,*( (0,0,k,'Cardinal elevation | Udayesvara-derived crown') if k=='front' else (30,16,k,'Seven-tier temple with crown')))
