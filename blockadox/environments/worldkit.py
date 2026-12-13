"""Phase 10. Local Z is the bottom of a block. Repeats share the prop mesh cache."""
from . import blocks

def install(lib):
    colors = dict(pine='165346', moss='37815a', tip='91c855', grass='6cb563', dirt='cd9c6d',
        bay='287d86', lagoon='52bcc4', deep='193349', cloud='fff0d2', oak='ad613b',
        apricot='ffac48', coral='ef6450', lilac='9282de', petal='ff97ac', denim='385581',
        soil='5d3f3c', slate='445267', brass='eaa957', plum='512d52', neon='6be4ed',
        pane='427488', mist='7095ac', peach='ffd6af', umber='a66546', oat='e1cda6',
        wall_blue='6996b2', wall_peach='ebc496', wall_green='95cbbb', wall_red='ae4943',
        wall_cream='f4d8b7', wood_floor='bc8055', tile_white='e4dcc6', leaf='388556',
        leaf2='73b548', stoneblue='617a96', amber='ffc06d')
    blocks.PALETTE.update({k:tuple(x/255 for x in bytes.fromhex(v)) for k,v in colors.items()})
    blocks.GLOW.update(neon=1.25,amber=.8)
    def add(name,*boxes):
        lib.setdefault(name,{'boxes':[]})['boxes'].extend(boxes)

    # Tiered crowns, bark, wildflowers and low garden edging.
    lib['tree']['boxes']=[(0,0,0,.41,.43,2.62,'trunk'),(0,0,1.91,2.05,1.95,1.1,'moss'),
        (.1,0,2.95,1.77,1.65,.76,'leaf2'),(-.05,.09,3.65,1.15,1,.39,'tip')]
    for i,(x,y) in enumerate([(-1,0),(1,0),(0,-1),(0,1)]):
        add('tree',(x*.32,y*.32,0,.35,.35,.28,'wood_dark'),
            (x*.48,y*.48,1.54+i*.09,.78 if x else .19,.78 if y else .19,.27,'trunk'),
            (x*.95,y*.95,1.78+i*.19,1.02,1.03,.87,'leaf'),
            (x*.98,y*.98,2.63+i*.19,.78,.81,.38,'leaf2'),
            (x*.24,y*.24,.44+i*.21,.13,.13,.36,'wood_dark'))
    add('fir',(0,0,0,.36,.35,2.7,'trunk'))
    for i in range(5):
        a=2.15-.41*i
        add('fir',(0,0,1+i*.68,a,a,.75,['pine','moss','pine','moss','leaf'][i]))
    lib['flowers']['boxes']=[]
    for i in range(11):
        x=(i-5)*.115
        y=(i%3-1)*.18
        h=.19+i%4*.055
        add('flowers',(x,y,0,.054,.052,h,'pine'),(x,y,h,.135,.126,.1,['cloud','apricot','coral','petal'][i%4]),
            (x+.04,y,.08,.11,.08,.075,'leaf2'))
    for i in range(7):
        add('tuft',((i-3)*.106,.13*(i%3),0,.076,.08,.09+.034*(i%4),['leaf','tip','moss'][i%3]))
    add('planter',(0,0,0,1.48,.62,.4,'oak'),(0,0,.36,1.56,.68,.09,'wood_dark'),(0,0,.45,1.44,.54,.04,'soil'),
        *((x,y,z+.48,w,d,h,c) for x,y,z,w,d,h,c in lib['flowers']['boxes']))
    for x in (-.61,.61):
        add('bench',(x,0,.27,.055,.49,.045,'metal_dark'),(x,.19,.42,.038,.062,.27,'metal_dark'))
    add('bench',(0,.2,.54,1.62,.06,.13,'oak'))
    for i in range(5):
        add('pavers',(-1.2+.6*i,0,0,.58,.23,.036,'oat' if i%2 else 'beige'))
    add('pool',(0,0,0,2.3,2.3,.19,'stoneblue'),(0,0,.19,2.13,2.13,.055,'lagoon'),
        (0,0,.24,.49,.49,.78,'deep'),(0,0,1,1.1,1.1,.12,'stoneblue'),(0,0,1.12,.23,.23,.45,'lagoon'))
    for s in (-1,1):
        for x,y,w,h in [(s,0,.13,2.16),(0,s,2.16,.13)]:
            add('pool',(x,y,.2,w,h,.15,'cloud'),(x*.52,y*.52,.24,min(w,.42),min(h,.42),.9,'lagoon'))
    # Distant skyline. No lights or geometry inside buildings.
    for i in range(5):
        h=4+(i*7)%9
        x=(i-2)*3.3
        add('skyline',(x,0,0,3.18,3,h,'mist' if i%2 else 'stoneblue'),(x,0,h,2,1.5,.65,'slate'))
        for j in range(1,h,2):
            add('skyline',(x,-1.51,j,2.6,.04,.39,'pane'))
    # Background extras are single rigid meshes. Parent or key the prop for travel.
    for i,(skin,hair,shirt,legs) in enumerate([('umber','deep','apricot','denim'),('peach','oak','bay','deep'),
                                               ('terracotta','soil','lilac','slate'),('oat','plum','coral','deep')]):
        k='extra_'+str(i+1)
        add(k,(0,0,.69,.46,.26,.68,shirt),(0,0,1.36,.5,.49,.51,skin),(0,0,1.8,.54,.54,.14,hair),
            (0,.2,1.53,.54,.14,.35,hair),(0,-.25,1.46,.13,.024,.025,'soil'),
            (0,-.14,1.2,.45,.025,.065,'cloud'),(0,0,.66,.46,.28,.15,legs))
        for s in (-1,1):
            add(k,(s*.12,s*.04,.09,.21,.24,.63,legs),(s*.12,s*.04-.03,0,.22,.31,.13,'cloud'),
                (s*.33,0,1,.19,.22,.36,shirt),(s*.33,0,.72,.17,.19,.3,skin),
                (s*.11,-.25,1.6,.064,.022,.09,'deep'),(s*.1,-.266,1.66,.022,.01,.025,'white'))
        if i%2: add(k,(-.19,-.24,1.71,.19,.08,.21,hair),(0,.3,1.7,.32,.22,.31,hair))
        else: add(k,(0,-.09,1.86,.55,.73,.072,shirt),(0,0,1.93,.49,.49,.09,shirt))
    interiors(lib,add)
    exteriors(lib,add)


def interiors(lib,add):
    # Frames and joinery inherit the original origin and hinge.
    for s in (-1,1):
        add('window',(s*.635,-.11,.02,.16,.14,1.23,'bay'),(s*.64,-.19,.35,.18,.05,.08,'brass'))
        for z,h in [(.16,.76),(1.19,.92)]:
            lib['door']['children']['leaf']['boxes'].extend([
                (.51,.034*s,z,.78,.019,h,'wood_dark'),(.51,.047*s,z+.055,.68,.016,h-.11,'wood')])
    add('window',(0,-.13,1.2,1.55,.2,.09,'oak'),(0,-.065,.75,1.09,.04,.05,'cloud'),
        (0,-.14,-.055,1.53,.23,.07,'oak'))
    for x,h in [(-.4,.24),(-.2,.38),(.17,.28),(.38,.17)]:
        add('window',(x,-.022,.08,.21,.011,h,'mist'))
    for i in range(3):
        add('window',(0,-.105,1.06-i*.065,1.16,.04,.04,'cloud'))
    add('door',(0,-.105,2.36,1.43,.12,.11,'oak'),(0,-.101,2.52,.34,.07,.12,'brass'))
    add('bed',(0,-.62,.421,1.19,.42,.04,'bay'),(0,.4,.421,1.16,.13,.05,'cloud'))
    for x in (-.42,.42):
        add('bed',(x,-.27,.425,.042,1.45,.02,'white'),(x,1.027,.43,.042,.04,.4,'brass'))
        add('sofa',(x*1.64,.01,.285,.36,.25,.37,'apricot' if x>0 else 'cloud'))
    for s in (-1,1):
        add('rug',(0,s*.68,.016,2.26,.045,.006,'bay'),(s*1.11,0,.016,.04,1.37,.006,'bay'))
        for j in range(8):
            add('rug',(s*1.22,-.67+j*.19,.001,.1,.057,.009,'cloud'))
    for j in range(7):
        add('rug',((j-3)*.29,0,.016,.18,.55 if j%2 else .28,.006,'oak'))
    add('study_set',(-.08,0,0,.3,.21,.035,'denim'),(-.085,0,.035,.28,.2,.024,'cloud'),
        (-.08,0,.06,.3,.21,.013,'coral'),(.16,0,0,.08,.08,.13,'bay'))
    for i in range(3):
        add('study_set',(.14+i*.024,0,.12,.014,.016,.12+i*.026,['apricot','coral','pine'][i]))
    add('shelf',(0,0,0,1.54,.27,.07,'wood_dark'))
    for i in range(7):
        add('shelf',(-.63+i*.113,0,.07,.1,.22,.22+.05*(i%3),['bay','cloud','coral','brass'][i%4]),
            (-.63+i*.113,-.114,.123,.086,.013,.023,'cloud'))
    add('shelf',(.44,0,.07,.28,.22,.21,'terracotta'),(.44,0,.28,.37,.24,.19,'moss'),(.37,0,.47,.18,.19,.1,'tip'))
    add('mural',(0,0,0,1.48,.06,.95,'deep'),(0,-.04,.055,1.37,.035,.84,'bay'),
        (.29,-.064,.49,.29,.018,.29,'apricot'),(-.34,-.07,.64,.41,.012,.06,'peach'))
    for j in range(13):
        x=(j-6)*.103
        add('mural',(x,-.08,.058,.104,.021,.57-.067*abs(j-4),'stoneblue'),
            (x,-.096,.058,.104,.02,.32-.029*abs(j-9),'pine'))
    for j in range(5):
        add('whiteboard',(-.6,-.04,.86-.123*j,.67-.09*(j%3),.015,.024,'denim'),
            (.18+.15*j,-.04,.24,.1,.016,.15+j*.11,'coral' if j==3 else 'bay'))
    add('picture',(0,-.035,.064,.64,.02,.18,'moss'),(.1,-.04,.32,.145,.02,.15,'apricot'))
    add('pendant',(0,0,0,.46,.46,.09,'amber'),(0,0,.08,.53,.53,.12,'deep'),
        (0,0,.2,.34,.34,.12,'bay'),(0,0,.32,.034,.034,.64,'deep'))
    add('spices',(0,0,0,.7,.18,.04,'oak'))
    for j in range(4):
        x=(j-1.5)*.16
        add('spices',(x,0,.04,.125,.13,.2,['tomato','tip','apricot','white'][j]),(x,0,.24,.13,.14,.05,'deep'),
            (x,-.067,.1,.1,.012,.065,'cloud'))
    add('diner_set',(0,0,0,.24,.14,.035,'brass'),(-.06,0,.035,.09,.09,.19,'red'),
        (.06,0,.035,.09,.09,.17,'yellow'),(-.06,0,.224,.04,.04,.05,'white'),(.06,0,.204,.04,.04,.05,'white'))
    add('runner',(0,0,.661,.34,.806,.004,'fabric_red'))
    for x in [-.29,.29]:
        add('counter',(x,-.331,.1,.51,.018,.57,'oat'),(x,-.35,.17,.44,.021,.43,'cloud'),
            (x,-.38,.72,.21,.07,.034,'brass'))
    add('locker',(0,0,0,.57,.51,1.96,'deep'),(0,-.26,.065,.51,.038,1.83,'bay'),(.16,-.295,.93,.045,.05,.21,'brass'))
    for i in range(4):
        add('locker',(0,-.285,1.53+i*.07,.31,.02,.024,'deep'))
    add('treadmill',(0,0,0,1,2,.17,'slate'),(0,0,.17,.78,1.95,.02,'deep'),
        (0,.78,1.07,1.02,.2,.42,'deep'),(0,.668,1.16,.49,.03,.24,'neon'))
    for s in (-1,1):
        add('treadmill',(s*.44,.72,.17,.096,.13,1.1,'metal'),(s*.44,.46,1.07,.115,.75,.12,'deep'),
            (s*.45,0,.17,.04,1.9,.035,'coral'))
        add('rack',(s*.98,0,0,.09,.52,1.2,'slate'))
    for z in (.35,.86):
        add('rack',(0,0,z,2,.44,.095,'metal_dark'))
        for x in (-.65,0,.65):
            add('rack',(x,0,z+.2,.46,.066,.066,'metal'))
            for s in (-1,1): add('rack',(x+s*.19,0,z+.096,.16,.27,.27,'deep'),
                (x+s*.19,-.14,z+.16,.083,.02,.1,'apricot' if z<.6 else 'coral'))
    add('crate',(0,0,0,.85,.85,.85,'oak'))
    for s in (-1,1):
        add('crate',(s*.33,0,0,.086,.88,.88,'slate'),(0,0,.39,.88,.88,.08,'wood_dark'))
    add('rift',(0,0,0,2.6,.73,.18,'deep'),(0,0,2.65,2.36,.48,.3,'slate'),(0,-.26,2.72,1.84,.06,.085,'neon'))
    for s in (-1,1):
        add('rift',(s,0,.18,.36,.49,2.48,'deep'),(s*.86,-.26,.18,.083,.06,2.54,'neon'))
        for i in range(5): add('rift',(s*1.12,-.25,.43+i*.44,.2,.1,.12,'lilac'))


def exteriors(lib,add):
    # Awning, shopfront, sill boxes and cornices.
    lib['building']['boxes']=[(0,0,0,6,4,8.7,'brick'),(0,0,8.68,6.25,4.3,.31,'cloud'),
        (0,-2.03,0,1.29,.12,2.37,'deep'),(0,-2.1,.21,1.08,.06,1.97,'pane'),
        (0,-2.12,2.55,5.88,.42,.55,'deep'),(0,-2.37,2.71,2.5,.08,.18,'amber')]
    for i in range(15):
        add('building',((i-7)*.38,-2.52,2.38,.38,1.06,.19,'cloud' if i%2 else 'coral'))
    for s in (-1,1):
        add('building',(s*1.77,-2.05,.3,1.86,.13,1.88,'pane'),(s*1.77,-2.124,.32,.065,.046,1.85,'brass'),
            (s*2.86,-2.06,0,.21,.22,8.73,'oat'))
    for z in (3.45,6.05):
        add('building',(0,-2.08,z-.28,5.84,.26,.18,'cloud'))
        for x in (-1.84,0,1.84):
            add('building',(x,-2.056,z,1.37,.14,1.84,'cloud'),(x,-2.14,z+.07,1.18,.08,1.67,'pane'),
                (x,-2.19,z+.07,.065,.046,1.67,'oat'),(x,-2.2,z+1.26,1.19,.05,.073,'cloud'),
                (x,-2.27,z,1.49,.46,.21,'oak'),(x,-2.28,z+.21,1.34,.38,.21,'moss'))
    add('cottage',(0,0,0,7,4.8,3.45,'oat'),(0,0,0,7.14,4.91,.39,'brick'),(0,-2.46,0,1.44,.16,2.65,'deep'),
        (0,-2.56,0,1.22,.09,2.52,'bay'),(.42,-2.66,1.13,.13,.15,.13,'brass'),(0,-2.62,1.6,.8,.05,.62,'amber'),
        (0,-2.96,2.71,3,1.5,.24,'deep'),(2.15,.7,3.5,.63,.62,2.17,'brick'),(2.15,.7,5.67,.78,.76,.16,'cloud'))
    for j in range(7):
        add('cottage',(0,0,3.34+.29*j,7.8-j*.91,5.57-j*.58,.3,'deep' if j==0 else 'terracotta' if j%2 else 'oak'))
    for s in (-1,1):
        add('cottage',(s*1.32,-3.53,0,.16,.16,2.76,'wood_dark'),(s*2.24,-2.46,.86,1.64,.17,1.64,'cloud'),
            (s*2.24,-2.56,.97,1.45,.05,1.4,'pane'),(s*2.24,-2.6,1.6,1.49,.06,.095,'cloud'),
            (s*2.24,-2.6,.97,.092,.06,1.49,'cloud'),(s*2.24,-2.64,.78,1.78,.42,.16,'oak'),
            (s*1.32,-3.67,1.96,.22,.2,.32,'amber'))


def trim(room,coll,origin,details):
    """One mesh for floor seams, wainscoting, beams and trim. Leave openings clear."""
    w,d,h=room['size']
    style=room['finish']
    boxes=[]
    # Independent pendant rails keep the tops open to existing high cameras.
    for y in sorted({it['pos'][1] for it in details if it['prop']=='pendant' and 'pos' in it}):
        boxes.append((0,y,h-.016,w,.105,.094,'deep'))
    tile=room['floor']!='wood_floor'
    rows=round(d/(.67 if tile else .34))
    cols=round(w/(.67 if tile else 1.64))
    for j in range(rows):
        y=(j+.5)*d/rows-d/2
        for i in range(cols):
            mat=room['floor']
            if (i+2*j)%4==0:
                mat=tuple(v*.925 for v in blocks.PALETTE[mat])
            boxes.append(((i+.5)*w/cols-w/2,y,.0002,w/cols-.013,d/rows-.011,.004,mat))
    for wall in ['back','right','left']:
        length=w if wall=='back' else d
        def panel(u,z,span,depth,height,mat):
            if wall=='back': boxes.append((u,d/2-depth/2,z,span,depth,height,mat))
            else: boxes.append(((1 if wall=='right' else -1)*(w/2-depth/2),u,z,depth,span,height,mat))
        panel(0,h-.15,length,.1,.15,style)
        panel(0,h,length,.07,1.85,style)
        panel(0,h-.195,length,.06,.045,'brass')
        gaps=sorted(o['u'] for o in room.get('openings',{}).get(wall,[]) if o['type']=='door')
        start=-length/2
        for end in [u-.63 for u in gaps]+[length/2]:
            span=end-start
            if span>.02:
                mid=(start+end)/2
                panel(mid,0,span,.027,.75,style)
                panel(mid,0,span,.064,.105,'deep')
                panel(mid,.74,span,.079,.058,'cloud')
                for j in range(1,int(span/.43)):
                    panel(start+j*.43,.1,.031,.04,.63,'wood_dark' if style=='oak' else 'slate')
            start=end+1.26
    me=blocks.build_mesh('W10_'+coll.name,boxes)
    blocks.add_object(coll.name+'_finish',me,coll,(*origin,0))

