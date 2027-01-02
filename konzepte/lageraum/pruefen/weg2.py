"""Ganzer Weg: Sektor waehlen, Mech schicken, waehrenddessen ausruesten, Ankunft, abspringen, gewinnen, Pause. Mit echten Klicks und Tasten."""
import sys; sys.path.insert(0,"/home/claude/konzept/web"); from foto import *
dienst("/home/claude/konzept/l5/web",8893); P="/home/claude/konzept/l5/roh/p_"
with sync_playwright() as p:
    br,s=seite(p,900,560,1); s.add_init_script("window.__fest=1;window.__ohneland=1"); s.goto("http://127.0.0.1:8893/index.html"); s.wait_for_function("window.__l5&&window.__l5.Z.alles||window.__fehler",timeout=200000)
    L=lambda: s.evaluate("(()=>{const {Z,seite,RF}=window.__l5;const e=seite(),M=RF.MECH;return JSON.stringify([Z.platz,e.id,(e.p.z[e.wahl]||{}).t,'wahl',RF.NAMEN[RF.wahl],'mech',RF.NAMEN[M.sek],M.ziel&&RF.NAMEN[M.ziel],Math.ceil(RF.rest()),M.vor&&RF.NAMEN[M.vor],Z.fahrt,RF.FZ.tag])})()")
    def ruhe(ms=700): s.wait_for_timeout(ms); s.evaluate("window.__l5.sofort()"); s.wait_for_timeout(400)
    ruhe(1500); s.keyboard.press("Enter"); ruhe(1600); print("Karte",L())
    # Sektor Aschewald anklicken: Punkt ueber die eigene Rechnung holen, dann echter Klick
    q=s.evaluate("(()=>{const {KU,RF}=window.__l5;const o=RF.SEK[3],a=KU.punkt(o.lon-5,o.lat+7);return [a.x,a.y]})()"); s.mouse.click(*q); ruhe(1500); print("Sektor",L()); s.screenshot(path=P+"1.png")
    s.keyboard.press("Enter"); ruhe(2500); print("los",L()); s.screenshot(path=P+"2.png")
    s.keyboard.press("Escape"); ruhe(1500); s.keyboard.press("ArrowDown"); s.keyboard.press("ArrowDown"); s.wait_for_timeout(300); s.keyboard.press("Enter"); ruhe(1800); print("waehrenddessen",L()); s.screenshot(path=P+"3.png")
    s.keyboard.press("Escape"); ruhe(1200); s.keyboard.press("ArrowUp"); s.keyboard.press("ArrowUp"); s.keyboard.press("Enter"); ruhe(1500); print("zurueck an der Karte",L())
    s.evaluate("(()=>{const M=window.__l5.RF.MECH;if(M.ziel)M.bei=M.weg.length-1.04})()")
    for _ in range(40):
        if s.evaluate("!window.__l5.RF.MECH.ziel"): break
        s.wait_for_timeout(1500)
    ruhe(2500); print("angekommen",L()); s.screenshot(path=P+"4.png")
    # weiter an die Front: Glutpass
    s.evaluate("(()=>{const {RF,N}=window.__l5;RF.waehle(11);N.ziel(11);window.__l5.machen(true)})()"); ruhe(900); print("Front",L()); s.keyboard.press("Enter"); s.wait_for_timeout(9000); print("Einsatz",L()); s.screenshot(path=P+"5.png")
    s.click("#buehne [data-e='3']"); ruhe(3500); print("Pause",L()); s.screenshot(path=P+"6.png"); s.keyboard.press("Enter"); s.wait_for_timeout(5000); print("weiter",L()); s.click("#buehne [data-e='1']"); ruhe(3500); print("gewonnen",L()); s.screenshot(path=P+"7.png")
    s.keyboard.press("Escape"); ruhe(1500); s.keyboard.press("Escape"); ruhe(800); print("Ende?",L()); s.screenshot(path=P+"8.png"); s.keyboard.press("ArrowDown"); s.keyboard.press("Enter"); s.wait_for_timeout(6000); print("aus",s.evaluate("[document.querySelector('#aus').className,window.__l5.Z.zu]")); s.screenshot(path=P+"9.png"); s.keyboard.press("a"); s.wait_for_timeout(4000); print("an",L())
    print("fehler",s.evaluate("window.__fehler")); br.close()
