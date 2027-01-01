"""Packt Ferne und Motive in einen Atlas: land_a.webp (Farbe und Deckung), land_l.jpg (Abendlicht, Mittagslicht, Umgebungslicht), land_d.jpg (Lichter, Sand, Entfernung).
   Dazu das Bild im Bullauge. Aufruf: landpack.py [v]"""
import sys,json,numpy as np
from PIL import Image
from scipy import ndimage as ND
R="/home/claude/konzept/l5/roh/"; W="/home/claude/konzept/l5/web/bilder/"; BREIT=2560; RAND=10
from landmass import MOTIV
def lage(n):
    L=np.load(R+"land_%s.npz"%n); a=np.clip(L["farbe"][...,3].astype(np.float32),0,1); q=np.maximum(a,2e-3)[...,None]
    ei=lambda g: np.maximum(np.clip(L[g][...,3:4].astype(np.float32),0,1),2e-2)      # jeder Durchgang hat seine eigene Deckung
    f=L["farbe"][...,:3].astype(np.float32)/ei("farbe"); l=np.concatenate([L[g][...,:1].astype(np.float32)/ei(g) for g in("abend","mittag","um")],-1); t=L["tiefe"].astype(np.float32)/ei("tiefe"); d=np.stack([t[...,1],t[...,2],t[...,0]],-1)
    gut=a>.60; i=ND.distance_transform_edt(~gut,return_distances=False,return_indices=True); f,l,d=[np.where(gut[...,None],x,x[i[0],i[1]]) for x in(f,l,d)]; f=np.where((a>.02)[...,None],f,f); return a,np.clip(f,0,1),np.clip(l,0,1),np.clip(d,0,1)
teile={n:lage(n) for n in ["fern"]+list(MOTIV)}
for n in("mast","mastk"): a,f,l,d=teile[n]; teile[n]=(a,np.where(d[...,1:2]>.5,f,f*.34),l,d)      # Masten stehen dunkel vor dem Himmel
# Regale packen: hohe zuerst
ort={}; x=y=0; zeile=0; b,h=teile["fern"][0].shape[::-1]; ort["fern"]=(0,0,b,h); y=h+RAND
for n in sorted(MOTIV,key=lambda n:-teile[n][0].shape[0]):
    h,b=teile[n][0].shape
    frei=None
    for k,(rx,ry,rh) in enumerate(ort.get("_",[])):
        if rx+b<=BREIT and h<=rh: frei=k; break
    if frei is None: ort.setdefault("_",[]).append([0,y,h]); y+=h+RAND; frei=len(ort["_"])-1
    r=ort["_"][frei]; ort[n]=(r[0],r[1],b,h); r[0]+=b+RAND
ort.pop("_"); HOCH=(y+3)//4*4; print("Atlas",BREIT,HOCH)
A=np.zeros((HOCH,BREIT),np.float32); F=np.zeros((HOCH,BREIT,3),np.float32); L=np.full((HOCH,BREIT,3),.5,np.float32); D=np.zeros((HOCH,BREIT,3),np.float32)
for n,(x,y,b,h) in ort.items(): a,f,l,d=teile[n]; A[y:y+h,x:x+b]=a; F[y:y+h,x:x+b]=f; L[y:y+h,x:x+b]=l; D[y:y+h,x:x+b]=d
b8=lambda q: (np.clip(q,0,1)*255+.5).astype(np.uint8)
Image.fromarray(np.dstack([b8(F**(1/2.2)),b8(A)])).save(W+"land_a.webp",quality=84,method=6,alpha_quality=92,exact=True)
Image.fromarray(b8(L**.5)).save(W+"land_l.jpg",quality=78,subsampling=0,optimize=True)
Image.fromarray(b8(D)).resize((BREIT//2,HOCH//2),Image.BOX).save(W+"land_d.jpg",quality=86,subsampling=0,optimize=True)
m={n:[round(x/BREIT,5),round(y/HOCH,5),round((x+b)/BREIT,5),round((y+h)/HOCH,5)]+(list(MOTIV[n]) if n in MOTIV else []) for n,(x,y,b,h) in ort.items()}; json.dump(m,open(R+"land_masse.json","w"),separators=(",",":"))
import os; print({f:os.path.getsize(W+f)//1000 for f in("land_a.webp","land_l.jpg","land_d.jpg")},"kB")
