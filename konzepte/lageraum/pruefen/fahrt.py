"""Bilder waehrend der Kamerafahrt: fahrt.py BxH von nach t1,t2,..."""
import sys; sys.path.insert(0,"/home/claude/konzept/web"); from foto import *
b,h=[int(x) for x in sys.argv[1].split("x")]; a,z=sys.argv[2:4]; T=[float(x) for x in sys.argv[4].split(",")]; dienst("/home/claude/konzept/l5/web",8898)
with sync_playwright() as p:
    br,s=seite(p,b,h,1); s.add_init_script("window.__fest=1"); s.goto("http://127.0.0.1:8898/index.html"); s.wait_for_function("window.__l5&&window.__l5.Z.alles||window.__fehler",timeout=200000); print(s.evaluate("window.__fehler"))
    s.evaluate(f"(()=>{{const l=window.__l5;l.Z.zeit=9;l.Z.roehre={{an:1,boot:-1,war:true}};l.N.raum('{a}');l.sofort()}})()"); s.wait_for_timeout(1500)
    for t in T:
        s.evaluate(f"(()=>{{const {{Z,N}}=window.__l5;if(Z.platz!=='{z}'){{Z.halt=0;N.raum('{z}')}}Z.dauer=1e6;Z.t={t}}})()"); s.wait_for_timeout(2200); s.screenshot(path=f"/home/claude/konzept/l5/roh/w_{z}_{t}.png",timeout=180000)
    print(s.evaluate("window.__fehler")); br.close()
