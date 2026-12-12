"""Conform the reviewed v10.8c ornament to the actual faceted roofs, using shared depth surfaces."""
import argparse
import json
from pathlib import Path

import numpy as np
import trimesh as tm
from shapely import Polygon, STRtree, constrained_delaunay_triangles, get_coordinates, get_parts, union_all

from bijamandal_v9_2_base import inputs
from bijamandal_v9_4_first_bhumi import H, T
from bijamandal_v9_plan import build_plan
from bijamandal_v10_2_hypotheses import FIRST_BOTTOM
from kutastambha_v10_3 import Slice
from kutastambha_v10_3b import carved_gable
from kutastambha_v2 import raster
from render_kutastambha_v10_3 import LINE, MUTED, PAPER, font, project, render, title
from study_v10_8a_first_bhumi import STUDY_ROOFS, canopy, placed_mesh, roof_profile
from study_v10_8c_first_bhumi import canopy_and_roofs, engaged_ratha, local_crest, pose
from PIL import Image, ImageDraw

STEP = .045
SURFACES = ('gavaksha_recess','gavaksha_hood','gavaksha_archivolt')
GROUND = ('gavaksha_gable_bed','gavaksha_recess')


def mouldings(small):
    parts = {}
    carved_gable(parts,'gavaksha',x=0,z=FIRST_BOTTOM+H*(.257 if small else .255),
                 height=H*(.216 if small else .296),width=.51 if small else .94,
                 wall=-.047 if small else -.035,projection=.102 if small else .139,ears=False)
    if small:
        engaged_ratha(parts,'ratha_central',0.,.57,.194,.305,.032)
    else:
        for side,sign in [('left',-1),('right',1)]:
            engaged_ratha(parts,'ratha_'+side,.755*sign,.235,.442,.300,.069,-.190*sign)
    return parts


def field(mesh):
    """The original approved elevation polygon and offset planes."""
    high=mesh.bounds[1,1]
    top=mesh.triangles[np.isclose(mesh.triangles[:,:,1],high,atol=1e-8,rtol=0).all(axis=1)]
    return union_all([Polygon(t[:,[0,2]]) for t in top]),mesh.bounds[:,1],mesh.visual.face_colors[0]


def planes(triangles):
    points=triangles[:,:,[0,2]]
    # z = a*x + b*height + c, where z here refers to front depth in local +Y.
    return np.linalg.solve(np.dstack([points,np.ones(points.shape[:-1])]),triangles[:,:,1,None])[:,:,0]


def prediction(xy,coefs):
    return xy @ coefs[:2] + coefs[2]


class Surface:
    """A shared regular triangulation with conservative front and bed depths."""
    def __init__(self, host, specs):
        shapes = [shape for shape, _, _ in specs.values()]
        self.front_limit = host.bounds[1, 1]
        self.max_rise = max(depth[1] for _, depth, _ in specs.values())
        triangles=host.triangles[host.face_normals[:,1]>1e-8]
        projected=[Polygon(face[:,[0,2]]) for face in triangles]
        tree=STRtree(projected)
        roof_planes=planes(triangles)
        bounds=np.array([p.bounds for p in shapes])
        mn=np.floor(bounds[:,:2].min(axis=0)/STEP)*STEP-STEP
        mx=np.ceil(bounds[:,2:].max(axis=0)/STEP)*STEP+STEP
        axes=[np.arange(a,b+STEP/3,STEP) for a,b in zip(mn,mx)]
        nodes=np.array(np.meshgrid(*axes,indexing='ij')).reshape(2,-1).T
        indices=np.arange(len(nodes)).reshape(tuple(len(axis) for axis in axes))
        low=indices[:-1,:-1].ravel()
        n=indices.shape[1]
        faces=np.vstack([np.c_[low,low+n,low+n+1],np.c_[low,low+n+1,low+1]])
        tiles=[Polygon(nodes[i]) for i in faces]
        fields=np.array([self.depth(tree,roof_planes,xy) for xy in nodes])
        valid=np.isfinite(fields)
        high=fields.copy()
        low_field=fields.copy()
        used=[]
        for ids,tile in zip(faces,tiles):
            if not any(tile.intersects(p) for p in shapes):
                continue
            # The pad is just outside the original carving. At a narrow edge,
            # continue the nearest measured point for the interpolation bound.
            initial=fields[ids].copy()
            if not valid[ids].all():
                good=np.flatnonzero(valid[ids])
                if not len(good):
                    raise ValueError('Roof has no exposed surface beneath an ornament cell')
                initial[~valid[ids]]=initial[good[0]]
            c=planes(np.array([np.c_[nodes[ids,0],initial,nodes[ids,1]]]))[0]
            up,down=0.,0.
            for j in tree.query(tile,predicate='intersects'):
                xy=get_coordinates(projected[j].intersection(tile))
                if len(xy):
                    delta=prediction(xy,roof_planes[j])-prediction(xy,c)
                    up=max(up,float(delta.max()))
                    down=min(down,float(delta.min()))
            high[ids]=np.fmax(high[ids],initial+up)
            low_field[ids]=np.fmin(low_field[ids],initial+down)
            used.append((ids,tile))
        self.cells=[]
        for ids,tile in used:
            xy=nodes[ids]
            self.cells.append((tile, *planes(np.array([np.c_[xy[:,0],level[ids],xy[:,1]] for level in (high,low_field)]))))

    @staticmethod
    def depth(tree,coefs,xy):
        from shapely.geometry import Point
        hits=tree.query(Point(xy),predicate='intersects')
        return max((prediction(xy,coefs[i]) for i in hits),default=np.nan)

    def relief(self, name, shape, depth, color, small):
        low,high=depth
        if name=='gavaksha_recess':
            # The accepted nandī's liner was 13.3 mm behind the bare cheek.
            # Seat the unfigured front proud of the cheek, below the hood/roll.
            high=.012 if small else .018
            low=min(low,-.042)
        mesh=[]
        rear_sunk=name in GROUND or name.endswith('_ashlar') or name=='gavaksha_hood'
        for tile,upper,lower in self.cells:
            section=shape.intersection(tile)
            if section.area<1e-12:
                continue
            for polygon in get_parts(section):
                if polygon.geom_type!='Polygon' or polygon.area<1e-12:
                    continue
                for t in constrained_delaunay_triangles(polygon).geoms:
                    xy=np.asarray(t.exterior.coords)[:3]
                    mesh.append((xy,upper,lower))
        # Collect all original outline and tile-cut vertices. Closing the
        # outer and inner boundary edges preserves the recessed opening.
        nodes={}
        triangles=[]
        front=[]; back=[]
        for xy,upper,lower in mesh:
            indices=[]
            for point in xy:
                key=tuple(point.round(8))
                if key not in nodes:
                    y=prediction(point,upper)
                    # Compress the stacked relief depths together at the
                    # envelope so the liner, hood and roll remain distinct.
                    room=self.front_limit-y
                    assert room>0, (name, point, room)
                    factor=min(1.,room/self.max_rise)
                    bed=y+low*(factor if low>0 else 1.)
                    if rear_sunk:
                        bed=min(bed,prediction(point,lower)-.025)
                    nodes[key]=len(front)
                    front.append([point[0],y+high*(factor if high>0 else 1.),point[1]])
                    back.append([point[0],bed,point[1]])
                indices.append(nodes[key])
            if len(set(indices))<3: continue
            a,b,c=np.asarray(xy)
            cross=np.linalg.det(np.stack([b-a,c-a]))
            if cross>0: indices.reverse()
            triangles.append(indices)
        faces=np.asarray(triangles)
        edges=np.vstack([faces[:,[0,1]],faces[:,[1,2]],faces[:,[2,0]]])
        _, index, counts=np.unique(np.sort(edges,axis=1),axis=0,return_index=True,return_counts=True)
        edge=edges[index[counts==1]]
        a,b=edge.T
        size=len(front)
        walls=np.vstack([np.c_[b,a,a+size],np.c_[b,a+size,b+size]])
        patch=tm.Trimesh(vertices=np.vstack([front,back]),faces=np.vstack([faces,faces[:,::-1]+size,walls]),process=False)
        assert patch.is_watertight and patch.is_winding_consistent and patch.volume>0, (name,len(edge))
        patch.visual.face_colors=np.tile(color,(len(patch.faces),1))
        return patch


def roof(row, base):
    parts,_=roof_profile(row,base,True)
    body=parts['body'].copy()
    rotation=pose(row)
    body.apply_transform(rotation.T)
    z=body.bounds[0,2]
    small=row['id'].startswith('N')
    specs={key:field(mesh) for key,mesh in mouldings(small).items()}
    surface=Surface(body,specs)
    fitted={key:surface.relief(key,*spec,small) for key,spec in specs.items()}
    collar=local_crest(Slice(body),small,0)
    output={'body':body,**fitted,'crest':collar}
    for mesh in output.values():
        mesh.apply_transform(rotation)
    return output,z


def visible(parts, direction, density=550):
    """First-hit raster against actual 3D body and ornament triangles."""
    lens=[(key,m) for key,m in parts.items() if key!='body' and key!='crest']
    whole=tm.util.concatenate([*(m for _,m in lens),parts['body']])
    projection,_=project(whole,direction)
    count=sum(len(m.vertices) for _,m in lens)
    lo=projection[:count,:2].min(axis=0)
    hi=projection[:count,:2].max(axis=0)
    size=np.ceil((hi-lo)*density).astype(int)+5
    pixels=(projection[:,:2]-lo)*density+2
    ids=np.zeros((len(whole.faces),3),dtype=np.uint8)
    n=0
    for i,(_,m) in enumerate(lens,1):
        ids[n:n+len(m.faces),0]=i
        n+=len(m.faces)
    canvas=np.zeros((size[1],size[0],3),dtype=np.uint8)
    bare=raster(pixels,projection[:,2].copy(),whole.faces,ids,np.arange(n),canvas.copy())[:,:,0]
    joined=raster(pixels,projection[:,2].copy(),whole.faces,ids,np.arange(len(whole.faces)),canvas)[:,:,0]
    result={}
    for i,(key,_) in enumerate(lens,1):
        if key in SURFACES or key.startswith('ratha'):
            ideal=int(np.count_nonzero(bare==i))
            shown=int(np.count_nonzero((bare==i)&(joined==i)))
            result[key]={'expected_px':ideal,'visible_px':shown,'buried_px':ideal-shown,
                         'coverage': shown/ideal if ideal else None}
    return result


def localize(parts, row):
    inv=pose(row).T
    body=parts['body'].copy()
    body.apply_transform(inv)
    origin=body.bounds.mean(axis=0)
    origin[2]=body.bounds[0,2]
    local={}
    for key,mesh in parts.items():
        m=mesh.copy()
        m.apply_transform(inv)
        m.apply_translation(-origin)
        local[key]=m
    return local


def compare_plate(samples,path):
    page=Image.new('RGB',(1420,1100),PAPER)
    draw=ImageDraw.Draw(page)
    title(draw,'First-bhūmi surface correction','Matched oblique and frontal views of the gavākṣa liner, roll and engaged miniature rathas')
    for row,(role,(before,after)) in enumerate(samples.items()):
        for col,(state,parts,view) in enumerate((
            ('Before · front',before,(0,1,0)),('After · front',after,(0,1,0)),
            ('Before · oblique',before,(.38,1,.12)),('After · oblique',after,(.38,1,.12)),
        )):
            m=tm.util.concatenate(list(parts.values()))
            view=np.asarray(view)
            elevation=view[2]/np.linalg.norm(view)
            centre=(0,1.55*np.sqrt(1-elevation**2))
            size=(326,410)
            x,y=44+334*col,157+451*row
            page.paste(render(m,view,size,155.,centre,ambient=.64),(x,y))
            draw.rectangle((x,y,x+size[0]-1,y+size[1]-1),outline=LINE)
            draw.text((x+9,y+12),role+' · '+state,font=font(16),fill=MUTED)
    page.save(path,optimize=True)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('archive',type=Path)
    p.add_argument('working',type=Path)
    args=p.parse_args()
    args.working.mkdir(parents=True,exist_ok=True)
    archive=tm.load(args.archive,force='scene',process=False)
    plans={row['id']:row for row in build_plan()['rows']}
    rows={name:plans[name] for name in STUDY_ROOFS}
    _,_,base,_=inputs()
    _,trials,_=canopy_and_roofs(archive,rows,base)
    proof={}
    templates=tm.Scene()
    cornice=canopy(placed_mesh(archive,'cornice'))
    templates.add_geometry(cornice,geom_name='cornice',node_name='cornice',transform=T)
    panels={}
    for name,row in rows.items():
        repaired,_=roof(row,base)
        a=localize(trials['collar'][name],row)
        b=localize(repaired,row)
        prior_bounds=tm.util.concatenate(list(a.values())).bounds
        new_bounds=tm.util.concatenate(list(b.values())).bounds
        assert np.allclose(new_bounds,prior_bounds,rtol=0,atol=2e-6), name
        proof[name]={'before':visible(a,(0,1,0)), 'after':visible(b,(0,1,0)),
                     'local_bounds_before_xyz_m':prior_bounds.tolist(),
                     'local_bounds_after_xyz_m':new_bounds.tolist(),
                     'oblique_after':visible(b,(.38,1,.12)),
                     'triangle_ranges':{},'bounds_xyz_m':repaired['body'].bounds.tolist()}
        start=0
        for key,stone in repaired.items():
            proof[name]['triangle_ranges'][key]=[start,start+len(stone.faces)]
            start+=len(stone.faces)
        if name in ('S4-4','N4-2'):
            panels['Principal' if name.startswith('S') else 'Nandī']=(a,b)
        meshes=tm.util.concatenate(list(repaired.values()))
        templates.add_geometry(meshes,geom_name=name,node_name=name,transform=T)
        print(name,proof[name]['before']['gavaksha_recess'],proof[name]['after']['gavaksha_recess'],flush=True)
    templates.export(args.working/'roof-templates.glb')
    (args.working/'surface-audit.json').write_text(json.dumps(proof,indent=2)+'\n')
    compare_plate(panels,args.working/'first-bhumi-surface-correction.png')


if __name__=='__main__':
    main()
