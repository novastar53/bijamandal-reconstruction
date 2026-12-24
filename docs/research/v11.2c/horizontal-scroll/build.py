"""Conjectural horizontal adaptation of the Un rim study. Dimensions in trial mm."""
from pathlib import Path
import json
import numpy as np
from scipy.interpolate import CubicSpline
from scipy.spatial import cKDTree
from scipy.ndimage import shift
from PIL import Image, ImageDraw, ImageFont
import trimesh

out = Path(__file__).parent
# Sample one complete rising and falling pair. Tile without duplicating
# the shared column, then close the trial slab only at its two ends.
pitch = 125
scale = .5
u,w = np.meshgrid(np.arange(500)/250,np.linspace(-1,1,221))
field = np.column_stack((u.ravel(),w.ravel()*.44))

def vein(points, height, flute=0):
    nodes = np.array(points)
    curve = CubicSpline(np.arange(len(nodes)),nodes)
    samples = curve(np.linspace(0,len(nodes)-1,700))
    samples[:,1] *= .44
    active = (field[:,0] >= samples[:,0].min()-.12) & (field[:,0] <= samples[:,0].max()+.12)
    dist,index = cKDTree(samples[:,:2]).query(field[active])
    radius = np.maximum(.002,samples[index,2])
    q = dist/radius
    profile = np.maximum(0,1-q*q)**.92
    profile *= (1-flute*np.exp(-(q/.19)**2))*np.minimum(1,radius/.045)
    result = np.zeros_like(u)
    result.ravel()[active] = height*profile
    return result

# Tangent joins at each crossing. Branches roll back into the open cells.
path = np.linspace(-.3,2.3,2601)
d = cKDTree(np.column_stack((path,.295*np.sin(np.pi*path)))).query(field)[0]
z = 5.2*np.maximum(0,1-(d.reshape(u.shape)/.059)**2)**.85
for cell in range(-1,3):
    def branch(points,h,f=0):
        nodes = [(cell+a,(-1)**cell*b,r) for a,b,r in points]
        height = vein(nodes,h,f)
        overlap = np.minimum(z,height)
        z[:] = np.maximum(z,height)+.20*overlap
    branch([(.81,.37,.052),(.86,-.12,.066),(.64,-.59,.065),(.32,-.53,.055),
            (.23,-.13,.055),(.31,.23,.054),(.50,.25,.045),(.57,.04,.038),(.49,-.05,.006)],5.4)
    branch([(.86,-.15,.044),(.69,-.04,.059),(.61,.18,.078),(.52,.37,.008)],4.3,.26)
    branch([(.31,-.52,.04),(.39,-.23,.07),(.55,-.26,.067),(.62,-.43,.006)],4.7,.25)
    branch([(.10,.21,.04),(.14,.53,.055),(.26,.69,.061),(.36,.77,.006)],3.9,.2)
    branch([(.61,-.55,.04),(.76,-.63,.055),(.9,-.54,.062),(.97,-.28,.005)],3.5)
z += 3.5*np.maximum(0,1-((abs(w)-.92)/.075)**2)**.85
z = np.column_stack([z,z,z,z[:,0]])
rows,cols = z.shape
x,y = np.meshgrid(np.arange(cols),np.arange(rows))
assert np.array_equal(z[:,:-500],z[:,500:])
ids = np.arange(x.size).reshape(x.shape)
a,b,c,d = [v.ravel() for v in (ids[:-1,:-1],ids[:-1,1:],ids[1:,:-1],ids[1:,1:])]
top = np.vstack((np.stack((a,c,b),1),np.stack((b,c,d),1)))
rim = np.r_[ids[0,::-1],ids[1:,0],ids[-1,1:],ids[-2:0:-1,-1]]
verts = np.column_stack(((x.ravel()-750)*scale,(110-y.ravel())*scale,z.ravel()))
back = verts.copy()
back[:,2] = -4
r = np.roll(rim,-1)
faces = np.vstack((top,top[:,::-1]+x.size,np.stack((r,rim,rim+x.size),1),
                   np.stack((r,rim+x.size,r+x.size),1)))
mesh = trimesh.Trimesh(np.vstack((verts,back))/1000,faces,process=False)
assert (mesh.face_normals[:len(top),2]>0).all()
mesh.export(out/'creeper.glb')
check = trimesh.load(out/'creeper.glb',force='mesh',process=False)
assert check.is_volume and check.body_count==1 and check.is_winding_consistent
assert (check.area_faces>0).all()
audit = dict(triangles=len(check.faces),bodies=int(check.body_count),closed=bool(check.is_watertight),
             winding=bool(check.is_winding_consistent),positive_volume=bool(check.volume>0),
             max_trial_relief_mm=float(z.max()),pitch_mm=pitch,repeat_mm=2*pitch,length_mm=6*pitch,height_mm=110)
surface = check.vertices[:x.size].reshape(rows,cols,3)
assert np.array_equal(surface[:,:-500,1:],surface[:,500:,1:])
audit['end_profile_delta_mm'] = float(np.abs(surface[:,0,1:]-surface[:,-1,1:]).max()*1000)
(out/'audit.json').write_text(json.dumps(audit,indent=2))
height = z
def render(elevation):
    dy,dx = np.gradient(height,scale)
    angle = np.radians(elevation)
    dot = ((.81*dx+.586*dy)*np.cos(angle)+np.sin(angle))/np.sqrt(1+dx*dx+dy*dy)
    shadow = np.zeros_like(height)
    for step in np.arange(1,12/scale/np.tan(angle),1.5):
        prior = shift(height,(step*.586,step*.81),order=1,cval=-4)
        shadow = np.maximum(shadow,prior-height-step*scale*np.tan(angle))
    intensity = .36+.18*np.sqrt(np.maximum(height,0)/7)+.51*np.maximum(dot,0)*np.exp(-shadow)
    rgb = np.uint8(intensity[:,:,None]*[225,200,163])

    return Image.fromarray(rgb)
plate = Image.new('RGB',(1549,625),'#f4f1eb')
draw = ImageDraw.Draw(plate)
font = ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial.ttf',24)
for row, angle in enumerate([73,18]):
    top = row*282
    draw.text((24,top+13),['Frontal light','Raking light'][row],font=font,fill='#312e27')
    plate.paste(render(angle),(24,top+51))
draw.text((24,575),'Horizontal creeper   ·   750 × 110 mm trial panel   ·   250 mm repeat   ·   Conjectural',font=font,fill='#312e27')
plate.save(out/'full.png')
print(audit)
