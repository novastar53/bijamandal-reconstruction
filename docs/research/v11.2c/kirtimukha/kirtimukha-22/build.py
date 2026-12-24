"""Isolated mask study. Coordinates follow the raster of Hardy fig. 24g."""
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.spatial import cKDTree
from scipy.ndimage import shift
import trimesh

out = Path(__file__).resolve().parent
step = 0.4
y, x = np.mgrid[28:120:step, 130:318:step]
field = np.column_stack([x.ravel(), y.ravel()])
z = np.zeros_like(x)
axis = 224

def mound(cx, cy, w, h, height):
    r = ((x-cx)/w)**2 + ((y-cy)/h)**2
    return height * np.maximum(1-r, 0)**1.65

def stroke(start, segments, radius, height, side):
    pts = []
    a = np.array(start)
    t = np.linspace(0, 1, 100)[:, None]
    for b, c, end in segments:
        pts.extend((1-t)**3*a + 3*(1-t)**2*t*np.array(b) +
                   3*(1-t)*t**2*np.array(c) + t**3*np.array(end))
        a = np.array(end)
    p = np.array(pts)
    if side == 1:
        p[:, 0] = 2*axis-p[:, 0]
    d = cKDTree(p).query(field)[0].reshape(x.shape)
    return height*np.maximum(1-(d/radius)**2, 0)**1.4

# A common facial mass runs from the forehead through the lip corners.
z += mound(224, 70, 46, 44, 8) + mound(224, 89, 31, 28, 5.0)
for s in (-1, 1):
    flip = lambda px: px if s == -1 else 2*axis-px
    eye_radius = ((x-flip(208))/10.3)**2 + ((y-64)/9.1)**2
    z += 12.8*np.maximum(1-eye_radius, 0)**0.70
    z += mound(flip(208), 64, 7.6, 7.3, 2.3)
    z += mound(flip(197), 83, 24, 19, 6.6)
    z += mound(flip(207), 93, 15, 12, 6.0)
    z += mound(flip(201), 118, 4, 6, 2.3)
    z += mound(flip(190), 120, 4, 5, 2.0)
    def line(start, curves, r, h):
        return stroke(start, curves, r, h, s)
    # A short hooked horn with a thick root and an open underside.
    z += mound(flip(203),48,14,17,6.8)
    z += line((204,51), [((203,37),(180,33),(178,43))],7.1,8.5)
    z += line((201,49), [((197,38),(181,37),(179,42))],3.2,2.4)
    z += mound(flip(182),53,9,10,3)
    for row in range(3):
        base = 46 + 4.6*row
        z += line((223,base+4), [((214,base+2),(210,base-4),(198,base+1))],3.1,4.1)
    z += line((219,63), [((216,55),(204,54),(198,61))],2.0,2.6)
    # A single continuous ribbon runs from the muzzle around the open eye of the curl.
    loop = [((207,102),(204,114),(194,115)), ((181,117),(174,110),(175,98)),
            ((176,84),(185,76),(195,79)), ((205,80),(211,88),(207,95)),
            ((204,100),(198,99),(196,96))]
    z += line((208,94),loop,6.9,5.9)
    z += line((208,94),loop,2.5,1.0)
    z += mound(flip(217.5), 91.5, 7.4, 6.2, 4.6)
    z -= mound(flip(217), 93, 3, 2.4, 4.2)
z += mound(224,76,11,17,10.7) + mound(224,64,9,9,8.3)
for level in (36,42,49,56):
    z += mound(224,level,10,5.8,5.7)
# Sweep a fleshy arch from the central muzzle across each upper loop.
# Its outer lip rolls forward and down over the recessed ribbon root.
distance = np.abs(x-axis)
edge = 97 - 17.2*np.exp(-(np.abs(distance-39)/17.6)**2.82) + 1.5*np.clip((distance-46)/11,0,1)
width = np.clip((58-distance)/10,0,1)
def smooth(t):
    t = np.clip(t,0,1)
    return t*t*(3-2*t)
width = smooth(width)
upper = smooth((y-75)/9)
inside = smooth((edge+1-y)/2.6)
# Broaden the descending flank on each side of the protected central lip.
roll = smooth((distance-14)/7)*upper
section = (y-edge+2.0)/5.8
rounded = .5 - .5*np.sin(.5*np.pi*np.clip(section,-1,1))
inside += roll*(rounded-inside)
mask = width*upper*inside
cheek = 12 + 5*np.exp(-((distance-21)/16)**2) + 1.4*np.exp(-((edge-y-3)/4)**2) - 2.4*np.exp(-((distance-4)/9)**2)
# A continuous envelope hides the returning tip where stone covers it.
delta = cheek-z
z += mask*(np.maximum(delta,0) + np.maximum(3.5-np.abs(delta),0)**2/14)
# A single dorsum broadens from the root into the tip. The nasal wings
# sit lower than the tip, with oblique openings on their undersides.
along = smooth((y-64)/25)
bridge_width = 5.1+3.4*along
bridge = (6.2+6.2*along)*np.exp(-(distance/bridge_width)**2)
tip = mound(224,87.3,9.4,8.2,7.9)
wing = mound(234.1,89,6.8,6.6,8.6)+mound(213.9,89,6.8,6.6,8.6)
nose = 10.7+3.2*along+bridge+tip+wing
nostril = ((distance-8.9)/3.65)**2+((y-92+.34*(distance-8.9))/1.95)**2
nose -= 7.4*np.maximum(1-nostril,0)**1.25
nose -= 3.2*smooth((y-90)/5)
extent = 5.1+5*smooth((y-66)/14)+7*smooth((y-78)/9)
weight = smooth((y-61)/8)*smooth((extent-distance)/4.2)*smooth((97-y)/3.5)
z += weight*(nose-z)

# The upper lip covers the middle of the ribbon. Retain the nose
# and recede the stone directly between the teeth.
lip_center = 100.6 + 11.5*smooth((distance-8)/22)
lip = (1-smooth((distance-24)/8))*(1-smooth((np.abs(y-lip_center)-3.8)/3.3))
z += lip*(1.4-z)
mouth = smooth((y-97)/2)*(1-smooth((distance-13-7*smooth((y-99)/6))/6))
z *= 1-mouth
z = np.maximum(z,0)
overlap = 4.2*width*upper*smooth((distance-7)/9)*np.exp(-((y-edge+1.7)/2.1)**2)
# Move the crest of the forward fold onto the descending flank, so its
# visible silhouette turns under after a broad change in surface normal.
rounded_fold = 5.6*width*upper*np.exp(-((y-edge-.3)/4.2)**2)
overlap += roll*(rounded_fold-overlap)
surface_y = y+overlap
# Slide the ribbon beneath the stationary cheek. The deformation begins
# behind the folded lip and dies out before the loop reaches its lower arc.
across = smooth((distance-14)/7)*smooth((41-distance)/9)
below = y-edge
lift = 3.2*across*smooth((below-4.4)/7)*smooth((26-below)/11)
surface_y -= lift
# The two scrolls are mirrored in the plane of the mask. Each is one
# variable-width ribbon from the cheek through the coil to the leaf fan.
from scipy.interpolate import CubicSpline, PchipInterpolator
folded = np.column_stack((224-distance.ravel(),y.ravel()))
def shoot(nodes, height, fluted=True):
    nodes = np.asarray(nodes)
    lengths = np.r_[0,np.cumsum(np.linalg.norm(np.diff(nodes[:,:2],axis=0),axis=1))]
    curve = CubicSpline(lengths,nodes)
    positions = np.linspace(0,lengths[-1],int(lengths[-1]*14))
    samples = curve(positions)
    samples[:,2] = PchipInterpolator(lengths,nodes[:,2])(positions)
    width = max(nodes[:,2])*1.25
    lo = samples[:,:2].min(axis=0)-width
    hi = samples[:,:2].max(axis=0)+width
    region = np.all((folded>=lo)&(folded<=hi),axis=1)
    d,i = cKDTree(samples[:,:2]).query(folded[region])
    r = np.maximum(samples[i,2],.01)
    u = d/r
    body = np.maximum(1-u*u,0)**.8
    if fluted:
        body *= 1-.48*np.exp(-((u-.66)/.105)**2)
    result = np.zeros_like(z)
    result.ravel()[region] = height*body*np.minimum(1,r/1.9)
    return result

# Follow the rising inside turn through a widening, lobed terminal.
# Coordinates run from the cheek out to the left terminal, then mirror.
ribbon = shoot([(206,77,4),(193,88,5),(185,102,5.9),(173,109,6.1),
                (161,110,6.4),(148,105,6.9),(139,94,7.7),(137,82,8.6),
                (139,71,10),(143,62,12.1),(150,54,15)],9)
# The deep layer follows the flare. Smaller leaves peel away from the
# ribs at staggered heights, exposing the folds of the layer below.
def frond(nodes, height, vein=.2):
    face = shoot(nodes,height,False)
    midrib = shoot([(px,py,r*.23) for px,py,r in nodes],height*vein,False)
    relief = (face-midrib)*smooth((nodes[0][1]-y)/9)
    ribbon[:] = np.maximum(ribbon,relief)+.57*np.minimum(ribbon,relief)

# A long folded blade leads into a rolled central leaf. Its shorter
# lower neighbours separate at different angles from the inside rib.
frond([(132,86,.1),(134,64,3.1),(139,53,5.8),(146,43,6.1),
       (155,38,3.6),(164,36,.08)],9,.32)
frond([(136,84,.1),(140,64,3.5),(149,54,5.7),(159,49,5),
       (167,54,3.9),(164,61,3),(159,59,2.1),(161,56,.1)],10,.23)
frond([(142,88,.1),(146,72,3.8),(151,65,5.2),(157,64,4),
       (164,68,.08)],8,.35)
frond([(143,94,.1),(147,85,3.1),(150,77,4.1),(156,73,2.4),
       (158,77,1.6),(156,79,.08)],6.9)
for spur in [
    [(132,64,.1),(134,51,2.8),(139,41,3.5),(147,35,.08)],
    [(139,58,.1),(146,47,3),(153,44,2.6),(161,44,.1)],
    [(146,59,.1),(152,53,2.1),(158,53,.08)],
    [(145,77,.1),(151,70,2.3),(159,70,.08)],
    [(143,88,.1),(144,77,1.9),(141,71,.08)]]:
    frond(spur,5.8,.18)
opening = smooth((distance-22)/4)
under_cheek = smooth((below-3.8)/3.6)
under_cheek = np.maximum(under_cheek,smooth((y-107)/3))
opening += (1-opening)*smooth((y-113)/3)
# A domed cheek continues over each opening. The curved lower
# boundary rolls back into the recess above the passing ribbon.
radius2 = ((distance-37.5)/23.5)**2 + ((y-82)/22)**2
dome = 21*np.maximum(1-radius2,0)**.84
eye_guard = smooth((np.hypot(distance-16,y-64)-12)/5)
flank = smooth((distance-18)/9)*smooth((y-56)/5)*eye_guard
rim = smooth((edge+5-y)/7)
z += flank*(dome*rim-z)
under_cheek = np.maximum(under_cheek, smooth((distance-59)/5)*smooth((y-89)/9))
blend = opening*under_cheek
blend = np.maximum(blend,smooth((distance-60)/4)*smooth((y-68)/9))
# Cut into the backing beside the band, leaving the ridge intact.
pocket = smooth((distance-18)/7)*smooth((55-distance)/8)
pocket *= smooth((below-2)/5)*smooth((y-81)/8)*smooth((109-y)/10)
floor = -1.8*pocket*(1-smooth(ribbon/5))
z += blend*(ribbon+floor-z)
z += smooth((distance-52)/5)*np.maximum(ribbon-z,0)
# The cheek ends in a descending lobe above the ribbon trough.
for side in (-1,1):
    lobe = stroke((174,77), [((163,82),(170,94),(162,100))],6.7,10,side)
    z += np.maximum(lobe-z,0)+smooth(lobe/3)*np.maximum(4-np.abs(lobe-z),0)**2/16
# The tongue emerges below the lip and projects forward to a rounded tip.
progress = smooth((y-98)/15)
half_width = 8.6 - 1.8*progress
tip_line = 114.8
tip = np.maximum((y-107)/(tip_line-107),0)
section = np.maximum(1-(distance/half_width)**2-tip**2,0)
tongue = (6.8 + 6.2*progress)*section**.55
tongue *= 1-.11*np.exp(-(distance/1.45)**2)*smooth((112-y)/5)
z += smooth((y-97)/2.4)*np.maximum(tongue-z,0)
# Use the projected height after the ribbon deformation so the two
# canines end on the tongue baseline even where the cheek rolls under.
# Align the sampling rows across the tips without moving the ribbon.
tip_region = smooth((distance-14)/4)*smooth((28-distance)/3)*smooth((y-108)/5)*(1-smooth((y-115)/3))
surface_y += tip_region*(y-surface_y)
t = np.clip((surface_y-96)/(tip_line-96),0,1)
centerline = 15.6 + 6.4*t
radius = 7.6*(1-t)**.34 + .15
section = np.maximum(1-((distance-centerline)/radius)**2,0)**.67
crown = smooth((surface_y-94)/4)*np.sqrt(np.maximum(1-t**9,0))
backing = z.copy()
z += crown*section*np.maximum(15-4*t-z,0)
# Indexed top, bottom and rim, with one trial unit equal to one mm.
rows, cols = x.shape
ids = np.arange(x.size).reshape(x.shape)
a,b,c,d = [v.ravel() for v in (ids[:-1,:-1],ids[:-1,1:],ids[1:,:-1],ids[1:,1:])]
top = np.vstack((np.stack((a,c,b),1),np.stack((b,c,d),1)))
rim = np.r_[ids[0,::-1],ids[1:,0],ids[-1,1:],ids[-2:0:-1,-1]]
verts = np.column_stack((x.ravel()-axis,76-surface_y.ravel(),z.ravel()))
flat = verts[rim].copy()
flat[:,2] = -3
i = np.arange(len(rim)) + len(verts)
j = np.roll(i,-1)
r = np.roll(rim,-1)
center = len(verts)+len(flat)
faces = np.vstack((top,np.stack((r,rim,i),1),np.stack((r,i,j),1),
                   np.stack((j,i,np.full(len(i),center)),1)))
mesh = trimesh.Trimesh(np.vstack((verts,flat,[[0,0,-3]]))/1000,faces,process=False)
model = out/'mask.glb'
mesh.export(model)
check = trimesh.load(model,force='mesh')
assert check.is_volume and check.is_winding_consistent and check.body_count == 1 and (check.area_faces>0).all()

# Project the folded lip from the front. Within each column retain the
# nearest surface wherever a ray crosses both the lip and the loop below.
visible = np.zeros_like(z)
for col in range(cols):
    for row in range(rows-1):
        start, end = surface_y[row:row+2,col]
        if start == end:
            continue
        lower, upper_y = sorted((start,end))
        lo,hi = np.searchsorted(y[:,col],(lower,upper_y))
        indices = np.arange(lo,hi)
        proportion = (y[indices,col]-start)/(end-start)
        heights = z[row,col]+proportion*(z[row+1,col]-z[row,col])
        visible[indices,col] = np.maximum(visible[indices,col],heights)
visible[-1] = z[-1]
z = visible

def render(elev):
    ay, ax = np.gradient(z,step)
    angle = np.radians(elev)
    lx,ly = -.86,-.51
    dot = (-ax*lx*np.cos(angle)-ay*ly*np.cos(angle)+np.sin(angle))/np.sqrt(1+ax**2+ay**2)
    shade = np.zeros_like(z)
    for k in np.arange(step,z.max()/np.tan(angle),step):
        prev = shift(z,(-ly*k/step,-lx*k/step),order=1,mode='nearest')
        shade = np.maximum(shade,prev-z-k*np.tan(angle))
    sky = 1/np.sqrt(1+.25*(ax**2+ay**2))
    intensity = .36+.20*sky+.44*np.maximum(dot,0)*np.exp(-shade*.65)
    # Estimate diffuse sky visibility from the surrounding relief.
    horizon = np.zeros_like(z)
    for azimuth in np.arange(12)*np.pi/6:
        slope = np.zeros_like(z)
        for reach in (2,5,10,16):
            neighbor = shift(z,(np.sin(azimuth)*reach/step,np.cos(azimuth)*reach/step),order=1,mode='nearest')
            slope = np.maximum(slope,(neighbor-z)/reach)
        horizon += slope**2/(1+slope**2)/12
    intensity *= 1-.66*horizon
    return Image.fromarray(np.uint8(intensity[:,:,None]*[224,202,170]))
# Keep the complete photographed band at native resolution. The model
# spans a wider field, so centre the photo at the same eye spacing.
source = Image.open(out.parent/'kirtimukha-13'/'reference.png').convert('RGB')
reference = source.crop((0,213,640,526))
front, rake = [render(angle).resize((640,313),Image.Resampling.LANCZOS) for angle in (73,18)]
def compare(images, filename):
    width,height = images[1].size
    plate = Image.new("RGB",(3*width+64,height+70),"#f4f1eb")
    draw = ImageDraw.Draw(plate)
    font = ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial.ttf',23)
    for column,(image,label) in enumerate(zip(images,['Reference photograph','Frontal light','Raking light'])):
        left = 16+column*(width+16)
        top = 0
        draw.text((left,top+12),label,font=font,fill='#302e28')
        plate.paste(image,(left+(width-image.width)//2,top+54))
    plate.save(out/filename)
compare([reference,front,rake],'full.png')
assert np.isfinite(check.vertices).all() and len(np.unique(np.sort(check.faces,axis=1),axis=0)) == len(check.faces)
previous = trimesh.load(out.parent/'kirtimukha-21'/'mask.glb',force='mesh',process=False)
horizontal, vertical, depth = check.vertices.T*1000
fang_zone = (np.abs(horizontal)>7.8) & (np.abs(horizontal)<28) & (vertical<-17)
assert np.array_equal(previous.faces,check.faces)
assert np.array_equal(previous.vertices[~fang_zone],check.vertices[~fang_zone])
relief = depth[:x.size] - backing.ravel()
relief[abs(horizontal[:x.size]) < 2] = depth[:x.size][abs(horizontal[:x.size]) < 2]
tips = [vertical[:x.size][(np.abs(horizontal[:x.size]-c)<1.3) & (relief>.01)].min() for c in (-22,0,22)]
print(tips)
assert np.ptp(tips)<.001
