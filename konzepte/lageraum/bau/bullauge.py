"""Blick durchs Bullauge aus denselben Landschaftsbildern: roh/land_bullauge.png (linear gespeichert)."""
import numpy as np
from PIL import Image
from scipy import ndimage as ND
R="/home/claude/konzept/l5/roh/"; N=640; X=np.linspace(-.27,.27,N)[None,:].repeat(N,0); Y=np.linspace(.30,-.24,N)[:,None].repeat(N,1)
so,um,du=np.array((1.,.58,.27))*2.5,np.array((.40,.27,.21)),np.array((1.,.50,.20))
t=np.clip(Y/.30,0,1)[...,None]; b=du*(1-t)**1.6+np.array((.34,.16,.085))*(1-(1-t)**1.6)+np.exp(-((X+.10)**2+(Y-.08)**2)/.010)[...,None]*np.array((1.,.55,.22))*1.1
d=.62/np.maximum(-Y,1e-3); r=np.random.default_rng(2); g=ND.gaussian_filter(r.random((N,N)),(1.2,9))*6; g=(g-g.mean())/g.std(); bo=np.array((.40,.215,.105))*(1.35+.22*g[...,None]*np.clip(-Y/.2,0,1)[...,None]); ne=(1-np.exp(-d/9))[...,None]; b=np.where((Y<0)[...,None],bo*(1-ne)+du*ne*.92,b)
def drauf(n,az,y,dunst,k=1.0,tx=None,ty=None):
    global b
    L=np.load(R+"land_%s.npz"%n); H,B=L["farbe"].shape[:2]
    if tx is None:
        import landmass as M; mb,mh,mt=M.MOTIV[n]; x0,x1=az-mb*k/2/y,az+mb*k/2/y; u0,u1=(mh*k-.62)/y,(-mt*k-.62)/y
    else: x0,x1=tx; u0,u1=ty
    c=[(Y-u0)/(u1-u0)*H-.5,(X+ (0 if tx is None else az)-x0)/(x1-x0)*B-.5]; h=lambda a: ND.map_coordinates(a.astype(np.float32),c,order=1,cval=0)
    a=np.clip(h(L["farbe"][...,3]),0,1)[...,None]; f=np.stack([h(L["farbe"][...,i]) for i in range(3)],-1); q=np.maximum(a,1e-3); li=h(L["abend"][...,0])[...,None]/q; u=h(L["um"][...,0])[...,None]/q
    c=f*(so*li+um*u)*(1-dunst)+du*dunst*a*.95; b=b*(1-a)+c
drauf("fern",-.34,0,.62,tx=(-1,1),ty=(.1052,-.176)); drauf("mast",-.17,6.6,.24); drauf("mast",-.095,11,.36); drauf("krabbe",.075,7.4,.20,.95)
b=np.clip(b,0,1); Image.fromarray((b*255+.5).astype(np.uint8)).save(R+"land_bullauge.png"); Image.fromarray((b**(1/2.2)*255).astype(np.uint8)).save(R+"x1.png")
