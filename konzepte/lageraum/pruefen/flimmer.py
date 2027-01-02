"""Marsch Bild fuer Bild: nimmt n Bilder im Abstand von 1/60 s auf und misst im Ausschnitt Helligkeit, Lage und Verformung.
   flimmer.py BxH platz "js vorher" von n ziel.npz x0,y0,x1,y1 [js je Bild]"""
import sys,base64,io,numpy as np; sys.path.insert(0,"/home/claude/konzept/web"); from foto import *; from PIL import Image
b,h=[int(x) for x in sys.argv[1].split("x")]; st,js,von,n,ziel=sys.argv[2],sys.argv[3],float(sys.argv[4]),int(sys.argv[5]),sys.argv[6]; A=[int(x) for x in sys.argv[7].split(",")]; je=sys.argv[8] if len(sys.argv)>8 else ""
port=8500+(b+h+len(js))%90; dienst("/home/claude/konzept/l5/web",port); L=[]; W=[]
with sync_playwright() as p:
    br,s=seite(p,b,h,1); s.add_init_script("window.__fest=1;window.__ohneland=1"); s.goto(f"http://127.0.0.1:{port}/index.html#{st}"); s.wait_for_function("window.__l5&&window.__l5.Z.alles||window.__fehler",timeout=200000); s.wait_for_timeout(500)
    s.evaluate("()=>{const {Z,N,K_,KU,TA,RF,ST,machen,waehle,los,aendern,seite,LA}=window.__l5;Z.verloren=true;window.__l5.sofort();Z.zeit+=5;"+js+";}")
    s.evaluate("""async(n)=>{const km=KU.malen,kz=K_.zeigen;KU.malen=()=>{};K_.zeigen=()=>{};for(let i=0;i<n;i++){malen(1/60,0);if(i%60==0)await new Promise(r=>setTimeout(r,0))}KU.malen=km;K_.zeigen=kz;}""",round(von*60))
    for i in range(n):
        r=s.evaluate("([a,je])=>{if(je)eval(je);malen(1/60,0);const c=document.querySelector('#raum'),d=document.createElement('canvas');d.width=a[2]-a[0];d.height=a[3]-a[1];d.getContext('2d').drawImage(c,a[0],a[1],d.width,d.height,0,0,d.width,d.height);return [d.toDataURL('image/png'),Z.gang,Z.tempo,WU.kamera,WU.neu.map(q=>q.k||0),K_.hell]}",[A,je]); L.append(np.array(Image.open(io.BytesIO(base64.b64decode(r[0].split(",")[1]))).convert("RGB"))); W.append([r[1],r[2],*r[3],max(r[4]) if r[4] else 0,r[5]])
    print("fehler",s.evaluate("window.__fehler")); br.close()
np.savez_compressed(ziel,B=np.stack(L),W=np.array(W)); print(np.stack(L).shape)
