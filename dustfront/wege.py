"""
DUSTFRONT - Wege zwischen den Ebenen
====================================

Wie ein Gegner von einer Ebene auf eine andere kommt.

Bis 0.26 lief ein Gegner, dessen Ziel eine Ebene hoeher stand, einfach
auf die Stelle unter diesem Ziel zu - und wechselte nur, wenn er dabei
zufaellig auf eine Treppe trat. Auf der Testkarte klappte das gelegentlich,
weil die Treppen nahe der Mitte liegen. Auf STAUBTAL fast nie: die Rampen
liegen am Rand der Plateaus, und wer unter einem Plateau steht, steht vor
einer Felswand.

Hier wird der Weg deshalb **gesucht**, und zwar in zwei Stufen:

1. **Gebiete.** Jede Ebene zerfaellt in zusammenhaengende Stuecke Boden.
   Auf der Testkarte ist jede Ebene eines; auf STAUBTAL ist der Sand eines
   und jedes der drei Plateaus ein eigenes. Treppen verbinden Gebiete, und
   das ergibt einen kleinen Graphen - ein paar Dutzend Knoten. Darin wird
   gesucht, welche Treppe als naechste zu nehmen ist. Nur so kommt ein
   Gegner von einem Plateau auf ein anderes: hinunter, quer ueber den
   Sand, wieder hinauf. Die naechstgelegene Treppe waere dort oft die
   falsche.
2. **Abstandsfelder.** Fuer jede Treppe einmal ausgerechnet, wie weit jede
   Kachel ihrer Ebene von ihr entfernt ist - zu Fuss, um Waende herum.
   Ein Gegner folgt dem Feld bergab und kommt damit auch um ein Plateau
   von 32 mal 19 Kacheln herum, an dem das Ausweichen allein haengen
   bleibt.

Die Karten aendern sich nicht, also wird das beim Laden einmal gerechnet
und nie wieder. Gemessen auf STAUBTAL: siehe tests/test_spiel.py.

Dazu der Weg zu einem Spieler **auf derselben Ebene**, wenn der gerade
Weg versperrt ist - durch eine Plateauwand, oder durch Loecher wie auf
Ebene 2 der Testkarte. Das Feld dafuer haengt an der Kachel, auf der der
Spieler steht, und wird geteilt und gemerkt (`feld_zu`). Ist der gerade
Weg frei, wird es gar nicht erst gebraucht. Die Haengerwache in
mehrspieler.py bleibt als letzter Ausweg.
"""

from __future__ import annotations

from collections import deque

import pygame

from . import config as K

# Acht Richtungen. Diagonal nur, wenn beide Nachbarn frei sind - sonst
# schnitte ein Gegner die Ecke einer Wand und bliebe daran haengen.
_NACHBARN = ((1, 0), (-1, 0), (0, 1), (0, -1),
             (1, 1), (1, -1), (-1, 1), (-1, -1))


class Feld:
    """Ein Abstandsfeld, das sich erst so weit ausbreitet, wie danach gefragt
    wird (seit 0.34.57). Gefragt wird fast immer nach Kacheln nahe dem Ziel
    - der Weg eines Bots, die Plaetze um einen Liegenden -, und die ganze
    Ebene zu fluten kostete auf STAUBTAL 36 ms je Feld, mehrmals je Sekunde
    ein ganzes Bild. Ein Wert ist -1, wenn die Kachel unerreichbar ist;
    ob sie das ist, steht erst fest, wenn die Ausbreitung bei ihr war oder
    alles erreicht hat."""

    __slots__ = ("weit", "_ring", "_schritt", "_nachbarn", "_gebiet", "_mein")

    def __init__(self, groesse: int, start: int, nachbarn, gebiet=None) -> None:
        self.weit = [-1] * groesse
        self._nachbarn = nachbarn
        # Die Gebiete der Ebene (Wegenetz.gebiet): was in einem anderen liegt
        # - oder in keinem, eine Wand -, erreicht die Ausbreitung nie. Das
        # steht sofort fest; vorher flutete die Frage danach die ganze Ebene
        # (seit 0.34.58, gemessen ein Haenger von 36 ms je Feld).
        self._gebiet = gebiet
        if 0 <= start < groesse:
            self.weit[start] = 0
            self._ring = [start]
            self._mein = gebiet[start] if gebiet is not None else None
        else:
            self._ring = []
            self._mein = None
        self._schritt = 0

    def __getitem__(self, i: int) -> int:
        w = self.weit[i]
        if w < 0 and self._ring:
            if self._gebiet is not None and self._gebiet[i] != self._mein:
                return -1
            return self._bis(i)
        return w

    def _bis(self, ziel: int) -> int:
        """Ring um Ring weiter, bis `ziel` erreicht ist oder nichts mehr."""
        weit = self.weit
        nachbarn = self._nachbarn
        jetzt = self._ring
        schritt = self._schritt
        while jetzt and weit[ziel] < 0:
            schritt += 1
            naechste = []
            for i in jetzt:
                for j in nachbarn[i]:
                    if weit[j] < 0:
                        weit[j] = schritt
                        naechste.append(j)
            jetzt = naechste
        self._ring = jetzt
        self._schritt = schritt
        return weit[ziel]


class Wegenetz:
    """Gebiete, Treppen und Abstandsfelder einer Welt. Einmal gerechnet."""

    # So viele Felder zu Spielerstellen werden gemerkt. Vier Spieler auf
    # je ein paar Kacheln Bewegung - mehr braucht es nicht, und jedes
    # Feld ist auf STAUBTAL 9600 Zahlen gross.
    _FELDER_ZIEL = 24

    def __init__(self, welt) -> None:
        self.welt = welt
        self.ebenen = len(welt.ebenen)
        self.breite = [e.breite for e in welt.ebenen]
        self.hoehe = [e.hoehe for e in welt.ebenen]
        # begehbar[ebene][index]: kann ein Gegner hier stehen? Loecher
        # zaehlen als Wand - Gegner fallen nicht (Wesen.faellt ist aus).
        self.begehbar = []
        for e in welt.ebenen:
            feld = bytearray(e.breite * e.hoehe)
            for ty in range(e.hoehe):
                for tx in range(e.breite):
                    if e.begehbar(tx, ty) and not e.loch(tx, ty):
                        feld[ty * e.breite + tx] = 1
            self.begehbar.append(feld)
        self._begehbar_anpassen()
        self.gebiet = [self._gebiete(i) for i in range(self.ebenen)]
        # Treppen: (ebene, tx, ty, ziel_ebene)
        self.treppen = []
        for i, e in enumerate(welt.ebenen):
            for ty in range(e.hoehe):
                for tx in range(e.breite):
                    # Ein Aufzug ist fuer den Weg eine Treppe: hinlaufen,
                    # draufstehen, andere Ebene. Den Versatz beim
                    # Aussteigen erledigt world.ebene_wechseln.
                    daten = e.daten(tx, ty)
                    rel = daten.get("treppe", daten.get("aufzug"))
                    if rel is None:
                        continue
                    ziel = i + rel
                    if not 0 <= ziel < self.ebenen:
                        continue
                    if not self._frei(ziel, tx, ty):
                        continue      # oben kein Boden: keine Verbindung
                    self.treppen.append((i, tx, ty, ziel))
        # Graph der Gebiete: Knoten (ebene, gebiet) -> [(nachbar, treppe)]
        self.kanten: dict[tuple, list] = {}
        for nr, (i, tx, ty, ziel) in enumerate(self.treppen):
            von = (i, self.gebiet[i][ty * self.breite[i] + tx])
            nach = (ziel, self.gebiet[ziel][ty * self.breite[ziel] + tx])
            if von[1] < 0 or nach[1] < 0:
                continue
            self.kanten.setdefault(von, []).append((nach, nr))
        self._nachbar_listen: dict[int, list] = {}
        self._felder: dict[int, list] = {}
        for nr in range(len(self.treppen)):
            self._feld(nr)
        self._zielfelder: dict[tuple, list] = {}
        self._letztes_bild = -1
        # Wie viele Treppen es von jedem Gebiet bis zu einem Zielgebiet
        # noch sind, je Zielgebiet gemerkt (naechste_treppe).
        self._spruenge_merk: dict[tuple, dict] = {}

    def _begehbar_anpassen(self) -> None:
        """Fuer Unterklassen (Fahrwegenetz): hier bleibt alles, wie es ist."""

    # ---- Zerstoerung (seit 0.34.170) -------------------------------------
    def _roh_frei(self, ebene: int, tx: int, ty: int) -> bool:
        e = self.welt.ebene(ebene)
        return e.begehbar(tx, ty) and not e.loch(tx, ty)

    def _frei_neu(self, ebene: int, tx: int, ty: int) -> bool:
        """Was `begehbar` nach einer Aenderung an dieser Kachel ist."""
        return self._roh_frei(ebene, tx, ty)

    def _rand_weite(self) -> int:
        """So weit um eine geaenderte Kachel kann sich `begehbar` aendern."""
        return 0

    def kacheln_geaendert(self, ebene: int, zellen) -> None:
        """Kacheln haben sich geaendert (ein Baum faellt, eine Mauer bricht,
        ein Sandsack wird geschoben). Statt das ganze Netz neu zu rechnen
        (100 bis 600 ms, ein Ruckler) nur dort: `begehbar`, die Nachbarlisten
        und die Gebiete. Wo ein Loch zwei Gebiete verbindet, werden sie eins;
        ein neu versperrtes Feld teilt nie (dafuer muesste die ganze Ebene
        neu gezaehlt werden - ein Sandsack sperrt selten einen Durchgang).
        Gemerkte Abstandsfelder gelten nicht mehr und werden beim naechsten
        Fragen neu gerechnet."""
        if not (0 <= ebene < self.ebenen):
            return
        b, h = self.breite[ebene], self.hoehe[ebene]
        frei = self.begehbar[ebene]
        r = self._rand_weite()
        betroffen = set()
        for (tx, ty) in zellen:
            for dy in range(-r, r + 1):
                for dx in range(-r, r + 1):
                    x, y = tx + dx, ty + dy
                    if 0 <= x < b and 0 <= y < h:
                        betroffen.add((x, y))
        geaendert = []
        # Der Reihe nach: so waechst, was frei wird, meist an ein Gebiet an,
        # statt als viele kleine zu entstehen, die dann vereint werden.
        for (y, x) in sorted((y, x) for (x, y) in betroffen):
            i = y * b + x
            neu = 1 if self._frei_neu(ebene, x, y) else 0
            if frei[i] != neu:
                frei[i] = neu
                geaendert.append((x, y))
        if not geaendert:
            return
        # Nachbarlisten: die geaenderten Kacheln und ihr Ring.
        liste = self._nachbar_listen.get(ebene)
        if liste is not None:
            ring = set()
            for (x, y) in geaendert:
                for dy in (-1, 0, 1):
                    for dx in (-1, 0, 1):
                        if 0 <= x + dx < b and 0 <= y + dy < h:
                            ring.add((x + dx, y + dy))
            for (x, y) in ring:
                i = y * b + x
                if not frei[i]:
                    liste[i] = ()
                    continue
                raus = []
                for dx, dy in _NACHBARN:
                    nx, ny = x + dx, y + dy
                    if not (0 <= nx < b and 0 <= ny < h):
                        continue
                    j = ny * b + nx
                    if not frei[j]:
                        continue
                    if dx and dy and not (frei[y * b + nx] and frei[ny * b + x]):
                        continue
                    raus.append(j)
                liste[i] = tuple(raus)
        # Gebiete: freigewordene Kacheln verbinden, versperrte herausnehmen.
        # Welche Nummern jetzt dasselbe Gebiet sind, wird erst gemerkt und am
        # Ende in einem Zug umgeschrieben (seit 0.34.252): je Verbindung einmal
        # ueber die ganze Ebene war beim Atomschlag der teuerste Teil.
        nummer = self.gebiet[ebene]
        gleich: dict = {}
        naechste = None                  # die naechste freie Nummer, erst wenn eine gebraucht wird

        def erste(n):
            while n in gleich:
                n = gleich[n]
            return n

        for (x, y) in geaendert:
            i = y * b + x
            if not frei[i]:
                nummer[i] = -1
                continue
            nachbarn = set()
            for dx, dy in _NACHBARN[:4]:
                nx, ny = x + dx, y + dy
                if 0 <= nx < b and 0 <= ny < h and nummer[ny * b + nx] >= 0 and frei[ny * b + nx]:
                    nachbarn.add(erste(nummer[ny * b + nx]))
            if not nachbarn:
                naechste = (max(nummer) if naechste is None else naechste) + 1
                nummer[i] = naechste
                continue
            ziel = min(nachbarn)
            nummer[i] = ziel
            for n in nachbarn:
                if n != ziel:
                    gleich[n] = ziel
        if gleich:
            fest = {n: erste(n) for n in gleich}
            nummer[:] = [fest.get(n, n) for n in nummer]
        # Was davon abhing: Zaehlung, Kanten der Treppen, Felder.
        self.__dict__.pop("_gebiet_zahl", None)
        self.kanten = {}
        for nr, (i, tx, ty, ziel) in enumerate(self.treppen):
            von = (i, self.gebiet[i][ty * self.breite[i] + tx])
            nach = (ziel, self.gebiet[ziel][ty * self.breite[ziel] + tx])
            if von[1] < 0 or nach[1] < 0:
                continue
            self.kanten.setdefault(von, []).append((nach, nr))
        self._felder = {}
        self._zielfelder = {}
        self._spruenge_merk = {}

    # ---- Grundlagen -----------------------------------------------------
    def _frei(self, ebene: int, tx: int, ty: int) -> bool:
        if not (0 <= tx < self.breite[ebene] and 0 <= ty < self.hoehe[ebene]):
            return False
        return bool(self.begehbar[ebene][ty * self.breite[ebene] + tx])

    def kachel(self, pos) -> tuple[int, int]:
        return int(pos.x // K.TILE), int(pos.y // K.TILE)

    def _gebiete(self, ebene: int) -> list:
        """Zusammenhaengende Stuecke Boden, als Nummer je Kachel (-1: keins)."""
        b, h = self.breite[ebene], self.hoehe[ebene]
        frei = self.begehbar[ebene]
        nummer = [-1] * (b * h)
        naechste = 0
        for start in range(b * h):
            if not frei[start] or nummer[start] >= 0:
                continue
            nummer[start] = naechste
            offen = deque([start])
            while offen:
                i = offen.popleft()
                x, y = i % b, i // b
                for dx, dy in _NACHBARN[:4]:
                    nx, ny = x + dx, y + dy
                    if 0 <= nx < b and 0 <= ny < h:
                        j = ny * b + nx
                        if frei[j] and nummer[j] < 0:
                            nummer[j] = naechste
                            offen.append(j)
            naechste += 1
        return nummer

    def gebiet_groesse(self, ebene: int, nr: int) -> int:
        """Wie viele Kacheln das Gebiet `nr` hat (seit 0.34.135, gezaehlt
        beim ersten Fragen)."""
        zahl = self.__dict__.setdefault("_gebiet_zahl", {})
        if ebene not in zahl:
            z = {}
            for g in self.gebiet[ebene]:
                if g >= 0:
                    z[g] = z.get(g, 0) + 1
            zahl[ebene] = z
        return zahl[ebene].get(nr, 0)

    def groesstes_gebiet(self, ebene: int) -> int:
        self.gebiet_groesse(ebene, -1)
        z = self._gebiet_zahl[ebene]
        return max(z, key=z.get) if z else -1

    def gebiet_bei(self, ebene: int, pos) -> int:
        tx, ty = self.kachel(pos)
        if not (0 <= tx < self.breite[ebene] and 0 <= ty < self.hoehe[ebene]):
            return -1
        return self.gebiet[ebene][ty * self.breite[ebene] + tx]

    def _feld(self, nr: int) -> list:
        """Wie weit jede Kachel der Ebene zu Fuss von Treppe `nr` entfernt ist."""
        if nr in self._felder:
            return self._felder[nr]
        ebene, sx, sy, _ = self.treppen[nr]
        weit = self._ausbreiten(ebene, sx, sy)
        self._felder[nr] = weit
        return weit

    def _nachbarn(self, ebene: int) -> list:
        """Je Kachel die Kacheln, in die man von dort aus geht - schraeg nur
        an keiner Ecke vorbei. Einmal je Ebene gerechnet (seit 0.34.52): die
        Breitensuche fragte sonst bei jedem Feld jede Kachel neu ab, 25 ms
        auf STAUBTAL - mehr als ein ganzes Bild."""
        fertig = self._nachbar_listen.get(ebene)
        if fertig is not None:
            return fertig
        b, h = self.breite[ebene], self.hoehe[ebene]
        frei = self.begehbar[ebene]
        liste = [()] * (b * h)
        for i in range(b * h):
            if not frei[i]:
                continue
            x, y = i % b, i // b
            raus = []
            for dx, dy in _NACHBARN:
                nx, ny = x + dx, y + dy
                if not (0 <= nx < b and 0 <= ny < h):
                    continue
                j = ny * b + nx
                if not frei[j]:
                    continue
                if dx and dy and not (frei[y * b + nx] and frei[ny * b + x]):
                    continue
                raus.append(j)
            liste[i] = tuple(raus)
        self._nachbar_listen[ebene] = liste
        return liste

    def vorbauen(self, ebenen=None) -> None:
        """Die Nachbarlisten jetzt rechnen statt beim ersten Weg, mitten im
        Gefecht (seit 0.34.243). `ebenen`: nur diese, sonst alle."""
        for ebene in range(self.ebenen) if ebenen is None else ebenen:
            if 0 <= ebene < self.ebenen:
                self._nachbarn(ebene)

    def _ausbreiten(self, ebene: int, tx: int, ty: int) -> list:
        """Schritte zu Fuss von Kachel (tx, ty) bis zu jeder Kachel der
        Ebene, -1 fuer unerreichbar."""
        b, h = self.breite[ebene], self.hoehe[ebene]
        weit = [-1] * (b * h)
        if not (0 <= tx < b and 0 <= ty < h):
            return weit
        nachbarn = self._nachbarn(ebene)
        start = ty * b + tx
        weit[start] = 0
        jetzt = [start]
        schritt = 0
        # Ring um Ring statt einer Warteschlange: jeder im Ring hat denselben
        # Abstand, das spart je Kachel das Nachschlagen.
        while jetzt:
            schritt += 1
            naechste = []
            for i in jetzt:
                for j in nachbarn[i]:
                    if weit[j] < 0:
                        weit[j] = schritt
                        naechste.append(j)
            jetzt = naechste
        return weit

    # ---- Fragen --------------------------------------------------------
    def braucht_weg(self, ebene: int, pos, ziel_ebene: int, ziel_pos) -> bool:
        """Kommt man nur ueber eine Treppe hin?

        Ja, wenn das Ziel auf einer anderen Ebene steht - oder auf
        derselben, aber in einem anderen Gebiet (von einem Plateau auf ein
        anderes).
        """
        if ebene != ziel_ebene:
            return True
        a = self.gebiet_bei(ebene, pos)
        z = self.gebiet_bei(ziel_ebene, ziel_pos)
        return a >= 0 and z >= 0 and a != z

    def _spruenge_zu(self, ziel: tuple) -> dict:
        """Je Gebiet: wie viele Treppen es bis zum Gebiet `ziel` noch sind.

        Rueckwaerts-Breitensuche im Graphen der Gebiete, einmal je Ziel -
        die Karte aendert sich nicht.
        """
        hit = self._spruenge_merk.get(ziel)
        if hit is not None:
            return hit
        zurueck: dict[tuple, list] = {}
        for von, liste in self.kanten.items():
            for nach, _nr in liste:
                zurueck.setdefault(nach, []).append(von)
        weit = {ziel: 0}
        offen = deque([ziel])
        while offen:
            k = offen.popleft()
            for vor in zurueck.get(k, ()):
                if vor not in weit:
                    weit[vor] = weit[k] + 1
                    offen.append(vor)
        self._spruenge_merk[ziel] = weit
        return weit

    def naechste_treppe(self, ebene: int, pos, ziel_ebene: int, ziel_pos):
        """Welche Treppe als naechste zu nehmen ist, oder None.

        Unter allen Treppen, die auf einem kuerzesten Weg durch die Gebiete
        liegen, die mit dem kuerzesten Gang: zu Fuss bis zur Treppe plus
        Luftlinie von dort zum Ziel.

        Bis 0.34.0 war es die erste, die die Breitensuche fand - also die
        erste in Lesereihenfolge der Karte. Solange jedes Plateau eine
        Rampe hatte, war das dieselbe. Auf STAUBTAL 0.32.29 fuehren drei
        Aufzuege vom Sand auf das lange Plateau, und alle Gegner liefen zum
        westlichsten, auch wer direkt vor dem mittleren stand - 70 Kacheln
        Umweg, und oft mehr, als die Haengerwache abwartet.
        """
        start = (ebene, self.gebiet_bei(ebene, pos))
        ziel = (ziel_ebene, self.gebiet_bei(ziel_ebene, ziel_pos))
        if start[1] < 0 or ziel[1] < 0 or start == ziel:
            return None
        spruenge = self._spruenge_zu(ziel)
        noch = spruenge.get(start)
        if noch is None:
            return None
        tx, ty = self.kachel(pos)
        zx, zy = self.kachel(ziel_pos)
        beste, beste_kosten = None, None
        for nachbar, nr in self.kanten.get(start, ()):
            if spruenge.get(nachbar) != noch - 1:
                continue
            feld = self._feld(nr)
            hier = feld[ty * self.breite[ebene] + tx]
            if hier < 0:
                continue
            _e, sx, sy, _z = self.treppen[nr]
            kosten = hier + ((sx - zx) ** 2 + (sy - zy) ** 2) ** 0.5
            if beste_kosten is None or kosten < beste_kosten:
                beste, beste_kosten = nr, kosten
        return beste

    # ---- Auf derselben Ebene ------------------------------------------
    def gerade_frei(self, ebene: int, von, nach, radius: float = 8.0) -> bool:
        """Kommt man geradewegs hin, ohne Wand und ohne Loch dazwischen?

        Halbe Kachelschritte, und an jedem Punkt auch seitlich um den
        Radius versetzt - sonst schrammt der Gegner an einer Ecke entlang,
        die die Mittellinie gerade noch verfehlt.
        """
        d = nach - von
        laenge = d.length()
        if laenge < 1.0:
            return True
        quer = pygame.Vector2(-d.y, d.x) / laenge * radius
        schritte = int(laenge / (K.TILE * 0.5)) + 1
        b, h = self.breite[ebene], self.hoehe[ebene]
        frei = self.begehbar[ebene]
        # Mit Zahlen statt Vektoren (seit 0.34.75): dieselben Rechenschritte
        # (von + d * t, dann +/- quer), Komponente fuer Komponente - nur ohne
        # je Punkt drei neue Vektoren. Die Zombies fragen das jeden Schritt.
        T = K.TILE
        vx, vy = von[0], von[1]
        dx, dy = d.x, d.y
        qx, qy = quer.x, quer.y
        for i in range(1, schritte + 1):
            t = i / schritte
            px, py = vx + dx * t, vy + dy * t
            for x, y in ((px, py), (px + qx, py + qy), (px - qx, py - qy)):
                tx, ty = int(x // T), int(y // T)
                if not (0 <= tx < b and 0 <= ty < h) or not frei[ty * b + tx]:
                    return False
        return True

    def feld_zu(self, ebene: int, pos) -> tuple:
        """Abstandsfeld zu einer Stelle auf einer Ebene. Gemerkt.

        Alle Gegner, die denselben Spieler jagen, teilen sich ein Feld.
        Neu gerechnet wird nur, wenn der Spieler auf eine andere Kachel
        tritt - und davon hoechstens die letzten `_FELDER_ZIEL` gemerkt.
        Seit 0.34.57 ein `Feld`, das erst rechnet, wonach gefragt wird:
        vorher die ganze Ebene, gemessen 36 ms auf STAUBTAL je Feld.
        """
        tx, ty = self.kachel(pos)
        schluessel = (ebene, tx, ty)
        feld = self._zielfelder.get(schluessel)
        if feld is not None:
            return schluessel, feld
        # Hoechstens ein neues Feld je Bild. Laufen zwei Spieler im selben
        # Bild auf eine neue Kachel, kostete das sonst zweimal 9 ms am
        # Stueck - ein sichtbarer Ruckler. Wer in diesem Bild keins mehr
        # bekommt, nimmt das naechstgelegene, das es schon gibt: ein Feld
        # zu einer Kachel daneben fuehrt genauso gut in die Richtung.
        bild = getattr(self.welt, "bildnummer", 0)
        if bild == self._letztes_bild:
            naechstes = None
            for (e, x, y), f in self._zielfelder.items():
                if e != ebene:
                    continue
                abstand = abs(x - tx) + abs(y - ty)
                if naechstes is None or abstand < naechstes[0]:
                    naechstes = (abstand, (e, x, y), f)
            if naechstes is not None:
                return naechstes[1], naechstes[2]
        self._letztes_bild = bild
        b, h = self.breite[ebene], self.hoehe[ebene]
        start = ty * b + tx if 0 <= tx < b and 0 <= ty < h else -1
        weit = Feld(b * h, start, self._nachbarn(ebene), self.gebiet[ebene])
        if len(self._zielfelder) >= self._FELDER_ZIEL:
            self._zielfelder.pop(next(iter(self._zielfelder)))
        self._zielfelder[schluessel] = weit
        return schluessel, weit

    def schritt_ueber(self, ebene: int, feld: list, pos):
        """Wie `schritt_zu`, fuer ein beliebiges Feld. Gibt (Punkt, Rest)."""
        b, h = self.breite[ebene], self.hoehe[ebene]
        tx, ty = self.kachel(pos)
        if not (0 <= tx < b and 0 <= ty < h):
            return None, -1
        hier = feld[ty * b + tx]
        bestes, beste = None, hier if hier >= 0 else 1 << 30
        for dx, dy in _NACHBARN:
            nx, ny = tx + dx, ty + dy
            if not (0 <= nx < b and 0 <= ny < h):
                continue
            w = feld[ny * b + nx]
            if w < 0 or w >= beste:
                continue
            if dx and dy and (feld[ty * b + nx] < 0 or feld[ny * b + tx] < 0):
                continue
            bestes, beste = (nx, ny), w
        if bestes is None:
            return None, max(0, hier)
        return (pygame.Vector2((bestes[0] + 0.5) * K.TILE,
                               (bestes[1] + 0.5) * K.TILE), beste)

    def schritt_zu(self, nr: int, pos):
        """Wohin man von `pos` aus gehen muss, um zu Treppe `nr` zu kommen.

        Gibt (Punkt, Rest) zurueck: die Mitte der Nachbarkachel, die der
        Treppe am naechsten ist, und wie weit es von hier noch ist. Rest 0
        heisst: man steht drauf.
        """
        ebene, sx, sy, _ = self.treppen[nr]
        feld = self._feld(nr)
        b, h = self.breite[ebene], self.hoehe[ebene]
        tx, ty = self.kachel(pos)
        if not (0 <= tx < b and 0 <= ty < h):
            return None, -1
        hier = feld[ty * b + tx]
        if hier == 0:
            return pygame.Vector2((sx + 0.5) * K.TILE, (sy + 0.5) * K.TILE), 0
        bestes, beste = None, hier if hier >= 0 else 1 << 30
        for dx, dy in _NACHBARN:
            nx, ny = tx + dx, ty + dy
            if not (0 <= nx < b and 0 <= ny < h):
                continue
            w = feld[ny * b + nx]
            if w < 0 or w >= beste:
                continue
            if dx and dy and (feld[ty * b + nx] < 0 or feld[ny * b + tx] < 0):
                continue
            bestes, beste = (nx, ny), w
        if bestes is None:
            # Auf einer Kachel ohne Feld (etwa halb in einer Wand, oder ein
            # anderes Gebiet): geradewegs auf die Treppe zu, das Ausweichen
            # macht den Rest.
            return pygame.Vector2((sx + 0.5) * K.TILE, (sy + 0.5) * K.TILE), \
                max(0, hier)
        return (pygame.Vector2((bestes[0] + 0.5) * K.TILE,
                               (bestes[1] + 0.5) * K.TILE), beste)


class Fahrwegenetz(Wegenetz):
    """Das Wegenetz fuer Fahrzeuge (seit 0.34.95): nur Kacheln, um die
    herum `rand` Kacheln frei sind. Zu Fuss passt man durch jede Luecke
    einer Kachel; ein Panzerwagen blieb dort haengen (gemessen in SCHLACHT:
    er setzte eine halbe Minute lang vor und zurueck)."""

    def __init__(self, welt, rand: int = 1) -> None:
        self.rand = int(rand)
        super().__init__(welt)

    def _begehbar_anpassen(self) -> None:
        r = self.rand
        if r <= 0:
            return
        for nr, feld in enumerate(self.begehbar):
            b, h = self.breite[nr], self.hoehe[nr]
            # Erst je Zeile, dann je Spalte: frei nur, wo das ganze Quadrat
            # (2r+1)^2 frei ist - zweimal ein Streifen statt jedes Quadrat.
            zeilen = bytearray(b * h)
            for y in range(h):
                lauf = 0
                reihe = y * b
                for x in range(b):
                    lauf = lauf + 1 if feld[reihe + x] else 0
                    if lauf >= 2 * r + 1:
                        zeilen[reihe + x - r] = 1
            neu = bytearray(b * h)
            for x in range(b):
                lauf = 0
                for y in range(h):
                    lauf = lauf + 1 if zeilen[y * b + x] else 0
                    if lauf >= 2 * r + 1:
                        neu[(y - r) * b + x] = 1
            self.begehbar[nr] = neu

    def _rand_weite(self) -> int:
        return max(0, self.rand)

    def _frei_neu(self, ebene: int, tx: int, ty: int) -> bool:
        """Befahrbar, wo das ganze Quadrat (2r+1)^2 um die Kachel frei ist."""
        r = self.rand
        for dy in range(-r, r + 1):
            for dx in range(-r, r + 1):
                if not self._roh_frei(ebene, tx + dx, ty + dy):
                    return False
        return True

    def naechste_frei(self, ebene: int, pos, weit: int = 4):
        """Die Mitte der naechsten befahrbaren Kachel um `pos` (hoechstens
        `weit` Kacheln entfernt), oder None."""
        tx, ty = self.kachel(pos)
        if self._frei(ebene, tx, ty):
            return pygame.Vector2((tx + 0.5) * K.TILE, (ty + 0.5) * K.TILE)
        for r in range(1, weit + 1):
            beste, abstand = None, 1e18
            for dx in range(-r, r + 1):
                for dy in (-r, r) if abs(dx) < r else range(-r, r + 1):
                    if self._frei(ebene, tx + dx, ty + dy):
                        p = pygame.Vector2((tx + dx + 0.5) * K.TILE, (ty + dy + 0.5) * K.TILE)
                        d = p.distance_squared_to(pos)
                        if d < abstand:
                            beste, abstand = p, d
            if beste is not None:
                return beste
        return None

