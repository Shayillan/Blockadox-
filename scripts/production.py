"""Serial local production jobs. Queue and scripts survive Studio restarts."""
from pathlib import Path
import os,sys,time,threading,json,shutil,subprocess,uuid,re
from blockadox import tools,powers
from blockadox.validate.episode_check import ACTIONS,TONES,EMOTIONS
from scripts import series,meters
from scripts.series import read,write,require,slug

BASE=tools.OUTPUT_ROOT
WORK=BASE/'production'
QUEUE=WORK/'jobs.json'
PLATFORMS=['TikTok','Instagram Reels','YouTube Shorts','Facebook Reels']
lock=threading.RLock()
current=None
telemetry={}
def jobs():return read(QUEUE,[])
def dest(j):return BASE/'episodes'/j['name']/j['quality']
def path(j):return WORK/j['id']/(j['name']+'.json')
def progress(j):
    try:return read(dest(j)/'progress.json',{})
    except (ValueError,OSError):return {}
def result(j):
    if j['id'] in ('pilot_preview','pilot_standard'):
        return tools.ROOT/'Pilot'/j['quality']
    return WORK/j['id']/'release'
def child_alive(pid):
    if not pid or os.name!='nt':return False
    import ctypes
    k=ctypes.windll.kernel32
    h=k.OpenProcess(0x100000,0,pid)
    if not h:return False
    try:return k.WaitForSingleObject(h,0)==258
    finally:k.CloseHandle(h)
def recover(items):
    for j in items:
        if j['state']=='running' and not child_alive(j.get('pid')):
            j['state']='queued'
            j['extra']=[x for x in j['extra'] if x!='--fresh']
            j['note']='Resuming interrupted job'
    return items

def stage(name,ep,req,enqueue=True):
    name=slug(name)
    quality=req.get('quality','preview')
    require(quality in ('preview','standard','final'),'Choose a quality preset.')
    with lock:
        p=tools.ROOT/'episodes'/(name+'.json')
        if p.exists() and read(p)!=ep:
            require(req.get('revision_ok') and req.get('loaded')==name,'Load that episode before revising it, or use a new file name.')
            write(WORK/'revisions'/name/(str(time.time_ns())+'.json'),read(p))
        write(p,ep)
        if not req['story'].strip().startswith('{'):
            p.with_suffix('.story.txt').write_text(req['story'],encoding='utf8')
        if not enqueue:return
        items=jobs()
        j=dict(id=uuid.uuid4().hex,name=name,quality=quality,state='queued',social=ep.get("social",{}),
               extra=[flag for field,flag in [('fresh','--fresh'),('remix','--remix')] if req.get(field)],
               created=time.time())
        write(path(j),ep)
        if ep.get('series'):
            write(path(j).parent/'bible.json',read(series.BOOKS/(slug(ep['series'])+'.json')))
        items.append(j)
        write(QUEUE,items)
        return j['id']

def control(ident,op):
    with lock:
        items=jobs()
        j=next((x for x in items if x['id']==ident),None)
        require(j is not None,'No such job.')
        if op=='cancel' and j['state'] in ('queued','running'):
            if j['state']=='running' and current and current.poll() is None:
                (path(j).parent/'pause').touch()
            elif j['state']=='running':
                raise ValueError('Reconnecting to a running job. Wait for it to finish.')
            j['state']='pausing' if j['state']=='running' else 'paused'
        elif op=='resume' and j['state'] in ('paused','error'):
            j.update(state='queued',extra=[x for x in j['extra'] if x!='--fresh'],note='')
        else:raise ValueError('Refresh the queue and select a pending or interrupted job.')
        write(QUEUE,items)

def release(j):
    pr=progress(j)
    require(pr.get('stage')=='done','Renderer stopped without a verified video. Resume this job.')
    v=Path(pr['video'])
    require(v.is_file() and BASE.resolve() in v.resolve().parents,'Output missing.')
    out=result(j)
    out.mkdir(exist_ok=True)
    for file in [v,*[v.parent/n for n in ('dialogue.srt','timeline.json','thumbnail.jpg','CREDITS.txt')]]:
        if file.is_file():
            target=out/('master.mp4' if file==v else file.name)
            shutil.copy2(file,target)
    if not (out/'thumbnail.jpg').exists():
        tools.ffmpeg(['-ss','0.25','-i',v,'-frames:v','1',out/'thumbnail.jpg'])
    require((out/'master.mp4').stat().st_size==v.stat().st_size,'Incomplete video copy.')
    write(out/'metadata.json',metadata(read(path(j))))
    import hashlib
    with (out/'master.mp4').open('rb') as file:
        write(out/'verified.json',dict(bytes=v.stat().st_size,sha256=hashlib.file_digest(file,'sha256').hexdigest()))
    return str(out/'master.mp4')

def metadata(ep):
    return dict(title=ep['title'],caption='',description='',hashtags=[]) | ep.get('social',{})

def tick():
    global current
    with lock:
        items=jobs()
        for item in items:
            if item['state']=='pausing':
                if child_alive(item.get('pid')):return
                item['state']='paused'
                write(QUEUE,items)
            if item['state']=='running':
                if child_alive(item.get('pid')):return
                recover(items)
                write(QUEUE,items)
        j=next((x for x in items if x['state']=='queued'),None)
        if not j:return
        logfile=path(j).parent/'run.log'
        try:
            stopfile=path(j).parent/'pause'
            if stopfile.exists():stopfile.rename(stopfile.with_name('pause_'+str(time.time_ns())))
            require(shutil.disk_usage(BASE).free> (2 if j['quality']=='preview' else 10)*10**9,'Low disk space. Archive previous frame folders, then resume.')
            with logfile.open('w',encoding='utf8') as log:
                current=subprocess.Popen([sys.executable,'-B','-u',str(tools.ROOT/'scripts/make_episode.py'),str(path(j)),j['quality'],*j['extra']],cwd=tools.ROOT,stdout=log,stderr=subprocess.STDOUT,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0),env=dict(os.environ,BDX_PAUSE=str(stopfile),BDX_OUTPUT=str(BASE),PYTHONIOENCODING='utf8'))
            j.update(state='running',pid=current.pid,started=time.time(),note='')
            write(QUEUE,items)
        except Exception as e:
            j.update(state='error',note=str(e))
            write(QUEUE,items)
            return
    rc=current.wait()
    with lock:
        current=None
        items=jobs()
        row=next(x for x in items if x['id']==j['id'])
        if row['state'] in ('paused','pausing'):
            row['state']='paused'
            write(QUEUE,items)
            return
        try:
            require(rc==0,logfile.read_text(encoding='utf8',errors='replace')[-800:] or 'Render interrupted. Resume from cache.')
            row.update(video=release(row),state='done',elapsed=round(time.time()-j['started'],1))
        except Exception as e:row.update(state='error',note=str(e))
        write(QUEUE,items)

def start():
    WORK.mkdir(exist_ok=True,parents=True)
    def monitor():
        global telemetry
        while True:
            telemetry=meters.sample(BASE)
            time.sleep(6)
    def work():
        while True:
            try:tick()
            except Exception as e:print('Queue:',e)
            time.sleep(1)
    for fn in (monitor,work):threading.Thread(target=fn,daemon=True).start()

def gallery():
    entries=[]
    for q in ('preview','standard'):
        j={'id':'pilot_'+q,'name':'dead_letter_s01e01','quality':q,'state':'done'}
        folder=result(j)
        video=folder/'master.mp4'
        manifest=read(folder/'verified.json',{})
        if video.is_file() and video.stat().st_size==manifest.get('bytes') and video.stat().st_size>0:
            j.update(video=str(video),social=read(folder/'metadata.json',{}))
            entries.append(j)
    return entries+jobs()

def status():
    items=jobs()
    active=next((j for j in items if j['state']=='running'),None)
    last=active or (items[-1] if items else {})
    p=progress(active) if active else {}
    if last.get('state')=='done':p=dict(stage='done',video=last['video'],pct=100)
    if last.get('state')=='error':p=dict(stage='error',msg=last.get('note'))
    return dict(running=bool(active),name=last.get('name'),quality=last.get('quality'),progress=p,exit=0 if last.get('state')=='done' else None,log=[last.get('note','')],jobs=gallery(),meters=telemetry)

def find(ident):
    j=next((x for x in gallery() if x['id']==ident and x['state']=='done'),None)
    require(j is not None,'Select a completed preview or final.')
    return j

def export(req):
    j=find(req['id'])
    require(j['quality']!='preview','Render Standard or High before exporting.')
    platform=req['platform']
    require(platform in PLATFORMS,'Choose a platform.')
    src=result(j)
    dst=BASE/'exports'/j['name']/platform
    staging=dst/('.partial_'+uuid.uuid4().hex)
    staging.mkdir(parents=True)
    meta=read(src/'metadata.json')
    if (src/'verified.json').exists():
        import hashlib
        manifest=read(src/'verified.json')
        with (src/'master.mp4').open('rb') as file:
            require(hashlib.file_digest(file,'sha256').hexdigest()==manifest['sha256'],'Master failed integrity check. Restore it from backup.')
    for key in ('caption','description','hashtags'):
        if key in req:meta[key]=req[key]
    for f in ('master.mp4','dialogue.srt','thumbnail.jpg'):
        shutil.copy2(src/f,staging/f)
    write(staging/'metadata.json',dict(meta,platform=platform))
    final=dst/str(time.time_ns())
    staging.rename(final)
    return str(final)

