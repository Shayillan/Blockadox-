from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from blockadox.tools import ffmpeg
d=Path(sys.argv[1])
labels=[('fire','Flame control'),('fireball','Fireball'),('lightning','Lightning arc'),('strike','Sky strike'),('ice','Ice spikes'),
        ('freeze','Freeze'),('teleport','Teleport'),('speed','Super speed'),('strength','Super strength'),('telekinesis','Telekinesis'),('blast','Energy blast'),
        ('shield','Shield'),('shadow','Shadow'),('eyes','Glowing eyes'),('transform','Transformation'),('flight','Flight'),('levitate','Levitation')]
font="fontfile='C\\:/Windows/Fonts/arialbd.ttf'"
def txt(s,x,y,size,col='f1f7ff'):
    return f"drawtext={font}:text='{s}':x={x}:y={y}:fontsize={size}:fontcolor=0x{col}"
args=['-f','lavfi','-i','color=c=0x112038:s=360x626:d=0.1']
graph=['[0:v]format=rgb24,'+','.join([txt('BLOCKADOX',24,38,31,'78eddb'),txt('PHASE',24,153,48),txt('11',16,201,166,'ffb556'),txt('POWER INDEX',24,414,36),txt('17 ABILITIES',24,552,22,'78eddb')])+'[v0]']
for i,(name,label) in enumerate(labels,1):
    args+=['-i',d/'powers'/(name+'.png')]
    graph.append(f'[{i}:v]scale=316:560,pad=360:626:22:0:0x16263b,format=rgb24,'+txt(f'{i:02}',16,582,23,'78eddb')+','+txt(label,65,580,25)+'[v'+str(i)+']')
layout='|'.join(f'{(i%6)*370}_{(i//6)*636}' for i in range(18))
graph.append(''.join(f'[v{i}]' for i in range(18))+'xstack=inputs=18:layout='+layout+':fill=0x091423,pad=iw+40:ih+40:20:20:0x091423')
ffmpeg(args+['-filter_complex',';'.join(graph),'-frames:v','1',d/'Abilities.png'])
ffmpeg(['-i',d/'Abilities.png','-vf','scale=940:-1','-frames:v','1',d/'grid.png'])
