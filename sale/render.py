#!/usr/bin/env python3
# Clearance sale Reel: 1080x1920, 13 s. Words: theme, item names, sale/was prices, fixed sale lines only.
import json, sys, subprocess, numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from scipy import ndimage
W,H,FPS=1080,1920,30
RED=(179,18,31); RED2=(120,10,20); YEL=(255,210,63); INK=(27,27,27); WHITE=(255,255,255); GREY=(110,116,128)
import os
HERE=os.path.dirname(os.path.abspath(__file__))
F=os.path.join(HERE,'..','fonts','Inter-%s.otf')
def font(w,s): return ImageFont.truetype(F%w,s)
def ease(x): x=max(0.,min(1.,x)); return 1-(1-x)**3
def back(x):
    x=max(0.,min(1.,x)); c=1.7; return 1+(c+1)*(x-1)**3+c*(x-1)**2
reel=json.load(open(sys.argv[1])); out=sys.argv[2]
def cutout(code):
    im=Image.open(os.path.join(reel['imgdir'],f'{code}.jpg')).convert('RGB'); a=np.asarray(im).astype(int)
    nonw=(a.min(axis=2)<235)|((a.max(axis=2)-a.min(axis=2))>18)
    ys,xs=np.where(nonw); box=(max(0,xs.min()-10),max(0,ys.min()-10),min(im.width,xs.max()+10),min(im.height,ys.max()+10))
    im=im.crop(box)
    s=min(760/im.width,820/im.height); im=im.resize((int(im.width*s),int(im.height*s)),Image.LANCZOS)
    return im
items=[(c,n,s,w,cutout(c)) for c,n,s,w in [x[:4] for x in reel['items']]]
NI=len(items)
# background: red radial-ish gradient, built once
yy,xx=np.mgrid[0:H,0:W]; d=np.sqrt(((xx-W/2)/W)**2+((yy-H*0.35)/H)**2)
t=np.clip(d/0.75,0,1)[...,None]; BG=(np.array(RED)*(1-t)+np.array(RED2)*t).astype(np.uint8); BG=Image.fromarray(BG)
def ctext(dr,y,txt,f,fill,x=W//2):
    w=dr.textlength(txt,font=f); dr.text((x-w/2,y),txt,font=f,fill=fill)
def badge(base,cx,cy,scale,rot=-4):
    if scale<=0.01: return
    b=Image.new('RGBA',(640,300),(0,0,0,0)); d=ImageDraw.Draw(b)
    d.rounded_rectangle([10,10,630,290],radius=40,fill=YEL)
    f1=font('Black',160); f2=font('Black',64)
    w1=d.textlength('10%',font=f1); w2=d.textlength('OFF',font=f2)
    x0=(640-(w1+18+w2))/2; d.text((x0,48),'10%',font=f1,fill=INK); d.text((x0+w1+18,128),'OFF',font=f2,fill=INK)
    b=b.rotate(rot,resample=Image.BICUBIC,expand=True)
    s=max(0.01,scale); b=b.resize((int(b.width*s),int(b.height*s)),Image.BICUBIC)
    base.alpha_composite(b,(int(cx-b.width/2),int(cy-b.height/2)))
T_INTRO=3.2; T_ITEM=2.0; T_END=3.8; SECS=T_INTRO+NI*T_ITEM+T_END
def frame(i):
    tt=i/FPS; im=BG.copy().convert('RGBA'); dr=ImageDraw.Draw(im)
    if tt<T_INTRO:
        k=tt/T_INTRO
        f=font('Black',150); y=430-80*(1-ease(tt/0.5))
        a=int(255*ease(tt/0.35))
        ov=Image.new('RGBA',(W,H),(0,0,0,0)); od=ImageDraw.Draw(ov)
        ctext(od,y,'CLEARANCE',f,WHITE+(a,)); ctext(od,y+160,'SALE',f,WHITE+(a,))
        im.alpha_composite(ov)
        badge(im,W//2,980,back((tt-0.45)/0.5))
        if tt>0.9:
            a=int(255*ease((tt-0.9)/0.4)); ov=Image.new('RGBA',(W,H),(0,0,0,0)); od=ImageDraw.Draw(ov)
            ctext(od,1290,reel['theme'],font('ExtraBold',62),YEL+(a,)); ctext(od,1380,'While stocks last',font('Bold',50),WHITE+(a,))
            im.alpha_composite(ov)
    elif tt<T_INTRO+NI*T_ITEM:
        j=int((tt-T_INTRO)//T_ITEM); lt=tt-T_INTRO-j*T_ITEM
        c,n,s,w,pic=items[j]
        # top strip
        dr.text((60,70),'CLEARANCE SALE',font=font('Black',58),fill=WHITE)
        badge(im,W-180,105,0.36,rot=-4)
        # white card slides in
        sl=ease(lt/0.35); x=int(60+(1-sl)*W)
        card=Image.new('RGBA',(W-120,1330),(0,0,0,0)); cd=ImageDraw.Draw(card)
        cd.rounded_rectangle([0,0,W-121,1329],radius=48,fill=WHITE)
        zoom=1+0.04*lt/T_ITEM; p=pic.resize((int(pic.width*zoom),int(pic.height*zoom)),Image.LANCZOS)
        card.paste(p,(int((W-120-p.width)/2),int(60+(880-p.height)/2)))
        fn=font('ExtraBold',54)
        while cd.textlength(n,font=fn)>W-200: fn=font('ExtraBold',fn.size-2)
        ctext(cd,975,n,fn,INK,x=(W-120)//2)
        fp=font('Black',120); sp=f'£{s:.2f}'; fw=font('SemiBold',62); wp=f'was £{w:.2f}'
        w1=cd.textlength(sp,font=fp); w2=cd.textlength(wp,font=fw); x0=((W-120)-(w1+36+w2))/2
        cd.text((x0,1080),sp,font=fp,fill=RED)
        cd.text((x0+w1+36,1128),wp,font=fw,fill=GREY); yl=1128+40; cd.line([x0+w1+36,yl,x0+w1+36+w2,yl],fill=GREY,width=5)
        im.alpha_composite(card,(x,250))
        ctext(dr,1660,'10% off  ·  no code needed',font('Bold',52),WHITE)
        ctext(dr,1750,'trophysupplier.co.uk/clearance-sale',font('ExtraBold',50),YEL)
    else:
        lt=tt-T_INTRO-NI*T_ITEM; a=int(255*ease(lt/0.4))
        ov=Image.new('RGBA',(W,H),(0,0,0,0)); od=ImageDraw.Draw(ov)
        ctext(od,360,'CLEARANCE',font('Black',130),WHITE+(a,)); ctext(od,500,'SALE',font('Black',130),WHITE+(a,))
        im.alpha_composite(ov); badge(im,W//2,880,back((lt-0.15)/0.5))
        ov=Image.new('RGBA',(W,H),(0,0,0,0)); od=ImageDraw.Draw(ov)
        ctext(od,1160,'Trophies, medals, shields',font('Bold',60),WHITE+(a,)); ctext(od,1240,'& glass awards',font('Bold',60),WHITE+(a,))
        ctext(od,1350,'While stocks last · no code needed',font('SemiBold',48),YEL+(a,))
        od.rounded_rectangle([70,1490,W-70,1640],radius=36,fill=WHITE+(a,))
        ctext(od,1535,'trophysupplier.co.uk/clearance-sale',font('Black',44),RED+(a,))
        im.alpha_composite(ov)
    return im.convert('RGB')
if len(sys.argv)>3:  # still frames for checking
    for s in sys.argv[3].split(','): frame(int(float(s)*FPS)).save(f'{out}.{s}.jpg',quality=85)
    sys.exit()
subprocess.run([sys.executable,os.path.join(HERE,'..','music.py'),out+'.wav',str(SECS)],check=True)
p=subprocess.Popen(['ffmpeg','-y','-loglevel','error','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r',str(FPS),'-i','-','-i',out+'.wav',
  '-c:v','libx264','-preset','veryfast','-crf','23','-pix_fmt','yuv420p','-c:a','aac','-b:a','128k','-shortest','-movflags','+faststart',out],stdin=subprocess.PIPE)
for i in range(int(FPS*SECS)): p.stdin.write(frame(i).tobytes())
p.stdin.close(); p.wait()
frame(int(4.2*FPS)).save(out.replace('.mp4','.jpg'),quality=85)   # cover: first product
