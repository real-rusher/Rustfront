"""
DUSTFRONT - Die Abwurfkapsel fuer gerufene Waffen (seit 0.34.155)
===============================================================

Gewuenscht: gerufene Waffen sollen "anders spawnen und deutlich schneller ...
in einem kleinen, fuer ihre Groesse passenden quasi Hellpot kommen, was dann
kurz explodiert und die Waffe zuruecklaesst. Gib dir sehr, sehr viel Muehe bei
dem genauen Aussehen der Animation."

Der Ablauf (Zahlen in K.SCHLACHT kapsel):

1. **Markierung.** Die Abwurfzone mit ihren Fackeln steht nur `vorlauf`
   Sekunden (statt 6 s fuer Kisten).
2. **Fall.** Die Kapsel kommt beinahe senkrecht aus dem Himmel, immer
   schneller (`tempo`, `beschl`) - ein halbe Sekunde vom Bildrand bis zum
   Boden. Sie gluehst an der Nase, dahinter ein Feuerschweif, der in Rauch
   uebergeht, und am Boden waechst ihr Schatten. Von schraeg oben gesehen
   (wie alles, was in diesem Spiel hoch ist) steht sie aufrecht im Bild, der
   Schweif darueber.
3. **Einschlag** (`einschlag`, ein Effekt, den auch der Gast bekommt): ein
   Blitz, eine Staubwand, die ueber den Boden rollt, ein Ring, Erdbrocken,
   Funken, ein kleiner Krater, ein Ruck der Kamera. Die Kapsel steckt jetzt
   im Boden: ein achteckiger Koerper, oben vier Klappen mit den Streifen der
   Seite, in der Mitte ein Licht, das blinkt. Sie gluehst am Fuss nach und
   dampft aus den Fugen.
4. **Aufsprengen** nach `auf_nach` Sekunden (`auf`): ein heller Knall, die
   vier Klappen fliegen schraeg nach aussen, ueberschlagen sich, springen
   einmal auf und bleiben liegen; Rauch aus dem offenen Ring. In der Mitte
   liegt die Waffe (eine KampfBeute, die der Gastgeber genau jetzt setzt).
   Ring und Klappen bleiben `liegen` Sekunden, dann verblassen sie.

Groesse: je Waffe aus `groesse` (Laenge der Kapsel in Pixeln) - eine
Panzerbuechse braucht eine laengere Kapsel als ein Spulengewehr.

Alles, was man sieht, kommt aus diesen Daten: die Fallhoehe folgt allein aus
dem Alter (`hoehe`), die Effekte tragen Groesse, Seite und Richtung in einer
Zahl (`kodieren`). So sieht der Gast genau dasselbe wie der Gastgeber.
"""

from __future__ import annotations

import math

import pygame

from . import config as K

# Farben (Metall wie die Fahrzeuge, Warnfarbe wie an den Kisten).
_RUMPF = (78, 82, 78)
_RUMPF_HELL = (112, 116, 108)
_RUMPF_DUNKEL = (48, 50, 50)
_KANTE = (26, 26, 28)
_FUGE = (30, 30, 32)
_WARN = (222, 182, 62)
_BODEN_INNEN = (132, 128, 114)      # Bodenblech: hell, damit die Waffe darauf zu sehen ist
_GLUT = ((255, 248, 220), (255, 214, 120), (250, 150, 50), (210, 80, 30))


def daten() -> dict:
    return K.SCHLACHT["kapsel"]


def ist_kapsel(art: str) -> bool:
    """Kommt diese Art in einer Kapsel? Alle gerufenen Waffen, und seit
    0.34.164 auch Sanitaets- und Munitionsabwurf (gewuenscht: "sollen im
    Hellpod kommen") - die Kisten liegen dann im offenen Ring."""
    return isinstance(art, str) and (art.startswith("waffe_") or art in K.SCHLACHT["kapsel"]["kisten"])


def groesse(art: str) -> int:
    """Laenge der Kapsel fuer diese Art (Pixel)."""
    d = daten()
    return int(d["groesse"].get(art[6:] if art.startswith("waffe_") else art, d["groesse_vorgabe"]))


def fallzeit() -> float:
    """So lange faellt die Kapsel von `hoehe` bis zum Boden (s)."""
    d = daten()
    a, v, h = 0.5 * d["beschl"], d["tempo"], d["hoehe"]
    return (-v + math.sqrt(v * v + 4.0 * a * h)) / (2.0 * a)


def hoehe(alter: float) -> float:
    """Wie hoch sie nach `alter` Sekunden Fall noch ist (Pixel, >= 0)."""
    d = daten()
    t = max(0.0, float(alter))
    return max(0.0, d["hoehe"] - d["tempo"] * t - 0.5 * d["beschl"] * t * t)


def tempo(alter: float) -> float:
    d = daten()
    return d["tempo"] + d["beschl"] * max(0.0, float(alter))


def mit_lack(team: int, lack: str = "") -> int:
    """Seite und Lack (K.LADEN["lacke"], seit 0.34.224) in einer Zahl: ueberall,
    wo die Bilder der Kapsel eine Seite (-1, 0, 1) nehmen, geht auch die."""
    namen = list(K.LADEN["lacke"])
    nr = namen.index(lack) + 1 if lack in K.LADEN["lacke"] else 0
    return nr * 10 + max(-1, min(1, int(team)))


def seite_von(team: int) -> int:
    """Nur die Seite aus `mit_lack`."""
    return (int(team) + 1) % 10 - 1


def kodieren(laenge: int, team: int, winkel: float) -> float:
    """Groesse, Seite und Richtung in einer Zahl fuer Welt.explosion (die geht
    auf 0,1 gerundet an den Gast): Laenge * 1000 + (Seite + 1) * 100 + Winkel / 4.
    Der Lack (seit 0.34.224, `mit_lack`) steht davor: * 100000."""
    w = int(round((float(winkel) % 360.0) / 4.0)) % 90
    t = max(0, min(2, seite_von(team) + 1))
    lack = max(0, min(99, (int(team) + 1) // 10))
    return float(lack * 100000 + max(8, min(99, int(laenge))) * 1000 + t * 100 + w)


def dekodieren(code: float) -> tuple:
    c = int(round(float(code)))
    lack, c = c // 100000, c % 100000
    laenge = c // 1000
    team = lack * 10 + (c // 100) % 10 - 1
    winkel = (c % 100) * 4.0
    return max(8, laenge), team, winkel


def teamfarbe(team: int) -> tuple:
    team = seite_von(team)
    if 0 <= team < len(K.TEAMS["kombi"]):
        return tuple(K.TEAMS["kombi"][team]["hud"])
    return (200, 200, 190)


def _dunkler(farbe, f: float) -> tuple:
    return tuple(max(0, min(255, int(c * f))) for c in farbe)


def _achteck(mx: float, my: float, r: float, dreh: float = 22.5) -> list:
    return [(mx + r * math.cos(math.radians(dreh + 45 * i)),
             my + r * math.sin(math.radians(dreh + 45 * i))) for i in range(8)]


# ══════════════════════════════════════════════════════════════════
# Bilder (gemerkt - jede Kapsel wird je Groesse, Seite, Winkel einmal gemalt)
# ══════════════════════════════════════════════════════════════════

_MERK: dict = {}


def _merk(schluessel, bauen):
    s = _MERK.get(schluessel)
    if s is None:
        if len(_MERK) > 400:
            _MERK.clear()
        s = _MERK[schluessel] = bauen()
    return s


def _deckel(flaeche, mx: float, my: float, r: float, team: int, licht: bool, zu: bool) -> None:
    """Die Oberseite: Achteck mit vier Klappen, Streifen der Seite, Licht."""
    farbe = teamfarbe(team)
    aussen = _achteck(mx, my, r)
    # Je Flaeche des Achtecks heller oder dunkler (Licht von oben links).
    for i in range(8):
        a, b = aussen[i], aussen[(i + 1) % 8]
        mitte_w = 22.5 + 45 * i + 22.5
        hell = 0.84 + 0.22 * math.cos(math.radians(mitte_w - 225.0))
        pygame.draw.polygon(flaeche, _dunkler(_RUMPF, hell), [(mx, my), a, b])
    innen = _achteck(mx, my, r * 0.62)
    pygame.draw.polygon(flaeche, _RUMPF_HELL, innen)
    pygame.draw.polygon(flaeche, _dunkler(_RUMPF_HELL, 0.78), innen, 1)
    # Streifen der Seite: ein Band je Klappe nahe am Rand.
    for k in range(4):
        w0 = math.radians(45 + 90 * k - 26)
        w1 = math.radians(45 + 90 * k + 26)
        pkte = [(mx + r * 0.9 * math.cos(w0), my + r * 0.9 * math.sin(w0)),
                (mx + r * 0.9 * math.cos(w1), my + r * 0.9 * math.sin(w1)),
                (mx + r * 0.72 * math.cos(w1), my + r * 0.72 * math.sin(w1)),
                (mx + r * 0.72 * math.cos(w0), my + r * 0.72 * math.sin(w0))]
        pygame.draw.polygon(flaeche, farbe, pkte)
    # Warnecken (gelb) auf den Fugen.
    for k in range(4):
        w = math.radians(90 * k)
        p = (mx + r * 0.8 * math.cos(w), my + r * 0.8 * math.sin(w))
        pygame.draw.circle(flaeche, _WARN, (int(round(p[0])), int(round(p[1]))), max(1, int(r * 0.09)))
    # Die Fugen: ein Kreuz, das die vier Klappen trennt.
    if zu:
        for k in range(4):
            w = math.radians(90 * k)
            pygame.draw.line(flaeche, _FUGE, (mx + r * 0.2 * math.cos(w), my + r * 0.2 * math.sin(w)),
                             (mx + r * math.cos(w), my + r * math.sin(w)), 1)
    pygame.draw.polygon(flaeche, _KANTE, aussen, 1)
    # Die Luke in der Mitte mit dem Licht.
    rl = max(2, int(r * 0.22))
    pygame.draw.circle(flaeche, _RUMPF_DUNKEL, (int(mx), int(my)), rl)
    pygame.draw.circle(flaeche, _KANTE, (int(mx), int(my)), rl, 1)
    if licht:
        pygame.draw.circle(flaeche, (255, 255, 240), (int(mx), int(my)), max(1, rl - 2))
        pygame.draw.circle(flaeche, farbe, (int(mx), int(my)), max(1, rl - 1), 1)
    else:
        pygame.draw.circle(flaeche, _dunkler(farbe, 0.55), (int(mx), int(my)), max(1, rl - 2))


def bild_zu(laenge: int, team: int, licht: bool, winkel: float = 0.0) -> pygame.Surface:
    """Die geschlossene Kapsel von oben (seit 0.34.182 art_kapsel.rumpf)."""
    from . import art_kapsel
    return art_kapsel.rumpf(laenge, team, licht, winkel)


def bild_offen(laenge: int, team: int, winkel: float = 0.0) -> pygame.Surface:
    """Der offene Ring nach dem Aufsprengen (seit 0.34.182 art_kapsel.ring)."""
    from . import art_kapsel
    return art_kapsel.ring(laenge, team, winkel)


def klappe_punkte(laenge: int) -> list:
    """Eine der vier Klappen (ein Viertel des Deckels zwischen zwei Fugen),
    um ihre Mitte: innen am Rand der Luke, aussen zwei Ecken des Achtecks."""
    r = laenge * 0.5
    kante = r * math.cos(math.radians(22.5))       # wo die Fuge auf die Seite trifft
    luke = r * 0.22
    pk = [(luke, 0.0), (kante, 0.0),
          (r * math.cos(math.radians(22.5)), r * math.sin(math.radians(22.5))),
          (r * math.cos(math.radians(67.5)), r * math.sin(math.radians(67.5))),
          (0.0, kante), (0.0, luke)]
    mx = sum(p[0] for p in pk) / len(pk)
    my = sum(p[1] for p in pk) / len(pk)
    return [(x - mx, y - my) for x, y in pk]


# ══════════════════════════════════════════════════════════════════
# Zeichnen
# ══════════════════════════════════════════════════════════════════

def flug_zeichnen(ziel, boden, hub: float, laenge: int, team: int, alter: float, zeit: float,
                  winkel: float = 0.0) -> None:
    """Die fallende Kapsel einer gerufenen Waffe, von oben (seit 0.34.182 wie
    der Absprung, art_kapsel.fall): `hub` ist ihre Hoehe als Bildversatz wie
    bisher. Die Rauchspur steht senkrecht ueber ihr - sie faellt gerade."""
    from . import art_kapsel
    d = daten()
    anteil = max(0.0, min(1.0, hub / max(1.0, d["hoehe"] * K.SCHLACHT["abwurf"]["bild_hub"])))
    spur = [((boden[0], boden[1]), min(1.0, anteil + 0.07 * j), 0.035 * j) for j in range(1, 10)]
    art_kapsel.fall(ziel, boden, anteil, laenge, team, winkel, zeit, spur, eigen=False,
                    hub_px=d["hoehe"] * K.SCHLACHT["abwurf"]["bild_hub"])


def fx_zeichnen(ziel, f, x: float, y: float) -> None:
    """Die Teile der Kapsel im Effektsystem (effekte._zeichne), seit 0.34.182
    mit den Bildern aus art_kapsel (von oben)."""
    from . import art_kapsel as ak
    a = f.anteil
    laenge = int(f.r0)
    team = int(f.variante)
    # Die Kapsel eines Menschen (seit 0.34.183, absprung.py): dieselben Ablaeufe,
    # die schlichten Bilder (art_kapsel.hoellenkapsel).
    person = f.art.startswith("hk_")
    zu_bild = ak.hoellenkapsel if person else ak.rumpf
    if f.art in ("kapsel_zu", "hk_zu"):
        # Das Licht blinkt, schneller, je naeher das Aufsprengen.
        takt = 5.0 + 12.0 * a
        licht = int(f.alter * takt) % 2 == 0
        # Beim Einschlag ein kurzes Nachfedern: sie ist erst etwas groesser
        # (noch ueber dem Boden) und sackt dann ein.
        sack = math.exp(-f.alter * 10.0) * math.cos(f.alter * 34.0)
        d = int(laenge + 2 * max(0.0, sack) * 2)
        sch = ak._schatten(int(laenge * 0.62), 150)
        ziel.blit(sch, (int(x - sch.get_width() / 2 + 2), int(y - sch.get_height() / 2 + 3)))
        if person:
            # Stehend mit Hoehe (seit 0.34.183, art_kapsel.zylinder_zeichnen).
            # Das Nachfedern als Versatz nach oben statt groesser (seit
            # 0.34.222): jede Groesse war ein neues Bild, gebaut im Einschlag.
            ak.zylinder_zeichnen(ziel, x, y - 2 * max(0.0, sack) * 2, laenge, int(K.ABSPRUNG["hoehe"]),
                                 team, licht, ak._fall_winkel(f.winkel))
        else:
            s = zu_bild(d, team, licht, f.winkel)
            ziel.blit(s, (int(round(x - s.get_width() / 2)), int(round(y - s.get_height() / 2))))
        # Der Rand glueht nach, die ersten Zehntelsekunden.
        if f.alter < 0.6:
            g = 1.0 - f.alter / 0.6
            gl = ak._schein(int(laenge * 0.66), ak.GLUT[2], int(170 * g * g))
            ziel.blit(gl, (int(x - gl.get_width() / 2), int(y - gl.get_height() / 2)), special_flags=pygame.BLEND_RGB_ADD)
        if licht:
            ly = y - (int(K.ABSPRUNG["hoehe"]) if person else 0)
            lp = ak._schein(max(3, int(laenge * 0.16)), ak.teamfarbe(team), 150)
            ziel.blit(lp, (int(x - lp.get_width() / 2), int(ly - lp.get_height() / 2)), special_flags=pygame.BLEND_RGB_ADD)
    elif f.art in ("kapsel_offen", "hk_offen"):
        s = (ak.hoellenkapsel_boden if person else ak.ring)(laenge, team, f.winkel)
        if a > 0.82:
            s = s.copy()
            s.set_alpha(int(255 * (1.0 - a) / 0.18))
        ziel.blit(s, (int(round(x - s.get_width() / 2)), int(round(y - s.get_height() / 2))))
    elif f.art in ("klappe", "hk_teil"):
        # Ueberschlagen: eine Achse wird schmal und wieder breit.
        kipp = abs(math.cos(math.radians(f.winkel * 1.7))) if f.z > 0.5 else 1.0
        if person:
            # Wand und Deckel eines Viertels, mit Hoehe (seit 0.34.183).
            hoch = int(K.ABSPRUNG["hoehe"])
            if f.z > 1.0:
                sch = ak._schatten(max(3, int(laenge * 0.3)), 110)
                ziel.blit(sch, (int(x - sch.get_width() / 2 + 1), int(y + f.z - sch.get_height() / 2 + 2)))
            ak.zylinder_zeichnen(ziel, x, y - hoch * 0.5, laenge, hoch, team, False, 0.0, teil=int(f.r1) % 4,
                                 dreh=f.winkel - (45.0 + 90.0 * int(f.r1)),
                                 deck=int(255 * (1.0 - a) / 0.18) if a > 0.82 else 255)
            return
        s = (ak.hoellenkapsel_teil if person else ak.klappe)(laenge, team, int(f.r1), f.winkel - (45.0 + 90.0 * int(f.r1)), kipp)
        if f.z > 1.0:
            sch = ak._schatten(max(3, int(laenge * 0.2)), 110)
            ziel.blit(sch, (int(x - sch.get_width() / 2 + 1), int(y + f.z - sch.get_height() / 2 + 2)))
        if a > 0.82:
            s = s.copy()
            s.set_alpha(int(255 * (1.0 - a) / 0.18))
        ziel.blit(s, (int(round(x - s.get_width() / 2)), int(round(y - s.get_height() / 2))))


# ══════════════════════════════════════════════════════════════════
# Effekte (Welt.explosion -> effekte.ARTEN, beim Gast genauso)
# ══════════════════════════════════════════════════════════════════

def einschlag(welt, pos, ebene: int, code: float, person: bool = False) -> None:
    """Die Kapsel schlaegt ein und steckt im Boden. `person`: die Kapsel eines
    Menschen (absprung.py) - sie steckt `steckt` Sekunden statt `auf_nach`."""
    from . import effekte as fx
    laenge, team, winkel = dekodieren(code)
    d = daten()
    x, y = float(pos[0]), float(pos[1])
    r = fx._rnd(pos, 21)
    fx.blitz(welt, x, y, 4, ebene, laenge * 1.6, 0.08)
    welt.lichtblitz(pygame.Vector2(x, y), ebene, laenge * 1.2)
    # Staub, der ueber den Boden rollt, und ein Ring.
    fx.staubwand(welt, r, x, y, ebene, laenge * 0.6, 14, "staub", tempo=230.0, groesse=(5, 10), dauer=1.4)
    fx.ring(welt, x, y, ebene, laenge * 0.4, laenge * 2.2, 0.4, (236, 220, 182))
    fx.ring(welt, x, y, ebene, laenge * 0.3, laenge * 1.3, 0.25, (255, 236, 200))
    fx.brockenwurf(welt, r, x, y, 4, ebene, 10, 170.0, "erde", (1, 3), hoch=(0.5, 1.3), liegen=3.0)
    fx.funken(welt, r, x, y, 6, ebene, 14, 260.0, 0.35, farbe=(255, 210, 140), hoch=0.5)
    fx.rauch(welt, r, x, y, 3, ebene, "staub", laenge * 0.3, laenge * 0.9, 1.6, vz=20.0, zaeh=2.0)
    welt.krater(pygame.Vector2(x, y), ebene, laenge * 0.5, int(abs(x) * 7 + abs(y) * 13))
    # Die Kapsel selbst, bis sie aufgeht.
    steckt = K.ABSPRUNG["steckt"] if person else d["auf_nach"]
    f = fx.Fx("hk_zu" if person else "kapsel_zu", x, y, 0.0, ebene, steckt)
    f.r0 = laenge
    f.variante = team
    f.winkel = winkel
    fx._neu(welt, f)
    # Dampf aus den Fugen, nacheinander.
    for i in range(5):
        w = math.radians(90 * (i % 4) + r.uniform(-20, 20))
        fx.rauch(welt, r, x + math.cos(w) * laenge * 0.4, y + math.sin(w) * laenge * 0.4 - laenge * 0.3,
                 6, ebene, "grau", 2, r.uniform(4, 7), r.uniform(0.6, 0.9), vz=r.uniform(18, 30),
                 zaeh=2.0, verzoegert=i * steckt / 6.0, dicht=0.6)
    welt.ruckeln(4.5, "explosion", pygame.Vector2(x, y), ebene)
    welt.klang("einschlag", 0.75, pygame.Vector2(x, y), ebene)
    welt.klang("buggy_aufprall", 0.6, pygame.Vector2(x, y), ebene)


def auf(welt, pos, ebene: int, code: float, person: bool = False) -> None:
    """Die Kapsel sprengt ihre Klappen ab: die Waffe liegt frei. `person`: die
    Kapsel eines Menschen - Wand und Decke fliegen in vier Teilen weg."""
    from . import effekte as fx
    laenge, team, winkel = dekodieren(code)
    d = daten()
    x, y = float(pos[0]), float(pos[1])
    r = fx._rnd(pos, 22)
    fx.blitz(welt, x, y, 8, ebene, laenge * 1.3, 0.06)
    fx.funken(welt, r, x, y, 8, ebene, 16, 220.0, 0.3, farbe=(255, 236, 180), hoch=0.7)
    fx.rauch(welt, r, x, y, 6, ebene, "grau", laenge * 0.25, laenge * 0.8, 1.2, vz=30.0, zaeh=2.2)
    fx.ring(welt, x, y, ebene, laenge * 0.3, laenge * 1.5, 0.3, (230, 230, 230))
    # Der Ring, der liegen bleibt.
    f = fx.Fx("hk_offen" if person else "kapsel_offen", x, y, 0.0, ebene, d["liegen"])
    f.r0 = laenge
    f.variante = team
    f.winkel = winkel
    f.boden = True
    fx._neu(welt, f)
    # Die vier Klappen fliegen schraeg nach aussen.
    for k in range(4):
        w = math.radians(45 + 90 * k + winkel + r.uniform(-12, 12))
        v = r.uniform(70, 120) * (laenge / 30.0)
        kl = fx.Fx("hk_teil" if person else "klappe", x + math.cos(w) * laenge * 0.25, y + math.sin(w) * laenge * 0.25,
                   laenge * 0.3, ebene, d["liegen"])
        kl.r0 = laenge
        kl.r1 = float(k)             # welche der vier Klappen (art_kapsel.klappe)
        kl.variante = team
        kl.vx, kl.vy = math.cos(w) * v, math.sin(w) * v
        kl.vz = r.uniform(110, 160)
        kl.g = 560.0
        kl.zaeh = 1.2
        kl.winkel = 45 + 90 * k + winkel
        kl.dreh = r.choice((-1, 1)) * r.uniform(420, 720)
        kl.prallt = True
        kl.liegt = d["liegen"] - 1.0
        fx._neu(welt, kl)
    # Rauch steigt noch eine Weile aus dem offenen Ring.
    for i in range(4):
        fx.rauch(welt, r, x, y, 4, ebene, "grau", 2, r.uniform(5, 8), r.uniform(1.4, 2.0),
                 vz=r.uniform(10, 18), zaeh=1.8, verzoegert=0.3 + i * 0.6, dicht=0.5)
    welt.ruckeln(2.5, "explosion", pygame.Vector2(x, y), ebene)
    welt.klang("knaller", 0.85, pygame.Vector2(x, y), ebene)
    # Kein helles "Ping" mehr dazu (seit 0.34.201, gewuenscht: "dieses eine
    # hohe Geraeusch, dieses Ping, das kann komplett raus").
