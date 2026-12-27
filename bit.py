"""Original Signal Workshop rig. Render reusable pose plates and a character sheet."""
import bpy, sys, math, json
from pathlib import Path
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view

out = Path(sys.argv[sys.argv.index('--')+1]).resolve()
mode = sys.argv[-1]
bpy.ops.wm.read_factory_settings(use_empty=True)
s = bpy.context.scene
s.render.engine = 'CYCLES'
s.cycles.samples = 10 if mode == 'hero' else 4
s.cycles.use_denoising = True
s.render.resolution_percentage = 100
s.render.image_settings.file_format = 'PNG'
s.world = bpy.data.worlds.new('Workshop')
s.world.color = (.046,.06,.12)
s.view_settings.view_transform = 'AgX'
s.view_settings.look = 'AgX - Medium High Contrast'

def paint(name, color, metal=.2, rough=.32, glow=0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    n = mat.node_tree.nodes.get('Principled BSDF')
    rgb = tuple((int(color[i:i+2],16)/255)**2.2 for i in (0,2,4))+(1,)
    n.inputs['Base Color'].default_value = rgb
    n.inputs['Metallic'].default_value = metal
    n.inputs['Roughness'].default_value = rough
    n.inputs['Emission Color'].default_value = rgb
    n.inputs['Emission Strength'].default_value = glow
    return mat

shell = paint('Porcelain','e8f1fc',.3)
dark = paint('Graphite','20233a',.6)
glass = paint('Midnight visor','061227',.22,.18)
mint = paint('Ion','42ffe4',.1,.25,2)
gold = paint('Tangerine','ff8b27',.22)
amber = paint('Signal','ff8e28',0,.3,3)
steel = paint('Brushed titanium','65758e',.7)
white = paint('Glint','ffffff',0,.2,4)
def place(obj,p,m,parent):
    obj.parent = parent
    obj.location = p
    if m: obj.data.materials.append(m)
    return obj
def pivot(name,p,parent=None):
    obj = bpy.data.objects.new(name,None)
    s.collection.objects.link(obj)
    return place(obj,p,None,parent)
def cube(p,dim,m,r=.08,parent=None):
    bpy.ops.mesh.primitive_cube_add()
    o = place(bpy.context.object,p,m,parent)
    o.dimensions = dim
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    b = o.modifiers.new('Soft bevel','BEVEL')
    b.width = r
    b.segments = 6
    o.modifiers.new('Normals','WEIGHTED_NORMAL')
    return o
def ball(p,dim,m,parent=None):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32,ring_count=16)
    o = place(bpy.context.object,p,m,parent)
    o.scale = dim
    for face in o.data.polygons: face.use_smooth = True
    return o
def rod(p,r,d,m,parent=None):
    bpy.ops.mesh.primitive_cylinder_add(vertices=40,radius=r,depth=d)
    o = place(bpy.context.object,p,m,parent)
    b = o.modifiers.new('Edge','BEVEL')
    b.width = min(r*.3,d*.15)
    b.segments = 3
    return o

body = pivot('Weight shift',(0,0,0))
head = pivot('Head',(0,0,.65),body)
cube((0,0,0),(2.42,1.46,1.76),shell,.57,head)
cube((0,-.4,0),(2.3,1.05,1.57),dark,.46,head)
cube((0,-.49,0),(2.21,1.01,1.48),glass,.46,head)
rod((.53,0,1.05),.047,.42,steel,head)
ball((.53,0,1.27),(.13,)*3,amber,head)
rod((.53,0,.89),.14,.12,dark,head)
eyes, brows, arms = [], [], []
for side in (-1,1):
    x = side*.48
    for delta,r,m in [(0,.354,dark),(.135,.31,gold),(.24,.208,steel),(.31,.127,mint)]:
        ear = rod((side*(1.12+delta),0,.07),r,.18,m,head)
        ear.rotation_euler.y = math.pi/2
    eye = ball((x,-.999,.05),(.175,.026,.258),mint,head)
    eyes.append(eye)
    pupil=ball((x,-1.026,.045),(.078,.014,.124),dark,head)
    pupil.name='Pupil '+str(side)
    glint=ball((x-.035,-1.045,.104),(.031,.012,.038),white,head)
    glint.name='Glint '+str(side)
    brow = cube((x,-.988,.418),(.36,.049,.075),mint,.023,head)
    brows.append(brow)
    for i in range(3):
        cube((side*(.66+.062*i),-.976,-.236),(.035,.04,.082),gold,.015,head).rotation_euler.y = .28
    ball((side*.33,0,-1.74),(.21,.22,.255),dark,body)
    cube((side*.33,-.095,-1.98),(.47,.68,.31),shell,.14,body)
    cube((side*.33,-.095,-2.105),(.48,.69,.1),gold,.045,body)
    shoulder = pivot('Shoulder',(side*.575,0,-.69),body)
    ball((0,0,0),(.206,)*3,gold,shoulder)
    rod((0,0,-.282),.136,.51,dark,shoulder)
    elbow = pivot('Elbow',(0,0,-.52),shoulder)
    ball((0,0,0),(.157,)*3,steel,elbow)
    rod((0,0,-.23),.179,.394,shell,elbow)
    rod((0,0,-.41),.18,.104,gold,elbow)
    wrist = pivot('Wrist',(0,0,-.59),elbow)
    ball((0,0,0),(.22,.16,.21),dark,wrist)
    for i in (-1,0,1):
        finger = cube((i*.102,-.02,-.199),(.095,.15,.24),shell,.046,wrist)
        finger.rotation_euler.y = -.19*i
    ball((-side*.179,-.052,-.078),(.083,.093,.14),shell,wrist)
    arms.append((shoulder,elbow,wrist))
rod((0,0,-.38),.29,.48,dark,body)
cube((0,0,-1.05),(1.25,.92,1.18),shell,.4,body)
cube((0,-.416,-1.01),(.8,.17,.67),dark,.08,body)
for i in range(3):
    cube((.14*(i-1),-.513,-1.01),(.083,.04,.347),mint,.018,body).rotation_euler.y = .45
rod((0,0,-1.55),.438,.16,dark,body)
mouth = ball((0,-1.01,-.31),(.16,.018,.039),mint,head)
mouth.shape_key_add(name='Rest')
for name,scale in [('Open',3.2),('Round',2.1),('Closed',.37)]:
    key = mouth.shape_key_add(name=name)
    for v in key.data:
        v.co.z *= scale
        if name=='Round': v.co.x *= .55

def pose(i):
    body.rotation_euler.y = [-.05,.045,-.08,.07,-.04,.05][i%6]
    head.rotation_euler = (.04*math.sin(i),.1*math.cos(i*2),.09*math.sin(i*1.4))
    for j,(a,b,c) in enumerate(arms):
        side = j*2-1
        angle = [[.25,1.2],[.9,.24],[.35,1.52],[.75,.8],[.48,1.3],[1.03,1.05]][i%6][j]
        a.rotation_euler.y = -side*angle
        b.rotation_euler.y = -side*(.4+angle*.65)
        c.rotation_euler.y = side*.25
        brows[j].rotation_euler.y = side*(.13+.23*math.sin(i+j))
        eyes[j].scale.z = .21+.055*math.cos(i+j)
        gaze=(.045 if i%6 in (0,4) else -.045 if i%6==1 else 0)
        bpy.data.objects['Pupil '+str(side)].location.x=side*.48+gaze
        bpy.data.objects['Glint '+str(side)].location.x=side*.48+gaze-.035
    if i==6: body.rotation_euler.z = 1.57
    if i==7: body.rotation_euler.z = -.53
    if i==8:
        for eye in eyes: eye.scale.z = .022
    if i==9: mouth.data.shape_keys.key_blocks['Open'].value=1

def point(o,p):
    o.rotation_euler = (Vector(p)-o.location).to_track_quat('-Z','Y').to_euler()
def light(p,color,power,size):
    bpy.ops.object.light_add(type='AREA',location=p)
    o = bpy.context.object
    o.data.color = color
    o.data.energy = power
    o.data.shape = 'DISK'
    o.data.size = size
    point(o,(0,0,0))
light((-4,-5,6),(.77,.91,1),1000,4)
light((4,1,4),(1,.39,.1),1500,3)
light((-4,1,2),(.13,.71,1),1100,2)
light((1,-6,-1),(.45,.63,1),220,4)
bpy.ops.object.camera_add(location=(0,-10,-.35))
cam = s.camera = bpy.context.object
cam.data.type = 'ORTHO'
cam.data.ortho_scale = 5.6
point(cam,(0,0,-.35))
def render(name):
    s.render.filepath = str(out/(name+'.png'))
    bpy.ops.render.render(write_still=True)

if mode=='action':
    s.render.film_transparent=True
    # The compositor draws the timed mouth over this clean visor.
    mouth.hide_render=True
    s.render.resolution_x=s.render.resolution_y=540
    s.cycles.samples=3
    locations={}
    for i in range(6):
        for step in range(5):
            pose(i)
            phase=step/4
            head.rotation_euler.y+=.08*math.sin(phase*math.pi)
            head.rotation_euler.z+=.11*(phase-.5)
            body.rotation_euler.y+=.026*math.sin(phase*math.pi)
            for j,(a,b,c) in enumerate(arms):
                side=j*2-1
                a.rotation_euler.y+=side*.24*(1-phase)
                b.rotation_euler.y-=side*.23*phase
                c.rotation_euler.z=side*.2*math.sin(phase*math.pi)
                brows[j].rotation_euler.y+=side*.11*phase
                if step==2:
                    eyes[j].scale.z=.024
                    bpy.data.objects['Glint '+str(side)].hide_render=True
                    bpy.data.objects['Pupil '+str(side)].hide_render=True
                else:
                    bpy.data.objects['Glint '+str(side)].hide_render=False
                    bpy.data.objects['Pupil '+str(side)].hide_render=False
            bpy.context.view_layer.update()
            p=world_to_camera_view(s,cam,mouth.matrix_world.translation)
            name=f'action{i}-{step}'
            locations[name]=[p.x,1-p.y]
            render(name)
    (out/'action.json').write_text(json.dumps(locations))
elif mode=='hero':
    pose(0)
    body.rotation_euler.z = -.24
    head.rotation_euler.y = -.13
    cam.data.ortho_scale = 5
    cam.location = (0,-10,.73)
    point(cam,(0,0,-.22))
    s.render.resolution_x = 1100
    s.render.resolution_y = 900
    cube((0,3,0),(16,.3,12),dark)
    for i in range(-5,6):
        cube((i*1.2,2.7,0),(1.1,.4,12),glass,.1)
        cube((i*1.2,2.45,0),(.034,.04,12),mint if i<0 else amber,.01)
    cube((0,0,-2.33),(14,9,.38),steel)
    for i in range(4):
        cube((-2.35,0,-1.99+i*.36),(.91,.84,.31),mint if i==3 else dark,.07)
        cube((-2.35,-.431,-1.99+i*.36),(.65,.03,.051),mint,.012)
    for i in range(3):
        cube((2.59,.5,-1.9+i*.48),(1.04,1,.43),gold,.1)
    render('workshop')
else:
    s.render.film_transparent = True
    s.render.resolution_x = s.render.resolution_y = 540
    locations = {}
    for i in range(10):
        pose(i)
        bpy.context.view_layer.update()
        p = world_to_camera_view(s,cam,mouth.matrix_world.translation)
        locations[i] = [p.x,1-p.y]
        render('pose'+str(i))
    (out/'anchors.json').write_text(json.dumps(locations))
    bpy.ops.wm.save_as_mainfile(filepath=str(out/'Bit.blend'))
