import sys; sys.path.insert(0,"/home/claude/konzept/web"); from foto import *
dienst("/home/claude/konzept/l5/web",8894)
with sync_playwright() as p:
    br,s=seite(p,1280,720,1); s.add_init_script("window.__fest=1"); s.goto("http://127.0.0.1:8894/index.html#karte"); s.wait_for_function("window.__l5&&window.__l5.Z.alles||window.__fehler",timeout=200000); s.wait_for_timeout(1500); s.evaluate("window.__l5.sofort();window.__l5.Z.zeit+=9")
    s.evaluate("window.__l5.N.seite('runde')"); k=0
    for t in (.0,.25,.5,.75,1):
        s.evaluate(f"(()=>{{const T=window.__l5.TA.karte;T.schubT=.999;Object.defineProperty(T,'schub',{{get(){{return {t}}},set(){{}},configurable:true}});window.__l5.Z.schmutz=true}})()"); s.wait_for_timeout(900); s.screenshot(path=f"/home/claude/konzept/l5/roh/fe{k}.png",clip=dict(x=0,y=0,width=500,height=720),timeout=180000); k+=1
    print(s.evaluate("window.__fehler")); br.close()
