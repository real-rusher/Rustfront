"""Jede vierte Datei scheitert beim ersten Mal: laedt die Seite trotzdem?"""
import sys; sys.path.insert(0,"/home/claude/konzept/web"); from foto import *
dienst("/home/claude/konzept/l5/web",8889)
with sync_playwright() as p:
    br,s=seite(p,900,560,1); gesehen={}; weg=[]
    def r(x):
        u=x.request.url; gesehen[u]=gesehen.get(u,0)+1
        if gesehen[u]==1 and len(gesehen)%4==0 and not u.endswith((".js",".html")): weg.append(u.split("/")[-1]); x.abort()
        else: x.continue_()
    s.route("**/*",r); s.add_init_script("window.__fest=1"); s.goto("http://127.0.0.1:8889/index.html"); s.wait_for_function("window.__l5&&window.__l5.Z.alles||window.__fehler",timeout=200000); print("gescheitert beim ersten Mal:",len(weg),weg[:6]); print(s.evaluate("[window.__fehler,document.querySelector('#lade').className]")); br.close()
