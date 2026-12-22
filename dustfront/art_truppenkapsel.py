"""
DUSTFRONT - Das Aussehen der Truppenkapsel (seit 0.34.186)
=========================================================

Gewuenscht: "eine neue Art Hellpods, wie die Landekapseln aus 40k ... an den
Seiten Luken, die aufgehen und sich auf den Boden absenken, wo dann Bots
rauskommen", und nach dem ersten (viereckigen) Entwurf: "6 Tueren bitte,
sechseckige Form", die Form der Vorlage so weit es geht. Uebernommen ist die
Bauart (Luken als Waende, die zu Rampen werden; hohe Flossen an den Ecken, die
als Geruest stehen bleiben; Sitze um eine Saeule), nicht deren Abzeichen.

**Ein echtes 3D-Modell, gezeichnet wie die Mauern des Spiels** (render.py,
`_stehende_zeichnen`): das Auge steht ueber der Bildmitte, ein Punkt in der
Hoehe h rueckt um den Faktor auge / (auge - h) von ihr weg. In der Bildmitte
sieht man die Kapsel also von oben, am Rand neigt sie sich, und schwenkt die
Kamera, sieht man sie aus anderem Winkel - wie jede Mauer. Licht von oben
links wie bei allen Bildern, harte Tonstufen statt weicher Verlaeufe,
gezeichnet in der Groesse, in der sie erscheint (keine Vergroesserung), dazu
die dunkle Umrisslinie des Spiels.

Aufbau (Masse in K.TRUPPENKAPSEL, `masse()`):

* **Grundplatte**: ein Sechseck, oben der Boden (Gitter, Warnschwellen vor
  jeder Luke, rote Lampen in den Ecken).
* **Sechs Luken**: Trapeze, unten am Rand angeschlagen, oben unter den
  Kopfring gelehnt - geschlossen eine sechsseitige Pyramide. Aussen ein
  Stahlrahmen, darin das Feld in der Farbe der Seite mit einem hellen Winkel,
  unten Warnstreifen ueber angelaufenem Blech, oben das Gehaeuse des
  Sprengbolzens. Innen (die Rampe): Riffelblech, Handlaeufe, Laufpfeile,
  Warnstreifen an der Spitze, zwei rote Lampen am Scharnier.
* **Sechs Flossen an den Ecken**: Klingen vom Boden (mit Fuss) bis weit ueber
  den Kopf, die Aussenkante gelb-schwarz, oben ein Band der Seite. Sie sind
  das Geruest: sie bleiben stehen, wenn die Luken fallen, und tragen den Kopf.
* **Der Kopf**: Ring mit den sechs Sprengbolzen, Haube, Kuppel mit dem
  Leitlicht der Seite, eine Antenne.
* **Innen**: die Saeule mit Lichtstreifen der Seite, sechs Sitze mit gelben
  Buegeln - jeder schaut auf seine Luke.

Wer vor wem liegt, ergibt sich aus Ebenen, die zwei Teile trennen (eine
Luke liegt immer in einer Ebene, die das Innere von allem draussen trennt;
die Flossen stehen jenseits einer senkrechten Ebene um die Saeule) - je nach
Auge wird erst das hintere, dann das vordere gezeichnet.

* `phi_bei(t)`: Winkel der Luken `t` Sekunden nach dem Einschlag.
* `zeichnen(ziel, x, y, ...)`: die stehende Kapsel; `schicht` "boden" (Schatten,
  liegende Luken, Boden - vor den Figuren) oder "oben" (der Rest).
* `fall(...)`: die fallende Kapsel mit Glut, Rauch, Schatten und Zielmarke.
"""

from __future__ import annotations

import heapq
import math
import random

import pygame

from . import config as K
from . import art_kapsel as AK

TK = K.TRUPPENKAPSEL
TUEREN = 6
_TAN30 = math.tan(math.radians(30.0))
_COS30 = math.cos(math.radians(30.0))

# Farben (vor dem Licht). Stahl gedeckt wie die Fahrzeuge.
STAHL = (108, 112, 106)
STAHL_DUNKEL = (78, 81, 79)
STAHL_HELL = (156, 158, 146)
RUSS = (46, 40, 36)
ANLAUF = AK.ANLAUF
WARN = AK.WARN
WARN_DUNKEL = AK.WARN_DUNKEL
KANTE = AK.KANTE
KNOCHEN = (214, 206, 182)          # der Winkel auf den Luken
BODEN = (70, 72, 72)
BODEN_FUGE = (46, 47, 48)
RAMPE = (88, 90, 86)
RAMPE_RIEFE = (62, 64, 62)
PFEIL = (190, 172, 100)
SITZ = (88, 80, 60)
BUEGEL = (204, 168, 64)
SAEULE = (92, 96, 94)
LAMPE = (255, 96, 64)

# Licht von oben links (wie drei_d.LICHT), etwas steiler, damit auch die
# Luken auf der Schattenseite noch Zeichnung haben.
_L = (-0.42, -0.5, 0.76)
_LL = math.sqrt(sum(c * c for c in _L))
LICHT = tuple(c / _LL for c in _L)
SCHATTEN_JE_Z = (0.42, 0.34)        # so weit faellt der Schatten je Pixel Hoehe (wie der Funkmast)

_BILDER: dict = {}
MERKEN_HOECHSTENS = 500


def _faktor(n) -> float:
    d = n[0] * LICHT[0] + n[1] * LICHT[1] + n[2] * LICHT[2]
    f = round((0.62 + 0.45 * d) / 0.06) * 0.06       # harte Tonstufen wie in Pixelbildern
    return max(0.32, min(1.12, f))


def _ton(farbe, f: float) -> tuple:
    return (min(255, int(farbe[0] * f)), min(255, int(farbe[1] * f)), min(255, int(farbe[2] * f)))


def lack(team: int) -> tuple:
    """Die Farbe der Seite als Lack auf dem Blech (gedeckt, nicht leuchtend)."""
    return AK._misch(AK.teamfarbe(team), (92, 90, 82), 0.42)


def leuchte(team: int) -> tuple:
    return AK._misch(AK.teamfarbe(team), (255, 255, 255), 0.35)


# ══════════════════════════════════════════════════════════════════
# Masse und Bewegung
# ══════════════════════════════════════════════════════════════════

def masse() -> dict:
    """Alle Masse in Welt-Pixeln (bei Massstab 1)."""
    R, Rt, H, z0 = TK["radius"], TK["kopf"], TK["hoehe"], TK["sockel"]
    d = TK["luke_dicke"]
    a_i = R * _COS30 - 0.4                   # Scharnier (Innenseite der Luke)
    a_o = Rt * _COS30 + 0.3                  # dort liegt die Oberkante geschlossen an
    z_o = H - 1.2
    lang = math.hypot(a_i - a_o, z_o - z0)
    zu = math.degrees(math.atan2(z_o - z0, -(a_i - a_o)))
    offen = math.degrees(math.asin(max(-1.0, min(1.0, (d - z0) / lang))))
    return dict(R=R, Rt=Rt, H=H, z0=z0, d=d, a_i=a_i, lang=lang, phi_zu=zu, phi_offen=offen,
                w_u=a_i * _TAN30 - 1.9, w_o=a_o * _TAN30 - 0.9,
                ring=Rt + 2.4, ring_u=H - 1.6, ring_o=H + 2.4,
                saeule=5.4, frei=11.5, flosse=TK["flosse"])


_M = masse()


def phi_bei(t: float) -> float:
    """Der Winkel der Luken (0 = flach, `phi_zu` = geschlossen) `t` Sekunden
    nach dem Einschlag: erst geschlossen, dann sprengen die Bolzen, die Luken
    kippen nach aussen, fallen immer schneller, schlagen auf und federn
    einmal nach."""
    m = _M
    t = float(t) - TK["auf_nach"] - TK["bolzen"]
    if t <= 0.0:
        return m["phi_zu"]
    fall = TK["tuer_fall"]
    if t < fall:
        u = t / fall
        return m["phi_offen"] + (m["phi_zu"] - m["phi_offen"]) * (1.0 - u * u)
    t -= fall
    if t < TK["federn"]:
        u = t / TK["federn"]
        return m["phi_offen"] + TK["feder_grad"] * math.sin(math.pi * u) * (1.0 - u)
    return m["phi_offen"]


def offen_bei(t: float) -> bool:
    """Liegen die Luken flach und still (dann gehoeren sie zum Boden)?"""
    return t >= TK["auf_nach"] + TK["bolzen"] + TK["tuer_fall"] + TK["federn"]


def aufschlag_bei() -> float:
    """So viele Sekunden nach dem Einschlag schlagen die Luken auf den Boden."""
    return TK["auf_nach"] + TK["bolzen"] + TK["tuer_fall"]


# ══════════════════════════════════════════════════════════════════
# Bausteine des Modells
# ══════════════════════════════════════════════════════════════════

class _Fl:
    """Eine ebene Flaeche: Punkte (3D, Welt-Pixel bei Massstab 1), Normale,
    Ton im Licht, Aufkleber (Punkte, Farbe) und Kantenfarbe."""
    __slots__ = ("p", "n", "ton", "deko", "kante")

    def __init__(self, p, n, farbe, deko=None, kante=None, glut=False) -> None:
        f = 1.0 if glut else _faktor(n)
        self.p = p
        self.n = n
        self.ton = _ton(farbe, f)
        self.deko = [(q, c if g else _ton(c, f)) for (q, c, g) in (deko or ())]
        self.kante = None if kante is None else _ton(farbe, f * kante)


class _Teil:
    """Ein Stueck, das als Ganzes vor oder hinter anderen liegt."""
    __slots__ = ("art", "k", "fl", "mitte", "innen")

    def __init__(self, art: str, k: int, fl: list, innen=None) -> None:
        self.art = art
        self.k = k
        self.fl = fl
        # `innen`: nur fuer das Innere - [(Richtung oder None, Flaechen)],
        # je nach Auge vor oder hinter der Saeule.
        self.innen = innen
        alle = [p for f in fl for p in f.p] or [(0.0, 0.0, 0.0)]
        self.mitte = (sum(p[0] for p in alle) / len(alle), sum(p[1] for p in alle) / len(alle),
                      sum(p[2] for p in alle) / len(alle))


def _abb(o, a1, a2, a3):
    """(a, b, c) in einem Rahmen -> 3D."""
    def p(a, b, c=0.0):
        return (o[0] + a * a1[0] + b * a2[0] + c * a3[0],
                o[1] + a * a1[1] + b * a2[1] + c * a3[1],
                o[2] + a * a1[2] + b * a2[2] + c * a3[2])
    return p


def _flaeche_2d(profil) -> float:
    return 0.5 * sum(profil[i][0] * profil[(i + 1) % len(profil)][1]
                     - profil[(i + 1) % len(profil)][0] * profil[i][1] for i in range(len(profil)))


def _prisma(profil, o, a1, a2, a3, t0, t1, farbe, farbe_hinten=None, vorn=None, hinten=None,
            seite=None, kante=None, ohne=()) -> list:
    """Ein Profil (2D in der Ebene a1/a2) entlang a3 von t0 bis t1. `vorn`/
    `hinten`: Aufkleber in 2D [(punkte, farbe, glut)]; `seite(i, p)` -> (farbe,
    aufkleber) fuer die Seitenflaeche der Kante i, wobei p(s, t) einen Punkt
    auf ihr gibt (s laengs 0..1, t quer t0..t1)."""
    abb = _abb(o, a1, a2, a3)
    n3 = a3
    raus = [_Fl([abb(a, b, t1) for (a, b) in profil], n3, farbe,
                [([abb(a, b, t1) for (a, b) in q], c, g) for (q, c, g) in (vorn or ())], kante),
            _Fl([abb(a, b, t0) for (a, b) in reversed(profil)], (-n3[0], -n3[1], -n3[2]),
                farbe_hinten or farbe,
                [([abb(a, b, t0) for (a, b) in q], c, g) for (q, c, g) in (hinten or ())], kante)]
    links = _flaeche_2d(profil) > 0.0                  # gegen den Uhrzeigersinn?
    m = len(profil)
    for i in range(m):
        if i in ohne:
            continue
        (a0, b0), (a1_, b1_) = profil[i], profil[(i + 1) % m]
        da, db = a1_ - a0, b1_ - b0
        na, nb = (db, -da) if links else (-db, da)
        ln = math.hypot(na, nb) or 1.0
        na, nb = na / ln, nb / ln
        n = (na * a1[0] + nb * a2[0], na * a1[1] + nb * a2[1], na * a1[2] + nb * a2[2])

        def p(s, t, a0=a0, b0=b0, da=da, db=db):
            return abb(a0 + da * s, b0 + db * s, t)
        q = [p(0.0, t0), p(1.0, t0), p(1.0, t1), p(0.0, t1)]
        if seite is not None:
            sf, sd = seite(i, p)
        else:
            sf, sd = STAHL_DUNKEL, None
        raus.append(_Fl(q, n, sf, sd))
    return raus


def _kappen(poly, a: float, b: float, c: float) -> list:
    """Sutherland-Hodgman: behalten, wo a*x + b*y + c <= 0."""
    raus = []
    n = len(poly)
    for i in range(n):
        p, q = poly[i], poly[(i + 1) % n]
        fp, fq = a * p[0] + b * p[1] + c, a * q[0] + b * q[1] + c
        if fp <= 0.0:
            raus.append(p)
        if (fp <= 0.0) != (fq <= 0.0):
            t = fp / (fp - fq)
            raus.append((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t))
    return raus


def _im_trapez(poly, w_u: float, w_o: float, lang: float, rand: float) -> list:
    """Ein Polygon (u, v) auf die Luke beschnitten: |u| <= w(v) - rand."""
    k = (w_o - w_u) / lang
    poly = _kappen(poly, 1.0, -k, -(w_u - rand))
    if len(poly) >= 3:
        poly = _kappen(poly, -1.0, -k, -(w_u - rand))
    return poly if len(poly) >= 3 else []


def _warnband(v0: float, v1: float, w_u: float, w_o: float, lang: float, rand: float) -> list:
    """Gelb-schwarz schraeg gestreift zwischen v0 und v1 (auf einer Luke)."""
    raus = []
    grund = _im_trapez([(-99.0, v0), (99.0, v0), (99.0, v1), (-99.0, v1)], w_u, w_o, lang, rand)
    if grund:
        raus.append((grund, WARN, False))
    h = v1 - v0
    for i in range(-14, 15):
        x = i * 4.4
        q = _im_trapez([(x, v0), (x + 2.2, v0), (x + 2.2 + h, v1), (x + h, v1)], w_u, w_o, lang, rand)
        if q:
            raus.append((q, WARN_DUNKEL, False))
    return raus


def _quader(u, t, r0, r1, h0, h1, z0, z1, farbe, oben=None, vorn=None) -> list:
    """Ein Quader im Rahmen (u nach aussen, t quer, z hoch): r0..r1 laengs u,
    h0..h1 quer, z0..z1 hoch."""
    z = (0.0, 0.0, 1.0)
    profil = [(r0, z0), (r1, z0), (r1, z1), (r0, z1)]
    fl = _prisma(profil, (0.0, 0.0, 0.0), u, z, t, h0, h1, farbe)

    def welt(q):
        # Aufkleber stehen im Rahmen des Quaders: (laengs u, quer, hoch).
        return (q[0] * u[0] + q[1] * t[0], q[0] * u[1] + q[1] * t[1], q[2])
    for f in fl:
        for (wo, deko) in (("oben", oben), ("vorn", vorn)):
            if deko is None:
                continue
            passt = f.n[2] > 0.9 if wo == "oben" else (f.n[0] * u[0] + f.n[1] * u[1]) > 0.9
            if passt:
                f.deko = [([welt(q) for q in qs], c if g else _ton(c, _faktor(f.n))) for (qs, c, g) in deko]
    return fl


def _richtung(grad: float) -> tuple:
    w = math.radians(grad)
    return (math.cos(w), math.sin(w), 0.0), (-math.sin(w), math.cos(w), 0.0)


# ---- Grundplatte ------------------------------------------------------------

def _basis() -> _Teil:
    m = _M
    R = m["R"] + 0.6
    profil = [(R * math.cos(math.radians(60 * k)), R * math.sin(math.radians(60 * k))) for k in range(6)]
    deko = []
    # Gitter: Sechseckringe und die Naehte zu den Ecken.
    for ap in (15.0, 19.5):
        r = ap / _COS30
        ecken = [(r * math.cos(math.radians(60 * k)), r * math.sin(math.radians(60 * k))) for k in range(6)]
        for k in range(6):
            deko.append(([ecken[k], ecken[(k + 1) % 6]], BODEN_FUGE, False))
    for k in range(6):
        c, _t = _richtung(60 * k)
        deko.append(([(c[0] * 6.0, c[1] * 6.0), (c[0] * (R - 1.2), c[1] * (R - 1.2))], BODEN_FUGE, False))
    # Vor jeder Luke eine Schwelle mit Warnstreifen, in den Ecken rote Lampen.
    for k in range(6):
        u, t = _richtung(30 + 60 * k)
        ap0, ap1 = m["a_i"] - 2.2, m["a_i"] - 0.4
        hb = ap0 * _TAN30 - 2.6

        def xy(a, b, u=u, t=t):
            return (u[0] * a + t[0] * b, u[1] * a + t[1] * b)
        deko.append(([xy(ap0, -hb), xy(ap0, hb), xy(ap1, hb), xy(ap1, -hb)], WARN, False))
        for i in range(-8, 9):
            b0 = i * 4.4
            q = [(b0, 0.0), (b0 + 2.2, 0.0), (b0 + 2.2 + 1.8, 1.8), (b0 + 1.8, 1.8)]
            q = _kappen(q, 1.0, 0.0, -hb)
            q = _kappen(q, -1.0, 0.0, -hb) if len(q) >= 3 else []
            if len(q) >= 3:
                deko.append(([xy(ap0 + v, b) for (b, v) in q], WARN_DUNKEL, False))
        c, _t = _richtung(60 * k)
        lr = m["R"] - 6.0
        deko.append(([(c[0] * lr - 0.6, c[1] * lr - 0.6), (c[0] * lr + 0.6, c[1] * lr - 0.6),
                      (c[0] * lr + 0.6, c[1] * lr + 0.6), (c[0] * lr - 0.6, c[1] * lr + 0.6)], LAMPE, True))

    def seite(i, p):
        niet = []
        for s in (0.2, 0.4, 0.6, 0.8):
            niet.append(([p(s, m["z0"] * 0.55)], STAHL_HELL, False))
        return STAHL_DUNKEL, niet
    fl = _prisma(profil, (0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0), 0.0, m["z0"],
                 BODEN, vorn=deko, seite=seite)
    return _Teil("basis", 0, fl)


# ---- Luken --------------------------------------------------------------------

_LUKE_DEKO: dict = {}


def _luke_deko(team: int) -> tuple:
    """Die Aufkleber einer Luke in ihrer Ebene (u quer, v vom Scharnier zur
    Spitze): (aussen, innen). Fuer alle sechs Luken und Winkel gleich."""
    d = _LUKE_DEKO.get(team)
    if d is not None:
        return d
    m = _M
    L, wu, wo = m["lang"], m["w_u"], m["w_o"]

    def w(v):
        return wu + (wo - wu) * v / L
    aussen = []
    # Unten angelaufen und verrusst, darueber Warnstreifen.
    aussen.append((_im_trapez([(-99, 0.0), (99, 0.0), (99, 1.8), (-99, 1.8)], wu, wo, L, 0.0),
                   AK._misch(STAHL, RUSS, 0.62), False))
    aussen.append((_im_trapez([(-99, 1.8), (99, 1.8), (99, 7.0), (-99, 7.0)], wu, wo, L, 0.0),
                   AK._misch(STAHL, ANLAUF, 0.45), False))
    aussen += _warnband(2.2, 6.2, wu, wo, L, 1.3)
    # Das Feld in der Farbe der Seite, mit dunkler Fuge.
    v0, v1 = 8.6, L - 5.0
    feld = [(-(w(v0) - 2.1), v0), (w(v0) - 2.1, v0), (w(v1) - 1.5, v1), (-(w(v1) - 1.5), v1)]
    aussen.append((feld, lack(team), False))
    fuge = AK._misch(lack(team), (10, 10, 12), 0.45)
    for i in range(4):
        aussen.append(([feld[i], feld[(i + 1) % 4]], fuge, False))
    # Ein heller Winkel, der zum Boden zeigt (das Zeichen des Absprungs), und
    # ein Balken darueber.
    vc = v0 + (v1 - v0) * 0.42
    aussen.append(([(-3.8, vc + 2.6), (0.0, vc - 1.6), (3.8, vc + 2.6), (3.8, vc + 4.3),
                    (0.0, vc + 0.3), (-3.8, vc + 4.3)], KNOCHEN, False))
    aussen.append(([(-2.4, vc + 6.4), (2.4, vc + 6.4), (2.0, vc + 7.8), (-2.0, vc + 7.8)], KNOCHEN, False))
    # Nieten an den Seiten, das Gehaeuse des Sprengbolzens oben.
    v = 9.0
    while v < L - 5.0:
        for sg in (-1.0, 1.0):
            aussen.append(([(sg * (w(v) - 1.05), v)], STAHL_HELL, False))
        v += 5.0
    aussen.append(([(-1.9, L - 3.6), (1.9, L - 3.6), (1.9, L - 1.0), (-1.9, L - 1.0)],
                   AK._misch(STAHL_DUNKEL, (0, 0, 0), 0.35), False))
    aussen.append(([(0.0, L - 2.3)], STAHL_HELL, False))

    innen = []
    # Die Rampe ist innen lackiert wie aussen; in der Mitte ein Laufsteg aus
    # Riffelblech mit Laufpfeilen, an den Seiten Handlaeufe.
    steg0, steg1 = 0.58 * wu, 0.62 * wo
    steg = [(-steg0, 0.6), (steg0, 0.6), (steg1, L - 5.0), (-steg1, L - 5.0)]
    innen.append((steg, RAMPE, False))
    v = 2.6
    while v < L - 6.0:
        sw = steg0 + (steg1 - steg0) * v / L
        innen.append(([(-sw + 0.6, v), (sw - 0.6, v)], RAMPE_RIEFE, False))
        v += 2.5
    for sg in (-1.0, 1.0):
        innen.append(([(sg * steg0, 0.6), (sg * steg1, L - 5.0)], AK._misch(lack(team), (0, 0, 0), 0.45), False))
        innen.append(([(sg * (wu - 0.9), 0.6), (sg * (wo - 0.7), L - 0.8)], STAHL_HELL, False))
    for vp in (11.0, 19.0, 27.0):
        innen.append(([(-2.4, vp), (0.0, vp + 2.2), (2.4, vp), (2.4, vp + 1.3), (0.0, vp + 3.5),
                       (-2.4, vp + 1.3)], PFEIL, False))
    innen += _warnband(L - 4.8, L - 0.7, wu, wo, L, 0.8)
    for sg in (-1.0, 1.0):
        u0 = sg * (wu - 2.6)
        innen.append(([(u0 - 0.7, 1.2), (u0 + 0.7, 1.2), (u0 + 0.7, 2.6), (u0 - 0.7, 2.6)], LAMPE, True))
    d = _LUKE_DEKO[team] = (aussen, innen)
    return d


def _luke(k: int, phi: float, team: int) -> _Teil:
    m = _M
    u, t = _richtung(30 + 60 * k)
    ph = math.radians(phi)
    V = (math.cos(ph) * u[0], math.cos(ph) * u[1], math.sin(ph))
    N = (math.sin(ph) * u[0], math.sin(ph) * u[1], -math.cos(ph))
    o = (m["a_i"] * u[0], m["a_i"] * u[1], m["z0"])
    L, wu, wo = m["lang"], m["w_u"], m["w_o"]
    profil = [(-wu, 0.0), (wu, 0.0), (wo, L), (-wo, L)]
    aussen, innen = _luke_deko(team)
    fl = _prisma(profil, o, t, V, N, 0.0, m["d"], STAHL, farbe_hinten=_ton(lack(team), 0.86), vorn=aussen,
                 hinten=innen, kante=0.62)
    return _Teil("luke", k, fl)


# ---- Flossen ------------------------------------------------------------------

def _flossen_profil() -> tuple:
    """(unten, oben): das Profil einer Flosse in (r, z), am Kopfring geteilt.
    Unten steht sie mit einem Fuss auf dem Boden und laeuft die Ecklinie
    hinauf, oben ragt sie als Klinge weit ueber den Kopf und schwingt nach
    aussen - wie die Flossen der Vorlage."""
    m = _M
    R, z0 = m["R"], m["z0"]
    ring = m["ring"]

    def r_ecke(z):
        # Die Ecklinie, an der sich zwei Luken treffen.
        return R + (m["Rt"] - R) * (z - z0) / (m["H"] - 1.2 - z0)
    frei = m["frei"]
    z_frei = z0 + (R - 0.8 - frei) / (R - m["Rt"]) * (m["H"] - 1.2 - z0)
    zr = m["ring_o"]
    fl_h = m["flosse"]
    unten = [(r_ecke(0.0) - 0.8, 0.0), (R + 8.0, 0.0), (R + 7.0, 5.0), (20.5, 39.0), (20.2, zr),
             (ring + 0.6, zr), (frei, m["ring_u"]), (frei, z_frei)]
    oben = [(20.2, zr), (22.6, 57.0), (22.0, fl_h), (17.4, fl_h - 3.0), (13.6, 56.0), (ring + 0.6, zr)]
    return unten, oben


def _flosse(k: int, team: int, teil: str) -> _Teil:
    m = _M
    c, t = _richtung(60 * k)
    z = (0.0, 0.0, 1.0)
    unten, oben = _flossen_profil()
    profil = unten if teil == "flosse" else oben
    dick = 2.4
    # Welche Kanten aussen liegen (gelb-schwarz), in diesem Profil.
    warn = (1, 2, 3) if teil == "flosse" else (0, 1)

    def seite(i, p):
        if i not in warn:
            # Die Innen- und Oberkanten lackiert wie die Seiten (von oben sieht
            # man sie als Leiste - dunkel wirkten die Flossen wie Balken).
            return _ton(lack(team), 0.9), None
        a, b = profil[i], profil[(i + 1) % len(profil)]
        lang = math.hypot(b[0] - a[0], b[1] - a[1])
        n = max(1, int(lang / 3.0))
        deko = []
        for j in range(0, n, 2):
            s0, s1 = j / float(n), (j + 1) / float(n)
            deko.append(([p(s0, -dick), p(s1, -dick), p(s1, dick), p(s0, dick)], WARN_DUNKEL, False))
        return WARN, deko
    deko = []
    if teil == "flosse":
        # Eine Fuge parallel zur Aussenkante, Nieten an der Ecklinie, der Fuss dunkel.
        deko.append(([(m["R"] + 3.8, 4.6), (18.2, 37.6)], AK._misch(lack(team), (0, 0, 0), 0.45), False))
        for zz in (9.0, 17.0, 25.0, 33.0):
            rr = m["R"] + (m["Rt"] - m["R"]) * (zz - m["z0"]) / (m["H"] - 1.2 - m["z0"])
            deko.append(([(max(m["frei"], rr) + 1.4, zz)], STAHL_HELL, False))
        deko.append(([(m["R"] - 0.4, 0.0), (m["R"] + 8.0, 0.0), (m["R"] + 7.6, 2.0), (m["R"] - 0.4, 2.0)],
                      AK._misch(STAHL, RUSS, 0.6), False))
    else:
        deko.append(([(16.0, m["ring_o"] + 1.5), (19.6, 60.0)], AK._misch(lack(team), (0, 0, 0), 0.45), False))
    fl = _prisma(profil, (0.0, 0.0, 0.0), c, z, t, -dick, dick, lack(team), vorn=deko, hinten=deko,
                 seite=seite, kante=0.62)
    return _Teil(teil, k, fl)


# ---- Kopf ---------------------------------------------------------------------

def _ring_punkte(r: float, z: float, n: int, dreh: float) -> list:
    return [(r * math.cos(math.radians(dreh + 360.0 * i / n)), r * math.sin(math.radians(dreh + 360.0 * i / n)), z)
            for i in range(n)]


def _stumpf(r0: float, r1: float, z0: float, z1: float, n: int, dreh: float, farbe, deckel=None,
            seite_deko=None) -> list:
    """Ein Kegelstumpf mit n Seiten (unten r0, oben r1) samt Deckel."""
    u, o = _ring_punkte(r0, z0, n, dreh), _ring_punkte(r1, z1, n, dreh)
    fl = []
    for i in range(n):
        j = (i + 1) % n
        wm = math.radians(dreh + 360.0 * (i + 0.5) / n)
        neig = math.atan2(r0 - r1, z1 - z0)
        nrm = (math.cos(wm) * math.cos(neig), math.sin(wm) * math.cos(neig), math.sin(neig))
        deko = seite_deko(u[i], u[j], o[j], o[i]) if seite_deko else None
        fl.append(_Fl([u[i], u[j], o[j], o[i]], nrm, farbe, deko))
    fl.append(_Fl(o, (0.0, 0.0, 1.0), farbe, deckel, kante=0.7))
    return fl


def _kopf(team: int) -> _Teil:
    m = _M
    fl = []
    # Der Ring mit den sechs Sprengbolzen (je einer ueber einer Luke).
    deckel = []
    for k in range(6):
        u, _t = _richtung(30 + 60 * k)
        r = m["ring"] * _COS30 - 1.9
        x, y = u[0] * r, u[1] * r
        deckel.append(([(x - 0.9, y - 0.9, m["ring_o"]), (x + 0.9, y - 0.9, m["ring_o"]),
                        (x + 0.9, y + 0.9, m["ring_o"]), (x - 0.9, y + 0.9, m["ring_o"])],
                       AK._misch(STAHL_DUNKEL, (0, 0, 0), 0.3), False))
        deckel.append(([(x - 0.4, y - 0.4, m["ring_o"])], STAHL_HELL, False))
    rp = _ring_punkte(m["ring"] - 1.6, m["ring_o"], 6, 0.0)
    for k in range(6):
        deckel.append(([rp[k], rp[(k + 1) % 6]], AK._misch(STAHL, (0, 0, 0), 0.3), False))
    fl += _stumpf(m["ring"], m["ring"], m["ring_u"], m["ring_o"], 6, 0.0, STAHL_DUNKEL, deckel)
    fl[-1] = _Fl(fl[-1].p, (0.0, 0.0, 1.0), STAHL, deckel, kante=0.62)
    # Die Haube mit Schlitzen.
    z1, z2, z3 = m["ring_o"], m["ring_o"] + 4.0, m["ring_o"] + 6.6

    def schlitz(a, b, c, d):
        mu = [(a[i] * 0.7 + d[i] * 0.3) for i in range(3)]
        mo = [(b[i] * 0.7 + c[i] * 0.3) for i in range(3)]
        q0 = tuple(mu[i] * 0.75 + mo[i] * 0.25 for i in range(3))
        q1 = tuple(mu[i] * 0.25 + mo[i] * 0.75 for i in range(3))
        return [([q0, q1], (34, 34, 36), False)]
    fl += _stumpf(8.4, 6.0, z1, z2, 6, 30.0, STAHL, None, schlitz)
    # Die Kuppel mit dem Leitlicht.
    licht = [(_ring_punkte(1.5, z3, 8, 22.5), leuchte(team), True)]
    fl += _stumpf(3.4, 2.3, z2, z3, 8, 22.5, STAHL_DUNKEL, licht)
    # Eine Antenne.
    fl += _quader((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), 4.0, 4.7, -3.9, -3.2, z2 - 0.5, z2 + 7.5, STAHL_HELL)
    return _Teil("kopf", 0, fl)


# ---- Innen ----------------------------------------------------------------------

def _innen(team: int) -> _Teil:
    m = _M
    z0 = m["z0"]
    teile = []

    def streifen(i, p):
        deko = [([p(0.42, 27.0), p(0.58, 27.0), p(0.58, 39.5), p(0.42, 39.5)], leuchte(team), True),
                ([p(0.0, 24.5), p(1.0, 24.5)], STAHL_DUNKEL, False),
                ([p(0.0, 41.0), p(1.0, 41.0)], STAHL_DUNKEL, False)]
        return SAEULE, deko
    r = m["saeule"]
    profil = [(r * math.cos(math.radians(60 * k)), r * math.sin(math.radians(60 * k))) for k in range(6)]
    saeule = _prisma(profil, (0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0),
                     z0, m["ring_u"], SAEULE, seite=lambda i, p: streifen(i, p))
    ap = r * _COS30
    for k in range(6):
        u, t = _richtung(30 + 60 * k)
        fl = []
        fl += _quader(u, t, ap - 0.2, ap + 1.6, -3.0, 3.0, z0 + 3.0, z0 + 19.0, SITZ,
                      vorn=[([(ap + 1.6, -1.8, z0 + 17.5), (ap + 1.6, 1.8, z0 + 17.5)], SITZ, False)])
        fl += _quader(u, t, ap + 1.6, 10.4, -3.0, 3.0, z0 + 7.0, z0 + 8.6, SITZ)
        for sg in (-1.0, 1.0):
            h0 = sg * 2.3 - 0.45
            prof = [(ap + 1.7, z0 + 19.6), (ap + 2.5, z0 + 19.6), (9.9, z0 + 12.6), (9.1, z0 + 12.6)]
            fl += _prisma(prof, (0.0, 0.0, 0.0), u, (0.0, 0.0, 1.0), t, h0, h0 + 0.9, BUEGEL,
                          seite=lambda i, p: (BUEGEL, None))
        fl += _quader(u, t, 9.1, 10.1, -2.75, 2.75, z0 + 12.0, z0 + 13.2, BUEGEL)
        teile.append((u, fl))
    return _Teil("innen", 0, saeule + [f for (_u, fl) in teile for f in fl], innen=[(None, saeule)] + teile)


# ══════════════════════════════════════════════════════════════════
# Zeichnen
# ══════════════════════════════════════════════════════════════════

_FEST: dict = {}


def _feste_teile(team: int) -> dict:
    d = _FEST.get(team)
    if d is None:
        d = _FEST[team] = dict(
            basis=_basis(),
            flossen=[_flosse(k, team, "flosse") for k in range(6)],
            spitzen=[_flosse(k, team, "spitze") for k in range(6)],
            kopf=_kopf(team), innen=_innen(team))
    return d


_LUKEN: dict = {}


def _luken(team: int, phi: float) -> list:
    s = (team, phi)
    d = _LUKEN.get(s)
    if d is None:
        if len(_LUKEN) > 400:
            _LUKEN.clear()
        d = _LUKEN[s] = [_luke(k, phi, team) for k in range(6)]
    return d


def _stufe_phi(phi: float) -> float:
    return round(float(phi) / 2.0) * 2.0


def _sicht(f, e, s) -> bool:
    p0, n = f.p[0], f.n
    return n[0] * (e[0] - p0[0] * s) + n[1] * (e[1] - p0[1] * s) + n[2] * (e[2] - p0[2] * s) > 1e-6


def _vorn(x: _Teil, y: _Teil, e, s: float, aussen: dict, phi: float):
    """Liegt x vor y (True), dahinter (False) oder ist es gleich (None)?
    Aus Ebenen, die die beiden trennen: wer mit dem Auge auf derselben Seite
    liegt, ist vorn.

    * Eine Luke liegt immer in einer Ebene, die das Innere (und Kopf und
      Spitzen, sobald sie steht oder faellt) von allem draussen trennt.
    * Um die Saeule steht die Ebene c*p = frei (c die Richtung einer Ecke):
      innen Sitze und Saeule, draussen die Flosse dieser Ecke; ebenso um den
      Kopfring fuer die Spitzen.
    * Waagerecht: der Kopf liegt ueber allem darunter."""
    ax, ay = x.art, y.art
    if ax == "basis":
        return False
    if ay == "basis":
        return True
    m = _M

    def ecke(k):
        c, _t = _richtung(60 * k)
        return c[0] * e[0] + c[1] * e[1]
    if ax == "luke":
        if ay == "innen":
            return aussen[x.k]
        if ay == "luke":
            return None if aussen[x.k] == aussen[y.k] else aussen[x.k]
        if ay == "flosse":
            if y.k in (x.k, (x.k + 1) % 6):
                if phi >= 90.0:
                    # Geschlossen steht die Flosse ausserhalb der Ebene der Luke.
                    return not aussen[x.k]
                return False             # offen ragt die Flosse ueber die Luke
            return aussen[x.k]
        if ay in ("kopf", "spitze"):
            return aussen[x.k] if phi <= 92.0 else False
        return None
    if ax == "flosse":
        if ay == "innen":
            return ecke(x.k) > m["frei"] * s
        if ay == "flosse":
            return ecke(x.k) > ecke(y.k)
        if ay == "kopf":
            return ecke(x.k) > (m["ring"] + 0.05) * s
        if ay == "spitze":
            return False
        return None
    if ax == "spitze":
        if ay in ("innen", "flosse"):
            return True
        if ay == "spitze":
            return ecke(x.k) > ecke(y.k)
        if ay == "kopf":
            return ecke(x.k) > (m["ring"] + 0.3) * s
        return None
    if ax == "kopf":
        if ay == "innen":
            return True
        return None
    return None


def _reihenfolge(a: _Teil, b: _Teil, e, s: float, aussen: dict, phi: float) -> int:
    """-1: a zuerst zeichnen, 1: b zuerst, 0: egal."""
    v = _vorn(a, b, e, s, aussen, phi)
    if v is None:
        w = _vorn(b, a, e, s, aussen, phi)
        if w is None:
            return 0
        v = not w
    return 1 if v else -1


def _projektor(s: float, dx: float, dy: float, auge: float):
    def p(q):
        k = auge / (auge - q[2] * s)
        return (dx * (k - 1.0) + q[0] * s * k, dy * (k - 1.0) + q[1] * s * k)
    return p


_KREUZ = None


def _kreuz():
    global _KREUZ
    if _KREUZ is None:
        _KREUZ = pygame.mask.Mask((3, 3))
        for (x, y) in ((1, 0), (0, 1), (1, 1), (2, 1), (1, 2)):
            _KREUZ.set_at((x, y), 1)
    return _KREUZ


def _rendern(teile: list, s: float, dx: float, dy: float, auge: float, phi: float) -> tuple:
    """Die Teile mit dem Auge bei (-dx, -dy, auge) ueber ihrem Fusspunkt
    zeichnen. Gibt (Bild, Fusspunkt im Bild)."""
    e = (-dx, -dy, auge)
    proj = _projektor(s, dx, dy, auge)
    luke_aussen = {}
    stuecke = []
    for teil in teile:
        if teil.art == "luke":
            # fl[0] ist die Aussenseite (siehe _prisma).
            luke_aussen[teil.k] = _sicht(teil.fl[0], e, s)
        if teil.innen is not None:
            reihe = []
            vorne = []
            hinten = []
            for (u, fl) in teil.innen:
                if u is None:
                    reihe_saeule = fl
                    continue
                ap = _M["saeule"] * _COS30 * s
                (vorne if u[0] * e[0] + u[1] * e[1] > ap else hinten).append(fl)
            for fl in hinten:
                reihe += fl
            reihe += reihe_saeule
            for fl in vorne:
                reihe += fl
            flaechen = reihe
        else:
            flaechen = teil.fl
        sicht = []
        x0 = y0 = 1e9
        x1 = y1 = -1e9
        for f in flaechen:
            if not _sicht(f, e, s):
                continue
            pts = [proj(q) for q in f.p]
            deko = [([proj(q) for q in dq], c) for (dq, c) in f.deko]
            sicht.append((f, pts, deko))
            for (x, y) in pts:
                if x < x0:
                    x0 = x
                if x > x1:
                    x1 = x
                if y < y0:
                    y0 = y
                if y > y1:
                    y1 = y
        if not sicht:
            continue
        mx, my, mz = teil.mitte
        weg = (e[0] - mx * s) ** 2 + (e[1] - my * s) ** 2 + (e[2] - mz * s) ** 2
        stuecke.append((teil, sicht, (x0, y0, x1, y1), weg))
    # Wer vor wem: nur wo sich die Teile im Bild ueberdecken.
    n = len(stuecke)
    nach = [[] for _ in range(n)]
    rein = [0] * n
    for i in range(n):
        bi = stuecke[i][2]
        for j in range(i + 1, n):
            bj = stuecke[j][2]
            if bi[2] < bj[0] + 0.6 or bj[2] < bi[0] + 0.6 or bi[3] < bj[1] + 0.6 or bj[3] < bi[1] + 0.6:
                continue
            o = _reihenfolge(stuecke[i][0], stuecke[j][0], e, s, luke_aussen, phi)
            if o < 0:
                nach[i].append(j)
                rein[j] += 1
            elif o > 0:
                nach[j].append(i)
                rein[i] += 1
    # Kahn, bei Gleichstand das Fernere zuerst; bei einem Kreis (zwei Regeln,
    # deren Teile sich nicht wirklich ueberdecken) das Fernste.
    offen = [(-stuecke[i][3], i) for i in range(n) if rein[i] == 0]
    heapq.heapify(offen)
    fertig = [False] * n
    folge = []
    while len(folge) < n:
        if not offen:
            rest = [i for i in range(n) if not fertig[i]]
            i = max(rest, key=lambda q: stuecke[q][3])
            rein[i] = 0
            heapq.heappush(offen, (-stuecke[i][3], i))
        _w, i = heapq.heappop(offen)
        if fertig[i]:
            continue
        fertig[i] = True
        folge.append(i)
        for j in nach[i]:
            rein[j] -= 1
            if rein[j] == 0 and not fertig[j]:
                heapq.heappush(offen, (-stuecke[j][3], j))
    if not stuecke:
        return pygame.Surface((1, 1), pygame.SRCALPHA), (0, 0)
    x0 = min(b[2][0] for b in stuecke)
    y0 = min(b[2][1] for b in stuecke)
    x1 = max(b[2][2] for b in stuecke)
    y1 = max(b[2][3] for b in stuecke)
    ox, oy = int(math.floor(-x0)) + 2, int(math.floor(-y0)) + 2
    w, h = int(math.ceil(x1 - x0)) + 5, int(math.ceil(y1 - y0)) + 5
    bild = pygame.Surface((w, h), pygame.SRCALPHA)
    polygon, linie = pygame.draw.polygon, pygame.draw.line
    for i in folge:
        for (f, pts, deko) in stuecke[i][1]:
            q = [(x + ox, y + oy) for (x, y) in pts]
            polygon(bild, f.ton, q)
            for (dq, c) in deko:
                if len(dq) >= 3:
                    polygon(bild, c, [(x + ox, y + oy) for (x, y) in dq])
                elif len(dq) == 2:
                    linie(bild, c, (dq[0][0] + ox, dq[0][1] + oy), (dq[1][0] + ox, dq[1][1] + oy), 1)
                elif dq:
                    xx, yy = int(dq[0][0] + ox), int(dq[0][1] + oy)
                    if 0 <= xx < w and 0 <= yy < h:
                        bild.set_at((xx, yy), c)
            if f.kante is not None:
                polygon(bild, f.kante, q, 1)
    # Die dunkle Umrisslinie des Spiels rundherum.
    maske = pygame.mask.from_surface(bild, 8)
    rand = maske.convolve(_kreuz()).to_surface(setcolor=KANTE + (255,), unsetcolor=(0, 0, 0, 0))
    fertig_bild = pygame.Surface((w, h), pygame.SRCALPHA)
    fertig_bild.blit(rand, (-1, -1))
    fertig_bild.blit(bild, (0, 0))
    return fertig_bild, (ox, oy)


def _teile_fuer(team: int, phi: float, schicht: str) -> list:
    """Die Teile einer Schicht: "boden" (liegende Luken, Grundplatte), "oben"
    (Flossen, Inneres, Kopf) oder "alles"."""
    fest = _feste_teile(team)
    luken = _luken(team, phi)
    zu = phi >= _M["phi_zu"] - 0.5
    if schicht == "boden":
        return [fest["basis"]] + luken
    oben = fest["flossen"] + fest["spitzen"] + [fest["kopf"]]
    if not zu:
        oben.append(fest["innen"])
    if schicht == "oben":
        return oben
    return [fest["basis"]] + luken + oben


def bild(team: int, phi: float, schicht: str = "alles", dx: float = 0.0, dy: float = 0.0,
         s: float = 1.0, auge: float | None = None) -> tuple:
    """Die Kapsel (Massstab `s`), gesehen von einem Auge `auge` ueber dem
    Punkt, der (dx, dy) Pixel von ihrem Fusspunkt weg liegt (die Bildmitte).
    Gibt (Bild, Fusspunkt im Bild). Gemerkt in Stufen (dx, dy je 4 px,
    Winkel je 2 Grad, Massstab je 1/16)."""
    if auge is None:
        auge = K.PERSPEKTIVE["brennweite"]
    phi = _stufe_phi(phi)
    sq = round(float(s) * 16.0) / 16.0
    dq = (int(round(dx / 4.0)) * 4, int(round(dy / 4.0)) * 4)
    schluessel = (team, phi, schicht, dq, sq, int(auge))
    b = _BILDER.get(schluessel)
    if b is None:
        if len(_BILDER) > MERKEN_HOECHSTENS:
            _BILDER.clear()
        b = _BILDER[schluessel] = _rendern(_teile_fuer(team, phi, schicht), sq, float(dq[0]), float(dq[1]),
                                           float(auge), phi)
    return b


# Mehrere Kapseln zugleich (seit 0.34.223, gewuenscht "Hellpods-Lag reparieren"):
# ein neues Bild kostet 1,5 bis 2 ms, und im Fall oder beim Laufen braucht jede
# Kapsel fast in jedem Bild eines. Darum erneuern sie sich reihum, zusammen
# hoechstens zwei je Bild; bis sie dran ist, zeigt eine Kapsel ihr letztes Bild.
# Der Blickwinkel haengt dabei ein paar Bilder nach, das sieht man nicht.
_STAND: dict = {}             # (wer, Schicht) -> [Bild, Runde des Baus, zuletzt gezeigt]
_RUNDE = {"nr": 0, "gesehen": set(), "zahl": 0, "gebaut": 0}
JE_BILD = 2                   # so viele neue Bilder je Bild, alle Kapseln zusammen


def bild_reihum(wer, team: int, phi: float, schicht: str, dx: float, dy: float, s: float,
                auge: float | None) -> tuple:
    """Wie `bild`, aber fuer die Kapsel `wer` nicht oefter neu als noetig."""
    if wer is None:
        return bild(team, phi, schicht, dx, dy, s, auge)
    r = _RUNDE
    ich = (wer, schicht)
    if ich in r["gesehen"]:
        # Sie war in dieser Runde schon dran: ein neues Bild beginnt.
        r["nr"] += 1
        r["zahl"] = len(r["gesehen"])
        r["gesehen"], r["gebaut"] = set(), 0
        if len(_STAND) > 64:
            for alt in [k for k, v in _STAND.items() if r["nr"] - v[2] > 600]:
                del _STAND[alt]
    r["gesehen"].add(ich)
    stand = _STAND.get(ich)
    if stand is not None:
        stand[2] = r["nr"]
        # Aufgerundet: abgerundet waeren bei drei Kapseln immer dieselben zwei
        # dran, und die dritte behielte ihr Bild von ganz oben.
        if r["gebaut"] >= JE_BILD or r["nr"] - stand[1] < -(-r["zahl"] // JE_BILD):
            return stand[0]
    b = bild(team, phi, schicht, dx, dy, s, auge)
    if stand is None:
        _STAND[ich] = [b, r["nr"], r["nr"]]
    elif b is not stand[0]:
        stand[0], stand[1] = b, r["nr"]
        r["gebaut"] += 1
    return b


_SCHATTEN: dict = {}


def schatten(team: int, phi: float, s: float = 1.0, deck: int = 74) -> tuple:
    """Der Schatten auf dem Boden (nach rechts unten, wie bei allen Bildern):
    alles, was steht, flach gedrueckt. (Bild, Fusspunkt im Bild)."""
    phi = _stufe_phi(phi)
    sq = round(float(s) * 16.0) / 16.0
    schluessel = (phi, sq, deck)
    b = _SCHATTEN.get(schluessel)
    if b is not None:
        return b
    if len(_SCHATTEN) > 200:
        _SCHATTEN.clear()
    fest = _feste_teile(team)
    teile = fest["flossen"] + fest["spitzen"] + [fest["kopf"], fest["innen"]]
    if phi > _M["phi_offen"] + 4.0:
        teile += _luken(team, phi)
    sx, sy = SCHATTEN_JE_Z
    polys = []
    for t in teile:
        for f in t.fl:
            polys.append([((q[0] + q[2] * sx) * sq, (q[1] + q[2] * sy) * sq) for q in f.p])
    x0 = min(p[0] for q in polys for p in q)
    y0 = min(p[1] for q in polys for p in q)
    x1 = max(p[0] for q in polys for p in q)
    y1 = max(p[1] for q in polys for p in q)
    ox, oy = int(-x0) + 2, int(-y0) + 2
    flaeche = pygame.Surface((int(x1 - x0) + 5, int(y1 - y0) + 5), pygame.SRCALPHA)
    for q in polys:
        pygame.draw.polygon(flaeche, (0, 0, 0, 255), [(x + ox, y + oy) for (x, y) in q])
    b = _SCHATTEN[schluessel] = (pygame.mask.from_surface(flaeche, 8).to_surface(
        setcolor=(8, 6, 4, deck), unsetcolor=(0, 0, 0, 0)), (ox, oy))
    return b


def kuppel_punkt(dx: float, dy: float, s: float = 1.0, auge: float | None = None) -> tuple:
    """Wo das Leitlicht im Bild liegt, vom Fusspunkt aus."""
    if auge is None:
        auge = K.PERSPEKTIVE["brennweite"]
    return _projektor(s, dx, dy, auge)((0.0, 0.0, _M["ring_o"] + 6.6))


def zeichnen(ziel, x: float, y: float, team: int, t: float, schicht: str, zeit: float,
             deck: int = 255, s: float = 1.0, auge: float | None = None, wer=None) -> None:
    """Die stehende Kapsel `t` Sekunden nach dem Einschlag, ihr Fusspunkt bei
    (x, y) auf `ziel` (die Flaeche, auf die die Welt gezeichnet wird; ihre
    Mitte ist die Bildmitte, ueber der das Auge steht). `schicht`: "boden"
    (vor den Figuren: Schatten, und sobald die Luken liegen, Luken und Boden)
    oder "oben" (nach Figuren und Mauern: alles, was steht)."""
    phi = phi_bei(t)
    offen = offen_bei(t)
    cx, cy = ziel.get_width() / 2.0, ziel.get_height() / 2.0
    dx, dy = x - cx, y - cy
    if schicht == "boden":
        sch, (sx, sy) = schatten(team, phi, s, int(74 * deck / 255))
        ziel.blit(sch, (int(round(x - sx)), int(round(y - sy))))
        if not offen:
            return
        welche = "boden"
    else:
        welche = "oben" if offen else "alles"
    b, (ox, oy) = bild_reihum(wer, team, phi, welche, dx, dy, s, auge)
    if deck < 255:
        b.set_alpha(deck)
    ziel.blit(b, (int(round(x - ox)), int(round(y - oy))))
    if deck < 255:
        b.set_alpha(None)
    if schicht != "boden" and int(zeit * 3.0) % 2 == 0:
        kx, ky = kuppel_punkt(dx, dy, s, auge)
        g = AK._schein(int(6 * s), AK.teamfarbe(team), int(170 * deck / 255))
        ziel.blit(g, (int(x + kx - g.get_width() / 2), int(y + ky - g.get_height() / 2)),
                  special_flags=pygame.BLEND_RGB_ADD)


# ══════════════════════════════════════════════════════════════════
# Der Fall
# ══════════════════════════════════════════════════════════════════

def massstab_im_fall(anteil: float) -> float:
    a = max(0.0, min(1.0, float(anteil)))
    return 1.0 + TK["perspektive"] * a ** 1.15


# Der Glutsaum, vorgebaut (seit 0.34.223): je Groesse und Hitze `_GLUT_PHASEN`
# Bilder, die der Reihe nach flackern. Vorher wuerfelte ihn jede Kapsel in jedem
# Bild Punkt fuer Punkt neu (1 bis 3 ms).
_GLUT_BILDER: dict = {}
_GLUT_PHASEN = 12
_GLUT_MASS = (1.0, 1.6, 2.3)
_GLUT_HITZE = (0.45, 0.7, 0.95)


def _glut_bild(mass: float, hitze: float, phase: int):
    schluessel = (mass, hitze, phase)
    s = _GLUT_BILDER.get(schluessel)
    if s is None:
        s = _GLUT_BILDER[schluessel] = _glut_malen((_M["R"] + 0.6) * mass, hitze, phase / 30.0)
    return s


def vorbauen() -> None:
    """Alle Glutbilder und die festen Teile beider Farben, im Faden beim Start
    des Spiels (core.App)."""
    for team in (0, 1):
        _feste_teile(team)
        _luken(team, _stufe_phi(_M["phi_zu"]))
    for mass in _GLUT_MASS:
        for hitze in _GLUT_HITZE:
            for phase in range(_GLUT_PHASEN):
                _glut_bild(mass, hitze, phase)


def _glutrand(ziel, px: float, py: float, r: float, hitze: float, zeit: float) -> None:
    """Den Glutsaum mit Radius `r` um (px, py): das naechste vorgebaute Bild,
    auf die Groesse gezogen."""
    grund = _M["R"] + 0.6
    mass = min(_GLUT_MASS, key=lambda m: abs(m * grund - r))
    heiss = min(_GLUT_HITZE, key=lambda h: abs(h - hitze))
    s = _glut_bild(mass, heiss, int(zeit * 30) % _GLUT_PHASEN)
    n = int(round(s.get_width() * r / (mass * grund)))
    if n != s.get_width():
        s = pygame.transform.scale(s, (n, n))
    ziel.blit(s, (int(px - n / 2.0), int(py - n / 2.0)), special_flags=pygame.BLEND_RGB_ADD)


def _glut_malen(r: float, hitze: float, zeit: float):
    """Die Glut, die unter der Grundplatte hervorschlaegt: ein unruhiger Saum
    rund um das Sechseck, innen weiss, aussen rot."""
    n = int(r * 3.4) + 6
    s = pygame.Surface((n, n))
    m = n / 2.0
    rnd = random.Random(int(zeit * 30))
    teile = int(r * 6.0)
    for i in range(teile):
        w = math.tau * i / teile + rnd.uniform(-0.03, 0.03)
        grad = math.degrees(w)
        grenze = r * _COS30 / math.cos(math.radians(((grad - 30.0) % 60.0) - 30.0))
        welle = math.sin(w * 6.0 + zeit * 17.0) * 0.5 + math.sin(w * 13.0 - zeit * 29.0) * 0.5
        weit = grenze + (1.5 + r * 0.2 * (0.6 + 0.4 * welle)) * (0.6 + 0.6 * hitze) * rnd.uniform(0.4, 1.0)
        for j, tt in enumerate((0.0, 0.45, 0.8)):
            rr = grenze + (weit - grenze) * tt
            farbe = AK.GLUT[min(4, j + (1 if rnd.random() < 0.4 else 0))]
            k = hitze * (1.0 - 0.25 * j)
            s.fill(tuple(int(c * k) for c in farbe), (int(m + math.cos(w) * rr), int(m + math.sin(w) * rr), 2, 2))
    return s


def fall(ziel, boden, anteil: float, team: int, zeit: float, alter: float = 0.0, eigen: bool = False,
         auge: float | None = None, wer=None) -> None:
    """Die fallende Truppenkapsel ueber `boden` (Bildpunkt ihrer Stelle am
    Boden), `anteil` 1 = ganz oben, 0 = am Boden. Sie faellt mit der
    Grundplatte voran: darunter Glut, hinter ihr Rauch; am Boden Schatten,
    Lichtschein, die Zielmarke und gestrichelt, wo die Rampen liegen werden."""
    from . import effekte as fx
    a = max(0.0, min(1.0, float(anteil)))
    bx, by = float(boden[0]), float(boden[1])
    nah = 1.0 - a
    hub = TK["bild_hoch"]
    R = _M["R"]
    sr = int(R * (0.9 + 1.0 * a))
    sch = AK._schatten(sr, 40 + 130 * nah ** 1.5)
    ziel.blit(sch, (int(bx - sch.get_width() / 2 + 3), int(by - sch.get_height() / 2 + 4)))
    if nah > 0.25:
        g = AK._schein(int(R * (1.4 + 1.6 * nah)), AK.GLUT[2], int(160 * (nah - 0.25) / 0.75))
        ziel.blit(g, (int(bx - g.get_width() / 2), int(by - g.get_height() / 2)), special_flags=pygame.BLEND_RGB_ADD)
    bahnen(ziel, (bx, by), a, zeit)
    AK.marke(ziel, (bx, by), a, team, zeit, eigen, TK["treffer_weite"])
    # Rauch dahinter: die Stellen der letzten Augenblicke, hoeher im Bild.
    for i in range(1, 9):
        an = min(1.0, a + i * 0.045)
        alt = i * 0.05
        if an >= 1.0 and i > 1:
            break
        px, py = bx, by - hub * an
        rad = int(R * massstab_im_fall(an) * (0.5 + 0.12 * i))
        deck = int(200 * (1.0 - i / 9.0) ** 1.3)
        rauch = fx.ballen(max(2, rad), "grau", (i + int(zeit * 10)) % 4)
        rauch.set_alpha(deck)
        ziel.blit(rauch, (int(px - rauch.get_width() / 2), int(py - rauch.get_height() / 2)))
        rauch.set_alpha(None)
        if alt < 0.16:
            fl = fx.flamme(max(2, int(rad * 0.6)), int(px + py) % 4)
            ziel.blit(fl, (int(px - fl.get_width() / 2), int(py - fl.get_height() / 2)),
                      special_flags=pygame.BLEND_RGB_ADD)
    s = massstab_im_fall(a)
    px, py = bx, by - hub * a
    flacker = 0.75 + 0.25 * math.sin(zeit * 53.0) * math.sin(zeit * 31.0)
    hitze = (0.55 + 0.45 * nah) * flacker
    for (rf, farbe, dk) in ((1.5, AK.GLUT[3], 110), (1.2, AK.GLUT[2], 150), (0.95, AK.GLUT[1], 180)):
        g = AK._schein(int(R * s * rf), farbe, int(dk * hitze))
        ziel.blit(g, (int(px - g.get_width() / 2), int(py - g.get_height() / 2)), special_flags=pygame.BLEND_RGB_ADD)
    _glutrand(ziel, px, py, (R + 0.6) * s, hitze, zeit)
    cx, cy = ziel.get_width() / 2.0, ziel.get_height() / 2.0
    b, (ox, oy) = bild_reihum(wer, team, _M["phi_zu"], "alles", px - cx, py - cy, s, auge)
    ziel.blit(b, (int(round(px - ox)), int(round(py - oy))))
    rand = AK._schein(int(R * s * 0.95), AK.GLUT[1], int(80 * hitze * nah))
    ziel.blit(rand, (int(px - rand.get_width() / 2), int(py - rand.get_height() / 2)), special_flags=pygame.BLEND_RGB_ADD)
    if int(zeit * (4.0 + 10.0 * nah)) % 2 == 0:
        kx, ky = kuppel_punkt(px - cx, py - cy, s, auge)
        lp = AK._schein(max(3, int(7 * s)), AK.teamfarbe(team), 170)
        ziel.blit(lp, (int(px + kx - lp.get_width() / 2), int(py + ky - lp.get_height() / 2)),
                  special_flags=pygame.BLEND_RGB_ADD)


def bahnen(ziel, boden, anteil: float, zeit: float) -> None:
    """Wo die Rampen gleich liegen werden: sechs gestrichelte Umrisse am
    Boden, in der zweiten Haelfte des Falls immer deutlicher - wer dort
    steht, sieht es kommen."""
    a = max(0.0, min(1.0, float(anteil)))
    if a > 0.65:
        return
    m = _M
    deck = int(50 + 150 * (0.65 - a) / 0.65)
    lauf = (zeit * 30.0) % 6.0
    weit = int(m["a_i"] + m["lang"]) + 6
    n = weit * 2
    s = pygame.Surface((n, n), pygame.SRCALPHA)
    c = n / 2.0
    for k in range(6):
        u, t = _richtung(30 + 60 * k)
        for sg in (-1.0, 1.0):
            r = lauf
            while r < m["lang"]:
                r1 = min(r + 3.0, m["lang"])
                w0 = m["w_u"] + (m["w_o"] - m["w_u"]) * r / m["lang"]
                w1 = m["w_u"] + (m["w_o"] - m["w_u"]) * r1 / m["lang"]
                p0 = (c + u[0] * (m["a_i"] + r) + t[0] * w0 * sg, c + u[1] * (m["a_i"] + r) + t[1] * w0 * sg)
                p1 = (c + u[0] * (m["a_i"] + r1) + t[0] * w1 * sg, c + u[1] * (m["a_i"] + r1) + t[1] * w1 * sg)
                pygame.draw.line(s, WARN + (deck,), p0, p1, 1)
                r += 6.0
        ende = m["a_i"] + m["lang"]
        pygame.draw.line(s, WARN + (deck,), (c + u[0] * ende - t[0] * m["w_o"], c + u[1] * ende - t[1] * m["w_o"]),
                         (c + u[0] * ende + t[0] * m["w_o"], c + u[1] * ende + t[1] * m["w_o"]), 1)
    ziel.blit(s, (int(boden[0] - c), int(boden[1] - c)))
