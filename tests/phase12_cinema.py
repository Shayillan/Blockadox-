"""Studio, script and timestamp regressions. Run with project Python."""
from pathlib import Path
import json
import sys
from types import SimpleNamespace

root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
from scripts import studio
from blockadox import cinema

meta=studio.meta()
assert set(meta['styles'])==set(cinema.STYLES)
assert set(meta['shots'])==set(cinema.SHOTS)
scene='SCENE park night\nMAX at stand\nSAM at stand2\n'
for i,shot in enumerate(cinema.SHOTS):
    style=list(cinema.STYLES)[i%6]
    story=scene+f'STYLE {style} intensity=0.6\nCAMERA {shot} subjects=max,sam\nMAX uses blast on SAM'
    ep=studio.build_episode(dict(name='cam_test',story=story))[1]
    assert ep['cinema']['style']==style and ep['cinema']['intensity']==.6
    assert ep['scenes'][0]['beats'][0]['camera']['type']==shot
assert cinema.check({'cinema':{'shot':'typo'}})
assert cinema.check({'cinema':{'blur':1.2}})
data=dict(cinema=dict(freeze=4,slow=1))
ep=SimpleNamespace(d=data,pulses=[dict(cue=dict(impact=f,abilities=['blast']),b={}) for f in [20,60]])
tl=cinema.retime(ep,dict(frames=100,dialogue=[dict(start_frame=47,end_frame=74)],vocals=[],sfx=[dict(frame=60)]))
assert tl['frames']==112 and tl['source_frames']==100
assert tl['sfx'][0]['frame']==72 and tl['dialogue'][0]['start_frame']==59
assert len(tl['ramps'])==1
print('PASS Studio styles, cameras, invalid input and speech-safe retiming')


for key,value in [('dir',[0,0]),('zoom',[1,0]),('lens',-1),('dolly',[1]),('shake',[[5,2,0]])]:
    assert cinema.check(dict(scenes=[dict(beats=[dict(camera={key:value})])]))
for name in ('ep002_gym_expert','ep003_fragile','ep004_echo'):
    src=(root/'episodes'/(name+'.json')).read_text()
    obj=studio.build_episode(dict(name=name,story=src,cinema=dict(style='horror',intensity=.7)))[1]
    assert obj['cinema']['style']=='horror' and obj['scenes']==json.loads(src)['scenes']
print('PASS JSON overrides and camera parameter checks')

from threading import Thread
from http.client import HTTPConnection
with studio.ThreadingHTTPServer(('127.0.0.1',0),studio.H) as server:
    thread=Thread(target=server.serve_forever,daemon=True)
    thread.start()
    try:
        def query(path,data=None):
            c=HTTPConnection(*server.server_address,timeout=12)
            c.request('GET' if data is None else 'POST',path,None if data is None else json.dumps(data))
            r=c.getresponse()
            raw=r.read()
            c.close()
            assert r.status==200
            return json.loads(raw) if path!='/' else raw.decode()
        assert 'id="force"' in query('/')
        assert len(query('/api/meta')['shots'])==19
        for name in ('ep001_last_slice','ep002_gym_expert','ep003_fragile','ep004_echo'):
            obj=query('/api/load?name='+name)
            res=query('/api/check',obj)
            print(name,res)
            assert res['ok']
    finally:
        server.shutdown()
        thread.join()
