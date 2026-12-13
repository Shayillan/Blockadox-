"""Phase 11. Schedule in episode time, bake after NLA placement. No physics caches."""
import math
import random
import bpy
from mathutils import Vector
from blockadox import powers
from . import combat, sequencer, library

V=Vector
Z=V((0,0,1))
TAU=math.tau
CONTACT={'punch':[12],'kick':[14],'uppercut':[14],'combo':[10,20,31],'air_kick':[17],'slam':[19]}

def schedule(ep,b,en,a,act,start):
    kinds=powers.names(b) if 'power' in b else []
    main=kinds[0] if kinds else act
    length=(combat.CLIPS.get(act) or library.ANIMS[act])['length']
    n=round(30*b.get('dur',1.5 if kinds else length/30))
    end=start+n
    target=b.get('target')
    actor=ep.actors.get(target) if isinstance(target,str) else None
    prop=ep.envs[en]['props'].get(target) if isinstance(target,str) and not actor else None
    base=V((*a.pos,0))
    distance=b.get('range',2.25)
    if target is None:
        h=math.radians(a._h)
        dest=base+V((math.sin(h),-math.cos(h),0))*distance
    else:
        dest=V((*ep.point(en,target),0))
    delta=dest-base
    if 'range' in b and delta.length>distance:
        dest=base+delta.normalized()*distance
        actor=prop=None
    opt={'speed':length/n}
    if target is not None and delta.length>.01 and main not in ('eyes','transform','levitate','teleport'):
        opt['face']=tuple(dest.xy)
        a._h=math.degrees(math.atan2(delta.x,-delta.y))
    if main in powers.TRAVEL:
        if actor or prop:
            dest=dest-(dest-base).normalized()*min(.95,(dest-base).length)
        if main=='flight':
            h=target[2] if isinstance(target,list) and len(target)>2 else 1.28*b.get('size',1)
            opt['travel']=[(0,base),(.16,base),(.35,base.lerp(dest,.22)+Z*h),(.67,base.lerp(dest,.84)+Z*h),(.9,dest),(1,dest)]
        else:
            x,y=(int(n*.48)/n,(int(n*.48)+1)/n) if main=='teleport' else (.26,.73)
            opt['travel']=[(0,base),(x,base),(y,dest),(1,dest)]
        a.pos=tuple(dest.xy)
    elif main=='levitate':
        h=Z*min(distance,1.12*b.get('size',1))
        opt['travel']=[(0,base),(.17,base),(.39,base+h),(.62,base+h*1.1),(.86,base),(1,base)]
    a.add(start,act,n,**opt)
    hit=start+round(n*(.51 if main in ('freeze','ice','strike','lightning','shadow') else .62 if main=='strength' else .69))
    if not kinds and act in CONTACT:
        hit=start+round(n*CONTACT[act][0]/length)
    cue={'who':a.name,'abilities':kinds or [act],'start':start,'impact':hit,'end':end,'target':target}
    ep.pulses.append(dict(cue=cue,rig=a.rig,base=base,dest=dest,actor=actor,prop=prop,b=b))
    if kinds:
        ep.fx('power_up',start,.38)
        for k in kinds:
            ep.fx(powers.POWERS[k][2],hit if k in ('strike','strength') else start+round(n*.36),.64)
        if powers.HITS.intersection(kinds):
            ep.fx('detonate' if main in ('strength','fireball') or b.get('break') else 'clash',hit,.76)
    else:
        for off in CONTACT.get(act,[]):
            f=start+round(n*off/length)
            ep.fx('whoosh',max(start,f-4),.65)
            ep.fx('smash' if act=='slam' else 'clash',f,.79)
        if act in ('block','dodge','cast','dash','fly'): ep.fx('whoosh',start+3,.64)
        if act in ('charge','activate'): ep.fx('power_up',start,.52)
    return start,end,actor

def material(rgb,gain):
    name='FX_'+rgb+'_'+str(round(gain,2))
    mat=bpy.data.materials.get(name)
    if mat: return mat
    mat=bpy.data.materials.new(name)
    p=mat.node_tree.nodes['Principled BSDF']
    c=tuple((v/255)**2.2 for v in bytes.fromhex(rgb))+(1,)
    p.inputs['Base Color'].default_value=c
    p.inputs['Emission Color'].default_value=c
    p.inputs['Emission Strength'].default_value=gain
    p.inputs['Roughness'].default_value=.8
    return mat

def mesh(kind):
    name='FX_'+kind
    me=bpy.data.meshes.get(name)
    if me:return me
    me=bpy.data.meshes.new(name)
    if kind=='ring':
        verts=[(r*math.cos(TAU*i/24),r*math.sin(TAU*i/24),0) for i in range(24) for r in (.951,1)]
        faces=[(i,i+1,(i+3)%48,(i+2)%48) for i in range(0,48,2)]
    elif kind=='gem':
        verts=[(-.5,0,0),(0,.5,0),(.5,0,0),(0,-.5,0),(0,0,-.5),(0,0,.5)]
        faces=[t for i in range(4) for t in [(i,(i+1)%4,4),((i+1)%4,i,5)]]
    else:
        verts=[(x*.5,y*.5,z*.5) for z in (-1,1) for x,y in [(-1,-1),(1,-1),(1,1),(-1,1)]]
        faces=[(0,3,2,1),(4,5,6,7)]+[(i,(i+1)%4,4+(i+1)%4,i+4) for i in range(4)]
    me.from_pydata(verts,[],faces)
    me.materials.append(material('ffffff',1))
    return me

def key(o,k,v,t):
    setattr(o,k,v)
    o.keyframe_insert(k,frame=t)

def visible(o,a,b):
    for t,hide in ((a-1,True),(a,False),(b,False),(b+1,True)):
        key(o,'hide_render',hide,t)
        key(o,'hide_viewport',hide,t)

def pos(scene,rig,bone,t,offset=(0,0,0)):
    scene.frame_set(int(t))
    return rig.matrix_world @ rig.pose.bones[bone].matrix @ V(offset)

class FX:
    def __init__(self,scene,coll,e,k):
        self.scene,self.coll,self.e,self.k=scene,coll,e,k
        b=e['b']
        self.color=str(b.get('color',powers.POWERS.get(k,('','ffac36'))[1])).lstrip('#')
        self.size=b.get('size',1)
        self.power=b.get('intensity',1)
        self.r=random.Random(e['cue']['start']+sum(map(ord,k)))
        self.a,self.h,self.b=[e['cue'][key] for key in ('start','impact','end')]
        self.rig=e['rig']
        self.base=e['base']
        self.dst=e['dest']
        self.center=self.base+Z*1.1
        self.to=self.dst+Z*1.04
        if e['prop']:
            self.to=self.dst+Z*(e['prop'].location.z+e['prop'].dimensions.z*.51)
        if isinstance(b.get('target'),list) and len(b['target'])==3:
            self.to.z=b['target'][2]
        if e['actor']:
            self.to=pos(scene,e['actor'].rig,'torso',self.h,(0,.41,0))
        self.fwd=(self.dst-self.base).normalized()
        if self.fwd.length<.1:self.fwd=V((0,-1,0))
        self.cast=self.a+round((self.b-self.a)*.39)
        self.hand=pos(scene,self.rig,'forearm.R',self.cast,(0,.24,0))
        self.hand=(self.hand+pos(scene,self.rig,'forearm.L',self.cast,(0,.24,0)))/2

    def obj(self,kind,c,gain):
        o=bpy.data.objects.new('FX_'+self.k,mesh(kind))
        self.coll.objects.link(o)
        o.material_slots[0].link='OBJECT'
        o.material_slots[0].material=material(c or self.color,round(gain*self.power,2))
        o.visible_shadow=False
        return o

    def anim(self,points,c=None,gain=1.5,kind='box',rot=None,spin=0):
        o=self.obj(kind,c,gain)
        if rot is not None:o.rotation_euler=rot
        t0,t1=points[0][0],points[-1][0]
        visible(o,t0,t1)
        for t,p,s in points:
            key(o,'location',p,t)
            key(o,'scale',tuple(max(.0001,x) for x in ((s,)*3 if isinstance(s,(int,float)) else s)),t)
            if spin:key(o,'rotation_euler',(spin*t*.05,spin*t*.031,spin*t*.018),t)
        return o

    def line(self,p,q,a,b,w,c=None,g=1.8):
        v=q-p
        if v.length<.0001:return
        self.anim([(a,p,.001),(a+1,(p+q)/2,(w,w,v.length)),(max(a+2,b-1),(p+q)/2,(w*.56,w*.56,v.length)),(max(a+3,b),q,.001)],
                  c,g,rot=v.to_track_quat('Z','Y').to_euler())

    def ring(self,p,t,d,r,normal=Z,c=None):
        self.anim([(t,p,.02),(t+max(1,d//3),p,r*.66),(t+d,p,r)],c,1.7,'ring',normal.to_track_quat('Z','Y').to_euler())

    def burst(self,p,t,smoke=False):
        r=self.size
        self.anim([(t-1,p,.02),(t+1,p,.51*r),(t+6,p,.001)],'fff5be',2.6,'gem')
        self.ring(p,t,10,.82*r,V((0,-1,.18)))
        for i in range(12):
            v=V((self.r.uniform(-1,1),self.r.uniform(-1,1),self.r.uniform(-.6,1))).normalized()*r
            self.anim([(t,p,.01),(t+3,p+v*.43,(.055*r,.055*r,.31*r)),(t+10+i%4,p+v*1.04,.001)],
                      'ffe696' if i%3==0 else None,2,'gem',v.to_track_quat('Z','Y').to_euler())
        if smoke:
            for i in range(7):
                v=V((self.r.uniform(-.54,.54),self.r.uniform(-.42,.42),.34+self.r.random()*.36))*r
                self.anim([(t+2,p,.01),(t+7,p+v*.62,.28*r),(t+18,p+v,.002)],'645466',.12,spin=i)

    def arc(self,p,q,t,end):
        for j in range(t,end,5):
            prev=p
            for i in range(1,8):
                pt=p.lerp(q,i/7)
                if i<7:pt+=V((self.r.uniform(-.16,.16),self.r.uniform(-.11,.11),self.r.uniform(-.21,.21)))*self.size
                self.line(prev,pt,j,min(end,j+6),.044*self.size)
                if i in (2,5):self.line(pt,pt+V((.23*(-1)**i,.05,.31)),j,j+5,.019,'e4fbff')
                prev=pt

    def ground(self,p,t):
        p=V((p.x,p.y,.042))
        self.ring(p,t,13,1.62*self.size)
        for i in range(7):
            angle=i*TAU/7
            v=V((math.cos(angle),math.sin(angle),0))*self.size
            mid=p+v*.62+V((v.y,-v.x,0))*.17
            self.line(p,mid,t,t+22,.033,'251c2d',.06)
            self.line(mid,p+v*1.18,t+2,t+21,.021,'251c2d',.06)
            self.anim([(t,p,.04),(t+6,p+v*.65+Z*.48,.17),(t+15,p+v*1.19,.01)],'94644a',.12,spin=i)
            self.anim([(t,p,.04),(t+5,p+v*.53+Z*.21,.32),(t+16,p+v+Z*.38,.01)],'dfba8b',.19,spin=i)


    def embers(self,p,t,end,flame=False):
        for i in range(22):
            u=TAU*i/22
            v=V((math.cos(u),math.sin(u),0))*self.size
            pt=p+v*(.18 if flame else .65)
            at=t+int((end-t)*self.r.random()*.65)
            d=max(4,int((end-t)*.32))
            w=self.size*(.115 if flame else .056)
            self.anim([(at,pt,.005),(at+d//2,pt+Z*.45,(w,w,w*3)),(at+d,pt+Z*(.79 if flame else 1.94),.001)],
                      ('ffcd37' if flame else 'fff5cd') if i%3==0 else None,1.6,'gem')

    def eyes(self):
        for side in ('L','R'):
            o=self.obj('box',None,3)
            o.parent=self.rig
            o.parent_type='BONE'
            o.parent_bone='eye.'+side
            o.location=(0,-.008,0)
            visible(o,self.a+3,self.b)
            for t,v in [(self.a+3,.001),(self.cast,1),(self.b-4,1),(self.b,.001)]:
                key(o,'scale',(.119*v,.009*v,.051*v),t)

    def travel(self):
        a,b,n,k=self.a,self.b,self.b-self.a,self.k
        if k=='teleport':
            if self.e['b'].get('vanish'):
                for obj in self.rig.children:
                    if obj.type=='MESH':
                        key(obj,'hide_render',False,a+n//2-1)
                        key(obj,'hide_render',True,a+n//2)
                        key(obj,'hide_render',False,next(s['end'] for s in self.e['scenes'] if s['start']<=a<=s['end'])+1)
            for p,t in [(self.base,a),(self.dst,a+n//2)]:
                self.embers(p,t,t+n//2)
                for j in range(3):
                    self.anim([(t+j,p,.14),(t+j+n//5,p+Z,.71*self.size),(t+j+n//2,p+Z*2.2,.03)],kind='ring')
            return
        if k=='speed':
            self.scene.frame_set(a+round(n*.43))
            body=self.rig.children[0]
            me=bpy.data.meshes.new_from_object(body.evaluated_get(bpy.context.evaluated_depsgraph_get()))
            me.materials.clear()
            me.materials.append(material(self.color,.76*self.power))
            for f in me.polygons:f.material_index=0
            for i,u in enumerate((.02,.26,.53,.76)):
                o=bpy.data.objects.new('FX_Echo',me)
                self.coll.objects.link(o)
                o.matrix_world=body.matrix_world.copy()
                o.location=self.base.lerp(self.dst,u)
                t=a+round(n*(.26+.47*u))
                visible(o,t,t+max(4,n//4))
                key(o,'scale',(1,1,1),t)
                key(o,'scale',(.02,.02,1),t+max(4,n//4))
            for j in range(7):
                v=Z*(.24+j*.24)+V((0,.13*(-1)**j,0))
                self.line(self.base+v,self.dst+v,a+int(.3*n)+j%3,a+int(.76*n),.023)
        else:
            for i in (-1,1):
                pts=[]
                for j in range(6):
                    t=a+round(n*(.19+.12*j))
                    pts.append(pos(self.scene,self.rig,'shin.'+('L' if i>0 else 'R'),t,(0,.34,0)))
                    if j:
                        self.line(pts[-2],pts[-1],t-max(2,n//10),t+6,.087*self.size)
                    self.ring(pts[-1],t,6,.23*self.size)
            self.ring(self.base+Z*.05,a+3,n//3,.94*self.size)

    def play(self):
        p,q,a,h,b,k,s=self.hand,self.to,self.a,self.h,self.b,self.k,self.size
        t=self.cast
        n=b-a
        if k in powers.TRAVEL:
            self.travel()
        elif k in ('eyes','transform','levitate'):
            if k!='levitate': self.eyes()
            if k=='eyes':return
            self.embers(self.base,a,b)
            for j in range(3):
                self.anim([(a+j*2,self.base+Z*.06,.01),(t+j,self.base+Z*(.14+.41*j),s*(.87-j*.07)),
                           (b-4,self.base+Z*(1.1+j*.47),s*.57),(b,self.base+Z*2.51,.01)],kind='ring')
            if k=='transform':
                for i in range(10):
                    u=TAU*i/10
                    v=V((math.cos(u),math.sin(u),0))*.69*s
                    self.anim([(a+3,self.base+v,.01),(t,self.base+v+Z*.64,(.14,.14,1.28)),
                               (h,self.base+v*1.14+Z*1.1,(.07,.07,1.44)),(b,self.base+v+Z*2.5,.001)],kind='gem')
                self.ring(self.center,t,14,1.24*s,V((0,-1,0)))
        elif k=='shield':
            normal=self.fwd
            if self.e['b'].get('target') is None:
                normal=(pos(self.scene,self.rig,'torso',t,(0,0,1))-pos(self.scene,self.rig,'torso',t))
                normal.z=0
                normal.normalize()
            mid=self.center+normal*.78
            right=normal.cross(Z).normalized()
            for radius in (1.04,.89,.46):
                self.anim([(a,mid,.02),(a+n//4,mid,s*radius),(b-4,mid,s*radius*.97),(b,mid,.001)],
                          kind='ring',rot=normal.to_track_quat('Z','Y').to_euler())
            for j in range(8):
                v=right*math.cos(TAU*j/8)+Z*math.sin(TAU*j/8)
                self.line(mid+v*.47*s,mid+v*.88*s,a+n//4,b-2,.036*s)
        elif k in ('fire','fireball','blast'):
            if k=='fire':
                for side in ('L','R'):
                    v=pos(self.scene,self.rig,'forearm.'+side,t,(0,.28,0))
                    self.embers(v-Z*.14,a,b,True)
                    self.anim([(a,v,.01),(t,v,.35*s),(h,v,.29*s),(b,v,.01)],'ffba23',2,'gem',spin=2)
                return
            self.embers(p-Z*.21,a,t+4,True) if k=='fireball' else self.ring(p,a,t-a,.41*s,self.fwd)
            self.anim([(a+2,p,.01),(t,p,.47*s),(h,q,.36*s),(h+4,q,.01)],spin=2)
            if k=='fireball':
                for j in range(7):
                    u=j*TAU/7
                    off=V((math.cos(u)*.22,-.20,math.sin(u)*.22))*s
                    self.anim([(t-3,p,.01),(t,p+off,.16*s),(h,q+off,.19*s),(h+2,q,.001)],
                              'ffc23b' if j%2 else None,1.7,'gem',spin=j)
                self.anim([(t-2,p,.01),(t,p+V((0,-.285,0))*s,.24*s),
                           (h,q+V((0,-.285,0))*s,.18*s),(h+1,q,.001)],'fff9a4',2,'gem',spin=1)
            if k=='blast':
                self.line(p,q,t,h+3,.19*s)
                self.line(p+V((0,-.1,0)),q+V((0,-.1,0)),t+1,h+2,.07*s,'e3ffff')
            for i in range(13):
                u=i/14
                v=p.lerp(q,u)
                at=t+round((h-t)*u)
                self.anim([(at,v,.15*s),(at+6,v+Z*(.42 if i%2 else -.24),.001)],
                          'ffaf24' if k=='fireball' else None,2,'gem',spin=i)
            self.burst(q,h,k=='fireball')
        elif k in ('lightning','strike'):
            self.arc(p if k=='lightning' else q+Z*4.2,q,t,b-5)
            self.burst(q,h)
            if k=='strike':self.ground(q,h)
        elif k in ('ice','freeze','shadow'):
            for j in range(9):
                u=j/8
                v=self.base.lerp(self.dst,u)
                at=a+round((h-a)*u)
                height=(.34+u*.8)*s
                if k=='shadow':
                    self.anim([(at,v,.01),(at+4,v+Z*.063,(.65,.64,.072)),(b,v,.01)],'1c092c',.02)
                if k=='freeze' and j<7:continue
                self.anim([(at,v,.01),(at+4,v+Z*height*.5,(.36,.34,height)),(b-3,v+Z*height*.45,(.29,.28,height*.9)),(b,v,.01)],
                          kind='gem',rot=(0,(-1)**j*.27,0))
            for j in range(9):
                v=V((math.cos(TAU*j/9),math.sin(TAU*j/9),0))*.44*s
                top=(1.23+.38*(j%3))*s
                self.anim([(h-2,self.dst+v,.01),(h+3,self.dst+v+Z*top*.5,(.3,.3,top)),
                           (b-3,self.dst+v+Z*top*.5,(.29,.29,top)),(b,self.dst+v,.01)],
                           '2a123f' if k=='shadow' and j%2 else None,.53,'gem',rot=(v.y*.7,-v.x*.7,0))
            if k=='freeze':self.line(p,q,t,h+4,.068*s)
            self.ring(self.dst+Z*.08,h,b-h,.97*s)
        elif k=='telekinesis':
            self.line(self.hand,q+Z*.8,t,b-5,.024)
            for i in range(3):
                self.anim([(a,q,.01),(t,q+Z*(.53+.34*i),.76*s),(h,q+Z*(.81+.34*i),.71*s),(b,q,.01)],kind='ring')
        elif k in ('strength','slam'):
            v=self.dst if k=='strength' and self.e['b'].get('target') is not None else self.base+self.fwd*.57
            self.ground(v,h)
            self.burst(v+Z*.32,h,True)
        elif k in CONTACT:
            for j,off in enumerate(CONTACT[k]):
                at=a+round(n*off/(combat.CLIPS.get(k) or library.ANIMS[k])['length'])
                bone='shin.R' if k in ('air_kick','kick') else 'forearm.L' if j==1 else 'forearm.R'
                self.burst(pos(self.scene,self.rig,bone,at,(0,.31,0)),at)
        elif k in ('charge','activate'):
            self.embers(self.base,a,b)

def bake(ep):
    sc=ep.scn
    old=sc.frame_current
    coll=bpy.data.collections.new('BDX_Powers')
    sc.collection.children.link(coll)
    broken=set()
    for e in ep.pulses:
        cue=e['cue']
        a,h,b=cue['start'],cue['impact'],cue['end']
        kinds=cue['abilities']
        other,prop=e['actor'],e['prop']
        guarded=other and any(x['rig']==other.rig and x['cue']['start']<=h<x['cue']['end'] and
            set(x['cue']['abilities']).intersection(('block','dodge','shield')) for x in ep.pulses)
        if other and other.rig!=e['rig'] and e['b'].get('react_on_hit',True) and not guarded:
            if set(kinds).intersection(powers.HITS|set(CONTACT)):
                sequencer.layer_clip(other.rig,'knockback',h,h+26,blend=2)
                sequencer.layer_expression(other.rig,'shocked',h,h+16)
            if 'freeze' in kinds:
                strip=sequencer.layer_clip(other.rig,'block',h,b,blend=2)
                strip.action_frame_start=10
                strip.action_frame_end=11
                strip.repeat=1
                strip.scale=b-h
        for k in kinds:
            e['scenes']=ep.scenes
            fx=FX(sc,coll,e,k)
            if guarded:
                fx.to-=fx.fwd*.72
                ep.fx('clash',h,.46)
            fx.play()
            accent(fx)
        obj=prop or (other.rig if other else None)
        if 'telekinesis' in kinds and obj and obj!=e['rig']:
            sc.frame_set(a)
            p=obj.location.copy()
            for t,dz in [(a,0),(fx.cast,.94),(h,1.21),(b,0)]:
                sequencer._key_obj(obj,t,p+Z*dz*fx.size)
            ep.fx('thud_soft',b,.7)
        if prop and e['b'].get('break') and prop not in broken:
            broken.add(prop)
            for o in [prop,*prop.children]:
                for attr in ('hide_render','hide_viewport'):
                    key(o,attr,False,h-1)
                    key(o,attr,True,h)
            fx.ground(fx.dst,h)
            ep.fx('smash',h,.7)
    sc.frame_set(old)

def accent(f):
    """Local bounce, staggered hot flecks and heavier ballistic fragments."""
    burst=f.k in ('strength','fireball','slam','blast','strike')
    aura=f.k in ('transform','fire','shield','levitate')
    if not (burst or aura or f.k in ('lightning','ice','freeze','teleport','speed')):
        return
    light=bpy.data.lights.new('Power spill','POINT')
    light.color=tuple((x/255)**2.2 for x in bytes.fromhex(f.color))
    light.shadow_soft_size=.58
    light.use_shadow=False
    o=bpy.data.objects.new('Power spill',light)
    f.coll.objects.link(o)
    end=f.center+f.fwd*.68 if aura else f.to
    for t,p,w in [(f.a,f.hand,0),(f.cast,f.hand,24),(f.h,end,54),(f.b,end,0)]:
        key(o,'location',p,t)
        key(light,'energy',w*min(2,f.power),t)
    for i in range(14):
        theta=i*2.4
        v=V((math.cos(theta),math.sin(theta),0))*f.size
        if aura:
            t=f.a+i*(f.b-f.a)//23
            p=f.base+v*.64+Z*.16
            f.anim([(t,p,.01),(t+5,p+Z*.56,(.024,.024,.16)),(min(t+20,f.b),p+v*.21+Z*2.45,.001)],
                   'ffda94' if f.k=='fire' else f.color,2,'gem')
        else:
            t=f.h+i%4
            heavy=burst and i%3==0
            peak=end+v*.48+Z*f.r.uniform(.04,.68)
            last=end+v*f.r.uniform(.6,1.25)
            last.z=.04 if heavy else peak.z+.17
            f.anim([(t,end,.012),(t+4,peak,.105 if heavy else (.028,.028,.14)),
                    (t+(14 if heavy else 9),last,.001)],'886559' if heavy else
                    ('ffe2ad' if i%2 else f.color),.04 if heavy else 2,spin=i+1)
