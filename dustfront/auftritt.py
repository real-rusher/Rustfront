"""
DUSTFRONT - Auftritte fuer das Podest (seit 0.34.224)
=====================================================

Was um eine Figur herum passiert, wenn sie nach der Runde auf dem Podest steht
(sequenz_buehne.py) - und in der Vorschau des Demo-Shops (ladenseite.py).

Jeder Auftritt ist eine reine Funktion der Zeit: kein Zustand, kein Schritt,
bei allen Mitspielern dasselbe Bild. `t` in Sekunden, `mitte` der Punkt, auf
dem die Figur steht, `breite` und `hoehe` der Platz, den er haben darf.
"""

from __future__ import annotations

import math
import random

import pygame

BUNT = ((236, 84, 70), (250, 196, 70), (92, 206, 120), (84, 168, 250), (232, 120, 220), (244, 240, 226))
_PUNKTE: dict = {}


def _punkt(ziel, farbe, deck: float, x: float, y: float, b: int, h: int = 0) -> None:
    """Ein kleines Rechteck mit Deckkraft 0..1, in Stufen gemerkt."""
    stufe = max(0, min(8, int(deck * 8 + 0.5)))
    if stufe <= 0:
        return
    h = h or b
    if stufe >= 8:
        ziel.fill(farbe, (int(x), int(y), b, h))
        return
    schluessel = (farbe, stufe, b, h)
    s = _PUNKTE.get(schluessel)
    if s is None:
        if len(_PUNKTE) > 900:
            _PUNKTE.clear()
        s = _PUNKTE[schluessel] = pygame.Surface((b, h), pygame.SRCALPHA)
        s.fill(tuple(farbe) + (stufe * 255 // 8,))
    ziel.blit(s, (int(x), int(y)))


def _wurf(nr: int, saat: int = 0) -> random.Random:
    return random.Random(nr * 7919 + saat * 104729 + 17)


def _konfetti(ziel, x, y, t, b, h) -> None:
    runde, u = divmod(t, 3.0)
    for i in range(70):
        r = _wurf(i, int(runde))
        seite = -1 if i % 2 else 1
        ab = r.uniform(0.0, 0.25)
        s = u - ab
        if s <= 0:
            continue
        vx = -seite * r.uniform(20, 95)
        vy = -r.uniform(90, 190)
        px = x + seite * b * 0.45 + vx * (1.0 - math.exp(-1.6 * s)) / 1.6 + 6 * math.sin(s * 5 + i)
        # Hoch geschossen, dann mit Luftwiderstand langsam herunter.
        py = y + vy * (1.0 - math.exp(-2.4 * s)) / 2.4 + 34 * s
        if py > y + 8:
            continue
        flach = abs(math.sin(s * r.uniform(6, 11) + i))
        _punkt(ziel, BUNT[i % 6], min(1.0, (3.0 - u) * 2), px, py, 2 + i % 2, 1 + int(2 * flach))


def _feuerwerk(ziel, x, y, t, b, h) -> None:
    for spur in range(3):
        nr, u = divmod(t + spur * 0.62, 1.86)
        r = _wurf(int(nr), spur + 3)
        zx = x + r.uniform(-0.42, 0.42) * b
        zy = y - h * r.uniform(0.62, 0.95)
        farbe = BUNT[r.randrange(6)]
        if u < 0.5:
            a = u / 0.5
            py = y + (zy - y) * (1 - (1 - a) ** 2)
            for j in range(5):
                _punkt(ziel, (255, 220, 160), 1.0 - j * 0.2, zx + math.sin(j + u * 20) * 0.6, py + j * 3, 1, 2)
            continue
        a = (u - 0.5) / 1.36
        if a < 0.06:
            pygame.draw.circle(ziel, (255, 250, 236), (int(zx), int(zy)), int(3 + 90 * a))
        for i in range(26):
            w = i * math.tau / 26 + nr
            weit = (h * 0.34) * (1 - (1 - a) ** 3) * (0.55 + 0.45 * ((i * 5) % 3) / 2.0)
            px, py = zx + math.cos(w) * weit, zy + math.sin(w) * weit + 26 * a * a
            _punkt(ziel, farbe if i % 3 else (255, 244, 214), 1.0 - a, px, py, 2 if a < 0.55 else 1)


def _funkenfontaene(ziel, x, y, t, b, h) -> None:
    for seite in (-1, 1):
        fx = x + seite * b * 0.34
        pygame.draw.rect(ziel, (52, 46, 40), (int(fx) - 3, int(y) - 4, 6, 6))
        for i in range(46):
            alter = (t * 1.0 + i / 46.0 * 0.9) % 0.9
            r = _wurf(i + int((t + i / 46.0 * 0.9) / 0.9) * 50, seite + 5)
            vx, vy = r.uniform(-26, 26), -r.uniform(0.75, 1.0) * h * 1.9
            px, py = fx + vx * alter, y - 4 + vy * alter + h * 2.1 * alter * alter
            a = 1.0 - alter / 0.9
            _punkt(ziel, (255, 250, 220) if a > 0.7 else (255, 196, 90) if a > 0.35 else (214, 96, 40),
                   min(1.0, a * 1.6), px, py, 1, 2 if a > 0.5 else 1)


def _rauchzeichen(ziel, x, y, t, b, h) -> None:
    for seite, farbe in ((-1, (226, 98, 47)), (1, (232, 176, 84))):
        for i in range(12):
            alter = (t * 0.45 + i / 12.0) % 1.0
            r = _wurf(i, seite + 9)
            px = x + seite * b * 0.36 + math.sin(alter * 5 + i) * 7 * alter + r.uniform(-3, 3)
            py = y - alter * h * 0.95
            rad = int(3 + alter * 11)
            s = _kreis(farbe, rad, max(0.0, 0.62 * (1.0 - alter)))
            ziel.blit(s, (int(px) - rad, int(py) - rad))


def _kreis(farbe, rad: int, deck: float) -> pygame.Surface:
    stufe = max(0, min(12, int(deck * 12 + 0.5)))
    schluessel = ("k", farbe, rad, stufe)
    s = _PUNKTE.get(schluessel)
    if s is None:
        if len(_PUNKTE) > 900:
            _PUNKTE.clear()
        s = _PUNKTE[schluessel] = pygame.Surface((rad * 2 + 1, rad * 2 + 1), pygame.SRCALPHA)
        pygame.draw.circle(s, tuple(farbe) + (stufe * 255 // 12,), (rad, rad), rad)
        heller = tuple(min(255, c + 26) for c in farbe)
        pygame.draw.circle(s, heller + (stufe * 255 // 12,), (int(rad * 0.75), int(rad * 0.75)), int(rad * 0.55))
    return s


def _blitzlicht(ziel, x, y, t, b, h) -> None:
    # Fotografen im Halbkreis: jeder blitzt in seinem eigenen Takt.
    for i in range(9):
        w = math.pi * (0.06 + 0.88 * i / 8.0)
        px, py = x + math.cos(w) * b * 0.48, y + 10 + math.sin(w) * h * 0.1
        r = _wurf(i, 21)
        takt = r.uniform(0.7, 1.5)
        u = ((t + r.uniform(0, 2)) % takt)
        pygame.draw.rect(ziel, (26, 22, 20), (int(px) - 2, int(py) - 5, 5, 4))
        if u < 0.09:
            a = 1.0 - u / 0.09
            lang = int(5 + 9 * a)
            for dx, dy in ((1, 0), (0, 1)):
                pygame.draw.line(ziel, (255, 255, 246), (px - dx * lang, py - 3 - dy * lang),
                                 (px + dx * lang, py - 3 + dy * lang))
            pygame.draw.circle(ziel, (255, 255, 255), (int(px), int(py) - 3), int(1 + 3 * a))


def _goldschauer(ziel, x, y, t, b, h) -> None:
    for i in range(44):
        r = _wurf(i, 31)
        dauer = r.uniform(0.9, 1.5)
        nr, u = divmod(t + r.uniform(0, 2), dauer)
        q = _wurf(i + int(nr) * 60, 32)
        px = x + q.uniform(-0.5, 0.5) * b
        a = u / dauer
        py = y - h * (1.0 - a * a) + 4
        breit = max(1, int(round(3 * abs(math.sin(u * 9 + i)))))
        pygame.draw.rect(ziel, (120, 82, 22), (int(px) - breit // 2, int(py), breit, 3))
        pygame.draw.rect(ziel, (255, 214, 88), (int(px) - breit // 2, int(py), breit, 2))
        if i % 5 == 0 and a > 0.4:
            _punkt(ziel, (255, 252, 226), 1.0, px, py - 1, 1)


def _huehnerparade(ziel, x, y, t, b, h) -> None:
    from .core import Bilder
    bilder = _BILDER.get("b")
    if bilder is None:
        bilder = _BILDER["b"] = Bilder(None)
    namen = ("tier_huhn", "tier_huhn_weiss", "tier_huhn_schwarz")
    weit = b * 1.15
    for i in range(7):
        r = _wurf(i, 41)
        tempo = 24 + 3 * (i % 3)
        px = x - weit / 2 + ((t * tempo + i * weit / 7.0) % weit)
        py = y + 9 + (i % 3) * 5 - abs(math.sin(t * 9 + i * 1.7)) * 2.4
        rand = min(1.0, (px - x + weit / 2) / 12.0, (x + weit / 2 - px) / 12.0)
        if rand <= 0.1:
            continue
        s = bilder.gedreht(namen[i % 3], 5 * math.sin(t * 9 + i))
        ziel.blit(s, (int(px - s.get_width() / 2), int(py - s.get_height() / 2)))
        if r.random() < 0.6:                                   # eine Feder
            u = (t * 0.6 + i * 0.37) % 1.0
            _punkt(ziel, (238, 232, 220), 1.0 - u, px - 6 - 8 * u, py - 6 - 12 * u + 5 * math.sin(u * 9), 2, 1)


_BILDER: dict = {}


def _seifenblasen(ziel, x, y, t, b, h) -> None:
    for i in range(26):
        r = _wurf(i, 51)
        dauer = r.uniform(2.2, 4.0)
        u = ((t + r.uniform(0, 4)) % dauer) / dauer
        px = x + r.uniform(-0.46, 0.46) * b + math.sin(u * 7 + i) * 5
        py = y - u * h * 1.05 + 4
        rad = r.choice((2, 3, 3, 4, 5))
        if u > 0.95:                                           # geplatzt
            for w in range(0, 360, 60):
                _punkt(ziel, (226, 246, 255), 0.8, px + math.cos(w) * rad * 1.5, py + math.sin(w) * rad * 1.5, 1)
            continue
        farbe = ((170, 226, 246), (226, 190, 250), (196, 246, 220))[i % 3]
        pygame.draw.circle(ziel, farbe, (int(px), int(py)), rad, 1)
        ziel.fill((255, 255, 255), (int(px) - rad // 2, int(py) - rad // 2, 1, 1))


_ARTEN = {"konfetti": _konfetti, "feuerwerk": _feuerwerk, "funkenfontaene": _funkenfontaene,
          "rauchzeichen": _rauchzeichen, "blitzlicht": _blitzlicht, "goldschauer": _goldschauer,
          "huehnerparade": _huehnerparade, "seifenblasen": _seifenblasen}


def zeichnen(ziel, art: str, mitte, t: float, breite: float = 170.0, hoehe: float = 110.0) -> bool:
    """Einen Auftritt zeichnen. Gibt False zurueck, wenn es ihn nicht gibt."""
    f = _ARTEN.get(art)
    if f is None:
        return False
    f(ziel, float(mitte[0]), float(mitte[1]), max(0.0, float(t)), float(breite), float(hoehe))
    return True
