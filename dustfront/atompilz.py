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
from array import array
from bisect import bisect_left
from operator import itemgetter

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
# Der Staub am Fuss: wie _STAUB, aber mit tieferen Schatten (seit 0.34.234) -
# _STAUB selbst faerbt den Kraterrand und bleibt, wie es ist.
_FUSS = ((44, 32, 24), (63, 46, 33), (84, 63, 44), (106, 81, 57), (129, 102, 73), (153, 124, 92),
         (177, 146, 110), (200, 168, 129), (222, 193, 152))
# Glut von fast erloschen bis weiss.
_GLUT = ((74, 22, 14), (128, 36, 16), (184, 60, 18), (228, 96, 26), (250, 146, 46), (255, 196, 88),
         (255, 230, 150), (255, 248, 214))
_LICHT = (-0.50, -0.38, 0.78)            # woher das Licht kommt (x, y, z)

FILM_TAKT = 60.0                         # Bilder je s im Film (film_weiter)
SCHATTEN_TEILER = 4                      # so viel kleiner entsteht der Schatten des Staubs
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
_MASKEN: dict = {}                       # id des Ballens -> (Maske, Punkte, Ballen)
_GROESSEN = (5, 7, 9, 11, 14, 17, 20, 24, 28, 33, 39, 46)
_GRENZEN = [g + 1.5 for g in _GROESSEN[:-1]]     # bis zu diesem Radius gilt die Groesse (_groesse_fuer)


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
    toene = _FUSS if staub else _RAUCH
    weg = zerfall / float(ZERFALL)
    fuell = s.fill
    for x, y, k, hell, z in _gestalt(radius, variante):
        if staub:
            # Der Staub am Fuss (seit 0.34.234): der Ballen schmilzt vom Rand
            # her und bleibt dabei eine Kugel. Fiel er ueberall zugleich
            # auseinander, lag ueber dem Boden ein flaches Sieb, durch das alles
            # flimmerte, was sich darunter bewegte. Unten ist er dunkler: dort
            # liegt er im eigenen Schatten.
            if 0.86 * math.hypot(x, y) / radius + 0.22 * z > 1.08 - 0.94 * weg:
                continue
            hell = hell * 1.15 - 0.34 * max(0.0, (y + 0.35 * x) / radius) ** 1.5
        elif z < weg:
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
    # Jeder Punkt ist ganz da oder ganz weg: mit RLE ueberspringt der Blit die
    # Loecher und kopiert den Rest - dasselbe Bild in weniger als der halben
    # Zeit (seit 0.34.248).
    s.set_alpha(255, pygame.RLEACCEL)
    _BALLEN[schluessel] = s
    return s


# Halbe Bildbreite je Groesse, wie in _ballen.
_HALB = [g + 5.0 for g in _GROESSEN]


def _groesse_fuer(radius: float) -> int:
    return bisect_left(_GRENZEN, radius)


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


def _boden_bauen(radius: int):
    """Der verbrannte Boden: in der Mitte eine aufgeworfene Mulde, darum
    schwarze Erde, nach aussen Streifen, die vom Einschlag weg zeigen. Klein
    gemalt und hart vergroessert - so passen die Pixel zum Boden des Spiels.

    Seit 0.34.234 wieder Punkt fuer Punkt der Boden von 0.34.228 bis 0.34.230
    (gewuenscht: "wieder so wie in der version davor"); der schattierte Krater
    aus 0.34.231 ist weg. Geblieben ist nur, dass er in kleinen Stuecken
    entsteht (ein Erzeuger, vorbauen ruft ihn je Bild ein wenig weiter)."""
    n = max(40, radius // 2)
    r = random.Random(4711)
    k = pygame.Surface((2 * n, 2 * n), pygame.SRCALPHA)
    # Strahlen: verwehte Asche.
    for lauf in range(230):
        if lauf % 6 == 5:
            yield
        w = r.uniform(0, 2 * math.pi)
        a, b = r.uniform(0.25, 0.6) * n, r.uniform(0.62, 0.99) * n
        c, d = math.cos(w), math.sin(w)
        ton = r.choice(((22, 16, 14), (34, 25, 20), (48, 35, 27)))
        for i in range(int(a), int(b)):
            if r.random() < 1.05 - (i - a) / max(1.0, b - a):
                q = r.uniform(-1.4, 1.4)
                k.fill(ton + (r.randint(70, 150),), (int(n + c * i - d * q), int(n + d * i + c * q), 1, 1))
    # Verbrannte Erde: erst eine weiche Decke mit unruhigem Rand (winzig
    # gemalt, weich vergroessert) ...
    q = 44
    decke = pygame.Surface((2 * q, 2 * q), pygame.SRCALPHA)
    phasen = [(r.uniform(0, 6), r.uniform(0.02, 0.09), z) for z in (2, 3, 5, 7, 11, 17)]
    for iy in range(2 * q):
        for ix in range(2 * q):
            dx, dy = ix + 0.5 - q, iy + 0.5 - q
            w = math.atan2(dy, dx)
            d = math.hypot(dx, dy) / q / (0.8 + sum(h * math.sin(z * w + p) for p, h, z in phasen))
            deck = 218 * max(0.0, 1.0 - d ** 2.2) * r.uniform(0.78, 1.0)
            decke.set_at((ix, iy), (24, 18, 15, int(deck)))
        if iy % 8 == 7:
            yield
    k.blit(pygame.transform.smoothscale(decke, (2 * n, 2 * n)), (0, 0))
    # ... darauf Koerner, dunkel und hell.
    for lauf in range(int(n * n * 0.16)):
        if lauf % 800 == 799:
            yield
        d = r.random() ** 0.6 * n * 0.86
        w = r.uniform(0, 2 * math.pi)
        ton = r.choice(((16, 12, 11), (24, 18, 15), (52, 40, 32), (12, 9, 8), (84, 66, 50)))
        k.fill(ton + (int(190 * (1.0 - (d / n) ** 2)),),
               (int(n + math.cos(w) * d), int(n + math.sin(w) * d), r.choice((1, 1, 2)), 1))
    # Die Mulde: der Wall hell auf der Lichtseite, das Loch dunkel mit Glas darin.
    mulde = n * 0.21
    p1, p2, p3 = r.uniform(0, 6), r.uniform(0, 6), r.uniform(0, 6)

    def uneben(w):
        return 1.0 + 0.10 * math.sin(3 * w + p1) + 0.07 * math.sin(5 * w + p2) + 0.05 * math.sin(11 * w + p3)
    for lauf in range(int(n * 34)):
        if lauf % 600 == 599:
            yield
        w = r.uniform(0, 2 * math.pi)
        d = mulde * uneben(w) * r.gauss(1.0, 0.14)
        x, y = math.cos(w) * d, math.sin(w) * d
        hell = (-x * 0.6 - y * 0.8) / max(1.0, d) * (1.0 if d > mulde * uneben(w) else -1.0)
        ton = _STAUB[max(0, min(6, int(2.4 + hell * 3.0 + r.uniform(-0.8, 0.8))))]
        k.fill(_misch(ton, (30, 22, 18), 0.35) + (255,), (int(n + x), int(n + y), 2, 1))
    for lauf in range(int(mulde * mulde * 1.6)):
        if lauf % 800 == 799:
            yield
        w = r.uniform(0, 2 * math.pi)
        d = r.random() ** 0.5 * mulde * 0.86 * uneben(w)
        ton = r.choice(((18, 14, 13), (28, 21, 18), (40, 31, 25), (52, 62, 48)))
        k.fill(ton + (255,), (int(n + math.cos(w) * d), int(n + math.sin(w) * d), 1, 1))
    s = _BODEN[radius] = pygame.transform.scale(k, (4 * n, 4 * n))
    yield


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
                 "nester", "wind", "nachbeben", "fuss_schatten", "liste", "koerner_da",
                 "film", "film_halb")

    def __init__(self, pos, ebene: int, radius: float) -> None:
        P = K.ATOMPILZ
        self.x, self.y, self.ebene = float(pos[0]), float(pos[1]), int(ebene)
        self.alter = 0.0
        # Die Zahlen in K.ATOMPILZ gelten fuer den Wirkkreis von heute; ein
        # anderer Radius macht den ganzen Pilz groesser oder kleiner.
        self.masse = m = max(0.3, float(radius) / float(P["je_radius"]))
        from .effekte import ort_saat
        r = random.Random(ort_saat(pos) * 31 + 23)
        self.wind = r.choice((-1.0, 1.0)) * r.uniform(*P["wind"])
        self.nachbeben = 0.0
        self.fuss_schatten = []          # (x, y, Radius, Deckung) je Staubballen, aus ballen_liste
        self.liste = None                # (Alter, Ballen) vom letzten Bild
        self.film = []                   # je 1/60 s, was zu sehen ist (film_weiter), sonst leer
        self.film_halb = None            # (Ballen, was davon noch zu malen ist)
        self.koerner_da = (-1, [])       # (Viertelsekunde, Koerner, die noch zu sehen sind)
        z = P["ballen"]
        # Kappe: Winkel um die Achse, Winkel im Ring, Tiefe im Ring, Groesse,
        # Tempo, Gestalt, Zerfallszeit.
        # Den ersten Winkel gleich als Kosinus und Sinus: er bleibt, wie er ist.
        kappe = [(r.uniform(0, 2 * math.pi), r.uniform(0, 2 * math.pi), r.uniform(0.62, 1.0) ** 0.5,
                  r.uniform(17, 32) * m, r.uniform(0.8, 1.25), r.randrange(4), r.random())
                 for _ in range(z["kappe"])]
        self.kappe = [(math.cos(k[0]), math.sin(k[0])) + k[1:] for k in kappe]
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

    def ballen_liste(self, malen=None) -> list:
        """Alles, was jetzt zu zeichnen ist: (Tiefe, x, y, Bild, halbe Breite).

        Laeuft je Bild ueber bis zu 1710 Ballen, darum steht seit 0.34.248 das
        Nachschlagen der Bilder in jeder Schleife selbst, statt ueber drei
        Aufrufe je Ballen zu gehen. Zwischen zwei Rechenschritten steht der
        Pilz still: dann gilt die Liste vom Bild davor. `malen` bekommt statt
        _ballen, welche Bilder noch fehlen (vorausbauen)."""
        if self.liste is not None and self.liste[0] == self.alter:
            return self.liste[1]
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

        holen = _BALLEN.get
        malen = malen or _ballen
        hoechst_l, hoechst_h = LICHTSTUFEN - 1, HITZESTUFEN - 1
        # Jeder Ballen zerfaellt zu seiner Zeit, nicht alle zugleich.
        z17 = zerfall * 1.7
        quillt = 0.62 + 0.38 * _an(t, 0.7)

        # Das Waelzen der Kappe: am Anfang schnell, dann immer traeger.
        gewaelzt = P["waelzt"] * _an(t, 3.4) * 3.4
        steigt_noch = 1.0 - _weich((t - 0.1) / 0.5)
        schatten = 2.6 * _weich((t - 1.0) / 1.5)
        for cp, sp, theta, tief, rad, tempo, variante, los in self.kappe:
            th = theta + gewaelzt * tempo
            c, s = cos(th), sin(th)
            weit = ring + dick * tief * c
            z = hoch + dick * tief * s * 0.82
            if z < 6.0:
                z = 6.0
            nx, ny, nz = cp * c, sp * c, s
            hell = nx * lx + ny * ly + nz * lz
            licht = 3.35 + hell * 3.45
            # Unterseite und Kehle: von innen beleuchtet.
            innen = (-nz * 0.9 if nz < 0.0 else 0.0) + (-c * 0.8 if c < 0.0 else 0.0)
            heiss = glut * (0.42 + 0.6 * innen) + steigt_noch * 5.0
            zf = 0
            if zerfall > 0.0:
                zf = int((z17 - los * 0.7) * ZERFALL)
                if zf >= ZERFALL:
                    continue
                if zf < 0:
                    zf = 0
            gr = bisect_left(_GRENZEN, rad * quillt)
            li = int(licht + 0.5)
            li = 0 if li < 0 else hoechst_l if li > hoechst_l else li
            hi = int(heiss + 0.5)
            hi = 0 if hi < 0 else hoechst_h if hi > hoechst_h else hi
            b = (holen((gr, variante, li, hi, zf, False))
                 or malen(gr, variante, li, hi, zf, False))
            tiefe = weit * sp * flach
            raus.append((tiefe + z * 0.32, x0 + drift + weit * cp, y0 + tiefe - z, b, _HALB[gr]))
        # Die Kuppel deckt das Loch des Rings zu.
        oben = ring + dick * 0.55
        for phi, weit_, rad, variante, los, q in self.kuppel:
            cp, sp = cos(phi + t * 0.05), sin(phi + t * 0.05)
            weit = weit_ * oben * 0.93
            steil = math.sqrt(max(0.0, 1.0 - weit_ * weit_))
            z = hoch + dick * (0.24 + 0.74 * steil) + 5.0 * sin(t * 0.9 + q * 6.0) * m
            nx, ny, nz = cp * weit_, sp * weit_, steil
            hell = nx * lx + ny * ly + nz * lz
            zf = 0
            if zerfall > 0.0:
                zf = int((z17 - los * 0.7) * ZERFALL)
                if zf >= ZERFALL:
                    continue
                if zf < 0:
                    zf = 0
            gr = bisect_left(_GRENZEN, rad * quillt)
            li = int(3.1 + hell * 3.2 + 0.8 * q + 0.5)
            li = 0 if li < 0 else hoechst_l if li > hoechst_l else li
            hi = int(glut * 0.5 + steigt_noch * 5.0 + 0.5)
            hi = 0 if hi < 0 else hoechst_h if hi > hoechst_h else hi
            b = (holen((gr, variante, li, hi, zf, False))
                 or malen(gr, variante, li, hi, zf, False))
            tiefe = weit * sp * flach
            raus.append((tiefe + z * 0.32, x0 + drift + weit * cp, y0 + tiefe - z, b, _HALB[gr]))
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
                zf = 0
                if zerfall > 0.0:
                    zf = int((z17 - los * 0.7) * ZERFALL)
                    if zf >= ZERFALL:
                        continue
                    if zf < 0:
                        zf = 0
                gr = bisect_left(_GRENZEN, rad * (0.95 + 0.25 * kopf))
                li = int(licht + 0.5)
                li = 0 if li < 0 else hoechst_l if li > hoechst_l else li
                hi = int(heiss + 0.5)
                hi = 0 if hi < 0 else hoechst_h if hi > hoechst_h else hi
                b = (holen((gr, variante, li, hi, zf, False))
                     or malen(gr, variante, li, hi, zf, False))
                tiefe = weit * sp * flach
                raus.append((tiefe + z * 0.32, x0 + drift * h * h + weit * cp, y0 + tiefe - z, b, _HALB[gr]))
        # Der Fuss: Staub, der ueber den Boden davonrollt und liegen bleibt.
        # Seit 0.34.234 mit Hoehe: vorn eine Walze, die sich ueberschlaegt
        # (dieselbe Rechnung wie in der Kappe, nur flacher), dahinter Huegel. Was
        # oben liegt, steht im Licht, was unten liegt, im Schatten der anderen.
        self.fuss_schatten = werfen = []
        rollt = P["fuss"] * (0.3 * _an(t, 0.18) + 0.7 * _an(t, P["rollt"])) * m
        legt = max(0.0, (t - P["fuss_steht"]) / P["fuss_legt"])
        if legt < 1.0 and t > 0.05:
            hoehe_ = P["fuss_hoehe"] * m * _an(t, 0.8)
            walze = P["fuss_walze"] * m * _an(t, 0.9)
            gerollt = P["fuss_dreht"] * _an(t, 2.2) * 2.2
            for phi, weit_, rad, lage, variante, los, tempo in self.fuss:
                weg = max(0.0, min(1.0, legt * 1.7 - los * 0.7))
                if weg >= 1.0:
                    continue
                w = phi + 0.03 * sin(t + los * 6.0)
                cp, sp = cos(w), sin(w)
                sinkt = 1.0 - 0.75 * weg
                if weit_ > 0.70:
                    # Die Walze am Rand: oben nach aussen, unten zurueck.
                    th = lage * 2.0 * math.pi - gerollt * tempo
                    c, s = cos(th), sin(th)
                    weit = (0.80 + 0.12 * tempo) * rollt + walze * c
                    z = 3.0 * m + walze * 0.80 * (1.0 + s) * sinkt
                    nx, ny, nz = cp * c, sp * c, s
                    oben = 0.5 + 0.5 * s
                else:
                    # Dahinter Huegel: sie stehen fest und quellen langsam.
                    weit = (0.06 + 1.16 * weit_) * rollt * (0.6 + 0.4 * tempo)
                    huegel = 0.5 + 0.5 * sin(phi * 5.0 + weit_ * 9.0 + 0.35 * t)
                    oben = lage * (0.45 + 0.55 * huegel)
                    z = (2.0 * m + hoehe_ * oben) * sinkt
                    nx, ny, nz = cp * 0.4, sp * 0.4, 0.35 + 0.65 * oben
                hell = nx * lx + ny * ly * 1.2 + nz * lz
                naehe = max(0.0, 1.0 - weit / (170.0 * m))
                # Im Schatten der Kappe (rechts unten) ist er dunkler.
                licht = 1.35 + hell * 2.5 + 1.55 * oben - schatten * 0.5 * max(0.0, 1.0 - weit_ * 1.3)
                gross = rad * (0.45 + 0.55 * _an(t, 0.9)) * (0.80 + 0.22 * weit_) * (1.0 + 0.2 * weg)
                gr = bisect_left(_GRENZEN, gross)
                li = int(licht + 0.5)
                li = 0 if li < 0 else hoechst_l if li > hoechst_l else li
                hi = int(glut * naehe * 0.9 + 0.3)
                hi = hoechst_h if hi > hoechst_h else hi
                zf = int(weg * ZERFALL)
                b = (holen((gr, variante, li, hi, zf, True))
                     or malen(gr, variante, li, hi, zf, True))
                tiefe = weit * sp * 0.92
                x, y = x0 + weit * cp, y0 + tiefe
                raus.append((tiefe + z * 0.32, x, y - z, b, _HALB[gr]))
                werfen.append((x + z * 0.35 + 3.0, y + z * 0.16 + gross * 0.42, gross * (1.0 - 0.85 * weg), 1.0 - weg))
        raus.sort(key=_tiefe)
        self.liste = (self.alter, raus)
        return raus

    # ---- Der Film ------------------------------------------------------
    # Seit 0.34.249: wo jeder Ballen ist, steht mit dem Ort fest. In der
    # Rueckzaehlung wird darum fuer die ersten Sekunden je 1/60 s aufgeschrieben,
    # welche Ballen man ueberhaupt sieht - ein Drittel bis drei Viertel liegen
    # ganz hinter anderen - und wohin sie kommen. Beim Zeichnen faellt die
    # Rechnung weg. Was der Vorlauf nicht schafft, wird wie sonst gerechnet.
    def film_weiter(self) -> bool:
        """Einen halben Schritt weiter: erst die Ballen eines Bildes, beim
        naechsten Aufruf, welche davon man sieht. So bleibt ein Aufruf kurz.
        True: der Film ist fertig."""
        if self.film_halb is None:
            if len(self.film) >= int(K.ATOMPILZ["film"] * FILM_TAKT):
                return True
            self.alter = len(self.film) / FILM_TAKT
            # Statt eines fehlenden Bildes steht erst einmal da, welches es ist.
            fehlt = {}
            liste = self.ballen_liste(lambda *was: fehlt.setdefault(was, was))
            self.liste = None
            self.film_halb = (liste, fehlt)
            return False
        ab = math.floor
        voll = [(_ballen(*b) if type(b) is tuple else b, ab(x - h), ab(y - h))
                for _tief, x, y, b, h in self.film_halb[0]]
        links = min([e[1] for e in voll])
        oben = min([e[2] for e in voll])
        deckt = pygame.mask.Mask((max([e[1] for e in voll]) - links + 2 * int(_HALB[-1]),
                                  max([e[2] for e in voll]) - oben + 2 * int(_HALB[-1])))
        # Von vorn nach hinten: wovon kein Punkt mehr frei ist, das sieht man nie.
        voll.reverse()
        bilder, xs, ys = [], [], []
        for b, x, y in voll:
            m = _MASKEN.get(id(b))
            if m is None:
                m = pygame.mask.from_surface(b)
                m = _MASKEN[id(b)] = (m, m.count(), b)
            ort = (x - links, y - oben)
            if deckt.overlap_area(m[0], ort) < m[1]:
                deckt.draw(m[0], ort)
                bilder.append(b)
                xs.append(x)
                ys.append(y)
        bilder.reverse()
        xs.reverse()
        ys.reverse()
        tupfer, dick = self._tupfer_liste()
        self.film.append((bilder, array("i", xs), array("i", ys),
                          [q[0] for q in tupfer], array("d", [q[1] for q in tupfer]),
                          array("d", [q[2] for q in tupfer]), dick))
        self.film_halb = None
        return False

    def _tupfer_liste(self) -> tuple:
        """Die Schatten des Staubs in Bildpunkten der kleinen Flaeche:
        ([(Bild, links, oben)], groesster Radius)."""
        holen = _SCHEIN.get
        raus, dick = [], 0
        for x, y, r, deck in self.fuss_schatten:
            radius, stufe = int(r / SCHATTEN_TEILER * 1.12 + 0.5), int(deck * 3.99)
            radius = 1 if radius < 1 else radius
            if radius > dick:
                dick = radius
            raus.append((holen(("tupfer", radius, stufe)) or _tupfer(radius, stufe),
                         x / SCHATTEN_TEILER - radius - 0.5, y / SCHATTEN_TEILER - radius - 0.5))
        return raus, dick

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
        # Was neben dem Bild liegt, laesst der Blit selbst aus - schneller, als
        # hier jeden Ballen danach zu fragen.
        nr = int(t * FILM_TAKT + 1e-6)
        if nr < len(self.film) and ex == int(ex) and ey == int(ey):
            bild = self.film[nr]
            ix, iy = int(ex), int(ey)
            blits = [(b, (x - ix, y - iy)) for b, x, y in zip(bild[0], bild[1], bild[2])]
            self._schatten_legen(ziel, ex, ey, *bild[3:])
        else:
            blits = [(b, (x - ex - halb, y - ey - halb)) for _tief, x, y, b, halb in self.ballen_liste()]
            self._fuss_schatten_malen(ziel, ex, ey)
        _legen(ziel, blits)
        self._koerner_malen(ziel, ex, ey, g)
        self._schein_malen(ziel, ex, ey, g)

    def _fuss_schatten_malen(self, ziel, ex, ey) -> None:
        """Der Schatten, den der Staub auf den Boden wirft (seit 0.34.234), auch
        auf alles, was sich dort bewegt: so sieht man, dass er darueber steht und
        nicht als Bild auf dem Boden liegt. Klein gemalt, in Stufen vergroessert
        - Hunderte grosse Schatten einzeln kosteten zu viel."""
        tupfer, dick = self._tupfer_liste()
        self._schatten_legen(ziel, ex, ey, [q[0] for q in tupfer], [q[1] for q in tupfer],
                             [q[2] for q in tupfer], dick)

    def _schatten_legen(self, ziel, ex, ey, bilder, links, oben, dick) -> None:
        if not bilder:
            return
        T = SCHATTEN_TEILER
        breite, hoehe = ziel.get_size()
        kb, kh = breite // T + 1, hoehe // T + 1
        kx, ky = ex / T, ey / T
        xs = [int(x - kx) for x in links]
        ys = [int(y - ky) for y in oben]
        x0, y0 = min(xs), min(ys)
        breit = 2 * dick + 1
        rahmen = pygame.Rect(x0, y0, max(xs) + breit - x0, max(ys) + breit - y0).clip((0, 0, kb, kh))
        if rahmen.w < 1 or rahmen.h < 1:
            return
        blits = list(zip(bilder, zip(xs, ys)))
        klein = _SCHEIN.get("fuss")
        if klein is None or klein.get_size() != (kb, kh):
            klein = _SCHEIN["fuss"] = pygame.Surface((kb, kh), pygame.SRCALPHA)
        klein.fill((0, 0, 0, 0))
        _legen(klein, blits)
        # Viele uebereinander werden nicht schwaerzer als `fuss_dunkel`.
        klein.fill((255, 255, 255, K.ATOMPILZ["fuss_dunkel"]), rahmen, pygame.BLEND_RGBA_MIN)
        ziel.blit(pygame.transform.scale(klein.subsurface(rahmen), (rahmen.w * T, rahmen.h * T)),
                  (rahmen.x * T, rahmen.y * T))

    def _boden_malen(self, ziel, ex, ey, g) -> None:
        """Der Schatten der Kappe, nach unten rechts versetzt."""
        P = K.ATOMPILZ
        t = self.alter
        breite, hoehe = ziel.get_size()
        if t > 0.3:
            punkte = []
            holen = _PUNKTE.get
            for x, y, aus, phase, teile in self.nester:
                px, py = self.x + x - ex, self.y + y - ey
                if t > aus or not (0 <= px < breite and 0 <= py < hoehe):
                    continue
                heiss = 5.6 * (1.0 - t / aus) + 0.9 * math.sin(t * 5.0 + phase)
                for dx, dy, k in teile:
                    i = int(heiss - abs(dx) * 0.35)
                    if i >= 0:
                        farbe = _GLUT[i if i < 6 else 6]
                        punkte.append((holen((farbe, k)) or _punkt(farbe, k), (int(px + dx), int(py + dy))))
            _legen(ziel, punkte)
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
        # Alle in einem Aufruf (seit 0.34.248), in derselben Folge.
        punkte = []
        an = punkte.append
        holen = _PUNKTE.get
        x0, y0 = self.x - ex, self.y - ey
        if t < 5.0:
            brems = 0.55
            # Was gelandet und verglueht ist, viertelsekundenweise aussortieren:
            # sonst rechnet jedes Bild alle 900 bis zum Schluss mit.
            viertel = int(t * 4.0)
            if self.koerner_da[0] != viertel:
                self.koerner_da = (viertel, [q for q in self.koerner
                                             if q[3] + q[2] / 150.0 + 0.85 > viertel / 4.0])
            for vx, vy, vz, start, k, glueht, ton in self.koerner_da[1]:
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
                    schweif = _GLUT[max(0, 4 - int(a * 2.0))]
                    an((holen((schweif, k)) or _punkt(schweif, k),
                        (int(px - vx * 0.02), int(py - vy * 0.02 + (vz - 300.0 * a) * 0.022))))
                else:
                    farbe = ton
                an((holen((farbe, k)) or _punkt(farbe, k), (int(px), int(py))))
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
                        an((_punkt(_GLUT[2 + int(3 * g["hitze"])], k), (int(px), int(py))))
                    else:
                        an((_punkt(_RAUCH[2 + int(phase) % 4], k), (int(px), int(py))))
        _legen(ziel, punkte)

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


_PUNKTE: dict = {}


def _punkt(farbe, kante: int) -> pygame.Surface:
    """Ein deckendes Quadrat, gemerkt: Hunderte davon legt `_legen` in einem
    Aufruf auf, das geht schneller als ebenso viele fill."""
    s = _PUNKTE.get((farbe, kante))
    if s is None:
        s = _PUNKTE[(farbe, kante)] = pygame.Surface((kante, kante))
        s.fill(farbe)
    return s


def _tupfer(radius: int, deck: int) -> pygame.Surface:
    """Ein kleiner weicher Schatten (Radius in Bildpunkten der kleinen Flaeche)."""
    radius = max(1, radius)
    s = _SCHEIN.get(("tupfer", radius, deck))
    if s is None:
        s = pygame.Surface((2 * radius + 1, 2 * radius + 1), pygame.SRCALPHA)
        for y in range(2 * radius + 1):
            for x in range(2 * radius + 1):
                d = math.hypot(x - radius, (y - radius) * 1.25) / (radius + 0.5)
                if d < 1.0:
                    s.set_at((x, y), (16, 11, 9, int((28 + 34 * deck) * (1.0 - d * d))))
        _SCHEIN[("tupfer", radius, deck)] = s
    return s


_tiefe = itemgetter(0)


def _legen(ziel, blits) -> None:
    """Viele Bilder auf einmal (fblits gibt es nur in neueren pygame-ce)."""
    if hasattr(ziel, "fblits"):
        ziel.fblits(blits)
    else:
        ziel.blits(blits, False)


# ══════════════════════════════════════════════════════════════════
# Ausloesen (effekte.ARTEN "atom", bei Gastgeber und Gast)
# ══════════════════════════════════════════════════════════════════

_VORAUS: dict = {}                       # der Pilz, der als naechster kommt (vorausbauen)


def _voraus_schluessel(pos, radius: float) -> tuple:
    from .effekte import ort_saat
    return ort_saat(pos), float(radius)       # daraus wuerfelt Atompilz alles


def vorausbauen(pos, radius: float, sekunden: float = 0.004, rest=None) -> bool:
    """Den Pilz an diesem Ort schon bauen (seit 0.34.248): sein Ablauf steht
    mit dem Ort fest. Erst der Film (Atompilz.film_weiter) samt den Bildern der
    Ballen, dann die Bilder fuer die Zeit danach. Vorher entstanden rund 1400
    davon in der ersten Sekunde nach der Explosion.

    `rest`: so viele s sind es bis zur Explosion. Damit verteilt sich die Arbeit
    gleichmaessig bis kurz davor (seit 0.34.249) - alles hintereinander weg hat
    die Rueckzaehlung sekundenlang gebremst. Je Aufruf hoechstens etwa
    `sekunden`; was dann fehlt, rechnet der Pilz selbst. True: fertig."""
    import time
    ab = time.perf_counter()
    schluessel = _voraus_schluessel(pos, radius)
    v = _VORAUS.get(schluessel)
    P = K.ATOMPILZ
    if v is None or "zeiten" not in v:        # auch, wenn gl_pilz ihn angefangen hat
        _VORAUS.clear()
        zeiten = [P["film"] + i * 0.1 for i in range(int((P["dauer"] - P["film"]) * 10.0))]
        zeiten.reverse()
        _VORAUS[schluessel] = dict(pilz=Atompilz(pos, 0, radius), zeiten=zeiten, fehlt={}, rest=rest, faellig=0.0)
        return False
    pilz, zeiten, fehlt = v["pilz"], v["zeiten"], v["fehlt"]
    if rest is not None:
        # Was noch offen ist, geteilt durch die Zeit, die noch bleibt.
        offen = 2 * (int(P["film"] * FILM_TAKT) - len(pilz.film)) + len(zeiten)
        alt = rest if v["rest"] is None else v["rest"]
        v["faellig"] += offen * max(0.0, alt - rest) / max(0.05, alt - P["film_reserve"])
        v["rest"] = rest
    while True:
        if rest is not None:
            if v["faellig"] < 1.0:
                return False
        halb = pilz.film_halb
        if halb is not None and halb[1]:
            _ballen(*halb[1].popitem()[0])
        elif fehlt:
            _ballen(*fehlt.popitem()[0])
        else:
            v["faellig"] = max(0.0, v["faellig"] - 1.0)
            if pilz.film_weiter():
                if not zeiten:
                    return True
                pilz.alter = zeiten.pop()
                pilz.ballen_liste(lambda *was: fehlt.setdefault(was, was))
                pilz.liste = None
        if time.perf_counter() - ab > sekunden:
            # Rueckstand nicht auftuermen: ein langsamer Rechner laesst aus.
            v["faellig"] = min(v["faellig"], 4.0)
            return False


def _pilz_holen(pos, ebene: int, radius: float) -> Atompilz:
    """Der vorausgebaute Pilz, wenn es ihn fuer diesen Ort gibt, sonst ein neuer."""
    v = _VORAUS.pop(_voraus_schluessel(pos, radius), None)
    if v is None:
        return Atompilz(pos, ebene, radius)
    pilz = v["pilz"]
    pilz.x, pilz.y, pilz.ebene = float(pos[0]), float(pos[1]), int(ebene)
    pilz.alter, pilz.liste, pilz.fuss_schatten, pilz.film_halb = 0.0, None, [], None
    return pilz


def zuenden(welt, pos, ebene: int, radius: float) -> None:
    pilz = _pilz_holen(pos, ebene, radius)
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
    if hasattr(ziel, "schleier"):
        # Das Ziel liegt auf der Grafikkarte: dann rechnet sie auch (gl_pilz.py).
        from . import gl_pilz
        for p in welt.atompilze:
            gl_pilz.zeichnen(p, ziel, ecke.x, ecke.y)
        return
    for p in welt.atompilze:
        p.zeichnen(ziel, ecke.x, ecke.y)


def frisch(welt):
    """Der juengste Pilz, solange er noch waechst - sonst None."""
    for p in reversed(welt.atompilze):
        if p.alter < K.ATOMPILZ["schauen"]:
            return p
    return None
