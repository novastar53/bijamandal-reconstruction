"""Bijamandal component 02: a comparative reconstruction of the Bhumija jala.
Reference: Adam Hardy, Parts and Wholes: The Story of the Gavaksa, figs 24e,48,49.
Coordinates: X across, Y relief (front is -Y), Z up. Pitch normalized to one.
Not a measured replica. Dependencies: numpy, shapely>=2.1, trimesh, pillow, numba.
"""
import numpy as np
import trimesh
from shapely import constrained_delaunay_triangles
from shapely.geometry import Polygon, Point, box
from shapely.geometry.polygon import orient
from shapely.ops import unary_union
from shapely.affinity import scale, translate
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from numba import njit
OUT=Path(__file__).parent
STONE=np.array([173,134,101]); LIGHT=np.array([184,145,110]); DARK=np.array([143,105,77])

def bez(points,n=20):
    p=np.array(points);t=np.linspace(0,1,n)[:,None];return (1-t)**3*p[0]+3*(1-t)**2*t*p[1]+3*(1-t)*t*t*p[2]+t**3*p[3]

def ribbon(segments, widths):
    """Variable-width carved bands with rounded tips."""
    polys=[]
    for i,s in enumerate(segments):
        pts=bez(s); w=np.linspace(widths[i],widths[i+1],len(pts))/2
        for j,(p,r) in enumerate(zip(pts,w)):
            polys.append(Point(*p).buffer(max(r,.004),quad_segs=6))
            if j:
                prev=pts[j-1]; d=p-prev; d/=max(np.linalg.norm(d),1e-8); n=np.array([-d[1],d[0]]); a=w[j-1]
                polys.append(Polygon([prev+n*a,p+n*r,p-n*r,prev-n*a]))
    return unary_union(polys)

def half_motif():
    # Type 24e: large sweeping ear, enclosing lobe, inner recurved tip.
    outer=ribbon([[(.13,.08),(.47,.04),(.67,.39),(.46,.62)],[(.46,.62),(.37,.76),(.15,.73),(.13,.92)]],[.08,.135,.105])
    inner=ribbon([[(.09,.105),(.39,.05),(.40,.42),(.22,.45)],[(.22,.45),(.06,.47),(.04,.23),(.16,.20)]],[.065,.095,.065])
    ear=ribbon([[(.33,.055),(.57,.05),(.70,.14),(.68,.32)],[(.68,.32),(.67,.49),(.55,.45),(.59,.36)]],[.06,.10,.045])
    crest=ribbon([[(.035,.88),(.15,.99),(.26,.98),(.23,.87)],[(.23,.87),(.21,.80),(.16,.83),(.18,.86)]],[.07,.075,.04])
    return unary_union([outer,inner,ear,crest])

def motif():
    h=half_motif()
    stem=ribbon([[(0,.45),(0,.55),(0,.66),(0,.78)],[(0,.78),(0,.87),(0,.94),(0,1.01)]],[.105,.11,.09])
    # Pendant trefoil and a basal heart-shaped foliate junction.
    p=unary_union([Point(0,.50).buffer(.065),Point(.075,.55).buffer(.055),Point(-.075,.55).buffer(.055),Point(0,.055).buffer(.06),Point(.06,.095).buffer(.045),Point(-.06,.095).buffer(.045)])
    return unary_union([h,scale(h,-1,1,origin=(0,0)),stem,p])

def polygons(g):
    if g.is_empty:return []
    if g.geom_type=='Polygon':return [g]
    if hasattr(g,'geoms'):return [p for v in g.geoms for p in polygons(v)]
    return []

def carved_mesh(geom, base, depth, bevel, color):
    """Triangulate bevelled stone relief, with relief depth highest in the interior."""
    v=[];f=[]
    def tri_surface(g,height,rev=False):
        for p in polygons(g):
            for t in constrained_delaunay_triangles(p).geoms:
                pts=list(orient(t,1).exterior.coords)[:3]; off=len(v); v.extend([(x,-height(x,z),z) for x,z in pts]);f.append([off,off+2,off+1] if rev else [off,off+1,off+2])
    for p in polygons(geom):
        if p.area<1e-7:continue
        p=orient(p,1)
        inset=p.buffer(-bevel,join_style=1); shoulder=base+depth*.48
        if inset.is_empty:
            tri_surface(p,lambda x,z:shoulder)
        else:
            tri_surface(inset,lambda x,z:base+depth)
            ring=p.difference(inset)
            tri_surface(ring,lambda x,z:shoulder+(base+depth-shoulder)*min(1,Point(x,z).distance(p.boundary)/bevel))
        tri_surface(p,lambda x,z:base,True)
        for loop in [p.exterior,*p.interiors]:
            pts=list(loop.coords)
            for (x,z),(xx,zz) in zip(pts,pts[1:]):
                k=len(v);v.extend([(x,-base,z),(xx,-base,zz),(xx,-shoulder,zz),(x,-shoulder,z)]);f.extend([[k,k+1,k+2],[k,k+2,k+3]])
    if not f:return None
    m=trimesh.Trimesh(vertices=v,faces=f,process=True);m.visual.face_colors=np.tile(np.r_[color,255].astype(np.uint8),(len(m.faces),1));return m

def build_component(pitch=1., rows=3, width=3.55, relief_depth=.13, taper=1., bend=0.):
    """Return named meshes. width in pitches; taper = top/bottom width; bend gives
    radial retreat (in pitches) at top, quadratic with height. Repeat interval=pitch.
    Relief facing -Y; apply radial placement/rotation when assembling a lata.
    """
    if rows<1 or pitch<=0 or width<=0 or taper<=0:raise ValueError('positive dimensions required')
    H=float(rows); clip=box(-1.775,0,1.775,H); h=half_motif(); full=motif(); motifs=[]; edges=[]; blocks=[]
    for j in range(-1,rows+1):
        motifs.append(translate(full,yoff=j))
        for s in [-1,1]:
            # Alternating half motifs in the intermediate and outer columns.
            for x,z in [(1.12,j),(.61,j+.5)]:
                hh=scale(h,s*.88,.90,origin=(0,0));motifs.append(translate(hh,xoff=s*x,yoff=z))
            # Small rectangular masonry links in the recessed spaces.
            for x,z in [(.75,j+.61),(1.24,j+.12)]:
                for k in range(3):blocks.append(box(s*x-.12,z+k*.064,s*x+.12,z+k*.064+.052))
        for s in [-1,1]:
            # alternating foliage in the bounding fillets
            for q in range(4):
                z=j+q*.25
                leaf=ribbon([[(0,z),(.11,z+.06),(.12,z+.15),(.01,z+.20)]],[.055,.047]);edges.append(translate(scale(leaf,s,1,origin=(0,0)),xoff=s*1.56))
    backing=trimesh.creation.box(extents=[3.55,.17,H]);backing.apply_translation([0,.07,H/2]);backing.visual.face_colors=np.tile(np.r_[DARK,255],(len(backing.faces),1))
    # clip all features to exact repeat boundaries; attach to backing, no floating ornaments.
    ornament=unary_union(motifs).intersection(clip)
    side=unary_union(edges+[box(-1.775,0,-1.68,H),box(1.68,0,1.775,H),box(-1.54,0,-1.50,H),box(1.50,0,1.54,H)]).intersection(clip)
    brick=unary_union(blocks).intersection(clip).difference(ornament.buffer(.012)).difference(side.buffer(.01))
    result={'01_backing':backing,'02_masonry_links':carved_mesh(brick,.012,relief_depth*.42,.012,STONE),'03_interlocking_jala':carved_mesh(ornament,.012,relief_depth,.016,LIGHT),'04_edge_fillets':carved_mesh(side,.012,relief_depth*.72,.013,STONE)}
    for m in result.values():
        zz=m.vertices[:,2]/H; m.vertices[:,0]*=width/3.55*(1+(taper-1)*zz);m.vertices[:,1]+=bend*zz**2;m.apply_scale(pitch)
    return result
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
    d.text((38,32),'BIJAMANDAL / COMPONENT 02',font=font(24),fill=(64,49,35));d.text((38,65),title,font=font(20),fill=(90,72,55));d.text((38,1130),'Comparative relief study • 3 repeat intervals',font=font(19),fill=(90,72,55));im.save(OUT/file)


if __name__=='__main__':
    meshes=build_component(); scene=trimesh.Scene()
    for k,m in meshes.items():
        copy=m.copy();copy.apply_transform(trimesh.transformations.rotation_matrix(-np.pi/2,[1,0,0]));scene.add_geometry(copy,geom_name=k,node_name=k)
    scene.export(OUT/'gavaksha_v1.glb');m=trimesh.util.concatenate(list(meshes.values()));print('parts',len(meshes),'faces',len(m.faces),'bounds',m.bounds)
    render(m,-90,0,'gavaksha_v1_front.png','Gavaksa jala v1 · front elevation')
    render(m,-61,10,'gavaksha_v1_perspective.png','Gavaksa jala v1 · three-quarter view')
