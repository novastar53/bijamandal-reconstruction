"""Faceted half-plan study, comparative, not a measured carving. Requires v8.5 and v8.4 source dependencies."""
from pathlib import Path
import numpy as np, trimesh as tm
from shapely.geometry import Polygon
from PIL import Image,ImageDraw,ImageFont
import bijamandal_v8_4_first_bhumi as b
import bijamandal_v8_5_roof as v5
p=b.p; D=Path(__file__).parent
# Direct stepped exposed half-plan; flat faces and short bevelled returns.
STEP=np.array([[0,1],[.205,1],[.22,.67],[.32,.67],[.335,.88],[.51,.88],[.525,.50],[.64,.50],[.655,.64],[.78,.64],[.795,.30],[.90,.30],[.915,.14],[.975,.14],[1,0]])
X=np.unique(np.r_[v5.X,-STEP[:,0],STEP[:,0]])
def local(poly,z,i):
    return (poly-b.A[i]*p.scale(z))@np.stack([b.T[i],b.N[i]],axis=1)
def ramp(t,a,c):
    u=np.clip((t-a)/(c-a),0,1);return u*u*(3-2*u)
def ring(z,i):
    old=local(b.ring(z,i),z,i);prev=local(v5.ring(z,i),z,i);w=old[len(b.xs)-1,0];x=X*w
    cap=np.interp(x,old[:len(b.xs),0],old[:len(b.xs),1]);v=np.interp(x,prev[:len(v5.X),0],prev[:len(v5.X),1]);t=(z-b.S)/(b.E-b.S)
    d=b.F(np.clip(z,b.zz[0],b.zz[-1]))[1]*b.DEPTH;a=np.abs(X);f=np.interp(a,STEP[:,0],STEP[:,1])*d
    for k in range(len(STEP)-1):
        lo,hi=STEP[k:k+2,0];fa,fb=STEP[k:k+2,1]
        if fa==fb:
            avail=np.interp(np.linspace(lo,hi,25)*w,old[:len(b.xs),0],old[:len(b.xs),1]).min()
            f[(a>=lo)&(a<=hi)]=min(fa*d,avail)
    f=np.minimum(f,cap)
    bands=np.interp(t,[.11,.145,.155,.170,.180,.30,.315,.325,.335,.48,.493,.503,.513,.63,.642,.652,.662,.77,.79],[1,1,.85,.85,1,1,.89,.89,1,1,.90,.90,1,1,.91,.91,1,1,1])
    f*=bands;blend=ramp(t,.095,.145)*(1-ramp(t,.765,.825));front=(1-blend)*v+blend*f
    q=np.vstack([np.c_[x,front],old[len(b.xs):]])
    return b.A[i]*p.scale(z)+q[:,0,None]*b.T[i]+q[:,1,None]*b.N[i]
def main():
    z=np.unique(np.r_[np.linspace(b.W,b.E,280),b.zz,b.S+(b.E-b.S)*np.linspace(0,1,161)])
    z=z[(z>=b.W)&(z<=b.E)];z=z[np.r_[True,np.diff(z)>1e-6]];z[-1]=b.E
    records=[]
    for h in z:
        c=Polygon(b.core(h)); polys=[Polygon(ring(h,i)) for i in range(7)]
        assert c.is_valid and all(q.is_valid for q in polys)
        ex=[q.difference(c) for q in polys]; gap=min(ex[i].distance(ex[j]) for i in range(7) for j in range(i+1,7)); overlap=max(ex[i].intersection(ex[j]).area for i in range(7) for j in range(i+1,7)); attach=min(q.intersection(c).area for q in polys)
        exceed=max(q.difference(Polygon(b.ring(h,i))).area for i,q in enumerate(polys))
        records.append([h,gap,overlap,attach,exceed])
    rows=np.array(records); print('rows',len(rows),'min gap',rows[:,1].min(),'max overlap',rows[:,2].max(),'min attachment',rows[:,3].min(),'max outside original',rows[:,4].max(),flush=True)
    np.savetxt(D/'bijamandal_v8_6_checks.csv',rows,delimiter=',',header='z_m,min_exposed_gap_m,max_exposed_overlap_m2,min_core_attachment_m2,max_area_outside_v84_m2',comments='')
    assert rows[:,1].min()>0 and rows[:,2].max()<1e-8 and rows[:,3].min()>0 and rows[:,4].max()<1e-7
    meshes=[p.loft([b.core(h) for h in z],z)]+[p.loft([ring(h,i) for h in z],z) for i in range(7)]
    scene=tm.Scene()
    for i,m in enumerate(meshes):
        assert m.is_watertight and m.is_winding_consistent
        p.old.color(m,(171,135,104) if i==0 else (195,157,116));scene.add_geometry(m,geom_name='backing' if i==0 else f'R{i-1}',transform=p.old.DOWN)
    scene.export(D/'bijamandal_v8_6_first_bhumi.glb'); single=tm.Scene();single.add_geometry(meshes[3],geom_name='principal_ratha',transform=p.old.DOWN);single.export(D/'bijamandal_v8_6_principal.glb')
    print('mesh count',len(meshes),'triangles',sum(len(m.faces) for m in meshes),flush=True)
    reloaded=tm.load(D/'bijamandal_v8_6_first_bhumi.glb',force='scene');print('reload',len(reloaded.geometry),reloaded.bounds,flush=True)
    old=p.loft([v5.ring(h,2) for h in z],z);p.old.color(old,(195,157,116))
    def render(parts,suffix,az,el,lo,res,title):
        file=f'bijamandal_v8_6_{suffix}.png';p.render(parts,file,az,el,zlo=lo,zhi=b.E,res=res,title=title)
        im=Image.open(D/file);dr=ImageDraw.Draw(im);font=lambda n:ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',n)
        dr.rectangle((15,12,im.width-15,100),fill=(244,240,232));dr.text((30,22),'BIJAMANDAL / V8.6',font=font(29),fill='#59442f');dr.text((30,61),title,font=font(20),fill='#59442f');dr.rectangle((15,im.height-54,im.width-15,im.height-12),fill=(244,240,232));dr.text((30,im.height-40),'Comparative relief study | not a measured carving',font=font(16),fill='#59442f');im.save(D/file)
    render([old],'before',-78,0,b.S-.8,(700,1000),'V8.5 | grooved roof')
    render([meshes[3]],'principal',-78,0,b.S-.8,(700,1000),'V8.6 | faceted roof')
    render(meshes,'quadrant',-58,9,b.C-.5,(1400,1050),'First bhumi | seven aligned roof forms')
    a=Image.open(D/'bijamandal_v8_6_before.png');c=Image.open(D/'bijamandal_v8_6_principal.png');out=Image.new('RGB',(a.width+c.width,a.height));out.paste(a,(0,0));out.paste(c,(a.width,0));out.save(D/'bijamandal_v8_6_comparison.png')
if __name__=='__main__':main()
