"""V8.5 first-tier relief study. Requires v8.4 and its dependencies.
Carves within the v8.4 envelope. Decorative geometry is conjectural."""
from pathlib import Path
import numpy as np, trimesh as tm
from shapely.geometry import Polygon
from PIL import Image,ImageDraw,ImageFont
import bijamandal_v8_4_first_bhumi as b
p=b.p; D=Path(__file__).parent
X=np.unique(np.r_[np.linspace(-1,1,129),b.xs])
def ring(z,i):
    old=b.ring(z,i); center=b.A[i]*p.scale(z); local=(old-center)@np.stack([b.T[i],b.N[i]],axis=1)
    face=local[:len(b.xs)]; x=X*face[-1,0]; baseline=np.interp(x,face[:,0],face[:,1]); t=(z-b.S)/(b.E-b.S)
    a=np.abs(X)
    step=np.interp(a,[0,.22,.25,.31,.34,.53,.56,.62,.65,.82,.85,.94,1],[1,1,.75,.75,.95,.95,.72,.72,.94,.94,.73,.73,1])
    body=np.clip((t-.105)/.065,0,1)*np.clip((.80-t)/.08,0,1)
    bands=sum(.11*np.exp(-((t-v)/.009)**2) for v in [.17,.40,.64,.75])
    collars=sum(.19*np.exp(-((t-v)/.006)**2) for v in [.035,.071,.098,.812,.842,.95,.977])
    crown=np.clip((t-.852)/.025,0,1)*np.clip((.947-t)/.024,0,1)
    ribs=.22*crown*((1-np.cos(12*np.pi*X))/2)**3
    factor=np.clip(1-body*(1-step)-bands*body-collars-ribs,.48,1) if t>=0 else np.ones_like(X)
    if b.W<z<b.C:
        u=(z-b.W)/(b.C-b.W); mask=np.clip((u-.15)/.05,0,1)*np.clip((.80-u)/.05,0,1)
        factor*=1-.14*mask*sum(np.exp(-((X-v)/.035)**2) for v in [-.48,0,.48])
    q=np.vstack([np.c_[x,baseline*factor],local[len(b.xs):]])
    return center+q[:,0,None]*b.T[i]+q[:,1,None]*b.N[i]
def main():
    z=np.unique(np.r_[np.linspace(b.W,b.E,400),b.zz,b.S+(b.E-b.S)*np.linspace(0,1,241)])
    z=z[(z>=b.W)&(z<=b.E)];z=z[np.r_[True,np.diff(z)>1e-6]];z[-1]=b.E
    records=[]
    for h in z:
        c=Polygon(b.core(h)); polys=[Polygon(ring(h,i)) for i in range(7)]
        assert c.is_valid and all(q.is_valid for q in polys)
        ex=[q.difference(c) for q in polys]; gap=min(ex[i].distance(ex[j]) for i in range(7) for j in range(i+1,7)); overlap=max(ex[i].intersection(ex[j]).area for i in range(7) for j in range(i+1,7)); attach=min(q.intersection(c).area for q in polys)
        exceed=max(q.difference(Polygon(b.ring(h,i))).area for i,q in enumerate(polys))
        records.append([h,gap,overlap,attach,exceed])
    rows=np.array(records); print('rows',len(rows),'min gap',rows[:,1].min(),'max overlap',rows[:,2].max(),'min attachment',rows[:,3].min(),'max outside original',rows[:,4].max(),flush=True)
    np.savetxt(D/'bijamandal_v8_5_checks.csv',rows,delimiter=',',header='z_m,min_exposed_gap_m,max_exposed_overlap_m2,min_core_attachment_m2,max_area_outside_v84_m2',comments='')
    assert rows[:,1].min()>0 and rows[:,2].max()<1e-8 and rows[:,3].min()>0 and rows[:,4].max()<1e-7
    meshes=[p.loft([b.core(h) for h in z],z)]+[p.loft([ring(h,i) for h in z],z) for i in range(7)]
    scene=tm.Scene()
    for i,m in enumerate(meshes):
        assert m.is_watertight and m.is_winding_consistent
        p.old.color(m,(171,135,104) if i==0 else (195,157,116));scene.add_geometry(m,geom_name='backing' if i==0 else f'R{i-1}',transform=p.old.DOWN)
    scene.export(D/'bijamandal_v8_5_first_bhumi.glb'); single=tm.Scene();single.add_geometry(meshes[3],geom_name='principal_ratha',transform=p.old.DOWN);single.export(D/'bijamandal_v8_5_principal.glb')
    print('mesh count',len(meshes),'triangles',sum(len(m.faces) for m in meshes),flush=True)
    reloaded=tm.load(D/'bijamandal_v8_5_first_bhumi.glb',force='scene');print('reload',len(reloaded.geometry),reloaded.bounds,flush=True)
    old=p.loft([b.ring(h,2) for h in z],z);p.old.color(old,(195,157,116))
    def render(parts,suffix,az,el,lo,res,title):
        file=f'bijamandal_v8_5_{suffix}.png';p.render(parts,file,az,el,zlo=lo,zhi=b.E,res=res,title=title)
        im=Image.open(D/file);dr=ImageDraw.Draw(im);font=lambda n:ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',n)
        dr.rectangle((15,12,im.width-15,100),fill=(244,240,232));dr.text((30,22),'BIJAMANDAL / V8.5',font=font(29),fill='#59442f');dr.text((30,61),title,font=font(20),fill='#59442f');dr.rectangle((15,im.height-54,im.width-15,im.height-12),fill=(244,240,232));dr.text((30,im.height-40),'Comparative relief study | not a measured carving',font=font(16),fill='#59442f');im.save(D/file)
    render([old],'before',-78,0,b.S-.8,(700,1000),'V8.4 | principal roof')
    render([meshes[3]],'principal',-78,0,b.S-.8,(700,1000),'V8.5 | principal roof')
    render(meshes,'quadrant',-58,9,b.C-.5,(1400,1050),'First bhumi | seven aligned roof forms')
    a=Image.open(D/'bijamandal_v8_5_before.png');c=Image.open(D/'bijamandal_v8_5_principal.png');out=Image.new('RGB',(a.width+c.width,a.height));out.paste(a,(0,0));out.paste(c,(a.width,0));out.save(D/'bijamandal_v8_5_comparison.png')
if __name__=='__main__':main()
