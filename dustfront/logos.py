"""
DUSTFRONT - Die Logos der Mannschaften und Fraktionen (seit 0.34.258)
=====================================================================

Gewuenscht: ein bestimmtes Logo fuer Rot, eins fuer Blau, eins fuer das freie
Team; spaeter soll jede Fraktion ihr eigenes haben. Darum steht hier mehr, als
heute gebraucht wird:

* WIDDER (Rot), FALKE (Blau), SKORPION (frei: ohne Mannschaft)
* auf Vorrat: WOLF, KOBRA, KOLOSS, GASMASKE, KAKTUS, HUHN

Welches Logo zu wem gehoert, steht in `K.TEAMS["logos"]` und
`K.TEAMS["logo_frei"]`. Jedes Logo ist aus kantigen Flaechen in vier Toenen
gemalt (hell, mittel, dunkel, Akzent), in Einheiten 0..100, und nimmt jede
Palette an. Es ist gross ein Wappen und mit 24 Pixeln noch zu erkennen.
Gemalt wird viermal so gross und weich verkleinert.

`bild(name, gross, farben)` gibt das fertige Bild und merkt es sich.
"""

from __future__ import annotations

import math

import pygame

from . import config as K

GROSS = 4                 # so viel groesser wird gemalt
LEER = (0, 0, 0, 0)

# Palette: hell, mittel, dunkel, Akzent, Rand
FARBEN = {
    0: ((246, 228, 194), (206, 172, 128), (58, 20, 12), (255, 176, 76), (44, 16, 10)),
    1: ((234, 238, 236), (158, 184, 206), (14, 28, 58), (255, 190, 84), (12, 22, 46)),
    -1: ((72, 56, 42), (50, 38, 29), (206, 186, 142), (198, 84, 36), (30, 22, 17)),
}


class _Maler:
    def __init__(self, n: int, farben) -> None:
        self.f = n / 100.0
        self.s = pygame.Surface((n, n), pygame.SRCALPHA)
        self.farbe = {"h": farben[0], "m": farben[1], "d": farben[2], "a": farben[3], "": LEER}

    def poly(self, ton: str, *punkte) -> None:
        pygame.draw.polygon(self.s, self.farbe[ton], [(x * self.f, y * self.f) for x, y in punkte])

    def beide(self, ton: str, *punkte, links: str = "") -> None:
        """Rechts wie angegeben, links gespiegelt (auf Wunsch in anderem Ton:
        das Licht kommt von links oben)."""
        self.poly(ton, *punkte)
        self.poly(links or ton, *[(100 - x, y) for x, y in punkte])

    def kreis(self, ton: str, x, y, r) -> None:
        pygame.draw.circle(self.s, self.farbe[ton], (x * self.f, y * self.f), r * self.f)

    def zug(self, ton: str, punkte, von: float, bis: float) -> None:
        """Ein Strich durch `punkte`, der von Breite `von` auf `bis` laeuft."""
        n = len(punkte)
        links, rechts = [], []
        for i, (x, y) in enumerate(punkte):
            a, b = punkte[max(0, i - 1)], punkte[min(n - 1, i + 1)]
            d = math.hypot(b[0] - a[0], b[1] - a[1]) or 1.0
            w = (von + (bis - von) * i / max(1, n - 1)) / 2
            nx, ny = -(b[1] - a[1]) / d * w, (b[0] - a[0]) / d * w
            links.append((x + nx, y + ny))
            rechts.append((x - nx, y - ny))
        self.poly(ton, *(links + rechts[::-1]))


def _bogen(mx, my, r0, r1, w0, w1, n: int = 28) -> list:
    """Punkte einer Spirale um (mx, my): Halbmesser r0..r1, Winkel w0..w1 Grad."""
    raus = []
    for i in range(n + 1):
        t = i / n
        r, w = r0 + (r1 - r0) * t, math.radians(w0 + (w1 - w0) * t)
        raus.append((mx + math.cos(w) * r, my + math.sin(w) * r))
    return raus


def _spiegel(punkte) -> list:
    return [(100 - x, y) for x, y in punkte]


# ── Die drei Mannschaften ───────────────────────────────────────────

def _widder(m) -> None:
    """ROT: mit dem Kopf durch die Wand."""
    for seite in (1, 0):
        horn = _bogen(73, 44, 19.5, 5, -146, 285, 44)
        horn = horn if seite else _spiegel(horn)
        m.zug("m" if seite else "h", horn, 17, 4)
        for i in range(3, 36, 4):                    # die Rillen im Horn
            (x, y), (x2, y2) = horn[i], horn[i + 1]
            d = math.hypot(x2 - x, y2 - y) or 1.0
            w = (17 - 13 * i / 44) / 2
            nx, ny = -(y2 - y) / d * w, (x2 - x) / d * w
            m.zug("d", [(x + nx, y + ny), (x - nx * 0.1, y - ny * 0.1)], 2.4, 1.2)
    m.beide("m", (62, 42), (77, 50), (72, 58), (60, 52), links="h")              # Ohren
    m.poly("d", (33, 25), (67, 25), (68, 46), (60, 68), (57, 86), (50, 92), (43, 86), (40, 68), (32, 46))
    m.beide("m", (50, 28), (62, 27), (65, 44), (58, 64), (55, 84), (50, 88), links="h")
    m.poly("a", (50, 21), (61, 28), (50, 48), (39, 28))                          # Stirnplatte
    m.poly("d", (50, 27), (55, 30), (50, 39), (45, 30))
    m.beide("d", (54, 53), (64, 45), (63, 52), (57, 57))
    m.beide("d", (51.5, 80), (55.5, 75), (54.5, 81))


def _falke(m) -> None:
    """BLAU: sieht alles, sagt nichts. Er blickt zum Mast (links)."""
    m.poly("m", (50, 40), (97, 30), (84, 43), (98, 50), (83, 57), (94, 70), (77, 69), (82, 87),
           (65, 77), (62, 95), (51, 79), (43, 88), (38, 62))
    m.poly("h", (29, 29), (42, 16), (60, 10), (80, 12), (95, 20), (81, 27), (90, 35), (74, 40), (82, 53),
           (67, 53), (71, 68), (57, 62), (56, 78), (46, 68), (39, 75), (34, 60), (26, 52))
    # Die dunkle Kappe und der Bartstreif machen den Falken; ohne sie ist es ein Adler.
    m.poly("m", (29, 29), (42, 16), (60, 10), (80, 12), (95, 20), (81, 27), (90, 35), (74, 37), (60, 30))
    m.poly("d", (36, 24), (46, 17), (60, 13), (74, 15), (60, 19), (48, 23))
    m.poly("a", (30, 29), (17, 33), (7, 44), (6, 63), (14, 54), (24, 53), (33, 55), (34, 42))     # Schnabel
    m.poly("d", (13, 50), (24, 48), (33, 51), (33, 55), (24, 53), (14, 54))
    m.poly("d", (20, 38), (26, 37), (24, 41))
    m.poly("d", (31, 30), (60, 26), (72, 31), (56, 36), (52, 43), (47, 46), (47, 58), (41, 70), (38, 57), (35, 47))
    m.poly("a", (41, 35), (52, 33), (49, 40), (43, 41))
    m.poly("d", (45, 34.5), (49, 34), (47.5, 39.5), (45, 39.5))


def _skorpion(m) -> None:
    """FREI: gehoert keinem, und keiner fasst ihn an."""
    for i, (y, weit, tief) in enumerate(((39, 24, -5), (46, 28, 3), (53, 27, 12), (59, 22, 20))):
        for s in (1, -1):
            knie = (50 + s * weit * 0.62, y + tief * 0.3 - 5)
            m.zug("h" if s < 0 else "m", [(50 + s * 6, y), knie, (50 + s * weit, y + tief + 5)], 5, 2.2)
    for s in (1, -1):
        ton = "h" if s < 0 else "m"
        def q(x, y, s=s):
            return 50 + s * x, y
        m.zug(ton, [q(5, 34), q(18, 31), q(25, 22)], 7, 6)
        m.poly(ton, q(19, 24), q(17, 13), q(21, 3), q(25, 1), q(24, 11), q(27, 15), q(33, 10), q(34, 2),
               q(39, 9), q(38, 20), q(30, 27))
    # Der Schwanz: Glied um Glied im Bogen nach rechts oben.
    glieder = ((50, 70, 8.4), (52, 80, 7.6), (60, 88, 7.0), (71, 90, 6.6), (81, 84, 6.2), (86, 74, 5.8), (85, 64, 5.4))
    for i, (x, y, r) in enumerate(glieder):
        m.kreis("d", x, y, r + 1.2)
        m.kreis("m" if i % 2 else "h", x, y, r)
    m.poly("a", (91, 62), (88, 52), (80, 46), (68, 47), (76, 51), (78, 58), (80, 63))
    m.poly("h", (50, 25), (60, 30), (62, 42), (60, 58), (56, 68), (44, 68), (40, 58), (38, 42), (40, 30))
    m.poly("m", (50, 25), (60, 30), (62, 42), (60, 58), (56, 68), (50, 68))
    for y, b in ((41, 11.5), (48, 11), (55, 10), (62, 8)):
        m.zug("d", [(50 - b, y - 1.5), (50, y + 1.5), (50 + b, y - 1.5)], 1.8, 1.8)
    m.beide("a", (52, 31), (56, 32), (55, 36), (52, 35))


# ── Auf Vorrat, fuer spaetere Fraktionen ────────────────────────────

def _wolf(m) -> None:
    m.beide("m", (56, 30), (76, 4), (82, 34), (96, 52), (84, 56), (88, 70), (74, 70), (62, 84), (50, 94), (50, 30), links="h")
    m.beide("d", (66, 27), (74, 15), (76, 33))
    m.beide("h", (50, 34), (58, 44), (60, 62), (56, 80), (50, 84), links="m")
    m.beide("d", (56, 54), (76, 44), (72, 54), (62, 58))
    m.beide("a", (62, 53.5), (70, 49.5), (68, 54), (63, 55.5))
    m.poly("d", (42, 74), (58, 74), (54, 82), (50, 85), (46, 82))
    m.beide("d", (50, 88), (62, 78), (60, 83), (50, 92))


def _kobra(m) -> None:
    m.beide("m", (50, 8), (64, 14), (82, 28), (90, 48), (80, 66), (64, 78), (62, 95), (50, 95), links="h")
    m.beide("d", (66, 26), (77, 34), (82, 48), (74, 60), (64, 66), (68, 48))
    m.beide("a", (69, 38), (75, 42), (75, 50), (70, 54), (71, 46))
    m.beide("h", (50, 10), (60, 14), (65, 28), (60, 44), (54, 50), (50, 50), links="m")
    m.beide("d", (54, 31), (63, 24), (62, 32), (57, 35))
    m.beide("h", (51.5, 49), (57, 47), (54, 62))                                  # Giftzaehne
    m.poly("a", (49, 50), (51, 50), (51, 62), (55, 70), (50, 65), (45, 70), (49, 62))
    for y in (74, 81, 88):
        m.zug("d", [(39, y - 2), (50, y + 1), (61, y - 2)], 2, 2)


def _koloss(m) -> None:
    m.beide("m", (70, 36), (90, 30), (95, 46), (92, 68), (72, 70), links="h")      # Schulterpanzer
    m.beide("d", (77, 41), (87, 38), (88, 44), (77, 47))
    m.zug("m", [(68, 26), (74, 3)], 4, 2)
    m.beide("m", (50, 10), (62, 12), (74, 28), (74, 60), (66, 84), (50, 90), links="h")
    m.poly("a", (45, 6), (55, 6), (53, 32), (47, 32))
    m.poly("d", (27, 38), (46, 42), (54, 42), (73, 38), (71, 52), (55, 56), (45, 56), (29, 52))
    m.beide("a", (56, 45.5), (69, 43), (68, 48.5), (56, 51.5))
    for x in (40, 46.7, 53.3, 60):
        m.zug("d", [(x, 63), (50 + (x - 50) * 0.8, 81)], 3.4, 2.6)


def _gasmaske(m) -> None:
    m.beide("m", (50, 6), (70, 10), (84, 28), (84, 50), (74, 68), (62, 78), (50, 80), links="h")
    m.beide("d", (74, 18), (82, 28), (82, 34), (70, 24))
    m.beide("d", (50, 10), (52, 10), (52, 28), (50, 28))
    for x, ton in ((33, "h"), (67, "m")):
        m.kreis("d", x, 42, 15)
        m.kreis(ton, x, 42, 12.6)
        m.kreis("d", x, 42, 10)
    m.poly("a", (26, 42), (35, 34), (39, 36), (28, 47))
    m.poly("a", (60, 42), (69, 34), (73, 36), (62, 47))
    m.beide("d", (50, 56), (63, 60), (67, 74), (61, 92), (50, 95))
    m.beide("m", (50, 60), (60, 63), (63, 74), (58, 89), (50, 91), links="h")
    for y in (69, 76, 83):
        m.zug("d", [(41, y), (59, y)], 3, 3)


def _kaktus(m) -> None:
    m.poly("a", *_bogen(50, 60, 38, 38, 180, 360, 30))
    m.poly("d", (8, 60), (92, 60), (92, 64), (8, 64))
    for ton, r in (("d", 3.4), ("h", 0.0)):
        for zug, w in (([(50, 14), (50, 90)], 19), ([(28, 38), (28, 58), (50, 64)], 12), ([(73, 28), (73, 50), (50, 56)], 12)):
            for i in range(len(zug) - 1):
                m.zug(ton, zug[i:i + 2], w + r, w + r)
            for x, y in zug[:-1]:
                m.kreis(ton, x, y, (w + r) / 2)
    m.poly("m", (50, 5), (56, 7), (59.5, 14), (59.5, 90), (50, 90))
    for x, y, y2 in ((45, 16, 86), (54.5, 16, 86), (28, 38, 54), (73, 28, 46)):
        m.zug("d", [(x, y), (x, y2)], 1.8, 1.8)
    m.poly("d", (14, 90), (30, 84), (70, 84), (86, 90), (70, 95), (30, 95))


def _huhn(m) -> None:
    """Es war bei jeder Parade dabei."""
    m.poly("h", (30, 24), (44, 24), (52, 40), (66, 48), (80, 34), (92, 24), (88, 36), (97, 36), (89, 46), (95, 52),
           (84, 64), (70, 76), (48, 78), (32, 66), (28, 48))
    m.poly("m", (46, 50), (68, 54), (84, 50), (76, 64), (60, 68), (50, 62))
    m.poly("d", (52, 56), (66, 59), (74, 57), (62, 62))
    m.poly("a", (30, 32), (14, 38), (30, 42))                                      # Schnabel
    m.poly("a", (31, 43), (37, 43), (34, 54))
    m.poly("m", (20, 26), (24, 12), (38, 6), (50, 12), (53, 27))                   # Stahlhelm
    m.poly("h", (17, 25), (55, 25), (55, 30), (17, 30))
    m.poly("d", (31, 33), (40, 33), (38, 38), (33, 38))
    for x in (50, 63):
        m.zug("a", [(x, 76), (x, 92)], 4, 4)
        m.poly("a", (x - 10, 94), (x, 88), (x + 7, 94))


LOGOS = {
    "widder": ("WIDDER", _widder), "falke": ("FALKE", _falke), "skorpion": ("SKORPION", _skorpion),
    "wolf": ("WOLF", _wolf), "kobra": ("KOBRA", _kobra), "koloss": ("KOLOSS", _koloss),
    "gasmaske": ("GASMASKE", _gasmaske), "kaktus": ("KAKTUS", _kaktus), "huhn": ("HUHN", _huhn),
}

_BILD: dict = {}


def fuer_team(team: int) -> str:
    """Das Logo der Mannschaft; alles ausser Rot und Blau ist das freie Team."""
    return K.TEAMS["logos"][team] if team in (0, 1) else K.TEAMS["logo_frei"]


def farben_fuer(team: int) -> tuple:
    return FARBEN[team if team in (0, 1) else -1]


def bild(name: str, gross: int, farben=None, rand: bool = True) -> pygame.Surface:
    """Das Logo `name` als Quadrat von `gross` Pixeln, durchsichtig."""
    farben = tuple(farben or FARBEN[0])
    key = (name, gross, farben, rand)
    hit = _BILD.get(key)
    if hit is not None:
        return hit
    n = gross * GROSS
    m = _Maler(n, farben)
    LOGOS[name][1](m)
    s = m.s
    if rand:
        # Ein dunkler Rand haelt das Zeichen auf jedem Grund zusammen.
        d = max(GROSS, int(n * 0.018))
        dunkel = pygame.mask.from_surface(s, 100).to_surface(setcolor=farben[4], unsetcolor=LEER)
        voll = pygame.Surface((n + 2 * d, n + 2 * d), pygame.SRCALPHA)
        schritte = max(12, d * 7)                     # zu wenige, und die Spitzen fransen aus
        for i in range(schritte):
            w = math.tau * i / schritte
            voll.blit(dunkel, (d + math.cos(w) * d, d + math.sin(w) * d))
        voll.blit(s, (d, d))
        s = voll
    # Erst mit Alpha malnehmen, sonst saeumt das Verkleinern die Kanten schwarz.
    fertig = pygame.transform.smoothscale(s.premul_alpha(), (gross, gross))
    _BILD[key] = raus = _ohne_premul(fertig)
    return raus


def _ohne_premul(s: pygame.Surface) -> pygame.Surface:
    """Zurueck zu gewoehnlichem Alpha: das Spiel blittet ueberall so."""
    for y in range(s.get_height()):
        for x in range(s.get_width()):
            r, g, b, a = s.get_at((x, y))
            if 0 < a < 255:
                s.set_at((x, y), (min(255, r * 255 // a), min(255, g * 255 // a), min(255, b * 255 // a), a))
    return s
