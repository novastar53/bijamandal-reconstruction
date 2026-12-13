"""Render the audited v10.8d H1 scene with shared cameras, stone maps and Cycles daylight."""
import argparse
import json
from math import cos, radians, sin, tan
from pathlib import Path
import resource
import sys
from time import perf_counter

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
from import_approved import COMPONENT_ID, SHA_SOURCE
from stone_shaders import Nodes, apply_material, load_image, material_library


def to_blender(coordinate):
    x,y,z = coordinate
    return Vector((x,-z,y))


def cameras(scene, configuration, components):
    collection = bpy.data.collections.new('Presentation cameras and daylight')
    scene.collection.children.link(collection)
    frame = configuration['frame']
    result = {}
    for view in configuration['cameras']:
        if view.get('subject') and view['subject'] not in components:
            raise ValueError('Missing geometric landmark '+view['subject'])
        camera = bpy.data.cameras.new(view['label'])
        obj = bpy.data.objects.new(view['label'],camera)
        collection.objects.link(obj)
        obj.location = to_blender(view['position'])
        target = to_blender(view['target'])
        obj.rotation_euler = (target-obj.location).to_track_quat('-Z','Y').to_euler()
        camera.clip_start,camera.clip_end = frame['near'],frame['far']
        camera.sensor_fit = 'VERTICAL'
        if view['projection']=='orthographic':
            camera.type = 'ORTHO'
            camera.ortho_scale = view['vertical_span_m']
        else:
            camera.type = 'PERSP'
            camera.lens = camera.sensor_height/(2*tan(radians(view['vertical_fov_degrees'])/2))
        result[view['id']] = obj
    return result,collection


def set_daylight(scene, collection, specification, material_path):
    world = bpy.data.worlds.new('Kloofendal sky · approved HDRI')
    if world.node_tree is None:
        world.use_nodes = True
    scene.world = world
    nodes = Nodes(world.node_tree)
    rotation = nodes.create('ShaderNodeVectorRotate','Shared world azimuth')
    rotation.rotation_type = 'Z_AXIS'
    rotation.inputs['Angle'].default_value = -specification['environment_rotation']
    coordinate = nodes.create('ShaderNodeTexCoord')
    nodes.feed(rotation.inputs['Vector'],coordinate.outputs['Normal'])
    environment = nodes.create('ShaderNodeTexEnvironment')
    environment.image = load_image(material_path/'daylight.hdr','Linear Rec.709')
    nodes.feed(environment.inputs['Vector'],rotation.outputs['Vector'])
    background = nodes.create('ShaderNodeBackground')
    nodes.feed(background.inputs['Color'],environment.outputs['Color'])
    output = nodes.create('ShaderNodeOutputWorld')
    nodes.feed(output.inputs['Surface'],background.outputs[0])
    altitude,azimuth = radians(specification['elevation']),radians(specification['azimuth'])
    direction = to_blender((sin(azimuth)*cos(altitude),sin(altitude),cos(azimuth)*cos(altitude)))
    sun = bpy.data.lights.new('Directional daylight',type='SUN')
    sun.energy = specification['sun_energy']
    sun.angle = radians(specification['sun_angle_degrees'])
    sun.color = (1.,.92,.82)
    lamp = bpy.data.objects.new('Directional daylight',sun)
    lamp.rotation_euler = (-direction).to_track_quat('-Z','Y').to_euler()
    collection.objects.link(lamp)
    return background.inputs['Strength']


def configure(scene, config, device, metalrt):
    config = config['cycles']
    prefs = bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type = 'METAL' if device=='metal' else 'NONE'
    prefs.refresh_devices()
    if device=='metal':
        # Fail rather than silently falling back to CPU on unsupported hardware.
        selected = [d for d in prefs.devices if d.type=='METAL']
        if not selected:
            raise RuntimeError('Cycles found no Metal device')
        for item in prefs.devices:
            item.use = item.type=='METAL'
        prefs.metalrt = metalrt
    else:
        selected = [d for d in prefs.devices if d.type=='CPU']
    scene.render.engine = 'CYCLES'
    cycles = scene.cycles
    cycles.device = 'GPU' if device=='metal' else 'CPU'
    cycles.samples = config['samples']
    cycles.seed = config['seed']
    cycles.use_adaptive_sampling = True
    cycles.adaptive_threshold = config['noise_threshold']
    cycles.adaptive_min_samples = config['min_samples']
    cycles.use_denoising = True
    cycles.denoiser = 'OPENIMAGEDENOISE'
    cycles.denoising_use_gpu = False
    cycles.max_bounces = config['max_bounces']
    cycles.diffuse_bounces = config['diffuse_bounces']
    cycles.glossy_bounces = config['glossy_bounces']
    scene.view_settings.view_transform = config['view_transform']
    scene.view_settings.exposure = config['exposure']
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGBA'
    return [{'name':item.name,'type':item.type} for item in selected]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('scene', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--device', choices=('metal','cpu'),default='metal')
    parser.add_argument('--metalrt', choices=('AUTO','ON','OFF'),default='AUTO')
    parser.add_argument('--preset',action='append')
    parser.add_argument('--shot',action='append')
    parser.add_argument('--save-project',action='store_true')
    parser.add_argument('--reuse-render-data',action='store_true',help='Cache Cycles scene data between camera renders')
    args,unknown = parser.parse_known_args(sys.argv[sys.argv.index('--')+1:])
    if set(unknown)-{'--cycles-print-stats'}:
        parser.error('Unknown options '+str(unknown))
    config = json.loads(Path(__file__).with_name('comparison.json').read_text())
    root = Path(__file__).resolve().parents[2]
    started = perf_counter()
    args.output.mkdir(parents=True,exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=str(args.scene))
    scene = bpy.context.scene
    expected = json.loads((root/SHA_SOURCE).read_text())['sha256']
    if scene.get('bijamandal_approved_sha256')!=expected:
        raise ValueError('Prepare the geometry with the read-only H1 import and audit script')
    components = {obj[COMPONENT_ID]:obj for obj in scene.objects if COMPONENT_ID in obj}
    templates = {obj.data for obj in components.values()}
    if (len(components),len(templates))!=(1162,207):
        raise ValueError('Imported architecture roster differs from approved H1')
    frame = config['frame']
    scene.render.resolution_x,scene.render.resolution_y = frame['width'],frame['height']
    scene.render.resolution_percentage = 100
    scene.render.pixel_aspect_x = scene.render.pixel_aspect_y = 1.
    library = material_library(config['presets'],root/'viewer/materials')
    rig,collection = cameras(scene,config,components)
    world_strength = set_daylight(scene,collection,config['daylight'],root/'viewer/materials')
    devices = configure(scene,config,args.device,args.metalrt)
    scene.render.use_persistent_data = args.reuse_render_data
    bpy.context.view_layer.update()
    print('CYCLES DEVICES',json.dumps(devices),flush=True)
    if args.save_project:
        scene.camera = rig['elevation']
        world_strength.default_value = config['daylight']['hdr_strength']
        apply_material(templates, library['clay'])
        for screen in bpy.data.screens:
            for area in screen.areas:
                if area.type=='VIEW_3D':
                    area.spaces.active.region_3d.view_perspective = 'CAMERA'
        bpy.ops.file.pack_all()
        bpy.ops.wm.save_as_mainfile(filepath=str(args.output/'cycles-v10.8d-h1.blend'))
    rows = []
    for preset in args.preset or config['presets']:
        apply_material(templates,library[preset])
        world_strength.default_value = config['daylight']['hdr_strength']*config['presets'][preset].get('sky',1.)
        for shot in args.shot or rig:
            scene.camera = rig[shot]
            bpy.context.view_layer.update()
            coords = [list(world_to_camera_view(scene,scene.camera,to_blender(point)))[:2]
                      for point in config['landmarks']]
            file = shot+'-'+preset+'.png'
            scene.render.filepath = str((args.output/file).resolve())
            start = perf_counter()
            status = bpy.ops.render.render(write_still=True)
            duration = perf_counter()-start
            if status!={'FINISHED'} or not (args.output/file).is_file():
                raise RuntimeError(f'Cycles did not produce {file}')
            maxrss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
            rows.append({'shot':shot,'preset':preset,'file':file,'elapsed_s':duration,
                         'process_maxrss_raw':maxrss,'landmarks':coords, 'eye_blender_m':list(scene.camera.location)})
            print('CYCLES RESULT',json.dumps(rows[-1]),flush=True)
    report = {'device':args.device,'metalrt_policy':args.metalrt if args.device=='metal' else None,
              'devices':devices,'blender':bpy.app.version_string,'build_hash':bpy.app.build_hash.decode(),
              'numpy':np.__version__,'source_sha256':expected,'duration_in_blender_s':perf_counter()-started,
              'maxrss_unit':'bytes' if sys.platform=='darwin' else 'KiB on Linux','persistent_data':args.reuse_render_data,
              'render':rows}
    (args.output/'render-audit.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':
    main()
