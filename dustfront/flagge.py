"""
DUSTFRONT - Die grosse Flagge der Schlussszene (seit 0.34.258)
==============================================================

Gewuenscht: die Flagge im Siegesclip "komplett neu, dass sie auch wirklich gut
aussieht und zum Stil passt". Vorher war es ein einfarbiges Vieleck mit
dunklen Streifen. Jetzt ist es ein Stueck Zeltbahn: gewebt, gesaeumt, geflickt,
am Ende ausgefranst, mit dem Logo der Mannschaft (logos.py), an einem Mast aus
Rohrstuecken zwischen Sandsaecken.

Das Tuch wird einmal flach gemalt (`tuch`). Je Bild kommt nur dazu, was der
Wind tut: die Falten wandern als Bild aus Licht und Schatten darueber, dann
rutscht jede Pixelspalte um die Hoehe der Welle. Das kostet je Bild rund eine
Millisekunde, ohne numpy.

Gemalt ist alles fuer Zoom 0.5 (ein Weltpixel = zwei Bildpixel). Bei anderem
Zoom wird das fertige Bild vergroessert oder verkleinert.
"""

from __future__ import annotations

import math
import random

import pygame

from . import logos

BREIT, HOCH = 162, 100                   # das Tuch
MAST = 184                               # der Mast ueber dem Boden
WELLE = 78                               # Laenge einer Falte
RAND = 34                                # Platz fuer den Ausschlag, oben und unten
BILD = (260, 330)                        # das ganze Bild ...
FUSS = (52, 262)                         # ... und wo darin der Mast im Boden steckt

# Grundton, dunkler Besatz, heller Faden
TUCH = {0: ((196, 84, 32), (112, 40, 18), (238, 168, 96)),
        1: ((44, 98, 178), (20, 44, 92), (138, 184, 232)),
        -1: ((184, 164, 120), (106, 86, 58), (226, 210, 170))}
FALTEN = (0.52, 0.66, 0.82, 0.94, 1.0)   # Stufen statt Verlauf: Pixelstil

_TUCH: dict = {}
_LICHT: dict = {}
_MAST: dict = {}


def _heller(farbe, d) -> tuple:
    return tuple(max(0, min(255, int(c + d))) for c in farbe[:3])


def tuch(team: int) -> pygame.Surface:
    """Das Tuch, flach und glatt. Der Mast ist links."""
    team = team if team in (0, 1) else -1
    if team in _TUCH:
        return _TUCH[team]
    r = random.Random(11 + team)
    grund, dunkel, faden = TUCH[team]
    s = pygame.Surface((BREIT, HOCH), pygame.SRCALPHA)
    s.fill(grund)
    if team == 0:                        # ROT: zwei schraege Balken am freien Ende
        for x in (118, 142):
            pygame.draw.polygon(s, dunkel, [(x + 14, 0), (x + 27, 0), (x + 1, HOCH), (x - 12, HOCH)])
    elif team == 1:                      # BLAU: ein Balken oben, einer unten
        for y in (9, HOCH - 17):
            s.fill(dunkel, (0, y, BREIT, 8))
            s.fill(faden, (0, y + (10 if y < 50 else -3), BREIT, 1))
    else:                                # FREI: aus Resten zusammengenaeht
        for farbe, rahmen in (((160, 140, 98), (0, 0, 62, 44)), ((198, 180, 140), (104, 0, 58, 38)),
                              ((150, 112, 72), (118, 60, 44, 40)), ((172, 156, 118), (0, 66, 50, 34))):
            s.fill(farbe, rahmen)
            _naht(s, rahmen, _heller(farbe, -46))
    # Flicken aus fremdem Stoff, mit groben Stichen.
    for x, y, b, h in {0: ((20, 72, 20, 16), (128, 12, 15, 17)), 1: ((126, 62, 22, 15), (22, 24, 13, 13)),
                       -1: ((22, 14, 17, 14),)}[team]:
        ton = _heller(grund, -34 if team else -46)
        s.fill(ton, (x, y, b, h))
        for i in range(0, b, 4):
            s.fill(faden, (x + i, y - 1, 1, 3))
            s.fill(faden, (x + i, y + h - 2, 1, 3))
        for i in range(2, h, 4):
            s.fill(faden, (x - 1, y + i, 3, 1))
            s.fill(faden, (x + b - 2, y + i, 3, 1))
    # Das Logo, aufgemalt: hier und da ist die Farbe ab.
    zeichen = logos.bild(logos.fuer_team(team), 80, logos.farben_fuer(team)).copy()
    for _ in range(90):
        zeichen.fill((0, 0, 0, 0), (r.randrange(80), r.randrange(80), r.choice((1, 1, 2)), 1))
    s.blit(zeichen, (34, 10))
    # Gewebe, Staub und Flecken.
    for _ in range(9):
        x, y, g = r.randrange(BREIT), r.randrange(HOCH), r.randrange(6, 17)
        fleck = pygame.Surface((2 * g, 2 * g), pygame.SRCALPHA)
        pygame.draw.ellipse(fleck, (30, 18, 10, 20), (0, g // 2, 2 * g, g))
        pygame.draw.ellipse(fleck, (30, 18, 10, 16), (g // 3, g // 3, g, g))
        s.blit(fleck, (x - g, y - g))
    for y in range(HOCH):
        for x in range(BREIT):
            d = (4 if (x + y) % 2 else -4) + r.randint(-5, 5)
            if y > HOCH - 22:
                d -= (y - HOCH + 22) // 2                    # unten haengt der Dreck
            s.set_at((x, y), _heller(s.get_at((x, y)), d))
    # Saum oben und unten, am Mast ein festes Band mit Oesen.
    for y in (0, HOCH - 3):
        s.fill(_heller(grund, -30), (0, y, BREIT, 3))
    for x in range(8, BREIT, 5):
        s.fill(faden, (x, 3, 2, 1))
        s.fill(faden, (x, HOCH - 4, 2, 1))
    s.fill(dunkel, (0, 0, 8, HOCH))
    s.fill(_heller(dunkel, 26), (7, 0, 1, HOCH))
    for y in (5, HOCH // 2, HOCH - 6):
        pygame.draw.circle(s, (206, 178, 110), (4, y), 2)
        s.fill((30, 20, 14), (4, y, 1, 1))
    # Ein paar Loecher, und das freie Ende ist ausgefranst.
    for x, y, g in {0: ((132, 78, 3), (150, 40, 2)), 1: ((136, 40, 3), (121, 87, 2)), -1: ((110, 48, 3), (142, 20, 2))}[team]:
        pygame.draw.circle(s, (34, 20, 12), (x, y), g + 1)
        pygame.draw.circle(s, (0, 0, 0, 0), (x, y), g)
    tief = 5.0
    for y in range(HOCH):
        tief = max(1.0, min(11.0, tief + r.uniform(-2.2, 2.2)))
        riss = 15 * max(0.0, 1.0 - abs(y - 66) / 6.0) + 9 * max(0.0, 1.0 - abs(y - 27) / 4.0)
        n = int(tief * (1.0 if y % 3 else 0.4) + riss)
        s.fill((0, 0, 0, 0), (BREIT - n, y, n, 1))
    _TUCH[team] = s
    return s


def _naht(s, rahmen, farbe) -> None:
    x, y, b, h = rahmen
    for i in range(0, b, 4):
        s.fill(farbe, (x + i, y, 2, 1))
        s.fill(farbe, (x + i, y + h - 1, 2, 1))
    for i in range(0, h, 4):
        s.fill(farbe, (x, y + i, 1, 2))
        s.fill(farbe, (x + b - 1, y + i, 1, 2))


def _schraeg(y: float) -> float:
    """Die Falten laufen schraeg vom oberen Ring weg, unten hinken sie nach."""
    return y * 0.24 + 4.0 * math.sin(y * 0.055)


def _licht() -> tuple:
    """(Schatten, Glanz) der Falten: eine Welle breiter als das Tuch, damit
    man sie durchschieben kann. In Stufen, die Grenzen gerastert."""
    if not _LICHT:
        b = BREIT + WELLE
        schatten = pygame.Surface((b, HOCH))
        glanz = pygame.Surface((b, HOCH))
        glanz.fill((0, 0, 0))
        n = len(FALTEN)
        for y in range(HOCH):
            for x in range(WELLE):
                w = math.tau * (x - _schraeg(y)) / WELLE
                h = 0.5 + 0.40 * math.cos(w) + 0.14 * math.sin(2 * w + y * 0.03)
                h = max(0.0, min(0.999, h)) * n + (0.22 if (x + y) % 2 else -0.22)
                stufe = max(0, min(n - 1, int(h)))
                f = FALTEN[stufe]
                # Schatten kippt ins Kalte, wie ueberall am Abend.
                ton = (int(255 * f), int(255 * (f * 0.97 + 0.01)), int(255 * min(1.0, f * 0.92 + 0.08)))
                hell = (30, 24, 15) if h > n - 0.75 else (0, 0, 0)
                for xx in range(x, b, WELLE):
                    schatten.set_at((xx, y), ton)
                    glanz.set_at((xx, y), hell)
        _LICHT["bild"] = (schatten, glanz)
    return _LICHT["bild"]


def _mast_bild() -> tuple:
    """(Mast, Sandsaecke): der Mast aus drei Rohren, oben eine Patronenhuelse."""
    if _MAST:
        return _MAST["bild"]
    r = random.Random(5)
    x, unten = FUSS
    s = pygame.Surface(BILD, pygame.SRCALPHA)
    oben = unten - MAST
    toene = ((66, 60, 56), (168, 160, 148), (128, 120, 110), (84, 76, 70))
    for i, ton in enumerate(toene):
        s.fill(ton, (x - 2 + i, oben, 1, MAST))
    for _ in range(70):                                     # Rost
        s.fill(r.choice(((134, 70, 36), (104, 54, 30), (92, 84, 78))),
               (x - 2 + r.randrange(4), oben + r.randrange(MAST), 1, r.randint(1, 4)))
    for y in (oben + 58, oben + 122):                       # Muffen
        s.fill((44, 38, 35), (x - 4, y - 1, 8, 9))
        s.fill((122, 112, 102), (x - 3, y, 6, 7))
        s.fill((176, 166, 152), (x - 2, y, 1, 7))
        s.fill((74, 66, 60), (x + 2, y, 1, 7))
    pygame.draw.polygon(s, (52, 32, 14), [(x - 4, oben + 2), (x - 4, oben - 10), (x, oben - 18), (x + 3, oben - 10), (x + 3, oben + 2)])
    pygame.draw.polygon(s, (214, 160, 70), [(x - 3, oben + 1), (x - 3, oben - 9), (x, oben - 16), (x + 2, oben - 9), (x + 2, oben + 1)])
    s.fill((252, 220, 140), (x - 2, oben - 9, 1, 9))
    s.fill((150, 98, 40), (x + 1, oben - 9, 1, 10))
    # Sandsaecke: hinten zwei, vorn drei, einer obendrauf.
    saecke = pygame.Surface(BILD, pygame.SRCALPHA)
    schatten = pygame.Surface(BILD, pygame.SRCALPHA)
    pygame.draw.ellipse(schatten, (12, 8, 5, 110), (x - 36, unten - 6, 84, 24))
    saecke.blit(schatten, (0, 0))
    for sx, sy in ((-25, -8), (5, -9), (-37, 1), (-12, 3), (13, 1), (-23, -17), (1, -18)):
        _sack(saecke, x + sx, unten + sy, r)
    _MAST["bild"] = (s, saecke)
    return _MAST["bild"]


def _sack(s, x: int, y: int, r) -> None:
    g = r.randint(-10, 8)
    rahmen = pygame.Rect(x, y, 26, 13)
    pygame.draw.rect(s, (40, 29, 20), rahmen, border_radius=5)
    pygame.draw.rect(s, _heller((134, 112, 78), g), rahmen.inflate(-2, -2), border_radius=5)
    pygame.draw.rect(s, _heller((166, 142, 102), g), (x + 4, y + 2, 17, 3), border_radius=1)
    pygame.draw.rect(s, _heller((98, 80, 54), g), (x + 3, y + 9, 20, 3), border_radius=1)
    s.fill((78, 60, 40), (x + 22, y + 4, 1, 5))
    for _ in range(12):
        s.fill(_heller((134, 112, 78), g + r.choice((-22, 20))), (x + r.randrange(3, 22), y + r.randrange(3, 10), 1, 1))


def wehend(team: int, t: float, wind: float = 1.0) -> pygame.Surface:
    """Das Tuch zur Zeit `t`. wind 0: haengt schlaff am Mast, 1: steht voll im
    Wind. Der Mast ist die linke Kante, die Oberkante liegt auf Hoehe RAND."""
    wind = max(0.0, min(1.0, wind))
    flach = tuch(team).copy()
    schatten, glanz = _licht()
    weg = int(t * 74.0) % WELLE
    ausschnitt = (WELLE - weg, 0, BREIT, HOCH)
    flach.blit(schatten, (0, 0), ausschnitt, special_flags=pygame.BLEND_RGB_MULT)
    flach.blit(glanz, (0, 0), ausschnitt, special_flags=pygame.BLEND_RGB_ADD)
    # Schlaff faltet es sich zusammen: kuerzer, und das freie Ende sackt ab.
    lang = 0.20 + 0.80 * wind
    raus = pygame.Surface((BREIT + 2, HOCH + 2 * RAND + 60), pygame.SRCALPHA)
    breit = max(8, int(BREIT * lang))
    sack = (1.0 - wind) * 44.0
    for x in range(breit):
        a = x / BREIT / lang
        q = min(BREIT - 1, int(x / lang))
        h = (math.sin(math.tau * (q - weg) / WELLE) * 7.5
             + math.sin(math.tau * (q - t * 118.0) / 51.0) * 2.2) * min(1.0, a * 1.7) * (0.25 + 0.75 * wind)
        raus.blit(flach, (x + 1, RAND + int(round(h + sack * a + 5.0 * a * a))), (q, 0, 1, HOCH))
    # Ein dunkler Rand haelt es vor dem Boden zusammen, wie bei allen Figuren.
    maske = pygame.mask.from_surface(raus, 60).to_surface(setcolor=(30, 16, 10), unsetcolor=(0, 0, 0, 0))
    fertig = pygame.Surface(raus.get_size(), pygame.SRCALPHA)
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        fertig.blit(maske, (dx, dy))
    fertig.blit(raus, (0, 0))
    return fertig


def zeichnen(ziel, fuss, zoom: float, team: int, t: float, hoch: float, wind: float, ton=None) -> None:
    """Mast, Flagge, Leine und Schatten. `fuss`: wo der Mast im Boden steckt
    (Bildpunkt), `hoch` 0..1: wie weit die Flagge oben ist."""
    mast, saecke = _mast_bild()
    x, unten = FUSS
    oben = unten - MAST
    lauf = oben + 4 + int((MAST - HOCH - 34) * (1.0 - hoch))      # Oberkante des Tuchs
    stoff = wehend(team, t, wind)
    bild_ = pygame.Surface(BILD, pygame.SRCALPHA)
    # Der Schatten liegt flach auf dem Boden, nach rechts unten.
    dunkel = pygame.mask.from_surface(stoff, 60).to_surface(setcolor=(12, 8, 5, 84), unsetcolor=(0, 0, 0, 0))
    dunkel = pygame.transform.scale(dunkel, (int(stoff.get_width() * 0.86), int(stoff.get_height() * 0.34)))
    s_hoch = unten - lauf - HOCH                                  # Unterkante ueber dem Boden
    pygame.draw.line(bild_, (12, 8, 5, 84), (x, unten), (x + int(MAST * 0.24), unten + int(MAST * 0.20)), 3)
    bild_.blit(dunkel, (x + int(s_hoch * 0.24), unten - 12 + int(s_hoch * 0.10)))
    bild_.blit(mast, (0, 0))
    # Die Leine: vom Mastkopf zum Tuch, unten herum zurueck, sie zittert mit.
    zitter = math.sin(t * 9.0) * 1.4
    pygame.draw.lines(bild_, (196, 178, 140), False,
                      [(x - 3, oben + 1), (x - 5 + zitter, (oben + unten) // 2), (x - 4, unten - 16)], 1)
    bild_.blit(stoff, (x + 1, lauf - RAND))
    for y in (5, HOCH // 2, HOCH - 6):                            # Schellen am Mast
        bild_.fill((46, 36, 28), (x - 3, lauf + y - 1, 7, 3))
        bild_.fill((206, 178, 110), (x - 2, lauf + y, 5, 1))
    bild_.blit(saecke, (0, 0))
    if ton is not None:
        # Nur halb so stark wie auf dem Boden: die Farbe der Seite zaehlt.
        bild_.fill(tuple((255 + c) // 2 for c in ton[:3]) + (255,), special_flags=pygame.BLEND_RGBA_MULT)
    m = 0.5 / max(0.2, zoom)
    if abs(m - 1.0) > 0.01:
        bild_ = pygame.transform.scale(bild_, (int(BILD[0] * m), int(BILD[1] * m)))
    ziel.blit(bild_, (int(fuss[0] - x * m), int(fuss[1] - unten * m)))
