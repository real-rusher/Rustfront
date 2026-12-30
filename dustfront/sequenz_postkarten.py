"""
DUSTFRONT - Zwischensequenzen: Postkarten (seit 0.34.225)
=========================================================

Kleine Alltagsbilder. Sie laufen im Hauptmenue, wenn eine Weile niemand etwas
tut, und im KINO. Keine Titel, keine Handlung - nur was so passiert, wenn
gerade keine Runde laeuft.
"""

from __future__ import annotations

import math

import pygame

from . import config as K
from .sequenz import V, szene
from .sequenz_ende import _lagerfeuer

ABEND = (255, 206, 160)
NACHT = (146, 160, 202)
MORGEN = (255, 226, 196)
KALT = (206, 222, 244)


@szene("pk_ueberweg", "postkarte", "ÜBERWEG", "Vorfahrt hat, wer Federn trägt.", karte="heerstrasse", dauer=12)
def _ueberweg(r):
    f = r.feld(24, 9).kulisse()
    m = f.mitte
    p = r.wagen("panzer", m + V(-330, 0), 0, 1)
    p.fahre(m + V(-110, 0), hoechst=90)
    huehner = [r.tier("huhn", m + V(10 + 6 * (i % 2), 150 + 30 * i), i % 3) for i in range(7)]
    for i, h in enumerate(huehner):
        h.gehe(m + V(10 + 8 * (i % 2), -230 - 30 * i), tempo=44)
    r.kamera(m + V(-100, 0), 0.8)
    r.fahrt(m + V(-20, 0), 5.0, 0.62)
    yield 3.4
    r.sprich("FAHRER", "Kommandant? Da ist Verkehr.")
    yield 2.6
    r.sprich("KOMMANDANT", "Warten. Das sind Einheimische.")
    yield 3.0
    huehner[-1].gehe(m + V(10, -10), tempo=40)
    huehner[-1].blick = p
    r.blase(huehner[-1], "GACK", 1.4)
    yield 2.6


@szene("pk_nachtwache", "postkarte", "NACHTWACHE", "Hast du das gehört?", karte="staubtal_offen", dauer=11)
def _nachtwache(r):
    f = r.feld(20, 10).kulisse()
    m = f.mitte
    r.ton = NACHT
    a = r.figur(m + V(-22, 20), 0, "rekrut", "sturm", 180)
    b = r.figur(m + V(22, 24), 0, "mg_schuetze", "lmg", 0)
    a.pendel = b.pendel = 26
    a.schau(m + V(-300, 60)), b.schau(m + V(300, 60))
    r.lichter = [(a, 240, (255, 240, 206), 46), (b, 240, (255, 240, 206), 46)]
    r.kamera(m + V(0, -14), 0.68)
    yield 1.4
    r.sprich("REKRUT", "Hast du das gehört?")
    yield 2.2
    k = r.zombie("koloss", m + V(-330, -62), ki=False)
    ab = r.t

    def stapfen(dt):
        k.pos = m + V(-330 + 88 * (r.t - ab), -62 + 3 * math.sin(r.t * 5))
        k.winkel = 0
        return r.t - ab < 8
    r.spur(stapfen)
    for i in range(6):
        r.nach(0.4 + i * 0.8, lambda: (r.beben(1.6), r.klang("mech_schritt", 0.4)))
    r.sprich("MG-SCHÜTZE", "Nein.")
    yield 2.6
    r.sprich("REKRUT", "Dann ist ja gut.")
    yield 4.0


@szene("pk_fussball", "postkarte", "ANSTOSS", "Der Ball ist rund und hat einen Splint.", karte="stellung", dauer=11.5)
def _fussball(r):
    f = r.feld(18, 10)
    m = f.mitte
    tor = pygame.Surface((26, 92), pygame.SRCALPHA)
    pygame.draw.rect(tor, (236, 228, 210), (2, 2, 22, 88), 2)
    for y in range(8, 88, 8):
        pygame.draw.line(tor, (236, 228, 210, 90), (4, y), (22, y))
    r.dekal(tor, m + V(-200, 0)), r.dekal(tor, m + V(200, 0))
    rot = r.trupp([m + V(-60, -30), m + V(-90, 40), m + V(-176, 0)], 0)
    blau = r.trupp([m + V(60, 34), m + V(84, -36), m + V(176, 0)], 1, blick=180)
    ball = r.ding("granate", m, 0, 5)
    ball.dreh = 500
    r.kamera(m, 0.75)
    r.sprich("REPORTER", "Und da ist der Anstoß!")
    paesse = [(rot[0], m + V(-60, 36)), (rot[1], m + V(40, -50)), (rot[0], m + V(110, 20)), (rot[0], m + V(206, 6))]
    for wer, wohin in paesse:
        wer.gehe(ball.pos + (ball.pos - wohin).normalize() * 12 if ball.pos != wohin else ball.pos)
        yield from r.bis(lambda: wer.da, 1.6)
        ball.gehe(wohin, tempo=230)
        r.klang("nahkampf", 0.4)
        for k in blau[:2]:
            k.gehe(wohin + V(14, 10))
        yield 0.75
    r.sprich("REPORTER", "TOR! Was für ein... Moment.")
    r.blase(blau[2], "?", 0.9)
    yield 1.5
    r.klang("piepen", 0.7)
    r.sprich("REPORTER", "Der Ball tickt.")
    for k in rot + blau:
        k.gehe(m + (k.pos - m) * 1.0 + V(-300 if k.pos.x < m.x + 150 else -260, 90 if k.pos.y > m.y else -90))
    yield 1.5
    r.explosion(ball.pos, 90)
    ball.ab()
    r.beben(4)
    r.sprich("REPORTER", "Verlängerung.")
    yield 2.2


@szene("pk_schneeball", "postkarte", "SCHNEEBALLSCHLACHT", "Die einzige Schlacht, nach der es Kakao gibt.",
       karte="schneefeld", dauer=9.5)
def _schneeball(r):
    r.ton, r.wetter = KALT, "schnee"
    f = r.feld(14, 8)
    m = f.mitte
    rot = r.trupp([m + V(-130, -50 + 50 * i) for i in range(3)], 0, waffen=("schneeball",))
    blau = r.trupp([m + V(130, -50 + 50 * i) for i in range(3)], 1, waffen=("schneeball",), blick=180)
    r.kamera(m, 0.85)
    r.fahrt(m, 8.0, 0.65)
    baelle, puffs = [], []

    def schnee(ziel, regie):
        for ort, ab in puffs:
            alter = regie.t - ab
            if alter > 0.5:
                continue
            p = regie.b.kamera.zu_bild(ort)
            for i in range(9):
                q = p + V(6 + 34 * alter, 0).rotate(i * 40 + 13 * (i % 3))
                pygame.draw.circle(ziel, (246, 250, 255), q, max(1, int(4 - 7 * alter)))
    r.malen.append(schnee)

    def werfen(von, nach):
        d = r.ding("schneeball_flug", von.pos, 0, 3)
        d.gehe(V(nach.pos), tempo=260)
        d.dreh = 600
        baelle.append((d, nach, V(nach.pos)))
        r.klang("schneeball", 0.5)

    def treffer(dt):
        for e in list(baelle):
            d, nach, wohin = e
            if d.da:
                baelle.remove(e)
                puffs.append((wohin, r.t))
                d.ab()
                r.klang("wurf_leise", 0.4)
        return True
    r.spur(treffer)
    for runde in range(9):
        a, b = rot[runde % 3], blau[(runde * 2) % 3]
        a.schau(b), b.schau(a)
        werfen(a, b) if runde % 2 else werfen(b, a)
        for k in (rot + blau):
            if r.rnd.random() < 0.4:
                k.gehe(k.pos + V(r.rnd.uniform(-30, 30), r.rnd.uniform(-24, 24)))
        if runde == 3:
            r.sprich("ROT", "Der hatte einen Stein drin!")
        if runde == 6:
            r.sprich("BLAU", "Der war ein Stein.")
        yield 0.85
    yield 1.4


@szene("pk_schafe", "postkarte", "SCHÄFCHEN ZÄHLEN", "Hilft beim Einschlafen. Theoretisch.", karte="flusstal", dauer=11.5)
def _schafe(r):
    f = r.feld(16, 9)
    m = f.mitte
    r.ton = NACHT
    r.lichter = [(m + V(0, 20), 420, (214, 224, 255), 0)]
    # Ein Zaun, auf den Boden gemalt: eine echte Kachel laege ueber den Schafen.
    zaun = pygame.Surface((20, 150), pygame.SRCALPHA)
    pygame.draw.rect(zaun, (0, 0, 0, 80), (9, 4, 9, 146))
    for x in (4, 10):
        pygame.draw.line(zaun, (128, 92, 58), (x, 2), (x, 146), 3)
        pygame.draw.line(zaun, (172, 130, 84), (x, 2), (x, 146), 1)
    for y in range(4, 148, 24):
        pygame.draw.rect(zaun, (98, 68, 42), (1, y, 15, 5))
        pygame.draw.rect(zaun, (190, 148, 98), (1, y, 15, 2))
    r.dekal(zaun, m + V(16, 0))
    k = r.figur(m + V(-20, 118), 0, "rekrut", "sturm", 270)
    schafe = [r.tier("schaf", m + V(-190 - 74 * i, 0), 2 * (i % 2)) for i in range(6)]
    zaehler = {"n": 0}
    for i, s in enumerate(schafe):
        s.gehe(m + V(420, 0), tempo=58)

    def springen(dt):
        for i, s in enumerate(schafe):
            x = s.pos.x - m.x - 16
            s.w.luft_hub = 26 * max(0.0, 1.0 - (x / 40.0) ** 2) if abs(x) < 40 else 0.0
            if x > 0 and zaehler["n"] <= i:
                zaehler["n"] = i + 1
                r.blase(k, str(i + 1), 0.9)
                r.klang("menue", 0.3)
        return True
    r.spur(springen)
    r.kamera(m + V(0, 46), 0.8)
    yield 7.2
    r.blase(k, "ZZZ", 3.0)
    yield 1.6
    r.sprich("FUNK", "Posten vier, bitte melden. Posten vier?")
    yield 2.4


@szene("pk_angeln", "postkarte", "ANGELN", "Heute beißt es. Und es tickt.", karte="flusstal", dauer=11)
def _angeln(r):
    from .sequenz_karten import _wasserrand
    ufer = _wasserrand(r)
    r.ton = MORGEN
    k = r.figur(ufer + V(-26, 0), 0, "nomad", "brecheisen", 0)
    freund = r.figur(ufer + V(-60, 34), 1, "viper", "sturm", 0)
    freund.schau(ufer + V(80, 0))
    k.schau(ufer + V(200, 0))
    zustand = {"zug": 0.0, "fang": False}

    def schnur(ziel, regie):
        kam = regie.b.kamera
        a = kam.zu_bild(k.pos + V(20, 0))
        wackel = math.sin(regie.t * 3) * 1.5 + zustand["zug"] * math.sin(regie.t * 34) * 5
        b = kam.zu_bild(ufer + V(96 - 70 * zustand["zug"], wackel))
        pygame.draw.line(ziel, (124, 92, 58), kam.zu_bild(k.pos + V(6, 0)), a, 2)
        mitte = (a + b) / 2 + V(0, 8 * (1 - zustand["zug"]))
        pygame.draw.lines(ziel, (226, 222, 210), False, (a, mitte, b), 1)
        if zustand["fang"]:
            bild = regie.app.bilder.gedreht("c4_brick", regie.t * 90)
            ziel.blit(bild, bild.get_rect(center=b))
        else:
            pygame.draw.circle(ziel, (232, 70, 50), b, 3)
            pygame.draw.circle(ziel, (240, 236, 226), b + V(0, -1), 1)
    r.malen.append(schnur)
    r.kamera(ufer + V(20, 6), 0.5)
    r.sprich("VIPER", "Beißen sie?")
    yield 2.4
    r.sprich("NOMADE", "Seit elf Jahren nicht.")
    yield 2.4
    r.ueber(0.5, lambda x: zustand.__setitem__("zug", x))
    r.klang("platsch", 0.7)
    r.blase(k, "!", 0.8)
    yield 0.9
    zustand["fang"] = True
    r.sprich("NOMADE", "Oh! Der ist schwer!")
    for i in range(4):
        r.nach(0.5 * i, lambda: r.klang("piepen", 0.5))
    yield 2.0
    r.blase(freund, "!", 0.9)
    k.gehe(ufer + V(-420, -80))
    freund.gehe(ufer + V(-420, 90))
    yield 1.1
    r.malen.remove(schnur)
    r.explosion(ufer + V(26, 0), 86)
    r.klang("platsch", 1.0)
    r.beben(4)
    yield 1.8


@szene("pk_gymnastik", "postkarte", "FRÜHSPORT", "Und eins, und zwei, und zwölf Tonnen.", karte="kanalstadt", dauer=11)
def _gymnastik(r):
    f = r.feld(16, 10)
    m = f.mitte
    r.ton = MORGEN
    mech = r.wagen("bollwerk", m + V(0, -70), 90, 0)
    leute = r.trupp([m + V(-90 + 60 * (i % 4), 30 + 46 * (i // 4)) for i in range(8)], 0, blick=-90)
    takt = {"n": -1}

    def turnen(dt):
        n = int(r.t / 0.62)
        if n != takt["n"]:
            takt["n"] = n
            seite = (-1, 0, 1, 0)[n % 4]
            mech.schau(mech.pos + V(200, 0).rotate(90 + 62 * seite))
            r.klang("mech_schritt", 0.5)
            r.beben(1.0)
            for i, k in enumerate(leute):
                # Einer macht es immer andersherum.
                s = -seite if i == 5 else seite
                k.schau(k.pos + V(200, 0).rotate(-90 + 70 * s))
        return True
    r.spur(turnen)
    r.kamera(m + V(0, -10), 0.6)
    r.fahrt(m, 8.0, 0.75)
    yield 1.4
    r.sprich("AUSBILDERIN", "Und links! Und Mitte! Und rechts!")
    yield 3.2
    r.sprich("AUSBILDERIN", "Rekrut Nummer sechs, das andere Rechts.")
    yield 3.0
    r.blase(leute[5], "...", 1.4)
    yield 1.4
    r.sprich("MECHPILOT", "Darf ich mich bücken?")
    yield 2.0


@szene("pk_kiste", "postkarte", "NUR EINE KISTE", "Kisten haben normalerweise keine Beine.", karte="stellung", dauer=12.5)
def _kiste(r):
    f = r.feld(18, 8)
    m = f.mitte
    wache = r.figur(m + V(60, -60), 1, "gefreiter", "sturm", 90)
    kiste = r.ding("holzkiste", m + V(-200, 20), 0, 14)
    wache.schau(m + V(500, -60))
    # Beim Laufen schauen vorn und hinten Stiefel heraus. Steht sie, ist sie Kiste.
    def stiefel(ziel, regie):
        if kiste.da:
            return
        z = regie.b.kamera.zoom
        p = regie.b.kamera.zu_bild(kiste.pos)
        for i in range(4):
            takt = math.sin(regie.t * 16 + math.pi * (i % 2 + i // 2))
            if takt < 0.0:
                continue                 # der Fuss ist gerade unter der Kiste
            x = (15 + 5 * takt) * (1 if i < 2 else -1)
            y = -7 if i % 2 else 7
            b, h = max(2, int(9 / z)), max(2, int(6 / z))
            q = pygame.Rect(0, 0, b, h)
            q.center = (int(p.x + x / z), int(p.y + y / z))
            pygame.draw.rect(ziel, (24, 18, 14), q.inflate(2, 2))
            pygame.draw.rect(ziel, (104, 74, 46), q)
    r.malen.append(stiefel)
    r.kamera(m + V(-40, 0), 0.62)
    yield 1.0
    for nr, x in enumerate((-120, -40, 50)):
        kiste.gehe(m + V(x, 20), tempo=70)
        kiste.huepft = 3
        yield 1.25
        kiste.huepft = 0
        wache.schau(kiste)
        r.blase(wache, "?", 0.9)
        yield 1.0
        if nr == 1:
            r.sprich("WACHE", "Hm. Kiste.")
            yield 1.0
        wache.schau(m + V(500, -60))
        yield 0.35
    kiste.gehe(m + V(420, 30), tempo=80)
    kiste.huepft = 3
    r.fahrt(m + V(60, 0), 2.0, 0.7)
    r.sprich("WACHE", "Ordentliche Kiste.")
    yield 2.4


@szene("pk_parken", "postkarte", "EINPARKEN", "Passt. Hat Luft. Hatte.", karte="kanalstadt", dauer=16)
def _parken(r):
    f = r.feld(20, 9)
    m = f.mitte
    a = r.wagen("buggy", m + V(-96, 40), 0, 0, leer=True)
    b = r.wagen("buggy", m + V(96, 40), 0, 0, leer=True)
    p = r.wagen("panzer", m + V(-330, -50), 0, 0)
    einweiser = r.figur(m + V(0, 96), 0, "pionier", "mp", 270)
    einweiser.schau(p)

    def platt(w):
        # Der Panzer faehrt darueber: vom Buggy bleibt ein flacher Fladen.
        bild = r.b.renderer.fahrzeug_ganz(w.b).copy()
        r.explosion(w.pos, 34)
        r.b.loeschen(w.b)
        bild.fill((92, 84, 78), special_flags=pygame.BLEND_RGB_MULT)
        r.dekal(pygame.transform.scale(bild, (int(bild.get_width() * 1.18), int(bild.get_height() * 1.1))), w.pos)
        r.qualm(w.pos, 3.0, "schwarz", dichte=6.0, gross=11.0)
    r.kamera(m + V(-30, 14), 0.78)
    p.fahre(m + V(-240, -50), m + V(-170, 20), m + V(-90, 42), m + V(160, 44), hoechst=80)
    r.sprich("EINWEISER", "Kommen, kommen, kommen...")
    yield 2.4
    r.sprich("EINWEISER", "Noch ein Stück. Noch eins.")
    yield from r.bis(lambda: p.pos.distance_to(a.pos) < 74, 3.0)
    r.beben(3)
    r.klang("metall_bruch", 0.8)
    r.funken(a.pos + V(30, 0), 20)
    r.blase(einweiser, "STOPP!", 1.1)
    einweiser.gehe(m + V(30, 104))
    platt(a)
    yield from r.bis(lambda: p.pos.distance_to(b.pos) < 66, 4.5)
    r.klang("metall_bruch", 0.8)
    r.funken(b.pos + V(-30, 0), 20)
    platt(b)
    r.beben(3)
    yield from r.bis(lambda: p.pos.distance_to(b.pos) < 40, 1.6)
    p.halt()
    yield 0.8
    r.blase(einweiser, "...", 1.4)
    yield 1.4
    r.sprich("EINWEISER", "Steht gut. Jetzt ist ja Platz.")
    yield 2.4


@szene("pk_haendler", "postkarte", "SONDERANGEBOT", "Der Kunde ist König, auch wenn er stöhnt.",
       karte="staubtal_offen", dauer=11.5)
def _haendler(r):
    f = r.feld(14, 9).kulisse()
    m = f.mitte
    r.ton = ABEND
    h = r.mensch("haendler", m + V(-30, 0), 0)
    for i, w in enumerate(("medkit", "munikiste", "granate", "kanister")):
        r.ding(w, m + V(-8 + 2 * i, -36 + 24 * i), 0, 8)
    z = r.zombie("laeufer", m + V(230, 0), ki=False)
    ab = r.t

    def schlurfen(dt):
        x = max(44.0, 230 - 62 * (r.t - ab))
        z.pos = m + V(x, 3 * math.sin(r.t * 4))
        z.winkel = 180 + 8 * math.sin(r.t * 4)
        return r.t - ab < 30
    r.spur(schlurfen)
    r.kamera(m + V(30, 0), 0.62)
    r.fahrt(m + V(10, 0), 4.0, 0.42)
    yield 3.2
    r.sprich("HÄNDLER", "Willkommen! Heute alles für ein Bein!")
    yield 2.6
    r.blase(z, "HNNG", 1.4)
    yield 1.5
    r.sprich("HÄNDLER", "Arm geht auch.")
    h.blick = z
    yield 2.0
    r.blase(z, "...", 1.2)
    r.klang("laden_kauf", 0.6)
    yield 1.8


@szene("pk_schlange", "postkarte", "BITTE ANSTELLEN", "Auch die Untoten kennen Benimm. Fast alle.",
       karte="kanalstadt", dauer=10.5)
def _schlange(r):
    f = r.feld(20, 8).kulisse()
    m = f.mitte
    r.ton = KALT
    tuer = m + V(-190, 0)
    reihe = [r.zombie(("laeufer", "brecher", "laeufer", "speier")[i % 4], tuer + V(60 + 40 * i, 0), ki=False)
             for i in range(8)]
    draengler = r.zombie("renner", tuer + V(430, 70), ki=False)
    ab = r.t

    def ruecken(dt):
        vor = int((r.t - ab) / 1.5) * 9.0
        for i, z in enumerate(reihe):
            z.pos = tuer + V(60 + 40 * i - min(vor, 40) + 1.6 * math.sin(r.t * 2 + i), 1.4 * math.sin(r.t * 1.7 + i * 2))
            z.winkel = 180 + 7 * math.sin(r.t * 1.4 + i)
        return True
    r.spur(ruecken)
    r.kamera(m + V(-20, 0), 0.7)
    yield 2.6
    start = r.t

    def draengeln(dt):
        x = min(1.0, (r.t - start) / 2.2)
        draengler.pos = tuer + V(430 - 370 * x, 70 - 40 * x)
        draengler.winkel = 188
        return True
    r.spur(draengeln)
    yield 2.4
    for i, z in enumerate(reihe):
        r.nach(0.08 * i, lambda z=z: r.blase(z, "HNNG!", 1.3))
    r.beben(1.5)
    yield 1.8
    r.sprich("LAUTSPRECHER", "Bitte hinten anstellen. Danke.")
    yield 3.2


@szene("pk_drohne", "postkarte", "BILDSTÖRUNG", "Aufklärung ist, wenn man nichts versteht.", karte="flusstal", dauer=12)
def _drohne(r):
    f = r.feld(20, 11)
    m = f.mitte
    r.rahmen = "drohne"
    ziegen = [r.tier("ziege", m + V(-100 + 40 * i, 20 * (i % 3)), i % 3) for i in range(5)]
    huhn = r.tier("huhn", m + V(60, -30))
    for i, z in enumerate(ziegen):
        z.gehe(z.pos + V(200, 40 * (i % 2)), tempo=22 + 3 * i)
    huhn.gehe(m + V(120, 20), m + V(-60, 40), m + V(90, -60), tempo=50)
    r.kamera(m, 1.1)
    r.folge(huhn, (0, 0), 1.6)
    r.sprich("AUSWERTER", "Fünf Ziele, vierbeinig, bewaffnet mit Hörnern.")
    yield 3.4
    r.sprich("AUSWERTER", "Und ein sechstes. Das ist der Anführer.")
    r.fahrt(None, 1.4, 0.6)
    yield 3.4
    r.sprich("LEITSTELLE", "Verstanden. Empfehlung?")
    yield 2.0
    r.blase(huhn, "GACK", 1.2)
    r.sprich("AUSWERTER", "Rückzug.")
    yield 2.6


@szene("pk_huhnjagd", "postkarte", "FANG DAS HUHN", "Fünf gegen eins. Es war nie fair.", karte="stellung", dauer=12)
def _huhnjagd(r):
    f = r.feld(18, 11)
    m = f.mitte
    huhn = r.tier("huhn", m + V(70, 0))
    leute = r.trupp([m + V(-60 - 24 * i, 10 * (i % 2)) for i in range(5)], 0, waffen=("brecheisen",))
    lage = {"um": 1, "w": 0.0}

    def jagd(dt):
        lage["w"] += 62.0 * dt
        w = lage["w"]
        huhn.w.vorher.update(huhn.w.pos)
        ab = 0 if lage["um"] > 0 else -156
        huhn.w.pos = m + V(104, 0).rotate(w + ab) + V(0, 0)
        huhn.w.winkel = w + ab + 90
        huhn.w.luft_hub = abs(math.sin(r.t * 14)) * 4
        for i, k in enumerate(leute):
            k.gehe(m + V(104 + 8 * (i % 2), 0).rotate(w - 34 - 17 * i), gang=1.0)
        return True
    r.spur(jagd)
    r.kamera(m, 0.72)
    r.sprich("KOCH", "Fangt es! Das ist das Abendessen!")
    yield 5.0
    r.blase(huhn, "GACK!", 1.0)
    lage["um"] = -1
    for k in leute:
        r.blase(k, "!", 0.8)
    r.klang("boss_ansage", 0.5)
    yield 3.0
    r.sprich("KOCH", "Es gibt Bohnen.")
    yield 3.4


def _stellung_fern(r, team: int, richtung: float):
    """Ein Werfer mit Bedienung, weit weg vom Rest der Szene."""
    g = r.feld(12, 8, nr=1)
    w = r.werfer(g.mitte, 0, team, g.mitte + V(900, 0).rotate(richtung))
    r.figur(g.mitte + V(74, 50), team, "grenadier", "mp", 0).schau(g.mitte + V(900, 0).rotate(richtung))
    if r.lichter:
        r.lichter.append((g.mitte, 230, (255, 226, 180), 0))
    return w


def _werferbild(r, werfer, zahl: int):
    """Schnitt auf den Werfer, der `zahl` Raketen abschiesst (etwa 1,6 s). Wo
    sie einschlagen, zeigt danach die Szene: diese hier fliegen nur davon."""
    r.kamera(werfer.pos + V(50, -20), 0.75)
    r.fahrt(werfer.pos + V(70, -40), 1.8, 0.85)
    for i in range(zahl):
        r.nach(0.2 + 0.28 * i, lambda i=i: r.abschuss(werfer, V(werfer.blick) + V(0, 60 * i - 90), 1.8, hoch=260,
                                                        wucht=0.0))
    yield 1.7


@szene("pk_sterne", "postkarte", "STERNSCHNUPPEN", "Wünsch dir was. Schnell.", karte="staubtal_offen", dauer=14.5)
def _sterne(r):
    f = r.feld(18, 10).kulisse()
    m = f.mitte
    r.ton = NACHT
    _lagerfeuer(r, m + V(0, 40))
    a = r.figur(m + V(-40, 34), 0, "sanitaeter", "mp", 270)
    b = r.figur(m + V(40, 34), 0, "nomad", "sturm", 270)
    a.schau(m + V(-40, -200)), b.schau(m + V(40, -200))
    r.kamera(m + V(0, 0), 0.62)
    # Hoch oben zieht die erste vorbei: man sieht nur den hellen Strich.
    stern = {"t0": r.t + 0.9}

    def himmel(ziel, regie):
        t = regie.t - stern["t0"]
        if 0 <= t < 0.9:
            p = V(90 + 420 * t, 56 + 90 * t)
            for i in range(14):
                f_ = 1.0 - i / 14.0
                ziel.fill((int(255 * f_), int(238 * f_), int(190 * f_)),
                          (int(p.x - 7 * i), int(p.y - 1.5 * i), max(1, 4 - i // 4), max(1, 3 - i // 5)),
                          special_flags=pygame.BLEND_RGB_ADD)
    r.malen.append(himmel)
    werfer = _stellung_fern(r, 1, -20)
    yield 1.7
    r.sprich("SANITÄTERIN", "Eine Sternschnuppe! Wünsch dir was!")
    yield 2.4
    # Die zweite faellt nicht vorbei.
    r.rakete(m + V(-420, -330), m + V(134, -56), 1.1, hoch=60, wucht=1.0)
    yield 1.5
    a.schau(m + V(134, -56)), b.schau(m + V(134, -56))
    r.sprich("NOMADE", "Das war Artillerie.")
    yield 1.6
    r.sprich("SANITÄTERIN", "...so viele Wünsche.")
    yield 0.8
    # Woher die Sternschnuppen kommen: der Werfer ein paar Huegel weiter.
    yield from _werferbild(r, werfer, 4)
    r.kamera(m, 0.62)
    for i, (x, y) in enumerate(((-150, -84), (-20, -112), (168, -30), (-176, 14), (60, -70), (-90, -50), (150, 70))):
        r.nach(0.3 + 0.28 * i, lambda x=x, y=y: r.rakete(m + V(x - 440, y - 300), m + V(x, y), 1.0, hoch=60, wucht=1.0,
                                                          stumm=True))
    yield 1.5
    a.gehe(m + V(-300, 190))
    b.gehe(m + V(300, 190))
    r.fahrt(m, 1.6, 0.8)
    yield 3.0


@szene("pk_konzert", "postkarte", "PLATZKONZERT", "Für sechs Waffen und einen Dirigenten.", karte="kanalstadt", dauer=13.5)
def _konzert(r):
    f = r.feld(18, 12)
    m = f.mitte
    r.ton = (176, 184, 214)
    grund = [(m + V(0, 20), 300, (255, 236, 210), 0)]
    r.lichter = list(grund)
    dirigent = r.figur(m + V(0, 78), -1, "ghost", "brecheisen", 270)
    waffen = ("schrot", "revolver", "sturm", "mp", "scharf", "doppelflinte")
    orchester = [r.figur(m + V(-118 * math.cos(math.radians(8 + 32.8 * i)), -88 * math.sin(math.radians(8 + 32.8 * i))), i % 2, s, w, 90) for i, (s, w) in enumerate(zip(
        ("gefreiter", "viper", "nomad", "wolf", "ronin", "jackal"), waffen))]
    for k in orchester:
        k.schau(k.pos + (k.pos - m) * 5)
    huhn = r.tier("huhn", m + V(30, 84))
    huhn.blick = m
    toene: list = []

    def noten(ziel, regie):
        # Jeder Schuss ist ein Ton: der steigt als Note auf, je Musiker eine Farbe.
        kam = regie.b.kamera
        for ort, ab, farbe, doppelt in toene:
            t = (regie.t - ab) / 1.3
            if 0 <= t < 1:
                p = kam.zu_bild(ort + V(8 * math.sin(t * 7 + ab * 9), -14 - 52 * t))
                x, y = int(p.x), int(p.y)
                for dx in ((0, 9) if doppelt else (0,)):
                    pygame.draw.circle(ziel, (20, 16, 14), (x + dx, y), 4)
                    pygame.draw.circle(ziel, farbe, (x + dx, y), 3)
                    pygame.draw.line(ziel, farbe, (x + dx + 3, y), (x + dx + 3, y - 12), 2)
                pygame.draw.line(ziel, farbe, (x + 3, y - 12), (x + (12 if doppelt else 8), y - (12 if doppelt else 8)), 2)
    r.malen.append(noten)
    farben = ((250, 214, 130), (240, 130, 90), (150, 220, 140), (130, 200, 240), (220, 160, 240), (250, 240, 220))

    def spiele(n):
        k = orchester[n]
        k.feuer(0.09)
        toene.append((V(k.pos), r.t, farben[n], n % 2))
        muendung = k.pos + (k.pos - m).normalize() * 26
        r.lichter = grund + [(muendung, 74, (255, 214, 130), 0)]
    # Schlag je Achtel: wer in welchem Takt dran ist.
    muster = ((0,), (1,), (2,), (1,), (0, 4), (1,), (2, 3), (1,), (0,), (5,), (2,), (5,), (0, 4), (1, 3), (0, 2), (0, 5))
    r.kamera(m + V(0, -8), 0.76)
    r.fahrt(m + V(0, -14), 9.0, 0.92)
    r.sprich("DIRIGENT", "Und... eins, zwei, drei.")
    yield 2.4
    for runde in range(2):
        for i, dran in enumerate(muster):
            dirigent.schau(dirigent.pos + V(200, 0).rotate(-90 + (46 if i % 2 else -46)))
            huhn.huepft = 3
            r.lichter = list(grund)
            for n in dran:
                spiele(n)
            yield 0.24
    r.beben(3)
    for n in range(6):
        spiele(n)
        orchester[n].feuer(0.5)
    yield 0.9
    r.lichter = list(grund)
    dirigent.schau(m + V(0, 300))
    r.sprich("PUBLIKUM", "ZUGABE!")
    r.blase(huhn, "GACK", 1.4)
    yield 2.2


@szene("pk_heimweg", "postkarte", "DER LANGE HEIMWEG", "Wer den Sprit vergisst, schiebt.", karte="staubtal_offen",
       dauer=11)
def _heimweg(r):
    f = r.feld(26, 9).kulisse()
    m = f.mitte
    r.ton, r.wetter = ABEND, "staub"
    w = r.wagen("buggy", f(5, 4), 0, 0, leer=True)
    schieber = r.trupp([w.pos + V(-38, -10), w.pos + V(-38, 10)], 0)
    vorn = r.figur(w.pos + V(70, 34), 0, "funker", "mp", 0)

    def schieben(dt):
        w.b.pos.x += 34 * dt
        for i, k in enumerate(schieber):
            k.gehe(w.pos + V(-34, -10 + 20 * i), gang=0.6).schau(w)
        vorn.gehe(w.pos + V(80, 36), gang=0.6)
        return True
    r.spur(schieben)
    r.kamera(w.pos, 0.6)
    r.folge(w, (30, 0))
    yield 1.4
    r.sprich("SCHIEBER", "Wie weit noch?")
    yield 2.2
    r.sprich("FUNKER", "Nur noch über den Hügel.")
    yield 2.4
    r.sprich("SCHIEBER", "Hier gibt es keine Hügel.")
    yield 2.2
    r.sprich("FUNKER", "Dann sind wir falsch.")
    r.fahrt(None, 2.4, 1.2)
    yield 2.6


@szene("pk_warten", "postkarte", "WARTESCHLEIFE", "Ihr Anruf ist uns wichtig.", karte="stellung", dauer=12.7)
def _warten(r):
    f = r.feld(14, 9)
    m = f.mitte
    r.wagen("funkwagen", m + V(-70, -10), 10, 0, leer=True)
    k = r.figur(m + V(10, 24), 0, "funker", "mp", 200)
    r.trupp([m + V(80, -40), m + V(100, 30)], 0)
    werfer = _stellung_fern(r, 1, 200)

    def musik(ziel, regie):
        for i in range(4):
            t = (regie.t * 0.7 + i * 0.25) % 1.0
            p = regie.b.kamera.zu_bild(m + V(-60 + 16 * math.sin(i * 2 + regie.t * 3), -30 - 60 * t))
            pygame.draw.circle(ziel, (250, 214, 130), p, 3)
            pygame.draw.line(ziel, (250, 214, 130), p + V(3, 0), p + V(3, -11), 1)
            pygame.draw.line(ziel, (250, 214, 130), p + V(3, -11), p + V(8, -8), 2)
    r.malen.append(musik)
    r.kamera(m, 0.55)
    r.fahrt(m, 9.0, 0.7)
    yield 0.8
    r.sprich("ANSAGE", "Sie sind auf Platz zwei der Warteschlange.")
    yield 3.0
    r.sprich("FUNKER", "Wir werden beschossen!", 3.0)
    yield 0.5
    # Man sieht auch, von wem.
    yield from _werferbild(r, werfer, 4)
    r.kamera(m, 0.62)
    r.fahrt(m, 6.0, 0.7)
    for i, (x, y) in enumerate(((120, -66), (-150, 62), (30, 92))):
        r.nach(0.3 + 0.7 * i, lambda x=x, y=y: r.rakete(m + V(x + 330, y - 210), m + V(x, y), 0.8, hoch=50, wucht=0.9))
    yield 2.4
    r.sprich("ANSAGE", "Sie sind auf Platz drei der Warteschlange.")
    r.blase(k, "...", 2.0)
    r.nach(1.6, lambda: r.rakete(m + V(250, -270), m + V(-96, -70), 0.9, hoch=60, wucht=0.9))
    yield 3.8
