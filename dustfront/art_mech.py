"""
DUSTFRONT - der SCHREITER, gezeichnet (seit 0.34.163)
=====================================================

Ein Mech wie die Exosuits aus Helldivers 1, aber im Stil des Panzers
(art_fahrzeuge.panzer_wanne / panzer_turm): dieselbe Palette, dieselbe
Zeichenflaeche (`_Blatt`, vierfach gross, weich verkleinert), Staub und
Rost, Blick nach +x.

Zwei Teile wie beim Panzer:

* **Beine** (`beine`, die "Wanne"): Huefte, gepanzerter Oberschenkel,
  Knie, Schienbein mit zwei Hydraulikstangen und ein flacher, zweiteiliger
  Fuss. Sie liegen unter den Armen und sind nur teilweise zu sehen
  (gewuenscht: "die beine existieren aber halt nicht komplett sichtbar") -
  man sieht sie vor und hinter den Armen herausschreiten, und wenn der
  Rumpf quer zur Laufrichtung steht.
* **Rumpf** (`rumpf`, der "Turm"): Kabine mit Luke und Pilot, links eng
  angesetzt der Arm mit dem Zwillings-MG, rechts der Raketenkasten.

Der Gang: jedes Bein steht die halbe Zeit (der Fuss bleibt am Boden, der
Koerper schiebt sich darueber) und schwingt die andere Haelfte. `u` ist die
Phase (0 bis 1, ein ganzer Doppelschritt), `weite` die Schrittweite (0 im
Stand, dann stehen beide Fuesse unter dem Koerper).
"""

from __future__ import annotations

import math
import random

import pygame

from . import art
from . import config as K
from .art_fahrzeuge import (GROESSE, N, PZ_DK, PZ_HELL, PZ_LACK, PZ_SCHATTEN, _ROST, _SS, _Blatt,
                            _kombi_fahrer, _merken, _merken_sparsam, _raster, _schatten,
                            _schrumpfen, _staub, _wrack)
from .core import drehen_mittig, platzhalter

_S = K.SCHREITER
MG = GROESSE * _S["bild_faktor"]          # Entwurfspixel -> Spielpixel
_NEUTRAL = (K.C_HULL, K.C_HULL_SH, K.C_TEAL)

_STAUB_FARBEN = [(150, 140, 96), (120, 110, 72), (176, 166, 126), (110, 96, 64)]
STAHL = (90, 88, 82)
STAHL_DK = (28, 26, 24)
STAHL_HELL = (126, 122, 112)
GELENK = (70, 66, 56)
# Beinpanzer dunkler als die Kabine, damit man die Teile trennt.
BEIN_LACK = (108, 100, 66)
BEIN_HELL = (140, 132, 92)
BEIN_SCH = (78, 72, 46)


def _platte(b, umriss, fx=0.93, fy=0.91):
    """Wie beim Panzer: dunkler Rand, Lack innen."""
    b.poly(PZ_DK, umriss)
    b.poly(PZ_LACK, _schrumpfen(umriss, fx, fy, -0.2))


# ──────────────────────────────── Gang

def bein_lage(q: float, weite: float) -> tuple:
    """(vor, hebt) eines Beins bei der Phase `q` (0 bis 1): die erste Haelfte
    steht der Fuss (er wandert gleichmaessig von vorn nach hinten, so wie der
    Koerper sich ueber ihn schiebt), die zweite schwingt er im Bogen nach vorn."""
    s = _S["schritt"] * weite
    q %= 1.0
    if q < 0.5:
        return s * (1.0 - 4.0 * q), 0.0
    t = (q - 0.5) * 2.0
    return -s * math.cos(math.pi * t), math.sin(math.pi * t) * min(1.0, weite * 2.0)


# ──────────────────────────────── Beine

def _fuss(b, vor, yl, hebt, rnd):
    """Zweiteiliger, flacher Fuss: Fersenplatte, Scharnier, Zehenplatte mit
    zwei Fugen (keine Krallen - "das ist kein Dinosaurier")."""
    g = 1.15 + 0.08 * hebt                 # gehoben ist er naeher am Auge
    if hebt > 0.05:                        # Schatten unter dem gehobenen Fuss
        b.rect((0, 0, 0, 70), vor - 5.0 + 1.2 * hebt, yl - 2.6 + 1.0 * hebt, 11.0, 5.4, 1.8)
    b.rect(STAHL_DK, vor - 5.4 * g, yl - 2.7 * g, 5.0 * g, 5.4 * g, 1.0)          # Ferse
    b.rect(STAHL, vor - 5.0 * g, yl - 2.3 * g, 4.2 * g, 4.6 * g, 0.8)
    b.linie(STAHL_HELL, (vor - 4.6 * g, yl - 1.9 * g), (vor - 1.4 * g, yl - 1.9 * g), 0.5)
    zeh = [(vor + 0.2, yl - 3.0 * g), (vor + 5.6 * g, yl - 2.6 * g), (vor + 6.6 * g, yl - 1.6 * g),
           (vor + 6.6 * g, yl + 1.6 * g), (vor + 5.6 * g, yl + 2.6 * g), (vor + 0.2, yl + 3.0 * g)]
    b.poly(STAHL_DK, zeh)
    b.poly(STAHL, [(x * 0.92 + vor * 0.08 + 0.2, yl + (y - yl) * 0.82) for x, y in zeh])
    b.linie(STAHL_HELL, (vor + 0.9, yl - 2.2 * g), (vor + 5.4 * g, yl - 2.0 * g), 0.5)
    for k in (-1, 1):
        b.linie(STAHL_DK, (vor + 2.2, yl + k * 0.9 * g), (vor + 6.2 * g, yl + k * 0.8 * g), 0.35)
    b.rect(STAHL_DK, vor - 0.8, yl - 2.2 * g, 1.4, 4.4 * g, 0.4)                  # Scharnier
    b.rect(GELENK, vor - 0.5, yl - 1.8 * g, 0.8, 3.6 * g, 0.3)
    _staub(b, rnd, 7, vor - 4.5, vor + 5.5, yl - 2.2, yl + 2.2, [(120, 112, 90), (100, 94, 78)])


def _bein(b, vor, hebt, yl, rnd):
    kx = 2.4 + vor * 0.45                  # das Knie folgt dem Fuss halb
    _fuss(b, vor, yl, hebt, rnd)
    # Schienbein: Stahlkasten vom Knoechel zum Knie, zwei blanke Hydraulikstangen
    x0, x1 = min(vor, kx), max(vor, kx)
    b.rect(STAHL_DK, x0 - 1.0, yl - 1.9, x1 - x0 + 2.0, 3.8, 0.6)
    b.rect(GELENK, x0 - 0.6, yl - 1.5, x1 - x0 + 1.2, 3.0, 0.5)
    for k in (-1, 1):
        b.rohr((vor + 0.6, yl + k * 2.2), (kx - 0.4, yl + k * 2.2), 0.7, (176, 172, 160), STAHL_DK)
    b.kreis(STAHL_DK, (vor, yl), 1.5)                                  # Knoechel
    b.kreis(GELENK, (vor, yl), 1.0)
    b.kreis(STAHL_HELL, (vor - 0.3, yl - 0.3), 0.35)
    # Oberschenkel: Panzerplatte von der Huefte bis ans Knie, Lueftungsschlitze
    a0, a1 = -3.6, kx + 0.6
    um = [(a0, yl - 2.5), (a1 - 0.8, yl - 2.6), (a1, yl - 1.8), (a1, yl + 1.8), (a1 - 0.8, yl + 2.6),
          (a0, yl + 2.5)]
    b.poly(PZ_DK, um)
    b.poly(BEIN_LACK, [(x * 0.92, yl + (y - yl) * 0.82) for x, y in um])
    b.linie(BEIN_HELL, (a0 + 0.6, yl - 1.9), (a1 - 0.9, yl - 1.9), 0.6)
    b.linie(BEIN_SCH, (a0 + 0.6, yl + 1.9), (a1 - 0.9, yl + 1.9), 0.6)
    for i in range(3):
        xx = a0 + 1.4 + i * 1.2
        b.linie((40, 36, 24), (xx, yl - 1.0), (xx, yl + 1.0), 0.4)
    b.kreis(PZ_DK, (kx + 1.2, yl), 2.1)                                # Kniekappe
    b.kreis(BEIN_LACK, (kx + 1.2, yl), 1.6)
    b.kreis(BEIN_HELL, (kx + 0.8, yl - 0.5), 0.6)
    b.kreis(STAHL_DK, (-3.2, yl), 2.0)                                 # Huefte
    b.kreis(GELENK, (-3.2, yl), 1.4)


def beine(u: float = 0.0, weite: float = 0.0) -> pygame.Surface:
    """Beide Beine bei der Phase `u` und der Schrittweite `weite`; das linke
    (-y) bei `u`, das rechte eine halbe Phase weiter."""
    b = _Blatt(N, MG)
    rnd = random.Random(912)
    by = _S["bein_y"]
    # Das Becken zwischen den Hueften: liegt unter der Kabine, man sieht es
    # nur, wenn der Rumpf weit gedreht ist.
    b.rect(STAHL_DK, -5.6, -by + 1.0, 4.8, 2 * by - 2.0, 1.0)
    b.rect(GELENK, -5.2, -by + 1.6, 4.0, 2 * by - 3.2, 0.8)
    for sy, versatz in ((-1, 0.0), (1, 0.5)):
        vor, hebt = bein_lage(u + versatz, weite)
        _bein(b, vor, hebt, sy * by, rnd)
    return b.fertig()


# ──────────────────────────────── Rumpf

def _streifen(fahrer):
    """Die Farbe der Mannschaft fuer den Streifen ueber der Bugplatte."""
    if isinstance(fahrer, tuple) and len(fahrer) >= 4:
        return fahrer[0]
    if isinstance(fahrer, dict) and fahrer.get("team"):
        for kombi in K.TEAMS["kombi"]:
            if kombi["name"].lower() == str(fahrer["team"]).lower():
                return kombi["rumpf"]
    return None


def rumpf(fahrer=None, rueckstoss: float = 0.0) -> pygame.Surface:
    """Kabine mit Luke (leer oder mit Pilot), links das Zwillings-MG, rechts
    der Raketenkasten - beide eng an der Kabine wie im zweiten Entwurf.
    `rueckstoss`: so viele Pixel laufen die MG-Rohre nach dem Schuss zurueck."""
    b = _Blatt(N, MG)
    rnd = random.Random(5301)
    r = -rueckstoss / MG
    # Schulterstreben hinten, von der Kabine zum Arm, ueber dem Bein
    for sy in (-1, 1):
        y0, y1 = sorted((sy * 8.5, sy * 11.5))
        b.rect(STAHL_DK, -9.6, y0, 2.6, y1 - y0, 0.6)
        b.rect(GELENK, -9.2, y0 + 0.4, 1.8, y1 - y0 - 0.8, 0.5)
    # Kabine: Vieleck wie der Turm
    umriss = [(10, -5), (7, -9.5), (-7, -10), (-10, -7.5), (-10, 7.5), (-7, 10), (7, 9.5), (10, 5)]
    b.poly((40, 36, 22), [(x * 1.05, y * 1.06) for x, y in umriss])
    _platte(b, umriss)
    b.linien(PZ_HELL, [(8.8, -5.4), (6.2, -8.6), (-6.6, -9.0), (-8.9, -7.0)], 0.9)
    b.linien(PZ_SCHATTEN, [(8.8, 5.4), (6.2, 8.6), (-6.6, 9.0), (-8.9, 7.0)], 0.9)
    b.poly(PZ_HELL, [(9.4, -4.6), (7.2, -8.4), (4.2, -8.4), (4.2, 8.4), (7.2, 8.4), (9.4, 4.6)])
    b.linie(PZ_DK, (4.2, -8.4), (4.2, 8.4), 0.6)
    b.rect((32, 40, 46), 7.6, -2.4, 1.2, 4.8, 0.3)                      # Sehschlitz
    team = _streifen(fahrer)
    if team is not None:
        b.rect(team, 5.0, -8.0, 1.4, 16.0, 0.3)
    for x in (-6.5, -2.5, 1.5):
        for sy in (-1, 1):
            b.kreis(PZ_DK, (x, sy * 8.4), 0.45)
    _staub(b, rnd, 34, -9, 9, -8.5, 8.5, _STAUB_FARBEN)
    for _ in range(6):
        b.kreis(rnd.choice(_ROST), (rnd.uniform(-9, 8), rnd.choice((-1, 1)) * rnd.uniform(7.5, 9)),
                rnd.uniform(0.3, 0.7))
    # Luke mit Pilot - wie die Kommandantenkuppel des Panzers
    c = (-2.0, 0.0)
    rr = 9.0 / MG
    b.kreis(PZ_DK, c, rr + 0.9)
    b.kreis(PZ_SCHATTEN, c, rr + 0.2)
    if fahrer is None:
        b.kreis(PZ_DK, c, rr - 0.6)
        b.kreis(PZ_LACK, c, rr - 1.2)
        b.kreis(PZ_HELL, (c[0] - 1.4, c[1] - 1.4), 1.6)
        b.rect(PZ_DK, c[0] - rr - 0.4, c[1] - 1, 2.4, 2, 0.4)
    else:
        b.kreis((18, 16, 14), c, rr - 0.4)
        b.ellipse(PZ_DK, c[0] - rr - 3.6, c[1] - 5.2, 3.6, 10.4)        # Deckel hochgeklappt
        b.ellipse(PZ_HELL, c[0] - rr - 3.2, c[1] - 4.6, 2.7, 9.2)
        art._insasse_auf(b.s, _SS, N // 2, fahrer, c[0] * MG, c[1] * MG, arme=None)
        innen = 6.4 / MG
        b.segment(PZ_DK, innen, rr + 0.2, -180, 180, c[0], c[1])
        b.segment(PZ_SCHATTEN, innen + 0.4 / MG, rr - 0.3, -180, 180, c[0], c[1])
        b.segment(PZ_HELL, innen + 0.5 / MG, innen + 1.3 / MG, -170, -100, c[0], c[1])
    # linker Arm: Zwillings-MG
    arm = [(-5, -16), (6, -16), (7, -15), (7, -11.5), (-5, -11.5)]
    _platte(b, arm, 0.94, 0.86)
    b.linie(PZ_HELL, (-4.2, -15.3), (6.0, -15.3), 0.7)
    b.rect((40, 50, 34), -4.2, -15.2, 4.4, 3.0, 0.5)                    # Gurtkasten
    b.rect((86, 104, 62), -3.8, -14.8, 3.6, 2.2, 0.4)
    for yy in (-14.6, -12.8):
        b.rohr((7.0, yy), (16.5 + r, yy), 1.3, STAHL, STAHL_DK)
        b.rect(STAHL_DK, 15.6 + r, yy - 0.8, 1.8, 1.6, 0.4)
    b.rect(STAHL_DK, 10.5 + r * 0.5, -15.4, 1.0, 3.4, 0.3)
    # rechter Arm: Raketenkasten, 2 x 3 Rohre
    arm = [(-5, 11.5), (7.5, 11.5), (8.5, 12.5), (8.5, 16.5), (-5, 16.5)]
    _platte(b, arm, 0.94, 0.86)
    b.linie(PZ_HELL, (-4.2, 12.2), (7.4, 12.2), 0.7)
    for iy in range(2):
        for ix in range(3):
            q = (7.6 - ix * 2.5, 13.2 + iy * 2.2)
            b.kreis(PZ_DK, q, 0.95)
            b.kreis((24, 22, 20), q, 0.65)
    b.linie(PZ_DK, (0.6, 11.8), (0.6, 16.2), 0.5)
    _staub(b, rnd, 12, -4.5, 7, -15.5, -12, _STAUB_FARBEN)
    _staub(b, rnd, 12, -4.5, 8, 12, 16, _STAUB_FARBEN)
    return b.fertig()


def ganz(fahrer=None) -> pygame.Surface:
    """Beine und Rumpf in einem Bild (fuer das Wrack und die Vorschau)."""
    s = beine(0.0, 0.0).copy()
    r = rumpf(fahrer)
    s.blit(_rumpf_schatten_aus(r), (1, 2))
    s.blit(r, (0, 0))
    return s


def _rumpf_schatten_aus(bild: pygame.Surface) -> pygame.Surface:
    """Der Rumpf steht hoeher als die Beine: sein Schatten faellt nach rechts
    unten auf sie - dadurch liest man die Beine als darunter."""
    return pygame.mask.from_surface(bild, 30).to_surface(
        setcolor=(0, 0, 0, _S["rumpf_schatten"]), unsetcolor=(0, 0, 0, 0))


# ──────────────────────────────── Bewegte Fassungen (wie art_fahrzeuge.wanne_bild)

_ROH: dict = {}


def _stufen(u: float, weite: float) -> tuple:
    q = _S["phasen"]
    return int(round((u % 1.0) * q)) % q, int(round(max(0.0, min(1.0, weite)) * _S["weiten"]))


def beine_bild(bilder, winkel: float, u: float, weite: float) -> pygame.Surface:
    """Die gedrehten Beine in dieser Phase. Ungedreht je Stufe gemerkt
    (16 Phasen x 5 Weiten), gedreht im kleinen Speicher der Wannen."""
    su, sw = _stufen(u, weite)
    if sw == 0:
        return bilder.gedreht("schreiter", winkel)
    schluessel = ("schreiter", su, sw)
    k = _raster(winkel)

    def bauen():
        roh = _ROH.get(schluessel)
        if roh is None:
            roh = beine(su / float(_S["phasen"]), sw / float(_S["weiten"]))
            _ROH[schluessel] = roh
        return drehen_mittig(roh, -k)
    return _merken_sparsam(schluessel + (k,), "schreiter", k, bauen,
                           lambda: bilder.gedreht("schreiter", winkel))


def rumpf_schatten(bilder, name: str, winkel: float) -> pygame.Surface:
    """Der Schatten des Rumpfs auf den Beinen, gedreht und gemerkt - der
    Umriss ist fuer jeden Insassen derselbe."""
    k = _raster(winkel)
    # Je Mech ein eigener Umriss (seit 0.34.169): der Schluessel traegt die Art.
    return _merken((name.split("_rumpf")[0] + "_rumpf_schatten", k),
                   lambda: _rumpf_schatten_aus(bilder.gedreht(name, k)))


def rumpf_mit_rueckstoss(fahrer, rk: float) -> pygame.Surface:
    """Fuer art_fahrzeuge.aufbau_bild: der Rumpf mit zurueckgelaufenen Rohren."""
    return rumpf(fahrer, rk)


# ──────────────────────────────── Fussabdruck

_ABDRUECKE: dict = {}


def fussabdruck(winkel: float) -> pygame.Surface:
    """Ein Abdruck im Sand: Ferse und Zehenplatte, etwas dunkler als der
    Boden; gedreht auf 15 Grad genau gemerkt."""
    k = int(round(winkel / 15.0)) * 15 % 360
    hit = _ABDRUECKE.get(k)
    if hit is not None:
        return hit
    g = MG * 1.15
    w, h = int(13 * g) + 4, int(6.4 * g) + 4
    s = pygame.Surface((w, h), pygame.SRCALPHA)
    farbe = (40, 30, 16, _S["abdruck_deckkraft"])
    mx, my = w / 2.0, h / 2.0
    pygame.draw.rect(s, farbe, (mx - 5.4 * g, my - 2.7 * g, 5.0 * g, 5.4 * g), border_radius=2)
    pygame.draw.polygon(s, farbe, [(mx + 0.2 * g, my - 3.0 * g), (mx + 5.6 * g, my - 2.6 * g),
                                   (mx + 6.6 * g, my - 1.6 * g), (mx + 6.6 * g, my + 1.6 * g),
                                   (mx + 5.6 * g, my + 2.6 * g), (mx + 0.2 * g, my + 3.0 * g)])
    hit = pygame.transform.rotate(s, -k)
    _ABDRUECKE[k] = hit
    return hit


# ──────────────────────────────── Bilder fuer Bilder.bild

@platzhalter("schreiter")
def _schreiter():
    return beine(0.0, 0.0)


@platzhalter("schreiter_rumpf")
def _schreiter_rumpf():
    return rumpf()


@platzhalter("schreiter_rumpf_fahrer")
def _schreiter_rumpf_fahrer():
    return rumpf(_NEUTRAL)


@platzhalter("schreiter_wrack")
def _schreiter_wrack():
    return _wrack(ganz(), 7301)


@platzhalter("schreiter_schatten")
def _schreiter_schatten():
    return _schatten(int(34 * MG), int(34 * MG), 30)


def _rumpf_team(kombi):
    def z():
        return rumpf(_kombi_fahrer(kombi))
    return z


for _kombi in K.TEAMS["kombi"]:
    platzhalter("schreiter_rumpf_%s_fahrer" % _kombi["name"].lower())(_rumpf_team(_kombi))
