"""
DUSTFRONT - Die Fernsicht des Testmodus (seit 0.34.265)
=======================================================

Gewuenscht: im Testmodus "noch deutlich weiter rauszoomen koennen, sodass man
theoretisch auch die ganze Karte sehen kann", ohne dass die Bildrate einbricht
- und nur dort. Eine echte Runde kennt dieses Modul nicht: nur
`testmodus.Testmodus` erbt `FernsichtTeil`, und K.ZOOM bleibt, wie es ist.

**Warum ein eigener Weg.** Mit Zoom zeichnet das Gefecht die Welt in voller
Groesse und verkleinert sie dann (Gefecht._zoom_zeichnen). FLUSSTAL ganz im
Bild waeren das 15400 x 8640 Pixel, jedes Bild neu. Hier ist die Leinwand
darum verkleinert (`teiler`: ein Leinwandpixel sind 2, 4 oder 8 Weltpixel)
und nie groesser als beim weitesten Zoom des Spiels:

1. **Der Boden** (Kacheln, Mauern, Flecken) steht fertig verkleinert bereit,
   in Bloecken von `block` Weltpixeln, gemalt vom selben Renderer. Je Bild
   entstehen nur wenige Bloecke; bis dahin steht dort der Grundriss der
   Minikarte. Aendert sich etwas (eine Mauer faellt, ein Krater), wird der
   Block neu gemalt.
2. **Was sich bewegt**, malen dieselben Funktionen wie sonst, in voller
   Groesse, aber nur in den Zellen, in denen etwas ist - danach wird die Zelle
   verkleinert. Neues, das ein Wesen, ein Effekt oder ein Fahrzeug ist, ist
   also von selbst dabei. Dafuer gibt es eine feste Zeit je Bild
   (`zeit_zellen`); was darin nicht fertig wird, zeigt sein Bild von eben und
   ist als naechstes dran.
3. **Von weit weg** ist eine Figur kleiner als ein Pixel. Ab `figuren_ab`
   stehen darum Punkte in der Farbe der Seite, ab `wagen_ab` die
   Fahrzeugzeichen der Minikarte.

Gezeichnet wird senkrecht von oben: die Perspektive des Spiels (Mauern kippen
nach aussen) hat ein Auge 430 Pixel ueber der Bildmitte - am Rand einer ganzen
Karte laegen die Mauern flach.

Ob nichts abgeschnitten wird, prueft `tests/test_spiel.py` (Abschnitt
0.34.265) fuer jeden Eintrag des Spawners: `alles` malt jede Zelle im Bild,
und das muss dasselbe Bild ergeben.
"""

from __future__ import annotations

import contextlib
import math
import time

import pygame

from . import atompilz
from . import config as K
from . import kartenbild
from . import schlaege
from .core import SPARSAM
from .effekte import GROSSE_ARTEN
from .entities import Gegner, Rakete, Spieler
from .font import SCHRIFT
from .minikarte import FARBE_GEGNER, Minikarte
from .render import Kamera, Renderer
from .world import DEKAL_PIXEL

F = K.TESTMODUS["fern"]
# So hoch steht das Auge: senkrecht ueber allem, keine Mauer kippt.
AUGE = 1e9

# Die Listen der Welt, aus denen der Renderer den Inhalt einer Ebene zeichnet.
# Eine Zelle bekommt daraus nur, was in sie hineinragt.
LISTEN = ("wesen", "partikel", "effekte", "rauch", "feuer", "gas", "naegel", "flammen", "lichtblitze",
          "feuerbaelle", "flugleichen", "muendungen", "entladungen", "aufschriften")


class _Ausschnitt:
    """Die Welt, aber in ihren Listen nur das, was eine Zelle zeigt. Alles
    andere (Zeit, Kacheln, Abfragen) kommt aus der echten Welt."""

    def __init__(self, welt) -> None:
        self.__dict__["_welt"] = welt

    def __getattr__(self, name):
        return getattr(self.__dict__["_welt"], name)

    def fuellen(self, listen: dict) -> None:
        d = self.__dict__
        for name in LISTEN:
            d[name] = listen.get(name) or []
        d["schneespuren"] = []


class _Fenster(Kamera):
    """Die Kamera einer Zelle: ihre Ecke liegt fest. Wohin die Maus zeigt und
    wie weit der Zoom ist, sagt weiter die echte Kamera."""

    def __init__(self, echt) -> None:
        super().__init__(echt.pos)
        self._echt = echt
        self.zoom = echt.zoom
        self.fest = pygame.Vector2()

    @property
    def ecke(self) -> pygame.Vector2:
        return pygame.Vector2(self.fest)

    def zu_welt(self, bildpunkt) -> pygame.Vector2:
        return self._echt.zu_welt(bildpunkt)

    def zu_bild(self, weltpunkt) -> pygame.Vector2:
        return pygame.Vector2(weltpunkt[0] - self.fest.x, weltpunkt[1] - self.fest.y)


class FernRenderer(Renderer):
    """Derselbe Renderer, senkrecht von oben. Ein eigener, damit seine
    gemerkten Bloecke die des normalen Bildes nicht verdraengen."""

    def _vorrat_bauen(self, *_a, **_k) -> None:
        """Nichts: hier wird Block fuer Block gemalt, nicht im Laufen."""

    def _bildpunkt(self, weltpos, kamera, k: float) -> pygame.Vector2:
        """Was faellt, steht genau ueber seiner Stelle - sonst laege es in jeder
        Zelle woanders."""
        return pygame.Vector2(weltpos) - kamera.ecke

    def inhalt(self, ziel, welt, kamera, alpha: float, ansicht, boden=None) -> None:
        """Alles ausser dem Boden, der schon auf `ziel` steht."""
        ecke = kamera.ecke
        for idx, dunkel in ansicht.ebenen:
            self._augen[idx] = (ecke.x, ecke.y, AUGE)
            self._stehend_offen = None
            self._ebene_inhalt(ziel, welt, idx, ecke, alpha, dunkel, idx == ansicht.blick,
                               boden, None, None, None)
        self.fliegende_zeichnen(ziel, welt, kamera, alpha, welt.hoehe(ansicht.blick))


class _Ansicht:
    """Der Boden, von einer Ebene aus gesehen: verkleinerte Bilder der ganzen
    Karte und, was dafuer noch zu malen ist."""

    def __init__(self, welt, blick: int, obere: bool, wasser_neu: bool) -> None:
        self.welt, self.blick, self.obere, self.wasser_neu = welt, blick, obere, wasser_neu
        self.breite = max(e.pixel_breite for e in welt.ebenen)
        self.hoehe = max(e.pixel_hoehe for e in welt.ebenen)
        b = F["block"]
        self.spalten, self.zeilen = -(-self.breite // b), -(-self.hoehe // b)
        self.karte: dict = {}          # Teiler 4 und 8: die ganze Karte
        self.fein: dict = {}           # Teiler 2: Bloecke, nur was zuletzt im Bild war
        self.stand: dict = {}          # Block -> Abdruck seiner Kacheln und Flecken
        self.alt: list = []            # Bloecke, die sich geaendert haben
        self.pruef_nr = 0
        # Bis wohin Flecken und zerstoerte Kacheln schon gesehen sind (_geaendert).
        self.gesehen = ([e._dekal_nr for e in welt.ebenen], len(welt.kachel_log))
        self.ton = [0, [0, 0, 0]]      # verglichene Bloecke, Summe der Farbabstaende (_angleichen)
        # (Ebene, Helligkeit) in der Folge, in der sie gezeichnet werden.
        p = K.PERSPEKTIVE
        self.ebenen = []
        self.dunst = []
        for idx in range(len(welt.ebenen)):
            dz = welt.hoehe(blick) - welt.hoehe(idx)
            if idx <= blick:
                k = p["brennweite"] / (p["brennweite"] + dz)
                self.ebenen.append((idx, max(48, int(p["dunkel"] * k)) if dz > 0 else None))
                self.dunst.append(int(255 * p["dunst_staerke"] * (1.0 - k)) if dz > 0 else 0)
            elif idx == blick + 1 and dz < -p["ausblenden"]:
                break
            else:
                self.ebenen.append((idx, None))
                self.dunst.append(0)
        self.durchsicht = (max(0.0, 1.0 + (welt.hoehe(blick) - welt.hoehe(blick + 1)) / p["ausblenden"])
                           if blick + 1 < len(welt.ebenen) else 0.0)
        self.oberste: list = []

    def fertig(self) -> bool:
        return len(self.stand) >= self.spalten * self.zeilen

    def ebenen_im_block(self, bx: int, by: int) -> set:
        """Die Ebenen, von denen man in diesem Block etwas sieht."""
        e, n = self.welt.ebenen[0], F["block"] // K.TILE
        raus = set()
        for ty in range(by * n, min(e.hoehe, (by + 1) * n)):
            raus.update(self.oberste[ty * e.breite + bx * n:min((ty + 1) * e.breite, ty * e.breite + (bx + 1) * n)])
        if self.obere and self.blick + 1 in raus:
            raus.add(self.blick)            # sie scheint durch
        return raus

    def zeigt(self, ebene: int, x: float, y: float) -> bool:
        """Ist die Ebene an diesem Weltpunkt die, die man von oben sieht?"""
        e = self.welt.ebenen[0]
        tx = max(0, min(e.breite - 1, int(x // K.TILE)))
        ty = max(0, min(e.hoehe - 1, int(y // K.TILE)))
        o = self.oberste[ty * e.breite + tx]
        return o == ebene or (self.obere and ebene == self.blick and o == ebene + 1)


class Fernsicht:
    """Zeichnet die Welt eines Testmodus stark verkleinert."""

    def __init__(self, g) -> None:
        self.g = g
        self.r = FernRenderer(g.app.bilder)
        self.r.vignette_an = False
        self.ansichten: list = []         # die letzten, die neueste zuletzt
        self.zellen: dict = {}            # (x, y, b, h) -> [Bild, zuletzt gemalt (Bildnummer), wann, wie lange]
        self._zellen_art = None
        self.bild_nr = 0
        self._masse: dict = {}
        self._alt_wann = 0.0
        self.ganze_zeit = False           # Pruefung: keine Uhr, alles sofort fertig
        self.alles = False                # Pruefung: jede Zelle im Bild malen
        self.gemalt = (0, 0, 0)           # Zellen mit Inhalt, davon neu gemalt, neue Bloecke

    @staticmethod
    def teiler(zoom: float) -> int:
        """Wie viele Weltpixel ein Leinwandpixel ist."""
        for bis, t in F["teiler"]:
            if zoom <= bis:
                return t
        return F["teiler"][-1][1]

    # ---- Der Boden --------------------------------------------------------
    def ansicht(self, vorbild) -> _Ansicht:
        g = self.g
        welt, blick = g.welt, max(0, min(len(g.welt.ebenen) - 1, int(g.blick)))
        obere, wasser = bool(g.obere_zeigen), bool(getattr(g, "wasser_neu", True))
        for a in self.ansichten:
            if a.welt is welt and (a.blick, a.obere, a.wasser_neu) == (blick, obere, wasser):
                if a is not self.ansichten[-1]:
                    self.ansichten.remove(a)
                    self.ansichten.append(a)
                    self.zellen.clear()
                return a
        a = _Ansicht(welt, blick, obere, wasser)
        self._oberste_rechnen(a)
        self._grundriss(a, vorbild)
        self.ansichten = [x for x in self.ansichten if x.welt is welt][-(F["ansichten"] - 1):] + [a]
        self.zellen.clear()
        return a

    def _oberste_rechnen(self, a) -> None:
        """Je Kachel die Ebene, die man dort von oben sieht."""
        welt, r = a.welt, self.r
        n = welt.ebenen[0].breite * welt.ebenen[0].hoehe
        oberste, leer = [a.ebenen[0][0]] * n, K.LEER
        for idx, _d in a.ebenen[1:]:
            e = welt.ebenen[idx]
            if len(e.kacheln) != n:
                continue
            maske = self._maske(a, idx, r)
            if maske is None:
                oberste = [o if k == leer else idx for o, k in zip(oberste, e.kacheln)]
            else:
                oberste = [o if k == leer or m else idx for o, k, m in zip(oberste, e.kacheln, maske)]
        a.oberste = oberste

    @staticmethod
    def _maske(a, idx: int, r):
        """Was von einer Ebene ueber der angeschauten wegbleibt (1 = weg),
        wie im Spiel: Renderer.obermaske und turm_auslassen. None: nichts."""
        if idx <= a.blick or (idx == a.blick + 1 and a.obere):
            return None
        if idx == a.blick + 1:
            return r.obermaske(a.welt, idx)
        return r.turm_auslassen(a.welt, idx, a.blick)

    def _grundriss(self, a, vorbild) -> None:
        """Bis die Bloecke gemalt sind, steht dort der Grundriss der Minikarte
        - so ist die ganze Karte vom ersten Bild an da."""
        t = max(t_ for _b, t_ in F["teiler"])
        e = a.welt.ebenen[a.blick]
        s = pygame.Surface((a.spalten * F["block"] // t, a.zeilen * F["block"] // t), 0, vorbild)
        s.fill(K.C_VOID)
        s.blit(kartenbild.in_groesse(e, (e.pixel_breite // t, e.pixel_hoehe // t)), (0, 0))
        for _b, t_ in F["teiler"]:
            if t_ == t:
                a.karte[t_] = s
            elif t_ >= F["ganz_ab"]:
                a.karte[t_] = pygame.transform.smoothscale(s, (s.get_width() * t // t_, s.get_height() * t // t_))

    def _abdruck(self, a, bx: int, by: int) -> int:
        """Woran man merkt, dass sich ein Block geaendert hat: Kacheln (mit
        einer Kachel Rand, dort franst der Boden aus), Flecken, Glut."""
        n = F["block"] // K.TILE
        teile = []
        for idx, _d in a.ebenen:
            e = a.welt.ebenen[idx]
            x0, x1 = max(0, bx * n - 1), min(e.breite, (bx + 1) * n + 1)
            for ty in range(max(0, by * n - 1), min(e.hoehe, (by + 1) * n + 1)):
                teile.append(tuple(e.kacheln[ty * e.breite + x0:ty * e.breite + x1]))
            if e.dekal_stand:
                d = DEKAL_PIXEL
                for ky in range(by * F["block"] // d, ((by + 1) * F["block"] - 1) // d + 1):
                    for kx in range(bx * F["block"] // d, ((bx + 1) * F["block"] - 1) // d + 1):
                        teile.append(e.dekal_stand.get((kx, ky), 0))
            glut = getattr(e, "glut", None)
            if glut:
                teile.append(tuple(sorted((k, v) for k, v in glut.items()
                                          if k[0] // n == bx and k[1] // n == by)))
        return hash(tuple(teile))

    def _block_malen(self, a, bx: int, by: int, vorbild) -> pygame.Surface:
        """Ein Block in voller Groesse: alle Ebenen, senkrecht von oben."""
        b, r = F["block"], self.r
        welt = _Ausschnitt(a.welt)
        welt.fuellen({})
        voll = r._vorrat.holen("fern_block", (b, b), 0, vorbild)
        voll.fill(K.C_VOID)
        ecke = pygame.Vector2(bx * b, by * b)
        r.groesse = (b, b)
        if len(r._boden_stuecke) > F["boden_merken"]:
            r._boden_stuecke.clear()
        zu_sehen = a.ebenen_im_block(bx, by)
        for (idx, dunkel), dunst in zip(a.ebenen, a.dunst):
            if idx not in zu_sehen:
                continue                    # ganz unter einer anderen
            if idx <= a.blick:
                r.ebene_zeichnen(voll, welt, idx, ecke, dunkel, AUGE)
                if dunst > 0:
                    r._dunst.fill((*K.PERSPEKTIVE["dunst"], min(255, dunst)))
                    voll.blit(r._dunst, (0, 0))
                continue
            schicht = r._vorrat.holen("fern_schicht", (b, b), pygame.SRCALPHA)
            schicht.fill((0, 0, 0, 0))
            r._ziel_frisch = schicht
            try:
                r.ebene_zeichnen(schicht, welt, idx, ecke, None, AUGE)
            finally:
                r._ziel_frisch = None
            maske = self._maske(a, idx, r)
            if maske is not None:
                r._ausstanzen(schicht, a.welt, idx, ecke, maske=maske)
            elif a.durchsicht < 0.999:
                r._ausstanzen(schicht, a.welt, idx, ecke, (255, 255, 255, int(255 * a.durchsicht)),
                              pygame.BLEND_RGBA_MULT)
            voll.blit(schicht, (0, 0))
        if len(a.ebenen) > 1:
            self._kanten(voll, a, bx, by)
        return voll

    def _kanten(self, ziel, a, bx: int, by: int) -> None:
        """Die Felswand am Rand eines Plateaus. Senkrecht von oben sieht man sie
        nicht, und ein Plateau war vom Tal aus nicht zu erkennen: gleicher Sand
        auf beiden Seiten. Darum ein Streifen Fels an seinem Fuss, die Seiten
        so hell wie bei den Mauern (Renderer._stehende_zeichnen)."""
        e, T = a.welt.ebenen[0], K.TILE
        n, o = F["block"] // T, a.oberste
        fels, dick = self.r._klippenfarbe(a.welt), F["klippe"]
        hell = dict(a.ebenen)
        for ty in range(by * n, min(e.hoehe, (by + 1) * n)):
            for tx in range(bx * n, min(e.breite, (bx + 1) * n)):
                hier = o[ty * e.breite + tx]
                x, y = (tx - bx * n) * T, (ty - by * n) * T
                for dx, dy, licht, feld in ((0, -1, 0.82, (x, y, T, dick)), (-1, 0, 0.66, (x, y, dick, T)),
                                            (1, 0, 0.74, (x + T - dick, y, dick, T)),
                                            (0, 1, 0.56, (x, y + T - dick, T, dick))):
                    nx, ny = tx + dx, ty + dy
                    if not (0 <= nx < e.breite and 0 <= ny < e.hoehe):
                        continue
                    dort = o[ny * e.breite + nx]
                    if dort <= hier or a.obere and dort == a.blick + 1:
                        continue
                    f = licht * (hell[dort] or 255) / 255.0
                    ziel.fill([int(c * f) for c in fels], feld)

    def _block_ablegen(self, a, bx: int, by: int, t: int, vorbild) -> None:
        b = F["block"]
        neu = (bx, by) not in a.stand
        a.stand[(bx, by)] = self._abdruck(a, bx, by)
        voll = self._block_malen(a, bx, by, vorbild)
        for t_, karte in a.karte.items():
            n = b // t_
            klein = pygame.transform.smoothscale(voll, (n, n))
            if neu and t_ == max(a.karte):
                self._angleichen(a, karte, klein, (bx * n, by * n, n, n))
            karte.blit(klein, (bx * n, by * n))
        if t < F["ganz_ab"] or (bx, by) in a.fein:
            fein = min(t_ for _b, t_ in F["teiler"])
            a.fein[(bx, by)] = pygame.transform.smoothscale(voll, (b // fein, b // fein))

    def _angleichen(self, a, karte, klein, ort) -> None:
        """Der Grundriss der Minikarte hat eigene Farben. Damit die fertigen
        Bloecke nicht wie ein Flickenteppich darin stehen, bekommt der Rest
        nach ein paar Bloecken deren Ton: um so viel heller oder dunkler, wie
        sie sich im Mittel vom Grundriss unterscheiden."""
        alt, neu = pygame.transform.average_color(karte, ort), pygame.transform.average_color(klein)
        a.ton[0] += 1
        a.ton[1] = [s + n - o for s, n, o in zip(a.ton[1], neu, alt)]
        if len(a.stand) not in F["angleichen"]:
            return
        um = [int(round(s / a.ton[0])) for s in a.ton[1]]
        a.ton = [0, [0, 0, 0]]
        heller, dunkler = [max(0, u) for u in um], [max(0, -u) for u in um]
        b = F["block"]
        breite, hoehe = -(-a.breite // b), -(-a.hoehe // b)
        for t_, k in a.karte.items():
            n = b // t_
            rand = pygame.Rect(0, 0, a.breite // t_, a.hoehe // t_)     # daneben ist nichts
            for by in range(hoehe):
                for bx in range(breite):
                    if (bx, by) not in a.stand:
                        feld = rand.clip((bx * n, by * n, n, n))
                        k.fill(heller, feld, pygame.BLEND_RGB_ADD)
                        k.fill(dunkler, feld, pygame.BLEND_RGB_SUB)

    @staticmethod
    def _geaendert(a) -> set:
        """Bloecke mit neuen Flecken oder zerstoerten Kacheln, seit dem letzten
        Bild: ein Krater soll nicht Stueck fuer Stueck erscheinen."""
        nummern, log = a.gesehen
        b, raus = F["block"], set()
        for i, e in enumerate(a.welt.ebenen):
            if e._dekal_nr == nummern[i]:
                continue
            n = DEKAL_PIXEL // b
            for (kx, ky), nr in e.dekal_stand.items():
                if nr > nummern[i]:
                    raus.update((kx * n + x, ky * n + y) for y in range(n) for x in range(n))
            nummern[i] = e._dekal_nr
        if len(a.welt.kachel_log) != log:
            n = b // K.TILE
            for eintrag in a.welt.kachel_log[log:]:
                tx, ty = int(eintrag[1]), int(eintrag[2])
                raus.update((x // n, y // n) for y in (ty - 1, ty + 1) for x in (tx - 1, tx + 1))
            a.gesehen = (nummern, len(a.welt.kachel_log))
        return raus

    def _bauen(self, a, sicht, t: int, vorbild) -> int:
        """Was im Bild noch fehlt, von der Mitte aus; dann, was sich geaendert
        hat; dann der Rest der Karte auf Vorrat. Gibt zurueck, wie viele
        Bloecke in diesem Bild entstanden."""
        b = F["block"]
        x0, x1 = max(0, sicht.left // b), min(a.spalten - 1, (sicht.right - 1) // b)
        y0, y1 = max(0, sicht.top // b), min(a.zeilen - 1, (sicht.bottom - 1) // b)
        da = a.fein if t < F["ganz_ab"] else a.stand
        im_bild = [(x, y) for y in range(y0, y1 + 1) for x in range(x0, x1 + 1)]
        fehlt = [k for k in im_bild if k not in da]
        mx, my = sicht.centerx / b - 0.5, sicht.centery / b - 0.5

        def weg(k):
            return (k[0] - mx) ** 2 + (k[1] - my) ** 2

        jetzt = time.perf_counter()
        zahl = 0
        if self.ganze_zeit:
            for k in im_bild:
                if k not in da or a.stand.get(k) != self._abdruck(a, *k):
                    self._block_ablegen(a, k[0], k[1], t, vorbild)
                    self.zellen.clear()
                    zahl += 1
            return zahl
        a.alt += [k for k in self._geaendert(a) if k in a.stand and k not in a.alt]
        # Und reihum nachsehen, was sich sonst geaendert hat (Karte geheilt, Glut).
        for _ in range(min(F["pruefen"], len(im_bild))):
            a.pruef_nr = (a.pruef_nr + 1) % len(im_bild)
            k = im_bild[a.pruef_nr]
            if k in a.stand and k not in a.alt and a.stand[k] != self._abdruck(a, *k):
                a.alt.append(k)
        if fehlt:
            fehlt.sort(key=weg)
            for k in fehlt:
                self._block_ablegen(a, k[0], k[1], t, vorbild)
                zahl += 1
                if time.perf_counter() - jetzt > F["zeit_bloecke"]:
                    break
        elif a.alt and (len(a.alt) > F["alt_viele"] or jetzt - self._alt_wann > F["alt_takt"]):
            # Kampf malt staendig neue Flecken: hoechstens alle `alt_takt`
            # Sekunden ein Block, sonst frisst das die Bildrate. Viele auf
            # einmal sind ein Krater, der soll am Stueck dastehen.
            self._alt_wann = jetzt
            viele = len(a.alt) > F["alt_viele"]
            while a.alt:
                k = a.alt.pop(0)
                self._block_ablegen(a, k[0], k[1], t, vorbild)
                zahl += 1
                if not viele or time.perf_counter() - jetzt > F["zeit_bloecke"]:
                    break
        elif not a.fertig():
            rest = [(x, y) for y in range(a.zeilen) for x in range(a.spalten) if (x, y) not in a.stand]
            rest.sort(key=weg)
            for k in rest:
                self._block_ablegen(a, k[0], k[1], F["ganz_ab"], vorbild)
                zahl += 1
                if time.perf_counter() - jetzt > F["zeit_vorrat"]:
                    break
        if len(a.fein) > F["fein_merken"]:
            for k in sorted(a.fein, key=weg, reverse=True)[:len(a.fein) - F["fein_merken"]]:
                if k not in im_bild:
                    del a.fein[k]
        return zahl

    def _grund(self, ziel, a, ex: int, ey: int, t: int) -> None:
        """Den Boden auf `ziel` legen, dessen Ecke bei (ex, ey) liegt
        (Leinwandpixel)."""
        if t in a.karte:
            ziel.blit(a.karte[t], (-ex, -ey))
            return
        n = F["block"] // t
        grob = min(a.karte)
        m = F["block"] // grob
        breite, hoehe = ziel.get_size()
        for by in range(max(0, ey // n), min(a.zeilen - 1, (ey + hoehe - 1) // n) + 1):
            for bx in range(max(0, ex // n), min(a.spalten - 1, (ex + breite - 1) // n) + 1):
                s = a.fein.get((bx, by))
                if s is None:
                    s = pygame.transform.scale(a.karte[grob].subsurface((bx * m, by * m, m, m)), (n, n))
                ziel.blit(s, (bx * n - ex, by * n - ey))

    # ---- Was sich bewegt ----------------------------------------------------
    def _bildmass(self, name) -> float:
        """Der halbe Durchmesser eines Bildes, gedreht passt es immer hinein."""
        r = self._masse.get(name)
        if r is None:
            s = self.r.bilder.bild(name)
            r = self._masse[name] = math.hypot(s.get_width(), s.get_height()) / 2.0 + 6.0
        return r

    def _nur_zeichen(self, w, zoom: float) -> bool:
        """Zu klein fuer ihr Bild: Figuren bekommen einen Punkt, Fahrzeuge ihr
        Zeichen (`zeichen`). Ein Wrack bleibt ein Wrack."""
        if getattr(w, "ist_fahrzeug", False):
            return zoom >= F["wagen_ab"] and not w.kaputt
        return zoom >= F["figuren_ab"] and isinstance(w, (Spieler, Gegner))

    def _sammeln(self, a, sicht, zoom: float, t: int, misch: float) -> dict:
        """(x, y, Breite, Hoehe) in Zellen -> {"listen", "boden", "luft",
        "ruhig"}: jede Zelle, in die etwas hineinragt. Was gross ist und sich
        dreht (`am_stueck`), bekommt eine gemeinsame: aus Zellen verschiedenen
        Alters zusammengesetzt, waere sein Bild zerrissen."""
        g, welt = self.g, a.welt
        z = F["zelle"]
        cx0, cy0 = sicht.left // z, sicht.top // z
        cx1, cy1 = (sicht.right - 1) // z, (sicht.bottom - 1) // z
        zellen: dict = {}
        stuecke: list = []

        def dazu(x0, y0, x1, y1, liste=None, ding=None, marke=None, ruhig=False, am_stueck=False) -> None:
            if am_stueck:
                links, oben = max(cx0, int(x0 // z)), max(cy0, int(y0 // z))
                breit, hoch = min(cx1, int(x1 // z)) + 1 - links, min(cy1, int(y1 // z)) + 1 - oben
                if breit > 0 and hoch > 0:
                    stuecke.append(pygame.Rect(links, oben, breit, hoch))
            for cy in range(max(cy0, int(y0 // z)), min(cy1, int(y1 // z)) + 1):
                for cx in range(max(cx0, int(x0 // z)), min(cx1, int(x1 // z)) + 1):
                    e = zellen.get((cx, cy))
                    if e is None:
                        e = zellen[(cx, cy)] = {"listen": {}, "ruhig": True}
                    if not ruhig:
                        e["ruhig"] = False
                    if marke is not None:
                        e[marke] = True
                    if liste is not None:
                        q = e["listen"].setdefault(liste, [])
                        if not q or q[-1] is not ding:
                            q.append(ding)

        def strecke(p, q, rand, liste=None, ding=None, marke=None) -> None:
            n = max(1, int(math.hypot(q[0] - p[0], q[1] - p[1]) / (z / 4.0)) + 1)
            for i in range(n + 1):
                x, y = p[0] + (q[0] - p[0]) * i / n, p[1] + (q[1] - p[1]) * i / n
                dazu(x - rand, y - rand, x + rand, y + rand, liste, ding, marke)

        if self.alles:
            alle = {name: list(getattr(welt, name)) for name in LISTEN}
            alle["wesen"] = [w for w in alle["wesen"] if a.zeigt(w.ebene, *w.pos)
                             and not self._nur_zeichen(w, zoom) and (w.hoehe_bild <= 0 or isinstance(w, Rakete))]
            alle["partikel"] = []
            return {(cx, cy, 1, 1): {"listen": alle, "boden": True, "luft": True, "hilfen": True, "ruhig": False}
                    for cy in range(cy0, cy1 + 1) for cx in range(cx0, cx1 + 1)}

        zeigt = a.zeigt
        for w in welt.wesen:
            if not w.lebt or w.hoehe_bild > 0 and not isinstance(w, Rakete):
                continue                    # Geschosse: _striche
            p = w.zeichenpos(misch)
            fahrzeug = getattr(w, "ist_fahrzeug", False)
            if w.flug <= 0 and not zeigt(w.ebene, p.x, p.y):
                continue
            if self._nur_zeichen(w, zoom):
                continue
            if fahrzeug:
                r = float(F["wagen_rand"])
            else:
                r = max(float(getattr(w, "radius", 8.0)) + 16.0,
                        self._bildmass(w.bild) if w.bild is not None else 0.0, F["wesen_rand"])
                if getattr(w, "f_vorlauf", 0.0) > 0.0:
                    # Der Boden unter einem Boss laeuft rot voll, so weit er reicht.
                    f = getattr(w, "faehigkeit", None) or {}
                    r = max(r, float(f.get("radius", 0.0) or 0.0) + 8.0, w.radius * 2.2 + 8.0)
            hoch = max(0.0, float(w.flug)) + max(0.0, float(getattr(w, "luft_hub", 0.0)))
            ruhig = (not fahrzeug and not isinstance(w, (Spieler, Gegner)) and hoch <= 0.0
                     and w.tempo.length_squared() < 1.0 and w.blitz <= 0.0)
            dazu(p.x - r, p.y - r - hoch, p.x + r, p.y + r, "wesen", w, ruhig=ruhig)
            if getattr(w, "hoch_oben", False) and not fahrzeug:
                dazu(p.x - 60, p.y - 90, p.x + 60, p.y + 60, marke="luft")
            waffe = K.WAFFEN.get(getattr(w, "waffe_name", "") or "")
            if waffe is not None and (waffe.get("laser") or getattr(w, "ladung", 0.0) > 0.0):
                # Eine Linie, so lang wie die Waffe reicht: jede Zelle auf dem Weg.
                weit = K.LASER["weite"] if waffe.get("laser") else float(waffe.get("reichweite", 0.0)) + 14.0
                strecke(p, p + pygame.Vector2(weit, 0).rotate(w.winkel), 8.0, "wesen", w)

        def liegt(ebene, x, y) -> bool:
            return zeigt(int(ebene), x, y)

        for f in welt.effekte:
            x, y, hoch = (f.ort() if hasattr(f, "ort") else (f.x, f.y, f.z))
            if not liegt(f.ebene, x, y):
                continue
            r = 240.0 if f.art in GROSSE_ARTEN else max(float(f.r0), float(f.r1)) + 24.0
            if f.art not in ("rauch", "feuer", "blitz"):
                r = max(r, 60.0)
            dazu(x - r, y - r - hoch, x + r, y + r, "effekte", f)
        for name, rand in (("rauch", 1.35), ("feuer", K.FEUER["napalm_bild"]["schein_weite"]), ("gas", 1.1)):
            for w in getattr(welt, name):
                if w.lebt and liegt(w.ebene, *w.pos):
                    r = float(w.radius) * rand + 24.0
                    dazu(w.pos.x - r, w.pos.y - r, w.pos.x + r, w.pos.y + r, name, w)
        for n in welt.naegel:
            if n.lebt and liegt(n.ebene, *n.pos):
                for x, y, _w in n.stellen():
                    dazu(x - 8, y - 8, x + 8, y + 8, "naegel", n, ruhig=True)
        if welt.flammen:
            zeit = welt.flammen_zeit + (misch - 1.0) * K.FIXED_DT
            for f in welt.flammen:
                x, y, r, glut = welt.flamme_jetzt(f, zeit)
                if glut > 0.0 and liegt(f[9], x, y):
                    dazu(x - r - 8, y - r - 8, x + r + 8, y + r + 8, "flammen", f)
        for f in welt.lichtblitze:
            r = float(f[2]) + 8.0
            if liegt(f[1], *f[0]):
                dazu(f[0].x - r, f[0].y - r, f[0].x + r, f[0].y + r, "lichtblitze", f)
        for f in welt.feuerbaelle:
            if liegt(f.ebene, *f.pos):
                r = F["feuerball_rand"]
                dazu(f.pos.x - r, f.pos.y - r * 1.5, f.pos.x + r, f.pos.y + r, "feuerbaelle", f)
        for f in welt.flugleichen:
            if liegt(f.ebene, *f.pos):
                dazu(f.pos.x - 60, f.pos.y - 60, f.pos.x + 60, f.pos.y + 60, "flugleichen", f)
        if zoom < F["figuren_ab"]:
            for m in welt.muendungen:
                if liegt(m[2], *m[0]):
                    r = 40.0 + 40.0 * (m[4] if len(m) > 4 else 1.0)
                    dazu(m[0].x - r, m[0].y - r, m[0].x + r, m[0].y + r, "muendungen", m)
            for s in welt.aufschriften:
                if liegt(s[1], *s[0]):
                    dazu(s[0].x - 60, s[0].y - 50, s[0].x + 60, s[0].y + 8, "aufschriften", s)
        for e in welt.entladungen:
            for p, q in zip(e[0], e[0][1:]):
                if liegt(e[1], *p):
                    strecke(p, q, 12.0, "entladungen", e)
        self._sammeln_boden(dazu, liegt)
        self._sammeln_luft(dazu, strecke, misch)
        if not g.beobachter and g.ich is not None and g.ich.lebt:
            self._sammeln_hilfen(strecke, dazu)
        return self._zusammenlegen(welt, zellen, stuecke)

    @staticmethod
    def _zusammenlegen(welt, zellen: dict, stuecke: list) -> dict:
        raus = {}
        while stuecke:
            r = stuecke.pop()
            nr = r.collidelist(stuecke)
            if nr >= 0:
                stuecke[nr].union_ip(r)      # zwei, die sich ueberdecken, werden eines
                continue
            if r.width * r.height > F["stueck_zellen"]:
                continue                     # zu gross: dann doch in Zellen
            teile = [zellen.pop((x, y)) for y in range(r.top, r.bottom) for x in range(r.left, r.right)
                     if (x, y) in zellen]
            e = raus[tuple(r)] = {"listen": {}, "ruhig": False}
            for marke in ("boden", "luft", "hilfen"):
                if any(teil.get(marke) for teil in teile):
                    e[marke] = True
            for name in LISTEN:
                da = {id(d) for teil in teile for d in teil["listen"].get(name, ())}
                if da:
                    e["listen"][name] = [d for d in getattr(welt, name) if id(d) in da]
        for (x, y), e in zellen.items():
            raus[(x, y, 1, 1)] = e
        return raus

    def _sammeln_boden(self, dazu, liegt) -> None:
        """Was das Gefecht auf den Boden malt (Gefecht._kreis_zeichnen)."""
        g = self.g

        def kreis(pos, r, am_stueck=False) -> None:
            dazu(pos[0] - r, pos[1] - r, pos[0] + r, pos[1] + r, marke="boden", am_stueck=am_stueck)

        if g.mit_ball:
            dazu(0, 0, 1e6, 1e6, marke="boden")      # die Linien des Spielfelds
        if g.regeln["zone"] and liegt(g.zone_ebene, *g.zone_mitte):
            kreis(g.zone_mitte, K.ZONE["radius"] + 40)
        for b in g.fahrzeuge:
            if b.kaputt:
                continue
            if b.art == "funkwagen" and b.phase in (1, 2):
                kreis(b.mast_mitte(), b.radius_wirkung + 8, True)
            elif b.art == "spulenwagen" and b.phase in (1, 2):
                kreis(b.spule_mitte(), K.SPULENWAGEN["feld"]["radius"] + 8, True)
            elif b.art == "werfer":
                for e in b.einschlaege:
                    kreis((e[1], e[2]), K.WERFER["salve"]["radius"] + 16)
                if g.ich is not None and g.ich.im_fahrzeug and g.ich.pos.distance_squared_to(b.pos) < 9.0:
                    kreis(g.app.eingabe.ziel_welt(g._fern_kamera or g.kamera, g.ich.pos),
                          K.WERFER["salve"]["streu"] + 8)
        for z in g.dropzonen:
            laenge, breite = g._zone_mass(z.art)
            r = math.hypot(laenge, breite) / 2.0 + F["zonen_rand"]
            dazu(z.pos.x - r, z.pos.y - r - 80, z.pos.x + r, z.pos.y + r, marke="boden")
        if g.front_an:
            for p in g.front_punkte():
                kreis(p.pos, K.FRONT["radius"] + 40)
            for b in g.front_basen():
                kreis(b.pos, 60)
        if g.evakuierung and hasattr(g, "ev_relais"):
            for r in g.ev_relais:
                kreis(r.pos, K.EVAKUIERUNG["radius"] + 30)
            if g.ev_zone is not None:
                kreis(g.ev_zone, K.EVAKUIERUNG["zone_radius"] + 12)
        weit = max(90.0, K.STELLUNG["lz_radius"]) + 40
        for pos, _name in (g.stellung_landezonen() if g.stellung else ()):
            kreis(pos, weit)
        for l in g.__dict__.get("st_landungen", ()):
            kreis(l["pos"], weit)
        if g.ueberfall:
            for b in g.uf_stationen():
                kreis(b.pos, F["schrift_rand"])
            for ziel in g.uf_ziele_jetzt():
                kreis(ziel[2], F["schrift_rand"])

    def _sammeln_luft(self, dazu, strecke, misch: float) -> None:
        """Was das Gefecht ueber die Welt malt (Gefecht._welt_bild)."""
        g, welt = self.g, self.g.welt

        def saeule(x, y, r, hoch, am_stueck=False) -> None:
            dazu(x - r, y - r - hoch, x + r, y + r, marke="luft", am_stueck=am_stueck)

        for b in g.fahrzeuge:
            if getattr(b, "ist_heli", False):
                p, h = b.zeichenpos(misch), max(0.0, float(b.hoehe))
                saeule(p.x + h * 0.16, p.y + h * 0.06, F["wagen_rand"] + h * 0.16, h)
                for e in getattr(b, "bomben_fall", ()):
                    saeule(e[1], e[2], 160.0, float(b.hoehe) + 20.0)
                oben = p - pygame.Vector2(0, h)
                for e in getattr(b, "einschlaege", ()):
                    strecke(oben, (e[2], e[3] - (e[5] if len(e) > 5 else 0.0)), 30.0, marke="luft")
                for fl in getattr(b, "lenk_flug", ()):
                    saeule(fl[0], fl[1] - fl[2], 50.0, 0.0)
            elif b.art == "werfer" and not b.kaputt:
                s = K.WERFER["salve"]
                for e in b.einschlaege:
                    if e[0] <= s["flug"]:
                        x, y, hoch, _g, _k = g._raketen_bahn(b, e)(max(0.0, min(1.0, 1.0 - e[0] / s["flug"])))
                        saeule(x, y, 40.0, hoch)
        for spur in g.__dict__["_rauchspuren"].spuren.values() if g.__dict__.get("_rauchspuren") else ():
            for x, y, *_rest in spur:
                dazu(x - 50, y - 70, x + 50, y + 50, marke="luft")
        for k in g.kaempfer.values():
            if k.lebt and getattr(k, "kapsel_rest", 0.0) > 0.0:
                r = K.ABSPRUNG["lenk_weite"] * 2.0 if k is g.ich else 120.0
                saeule(k.pos.x, k.pos.y, r, K.ABSPRUNG["hub_fremd"] + 60.0, True)
        for ab in g.abwuerfe:
            saeule(ab.pos.x, ab.pos.y, F["abwurf_rand"], max(float(ab.hoehe) * K.SCHLACHT["abwurf"]["bild_hub"],
                                                              K.TRUPPENKAPSEL["bild_hoch"]) + 160.0, True)
        for la in getattr(g, "luftangriffe", ()):
            n = K.SCHLACHT["napalm"]
            for t_ein, ort, _r, _d in la.bomben:
                if 0.0 < t_ein - la.alter <= n["fall"]:
                    saeule(ort.x, ort.y, n["tempo"] * n["bombe_schwung"] * n["fall"] + 60.0, n["bombe_hoehe"])
        for f in getattr(g, "heilfelder", ()):
            saeule(f.pos.x, f.pos.y, K.HEILFELD["radius"] + 8, 0.0)
        for s in getattr(g, "atomschlaege", ()):
            if not s.gezuendet:
                saeule(s.pos.x, s.pos.y, K.ATOMSCHLAG["radius"] + 40, 0.0, True)
                if K.ATOMSCHLAG["vorlauf"] - s.alter < K.ATOMBOMBE["fall"] + 0.5:
                    saeule(s.pos.x, s.pos.y, 260.0, K.ATOMBOMBE["hoehe"] + 200.0, True)
        for p in welt.atompilze:
            m = p.masse
            saeule(p.x, p.y, K.ATOMPILZ["fuss"] * 1.4 * m, K.ATOMPILZ["hoehe"] * 1.7 * m, True)

    def _sammeln_hilfen(self, strecke, dazu) -> None:
        """Ziellinie, Streukegel und Schwenkbereich der gesteuerten Figur und die
        Vorschau dessen, was sie in der Hand hat (werkzeug.py)."""
        ich = self.g.ich
        lage = self.g.werkzeug_lage()
        if lage is not None:
            r = max(K.WERKZEUG_HAND["bogen"], K.NAEGEL["radius"], K.AUSRUESTUNG["drohne"]["kreis"],
                    K.AUSRUESTUNG["sanitasche"]["radius"], K.AUSRUESTUNG["munitionskiste"]["radius"], 60.0) + 40.0
            dazu(lage[0].x - r, lage[0].y - r, lage[0].x + r, lage[0].y + r, marke="hilfen")
        weit = float(ich.waffe_daten.get("reichweite", 0.0) or 0.0)
        ende = ich.pos + pygame.Vector2(min(K.TRACER["weite"], weit + 40.0), 0).rotate(ich.winkel)
        strecke(ich.pos, ende, 60.0, marke="hilfen")
        strecke(ich.pos, ich.ziel, 40.0, marke="hilfen")
        if self.g._schussfeld_wagen() is not None:
            r = K.JAGDPANZER["schussfeld"]["bogen"] + 60.0
            dazu(ich.pos.x - r, ich.pos.y - r, ich.pos.x + r, ich.pos.y + r, marke="hilfen")

    def _zelle_malen(self, a, zelle, e: dict, t: int, misch: float, fenster, welt, bild) -> None:
        """Eine Zelle (oder mehrere am Stueck): der Boden hochgezogen, darauf der Inhalt in voller
        Groesse, dann wieder verkleinert. Weil der Teiler eine ganze Zahl ist,
        kommt der Boden dabei unveraendert wieder heraus - keine Kante."""
        g, z = self.g, F["zelle"]
        cx, cy, breit, hoch = zelle[0], zelle[1], zelle[2] * z, zelle[3] * z
        bild.fill(K.C_VOID)
        self._grund(bild, a, cx * z // t, cy * z // t, t)
        # Flieger und Abwurfzonen lassen sich ganz aus, wenn ihre Mitte weit
        # neben der Flaeche liegt - auch was von ihnen noch hereinragt. Darum
        # rundum mehr Flaeche, auf der nichts ankommt (Clip): kostet keine
        # Pixel. Und kein Ort ist negativ - SDL rundet dort andersherum, eine
        # Figur auf der Zellkante waere um einen Pixel versetzt.
        # Ein grosses Stueck enthaelt ohnehin alles ganz, dort reicht wenig.
        einzeln = zelle[2] * zelle[3] == 1
        rand = F["rundum"] if einzeln else F["rundum_stueck"]
        gross = self.r._vorrat.holen("fern_zelle" if einzeln else "fern_stueck",
                                     (breit + 2 * rand, hoch + 2 * rand), 0, bild)
        innen = gross.subsurface((rand, rand, breit, hoch))
        pygame.transform.scale(bild, (breit, hoch), innen)
        gross.set_clip((rand, rand, breit, hoch))
        fenster.fest.update(cx * z - rand, cy * z - rand)
        r = self.r
        r.groesse = gross.get_size()
        wagen = any(getattr(w, "ist_fahrzeug", False) for w in e["listen"].get("wesen", ()))
        r.fahrzeug_aufbauten = ((lambda f, i, k, d: g.fahrzeug_aufbauten_zeichnen(f, i, k, d, misch))
                                if wagen else None)
        r.fahrzeug_aufbau_einzeln = lambda f, b, m: g.fahrzeug_aufbau_einzeln(f, b, m, misch)
        welt.fuellen(e["listen"])
        try:
            r.inhalt(gross, welt, fenster, misch, a, g._fern_boden if e.get("boden") else None)
            if e.get("luft"):
                self._luft(gross, misch)
            if e.get("hilfen"):
                g._zielhilfen_zeichnen(gross)
                g._schussfeld_zeichnen(gross)
                g._werkzeug_vorschau(gross)
        finally:
            gross.set_clip(None)
        pygame.transform.smoothscale(innen, bild.get_size(), bild)

    def _luft(self, ziel, misch: float) -> None:
        """Dieselbe Folge wie in Gefecht._welt_bild - ein Test vergleicht beide
        (tests/test_spiel.py, Abschnitt 0.34.265)."""
        g = self.g
        g._rauchspuren_zeichnen(ziel, misch)
        g._drohnen_zeichnen(ziel, misch)
        g._luftfahrzeuge_zeichnen(ziel, misch)
        g._raketen_zeichnen(ziel)
        g.absprung_zeichnen(ziel, misch)
        g.abwuerfe_zeichnen(ziel, misch)
        g.napalm_bomben_zeichnen(ziel)
        schlaege.zeichnen(g, ziel)
        if g.welt.atompilze:
            atompilz.zeichnen(g.welt, ziel, g.kamera.ecke)

    def _striche(self, lw, a, ecke, t: int, misch: float) -> None:
        """Geschosse als Striche und, solange man sie sieht, Funken und Staub
        gleich auf der Leinwand: es sind viele, und sie sind winzig."""
        welt = a.welt
        breite, hoehe = lw.get_size()
        for w in welt.wesen:
            if not w.lebt or w.hoehe_bild <= 0 or w.flug > 0 or isinstance(w, Rakete):
                continue
            p = w.zeichenpos(misch)
            x, y = p.x / t - ecke.x, (p.y - float(getattr(w, "luft_hub", 0.0))) / t - ecke.y
            if not (0 <= x < breite and 0 <= y < hoehe) or not a.zeigt(w.ebene, p.x, p.y):
                continue
            v = w.tempo
            lang = max(2.0, 17.0 / t)
            tempo = v.length()
            dx, dy = (v.x / tempo * lang, v.y / tempo * lang) if tempo > 1.0 else (0.0, 0.0)
            pygame.draw.line(lw, w.spur or K.C_AMBER, (x - dx, y - dy), (x, y), 1)
        if t > F["partikel_bis"]:
            return
        for p in welt.partikel:
            q = p.zeichenpos(misch)
            x, y = q.x / t - ecke.x, q.y / t - ecke.y
            if not (0 <= x < breite and 0 <= y < hoehe) or not a.zeigt(p.ebene, q.x, q.y):
                continue
            n = max(1, int(p.groesse * (0.4 + 0.6 * max(0.0, p.leben / p.dauer)) / t))
            lw.fill(p.farbe, (int(x), int(y), n, n))

    def _ueberfluege(self, lw, ecke, t: int) -> None:
        """Die Aufklaerungsdrohne (Gefecht.ueberfluege_zeichnen): ihr Ort im
        Bild haengt dort an der Bildmitte - hier steht sie ueber ihrem Kreis."""
        g = self.g
        for pos, team in g._drohnen_fuer_karte():
            m = (int(pos.x / t - ecke.x), int(pos.y / t - ecke.y))
            kombi = K.TEAMS["kombi"][team] if 0 <= team < 2 else None
            r = int(K.SCHLACHT["aufklaerung"]["radius"] / t)
            feld = pygame.Surface((2 * r + 2, 2 * r + 2), pygame.SRCALPHA)
            pygame.draw.circle(feld, tuple(kombi["hud"] if kombi else K.C_TEAL)[:3] + (22,), (r + 1, r + 1), r)
            pygame.draw.circle(feld, tuple(kombi["hud"] if kombi else K.C_TEAL)[:3] + (120,), (r + 1, r + 1), r, 1)
            lw.blit(feld, (m[0] - r - 1, m[1] - r - 1))
            bild, _schatten = g._drohne_bilder(team, 0.0 if team != 1 else 180.0)
            klein = pygame.transform.smoothscale(bild, (max(8, bild.get_width() // t),
                                                        max(8, bild.get_height() // t)))
            lw.blit(klein, klein.get_rect(center=m))

    # ---- Das ganze Bild -------------------------------------------------------
    def zeichnen(self, lw, klein, echt, misch: float) -> None:
        """`lw`: die Leinwand, `klein`: ihre Kamera (Leinwandpixel), `echt`:
        die Kamera des Gefechts."""
        g, t = self.g, self.teiler(echt.zoom)
        self.bild_nr += 1
        # Verkleinert wird mit smoothscale, das braucht 24 oder 32 Bit je Pixel;
        # die Leinwand hat das Format des Fensters.
        a = self.ansicht(lw)
        self.r.wasser_neu = a.wasser_neu
        ecke = klein.ecke
        ex, ey = int(ecke.x), int(ecke.y)
        breite, hoehe = lw.get_size()
        sicht = pygame.Rect(ex * t, ey * t, breite * t, hoehe * t)
        art = (t, id(a))
        if self._zellen_art != art:
            self._zellen_art = art
            self.zellen.clear()
        neue = self._bauen(a, sicht, t, lw)
        self._grund(lw, a, ex, ey, t)
        # Raketen legen ihren Rauch nur aus, wenn sie im Bild sind - einmal fuer
        # alle, bevor die Zellen einzeln fragen.
        fenster, welt = _Fenster(echt), _Ausschnitt(a.welt)
        alt = g.kamera, g.renderer
        g.kamera, g.renderer = fenster, self.r
        SPARSAM["neu"] = SPARSAM["neu_bilder"] = 0
        SPARSAM["an"] = True
        # Wer seine Perspektive selbst rechnet (art_truppenkapsel), fragt nach der
        # Brennweite und nimmt die Mitte der Flaeche als Bildmitte - die einer
        # Zelle waere die falsche. Fuer diesen Augenblick steht das Auge auch
        # dort senkrecht ueber allem.
        brennweite, K.PERSPEKTIVE["brennweite"] = K.PERSPEKTIVE["brennweite"], AUGE
        try:
            if any(b.art == "werfer" and b.einschlaege for b in g.fahrzeuge):
                g._raketen_zeichnen(_ueberall())
            bedarf = self._sammeln(a, sicht, echt.zoom, t, misch)
            gemalt = self._zellen_malen(a, bedarf, t, misch, fenster, welt, lw)
        finally:
            SPARSAM["an"] = False
            K.PERSPEKTIVE["brennweite"] = brennweite
            g.kamera, g.renderer = alt
            self.r.fahrzeug_aufbauten = self.r.fahrzeug_aufbau_einzeln = None
        n = F["zelle"] // t
        lw.blits([(e[0], (cx * n - ex, cy * n - ey)) for (cx, cy, _b, _h), e in self.zellen.items()], False)
        self._ueberfluege(lw, ecke, t)
        self._striche(lw, a, ecke, t, misch)
        schlaege.blitz_zeichnen(g, lw)
        self.gemalt = (len(bedarf), gemalt, neue)

    def _zellen_malen(self, a, bedarf: dict, t: int, misch: float, fenster, welt, vorbild) -> int:
        """So viele Zellen, wie in die Zeit passen: erst die ohne Bild, dann
        die mit dem aeltesten. Gibt zurueck, wie viele es waren."""
        zellen = self.zellen
        for k in [k for k in zellen if k not in bedarf]:
            del zellen[k]
        los = time.perf_counter()
        dran = []
        for k, e in bedarf.items():
            hat = zellen.get(k)
            if hat is None:
                dran.append((-1, k))
            elif self.ganze_zeit or los - hat[2] > (F["ruhig_takt"] if e["ruhig"] else hat[3] * F["stueck_pause"]):
                dran.append((hat[1], k))
        dran.sort()
        n = F["zelle"] // t
        gemalt = 0
        for nr, k in dran:
            vergangen = time.perf_counter() - los
            # Was noch gar nicht zu sehen ist, darf laenger brauchen.
            if not self.ganze_zeit and gemalt >= F["zellen_mindestens"] and \
                    vergangen > (F["zeit_neue"] if nr < 0 else F["zeit_zellen"][t]):
                break
            hat = zellen.get(k)
            if hat is None:
                hat = [pygame.Surface((k[2] * n, k[3] * n), 0, vorbild), 0, 0.0, 0.0]
            self._zelle_malen(a, k, bedarf[k], t, misch, fenster, welt, hat[0])
            hat[1], hat[2] = self.bild_nr, los
            # Ein grosses Stueck kostet auf einmal so viel wie viele Zellen und
            # macht danach eine Pause.
            hat[3] = 0.0 if k[2] * k[3] == 1 else time.perf_counter() - los - vergangen
            zellen[k] = hat
            gemalt += 1
        return gemalt

    # ---- Zeichen, wo das Bild zu klein waere --------------------------------------
    def zeichen(self, ziel, kamera, misch: float) -> None:
        """Punkte und Fahrzeugzeichen, in Bildpunkten: gleich gross, wie weit
        man auch hinausschaut."""
        g, zoom = self.g, kamera.zoom
        if zoom < F["figuren_ab"] or not self.ansichten:
            return
        a, karte = self.ansichten[-1], g.hud.minikarte
        rand = ziel.get_rect().inflate(16, 16)
        for w in a.welt.wesen:
            if (not w.lebt or w is g.ich or getattr(w, "im_fahrzeug", False) or getattr(w, "ist_fahrzeug", False)
                    or not self._nur_zeichen(w, zoom)):
                continue
            p = w.zeichenpos(misch)
            if not a.zeigt(w.ebene, p.x, p.y):
                continue
            q = kamera.zu_bild(p)
            if not rand.collidepoint(q.x, q.y):
                continue
            if isinstance(w, Spieler):
                farbe = karte._seitenfarbe(w, g._farbe_fuer(w))
                if getattr(w, "am_boden", False):
                    farbe = karte._blass(farbe)
            else:
                farbe = FARBE_GEGNER
            gross = 2.0 if getattr(w, "ist_boss", False) else F["punkt"]
            Minikarte._punkt(ziel, (int(q.x), int(q.y)), farbe, gross)
        if zoom >= F["wagen_ab"]:
            for b in g.fahrzeuge:
                if b.kaputt or not (getattr(b, "hoch_oben", False) or a.zeigt(b.ebene, *b.pos)):
                    continue
                # Ein Flieger dort, wo er im Bild fliegt, nicht ueber seinem Schatten.
                hoch = max(0.0, float(getattr(b, "hoehe", 0.0))) if getattr(b, "hoch_oben", False) else 0.0
                q = kamera.zu_bild(b.zeichenpos(misch) - pygame.Vector2(0, hoch))
                if rand.collidepoint(q.x, q.y):
                    farbe = karte._fahrzeug_farbe(g, b, True)
                    karte._fahrzeug_symbol(ziel, g, b, (int(q.x), int(q.y)), farbe, False, 1.0, 1.0 / zoom)
        if not g.beobachter and g.ich is not None and g.ich.lebt and not g.ich.im_fahrzeug:
            q = kamera.zu_bild(g.ich.zeichenpos(misch))
            karte._pfeil(ziel, (int(q.x), int(q.y)), g.ich.winkel, F["ich_pfeil"])


class _Ueberall(pygame.Surface):
    """Eine winzige Flaeche, die sich fuer riesig ausgibt: wer fragt, ob etwas
    im Bild liegt, bekommt immer ja, und gemalt wird nichts."""

    def get_width(self) -> int:
        return 1 << 20

    def get_height(self) -> int:
        return 1 << 20


_UEBERALL: list = []


def _ueberall():
    if not _UEBERALL:
        _UEBERALL.append(_Ueberall((1, 1), pygame.SRCALPHA))
    return _UEBERALL[0]


class FernsichtTeil:
    """Was der Testmodus dafuer braucht. Ein Anteil wie SchlachtTeil."""

    fern_moeglich = True              # die Buehne der Zwischensequenzen schaltet es ab
    _fern_kamera = None               # waehrend des Zeichnens: die Kamera des Gefechts

    # ---- Wie weit man hinaus darf -------------------------------------------------
    def fern_erlaubt(self) -> bool:
        """Mit NEBEL (Testmenue) gilt der Zoom des Spiels: dahinter laege
        sowieso alles im Nebel."""
        return self.fern_moeglich and not self.in_lobby and (self.sauber or not self.nebel)

    def fern_an(self) -> bool:
        return self.fern_moeglich and self.kamera.zoom > F["ab"] + 0.004

    def zoom_ganze_karte(self) -> float:
        """Der Zoom, bei dem die ganze Karte ins Bild passt - so gerundet, dass
        Leinwand und Bild ein kleines gemeinsames Raster haben (siehe
        Gefecht._zoom_zeichnen, K.TIEFENRASTER)."""
        breite = max(e.pixel_breite for e in self.welt.ebenen)
        hoehe = max(e.pixel_hoehe for e in self.welt.ebenen)
        z = max(breite / float(K.GAME_W), hoehe / float(K.GAME_H)) * F["luft"]
        t = Fernsicht.teiler(z)
        return math.ceil(z * 4.0 / t) * t / 4.0

    def zoom_stufen(self) -> list:
        """Alle Stufen des Mausrads gerade jetzt."""
        hoechst, _klar = self.zoom_grenzen()
        stufen = [x for x in K.ZOOM["stufen"] if x <= hoechst + 1e-6]
        if self.fern_erlaubt():
            ganz = self.zoom_ganze_karte()
            if ganz > stufen[-1] + 0.1:
                stufen += [x for x in F["stufen"] if stufen[-1] + 0.1 < x < ganz * 0.93]
                stufen.append(ganz)
        return stufen

    def _zoom_begrenzen(self) -> None:
        """Wie im Spiel - nur bleibt, wer von Hand weiter hinaus ist."""
        if not self.fern_erlaubt():
            super()._zoom_begrenzen()
            return
        hoechst, _klar = self.zoom_grenzen()
        vorher = self.__dict__.get("_zoom_hoechst_vorher", K.ZOOM["hoechst"])
        self._zoom_hoechst_vorher = hoechst
        if hoechst > vorher + 1e-6:
            self.zoom_ziel = max(self.zoom_ziel, hoechst)
        elif hoechst < vorher - 1e-6 and self.zoom_ziel <= vorher + 1e-6:
            self.zoom_ziel = min(self.zoom_ziel, hoechst)
        self.zoom_ziel = min(self.zoom_ziel, self.zoom_stufen()[-1])

    def zoom_stufe(self, schritt: int) -> None:
        if not self.fern_erlaubt():
            alt = self.zoom_ziel
            super().zoom_stufe(schritt)
            if schritt > 0 and self.zoom_ziel == alt and self.fern_moeglich and not self.in_lobby:
                self.melde("NOCH WEITER RAUS NUR OHNE NEBEL (TESTMENÜ)")
            return
        stufen = self.zoom_stufen()
        jetzt = min(range(len(stufen)), key=lambda i: abs(stufen[i] - self.zoom_ziel))
        self._zoom_auf(stufen[max(0, min(len(stufen) - 1, jetzt + schritt))])

    def _zoom_auf(self, neu: float) -> None:
        """Den Zoom setzen. Aus der Fernsicht heran geht es dorthin, wo der
        Zeiger steht: sonst laege, was man eben entdeckt hat, ausserhalb."""
        alt, self.zoom_ziel = self.zoom_ziel, neu
        if self.beobachter and F["ab"] < alt and neu < alt and not self._tm_offen:
            zeiger = self.kamera.zu_welt(self.app.eingabe.maus)
            self._geist.pos = zeiger + (self.kamera.pos - zeiger) * (neu / alt)
            self._geist.vorher.update(self._geist.pos)
            self._fern_flug_begrenzen()

    def ganze_karte(self) -> bool:
        """Testmenue: ganz hinaus, und noch einmal: zurueck."""
        if not self.fern_erlaubt():
            self.melde("NUR OHNE NEBEL (TESTMENÜ)")
            return False
        ganz = self.zoom_stufen()[-1]
        self.zoom_ziel = K.ZOOM["start"] if self.zoom_ziel > ganz - 0.01 else ganz
        return True

    def _fern_flug_begrenzen(self) -> None:
        """Der Beobachter bleibt, wo die Kamera ihm folgen kann. Sonst flog er
        am Kartenrand unsichtbar weiter, und beim Heranzoomen war man
        woanders."""
        if not self.beobachter or self.zoom_ziel <= F["ab"] or not self.fern_moeglich:
            return
        e, p = self.welt.ebene(self._geist.ebene), self._geist.pos
        for achse, bild, karte in ((0, K.GAME_W, e.pixel_breite), (1, K.GAME_H, e.pixel_hoehe)):
            halb = bild * self.zoom_ziel / 2.0
            p[achse] = karte / 2.0 if 2.0 * halb >= karte else max(halb, min(karte - halb, p[achse]))
        self._geist.vorher.update(p)

    # ---- Zeichnen ----------------------------------------------------------------
    def _zoom_zeichnen(self, ziel, misch: float) -> None:
        fern = self.fern_an()
        if fern != self.__dict__.get("_fern_war", False):
            self._fern_war = fern
            self._wechsel_merken()
        if fern:
            self._fern_zeichnen(ziel, misch)
        else:
            super()._zoom_zeichnen(ziel, misch)
        self._wechsel_zeichnen(ziel)
        self._fern_letzte = (self.kamera.zoom, self.kamera.mitte)

    def _fern_zeichnen(self, ziel, misch: float) -> None:
        if self.__dict__.get("_fernsicht") is None:
            self._fernsicht = Fernsicht(self)
        echt, t = self.kamera, Fernsicht.teiler(self.kamera.zoom)
        # Dieselbe Rechnung wie immer, nur ist die Welt schon um `t` kleiner:
        # Raster, BESTE QUALITAET und Vignette kommen aus dem Gefecht.
        klein = Kamera(echt.mitte / t)
        klein.versatz = echt.versatz / t
        klein.zoom = echt.zoom / t
        korrektur = self._hoch_korrektur
        self._hoch_korrektur = (korrektur[0] / t, korrektur[1] / t)
        self.kamera, self._fern_kamera = klein, echt
        try:
            super()._zoom_zeichnen(ziel, misch)
        finally:
            self.kamera, self._fern_kamera = echt, None
            self._hoch_korrektur = korrektur
        self._fernsicht.zeichen(ziel, echt, misch)

    def _wechsel_merken(self) -> None:
        """Zwischen Perspektive und senkrechtem Blick kippen alle Mauern auf
        einmal. Das letzte Bild blendet darum aus, statt zu verschwinden."""
        bild, letzte = self._ueberblendung.bild, self.__dict__.get("_fern_letzte")
        self._fern_wechsel = (None if bild is None or letzte is None
                              else (bild.copy(), letzte, pygame.time.get_ticks()))

    def _wechsel_zeichnen(self, ziel) -> None:
        """Das alte Bild zoomt und wandert mit (anders als beim Ebenenwechsel):
        man dreht ja gerade am Mausrad, und ein stehendes Bild ueber einem
        zoomenden sieht nach Ruckeln aus."""
        w = self.__dict__.get("_fern_wechsel")
        if w is None:
            return
        bild, (zoom, mitte), seit = w
        rest = 1.0 - (pygame.time.get_ticks() - seit) / 1000.0 / F["wechsel"]
        k = zoom / self.kamera.zoom
        if not 0.0 < rest <= 1.0 or not 0.25 < k < 4.0:
            self._fern_wechsel = None
            return
        weg = (mitte - self.kamera.mitte) / self.kamera.zoom
        alt = pygame.transform.scale(bild, (max(1, round(K.GAME_W * k)), max(1, round(K.GAME_H * k))))
        alt.set_alpha(int(255 * rest))
        ziel.blit(alt, (round(K.GAME_W * (1.0 - k) / 2.0 + weg.x), round(K.GAME_H * (1.0 - k) / 2.0 + weg.y)))

    def _fern_boden(self, flaeche, ebene: int, ecke) -> None:
        """Was am Boden liegt, ohne die Funkwellen des Testmodus (elf Pixel
        gross, von hier aus nicht zu sehen)."""
        super()._kreis_zeichnen(flaeche, ebene, ecke)

    def fern_texte_weg(self) -> bool:
        """So weit draussen laegen Namen und Gedanken aller Bots aufeinander."""
        return self.fern_moeglich and self.kamera.zoom > F["texte_bis"] + 0.004

    @contextlib.contextmanager
    def fern_ohne_schrift(self):
        """Solange malt niemand Text - auch die nicht, die hier nur gerufen
        werden (die Kolonne, die Kampfhelis)."""
        SCHRIFT.zeichnen = lambda *_a, **_k: None
        try:
            yield
        finally:
            del SCHRIFT.zeichnen            # wieder die Methode der Klasse

    def _namen_zeichnen(self, ziel) -> None:
        if not self.fern_texte_weg():
            super()._namen_zeichnen(ziel)

    def _fahrzeug_balken(self, ziel) -> None:
        if not self.fern_texte_weg():
            super()._fahrzeug_balken(ziel)
