"""Standalone isolated batch. Never import neural runtimes in Blender."""
import sys,json,time,wave,os
from pathlib import Path
t=time.perf_counter()
home=Path(sys.prefix).parent
device=int(os.getenv('BDX_DML','-1'))
if device>=0: sys.path.insert(0,str(home/'direct'))
import numpy as np,onnxruntime as ort,psutil
from kokoro_onnx import Kokoro
opts=ort.SessionOptions()
opts.intra_op_num_threads=int(os.getenv('BDX_THREADS','2'))
opts.inter_op_num_threads=1
opts.add_session_config_entry('session.intra_op.allow_spinning','0')
opts.enable_mem_pattern=device<0
providers=[('DmlExecutionProvider',{'device_id':device})] if device>=0 else ['CPUExecutionProvider']
sess=ort.InferenceSession(str(home/'kokoro-v1.0.onnx'),opts,providers=providers)
if device>=0: assert sess.get_providers()[0]=='DmlExecutionProvider'
k=Kokoro.from_session(sess,str(home/'voices-v1.0.bin'))
print(sess.get_providers(),time.perf_counter()-t,flush=True)
for j in json.loads(Path(sys.argv[1]).read_text()):
 a=time.perf_counter()
 x,sr=k.create(j['text'],voice=j['voice'],speed=j['speed'],lang='en-gb' if j['voice'][0]=='b' else 'en-us')
 assert len(x)>100 and np.isfinite(x).all() and abs(x).max()>.005
 with wave.open(j['out'],'wb') as f:
  f.setparams((1,2,sr,0,'NONE','NONE'))
  f.writeframes((x*(28500/abs(x).max())).astype('<i2').tobytes())
 print(round(time.perf_counter()-a,3),round(len(x)/sr,3),psutil.Process().memory_info().peak_wset//1048576,flush=True)

