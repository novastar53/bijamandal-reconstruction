"""Reusable Paramara-inspired kuta-stambha, normalized to height 1, Z up.
Comparative design, not a measured replica. Embedded placement: center of component
on tower surface or slightly behind it. Public interface build_component(height,width).
References: Adam Hardy, Indian Temple Typologies; Dravida Temples in the Samaranganasutradhara (2009).
"""
import numpy as np
import trimesh
from shapely.geometry import box
from shapely.ops import unary_union, triangulate
from shapely.geometry.polygon import orient
from shapely.affinity import scale as pscale
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
OUT=Path(__file__).parent
STONE=np.array([173,134,101]); LIGHT=np.array([181,142,109]); DARK=np.array([153,115,86])

def build_component(height=1., width=.61, detail=True):
    parts={}
    def add(name,m,col=STONE):
        m.fix_normals(); m.visual.face_colors=np.tile(np.r_[col,255].astype('uint8'),(len(m.faces),1));parts.setdefault(name,[]).append(m)
    # 20-edge, five-projection orthogonal plan; broad central bhadra and subordinate offsets
    plan=orient(unary_union([box(-.37,-.37,.37,.37),box(-.44,-.28,.44,.28),box(-.28,-.44,.28,.44),box(-.18,-.5,.18,.5),box(-.5,-.18,.5,.18)]),1)
    sq=orient(box(-.5,-.5,.5,.5),1)
    def loft(name,p,profiles,xy=(0,0),col=STONE):
        coords=np.asarray(p.exterior.coords)[:-1]; n=len(coords); v=[];f=[]
        for z,s in profiles: v.extend(np.c_[coords*s+xy,np.full(n,z)])
        for k in range(len(profiles)-1):
            for j in range(n):
                a=k*n+j;b=k*n+(j+1)%n;f.extend([[a,b,b+n],[a,b+n,a+n]])
        for k in [0,len(profiles)-1]:
            z,s=profiles[k]; pp=pscale(p,s,s,origin=(0,0));
            for t in triangulate(pp):
                if t.intersection(pp).area<t.area*.99999:continue
                xyz=np.asarray(orient(t,1).exterior.coords)[:3]+xy;off=len(v);v.extend(np.c_[xyz,np.full(3,z)]);f.append([off,off+1,off+2] if k else [off,off+2,off+1])
        add(name,trimesh.Trimesh(vertices=v,faces=f,process=True),col)
    def radial(name,profile,ribs=0,xy=(0,0),col=LIGHT):
        n=96 if ribs else 48; a=np.arange(n)*2*np.pi/n;v=[];f=[]
        for z,r in profile:
            rr=r*(1+.075*np.cos(ribs*a)) if ribs else np.full(n,r);v.extend(np.c_[rr*np.cos(a)+xy[0],rr*np.sin(a)+xy[1],np.full(n,z)])
        for k in range(len(profile)-1):
            for j in range(n):
                i=k*n+j;q=k*n+(j+1)%n;f.extend([[i,q,q+n],[i,q+n,i+n]])
        for k in [0,len(profile)-1]:
            i=len(v);v.append([*xy,profile[k][0]]);off=k*n
            for j in range(n):f.append([i,off+j,off+(j+1)%n] if k else [i,off+(j+1)%n,off+j])
        add(name,trimesh.Trimesh(vertices=v,faces=f,process=True),col)
    def block(name,center,ext,theta=0,col=STONE):
        m=trimesh.creation.box(extents=ext);m.apply_transform(trimesh.transformations.rotation_matrix(theta,[0,0,1]));m.apply_translation(center);add(name,m,col)
    def tube(name,pts,r,col=LIGHT):
        # Round-section carved stone relief along polyline, no decorative textures.
        pts=np.asarray(pts);n=8;v=[];f=[]
        for i,p in enumerate(pts):
            tangent=pts[min(i+1,len(pts)-1)]-pts[max(0,i-1)];tangent/=np.linalg.norm(tangent); a=np.cross(tangent,[0,0,1]);
            if np.linalg.norm(a)<1e-7:a=np.cross(tangent,[0,1,0]);
            a/=np.linalg.norm(a);b=np.cross(tangent,a)
            for ang in np.arange(n)*2*np.pi/n:v.append(p+r*(a*np.cos(ang)+b*np.sin(ang)))
        for i in range(len(pts)-1):
            for j in range(n):
                k=i*n+j;l=i*n+(j+1)%n;f.extend([[k,l,l+n],[k,l+n,k+n]])
        for i in [0,len(pts)-1]:
            off=len(v);v.append(pts[i]);start=i*n
            for j in range(n):f.append([off,start+j,start+(j+1)%n])
        add(name,trimesh.Trimesh(vertices=v,faces=f,process=True),col)
    # Stambha: short robust square faceted shaft with separately carved base and capital.
    loft('01_pedestal',plan,[(0,.86),(.018,.90),(.035,.90),(.043,.82),(.064,.82),(.084,.73),(.095,.79),(.115,.79),(.13,.66)])
    loft('02_shaft',plan,[(.13,.66),(.15,.68),(.18,.62),(.31,.62),(.335,.68),(.35,.68)],col=STONE)
    loft('03_capital',plan,[(.35,.68),(.363,.74),(.378,.72),(.392,.78),(.411,.84),(.427,.84),(.437,.77),(.450,.91),(.466,.91),(.477,1),(.5,1)],col=LIGHT)
    # Curved Latina-like envelope, each of five architectural bands composed of miniature pavilions.
    def envelope(z):
        t=np.clip((z-.5)/.425,0,1);return .98*(1-.68*t**1.32)
    profiles=[(.5,.96),(.512,1.0),(.528,1.),(.536,.93)]
    for j in range(5):
        lo=.536+j*.072; hi=lo+.072; a=envelope(lo); b=envelope(hi)
        profiles.extend([(lo+.002,a*.91),(lo+.011,a*.98),(lo+.018,a*.98),(lo+.026,a*.87),(lo+.049,b*.97),(lo+.06,b*1.08),(hi-.001,b*1.08)])
    profiles.extend([(.905,.37),(.916,.37),(.924,.30)])
    loft('04_curvilinear_rathas',plan,profiles,col=STONE)
    zz_profile=np.array([p[0] for p in profiles]); ss_profile=np.array([p[1] for p in profiles])
    def roof_face(z): return .5*np.interp(z,zz_profile,ss_profile)
    # Main crown: restrained ribbed disk and tiny pot finial.
    radial('05_amalaka',[(.924,.09),(.930,.12),(.939,.142),(.951,.15),(.963,.142),(.970,.113),(.973,.083)],24)
    radial('06_finial',[(.973,.053),(.978,.058),(.981,.055),(.986,.068),(.992,.054),(.996,.027),(1.,.005)])
    if detail:
        for q in range(4):
            theta=q*np.pi/2;v=np.array([np.cos(theta),np.sin(theta)]);u=np.array([-v[1],v[0]])
            def xyz(x,r,z):return [*(v*r+u*x),z]
            # recessed-facing shaft bands, floral boss rather than invented deity.
            for side in [-1,1]:
                x=side*.075
                block('07_shaft_relief',xyz(x,.329,.247),[.043,.020,.15],theta,LIGHT)
            for z in [.178,.197,.303,.322]:block('07_shaft_relief',xyz(0,.334,z),[.045,.20,.012],theta,LIGHT)
            for j in range(8):
                a=j*np.pi/4; t=np.linspace(0,2*np.pi,17);x=.042*np.cos(a)+.021*np.cos(t)*np.cos(a)-.010*np.sin(t)*np.sin(a);z=.25+.042*np.sin(a)+.021*np.cos(t)*np.sin(a)+.010*np.sin(t)*np.cos(a)
                tube('08_lotus_relief',[xyz(xx,.348,zz) for xx,zz in zip(x,z)],.0045,LIGHT)
            # Curved arch loop, repeated across central spine. Layered moulded borders.
            for j in range(5):
                z=.552+j*.072;s=envelope(z);w=.235*s;h=.047
                # Projecting central panel anchors the relief to a single vertical face.
                r=max(roof_face(vv) for vv in np.linspace(z-.004,z+.065,30))+.003
                back=min(roof_face(vv) for vv in np.linspace(z-.004,z+.065,30))-.008
                block('14_spine_panel',xyz(0,(r+back)/2,z+.025),[r-back,w*1.20,.060],theta,STONE)
                for k in [1.,.69]:
                    ang=np.linspace(0,np.pi,23); x=w*.5*k*np.cos(ang); zz=z+.012+h*k*np.sin(ang)
                    # ends curl down a little; concavity reads as a recessed horseshoe
                    path=[xyz(x[0],r+.001,zz[0]-.009),*[xyz(xx,r+.001,zv) for xx,zv in zip(x,zz)],xyz(x[-1],r+.001,zz[-1]-.009)]
                    tube('09_gavaksha_spine',path,.0065*k,LIGHT)
                # A small foliated inner motif, kept on the relief surface.
                for sign in [-1,1]:
                    ang=np.linspace(0,np.pi*1.45,18); xx=sign*(.020*s+.016*s*np.cos(ang)); zz=z+.026+.011*np.sin(ang)
                    tube('13_foliate_relief',[xyz(xv,r+.002,zv) for xv,zv in zip(xx,zz)],.0028,LIGHT)
                # side bands of little pavilion eaves, projecting corner elements, small recessed fields.
                for sign in [-1,1]:
                    x=sign*.265*s;rr=.425*s;pos=v*rr+u*x;sz=.175*s
                    loft('10_subsidiary_pavilions',sq,[(z-.008,sz*.86),(z+.001,sz),(z+.009,sz),(z+.014,sz*.78),(z+.031,sz*.75),(z+.04,sz*.92),(z+.046,sz*.94),(z+.050,sz*.69)],tuple(pos),LIGHT)
                    block('11_pavilion_recess',xyz(x,rr+sz*.5,z+.021),[.006,sz*.39,.013],theta,DARK)
                # small bead-like detailing across lower cornice
                for x in np.linspace(-.15*s,.15*s,7):
                    block('12_cornice_relief',xyz(x,r,.484),[.016,.017,.012],theta,LIGHT) if j==0 else None
    # normalize footprint to user-chosen width (actual outermost feature measured) and height.
    meshes={k:trimesh.util.concatenate(mm) for k,mm in parts.items()}
    merged=trimesh.util.concatenate(list(meshes.values())); span=max(merged.extents[:2]);
    mat=np.diag([width/span,width/span,height,1.]);
    for m in meshes.values():m.apply_transform(mat)
    return meshes

from numba import njit
@njit(cache=True)
def raster(pix, depth, faces, colors, visible, canvas):
    H,W=canvas.shape[:2]; buf=np.full((H,W),-1e20)
    for j in visible:
        i0,i1,i2=faces[j]; x0,y0=pix[i0]; x1,y1=pix[i1]; x2,y2=pix[i2]
        d0,d1,d2=depth[i0],depth[i1],depth[i2]
        det=(y1-y2)*(x0-x2)+(x2-x1)*(y0-y2)
        if abs(det)<1e-8: continue
        for y in range(max(0,int(np.floor(min(y0,y1,y2)))),min(H,int(np.ceil(max(y0,y1,y2)))+1)):
            for x in range(max(0,int(np.floor(min(x0,x1,x2)))),min(W,int(np.ceil(max(x0,x1,x2)))+1)):
                a=((y1-y2)*(x+.5-x2)+(x2-x1)*(y+.5-y2))/det
                b=((y2-y0)*(x+.5-x2)+(x0-x2)*(y+.5-y2))/det
                c=1-a-b
                if min(a,b,c)>=-1e-6:
                    z=a*d0+b*d1+c*d2
                    if z>buf[y,x]:
                        buf[y,x]=z;canvas[y,x]=colors[j]
    return canvas


def render(mesh,az,el,file,title):
    az,el=np.radians([az,el]);view=np.array([np.cos(el)*np.cos(az),np.cos(el)*np.sin(az),np.sin(el)]);right=np.array([-np.sin(az),np.cos(az),0]);up=np.cross(view,right)
    vert=mesh.vertices;proj=np.c_[vert@right,vert@up,vert@view];f=mesh.faces;norm=mesh.face_normals;visible=np.flatnonzero(norm@view>1e-8)
    im=Image.new('RGB',(900,1200),(242,238,230));pix=proj[:,:2].copy();mn=pix.min(0);mx=pix.max(0);s=min(720/(mx[0]-mn[0]),940/(mx[1]-mn[1]));pix[:,0]=(pix[:,0]-(mn[0]+mx[0])/2)*s+450;pix[:,1]=-(pix[:,1]-(mn[1]+mx[1])/2)*s+595
    light=view*.40+np.array([-.32,-.35,.85]);light/=np.linalg.norm(light);shade=.29+.71*np.clip(norm@light,0,1);colors=np.clip(mesh.visual.face_colors[:,:3]*shade[:,None],0,255).astype(np.uint8)
    im=Image.fromarray(raster(pix,proj[:,2].copy(),f,colors,visible,np.array(im)));d=ImageDraw.Draw(im)
    font=lambda n:ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',n)
    d.text((38,32),'BIJAMANDAL / COMPONENT 01',font=font(24),fill=(64,49,35));d.text((38,65),title,font=font(20),fill=(90,72,55));d.text((38,1130),'Paramara-inspired study • normalized height 1.0',font=font(19),fill=(90,72,55));im.save(OUT/file)

if __name__=='__main__':
    meshes=build_component(); scene=trimesh.Scene()
    for k,m in meshes.items():
        copy=m.copy();copy.apply_transform(trimesh.transformations.rotation_matrix(-np.pi/2,[1,0,0]));scene.add_geometry(copy,geom_name=k,node_name=k)
    scene.export(OUT/'kutastambha_v1.glb');m=trimesh.util.concatenate(list(meshes.values()));print('parts',len(meshes),'faces',len(m.faces),'bounds',m.bounds)
    render(m,-55,12,'kutastambha_v1_perspective.png','Kūṭastambha · three-quarter view')
    render(m,0,0,'kutastambha_v1_front.png','Kūṭastambha · front elevation')
