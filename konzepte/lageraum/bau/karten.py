import sys, os
os.environ["SDL_VIDEODRIVER"]="dummy"; os.environ["SDL_AUDIODRIVER"]="dummy"
sys.path.insert(0,"/home/claude/rustfront"); os.chdir("/home/claude/rustfront")
import pygame
from dustfront.core import App
from dustfront import kartenbild, testmodus
Z="/home/claude/konzept/render/karten/"; os.makedirs(Z,exist_ok=True)
app=App("x",None,headless=True)
for k in ("staubtal","staubtal_offen","heerstrasse","kanalstadt","schneefeld","flusstal","stellung","arena"):
    try:
        tm=testmodus.Testmodus(app,karte=k); b=kartenbild.bild(tm.welt.ebene(0)); pygame.image.save(b,Z+k+".png"); print(k,b.get_size(),flush=True); tm.verlassen()
    except Exception as e: print(k,"FEHLER",repr(e),flush=True)
