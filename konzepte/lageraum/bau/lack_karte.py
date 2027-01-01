"""Textur fuer den Lageglobus: gedruckte, lackierte Landkarte mit Gradnetz, Sektoren und Fraktionsfarben."""
import numpy as np, cv2, json
from PIL import Image, ImageDraw, ImageFont
d=np.load('planet/karten.npz'); rel=np.load('planet/relief.npz')
W,H=8192,4096
sid=cv2.resize(d['sid'],(W,H),interpolation=cv2.INTER_NEAREST); rand=cv2.resize(d['rand'],(W,H)).astype(np.float32)/6*2
land=cv2.GaussianBlur((sid>0).astype(np.float32),(0,0),1.2)
h=cv2.resize(rel['h'],(W,H))*5.2/14
nm=cv2.resize(d['nm'],(W,H)).astype(np.float32)/255*2-1
sch=np.clip(.5+ (-nm[...,0]*.7+nm[...,1]*.7)*.9,0,1)          # Schummerung
def f(*c): return np.array(c,np.float32)/255
ton=np.zeros((H,W,3),np.float32)
kont={0:f(188,140,92),1:f(222,214,196),2:f(150,152,96),3:f(158,146,128),4:f(118,98,86),5:f(168,150,104),6:f(178,140,96),7:f(226,220,206),8:f(150,152,96)}
wer=cv2.resize(rel['wer'].astype(np.uint8),(W,H),interpolation=cv2.INTER_NEAREST)
for k,c in kont.items(): ton[wer==k]=c
st=np.floor(np.clip(h/4.5,0,.999)*6)/6                            # Hoehenstufen wie auf Wandkarten
ton=ton*(1.10-.42*st[...,None])*(.62+.62*sch[...,None])
see=f(42,74,78)*np.ones((H,W,3),np.float32); tief=cv2.GaussianBlur(land,(0,0),40)[...,None]; see=see*(.72+.75*tief)
a=see*(1-land[...,None])+ton*land[...,None]
kueste=np.clip(1-np.abs(land-.5)*2.6,0,1)[...,None]; a=a*(1-kueste*.75)+f(34,26,20)*kueste*.75
# Gradnetz
yy=np.arange(H)[:,None]; xx=np.arange(W)[None]
g=((np.abs(((yy/H*180+7.5)%15)-7.5)<.045)|(np.abs(((xx/W*360+7.5)%15)-7.5)<.045/np.maximum(np.cos((.5-yy/H)*np.pi),.12))).astype(np.float32)[...,None]
a=a*(1-g*.30)+f(20,24,24)*g*.30
b=(np.clip((3.6-rand)/2.0,0,1)*(sid>0))[...,None]; a=a*(1-b*.8)+f(40,24,18)*b*.8
# Beschriftung direkt im Druck
im=Image.fromarray((np.clip(a,0,1)*255).astype(np.uint8)); dr=ImageDraw.Draw(im)
F=lambda n,g: ImageFont.truetype(f'fonts/ttf/{n}.ttf',g)
def text(t,lon,lat,g,farbe=(34,24,18),sp=0,fo='big-shoulders-display-latin-900-normal'):
    x=(lon/360+.5)*W; y=(.5-lat/180)*H; fo=F(fo,g); br=sum(dr.textlength(c,font=fo)+sp for c in t)-sp; q=x-br/2
    for c in t: dr.text((q,y-g*.62),c,font=fo,fill=farbe); q+=dr.textlength(c,font=fo)+sp
grund=im.copy()
for t,lo,la,g,sp in (('VELD',-3,1.5,520,330),('FIRN',-15,64,300,420),('MARSCH',75,29,230,40),('SINTER',-73,14,230,40),('HALDE',46,-46,250,120)): text(t,lo,la,g,sp=sp)
im=Image.blend(grund,im,.24); dr=ImageDraw.Draw(im)
namen=json.load(open('namen.json')); m=json.load(open('web/karten/sektoren.json'))
for i,k,lo,la in m:
    if str(i) in namen: text(namen[str(i)].upper(),lo,la-2,58,(30,18,12),4,'barlow-condensed-latin-700-normal')
for t,lo,la in (('NORDMEER',4,43.5),('ROSTSEE',52,-14),('GRAUES MEER',-58,-22),('STILLE SEE',10,-52)): text(t,lo,la,84,(150,176,170),26,'barlow-condensed-latin-600-normal')
a=np.asarray(im).astype(np.float32)/255
# Alterung: Vergilbung, Kratzer, abgegriffene Stellen
r=np.random.default_rng(2)
def w(f_): return cv2.resize(r.normal(0,1,(H//f_,W//f_)).astype(np.float32),(W,H),interpolation=cv2.INTER_CUBIC)
n=.5*w(256)+.3*w(64)+.2*w(16); a*= (1+.07*n)[...,None]; a=a*(1-.10)+f(190,150,92)*.10
kr=np.zeros((H,W),np.float32)
for _ in range(900):
    x,y=r.integers(0,W),r.integers(0,H); w_=r.uniform(0,6.28); l=r.pareto(1.6)*30+10; cv2.line(kr,(int(x),int(y)),(int(x+np.cos(w_)*l),int(y+np.sin(w_)*l*.5)),float(r.uniform(.15,.7)),1,cv2.LINE_AA)
a=a*(1-kr[...,None]*.5)+f(150,140,125)*kr[...,None]*.5
cv2.imwrite('render/lageglobus.png',(np.clip(a,0,1)[...,::-1]*255).astype(np.uint8))
hh=np.clip(h/5.2,0,1.3)/1.3; cv2.imwrite('render/lagehoehe.png',(cv2.GaussianBlur(np.where(sid>0,.10+.90*hh,0).astype(np.float32),(0,0),2.2)*65535).astype(np.uint16))
cv2.imwrite('render/lage_v.jpg',cv2.resize((np.clip(a,0,1)[...,::-1]*255).astype(np.uint8),(2048,1024),interpolation=cv2.INTER_AREA))
