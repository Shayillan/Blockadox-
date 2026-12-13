"""Render Phase 10 set overviews or a 4-second EEVEE test. Blender -- <directory> [tour|sets|moods]."""
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from blockadox.environments import environment, props, blocks
from blockadox.render import stage
from blockadox.camera_light import lighting

args = sys.argv[sys.argv.index('--')+1:]
out = Path(args[0])
mode = args[1] if len(args)>1 else 'sets'


def scene_for(name, preset=None):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    cam, target = stage.setup(scene,800,450,8,ground=False)
    env = environment.build(name)
    bpy.context.view_layer.update()
    indoor = 'room' in env['spec']
    lighting.apply(scene,preset or ('indoor' if indoor else 'day'),env)
    if indoor:
        w = env['spec']['room']['size'][0]
        cam.location, target.location, cam.data.lens = (.65,-w*.97,3.05),(0,.25,1.1),23
    else:
        cam.location, target.location, cam.data.lens = {
            'park':((3.1,-7.7,3.25),(0,3.6,1.32),26),
            'street':((-5,-7,3.05),(0,8,2.65),23),
            'house':((5,-10,3.5),(0,2,2.05),29)}[name]
    return scene,cam,target,env


def still(scene, name):
    scene.render.filepath = str(out/(name+'.png'))
    bpy.ops.render.render(write_still=True)


def tour():
    scene,cam,target,env = scene_for('house','mysterious')
    scene.render.resolution_x,scene.render.resolution_y = 360,640
    scene.frame_start,scene.frame_end = 1,120
    scene.render.filepath = str(out/'gate_')
    cam.data.lens = 32
    coll = env['collection']
    arch,_ = props.build('rift',coll,(0,-2.48,0))
    glow = lighting._add(scene,'Gate','POINT',(0,-2.96,1.4),energy=0,color=(.16,.88,1))
    glow.data.shadow_soft_size = .86
    glow.data.use_shadow = False
    for frame,power in [(1,0),(27,0),(52,260),(63,123),(88,204),(120,160)]:
        glow.data.energy=power
        glow.data.keyframe_insert('energy',frame=frame)
    for frame,size in [(1,.001),(21,.001),(50,1.04),(58,1)]:
        arch.scale=(1,1,size)
        arch.keyframe_insert('scale',frame=frame)
    for frame,loc,aim in [(1,(2.25,-11,3.1),(0,-.7,1.9)),(59,(.56,-8.5,1.84),(0,-2,1.64)),
                          (120,(-.74,-7.35,1.1),(0,-2.35,1.49))]:
        for obj,pt in [(cam,loc),(target,aim)]:
            obj.location=pt
            obj.keyframe_insert('location',frame=frame)
    cube=blocks.build_mesh('W10_Spark',[(0,0,0,.052,.052,.052,'neon')])
    for i in range(26):
        spark=blocks.add_object('Spark',cube,coll)
        for j in range(10):
            u=j/9
            angle=math.tau*(u*.58+i/26)
            spark.location=(.76*math.cos(angle),-2.55+.46*math.sin(angle),.18+2.5*u)
            spark.scale=(math.sin(math.pi*u),)*3
            for channel in ('location','scale'):
                spark.keyframe_insert(channel,frame=33+2*i+j*7)
    bpy.ops.render.render(animation=True)


if mode=='tour':
    tour()
elif mode=='moods':
    for preset in ('day','night','mysterious'):
        still(scene_for('house',preset)[0],preset)
else:
    for path in sorted(environment.SPEC_DIR.glob('*.json')):
        if mode in ('sets',path.stem) or (mode=='rooms' and 'room' in environment.load_spec(path.stem)):
            still(scene_for(path.stem)[0],path.stem)
