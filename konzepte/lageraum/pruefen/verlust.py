"""Grafik geht verloren und kommt wieder: faengt die Seite von selbst neu an?"""
import sys; sys.path.insert(0,"/home/claude/konzept/web"); from foto import *
dienst("/home/claude/konzept/l5/web",8891)
with sync_playwright() as p:
    br,s=seite(p,900,560,1); s.add_init_script("window.__fest=1"); s.goto("http://127.0.0.1:8891/index.html"); s.wait_for_function("window.__l5&&window.__l5.Z.alles||window.__fehler",timeout=200000)
    s.evaluate("window.__alt=1;window.__e=window.__l5.K_.g.getExtension('WEBGL_lose_context');window.__e.loseContext()"); s.wait_for_timeout(1500)
    print("verloren", s.evaluate("[window.__l5.Z.verloren,document.querySelector('#lade').className,document.querySelector('#lade p').textContent,sessionStorage.getItem('sparsam')]")); s.screenshot(path="/home/claude/konzept/l5/roh/v0.png",timeout=180000)
    s.evaluate("window.__e.restoreContext()"); s.wait_for_timeout(1500); s.wait_for_function("!window.__alt&&window.__l5&&window.__l5.Z.alles||window.__fehler",timeout=200000); s.wait_for_timeout(2500)
    print("wieder da", s.evaluate("[window.__alt,window.__l5.Z.dichte,document.querySelector('#lade').className,window.__fehler]")); s.screenshot(path="/home/claude/konzept/l5/roh/v1.png",timeout=180000); br.close()
