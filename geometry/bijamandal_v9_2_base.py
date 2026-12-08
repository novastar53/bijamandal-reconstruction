"""Comparative base study, Hardy 2014 figs 3.9–3.10. Metres, Z up; GLB Y up.
Requires previous v9 plan JSON, stage1 footprint CSV and adhisthana_v1.py.
The B2 profile is manually simplified and independently rescaled in height/depth.
"""
from pathlib import Path
import json,csv,numpy as np,trimesh
from shapely.geometry import Polygon,shape
from scipy.interpolate import PchipInterpolator
from PIL import Image,ImageDraw,ImageFont
from adhisthana_v1 import raster
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
D=Path(__file__).resolve().parent
H,L,OFF=5.14,1.43,2.2
# (y,x) pixels on Fig 3.9 PDF page 13, rendered at -scale-to 1800.
TRACE=[('jadyakumbha',[(787,1078),(778,1078),(777,1084),(765,1084),(764,1080),(754,1082),(753,1093),(745,1101),(738,1111),(736,1130),(727,1132)]),('karnaka',[(727,1132),(721,1134),(717,1147),(711,1146),(707,1134),(706,1120),(698,1109),(688,1101),(681,1106),(674,1115),(670,1130),(666,1132),(660,1140)]),('pattika',[(660,1140),(655,1148),(650,1148),(645,1136),(640,1134),(639,1114),(605,1114),(604,1132),(600,1132),(595,1140)]),('antarapatra',[(595,1140),(591,1147),(582,1147),(578,1140),(572,1144),(566,1135),(564,1140)]),('kapotali',[(564,1140),(556,1133),(555,1118),(542,1118),(540,1124),(535,1119),(530,1123),(526,1130),(519,1135),(516,1146),(513,1155)]),('khura',[(513,1155),(508,1150),(501,1149),(470,1149),(463,1150),(462,1162),(457,1153),(450,1154),(445,1162),(438,1161),(432,1165)])]
def inputs():
    raw=np.loadtxt(D/'bijamandal_stage1_footprint.csv',delimiter=',',skiprows=1); lower=Polygon(raw*25.5/np.abs(raw).max()).buffer(0)
    f={x['properties']['name']:shape(x['geometry']) for x in json.loads((D/'bijamandal_v9_plan.json').read_text())['features']};return lower,f['canonical'],f['articulated'],f['sanctum']
def profiles(khura):
    trace=TRACE if khura else TRACE[:-1]; y0=trace[0][1][0][0]; y1,x1=trace[-1][1][-1]; scale=OFF/(x1-min(x for n,pts in trace for y,x in pts));out=[]
    for n,pts in trace:
        y,x=np.asarray(pts).T; z=L+(y0-y)/(y0-y1)*(H-L); d=np.maximum(0,(x1-x)*scale);zz=np.unique(np.r_[z,np.linspace(z[0],z[-1],max(12,int((z[-1]-z[0])/.04)))]);out.append((n,np.c_[zz,PchipInterpolator(z,d)(zz)]))
    return out

def rings(poly,theta):
    a=np.asarray(poly.exterior.coords)[:-1]; e=np.roll(a,-1,axis=0)-a;u=np.c_[np.cos(theta),np.sin(theta)]
    cross=lambda a,b:a[...,0]*b[...,1]-a[...,1]*b[...,0]
    den=cross(u[:,None,:],e[None,:,:]);
    with np.errstate(divide='ignore',invalid='ignore'):
        t=cross(a,e)[None,:]/den;s=cross(a[None,:,:],u[:,None,:])/den
    ok=(abs(den)>1e-12)&(t>0)&(s>=-1e-8)&(s<=1+1e-8);r=np.max(np.where(ok,t,-1),axis=1);assert np.all(r>0);p=u*r[:,None];assert Polygon(p).is_valid;return p

def loft(rr,z,color):
    n=len(rr[0]);k=len(rr);v=np.concatenate([np.c_[p,np.full(n,h)] for p,h in zip(rr,z)]);faces=[];i=np.arange(n);j=(i+1)%n
    for row in range(k-1):
        a=i+row*n;b=j+row*n;faces.extend([np.c_[a,b,b+n],np.c_[a,b+n,a+n]])
    v=np.vstack([v,[0,0,z[0]],[0,0,z[-1]]]);faces.extend([np.c_[np.full(n,k*n),j,i],np.c_[np.full(n,k*n+1),i+(k-1)*n,j+(k-1)*n]])
    m=trimesh.Trimesh(vertices=v,faces=np.vstack(faces),process=False);m.visual.face_colors=np.tile([*color,255],(len(m.faces),1));assert m.is_watertight and m.is_winding_consistent and m.volume>0;return m

def build(khura=True):
    lower,canon,upper,sanctum=inputs(); aa=[np.linspace(0,2*np.pi,1024,endpoint=False)]
    for p in [lower,upper,canon]:
        xy=np.asarray(p.exterior.coords)[:-1];aa.append(np.mod(np.arctan2(xy[:,1],xy[:,0]),2*np.pi))
    a=np.sort(np.concatenate(aa));theta=a[np.r_[True,np.diff(a)>1e-7]]; G={}; checks=[];bs=profiles(khura)
    lowprof=np.array([(0,0),(.16,0),(.17,-.14),(.42,-.14),(.43,-.30),(1,-.30),(1.01,-.12),(L,-.12)])
    lower_top=lower.buffer(-.12,join_style=2);G['00_lower_jagati']=loft([rings(lower.buffer(d,join_style=2),theta) for z,d in lowprof],lowprof[:,0],(144,115,90))
    for i,(name,p) in enumerate(bs):
        rr=[]
        for z,d in p:
            poly=upper.buffer(float(d),join_style=2,mitre_limit=2) if d>1e-9 else upper;assert poly.geom_type=='Polygon' and poly.is_valid
            xy=rings(poly,theta);approx=Polygon(xy);assert lower_top.buffer(1e-7).covers(approx)
            checks.append(dict(band=name,z_m=float(z),offset_m=float(d),valid=approx.is_valid,clearance_m=lower_top.boundary.distance(approx.boundary),radial_error_m=poly.boundary.hausdorff_distance(approx.boundary)));rr.append(xy)
        G[f'{i+1:02d}_{name}']=loft(rr,p[:,0],[(175,140,111),(165,128,101),(182,146,116)][i%3])
    return G,bs,checks,lower,upper,sanctum

def export(G,name):
    sc=trimesh.Scene();T=trimesh.transformations.rotation_matrix(-np.pi/2,[1,0,0]);
    for k,m in G.items():
        c=m.copy();c.apply_transform(T);sc.add_geometry(c,geom_name=k,node_name=k)
    sc.export(D/name);s=trimesh.load(D/name,force='scene');assert np.allclose(s.extents,[51,H,51],atol=1e-4);return s.extents.tolist()

def render(G,az,el,name,title):
    m=trimesh.util.concatenate(list(G.values()));az,el=np.radians([az,el]);view=np.array([np.cos(el)*np.cos(az),np.cos(el)*np.sin(az),np.sin(el)]);right=np.array([-np.sin(az),np.cos(az),0]);up=np.cross(view,right);v=m.vertices;proj=np.c_[v@right,v@up,v@view];f=m.faces;norm=m.face_normals;visible=np.flatnonzero(norm@view>1e-8);pix=proj[:,:2].copy();mn=pix.min(0);mx=pix.max(0);s=min(1390/(mx[0]-mn[0]),780/(mx[1]-mn[1]));pix[:,0]=(pix[:,0]-(mn[0]+mx[0])/2)*s+780;pix[:,1]=-(pix[:,1]-(mn[1]+mx[1])/2)*s+485
    shade=.39+.61*np.clip(norm@np.array([-.54,-.43,.724]),0,1);colors=np.clip(m.visual.face_colors[:,:3]*shade[:,None],0,255).astype(np.uint8);im=Image.fromarray(raster(pix,proj[:,2].copy(),f,colors,visible,np.full((980,1560,3),[246,243,236],dtype=np.uint8)));d=ImageDraw.Draw(im);font=lambda n:ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',n);d.text((45,30),'BIJAMANDAL / V9.2',font=font(30),fill=(62,50,38));d.text((45,76),title,font=font(23),fill=(88,72,54));d.text((45,930),'Comparative reconstruction | 51 m platform | stair openings deferred',font=font(19),fill=(88,72,54));im.save(D/name)

def plot(bs,lower,upper,sanctum):
    fig,axs=plt.subplots(1,2,figsize=(13.4,7.8),layout='constrained',facecolor='#f7f4ed');a=axs[0]
    for p,c,e,label in [(lower,'#e1d4be','#8f795b','Lower jagati (51 m)'),(upper.buffer(OFF,join_style=2,mitre_limit=2),'#c8ad86','#806345','Maximum moulding extent'),(upper,'#ab8a60','#624e38','Articulated shrine datum'),(sanctum,'#f7f4ed','#624e38','Hypothetical sanctum')]:
        x=np.asarray(p.exterior.coords);a.fill(*x.T,fc=c,ec=e,lw=1.1,label=label)
    a.set_aspect('equal');a.set_xlim(-28,28);a.set_ylim(-28,28);a.set_xlabel('East / west (m)');a.set_ylabel('North / south (m)');a.legend(loc='lower center',bbox_to_anchor=(.5,-.18),ncol=2,fontsize=9,frameon=False);a.set_title('A · Shared base and shrine plan',loc='left',fontsize=13,weight='bold');a=axs[1];a.fill_betweenx([0,L],[-4.8,-4.8],[.7,.7],color='#b79b7c');a.text(.85,L/2,'Lower jagati',va='center',fontsize=10)
    for i,((name,p),label) in enumerate(zip(bs,['Jāḍyakumbha','Karṇaka','Paṭṭikā','Antarapatra','Kapotālī','Khura'])):
        z=p[:,0];x=-p[:,1];a.fill_betweenx(z,x,.7,color=['#d0b48e','#b89b78','#c6a57e'][i%3]);a.plot(x,z,color='#66513b',lw=1.5);a.plot([x[-1],.7],[z[-1],z[-1]],color='#927654',lw=.65);a.text(.85,(z[0]+z[-1])/2,label,va='center',fontsize=10)
    a.axhline(H,ls='--',color='#76634c',lw=.9);a.axhline(L,ls=':',color='#76634c',lw=.9);a.axvline(0,ls=':',color='#76634c',lw=.8);a.text(-4.7,H+.07,'5.14 m',fontsize=10,weight='bold');a.text(-4.7,L+.07,'1.43 m',fontsize=10);a.set_xlim(-5.1,2.55);a.set_ylim(0,5.6);a.set_aspect('equal');a.set_xlabel('Local offset from shrine datum (m)');a.set_ylabel('Elevation (m)');a.set_title('B · B2-derived profile with khura',loc='left',fontsize=13,weight='bold');a.spines[['right','top']].set_visible(False)
    for a in axs:a.set_facecolor('#f7f4ed')
    fig.suptitle('Bijamandal v9.2 | Canonical base transition',fontsize=19,weight='bold');fig.savefig(D/'bijamandal_v9_2_plan_section.png',dpi=180,bbox_inches='tight');plt.close(fig)

if __name__=='__main__':
    G,bs,c,lower,upper,sanctum=build();ext=export(G,'bijamandal_v9_2_base.glb');info=dict(bounds=ext,mesh_groups=len(G),triangles=sum(len(m.faces) for m in G.values()),section_checks=len(c),min_clearance_m=min(x['clearance_m'] for x in c),max_radial_error_m=max(x['radial_error_m'] for x in c),bands=[dict(name=n,bottom_m=float(p[0,0]),top_m=float(p[-1,0])) for n,p in bs],caveat='Rescaled comparative profile; not a survey; stair openings deferred.');print(info,flush=True);(D/'bijamandal_v9_2_parameters.json').write_text(json.dumps(info,indent=2));
    with (D/'bijamandal_v9_2_checks.csv').open('w',newline='') as f:w=csv.DictWriter(f,fieldnames=c[0]);w.writeheader();w.writerows(c)
    plot(bs,lower,upper,sanctum);render(G,-67,29,'bijamandal_v9_2_perspective.png','Upper pitha and khura on the stepped jagati');render(G,-45,63,'bijamandal_v9_2_aerial.png','Canonical perimeter at the top of the base');alt,*_=build(False);export(alt,'bijamandal_v9_2_pitha_only.glb');print('alternative exported',flush=True)
