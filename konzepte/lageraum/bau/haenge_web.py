"""Raum ohne Haengendes in die grossen Bilder setzen und alles Haengende auf einen Bogen packen (web/raum/<ansicht>_h_{g,k}.webp, Masse in roh/haenger_<ansicht>.json)."""
import numpy as np,json,os,sys,shutil,cv2; sys.path.insert(0,"/home/claude/konzept"); from agx import agx
from haenge_mix import lage,teile,R
ALT="/home/claude/konzept/l5/alt/vor_runde8/roh/"; W="/home/claude/konzept/l5/web/raum/"
def ton(c):
    s=np.clip(agx(c,1.25),0,1); s=s+.045*s*(1-s)*4*(1-s); un=cv2.GaussianBlur(s,(0,0),1.1); return np.clip(s+(s-un)*.45,0,1)
def rand_fuellen(c,a):                                                   # Farbe ueber den Rand hinaus, damit beim Verkleinern nichts Dunkles hereinlaeuft
    m=(a>.35).astype(np.float32); y=c*m[...,None]; s=[(y,m)]
    while min(s[-1][1].shape)>2: q,k=s[-1]; g=(max(1,q.shape[1]//2),max(1,q.shape[0]//2)); s.append((cv2.resize(q,g,interpolation=cv2.INTER_AREA).reshape(g[1],g[0],3),cv2.resize(k,g,interpolation=cv2.INTER_AREA).reshape(g[1],g[0])))
    f=s[-1][0]/np.maximum(s[-1][1],1e-4)[...,None]
    for q,k in reversed(s[:-1]): u=cv2.resize(f,(q.shape[1],q.shape[0]),interpolation=cv2.INTER_LINEAR).reshape(q.shape); w=np.clip(k,0,1)[...,None]; f=np.where(w>.02,q/np.maximum(k,1e-3)[...,None],0)*w+u*(1-w)
    return f
P=14
for ans in sys.argv[1:] or ["start","karte"]:
    q,N=teile(ans); B,H=q["b"],q["h"]; k=json.load(open(R+f"grund_{ans}.json")); i0,i1,j0,j1=lage(k,B,H)
    a=np.load(ALT+ans+".npy").astype(np.float32); g=np.load(R+f"grund_{ans}.npy").astype(np.float32); X=np.arange(i0,i1); Y=np.arange(j0,j1); rx=np.minimum(np.where(i0<=0,9e9,X-i0),np.where(i1>=B,9e9,i1-1-X)); ry=np.minimum(np.where(j0<=0,9e9,Y-j0),np.where(j1>=H,9e9,j1-1-Y)); w=np.clip(np.minimum(rx[None],ry[:,None])/14,0,1)[...,None]; a[j0:j1,i0:i1]=a[j0:j1,i0:i1]*(1-w)+g*w; np.save(R+ans+".npy",a.astype(np.float16)); shutil.copy(R+f"maske_{ans}_ohne.npy",R+f"maske_{ans}.npy"); shutil.copy(R+f"tiefe_{ans}_ohne.npz",R+f"tiefe_{ans}.npz")
    ma=json.load(open(R+f"mass_{ans}.json")); l,r,u,o=ma["f"]; ort=np.array(ma["ort"]); ax=np.array(ma["q"]); T=[]                                       # ax: rechts, oben, zurueck
    for n in N:
        d=np.load(R+f"ding_{ans}_{n}.npy").astype(np.float32); x0,x1,y0,y1=lage(q["rahmen"][n]["k"],B,H); al=np.clip(d[...,3],0,1); ys,xs=np.where(al>.004); x0+=xs.min(); y0+=ys.min(); d=d[ys.min():ys.max()+1,xs.min():xs.max()+1]; al=al[ys.min():ys.max()+1,xs.min():xs.max()+1]; h,b=al.shape
        c=ton(rand_fuellen(d[...,:3]/np.maximum(al,1e-3)[...,None],al)); t=float(np.mean(q["rahmen"][n]["t"])); f=[l+x0/B*(r-l),l+(x0+b)/B*(r-l),o-(y0+h)/H*(o-u),o-y0/H*(o-u)]; z=lambda ky: float((ort+t*(ax[1]*ky-ax[2]))[2])
        if n.startswith("kabel"): typ,zo,L=3,z(f[3]),z(f[3])-z(f[2])
        else: typ,zo,L={"lampe":(0,7.2,2.6),"kette_r":(1,5.0,1.96),"kette_l":(1,5.6,1.36),"fahne_l":(2,4.97,1.04),"fahne_r":(2,4.97,1.04)}[n]
        
        V=np.load(R+f"vorn_{ans}_{n}.npy").astype(np.float32); ox,oy=x0-(q["rahmen"][n]["k"][0]-20),y0-(q["rahmen"][n]["k"][2]-20); V=np.pad(V,P,mode="edge")[oy:oy+h+2*P,ox:ox+b+2*P]                       # mit P Punkten Rand
        T.append(dict(n=n,typ=typ,f=f,t=t,z=zo,l=L,bild=(np.dstack([c,al])*255+.5).astype(np.uint8),frei=V))
    # Bogen: der Hoehe nach in Zeilen packen, mit Luft dazwischen
    br=800 if ans=="start" else 480; x=y=P; zh=0
    for p in sorted(T,key=lambda p:-p["bild"].shape[0]):
        h,b=p["bild"].shape[:2]
        if x+b+P>br: x=P; y+=zh+P; zh=0
        p["xy"]=(x,y); x+=b+P; zh=max(zh,h)
    ho=(y+zh+P+15)//16*16; br=(br+15)//16*16; C=np.zeros((ho,br,4),np.uint8); F=np.ones((ho,br),np.float32)
    for p in T:
        (x,y),b=p["xy"],p["bild"]; h,w_=b.shape[:2]; C[y:y+h,x:x+w_]=b; F[y-P//2:y+h+P//2,x-P//2:x+w_+P//2]=p["frei"][P//2:h+P+P//2,P//2:w_+P+P//2]; e=C[:,:,:3]
        for s in range(1,5): e[y-s,x:x+w_]=b[0,:,:3]; e[min(ho-1,y+h-1+s),x:x+w_]=b[-1,:,:3]; e[y:y+h,x-s]=b[:,0,:3]; e[y:y+h,min(br-1,x+w_-1+s)]=b[:,-1,:3]
    kf=1700/B
    for gr,bi in(("g",C),("k",cv2.resize(C,(int(round(br*kf)),int(round(ho*kf))),interpolation=cv2.INTER_AREA))): cv2.imwrite(W+f"{ans}_h_{gr}.webp",cv2.cvtColor(bi,cv2.COLOR_RGBA2BGRA),[cv2.IMWRITE_WEBP_QUALITY,90]); print(ans,gr,bi.shape,os.path.getsize(W+f"{ans}_h_{gr}.webp")//1024,"KB")
    cv2.imwrite(W+f"{ans}_hv.webp",cv2.cvtColor((cv2.resize(F,None,fx=.75,fy=.75,interpolation=cv2.INTER_AREA)*255+.5).astype(np.uint8),cv2.COLOR_GRAY2BGR),[cv2.IMWRITE_WEBP_QUALITY,90]); print("frei",os.path.getsize(W+f"{ans}_hv.webp"))
    L=[dict(n=p["n"],typ=p["typ"],f=[round(v,5) for v in p["f"]],t=round(p["t"],3),z=round(p["z"],3),l=round(p["l"],3),uv=[round(p["xy"][0]/br,5),round(p["xy"][1]/ho,5),round((p["xy"][0]+p["bild"].shape[1])/br,5),round((p["xy"][1]+p["bild"].shape[0])/ho,5)]) for p in T]; json.dump(L,open(R+f"haenger_{ans}.json","w")); print(len(L),"Dinge")
    cv2.imwrite(R+"x_bogen_"+ans+".png",np.hstack([cv2.cvtColor(C,cv2.COLOR_RGBA2BGR)*(C[...,3:]>0)+(C[...,3:]==0)*np.uint8(90),cv2.cvtColor((F*255).astype(np.uint8),cv2.COLOR_GRAY2BGR)]))
