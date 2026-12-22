"""
DUSTFRONT - Platzhalter-Grafik
==============================

Jedes Bild, das das Spiel braucht, wird hier im Code gezeichnet. Legt man
spaeter eine Datei `assets/<name>.png` daneben, nimmt die Registratur die
Datei und ruft den Zeichner hier gar nicht erst auf.

Damit Drehen funktioniert, schauen alle Figuren nach rechts (0 Grad) und
sitzen mittig auf einer quadratischen Flaeche.

Massstab: eine Kachel ist 32x32, eine Figur etwa 24x24.
"""

from __future__ import annotations

import math
import random

import pygame

from . import config as K
from .core import platzhalter

T = K.TILE


def _flaeche(w, h) -> pygame.Surface:
    return pygame.Surface((w, h), pygame.SRCALPHA)


def _koerner(surf, farbe, menge, seed):
    r = random.Random(seed)
    w, h = surf.get_size()
    for _ in range(menge):
        surf.set_at((r.randrange(w), r.randrange(h)), farbe)


# ──────────────────────────────── Kacheln

@platzhalter("leer")
def _leer():
    s = _flaeche(T, T)
    s.fill((0, 0, 0, 0))
    return s


def _boden_basis(seed, grund, fuge, platte=True):
    """Bodenplatte. Die Fuge ist bewusst schwach, sonst sieht die Karte aus
    wie Rechenpapier. Die Abwechslung kommt aus Korn und Kleinkram."""
    r = random.Random(seed)
    ton = tuple(max(0, min(255, c + r.randrange(-2, 3))) for c in grund)
    s = _flaeche(T, T)
    s.fill(ton)
    if platte:
        pygame.draw.line(s, fuge, (0, 0), (T - 1, 0))
        pygame.draw.line(s, fuge, (0, 0), (0, T - 1))
        pygame.draw.line(s, (ton[0] + 8, ton[1] + 7, ton[2] + 5), (1, 1), (T - 2, 1))
    for _ in range(r.randrange(2, 5)):
        x, y = r.randrange(2, T - 7), r.randrange(3, T - 3)
        pygame.draw.rect(s, K.C_FUGE, (x, y, r.randrange(3, 7), 1))
    if r.random() < 0.5:                      # Niete
        x, y = r.randrange(4, T - 5), r.randrange(4, T - 5)
        pygame.draw.rect(s, (ton[0] + 16, ton[1] + 13, ton[2] + 9), (x, y, 2, 2))
        pygame.draw.rect(s, K.C_FUGE, (x, y + 2, 2, 1))
    if r.random() < 0.3:                      # groesserer Fleck
        x, y = r.randrange(3, T - 12), r.randrange(3, T - 10)
        pygame.draw.ellipse(s, (ton[0] - 6, ton[1] - 5, ton[2] - 4),
                            (x, y, r.randrange(6, 11), r.randrange(4, 8)))
    _koerner(s, K.C_MUTED_DK, 22, seed)
    _koerner(s, K.C_FUGE, 26, seed + 1)
    _koerner(s, (ton[0] + 14, ton[1] + 12, ton[2] + 9), 10, seed + 2)
    return s


@platzhalter("boden")
def _boden():
    return _boden_basis(11, K.C_BODEN, K.C_FUGE)


@platzhalter("boden_2")
def _boden2():
    return _boden_basis(12, K.C_BODEN, K.C_FUGE)


@platzhalter("boden_3")
def _boden3():
    return _boden_basis(31, K.C_BODEN, K.C_FUGE)


@platzhalter("boden_4")
def _boden4():
    return _boden_basis(47, K.C_BODEN, K.C_FUGE)


# ──────────────────────────────── Wueste
#
# Derselbe Aufbau, anderer Untergrund. Sand hat **keine Fugen** und keine
# Nieten - er hat Korn, Riffel und hier und da einen Stein. Wer die
# Plattenkachel bloss einfaerbt, bekommt eine gelbe Werkhalle und keine
# Wueste; der Unterschied liegt darin, was fehlt.

def _sand_basis(seed):
    r = random.Random(seed)
    # Abweichende Grundtoene pro Variante bildeten ein regelmaessiges
    # Kachelmuster ueber grosse Sandflaechen. Die Varianten unterscheiden
    # sich weiter durch ihre Riffel und Koerner, nicht durch ihre Flaeche.
    ton = K.C_SAND
    s = _flaeche(T, T)
    s.fill(ton)
    # Riffel: flache Wellen, wie der Wind sie zieht.
    #
    # **Kurz und mit Abstand zum Rand.** Es gibt nur vier Bodenbilder, und
    # die wiederholen sich alle paar Kacheln; ein Riffel, der bis an die
    # Kachelkante laeuft, setzt sich beim Nachbarn fort und ergibt eine
    # durchgehende Linie ueber die halbe Karte. Das sah aus wie Dielen,
    # nicht wie Sand. Innerhalb der Kachel kann nichts zusammenwachsen.
    for _ in range(r.randrange(3, 6)):
        y = r.randrange(3, T - 4)
        laenge = r.randrange(T // 5, T // 2)
        x = r.randrange(3, T - laenge - 3)
        pygame.draw.line(s, K.C_SAND_DUNKEL, (x, y), (x + laenge, y))
        pygame.draw.line(s, K.C_SAND_KORN, (x + 1, y - 1), (x + laenge - 1, y - 1))
    _koerner(s, K.C_SAND_KORN, 26, seed + 3)
    _koerner(s, K.C_SAND_DUNKEL, 16, seed + 7)
    if r.random() < 0.45:                     # ein Stein
        x, y = r.randrange(3, T - 6), r.randrange(3, T - 6)
        b, h = r.randrange(2, 4), r.randrange(2, 3)
        pygame.draw.rect(s, (86, 72, 52), (x, y + 1, b, h))
        pygame.draw.rect(s, (132, 114, 84), (x, y, b, 1))
    return s


def _schnee_basis(seed):
    r = random.Random(seed)
    ton = (177, 202, 213)
    s = _flaeche(T, T)
    s.fill(ton)
    for _ in range(5):
        x = r.randrange(2, T - 12)
        y = r.randrange(3, T - 4)
        laenge = r.randrange(5, 14)
        farbe = r.choice(((201, 220, 226), (153, 182, 197), (190, 211, 220)))
        pygame.draw.line(s, farbe, (x, y), (x + laenge, y - 1))
    _koerner(s, (215, 231, 235), 21, seed + 1)
    _koerner(s, (139, 169, 186), 11, seed + 2)
    return s


@platzhalter("schnee")
def _schnee():
    return _schnee_basis(401)


@platzhalter("schnee_2")
def _schnee2():
    return _schnee_basis(409)


@platzhalter("schnee_3")
def _schnee3():
    return _schnee_basis(419)


@platzhalter("schnee_4")
def _schnee4():
    return _schnee_basis(431)


@platzhalter("schnee_fels")
def _schnee_fels():
    s = _flaeche(T, T)
    s.fill((54, 76, 93))
    pygame.draw.rect(s, (107, 137, 154), (0, 0, T, 5))
    pygame.draw.line(s, (160, 193, 205), (2, 1), (T - 3, 1), 1)
    for y, x in ((8, 3), (14, 11), (20, 2), (26, 17)):
        pygame.draw.line(s, (34, 53, 69), (x, y), (T - 4, y - 2), 2)
    _koerner(s, (129, 160, 176), 20, 439)
    return s


@platzhalter("sand")
def _sand():
    return _sand_basis(101)


@platzhalter("sand_2")
def _sand2():
    return _sand_basis(137)


@platzhalter("sand_3")
def _sand3():
    return _sand_basis(211)


@platzhalter("sand_4")
def _sand4():
    return _sand_basis(307)


@platzhalter("sand_wand")
def _sand_wand():
    """Lehm und Fels. Heller als die Blechwand und mit rauem Kopf."""
    s = _flaeche(T, T)
    s.fill(K.C_FELS)
    pygame.draw.rect(s, K.C_FELS_OBEN, (0, 0, T, 6))
    pygame.draw.rect(s, K.C_FELS_KANTE, (0, T - 3, T, 3))
    # Unregelmaessige Lagen statt gerader Bleche: Fels bricht, er wird
    # nicht geschweisst.
    # Auch hier mit Abstand zum Rand: eine Fuge, die bis an die Kante
    # laeuft, zieht sich sonst ueber die ganze Felswand durch.
    r = random.Random(55)
    for y in range(7, T - 4, 5):
        x = r.randrange(2, 8)
        pygame.draw.line(s, K.C_FELS_KANTE, (x, y),
                         (T - 3 - r.randrange(0, 6), y))
    for _ in range(3):
        x, y = r.randrange(1, T - 4), r.randrange(7, T - 6)
        pygame.draw.rect(s, (92, 76, 54), (x, y, r.randrange(2, 5), 2))
    _koerner(s, (84, 68, 48), 26, 23)
    _koerner(s, (162, 140, 104), 12, 24)
    return s


@platzhalter("sand_kiste")
def _sand_kiste():
    """Ein Fass. Im Sand steht kein Frachtkasten, da steht ein Fass -
    und ein Ring aus Fassern ist das Wahrzeichen des offenen Kreises."""
    s = _sand_basis(163)
    pygame.draw.ellipse(s, (20, 15, 10), (4, T - 13, T - 8, 11))   # Schatten
    pygame.draw.rect(s, (74, 62, 44), (5, 4, T - 10, T - 10))
    pygame.draw.rect(s, (118, 96, 60), (6, 5, T - 12, T - 12))
    pygame.draw.rect(s, (156, 128, 82), (7, 6, T - 14, 2))
    for y in (10, 16, 22):
        pygame.draw.line(s, (62, 50, 34), (6, y), (T - 7, y))
    pygame.draw.rect(s, (24, 18, 12), (5, 4, T - 10, T - 10), 1)
    return s


# ──────────────────────────────── Gelaende und Kleinkram (seit 0.34.6)
#
# Fuer STAUBTAL: gewachsener Fels, Brocken, Kakteen, Pisten, Kies,
# Gestruepp, Pflaster und Dielen, dazu Sandsaecke, Holzkisten und Schrott.
# Fuer die stehenden (K.STEHEN) ist das Bild hier die Seitenansicht - der
# Renderer nimmt daraus nur die Farbe der Seiten; was man von oben sieht,
# steht weiter unten bei den Oberseiten. Darum fuellen diese Bilder die
# ganze Kachel mit dem Stoff selbst und nicht mit Sand drumherum: sonst
# waere ein Kaktus an den Seiten sandbraun.
#
# Bodenbilder halten Abstand zum Rand, wie der Sand: was bis an die Kante
# laeuft, setzt sich beim Nachbarn fort und wird zur Linie.

C_FELS_GRUND = (122, 86, 64)      # roter Sandstein, kein Lehm
C_FELS_HELL = (164, 122, 92)
C_FELS_DUNKEL = (74, 50, 38)


def _fels_seite(seed):
    """Sandstein von der Seite: schraege Baender, wie Schichten liegen."""
    r = random.Random(seed)
    s = _flaeche(T, T)
    s.fill(C_FELS_GRUND)
    y = r.randrange(2, 6)
    while y < T:
        dick = r.randrange(3, 7)
        ton = r.choice(((132, 94, 70), (112, 78, 58), (128, 92, 66), (104, 72, 54)))
        pygame.draw.rect(s, ton, (0, y, T, dick))
        y += dick + r.randrange(1, 3)
    for _ in range(4):
        x, y = r.randrange(2, T - 8), r.randrange(3, T - 3)
        pygame.draw.line(s, C_FELS_DUNKEL, (x, y), (x + r.randrange(3, 8), y + r.randrange(-1, 2)))
    _koerner(s, C_FELS_HELL, 18, seed + 1)
    _koerner(s, C_FELS_DUNKEL, 14, seed + 2)
    return s


@platzhalter("fels")
def _fels():
    return _fels_seite(601)


@platzhalter("fels_2")
def _fels2():
    return _fels_seite(613)


@platzhalter("fels_3")
def _fels3():
    return _fels_seite(631)


@platzhalter("brocken_2")
def _brocken2():
    return _brocken()


@platzhalter("brocken_3")
def _brocken3():
    return _brocken()


@platzhalter("brocken")
def _brocken():
    """Ein Findling, grauer als der Sandstein: vom Hang gerollt."""
    s = _flaeche(T, T)
    s.fill((112, 100, 86))
    for i in range(0, T, 6):
        pygame.draw.line(s, (96, 84, 72), (0, i + 2), (T - 1, i + 4))
    _koerner(s, (146, 132, 112), 20, 641)
    _koerner(s, (70, 60, 50), 16, 642)
    return s


@platzhalter("sandsack")
def _sandsack():
    """Sandsaecke von der Seite: Jute, gestapelt, mit Naehten."""
    s = _flaeche(T, T)
    s.fill((142, 124, 86))
    for reihe, y in enumerate(range(0, T, 8)):
        versatz = 0 if reihe % 2 == 0 else 8
        pygame.draw.line(s, (92, 78, 52), (0, y), (T - 1, y))
        for x in range(versatz, T, 16):
            pygame.draw.line(s, (92, 78, 52), (x, y), (x, y + 7))
    _koerner(s, (170, 152, 110), 20, 651)
    return s


@platzhalter("holzkiste")
def _holzkiste():
    """Bretter von der Seite."""
    s = _flaeche(T, T)
    s.fill((134, 94, 56))
    for y in range(0, T, 8):
        pygame.draw.line(s, (84, 56, 32), (0, y), (T - 1, y))
    _koerner(s, (160, 118, 74), 16, 661)
    _koerner(s, (96, 64, 38), 16, 662)
    return s


@platzhalter("kaktus")
def _kaktus():
    """Ein Fasskaktus von der Seite: Rippen und Stacheln."""
    s = _flaeche(T, T)
    s.fill((72, 112, 60))
    for x in range(2, T, 5):
        pygame.draw.line(s, (50, 82, 42), (x, 0), (x, T - 1))
        pygame.draw.line(s, (98, 140, 78), (x + 2, 0), (x + 2, T - 1))
    _koerner(s, (206, 196, 150), 22, 671)
    return s


def _schrott_seite(seed):
    """Verrostetes Blech von der Seite."""
    r = random.Random(seed)
    s = _flaeche(T, T)
    s.fill((112, 68, 44))
    for _ in range(5):
        x, y = r.randrange(0, T - 10), r.randrange(0, T - 6)
        pygame.draw.rect(s, r.choice(((88, 86, 88), (132, 78, 46), (70, 46, 34))),
                         (x, y, r.randrange(6, 14), r.randrange(3, 7)))
    _koerner(s, (160, 98, 58), 18, seed + 1)
    _koerner(s, (48, 36, 30), 16, seed + 2)
    return s


@platzhalter("schrott")
def _schrott():
    return _schrott_seite(681)


@platzhalter("schrott_2")
def _schrott2():
    return _schrott_seite(683)


@platzhalter("schrott_3")
def _schrott3():
    return _schrott_seite(691)


def _piste_basis(seed):
    """Festgefahrene Piste: heller und glatter als der Sand, mit Steinchen
    und feinen Rissen. Keine Spuren in eine Richtung - dieselbe Kachel
    liegt in Wegen nach Norden wie nach Osten."""
    r = random.Random(seed)
    ton = (122, 102, 72)
    s = _flaeche(T, T)
    s.fill(ton)
    for _ in range(r.randrange(3, 6)):            # hellere, glatte Flecken
        x, y = r.randrange(2, T - 12), r.randrange(2, T - 9)
        pygame.draw.ellipse(s, (130, 110, 79), (x, y, r.randrange(7, 13), r.randrange(4, 8)))
    for _ in range(r.randrange(1, 3)):            # Trockenrisse
        x, y = r.randrange(4, T - 10), r.randrange(4, T - 6)
        for _i in range(r.randrange(2, 4)):
            nx, ny = x + r.randrange(2, 5), y + r.randrange(-2, 3)
            pygame.draw.line(s, (94, 76, 52), (x, y), (nx, ny))
            x, y = nx, ny
    _koerner(s, (136, 116, 84), 18, seed + 3)
    _koerner(s, (98, 80, 56), 14, seed + 5)
    for _ in range(r.randrange(1, 4)):            # Steinchen
        x, y = r.randrange(3, T - 4), r.randrange(3, T - 4)
        pygame.draw.rect(s, (84, 72, 58), (x, y + 1, 2, 1))
        pygame.draw.rect(s, (150, 134, 106), (x, y, 2, 1))
    return s


@platzhalter("piste")
def _piste():
    return _piste_basis(701)


@platzhalter("piste_2")
def _piste2():
    return _piste_basis(709)


@platzhalter("piste_3")
def _piste3():
    return _piste_basis(719)


@platzhalter("piste_4")
def _piste4():
    return _piste_basis(727)


def _kies_basis(seed):
    """Kies im trockenen Bachbett: Sand, darauf viele runde Steine."""
    # Erster Versuch: 30 graue Kiesel je Kachel - aus der Naehe ein Muster
    # aus lauter Schnoerkeln, das jede andere Flaeche uebertoente. Jetzt
    # wenige, kleine, in Sandtoenen, und der Grund etwas dunkler und
    # feiner: man sieht das Bachbett, ohne dass es schreit.
    r = random.Random(seed)
    s = _sand_basis(seed)
    s.fill((232, 228, 226), special_flags=pygame.BLEND_RGB_MULT)
    _koerner(s, (104, 92, 74), 40, seed + 11)
    for _ in range(r.randrange(10, 16)):
        x, y = r.randrange(2, T - 4), r.randrange(2, T - 4)
        b = r.randrange(1, 4)
        ton = r.choice(((128, 116, 98), (118, 104, 84), (138, 122, 98), (108, 98, 86)))
        pygame.draw.rect(s, (62, 52, 40), (x, y + 1, b, 1))
        pygame.draw.rect(s, ton, (x, y, b, 1 if b < 3 else 2))
    return s


@platzhalter("kies")
def _kies():
    return _kies_basis(731)


@platzhalter("kies_2")
def _kies2():
    return _kies_basis(739)


@platzhalter("kies_3")
def _kies3():
    return _kies_basis(743)


@platzhalter("kies_4")
def _kies4():
    return _kies_basis(751)


def _pflaster_basis(seed):
    """Kopfsteinpflaster: runde, ausgetretene Steine, Sand dazwischen.

    Der erste Versuch waren rechteckige Platten in Reihen - von oben
    nicht von einer Mauerkrone zu unterscheiden, und ein gepflasterter
    Platz sah aus wie ein Haus ohne Raeume. Runde Steine in losem Raster
    sind eindeutig Boden. Die Steine bleiben innerhalb der Kachel, die
    Fugen sind Sand: so stoesst Pflaster an Pflaster ohne Naht."""
    # Zweiter Versuch: graue Steine mit harten Schatten waren als Platz
    # zu laut. Jetzt warme Steine, kaum heller als der Sand, groessere
    # und weniger (3 x 3 je Kachel) - man liest Pflaster, es drueckt nicht.
    r = random.Random(seed)
    s = _flaeche(T, T)
    s.fill((90, 75, 54))                          # Sand in den Fugen
    _koerner(s, (102, 86, 62), 24, seed + 3)
    for gy in range(3):
        for gx in range(3):
            b, h = r.randrange(8, 11), r.randrange(7, 10)
            x = gx * 11 + r.randrange(0, 11 - b + 1) - (1 if gx == 2 else 0)
            y = gy * 11 + r.randrange(0, 11 - h + 1) - (1 if gy == 2 else 0)
            ton = r.choice(((112, 96, 74), (116, 100, 78), (108, 93, 72), (114, 99, 79)))
            pygame.draw.ellipse(s, (80, 66, 48), (x, y + 1, b, h))
            pygame.draw.ellipse(s, ton, (x, y, b, h))
            pygame.draw.line(s, tuple(c + 10 for c in ton), (x + 2, y + 1), (x + b - 3, y + 1))
    for _ in range(r.randrange(0, 2)):            # ein Stein fehlt, Sand darin
        x, y = r.randrange(2, T - 9), r.randrange(2, T - 8)
        pygame.draw.ellipse(s, (96, 80, 58), (x, y, 8, 7))
    return s


@platzhalter("pflaster")
def _pflaster():
    return _pflaster_basis(761)


@platzhalter("pflaster_2")
def _pflaster2():
    return _pflaster_basis(769)


@platzhalter("pflaster_3")
def _pflaster3():
    return _pflaster_basis(773)


def _gestruepp_basis(seed):
    """Trockenes Gestruepp auf Sand. Der Grund ist der Sand selbst, darum
    hat ein Gestrueppfeld keine Kante - es duennt einfach aus."""
    r = random.Random(seed)
    s = _sand_basis(seed)
    for _ in range(r.randrange(2, 4)):
        cx, cy = r.randrange(7, T - 7), r.randrange(7, T - 7)
        groesse = r.randrange(4, 8)
        pygame.draw.ellipse(s, (70, 58, 40), (cx - groesse + 2, cy - 1, groesse * 2, groesse))
        for _i in range(r.randrange(9, 15)):
            w = r.uniform(0, math.tau)
            lang = r.uniform(groesse * 0.4, groesse)
            ex, ey = cx + math.cos(w) * lang, cy + math.sin(w) * lang * 0.8
            ton = r.choice(((112, 104, 60), (96, 90, 52), (128, 112, 66), (90, 70, 44)))
            pygame.draw.line(s, ton, (cx, cy), (round(ex), round(ey)))
            s.set_at((max(0, min(T - 1, round(ex))), max(0, min(T - 1, round(ey)))),
                     (156, 146, 96))
    return s


@platzhalter("gestruepp")
def _gestruepp():
    return _gestruepp_basis(781)


@platzhalter("gestruepp_2")
def _gestruepp2():
    return _gestruepp_basis(787)


@platzhalter("gestruepp_3")
def _gestruepp3():
    return _gestruepp_basis(797)


@platzhalter("gestruepp_4")
def _gestruepp4():
    return _gestruepp_basis(809)


def _dielen_basis(seed):
    """Holzdielen im Haus, quer gelegt, mit Naegeln und Staub."""
    r = random.Random(seed)
    s = _flaeche(T, T)
    s.fill((106, 74, 46))
    for y in range(0, T, 8):
        ton = r.choice(((112, 78, 48), (100, 70, 44), (118, 84, 52), (104, 72, 42)))
        pygame.draw.rect(s, ton, (0, y + 1, T, 7))
        pygame.draw.line(s, (62, 42, 26), (0, y), (T - 1, y))
        stoss = r.randrange(4, T - 4)             # Stoss zweier Bretter
        pygame.draw.line(s, (70, 48, 30), (stoss, y + 1), (stoss, y + 7))
        s.set_at((stoss - 2, y + 4), (150, 138, 116))
        s.set_at((stoss + 2, y + 4), (150, 138, 116))
        for _ in range(2):                        # Maserung
            x = r.randrange(0, T - 8)
            pygame.draw.line(s, (92, 62, 38), (x, y + r.randrange(2, 7)),
                             (x + r.randrange(4, 9), y + r.randrange(2, 7)))
    _koerner(s, (128, 106, 76), 10, seed + 1)        # Sand, hereingeweht
    return s


@platzhalter("dielen")
def _dielen():
    return _dielen_basis(821)


@platzhalter("dielen_2")
def _dielen2():
    return _dielen_basis(827)


@platzhalter("gitter")
def _gitter():
    s = _boden_basis(13, K.C_BODEN_2, K.C_FUGE)
    for i in range(2, T, 6):
        pygame.draw.line(s, (26, 20, 15), (i, 1), (i, T - 2))
    for i in range(2, T, 6):
        pygame.draw.line(s, (60, 48, 36), (1, i), (T - 2, i))
    return s


@platzhalter("wand")
def _wand():
    s = _flaeche(T, T)
    s.fill(K.C_WAND)
    pygame.draw.rect(s, K.C_WAND_OBEN, (0, 0, T, 5))
    pygame.draw.rect(s, K.C_WAND_KANTE, (0, T - 3, T, 3))
    for x in (0, T // 2):
        pygame.draw.line(s, K.C_WAND_KANTE, (x, 5), (x, T - 4))
    pygame.draw.line(s, (78, 64, 48), (1, 6), (T - 2, 6))
    _koerner(s, (52, 42, 31), 30, 21)
    _koerner(s, (104, 86, 64), 12, 22)
    return s


@platzhalter("kiste")
def _kiste():
    """Schwerer Frachtkasten. Steht auf dem Boden, deshalb eine Kachel gross
    mit umlaufender Kante, damit er sich klar vom Untergrund abhebt."""
    s = _boden_basis(14, K.C_BODEN, K.C_FUGE)
    k = pygame.Rect(3, 2, T - 6, T - 5)
    pygame.draw.rect(s, (22, 16, 11), k.move(0, 2))          # eigener Schatten
    pygame.draw.rect(s, K.C_HULL_DK, k)
    pygame.draw.rect(s, K.C_HULL, k.inflate(-6, -6))
    pygame.draw.rect(s, (196, 178, 136), (k.left + 3, k.top + 3, k.width - 6, 2))
    pygame.draw.rect(s, (22, 16, 11), k, 1)
    # Eckwinkel
    for ex in (k.left + 1, k.right - 4):
        for ey in (k.top + 1, k.bottom - 4):
            pygame.draw.rect(s, K.C_HULL_SH, (ex, ey, 3, 3))
    # Spannband und Kennzeichnung
    pygame.draw.rect(s, K.C_HULL_SH, (k.left + 1, k.centery - 1, k.width - 2, 3))
    pygame.draw.rect(s, (150, 132, 96), (k.left + 1, k.centery - 1, k.width - 2, 1))
    pygame.draw.rect(s, K.C_AMBER, (k.left + 4, k.top + 6, 5, 2))
    _koerner(s, K.C_HULL_SH, 14, 55)
    return s


def _treppe(pfeil_hoch: bool):
    s = _boden_basis(15, K.C_BODEN_2, K.C_FUGE)
    for i in range(4):
        y = 4 + i * 7
        pygame.draw.rect(s, (58, 46, 34), (3, y, T - 6, 5))
        pygame.draw.line(s, (92, 76, 56), (3, y), (T - 4, y))
    mitte = T // 2
    farbe = K.C_TEAL if pfeil_hoch else K.C_AMBER
    spitze = 6 if pfeil_hoch else T - 7
    fuss = T - 9 if pfeil_hoch else 8
    pygame.draw.polygon(s, farbe, [(mitte, spitze), (mitte - 5, spitze + (5 if pfeil_hoch else -5)),
                                   (mitte + 5, spitze + (5 if pfeil_hoch else -5))])
    pygame.draw.rect(s, farbe, (mitte - 1, min(spitze, fuss), 3, abs(fuss - spitze)))
    return s


@platzhalter("treppe_hoch")
def _treppe_hoch():
    return _treppe(True)


@platzhalter("treppe_runter")
def _treppe_runter():
    return _treppe(False)


@platzhalter("luke")
def _luke():
    s = _boden_basis(16, K.C_BODEN, K.C_FUGE)
    r = pygame.Rect(5, 5, T - 10, T - 10)
    pygame.draw.rect(s, (24, 18, 13), r)
    pygame.draw.rect(s, K.C_HULL_SH, r, 1)
    pygame.draw.circle(s, K.C_AMBER, (T // 2, T // 2), 3, 1)
    pygame.draw.line(s, K.C_HULL_DK, (r.left + 2, r.top + 2), (r.right - 3, r.bottom - 3))
    return s


def _aufzug_pfeile(s, hoch: bool):
    """Das Zeichen fuer einen Aufzug: zwei Pfeile, der der Fahrtrichtung
    leuchtet. Tuerkis hinauf, Bernstein hinab - wie bei den Treppen,
    damit niemand lernen muss, was die Farbe hier heisst."""
    m = T // 2
    an = K.C_TEAL if hoch else K.C_AMBER
    aus = (70, 62, 52)
    pygame.draw.polygon(s, an if hoch else aus,
                        [(m, m - 9), (m - 5, m - 3), (m + 5, m - 3)])
    pygame.draw.polygon(s, aus if hoch else an,
                        [(m, m + 9), (m - 5, m + 3), (m + 5, m + 3)])


@platzhalter("aufzug_tuer")
def _aufzug_tuer():
    """Unten: die Kabine, in die man aus dem Sand hineinlaeuft.

    Dunkler Riffelblechboden zwischen zwei Stahlpfosten, damit sie sich
    klar vom Fels daneben abhebt - wer sie sucht, muss sie von weitem
    als Oeffnung erkennen, nicht als weiteren Felsbrocken.
    """
    s = _flaeche(T, T)
    s.fill((34, 30, 27))
    for y in range(3, T, 6):
        for x in range(2 + (y // 6) % 2 * 3, T - 2, 6):
            pygame.draw.line(s, (52, 46, 40), (x, y), (x + 2, y + 1))
    # Pfosten oben und unten, mit Nieten
    for y in (0, T - 3):
        pygame.draw.rect(s, (88, 80, 70), (0, y, T, 3))
        for x in range(3, T, 8):
            s.set_at((x, y + 1), (150, 138, 116))
    _aufzug_pfeile(s, True)
    return s


@platzhalter("aufzug_schacht")
def _aufzug_schacht():
    """Oben: der Schachtkopf auf dem Plateau, mit Warnstreifen am Rand."""
    s = _flaeche(T, T)
    s.fill((46, 40, 34))
    # Gitter ueber dem Schacht
    for i in range(5, T - 4, 5):
        pygame.draw.line(s, (24, 20, 16), (i, 4), (i, T - 5))
        pygame.draw.line(s, (70, 62, 52), (4, i), (T - 5, i))
    # Warnstreifen, schraeg, als Rahmen
    rahmen = _flaeche(T, T)
    for i in range(-T, T * 2, 6):
        pygame.draw.line(rahmen, K.C_AMBER, (i, 0), (i + T, T), 3)
    innen = pygame.Rect(4, 4, T - 8, T - 8)
    rahmen.fill((0, 0, 0, 0), innen)
    s.blit(rahmen, (0, 0))
    pygame.draw.rect(s, (24, 18, 12), innen, 1)
    pygame.draw.rect(s, (24, 18, 12), s.get_rect(), 1)
    _aufzug_pfeile(s, False)
    return s


# ──────────────────────────────── Figuren

def _rand(s, farbe=(16, 11, 8)):
    """Zieht eine dunkle Linie um alles Undurchsichtige. Ohne das versinken
    die Figuren im Boden."""
    w, h = s.get_size()
    maske = pygame.mask.from_surface(s)
    rand = _flaeche(w, h)
    for x, y in maske.outline():
        for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            nx, ny = x + dx, y + dy
            if 0 <= nx < w and 0 <= ny < h and not maske.get_at((nx, ny)):
                rand.set_at((nx, ny), farbe)
    rand.blit(s, (0, 0))
    return rand


# Die Waffen aus dem Waffenpaket zeichnen sich selbst (art_waffen.py, seit
# 0.34.61): Name -> zeichner(s, c), ab der Hand bei x = c + 6 wie unten.
HAND_ZEICHNER: dict = {}


def _hand_waffe(s, c, name):
    """Zeichnet die getragene Waffe von oben, ab der Hand nach rechts.

    Von oben sieht man von einer Waffe fast nur den Umriss. Laenge und
    Dicke kommen deshalb aus K.WAFFEN_HAND, hier steht nur, wie daraus
    Pixel werden. Die Hand sitzt bei x = c + 6.
    """
    d = K.WAFFEN_HAND.get(name)
    if d is None:
        return
    if d["aufbau"] == "paket":
        zeichner = HAND_ZEICHNER.get(name)
        if zeichner is not None:
            zeichner(s, c)
        return
    hand = c + 6
    # Deutlich heller als der Boden (K.C_BODEN), sonst verschwindet die
    # Waffe darin - erkennen soll man sie ja auf einen Blick.
    stahl, stahl_h = (92, 82, 64), (146, 132, 104)
    if d["aufbau"] == "kugel":                    # Granate: nichts als Kugel
        pygame.draw.circle(s, (70, 82, 56), (hand + 4, c), 5)
        pygame.draw.circle(s, (104, 118, 80), (hand + 3, c - 1), 3)
        pygame.draw.rect(s, (52, 44, 32), (hand + 2, c - 7, 4, 3))
        pygame.draw.rect(s, K.C_AMBER, (hand + 3, c - 6, 2, 1))
        return

    if d["aufbau"] == "buechse":                  # Rauchgranate: Blechdose
        # Bewusst eckig und hell. Als Kugel sah sie aus wie die
        # Sprenggranate, und im Gefecht muss man der Hand ansehen, was
        # gleich fliegt.
        pygame.draw.rect(s, (72, 76, 72), (hand + 1, c - 4, 7, 9))
        pygame.draw.rect(s, (128, 134, 128), (hand + 2, c - 3, 5, 7))
        pygame.draw.rect(s, (168, 172, 168), (hand + 2, c - 3, 5, 2))
        pygame.draw.rect(s, (44, 46, 44), (hand + 3, c - 7, 3, 3))
        pygame.draw.rect(s, K.C_CREAM, (hand + 4, c - 6, 1, 1))
        return

    if d["aufbau"] == "rohr":                     # Raketenwerfer: dickes Rohr
        # Die unverwechselbarste Silhouette im Spiel, und das soll sie
        # sein: wer eine Rakete traegt, ist von weitem zu erkennen. Ein
        # sehr dickes Rohr, vorn der Sprengkopf, hinten offen.
        laenge, dick = d["lauf"], d["dicke"]
        pygame.draw.rect(s, (62, 58, 48), (hand - d["schaft"], c - dick // 2,
                                           d["schaft"] + laenge, dick))
        pygame.draw.rect(s, (104, 96, 78), (hand - d["schaft"] + 1, c - dick // 2 + 1,
                                            d["schaft"] + laenge - 2, 2))
        # Sprengkopf
        pygame.draw.polygon(s, (150, 62, 40),
                            [(hand + laenge - 3, c - dick // 2 - 1),
                             (hand + laenge + 4, c),
                             (hand + laenge - 3, c + dick // 2 + 1)])
        pygame.draw.rect(s, (214, 96, 56), (hand + laenge - 3, c - 1, 4, 2))
        # Hinten offen: das Rohr ist dort dunkel
        pygame.draw.rect(s, (18, 16, 14), (hand - d["schaft"], c - dick // 2 + 1,
                                           2, dick - 2))
        return

    if d["aufbau"] == "zweibein":                 # MG: dick, mit Zweibein
        # In der Draufsicht ist ein MG vor allem eines: breit. Dazu ein
        # Kastenmagazin unter dem Lauf und ein Zweibein vorn, das nach
        # beiden Seiten absteht - daran erkennt man es auf einen Blick,
        # auch wenn Lauf und Laenge dem Scharfschuetzen aehneln.
        laenge, dick = d["lauf"], d["dicke"]
        pygame.draw.rect(s, (56, 52, 44), (hand - d["schaft"], c - d["s_dicke"] // 2,
                                           d["schaft"] + 3, d["s_dicke"]))
        pygame.draw.rect(s, stahl, (hand, c - dick // 2, laenge, dick))
        pygame.draw.rect(s, stahl_h, (hand, c - dick // 2, laenge, 1))
        # Kastenmagazin
        pygame.draw.rect(s, (44, 48, 44), (hand + 2, c + dick // 2, 7, 5))
        pygame.draw.rect(s, (78, 84, 76), (hand + 3, c + dick // 2 + 1, 5, 3))
        # Zweibein, nach beiden Seiten
        pygame.draw.line(s, (40, 38, 32), (hand + laenge - 5, c - dick // 2),
                         (hand + laenge - 1, c - dick // 2 - 4))
        pygame.draw.line(s, (40, 38, 32), (hand + laenge - 5, c + dick // 2),
                         (hand + laenge - 1, c + dick // 2 + 4))
        # Muendungsbremse
        pygame.draw.rect(s, (30, 28, 24), (hand + laenge - 2, c - dick // 2 - 1,
                                           3, dick + 2))
        return

    if d["aufbau"] == "koffer":                   # Medkit beim Anlegen
        # Das kompakte Paket sitzt vor der Brust. Die lose weisse Lasche
        # sah wie zwei fremde Pixel am Rand aus und gehoerte nicht dazu.
        pygame.draw.rect(s, (28, 22, 16), (hand - 1, c - 7, 11, 14))
        pygame.draw.rect(s, (214, 210, 196), (hand, c - 6, 9, 12))
        pygame.draw.rect(s, (168, 162, 148), (hand, c + 3, 9, 3))
        pygame.draw.rect(s, K.C_RED, (hand + 3, c - 4, 3, 7))
        pygame.draw.rect(s, K.C_RED, (hand + 1, c - 2, 7, 3))
        return

    if d["aufbau"] == "walze":                    # Blendgranate: glatte Walze
        # Glatt und hell, ohne Riffel und ohne Lappen: in der Hand muss
        # man ihr ansehen, dass sie nicht splittert und nicht brennt.
        pygame.draw.rect(s, (126, 128, 132), (hand + 2, c - 4, 5, 9))
        pygame.draw.rect(s, (188, 192, 196), (hand + 3, c - 3, 3, 7))
        pygame.draw.rect(s, (236, 240, 244), (hand + 3, c - 3, 1, 7))
        pygame.draw.rect(s, (52, 54, 58), (hand + 3, c - 6, 3, 2))
        pygame.draw.rect(s, (236, 232, 200), (hand + 4, c - 7, 1, 2))
        return

    if d["aufbau"] == "flasche":                  # Molotow: Flasche mit Lappen
        # Schmal und hoch, mit einem hellen Lappen obendrauf. Von oben
        # sieht man von einer Flasche wenig; was sie unterscheidbar
        # macht, ist die Schulter und der brennende Docht.
        pygame.draw.rect(s, (46, 66, 44), (hand + 2, c - 3, 5, 8))
        pygame.draw.rect(s, (84, 116, 78), (hand + 3, c - 2, 3, 6))
        pygame.draw.rect(s, (132, 168, 120), (hand + 3, c - 2, 1, 6))
        pygame.draw.rect(s, (38, 52, 38), (hand + 3, c - 6, 3, 3))   # Hals
        pygame.draw.rect(s, K.C_CREAM, (hand + 3, c - 8, 3, 2))      # Lappen
        pygame.draw.rect(s, (236, 150, 44), (hand + 4, c - 9, 1, 1))
        return

    if d["aufbau"] == "haken":                    # Brecheisen: roher Stab
        laenge, dick = d["lauf"], d["dicke"]
        pygame.draw.rect(s, K.C_RUST, (hand - d["schaft"], c - dick // 2 - 1,
                                       d["schaft"] + laenge, dick + 1))
        pygame.draw.rect(s, (188, 82, 44), (hand - d["schaft"], c - dick // 2 - 1,
                                            d["schaft"] + laenge, 1))
        pygame.draw.polygon(s, K.C_RUST, [(hand + laenge - 2, c - 3),
                                          (hand + laenge + 2, c - 5),
                                          (hand + laenge + 2, c - 2),
                                          (hand + laenge - 1, c + 1)])
        return

    # Schaft hinter der Hand
    sd = d["s_dicke"]
    schaft_farbe = _W_HOLZ if d["holz"] else stahl
    schaft_hell = _W_HOLZ_H if d["holz"] else stahl_h
    pygame.draw.rect(s, schaft_farbe, (hand - d["schaft"], c - sd // 2,
                                       d["schaft"] + 3, sd))
    pygame.draw.rect(s, schaft_hell, (hand - d["schaft"], c - sd // 2,
                                      d["schaft"] + 3, 1))
    # Lauf nach vorn
    dd = d["dicke"]
    pygame.draw.rect(s, stahl, (hand, c - dd // 2, d["lauf"], dd))
    pygame.draw.rect(s, stahl_h, (hand, c - dd // 2, d["lauf"], 1))

    if d["aufbau"] == "kammer":                   # Kammerstengel quer
        pygame.draw.rect(s, stahl_h, (hand - 1, c + 2, 3, 4))
    elif d["aufbau"] == "magazin":                # Magazin unter dem Gehaeuse
        pygame.draw.rect(s, (60, 52, 40), (hand - 3, c + 3, 5, 5))
        pygame.draw.rect(s, K.C_AMBER, (hand - 3, c + 7, 5, 1))
    elif d["aufbau"] == "doppel":                 # zweiter Lauf daneben
        pygame.draw.rect(s, stahl, (hand, c - dd // 2 - 3, d["lauf"] - 2, 2))
        pygame.draw.rect(s, stahl_h, (hand, c - dd // 2 - 3, d["lauf"] - 2, 1))
    elif d["aufbau"] == "fernrohr":               # Zielfernrohr obenauf
        pygame.draw.rect(s, (52, 46, 38), (hand - 4, c - 4, 12, 4))
        pygame.draw.rect(s, (120, 110, 92), (hand - 4, c - 4, 12, 1))
        pygame.draw.rect(s, K.C_TEAL, (hand + 7, c - 3, 1, 2))


# Wie weit die Arme eines Zombies vom dunklen Ton zum Rumpfton aufgehellt
# sind (0 = so dunkel wie der Kopfrand, 1 = Rumpffarbe). Siehe _figur.
ZOMBIE_ARMTON = 0.30


def _figur(groesse, rumpf, rumpf_dk, akzent, breit=False, waffe=None,
           bewaffnet=True):
    """Draufsicht: Schultern quer, Kopf mittig, Waffe nach rechts.

    `bewaffnet=False`: ein Zombie. Bis 0.31 hielten die Gegner denselben
    Gewehrstummel wie der Spieler - sie benutzten dieselbe Figur, und
    deren Vorgabe war eine Waffe. Ohne Waffe bleiben die Arme kurz, so
    lang wie beim Bewaffneten, laufen aber nur noch einen Pixel zur Mitte
    statt zwei: sie halten ja nichts. Und sie sind etwas heller als der
    Kopfrand (ZOMBIE_ARMTON). Der dunkle Rand des Kopfes lag vorher unter
    der Waffe; ohne sie liegt er genau zwischen den Armen, und in
    derselben Farbe wuchs alles zu einem dunklen Klotz zusammen.

    Laengere Arme, gespreizte, parallele, mit Klauen oder Faeusten sind
    in 0.31.1 bis 0.31.3 ausprobiert worden - in 28 Pixeln sah keine
    davon besser aus als diese unscheinbare.
    """
    s = _flaeche(groesse, groesse)
    c = groesse // 2
    hell = tuple(min(255, k + 34) for k in rumpf)
    schulter = pygame.Rect(c - 7, c - (9 if breit else 8), 14, (18 if breit else 16))
    pygame.draw.ellipse(s, rumpf_dk, schulter)
    pygame.draw.ellipse(s, rumpf, schulter.inflate(-3, -3))
    pygame.draw.ellipse(s, hell, schulter.inflate(-3, -3).move(0, -2), 1)
    if bewaffnet or waffe is not None:
        # Arme nach vorn, zur Waffe hin
        pygame.draw.line(s, rumpf_dk, (c + 1, c - 5), (c + 8, c - 3), 3)
        pygame.draw.line(s, rumpf_dk, (c + 1, c + 5), (c + 8, c + 3), 3)
    else:
        arm = tuple(int(d + (r - d) * ZOMBIE_ARMTON) for d, r in zip(rumpf_dk, rumpf))
        # Ein Arm wird gezeichnet, der andere ist sein Spiegelbild (seit
        # 0.32.6). Zwei Linien mit pygame.draw.line und Breite 3 werden
        # nicht symmetrisch gezeichnet: der obere Arm lag eine Zeile weiter
        # innen als der untere und sah aus, als wuechse er aus der Mitte
        # (gemeldet). Gespiegelt wird um die Mitte der Schultern - die
        # Ellipse reicht von c - 8 bis c + 7, gespiegelt wird also Zeile y
        # auf 2c - 1 - y, und genau das tut ein Umklappen der ganzen
        # Flaeche.
        einer = _flaeche(groesse, groesse)
        pygame.draw.line(einer, arm, (c + 1, c + 5), (c + 8, c + 4), 3)
        s.blit(einer, (0, 0))
        s.blit(pygame.transform.flip(einer, False, True), (0, 0))
    # Waffe: entweder die benannte aus der Tabelle oder der alte Stummel
    if waffe is not None:
        _hand_waffe(s, c, waffe)
    elif bewaffnet:
        pygame.draw.rect(s, (30, 25, 19), (c + 6, c - 2, 12, 4))
        pygame.draw.rect(s, (86, 72, 52), (c + 6, c - 1, 10, 2))
    # Kopf
    pygame.draw.circle(s, rumpf_dk, (c + 1, c), 5)
    pygame.draw.circle(s, hell, (c + 1, c), 4)
    pygame.draw.circle(s, akzent, (c + 3, c), 2)
    return _rand(s)


def _figur_schwung(rumpf, rumpf_dk, akzent, rel: float):
    """Die Gestalt mitten im Schlag mit dem Brecheisen (seit 0.32.8).

    Gemeldet: der Schwung sah billig aus (eine Linie mit einem Klotz), und
    die Figur sah dabei aus, als haette sie die Waffe noch - die schlichte
    Gestalt hatte noch den alten Gewehrstummel. Jetzt: keine Waffe, beide
    Arme gehen zu einer Hand vorn, und in der liegt das Brecheisen aus der
    alten Hotbar (`waffe_brecheisen`), um `rel` Grad gegen die Blickrichtung
    gedreht. Die Arme laufen mit, der Kopf liegt obendrauf.
    """
    groesse = 64
    s = _flaeche(groesse, groesse)
    c = groesse // 2
    hell = tuple(min(255, k + 34) for k in rumpf)
    schulter = pygame.Rect(c - 7, c - 8, 14, 16)
    pygame.draw.ellipse(s, rumpf_dk, schulter)
    pygame.draw.ellipse(s, rumpf, schulter.inflate(-3, -3))
    pygame.draw.ellipse(s, hell, schulter.inflate(-3, -3).move(0, -2), 1)
    schwung_arme(s, c, rumpf_dk, rel)
    # Kopf
    pygame.draw.circle(s, rumpf_dk, (c + 1, c), 5)
    pygame.draw.circle(s, hell, (c + 1, c), 4)
    pygame.draw.circle(s, akzent, (c + 3, c), 2)
    return _rand(s)


def _nahkampf_bild(waffe):
    """(Bild, Griff im Bild) der Nahkampfwaffe fuer den Schwung (seit
    0.34.140). Das Brecheisen wie bisher; die anderen aus ihren Bildern der
    Hotbar (art_waffen) - sie liegen alle mit dem Griff links, also wird
    an der linken Kante gegriffen, in der Hoehe, in der dort etwas ist."""
    if waffe and waffe != K.NAHKAMPF["waffe"]:
        from . import art_waffen
        zeichner = art_waffen._SY_KLEIN.get(waffe)
        if zeichner is not None:
            bild = zeichner()
            w, h = bild.get_size()
            for x in range(w):
                ys = [y for y in range(h) if bild.get_at((x, y)).a > 0]
                if ys:
                    return bild, (x + 2, (min(ys) + max(ys)) / 2.0)
            return bild, (3, h / 2.0)
    return _waffe_brecheisen(), (5, 7.5)


def schwung_arme(s, c: int, kante, rel: float, waffe=None) -> None:
    """Die Nahkampfwaffe und beide Arme zur Hand vorn, um `rel` Grad gedreht.
    Fuer _figur_schwung und die Skins (art_figuren), seit 0.34.60 eine eigene
    Funktion - damit jeder Skin denselben Schwung zeigt. `waffe` (seit
    0.34.140): welche Nahkampfwaffe, sonst das Brecheisen."""
    hand = pygame.Vector2(c + 1, c) + pygame.Vector2(12, 0).rotate(rel)
    # Erst das Eisen, dann die Arme darueber: die Haende umfassen den Griff.
    eisen, (gx, gy) = _nahkampf_bild(waffe)
    gedreht = pygame.transform.rotate(eisen, -rel)
    # Gedreht wird um den Griff (beim Brecheisen 5, 7.5 im Bild), nicht um die Bildmitte.
    griff = pygame.Vector2(gx - eisen.get_width() / 2, gy - eisen.get_height() / 2)
    mitte = hand - griff.rotate(rel)
    s.blit(gedreht, gedreht.get_rect(center=(round(mitte.x), round(mitte.y))))
    for seite in (-5, 5):
        pygame.draw.line(s, kante, (c + 1, c + seite), hand, 3)
    pygame.draw.circle(s, kante, (round(hand.x), round(hand.y)), 2)


def schwung_winkel(i: int) -> float:
    """Der Winkel des Eisens im Bild `i` (von K.SCHWUNG_BILDER)."""
    halb = K.WAFFEN[K.NAHKAMPF["waffe"]]["winkel"] * 0.5
    return -halb + 2 * halb * i / max(1, K.SCHWUNG_BILDER - 1)


def _standard(rumpf, kante, akzent, waffe=None, team=None, groesse=None, schwung=None,
              stummel=True, nahkampf=None, greifen=False):
    """Die Spielerfigur im Stil der Skins (seit 0.34.77, art_figuren.standard).
    Spaet importiert: art_figuren braucht selbst dieses Modul."""
    from . import art_figuren
    return art_figuren.standard_figur(rumpf, kante, akzent, waffe, team, groesse, schwung,
                                      stummel, nahkampf=nahkampf, greifen=greifen)


def _schwung_bild(i, kombi=None, nahkampf=None):
    def zeichner():
        gross = K.BILD_MASS["spieler_schwung_%d" % i][0]
        if kombi is None:
            return _standard(K.C_HULL, K.C_HULL_SH, K.C_TEAL, groesse=gross,
                             schwung=schwung_winkel(i), nahkampf=nahkampf)
        return _standard(kombi["rumpf"], kombi["kante"], kombi["akzent"],
                         team=kombi["name"], groesse=gross, schwung=schwung_winkel(i),
                         nahkampf=nahkampf)
    return zeichner


for _i in range(K.SCHWUNG_BILDER):
    platzhalter("spieler_schwung_%d" % _i)(_schwung_bild(_i))
    for _kombi in K.TEAMS["kombi"]:
        platzhalter("spieler_%s_schwung_%d" % (_kombi["name"].lower(), _i))(
            _schwung_bild(_i, _kombi))
    # Mit der gewaehlten Nahkampfwaffe (seit 0.34.140).
    for _nk in K.NAHKAMPF["waehlbar"]:
        if _nk == K.NAHKAMPF["waffe"]:
            continue
        platzhalter("spieler_schwung_%d_%s" % (_i, _nk))(_schwung_bild(_i, None, _nk))
        for _kombi in K.TEAMS["kombi"]:
            platzhalter("spieler_%s_schwung_%d_%s" % (_kombi["name"].lower(), _i, _nk))(
                _schwung_bild(_i, _kombi, _nk))


@platzhalter("spieler")
def _spieler():
    # Ohne Waffe, wie die alte Grundfigur (bewaffnet=False).
    return _standard(K.C_HULL, K.C_HULL_SH, K.C_TEAL, groesse=K.BILD_MASS["spieler"][0],
                     stummel=False)


# Eine Figur je Waffe. Damit sieht man der Gestalt an, was sie traegt,
# ohne in die Hotbar zu schauen. Registriert wird ueber eine Schleife: eine
# siebte Waffe in WAFFEN_HAND bekommt ihre Figur dadurch von selbst.
def _spieler_mit(waffe):
    def zeichner():
        gross = K.BILD_MASS["spieler_" + waffe][0]
        return _standard(K.C_HULL, K.C_HULL_SH, K.C_TEAL, waffe=waffe, groesse=gross)
    return zeichner


for _waffe in K.WAFFEN_HAND:
    platzhalter("spieler_" + _waffe)(_spieler_mit(_waffe))


# Beim Ziehen und Aufhelfen (seit 0.34.207): ohne Arme, die Waffe umgehaengt.
def _spieler_greifen(kombi=None):
    def zeichner():
        gross = K.BILD_MASS["spieler_greifen"][0]
        if kombi is None:
            return _standard(K.C_HULL, K.C_HULL_SH, K.C_TEAL, groesse=gross, greifen=True)
        return _standard(kombi["rumpf"], kombi["kante"], kombi["akzent"], team=kombi["name"],
                         groesse=gross, greifen=True)
    return zeichner


platzhalter("spieler_greifen")(_spieler_greifen())
for _kombi in K.TEAMS["kombi"]:
    platzhalter("spieler_%s_greifen" % _kombi["name"].lower())(_spieler_greifen(_kombi))


# ── Mannschaftsfarben ─────────────────────────────────────────────
#
# Jede Mannschaft bekommt jede Spielerfigur noch einmal, in ihren eigenen
# Farben. Das ist der Punkt, an dem man im Gefecht auf einen Blick sieht,
# wer zu wem gehoert - ohne Namen, ohne Balken, auch quer ueber den Raum
# und auch eine Ebene tiefer, wo eine Gestalt nur noch ein Fleck ist.
#
# Registriert wird ueber eine Schleife: eine dritte Mannschaft in
# K.TEAMS["kombi"] bekommt ihre Figuren dadurch von selbst, und jede davon
# ist einzeln durch eine Datei ersetzbar.

def _spieler_team(kombi, waffe=None):
    def zeichner():
        if waffe is None:
            return _standard(kombi["rumpf"], kombi["kante"], kombi["akzent"],
                             team=kombi["name"], groesse=K.BILD_MASS["spieler"][0])
        gross = K.BILD_MASS["spieler_" + waffe][0]
        return _standard(kombi["rumpf"], kombi["kante"], kombi["akzent"], waffe=waffe,
                         team=kombi["name"], groesse=gross)
    return zeichner


def _boden_team(kombi):
    def zeichner():
        return _figur_boden(kombi["rumpf"], kombi["kante"])
    return zeichner


def _blass(farbe, anteil: float = 0.55):
    """Eine Farbe zum Grau hin - die Leiche hat kaum noch Farbe."""
    grau = sum(farbe[:3]) // 3
    return tuple(int(c + (grau - c) * anteil) * 3 // 4 for c in farbe[:3])


def _figur_leiche(rumpf=None, kante=None):
    """Die zweite Leiche (seit 0.34.40, Testmodus): wer nach dem
    Wiederbeleben noch einmal faellt, liegt anders da als beim ersten Mal -
    ausgestreckt, Arme und Beine weit, blass, in einer groesseren, dunkleren
    Lache - und ist nach ein paar Sekunden weg. Gemeldet: "eine neue
    Leiche, die ein bisschen anders aussieht als die erste"."""
    rumpf = _blass(rumpf or K.C_HULL_DK)
    kante = _blass(kante or K.C_HULL_SH)
    s = _flaeche(28, 28)
    c = 14
    pygame.draw.ellipse(s, (40, 14, 12), (2, 6, 24, 17))          # grosse Lache
    pygame.draw.ellipse(s, (54, 18, 15), (5, 9, 18, 11))
    koerper = pygame.Rect(c - 7, c - 4, 14, 8)
    pygame.draw.ellipse(s, kante, koerper)
    pygame.draw.ellipse(s, rumpf, koerper.inflate(-3, -3))
    pygame.draw.circle(s, rumpf, (c - 9, c - 1), 4)               # Kopf zur Seite
    pygame.draw.circle(s, kante, (c - 9, c - 1), 4, 1)
    for a, b in (((c - 3, c - 3), (c - 6, c - 11)),               # Arme weit
                 ((c - 3, c + 3), (c - 5, c + 11)),
                 ((c + 5, c - 2), (c + 12, c - 7)),               # Beine gespreizt
                 ((c + 5, c + 2), (c + 12, c + 8))):
        pygame.draw.line(s, kante, a, b, 3)
    return _rand(s, (12, 8, 6))


@platzhalter("leiche")
def _leiche():
    return _figur_leiche()


def _leiche_team(kombi):
    def zeichner():
        return _figur_leiche(kombi["rumpf"], kombi["kante"])
    return zeichner


for _kombi in K.TEAMS["kombi"]:
    _kurz = _kombi["name"].lower()
    platzhalter("spieler_" + _kurz)(_spieler_team(_kombi))
    platzhalter("spieler_%s_boden" % _kurz)(_boden_team(_kombi))
    platzhalter("leiche_%s" % _kurz)(_leiche_team(_kombi))
    for _waffe in K.WAFFEN_HAND:
        platzhalter("spieler_%s_%s" % (_kurz, _waffe))(
            _spieler_team(_kombi, _waffe))


@platzhalter("gegner_laeufer")
def _gegner_laeufer():
    return _figur(28, (128, 84, 58), (58, 36, 24), K.C_ORANGE, bewaffnet=False)


@platzhalter("gegner_brecher")
def _gegner_brecher():
    return _figur(44, (88, 58, 42), (38, 27, 21), (106, 47, 33),
                  breit=True, bewaffnet=False)


# ── Die drei neuen Gegner
#
# Jeder muss sich auf einen Blick von den anderen unterscheiden, und zwar
# an **Form und Farbe zugleich**. Nur an der Farbe geht es nicht: im
# Rauch, im Feuerschein und auf dem Sand von STAUBTAL sieht alles
# orangebraun aus. Also hat der Renner eine schmale Silhouette, der
# Blaeher eine runde, der Speier eine mit Auswuchs.

@platzhalter("gegner_renner")
def _gegner_renner():
    """Der Schnelle. Muss sich vom Laeufer auf einen Blick unterscheiden.

    Der erste Versuch war ein kleinerer, hellerer Laeufer - und genau das
    reichte nicht: im Bild nebeneinander sah man den Unterschied, im
    Gefecht nicht. Er ist deshalb nicht dieselbe Gestalt in klein,
    sondern eine andere Form: laenglich statt rund, knochenhell statt
    erdbraun, und nach vorn gebeugt mit Schleppe dahinter.
    """
    s = _flaeche(24, 24)
    c = 12
    # Laenglicher Leib, nach vorn geneigt: die Silhouette allein sagt
    # schon "der ist schnell".
    pygame.draw.ellipse(s, (58, 50, 42), (c - 9, c - 5, 20, 10))
    pygame.draw.ellipse(s, (196, 182, 156), (c - 8, c - 4, 18, 8))
    pygame.draw.ellipse(s, (232, 222, 198), (c - 6, c - 4, 12, 5))
    # Die Arme weit vorgestreckt.
    pygame.draw.line(s, (58, 50, 42), (c + 2, c - 4), (c + 10, c - 6), 2)
    pygame.draw.line(s, (58, 50, 42), (c + 2, c + 4), (c + 10, c + 6), 2)
    # Schleppe nach hinten: drei Striche, die schmaler werden.
    for i, dy in enumerate((-3, 0, 3)):
        laenge = 6 - abs(dy)
        pygame.draw.line(s, (128, 116, 96), (c - 9, c + dy),
                         (c - 9 - laenge, c + dy), 1)
    pygame.draw.circle(s, (46, 40, 34), (c + 5, c), 4)
    pygame.draw.circle(s, (238, 232, 214), (c + 5, c), 3)
    pygame.draw.circle(s, (226, 62, 42), (c + 7, c), 2)
    return _rand(s)


@platzhalter("gegner_speier")
def _gegner_speier():
    s = _figur(30, (92, 106, 62), (42, 52, 28), (168, 226, 96), bewaffnet=False)
    c = 15
    # Der Kropf vorn: daher kommt der Spuck, und man sieht, wohin er zielt.
    pygame.draw.circle(s, (54, 68, 34), (c + 8, c), 5)
    pygame.draw.circle(s, (110, 140, 70), (c + 8, c), 4)
    pygame.draw.circle(s, (176, 232, 108), (c + 10, c), 2)
    return _rand(s)


@platzhalter("gegner_blaeher")
def _gegner_blaeher():
    # Rund und aufgedunsen, mit hellen Blasen. Die Form sagt "platzt".
    s = _flaeche(34, 34)
    c = 17
    pygame.draw.circle(s, (58, 44, 26), (c, c), 13)
    pygame.draw.circle(s, (126, 96, 52), (c, c), 12)
    pygame.draw.circle(s, (158, 126, 70), (c - 2, c - 3), 9)
    for (bx, by, br) in ((-5, 4, 3), (5, 5, 2), (3, -6, 3), (-6, -4, 2)):
        pygame.draw.circle(s, (196, 178, 96), (c + bx, c + by), br)
        pygame.draw.circle(s, (232, 220, 150), (c + bx - 1, c + by - 1), max(1, br - 2))
    pygame.draw.circle(s, (46, 34, 20), (c + 9, c), 4)      # der kleine Kopf
    pygame.draw.circle(s, K.C_ORANGE, (c + 10, c), 2)
    return _rand(s)


# ── Die Bosse
#
# Gross, und jeder mit einem Merkmal, das seine Faehigkeit ankuendigt:
# der Koloss hat Platten (er stampft), die Mutter einen Sack voller
# Renner (sie ruft), der Brandstifter Tanks und eine brennende Flasche
# (er wirft Feuer). Und jeder mit eigenem Umriss - rund ist schon der
# Blaeher, und ein grosser Blaeher ist kein Boss.

@platzhalter("boss_koloss")
def _boss_koloss():
    s = _flaeche(58, 58)
    c = 29
    pygame.draw.circle(s, (34, 30, 26), (c, c), 24)
    pygame.draw.circle(s, (96, 88, 78), (c, c), 22)
    pygame.draw.circle(s, (128, 118, 102), (c - 2, c - 3), 18)
    # Panzerplatten quer. Sie geben ihm die Schwere, die er im Spiel hat.
    for i, dy in enumerate((-12, -4, 4, 12)):
        breit = 30 - abs(dy)
        pygame.draw.rect(s, (58, 52, 44), (c - breit // 2, c + dy - 2, breit, 4))
        pygame.draw.rect(s, (150, 138, 118), (c - breit // 2, c + dy - 2, breit, 1))
    # Zwei Faeuste vorn - womit er stampft.
    for dy in (-11, 11):
        pygame.draw.circle(s, (44, 38, 32), (c + 15, c + dy), 7)
        pygame.draw.circle(s, (112, 100, 86), (c + 15, c + dy), 6)
        pygame.draw.circle(s, K.C_RUST, (c + 17, c + dy), 2)
    pygame.draw.circle(s, (22, 18, 15), (c + 6, c), 6)
    pygame.draw.circle(s, K.C_RED, (c + 8, c), 3)
    return _rand(s)


@platzhalter("boss_mutter")
def _boss_mutter():
    """Die Mutter. Ein riesiger Brutsack hinten, vorn ein kleiner Leib mit
    langen, spinnigen Armen.

    Die erste Fassung war ein gruenes Ei mit hellen Punkten - so gruen
    wie der Speier und so rund wie der Blaeher, und im Gefecht hielt man
    sie fuer einen grossen Speier. Jetzt ist sie birnenfoermig statt rund
    und fleischig-violett statt gruen. Was im Sack liegt, sind Renner:
    knochenhell, eingerollt, mit dem roten Auge - man sieht ihr also an,
    **was** sie gleich ruft.
    """
    s = _flaeche(48, 48)
    c = 24
    kante, leib, hell = (44, 22, 32), (128, 74, 92), (168, 108, 122)
    # Nachschleppende Straenge hinter dem Sack.
    for dy, lang in ((-8, 6), (0, 8), (8, 6)):
        pygame.draw.line(s, (70, 38, 50), (c - 20, c + dy),
                         (c - 20 - lang, c + dy + (dy // 4)), 2)
    # Der Sack: gross, prall, hinten.
    sack = pygame.Rect(c - 22, c - 16, 30, 32)
    pygame.draw.ellipse(s, kante, sack)
    pygame.draw.ellipse(s, leib, sack.inflate(-3, -3))
    pygame.draw.ellipse(s, hell, sack.inflate(-12, -14).move(-2, -4))
    # Adern ueber den Sack.
    for (a, b) in (((c - 16, c - 9), (c - 6, c - 12)),
                   ((c - 18, c + 4), (c - 8, c + 11)),
                   ((c - 12, c - 2), (c - 3, c + 1))):
        pygame.draw.line(s, (88, 44, 62), a, b, 1)
    # Die Brut im Sack: eingerollte Renner, knochenhell mit rotem Auge.
    for (bx, by) in ((-15, -6), (-9, 4), (-13, 9), (-5, -8), (-3, 5)):
        pygame.draw.ellipse(s, (70, 50, 52), (c + bx - 3, c + by - 2, 8, 6))
        pygame.draw.ellipse(s, (214, 200, 176), (c + bx - 2, c + by - 2, 6, 4))
        pygame.draw.rect(s, (226, 62, 42), (c + bx + 2, c + by - 1, 1, 1))
    # Der Leib vorn: klein gegen den Sack.
    pygame.draw.ellipse(s, kante, (c + 2, c - 8, 14, 16))
    pygame.draw.ellipse(s, (104, 62, 74), (c + 3, c - 7, 12, 14))
    pygame.draw.ellipse(s, (146, 94, 106), (c + 4, c - 6, 7, 6))
    # Vier lange Arme, nach vorn gespreizt, mit Klauen.
    for (x0, y0, x1, y1) in ((c + 8, c - 6, c + 18, c - 15),
                             (c + 8, c + 6, c + 18, c + 15),
                             (c + 5, c - 7, c + 8, c - 19),
                             (c + 5, c + 7, c + 8, c + 19)):
        pygame.draw.line(s, kante, (x0, y0), (x1, y1), 3)
        pygame.draw.line(s, (150, 104, 110), (x0, y0), (x1, y1), 1)
        pygame.draw.rect(s, (226, 214, 190), (x1, y1 - 1, 2, 2))
    # Kopf mit drei Augen.
    pygame.draw.circle(s, (34, 18, 24), (c + 17, c), 5)
    pygame.draw.circle(s, (88, 50, 62), (c + 17, c), 4)
    for (ax, ay) in ((c + 19, c - 2), (c + 20, c), (c + 19, c + 2)):
        pygame.draw.rect(s, (236, 70, 48), (ax, ay, 1, 1))
    return _rand(s)


@platzhalter("boss_brandstifter")
def _boss_brandstifter():
    """Der Brandstifter. Ein Mann in verkohltem Schutzanzug, zwei
    Brennstofftanks auf dem Ruecken, vorn eine brennende Flasche.

    Die erste Fassung war eine glimmende Kugel - so rund wie der Blaeher
    und in derselben Farbe, und man wusste nicht, ob gleich etwas platzt
    oder brennt. Jetzt ist er die einzige Gestalt mit breiten Schultern
    und Tanks, fast schwarz statt orange, und das Feuer sitzt genau dort,
    wo es herkommt: in der Hand, die wirft.
    """
    s = _flaeche(46, 46)
    c = 23
    # Die Tanks auf dem Ruecken, rostrot mit Messingkappen.
    for dy in (-11, 2):
        pygame.draw.rect(s, (40, 18, 12), (c - 19, c + dy - 1, 12, 11),
                         border_radius=3)
        pygame.draw.rect(s, (146, 54, 34), (c - 18, c + dy, 10, 9),
                         border_radius=3)
        pygame.draw.rect(s, (200, 92, 56), (c - 18, c + dy + 1, 10, 2))
        pygame.draw.rect(s, (224, 172, 72), (c - 20, c + dy + 3, 2, 3))
    # Schultern: breit, verkohlt.
    schulter = pygame.Rect(c - 11, c - 14, 22, 28)
    pygame.draw.ellipse(s, (18, 14, 12), schulter)
    pygame.draw.ellipse(s, (74, 62, 52), schulter.inflate(-3, -3))
    pygame.draw.ellipse(s, (106, 90, 74), schulter.inflate(-10, -14).move(-2, -4))
    # Glut in den Rissen des Anzugs - hell genug, dass er auch auf
    # dunklem Boden nicht nur ein Loch ist.
    for (a, b) in (((c - 7, c - 9), (c - 2, c - 5)),
                   ((c - 8, c + 6), (c - 2, c + 9)),
                   ((c + 1, c - 12), (c + 4, c - 8))):
        pygame.draw.line(s, (214, 92, 34), a, b, 2)
        pygame.draw.line(s, (255, 196, 96), a, b, 1)
    # Der Schlauch vom Tank nach vorn.
    pygame.draw.lines(s, (30, 24, 20), False,
                      [(c - 9, c + 7), (c - 2, c + 12), (c + 8, c + 11)], 2)
    # Arme nach vorn: der untere haelt die Flasche.
    pygame.draw.line(s, (26, 20, 18), (c + 2, c - 8), (c + 11, c - 6), 4)
    pygame.draw.line(s, (26, 20, 18), (c + 2, c + 8), (c + 12, c + 7), 4)
    # Die Flasche mit brennendem Lappen. Die Flamme ist sein Zeichen und
    # darf deshalb gross sein: sie sagt, womit er gleich wirft.
    pygame.draw.rect(s, (46, 66, 44), (c + 12, c + 5, 5, 5))
    pygame.draw.rect(s, (104, 140, 92), (c + 13, c + 6, 2, 3))
    pygame.draw.polygon(s, (196, 54, 28), [(c + 16, c + 4), (c + 20, c + 1),
                                           (c + 22, c + 5), (c + 21, c + 11),
                                           (c + 16, c + 10)])
    pygame.draw.polygon(s, (246, 140, 44), [(c + 17, c + 5), (c + 20, c + 3),
                                            (c + 21, c + 6), (c + 20, c + 9),
                                            (c + 17, c + 9)])
    pygame.draw.rect(s, (255, 226, 132), (c + 17, c + 6, 3, 2))
    # Kopf: Gasmaske mit zwei gluehenden Glaesern und dem Filter vorn.
    pygame.draw.circle(s, (14, 12, 10), (c + 4, c - 1), 6)
    pygame.draw.circle(s, (48, 42, 38), (c + 4, c - 1), 5)
    pygame.draw.rect(s, (255, 196, 88), (c + 6, c - 4, 2, 2))
    pygame.draw.rect(s, (255, 196, 88), (c + 6, c + 1, 2, 2))
    pygame.draw.rect(s, (96, 90, 82), (c + 9, c - 2, 3, 3))
    return _rand(s)


@platzhalter("puppe")
def _puppe():
    """Die Zielpuppe im Schiessstand der Lobby.

    Von oben: ein Sandsack auf einem Pfahl, mit einem Querholz als Arme
    und einer aufgemalten Scheibe. Bewusst hell und rund, nichts daran
    sieht aus wie ein Zombie - im Schiessstand soll niemand zoegern, und
    im Gehege daneben soll niemand eine Puppe fuer einen Gegner halten.
    """
    s = _flaeche(28, 28)
    c = 14
    # Das Querholz, unter dem Sack.
    pygame.draw.rect(s, (54, 38, 24), (c - 2, c - 12, 5, 24))
    pygame.draw.rect(s, (112, 80, 48), (c - 1, c - 12, 3, 24))
    # Der Sack.
    pygame.draw.circle(s, (70, 58, 40), (c, c), 9)
    pygame.draw.circle(s, (176, 154, 110), (c, c), 8)
    pygame.draw.circle(s, (206, 186, 140), (c - 2, c - 2), 5)
    # Die Scheibe: rot, weiss, rot.
    pygame.draw.circle(s, (196, 58, 40), (c, c), 6, 2)
    pygame.draw.circle(s, (236, 230, 214), (c, c), 3)
    pygame.draw.circle(s, (196, 58, 40), (c, c), 1)
    # Die Naht, an der er zugebunden ist.
    pygame.draw.line(s, (96, 80, 56), (c + 6, c - 3), (c + 8, c - 5))
    return _rand(s)


@platzhalter("speichel")
def _speichel():
    # Der Spuck des Speiers. Gruen, damit man ihn nicht mit dem eigenen
    # Geschoss verwechselt - im Getuemmel ist das der ganze Unterschied.
    s = _flaeche(10, 6)
    pygame.draw.ellipse(s, (58, 88, 36), (0, 1, 10, 4))
    pygame.draw.ellipse(s, (126, 176, 86), (1, 1, 7, 4))
    pygame.draw.circle(s, (206, 240, 160), (7, 3), 2)
    return s


# ──────────────────────────────── Kleinkram

@platzhalter("geschoss")
def _geschoss():
    s = _flaeche(8, 4)
    pygame.draw.rect(s, (120, 74, 28), (0, 1, 8, 2))
    pygame.draw.rect(s, K.C_AMBER, (3, 1, 5, 2))
    pygame.draw.rect(s, (255, 238, 196), (6, 1, 2, 2))
    return s


def _geschoss_bunt(dunkel, farbe, hell):
    """Eine Leuchtspur aus dem Demo-Shop (K.LADEN["spuren"], seit 0.34.224):
    dieselbe Form wie das gewoehnliche Geschoss."""
    s = _flaeche(8, 4)
    pygame.draw.rect(s, dunkel, (0, 1, 8, 2))
    pygame.draw.rect(s, farbe, (3, 1, 5, 2))
    pygame.draw.rect(s, hell, (6, 1, 2, 2))
    return s


for _spur_id, _spur_farben in K.LADEN["spuren"].items():
    # REGENBOGEN hat kein eigenes Bild: jeder Schuss nimmt eines der anderen.
    platzhalter("geschoss_" + _spur_id)(
        lambda f=_spur_farben or ((90, 90, 90), (255, 255, 255), (255, 255, 255)): _geschoss_bunt(*f))


@platzhalter("muendung")
def _muendung():
    s = _flaeche(20, 20)
    pygame.draw.polygon(s, (255, 226, 160), [(2, 10), (13, 6), (19, 10), (13, 14)])
    pygame.draw.polygon(s, K.C_AMBER, [(2, 10), (11, 7), (16, 10), (11, 13)])
    pygame.draw.circle(s, (255, 244, 214), (5, 10), 3)
    return s


@platzhalter("medkit")
def _medkit():
    s = _flaeche(16, 14)
    pygame.draw.rect(s, (28, 22, 16), (0, 2, 16, 12))
    pygame.draw.rect(s, (214, 210, 196), (1, 3, 14, 10))
    pygame.draw.rect(s, (168, 162, 148), (1, 10, 14, 3))
    pygame.draw.rect(s, K.C_RED, (6, 5, 4, 6))
    pygame.draw.rect(s, K.C_RED, (4, 7, 8, 2))
    pygame.draw.rect(s, (60, 50, 38), (5, 0, 6, 3))
    return _rand(s, (18, 13, 9))


@platzhalter("munikiste")
def _munikiste():
    """Munitionskiste. Bewusst dem Medkit aehnlich im Umriss, aber in
    Messing statt Weiss - man soll auf einen Blick sehen, was da liegt."""
    w, h = K.BILD_MASS["munikiste"]
    s = _flaeche(w, h)
    pygame.draw.rect(s, (28, 22, 16), (0, 2, w, h - 2))
    pygame.draw.rect(s, (122, 96, 44), (1, 3, w - 2, h - 4))
    pygame.draw.rect(s, (168, 136, 66), (1, 3, w - 2, 2))
    pygame.draw.rect(s, (60, 46, 24), (1, h - 4, w - 2, 2))
    for x in range(4, w - 3, 4):            # angedeutete Patronen
        pygame.draw.rect(s, (206, 168, 82), (x, 6, 2, 4))
    pygame.draw.rect(s, (60, 50, 38), (5, 0, 6, 3))
    return _rand(s, (18, 13, 9))


@platzhalter("granate")
def _granate():
    s = _flaeche(10, 10)
    pygame.draw.ellipse(s, (54, 62, 44), (1, 1, 8, 8))
    pygame.draw.ellipse(s, (78, 88, 62), (2, 2, 5, 5))
    pygame.draw.rect(s, (40, 34, 24), (4, 0, 3, 3))
    pygame.draw.rect(s, K.C_AMBER, (4, 1, 2, 1))
    return _rand(s, (16, 12, 8))


@platzhalter("huelse")
def _huelse():
    s = _flaeche(4, 3)
    s.fill((0, 0, 0, 0))
    pygame.draw.rect(s, (146, 112, 46), (0, 0, 4, 3))
    pygame.draw.rect(s, (206, 168, 82), (0, 0, 3, 1))
    return s


# ──────────────────────────────── Waffensymbole
#
# Kleine Seitenansichten fuer Hotbar und Inventar. Sie muessen auf 26 mal 11
# Pixel erkennbar sein, also zaehlt nur die Silhouette: Laenge des Laufs,
# Dicke des Gehaeuses, was oben und was unten heraussteht. Farbe traegt hier
# fast nichts, Form alles.

_W_ST = (44, 37, 29)          # Stahl dunkel
_W_ST_H = (108, 95, 74)       # Stahl hell
_W_HOLZ = (96, 62, 34)        # Schaft
_W_HOLZ_H = (134, 92, 54)


def _waffe(breite=26, hoehe=11):
    return _flaeche(breite, hoehe)


@platzhalter("waffe_repetierer")
def _waffe_repetierer():
    s = _waffe()
    pygame.draw.rect(s, _W_HOLZ, (1, 5, 9, 4))          # Schaft
    pygame.draw.rect(s, _W_HOLZ_H, (1, 5, 9, 1))
    pygame.draw.rect(s, _W_ST, (9, 4, 7, 4))            # Verschluss
    pygame.draw.rect(s, _W_ST_H, (9, 4, 7, 1))
    pygame.draw.rect(s, _W_ST, (16, 5, 9, 2))           # Lauf
    pygame.draw.rect(s, _W_ST_H, (16, 5, 9, 1))
    pygame.draw.rect(s, _W_ST, (14, 2, 2, 3))           # Kammerstengel
    pygame.draw.rect(s, _W_ST, (11, 8, 2, 3))           # Abzugsbuegel
    return s


@platzhalter("waffe_sturm")
def _waffe_sturm():
    s = _waffe()
    pygame.draw.rect(s, _W_ST, (1, 4, 6, 3))            # Schulterstuetze
    pygame.draw.rect(s, _W_ST, (7, 3, 10, 5))           # Gehaeuse
    pygame.draw.rect(s, _W_ST_H, (7, 3, 10, 1))
    pygame.draw.rect(s, _W_ST, (8, 1, 7, 2))            # Tragegriff
    pygame.draw.rect(s, _W_ST, (17, 4, 8, 2))           # Lauf
    pygame.draw.rect(s, _W_ST_H, (17, 4, 8, 1))
    pygame.draw.rect(s, (60, 52, 40), (10, 8, 4, 3))    # Magazin
    pygame.draw.rect(s, K.C_AMBER, (10, 10, 4, 1))
    pygame.draw.rect(s, _W_ST, (15, 8, 2, 2))
    return s


@platzhalter("waffe_schrot")
def _waffe_schrot():
    s = _waffe()
    pygame.draw.rect(s, _W_HOLZ, (1, 5, 8, 5))          # dicker Schaft
    pygame.draw.rect(s, _W_HOLZ_H, (1, 5, 8, 1))
    pygame.draw.rect(s, _W_ST, (9, 4, 5, 4))
    pygame.draw.rect(s, _W_ST, (14, 3, 11, 3))          # Lauf oben
    pygame.draw.rect(s, _W_ST_H, (14, 3, 11, 1))
    pygame.draw.rect(s, (66, 56, 44), (14, 6, 9, 2))    # Vorderschaft
    pygame.draw.rect(s, _W_ST, (10, 8, 2, 3))
    return s


@platzhalter("waffe_scharf")
def _waffe_scharf():
    s = _waffe()
    pygame.draw.rect(s, _W_HOLZ, (0, 5, 8, 4))
    pygame.draw.rect(s, _W_HOLZ_H, (0, 5, 8, 1))
    pygame.draw.rect(s, _W_ST, (8, 4, 6, 4))
    pygame.draw.rect(s, _W_ST, (14, 5, 12, 2))          # sehr langer Lauf
    pygame.draw.rect(s, _W_ST_H, (14, 5, 12, 1))
    pygame.draw.rect(s, (30, 26, 20), (9, 1, 9, 3))     # Zielfernrohr
    pygame.draw.rect(s, K.C_TEAL_DK, (16, 2, 2, 1))     # Linse
    pygame.draw.rect(s, _W_ST, (20, 7, 1, 4))           # Zweibein
    pygame.draw.rect(s, _W_ST, (23, 7, 1, 4))
    pygame.draw.rect(s, _W_ST, (10, 8, 2, 3))
    return s


@platzhalter("waffe_granate")
def _waffe_granate():
    s = _waffe()
    pygame.draw.ellipse(s, (54, 62, 44), (8, 2, 10, 8))
    pygame.draw.ellipse(s, (78, 88, 62), (10, 3, 5, 4))
    for y in (4, 7):                                     # Rillen
        pygame.draw.rect(s, (38, 44, 32), (9, y, 8, 1))
    pygame.draw.rect(s, (40, 34, 24), (12, 0, 3, 3))    # Zuender
    pygame.draw.rect(s, K.C_AMBER, (12, 1, 2, 1))
    pygame.draw.rect(s, (92, 80, 60), (15, 1, 4, 1))    # Buegel
    return s


def _figur_boden(rumpf=None, kante=None):
    """Die liegende Gestalt, in den Farben einer Mannschaft.

    Auch am Boden muss man sehen, zu wem jemand gehoert - sonst rennt man
    quer ueber die Karte, um einem Gegner aufzuhelfen.
    """
    rumpf = rumpf or K.C_HULL_DK
    kante = kante or K.C_HULL_SH
    s = _flaeche(28, 28)
    c = 14
    pygame.draw.ellipse(s, (58, 22, 18), (4, 9, 20, 11))          # Lache
    pygame.draw.ellipse(s, (74, 28, 22), (7, 11, 14, 7))
    koerper = pygame.Rect(c - 9, c - 4, 18, 9)
    pygame.draw.ellipse(s, kante, koerper)
    pygame.draw.ellipse(s, rumpf, koerper.inflate(-3, -3))
    pygame.draw.circle(s, rumpf, (c - 8, c + 1), 4)
    pygame.draw.circle(s, kante, (c - 8, c + 1), 4, 1)
    pygame.draw.line(s, kante, (c - 1, c - 3), (c + 6, c - 7), 3)
    pygame.draw.line(s, kante, (c - 1, c + 4), (c + 7, c + 6), 3)
    return _rand(s, (16, 11, 8))


@platzhalter("spieler_boden")
def _spieler_boden():
    """Wer am Boden liegt. Muss sich auf einen Blick von einem Stehenden
    unterscheiden, auch fuer den Gegner auf der anderen Seite des Raums.

    Drei Unterschiede, die schon einzeln reichen wuerden: die Gestalt
    liegt quer statt aufrecht, sie hat keine Waffe in der Hand, und unter
    ihr steht eine dunkle Blutlache. Dazu ist sie merklich kleiner - eine
    liegende Gestalt nimmt von oben weniger Flaeche ein."""
    return _figur_boden()


@platzhalter("waffe_rauch")
def _waffe_rauch():
    s = _waffe()
    # Buechse statt Kugel, damit man sie in der Hotbar nicht mit der
    # Sprenggranate verwechselt. Heller Kopf, graue Schwaden.
    pygame.draw.rect(s, (96, 100, 96), (9, 2, 9, 8))
    pygame.draw.rect(s, (132, 138, 132), (10, 3, 3, 6))
    pygame.draw.rect(s, (40, 34, 24), (12, 0, 3, 3))     # Zuender
    pygame.draw.rect(s, K.C_CREAM, (12, 1, 2, 1))
    for x in (19, 21, 23):                               # Schwaden
        pygame.draw.rect(s, (168, 166, 160), (x, 3 + (x % 3), 1, 2))
    return s


@platzhalter("rauchgranate")
def _rauchgranate():
    s = _flaeche(10, 10)
    pygame.draw.ellipse(s, (92, 96, 92), (1, 1, 8, 8))
    pygame.draw.ellipse(s, (146, 150, 146), (2, 2, 5, 5))
    pygame.draw.rect(s, (40, 34, 24), (4, 0, 3, 3))
    pygame.draw.rect(s, K.C_CREAM, (4, 1, 2, 1))
    return _rand(s, (16, 12, 8))


@platzhalter("waffe_molotov")
def _waffe_molotov():
    s = _waffe()
    # Eine Flasche in der Seitenansicht: Bauch, Schulter, Hals, Lappen.
    # In der Hotbar muss man sie von der Buechse der Rauchgranate
    # unterscheiden koennen, und das schafft die Form des Halses.
    pygame.draw.rect(s, (46, 66, 44), (8, 3, 9, 7))
    pygame.draw.rect(s, (84, 116, 78), (9, 4, 7, 5))
    pygame.draw.rect(s, (132, 168, 120), (9, 4, 7, 1))     # Glanz oben
    pygame.draw.rect(s, (46, 66, 44), (17, 4, 3, 5))       # Schulter
    pygame.draw.rect(s, (38, 52, 38), (20, 5, 4, 3))       # Hals
    pygame.draw.rect(s, K.C_CREAM, (24, 4, 2, 4))          # Lappen
    pygame.draw.rect(s, (236, 150, 44), (25, 3, 1, 2))     # Flamme
    pygame.draw.rect(s, (252, 214, 120), (25, 3, 1, 1))
    return s


@platzhalter("molotov")
def _molotov():
    s = _flaeche(10, 10)
    pygame.draw.ellipse(s, (52, 74, 48), (1, 2, 8, 6))
    pygame.draw.ellipse(s, (96, 130, 88), (2, 3, 5, 3))
    pygame.draw.rect(s, (38, 52, 38), (4, 0, 3, 3))        # Hals mit Lappen
    pygame.draw.rect(s, K.C_CREAM, (4, 0, 3, 1))
    pygame.draw.rect(s, (240, 164, 56), (5, 0, 1, 1))
    return _rand(s, (16, 12, 8))


@platzhalter("waffe_rakete")
def _waffe_rakete():
    s = _waffe()
    pygame.draw.rect(s, (62, 58, 48), (2, 3, 19, 6))       # Rohr
    pygame.draw.rect(s, (104, 96, 78), (3, 4, 17, 2))
    pygame.draw.rect(s, (18, 16, 14), (2, 4, 2, 4))        # hinten offen
    pygame.draw.polygon(s, (150, 62, 40), [(20, 2), (25, 5), (25, 6), (20, 9)])
    pygame.draw.rect(s, (214, 96, 56), (21, 5, 3, 2))      # Sprengkopf
    pygame.draw.rect(s, (48, 44, 38), (8, 9, 4, 2))        # Griff
    return s


@platzhalter("flugrakete")
def _flugrakete():
    s = _flaeche(16, 8)
    pygame.draw.rect(s, (86, 80, 66), (3, 2, 9, 4))        # Koerper
    pygame.draw.rect(s, (140, 130, 106), (3, 2, 9, 1))
    pygame.draw.polygon(s, (170, 70, 44), [(12, 1), (15, 4), (12, 6)])
    pygame.draw.polygon(s, (52, 48, 40), [(3, 1), (0, 0), (0, 7), (3, 6)])
    pygame.draw.rect(s, (252, 208, 120), (0, 3, 2, 2))     # Strahl hinten
    return _rand(s, (16, 12, 8))


@platzhalter("minirakete_flug")
def _minirakete_flug():
    """Eine Rakete des Raketenbuendels im Flug (seit 0.34.64): schlanker
    Koerper, rote Spitze, Flossen hinten und eine helle Flamme - so liest man
    sie als Rakete und nicht als Splitter."""
    s = _flaeche(18, 8)
    pygame.draw.rect(s, (255, 236, 170), (0, 3, 3, 2))       # Flamme
    pygame.draw.rect(s, (255, 150, 60), (2, 3, 2, 2))
    pygame.draw.polygon(s, (60, 58, 50), [(5, 3), (3, 0), (7, 3)])     # Flossen
    pygame.draw.polygon(s, (60, 58, 50), [(5, 4), (3, 7), (7, 4)])
    pygame.draw.rect(s, (150, 146, 130), (4, 2, 10, 4))      # Koerper
    pygame.draw.rect(s, (196, 192, 176), (4, 2, 10, 1))
    pygame.draw.polygon(s, (200, 70, 44), [(14, 2), (17, 4), (14, 5)])   # Spitze
    return _rand(s, (16, 12, 8))


@platzhalter("nagel_flug")
def _nagel_flug():
    """Ein Nagel des Naglers im Flug (seit 0.34.66): Schaft und Kopf."""
    s = _flaeche(9, 3)
    pygame.draw.line(s, (150, 152, 156), (1, 1), (7, 1))
    pygame.draw.line(s, (96, 98, 102), (0, 0), (0, 2))
    s.set_at((8, 1), (200, 204, 210))
    return s


@platzhalter("nagel_steckt")
def _nagel_steckt():
    """Ein Nagel, der in der Wand steckt: nur der Kopf und ein Stueck."""
    s = _flaeche(7, 3)
    pygame.draw.line(s, (120, 122, 126), (0, 1), (4, 1))
    pygame.draw.line(s, (60, 62, 66), (4, 0), (4, 2))
    return s


@platzhalter("wurfmesser_flug")
def _wurfmesser_flug():
    """Wurfmesser im Flug und am Boden (seit 0.34.67): Griff und Klinge."""
    s = _flaeche(13, 5)
    pygame.draw.rect(s, (40, 36, 32), (0, 1, 4, 3))
    pygame.draw.rect(s, (120, 124, 130), (4, 0, 1, 5))
    pygame.draw.polygon(s, (196, 200, 208), [(5, 1), (11, 1), (12, 2), (5, 3)])
    pygame.draw.line(s, (236, 240, 246), (5, 1), (10, 1))
    return s


@platzhalter("speer_flug")
def _speer_flug():
    """Der Speer (seit 0.34.67): langer Holzschaft, Eisenspitze."""
    s = _flaeche(30, 5)
    pygame.draw.rect(s, (120, 86, 52), (0, 2, 24, 1))
    pygame.draw.rect(s, (156, 116, 72), (0, 1, 24, 1))
    pygame.draw.polygon(s, (150, 154, 160), [(23, 0), (29, 2), (23, 4)])
    return s


@platzhalter("schneeball_flug")
def _schneeball_flug():
    s = _flaeche(7, 7)
    pygame.draw.circle(s, (196, 202, 212), (3, 3), 3)
    pygame.draw.circle(s, (244, 246, 252), (2, 2), 2)
    return s


@platzhalter("gas_flug")
def _gas_flug():
    """Die Gasdose (seit 0.34.67): olivgruen mit gelbem Band."""
    s = _flaeche(9, 9)
    pygame.draw.rect(s, (70, 78, 44), (1, 1, 7, 7))
    pygame.draw.rect(s, (104, 116, 64), (2, 2, 5, 5))
    pygame.draw.rect(s, (200, 214, 80), (1, 4, 7, 1))
    return s


@platzhalter("haftladung_flug_an")
def _haftladung_flug_an():
    """Die Haftladung, wenn ihr Licht aufblinkt (seit 0.34.67)."""
    s = _haftladung_flug().copy()
    pygame.draw.circle(s, (255, 70, 50), (4, 4), 2)
    s.set_at((4, 3), (255, 200, 180))
    return s


@platzhalter("emp_flug_an")
def _emp_flug_an():
    s = _emp_flug().copy()
    pygame.draw.circle(s, (140, 240, 255), (4, 4), 2)
    s.set_at((4, 3), (240, 255, 255))
    return s


@platzhalter("geschuetz_oben")
def _geschuetz_oben():
    """Die Selbstschussanlage von oben (seit 0.34.69): Dreibein, Kasten,
    Lauf nach rechts (dorthin dreht sie sich)."""
    s = _flaeche(20, 20)
    for ende in ((2, 3), (2, 17), (17, 10)):
        pygame.draw.line(s, (52, 52, 48), (10, 10), ende, 2)
    pygame.draw.rect(s, (70, 76, 62), (5, 6, 9, 8))
    pygame.draw.rect(s, (104, 112, 90), (6, 7, 7, 2))
    pygame.draw.rect(s, (40, 40, 38), (13, 9, 7, 2))
    s.set_at((9, 10), (220, 60, 50))
    return _rand(s, (16, 12, 8))


@platzhalter("kanister")
def _kanister():
    """Ein roter Benzinkanister von oben (seit 0.34.69)."""
    s = _flaeche(12, 16)
    pygame.draw.rect(s, (150, 36, 30), (1, 2, 10, 13))
    pygame.draw.rect(s, (196, 60, 46), (2, 3, 8, 3))
    pygame.draw.line(s, (100, 24, 20), (2, 8), (9, 13))
    pygame.draw.rect(s, (60, 58, 54), (7, 0, 3, 3))
    return _rand(s, (16, 12, 8))


@platzhalter("stacheldraht")
def _stacheldraht():
    """Ein Streifen Stacheldraht (seit 0.34.69): zwei Schlingen mit Dornen."""
    s = _flaeche(64, 10)
    for y0 in (3, 6):
        for x in range(0, 64, 2):
            y = y0 + (1 if (x // 4) % 2 else -1)
            s.set_at((x, max(0, min(9, y))), (140, 140, 136))
    for x in range(3, 64, 6):
        pygame.draw.line(s, (170, 170, 166), (x, 2), (x + 2, 7))
    return s


def _tellermine(scharf: bool) -> pygame.Surface:
    """Die Druckplatte (seit 0.34.202 neu, gewuenscht: "Sprengfallen gefallen
    mir visuell ueberhaupt nicht"): eine vergrabene Tellermine - ein Ring
    aufgeworfener Erde, darin der Deckel mit Druckstift. Scharf leuchtet der
    Stift rot."""
    s = _flaeche(16, 16)
    r = random.Random(69)
    for _ in range(60):
        a = r.uniform(0.0, 2.0 * math.pi)
        d = r.uniform(5.0, 7.6)
        farbe = r.choice(((92, 80, 58), (104, 90, 64), (80, 70, 50), (116, 102, 74)))
        s.set_at((int(8 + math.cos(a) * d), int(8 + math.sin(a) * d)), farbe + (230,))
    pygame.draw.circle(s, (58, 62, 46), (8, 8), 5)
    pygame.draw.circle(s, (72, 78, 58), (8, 8), 4)
    pygame.draw.circle(s, (48, 52, 38), (8, 8), 4, 1)
    for p in ((6, 5), (5, 6), (7, 5)):
        s.set_at(p, (98, 104, 80))                 # Lichtkante oben links
    for p in ((10, 10), (4, 9), (11, 6)):
        s.set_at(p, (96, 84, 60))                  # Erde auf dem Deckel
    pygame.draw.rect(s, (230, 60, 40) if scharf else (40, 42, 32), (7, 7, 2, 2))
    s.set_at((8, 7), (255, 200, 160) if scharf else (150, 150, 130))
    return s


def _stolperdraht(scharf: bool) -> pygame.Surface:
    """Der Stolperdraht (seit 0.34.202 mit Draht im Bild - vorher sah man nur
    die Ladung, und keiner verstand die Falle): zwei Pfloecke, dazwischen ein
    duenner, leicht durchhaengender Draht, am einen Pflock die Ladung.
    Senkrecht gezeichnet: um den Winkel der Falle gedreht liegt er dort, wo
    er ausloest (ausruestung.Sprengfalle.draht_enden)."""
    lang = int(K.AUSRUESTUNG["sprengfalle"]["draht"])
    s = _flaeche(12, lang + 4)
    x, oben, unten = 6, 2, lang + 1
    for y in range(oben + 2, unten - 1):
        dx = int(round(math.sin((y - oben) / float(unten - oben) * math.pi) * 0.8))
        s.set_at((x + dx, y), (240, 240, 226, 220) if y % 7 == 0 else (196, 196, 184, 150))
    for y in (oben, unten - 2):
        pygame.draw.rect(s, (88, 64, 40), (x - 1, y, 3, 3))
        s.set_at((x - 1, y), (120, 92, 60))
    pygame.draw.rect(s, (70, 78, 48), (x + 1, oben, 5, 7))
    pygame.draw.rect(s, (90, 98, 62), (x + 2, oben + 1, 2, 5))
    pygame.draw.line(s, (40, 44, 30), (x + 1, oben + 3), (x + 5, oben + 3))
    s.set_at((x + 3, oben), (255, 80, 50) if scharf else (150, 150, 130))
    if scharf:
        s.set_at((x + 4, oben), (230, 60, 40))
    return s


@platzhalter("sprengfalle_platte")
def _sprengfalle_platte():
    return _tellermine(False)


@platzhalter("sprengfalle_platte_scharf")
def _sprengfalle_platte_scharf():
    return _tellermine(True)


@platzhalter("sprengfalle_draht")
def _sprengfalle_draht():
    return _stolperdraht(False)


@platzhalter("sprengfalle_draht_scharf")
def _sprengfalle_draht_scharf():
    return _stolperdraht(True)


@platzhalter("sanitasche")
def _sanitasche():
    """Die Sanitasche am Boden (seit 0.34.69): weiss mit rotem Kreuz."""
    s = _flaeche(12, 10)
    pygame.draw.rect(s, (220, 214, 200), (0, 1, 12, 9))
    pygame.draw.rect(s, (190, 40, 36), (5, 2, 2, 7))
    pygame.draw.rect(s, (190, 40, 36), (3, 4, 6, 2))
    return _rand(s, (16, 12, 8))


@platzhalter("laser_flug")
def _laser_flug():
    """Ein Schuss des Spiegellasers (seit 0.34.68): tuerkis, heller Kern."""
    s = _flaeche(14, 3)
    pygame.draw.rect(s, (60, 190, 190), (0, 0, 14, 3))
    pygame.draw.line(s, (220, 255, 250), (1, 1), (13, 1))
    return s


@platzhalter("kugelblitz_flug")
def _kugelblitz_flug():
    """Die Energiekugel des Kugelblitzes (seit 0.34.68)."""
    s = _flaeche(15, 15)
    pygame.draw.circle(s, (40, 120, 130, 120), (7, 7), 7)
    pygame.draw.circle(s, (90, 230, 220), (7, 7), 5)
    pygame.draw.circle(s, (230, 255, 252), (7, 7), 3)
    return s


@platzhalter("haftladung_flug")
def _haftladung_flug():
    """Die Haftladung (seit 0.34.65): ein gruener Klebering um eine
    dunkle Ladung mit rotem Licht - so sieht man sie auch am Blech."""
    s = _flaeche(9, 9)
    pygame.draw.circle(s, (126, 168, 80), (4, 4), 4)
    pygame.draw.circle(s, (40, 44, 40), (4, 4), 3)
    pygame.draw.circle(s, (70, 76, 68), (3, 3), 1)
    s.set_at((5, 5), (230, 60, 50))
    return s


@platzhalter("emp_flug")
def _emp_flug():
    """Die EMP-Granate (seit 0.34.65): Keramik mit blauem Kern."""
    s = _flaeche(9, 9)
    pygame.draw.circle(s, (60, 64, 72), (4, 4), 4)
    pygame.draw.circle(s, (176, 180, 186), (4, 4), 3)
    pygame.draw.circle(s, (80, 200, 230), (4, 4), 1)
    s.set_at((4, 3), (200, 250, 255))
    return s


@platzhalter("nagel")
def _nagel():
    """Ein Kraehenfuss (seit 0.34.65): drei Spitzen, eine nach oben."""
    s = _flaeche(5, 5)
    pygame.draw.line(s, (120, 122, 124), (0, 4), (2, 2))
    pygame.draw.line(s, (120, 122, 124), (4, 4), (2, 2))
    pygame.draw.line(s, (150, 152, 154), (2, 0), (2, 2))
    s.set_at((2, 2), (200, 202, 204))
    return s


@platzhalter("rpg_kiste")
def _rpg_kiste():
    s = _flaeche(18, 14)
    pygame.draw.rect(s, (44, 48, 40), (0, 2, 18, 10))
    pygame.draw.rect(s, (72, 78, 64), (1, 3, 16, 8))
    pygame.draw.rect(s, (34, 36, 30), (1, 6, 16, 1))
    # Das Rohr obendrauf, damit man sie nicht mit einer Munikiste
    # verwechselt - eine Rakete liegt einmal in der Runde.
    pygame.draw.rect(s, (86, 80, 66), (2, 0, 12, 3))
    pygame.draw.polygon(s, (170, 70, 44), [(14, 0), (17, 1), (14, 3)])
    return _rand(s, (16, 12, 8))


@platzhalter("waffe_lmg")
def _waffe_lmg():
    s = _waffe()
    # Gross und schwer: langer dicker Lauf, Kastenmagazin darunter,
    # Zweibein vorn, breiter Schaft hinten. In der Hotbar muss man es
    # vom Scharfschuetzen unterscheiden koennen, und das schafft die
    # Dicke, nicht die Laenge.
    pygame.draw.rect(s, (48, 44, 38), (1, 3, 8, 5))        # Schaft
    pygame.draw.rect(s, (84, 78, 66), (2, 4, 6, 2))
    pygame.draw.rect(s, (92, 86, 70), (7, 3, 15, 5))       # Gehaeuse und Lauf
    pygame.draw.rect(s, (146, 136, 110), (7, 3, 15, 1))
    pygame.draw.rect(s, (44, 48, 44), (9, 8, 6, 3))        # Kastenmagazin
    pygame.draw.rect(s, (30, 28, 24), (22, 2, 3, 7))       # Muendungsbremse
    pygame.draw.line(s, (40, 38, 32), (18, 3), (21, 0))    # Zweibein
    pygame.draw.line(s, (40, 38, 32), (18, 8), (21, 10))
    return s


@platzhalter("waffe_c4")
def _waffe_c4():
    s = _flaeche(26, 11)
    pygame.draw.rect(s, (30, 34, 31), (2, 2, 17, 8))
    pygame.draw.rect(s, (74, 82, 66), (3, 3, 14, 6))
    pygame.draw.rect(s, (120, 130, 95), (5, 4, 8, 3))
    pygame.draw.line(s, (166, 54, 35), (19, 5), (23, 2), 2)
    pygame.draw.rect(s, (48, 44, 38), (20, 6, 5, 3))
    return s


@platzhalter("waffe_detonator")
def _waffe_detonator():
    s = _flaeche(26, 11)
    pygame.draw.rect(s, (30, 32, 31), (5, 1, 16, 10))
    pygame.draw.rect(s, (76, 82, 74), (6, 2, 14, 8))
    pygame.draw.rect(s, (190, 42, 30), (10, 3, 6, 4))
    pygame.draw.rect(s, (234, 85, 53), (11, 4, 4, 2))
    pygame.draw.line(s, (44, 48, 42), (7, 10), (4, 11), 1)
    pygame.draw.line(s, (44, 48, 42), (18, 10), (21, 11), 1)
    return s


@platzhalter("waffe_detonator_bereit")
def _waffe_detonator_bereit():
    s = _waffe_detonator()
    pygame.draw.rect(s, (28, 104, 91), (10, 3, 6, 4))
    pygame.draw.rect(s, (89, 246, 190), (11, 4, 4, 2))
    pygame.draw.line(s, (151, 255, 218), (12, 3), (14, 3), 1)
    return s


@platzhalter("c4_brick")
def _c4_brick():
    s = _flaeche(12, 8)
    pygame.draw.rect(s, (29, 32, 28), (0, 1, 12, 7))
    pygame.draw.rect(s, (73, 82, 64), (1, 0, 10, 6))
    pygame.draw.rect(s, (111, 122, 88), (2, 1, 4, 2))
    pygame.draw.line(s, (190, 48, 32), (8, 1), (10, 0), 1)
    return _rand(s, (12, 9, 6))


@platzhalter("waffe_blend")
def _waffe_blend():
    s = _waffe()
    # Eine glatte helle Walze mit Buegel. In der Hotbar muss sie sich von
    # der Buechse der Rauchgranate und der Flasche unterscheiden - das
    # macht hier die durchgehend helle Flaeche ohne Aufsatz.
    pygame.draw.rect(s, (110, 114, 118), (7, 3, 13, 6))
    pygame.draw.rect(s, (176, 182, 188), (8, 4, 11, 4))
    pygame.draw.rect(s, (232, 238, 244), (8, 4, 11, 1))
    pygame.draw.rect(s, (54, 56, 60), (20, 4, 3, 4))       # Kopf
    pygame.draw.rect(s, (236, 232, 200), (23, 5, 2, 2))    # Zuender
    pygame.draw.rect(s, (54, 56, 60), (10, 1, 7, 2))       # Buegel
    return s


@platzhalter("blendgranate")
def _blendgranate():
    s = _flaeche(10, 10)
    pygame.draw.ellipse(s, (108, 112, 116), (1, 2, 8, 6))
    pygame.draw.ellipse(s, (182, 188, 194), (2, 3, 5, 3))
    pygame.draw.rect(s, (52, 54, 58), (4, 0, 3, 3))
    pygame.draw.rect(s, (240, 238, 210), (4, 0, 2, 1))
    return _rand(s, (16, 12, 8))


@platzhalter("waffe_brecheisen")
def _waffe_brecheisen():
    s = _waffe()
    for x in range(4, 22):                               # Schaft, leicht schraeg
        pygame.draw.rect(s, K.C_RUST, (x, 7 - (x - 4) // 5, 1, 2))
    pygame.draw.rect(s, (188, 82, 44), (4, 7, 16, 1))
    pygame.draw.polygon(s, K.C_RUST, [(21, 4), (25, 2), (25, 4), (22, 6)])
    pygame.draw.rect(s, K.C_RUST, (2, 6, 3, 4))          # gebogenes Ende
    pygame.draw.rect(s, (60, 26, 14), (2, 9, 3, 1))
    return s


# ──────────────────────────────── Schatten und Dekale
#
# Diese fuenf sitzen nicht auf einer Kachel und haben keine feste Groesse:
# das Spiel rechnet sie von ihrem Basismass auf das um, was es gerade
# braucht. Wer sie ersetzt, malt deshalb eine Form, keine feste Groesse.
# Welcher Wert zum Basismass gehoert, steht in K.DEKAL.

@platzhalter("schatten")
def _schatten():
    """Weicher Fleck unter jedem Wesen. Drei gestaffelte Ovale, damit der
    Rand ausfranst statt hart abzubrechen."""
    w, h = K.BILD_MASS["schatten"]
    s = _flaeche(w, h)
    innen = pygame.Rect(2, 2, w - 4, h - 4)
    pygame.draw.ellipse(s, (0, 0, 0, 42), innen.inflate(4, 3))
    pygame.draw.ellipse(s, (0, 0, 0, 78), innen)
    pygame.draw.ellipse(s, (0, 0, 0, 104), innen.inflate(-4, -2))
    return s


@platzhalter("blut")
def _blut():
    """Was liegen bleibt, wo ein Wesen gestorben ist: eine Lache in der
    Mitte, Spritzer drumherum (seit 0.34.33, vorher nur verstreute Punkte).

    Schattiert wird nur ueber die Deckkraft, nicht ueber die Farbe: der
    Renderer faerbt den Fleck je Blut um (K.BLUT) und behaelt dabei nur
    das Alpha - eine dunklere Mitte aus Farbe ginge dabei verloren."""
    w, h = K.BILD_MASS["blut"]
    s = _flaeche(w, h)
    r = random.Random(9)
    mx, my = w / 2.0, h / 2.0
    # Der Rand der Lache zuerst, duenn, dann die dichte Mitte darauf.
    for deck, anzahl, groesse in ((120, 7, (7, 12)), (205, 5, (5, 9))):
        for _ in range(anzahl):
            bw, bh = r.randrange(*groesse), r.randrange(groesse[0] - 1, groesse[1] - 2)
            x, y = mx + r.uniform(-3.5, 3.5), my + r.uniform(-3.0, 3.0)
            pygame.draw.ellipse(s, (*K.C_BLUT, deck),
                                (int(x - bw / 2), int(y - bh / 2), bw, bh))
    for _ in range(11):
        winkel = r.uniform(0.0, 6.283)
        weit = r.uniform(7.5, min(mx, my) - 1.5)
        x, y = mx + math.cos(winkel) * weit, my + math.sin(winkel) * weit
        pygame.draw.circle(s, (*K.C_BLUT, r.randrange(110, 200)), (int(x), int(y)),
                           r.randrange(1, 3))
    return s


@platzhalter("brandfleck")
def _brandfleck():
    """Russfleck, den eine Granate hinterlaesst. Dicht in der Mitte, nach
    aussen immer duenner, damit kein Kreis mit hartem Rand entsteht."""
    w, h = K.BILD_MASS["brandfleck"]
    r = w // 2
    s = _flaeche(w, h)
    rnd = random.Random(r)
    for _ in range(int(r * 1.8)):
        winkel = rnd.uniform(0, 6.283)
        ab = rnd.uniform(0, 1.0) ** 0.6 * r
        x = int(r + math.cos(winkel) * ab)
        y = int(r + math.sin(winkel) * ab)
        dunkelheit = int(150 * (1.0 - ab / r))
        pygame.draw.circle(s, (14, 10, 8, dunkelheit), (x, y),
                           rnd.randrange(2, 7))
    return s


# ──────────────────────────────── Oberseiten stehender Kacheln
#
# Seit 0.34.3 stehen Waende und Barrikaden (K.STEHEN): die Seiten zeichnet
# der Renderer, hier ist nur, was man von oben sieht. Bewusst deutlich
# anders als der Boden daneben - heller Rand, dunkle Fugen -, denn genau
# unter dem Auge gibt es keine Seite, die die Hoehe verraet.

def _krone(grund, fuge, licht, schatten, seed, steine=True):
    s = _flaeche(T, T)
    s.fill(grund)
    r = random.Random(seed)
    if steine:
        # Zwei Lagen versetzter Steine, wie eine Mauerkrone.
        for reihe, y in enumerate((0, T // 2)):
            pygame.draw.line(s, fuge, (0, y), (T - 1, y))
            versatz = 0 if reihe == 0 else T // 4
            for x in range(versatz, T, T // 2):
                pygame.draw.line(s, fuge, (x, y), (x, y + T // 2 - 1))
    _koerner(s, licht, 14, seed)
    _koerner(s, schatten, 10, seed + 1)
    for _ in range(3):
        x, y = r.randrange(2, T - 6), r.randrange(2, T - 4)
        pygame.draw.line(s, schatten, (x, y), (x + r.randrange(2, 5), y + 1))
    # Keine Kante je Kachel: eine Mauer aus zehn Kacheln saehe sonst aus
    # wie zehn Kisten. Die Kante zieht der Renderer um die ganze Mauer.
    return s


@platzhalter("wand_oben")
def _wand_oben():
    """Die Blechwand von oben: Plattenstoesse und Nieten."""
    s = _krone(K.C_WAND_OBEN, K.C_WAND_KANTE, (128, 108, 82), (46, 37, 27),
               71, steine=False)
    for x in (4, T // 2 + 4, T - 5):
        for y in (4, T - 5):
            s.set_at((x, y), (150, 130, 100))
    return s


@platzhalter("sand_wand_oben")
def _sand_wand_oben():
    """Lehm von oben: Steinlagen, rotbrauner als der Sand daneben."""
    return _krone((152, 116, 78), (92, 68, 46), (194, 160, 114), (82, 61, 42), 73)


@platzhalter("schnee_fels_oben")
def _schnee_fels_oben():
    """Fels von oben, mit Schneeflecken. Dunkel wie der Fels selbst: eine
    weisse Kappe (erster Versuch) war vom Schnee am Boden kaum zu trennen."""
    s = _krone((70, 94, 112), (40, 58, 74), (120, 148, 166), (36, 52, 66), 77)
    r = random.Random(79)
    for _ in range(5):
        x, y = r.randrange(1, T - 8), r.randrange(1, T - 5)
        pygame.draw.ellipse(s, (205, 224, 232), (x, y, r.randrange(4, 8), r.randrange(2, 4)))
    return s


@platzhalter("kiste_oben")
def _kiste_oben():
    """Der Frachtkasten von oben: Deckel aus Brettern, Spannband, Ecken."""
    b = 24
    s = _flaeche(b, b)
    s.fill(K.C_HULL)
    for y in (6, 12, 18):
        pygame.draw.line(s, K.C_HULL_DK, (1, y), (b - 2, y))
    pygame.draw.rect(s, K.C_HULL_SH, (b // 2 - 1, 0, 3, b))
    pygame.draw.rect(s, (150, 132, 96), (b // 2 - 1, 0, 1, b))
    pygame.draw.rect(s, K.C_AMBER, (3, 3, 5, 2))
    pygame.draw.rect(s, (22, 16, 11), s.get_rect(), 1)
    pygame.draw.line(s, (206, 190, 150), (1, 1), (b - 2, 1))
    return s


@platzhalter("sand_kiste_oben")
def _sand_kiste_oben():
    """Das Fass von oben: runder Deckel, Rand, Spundloch."""
    b = 22
    s = _flaeche(b, b)
    m = b // 2
    pygame.draw.circle(s, (62, 50, 34), (m, m), m)
    pygame.draw.circle(s, (132, 106, 66), (m, m), m - 2)
    pygame.draw.circle(s, (100, 80, 52), (m, m), m - 5, 1)
    pygame.draw.arc(s, (176, 148, 98), (2, 2, b - 4, b - 4), 1.6, 3.4, 1)
    pygame.draw.circle(s, (40, 30, 20), (m + 4, m - 3), 2)
    return s


def _fels_oben_basis(seed):
    """Sandstein von oben (seit 0.34.6): Platten mit Rissen, Flechten und
    Sand in den Mulden. Heller als die Seiten, die Sonne steht hoch."""
    r = random.Random(seed)
    s = _flaeche(T, T)
    s.fill((136, 100, 76))
    for _ in range(r.randrange(4, 7)):            # Platten, mal heller, mal dunkler
        x, y = r.randrange(-6, T - 6), r.randrange(-6, T - 6)
        ton = r.choice(((146, 108, 82), (126, 92, 70), (140, 104, 78), (120, 88, 68)))
        pygame.draw.ellipse(s, ton, (x, y, r.randrange(10, 20), r.randrange(8, 16)))
    for _ in range(r.randrange(2, 4)):            # Risse als Zickzack
        x, y = r.randrange(2, T - 2), r.randrange(2, T - 2)
        for _i in range(r.randrange(2, 5)):
            nx = max(1, min(T - 2, x + r.randrange(-6, 7)))
            ny = max(1, min(T - 2, y + r.randrange(-6, 7)))
            pygame.draw.line(s, (88, 60, 44), (x, y), (nx, ny))
            pygame.draw.line(s, (170, 130, 98), (x + 1, y), (nx + 1, ny))
            x, y = nx, ny
    if r.random() < 0.6:                          # Sand in einer Mulde
        x, y = r.randrange(3, T - 12), r.randrange(3, T - 9)
        pygame.draw.ellipse(s, K.C_SAND_KORN, (x, y, r.randrange(6, 11), r.randrange(4, 7)))
    for _ in range(r.randrange(1, 4)):            # Flechten
        x, y = r.randrange(2, T - 4), r.randrange(2, T - 4)
        pygame.draw.circle(s, (126, 122, 92), (x, y), r.randrange(1, 3))
    _koerner(s, (178, 140, 108), 14, seed + 1)
    _koerner(s, (104, 72, 54), 12, seed + 2)
    return s


@platzhalter("fels_oben")
def _fels_oben():
    return _fels_oben_basis(901)


@platzhalter("fels_2_oben")
def _fels2_oben():
    return _fels_oben_basis(907)


@platzhalter("fels_3_oben")
def _fels3_oben():
    return _fels_oben_basis(919)


def _brocken_oben_basis(seed, form):
    """Ein Findling von oben, Licht von oben links. Drei Formen - rund,
    laenglich, kantig -, sonst sieht man an jedem Hangfuss denselben Stein."""
    r = random.Random(seed)
    b = 24
    s = _flaeche(b, b)
    if form == 0:
        aussen = (0, 0, b, b)
    elif form == 1:
        aussen = (0, 3, b, b - 6)
    else:
        aussen = (2, 1, b - 3, b - 2)
    x, y, w, h = aussen
    pygame.draw.ellipse(s, (70, 60, 50), aussen)
    pygame.draw.ellipse(s, (118, 106, 92), (x + 1, y + 1, w - 2, h - 2))
    pygame.draw.ellipse(s, (134, 122, 106), (x + 2, y + 2, w - 7, h - 7))
    pygame.draw.ellipse(s, (156, 144, 126), (x + 4, y + 3, w // 2 - 1, h // 2 - 1))
    if form == 2:                                  # eine abgeschlagene Kante
        pygame.draw.polygon(s, (100, 90, 78), ((x + w - 7, y + 2), (x + w - 1, y + h // 2),
                                               (x + w - 6, y + h // 2 + 2)))
    mx = x + w // 2 + r.randrange(-2, 3)
    pygame.draw.line(s, (84, 72, 60), (mx, y + 3), (mx + 3, y + h // 2))
    pygame.draw.line(s, (84, 72, 60), (mx + 3, y + h // 2), (mx + 1, y + h - 5))
    _koerner(s, (98, 88, 76), 6, seed + 1)
    return s


@platzhalter("brocken_oben")
def _brocken_oben():
    return _brocken_oben_basis(911, 0)


@platzhalter("brocken_2_oben")
def _brocken2_oben():
    return _brocken_oben_basis(913, 1)


@platzhalter("brocken_3_oben")
def _brocken3_oben():
    return _brocken_oben_basis(917, 2)


@platzhalter("sandsack_oben")
def _sandsack_oben():
    """Sandsaecke von oben: versetzte Reihen praller Saecke."""
    s = _flaeche(T, T)
    s.fill((88, 74, 50))
    for reihe, y in enumerate(range(0, T, 8)):
        versatz = -7 if reihe % 2 else 0
        for x in range(versatz, T, 15):
            pygame.draw.rect(s, (148, 130, 92), (x + 1, y + 1, 13, 6), border_radius=3)
            pygame.draw.line(s, (178, 160, 118), (x + 3, y + 2), (x + 11, y + 2))
            pygame.draw.line(s, (112, 96, 66), (x + 3, y + 6), (x + 11, y + 6))
    _koerner(s, (164, 146, 104), 10, 921)
    return s


@platzhalter("holzkiste_oben")
def _holzkiste_oben():
    """Die Holzkiste von oben: Rahmen, Deckelbretter, Eisenecken."""
    b = 26
    s = _flaeche(b, b)
    s.fill((146, 104, 62))
    for y in (6, 12, 18):
        pygame.draw.line(s, (96, 64, 36), (3, y), (b - 4, y))
    pygame.draw.rect(s, (110, 74, 42), s.get_rect(), 3)
    pygame.draw.rect(s, (54, 36, 20), s.get_rect(), 1)
    pygame.draw.line(s, (176, 134, 86), (1, 1), (b - 2, 1))
    pygame.draw.line(s, (96, 64, 36), (4, b - 5), (b - 5, 4), 3)     # Querstrebe
    pygame.draw.line(s, (164, 122, 78), (4, b - 6), (b - 6, 4))
    for ex in (1, b - 4):
        for ey in (1, b - 4):
            pygame.draw.rect(s, (82, 80, 78), (ex, ey, 3, 3))
    return s


def _holzkiste_glut(quelle_fn, stufe: int, flacker: int, saat: int) -> pygame.Surface:
    """Eine brennende Holzkiste (seit 0.34.172, gewuenscht: "wenn das Ganze
    brennt, soll es auch wirklich brennen ... was Neues dafuer designen"):
    das Holz verkohlt von den Raendern her (Stufe 0 bis 3), die Fugen und
    Risse gluehen, in zwei Flacker-Bildern. Die Flammen darueber kommen aus
    effekte.kiste_brennt."""
    import random as _random
    s = quelle_fn().copy()
    b, h = s.get_size()
    r = _random.Random(saat * 13 + stufe * 7)
    kohle = (30, 22, 17)
    anteil = (0.30, 0.55, 0.78, 0.92)[stufe]
    glut_hell = ((255, 214, 120), (255, 170, 64))[flacker]
    glut = ((236, 104, 30), (214, 82, 24))[flacker]
    flecken = [(r.uniform(0, b), r.uniform(0, h), r.uniform(3, 7)) for _ in range(5 + stufe * 2)]
    for y in range(h):
        for x in range(b):
            c = s.get_at((x, y))
            if c[3] == 0:
                continue
            rand = min(x, y, b - 1 - x, h - 1 - y) / (min(b, h) / 2.0)
            fleck = max([max(0.0, 1.0 - math.hypot(x - fx, y - fy) / fr) for fx, fy, fr in flecken] + [0.0])
            k = min(1.0, anteil * (1.25 - rand * 0.7) + fleck * 0.6 + r.uniform(-0.12, 0.12))
            farbe = [int(c[i] * (1.0 - k) + kohle[i] * k) for i in range(3)]
            # Die dunklen Fugen und Risse gluehen, je spaeter, desto mehr.
            hell = (c[0] + c[1] + c[2]) / 3.0
            if stufe >= 1 and hell < 80 and r.random() < 0.35 + 0.15 * stufe:
                farbe = list(glut_hell if r.random() < 0.3 else glut)
            elif k > 0.7 and r.random() < 0.05 * stufe + 0.02 * flacker:
                farbe = list(glut)
            s.set_at((x, y), (farbe[0], farbe[1], farbe[2], c[3]))
    return s


for _stufe in range(4):
    for _fl in range(2):
        platzhalter("holzkiste_glut_%d_%d" % (_stufe, _fl))(
            lambda st=_stufe, fl=_fl: _holzkiste_glut(_holzkiste, st, fl, 1))
        platzhalter("holzkiste_glut_%d_%d_oben" % (_stufe, _fl))(
            lambda st=_stufe, fl=_fl: _holzkiste_glut(_holzkiste_oben, st, fl, 2))


# STURMLANDUNG (seit 0.34.178): der Funkmast jeder Seite.
def _mast_bild(team: int) -> pygame.Surface:
    """Ein Funkmast von oben: Fundament, Gittermast mit Streben, Schuessel,
    Antenne und eine Lampe in der Farbe der Seite."""
    b = 30
    s = pygame.Surface((b, b), pygame.SRCALPHA)
    farbe = K.TEAMS["kombi"][team]["rumpf"] if 0 <= team < len(K.TEAMS["kombi"]) else (200, 200, 200)
    m = b // 2
    pygame.draw.rect(s, (52, 50, 46), (m - 12, m - 12, 24, 24), border_radius=3)        # Fundament
    pygame.draw.rect(s, (86, 84, 78), (m - 11, m - 11, 22, 22), border_radius=3)
    pygame.draw.rect(s, (36, 34, 32), (m - 7, m - 7, 14, 14), 2)                       # Gittermast
    pygame.draw.line(s, (36, 34, 32), (m - 7, m - 7), (m + 6, m + 6), 1)
    pygame.draw.line(s, (36, 34, 32), (m + 6, m - 7), (m - 7, m + 6), 1)
    for ex, ey in ((-11, -11), (10, -11), (-11, 10), (10, 10)):                        # Abspannseile
        pygame.draw.line(s, (120, 118, 110), (m, m), (m + ex, m + ey), 1)
    pygame.draw.circle(s, (40, 40, 40), (m + 5, m - 5), 6)                              # Schuessel
    pygame.draw.circle(s, (176, 176, 168), (m + 5, m - 5), 5)
    pygame.draw.circle(s, (120, 120, 114), (m + 6, m - 4), 3)
    pygame.draw.circle(s, (60, 60, 58), (m, m), 3)                                     # Spitze
    pygame.draw.circle(s, farbe, (m, m), 2)
    pygame.draw.circle(s, (255, 255, 255), (m - 1, m - 1), 1)
    pygame.draw.rect(s, farbe, (m - 12, m + 9, 24, 2))                                  # Farbe der Seite
    return s


@platzhalter("funkmast_rot")
def _funkmast_rot():
    return _mast_bild(0)


@platzhalter("funkmast_blau")
def _funkmast_blau():
    return _mast_bild(1)


@platzhalter("kaktus_oben")
def _kaktus_oben():
    """Ein Fasskaktus von oben: Rippen sternfoermig, Stacheln, eine Bluete."""
    b = 18
    s = _flaeche(b, b)
    m = b / 2.0
    pygame.draw.circle(s, (40, 66, 34), (b // 2, b // 2), b // 2)
    pygame.draw.circle(s, (80, 122, 64), (b // 2, b // 2), b // 2 - 1)
    for i in range(10):
        w = i * math.tau / 10
        ax, ay = m + math.cos(w) * 2, m + math.sin(w) * 2
        ex, ey = m + math.cos(w) * (m - 1.5), m + math.sin(w) * (m - 1.5)
        pygame.draw.line(s, (54, 88, 46), (ax, ay), (ex, ey))
        s.set_at((round(m + math.cos(w + 0.3) * (m - 2.5)),
                  round(m + math.sin(w + 0.3) * (m - 2.5))), (222, 212, 168))
    pygame.draw.circle(s, (104, 146, 80), (b // 2 - 2, b // 2 - 2), 2)
    pygame.draw.circle(s, (226, 176, 64), (b // 2, b // 2), 2)       # Bluete
    s.set_at((b // 2, b // 2), (238, 120, 96))
    return s


def _schrott_oben_basis(seed, art):
    """Schrott von oben. art 0: eingedruecktes Autodach, 1: Reifen auf
    Blech, 2: Wellblech. Rost ueberall, das ist der Sinn der Sache."""
    # Kein Rahmen in der Kachel: ein Wrack aus sechs Kacheln soll ein
    # Haufen sein, nicht sechs Kaesten (erster Versuch). Alles liegt
    # kreuz und quer, und der Grundton ist bei allen dreien derselbe.
    r = random.Random(seed)
    s = _flaeche(T, T)
    s.fill((100, 62, 42))
    for _ in range(r.randrange(3, 6)):                            # Blechteile
        x, y = r.randrange(-4, T - 6), r.randrange(-4, T - 6)
        b, h = r.randrange(6, 14), r.randrange(4, 10)
        ton = r.choice(((112, 70, 46), (86, 54, 38), (124, 80, 52), (92, 84, 80)))
        pygame.draw.rect(s, (60, 40, 30), (x + 1, y + 1, b, h))
        pygame.draw.rect(s, ton, (x, y, b, h))
        pygame.draw.line(s, tuple(min(255, c + 22) for c in ton), (x, y), (x + b - 1, y))
    if art == 1:                                                  # Reifen
        for _ in range(2):
            cx, cy = r.randrange(7, T - 7), r.randrange(7, T - 7)
            pygame.draw.circle(s, (28, 26, 26), (cx, cy), 6)
            pygame.draw.circle(s, (58, 54, 52), (cx, cy), 6, 1)
            pygame.draw.circle(s, (86, 82, 78), (cx, cy), 2)
    elif art == 2:                                                # Wellblech
        x0, y0 = r.randrange(2, 10), r.randrange(2, 10)
        for i in range(0, 16, 3):
            pygame.draw.line(s, (120, 112, 104), (x0 + i, y0), (x0 + i + 4, y0 + 16))
            pygame.draw.line(s, (76, 68, 64), (x0 + i + 1, y0), (x0 + i + 5, y0 + 16))
    else:                                                         # Rohr
        x, y = r.randrange(2, 8), r.randrange(6, T - 8)
        pygame.draw.line(s, (58, 46, 40), (x, y + 2), (T - 3, y + 6), 3)
        pygame.draw.line(s, (116, 104, 94), (x, y), (T - 3, y + 4), 2)
    for _ in range(r.randrange(3, 6)):                            # Rost
        x, y = r.randrange(0, T - 6), r.randrange(0, T - 6)
        pygame.draw.ellipse(s, r.choice(((150, 76, 36), (110, 56, 30), (168, 96, 52))),
                            (x, y, r.randrange(3, 8), r.randrange(2, 6)))
    _koerner(s, (60, 40, 30), 18, seed + 1)
    _koerner(s, (176, 118, 74), 10, seed + 2)
    return s


@platzhalter("schrott_oben")
def _schrott_oben():
    return _schrott_oben_basis(931, 0)


@platzhalter("schrott_2_oben")
def _schrott2_oben():
    return _schrott_oben_basis(937, 1)


@platzhalter("schrott_3_oben")
def _schrott3_oben():
    return _schrott_oben_basis(941, 2)


@platzhalter("wandschatten")
def _wandschatten():
    """Schlagschatten, den eine feste Kachel auf den Boden wirft.
    Licht kommt von oben links, also faellt er nach unten rechts."""
    versatz = K.DEKAL["wand_versatz"]
    s = _flaeche(T + versatz, T + versatz)
    for i in range(versatz):
        a = int(96 * (1 - i / versatz) ** 1.4)
        pygame.draw.rect(s, (0, 0, 0, a), (i, i, T, T))
    return s


@platzhalter("vignette")
def _vignette():
    """Abdunkelung zum Bildrand hin. Liegt ueber allem, auch ueber dem HUD
    nicht - sie wird vor dem HUD gezeichnet."""
    s = _flaeche(K.GAME_W, K.GAME_H)
    rand = 74
    for i in range(rand):
        a = int(88 * (1 - i / rand) ** 2)
        if a <= 0:
            continue
        pygame.draw.rect(s, (0, 0, 0, a), (i, i, K.GAME_W - 2 * i,
                                           K.GAME_H - 2 * i), 1)
    return s


# ──────────────────────────────── Der Buggy (seit 0.34.9)
#
# Gezeichnet wird in vierfacher Groesse und danach weich verkleinert: ein
# Fahrzeug besteht aus vielen schmalen Rohren und Kanten, und Pixel fuer
# Pixel gezeichnet zerfielen die bei 64 Pixeln zu Treppen. Die Masse unten
# sind trotzdem in Bildpixeln angegeben (`_bp`), damit man sie mit der
# Figur (etwa 24 Pixel) vergleichen kann. Er schaut nach +x wie jede Figur;
# Licht von oben links wie bei den Mauern.

_BUGGY_SS = 4
BUGGY_LACK = (204, 156, 62)          # ausgeblichenes Gelb, passt in den Sand
BUGGY_LACK_DK = (118, 82, 34)
BUGGY_LACK_HELL = (236, 196, 112)
BUGGY_ROHR = (156, 154, 148)
BUGGY_ROHR_DK = (62, 60, 56)


def _bp(x, y):
    """Bildpixel (Mitte = 0, 0) in Punkte der grossen Zeichenflaeche."""
    m = 32 * _BUGGY_SS
    return (m + x * _BUGGY_SS, m + y * _BUGGY_SS)


def _bp_rect(x, y, w, h):
    return pygame.Rect(round(_bp(x, y)[0]), round(_bp(x, y)[1]),
                       round(w * _BUGGY_SS), round(h * _BUGGY_SS))


def _rohr(s, a, b, dicke=1.6, farbe=BUGGY_ROHR, kante=BUGGY_ROHR_DK):
    """Ein Rohr von oben: dunkler Rand, heller Kern, runde Enden."""
    for f, d in ((kante, dicke), (farbe, dicke * 0.55)):
        breite = max(1, round(d * _BUGGY_SS))
        pygame.draw.line(s, f, _bp(*a), _bp(*b), breite)
        for p in (a, b):
            pygame.draw.circle(s, f, _bp(*p), breite / 2)


def _reifen(s, x, y, lang, breit):
    """Ein Stollenreifen von oben: man sieht die Lauffläche mit Stollen."""
    r = _bp_rect(x - lang / 2, y - breit / 2, lang, breit)
    pygame.draw.rect(s, (22, 19, 17), r, border_radius=round(2.2 * _BUGGY_SS))
    pygame.draw.rect(s, (46, 41, 37), r.inflate(-_BUGGY_SS, -_BUGGY_SS),
                     border_radius=round(1.8 * _BUGGY_SS))
    # Stollen quer zur Laufrichtung, abwechselnd versetzt
    n = int(lang / 2)
    for i in range(n):
        sx = x - lang / 2 + 1.2 + i * (lang - 2.4) / max(1, n - 1)
        off = 0.6 if i % 2 else -0.6
        a = (sx, y - breit / 2 + 1.0 + max(0, off))
        b = (sx, y + breit / 2 - 1.0 + min(0, off))
        pygame.draw.line(s, (98, 90, 80), _bp(*a), _bp(*b), round(0.9 * _BUGGY_SS))
    # Glanz der Flanke oben links
    pygame.draw.line(s, (96, 88, 80), _bp(x - lang / 2 + 1.5, y - breit / 2 + 0.6),
                     _bp(x + lang / 2 - 1.5, y - breit / 2 + 0.6),
                     max(1, round(0.5 * _BUGGY_SS)))


def _insasse(fahrer, groesse: int = 28, arme=8):
    """Wer in einem Fahrzeug sitzt (seit 0.34.59): genau die Spielerfigur
    aus `_figur` - Schultern 14 x 16, Kopf r 5, Visierpunkt -, Arme nach
    vorn, nur ohne den Gewehrstummel. Was er haelt, gehoert zum Fahrzeug
    (Lenkrad, MG-Griffe, Lukenrand). `fahrer` = (rumpf, kante, akzent),
    `arme` die Laenge nach vorn oder None (der Kommandant in der Luke).

    Gemeldet mit dem Fahrzeugpaket: die Insassen sollen bei **allen**
    Fahrzeugen Spielergroesse haben - der Fahrer des Buggys war kleiner.

    Seit 0.34.60 auch {"skin": id, "team": ...}: dann sitzt er in seinem
    Aussehen drin (art_figuren.insasse)."""
    from . import art_figuren
    if isinstance(fahrer, dict):
        return art_figuren.insasse(fahrer, arme)
    rumpf, kante, akzent = fahrer[:3]
    # Seit 0.34.86 die Standardfigur im neuen Stil (art_figuren.standard,
    # wie zu Fuss seit 0.34.77). Gemeldet: "beim Sitzen im Fahrzeug soll
    # nicht nur der alte Standard-Skin angezeigt werden." Seit 0.34.143 mit
    # den Streifen der Mannschaft, wie zu Fuss (4. Wert: ROT/BLAU).
    team = fahrer[3] if len(fahrer) > 3 else None
    return art_figuren.figur(art_figuren.standard(rumpf, kante, akzent), None, team,
                             groesse, stummel=False, arme_an=bool(arme))


def _insasse_auf(gross, ss: int, mitte_px: int, fahrer, cx: float, cy: float,
                 arme=8) -> None:
    """Den Insassen pixelgenau auf eine ss-fach grosse Zeichenflaeche setzen.
    (cx, cy) ist seine Mitte in Spielpixeln relativ zur Bildmitte.

    GRUND fuer ganze Pixel und hartes Vergroessern: nach dem weichen
    Verkleinern des Fahrzeugs steht er dann genau so da wie die Figur im
    Spiel - weich mitverkleinert waere er ein verwaschener Fleck."""
    f = _insasse(fahrer, arme=arme)
    g = pygame.transform.scale(f, (f.get_width() * ss, f.get_height() * ss))
    x = (mitte_px + round(cx) - f.get_width() // 2) * ss
    y = (mitte_px + round(cy) - f.get_height() // 2) * ss
    gross.blit(g, (x, y))


def _buggy_zeichnen(fahrer=None):
    """Der Buggy von oben, leer oder mit Fahrer (`fahrer` = (rumpf, kante,
    akzent) seiner Mannschaft). Seit 0.34.59 sitzt die echte Spielerfigur
    am Steuer (`_insasse_auf`), dafuer ist das Cockpit etwas groesser."""
    ss = _BUGGY_SS
    gross = _flaeche(64 * ss, 64 * ss)
    s = gross
    rnd = random.Random(3409)

    # Achsen und Querlenker unter allem anderen
    for vx, vy in ((15, 12), (-15, 13)):
        for sy in (-1, 1):
            _rohr(s, (vx - 3, sy * 6), (vx, sy * (vy - 2)), 1.6, (96, 92, 86))
            _rohr(s, (vx + 3, sy * 6), (vx, sy * (vy - 2)), 1.6, (96, 92, 86))
    # Reifen: hinten breiter, wie bei jedem Wuestenbuggy
    for sy in (-1, 1):
        _reifen(s, 15, sy * 12.5, 11, 6.5)
        _reifen(s, -15, sy * 13, 13, 8)

    # Wanne: vorn schmal, hinten breit, als Vieleck
    umriss = [(23, -5), (21, -8), (12, -10), (4, -11), (-10, -11), (-19, -10),
              (-21, -7), (-21, 7), (-19, 10), (-10, 11), (4, 11), (12, 10),
              (21, 8), (23, 5)]
    pygame.draw.polygon(s, BUGGY_LACK_DK, [_bp(*p) for p in umriss])
    innen = [(x * 0.94 - 0.2, y * 0.86) for x, y in umriss]
    pygame.draw.polygon(s, BUGGY_LACK, [_bp(*p) for p in innen])
    # Licht von oben links: helle Kante an der oberen Seite, dunkle unten
    pygame.draw.lines(s, BUGGY_LACK_HELL, False,
                      [_bp(*p) for p in [(21, -6.6), (12, -8.4), (4, -9.2),
                                         (-10, -9.2), (-18, -8.4)]],
                      round(1.0 * ss))
    pygame.draw.lines(s, (160, 116, 50), False,
                      [_bp(*p) for p in [(21, 6.6), (12, 8.4), (4, 9.2),
                                         (-10, 9.2), (-18, 8.4)]],
                      round(1.0 * ss))
    # Kotfluegel ueber den Vorderraedern
    for sy in (-1, 1):
        r = _bp_rect(10, sy * 10.5 - 2.2, 10, 4.4)
        pygame.draw.ellipse(s, BUGGY_LACK_DK, r)
        pygame.draw.ellipse(s, BUGGY_LACK if sy > 0 else BUGGY_LACK_HELL,
                            r.inflate(-ss, -ss))
    # Haube mit zwei dunklen Streifen - von oben das, was man zuerst sieht
    for sy in (-1, 1):
        pygame.draw.polygon(s, (58, 40, 26), [_bp(*p) for p in [
            (21.5, sy * 1.2), (21.5, sy * 3.0), (7, sy * 3.6), (7, sy * 1.4)]])
    pygame.draw.line(s, BUGGY_LACK_DK, _bp(7, -7.5), _bp(7, 7.5), round(0.8 * ss))
    # Staub und abgeplatzter Lack
    for _ in range(46):
        x = rnd.uniform(-19, 21)
        y = rnd.uniform(-8.5, 8.5)
        f = rnd.choice([(170, 128, 58), (150, 108, 52), (214, 178, 112),
                        (122, 84, 46)])
        pygame.draw.circle(s, f, _bp(x, y), rnd.uniform(0.25, 0.6) * ss)

    # Rammbuegel und Scheinwerfer
    _rohr(s, (21.5, -8.5), (25, -6.5), 1.5)
    _rohr(s, (25, -6.5), (25, 6.5), 1.5)
    _rohr(s, (21.5, 8.5), (25, 6.5), 1.5)
    _rohr(s, (23, -3), (25, -3), 1.1)
    _rohr(s, (23, 3), (25, 3), 1.1)
    for sy in (-1, 1):
        pygame.draw.circle(s, (40, 34, 28), _bp(22.2, sy * 5.6), 1.9 * ss)
        pygame.draw.circle(s, (255, 236, 170), _bp(22.4, sy * 5.6), 1.3 * ss)
        pygame.draw.circle(s, (255, 255, 236), _bp(22.0, sy * 5.9), 0.55 * ss)

    # Motor hinten, offen: Block, Rippen, Luftfilter, Auspuff
    block = _bp_rect(-20, -6.5, 9, 13)
    pygame.draw.rect(s, (40, 38, 36), block, border_radius=round(1.5 * ss))
    pygame.draw.rect(s, (88, 84, 78), block.inflate(-ss, -ss),
                     border_radius=round(1.2 * ss))
    for i in range(5):
        y = -4.8 + i * 2.4
        pygame.draw.line(s, (58, 56, 52), _bp(-19, y), _bp(-12, y), round(0.7 * ss))
    pygame.draw.circle(s, (30, 28, 26), _bp(-14.5, -3.2), 2.6 * ss)
    pygame.draw.circle(s, (168, 52, 40), _bp(-14.5, -3.2), 2.0 * ss)
    pygame.draw.circle(s, (210, 90, 70), _bp(-15.0, -3.7), 0.8 * ss)
    for sy in (-1, 1):
        _rohr(s, (-17, sy * 7.5), (-23.5, sy * 8.5), 1.7, (178, 172, 160), (52, 48, 44))
        pygame.draw.circle(s, (20, 18, 16), _bp(-23.6, sy * 8.5), 0.6 * ss)
    # Ersatzkanister quer hinter dem Sitz
    pygame.draw.rect(s, (40, 50, 34), _bp_rect(-10.5, 2.5, 3.5, 6.5),
                     border_radius=round(0.6 * ss))
    pygame.draw.rect(s, (86, 104, 62), _bp_rect(-10.0, 3.0, 2.5, 5.5),
                     border_radius=round(0.5 * ss))

    # Cockpit - seit 0.34.59 groesser, damit die Figur in Spielergroesse
    # hineinpasst (vorher -9, -7.5, 15, 15).
    cockpit = _bp_rect(-11, -8.5, 17, 17)
    pygame.draw.rect(s, (24, 20, 18), cockpit, border_radius=round(3 * ss))
    pygame.draw.rect(s, (46, 40, 36), cockpit.inflate(-ss, -ss),
                     border_radius=round(2.6 * ss))
    # Armaturenbrett
    pygame.draw.rect(s, (30, 28, 26), _bp_rect(4, -6, 1.8, 12),
                     border_radius=round(0.6 * ss))
    if fahrer is None:
        # Sitzschale mit Kopfstuetze
        pygame.draw.rect(s, (22, 18, 16), _bp_rect(-7.5, -4.5, 7, 9),
                         border_radius=round(2 * ss))
        pygame.draw.rect(s, (92, 62, 44), _bp_rect(-7, -4, 6, 8),
                         border_radius=round(1.8 * ss))
        pygame.draw.rect(s, (112, 78, 56), _bp_rect(-5, -2.5, 3.5, 5),
                         border_radius=round(1 * ss))
        # Gurte
        for sy in (-1, 1):
            pygame.draw.line(s, (176, 60, 44), _bp(-6.5, sy * 3.2),
                             _bp(-1.5, sy * 1.2), round(0.8 * ss))
    # Lenkrad: von oben ein schmales, schraeges Oval mit Speiche
    pygame.draw.ellipse(s, (16, 14, 12), _bp_rect(1.4, -4.2, 2.6, 8.4))
    pygame.draw.ellipse(s, (46, 40, 36), _bp_rect(2.0, -3.3, 1.4, 6.6))
    pygame.draw.line(s, (16, 14, 12), _bp(2.7, 0), _bp(4.2, 0), round(0.9 * ss))

    if fahrer is not None:
        # Die Spielerfigur selbst, Haende am Lenkrad (seit 0.34.59).
        _insasse_auf(s, ss, 32, fahrer, -4, 0)

    # Ueberrollkaefig ueber dem Fahrer: zwei Buegel und die Laengsrohre
    for sy in (-1, 1):
        _rohr(s, (-9, sy * 8.6), (5.5, sy * 7.6))
        _rohr(s, (5.5, sy * 7.6), (11, sy * 5.0), 1.4)
    _rohr(s, (-9, -8.6), (-9, 8.6), 2.0)
    _rohr(s, (5.5, -7.6), (5.5, 7.6), 1.5)
    _rohr(s, (11, -5.0), (11, 5.0), 1.4)
    _rohr(s, (-9, -8.6), (-17, -6.5), 1.4)
    _rohr(s, (-9, 8.6), (-17, 6.5), 1.4)

    klein = pygame.transform.smoothscale(gross, (64, 64))
    return _rand(klein)


@platzhalter("buggy")
def _buggy():
    return _buggy_zeichnen()


@platzhalter("buggy_fahrer")
def _buggy_fahrer():
    return _buggy_zeichnen((K.C_HULL, K.C_HULL_SH, K.C_TEAL))


def _buggy_team(kombi):
    def zeichner():
        return _buggy_zeichnen((kombi["rumpf"], kombi["kante"], kombi["akzent"], kombi["name"]))
    return zeichner


for _kombi in K.TEAMS["kombi"]:
    platzhalter("buggy_%s_fahrer" % _kombi["name"].lower())(_buggy_team(_kombi))


@platzhalter("buggy_wrack")
def _buggy_wrack():
    """Der ausgebrannte Buggy (seit 0.34.18): derselbe Wagen, verkohlt -
    man soll ihn wiedererkennen, nur eben als das, was von ihm uebrig ist."""
    s = _buggy_zeichnen().copy()
    # Verkohlen: alles dunkler, die Farbe weitgehend weg.
    s.fill((70, 62, 58, 255), special_flags=pygame.BLEND_RGBA_MULT)
    schicht = _flaeche(64, 64)
    rnd = random.Random(3418)
    for _ in range(26):
        x, y = rnd.uniform(-20, 20), rnd.uniform(-9, 9)
        f = rnd.choice([(18, 16, 14), (34, 30, 28), (52, 44, 38), (120, 60, 30)])
        pygame.draw.circle(schicht, f + (255,), (32 + int(x), 32 + int(y)),
                           rnd.randint(1, 3))
    # Glut im Motorraum
    pygame.draw.circle(schicht, (200, 90, 30, 255), (17, 30), 2)
    pygame.draw.circle(schicht, (255, 170, 60, 255), (17, 30), 1)
    # Flecken nur, wo Wagen ist: die Deckkraft des Originals als Maske.
    maske = _buggy_zeichnen().copy()
    maske.fill((255, 255, 255, 0), special_flags=pygame.BLEND_RGBA_MAX)
    schicht.blit(maske, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
    s.blit(schicht, (0, 0))
    return s


@platzhalter("buggy_schatten")
def _buggy_schatten():
    """Der weiche Schatten unter dem Buggy. Eigenes Bild, weil der runde
    Schatten der Figuren unter einem laenglichen Wagen falsch aussieht; der
    Zeichner dreht ihn mit und legt ihn nach unten rechts."""
    s = _flaeche(64, 64)
    pygame.draw.rect(s, (0, 0, 0, 120), (32 - 24, 32 - 14, 50, 28), border_radius=9)
    # Weichzeichnen durch zweimal Verkleinern und wieder Vergroessern
    for _ in range(2):
        s = pygame.transform.smoothscale(pygame.transform.smoothscale(s, (16, 16)),
                                         (64, 64))
    return s


@platzhalter("panzergranate")
def _panzergranate():
    """Die Granate der Panzerkanone (seit 0.34.59): dicker als jede Kugel,
    mit heller Spitze - die Leuchtspur dahinter zeichnet der Renderer."""
    w, h = K.BILD_MASS["panzergranate"]
    s = _flaeche(w, h)
    pygame.draw.rect(s, (120, 74, 28), (0, 1, w - 2, h - 2))
    pygame.draw.rect(s, K.C_AMBER, (3, 1, w - 5, h - 2))
    pygame.draw.rect(s, (255, 244, 214), (w - 4, 2, 3, h - 4))
    return s


# Panzer und Panzerwagen zeichnen sich in einem eigenen Modul (seit
# 0.34.59). Hier eingebunden, damit sie mit allen anderen Bildern
# registriert sind, sobald art geladen ist. GRUND fuer den Platz ganz
# unten: art_fahrzeuge braucht `_rand`, `_insasse_auf` und die Farben des
# Buggys, die erst hier alle stehen.
from . import art_fahrzeuge  # noqa: E402,F401
from . import art_neue_fahrzeuge  # noqa: E402,F401  Krad, Jagdpanzer (seit 0.34.107)
from . import art_bombe  # noqa: E402,F401  Bomben des Tragschraubers (seit 0.34.123)
from . import art_werfer  # noqa: E402,F401  Raketengestell und Truemmer des Werfers (seit 0.34.120)
from . import art_mech  # noqa: E402,F401  der SCHREITER (seit 0.34.163)
from . import art_kampfheli  # noqa: E402,F401  der KAMPFHELI (seit 0.34.187)
from . import art_flakpanzer  # noqa: E402,F401  der FLAKPANZER (seit 0.34.203)
from . import art_mechs  # noqa: E402,F401  weitere Mechs (seit 0.34.169)
from . import art_figuren  # noqa: E402,F401  Skins, NPCs, Tiere (seit 0.34.60)
from . import art_waffen  # noqa: E402,F401  das Waffenpaket (seit 0.34.61)
from . import art_gelaende  # noqa: E402,F401  Wasser, Saetze gruen und stadt (seit 0.34.131)
from . import art_festung  # noqa: E402,F401  Satz festung fuer STELLUNG (seit 0.34.185)
