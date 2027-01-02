"""Alles in Browsergroesse bringen: Raumbilder, Tiefen, Masken, Licht, Bauteile, Karten."""
import sys, os, json, glob, base64; sys.path.insert(0,"/home/claude/konzept"); import numpy as np, cv2
from agx import agx
R="/home/claude/konzept/l5/roh/"; W="/home/claude/konzept/l5/web/"; WAS=sys.argv[1:] or ["alles"]; an=lambda n: "alles" in WAS or n in WAS
for d in("raum","teile","karten","bilder","schrift"): os.makedirs(W+d,exist_ok=True)
def webp(p,a,q=88): cv2.imwrite(p,cv2.cvtColor(a,cv2.COLOR_RGBA2BGRA if a.shape[2]==4 else cv2.COLOR_RGB2BGR),[cv2.IMWRITE_WEBP_QUALITY,q])
def lade(n):
    p=R+n+".npy"; v=not os.path.exists(p); p=R+n+"_v.npy" if v else p; return np.load(p).astype(np.float32),v
def fuellen(c,a):
    """Loecher von aussen her zufuellen, damit an den Raendern nie etwas Falsches durchscheint."""
    m=(a>.5).astype(np.float32); y=c*m[...,None]; s=[(y,m)]
    while min(s[-1][1].shape)>4: q,k=s[-1]; g=(max(1,q.shape[1]//2),max(1,q.shape[0]//2)); s.append((cv2.resize(q,g,interpolation=cv2.INTER_AREA),cv2.resize(k,g,interpolation=cv2.INTER_AREA)))
    f=s[-1][0]/np.maximum(s[-1][1],1e-4)[...,None]
    for q,k in reversed(s[:-1]): u=cv2.resize(f,(q.shape[1],q.shape[0]),interpolation=cv2.INTER_LINEAR); w=np.clip(k,0,1)[...,None]; f=np.where(k[...,None]>.02,q/np.maximum(k,1e-3)[...,None],0)*np.minimum(1,w*1.0)+u*(1-np.minimum(1,w))
    return f
masse={}; MIT=("start","karte","term_a","term_b","bank","fenster")      # Blicke, in denen man nach draussen sieht
def ohne_himmel(q):
    """Wo man durchs Fenster schaut, gilt die Tiefe des naechsten Rahmens: sonst zackt die Kante, sobald sich der Kopf bewegt."""
    from scipy.ndimage import distance_transform_edt as dt
    D=q["D"]; L=q["W"]==2
    if L.any(): i=dt(L,return_distances=False,return_indices=True); D=np.where(L,D[i[0],i[1]],D)
    return D
def platte(n):
    a,v=lade(n); al=np.clip(a[...,3],0,1); c=a[...,:3]/np.maximum(al,1e-3)[...,None]; c=np.where(al[...,None]>.02,c,0)
    if n in MIT: c=fuellen(c,np.where(al>.98,1,0))
    s=agx(c,1.25); 
    if v: s=cv2.resize(s,None,fx=1/.3,fy=1/.3,interpolation=cv2.INTER_CUBIC)
    if n in MIT and os.path.exists(R+"maske_"+n+".npy"):      # helle Kruemel an den Fensterstreben glaetten
        g=np.clip(np.load(R+"maske_"+n+".npy").astype(np.float32)[...,1],0,1); g=cv2.resize(g,(s.shape[1],s.shape[0]),interpolation=cv2.INTER_AREA); z=cv2.dilate((g>.03).astype(np.uint8),np.ones((5,5),np.uint8)); z=(z>0)&(g<.985); s=np.clip(s,0,1).astype(np.float32); me=cv2.medianBlur((s*255).astype(np.uint8),9).astype(np.float32)/255; s=np.where(z[...,None],np.minimum(s,me*1.10+.01),s)
    # Tonwertarbeit: Tiefen ein wenig oeffnen, feine Schaerfe
    s=np.clip(s,0,1); s=s+.045*s*(1-s)*4*(1-s); un=cv2.GaussianBlur(s,(0,0),1.1); s=np.clip(s+(s-un)*(.0 if v else .45),0,1)
    m=json.load(open(R+"mass_"+n+".json")); h,b=s.shape[:2]; webp(W+f"raum/{n}_g.webp",(s*255+.5).astype(np.uint8),86); k=1700/b if b>1700 else 1; webp(W+f"raum/{n}_k.webp",(cv2.resize(s,None,fx=k,fy=k,interpolation=cv2.INTER_AREA)*255+.5).astype(np.uint8),84)
    D=ohne_himmel(np.load(R+"tiefe_"+n+".npz")); tief(D,n); m["maske"]=False
    if n in MIT and os.path.exists(R+"maske_"+n+".npy"):
        q=np.clip(np.load(R+"maske_"+n+".npy").astype(np.float32)[...,:3],0,1); 
        if n=="start" or 1: webp(W+f"raum/{n}_m.webp",(cv2.resize(q,(b if b<2400 else 2400,int(h*(1 if b<2400 else 2400/b))),interpolation=cv2.INTER_AREA)*255+.5).astype(np.uint8),94); m["maske"]=True
    m.update(haenger=json.load(open(R+f"haenger_{n}.json"))) if os.path.exists(R+f"haenger_{n}.json") else None; print(n,b,h,"vorschau" if v else "fertig",os.path.getsize(W+f"raum/{n}_g.webp")//1024,"KB",os.path.getsize(W+f"raum/{n}_k.webp")//1024,"KB"); return m
def tief(D,n): d=np.clip(1/np.maximum(D,.26)/4*65535,1,65535).astype(np.uint16); cv2.imwrite(W+f"raum/{n}_t.png",cv2.merge([np.zeros(d.shape,np.uint8),(d&255).astype(np.uint8),(d>>8).astype(np.uint8)]),[cv2.IMWRITE_PNG_COMPRESSION,9])
P=["start","karte","term_a","term_b","funk","bank","schott","fenster"]
if an("raum"):
    for n in P:
        if os.path.exists(R+n+".npy") or os.path.exists(R+n+"_v.npy"): masse[n]=platte(n)
    if os.path.exists(R+"pano.npy") or os.path.exists(R+"pano_v.npy"):
        a,v=lade("pano"); s=np.clip(agx(a[...,:3],1.25),0,1); s=s+.045*s*(1-s)*4*(1-s); g=(3072,1536); s=cv2.resize(s,g,interpolation=cv2.INTER_CUBIC if s.shape[1]<g[0] else cv2.INTER_AREA); webp(W+"raum/pano_g.webp",(np.clip(s,0,1)*255).astype(np.uint8),82); webp(W+"raum/pano_k.webp",(np.clip(cv2.resize(s,(2048,1024),interpolation=cv2.INTER_AREA),0,1)*255).astype(np.uint8),80); tief(np.load(R+"tiefe_pano.npz")["D"],"pano"); pm=os.path.exists(R+"maske_pano.npy"); pm and webp(W+"raum/pano_m.webp",cv2.GaussianBlur(np.load(R+"maske_pano.npy"),(3,3),0),92); masse["pano"]=dict(ort=json.load(open(R+"mass_pano.json"))["ort"],pano=True,maske=pm,f=[0,0,0,0]); print("pano",a.shape,v)
    json.dump(masse,open(R+"masse_raum.json","w"))
if an("licht"):
    L={}
    def umg(n,ziel):
        a,v=lade(n); a=np.minimum(a[...,:3],60); b=cv2.resize(a,(512,256),interpolation=cv2.INTER_AREA); b=cv2.GaussianBlur(np.concatenate([b[:,-64:],b,b[:,:64]],1),(0,0),1.6)[:,64:-64]; mx=float(np.percentile(b,99.95)); webp(W+f"karten/{ziel}.webp",(np.clip(b/mx,0,1)**(1/3)*255+.5).astype(np.uint8),94); return b,mx
    def streu(b):                                        # Licht aus dem Rundbild auf eine Flaeche mit Richtung n
        q=cv2.resize(b,(64,32),interpolation=cv2.INTER_AREA); la=(.5-(np.arange(32)+.5)/32)*np.pi; lo=((np.arange(64)+.5)/64-.5)*2*np.pi; LA,LO=np.meshgrid(la,lo,indexing="ij"); d=np.stack([np.sin(LO)*np.cos(LA),np.cos(LO)*np.cos(LA),np.sin(LA)],-1); w=np.cos(LA)*(np.pi/32)*(2*np.pi/64); k=np.clip(np.einsum("ijk,lmk->ijlm",d,d),0,1); return np.einsum("ijlm,lm,lmc->ijc",k,w,q)/np.pi
    def rest(a,ziel): mx=float(a.max()); cv2.imwrite(W+f"karten/{ziel}.png",cv2.cvtColor((np.sqrt(np.clip(a/mx,0,1))*255+.5).astype(np.uint8),cv2.COLOR_RGB2BGR)); return mx
    if os.path.exists(R+"licht_rest.npy"):
        r=np.load(R+"licht_rest.npy")+np.load(R+"licht_lampe_ind.npy"); r=cv2.GaussianBlur(np.concatenate([r[:,-32:],r,r[:,:32]],1),(0,0),2.2)[:,32:-32]; l=np.load(R+"licht_lampe.npy"); print("lampe max",l.max((0,1)),"rest",r.mean((0,1)),r.max((0,1)))
        # Lampe eichen: E = k cos/d2 am hellsten Punkt
        o=(np.array([-.95,-1.35,4.55])-np.array([0,1.7,1.6]))/1.15; j,i=np.unravel_index(np.argmax(cv2.GaussianBlur(l[...,0],(0,0),3)),l.shape[:2]); la=(.5-(j+.5)/128)*np.pi; lo=((i+.5)/256-.5)*2*np.pi; n=np.array([np.sin(lo)*np.cos(la),np.cos(lo)*np.cos(la),np.sin(la)]); d=o-n; d2=d@d; L["lampe"]=float(cv2.GaussianBlur(l[...,0],(0,0),3)[j,i]*d2/(d@n/np.sqrt(d2)))*1.3225; print("Lampe",L["lampe"],n)
    else: r=np.full((128,256,3),(.10,.08,.06),np.float32); L["lampe"]=14.6*1.0
    gm=rest(r,"rest"); u=[.1]
    if os.path.exists(R+"probe_globus.npy"): b,mx=umg("probe_globus","umg")
    else: b=np.full((256,512,3),.05,np.float32); b[40:90,60:420]=.8; mx=.8; webp(W+"karten/umg.webp",(np.clip(b/mx,0,1)**(1/3)*255).astype(np.uint8),94)
    L["globus"]=[gm,mx]
    if os.path.exists(R+"probe_bank.npy"): b,mx=umg("probe_bank","umgb"); e=streu(b)
    else: webp(W+"karten/umgb.webp",(np.clip(b/mx,0,1)**(1/3)*255).astype(np.uint8),94); e=np.full((32,64,3),(.16,.12,.08),np.float32)
    L["bank"]=[rest(e,"restb"),mx]; json.dump(L,open(R+"masse_licht.json","w")); print(L)
if an("teile"):
    for p in glob.glob(R+"s_*.npy"):
        n=os.path.basename(p)[2:-4]; a=np.load(p).astype(np.float32); al=np.clip(a[...,3:],0,1); c=np.clip(agx(a[...,:3]/np.maximum(al,1e-3),1.32),0,1); c=np.clip(c*1.32,0,1)**.94 if n=="etikett" else c; o=(np.dstack([c,al])*255+.5).astype(np.uint8); webp(W+f"teile/{n}.webp",o,92); print(n,o.shape,os.path.getsize(W+f"teile/{n}.webp")//1024,"KB")
    if os.path.exists(R+"aufriss.npy"): a=np.load(R+"aufriss.npy").astype(np.float32); al=np.clip(a[...,3:],0,1); c=np.clip(agx(a[...,:3]/np.maximum(al,1e-3),1.6),0,1); webp(W+"bilder/aufriss.webp",(np.dstack([c,al])*255+.5).astype(np.uint8),90)
if an("karten"):
    K="/home/claude/konzept/"; a=cv2.imread(K+"render/lageglobus.png")[...,::-1]; h=cv2.imread(K+"render/lagehoehe.png",cv2.IMREAD_UNCHANGED).astype(np.float32)/65535
    for b,k in((8192,"g"),(4096,"k")):
        webp(W+f"karten/lage_{k}.webp",np.ascontiguousarray(cv2.resize(a,(b,b//2),interpolation=cv2.INTER_AREA)),82)
        q=cv2.resize(h,(b,b//2),interpolation=cv2.INTER_AREA); w=2*np.pi/b; la=(.5-(np.arange(b//2)+.5)/(b//2))*np.pi; dx=(np.roll(q,-1,1)-np.roll(q,1,1))/(2*w)/np.maximum(np.cos(la),.1)[:,None]; dy=-(np.roll(q,-1,0)-np.roll(q,1,0))/(2*w); s=.030*1.15; hohl=np.clip(.5+(q-cv2.GaussianBlur(q,(0,0),b/340))*5,0,1); webp(W+f"karten/lagerel_{k}.webp",(np.dstack([np.clip(-dx*s*.5+.5,0,1),np.clip(-dy*s*.5+.5,0,1),hohl])*255).astype(np.uint8),84); print(k,os.path.getsize(W+f"karten/lage_{k}.webp")//1024,os.path.getsize(W+f"karten/lagerel_{k}.webp")//1024,"KB")
    os.system(f"cp {K}web/karten/sektor.png {K}web/karten/id.png {K}web/karten/grenzen.json {K}web/karten/sektoren.json {W}karten/; cp {K}web/bilder/k_*.webp {K}web/bilder/gefecht*.webp {W}bilder/; cp {K}web/schrift/special-elite* {K}web/schrift/special-gothic-expanded* {W}schrift/; cd {K}fonts/node_modules/@fontsource; cp vt323/files/vt323-latin-400-normal.woff2 barlow-condensed/files/barlow-condensed-latin-500-normal.woff2 barlow-condensed/files/barlow-condensed-latin-600-normal.woff2 jost/files/jost-latin-400-normal.woff2 jost/files/jost-latin-500-normal.woff2 jost/files/jost-latin-600-normal.woff2 {W}schrift/")
M={}
for p in("masse_raum.json","masse_licht.json"):
    if os.path.exists(R+p): q=json.load(open(R+p)); M.update(q) if p=="masse_raum.json" else M.update(licht=q)
for p in glob.glob(R+"mass_s_*.json"): M["s_"+os.path.basename(p)[7:-5]]=json.load(open(p))
json.dump(M,open(W+"masse.json","w")); print(sorted(M))
