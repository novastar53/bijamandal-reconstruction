"""Build a display-only base skin from reviewed stacked solids. Never edit a source GLB."""
import argparse
import json
from pathlib import Path

import numpy as np
import trimesh as tm
from scipy.ndimage import gaussian_filter1d
from shapely import linestrings, points, polygons, union_all
from shapely.geometry.polygon import orient
from shapely.strtree import STRtree

from diagnose_moulding_skin import horizontal_surface
from study_v11_0a_masonry import T, mesh_sha, placed_mesh
from study_v11_0b_masonry import BED_FRACTIONS, polygons as polygon_list, read_slabs


def profile_slope(original, name):
    slabs = read_slabs(original,name)
    levels = np.asarray([(slab.bottom+slab.top)/2 for slab in slabs])
    radius = np.asarray([slab.source.bounds[2] for slab in slabs])
    # The generator samples a common profile offset across the base. Filter
    # the section-derived offset over 22 mm for lighting, without moving a vertex.
    sample = np.linspace(levels[0],levels[-1],max(3,round((levels[-1]-levels[0])/.006)))
    estimate = gaussian_filter1d(np.interp(sample,levels,radius),sigma=.022/(sample[1]-sample[0]),mode='nearest')
    return sample,np.gradient(estimate,sample)


def outer_zone(xy):
    return np.linalg.norm(xy,axis=1)>12.35


def normalize(vectors):
    return vectors / np.maximum(np.linalg.norm(vectors,axis=1,keepdims=True),1e-12)


def footprint_normals(plane, query):
    edges = []
    vectors = []
    for poly in polygon_list(plane):
        coords = np.asarray(orient(poly,1).exterior.coords)
        edges.extend(np.stack((coords[:-1,:2],coords[1:,:2]),axis=1))
        delta = np.diff(coords,axis=0)
        vectors.extend(normalize(np.c_[delta[:,1],-delta[:,0]]))
    indexes=STRtree(linestrings(edges)).nearest(points(query))
    return np.asarray(vectors)[indexes]


def with_corner_normals(triangles, normals, color):
    packed = np.c_[triangles.reshape(-1,3),np.repeat(normals,3,axis=0)]
    _, first, inverse = np.unique(np.round(packed,7),axis=0,return_index=True,return_inverse=True)
    vertices = packed[first]
    result = tm.Trimesh(vertices[:,:3],inverse.reshape(-1,3),vertex_normals=vertices[:,3:],process=False)
    result.visual.face_colors = color
    return result


def shade(mesh, source, name):
    if name=='jagati':
        # The terrace deck, true lower profile steps and new grooves retain
        # their actual face normals.
        return with_corner_normals(mesh.triangles,mesh.face_normals,source.visual.face_colors[0]), {
            'profile_normals':0,'trimmed_internal_area_m2':0.}
    triangles = mesh.triangles
    dz = np.ptp(triangles[:,:,2],axis=1)
    horizontal = dz<2e-6
    side = triangles[~horizontal]
    normals = mesh.face_normals[~horizontal].copy()
    sample,slope=profile_slope(source,name)
    centers=side.mean(axis=1)
    eligible=outer_zone(centers[:,:2])
    # Keep the differential V flank angles. Add the continuous host profile
    # slope to the direction of each real side triangle.
    normals[eligible,2] -= np.linalg.norm(normals[eligible,:2],axis=1) * np.interp(centers[eligible,2],sample,slope)
    slabs = [side]
    lighting = [normalize(normals)]
    internal_area = 0.
    treated=int(eligible.sum())
    capfaces=triangles[horizontal]
    up=mesh.face_normals[horizontal,2]>0
    heights=np.round(capfaces[:,0,2],6)
    for height in np.unique(heights):
        same=heights==height
        upward=union_all(polygons(capfaces[same & up,:,:2]),grid_size=1e-6)
        downward=union_all(polygons(capfaces[same & ~up,:,:2]),grid_size=1e-6)
        internal_area+=upward.intersection(downward).area
        for facing,shell,hidden in ((1,upward,downward),(-1,downward,upward)):
            exposed=shell.difference(hidden)
            face=np.asarray([tri for p in polygon_list(exposed) if p.area>1e-10
                              for tri in horizontal_surface(p,height,facing<0)])
            if not len(face):
                continue
            lighting_normals=np.tile([0.,0.,facing],(len(face),1))
            middle=face.mean(axis=1)
            exposed_profile=outer_zone(middle[:,:2]) & (
                height>source.bounds[0,2]+.00001 and height<source.bounds[1,2]-.00001)
            if np.any(exposed_profile):
                direction=footprint_normals(shell,middle[exposed_profile,:2])
                down=np.full(len(direction),-np.interp(height,sample,slope))
                lighting_normals[exposed_profile]=normalize(np.c_[direction,down])
                treated+=int(exposed_profile.sum())
            slabs.append(face)
            lighting.append(lighting_normals)
    triangles=np.vstack(slabs)
    result=with_corner_normals(triangles,np.vstack(lighting),source.visual.face_colors[0])
    assert np.allclose(result.bounds,mesh.bounds,atol=2e-6,rtol=0)
    return result, {'profile_normals':treated,'trimmed_internal_area_m2':internal_area}


def generate(source_path, trial_path, output):
    source=tm.load(source_path,force='scene',process=False)
    trial=tm.load(trial_path,force='scene',process=False)
    original=set(trial.graph.nodes_geometry)
    scene=tm.Scene()
    stats={}
    for name in ('jagati',*BED_FRACTIONS):
        node='access_base_'+name
        baseline=placed_mesh(source,node)
        changed=placed_mesh(trial,node if node in original else 'masonry_'+name)
        part,stats[name]=shade(changed,baseline,name)
        scene.add_geometry(part,node_name=node,geom_name=node,transform=T)
    scene.export(output,include_normals=True)
    print(json.dumps({'source':mesh_sha(source_path),'trial':mesh_sha(trial_path),
                      'display_sha256':mesh_sha(output),'bands':stats},indent=2))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for item in ('source','trial','output'):
        parser.add_argument(item,type=Path)
    args=parser.parse_args()
    generate(args.source,args.trial,args.output)
