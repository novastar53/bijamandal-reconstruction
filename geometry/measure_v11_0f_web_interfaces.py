"""Quantify the donor change at seats relative to the legacy web backing."""
import argparse
from pathlib import Path

import numpy as np
from shapely import build_area, linestrings, make_valid, union_all
import trimesh as tm

from plan_v11_0f_tower_courses import BACKINGS, Backing, Surroundings, checksum, read, write
from study_v11_0a_masonry import Slice, stone_cut


def decoded_section(slicer, z):
    area, lines = stone_cut(slicer, z)
    if area.is_empty and not lines.is_empty:
        area = build_area(union_all(linestrings(slicer.segments(z)), grid_size=1e-7))
    return make_valid(area)


def compare(before, after):
    return {
        'legacy_area_m2': before.area,
        'candidate_area_m2': after.area,
        'lost_m2': before.difference(after).area,
        'gained_m2': after.difference(before).area,
    }


def read_backing(work, source, node, metadata, report):
    offset = np.asarray(metadata['meshes'][node]['translation'])
    stem = work / f'{source}-{node}-patched'
    vertices, faces = (stem.with_suffix(ext) for ext in ('.f32', '.u32'))
    assert checksum(vertices) == report['authored_position_sha256']
    assert checksum(faces) == report['authored_index_sha256']
    positions = np.fromfile(vertices, dtype='<f4').reshape((-1, 3)).astype(float) + offset
    indices = np.fromfile(faces, dtype='<u4').reshape((-1, 3))
    return Slice(tm.Trimesh(positions, indices, process=False))


def verify(study, h):
    work = study/'working'
    schedule = read(study/('course-schedule-'+h+'.json'))
    legacy_name, full_name = 'web-'+h, 'full-'+h
    legacy, full = (read(work/(name+'-input.json')) for name in (legacy_name, full_name))
    report = read(study/('geometry-web-'+h+'.json'))
    surroundings = Surroundings(work/(legacy_name+'-guards.glb'), legacy['guardSHA256'])
    previous = {node: Backing(work, legacy_name, node, legacy).cuts for node in BACKINGS}
    candidate = {node: read_backing(work, full_name, node, full, report['meshes'][node])
                 for node in BACKINGS}
    datums = schedule['tower_datums_m']
    surfaces, joints = [], []
    step = .00019

    for number, z in enumerate(datums):
        before, after = [], []
        for direction in (-1, 1):
            height = z+direction*step
            if number == 0 and direction == -1:
                a = b = surroundings.get('cornice', height)
            elif number == len(datums)-1 and direction == 1:
                a = b = surroundings.get('crown_vedi_skandha', height)
            else:
                node = BACKINGS[int(number>1 or number==1 and direction==1)]
                a = decoded_section(previous[node], height)
                b = decoded_section(candidate[node], height)
                assert a.area>1 and b.area>1
                surfaces.append({'datum_m': z, 'cut_height_m': height, 'node': node,
                                 'boundary_hausdorff_m': a.boundary.hausdorff_distance(b.boundary),
                                 **compare(a,b)})
            before.append(a)
            after.append(b)

        original = before[0].intersection(before[1])
        revised = after[0].intersection(after[1])
        contacts = []
        if 0<number<len(datums)-1:
            prefix = f'kutastambha_b{number+1}_'
            seats = [name for name in surroundings.parts if name.startswith(prefix)]
            assert len(seats) == 36
            for name in seats:
                host = surroundings.get(name, z+step)
                a, b = (host.intersection(upper) for upper in (before[1], after[1]))
                contacts.append({'name': name, **compare(a,b)})
        joints.append({'datum_m': z, **compare(original,revised), 'seat_contacts': contacts})

    result = {'source': report['source'], 'source_sha256': report['source_sha256'],
              'backing_sections': surfaces, 'interfaces': joints}
    seats = [seat for joint in joints for seat in joint['seat_contacts']]
    contact_area = 1e-7  # 0.1 mm²
    assert all((seat['legacy_area_m2'] > contact_area) == (seat['candidate_area_m2'] > contact_area)
               for seat in seats), h
    result.update({'seat_contact_threshold_m2': contact_area,
                   'unchanged_seat_contact_states': len(seats),
                   'maximum_seat_footprint_change_m2': max(s['lost_m2']+s['gained_m2'] for s in seats),
                   'maximum_bearing_footprint_change_m2': max(s['lost_m2']+s['gained_m2'] for s in joints)})
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('study', type=Path)
    args = parser.parse_args()
    result = {h: verify(args.study,h) for h in ('h1','h2','h3')}
    write(args.study/'legacy-web-bearing-comparison.json',result)
