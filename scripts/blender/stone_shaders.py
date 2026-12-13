"""Cycles counterparts of the released world-metre triplanar stone shaders."""
from functools import reduce
from pathlib import Path

import bpy


class Nodes:
    """Create shader operations with either linked sockets or literal inputs."""

    def __init__(self, tree):
        tree.nodes.clear()
        self.tree = tree

    def create(self, node_type, label=''):
        node = self.tree.nodes.new(node_type)
        node.label = label
        return node

    def feed(self, socket, value):
        if isinstance(value,bpy.types.NodeSocket):
            self.tree.links.new(value,socket)
        else:
            socket.default_value = value

    def math(self, operation, a, b=None):
        node = self.create('ShaderNodeMath')
        node.operation = operation
        self.feed(node.inputs[0],a)
        if b is not None:
            self.feed(node.inputs[1],b)
        return node.outputs[0]

    def vector(self, operation, a, b=None):
        node = self.create('ShaderNodeVectorMath')
        node.operation = operation
        self.feed(node.inputs[0],a)
        if b is not None:
            self.feed(node.inputs['Scale' if operation=='SCALE' else 1],b)
        return node.outputs['Value' if operation=='DOT_PRODUCT' else 'Vector']

    def xyz(self, channels):
        node = self.create('ShaderNodeCombineXYZ')
        for socket, value in zip(node.inputs,channels):
            self.feed(socket,value)
        return node.outputs[0]

    def components(self, vector):
        node = self.create('ShaderNodeSeparateXYZ')
        self.feed(node.inputs[0],vector)
        return tuple(node.outputs)

    def image(self, image, coordinates, label):
        node = self.create('ShaderNodeTexImage',label)
        node.image = image
        node.extension = 'REPEAT'
        node.interpolation = 'Linear'
        self.feed(node.inputs['Vector'],coordinates)
        return node.outputs

    def sum(self, values, as_vector=False):
        operation = self.vector if as_vector else self.math
        return reduce(lambda a,b: operation('ADD',a,b),values)


def load_image(path, color_space, packed=False):
    image = bpy.data.images.load(str(Path(path).resolve()),check_existing=True)
    image.colorspace_settings.name = color_space
    if packed:
        image.alpha_mode = 'CHANNEL_PACKED'
    return image


def shader(material):
    material.use_nodes = True
    material.use_fake_user = True
    nodes = Nodes(material.node_tree)
    principled = nodes.create('ShaderNodeBsdfPrincipled','Matte dielectric stone')
    principled.inputs['Metallic'].default_value = 0
    output = nodes.create('ShaderNodeOutputMaterial')
    nodes.feed(output.inputs['Surface'],principled.outputs['BSDF'])
    return nodes,principled


def clay(material):
    nodes, principled = shader(material)
    color = nodes.create('ShaderNodeVertexColor','Approved H1 vertex colours')
    color.layer_name = 'Color'
    nodes.feed(principled.inputs['Base Color'],color.outputs['Color'])
    principled.inputs['Roughness'].default_value = .92


def triplanar(material, preset, folder):
    nodes, principled = shader(material)
    scalar, vector = nodes.math,nodes.vector
    albedo = load_image(folder/(preset['id']+'-albedo.webp'),'sRGB')
    surface = load_image(folder/(preset['surface']+'-surface.webp'),'Non-Color',packed=True)
    geometry = nodes.create('ShaderNodeNewGeometry','Reconstruction world metres')

    def gltf(socket):
        x,y,z = nodes.components(socket)
        return nodes.xyz((x,z,scalar('MULTIPLY',y,-1.)))

    position = gltf(geometry.outputs['Position'])
    normal = gltf(geometry.outputs['Normal'])
    normal_axes = nodes.components(normal)
    px,py,pz = nodes.components(position)
    wax,way,waz = [
        scalar('SINE',scalar('ADD',scalar('MULTIPLY',along,factor),scalar('MULTIPLY',across,.78)))
        for along,across,factor in ((py,pz,1.49),(pz,px,1.01),(px,py,1.24))
    ]
    warp = nodes.xyz((wax,way,waz))
    warped = vector('ADD',vector('SCALE',position,1/preset['tile']),vector('SCALE',warp,.105))
    coords = nodes.components(warped)
    weights = [scalar('POWER',scalar('ABSOLUTE',n),5) for n in normal_axes]
    divisor = scalar('MAXIMUM',nodes.sum(weights),.0001)
    weights = [scalar('DIVIDE',weight,divisor) for weight in weights]
    colors, roughness, normal_slopes = [], [], []
    for axis,(u,v) in enumerate(((1,2),(2,0),(0,1))):
        sign = scalar('SIGN',normal_axes[axis])
        # The WebP top row is v=0 in the released WebGL shader.
        coordinate = nodes.xyz((scalar('MULTIPLY',coords[u],sign),scalar('SUBTRACT',1.,coords[v]),0.))
        color = nodes.image(albedo,coordinate,'Colour projection '+str(axis))
        packed = nodes.image(surface,coordinate,'Normal and roughness projection '+str(axis))
        colors.append(vector('SCALE',color['Color'],weights[axis]))
        roughness.append(scalar('MULTIPLY',packed['Alpha'],weights[axis]))
        r,g,b = nodes.components(packed['Color'])
        nz = scalar('MAXIMUM',scalar('SUBTRACT',scalar('MULTIPLY',b,2.),1.),.34)
        du = scalar('DIVIDE',scalar('MULTIPLY',sign,scalar('SUBTRACT',scalar('MULTIPLY',r,2.),1.)),nz)
        dv = scalar('DIVIDE',scalar('SUBTRACT',1.,scalar('MULTIPLY',g,2.)),nz)
        slope = [0.,0.,0.]
        slope[u],slope[v] = du,dv
        normal_slopes.append(vector('SCALE',nodes.xyz(slope),weights[axis]))

    slow = nodes.sum((
        scalar('MULTIPLY',.56,scalar('SINE',vector('DOT_PRODUCT',position,(.28,.36,.22)))),
        scalar('MULTIPLY',.29,scalar('SINE',scalar('ADD',vector('DOT_PRODUCT',position,(-.63,.25,.51)),
                                                  scalar('MULTIPLY',.73,wax)))),
        scalar('MULTIPLY',.15,scalar('SINE',vector('DOT_PRODUCT',position,(.12,-.76,.92)))),
    ))
    tone = scalar('ADD',1.,scalar('MULTIPLY',slow,preset['variation']))
    color = vector('SCALE',nodes.sum(colors,as_vector=True),tone)
    nodes.feed(principled.inputs['Base Color'],color)
    low,high = preset['roughness']
    nodes.feed(principled.inputs['Roughness'],scalar('ADD',low,scalar('MULTIPLY',nodes.sum(roughness),high-low)))
    slope = nodes.sum(normal_slopes,as_vector=True)
    tangent = vector('SUBTRACT',slope,vector('SCALE',normal,vector('DOT_PRODUCT',normal,slope)))
    perturbed = vector('NORMALIZE',vector('ADD',normal,vector('SCALE',tangent,preset['bump'])))
    x,y,z = nodes.components(perturbed)
    nodes.feed(principled.inputs['Normal'],nodes.xyz((x,scalar('MULTIPLY',z,-1.),y)))


def material_library(presets, folder):
    result = {}
    for key, grade in presets.items():
        material = bpy.data.materials.new(grade['label'])
        if key == 'clay':
            clay(material)
        else:
            triplanar(material,{**grade,'id':key},folder)
        material['presentation_grade'] = key
        if key == 'basalt':
            material['provenance'] = 'Alternative visualisation. Basalt is not established for this reconstruction.'
        result[key] = material
    return result


def apply_material(templates, material):
    for mesh in templates:
        # All 207 approved templates have a single indexed, untextured primitive.
        if mesh.materials:
            mesh.materials[0] = material
        else:
            mesh.materials.append(material)
