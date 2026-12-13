"""Camera vocabulary shared by the editor, validator, cut planner and encoder."""
from math import isfinite

STYLES = {
    # impact shake, dialogue push, orbit degrees, slow-motion stretch, dramatic focus
    'comedy': (.32, .10, 31, 0, False),
    'action': (.73, .14, 46, .68, True),
    'horror': (.24, .23, 19, .25, True),
    'mystery': (.26, .21, 24, .38, True),
    'emotional': (.08, .15, 15, 0, True),
    'anime': (.85, .18, 56, 1.05, True),
}
SHOTS = ('extreme_close_up','close_up','medium','full_body','wide','ots','pov',
         'tracking','hero','high','dutch','orbit','dolly_zoom','push_in','reveal',
         'aerial','ground','projectile','two_shot')
def options(data):
    cfg = data.get('cinema',{})
    return {'style':'comedy','intensity':1.0,'shot':'auto','bloom':0,'blur':0,
            'slow':0,'freeze':0,'shake':1,**cfg}

def check(data):
    errors=[]
    cfg=data.get('cinema',{})
    if not isinstance(cfg,dict):
        return ['cinema must be an object']
    if cfg.get('style','comedy') not in tuple(STYLES):
        errors.append('Unknown cinema style')
    def limits(obj,label):
        for k,hi in [('intensity',2),('bloom',1),('lift',1),('blur',1),('slow',3),('freeze',12),('shake',2)]:
            if k in obj and not (isinstance(obj[k],(float,int)) and 0<=obj[k]<=hi):
                errors.append(f'{label}: {k} must be 0 to {hi}')
    def number(v):
        return type(v) in (int,float) and isfinite(v)
    def vector(v,n):
        return isinstance(v,list) and len(v)==n and all(number(x) for x in v)
    if 'preview_samples' in cfg and (type(cfg['preview_samples'])!=int or not 4<=cfg['preview_samples']<=16):
        errors.append('preview_samples must be an integer from 4 to 16')
    limits(cfg,'cinema')
    if cfg.get('shot','auto') not in ('auto',*SHOTS):
        errors.append('Unknown default camera')
    for sc in data.get('scenes',[]):
        for i,b in enumerate(sc.get('beats',[]),1):
            c=b.get('camera') or {}
            if not isinstance(c,dict):
                errors.append(f'Camera {i} needs a JSON object')
                continue
            if c.get('type','auto') not in ('auto',*SHOTS):
                errors.append(f'Unknown shot on beat {i}')
            if 'subjects' in c and (not isinstance(c['subjects'],list) or not c['subjects'] or
                                     any(n not in sc['cast'] for n in c['subjects'])):
                errors.append(f'Check camera subjects on beat {i}')
            if 'target' in c and isinstance(c['target'],str) and c['target'] not in sc['cast']:
                errors.append(f'Unknown camera target on beat {i}')
            for key,n in [('dir',2),('aim',3),('zoom',2),('dolly',2)]:
                if key in c and (not vector(c[key],n) or (key in ('dolly','zoom') and min(c[key])<=0)
                                 or (key=='dir' and not any(c[key]))):
                    errors.append(f'Check {key} on beat {i}, expected {n} valid coordinates')
            for key in ('pitch','finish_pitch','angle','arc','roll','swing','lens','context','fstop'):
                if key in c and (not number(c[key]) or (key in ('lens','context','fstop') and c[key]<=0)):
                    errors.append(f'Check {key} on beat {i}')
            if isinstance(c.get('shake'),list) and any(not vector(v,3) or v[2]<=0 for v in c['shake']):
                errors.append(f'Invalid shake events on beat {i}')
            limits({k:v for k,v in c.items() if k!='shake' or not isinstance(v,list)},f'Camera {i}')
    return errors

def retime(ep,tl):
    """Ramp the presentation clock outside speech. Keep the source frame clock for rendering."""
    cfg=options(ep.d)
    windows=[]
    voices=tl['dialogue']+tl['vocals']
    for event in ep.pulses:
        cue=event['cue']
        if not set(cue['abilities']).intersection(('punch','kick','combo','uppercut','air_kick','slam','strength',
                                                   'fireball','lightning','strike','blast','ice','freeze')):
            continue
        cam=event['b'].get('camera') or {}
        h=cue['impact']
        slow=cam.get('slow',cfg['slow'])
        freeze=round(cam.get('freeze',cfg['freeze']))
        if not slow and not freeze:continue
        if any(v['start_frame']<=h+7 and v['end_frame']>=h-7 for v in voices):continue
        if any(abs(row[0]-h)<13 for row in windows):continue
        windows.append((h,round(8*slow),freeze))
    if not windows:return tl
    def at(f):
        result=f
        for h,n,hold in windows:
            t=max(0,min(1,(f-h+6)/12))
            result+=round(n*t*t*(3-2*t))+(hold if f>h else 0)
        return result
    tl['ramps']=windows
    tl['source_frames']=tl['frames']
    tl['frames']=at(tl['frames'])
    tl['duration_s']=tl['frames']/30
    for group in ('powers','sfx','scenes','dialogue','vocals','coverage'):
        for row in tl.get(group,[]):
            for k in ('frame','start','end','start_frame','end_frame','impact'):
                if k in row:row[k]=at(row[k])
            if 'start_s' in row:
                row['start_s']=round((row.get('start_frame',row.get('start'))-1)/30,3)
                row['end_s']=round(row.get('end_frame',row.get('end'))/30,3)
    # An inserted hold belongs to the preceding shot until the next cut.
    for group in ('scenes','coverage'):
        rows=tl.get(group,[])
        for row,nxt in zip(rows,rows[1:]):
            row['end']=nxt['start']-1
            if 'end_s' in row:row['end_s']=round(row['end']/30,3)
    return tl

def filters(data,tl):
    """FFmpeg output timestamps and optional highlight-only bloom at render resolution."""
    chain=[]
    if tl.get('ramps'):
        expr='N'
        for h,n,hold in tl['ramps']:
            x=f'clip((N-{h-1}+6)/12,0,1)'
            expr+=f'+round({n}*{x}*{x}*(3-2*{x}))+{hold}*gt(N,{h-1})'
        chain.append("setpts='"+expr+"',fps=30:round=near")
    lift=options(data).get('lift',0)
    if lift:
        # Raise dark midtones without lifting black or clipping the power cores.
        chain.append(f"curves=all='0/0 0.12/{.12+.072*lift:.4f} 0.35/{.35+.065*lift:.4f} 0.72/0.72 1/1'")
    amount=options(data)['bloom']
    if amount:
        chain.append("split[base][hi];[hi]format=gbrp,lutrgb=r='max(0,val-185)*3':g='max(0,val-185)*3':b='max(0,val-185)*3',gblur=sigma=6[halo];[base]format=gbrp[scene];[scene][halo]blend=all_mode=screen:all_opacity="+str(round(.52*amount,3))+",format=yuv420p")
    return ','.join(chain)
