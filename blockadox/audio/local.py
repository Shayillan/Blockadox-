"""Local cast and pronunciation, isolated from the rendering interpreter."""
import os,re,json,subprocess,tempfile,hashlib,wave
from pathlib import Path
from blockadox import tools
HOME=Path(os.getenv('BDX_KOKORO','C:/workspace/Kokoro14'))
PY=HOME/'env/Scripts/python.exe'
CAST=dict(max='am_fenrir',sam='am_echo',zoe='af_heart')
VOICES='am_fenrir am_michael am_puck am_echo am_eric bm_george af_heart af_bella af_nicole bf_emma'.split()
def batch(lines,options):
 from .tts import envelope,PROSODY,TRIM
 cache=HOME/'cache14'
 cache.mkdir(exist_ok=True)
 todo={}
 for ln in lines:
  speaker=ln['actor']
  voice=options.get('voices',{}).get(speaker,CAST.get(ln.get('preset',speaker),'am_michael'))
  if voice not in VOICES: raise ValueError('Unknown Kokoro voice '+voice)
  text=ln['text'].replace('\u2026','...').replace('\u2014',', ').replace('\u2013',', ')
  text=re.sub(r'\s+',' ',text).strip()
  text=re.sub(r'\.{3,}\s*','... ',text).strip()
  text=re.sub('[!?]{2,}',lambda m:m[0][0],text)
  for word,spoken in {'Blockadox':'Block ah docks','Zoe':'Zoey',**options.get('pronunciation',{})}.items():
   text=re.sub(r'\b'+re.escape(word)+r'\b',lambda _:spoken,text,flags=re.I)
  rate=PROSODY.get(ln['tone'],PROSODY['neutral'])[1]
  job=dict(voice=voice,text=text,speed=round((1+(rate-1)*.55)*{'am_fenrir':1.04}.get(voice,1),3))
  key=hashlib.sha256(json.dumps(job).encode()).hexdigest()[:24]
  path=cache/(key+'.wav')
  ln.update(engine='kokoro',model=voice,audio=path)
  if not path.exists():todo[path]=job
 if todo:
  with tempfile.TemporaryDirectory(dir=cache) as tmp:
   folder=Path(tmp)
   for path,j in todo.items():j['out']=str(folder/path.name)
   jf=folder/'jobs.json'
   jf.write_text(json.dumps(list(todo.values())))
   proc=subprocess.run([PY,'-I',Path(__file__).with_name('kokoro_worker.py'),jf],env=dict(os.environ,BDX_DML='-1'),capture_output=True,text=True)
   if proc.returncode:raise RuntimeError(proc.stderr[-700:])
   print(proc.stdout,flush=True)
   for path,j in todo.items():
    dest=folder/('clean'+path.name)
    tools.ffmpeg(['-i',j['out'],'-af',TRIM,'-ac','1','-c:a','pcm_s16le',dest])
    with wave.open(str(dest)) as w:
     if w.getnframes()<441: raise ValueError('Empty speech for '+j['text'])
    dest.replace(path)
 for ln in lines:
  ln['mouth']=envelope(ln['audio'])
  ln['secs']=len(ln['mouth'])/30
 return lines
