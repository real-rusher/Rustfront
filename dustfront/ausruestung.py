"""Bauen, Fallen, Aufklaerung, Sanitasche und Munitionskiste (seit 0.34.69).

Aus dem Waffenpaket (`WAFFEN.md`, Abschnitte Bauen, Fallen, Aufklaerung,
Unterstuetzung). Gemeldet: "Das Ganze, was mit Bauen zu tun hat, schon mal
soweit fertig machen und Fallen auch fertig machen, aber erstmal nur fuer
den Testmodus". Darum stehen sie nur im Spawner des Testmodus
(testmodus.eintraege, Gruppen BAUEN, FALLEN, AUFKLAERUNG, HILFE) und gehen
nicht ueber das Netz - der Testmodus hat keine Gaeste.

Alles hier ist ein Wesen in `welt.wesen`, damit Kugeln, Granaten und der
EMP es finden. Wem es gehoert, sagt die Fraktion (`team0`, `team1` ...):
die eigenen Leute loesen nichts aus und werden nicht beschossen.

Was eine Figur sieht oder hoert, markiert sie (`markiert_rest`, die
Testmodus-Anzeige zeichnet eine Raute darueber). Gefragt werden nur
`welt.wesen` und `ki_unsichtbar` - nie der Beobachter (AGENTS.md).
"""
from __future__ import annotations

import math

import pygame

from . import config as K
from .entities import (RND, Brandflaeche, Geschoss, Wesen, schaden_an, wolke)

A = K.AUSRUESTUNG

# Wer fuer Fallen, Geschuetze und Aufklaerung kein Gegner ist.
_KEINE_ZIELE = ("geschoss", "neutral", "zivil", "falle")


def ist_gegner(ding, fraktion: str) -> bool:
    """Ist `ding` fuer jemanden mit `fraktion` ein Gegner, den man sieht?"""
    return (getattr(ding, "lebt", False) and getattr(ding, "trefferbar", False)
            and getattr(ding, "fraktion", "") not in _KEINE_ZIELE + (fraktion,)
            and not getattr(ding, "ki_unsichtbar", False)
            and not getattr(ding, "am_boden", False)
            and not getattr(ding, "ist_ausruestung", False))


def markieren(ding, fuer: str = "") -> None:
    """`fuer`: die Fraktion, die es jetzt weiss (seit 0.34.95). Im Gefecht
    sieht sie den Markierten auch im Nebel und auf der Karte."""
    ding.markiert_rest = max(getattr(ding, "markiert_rest", 0.0), A["markiert"])
    if fuer:
        ding.markiert_fuer = fuer


class Ausruestung(Wesen):
    """Was gebaut oder hingestellt wird. Steht, wird nicht geschoben."""

    schiebbar = False
    schiebt = True
    zaehlt_treffer = False
    treffer_art = "metall"
    ist_ausruestung = True
    # Der EMP schaltet Technik aus (entities.Granate.zuenden).
    technik = False
    emp_rest = 0.0

    def __init__(self, pos, ebene: int, fraktion: str, art: str) -> None:
        werte = A.get(art, {})
        self.max_leben = float(werte.get("leben", 1.0))
        super().__init__(pos, ebene)
        self.fraktion = fraktion
        self.art = art
        self.radius = float(werte.get("radius", 8.0))

    def emp_treffen(self, dauer: float) -> None:
        if self.technik:
            self.emp_rest = max(self.emp_rest, float(dauer))

    def schritt(self, dt: float) -> None:
        super().schritt(dt)
        self.tempo.update(0, 0)
        if self.emp_rest > 0.0:
            self.emp_rest = max(0.0, self.emp_rest - dt)
            if RND.random() < dt * 8:
                wolke(self.welt, self.pos, 1, 60, 0.25, (150, 220, 255), self.ebene, 1, "funke")


# ── Bauen ──────────────────────────────────────────────────────────────

class Sandsack(Ausruestung):
    """Ein Stueck Sandsackwand: haelt Kugeln auf (bis es zerfaellt),
    nicht aber, was durch niedrige Deckung geht. Mehrere nebeneinander
    sind eine Wand (sandsackwand)."""

    bild = "teil_sackwand"
    treffer_art = "organisch"

    def __init__(self, pos, ebene: int, fraktion: str, winkel: float = 0.0) -> None:
        super().__init__(pos, ebene, "neutral", "sandsack")
        self.winkel = float(winkel)

    def sterben(self, von=None) -> None:
        wolke(self.welt, self.pos, 14, 90, 0.6, K.C_SAND, self.ebene, 2, "staub")
        super().sterben(von)


def sandsackwand(pos, ebene: int, winkel: float) -> list:
    """Drei Stuecke quer zur Blickrichtung."""
    s = A["sandsack"]
    quer = pygame.Vector2(0, 1).rotate(winkel)
    mitte = (s["stuecke"] - 1) / 2.0
    return [Sandsack(pygame.Vector2(pos) + quer * (i - mitte) * s["abstand"], ebene, "neutral",
                     winkel) for i in range(s["stuecke"])]


class Stacheldraht(Ausruestung):
    """Ein Streifen Draht: wer hindurch will, kommt nur langsam voran und
    reisst sich auf. Kugeln gehen hindurch (`trefferbar` aus)."""

    bild = "stacheldraht"
    trefferbar = False
    schiebt = False

    def __init__(self, pos, ebene: int, fraktion: str, winkel: float = 0.0) -> None:
        super().__init__(pos, ebene, "neutral", "stacheldraht")
        self.winkel = float(winkel)

    def _drin(self, punkt, radius: float) -> bool:
        d = A["stacheldraht"]
        lok = (pygame.Vector2(punkt) - self.pos).rotate(-self.winkel)
        return abs(lok.x) <= d["laenge"] / 2 + radius and abs(lok.y) <= d["breite"] / 2 + radius

    def schritt(self, dt: float) -> None:
        super().schritt(dt)
        d = A["stacheldraht"]
        for a in self.welt.nahe(self.pos, d["laenge"], self.ebene):
            if (a is self or not a.lebt or getattr(a, "ist_ausruestung", False)
                    or getattr(a, "fraktion", "") == "geschoss" or getattr(a, "ist_fahrzeug", False)
                    or getattr(a, "flug", 0.0) > 0 or not self._drin(a.pos, a.radius)):
                continue
            # Langsam (Spieler.schritt bzw. KampfGegner.schritt lesen
            # `draht_rest`), und wer sich bewegt, blutet.
            a.draht_rest = 0.1
            if a.tempo.length() > 15.0:
                a.schaden(d["schaden"] * dt, None, None)


def _quer_am_zeiger(pos, zeiger, winkel: float, nah: float, weite: float):
    """(Mitte, Winkel quer zur Linie) fuer etwas, das man am Zeiger legt:
    zwischen `nah` und `weite` Pixel vor einem."""
    pos = pygame.Vector2(pos)
    weg = pygame.Vector2(zeiger) - pos if zeiger is not None else pygame.Vector2(0, 0)
    if weg.length_squared() < 1.0:
        weg = pygame.Vector2(1, 0).rotate(winkel)
    richtung = weg.normalize()
    mitte = pos + richtung * max(nah, min(weite, weg.length()))
    return mitte, math.degrees(math.atan2(richtung.y, richtung.x)) + 90.0


def stacheldraht_lage(pos, zeiger, winkel: float = 0.0):
    """(Mitte, Winkel) des Drahts am Zeiger - ohne zu pruefen, ob er passt
    (fuer die Vorschau, werkzeug.py)."""
    d = A["stacheldraht"]
    return _quer_am_zeiger(pos, zeiger, winkel, d["nah"], d["weite"])


def stolperdraht_lage(pos, zeiger, winkel: float = 0.0):
    """(Mitte, Winkel der Sprengfalle) eines Stolperdrahts am Zeiger (seit
    0.34.202). Der Draht der Falle liegt um 90 Grad zu ihrem Winkel gedreht
    (Sprengfalle.draht_enden) - also ist ihr Winkel die Linie zum Zeiger."""
    s = A["sprengfalle"]
    mitte, quer = _quer_am_zeiger(pos, zeiger, winkel, s["draht_nah"], s["draht_weite"])
    return mitte, quer - 90.0


def stolperdraht_platz(welt, pos, ebene: int, zeiger, winkel: float = 0.0, dazu=()):
    """Wo ein Stolperdraht hinkommt (seit 0.34.202): wie beim Stacheldraht am
    Zeiger, quer zur Linie dorthin. (Mitte, Winkel) oder None: Wand oder Loch
    unter dem Draht, keine Sicht, oder es steht schon jemand darauf."""
    pos = pygame.Vector2(pos)
    mitte, w = stolperdraht_lage(pos, zeiger, winkel)
    probe = Sprengfalle(mitte, ebene, "neutral", w, "draht")
    p0, p1 = probe.draht_enden()
    for t in (0.0, 0.25, 0.5, 0.75, 1.0):
        if not welt.frei(p0 + (p1 - p0) * t, 3.0, ebene, True):
            return None
    if not welt.sicht_frei(pos, mitte, ebene):
        return None
    for a in welt.nahe(mitte, A["sprengfalle"]["draht"], ebene) + list(dazu):
        if (not getattr(a, "lebt", False) or getattr(a, "ist_ausruestung", False)
                or getattr(a, "fraktion", "") == "geschoss"):
            continue
        if probe._beruehrt(a):
            return None
    return mitte, w


def stacheldraht_platz(welt, pos, ebene: int, zeiger, winkel: float = 0.0, dazu=()):
    """Wo ein Draht hinkommt, den man von `pos` aus legt (seit 0.34.201): am
    Zeiger, hoechstens `weite` und mindestens `nah` Pixel weit, quer zur Linie
    dorthin - eine Sperre vor einem, nicht ein Streifen unter einem. (Mitte,
    Winkel) oder None, wenn dort kein Platz ist: Wand, Loch, keine Sicht, oder
    es steht jemand darin."""
    d = A["stacheldraht"]
    pos = pygame.Vector2(pos)
    mitte, quer_winkel = stacheldraht_lage(pos, zeiger, winkel)
    quer = pygame.Vector2(1, 0).rotate(quer_winkel)
    for t in (-0.5, -0.25, 0.0, 0.25, 0.5):
        if not welt.frei(mitte + quer * (d["laenge"] * t), 3.0, ebene, True):
            return None
    if not welt.sicht_frei(pos, mitte, ebene):
        return None
    probe = Stacheldraht(mitte, ebene, "neutral", quer_winkel)
    for a in welt.nahe(mitte, d["laenge"], ebene) + list(dazu):
        if (not getattr(a, "lebt", False) or getattr(a, "ist_ausruestung", False)
                or getattr(a, "fraktion", "") == "geschoss"):
            continue
        if probe._drin(a.pos, getattr(a, "radius", 8.0) + 2.0):
            return None
    return mitte, quer_winkel


def werkzeug_lage(welt, art: str, pos, ebene: int, zeiger, winkel: float = 0.0, dazu=()) -> tuple:
    """(Mitte, Winkel, passt) einer Faehigkeit, die man von `pos` aus legt
    (seit 0.34.264). Die Vorschau (werkzeug.py) und das Hinlegen
    (klassen.faehigkeit_nutzen) fragen beide hier: was man sieht, kommt auch
    genau dort hin. Drahtsperren liegen am Zeiger, alles andere `vorn` Pixel
    vor den Fuessen in Richtung Zeiger. `dazu`: wer im Weg stehen kann, ohne
    in der Welt zu sein (beim Gast, WerkzeugTeil._werkzeug_im_weg)."""
    pos = pygame.Vector2(pos)
    if art in ("stacheldraht", "stolperdraht"):
        lage, platz = ((stacheldraht_lage, stacheldraht_platz) if art == "stacheldraht"
                       else (stolperdraht_lage, stolperdraht_platz))
        mitte, w = lage(pos, zeiger, winkel)
        return mitte, w, platz(welt, pos, ebene, zeiger, winkel, dazu) is not None
    mitte, quer = _quer_am_zeiger(pos, zeiger, winkel, A["vorn"], A["vorn"])
    w = quer - 90.0
    if art == "drohne":
        return pos, w, True                   # sie kreist um einen selbst, hoch ueber allem
    stellen = [d.pos for d in sandsackwand(mitte, ebene, w)] if art == "sandsackwand" else [mitte]
    passt = (all(welt.frei(p, A["vorn_rand"], ebene, True) for p in stellen)
             and welt.sicht_frei(pos, mitte, ebene))
    return mitte, w, passt


# ── Fallen ─────────────────────────────────────────────────────────────

class Sprengfalle(Ausruestung):
    """Eine versteckte Ladung mit Ausloeser: Druckplatte im Boden (eine
    Tellermine) oder ein Stolperdraht zwischen zwei Pfloecken. Aus der Naehe
    zu sehen (`sehen`, beim Draht vom ganzen Draht aus), frisch gelegt eine
    Weile fuer alle (`zeigen`), ein Schlag mit dem Brecheisen entschaerft sie
    (Spieler.schlagen fragt `entschaerfen`). Wer den Ausloeser spuert, hat
    einen Augenblick zum Wegspringen - die Falle blinkt dann rot."""

    trefferbar = False
    schiebt = False
    # Kein runder Schatten (seit 0.34.202): er lag auch unter der versteckten
    # Falle und verriet sie - und flach im Boden wirft sie keinen.
    schatten = False

    def __init__(self, pos, ebene: int, fraktion: str, winkel: float = 0.0,
                 ausloeser: str = "platte") -> None:
        super().__init__(pos, ebene, fraktion, "sprengfalle")
        self.winkel = float(winkel)
        self.ausloeser = ausloeser
        self._bild = "sprengfalle_draht" if ausloeser == "draht" else "sprengfalle_platte"
        self.bild = None
        self.zuendet = -1.0          # >= 0: so lange noch bis zum Knall
        self.entschaerft = False
        # Wer sie selbst legt, sieht sie eine Weile (klassen.faehigkeit_nutzen
        # setzt `zeigen`); aus dem Spawner liegt sie gleich versteckt.
        self.zeigen_rest = 0.0

    def draht_enden(self):
        h = pygame.Vector2(A["sprengfalle"]["draht"] / 2, 0).rotate(self.winkel + 90)
        return self.pos - h, self.pos + h

    def abstand(self, punkt) -> float:
        """Wie weit `punkt` vom Ausloeser ist: bei der Platte von ihrer
        Mitte, beim Draht vom naechsten Punkt des Drahts."""
        punkt = pygame.Vector2(punkt)
        if self.ausloeser == "draht":
            p0, p1 = self.draht_enden()
            weg = p1 - p0
            t = max(0.0, min(1.0, (punkt - p0).dot(weg) / max(1.0, weg.length_squared())))
            return (p0 + weg * t).distance_to(punkt)
        return punkt.distance_to(self.pos)

    def _beruehrt(self, a) -> bool:
        s = A["sprengfalle"]
        if self.ausloeser == "draht":
            return self.abstand(a.pos) <= a.radius + 2.0
        return a.pos.distance_to(self.pos) <= s["radius"] + a.radius

    def entschaerfen(self) -> None:
        if self.zuendet < 0.0 and not self.entschaerft:
            self.entschaerft = True
            self.lebt = False
            wolke(self.welt, self.pos, 6, 80, 0.3, (200, 200, 190), self.ebene, 1, "funke")
            self.welt.klang("aufheben", 0.6, self.pos, self.ebene)

    def gesehen(self) -> bool:
        """Steht eine Figur nahe genug, um sie zu entdecken? Beim Draht zaehlt
        der ganze Draht (seit 0.34.202; vorher nur die Ladung an seiner Mitte -
        wer an ein Ende kam, sah nichts und lief hinein)."""
        s = A["sprengfalle"]
        weit = s["sehen"] + (s["draht"] / 2.0 if self.ausloeser == "draht" else 0.0)
        return any(hasattr(a, "medkits") and a.lebt and self.abstand(a.pos) <= s["sehen"]
                   for a in self.welt.nahe(self.pos, weit, self.ebene))

    def schritt(self, dt: float) -> None:
        super().schritt(dt)
        s = A["sprengfalle"]
        # Versteckt: zu sehen nur aus der Naehe (und im Testmodus in INFO),
        # frisch gelegt eine Weile fuer alle. Scharf blinkt sie.
        self.zeigen_rest = max(0.0, self.zeigen_rest - dt)
        if self.zuendet >= 0.0:
            self.bild = self._bild + ("_scharf" if int(self.zuendet / s["blinken"]) % 2 == 0 else "")
        else:
            self.bild = self._bild if self.zeigen_rest > 0.0 or self.gesehen() else None
        if self.zuendet >= 0.0:
            self.zuendet -= dt
            if self.zuendet <= 0.0:
                self._knall()
            return
        for a in self.welt.nahe(self.pos, s["draht"], self.ebene):
            if a is self or not ist_gegner(a, self.fraktion) or getattr(a, "flug", 0.0) > 0:
                continue
            if self._beruehrt(a):
                self.zuendet = s["verzoegerung"]
                self.welt.klang("falle_klick", 0.9, self.pos, self.ebene)
                return

    def _knall(self) -> None:
        s = A["sprengfalle"]
        w = self.welt
        self.lebt = False
        r = s["spreng_radius"]
        for ziel in list(w.nahe(self.pos, r + 30, self.ebene)):
            if not ziel.lebt or ziel is self or getattr(ziel, "fraktion", "") == "geschoss":
                continue
            ab = ziel.pos - self.pos
            weit = ab.length()
            if weit > r + ziel.radius:
                continue
            anteil = (1.0 - 0.75 * min(1.0, weit / r)) * w.deckung_anteil(self.pos, ziel.pos,
                                                                           self.ebene)
            schub = ab.normalize() * 320 * anteil if weit > 0.01 else None
            schaden_an(ziel, s["schaden"] * anteil, schub, None, "spreng", self.pos)
        w.explosion(self.pos, self.ebene, r, "spreng")


class Kanister(Ausruestung):
    """Ein Benzinkanister: ein Treffer genuegt, dann ein Feuerball und eine
    brennende Flaeche, ohne Qualm darueber (Waffenpaket)."""

    bild = "kanister"

    def __init__(self, pos, ebene: int, fraktion: str, winkel: float = 0.0) -> None:
        super().__init__(pos, ebene, "neutral", "kanister")
        self.winkel = float(winkel)

    def sterben(self, von=None) -> None:
        super().sterben(von)
        k = A["kanister"]
        w = self.welt
        r = k["brand_radius"]
        for ziel in list(w.nahe(self.pos, r + 20, self.ebene)):
            if ziel is self or not ziel.lebt or getattr(ziel, "fraktion", "") == "geschoss":
                continue
            weit = ziel.pos.distance_to(self.pos)
            if weit <= r + ziel.radius:
                schaden_an(ziel, k["schaden"] * (1.0 - 0.6 * min(1.0, weit / r)), None, von,
                           "feuer", self.pos)
        w.feuer.append(Brandflaeche(self.pos, self.ebene, radius=r, von=von))
        w.explosion(self.pos, self.ebene, r, "feuer")     # samt Lichtblitz


class Geschuetz(Ausruestung):
    """Die Selbstschussanlage: dreht sich zum naechsten Gegner, den sie
    sieht, und schiesst. Ein EMP legt sie still, Schaden zerstoert sie."""

    bild = "geschuetz_oben"
    technik = True
    # Bots beschiessen sie wie einen Gegner (seit 0.34.201, gemeldet: "Bots
    # koennen bei der Selbstschussanlage gar nichts machen").
    bot_ziel = True

    def __init__(self, pos, ebene: int, fraktion: str, winkel: float = 0.0) -> None:
        super().__init__(pos, ebene, fraktion, "geschuetz")
        self.winkel = float(winkel)
        self.grund_winkel = float(winkel)         # die Mitte ihres Bogens
        # Die Seite (wie beim Funkmast): fuer Kapseln und die Liste der Bot-Ziele.
        self.team = int(fraktion[4:]) if str(fraktion).startswith("team") and fraktion[4:].isdigit() else -1
        self._gemeldet = False
        self.takt = 0.0
        self.magazin = A["geschuetz"]["magazin"]
        self.nachlade_rest = 0.0
        self.ziel = None
        self._suche_rest = 0.0
        self._daten = dict(schaden=A["geschuetz"]["schaden"], tempo=A["geschuetz"]["tempo"],
                           reichweite=A["geschuetz"]["reichweite"], geschosse=1,
                           kamera=0.3)

    def im_bogen(self, punkt) -> bool:
        """Liegt `punkt` in ihrem Bogen (seit 0.34.201)?"""
        d = pygame.Vector2(punkt) - self.pos
        if d.length_squared() < 1.0:
            return True
        ab = (math.degrees(math.atan2(d.y, d.x)) - self.grund_winkel + 180) % 360 - 180
        return abs(ab) <= A["geschuetz"]["bogen"] / 2.0

    def _suchen(self) -> None:
        g = A["geschuetz"]
        bestes, weite = None, g["reichweite"]
        for a in self.welt.nahe(self.pos, g["reichweite"], self.ebene):
            if a is self or not ist_gegner(a, self.fraktion):
                continue
            if not self.im_bogen(a.pos):
                continue
            d = a.pos.distance_to(self.pos)
            if d < weite and self.welt.sicht_frei(self.pos, a.pos, self.ebene):
                bestes, weite = a, d
        self.ziel = bestes

    def schritt(self, dt: float) -> None:
        super().schritt(dt)
        g = A["geschuetz"]
        if not self._gemeldet and self.welt is not None:
            # In die Liste der Ziele, die Bots sehen (bots._roh_kandidaten).
            ziele = self.welt.__dict__.setdefault("bot_ziele", [])
            ziele[:] = [w for w in ziele if w.lebt]
            ziele.append(self)
            self._gemeldet = True
        self.takt = max(0.0, self.takt - dt)
        if self.nachlade_rest > 0.0:
            self.nachlade_rest -= dt
            if self.nachlade_rest <= 0.0:
                self.magazin = g["magazin"]
        if self.emp_rest > 0.0:
            return
        self._suche_rest -= dt
        if self._suche_rest <= 0.0:
            self._suche_rest = 0.2
            self._suchen()
        z = self.ziel
        if z is None or not z.lebt or not self.im_bogen(z.pos):
            return
        d = z.pos - self.pos
        soll = math.degrees(math.atan2(d.y, d.x))
        ab = (soll - self.winkel + 180) % 360 - 180
        schritt = g["dreh"] * dt
        self.winkel += max(-schritt, min(schritt, ab))
        if abs(ab) <= g["kegel"] and self.takt <= 0.0 and self.nachlade_rest <= 0.0:
            self.takt = g["takt"]
            self.magazin -= 1
            if self.magazin <= 0:
                self.nachlade_rest = g["nachladen"]
            muendung = self.pos + pygame.Vector2(12, 0).rotate(self.winkel)
            a = self.winkel + RND.uniform(-g["streuung"], g["streuung"])
            geschoss = Geschoss(muendung, a, self._daten, self.ebene, self, "geschuetz")
            self.welt.dazu(geschoss)
            self.welt.schussknall(muendung, self.winkel, self.ebene, "lmg", None)


# ── Aufklaerung ────────────────────────────────────────────────────────

class Drohne(Ausruestung):
    """Die Spaehdrohne: kreist ueber einem Punkt und markiert jeden
    Gegner, den sie sieht. Ein EMP holt sie herunter."""

    technik = True
    schiebt = False
    # Ihr Schatten kommt aus render.hoch_oben_zeichnen. Bis 0.34.234 malte der
    # Gastgeber darunter noch einen zweiten, wie unter einer Figur am Boden.
    schatten = False

    def __init__(self, pos, ebene: int, fraktion: str, winkel: float = 0.0) -> None:
        super().__init__(pos, ebene, fraktion, "drohne")
        self.mitte = pygame.Vector2(pos)
        self.phase = math.radians(winkel)
        self.bild = "teil_drohne_a"
        self._takt = 0.0
        # Sie startet, wo sie hingestellt wird, und fliegt in einer Spirale
        # hinaus auf ihren Kreis (seit 0.34.95: der Kreis ist weit, sie
        # sprang sonst gleich 230 px weg).
        self.kreis_jetzt = 0.0

    def emp_treffen(self, dauer: float) -> None:
        # Sie faellt herunter (Waffenpaket: "die Drohne sinkt zu Boden").
        self.schaden(self.leben + 1.0, None, None)

    # Sie fliegt hoch ueber allem (seit 0.34.96, gemeldet: "die Drohne ist
    # unter Waenden"): gezeichnet in einer eigenen Schicht ganz oben
    # (Gefecht._drohnen_zeichnen), nicht mit ihrer Ebene.
    hoch_oben = True

    def schritt(self, dt: float) -> None:
        super().schritt(dt)
        d = A["drohne"]
        # Seit 0.34.96 kreist sie um den, der sie gestartet hat, und geht
        # mit ihm zu Boden: stirbt er, stuerzt sie ab.
        besitzer = getattr(self, "besitzer", None)
        if besitzer is not None:
            if not besitzer.lebt or getattr(besitzer, "am_boden", False):
                self.schaden(self.leben + 1.0, None, None)
                return
            self.mitte.update(besitzer.pos)
            self.ebene = besitzer.ebene
        self.phase += d["tempo"] * dt
        self.kreis_jetzt = min(d["kreis"], self.kreis_jetzt + d["hinaus"] * dt)
        neu = self.mitte + pygame.Vector2(self.kreis_jetzt, 0).rotate(math.degrees(self.phase))
        self.winkel = math.degrees(self.phase) + 90
        self.pos.update(neu)
        self._takt += dt
        self.bild = "teil_drohne_a" if int(self._takt * 20) % 2 else "teil_drohne_b"
        if int((self._takt - dt) / 0.5) != int(self._takt / 0.5):
            self.welt.klang("drohne", 0.25, self.pos, self.ebene)
        # Nicht in jedem Schritt (seit 0.34.95): der Blick ist weit, die
        # Markierung haelt laenger als der Takt.
        self._such_rest = getattr(self, "_such_rest", 0.0) - dt
        if self._such_rest > 0.0:
            return
        self._such_rest = d["such_takt"]
        for a in self.welt.nahe(self.pos, d["sicht"], self.ebene):
            if (a is not self and ist_gegner(a, self.fraktion)
                    and a.pos.distance_to(self.pos) <= d["sicht"]):
                markieren(a, self.fraktion)

    def sterben(self, von=None) -> None:
        wolke(self.welt, self.pos, 10, 120, 0.4, (255, 220, 150), self.ebene, 1, "funke")
        super().sterben(von)


class Horchposten(Ausruestung):
    """Hoert durch Waende: wer sich in seinem Umkreis bewegt, wird alle
    `takt` Sekunden markiert. Wer stillsteht, bleibt unentdeckt."""

    bild = "teil_horcher_k"
    technik = True

    def __init__(self, pos, ebene: int, fraktion: str, winkel: float = 0.0) -> None:
        super().__init__(pos, ebene, fraktion, "horchposten")
        self.winkel = float(winkel)
        self._takt = 0.0
        self.welle = 0.0             # fuer den Ring, der vom Posten ausgeht

    def schritt(self, dt: float) -> None:
        super().schritt(dt)
        h = A["horchposten"]
        self.welle = max(0.0, self.welle - dt)
        if self.emp_rest > 0.0:
            return
        self._takt -= dt
        if self._takt > 0.0:
            return
        self._takt = h["takt"]
        self.welle = 0.6
        self.welt.klang("horchposten", 0.3, self.pos, self.ebene)
        for a in self.welt.nahe(self.pos, h["weite"], self.ebene):
            if (a is not self and ist_gegner(a, self.fraktion)
                    and a.pos.distance_to(self.pos) <= h["weite"]
                    and a.tempo.length() > h["bewegt"]):
                markieren(a, self.fraktion)


# ── Hilfe ──────────────────────────────────────────────────────────────

class Sanitasche(Ausruestung):
    """Eine hingeworfene Sanitasche: wer verwundet daneben steht, wird
    ueber `dauer` Sekunden um `heilt` geheilt, bis die Ladungen alle sind."""

    bild = "sanitasche"
    schatten_radius = 8.0         # die Tasche selbst - `radius` ist, wie weit sie heilt (seit 0.34.235)
    trefferbar = False
    schiebt = False

    def __init__(self, pos, ebene: int, fraktion: str, winkel: float = 0.0) -> None:
        super().__init__(pos, ebene, fraktion, "sanitasche")
        self.winkel = float(winkel)
        self.ladungen = A["sanitasche"]["ladungen"]
        self._heilt: dict = {}       # id(Figur) -> [Figur, Rest]

    def schritt(self, dt: float) -> None:
        super().schritt(dt)
        s = A["sanitasche"]
        for a in self.welt.nahe(self.pos, s["radius"] + 10, self.ebene):
            if (id(a) in self._heilt or self.ladungen <= 0 or not hasattr(a, "medkits")
                    or not a.lebt or a.leben >= a.max_leben
                    or a.pos.distance_to(self.pos) > s["radius"]):
                continue
            self.ladungen -= 1
            self._heilt[id(a)] = [a, s["dauer"]]
            self.welt.klang("medkit", 0.6, self.pos, self.ebene)
        for schluessel, (a, rest) in list(self._heilt.items()):
            if not a.lebt or rest <= 0.0:
                del self._heilt[schluessel]
                continue
            a.leben = min(a.max_leben, a.leben + s["heilt"] / s["dauer"] * dt)
            self._heilt[schluessel][1] = rest - dt
        if self.ladungen <= 0 and not self._heilt:
            self.lebt = False


class Munitionskiste(Ausruestung):
    """Eine hingestellte Munitionskiste: wer daran vorbeigeht, bekommt
    seine Waffen voll - jeder hoechstens alle `pause` Sekunden, bis die
    Ladungen alle sind."""

    bild = "munikiste"
    schatten_radius = 10.0        # die Kiste selbst, nicht ihre Reichweite (seit 0.34.235)

    def __init__(self, pos, ebene: int, fraktion: str, winkel: float = 0.0) -> None:
        super().__init__(pos, ebene, "neutral", "munitionskiste")
        self.winkel = float(winkel)
        self.ladungen = A["munitionskiste"]["ladungen"]
        self._zuletzt: dict = {}
        self.max_leben = self.leben = 200.0

    def schritt(self, dt: float) -> None:
        super().schritt(dt)
        m = A["munitionskiste"]
        jetzt = self.welt.zeit
        for a in self.welt.nahe(self.pos, m["radius"] + 10, self.ebene):
            if (not hasattr(a, "magazin") or not a.lebt or a is self
                    or a.pos.distance_to(self.pos) > m["radius"]
                    or jetzt - self._zuletzt.get(id(a), -1e9) < m["pause"]):
                continue
            voll = False
            for name in getattr(a, "waffen", ()):
                d = K.WAFFEN.get(name, {})
                if d.get("magazin") and a.magazin.get(name, 0) < d["magazin"]:
                    a.magazin[name] = d["magazin"]
                    voll = True
            if voll:
                self._zuletzt[id(a)] = jetzt
                self.ladungen -= 1
                self.welt.klang("aufheben", 0.7, self.pos, self.ebene)
                self.welt.aufschrift(self.pos, self.ebene, "MUNITION")
        if self.ladungen <= 0:
            self.lebt = False


# Was der Spawner setzen kann: Name -> (Klasse, Gruppe).
ARTEN = {
    "SANDSACKWAND": (None, "BAUEN"),
    "STACHELDRAHT": (Stacheldraht, "BAUEN"),
    "SPRENGFALLE (PLATTE)": (Sprengfalle, "FALLEN"),
    "SPRENGFALLE (DRAHT)": (Sprengfalle, "FALLEN"),
    "SELBSTSCHUSSANLAGE": (Geschuetz, "FALLEN"),
    "BENZINKANISTER": (Kanister, "FALLEN"),
    "SPÄHDROHNE": (Drohne, "AUFKLÄRUNG"),
    "HORCHPOSTEN": (Horchposten, "AUFKLÄRUNG"),
    "SANITASCHE": (Sanitasche, "HILFE"),
    "MUNITIONSKISTE (STEHT)": (Munitionskiste, "HILFE"),
}


def bauen(name: str, pos, ebene: int, fraktion: str, winkel: float) -> list:
    """Die Dinge fuer einen Spawner-Eintrag."""
    if name == "SANDSACKWAND":
        return sandsackwand(pos, ebene, winkel)
    klasse = ARTEN[name][0]
    if klasse is Sprengfalle:
        return [Sprengfalle(pos, ebene, fraktion, winkel,
                            "draht" if "DRAHT" in name else "platte")]
    return [klasse(pos, ebene, fraktion, winkel)]
