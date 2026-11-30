"""
DUSTFRONT - weitere Mechs, gezeichnet (seit 0.34.169, testweise)
================================================================

Gewuenscht: die Waffensysteme der Exosuits aus Helldivers 2 als eigene
Mechs, "in exakt demselben Stil" wie der SCHREITER (art_mech.py), aber mit
eigenen Akzenten - man soll sie nicht nur an den Waffen unterscheiden.
Vorbild sind nur die Waffen; Form, Farbe und Gang sind eigene:

* **BRECHER** - zwei Maschinenkanonen. Schwer und breitbeinig: Saeulenbeine
  mit runden Tellerfuessen, eine breite, flache Kabine mit drei
  Sehschlitzen, gepanzerte Schulterstuecke mit Warnwinkeln, auf jedem Arm
  eine Trommel. Olivgrau.
* **GLUTSTAMPFER** - Flammenwerfer und Panzerkanone. Schlank und federnd:
  Rueckwaertsknie (das Knie sitzt vor dem Fuss), lange schmale Fuesse mit
  Sporn, eine runde Kabine, zwei Brennstofftanks im Ruecken mit Leitung zum
  Flammenarm, Russ an der Duese, ein Zuendflaemmchen. Rostrot.
* **BOLLWERK** - Flak-Zwilling und Schild. Gedrungen: kurze Beine mit
  Kastenfuessen und Schuerzen, eine kantige Kabine mit Ueberrollbuegel und
  Sensormast. Der Schild ist ein eigenes Bild (`schild`): er haengt an der
  linken Flanke und faehrt auf RMB vor den Rumpf. Blaugrau.

Gezeichnet wie der SCHREITER: dieselbe Zeichenflaeche (`_Blatt`), dieselben
Stahl- und Staubfarben, Blick nach +x, Beine und Rumpf getrennt (Wanne und
Turm). Jeder Mech hat seine Masse in K.MECHS[art] (`bild_faktor`, `bein_y`,
`schritt`).
"""

from __future__ import annotations

import math
import random

import pygame

from . import art
from . import config as K
from .art_fahrzeuge import (GROESSE, N, PZ_DK, _ROST, _SS, _Blatt, _kombi_fahrer, _merken,
                            _raster, _schatten, _schrumpfen, _staub, _wrack)
from .art_mech import GELENK, STAHL, STAHL_DK, STAHL_HELL, _STAUB_FARBEN, _streifen
from .core import drehen_mittig, platzhalter

ARTEN = ("brecher", "glutstampfer", "bollwerk")
_NEUTRAL = (K.C_HULL, K.C_HULL_SH, K.C_TEAL)
WARN_GELB = (204, 168, 56)
WARN_DK = (34, 30, 22)
GLUT = (255, 150, 52)
RUSS = (30, 26, 22)


def werte(name: str) -> dict:
    return K.MECHS[name]


def mass(name: str) -> float:
    """Entwurfspixel -> Spielpixel fuer diesen Mech."""
    return GROESSE * werte(name)["bild_faktor"]


def _farben(name: str):
    w = werte(name)
    return w["farbe"], w["farbe_hell"], w["farbe_dk"]


def _platte(b, name, umriss, fx=0.93, fy=0.91):
    """Wie art_mech._platte, in der Farbe dieses Mechs."""
    lack, _hell, _dk = _farben(name)
    b.poly(PZ_DK, umriss)
    b.poly(lack, _schrumpfen(umriss, fx, fy, -0.2))


def _warnwinkel(b, x0, y0, breite, hoehe, schraeg=1.0, n=4):
    """Gelb-schwarze Warnwinkel in einem Rechteck (Schulter, Schildkante)."""
    b.rect(WARN_DK, x0, y0, breite, hoehe, 0.2)
    schritt = breite / float(n)
    for i in range(n):
        x = x0 + i * schritt
        b.poly(WARN_GELB, [(x, y0 + hoehe), (x + schritt * 0.5, y0 + hoehe),
                           (x + schritt * 0.5 + schraeg, y0), (x + schraeg, y0)])


# ──────────────────────────────── Gang (wie art_mech.bein_lage, je Mech)

def bein_lage(name: str, q: float, weite: float) -> tuple:
    s = werte(name)["schritt"] * weite
    q %= 1.0
    if q < 0.5:
        return s * (1.0 - 4.0 * q), 0.0
    t = (q - 0.5) * 2.0
    return -s * math.cos(math.pi * t), math.sin(math.pi * t) * min(1.0, weite * 2.0)


# ──────────────────────────────── BRECHER: Saeulenbeine, Tellerfuesse

def _brecher_bein(b, vor, hebt, yl, rnd):
    lack, hell, dk = _farben("brecher")
    g = 1.12 + 0.08 * hebt
    if hebt > 0.05:
        b.kreis((0, 0, 0, 70), (vor + 1.0 * hebt, yl + 1.0 * hebt), 4.6)
    # Tellerfuss: runde Sohle, Ring, drei Bolzen
    b.kreis(STAHL_DK, (vor, yl), 4.4 * g)
    b.kreis(STAHL, (vor, yl), 3.8 * g)
    b.kreis(STAHL_DK, (vor, yl), 2.6 * g)
    b.kreis(GELENK, (vor, yl), 2.1 * g)
    for i in range(3):
        a = math.radians(30 + i * 120)
        b.kreis(STAHL_HELL, (vor + math.cos(a) * 3.1 * g, yl + math.sin(a) * 3.1 * g), 0.45)
    b.linie(STAHL_HELL, (vor - 2.8 * g, yl - 2.2 * g), (vor - 0.8 * g, yl - 3.4 * g), 0.5)
    _staub(b, rnd, 6, vor - 3.5, vor + 3.5, yl - 3.0, yl + 3.0, [(120, 112, 90), (100, 94, 78)])
    # Saeule vom Knie zum Fuss: dick, mit Kolben vorn
    kx = -0.6 + vor * 0.4
    x0, x1 = min(vor, kx), max(vor, kx)
    b.rect(STAHL_DK, x0 - 1.6, yl - 2.6, x1 - x0 + 3.2, 5.2, 1.2)
    b.rect(GELENK, x0 - 1.1, yl - 2.0, x1 - x0 + 2.2, 4.0, 1.0)
    b.rohr((vor + 0.5, yl), (kx + 0.4, yl), 0.9, (176, 172, 160), STAHL_DK)
    # Oberschenkel: breiter Kasten mit Kniekappe
    a0, a1 = -4.4, kx + 1.0
    um = [(a0, yl - 3.2), (a1, yl - 3.2), (a1 + 0.9, yl - 2.2), (a1 + 0.9, yl + 2.2), (a1, yl + 3.2),
          (a0, yl + 3.2)]
    b.poly(PZ_DK, um)
    b.poly(lack, [(x * 0.93, yl + (y - yl) * 0.84) for x, y in um])
    b.linie(hell, (a0 + 0.6, yl - 2.5), (a1 - 0.2, yl - 2.5), 0.6)
    b.kreis(PZ_DK, (kx + 1.4, yl), 2.7)
    b.kreis(lack, (kx + 1.4, yl), 2.1)
    b.kreis(hell, (kx + 0.9, yl - 0.7), 0.7)
    b.kreis(STAHL_DK, (-3.9, yl), 2.4)
    b.kreis(GELENK, (-3.9, yl), 1.7)


# ──────────────────────────────── GLUTSTAMPFER: Rueckwaertsknie

def _glut_bein(b, vor, hebt, yl, rnd):
    lack, hell, dk = _farben("glutstampfer")
    g = 1.1 + 0.08 * hebt
    if hebt > 0.05:
        b.rect((0, 0, 0, 70), vor - 5.0 + 1.2 * hebt, yl - 2.0 + hebt, 12.0, 4.0, 1.6)
    # Langer, schmaler Fuss mit Mittelgrat und Sporn hinten
    fuss = [(vor - 4.0 * g, yl - 1.6 * g), (vor + 5.2 * g, yl - 1.9 * g), (vor + 7.2 * g, yl),
            (vor + 5.2 * g, yl + 1.9 * g), (vor - 4.0 * g, yl + 1.6 * g)]
    b.poly(STAHL_DK, fuss)
    b.poly(STAHL, [(x * 0.94 + vor * 0.06, yl + (y - yl) * 0.74) for x, y in fuss])
    b.linie(STAHL_HELL, (vor - 3.2, yl), (vor + 6.0 * g, yl), 0.45)
    b.poly(STAHL_DK, [(vor - 4.0 * g, yl - 0.9), (vor - 6.6 * g, yl), (vor - 4.0 * g, yl + 0.9)])
    _staub(b, rnd, 5, vor - 3.5, vor + 6.0, yl - 1.4, yl + 1.4, [(120, 112, 90), (100, 94, 78)])
    # Rueckwaertsknie: das Knie sitzt VOR dem Fuss, das Schienbein laeuft
    # schraeg zurueck zum Knoechel; der Oberschenkel kommt von der Huefte.
    kx = 4.4 + vor * 0.35
    b.rohr((vor - 0.4, yl), (kx, yl), 1.3, STAHL_DK, STAHL_DK)
    b.rohr((vor - 0.2, yl), (kx - 0.3, yl), 0.85, GELENK, GELENK)
    for k in (-1, 1):
        b.rohr((vor + 0.4, yl + k * 1.5), (kx - 0.6, yl + k * 1.5), 0.45, (176, 172, 160), STAHL_DK)
    b.kreis(STAHL_DK, (vor, yl), 1.3)
    b.kreis(GELENK, (vor, yl), 0.85)
    um = [(-3.0, yl - 2.0), (kx - 0.6, yl - 1.7), (kx + 0.8, yl - 1.0), (kx + 0.8, yl + 1.0),
          (kx - 0.6, yl + 1.7), (-3.0, yl + 2.0)]
    b.poly(PZ_DK, um)
    b.poly(lack, [(x * 0.93, yl + (y - yl) * 0.78) for x, y in um])
    b.linie(hell, (-2.4, yl - 1.4), (kx - 0.8, yl - 1.2), 0.5)
    b.kreis(PZ_DK, (kx + 0.6, yl), 1.8)                      # Kniegelenk vorn
    b.kreis(dk, (kx + 0.6, yl), 1.3)
    b.kreis(GLUT, (kx + 0.9, yl - 0.3), 0.35)                # Warnlicht am Knie
    b.kreis(STAHL_DK, (-2.6, yl), 1.8)
    b.kreis(GELENK, (-2.6, yl), 1.2)


# ──────────────────────────────── BOLLWERK: kurze Beine, Kastenfuesse

def _bollwerk_bein(b, vor, hebt, yl, rnd):
    lack, hell, dk = _farben("bollwerk")
    g = 1.12 + 0.08 * hebt
    if hebt > 0.05:
        b.rect((0, 0, 0, 70), vor - 5.0 + hebt, yl - 3.6 + hebt, 10.4, 7.2, 1.0)
    # Kastenfuss mit Schuerzen an beiden Seiten
    b.rect(STAHL_DK, vor - 4.8 * g, yl - 3.5 * g, 9.6 * g, 7.0 * g, 0.8)
    b.rect(STAHL, vor - 4.3 * g, yl - 3.0 * g, 8.6 * g, 6.0 * g, 0.6)
    b.rect(dk, vor - 4.6 * g, yl - 3.7 * g, 9.2 * g, 1.1 * g, 0.3)      # Schuerze aussen
    b.rect(dk, vor - 4.6 * g, yl + 2.6 * g, 9.2 * g, 1.1 * g, 0.3)
    for i in range(3):
        b.linie(STAHL_DK, (vor - 2.5 + i * 2.5, yl - 2.4 * g), (vor - 2.5 + i * 2.5, yl + 2.4 * g), 0.35)
    b.linie(STAHL_HELL, (vor - 3.8 * g, yl - 2.5 * g), (vor + 3.8 * g, yl - 2.5 * g), 0.45)
    _staub(b, rnd, 8, vor - 4.0, vor + 4.0, yl - 2.6, yl + 2.6, [(120, 112, 90), (100, 94, 78)])
    # Kurzes Schienbein, eckige Knieplatte
    kx = 0.8 + vor * 0.45
    x0, x1 = min(vor, kx), max(vor, kx)
    b.rect(STAHL_DK, x0 - 1.2, yl - 2.0, x1 - x0 + 2.4, 4.0, 0.6)
    b.rect(GELENK, x0 - 0.8, yl - 1.6, x1 - x0 + 1.6, 3.2, 0.5)
    b.rect(PZ_DK, kx - 0.6, yl - 2.8, 3.4, 5.6, 0.5)
    b.rect(lack, kx - 0.2, yl - 2.4, 2.6, 4.8, 0.4)
    b.linie(WARN_GELB, (kx + 0.1, yl - 2.0), (kx + 2.0, yl - 2.0), 0.5)
    um = [(-3.6, yl - 2.6), (kx - 0.4, yl - 2.6), (kx - 0.4, yl + 2.6), (-3.6, yl + 2.6)]
    b.poly(PZ_DK, um)
    b.poly(lack, [(x * 0.92, yl + (y - yl) * 0.82) for x, y in um])
    b.linie(hell, (-3.0, yl - 2.0), (kx - 0.8, yl - 2.0), 0.5)
    b.kreis(STAHL_DK, (-3.2, yl), 2.1)
    b.kreis(GELENK, (-3.2, yl), 1.4)


_BEINE = {"brecher": _brecher_bein, "glutstampfer": _glut_bein, "bollwerk": _bollwerk_bein}


def beine(name: str, u: float = 0.0, weite: float = 0.0) -> pygame.Surface:
    """Beide Beine bei der Phase `u` und der Schrittweite `weite`; links (-y)
    bei `u`, rechts eine halbe Phase weiter."""
    b = _Blatt(N, mass(name))
    rnd = random.Random(sum(map(ord, name)))
    by = werte(name)["bein_y"]
    b.rect(STAHL_DK, -6.0, -by + 1.0, 5.2, 2 * by - 2.0, 1.0)        # Becken
    b.rect(GELENK, -5.6, -by + 1.6, 4.4, 2 * by - 3.2, 0.8)
    for sy, versatz in ((-1, 0.0), (1, 0.5)):
        vor, hebt = bein_lage(name, u + versatz, weite)
        _BEINE[name](b, vor, hebt, sy * by, rnd)
    return b.fertig()


# ──────────────────────────────── Kabine mit Luke (fuer alle drei)

def _luke(b, mg, c, fahrer, rr_px=9.0):
    rr = rr_px / mg
    lack = PZ_DK
    b.kreis(PZ_DK, c, rr + 0.9)
    b.kreis((52, 50, 40), c, rr + 0.2)
    if fahrer is None:
        b.kreis(PZ_DK, c, rr - 0.6)
        b.kreis((110, 108, 90), c, rr - 1.2)
        b.rect(lack, c[0] - rr - 0.4, c[1] - 1, 2.4, 2, 0.4)
    else:
        b.kreis((18, 16, 14), c, rr - 0.4)
        b.ellipse(PZ_DK, c[0] - rr - 3.6, c[1] - 5.2, 3.6, 10.4)        # Deckel hochgeklappt
        b.ellipse((124, 120, 100), c[0] - rr - 3.2, c[1] - 4.6, 2.7, 9.2)
        art._insasse_auf(b.s, _SS, N // 2, fahrer, c[0] * mg, c[1] * mg, arme=None)
        innen = 6.4 / mg
        b.segment(PZ_DK, innen, rr + 0.2, -180, 180, c[0], c[1])
        b.segment((52, 50, 40), innen + 0.4 / mg, rr - 0.3, -180, 180, c[0], c[1])


def _rumpf_brecher(fahrer, rk) -> pygame.Surface:
    name = "brecher"
    mg = mass(name)
    lack, hell, dk = _farben(name)
    b = _Blatt(N, mg)
    rnd = random.Random(7710)
    r = -rk / mg
    # Breite, flache Kabine: sechseckig, vorn ein schraeges Bugblech
    um = [(10.5, -6.5), (8.0, -11.5), (-8.5, -12.0), (-11.5, -8.0), (-11.5, 8.0), (-8.5, 12.0),
          (8.0, 11.5), (10.5, 6.5)]
    b.poly((36, 36, 26), [(x * 1.05, y * 1.05) for x, y in um])
    _platte(b, name, um)
    b.poly(hell, [(10.0, -6.2), (8.0, -10.6), (5.0, -10.6), (5.0, 10.6), (8.0, 10.6), (10.0, 6.2)])
    b.linie(PZ_DK, (5.0, -10.6), (5.0, 10.6), 0.6)
    for yy in (-4.2, 0.0, 4.2):                                         # drei Sehschlitze
        b.rect((30, 38, 44), 8.0, yy - 1.0, 1.4, 2.0, 0.3)
    team = _streifen(fahrer)
    if team is not None:
        b.rect(team, 6.0, -10.0, 1.3, 20.0, 0.3)
    for x in (-8.0, -3.5, 1.0):
        for sy in (-1, 1):
            b.kreis(PZ_DK, (x, sy * 10.8), 0.5)
    for i in range(3):                                                  # Luefter hinten
        b.rect(PZ_DK, -11.0, -5.0 + i * 3.6, 1.6, 2.4, 0.3)
    _staub(b, rnd, 36, -10, 9, -10.5, 10.5, _STAUB_FARBEN)
    _luke(b, mg, (-3.0, 0.0), fahrer, 9.5)
    # Zwei Kanonenarme mit Trommel und Muendungsbremse, darueber das Schulterstueck
    for sy in (-1, 1):
        y = sy * 16.1
        arm = [(-6.0, y - 3.2), (6.0, y - 3.2), (7.0, y - 2.2), (7.0, y + 2.2), (6.0, y + 3.2),
               (-6.0, y + 3.2)]
        _platte(b, name, arm, 0.94, 0.84)
        b.rect(STAHL_DK, 5.0, y - 1.9, 4.0, 3.8, 0.5)                   # Verschluss
        b.rect(STAHL, 5.4, y - 1.5, 3.2, 3.0, 0.4)
        b.rohr((8.0 + r, y), (18.6 + r, y), 1.15, STAHL, STAHL_DK)
        b.rect(STAHL_DK, 18.2 + r, y - 1.4, 2.6, 2.8, 0.4)             # Muendungsbremse
        b.rect((40, 38, 34), 18.8 + r, y - 1.4, 0.5, 2.8, 0.1)
        b.rect((40, 38, 34), 19.7 + r, y - 1.4, 0.5, 2.8, 0.1)
        b.rect(STAHL_DK, 12.0 + r * 0.5, y - 1.5, 1.0, 3.0, 0.3)       # Rohrschelle
        b.kreis(STAHL_DK, (-1.6, y), 3.2)                               # Trommel
        b.kreis(dk, (-1.6, y), 2.6)
        b.kreis(lack, (-1.6, y), 1.8)
        b.kreis(STAHL_DK, (-1.6, y), 0.6)
        # Schulterstueck mit Warnwinkeln, innen am Arm
        sx0, sy0 = -9.5, (y - sy * 3.4) - (1.8 if sy > 0 else 0.0)
        b.rect(PZ_DK, sx0, sy0, 7.6, 1.8, 0.3)
        _warnwinkel(b, sx0 + 0.3, sy0 + 0.3, 7.0, 1.2, 0.6, 5)
    _staub(b, rnd, 12, -6, 7, -19, -13, _STAUB_FARBEN)
    _staub(b, rnd, 12, -6, 7, 13, 19, _STAUB_FARBEN)
    for _ in range(6):
        b.kreis(rnd.choice(_ROST), (rnd.uniform(-10, 8), rnd.choice((-1, 1)) * rnd.uniform(9, 11)),
                rnd.uniform(0.3, 0.7))
    return b.fertig()


def _rumpf_glut(fahrer, rk) -> pygame.Surface:
    name = "glutstampfer"
    mg = mass(name)
    lack, hell, dk = _farben(name)
    b = _Blatt(N, mg)
    rnd = random.Random(7720)
    r = -rk / mg
    # Zwei Brennstofftanks im Ruecken, Leitung zum Flammenarm
    for sy in (-1, 1):
        y = sy * 4.6
        b.rect(PZ_DK, -17.0, y - 3.4, 9.0, 6.8, 3.2)
        b.rect(dk, -16.6, y - 3.0, 8.2, 6.0, 2.8)
        b.rect(lack, -16.2, y - 2.4, 7.4, 3.0, 1.4)
        _warnwinkel(b, -13.6, y - 3.0, 2.4, 6.0, 0.4, 3)
        b.kreis(STAHL_DK, (-17.4, y), 1.0)                              # Verschluss
    b.rohr((-9.0, -4.6), (-6.0, -12.8), 0.7, STAHL_DK, STAHL_DK)
    b.rohr((-9.0, -4.6), (-6.0, -12.8), 0.4, (176, 172, 160), STAHL_DK)
    # Runde Kabine (Achteck mit weichen Ecken)
    um = [(9.5, -4.0), (7.0, -8.6), (2.0, -10.0), (-6.0, -9.6), (-9.6, -6.0), (-9.6, 6.0),
          (-6.0, 9.6), (2.0, 10.0), (7.0, 8.6), (9.5, 4.0)]
    b.poly((40, 30, 22), [(x * 1.05, y * 1.05) for x, y in um])
    _platte(b, name, um)
    b.poly(hell, [(9.0, -3.6), (6.8, -7.8), (4.0, -8.6), (4.0, 8.6), (6.8, 7.8), (9.0, 3.6)])
    b.linie(PZ_DK, (4.0, -8.6), (4.0, 8.6), 0.6)
    b.poly((34, 44, 52), [(8.6, -2.6), (7.0, -2.6), (7.0, 2.6), (8.6, 2.6)])  # Sichtscheibe
    b.linie((96, 120, 140), (8.2, -2.2), (8.2, -0.4), 0.4)
    team = _streifen(fahrer)
    if team is not None:
        b.rect(team, 5.0, -8.4, 1.2, 16.8, 0.3)
    _staub(b, rnd, 30, -9, 8, -9, 9, _STAUB_FARBEN)
    for _ in range(9):                                                  # Hitzeflecken
        b.kreis((70, 48, 34), (rnd.uniform(-8, 6), rnd.uniform(-9, -4)), rnd.uniform(0.6, 1.4))
    _luke(b, mg, (-2.4, 0.0), fahrer, 8.6)
    # Links: der Flammenwerfer - kurzer Kastenarm, dicke Duese, Russ, Zuendflamme
    y = -13.4
    arm = [(-5.0, y - 2.6), (5.0, y - 2.6), (6.0, y - 1.6), (6.0, y + 1.6), (5.0, y + 2.6),
           (-5.0, y + 2.6)]
    _platte(b, name, arm, 0.94, 0.82)
    b.rect(STAHL_DK, 5.5, y - 1.8, 3.2, 3.6, 0.6)
    b.rohr((8.4, y), (15.6, y), 1.25, (64, 70, 92), STAHL_DK)           # angelaufener Stahl
    b.rect(STAHL_DK, 15.2, y - 1.8, 2.4, 3.6, 0.8)                      # Duese
    b.kreis(RUSS, (16.8, y), 1.6)
    b.kreis((12, 10, 8), (17.2, y), 0.9)
    b.kreis(GLUT, (17.0, y + 1.9), 0.55)                                # Zuendflamme
    b.kreis((255, 220, 140), (17.0, y + 1.9), 0.25)
    b.rect(WARN_GELB, 9.6, y - 1.5, 0.8, 3.0, 0.2)
    b.rect(WARN_DK, 10.4, y - 1.5, 0.8, 3.0, 0.2)
    # Rechts: die Panzerkanone - langes Rohr, Rueckholer, Muendungsbremse
    y = 12.75
    arm = [(-5.5, y - 2.4), (7.5, y - 2.4), (8.5, y - 1.4), (8.5, y + 1.4), (7.5, y + 2.4),
           (-5.5, y + 2.4)]
    _platte(b, name, arm, 0.94, 0.82)
    b.rect(STAHL_DK, 6.0, y - 1.9, 5.0, 3.8, 0.5)                       # Wiege
    b.rohr((9.0 + r * 0.4, y - 1.6), (13.0 + r * 0.4, y - 1.6), 0.5, (176, 172, 160), STAHL_DK)
    b.rohr((10.0 + r, y), (23.0 + r, y), 0.95, STAHL, STAHL_DK)
    b.rect(STAHL_DK, 22.6 + r, y - 1.7, 1.2, 3.4, 0.3)                  # Bremse: zwei Platten
    b.rect(STAHL_DK, 24.0 + r, y - 1.7, 1.2, 3.4, 0.3)
    b.rect(STAHL_DK, 15.5 + r * 0.6, y - 1.2, 1.0, 2.4, 0.3)
    _staub(b, rnd, 10, -5, 7, -16, -11, _STAUB_FARBEN)
    _staub(b, rnd, 10, -5, 8, 10.5, 15, _STAUB_FARBEN)
    return b.fertig()


def _rumpf_bollwerk(fahrer, rk) -> pygame.Surface:
    name = "bollwerk"
    mg = mass(name)
    lack, hell, dk = _farben(name)
    b = _Blatt(N, mg)
    rnd = random.Random(7730)
    r = -rk / mg
    # Schildhalter links (der Schild selbst ist ein eigenes Bild)
    b.rect(STAHL_DK, -4.0, -14.8, 7.0, 4.6, 0.8)
    b.rect(GELENK, -3.6, -14.4, 6.2, 3.8, 0.6)
    b.kreis(STAHL_DK, (0.0, -14.0), 1.6)
    b.kreis(STAHL_HELL, (-0.3, -14.3), 0.5)
    # Kantige Kabine mit Ueberrollbuegel
    um = [(9.6, -8.0), (8.6, -10.6), (-9.0, -10.6), (-10.4, -9.0), (-10.4, 9.0), (-9.0, 10.6),
          (8.6, 10.6), (9.6, 8.0)]
    b.poly((30, 32, 34), [(x * 1.05, y * 1.05) for x, y in um])
    _platte(b, name, um)
    b.poly(hell, [(9.2, -7.6), (8.4, -9.8), (5.4, -9.8), (5.4, 9.8), (8.4, 9.8), (9.2, 7.6)])
    b.linie(PZ_DK, (5.4, -9.8), (5.4, 9.8), 0.6)
    b.rect((28, 36, 42), 7.4, -5.0, 1.2, 10.0, 0.3)                     # breiter Sehschlitz
    for yy in (-2.5, 0.0, 2.5):
        b.linie(PZ_DK, (7.4, yy), (8.6, yy), 0.3)
    team = _streifen(fahrer)
    if team is not None:
        b.rect(team, 6.2, -9.4, 1.2, 18.8, 0.3)
    for sy in (-1, 1):                                                  # Ueberrollbuegel
        b.rohr((-8.6, sy * 9.4), (3.6, sy * 9.4), 0.55, STAHL_DK, STAHL_DK)
    b.rohr((-8.6, -9.4), (-8.6, 9.4), 0.55, STAHL_DK, STAHL_DK)
    _staub(b, rnd, 34, -9.5, 8.5, -9.5, 9.5, _STAUB_FARBEN)
    _luke(b, mg, (-2.0, 1.0), fahrer, 8.6)
    # Sensormast hinten rechts: Mast, kleine Schuessel, Antenne
    b.rect(STAHL_DK, -10.6, 4.0, 3.0, 3.0, 0.4)
    b.kreis(STAHL_DK, (-9.1, 5.5), 2.2)
    b.kreis(STAHL, (-9.1, 5.5), 1.6)
    b.kreis(STAHL_HELL, (-9.5, 5.1), 0.6)
    b.linie(STAHL_DK, (-10.4, -2.0), (-14.6, -6.0), 0.35)
    b.kreis((220, 70, 60), (-14.6, -6.0), 0.4)
    # Rechts: der Flak-Zwilling - Wiege, zwei Rohre mit Feuerdaempfer
    y0 = 14.8
    arm = [(-5.5, y0 - 3.0), (6.5, y0 - 3.0), (7.5, y0 - 2.0), (7.5, y0 + 2.0), (6.5, y0 + 3.0),
           (-5.5, y0 + 3.0)]
    _platte(b, name, arm, 0.94, 0.84)
    b.rect(STAHL_DK, 5.0, 11.6, 4.0, 6.4, 0.6)
    for y in (13.6, 16.0):
        b.rohr((8.4 + r, y), (19.4 + r, y), 0.75, STAHL, STAHL_DK)
        b.rect(STAHL_DK, 18.6 + r, y - 0.95, 2.4, 1.9, 0.5)             # Feuerdaempfer
        for xx in (19.0, 19.9):
            b.rect((36, 34, 30), xx + r, y - 0.95, 0.35, 1.9, 0.1)
    b.rect(STAHL_DK, 12.6 + r * 0.5, 12.6, 0.9, 4.4, 0.3)
    b.rect((40, 50, 34), -4.6, 12.4, 5.0, 4.8, 0.5)                     # Munitionskasten
    b.rect((86, 104, 62), -4.2, 12.8, 4.2, 4.0, 0.4)
    _staub(b, rnd, 12, -5, 7, 12, 17.5, _STAUB_FARBEN)
    return b.fertig()


_RUMPF = {"brecher": _rumpf_brecher, "glutstampfer": _rumpf_glut, "bollwerk": _rumpf_bollwerk}


def rumpf(name: str, fahrer=None, rueckstoss: float = 0.0) -> pygame.Surface:
    return _RUMPF[name](fahrer, rueckstoss)


def zeichner(name: str):
    """Fuer art_fahrzeuge.aufbau_bild: (fahrer, ruecklauf) -> Bild."""
    art_name = name.split("_rumpf")[0]
    return lambda fahrer, rk: rumpf(art_name, fahrer, rk)


# ──────────────────────────────── Der Schild des BOLLWERKS

def schild() -> pygame.Surface:
    """Die Schildplatte, quer zur Blickrichtung (spannt in y), Mitte (0, 0):
    dick genug, Sehschlitz, Nieten, Warnwinkel an beiden Enden."""
    name = "bollwerk"
    lack, hell, dk = _farben(name)
    b = _Blatt(N, mass(name))
    rnd = random.Random(7740)
    um = [(1.6, -14.0), (2.6, -12.5), (2.6, 12.5), (1.6, 14.0), (-1.6, 14.0), (-1.6, -14.0)]
    b.poly((24, 26, 28), [(x * 1.12, y * 1.04) for x, y in um])
    b.poly(PZ_DK, um)
    b.poly(lack, _schrumpfen(um, 0.72, 0.95, 0.0))
    b.linie(hell, (2.0, -12.0), (2.0, 12.0), 0.6)
    b.rect((22, 26, 30), 0.4, -1.8, 1.6, 3.6, 0.3)                      # Sehschlitz
    for yy in (-10.5, -6.0, 6.0, 10.5):
        b.kreis(PZ_DK, (0.0, yy), 0.45)
    _warnwinkel(b, -1.2, -13.8, 2.4, 2.6, 0.0, 2)
    _warnwinkel(b, -1.2, 11.2, 2.4, 2.6, 0.0, 2)
    _staub(b, rnd, 14, -1.2, 2.0, -12.0, 12.0, _STAUB_FARBEN)
    for _ in range(5):                                                  # Einschlaege
        q = (rnd.uniform(-0.8, 1.8), rnd.uniform(-11, 11))
        b.kreis((44, 46, 48), q, rnd.uniform(0.35, 0.6))
        b.kreis(STAHL_HELL, (q[0] - 0.15, q[1] - 0.15), 0.18)
    return b.fertig()


def schild_lage(stand: float) -> tuple:
    """(Mitte in Entwurfspixeln, Drehung in Grad) des Schilds: 0 an der
    linken Flanke (laengs), 1 vor dem Rumpf (quer). Er schwenkt um die
    Schulter und haelt dabei Abstand zur Kabine."""
    s = max(0.0, min(1.0, stand))
    w = math.radians(90.0 * s)
    # Um die Schulter (0, -14): unten liegt er bei (0, -16.6), dicht am
    # Halter, oben bei (15, -2) vor der Kabine.
    mx = 15.0 * math.sin(w)
    my = -16.6 + 14.6 * (1.0 - math.cos(w))
    return (mx, my), -90.0 * (1.0 - s)


def schild_bild(bilder, aufbau: float, stand: float):
    """Der gedrehte Schild und sein Versatz von der Rumpfmitte (Spielpixel)."""
    (mx, my), dreh = schild_lage(stand)
    k = _raster(aufbau + dreh)
    s = _merken(("bollwerk_schild", k), lambda: drehen_mittig(bilder.bild("bollwerk_schild"), -k))
    versatz = pygame.Vector2(mx, my).rotate(aufbau) * mass("bollwerk")
    return s, versatz


# ──────────────────────────────── Ganzes Bild, Schatten, bewegte Fassungen

def ganz(name: str, fahrer=None) -> pygame.Surface:
    s = beine(name, 0.0, 0.0).copy()
    r = rumpf(name, fahrer)
    s.blit(_schatten_aus(r), (1, 2))
    s.blit(r, (0, 0))
    if name == "bollwerk":
        sch = schild()
        (mx, my), dreh = schild_lage(0.0)
        g = drehen_mittig(sch, -dreh)
        mgx = mass(name)
        s.blit(g, g.get_rect(center=(N / 2 + mx * mgx, N / 2 + my * mgx)))
    return s


def _schatten_aus(bild: pygame.Surface) -> pygame.Surface:
    return pygame.mask.from_surface(bild, 30).to_surface(
        setcolor=(0, 0, 0, K.SCHREITER["rumpf_schatten"]), unsetcolor=(0, 0, 0, 0))


_ROH: dict = {}


def _stufen(name: str, u: float, weite: float) -> tuple:
    w = werte(name)
    q = w["phasen"]
    return int(round((u % 1.0) * q)) % q, int(round(max(0.0, min(1.0, weite)) * w["weiten"]))


def beine_bild(bilder, name: str, winkel: float, u: float, weite: float) -> pygame.Surface:
    su, sw = _stufen(name, u, weite)
    if sw == 0:
        return bilder.gedreht(name, winkel)
    w = werte(name)
    schluessel = (name, su, sw)
    roh = _ROH.get(schluessel)
    if roh is None:
        roh = beine(name, su / float(w["phasen"]), sw / float(w["weiten"]))
        _ROH[schluessel] = roh
    k = _raster(winkel)
    return _merken(schluessel + (k,), lambda: drehen_mittig(roh, -k))


# ──────────────────────────────── Fussabdruecke

_ABDRUECKE: dict = {}


def fussabdruck(name: str, winkel: float) -> pygame.Surface:
    """Rund (BRECHER), lang mit Sporn (GLUTSTAMPFER), eckig (BOLLWERK)."""
    k = int(round(winkel / 15.0)) * 15 % 360
    hit = _ABDRUECKE.get((name, k))
    if hit is not None:
        return hit
    g = mass(name) * 1.12
    w, h = int(16 * g) + 4, int(9 * g) + 4
    s = pygame.Surface((w, h), pygame.SRCALPHA)
    farbe = (40, 30, 16, K.SCHREITER["abdruck_deckkraft"])
    mx, my = w / 2.0, h / 2.0
    if name == "brecher":
        pygame.draw.circle(s, farbe, (int(mx), int(my)), int(4.4 * g))
    elif name == "glutstampfer":
        pygame.draw.polygon(s, farbe, [(mx - 4.0 * g, my - 1.6 * g), (mx + 5.2 * g, my - 1.9 * g),
                                       (mx + 7.2 * g, my), (mx + 5.2 * g, my + 1.9 * g),
                                       (mx - 4.0 * g, my + 1.6 * g), (mx - 6.6 * g, my)])
    else:
        pygame.draw.rect(s, farbe, (mx - 4.8 * g, my - 3.5 * g, 9.6 * g, 7.0 * g), border_radius=2)
    hit = pygame.transform.rotate(s, -k)
    _ABDRUECKE[(name, k)] = hit
    return hit


# ──────────────────────────────── Bilder fuer Bilder.bild

def _registrieren(name: str) -> None:
    platzhalter(name)(lambda: beine(name, 0.0, 0.0))
    platzhalter(name + "_rumpf")(lambda: rumpf(name))
    platzhalter(name + "_rumpf_fahrer")(lambda: rumpf(name, _NEUTRAL))
    platzhalter(name + "_wrack")(lambda: _wrack(ganz(name), 7300 + len(name)))
    platzhalter(name + "_schatten")(
        lambda: _schatten(int(36 * mass(name)), int(36 * mass(name)), 30))
    for kombi in K.TEAMS["kombi"]:
        platzhalter("%s_rumpf_%s_fahrer" % (name, kombi["name"].lower()))(
            (lambda kb: (lambda: rumpf(name, _kombi_fahrer(kb))))(kombi))


for _name in ARTEN:
    _registrieren(_name)


@platzhalter("bollwerk_schild")
def _bollwerk_schild():
    return schild()
