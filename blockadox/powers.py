"""Shared, Blender-independent Phase 11 vocabulary."""
import math
import re

# Body clip, outer color, release sound.
POWERS = {
    'fire': ('charge','ff641d','ignite'),
    'fireball': ('cast','ff5818','ignite'),
    'lightning': ('cast','538cff','zap'),
    'strike': ('activate','ab83ff','zap'),
    'ice': ('cast','34d4ff','frost'),
    'freeze': ('cast','77eaff','frost'),
    'teleport': ('activate','ac62ff','warp'),
    'speed': ('dash','31f8ce','warp'),
    'strength': ('slam','ffad25','smash'),
    'telekinesis': ('lift','cf63ff','hum'),
    'blast': ('cast','28caff','beam'),
    'shield': ('block','42ecc4','hum'),
    'shadow': ('lift','9034ef','warp'),
    'eyes': ('charge','ff4837','hum'),
    'transform': ('activate','ffc12d','ignite'),
    'flight': ('fly','5ad6ff','beam'),
    'levitate': ('hover','86f7c0','hum'),
}
MOVES = set('uppercut combo block dodge charge activate cast knockback air_kick slam victory exhausted dash lift fly hover'.split())
SOUNDS = set('ignite zap warp smash frost hum beam power_up detonate clash'.split())
TRAVEL = {'speed','teleport','flight'}
HITS = {'blast','fireball','lightning','strike','ice','freeze','shadow','strength'}
LIMITS = {'size':(.1,4),'intensity':(.05,4),'dur':(.5,12),'range':(.1,40)}
def names(beat):
    return str(beat.get('power','')).split('+')

def errors(b):
    powers=names(b)
    for p in powers:
        if p not in POWERS:
            yield 'unknown power '+p
    if len(powers)>4 or len(set(powers))!=len(powers):
        yield 'use up to four different abilities'
    if any(p in TRAVEL for p in powers[1:]):
        yield 'place the single travel ability first'
    for k,(lo,hi) in LIMITS.items():
        v=b.get(k,1)
        if type(v) not in (int,float) or not lo<=v<=hi:
            yield f'{k} must be {lo} to {hi}'
    if not isinstance(b.get('color','ffffff'),str) or not re.fullmatch('#?[0-9a-fA-F]{6}',b.get('color','ffffff')):
        yield 'color must be a six-digit RGB hex value'
    t=b.get('target')
    if 'target' in b and not isinstance(t,str) and not (isinstance(t,list) and len(t) in (2,3)
            and all(type(v) in (float,int) and math.isfinite(v) for v in t)):
        yield 'target must be a name or [x,y] or [x,y,z]'
    if any(type(b.get(k,False)) is not bool for k in ('break','react_on_hit')):
        yield 'break and react_on_hit must be booleans'
    if b.get('action') or 'do' not in b:
        yield 'use power on a do beat without action'
