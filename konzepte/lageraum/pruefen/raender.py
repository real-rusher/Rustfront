"""Schaut beim staerksten Stoss irgendwo Leere ueber den Bildrand? Leere wird rosa gemalt, gezaehlt werden die aeussersten drei Zeilen und Spalten. raender.py"""
import sys; sys.path.insert(0,"/home/claude/konzept/web"); from foto import *; dienst("/home/claude/konzept/l5/web",8937)
with sync_playwright() as p:
    for b,h in((1600,900),(2150,900),(1024,768),(768,1024),(390,844),(844,390)):
        br,s=seite(p,b,h,1); s.add_init_script("window.__fest=1;window.__still=1;window.__ohneland=1"); s.goto("http://127.0.0.1:8937/index.html#start"); s.wait_for_function("window.__l5&&window.__l5.Z.alles||window.__fehler",timeout=200000); s.wait_for_timeout(300)
        s.evaluate("()=>{const g=K_.g,f=g.clearColor.bind(g);g.clearColor=()=>f(1,0,1,1);K_.film=()=>{};K_.toenen=()=>{}}"); A=[]
        for pl in("start","karte","term","funk","bank","schott","fenster"):
            if pl=="fenster": s.evaluate("()=>{const {Z,N}=window.__l5;N.raum('start');window.__l5.sofort();malen(.001,0);N.fenster()}"); s.wait_for_function("window.__l5.Z.fahrt==='fenster'",timeout=60000); s.evaluate("window.__l5.sofort()")
            elif pl!="start": s.evaluate("(pl)=>{const {N}=window.__l5;N.raum(pl);window.__l5.sofort()}",pl)
            r=s.evaluate("""()=>{const g=K_.g,z=(x,y,w,h)=>{const a=new Uint8Array(w*h*4);g.readPixels(x,y,w,h,g.RGBA,g.UNSIGNED_BYTE,a);let n=0;for(let i=0;i<a.length;i+=4)if(a[i]>200&&a[i+1]<60&&a[i+2]>200)n++;return n},W=K_.c.width,H=K_.c.height,o=[];const sw=WU.schritt;let art=0;for(const f of [[0,0,0,0,0],[-.028,-.048,.0080,.0115,.004],[.028,-.048,.0080,-.0115,-.004],[.014,.006,-.006,-.006,.004]]){WU.schritt=()=>{WU.neu=[];WU.kamera=f;WU.armX=WU.armY=WU.armD=0};malen(.001,0);o.push(z(0,H-3,W,3)+z(0,0,W,3)+z(0,0,3,H)+z(W-3,0,3,H))}WU.schritt=sw;return o}"""); A.append((pl,r))
        print(b,h,A,s.evaluate("window.__fehler"),flush=True); br.close()
