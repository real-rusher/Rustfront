"""Die neu gerechneten Fenster in die alten Bilder setzen, mit weichem Rand."""
import numpy as np,json,os,sys
R="/home/claude/konzept/l5/roh/"; A="/home/claude/konzept/l5/alt/vor_runde7/roh/"
for n in sys.argv[1:] or ["start","karte","term_a","bank","term_b","pano","maske_start","maske_karte","maske_term_a","maske_bank","maske_term_b"]:
    f=R+n+"_f.npy"
    if not os.path.exists(f): print(n,"fehlt"); continue
    alt=np.load(A+n+".npy").astype(np.float32); neu=np.load(f).astype(np.float32); assert alt.shape==neu.shape,(n,alt.shape,neu.shape); h,b=alt.shape[:2]; x0,x1,y0,y1=json.load(open(R+"rahmen_"+n.replace("maske_","")+".json")); i0,i1,j0,j1=int(round(x0*b)),int(round(x1*b)),int(round((1-y1)*h)),int(round((1-y0)*h))
    w=np.zeros((h,b),np.float32); k=0 if n.startswith("maske") else 14; X=np.arange(b); Y=np.arange(h); rx=np.minimum(np.where(i0<=2,9e9,X-i0-1),np.where(i1>=b-2,9e9,i1-2-X)); ry=np.minimum(np.where(j0<=2,9e9,Y-j0-1),np.where(j1>=h-2,9e9,j1-2-Y)); d=np.minimum(rx[None],ry[:,None]); w=np.clip(d/max(k,1),0,1) if k else (d>=0).astype(np.float32); o=alt*(1-w[...,None])+neu*w[...,None]; m=(w>.02)&(w<.98); print(n,alt.shape,(i0,i1,j0,j1),"Unterschied am Rand",round(float(np.abs(alt-neu)[m][:,:3].mean()),4) if m.any() else 0,"Mittel dort",round(float(alt[m][:,:3].mean()),4) if m.any() else 0); np.save(R+n+".npy",o.astype(np.float16))
