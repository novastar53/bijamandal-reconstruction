"""V9.3 comparative wall study. Metres. Requires v9 plan, v9.2 base, jangha_v1.glb and previous Python dependencies. No door openings or missing vedibandha yet."""
from pathlib import Path
import csv,json,math
import numpy as np,trimesh
from shapely.geometry import Polygon
from shapely.geometry.polygon import orient
from bijamandal_v9_2_base import inputs,rings
from bijamandal_v9_plan import build_plan
from adhisthana_v1 import raster
from PIL import Image,ImageDraw,ImageFont
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
D=Path(__file__).resolve().parent
Z0=5.14; W=23.; H=8*W/19; Z1=Z0+H
T=trimesh.transformations.rotation_matrix(-np.pi/2,[1,0,0]); Ti=np.linalg.inv(T)
PROFILE=np.array([(0,0),(.018,0),(.026,-.10),(.049,-.10),(.057,-.035),(.077,-.035),(.085,-.12),(.105,-.12),(.106,-.14),(.88,-.14),(.892,-.085),(.91,-.085),(.918,-.025),(.94,-.025),(.95,-.09),(.967,-.09),(.98,0),(1,0)])
def shell(outer,inner):
    pp=[outer.buffer(float(d),join_style=2,mitre_limit=2) if abs(d)>1e-10 else outer for _,d in PROFILE]
    assert all(p.geom_type=='Polygon' and p.is_valid and p.contains(inner) for p in pp)
    aa=[np.arange(1440)*2*np.pi/1440]
    for p in [*pp,inner]:
        xy=np.array(p.exterior.coords)[:-1];aa.append(np.mod(np.arctan2(xy[:,1],xy[:,0]),2*np.pi))
    a=np.sort(np.concatenate(aa));theta=a[np.r_[True,np.diff(a)>1e-7]];rr=[rings(p,theta) for p in pp];ri=rings(inner,theta);n=len(theta);k=len(rr);zz=Z0+PROFILE[:,0]*H
    v=np.concatenate([np.c_[r,np.full(n,z)] for r,z in zip(rr,zz)]+[np.c_[ri,np.full(n,Z0)],np.c_[ri,np.full(n,Z1)]])
    i=np.arange(n);j=(i+1)%n;f=[]
    for q in range(k-1):
        a=i+q*n;b=j+q*n;f.extend([np.c_[a,b,b+n],np.c_[a,b+n,a+n]])
    a=i+k*n;b=j+k*n;f.extend([np.c_[a,b+n,b],np.c_[a,a+n,b+n]])
    f.extend([np.c_[i,k*n+j,j],np.c_[i,k*n+i,k*n+j]])
    a=i+(k-1)*n;b=j+(k-1)*n;c=i+(k+1)*n;d=j+(k+1)*n;f.extend([np.c_[a,b,d],np.c_[a,d,c]])
    m=trimesh.Trimesh(v,np.vstack(f),process=False);assert m.is_watertight and m.is_winding_consistent and m.volume>0
    m.visual.face_colors=np.tile([176,140,109,255],(len(m.faces),1));return m,pp

def placement(outer):
    v=np.array(orient(outer,sign=1).exterior.coords)[:-1];out=[];foot=[]
    for r in build_plan()['rows']:
        if r['kind'] not in ('karna','intermediate'):continue
        anchor=np.array([r['x_m'],r['y_m']]);i=int(np.argmin(np.linalg.norm(v-anchor,axis=1)));assert np.linalg.norm(v[i]-anchor)<1e-7
        for side,(a,b) in enumerate([(v[i-1],v[i]),(v[i],v[(i+1)%len(v)])]):
            t=(b-a)/np.linalg.norm(b-a);normal=np.array([t[1],-t[0]]);L=np.linalg.norm(b-a);width=.69*L;dep=.24;mid=(a+b)/2-.145*normal;t=-t
            M=np.eye(4);M[:3,0]=[*t*width/.35,0];M[:3,1]=[0,0,H*.94];M[:3,2]=[*normal*dep/.087,0];M[:3,3]=[*mid,Z0+.03*H]
            rect=Polygon([mid+t*s*width/2+normal*q for s,q in [(-1,-.08),(1,-.08),(1,dep),(-1,dep)]])
            foot.append(rect.difference(outer.buffer(-.14,join_style=2,mitre_limit=2)))
            out.append(dict(id=r['id']+'-'+str(side+1),kind=r['kind'],x_m=mid[0],y_m=mid[1],face_length_m=L,panel_width_m=width,normal_x=normal[0],normal_y=normal[1],transform=M))
    return out,foot

def create():
    _,canon,upper,sanctum=inputs();m,pp=shell(upper,sanctum);rows,foot=placement(upper)
    overlaps=[(rows[i]['id'],rows[j]['id'],p.intersection(q).area) for i,p in enumerate(foot) for j,q in enumerate(foot[:i]) if p.intersection(q).area>1e-8];print('overlaps',overlaps,flush=True);assert not overlaps
    base=trimesh.load(D/'bijamandal_v9_2_base.glb',force='scene');wall=trimesh.Scene();wall.add_geometry(m.copy().apply_transform(T),geom_name='canonical_wall_shell',node_name='canonical_wall_shell')
    mod=trimesh.load(D/'jangha_v1.glb',force='scene');keep=['02_','03_','04_','05_','06_','07_','08_','12_','14_','16_','17_','20_']
    for name,mesh in mod.geometry.items():
        if not any(name.startswith(k) for k in keep):continue
        wall.geometry['bay_'+name]=mesh.copy()
        for row in rows:wall.graph.update(frame_to=row['id']+'_'+name,matrix=T@row['transform'],geometry='bay_'+name)
    wall.export(D/'bijamandal_v9_3_wall.glb');scene=trimesh.Scene()
    for sc,prefix in [(base,'base_'),(wall,'wall_')]:
        for name,mesh in sc.geometry.items():scene.geometry[prefix+name]=mesh.copy()
        for node in sc.graph.nodes_geometry:
            mat,name=sc.graph[node];scene.graph.update(frame_to=prefix+node,matrix=mat,geometry=prefix+name)
    scene.export(D/'bijamandal_v9_3_base_wall.glb');reload=trimesh.load(D/'bijamandal_v9_3_base_wall.glb',force='scene');assert np.allclose(reload.extents,[51,Z1,51],atol=1e-4)
    info=dict(height_m=H,wall_bottom_m=Z0,wall_top_m=Z1,primary_tips=20,decorated_faces=len(rows),nandi_count=16,bhadras=4,valid_sections=len(pp),wall_shell_watertight=bool(m.is_watertight),conservative_panel_overlap_pairs=len(overlaps),unique_meshes=len(reload.geometry),instances=len(reload.graph.nodes_geometry),wall_sanctum_size_m=13.8,missing_vedibandha_nominal_m=5*W/19-(5.14-4.293492957746479),note='No portals; shell open at top; panels empty; core/relief intentionally intersect internally; no claim of whole-scene watertightness.')
    (D/'bijamandal_v9_3_checks.json').write_text(json.dumps(info,indent=2));print(info,flush=True)
    with open(D/'bijamandal_v9_3_placement.csv','w',newline='') as f:
        a=[{k:v for k,v in r.items() if k!='transform'} for r in rows];w=csv.DictWriter(f,fieldnames=list(a[0]));w.writeheader();w.writerows(a)
    plot(upper,sanctum,foot);render(reload,36,24,'oblique','Canonical wall on the reconstructed base');render(reload,0,2,'front','Cardinal elevation | wall zone only')

def plot(upper,sanctum,foot):
    fig,ax=plt.subplots(figsize=(9,8),facecolor='#f6f2e9',layout='constrained');ax.set_facecolor('#f6f2e9')
    for p,c in [(upper,'#c7ad89'),(sanctum,'#f6f2e9')]:ax.fill(*np.asarray(p.exterior.coords).T,fc=c,ec='#6c533b',lw=1.25)
    for f in foot:
        for p in ([f] if f.geom_type=='Polygon' else getattr(f,'geoms',[])):
            if p.geom_type=='Polygon':ax.fill(*np.asarray(p.exterior.coords).T,fc='#865639',ec='#865639',alpha=.8)
    for r in build_plan()['rows']:
        if r['kind']=='subsumed by bhadra':continue
        col={'karna':'#9c4133','intermediate':'#9c4133','optional embedded nandi':'#517460','cardinal bhadra':'#376985'}[r['kind']];ax.plot(r['x_m'],r['y_m'],'o',color=col,ms=5)
    ax.set_aspect('equal');ax.set_xlim(-20,20);ax.set_ylim(-20,20);ax.set_xlabel('East / west (m)');ax.set_ylabel('North / south (m)');ax.set_title('V9.3 | Wall projections and paired relief faces',fontsize=16,weight='bold');ax.text(0,0,'Open sanctum\n13.8 × 13.8 m',ha='center',va='center',fontsize=12);ax.grid(alpha=.12);ax.plot([],[],'o',color='#9c4133',label='Principal tips (20)');ax.plot([],[],'o',color='#517460',label='Embedded nandi anchors (16)');ax.plot([],[],'o',color='#376985',label='Cardinal bhadras (4)');ax.plot([],[],color='#865639',lw=4,label='Relief face footprints (40)');ax.legend(loc='upper center',bbox_to_anchor=(.5,-.10),ncol=2,frameon=False);fig.savefig(D/'bijamandal_v9_3_plan.png',dpi=160,bbox_inches='tight');plt.close(fig)

def render(scene,az,el,suffix,title):
    meshes=[]
    for node in scene.graph.nodes_geometry:
        mat,name=scene.graph[node];m=scene.geometry[name].copy();m.apply_transform(Ti@mat);meshes.append(m)
    m=trimesh.util.concatenate(meshes);az,el=np.radians([az,el]);view=np.array([np.cos(el)*np.cos(az),np.cos(el)*np.sin(az),np.sin(el)]);right=np.array([-np.sin(az),np.cos(az),0]);up=np.cross(view,right);v=m.vertices;proj=np.c_[v@right,v@up,v@view];f=m.faces;norm=m.face_normals;visible=np.flatnonzero(norm@view>1e-8);pix=proj[:,:2].copy();mn=pix.min(0);mx=pix.max(0);s=min(1390/(mx[0]-mn[0]),750/(mx[1]-mn[1]));pix[:,0]=(pix[:,0]-(mn[0]+mx[0])/2)*s+780;pix[:,1]=-(pix[:,1]-(mn[1]+mx[1])/2)*s+480
    light=view*.85+right*.28+np.array([0,0,.65]);light/=np.linalg.norm(light);shade=.56+.44*np.clip(norm@light,0,1);colors=np.clip(m.visual.face_colors[:,:3]*shade[:,None],0,255).astype(np.uint8);im=Image.fromarray(raster(pix,proj[:,2].copy(),f,colors,visible,np.full((980,1560,3),[246,243,236],dtype=np.uint8)));d=ImageDraw.Draw(im);font=lambda n:ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',n);d.text((45,30),'BIJAMANDAL / V9.3',font=font(30),fill=(62,50,38));d.text((45,76),title,font=font(23),fill=(88,72,54));d.text((45,930),'Comparative study | open sanctum | missing upper base and portals deferred',font=font(19),fill=(88,72,54));im.save(D/f'bijamandal_v9_3_{suffix}.png');print('render',suffix,flush=True)
if __name__=='__main__':create()
