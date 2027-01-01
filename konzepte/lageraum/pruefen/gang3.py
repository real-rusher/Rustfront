import sys; sys.path.insert(0,"/home/claude/konzept/web"); from foto import *
dienst("/home/claude/konzept/l5/web",8894)
with sync_playwright() as p:
    br,s=seite(p,1000,620,1.6); s.add_init_script("window.__fest=1"); s.goto("http://127.0.0.1:8894/index.html"); s.wait_for_function("window.__l5&&window.__l5.Z.alles||window.__fehler",timeout=200000); s.wait_for_timeout(800)
    s.evaluate("(()=>{const l=window.__l5;l.Z.zeit=9;l.N.raum('karte');l.sofort();l.RF.waehle(11);l.machen(true);l.RF.marsch(11);l.N.folgen()})()"); s.wait_for_timeout(6000)
    for k in range(6):
        s.evaluate(f"(()=>{{const l=window.__l5,M=l.RF.MECH;M.bei=(M.weg.length-1)*{[.14,.14,.14,.14,.4,.75][k]};l.Z.blick.z=.34;if(l.KU.mech){{l.KU.mech.gang={k}*Math.PI/3;l.KU.mech.tempo=1}}}})()"); s.wait_for_timeout(250 if k<4 else 4000)
        s.evaluate(f"(()=>{{const l=window.__l5;l.KU.mech.gang={k}*Math.PI/3}})()"); s.wait_for_timeout(120)
        s.screenshot(path=f"/home/claude/konzept/l5/roh/gb{k}.png",timeout=180000)
    print(s.evaluate("JSON.stringify([window.__fehler,window.__l5.Z.blick])")); br.close()
