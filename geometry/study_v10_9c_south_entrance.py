"""Study an unfigured south jamb foot on the exact, retained H1 entrance."""
import argparse
from itertools import combinations
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from shapely import union_all
from shapely.geometry import LineString, box
import trimesh as tm

from bijamandal_v9_4_first_bhumi import T, Ti
from gavaksha_v10_4 import stone_mesh
from render_kutastambha_v10_3 import INK, LINE, MUTED, PAPER, font, title
from study_v10_8a_first_bhumi import placed_mesh
from study_v10_9a_cardinal import assembly, axis_section, canvas
from study_v10_9b_devakostha import ROOT, breakpoints, intervals, mesh_sha, overlaps, sections

BANDS = range(1, 5)
AREA_TOLERANCE = 3e-7
SLOT = box(-1.30, -20.12, 1.30, -6.90)
AXIS = LineString([(0.,-20.12),(0.,-6.90)])
SILL_LOW = 5.140


def facing(bounds, host_face, maximum_depth):
    """One continuous backing carries a sunk field, side fillets and moulded returns."""
    left, front, lo = bounds[0]
    right, _, hi = bounds[1]
    width, height = right-left, hi-lo
    xs = np.linspace(left+.026*width,right-.026*width,45)
    levels = np.array([.005,.034,.061,.093,.126,.169,.202,.29,.69,.77,.815,.86,.899,.94,.969,.995])
    zs = np.unique(np.r_[np.linspace(levels[0],levels[-1],97),levels])
    u,v = np.meshgrid(2*np.abs(xs-(left+right)/2)/width,zs)
    mouldings = np.interp(v,levels,[.28,.81,.94,.71,.52,.65,.32,.28,.28,.31,.58,.68,.45,.83,.92,.37])
    # The side frames start above the plinth and join the underside of the cap.
    shaft = np.interp(v,[.16,.27,.73,.86],[0.,1.,1.,0.])
    fillets = np.exp(-((u-.71)/.148)**4) * shaft
    surface = maximum_depth*(mouldings+.30*fillets)
    stone = stone_mesh(xs,lo+zs*height,surface)
    stone.vertices[stone.vertices[:,1]<0,1]=-.018
    stone.apply_transform(np.diag([1.,-1.,1.,1.]))
    stone.vertices[:,1]-=host_face
    stone.visual.face_colors=(189,150,114,255)
    assert stone.is_volume and stone.body_count==1
    assert np.all(stone.bounds[:,0]>left-1e-7) and np.all(stone.bounds[:,0]<right+1e-7)
    assert stone.bounds[0,1]>front and stone.bounds[0,2]>lo and stone.bounds[1,2]<hi
    return stone


def study(scene):
    items, beds, removed = {}, {}, {}
    for band in BANDS:
        prefix=f'portal_0_jamb_{band}'
        retired=f'{prefix}_lower_panels'
        host=f'{prefix}_stone'
        previous=placed_mesh(scene,retired)
        halves=sorted(previous.split(only_watertight=True),key=lambda mesh:mesh.centroid[0])
        assert len(halves)==2
        face=-placed_mesh(scene,host).bounds[0,1]
        depth=-previous.bounds[0,1]-face
        assert .12<depth<.15
        rails=[placed_mesh(scene,f'{prefix}_fillet_{edge}').vertices for edge in range(2)]
        removed[retired]=previous
        for sign,side,mesh in zip((-1,1),('left','right'),halves):
            key=f'south_jamb_{band}_{side}_foot'
            bounds=mesh.bounds.copy()
            # Allow the relief to die into the existing fillets with an exposed
            # clearance. The actual fillet profiles determine the usable width.
            spans=[sign*v[(sign*v[:,0]>0)&(v[:,2]<bounds[1,2]),0] for v in rails]
            inner,outer=spans[0].max()+.003,spans[1].min()-.003
            available=[inner,outer] if sign>0 else [-outer,-inner]
            bounds[:,0]=[max(bounds[0,0],available[0]),min(bounds[1,0],available[1])]
            assert bounds[1,0]-bounds[0,0]>.14
            items[key]=facing(bounds,face,depth*.91)
            beds[key]=host
    return items,beds,removed


def candidates(scene, bounds, omit=()):
    found={}
    for name in scene.graph.nodes_geometry:
        if name in omit:
            continue
        matrix, key=scene.graph[name]
        vertices=tm.transform_points(tm.bounds.corners(scene.geometry[key].bounds),Ti@matrix)
        if overlaps(np.array([vertices.min(axis=0),vertices.max(axis=0)]),bounds):
            found[name]=placed_mesh(scene,name)
    return found


def attachment(items, beds, retained):
    local_at, archive_at=sections(items),sections(retained)
    contacts=[]
    for left,right in combinations(items.values(),2):
        assert not overlaps(left.bounds,right.bounds)
    for name, mesh in items.items():
        footprint=[]
        for other, host in retained.items():
            if not overlaps(mesh.bounds,host.bounds):
                continue
            maximum,volume,highest=0.,0.,None
            for z,span in intervals(mesh,host):
                hit=local_at(name,z).intersection(archive_at(other,z))
                volume+=hit.area*span
                if hit.area>maximum:
                    maximum,highest=hit.area,z
            if maximum<=AREA_TOLERANCE:
                continue
            if other!=beds[name]:
                raise ValueError(f'{name} contacts unintended retained mesh {other} at {highest:.4f} m')
            footprint.append({'insert':name,'host':other,'class':'shallow rear facing bed',
                              'max_contact_section_m2':maximum,'contact_volume_m3':volume,
                              'peak_contact_height_m':highest})
        assert len(footprint)==1 and footprint[0]['contact_volume_m3']>.001
        contacts.extend(footprint)
    return contacts


def aperture(scene, items, removed):
    # The throat audit extends past the exterior jambs and into the existing sanctum.
    window=[[-1.60,-20.12,5.403],[1.60,-6.90,11.32]]
    zone_box=box(window[0][0],window[0][1],window[1][0],window[1][1])
    fixed=candidates(scene,np.asarray(window),omit=removed)
    at=sections(fixed)
    retired_at, study_at=sections(removed),sections(items)
    samples = np.r_[np.linspace(5.407,10.265,105),np.linspace(10.266,10.287,22),
                    10.315,10.340,10.365,10.60,10.91,11.147,11.315]
    events=np.unique(np.concatenate([breakpoints(m) for m in [*items.values(),*removed.values()]]))
    samples=np.unique(np.r_[samples,events-1e-5,events+1e-5])
    out=[]
    for z in samples:
        retained=union_all([at(key,z).intersection(zone_box) for key in fixed],grid_size=1e-8)
        prior=union_all([retained,*[retired_at(key,z) for key in removed]],grid_size=1e-8).intersection(zone_box)
        trial=union_all([retained,*[study_at(key,z) for key in items]],grid_size=1e-8).intersection(zone_box)
        path_change=float(prior.symmetric_difference(trial).intersection(SLOT).area)
        assert path_change<=AREA_TOLERANCE

        def central_width(stone):
            cap=zone_box.bounds[2]*2
            return cap if stone.is_empty else min(cap,2*stone.distance(AXIS))

        before,after=central_width(prior),central_width(trial)
        assert abs(before-after)<1e-6
        out.append({'z_m':float(z),'tested_strip_intrusion_m2':float(trial.intersection(SLOT).area),
                    'prior_centred_width_m':float(before),'study_centred_width_m':float(after),
                    'strip_change_m2':path_change})
    doorway=[row for row in out if row['z_m']>=5.407]
    first_head=next(row for row in doorway if row['tested_strip_intrusion_m2']>AREA_TOLERANCE)
    passable=[row for row in doorway if row['z_m']<first_head['z_m']]
    last_clear=passable[-1]['z_m']
    contributors=[]
    for key in fixed:
        if at(key,first_head['z_m']).intersection(SLOT).area>AREA_TOLERANCE:
            contributors.append(key)
    return {'strip_width_m':2.60,'outward_radius_range_m':[6.9,20.12],
            'full_evaluation_bounds_xyz_m':window,'retained_mesh_count':len(fixed),
            'tested_clear_height_range_m':[5.407,last_clear],
            'inherited_head_first_contact_bracket_m':[last_clear,first_head['z_m']],
            'inherited_head_nodes_at_first_tested_contact':contributors,
            'max_stone_in_strip_m2':max(row['tested_strip_intrusion_m2'] for row in passable),
            'minimum_centred_width_m':min(row['study_centred_width_m'] for row in passable),
            'max_strip_change_m2':max(row['strip_change_m2'] for row in out),'sections':out}


def stairs(scene):
    stair=placed_mesh(scene,'access_stair_0')
    bodies=sorted(stair.split(only_watertight=True),key=lambda mesh:mesh.bounds[0,1])
    rows=[]
    previous=0.
    for mesh in bodies:
        low,high=mesh.bounds
        rise=high[2]-previous
        label=('landing' if len(rows)==5 else 'threshold platform') if abs(rise)<1e-6 else 'riser'
        rows.append({'type':label,'outward_to_inward_radius_m':[-low[1],-high[1]],
                     'height_m':high[2],'rise_m':rise,'width_m':high[0]-low[0]})
        previous=high[2]
    assert [row['type'] for row in rows]==['riser']*5+['landing']+['riser']*13+['threshold platform']
    assert abs(previous-SILL_LOW)<1e-6
    return rows


def draw_stair_profile(rows):
    size=(690,217)
    sheet=Image.new('RGB',size,'#f8f4eb')
    d=ImageDraw.Draw(sheet)
    u=lambda radial: 61+(28.2-radial)*44.5
    v=lambda height: 169-height*23
    points=[(u(28.2),v(0))]
    for row in rows:
        a,b=row['outward_to_inward_radius_m']
        h=row['height_m']
        points.extend(((u(a),v(h)),(u(b),v(h))))
    d.polygon(points+[(points[-1][0],v(0)),points[0]],fill='#ddc6ae')
    d.line(points,fill=INK,width=2)
    labels = (
        (27.12,.86,(20,104),'Lower flight · 5 risers'),
        (25.18,1.43,(157,89),'Landing · 0.70 m'),
        (22.64,3.14,(268,25),'Upper flight · 13 risers'),
        (18.4,5.14,(464,20),'Platform · 5.140 m'),
    )
    for radius,height,(x,y),label in labels:
        d.line([(u(radius),v(height)-2),(u(radius),y+20)],fill=MUTED,width=1)
        d.text((x,y),label,font=font(13),fill=MUTED)
    d.text((60,183),'Section through the exported south stair bodies',font=font(13),fill=MUTED)
    return sheet


def figures(baseline, proposed, stair_profile, out):
    sheet=Image.new('RGB',(1486,935),PAPER)
    draw=ImageDraw.Draw(sheet)
    title(draw,'South entrance · lower jambs',
          'Approved H1 approach and doorway · unfigured comparison · matched views')
    panels=[
        ('Elevation · inherited',baseline,(0,-1,0)),
        ('Elevation · moulded feet',proposed,(0,-1,0)),
        ('Oblique · inherited',baseline,(.56,-1,.13)),
        ('Oblique · moulded feet',proposed,(.56,-1,.13)),
    ]
    for column,(label,parts,direction) in enumerate(panels):
        x,y=42+351*column,148
        render=canvas(parts,direction,(339,455),51.5,(0,-19.5,7.6))
        sheet.paste(render,(x,y))
        draw.rectangle((x,y,x+338,y+454),outline=LINE)
        draw.rectangle((x+2,y+3,x+211,y+29),fill=PAPER)
        draw.text((x+9,y+8),label,font=font(15),fill=INK)
    for index,(caption,center) in enumerate((('Approach and threshold',(-19.3,4.1)),
                                              ('Doorway head and bhadra seat',(-17.2,12.34)))):
        x,y=44+704*index,663
        section=draw_stair_profile(stair_profile) if index==0 else axis_section(proposed,(690,217),33,center)
        if index==1:
            callouts=ImageDraw.Draw(section)
            for z,label in ((14.34,'Bhadra cap · 14.340 m'),(11.305,'Wall slot · 11.305 m'),
                            (10.278,'Carved head · ≈10.278 m')):
                pos=108.5-(z-center[1])*33
                callouts.text((16,pos-7),label,font=font(13),fill=MUTED)
                callouts.line([(193,pos),(265,pos)],width=1,fill=LINE)
        sheet.paste(section,(x,y))
        draw.rectangle((x,y,x+689,y+216),outline=LINE)
        draw.text((x+9,y-26),caption,font=font(16),fill=INK)
    draw.text((44,897),'South-axis sections cut the actual stairs and doorway. The study modifies the jamb facings above the sill.',
              font=font(15),fill=MUTED)
    sheet.save(out/'south-entrance-comparison.webp',quality=94,method=6)

    detail=Image.new('RGB',(1218,493),PAPER)
    d=ImageDraw.Draw(detail)
    title(d,'South jamb reveals',
          'East foot of the five bands · same scale and raking angle')
    for index,(label,parts) in enumerate((('Inherited detail',baseline),('Moulded feet',proposed))):
        x,y=43+569*index,149
        im=canvas(parts,(.55,-1,.15),(553,299),219,(1.95,-19.5,5.86))
        detail.paste(im,(x,y))
        d.rectangle((x,y,x+552,y+298),outline=LINE)
        d.rectangle((x+4,y+4,x+156,y+29),fill=PAPER)
        d.text((x+10,y+8),label,font=font(14),fill=INK)
    detail.save(out/'south-jamb-detail.webp',quality=94,method=6)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('approved_full_h1',type=Path)
    parser.add_argument('output',type=Path)
    options=parser.parse_args()
    options.output.mkdir(parents=True,exist_ok=True)
    certified=json.loads((ROOT/'geometry/verification/v10.8d/export-full-h1.json').read_text())
    assert mesh_sha(options.approved_full_h1)==certified['sha256']
    scene=tm.load(options.approved_full_h1,force='scene',process=False)
    trial,beds,removed=study(scene)
    insert=tm.Scene()
    for name,body in trial.items():
        insert.add_geometry(body,node_name=name,geom_name=name,transform=T)
    glb=options.output/'south-jamb-feet.glb'
    insert.export(glb)
    imported=tm.load(glb,force='scene',process=False)
    rebuilt={key:placed_mesh(imported,key) for key in imported.graph.nodes_geometry}
    assert rebuilt.keys()==trial.keys()
    assert all(mesh.is_volume and mesh.body_count==1 for mesh in rebuilt.values())
    bounds=tm.util.concatenate(list(rebuilt.values())).bounds
    fixed=candidates(scene,bounds,omit=removed)
    report={
        'approved_h1_sha256':certified['sha256'],'isolated_insert_sha256':mesh_sha(glb),
        'insert_bounds_native_xyz_m':bounds.tolist(),'checked_placed_stone_solids':len(rebuilt),
        'superseded_preview_nodes':list(removed),'narrow_phase_retained_nodes':sorted(fixed),
        'contact':attachment(rebuilt,beds,fixed),'aperture':aperture(scene,rebuilt,removed),
        'south_stair_bodies':stairs(scene),
    }
    assert mesh_sha(options.approved_full_h1)==certified['sha256']
    (options.output/'south-entrance-audit.json').write_text(json.dumps(report,indent=2)+'\n')
    baseline,_=assembly(scene,'south')
    proposal={**{name:mesh for name,mesh in baseline.items() if name not in removed},**rebuilt}
    figures(baseline,proposal,report['south_stair_bodies'],options.output)
    print('South jamb feet attached:',len(report['contact']),flush=True)
    print('Section samples:',len(report['aperture']['sections']),'changed area:',report['aperture']['max_strip_change_m2'])


if __name__=='__main__':
    main()
