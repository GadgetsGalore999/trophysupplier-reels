#!/usr/bin/env python3
"""Weekly clearance sale Reels (Paul, 26 Dec 2026): made fresh from the LIVE clearance page, so every price in the video
and the post is the price on the shop that day, and the products change each week.

Each evening's sale theme follows the weekday (Mon football, Tue glass, Wed golf, Thu cups, Fri darts & pool,
Sat school & club shields, Sun rugby, netball & tennis). Three in-stock sale items per video, rotated by week.
Words come only from the clearance page (item name, sale price, normal price) plus the sale's own wording
(10% off, no code needed, while stocks last) that the site already uses.

Writes site/reels/sale-YYYY-MM-DD.mp4 / .jpg / .json. The trophysupplier worker picks up the .json for that date.
Usage: sale.py YYYY-MM-DD [...]
"""
import os, re, sys, json, math, html as H, hashlib, datetime, subprocess, tempfile, urllib.request, io
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.join(HERE, 'site', 'reels'); os.makedirs(SITE, exist_ok=True)
BASE = os.environ.get('PAGES_URL', 'https://gadgetsgalore999.github.io/trophysupplier-reels')
SALE_URL = 'https://www.trophysupplier.co.uk/clearance-sale'
SALE_VER = 1   # bump to rebuild after a design change
W, H_, FPS, SECS = 1080, 1920, 30, 15
F = os.path.join(HERE, 'fonts', 'Inter-%s.otf')
def font(w, s): return ImageFont.truetype(F % w, s)
def ease(x): x = max(0.0, min(1.0, x)); return 1 - (1 - x) ** 3
def back(x):
    x = max(0.0, min(1.0, x)); c = 1.7; return 1 + (c + 1) * (x - 1) ** 3 + c * (x - 1) ** 2

RED1, RED2, YEL, INK, WHITE = (196, 22, 28), (110, 10, 18), (255, 210, 63), (27, 27, 27), (255, 255, 255)

# weekday (Mon=0) -> theme
THEMES = [
    ('football', '⚽', 'football trophies & medals', r'football|soccer', '#FootballTrophies #ClearanceSale #GrassrootsFootball'),
    ('glass', '✨', 'glass & crystal awards', r'glass|crystal', '#GlassAwards #CorporateAwards #ClearanceSale'),
    ('golf', '⛳', 'golf trophies & awards', r'golf', '#GolfTrophies #GolfSociety #ClearanceSale'),
    ('cups', '🏆', 'cups & presentation trophies', r'\b(cup|cups|bowl)\b', '#Trophies #PresentationCups #ClearanceSale'),
    ('darts-pool', '🎯', 'darts, pool & snooker awards', r'dart|pool|snooker', '#DartsTrophies #PoolTrophies #ClearanceSale'),
    ('school', '🏅', 'school & club mini shields', r'shield', '#SchoolAwards #ClubAwards #ClearanceSale'),
    ('rugby-netball', '🏉', 'rugby, netball & tennis trophies', r'rugby|netball|tennis', '#RugbyTrophies #NetballTrophies #ClearanceSale'),
]
UA = {'User-Agent': 'TrophySupplierReels/1.0 (+https://www.trophysupplier.co.uk)'}
def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r: return r.read()

def parse(h):
    out = []
    for li in re.findall(r'<li class="card"[^>]*>(.*?)</li>', h, re.S):
        nm = re.search(r'class="card__name" href="([^"]+)" data-k="([^"]+)"[^>]*>([^<]+)</a>', li)
        pr = re.search(r'class="card__price">£([\d.,]+) <s>£([\d.,]+)</s>', li)
        img = re.search(r'<img src="([^"]+)"', li)
        if nm and pr and img:
            out.append(dict(key=nm.group(2), name=re.sub(r'\s+', ' ', H.unescape(nm.group(3))).strip(), price=pr.group(1), was=pr.group(2), img=img.group(1)))
    return out

def short(n):  # the item name without trailing size details, for the voice and the family check
    n = re.sub(r'\s*\([^)]*\)\s*$', '', n)
    return re.sub(r'\s+\d+(\.\d+)?\s?(mm|cm|inch(es)?)$', '', n, flags=re.I).strip()

def pick(items, theme, date):
    rx = theme[3]
    pool = [x for x in items if re.search(rx, x['name'], re.I) and not re.search(r'keyring|bottle opener|lapel|badge', x['name'], re.I)]
    if theme[0] != 'football': pool = [x for x in pool if not re.search(r'\bmedal\b', x['name'], re.I)] or pool
    if theme[0] != 'cups': pool = [x for x in pool if not re.search(r'mini cup', x['name'], re.I)] or pool
    fams, seen = [], set()
    for x in sorted(pool, key=lambda x: x['key']):
        f = short(x['name']).lower()
        if f not in seen: seen.add(f); fams.append(x)
    if len(fams) < 2: return []
    wk = (datetime.date.fromisoformat(date) - datetime.date(2026, 12, 14)).days // 7
    k = min(3, len(fams)); s = (wk * k) % len(fams)
    return [fams[(s + i) % len(fams)] for i in range(k)]

def message(theme, its):
    def one(x, first): return f"{x['name']} {'now ' if first else ''}£{x['price']} (was £{x['was']})"
    parts = [one(x, i == 0) for i, x in enumerate(its)]
    lst = parts[0] if len(parts) == 1 else ', '.join(parts[:-1]) + ' and ' + parts[-1]
    return (f"{theme[1]} CLEARANCE SALE: 10% off {theme[2]}\n\n{lst}.\n\n"
            "The price is already reduced on the store, so there's no code to enter. While stocks last.\n\n"
            f"See every clearance item 👉 {SALE_URL}\n\n{theme[4]}")

# ---------- drawing ----------
def text_w(d, t, f): return d.textlength(t, font=f)
def wrap(t, f, maxw):
    d = ImageDraw.Draw(Image.new('L', (1, 1))); rows, cur = [], ''
    for w in t.split():
        nxt = (cur + ' ' + w).strip()
        if text_w(d, nxt, f) <= maxw or not cur: cur = nxt
        else: rows.append(cur); cur = w
    if cur: rows.append(cur)
    return rows

def bg():
    y = np.linspace(0, 1, H_)[:, None, None]
    a = (np.array(RED1) * (1 - y) + np.array(RED2) * y).repeat(W, 1)
    im = Image.fromarray(a.astype(np.uint8), 'RGB').convert('RGBA')
    st = Image.new('L', (W, H_), 0); d = ImageDraw.Draw(st)
    for x in range(-H_, W, 90): d.polygon([(x, H_), (x + 40, H_), (x + 40 + H_, 0), (x + H_, 0)], fill=16)
    im.alpha_composite(Image.merge('RGBA', [Image.new('L', (W, H_), 255)] * 3 + [st]))
    glow = Image.new('L', (W, H_), 0); ImageDraw.Draw(glow).ellipse((W / 2 - 600, 500, W / 2 + 600, 1500), fill=70)
    im.alpha_composite(Image.merge('RGBA', [Image.new('L', (W, H_), v) for v in (255, 120, 120)] + [glow.filter(ImageFilter.GaussianBlur(160))]))
    return im

def tag(txt, size):
    f = font('Black', size); f2 = font('Black', int(size * .42))
    d = ImageDraw.Draw(Image.new('L', (1, 1))); w1 = text_w(d, txt, f); w2 = text_w(d, 'OFF', f2)
    pw, ph = int(w1 + w2 + size * .9), int(size * 1.45)
    im = Image.new('RGBA', (pw + 30, ph + 30), (0, 0, 0, 0)); dd = ImageDraw.Draw(im)
    dd.rounded_rectangle((18, 22, pw + 18, ph + 22), int(size * .2), fill=(0, 0, 0, 70))
    dd.rounded_rectangle((12, 12, pw + 12, ph + 12), int(size * .2), fill=YEL)
    dd.text((12 + size * .35, 12 + ph / 2), txt, font=f, fill=INK, anchor='lm')
    dd.text((12 + size * .35 + w1 + size * .15, 12 + ph / 2 + size * .2), 'OFF', font=f2, fill=INK, anchor='lm')
    return im.rotate(-4, resample=Image.BICUBIC, expand=True)

def centered(im, layer, y, a=1.0, dx=0):
    paste(im, layer, ((W - layer.width) // 2 + dx, int(y)), a)
def paste(im, layer, xy, a=1.0):
    if a <= 0: return
    if a < 1:
        layer = layer.copy(); layer.putalpha(layer.split()[3].point(lambda v: int(v * a)))
    im.alpha_composite(layer, (int(xy[0]), int(xy[1])))
def txt(t, f, fill, stroke=0):
    d = ImageDraw.Draw(Image.new('L', (1, 1))); b = d.textbbox((0, 0), t, font=f, stroke_width=stroke)
    im = Image.new('RGBA', (b[2] - b[0] + 8, b[3] - b[1] + 8), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((4 - b[0], 4 - b[1]), t, font=f, fill=fill, stroke_width=stroke, stroke_fill=(0, 0, 0, 90))
    return im

def card(x, photo):
    cw, chh = 860, 1080
    c = Image.new('RGBA', (cw + 40, chh + 40), (0, 0, 0, 0)); d = ImageDraw.Draw(c)
    sh = Image.new('L', c.size, 0); ImageDraw.Draw(sh).rounded_rectangle((26, 34, cw + 14, chh + 22), 40, fill=110)
    c.putalpha(sh.filter(ImageFilter.GaussianBlur(14))); c = Image.merge('RGBA', [Image.new('L', c.size, 0)] * 3 + [c.split()[3]])
    d = ImageDraw.Draw(c); d.rounded_rectangle((20, 20, cw + 20, chh + 20), 40, fill=WHITE)
    p = photo.copy(); g = np.asarray(p.convert('L')); m = np.argwhere(g < 245)
    if len(m): (y0, x0), (y1, x1) = m.min(0), m.max(0); p = p.crop((max(0, x0 - 8), max(0, y0 - 8), x1 + 9, y1 + 9))
    sc = min(640 / p.width, 600 / p.height); p = p.resize((max(1, int(p.width * sc)), max(1, int(p.height * sc))), Image.LANCZOS)
    c.alpha_composite(p, (20 + (cw - p.width) // 2, 60 + (600 - p.height) // 2))
    y = 700
    fN = font('Bold', 48 if len(x['name']) < 34 else 42)
    for r in wrap(x['name'], fN, cw - 90)[:2]:
        d.text((20 + cw / 2, y), r, font=fN, fill=INK, anchor='mt'); y += int(fN.size * 1.22)
    fP, fW = font('Black', 120), font('SemiBold', 54)
    p1, p2 = f"£{x['price']}", f"was £{x['was']}"
    w1, w2 = text_w(d, p1, fP), text_w(d, p2, fW); x0 = 20 + (cw - w1 - w2 - 30) / 2; py = max(y + 30, 880)
    d.text((x0, py), p1, font=fP, fill=RED1, anchor='lt')
    d.text((x0 + w1 + 30, py + 56), p2, font=fW, fill=(120, 120, 120), anchor='lt')
    lw = d.textbbox((x0 + w1 + 30, py + 56), p2, font=fW); my = (lw[1] + lw[3]) / 2
    d.line((lw[0], my, lw[2], my), fill=(120, 120, 120), width=5)
    return c

def render(theme, its, photos, out, cover):
    B = bg(); T_BIG = txt('CLEARANCE', font('Black', 150), WHITE, 2); T_SALE = txt('SALE', font('Black', 190), WHITE, 2)
    TAG = tag('10%', 150); TAGs = tag('10%', 66)
    th = theme[2][0].upper() + theme[2][1:]
    TH_rows = [txt(r, font('ExtraBold', 64), YEL) for r in wrap(th, font('ExtraBold', 64), W - 160)]
    WSL = txt('While stocks last', font('SemiBold', 46), (255, 225, 225))
    BAR = txt('CLEARANCE SALE', font('Black', 58), WHITE)
    NOC = txt('10% off  ·  no code needed', font('Bold', 46), WHITE)
    URL = txt('trophysupplier.co.uk/clearance-sale', font('ExtraBold', 46), YEL)
    CARDS = [card(x, p) for x, p in zip(its, photos)]
    pill = Image.new('RGBA', (900, 120), (0, 0, 0, 0)); pd = ImageDraw.Draw(pill); pd.rounded_rectangle((0, 0, 899, 119), 30, fill=WHITE)
    pd.text((450, 60), 'trophysupplier.co.uk/clearance-sale', font=font('ExtraBold', 46), fill=RED1, anchor='mm')
    ENDL = txt('Tap the link in the comments or our bio', font('SemiBold', 44), WHITE)
    n = len(CARDS); t_in, per = 2.4, (11.2 - 2.4) / n
    fr = tempfile.mkdtemp(); N = FPS * SECS
    for i in range(N):
        t = i / FPS; im = B.copy()
        if t < t_in:   # hook: the offer is on screen from the first frame
            a = ease(t / .25); centered(im, T_BIG, 520 - 30 * (1 - a), a); centered(im, T_SALE, 690 - 30 * (1 - a), a)
            s = back(t / .45) if t < .45 else 1 + .03 * math.sin((t - .45) * 6)
            tg = TAG.resize((max(1, int(TAG.width * s)), max(1, int(TAG.height * s)))); centered(im, tg, 960 - (tg.height - TAG.height) / 2, min(1, t / .15))
            y = 1260
            for r in TH_rows: centered(im, r, y, ease((t - .35) / .3)); y += r.height + 6
            centered(im, WSL, y + 30, ease((t - .6) / .3))
            if t > t_in - .25: im.alpha_composite(Image.new('RGBA', (W, H_), RED2 + (int(255 * ease((t - t_in + .25) / .25)),)))
        elif t < 11.2:
            paste(im, BAR, (60, 110)); paste(im, TAGs, (W - TAGs.width - 40, 70))
            k = min(n - 1, int((t - t_in) / per)); u = (t - t_in - k * per)
            dx = int(W * (1 - ease(u / .35))) if u < .35 else (-int(W * ease((u - per + .3) / .3)) if u > per - .3 and k < n - 1 else 0)
            c = CARDS[k]; s = 1 + .025 * u
            cs = c.resize((int(c.width * s), int(c.height * s)), Image.LANCZOS) if u > .35 else c
            centered(im, cs, 300 - (cs.height - c.height) / 2, 1, dx)
            centered(im, NOC, 1480); centered(im, URL, 1560)
            if t > 10.95: im.alpha_composite(Image.new('RGBA', (W, H_), RED2 + (int(255 * ease((t - 10.95) / .25)),)))
        else:
            a = ease((t - 11.2) / .4); centered(im, txt('CLEARANCE SALE', font('Black', 104), WHITE, 2), 540, a)
            s = back((t - 11.4) / .45); tg = TAG.resize((max(1, int(TAG.width * s)), max(1, int(TAG.height * s))))
            if s > 0: centered(im, tg, 720 - (tg.height - TAG.height) / 2, min(1, s))
            y = 1030
            for r in TH_rows: centered(im, r, y, ease((t - 11.8) / .4)); y += r.height + 6
            centered(im, txt('While stocks last  ·  no code needed', font('SemiBold', 44), (255, 225, 225)), y + 24, ease((t - 12.0) / .4))
            centered(im, pill, y + 120, ease((t - 12.3) / .4)); centered(im, ENDL, y + 280, ease((t - 12.7) / .4))
        im = im.convert('RGB'); im.save(f'{fr}/f{i:04d}.jpg', quality=92)
        if i == int(FPS * (t_in + .8)): im.save(cover, quality=88)
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-framerate', str(FPS), '-i', f'{fr}/f%04d.jpg', '-c:v', 'libx264', '-pix_fmt', 'yuv420p',
                    '-preset', 'medium', '-crf', '21', '-maxrate', '1800k', '-bufsize', '3600k', '-g', '60', '-an', out], check=True)

def voice(theme, its, date, out):
    sys.path.insert(0, HERE); import build as B
    from kokoro_onnx import Kokoro
    import soundfile as sf
    k = Kokoro(os.path.join(B.MODEL, 'kokoro.onnx'), os.path.join(B.MODEL, 'voices-v1.0.bin'))
    v = None
    for part in B.voice_for(date).split(','):
        nm, w = part.split(':'); s = k.get_voice_style(nm) * float(w); v = s if v is None else v + s
    items = [f"{B.speakable(B.clean(short(x['name'])))}, now {B.say_price('£' + x['price'])}." for x in its]
    head = [f"Clearance sale! Ten percent off {B.speakable(theme[2])}."]
    tail = ['While stocks last, at trophy supplier dot co dot U K!']
    for speed, use in ((1.1, head + items + tail), (1.25, head + items + tail), (1.25, head + items[:2] + tail)):
        chunks = []
        for ln in use:
            a, sr = k.create(ln, voice=v, speed=speed, lang='en-gb')
            nz = np.nonzero(np.abs(a) > 0.003)[0]; a = a[nz[0]:nz[-1] + 1] if len(nz) else a
            chunks += [a, np.zeros(int(sr * .15))]
        a = np.concatenate(chunks)
        if len(a) / sr <= 13.8: break
    sf.write(out, a / (np.abs(a).max() + 1e-6) * .9, sr)
    return ' '.join(use)

def live_items(): return parse(get(SALE_URL).decode('utf-8', 'replace'))

def build(date, items=None):
    dd = datetime.date.fromisoformat(date); theme = THEMES[dd.weekday()]
    items = items if items is not None else live_items()
    its = pick(items, theme, date)
    mp = os.path.join(SITE, f'sale-{date}.json')
    if not its:
        print(date, 'sale: not enough items for', theme[0])
        for e in ('json', 'mp4', 'jpg'):
            if os.path.exists(mp[:-4] + e): os.remove(mp[:-4] + e)
        return
    msg = message(theme, its); sig = hashlib.md5(f'{msg}|{SALE_VER}'.encode()).hexdigest()
    if os.path.exists(mp) and json.load(open(mp)).get('sig') == sig and os.path.exists(mp[:-4] + 'mp4'):
        print(date, 'sale unchanged'); return
    photos = []
    for x in its:
        p = Image.open(io.BytesIO(get(x['img']))); p.load()
        p = p.convert('RGBA'); bgw = Image.new('RGBA', p.size, WHITE); bgw.alpha_composite(p); photos.append(bgw)
    tmp = tempfile.mkdtemp(); silent, vo, bed = (os.path.join(tmp, n) for n in ('v.mp4', 'vo.wav', 'bed.wav'))
    out, cover = mp[:-4] + 'mp4', mp[:-4] + 'jpg'
    render(theme, its, photos, silent, cover)
    said = voice(theme, its, date, vo)
    subprocess.run([sys.executable, os.path.join(HERE, 'music.py'), bed, str(SECS)], check=True)
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', silent, '-i', bed, '-i', vo, '-filter_complex',
        '[2:a]aresample=44100,adelay=400|400,volume=1.5,asplit=2[v1][v2];[1:a]volume=0.55[m];'
        '[m][v1]sidechaincompress=threshold=0.03:ratio=6:attack=20:release=300[md];'
        '[md][v2]amix=inputs=2:normalize=0,alimiter=limit=0.95[a]',
        '-map', '0:v', '-map', '[a]', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '128k', '-t', str(SECS), '-movflags', '+faststart', out], check=True)
    meta = {'date': date, 'theme': theme[0], 'sig': sig, 'video': f'{BASE}/reels/sale-{date}.mp4', 'image': f'{BASE}/reels/sale-{date}.jpg',
            'title': f'Clearance sale: {theme[2]}', 'message': msg, 'link': SALE_URL, 'voiceover': said,
            'items': [{k: x[k] for k in ('key', 'name', 'price', 'was')} for x in its],
            'built': datetime.datetime.utcnow().isoformat(timespec='seconds') + 'Z'}
    json.dump(meta, open(mp, 'w'), ensure_ascii=False, indent=1)
    print(date, 'sale built', theme[0], '|', ' / '.join(x['name'] for x in its), f'({os.path.getsize(out) // 1024} KB)')

if __name__ == '__main__':
    items = live_items()
    for d in sys.argv[1:]: build(d, items)
