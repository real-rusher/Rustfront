"""Wer steht wo? In jedem Sektor ein fester Platz fuer den Mech und drei fuer Fahrzeuge, so dass er nie auf einem steht.
   Abstaende in Grad auf der Kugel. Ergebnis: plaetze je Sektor als Versatz zur Sektormitte."""
import json,re,math,numpy as np,cv2
S={i:(lo,la) for i,k,lo,la in json.load(open("web/karten/sektoren.json"))}; I=cv2.imread("web/karten/id.png",cv2.IMREAD_UNCHANGED); N=dict((int(a),b) for a,b in re.findall(r'(\d+):"([^"]+)"',re.search(r"const NAMEN = \{(.*?)\}",open("web/welt5.js").read()).group(1))); A=sorted(N); S.setdefault(63,(0,88)); A=[a for a in A if a!=63]
def im(lo,la): return I[np.clip(((.5-la/180)*1024).astype(int),0,1023),((lo/360+.5)*2048).astype(int)%2048]
g=np.arange(-11,11.01,.5); DX,DY=np.meshgrid(g,g); DX,DY=DX.ravel(),DY.ravel(); K={}
for a in A:
    lo,la=S[a]; c=max(.35,math.cos(math.radians(la))); LA=np.clip(la+DY,-85,85); LO=lo+DX/c; drin=im(LO,LA)==a; rand=np.full(len(DX),9.)
    for r in np.arange(.5,4.6,.5):                               # Abstand zur Grenze oder zum Wasser
        for w in np.arange(0,2*math.pi,.5): aus=im(LO+r*math.cos(w)/c,np.clip(LA+r*math.sin(w),-89,89))!=a; rand=np.where(aus,np.minimum(rand,r),rand)
    K[a]=dict(drin=drin,rand=rand,hw=len(N[a])*.50+.4,LO=LO,LA=LA)
def rel(a,b):                                                     # Mitte von b, gesehen von a, in Grad auf der Flaeche
    (x,y),(u,v)=S[a],S[b]; d=(u-x+540)%360-180; return d*math.cos(math.radians((y+v)/2)),v-y
NB={a:[b for b in A if b!=a and math.hypot(*rel(a,b))<32] for a in A}
M={a:np.array([-3.,2.4]) for a in A}; V={a:[np.array([-4.6,-4.6]),np.array([4.6,-4.6]),np.array([0.,-8.5])] for a in A}; FL=np.array([3.6,4.6])
def box(dx,dy,hw,hh): return np.hypot(np.maximum(np.abs(dx)-hw,0),np.maximum(np.abs(dy)-hh,0))
def frei(ux,uy): return np.sqrt((ux/7.6)**2+np.where(uy>0,uy/8.6,uy/7.0)**2)      # Fahrzeug minus Mech; ab 1 steht es frei
def ueber(x,y,A_,ox,oy,B_):
    """Ueberdeckte Flaeche zweier Rechtecke auf dem Schirm: A_ um (x,y), B_ um (ox,oy); je (links, rechts, unten, oben)."""
    return np.maximum(0,np.minimum(x+A_[1],ox+B_[1])-np.maximum(x+A_[0],ox+B_[0]))*np.maximum(0,np.minimum(y+A_[3],oy+B_[3])-np.maximum(y+A_[2],oy+B_[2]))
SM,SV,SF=(-2.9,2.9,-1.3,8.6),(-3.9,3.9,-2.9,4.8),(-.4,5.6,0.,6.0)          # so viel verdecken Mech, Fahrzeug und Fahne ueber ihrem Fusspunkt
def schild(b): h=K[b]["hw"]; return (-h,h,-1.0,1.0)
def kosten_m(a):
    k=K[a]; c=np.where(k["drin"],0,60.)+np.maximum(0,2.6-k["rand"])*6+.10*np.hypot(DX+2.6,DY-3.0)
    for b in [a]+NB[a]:
        ox,oy=(0,0) if a==b else rel(a,b); c=c+ueber(DX,DY,SM,ox,oy,schild(b))*(1.6 if a==b else .8)+ueber(DX,DY,(-1.6,1.6,-1.,1.),ox+FL[0],oy+FL[1],SF)*.9+ueber(DX,DY,SM,ox+FL[0],oy+FL[1],SF)*.10
        for v in V[b]: c=c+np.maximum(0,1.05-frei(ox+v[0]-DX,oy+v[1]-DY))*90+ueber(DX,DY,SM,ox+v[0],oy+v[1],SV)*.14
        if b!=a: c=c+ueber(DX,DY,SM,ox+M[b][0],oy+M[b][1],SM)*.05
    return c
def kosten_v(a,i):
    k=K[a]; c=np.where(k["drin"],0,45.)+np.maximum(0,2.9-k["rand"])*3.5+.07*np.hypot(DX,DY)*(1+i*.4); g=(1,1,.55)[i]
    for b in [a]+NB[a]:
        ox,oy=(0,0) if a==b else rel(a,b); c=c+np.maximum(0,1.05-frei(DX-ox-M[b][0],DY-oy-M[b][1]))*90+ueber(DX,DY,SV,ox+M[b][0],oy+M[b][1],SM)*.14+ueber(DX,DY,SV,ox,oy,schild(b))*(1.5 if a==b else 1.0)*g+ueber(DX,DY,SV,ox+FL[0],oy+FL[1],SF)*.16
        for j,v in enumerate(V[b]):
            if b==a and j==i: continue
            c=c+ueber(DX,DY,SV,ox+v[0],oy+v[1],SV)*(.55 if j<2 and i<2 else .28)
    return c
rng=np.random.default_rng(3)
for r in range(14):
    for a in rng.permutation(A):
        a=int(a); c=kosten_m(a); M[a]=np.array([DX[c.argmin()],DY[c.argmin()]])
        for i in range(3): c=kosten_v(a,i); V[a][i]=np.array([DX[c.argmin()],DY[c.argmin()]])
verd=[(N[a],i,round(float(ueber(V[a][i][0],V[a][i][1],SV,0,0,schild(a))),1)) for a in A for i in range(2)]; print("Namen verdeckt von Fahrzeugen:",[v for v in verd if v[2]>1.5]); print("vom Mech:",[(N[a],round(float(ueber(M[a][0],M[a][1],SM,0,0,schild(a))),1)) for a in A if ueber(M[a][0],M[a][1],SM,0,0,schild(a))>1.]); eng=1e9; schlecht=[]; nah=[]
for a in A:
    for b in [a]+NB[a]:
        ox,oy=(0,0) if a==b else rel(a,b)
        for i,v in enumerate(V[b]): f=float(frei(ox+v[0]-M[a][0],oy+v[1]-M[a][1])); eng=min(eng,f); nah.append(math.hypot(ox+v[0]-M[a][0],oy+v[1]-M[a][1])); f<1 and schlecht.append((N[a],N[b],i,round(f,2)))
print("kleinster Abstand Mech zu Fahrzeug:",round(min(nah),1),"Grad, Mass",round(eng,2),"zu eng:",schlecht[:12]); print("ausserhalb:",[N[a] for a in A if im(np.array([S[a][0]+M[a][0]/math.cos(math.radians(S[a][1]))]),np.array([S[a][1]+M[a][1]]))[0]!=a])
aus=[(N[a],i) for a in A for i,v in enumerate(V[a]) if im(np.array([S[a][0]+v[0]/max(.35,math.cos(math.radians(S[a][1])))]),np.array([S[a][1]+v[1]]))[0]!=a]; print("Fahrzeugplaetze ausserhalb:",aus)
f=lambda x: ("%g"%round(float(x),1)); open("roh/plaetze.js","w").write("{"+",".join("%d:[%s]"%(a,",".join(f(x) for x in [*M[a],*V[a][0],*V[a][1],*V[a][2]])) for a in A)+"}"); print(open("roh/plaetze.js").read()[:300])
