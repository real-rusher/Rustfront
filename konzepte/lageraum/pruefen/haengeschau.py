"""Was haengt, ueber einen ganzen Gang: haengeschau.py ziel.png ausschnitt(x0,y0,x1,y1) von schritt anzahl spalten dpr [gestell]"""
import sys,base64,io; sys.path.insert(0,"/home/claude/konzept/web"); from foto import *; from PIL import Image
ziel=sys.argv[1]; aus=[int(x) for x in sys.argv[2].split(",")]; von,sch=float(sys.argv[3]),float(sys.argv[4]); n,sp=int(sys.argv[5]),int(sys.argv[6]); dpr=float(sys.argv[7]); g=int(sys.argv[8]) if len(sys.argv)>8 else 0
dienst("/home/claude/konzept/l5/web",8938); L=[]
with sync_playwright() as p:
    br,s=seite(p,1600,900,dpr); s.add_init_script("window.__fest=1;window.__ohneland=1"); s.goto("http://127.0.0.1:8938/index.html#start"); s.wait_for_function("window.__l5&&window.__l5.Z.alles||window.__fehler",timeout=200000); s.wait_for_timeout(500)
    s.evaluate("(g)=>{const {Z,RF}=window.__l5;Z.verloren=true;window.__l5.sofort();Z.zeit+=5;RF.MECH.gestell=g;RF.marsch(11)||RF.marsch(9);SR.tritt=()=>{}}",g)
    lauf="async(n)=>{const km=KU.malen,kz=K_.zeigen,kh=K_.haengen;KU.malen=()=>{};K_.zeigen=()=>{};K_.haengen=()=>{};for(let i=0;i<n;i++){malen(1/60,0);if(i%60==0)await new Promise(r=>setTimeout(r,0))}KU.malen=km;K_.zeigen=kz;K_.haengen=kh}"
    s.evaluate(lauf,round(von*60))
    for i in range(n):
        r=s.evaluate("()=>{malen(0,0);return [document.querySelector('#raum').toDataURL('image/png'),Z.gang/Math.PI%2,WU.haengen('fahne')[0],WU.haengen('kette_r')[0]]}"); im=Image.open(io.BytesIO(base64.b64decode(r[0].split(",")[1]))).convert("RGB"); L.append(im.crop([int(v*dpr) for v in aus])); print([round(x,3) for x in r[1:]]); s.evaluate(lauf,round(sch*60))
    print("fehler",s.evaluate("window.__fehler")); br.close()
w,h=L[0].size; z=(n+sp-1)//sp; C=Image.new("RGB",(sp*(w+4),z*(h+4))); [C.paste(im,((i%sp)*(w+4),(i//sp)*(h+4))) for i,im in enumerate(L)]; C.save(ziel); print(C.size)
