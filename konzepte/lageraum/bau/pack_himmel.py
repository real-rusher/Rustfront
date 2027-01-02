"""Zwei Himmel aus den gerechneten Wolken: Feld vor Tuermen. Rot Abendlicht, Gruen Mittagslicht, Blau Umgebungslicht, schon mit der Deckung malgenommen, als Wurzel. Kanten und Woelbungen werden nachgeschaerft."""
import numpy as np, os, sys; from PIL import Image; from scipy.ndimage import gaussian_filter as gf, map_coordinates as mc
R="/home/claude/konzept/l5/roh/"; W="/home/claude/konzept/l5/web/bilder/"
def rausch(h,b,zx,zy,s):
    r=np.random.default_rng(s); g=r.random((zy+2,zx+2)); y,x=np.mgrid[0:h,0:b]; return mc(g,[y/h*zy,x/b*zx],order=3,mode="nearest")


def fbm(h,b,zx,zy,s,n=5):
    o=np.zeros((h,b)); a=.5; S=0
    for i in range(n): o+=a*rausch(h,b,zx*2**i,zy*2**i,s+i); S+=a; a*=.55
    return o/S
for n,f,t,s in(("a","W_fa","W_ta",3),("b","W_fb","W_tb",77),("c","W_fb","W_ta",31),("d","W_fa","W_tb",59)):
    v=np.load(R+f+".npz")["o"].astype(np.float32); h=np.load(R+t+".npz")["o"].astype(np.float32); o=v+h*(1-v[...,3:4]); c=o[...,3]; H,B=c.shape
    # Kanten: fransig statt verwaschen. Je naeher am Horizont, desto flacher die Fransen.
    fr=fbm(H,B,150,34,s)-.5; fe=fbm(H,B,420,110,s+40,4)-.5; d=np.clip((c+(fr*.62+fe*.30)*np.exp(-((c-.45)/.42)**2)-.20)/.52,0,1); d=d*d*(3-2*d); q=o[...,:3]/np.maximum(c,.03)[...,None]; w=np.clip(c,0,1)
    for k in range(3): q[...,k]=np.where(c>.03,q[...,k],0); g=gf(q[...,k]*w,9)/(gf(w,9)+.02); q[...,k]=np.where(c>.03,q[...,k],g)
    for k,st in((0,1.25),(1,1.5)):                       # Woelbungen nachziehen
        L=np.log(np.maximum(q[...,k],.004)); L+=st*.55*(L-gf(L,5))+st*.50*(gf(L,3)-gf(L,26))+(fr*.55+fe*.45)*st*.55; q[...,k]=np.exp(L)
    mi=np.clip((q[...,1]-.045)/.285,0,1.9)**1.35; ab=q[...,0]; um=q[...,2]*(1+(fr*.5+fe*.5)*.6); e=np.stack([ab*d/4.,mi*d/2.,um*d/.7],-1); im=np.dstack([np.clip(e,0,1)**.5,d]).astype(np.float32)
    Image.fromarray((im*255+.5).astype(np.uint8)).save(W+"himmel_%s.webp"%n,quality=86,method=6,alpha_quality=92,exact=True)
    kl=(im[::2,::2]**2+im[1::2,::2]**2+im[::2,1::2]**2+im[1::2,1::2]**2)/4; kl=kl**.5; kl[...,3]=(im[::2,::2,3]+im[1::2,::2,3]+im[::2,1::2,3]+im[1::2,1::2,3])/4; Image.fromarray((kl*255+.5).astype(np.uint8)).save(W+"himmel_%s_k.webp"%n,quality=84,method=6,alpha_quality=88,exact=True)
    print(n,im.shape,os.path.getsize(W+"himmel_%s.webp"%n)//1000,os.path.getsize(W+"himmel_%s_k.webp"%n)//1000,"kB",[np.round(np.percentile(x[d>.5],[5,25,50,75,95]),3).tolist() for x in(ab,mi,um)])
