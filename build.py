#!/usr/bin/env python3
"""Nightly: build the 12:30 Reel for today and tomorrow (UK time) from trophysupplier.co.uk/daily-post.json.
Every word on screen and in the voiceover comes from that post's own data.
Output: site/reels/<date>.mp4 and site/reels/<date>.json
"""
import json, os, re, subprocess, sys, hashlib, urllib.request, datetime, tempfile
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.join(HERE, 'site', 'reels'); os.makedirs(SITE, exist_ok=True)
BASE = os.environ.get('PAGES_URL', 'https://gadgetsgalore999.github.io/trophysupplier-reels')
MODEL = os.environ.get('KOKORO_DIR', os.path.join(HERE, 'model'))
VOICE = 'bf_emma:0.5,af_heart:0.5'   # the original voice
# Dec 2026: voices take turns by date (British voices, plus the original mix). Same date = same voice every time.
LOOK_VER = 3   # bump to rebuild the week's Reels after a design change (Dec 2026: handle gaps, rotating looks and voices)
VOICES = ['bf_emma:0.5,af_heart:0.5', 'bm_george:1', 'bf_isabella:1', 'bm_lewis:1', 'bf_alice:0.5,bf_emma:0.5', 'bm_daniel:1']
def voice_for(date):
    try: n = (datetime.date.fromisoformat(str(date)[:10]) - datetime.date(2026, 1, 5)).days
    except ValueError: return VOICE
    return VOICES[n % len(VOICES)]
UA = {'User-Agent': 'TrophySupplierReels/1.0 (+https://www.trophysupplier.co.uk)'}

def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r: return r.read()

def clean(t): return re.sub(r'\s+', ' ', re.sub(r'[^\x20-\x7E£€’‘“”–—]', '', t)).strip()

def say_price(p):
    m = re.search(r'£(\d+)(?:\.(\d\d))?', p)
    if not m: return ''
    pounds, pence = int(m.group(1)), int(m.group(2) or 0)
    s = f"{pounds} pound{'s' if pounds != 1 else ''}" + (f" {pence}" if pence else '')
    return ('From ' if p.lower().startswith('from') else '') + s

def speakable(t):
    t = re.sub(r'(\d+)\s?mm\b', r'\1 millimetre', t); t = re.sub(r'(\d+)\s?cm\b', r'\1 centimetre', t)
    return t.replace('&', 'and')

def voiceover(post, out):
    import numpy as np, soundfile as sf
    from kokoro_onnx import Kokoro
    k = Kokoro(os.path.join(MODEL, 'kokoro.onnx'), os.path.join(MODEL, 'voices-v1.0.bin'))
    v = None
    for part in voice_for(post.get('date', '')).split(','):
        n, w = part.split(':'); s = k.get_voice_style(n) * float(w); v = s if v is None else v + s
    lines = [l for l in post['summary'].split('\n') if l.strip()]
    head = clean(lines[0]).rstrip('.!?')
    m = re.search(r'from £[\d.,]+', post['summary']) or re.search(r'£[\d.,]+', post['summary'])
    script = [head + '!', speakable(clean(post['title'])) + '.']
    if m: script.append(say_price(m.group(0)) + '!')
    script.append('Order yours today, at trophy supplier dot co dot U K!')
    for speed, use in ((1.15, script), (1.3, script), (1.2, [script[0]] + script[2:])):
        chunks = []
        for ln in use:
            a, sr = k.create(ln, voice=v, speed=speed, lang='en-gb')
            nz = np.nonzero(np.abs(a) > 0.003)[0]
            a = a[nz[0]:nz[-1] + 1] if len(nz) else a
            chunks += [a, np.zeros(int(sr * 0.12))]
        a = np.concatenate(chunks)
        if len(a) / sr <= 10.6: break
    a = a / (np.abs(a).max() + 1e-6) * 0.9
    sf.write(out, a, sr)
    return ' '.join(use)

def build(date, slot):
    post = json.loads(get(f'https://www.trophysupplier.co.uk/daily-post.json?date={date}&slot={slot}&fresh=1'))
    if post.get('kind') == 'skip' or not post.get('photo'):
        print(date, 'skip'); return
    # utm_* tracking added to the post's links is left out, so tagging links never forces a new video (the worker does the same).
    sig = hashlib.md5((re.sub(r'[?&]utm_source=[a-z]+&utm_medium=social&utm_campaign=post-[0-9]+-[a-z]+', '', post['message']) + '|' + post['photo'] + '|reel1').encode()).hexdigest()
    meta_path = os.path.join(SITE, f'{date}.json')
    if os.path.exists(meta_path) and json.load(open(meta_path)).get('sig') == sig and json.load(open(meta_path)).get('look') == LOOK_VER and os.path.exists(os.path.join(SITE, f'{date}.mp4')):
        print(date, 'unchanged'); return
    tmp = tempfile.mkdtemp()
    ext = os.path.splitext(post['photo'].split('?')[0])[1] or '.jpg'
    photo = os.path.join(tmp, 'photo' + ext); open(photo, 'wb').write(get(post['photo']))
    # Test two openings on alternate days: 'hook' (headline, price and title straight away) or 'classic'.
    variant = 'hook' if datetime.date.fromisoformat(date).toordinal() % 2 == 0 else 'classic'
    json.dump(dict(post, _variant=variant), open(os.path.join(tmp, 'post.json'), 'w'))
    silent = os.path.join(tmp, 'v.mp4'); vo = os.path.join(tmp, 'vo.wav'); bed = os.path.join(tmp, 'bed.wav')
    subprocess.run([sys.executable, os.path.join(HERE, 'render.py'), os.path.join(tmp, 'post.json'), photo, silent], check=True)
    said = voiceover(post, vo)
    subprocess.run([sys.executable, os.path.join(HERE, 'music.py'), bed, '12'], check=True)
    out = os.path.join(SITE, f'{date}.mp4')
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', silent, '-i', bed, '-i', vo, '-filter_complex',
        '[2:a]aresample=44100,adelay=600|600,volume=1.5,asplit=2[v1][v2];[1:a]volume=0.55[m];'
        '[m][v1]sidechaincompress=threshold=0.03:ratio=6:attack=20:release=300[md];'
        '[md][v2]amix=inputs=2:normalize=0,alimiter=limit=0.95[a]',
        '-map', '0:v', '-map', '[a]', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '160k', '-t', '12', '-movflags', '+faststart', out], check=True)
    meta = {'date': date, 'slot': slot, 'sig': sig, 'look': LOOK_VER, 'variant': variant, 'video': f'{BASE}/reels/{date}.mp4',
            'message': post['message'], 'link': post.get('link', ''), 'title': post.get('title', ''),
            'voiceover': said, 'built': datetime.datetime.utcnow().isoformat(timespec='seconds') + 'Z'}
    json.dump(meta, open(meta_path, 'w'), ensure_ascii=False, indent=1)
    print(date, 'built', post['title'])

if __name__ == '__main__':
    today = datetime.datetime.now(ZoneInfo('Europe/London')).date()
    dates = sys.argv[1:] or [str(today + datetime.timedelta(days=x)) for x in range(7)]   # a week ahead, so Paul can preview them
    for d in dates:
        dd = datetime.date.fromisoformat(d)
        build(d, 'spot' if dd.weekday() < 5 else 'tag')
    # Evening clearance sale Reels, made fresh from the live sale page (Paul, 26 Dec 2026). A failure never stops the daily Reels.
    try:
        import sale
        items = sale.live_items()
        for d in dates:
            try: sale.build(d, items)
            except Exception as e: print(d, 'sale video failed:', e)
    except Exception as e: print('sale videos skipped:', e)
    # keep only the last few days
    keep = {str(today + datetime.timedelta(days=x)) for x in range(-3, 8)}
    for f in os.listdir(SITE):
        if re.sub(r'^sale-', '', f)[:10] not in keep: os.remove(os.path.join(SITE, f))
