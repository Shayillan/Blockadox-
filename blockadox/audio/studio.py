"""Shared offline master and audio-only previews. Scene timing comes from the render plan when available."""
import json,math,wave,time,copy,tempfile
from pathlib import Path
from array import array
from blockadox import tools,powers
from . import mix,local
LIB=tools.ROOT/'assets/audio'
BANK=LIB/'studio'
BUSES=('voice','music','sfx','ambience')
def names(kind):return sorted(p.stem for p in (BANK/kind).glob('*.wav'))
MUSIC=names('music')+['bdx_bounce']
ROOMS=names('ambience')
FX=names('sfx')
def validate(ep):
 cfg=ep.get('audio',{})
 if cfg.get('engine','kokoro') not in ('kokoro','winrt','piper'):raise ValueError('Choose Kokoro, Piper or Windows')
 for obj in [cfg]+ep['scenes']:
  if obj.get('music') not in MUSIC+[None,'']:raise ValueError('Unknown music track')
  if obj.get('ambience') not in ROOMS+[None,'auto']:raise ValueError('Unknown ambience')
 for key in BUSES:
  v=cfg.get(key+'_gain',1)
  if type(v) not in (float,int) or not 0<=v<=2:raise ValueError(key+' gain must be 0 to 2')
 if any(v not in local.VOICES for v in cfg.get('voices',{}).values()):raise ValueError('Unknown voice')
 if any(not isinstance(v,str) or not v.strip() or not k.strip() for k,v in cfg.get('pronunciation',{}).items()):raise ValueError('Use word and spoken spelling pairs')
def asset(kind,name):
 if kind not in ('music','ambience','sfx') or name not in dict(music=MUSIC,ambience=ROOMS,sfx=FX)[kind]:raise ValueError('Unknown audio asset')
 return (LIB if name=='bdx_bounce' else BANK)/kind/(name+'.wav')
def level(path):
 with wave.open(str(path)) as w:s=array('h',w.readframes(w.getnframes()))
 a=[abs(i) for i in s if abs(i)>260]
 return min(2.5,3650/max(1,math.sqrt(sum(i*i for i in a)/max(1,len(a)))))
def master(tl,ep,dest,only=()):
 validate(ep)
 begin=time.perf_counter()
 dur=tl['frames']/30
 cfg=ep.get('audio',{})
 gains={k:cfg.get(k+'_gain',v) if not only or k in only else 0 for k,v in zip(BUSES,(1,.17,.44,.035))}
 args=[];graph=[];tracks={k:[] for k in BUSES}
 def put(bus,path,t,g,chain='',loop=False):
  if not gains[bus] or not g or t>=dur:return
  i=sum(map(len,tracks.values()))
  if loop:args.extend(['-stream_loop','-1'])
  args.extend(['-i',path])
  label=f'[a{i}]'
  graph.append(f'[{i}:a]aresample=44100,aformat=sample_fmts=fltp:channel_layouts=mono,{chain}volume={g*gains[bus]:.6f},adelay={round(t*44100)}S:all=1'+label)
  tracks[bus].append(label)
 for d in tl['dialogue']+tl.get('vocals',[]):
  if d.get('audio') and gains['voice']:put('voice',d['audio'],mix.f2s(d['start_frame']),level(d['audio'])*d.get('gain',1),'highpass=f=75,')
 mystery=ep.get('cinema',{}).get('style')=='mystery'
 music=cfg.get('music','borrowed_seconds' if mystery else None)
 continuous=music in ('borrowed_seconds','pocket_mischief','clockwork_chase') and all('music' not in sc for sc in ep['scenes'])
 if continuous:
  put('music',asset('music',music),0,1,f'atrim=duration={dur},afade=t=in:d=0.09,afade=t=out:st={max(0,dur-.4)}:d=0.4,',True)
 for e in tl.get('sfx',[]):
  k=e['name']
  soft=music=='borrowed_seconds' and k in ('power_up','warp','hum','sting')
  filt='lowpass=f=2800,atrim=duration=0.62,afade=t=out:st=0.26:d=0.36,' if soft else ''
  put('sfx',asset('sfx',k),mix.f2s(e['frame']),mix.SFX_GAIN.get(k,.65)*e.get('gain',1)*(.63 if soft else 1),filt)
 for i,s in enumerate(tl['scenes']):
  sc=ep['scenes'][i]
  start=mix.f2s(s['start'])
  end=mix.f2s(tl['scenes'][i+1]['start']) if i+1<len(tl['scenes']) else dur
  for bus in ('music','ambience'):
   if bus=='music' and continuous:continue
   k=sc.get(bus,cfg.get(bus,'auto' if bus=='ambience' else music))
   if k=='auto':k=s['env']
   if not k:continue
   pre=min(start,.5); length=min(end+.5,dur)-start+pre
   fade=min(length/2,1)
   put(bus,asset(bus,k),start-pre,1,f'atrim=duration={length},asetpts=N/SR/TB,afade=t=in:d={fade},afade=t=out:st={length-fade}:d={fade},',True)
 active=[]
 for bus,ls in tracks.items():
  if ls:
   graph.append(''.join(ls)+f'amix=inputs={len(ls)}:normalize=0,apad,atrim=duration={dur}[{bus}]')
   active.append('['+bus+']')
 if not active:
  tools.ffmpeg(['-f','lavfi','-i','anullsrc=r=44100:cl=stereo','-t',dur,dest])
  return time.perf_counter()-begin
 if tracks['music'] and tracks['voice']:
  graph+=['[voice]asplit=2[lead][key]','[music][key]sidechaincompress=threshold=.019:ratio=4:attack=12:release=350[bed]']
  active[0:2]=['[lead]','[bed]']
 graph.append(''.join(active)+f'amix=inputs={len(active)}:normalize=0,alimiter=limit=.86:level=false:latency=true,afade=t=out:st={max(0,dur-.04)}:d=0.04[out]')
 raw=Path(dest).with_suffix('.raw.wav')
 tools.ffmpeg(args+['-filter_complex',';'.join(graph),'-map','[out]','-ac','2','-c:a','pcm_s16le',raw])
 if only:raw.replace(dest)
 else:mix.loudness(raw,dest,tp=-1.6)
 return time.perf_counter()-begin
def schedule(ep,jobs,existing=None):
 if existing:
  tl=copy.deepcopy(existing)
  for key,kind in [('dialogue','say'),('vocals','vocal')]:
   lines=[j for b,k,j in jobs if k==kind]
   if len(lines)!=len(tl.get(key,[])):raise ValueError('Timeline changed')
   for d,j in zip(tl.get(key,[]),lines):
    if d['speaker']!=j['actor'] or d['text']!=j['text'] or len(j['mouth'])>d['end_frame']-d['start_frame']:raise ValueError('Line does not match saved timing')
    d.update(audio=str(j['audio']),end_frame=d['start_frame']+len(j['mouth']))
    d['end_s']=round(mix.f2s(d['end_frame']),3)
  return tl
 # Draft timing only. Blender resolves actual motion and cinematography later.
 tl=dict(dialogue=[],vocals=[],scenes=[],sfx=[])
 cur=1
 for s in ep['scenes']:
  tl['scenes'].append(dict(start=cur,env=s['env']))
  cur+=round(30*s.get('intro',.8));prev=cur
  for b in s['beats']:
   st=prev=(prev if b.get('with') else cur)+round(30*b.get('delay',0))
   length=round(30*b.get('pause',b.get('dur',1.2)))
   for field,key in [('audio','dialogue'),('vocal_audio','vocals')]:
    if b.get(field):
     tl[key].append(dict(start_frame=st,audio=b[field]))
     length=max(length,len(b['mouth' if field=='audio' else 'vocal_mouth']))
   fx=list(b.get('sfx',[]))
   if b.get('power'):fx.extend([('power_up',0),(powers.POWERS[b['power']][2],length/60)])
   if b.get('action') in ('walk','run'):fx.extend([('run' if b['action']=='run' else 'step1',i/30) for i in range(0,length,9)])
   for n,at in fx:tl['sfx'].append(dict(frame=st+round(30*at),name=n))
   cur=max(cur,st+length+4)
  cur+=round(30*s.get('tail',.6))
 tl['frames']=cur-1
 return tl
