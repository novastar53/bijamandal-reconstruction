"""Audit the actual full and decoded web v10.6e exports in all four quadrants."""

import argparse
from itertools import combinations
import json
from pathlib import Path

import numpy as np
import trimesh as tm
from shapely import affinity, union_all
from shapely.geometry import Polygon, box

from bijamandal_v9_4_first_bhumi import Ti
from bijamandal_v9_plan import build_plan
from kutastambha_v10_3 import Slice
from review_v10_3_quadrant import write_csv
from study_v10_3b_kutastambhas import native_mesh
from study_v10_4_gavaksha import save_json
from study_v10_5_mahanasi import GENERATED, ROOT
from study_v10_6a_jangha import WALL
from study_v10_6c_pilasters import aabb_overlap, shaft_face, transformed
from study_v10_6d_niches import (TOLERANCE, aperture, bounds_for, cut_cache, joint_class, orient,
                                     shell_contacts, verify_joints)
from verify_v10_5b_mahanasi import stone_cut

PREFIX="jangha_v10_6e_"
REFLECT_X=np.diag([-1.,1.,1.,1.])
SECTION_EPS=3e-6
CLEARANCE_TOL=1e-6
# The pipal relief terminates at y=.518 in the approved karṇa design. Allow
# contact only in that last crest band and within its x/outward envelope.
KARNA_CREST_HEIGHT=(.516, .518001)
KARNA_CREST=box(-.050, -.059, .050, -.0435)
KARNA_CREST_MAX_AREA_M2=.0011
GABLE_PAIR={"pediment-relief", "pediment-rim"}
GROUPS={
    "cardinal_bhadra": ("bhadra_",),
    "entrance": ("portal_","access_facade","access_stair","access_cheek"),
    "lower_mouldings": ("access_base","base_","plinth","adhisthana"),
    "upper_receiving": ("cornice","lata_spine","mahanasi_seat","tier_backing","kutastambha_b1"),
}


def section_schedule(parts):
    profile={.025,.976}
    short=set()
    for name,mesh in parts.items():
        low,high=mesh.bounds[:,1]
        short.update((low+(high-low)*.12,(low+high)/2,high-(high-low)*.12))
        if name=="upper-facing":
            profile.update((.552,.559,.570,.581,.597,.608,.618,.667,.719,.730,.740,.751,
                            .758,.764,.780,.834,.848,.850,.858,.859,.867,.879,.885))
            # Thin leaf tips and band extrema on the actual relief field.
            relief=mesh.vertices[(mesh.vertices[:,1]>.60)&(mesh.vertices[:,1]<.72)&(mesh.vertices[:,2]>.039)]
            if len(relief):
                short.update(np.quantile(relief[:,1],[0.,.05,.25,.75,.95,1.]))
        elif name.startswith("pediment"):
            # Profile vertices and miniature gable relief are finely sampled without
            # tracing every regular heightfield row.
            unique=np.unique(np.round(mesh.vertices[:,1],6))
            profile.update(np.quantile(unique,np.linspace(0.,1.,19)))
        else:
            profile.update(np.unique(np.round(mesh.vertices[:,1],6)))
    levels=set(np.linspace(.001,.999,49))
    for a,b in combinations(parts.values(),2):
        if aabb_overlap(a.bounds,b.bounds):
            low=max(a.bounds[0,1],b.bounds[0,1])
            high=min(a.bounds[1,1],b.bounds[1,1])
            levels.update(np.linspace(low,high,15)[1:-1])
    levels.update(round(float(y),7) for y in short)
    levels.update(np.linspace(.5155,.5185,61))
    for value in profile:
        levels.add(round(float(value)-SECTION_EPS,7))
        levels.add(round(float(value)+SECTION_EPS,7))
    return sorted(y for y in levels if 0.<y<1.)


def test_scheduled_joints(template, parts, get, levels, lengths):
    hot={}
    crest=[]
    pairs=[(a,b) for a,b in combinations(parts,2) if aabb_overlap(parts[a].bounds,parts[b].bounds)]
    for y in levels:
        curves={name:get(name,y) for name in parts}
        for a,b in pairs:
            shared=curves[a].intersection(curves[b])
            area=shared.area*lengths[0]*lengths[2]
            if area<=TOLERANCE:
                continue
            classification=joint_class(a,b)
            if {a,b}==GABLE_PAIR:
                assert template.startswith("karna-"), (template,a,b,y)
                assert KARNA_CREST_HEIGHT[0]<=y<=KARNA_CREST_HEIGHT[1], (template,y,shared.bounds)
                assert KARNA_CREST.covers(shared), (template,y,shared.bounds)
                assert area<=KARNA_CREST_MAX_AREA_M2, (template,y,area)
                classification="pipal tip joined to moulded gable rim"
                x0,n0,x1,n1=shared.bounds
                crest.append({"height_above_mount_m":y*lengths[1], "local_y":y,
                              "across_m":[x0*lengths[0],x1*lengths[0]],
                              "outward_m":[-n1*lengths[2],-n0*lengths[2]], "area_m2":area})
            assert classification,(template,a,b,y,area)
            if area>hot.get((a,b),{}).get("peak_area_m2",0.):
                hot[a,b]={"part_a":a,"part_b":b,"classification":classification,"peak_area_m2":area}
    assert bool(crest)==template.startswith("karna-"), (template,crest)
    graph=verify_joints(parts,lengths)
    intended={frozenset((row["a"],row["b"])) for row in graph}
    assert intended<={frozenset(pair) for pair in hot}, intended-{frozenset(pair) for pair in hot}
    return graph, [hot[pair] for pair in sorted(hot)], crest


def pedestal(parts,get,lengths,lip,back):
    sill=parts["niche-pedestal"]
    top=sill.bounds[1,1]
    triangles=sill.triangles[np.all(np.isclose(sill.triangles[:,:,1],top,atol=2e-8,rtol=0),axis=1)]
    cap=union_all([Polygon(tri[:,[0,2]]*[1,-1]) for tri in triangles])
    above=union_all([get(name,top+.00006) for name in parts if name!="niche-pedestal"])
    # Only the supported stone floor within the aperture and behind the lip.
    region=cap.intersection(box(-.12,-lip,.12,-back)).difference(above)
    assert not region.is_empty and region.area>0
    central=[p for p in (getattr(region,"geoms",None) or [region])
             if p.geom_type=="Polygon" and p.bounds[0]<0<p.bounds[2]]
    assert len(central)==1
    x0,n0,x1,n1=central[0].bounds
    area_scale=lengths[0]*lengths[2]
    return {"cap_area_m2":cap.area*area_scale,"usable_support_area_m2":central[0].area*area_scale,
            "support_bounds_width_depth_m":[(x1-x0)*lengths[0],(n1-n0)*lengths[2]],
            "surface_elevation_above_mount_m":top*lengths[1]}


def xy_to_world(shape,matrix):
    affine=[matrix[0,0],-matrix[0,2],matrix[1,0],-matrix[1,2],matrix[0,3],matrix[1,3]]
    return affinity.affine_transform(shape,affine)


def measure_matrix_error(records):
    result={}
    for q in range(1,5):
        angle=(q-1)*np.pi/2
        rot=np.array([[np.cos(angle),-np.sin(angle),0.],[np.sin(angle),np.cos(angle),0.],[0.,0.,1.]])
        swap=rot@np.array([[0,1,0],[1,0,0],[0,0,1]])@rot.T
        for tip in range(2,7):
            a=f"S{q}-{tip}-1"
            b=f"S{q}-{8-tip}-2"
            m,n=records[a]["mount"],records[b]["mount"]
            centre=np.linalg.norm(swap@np.array(m["centre_world_m"])-n["centre_world_m"])
            normal=np.linalg.norm(swap@np.array(m["normal"])-n["normal"])
            width=np.linalg.norm(swap@np.array(m["across"])+n["across"])
            assert max(centre,normal,width)<1e-5,(a,b,centre,normal,width)
            result[f"{a} / {b}"]={"centre_m":centre,"normal":normal,"across":width}
    return result


def interface_group(name):
    for group,prefixes in GROUPS.items():
        if name.startswith(prefixes):
            return group
    return "other_retained"


def bounds_gap(a,b):
    separation=np.maximum(np.maximum(a[0]-b[1],b[0]-a[1]),0.)
    return float(np.linalg.norm(separation))


def examine_interfaces(scene, bay_templates, matrices, template_sections, levels, bounds):
    source_nodes=set(scene.graph.nodes_geometry)
    others=[name for name in sorted(source_nodes) if name!=WALL and not name.startswith((PREFIX,"old_wall_"))]
    context={}
    broadphase={bay:{} for bay in matrices}
    for name in others:
        pose,key=scene.graph[name]
        corner=tm.transform_points(tm.bounds.corners(scene.geometry[key].bounds),Ti@pose)
        extent=np.array([corner.min(axis=0),corner.max(axis=0)])
        group=interface_group(name)
        for bay,bound in bounds.items():
            gap=bounds_gap(bound,extent)
            prior=broadphase[bay].get(group,(np.inf,""))
            if gap<prior[0]:
                broadphase[bay][group]=(gap,name)
        if any(bounds_gap(extent,bound)<.42 for bound in bounds.values()):
            context[name]=(Slice(native_mesh(scene,name)),extent,group)
    plan=build_plan()
    fields=dict(zip([point["id"] for point in plan["rows"] if point["kind"]=="optional embedded nandi"],
                    plan["nandis"],strict=True))
    pairs={pair:np.inf for pair in combinations(sorted(matrices),2)}
    field_min={bay:{} for bay in matrices}
    retained_min={bay:{} for bay in matrices}
    sample_rows=[]
    for y in levels:
        z=next(iter(matrices.values()))[2,3]+y*next(iter(matrices.values()))[2,1]
        slices={}
        for bay,matrix in matrices.items():
            poly=template_sections[bay_templates[bay]][y]
            if not poly.is_empty:
                slices[bay]=xy_to_world(poly,matrix)
        if not slices:
            continue
        best=np.inf
        for (a,sa),(b,sb) in combinations(sorted(slices.items()),2):
            gap=sa.distance(sb)
            assert gap>CLEARANCE_TOL,(a,b,y,gap)
            pairs[a,b]=min(pairs[a,b],gap)
            best=min(best,gap)
        for bay,sa in slices.items():
            quadrant=int(bay[1])
            for name,field in fields.items():
                if int(name[1])!=quadrant:
                    continue
                gap=sa.distance(field)
                assert gap>CLEARANCE_TOL,(bay,name,y,gap)
                field_min[bay][name]=min(field_min[bay].get(name,np.inf),gap)
        for name,(cut,extent,group) in context.items():
            if not extent[0,2]<z<extent[1,2]:
                continue
            stone=stone_cut(cut,z)[0]
            if stone.is_empty:
                continue
            for bay,sa in slices.items():
                if bounds_gap(bounds[bay],extent)>=.42:
                    continue
                overlap=sa.intersection(stone).area
                assert overlap<TOLERANCE,(bay,name,group,z,overlap)
                gap=sa.distance(stone)
                if gap<retained_min[bay].get(group,(np.inf,""))[0]:
                    retained_min[bay][group]=(gap,name)
        if np.isfinite(best):
            sample_rows.append({"height_m":z,"local_height":y,"active_faces":len(slices),
                                "min_revised_pair_gap_m":best})
    assert np.isfinite(list(pairs.values())).all()
    return {"pair_minima_m":{" / ".join(pair):gap for pair,gap in pairs.items()},
            "full_nandi_footprint_minima_m":field_min,"nearest_retained_aabb_lower_bound_m":broadphase,
            "nearby_retained_actual_section_minima_m":retained_min,
            "examined_retained_nodes":len(others),"nearby_retained_section_candidates":len(context),
            "unexpected_retained_intersections":0}, sample_rows


def inspect_export(path,plan,checks,id,variant):
    scene=tm.load(path,force="scene")
    assert abs(scene.extents[1]-plan["heights_m"][id])<.005
    for cardinal in ("east","north","south","west"):
        assert f"gavaksha_jala_{cardinal}" in scene.graph.nodes_geometry
    shell_mesh=native_mesh(scene,WALL)
    parts_map,matrices,roles,measurements,defs,bounds={},{},{},{},{},{}
    normalized_geometry={}
    for bay,item in plan["faces"].items():
        shaft_pose,shaft_key=scene.graph[item["shaft"]]
        matrix,lengths,axes=orient(shaft_pose)
        assert abs(np.linalg.det(axes))>.999999 and axes[:,2]@matrix[:3,3]>0
        starts=PREFIX+bay+"--"
        names=[name for name in scene.graph.nodes_geometry if name.startswith(starts)]
        assert len(names)==13 and not any(name in scene.graph.nodes_geometry for name in item["old_trim_nodes"])
        local={"shaft":scene.geometry[shaft_key]}
        for name in names:
            pose,key=scene.graph[name]
            assert np.linalg.det(pose[:3,:3])>0
            assert np.allclose(pose@REFLECT_X,shaft_pose,rtol=0.,atol=1e-7),(id,variant,name)
            if key not in normalized_geometry:
                normalized_geometry[key]=transformed(scene.geometry[key],REFLECT_X)
            local[name.removeprefix(starts)]=normalized_geometry[key]
        key=item["template"]
        if key not in defs:
            defs[key]=local,lengths,cut_cache(local)
        else:
            assert all(local[part] is defs[key][0][part] for part in local)
        matrix_limits=bounds_for(local)
        bounds[bay]=tm.transform_points(tm.bounds.corners(matrix_limits),matrix)
        bounds[bay]=np.array([bounds[bay].min(axis=0),bounds[bay].max(axis=0)])
        matrices[bay]=matrix
        roles[bay]=item["family"]
        parts_map[bay]=key
        _,usable,_=shaft_face(local["shaft"])
        assert abs(usable*lengths[0]-item["developed_usable_width_m"])<1e-5
        measurements[bay]={"family":item["family"],"template":key,
            "waist_fraction":item["waist_fraction"],"developed_usable_width_m":usable*lengths[0],
            "waist_width_m":item["waist_width_m"],
            "mount":{"centre_world_m":matrix[:3,3].tolist(),"normal":axes[:,2].tolist(),"across":axes[:,0].tolist()}}
    assert list(roles.values()).count("karna")==8 and list(roles.values()).count("pratiratha")==32
    schedule=sorted({y for parts,_,_ in defs.values() for y in section_schedule(parts)})
    templates={}
    curves={}
    for key,(parts,lengths,get) in defs.items():
        graph, contact, crest=test_scheduled_joints(key,parts,get,schedule,lengths)
        templates[key]={"graph":graph,"scheduled_contacts":contact,"karna_pipal_crest_sections":crest}
        curves[key]={y:union_all([get(name,y) for name in parts]) for y in schedule}
    lip,back,_=plan["depth_config"]
    seat_rows=[]
    for bay,matrix in matrices.items():
        local,lengths,get=defs[parts_map[bay]]
        local_shell=transformed(shell_mesh,np.linalg.inv(matrix))
        cavity, _=aperture(local,local_shell,lip,back,lengths)
        contacts=shell_contacts(local,local_shell,lengths)
        wall_cut=Slice(transformed(local_shell,Ti))
        max_scheduled_area=0.
        for y in schedule:
            wall_area=stone_cut(wall_cut,y)[0]
            for name in local:
                shared=get(name,y).intersection(wall_area)
                area=shared.area*lengths[0]*lengths[2]
                if area>TOLERANCE:
                    assert name in contacts and shared.bounds[3]*lengths[2]<=.071,(bay,name,y,area)
                    max_scheduled_area=max(area,max_scheduled_area)
        support=pedestal(local,get,lengths,lip,back)
        measurements[bay].update({"void":cavity,"wall_contacts":contacts,"pedestal_support":support,
                                  "peak_wall_bearing_section_m2":max_scheduled_area})
        seat_rows.append({"export":variant,"hypothesis":id,"bay":bay,"family":roles[bay],
            "cap_area_m2":support["cap_area_m2"],"available_support_m2":support["usable_support_area_m2"],
            "available_width_m":support["support_bounds_width_depth_m"][0],
            "available_depth_m":support["support_bounds_width_depth_m"][1],
            "support_elevation_above_mount_m":support["surface_elevation_above_mount_m"]})
    datum=next(iter(matrices.values()))
    assert all(np.allclose(matrix[2],datum[2],atol=1e-7,rtol=0.) for matrix in matrices.values())
    interfaces,profiles=examine_interfaces(scene,parts_map,matrices,curves,schedule,bounds)
    save_json(checks/f"{variant}-{id}.json",{"height_m":float(scene.extents[1]),"accepted_jala_repeats_per_face":
              plan["jala_repeats_per_face"][id],"verified_bays":40,"mirrors":measure_matrix_error(measurements),
              "components":templates,"bays":measurements,"interfaces":interfaces,"section_level_count":len(schedule)})
    write_csv(checks/f"{variant}-{id}-sections.csv",profiles)
    write_csv(checks/f"{variant}-{id}-pedestals.csv",seat_rows)
    print(variant,id,"40 assemblies",len(schedule),"profile levels",
          min(interfaces["pair_minima_m"].values()),flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("hypothesis",choices=("h1","h2","h3"))
    parser.add_argument("variant",choices=("full","web"),nargs="?")
    parser.add_argument("--input",type=Path,default=GENERATED/"v10.6e-study")
    parser.add_argument("--checks",type=Path,default=ROOT/"geometry/verification/v10.6e")
    args=parser.parse_args()
    args.checks.mkdir(parents=True,exist_ok=True)
    plan=json.loads((args.input/"plan.json").read_text())
    for variant in ([args.variant] if args.variant else ["full","web"]):
        file=args.input/f"{'full' if variant=='full' else 'decoded'}-v10.6e-{args.hypothesis}.glb"
        inspect_export(file,plan,args.checks,args.hypothesis,variant)
