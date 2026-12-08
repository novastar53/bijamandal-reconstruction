"""Bijamandal component 03, comparative Bhumija mahanasi.
Based on Hardy, Parts and Wholes (2007), figs 24g and 33, pp 73, 76-77.
Not a measured replica. X across, -Y outward, Z up. Width=1 by default.
Requires numpy, shapely>=2.1, trimesh, pillow, numba.
"""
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

def onion():
    # Right half from foot to narrow apex; the keyhole opening is independent.
    half=path([[(0,.052),(.13,.052),(.27,.056),(.32,.115)],[(.32,.115),(.42,.19),(.427,.39),(.335,.48)],[(.335,.48),(.26,.58),(.085,.594),(0,.70)]])
    return Polygon(np.vstack([half,half[-2::-1]*[-1,1]]))

def opening():return unary_union([scale(Point(0,.307).buffer(1,quad_segs=48),.213,.222,origin=(0,.307)),box(-.072,-.02,.072,.16)])

def scroll(cx,cz,r,theta=0,turns=1.0):
    t=np.linspace(0,2*np.pi*turns,74);rad=r*(1-.82*t/t[-1]);p=np.c_[cx+rad*np.cos(t+theta),cz+rad*np.sin(t+theta)]
    return LineString(p).buffer(r*.17,quad_segs=7)

def build_component(width=1., height=.91, depth_scale=1., include_recess=True):
    """Return named trimesh components. Width and height are actual target dimensions.
    Backing is a closed bowl (not an open window); iconographic recess intentionally blank.
    Native Z-up; GLB export converts to Y-up. Separate meshes overlap intentionally.
    """
    if min(width,height,depth_scale)<=0:raise ValueError('positive dimensions required')
    groups={}
    def add(name,m,color=STONE):
        if isinstance(m,list):m=trimesh.util.concatenate(m)
        m.visual.face_colors=np.tile(np.r_[color,255].astype(np.uint8),(len(m.faces),1));groups[name]=m
    def carve(name,g,base,depth,bevel=.006,color=STONE):add(name,relief(g,base,depth,bevel),color)
    def ell(x,z,y,rx,rz,ry):
        m=trimesh.creation.icosphere(subdivisions=3);m.apply_scale([rx,ry,rz]);m.apply_translation([x,-y,z]);return m
    shape=onion();cut=opening();main=shape.difference(cut)
    # Solid thick relief field, then separate stepped borders around the onion and aperture.
    carve('01_onion_gable',main,-.095,.165,.016)
    border=shape.difference(shape.buffer(-.026)).difference(cut)
    carve('02_outer_raised_fillet',border,.060,.025,.005,PALE)
    inner=cut.buffer(.035).difference(cut).intersection(shape)
    carve('03_aperture_moulding',inner,.060,.052,.009,PALE)
    ring=cut.buffer(.058).difference(cut.buffer(.043)).intersection(shape)
    carve('04_secondary_aperture_fillet',ring,.057,.022,.004)
    if include_recess:
        # A faceted concentric bowl, flattened back in the opening, sculptural subject deliberately unspecified.
        a=np.linspace(0,2*np.pi,121)[:-1];V=[];F=[];N=len(a)
        for rr,dep in [(r,.035-.144*np.sqrt(max(0,1-r*r))) for r in np.linspace(1,.001,30)]:
            V.extend(np.c_[.213*rr*np.cos(a),np.full(N,-dep),.307+.222*rr*np.sin(a)])
        for j in range(29):
            for i in range(N):
                k=j*N+i;l=j*N+(i+1)%N;F.extend([[k,l,l+N],[k,l+N,k+N]])
        m=trimesh.Trimesh(vertices=V,faces=F,process=True);m.fix_normals();add('05_recessed_bowl',m,DARK)
    # Two mirrored, branching ears: continuous tapered leaves with scrolls nested within.
    ear=Polygon(path([[(.305,.062),(.42,.02),(.5,.045),(.491,.13)],[(.491,.13),(.46,.18),(.49,.24),(.505,.32)],[(.505,.32),(.54,.405),(.485,.47),(.447,.443)],[(.447,.443),(.407,.413),(.429,.38),(.399,.352)],[(.399,.352),(.34,.31),(.37,.195),(.305,.062)]]))
    ears=unary_union([ear,scale(ear,-1,1,origin=(0,0))]);carve('06_streaming_ears',ears,-.08,.135,.013)
    stems=[];leaves=[]
    for s in [-1,1]:
        def mirror(g):return scale(g,s,1,origin=(0,0))
        stems.append(mirror(ribbon([[(.326,.074),(.49,.112),(.397,.25),(.465,.424)]],.019)))
        for x,z,r in [(.446,.103,.035),(.438,.195,.03),(.451,.271,.025),(.478,.347,.023)]:stems.append(mirror(scroll(x,z,r,.4,1.05)))
        for x,z,a in [(.437,.14,30),(.448,.22,-35),(.462,.30,-25),(.472,.385,40)]:
            leaf=scale(Point(x,z).buffer(1,quad_segs=12),.009,.03,origin=(x,z));leaves.append(mirror(rotate(leaf,a,origin=(x,z))))
    carve('07_ear_foliage',unary_union(stems+leaves).intersection(ears),.052,.025,.003,PALE)
    # Scroll band following circular opening, with alternating palmettes.
    fil=[];beads=[]
    for a in np.linspace(.06*np.pi,1.94*np.pi,19):
        x=.312*np.sin(a);z=.307+.309*np.cos(a)
        fil.append(scroll(x,z,.032,a,.98))
        if z>.12:
            fil.append(scale(Point(x+.015*np.sin(a),z+.015*np.cos(a)).buffer(1,quad_segs=10),.009,.014,origin=(x+.015*np.sin(a),z+.015*np.cos(a))))
    fil.append(LineString([( .31*np.sin(a),.307+.311*np.cos(a)) for a in np.linspace(.1,2*np.pi-.1,160)]).buffer(.004))
    field=main.difference(border.buffer(.005)).difference(cut.buffer(.065))
    carve('08_foliate_arch_band',unary_union(fil).intersection(field),.069,.025,.002,PALE)
    for a in np.linspace(.13*np.pi,1.87*np.pi,35):
        x=.224*np.sin(a);z=.307+.234*np.cos(a)
        if z>.093:beads.append(ell(x,z,.115,.009,.009,.009))
    add('09_inner_beaded_rim',beads,PALE)
    # Monster finial, a stylised kirttimukha-like mask: sculptural study, not a replica.
    face=unary_union([scale(Point(0,.736).buffer(1,quad_segs=20),.088,.083,origin=(0,.736)),scale(Point(0,.684).buffer(1),.064,.05,origin=(0,.684))])
    crown=[]
    for s in [-1,1]:
        crown.append(scale(ribbon([[(.014,.782),(.037,.861),(.101,.873),(.089,.817)],[(.089,.817),(.080,.785),(.048,.788),(.053,.81)]],.030),s,1,origin=(0,0)))
        crown.append(scale(scroll(.103,.748,.041,1.1,1.1),s,1,origin=(0,0)))
    carve('10_finial_mask_and_scrolls',unary_union([face,*crown]),-.04,.125,.010)
    facial=[]
    for s in [-1,1]:
        facial.extend([ell(s*.038,.750,.094,.026,.012,.017),ell(s*.038,.750,.109,.010,.008,.010),ell(s*.043,.711,.087,.027,.017,.012)])
    facial.extend([ell(0,.728,.102,.023,.026,.021),ell(0,.691,.087,.045,.013,.009)])
    add('11_finial_modelled_features',facial)
    brows=[]
    for s in [-1,1]:
        brows.append(scale(ribbon([[(.006,.765),(.018,.798),(.065,.791),(.071,.766)]],.018),s,1,origin=(0,0)))
        brows.append(scale(ribbon([[(.012,.692),(.022,.675),(.026,.678),(.035,.669)]],.014),s,1,origin=(0,0)))
    carve('12_finial_brows_fangs',unary_union(brows),.092,.026,.004,PALE)
    mane=[]
    for sign in [-1,1]:
        for x,z,r in [(.076,.714,.018),(.088,.743,.017),(.075,.771,.014),(.052,.805,.012)]:
            mane.append(scale(scroll(x,z,r,.3,.87),sign,1,origin=(0,0)))
    carve('12b_finial_mane',unary_union(mane),.081,.018,.002,PALE)
    # Low moulded sill is split at the keyhole; gable centre can receive a separate sculpture later.
    for j,(z,h,w,d) in enumerate([(0,.016,.99,.16),(.016,.018,.96,.14),(.034,.019,.93,.15),(.053,.015,.95,.17)]):
        sill=box(-w/2,z,w/2,z+h).difference(box(-.072,-.01,.072,.09));carve(f'13_sill_{j}',sill,-.085,d,.003)
    # Fine geometric ornament on sill; simplified from comparable moulded bands.
    diamonds=[]
    for x in np.arange(-.43,.44,.038):
        if abs(x)<.09:continue
        diamonds.append(LineString([(x-.015,.026),(x,.039),(x+.015,.026),(x,.013),(x-.015,.026)]).buffer(.0024))
    carve('13b_sill_diamond_band',unary_union(diamonds),.073,.014,.001,PALE)
    # Add a neck extending upward into the lower lata; keep separately editable.
    neck=unary_union([box(-.032,.805,.032,.884),scale(Point(0,.873).buffer(1),.044,.019,origin=(0,.873))]);carve('14_lata_junction',neck,-.065,.10,.006)
    mesh=trimesh.util.concatenate(list(groups.values()));mn,mx=mesh.bounds;span=mx-mn
    for m in groups.values():m.vertices[:,0]*=width/span[0];m.vertices[:,2]*=height/span[2];m.vertices[:,1]*=width*depth_scale
    return groups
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
    d.text((38,32),'BIJAMANDAL / COMPONENT 03',font=font(24),fill=(64,49,35));d.text((38,65),title,font=font(20),fill=(90,72,55));d.text((38,1130),'Comparative Paramara pediment study',font=font(19),fill=(90,72,55));im.save(OUT/file)


if __name__=='__main__':
    meshes=build_component();scene=trimesh.Scene()
    for k,m in meshes.items():
        cp=m.copy();cp.apply_transform(trimesh.transformations.rotation_matrix(-np.pi/2,[1,0,0]));scene.add_geometry(cp,geom_name=k,node_name=k)
    scene.export(OUT/'mahanasi_v1.glb');m=trimesh.util.concatenate(list(meshes.values()));print('parts',len(meshes),'faces',len(m.faces),'bounds',m.bounds)
    render(m,-90,0,'mahanasi_v1_front.png','Mahanasi v1 | front elevation')
    render(m,-65,9,'mahanasi_v1_perspective.png','Mahanasi v1 | three-quarter view')
