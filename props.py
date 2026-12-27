"""Original reusable three-dimensional objects for the Signal Workshop."""
import bpy, sys, math
from pathlib import Path
from mathutils import Vector

root = Path(__file__).resolve().parent
sys.path.insert(0,str(root))
out = Path(sys.argv[sys.argv.index('--')+1])
exec((root/'bit.py').read_text().split("body = pivot(")[0].replace('mode = sys.argv[-1]',"mode = 'props'"))
s.cycles.samples = 6
s.cycles.use_denoising = False
bpy.context.view_layer.cycles.use_denoising = False
s.render.film_transparent = True
s.render.resolution_x = s.render.resolution_y = 420
bpy.ops.object.camera_add(location=(0,-10,2.8))
cam=s.camera=bpy.context.object
cam.data.type='ORTHO'
cam.data.ortho_scale=4.45
cam.rotation_euler=(Vector((0,0,0))-cam.location).to_track_quat('-Z','Y').to_euler()
for pos,color,energy in [((-4,-4,4),(.7,.9,1),1200),((4,1,4),(1,.45,.13),1800),((-3,3,0),(.15,.65,1),1300)]:
    bpy.ops.object.light_add(type='AREA',location=pos)
    light=bpy.context.object
    light.data.energy=energy
    light.data.color=color
    light.data.shape='DISK'
    light.data.size=4
    light.rotation_euler=(-light.location).to_track_quat('-Z','Y').to_euler()
def disc(x,y,z,r,d,material,parent):
    obj=rod((x,y,z),r,d,material,parent)
    obj.rotation_euler.x=math.pi/2
    return obj
def phone(o):
    cube((0,0,0),(1.93,.36,3.69),steel,.17,o)
    cube((0,-.075,0),(1.85,.35,3.62),dark,.17,o)
    cube((0,-.18,0),(1.71,.18,3.48),glass,.08,o)
    cube((0,-.28,1.49),(.69,.038,.145),dark,.018,o)
    for i in range(3):
        cube((0,-.285,-.7+i*.65),(1.28,.12,.4),mint if i==2 else steel,.055,o)
    for j in range(3):
        disc(-.35+.35*j,-.38,.6,.068,.08,white,o)
    o.rotation_euler.z=-.37
    o.rotation_euler.y=.13
def chip(o):
    cube((0,0,0),(2.66,.55,2.66),dark,.16,o)
    cube((0,-.3,0),(2.25,.23,2.25),steel,.09,o)
    for i in range(5):
        for side in [-1,1]:
            cube((side*1.46,0,-1+i*.5),(.55,.18,.25),gold,.05,o)
            cube((-1+i*.5,0,side*1.46),(.25,.18,.55),gold,.05,o)
    for i in range(3):
        for j in range(3):
            cube((-.68+.68*i,-.48,-.68+.68*j),(.51,.17,.51),mint if i==j else glass,.06,o)
    o.rotation_euler.z=.29
    o.rotation_euler.y=-.19
def timer(o):
    disc(0,0,0,1.61,.68,steel,o)
    disc(0,-.22,0,1.54,.42,dark,o)
    disc(0,-.42,0,1.4,.23,glass,o)
    for i in range(12):
        a=i*math.pi/6
        m=cube((1.19*math.sin(a),-.56,1.19*math.cos(a)),(.06,.07,.21),mint,.022,o)
        m.rotation_euler.y=a
    cube((0,0,1.72),(.56,.5,.37),gold,.09,o)
    cube((0,-.59,.45),(.11,.07,1.16),amber,.027,o)
    disc(0,-.63,0,.186,.1,white,o)
    o.rotation_euler.z=-.19
def book(o):
    cube((0,0,0),(3.24,.42,2.65),gold,.16,o)
    for x in [-.76,.76]:
        cube((x,-.27,.04),(1.45,.32,2.44),shell,.12,o)
        for j in range(5):
            cube((x,-.441,-.7+.36*j),(1.01,.045,.1),steel,.018,o)
    cube((0,-.46,0),(.12,.12,2.55),gold,.04,o)
    o.rotation_euler.z=.34
    o.rotation_euler.y=-.18
def slots(o):
    for i in range(4):
        cube((0,0,-1.17+.78*i),(3,.9,.66),gold,.18,o)
        cube((0,-.46,-1.17+.78*i),(2.3,.09,.16),amber,.035,o)
    o.rotation_euler.z=.42
def one(o):
    for i in range(4):
        cube((0,0,-1.17+.78*i),(3,.9,.66),steel if i else mint,.18,o)
        cube((0,-.46,-1.17+.78*i),(2.3,.09,.16),dark if i else white,.035,o)
    o.rotation_euler.z=.42
def target(o):
    for i in range(5):
        disc(0,-.1*i,0,1.67-i*.33,.32,(gold,shell,dark,mint,glass)[i],o)
    o.rotation_euler.z=.36
def chat(o):
    cube((0,0,.2),(3.52,.76,2.62),shell,.34,o)
    cube((.66,0,-1),(.7,.6,.8),shell,.2,o).rotation_euler.y=.38
    for x in [-.8,0,.8]:
        disc(x,-.39,.22,.225,.2,dark,o)
    o.rotation_euler.z=-.33
    o.rotation_euler.y=.15
def stack(o):
    base=pivot("base",(0,0,0),o)
    cube((0,0,-.75),(3.1,1.1,1.6),steel,.17,base)
    cube((0,-.61,-.75),(2.8,.18,1.28),dark,.12,base)
    for i in range(5):
        for j in range(2):
            cube((-.99+i*.49,-.715,-1.04+j*.53),(.34,.1,.33),shell,.045,base)
    for layer,m in enumerate((mint,gold)):
        part=pivot("adapter"+str(layer),(0,0,0),o)
        z=.5+layer*.82
        cube((0,0,z),(2.6,.89,.61),m,.12,part)
        for i in range(4):
            cube((-.82+i*.55,-.455,z),(.32,.075,.23),glass,.045,part)
    o.rotation_euler.z=.24
    o.rotation_euler.y=-.1

def box(o):
    cube((0,0,0),(2.8,2.3,2.1),gold,.12,o)
    cube((0,0,1.07),(2.88,2.38,.13),shell,.04,o)
    cube((0,0,1.16),(.49,2.4,.05),mint,.015,o)
    cube((0,-1.16,0),(.49,.04,2.1),mint,.015,o)
    cube((.78,-1.18,.44),(.86,.05,.57),shell,.04,o)
    for i in range(6):
        cube((.47+i*.122,-1.22,.44),(.045,.02,.36),dark,.006,o)
    o.rotation_euler.z=.46
    o.rotation_euler.y=-.09

def mug(o):
    ceramic=paint('Ceramic','e8f4ff',.05,.22)
    rod((-.24,0,0),1.13,2.2,ceramic,o)
    rod((-.24,0,1.09),1.06,.08,dark,o)
    rod((-.24,0,-.6),1.14,.27,gold,o)
    bpy.ops.mesh.primitive_torus_add(major_radius=.66,minor_radius=.16)
    handle=place(bpy.context.object,(.9,0,0),ceramic,o)
    handle.rotation_euler.x=math.pi/2
    for face in handle.data.polygons:
        face.use_smooth=True
    o.rotation_euler.z=-.26
    o.rotation_euler.y=-.08

def quad(o):
    wood=paint('Wood','b3743f',.03,.55)
    for direction in (-1,1):
        arm=cube((0,0,0),(3.72,.31,.17),wood,.045,o)
        arm.rotation_euler.z=direction*math.pi/4
        for side in (-1,1):
            # One speed controller on each arm, between the board and motor.
            controller=cube((side*.66,side*.66*direction,.11),(.48,.24,.12),dark,.025,o)
            controller.rotation_euler.z=direction*math.pi/4
            for rib in (-.12,0,.12):
                x=side*.66+rib
                fin=cube((x,x*direction,.18),(.042,.21,.046),steel,.01,o)
                fin.rotation_euler.z=direction*math.pi/4
    for x in (-1.2,1.2):
        for y in (-1.2,1.2):
            rod((x,y,.12),.3,.32,dark,o)
            rod((x,y,.3),.25,.17,steel,o)
            rod((x,y,.4),.17,.09,gold,o)
            for j in range(6):
                a=j*math.pi/3
                rod((x+.21*math.cos(a),y+.21*math.sin(a),.38),.035,.04,amber,o)
    cube((0,0,.12),(1.22,1.06,.21),dark,.06,o)
    cube((0,0,.27),(.94,.84,.1),glass,.03,o)
    cube((0,0,.35),(.4,.43,.09),steel,.02,o)
    for x in (-.37,.37):
        for y in (-.33,.33):
            rod((x,y,.34),.05,.1,mint,o)
    cube((0,.57,.2),(.22,.16,.09),gold,.02,o)
    rod((0,0,-.22),.27,.26,glass,o)
    rod((0,0,-.36),.11,.1,steel,o)

def blade(o):
    for sign in (-1,1):
        fin=ball((sign*.43,0,0),(.49,.115,.038),shell,o)
        fin.rotation_euler.z=sign*.18
    rod((0,0,.06),.15,.16,dark,o)
    rod((0,0,.16),.075,.045,gold,o)

for draw in (quad,blade) if sys.argv[-1]=='flight' else (mug,box,stack,quad,blade):
    if draw in (quad,blade):
        cam.location=(0,0,10)
        cam.rotation_euler=(0,0,0)
        cam.data.ortho_scale=4.45 if draw==quad else 2.0
    o=pivot(draw.__name__,(0,0,0))
    draw(o)
    s.render.filepath=str(out/(draw.__name__+'.png'))
    bpy.ops.render.render(write_still=True)
    if draw==quad:
        cam.location=(0,-10,3.8)
        cam.rotation_euler=(-cam.location).to_track_quat('-Z','Y').to_euler()
        s.render.filepath=str(out/'quad-side.png')
        bpy.ops.render.render(write_still=True)
    for group in o.children if draw==stack else ():
        for other in o.children:
            for mesh in other.children:
                mesh.hide_render=other!=group
        s.render.filepath=str(out/('stack-'+group.name+'.png'))
        bpy.ops.render.render(write_still=True)
    for group in list(o.children):
        for child in list(group.children):
            bpy.data.objects.remove(child,do_unlink=True)
        bpy.data.objects.remove(group,do_unlink=True)
    bpy.data.objects.remove(o,do_unlink=True)
