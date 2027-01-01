"""Aufruf: foto5.py BxH[@dpr] [k] name "platz/seite|js" [name ...]   Bilder landen in roh/f_<name>.png"""
import sys; sys.path.insert(0,"/home/claude/konzept/web"); from foto import *
g=sys.argv[1]; dpr=float(g.split("@")[1]) if "@" in g else 1; b,h=[int(x) for x in g.split("@")[0].split("x")]; L=sys.argv[2:]; mob=L and L[0]=="k"; L=L[1:] if mob else L
port=8900+(b*7+h)%90; dienst("/home/claude/konzept/l5/web",port)
with sync_playwright() as p:
    br,s=seite(p,b,h,dpr,**(dict(has_touch=True,is_mobile=True) if mob else {})); s.add_init_script("window.__fest=1"); akt=None
    for n,w in zip(L[::2],L[1::2]):
        st,_,js=w.partition("|")
        if akt is None or st!=akt:
            s.goto("about:blank"); s.goto(f"http://127.0.0.1:{port}/index.html#{st}")
            try: s.wait_for_function("window.__l5&&window.__l5.Z.alles||window.__fehler",timeout=200000)
            except Exception as e: print("WARTET",s.evaluate("[window.__fehler,document.querySelector('#lade p').textContent,document.querySelector('#balken i').style.transform]"))
            f=s.evaluate("window.__fehler"); 
            if f: print("FEHLER",f); break
            akt=st
        if js: r=s.evaluate("async()=>{const {Z,N,K_,KU,TA,RF,ST,machen,waehle,los,aendern,seite}=window.__l5,w=ms=>new Promise(r=>setTimeout(r,ms));"+js+"}"); r is not None and print(n,r)
        s.wait_for_timeout(700); s.evaluate("window.__l5.sofort();window.__l5.Z.zeit+=5"); s.wait_for_timeout(2600); s.screenshot(path=f"/home/claude/konzept/l5/roh/f_{n}.png",timeout=180000); f=s.evaluate("window.__fehler"); print(n,"ok" if not f else "FEHLER "+f[:600])
    br.close()
