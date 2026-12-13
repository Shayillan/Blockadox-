"""Cast 09. Dimensions in mm. Same deformation groups as block_human."""
import bmesh
from math import radians
from mathutils import Euler, Vector

PALETTE = dict(ink='1b1521', cream='fff5df', white='ffffff', sea='117785',
               mint='53e8dc', cocoa='492433', chest='77382a', copper='a95530',
               navy='142343', denim='253456', blue='1556ca', sky='398dff',
               gold='ffad25', coral='dc7152', gum='421631', pink='fe6577',
               sole='d5e2ec', leather='354972')

def model(bm, dl, groups, style):
    from .block_human import MATS
    mats = MATS + list(PALETTE)
    def box(mat,bone,x,y,z,w,d,h,r=3,tilt=0,pitch=0):
        part = bmesh.new()
        bmesh.ops.create_cube(part,size=1)
        rot=Euler((radians(pitch),radians(tilt),0)).to_matrix()
        for v in part.verts:
            v.co=(rot @ Vector((v.co.x*w,v.co.y*d,v.co.z*h))+Vector((x,y,z)))*.001
        if r:
            bmesh.ops.bevel(part,geom=list(part.edges),offset=min(r,w*.47,d*.47,h*.47)*.001,
                            segments=2 if r>=9 else 1,profile=.5,affect='EDGES')
        vs={v:bm.verts.new(v.co) for v in part.verts}
        for v in vs.values():
            v[dl][groups.index(bone)]=1.
        for f in part.faces:
            bm.faces.new([vs[v] for v in f.verts]).material_index=mats.index(mat)
        part.free()
    H,T='head','torso'
    box('skin',H,0,0,1710,540,540,540,31)
    if style=='max':
        box('hair',H,0,12,1943,578,571,159,21)
        box('cocoa',H,0,251,1796,558,86,293,15)
        for i in range(6):
            box('hair' if i%2 else 'chest',H,-235+i*94,257,1830+(i%3)*23,105,96,292,12,4)
        # Swept fringe and staggered crown
        for i,(x,z,w,h,a) in enumerate([(-230,1901,103,134,17),(-149,1956,132,146,21),
                (-49,1977,147,137,20),(64,1983,153,142,17),(176,1974,116,116,11),(239,1913,86,148,-9)]):
            box('chest' if i in (1,3,4) else 'hair',H,x,-262-(i%2)*17,z,w,100,h,10,a)
            box('chest' if i%2 else 'hair',H,x,-43,z+42,w,420,95,12,a,-5)
        box('copper',H,14,-339,2018,138,19,28,5,17)
        box('chest',H,-100,-329,1962,174,35,72,8,21)
    elif style=='sam':
        # Tapered sides and chunky coils
        box('hair',H,0,30,1890,561,523,191,24)
        box('hair',H,0,253,1807,544,65,253,12)
        for j in range(4):
            for i in range(5):
                high=(3*i+j*2)%5
                box('chest' if high==2 else 'hair',H,(i-2)*113,-208+j*139,1948+high*10,
                    150,172,155,36,9-high*6,5*j-10)
        for i in range(5):
            box('hair' if i%2 else 'chest',H,(i-2)*116,-266,1920+17*(i%3),135,102,118,26,i*8-14)
    else:
        # Copper bob, split fringe and clipped temple
        box('hair',H,0,13,1951,578,580,166,27)
        box('hair',H,0,253,1755,580,107,445,19)
        for i in range(5):
            box('chest' if i%2 else 'hair',H,118*(i-2),276,1757,126,89,446-22*(i%2),15,2*i-4)
        for x,z,w,r in [(-208,1930,163,-36),(-103,1971,164,-24),(20,1985,168,-14),(155,1964,146,28),(234,1914,103,22)]:
            box('chest',H,x,-266,z,w,94,139,14,r)
        box('copper',H,-65,-315,1999,175,15,22,5,-19)
        box('blue',H,234,-322,1896,82,21,27,6,26)
        box('cream',H,241,-322,1863,70,20,15,4,26)
    if style=='max':
        box('cream',T,0,0,1119,484,269,599,16)
        box('blue',T,0,105,1138,501,102,593,14)
        box('navy',T,0,0,784,495,259,126,10)
        box('gold',T,0,-141,1252,97,12,63,3)
        box('cream',T,0,-150,1252,39,9,70,2,24)
        box('blue',T,0,157,1350,425,128,177,29)
    elif style=='sam':
        box('blue',T,0,0,1136,501,296,603,16)
        box('navy',T,0,0,792,496,264,149,9)
        box('navy',T,0,0,878,504,304,63,7)
        box('sky',T,0,-151,995,332,22,145,8)
        box('blue',T,0,-167,992,274,14,121,6)
        box('navy',T,0,0,1400,364,319,83,13)
        box('cream',T,0,-154,1224,121,18,121,6,45)
        box('navy',T,0,-166,1224,78,13,78,4,45)
        box('gold',T,0,-175,1224,31,8,93,3,25)
    else:
        box('blue',T,0,0,1140,496,282,598,14)
        box('navy',T,0,0,810,494,276,172,10)
        box('denim',T,0,-140,1031,484,28,295,9)
        box('leather',T,0,-158,1061,230,21,157,7)
        box('navy',T,0,-172,1128,222,12,16,3)
        for x,z in [(0,36),(0,-36),(36,0),(-36,0)]:
            box('cream',T,x,-176,1051+z,39,10,39,7)
        box('gold',T,0,-184,1051,38,10,38,5)
    for s,L in [(1,'L'),(-1,'R')]:
        E,B='eye.'+L,'brow.'+L
        A,F='arm.'+L,'forearm.'+L
        G,S='leg.'+L,'shin.'+L
        box('skin',H,273*s,-18,1681,65,100,112,17)
        box('coral',H,304*s,-20,1683,9,54,63,3)
        if style=='max':
            box('hair',H,267*s,38,1860,56,488,183,10)
            for j in range(4):
                box(['chest','hair','chest','hair'][j],H,s*(279+j%2*8),-165+121*j,1850+40*(j%2),54,140,215,9,0,9)
        elif style=='sam':
            box('hair',H,268*s,28,1823,35,433,163,9)
            for z in (1786,1820):
                box('skin',H,286*s,-115,z,6,83,12,1,0,-16)
        else:
            for j in range(4):
                box('chest' if j==0 else 'hair',H,s*(279+8*(j%2)),-190+127*j,1755,
                    71,145,426+14*j,13,s*2,3)
            box('gold',H,272*s,-269,1563,37,22,46,6,45)
            box('ink',E,s*182,-305,1758,35,10,12,2,-s*26)
        x=s*111
        box('white',E,x,-274,1700,135,18,119,9)
        box('ink',E,x-s*10,-286,1703,81,11,109,5)
        box('sea',E,x-s*10,-293,1699,70,6,95,2)
        box('mint',E,x-s*10,-297,1666,49,4,19,1)
        box('ink',E,x-s*10,-300,1710,48,5,73,2)
        box('white',E,x-s*10-15,-305,1731,24,5,25,2)
        box('white',E,x-s*10+19,-305,1686,11,5,11,1)
        box('cocoa',E,x,-303,1756,146,12,13,3)
        box('cocoa',E,x+68*s,-296,1747,12,16,25,2)
        box('coral',E,x,-287,1641,119,8,7,2)
        box('ink',B,x,-310,1805,131,17,30,5,-s*4)
        box('ink',B,x+64*s,-309,1799,38,15,21,4,s*21)
        for u,v in [(158,1611),(183,1618),(200,1603)]:
            box('coral',H,s*u,-272,v,11,5,9,1)
        if style=='max':
            # Varsity jacket, zip tape, hood cords, welt pockets
            box('blue',T,s*158,-11,1135,188,282,600,13)
            box('sky',T,s*75,-155,1125,17,12,536,3)
            box('navy',T,s*158,-12,859,192,292,60,7)
            box('mint',T,s*158,-160,865,179,6,10,1)
            box('navy',T,s*172,-156,995,122,14,31,4,-s*36)
            box('sky',T,s*172,-165,1004,110,7,9,2,-s*36)
            box('sky',T,s*127,-152,1372,161,62,90,12,-s*23)
            box('cream',T,s*99,-189,1278,12,14,157,3,s*4)
            box('gold',T,s*94,-190,1207,18,16,34,3)
            box('cream',A,361*s,0,1286,215,242,304,17)
            box('blue',A,361*s,0,1377,220,248,120,16)
            box('gold',A,361*s,0,1284,218,247,32,4)
            box('cream',F,361*s,0,1025,211,228,268,13)
            box('navy',F,361*s,0,893,217,233,69,9)
            box('mint',F,361*s,0,900,220,237,13,3)
        elif style=='sam':
            box('cream',T,s*147,-156,1244,18,12,239,2,-s*32)
            box('navy',T,s*147,-157,1003,24,24,115,3,s*24)
            box('blue',A,361*s,0,1283,219,247,315,15)
            box('sky',A,361*s,0,1174,222,251,67,7)
            box('cream',A,361*s,0,1188,226,254,16,3)
            box('navy',F,361*s,0,1014,209,222,287,14)
            box('gold',F,361*s,0,891,216,232,37,5)
            if s==1:
                box('ink',F,361,-118,908,102,33,93,10)
                box('mint',F,361,-136,908,58,9,20,3)
        else:
            box('cream',T,s*84,-146,1382,148,30,74,9,-s*24)
            box('denim',T,s*166,-151,1297,66,30,283,6,s*9)
            box('sky',T,s*149,-170,1190,42,12,42,7)
            box('blue',A,361*s,0,1288,218,240,304,18)
            box('cream',A,361*s,0,1155,222,247,68,8)
            box('sky',F,361*s,0,1012,208,217,265,13)
            box('blue',F,361*s,0,890,216,227,61,8)
            box('cream',F,361*s,0,888,219,231,16,2)
        box('skin',F,361*s,0,791,196,203,154,17)
        box('denim',G,125*s,0,565,230,239,340,12)
        box('denim',S,125*s,0,333,226,233,356,12)
        box('leather',G,238*s,0,599,22,166,153,6)
        box('navy',G,249*s,0,655,16,174,58,5)
        box('navy',S,125*s,0,208,230,242,66,6)
        x=125*s
        box('navy',S,x,-35,27,238,340,54,10)
        box('cream',S,x,-35,53,242,348,48,9)
        box('blue',S,x,-23,111,232,304,99,13)
        box('cream',S,x,-162,100,228,85,62,12)
        box('sky',S,x,0,163,236,251,48,7)
        box('navy',S,x,-134,146,124,81,87,6,0,-21)
        for j in range(3):
            box('cream',S,x,-194+10*j,132+20*j,98,24,10,2)
        box('gold',S,x+s*116,1,117,9,127,27,2,0,23)
    if style=='max':
        box('navy',T,-184,-158,1190,90,15,95,7)
        for i in range(3):
            box('gold',T,-206+i*22,-169,1175+i*11,16,9,26+i*13,2)

    # Mouth ribbons. Corner weights preserve smiles during speech.
    for mat,y,low,high,width in [('gum',-278,-1,1,1),('cream',-280,.30,.83,.84),('pink',-282,-.87,-.27,.65)]:
        prev=None
        for j in range(-10,11):
            t=j*width/10
            pair=[]
            for k in [low,high]:
                v=bm.verts.new((.093*t,y*.001,1.56+.009*k*(1-.68*t**4)))
                w=.93*t*t
                v[dl][groups.index('mouth')]=1-w
                v[dl][groups.index('mouth_corner.'+('L' if t>0 else 'R'))]=w
                pair.append(v)
            if prev:
                bm.faces.new([prev[0],pair[0],pair[1],prev[1]]).material_index=mats.index(mat)
            prev=pair

def finish(body,rig,material,style):
    accents = {
        'sam': dict(blue='c22a26',sky='ff6240',navy='261f2c',denim='443b47',leather='655664',
                    cocoa='241a21',chest='37232a',sea='b85c14',mint='ffb636',gold='ffcd49',coral='944d35'),
        'zoe': dict(blue='ffb928',sky='ffdc62',navy='16383d',denim='266556',leather='469582',
                    chest='bc5024',copper='f9823c',sea='318653',mint='9ae68f',gold='fa653f',coral='ed8466')
    }.get(style,{})
    for name,c in PALETTE.items():
        body.data.materials.append(material(style+'_'+name,[v/255 for v in bytes.fromhex(accents.get(name,c))]))
    body.shape_key_add(name='Basis')
    jaw=body.shape_key_add(name='Articulation')
    # Increase depth with jaw scale, hiding teeth and tongue at rest.
    for v in body.data.vertices:
        x,y,z=v.co
        if 1.54<z<1.58 and abs(x)<.095 and y<-.275:
            jaw.data[v.index].co.z=1.56+(z-1.56)*1.76
            if y<-.279:
                v.co.y=-.277
                body.data.shape_keys.key_blocks[0].data[v.index].co.y=-.277
                jaw.data[v.index].co.y=y-.004
    dr=jaw.driver_add('value').driver
    var=dr.variables.new()
    var.name='jaw'
    var.type='SINGLE_PROP'
    var.targets[0].id=rig
    var.targets[0].data_path='pose.bones["mouth"].scale[2]'
    dr.expression='min(1,max(0,(jaw-1)*0.67))'

