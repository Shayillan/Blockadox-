"""Blender -- <output directory> sheet|combat|transform. Only 360 x 640 / 30 fps."""
import sys
import json
from pathlib import Path
import bpy
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from blockadox import powers
from blockadox.animation import sequencer
from blockadox.camera_light import lighting
from blockadox.render import stage
from blockadox.sequencing.episode import Episode
from blockadox.validate.episode_check import check

out,mode,*only=sys.argv[sys.argv.index('--')+1:]
assert mode in ('sheet','combat','transform')
out=Path(out)
out.mkdir(parents=True,exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
cam,aim=stage.setup(sc,360,640,8,ground=False)
sequencer.load_actions(ROOT/'assets/animations/bdx_anims.blend')
beats=[]
cast={}
over={}
def move(who,name,**kw):
    beats.append({'do':who,('power' if name.split('+')[0] in powers.POWERS else 'action'):name,**kw})

if mode=='sheet':
    cast={'max':{'at':[-.9,-.45],'heading':16}}
    over={'props':[{'prop':'crate','id':'box','pos':[.94,-.45]}]}
    order=['eyes','transform','fire','shield','levitate','fireball','blast','lightning','strike',
           'ice','freeze','shadow','strength','telekinesis','speed','teleport','flight']
    assert set(order)==set(powers.POWERS)
    for k in order:
        opts={}
        if k in powers.HITS or k=='telekinesis': opts['target']='box'
        if k in powers.TRAVEL:opts['target']=[-.9 if k=='teleport' else .98,-1.39]
        move('max',k,dur=1.7,**opts)
elif mode=='combat':
    cast={'max':{'at':[-.65,-.36],'heading':83},'sam':{'at':[.65,-.36],'heading':-81}}
    for a,b in [('punch','block'),('kick','dodge'),('combo','block'),('uppercut','knockback'),
                ('charge','activate'),('air_kick','dodge'),('slam','fall'),('exhausted','get_up'),
                ('cast','block'),('victory','exhausted')]:
        opts={'target':'sam','react_on_hit':False} if a in ('punch','kick','uppercut','combo','air_kick') else {}
        move('max',a,**opts)
        move('sam',b,**{'with':True,'delay':.41 if b=='knockback' else .13 if b=='fall' else 0,'vocal':False})
else:
    cast={'zoe':{'at':[0,-.63],'heading':0}}
    move('zoe','eyes',color='48eece',dur=1.16)
    move('zoe','transform+fire',color='ffc340',dur=2.2)
    move('zoe','levitate+eyes',color='34eac4',dur=2.1)
    move('zoe','victory',dur=1.2)

data={'characters':{n:{} for n in cast},'env_overrides':{'park':over},
      'scenes':[dict(env='park',lighting='mysterious',cast=cast,beats=beats,intro=.3,tail=.36)]}
errors=check(data,json.loads((ROOT/'assets/characters/cast.json').read_text()))
assert not errors,errors
(out/(mode+'.json')).write_text(json.dumps(data,indent=1))
ep=Episode(data)
info=ep.build()
sc.timeline_markers.clear()
sc.camera=cam
lighting.apply(sc,'mysterious',ep.envs['park'],(0,-.4))
tl=ep.timeline(mode)
(out/(mode+'-timeline.json')).write_text(json.dumps(tl,indent=1))
def frame(x,y,z,d,angle=0,pitch=.08):
    cam.data.lens=39
    aim.location=(x,y,z)
    cam.location=(x+angle*d,y-d,z+pitch*d)
if mode=='sheet':
    for e in ep.pulses:
        cue=e['cue']
        k=cue['abilities'][0]
        if only and k not in only: continue
        a=cue['start']
        offset={'strike':23,'lightning':22,'teleport':34,'fireball':27,'flight':25,'speed':28,
                'freeze':32,'ice':28,'strength':37,'shadow':33,'telekinesis':30,'blast':27}.get(k,25)
        sc.frame_set(a+offset)
        frame(0,-.45,1.14,5.65,-.12,.13)
        if k in ('fire','transform','shield'):frame(-.9,-.45,1.21,4.32,-.16)
        if k=='eyes':frame(-.9,-.5,1.6,1.92,-.14,.025)
        if k=='levitate':frame(-.9,-.45,1.69,4.69,-.04)
        if k=='flight':frame(.15,-.95,1.98,5.36,-.13)
        if k=='speed':frame(.02,-1.06,1.0,6.25,-.12)
        if k=='telekinesis':frame(.12,-.45,1.1,6.24,-.14)
        if k=='strength':frame(.34,-.42,1,6.22,-.14)
        if k=='teleport':frame(-.9,-1.32,1.09,4.3,.08)
        sc.render.filepath=str(out/'powers'/(k+'.png'))
        bpy.ops.render.render(write_still=True)
else:
    if mode=='combat':
        frame(0,-.36,1.11,5.16,-.055,.12)
    else:
        for t,z,d,x in [(1,1.65,2,-.1),(36,1.59,2.12,.02),(57,1.18,4.55,.12),
                        (110,1.27,4.9,0),(144,1.83,4.87,-.16),(185,1.1,4.3,.07),(info['frames'],1.29,3.97,.11)]:
            frame(0,-.63,z,d,x)
            for o in (cam,aim):o.keyframe_insert('location',frame=t)
    sc.frame_start,sc.frame_end=1,info['frames']
    sc.render.filepath=str(out/mode/'f_')
    bpy.ops.render.render(animation=True)
