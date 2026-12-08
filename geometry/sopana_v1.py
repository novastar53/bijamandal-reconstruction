"""Bijamandal component 08: two-flight cardinal stair. Metres, Z up internally,
Y up in GLB. Photo-derived arrangement; dimensions are working estimates.
Local approach faces negative Y. No third flight is assumed: access over an
additional vedibandha requires a separate integration decision.
Dependencies: numpy, trimesh, shapely, pillow, numba, matplotlib.
"""
from pathlib import Path
import numpy as np
import trimesh
from shapely.geometry import Polygon
from shapely import constrained_delaunay_triangles
from PIL import Image, ImageDraw, ImageFont
from numba import njit
OUT=Path(__file__).resolve().parent

def box(x0,x1,y0,y1,z0,z1):
    m=trimesh.creation.box(extents=[x1-x0,y1-y0,z1-z0]);m.apply_translation([(x0+x1)/2,(y0+y1)/2,(z0+z1)/2]);return m

def stepped_prism(x0,x1,y0,y1,z0,h,n):
    """Closed prism of a stepped yz section, ascending inward (+Y)."""
    d=(y1-y0)/n;r=h/n
    yz=[(y0,z0),(y1,z0),(y1,z0+h)]
    for i in range(n-1,-1,-1):
        yz.append((y0+i*d,z0+(i+1)*r))
        if i: yz.append((y0+i*d,z0+i*r))
    p=Polygon(yz); yz=np.array(p.exterior.coords)[:-1];N=len(yz)
    v=list(np.c_[np.full(N,x0),yz])+list(np.c_[np.full(N,x1),yz]);f=[]
    for i in range(N):j=(i+1)%N;f.extend([[i,j,N+j],[i,N+j,N+i]])
    for tri in constrained_delaunay_triangles(p).geoms:
        q=np.array(tri.exterior.coords)[:3]
        for x in [x0,x1]:
            a=len(v);v.extend(np.c_[np.full(3,x),q]);f.append([a,a+1,a+2])
    m=trimesh.Trimesh(v,f,process=True);m.fix_normals();return m

def build_component(base_width=51, platform_height=5.14, lower_height=1.43,
                    shrine_width=34, lower_width=10.8, upper_width=3.8,
                    lower_risers=5, upper_risers=13, lower_run=2.7,
                    landing_depth=1.65, cheek_width=1.6):
    if not 0<lower_height<platform_height:raise ValueError('Invalid terrace height')
    if min(lower_risers,upper_risers)<1 or min(lower_width,upper_width,lower_run,landing_depth,cheek_width)<=0:raise ValueError('Positive dimensions required')
    # Match component 06: top pitha extends 1.34m beyond reference shrine.
    outer=-base_width/2; top=-(shrine_width/2+1.34*shrine_width/34)
    start=outer+landing_depth; end=top+.15
    if end<=start:raise ValueError('No space for upper flight')
    G={};a=lower_height/lower_risers;b=(platform_height-lower_height)/upper_risers
    def add(key,mesh,c):
        mesh.visual.face_colors=np.tile([*c,255],(len(mesh.faces),1));G.setdefault(key,[]).append(mesh)
    # Wraparound lower flight: nested rectangular courses on three exposed sides.
    tread=lower_run/lower_risers
    for i in range(lower_risers):
        half=lower_width/2-i*tread*.65; y0=outer-lower_run+i*tread
        add('01_lower_wraparound_steps',box(-half,half,y0,start,a*i,a*(i+1)),(166+i*2,132+i*2,104+i*2))
        # shallow tread-front nosing; no projection beyond specified first tread
        add('02_lower_nosings',box(-half,half,y0,y0+.075,a*(i+1)-.055,a*(i+1)),(185,148,117))
    # Landing, with paving laid inside the top course. Thin scored slabs instead of black gaps.
    half=lower_width/2-(lower_risers-1)*tread*.65
    # Top lower tread already spans landing; tiles recessed into its top, no increase in height.
    y0=outer-tread; y1=start
    for i in range(8):
        x0=-half+i*2*half/8;x1=-half+(i+1)*2*half/8
        for j in range(3):
            ya=y0+j*(y1-y0)/3;yb=y0+(j+1)*(y1-y0)/3
            add('03_landing_paving',box(x0+.012,x1-.012,ya+.012,yb-.012,lower_height-.015,lower_height+.002),((172,137,108),(176,140,110),(169,134,105))[(i+j)%3])
    add('04_upper_flight',stepped_prism(-upper_width/2,upper_width/2,start,end,lower_height,platform_height-lower_height,upper_risers),(171,136,109))
    d=(end-start)/upper_risers
    for i in range(upper_risers):
        ya=start+i*d;z=lower_height+(i+1)*b
        add('05_upper_nosings',box(-upper_width/2,upper_width/2,ya,ya+.07,z-.045,z),(190,153,123))
        # slight colour variations between three paving blocks; tops exactly match tread
        for j in range(3):
            x0=-upper_width/2+j*upper_width/3;x1=x0+upper_width/3
            add('06_upper_tread_blocks',box(x0+.009,x1-.009,ya+.075,ya+d-.012,z-.008,z+.0005 if i<upper_risers-1 else z),[(176,141,113),(181,145,115),(173,137,108)][(i+j)%3])
    # Heavy masonry cheeks, not modern railings. Five stair-stepped groups with layered
    # projecting mouldings. Their cap heights follow the adjacent flight.
    cuts=np.round(np.linspace(0,upper_risers,6)).astype(int)
    for side in [-1,1]:
        def flank(lo,hi,ya,yb,za,zb,key,col):
            x0,x1=sorted([side*lo,side*hi]);add(key,box(x0,x1,ya,yb,za,zb),col)
        for k in range(5):
            i,j=cuts[k:k+2];ya=start+i*d;yb=start+j*d;cap=min(platform_height,lower_height+j*b+.42)
            inner=upper_width/2;outerx=inner+cheek_width*(1-.06*k)
            flank(inner,outerx+.17,ya,yb,lower_height,lower_height+.20,'07_cheek_foot',(147,112,88))
            flank(inner,outerx,ya,yb,lower_height+.20,cap-.20,'08_cheek_masonry',(160,125,99))
            # outward stepped offset bands, progressively higher on each block
            for f in [.25,.48,.70]:
                z=lower_height+f*(cap-lower_height)
                flank(outerx-.06,outerx+.12,ya+.015,yb-.015,z,z+.065,'09_cheek_mouldings',(179,142,110))
            flank(inner,outerx+.14,ya,yb,cap-.20,cap-.11,'10_cheek_cap',(180,143,112))
            flank(inner,outerx+.21,ya,yb,cap-.11,cap,'10_cheek_cap',(188,151,121))
    return {k:trimesh.util.concatenate(v) for k,v in G.items()}

def four_stairs(**kwargs):
    G=build_component(**kwargs);out={}
    for i,name in enumerate(['south','east','north','west']):
        T=trimesh.transformations.rotation_matrix(i*np.pi/2,[0,0,1])
        for k,m in G.items():
            a=m.copy();a.apply_transform(T);out[name+'_'+k]=a
    return out

@njit(cache=True)
def raster(pix,depth,faces,colors,visible,canvas):
    H,W=canvas.shape[:2];buf=np.full((H,W),-1e20)
    for j in visible:
        i0,i1,i2=faces[j];x0,y0=pix[i0];x1,y1=pix[i1];x2,y2=pix[i2];d0,d1,d2=depth[i0],depth[i1],depth[i2];det=(y1-y2)*(x0-x2)+(x2-x1)*(y0-y2)
        if abs(det)<1e-8:continue
        for y in range(max(0,int(np.floor(min(y0,y1,y2)))),min(H,int(np.ceil(max(y0,y1,y2)))+1)):
            for x in range(max(0,int(np.floor(min(x0,x1,x2)))),min(W,int(np.ceil(max(x0,x1,x2)))+1)):
                a=((y1-y2)*(x+.5-x2)+(x2-x1)*(y+.5-y2))/det;b=((y2-y0)*(x+.5-x2)+(x0-x2)*(y+.5-y2))/det;c=1-a-b
                if min(a,b,c)>=-1e-6:
                    z=a*d0+b*d1+c*d2
                    if z>buf[y,x]:buf[y,x]=z;canvas[y,x]=colors[j]
    return canvas

def render(mesh,az,el,file,title):
    az,el=np.radians([az,el]);view=np.array([np.cos(el)*np.cos(az),np.cos(el)*np.sin(az),np.sin(el)]);right=np.array([-np.sin(az),np.cos(az),0]);up=np.cross(view,right)
    vert=mesh.vertices;proj=np.c_[vert@right,vert@up,vert@view];f=mesh.faces;norm=mesh.face_normals;visible=np.flatnonzero(norm@view>1e-8)
    pix=proj[:,:2].copy();mn=pix.min(0);mx=pix.max(0);s=min(1250/(mx[0]-mn[0]),730/(mx[1]-mn[1]));pix[:,0]=(pix[:,0]-(mn[0]+mx[0])/2)*s+700;pix[:,1]=-(pix[:,1]-(mn[1]+mx[1])/2)*s+465
    light=np.array([-.58,-.4,.71]);shade=.33+.67*np.clip(norm@light,0,1);colors=np.clip(mesh.visual.face_colors[:,:3]*shade[:,None],0,255).astype(np.uint8)
    im=Image.fromarray(raster(pix,proj[:,2].copy(),f,colors,visible,np.full((930,1400,3),[242,238,230],dtype=np.uint8)));draw=ImageDraw.Draw(im)
    font=lambda n:ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',n)
    draw.text((42,26),'BIJAMANDAL / COMPONENT 08',font=font(26),fill=(64,49,35));draw.text((42,65),title,font=font(22),fill=(90,72,55));draw.text((42,878),'Photo-informed staircase | dimensions provisional',font=font(20),fill=(90,72,55));im.save(OUT/file)


def export(G,path):
    sc=trimesh.Scene()
    for name,m in G.items():
        a=m.copy();a.apply_transform(trimesh.transformations.rotation_matrix(-np.pi/2,[1,0,0]));sc.add_geometry(a,geom_name=name,node_name=name)
    sc.export(path)

if __name__=='__main__':
    G=build_component();m=trimesh.util.concatenate(list(G.values()));export(G,OUT/'sopana_v1.glb');export(four_stairs(),OUT/'sopana_v1_cardinal.glb')
    print('bounds',m.bounds,'faces',len(m.faces),'groups',len(G),'individual watertight',[(k,v.is_watertight) for k,v in G.items()],flush=True)
    render(m,-62,32,'sopana_v1_perspective.png','Two-flight staircase | broad approach and moulded cheeks')
    render(m,-90,18,'sopana_v1_front.png','Eastern approach | front view')
    render(m,0,0,'sopana_v1_side.png','Side elevation | 5.14 m total rise')
