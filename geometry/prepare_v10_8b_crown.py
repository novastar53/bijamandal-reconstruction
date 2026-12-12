"""Review full crown rib alternatives and prepare detached H1–H3 summit assemblies."""

import argparse
import json
from pathlib import Path

import numpy as np
import trimesh as tm
from PIL import Image, ImageDraw
from scipy.interpolate import PchipInterpolator
from shapely.geometry import Polygon

from bijamandal_v9_4_first_bhumi import T, Ti, caploft
from bijamandal_v9_8_crown import B, BANDS, DIAM, SHOULDER
from render_kutastambha_v10_3 import FRONT, INK, LINE, MUTED, OBLIQUE, PAPER, font, render, title
from study_v10_8b_crown import COURSE, METAL, ROOT, SHAPES, STONE, TOTAL
from study_v10_8c_first_bhumi import exact_face

COUNTS = (32, 36, 40, 48)
DEPTH_M = .576
ASSEMBLY_HEIGHTS = {'h1': 82.49, 'h2': 85.76, 'h3': 96.29}
TAU = 2*np.pi
# Share the angular vertices of both pieces of each joint. Insert groove and
# crest azimuths exactly, including all four controlled rib trial counts.
ANGLES = np.unique(np.round(np.r_[np.arange(576)*TAU/576,
                 *[np.arange(n*2)*TAU/(2*n) for n in (*COUNTS,24,28)]], 11))
DUST_M2 = .00012


def world_node(scene, node):
    pose, key = scene.graph[node]
    mesh = scene.geometry[key].copy()
    mesh.apply_transform(Ti @ pose)
    return mesh


def rim(mesh, top):
    level = mesh.bounds[int(top),2]
    ring = mesh.vertices[np.isclose(mesh.vertices[:,2], level, rtol=0, atol=5e-6), :2]
    ring = ring[np.linalg.norm(ring, axis=1) > 1e-5]
    angles = np.mod(np.arctan2(ring[:,1], ring[:,0]), TAU)
    # The caps include a centre vertex and the exports may repeat rim vertices.
    _, ids = np.unique(np.round(angles, 9), return_index=True)
    points = ring[ids]
    result = Polygon(points)
    assert result.is_valid, 'Rim does not describe a simple closed polygon'
    return result, level


def polar_resample(points, angles):
    ordered = np.mod(np.arctan2(points[:,1], points[:,0]), TAU)
    order = np.argsort(ordered)
    a = ordered[order]
    ring = points[order]
    indices = (np.searchsorted(a, angles, side='right')-1) % len(a)
    p = ring[indices]
    q = ring[(indices+1) % len(a)]
    ray = np.c_[np.cos(angles), np.sin(angles)]
    vec = q-p
    cross = lambda u, v: u[:,0]*v[:,1]-u[:,1]*v[:,0]
    return ray*(cross(p, vec)/cross(ray,vec))[:,None]


def polar_ring(radius, angles=ANGLES):
    return radius*np.c_[np.cos(angles),np.sin(angles)]


def band_mesh(name, controls, ribs, z0, height, color, seat=None):
    data = np.array(controls)
    t = np.unique(np.r_[data[:,0], np.linspace(0, 1, 42)])
    profile = PchipInterpolator(data[:,0], data[:,1:], axis=0)(t)
    angles = ANGLES
    if seat is not None:
        points = np.array(seat.exterior.coords)[:-1]
        original_angles = np.mod(np.arctan2(points[:,1], points[:,0]), TAU)
        angles = np.unique(np.round(np.r_[ANGLES,original_angles], 10))
        angles = angles[np.r_[True,np.diff(angles)>1e-8]]
    groove = ((1-np.cos(ribs*angles))/2)**3 if ribs else np.zeros(len(angles))
    rings = [polar_ring((r-d*groove)[:,None]*DIAM/2, angles) for r,d in profile]
    if seat is not None:
        rings[0] = polar_resample(points, angles)
        # Match the common upper joint polygon using extra collinear samples.
        rings[-1] = polar_resample(polar_ring(controls[-1][1]*DIAM/2), angles)
    return caploft(rings, z0+t*height, color)


def build(count, seat):
    parts, z = {}, 0.
    for i,(name,units,_,_) in enumerate(BANDS):
        raw, ribs = SHAPES[name]
        if name == 'amalaka':
            ribs = count
            assert np.isclose(max(row[2] for row in raw)*DIAM/2,DEPTH_M)
        parts[name] = band_mesh(name,raw,ribs,z,units*B,STONE if i%2==0 else COURSE,seat if not i else None)
        z += units*B
    return parts


def bearing(lower_name, first, upper_name, second):
    lower, z = exact_face(first, True)
    upper, z_upper = exact_face(second, False)
    unsupported = upper.difference(lower,grid_size=1e-7).area
    other = lower.difference(upper,grid_size=1e-7).area
    assert abs(z-z_upper) < 1e-5 and max(unsupported,other) < DUST_M2, (lower_name,upper_name,unsupported,other)
    return {'lower':lower_name,'upper':upper_name,'seam_elevation_m':float(z),
            'lower_area_m2':lower.area,'upper_area_m2':upper.area,
            'supported_area_m2':upper.area-unsupported,'unsupported_area_m2':unsupported,
            'lower_only_area_m2':other,'upper_supported_fraction':1-unsupported/upper.area}


def inspect(parts):
    return [bearing(a,parts[a],b,parts[b]) for a,b in zip(parts,list(parts)[1:])]


def export(parts, output, *, metal=False):
    review = tm.Scene()
    for name,mesh in parts.items():
        if metal and name=='bijapuraka':
            mesh=mesh.copy()
            mesh.visual=tm.visual.TextureVisuals(material=tm.visual.material.PBRMaterial(
                baseColorFactor=[.51,.40,.23,1.],metallicFactor=.70,roughnessFactor=.43,
            ))
        review.add_geometry(mesh,node_name=name,geom_name=name,transform=T)
    review.export(output)
    loaded=tm.load(output,force='scene',process=False)
    assert len(loaded.geometry)==len(parts) and np.allclose(loaded.bounds,review.bounds,atol=8e-6,rtol=0)
    return {name:world_node(loaded,name) for name in parts}


def compare_plate(assemblies, target):
    page=Image.new('RGB',(1580,1010),PAPER)
    d=ImageDraw.Draw(page)
    title(d,'Summit āmalaka rib comparison','Complete v10.8b stone crowns · fixed 0.576 m groove depth and 16 m diameter')
    for i,(count,mesh) in enumerate(assemblies.items()):
        x=43+374*i
        for k,(direction,label) in enumerate(((FRONT,'Elevation'),(OBLIQUE,'Oblique'))):
            y=148+416*k
            size=(361,391)
            elev=np.asarray(direction)[2]/np.linalg.norm(direction)
            page.paste(render(mesh,direction,size,17,(0,TOTAL/2*np.sqrt(1-elev**2)),ambient=.64),(x,y))
            d.rectangle((x,y,x+size[0]-1,y+size[1]-1),outline=LINE)
            d.text((x+12,y+12),f'{count} ribs · {label}',font=font(18,weight='bold' if count==36 else 'normal'),fill=MUTED)
    d.text((45,967),'36 ribs retained provisionally. The trial changes rib count on the main āmalaka only.',font=font(17),fill=INK)
    page.save(target,optimize=True)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('baseline',type=Path)
    ap.add_argument('out',type=Path)
    ap.add_argument('--web-seats',action='store_true',
                    help='Fit the 36-rib crown to the retained decoded production seats.')
    ap.add_argument('--checks',type=Path,default=ROOT/'geometry/verification/v10.8b/crown-preparation.json')
    ap.add_argument('--plate',type=Path,default=ROOT/'docs/figures/v10.8b-crown-rib-assemblies.png')
    args=ap.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    seats={}
    for model,height in ASSEMBLY_HEIGHTS.items():
        variant='decoded' if args.web_seats else 'full'
        archived=tm.load(args.baseline/f'{variant}-v10.6e-{model}.glb',force='scene',process=False)
        vedi=world_node(archived,'crown_vedi_skandha')
        outline,z=rim(vedi,True)
        assert np.isclose(np.linalg.norm(np.asarray(outline.exterior.coords),axis=1).max()*2,SHOULDER,atol=1e-5,rtol=0)
        assert round(z+TOTAL,2)==height
        seats[model]=(vedi,outline,z,float(archived.bounds[1,1]))

    if args.web_seats:
        # The legacy decimator retained the maximum diameter but reduced the
        # polygon at the seat. Fit the grīvā underside to that actual outline.
        for model,(vedi,outline,z,_) in seats.items():
            parts=build(36,outline)
            for mesh in parts.values():
                mesh.apply_translation([0,0,z])
            reloaded=export({'retained_vedi':vedi,**parts},
                            args.out/f'prepared-summit-{model}-stone-web.glb')
            inspect(reloaded)
        return

    trials={}
    report={'groove_depth_m':DEPTH_M,'crown_height_m':TOTAL,'max_amalaka_diameter_m':DIAM,
            'default_ribs':36,'default_terminal':'stone','alternatives':{},'interfaces':{}}
    for ribs in COUNTS:
        parts=build(ribs,seats['h1'][1])
        for mesh in parts.values():
            assert mesh.is_watertight and mesh.is_winding_consistent and mesh.volume>0.
        trials[ribs]=tm.util.concatenate(list(parts.values()))
        assert np.allclose(trials[ribs].bounds,[[-8,-8,0],[8,8,TOTAL]],atol=4e-6,rtol=0)
        reloaded=export(parts,args.out/f'crown-{ribs}-ribs-stone.glb')
        report['alternatives'][ribs]=inspect(reloaded)
        if ribs==36:
            metal=export(parts,args.out/'crown-36-ribs-metal-comparative.glb',metal=True)
            assert all(np.array_equal(metal[name].vertices,reloaded[name].vertices) for name in parts)

    for model,(vedi,outline,z,original_height) in seats.items():
        parts=build(36,outline)
        for mesh in parts.values():
            mesh.apply_translation([0,0,z])
        assert abs(parts['bijapuraka'].bounds[1,2]-original_height)<1e-5
        assembly={'retained_vedi':vedi,**parts}
        reloaded=export(assembly,args.out/f'prepared-summit-{model}-stone.glb')
        report['interfaces'][model]={'original_summit_m':original_height,
             'prepared_summit_m':float(reloaded['bijapuraka'].bounds[1,2]),
             'vedi_datum_m':float(z),'bearings':inspect(reloaded)}
    compare_plate(trials,args.plate)
    args.checks.write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':
    main()
