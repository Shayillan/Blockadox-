"""Encode and label the two review reels from the saved Phase 11 frame sequences."""
import sys
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from blockadox import tools
from blockadox.audio import mix,synth

LABELS={
 'combat':[(1,'Punch   /   Block'),(44,'Kick   /   Dodge'),(78,'Combination'),(124,'Uppercut   /   Knockback'),
           (166,'Charge   /   Activate'),(200,'Aerial kick'),(240,'Ground slam   /   Fall'),
           (288,'Recovery'),(338,'Cast   /   Guard'),(372,'Victory   /   Exhaustion')],
 'transform':[(1,'Glowing eyes'),(49,'Ignition'),(119,'Levitation'),(186,'Release')]
}

def encode(d,mode):
    tl=json.loads((d/(mode+'-timeline.json')).read_text())
    audio=d/(mode+'.wav')
    if not audio.exists():
        mix.mix(tl,synth.ensure_library(ROOT/'assets/audio'),audio)
    vf=['drawbox=x=16:y=532:w=328:h=82:color=0x0c1726@0.90:t=fill',
        'drawbox=x=16:y=532:w=4:h=82:color=0x6ce7d0:t=fill']
    font="fontfile='C\\:/Windows/Fonts/arialbd.ttf'"
    heading='COMBAT' if mode=='combat' else 'TRANSFORMATION'
    vf.append(f"drawtext={font}:text='BLOCKADOX    /    {heading}':x=34:y=548:fontsize=12:fontcolor=0x72e8d3")
    names=LABELS[mode]
    for i,(a,text) in enumerate(names):
        b=names[i+1][0]-1 if i+1<len(names) else tl['frames']
        vf.append(f"drawtext={font}:text='{text}':x=34:y=573:fontsize=21:fontcolor=white:enable='between(n,{a-1},{b-1})'")
    v=d/(heading.title()+ '-Showcase.mp4')
    tools.ffmpeg(['-framerate','30','-start_number','1','-i',d/mode/'f_%04d.png','-i',audio,
                  '-vf',','.join(vf),'-c:v','libx264','-crf','17','-pix_fmt','yuv420p','-ar','48000',
                  '-c:a','aac','-movflags','+faststart',v])
    assert tools.decode_check(v)[0]
    print(tools.probe(v))

if __name__=='__main__':
    for mode in LABELS:
        encode(Path(sys.argv[1]),mode)
