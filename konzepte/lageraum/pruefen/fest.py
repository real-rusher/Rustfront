"""Prueft: 1. nichts springt, wenn man die Auswahl wechselt  2. Klicks, Tasten, Rad, Ziehen"""
import sys; sys.path.insert(0,"/home/claude/konzept/web"); from foto import *
dienst("/home/claude/konzept/l5/web",8899)
with sync_playwright() as p:
    br,s=seite(p,1280,720,1); s.add_init_script("window.__fest=1;window.__ohneland=1"); s.goto("http://127.0.0.1:8899/index.html"); s.wait_for_function("window.__l5&&window.__l5.Z.alles||window.__fehler",timeout=200000)
    r=s.evaluate("""async()=>{const {Z,N,TA,ST,waehle,seite,machen}=window.__l5,w=()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r))),aus=[];Z.roehre={an:1,boot:-1,war:true};
      const L=[['start'],['karte'],['karte','runde'],['karte','bericht'],['karte','uebung'],['karte','teams'],['karte','mech'],['funk'],['funk','lobby'],['funk','beitreten'],['funk','freunde'],['term'],['term','einst'],['term','anmelden'],['term','kino'],['term','musik'],['term','tasten'],['term','pause'],['bank'],['bank','mechbau'],['bank','shop'],['bank','kosmetik'],['bank','coins'],['schott']];
      for(const [p,q] of L){N.raum(p,q);window.__l5.sofort();await w();await w();const T=TA[p],bild=()=>JSON.stringify(T.hits.map(h=>[Math.round(h.x*10),Math.round(h.y*10),Math.round(h.w*10),Math.round(h.h*10),h.i])),a=bild(),n=seite().p.z.length;let sp=0,ob=T.oben;for(let i=0;i<n;i++){const v=seite().wahl;waehle(i,1);if(seite().wahl===v)continue;await w();if(T.oben!==ob){ob=T.oben;continue}if(!T.rollbar&&bild()!==a)sp++;}aus.push([p,q||'',n,T.rollbar?'rollt':'passt',sp]);if(window.__fehler){aus.push(window.__fehler);break}}return aus}""")
    for z in r: print(z)
    print("fehler",s.evaluate("window.__fehler"))
    # Echte Eingaben
    lage=lambda: s.evaluate("(()=>{const {Z,seite,RF,ST}=window.__l5;const e=seite();return [Z.platz,e.id,e.wahl,(e.p.z[e.wahl]||{}).t,Math.round(Z.blick.lon),Math.round(Z.blick.lat),+Z.blick.z.toFixed(2),RF.wahl,Z.fahrt]})()")
    def ruhe(ms=900): s.wait_for_timeout(ms); s.evaluate("window.__l5.sofort()"); s.wait_for_timeout(500)
    s.evaluate("window.__l5.N.raum('start')"); ruhe(); print("start",lage())
    s.mouse.click(240,298); ruhe(1500); print("klick Ausruestung",lage()); s.keyboard.press("Escape"); ruhe(); print("esc",lage())
    s.mouse.click(860,360); ruhe(1500); print("klick Globus im Raum",lage())
    s.mouse.move(850,450); s.mouse.down(); s.mouse.move(760,450,steps=6); s.mouse.move(700,430,steps=6); s.mouse.up(); ruhe(); print("gezogen",lage())
    s.mouse.move(850,350); s.mouse.wheel(0,-500); ruhe(); print("gezoomt",lage())
    s.mouse.wheel(0,900); ruhe(); s.mouse.click(900,230); ruhe(1500); print("klick Sektor",lage())
    q=s.evaluate("(()=>{const {KU,Z,K_}=window.__l5;const a=[...KU.figuren].filter(([i,f])=>f.P&&f.P[2]>.6)[0];const c=K_.schirm(KU.welt(a[1].P));return [a[0],c.x,c.y]})()"); s.mouse.click(q[1],q[2]); ruhe(1200); print("klick Figur",q[0],lage())
    s.keyboard.press("Escape"); ruhe(); s.keyboard.press("Tab"); ruhe(); print("Tab",lage()); s.keyboard.press("ArrowDown"); ruhe(300); print("runter",lage())
    s.keyboard.press("Escape"); ruhe(1300); s.keyboard.press("ArrowDown"); ruhe(300); s.keyboard.press("Enter"); ruhe(1500); print("Funk per Taste",lage()); s.keyboard.press("Enter"); s.wait_for_timeout(9000); print("Suchlauf",lage()); s.screenshot(path="roh/f_such.png")
    print("fehler",s.evaluate("window.__fehler")); br.close()
