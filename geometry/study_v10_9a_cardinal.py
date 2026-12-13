"""Isolate the approved H1 cardinal architecture and compare two unfigured wall-head studies."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import trimesh as tm
from PIL import Image, ImageDraw
from shapely import Polygon, box
from shapely.affinity import scale, translate

from bijamandal_v10_0_access import extrude
from bijamandal_v9_4_first_bhumi import T
from kutastambha_v10_3 import Slice
from mahanasi_v1 import onion, opening
from render_kutastambha_v10_3 import INK, LINE, MUTED, PAPER, font, project, render, title
from study_v10_8a_first_bhumi import crop, placed_mesh

WEST_TO_SOUTH = tm.transformations.rotation_matrix(np.pi/2, (0, 0, 1))
WINDOW = np.array([[-3.35, -28.20, 0.0], [3.35, -13.95, 29.20]])
PLANES = [(sign*normal, float(sign*point @ normal))
          for normal in np.eye(3) for sign, point in ((1, WINDOW[0]), (-1, WINDOW[1]))]
REVISED = ('gavaksha_field', 'gavaksha_borders', 'gavaksha_archivolt')
SHARED = ('access_wall_shell_openings', 'cornice', 'tier_backing', 'upper_backing')
NAME = ('Existing', 'A · Continuous storey', 'B · Embedded wall pavilion')
FRONT = (0, -1, 0)
OBLIQUE = (.65, -1, .15)
NORTH_SECTION = np.array([[0,1,0,0],[0,0,1,0],[1,0,0,0],[0,0,0,1]])


def matches(name, face):
    q = {'south': 0, 'west': 3}[face]
    roof_q = {'south': 3, 'west': 2}[face]
    detail = (f'mahanasi_v10_5d_{face}', f'mahanasi_seat_{roof_q}', f'lata_spine_{roof_q}',
              f'gavaksha_jala_{face}', f'access_facade_{q}', f'access_stair_{q}', f'access_cheek_{q}')
    return (name in SHARED or name in detail or name.startswith('access_base_') or
            name.startswith('bhadra_') and name.endswith(f'_{q}') or name.startswith(f'portal_{q}_'))


def assembly(scene, face):
    meshes = {}
    records = {}
    for name in scene.graph.nodes_geometry:
        if not matches(name, face):
            continue
        mesh = placed_mesh(scene, name)
        if face == 'west':
            mesh.apply_transform(WEST_TO_SOUTH)
        records[name] = {'component': ('inherited figurative doorway relief' if '_figures_' in name else name),
                         'source_bounds_m': mesh.bounds.round(6).tolist(),
                         'preview_visible': '_figures_' not in name}
        # Only inherited doorway figures are omitted from the study views.
        if '_figures_' in name:
            continue
        isolated = crop(mesh, PLANES)
        if len(isolated.faces):
            if name in SHARED or name.startswith('access_base_'):
                isolated.visual.face_colors = (161, 135, 108, 255)
            meshes[name] = isolated
    return meshes, records


def part(outline, back, front, color):
    solid = tm.util.concatenate(extrude(outline, back, front, color))
    solid.apply_transform(tm.transformations.rotation_matrix(np.pi/2, [1, 0, 0]))
    return solid


def alternatives(baseline):
    retained = {name: mesh for name, mesh in baseline.items()
                if not any(name.startswith(f'bhadra_{stem}_') for stem in REVISED)}
    removed = [mesh for name, mesh in baseline.items() if name not in retained]
    revision_bounds = tm.util.concatenate(removed).bounds
    lo, hi = revision_bounds[:, 2]
    depth_out, depth_in = revision_bounds[:, 1]
    w = revision_bounds[1, 0]
    height = hi - lo
    brass, stone, recess = (193, 155, 117), (176, 140, 109), (141, 107, 80)
    trial_a = {}
    trial_a['trial_A_sill'] = part(box(-w, lo, w, lo+.32), -depth_in, 18.20, brass)
    trial_a['trial_A_springing'] = part(box(-w, hi-.58, w, hi-.31), -depth_in, 18.18, brass)
    trial_a['trial_A_receiving_course'] = part(box(-w, hi-.31, w, hi), -depth_in, 18.14, stone)
    trial_a['trial_A_unfigured_back'] = part(box(-1.21, lo+.31, 1.21, hi-.56), -depth_in, 17.60, recess)
    for side in (-1, 1):
        center = side * 1.41
        trials = [('base', .61, lo+.31, lo+.63, 18.18),
                  ('shaft', .36, lo+.60, hi-.79, 18.08), ('capital', .56, hi-.83, hi-.56, 18.20)]
        for key, width, bottom, top, front in trials:
            trial_a[f'trial_A_{side}_{key}'] = part(box(center-width/2, bottom, center+width/2, top),
                                                     -depth_in, front, brass if key!='shaft' else stone)
    trial_b = {}
    trial_b['trial_B_sill'] = part(box(-w, lo, w, lo+.31), -depth_in, 18.20, brass)
    trial_b['trial_B_inner_back'] = part(box(-1.17, lo+.3, 1.17, hi-.65), -depth_in, 17.60, recess)
    # The field cap belongs to the smaller wall shrine. The approved monumental
    # mahānāsī above it remains a separate, unchanged assembly.
    gable_foot = hi - height*.46
    cap = onion()
    transform = lambda shape: translate(scale(shape, 2*w/(cap.bounds[2]-cap.bounds[0]),
                                                (hi-gable_foot)/cap.bounds[3], origin=(0, 0)), yoff=gable_foot)
    head = transform(cap)
    void = transform(opening()).intersection(head)
    trial_b['trial_B_head'] = part(head.difference(void), -depth_in, 18.19, stone)
    roll = void.buffer(.12).intersection(head).difference(void)
    trial_b['trial_B_archivolt'] = part(roll, 18.13, -depth_out, brass)
    trial_b['trial_B_head_back'] = part(void, -depth_in, 17.60, recess)
    trial_b['trial_B_eave'] = part(box(-w, gable_foot-.18, w, gable_foot+.12), -depth_in, 18.22, brass)
    for side in (-1, 1):
        center = side * 1.37
        trial_b[f'trial_B_{side}_pilaster'] = part(box(center-.22, lo+.3, center+.22, gable_foot),
                                                   -depth_in, 18.14, stone)
    reports = {}
    for label, parts in zip(NAME[1:], (trial_a, trial_b)):
        b = tm.util.concatenate(list(parts.values())).bounds
        assert np.all(b[0]>=revision_bounds[0]-1e-5) and np.all(b[1]<=revision_bounds[1]+1e-5)
        assert all(m.is_watertight for m in parts.values())
        reports[label] = {'proposed_bounds_xyz_m': b.round(6).tolist(),
                          'preserved_mesh_names': sorted(retained), 'replacement_solids': len(parts)}
    return [{**retained, **trial_a}, {**retained, **trial_b}], revision_bounds, reports


def canvas(parts, direction, size=(329, 565), ppu=18.4, focus=(0, -19.4, 14.6)):
    mesh = tm.util.concatenate(list(parts.values()))
    origin = project(tm.Trimesh(vertices=[focus], faces=[], process=False), direction)[0][0, :2]
    return render(mesh, direction, size, ppu, origin, ambient=.63)


def axis_section(parts, size=(329, 565), ppu=18.4, center=(-19.5, 14.6)):
    sheet = Image.new('RGB', size, '#f8f4eb')
    d = ImageDraw.Draw(sheet)
    for name, mesh in parts.items():
        m = mesh.copy()
        m.apply_transform(NORTH_SECTION)
        # 1 mm from the axis resolves coincident vertices without materially changing the view.
        seg = Slice(m).segments(.001)
        color = '#a24f38' if name.startswith(('trial_', 'bhadra_', 'mahanasi_v')) else '#62594f'
        for points in seg:
            pos = (points*np.array([ppu, -ppu])+np.array([size[0]*.5-center[0]*ppu, size[1]*.5+center[1]*ppu]))
            d.line([tuple(p) for p in pos], fill=color, width=2)
    return sheet


def plates(south, west, variants, out):
    page = Image.new('RGB', (1438, 837), PAPER)
    d = ImageDraw.Draw(page)
    title(d, 'H1 cardinal architecture', 'Approved v10.8d · South entrance and west comparison · One orthographic scale')
    for i,(label, im) in enumerate([
        ('South entrance · front', canvas(south, FRONT)), ('South entrance · oblique', canvas(south, OBLIQUE)),
        ('South entrance · axial section', axis_section(south)), ('West baseline · front', canvas(west, FRONT)),
    ]):
        x,y = 44+i*343,154
        page.paste(im,(x,y))
        d.rectangle((x,y,x+328,y+564),outline=LINE)
        d.rectangle((x+4,y+4,x+204,y+32),fill=PAPER)
        d.text((x+8,y+8),label,font=font(15),fill=INK)
    east_x = 44
    for z,l in [(5.14,'1'), (10.34,'2'), (14.34,'3'), (20.03,'4'), (23.54,'5'), (28.09,'6')]:
        y = 154+565/2-(z-14.6)*18.4
        d.ellipse((east_x+12,y-10,east_x+32,y+10),fill=PAPER,outline=MUTED)
        d.text((east_x+22,y),l,font=font(13),anchor='mm',fill=INK)
    for i, label in enumerate(('1 Threshold and start of vedībandha', '2 Wall springing', '3 Portal cap and central frame',
                               '4 Canopy springing', '5 Mahānāsī foot and receiving seat', '6 Latā spine begins behind the crest')):
        d.text((54+i%3*460,751+i//3*29),label,font=font(15),fill=MUTED)
    page.save(out/'cardinal-baseline.png',optimize=True)
    page = Image.new('RGB',(1518,1048),PAPER)
    d = ImageDraw.Draw(page)
    title(d,'West cardinal centrepiece','Same H1 context · wall-head alternatives below the unchanged mahānāsī')
    parts = (west,*variants)
    size, ppu, centre = (464,274), 21.1, (0,-17.9,22.2)
    for col,(label,model) in enumerate(zip(NAME,parts)):
        x = 54+471*col
        d.text((x,130),label,font=font(18,weight='bold'),fill=INK)
        for row,im in enumerate((canvas(model,FRONT,size,ppu,centre),canvas(model,OBLIQUE,size,ppu,centre),
                                 axis_section(model,size,ppu,centre[1:]))):
            y = 160+285*row
            page.paste(im,(x,y))
            d.rectangle((x,y,x+size[0]-1,y+size[1]-1),outline=LINE)
            d.text((x+8,y+9),('Front','Oblique','Axial section')[row],font=font(14),fill=INK)
    page.save(out/'cardinal-alternatives.png',optimize=True)


def comparative_plate(out):
    page = Image.new('RGB',(1420,875),PAPER)
    d = ImageDraw.Draw(page)
    title(d, 'Comparative cardinal elevations', 'Qualitative diagrams of surviving relationships · each view uses its own scale')
    panels = [
        ('Udayeśvara · Udayapur', 'Continuous lower courses and a vertically ordered centre',
         'Hardy 3.16 and Plate 9.9 · Tichit, Figs. 17 and 19',
         [(0,.98),(.04,1),(.08,.92),(.12,.89),(.17,.94),(.23,.89),(.26,.92),(.29,.84),
          (.59,.85),(.63,.99),(.67,.96),(.71,.84),(.79,.88),(.91,.67),(.96,.51),(1,.45)],
         [(0,.04),(.08,.12),(.17,.23),(.26,.29),(.59,.63),(.63,.67),(.69,.72)],
         (.29,.59,.44), (.69,.94,.65), False),
        ('Mahākāleśvara no. 2 · Un', 'The projecting crown and carved receiving bands',
         'Hardy 3.14 and Fig. 33 · Un exterior close views',
         [(0,.89),(.12,.90),(.22,.93),(.26,.96),(.39,.87),(.43,.96),(.49,1),(.55,.93),
          (.60,.86),(.73,.88),(.83,.75),(.92,.58),(1,.43)],
         [(.22,.26),(.39,.43),(.49,.55),(.55,.58)],
         (.03,.28,.45), (.57,.94,.69), True),
        ('Gondeśvara · Sinnar', 'Broad eave bands and a distinct lower moulded base',
         'Deva, Plates 33–34 · Sinnar wall and survey views',
         [(0,1),(.05,.97),(.10,.96),(.14,.88),(.19,.93),(.26,.92),(.30,.82),
          (.58,.82),(.62,.95),(.66,1),(.71,.85),(.82,.77),(.91,.67),(1,.54)],
         [(0,.05),(.10,.14),(.19,.26),(.30,.33),(.58,.62),(.62,.66),(.66,.71)],
         (.32,.56,.47), (.70,.92,.52), False),
    ]
    for column,(label,caption,source,profile,courses,frame,head,incomplete) in enumerate(panels):
        x = 48+column*453
        d.rectangle((x,144,x+421,797),outline=LINE,fill='#f8f4eb')
        d.text((x+15,160),label,font=font(21,weight='bold'),fill=INK)
        d.text((x+15,193),caption,font=font(14),fill=MUTED)
        axis, floor, span, wide = x+206,722,489,125
        xy=lambda t,w:(axis+w*wide,floor-t*span)
        d.line([xy(0,0),xy(1.01,0)],fill='#cfbdab')
        for a,b in zip(profile, profile[1:]):
            d.polygon([xy(a[0],a[1]),xy(b[0],b[1]),xy(b[0],-b[1]),xy(a[0],-a[1])],
                      fill='#e5d2b7')
        for side in (-1,1):
            d.line([xy(t,side*w) for t,w in profile],fill='#776858',width=2)
        for bottom,top in courses:
            d.rectangle((*xy(top,-.90),*xy(bottom,.90)),outline='#9b826a',fill='#cfb99c',width=2)
        low,high,spread=frame
        d.rectangle((*xy(high,-spread),*xy(low,spread)),outline='#655748',fill='#f3e7d4',width=4)
        for side in (-1,1):
            d.line([xy(low,side*(spread+.12)),xy(high,side*(spread+.12))],fill='#756458',width=8)
        lo,hi,width=head
        half=[(lo,width*.72),(lo+.12*(hi-lo),width*.92),(lo+.38*(hi-lo),width),
              (lo+.61*(hi-lo),width*.82),(lo+.84*(hi-lo),width*.36),(hi,0)]
        d.polygon([xy(t,w) for t,w in half]+[xy(t,-w) for t,w in reversed(half)],fill='#b98d72',outline='#79543e',width=3)
        inset=[(lo+.08*(hi-lo),width*.49),(lo+.23*(hi-lo),width*.70),(lo+.48*(hi-lo),width*.67),
              (lo+.66*(hi-lo),width*.42),(lo+.83*(hi-lo),0)]
        d.polygon([xy(t,w) for t,w in inset]+[xy(t,-w) for t,w in reversed(inset)],fill='#f3e7d4',outline='#84634b',width=2)
        if incomplete:
            d.rectangle((x+27, floor-24, x+394,floor+10),fill='#f8f4eb')
            for dash in range(-116,117,18):
                d.line((axis+dash,floor-24,axis+dash+8,floor-24),fill=MUTED,width=2)
            d.text((axis,floor-1),'Lower datum outside this source view',font=font(13),anchor='mm',fill=MUTED)
        d.text((x+15,768),source,font=font(13),fill=MUTED)
    d.text((52,822),'Source-linked elevations identify the sequence of courses, framed wall fields and the monumental crown. Heights and widths are schematic.',
           font=font(15),fill=MUTED)
    page.save(out/'cardinal-comparanda.png',optimize=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('approved', type=Path, help='Full-detail H1 review GLB at commit 7fa6e15')
    p.add_argument('out', type=Path)
    args = p.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    with args.approved.open('rb') as stream:
        source = hashlib.file_digest(stream, 'sha256').hexdigest()
    expected = json.loads(Path('geometry/verification/v10.8d/export-full-h1.json').read_text())['sha256']
    assert source == expected
    scene = tm.load(args.approved,force='scene',process=False)
    south, south_records = assembly(scene,'south')
    west, west_records = assembly(scene,'west')
    variants, bounds, reports = alternatives(west)
    for name, meshes in [('south-entrance',south),('west-baseline',west),
                         ('west-A-continuous-storey',variants[0]),('west-B-wall-pavilion',variants[1])]:
        isolated = tm.Scene()
        for node,mesh in meshes.items():
            isolated.add_geometry(mesh, node_name=node, geom_name=node, transform=T)
        path = args.out/f'{name}.glb'
        isolated.export(path)
        reloaded = tm.load(path,force='scene',process=False)
        assert set(reloaded.graph.nodes_geometry) == set(meshes)
        print(name, len(meshes), flush=True)
    plates(south,west,variants,args.out)
    comparative_plate(args.out)
    payload = dict(source_sha256=source, units='metres', crop_xyz_m=WINDOW.tolist(),
                   study_axes='X transverse, native −Y outward, +Z up',
                   faces={'south_entrance':south_records,'west':west_records},
                   revision_bounds_xyz_m=bounds.round(6).tolist(), alternatives=reports)
    (args.out/'cardinal-inventory.json').write_text(json.dumps(payload,indent=2)+'\n')


if __name__ == '__main__':
    main()
