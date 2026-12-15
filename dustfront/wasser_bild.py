"""
DUSTFRONT - Wasser ohne Kachelraster (seit 0.34.209)
====================================================

Gewuenscht: "Lass Wasser 10000x besser aussehen, entfern diesen
Kachel-Look". Bis 0.34.208 war jede Wasserkachel ein eigenes Bild von 32
mal 32 Pixeln - man sah das Raster, seicht und tief stiessen in Treppen
aneinander, und jede dritte Kachel war dieselbe.

Hier entsteht das Wasser eines ganzen Bodenblocks (render.BODEN_STUECK) in
einem Stueck. Ohne numpy (wie das ganze Spiel) und ohne Schleife ueber
Pixel - alles mit dem, was pygame in C kann:

* Je Kachel ein Wert (ist hier Wasser? tiefes? welche Farbe?) auf eine
  kleine Flaeche, ein Pixel je Kachel. `smoothscale` zieht sie weich auf
  Weltpixel auf - auf die Kachelmitten ausgerichtet, also liegt der halbe
  Wert genau auf der Kachelkante -, dazwischen etwas Unschaerfe, damit
  Ecken rund werden.
* Ein Rauschen am Weltort macht Ufer und Kante zum tiefen Wasser
  unregelmaessig. Eine Schwelle (`pygame.mask.from_surface`) macht aus dem
  weichen Feld eine scharfe Linie.
* Das Rauschen erreicht nie eine Kachelmitte: wo eine Kachel in die andere
  Art ragt (Ecke, Treppenstufe, Spitze, Inselchen), wird es leiser, und
  das Feld hebt sich sanft (`_ausgesetzt`, `_rauschen_dazu`, `_naegel`).
  So sieht jede Wasserkachel in ihrer Mitte wie Wasser aus und jede
  Landkachel wie Land - geprueft in tests/test_spiel.py fuer alle Karten.
* Saeume haben ueberall dieselbe Breite in Pixeln: Schaum, die Welle vor
  dem Ufer und der nasse Grund an Land kommen aus der Wassermaske, Pixel um
  Pixel geschrumpft oder gewachsen (`_schrumpfen`, `_wachsen`) - in Fetzen
  gerissen von einem feinen Rauschen.
* Grund, Kiesel und Wellen kommen aus grossen Mustern, die am Weltort
  haengen (Periode 512 px) - kein Bild wiederholt sich je Kachel.
* Kanaele (Kartensatz "stadt", eckig) bleiben gemauert: Kai und Stufe
  laufen gerade auf der Kachelkante, mit Schatten an der Mauer.

Die Funken auf der Oberflaeche (`funkeln_zeichnen`) zeichnet der Renderer
in jedem Bild neu: wenige kleine Blits, die Flaeche selbst bleibt gemerkt.
Ein Block kostet beim ersten Mal einige ms; der Renderer baut darum je Bild
hoechstens einen Block um das Bild herum vor (render._vorrat_bauen).

Nur das Bild aendert sich. Wo man gehen, waten und schwimmen kann, haengt
weiter an den Kacheln (K.KACHELN, seicht und sperrt).
"""

from __future__ import annotations

import math
import random

import pygame

from . import config as K

T = K.TILE
RAND = 2                  # Kacheln Rand um den Block fuer die weichen Felder
MUSTER = 512              # Periode der Muster am Weltort (Vielfaches von 256)
RAUSCH = 1024             # Periode des Rauschens fuer Ufer und Kanten
SAUM = 12                 # px Rand um den Block fuer die Saeume am Ufer (Schaum, nasser Grund)
# Ab so vielen andersartigen Nachbarn (von 8) ragt eine Kachel so weit in
# die andere Art, dass das Rauschen ihre Mitte erreichen koennte - gemessen
# an allen Karten mit Wasser (tests/test_spiel.py prueft jede Kachelmitte).
AUSGESETZT = 4
HUB = 44                  # so weit hebt oder senkt eine ausgesetzte Kachel das Feld in ihrer Mitte


def _wasserart(k: int) -> int:
    """0 Land, 1 seicht, 2 tief, 3 Bruecke (darunter ist Wasser)."""
    if k == K.WASSER_SEICHT:
        return 1
    if k == K.WASSER_TIEF:
        return 2
    if k == K.BRUECKE:
        return 3
    return 0


WASSER_KACHELN = frozenset((K.WASSER_SEICHT, K.WASSER_TIEF, K.BRUECKE))


def _mischen(a, b, t: float) -> tuple:
    t = max(0.0, min(1.0, t))
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def _hochziehen(klein: pygame.Surface, bw: int, bh: int, weich: float,
               mehr: int = 0) -> pygame.Surface:
    """Ein Feld mit einem Pixel je Kachel (samt RAND) weich auf Weltpixel:
    der Wert einer Kachel liegt auf ihrer Mitte, dazwischen verlaeuft er.
    Erst auf 4 px je Kachel, dort `weich` Schritte Unschaerfe (macht die
    Ecken rund), dann auf 1 px. Zurueck der Ausschnitt des Blocks, ringsum
    `mehr` px groesser."""
    nw, nh = klein.get_size()
    mw, mh = (nw - 1) * 4 + 1, (nh - 1) * 4 + 1
    mittel = pygame.transform.smoothscale(klein, (mw, mh))
    if weich > 0.0:
        unscharf = getattr(pygame.transform, "gaussian_blur", None)
        if unscharf is not None:
            mittel = unscharf(mittel, max(1, int(round(weich))))
        else:
            # Aelteres pygame: einmal klein und wieder gross ist auch weich.
            k = (max(2, mw // 2), max(2, mh // 2))
            mittel = pygame.transform.smoothscale(pygame.transform.smoothscale(mittel, k),
                                                  (mw, mh))
    gross = pygame.transform.smoothscale(mittel, ((mw - 1) * 8 + 1, (mh - 1) * 8 + 1))
    ab = int((RAND - 0.5) * T) - mehr
    return gross.subsurface((ab, ab, bw + 2 * mehr, bh + 2 * mehr)).copy()


def _ueber(feld: pygame.Surface, wert: float) -> pygame.mask.Mask:
    """Wo das weiche Feld (sein Alpha) ueber `wert` liegt - eine Maske, in C
    gerechnet. Das ist die Schwelle, die aus dem weichen Feld eine Linie
    macht: das Ufer, die Kante zum tiefen Wasser."""
    return pygame.mask.from_surface(feld, max(0, min(254, int(wert))))


def _band(feld: pygame.Surface, von: float, bis: float) -> pygame.mask.Mask:
    """Wo das Feld ueber `von`, aber nicht ueber `bis` liegt: ein Saum."""
    m = _ueber(feld, von)
    m.erase(_ueber(feld, bis), (0, 0))
    return m


def _schrumpfen(m: pygame.mask.Mask, schritte: int) -> list:
    """Die Maske Schritt fuer Schritt um einen Pixel kleiner (abwechselnd
    Kreuz und Quadrat, das gibt ein Achteck - fast rund): [nach 1, nach 2,
    ...]. So haben Saeume am Ufer ueberall dieselbe Breite in Pixeln, egal
    wie steil das weiche Feld dort ist."""
    kreuz = ((1, 0), (-1, 0), (0, 1), (0, -1))
    quadrat = kreuz + ((1, 1), (-1, 1), (1, -1), (-1, -1))
    aus, e = [], m
    for i in range(schritte):
        vorher = e
        for v in (kreuz if i % 2 == 0 else quadrat):
            e = e.overlap_mask(vorher, v)
        aus.append(e)
    return aus


def _wachsen(m: pygame.mask.Mask, schritte: int) -> list:
    """Wie `_schrumpfen`, nur nach aussen: [nach 1, nach 2, ...]."""
    kreuz = ((1, 0), (-1, 0), (0, 1), (0, -1))
    quadrat = kreuz + ((1, 1), (-1, 1), (1, -1), (-1, -1))
    aus, e = [], m
    for i in range(schritte):
        vorher, e = e, e.copy()
        for v in (kreuz if i % 2 == 0 else quadrat):
            e.draw(vorher, v)
        aus.append(e)
    return aus


def _ohne(a: pygame.mask.Mask, b: pygame.mask.Mask) -> pygame.mask.Mask:
    m = a.copy()
    m.erase(b, (0, 0))
    return m


def _kachel_maske(arten, R: int, bw: int, bh: int, rand: int, welche) -> pygame.mask.Mask:
    """Eine Maske genau aus den Kacheln (samt `rand` px ringsum): gesetzt, wo
    `welche(art)` gilt - fuer den gemauerten Kanal."""
    m = pygame.mask.Mask((bw + 2 * rand, bh + 2 * rand))
    kachel = pygame.mask.Mask((T, T), fill=True)
    for j, zeile in enumerate(arten):
        for i, a in enumerate(zeile):
            if welche(a):
                m.draw(kachel, ((i - R) * T + rand, (j - R) * T + rand))
    return m


def _ausschnitt(m: pygame.mask.Mask, rand: int, bw: int, bh: int) -> pygame.mask.Mask:
    """Aus einer Maske mit `rand` px Rand ringsum der Block selbst."""
    k = pygame.mask.Mask((bw, bh))
    k.draw(m, (-rand, -rand))
    return k


def _stufen(groesse, stufen) -> pygame.Surface:
    """Eine Flaeche aus Masken: [(Maske, Farbe mit Alpha)], jede spaetere
    ueber den frueheren. Mehrere Stufen geben einen weichen Rand oder einen
    Verlauf in wenigen Schritten - wie gemalt, ohne Mischen je Pixel."""
    s = pygame.Surface(groesse, pygame.SRCALPHA)
    s.fill((0, 0, 0, 0))
    for m, farbe in stufen:
        if m is not None:
            m.to_surface(s, setcolor=farbe, unsetcolor=None)
    return s


_NAGEL = {}


def _fleck(art: str, wert: int) -> pygame.Surface:
    """Weiche, runde Flecken um eine Kachelmitte (2 x 2 Kacheln gross, die
    Mitte in seiner Mitte), einmal gebaut:

    * "wasser": in der Mitte `wert`, nach aussen 0 (mit BLEND_RGBA_MAX),
      die Linie etwa 8 px von der Mitte;
    * "land": in der Mitte `wert`, nach aussen 255 (mit BLEND_RGBA_MIN);
    * "ruhe": in der Mitte 0, nach aussen 255 (mit BLEND_RGBA_MIN) - wie
      viel Rauschen bleibt;
    * "rest": in der Mitte `wert`, nach aussen 0 (mit BLEND_RGBA_MAX) - die
      Mitte des Rauschens, wo es fehlt;
    * "hub": in der Mitte `wert`, nach aussen 0, Farbe schwarz - mit
      BLEND_RGBA_ADD hebt, mit BLEND_RGBA_SUB senkt er das Feld sanft (das
      Weiss des Feldes bleibt)."""
    hit = _NAGEL.get((art, wert))
    if hit is not None:
        return hit
    D = 2 * T
    s = pygame.Surface((D, D), pygame.SRCALPHA)
    h = T - 0.5
    r0, r1 = {"ruhe": (8.0, 30.0), "rest": (8.0, 30.0), "hub": (0.0, 24.0)}.get(art, (4.0, 16.0))
    farbe = (0, 0, 0) if art == "hub" else (255, 255, 255)
    for y in range(D):
        for x in range(D):
            u = max(0.0, min(1.0, (math.hypot(x - h, y - h) - r0) / (r1 - r0)))
            t = u * u * (3.0 - 2.0 * u)
            if art in ("wasser", "rest", "hub"):
                a = wert * (1.0 - t)
            elif art == "land":
                a = wert + (255 - wert) * t
            else:
                a = 255 * t
            s.set_at((x, y), farbe + (int(a),))
    _NAGEL[(art, wert)] = s
    return s


def _ausgesetzt(arten, R: int, nw: int, nh: int, ist) -> list:
    """Kacheln, die in die andere Art ragen: mindestens AUSGESETZT ihrer 8
    Nachbarn sind anders oder zwei der vier geraden - eine Ecke, eine
    Treppenstufe, ein schmaler Streifen, eine einzelne Kachel. [(Pixel der linken oberen Ecke im Block, Art, wie viele anders)].
    Entschieden nur nach den Kacheln, also in jedem Block gleich - keine
    Naht. `ist(art)` sagt, auf welcher Seite der Linie die Kachel liegt
    (True, False, None: zaehlt nicht)."""
    klasse = [[ist(a) for a in zeile] for zeile in arten]
    aus = []

    def ab(n, a):
        # "Nichts" (Land fuer die tiefe Kante) zaehlt nicht: Land neben
        # tiefem Wasser gilt dort als tief (siehe WasserMaler.block).
        return n is not None and n != a

    for j in range(R - 1, nh - R + 1):
        oben, mitte, unten = klasse[j - 1], klasse[j], klasse[j + 1]
        for i in range(R - 1, nw - R + 1):
            a = mitte[i]
            if a is None:
                continue
            gerade = ab(oben[i], a) + ab(mitte[i - 1], a) + ab(mitte[i + 1], a) + ab(unten[i], a)
            anders = gerade + (ab(oben[i - 1], a) + ab(oben[i + 1], a)
                               + ab(unten[i - 1], a) + ab(unten[i + 1], a))
            # Zwei gerade Nachbarn anders: eine Treppenstufe oder ein Steg -
            # die Unschaerfe kommt von zwei Seiten (ein gerades Ufer nur von einer).
            if anders >= AUSGESETZT or gerade >= 2:
                aus.append((((i - R) * T, (j - R) * T), a, anders))
    return aus


def _rauschen_dazu(feld: pygame.Surface, rauschen: pygame.Surface, bereich, A: int,
                   ausgesetzt, versatz: int) -> None:
    """Das Rauschen (0..2A, Mitte A) aufs Feld - aber um ausgesetzte Kacheln
    herum leiser, in ihrer Mitte gar nicht. Das Rauschen darf das Ufer
    verschieben, aber nie ueber eine Kachelmitte: sonst saehe eine
    Landkachel im Fluss wie Wasser aus und man liefe doch darauf. Ein
    gerades Ufer erreicht es nie bis zur Mitte; eine Ecke oder Spitze schon
    - dort folgt die Linie dem weichen Feld ohne Rauschen und laeuft sanft
    in das verrauschte Ufer daneben ueber (keine Beule, kein Ohr)."""
    if not ausgesetzt:
        feld.blit(rauschen, (0, 0), bereich, special_flags=pygame.BLEND_RGBA_ADD)
        return
    groesse = feld.get_size()
    ruhe = pygame.Surface(groesse, pygame.SRCALPHA)
    ruhe.fill((255, 255, 255, 255))
    rest = pygame.Surface(groesse, pygame.SRCALPHA)
    rest.fill((255, 255, 255, 0))
    f_ruhe, f_rest = _fleck("ruhe", 0), _fleck("rest", A)
    for (px, py), _art, _anders in ausgesetzt:
        pos = (px - T // 2 + versatz, py - T // 2 + versatz)
        ruhe.blit(f_ruhe, pos, special_flags=pygame.BLEND_RGBA_MIN)
        rest.blit(f_rest, pos, special_flags=pygame.BLEND_RGBA_MAX)
    n = rauschen.subsurface(bereich).copy()
    n.blit(ruhe, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    feld.blit(n, (0, 0), special_flags=pygame.BLEND_RGBA_ADD)
    feld.blit(rest, (0, 0), special_flags=pygame.BLEND_RGBA_ADD)


def _naegel(feld: pygame.Surface, ausgesetzt, schwelle: int, versatz: int) -> None:
    """Auch ohne Rauschen zeigt das weiche Feld eine Spitze oder eine
    Treppenstufe etwas zu klein (die Unschaerfe nagt an ihr). Jede
    ausgesetzte Kachel hebt (Wasser) oder senkt (Land) das Feld darum sanft
    um ihre Mitte - die Linie beult sich weich aus, ohne Knubbel. Eine
    Kachel fast allein (7, 8 Nachbarn anders) haelt das nicht: sie bekommt
    in der Mitte fest ihre Seite der Schwelle - ein Inselchen bleibt eine
    Insel."""
    wasser = _fleck("wasser", min(255, schwelle + 60))
    land = _fleck("land", max(0, schwelle - 30))
    hub = _fleck("hub", HUB)
    for (px, py), art, anders in ausgesetzt:
        pos = (px - T // 2 + versatz, py - T // 2 + versatz)
        feld.blit(hub, pos, special_flags=pygame.BLEND_RGBA_ADD if art else pygame.BLEND_RGBA_SUB)
        if anders >= 7:
            if art:
                feld.blit(wasser, pos, special_flags=pygame.BLEND_RGBA_MAX)
            else:
                feld.blit(land, pos, special_flags=pygame.BLEND_RGBA_MIN)


def _wiederholt(s: pygame.Surface, x: float, y: float, P: int, zeichnen) -> None:
    """zeichnen(s, x, y) an x, y und an den Stellen eine Periode daneben,
    soweit sie hineinragen - so laeuft ein Muster nahtlos weiter."""
    for dx in (-P, 0, P):
        for dy in (-P, 0, P):
            if -24 < x + dx < P + 24 and -24 < y + dy < P + 24:
                zeichnen(s, x + dx, y + dy)


class WasserMaler:
    """Malt das Wasser eines Bodenblocks. Die grossen Muster baut er beim
    ersten Wasser und merkt sie sich (je Kartensatz)."""

    def __init__(self) -> None:
        self._rauschen = None
        self._rauschen_rand = None
        self._fein = None
        self._fertig: dict[tuple, pygame.Surface] = {}
        self.zuletzt = None
        self._muster: dict[str, tuple] = {}
        self._funken: dict[str, list] = {}

    # ---- Muster am Weltort -----------------------------------------
    @staticmethod
    def _rauschen_bauen(P: int, lagen, saat: int) -> pygame.Surface:
        """Weiches Rauschen (im Alpha, Mitte 128) mit Periode P: Lagen
        verschieden grob [(Zelle, Anteil)], je bilinear aus einem
        Zufallsgitter."""
        r = random.Random(saat)
        ges = pygame.Surface((P, P), pygame.SRCALPHA)
        ges.fill((255, 255, 255, 0))
        for zelle, anteil in lagen:
            n = P // zelle
            werte = [[r.random() for _ in range(n)] for _ in range(n)]
            klein = pygame.Surface((n + 1, n + 1), pygame.SRCALPHA)
            for y in range(n + 1):
                zeile = werte[y % n]
                for x in range(n + 1):
                    klein.set_at((x, y), (255, 255, 255, int(zeile[x % n] * 255 * anteil)))
            gross = pygame.transform.smoothscale(klein, (n * zelle + 1, n * zelle + 1))
            ges.blit(gross, (0, 0), pygame.Rect(0, 0, P, P), special_flags=pygame.BLEND_RGBA_ADD)
        return ges

    def rauschen(self) -> pygame.Surface:
        """Das grobe Rauschen fuer Ufer, Kanten und Flecken, Periode RAUSCH."""
        if self._rauschen is None:
            self._rauschen = self._rauschen_bauen(RAUSCH, ((128, 0.52), (32, 0.32), (8, 0.16)),
                                                  20261214)
        return self._rauschen

    def fein(self) -> pygame.Surface:
        """Ein feines Rauschen (Periode MUSTER), das den Schaum in Fetzen
        reisst: Stuecke von ein, zwei Dutzend Pixeln statt einer Linie."""
        if self._fein is None:
            self._fein = self._rauschen_bauen(MUSTER, ((16, 0.7), (4, 0.3)), 20261215)
        return self._fein

    def rauschen_rand(self) -> pygame.Surface:
        """Das Rauschen ringsum SAUM px groesser, ueber die Periode
        fortgesetzt: (x, y) hier ist (x - SAUM, y - SAUM) im Rauschen."""
        if self._rauschen_rand is not None:
            return self._rauschen_rand
        P, r = RAUSCH, self.rauschen()
        s = pygame.Surface((P + 2 * SAUM, P + 2 * SAUM), pygame.SRCALPHA)
        for dx in (-P, 0, P):
            for dy in (-P, 0, P):
                s.blit(r, (SAUM + dx, SAUM + dy), special_flags=pygame.BLEND_RGBA_MAX)
        self._rauschen_rand = s
        return s

    def _vorbereitet(self, name: str, wert: int, bauen) -> pygame.Surface:
        """Ein Rauschen, schon so umgerechnet, wie der Block es braucht -
        einmal gebaut, dann je Block nur noch ein Blit aus einem Ausschnitt
        (statt Kopie und Umrechnen je Block)."""
        hit = self._fertig.get((name, wert))
        if hit is None:
            hit = self._fertig[(name, wert)] = bauen()
        return hit

    def ufer_rauschen(self, A: int) -> pygame.Surface:
        """Das Rauschen mit Rand, auf 0..2A: zum Ufer-Feld addiert."""
        def bauen():
            n = self.rauschen_rand().copy()
            n.fill((255, 255, 255, 2 * A), special_flags=pygame.BLEND_RGBA_MULT)
            return n
        return self._vorbereitet("ufer", A, bauen)

    def kanten_rauschen(self, A: int) -> pygame.Surface:
        """Das Rauschen auf 0..2A: zum Feld der tiefen Kante addiert."""
        def bauen():
            n = self.rauschen().copy()
            n.fill((255, 255, 255, 2 * A), special_flags=pygame.BLEND_RGBA_MULT)
            return n
        return self._vorbereitet("kante", A, bauen)

    def flecken(self, deck: int) -> pygame.Surface:
        """Grosse, weiche dunkle Flecken (schwarz, Alpha bis `deck`)."""
        def bauen():
            n = self.rauschen().copy()
            n.fill((0, 0, 0, 255), special_flags=pygame.BLEND_RGB_MULT)
            n.fill((255, 255, 255, deck), special_flags=pygame.BLEND_RGBA_MULT)
            return n
        return self._vorbereitet("flecken", deck, bauen)

    def muster(self, satz: str, f: dict) -> tuple:
        """(Grund, Wellen) fuer einen Kartensatz, je MUSTER x MUSTER px,
        nahtlos: der Grund im Seichten (Sandflecken, Kiesel, Schlick), die
        Wellenkaemme und Mulden im Tiefen."""
        hit = self._muster.get(satz)
        if hit is not None:
            return hit
        P = MUSTER
        r = random.Random("wasser|" + satz)
        grund = pygame.Surface((P, P), pygame.SRCALPHA)
        grund.fill((0, 0, 0, 0))
        sand = f["sand"]

        def fleck(s, x, y, b=0, h=0, farbe=None):
            pygame.draw.ellipse(s, farbe, (int(x), int(y), b, h))

        for _ in range(150):                       # Sand und Schlick am Grund
            b, h = r.randrange(10, 30), r.randrange(6, 16)
            farbe = (sand + (r.randrange(26, 52),) if r.random() < 0.6
                     else (20, 34, 30, r.randrange(24, 44)))
            _wiederholt(grund, r.uniform(0, P), r.uniform(0, P), P,
                        lambda s, x, y, b=b, h=h, c=farbe: fleck(s, x, y, b, h, c))
        for _ in range(1100):                      # Kiesel mit dunkler Unterseite
            b = r.randrange(2, 5)
            h = max(2, b - r.randrange(0, 2))
            ton = r.choice(f["kiesel"]) + (r.randrange(110, 200),)
            x, y = r.uniform(0, P), r.uniform(0, P)
            _wiederholt(grund, x, y, P,
                        lambda s, x, y, b=b, h=h: fleck(s, x, y + 1, b, h, (18, 30, 28, 70)))
            _wiederholt(grund, x, y, P,
                        lambda s, x, y, b=b, h=h, c=ton: fleck(s, x, y, b, h, c))
        wellen = pygame.Surface((P, P), pygame.SRCALPHA)
        wellen.fill((0, 0, 0, 0))
        welle = f["welle"]
        for _ in range(240):                       # Mulden: dunkle, flache Flecken
            b, h = r.randrange(14, 40), r.randrange(4, 9)
            farbe = (6, 18, 30, r.randrange(22, 40))
            _wiederholt(wellen, r.uniform(0, P), r.uniform(0, P), P,
                        lambda s, x, y, b=b, h=h, c=farbe: fleck(s, x, y, b, h, c))
        for _ in range(90):                        # lange, blasse Lichtstreifen (Himmel)
            b, h = r.randrange(30, 90), r.randrange(2, 5)
            farbe = welle + (r.randrange(12, 26),)
            _wiederholt(wellen, r.uniform(0, P), r.uniform(0, P), P,
                        lambda s, x, y, b=b, h=h, c=farbe: fleck(s, x, y, b, h, c))

        def kamm(s, x, y, laenge=6, hell=None, dunkel=None):
            # Ein Wellenkamm: oben Licht, eine Zeile tiefer sein Schatten,
            # in der Mitte einen Pixel hoeher - eine flache Woge, kein Strich.
            x, y = int(x), int(y)
            for i in range(laenge):
                t = i / max(1, laenge - 1)
                dy = -1 if 0.3 < t < 0.7 and laenge > 5 else 0
                s.set_at((x + i, y + 1 + dy), dunkel)
                if 0 < i < laenge - 1 or laenge <= 4:
                    s.set_at((x + i, y + dy), hell)

        for _ in range(520):                       # Wellenkaemme, kurz und gestreut
            laenge = r.randrange(4, 13)
            hell = welle + (r.randrange(60, 130),)
            dunkel = (8, 22, 36, r.randrange(40, 80))
            _wiederholt(wellen, r.uniform(0, P), r.uniform(0, P), P,
                        lambda s, x, y, l=laenge, h=hell, d=dunkel: kamm(s, x, y, l, h, d))
        if K.WASSER_BILD["bett_deck"] < 255:
            # Wie deutlich der Grund durchscheint - gleich hier, nicht je Block.
            grund.fill((255, 255, 255, K.WASSER_BILD["bett_deck"]),
                       special_flags=pygame.BLEND_RGBA_MULT)
        self._muster[satz] = hit = (grund, wellen)
        return hit

    def funken(self, satz: str, f: dict) -> list:
        """Die Bilder der Funken in drei Staerken (klein bis Stern)."""
        hit = self._funken.get(satz)
        if hit is not None:
            return hit
        g = f["glanz"]
        bilder = []
        # Je Stufe die Pixel einer Zeile (Abstand zur Mitte -> Deckkraft):
        # ein Punkt, ein kurzer Strich, ein Strich mit hellem Kern.
        zeilen = ({0: 120},
                  {0: 190, 1: 90},
                  {0: 235, 1: 160, 2: 70})
        for stufe, zeile in enumerate(zeilen):
            s = pygame.Surface((7, 3), pygame.SRCALPHA)
            s.fill((0, 0, 0, 0))
            for d, a in zeile.items():
                for x in {3 - d, 3 + d}:
                    s.set_at((x, 1), g + (a,))
            bilder.append(s)
        self._funken[satz] = bilder
        return bilder

    # ---- ein Block --------------------------------------------------
    def block(self, e, satz_name: str, x0: int, y0: int, x1: int, y1: int):
        """Das Wasser des Blocks (x0..x1, y0..y1 Kacheln, ohne x1/y1):
        (Lagen, Funken). Lagen: [(Flaeche, Sonderfluss)], in dieser Folge
        auf den Block, nachdem das Land darauf ist. Funken: [(x, y, Phase,
        Tempo, tief)] im Block. (None, []) ohne Wasser."""
        wb = K.WASSER_BILD
        f = wb["saetze"].get(satz_name) or wb["saetze"]["gruen"]
        R = RAND
        nw, nh = x1 - x0 + 2 * R, y1 - y0 + 2 * R
        bw, bh = (x1 - x0) * T, (y1 - y0) * T
        arten = []
        for ty in range(y0 - R, y1 + R):
            cy = min(e.hoehe - 1, max(0, ty))
            zeile = []
            for tx in range(x0 - R, x1 + R):
                cx = min(e.breite - 1, max(0, tx))
                zeile.append(_wasserart(e.kacheln[cy * e.breite + cx]))
            arten.append(zeile)
        # Auch Wasser gleich neben dem Block zaehlt: sein Ufer kann hereinragen,
        # und der nasse Saum liegt auf diesem Land - sonst schnitte die
        # Blockkante das Ufer gerade ab.
        if not any(a for zeile in arten[R - 1:R + 1 + y1 - y0] for a in zeile[R - 1:R + 1 + x1 - x0]):
            return None, []
        # Eine Bruecke liegt ueber tiefem Wasser, wenn neben ihr tiefes ist.
        for j in range(nh):
            for i in range(nw):
                if arten[j][i] == 3:
                    tief = any(0 <= j + dj < nh and 0 <= i + di < nw and arten[j + dj][i + di] == 2
                               for dj, di in ((0, 1), (0, -1), (1, 0), (-1, 0)))
                    arten[j][i] = 4 if tief else 5
        nass = pygame.Surface((nw, nh), pygame.SRCALPHA)
        tief = pygame.Surface((nw, nh), pygame.SRCALPHA)
        # Zwei Farbverlaeufe: das Seichte (zum Ufer heller) und das Tiefe (zur
        # Mitte dunkler). Die Kante zum tiefen Wasser entscheidet, welcher zu
        # sehen ist - so passen Farbe, Grund und Kante immer zusammen.
        farbe_s = pygame.Surface((nw, nh), pygame.SRCALPHA)
        farbe_t = pygame.Surface((nw, nh), pygame.SRCALPHA)
        eckig = f["eckig"]

        def nachbarn(j, i):
            return [arten[j + dj][i + di] for dj in (-1, 0, 1) for di in (-1, 0, 1)
                    if (dj or di) and 0 <= j + dj < nh and 0 <= i + di < nw]

        for j in range(nh):
            for i in range(nw):
                a = arten[j][i]
                ist_tief = a in (2, 4)
                nass.set_at((i, j), (255, 255, 255, 255 if a else 0))
                um = nachbarn(j, i)
                if a:
                    t = 255 if ist_tief else 0
                else:
                    # Land neben tiefem Wasser zaehlt fuer die Tiefe als tief:
                    # wo die Karte tiefes Wasser bis ans Ufer oder an die Mauer
                    # legt, reicht es auch im Bild bis dorthin (kein heller
                    # Streifen davor). Liegt auch seichtes daneben, halb.
                    hat_t = any(n in (2, 4) for n in um)
                    hat_s = any(n in (1, 5) for n in um)
                    t = (128 if hat_s else 255) if hat_t else 0
                tief.set_at((i, j), (255, 255, 255, t))
                # Ein gemauerter Kanal hat keinen helleren Saum am Ufer.
                farbe_s.set_at((i, j), (f["seicht"] if a or eckig else f["ufer"]) + (255,))
                if ist_tief or (eckig and not a):
                    # Je mehr tiefes ringsum, desto tiefer: zur Mitte dunkler.
                    # Im Kanal zaehlt die Mauer mit (dort bleibt es dunkel).
                    n_t = sum(1 for n in um if n in (2, 4) or (eckig and not n)) + 1
                    c = (_mischen(f["tief_rand"], f["tief"], (n_t - 3) / 4.0) if n_t < 8
                         else f["tiefst"])
                else:
                    c = f["tief_rand"]
                farbe_t.set_at((i, j), c + (255,))
        weich = wb["weich"]
        M = SAUM                            # die Masken mit Rand, fuer Saeume in Pixeln
        if eckig:
            # Ein Kanal ist gemauert: Kai und Stufe zum tiefen laufen genau
            # auf den Kachelkanten - die Masken kommen aus den Kacheln selbst,
            # nicht aus weichen Feldern (die machten die Ecken rund).
            F = G = None
            bunt = _hochziehen(farbe_s, bw, bh, 0.0)
            bunt_t = _hochziehen(farbe_t, bw, bh, 0.0)
        else:
            F = _hochziehen(nass, bw, bh, weich, M)
            G = _hochziehen(tief, bw, bh, weich)
            bunt = _hochziehen(farbe_s, bw, bh, weich * 1.5)
            bunt_t = _hochziehen(farbe_t, bw, bh, weich * 1.5)
        wx, wy = (x0 * T) % RAUSCH, (y0 * T) % RAUSCH
        ufer = kante = 128
        if not eckig:
            aus_f = _ausgesetzt(arten, R, nw, nh, lambda a: a != 0)
            # Fuer die Kante zaehlt nur das Wasser; Land deckt das Ufer zu.
            aus_g = _ausgesetzt(arten, R, nw, nh, lambda a: (a in (2, 4)) if a else None)
            A = wb["ufer_rauschen"]
            if A > 0:
                # Rauschen mit Mitte A auf das Feld, die Schwelle um A hoeher:
                # das Ufer weicht bis A Stufen nach beiden Seiten aus.
                _rauschen_dazu(F, self.ufer_rauschen(A), (wx, wy, bw + 2 * M, bh + 2 * M),
                               A, aus_f, M)
                ufer = 128 + A
            A = wb["tief_rauschen"]
            if A > 0:
                _rauschen_dazu(G, self.kanten_rauschen(A), ((wx + 512) % RAUSCH, wy, bw, bh),
                               A, aus_g, 0)
                kante = 128 + A
            _naegel(F, aus_f, ufer, M)
            _naegel(G, aus_g, kante, 0)
        weiss = (255, 255, 255)
        if eckig:
            # Kanal: die Kaimauer laeuft genau an der Kachelkante, gerade.
            wasser_r = _kachel_maske(arten, R, bw, bh, M, lambda a: a != 0)
            tief_r = _kachel_maske(arten, R, bw, bh, M, lambda a: a in (2, 4))
            wasser_m = _ausschnitt(wasser_r, M, bw, bh)
            wasser_s = _stufen((bw, bh), [(wasser_m, weiss + (255,))])
        else:
            wasser_r = _ueber(F, ufer)
            wasser_m = _ausschnitt(wasser_r, M, bw, bh)
            # Eine halbe Stufe davor glaettet die Linie (kein Treppenrand).
            wasser_s = _stufen((bw, bh), [(_ausschnitt(_ueber(F, ufer - 10), M, bw, bh),
                                           weiss + (110,)),
                                          (wasser_m, weiss + (255,))])
        if eckig:
            tief_m = _ausschnitt(tief_r, M, bw, bh)
            tief_s = _stufen((bw, bh), [(tief_m, weiss + (255,))])
        else:
            tief_m = _ueber(G, kante)
            # Vom Seichten zum Tiefen in drei Stufen - die Kante ist ein Hang.
            tief_s = _stufen((bw, bh), [(_ueber(G, kante - 14), weiss + (90,)),
                                        (tief_m, weiss + (180,)),
                                        (_ueber(G, kante + 14), weiss + (255,))])
        grund, wellen = self.muster(satz_name if satz_name in wb["saetze"] else "gruen", f)
        mx, my = (x0 * T) % MUSTER, (y0 * T) % MUSTER

        # Die Farbe: das Seichte mit seinem Grund, darueber das Tiefe, so
        # weit die Kante reicht.
        bild = bunt
        bild.fill((0, 0, 0, 255), special_flags=pygame.BLEND_RGBA_MAX)
        bild.blit(grund, (0, 0), (mx, my, bw, bh))
        bunt_t.blit(tief_s, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        bild.blit(bunt_t, (0, 0))
        # Etwas dunkler und heller in grossen Flecken - kein Wasser ist gleich.
        bild.blit(self.flecken(wb["flecken_deck"]), (0, 0),
                  ((wx + 256) % RAUSCH, (wy + 512) % RAUSCH, bw, bh))
        # Die Abbruchkante: wo es tief wird, ein dunkles Band (aussen blasser).
        if wb["kante_deck"] > 0 and eckig:
            # Im Kanal eine gemauerte Stufe: ein gerades Band im Tiefen, so
            # breit in Pixeln, wo es ans Seichte grenzt (nicht an die Mauer).
            dunkel = (6, 20, 32)
            nah = _wachsen(_ohne(wasser_r, tief_r), 4)
            bild.blit(_stufen((bw, bh), [
                (_ausschnitt(tief_r.overlap_mask(nah[3], (0, 0)), M, bw, bh),
                 dunkel + (wb["kante_deck"] // 2,)),
                (_ausschnitt(tief_r.overlap_mask(nah[1], (0, 0)), M, bw, bh),
                 dunkel + (wb["kante_deck"],)),
            ]), (0, 0))
        elif wb["kante_deck"] > 0:
            kb, dunkel = wb["kante_breite"], (6, 20, 32)
            bild.blit(_stufen((bw, bh), [
                (_band(G, kante, kante + kb), dunkel + (wb["kante_deck"] // 2,)),
                (_band(G, kante + kb // 4, kante + kb - kb // 4), dunkel + (wb["kante_deck"],)),
            ]), (0, 0))
        # Wellen und Mulden im Tiefen.
        w = wellen.subsurface((mx, my, bw, bh)).copy()
        w.blit(tief_s, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        if wb["wellen_deck"] < 255:
            w.fill((255, 255, 255, wb["wellen_deck"]), special_flags=pygame.BLEND_RGBA_MULT)
        bild.blit(w, (0, 0))
        lagen = []
        if eckig:
            # Am Kai liegt Schatten auf dem Wasser, nah an der Mauer am
            # dunkelsten - Baender gleicher Breite in Pixeln, gerade wie die
            # Mauer; dazu eine helle Linie, wo das Wasser an den Stein schlaegt.
            innen = _schrumpfen(wasser_r, 9)

            def an_mauer(px):
                return _ausschnitt(_ohne(wasser_r, innen[px - 1]), M, bw, bh)
            schatten = (4, 12, 16)
            bild.blit(_stufen((bw, bh), [(an_mauer(9), schatten + (35,)),
                                         (an_mauer(5), schatten + (70,)),
                                         (an_mauer(2), schatten + (110,)),
                                         (an_mauer(1), f["schaum"] + (110,))]), (0, 0))
        else:
            # Schaum an der Uferlinie, auf der Wasserseite - nicht als Strich,
            # sondern in Fetzen: ein feines Rauschen nimmt Stuecke heraus.
            fetzen = _ueber(self.fein().subsurface((mx, my, bw, bh)), 127)
            # Saeume in Pixeln; mehr als der Rand hergibt, ginge an den
            # Blockkanten schief (dort fehlt das Ufer daneben).
            sb = max(1, min(SAUM - 3, wb["schaum_breite"]))
            wd = max(1, min(SAUM - 3, wb["welle_draussen"]))
            innen = _schrumpfen(wasser_r, max(sb + 2, wd + 2))
            linie = _ausschnitt(_ohne(wasser_r, innen[0]), M, bw, bh)
            schaum = _ausschnitt(_ohne(wasser_r, innen[sb - 1]), M, bw, bh).overlap_mask(fetzen, (0, 0))
            schaum_weit = _ausschnitt(_ohne(wasser_r, innen[sb + 1]), M, bw, bh).overlap_mask(fetzen, (0, 0))
            # Eine zweite, blasse Linie ein Stueck draussen: die Welle, die
            # gleich ans Ufer laeuft - dort, wo der Schaum Luecken hat.
            draussen = _ausschnitt(_ohne(innen[wd - 1], innen[wd + 1]), M, bw, bh)
            draussen.erase(fetzen, (0, 0))
            # Die Wasserlinie selbst ist durchgehend, aber blass: ein
            # nasser Glanz, kein Strich.
            bild.blit(_stufen((bw, bh), [(draussen, f["schaum"] + (wb["draussen_deck"],)),
                                         (linie, f["schaum"] + (wb["schaum_deck"] * 2 // 5,)),
                                         (schaum_weit, f["schaum"] + (wb["schaum_deck"] // 2,)),
                                         (schaum, f["schaum"] + (wb["schaum_deck"],))]), (0, 0))
            # Nasser Grund an Land: dunkler, je naeher am Wasser (weich auslaufend).
            nb = max(1, min(SAUM - 3, wb["nass_breite"]))
            nd, nass_farbe = wb["nass_deck"], (16, 22, 14)
            aussen = _wachsen(wasser_r, nb)
            lagen.append((_stufen((bw, bh), [
                (_ausschnitt(aussen[nb - 1], M, bw, bh), nass_farbe + (int(nd * 0.35),)),
                (_ausschnitt(aussen[max(0, nb * 2 // 3 - 1)], M, bw, bh), nass_farbe + (int(nd * 0.6),)),
                (_ausschnitt(aussen[max(0, nb // 3 - 1)], M, bw, bh), nass_farbe + (int(nd * 0.85),)),
            ]), 0))
        bild.blit(wasser_s, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        lagen.append((bild, 0))

        # Die Masken des letzten Blocks: fuer die Tests (stimmt jede
        # Kachelmitte mit dem Spiel ueberein?).
        self.zuletzt = (wasser_m, tief_m)

        # Funken: zufaellig im Block, aber nur, wo sicher Wasser ist.
        zufall = random.Random(x0 * 7919 + y0 * 104729 + len(satz_name))
        funken = []
        for _ in range(wb["funkeln"]):
            x, y = zufall.randrange(2, bw - 5), zufall.randrange(1, bh - 2)
            if not wasser_m.get_at((x, y)) or not wasser_m.get_at((x + 4, y)):
                continue
            tief_hier = bool(tief_m.get_at((x, y)))
            funken.append((x, y, zufall.uniform(0, math.tau),
                           zufall.uniform(*wb["funkeln_tempo"]), tief_hier))
        return lagen, funken

    def funkeln_zeichnen(self, ziel, satz_name: str, funken, ox: float, oy: float,
                         zeit: float) -> None:
        """Die Funken eines Blocks, dessen Ecke bei (ox, oy) im Bild liegt:
        jeder schwingt fuer sich und ist nur nahe am Hoechsten zu sehen, und
        er wandert dabei ein wenig - die Oberflaeche lebt."""
        wb = K.WASSER_BILD
        f = wb["saetze"].get(satz_name) or wb["saetze"]["gruen"]
        bilder = self.funken(satz_name if satz_name in wb["saetze"] else "gruen", f)
        ab = wb["funkeln_ab"]
        stufe_je = 3.0 / (1.0 - ab)
        zb, zh = ziel.get_size()
        auftraege = []
        for (x, y, phase, tempo, tief) in funken:
            s = math.sin(zeit * tempo + phase)
            if s <= ab:
                continue
            stufe = min(2, int((s - ab) * stufe_je))
            if not tief:
                stufe = min(stufe, 1)               # im Seichten nur kleine
            px = ox + x + math.sin(zeit * 0.6 + phase) * 2.0 - 3
            py = oy + y - 1
            if -8 < px < zb and -4 < py < zh:
                auftraege.append((bilder[stufe], (px, py)))
        if auftraege:
            fb = getattr(ziel, "fblits", None)
            if fb is not None:
                fb(auftraege)
            else:
                for b, o in auftraege:
                    ziel.blit(b, o)
