"""Human-authored canon and script checks. No inference or network service."""
import json, os, re, time, uuid
from pathlib import Path
from blockadox import tools, powers
from blockadox.validate.episode_check import check

BOOKS=tools.ROOT/'series'
def slug(v):
    if not isinstance(v,str) or not re.fullmatch('[a-z][a-z0-9_]{0,55}',v):
        raise ValueError('Use a lowercase ID starting with a letter, then letters, digits or underscores.')
    return v

def read(p,default=None):
    return json.loads(p.read_text(encoding='utf8')) if p.exists() else default

def write(p,x):
    p.parent.mkdir(parents=True,exist_ok=True)
    tmp=p.with_suffix('.'+uuid.uuid4().hex+'.tmp')
    with tmp.open('w',encoding='utf8') as f:
        json.dump(x,f,indent=2,allow_nan=False)
        f.flush()
        os.fsync(f.fileno())
    tmp.replace(p)

def require(test,message):
    if not test:raise ValueError(message)

def index(x):
    key=(x['season'],x['episode'])
    require(all(type(v)==int and 1<=v<=9999 for v in key),'Season and episode must be positive integers.')
    return key

def validate(book,cast):
    slug(book['id'])
    require(book['title'].strip(),'Enter a series title.')
    for field in ('relationships','mysteries','events','history'):
        require(isinstance(book[field],list),field+' must be a list.')
    chars=book['characters']
    require(chars and book['locations'],'List your characters and locations.')
    for name,p in chars.items():
        slug(name)
        require(p['preset'] in cast and p.get('voice',p['preset']) in cast,name+': choose a registered character and voice.')
        require(p['role'] in ('hero','villain','support'),name+': use hero, villain or support.')
        require(set(p['abilities'])<=powers.POWERS.keys(),name+': unknown ability.')
        for k in ['injuries','inventory','transformations','progression']:
            require(isinstance(p[k],list),name+': '+k+' must be a list.')
    for rel in book['relationships']:
        require(set(rel['between'])<=chars.keys(),'Relationship refers to an unknown character.')
    for loc in book['locations']:
        require((tools.ROOT/'assets/environments'/(slug(loc)+'.json')).exists(),'Unknown location '+loc)
    for field in ('history','events'):
        keys=[index(r) for r in book[field]]
        require(keys==sorted(keys),'Put '+field+' in episode order.')
        if field=='history':
            require(len(set(keys))==len(keys),'Duplicate season / episode in history.')
            for row in book[field]:
                require(row['summary'].strip(),'Add an episode summary.')
    return book

def save(book,cast):
    validate(book,cast)
    p=BOOKS/(book['id']+'.json')
    old=read(p,{})
    require(book.get('revision',0)==old.get('revision',0),'Bible changed. Reload before saving.')
    if old:write(BOOKS/'history'/book['id']/(str(old['revision'])+'.json'),old)
    book['revision']=book.get('revision',0)+1
    write(p,book)
    return book

def bind(ep,book,cast):
    validate(book,cast)
    key=index(ep)
    require(book['id']==ep['series'],'Select the matching series.')
    require(65<=ep.get('target_seconds',75)<=90,'Choose a 65 to 90 second target.')
    require(ep.get('audio',{}).get('subtitles',True),'Series releases need subtitles.')
    profiles=book['characters']
    for name,c in ep['characters'].items():
        require(name in profiles,'Add '+name+' to the bible first.')
        ref=profiles[name]
        for f in ('preset','voice'):
            val=ref.get(f,ref['preset'])
            require(c.setdefault(f,val)==val,name+': '+f+' differs from the bible.')
    for sc in ep['scenes']:
        require(sc['env'] in book['locations'],'Add '+sc['env']+' to locations first.')
        for b in sc['beats']:
            if 'power' in b:
                for k in powers.names(b):
                    require(k in profiles[b['do']]['abilities'],b['do']+' has not unlocked '+k+'. Edit the bible or change the power.')
    return ep

def plan(ep):
    rows=[]
    t=0
    for sc in ep['scenes']:
        t+=sc.get('intro',.8)
        start=t
        for i,b in enumerate(sc['beats'],1):
            start=(start if b.get('with') else t)+b.get('delay',0)
            n=b.get('dur',b.get('pause',1.25))
            if 'say' in b:n=max(b.get('dur',0),.38+len(b['text'].split())/3.32)
            rows.append(dict(scene=sc.get('id',sc['env']),beat=i,start=round(start,2),duration=round(n,2),
                actor=b.get('say',b.get('do',b.get('react','-'))),label=b.get('text') or b.get('power') or b.get('action') or b.get('emotion','pause'),
                shot=b.get('camera',{}).get('type','auto')))
            t=max(t,start+n+4/30)
        t+=sc.get('tail',.6)
    return {'estimate':round(t,1),'timeline':rows}

def structure(data):
    """Evaluate the closed production contract shipped with this project."""
    root=read(tools.ROOT/'episode.schema.json')
    def visit(value,spec,label):
        if '$ref' in spec:
            return visit(value,root['$defs'][spec['$ref'].split('/')[-1]],label)
        if 'enum' in spec:
            require(value in spec['enum'],f"{label} must be one of {spec['enum']}")
        typ=spec.get('type')
        if typ:
            allowed={'string':(str,), 'array':(list,), 'object':(dict,), 'integer':(int,),
                     'boolean':(bool,), 'number':(int,float)}
            require(type(value) in allowed[typ],f'{label} needs a JSON {typ}.')
        if typ=='string':
            require(len(value.strip())>=spec.get('minLength',0),f'{label} needs text.')
            if 'pattern' in spec:
                require(re.fullmatch(spec['pattern'],value),f'{label} has an invalid format or unsupported name.')
        if typ in ('integer','number'):
            lo,hi=spec.get('minimum',float('-inf')),spec.get('maximum',float('inf'))
            require(lo<=value<=hi and abs(value)<float('inf'),f'{label} must be between {lo} and {hi}.')
        if typ=='array':
            require(spec.get('minItems',0)<=len(value)<=spec.get('maxItems',float('inf')),f'{label} has an invalid item count.')
            for i,child in enumerate(value):
                visit(child,spec['prefixItems'][i] if 'prefixItems' in spec else spec.get('items',{}),f'{label}[{i+1}]')
        if isinstance(value,dict):
            require(len(value)>=spec.get('minProperties',0),f'{label} cannot be empty.')
            required=list(spec.get('required',[]))
            for k,fields in spec.get('dependentRequired',{}).items():
                if k in value:required.extend(fields)
            for k in required:require(k in value,f'Add {label}.{k}.')
            for k,child in value.items():
                sub=spec.get('properties',{}).get(k,spec.get('additionalProperties',True))
                require(sub is not False,f'Unknown field {label}.{k}. See episode.schema.json.')
                if isinstance(sub,dict):visit(child,sub,label+'.'+k)
        def matches(candidate):
            try:visit(value,candidate,label)
            except ValueError:return False
            return True
        if 'oneOf' in spec:
            require(sum(map(matches,spec['oneOf']))==1,f'{label} needs exactly one of say with text, do, react or pause.')
        if 'anyOf' in spec:
            require(any(map(matches,spec['anyOf'])),f'{label} does not match an allowed form. Check type and coordinates.')
        if 'not' in spec:require(not matches(spec['not']),f'{label} has conflicting fields.')
        for clause in spec.get('allOf',[]):
            if matches(clause['if']):visit(value,clause['then'],label)
    visit(data,root,'episode')
