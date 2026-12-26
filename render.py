#!/usr/bin/env python3
"""Themed 12s 1080x1920 Reel. Words come ONLY from the post data (headline, title, price, site).
Usage: reel2.py post.json photo out.mp4 [theme]
"""
import json, sys, re, subprocess, tempfile, math, random, datetime
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops
from scipy import ndimage

W, H, FPS, SECS = 1080, 1920, 30, 12
GOLD = (245, 184, 0); GOLD2 = (255, 222, 120); WHITE = (255, 255, 255); NAVY = (12, 20, 38)
import os
F = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fonts', 'Inter-%s.otf')
def font(w, s): return ImageFont.truetype(F % w, s)
def ease(x): x = max(0.0, min(1.0, x)); return 1 - (1 - x) ** 3
def back(x):  # overshoot pop
    x = max(0.0, min(1.0, x)); c = 1.7; return 1 + (c + 1) * (x - 1) ** 3 + c * (x - 1) ** 2

post = json.load(open(sys.argv[1])); out = sys.argv[3]
def clean(t): return re.sub(r'\s+', ' ', re.sub(r'[^\x20-\x7E£€’‘“”–—]', '', t)).strip()
lines = [l for l in post['summary'].split('\n') if l.strip()]
headline = clean(lines[0]); title = clean(post['title'])
m = re.search(r'from £[\d.,]+', post['summary']) or re.search(r'£[\d.,]+', post['summary'])
price = m.group(0) if m else ''
site = 'trophysupplier.co.uk'
VARIANT = post.get('_variant', 'classic')   # 'hook' = headline, price and title from the very start (tested against 'classic' on alternate days)
HK = VARIANT == 'hook'

# Dec 2026: looks take turns so the feed doesn't look the same every day. Christmas posts always get the Christmas look;
# otherwise each kind of post has a few looks that suit it and the post's date picks one (same date = same look, every time).
LOOKS = {'football': ['football', 'gold', 'royal'], 'corporate': ['corporate', 'silver', 'royal'],
         'pewter': ['silver', 'teal', 'gold'], 'other': ['gold', 'royal', 'teal', 'silver']}
def pick_theme(p):
    t = (p.get('summary', '') + ' ' + p.get('title', '') + ' ' + p.get('link', '')).lower()
    if re.search(r'christmas|xmas|festive|santa', t): return 'christmas'
    if re.search(r'football|soccer|player of (the )?match|goalkeeper|golden boot', t): kind = 'football'
    elif re.search(r'pewter|tankard|hip flask|quaich', t): kind = 'pewter'
    elif re.search(r'glass|crystal|corporate|employee|staff|optical|paperweight', t): kind = 'corporate'
    else: kind = 'other'
    try: n = (datetime.date.fromisoformat(str(p.get('date', ''))[:10]) - datetime.date(2026, 1, 5)).days
    except ValueError: n = 0
    return LOOKS[kind][n % len(LOOKS[kind])]
theme = sys.argv[4] if len(sys.argv) > 4 else pick_theme(post)
rng = random.Random(7)

# ---------- cut the trophy out of its white studio background ----------
src = Image.open(sys.argv[2]).convert('RGB')
a = np.asarray(src).astype(np.int16)
white = (a.min(axis=2) > 232) & ((a.max(axis=2) - a.min(axis=2)) < 18)
lab, _ = ndimage.label(white)
edge = set(np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))) - {0}
bgmask = np.isin(lab, list(edge))
# Dec 2026: white gaps closed in by the item (inside a tankard or cup handle, between darts) are background too.
# Only large, almost pure-white patches count, so shiny highlights on metal and glass are kept.
for i in range(1, lab.max() + 1):
    if i in edge: continue
    m_ = lab == i
    if m_.sum() >= lab.size * 0.003 and (a[m_].min(axis=1) >= 248).mean() >= 0.9: bgmask |= m_
alpha = Image.fromarray(((~bgmask) * 255).astype(np.uint8)).filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(1.6))
if bgmask.mean() < 0.08:  # not a white studio shot: use a white rounded card instead of a cut-out
    c = src.copy(); c.thumbnail((900, 900)); pad = 40
    card = Image.new('RGBA', (c.width + pad * 2, c.height + pad * 2), (0, 0, 0, 0))
    mk = Image.new('L', card.size, 0); ImageDraw.Draw(mk).rounded_rectangle((0, 0, card.width, card.height), 40, fill=255)
    base = Image.new('RGB', card.size, (255, 255, 255)); base.paste(c, (pad, pad)); card.paste(base, (0, 0), mk)
    src = card.convert('RGB'); alpha = mk
troph = src.convert('RGBA'); troph.putalpha(alpha)
troph = troph.crop(troph.getbbox())

# ---------- themed backgrounds (static base, drawn once) ----------
def radial(size, cx, cy, r, color, strength):
    layer = Image.new('RGBA', size, (0, 0, 0, 0)); m_ = Image.new('L', size, 0)
    ImageDraw.Draw(m_).ellipse((cx - r, cy - r, cx + r, cy + r), fill=int(255 * strength))
    m_ = m_.filter(ImageFilter.GaussianBlur(r * 0.45))
    layer.paste(Image.new('RGBA', size, color + (255,)), (0, 0), m_); return layer

def vgrad(size, top, bot):
    g = np.linspace(0, 1, size[1])[:, None, None]
    arr = (np.array(top)[None, None, :] * (1 - g) + np.array(bot)[None, None, :] * g)
    return Image.fromarray(np.repeat(arr, size[0], axis=1).astype(np.uint8), 'RGB').convert('RGBA')

BW, BH = int(W * 1.2), int(H * 1.2)   # oversize for camera push-in
def bokeh(img, n, ymin, ymax, cols, rmin, rmax, blur):
    layer = Image.new('RGBA', img.size, (0, 0, 0, 0)); d = ImageDraw.Draw(layer)
    for _ in range(n):
        x = rng.randint(0, img.size[0]); y = rng.randint(ymin, ymax); r = rng.randint(rmin, rmax)
        c = rng.choice(cols); d.ellipse((x - r, y - r, x + r, y + r), fill=c + (rng.randint(60, 170),))
    img.alpha_composite(layer.filter(ImageFilter.GaussianBlur(blur)))

def make_bg(th):
    if th == 'football':
        bg = vgrad((BW, BH), (6, 10, 22), (10, 14, 20))
        bokeh(bg, 900, int(BH * .30), int(BH * .62), [(255, 214, 150), (255, 255, 255), (255, 170, 90), (120, 150, 255)], 3, 9, 4)  # crowd
        # pitch
        pitch = vgrad((BW, int(BH * .42)), (22, 70, 30), (8, 40, 14)); pd = ImageDraw.Draw(pitch)
        for k in range(0, 12, 2):  # mowing stripes in perspective
            y0 = int(pitch.height * (k / 12) ** 1.6); y1 = int(pitch.height * ((k + 1) / 12) ** 1.6)
            pd.rectangle((0, y0, BW, y1), fill=(30, 88, 38, 255))
        bg.alpha_composite(pitch.filter(ImageFilter.GaussianBlur(3)), (0, int(BH * .58)))
        for (fx, fy) in [(int(BW * .16), int(BH * .27)), (int(BW * .84), int(BH * .25))]:   # floodlights
            bg.alpha_composite(radial((BW, BH), fx, fy, 520, (255, 236, 190), .55))
            bg.alpha_composite(radial((BW, BH), fx, fy, 160, (255, 255, 240), 1.0))
            d = ImageDraw.Draw(bg)
            for r_ in range(3):
                for c_ in range(4):
                    x = fx - 60 + c_ * 40; y = fy - 30 + r_ * 30
                    d.rounded_rectangle((x - 13, y - 10, x + 13, y + 10), 4, fill=(255, 255, 250, 255))
        rays = Image.new('RGBA', (BW, BH), (0, 0, 0, 0)); rd = ImageDraw.Draw(rays)
        for (fx, fy) in [(int(BW * .16), int(BH * .27)), (int(BW * .84), int(BH * .25))]:
            for k in range(7):
                ang = math.radians(60 + k * 10 if fx < BW / 2 else 120 - k * 10 - 0)
                ex, ey = fx + math.cos(ang) * 1800 * (1 if fx < BW / 2 else 1), fy + math.sin(ang) * 1800
                rd.polygon([(fx, fy), (ex - 60, ey), (ex + 60, ey)], fill=(255, 240, 200, 18))
        bg.alpha_composite(rays.filter(ImageFilter.GaussianBlur(18)))
        haze = radial((BW, BH), BW // 2, int(BH * .52), 700, (255, 200, 120), .25); bg.alpha_composite(haze)
        return bg
    if th == 'christmas':
        bg = vgrad((BW, BH), (70, 8, 16), (24, 4, 10))
        bokeh(bg, 260, 0, BH, [(255, 200, 90), (255, 90, 80), (255, 240, 200)], 10, 40, 10)
        bg.alpha_composite(radial((BW, BH), BW // 2, int(BH * .45), 750, (255, 170, 80), .35))
        return bg
    if th == 'corporate':
        bg = vgrad((BW, BH), (8, 14, 30), (2, 4, 10))
        beams = Image.new('RGBA', (BW, BH), (0, 0, 0, 0)); bd = ImageDraw.Draw(beams)
        for k in range(5):
            x = int(BW * (.1 + k * .2)); bd.polygon([(x - 40, 0), (x + 40, 0), (x + 260, BH), (x - 120, BH)], fill=(140, 180, 255, 26))
        bg.alpha_composite(beams.filter(ImageFilter.GaussianBlur(30)))
        bokeh(bg, 160, 0, BH, [(140, 180, 255), (255, 220, 150)], 6, 22, 8)
        bg.alpha_composite(radial((BW, BH), BW // 2, int(BH * .46), 650, (120, 160, 255), .3))
        return bg
    if th == 'silver':   # cool slate with silver lights (pewter, glass)
        bg = vgrad((BW, BH), (34, 42, 52), (8, 12, 18))
        bokeh(bg, 260, 0, BH, [(220, 228, 236), (170, 190, 210), (255, 255, 255)], 6, 30, 9)
        bg.alpha_composite(radial((BW, BH), BW // 2, int(BH * .46), 700, (200, 215, 230), .32))
        return bg
    if th == 'teal':     # deep green-teal with warm gold lights
        bg = vgrad((BW, BH), (8, 48, 44), (2, 14, 14))
        bokeh(bg, 260, 0, BH, [(255, 214, 120), (120, 220, 200), (255, 245, 220)], 6, 30, 9)
        bg.alpha_composite(radial((BW, BH), BW // 2, int(BH * .46), 700, (90, 200, 170), .3))
        return bg
    if th == 'royal':    # royal blue and purple with gold lights
        bg = vgrad((BW, BH), (30, 22, 78), (6, 6, 24))
        bokeh(bg, 260, 0, BH, [(255, 205, 100), (150, 130, 255), (255, 240, 210)], 6, 30, 9)
        bg.alpha_composite(radial((BW, BH), BW // 2, int(BH * .46), 700, (140, 110, 255), .32))
        return bg
    bg = vgrad((BW, BH), (20, 14, 6), (6, 4, 2))
    bokeh(bg, 300, 0, BH, [(255, 200, 90), (255, 230, 160)], 6, 30, 9)
    bg.alpha_composite(radial((BW, BH), BW // 2, int(BH * .46), 700, (255, 190, 80), .35))
    return bg

BG = make_bg(theme)

# ---------- particles ----------
class P: pass
parts = []
kinds = {'football': ('confetti', 'spark'), 'christmas': ('snow', 'spark'), 'corporate': ('dust',), 'gold': ('spark', 'confetti'), 'silver': ('dust', 'spark'), 'teal': ('spark',), 'royal': ('spark', 'confetti')}.get(theme, ('spark',))
for _ in range(170):
    p = P(); p.k = rng.choice(kinds); p.x = rng.uniform(0, W); p.y = rng.uniform(-H, H)
    p.v = rng.uniform(80, 220) if p.k in ('confetti', 'snow') else rng.uniform(-160, -50)
    if p.k == 'dust': p.v = rng.uniform(-40, -10)
    p.sw = rng.uniform(0, 6.28); p.s = rng.uniform(4, 11); p.rot = rng.uniform(0, 6.28)
    p.c = rng.choice([GOLD, GOLD2, WHITE, (230, 60, 60)] if theme == 'gold' and p.k == 'confetti' else [GOLD, GOLD2, WHITE])
    parts.append(p)

def draw_particles(im, t):
    layer = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(layer)
    glow = Image.new('RGBA', (W, H), (0, 0, 0, 0)); gd = ImageDraw.Draw(glow)
    for p in parts:
        y = (p.y + p.v * t) % (H + 200) - 100; x = p.x + 30 * math.sin(p.sw + t * 1.5)
        if p.k == 'confetti':
            r = p.rot + t * 3; w_, h_ = p.s * 1.4, p.s * .6 * abs(math.cos(r))
            d.polygon([(x - w_ * math.cos(r), y - w_ * math.sin(r)), (x + h_, y - h_), (x + w_ * math.cos(r), y + w_ * math.sin(r)), (x - h_, y + h_)], fill=p.c + (220,))
        elif p.k == 'snow':
            d.ellipse((x - p.s * .5, y - p.s * .5, x + p.s * .5, y + p.s * .5), fill=(255, 255, 255, 200))
        else:
            tw = .5 + .5 * math.sin(p.sw * 3 + t * 6); r = p.s * .35
            d.ellipse((x - r, y - r, x + r, y + r), fill=GOLD2 + (int(255 * tw),))
            gd.ellipse((x - r * 4, y - r * 4, x + r * 4, y + r * 4), fill=GOLD + (int(120 * tw),))
    im.alpha_composite(glow.filter(ImageFilter.GaussianBlur(6))); im.alpha_composite(layer)

# ---------- text helpers ----------
def text_layer(text, f, fill, stroke=0, sc=(0, 0, 0)):
    tmp = ImageDraw.Draw(Image.new('RGBA', (1, 1)))
    l, t_, r, b = tmp.textbbox((0, 0), text, font=f, stroke_width=stroke)
    img = Image.new('RGBA', (r - l + 20, b - t_ + 20), (0, 0, 0, 0))
    ImageDraw.Draw(img).text((10 - l, 10 - t_), text, font=f, fill=fill, stroke_width=stroke, stroke_fill=sc)
    return img

def gold_text(text, f):
    m_ = text_layer(text, f, WHITE).split()[3]
    g = vgrad(m_.size, (255, 236, 160), (214, 150, 20)); g.putalpha(m_)
    sh = Image.new('RGBA', m_.size, (0, 0, 0, 0)); sh.putalpha(m_.filter(ImageFilter.GaussianBlur(6)).point(lambda v: int(v * .8)))
    out_ = Image.new('RGBA', (m_.width + 8, m_.height + 8), (0, 0, 0, 0)); out_.alpha_composite(sh, (6, 6)); out_.alpha_composite(g, (0, 0))
    return out_

def wrap(text, f, maxw):
    d = ImageDraw.Draw(Image.new('RGBA', (1, 1))); rows, cur = [], ''
    for w_ in text.split():
        t_ = (cur + ' ' + w_).strip()
        if d.textlength(t_, font=f) <= maxw: cur = t_
        else: rows.append(cur); cur = w_
    if cur: rows.append(cur)
    return rows

def paste_a(im, layer, xy, a):
    if a <= 0: return
    if a < 1: layer = layer.copy(); layer.putalpha(layer.split()[3].point(lambda v: int(v * a)))
    im.alpha_composite(layer, (int(xy[0]), int(xy[1])))

fHead = font('Black', 96); fTitle = font('Bold', 46); fLogo = font('Black', 58)
fHead = font('Black', 88 if len(headline) < 22 else 70)
head_rows = [gold_text(r, fHead) for r in wrap(headline.upper(), fHead, W - 110)]
title_rows = [text_layer(r, fTitle, WHITE) for r in wrap(title, fTitle, W - 200)]
logo = Image.new('RGBA', (700, 90), (0, 0, 0, 0)); ld = ImageDraw.Draw(logo)
tw1 = ld.textlength('Trophy', font=fLogo); tw2 = ld.textlength('Supplier', font=fLogo)
x0 = (700 - tw1 - tw2) / 2; ld.text((x0, 10), 'Trophy', font=fLogo, fill=WHITE); ld.text((x0 + tw1, 10), 'Supplier', font=fLogo, fill=GOLD)

def badge(txt):
    S = 300; b = Image.new('RGBA', (S + 40, S + 40), (0, 0, 0, 0)); d = ImageDraw.Draw(b)
    d.ellipse((20, 20, S + 20, S + 20), fill=(20, 16, 8, 235), outline=GOLD, width=10)
    d.ellipse((38, 38, S + 2, S + 2), outline=GOLD2 + (160,), width=2)
    parts_ = txt.split(' ', 1) if txt.startswith('from') else ['', txt]
    if parts_[0]: d.text(((S + 40) / 2, S * .36), parts_[0].upper(), font=font('Black', 44), fill=GOLD2, anchor='mm')
    g = gold_text(parts_[1], font('Black', 84 if len(parts_[1]) < 7 else 72))
    b.alpha_composite(g, (int((S + 40 - g.width) / 2), int(S * .5)))
    return b
BADGE = badge(price) if price else None

def cta_bar():
    bw, bh = 960, 120; b = vgrad((bw, bh), (255, 226, 130), (200, 140, 20))
    m_ = Image.new('L', (bw, bh), 0); ImageDraw.Draw(m_).rounded_rectangle((0, 0, bw, bh), 24, fill=255); b.putalpha(m_)
    ImageDraw.Draw(b).text((bw / 2, bh / 2), 'ORDER YOURS TODAY  –  ' + site, font=font('Black', 40), fill=(24, 18, 6), anchor='mm')
    return b
CTA = cta_bar()
ENDL = text_layer('Tap the link in the comments or our bio', font('SemiBold', 38), WHITE)

# trophy sizing + reflection + glow
TH = 980
tr = troph.resize((int(troph.width * TH / troph.height), TH), Image.LANCZOS)
refl = tr.transpose(Image.FLIP_TOP_BOTTOM)
ra = np.asarray(refl.split()[3]).astype(np.float32) * np.linspace(.35, 0, refl.height)[:, None]
refl.putalpha(Image.fromarray(ra.astype(np.uint8)))
tglow = Image.new('RGBA', (tr.width + 300, tr.height + 300), (0, 0, 0, 0))
tglow.paste(Image.new('RGBA', tglow.size, (255, 200, 90, 255)), (0, 0), Image.new('L', tglow.size, 0))
gm = Image.new('L', tglow.size, 0); gm.paste(tr.split()[3], (150, 150)); gm = gm.filter(ImageFilter.GaussianBlur(60)).point(lambda v: int(v * .9))
tglow = Image.new('RGBA', tglow.size, (255, 205, 110, 255)); tglow.putalpha(gm)

def sweep(img, pos):  # diagonal light sweep clipped to trophy
    band = Image.new('L', img.size, 0); d = ImageDraw.Draw(band)
    x = -img.width + pos * img.width * 3
    d.polygon([(x, img.height), (x + 120, img.height), (x + 120 + img.height * .5, 0), (x + img.height * .5, 0)], fill=150)
    band = band.filter(ImageFilter.GaussianBlur(25)); band = ImageChops.multiply(band, img.split()[3])
    hl = Image.new('RGBA', img.size, (255, 255, 240, 0)); hl.putalpha(band); o = img.copy(); o.alpha_composite(hl); return o

frames = tempfile.mkdtemp(); N = FPS * SECS
for i in range(N):
    t = i / FPS
    # camera: shot 1 (0-6.5s) wide push-in; shot 2 (6.5-9.5s) close-up pan; end card 9.5-12
    if t < 9.5:
        z = 1.0 + 0.06 * (t / 9.5)
        bw_, bh_ = int(W * z * 1.0), int(H * z * 1.0)
        bgc = BG.crop(((BW - bw_) // 2, (BH - bh_) // 2 + int(20 * t), (BW + bw_) // 2, (BH + bh_) // 2 + int(20 * t))).resize((W, H))
    else:
        bgc = BG.crop(((BW - W) // 2, (BH - H) // 2, (BW + W) // 2, (BH + H) // 2))
    im = bgc.copy(); im.alpha_composite(Image.new('RGBA', (W, H), (0, 0, 0, 70)))
    if t < 6.5:
        ta = ease(t / .4) if HK else ease((t - .3) / .9); s = .82 + .14 * ease(t / 6.5) + .04 * (1 - ta)
        trs = tr.resize((int(tr.width * s), int(tr.height * s)), Image.LANCZOS)
        if 2.2 < t < 3.6: trs = sweep(trs, (t - 2.2) / 1.4)
        cx = W // 2; ty = 560 + int(60 * (1 - ta))
        g2 = tglow.resize((int(tglow.width * s), int(tglow.height * s)))
        paste_a(im, g2, (cx - g2.width // 2, ty - int(150 * s)), ta * (.75 + .25 * math.sin(t * 2.5)))
        rs = refl.resize(trs.size); paste_a(im, rs, (cx - trs.width // 2, ty + trs.height - 4), ta)
        paste_a(im, trs, (cx - trs.width // 2, ty), ta)
        draw_particles(im, t)
        paste_a(im, logo, ((W - 700) // 2, 70), 1)
        y = 190
        for k, r in enumerate(head_rows):
            a_ = ease((t - (0 if HK else .5) - k * (.12 if HK else .25)) / (.3 if HK else .5)); paste_a(im, r, ((W - r.width) // 2, y + int(40 * (1 - a_))), a_); y += r.height - 18
        if BADGE:
            bs = back((t - (0.15 if HK else 1.6)) / .5)
            if bs > 0:
                b2 = BADGE.resize((max(1, int(BADGE.width * bs)), max(1, int(BADGE.height * bs))))
                paste_a(im, b2, (850 - b2.width // 2, 1180 - b2.height // 2), min(1, bs))
        ty2 = 1520
        for k, r in enumerate(title_rows):
            a_ = ease((t - (0.7 if HK else 2.4)) / .5)
            pill = Image.new('RGBA', (r.width + 50, r.height + 6), (0, 0, 0, 0)); ImageDraw.Draw(pill).rounded_rectangle((0, 0, pill.width, pill.height), 18, fill=(0, 0, 0, 150))
            paste_a(im, pill, ((W - pill.width) // 2, ty2 - 3), a_); paste_a(im, r, ((W - r.width) // 2, ty2), a_); ty2 += r.height + 10
        ca = ease((t - (1.4 if HK else 3.2)) / .5); paste_a(im, CTA, ((W - CTA.width) // 2, H - 230 + int(60 * (1 - ca))), ca)
    elif t < 9.5:
        u = (t - 6.5) / 3.0
        zoom = 1.9; trs = tr.resize((int(tr.width * zoom), int(tr.height * zoom)), Image.LANCZOS)
        if 7.4 < t < 8.6: trs = sweep(trs, (t - 7.4) / 1.2)
        top = int(-80 - (trs.height - H + 300) * ease(u))
        paste_a(im, trs, ((W - trs.width) // 2, top), ease((t - 6.5) / .4))
        draw_particles(im, t)
        paste_a(im, CTA, ((W - CTA.width) // 2, H - 230), 1)
        if t > 9.1: im.alpha_composite(Image.new('RGBA', (W, H), (0, 0, 0, int(255 * ease((t - 9.1) / .4)))))
    else:
        im.alpha_composite(Image.new('RGBA', (W, H), (0, 0, 0, 150)))
        draw_particles(im, t)
        a_ = ease((t - 9.6) / .5)
        paste_a(im, logo, ((W - 700) // 2, 640), a_)
        if BADGE:
            bs = back((t - 9.9) / .5)
            if bs > 0:
                b2 = BADGE.resize((max(1, int(BADGE.width * bs)), max(1, int(BADGE.height * bs)))); paste_a(im, b2, ((W - b2.width) // 2, 960 - b2.height // 2), min(1, bs))
        ty2 = 1170
        for r in title_rows: paste_a(im, r, ((W - r.width) // 2, ty2), ease((t - 10.2) / .5)); ty2 += r.height + 6
        paste_a(im, CTA, ((W - CTA.width) // 2, 1400), ease((t - 10.5) / .5))
        paste_a(im, ENDL, ((W - ENDL.width) // 2, 1400 + CTA.height + 30), ease((t - 10.9) / .5))
    im.convert('RGB').save(f'{frames}/f{i:04d}.png')

subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-framerate', str(FPS), '-i', f'{frames}/f%04d.png',
                '-f', 'lavfi', '-i', 'anullsrc=r=44100:cl=stereo', '-shortest', '-c:v', 'libx264', '-pix_fmt', 'yuv420p',
                '-preset', 'medium', '-crf', '20', '-maxrate', '4500k', '-bufsize', '9000k', '-g', '60', '-c:a', 'aac', '-b:a', '64k', '-movflags', '+faststart', out], check=True)
print('ok', theme, VARIANT, '|', headline, '|', title, '|', price)
