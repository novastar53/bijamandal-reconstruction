"""Local first-bhūmi ornament and complete underside checks for PR #49."""

import argparse
from itertools import combinations
import json
from pathlib import Path

import numpy as np
import trimesh as tm
from shapely import LineString, Polygon, get_coordinates, linestrings
from shapely.ops import polygonize

from bijamandal_v9_2_base import inputs, rings
from bijamandal_v9_4_first_bhumi import CP, H, T, Ti, caploft
from bijamandal_v9_plan import build_plan
from bijamandal_v10_2_hypotheses import FIRST_BOTTOM, FIRST_TOP
from kutastambha_v10_3 import Slice
from kutastambha_v10_3b import carved_gable, stone_outline
from review_v10_3_quadrant import write_csv
from study_v10_8a_first_bhumi import (
    CANOPY_BOTTOM, CLAY, EPS, GROUPS, NANDI, NEW_NANDI, NEW_ROOF, PRINCIPAL, ROOT, STUDY_ROOFS,
    canopy, contact_sample, crop, cut, merge_sections, placed_mesh,
    roof_profile, seating,
)

STUDY_TOL_M2 = .002
CLIP = [((1, 0, 0), 0.), ((0, -1, 0), 0.), ((0, 0, 1), 16.5), ((0, 0, -1), -32.5)]
CLAY_DARK = (162, 123, 88)
CLAY_LIGHT = (200, 155, 109)


def pose(row):
    angle = np.radians(row['angle_deg'])
    transform=np.eye(4)
    transform[:2,:2]=[[-np.sin(angle),np.cos(angle)],[np.cos(angle),np.sin(angle)]]
    return transform


def engaged_ratha(parts, key, x, t, h, w, depth, lean=0.):
    # Eave, two cheek shoulders and a small head are carved as one relief.
    base = [(-.49,0),(.49,0),(.49,.11),(.44,.16),(.39,.22),(.39,.43),(.46,.47),
            (.46,.54),(.37,.58),(.31,.71),(.25,.82),(.17,.91),(0,1),
            (-.17,.91),(-.25,.82),(-.31,.71),(-.37,.58),(-.46,.54),
            (-.46,.47),(-.39,.43),(-.39,.22),(-.44,.16),(-.49,.11)]
    z0 = FIRST_BOTTOM + H*t
    outline = Polygon([(x+w*u+lean*v,z0+H*h*v) for u,v in base])
    parts[key+'_ashlar'] = stone_outline(outline,-.080,depth,CLAY_LIGHT)
    for index, y in enumerate((.19,.52),1):
        c=x+lean*y
        band=Polygon([(c-w*.36,z0+H*h*(y-.022)),(c+w*.36,z0+H*h*(y-.022)),
                      (c+w*.31,z0+H*h*(y+.031)),(c-w*.31,z0+H*h*(y+.031))])
        parts[f'{key}_roll_{index}'] = stone_outline(band,depth-.022,depth+.022,CLAY_DARK)


def local_crest(section, small, ribs):
    start,end = (.825,.913) if small else (.825,.916)
    angles = np.linspace(0,2*np.pi,144,endpoint=False)
    rings_xy, heights = [],[]
    for t in np.linspace(start,end,29):
        z=FIRST_BOTTOM+H*t
        footprint=cut(section,z)
        centre=np.array(footprint.centroid.coords)[0]
        local=Polygon(np.array(footprint.exterior.coords)-centre)
        plan=rings(local,angles)
        v=(t-start)/(end-start)
        curve=np.sin(np.pi*v)**1.7
        depth=(.052 if small else .076)*curve
        # Ornament faces outward. The back stays embedded in the accepted roof.
        front=np.clip(np.sin(angles),0,1)**.55
        ribs_shape=.58+.42*(1+np.cos(ribs*angles))/2 if ribs else 1.
        offset=-.018+depth*front*ribs_shape
        rings_xy.append(plan+offset[:,None]*np.c_[np.cos(angles),np.sin(angles)]+centre)
        heights.append(z)
    return caploft(rings_xy,heights,CLAY_LIGHT)


def canopy_and_roofs(scene, rows, base):
    cornice=canopy(placed_mesh(scene,'cornice'))
    accepted={'cornice':{'body':cornice}}
    trials={name:{'cornice':{'body':cornice}} for name in ('collar','ribbed')}
    dimensions={}
    for name,row in rows.items():
        original,_=roof_profile(row,base,True)
        accepted[name]=original
        body=original['body']
        transform=pose(row)
        local=body.copy()
        local.apply_transform(np.linalg.inv(transform))
        section=Slice(local)
        small=name.startswith('N')
        width=.51 if small else .94
        rise=(.216 if small else .296)
        ornament={}
        carved_gable(ornament,'gavaksha',x=0,z=FIRST_BOTTOM+H*(.257 if small else .255),
                     height=H*rise,width=width,wall=-.047 if small else -.035,
                     projection=.102 if small else .139,ears=False)
        if small:
            # An inset crown over the broader frontal bay keeps the buried
            # nandī legible without copying the principal roof's paired rathas.
            engaged_ratha(ornament,'ratha_central',0.,.57,.194,.305,.032)
        else:
            for sign,side in [(-1,'left'),(1,'right')]:
                engaged_ratha(ornament,'ratha_'+side,.755*sign,.235,.442,.300,.069,-.190*sign)
        cache={}
        for mesh in ornament.values():
            vertices=mesh.vertices.copy()
            for point in vertices:
                x,_,z=point
                if z not in cache:
                    cache[z]=cut(section,z+1e-7)
                flat=cache[z].intersection(LineString([(x,-40),(x,40)]))
                assert not flat.is_empty, (name,x,z)
                point[1]+=flat.bounds[3]
            mesh.vertices=vertices
            # The independent closed reliefs follow the measured cheek.
            mesh.apply_transform(transform)
        for name_crest,rib_count in [('collar',0),('ribbed',12 if small else 18)]:
            crest=local_crest(section,small,rib_count)
            crest.apply_transform(transform)
            trials[name_crest][name]={'body':body,**ornament,'crest':crest}
        dimensions[name]={'type':'embedded nandi' if small else 'principal kuta',
                          'gavaksha_trial_width_m':width, 'gavaksha_trial_height_m':H*rise,
                          'reference_gavaksha_nominal_width_m':.36 if small else .53,
                          'rathas':1 if small else 2,'rib_count_trial':12 if small else 18}
    return accepted,trials,dimensions


def exact_face(mesh, upper):
    z=mesh.bounds[int(upper),2]
    caps=mesh.faces[np.isclose(mesh.vertices[mesh.faces,2],z,atol=5e-6,rtol=0).all(axis=1)]
    edges=np.sort(np.vstack((caps[:,[0,1]],caps[:,[1,2]],caps[:,[2,0]])),axis=1)
    pairs,counts=np.unique(edges,return_counts=True,axis=0)
    contour=mesh.vertices[pairs[counts==1],:2]
    area=merge_sections(list(polygonize(linestrings(contour))))
    assert not area.is_empty and area.is_valid, 'Missing exact cap face'
    return area,z


def underside_report(accepted,rows):
    canopy_top,z=exact_face(accepted['cornice']['body'],True)
    details={}
    plot_data={}
    for name,row in rows.items():
        sole,bottom=exact_face(accepted[name]['body'],False)
        supported=sole.intersection(canopy_top)
        overhang=sole.difference(canopy_top)
        n=pose(row)[:2,1]
        middle=float(np.dot(np.array(sole.centroid.coords)[0],n))
        shell=get_coordinates(overhang)
        sole_depth=get_coordinates(sole)@n
        inner_seat=float(sole_depth.min()+.30*np.ptp(sole_depth))
        assert abs(z-bottom)<3e-6 and supported.area>0
        assert abs(supported.area+overhang.area-sole.area)<1e-7
        if overhang.area>1e-5:
            # A designed outer eave may project forward of the seat, but the
            # underside has no detached bearing patch on the buried half.
            assert float(np.dot(np.array(overhang.centroid.coords)[0],n))>middle
        details[name]={'elevation_m':float(z),'complete_underside_m2':sole.area,
                       'supported_m2':supported.area,'outward_overhang_m2':overhang.area,
                       'supported_fraction':supported.area/sole.area,
                       'unsupported_back_of_centroid_m2':0. if not len(shell) else (
                            overhang.intersection(inner_half(n,middle)).area),
                       'unsupported_in_buried_rear_third_m2':overhang.intersection(inner_half(n,inner_seat)).area}
        plot_data[name]=(sole,supported,overhang)
    return details,plot_data


def inner_half(n,station):
    across=np.array([-n[1],n[0]])
    sill=n*station
    return Polygon([sill-60*across,sill+60*across,sill+60*across-60*n,sill-60*across-60*n])


def plot_bearings(data,target):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.patches import Patch
    fig,axes=plt.subplots(1,5,figsize=(13.5,4.5),layout='constrained')
    names=[name for name in STUDY_ROOFS if name.startswith('S')]
    colors=['#69918f','#d2914f']
    for axis,name in zip(axes,names):
        sole,supported,overhang=data[name]
        for item,color in zip((supported,overhang),colors):
            shapes=list(item.geoms) if hasattr(item,'geoms') else [item]
            for part in shapes:
                if not part.is_empty and part.geom_type=='Polygon':
                    axis.fill(*part.exterior.xy,color=color,alpha=.93,linewidth=0)
        axis.plot(*sole.exterior.xy,color='#362c24',lw=1.2)
        axis.set(aspect='equal',title=f'{name}\n{supported.area/sole.area:.2%} seated')
        axis.set_xticks([])
        axis.set_yticks([])
    fig.suptitle('Principal roofs · complete underside at 23.65842 m',fontsize=18)
    fig.legend([Patch(color=color) for color in colors],['Supported on canopy','Projected beyond canopy'],
               loc='outside lower center',ncol=2,frameon=False)
    fig.savefig(target,dpi=155)
    plt.close(fig)


def trial_schedule(parts):
    design=np.unique(np.r_[CP[:,0],PRINCIPAL[:,0],NANDI[:,0]])
    heights=set(np.r_[CANOPY_BOTTOM+H*np.linspace(.004,.996,46),
        FIRST_BOTTOM+H*np.linspace(.002,.998,72),
        CANOPY_BOTTOM+H*design[1:-1]-EPS,CANOPY_BOTTOM+H*design[1:-1]+EPS,
        FIRST_BOTTOM+H*design[1:-1]-EPS,FIRST_BOTTOM+H*design[1:-1]+EPS,
        FIRST_TOP+EPS,28.09,28.16,28.40])
    for name in ('S4-4','N4-2'):
        for part,mesh in parts[name].items():
            if part=='body':
                continue
            low,high=mesh.bounds[:,2]
            heights.update(np.linspace(low+EPS,high-EPS,11))
            heights.update(np.quantile(mesh.vertices[:,2],(.08,.18,.32,.56,.68,.91)))
    return sorted(set(np.round(list(heights),7)))


def check_ornaments(parts, heights):
    sections={}
    for part,mesh in parts.items():
        assert mesh.is_watertight and mesh.is_winding_consistent and mesh.volume>0,part
        sections[part]=Slice(mesh)
    maxima={name:0. for name in parts if name!='body'}
    exposed=maxima.copy()
    pairs={}
    for z in heights:
        at={name:cut(section,z) for name,section in sections.items()
            if section.bottom.min()<z<section.top.max()}
        body=at.pop('body',Polygon())
        for name,area in at.items():
            maxima[name]=max(maxima[name],area.intersection(body).area)
            exposed[name]=max(exposed[name],area.difference(body).area)
        for (a,p),(b,q) in combinations(at.items(),2):
            share=p.intersection(q).difference(body).area
            if share>1e-6:
                kind=(a.split('_')[1] if a.startswith('ratha_') else a.split('_')[0],
                      b.split('_')[1] if b.startswith('ratha_') else b.split('_')[0])
                assert kind[0]==kind[1], (a,b,z,share)
                pairs[(a,b)]=max(pairs.get((a,b),0.),share)
    # A raised roll or rim may be attached via its bed rather than the shell.
    connected={'body',*(name for name,area in maxima.items() if area>1e-5)}
    for _ in maxima:
        for a,b in pairs:
            if a in connected or b in connected:
                connected.update((a,b))
    assert len(connected)==len(parts), sorted(set(parts)-connected)
    assert any(exposed[name]>1e-4 for name in exposed if name=='crest')
    return {'direct_body_overlap_m2':maxima,'peak_exposed_to_body_m2':exposed,
            'engaged_ornament_contacts_m2':{' + '.join(names):val for names,val in pairs.items()},
            'body_connected_parts':len(connected)}


def archive_record(rows):
    columns={}
    for name in GROUPS:
        values=[row['retained'][name]['outside_baseline_contact_m2'] for row in rows if name in row['retained']]
        columns[name]=max(values,default=0.)
    return columns


def study_context(scene):
    meshes={}
    for node in scene.graph.nodes_geometry:
        if node in ('cornice',*STUDY_ROOFS):
            continue
        matrix,key=scene.graph[node]
        bounds=tm.transform_points(scene.geometry[key].bounding_box.vertices,Ti@matrix)
        if bounds[:,0].max()<0 or bounds[:,1].min()>0 or bounds[:,2].max()<16.5 or bounds[:,2].min()>32.5:
            continue
        clipped=crop(placed_mesh(scene,node),CLIP)
        if clipped is not None:
            meshes[node]=clipped
    return meshes


def export(path, meshes):
    scene=tm.Scene()
    for name,mesh in meshes.items():
        scene.add_geometry(mesh,geom_name=name,node_name=name,transform=T)
    scene.export(path)
    checked=tm.load(path,force='scene',process=False)
    vertices=sum(len(mesh.faces) for mesh in checked.geometry.values())
    assert len(checked.geometry)==len(meshes) and np.allclose(scene.bounds,checked.bounds,atol=5e-6,rtol=0.)
    assert vertices==sum(len(mesh.faces) for mesh in meshes.values())
    report={'mesh_nodes':len(meshes),'faces':vertices,'bounds_m':checked.bounds.tolist()}
    if 'body' in meshes:
        matrix,key=checked.graph['body']
        points=tm.transform_points(checked.geometry[key].vertices,matrix)
        body=np.vstack([points.min(axis=0),points.max(axis=0)])
        excess=np.maximum(np.maximum(body[0]-checked.bounds[0],checked.bounds[1]-body[1]),0.)
        assert np.max(excess)<1e-5, (path,excess)
        report['ornament_envelope_excess_y_up_m']=excess.tolist()
    return report


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('baseline',type=Path)
    p.add_argument('out',type=Path)
    p.add_argument('--figures',type=Path,default=ROOT/'docs/figures')
    p.add_argument('--checks',type=Path,default=ROOT/'geometry/verification/v10.8c')
    args=p.parse_args()
    for folder in (args.out,args.checks,args.figures):
        folder.mkdir(parents=True,exist_ok=True)
    scene=tm.load(args.baseline,force='scene',process=False)
    assert round(float(scene.bounds[1,1]),2)==82.49
    plan={row['id']:row for row in build_plan()['rows']}
    rows={name:plan[name] for name in STUDY_ROOFS}
    _,_,base,_=inputs()
    accepted,trials,dimensions=canopy_and_roofs(scene,rows,base)
    fixed={name:placed_mesh(scene,name) for names in GROUPS.values() for name in names}
    fixed['tier_backing']=placed_mesh(scene,'tier_backing')
    reference={name:tm.util.concatenate(list(parts.values())) for name,parts in accepted.items()}
    underside,plot=underside_report(accepted,rows)
    plot_bearings(plot,args.figures/'v10.8c-complete-principal-bearings.png')
    assert all(report['unsupported_in_buried_rear_third_m2']<1e-5 for report in underside.values()), underside
    ctx=study_context(scene)
    report={'datum_m':[CANOPY_BOTTOM,FIRST_BOTTOM,FIRST_TOP],'module_proportions':[5,8,3,3],
            'ornament_dimensions':dimensions,'exact_underside':underside,'trial_checks':{},'exports':{}}
    for label,version in {'reference':accepted,**trials}.items():
        for name,category in [('S4-4','principal'),('N4-2','nandi')]:
            # Centre every part with one common transform based on the original body.
            witness0=version[name]['body'].copy()
            rotation=pose(rows[name])
            witness0.apply_transform(rotation.T)
            midpoint=witness0.bounds.mean(axis=0)
            fixed_mount={}
            for part,mesh in version[name].items():
                local=mesh.copy()
                local.apply_transform(rotation.T)
                local.apply_translation([-midpoint[0],-midpoint[1],-witness0.bounds[0,2]])
                fixed_mount[part]=local
            filename=category+'-'+label+'.glb'
            report['exports'][filename]=export(args.out/filename,fixed_mount)
        roof_meshes={name:crop(tm.util.concatenate(list(parts.values())),CLIP) for name,parts in version.items()}
        filename='quadrant-'+label+'.glb'
        report['exports'][filename]=export(args.out/filename,{**ctx,**roof_meshes})
        if label=='reference':
            continue
        schedule=trial_schedule(version)
        kept=contact_sample(reference,version,fixed['tier_backing'],fixed,schedule)
        groups=archive_record(kept)
        peer_gap=min(r['min_peer_gap_m'] for r in kept if r['min_peer_gap_m'] is not None)
        peer_overlap=max(r['max_peer_overlap_m2'] for r in kept)
        attachment=min(r['min_backing_overlap_m2'] for r in kept if r['min_backing_overlap_m2'] is not None)
        assert peer_gap>.02 and peer_overlap<1e-6 and attachment>.05
        assert max(groups.values()) < STUDY_TOL_M2, groups
        seats=seating(reference,version,fixed['access_wall_shell_openings'],fixed)
        assert all(s['trial_overlap_m2']/s['seat_area_m2']>.99990 for s in seats[:9])
        ornament_audit={name:check_ornaments(version[name],schedule) for name in rows}
        report['trial_checks'][label]={'sampled_elevations':len(schedule),'minimum_exposed_roof_gap_m':peer_gap,
             'maximum_exposed_roof_overlap_m2':peer_overlap,'minimum_body_backing_contact_m2':attachment,
             'new_retained_contact_area_m2':groups,'receiving_seats':seats,'ornament_audit':ornament_audit}
        write_csv(args.checks/f'{label}-sections.csv',[{'elevation_m':r['elevation_m'],'peer_gap_m':r['min_peer_gap_m'],
            'peer_overlap_m2':r['max_peer_overlap_m2'],'backing_overlap_m2':r['min_backing_overlap_m2'],
            'outside_retained_contact_m2':max((x['outside_baseline_contact_m2'] for x in r['retained'].values()),default=0.)}
            for r in kept])
    (args.checks/'ornament-and-bearings.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':
    main()
