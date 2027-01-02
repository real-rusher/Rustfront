"""Welche Fugen kommen an welchem Platz und in welchem Format in Frage? rieselplan.py"""
import sys; sys.path.insert(0,"/home/claude/konzept/web"); from foto import *
dienst("/home/claude/konzept/l5/web",8935)
with sync_playwright() as p:
    for b,h in((1600,900),(844,390),(390,844),(768,1024),(2150,900)):
        br,s=seite(p,b,h,1); s.add_init_script("window.__fest=1;window.__still=1;window.__ohneland=1"); s.goto("http://127.0.0.1:8935/index.html#start"); s.wait_for_function("window.__l5&&window.__l5.Z.alles||window.__fehler",timeout=200000); s.wait_for_timeout(300)
        for pl in("start","karte","term","funk","bank","schott"):
            r=s.evaluate("""(pl)=>{const {Z,N}=window.__l5;Z.fahrt=0;if(pl!=="start")N.raum(pl);window.__l5.sofort();malen(0.001,0);malen(0.001,0);return FUGEN.map((f,i)=>{const r=rieselt(f);return r?i+(r[0]<f[2]?"*"+r[0].toFixed(1):""):null}).filter(x=>x!==null)}""",pl); print(b,h,pl,len(r),r,flush=True)
        s.evaluate("()=>{const {Z,N}=window.__l5;N.raum('start');window.__l5.sofort();malen(.001,0);N.fenster()}"); s.wait_for_function("window.__l5.Z.fahrt==='fenster'",timeout=60000); r=s.evaluate("""()=>{const {Z,N}=window.__l5;window.__l5.sofort();malen(0.001,0);malen(.001,0);return [Z.fahrt,FUGEN.map((f,i)=>{const r=rieselt(f);return r?i+(r[0]<f[2]?"*"+r[0].toFixed(1):""):null}).filter(x=>x!==null)]}"""); print(b,h,"fenster",r,s.evaluate("window.__fehler"),flush=True); br.close()
