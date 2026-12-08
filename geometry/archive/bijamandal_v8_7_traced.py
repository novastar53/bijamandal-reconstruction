"""Comparative frontal trace from Hardy p73 fig 2.74. Depth inferred; requires v8.6 and its dependencies."""
from pathlib import Path
import numpy as np, trimesh as tm
from scipy.interpolate import PchipInterpolator
from shapely.geometry import Polygon
from PIL import Image,ImageDraw,ImageFont
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import bijamandal_v8_6_faceted as v6
b=v6.b;p=b.p;D=Path(__file__).parent
# Coordinates in 6x enlarged crop (535,1010,640,1180).
TRACE=np.array([[920,110,420],[907,93,428],[890,72,444],[872,56,452],[854,70,443],[835,91,438],[817,125,435],[805,111,443],[790,86,455],[765,77,462],[735,73,471],[705,71,470],[675,73,464],[645,77,458],[615,82,449],[585,88,437],[555,100,421],[525,113,405],[495,127,391],[465,140,381],[450,136,382],[438,128,381],[420,128,381],[405,136,379],[392,146,374]],float)
T=(TRACE[0,0]-TRACE[:,0])/(TRACE[0,0]-TRACE[-1,0]); W=(TRACE[:,2]-TRACE[:,1])/400
F=PchipInterpolator(T,W); X=v6.X

def ring(z,i,depth=1):
    old=v6.ring(z,i); q=v6.local(old,z,i);t=(z-b.S)/(b.E-b.S)
    if t<0:return old
    t=np.clip(t,0,1);ow=q[len(X)-1,0];w=b.WIDTH[i]*p.scale(z)/p.scale(b.S)*F(t)/2
    blend=v6.ramp(t,0,.065);w=(1-blend)*ow+blend*w
    f=q[:len(X),1].copy();a=np.abs(X)
    if t>.80:
        mix=v6.ramp(t,.80,.90);d=b.F(z)[1];collar=d*np.maximum(0,1-a*a)**.45*(1-.09*(1-np.cos(a*12*np.pi))/2);f=(1-mix)*f+mix*collar
    f*=1-(1-depth)*blend
    q[:len(X),0]=X*w;q[:len(X),1]=f
    return b.A[i]*p.scale(z)+q[:,0,None]*b.T[i]+q[:,1,None]*b.N[i]

def check(zs,depth):
    rows=[]
    for z in zs:
        c=Polygon(b.core(z));ps=[Polygon(ring(z,i,depth)) for i in range(7)]
        assert c.is_valid and all(q.is_valid for q in ps)
        ex=[q.difference(c) for q in ps];gap=min(ex[i].distance(ex[j]) for i in range(7) for j in range(i+1,7));ov=max(ex[i].intersection(ex[j]).area for i in range(7) for j in range(i+1,7));at=min(q.intersection(c).area for q in ps)
        rows.append([z,gap,ov,at])
    return np.array(rows)

def main():
    im=Image.open(D/'image(6).webp').crop((535,1010,640,1180)).resize((630,1020));fig,ax=plt.subplots(1,2,figsize=(10,8),layout='constrained');ax[0].imshow(im);ax[0].plot(TRACE[:,1],TRACE[:,0],'-o',c='#b32929',ms=2,lw=1.5);ax[0].plot(TRACE[:,2],TRACE[:,0],'-o',c='#b32929',ms=2,lw=1.5);ax[0].set_title('Hardy, p. 73, fig. 2.74 | manual picks');ax[0].axis('off');tt=np.linspace(0,1,350);ww=F(tt);old=np.array([b.F(b.S+t*(b.E-b.S))[0] for t in tt]);ax[1].plot(ww/2,tt,c='#b32929',label='Traced v8.7');ax[1].plot(-ww/2,tt,c='#b32929');ax[1].plot(old/2,tt,'--',c='#626b76',label='Previous envelope');ax[1].plot(-old/2,tt,'--',c='#626b76');ax[1].set_aspect(4.483/3.4);ax[1].set_xlabel('Width / 3.40 m (principal)');ax[1].set_ylabel('Normalized roof-section height');ax[1].legend(loc='lower left');ax[1].grid(alpha=.18);fig.suptitle('V8.7 | Frontal silhouette, not a surveyed carving',fontsize=15);fig.savefig(D/'bijamandal_v8_7_trace.png',dpi=160);plt.close(fig)
    np.savetxt(D/'bijamandal_v8_7_trace.csv',np.c_[TRACE,T,W],delimiter=',',header='crop_y_px,crop_left_px,crop_right_px,normalized_z,width_over_400px',comments='')
    z=np.unique(np.r_[np.linspace(b.W,b.E,250),b.zz,b.S+(b.E-b.S)*T,b.S+(b.E-b.S)*np.linspace(0,1,160)]);z=z[(z>=b.W)&(z<=b.E)];z=z[np.r_[True,np.diff(z)>1e-6]];z[-1]=b.E
    for depth in [1,.9,.8,.7,.6]:
        rows=check(z,depth);print('depth',depth,'samples',len(rows),'min gap',rows[:,1].min(),'max overlap',rows[:,2].max(),'attach',rows[:,3].min(),flush=True)
        if rows[:,1].min()>.02 and rows[:,2].max()<1e-8 and rows[:,3].min()>0:break
    np.savetxt(D/'bijamandal_v8_7_checks.csv',rows,delimiter=',',header='z_m,min_exposed_gap_m,max_exposed_overlap_m2,min_core_attachment_m2',comments='')
    assert rows[:,2].max()<1e-8 and rows[:,1].min()>0 and rows[:,3].min()>0
    meshes=[p.loft([b.core(h) for h in z],z)]+[p.loft([ring(h,i,depth) for h in z],z) for i in range(7)]
    scene=tm.Scene()
    for i,m in enumerate(meshes):
        assert m.is_watertight and m.is_winding_consistent
        p.old.color(m,(171,135,104) if i==0 else (195,157,116));scene.add_geometry(m,geom_name='backing' if i==0 else f'R{i-1}',transform=p.old.DOWN)
    scene.export(D/'bijamandal_v8_7_first_bhumi.glb');single=tm.Scene();single.add_geometry(meshes[3],geom_name='principal_ratha',transform=p.old.DOWN);single.export(D/'bijamandal_v8_7_principal.glb')
    re=tm.load(D/'bijamandal_v8_7_first_bhumi.glb',force='scene');print('reload',len(re.geometry),'triangles',sum(len(m.faces) for m in meshes),flush=True)
    for parts,suffix,az,el,lo,res,title in [([meshes[3]],'principal',-90,0,b.S-.8,(720,1000),'Traced roof and low collar'),(meshes,'quadrant',-58,9,b.C-.5,(1400,1050),'First bhumi | reference-derived width profile')]:
        fn=f'bijamandal_v8_7_{suffix}.png';p.render(parts,fn,az,el,zlo=lo,zhi=b.E,res=res,title=title);im=Image.open(D/fn);dr=ImageDraw.Draw(im);font=lambda n:ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',n);dr.rectangle((15,12,im.width-15,100),fill=(244,240,232));dr.text((30,22),'BIJAMANDAL / V8.7',font=font(29),fill='#59442f');dr.text((30,61),title,font=font(20),fill='#59442f');dr.rectangle((15,im.height-54,im.width-15,im.height-12),fill=(244,240,232));dr.text((30,im.height-40),'Comparative tracing | depth inferred',font=font(16),fill='#59442f');im.save(D/fn)
if __name__=='__main__':main()
