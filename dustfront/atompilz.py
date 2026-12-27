"""
DUSTFRONT - Der Atompilz (seit 0.34.228)
========================================

Gewuenscht: "Die Atombombe solltest du komplett nochmal neu machen. Sie sollte
keine Effekte wiederverwenden ... einen richtig fetten, dreidimensionalen
Atompilz, der aus extrem vielen Partikeln besteht."

Darum steht hier alles fuer sich, ohne einen Baustein aus effekte.py.

**Woraus er besteht.** Aus rund tausend **Ballen**, jeder selbst ein Haufen aus
Dutzenden Pixel-Teilchen, plus Tausenden einzelner Koerner (Glut, Brocken,
Asche). Jeder Ballen hat einen Ort im Raum (x, y am Boden, z darueber):

* **Kappe** - ein Ring, der sich um sich selbst waelzt (ein Torus): innen
  steigt es auf, oben rollt es nach aussen, aussen sinkt es, unten wird es
  wieder hineingezogen. Darueber eine Kuppel, damit oben kein Loch ist.
* **Stiel** - eine Saeule, in der es sich drehend nach oben zieht.
* **Fuss** - Staub, der vom Einschlag weg ueber den Boden rollt.

**Warum er raeumlich aussieht.** Jeder Ballen kennt seine Richtung nach aussen.
Daraus folgt, wie viel Licht er bekommt (es kommt von oben links, wie ueberall
im Spiel), und im Ballen selbst noch einmal jedes Teilchen. Gezeichnet wird von
hinten nach vorn. Was unter der Kappe liegt, steht in ihrem Schatten; solange
es drinnen glueht, leuchten die Falten von innen.

**Was es kostet.** Die Bilder der Ballen werden gemerkt (Groesse, Gestalt,
Licht, Hitze, Zerfall) und schon waehrend der Rueckzaehlung gemalt
(`vorbauen`). Je Bild bleiben tausend kleine Blits. Der Zufall kommt aus dem
Ort: Gastgeber und Gast sehen denselben Pilz.

Zahlen in K.ATOMPILZ.
"""

from __future__ import annotations

import math
import random

import pygame

from . import config as K

# ══════════════════════════════════════════════════════════════════
# Farben
# ══════════════════════════════════════════════════════════════════

# Rauch und Staub von ganz im Schatten bis ganz im Licht.
_RAUCH = ((22, 16, 17), (37, 28, 27), (57, 43, 39), (82, 63, 55), (110, 86, 73), (139, 111, 93),
          (168, 138, 115), (197, 166, 139), (226, 198, 168))
_STAUB = ((74, 55, 38), (92, 70, 48), (110, 85, 59), (128, 100, 70), (146, 116, 82), (163, 131, 95),
          (180, 147, 108), (197, 164, 123), (214, 183, 141))
# Glut von fast erloschen bis weiss.
_GLUT = ((74, 22, 14), (128, 36, 16), (184, 60, 18), (228, 96, 26), (250, 146, 46), (255, 196, 88),
         (255, 230, 150), (255, 248, 214))
_LICHT = (-0.50, -0.38, 0.78)            # woher das Licht kommt (x, y, z)

LICHTSTUFEN = 9
HITZESTUFEN = 8
ZERFALL = 6                              # Stufen, in denen ein Ballen in Teilchen zerfaellt


def _misch(a, b, f: float) -> tuple:
    return (int(a[0] + (b[0] - a[0]) * f), int(a[1] + (b[1] - a[1]) * f), int(a[2] + (b[2] - a[2]) * f))


# ══════════════════════════════════════════════════════════════════
# Die Ballen
# ══════════════════════════════════════════════════════════════════

_GESTALT: dict = {}
_BALLEN: dict = {}
_GROESSEN = (5, 7, 9, 11, 14, 17, 20, 24, 28, 33, 39, 46)


def _gestalt(radius: int, variante: int) -> list:
    """Die Teilchen eines Ballens: (x, y, Kante, Licht, Zufall) - eine Kugel aus
    kleinen Quadraten mit buckligem Rand, von hinten nach vorn geordnet."""
    schluessel = (radius, variante)
    g = _GESTALT.get(schluessel)
    if g is not None:
        return g
    r = random.Random(radius * 131 + variante * 17)
    kante = 2 if radius < 9 else 3 if radius < 17 else 4
    # Buckel am Rand: so ist der Umriss Blumenkohl und kein Kreis.
    buckel = [(r.uniform(0, 2 * math.pi), r.uniform(0.10, 0.22), r.uniform(2.0, 4.0)) for _ in range(3)]
    raus = []
    n = max(1, int(math.ceil(radius / kante)))
    for iy in range(-n - 1, n + 2):
        for ix in range(-n - 1, n + 2):
            x = ix * kante + r.uniform(-1.0, 1.0)
            y = iy * kante + r.uniform(-1.0, 1.0)
            d = math.hypot(x, y) / radius
            w = math.atan2(y, x)
            rand = 0.84 + sum(h * math.sin(w * z + p) for p, h, z in buckel) * 0.55
            if d > rand:
                continue
            nx, ny = x / radius, y / radius
            nz = math.sqrt(max(0.0, 1.0 - min(1.0, d / max(0.5, rand)) ** 2))
            # Im Bild ist oben zugleich hinten und hoch: y zaehlt doppelt.
            licht = nx * _LICHT[0] + ny * (_LICHT[1] - 0.34) + nz * 0.52 + r.uniform(-0.13, 0.13)
            k = kante + (1 if r.random() < 0.35 else 0)
            raus.append((x, y, k, licht, r.random()))
    r.shuffle(raus)
    raus.sort(key=lambda t: t[3])
    _GESTALT[schluessel] = raus
    return raus


def _ballen(groesse: int, variante: int, licht: int, hitze: int, zerfall: int, staub: bool) -> pygame.Surface:
    """Ein Ballen als Bild, gemerkt. `licht` 0..8 im Ganzen, `hitze` 0..7 (0:
    kalt), `zerfall` 0..5: so viele Teilchen fehlen schon."""
    schluessel = (groesse, variante, licht, hitze, zerfall, staub)
    s = _BALLEN.get(schluessel)
    if s is not None:
        return s
    radius = _GROESSEN[groesse]
    m = radius + 5
    s = pygame.Surface((2 * m, 2 * m), pygame.SRCALPHA)
    toene = _STAUB if staub else _RAUCH
    weg = zerfall / float(ZERFALL)
    fuell = s.fill
    for x, y, k, hell, z in _gestalt(radius, variante):
        if z < weg:
            continue
        stufe = max(0, min(LICHTSTUFEN - 1, int(licht + hell * 5.2 - 0.6)))
        farbe = toene[stufe]
        if hitze:
            # Heiss leuchtet es aus den Falten: dunkle Teilchen gluehen zuerst.
            h = hitze + (0.35 - hell) * 2.2 + (z - 0.5) * 1.4 - 1.0
            if h > 0.0:
                i = min(HITZESTUFEN - 1, int(h))
                farbe = _misch(farbe, _GLUT[i], min(1.0, 0.34 + 0.16 * h))
        fuell(farbe + (255,), (int(m + x - k / 2.0), int(m + y - k / 2.0), k, k))
    _BALLEN[schluessel] = s
    return s


def _groesse_fuer(radius: float) -> int:
    for i, g in enumerate(_GROESSEN):
        if radius <= g + 1.5:
            return i
    return len(_GROESSEN) - 1


_VORRAT: list = []


def vorbauen(sekunden: float = 0.004) -> bool:
    """Malt die haeufigsten Ballen auf Vorrat, hoechstens `sekunden` lang
    (waehrend der Rueckzaehlung, je Bild einmal). True: fertig."""
    import time
    if not _VORRAT:
        for hitze in (0, 2, 4, 6):
            for licht in range(1, LICHTSTUFEN):
                for groesse in range(4, len(_GROESSEN)):
                    for variante in range(4):
                        _VORRAT.append((groesse, variante, licht, hitze, 0, False))
        for licht in range(1, LICHTSTUFEN):
            for groesse in range(4, 11):
                for variante in range(4):
                    _VORRAT.append((groesse, variante, licht, 0, 0, True))
        _VORRAT.append(None)
        _VORRAT.reverse()
    ab = time.perf_counter()
    while _VORRAT[-1] is not None:
        _ballen(*_VORRAT.pop())
        if time.perf_counter() - ab > sekunden:
            return False
    # Dann der Boden, der bleibt, ebenso stueckweise (seit 0.34.231).
    return _boden_weiter(int(K.ATOMSCHLAG["radius"]), max(0.0, sekunden - (time.perf_counter() - ab)))


# ══════════════════════════════════════════════════════════════════
# Was am Boden bleibt
# ══════════════════════════════════════════════════════════════════

_BODEN: dict = {}
_BODEN_BAU: dict = {}                    # Radius -> Bau, der gerade laeuft (vorbauen)
_RISSE: dict = {}

# Erde im Krater, vom Schatten ins Licht, und Glas am Grund (geschmolzener Sand).
_KRATER_ERDE = ((13, 10, 9), (22, 17, 14), (33, 26, 21), (46, 36, 28), (61, 48, 37), (78, 62, 47),
                (97, 78, 59), (118, 96, 73), (142, 117, 90))
_KRATER_GLAS = ((11, 12, 11), (17, 19, 17), (24, 27, 23), (32, 36, 30), (42, 47, 38), (54, 60, 48),
                (76, 82, 66), (132, 140, 118))
_BAYER = ((0, 8, 2, 10), (12, 4, 14, 6), (3, 11, 1, 9), (15, 7, 13, 5))


def _rauschfeld(r, groesse: int):
    """Wertrauschen: ein Gitter aus Zufallszahlen, weich dazwischen - ruhige
    Flecken statt Pixelrauschen."""
    werte = [[r.random() for _ in range(groesse)] for _ in range(groesse)]

    def wert(x: float, y: float) -> float:
        x0, y0 = int(math.floor(x)), int(math.floor(y))
        fx, fy = x - x0, y - y0
        fx, fy = fx * fx * (3.0 - 2.0 * fx), fy * fy * (3.0 - 2.0 * fy)
        x0, y0 = x0 % groesse, y0 % groesse
        x1, y1 = (x0 + 1) % groesse, (y0 + 1) % groesse
        a = werte[y0][x0] + (werte[y0][x1] - werte[y0][x0]) * fx
        b = werte[y1][x0] + (werte[y1][x1] - werte[y1][x0]) * fx
        return a + (b - a) * fy
    return wert


def _risse(radius: int) -> list:
    """Die Risse im Kratergrund: Linien von nahe der Mitte nach aussen, mit
    Abzweigen (in Bodenpixeln ab der Mitte). Der Boden malt sie dunkel, der
    Pilz laesst sie eine Weile gluehen (_boden_malen)."""
    raus = _RISSE.get(radius)
    if raus is not None:
        return raus
    n = max(40, radius // 2)
    kr = n * 0.24
    r = random.Random(5151)
    raus = []
    for i in range(7):
        w = 2 * math.pi * i / 7 + r.uniform(-0.3, 0.3)
        d = kr * r.uniform(0.04, 0.1)
        ende = kr * r.uniform(0.3, 0.6)
        punkte = [(math.cos(w) * d, math.sin(w) * d)]
        while d < ende:
            d += r.uniform(3.0, 5.0)
            w += r.uniform(-0.12, 0.12)
            punkte.append((math.cos(w) * d, math.sin(w) * d))
            if r.random() < 0.08 and d < ende * 0.8:
                ast_w, ast_d = w + r.choice((-1, 1)) * r.uniform(0.4, 0.8), d
                ast = [punkte[-1]]
                for _ in range(r.randint(2, 4)):
                    ast_d += r.uniform(3.0, 5.0)
                    ast_w += r.uniform(-0.2, 0.2)
                    ast.append((math.cos(ast_w) * ast_d, math.sin(ast_w) * ast_d))
                raus.append(ast)
        raus.append(punkte)
    _RISSE[radius] = raus
    return raus


def _boden_bauen(radius: int):
    """Baut den Boden, der nach dem Atomschlag bleibt, in kleinen Stuecken
    (ein Erzeuger: vorbauen ruft ihn je Bild ein wenig weiter).

    Seit 0.34.231 neu (gemeldet: "Dieser Fleck, der noch bleibt, soll besser
    aussehen"). Vorher eine schwarze Scheibe aus Pixelrauschen mit einem
    hellen, krisseligen Ring. Jetzt:

    * ein Krater mit Hoehe: eine Mulde, ein aufgeworfener Wall, ausgeworfene
      Erde dahinter - jeder Punkt aus seiner Neigung und dem Licht von oben
      links schattiert, im geordneten Raster (kein Rauschen),
    * am Grund geschmolzener Sand als dunkelgruenes Glas, Risse darin,
    * Brocken und Schollen auf dem Wall,
    * darum verbrannte Erde: Russ in ruhigen Flecken, nach aussen weich
      auslaufend, mit Strahlen, die vom Krater weg zeigen."""
    n = max(40, radius // 2)
    r = random.Random(4711)
    k = pygame.Surface((2 * n, 2 * n), pygame.SRCALPHA)
    flecken = _rauschfeld(r, 16)
    rand_rauschen = _rauschfeld(r, 32)
    # 1. Verbrannte Erde: grob gerechnet, weich vergroessert.
    q = max(40, n // 2)
    decke = pygame.Surface((2 * q, 2 * q), pygame.SRCALPHA)
    for iy in range(2 * q):
        for ix in range(2 * q):
            dx, dy = (ix + 0.5 - q) / q, (iy + 0.5 - q) / q
            d = math.hypot(dx, dy)
            if d >= 1.0:
                continue
            w = math.atan2(dy, dx)
            kante = 0.74 + 0.13 * rand_rauschen(w * 5.1 + 7.0, 3.0) + 0.08 * flecken(dx * 4 + 3, dy * 4 + 3)
            if d >= kante:
                continue
            u = max(0.0, (d - 0.22) / max(0.05, kante - 0.22))
            deck = 236.0 * (1.0 - u ** 1.5) * (0.80 + 0.20 * flecken(dx * 9.0, dy * 9.0))
            farbe = _misch((13, 10, 9), (34, 26, 20), u ** 1.3)
            decke.set_at((ix, iy), farbe + (int(max(0.0, min(255.0, deck))),))
        if iy % 6 == 5:
            yield
    k.blit(pygame.transform.smoothscale(decke, (2 * n, 2 * n)), (0, 0))
    yield
    kr = n * 0.24                                         # Radius des Kraters
    # 2. Strahlen: Russ und ausgeworfener Staub, vom Krater weg.
    for i in range(170):
        w = r.uniform(0, 2 * math.pi)
        a, b = kr * r.uniform(1.15, 1.5), n * r.uniform(0.45, 0.97)
        c, d = math.cos(w), math.sin(w)
        hell = r.random() < 0.22
        ton = (96, 78, 58) if hell else r.choice(((18, 14, 12), (28, 21, 17), (40, 30, 24)))
        dick = r.choice((1, 1, 2))
        for j in range(int(a), int(b), 2):
            f = (j - a) / max(1.0, b - a)
            deck = (90 if hell else 120) * (1.0 - f) ** 1.2
            if deck < 8:
                break
            q_ = r.uniform(-0.8, 0.8) * (1.0 + 1.5 * f)
            k.fill(ton + (int(deck),), (int(n + c * j - d * q_), int(n + d * j + c * q_), dick, 1))
        if i % 20 == 19:
            yield
    # 3. Ein ruhiges Korn in der verbrannten Erde.
    for i in range(int(n * n * 0.035)):
        d = r.random() ** 0.7 * n * 0.86
        w = r.uniform(0, 2 * math.pi)
        if d < kr * 1.2:
            continue
        ton = r.choice(((14, 11, 10), (30, 23, 19), (64, 50, 38)))
        k.fill(ton + (int(70 * (1.0 - (d / n) ** 2)),), (int(n + math.cos(w) * d), int(n + math.sin(w) * d), 1, 1))
    yield
    # 4. Der Krater, Punkt fuer Punkt.
    p1, p2, p3 = r.uniform(0, 6), r.uniform(0, 6), r.uniform(0, 6)
    tief, wall, wall_breite, auswurf = 0.32, 0.13, 0.17, 0.06
    lx, ly, lz = _LICHT
    lang = math.sqrt(lx * lx + ly * ly + lz * lz)
    lx, ly, lz = lx / lang, ly / lang, lz / lang
    weit = int(kr * 1.6) + 2
    for py in range(-weit, weit):
        for px in range(-weit, weit):
            dx, dy = px + 0.5, py + 0.5
            d = math.hypot(dx, dy)
            w = math.atan2(dy, dx)
            kr_w = kr * (1.0 + 0.07 * math.sin(3 * w + p1) + 0.045 * math.sin(5 * w + p2)
                         + 0.03 * math.sin(11 * w + p3))
            rho = d / kr_w
            if rho > 1.55:
                continue
            # Hoehe (in Krater-Radien) und ihre Neigung nach aussen.
            g = 0.0
            if rho < 1.0:
                g += 2.0 * tief * rho
            e = math.exp(-((rho - 1.0) / wall_breite) ** 2)
            g += wall * e * (-2.0 * (rho - 1.0) / (wall_breite * wall_breite))
            if rho > 1.0:
                g -= auswurf * math.exp(-(rho - 1.0) / 0.4) / 0.4
            c, s_ = (dx / d, dy / d) if d > 0.01 else (0.0, 0.0)
            nx, ny, nz = -g * c, -g * s_, 1.0
            laenge = math.sqrt(nx * nx + ny * ny + nz * nz)
            licht = max(0.0, (nx * lx + ny * ly + nz * lz) / laenge)
            if rho < 1.0:
                licht *= 0.72 + 0.28 * rho * rho             # tief unten kommt weniger Licht hin
            fleck = flecken(px * 0.11 + 40.0, py * 0.11 + 40.0)
            # Ein feines Korn, damit grosse Flaechen nicht glatt wirken.
            korn = ((px * 73856093) ^ (py * 19349663)) % 1000 / 1000.0 - 0.5
            raster = (_BAYER[py & 3][px & 3] + 0.5) / 16.0 - 0.5
            glas = rho + raster * 0.08 < 0.30 + 0.12 * fleck      # gerasterter Uebergang
            if glas:
                reihe = _KRATER_GLAS
                hell = licht * 0.82 + 0.10 * (fleck - 0.5)
                if licht > 0.93 and fleck > 0.62 and (px * 7 + py * 13) % 5 == 0:
                    hell = 1.0                                 # Glanz auf dem Glas
            else:
                reihe = _KRATER_ERDE
                # Innen und auf dem Wall die Erde, wie sie ist; dahinter
                # verbrannt und dunkler, damit der Wall sich abhebt.
                hell = licht * (0.80 if rho < 1.08 else 0.80 - 0.30 * min(1.0, (rho - 1.08) / 0.3))
                hell += 0.10 * (fleck - 0.5) + 0.06 * korn
            i = int(hell * (len(reihe) - 1) + 0.5 + raster * 0.9)
            farbe = reihe[max(0, min(len(reihe) - 1, i))]
            deck = 255 if rho <= 1.25 else int(255 * ((1.55 - rho) / 0.30) ** 0.8)
            k.set_at((n + px, n + py), farbe + (deck,))
        if py % 3 == 2:
            yield
    # 5. Die Risse im Grund: fein, halb deckend.
    riss = pygame.Surface((2 * n, 2 * n), pygame.SRCALPHA)
    for linie in _risse(radius):
        pygame.draw.lines(riss, (10, 8, 7, 120), False, [(n + x, n + y) for x, y in linie], 1)
    k.blit(riss, (0, 0))
    yield
    # 6. Brocken und Schollen auf dem Wall und dahinter.
    for _ in range(300):
        rho = 0.9 + r.expovariate(1.0 / 0.35)
        if rho > 2.6:
            continue
        w = r.uniform(0, 2 * math.pi)
        d = kr * rho
        x, y = int(n + math.cos(w) * d), int(n + math.sin(w) * d)
        g_ = r.choice((1, 1, 2, 2, 3))
        k.fill((10, 8, 7, 150), (x + 1, y + 1, g_, g_))           # Schatten unten rechts
        k.fill(_KRATER_ERDE[r.choice((3, 4, 4, 5))] + (255,), (x, y, g_, g_))
        k.fill(_KRATER_ERDE[7] + (255,), (x, y, 1, 1))            # Licht oben links
    s = _BODEN[radius] = pygame.transform.scale(k, (4 * n, 4 * n))
    yield s


def _boden_weiter(radius: int, sekunden: float) -> bool:
    """Baut den Boden hoechstens `sekunden` lang weiter. True: fertig."""
    import time
    if radius in _BODEN:
        return True
    bau = _BODEN_BAU.get(radius)
    if bau is None:
        bau = _BODEN_BAU[radius] = _boden_bauen(radius)
    ab = time.perf_counter()
    for _ in bau:
        if radius in _BODEN:
            break
        if time.perf_counter() - ab > sekunden:
            return False
    _BODEN_BAU.pop(radius, None)
    return radius in _BODEN


def _brandboden(radius: int) -> pygame.Surface:
    """Der Boden nach dem Atomschlag, fertig gebaut (notfalls jetzt)."""
    s = _BODEN.get(radius)
    if s is None:
        _boden_weiter(radius, 1e9)
        s = _BODEN[radius]
    return s


_SCHEIN: dict = {}


def _schein(name: str, farbe, hart: float) -> pygame.Surface:
    """Ein weicher Lichtfleck 96 x 96 (zum Addieren), wird vergroessert."""
    s = _SCHEIN.get(name)
    if s is None:
        s = pygame.Surface((96, 96))
        for i in range(48, 0, -1):
            f = (1.0 - i / 48.0) ** hart
            pygame.draw.circle(s, tuple(int(c * f) for c in farbe), (48, 48), i)
        _SCHEIN[name] = s
    return s


def _schatten() -> pygame.Surface:
    """Der Schatten der Kappe am Boden: gekoernt, nach aussen lichter."""
    s = _SCHEIN.get("schatten")
    if s is None:
        s = pygame.Surface((128, 128), pygame.SRCALPHA)
        r = random.Random(99)
        for _ in range(9000):
            d = r.random() ** 0.55 * 63.0
            w = r.uniform(0, 2 * math.pi)
            s.fill((14, 10, 10, int(118 * (1.0 - (d / 64.0) ** 3))),
                   (int(64 + math.cos(w) * d), int(64 + math.sin(w) * d), 2, 2))
        _SCHEIN["schatten"] = s
    return s


# ══════════════════════════════════════════════════════════════════
# Der Pilz
# ══════════════════════════════════════════════════════════════════

def _an(t: float, tau: float) -> float:
    return 1.0 - math.exp(-t / tau) if t > 0.0 else 0.0


def _weich(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)


class Atompilz:
    """Ein Pilz an einem Ort. Laeuft nur mit der Zeit: wo jeder Ballen ist,
    folgt aus seinem Alter."""

    __slots__ = ("x", "y", "ebene", "alter", "masse", "kappe", "kuppel", "stiel", "fuss", "koerner", "asche",
                 "nester", "wind", "nachbeben")

    def __init__(self, pos, ebene: int, radius: float) -> None:
        P = K.ATOMPILZ
        self.x, self.y, self.ebene = float(pos[0]), float(pos[1]), int(ebene)
        self.alter = 0.0
        # Die Zahlen in K.ATOMPILZ gelten fuer den Wirkkreis von heute; ein
        # anderer Radius macht den ganzen Pilz groesser oder kleiner.
        self.masse = m = max(0.3, float(radius) / float(P["je_radius"]))
        r = random.Random(int(abs(pos[0]) * 7 + abs(pos[1]) * 13) * 31 + 23)
        self.wind = r.choice((-1.0, 1.0)) * r.uniform(*P["wind"])
        self.nachbeben = 0.0
        z = P["ballen"]
        # Kappe: Winkel um die Achse, Winkel im Ring, Tiefe im Ring, Groesse,
        # Tempo, Gestalt, Zerfallszeit.
        self.kappe = [(r.uniform(0, 2 * math.pi), r.uniform(0, 2 * math.pi), r.uniform(0.62, 1.0) ** 0.5,
                       r.uniform(17, 32) * m, r.uniform(0.8, 1.25), r.randrange(4), r.random())
                      for _ in range(z["kappe"])]
        self.kuppel = [(r.uniform(0, 2 * math.pi), r.random() ** 0.55, r.uniform(18, 32) * m,
                        r.randrange(4), r.random(), r.uniform(-1, 1)) for _ in range(z["kuppel"])]
        self.stiel = [(r.uniform(0, 2 * math.pi), r.random(), r.uniform(0.55, 1.0), r.uniform(12, 23) * m,
                       r.uniform(0.75, 1.3), r.randrange(4), r.random()) for _ in range(z["stiel"])]
        self.fuss = [(r.uniform(0, 2 * math.pi), r.random() ** 0.6, r.uniform(20, 44) * m,
                      r.uniform(0.0, 1.0), r.randrange(4), r.random(), r.uniform(0.75, 1.2))
                     for _ in range(z["fuss"])]
        # Koerner: aus dem Boden gerissen, im Bogen, viele davon gluehend.
        self.koerner = []
        for _ in range(P["koerner"]):
            w = r.uniform(0, 2 * math.pi)
            v = r.uniform(40, 330) * m
            self.koerner.append((math.cos(w) * v, math.sin(w) * v * 0.8, r.uniform(170, 620) * m ** 0.5,
                                 r.uniform(0.0, 0.35), r.choice((1, 2, 2, 3)), r.random() < 0.55,
                                 r.choice(_RAUCH[1:5])))
        # Asche: faellt nach dem Aufstieg aus der Kappe, minutenlang wirkt es.
        self.asche = [(r.uniform(-1, 1), r.uniform(-1, 1), r.uniform(16, 44), r.uniform(0, 1),
                       r.uniform(0, 6.0), r.choice((1, 1, 2)), r.random() < 0.3) for _ in range(P["asche"])]

        # Glutnester: wo der Boden nachglueht, unregelmaessig verstreut.
        self.nester = []
        for _ in range(P["nester"]):
            w, d = r.uniform(0, 2 * math.pi), r.random() ** 0.6 * radius * 0.72
            self.nester.append((math.cos(w) * d, math.sin(w) * d, r.uniform(5.0, 1.0 * P["dauer"]), r.uniform(0, 6),
                                [(r.gauss(0, 3.2), r.gauss(0, 2.2), r.choice((1, 2, 2, 3)))
                                 for _ in range(r.randrange(3, 10))]))

    # ---- Ablauf --------------------------------------------------------
    def schritt(self, dt: float) -> bool:
        self.alter += dt
        return self.alter < K.ATOMPILZ["dauer"]

    def mass(self) -> dict:
        """Hoehe, Weiten und Hitze des Ganzen zu diesem Zeitpunkt."""
        P = K.ATOMPILZ
        t, m = self.alter, self.masse
        auf = _an(t - 0.25, P["steigt"])
        breit = _an(t - 0.15, P["steigt"] * 0.8)
        hoch = (52.0 + (P["hoehe"] - 52.0) * auf + 4.0 * max(0.0, t - 5.0)) * m
        return dict(
            hoch=hoch,
            ring=(14.0 + 26.0 * _an(t, 0.12) + (P["ring"] - 28.0) * breit + 3.0 * max(0.0, t - 4.0)) * m,
            dick=(24.0 + 32.0 * _an(t, 0.12) + (P["dick"] - 56.0) * _an(t, 1.3)) * m,
            hitze=max(0.0, 1.0 - t / P["gluht"]),
            zerfall=max(0.0, (t - P["steht"]) / max(0.1, P["dauer"] - P["steht"])),
            drift=self.wind * max(0.0, t - 2.0) ** 1.25 * m,
        )

    def ballen_liste(self) -> list:
        """Alles, was jetzt zu zeichnen ist: (Tiefe, x, y, Bild)."""
        P = K.ATOMPILZ
        t, m = self.alter, self.masse
        g = self.mass()
        hoch, ring, dick, hitze, zerfall, drift = (g["hoch"], g["ring"], g["dick"], g["hitze"], g["zerfall"],
                                                   g["drift"])
        flach = P["flach"]
        x0, y0 = self.x, self.y
        raus = []
        lx, ly, lz = _LICHT
        glut = hitze * (HITZESTUFEN - 0.4)
        sin, cos = math.sin, math.cos

        def bild(rad, variante, licht, heiss, los, staub):
            # Jeder Ballen zerfaellt zu seiner Zeit, nicht alle zugleich.
            z = 0
            if zerfall > 0.0:
                z = int((zerfall * 1.7 - los * 0.7) * ZERFALL)
                if z >= ZERFALL:
                    return None
                z = max(0, z)
            return _ballen(_groesse_fuer(rad), variante, max(0, min(LICHTSTUFEN - 1, int(licht + 0.5))),
                           max(0, min(HITZESTUFEN - 1, int(heiss + 0.5))), z, staub)

        # Das Waelzen der Kappe: am Anfang schnell, dann immer traeger.
        gewaelzt = P["waelzt"] * _an(t, 3.4) * 3.4
        steigt_noch = 1.0 - _weich((t - 0.1) / 0.5)
        schatten = 2.6 * _weich((t - 1.0) / 1.5)
        for phi, theta, tief, rad, tempo, variante, los in self.kappe:
            th = theta + gewaelzt * tempo
            c, s = cos(th), sin(th)
            weit = ring + dick * tief * c
            cp, sp = cos(phi), sin(phi)
            z = hoch + dick * tief * s * 0.82
            if z < 6.0:
                z = 6.0
            nx, ny, nz = cp * c, sp * c, s
            hell = nx * lx + ny * ly + nz * lz
            licht = 3.35 + hell * 3.45
            # Unterseite und Kehle: von innen beleuchtet.
            innen = max(0.0, -nz) * 0.9 + max(0.0, -c) * 0.8
            heiss = glut * (0.42 + 0.6 * innen) + steigt_noch * 5.0
            b = bild(rad * (0.62 + 0.38 * _an(t, 0.7)), variante, licht, heiss, los, False)
            if b is not None:
                raus.append((weit * sp * flach + z * 0.32, x0 + drift + weit * cp, y0 + weit * sp * flach - z, b))
        # Die Kuppel deckt das Loch des Rings zu.
        oben = ring + dick * 0.55
        for phi, weit_, rad, variante, los, q in self.kuppel:
            cp, sp = cos(phi + t * 0.05), sin(phi + t * 0.05)
            weit = weit_ * oben * 0.93
            steil = math.sqrt(max(0.0, 1.0 - weit_ * weit_))
            z = hoch + dick * (0.24 + 0.74 * steil) + 5.0 * sin(t * 0.9 + q * 6.0) * m
            nx, ny, nz = cp * weit_, sp * weit_, steil
            hell = nx * lx + ny * ly + nz * lz
            b = bild(rad * (0.62 + 0.38 * _an(t, 0.7)), variante, 3.1 + hell * 3.2 + 0.8 * q,
                     glut * 0.5 + steigt_noch * 5.0, los, False)
            if b is not None:
                raus.append((weit * sp * flach + z * 0.32, x0 + drift + weit * cp, y0 + weit * sp * flach - z, b))
        # Der Stiel: zieht sich hinauf, dreht sich, unten und oben breiter.
        zieht = P["zieht"] * _an(t, 4.0) * 4.0
        hals = max(0.0, hoch - dick * 0.45)
        da = _weich((t - 0.15) / 0.8)
        if da > 0.0:
            for phi, h0, aussen, rad, tempo, variante, los in self.stiel:
                h = (h0 + zieht * tempo) % 1.0
                z = h * hals * da
                # Eine Saeule, die nach oben nie schmaler wird (gewuenscht: unten
                # breit und oben schmal sah aus wie ein Kegel): unten gerade,
                # darueber oeffnet sie sich in die Kappe (deren Unterkante liegt
                # bei etwa 0.8, die Oeffnung muss also schon davor zu sehen sein).
                kopf = max(0.0, h - 0.34) / 0.66
                weit = (P["stiel"] * (0.94 + 0.12 * h) + P["kragen"] * kopf * kopf) * m * aussen * (0.6 + 0.4 * da)
                w = phi + t * 0.55 * tempo + h * 2.4
                cp, sp = cos(w), sin(w)
                hell = cp * lx * 1.35 + sp * ly * 1.1 + 0.16
                licht = 3.7 + hell * 3.6 - schatten * kopf ** 0.7
                heiss = glut * (0.55 + 0.55 * h) + steigt_noch * 5.0
                b = bild(rad * (0.95 + 0.25 * kopf), variante, licht, heiss, los, False)
                if b is not None:
                    raus.append((weit * sp * flach + z * 0.32, x0 + drift * h * h + weit * cp,
                                 y0 + weit * sp * flach - z, b))
        # Der Fuss: Staub, der ueber den Boden davonrollt und liegen bleibt.
        rollt = P["fuss"] * (0.3 * _an(t, 0.18) + 0.7 * _an(t, P["rollt"])) * m
        legt = max(0.0, (t - P["fuss_steht"]) / P["fuss_legt"])
        if legt < 1.0 and t > 0.05:
            for phi, weit_, rad, lage, variante, los, tempo in self.fuss:
                weit = (0.06 + 0.94 * weit_) * rollt * tempo
                w = phi + 0.03 * sin(t + los * 6.0)
                cp, sp = cos(w), sin(w)
                # Vorn quillt es auf, dahinter wird es flach.
                bauch = 0.35 + 0.65 * weit_ * weit_
                z = (2.0 + 40.0 * lage * bauch * _an(t, 0.8) * (1.0 - 0.6 * legt)) * m
                hell = (cp * lx + sp * ly * 1.2) * bauch + lage * 0.7
                naehe = max(0.0, 1.0 - weit / (170.0 * m))
                # Im Schatten der Kappe (rechts unten) ist er dunkler.
                licht = 3.5 + hell * 2.3 - schatten * 0.5 * max(0.0, 1.0 - weit_ * 1.3)
                stufe = int((legt * 1.7 - los * 0.7) * ZERFALL)
                if stufe >= ZERFALL:
                    continue
                b = _ballen(_groesse_fuer(rad * (0.45 + 0.55 * _an(t, 0.9)) * (0.75 + 0.25 * bauch)), variante,
                            max(0, min(LICHTSTUFEN - 1, int(licht + 0.5))),
                            max(0, min(HITZESTUFEN - 1, int(glut * naehe * 0.9 + 0.3))), max(0, stufe), True)
                raus.append((weit * sp * 0.92 + z * 0.32, x0 + weit * cp, y0 + weit * sp * 0.92 - z, b))
        raus.sort(key=_tiefe)
        return raus

    # ---- Bild ----------------------------------------------------------
    def zeichnen(self, ziel, ex: float, ey: float) -> None:
        P = K.ATOMPILZ
        t, m = self.alter, self.masse
        breite, hoehe = ziel.get_size()
        weit = P["fuss"] * 1.35 * m
        if not (-weit < self.x - ex < breite + weit and -weit < self.y - ey < hoehe + weit + P["hoehe"] * 1.6 * m):
            return
        g = self.mass()
        self._boden_malen(ziel, ex, ey, g)
        blits = []
        an = blits.append
        for _tief, x, y, b in self.ballen_liste():
            n = b.get_width()
            px, py = x - ex - n * 0.5, y - ey - n * 0.5
            if -n < px < breite and -n < py < hoehe:
                an((b, (px, py)))
        _legen(ziel, blits)
        self._koerner_malen(ziel, ex, ey, g)
        self._schein_malen(ziel, ex, ey, g)

    def _boden_malen(self, ziel, ex, ey, g) -> None:
        """Der Schatten der Kappe, nach unten rechts versetzt."""
        P = K.ATOMPILZ
        t = self.alter
        breite, hoehe = ziel.get_size()
        fuell = ziel.fill
        if t > 0.3:
            for x, y, aus, phase, teile in self.nester:
                px, py = self.x + x - ex, self.y + y - ey
                if t > aus or not (0 <= px < breite and 0 <= py < hoehe):
                    continue
                heiss = 5.6 * (1.0 - t / aus) + 0.9 * math.sin(t * 5.0 + phase)
                for dx, dy, k in teile:
                    i = int(heiss - abs(dx) * 0.35)
                    if i >= 0:
                        fuell(_GLUT[min(6, i)], (int(px + dx), int(py + dy), k, k))
        # Die Risse im Kratergrund gluehen nach und erkalten von aussen nach
        # innen (seit 0.34.231, dieselben Linien wie im Boden: _risse).
        if 0.2 < t < P["risse"]:
            heiss = 1.0 - t / P["risse"]
            radius = int(K.ATOMSCHLAG["radius"] * self.masse)
            x0, y0 = self.x - ex, self.y - ey
            for linie in _risse(radius):
                for i in range(1, len(linie)):
                    ax, ay = linie[i - 1]
                    aussen = math.hypot(ax, ay) / max(1.0, radius * 0.12)
                    stufe = int(6.5 * heiss - 2.2 * aussen + 0.6 * math.sin(t * 4.0 + i))
                    if stufe < 0:
                        continue
                    bx, by = linie[i]
                    pygame.draw.line(ziel, _GLUT[min(6, stufe)], (int(x0 + ax * 2), int(y0 + ay * 2)),
                                     (int(x0 + bx * 2), int(y0 + by * 2)), 2)
        stark = _weich((self.alter - 1.2) / 1.6) * (1.0 - _weich(g["zerfall"] * 1.4))
        if stark <= 0.03:
            return
        r = int((g["ring"] + g["dick"]) * 1.1)
        s = pygame.transform.scale(_schatten(), (2 * r, int(2 * r * 0.72)))
        s.set_alpha(int(255 * stark))
        ziel.blit(s, (int(self.x - ex + g["drift"] + g["hoch"] * 0.22 - r),
                      int(self.y - ey + g["hoch"] * 0.10 - r * 0.72)))

    def _koerner_malen(self, ziel, ex, ey, g) -> None:
        t, m = self.alter, self.masse
        breite, hoehe = ziel.get_size()
        fuell = ziel.fill
        x0, y0 = self.x - ex, self.y - ey
        if t < 5.0:
            brems = 0.55
            for vx, vy, vz, start, k, glueht, ton in self.koerner:
                a = t - start
                if a <= 0.0:
                    continue
                z = vz * a - 150.0 * a * a
                if z <= 0.0:
                    # Gelandet: noch einen Augenblick glimmen, dann weg.
                    a_land = vz / 150.0
                    if a - a_land > 0.8:
                        continue
                    a, z = a_land, 0.0
                weg = (1.0 - math.exp(-brems * a)) / brems
                px, py = x0 + vx * weg, y0 + vy * weg - z
                if not (0 <= px < breite and 0 <= py < hoehe):
                    continue
                if glueht:
                    farbe = _GLUT[max(0, 7 - int(a * 2.4))]
                    # Ein kurzer Schweif, der zeigt, wohin es fliegt.
                    fuell(_GLUT[max(0, 4 - int(a * 2.0))],
                          (int(px - vx * 0.02), int(py - vy * 0.02 + (vz - 300.0 * a) * 0.022), k, k))
                else:
                    farbe = ton
                fuell(farbe, (int(px), int(py), k, k))
        # Asche und Glut, die lange aus der Kappe rieseln.
        ab = K.ATOMPILZ["steigt"] * 0.9
        ende = 1.0 - g["zerfall"]
        if t > ab and ende > 0.0:
            weite = (g["ring"] + g["dick"]) * 1.12
            for qx, qy, faellt, lage, phase, k, glueht in self.asche:
                if lage > ende:
                    continue
                a = t - ab - lage * 2.0
                if a <= 0.0:
                    continue
                strecke = g["hoch"] + 10.0
                gefallen = (a * faellt * 1.5 + phase * 40.0) % strecke
                z = strecke - gefallen
                px = x0 + g["drift"] * (z / strecke) + qx * weite + math.sin(t * 1.3 + phase) * 5.0
                py = y0 + qy * weite * K.ATOMPILZ["flach"] - z
                if 0 <= px < breite and 0 <= py < hoehe:
                    if glueht and g["hitze"] > 0.0:
                        fuell(_GLUT[2 + int(3 * g["hitze"])], (int(px), int(py), k, k))
                    else:
                        fuell(_RAUCH[2 + int(phase) % 4], (int(px), int(py), k, k))

    def _schein_malen(self, ziel, ex, ey, g) -> None:
        """Das Licht: erst grellweiss ueber allem, dann orange aus der Glut."""
        P = K.ATOMPILZ
        t, m = self.alter, self.masse
        hell = max(0.0, 1.0 - t / 0.9)
        mitte = (self.x - ex + g["drift"], self.y - ey - g["hoch"] * 0.8)
        if hell > 0.0:
            self._leuchten(ziel, "weiss", (255, 246, 220), 1.4, mitte, (230 + 260 * _an(t, 0.3)) * m, hell)
        warm = g["hitze"] ** 1.3
        if warm > 0.03:
            zuckt = 0.9 + 0.1 * math.sin(t * 17.0)
            self._leuchten(ziel, "glut", (150, 66, 20), 1.7, mitte, (g["ring"] + g["dick"]) * 2.1, warm * zuckt)
            self._leuchten(ziel, "boden", (120, 58, 22), 1.5, (self.x - ex, self.y - ey), P["fuss"] * 0.9 * m,
                           warm * zuckt * 0.9)

    @staticmethod
    def _leuchten(ziel, name, farbe, hart, mitte, radius, staerke) -> None:
        bild = _schein(name, farbe, hart)
        if staerke < 0.98:
            bild = bild.copy()
            w = int(255 * max(0.0, min(1.0, staerke)))
            bild.fill((w, w, w), special_flags=pygame.BLEND_RGB_MULT)
        r = int(radius)
        # Nur den sichtbaren Teil vergroessern: ganz waere es eine Flaeche von
        # tausend mal tausend Punkten je Bild.
        breite, hoehe = ziel.get_size()
        rahmen = pygame.Rect(int(mitte[0] - r), int(mitte[1] - r), 2 * r, 2 * r)
        sicht = rahmen.clip(pygame.Rect(0, 0, breite, hoehe))
        if sicht.w < 2 or sicht.h < 2:
            return
        f = 96.0 / max(1, 2 * r)
        quelle = pygame.Rect(int((sicht.x - rahmen.x) * f), int((sicht.y - rahmen.y) * f),
                             max(1, int(math.ceil(sicht.w * f))), max(1, int(math.ceil(sicht.h * f))))
        quelle = quelle.clip(bild.get_rect())
        if quelle.w < 1 or quelle.h < 1:
            return
        ziel.blit(pygame.transform.smoothscale(bild.subsurface(quelle).copy(), sicht.size), sicht.topleft,
                  special_flags=pygame.BLEND_RGB_ADD)


def _tiefe(eintrag) -> float:
    return eintrag[0]


def _legen(ziel, blits) -> None:
    """Viele Bilder auf einmal (fblits gibt es nur in neueren pygame-ce)."""
    if hasattr(ziel, "fblits"):
        ziel.fblits(blits)
    else:
        ziel.blits(blits, False)


# ══════════════════════════════════════════════════════════════════
# Ausloesen (effekte.ARTEN "atom", bei Gastgeber und Gast)
# ══════════════════════════════════════════════════════════════════

def zuenden(welt, pos, ebene: int, radius: float) -> None:
    pilz = Atompilz(pos, ebene, radius)
    welt.atompilze.append(pilz)
    boden = _brandboden(int(radius))
    welt.ebene(ebene).dekal(boden, pos[0], pos[1])
    welt.ruckeln(20.0, "explosion", pygame.Vector2(pos), ebene)
    welt.klang("atomschlag", 1.0, pygame.Vector2(pos), ebene)


def schritt(welt, dt: float) -> None:
    """Altern lassen (Welt.effekte_schritt, auch beim Gast). Solange der Pilz
    steigt, grollt der Boden nach."""
    for p in list(welt.atompilze):
        if not p.schritt(dt):
            welt.atompilze.remove(p)
            continue
        if p.alter < K.ATOMPILZ["grollt"]:
            p.nachbeben -= dt
            if p.nachbeben <= 0.0:
                p.nachbeben = 0.12
                welt.ruckeln(5.0 * (1.0 - p.alter / K.ATOMPILZ["grollt"]), "explosion",
                             pygame.Vector2(p.x, p.y), p.ebene)


def zeichnen(welt, ziel, ecke) -> None:
    for p in welt.atompilze:
        p.zeichnen(ziel, ecke.x, ecke.y)


def frisch(welt):
    """Der juengste Pilz, solange er noch waechst - sonst None."""
    for p in reversed(welt.atompilze):
        if p.alter < K.ATOMPILZ["schauen"]:
            return p
    return None
