"""Wolkenstreifen ansehen: Abend, Mittag, Nacht. wolken_schau.py <npz> <ziel> [von Grad, bis Grad]"""
import sys,numpy as np
from PIL import Image
P=sys.argv[1].split(","); o=np.load(P[0])["o"].astype(np.float32)
for n in P[1:]: w=np.load(n)["o"].astype(np.float32); o=o+w*(1-o[...,3:4])       # vorn zuerst
H,B=o.shape[:2]; a0,a1=(float(sys.argv[3]),float(sys.argv[4])) if len(sys.argv)>4 else (-60,60); x0,x1=int((a0/150+.5)*B),int((a1/150+.5)*B); o=o[:,x0:x1]
el=(1-(np.arange(H)+.5)/H)**1.25*26; az=np.linspace(a0,a1,x1-x0)
def ton(c): c=np.maximum(c,0); c=c*(2.51*c+.03)/(c*(2.43*c+.59)+.14); return (np.clip(c,0,1)**(1/2.2)*255).astype(np.uint8)
L=[]
for n,so,un,zen,hor,g in(("abend",(3.6,1.55,.55),(.42,.40,.50),(.085,.115,.20),(1.0,.52,.22),1),("mittag",(3.4,3.2,2.9),(.50,.62,.80),(.10,.24,.50),(.62,.68,.70),0),("nacht",(.35,.42,.60),(.020,.028,.050),(.006,.010,.024),(.045,.055,.085),1)):
    e=el[:,None]; t=np.clip(e/24,0,1)[...,None]; sky=np.array(hor)*(1-t)**2.6+np.array(zen)*(1-(1-t)**2.6)
    if n!="mittag": th=np.hypot(az[None,:]+15,(e-5.5)*1.0); gl=np.exp(-th/7.)[...,None]*np.array(so)*.55+np.exp(-th/24.)[...,None]*np.array(so)*.16+(th<.9)[...,None]*np.array(so)*6; sky=sky*(1 if n=="nacht" else .75)+gl*(.4 if n=="nacht" else 1)
    A=o[...,0:1] if g else o[...,1:2]; c=A*np.array(so)*(.9 if g else 2.4)+o[...,2:3]*np.array(un)*1.5; d=np.exp(-np.maximum(e,0.3)/3.2)[...,None]*.75; c=c*(1-d)+sky*o[...,3:4]*d; L.append(ton(sky*(1-o[...,3:4])+c))
im=np.concatenate(L,0); im=Image.fromarray(im); im=im.resize((1600,round(im.height*1600/im.width*1.0)),Image.LANCZOS); im.save(sys.argv[2]); print(im.size)
