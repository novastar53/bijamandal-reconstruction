"""Isolated crown assemblies for v10.8b. Each keeps the released modular interfaces."""
import argparse
import json
from pathlib import Path

import numpy as np
import trimesh as tm
from PIL import Image, ImageDraw

from bijamandal_v9_4_first_bhumi import T, Ti
from bijamandal_v9_8_crown import B, BANDS, DIAM, SHOULDER
from crown_v1 import turned_profile
from render_kutastambha_v10_3 import FRONT, INK, LINE, MUTED, OBLIQUE, PAPER, font, render, title
from review_v10_3_quadrant import write_csv

ROOT = Path(__file__).resolve().parents[1]
STONE = (183, 146, 111)
COURSE = (171, 133, 101)
METAL = (125, 99, 61)
TIP = (168, 133, 65)
TOTAL = sum(units for _, units, _, _ in BANDS)*B
# (local band-height fraction, crest radius/max radial radius, groove depth/max radius)
SHAPES = {
    'griva': ([(0, SHOULDER/DIAM, 0), (.082,.847,0), (.15,.786,0), (.21,.77,0),
               (.29,.747,0), (.57,.735,0), (.68,.748,0), (.76,.803,0), (.86,.799,0), (1,.83,0)], 0),
    'amalaka': ([(0,.83,0), (.14,.924,.025), (.34,.986,.063), (.51,1,.072),
                 (.66,.975,.064), (.83,.928,.041), (.94,.861,.015), (1,.83,0)], 36),
    'cap_course_1': ([(0,.83,0), (.14,.85,.008), (.32,.83,.025), (.56,.787,.029),
                      (.82,.72,.010), (.94,.701,0), (1,.70,0)], 32),
    'cap_course_2': ([(0,.70,0), (.14,.721,.008), (.33,.704,.018), (.59,.65,.024),
                      (.84,.588,.008), (.94,.571,0), (1,.57,0)], 28),
    'cap_course_3': ([(0,.57,0), (.12,.588,.007), (.3,.569,.016), (.58,.50,.019),
                      (.84,.421,.006), (.94,.411,0), (1,.41,0)], 24),
    'cap_course_4': ([(0,.41,0), (.10,.409,0), (.28,.391,0), (.56,.333,0),
                      (.74,.265,0), (.86,.240,0), (.95,.238,0), (1,.24,0)], 0),
    'kalasa': ([(0,.24,0), (.055,.240,0), (.135,.175,0), (.245,.167,0),
                (.44,.222,0), (.56,.235,0), (.68,.207,0), (.825,.14,0),
                (.93,.105,0), (1,.10,0)], 0),
    'bijapuraka': ([(0,.10,0), (.11,.104,0), (.19,.064,0), (.34,.085,0),
                    (.45,.083,0), (.58,.058,0), (.75,.037,0), (.90,.018,0), (1,.002,0)], 0),
}


def band_mesh(name, raw, height, ribs, z, color, metallic=False):
    mesh = turned_profile(raw, DIAM, height, ribs, color)
    if metallic:
        colors = np.tile([*METAL, 255], (len(mesh.faces), 1))
        colors[mesh.triangles_center[:, 2] >= height*.82] = [*TIP, 255]
        mesh.visual.face_colors = colors
    mesh.apply_translation([0, 0, z])
    return mesh


def design(label):
    z = 0.
    meshes, profiles = {}, []
    for i, (name, units, released, count) in enumerate(BANDS):
        raw, ribs = (released, count) if label == 'released' else SHAPES[name]
        height = units*B
        mesh = band_mesh(name, raw, height, ribs, z, STONE if i % 2 == 0 else COURSE,
                         metallic=label == 'metal-finish' and name == 'bijapuraka')
        meshes[name] = mesh
        profiles.append({'part': name, 'bottom_m': z, 'top_m': z+height, 'vertical_units': units,
                         'peak_diameter_m': DIAM * max(r for _,r,_ in raw),
                         'ribs': ribs, 'max_rib_depth_m': DIAM/2 * max(d for _,_,d in raw),
                         'controls': raw})
        z += height
    return meshes, profiles


def check_joints(parts):
    records = []
    for (lower, first), (upper, second) in zip(parts.items(), list(parts.items())[1:]):
        z = first.bounds[1,2]
        assert abs(z-second.bounds[0,2]) < 1e-8
        a = first.vertices[np.isclose(first.vertices[:,2],z,rtol=0,atol=1e-8),:2]
        b = second.vertices[np.isclose(second.vertices[:,2],z,rtol=0,atol=1e-8),:2]
        ring_a = np.linalg.norm(a,axis=1).max()
        ring_b = np.linalg.norm(b,axis=1).max()
        assert abs(ring_a-ring_b) < 1e-8
        records.append({'lower':lower, 'upper':upper, 'elevation_above_vedi_m':z,'seat_diameter_m':2*ring_a})
    return records


def check_baseline(directory):
    records = {}
    for label, height in [('h1',82.49),('h2',85.76),('h3',96.29)]:
        scene = tm.load(directory/f'full-v10.6e-{label}.glb', force='scene', process=False)
        top = float(scene.bounds[1,1])
        matrix, geo = scene.graph['crown_vedi_skandha']
        seat = tm.transform_points(scene.geometry[geo].vertices, Ti@matrix)
        joint = seat[:,2].max()
        radius = np.linalg.norm(seat[np.isclose(seat[:,2],joint,atol=2e-5,rtol=0),:2],axis=1).max()
        tested_bands = []
        for name, units, _, _ in BANDS:
            matrix, geo = scene.graph['crown_'+name]
            cloud = tm.transform_points(scene.geometry[geo].vertices, Ti@matrix)
            tested_bands.append((name, float(cloud[:,2].min()), float(cloud[:,2].max())))
            assert np.isclose(np.ptp(cloud[:,2]), units*B, atol=2e-5,rtol=0)
        assert np.allclose([top,top-joint,2*radius],[height,TOTAL,SHOULDER],atol=.0025,rtol=0)
        records[label] = {'summit_m':top,'vedi_top_m':joint,'seat_diameter_m':2*radius,
                          'retained_bands_m':tested_bands}
    return records


def draw_assemblies(models, target):
    paper = Image.new('RGB',(1400,1090),PAPER)
    draw = ImageDraw.Draw(paper)
    title(draw,'Summit crown assemblies','v10.8b · common vedī datum, 16 m maximum diameter and 18.158 m total crown')
    for j,(direction,y,label) in enumerate([(FRONT,142,'Elevation'),(OBLIQUE,605,'Oblique')]):
        for i,(key, model) in enumerate(models.items()):
            x = 48+i*443
            width = 422
            height = 419
            origin = (0,TOTAL/2 if not j else TOTAL/2 * np.sqrt(1-np.square(np.asarray(direction)[2])/np.dot(direction,direction)))
            paper.paste(render(model,direction,(width,height),19,origin),(x,y))
            draw.rectangle((x,y,x+width-1,y+height-1),outline=LINE)
            legend = {'released':'Released profile','stone':'Articulated stone','metal-finish':'Metal terminal trial'}
            draw.text((x+12,y+11),legend[key]+' · '+label,font=font(16),fill=MUTED)
    draw.text((48,1042),'Stone and metal terminal trials use the same geometry. Metal colour is a study finish.',font=font(16),fill=MUTED)
    paper.save(target,optimize=True)


def draw_profiles(profiles, target):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from scipy.interpolate import PchipInterpolator

    fig,(ax,rib) = plt.subplots(1,2,figsize=(12.1,7.0),gridspec_kw={'width_ratios':[1.65,1]},layout='constrained')
    for key,color in [('released','#577685'),('stone','#a76336')]:
        for index,part in enumerate(profiles[key]):
            values = np.asarray(part['controls'])
            t = np.linspace(0,1,180)
            rad = PchipInterpolator(values[:,0],values[:,1])(t)*DIAM/2
            height = part['bottom_m'] + t*(part['top_m']-part['bottom_m'])
            ax.plot(rad,height,color=color,label=key.capitalize() if not index else None,lw=2)
            ax.plot(-rad,height,color=color,lw=2)
            if key=='stone':
                ax.axhline(part['bottom_m'],color='#ae9e8c',lw=.55,alpha=.5)
                ax.text(8.35,(part['bottom_m']+part['top_m'])/2,part['part'].replace('_',' '),fontsize=8,va='center')
    ax.set_aspect('equal')
    ax.set(xlim=(-8.6,12.),ylim=(0,TOTAL+.20),xlabel='Radial distance (m)',ylabel='Height above vedī (m)',
           title='Matched radial silhouettes')
    ax.legend(loc='upper left',frameon=False)

    theta = np.linspace(0,2*np.pi,1441)
    legend = [(32,.576,'#6e704f'),(36,.576,'#a76336'),(40,.576,'#577685'),(48,.576,'#7d6085'),
              (36,.44,'#a76336'),(36,.72,'#a76336')]
    for count,depth,color in legend:
        r = 8-depth*((1-np.cos(count*theta))/2)**3
        rib.plot(np.degrees(theta),r,color=color,lw=1.5 if depth==.576 else .8,
                 linestyle='-' if depth==.576 else '--',label=f'{count} ribs · {depth:.3f} m')
    rib.set(xlim=(0,70),ylim=(7.23,8.05),xlabel='Azimuth (degrees)',ylabel='Radius (m)',
            title='Āmalaka rib count and groove-depth trials')
    rib.legend(loc='lower right',frameon=False,fontsize=9)
    rib.grid(alpha=.15)

    fig.suptitle('v10.8b · Summit profile and rib trials',fontsize=18)
    fig.savefig(target,dpi=155)
    plt.close(fig)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('baseline',type=Path,help='directory of full-v10.6e-h1–h3.glb')
    cli.add_argument('output',type=Path)
    cli.add_argument('--figures',type=Path,default=ROOT/'docs/figures')
    cli.add_argument('--checks',type=Path,default=ROOT/'geometry/verification/v10.8b')
    args = cli.parse_args()
    for dst in (args.output,args.figures,args.checks):
        dst.mkdir(parents=True,exist_ok=True)
    baselines = check_baseline(args.baseline)
    models, profiles, joints = {}, {}, {}
    for label in ['released','stone','metal-finish']:
        parts, profiles[label] = design(label)
        joints[label] = check_joints(parts)
        for mesh in parts.values():
            assert mesh.is_watertight and mesh.is_winding_consistent and mesh.volume>0
        models[label] = tm.util.concatenate(list(parts.values()))
        assert np.allclose(models[label].bounds,[[-8,-8,0],[8,8,TOTAL]])
        scene = tm.Scene()
        for name,mesh in parts.items():
            if label == 'metal-finish' and name == 'bijapuraka':
                mesh = mesh.copy()
                mesh.visual = tm.visual.TextureVisuals(material=tm.visual.material.PBRMaterial(
                    baseColorFactor=[.51,.40,.23,1.], metallicFactor=.70, roughnessFactor=.43,
                ))
            scene.add_geometry(mesh,node_name=name,geom_name=name,transform=T)
        target = args.output/f'crown-{label}.glb'
        scene.export(target)
        new = tm.load(target,force='scene')
        assert len(new.geometry)==len(parts) and np.allclose(new.bounds,scene.bounds,atol=5e-6)
    assert np.array_equal(models['stone'].vertices,models['metal-finish'].vertices)
    assert joints['released']==joints['stone']==joints['metal-finish'] or all(
        np.allclose([r['seat_diameter_m'] for r in joints['released']],
                    [r['seat_diameter_m'] for r in joints[label]],atol=1e-8)
        for label in ('stone','metal-finish'))
    checks = {'reference_exports':baselines,'crown_height_m':TOTAL,'retained_vedi_seat_diameter_m':SHOULDER,
              'bands':profiles,'joints':joints,'closed_components_per_assembly':len(BANDS),
              'rib_sensitivity': {'counts_at_fixed_depth': [32,36,40,48], 'fixed_depth_m': .576,
                                  'depths_at_fixed_count_m': [.44,.576,.72], 'fixed_count': 36},
              'metal_finish_geometry_same_as_stone': True}
    (args.checks/'profiles.json').write_text(json.dumps(checks,indent=2)+'\n')
    write_csv(args.checks/'profiles.csv',[{'variant':key,**{field:value for field,value in part.items() if field!='controls'}}
                                          for key,rows in profiles.items() for part in rows])
    draw_assemblies(models,args.figures/'v10.8b-crown-assemblies.png')
    draw_profiles(profiles,args.figures/'v10.8b-crown-profiles.png')


if __name__ == '__main__':
    main()
