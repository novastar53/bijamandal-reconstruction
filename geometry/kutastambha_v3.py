"""Bijamandal component 01 v3: reference-inspired width hierarchy.
Requires kutastambha_v2.py, numpy, scipy, trimesh, pillow, numba, shapely.
All dimensions normalized to complete module height. Z-up internally, Y-up GLB.
Silhouette and widths are design approximations, not measured artifacts.
Embedment is a placement recommendation, not clipped geometry.
"""
from pathlib import Path
import numpy as np
from scipy.interpolate import PchipInterpolator
import trimesh
from PIL import Image, ImageDraw, ImageFont
import kutastambha_v2 as v2
OUT=Path(__file__).parent
VARIANTS={
 'A':dict(label='Principal',width=.49,embed=.33,shoulder=1.00),
 'B':dict(label='Intermediate',width=.38,embed=.43,shoulder=.97),
 'C':dict(label='Subsidiary',width=.29,embed=.55,shoulder=.94),
}
def build_variant(kind='A',height=1.,width=None,source=None):
    spec=VARIANTS[kind];width=spec['width']*height if width is None else width
    source=v2.build_component() if source is None else source
    # Warp every architectural and relief mesh together, preserving attachments.
    knots=[0,.12,.34,.45,.50,.535,.59,.67,.76,.84,.912,.926,.947,.977,1]
    factors=[.77,.77,.77,.78,.80,.91,1.07*spec['shoulder'],1.10*spec['shoulder'],1.04,.88,.70,.74,.72,.74,.75]
    warp=PchipInterpolator(knots,factors);parts={}
    for name,original in source.items():
        m=original.copy();v=m.vertices.copy();v[:,:2]*=warp(np.clip(v[:,2],0,1))[:,None];m.vertices=v;parts[name]=m
    span=np.ptp(np.concatenate([m.vertices for m in parts.values()])[:,:2],axis=0).max()
    for m in parts.values():m.apply_scale([width/span,width/span,height]);m.fix_normals()
    return parts

def export(parts,path):
    scene=trimesh.Scene();rot=trimesh.transformations.rotation_matrix(-np.pi/2,[1,0,0])
    for name,m in parts.items():
        c=m.copy();c.apply_transform(rot);scene.add_geometry(c,geom_name=name,node_name=name)
    scene.export(path)

def render_comparison(meshes,azimuth,elevation,path,subtitle):
    W,H=1500,1080;canvas=np.full((H,W,3),[239,234,224],dtype=np.uint8)
    az,el=np.radians([azimuth,elevation]);view=np.array([np.cos(el)*np.cos(az),np.cos(el)*np.sin(az),np.sin(el)]);right=np.array([-np.sin(az),np.cos(az),0]);up=np.cross(view,right)
    for k,mesh in enumerate(meshes):
        p=np.c_[mesh.vertices@right,mesh.vertices@up,mesh.vertices@view];pix=p[:,:2].copy();pix[:,0]=pix[:,0]*780+250+500*k;pix[:,1]=-pix[:,1]*780+940
        norm=mesh.face_normals;light=view*.62+np.array([-.15,.28,.85]);light/=np.linalg.norm(light);shade=.46+.54*np.clip(norm@light,0,1)
        col=np.clip(mesh.visual.face_colors[:,:3]*shade[:,None],0,255).astype(np.uint8)
        canvas=v2.raster(pix,p[:,2].copy(),mesh.faces,col,np.flatnonzero(norm@view>1e-8),canvas)
    im=Image.fromarray(canvas);d=ImageDraw.Draw(im);font=lambda n:ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',n)
    d.text((50,25),'BIJAMANDAL / KŪṬASTAMBHA V3',font=font(31),fill='#483726');d.text((50,70),subtitle,font=font(21),fill='#735d46')
    for i,(k,spec) in enumerate(VARIANTS.items()):
        x=250+500*i;d.text((x,973),f'{k}  /  {spec["label"]}',font=font(28),anchor='mt',fill='#483726');d.text((x,1010),f'Width / height = {spec["width"]:.2f}',font=font(20),anchor='mt',fill='#735d46')
    im.save(path)
if __name__=='__main__':
    base=v2.build_component();meshes=[]
    for kind in VARIANTS:
        parts=build_variant(kind,source=base);m=trimesh.util.concatenate(list(parts.values()));meshes.append(m)
        assert np.isfinite(m.vertices).all() and abs(m.extents[2]-1)<1e-5 and abs(max(m.extents[:2])-VARIANTS[kind]['width'])<1e-5
        print(kind,m.extents,len(m.faces),flush=True);export(parts,OUT/f'kutastambha_v3_{kind}.glb')
    render_comparison(meshes,0,0,OUT/'kutastambha_v3_front.png','Three variants at equal height - orthographic front')
    render_comparison(meshes,-55,10,OUT/'kutastambha_v3_perspective.png','Three variants at equal height - three-quarter view')
