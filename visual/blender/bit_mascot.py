"""Build and render a reusable, transparent Bit character audition.

Run: blender -b -t 1 --python visual/blender/bit_mascot.py -- \
  --output /tmp/bit-idle.png --action idle --frame 1 --save-blend /tmp/bit.blend

The model is an original reconstruction of the existing channel mascot. The
camera, materials and lighting are fixed across actions so clips can be reused.
"""

import argparse
import math
import sys

import bpy
from mathutils import Vector


def args():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', required=True)
    parser.add_argument('--save-blend')
    parser.add_argument('--action', choices=('idle', 'talk', 'greet', 'point', 'point_up', 'think', 'celebrate'), default='idle')
    parser.add_argument('--frame', type=int, default=1)
    parser.add_argument('--frame-end', type=int)
    parser.add_argument('--frame-step', type=int, default=1)
    parser.add_argument('--mouthless', action='store_true', help='Leave the face clear for narration-timed Remotion visemes')
    parser.add_argument('--directed', action='store_true', help='Aim the eyes toward the teaching object during pointing')
    parser.add_argument('--size', type=int, default=640)
    parser.add_argument('--samples', type=int, default=24)
    parser.add_argument('--engine', choices=('cycles', 'eevee'), default='cycles')
    return parser.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])


def material(name, color, metallic=0, roughness=.38, emission=0):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*color, 1)
    mat.use_nodes = True
    surface = mat.node_tree.nodes.get('Principled BSDF')
    surface.inputs['Base Color'].default_value = (*color, 1)
    surface.inputs['Metallic'].default_value = metallic
    surface.inputs['Roughness'].default_value = roughness
    if emission:
        surface.inputs['Emission Color'].default_value = (*color, 1)
        surface.inputs['Emission Strength'].default_value = emission
    return mat


def rounded(name, xyz, dims, radius, mat, parent=None):
    bpy.ops.mesh.primitive_cube_add(size=1, location=xyz)
    obj = bpy.context.object
    obj.name = name
    obj.dimensions = dims
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    obj.data.use_auto_smooth = True
    bevel = obj.modifiers.new('Soft machined edges', 'BEVEL')
    bevel.width = radius
    bevel.segments = 6
    obj.modifiers.new('Weighted corner normals', 'WEIGHTED_NORMAL')
    obj.data.materials.append(mat)
    if parent:
        obj.parent = parent
        obj.matrix_parent_inverse = parent.matrix_world.inverted()
    return obj


def sphere(name, xyz, scale, mat, parent=None):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=1, location=xyz)
    obj = bpy.context.object
    obj.name = name
    obj.scale = scale
    for poly in obj.data.polygons:
        poly.use_smooth = True
    obj.data.materials.append(mat)
    if parent:
        obj.parent = parent
        obj.matrix_parent_inverse = parent.matrix_world.inverted()
    return obj


def rod(name, start, end, radius, mat, parent=None):
    start, end = Vector(start), Vector(end)
    middle = (start + end) / 2
    bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=radius, depth=(end - start).length, location=middle)
    obj = bpy.context.object
    obj.name = name
    obj.rotation_euler = (end - start).to_track_quat('Z', 'Y').to_euler()
    obj.data.use_auto_smooth = True
    bevel = obj.modifiers.new('Rounded ends', 'BEVEL')
    bevel.width = radius * .48
    bevel.segments = 4
    obj.modifiers.new('Weighted normals', 'WEIGHTED_NORMAL')
    obj.data.materials.append(mat)
    if parent:
        obj.parent = parent
        obj.matrix_parent_inverse = parent.matrix_world.inverted()
    return obj


def smile_curve(name, points, mat, parent=None):
    curve = bpy.data.curves.new(name, 'CURVE')
    curve.dimensions = '3D'
    curve.bevel_depth = .024
    curve.bevel_resolution = 3
    spline = curve.splines.new('BEZIER')
    spline.bezier_points.add(len(points) - 1)
    for point, xyz in zip(spline.bezier_points, points):
        point.co = xyz
        point.handle_left_type = 'AUTO'
        point.handle_right_type = 'AUTO'
    obj = bpy.data.objects.new(name, curve)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat)
    if parent:
        obj.parent = parent
        obj.matrix_parent_inverse = parent.matrix_world.inverted()
    return obj


def parent_at(name, xyz, parent=None):
    obj = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(obj)
    obj.location = xyz
    if parent:
        obj.parent = parent
    return obj


def target(obj, point):
    direction = Vector(point) - obj.location
    obj.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()


def build():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    shell = material('warm pearl ceramic', (.79, .83, .88), .22, .27)
    rim = material('soft pearl edge', (.94, .95, .98), .12, .24)
    navy = material('midnight blue structure', (.025, .07, .16), .42, .29)
    glass = material('deep blue screen glass', (.006, .028, .085), .28, .12)
    cyan = material('aqua expression', (.39, .98, .99), .08, .23, .72)
    pupil = material('ink pupil', (.004, .035, .11), .15, .18)
    amber = material('warm amber enamel', (1, .48, .055), .35, .22)
    copper = material('soft peach cheek', (1, .32, .12), .08, .45)

    root = parent_at('Bit motion root', (0, 0, 0))
    rounded('torso ceramic shell', (0, 0, 1.04), (1.1, .65, .94), .29, shell, root)
    rounded('chest screen rim', (0, -.364, 1.1), (.75, .11, .50), .10, navy, root)
    rounded('chest glass', (0, -.431, 1.1), (.65, .025, .40), .06, glass, root)
    for n, x in enumerate((-.18, 0, .18)):
        stripe = rounded('aqua chest signal %d' % n, (x, -.45, 1.1), (.085, .035, .28), .035, cyan, root)
        stripe.rotation_euler[1] = -.35
    rounded('neck joint', (0, .02, 1.55), (.34, .37, .24), .08, navy, root)

    head = parent_at('head rig', (0, 0, 2.30), root)
    rounded('navy head housing', (0, 0, 2.30), (2.14, .68, 1.47), .34, navy, head)
    rounded('pearl head faceplate', (0, -.25, 2.31), (2.22, .42, 1.48), .35, rim, head)
    rounded('inner navy gasket', (0, -.481, 2.31), (1.91, .12, 1.24), .29, navy, head)
    rounded('front glass', (0, -.555, 2.31), (1.80, .062, 1.13), .26, glass, head)
    rounded('screen light reflection', (-.48, -.59, 2.74), (.52, .014, .065), .025, shell, head).rotation_euler[1] = -.18
    for sign in (-1, 1):
        sphere('ear cyan bearing', (sign * 1.16, -.13, 2.31), (.19, .26, .27), cyan, head)
        rounded('amber ear cup', (sign * 1.09, -.34, 2.31), (.24, .28, .52), .09, amber, head)
        sphere('eye light', (sign * .43, -.612, 2.32), (.235, .045, .245), cyan, head)
        sphere('pupil', (sign * .43, -.665, 2.30), (.104, .035, .145), pupil, head)
        sphere('eye glint', (sign * .465 - .045, -.700, 2.42), (.045, .012, .075), rim, head)
        brow = rounded('expressive brow', (sign * .45, -.63, 2.75), (.44, .035, .105), .033, cyan, head)
        brow.rotation_euler[1] = sign * .12
        for line in range(2):
            cheek = rounded('cheek accent', (sign * (.73 + line * .09), -.625, 2.08 + line * .025), (.045, .025, .12), .02, copper, head)
            cheek.rotation_euler[1] = sign * .23
    smile = smile_curve('warm listening smile',
        [(-.16, -.633, 2.01), (0, -.643, 1.94), (.16, -.633, 2.01)], cyan, head)
    celebration_smile = smile_curve('wide celebration smile',
        [(-.38, -.645, 2.055), (0, -.655, 1.89), (.38, -.645, 2.055)], cyan, head)
    mouth = [
        sphere('speaking mouth rim', (0, -.637, 1.98), (.17, .025, .095), cyan, head),
        sphere('speaking mouth cavity', (0, -.665, 1.98), (.128, .020, .067), pupil, head),
        sphere('speaking tongue', (0, -.685, 1.935), (.060, .012, .019), copper, head),
    ]
    rod('antenna stem', (0, .04, 3.04), (0, .04, 3.27), .055, navy, head)
    sphere('antenna jewel', (0, .04, 3.34), (.14, .14, .14), amber, head)
    sphere('antenna specular', (-.037, -.078, 3.385), (.042, .016, .043), rim, head)

    arms = {}
    for sign, side in ((-1, 'left'), (1, 'right')):
        shoulder = parent_at(side + ' shoulder rig', (sign * .70, 0, 1.30), root)
        sphere(side + ' amber shoulder', (sign * .73, 0, 1.30), (.24, .25, .24), amber, shoulder)
        rod(side + ' upper arm', (sign * .75, 0, 1.23), (sign * .94, -.03, .85), .15, navy, shoulder)
        elbow = parent_at(side + ' elbow rig', (sign * .94, -.03, .85), shoulder)
        sphere(side + ' elbow bearing', (sign * .94, -.03, .85), (.16, .17, .16), amber, elbow)
        rounded(side + ' forearm shell', (sign * 1.01, -.05, .69), (.29, .31, .35), .12, shell, elbow)
        rounded(side + ' wrist amber band', (sign * 1.02, -.06, .51), (.31, .32, .08), .03, amber, elbow)
        palm = sphere(side + ' navy palm', (sign * 1.02, -.08, .40), (.20, .21, .17), navy, elbow)
        fingers = []
        for index, delta in enumerate((-.11, 0, .11)):
            fingers.append(sphere(side + ' finger %d' % index,
                                  (sign * 1.02 + delta, -.24, .33), (.055, .07, .12), shell, elbow))
        pointer = rod(side + ' pointing finger',
                      (sign * 1.08, -.25, .39), (sign * 1.49, -.25, .39), .055, shell, elbow)
        pointer.hide_render = True
        open_palm = rounded(side + ' open greeting palm',
                            (sign * 1.02, -.22, .36), (.34, .15, .29), .11, shell, elbow)
        open_palm.hide_render = True
        open_fingers = []
        for index, x in enumerate((-.16, -.055, .055, .16)):
            finger = rod(side + ' open greeting finger %d' % index,
                         (sign * 1.02 + x, -.24, .28),
                         (sign * 1.02 + x * 1.32, -.24, .045 + abs(x) * .18),
                         .045, shell, elbow)
            finger.hide_render = True
            open_fingers.append(finger)
        arms[side] = dict(shoulder=shoulder, elbow=elbow, fingers=fingers,
                          pointer=pointer, palm=palm, open_palm=open_palm, open_fingers=open_fingers)
    for sign, side in ((-1, 'left'), (1, 'right')):
        rounded(side + ' navy leg', (sign * .32, .02, .49), (.28, .35, .49), .10, navy, root)
        rounded(side + ' pearl boot', (sign * .35, -.15, .18), (.49, .65, .27), .12, rim, root)
        rounded(side + ' amber sole', (sign * .35, -.18, .075), (.50, .67, .055), .025, amber, root)

    bpy.ops.object.camera_add(location=(2.0, -10.4, 3.6))
    camera = bpy.context.object
    target(camera, (0, 0, 1.65))
    camera.data.type = 'ORTHO'
    camera.data.ortho_scale = 4.16
    bpy.context.scene.camera = camera
    def light(name, xyz, power, color, size):
        bpy.ops.object.light_add(type='AREA', location=xyz)
        obj = bpy.context.object
        obj.name = name
        obj.data.energy = power
        obj.data.color = color
        obj.data.shape = 'DISK'
        obj.data.size = size
        target(obj, (0, 0, 1.8))
    light('large warm key', (-4, -5, 7), 850, (1, .86, .73), 5)
    light('soft cool fill', (4, -3, 4), 520, (.65, .88, 1), 4)
    light('edge rim', (1, 4, 5), 1050, (.65, .87, 1), 3)
    world = bpy.data.worlds.new('dark room reflection')
    bpy.context.scene.world = world
    world.use_nodes = True
    world.node_tree.nodes['Background'].inputs['Color'].default_value = (.22, .33, .40, 1)
    world.node_tree.nodes['Background'].inputs['Strength'].default_value = .48
    return root, head, arms, mouth, smile, celebration_smile


def pose(root, head, arms, mouth, smile, celebration_smile, action, frame, mouthless=False, directed=False):
    phase = frame * math.tau / 72
    def ease(start, end):
        t = max(0, min(1, (frame - start) / (end - start)))
        return t * t * (3 - 2 * t)

    root.location.z = .025 * math.sin(phase)
    head.rotation_euler[1] = .022 * math.sin(phase + .8)
    head.rotation_euler[0] = .018 * math.sin(phase * .55)
    blink = min(1, abs((frame % 96) - 27) / 3)
    for eye in bpy.data.objects:
        if eye.name.startswith(('eye light', 'pupil', 'eye glint')):
            eye.scale.z *= max(.09, blink)
        if eye.name.startswith('expressive brow') and action in ('talk', 'greet'):
            eye.location.z += .025 * math.sin(frame * (math.tau / 30 if action == 'talk' else .14))
    for sign, side in ((-1, 'left'), (1, 'right')):
        # Open palms and a slight outward reach read as a welcome at Reel size.
        arms[side]['shoulder'].rotation_euler[1] = -sign * .48
        arms[side]['palm'].hide_render = True
        for finger in arms[side]['fingers']:
            finger.hide_render = True
        arms[side]['open_palm'].hide_render = False
        for finger in arms[side]['open_fingers']:
            finger.hide_render = False
    for part in mouth:
        part.hide_render = action != 'talk' or mouthless
    smile.hide_render = action in ('talk', 'celebrate') or mouthless
    celebration_smile.hide_render = action != 'celebrate' or mouthless
    if action == 'talk':
        cycle = frame * math.tau / 60
        root.location.z = .025 * math.sin(cycle)
        head.rotation_euler[1] = .022 * math.sin(cycle + .8)
        head.rotation_euler[0] = .055 * math.sin(cycle)
        opening = .70 + .55 * abs(math.sin(frame * .43))
        for part, base in zip(mouth, (.095, .067, .019)):
            part.scale.z = base * opening
        right = max(0, math.sin(cycle)) ** 2
        left = max(0, -math.sin(cycle)) ** 2
        arms['right']['shoulder'].rotation_euler[1] = -.48 - .18 * right
        arms['left']['shoulder'].rotation_euler[1] = .48 + .17 * left
        arms['right']['elbow'].rotation_euler[1] = -.08 * right
        arms['left']['elbow'].rotation_euler[1] = .08 * left
    elif action == 'greet':
        lift = ease(2, 17) * (1 - ease(43, 59))
        swing = math.sin(max(0, frame - 17) * math.tau / 14) * lift
        # The phone occupies screen right in a poster. Wave with the opposite
        # arm, moving the palm up and down in the camera plane twice.
        arms['left']['shoulder'].rotation_euler[1] = .48 + (1.40 + .25 * swing) * lift
        arms['left']['elbow'].rotation_euler[1] = (.55 + .15 * swing) * lift
        arms['left']['elbow'].rotation_euler[2] = -.18 * swing
        head.rotation_euler[1] = .07 * lift
        head.rotation_euler[0] += -.055 * lift
        for brow in bpy.data.objects:
            if brow.name.startswith('expressive brow'):
                brow.location.z += .06 * lift
    elif action == 'point':
        reach = ease(2, 15) * (1 - ease(32, 47))
        arms['right']['shoulder'].rotation_euler[1] = -.48 - .60 * reach
        arms['right']['elbow'].rotation_euler[1] = -.24 * reach
        arms['right']['pointer'].hide_render = reach < .20
        arms['right']['open_palm'].hide_render = reach >= .20
        for finger in arms['right']['open_fingers']:
            finger.hide_render = reach >= .20
        head.rotation_euler[1] = -.055 * reach
        head.rotation_euler[2] = -.08 * reach
    elif action == 'point_up':
        reach = ease(2, 15) * (1 - ease(32, 47))
        # Bring the forearm in front of the visor and aim the fingertip toward
        # the diagram above screen right. The older arm stayed behind the head.
        arms['right']['shoulder'].rotation_euler[1] = -.48 - 1.35 * reach
        arms['right']['shoulder'].location.x = .70 + .25 * reach
        arms['right']['shoulder'].location.y = -.30 * reach
        arms['right']['shoulder'].location.z = 1.30 + .12 * reach
        arms['right']['elbow'].rotation_euler[1] = -.20 * reach
        arms['right']['pointer'].hide_render = reach < .20
        arms['right']['open_palm'].hide_render = reach >= .20
        for finger in arms['right']['open_fingers']:
            finger.hide_render = reach >= .20
        head.rotation_euler[1] = -.13 * reach
        head.rotation_euler[2] = -.06 * reach
        head.rotation_euler[0] -= .09 * reach
        if directed:
            for eye in bpy.data.objects:
                if eye.name.startswith(('pupil', 'eye glint')):
                    eye.location.x += .065 * reach
                    eye.location.z += .045 * reach
    elif action == 'think':
        arrival = ease(3, 21)
        arms['right']['shoulder'].rotation_euler[1] = -.48 - .53 * arrival
        arms['right']['elbow'].rotation_euler[1] = .38 * arrival
        head.rotation_euler[1] = .10 * arrival
        head.rotation_euler[0] += .07 * arrival
    elif action == 'celebrate':
        lift = ease(2, 15) * (1 - ease(45, 60))
        pump = .18 * math.sin(max(0, frame - 15) * .2) * lift
        arms['right']['shoulder'].rotation_euler[1] = -.48 - (1.28 - pump) * lift
        arms['left']['shoulder'].rotation_euler[1] = .48 + (1.28 - pump) * lift
        arms['right']['elbow'].rotation_euler[1] = -.23 * lift
        arms['left']['elbow'].rotation_euler[1] = .23 * lift
        arms['right']['shoulder'].location.y = -.32 * lift
        arms['left']['shoulder'].location.y = -.32 * lift
        root.location.z += .10 * max(0, math.sin(phase)) * lift
        head.rotation_euler[0] -= .055 * lift
        if not mouthless:
            smile.hide_render = lift >= .10
            celebration_smile.hide_render = lift < .10
        for eye in bpy.data.objects:
            if eye.name.startswith(('eye light', 'pupil', 'eye glint')):
                eye.scale.z *= 1 - .36 * lift


if __name__ == '__main__':
    cfg = args()
    scene = bpy.context.scene
    scene.render.engine = 'BLENDER_EEVEE' if cfg.engine == 'eevee' else 'CYCLES'
    if cfg.engine == 'eevee':
        scene.eevee.taa_render_samples = cfg.samples
    else:
        scene.cycles.samples = cfg.samples
        # The VPS Blender package was compiled without OpenImageDenoise.
        scene.cycles.use_denoising = False
    scene.render.film_transparent = True
    scene.render.resolution_x = cfg.size
    scene.render.resolution_y = cfg.size
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGBA'
    scene.view_settings.view_transform = 'AgX'
    frames = range(cfg.frame, cfg.frame_end + 1, cfg.frame_step) if cfg.frame_end else [cfg.frame]
    for frame in frames:
        root, head, arms, mouth, smile, celebration_smile = build()
        pose(root, head, arms, mouth, smile, celebration_smile, cfg.action, frame, cfg.mouthless, cfg.directed)
        scene.render.filepath = cfg.output.format(frame=frame)
        if cfg.save_blend and frame == cfg.frame:
            bpy.ops.wm.save_as_mainfile(filepath=cfg.save_blend)
        bpy.ops.render.render(write_still=True)
