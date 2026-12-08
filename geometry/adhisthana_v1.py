"""Bijamandal component 06, conjectural sandstone base, metres, Z up.
Sources: Hardy 2014 figs 3.9–3.10; user aerial photograph. Profile control points
are visually traced from B2, rescaled independently in X/Z to fit the project.
51m lower platform, 5.14m platform height, optional 6.0526m vedibandha.
Dependencies: numpy, scipy, shapely>=2.1, trimesh, pillow, numba, matplotlib.
"""
from pathlib import Path
import numpy as np
from scipy.interpolate import PchipInterpolator
import trimesh
from shapely.geometry import Polygon, box
from shapely.affinity import scale, rotate, translate
from shapely.ops import unary_union
from shapely.geometry.polygon import orient
from shapely import constrained_delaunay_triangles
from PIL import Image, ImageDraw, ImageFont
from numba import njit
OUT=Path(__file__).resolve().parent
# B2 approximate image coordinates, bottom to top. Each band is a separate mesh.
PITHA=[('jadyakumbha',[(1177,539),(1172,539),(1172,546),(1165,537),(1145,537),(1145,545),(1127,545),(1138,553),(1137,562),(1127,573),(1110,582),(1103,595),(1101,619),(1095,619),(1090,626),(1087,641)]),('karnaka',[(1087,641),(1071,642),(1067,624),(1058,620),(1052,603),(1041,584),(1029,573),(1018,581),(1008,594),(1002,610),(999,620),(991,620),(986,641)]),('pattika',[(986,641),(970,642),(966,625),(955,619),(955,591),(904,591),(904,619),(897,621),(889,642)]),('antarapatra',[(889,642),(868,642),(865,628),(859,626),(853,632),(848,641),(841,630)]),('kapotali',[(841,630),(829,620),(829,596),(809,596),(809,609),(800,596),(795,605),(792,613),(780,620),(773,629),(767,653)])]
VEDI=[('khura',[(767,653),(758,645),(694,645),(690,665),(682,658),(673,652),(663,650),(661,671),(645,671)]),('kumbha',[(645,671),(580,671),(579,663),(550,663),(546,671),(503,671),(501,665),(492,662),(486,648),(479,653),(473,666),(468,671),(415,671),(413,660),(384,660),(381,671),(343,671),(342,664),(331,664),(328,660),(310,660),(293,667),(281,682),(275,699),(257,699)]),('kalasa',[(257,699),(253,725),(235,725),(235,718),(228,705),(221,710),(219,724),(211,714),(203,699),(190,699),(180,690)])]
# At each traced vertex interpolate non-horizontal offsets gently; keep exact steps.
def profile(bands,z0,h,d0,d1):
    y0=bands[0][1][0][0]; y1=bands[-1][1][-1][0]
    x0=bands[0][1][0][1]; x1=bands[-1][1][-1][1]
    result=[]
    for name,raw in bands:
        # Preserve trace order, but turn drawn undercuts/ledges into narrow bevels.
        # This gives each profile a strictly increasing z and avoids coplanar folds.
        pts=np.asarray(raw,dtype=float)
        dz=pts[0,0]-pts[:,0]
        for i in range(1,len(dz)):
            dz[i]=max(dz[i],dz[i-1]+.65)
        dz*= (pts[0,0]-pts[-1,0])/dz[-1]
        z=z0+(y0-pts[0,0]+dz)/(y0-y1)*h
        d=d0+(pts[:,1]-x0)/(x1-x0)*(d1-d0)
        zz=np.unique(np.r_[z,np.linspace(z[0],z[-1],max(12,int((z[-1]-z[0])/.035)))])
        dd=PchipInterpolator(z,d)(zz)
        result.append((name,np.c_[zz,dd]))
    # force junctions to meet at common ring; preserve ledges inside each moulding
    for i in range(1,len(result)): result[i][1][0]=result[i-1][1][-1]
    return result

def plans(base_width=51,shrine_width=34):
    q=np.array([[0,-1],[.36,-1],[.36,-.7965],[.581,-.7965],[.581,-.581],[.7965,-.581],[.7965,-.36],[1,-.36],[1,0]])
    xy=[]
    for a in np.arange(4)*np.pi/2:
        R=np.array([[np.cos(a),-np.sin(a)],[np.sin(a),np.cos(a)]]);xy.extend(q@R.T)
    lower=scale(Polygon(np.round(xy,8)).buffer(0),base_width/2,base_width/2,origin=(0,0))
    d=1/6;u=unary_union([box(-.69*d,-.4*d,.69*d,.4*d),box(-.54*d,-.54*d,.54*d,.54*d),box(-.4*d,-.69*d,.4*d,.69*d)])
    elements=[Polygon([(0,-1),(1,0),(0,1),(-1,0)])]
    for a in range(0,360,90):
        for i in range(6):elements.append(rotate(translate(u,i*d,-1+i*d),a,origin=(0,0)))
        elements.append(rotate(box(-.13,-1.06,.13,-.79),a,origin=(0,0)))
    p=unary_union(elements).buffer(0).simplify(1e-7,preserve_topology=True);s=shrine_width/(p.bounds[2]-p.bounds[0]);return lower,scale(p,s,s,origin=(0,0))

def ring_basis(p):
    xy=np.array(orient(p,1).exterior.coords)[:-1]; e=np.roll(xy,-1,axis=0)-xy;e=e/np.linalg.norm(e,axis=1)[:,None]
    n=np.c_[e[:,1],-e[:,0]];n0=np.roll(n,1,axis=0);v=(n+n0)/(1+(n*n0).sum(1))[:,None];return xy,v

def loft(p,profile,color):
    xy,v=ring_basis(p);n=len(xy);verts=[];faces=[]
    # remove exact duplicate profile samples
    profile=[a for i,a in enumerate(profile) if not i or not np.allclose(a,profile[i-1],atol=1e-8)]
    for z,d in profile:
        ring=xy+d*v; poly=Polygon(ring)
        if not poly.is_valid:raise ValueError(f'offset {d} self intersects')
        verts.extend(np.c_[ring,np.full(n,z)])
    for j in range(len(profile)-1):
        for i in range(n):
            a=j*n+i;b=j*n+(i+1)%n;faces.extend([[a,b,b+n],[a,b+n,a+n]])
    for j in [0,len(profile)-1]:
        z,d=profile[j];poly=Polygon(xy+d*v)
        for tri in constrained_delaunay_triangles(poly).geoms:
            xy3=np.array(orient(tri,1).exterior.coords)[:3];k=len(verts);verts.extend(np.c_[xy3,np.full(3,z)]);faces.append([k,k+1,k+2] if j else [k,k+2,k+1])
    m=trimesh.Trimesh(vertices=verts,faces=faces,process=True);m.visual.face_colors=np.tile([*color,255],(len(m.faces),1));return m

def build_component(base_width=51, platform_height=5.14, shrine_width=34, vedibandha_height=6.0526315789, include_vedibandha=True):
    lower,upper=plans(base_width,shrine_width); G={};a=platform_height*1.43/5.14
    # Lower terrace broad and low, with modest constant parallel rebates.
    G['01_jagati_lower']=loft(lower,[(0,0),(.18*a/1.43,0),(.18*a/1.43,-.12),(.40*a/1.43,-.12),(.40*a/1.43,-.24),(.95*a/1.43,-.24),(.95*a/1.43,-.1),(a,-.1)],(156,123,99))
    # All offsets measured from the 34m shrine reference, not homothetic scaling.
    d0=(39.5-34)/2*shrine_width/34; dmid=1.34*shrine_width/34
    pp=profile(PITHA,a,platform_height-a,d0,dmid)
    if include_vedibandha: vp=profile(VEDI,platform_height,vedibandha_height,dmid,.32*shrine_width/34)
    else: vp=[]
    # clamp small inward undercuts of top profile so the reference boundary remains valid.
    for i,(name,pr) in enumerate(pp+vp):
        pr[:,1]=np.maximum(pr[:,1],0)
        G[f'{i+2:02d}_{name}']=loft(upper,pr,[(170,134,105),(165,128,100),(178,140,110)][i%3])
    # short top seating course, integral to the final band, not extra height
    return G, pp, vp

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
    draw.text((42,26),'BIJAMANDAL / COMPONENT 06',font=font(26),fill=(64,49,35));draw.text((42,65),title,font=font(22),fill=(90,72,55));draw.text((42,878),'Comparative reconstruction | stairs deferred to component 08',font=font(20),fill=(90,72,55));im.save(OUT/file)

def section_plot(pp,vp):
    import matplotlib;matplotlib.use('Agg');import matplotlib.pyplot as plt
    fig,ax=plt.subplots(figsize=(6,9),facecolor='#f2eee6');ax.set_facecolor('#f2eee6')
    for i,(n,p) in enumerate(pp+vp):
        x=-p[:,1];z=p[:,0];ax.fill_betweenx(z,x,1,color=['#ad8a66','#c4a27e','#b59676'][i%3]);ax.plot(x,z,color='#574732',lw=1.4);ax.text(1.12,(z[0]+z[-1])/2,n.replace('_',' ').title(),va='center',fontsize=10)
    ax.fill_betweenx([0,pp[0][1][0,0]],[-3.9,-3.9],[1,1],color='#9c7b63');ax.text(1.12,.7,'Lower terrace',va='center',fontsize=10)
    ax.axhline(5.14,ls='--',color='#716a60',lw=.8);ax.text(-3.9,5.22,'5.14 m',fontsize=9);ax.set_ylim(0,11.65);ax.set_xlim(-4.1,3.1);ax.set_aspect('equal');ax.set_ylabel('Elevation (m)');ax.set_xticks([]);ax.spines[['top','right','bottom']].set_visible(False);ax.set_title('B2-derived moulding section\nComparative profile; not a measured Bijamandal section',fontsize=11,pad=16);fig.tight_layout();fig.savefig(OUT/'adhisthana_v1_section.png',dpi=165,bbox_inches='tight');plt.close(fig)

if __name__=='__main__':
    G,pp,vp=build_component();sc=trimesh.Scene()
    for name,m in G.items():
        c=m.copy();c.apply_transform(trimesh.transformations.rotation_matrix(-np.pi/2,[1,0,0]));sc.add_geometry(c,geom_name=name,node_name=name)
    sc.export(OUT/'adhisthana_v1.glb');full=trimesh.util.concatenate(list(G.values()));base=trimesh.util.concatenate([m for k,m in G.items() if int(k[:2])<=6]);print('full',full.bounds,len(full.faces),'base',base.bounds,'watertight',[(k,m.is_watertight) for k,m in G.items()],flush=True)
    render(base,-62,38,'adhisthana_v1_platform.png','Platform | 51 m span × 5.14 m high');render(full,-62,25,'adhisthana_v1_perspective.png','Platform and optional vedibandha | 11.19 m combined');section_plot(pp,vp)
