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
                            _merken_sparsam, _raster, _schatten, _schrumpfen, _staub, _wrack)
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


# ──────────────────────────────── Bausteine (seit 0.34.172)
#
# Gemeldet: die drei sahen "nicht mechanisch genug", "zu simpel und low
# quality" aus - sie sollen das Niveau des SCHREITERS haben. Darum bauen sie
# jetzt aus denselben Teilen wie ein Panzer: gefaste Platten (Licht oben,
# Schatten unten), Plattennaehte mit Nieten, Lager mit Bolzen an den
# Schultern, Hydraulikkolben zu den Armen, Lueftungsgitter, Leitungen,
# Abrieb an den Kanten, Staub und Rost.


def _rand(name):
    """Die Umrisslinie: dunkler als der dunkle Ton des Lacks (nicht Khaki)."""
    _l, _h, dk = _farben(name)
    return tuple(int(c * 0.62) for c in dk)


def _platte(b, name, umriss, fx=0.93, fy=0.91):
    """Dunkler Rand, Lack innen (wie art_mech._platte, in der Farbe des Mechs)."""
    lack, _hell, _dk = _farben(name)
    b.poly(_rand(name), umriss)
    b.poly(lack, _schrumpfen(umriss, fx, fy, -0.2))


def _fase(b, name, umriss, f=0.86, dick=0.6):
    """Die Fase einer Platte: Kanten zum Licht (oben, -y) hell, zur
    Schattenseite (+y) dunkel - wie beim SCHREITER."""
    _l, hell, dk = _farben(name)
    pk = _schrumpfen(umriss, f, f * 0.98, -0.1)
    n = len(pk)
    for i in range(n):
        a, e = pk[i], pk[(i + 1) % n]
        nx, ny = e[1] - a[1], -(e[0] - a[0])
        lang = math.hypot(nx, ny) or 1.0
        ny /= lang
        if ny < -0.35:
            b.linie(hell, a, e, dick)
        elif ny > 0.35:
            b.linie(dk, a, e, dick)


def _naht(b, name, a, e, nieten=3):
    """Eine Plattennaht mit Nieten."""
    _l, hell, dk = _farben(name)
    b.linie(dk, a, e, 0.45)
    b.linie(hell, (a[0] + 0.35, a[1] + 0.05), (e[0] + 0.35, e[1] + 0.05), 0.2)
    for i in range(nieten):
        t = (i + 0.5) / nieten
        q = (a[0] + (e[0] - a[0]) * t + 0.8, a[1] + (e[1] - a[1]) * t)
        b.kreis(dk, q, 0.42)
        b.kreis(hell, (q[0] - 0.12, q[1] - 0.12), 0.16)


def _lager(b, c, r, bolzen=6):
    """Ein Schulterlager von oben: Ring, Bolzen rundherum, Kappe mit Glanz."""
    b.kreis(STAHL_DK, c, r)
    b.kreis(GELENK, c, r * 0.82)
    b.kreis(STAHL_DK, c, r * 0.5)
    b.kreis(STAHL, c, r * 0.38)
    b.kreis(STAHL_HELL, (c[0] - r * 0.15, c[1] - r * 0.15), r * 0.14)
    for i in range(bolzen):
        w = math.radians(i * 360.0 / bolzen + 15)
        q = (c[0] + math.cos(w) * r * 0.66, c[1] + math.sin(w) * r * 0.66)
        b.kreis(STAHL_DK, q, 0.3)
        b.kreis(STAHL_HELL, (q[0] - 0.08, q[1] - 0.08), 0.12)


def _kolben(b, a, e, dick=0.9):
    """Ein Hydraulikkolben: dicker Zylinder bis zur Mitte, blanke Stange."""
    m = (a[0] + (e[0] - a[0]) * 0.55, a[1] + (e[1] - a[1]) * 0.55)
    b.rohr(a, m, dick, GELENK, STAHL_DK)
    b.rohr(m, e, dick * 0.5, (196, 192, 180), STAHL_DK)
    b.kreis(STAHL_DK, a, dick * 0.9)
    b.kreis(STAHL_DK, e, dick * 0.7)
    b.kreis(STAHL_HELL, (e[0] - 0.1, e[1] - 0.1), dick * 0.25)


def _gitter(b, x, y, breite, hoehe, n, quer=False):
    """Ein Lueftungsgitter: dunkler Kasten, helle Lamellen."""
    b.rect(STAHL_DK, x, y, breite, hoehe, 0.3)
    for i in range(n):
        if quer:
            yy = y + (i + 0.5) * hoehe / n
            b.linie(GELENK, (x + 0.3, yy), (x + breite - 0.3, yy), 0.35)
        else:
            xx = x + (i + 0.5) * breite / n
            b.linie(GELENK, (xx, y + 0.3), (xx, y + hoehe - 0.3), 0.35)


def _abrieb(b, rnd, umriss, n):
    """Blankes Metall, wo die Kanten abgestossen sind."""
    for _ in range(n):
        i = rnd.randrange(len(umriss))
        a, e = umriss[i], umriss[(i + 1) % len(umriss)]
        t = rnd.random()
        q = (a[0] + (e[0] - a[0]) * t, a[1] + (e[1] - a[1]) * t)
        b.kreis(STAHL_HELL if rnd.random() < 0.6 else STAHL, (q[0] * 0.95, q[1] * 0.95),
                rnd.uniform(0.2, 0.45))


def _lauf(b, a_x, e_x, y, dick, loecher=0, mantel=None):
    """Ein Rohr mit Kuehlmantel (Lochreihe) von a_x bis e_x auf Hoehe y."""
    b.rohr((a_x, y), (e_x, y), dick, STAHL, STAHL_DK)
    b.linie(STAHL_HELL, (a_x + 0.4, y - dick * 0.35), (e_x - 0.4, y - dick * 0.35), 0.22)
    if mantel is not None:
        m0, m1 = mantel
        b.rect(STAHL_DK, m0, y - dick * 0.95, m1 - m0, dick * 1.9, 0.4)
        b.rect(GELENK, m0 + 0.2, y - dick * 0.75, m1 - m0 - 0.4, dick * 1.5, 0.3)
        for i in range(loecher):
            xx = m0 + 0.7 + i * (m1 - m0 - 1.4) / max(1, loecher - 1)
            b.kreis((22, 20, 18), (xx, y), dick * 0.32)


def _kabine(b, name, um, bug_x, rnd, sitze=()):
    """Die Kabine: Schlagschatten, Platte, gefaste Kanten, Bugplatte im Licht
    mit Naht, Plattennaehte mit Nieten, Abrieb, Staub, Rost."""
    lack, hell, dk = _farben(name)
    b.poly((24, 22, 18), [(x * 1.05 + 0.6, y * 1.06 + 0.6) for x, y in um])
    _platte(b, name, um)
    _fase(b, name, um)
    vorn = [(x, y) for x, y in _schrumpfen(um, 0.9, 0.9) if x >= bug_x - 0.01]
    if len(vorn) >= 2:
        y0 = min(y for _x, y in vorn)
        y1 = max(y for _x, y in vorn)
        bug = [(bug_x, y0)] + [p for p in vorn] + [(bug_x, y1)]
        bug = sorted(vorn, key=lambda p: math.atan2(p[1], p[0] - bug_x + 0.01))
        b.poly(hell, [(bug_x, y1)] + [p for p in sorted(vorn, key=lambda p: p[1])][::-1] + [(bug_x, y0)])
        b.linie(_rand(name), (bug_x, y0), (bug_x, y1), 0.6)
        b.linie(lack, (bug_x + 0.6, y0 + 0.8), (bug_x + 0.6, y1 - 0.8), 0.3)
    for x in sitze:
        top = min(y for _x, y in um) * 0.86
        _naht(b, name, (x, top), (x, top + 2.6), 2)
        _naht(b, name, (x, -top - 2.6), (x, -top), 2)
    _abrieb(b, rnd, um, 18)
    _staub(b, rnd, 30, min(x for x, _ in um) * 0.9, bug_x, min(y for _, y in um) * 0.85,
           max(y for _, y in um) * 0.85, _STAUB_FARBEN)
    for _ in range(7):
        b.kreis(rnd.choice(_ROST), (rnd.uniform(min(x for x, _ in um) * 0.9, bug_x),
                                    rnd.choice((-1, 1)) * rnd.uniform(abs(min(y for _, y in um)) * 0.7,
                                                                      abs(min(y for _, y in um)) * 0.88)),
                rnd.uniform(0.3, 0.7))


def _rumpf_brecher(fahrer, rk) -> pygame.Surface:
    """Zwei Maschinenkanonen auf schweren Schulterlafetten, eine breite,
    flache Kabine mit drei Sehschlitzen, Kuehlgitter hinten."""
    name = "brecher"
    mg = mass(name)
    lack, hell, dk = _farben(name)
    b = _Blatt(N, mg)
    rnd = random.Random(7710)
    r = -rk / mg
    # Schulterlafetten hinter der Kabine: Kolben zur Kabine, Lager
    for sy in (-1, 1):
        _kolben(b, (-9.0, sy * 9.0), (-4.0, sy * 13.2), 0.9)
    um = [(10.5, -6.5), (8.0, -11.5), (-8.5, -12.0), (-11.5, -8.0), (-11.5, 8.0), (-8.5, 12.0),
          (8.0, 11.5), (10.5, 6.5)]
    _kabine(b, name, um, 5.0, rnd, sitze=(-6.0, 1.0))
    for yy in (-4.2, 0.0, 4.2):                                         # drei Sehschlitze
        b.rect((20, 24, 28), 7.8, yy - 1.1, 1.6, 2.2, 0.3)
        b.rect((58, 84, 100), 8.1, yy - 0.8, 0.5, 1.0, 0.1)
    team = _streifen(fahrer)
    if team is not None:
        b.rect(team, 5.8, -10.2, 1.3, 20.4, 0.3)
    _gitter(b, -11.0, -6.2, 2.4, 12.4, 6, quer=True)                    # Kuehlgitter hinten
    for sy in (-1, 1):                                                  # Auspuff
        b.rect(STAHL_DK, -12.6, sy * 8.6 - 1.0, 2.2, 2.0, 0.5)
        b.kreis((18, 16, 14), (-12.2, sy * 8.6), 0.6)
    b.linie(STAHL_DK, (-9.4, -10.0), (-13.4, -13.6), 0.35)               # Antenne
    b.kreis(STAHL_HELL, (-13.4, -13.6), 0.35)
    _luke(b, mg, (-3.0, 0.0), fahrer, 9.5)
    for sy in (-1, 1):
        y = sy * 16.1
        # Armgehaeuse: gefaste Platte mit Naht
        arm = [(-6.5, y - 3.4), (6.0, y - 3.4), (7.2, y - 2.3), (7.2, y + 2.3), (6.0, y + 3.4),
               (-6.5, y + 3.4)]
        _platte(b, name, arm, 0.94, 0.84)
        _fase(b, name, arm, 0.9)
        _naht(b, name, (1.6, y - 2.6), (1.6, y + 2.6), 2)
        _abrieb(b, rnd, arm, 6)
        # Verschluss und Zufuehrung
        b.rect(STAHL_DK, 4.8, y - 2.1, 4.4, 4.2, 0.6)
        b.rect(STAHL, 5.2, y - 1.7, 3.6, 3.4, 0.5)
        b.linie(STAHL_HELL, (5.4, y - 1.5), (8.4, y - 1.5), 0.3)
        b.rect(STAHL_DK, 6.4, y - 1.1, 1.2, 2.2, 0.2)
        # Rohr mit gelochtem Kuehlmantel, Rohrschelle, Muendungsbremse mit Schlitzen
        _lauf(b, 8.6 + r, 18.4 + r, y, 1.2, 4, (10.0 + r, 14.4 + r))
        b.rect(STAHL_DK, 15.6 + r, y - 1.6, 0.9, 3.2, 0.3)
        b.rect(STAHL_DK, 18.0 + r, y - 1.6, 3.2, 3.2, 0.5)
        b.rect(STAHL, 18.3 + r, y - 1.3, 2.6, 2.6, 0.4)
        for xx in (18.9, 20.0):
            b.rect((26, 24, 22), xx + r, y - 1.6, 0.45, 3.2, 0.1)
        # Trommelmagazin mit Rippen, Zufuehrschacht zum Verschluss
        b.kreis(STAHL_DK, (-1.8, y), 3.4)
        b.kreis(dk, (-1.8, y), 2.9)
        for i in range(10):
            w = math.radians(i * 36.0)
            b.linie(lack, (-1.8 + math.cos(w) * 1.2, y + math.sin(w) * 1.2),
                    (-1.8 + math.cos(w) * 2.6, y + math.sin(w) * 2.6), 0.35)
        b.kreis(STAHL_DK, (-1.8, y), 1.1)
        b.kreis(STAHL_HELL, (-2.1, y - 0.3), 0.4)
        for i in range(4):                                              # Gurt in den Verschluss
            b.rect((148, 120, 56), 1.4 + i * 0.85, y - 0.9 - sy * 0.6, 0.6, 1.8, 0.1)
        # Schulterstueck mit Warnwinkeln und Lager
        sx0, sy0 = -9.8, (y - sy * 3.6) - (1.9 if sy > 0 else 0.0)
        b.rect(_rand(name), sx0, sy0, 8.0, 1.9, 0.3)
        _warnwinkel(b, sx0 + 0.3, sy0 + 0.3, 7.4, 1.3, 0.6, 5)
        _lager(b, (-4.4, y), 2.0)
    _staub(b, rnd, 14, -6, 7, -19.5, -13, _STAUB_FARBEN)
    _staub(b, rnd, 14, -6, 7, 13, 19.5, _STAUB_FARBEN)
    return b.fertig()


def _tank(b, name, x0, x1, y, r, rnd):
    """Ein Brennstofftank von oben: Zylinder mit gewoelbten Enden, zwei
    Spannbaender, Ventil, Warnband."""
    lack, hell, dk = _farben(name)
    b.rect(_rand(name), x0, y - r, x1 - x0, 2 * r, r * 0.55)
    b.rect(dk, x0 + 0.3, y - r + 0.3, x1 - x0 - 0.6, 2 * r - 0.6, r * 0.5)
    b.rect(lack, x0 + 0.6, y - r + 0.6, x1 - x0 - 1.2, r * 1.1, r * 0.4)
    b.linie(hell, (x0 + r * 0.8, y - r * 0.55), (x1 - r * 0.8, y - r * 0.55), 0.5)
    for xx in (x0 + (x1 - x0) * 0.3, x0 + (x1 - x0) * 0.7):            # Spannbaender
        b.rect(STAHL_DK, xx - 0.5, y - r - 0.2, 1.0, 2 * r + 0.4, 0.2)
        b.rect(STAHL, xx - 0.25, y - r, 0.5, 2 * r, 0.1)
        b.kreis(STAHL_DK, (xx, y + r + 0.1), 0.35)
    _warnwinkel(b, x0 + (x1 - x0) * 0.42, y - r + 0.4, (x1 - x0) * 0.18, 2 * r - 0.8, 0.5, 2)
    b.kreis(STAHL_DK, (x0 + 0.4, y), 1.0)                               # Ventil
    b.kreis((150, 40, 30), (x0 + 0.4, y), 0.6)
    b.kreis(STAHL_HELL, (x0 + 0.25, y - 0.15), 0.2)


def _rumpf_glut(fahrer, rk) -> pygame.Surface:
    """Flammenwerfer und Panzerkanone, zwei Brennstofftanks im Ruecken mit
    Leitungen zum Flammenarm, eine runde Kabine mit Hitzeflecken."""
    name = "glutstampfer"
    mg = mass(name)
    lack, hell, dk = _farben(name)
    b = _Blatt(N, mg)
    rnd = random.Random(7720)
    r = -rk / mg
    # Tankgestell und Tanks
    b.rect(STAHL_DK, -15.0, -9.0, 6.4, 18.0, 0.8)
    b.rect(GELENK, -14.6, -8.6, 5.6, 17.2, 0.6)
    for sy in (-1, 1):
        _tank(b, name, -18.4, -8.6, sy * 4.4, 3.2, rnd)
    # Leitungen: vom Tank um die Kabine zum Flammenarm (Schlauch mit Schellen)
    pfad = [(-9.6, -6.2), (-9.0, -9.4), (-6.8, -11.4), (-3.0, -12.2)]
    b.linien(STAHL_DK, pfad, 1.0)
    b.linien((60, 56, 50), pfad, 0.6)
    for q in pfad[1:3]:
        b.rect(STAHL_DK, q[0] - 0.5, q[1] - 0.6, 1.0, 1.2, 0.2)
    um = [(9.5, -4.0), (7.0, -8.6), (2.0, -10.0), (-6.0, -9.6), (-9.6, -6.0), (-9.6, 6.0),
          (-6.0, 9.6), (2.0, 10.0), (7.0, 8.6), (9.5, 4.0)]
    _kabine(b, name, um, 4.0, rnd, sitze=(-5.0,))
    b.poly((20, 26, 32), [(8.8, -2.8), (6.8, -2.8), (6.8, 2.8), (8.8, 2.8)])     # Sichtscheibe
    b.poly((52, 70, 86), [(8.5, -2.4), (7.3, -2.4), (7.3, -0.6), (8.5, -0.6)])
    b.linie((150, 176, 196), (8.2, -2.1), (7.5, -1.0), 0.25)
    team = _streifen(fahrer)
    if team is not None:
        b.rect(team, 5.0, -8.4, 1.2, 16.8, 0.3)
    for _ in range(10):                                                 # Hitzeflecken, angelaufen
        q = (rnd.uniform(-8, 6), rnd.uniform(-9, -4))
        b.kreis((86, 56, 40), q, rnd.uniform(0.7, 1.5))
        b.kreis((70, 66, 96), (q[0] + 0.3, q[1] + 0.2), 0.3)
    _luke(b, mg, (-2.4, 0.0), fahrer, 8.6)
    # Links: der Flammenwerfer
    y = -13.4
    arm = [(-5.5, y - 2.8), (5.0, y - 2.8), (6.2, y - 1.7), (6.2, y + 1.7), (5.0, y + 2.8),
           (-5.5, y + 2.8)]
    _platte(b, name, arm, 0.94, 0.82)
    _fase(b, name, arm, 0.9)
    _abrieb(b, rnd, arm, 5)
    _lager(b, (-3.2, y), 1.8)
    b.rect(STAHL_DK, 5.4, y - 2.0, 3.4, 4.0, 0.6)                        # Pumpe
    b.rect(STAHL, 5.8, y - 1.6, 2.6, 3.2, 0.5)
    b.rohr((-1.0, y + 1.6), (8.6, y + 1.6), 0.45, (150, 40, 30), STAHL_DK)   # Brennstoffleitung
    b.rohr((8.4, y), (14.8, y), 1.25, (70, 72, 96), STAHL_DK)            # angelaufenes Rohr
    for i in range(5):                                                  # Kuehlrippen
        xx = 9.4 + i * 1.1
        b.rect(STAHL_DK, xx, y - 1.6, 0.5, 3.2, 0.1)
    b.rect(STAHL_DK, 14.6, y - 1.9, 2.8, 3.8, 0.8)                       # Duese
    b.rect(STAHL, 14.9, y - 1.5, 1.4, 3.0, 0.5)
    b.kreis(RUSS, (16.9, y), 1.7)
    b.kreis((12, 10, 8), (17.3, y), 1.0)
    b.rect(STAHL_DK, 15.2, y + 1.9, 1.6, 0.8, 0.2)                       # Zuender
    b.kreis(GLUT, (17.0, y + 2.3), 0.6)
    b.kreis((255, 230, 160), (17.0, y + 2.3), 0.28)
    _warnwinkel(b, 1.0, y - 2.4, 3.4, 1.0, 0.5, 3)
    # Rechts: die Panzerkanone mit Rauchabsauger und Rueckholern
    y = 12.75
    arm = [(-6.0, y - 2.6), (7.5, y - 2.6), (8.7, y - 1.5), (8.7, y + 1.5), (7.5, y + 2.6),
           (-6.0, y + 2.6)]
    _platte(b, name, arm, 0.94, 0.82)
    _fase(b, name, arm, 0.9)
    _naht(b, name, (2.0, y - 1.8), (2.0, y + 1.8), 2)
    _abrieb(b, rnd, arm, 5)
    _lager(b, (-3.4, y), 1.8)
    b.rect(STAHL_DK, 6.0, y - 2.1, 5.4, 4.2, 0.5)                        # Wiege
    b.rect(STAHL, 6.4, y - 1.7, 4.6, 3.4, 0.4)
    for k in (-1, 1):                                                   # Rueckholer
        b.rohr((9.0 + r * 0.4, y + k * 1.7), (13.6 + r * 0.4, y + k * 1.7), 0.5,
               (190, 186, 176), STAHL_DK)
    _lauf(b, 10.0 + r, 23.0 + r, y, 1.0)
    b.rect(STAHL_DK, 15.2 + r, y - 1.35, 2.6, 2.7, 0.9)                  # Rauchabsauger
    b.rect(STAHL, 15.5 + r, y - 1.05, 2.0, 1.2, 0.5)
    b.rect(STAHL_DK, 22.4 + r, y - 1.8, 1.3, 3.6, 0.3)                   # Bremse: zwei Platten
    b.rect(STAHL_DK, 24.0 + r, y - 1.8, 1.3, 3.6, 0.3)
    b.linie(STAHL_HELL, (22.5 + r, y - 1.6), (25.2 + r, y - 1.6), 0.25)
    _staub(b, rnd, 10, -5, 7, -16, -11, _STAUB_FARBEN)
    _staub(b, rnd, 10, -5, 8, 10.5, 15, _STAUB_FARBEN)
    return b.fertig()


def _rumpf_bollwerk(fahrer, rk) -> pygame.Surface:
    """Flak-Zwilling rechts, links der Schwenkarm des Schilds (der Schild
    ist ein eigenes Bild), eine kantige Kabine mit Ueberrollbuegel und
    Sensormast."""
    name = "bollwerk"
    mg = mass(name)
    lack, hell, dk = _farben(name)
    b = _Blatt(N, mg)
    rnd = random.Random(7730)
    r = -rk / mg
    # Schildarm: schwerer Schwenkblock an der Schulter, zwei Kolben
    blk = [(-5.0, -16.4), (4.0, -16.4), (5.0, -15.4), (5.0, -10.2), (-5.0, -10.2)]
    _platte(b, name, blk, 0.92, 0.84)
    _fase(b, name, blk, 0.88)
    _gitter(b, -4.2, -15.6, 3.0, 2.2, 4)
    _kolben(b, (-6.8, -9.0), (-1.4, -14.4), 0.85)
    _kolben(b, (6.6, -9.0), (3.0, -14.6), 0.75)
    _lager(b, (0.6, -13.6), 2.2, 8)
    um = [(9.6, -8.0), (8.6, -10.6), (-9.0, -10.6), (-10.4, -9.0), (-10.4, 9.0), (-9.0, 10.6),
          (8.6, 10.6), (9.6, 8.0)]
    _kabine(b, name, um, 5.4, rnd, sitze=(-5.6, 0.8))
    b.rect((18, 22, 26), 7.2, -5.2, 1.6, 10.4, 0.3)                     # breiter Sehschlitz
    b.rect((60, 88, 104), 7.5, -4.8, 0.5, 4.0, 0.1)
    for yy in (-2.6, 0.0, 2.6):
        b.linie(_rand(name), (7.2, yy), (8.8, yy), 0.35)
    team = _streifen(fahrer)
    if team is not None:
        b.rect(team, 6.2, -9.4, 1.2, 18.8, 0.3)
    for sy in (-1, 1):                                                  # Ueberrollbuegel mit Fuessen
        b.rohr((-8.6, sy * 9.2), (3.6, sy * 9.2), 0.6, STAHL, STAHL_DK)
        b.rect(STAHL_DK, 3.0, sy * 9.2 - 0.9, 1.4, 1.8, 0.3)
    b.rohr((-8.6, -9.2), (-8.6, 9.2), 0.6, STAHL, STAHL_DK)
    _gitter(b, -10.0, -3.2, 1.8, 6.4, 5, quer=True)
    _luke(b, mg, (-2.0, 1.0), fahrer, 8.6)
    # Sensormast: Sockel, Schuessel mit Speichen, Antenne mit Licht
    b.rect(STAHL_DK, -11.2, 3.6, 3.6, 3.6, 0.5)
    b.kreis(STAHL_DK, (-9.4, 5.4), 2.5)
    b.kreis(STAHL, (-9.4, 5.4), 1.9)
    for i in range(4):
        w = math.radians(45 + i * 90)
        b.linie(STAHL_DK, (-9.4, 5.4), (-9.4 + math.cos(w) * 1.8, 5.4 + math.sin(w) * 1.8), 0.25)
    b.kreis(STAHL_HELL, (-9.9, 4.9), 0.55)
    b.linie(STAHL_DK, (-10.4, -2.0), (-14.6, -6.0), 0.35)
    b.kreis((220, 70, 60), (-14.6, -6.0), 0.45)
    # Rechts: der Flak-Zwilling - Wiege, Munitionskasten mit Gurt, zwei Rohre
    y0 = 14.8
    arm = [(-6.0, y0 - 3.2), (6.5, y0 - 3.2), (7.7, y0 - 2.1), (7.7, y0 + 2.1), (6.5, y0 + 3.2),
           (-6.0, y0 + 3.2)]
    _platte(b, name, arm, 0.94, 0.84)
    _fase(b, name, arm, 0.9)
    _naht(b, name, (1.6, y0 - 2.4), (1.6, y0 + 2.4), 2)
    _abrieb(b, rnd, arm, 6)
    b.rect(STAHL_DK, 4.8, 11.4, 4.6, 6.8, 0.6)
    b.rect(STAHL, 5.2, 11.8, 3.8, 6.0, 0.5)
    b.linie(STAHL_HELL, (5.4, 12.0), (8.8, 12.0), 0.3)
    for y in (13.6, 16.0):
        _lauf(b, 8.6 + r, 19.0 + r, y, 0.8, 3, (10.0 + r, 13.2 + r))
        b.rect(STAHL_DK, 18.4 + r, y - 1.0, 2.6, 2.0, 0.5)              # Feuerdaempfer
        for xx in (18.9, 19.8, 20.5):
            b.rect((30, 28, 26), xx + r, y - 1.0, 0.3, 2.0, 0.1)
    b.rect(STAHL_DK, 12.8 + r * 0.5, 12.4, 1.0, 4.8, 0.3)
    b.rect((40, 50, 34), -5.0, 12.2, 5.4, 5.2, 0.5)                     # Munitionskasten
    b.rect((86, 104, 62), -4.6, 12.6, 4.6, 4.4, 0.4)
    b.linie((112, 132, 80), (-4.4, 12.8), (-0.4, 12.8), 0.3)
    for i in range(5):
        b.rect((160, 130, 60), 0.6 + i * 0.8, 14.2, 0.55, 1.6, 0.1)
    _lager(b, (-2.2, 11.0), 1.4, 5)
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
    """Die Schildplatte, quer zur Blickrichtung (spannt in y), Mitte (0, 0).
    Seit 0.34.172 neu (gemeldet: "nicht mechanisch genug, zu simpel"): eine
    dicke, vorn gefaste Panzerplatte aus drei Segmenten mit Naehten und
    Bolzen, vorn ein Sichtblock mit Glas, hinten zwei Scharniere mit Bolzen
    fuer den Schwenkarm, an den Enden Warnwinkel, Einschlaege mit blankem
    Rand."""
    name = "bollwerk"
    lack, hell, dk = _farben(name)
    b = _Blatt(N, mass(name))
    rnd = random.Random(7740)
    rand = _rand(name)
    # Scharniere hinten (zum Arm), unter der Platte
    for yy in (-6.5, 6.5):
        b.rect(STAHL_DK, -4.4, yy - 1.6, 3.0, 3.2, 0.4)
        b.rect(GELENK, -4.0, yy - 1.2, 2.2, 2.4, 0.3)
        b.kreis(STAHL_DK, (-3.0, yy), 0.75)
        b.kreis(STAHL_HELL, (-3.2, yy - 0.2), 0.25)
    # Die Platte: hinten gerade, vorn gefast (Keil), Enden abgeschraegt
    um = [(-2.0, -14.6), (1.8, -14.6), (3.4, -12.8), (3.4, 12.8), (1.8, 14.6), (-2.0, 14.6)]
    b.poly((22, 24, 26), [(x + 0.5, y * 1.02 + 0.5) for x, y in um])
    b.poly(rand, um)
    b.poly(dk, _schrumpfen(um, 0.86, 0.97, -0.05))
    vorn = [(0.9, -13.6), (2.0, -13.6), (3.0, -12.4), (3.0, 12.4), (2.0, 13.6), (0.9, 13.6)]
    b.poly(lack, vorn)                                                  # Fase vorn im Licht
    b.linie(hell, (2.9, -12.2), (2.9, 12.2), 0.4)
    b.linie(hell, (1.0, -13.5), (2.0, -13.5), 0.35)
    b.linie(rand, (0.9, -13.6), (0.9, 13.6), 0.35)
    # Drei Segmente: Naehte mit Bolzenreihen
    for yy in (-4.6, 4.6):
        b.linie(rand, (-1.8, yy), (3.2, yy), 0.5)
        b.linie(hell, (-1.6, yy + 0.4), (3.0, yy + 0.4), 0.2)
        for xx in (-1.0, 0.2, 1.6):
            b.kreis(rand, (xx, yy - 0.9), 0.32)
            b.kreis(hell, (xx - 0.08, yy - 0.98), 0.12)
    for yy in (-12.6, -8.6, 8.6, 12.6):
        b.kreis(rand, (-0.9, yy), 0.4)
        b.kreis(STAHL_HELL, (-1.0, yy - 0.1), 0.15)
    # Sichtblock vorn in der Mitte
    b.rect(rand, 2.4, -2.6, 2.4, 5.2, 0.4)
    b.rect(lack, 2.6, -2.3, 1.8, 4.6, 0.3)
    b.rect((18, 22, 28), 3.6, -1.6, 0.9, 3.2, 0.2)
    b.rect((70, 104, 124), 3.8, -1.3, 0.35, 1.2, 0.1)
    b.linie(hell, (2.7, -2.2), (4.2, -2.2), 0.25)
    # Warnwinkel an beiden Enden
    _warnwinkel(b, -1.6, -14.2, 3.0, 2.4, 0.0, 2)
    _warnwinkel(b, -1.6, 11.8, 3.0, 2.4, 0.0, 2)
    _staub(b, rnd, 16, -1.6, 2.8, -12.0, 12.0, _STAUB_FARBEN)
    _abrieb(b, rnd, um, 10)
    for _ in range(7):                                                  # Einschlaege
        q = (rnd.uniform(0.6, 2.8), rnd.uniform(-11.5, 11.5))
        b.kreis(STAHL_HELL, q, rnd.uniform(0.4, 0.6))
        b.kreis((34, 36, 40), q, rnd.uniform(0.22, 0.34))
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
    k = _raster(winkel)

    def bauen():
        roh = _ROH.get(schluessel)
        if roh is None:
            roh = beine(name, su / float(w["phasen"]), sw / float(w["weiten"]))
            _ROH[schluessel] = roh
        return drehen_mittig(roh, -k)
    return _merken_sparsam(schluessel + (k,), name, k, bauen,
                           lambda: bilder.gedreht(name, winkel))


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
