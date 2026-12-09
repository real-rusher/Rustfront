"""
DUSTFRONT - Der Kampfhubschrauber, gezeichnet (seit 0.34.187)
=============================================================

Gewuenscht: "ein staerker gepanzerter Kampfheli, mehrere Waffensysteme,
vom Apache inspiriert, im Stil vom Tragschrauber, weit groesser".

Gezeichnet wie der Tragschrauber (art_neue_fahrzeuge.py): dieselbe
Zeichenflaeche (`_Blatt`, vierfach gross, weich verkleinert, dunkler Rand),
Licht von oben links, Staub und Rost - aber gut doppelt so lang. Er schaut
nach +x, die Rotormitte liegt in der Bildmitte.

**Rumpf** (`kampfheli`, 224 x 224): schmaler Rumpf mit Tandemkanzel
(Schuetze vorn, Pilot hinten und hoeher), Sensorkopf an der Nase, zwei
Triebwerke auf den Schultern mit Abgaskaesten, die seitlich ablenken,
Stummelfluegel mit je einem Raketenkasten innen und einer Schiene fuer
Lenkraketen aussen, langer Heckausleger mit Hoehenflosse, Seitenflosse und
Heckrotor links. Gepanzert: verschraubte Platten an Nase, Kanzel,
Seitenkaesten und Triebwerken. Ein paar Bleche sind schon ersetzt und
tragen noch Mennige - wie der Tragschrauber. Die Mannschaft sieht man am
Streifen um den Heckausleger und an den Fluegelspitzen; der Pilot sitzt
hinter getoentem Glas.

Eigene Bilder, weil sie sich bewegen oder verschwinden:
* `kampfheli_rotor_N` - vier Blaetter, verwischt, sechs Stellungen
  (die vier Blaetter wiederholen sich nach 90 Grad), mit Radarkuppel auf
  dem Mast; `kampfheli_rotor_still` steht, wenn niemand drin sitzt.
* `kampfheli_kanone` - die Kettenkanone im Kinnturm; sie dreht zum Zeiger
  und liegt UNTER dem Rumpf, man sieht nur, was vorsteht.
* `kampfheli_lenkrakete` - je zwei auf jeder Schiene, unter dem Fluegel;
  abgeschossen fehlen sie.
"""

from __future__ import annotations

import math
import random

import pygame

from . import config as K
from .art_fahrzeuge import GROESSE, _SS, _Blatt, _kombi_fahrer, _staub
from .art_neue_fahrzeuge import (GLAS_DK, TS_DK, TS_HELL, TS_LACK, _NEUTRAL, _halb_durch,
                                 _insasse, _umriss_schatten)
from .core import platzhalter

G = GROESSE
N = 224                    # Bildmass des Rumpfs
N_ROTOR = 192              # Bildmass des Rotors

# Oliv, ausgeblichen und staubig
KH_LACK = (98, 104, 70)
KH_DK = (38, 42, 28)
KH_HELL = (138, 144, 100)
KH_LICHT = (168, 172, 128)
KH_SCHATTEN = (74, 80, 52)
KH_FUGE = (60, 64, 42)
# Die Panzerplatten etwas grauer, damit man sie als aufgesetzt liest
PL_LACK = (104, 106, 82)
PL_DK = (44, 46, 34)
PL_HELL = (146, 148, 118)
METALL = (150, 146, 138)
METALL_DK = (58, 56, 52)
METALL_HELL = (196, 192, 182)
GELB = (214, 178, 72)
GLAS = (96, 146, 160)
_STAUB = [(150, 142, 104), (124, 118, 84), (172, 164, 124), (104, 96, 66)]

# Wo was sitzt (Entwurfspixel, +x vorn, +y rechts) - das Fahrzeug
# (fahrzeug.Kampfheli) braucht dieselben Stellen fuer Muendungen und
# Raketen: K.KAMPFHELI uebernimmt sie von hier nicht, damit die Werte in
# config.py stehen; die Tests vergleichen beides.
KANONE_ORT = (34.0, 0.0)
RAKETEN_ORT = (16.6,)                       # Raketenkasten, quer (je Seite)
SCHIENE_ORT = (24.4,)                       # Lenkraketen-Schiene, quer
LENKRAKETEN = ((3.0, -22.8), (3.0, -26.0), (3.0, 22.8), (3.0, 26.0))


# ──────────────────────────────── kleine Helfer

def _koerper(b, profil, dk, lack, hell, schatten, licht=None, rand=0.7):
    """Ein runder Koerper laengs x (Rumpf, Ausleger, Gondel), von oben.

    `profil` = [(x, y_oben, y_unten)] von vorn nach hinten. Dunkler Rand,
    Lack, oben (Licht von oben links) ein heller Streifen, unten ein
    dunkler - so liest man ihn als Zylinder, nicht als Blech."""
    oben = [(x, yo) for x, yo, yu in profil]
    unten = [(x, yu) for x, yo, yu in reversed(profil)]
    b.poly(dk, oben + unten)
    innen_o = [(x, yo + rand) for x, yo, yu in profil]
    innen_u = [(x, yu - rand) for x, yo, yu in reversed(profil)]
    b.poly(lack, innen_o + innen_u)
    # Schattenseite: das untere Drittel
    sch_o = [(x, yo + (yu - yo) * 0.66) for x, yo, yu in profil]
    b.poly(schatten, sch_o + innen_u)
    # Lichtseite: ein Band im oberen Viertel
    li_o = [(x, yo + rand + (yu - yo) * 0.08) for x, yo, yu in profil]
    li_u = [(x, yo + (yu - yo) * 0.3) for x, yo, yu in reversed(profil)]
    b.poly(hell, li_o + li_u)
    if licht is not None:
        glanz_o = [(x, yo + (yu - yo) * 0.14) for x, yo, yu in profil[1:-1]]
        glanz_u = [(x, yo + (yu - yo) * 0.2) for x, yo, yu in reversed(profil[1:-1])]
        if len(glanz_o) >= 2:
            b.poly(licht, glanz_o + glanz_u)


def _sym(profil):
    """Ein Profil aus (x, halbe Breite)."""
    return [(x, -h, h) for x, h in profil]


def _platte(b, umriss, dk=PL_DK, lack=PL_LACK, hell=PL_HELL, nieten=True, rnd=None):
    """Eine aufgeschraubte Panzerplatte: Rand, Lack, Lichtkante oben, Schrauben."""
    b.poly(dk, umriss)
    cx = sum(p[0] for p in umriss) / len(umriss)
    cy = sum(p[1] for p in umriss) / len(umriss)
    innen = [(cx + (x - cx) * 0.86, cy + (y - cy) * 0.8) for x, y in umriss]
    b.poly(lack, innen)
    # Lichtkante: die obere Haelfte der Innenflaeche, schmal
    oben = sorted(innen, key=lambda p: p[1])[:2]
    oben.sort()
    if len(oben) == 2:
        b.linie(hell, oben[0], oben[1], 0.45)
    if nieten:
        for x, y in innen:
            b.kreis((30, 32, 24), (cx + (x - cx) * 0.82, cy + (y - cy) * 0.72), 0.42)
            b.kreis(PL_HELL, (cx + (x - cx) * 0.82 - 0.12, cy + (y - cy) * 0.72 - 0.12), 0.2)


def _nietreihe(b, a, e, n, farbe=(36, 38, 26), r=0.34):
    for i in range(n):
        t = (i + 0.5) / n
        p = (a[0] + (e[0] - a[0]) * t, a[1] + (e[1] - a[1]) * t)
        b.kreis(farbe, p, r)
        b.kreis(KH_LICHT, (p[0] - 0.1, p[1] - 0.12), r * 0.45)


def _team_farbe(fahrer):
    """Die Farbe der Mannschaft des Insassen (Streifen am Heck), oder None."""
    if fahrer is None:
        return None
    name = None
    if isinstance(fahrer, dict):
        name = fahrer.get("team")
    elif isinstance(fahrer, tuple) and len(fahrer) >= 4:
        name = fahrer[3]
    for kombi in K.TEAMS["kombi"]:
        if kombi["name"] == name:
            return kombi["rumpf"], kombi["kante"], kombi["akzent"]
    return None


def _russ(b, rnd, x0, y0, richtung, laenge, breite):
    """Russ hinter einem Abgaskasten: halb durchsichtige, dunkle Flecken,
    die nach hinten duenner werden."""
    def z():
        for i in range(18):
            t = rnd.uniform(0.0, 1.0)
            x = x0 + richtung[0] * laenge * t + rnd.uniform(-0.6, 0.6)
            y = y0 + richtung[1] * laenge * t + rnd.uniform(-breite, breite) * (0.4 + t)
            a = int(150 * (1.0 - t) + 30)
            b.kreis((20, 18, 16, a), (x, y), rnd.uniform(0.6, 1.4) * (1.0 - 0.4 * t))
    _halb_durch(b, z)


# ──────────────────────────────── Teile

def _fluegel(b, sy, rnd, team):
    """Ein Stummelfluegel (sy = -1 links, +1 rechts) mit Raketenkasten innen
    und Schiene aussen. Die Lenkraketen selbst kommen als eigenes Bild
    darunter (sie fehlen, wenn sie weg sind). Der Fluegel ist schmal: Kasten
    und Raketen ragen weit vor und hinter ihm hervor."""
    # Der Raketenkasten haengt unter dem Fluegel: zuerst zeichnen
    ry = RAKETEN_ORT[0] * sy
    _koerper(b, [(14.6, ry - 1.2, ry + 1.2), (14.0, ry - 2.4, ry + 2.4), (12.8, ry - 3.0, ry + 3.0),
                 (-9.6, ry - 3.0, ry + 3.0), (-11.6, ry - 2.2, ry + 2.2), (-12.4, ry - 1.0, ry + 1.0)],
             (18, 20, 16), (62, 66, 54), (92, 98, 82), (44, 46, 38), (126, 132, 114), rand=0.55)
    # Vorn die Muendungen: ein Ring mit der Wabe aus Rohren, schraeg von oben
    b.ellipse((26, 26, 22), 12.6, ry - 2.7, 2.4, 5.4)
    b.ellipse((54, 54, 46), 13.0, ry - 2.3, 1.6, 4.6)
    for dy in (-1.7, -0.6, 0.6, 1.7):
        b.kreis((10, 10, 8), (13.9, ry + dy), 0.42)
    for dy in (-1.15, 0.0, 1.15):
        b.kreis((10, 10, 8), (13.2, ry + dy), 0.4)
    b.linie(METALL, (12.4, ry - 2.8), (12.4, ry + 2.8), 0.35)
    # Spannbaender und Kennband
    for x in (7.6, -6.6):
        b.linie((34, 36, 26), (x, ry - 3.0), (x, ry + 3.0), 0.9)
        b.linie((150, 152, 120), (x - 0.35, ry - 2.6), (x - 0.35, ry - 1.0), 0.3)
    b.rect(GELB, 9.4, ry - 3.0, 1.2, 6.0)
    b.rect((40, 34, 20), 9.4, ry - 3.0, 1.2, 0.6)
    # Der Fluegel selbst: schmal, die Spitze etwas schmaler
    y0, y1 = 7.0 * sy, 28.6 * sy
    fl = [(5.0, y0), (4.2, y1), (-2.0, y1), (-2.8, y0)]
    b.poly(KH_DK, fl)
    b.poly(KH_LACK, [(4.4, y0), (3.7, y1 - 0.5 * sy), (-1.5, y1 - 0.5 * sy), (-2.2, y0)])
    b.poly(KH_HELL, [(4.4, y0), (3.7, y1 - 0.5 * sy), (2.4, y1 - 0.5 * sy), (3.0, y0)])
    b.linie(KH_LICHT, (4.0, y0), (3.4, y1 - 0.9 * sy), 0.35)
    b.poly(KH_SCHATTEN, [(-0.8, y0), (-0.4, y1 - 0.5 * sy), (-1.5, y1 - 0.5 * sy), (-2.2, y0)])
    b.linie(KH_FUGE, (0.0, y0 + 1.6 * sy), (0.2, y1 - 1.6 * sy), 0.3)
    _nietreihe(b, (3.2, y0 + 1.0 * sy), (2.8, y1 - 1.4 * sy), 10)
    # Ein ersetztes Blech in Mennige (wie der Tragschrauber)
    if sy > 0:
        b.poly(TS_DK, [(2.6, 18.6), (2.4, 21.4), (-1.0, 21.4), (-1.0, 18.6)])
        b.poly(TS_LACK, [(2.3, 18.9), (2.1, 21.1), (-0.7, 21.1), (-0.7, 18.9)])
        b.linie(TS_HELL, (2.0, 19.1), (1.9, 20.9), 0.3)
    # Pylon der Schiene; die Schiene ragt vorn heraus
    sy_ = SCHIENE_ORT[0] * sy
    b.rect((26, 26, 22), -6.4, sy_ - 0.8, 16.6, 1.6, 0.5)
    b.rect((84, 82, 76), -6.0, sy_ - 0.45, 15.8, 0.9, 0.4)
    # Fluegelspitze: Taeuschkoerper-Werfer und Positionslicht
    sp = [(4.0, y1), (4.0, y1 + 1.4 * sy), (3.0, y1 + 2.0 * sy), (-2.2, y1 + 2.0 * sy), (-2.2, y1)]
    b.poly((30, 32, 24), sp)
    b.poly((80, 84, 60), [(3.4, y1 + 0.3 * sy), (3.4, y1 + 1.1 * sy), (2.7, y1 + 1.6 * sy),
                          (-1.8, y1 + 1.6 * sy), (-1.8, y1 + 0.3 * sy)])
    for i in range(4):
        b.kreis((18, 18, 14), (2.2 - i * 1.15, y1 + 0.95 * sy), 0.34)
    licht = (230, 60, 50) if sy < 0 else (80, 220, 110)
    b.kreis((30, 24, 20), (4.4, y1 + 0.7 * sy), 0.65)
    b.kreis(licht, (4.4, y1 + 0.7 * sy), 0.45)
    b.kreis((255, 250, 230), (4.3, y1 + 0.6 * sy), 0.16)


def _triebwerk(b, sy, rnd):
    """Ein Triebwerk auf der Schulter: Gondel mit Einlauf vorn, Panzerplatte
    an der Seite, hinten der Abgaskasten, der die heisse Luft seitlich und
    nach oben ablenkt (gegen Hitzesucher)."""
    yc = 10.0 * sy
    # Abgaskasten, schraeg nach aussen
    a = math.radians(24.0 * sy)
    def rot(x, y):
        dx, dy = x + 15.0, y - yc
        return (-15.0 + dx * math.cos(a) - dy * math.sin(a), yc + dx * math.sin(a) + dy * math.cos(a))
    kasten = [rot(x, yc + y) for x, y in ((-15.0, -2.8), (-22.6, -2.4), (-23.4, -1.4), (-23.4, 1.4),
                                          (-22.6, 2.4), (-15.0, 2.8))]
    b.poly(KH_DK, kasten)
    b.poly((70, 72, 54), [rot(x, yc + y) for x, y in ((-15.4, -2.2), (-22.2, -1.9), (-22.8, -1.0),
                                                      (-22.8, 1.0), (-22.2, 1.9), (-15.4, 2.2))])
    for i in range(4):
        x = -16.6 - i * 1.6
        b.linie((40, 40, 32), rot(x, yc - 1.8), rot(x, yc + 1.8), 0.35)
    b.poly((14, 12, 10), [rot(x, yc + y) for x, y in ((-21.8, -1.6), (-23.0, -1.0), (-23.0, 1.0),
                                                      (-21.8, 1.6))])
    b.poly((70, 34, 20), [rot(x, yc + y) for x, y in ((-22.4, -0.8), (-22.9, -0.5), (-22.9, 0.5),
                                                      (-22.4, 0.8))])
    _russ(b, rnd, *rot(-23.6, yc), (math.cos(math.radians(180 + 24 * sy)),
                                    math.sin(math.radians(180 + 24 * sy))), 8.0, 1.2)
    # Die Gondel
    prof = [(7.6, yc - 1.6, yc + 1.6), (7.0, yc - 3.0, yc + 3.0), (5.0, yc - 3.6, yc + 3.6),
            (-10.0, yc - 3.6, yc + 3.6), (-14.0, yc - 3.2, yc + 3.2), (-16.0, yc - 2.6, yc + 2.6)]
    _koerper(b, prof, KH_DK, KH_LACK, KH_HELL, KH_SCHATTEN, KH_LICHT)
    # Einlauf: Haube mit Sieb davor
    b.ellipse((22, 22, 18), 5.6, yc - 2.8, 2.6, 5.6)
    b.ellipse((60, 60, 52), 6.2, yc - 2.2, 1.6, 4.4)
    for dy in (-1.4, 0.0, 1.4):
        b.linie((96, 94, 86), (6.4, yc + dy), (7.6, yc + dy), 0.22)
    b.kreis((110, 106, 98), (6.9, yc), 0.6)
    # Panzerplatte auf der Aussenseite, mit Schrauben
    yo = yc + 0.8 * sy
    yu = yc + 3.4 * sy
    _platte(b, [(3.6, min(yo, yu)), (3.6, max(yo, yu)), (-9.6, max(yo, yu)), (-9.6, min(yo, yu))])
    # Wartungsklappen, Fugen, Griffe
    b.linie(KH_FUGE, (-1.0, yc - 2.8), (-1.0, yc + 2.8), 0.3)
    b.linie(KH_FUGE, (-11.4, yc - 3.0), (-11.4, yc + 3.0), 0.3)
    b.rect((52, 56, 38), -7.6, yc - 2.4 * sy - 0.5, 3.0, 1.0, 0.3)
    _staub(b, rnd, 10, -12, 5, yc - 2.6, yc + 2.6, _STAUB)


def _kanzel(b, fahrer, rnd, schuetze=None):
    """Die Tandemkanzel: vorn der Schuetze (sein Zielgeraet), hinten und
    hoeher der Pilot. Flache Scheiben in schweren Rahmen, getoent; der
    Pilot schimmert durch."""
    # Kanzelwanne (dunkel, darin die Sitze)
    wanne = [(41.0, -2.6), (39.4, -4.2), (30.0, -4.8), (28.2, -5.4), (13.0, -5.6), (12.0, -4.6),
             (12.0, 4.6), (13.0, 5.6), (28.2, 5.4), (30.0, 4.8), (39.4, 4.2), (41.0, 2.6)]
    b.poly((24, 24, 20), wanne)
    b.poly((44, 44, 38), [(x * 0.97 + 0.6, y * 0.86) for x, y in wanne])
    # Hinten: der Pilot (oder sein leerer Sitz)
    if fahrer is None:
        b.rect((40, 36, 30), 15.0, -3.4, 7.0, 6.8, 1.6)
        b.rect((92, 70, 50), 15.6, -2.8, 5.6, 5.6, 1.3)
        b.linie((60, 46, 34), (16.4, -2.6), (16.4, 2.6), 0.4)
    else:
        _insasse(b, fahrer, 19.4, 0.0, arme=6)
    # Vorn: der Schuetzensitz mit dem Zielgeraet davor
    b.rect((40, 36, 30), 31.0, -3.0, 5.2, 6.0, 1.4)
    b.rect((86, 66, 48), 31.5, -2.5, 4.2, 5.0, 1.1)
    b.rect((26, 26, 24), 36.0, -1.8, 3.0, 3.6, 0.6)
    b.rect((70, 72, 70), 36.3, -1.4, 2.4, 2.8, 0.5)
    b.kreis((120, 200, 210), (38.0, 0.0), 0.5)
    if schuetze is not None:
        # Seit 0.34.189 hier, unter Glas und Rahmen wie der Pilot (vorher
        # eine Auflage obendrauf: er sass sichtbar ueber der Scheibe). Die
        # vordere Kanzel ist schmaler als seine Schultern: was ueber die
        # Wanne hinausragt, wird weggeschnitten - sonst stuende er als zwei
        # Beulen seitlich aus dem Rumpf.
        vorher = b.s.copy()
        _insasse(b, schuetze, 33.4, 0.0, arme=5)
        rahmen = _Blatt(b.n, b.g)
        rahmen.poly((255, 255, 255), [(x * 0.97 + 0.6, y * 0.86) for x, y in wanne])
        aussen = pygame.mask.from_surface(rahmen.s, 100)
        aussen.invert()
        mit = b.s.copy()
        aussen.to_surface(b.s, setsurface=vorher, unsetsurface=mit)
    # Glas: getoent, halb durchsichtig - darunter sieht man den Piloten
    def glas():
        b.poly(GLAS + (150,), [(40.4, -2.2), (39.0, -3.8), (30.4, -4.4), (30.4, 4.4), (39.0, 3.8),
                               (40.4, 2.2)])
        b.poly(GLAS + (120,), [(28.6, -5.0), (13.6, -5.2), (12.6, -4.2), (12.6, 4.2), (13.6, 5.2),
                               (28.6, 5.0)])
        # Spiegelung: ein heller Streif schraeg ueber jede Scheibe
        b.poly((236, 246, 246, 110), [(38.6, -3.4), (37.0, -3.6), (33.4, -0.6), (35.0, -0.4)])
        b.poly((236, 246, 246, 90), [(26.0, -4.6), (23.6, -4.8), (17.6, -0.8), (20.0, -0.6)])
        b.poly((236, 246, 246, 60), [(16.0, -4.8), (15.0, -4.8), (13.4, -3.4), (14.4, -3.4)])
    _halb_durch(b, glas)
    # Rahmen: Mittelsteg, Querbuegel, Seitenrahmen
    rahmen = (34, 36, 26)
    b.linien(rahmen, [(41.0, -2.4), (39.4, -4.0), (30.0, -4.6), (28.4, -5.2), (13.2, -5.4),
                      (12.2, -4.4)], 0.8)
    b.linien(rahmen, [(41.0, 2.4), (39.4, 4.0), (30.0, 4.6), (28.4, 5.2), (13.2, 5.4),
                      (12.2, 4.4)], 0.8)
    b.linie(rahmen, (12.2, -4.4), (12.2, 4.4), 0.9)
    b.linie(rahmen, (29.4, -5.0), (29.4, 5.0), 1.0)            # zwischen den Plaetzen
    b.linie(rahmen, (40.6, -2.4), (40.6, 2.4), 0.8)
    b.linie(rahmen, (35.0, -4.3), (35.0, 4.3), 0.5)
    b.linie(rahmen, (21.0, -5.3), (21.0, 5.3), 0.5)
    for y in (-2.2, 2.2):
        b.linie(rahmen, (30.0, y), (40.0, y * 0.9), 0.35)
        b.linie(rahmen, (13.0, y * 1.1), (28.8, y * 1.1), 0.35)
    b.linien((150, 152, 120), [(39.2, -3.6), (30.2, -4.2)], 0.25)
    b.linien((150, 152, 120), [(28.2, -4.8), (13.4, -5.0)], 0.25)


def schuetze_zeichnen(fahrer) -> pygame.Surface:
    """Der Schuetze vorn in der Kanzel (seit 0.34.188), als Auflage auf den
    Rumpf. Seit 0.34.189 genau die Pixel, in denen sich der Heli mit Schuetze
    vom leeren unterscheidet: er sitzt in der Wanne, unter getoentem Glas,
    Spiegelung und Rahmen - wie der Pilot -, und der Rest bleibt der Rumpf
    darunter (mit oder ohne Pilot)."""
    leer = kampfheli_zeichnen(None)
    mit = kampfheli_zeichnen(None, schuetze=fahrer)
    raus = pygame.Surface(mit.get_size(), pygame.SRCALPHA)
    breit, hoch = mit.get_size()
    # Die Schultern schneidet schon _kanzel an der Wanne ab: alles, was sich
    # unterscheidet, ist der Schuetze unter dem Glas. Pixel fuer Pixel (einmal
    # beim Laden, 224 x 224): ohne numpy, das nicht ueberall da ist.
    for y in range(hoch):
        for x in range(breit):
            farbe = mit.get_at((x, y))
            if farbe != leer.get_at((x, y)):
                raus.set_at((x, y), farbe)
    return raus


def _sensorkopf(b):
    """Die Nase: der drehbare Sensorkopf mit zwei Fenstern, darueber das
    Nachtsichtgeraet des Piloten."""
    b.rect((26, 28, 22), 43.4, -4.8, 6.4, 9.6, 2.4)
    b.rect((76, 80, 60), 43.8, -4.4, 5.6, 8.8, 2.0)
    b.rect((110, 114, 86), 44.2, -4.0, 4.0, 2.2, 1.0)
    b.rect((56, 60, 44), 44.2, 2.0, 5.0, 2.0, 0.8)
    for y in (-2.0, 1.4):
        b.rect((14, 16, 18), 48.4, y - 0.9, 1.6, 1.8, 0.5)
        b.rect((60, 110, 120), 48.8, y - 0.6, 0.9, 1.2, 0.3)
        b.kreis((210, 240, 240), (49.1, y - 0.3), 0.22)
    # Pilotennachtsicht oben auf der Nase
    b.rect((26, 28, 22), 41.0, -1.6, 3.2, 3.2, 1.0)
    b.rect((90, 94, 72), 41.3, -1.3, 2.6, 2.6, 0.8)
    b.kreis((14, 16, 18), (43.6, 0.0), 0.7)


def kampfheli_zeichnen(fahrer=None, schuetze=None) -> pygame.Surface:
    """Der Kampfhubschrauber von oben, ohne Rotor, Kinnkanone und Lenkraketen
    (eigene Bilder). 224 x 224, Rotormitte in der Bildmitte. Mit `fahrer`
    sitzt der Pilot hinten in der Kanzel und das Heck traegt den Streifen
    seiner Mannschaft."""
    b = _Blatt(N, G)
    rnd = random.Random(9187)
    team = _team_farbe(fahrer)
    # Fahrwerk: die Raeder schauen unter den Seitenkaesten hervor
    for sy in (-1, 1):
        b.rect((20, 18, 16), 17.0, sy * 10.4 - 1.4, 5.2, 2.8, 1.2)
        b.rect((58, 54, 48), 17.5, sy * 10.4 - 0.9, 4.2, 1.8, 0.8)
        b.rohr((19.6, sy * 7.0), (19.6, sy * 9.6), 0.9, METALL, METALL_DK)
    # Hoehenflosse am Ende des Auslegers (unter dem Ausleger)
    hf = [(-55.0, -1.0), (-56.0, -10.6), (-57.4, -11.4), (-61.6, -11.4), (-62.0, -10.2),
          (-61.4, -1.0), (-61.4, 1.0), (-62.0, 10.2), (-61.6, 11.4), (-57.4, 11.4), (-56.0, 10.6),
          (-55.0, 1.0)]
    b.poly(KH_DK, hf)
    b.poly(KH_LACK, [(x * 0.99 - 0.3, y * 0.9) for x, y in hf])
    b.poly(KH_HELL, [(-55.8, -1.0), (-56.6, -10.0), (-57.8, -10.2), (-57.4, -1.0)])
    b.linie(KH_FUGE, (-59.6, -9.6), (-59.6, 9.6), 0.3)
    for sy in (-1, 1):
        b.rect(GELB, -61.2, sy * 10.6 - 0.4, 3.4, 0.8)
    # Fluegel samt Raketenkaesten
    for sy in (-1, 1):
        _fluegel(b, sy, rnd, team)
    # Heckausleger
    _koerper(b, [(-14.0, -4.4, 4.4), (-22.0, -3.4, 3.4), (-40.0, -2.6, 2.6), (-56.0, -2.0, 2.0),
                 (-62.4, -1.7, 1.7), (-64.0, -1.0, 1.0)],
             KH_DK, KH_LACK, KH_HELL, KH_SCHATTEN, KH_LICHT)
    for x in (-26.0, -34.0, -44.0, -52.0):
        b.linie(KH_FUGE, (x, -2.6), (x, 2.6), 0.3)
    _nietreihe(b, (-22.0, -1.9), (-56.0, -1.4), 16)
    _nietreihe(b, (-22.0, 2.1), (-56.0, 1.6), 16, (30, 32, 22))
    # Antenne und Warnempfaenger auf dem Ausleger
    b.rohr((-30.0, 0.0), (-36.0, -0.6), 0.6, (60, 60, 54), (24, 24, 20))
    b.rect((30, 32, 24), -47.0, -1.2, 2.4, 2.4, 0.8)
    b.kreis((140, 40, 34), (-45.8, 0.0), 0.5)
    # Mannschaftsstreifen um den Ausleger
    if team is not None:
        b.poly(team[1], [(-37.2, -2.8), (-41.6, -2.6), (-41.6, 2.6), (-37.2, 2.8)])
        b.poly(team[0], [(-37.6, -2.3), (-41.2, -2.2), (-41.2, 2.2), (-37.6, 2.3)])
        b.linie(team[2], (-37.8, -1.9), (-41.0, -1.8), 0.4)
    else:
        b.poly(GELB, [(-37.6, -2.3), (-38.8, -2.3), (-38.8, 2.3), (-37.6, 2.3)])
    # Seitenflosse (von oben ein schmaler Grat) und Heckrotor links
    b.poly(KH_DK, [(-50.0, -0.6), (-66.6, -0.9), (-67.2, 0.0), (-66.6, 0.9), (-50.0, 0.6)])
    b.poly(KH_HELL, [(-51.0, -0.3), (-66.0, -0.5), (-66.4, 0.0), (-51.0, 0.1)])
    b.rect((30, 28, 26), -61.2, -3.4, 2.6, 2.8, 0.8)        # Getriebe
    def heckrotor():
        # Vier Blaetter in einer senkrechten Ebene: von oben ein verwischter Strich
        b.rect((44, 40, 36, 90), -67.0, -3.6, 14.6, 1.6, 0.8)
        b.rect((70, 66, 60, 120), -66.0, -3.2, 12.6, 0.8, 0.4)
        b.rect(GELB + (170,), -67.0, -3.5, 1.4, 1.4, 0.5)
        b.rect(GELB + (170,), -53.8, -3.5, 1.4, 1.4, 0.5)
    _halb_durch(b, heckrotor)
    b.kreis((30, 28, 26), (-59.9, -2.8), 0.9)
    b.kreis((150, 146, 138), (-59.9, -2.8), 0.5)
    # Seitenkaesten (Elektronik) neben der Kanzel, gepanzert
    for sy in (-1, 1):
        kasten = [(24.0, 5.0 * sy), (22.4, 8.4 * sy), (20.0, 9.4 * sy), (-2.0, 9.4 * sy),
                  (-4.0, 8.0 * sy), (-4.0, 5.0 * sy)]
        b.poly(KH_DK, kasten)
        b.poly(KH_LACK, [(23.0, 5.0 * sy), (21.8, 8.0 * sy), (19.8, 8.8 * sy), (-1.8, 8.8 * sy),
                         (-3.4, 7.6 * sy), (-3.4, 5.0 * sy)])
        if sy < 0:
            b.poly(KH_HELL, [(22.6, -5.4), (21.6, -7.8), (19.8, -8.6), (-1.8, -8.6), (-1.6, -7.2),
                             (21.0, -7.2)])
        else:
            b.poly(KH_SCHATTEN, [(21.0, 7.2), (19.8, 8.6), (-1.8, 8.6), (-3.2, 7.6), (-3.2, 7.2)])
        _platte(b, [(18.6, 6.2 * sy), (18.6, 8.2 * sy), (6.0, 8.2 * sy), (6.0, 6.2 * sy)])
        _platte(b, [(4.8, 6.2 * sy), (4.8, 8.2 * sy), (-2.4, 8.2 * sy), (-2.4, 6.2 * sy)])
    # Der Rumpf
    rumpf = [(46.0, -2.8, 2.8), (44.0, -4.4, 4.4), (40.0, -5.2, 5.2), (30.0, -5.8, 5.8),
             (22.0, -6.2, 6.2), (12.0, -6.8, 6.8), (6.0, -7.4, 7.4), (-4.0, -7.4, 7.4),
             (-12.0, -6.4, 6.4), (-18.0, -5.0, 5.0), (-22.0, -3.6, 3.6)]
    _koerper(b, rumpf, KH_DK, KH_LACK, KH_HELL, KH_SCHATTEN, KH_LICHT)
    # Panzerplatten an der Nase (vor dem Schuetzen)
    for sy in (-1, 1):
        _platte(b, [(43.0, 3.2 * sy), (43.0, 4.6 * sy), (31.0, 5.6 * sy), (31.0, 4.2 * sy)],
                nieten=False)
        _nietreihe(b, (42.4, 4.0 * sy), (31.6, 5.0 * sy), 6)
    _sensorkopf(b)
    # Die Kanzel
    _kanzel(b, fahrer, rnd, schuetze)
    # Hinter der Kanzel: der Ruecken mit Getriebeverkleidung und Mast
    ruecken = [(12.0, -4.0), (11.0, -5.2), (-10.0, -5.2), (-14.0, -3.6), (-14.0, 3.6), (-10.0, 5.2),
               (11.0, 5.2), (12.0, 4.0)]
    b.poly(KH_DK, ruecken)
    b.poly((92, 98, 66), [(x * 0.96, y * 0.84) for x, y in ruecken])
    b.poly(KH_HELL, [(11.0, -4.2), (-9.6, -4.2), (-12.0, -3.0), (-12.0, -2.0), (11.0, -2.0)])
    b.poly(KH_SCHATTEN, [(11.0, 2.6), (-12.0, 2.6), (-12.0, 3.0), (-9.6, 4.2), (11.0, 4.2)])
    # Luefter und Klappen auf dem Ruecken
    for i in range(5):
        b.linie((48, 52, 34), (-6.0 - i * 1.2, -2.4), (-6.0 - i * 1.2, 2.4), 0.4)
    b.rect((40, 42, 30), 4.0, -2.2, 4.4, 4.4, 0.8)
    b.rect((84, 88, 62), 4.4, -1.8, 3.6, 3.6, 0.6)
    # Ein Blech in Mennige auf dem Ruecken
    b.poly(TS_DK, [(-0.6, 2.8), (-0.6, 5.0), (-5.6, 5.0), (-5.6, 2.8)])
    b.poly(TS_LACK, [(-0.9, 3.1), (-0.9, 4.7), (-5.3, 4.7), (-5.3, 3.1)])
    b.linie(TS_HELL, (-1.2, 3.3), (-5.0, 3.3), 0.25)
    # Triebwerke auf den Schultern
    for sy in (-1, 1):
        _triebwerk(b, sy, rnd)
    # Mast-Verkleidung (die Nabe dreht sich als eigenes Bild darueber)
    b.kreis((30, 30, 24), (0.0, 0.0), 3.6)
    b.kreis((88, 92, 66), (0.0, 0.0), 3.0)
    b.kreis((126, 130, 96), (-0.6, -0.6), 1.6)
    # Kennung auf der Nase, Warnstreifen, Kratzer, Staub
    b.rect((210, 204, 180), 25.0, 5.9, 3.0, 0.6)
    b.rect((210, 204, 180), 25.0, -6.5, 3.0, 0.6)
    for _ in range(26):
        x = rnd.uniform(-60, 44)
        y = rnd.uniform(-6, 6) * (0.4 if x < -22 else 1.0)
        b.linie((150, 152, 120), (x, y), (x + rnd.uniform(-1.8, 1.8), y + rnd.uniform(-0.5, 0.5)), 0.2)
    _staub(b, rnd, 60, -60, 44, -7, 7, _STAUB)
    _staub(b, rnd, 30, -3, 6, -28, 28, _STAUB)
    return b.fertig()


def kanone_zeichnen() -> pygame.Surface:
    """Die Kettenkanone im Kinnturm, Drehpunkt in der Bildmitte, Lauf nach +x.
    64 x 64. Sie liegt unter dem Rumpf: man sieht nur, was vorsteht."""
    b = _Blatt(64, G)
    b.kreis((24, 24, 20), (0, 0), 3.4)                       # Turm
    b.kreis((70, 72, 60), (0, 0), 2.8)
    b.kreis((110, 112, 94), (-0.8, -0.8), 1.2)
    b.rect((26, 26, 22), 1.6, -1.8, 5.6, 3.6, 0.8)           # Wiege
    b.rect((72, 74, 64), 2.0, -1.4, 4.8, 2.8, 0.6)
    b.rohr((5.0, -1.4), (7.6, -1.4), 0.9, (90, 90, 84), (24, 24, 20))   # Gurtzufuehrung
    b.rohr((6.0, 0.0), (19.6, 0.0), 1.5, (118, 116, 108), (22, 22, 18))  # Lauf
    b.rect((22, 22, 18), 9.0, -1.1, 3.0, 2.2, 0.5)           # Laufmantel mit Loechern
    b.rect((84, 84, 78), 9.3, -0.8, 2.4, 1.6, 0.4)
    for x in (9.8, 10.8):
        b.kreis((20, 20, 18), (x, 0.0), 0.3)
    b.rect((22, 22, 18), 18.6, -1.2, 2.4, 2.4, 0.5)          # Muendungsbremse
    b.rect((96, 94, 88), 18.9, -0.9, 1.8, 1.8, 0.4)
    b.linie(METALL_HELL, (6.4, -0.4), (18.0, -0.4), 0.25)
    return b.fertig()


def lenkrakete_zeichnen() -> pygame.Surface:
    """Eine Lenkrakete von oben, Spitze nach +x, Mitte in der Bildmitte.
    32 x 32: Suchkopf aus dunklem Glas, heller oliver Koerper (hebt sich vom
    Fluegel ab), gelbes Band (Sprengkopf), braunes Band (Treibsatz), vorn
    kleine Ruder, hinten Flossen."""
    b = _Blatt(32, G)
    for sy in (-1, 1):                                       # Flossen hinten
        b.poly((26, 28, 20), [(-6.0, 0.6 * sy), (-7.4, 2.3 * sy), (-8.6, 2.3 * sy), (-8.4, 0.6 * sy)])
        b.poly((112, 116, 84), [(-6.3, 0.7 * sy), (-7.4, 1.9 * sy), (-8.2, 1.9 * sy), (-8.1, 0.7 * sy)])
        b.poly((26, 28, 20), [(5.0, 0.6 * sy), (4.4, 1.7 * sy), (3.6, 1.7 * sy), (3.6, 0.6 * sy)])
    _koerper(b, [(8.8, -0.6, 0.6), (8.2, -1.15, 1.15), (6.8, -1.4, 1.4), (-8.2, -1.4, 1.4),
                 (-8.7, -1.0, 1.0)],
             (24, 26, 18), (126, 130, 92), (160, 164, 120), (90, 96, 64), (196, 198, 160), rand=0.3)
    b.rect(GELB, 4.0, -1.3, 1.0, 2.6)
    b.rect((128, 80, 40), -3.6, -1.3, 0.8, 2.6)
    b.ellipse((14, 18, 22), 6.8, -1.25, 2.4, 2.5)           # Suchkopf
    b.kreis((110, 170, 190), (7.6, -0.35), 0.35)
    b.kreis((10, 10, 10), (-8.7, 0.0), 0.5)                  # Duese
    return b.fertig()


def rotor_zeichnen(winkel: float = 20.0, still: bool = False) -> pygame.Surface:
    """Der Hauptrotor: vier Blaetter, verwischt zu einer blassen Scheibe, mit
    der Radarkuppel auf dem Mast. 192 x 192, Drehpunkt in der Mitte. `still`:
    stehend, ohne Wischer (niemand drin)."""
    n = N_ROTOR
    radius = 47.0
    b = _Blatt(n, G)
    m = n / 2 * _SS
    if not still:
        s = pygame.Surface(b.s.get_size(), pygame.SRCALPHA)
        pygame.draw.circle(s, (210, 200, 180, 22), (m, m), b.d(radius))
        pygame.draw.circle(s, (60, 54, 48, 30), (m, m), b.d(radius), max(1, round(b.d(0.7))))
        pygame.draw.circle(s, (214, 178, 72, 18), (m, m), b.d(radius - 1.6), max(1, round(b.d(2.6))))
        b.s.blit(s, (0, 0))
    # Der Wischer: viele feine Nachbilder, die schnell blasser werden - mit
    # wenigen groben sah er aus wie ein Kamm.
    stufen = ((0, 225),) if still else ((0, 220),) + tuple((-2.5 * i, int(96 * 0.8 ** i))
                                                           for i in range(1, 11))
    for k, (dw, deck) in enumerate(stufen):
        for basis in (0, 90, 180, 270):
            a = math.radians(winkel + dw + basis)
            ca, sa = math.cos(a), math.sin(a)
            lage = pygame.Surface(b.s.get_size(), pygame.SRCALPHA)
            p0 = (m + ca * b.d(3.0), m + sa * b.d(3.0))
            p1 = (m + ca * b.d(radius - 0.6), m + sa * b.d(radius - 0.6))
            nx, ny = -sa, ca
            br0, br1 = b.d(1.7), b.d(1.3)
            poly = [(p0[0] + nx * br0, p0[1] + ny * br0), (p1[0] + nx * br1, p1[1] + ny * br1),
                    (p1[0] - nx * br1, p1[1] - ny * br1), (p0[0] - nx * br0, p0[1] - ny * br0)]
            pygame.draw.polygon(lage, (40, 40, 34, deck), poly)
            if k == 0:
                # Vorderkante hell, Spitze gelb
                pygame.draw.line(lage, (150, 146, 138, 235),
                                 (p0[0] - nx * br0 * 0.6, p0[1] - ny * br0 * 0.6),
                                 (p1[0] - nx * br1 * 0.6, p1[1] - ny * br1 * 0.6),
                                 max(1, round(b.d(0.5))))
                tip0 = (m + ca * b.d(radius - 4.4), m + sa * b.d(radius - 4.4))
                pygame.draw.line(lage, (214, 178, 72, 245), tip0, p1, max(1, round(b.d(2.4))))
            b.s.blit(lage, (0, 0))
    # Nabe mit vier Armen, darauf die Radarkuppel (Licht immer von oben links)
    for basis in (0, 90, 180, 270):
        a = math.radians(winkel + basis)
        p = (math.cos(a) * 4.6, math.sin(a) * 4.6)
        b.rohr((0, 0), p, 1.6, (120, 116, 108), (30, 28, 26))
    b.kreis((24, 24, 20), (0, 0), 3.2)
    b.kreis((96, 98, 78), (0, 0), 2.7)
    b.kreis((132, 134, 104), (-0.7, -0.7), 1.6)
    b.kreis((168, 170, 136), (-1.1, -1.1), 0.7)
    return pygame.transform.smoothscale(b.s, (n, n))


def _wrack_gross(bild: pygame.Surface, seed: int) -> pygame.Surface:
    """Verkohlt wie art_fahrzeuge._wrack, aber ueber das ganze grosse Bild."""
    s = bild.copy()
    s.fill((70, 62, 58, 255), special_flags=pygame.BLEND_RGBA_MULT)
    n = s.get_width()
    schicht = pygame.Surface((n, n), pygame.SRCALPHA)
    rnd = random.Random(seed)
    for _ in range(220):
        x, y = rnd.uniform(-90, 70), rnd.uniform(-42, 42)
        f = rnd.choice([(18, 16, 14), (34, 30, 28), (52, 44, 38)] * 3 + [(120, 60, 30)])
        pygame.draw.circle(schicht, f + (255,), (n // 2 + int(x), n // 2 + int(y)), rnd.randint(1, 4))
    for gx, gy in ((-14, -14), (-14, 14), (8, 0), (-40, 0), (2, 30)):
        pygame.draw.circle(schicht, (200, 90, 30, 255), (n // 2 + gx, n // 2 + gy), 3)
        pygame.draw.circle(schicht, (255, 170, 60, 255), (n // 2 + gx, n // 2 + gy), 1)
    maske = bild.copy()
    maske.fill((255, 255, 255, 0), special_flags=pygame.BLEND_RGBA_MAX)
    schicht.blit(maske, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
    s.blit(schicht, (0, 0))
    return s


def wrack_zeichnen() -> pygame.Surface:
    """Das Wrack: verkohlt, der rechte Fluegel abgerissen, der Ausleger
    hinter dem Rumpf geknickt, vom Rotor nur Stuemmel."""
    ganz = kampfheli_zeichnen(None)
    m = N / 2
    # Der Ausleger knickt hinter dem Rumpf ab: alles links der Knickstelle
    # dreht um sie (Drehpunkt auf der Mittellinie).
    knick_x = m - 24.0 * G
    vorn = ganz.copy()
    pygame.draw.rect(vorn, (0, 0, 0, 0), (0, 0, int(knick_x), N))
    heck = ganz.copy()
    pygame.draw.rect(heck, (0, 0, 0, 0), (int(knick_x), 0, N, N))
    winkel = 16.0
    gedreht = pygame.transform.rotate(heck, winkel)
    v = pygame.Vector2(knick_x - m, 0.0).rotate(-winkel)
    s = pygame.Surface((N, N), pygame.SRCALPHA)
    s.blit(gedreht, gedreht.get_rect(center=(knick_x - v.x, m - v.y)))
    # Der rechte Fluegel samt Kasten ist weg
    pygame.draw.rect(vorn, (0, 0, 0, 0), (int(m - 13.5 * G), int(m + 14.2 * G), int(30 * G), N))
    s.blit(vorn, (0, 0))
    b = _Blatt(N, G)
    b.s = pygame.transform.smoothscale(s, (N * _SS, N * _SS))
    # Abrissstelle: zerfetztes Blech am Fluegelstumpf
    b.poly((30, 28, 24), [(4.6, 13.6), (3.0, 15.4), (1.6, 14.4), (0.2, 16.0), (-1.4, 14.6),
                          (-2.6, 15.6), (-2.6, 13.6)])
    rnd = random.Random(4471)
    for a in (35, 125, 215, 300):                            # Rotorstuemmel
        r = math.radians(a)
        lang = rnd.uniform(9, 20)
        b.rohr((0, 0), (math.cos(r) * lang, math.sin(r) * lang), 2.0, (60, 58, 52), (20, 18, 16))
    return _wrack_gross(b.fertig(rand=False), 6123)


# ──────────────────────────────── Registratur

@platzhalter("kampfheli")
def _kampfheli():
    return kampfheli_zeichnen()


@platzhalter("kampfheli_fahrer")
def _kampfheli_fahrer():
    return kampfheli_zeichnen(_NEUTRAL)


@platzhalter("kampfheli_wrack")
def _kampfheli_wrack():
    return wrack_zeichnen()


@platzhalter("kampfheli_schatten")
def _kampfheli_schatten():
    """Die Silhouette des Rumpfs samt Fluegeln, Raketen und Kanone."""
    s = kampfheli_zeichnen(None).copy()
    for x, y in LENKRAKETEN:
        r = lenkrakete_zeichnen()
        s.blit(r, r.get_rect(center=(N / 2 + x * G, N / 2 + y * G)))
    return _umriss_schatten(s, 112)


@platzhalter("kampfheli_kanone")
def _kampfheli_kanone():
    return kanone_zeichnen()


@platzhalter("kampfheli_lenkrakete")
def _kampfheli_lenkrakete():
    return lenkrakete_zeichnen()


@platzhalter("kampfheli_rotor_still")
def _kampfheli_rotor_still():
    return rotor_zeichnen(20.0, still=True)


def _rotor_stufe(i: int):
    def z():
        return rotor_zeichnen(i * 15.0)
    return z


def _rotor_schatten_stufe(i: int):
    def z():
        return _umriss_schatten(rotor_zeichnen(i * 15.0), 70)
    return z


# Vier Blaetter: nach 90 Grad sieht er wieder gleich aus - sechs Stellungen
# zu je 15 Grad reichen fuer eine ganze Drehung.
for _i in range(6):
    platzhalter("kampfheli_rotor_%d" % _i)(_rotor_stufe(_i))
    platzhalter("kampfheli_rotor_schatten_%d" % _i)(_rotor_schatten_stufe(_i))


def _kh_team(kombi):
    def z():
        return kampfheli_zeichnen(_kombi_fahrer(kombi))
    return z


for _kombi in K.TEAMS["kombi"]:
    platzhalter("kampfheli_%s_fahrer" % _kombi["name"].lower())(_kh_team(_kombi))


@platzhalter("kampfheli_schuetze_fahrer")
def _kampfheli_schuetze():
    return schuetze_zeichnen(_NEUTRAL)


def _kh_schuetze_team(kombi):
    def z():
        return schuetze_zeichnen(_kombi_fahrer(kombi))
    return z


for _kombi in K.TEAMS["kombi"]:
    platzhalter("kampfheli_schuetze_%s_fahrer" % _kombi["name"].lower())(_kh_schuetze_team(_kombi))
