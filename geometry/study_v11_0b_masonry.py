"""Cut provisional masonry joints into a checksum-pinned H1 base quadrant."""
import argparse
from dataclasses import dataclass
from itertools import pairwise
import json
from pathlib import Path

import numpy as np
from shapely import constrained_delaunay_triangles
from shapely.geometry import Polygon, box
from shapely.geometry.polygon import orient
import trimesh as tm

from study_v11_0a_masonry import FIT, Slice, T, ledger, mesh_sha, placed_mesh, stone_cut

HALF = .003
DEPTH = .004
# Native metres, south is -y. The protected strips include stair flanks, cheeks and portal seats.
GUARDS = {'jagati':5.44, 'upper':2.88}
# These are proposed bed targets inside the respective model bands.
# Source profile and tessellation stations are read separately.
BED_FRACTIONS = {
    'jadyakumbha':(.43,), 'karnaka':(.46,), 'pattika':(.28,.76),
    'antarapatra':(), 'kapotali':(.53,), 'khura':(.30,.72),
    'kumbha':(.10,.24,.42,.54,.71,.85), 'kalasa':(.25,.52,.76),
}
JAGATI_BEDS = (.165,.425,1.005)
TOL = 1.5e-5


@dataclass
class Face:
    a: np.ndarray
    b: np.ndarray
    tangent: np.ndarray
    inward: np.ndarray
    length: float
    eligible: bool


@dataclass
class Slab:
    bottom: float
    top: float
    source: object
    rings: list
    faces: list


def polygons(shape):
    return [shape] if shape.geom_type == 'Polygon' else [
        item for item in shape.geoms if item.geom_type == 'Polygon']


def split_outline(ring, guard, lower, all_faces=False):
    raw = np.asarray(ring.coords)[:,:2]
    limits = ((guard,-guard),(guard,-guard)) if all_faces else ((guard,),(-guard,))
    vertices = []
    for a,b in pairwise(raw):
        vertices.append(a)
        change = b-a
        for t in sorted({(limit-a[i])/change[i] for i in range(2) if abs(change[i])>FIT
                         for limit in limits[i] if FIT < (limit-a[i])/change[i] < 1-FIT}):
            vertices.append(a+t*change)
    faces = []
    for a,b in zip(vertices,np.roll(vertices,-1,axis=0)):
        length = np.linalg.norm(b-a)
        assert length > FIT, (a,b)
        t = (b-a)/length
        midpoint = (a+b)/2
        guarded = np.min(np.abs(midpoint)) > guard-FIT if all_faces else (
            midpoint[0] > guard-FIT and midpoint[1] < -guard+FIT)
        exterior = guarded and (lower or np.linalg.norm(midpoint) > 12.25)
        faces.append(Face(a,b,t,np.array([-t[1],t[0]]),float(length),bool(exterior)))
    return faces


def read_slabs(mesh, name, all_faces=False):
    worker = Slice(mesh)
    levels = np.unique(np.round(mesh.vertices[:,2],7))
    levels = levels[np.r_[True,np.diff(levels)>FIT]]
    guard = GUARDS['jagati' if name=='jagati' else 'upper']
    result = []
    for bottom,top in pairwise(levels):
        plan,_ = stone_cut(worker, (bottom+top)/2)
        simple = [orient(poly.simplify(2.5e-6,preserve_topology=True),1)
                  for poly in polygons(plan)]
        assert all(poly.is_valid and not poly.interiors for poly in simple),(name,bottom)
        outer = [split_outline(poly.exterior,guard,name=='jagati',all_faces) for poly in simple]
        result.append(Slab(bottom,top,plan,simple,outer))
    return result


def course_beds(slabs,name):
    first,last = slabs[0].bottom,slabs[-1].top
    proposed = JAGATI_BEDS if name == 'jagati' else tuple(
        first + scale*(last-first) for scale in BED_FRACTIONS[name])
    free = [(s.bottom+HALF+.0004,s.top-HALF-.0004) for s in slabs if s.top-s.bottom>2*HALF+.0008]
    beds = [first]
    for target in proposed:
        pick = min([float(np.clip(target,*span)) for span in free],key=lambda z:abs(z-target))
        assert abs(pick-target)<.028
        beds.append(pick)
    beds.append(last)
    return beds, proposed


def match_head(slab, point, tangent, margin):
    nearest = None
    for ring, faces in enumerate(slab.faces):
        for edge, f in enumerate(faces):
            if not f.eligible or np.dot(f.tangent,tangent) < .9995:
                continue
            along = float(np.dot(point-f.a, f.tangent))
            normal_distance = abs(float(np.dot(point-f.a, f.inward)))
            if min(along,f.length-along) < margin or normal_distance > 1.4:
                continue
            if nearest is None or normal_distance < nearest[0]:
                nearest = (normal_distance, ring, edge, along)
    return nearest


def plan_heads(slabs,beds,name,phase):
    start_corner = .40 if name=='jagati' else .27
    pitch = 1.14 if name=='jagati' else .84
    assignments = [[] for _ in slabs]
    courses = []
    previous_course = []
    for row,(bottom,top) in enumerate(pairwise(beds)):
        active = [i for i,s in enumerate(slabs) if bottom<s.top-FIT and top>s.bottom+FIT]
        middle = next(s for s in slabs if s.bottom <= (bottom+top)/2 <= s.top)
        layout = []
        for faces in middle.faces:
            for edge,f in enumerate(faces):
                if not f.eligible:
                    continue
                offset = pitch*(.52 + .34*((row+edge+phase) % 2))
                for advance in np.arange(offset,f.length-start_corner,pitch):
                    if advance < start_corner:
                        continue
                    point = f.a + advance*f.tangent
                    if any(abs(np.dot(point-other,f.tangent))<.12 and
                           abs(np.dot(point-other,f.inward))<.65 and np.dot(axis,f.tangent)>.999
                           for other,axis in previous_course):
                        continue
                    matches = [match_head(slabs[i],point,f.tangent,start_corner)
                               for i in active]
                    if any(result is None for result in matches):
                        continue
                    for i, (_,ring,side,along) in zip(active,matches):
                        assignments[i].append((ring,side,along,bottom,top))
                    layout.append({'xy_m':point.tolist(),'direction':f.tangent.tolist(),
                                   'course_m':[bottom,top], 'source_slabs':len(active)})
        previous_course = [(np.asarray(row['xy_m']),np.asarray(row['direction'])) for row in layout]
        courses.extend(layout)
    return assignments,courses


def ring_columns(faces, head_joints):
    previous = faces[-1]
    for i,face in enumerate(faces):
        # Offset the shared bearing corner along its exact miter. The return
        # receives one continuous bed, with no artificial vertical corner seam.
        weight = float(previous.eligible and face.eligible)
        n = (previous.inward+face.inward)/(1+np.dot(previous.inward,face.inward)) if weight else face.inward
        if weight:
            # Limit the miter at acute returns so the joint cannot cut through a thin stone edge.
            n *= min(1., 2.45/np.linalg.norm(n))
        yield face.a, n, weight, []
        interior = head_joints.get(i,[])
        if face.eligible:
            # Guarded ends fade out on the stone side of the stop.
            fade = min(.10,face.length*.20)
            sampled = np.unique(np.r_[fade,face.length-fade,
                                 [a+delta for a,_,_ in interior for delta in (-HALF,0,HALF)]])
            for x in sampled:
                contributions = [(max(0,1-abs(x-a)/HALF),lo,hi) for a,lo,hi in interior
                                 if abs(x-a)<HALF-1e-9]
                yield face.a+x*face.tangent,face.inward,1.,contributions
        previous = face


def cap(xy,z, reverse):
    triangulation = constrained_delaunay_triangles(Polygon(xy))
    for triangle in triangulation.geoms:
        coords = np.asarray(orient(triangle,1).exterior.coords)[:3,:2]
        if reverse:
            coords = coords[[0,2,1]]
        yield np.c_[coords,np.full(3,z)]


def loft(slab,beds,joints):
    z = np.unique(np.r_[slab.bottom,slab.top,
        [feature for bed in beds[1:-1] for feature in (bed-HALF,bed,bed+HALF)
         if slab.bottom+FIT<feature<slab.top-FIT]])
    bed_weight = np.maximum(0,1-np.min(abs(z[:,None]-np.asarray(beds)[None,1:-1]),axis=1)/HALF
                            ) if len(beds)>2 else np.zeros(len(z))
    parts = []
    checks = []
    for ring_index, faces in enumerate(slab.faces):
        by_edge = {}
        for ring,side,along,bottom,top in joints:
            if ring == ring_index:
                by_edge.setdefault(side,[]).append((along,bottom,top))
        columns = list(ring_columns(faces,by_edge))
        points = []
        corners = 0
        for raw,direction,mask,heads in columns:
            relief = mask*bed_weight
            for weight,lo,hi in heads:
                # Set back the two ends while a head meets its course bed.
                head = np.clip(np.minimum(z-lo,hi-z)/HALF,0,1)
                relief = np.maximum(relief,head*weight)
            points.append(raw + DEPTH*relief[:,None]*direction)
            corners += int(mask>0 and np.linalg.norm(direction)>1.001)
        xy = np.asarray(points).transpose((1,0,2))
        ring_depth = np.linalg.norm(xy-np.asarray([column[0] for column in columns]),axis=2)
        poly = [Polygon(ring) for ring in xy]
        assert all(layer.is_valid for layer in poly), slab.bottom
        source = slab.rings[ring_index]
        for layer in poly:
            assert layer.difference(source.buffer(TOL)).area < 1e-10
        grid = np.dstack((xy,np.broadcast_to(z[:,None],xy.shape[:2])))
        next_grid = np.roll(grid,-1,axis=1)
        side_a = np.stack([grid[:-1],next_grid[:-1],next_grid[1:]],axis=2)
        side_b = np.stack([grid[:-1],next_grid[1:],grid[1:]],axis=2)
        surfaces = np.vstack([side_a.reshape(-1,3,3),side_b.reshape(-1,3,3),
                              list(cap(xy[0],z[0],True))+list(cap(xy[-1],z[-1],False))])
        mesh = tm.Trimesh(surfaces.reshape(-1,3),np.arange(surfaces.size//3).reshape(-1,3),process=False)
        mesh.merge_vertices(digits_vertex=8)
        assert mesh.is_volume,(slab.bottom,ring_index)
        parts.append(mesh)
        checks.append((corners if np.any(bed_weight) else 0, float(ring_depth.max())))
    return parts,checks,z


def audit_export(geometry,path,perimeter=None):
    exported = tm.load(path,force='scene',process=False)
    result = {}
    bearing_sections = {}
    protected = box(GUARDS['upper'],-40,40,-GUARDS['upper'])
    for name,(data,slabs,samples) in geometry.items():
        candidate = placed_mesh(exported,'masonry_'+name)
        assert candidate.is_volume and candidate.body_count == data['individually_closed_solids']
        before_bounds = np.vstack([list(poly.bounds) for s in slabs for poly in s.rings])
        original_xy = [before_bounds[:,:2].min(axis=0).tolist(), before_bounds[:,2:].max(axis=0).tolist()]
        bounds = candidate.bounds
        assert np.allclose(bounds[:,:2],original_xy,rtol=0,atol=TOL)
        assert np.allclose(bounds[:,2],[slabs[0].bottom,slabs[-1].top],rtol=0,atol=TOL)
        worker = Slice(candidate)
        error = out = forbidden = 0.
        count = 0
        for expected,zs in zip(slabs,samples):
            for z in zs:
                result_shape,_ = stone_cut(worker,z)
                assert not result_shape.is_empty and result_shape.is_valid,(name,z)
                miss = expected.source.difference(result_shape.buffer(TOL))
                guard = (box(GUARDS['jagati'],-40,40,-GUARDS['jagati']) if name=='jagati' else protected
                         ) if perimeter is None else perimeter(name)
                forbidden = max(forbidden,miss.difference(guard.buffer(TOL)).area)
                assert forbidden < 1e-8,(name,z,forbidden)
                out = max(out,result_shape.difference(expected.source.buffer(TOL)).area)
                assert out < 1e-8,(name,z,out)
                error = max(error,expected.source.difference(result_shape).area)
                count += 1
        lower = stone_cut(worker,slabs[0].bottom+.00007)[0]
        upper = stone_cut(worker,slabs[-1].top-.00007)[0]
        bearing_sections[name] = (lower,upper)
        result[name] = {**data,'exported_triangles':len(candidate.faces),'closed_on_reload':True,
            'reloaded_section_count':count,'max_planned_section_area_removed_m2':error,
            'max_outward_area_m2_beyond_tolerance':out,
            'max_change_m2_in_protected_stair_and_other_quadrants':forbidden,
            'native_bounding_box_m':bounds.tolist()}
    bearings = {}
    for lower_name,upper_name in pairwise(geometry):
        low = geometry[lower_name][1][-1]
        high = geometry[upper_name][1][0]
        assert abs(low.top-high.bottom)<TOL
        expected = low.source.intersection(high.source)
        actual = bearing_sections[lower_name][1].intersection(bearing_sections[upper_name][0])
        lost = expected.difference(actual.buffer(TOL)).area
        assert lost<.002,(lower_name,upper_name,lost)
        bearings[lower_name+' / '+upper_name] = {'joint_m':low.top,
            'approved_overlap_m2':expected.area,'revised_overlap_m2':actual.area,
            'overlap_lost_m2_beyond_tolerance':lost}
    return result,bearings


def review_quadrant(approved, replacement, names, output):
    """Crop a render-only copy at the two quadrant axes and retain both stair junctions."""
    report = {}
    stairs = [f'access_{kind}_{i}' for kind in ('stair','cheek') for i in range(4)]
    for form in ('retained','jointed'):
        scene = tm.Scene()
        for node in [*('access_base_'+name for name in names),*stairs]:
            use_replacement = form == 'jointed' and node.startswith('access_base_')
            exported_name = node.replace('access_base_','masonry_') if use_replacement else node
            mesh = placed_mesh(replacement if use_replacement else approved,exported_name)
            color = np.asarray(mesh.visual.face_colors[0])
            cropped = mesh.slice_plane([0,0,0],[1,0,0]).slice_plane([0,0,0],[0,-1,0])
            if len(cropped.faces):
                cropped.visual.face_colors = color
                scene.add_geometry(cropped,geom_name=node,node_name=node,transform=T)
        path = output / f'quadrant-only-{form}.glb'
        scene.export(path)
        scene = tm.load(path,force='scene',process=False)
        report[form] = {'sha256':mesh_sha(path),'bytes':path.stat().st_size,
                        'draw_nodes':len(scene.graph.nodes_geometry),
                        'triangles':sum(len(geom.faces) for geom in scene.geometry.values())}
    return report


def generate(source,output):
    expected = ledger('v10.9e','export-full-h1.json')['sha256']
    assert mesh_sha(source)==expected
    original = tm.load(source,force='scene',process=False)
    names = ('jagati',*BED_FRACTIONS)
    scene = tm.Scene()
    geometry = {}
    layout = {}
    for kind, guard in [('stair',GUARDS['jagati']),('cheek',GUARDS['upper'])]:
        for index in range(4):
            original_part = placed_mesh(original,f'access_{kind}_{index}')
            axis = index % 2
            assert np.max(np.abs(original_part.bounds[:,axis]))<guard
    for number,name in enumerate(names):
        node = 'access_base_'+name
        approved = placed_mesh(original,node)
        slabs = read_slabs(approved,name)
        beds, targets = course_beds(slabs,name)
        assignments, head_layout = plan_heads(slabs,beds,name,number)
        solids,samples,counts = [],[],[]
        for slab,joints in zip(slabs,assignments):
            slices,stats,z = loft(slab,beds,joints)
            solids.extend(slices)
            counts.extend(stats)
            starts,ends = z[:-1],z[1:]
            middle = (starts+ends)/2
            tips = z[1:-1]
            near_faces = [slab.bottom+.00007,slab.top-.00007]
            samples.append(np.unique(np.r_[middle,tips,near_faces]))
        part = tm.util.concatenate(solids)
        assert np.allclose(approved.bounds,part.bounds,rtol=0,atol=TOL)
        part.visual.face_colors = approved.visual.face_colors[0]
        scene.add_geometry(part,geom_name='masonry_'+name,node_name='masonry_'+name,transform=T)
        layout[name] = {'moulding_stations_m':[float(s.bottom) for s in slabs]+[float(slabs[-1].top)],
                        'provisional_bed_targets_m':list(targets),
                        'provisional_interior_beds_m':beds[1:-1],
                        'heads':head_layout}
        geometry[name] = ({'original_triangles':len(approved.faces),'original_node':node,
            'slabs':len(slabs),'individually_closed_solids':len(solids),'bed_joint_count':len(beds)-2,
            'joined_bed_corners':sum(corner for corner,_ in counts),
            'head_joint_count':len(head_layout),'maximum_inward_mitre_m':max(depth for _,depth in counts)},
            slabs,samples)
        print(name, len(head_layout), 'heads', len(part.faces), 'triangles', flush=True)
    path = output/'h1-southeast-base-v6-4.glb'
    scene.export(path)
    verified,bearings = audit_export(geometry,path)
    cropped = review_quadrant(original,tm.load(path,force='scene',process=False),names,output)
    assert mesh_sha(source)==expected
    (output/'quadrant-layout.json').write_text(json.dumps({
        'baselines':'v10.9e H1','coordinate_frame':'native X east, Y north, Z up, metres',
        'variation':'southeast quadrant only','guards_m':GUARDS,'joint_width_m':2*HALF,
        'midface_depth_m':DEPTH,'bands':layout,
    },indent=2)+'\n')
    (output/'quadrant-geometry.json').write_text(json.dumps({
        'baseline_full_h1_sha256':expected,'derivative_base_sha256':mesh_sha(path),
        'derivative_bytes':path.stat().st_size,'tolerance_m':TOL,'bands':verified,
        'bearing_interfaces':bearings,'render_only_cropped_quadrant':cropped,
    },indent=2)+'\n')
    print('Audited exported quadrant and retained sections.',flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source',type=Path)
    parser.add_argument('output',type=Path)
    args = parser.parse_args()
    args.output.mkdir(exist_ok=True,parents=True)
    generate(args.source,args.output)
