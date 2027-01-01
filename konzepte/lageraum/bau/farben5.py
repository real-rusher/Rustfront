import os,sys,tempfile,json
w=tempfile.mkdtemp(); os.environ.update(APPDATA=w,XDG_CONFIG_HOME=w,HOME=w,SDL_VIDEODRIVER="dummy",SDL_AUDIODRIVER="dummy",DUSTFRONT_OHNE_LADEN="1"); sys.path.insert(0,"/home/claude/rustfront"); os.chdir("/home/claude/rustfront")
import pygame; pygame.init(); pygame.display.set_mode((64,64))
from dustfront import config as K, art_figuren as AF, laden
n=[x for x in dir(AF) if x.isupper()]; print(n)
for x in n:
    v=getattr(AF,x)
    if isinstance(v,dict) and "ghost" in v: print(x,v["ghost"])
for x in dir(K):
    v=getattr(K,x)
    if isinstance(v,dict) and "ghost" in v: print("K",x,v["ghost"], v.get("aschekoenig")); 
import math
F=K.FIGUREN; ks=[k for k in F]; Z=72; n=len(ks); sp=12; at=pygame.Surface((sp*Z,math.ceil(n/sp)*Z),pygame.SRCALPHA); aus={}
for i,k in enumerate(ks):
    d=F[k]
    try: s=AF.figur(d,waffe="sturm")
    except Exception as ex: print("bild",k,ex); continue
    if isinstance(s,tuple): s=s[0]
    if i==0: print("mass",s.get_size())
    q=min(1,Z/max(s.get_size())); at.blit(s,s.get_rect(center=(i%sp*Z+Z//2,i//sp*Z+Z//2)))
    aus[k]=dict(t=d["name"],x=d.get("text",""),f1=list(d["rumpf"]),f2=list(d.get("westenfarbe") or d["akzent"]),f3=list(d["akzent"]),kopf=d.get("kopf",""),i=i)
os.makedirs("/home/claude/konzept/l5/web/bilder",exist_ok=True); pygame.image.save(at,"/home/claude/konzept/l5/web/bilder/figuren.png")
s=json.load(open("/home/claude/konzept/l5/spiel_mittel.json")); s["figuren"]=aus; s["spuren"]=json.load(open("/home/claude/konzept/l5/spuren.json"))
for g in s["einst"]:
    for z in g["z"]: z.pop("ein",None) if not z.get("ein") else None
json.dump(s,open("/home/claude/konzept/l5/web/spiel.json","w"),ensure_ascii=False,separators=(",",":")); print(len(aus),os.path.getsize("/home/claude/konzept/l5/web/spiel.json")//1024,"KB",at.get_size()); print(list(s.keys())); print(s["shop"]["coins"]["lacke"] if len(str(s["shop"]["coins"]["lacke"]))<1500 else str(s["shop"]["coins"]["lacke"])[:700]); print(str(s["shop"]["coins"]["auftritte"])[:500]); print(s["modi"][0]["f"][2],s["modi"][0]["kurz"])
