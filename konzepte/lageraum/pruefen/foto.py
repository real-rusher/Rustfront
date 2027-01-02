import sys, json, asyncio, http.server, threading, functools, urllib.parse
from playwright.sync_api import sync_playwright
def dienst(ordner, port):
    h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=ordner)
    h.log_message = lambda *a, **k: None
    class S(http.server.ThreadingHTTPServer): pass
    class H(http.server.SimpleHTTPRequestHandler):
        def __init__(s,*a,**k): super().__init__(*a, directory=ordner, **k)
        def log_message(s,*a): pass
    d = S(("127.0.0.1", port), H); threading.Thread(target=d.serve_forever, daemon=True).start(); return d
def seite(p, b=1280, h=720, dpr=1, **k):
    br = p.chromium.launch(args=["--use-gl=angle","--use-angle=swiftshader","--enable-unsafe-swiftshader","--ignore-gpu-blocklist"])
    c = br.new_context(viewport={"width":b,"height":h}, device_scale_factor=dpr, **k); s = c.new_page()
    s.on("console", lambda m: print("[konsole]", m.type, m.text[:300]) if m.type in ("error","warning") else None); s.on("pageerror", lambda e: print("[fehler]", str(e)[:400]))
    s.add_init_script("(()=>{const w=setInterval(()=>{const l=window.__l5;if(!l)return;if(!l.Z.alles)l.Z.verloren=true;else{if(window.__ohneland){l.LA.malen=()=>{};l.LA.glanz=()=>{};}if(!window.__still)l.Z.verloren=false;clearInterval(w);}},20)})()")
    return br, s
if __name__ == "__main__":
    dienst("/home/claude/konzept/web", 8765)
    with sync_playwright() as p:
        br, s = seite(p)
        for i, st in enumerate(json.loads(sys.argv[1])):
            s.goto("http://127.0.0.1:8765/probe.html?s=" + urllib.parse.quote(json.dumps(st)))
            s.wait_for_function("document.title.startsWith('fertig')||document.title.startsWith('FEHLER')", timeout=90000); print(s.title())
            s.screenshot(path=f"/home/claude/konzept/render/gl_{i}.png")
        br.close()
