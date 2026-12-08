"""Component 04: comparative Udayesvara wall bay. X across, -Y outward, Z up. Not a measured replica. Dependencies: numpy, trimesh, shapely>=2.1, pillow, numba."""
from pathlib import Path
import numpy as np
import trimesh
from shapely.geometry import Polygon, Point, box, LineString
from shapely.ops import unary_union
from shapely.affinity import scale, translate, rotate
from shapely import constrained_delaunay_triangles
from shapely.geometry.polygon import orient
from PIL import Image, ImageDraw, ImageFont
from numba import njit
OUT=Path(__file__).parent
STONE=np.array([171,136,105]); PALE=np.array([184,147,115]); DARK=np.array([132,101,77])

def bez(p,n=35):
    p=np.array(p);t=np.linspace(0,1,n)[:,None];return (1-t)**3*p[0]+3*(1-t)**2*t*p[1]+3*(1-t)*t*t*p[2]+t**3*p[3]

def path(segs):return np.concatenate([bez(s)[:-1] for s in segs]+[np.array(segs[-1][-1:])])
def ribbon(segs,w):return LineString(path(segs)).buffer(w/2,quad_segs=6,join_style=1)
def poly(g):
    if g.is_empty:return []
    if g.geom_type=='Polygon':return [g]
    return [p for q in getattr(g,'geoms',[]) for p in poly(q)]

def relief(g,base,depth,bevel=.006):
    v=[];f=[]
    def surface(g,func,rev=False):
        for p in poly(g):
            for tri in constrained_delaunay_triangles(p).geoms:
                pts=list(orient(tri,1).exterior.coords)[:3];n=len(v);v.extend([(x,-func(x,z),z) for x,z in pts]);f.append([n,n+2,n+1] if rev else [n,n+1,n+2])
    for p in poly(g.buffer(0)):
        if p.area<1e-8:continue
        p=orient(p,1);ins=p.buffer(-bevel); shoulder=base+.42*depth
        if ins.is_empty:surface(p,lambda x,z:shoulder)
        else:
            surface(ins,lambda x,z:base+depth)
            surface(p.difference(ins),lambda x,z:shoulder+(base+depth-shoulder)*min(1,Point(x,z).distance(p.boundary)/bevel))
        surface(p,lambda x,z:base,True)
        for ring in [p.exterior,*p.interiors]:
            for (x,z),(xx,zz) in zip(ring.coords,list(ring.coords)[1:]):
                n=len(v);v.extend([(x,-base,z),(xx,-base,zz),(xx,-shoulder,zz),(x,-shoulder,z)]);f.extend([[n,n+1,n+2],[n,n+2,n+3]])
    return trimesh.Trimesh(vertices=v,faces=f,process=True)

def scroll(cx,cz,r,theta=0,turns=1.0):
    t=np.linspace(0,2*np.pi*turns,74);rad=r*(1-.82*t/t[-1]);p=np.c_[cx+rad*np.cos(t+theta),cz+rad*np.sin(t+theta)]
    return LineString(p).buffer(r*.17,quad_segs=7)


def build_component(height=1., width=.35, include_figure=True, depth_scale=1.):
    """Return separate named meshes, Z-up. Figure is a removable non-iconographic study."""
    G={}
    def add(n,m,c=STONE):
        if isinstance(m,list):m=trimesh.util.concatenate(m)
        m.visual.face_colors=np.tile(np.r_[c,255].astype(np.uint8),(len(m.faces),1));G[n]=m
    def carve(n,g,b,d,bev=.002,c=STONE):
        if not g.is_empty:add(n,relief(g,b,d,bev),c)
    def ell(x,z,y,rx,rz,ry,sub=3):
        m=trimesh.creation.icosphere(subdivisions=sub);m.apply_scale([rx,ry,rz]);m.apply_translation([x,-y,z]);return m
    def rod(a,b,r1,r2=None,n=16):
        a,b=np.array(a),np.array(b);v=b-a;L=np.linalg.norm(v)
        r2=r1 if r2 is None else r2
        ang=np.arange(n)*2*np.pi/n;V=np.vstack([np.c_[r1*np.cos(ang),r1*np.sin(ang),np.full(n,-L/2)],np.c_[r2*np.cos(ang),r2*np.sin(ang),np.full(n,L/2)],[[0,0,-L/2],[0,0,L/2]]]);F=[]
        for i in range(n):j=(i+1)%n;F.extend([[i,j,j+n],[i,j+n,i+n],[2*n,j,i],[2*n+1,i+n,j+n]])
        m=trimesh.Trimesh(V,F,process=True);m.apply_transform(trimesh.geometry.align_vectors([0,0,1],v));m.apply_translation((a+b)/2);return m
    def rings(cx,cy,prof,n=40):
        a=np.arange(n)*2*np.pi/n;V=[];F=[]
        for z,r in prof:V.extend(np.c_[cx+r*np.cos(a),cy+r*np.sin(a),np.full(n,z)])
        for k in range(len(prof)-1):
            for i in range(n):j=(i+1)%n;u=k*n;F.extend([[u+i,u+j,u+j+n],[u+i,u+j+n,u+i+n]])
        V.extend([[cx,cy,prof[0][0]],[cx,cy,prof[-1][0]]]);l=len(V)-2;u=(len(prof)-1)*n
        for i in range(n):j=(i+1)%n;F.extend([[l,j,i],[l+1,u+i,u+j]])
        return trimesh.Trimesh(V,F,process=True)
    # Deeply recessed niche: solid rear field and separate angular frame.
    carve('01_wall_core',box(-.155,0,.155,1),-.095,.095,.004,DARK)
    carve('02_pilaster_shaft',box(-.125,.09,.125,.89).difference(box(-.084,.13,.084,.55)),0,.025,.003)
    # plinth and capital, multiple fasciae
    for name,start,heights in [('03_pedestal',0,[(.012,.175,.07),(.009,.168,.060),(.012,.156,.055),(.013,.149,.046),(.014,.158,.063),(.009,.145,.046),(.012,.137,.042),(.009,.134,.038)]),('04_capital',.89,[(.012,.13,.041),(.012,.145,.052),(.013,.14,.059),(.013,.155,.064),(.01,.152,.055),(.015,.168,.072),(.01,.164,.065),(.025,.175,.079)])]:
        z=start; parts=[]
        for h,w,d in heights:
            parts.append(relief(box(-w,z,w,z+h),-.025,d+.025,.002));z+=h
        add(name,parts)
    # Niche side colonnettes, octagonal shafts and miniature pavilion capitals.
    pillars=[];pavilions=[]
    for s in [-1,1]:
        x=s*.099
        pillars.append(rings(x,-.036,[(.115,.023),(.124,.023),(.131,.017),(.145,.019),(.154,.013),(.305,.012),(.315,.018),(.325,.021),(.334,.017),(.343,.023)],16))
        for k,(z,w) in enumerate([(.345,.032),(.357,.030),(.369,.027),(.38,.024),(.391,.021),(.401,.017)]):
            pavilions.append(relief(box(x-w,z,x+w,z+.012),.013,.047-k*.003,.002))
        pavilions.append(relief(box(x-.021,.355,x+.021,.386),.047,.018,.001))
        for j in [-1,1]:pavilions.append(relief(box(x+j*.012-.003,.359,x+j*.012+.003,.383),.06,.008,.001))
    add('05_niche_colonnettes',pillars,PALE);add('06_miniature_pavilions',pavilions)
    # arched makara-torana: two curling side creatures and stepped foliate arch.
    arch=path([[(-.09,.343),(-.087,.43),(-.045,.47),(0,.51)],[(0,.51),(.045,.47),(.087,.43),(.09,.343)]])
    carve('07_torana_arch',LineString(arch).buffer(.013),.027,.035,.004,PALE)
    carve('08_torana_inner_fillet',LineString(arch*np.array([.87,1])+[0,-.009]).buffer(.0035),.061,.013,.001)
    foliage=[];creatures=[];details=[]
    for s in [-1,1]:
        mir=lambda g:scale(g,s,1,origin=(0,0))
        for x,z,r in [(.048,.458,.021),(.067,.427,.017),(.039,.478,.013)]:foliage.append(mir(scroll(x,z,r,1.4,.95)))
        # compact makara head, curling snout, beaded jaw.
        creatures.extend([ell(s*.075,.36,.061,.022,.018,.015),ell(s*.063,.37,.074,.016,.009,.013),ell(s*.081,.371,.078,.006,.005,.005)])
        details.append(mir(ribbon([[(.07,.37),(.037,.389),(.046,.412),(.065,.406)],[(.065,.406),(.08,.397),(.07,.39),(.062,.398)]],.009)))
        details.append(mir(ribbon([[(.092,.354),(.074,.337),(.045,.345),(.042,.363)]],.006)))
    carve('09_torana_scrolls',unary_union(foliage),.041,.024,.002,PALE);add('10_makara_heads',creatures);carve('11_makara_snouts',unary_union(details),.054,.028,.002,PALE)
    # Upper ornamental zone: grasa mask and suspended chain/bell.
    carve('12_upper_panel',box(-.082,.55,.082,.875),.019,.016,.003)
    for j in [1,-1]:
        g=unary_union([scroll(j*.103,.60+k*.045,.019,(-j)*.6+k*np.pi,.88) for k in range(6)])
        carve(f'13_vegetal_border_{j}',g,.026,.018,.001,PALE)
    mask=[ell(0,.822,.039,.052,.04,.025),ell(0,.793,.053,.037,.017,.016),ell(0,.817,.066,.015,.021,.014)]
    for s in [-1,1]:mask.extend([ell(s*.026,.831,.065,.015,.010,.011),ell(s*.026,.831,.076,.005,.005,.004),ell(s*.027,.803,.06,.017,.012,.012)])
    add('14_grasamukha_mask',mask)
    brows=[]
    for s in [-1,1]:
        g=unary_union([ribbon([[ (.004,.843),(.024,.866),(.048,.86),(.052,.838)]],.009),scroll(.054,.823,.019,1.1,1.05),ribbon([[(.022,.797),(.018,.781),(.014,.785),(.013,.79)]],.006)])
        brows.append(scale(g,s,1,origin=(0,0)))
    carve('15_mask_foliate_features',unary_union(brows),.047,.027,.002,PALE)
    chain=[]
    for i in range(10):
        z=.777-i*.016
        g=scale(Point(0,z).buffer(1,quad_segs=18),.009 if i%2==0 else .005,.011,origin=(0,z));g=g.difference(g.buffer(-.003));chain.append(g)
    carve('16_chain',unary_union(chain),.037,.023,.001,PALE)
    add('17_bell',[rings(0,-.046,[(.59,.025),(.597,.025),(.603,.021),(.62,.014),(.628,.01),(.636,.01)]),ell(0,.588,.048,.008,.009,.007)])
    # Additional carved borders: interlocking tendrils, bead and leaf bands.
    vines=[]; leaves=[]; beads=[]
    for s in [-1,1]:
        for k in range(7):
            z=.565+k*.043
            x=s*.118
            vines.append(ribbon([[(x,z),(x-s*.014,z+.012),(x-s*.014,z+.022),(x,z+.043)]],.004))
            for j in [-1,1]:
                leaf=scale(Point(x+j*.006,z+.018).buffer(1,quad_segs=9),.004,.013,origin=(x+j*.006,z+.018))
                leaves.append(rotate(leaf,j*32,origin=(x+j*.006,z+.018)))
        for z in np.arange(.15,.53,.015):beads.append(ell(s*.138,z,.031,.003,.004,.004,2))
    carve('19_continuous_vines',unary_union(vines+leaves),.025,.012,.001,PALE)
    add('20_niche_border_beading',beads,PALE)
    # Ornamental spandrels outside the niche frame.
    spandrels=[]
    for s in [-1,1]:
        for x,z,r in [(.106,.447,.017),(.09,.486,.019),(.06,.526,.016)]:
            spandrels.append(scale(scroll(x,z,r,.2,1.05),s,1,origin=(0,0)))
    carve('21_spandrel_scrollwork',unary_union(spandrels),.024,.017,.002,PALE)
    # Frieze bands and fine floral rosettes.
    rosettes=[]
    for z in [.061,.925,.977]:
        for x in np.linspace(-.125,.125,11):
            rosettes.append(ell(x,z,.063 if z!=.977 else .073,.0055,.0055,.004,2))
            for a in np.arange(6)*np.pi/3:rosettes.append(ell(x+.007*np.cos(a),z+.007*np.sin(a),.061 if z!=.977 else .071,.0035,.0035,.003,1))
    add('18_rosette_friezes',rosettes,PALE)
    # Removable stylised standing figure: no attributes or identification. Sculptural blockout.
    if include_figure:
        body=[];orn=[];face=[]
        # continuous torso cross sections, elliptical depth
        prof=[(.223,.026),(.245,.029),(.269,.022),(.287,.026),(.318,.038),(.335,.034),(.345,.018)]
        m=rings(0,-.039,prof,36);m.vertices[:,1]=-.039+(m.vertices[:,1]+.039)*.66;body.append(m)
        body.extend([ell(0,.356,.047,.013,.021,.012),ell(0,.389,.051,.023,.030,.020)])
        for s in [-1,1]:
            # hips, tapering legs and bare feet, arms slightly bent.
            body.extend([ell(s*.014,.213,.045,.017,.032,.015),rod([s*.014,-.046,.216],[s*.017,-.051,.166],.014,.009),rod([s*.017,-.051,.166],[s*.019,-.049,.131],.009,.006),ell(s*.019,.125,.058,.009,.007,.016),ell(s*.034,.316,.039,.014,.018,.013),rod([s*.035,-.041,.315],[s*.049,-.052,.276],.010,.008),rod([s*.049,-.052,.276],[s*.037,-.070,.245],.008,.006),ell(s*.036,.238,.071,.007,.012,.006),ell(s*.024,.387,.051,.006,.009,.006)])
            face.extend([ell(s*.009,.393,.068,.006,.002,.0016,2),ell(s*.011,.381,.065,.009,.007,.002,2)])
        face.extend([ell(0,.386,.071,.004,.009,.003,2),ell(0,.374,.066,.008,.002,.0018,2)])
        # crown and jewellery, separate accessory mesh.
        orn.append(rings(0,-.05,[(.410,.024),(.418,.025),(.427,.021),(.441,.018),(.455,.011),(.461,.005)],24))
        for a in np.linspace(-1.1,1.1,9):orn.append(ell(.022*np.sin(a),.416,.05+.023*np.cos(a),.003,.004,.003,2))
        for a in np.linspace(-1.2,1.2,13):orn.append(ell(.027*np.sin(a),.327-.022*np.cos(a),.065,.003,.003,.003,2))
        # lower garment and waist sash.
        garment=Polygon([(-.031,.247),(.031,.247),(.025,.179),(.016,.157),(-.018,.159),(-.025,.181)])
        carve('figure_03_drapery',garment,.052,.018,.003,PALE)
        pleats=[]
        for x in np.linspace(-.021,.021,7):pleats.append(ribbon([[(x,.243),(x*.7,.221),(x*.8,.19),(x*.65,.169)]],.0025))
        carve('figure_04_pleats',unary_union(pleats),.069,.007,.0008)
        add('figure_01_body',body,PALE);add('figure_02_facial_features',face,PALE);add('figure_05_crown_jewellery',orn)
        carve('figure_06_waistband',box(-.031,.246,.031,.253),.063,.011,.001)
    # actual dimensions normalized; default .35 x 1.0. Scale relief depth with width.
    for m in G.values():m.vertices[:,0]*=width/.35;m.vertices[:,1]*=width/.35*depth_scale;m.vertices[:,2]*=height
    return G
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
    d.text((38,32),'BIJAMANDAL / COMPONENT 04',font=font(24),fill=(64,49,35));d.text((38,65),title,font=font(20),fill=(90,72,55));d.text((38,1130),'Comparative Paramara wall-bay study',font=font(19),fill=(90,72,55));im.save(OUT/file)


if __name__=='__main__':
    G=build_component();scene=trimesh.Scene()
    for k,m in G.items():
        cp=m.copy();cp.apply_transform(trimesh.transformations.rotation_matrix(-np.pi/2,[1,0,0]));scene.add_geometry(cp,geom_name=k,node_name=k)
    scene.export(OUT/'jangha_v1.glb');m=trimesh.util.concatenate(list(G.values()));print('groups',len(G),'triangles',len(m.faces),'bounds',m.bounds)
    render(m,-90,0,'jangha_v1_front.png','Jangha v1 | front elevation')
    render(m,-65,7,'jangha_v1_perspective.png','Jangha v1 | three-quarter view')
    blank=trimesh.util.concatenate([v for k,v in G.items() if not k.startswith('figure_')]);render(blank,-90,0,'jangha_v1_empty.png','Jangha v1 | empty sculptural niche')
