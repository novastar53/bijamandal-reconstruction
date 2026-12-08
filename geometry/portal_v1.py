"""Component 05: comparative Paramara portal. X across, -Y outward, Z up. Not a measured replica. Dependencies: numpy, trimesh, shapely>=2.1, pillow, numba."""
from pathlib import Path
import numpy as np
import trimesh
from shapely.geometry import Polygon, Point, box, LineString
from shapely.ops import unary_union
from shapely.affinity import scale, translate, rotate
from shapely import constrained_delaunay_triangles
from shapely.geometry.polygon import orient
from PIL import Image, ImageDraw, ImageFont
from numba import njit
OUT=Path(__file__).parent
STONE=np.array([171,136,105]); PALE=np.array([184,147,115]); DARK=np.array([132,101,77])

def bez(p,n=35):
    p=np.array(p);t=np.linspace(0,1,n)[:,None];return (1-t)**3*p[0]+3*(1-t)**2*t*p[1]+3*(1-t)*t*t*p[2]+t**3*p[3]

def path(segs):return np.concatenate([bez(s)[:-1] for s in segs]+[np.array(segs[-1][-1:])])
def ribbon(segs,w):return LineString(path(segs)).buffer(w/2,quad_segs=6,join_style=1)
def poly(g):
    if g.is_empty:return []
    if g.geom_type=='Polygon':return [g]
    return [p for q in getattr(g,'geoms',[]) for p in poly(q)]

def relief(g,base,depth,bevel=.006):
    v=[];f=[]
    def surface(g,func,rev=False):
        for p in poly(g):
            for tri in constrained_delaunay_triangles(p).geoms:
                pts=list(orient(tri,1).exterior.coords)[:3];n=len(v);v.extend([(x,-func(x,z),z) for x,z in pts]);f.append([n,n+2,n+1] if rev else [n,n+1,n+2])
    for p in poly(g.buffer(0)):
        if p.area<1e-8:continue
        p=orient(p,1);ins=p.buffer(-bevel); shoulder=base+.42*depth
        if ins.is_empty:surface(p,lambda x,z:shoulder)
        else:
            surface(ins,lambda x,z:base+depth)
            surface(p.difference(ins),lambda x,z:shoulder+(base+depth-shoulder)*min(1,Point(x,z).distance(p.boundary)/bevel))
        surface(p,lambda x,z:base,True)
        for ring in [p.exterior,*p.interiors]:
            for (x,z),(xx,zz) in zip(ring.coords,list(ring.coords)[1:]):
                n=len(v);v.extend([(x,-base,z),(xx,-base,zz),(xx,-shoulder,zz),(x,-shoulder,z)]);f.extend([[n,n+1,n+2],[n,n+2,n+3]])
    return trimesh.Trimesh(vertices=v,faces=f,process=True)

def scroll(cx,cz,r,theta=0,turns=1.0):
    t=np.linspace(0,2*np.pi*turns,74);rad=r*(1-.82*t/t[-1]);p=np.c_[cx+rad*np.cos(t+theta),cz+rad*np.sin(t+theta)]
    return LineString(p).buffer(r*.17,quad_segs=7)


def build_component(height=1., width=.76, bands=5, include_figures=True, depth_scale=1.):
    """Return named Z-up meshes; outward is -Y. No claim of measured historical proportions."""
    if bands not in (3,5): raise ValueError('bands must be 3 or 5')
    G={}
    def add(n,ms,c=STONE):
        m=trimesh.util.concatenate(ms) if isinstance(ms,list) else ms
        m.visual.face_colors=np.tile(np.r_[c,255].astype(np.uint8),(len(m.faces),1)); G[n]=m
    def carve(n,g,b,d,bev=.002,c=STONE):
        if not g.is_empty: add(n,relief(g,b,d,bev),c)
    def ell(x,z,y,rx,rz,ry,sub=2):
        m=trimesh.creation.icosphere(subdivisions=sub);m.apply_scale([rx,ry,rz]);m.apply_translation([x,-y,z]);return m
    def U(a,z,b,t):
        return box(-b,.035,-a,t).union(box(a,.035,b,t)).union(box(-b,z,b,t))
    def rosette(x,z,y,r):
        ms=[ell(x,z,y,r*.37,r*.37,r*.27)]
        for a in np.arange(8)*np.pi/4:
            m=ell(x+r*.55*np.cos(a),z+r*.55*np.sin(a),y,r*.35,r*.23,r*.20,1)
            # petal axes rotate in the facade plane
            c=m.centroid.copy();m.apply_translation(-c);m.apply_transform(trimesh.transformations.rotation_matrix(-a,[0,1,0]));m.apply_translation(c);ms.append(m)
        return ms
    # Through-opening: no panel closes the central doorway.
    carve('01_structural_stone_frame',U(.174,.685,.352,.89),-.15,.15,.004,DARK)
    for i,(z,h,w,d) in enumerate([(0,.012,.38,.12),(.012,.009,.37,.13),(.021,.014,.355,.10)]):
        carve(f'02_threshold_{i}',box(-w,z,w,z+h),-.15,.15+d,.002)
    a=.174; z=.685; total=.166; step=total/bands
    for j in range(bands):
        aa=a+j*step; zz=z+j*step*.62; bb=aa+step; tt=zz+step*.62
        base=.125-j*.020 if bands==5 else .125-j*.036
        carve(f'jamb_{j+1}_stone',U(aa,zz,bb,tt),base-.045,.045,.0017,STONE)
        for k,edge in enumerate([aa+.003,bb-.003]):
            q=U(edge-.0016,zz+(edge-aa)*.62-.0016,edge+.0016,zz+(edge-aa)*.62+.0016)
            carve(f'jamb_{j+1}_fillet_{k}',q,base,.011,.0006,PALE)
        cx=(aa+bb)/2; r=step*.30; zs=np.arange(.16,zz-.014,step*.83)
        if j%2==0:
            # scrolling floral ornament continues around the lintel
            motifs=[]
            for s in [-1,1]:
                for k,v in enumerate(zs):
                    g=scroll(cx,v,r,(-1)**k*1.5,.86)
                    motifs.append(scale(g,s,1,origin=(0,0)))
            for k,x in enumerate(np.arange(-aa+.01,aa-.005,step*.9)):
                motifs.append(scroll(x,(zz+tt)/2,r*.65,k*np.pi,.8))
            carve(f'jamb_{j+1}_spiral_foliage',unary_union(motifs),base,.014,.001,PALE)
        elif j==1 or j==3:
            # framed miniature relief figures; generic rather than identified iconography.
            frames=[]; fig=[]
            for s in [-1,1]:
                for v in np.arange(.19,zz-.025,step*1.55):
                    x=s*cx; w=step*.36; h=step*1.18
                    q=box(x-w,v-h/2,x+w,v+h/2);frames.append(q.difference(q.buffer(-step*.065)))
                    if include_figures:
                        for sign in [-1,1]:
                            xx=x+sign*w*.34
                            fig.extend([ell(xx,v+h*.22,base+.010,w*.22,h*.12,w*.22,1),ell(xx,v-h*.06,base+.009,w*.28,h*.22,w*.22,1),ell(xx,v-h*.28,base+.009,w*.20,h*.14,w*.18,1)])
            carve(f'jamb_{j+1}_figure_frames',unary_union(frames),base,.010,.001,PALE)
            if fig:add(f'figures_jamb_{j+1}',fig,PALE)
            beads=[]
            for x in np.arange(-aa+.01,aa,step*.65):beads.extend(rosette(x,(zz+tt)/2,base+.007,step*.23))
            add(f'jamb_{j+1}_lintel_flowers',beads,PALE)
        # Tall ornamental lower panels at the foot of each jamb
        panels=[]
        for s in [-1,1]:
            x=s*cx;q=box(x-step*.39,.044,x+step*.39,.145)
            panels.append(q.difference(q.buffer(-.003)))
        carve(f'jamb_{j+1}_lower_panels',unary_union(panels),base,.015,.001,PALE)
    # Stambhasakha: separate flanking colonnette pair with spiral-cut shafts.
    cols=[]; motifs=[]
    for s in [-1,1]:
        x=s*.352
        for z,h,w,d in [(.035,.015,.028,.075),(.05,.014,.025,.066),(.064,.014,.022,.056),(.078,.025,.024,.063),(.103,.61,.017,.050),(.713,.014,.022,.06),(.727,.015,.028,.075),(.742,.018,.026,.065),(.76,.018,.028,.078)]:
            cols.append(relief(box(x-w,z,x+w,z+h),-.04,d+.04,.002))
        for k in range(18):
            z=.12+k*.032
            motifs.append(scale(ribbon([[(.337,z),(.348,z+.012),(.358,z+.018),(.367,z+.028)]],.0045),s,1,origin=(0,0)))
    add('03_outer_stambhas',cols);carve('04_spiral_shaft_carving',unary_union(motifs),.051,.014,.001,PALE)
    # Stepped architrave with multiple rows of recessed deity niches.
    for i,(z,h,w,d) in enumerate([(.80,.012,.362,.09),(.812,.010,.368,.104),(.822,.014,.375,.11),(.836,.056,.367,.056),(.892,.010,.374,.11),(.902,.009,.38,.12),(.911,.057,.369,.066),(.968,.010,.375,.11),(.978,.010,.38,.125),(.988,.012,.376,.11)]):
        carve(f'lintel_{i:02d}',box(-w,z,w,z+h),-.15,.15+d,.002)
    for row,(z,num,wid) in enumerate([(.836,9,.70),(.911,5,.70)]):
        frames=[]; figures=[]; petals=[]
        for j,x in enumerate(np.linspace(-wid/2+wid/num/2,wid/2-wid/num/2,num)):
            w=min(.031,wid/num*.39);h=.049
            g=box(x-w,z+.005,x+w,z+h).difference(box(x-w+.006,z+.009,x+w-.006,z+h-.006))
            frames.append(g)
            # little pavilion cornice
            frames.append(box(x-w-.003,z+h-.004,x+w+.003,z+h+.001))
            if include_figures:
                figures.extend([ell(x,z+.035,.077,w*.29,.008,.008),ell(x,z+.020,.076,w*.37,.012,.009),ell(x,z+.012,.077,w*.60,.004,.006)])
        carve(f'05_niche_architrave_{row}',unary_union(frames),.071,.026,.0015,PALE)
        if figures:add(f'figures_lintel_row_{row}',figures,PALE)
    # central replaceable lalatabimba frame over opening
    g=box(-.049,.695,.049,.776).difference(box(-.033,.708,.033,.763))
    carve('06_lalatabimba_frame',g,.126,.027,.0025,PALE)
    carve('07_lalatabimba_recess',box(-.032,.709,.032,.762),.13,.002,.001,DARK)
    # generic removable guardians, with simplified stone-sculpture masses
    if include_figures:
        for s in [-1,1]:
            x=s*.256;ms=[ell(x,.119,.13,.010,.013,.010,3),ell(x,.092,.13,.013,.020,.010,3),ell(x,.065,.132,.011,.020,.009),ell(x-.006,.045,.135,.005,.008,.006),ell(x+.006,.045,.135,.005,.008,.006)]
            for sign in [-1,1]:ms.append(ell(x+sign*.017,.092,.129,.006,.021,.007))
            add(f'figures_guardian_{s}',ms,PALE)
    flor=[]
    for z in [.817,.897,.982]:
        for x in np.linspace(-.34,.34,27):flor.extend(rosette(x,z,.11,.009))
    add('08_floral_fascia',flor,PALE)
    for m in G.values():
        m.vertices[:,0]*=width/.76;m.vertices[:,1]*=width/.76*depth_scale;m.vertices[:,2]*=height
    return G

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
    d.text((38,32),'BIJAMANDAL / COMPONENT 05',font=font(24),fill=(64,49,35));d.text((38,65),title,font=font(20),fill=(90,72,55));d.text((38,1130),'Comparative Paramara portal | conjectural',font=font(19),fill=(90,72,55));im.save(OUT/file)


if __name__=='__main__':
    G=build_component();scene=trimesh.Scene()
    for k,m in G.items():
        cp=m.copy();cp.apply_transform(trimesh.transformations.rotation_matrix(-np.pi/2,[1,0,0]));scene.add_geometry(cp,geom_name=k,node_name=k)
    scene.export(OUT/'portal_v1.glb');m=trimesh.util.concatenate(list(G.values()));print('groups',len(G),'triangles',len(m.faces),'bounds',m.bounds,flush=True)
    render(m,-90,0,'portal_v1_front.png','Dvara v1 | five-band front elevation')
    render(m,-60,8,'portal_v1_perspective.png','Dvara v1 | three-quarter view')
