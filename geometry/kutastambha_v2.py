"""Reusable Paramara-inspired kuta-stambha, normalized to height 1, v2, Z up.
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

def build_component(height=1., width=.48, detail=True):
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
    # Slightly rounded mouldings; finely stepped rathas rather than broad shelf eaves.
    loft('01_pedestal',plan,[(0,.86),(.012,.87),(.018,.90),(.029,.90),(.036,.87),(.046,.80),(.054,.80),(.061,.84),(.070,.84),(.081,.76),(.098,.73),(.105,.73),(.116,.69),(.126,.66)])
    loft('02_shaft',plan,[(.126,.66),(.139,.69),(.154,.67),(.167,.62),(.31,.62),(.323,.67),(.34,.67)],col=STONE)
    loft('03_capital',plan,[(.34,.67),(.35,.72),(.36,.70),(.37,.75),(.38,.79),(.39,.79),(.40,.75),(.41,.76),(.42,.87),(.43,.90),(.44,.90),(.45,.85),(.46,.83),(.47,.93),(.48,.97),(.49,1),(.5,1)],col=LIGHT)
    # The roof is a narrow tapered mass. Six shallow bands sit inside the continuous silhouette.
    def envelope(z):
        t=np.clip((z-.53)/.39,0,1); return .94*(1-.43*t**1.25)
    profiles=[(.5,.90),(.508,1.),(.521,1.),(.529,.94),(.535,envelope(.535))]
    for j in range(6):
        lo=.535+j*.062; hi=lo+.062
        for f,mult in [(0.02,.98),(.12,1.),(.21,1.012),(.28,1.012),(.39,.967),(.55,.958),(.72,.971),(.86,1.006),(.97,1.006)]:
            z=lo+f*(hi-lo); profiles.append((z,envelope(z)*mult))
    profiles.extend([(.912,envelope(.912)),(.92,.49),(.926,.49)])
    loft('04_curvilinear_rathas',plan,profiles,col=STONE)
    zz_profile=np.array([p[0] for p in profiles]); ss_profile=np.array([p[1] for p in profiles])
    def roof_face(z): return .5*np.interp(z,zz_profile,ss_profile)
    # Reference photograph has a broad, flattened scalloped crown.
    radial('05_amalaka',[(.926,.23),(.931,.265),(.938,.29),(.947,.30),(.956,.295),(.965,.27),(.973,.23),(.977,.16)],24)
    radial('06_finial',[(.977,.10),(.981,.115),(.985,.108),(.989,.116),(.993,.08),(.997,.04),(1.,.005)])
    if detail:
        for q in range(4):
            theta=q*np.pi/2;v=np.array([np.cos(theta),np.sin(theta)]);u=np.array([-v[1],v[0]])
            def xyz(x,r,z):return [*(v*r+u*x),z]
            def flower(name,x,z,r,size):
                for k in range(4):
                    a=k*np.pi/2; t=np.linspace(0,2*np.pi,25); xx=x+size*(.45*np.cos(a)+.55*np.cos(t)*np.cos(a)-.23*np.sin(t)*np.sin(a)); zz=z+size*(.45*np.sin(a)+.55*np.cos(t)*np.sin(a)+.23*np.sin(t)*np.cos(a));tube(name,[xyz(xv,r,zv) for xv,zv in zip(xx,zz)],.003,LIGHT)
            # shaft: a raised narrow ratha, floral medallion and fine ornamental bands.
            block('07_shaft_relief',xyz(0,.326,.235),[.033,.19,.155],theta,STONE)
            for side in [-1,1]:
                block('07_shaft_relief',xyz(side*.085,.349,.235),[.023,.019,.135],theta,LIGHT)
            for z in [.172,.182,.292,.302]:block('07_shaft_relief',xyz(0,.35,z),[.025,.20,.008],theta,LIGHT)
            flower('08_lotus_relief',0,.237,.348,.06)
            # Curling leaf necklaces beneath capitals and base of spire.
            for z,r,s in [(.368,.375,.72),(.413,.427,.78),(.52,.495,.94)]:
                for x in np.linspace(-.13*s,.13*s,5):
                    for sign in [-1,1]:
                        t=np.linspace(0,1.55*np.pi,22);xx=x+sign*(.009+.012*np.cos(t));zz=z-.003+.009*np.sin(t);tube('12_cornice_relief',[xyz(xxv,r,zzv) for xxv,zzv in zip(xx,zz)],.0032,LIGHT)
            # central spine: tapering continuous ornamental surface; narrow enough to expose side strips.
            spineprof=[(.537,.20),(.57,.19),(.65,.16),(.73,.14),(.81,.12),(.89,.095),(.924,.06)]
            # custom surface-following strip: front and rear vertices at each level.
            vv=[];ff=[]
            for z,w in spineprof:
                rr=roof_face(z); vv.extend([xyz(-w/2,rr-.027,z),xyz(w/2,rr-.027,z),xyz(w/2,rr+.022,z),xyz(-w/2,rr+.022,z)])
            for j in range(len(spineprof)-1):
                for k in range(4):
                    a=j*4+k;b=j*4+(k+1)%4;ff.extend([[a,b,b+4],[a,b+4,a+4]])
            ff.extend([[0,2,1],[0,3,2],[-4,-3,-2],[-4,-2,-1]])
            add('14_spine_panel',trimesh.Trimesh(vertices=vv,faces=np.array(ff)%len(vv),process=True),STONE)
            def spine_r(z): return np.interp(z,[v[0] for v in spineprof],[roof_face(v[0])+.022 for v in spineprof])
            # foliate necklace: successive pointed, paired curling loops, with a larger basal medallion.
            for j in range(7):
                z=.561+j*.051; scale=1-j*.085; w=.083*scale; h=.046 if j else .057
                for side in [-1,1]:
                    t=np.linspace(0,1,46);xx=side*w*np.sin(np.pi*t)*(.9+.15*np.cos(2*np.pi*t)); zz=z+h*(t-.45);tube('09_gavaksha_spine',[xyz(xv,spine_r(zv)+.004,zv) for xv,zv in zip(xx,zz)],.0076*scale,LIGHT)
                    t=np.linspace(0,1.7*np.pi,31);xx=side*(.022*scale+.021*scale*np.cos(t)); zz=z+.003+.017*scale*np.sin(t);tube('13_foliate_relief',[xyz(xv,spine_r(zv)+.008,zv) for xv,zv in zip(xx,zz)],.005*scale,LIGHT)
                t=np.linspace(0,np.pi,25);xx=.032*scale*np.cos(t);zz=z-.008+.019*scale*np.sin(t);tube('13_foliate_relief',[xyz(xv,spine_r(zv)+.008,zv) for xv,zv in zip(xx,zz)],.0048*scale,LIGHT)
            # Flanking stacks of tiny Dravida-inspired pavilion forms, shallow and integrated into the rathas.
            for j in range(6):
                z=.538+j*.062; s=envelope(z)
                for sign in [-1,1]:
                    for k in [0,1]:
                        x=sign*(.14+.115*k)*s; rr=(.438-.065*k)*s; pos=v*rr+u*x; sz=.115*s
                        loft('10_subsidiary_pavilions',sq,[(z,sz*.83),(z+.006,sz),(z+.012,sz),(z+.018,sz*.78),(z+.030,sz*.75),(z+.038,sz*.93),(z+.045,sz*.83),(z+.051,sz*.69),(z+.055,sz*.69)],tuple(pos),LIGHT)
                        r=rr+sz*.43
                        for sign2 in [-1,1]:
                            t=np.linspace(0,np.pi,14);xx=x+sign2*sz*.19+sz*.14*np.cos(t);zz=z+.025+.007*np.sin(t);tube('11_pavilion_recess',[xyz(xv,r,zzv) for xv,zzv in zip(xx,zz)],.0027,LIGHT)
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
    light=view*.40+np.array([-.32,-.35,.85]);light/=np.linalg.norm(light);shade=.37+.63*np.clip(norm@light,0,1);colors=np.clip(mesh.visual.face_colors[:,:3]*shade[:,None],0,255).astype(np.uint8)
    im=Image.fromarray(raster(pix,proj[:,2].copy(),f,colors,visible,np.array(im)));d=ImageDraw.Draw(im)
    font=lambda n:ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',n)
    d.text((38,32),'BIJAMANDAL / COMPONENT 01',font=font(24),fill=(64,49,35));d.text((38,65),title,font=font(20),fill=(90,72,55));d.text((38,1130),'Paramara-inspired study • normalized height 1.0',font=font(19),fill=(90,72,55));im.save(OUT/file)

if __name__=='__main__':
    meshes=build_component(); scene=trimesh.Scene()
    for k,m in meshes.items():
        copy=m.copy();copy.apply_transform(trimesh.transformations.rotation_matrix(-np.pi/2,[1,0,0]));scene.add_geometry(copy,geom_name=k,node_name=k)
    scene.export(OUT/'kutastambha_v2.glb');m=trimesh.util.concatenate(list(meshes.values()));print('parts',len(meshes),'faces',len(m.faces),'bounds',m.bounds)
    render(m,-55,12,'kutastambha_v2_perspective.png','Kūṭastambha v2 · three-quarter view')
    render(m,0,0,'kutastambha_v2_front.png','Kūṭastambha v2 · front elevation')
