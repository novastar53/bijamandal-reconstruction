"""Geometric reconstruction. Coordinates in the template plane, y down."""
from pathlib import Path
import numpy as np, shapely as sh, trimesh,json
from scipy.interpolate import CubicSpline,PchipInterpolator
from shapely.geometry import Polygon,box,Point
from shapely.affinity import scale
out=Path(__file__).resolve().parent
axis=137.
def mirror(p):return scale(p,xfact=-1,yfact=1,origin=(axis,0))
def ribbon(points,width):
    points=np.array(points);t=np.r_[0,np.cumsum(np.linalg.norm(np.diff(points,axis=0),axis=1))]
    curve=CubicSpline(t,points,bc_type='natural')
    u=np.linspace(0,t[-1],max(90,int(t[-1]*1.6)))
    v=curve(u,1);normal=np.c_[-v[:,1],v[:,0]]/np.linalg.norm(v,axis=1)[:,None]
    delta=normal*PchipInterpolator(t,width)(u)[:,None]/2
    return Polygon(np.vstack([curve(u)+delta,(curve(u)-delta)[::-1]])).buffer(0)
def spiral(cx,cy,r0,r1,ang,sweep,width):
    t=np.linspace(0,1,180);r=r0*(r1/r0)**t
    theta=np.radians(ang+sweep*t)
    xy=np.c_[cx+r*np.cos(theta),cy+r*np.sin(theta)]
    return ribbon(xy,width*(1-t)**.75*np.minimum(1,t/.09)**.85+.13)
def leaf(points):
    a=np.array(points);a=np.vstack([a,a[0]])
    t=np.r_[0,np.cumsum(np.linalg.norm(np.diff(a,axis=0),axis=1))]
    return Polygon(CubicSpline(t,a,bc_type='periodic')(np.linspace(0,t[-1],240))).buffer(0)
parts=[]
def pair(g):parts.extend([g,mirror(g)])
# Independent sweeps through common shoulder, waist and sill landmarks.
pair(ribbon([(129,77),(115,96),(79,101),(57,115),(50,139),(63,166),(94,197),(110,230),(105,261),(80,282),(59,286)],[1,9,10,10,10,11,12,13,11,6,.4]))
pair(ribbon([(138,137),(120,138),(110,150),(109,174),(117,208),(121,240),(114,268),(94,286)],[2,8,10,10,10,9,7,.4]))
# Shoulder and inner volutes with monotonic radius and tapered terminal.
pair(spiral(77,124,26,3,183,300,7))
pair(spiral(130,158,21,3.2,179,310,9))
# Inward folded lobes feed a descending tongue between the volutes.
pair(ribbon([(127,155),(124,161),(126,167),(132,170),(136,176)],[.5,4,6,6,4]))
parts.append(leaf([(137,154),(133,161),(127,166),(130,173),(135,179),
                   (137,183),(140,178),(145,171),(146,166),(141,162)]))
pair(ribbon([(126,77),(112,85),(96,94),(77,93),(67,84),(72,79),(82,85)],[1,5,6,5,4,3,.4]))
pair(ribbon([(27,145),(17,156),(15,179),(25,201),(42,220),(48,233)],[.4,8,9,8,6,.5]))
pair(ribbon([(27,147),(34,158),(32,175),(42,192),(53,203),(59,218),(55,228)],[.4,5,6,7,7,4,.4]))
pair(ribbon([(16,204),(18,225),(14,249),(19,269),(34,283),(50,286)],[.4,7,8,8,6,.4]))
pair(spiral(56,247,42,4,288,374,10))
# Crest lobes, transverse tie, axial pendant and pointed basal bud.
pair(leaf([(133,10),(129,30),(129,52),(124,57),(117,50),(115,36),(110,41),(111,55),(104,53),(103,46),(99,51),(102,62),(115,66),(132,68),(135,51)]))
parts.append(ribbon([(104,65),(118,69),(137,71),(156,69),(170,65)],[1,6,6,6,1]))
pair(ribbon([(131,78),(128,90),(121,101),(116,110),(120,115),(127,111)],[1,5,6,5,4,.4]))
parts.append(leaf([(137,82),(132,105),(125,119),(129,127),(137,134),(145,127),(149,119),(142,105)]))
parts.append(leaf([(137,191),(128,204),(131,218),(137,232),(143,218),(146,204)]))
pair(ribbon([(136,217),(133,239),(128,259),(119,276),(109,286)],[.3,4,6,7,10]))
# Use the reviewed component as the immutable ornamental footprint.
# Restore only authored terminal material within the former sill rectangle.
control=trimesh.load(out.parent/'accepted-control/pipal-24f.glb',force='mesh')
def footprint(mesh):
    t=mesh.triangles*1000
    top=t[np.max(abs(t[:,:,2]),axis=1)<.0001]
    return sh.union_all(sh.polygons(top[:,:,:2]*[1,-1]))
def snap_terminal(points):
    pts=points.copy()
    mask=pts[:,1]>284.9
    pts[mask]=np.round(pts[mask]/.005)*.005
    return pts
orig=sh.set_precision(sh.transform(footprint(control),snap_terminal),.0001)
strip=box(12,285,262,288)
terminal=sh.set_precision(sh.union_all(parts),.005).intersection(strip)
land=orig.difference(strip).union(orig.intersection(terminal)).buffer(0)
slab=box(-7,-6,283,302);ground=slab.difference(land)
faces=[]
def horizontal(g,z,reverse=False):
 for t in sh.constrained_delaunay_triangles(g).geoms:
    pts=list(sh.orient_polygons(t).exterior.coords)[:3]
    faces.append([(x,-y,z) for x,y in (pts if reverse else reversed(pts))])
def walls(g,high,low):
 for poly in sh.get_parts(sh.orient_polygons(g)):
    for r in [poly.exterior,*poly.interiors]:
        for (x,y),(u,v) in zip(r.coords,list(r.coords)[1:]):
            a,b,c,d=(x,-y,high),(u,-v,high),(u,-v,low),(x,-y,low)
            faces.extend([[a,b,c],[a,c,d]])
horizontal(land,0);horizontal(ground,-5);horizontal(slab,-10,True)
walls(land,0,-5);walls(slab,-5,-10)
verts,inv=np.unique(np.array(faces).reshape(-1,3),axis=0,return_inverse=True)
m=trimesh.Trimesh(verts*.001,inv.reshape(-1,3),process=False)
file=out/'pipal-24f.glb';m.export(file)
m=trimesh.load(file,force='mesh')
assert m.is_volume and m.is_winding_consistent and m.body_count==1 and (m.area_faces>0).all()
seg=trimesh.intersections.mesh_plane(m,[0,0,1],[0,0,-.0025])*1000
cross=sorted(a[0]+(-160-a[1])*(b[0]-a[0])/(b[1]-a[1]) for a,b in seg if min(a[1],b[1])<=-160<max(a[1],b[1]))
before=footprint(control); after=footprint(m)
removed=before.difference(after);added=after.difference(before)
print(added.area,removed.difference(strip.buffer(.0001)).area)
assert added.area<.001 and removed.difference(strip.buffer(.0001)).area<.001
from shapely.geometry import LineString
row=after.intersection(LineString([(12,286),(262,286)]))
segments=[list(seg.bounds[::2]) for seg in sh.get_parts(row) if seg.length>.001]
assert len(segments)>1 and removed.area>0
(out/'audit.json').write_text(json.dumps(dict(section_AA=cross,triangles=len(m.faces),
    closed=m.is_watertight,bodies=m.body_count,removed_square_units=removed.area,
    added_square_units=added.area,terminal_intervals_at_286=segments),indent=2))
# Orthographic front projection of the reopened GLB. Near-frontal and low lights
# use the same material, normal-incidence camera and world-space shadow test.
from PIL import Image,ImageDraw,ImageFont
import cv2
s=4;h,w=308*s,290*s
depth=np.full((h,w),-5,np.float32)
for tri in m.triangles*1000:
 if np.max(abs(tri[:,2]))<.001:
    pixels=np.rint((tri[:,:2]*[1,-1]+[7,6])*s).astype('int32')
    cv2.fillConvexPoly(depth,pixels,0)
dist=cv2.distanceTransform((depth<0).astype('uint8'),cv2.DIST_L2,5)/s
plate=Image.new('RGB',(1240,730),'#f4f1ea')
draw=ImageDraw.Draw(plate)
font=ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial.ttf',24)
for i,(label,elev) in enumerate([('Frontal light',65),('Raking light',15)]):
 shadow=np.zeros_like(depth)
 for step in range(1,int(5*s/np.tan(np.radians(elev)))+1):
    dx,dy=round(.85*step),round(.52*step)
    upstream=np.roll(depth,(dy,dx),(0,1))
    shadow=np.maximum(shadow,upstream-depth-step*np.tan(np.radians(elev))/s)
 lit=np.exp(-cv2.GaussianBlur(shadow,(3,3),.6)*2.8)
 ao=np.where(depth==0,1,.83+.17*(1-np.exp(-dist/3)))
 rgb=np.clip(np.array([212,197,171])*(ao*(.51+.49*lit))[:,:,None],0,255).astype('uint8')
 im=Image.fromarray(rgb).resize((580,616),Image.Resampling.LANCZOS)
 plate.paste(im,(20+620*i,69));draw.text((20+620*i,22),label,fill='#36352e',font=font)
draw.text((20,691),'Hardy fig. 24f   /   Isolated pipal-leaf study',fill='#36352e',font=font)
plate.save(out/'matched-views.png')
