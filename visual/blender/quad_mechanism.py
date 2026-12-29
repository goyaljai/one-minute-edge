"""Text-free industrial quadrotor body, matched to Remotion's rotor coordinates.

Blender exports the body; Remotion animates the four blades, motor highlights,
camera movement and result labels from the approved frame timeline.
"""

import argparse
import math
import sys

import bpy
from mathutils import Vector


def arguments():
    p = argparse.ArgumentParser()
    p.add_argument('--view', choices=('side', 'top'), required=True)
    p.add_argument('--output', required=True)
    p.add_argument('--blend')
    p.add_argument('--size', type=int, default=1024)
    p.add_argument('--samples', type=int, default=72)
    return p.parse_args(sys.argv[sys.argv.index('--')+1:])


def finish(name, rgb, metal=0, rough=.4, grain=0):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*rgb, 1)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    surface = nodes.get('Principled BSDF')
    surface.inputs['Base Color'].default_value = (*rgb, 1)
    surface.inputs['Metallic'].default_value = metal
    surface.inputs['Roughness'].default_value = rough
    if grain:
        texture = nodes.new('ShaderNodeTexNoise')
        texture.inputs['Scale'].default_value = grain
        texture.inputs['Detail'].default_value = 3
        bump = nodes.new('ShaderNodeBump')
        bump.inputs['Strength'].default_value = .12
        bump.inputs['Distance'].default_value = .012
        mat.node_tree.links.new(texture.outputs['Fac'], bump.inputs['Height'])
        mat.node_tree.links.new(bump.outputs['Normal'], surface.inputs['Normal'])
    return mat


def box(name, place, size, bevel, mat):
    bpy.ops.mesh.primitive_cube_add(size=1, location=place)
    obj = bpy.context.object
    obj.name = name
    obj.dimensions = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    obj.data.use_auto_smooth = True
    edge = obj.modifiers.new('machined edges', 'BEVEL')
    edge.width = bevel
    edge.segments = 4
    obj.modifiers.new('weighted normals', 'WEIGHTED_NORMAL')
    obj.data.materials.append(mat)
    return obj


def cylinder(name, place, radius, depth, mat, vertices=48):
    bpy.ops.mesh.primitive_cylinder_add(vertices=vertices, radius=radius, depth=depth, location=place)
    obj = bpy.context.object
    obj.name = name
    obj.data.use_auto_smooth = True
    edge = obj.modifiers.new('machined rim', 'BEVEL')
    edge.width = min(.025, depth/4)
    edge.segments = 3
    obj.modifiers.new('weighted normals', 'WEIGHTED_NORMAL')
    obj.data.materials.append(mat)
    return obj


def beam(name, start, end, radius, mat, vertices=12):
    delta = Vector(end)-Vector(start)
    obj = cylinder(name, (Vector(start)+Vector(end))/2, radius, delta.length, mat, vertices)
    obj.rotation_euler = delta.to_track_quat('Z', 'Y').to_euler()
    return obj


def area(name, place, energy, size, rgb):
    light = bpy.data.lights.new(name, 'AREA')
    light.energy = energy
    light.shape = 'DISK'
    light.size = size
    light.color = rgb
    obj = bpy.data.objects.new(name, light)
    bpy.context.collection.objects.link(obj)
    obj.location = place
    obj.rotation_euler = (Vector((0, 0, 0))-obj.location).to_track_quat('-Z', 'Y').to_euler()


def main():
    a = arguments()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    carbon = finish('matte woven carbon', (.022, .047, .058), .18, .52, 90)
    chassis = finish('dark anodized alloy', (.045, .109, .142), .57, .35, 55)
    steel = finish('brushed motor alloy', (.28, .38, .39), .76, .29, 85)
    copper = finish('restrained copper signal wire', (.78, .27, .09), .64, .33, 90)
    cream = finish('ivory motor identifier', (.79, .82, .72), .22, .36)
    teal = finish('sensor glass', (.12, .66, .63), .36, .23)

    # The open sandwich chassis exposes its standoffs instead of resembling a toy box.
    box('lower carbon plate', (0, 0, .07), (1.16, .80, .09), .075, carbon)
    box('upper carbon plate', (0, 0, .33), (1.12, .76, .085), .07, chassis)
    for x in (-.44, .44):
        for y in (-.29, .29):
            cylinder('aluminum standoff', (x, y, .20), .045, .23, steel, 24)
            cylinder('chassis screw', (x, y, .38), .033, .016, cream, 16)
    box('low-profile battery', (0, 0, .48), (.78, .55, .20), .045, carbon)
    box('battery strap', (0, 0, .60), (.105, .57, .028), .012, teal)
    box('front sensor housing', (0, -.45, .24), (.29, .18, .18), .025, chassis)
    cylinder('front optical lens', (0, -.56, .24), .085, .022, teal)

    for sx in (-1, 1):
        for sy in (-1, 1):
            x, y = sx*1.33, sy*.98
            beam('carbon structural arm', (sx*.37, sy*.23, .19), (x, y, .19), .090, carbon)
            beam('copper motor lead', (sx*.39, sy*.22, .27), (sx*1.18, sy*.86, .27), .018, copper, 12)
            box('ESC module', (sx*.85, sy*.61, .24), (.22, .15, .08), .018, chassis)
            cylinder('motor can', (x, y, .21), .22, .28, steel)
            cylinder('motor shroud', (x, y, .32), .235, .11, chassis)
            cylinder('motor rim', (x, y, .39), .20, .035, copper)
            cylinder('motor cap', (x, y, .43), .16, .055, cream)
            cylinder('rotor hub', (x, y, .48), .075, .055, carbon, 32)
            for angle in (0, math.pi/2, math.pi, 3*math.pi/2):
                cylinder('motor fastener', (x+.17*math.cos(angle), y+.17*math.sin(angle), .47),
                         .014, .016, carbon, 12)
    for sx in (-1, 1):
        beam('landing rail', (sx*.45, -.42, -.16), (sx*.45, .42, -.16), .037, carbon)
        for sy in (-1, 1):
            beam('landing leg', (sx*.45, sy*.31, .05), (sx*.45, sy*.31, -.16), .025, steel)

    camera_data = bpy.data.cameras.new('matched orthographic camera')
    camera = bpy.data.objects.new('matched orthographic camera', camera_data)
    bpy.context.collection.objects.link(camera)
    camera.location = (0, -5.8, 3.5) if a.view == 'side' else (0, 0, 8)
    camera.rotation_euler = (Vector((0, 0, .2))-camera.location).to_track_quat('-Z', 'Y').to_euler()
    camera_data.type = 'ORTHO'
    camera_data.ortho_scale = 4.32
    bpy.context.scene.camera = camera
    area('soft warm key', (-3.2, -3.5, 5.5), 850, 4.0, (1.0, .82, .70))
    area('cool rear rim', (3.0, 2.3, 4.4), 1100, 3.2, (.62, .84, 1.0))
    area('overhead fill', (0, 0, 7), 500, 5.0, (1, 1, 1))
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = a.samples
    scene.cycles.use_denoising = False  # This Blender build omits OpenImageDenoiser.
    scene.render.resolution_x = a.size
    scene.render.resolution_y = a.size
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGBA'
    scene.render.filepath = a.output
    scene.view_settings.view_transform = 'Filmic'
    scene.view_settings.look = 'Medium High Contrast'
    if a.blend:
        bpy.ops.wm.save_as_mainfile(filepath=a.blend)
    bpy.ops.render.render(write_still=True)


if __name__ == '__main__':
    main()
