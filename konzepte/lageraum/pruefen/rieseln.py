"""Staub nach einem schweren Tritt: haelt Bilder in festen Abstaenden nach dem Aufsetzen fest.
   rieseln.py BxH platz ziel.png "js vorher" [zeiten] [spalten] [ausschnitt x0,y0,x1,y1] [land 0|1] [dpr] [tag]"""
import sys,base64,io; sys.path.insert(0,"/home/claude/konzept/web"); from foto import *; from PIL import Image
b,h=[int(x) for x in sys.argv[1].split("x")]; st,ziel,js=sys.argv[2:5]; Zt=[float(x) for x in (sys.argv[5] if len(sys.argv)>5 else "-.1,.05,.15,.3,.5,.75,1.05,1.5").split(",")]; sp=int(sys.argv[6]) if len(sys.argv)>6 else 2; aus=[int(x) for x in sys.argv[7].split(",")] if len(sys.argv)>7 and sys.argv[7] not in("","-") else None; land=len(sys.argv)>8 and sys.argv[8]=="1"; dpr=float(sys.argv[9]) if len(sys.argv)>9 else 1
port=8400+(b+h+len(js))%90; dienst("/home/claude/konzept/l5/web",port); L=[]
AUS="const km=KU.malen,kz=K_.zeigen,lm=LA.malen,vm=KU.modellMalen;KU.malen=()=>{};K_.zeigen=()=>{};LA.malen=()=>{};KU.modellMalen=()=>{};"; EIN="KU.malen=km;K_.zeigen=kz;LA.malen=lm;KU.modellMalen=vm;"
with sync_playwright() as p:
    br,s=seite(p,b,h,dpr); s.add_init_script("window.__fest=1;{let x=%d;Math.random=()=>{x=(x*16807)%%2147483647;return x/2147483647}}"%(4711 if len(sys.argv)<11 else int(sys.argv[10])) + ("" if land else ";window.__ohneland=1")); s.goto(f"http://127.0.0.1:{port}/index.html#{st}"); s.wait_for_function("window.__l5&&window.__l5.Z.alles||window.__fehler",timeout=200000); s.wait_for_timeout(500)
    s.evaluate("()=>{const {Z,N,K_,KU,TA,RF,ST,machen,waehle,los,aendern,seite,LA}=window.__l5;Z.verloren=true;window.__l5.sofort();Z.zeit+=5;"+js+";}")
    r=s.evaluate("async()=>{"+AUS+"const E=[];let i=0;for(;i<60*12;i++){malen(1/60,0);for(const q of WU.neu)if(q.s)E.push([+(i/60).toFixed(2),q.s,+q.k.toFixed(2),q.tief]);if(i%60==0)await new Promise(r=>setTimeout(r,0));if(i>(window.__ab||240)&&TIEFER[(WU.nr+1)%TIEFER.length]){const u=Z.gang/Math.PI,rest=(Math.ceil(u)-u)*GANGART[RF.MECH.gestell].takt/2;if(rest<.13)break}}"+EIN+"return E}"); print("Tritte bisher",r[-6:]); t=-.12
    for z in Zt:
        n=max(0,round((z-t)*60)); t+=n/60
        r=s.evaluate("async(n)=>{"+AUS+"let e=null;for(let i=0;i<n;i++){malen(1/60,0);for(const q of WU.neu)if(q.s)e=[q.s,+q.k.toFixed(2),q.tief]}"+EIN+"malen(0,0);return [document.querySelector('#raum').toDataURL('image/jpeg',.93),e]}",n); im=Image.open(io.BytesIO(base64.b64decode(r[0].split(",")[1]))).convert("RGB"); L.append(im.crop(aus) if aus else im); r[1] and print("Tritt vor Bild",z,r[1])
    print("fehler",s.evaluate("window.__fehler")); br.close()
w,hh=L[0].size; z=(len(L)+sp-1)//sp; C=Image.new("RGB",(sp*(w+4),z*(hh+4)))
for i,im in enumerate(L): C.paste(im,((i%sp)*(w+4),(i//sp)*(hh+4)))
C.save(ziel); print(C.size,len(L))
