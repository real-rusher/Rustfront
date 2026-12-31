"""
DUSTFRONT - Die fallende Atombombe (seit 0.34.234)
==================================================

Gewuenscht: "das flugzeug soll man nicht sehen, es soll nur eine NEUE
HOCHWERTIGE bombe im stil des games, 3d, mit dem design der ersten echten
atombomben schnell runter fallen wobei man kurz vor dem abwurf anfaengt den
flug zu hoeren. der abwurf soll erst kurz vor ende des countdowns passieren".
(0.34.231 hatte einen sichtbaren Bomber und eine Bombe, die 5 s am Schirm
herunterkam.)

**Ablauf.** `hoeren` s vor dem Abwurf kommt das Flugzeug - nur als Ton
(schlaege._klaenge). `fall` s vor der Explosion faellt die Bombe, ohne
Schirm, immer schneller, und schlaegt genau mit dem Ende der Rueckzaehlung auf.

**Wo sie ist, folgt nur aus dem Alter des Atomschlags** (`bombe`): Gastgeber
und Gast sehen dasselbe, im Netz kommt nichts dazu.

**Wie sie aussieht.** Wie "Fat Man" von 1945: ein dicker, eifoermiger Rumpf in
Senfgelb, die Naehte mit dunklem Dichtlack zugestrichen, Zuender an der Nase,
Antennen an den Seiten, hinten der grosse Kasten aus Blechen. Sie ist ein
Koerper im Raum: Punkte auf ihrer Huelle (Ort, Richtung, Werkstoff) werden
gedreht, von schraeg oben angesehen und aus ihrer Richtung zum Licht
schattiert. Fuer den Fall entstehen so `bilder` Bilder, jedes mit der Lage und
der Groesse, die sie dann hat: sie kippt mit der Nase nach unten, dreht sich um
ihre Achse und wird kleiner, weil sie sich vom Auge entfernt.

**Die Bilder liegen fertig bei** (seit 0.34.251, assets/gebaut). Sie
auszurechnen kostet fast eine Sekunde, und die fehlte beim ersten Atomschlag
in den ersten Sekunden der Rueckzaehlung. Der Name der Datei enthaelt ein
Kennzeichen der Zahlen, aus denen die Bilder entstanden sind: wer
K.ATOMBOMBE aendert, dessen Bilder gibt es nicht als Datei, und sie werden
wie frueher stueckweise waehrend der Rueckzaehlung gebaut (`vorbauen`). Neu
schreiben: `python tools/atombombe_bilder.py` - auch wenn sich hier aendert,
wie sie aussieht (das prueft tests/test_spiel.py).

Gezeichnet wird wie alles in der Luft: Hoehe nach oben ins Bild, der Schatten
am Boden nach unten rechts versetzt (das Licht kommt von oben links).

Zahlen in K.ATOMBOMBE.
"""

from __future__ import annotations

import math
import zlib

import pygame

from . import config as K
from . import gl_flaeche
from .pfade import spielordner

_LICHT = (-0.55, -0.45, 0.70)            # woher das Licht kommt: rechts, unten, zum Auge hin
_BAYER = ((0, 8, 2, 10), (12, 4, 14, 6), (3, 11, 1, 9), (15, 7, 13, 5))


# ══════════════════════════════════════════════════════════════════
# Wo sie ist
# ══════════════════════════════════════════════════════════════════

def abwurf() -> float:
    """Wann (Alter des Atomschlags) sie faellt."""
    return K.ATOMSCHLAG["vorlauf"] - K.ATOMBOMBE["fall"]


def _hoehe(anteil: float) -> float:
    """Wie hoch sie beim Anteil des Falls ist (0 Abwurf, 1 Aufschlag). Sie ist
    schon schnell, wenn sie ins Bild kommt, und wird immer schneller; die
    Beschleunigung ergibt sich daraus, dass sie genau beim Zuenden unten ist."""
    B = K.ATOMBOMBE
    weg = B["anfangs"] * B["fall"]
    return max(0.0, B["hoehe"] - weg * anteil - (B["hoehe"] - weg) * anteil * anteil)


def bombe(a, alter: float):
    """(x, y, Hoehe, Anteil des Falls 0..1) - oder None, wenn sie nicht faellt."""
    B = K.ATOMBOMBE
    tau = alter - abwurf()
    if tau < 0.0 or alter >= K.ATOMSCHLAG["vorlauf"]:
        return None
    anteil = tau / B["fall"]
    # Der Rest vom Schwung des Flugzeugs; immer von links, wie das Licht.
    x = a.pos.x - B["schwung"] * (1.0 - anteil)
    return x, a.pos.y, _hoehe(anteil), anteil


def _groesse(z: float) -> float:
    """Wie gross sie in der Hoehe z ist: oben naeher am Auge, also groesser."""
    B = K.ATOMBOMBE
    return 1.0 + (B["nah"] - 1.0) * min(1.0, z / B["hoehe"])


# ══════════════════════════════════════════════════════════════════
# Woraus sie besteht
# ══════════════════════════════════════════════════════════════════

# Jeder Werkstoff vom Schatten ins Licht.
_REIHEN = (
    # 0 Senfgelb, der Anstrich
    ((34, 28, 16), (55, 45, 20), (80, 66, 25), (108, 90, 31), (137, 114, 38), (166, 138, 47), (193, 162, 59),
     (216, 186, 80), (235, 210, 116), (250, 235, 170)),
    # 1 Dichtlack auf den Naehten
    ((16, 9, 8), (28, 14, 12), (42, 20, 16), (58, 27, 21), (76, 36, 27), (96, 48, 35), (118, 62, 45),
     (142, 80, 58), (168, 104, 78), (198, 138, 108)),
    # 2 blanker Stahl
    ((15, 17, 19), (28, 31, 34), (43, 47, 51), (61, 66, 70), (82, 88, 91), (106, 112, 114), (134, 140, 140),
     (164, 169, 166), (196, 199, 193), (232, 233, 226)),
    # 3 schwarze Schablonenschrift
    ((12, 10, 9), (17, 14, 12), (23, 19, 15), (30, 25, 19), (37, 31, 23), (45, 38, 28), (54, 46, 34),
     (65, 56, 42), (80, 70, 54), (104, 94, 74)),
    # 4 Rot, die Nasenkappe
    ((34, 10, 8), (56, 15, 11), (82, 21, 14), (110, 28, 18), (138, 37, 23), (164, 50, 31), (188, 68, 43),
     (208, 92, 62), (226, 124, 92), (242, 166, 134)),
)
_KANTE = (17, 11, 8)
_LEER = (255, 0, 255)                    # im Bogen auf der Platte: hier ist nichts

# Masse, in Rumpfradien: die Achse laeuft vom Heck (-) zur Nase (+).
_NASE, _HECK = 1.32, -1.52               # Enden des Rumpfs
_KASTEN = (-2.42, -1.40)                 # das Leitwerk: hinten, vorn
_HALB = 0.88                             # halbe Kantenlaenge des Kastens
_INNEN = 0.44                            # so weit aussen stehen die Bleche darin


def _dicke(u: float) -> float:
    """Halbe Dicke des Rumpfs an der Stelle u der Achse: vorn ein stumpfes Ei,
    nach hinten laenger auslaufend."""
    if u >= 0.0:
        return math.sqrt(max(0.0, 1.0 - (u / _NASE) ** 2.0)) ** 0.92
    return math.sqrt(max(0.0, 1.0 - (u / (_HECK * 1.08)) ** 2.0))


def _rauh(i: int, j: int) -> float:
    """Eine feste Zufallszahl 0..1 je Stelle: Kratzer und Flecken im Lack."""
    n = (i * 374761393 + j * 668265263) & 0xFFFFFFFF
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((n ^ (n >> 16)) & 1023) / 1023.0


def _fleck(x: float, y: float) -> float:
    """Dasselbe weich: ruhige Flecken."""
    i, j = int(math.floor(x)), int(math.floor(y))
    fx, fy = x - i, y - j
    fx, fy = fx * fx * (3.0 - 2.0 * fx), fy * fy * (3.0 - 2.0 * fy)
    oben = _rauh(i, j) + (_rauh(i + 1, j) - _rauh(i, j)) * fx
    unten = _rauh(i, j + 1) + (_rauh(i + 1, j + 1) - _rauh(i, j + 1)) * fx
    return oben + (unten - oben) * fy


# Schablonenschrift in 3 x 5 Punkten.
_ZEICHEN = {"F": ("111", "100", "110", "100", "100"), "M": ("101", "111", "111", "101", "101"),
            "-": ("000", "000", "111", "000", "000"), "0": ("111", "101", "101", "101", "111"),
            "2": ("111", "001", "111", "100", "111"), "3": ("111", "001", "011", "001", "111")}


def _schrift(text: str, spalte: float, zeile: float) -> bool:
    """Ist an dieser Stelle der Schrift ein Punkt gesetzt?"""
    if not (0.0 <= zeile < 5.0) or spalte < 0.0:
        return False
    nr, rest = divmod(int(spalte), 4)
    return nr < len(text) and rest < 3 and _ZEICHEN[text[nr]][int(zeile)][rest] == "1"


def _anstrich(u: float, phi: float, r: float):
    """(Werkstoff, Helligkeit dazu) auf dem Rumpf, bei Achse u und Winkel phi."""
    grad = math.degrees(phi) % 360.0
    fleck = _fleck(phi * 3.0 + 20.0, u * 5.0 + 9.0)
    dazu = 0.12 * (fleck - 0.5)
    # Die Naehte sind breit und von Hand mit Dichtlack zugestrichen, der Rand
    # laeuft ungleich: rundum an drei Stellen, laengs dazwischen.
    wackelt = 0.016 * (_fleck(phi * 7.0, u * 2.0 + 50.0) - 0.5)
    for ort, breit in ((0.66, 0.050), (0.0, 0.036), (-0.84, 0.050)):
        ab = abs(u + wackelt - ort)
        if ab < breit:
            return 1, dazu + (0.10 if ab < breit * 0.35 else 0.0)
    if -0.84 < u < 0.66:
        quer = abs((grad + 45.0) % 90.0 - 45.0) * math.pi / 180.0 * max(0.2, r)
        if quer + wackelt < 0.030:
            return 1, dazu
        # Bolzen neben den Naehten.
        for ort in (0.55, 0.09, -0.09, -0.72):
            if abs(u - ort) < 0.022 and grad % 15.0 < 4.0:
                return 2, 0.10
    if u > 1.10:
        return 4, dazu                               # die Nasenkappe
    # Die Aufschrift, auf zwei Seiten.
    for mitte in (112.0, 292.0):
        quer = (grad - mitte + 180.0) % 360.0 - 180.0
        if abs(quer) < 42.0 and _schrift("F-32", (40.0 - quer) / 5.3, (u + 0.66) / 0.088):
            return 3, 0.0
    # Lack ab: blankes Metall in kleinen Stellen, vor allem an der Nase, und
    # Schlieren, die der Fahrtwind nach hinten zieht.
    if _rauh(int(phi * 18.0), int(u * 22.0) + 70) > 0.994 - 0.03 * max(0.0, u):
        return 2, -0.12
    if _rauh(int(phi * 26.0), 5) > 0.80 and u < 0.0:
        dazu -= 0.10 * _fleck(phi * 26.0, u * 3.0)
    return 0, dazu


def _rumpf_punkte(raus: list, schritt: float):
    """Der Rumpf als Punkte: (Ort x3, Richtung x3, Werkstoff, Helligkeit dazu).
    Die Achse ist die dritte Koordinate."""
    u = _HECK
    while u <= _NASE:
        r = _dicke(u)
        steigt = (_dicke(u + 0.01) - _dicke(u - 0.01)) / 0.02
        lang = math.sqrt(1.0 + min(36.0, steigt * steigt))
        nr, nu = 1.0 / lang, -max(-6.0, min(6.0, steigt)) / lang
        n = max(6, int(2.0 * math.pi * r / schritt))
        # Hinten liegt der Rumpf im Schatten des Kastens.
        dunkel = -0.34 * max(0.0, min(1.0, (-1.12 - u) / 0.26))
        for i in range(n):
            phi = 2.0 * math.pi * i / n
            c, s = math.cos(phi), math.sin(phi)
            stoff, dazu = _anstrich(u, phi, r)
            raus.append((c * r, s * r, u, c * nr, s * nr, nu, stoff, dazu + dunkel))
        # Wo sich die Huelle stark neigt (Nase, Heck), stehen die Reihen dichter.
        u += schritt / lang
        yield
    # Vier Zuender um die Nase, Trageoese oben, Antennen an den Seiten.
    for i in range(4):
        w = math.radians(45.0 + 90.0 * i)
        _stift(raus, (math.cos(w) * 0.42, math.sin(w) * 0.46, 1.12), (0.0, 0.0, 1.0), 0.19, 0.075, 2, schritt)
    for w in (0.0, math.pi):
        c, s = math.cos(w), math.sin(w)
        _stift(raus, (c * 0.90, s * 0.90, 0.32), (c, s, 0.0), 0.26, 0.035, 2, schritt)
        _stift(raus, (c * 1.12, s * 1.12, 0.18), (0.0, 0.0, 1.0), 0.32, 0.030, 2, schritt)
    _stift(raus, (0.0, -0.97, -0.05), (0.0, -1.0, 0.0), 0.12, 0.09, 2, schritt)


def _stift(raus, fuss, achse, lang: float, dick: float, stoff: int, schritt: float) -> None:
    """Ein kleiner Zylinder mit Deckel."""
    ax, ay, az = achse
    hx, hy, hz = (0.0, 0.0, 1.0) if abs(az) < 0.5 else (1.0, 0.0, 0.0)
    ux, uy, uz = ay * hz - az * hy, az * hx - ax * hz, ax * hy - ay * hx
    vx, vy, vz = ay * uz - az * uy, az * ux - ax * uz, ax * uy - ay * ux
    n = max(6, int(2.0 * math.pi * dick / schritt))
    reihen = max(2, int(lang / schritt))
    ringe = max(1, int(dick / schritt))
    for i in range(n):
        w = 2.0 * math.pi * i / n
        c, s = math.cos(w), math.sin(w)
        nx, ny, nz = ux * c + vx * s, uy * c + vy * s, uz * c + vz * s
        for j in range(reihen + 1):
            t = lang * j / reihen
            raus.append((fuss[0] + ax * t + nx * dick, fuss[1] + ay * t + ny * dick, fuss[2] + az * t + nz * dick,
                         nx, ny, nz, stoff, 0.0))
        for j in range(ringe):
            q = dick * j / ringe
            raus.append((fuss[0] + ax * lang + nx * q, fuss[1] + ay * lang + ny * q, fuss[2] + az * lang + nz * q,
                         ax, ay, az, stoff, 0.12))


def _kasten_punkte(raus: list, schritt: float):
    """Das Leitwerk: vier Bleche als Kasten, darin vier Stege und die Holme
    zum Rumpf. Jedes Blech hat zwei Seiten."""
    hinten, vorn = _KASTEN
    n_u = int((vorn - hinten) / schritt) + 1

    def blech(ort, quer, halb, seiten, innen_dunkel, u0=hinten, u1=vorn):
        """Ein Blech senkrecht zu `quer` (0: x, 1: y), im Abstand `ort`."""
        n_q = int(2.0 * halb / schritt) + 1
        reihen = max(1, int(n_u * (u1 - u0) / (vorn - hinten)))
        for i in range(reihen + 1):
            u = u0 + (u1 - u0) * i / reihen
            tief = (u - hinten) / (vorn - hinten)        # 0 an der hinteren Kante, 1 am Rumpf
            for j in range(n_q + 1):
                q = -halb + 2.0 * halb * j / n_q
                rand = tief < 0.045 or tief > 0.955
                stoff, dazu = 0, 0.10 * (_fleck(q * 4.0 + ort * 9.0 + 30.0, u * 5.0 + 40.0) - 0.5)
                if abs(tief - 0.80) < 0.030 or (seiten == 2 and halb - abs(q) < 0.045):
                    stoff = 1                            # Dichtlack, Kanten
                elif rand:
                    dazu += 0.16                         # blanke Kante im Licht
                elif abs(tief - 0.12) < 0.03 and int((q + halb) * 11.0) % 2 == 0:
                    stoff, dazu = 2, 0.0                 # Nieten
                for seite in (1.0, -1.0):
                    # Innen im Kasten kommt wenig Licht an, tief drin am wenigsten.
                    zu = dazu
                    if seiten == 1 or seite * ort < 0.0:
                        zu -= innen_dunkel * (0.25 + 0.75 * tief)
                    p = ort + seite * 0.012
                    if quer == 0:
                        raus.append((p, q, u, seite, 0.0, 0.0, stoff, zu))
                    else:
                        raus.append((q, p, u, 0.0, seite, 0.0, stoff, zu))
            yield

    for ort in (_HALB, -_HALB):
        yield from blech(ort, 0, _HALB, 2, 0.42)
        yield from blech(ort, 1, _HALB, 2, 0.42)
    for ort in (_INNEN, -_INNEN):
        yield from blech(ort, 0, _HALB, 1, 0.34, hinten + 0.16)
        yield from blech(ort, 1, _HALB, 1, 0.34, hinten + 0.16)
    # Die runde Platte, die das Heck des Rumpfs abschliesst.
    q = 0.0
    while q < 0.56:
        n = max(6, int(2.0 * math.pi * q / schritt))
        for i in range(n):
            w = 2.0 * math.pi * i / n
            raus.append((math.cos(w) * q, math.sin(w) * q, _HECK + 0.02, 0.0, 0.0, -1.0,
                         1 if q > 0.48 else 2, -0.30))
        q += schritt


# ══════════════════════════════════════════════════════════════════
# Die Bilder
# ══════════════════════════════════════════════════════════════════

_BILDER: dict = {}                       # Nummer -> (Bild, Nase x, Nase y)
_BAU: dict = {}


def _lage(anteil: float):
    """Neigung der Achse gegen die Senkrechte und Drehung um sie, beim Anteil
    des Falls (0 Abwurf, 1 Aufschlag)."""
    B = K.ATOMBOMBE
    schief, gerade = B["neigung"]
    rest = (1.0 - anteil) ** 1.6
    # Ein leichtes Taumeln, das der Kasten hinten wegdaempft.
    taumelt = 5.0 * math.sin(anteil * 9.0) * rest
    return math.radians(gerade + (schief - gerade) * rest + taumelt), 2.0 * math.pi * (0.06 + B["dreht"] * anteil)


def _masse(nr: int):
    """(Mass, Neigung, Drehung, halbe Kante) von Bild `nr`."""
    B = K.ATOMBOMBE
    anteil = (nr + 0.5) / B["bilder"]
    mass = B["radius"] * _groesse(_hoehe(anteil))
    return (mass,) + _lage(anteil) + (int(mass * 2.80) + 3,)


def _nase(nr: int):
    """Wo in Bild `nr` die Nase liegt: die Achse, gedreht wie in _bild_bauen."""
    mass, neigung, _rolle, halb = _masse(nr)
    blick = math.radians(K.ATOMBOMBE["blick"])
    return (halb + math.sin(neigung) * _NASE * mass,
            halb + math.cos(neigung) * math.cos(blick) * _NASE * mass)


def _bild_bauen(nr: int):
    """Baut ein Bild des Falls, in Stuecken."""
    B = K.ATOMBOMBE
    mass, neigung, rolle, halb = _masse(nr)
    # Die Huelle einmal je Feinheit: so dicht, dass auch das groesste Bild keine
    # Loecher hat; fuer kleinere Bilder genuegt eine groebere.
    stufe = int(math.ceil(mass / 8.0)) * 8
    punkte = _BAU.get(stufe)
    if punkte is None:
        punkte = []
        yield from _rumpf_punkte(punkte, 0.80 / stufe)
        yield from _kasten_punkte(punkte, 0.80 / stufe)
        _BAU[stufe] = punkte
    # Welt: x nach rechts, y nach unten (im Bild), h nach oben. Die Achse zeigt
    # nach unten und um `neigung` nach vorn. Das Auge sieht um `blick` Grad von
    # oben herab: davon sieht man den Kasten von hinten und den Rumpf von oben.
    sn, cn = math.sin(neigung), math.cos(neigung)
    sr, cr = math.sin(rolle), math.cos(rolle)
    blick = math.radians(B["blick"])
    sb, cb = math.sin(blick), math.cos(blick)
    # Spalten: wohin die drei Achsen der Bombe im Bild (rechts, unten, zum Auge) zeigen.
    # quer1 = (cn, 0, sn) in (x, y, h), quer2 = (0, 1, 0), achse = (sn, 0, -cn)
    def ins_bild(x, y, h):
        return x, y * sb - h * cb, y * cb + h * sb
    q1, q2, ax = ins_bild(cn, 0.0, sn), ins_bild(0.0, 1.0, 0.0), ins_bild(sn, 0.0, -cn)
    # Die Drehung um die Achse gleich mit hinein.
    e1 = tuple((q1[i] * cr + q2[i] * sr) for i in range(3))
    e2 = tuple((-q1[i] * sr + q2[i] * cr) for i in range(3))
    seite = 2 * halb + 1
    tiefe = [-1e9] * (seite * seite)
    farbe = [None] * (seite * seite)
    lx, ly, lz = _LICHT
    lang = math.sqrt(lx * lx + ly * ly + lz * lz)
    lx, ly, lz = lx / lang, ly / lang, lz / lang
    # Das Halbe zwischen Licht und Auge: Glanz auf dem Lack.
    hx, hy, hz = lx, ly, lz + 1.0
    lang = math.sqrt(hx * hx + hy * hy + hz * hz)
    hx, hy, hz = hx / lang, hy / lang, hz / lang
    e10, e11, e12 = e1
    e20, e21, e22 = e2
    a0, a1, a2 = ax
    for lauf, (px, py, pu, nx, ny, nu, stoff, dazu) in enumerate(punkte):
        if lauf % 1500 == 1499:
            yield
        nz_ = nx * e12 + ny * e22 + nu * a2
        if nz_ <= 0.0:
            continue                                     # vom Auge weg
        sx = int(halb + 0.5 + (px * e10 + py * e20 + pu * a0) * mass)
        sy = int(halb + 0.5 + (px * e11 + py * e21 + pu * a1) * mass)
        i = sy * seite + sx
        t = px * e12 + py * e22 + pu * a2
        if t <= tiefe[i]:
            continue
        tiefe[i] = t
        nx_ = nx * e10 + ny * e20 + nu * a0
        ny_ = nx * e11 + ny * e21 + nu * a1
        licht = nx_ * lx + ny_ * ly + nz_ * lz
        hell = 0.13 + 0.78 * max(0.0, licht) + dazu
        glanz = nx_ * hx + ny_ * hy + nz_ * hz
        if glanz > 0.90 and stoff != 3:
            hell += (glanz - 0.90) * 3.6
        # Unten rechts der Widerschein des hellen Bodens: hebt die Schattenseite ab.
        if licht < 0.12:
            hell += 0.16 * (1.0 - nz_) ** 2
        farbe[i] = (stoff, hell)
    yield
    # Kleine Loecher zwischen den Punkten schliessen.
    for i in range(seite + 1, seite * seite - seite - 1):
        if i % 12000 == 0:
            yield
        if farbe[i] is None and farbe[i - 1] and farbe[i + 1] and (farbe[i - seite] or farbe[i + seite]):
            farbe[i] = farbe[i - 1]
            tiefe[i] = tiefe[i - 1]
    s = pygame.Surface((seite, seite), pygame.SRCALPHA)
    setzen = s.set_at
    for y in range(1, seite - 1):
        zeile = y * seite
        for x in range(1, seite - 1):
            i = zeile + x
            f = farbe[i]
            t = tiefe[i]
            if f is None:
                # Der Umriss: eine dunkle Kante ringsum.
                if farbe[i - 1] or farbe[i + 1] or farbe[i - seite] or farbe[i + seite]:
                    setzen((x, y), _KANTE)
                continue
            stoff, hell = f
            # Liegt der Nachbar deutlich naeher am Auge, steht hier sein Schatten.
            vorn = max(tiefe[i - 1], tiefe[i - seite], tiefe[i - seite - 1])
            if vorn - t > 0.16:
                hell -= 0.22
            reihe = _REIHEN[stoff]
            stufe_ = int(hell * 9.0 + 0.5 + ((_BAYER[y & 3][x & 3] + 0.5) / 16.0 - 0.5) * 0.6)
            setzen((x, y), reihe[max(0, min(9, stufe_))])
        if y % 16 == 15:
            yield
    _BILDER[nr] = (s,) + _nase(nr)
    yield


def _plaetze():
    """(Groesse des Bogens, Platz von jedem Bild darauf): in Reihen."""
    x = y = breit = hoch = 0
    plaetze = []
    for nr in range(K.ATOMBOMBE["bilder"]):
        seite = 2 * _masse(nr)[3] + 1
        if x and x + seite > 1024:
            x, y, hoch = 0, y + hoch, 0
        plaetze.append(pygame.Rect(x, y, seite, seite))
        x, hoch = x + seite, max(hoch, seite)
        breit = max(breit, x)
    return (breit, y + hoch), plaetze


def datei():
    """Wo der Bogen mit den fertigen Bildern liegt. Im Namen steckt, woraus sie
    entstanden sind; gerundet, damit jeder Rechner auf denselben kommt."""
    zahlen = [[round(w, 6) for w in _masse(nr)] for nr in range(K.ATOMBOMBE["bilder"])]
    kennung = zlib.crc32(repr((K.ATOMBOMBE["blick"], zahlen)).encode("ascii")) & 0xFFFFFFFF
    return spielordner() / K.ASSETS["ordner"] / K.ASSETS["gebaut"] / ("atombombe_%08x.png" % kennung)


def bogen() -> pygame.Surface:
    """Alle Bilder auf einem Bogen, zum Speichern (tools/atombombe_bilder.py).
    Mit Farbtafel statt vier Kanaelen: ein Drittel so gross und in 1 statt 5 ms
    geladen, und die Bombe hat ohnehin nur die Farben aus _REIHEN."""
    farben = list(dict.fromkeys([_LEER, _KANTE] + [f for reihe in _REIHEN for f in reihe]))
    nummer = {f: i for i, f in enumerate(farben)}
    groesse, plaetze = _plaetze()
    s = pygame.Surface(groesse, 0, 8)
    s.set_palette(farben + [(0, 0, 0)] * (256 - len(farben)))
    s.fill(_LEER)
    for nr, platz in enumerate(plaetze):
        bild = _BILDER[nr][0]
        for y in range(platz.h):
            for x in range(platz.w):
                f = bild.get_at((x, y))
                if f[3]:
                    s.set_at((platz.x + x, platz.y + y), nummer[tuple(f[:3])])
    return s


def _holen() -> bool:
    """Nimmt die fertigen Bilder aus der Datei. False: es gibt keine passende."""
    pfad = datei()
    if not pfad.is_file():
        return False
    try:
        ganz = pygame.image.load(str(pfad))
    except (pygame.error, OSError):
        return False                                     # kaputte Datei: dann eben bauen
    groesse, plaetze = _plaetze()
    if ganz.get_size() != groesse:
        return False
    ganz.set_colorkey(_LEER)
    for nr, platz in enumerate(plaetze):
        s = pygame.Surface(platz.size, pygame.SRCALPHA)
        s.blit(ganz, (0, 0), platz)
        _BILDER[nr] = (s,) + _nase(nr)
    return True


def vorbauen(sekunden: float = 0.004, holen: bool = True) -> bool:
    """Holt die fertigen Bilder des Falls. Gibt es sie nicht (oder ohne
    `holen`), baut es sie, hoechstens `sekunden` lang (waehrend der
    Rueckzaehlung, je Bild einmal). Die letzten zuerst: dann ist sie im Bild.
    Was ein langsamer Rechner nicht mehr schafft, fehlt ganz oben. True: alles
    fertig."""
    import time
    n = K.ATOMBOMBE["bilder"]
    if holen and not _BILDER and not _BAU and _holen():
        return True
    ab = time.perf_counter()
    while len(_BILDER) < n:
        bau = _BAU.get("lauf")
        if bau is None:
            bau = _BAU["lauf"] = _bild_bauen(next(i for i in range(n - 1, -1, -1) if i not in _BILDER))
        for _ in bau:
            if time.perf_counter() - ab > sekunden:
                return False
        _BAU.pop("lauf", None)
    if _BAU:
        _BAU.clear()                                     # die Punkte braucht niemand mehr
    return True


def bombe_bild(anteil: float):
    """(Bild, Nase x, Nase y) beim Anteil des Falls. Fehlt es noch (der Bau kam
    nicht hinterher, oder jemand kommt mitten im Fall dazu), das naechste, das
    es gibt - und nur wenn es gar keins gibt, wird jetzt eins gebaut."""
    n = K.ATOMBOMBE["bilder"]
    nr = max(0, min(n - 1, int(anteil * n)))
    if not _BILDER and not _holen():
        for _ in _bild_bauen(n - 1):
            pass
    if nr not in _BILDER:
        nr = min(_BILDER, key=lambda j: abs(j - nr))
    return _BILDER[nr]


_SCHATTEN: dict = {}


def _schatten(breit: int, deckung: int) -> pygame.Surface:
    s = _SCHATTEN.get((breit, deckung))
    if s is None:
        s = pygame.Surface((breit, max(4, int(breit * 0.5))), pygame.SRCALPHA)
        w, h = s.get_size()
        # Zwei Scheiben: ein weicher Rand um einen dunkleren Kern.
        pygame.draw.ellipse(s, (12, 9, 9, deckung // 2), s.get_rect())
        pygame.draw.ellipse(s, (12, 9, 9, deckung), s.get_rect().inflate(-w // 4, -h // 4))
        _SCHATTEN[(breit, deckung)] = s
    return s


# ══════════════════════════════════════════════════════════════════
# Zeichnen (schlaege.zeichnen, bei Gastgeber und Gast)
# ══════════════════════════════════════════════════════════════════

def zeichnen(ziel, a, alter: float, ecke) -> None:
    f = bombe(a, alter)
    if f is None:
        return
    B = K.ATOMBOMBE
    breite, hoehe = ziel.get_size()
    bx, by, z, anteil = f
    x, y = bx - ecke.x, by - ecke.y
    # Ihr Schatten: hoch oben weit und blass, unten klein und dunkel.
    nah = 1.0 - min(1.0, z / B["hoehe"])
    schatten = _schatten(int(B["radius"] * (3.6 - 1.4 * nah)) & ~1, (30 + int(110 * nah * nah)) & ~3)
    ziel.blit(schatten, schatten.get_rect(center=(int(x + z * 0.22), int(y + z * 0.10))))
    bild, nx, ny = bombe_bild(anteil)
    links, oben = int(x - nx), int(y - z - ny)
    if links > breite or oben > hoehe or links + bild.get_width() < 0 or oben + bild.get_height() < 0:
        return
    # An den Ecken des Kastens reisst die Luft ab: duenne Streifen, die sie
    # hinter sich herzieht - daran sieht man das Tempo.
    neigung, rolle = _lage(anteil)
    gross = B["radius"] * _groesse(z)
    blick = math.radians(B["blick"])
    sn, cn = math.sin(neigung), math.cos(neigung)
    sb, cb = math.sin(blick), math.cos(blick)
    lang = B["streifen"] * min(1.0, anteil * 3.0 + 0.3)
    masse = int(gross * 3.4) + 40, int(lang + gross * 5.0)
    folie = gl_flaeche.hilfsflaeche(ziel, "luftstreifen", masse) or _folie(*masse)
    fx, fy = folie.get_width() - int(gross * 1.4) - 4, folie.get_height() - 4
    for i in range(4):
        w = rolle + math.radians(45.0 + 90.0 * i)
        q, r, u = math.cos(w) * _HALB * 1.40, math.sin(w) * _HALB * 1.40, _KASTEN[0] - _NASE
        wx, wh = q * cn + u * sn, q * sn - u * cn                 # Ecke, von der Nase aus
        px, py = fx + wx * gross, fy + (r * sb - wh * cb) * gross
        teile = 9
        for j in range(teile):
            v = 1.0 - j / teile
            l0, l1 = lang * j / teile, lang * (j + 1) / teile
            schief = B["schwung"] / B["hoehe"]
            pygame.draw.line(folie, (236, 232, 220, int(120 * v * v)),
                             (int(px - l0 * schief), int(py - l0)), (int(px - l1 * schief), int(py - l1)),
                             2 if j < 3 else 1)
    ziel.blit(folie, (int(x) - fx, int(y - z) - fy))
    ziel.blit(bild, (links, oben))


def _folie(breite: int, hoehe: int) -> pygame.Surface:
    """Eine durchsichtige Flaeche fuer die Luftstreifen, je Bild geleert."""
    s = _SCHATTEN.get("folie")
    if s is None or s.get_width() < breite or s.get_height() < hoehe:
        s = _SCHATTEN["folie"] = pygame.Surface((breite, hoehe), pygame.SRCALPHA)
    s.fill((0, 0, 0, 0))
    return s
