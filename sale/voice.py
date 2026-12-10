# Voiceover for a sale Reel, timed to the video: intro, each item's price as it appears, closing line.
import json, sys, numpy as np, soundfile as sf
from kokoro_onnx import Kokoro
import os
M=os.environ.get('KOKORO_DIR',os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','model'))+'/'
k=Kokoro(M+'kokoro.onnx',M+'voices-v1.0.bin')
reel=json.load(open(sys.argv[1])); out=sys.argv[2]; voice=sys.argv[3]
v=None
for part in voice.split(','):
    n,w=part.split(':'); s=k.get_voice_style(n)*float(w); v=s if v is None else v+s
def price(x):
    p=int(x); c=round((x-p)*100)
    if p==0: return f"{c} pence"
    return f"{p} pound{'s' if p!=1 else ''}"+(f" {c}" if c else '')
segs=[(0.3,f"Clearance sale! Ten percent off {reel['say_theme']}!",2.8)]
for i,l in enumerate(reel['say']):
    segs.append((3.35+2*i,l,1.85))
NI=len(reel['say'])
segs.append((3.2+2*NI+0.25,"While stocks last! Trophy supplier dot co dot U K.",3.3))
SR=24000; track=np.zeros(int(SR*(3.2+2*NI+3.8))); said=[]
for t0,text,maxlen in segs:
    for sp in (1.0,1.05,1.1,1.15,1.2):
        a,sr=k.create(text,voice=v,speed=sp,lang='en-gb')
        nz=np.nonzero(np.abs(a)>0.003)[0]; a=a[nz[0]:nz[-1]+1]
        if len(a)/sr<=maxlen: break
    i=int(t0*sr); track[i:i+len(a)]+=a[:len(track)-i]; said.append((t0,text,round(len(a)/sr,2),sp))
track=track/(np.abs(track).max()+1e-6)*0.9
sf.write(out,track,SR); print(json.dumps(said))
