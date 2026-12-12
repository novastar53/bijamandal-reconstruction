"""Independent v10.6d pilasters, measured niche trials and east–north quadrant."""

import argparse
from collections import defaultdict
from hashlib import file_digest
from itertools import combinations
from pathlib import Path

import numpy as np
import trimesh as tm
from scipy.interpolate import RegularGridInterpolator
from shapely import union_all
from shapely.geometry import LineString, Point

from bijamandal_v9_4_first_bhumi import T, Ti
from bijamandal_v9_plan import build_plan
from gavaksha_v10_4 import stone_mesh
from gavaksha_v10_4b import closed, pipal
from jangha_v1 import relief
from kutastambha_v10_3 import Slice
from review_v10_3_quadrant import write_csv
from study_v10_3b_kutastambhas import native_mesh
from study_v10_4_gavaksha import save_json
from study_v10_4b_gavaksha import PIPAL_BOUNDS, build_grid
from study_v10_5_mahanasi import GENERATED, ROOT, export
from study_v10_6a_jangha import BAY, HEIGHTS, WALL, compare_wall_archive, quadrant_view, wall_node
from study_v10_6c_pilasters import (BAYS, PANEL_AXES, QUADRANT_WIDTHS, WAIST, aabb_overlap,
                                     colour, courses, fit_relief, shaft_face, slab, transformed)
from verify_v10_5b_mahanasi import stone_cut

TOLERANCE = 1e-7
DEEP = .011
DEPTH_CONFIGS = {"standard": (.052, .006, 0.), "deeper": (.063, .0028, DEEP)}
LEGACY = {
    "02": "Retain the structural shaft and use its original transform.",
    "03": "Reinterpret the stepped pedestal as the receiving foot.",
    "04": "Reinterpret the moulded capital as a layered cushion and abacus.",
    "05": "Refine the two colonnettes as faceted bases, shafts, bands and necks.",
    "06": "Carry the miniature pavilion function into the two architectural pediment envelopes.",
    "07": "Archive the pointed arch. Its isolated outline does not determine the niche head.",
    "08": "Reinterpret the inner fillet as a splayed reveal with a returned edge.",
    "12": "Replace the upper panel with a continuous fluted shaft facing.",
    "14": "Archive the mask. Its position in this quadrant is conjectural.",
    "16": "Archive the pendent chain. No source fixes a chain at these mounts.",
    "17": "Archive the bell together with its associated chain arrangement.",
    "20": "Reinterpret the continuous bead line as short colonnette bands.",
}


def upper_facing(shaft, role, width_scale, height_scale):
    """A single closed upper shaft facing carries the leaf, belt and fluted register."""
    centre, width, _ = shaft_face(shaft)
    leaf_width = width * QUADRANT_WIDTHS[role]
    leaf_height = leaf_width * width_scale / height_scale * (1.24 if role == "karna" else 1.16)
    gx, gz, depth = build_grid(pipal().layers(), PIPAL_BOUNDS, .038)
    sample = RegularGridInterpolator((gz, gx), depth / depth.max(), bounds_error=False, fill_value=0.)
    x = np.linspace(-.121, .121, 139)
    y = np.linspace(.552, .885, 221)
    xx, yy = np.meshgrid(x, y)
    x0, z0, x1, z1 = PIPAL_BOUNDS
    leaf_x = (xx-centre) / leaf_width * (x1-x0) + (x0+x1)/2
    leaf_z = (yy-WAIST) / leaf_height * (z1-z0) + (z0+z1)/2
    leaf = sample(np.stack([leaf_z, leaf_x], axis=-1))
    # Parallel mouldings continue to the side returns across the same stone.
    profile = np.interp(y, [.552,.559,.570,.581,.597,.608,.618,.719,.730,.740,.751,.764,.848,.859,.867,.879,.885],
                       [.025,.029,.031,.028,.029,.034,.030,.030,.033,.029,.029,.030,.030,.034,.031,.029,.026])
    edge = np.clip(np.abs(xx)/.121, 0, 1)**12
    relief_depth = .039 if role == "karna" else .032
    flute_y = np.interp(yy, [.758,.780,.834,.850],[0.,1.,1.,0.], left=0., right=0.)
    flutes = ((1. + np.cos(xx * np.pi * (5 if role == "karna" else 3)/.112)) / 2)**2
    band = np.maximum(0., 1.-np.abs(yy-.858)/.010) * (.5+.5*np.cos(xx * 292))**2
    front = profile[:, None] - .006*edge + relief_depth*leaf + .006*(1-edge)*flutes*flute_y + .002*band
    model = stone_mesh(x, y, front).apply_transform(PANEL_AXES)
    # Keep backing inside the retained shaft, with no rectangular ornament insert.
    rear = model.vertices[:, 2] < 0
    model.vertices[rear, 2] = .018
    assert model.is_volume and model.body_count == 1
    return colour(model), leaf_width * width_scale, leaf_height * height_scale


def shaped(shape, rear, projection):
    matrix = tm.transformations.rotation_matrix(-np.pi / 2, [1, 0, 0])
    mesh = relief(shape, rear, projection, .0025).apply_transform(matrix)
    assert mesh.is_volume
    return colour(mesh)


def gable(role):
    if role == "karna":
        return closed((-.125,.447), ((-.126,.477),(-.094,.508),(-.071,.516)),
                      ((-.033,.527),(-.027,.550),(0.,.567)),
                      ((.027,.550),(.033,.527),(.071,.516)),
                      ((.094,.508),(.126,.477),(.125,.447)),
                      ((.081,.447),(-.081,.447),(-.125,.447)))
    return closed((-.119,.447), ((-.120,.479),(-.099,.511),(-.074,.531)),
                  ((-.043,.558),(-.021,.562),(0.,.562)),
                  ((.021,.562),(.043,.558),(.074,.531)),
                  ((.099,.511),(.120,.479),(.119,.447)),
                  ((.081,.447),(-.081,.447),(-.119,.447)))


def assembly(shaft, role, mode, lengths):
    lip, back, advance = DEPTH_CONFIGS[mode]
    depth = lambda value: value + advance
    facing, width, height = upper_facing(shaft, role, *lengths[:2])
    karna = role == "karna"
    cap = .069 if karna else .060
    parts = {
        "shaft": shaft,
        "upper-facing": facing,
        "foot": courses([
            (0.,.169,-.025,.067),(.009,.173,-.025,.069),(.017,.165,-.025,.063),(.025,.149,-.025,.048),
            (.035,.145,-.025,.045),(.045,.148,-.025,.049),(.053,.155,-.025,.058),(.059,.157,-.025,.062),
            (.067,.150,-.025,.056),(.077,.139,-.025,.046),(.084,.136,-.025,.042),(.100,.128,-.025,.040)]),
        "capital": courses([
            (.876,.122,-.024,.031),(.888,.126,-.024,.039),(.895,.132,-.024,.043),(.906,.138,-.024,.048),
            (.917,.146,-.024,cap-.008),(.929,.155,-.024,cap),(.942,.153,-.024,cap-.002),
            (.950,.143,-.024,cap-.008),(.958,.153,-.024,cap-.003),(.965,.151,-.024,cap-.003),
            (.974,.164,-.024,cap+.008),(.983,.169,-.024,cap+.008), (1.,.168,-.024,cap+.008)]),
        "niche-pedestal": courses([
            (.108,.116,-.008,.039),(.117,.124,-.008,depth(.054)),(.125,.122,-.008,depth(.059)),
            (.132,.116,-.008,depth(.052)),(.137,.118,-.008,depth(.057)),(.142,.119,-.008,depth(.063)),
            (.149,.116,-.008,depth(.062)),(.158,.112,-.008,depth(.057))]),
        "recess-back": slab(-.114,.114,.127,.564,-.016,back,"recess"),
        "niche-architrave": courses([
            (.423,.113,.014,depth(.052)),(.431,.117,.014,depth(.059)),(.437,.118,.014,depth(.063)),
            (.442,.114,.014,depth(.058)),(.450,.121,.014,depth(.065)),(.458,.122,.014,depth(.065)),
            (.466,.113,.014,depth(.056))]),
    }
    for sign, side in ((-1,"left"),(1,"right")):
        post = sign * (.094 if karna else .096)
        parts[f"colonnette-{side}"] = courses([
            (.144,.020,.010,depth(.062)),(.151,.019,.010,depth(.061)),(.160,.017,.011,depth(.055)),
            (.169,.013,.012,depth(.053)),(.180,.015,.011,depth(.057)),(.188,.014,.011,depth(.056)),
            (.197,.013,.012,depth(.054)),(.252,.012,.012,depth(.054)),(.258,.015,.011,depth(.056)),
            (.265,.013,.012,depth(.054)),(.327,.011,.012,depth(.054)),(.333,.014,.011,depth(.057)),
            (.342,.012,.011,depth(.054)),(.380,.012,.011,depth(.054)),(.389,.015,.011,depth(.055)),
            (.400,.016,.010,depth(.060)),(.408,.017,.010,depth(.062)),(.418,.020,.010,depth(.067)),
            (.430,.018,.010,depth(.065)),(.439,.018,.010,depth(.063))], centre=post)
        parts[f"niche-reveal-{side}"] = courses([
            (.149,.019,-.009,depth(.047)),(.163,.020,-.009,depth(.053)),(.177,.018,-.009,depth(.053)),
            (.378,.017,-.009,depth(.052)),(.405,.019,-.009,depth(.053)),(.433,.021,-.009,depth(.055)),
            (.446,.022,-.009,.042)], centre=sign*.088)
    crown = gable(role)
    parts["pediment-envelope"] = shaped(crown, .014, .033)
    parts["pediment-rim"] = shaped(crown.difference(crown.buffer(-.008)), .044, .026 if karna else .021)
    parts["pediment-relief"] = fit_relief("pipal" if karna else "gavaksha", 0., .098 if karna else .128,
                                         .473,.518 if karna else .525,.043,.068 if karna else .065)
    return parts, lip, back, width, height


def cut_cache(parts):
    slices = {key: Slice(transformed(mesh, Ti)) for key, mesh in parts.items()}
    cache = {}
    def get(name, height):
        key = name, round(height, 10)
        if key not in cache:
            cache[key] = stone_cut(slices[name], height)[0]
        return cache[key]
    return get


def line_span(stone, line):
    axis = (0, line.coords[0][1])
    free = line.difference(stone)
    segments = ([free] if free.geom_type == "LineString" else getattr(free, "geoms", []))
    for segment in segments:
        if segment.geom_type == "LineString" and segment.distance(Point(axis)) < 1e-7:
            left, right = segment.bounds[::2]
            if left > -.124 + 1e-6 and right < .124 - 1e-6:
                return left,right
    return None


def aperture(parts, shell, lip, back, lengths):
    """Integrate the axis-connected air inside the measured mouth and the backing."""
    section = cut_cache(parts | {WALL: shell})
    ys = np.linspace(.143,.439,75)
    ns = np.linspace(back,lip,25)
    midpoint = (ns[:-1]+ns[1:])/2
    name_order = tuple(parts)+(WALL,)
    rows, areas, full_heights, clearance_samples = [], [], [], []
    for y in ys:
        section_stone = union_all([section(name,y) for name in name_order])
        widths = []
        for n in [*midpoint, lip-.00002]:
            span = line_span(section_stone, LineString([(-.124,-n),(.124,-n)]))
            widths.append(0. if span is None else (span[1]-span[0])*lengths[0])
        if widths[-1] > 1e-5:
            full_heights.append(y)
        for position in range(len(widths)-1,0,-1):
            if widths[position] <= 1e-5:
                widths[:position] = [0.]*position
                break
        area = sum(widths[:-1])*(ns[1]-ns[0])*lengths[2]
        areas.append(area)
        # At 60% of apparent opening width, sample actual stone intrusion through the air.
        depths = []
        for x in np.linspace(-.30,.30,7)*widths[-1]/lengths[0]:
            ray = LineString([(x,-lip),(x,-back)])
            air = ray.difference(section_stone)
            ends = [air] if air.geom_type == "LineString" else getattr(air,"geoms",[])
            depths.append(max([p.length for p in ends if p.geom_type == "LineString"
                               and p.distance(Point(x,-lip)) < 1e-6], default=0.)*lengths[2])
        if .178 <= y <= .400 and widths[-1] > 0:
            clearance_samples.append((min(widths),min(depths)))
        rows.append({"y_local": y, "height_above_bay_base_m": y*lengths[1],
                     "mouth_width_m": widths[-1], "min_width_through_depth_m": min(widths),
                     "max_width_through_depth_m": max(widths), "row_air_area_m2": area,
                     "min_depth_middle_60pct_m": min(depths), "max_depth_middle_60pct_m": max(depths)})
    assert full_heights and len(clearance_samples) > 40
    # A centered clearance prism with 10 mm working clearance on each side,
    # and 10 mm above each face of the chosen lower and upper service planes.
    width = min(item[0] for item in clearance_samples)*.60 - .02
    depth = min(item[1] for item in clearance_samples)-.02
    height = (.400-.178)*lengths[1]-.02
    assert width > 0 and depth > 0
    active = [row["mouth_width_m"] for row in rows if row["mouth_width_m"] > 1e-5]
    return {"sampled_mouth_height_m": (max(full_heights)-min(full_heights))*lengths[1],
            "mouth_width_range_m": [min(active), max(active)], "axis_connected_void_m3":
             float(np.trapezoid(areas, ys)*lengths[1]), "working_prism_m": [width,height,depth],
            "working_prism_volume_m3": width*height*depth, "section_rows":len(rows),
            "depth_stations":len(midpoint), "depth_rays_per_section":7}, rows


def joint_class(a, b):
    pieces = set((a,b))
    a_family, b_family = (part.removesuffix("-left").removesuffix("-right") for part in (a,b))
    families = {a_family,b_family}
    shaft_seats = {"capital","foot","upper-facing","recess-back","niche-pedestal",
                   "niche-reveal","niche-architrave","colonnette","pediment-envelope"}
    if "shaft" in families and families & shaft_seats:
        return "shaft bearing or side return"
    if pieces == {"capital","upper-facing"}:
        return "upper facing below capital"
    if "pediment-envelope" in pieces and pieces <= {"pediment-envelope","pediment-rim","pediment-relief"}:
        return "carved gable on seated envelope"
    if ("pediment-envelope" in pieces and pieces & {"upper-facing","niche-architrave"}) or pieces == {"pediment-rim","niche-architrave"}:
        return "gable receiving seat"
    if "niche-pedestal" in pieces and families & {"recess-back","niche-reveal","colonnette"}:
        return "sill and upright bearing"
    if "niche-architrave" in pieces and families & {"niche-reveal","colonnette"}:
        return "upright head bearing"
    if families == {"niche-reveal","colonnette"} and a.rsplit("-",1)[-1] == b.rsplit("-",1)[-1]:
        return "same-side splayed jamb"
    if families in ({"recess-back","niche-reveal"},{"colonnette","upper-facing"},
                    {"pediment-envelope","niche-reveal"}):
        return "reveal or upright return"
    return None


def verify_joints(parts, lengths):
    get = cut_cache(parts)
    joints, unexpected = [], []
    graph = defaultdict(set)
    for (a, ma), (b, mb) in combinations(parts.items(),2):
        low = max(ma.bounds[0,1],mb.bounds[0,1])
        high = min(ma.bounds[1,1],mb.bounds[1,1])
        if not aabb_overlap(ma.bounds,mb.bounds):
            continue
        peak = max(get(a,y).intersection(get(b,y)).area for y in np.linspace(low,high,15)[1:-1])
        peak *= lengths[0]*lengths[2]
        if peak <= TOLERANCE:
            continue
        classification = joint_class(a,b)
        row = {"a":a, "b":b, "classification":classification, "peak_section_m2":peak}
        if classification:
            joints.append(row)
            graph[a].add(b)
            graph[b].add(a)
        else:
            unexpected.append(row)
    assert not unexpected, unexpected
    reached, pending = set(), ["shaft"]
    while pending:
        item = pending.pop()
        if item in reached:
            continue
        reached.add(item)
        pending.extend(graph[item]-reached)
    assert reached == parts.keys(), set(parts)-reached
    assert all(mesh.is_volume and mesh.body_count == 1 for mesh in parts.values())
    return joints


def bounds_for(parts):
    return np.array([np.min([mesh.bounds[0] for mesh in parts.values()], axis=0),
                     np.max([mesh.bounds[1] for mesh in parts.values()], axis=0)])


def shell_contacts(parts, shell, lengths):
    # Foot and capital share the inherited seating zone; jambs and backing return
    # to the outer wall. The colonnette, arch head and ornament should stay forward.
    intended = {"shaft":"inherited shaft bearing","foot":"lower course bedding","capital":"upper course bedding",
                "niche-pedestal":"sill bedding","recess-back":"backing seal",
                "niche-reveal-left":"left reveal return","niche-reveal-right":"right reveal return"}
    get = cut_cache(parts | {WALL:shell})
    contacts = {}
    for name, mesh in parts.items():
        low,high = mesh.bounds[:,1]
        max_area = 0.
        deepest = 0.
        for height in np.linspace(low,high,21)[1:-1]:
            overlap = get(name,height).intersection(get(WALL,height))
            if not overlap.is_empty:
                max_area = max(max_area, overlap.area*lengths[0]*lengths[2])
                deepest = max(deepest,overlap.bounds[3]*lengths[2])
        if max_area > TOLERANCE:
            assert name in intended and deepest <= .071, (name,max_area,deepest)
            contacts[name] = {"classification":intended[name],
                              "peak_section_m2":max_area, "max_rear_of_zero_plane_m":deepest}
    return contacts


def orient(pose):
    world = Ti @ pose
    lengths = np.linalg.norm(world[:3,:3],axis=0)
    axes = world[:3,:3] / lengths
    return world,lengths,axes


def make_quadrant_checks(bays, retained, anchors, *, levels=61):
    part_curves = {bay:{key:Slice(mesh) for key,mesh in meshes.items()} for bay,meshes in bays.items()}
    frames = {name:Slice(mesh) for name,mesh in retained.items()}
    pair_gaps = {pair:np.inf for pair in combinations(bays,2)}
    frame_gaps = {bay:{} for bay in bays}
    field_gaps = {bay:{key:np.inf for key in anchors} for bay in bays}
    max_overlaps = {}
    low, high = bounds_for(next(iter(bays.values())))[:,2]
    samples = list(np.linspace(low+.001,high-.001,levels))
    # Include every component's interior bounds; uniform wall sampling alone
    # would skip short bed courses and short pediment edges.
    for meshes in bays.values():
        for mesh in meshes.values():
            short_low,short_high = mesh.bounds[:,2]
            samples.append(round((short_low+short_high)/2, 6))
    samples = sorted(set(samples))
    for z in samples:
        stone = {bay:union_all([stone_cut(cut,z)[0] for cut in cuts.values()])
                 for bay,cuts in part_curves.items()}
        active = {bay:section for bay,section in stone.items() if not section.is_empty}
        for (a, sa),(b,sb) in combinations(active.items(),2):
            pair = (a,b)
            pair_gaps[pair] = min(pair_gaps[pair],sa.distance(sb))
            area = sa.intersection(sb).area
            if area > TOLERANCE:
                max_overlaps[pair] = max(area,max_overlaps.get(pair,0.))
        retained_cuts = {name:stone_cut(cut,z)[0] for name,cut in frames.items()}
        for bay,item in active.items():
            for name, section in retained_cuts.items():
                if section.is_empty:
                    continue
                gap = item.distance(section)
                frame_gaps[bay][name] = min(gap,frame_gaps[bay].get(name,np.inf))
                area = item.intersection(section).area
                if area > TOLERANCE:
                    max_overlaps[(bay,name)] = max(area,max_overlaps.get((bay,name),0.))
            for name, field in anchors.items():
                field_gaps[bay][name] = min(field_gaps[bay][name],item.distance(field))
                assert not item.intersects(field), (bay,name,z)
    assert not max_overlaps, max_overlaps
    assert min(pair_gaps.values()) > .001
    return {"horizontal_levels":len(samples),
            "revised_pair_clearance_m":{" / ".join(pair):gap for pair,gap in pair_gaps.items()},
            "bhadra_clearance_m":{bay:dict(sorted(gaps.items(),key=lambda pair:pair[1])[:2])
                                  for bay,gaps in frame_gaps.items()},
            "nandi_plan_footprint_clearance_m":field_gaps,"unexpected_overlap_m2":{}}


def mirrored_faces(records):
    result = {}
    reflection = np.array([[0,1,0],[1,0,0],[0,0,1]])
    for row in (2,3,4,5,6):
        a, b = f"S1-{row}-1",f"S1-{8-row}-2"
        na = np.array(records[a]["outward_normal"])
        nb = np.array(records[b]["outward_normal"])
        pa = np.array(records[a]["shaft_centre_m"])
        pb = np.array(records[b]["shaft_centre_m"])
        ta = np.array(records[a]["width_axis"])
        tb = np.array(records[b]["width_axis"])
        error = np.linalg.norm(reflection@pa-pb)
        assert error < 1e-5 and np.linalg.norm(reflection@na-nb) < 1e-5
        assert np.linalg.norm(reflection@ta+tb) < 1e-5
        result[f"{a} / {b}"] = {"reflected_centre_error_m":error,
                                 "normal_error":np.linalg.norm(reflection@na-nb),
                                 "across_axis_reverses":True}
    return result


def roundtrip(folder, old, new, role_of, expected_contacts, parts_local):
    retained = tm.load(folder/"quadrant-retained.glb",force="scene")
    scene = tm.load(folder/"quadrant-v106d.glb",force="scene")
    before, after = set(retained.graph.nodes_geometry),set(scene.graph.nodes_geometry)
    assert before == old.keys() and after == new.keys()
    for name in before & after:
        ma, ka = retained.graph[name]
        mb, kb = scene.graph[name]
        assert np.array_equal(ma,mb)
        a,b = retained.geometry[ka],scene.geometry[kb]
        assert np.array_equal(a.vertices,b.vertices) and np.array_equal(a.faces,b.faces)
    rebuilt = defaultdict(dict)
    for name in sorted(after-before):
        base, part = name.split("--",1)
        bay = base.removeprefix("v10.6d-")
        mesh = native_mesh(scene,name)
        assert mesh.is_volume and mesh.body_count == 1, name
        assert np.allclose(mesh.bounds,new[name].bounds,atol=3e-6,rtol=0.)
        rebuilt[bay][part] = mesh
    for bay in role_of:
        world,lengths = parts_local[bay]
        shaft_name = f"old_wall_{bay}_02_pilaster_shaft"
        local = {part:transformed(mesh,np.linalg.inv(world)) for part,mesh in rebuilt[bay].items()}
        rebuilt[bay]["shaft"] = native_mesh(scene,shaft_name)
        local["shaft"] = transformed(rebuilt[bay]["shaft"],np.linalg.inv(world))
        rebuilt_contacts = verify_joints(local,lengths)
        assert {frozenset((row["a"],row["b"])) for row in rebuilt_contacts} == expected_contacts[bay]
    report = {"preserved_nodes":len(before & after),"archived_trim_replaced":len(before-after),
              "new_closed_nodes":len(after-before),"exported_contact_graphs_unchanged":True,
              "maximum_allowed_roundtrip_bounds_delta_m":3e-6}
    return report, rebuilt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archives",type=Path,default=GENERATED/"v10.5d-study")
    parser.add_argument("--previous",type=Path,default=GENERATED/"v10.6c-study")
    parser.add_argument("--output",type=Path,default=GENERATED/"v10.6d-study")
    parser.add_argument("--checks",type=Path,default=ROOT/"geometry/verification/v10.6d")
    args = parser.parse_args()
    for path in (args.output,args.checks):
        path.mkdir(parents=True,exist_ok=True)
    def load(index):
        return tm.load(args.archives/f"bijamandal_v10_5d-h{index}.glb",force="scene")
    base = load(1)
    names = {name for name in base.graph.nodes_geometry if wall_node(name)}
    for i,height in enumerate(HEIGHTS,1):
        scene = base if i==1 else load(i)
        assert abs(scene.extents[1]-height)<.005
        compare_wall_archive(base,scene,names)
    wall = {name:native_mesh(base,name) for name in sorted(names)}
    original = quadrant_view(wall)
    edited = original.copy()
    ids = sorted({match[1] for name in original if (match:=BAY.fullmatch(name))})
    assert ids == [f"S1-{row}-{side}" for row in range(2,7) for side in range(1,3)]
    roles = {bay:"karna" if bay.split("-")[1]=="4" else "pratiratha" for bay in ids}
    legacy_rows, aperture_rows = [], []
    records, references, trial_contacts, selected_pairs = {}, {}, {}, {}
    views, matrices = {}, {}
    archives75 = {}
    for role, bay in BAYS.items():
        for filename in (f"{role}-75.glb",):
            path = args.previous/filename
            with path.open("rb") as source:
                archives75[role] = file_digest(source,"sha256").hexdigest()
            archived = args.output/f"archived-v106c-{filename}"
            if not archived.exists():
                archived.write_bytes(path.read_bytes())
            assert archived.read_bytes()==path.read_bytes()
    for bay in ids:
        role = roles[bay]
        shaft_name = f"old_wall_{bay}_02_pilaster_shaft"
        pose, key = base.graph[shaft_name]
        shaft = base.geometry[key]
        matrix,lengths,axis = orient(pose)
        matrices[bay] = matrix,lengths
        assert abs(np.linalg.det(axis)) > .999 and axis[:,2] @ matrix[:3,3]>0
        section_shell = transformed(wall[WALL],np.linalg.inv(matrix))
        before = {name:base.geometry[base.graph[name][1]] for name in original if name.startswith(f"old_wall_{bay}_")}
        old_extent = bounds_for(before)
        for name,mesh in before.items():
            number = BAY.fullmatch(name)[2]
            legacy_rows.append({"bay":bay,"node":name,"triangles":len(mesh.faces),
                                "min_local_height":mesh.bounds[0,1],"max_local_height":mesh.bounds[1,1],
                                "disposition":LEGACY[number]})
            if name != shaft_name:
                edited.pop(name)
        records[bay] = {"role":role,"width_fraction":QUADRANT_WIDTHS[role],
                        "outward_normal":axis[:,2].tolist(),"shaft_centre_m":matrix[:3,3].tolist(),
                        "width_axis":axis[:,0].tolist(),"trials":{}}
        for mode in DEPTH_CONFIGS:
            cache_key = role,mode,round(lengths[0],8)
            # Adjacent faces can have different developed widths. Preserve the
            # selected leaf fraction and aspect ratio on each actual shaft.
            if cache_key not in references:
                parts,lip,back,width,height = assembly(shaft,role,mode,lengths)
                joints = verify_joints(parts,lengths)
                references[cache_key] = (parts,lip,back,width,height,joints)
                print("template",role,mode,f"width scale {lengths[0]:.6f}",flush=True)
            parts,lip,back,width,height,joints = references[cache_key]
            trial_contacts[f"{bay}-{mode}"] = joints
            # Verify on the actual archived shaft and shell of this individual face.
            parts = parts | {"shaft":shaft}
            extent = bounds_for(parts)
            assert np.all(extent[0]>=old_extent[0]-1e-6) and np.all(extent[1]<=old_extent[1]+1e-6)
            floor = transformed(parts["recess-back"],matrix)
            assert floor.bounds[0,2] > original[WALL].bounds[0,2]
            measured, rows = aperture(parts,section_shell,lip,back,lengths)
            is_local = bay == BAYS[role]
            for row in rows:
                aperture_rows.append({"bay":bay,"family":role,"trial":mode,**row})
            shell_result = shell_contacts(parts,section_shell,lengths)
            records[bay]["trials"][mode] = measured | {"leaf_width_m":width,"leaf_height_m":height,
                                                       "within_inherited_bay_envelope":True,
                                                       "shell_contacts":shell_result}
            if is_local:
                export({part:transformed(mesh,matrix) for part,mesh in parts.items()},
                       args.output/f"{role}-{mode}.glb",T)
            if mode=="deeper":
                candidate = {part:transformed(mesh,matrix) for part,mesh in parts.items()}
                edited.update({f"v10.6d-{bay}--{part}":mesh for part,mesh in candidate.items() if part!="shaft"})
                selected_pairs[bay] = {frozenset((row["a"],row["b"])) for row in joints}
            if is_local:
                views[role] = {"centre":(T @ matrix @ [0,.50,.025,1.])[:3].tolist(),
                               "across":(T[:3,:3] @ axis[:,0]).tolist(),
                               "normal":(T[:3,:3] @ axis[:,2]).tolist()}
        print(bay,role,"recess verified",flush=True)
    plan = build_plan()
    labels = [point["id"] for point in plan["rows"]
              if point["kind"]=="optional embedded nandi" and 0<=point["angle_deg"]<=90]
    anchors = dict(zip(labels,plan["nandis"][:4],strict=True))
    bhadras = {name:mesh for name,mesh in wall.items() if name.startswith("bhadra_") and name in original}
    export(original,args.output/"quadrant-retained.glb",T)
    export(edited,args.output/"quadrant-v106d.glb",T)
    save_json(args.output/"views.json",views)
    results, rebuilt = roundtrip(args.output,original,edited,roles,selected_pairs,matrices)
    interfaces = make_quadrant_checks(rebuilt,bhadras,anchors)
    actual_recess_error = {}
    lip, back, _ = DEPTH_CONFIGS["deeper"]
    for bay, meshes in rebuilt.items():
        world, lengths = matrices[bay]
        inverse = np.linalg.inv(world)
        local = {name:transformed(mesh,inverse) for name,mesh in meshes.items()}
        shell = transformed(wall[WALL],inverse)
        actual, _ = aperture(local,shell,lip,back,lengths)
        shell_contacts(local,shell,lengths)
        error = abs(actual["axis_connected_void_m3"]-records[bay]["trials"]["deeper"]["axis_connected_void_m3"])
        assert error < .0005, (bay,error)
        actual_recess_error[bay] = error
    results["recess_volume_absolute_delta_m3"] = actual_recess_error
    save_json(args.checks/"checks.json",{
        "archive_unchanged_wall_nodes":len(names),"retained_heights_m":HEIGHTS,
        "isolated_internal_contacts":trial_contacts,"integrated_configuration":"deeper",
        "bays":records,"mirrored_faces":mirrored_faces(records),"quadrant_interfaces":interfaces,
        "actual_glb_roundtrip":results,"archived_75_percent_shas":archives75,
    })
    write_csv(args.checks/"aperture-sections.csv",aperture_rows)
    write_csv(args.checks/"legacy-component-disposition.csv",legacy_rows)
    print(results,flush=True)


if __name__=="__main__":
    main()
