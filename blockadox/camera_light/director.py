"""Phase 12 shot planner. Existing camera markers and world axes, evaluated pose bounds."""
import math
import bpy
from mathutils import Vector as V, Matrix, Quaternion
from blockadox.cinema import STYLES,options
from . import cameras as old

Z=V((0,0,1))
X=V((1,0,0))
FRONT=V((0,1,0))
CLOSE={'close_up','extreme_close_up','push_in','dolly_zoom'}
PAIR={'two_shot','ots','pov','projectile'}
FAST={'combo','uppercut','air_kick','punch','kick','knockback','slam','dodge','block'}
STUNTS={'jump','fall','get_up','land','fly','hover','dash'}|FAST

def select(ep,r,axis):
    cfg=options(ep.d)
    style=cfg['style']
    mood=style in ('mystery','horror','emotional')
    k=r['kind']
    if k=='establish':
        return dict(type='wide',subjects=[a.rig for a in r['subs']],dir=axis,context=1.17,pitch=13)
    a,p=r['subj'],r.get('partner')
    b=r.get('beat',{})
    act=r.get('act')
    power=b.get('power','').split('+')[0]
    manual=dict(r.get('cam') or {})
    t='medium'
    if k=='say':
        if r.get('emotion') in ('angry','sad','shocked') or r.get('shake'):
            t='push_in' if mood or style=='anime' else 'close_up'
        elif mood:t='push_in' if r['line']%2==0 else 'close_up'
        elif p and r['line']%4==2:t='two_shot'
        elif p and r['line']%4==3:t='ots'
        else:t='close_up' if r['line']%2 else 'medium'
    elif k=='react':t='extreme_close_up' if r.get('shake') else 'close_up'
    elif k=='pause':t='push_in' if mood else 'two_shot' if p else 'medium'
    elif k=='move':t='tracking'
    elif power in ('transform','eyes'):t='reveal' if power=='transform' else 'extreme_close_up'
    elif power in ('blast','fireball') and style in ('action','anime'):t='projectile'
    elif power in ('flight','speed','teleport','levitate'):t='tracking'
    elif act=='fall':t='high'
    elif act in STUNTS or k in ('duel','power'):t='full_body'
    elif act=='victory':t='hero'
    elif act=='laugh':t='medium'
    if r.get('state')=='down' and k in ('say','pause','react'):
        t='high'
    t=manual.get('type',cfg['shot']) if manual.get('type',cfg['shot'])!='auto' else t
    if t in ('ots','two_shot') and not p and 'subjects' not in manual and not manual.get('target'):
        t='medium'
    target=ep.actors.get(manual.get('target')) if isinstance(manual.get('target'),str) else p
    subs=[a.rig]
    if target and (t in PAIR or k=='duel' and t not in CLOSE|{'medium','hero','reveal'}):
        subs.append(target.rig)
    if t=='ots' and len(subs)>1:subs.reverse()
    if 'subjects' in manual:subs=[ep.actors[n].rig for n in manual.pop('subjects')]
    if t in ('ots','pov') and len(subs)==1 and target and target.rig!=subs[0]:
        if t=='ots':subs.insert(0,target.rig)
        else:subs.append(target.rig)
    if t in ('ots','two_shot') and len(subs)<2:t='medium'
    shot=dict(subjects=subs,axis=axis,type=t,action=act,power=power,actor=a.rig,
              speaker=k=='say',down=r.get('state')=='down',impact=r.get('shake',False))
    shot.update({key:v for key,v in manual.items() if key!='type'})
    return shot

def cuts(ep,req,end,axis):
    shots=[]
    for r in req:
        if r.get('with_') and shots and not r.get('cam'):
            sh=shots[-1]
            if sh['type']!='pov' and r['subj'].rig not in sh['subjects']:
                sh['subjects']=sh['subjects']+[r['subj'].rig]
                sh['type']='wide'
            continue
        sh=select(ep,r,axis)
        sh['start']=r['start']
        if shots and r['start']-shots[-1]['start']<10:
            if len(shots)==1 or r.get('cam'):shots.pop()
            else:continue
        if shots and all(shots[-1].get(key)==sh.get(key) for key in ('type','subjects','dir','action','power','pitch','angle','context','down','speaker')) and not r.get('cam'):
            continue
        shots.append(sh)
    cfg=options(ep.d)
    result=[]
    for i,sh in enumerate(shots):
        sh['end']=shots[i+1]['start']-1 if i+1<len(shots) else end
        if sh.get('action'):
            if sh['action']=='combo' and sh['type']!='pov' and sh.get('cuts',cfg['style'] in ('action','anime')) and sh['end']-sh['start']>=32:
                start=sh['start']
                for j,(lo,hi) in enumerate([(0,13),(14,25),(26,sh['end']-start)]):
                    result.append(dict(sh,start=start+lo,end=start+hi,type=('full_body','dutch','hero')[j],
                                       angle=(0,13,-9)[j],context=1.02))
                    if j==2 and 'finish_pitch' in sh:
                        result[-1]['pitch']=sh['finish_pitch']
                continue
        result.append(sh)
    return result

def extent(rig):
    """Boxes per rigid vertex group in bone-local coordinates. Includes hair and footwear."""
    body=next(o for o in rig.children if o.type=='MESH')
    bounds={}
    inv={bone.name:bone.matrix_local.inverted() for bone in rig.data.bones}
    for v in body.data.vertices:
        if not v.groups:continue
        name=body.vertex_groups[v.groups[0].group].name
        if name not in inv:continue
        if name not in ('head','torso','hips') and not name.startswith(('shin.','leg.','arm.','forearm.')):
            name='head'
        bounds.setdefault(name,[]).append(inv[name]@v.co)
    out={}
    for name,verts in bounds.items():
        dims=[(min(x),max(x)) for x in zip(*verts)]
        out[name]=[V((x,y,z)) for x in dims[0] for y in dims[1] for z in dims[2]]
    return out

def cloud(rig,groups,kind):
    pb=rig.pose.bones
    M=rig.matrix_world
    if kind=='extreme_close_up':
        return [M@pb['head'].matrix@V((x,y,.305)) for x in (-.25,.25) for y in (.025,.46)]
    names=groups if kind not in CLOSE|{'medium','two_shot','ots'} else ['head']
    pts=[]
    for name in names:
        mat=M@pb[name].matrix
        pts.extend(mat@v for v in groups[name])
    if kind in ('medium','two_shot','ots'):
        pts.extend([M@pb['hips'].head,M@pb['torso'].tail])
        for side in ('R','L'):pts.append(M@pb['arm.'+side].head)
    return pts

def unit(v):
    return v.normalized() if v.length>.0001 else FRONT.copy()

def mean(pts):
    return sum(pts,V())/len(pts)

def center(pts):
    return V([(min(coords)+max(coords))*.5 for coords in zip(*pts)])

def smooth(seq,i,radius):
    weights=[(radius+1-abs(j-i),seq[j]) for j in range(max(0,i-radius),min(len(seq),i+radius+1))]
    return sum((v*w for w,v in weights),seq[i]*0)/sum(w for w,v in weights)

def fit(pts,aim,q,lens,pad=.86):
    inv=q.inverted()
    k=lens/(18*pad)
    return max(.25,max(max(abs(v.x)*k*16/9,abs(v.y)*k)+v.z for v in (inv@(p-aim) for p in pts)))

def camera_pose(sh,cfg,u,eyes,heads):
    t=sh['type']
    style=STYLES[cfg['style']]
    intensity=cfg['intensity']
    power=sh.get('power')
    pitch={'hero':-10,'ground':-12,'high':41,'aerial':69,'reveal':-6,'tracking':7,'orbit':6}.get(t,8)
    if sh.get('down'):pitch=51
    if t in CLOSE:pitch=3
    pitch=sh.get('pitch',pitch)
    angle=sh.get('angle',0)
    if t=='orbit':angle+=(u-.5)*sh.get('arc',style[2]*1.75)*intensity
    if t=='reveal':angle+=(u-1)*style[2]*.64*intensity
    if t=='tracking':angle+=sh.get('swing',9)*(u-.5)*intensity
    if t=='wide' and 'context' in sh:angle+=(u-.5)*4*intensity
    axis=sh.get('dir',sh.get('axis',(0,1)))
    d=unit(V((axis[0],axis[1],0)))
    if 'dir' not in sh and len(eyes)==1 and t in CLOSE|{'medium','reveal','hero'}:
        toward=-heads[0]
        toward.z=0
        d=unit(d*.47+unit(toward)*.78) if d.dot(toward)>-.3 else unit(toward)
    if sh.get('action')=='jump' and len(eyes)==1 and 'dir' not in sh:
        # Show the face from the side of the action line where the speaker was established.
        heading=old.forward(sh['subjects'][0])
        d=unit(-heading+unit(d-heading*d.dot(heading))*.82)
    d=Matrix.Rotation(math.radians(angle),3,'Z')@d
    d=unit(d-Z*math.tan(math.radians(max(-80,min(85,pitch)))))
    roll=sh.get('roll',-8*intensity if t=='dutch' else 0)
    q=d.to_track_quat('-Z','Y')@Quaternion(Z,math.radians(roll))
    lens=sh.get('lens',{'extreme_close_up':54,'close_up':47,'medium':36,'push_in':43,'aerial':28,'ots':32}.get(t,30))
    lens/=old._lerp(sh.get('zoom'),u)
    if t=='dolly_zoom':lens*=1.32-.69*u
    return q,lens

def obstacles(scene,aim,pos,nearest,subjects):
    """Skip layers closer than the cast. Keep subject geometry ahead of the near plane."""
    delta=pos-aim
    length=delta.length
    direction=delta.normalized()
    dg=bpy.context.evaluated_depsgraph_get()
    origin=pos
    near=.028
    for _ in range(10):
        remain=(origin-aim).dot(direction)
        if remain<.1:break
        hit,pt,_,_,obj,_=scene.ray_cast(dg,origin,-direction,distance=remain)
        if not hit:break
        if obj.parent in subjects:break
        step=(pos-pt).length+.045
        if step>=nearest-.05:break
        if not obj.name.startswith('FX_'):
            near=max(near,step)
        origin=pos-direction*step
    return near

def shot(scene,sh,idx,cfg,bounds,pulses):
    t=sh['type']
    a,b=sh['start'],sh['end']
    subjects=sh['subjects']
    cam=bpy.data.objects.new('C12_%03d_%s'%(idx,t),bpy.data.cameras.new(t))
    scene.collection.objects.link(cam)
    data=cam.data
    data.sensor_fit='VERTICAL'
    data.sensor_height=36
    style=STYLES[cfg['style']]
    intensity=cfg['intensity']
    data.dof.use_dof=bool(sh.get('dof',cfg.get('dof',style[4])) and t in CLOSE|{'ots','medium'})
    data.dof.aperture_fstop=sh.get('fstop',3.8)
    cue=next((x for x in pulses if x['rig'] in subjects and x['cue']['start']<=b and x['cue']['end']>=a),None)
    hits=[]
    if cue and (sh.get('action') in FAST or sh.get('power') in ('strike','blast','fireball','lightning','strength')):
        c=cue['cue']
        hits=[c['impact']] if 'combo' not in c['abilities'] else [c['start']+i for i in (10,20,31)]
    raw=[]; aims=[]; distances=[]
    for f in range(a,b+1):
        scene.frame_set(f)
        u=old._ease((f-a)/max(1,b-a))
        eyes=[old.points(r)['eyes'] for r in subjects]
        heads=[(r.matrix_world.to_3x3()@r.pose.bones['head'].matrix.to_3x3()@Z).normalized() for r in subjects]
        q,lens=camera_pose(sh,cfg,u,eyes,heads)
        if t=='pov':
            pos=eyes[0]+heads[0]*.117
            target=eyes[-1] if len(eyes)>1 else pos+heads[0]*3.5
            if len(eyes)>1:target=target-Z*.31
            if 'aim' in sh:target=V(sh['aim'])
            q=unit(target-pos).to_track_quat('-Z','Y')
            raw.append((q,sh.get('lens',12.8),[],pos,target))
            aims.append(target);distances.append(1.)
            continue
        focus=subjects[-1:] if t=='ots' else subjects
        pts=[p for r in focus for p in cloud(r,bounds[r.name],t)]
        aim=center(pts)
        if t=='ots':
            axis=unit(V((*sh.get('axis',(0,1)),0)))
            side=unit((eyes[0]-eyes[-1]).cross(Z))
            if side.dot(axis)<0:side=-side
            offset=sh.get('shoulder',.50 if abs(eyes[0].z-eyes[-1].z)>.45 else .375)
            pos=eyes[0]+unit(eyes[0]-eyes[-1])*.79-side*offset+Z*.09
            aim=eyes[-1]-Z*.21
            q=unit(aim-pos).to_track_quat('-Z','Y')
            lens=min(46,max(24,(pos-aim).length*12))
        if t in ('medium','two_shot'):aim-=Z*.10
        if t=='close_up' or t=='push_in':aim-=Z*.12
        if t=='reveal':aim+=Z*((u-.5)*.28)
        if sh.get('power') in ('levitate','transform','flight') and t not in CLOSE:
            pts.extend([aim+Z*1.37,aim-Z*1.29])
        if cue and t=='projectile':
            c=cue['cue']
            v=max(0,min(1,(f-c['start']-.35*(c['end']-c['start']))/max(1,c['impact']-c['start']-.35*(c['end']-c['start']))))
            p=cue['base']+Z*1.24
            dest=cue['dest']+Z*1.03
            aim=p.lerp(dest,v)
            pts=[aim+V((x,0,z)) for x in (-.82,.82) for z in (-1.16,1.16)]
        d=fit(pts,aim,q,lens,.84)
        if t=='ots':d=max(d,(pos-aim).length)
        if t in ('ground','hero') and 'pitch' not in sh:
            height=.115 if t=='ground' else .41
            vec=q@V((0,0,-1))
            # Camera forward points from the lens to the subject.
            elevation=max(.001,aim.z-height)
            vec.z=0
            horizontal=max(.12,math.sqrt(max(0,d*d-elevation*elevation)))
            vec=unit(vec)*horizontal+Z*elevation
            q=unit(vec).to_track_quat('-Z','Y')
        context=sh.get('context',1.)
        if t in CLOSE:context*=1.06
        if t=='push_in':context*=1+style[1]*intensity*(1-u)
        if t=='reveal':context*=1+.22*(1-u)
        if t=='wide':context*=1+.08*(1-u)
        d*=max(.86,context*old._lerp(sh.get('dolly'),u))
        raw.append((q,lens,pts,None,eyes[-1]))
        aims.append(aim);distances.append(d)
    prev=None
    min_edge=1
    fixed=(sh.get('mode')=='static' or sh.get('action')=='jump') and t not in ('pov','projectile','orbit','dolly_zoom','push_in','reveal','tracking')
    fixed_aim=mean(aims) if fixed else None
    if fixed:
        dist=max(max(distances),max(fit(row[2],fixed_aim,row[0],row[1],.84) for row in raw))
    for i,(q,lens,pts,pos,focus) in enumerate(raw):
        f=a+i
        scene.frame_set(f)
        aim=fixed_aim if fixed else smooth(aims,i,3 if t=='projectile' else 6)
        if t=='pov':
            q=unit(aim-pos).to_track_quat('-Z','Y')
            near=.04
        else:
            D=dist if fixed else max(smooth(distances,i,9),max(distances[max(0,i-4):i+5])*.972)
            shake=sh.get('shake',cfg['shake'])
            if isinstance(shake,list):events=shake
            else:
                events=[(h,style[0]*intensity*float(shake),10) for h in hits]
                if sh.get('impact') and not hits:events.append((a+4,.56*intensity*float(shake),10))
            for fr,amp,dur in events:
                q=q@Quaternion(X,old._shake(f-fr,min(amp,1.4),dur,.7))
                q=q@Quaternion(Z,old._shake(f-fr,min(amp,1.4),dur,2.1))
            D=max(D,fit(pts,aim,q,lens,.89))
            back=q@Z
            if back.z<0:D=min(D,(aim.z-.09)/-back.z)
            D=max(.24,D)
            safe=fit(pts,aim,q,lens,.89)
            if D<safe:
                inv=q.inverted()
                lens=min(lens,min((D-v.z)*.89*18/max(.001,abs(v.x)*16/9,abs(v.y)) for v in (inv@(p-aim) for p in pts)))
                lens=max(8,lens)
            pos=aim+back*D
            near=obstacles(scene,aim,pos,min((pos-p).dot(back) for p in pts),subjects)
            for v in (q.inverted()@(p-pos) for p in pts):
                min_edge=min(min_edge,1-max(abs(v.x)*16/9,abs(v.y))*lens/(18*max(.001,-v.z)))
        cam.location=pos
        e=q.to_euler('XYZ',prev) if prev else q.to_euler('XYZ')
        cam.rotation_euler=e
        prev=e.copy()
        data.lens=lens
        data.clip_start=near
        data.dof.focus_distance=max(.1,(focus-pos).length)
        for prop in ('location','rotation_euler'):cam.keyframe_insert(prop,frame=f)
        for prop in ('lens','clip_start','dof.focus_distance'):data.keyframe_insert(prop,frame=f)
    scene.timeline_markers.new(cam.name,frame=a).camera=cam
    return cam,dict(shot=t,start=a,end=b,cast=[o.name for o in subjects],edge=round(min_edge,4) if t!='pov' else None)

def build(ep):
    cfg=options(ep.d)
    bounds={a.rig.name:extent(a.rig) for a in ep.actors.values()}
    cams=[];ep.coverage=[]
    for i,s in enumerate(ep.shots):
        c,row=shot(ep.scn,s,i,cfg,bounds,ep.pulses)
        cams.append(c);ep.coverage.append(row)
    ep.scn.camera=cams[0]
    return cams
