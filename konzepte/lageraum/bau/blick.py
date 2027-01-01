"""Vorschau: rohe Renderdaten mit Himmelsersatz ansehen. blick.py name ziel.png [breite]"""
import sys; sys.path.insert(0,"/home/claude/konzept"); import numpy as np, cv2; from agx import agx
a=np.load("/home/claude/konzept/l5/roh/"+sys.argv[1]+".npy").astype(np.float32); al=np.clip(a[...,3:],0,1); h,b=a.shape[:2]; y=np.linspace(0,1,h)[:,None,None]; him=np.array([1.,.50,.20])*(.35+.9*np.clip(1-abs(y-.52)*2.2,0,1)); c=a[...,:3]+him*(1-al); s=np.clip(agx(c,1.25),0,1); s=s+.045*s*(1-s)*4*(1-s); B=int(sys.argv[3]) if len(sys.argv)>3 else 1600
cv2.imwrite(sys.argv[2],cv2.cvtColor((cv2.resize(s,(B,int(h*B/b)),interpolation=cv2.INTER_CUBIC).clip(0,1)*255).astype(np.uint8),cv2.COLOR_RGB2BGR))
