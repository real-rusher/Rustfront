"""
DUSTFRONT - Das Siegerpodest als Bild mit Hoehe (seit 0.34.228)
===============================================================

Gewuenscht: "Das Siegerpodest sieht nicht 3D aus". Vorher waren es drei flache
Betonplatten auf dem Boden. Jetzt sind es Quader: eine Buehne, darauf drei
Bloecke mit Deckflaeche und Front, Stufen an beiden Seiten, ein Teppich davor.

Gerechnet wird mit drei Achsen: x nach rechts, y auf dem Boden zum Betrachter
hin, z nach oben. Im Bild liegt ein Punkt bei (x, y - z), leicht verjuengt: was
hoeher liegt, ist naeher am Auge und groesser, was weiter hinten liegt, kleiner.
Darum laufen die senkrechten Kanten nach unten ein wenig zusammen.

`bild()` malt alles einmal und merkt es sich, `ort(platz)` sagt, wo man auf
einem Block steht, `weg(platz)` wie man ueber die Stufen hinaufkommt - alles als
Versatz zur Mitte des Podests in Weltpixeln.
"""

from __future__ import annotations

import math
import random

import pygame

from .font import SCHRIFT

# Je Platz: x von, x bis, y von, y bis, Hoehe ueber der Buehne.
BUEHNE = 7.0
BLOCK = ((-41.0, 41.0, -24.0, 20.0, 47.0), (-119.0, -43.0, -20.0, 20.0, 32.0), (43.0, 119.0, -20.0, 20.0, 21.0))
# Stufen neben Platz 2 (links) und Platz 3 (rechts): x von, x bis, Hoehe.
STUFEN = ((-133.0, -119.0, 21.0), (-147.0, -133.0, 11.0), (119.0, 133.0, 11.0))

_ZAHL = ((250, 206, 96), (206, 214, 222), (222, 150, 98))
_ZAHL_DK = ((120, 82, 26), (92, 98, 106), (110, 62, 34))
_BETON = ((186, 176, 158), (126, 116, 104), (84, 76, 70))          # Deck, Front, Seite
_STAHL = ((146, 142, 138), (92, 88, 86), (60, 56, 56))
_HOLZ = ((132, 104, 74), (92, 70, 48), (64, 48, 34))
_TEPPICH = ((150, 44, 36), (108, 28, 26), (190, 74, 56))

BREITE, HOEHE = 400, 330
MITTE = (200, 118)                       # wo im Bild der Punkt (0, 0, 0) liegt

_BILD: dict = {}


def _p(x: float, y: float, z: float) -> tuple:
    k = 1.0 + z * 0.0011 + y * 0.0006
    return (MITTE[0] + x * k, MITTE[1] + y - z)


def _heller(farbe, d: float) -> tuple:
    return tuple(max(0, min(255, int(c + d))) for c in farbe[:3])


def _flaeche(s, punkte, farbe, rnd, koernung: float = 9.0, dichte: float = 0.10) -> None:
    """Ein Vieleck mit Koernung: kleine hellere und dunklere Stellen."""
    pygame.draw.polygon(s, farbe, punkte)
    xs, ys = [p[0] for p in punkte], [p[1] for p in punkte]
    rahmen = pygame.Rect(int(min(xs)), int(min(ys)), max(1, int(max(xs) - min(xs))), max(1, int(max(ys) - min(ys))))
    maske = pygame.Surface(rahmen.size, pygame.SRCALPHA)
    pygame.draw.polygon(maske, (255, 255, 255), [(x - rahmen.x, y - rahmen.y) for x, y in punkte])
    for _ in range(int(rahmen.w * rahmen.h * dichte)):
        x, y = rnd.randrange(rahmen.w), rnd.randrange(rahmen.h)
        if maske.get_at((x, y))[3]:
            s.fill(_heller(farbe, rnd.uniform(-koernung, koernung)),
                   (rahmen.x + x, rahmen.y + y, rnd.choice((1, 1, 2, 3)), 1))


def _quader(s, x0, x1, y0, y1, z0, z1, toene, rnd, kante: bool = True) -> None:
    """Deckflaeche und Front eines Quaders; die Seiten sieht man nur schmal."""
    deck = [_p(x0, y0, z1), _p(x1, y0, z1), _p(x1, y1, z1), _p(x0, y1, z1)]
    front = [_p(x0, y1, z1), _p(x1, y1, z1), _p(x1, y1, z0), _p(x0, y1, z0)]
    # Die Front in Baendern: oben faengt sie noch Licht, unten steht sie im Dunkeln.
    n = max(2, int((z1 - z0) / 5))
    for i in range(n):
        a, b = i / n, (i + 1) / n
        za, zb = z1 + (z0 - z1) * a, z1 + (z0 - z1) * b
        _flaeche(s, [_p(x0, y1, za), _p(x1, y1, za), _p(x1, y1, zb), _p(x0, y1, zb)],
                 _heller(toene[1], 12 - 40 * a), rnd, 8.0, 0.12)
    _flaeche(s, deck, toene[0], rnd, 10.0, 0.10)
    if kante:
        pygame.draw.line(s, _heller(toene[0], 44), deck[3], deck[2], 1)       # vordere Oberkante im Licht
        pygame.draw.line(s, _heller(toene[0], 20), deck[0], deck[3], 1)
        pygame.draw.line(s, _heller(toene[0], -34), deck[1], deck[2], 1)
        pygame.draw.line(s, _heller(toene[0], -20), deck[0], deck[1], 1)
    pygame.draw.line(s, _heller(toene[1], 14), front[0], front[3], 1)
    pygame.draw.line(s, _heller(toene[2], -26), front[1], front[2], 1)
    pygame.draw.line(s, (26, 21, 19), front[3], front[2], 1)


def _schatten(s, punkte, deck: int) -> None:
    f = pygame.Surface(s.get_size(), pygame.SRCALPHA)
    pygame.draw.polygon(f, (8, 5, 4, deck), punkte)
    s.blit(f, (0, 0))


def _verlauf(s, x0, x1, y0, y1, z, richtung: int, stark: int, weit: float) -> None:
    """Schatten, den ein hoeherer Nachbar auf eine Deckflaeche wirft: am Fuss
    der Wand dunkel, nach aussen heller. richtung 1: die Wand steht links."""
    n = int(weit)
    f = pygame.Surface(s.get_size(), pygame.SRCALPHA)
    for i in range(n):
        x = x0 + i if richtung > 0 else x1 - i
        pygame.draw.line(f, (10, 7, 6, int(stark * (1.0 - i / n))), _p(x, y0, z), _p(x, y1, z), 2)
    s.blit(f, (0, 0))


RAMPE_FUSS = 92.0                        # so weit vorn beginnt die Rampe (y)
RAMPE_DECK = (-66.0, 16.0, 50.0)         # Plattform: y von, y bis, Hoehe


def _rampe(s, r) -> None:
    """Statt Block 1 (Szene VORFAHRT): eine Stahlrampe ueber die Buehne hinweg
    auf eine Plattform, auf der ein Panzer Platz hat - hoeher als Platz 2."""
    y0, y1, h = RAMPE_DECK
    # Schatten rechts neben Rampe und Plattform.
    _schatten(s, [_p(40, y1, BUEHNE), _p(60, y1 + 14, BUEHNE), _p(52, RAMPE_FUSS + 6, 0), _p(42, RAMPE_FUSS, 0)], 100)
    n = 22
    # Seitenwangen, etwas breiter als die Fahrbahn.
    for vz in (-1, 1):
        _flaeche(s, [_p(vz * 41, y1, h), _p(vz * 45, y1, h - 3), _p(vz * 48, RAMPE_FUSS, 0), _p(vz * 43, RAMPE_FUSS, 0)],
                 _STAHL[2] if vz > 0 else _STAHL[1], r, 6, 0.1)
    # Die Fahrbahn, nach unten dunkler, mit Querrippen fuer die Ketten.
    for i in range(n):
        a, b = i / n, (i + 1) / n
        ya, yb = y1 + (RAMPE_FUSS - y1) * a, y1 + (RAMPE_FUSS - y1) * b
        za, zb = h * (1 - a), h * (1 - b)
        wa, wb = 41 + 2 * a, 41 + 2 * b
        _flaeche(s, [_p(-wa, ya, za), _p(wa, ya, za), _p(wb, yb, zb), _p(-wb, yb, zb)],
                 _heller(_STAHL[0], -6 - 34 * a), r, 9, 0.16)
        pygame.draw.line(s, _heller(_STAHL[0], 30 - 26 * a), _p(-wa + 3, ya, za), _p(wa - 3, ya, za), 1)
        q0, q1 = _p(-wa + 3, ya, za), _p(wa - 3, ya, za)
        pygame.draw.line(s, _heller(_STAHL[1], -8 - 20 * a), (q0[0], q0[1] + 1), (q1[0], q1[1] + 1), 1)
    # Die goldene 1 auf der Fahrbahn, von den Ketten schon etwas abgefahren.
    q = _p(0, (y1 + RAMPE_FUSS) / 2, h / 2)
    SCHRIFT.zeichnen(s, "1", int(q[0]) + 1, int(q[1]) - 13, _ZAHL_DK[0], 4, ausrichtung="mitte", schatten=None)
    SCHRIFT.zeichnen(s, "1", int(q[0]), int(q[1]) - 14, _ZAHL[0], 4, ausrichtung="mitte", schatten=None)
    # Die Plattform oben: Riffelblech, Warnkante, Gelaender hinten.
    _flaeche(s, [_p(-41, y0, h), _p(41, y0, h), _p(41, y1, h), _p(-41, y1, h)], _STAHL[0], r, 9, 0.12)
    for iy in range(14):
        for ix in range(13):
            q = _p(-37 + ix * 6 + (iy % 2) * 2, y0 + 4 + iy * 6, h)
            if y0 + 4 + iy * 6 < y1 - 3:
                s.fill(_heller(_STAHL[0], 24), (int(q[0]), int(q[1]), 2, 1))
    for x in range(-41, 41, 8):
        ton = (206, 162, 58) if ((x + 41) // 8) % 2 else (40, 34, 30)
        pygame.draw.line(s, ton, _p(x, y0 + 1, h), _p(x + 8, y0 + 1, h), 2)
    for vz in (-1, 1):
        pygame.draw.line(s, _heller(_STAHL[0], 40 if vz < 0 else -40), _p(vz * 41, y0, h), _p(vz * 41, y1, h), 1)
    pygame.draw.line(s, (222, 218, 210), _p(-41, y1, h), _p(41, y1, h), 1)


def _malen(ohne_ersten: bool = False) -> pygame.Surface:
    r = random.Random(1912)
    s = pygame.Surface((BREITE, HOEHE), pygame.SRCALPHA)
    bz = BUEHNE
    # ── Der Schatten der ganzen Buehne am Boden ──
    _schatten(s, [_p(-172, 40, 0), _p(176, 40, 0), _p(182, 52, 0), _p(-158, 52, 0)], 90)
    _schatten(s, [_p(168, -40, 0), _p(184, -28, 0), _p(184, 52, 0), _p(168, 42, 0)], 90)
    # ── Der Teppich: vom Rand der Buehne nach vorn, ausgefranst ──
    lang = 0 if ohne_ersten else 176
    for i in range(lang):
        y = 44 + i
        ton = _TEPPICH[0] if (i // 9) % 2 else _heller(_TEPPICH[0], -8)
        wackel = math.sin(i * 0.05) * 1.6
        a, b = _p(-23 + wackel, y, 0), _p(23 + wackel, y, 0)
        pygame.draw.line(s, ton, a, b, 1)
        pygame.draw.line(s, _TEPPICH[2], (a[0] + 2, a[1]), (a[0] + 3, a[1]), 1)
        pygame.draw.line(s, _TEPPICH[2], (b[0] - 3, b[1]), (b[0] - 2, b[1]), 1)
        s.fill(_TEPPICH[1], (int(b[0]), int(b[1]), 1, 1))
        if i < 8:
            f = pygame.Surface((60, 1), pygame.SRCALPHA)
            f.fill((0, 0, 0, 120 - 14 * i))
            s.blit(f, (int(a[0]) - 2, int(a[1])))
    for _ in range(3 * lang):
        x, y = r.uniform(-22, 22), r.uniform(46, 44 + lang)
        q = _p(x, y, 0)
        s.fill(r.choice((_TEPPICH[1], _heller(_TEPPICH[0], 12), (150, 118, 84), (128, 98, 70))),
               (int(q[0]), int(q[1]), r.choice((1, 1, 2)), 1))
    for i in range(16 if lang else 0):
        q = _p(-22 + i * 3, 44 + lang, 0)
        s.fill(_TEPPICH[0], (int(q[0]), int(q[1]), 1, 2 + i % 3))
    # ── Die Buehne: Bretter auf einem Stahlrahmen ──
    _quader(s, -170, 170, -42, 42, 0, bz, _HOLZ, r)
    for i in range(1, 12):
        y = -42 + i * 7
        pygame.draw.line(s, _heller(_HOLZ[0], -30), _p(-170, y, bz), _p(170, y, bz), 1)
    for _ in range(60):
        x, i = r.uniform(-160, 160), r.randrange(12)
        pygame.draw.line(s, _heller(_HOLZ[0], -34), _p(x, -42 + i * 7, bz), _p(x, -36 + i * 7, bz), 1)
    # Warnstreifen an der Vorderkante, abgewetzt.
    for i in range(-170, 170, 10):
        ton = (206, 162, 58) if (i // 10) % 2 else (40, 34, 30)
        for q in range(10):
            if r.random() < 0.86:
                a = _p(i + q, 42, bz - 1)
                s.fill(ton, (int(a[0]), int(a[1]), 1, 5))
    # Der Teppich laeuft ueber die Buehne bis vor Platz 1.
    if not ohne_ersten:
        _flaeche(s, [_p(-23, 20, bz), _p(23, 20, bz), _p(23, 42, bz), _p(-23, 42, bz)], _TEPPICH[0], r, 9, 0.12)
        _flaeche(s, [_p(-23, 42, bz), _p(23, 42, bz), _p(23, 42, 0), _p(-23, 42, 0)], _TEPPICH[1], r, 7, 0.12)
    for x in (() if ohne_ersten else (-21, 20)):
        pygame.draw.line(s, _TEPPICH[2], _p(x, 20, bz), _p(x, 42, bz), 1)
        pygame.draw.line(s, _heller(_TEPPICH[2], -40), _p(x, 42, bz), _p(x, 42, 0), 1)
    # ── Schatten der Bloecke auf der Buehne: nach rechts vorn ──
    for x0, x1, y0, y1, h in (BLOCK[1:] if ohne_ersten else BLOCK):
        w = h * 0.34
        _schatten(s, [_p(x0 + 3, y1, bz), _p(x1, y1, bz), _p(x1 + w * 0.5, y1 + w * 0.8, bz),
                      _p(x0 + w * 0.7, y1 + w * 0.8, bz)], 96)
    _schatten(s, [_p(133, -16, bz), _p(140, -10, bz), _p(140, 24, bz), _p(133, 18, bz)], 80)
    # ── Stufen: Stahlkisten mit Riffelblech ──
    for x0, x1, h in STUFEN:
        _quader(s, x0, x1, -16, 16, bz, bz + h, _STAHL, r)
        for i in range(5):
            y = -12 + i * 6
            pygame.draw.line(s, _heller(_STAHL[0], 26), _p(x0 + 3, y, bz + h), _p(x1 - 4, y, bz + h), 1)
    # ── Die Bloecke, hinten nach vorn ist hier links nach rechts egal ──
    for nr in ((1, 2) if ohne_ersten else (1, 2, 0)):
        x0, x1, y0, y1, h = BLOCK[nr]
        z = bz + h
        _quader(s, x0, x1, y0, y1, bz, z, _BETON, r)
        # Plattenfugen auf dem Deck, Kiesnester, ein Riss.
        mx = (x0 + x1) / 2
        ton = _heller(_BETON[0], -26)
        for _ in range(3):
            x, y = r.uniform(x0 + 8, x1 - 12), r.uniform(y0 + 5, y1 - 8)
            q = _p(x, y, z)
            for _ in range(9):
                n = (q[0] + r.uniform(-4, 5), q[1] + r.uniform(-1, 3))
                pygame.draw.line(s, ton, q, n, 1)
                q = n
        # Stahlkante vorn: hell oben, Nieten, darunter Rostfahnen.
        _flaeche(s, [_p(x0, y1, z), _p(x1, y1, z), _p(x1, y1, z - 5), _p(x0, y1, z - 5)], _STAHL[0], r, 9, 0.16)
        pygame.draw.line(s, (222, 218, 210), _p(x0, y1, z), _p(x1, y1, z), 1)
        pygame.draw.line(s, _STAHL[2], _p(x0, y1, z - 5), _p(x1, y1, z - 5), 1)
        for x in range(int(x0) + 5, int(x1) - 2, 12):
            q = _p(x, y1, z - 2.5)
            s.fill((214, 210, 200), (int(q[0]), int(q[1]), 1, 1))
            s.fill((52, 48, 46), (int(q[0]) + 1, int(q[1]) + 1, 1, 1))
            if r.random() < 0.6:
                for i in range(r.randrange(4, 11)):
                    if z - 7 - i > bz + 1:
                        q = _p(x, y1, z - 6 - i)
                        s.fill((126, 74, 44) if i < 5 else (112, 84, 64), (int(q[0]), int(q[1]), 1, 1))
        # Die Zahl, eingelassen: erst der Schatten der Kante, dann das Metall.
        gross = (4, 3, 2)[nr]
        q = _p(mx, y1, z - 5)
        hoch = 7 * gross
        y = int(q[1] + ((h - 5) - hoch) / 2)
        SCHRIFT.zeichnen(s, str(nr + 1), int(q[0]) + 1, y + 1, (34, 28, 25), gross, ausrichtung="mitte", schatten=None)
        SCHRIFT.zeichnen(s, str(nr + 1), int(q[0]) - 1, y - 1, _ZAHL_DK[nr], gross, ausrichtung="mitte", schatten=None)
        SCHRIFT.zeichnen(s, str(nr + 1), int(q[0]), y, _ZAHL[nr], gross, ausrichtung="mitte", schatten=None)
    # ── Was der hohe Block auf die niedrigen wirft ──
    if ohne_ersten:
        _verlauf(s, 43, 119, -20, 20, bz + BLOCK[2][4], 1, 110, 20)
        _rampe(s, r)
        return s
    _verlauf(s, 43, 119, -20, 20, bz + BLOCK[2][4], 1, 120, 26)
    _verlauf(s, -119, -43, -20, 20, bz + BLOCK[1][4], -1, 70, 9)
    return s


def bild(ohne_ersten: bool = False) -> pygame.Surface:
    s = _BILD.get(ohne_ersten)
    if s is None:
        s = _BILD[ohne_ersten] = _malen(ohne_ersten)
    return s


def ort(platz: int) -> tuple:
    """Wo man auf dem Block steht (Versatz zur Mitte, im Bild)."""
    x0, x1, y0, y1, h = BLOCK[platz]
    q = _p((x0 + x1) / 2, (y0 + y1) / 2 - 2, BUEHNE + h)
    return (q[0] - MITTE[0], q[1] - MITTE[1])


def weg(platz: int) -> list:
    """Vom Boden ueber die Stufen hinauf. Platz 1 geht ueber den Block von
    Platz 2 - er muss also vor ihm hinauf."""
    z = BUEHNE
    if platz == 2:
        punkte = [(178, 4, 0), (150, 0, z), (126, 0, z + STUFEN[2][2]), (81, -2, z + BLOCK[2][4])]
    else:
        punkte = [(-178, 4, 0), (-158, 0, z), (-140, 0, z + STUFEN[1][2]), (-126, 0, z + STUFEN[0][2]),
                  (-81, -2, z + BLOCK[1][4])]
        if platz == 0:
            punkte += [(0, -4, z + BLOCK[0][4])]
    raus = []
    for x, y, h in punkte:
        q = _p(x, y, h)
        raus.append((q[0] - MITTE[0], q[1] - MITTE[1]))
    return raus
