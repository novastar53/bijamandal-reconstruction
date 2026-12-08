"""Comparative first-tier study, based on manually selected centres on Hardy p73 plan.
Requires bijamandal_v8_1_chain and its dependencies. Metres; Z-up internally.
Checks sampled horizontal sections, not exhaustive triangle collision detection.
"""
from pathlib import Path
import numpy as np,trimesh as tm
from scipy.interpolate import PchipInterpolator
from shapely.geometry import Polygon
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from PIL import Image,ImageDraw,ImageFont
import bijamandal_v8_1_chain as p
D=Path(__file__).parent
W,C,S=p.WALL,p.COR,p.START; E=S+4.483
PIX=np.array([[242,46],[266,60],[296,75],[330,101]],float)
A=(PIX-[211,220])*34/388; A[3]=[np.mean(abs(A[3])),-np.mean(abs(A[3]))];A=np.vstack([A,-A[:3][::-1,::-1]])
N=np.array([[0,-1]]*3+[[2**-.5,-2**-.5]]+[[1,0]]*3);T=np.c_[-N[:,1],N[:,0]]
WIDTH=np.array([2.45,2.8,3.4,3.,3.4,2.8,2.45]); DEPTH=1.
def core(z):
    s=p.scale(z);a=A*s;x0,x1,x2=(a[:3,0]+a[1:4,0])/2;c=a[3,0]-.12*s
    r=np.array([[0,a[0,1]+.05*s],[x0,a[0,1]+.05*s],[x0,a[1,1]+.05*s],[x1,a[1,1]+.05*s],[x1,a[2,1]+.05*s],[x2,a[2,1]+.05*s],[x2,-c],[c,-c]])
    return np.vstack([r,-r[:-1][::-1,::-1],[0,0]])
# Width, outward depth (independent), roundness. Distinct cap, roof, neck and ribbed amalaka.
k={}
def seg(a,b,arr):
    for t,w,d,r in arr:k[round(a+(b-a)*t,8)]=(w,d,r)
seg(W,C,[(0,.70,.48,0),(.045,.83,.62,0),(.085,.73,.50,0),(.16,.59,.39,0),(.78,.59,.39,0),(.86,.67,.48,0),(.90,.80,.59,0),(.95,.72,.52,0),(1,.81,.65,0)])
seg(C,S,[(0,.81,.65,0),(.09,.98,.79,0),(.16,.98,.79,0),(.22,.83,.66,0),(.39,.83,.66,0),(.45,.97,.79,0),(.55,.97,.79,0),(.62,.85,.66,0),(.76,.85,.66,0),(.84,1,.83,0),(.96,1,.83,0),(1,1,.83,0)])
seg(S,E,[(0,1,.83,0),(.025,1.02,.88,0),(.065,1.02,.88,0),(.085,.88,.71,0),(.11,.88,.71,0),(.13,1,.84,.25),(.16,1,.88,.7),(.24,1,.96,.82),(.36,.98,.94,.82),(.49,.89,.87,.82),(.60,.76,.78,.82),(.70,.59,.62,.80),(.77,.44,.44,.65),(.80,.40,.40,.25),(.825,.43,.43,.25),(.85,.64,.57,.9),(.90,.68,.62,1),(.94,.61,.56,1),(.96,.39,.37,.3),(1,.34,.31,0)])
zz=np.array(sorted(k));F=PchipInterpolator(zz,[k[z] for z in zz],axis=0)
xs=np.linspace(-1,1,65);fac=np.interp(xs,[-1,-.9,-.82,-.73,-.49,-.4,-.15,0,.15,.4,.49,.73,.82,.9,1],[0,.16,.16,.45,.45,.75,.75,1,.75,.75,.45,.45,.16,.16,0]);rnd=np.maximum(0,1-xs*xs)**.48
def ring(z,i):
    w,d,r=F(np.clip(z,zz[0],zz[-1]));s=p.scale(z);w*=WIDTH[i]*s/p.scale(S);t=(z-S)/(E-S)
    flutes=1-.08*r*(1-np.cos(xs*5*np.pi))/2
    if .86<t<.95:flutes=1-.10*(1-np.cos(xs*10*np.pi))/2
    f=d*DEPTH*((1-r)*fac+r*rnd)*flutes
    q=np.r_[np.c_[xs*w/2,f],[[w*.26,-.38],[w*.26,-1.4],[-w*.26,-1.4],[-w*.26,-.38]]]
    return A[i]*s+q[:,0,None]*T[i]+q[:,1,None]*N[i]
def sections(z):
    c=Polygon(core(z));ps=[Polygon(ring(z,i)) for i in range(7)];assert c.is_valid and all(a.is_valid for a in ps)
    ex=[a.difference(c) for a in ps];g=min(ex[i].distance(ex[j]) for i in range(7) for j in range(i+1,7));o=max(ex[i].intersection(ex[j]).area for i in range(7) for j in range(i+1,7));a=min(q.intersection(c).area for q in ps)
    return c,ps,ex,g,o,a

def main():
    zs=np.unique(np.r_[np.linspace(W,E,400),zz]);zs=zs[(zs>=W)&(zs<=E)];zs=zs[np.r_[True,np.diff(zs)>1e-6]];zs[-1]=E
    rows=np.array([[z,*sections(z)[3:]] for z in zs]);print('CHECK',rows[:,1:].min(0),rows[:,1:].max(0), 'worst',rows[np.argmax(rows[:,2])],flush=True)
    np.savetxt(D/'bijamandal_v8_4_checks.csv',rows,delimiter=',',header='z_m,min_exposed_gap_m,max_exposed_overlap_m2,min_core_intersection_m2',comments='')
    fig,axs=plt.subplots(1,3,figsize=(14,5),layout='constrained');im=Image.open(D/'v84_plan_crop.png');axs[0].imshow(im);coords=A*388/34+[211,220];axs[0].scatter(*coords.T,c='#bd3426',s=24);axs[0].set_title('Approximate centres from plan');axs[0].axis('off')
    for ax,z in zip(axs[1:],[W+3,S+.16*(E-S)]):
        c,ps,ex,g,o,a=sections(z);ax.fill(*np.array(c.exterior.coords).T,color='#c0ad94',ec='#6f5b45')
        for i,e in enumerate(ex):
            for q in (e.geoms if hasattr(e,'geoms') else [e]):
                if q.geom_type=='Polygon':ax.fill(*np.array(q.exterior.coords).T,color='#d8b385',ec='#805c36')
            ax.text(*(A[i]*p.scale(z)+N[i]*1.3),str(i),ha='center',fontsize=9)
        ax.set_aspect('equal');ax.set_title(f'z={z:.2f} m | max overlap {o:.3f} m²');ax.set_xlabel('m');ax.set_ylabel('m');ax.grid(alpha=.15)
    fig.suptitle('V8.4 | first bhūmi, stepped anchors and independent roof widths');fig.savefig(D/'bijamandal_v8_4_sections.png',dpi=150);plt.close(fig)
    parts=[p.loft([core(z) for z in zs],zs)]+[p.loft([ring(z,i) for z in zs],zs) for i in range(7)];scene=tm.Scene()
    for i,m in enumerate(parts):
        assert m.is_watertight and m.is_winding_consistent
        p.old.color(m,(174,137,106) if i==0 else (194,154,116));scene.add_geometry(m,geom_name='backing' if i==0 else f'R{i-1}',transform=p.old.DOWN)
    scene.export(D/'bijamandal_v8_4_first_bhumi.glb');q=tm.load(D/'bijamandal_v8_4_first_bhumi.glb',force='scene');print('RELOADED',q.bounds,len(q.geometry),flush=True)
    for suffix,az,el in [('oblique',-60,9),('front',-90,0),('roof',-58,14)]:
        file=f'bijamandal_v8_4_{suffix}.png';p.render(parts,file,az,el,zlo=C-.5 if suffix=='roof' else W,zhi=E,res=(1250,1000),title='First bhumi only | restored roof and capital profiles');im=Image.open(D/file);dr=ImageDraw.Draw(im);dr.rectangle((20,14,620,57),fill=(244,240,232));dr.text((30,22),'BIJAMANDAL / V8.4',font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',29),fill='#59442f');im.save(D/file)
if __name__=='__main__':main()
