"""Component 07, conjectural crown after Hardy (2015), p.73 fig.2.74.
Metres, Z up internally, Y up in GLB. Requires numpy, scipy, trimesh, pillow, numba.
"""
from pathlib import Path
import numpy as np
import trimesh
from scipy.interpolate import PchipInterpolator
from PIL import Image,ImageDraw,ImageFont
from numba import njit
OUT=Path(__file__).resolve().parent
# Normalized height, radius, groove depth.
PROFILES=[
('01_griva',[(0,.77,0),(.018,.77,0),(.025,.81,0),(.043,.81,0),(.053,.73,0),(.105,.73,0),(.12,.76,0),(.14,.82,0),(.15,.82,0)]),
('02_lower_ring',[(.15,.82,0),(.16,.85,0),(.175,.86,0),(.185,.82,0)]),
('03_amalaka',[(.185,.82,0),(.20,.88,.04),(.23,.96,.085),(.28,1,.115),(.34,1,.12),(.39,.965,.10),(.435,.90,.055),(.46,.81,.012),(.47,.79,0)]),
('04_upper_ring',[(.47,.79,0),(.48,.81,0),(.49,.80,0),(.51,.75,0)]),
('05_lotus_cap',[(.51,.75,0),(.53,.73,.026),(.555,.64,.04),(.58,.54,.038),(.605,.46,.024),(.625,.35,.012),(.65,.23,0),(.66,.21,0)]),
('06_kalasa_foot',[(.66,.21,0),(.675,.24,0),(.69,.24,0),(.705,.18,0),(.72,.16,0)]),
('07_kalasa',[(.72,.16,0),(.74,.185,0),(.77,.23,0),(.81,.25,0),(.85,.235,0),(.88,.18,0),(.90,.125,0),(.915,.125,0),(.927,.17,0),(.939,.17,0),(.945,.11,0)]),
('08_finial',[(.945,.11,0),(.952,.11,0),(.964,.086,0),(.978,.06,0),(.991,.028,0),(1,.002,0)])]
def turned_profile(raw,diameter,height,ribs=0,color=(177,139,110)):
    a=np.array(raw,float);zz=np.unique(np.round(np.r_[a[:,0],np.linspace(a[0,0],a[-1,0],max(12,int((a[-1,0]-a[0,0])*240)))],10))
    radius=PchipInterpolator(a[:,0],a[:,1])(zz);depth=np.maximum(0,PchipInterpolator(a[:,0],a[:,2])(zz))
    n=max(192,ribs*12);th=np.arange(n)*2*np.pi/n
    groove=((1-np.cos(ribs*th))/2)**3 if ribs else np.zeros(n)
    rr=diameter/2*(radius[:,None]-depth[:,None]*groove[None,:])
    v=np.stack([rr*np.cos(th),rr*np.sin(th),np.broadcast_to(zz[:,None]*height,rr.shape)],axis=-1).reshape(-1,3)
    i=np.arange(n);j=(i+1)%n;f=[]
    for k in range(len(zz)-1):
        b=k*n;f.extend(np.c_[b+i,b+j,b+j+n]);f.extend(np.c_[b+i,b+j+n,b+i+n])
    b=len(v);v=np.vstack([v,[0,0,zz[0]*height],[0,0,zz[-1]*height]])
    f.extend(np.c_[np.full(n,b),j,i]);off=(len(zz)-1)*n;f.extend(np.c_[np.full(n,b+1),off+i,off+j])
    m=trimesh.Trimesh(v,np.array(f),process=True);m.visual.face_colors=np.tile([*color,255],(len(m.faces),1));return m

def build_component(height=9.8,diameter=17.0,ribs=40):
    if min(height,diameter)<=0 or int(ribs)!=ribs or ribs<8:raise ValueError('Positive dimensions and integer ribs >= 8 required')
    return {name:turned_profile(p,diameter,height,int(ribs) if i==2 else 24 if i==4 else 0,(176,137,108) if i in [0,3,5] else (187,148,117)) for i,(name,p) in enumerate(PROFILES)}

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
    draw.text((42,26),'BIJAMANDAL / COMPONENT 07',font=font(26),fill=(64,49,35));draw.text((42,65),title,font=font(22),fill=(90,72,55));draw.text((42,878),'Bhojpur-inspired crown | comparative reconstruction',font=font(20),fill=(90,72,55));im.save(OUT/file)

if __name__=='__main__':
    G=build_component();sc=trimesh.Scene()
    for name,m in G.items():
        cp=m.copy();cp.apply_transform(trimesh.transformations.rotation_matrix(-np.pi/2,[1,0,0]));sc.add_geometry(cp,geom_name=name,node_name=name)
    sc.export(OUT/'crown_v1.glb');m=trimesh.util.concatenate(list(G.values()));print('bounds',m.bounds,'faces',len(m.faces),'watertight',[(k,v.is_watertight) for k,v in G.items()],flush=True)
    render(m,-90,0,'crown_v1_front.png','Amalaka and kalasa | orthographic elevation')
    render(m,-60,18,'crown_v1_perspective.png','Amalaka and kalasa | raised three-quarter view')
