"""Laesst die Seite mit festem Takt laufen und haelt Bilder fest. filmen.py BxH platz/seite "js vorher" von bis schritt ziel [spalten] [ausschnitt x0,y0,x1,y1]"""
import sys; sys.path.insert(0,"/home/claude/konzept/web"); from foto import *; from PIL import Image
b,h=[int(x) for x in sys.argv[1].split("x")]; st,js,von,bis,sch,ziel=sys.argv[2],sys.argv[3],float(sys.argv[4]),float(sys.argv[5]),float(sys.argv[6]),sys.argv[7]; sp=int(sys.argv[8]) if len(sys.argv)>8 else 4; aus=[int(x) for x in sys.argv[9].split(",")] if len(sys.argv)>9 else None
port=8600+(b+h)%90; dienst("/home/claude/konzept/l5/web",port); L=[]
with sync_playwright() as p:
    br,s=seite(p,b,h,1); s.add_init_script("window.__fest=1"); s.goto(f"http://127.0.0.1:{port}/index.html#{st}"); s.wait_for_function("window.__l5&&window.__l5.Z.alles||window.__fehler",timeout=200000); s.wait_for_timeout(500)
    s.evaluate("()=>{const {Z,N,K_,KU,TA,RF,ST,machen,waehle,los,aendern,seite,LA}=window.__l5;Z.verloren=true;window.__l5.sofort();Z.zeit+=5;"+js+";}")
    s.evaluate("""async(n)=>{const km=KU.malen,kz=K_.zeigen,lm=LA.malen;KU.malen=()=>{};K_.zeigen=()=>{};LA.malen=()=>{};for(let i=0;i<n;i++){malen(1/60,0);if(i%60==0)await new Promise(r=>setTimeout(r,0))}KU.malen=km;K_.zeigen=kz;LA.malen=lm}""",round(von*60)); t=von
    while t<=bis+1e-6:
        r=s.evaluate("""async(n)=>{const km=KU.malen,kz=K_.zeigen,lm=LA.malen,vm=KU.modellMalen;KU.malen=()=>{};K_.zeigen=()=>{};LA.malen=()=>{};KU.modellMalen=()=>{};for(let i=0;i<n;i++){malen(1/60,0);if(i%30==0)await new Promise(r=>setTimeout(r,0))}KU.malen=km;K_.zeigen=kz;LA.malen=lm;KU.modellMalen=vm;return await new Promise(r=>{const c=document.querySelector('#raum');malen(0,0);r(c.toDataURL('image/jpeg',.92))})}""",max(0,round(sch*60))); import base64,io; im=Image.open(io.BytesIO(base64.b64decode(r.split(",")[1]))).convert("RGB"); L.append(im.crop(aus) if aus else im); t+=sch
    print("fehler",s.evaluate("window.__fehler")); br.close()
w,hh=L[0].size; z=(len(L)+sp-1)//sp; C=Image.new("RGB",(sp*(w+4),z*(hh+4)))
for i,im in enumerate(L): C.paste(im,((i%sp)*(w+4),(i//sp)*(hh+4)))
C.save(ziel); print(C.size,len(L))
