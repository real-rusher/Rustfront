"""Neuer Schriftzug fuer Orbit: Buchstaben als Fenster auf den Planeten. Links Nacht mit Staedten, rechts Tag, dazwischen brennt die Front."""
import numpy as np, cv2, sys, subprocess, os
from PIL import Image, ImageDraw, ImageFont
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
def ttf(quelle,ziel,**achsen):
    if not os.path.exists(ziel):
        f=TTFont(quelle); f.flavor=None
        if achsen: f=instantiateVariableFont(f,achsen)
        f.save(ziel)
    return ziel
N='fonts/neu/node_modules/'
F={'archivo':ttf(N+'@fontsource-variable/archivo/files/archivo-latin-full-normal.woff2','fonts/ttf/archivo-weit.ttf',wght=900,wdth=125) if os.path.exists(N+'@fontsource-variable/archivo/files/archivo-latin-full-normal.woff2') else None,
 'anybody':ttf(N+'@fontsource-variable/anybody/files/anybody-latin-full-normal.woff2','fonts/ttf/anybody.ttf',wght=900,wdth=130) if os.path.exists(N+'@fontsource-variable/anybody/files/anybody-latin-full-normal.woff2') else None}
for n,p in (('dela','dela-gothic-one/files/dela-gothic-one-latin-400-normal.woff2'),('bowlby','bowlby-one/files/bowlby-one-latin-400-normal.woff2'),('sge','special-gothic-expanded-one/files/special-gothic-expanded-one-latin-400-normal.woff2'),('unb','unbounded/files/unbounded-latin-900-normal.woff2'),('rubik','rubik/files/rubik-latin-900-normal.woff2')): F[n]=ttf(N+'@fontsource/'+p,f'fonts/ttf/{n}.ttf')
def strip(breit):
    d=np.load('planet/karten.npz'); x0,x1,y0,y1=3823,4642,1274,2753; H=round(breit*(y1-y0)/(x1-x0))
    g=lambda k: cv2.resize(d[k][y0*d[k].shape[0]//4096:y1*d[k].shape[0]//4096,x0*d[k].shape[1]//8192:x1*d[k].shape[1]//8192].astype(np.float32),(breit,H),interpolation=cv2.INTER_CUBIC)
    rgb=g('rgb')/255; nm=g('nm')/255*2-1; li=g('licht')/255; fe=g('feuer')/255
    if fe.ndim==3: fe=fe[...,0]
    r=np.random.default_rng(3); fein=cv2.GaussianBlur(r.normal(0,1,(H,breit)).astype(np.float32),(0,0),1.1)*1.6+cv2.GaussianBlur(r.normal(0,1,(H,breit)).astype(np.float32),(0,0),3)*3
    return rgb,nm,li,fe,fein
def maske(font,breit,zeilen=("RUST","FRONT"),luft=.10,eng=-.01):
    """Zeilen auf gleiche Breite setzen; Hoehen gleich, Weite ueber Laufweite und leichte Streckung."""
    z=[]; 
    for t in zeilen:
        fo=ImageFont.truetype(font,600); im=Image.new('L',(6000,1000)); dr=ImageDraw.Draw(im); x=100
        for c in t: dr.text((x,150),c,font=fo,fill=255); x+=dr.textlength(c,font=fo)+600*eng
        a=np.asarray(im); ys,xs=np.nonzero(a>128); z.append(a[ys.min():ys.max()+1,xs.min():xs.max()+1])
    h=min(q.shape[0]*breit/q.shape[1] for q in z); hs=[q.shape[0]*breit/q.shape[1] for q in z]; m=np.mean(hs); ho=[int(round(m*.35+q*.65)) if len(z)>1 else int(q) for q in hs]; l=int(luft*m)
    H=sum(ho)+l*(len(z)-1); M=np.zeros((H,breit),np.float32); y=0
    for q,k in zip(z,ho): M[y:y+k]=cv2.resize(q,(breit,k),interpolation=cv2.INTER_AREA)/255.; y+=k+l
    return M
if __name__=='__main__' and len(sys.argv)<2:
    B=Image.new('RGB',(1500,900),(6,7,10)); x=y=10
    rgb,nm,li,fe,fein=strip(560)
    for n,p in F.items():
        if not p: print(n,'fehlt'); continue
        m=maske(p,560); h=m.shape[0]; a=(np.clip(rgb[300:300+h]*m[...,None],0,1)*255).astype(np.uint8); im=Image.fromarray(a); 
        if x+580>1500: x=10; y+=310
        B.paste(im,(x,y)); ImageDraw.Draw(B).text((x,y+h+4),n,fill=(200,200,200)); x+=600 if x<600 else 600
        if x>1200: x=10; y+=310
    B.save('render/t1.png')
if len(sys.argv)>1:
    B=1160; M=maske(F['sge'],B-24); M=np.pad(M,((12,12),(12,12))); h=M.shape[0]; rgb,nm,li,fe,fein=strip(B); H=rgb.shape[0]; print(B,h,H)
    li=np.maximum(li,0); fe=np.clip(fe,0,None)
    # Tag: tiefe Sonne von rechts, lange Schatten; Relief kraeftig, sonst sieht man es in Buchstabengroesse nicht
    c=np.clip(rgb,0,1)**2.2; s=np.array([.74,.22,.64]); s/=np.linalg.norm(s); n=np.dstack([nm[...,0]*1.15,nm[...,1]*1.15,np.ones(nm.shape[:2])]); n[...,0]+=cv2.Sobel(fein,cv2.CV_32F,1,0)*.010; n[...,1]+=cv2.Sobel(fein,cv2.CV_32F,0,1)*.010; n/=np.linalg.norm(n,axis=2,keepdims=True); l=np.clip(n@s,0,None)
    glut=np.clip(fe*(.55+.9*np.clip(fein*.5+.3,0,1)),0,1); feu=(glut**1.2)[...,None]*np.array([9,2.6,.45])+(cv2.GaussianBlur(glut,(0,0),7)[...,None])*np.array([2.2,.55,.08])
    gr=(c@np.array([.3,.5,.2]))[...,None]; c2=np.clip(gr+(c-gr)*.92,0,1); tag=c2*np.array([1.06,.93,.92])*(l[...,None]*np.array([3.7,3.35,3.0])+np.array([.30,.36,.46]))+feu*.35
    # Nacht: Mondlicht, Staedte mit Dunst
    m_=np.array([-.45,.35,.82]); lm=np.clip(n@(m_/np.linalg.norm(m_)),0,None)[...,None]; stadt=li**1.6*4.2+cv2.GaussianBlur(li,(0,0),3)*1.3+cv2.GaussianBlur(li,(0,0),13)*.9; r=np.random.default_rng(9); p=(r.random((H,B))>.968)*r.random((H,B))**2; p=cv2.GaussianBlur(p.astype(np.float32),(0,0),.8)*5; stadt+=cv2.GaussianBlur(li,(0,0),11)*p[...,None]*5
    nacht=(gr*.75+c*.25)*np.array([.46,.72,1.15])*lm*.40+np.array([.006,.010,.019])+stadt*.8+feu
    film=lambda x:(lambda x:np.clip((x*(2.51*x+.03))/(x*(2.43*x+.59)+.14),0,1)**(1/2.2))(np.maximum(x,0)*.82)
    T,Nn=film(tag),film(nacht)
    for n_,a in (('titel_tag',T),('titel_nacht',Nn)): cv2.imwrite(f'web/bilder/{n_}.webp',(a[...,::-1]*255).astype(np.uint8),[cv2.IMWRITE_WEBP_QUALITY,74])
    # Rand: jede Kante bekommt Sonne von rechts oben und einen Hauch Atmosphaere
    w=cv2.GaussianBlur(M,(0,0),2.2); gx,gy=cv2.Sobel(w,cv2.CV_32F,1,0),cv2.Sobel(w,cv2.CV_32F,0,1); g=np.hypot(gx,gy)+1e-6; ri=np.clip((-gx/g)*.88+(gy/g)*.47,-1,1)      # nach aussen, y nach oben
    inn=cv2.distanceTransform((M>.5).astype(np.uint8),cv2.DIST_L2,5); aus=cv2.distanceTransform((M<=.5).astype(np.uint8),cv2.DIST_L2,5); hell=np.linspace(.42,1,B)[None]
    saum=np.exp(-(inn/2.0)**2)*(M>.02); k=np.clip(ri,0,1)**.8*hell+.24
    A=np.zeros((h,B,4),np.float32); A[...,:3]=np.array([1.,.95,.86]); A[...,3]=np.clip(saum*k,0,1)*M
    inn2=np.exp(-inn/6)*np.clip(ri,0,1)*hell*.28*M; a2=np.clip(inn2,0,1); A[...,:3]=np.where((a2>A[...,3])[...,None],np.array([.70,.84,1.]),A[...,:3]); A[...,3]=np.maximum(A[...,3],a2)
    ri2=cv2.GaussianBlur(np.clip(ri,0,1),(0,0),5); gl=np.exp(-aus/5.)*(ri2*.75*hell+.05)*(1-M)*np.clip((11-aus)/11,0,1); A[...,:3]=np.where((gl>A[...,3])[...,None],np.array([.42,.66,1.]),A[...,:3]); A[...,3]=np.maximum(A[...,3],gl)
    cv2.imwrite('web/bilder/titel_rand.webp',(A[...,[2,1,0,3]]*255).astype(np.uint8),[cv2.IMWRITE_WEBP_QUALITY,90]); Image.fromarray(np.dstack([np.full((h,B,3),255,np.uint8),(M*255).astype(np.uint8)]),'RGBA').save('web/bilder/titel_maske.webp',lossless=True)
    y=np.clip((np.arange(B)/B-.40)/.24,0,1); y=(y*y*(3-2*y))[None,:,None]
    raus=[]
    for o in (150,760,1350):
        q=Nn[o:o+h]*(1-y)+T[o:o+h]*y; q=q*M[...,None]; q=q*(1-A[...,3:])+A[...,:3]*A[...,3:]; raus.append(q)
    q=np.vstack(raus); Image.fromarray((np.clip(q,0,1)*255).astype(np.uint8)).save('render/t1.png')
