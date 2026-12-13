"""Build the Stage 2 library offline from three Kenney archives. Run using Kokoro Python."""
import sys,json,subprocess,zipfile,wave
from pathlib import Path
import numpy as np
root=Path(__file__).resolve().parents[1]
bank=root/'assets/audio/studio'
ff=json.loads((root/'config/paths.json').read_text())['ffmpeg']
R=24000
rng=np.random.default_rng(814)
def save(kind,name,x):
 f=bank/kind/(name+'.wav')
 f.parent.mkdir(parents=True,exist_ok=True)
 x=x/max(abs(x).max()/0.85,np.mean(x*x)**.5/.155)
 with wave.open(str(f),'wb') as w:
  w.setparams((1,2,R,0,'NONE','NONE'))
  w.writeframes((x*32767).astype('<i2').tobytes())
def noise(n,k):
 x=np.cumsum(rng.normal(size=n+k))
 return (x[k:]-x[:-k])/k**.5
def add(x,y,t=0,g=1):
 i=round(t*R)
 if i<len(x):x[i:i+len(y)]+=g*y[:len(x)-i]
def tone(f,d,soft=.014,decay=3):
 t=np.arange(int(R*d))/R
 a=t*2*np.pi*f
 return (np.sin(a)+.24*np.sin(2*a+.4*np.sin(a))+.07*np.sin(3.002*a))*np.minimum(1,t/soft)*np.exp(-decay*t/d)*np.minimum(1,(d-t)*15)
sources={}
for pack in ['impact-sounds','interface-sounds','rpg-audio']:
 z=zipfile.ZipFile(Path(sys.prefix).parent/(pack+'.zip'))
 bank.mkdir(exist_ok=True,parents=True)
 (bank/(pack+'.txt')).write_bytes(z.read('License.txt'))
 for f in z.namelist():
  if f.endswith('.ogg'):sources[Path(f).stem]=(z,f)
cache={}
def sample(n):
 if n not in cache:
  z,f=sources[n]
  data=subprocess.check_output([ff,'-v','error','-i','pipe:0','-ar',str(R),'-ac','1','-f','f32le','-'],input=z.read(f))
  a=np.frombuffer(data,'<f4')
  cache[n]=a/max(abs(a).max(),.001)
 return cache[n]
layers=dict(step1='footstep_wood_000',step2='footstep_wood_001',run='footstep_concrete_001 cloth1',landing='impactSoft_heavy_000 footstep_concrete_000',thud='impactSoft_heavy_001 bookClose',thud_soft='dropLeather',boom='impactWood_heavy_000 impactSoft_heavy_000',hit='impactPunch_heavy_000 cloth2',kick='impactPunch_medium_001 impactSoft_heavy_000',whoosh='cloth3 cloth1',slip='cloth1 footstep_carpet_001',boing='pluck_001 dropLeather',pop='drop_001',whistle_down='cloth4 pluck_001',sting='bookClose bong_001',beam='cloth2 glass_001',clash='impactMetal_medium_000 impactPunch_medium_000',detonate='impactWood_heavy_001 impactGlass_heavy_001',frost='impactGlass_light_001 handleCoins',hum='cloth4',ignite='cloth2 bookFlip2',power_up='cloth1 glass_001',smash='impactPlank_medium_000 impactGlass_heavy_000',warp='cloth3 cloth2',zap='metalClick impactPlank_medium_000',door_open='doorOpen_1',door_close='doorClose_2',object='bookPlace1',page='bookFlip1',switch='switch_001')
for name,names in layers.items():
 x=np.zeros(R*2)
 for j,n in enumerate(names.split()):add(x,sample(n),j*.024,.58**j)
 t=np.arange(len(x))/R
 if name in ('boom','detonate','zap','ignite','smash'):
  x+=noise(len(x),32)*np.exp(-t*3.9)*.24+noise(len(x),3)*np.exp(-t*6)*.07
 if name in ('hit','kick','boom','landing','detonate','thud','smash','zap'):add(x,tone(72,.52,.003,7),0,.65)
 if name in ('warp','hum','power_up','beam','whoosh','frost'):
  x+=noise(len(x),45)*np.exp(-((t-.16)/.118)**2)*.18
  if name!='whoosh':
   for i,f in enumerate([196,294,392] if name!='frost' else [880,1320,1760]):add(x,tone(f,1.1,.06),i*.045,.24/(1+i))
  if name=='warp':add(x,x[:5400][::-1].copy(),.18,.7)
 for i in (1,2,3):add(x,x.copy(),.043*i,.105/i)
 x*=np.minimum(1,(2-t)*10)*np.minimum(1,t*900)
 save('sfx',name,x[:min(len(x),np.flatnonzero(abs(x)>.0003)[-1]+800)])
print('effects',flush=True)
rooms=dict(bedroom='cloth1 footstep_carpet_001',classroom='bookFlip1 bookPlace1',gym='impactSoft_heavy_000 footstep_concrete_001',house='creak2 footstep_wood_001',kitchen='metalPot1 impactPlate_light_000',living_room='cloth2 creak1',office='switch_001 bookFlip2',park='footstep_grass_000 cloth2',restaurant='impactPlate_light_001 metalPot3',street='footstep_concrete_000 footstep_concrete_001')
for i,(name,events) in enumerate(rooms.items()):
 t=np.arange(24*R)/R
 x=(noise(len(t),90+7*i)+.18*noise(len(t),7))*(.72+.16*np.sin(t*np.pi/4))
 if name=='street':x+=noise(len(t),135)*np.exp(-((t-12)/3)**2)*3
 if name=='park':
  for j in [3,3.26,15,16]:add(x,tone(1640+60*j,.18),j,1.6)
 for j,n in enumerate(events.split()*2):add(x,sample(n),2+j*5+rng.random()*2,3)
 save('ambience',name,x)
tracks={'pocket_comedy':(112,2,'1645'),'late_bus':(102,0,'1451'),'roof_run':(138,4,'6452'),'rush_action':(150,7,'6265'),'quiet_steps':(84,2,'6246'),'hidden_minute':(92,5,'6415'),'paper_stars':(72,0,'1564'),'after_rain':(78,7,'4361'),'morning_walk':(96,5,'1425'),'small_talk':(105,9,'2516'),'other_side':(88,4,'6324'),'last_second':(118,0,'6465')}
for i,(name,(bpm,key,seq)) in enumerate(tracks.items()):
 beat=60/bpm
 x=np.zeros(round(32*beat*R))
 def note(n,at,d,g,soft=.015):
  f=130.8128*2**((key+12*(n//7)+[0,2,4,5,7,9,11][n%7])/12)
  y=tone(f,d*beat,soft)*g
  add(x,y,at*beat)
  excess=round(at*beat*R)+len(y)-len(x)
  if excess>0:add(x,y[-excess:])
 for bar,ch in enumerate(seq*2):
  n=int(ch)-1
  b=bar*4
  note(n-7,b,3.8,.6)
  for j,h in enumerate([0,2,4]):note(n+h,b+.042*j,4.6,.32,.13)
  for j in range(4):
   if (bar+j+i)%4 or i in (2,3):
    note(n+[0,4,2,7][(j+i+bar//2)%4]+7,b+j+(.5 if i%2 else 0),.56 if i<4 else 1.55,.28 if bar<4 else .2)
   if i in (2,3,11,0,8,9):
    add(x,tone(75,.22,.003,5) if j%2==0 else noise(2600,5)*np.exp(-np.arange(2600)/480)*.24,(b+j)*beat,.53)
    add(x,noise(1600,1)*np.exp(-np.arange(1600)/300),(b+j+.5)*beat,.047)
  if i in (2,3,11):note(n-7,b+2.5,1,.58)
  if bar in (3,7):note(n+9,b+3.5,1.2,.32)
 save('music',name,x)
print('bank ready')
