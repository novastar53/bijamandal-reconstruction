"""Refine and measure one west devakoṣṭha against the retained v10.8d H1 geometry."""
import argparse
from collections import defaultdict
from hashlib import file_digest
from itertools import combinations
import json
from pathlib import Path

import numpy as np
from scipy.interpolate import RegularGridInterpolator
from shapely import union_all
from shapely.geometry import LineString, Point, box
import trimesh as tm

from bijamandal_v9_4_first_bhumi import T, caploft
from gavaksha_v10_4 import stone_mesh
from gavaksha_v10_4b import pipal
from kutastambha_v10_3 import Slice
from study_v10_4b_gavaksha import PIPAL_BOUNDS, build_grid
from study_v10_8a_first_bhumi import placed_mesh
from study_v10_9a_cardinal import REVISED, WEST_TO_SOUTH, part
from verify_v10_5b_mahanasi import stone_cut

ROOT = Path(__file__).resolve().parents[1]
REMOVED = tuple(f'bhadra_{name}_3' for name in REVISED)
CORE = ('access_wall_shell_openings', 'bhadra_niche_backing_3')
MOUTH = 18.224
BED = 17.481
LINER = 18.013
VERTEX_TOL = 3e-6
AREA_TOL = 3e-7
STONE = (176, 140, 109)
EDGE = (193, 155, 117)
SHADE = (157, 122, 95)


def mesh_sha(path):
    with path.open('rb') as stream:
        return file_digest(stream, 'sha256').hexdigest()


def west_mesh(scene, name):
    return placed_mesh(scene, name).apply_transform(WEST_TO_SOUTH)


def course(profile, datum, rear=BED, centre=0., color=STONE):
    z, width, front = np.asarray(profile).T
    rings = [[(centre-w, -f), (centre+w, -f), (centre+w, -rear), (centre-w, -rear)]
             for w, f in zip(width, front)]
    return caploft(rings, datum+z, color)


def jamb(sign, datum, length):
    # Each reveal splays from a 2.10 m back to about 2.43 m at the lip.
    layers = ((0., 1.082, 1.176), (.055, 1.055, 1.206), (.14, 1.061, 1.216),
              (.23, 1.050, 1.219), (.77, 1.050, 1.219), (.84, 1.056, 1.212),
              (.94, 1.049, 1.204), (1., 1.067, 1.184))
    rings = []
    for _, inner, lip in layers:
        polygon = np.array([(inner, -17.514), (1.396, -17.514), (1.396, -18.244),
                            (lip+.048, -18.244), (lip, -18.232), (lip-.026, -18.205),
                            (inner+.019, -18.058), (inner, -18.015)])
        polygon[:, 0] *= sign
        rings.append(polygon if sign < 0 else polygon[::-1])
    return caploft(rings, [datum+t*length for t, *_ in layers], STONE)


def facing(centre, z0, z1):
    width, height, depth = .214, z1-z0, .022
    x = np.linspace(-width/2, width/2, 93)
    z = np.linspace(0., height, 249)
    u, v = np.meshgrid(x, z)
    gx, gz, leaf = build_grid(pipal().layers(), PIPAL_BOUNDS, .040)
    sampler = RegularGridInterpolator((gz, gx), leaf / leaf.max(), bounds_error=False, fill_value=0.)
    canopy = sampler(np.stack(((v-height*.41)/.255*5.55+2.775, u/.149*4.48), axis=-1))
    edge = np.clip(np.abs(u)/(width/2),0,1)**12
    waists = np.interp(v, [0., .11, .20, height*.32, height*.55, height*.63, height-.13, height],
                       [0., 1., 1., 0., 0., 1., 1., 0.])
    flutes = (.5+.5*np.cos(u*np.pi*7/(width/2)))**2 * waists
    belt = np.maximum(0.,1.-np.abs(v-height*.585)/.060) * (.5+.5*np.cos(u*138))**2
    # The waist relief and flutes grow from the same backing. No floating plaque.
    front = .024 - .009*edge + depth*canopy + .013*flutes + .008*belt
    stone = stone_mesh(x, z, front)
    stone.vertices[stone.vertices[:,1]<0,1] = -.019
    stone.apply_transform(np.diag([1.,-1.,1.,1.]))
    stone.vertices[:, 0] += centre
    stone.vertices[:, 1] -= 18.157
    stone.vertices[:, 2] += z0
    stone.visual.face_colors = (*EDGE, 255)
    return stone


def beaded_frieze(half_width, z0):
    x = np.linspace(-half_width, half_width, 255)
    z = np.linspace(0., .110, 27)
    u, v = np.meshgrid(x, z)
    loops = np.exp(-((v-.058-.022*np.cos(34*u))/.015)**2)
    beads = (.5+.5*np.cos(u*68+np.pi))**5 * np.exp(-((v-.054)/.031)**2)
    scale = (1-np.clip(np.abs(u)/half_width,0,1)**14)
    stone = stone_mesh(x,z,.014 + (.018*loops+.012*beads)*scale)
    stone.vertices[stone.vertices[:,1]<0,1] = -.018
    stone.apply_transform(np.diag([1.,-1.,1.,1.]))
    stone.vertices[:, 1] -= 18.205
    stone.vertices[:, 2] += z0
    stone.visual.face_colors = (*EDGE, 255)
    return stone


def build(limits):
    z0,z1 = limits[:, 2]
    sill, spring = z0+.474, z1-.493
    items = {
        'pedestal': course(((0.,1.658,17.996),(.047,1.713,18.082),(.090,1.736,18.185),
                           (.115,1.733,18.204),(.147,1.647,18.088),(.192,1.614,18.076),
                           (.229,1.633,18.118),(.265,1.681,18.172),(.306,1.693,18.219),
                           (.350,1.673,18.199),(.380,1.708,18.245),(.420,1.733,18.266),
                           (.474,1.733,18.266)), z0, color=EDGE),
        'lining': part(box(-1.421,sill-.032,1.421,spring+.025),17.54,LINER,SHADE),
        'receiving-courses': course(((0.,1.639,18.218),(.045,1.661,18.239),(.089,1.699,18.258),
                                     (.137,1.677,18.228),(.179,1.647,18.226),(.305,1.647,18.226),
                                     (.336,1.687,18.252),(.385,1.712,18.263),(.428,1.722,18.272),
                                     (.493,1.722,18.272)), spring),
        'receiving-frieze': beaded_frieze(1.55, spring+.186),
    }
    for sign, side in ((-1,'left'),(1,'right')):
        items[f'{side}-jamb'] = jamb(sign, sill-.029, spring-sill+.056)
        centre = sign * 1.507
        length = spring-sill
        shaft = ((0.,.220,18.228),(.055,.233,18.258),(.102,.207,18.237),
                 (.156,.169,18.183),(.219,.155,18.175),(.296,.135,18.173),
                 (length-.362,.122,18.170),(length-.305,.136,18.187),
                 (length-.251,.151,18.214),(length-.191,.186,18.242),
                 (length-.132,.207,18.263),(length-.041,.232,18.263),
                 (length+.030,.232,18.263))
        items[f'{side}-pilaster'] = course(shaft,sill-.028,centre=centre)
        items[f'{side}-fluted-facing'] = facing(centre, sill+.315, spring-.417)
    assert all(mesh.is_volume and mesh.body_count == 1 for mesh in items.values())
    extents = tm.util.concatenate(list(items.values())).bounds
    assert np.all(extents[0] >= limits[0]-VERTEX_TOL)
    assert np.all(extents[1] <= limits[1]+VERTEX_TOL)
    return items, sill, spring


def sections(meshes):
    slices = {name: Slice(mesh) for name, mesh in meshes.items()}
    cache = {}

    def at(name, z):
        key = name, float(z)
        if key not in cache:
            cache[key] = stone_cut(slices[name], z)[0]
        return cache[key]

    return at


def overlaps(bounds_a, bounds_b):
    return bool(np.all(np.minimum(bounds_a[1], bounds_b[1]) -
                       np.maximum(bounds_a[0], bounds_b[0]) > VERTEX_TOL))


def retained(scene, limits):
    # Broad phase checks every retained placement. Only the local field varies.
    rows = {}
    for name in scene.graph.nodes_geometry:
        if name in REMOVED:
            continue
        transform, geometry = scene.graph[name]
        world = tm.transform_points(tm.bounds.corners(scene.geometry[geometry].bounds),
                                        WEST_TO_SOUTH @ np.linalg.inv(T) @ transform)
        bounds = np.array([world.min(axis=0), world.max(axis=0)])
        if overlaps(bounds,limits):
            rows[name] = west_mesh(scene,name)
        elif name in ('cornice','mahanasi_v10_5d_west','mahanasi_seat_2','gavaksha_jala_west','lata_spine_2'):
            # These interfaces are measured even when AABB alone separates them.
            rows[name] = west_mesh(scene,name)
    assert set(CORE).issubset(rows)
    return rows


def breakpoints(mesh):
    return np.unique(np.round(mesh.vertices[:,2], 6))


def intervals(a, b):
    start, end = max(a.bounds[0,2], b.bounds[0,2]), min(a.bounds[1,2], b.bounds[1,2])
    events = np.unique(np.r_[start, end, breakpoints(a), breakpoints(b)])
    events = events[(events >= start) & (events <= end)]
    for lo, hi in zip(events[:-1], events[1:]):
        if hi-lo > 2e-6:
            yield (lo+hi)/2, hi-lo


def contacts(items, fixed, local_at, fixed_at):
    # Keyed by actual adjoining members, with explicitly allowed categories.
    expected = {
        frozenset((member, edge)): 'rebated stone bed'
        for member in ('lining','left-jamb','right-jamb','left-pilaster','right-pilaster')
        for edge in ('pedestal','receiving-courses')
    }
    expected[frozenset(('receiving-courses','receiving-frieze'))] = 'applied carving bed'
    for side in ('left','right'):
        expected[frozenset((f'{side}-pilaster',f'{side}-fluted-facing'))] = 'carved facing bed'
        expected[frozenset((f'{side}-jamb',f'{side}-pilaster'))] = 'side rebate'
        expected[frozenset((f'{side}-jamb','lining'))] = 'rear reveal return'
        expected[frozenset((f'{side}-pilaster','lining'))] = 'rear pilaster return'

    def intersect(name, a, other, b, outer_at):
        maximum, volume, peak, active = 0., 0., None, []
        for z, h in intervals(a,b):
            shared = local_at(name,z).intersection(outer_at(other,z))
            area = shared.area
            if area > maximum:
                maximum = area
                peak = {'height_m':z,'xy_bounds_m':list(shared.bounds)}
            if area > AREA_TOL:
                active.extend((z-h/2,z+h/2))
            volume += area*h
        return maximum,volume,peak,[min(active),max(active)] if active else None

    internal = []
    for (name,a),(other,b) in combinations(items.items(),2):
        if not overlaps(a.bounds,b.bounds):
            continue
        area, volume, peak, height_range = intersect(name,a,other,b,local_at)
        category = expected.get(frozenset((name,other)))
        assert area <= AREA_TOL or category, (name,other,area,volume)
        if area > AREA_TOL:
            internal.append({'a':name,'b':other,'class':category,'max_m2':area,'integrated_m3':volume,
                             'sampled_height_m':height_range,'peak_section':peak})

    connections = defaultdict(set)
    host = []
    for name,a in items.items():
        for other,b in fixed.items():
            if not overlaps(a.bounds,b.bounds):
                continue
            area, volume, peak, height_range = intersect(name,a,other,b,fixed_at)
            assert area <= AREA_TOL or other in CORE, (name,other,area,volume)
            if area > AREA_TOL:
                host.append({'a':name,'b':other,'class':'rear bearing in retained field',
                             'max_m2':area,'integrated_m3':volume,
                             'sampled_height_m':height_range,'peak_section':peak})
    for row in internal + host:
        a,b=row['a'],row['b']
        connections[a].add(b)
        connections[b].add(a)
    reached, pending = set(),list(CORE)
    while pending:
        name = pending.pop()
        if name not in reached:
            reached.add(name)
            pending.extend(connections[name]-reached)
    assert all(key in reached for key in items)
    return internal,host


def air_report(items, fixed, local_at, fixed_at, sill, head):
    core_box = box(-1.50,-MOUTH,1.50,-17.70)
    domain = LineString([(0.,-MOUTH),(0.,-18.30)])
    field = (sill,head)

    def row(z):
        stone = union_all([local_at(key,z) for key in items] + [fixed_at(key,z) for key in CORE],grid_size=1e-8)
        air = core_box.difference(stone)
        parts = list(air.geoms) if hasattr(air,'geoms') else [air]
        connected = next((p for p in parts if p.distance(Point(0.,-MOUTH)) < 4e-7),None)
        assert connected is not None and connected.area > 0, z
        line = LineString([(-1.5,-MOUTH),(1.5,-MOUTH)])
        mouth_width = connected.intersection(line).length
        anchor = LineString([(0.,-MOUTH),(0.,-17.70)])
        depth = connected.intersection(anchor).length
        assert domain.intersection(stone).length <= VERTEX_TOL
        return connected,mouth_width,depth

    sample = np.linspace(sill+4e-6, head-4e-6, 161)
    coarse = [row(z) for z in sample]
    events = np.unique(np.concatenate([breakpoints(mesh) for mesh in
                                       [*items.values(),*(fixed[name] for name in CORE)]]))
    events = events[(events>sill+3e-5)&(events<head-3e-5)]
    fine_z = np.unique(np.r_[sample,(sample[:-1]+sample[1:])/2,events-1e-5,events+1e-5])
    fine = [row(z) for z in fine_z]
    coarse_volume = float(np.trapezoid([a.area for a,*_ in coarse], sample))
    volume = float(np.trapezoid([a.area for a,*_ in fine], fine_z))
    half = 1.035
    service_depth = .189
    working = box(-half,-MOUTH+.000001, half,-MOUTH+service_depth)
    prism_intrusion = max(working.difference(region).area for region,_,_ in fine)
    assert prism_intrusion < 8e-7, prism_intrusion
    assert abs(volume-coarse_volume) < .004
    series = [{'z_m':float(z),'area_m2':float(a.area),'mouth_width_m':float(w),'axis_depth_m':float(d)}
              for z,(a,w,d) in zip(fine_z,fine)]
    profiles = []
    for z in (sill+.04,(head+sill)/2,head-.045):
        solid = {
            name: at(name,z).intersection(box(-1.80,-18.30,1.80,-17.48)).__geo_interface__
            for meshes,at in ((items,local_at),(dict.fromkeys(CORE),fixed_at)) for name in meshes
        }
        profiles.append({'z_m':z,'connected_air':row(z)[0].__geo_interface__,'section_stone':solid})
    return {'opening_z_m':list(field), 'clear_height_m':head-sill,
            'mouth_reference_outward_m':MOUTH,
            'mouth_width_range_m':[min(v[1] for v in fine),max(v[1] for v in fine)],
            'axis_depth_range_m':[min(v[2] for v in fine),max(v[2] for v in fine)],
            'connected_air_volume_m3':volume, 'coarser_integral_m3':coarse_volume,
            'volume_resolution_delta_m3':abs(volume-coarse_volume),
            'clear_prism_xyz_m':[2*half,service_depth,head-sill],
            'maximum_test_prism_obstruction_m2':prism_intrusion,
            'sections_checked':len(series), 'sections':series,'outline_examples':profiles}


def axial_profiles(items, fixed):
    # Section coordinates are outward radius and elevation. A small edge
    # offset avoids slicing directly along coincident symmetrical edges.
    axis = np.array([[0.,-1.,0.,0.],[0.,0.,1.,0.],[1.,0.,0.,0.],[0.,0.,0.,1.]])
    frame = box(17.44,15.94,18.32,20.12)
    records = {}
    for meshes,keys in ((fixed,(*CORE,'cornice')),(items,items.keys())):
        for name in keys:
            section = Slice(meshes[name].copy().apply_transform(axis))
            records[name] = stone_cut(section,0.0001)[0].intersection(frame).__geo_interface__
    return records


def verify(scene, items, limits, sill, head):
    fixed = retained(scene,limits)
    local_at,fixed_at = sections(items),sections(fixed)
    internal,host = contacts(items,fixed,local_at,fixed_at)
    air = air_report(items,fixed,local_at,fixed_at,sill,head)
    # The projecting sill has a continuous rear bed. The free outer moulding
    # is a measured overhang with a wall-mounted bearing, not an isolated slab.
    bottom = float(items['pedestal'].bounds[0,2])
    footing = local_at('pedestal', bottom+.00003)
    support = union_all([fixed_at(name,bottom-.00003) for name in CORE])
    bearing = footing.intersection(support)
    assert bearing.area >= .16
    cross_bed = bearing.intersection(LineString([(-1.64,-17.51),(1.64,-17.51)]))
    assert cross_bed.length >= 3.279
    crown_clearance = {name: float(fixed[name].bounds[0,2]-limits[1,2]) for name in
                        ('cornice','mahanasi_v10_5d_west','mahanasi_seat_2','gavaksha_jala_west','lata_spine_2')}
    assert all(gap>0 for gap in crown_clearance.values())
    return {
        'included_retained_nodes': sorted(fixed),
        'internal_contacts': internal, 'host_contacts':host,
        'pedestal_footprint_m2':footing.area,
        'retained_bearing_m2':bearing.area,
        'continuous_rear_bearing_width_m':cross_bed.length,
        'open_overhang_m2':footing.area-bearing.area,
        'overhead_vertical_separation_m':crown_clearance,
        'axial_section_radial_height_m':axial_profiles(items,fixed),
        'air':air,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('full',type=Path,help='Approved full-detail H1 archive')
    parser.add_argument('out',type=Path)
    args=parser.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    expected=json.loads((ROOT/'geometry/verification/v10.8d/export-full-h1.json').read_text())['sha256']
    assert mesh_sha(args.full)==expected
    source=tm.load(args.full,force='scene',process=False)
    limits=tm.util.concatenate([west_mesh(source,name) for name in REMOVED]).bounds
    items,sill,head=build(limits)
    geometry=tm.Scene()
    for key,mesh in items.items():
        name='bhadra_devakostha_west_'+key
        geometry.add_geometry(mesh,node_name=name,geom_name=name,transform=T @ WEST_TO_SOUTH.T)
    path=args.out/'west-devakostha.glb'
    geometry.export(path)
    reloaded=tm.load(path,force='scene',process=False)
    recovered={name.removeprefix('bhadra_devakostha_west_'):west_mesh(reloaded,name)
               for name in reloaded.graph.nodes_geometry}
    assert recovered.keys()==items.keys()
    assert all(mesh.is_volume and mesh.body_count==1 for mesh in recovered.values())
    checks=verify(source,recovered,limits,sill,head)
    assert mesh_sha(args.full)==expected
    checks.update({
        'approved_full_h1_sha256':expected,
        'isolated_devakostha_sha256':mesh_sha(path),
        'approved_revision_bounds_xyz_m':limits.tolist(),
        'refinement_bounds_xyz_m':tm.util.concatenate(list(recovered.values())).bounds.tolist(),
        'refinement_nodes_count':len(recovered), 'removed_from_west_previews_only':list(REMOVED),
    })
    (args.out/'devakostha-audit.json').write_text(json.dumps(checks,indent=2,default=float)+'\n')
    print('West devakoṣṭha, m³:',checks['air']['connected_air_volume_m3'])
    print('Actual retained bearing, m²:',checks['retained_bearing_m2'])


if __name__=='__main__':
    main()
