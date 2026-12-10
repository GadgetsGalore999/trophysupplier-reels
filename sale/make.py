#!/usr/bin/env python3
"""Clearance sale Reel (1080x1920, voiced). Used by Paul's daily clearance task.
Usage: python3 sale/make.py spec.json outdir
spec: {"id": "sale-new-20261211", "theme": "New clearance lines", "say_theme": "new clearance lines",
       "items": [{"code": "RF114E", "name": "Gravity Football Trophy", "sale": 17.98, "was": 19.98,
                  "img": "https://www.trophysupplier.co.uk/og/tft/<hash>.jpg"}]}   (1 to 4 items)
Writes outdir/<id>.mp4 and outdir/<id>.jpg (cover). Every word on screen and in the voice comes from the spec.
Needs: pip install --break-system-packages kokoro-onnx soundfile scipy pillow numpy; ffmpeg;
model files in ../model (kokoro.onnx = kokoro-v1.0.int8.onnx, voices-v1.0.bin) from
https://github.com/thewh1teagle/kokoro-onnx/releases/tag/model-files-v1.0"""
import json, os, subprocess, sys, tempfile, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__))
spec = json.load(open(sys.argv[1])); outdir = sys.argv[2]; os.makedirs(outdir, exist_ok=True)
items = spec['items'][:4]
assert items, 'no items'
tmp = tempfile.mkdtemp()
for it in items:
    req = urllib.request.Request(it['img'], headers={'User-Agent': 'Mozilla/5.0 R4US-sale-reel'})
    open(os.path.join(tmp, it['code'] + '.jpg'), 'wb').write(urllib.request.urlopen(req, timeout=60).read())
def say_price(x):
    p = int(x); c = round((x - p) * 100)
    if p == 0: return f"{c} pence"
    return f"{p} pound{'s' if p != 1 else ''}" + (f" {c}" if c else '')
reel = {'id': spec['id'], 'theme': spec['theme'], 'say_theme': spec.get('say_theme', spec['theme']).replace('&', 'and'),
        'imgdir': tmp, 'items': [[i['code'], i['name'], float(i['sale']), float(i['was'])] for i in items],
        'say': [("Now " if n == 0 else "") + say_price(float(i['sale'])) + "!" for n, i in enumerate(items)]}
rj = os.path.join(tmp, 'reel.json'); json.dump(reel, open(rj, 'w'))
silent = os.path.join(tmp, 'silent.mp4'); vo = os.path.join(tmp, 'vo.wav'); out = os.path.join(outdir, spec['id'] + '.mp4')
subprocess.run([sys.executable, os.path.join(HERE, 'render.py'), rj, silent], check=True)
said = subprocess.run([sys.executable, os.path.join(HERE, 'voice.py'), rj, vo, spec.get('voice', 'bf_emma:0.5,af_heart:0.5')], check=True, capture_output=True, text=True).stdout
secs = 3.2 + 2 * len(items) + 3.8
subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', silent, '-i', vo, '-filter_complex',
    '[1:a]aresample=44100,volume=1.6,asplit=2[v1][v2];[0:a]volume=0.5[m];[m][v1]sidechaincompress=threshold=0.03:ratio=6:attack=20:release=300[md];[md][v2]amix=inputs=2:normalize=0,alimiter=limit=0.95[a]',
    '-map', '0:v', '-map', '[a]', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '160k', '-t', str(secs), '-movflags', '+faststart', out], check=True)
os.replace(silent.replace('.mp4', '.jpg'), os.path.join(outdir, spec['id'] + '.jpg'))
print(json.dumps({'video': out, 'cover': os.path.join(outdir, spec['id'] + '.jpg'), 'seconds': secs, 'voice': json.loads(said)}))
