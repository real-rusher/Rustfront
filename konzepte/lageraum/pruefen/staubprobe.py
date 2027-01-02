"""Nur der Staub, ohne Marsch: staubprobe.py BxH platz ziel.png "fugen,..." "zeiten" spalten ausschnitt [land] [dpr] [tag] [k]"""
import sys,base64,io; sys.path.insert(0,"/home/claude/konzept/web"); from foto import *; from PIL import Image
b,h=[int(x) for x in sys.argv[1].split("x")]; st,ziel=sys.argv[2:4]; F=[int(x) for x in sys.argv[4].split(",")]; Zt=[float(x) for x in sys.argv[5].split(",")]; sp=int(sys.argv[6]); aus=[int(x) for x in sys.argv[7].split(",")] if sys.argv[7]!="-" else None; land=len(sys.argv)>8 and sys.argv[8]=="1"; dpr=float(sys.argv[9]) if len(sys.argv)>9 else 1; tag=int(sys.argv[10]) if len(sys.argv)>10 else 0; k=float(sys.argv[11]) if len(sys.argv)>11 else 1.2
port=8300+(b+h+len(F))%90; dienst("/home/claude/konzept/l5/web",port); L=[]
with sync_playwright() as p:
    br,s=seite(p,b,h,dpr); s.add_init_script("window.__fest=1;{let x=%d;Math.random=()=>{x=(x*16807)%%2147483647;return x/2147483647}}"%4711 + ("" if land else ";window.__ohneland=1")); s.goto(f"http://127.0.0.1:{port}/index.html#{st}"); s.wait_for_function("window.__l5&&window.__l5.Z.alles||window.__fehler",timeout=200000); s.wait_for_timeout(500)
    s.evaluate("([tag,F,k])=>{const {Z}=window.__l5;Z.verloren=true;window.__l5.sofort();Z.zeit+=5;Z.v.tag=tag;const lm=LA.malen;LA.malen=()=>{};for(let i=0;i<60;i++)malen(1/20,0);LA.malen=lm;SR.von=SR.N;SR.zu=-1;const t=WU.t;F.forEach(i=>SR.fuge(FUGEN[i],k,t));const g=SR.g;g.bindBuffer(g.ARRAY_BUFFER,SR.b);g.bufferSubData(g.ARRAY_BUFFER,0,SR.D)}",[tag,F,k]); t=0
    for z in Zt:
        r=s.evaluate("(d)=>{const lm=LA.malen;malen(d,0);return document.querySelector('#raum').toDataURL('image/jpeg',.94)}",z-t); t=z; im=Image.open(io.BytesIO(base64.b64decode(r.split(",")[1]))).convert("RGB"); L.append(im.crop([int(v*dpr) for v in aus]) if aus else im)
    print("fehler",s.evaluate("window.__fehler")); br.close()
w,hh=L[0].size; z=(len(L)+sp-1)//sp; C=Image.new("RGB",(sp*(w+4),z*(hh+4)))
for i,im in enumerate(L): C.paste(im,((i%sp)*(w+4),(i//sp)*(hh+4)))
C.save(ziel); print(C.size,len(L))
