"""Motive der Landschaft ansehen, ungefaehr so gemischt wie im Browser. land_schau.py <ziel> [zeit]"""
import sys,glob,numpy as np
from PIL import Image
R="/home/claude/konzept/l5/roh/"; ALLE="koloss krabbe bulle kopf raff stadt block bunker mast mastk bahn panzer rohr radar kran".split()
ZEIT=dict(abend=((1.0,.62,.30),(.46,.33,.27),(.93,.56,.29),3.1,1.0,(0,)),mittag=((1.0,.92,.78),(.50,.52,.55),(.86,.74,.58),2.3,.9,(1,)),nacht=((.20,.26,.40),(.05,.07,.12),(.060,.075,.110),1.2,.9,(0,)))
def misch(L,zeit,dunst=.22):
    so,um,du,ks,ku,(g,)=ZEIT[zeit]; so,um,du=map(np.array,(so,um,du)); a=np.clip(L["farbe"][...,3:4].astype(float),0,1); q=np.maximum(a,1e-3); f=L["farbe"][...,:3]/q; gg=L["abend mittag".split()[g]][...,:1]/q; u=L["um"][...,:1]/q; li=L["tiefe"][...,1:2]/q
    c=f*(so*gg*ks+um*u*ku)+li*np.array((1.,.55,.2))*(2.5 if zeit=="nacht" else .5); return c*(1-dunst)+du*dunst,a,du
def ton(b): b=np.clip(b,0,None); b=b*(2.51*b+.03)/(b*(2.43*b+.59)+.14); return (np.clip(b,0,1)**(1/2.2)*255).astype(np.uint8)
if __name__=="__main__":
    zeit=sys.argv[2] if len(sys.argv)>2 else "abend"; teile=[]
    for m in ALLE:
        try: L=np.load(R+"land_%s.npz"%m)
        except Exception: continue
        c,a,du=misch(L,zeit); H,B=a.shape[:2]; y=np.linspace(1,0,H)[:,None,None]; grund=np.broadcast_to(du*(.75+.25*y),c.shape).copy(); teile.append(Image.fromarray(ton(grund*(1-a)+c*a)))
    W=1500; x=y=z=0; C=Image.new("RGB",(W,2600),(30,30,30))
    for t in teile:
        if x+t.width>W: x=0; y+=z+6; z=0
        C.paste(t,(x,y)); x+=t.width+6; z=max(z,t.height)
    C.crop((0,0,W,y+z)).save(sys.argv[1]); print(C.size,y+z)
