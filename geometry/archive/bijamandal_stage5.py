"""Conceptual Bijamandal massing model, metres, Z-up internally.
51 m platform, 5.14 m platform height; 23 m reference width.
Hardy 2023 plate 9.9 proportions; geometry and ornament conjectural.
Requires numpy, shapely, trimesh, pillow, numba. Run to export GLB and previews.
"""
import numpy as np
from shapely.geometry import Polygon, box, Point
from shapely.ops import unary_union, triangulate
from shapely.affinity import scale, rotate, translate
from shapely.geometry.polygon import orient
import trimesh
from PIL import Image, ImageDraw, ImageFont
from pathlib import Path
OUT=Path(__file__).resolve().parent
W=23.; B=W/19; C=2.4*W/38
BASE=5.14; V=5*B; J=8*B; COR=3*B; START=BASE+V+J+COR
TIER=np.array([3*B,5*C,4.625*C,4.25*C,3.875*C,3.5*C,3.125*C]); TOP=START+TIER.sum(); SHOULDER=TOP+1.125*C; H=BASE+3.4*W
STONE=[174,133,98]; LIGHT=[196,158,119]; DARK=[131,93,66]; ACC=[181,143,105]; RECESS=[73,55,43]
parts={}
def add(name, mesh, color):
    mesh.visual.face_colors=np.tile(np.array([*color,255],dtype=np.uint8),(len(mesh.faces),1)); parts.setdefault(name,[]).append(mesh)
def polygon_cap(p,z,up):
    vs=[]; fs=[]
    for t in triangulate(p):
        if not p.covers(t.representative_point()): continue
        if t.intersection(p).area < t.area*.999999: continue
        xy=np.array(orient(t,1).exterior.coords)[:3]; k=len(vs); vs.extend(np.c_[xy,np.full(3,z)]); fs.append([k,k+1,k+2] if up else [k,k+2,k+1])
    return vs,fs

def loft(name,p,profiles,color,center=(0,0),angle=0):
    p=orient(p,1); xy=np.array(p.exterior.coords)[:-1]; n=len(xy); vv=[]; ff=[]
    for z,s in profiles: vv.extend(np.c_[xy*s,np.full(n,z)])
    for i in range(len(profiles)-1):
        for k in range(n):
            a=i*n+k; b=i*n+(k+1)%n; ff.extend([[a,b,b+n],[a,b+n,a+n]])
    for k in [0,-1]:
        z,s=profiles[k]; v,f=polygon_cap(scale(p,s,s,origin=(0,0)),z,k==-1); off=len(vv); vv.extend(v); ff.extend(np.asarray(f)+off)
    m=trimesh.Trimesh(vertices=vv,faces=ff,process=True)
    if angle: m.apply_transform(trimesh.transformations.rotation_matrix(angle,[0,0,1]))
    m.apply_translation([*center,0]); add(name,m,color)
def cube(name,xyz,ext,color,angle=0):
    m=trimesh.creation.box(extents=ext); m.apply_transform(trimesh.transformations.rotation_matrix(angle,[0,0,1])); m.apply_translation(xyz); add(name,m,color)
def radial(name,profile,color,ribs=0):
    n=96; a=np.arange(n)*2*np.pi/n; v=[]; f=[]
    for z,r in profile:
        rr=r*(1+(.065*np.cos(a*ribs) if ribs else 0)); v.extend(np.c_[rr*np.cos(a),rr*np.sin(a),np.full(n,z)])
    for i in range(len(profile)-1):
        for k in range(n):
            j=i*n+k; q=i*n+(k+1)%n; f.extend([[j,q,q+n],[j,q+n,j+n]])
    for k in [0,-1]:
        j=len(v); v.append([0,0,profile[k][0]]); off=0 if k==0 else (len(profile)-1)*n
        for a in range(n): f.append([j,off+(a+1)%n,off+a] if k==0 else [j,off+a,off+(a+1)%n])
    add(name,trimesh.Trimesh(vertices=v,faces=f,process=True),color)
# Stage 1: regularized staggered-square outline.
q=np.array([[0,-1],[.36,-1],[.36,-.7965],[.581,-.7965],[.581,-.581],[.7965,-.581],[.7965,-.36],[1,-.36],[1,0]])
coords=[]
for a in np.arange(4)*np.pi/2:
    R=np.array([[np.cos(a),-np.sin(a)],[np.sin(a),np.cos(a)]]); coords.extend(q@R.T)
lower=Polygon(coords).buffer(0); lower=scale(lower,25.5,25.5,origin=(0,0))
# faceted orthogonal projection units; not a generic star.
def facet_plan(span):
    r=1.; d=1/6; core=Polygon([(0,-r),(r,0),(0,r),(-r,0)])
    u=unary_union([box(-.69*d,-.4*d,.69*d,.4*d),box(-.54*d,-.54*d,.54*d,.54*d),box(-.4*d,-.69*d,.4*d,.69*d)])
    elems=[core]
    for a in range(0,360,90):
        for i in range(6): elems.append(rotate(translate(u,i*d,-r+i*d),a,origin=(0,0)))
        elems.append(rotate(box(-.13,-1.06,.13,-.79),a,origin=(0,0)))
    p=unary_union(elems).buffer(0); s=span/(p.bounds[2]-p.bounds[0]); return scale(p,s,s,origin=(0,0))
upper=facet_plan(39.5); shrine=facet_plan(34)
loft('01_lower_jagati',lower,[(0,1),(0.25,1),(0.25,.99),(1.15,.99),(1.22,1),(1.43,1)],STONE)
# pitha profile; visually based on surviving courses; 1.43+3.71=5.14.
loft('02_upper_pitha',upper,[(1.43,1),(1.63,1),(1.68,.985),(1.86,.985),(2.02,.966),(2.18,.985),(2.36,.985),(2.43,.963),(2.65,.953),(2.86,.965),(3.03,.971),(3.12,.95),(3.35,.94),(3.52,.95),(3.7,.957),(3.78,.935),(4.05,.928),(4.25,.938),(4.48,.955),(4.66,.94),(4.85,.925),(5.14,.925)],STONE)
# Separate vedibandha: provisional 5 units. Profile is a compact schematic of mouldings.
loft('03_vedibandha',shrine,[(BASE,1.05),(BASE+.25,1.05),(BASE+.45,1.015),(BASE+.75,1.03),(BASE+1.0,1.025),(BASE+1.2,.98),(BASE+1.6,.99),(BASE+2.1,1.035),(BASE+2.65,1.055),(BASE+3.25,1.025),(BASE+3.65,.99),(BASE+4.05,.98),(BASE+4.35,1.01),(BASE+4.75,1.035),(BASE+5.1,1.015),(BASE+5.45,.99),(BASE+V,1)],LIGHT)
wall0=BASE+V; wall1=wall0+J
loft('04_jangha_core',shrine,[(wall0,1),(wall1,1)],STONE)
# Stairways, oriented outward on cardinal axes. Multiple flights, no interior modeled.
for a in np.arange(4)*np.pi/2:
    v=np.array([np.cos(a),np.sin(a)])
    # Five broad treads outside lower platform, thirteen narrower from edge to top terrace.
    for i in range(5):
        z=1.43*(i+1)/5; rr=25.5+(4-i)*.53+.265; cube('05_cardinal_stairs',[*(v*rr),z/2],[.55,10.2-i*.25,z],LIGHT,a)
    for i in range(13):
        z=1.43+(BASE-1.43)*(i+1)/13; rr=25.5-(i+.5)*(25.5-18.25)/13; cube('05_cardinal_stairs',[*(v*rr),(z+1.43)/2],[(25.5-18.25)/13+.05,4.5,z-1.43],LIGHT,a)
    # A further flight is required by separate vedibandha interpretation; conjectural.
    for i in range(21):
        z=BASE+V*(i+1)/21; rr=22-(i+.5)*5.4/21; cube('06_shrine_stairs',[*(v*rr),(z+BASE)/2],[5.4/21+.04,3.3,z-BASE],ACC,a)
    # Doorway recess is represented by a dark inset panel, not a hollow interior.
    rr=17.17; cube('07_door_recess',[*(v*rr),wall0+J*.40],[.16,3.3,J*.80],RECESS,a)
    for s in [-1,1]:
        tangent=np.array([-v[1],v[0]]); pos=v*17.27+tangent*s*1.95
        cube('07_door_frame',[*pos,wall0+J*.44],[.48,.55,J*.88],LIGHT,a)
    cube('07_door_frame',[*(v*17.27),wall0+J*.88],[.50,4.5,.6],LIGHT,a)
# Find the actual faceted wall boundary along a ray.
def boundary(p,ang):
    from shapely.geometry import LineString
    v=np.array([np.cos(ang),np.sin(ang)]); g=p.boundary.intersection(LineString([(0,0),tuple(v*100)])); points=list(g.geoms) if hasattr(g,'geoms') else [g]; return max(np.linalg.norm(np.array(pt.coords)[0]) for pt in points if not pt.is_empty)
angles=[(q*90+i*11.25)*np.pi/180 for q in range(4) for i in range(1,8)]
# Articulated wall pilasters aligned with 28 vertical shrine chains; blank niche fields.
for ang in angles:
    r=boundary(shrine,ang); vec=np.array([np.cos(ang),np.sin(ang)]); pos=vec*(r+.12)
    p=box(-.4,-.62,.4,.62)
    loft('08_wall_pilasters',p,[(wall0,1.25),(wall0+.7,1.25),(wall0+.9,.85),(wall1-.9,.85),(wall1-.55,1.15),(wall1,1.15)],ACC,pos,ang)
    cube('09_blank_niche_fields',[*(vec*(r+.50)),wall0+J*.40],[.09,.67,J*.47],DARK,ang)
    cube('09_blank_niche_fields',[*(vec*(r+.58)),wall0+J*.67],[.28,1.1,.25],LIGHT,ang)
# Projecting cornice
loft('10_cornice',shrine,[(wall1,1),(wall1+.3,1.02),(wall1+.7,1.01),(wall1+1.1,1.04),(wall1+1.55,1.075),(wall1+2,1.06),(wall1+2.45,1.03),(wall1+2.85,1.06),(START,1)],LIGHT)
# Tower taper and 28 chains with seven diminishing bhumis.
def taper(z): return 1-(1-13.8/34)*np.clip((z-START)/(SHOULDER-START),0,1)**1.4
# Core inset so miniature elements remain legible; 34 m nominal exterior envelope.
loft('11_shikhara_core',shrine,[(z,.86*taper(z)) for z in np.linspace(START,SHOULDER,46)],STONE)
# miniature shrine profile: short pillar topped by curvilinear miniature roof.
mini=Polygon([(-.5,-.22),(-.38,-.22),(-.38,-.38),(-.22,-.38),(-.22,-.5),(.22,-.5),(.22,-.38),(.38,-.38),(.38,-.22),(.5,-.22),(.5,.22),(.38,.22),(.38,.38),(.22,.38),(.22,.5),(-.22,.5),(-.22,.38),(-.38,.38),(-.38,.22),(-.5,.22)])
for ang in angles:
    v=np.array([np.cos(ang),np.sin(ang)]); r=boundary(shrine,ang); z=START
    for k,h in enumerate(TIER):
        t=taper(z+h*.4); pos=v*(r*t*.94); width=min(3.2*t, .85*h if k==0 else .72*h)
        # align faceted mini-spires to cardinal axes; columns grouped by quadrant.
        if k>0:
            loft('12_kutastambha_pillars',mini,[(z,width*.82),(z+h*.08,width*.82),(z+h*.14,width*.56),(z+h*.39,width*.56),(z+h*.45,width*.82),(z+h*.5,width*.9)],ACC,pos)
        b=z if k==0 else z+h*.5; hh=z+h-b
        loft('13_kuta_roofs',mini,[(b,width),(b+hh*.09,width),(b+hh*.18,width*.86),(b+hh*.43,width*.72),(b+hh*.68,width*.50),(b+hh*.84,width*.32),(b+hh*.87,width*.54),(b+hh*.93,width*.54),(b+hh*.95,width*.26),(b+hh,width*.10)],LIGHT,pos)
        z+=h
# Four continuous latas, broad at base, narrow at shoulder, with repeated abstract gavaksha reliefs.
for a in np.arange(4)*np.pi/2:
    v=np.array([np.cos(a),np.sin(a)]); u=np.array([-v[1],v[0]])
    vv=[]; ff=[]; zlist=np.linspace(START,TOP,40)
    for z in zlist:
        t=taper(z); r=17*t; w=2.0*t; thick=.9*t
        for x,y in [(-w,r-thick),(w,r-thick),(w,r),(-w,r)]: vv.append([*(u*x+v*y),z])
    for k in range(len(zlist)-1):
        for j in range(4):
            x=k*4+j;y=k*4+(j+1)%4;ff.extend([[x,y,y+4],[x,y+4,x+4]])
    ff.extend([[0,2,1],[0,3,2],[-4,-3,-2],[-4,-2,-1]]); ff=np.array(ff);ff[ff<0]+=len(vv)
    add('14_cardinal_latas',trimesh.Trimesh(vertices=vv,faces=ff,process=True),ACC)
    for z in np.linspace(START+1,TOP-1,25):
        t=taper(z); r=17*t; p=v*(r+.08); # pointed lozenge relief motif as schematic gavaksha placeholder
        m=trimesh.creation.icosphere(subdivisions=1,radius=1); m.apply_scale([.18,.65*t,.45]);m.apply_transform(trimesh.transformations.rotation_matrix(a,[0,0,1]));m.apply_translation([*p,z]);add('15_lata_relief',m,LIGHT)
# 1 1/8-unit vedi, followed by crown divisions as in plate 9.9.
radial('16_vedi',[(TOP,6.9),(TOP+.25,7.0),(SHOULDER-.3,6.65),(SHOULDER,6.9)],ACC)
z=SHOULDER
# crown: 2, 1.5, 1, 1, 1, 1, 3, 2 units, sum 12.5
for i,(u,radii) in enumerate([(2,[6.9,6.6,6.4,6.9]),(1.5,[6.9,7.9,8.45,8.6,8.45,7.9,6.8]),(1,[6.8,6.2,5.8]),(1,[5.8,5.4,4.9]),(1,[4.9,4.5,4.0]),(1,[4,3.6,2.1]),(3,[2.1,2.5,3.0,2.6,1.4,1.1]),(2,[1.1,1.25,.65,.18,.025])]):
    dz=u*C; radial('17_crown',[(z+dz*j/(len(radii)-1),r) for j,r in enumerate(radii)],LIGHT if i%2 else ACC, ribs=32 if i==1 else 0); z+=dz
assert abs(z-H)<1e-8
scene=trimesh.Scene(); meshes=[]
for name,mm in parts.items():
    mesh=trimesh.util.concatenate(mm); meshes.append(mesh); export=mesh.copy(); export.apply_transform(trimesh.transformations.rotation_matrix(-np.pi/2,[1,0,0])); scene.add_geometry(export,geom_name=name,node_name=name)
scene.export(OUT/'bijamandal_stage5.glb')
allmesh=trimesh.util.concatenate(meshes)
print('mesh bounds',allmesh.bounds,'triangles',len(allmesh.faces),'height',H)
# Orthographic preview: render visible triangles with z-buffer using OpenCV polygon painter by depth.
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

def preview(az,el,filename):
    az,el=np.radians([az,el]); view=np.array([np.cos(el)*np.cos(az),np.cos(el)*np.sin(az),np.sin(el)]); right=np.array([-np.sin(az),np.cos(az),0]); up=np.cross(view,right)
    vert=allmesh.vertices; proj=np.c_[vert@right,vert@up,vert@view]; f=allmesh.faces; norm=allmesh.face_normals
    visible=np.flatnonzero(norm@view>1e-8); depth=proj[f[visible],2].mean(axis=1); order=visible[np.argsort(depth)]
    im=Image.new('RGB',(1350,1550),(245,240,230)); draw=ImageDraw.Draw(im)
    pix=proj[:,:2].copy(); mn=pix.min(0);mx=pix.max(0);s=min(1120/(mx[0]-mn[0]),1285/(mx[1]-mn[1])); pix[:,0]=(pix[:,0]-(mn[0]+mx[0])/2)*s+675;pix[:,1]=-(pix[:,1]-(mn[1]+mx[1])/2)*s+760
    light=np.array([.35,-.5,.79]);light/=np.linalg.norm(light); shade=.58+.42*np.clip(norm@light,0,1); colors=np.clip(allmesh.visual.face_colors[:,:3]*shade[:,None],0,255).astype(np.uint8)
    im=Image.fromarray(raster(pix,proj[:,2].copy(),f,colors,visible,np.array(im)));draw=ImageDraw.Draw(im)
    def font(size): return ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',size)
    draw.text((58,35),'BIJAMANDAL  /  VIDISHA',font=font(32),fill=(65,49,35));draw.text((58,78),'Conjectural completed Bhūmija temple — stage 5 massing',font=font(23),fill=(96,76,58))
    draw.text((58,1450),f'51 m platform   |   {H:.2f} m elevation   |   seven bhūmis',font=font(25),fill=(65,49,35));draw.text((58,1490),'Procedural geometry; ornament and interior not reconstructed.',font=font(20),fill=(96,76,58));im.save(OUT/filename)
preview(-55,14,'bijamandal_stage5_perspective.png');preview(0,0,'bijamandal_stage5_elevation.png');preview(-45,57,'bijamandal_stage5_aerial.png')
