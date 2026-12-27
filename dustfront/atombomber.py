"""
DUSTFRONT - Der Bomber und die fallende Atombombe (seit 0.34.231)
=================================================================

Gewuenscht: "einen komplett neuen Ueberflug, wo man wirklich so eine richtig
fette Atombombe fallen sieht ... Die soll extrem hochwertig aussehen, die
Bombe selber."

**Ablauf.** Waehrend der Rueckzaehlung (K.ATOMSCHLAG `vorlauf`) zieht ein
schwerer Bomber mit vier Triebwerken und Kondensstreifen quer ueber das Ziel.
`fall` s vor der Explosion klinkt er die Bombe aus. Sie faellt erst frei,
dann reisst ein Bremsschirm auf, und sie sinkt pendelnd auf das Ziel. Ihr
Schatten am Boden laeuft dabei zu ihr hin - so liest man die Hoehe.

**Wo es ist, folgt nur aus dem Alter des Atomschlags** (`bomber`, `bombe`):
Gastgeber und Gast sehen dasselbe, im Netz kommt nichts dazu. Die Bombe
wirft er so weit vor dem Ziel ab, wie sie mit seinem Schwung noch fliegt; sie
landet genau auf dem Ziel.

**Gezeichnet** wird wie alles in der Luft: Hoehe nach oben ins Bild, der
Schatten am Boden nach unten rechts versetzt (das Licht kommt von oben links).
Bomber, Bombe und Schirm sind Punkt fuer Punkt schattiert (Licht, Rundung,
geordnetes Raster) und werden einmal gebaut.

Zahlen in K.ATOMBOMBER.
"""

from __future__ import annotations

import math
import random

import pygame

from . import config as K

_LICHT = (-0.55, -0.40, 0.73)            # woher das Licht kommt (x, y, z), wie im Atompilz
_BAYER = ((0, 8, 2, 10), (12, 4, 14, 6), (3, 11, 1, 9), (15, 7, 13, 5))


def _raster(x: int, y: int) -> float:
    """Geordnetes Raster (-0.5 .. 0.5): Uebergaenge in Pixelmuster statt in Rauschen."""
    return (_BAYER[y & 3][x & 3] + 0.5) / 16.0 - 0.5


def _stufe(reihe, wert: float, x: int, y: int):
    i = int(wert * (len(reihe) - 1) + 0.5 + _raster(x, y) * 0.9)
    return reihe[max(0, min(len(reihe) - 1, i))]


def _licht(nx: float, ny: float, nz: float) -> float:
    lx, ly, lz = _LICHT
    laenge = math.sqrt(lx * lx + ly * ly + lz * lz)
    return max(0.0, (nx * lx + ny * ly + nz * lz) / laenge)


# ══════════════════════════════════════════════════════════════════
# Wo was ist
# ══════════════════════════════════════════════════════════════════

def richtung(a) -> float:
    """+1: der Bomber fliegt nach rechts, -1: nach links. Er kommt von der
    Seite dessen, der ihn gerufen hat (wie die Aufklaerung); bei jeder gegen
    jeden aus dem Ort gewuerfelt."""
    if a.team == 0:
        return 1.0
    if a.team == 1:
        return -1.0
    return 1.0 if (int(a.pos.x) * 7 + int(a.pos.y) * 13) % 2 == 0 else -1.0


def abwurf() -> float:
    """Wann (Alter des Atomschlags) die Bombe ausklinkt."""
    return K.ATOMSCHLAG["vorlauf"] - K.ATOMBOMBER["fall"]


def _vorhalt() -> float:
    """So weit vor dem Ziel klinkt er aus: so weit traegt sie sein Schwung."""
    B = K.ATOMBOMBER
    return B["tempo"] * B["zieht"] * (1.0 - math.exp(-B["fall"] / B["zieht"]))


def bomber(a, alter: float):
    """(x, y, Hoehe) des Bombers - oder None, wenn er nicht (mehr) da ist."""
    B = K.ATOMBOMBER
    r = richtung(a)
    x = a.pos.x - r * _vorhalt() + r * B["tempo"] * (alter - abwurf())
    if abs(x - a.pos.x) > B["zu_sehen"] or alter < 0.0:
        return None
    return x, a.pos.y, B["hoehe"]


def _sinken():
    """Der Sinkflug unter dem Schirm: (Hoehe beim Oeffnen, Tempo dann, Tempo
    am Ende), so dass sie genau beim Zuenden unten ist."""
    B = K.ATOMBOMBER
    frei = B["frei"]
    z1 = B["hoehe"] - 0.5 * B["schwere"] * frei * frei
    v1 = B["schwere"] * frei
    rest = max(0.5, B["fall"] - frei)
    k = 0.35
    c = 1.0 - math.exp(-rest / k)
    vs = max(1.0, (z1 - v1 * k * c) / max(0.1, rest - k * c))
    return z1, v1, vs


def bombe(a, alter: float):
    """(x, y, Hoehe, Schirm 0..1, Pendel px, Sekunden im Fall) - oder None."""
    B = K.ATOMBOMBER
    tau = alter - abwurf()
    if tau < 0.0 or alter >= K.ATOMSCHLAG["vorlauf"]:
        return None
    r = richtung(a)
    zieht = B["zieht"]
    x = a.pos.x - r * _vorhalt() + r * B["tempo"] * zieht * (1.0 - math.exp(-tau / zieht))
    frei = B["frei"]
    if tau <= frei:
        z = B["hoehe"] - 0.5 * B["schwere"] * tau * tau
        schirm = 0.0
    else:
        z1, v1, vs = _sinken()
        s = tau - frei
        k = 0.35
        z = z1 - vs * s - (v1 - vs) * k * (1.0 - math.exp(-s / k))
        schirm = min(1.0, s / B["schirm_auf"])
    ausschlag, zeit = B["pendel"]
    # Der Ruck beim Oeffnen stoesst das Pendel an; es klingt langsam aus.
    pendel = 0.0
    if tau > frei:
        s = tau - frei
        pendel = ausschlag * math.sin(2 * math.pi * s / zeit) * (0.35 + 0.65 * math.exp(-s / 2.5)) * r
    return x, a.pos.y, max(0.0, z), schirm, pendel, tau


# ══════════════════════════════════════════════════════════════════
# Die Bombe
# ══════════════════════════════════════════════════════════════════

# Stahl, dunkel oliv-grau, vom Schatten ins Licht.
_STAHL = ((18, 21, 20), (30, 35, 33), (44, 51, 47), (60, 69, 63), (78, 89, 81), (98, 110, 100),
          (121, 133, 121), (146, 157, 144), (174, 183, 170), (206, 212, 200))
_GELB = ((70, 50, 12), (118, 86, 18), (168, 126, 24), (212, 166, 34), (240, 198, 60), (252, 228, 120))
_ROT = ((60, 16, 12), (104, 28, 18), (150, 40, 24), (190, 58, 34), (222, 92, 60))
_KANTE = (14, 16, 16)

_BOMBE: dict = {}


def _bombe_umriss(y: float) -> float:
    """Halbe Dicke der Bombe in Zeile y (0 = Heck oben, 58 = Spitze unten)."""
    if y < 3.0:
        return 0.0
    if y < 16.0:                                    # Heckkonus
        return 3.2 + (y - 3.0) / 13.0 * 5.6
    if y < 44.0:                                    # Rumpf
        return 8.8
    if y < 58.0:                                    # Spitze, ogival
        u = (y - 44.0) / 14.0
        return 8.8 * math.sqrt(max(0.0, 1.0 - u * u)) ** 0.9
    return 0.0


def bombe_bild() -> pygame.Surface:
    """Die Bombe von der Seite, Spitze nach unten: 36 x 60 Pixel, Punkt fuer
    Punkt schattiert - rund im Rumpf, Kastenleitwerk am Heck, gelbes Band,
    Warnzeichen, Naehte mit Nieten."""
    s = _BOMBE.get("bombe")
    if s is not None:
        return s
    breite, hoehe = 36, 60
    mx = breite // 2
    s = pygame.Surface((breite, hoehe), pygame.SRCALPHA)
    setzen = s.set_at
    # Das Leitwerk zuerst: zwei Flossen seitlich, dahinter der Kasten.
    for y in range(1, 17):
        for x in range(breite):
            dx = x + 0.5 - mx
            ax = abs(dx)
            aussen = 13.5 if y < 6 else 13.5 - (y - 6) * 1.0
            if 3.0 <= ax <= aussen and y >= 2:
                hell = 0.62 if dx < 0 else 0.30
                hell += 0.10 * (1.0 - y / 16.0)
                setzen((x, y), _stufe(_STAHL, hell, x, y))
    for y in range(1, 5):                           # Kastenleitwerk: ein Ring um die Flossen
        for x in range(breite):
            dx = x + 0.5 - mx
            if abs(dx) <= 13.5:
                n = max(-1.0, min(1.0, dx / 13.5))
                hell = _licht(n, -0.2, math.sqrt(max(0.0, 1.0 - n * n)))
                if y == 4:
                    hell *= 0.55                    # die Unterkante des Rings im Schatten
                setzen((x, y), _stufe(_STAHL, hell * 0.92, x, y))
    # Der Rumpf.
    for y in range(hoehe):
        r = _bombe_umriss(y + 0.5)
        if r <= 0.0:
            continue
        # Neigung der Huelle (Heckkonus, Spitze): das Licht von oben faellt
        # dort anders auf.
        neigung = (_bombe_umriss(y + 1.5) - _bombe_umriss(y - 0.5)) * 0.5
        for x in range(breite):
            dx = x + 0.5 - mx
            if abs(dx) > r:
                continue
            nx = dx / r
            nz = math.sqrt(max(0.0, 1.0 - nx * nx))
            ny = -neigung * 0.9
            hell = _licht(nx, ny, nz)
            # Ein Glanzstreif auf der Lichtseite.
            if -0.62 < nx < -0.38 and 16 < y < 50:
                hell = min(1.0, hell + 0.22)
            reihe = _STAHL
            if 19 <= y <= 21:
                reihe = _GELB                   # das gelbe Band
            elif y == 41:
                reihe = _ROT                    # die rote Linie vor der Spitze
            farbe = _stufe(reihe, hell, x, y)
            setzen((x, y), farbe)
    # Naehte mit Nieten.
    for y in (16, 44):
        r = _bombe_umriss(y + 0.5)
        for x in range(int(mx - r) + 1, int(mx + r)):
            setzen((x, y), _STAHL[1])
            if (x - mx) % 3 == 0:
                setzen((x, y - 1), _STAHL[min(9, 7 if x < mx else 5)])
    # Schablonenschrift auf der Lichtseite.
    for y, laenge in ((25, 5), (27, 3), (36, 4)):
        for i in range(laenge):
            if i % 3 != 2:
                setzen((mx - 6 + i, y), (196, 200, 186))
    # Das Warnzeichen: gelbe Scheibe, darauf drei schwarze Blaetter.
    cx, cy = mx + 2, 31
    for y in range(cy - 4, cy + 5):
        for x in range(cx - 4, cx + 5):
            dx, dy = x - cx, y - cy
            d = math.hypot(dx, dy)
            if d > 4.2:
                continue
            farbe = _GELB[4] if dx < 0 else _GELB[3]
            w = math.degrees(math.atan2(-dy, dx)) % 360.0
            blatt = any(abs(((w - mitte + 180.0) % 360.0) - 180.0) < 30.0 for mitte in (90.0, 210.0, 330.0))
            if d < 1.2 or (1.9 < d < 3.9 and blatt):
                farbe = (20, 18, 14)
            setzen((x, y), farbe)
    # Die Flosse, die zum Betrachter zeigt: eine schmale Kante in der Mitte.
    for y in range(1, 15):
        setzen((mx - 1, y), _STAHL[7])
        setzen((mx, y), _STAHL[4])
    # Oese fuer den Schirm.
    setzen((mx - 1, 0), _STAHL[6])
    setzen((mx, 0), _STAHL[3])
    s = _umranden(s, _KANTE)
    _BOMBE["bombe"] = s
    return s


def _umranden(s: pygame.Surface, farbe) -> pygame.Surface:
    w, h = s.get_size()
    maske = pygame.mask.from_surface(s, 20)
    neu = pygame.Surface((w + 2, h + 2), pygame.SRCALPHA)
    for x, y in maske.outline():
        for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            nx, ny = x + dx, y + dy
            if not (0 <= nx < w and 0 <= ny < h) or not maske.get_at((nx, ny)):
                neu.set_at((nx + 1, ny + 1), farbe)
    neu.blit(s, (1, 1))
    return neu


# ══════════════════════════════════════════════════════════════════
# Der Schirm
# ══════════════════════════════════════════════════════════════════

_TUCH_HELL = ((92, 34, 14), (146, 54, 20), (196, 82, 30), (230, 116, 44), (248, 156, 78), (255, 196, 128))
_TUCH_WEISS = ((92, 88, 80), (138, 134, 122), (180, 176, 162), (214, 210, 196), (236, 232, 220),
               (250, 248, 240))
_BAHNEN = 12


def schirm_bild(breite: int, hoehe: int) -> pygame.Surface:
    """Die Kappe des Schirms von der Seite: eine Kuppel aus orangen und weissen
    Bahnen, am Saum zwischen den Leinen eingebuchtet, oben das Loch."""
    breite, hoehe = max(6, int(breite)), max(4, int(hoehe))
    schluessel = ("schirm", breite, hoehe)
    s = _BOMBE.get(schluessel)
    if s is not None:
        return s
    s = pygame.Surface((breite, hoehe + 4), pygame.SRCALPHA)
    halb = breite / 2.0
    for y in range(hoehe + 4):
        for x in range(breite):
            u = (x + 0.5 - halb) / halb                       # -1 .. 1
            if abs(u) >= 1.0:
                continue
            oben = hoehe * (1.0 - math.sqrt(1.0 - u * u))     # Kuppel
            # Der Saum: zwischen den Leinen buchtet das Tuch nach oben ein.
            phi = math.asin(max(-1.0, min(1.0, u)))
            bahn = (phi / math.pi + 0.5) * _BAHNEN
            bucht = 1.6 * abs(math.sin(math.pi * bahn)) * math.sqrt(1.0 - u * u)
            unten = hoehe + 1.5 - bucht - 1.5 * u * u
            if not (oben <= y + 0.5 <= unten):
                continue
            ny = -(1.0 - (y + 0.5) / max(1.0, unten)) * 0.9
            nz = math.sqrt(max(0.0, 1.0 - u * u - ny * ny * 0.5))
            hell = _licht(u, ny, nz) * 0.95 + 0.05
            if y + 0.5 > unten - 1.6:
                hell *= 0.6                                    # der Saum liegt im Schatten
            reihe = _TUCH_HELL if int(bahn) % 2 == 0 else _TUCH_WEISS
            # Die Naht zwischen zwei Bahnen.
            if abs(bahn - round(bahn)) < 0.08 * _BAHNEN / max(6.0, breite / 4.0):
                hell *= 0.78
            s.set_at((x, y), _stufe(reihe, hell, x, y))
    # Das Loch oben in der Mitte.
    for x in range(int(halb) - 1, int(halb) + 1):
        s.set_at((x, 0), (60, 30, 16))
    s = _umranden(s, (40, 20, 12))
    _BOMBE[schluessel] = s
    return s


# ══════════════════════════════════════════════════════════════════
# Der Bomber
# ══════════════════════════════════════════════════════════════════

# Blitzschutzweiss, wie es Bomber mit dieser Fracht tragen.
_WEISS = ((52, 56, 62), (78, 83, 90), (106, 111, 117), (136, 140, 144), (164, 168, 170), (190, 193, 193),
          (212, 214, 212), (230, 231, 228), (244, 244, 240))
_GLAS = ((20, 26, 34), (34, 46, 60), (56, 76, 96), (110, 140, 164), (190, 214, 230))
_DUESE = ((24, 24, 26), (42, 42, 44), (66, 64, 62))

# Masse in Bildpixeln, die Nase zeigt nach +x.
_BREITE, _HOEHE = 112, 128
_TRIEBWERKE = (19.0, 37.0)               # Abstand der Triebwerke von der Mitte


def _rumpf(x: float) -> float:
    if x > 50.0 or x < -48.0:
        return 0.0
    if x > 35.0:
        u = (x - 35.0) / 15.0
        return 6.4 * math.sqrt(max(0.0, 1.0 - u * u)) ** 0.8
    if x < -22.0:
        return 6.4 - (-22.0 - x) * 0.135
    return 6.4


def _fluegel(y: float):
    """(Hinterkante, Vorderkante) in x bei Abstand y von der Mitte, oder None."""
    if 5.0 <= y <= 58.0:
        t = (y - 5.0) / 53.0
        return -20.0 + (-36.0 + 20.0) * t, 10.0 + (-26.0 - 10.0) * t
    return None


def _leitwerk(y: float):
    if 3.0 <= y <= 21.0:
        t = (y - 3.0) / 18.0
        return -45.0 + (-49.0 + 45.0) * t, -31.0 + (-43.0 + 31.0) * t
    return None


def _triebwerk(x: float, y: float):
    """(Abstand von der Achse 0..1, Achse y) des Triebwerks an (x, y), oder None."""
    for ty in _TRIEBWERKE:
        for seite in (-1.0, 1.0):
            achse = ty * seite
            vorn = _fluegel(ty)[1] + 9.0
            hinten = vorn - 18.0
            if hinten <= x <= vorn:
                r = 2.9 if x < vorn - 2.0 else 2.9 * max(0.2, (vorn - x) / 2.0) ** 0.5
                if abs(y - achse) <= r:
                    return (y - achse) / r, achse, x - hinten
    return None


def bomber_bild(nach_rechts: bool, farbe=None) -> pygame.Surface:
    """Der Bomber von oben: Pfeilfluegel, vier Triebwerke in Gondeln, Leitwerk,
    Kanzel. Punkt fuer Punkt aus Rundung und Licht."""
    schluessel = ("bomber", nach_rechts, farbe)
    s = _BOMBE.get(schluessel)
    if s is not None:
        return s
    s = pygame.Surface((_BREITE, _HOEHE), pygame.SRCALPHA)
    mx, my = _BREITE // 2, _HOEHE // 2
    for py in range(_HOEHE):
        for px in range(_BREITE):
            x = px + 0.5 - mx
            y = py + 0.5 - my
            ay = abs(y)
            farbe_ = None
            tw = _triebwerk(x, y)
            r = _rumpf(x)
            if tw is not None:
                n, _achse, ab_hinten = tw
                hell = _licht(0.0, n, math.sqrt(max(0.0, 1.0 - n * n)))
                if ab_hinten < 2.0:
                    farbe_ = _stufe(_DUESE, hell, px, py)       # die Duese
                elif ab_hinten > 15.5:
                    farbe_ = _stufe(_WEISS, hell * 0.7, px, py)  # der Einlauf, etwas dunkler
                else:
                    farbe_ = _stufe(_WEISS, hell * 0.98, px, py)
            elif r > 0.0 and ay <= r:
                n = y / r
                nz = math.sqrt(max(0.0, 1.0 - n * n))
                neig = (_rumpf(x - 1.0) - _rumpf(x + 1.0)) * 0.5
                hell = _licht(-neig * 0.6, n, nz)
                if 37.0 <= x <= 43.0 and ay < r * 0.62:
                    reihe = _GLAS                                # die Kanzel
                    hell = hell * 0.8 + (0.35 if x > 41.0 and y < 0 else 0.0)
                    farbe_ = _stufe(reihe, min(1.0, hell), px, py)
                else:
                    if int(x) in (-12, 16) or (x < -44.0):
                        hell *= 0.82                             # Naehte, Heck
                    farbe_ = _stufe(_WEISS, hell, px, py)
                    if farbe is not None and -30.0 <= x <= -27.0:
                        farbe_ = tuple(int(c * (0.55 + 0.5 * hell)) for c in farbe)
            else:
                fl = _fluegel(ay)
                lw = _leitwerk(ay)
                spanne = None
                if fl is not None and fl[0] <= x <= fl[1]:
                    spanne = fl
                elif lw is not None and lw[0] <= x <= lw[1]:
                    spanne = lw
                if spanne is not None:
                    tiefe = (x - spanne[0]) / max(1.0, spanne[1] - spanne[0])   # 0 hinten, 1 vorn
                    # Leichte Woelbung: vorn heller, die Klappen hinten dunkler.
                    hell = 0.70 + 0.16 * math.sin(math.pi * min(1.0, tiefe * 1.2)) - 0.05 * (y > 0)
                    if tiefe < 0.2:
                        hell -= 0.12
                        if abs(tiefe - 0.2) < 0.04:
                            hell -= 0.15                         # Spalt vor den Klappen
                    if tiefe > 0.93:
                        hell += 0.10                             # Vorderkante im Licht
                    if spanne is fl and int(ay) % 13 == 0 and 0.2 < tiefe < 0.9:
                        hell -= 0.07                             # Blechstoesse
                    farbe_ = _stufe(_WEISS, max(0.0, min(1.0, hell)), px, py)
            if farbe_ is not None:
                s.set_at((px, py), farbe_)
    # Das Seitenleitwerk, von oben eine Kante auf dem Heck.
    for x in range(-48, -29):
        for y, f in ((-1, _WEISS[8]), (0, _WEISS[5])):
            s.set_at((mx + x, my + y), f)
        if farbe is not None and x < -44:
            s.set_at((mx + x, my - 1), farbe)
    s = _umranden(s, (36, 38, 44))
    if not nach_rechts:
        s = pygame.transform.flip(s, True, False)
    _BOMBE[schluessel] = s
    return s


def _schatten_von(bild: pygame.Surface, deckung: int) -> pygame.Surface:
    schluessel = ("schatten", id(bild), deckung)
    s = _BOMBE.get(schluessel)
    if s is None:
        maske = pygame.mask.from_surface(bild, 40)
        s = maske.to_surface(setcolor=(12, 10, 10, deckung), unsetcolor=(0, 0, 0, 0))
        _BOMBE[schluessel] = s
    return s


def _streifen() -> pygame.Surface:
    """Ein Kondensstreifen, nach links auslaufend: vorn duenn und dicht, hinten
    breit, locker und blass. Einmal gebaut, je Bild nur abgeschnitten."""
    s = _BOMBE.get("streifen")
    if s is not None:
        return s
    lang = int(K.ATOMBOMBER["spur"])
    hoch = 16
    s = pygame.Surface((lang, hoch), pygame.SRCALPHA)
    r = random.Random(231)
    for i in range(lang * 3):
        d = r.random() ** 0.8 * lang                    # Abstand vom Triebwerk
        p = d / lang
        breite = 1.0 + 6.0 * p ** 0.7
        y = hoch / 2.0 + r.gauss(0.0, breite * 0.38)
        deck = 150.0 * (1.0 - p) ** 1.4 * min(1.0, d / 14.0)
        if deck < 6:
            continue
        ton = 226 + r.randint(0, 22)
        k = 1 if p < 0.25 else r.choice((1, 2, 2))
        s.fill((ton, ton, min(255, ton + 6), int(deck)), (int(lang - 1 - d), int(y), k, 1))
    _BOMBE["streifen"] = s
    return s


# ══════════════════════════════════════════════════════════════════
# Zeichnen (schlaege.zeichnen, bei Gastgeber und Gast)
# ══════════════════════════════════════════════════════════════════

def vorbauen() -> None:
    bombe_bild()
    bomber_bild(True)
    bomber_bild(False)
    _streifen()


def zeichnen(ziel, a, alter: float, ecke, zeit: float) -> None:
    """Erst die Bombe, dann der Bomber: gleich nach dem Ausklinken haengt sie
    noch unter ihm, und von oben verdeckt er sie."""
    _bombe_zeichnen(ziel, a, alter, ecke, zeit)
    _bomber_zeichnen(ziel, a, alter, ecke, zeit)


def _bomber_zeichnen(ziel, a, alter: float, ecke, zeit: float) -> None:
    breite, hoehe = ziel.get_size()
    r = richtung(a)
    b = bomber(a, alter)
    if b is not None:
        x, y, z = b[0] - ecke.x, b[1] - ecke.y, b[2]
        if -400 < x < breite + 400 and -200 < y - z < hoehe + 200:
            farbe = K.C_TEAM_ORANGE if a.team == 0 else K.C_TEAM_BLAU if a.team == 1 else (170, 40, 34)
            bild = bomber_bild(r > 0, farbe)
            # Der Schatten am Boden, nach unten rechts.
            schatten = _schatten_von(bild, 70)
            ziel.blit(schatten, schatten.get_rect(center=(int(x + z * 0.22), int(y + z * 0.10))))
            # Die Kondensstreifen hinter den Triebwerken: so lang, wie er schon fliegt.
            streifen = _streifen()
            geflogen = min(streifen.get_width(), max(0.0, K.ATOMBOMBER["zu_sehen"] - (a.pos.x - b[0]) * r))
            if geflogen > 4:
                teil = streifen.subsurface((int(streifen.get_width() - geflogen), 0,
                                            int(geflogen), streifen.get_height()))
                if r < 0:
                    teil = pygame.transform.flip(teil, True, False)
                for ty in _TRIEBWERKE:
                    # Ab der Duese: Hinterende der Gondel (wie in _triebwerk), 4 px dahinter.
                    hinten = _fluegel(ty)[1] + 9.0 - 18.0 - 4.0
                    for seite in (-1.0, 1.0):
                        sx = x + r * hinten
                        sy = y - z + ty * seite
                        if r > 0:
                            ziel.blit(teil, (int(sx - geflogen), int(sy - teil.get_height() / 2)))
                        else:
                            ziel.blit(teil, (int(sx), int(sy - teil.get_height() / 2)))
            ziel.blit(bild, bild.get_rect(center=(int(x), int(y - z))))
            # Positionslichter an den Fluegelspitzen, rot links, gruen rechts.
            if int(zeit * 1.6) % 2 == 0:
                spitze_x = x - r * 32.0
                links = (int(spitze_x), int(y - z - 58 * r))
                rechts = (int(spitze_x), int(y - z + 58 * r))
                ziel.fill((255, 70, 60), (links[0] - 1, links[1], 2, 2))
                ziel.fill((90, 255, 120), (rechts[0] - 1, rechts[1], 2, 2))


def _bombe_zeichnen(ziel, a, alter: float, ecke, zeit: float) -> None:
    breite, hoehe = ziel.get_size()
    f = bombe(a, alter)
    if f is None:
        return
    bx, by, bz, schirm, pendel, tau = f
    x, y = bx - ecke.x, by - ecke.y
    if not (-200 < x < breite + 200 and -200 < y - bz < hoehe + 200):
        return
    bild = bombe_bild()
    # Ihr Schatten: hoch oben weit und blass, unten scharf und dunkel.
    nah = 1.0 - min(1.0, bz / max(1.0, K.ATOMBOMBER["hoehe"]))
    sw = int(18 + 36 * schirm * (1.0 - 0.4 * nah))
    sh = max(4, int(sw * 0.42))
    schatten = pygame.Surface((sw, sh), pygame.SRCALPHA)
    pygame.draw.ellipse(schatten, (12, 10, 10, int(40 + 90 * nah)), schatten.get_rect())
    ziel.blit(schatten, schatten.get_rect(center=(int(x + bz * 0.22), int(y + bz * 0.10))))
    unten = (int(x + pendel), int(y - bz))                 # die Spitze
    bombe_rect = bild.get_rect(midbottom=unten)
    oese = (bombe_rect.centerx, bombe_rect.top + 1)
    if schirm <= 0.0:
        # Im freien Fall flattert oben nur der Hilfsschirm.
        for i in range(4):
            w = math.sin(zeit * 31.0 + i * 1.3) * (1.0 + i)
            a_ = (int(oese[0] + w), oese[1] - 4 - i * 4)
            ziel.fill((236, 132, 60) if i % 2 == 0 else (236, 230, 216), (a_[0] - 1, a_[1], 3, 4))
    else:
        voll = schirm
        # Beim Aufgehen schiesst die Kappe ueber und faellt etwas zurueck.
        auf = 1.0 + 0.18 * math.sin(math.pi * min(1.0, voll * 1.25)) * (1.0 - voll)
        atmet = 1.0 + 0.035 * math.sin(tau * 5.1)
        kw = int(64 * (0.25 + 0.75 * voll) * auf * atmet)
        kh = int(26 * (0.45 + 0.55 * voll) / atmet)
        leinen = 22 + 16 * voll
        kappe = schirm_bild(kw, kh)
        mitte_x = oese[0] - pendel * 1.6
        kr = kappe.get_rect(midbottom=(int(mitte_x), int(oese[1] - leinen)))
        # Die Leinen vom Saum zur Oese, auf der Schattenseite dunkler.
        for i in range(9):
            u = i / 8.0
            sx = kr.left + 2 + u * (kr.width - 4)
            farbe = (206, 200, 184) if u < 0.5 else (150, 146, 134)
            pygame.draw.line(ziel, farbe, (int(sx), kr.bottom - 3), oese)
        ziel.blit(kappe, kr)
    ziel.blit(bild, bombe_rect)
