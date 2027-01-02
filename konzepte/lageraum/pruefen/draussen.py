"""Nur das Land vor dem Fenster, ohne Raum. draussen.py <ziel.png> "sek=11,tag=0,vor=0,t=6,tempo=0" ["..."] [B=1600 H=470] [f=-.9,.9,-.10,.43]
   sek Sektor, tag 0 Abend 1 Nacht 2 Sturm 3 Mittag, vor wie weit gelaufen, t wie lange das Leben vorher laeuft"""
import sys,base64,io,time; sys.path.insert(0,"/home/claude/konzept/web"); from foto import *; from PIL import Image
ziel=sys.argv[1]; F=[]; o=dict(B=1600,H=470,f="-.9,.9,-.10,.43",sp=1,js="",k=0)
for a in sys.argv[2:]:
    if a.split("=")[0] in("B","H","sp","k"): n,v=a.split("=",1); o[n]=int(v)
    elif a[:2]=="f=": o["f"]=a[2:]
    elif a[:3]=="js=": o["js"]=a[3:]
    else: F.append({k:float(v) for k,v in(q.split("=") for q in a.split(","))})
port=8700+hash(ziel)%90; dienst("/home/claude/konzept/l5/web",port); L=[]
with sync_playwright() as p:
    br,s=seite(p,o["B"],o["H"],1); s.add_init_script("window.__fest=1;window.__still=1"); s.goto(f"http://127.0.0.1:{port}/index.html#start"); s.wait_for_function("window.__l5||window.__fehler",timeout=200000); s.evaluate("window.__l5&&(window.__l5.Z.verloren=true)")
    for q in F:
        t0=time.time()
        try: r=s.evaluate("""async([q,f,js,klein])=>{const {Z,K_,LA,KU,RF}=window.__l5,K=K_; const fe=window.__fehler; if(fe) return fe; K.fenster=()=>[[0,0,K.c.width,K.c.height]]; K.tag=q.tag||0; K.hell=1; LA.tag=K.tag; if(klein)LA.klein=true; const B=LA.buehne(q.sek||11); if(LA.B!==B) LA.aufbauen(B); await LA.himmelHolen(B.hi); LA.leben.neu(true); LA.dicht=q.dicht||0; LA.vor=q.vor||0; const re={sek:B.sek,ziel:0,rest:0,anteil:0,tempo:q.tempo||0,gang:0}; if(js) eval(js); K.groesse(1); K.kamera([0,2.2,1.72],[[1,0,0],[0,0,1],[0,-1,0]],f); LA.ax=LA.achsen(); LA.re=[1,0,0]; LA.ho=[0,0,1]; const w={x:0,z:0,roll:0,nick:0,gier:q.gier||0,vor:0}; for(let i=0;i<(q.t??6)*30;i++){ const v=LA.vor; LA.schritt(1/30,re,w); LA.vor=q.vor||0; LA.E[1]=LA.vor; } LA.gier=0; LA.lage=[q.gier||0,LAND_H,0]; K.anfang(); const a=performance.now(); LA.malen(); K.g.finish(); const px=new Uint8Array(4); K.g.readPixels(0,0,1,1,K.g.RGBA,K.g.UNSIGNED_BYTE,px); const d=performance.now()-a; K.anfang(); LA.malen(); return [K.c.toDataURL('image/png'),Math.round(d),K.g.getError()]}""",[q,[float(x) for x in o["f"].split(",")],o["js"],o["k"]])
        except Exception as e: print("FEHLER",str(e)[:700]); break
        if isinstance(r,str): print("FEHLER",r[:900]); break
        print(q,r[1],"ms, GL",r[2],round(time.time()-t0,1),"s",s.evaluate("window.__fehler")); L.append(Image.open(io.BytesIO(base64.b64decode(r[0].split(",")[1]))).convert("RGB"))
    br.close()
if L:
    w,h=L[0].size; sp=o["sp"]; z=(len(L)+sp-1)//sp; C=Image.new("RGB",(sp*(w+4)-4,z*(h+4)-4)); [C.paste(im,((i%sp)*(w+4),(i//sp)*(h+4))) for i,im in enumerate(L)]; C.save(ziel); print(C.size)
