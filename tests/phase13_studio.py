"""Run in disposable storage with the installed Studio server and local renderer."""
from pathlib import Path
import sys,os,json,threading,time,tempfile,shutil
from http.client import HTTPConnection
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
temp=Path(tempfile.mkdtemp(prefix='BDXtest_',dir=os.environ.get('BDX_TEST_HOME')))
print(temp)
os.environ['BDX_OUTPUT']=str(temp)
from scripts import production as prod,studio,series,make_episode
from blockadox import tools
original=tools.ROOT
sandbox=temp/'project'
sandbox.mkdir()
(sandbox/'episodes').mkdir()
server=studio.ThreadingHTTPServer(('127.0.0.1',0),studio.H)
threading.Thread(target=server.serve_forever,daemon=True).start()
def api(path,obj=None):
    c=HTTPConnection(*server.server_address,timeout=15)
    c.request('GET' if obj is None else 'POST',path,None if obj is None else json.dumps(obj))
    r=c.getresponse()
    raw=r.read()
    c.close()
    assert r.status==200,(path,raw[:100])
    return json.loads(raw) if path!='/' else raw.decode()
assert 'Screening room' in api('/')
assert len(api('/api/dashboard')['powers'])>=17
for name in ('ep001_last_slice','ep002_gym_expert','ep003_fragile','ep004_echo','dead_letter_s01e01'):
    req=api('/api/load?name='+name)
    res=api('/api/check',req)
    assert res['ok'],res.get('error')
    print(name,res['estimate'])
assert not api('/api/check',dict(name='bad',story='He suddenly launched a spell.'))['ok']
bad=res['data']
bad['scenes'][0]['beats'][0]['camrea']={}
assert 'camrea' in api('/api/check',dict(name='bad',story=json.dumps(bad)))['error']
del bad['scenes'][0]['beats'][0]['camrea']
bad['characters']['max']['voice']='zoe'
assert not api('/api/check',dict(name='bad',story=json.dumps(bad)))['ok']
print('PASS Studio, legacy scripts, series and invalid input')
book=series.read(series.BOOKS/'dead_letter.json')
series.BOOKS=temp/'series'
book.update(id='test_universe',revision=0)
assert api('/api/bible',book)['ok']
assert not api('/api/bible',book)['ok']
book.update(id='second',revision=0)
assert api('/api/bible',book)['ok']
assert len(api('/api/dashboard')['books'])==2
print('PASS independent series and stale revision protection')
story='SCENE park day\nMAX at stand\nPAUSE 1.1'
tools.ROOT=sandbox
for name in ('take_a','take_b'):
    req=dict(name=name,story=story,quality='preview')
    response=api('/api/generate',req)
    assert response['ok'],response
tools.ROOT=original
rows=prod.jobs()
assert len(rows)==2
for item in rows:
    prod.control(item['id'],'cancel')
    assert next(x for x in prod.jobs() if x['id']==item['id'])['state']=='paused'
    prod.control(item['id'],'resume')
rows=prod.jobs()
rows[0].update(state='running',pid=0,extra=['--fresh'])
assert prod.recover(rows)[0]['state']=='queued' and not rows[0]['extra']
print('PASS queued cancel, resume and interrupted restart')
if '--render' in sys.argv:
    # Stop one owned render after its first complete PNG. Resume it from disk.
    j=rows[0]
    th=threading.Thread(target=prod.tick)
    th.start()
    f=prod.dest(j)/'frames/f_0001.png'
    while th.is_alive() and not make_episode.intact(f):time.sleep(.08)
    assert th.is_alive(),prod.jobs()
    before=f.stat().st_mtime_ns
    prod.control(j['id'],'cancel')
    th.join()
    assert prod.jobs()[0]['state']=='paused'
    prod.control(j['id'],'resume')
    prod.tick()
    assert prod.jobs()[0]['state']=='done',prod.jobs()[0]
    assert before==f.stat().st_mtime_ns
    print('PASS interrupted Blender render reused first PNG')
    prod.tick()
    assert all(j['state']=='done' for j in prod.jobs()),prod.jobs()
    c=HTTPConnection(*server.server_address)
    c.request('GET','/media/'+j['id'],headers={'Range':'bytes=0-31'})
    response=c.getresponse()
    assert response.status==206 and len(response.read())==32
    print('PASS serial batch and media seeking')
server.shutdown()
server.server_close()
print('Test output',temp)
