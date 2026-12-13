"""Read-only project smoke test. Uses a temporary output root and no Blender."""
import os,tempfile,json,threading,urllib.request as http,sys,wave,io
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
with tempfile.TemporaryDirectory() as tmp:
 os.environ['BDX_OUTPUT']=tmp
 from scripts import studio as s
 def req(path,data=None):
  return http.urlopen(url+path,json.dumps(data).encode() if data else None,timeout=300).read()
 srv=s.ThreadingHTTPServer(('127.0.0.1',0),s.H)
 url='http://127.0.0.1:'+str(srv.server_port)
 threading.Thread(target=srv.serve_forever,daemon=True).start()
 try:
  meta=json.loads(req('/api/meta'))
  for kind,key in zip(['music','sfx','ambience'],['tracks','sounds','rooms']):
   for name in meta[key]:
    with wave.open(io.BytesIO(req('/listen/'+kind+'/'+name))) as w:assert w.getnframes()>10
   print(key,len(meta[key]),flush=True)
  data=json.loads((s.EPISODES/'ep_time_stop.json').read_text())
  data['audio'].update(engine='kokoro',voices=s.local.CAST,music='hidden_minute',ambience='auto')
  data['scenes'][1]['music']='last_second'
  s.series.structure(data)
  for engine in ['kokoro','winrt','piper']:
   _,ep=s.build_episode(dict(name='test',story=json.dumps(data),engine=engine))
   assert ep['audio']['engine']==engine
  for who in s.local.CAST:
   line=next(b for sc in data['scenes'] for b in sc['beats'] if b.get('say')==who)
   r=json.loads(req('/api/audio',dict(actor=who,engine='kokoro',mixer=data['audio'],line=line['text'])))
   assert r['ok'] and req(r['url'])[:4]==b'RIFF',r
  print('Cast OK',flush=True)
  data['scenes']=data['scenes'][:1]
  data['scenes'][0]['beats']=data['scenes'][0]['beats'][:2]
  r=json.loads(req('/api/audio',dict(name='test',story=json.dumps(data),engine='kokoro',mixer={'music_gain':0,'sfx_gain':0,'ambience_gain':0})))
  assert r['ok'] and req(r['url'])[:4]==b'RIFF',r
  print('Audio-only preview OK')
 finally:srv.shutdown();srv.server_close()
