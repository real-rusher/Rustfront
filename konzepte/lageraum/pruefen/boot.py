import sys; sys.path.insert(0,"/home/claude/konzept/web"); from foto import *
dienst("/home/claude/konzept/l5/web",8895)
with sync_playwright() as p:
    br,s=seite(p,1280,720,1); s.add_init_script("window.__fest=1"); s.goto("http://127.0.0.1:8895/index.html"); s.wait_for_function("window.__l5&&window.__l5.Z.alles||window.__fehler",timeout=200000)
    k=0
    for w in (0,1):
        s.evaluate(f"async()=>{{const {{Z,N}}=window.__l5;Z.v.wand={w};if({w})await new Promise(r=>setTimeout(r,2500));Z.roehre={{an:1,boot:-1,war:true,warte:0}};N.raum('start');N.raum('term');window.__l5.sofort()}}"); s.wait_for_timeout(2500)
        for t in (.10,.55,1.15,1.35,1.9,2.6):
            s.evaluate(f"(()=>{{const R=window.__l5.Z.roehre;R.boot={t}-.10;R.an=Math.min(1,.1+{t}*1.6);R.warte=0;window.__l5.Z.schmutz=true}})()"); s.wait_for_timeout(450); s.screenshot(path=f"/home/claude/konzept/l5/roh/bt{k}.png",timeout=180000); k+=1
    print(s.evaluate("window.__fehler")); br.close()
