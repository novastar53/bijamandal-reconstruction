"""Read-only import and geometric audit for the approved v10.8d H1 GLB."""
import json
import mmap
import struct
from hashlib import file_digest
from pathlib import Path
from shutil import copyfileobj
from tempfile import TemporaryDirectory

import bpy
from mathutils import Matrix, Quaternion
import numpy as np


NODE_ID = 'bijamandal_source_node'
COMPONENT_ID = 'bijamandal_component'
BASIS = np.array([[1, 0, 0, 0], [0, 0, -1, 0], [0, 1, 0, 0], [0, 0, 0, 1]], dtype=float)
SHA_SOURCE = 'geometry/verification/v10.8d/export-full-h1.json'


def checksum(path):
    with path.open('rb') as stream:
        return file_digest(stream, 'sha256').hexdigest()


def stamped_glb(source, destination):
    """Copy the binary chunk unchanged and add a source identity to each mesh node."""
    with source.open('rb') as stream:
        magic, version, actual_length = struct.unpack('<4sII', stream.read(12))
        if (magic, version, actual_length) != (b'glTF', 2, source.stat().st_size):
            raise ValueError('Expected a complete binary glTF 2.0 file')
        length, kind = struct.unpack('<I4s', stream.read(8))
        if kind != b'JSON':
            raise ValueError('Expected the GLB JSON chunk first')
        specification = json.loads(stream.read(length))
        length, kind = struct.unpack('<I4s', stream.read(8))
        binary_offset = stream.tell()
        if kind != b'BIN\0' or binary_offset + length != actual_length:
            raise ValueError('Expected one embedded GLB binary chunk')
        for index, node in enumerate(specification['nodes']):
            if 'mesh' in node:
                node.setdefault('extras', {}).update({NODE_ID: index, COMPONENT_ID: node['name']})
        json_bytes = json.dumps(specification, ensure_ascii=False, separators=(',', ':')).encode('utf8')
        json_bytes += b' ' * (-len(json_bytes) % 4)
        with destination.open('wb') as stamped:
            stamped.write(struct.pack('<4sIII4s', b'glTF', 2, 28+len(json_bytes)+length, len(json_bytes), b'JSON'))
            stamped.write(json_bytes)
            stamped.write(struct.pack('<I4s', length, kind))
            copyfileobj(stream, stamped, length=1024*1024)
    return specification, binary_offset


def accessor(specification, binary, offset, index, width, dtype):
    entry = specification['accessors'][index]
    view = specification['bufferViews'][entry['bufferView']]
    if view['buffer'] != 0 or 'sparse' in entry:
        raise ValueError('Expected an embedded dense accessor in the approved H1')
    size = np.dtype(dtype).itemsize
    stride = view.get('byteStride', width*size)
    start = offset + view.get('byteOffset', 0) + entry.get('byteOffset', 0)
    return np.ndarray((entry['count'],width),dtype=dtype,buffer=binary,offset=start,strides=(stride,size))


def world_transforms(specification):
    result = {}
    nodes = specification['nodes']

    def visit(index, parent):
        node = nodes[index]
        if 'matrix' in node:
            local = np.array(node['matrix']).reshape(4,4).T
        else:
            x,y,z,w = node.get('rotation',(0,0,0,1))
            rotation = Quaternion((w,x,y,z)).to_matrix().to_4x4()
            scale = Matrix.Diagonal((*node.get('scale',(1,1,1)),1))
            local = np.asarray(Matrix.Translation(node.get('translation',(0,0,0))) @ rotation @ scale,dtype=float)
        result[index] = parent @ local
        for child in node.get('children', ()):
            visit(child,result[index])

    for root in specification['scenes'][specification['scene']]['nodes']:
        visit(root,np.eye(4))
    return result


def audit_mesh(data, specification, binary, offset, index):
    primitive, = specification['meshes'][index]['primitives']
    attrs = primitive['attributes']
    if primitive.get('mode',4) != 4 or not {'POSITION','COLOR_0'} <= set(attrs):
        raise ValueError('Unexpected topology or colour attributes in the approved H1')
    position = accessor(specification,binary,offset,attrs['POSITION'],3,'<f4')
    src = accessor(specification,binary,offset,primitive['indices'],1,'<u4').ravel()
    used = np.unique(src)
    # Blender drops unused source vertices and retains ascending original indices.
    expected = position[used][:,[0,2,1]]
    expected[:,1] *= -1
    imported = np.empty(len(data.vertices)*3,dtype=np.float32)
    data.vertices.foreach_get('co',imported)
    imported = imported.reshape(-1,3)
    if not np.array_equal(imported,expected):
        raise ValueError(f'Position audit failed for source mesh {index}, {data.name}')
    if len(data.polygons)*3 != len(src) or len(data.loops) != len(src):
        raise ValueError(f'Triangle census failed for source mesh {index}, {data.name}')
    loops = np.empty(len(data.loops),dtype=np.int32)
    data.loops.foreach_get('vertex_index',loops)
    if not np.array_equal(used[loops],src):
        raise ValueError(f'Oriented triangle audit failed for source mesh {index}, {data.name}')
    if not data.color_attributes:
        raise ValueError(f'Imported vertex colours missing on {data.name}')
    return imported, len(src)//3, len(position)-len(used)


def mesh_world_bounds(points, matrix):
    extents = np.empty((2,3))
    for i,axis in enumerate(matrix[:3,:3]):
        # This captures actual vertex bounds even when a template is rotated.
        coordinate = points @ axis + matrix[i,3]
        extents[:,i] = coordinate.min(),coordinate.max()
    return extents


def load_approved(source, root):
    record = json.loads((root/SHA_SOURCE).read_text())
    if source.stat().st_size != record['bytes'] or checksum(source) != record['sha256']:
        raise ValueError('Supply the approved full-detail v10.8d H1 GLB from the audit ledger')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = 'METRIC'
    scene.unit_settings.scale_length = 1.0
    with TemporaryDirectory(prefix='bijamandal-glb-') as directory:
        staged = Path(directory)/'Bijamandal v10.8d H1.glb'
        specification,offset = stamped_glb(source, staged)
        status = bpy.ops.import_scene.gltf(filepath=str(staged),merge_vertices=False,
                                           import_shading='NORMALS',import_scene_as_collection=True)
        if status != {'FINISHED'}:
            raise RuntimeError(f'Blender importer ended with {status}')
    bpy.context.view_layer.update()
    objects = {ob[NODE_ID]: ob for ob in scene.objects if ob.type=='MESH' and NODE_ID in ob}
    expected = {index for index,node in enumerate(specification['nodes']) if 'mesh' in node}
    if set(objects)!=expected or sum(ob.type=='MESH' for ob in scene.objects)!=len(expected):
        raise ValueError('The imported mesh placement roster differs from the source')
    world = world_transforms(specification)
    checked = {}
    extents = []
    world_error = 0.
    triangles = 0
    inventory = {}
    with source.open('rb') as stream, mmap.mmap(stream.fileno(),0,access=mmap.ACCESS_READ) as binary:
        for index,ob in objects.items():
            node = specification['nodes'][index]
            name, mesh_index = node['name'], node['mesh']
            if ob[COMPONENT_ID]!=name or ob.modifiers:
                raise ValueError(f'Unexpected identity or modifiers on {name}')
            matrix = np.asarray(ob.matrix_world,dtype=float)
            expected_matrix = BASIS @ world[index] @ BASIS.T
            deviation = float(abs(matrix-expected_matrix).max())
            world_error = max(deviation,world_error)
            if deviation > 1.5e-5:
                raise ValueError(f'World transform audit failed on {name}: {deviation:.7g}')
            if mesh_index not in checked:
                pts, count, unused = audit_mesh(ob.data,specification,binary,offset,mesh_index)
                checked[mesh_index]=(ob.data,pts,count,unused)
            data,points,count,_ = checked[mesh_index]
            if ob.data!=data:
                raise ValueError(f'Import split the shared template on {name}')
            bounds = mesh_world_bounds(points,matrix)
            extents.append(bounds)
            triangles += count
            inventory[name] = {'source_node_index':index,'source_mesh_index':mesh_index,
                               'blender_object':ob.name,'world_bounds_m':bounds.tolist(),
                               'world_transform_max_delta':deviation}
    if checksum(source)!=record['sha256']:
        raise ValueError('The source changed during import')
    minimum = np.min(np.asarray(extents)[:,0,:],axis=0)
    maximum = np.max(np.asarray(extents)[:,1,:],axis=0)
    if abs(maximum[2]-minimum[2]-82.49)>1e-4:
        raise ValueError('The imported H1 height differs from the approved datum')
    report = {
        'source':record['file'], 'source_sha256':record['sha256'], 'source_bytes':record['bytes'],
        'world_basis':'Blender (X, Y, Z) = GLB (X, -Z, Y)',
        'mesh_placements':len(objects),'shared_mesh_templates':len(checked),
        'unique_oriented_triangles':sum(row[2] for row in checked.values()),
        'placed_triangles':triangles,'unreferenced_source_vertices_dropped':sum(row[3] for row in checked.values()),
        'local_positions_and_oriented_triangles_match':True,'max_world_matrix_delta':world_error,
        'world_bounds_blender_m':[minimum.tolist(),maximum.tolist()], 'height_m':float(maximum[2]-minimum[2]),
        'objects':inventory,
    }
    return scene, list(objects.values()), report
