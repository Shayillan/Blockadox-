"""Standalone parser / preflight regression plus optional Blender dry builds."""
from pathlib import Path
import json
import sys
import tempfile
import wave

root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
from scripts import studio
from blockadox import powers,tools
from blockadox.validate.episode_check import check
from blockadox.audio import synth

cast=studio.cast()
meta=studio.meta()
assert powers.SOUNDS<=set(meta['sfx'])
assert all(k in meta['help'] for k in powers.POWERS)
for p in (root/'episodes').rglob('*.json'):
    errors=check(json.loads(p.read_text(encoding='utf8')),cast)
    assert not errors,(p,errors)
for name in powers.SOUNDS:
    with wave.open(str(root/'assets/audio/sfx'/(name+'.wav'))) as wav:
        assert wav.getframerate()==44100 and wav.getnframes()>8000
    assert callable(synth.SFX[name])
base='SCENE park night\nMAX at stand\nSAM at stand2\n'
def story(s):
    return studio.build_episode({'name':'ability_test','story':base+s})[1]
for k in powers.POWERS:
    b=story(f'MAX uses {k} on SAM dur=1.3 color=ac45ee range=4 size=1 intensity=0.8')['scenes'][0]['beats'][0]
    assert b['power']==k and b['target']=='sam'
for m in powers.MOVES:
    assert story('SAM performs '+m)['scenes'][0]['beats'][0]['action']==m
for bad in ['speed on 1,2,3,4','ice size=-2','unknown','transform color=xyz','strike on missing','blast on SAM break','speed+flight']:
    try:story('MAX uses '+bad)
    except ValueError:pass
    else:raise AssertionError(bad)
sample=story('MAX uses transform+eyes\n& SAM uses shield\nMAX uses freeze on SAM\nSAM uses flight on 1,-1,1.4\nMAX performs uppercut on SAM\nSAM uses teleport on stand2\nMAX uses blast on 0,0,1')
assert sample['scenes'][0]['beats'][1]['with']
print('PASS Studio, all episode scripts, powers, combat moves, validation and audio library')
if '--dry' in sys.argv:
    with tempfile.TemporaryDirectory() as tmp:
        d=Path(tmp)
        for name,data in [('old',json.loads((root/'episodes/ep002_gym_expert.json').read_text())),('power',sample)]:
            (d/'input.json').write_text(json.dumps(data))
            p,t=tools.blender(root/'scripts/render_episode.py',[d/'input.json',root/'assets/animations/bdx_anims.blend',d,'dry'])
            tl=json.loads((d/'timeline.json').read_text())
            assert bool(tl['powers'])==(name=='power')
            print('PASS',name,tl['frames'],round(t,1))
