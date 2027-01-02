"""Wolken als echtes Volumen gerechnet: Strahlen laufen durch zwei Wolkenschichten, zur Sonne hin wird noch einmal abgetastet, wie viel Licht durchkommt.
   Ergebnis ist ein Himmelsstreifen ueber 360 Grad, oben bis 32 Grad, in vier Kanaelen: Abendlicht, Mittagslicht, Umgebungslicht, Deckung. Der Browser faerbt ihn je Tageszeit.
   Aufruf: wolken7.py <breite> <ziel.npz> <lage> [versatz]     lage 0 Wolkenfeld, 1 Gewittertuerme weit hinten, 2 dichte Decke"""
import sys,math,time,numpy as np, numba as nb
B=int(sys.argv[1]) if len(sys.argv)>1 else 1024; ZIEL=sys.argv[2] if len(sys.argv)>2 else "roh/wolken.npz"; LAGE=int(sys.argv[3]) if len(sys.argv)>3 else 0
ELMAX=26.0; AZ=75.; H=B//8; VS=float(sys.argv[4]) if len(sys.argv)>4 else 0.
N=128
@nb.njit(cache=True,fastmath=True)
def zufall(i,j,k,s):
    h=(i*374761393+j*668265263+k*2147483647+s*1274126177)&0xffffffff; h=((h^(h>>13))*1274126177)&0xffffffff; h=(h^(h>>16))&0xffffffff; return h/4294967295.0
@nb.njit(parallel=True,cache=True,fastmath=True)
def wertnetz(n,z,s):
    """Glattes Rauschen, das sich nach n Feldern wiederholt."""
    o=np.empty((n,n,n),np.float32); f=z/n
    for a in nb.prange(n):
        for b in range(n):
            for c in range(n):
                x,y,w=a*f,b*f,c*f; i,j,k=int(x),int(y),int(w); u,v,t=x-i,y-j,w-k; u=u*u*u*(u*(u*6-15)+10); v=v*v*v*(v*(v*6-15)+10); t=t*t*t*(t*(t*6-15)+10); r=0.
                for p in range(2):
                    for q in range(2):
                        for m in range(2): r+=zufall((i+p)%z,(j+q)%z,(k+m)%z,s)*(u if p else 1-u)*(v if q else 1-v)*(t if m else 1-t)
                o[a,b,c]=r
    return o
@nb.njit(parallel=True,cache=True,fastmath=True)
def zellen(n,z,s):
    """Worley: Abstand zum naechsten Punkt, umgedreht. Macht die Wolken knollig."""
    o=np.empty((n,n,n),np.float32); f=z/n
    for a in nb.prange(n):
        for b in range(n):
            for c in range(n):
                x,y,w=a*f,b*f,c*f; i,j,k=int(x),int(y),int(w); d=9.
                for p in range(-1,2):
                    for q in range(-1,2):
                        for m in range(-1,2):
                            e,g,h=(i+p)%z,(j+q)%z,(k+m)%z; u=i+p+zufall(e,g,h,s)-x; v=j+q+zufall(e,g,h,s+7)-y; t=k+m+zufall(e,g,h,s+13)-w; r=u*u+v*v+t*t
                            if r<d: d=r
                o[a,b,c]=1-min(1.,math.sqrt(d))
    return o
t0=time.time(); form=sum(wertnetz(N,4*2**i,i+1)*.5**i for i in range(4))/1.875; kn=zellen(N,5,21)*.60+zellen(N,11,22)*.27+zellen(N,23,23)*.13; fein=zellen(N,9,31)*.55+zellen(N,19,32)*.30+zellen(N,37,33)*.15; print("Rauschen",round(time.time()-t0,1),"s",flush=True)
@nb.njit(fastmath=True,inline="always")
def hol(f,x,y,z):
    n=f.shape[0]; x=(x-math.floor(x))*n; y=(y-math.floor(y))*n; z=(z-math.floor(z))*n; i,j,k=int(x),int(y),int(z); u,v,w=x-i,y-j,z-k; i%=n; j%=n; k%=n; a,b,c=(i+1)%n,(j+1)%n,(k+1)%n
    return ((f[i,j,k]*(1-w)+f[i,j,c]*w)*(1-v)+(f[i,b,k]*(1-w)+f[i,b,c]*w)*v)*(1-u)+((f[a,j,k]*(1-w)+f[a,j,c]*w)*(1-v)+(f[a,b,k]*(1-w)+f[a,b,c]*w)*v)*u
# Schicht: unten, oben (km), Bedeckung, Groesse (km), Dichte, Hoehenmass des Rauschens, naechste und weiteste Entfernung, Schritte
LA=[(1.05,2.25,.430,7.5,1.0,1.0,0.,60.,110),(.9,10.5,.470,30.,.42,.150,24.,120.,260),(.95,2.4,.36,9.0,1.1,.9,0.,60.,110)][LAGE]
@nb.njit(fastmath=True,inline="always")
def dichte(form,kn,fein,x,y,z,z0,z1,bed,gr,hm):
    h=(z-z0)/(z1-z0)
    if h<0 or h>1: return 0.
    wx=x/gr; wy=y/gr; f=hol(form,wx*.30,wy*.30,.3+z*.06*hm); k=hol(kn,wx*.62,wy*.62,z*.17*hm+.1); d=f*.66+k*.42
    grob=hol(form,wx*.085+.3,wy*.085+.7,.5); bb=bed+(.5-grob)*.34; prof=min(1.,h*7.)*(1-h*h*.72) if hm>.5 else min(1.,h*14.)*(1-h*.46); d=(d*prof-bb)/(1-bb)
    if d<=0: return 0.
    e=hol(fein,wx*2.1,wy*2.1,z*.55*hm); d=d-(1-e)*.30*(1-d)*(1.3-h*.5); return d if d>0 else 0.
@nb.njit(parallel=True,fastmath=True)
def rechne(form,kn,fein,B,H,elmax,azm,vs,z0,z1,bed,gr,ext,hm,nah,weit,ns,sa,sm):
    o=np.zeros((H,B,4),np.float32)
    for j in nb.prange(H):
        el=((1-(j+.5)/H)**1.25)*elmax*math.pi/180+.004; se,ce=math.sin(el),math.cos(el)
        for i in range(B):
            az=((i+.5)/B-.5)*2*azm*math.pi/180; dx,dy,dz=math.sin(az)*ce,math.cos(az)*ce,se; Re=6371.
            # gekruemmte Erde: Schicht sinkt zum Horizont
            def_t=lambda h: -Re*se+math.sqrt(Re*Re*se*se+2*Re*h+h*h)
            a,b=def_t(z0),def_t(z1); a=max(a,nah); b=min(b,weit); n=ns if el<.12 or hm<.5 else ns*2//3
            if b<=a: continue
            b=min(b,a+(30. if hm>.5 else 95.)); st=(b-a)/n; T=1.; A=M=U=0.; t=a+st*zufall(i,j,3,9); ca=dx*sa[0]+dy*sa[1]+dz*sa[2]; cm=dx*sm[0]+dy*sm[1]+dz*sm[2]
            hg=lambda c,g: (1-g*g)/(1+g*g-2*g*c)**1.5*.0796
            pa=hg(ca,.72)*.75+hg(ca,-.15)*.35+hg(ca,.94)*.05; pm=hg(cm,.60)*.6+hg(cm,-.2)*.5
            for q in range(n):
                x,y=dx*t,dy*t; z=t*dz+t*t*ce*ce/(2*Re); d=dichte(form,kn,fein,x+vs,y,z,z0,z1,bed,gr,hm)
                if d>.002:
                    la=lm=0.; s=.055 if hm>.5 else .30
                    for w in range(6): la+=dichte(form,kn,fein,x+vs+sa[0]*s*1.7,y+sa[1]*s*1.7,z+sa[2]*s*1.7,z0,z1,bed,gr,hm)*s*1.5; lm+=dichte(form,kn,fein,x+vs+sm[0]*s,y+sm[1]*s,z+sm[2]*s,z0,z1,bed,gr,hm)*s; s*=1.75 if w else 1.5
                    la=math.exp(-la*ext)*.72+math.exp(-la*ext*.22)*.28; lm=math.exp(-lm*ext)*.70+math.exp(-lm*ext*.22)*.30; pu=1-math.exp(-d*ext*.9); h=(z-z0)/(z1-z0); um=.34+.66*h*h; e=math.exp(-d*ext*st); g=T*(1-e)
                    A+=g*la*(pa*3.2*(.35+.65*pu)+.10); M+=g*lm*(pm*3.0*(.35+.65*pu)+.22); U+=g*um; T*=e
                    if T<.01: break
                t+=st
            o[j,i,0]=A; o[j,i,1]=M; o[j,i,2]=U; o[j,i,3]=1-T
    return o
def richt(az,el): az,el=math.radians(az),math.radians(el); return np.array([math.sin(az)*math.cos(el),math.cos(az)*math.cos(el),math.sin(el)])
t0=time.time(); o=rechne(form,kn,fein,B,H,ELMAX,AZ,VS,LA[0],LA[1],LA[2],LA[3],LA[4]*11.,LA[5],LA[6],LA[7],LA[8],richt(-15.,5.5),richt(-58.,46.)); print("Wolken",o.shape,round(time.time()-t0,1),"s",o.reshape(-1,4).max(0).round(2),o.reshape(-1,4).mean(0).round(3),flush=True); np.savez_compressed(ZIEL,o=o.astype(np.float16))
