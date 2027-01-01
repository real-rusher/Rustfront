"""
DUSTFRONT - Zwischensequenzen: Buehne, Regie und Abspieler (seit 0.34.225)
=========================================================================

Gewuenscht: "Zwischensequenzen waeren wichtig. Mach da extrem viele."

Vier Teile:

* **Buehne** - eine eigene kleine Welt, in der die Szene spielt: der Testmodus
  ohne Leitung, ohne Anzeige und ohne Tastatur. Alles, was es im Spiel gibt
  (Figuren, Bots, Fahrzeuge, Kapseln, Feuer), gibt es damit auch in jeder Szene,
  und nichts davon beruehrt die laufende Runde.
* **Regie** - was eine Szene schreiben kann: Figuren setzen und laufen lassen,
  Kamera fahren, Text einblenden, knallen lassen.
* **SZENEN** - das Verzeichnis. Eine Szene ist eine Funktion mit `@szene(...)`
  davor, die mit `yield sekunden` wartet (sequenz_szenen.py und Nachbarn).
* **Abspieler** - spielt eine oder mehrere Szenen hintereinander, mit Balken
  oben und unten, Blende und Ueberspringen. Er ist keine Szene der App, damit
  ihn auch das Gefecht benutzen kann, das dabei weiterlaufen muss (Leitung).
  `Kino` ist die Huelle fuer die Menues.

Reine Anzeige: eine Szene rechnet nichts, was in einer Runde zaehlt, und geht
nicht ueber das Netz. Uebers Netz geht nur, wie lange der Gastgeber noch wartet
(sequenz_teil.py).
"""

from __future__ import annotations

import math
import random

import pygame

from . import config as K
from . import effekte
from .core import Szene
from .font import SCHRIFT
from .render import Kamera
from .testmodus import Testmodus

V = pygame.Vector2


def daten() -> dict:
    return K.SEQUENZ


def weich(t: float) -> float:
    """Sanft los und sanft an."""
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)


def _gerade(t: float) -> float:
    return max(0.0, min(1.0, t))


def _an(t: float) -> float:
    """Schnell los, sanft an."""
    t = max(0.0, min(1.0, t))
    return 1.0 - (1.0 - t) ** 3


KURVEN = {"weich": weich, "gerade": _gerade, "an": _an}


# ══════════════════════════════════════════════════════════════════
# Das Verzeichnis
# ══════════════════════════════════════════════════════════════════

SZENEN: dict = {}

# Die Reiter der Seite KINO, in dieser Folge.
GRUPPEN = (
    ("vorspann", "VORSPANN"),
    ("spielart", "SPIELARTEN"),
    ("karte", "KARTEN"),
    ("sieg", "SIEG"),
    ("niederlage", "NIEDERLAGE"),
    ("remis", "UNENTSCHIEDEN"),
    ("podest", "PODEST"),
    ("ereignis", "EREIGNISSE"),
    ("postkarte", "POSTKARTEN"),
)


class SzenenDaten:
    __slots__ = ("kennung", "gruppe", "name", "text", "karte", "tun", "dauer", "fuer", "wege")

    def __init__(self, kennung, gruppe, name, text, karte, tun, dauer, fuer, wege=False) -> None:
        self.kennung, self.gruppe, self.name, self.text = kennung, gruppe, name, text
        self.karte, self.tun, self.dauer, self.fuer = karte, tun, dauer, fuer
        self.wege = wege


def szene(kennung: str, gruppe: str, name: str, text: str = "", karte: str = "staubtal_offen",
          dauer: float = 8.0, fuer: str = "", wege: bool = False):
    """Traegt eine Szene ein. `karte` leer: die Karte der Runde (oder eine
    Vorgabe). `dauer` ist die gewollte Laenge in Sekunden - sie steht im KINO,
    und ein Test vergleicht sie mit der gespielten. `fuer`: Spielart oder Karte,
    zu der die Szene gehoert. `wege` (seit 0.34.250): in ihr sucht jemand einen
    Weg - Zombies, Bots, eine Kapsel ihren Platz. Das Netz entsteht dann hinter
    dem schwarzen Bild am Anfang statt mitten in der Szene."""
    def merken(tun):
        assert kennung not in SZENEN, kennung
        SZENEN[kennung] = SzenenDaten(kennung, gruppe, name, text, karte, tun, dauer, fuer, wege)
        return tun
    return merken


def laden() -> dict:
    """Alle Szenen eintragen (einmal). Erst hier, damit das Verzeichnis nicht
    beim Start des Spiels gebaut wird."""
    from . import sequenz_ende, sequenz_karten, sequenz_postkarten, sequenz_szenen  # noqa: F401
    return SZENEN


def der_gruppe(gruppe: str) -> list:
    return [s for s in laden().values() if s.gruppe == gruppe]


# ══════════════════════════════════════════════════════════════════
# Die Buehne
# ══════════════════════════════════════════════════════════════════

class StillerWirt:
    """Ein Gastgeber ohne Steckdose: die Buehne hat keine Gaeste."""

    def __init__(self) -> None:
        self.leitungen: dict = {}
        self.nur_lokal = True
        self.port = 0
        self.code = ""
        self.adresse = ""
        self.tunnel = None

    def annehmen(self) -> None:
        pass

    def holen(self) -> list:
        return []

    def gegangen(self) -> list:
        return []

    def an_alle(self, *_a, **_k) -> None:
        pass

    def an_einen(self, *_a, **_k) -> None:
        pass

    def spuelen(self, *_a, **_k) -> None:
        pass

    def schliessen(self, *_a, **_k) -> None:
        pass

    def lan_setzen(self, an: bool) -> bool:
        return True

    def tunnel_setzen(self, *_a, **_k) -> None:
        pass


class RegieKamera(Kamera):
    """Steht genau dort, wo die Regie sie hinstellt - kein Nachlaufen, kein
    Blick zur Maus. Ruckeln und Kartenrand bleiben."""

    def __init__(self, ziel=(0, 0)) -> None:
        super().__init__(ziel)
        self.soll = V(ziel)

    def schritt(self, dt, ziel, blick, grenze, versatz=None, scope=False) -> None:
        self.vorher.update(self.pos)
        self.pos.update(self.soll)
        self._sperre = max(0.0, self._sperre - dt)
        self.ruckeln = max(0.0, self.ruckeln - K.RUCKELN["abbau"] * dt * max(1.0, self.ruckeln))
        r = self.ruckeln
        self.versatz.update(random.uniform(-r, r), random.uniform(-r, r))
        for achse, halb, gross in (("x", self.breite / 2, grenze[0]), ("y", self.hoehe / 2, grenze[1])):
            wert = getattr(self.pos, achse)
            setattr(self.pos, achse, gross / 2 if gross <= 2 * halb
                    else max(halb, min(gross - halb, wert)))
        self._nach_schritt.update(self.pos)

    def springen(self, ort) -> None:
        """Ein Schnitt: ohne Zwischenbild an die neue Stelle."""
        self.soll.update(ort)
        self.pos.update(ort)
        self.vorher.update(ort)
        self._nach_schritt.update(ort)


class Buehne(Testmodus):
    """Die Welt einer Szene. Kein Port, keine Anzeige, keine Eingabe."""

    funkbild_moeglich = False
    # Kein Wegenetz auf Vorrat (seit 0.34.250): Feld.bauen und Feld.kulisse
    # werfen es gleich wieder weg, und kaum eine Szene fragt danach - es war
    # der groesste Teil des Aufbaus, jedes Mal, wenn eine Szene beginnt.
    wege_beim_laden = False
    stumm = False
    fern_moeglich = False            # die Regie zoomt selbst (fernsicht.py ist fuers Mausrad)

    def __init__(self, app, karte: str) -> None:
        self.rollen: list = []
        self.tempo = 1.0
        self.ohne_marken = True          # keine Zielmarken unter fallenden Kapseln (absprung.py)
        super().__init__(app, karte=karte, zustand={
            "wie_runde": True, "sauber": True, "wiedereinstieg": False, "verwundete": False,
            "wellen_an": False, "beute_an": False, "bot_fliehen": False})
        # Nichts, was nach Anzeige aussieht: keine Balken, keine Aufschriften.
        self.renderer.balken_zeichnen = lambda *a, **k: None
        # Auch keine Warnringe (seit 0.34.228): der Zuschauer muss nicht ausweichen.
        self.renderer.ankuendigung = lambda *a, **k: None
        self.flug: list = []             # Raketen, Flieger, Blaetter (sequenz_flug.py)
        self._blitz_wann: dict = {}
        self.renderer.aufschriften_zeichnen = lambda *a, **k: None
        self.kamera = RegieKamera(self._geist.pos)
        self.kamera.anteil = self.app.opt.ruckel_anteil()

    def _wirt_oeffnen(self):
        return StillerWirt()

    def _alles_vorbauen(self) -> None:
        """Nichts (seit 0.34.243): eine Szene hat keine Minikarte, und Feld.bauen
        stellt die Karte noch um - das Wegenetz gaelte gleich nicht mehr."""

    @property
    def zeitfaktor(self) -> float:
        return self.tempo

    @property
    def pausiert(self) -> bool:
        return False

    # ── keine Hand am Spiel ─────────────────────────────────────────
    def _fliegen(self, dt: float) -> None:
        self._geist.pos.update(self.kamera.soll)
        self._geist.vorher.update(self.kamera.soll)
        self._geist.ziel = V(self.kamera.soll)

    def knoepfe_sammeln(self) -> None:
        pass

    def _zoom_begrenzen(self) -> None:
        pass

    def _hochaufloesend_an(self) -> bool:
        return False

    def melde(self, *_a, **_k) -> None:
        pass

    def _klang(self, name: str, lautstaerke: float = 1.0, pos=None, ebene: int | None = None) -> None:
        if not self.stumm:
            super()._klang(name, lautstaerke, pos, ebene)

    def ansagen(self, *_a, **_k) -> None:
        pass

    def _ruckeln(self, kraft: float, anlass: str = "", pos=None, ebene: int = 0, quelle=None) -> None:
        """Nach dem Abstand zur Bildmitte - ein Beobachter steht nirgends."""
        nah = 1.0
        if pos is not None:
            weite = V(pos).distance_to(self.kamera.pos) / max(0.5, self.kamera.zoom)
            nah = max(0.0, 1.0 - weite / 520.0)
        self.kamera.stossen(kraft * nah * 0.7)

    def _bots_steuern(self, dt: float) -> None:
        for rolle in self.rollen:
            rolle.steuern(dt)
        super()._bots_steuern(dt)

    def _bots(self):
        return [k for k in super()._bots() if k.hirn is not None]

    def schritt(self, dt: float) -> None:
        super().schritt(dt)
        for f in list(self.flug):
            f.schritt(dt * self.tempo)
            if not f.lebt and f in self.flug:
                self.flug.remove(f)
        # Wer unter Dauerfeuer steht, waere sonst sekundenlang weiss (seit
        # 0.34.228): je Wesen hoechstens alle `blitz_pause` Sekunden einer.
        jetzt, s = self._zeit, K.SEQUENZ
        for b in self.fahrzeuge:
            b.blitz = 0.0                # ein ganz weisser Panzer sieht nur kaputt aus
        for w in self.welt.wesen:
            if getattr(w, "blitz", 0.0) <= 0.0:
                continue
            if getattr(w, "radius", 0.0) > s["blitz_gross"]:
                w.blitz = 0.0            # auch ein Koloss wird keine weisse Scheibe
                continue
            seit = jetzt - self._blitz_wann.get(id(w), -9.0)
            if seit > s["blitz_pause"]:
                self._blitz_wann[id(w)] = jetzt
            elif seit > s["blitz_lang"]:
                w.blitz = 0.0

    # ── das Bild ────────────────────────────────────────────────────
    def _werfer_zeichnen_boden(self, flaeche, ebene, ecke) -> None:
        pass                             # keine roten Zielkreise

    def _raketen_zeichnen(self, ziel) -> None:
        super()._raketen_zeichnen(ziel)
        ecke = self.kamera.ecke
        for f in sorted(self.flug, key=lambda f: getattr(f, "hoch", 0.0)):
            f.zeichnen(ziel, ecke)

    def zeichnen(self, ziel, alpha: float) -> None:
        misch = self.welt_anteil(alpha)
        self.kamera.alpha = alpha
        self.renderer.vignette_an = False
        if abs(self.kamera.zoom - 1.0) < 0.004:
            self._welt_bild(ziel, misch)
        else:
            self._zoom_zeichnen(ziel, misch)
        self._haende_zeichnen(ziel)
        self._abschleppseile_zeichnen(ziel)

    def abbauen(self) -> None:
        self.rollen = []
        self.verlassen()


# ══════════════════════════════════════════════════════════════════
# Rollen
# ══════════════════════════════════════════════════════════════════

def _drehen(ist: float, soll: float, hoechst: float) -> float:
    weg = (soll - ist + 180.0) % 360.0 - 180.0
    return ist + max(-hoechst, min(hoechst, weg))


class Rolle:
    """Eine Figur, die tut, was die Regie sagt - mit den Beinen, der Waffe und
    den Klaengen des Spiels."""

    def __init__(self, regie, k) -> None:
        self.regie, self.k = regie, k
        self.weg: list = []
        self.gang = 1.0
        self.blick = None            # Vektor, Rolle oder None (in Laufrichtung)
        self.blick_winkel = float(k.winkel)
        self.dreh = 420.0            # Grad je Sekunde
        self._feuer = 0.0
        self.knoepfe: list = []
        self.haelt = False           # haelt den Abzug, bis ruhe()
        self.pendel = 0.0            # schaut sich um: so viele Grad
        self._phase = regie.rnd.uniform(0, 6.0)

    @property
    def pos(self) -> V:
        return self.k.pos

    @property
    def da(self) -> bool:
        return not self.weg

    def gehe(self, *orte, gang: float = 1.0) -> "Rolle":
        self.weg = [V(o) for o in orte]
        self.gang = gang
        return self

    def halt(self) -> "Rolle":
        self.weg = []
        return self

    def schau(self, was) -> "Rolle":
        self.blick = V(was) if isinstance(was, (tuple, V)) else was
        return self

    def feuer(self, sek: float = 0.4) -> "Rolle":
        self._feuer = sek
        return self

    def ruhe(self) -> "Rolle":
        self._feuer = 0.0
        self.haelt = False
        return self

    def druecke(self, knopf: str) -> "Rolle":
        self.knoepfe.append(knopf)
        return self

    def ab(self) -> None:
        """Weg, ohne Fleck (eingestiegen, um die Ecke)."""
        self.regie.b.loeschen(self.k)
        if self in self.regie.b.rollen:
            self.regie.b.rollen.remove(self)

    def stirb(self) -> "Rolle":
        self.regie.b.toeten(self.k)
        return self

    def _blickpunkt(self, richtung) -> V:
        if self.blick is None:
            soll = math.degrees(math.atan2(richtung.y, richtung.x)) if richtung.length_squared() > 0.01 \
                else self.blick_winkel
        else:
            p = self.blick.pos if hasattr(self.blick, "pos") else self.blick
            weg = p - self.k.pos
            soll = math.degrees(math.atan2(weg.y, weg.x)) if weg.length_squared() > 1.0 else self.blick_winkel
        if self.pendel:
            soll += math.sin(self.regie.t * 1.7 + self._phase) * self.pendel
        self.blick_winkel = _drehen(self.blick_winkel, soll, self.dreh * K.FIXED_DT)
        return self.k.pos + V(160, 0).rotate(self.blick_winkel)

    def steuern(self, dt: float) -> None:
        k = self.k
        if not k.lebt:
            return
        richtung = V(0, 0)
        while self.weg:
            weg = self.weg[0] - k.pos
            if weg.length_squared() < 36.0:
                self.weg.pop(0)
                continue
            richtung = weg.normalize() * self.gang
            break
        self._feuer = max(0.0, self._feuer - dt)
        ziel = self._blickpunkt(richtung)
        knoepfe, self.knoepfe = self.knoepfe, []
        self.regie.b._anwenden(k, {"t": "ein", "will": [richtung.x, richtung.y], "ziel": [ziel.x, ziel.y],
                                   "feuert": self._feuer > 0.0 or self.haelt, "zielt": False,
                                   "knoepfe": knoepfe})


class Wagen:
    """Ein Fahrzeug auf einem Weg, mit einem Fahrer der Regie am Steuer."""

    def __init__(self, regie, b, k) -> None:
        self.regie, self.b, self.k = regie, b, k
        self.weg: list = []
        self.hoechst = 120.0
        self.blick = None
        self.haelt = False
        self.zweit = False
        self.knoepfe: list = []
        self._hb = False

    @property
    def pos(self) -> V:
        return self.b.pos

    @property
    def da(self) -> bool:
        return not self.weg

    def fahre(self, *orte, hoechst: float = 120.0) -> "Wagen":
        self.weg = [V(o) for o in orte]
        self.hoechst = hoechst
        return self

    def halt(self) -> "Wagen":
        self.weg = []
        return self

    def schau(self, was) -> "Wagen":
        self.blick = V(was) if isinstance(was, (tuple, V)) else was
        return self

    def druecke(self, knopf: str) -> "Wagen":
        self.knoepfe.append(knopf)
        return self

    def zerstoeren(self) -> "Wagen":
        self.regie.b.toeten(self.b)
        return self

    def steuern(self, dt: float) -> None:
        b, k = self.b, self.k
        if b.kaputt or k is None or not k.lebt:
            return
        gas = lenk = 0.0
        while self.weg:
            weg = self.weg[0] - b.pos
            if weg.length_squared() < (30.0 if len(self.weg) == 1 else 60.0) ** 2:
                self.weg.pop(0)
                continue
            w = (math.degrees(math.atan2(weg.y, weg.x)) - b.winkel + 180.0) % 360.0 - 180.0
            lenk = max(-1.0, min(1.0, w / 22.0))
            tempo = b.geschw.length()
            soll = self.hoechst * (0.45 if abs(w) > 40.0 else 1.0)
            gas = 1.0 if tempo < soll else 0.0
            if tempo > soll * 1.25:
                gas = -0.6
            break
        p = b.pos + V(200, 0).rotate(b.winkel)
        if self.blick is not None:
            p = self.blick.pos if hasattr(self.blick, "pos") else self.blick
        knoepfe, self.knoepfe = self.knoepfe, []
        self.regie.b._anwenden(k, {"t": "ein", "will": [0.0, 0.0], "ziel": [p.x, p.y], "feuert": self.haelt,
                                   "zielt": self.zweit, "knoepfe": knoepfe, "hb": not self.weg})
        b.gas, b.lenk = gas, lenk


class Ding:
    """Ein Bild ohne eigenes Leben, das die Regie bewegt (Tier, Kiste, Ball)."""

    def __init__(self, regie, w) -> None:
        self.regie, self.w = regie, w
        self.weg: list = []
        self.tempo = 40.0
        self.dreh = 0.0              # Grad je Sekunde
        self.huepft = 0.0            # Pixel hoch
        self.blick = None

    @property
    def pos(self) -> V:
        return self.w.pos

    @property
    def da(self) -> bool:
        return not self.weg

    def ab(self) -> None:
        self.regie.b.loeschen(self.w)
        if self in self.regie.b.rollen:
            self.regie.b.rollen.remove(self)

    def gehe(self, *orte, tempo: float = 40.0) -> "Ding":
        self.weg = [V(o) for o in orte]
        self.tempo = tempo
        return self

    def steuern(self, dt: float) -> None:
        w = self.w
        if not w.lebt:
            return
        w.vorher.update(w.pos)
        rest = self.tempo * dt
        while self.weg and rest > 0:
            weg = self.weg[0] - w.pos
            lang = weg.length()
            if lang <= rest:
                w.pos.update(self.weg.pop(0))
                rest -= lang
                continue
            w.pos += weg * (rest / lang)
            if not self.dreh:
                w.winkel = _drehen(w.winkel, math.degrees(math.atan2(weg.y, weg.x)), 360.0 * dt)
            break
        if self.dreh:
            w.winkel += self.dreh * dt
        elif not self.weg and self.blick is not None:
            p = self.blick.pos if hasattr(self.blick, "pos") else self.blick
            weg = p - w.pos
            w.winkel = _drehen(w.winkel, math.degrees(math.atan2(weg.y, weg.x)), 240.0 * dt)
        if self.huepft:
            w.luft_hub = abs(math.sin(self.regie.t * 7.0 + w.pos.x)) * self.huepft


# ══════════════════════════════════════════════════════════════════
# Texte und Schleier
# ══════════════════════════════════════════════════════════════════

_LICHTBILDER: dict = {}


def lichtbild(radius: int, farbe, kegel: int, winkel: float) -> pygame.Surface:
    """Ein Lichtfleck, in der Mitte `farbe`, zum Rand hin schwarz - rund oder
    als Kegel einer Taschenlampe. Auf 8 Pixel und 6 Grad gerundet gemerkt."""
    radius = max(8, (int(radius) // 8) * 8)
    stufe = int(round(winkel / 6.0)) * 6 % 360 if kegel else 0
    schluessel = (radius, tuple(farbe), kegel, stufe)
    bild = _LICHTBILDER.get(schluessel)
    if bild is None:
        if len(_LICHTBILDER) > 260:
            _LICHTBILDER.clear()
        # Klein malen und weich vergroessern: das glaettet die Ringe.
        n = 48
        klein = pygame.Surface((2 * n, 2 * n))
        for i in range(n, 0, -2):
            f = (1.0 - i / n) ** (0.8 if kegel else 1.1)
            c = tuple(int(x * f) for x in farbe)
            if kegel:
                punkte = [(n, n)] + [V(n, n) + V(i, 0).rotate(stufe + a)
                                     for a in range(-kegel // 2, kegel // 2 + 1, 4)]
                pygame.draw.polygon(klein, c, punkte)
                pygame.draw.circle(klein, tuple(int(x * 0.75) for x in farbe) if i < 10 else c, (n, n),
                                   max(2, i // 5))
            else:
                pygame.draw.circle(klein, c, (n, n), i)
        bild = pygame.transform.smoothscale(klein, (2 * radius, 2 * radius))
        _LICHTBILDER[schluessel] = bild
    return bild


class Schrift:
    """Ein Text im Bild, mit Anfang, Ende und einer Art zu erscheinen."""

    def __init__(self, art: str, dauer: float, **werte) -> None:
        self.art, self.dauer, self.alter = art, dauer, 0.0
        self.werte = werte

    def deckung(self, rein: float = 0.3, raus: float = 0.35) -> float:
        return max(0.0, min(1.0, self.alter / rein, (self.dauer - self.alter) / raus))


def _mit_deckung(ziel, deckung: float, malen, flaeche) -> None:
    """Etwas halb durchsichtig malen: auf eine eigene Flaeche, dann auflegen."""
    if deckung <= 0.01:
        return
    if deckung >= 0.99:
        malen(ziel)
        return
    flaeche.fill((0, 0, 0, 0))
    malen(flaeche)
    flaeche.set_alpha(int(255 * deckung))
    ziel.blit(flaeche, (0, 0))


class Regie:
    """Was eine Szene tun kann. Eine Szene bekommt sie als einziges Argument."""

    def __init__(self, buehne: Buehne, daten_: SzenenDaten, saat: int, lage: dict | None = None) -> None:
        self.b, self.d = buehne, daten_
        self.app = buehne.app
        self.rnd = random.Random("%s/%d" % (daten_.kennung, saat))
        self.lage = dict(lage or {})       # Sieger, Podest, Karte - was die Runde mitgibt
        self.t = 0.0
        self._warten = 0.0
        self._spuren: list = []
        self._kam = {"pos": V(0, 0), "zoom": 1.0}
        self._folgt = None
        self.schwank = 0.0                 # Hand an der Kamera, in Weltpixeln
        self.schriften: list = []
        self.schwarz = 1.0
        self.weiss = 0.0
        self.ton = None                    # Farbe, mit der das Bild malgenommen wird
        # Lichter in der Nacht: (wer, Radius, Farbe, Kegel in Grad oder 0).
        # Sie heben den `ton` dort auf; wer schiesst, leuchtet von selbst.
        self.lichter: list = []
        # Eigene Maler in die Lichtkarte, nach den Lichtern: f(karte, regie).
        self.leuchten: list = []
        self.wetter = ""
        self.rahmen = ""
        self._flocken: list = []
        self._schleier = pygame.Surface((K.GAME_W, K.GAME_H), pygame.SRCALPHA)
        self._voll = pygame.Surface((K.GAME_W, K.GAME_H))
        self.malen: list = []              # eigene Zeichner: f(ziel, regie)
        self.fertig = False
        self._anfang, self._schluss, self._blendet = True, False, False
        self._lauf = daten_.tun(self)

    # ── Zeit ────────────────────────────────────────────────────────
    def schritt(self, dt: float) -> None:
        if self.fertig:
            return
        self.t += dt
        self._warten -= dt
        while self._warten <= 0.0:
            try:
                pause = next(self._lauf)
            except StopIteration:
                # Zu Ende: von selbst abblenden, wenn die Szene es nicht tat.
                if self._schluss or self.schwarz >= 0.99:
                    self.fertig = True
                    return
                self._schluss = True
                self.zu(K.SEQUENZ["blende"])
                self._lauf = iter((K.SEQUENZ["blende"] + 0.05,))
                self._warten = 0.0
                continue
            if self._anfang:
                # ... und am Anfang von selbst aufblenden.
                self._anfang = False
                if self.schwarz >= 1.0 and not self._blendet:
                    self.auf(0.5)
            self._warten += float(pause or dt)
        for spur in list(self._spuren):
            if spur(dt) is False and spur in self._spuren:
                self._spuren.remove(spur)
        self._kamera_setzen(dt)
        self.b.schritt(dt)
        for s in self.schriften:
            s.alter += dt
        self.schriften = [s for s in self.schriften if s.alter < s.dauer]

    def spur(self, tun) -> None:
        """`tun(dt)` je Schritt, bis es False zurueckgibt (oder die Szene endet)."""
        self._spuren.append(tun)

    def ueber(self, sek: float, setzen, von: float = 0.0, bis: float = 1.0, kurve: str = "weich") -> None:
        """`setzen(wert)` ueber `sek` Sekunden von `von` nach `bis`."""
        lauf = {"t": 0.0}
        k = KURVEN[kurve]

        def tun(dt):
            lauf["t"] += dt
            setzen(von + (bis - von) * k(lauf["t"] / max(0.001, sek)))
            return lauf["t"] < sek
        self.spur(tun)

    def nach(self, sek: float, tun) -> None:
        """Einmal, in `sek` Sekunden."""
        lauf = {"t": sek}

        def pruefen(dt):
            lauf["t"] -= dt
            if lauf["t"] > 0:
                return True
            tun()
            return False
        self.spur(pruefen)

    def bis(self, bedingung, hoechstens: float = 6.0):
        """`yield from r.bis(lambda: ...)`: warten, hoechstens so lange."""
        ab = self.t
        while not bedingung() and self.t - ab < hoechstens:
            yield 0.05

    def zeitlupe(self, faktor: float) -> None:
        self.b.tempo = faktor

    def vorspulen(self, sek: float) -> None:
        """Die Welt so lange rechnen, ohne sie zu zeigen (ein Abwurf, der im
        ersten Bild schon faellt). Ohne Klang."""
        klaenge = self.app.klaenge
        spielen, self.b._klang = self.b._klang, lambda *a, **k: None
        try:
            for _ in range(int(sek / K.FIXED_DT)):
                self.b.schritt(K.FIXED_DT)
        finally:
            self.b._klang = spielen
            klaenge.versatz = 0.0

    # ── Kamera ──────────────────────────────────────────────────────
    def kamera(self, ort, zoom: float = 1.0) -> None:
        """Schnitt."""
        self._folgt = None
        self._kam["pos"] = V(ort)
        self._kam["zoom"] = zoom
        self._spuren = [s for s in self._spuren if not getattr(s, "kamera", False)]
        self.b.kamera.springen(ort)
        self._zoom_setzen(zoom)

    def fahrt(self, ort=None, sek: float = 3.0, zoom: float | None = None, kurve: str = "weich") -> None:
        """Von hier dorthin. Ersetzt die laufende Fahrt."""
        self._spuren = [s for s in self._spuren if not getattr(s, "kamera", False)]
        if ort is not None:
            self._folgt = None
        a, za = V(self._kam["pos"]), self._kam["zoom"]
        b = V(ort) if ort is not None else None
        lauf = {"t": 0.0}
        k = KURVEN[kurve]

        def tun(dt):
            lauf["t"] += dt
            f = k(lauf["t"] / max(0.001, sek))
            if b is not None:
                self._kam["pos"] = a.lerp(b, f)
            if zoom is not None:
                self._kam["zoom"] = za + (zoom - za) * f
            return lauf["t"] < sek
        tun.kamera = True
        self.spur(tun)

    def folge(self, wen, versatz=(0, 0), weich_: float = 4.0) -> None:
        self._folgt = (wen, V(versatz), weich_)

    def _zoom_setzen(self, zoom: float) -> None:
        b = self.b
        b.zoom_ziel = b._zoom_weich = zoom
        b.kamera.zoom = round(zoom * 40.0) / 40.0

    def _kamera_setzen(self, dt: float) -> None:
        if self._folgt is not None:
            wen, versatz, zug = self._folgt
            self._kam["pos"] += (wen.pos + versatz - self._kam["pos"]) * min(1.0, zug * dt)
        p = V(self._kam["pos"])
        if self.schwank:
            p += V(math.sin(self.t * 1.3) + 0.5 * math.sin(self.t * 2.9 + 1.0),
                   math.sin(self.t * 1.1 + 2.0) + 0.5 * math.sin(self.t * 2.3)) * self.schwank
        self.b.kamera.soll.update(p)
        self._zoom_setzen(self._kam["zoom"])

    def beben(self, kraft: float = 2.0) -> None:
        self.b.kamera._sperre = 0.0
        self.b.kamera.stossen(kraft)

    # ── Text ────────────────────────────────────────────────────────
    def titel(self, gross: str, klein: str = "", sek: float = 3.0, farbe=None) -> None:
        # Seit 0.34.228 im unteren Drittel: in der Mitte verdeckte er genau das,
        # worum es ging. Auf schwarzem Bild steht er weiter in der Mitte.
        self.schriften = [s for s in self.schriften if s.art != "ort"]
        self.schriften.append(Schrift("titel", sek, gross=gross, klein=klein, farbe=farbe or K.C_CREAM,
                                      mitte=K.GAME_H // 2 if self.schwarz >= 0.9 and self.t > 0.1 else K.SEQUENZ["titel_y"]))

    def ort(self, zeile: str, unten: str = "", sek: float = 3.6) -> None:
        """Ort und Zeit, Buchstabe fuer Buchstabe, unten links."""
        self.schriften = [s for s in self.schriften if s.art != "ort"]
        self.schriften.append(Schrift("ort", sek, zeile=zeile, unten=unten))

    def sprich(self, wer: str, text: str, sek: float | None = None, farbe=None) -> float:
        """Ein Untertitel. Gibt zurueck, wie lange er steht."""
        sek = sek if sek is not None else 1.2 + len(text) * 0.055
        self.schriften = [s for s in self.schriften if s.art != "sprich"]
        self.schriften.append(Schrift("sprich", sek, wer=wer, text=text, farbe=farbe or K.C_AMBER))
        if wer in ("FUNK", "LEITSTELLE", "PILOT"):
            self.klang("funk_durch", 0.35)
        return sek

    def blase(self, wen, zeichen: str = "!", sek: float = 1.1, farbe=None) -> None:
        """Ein Zeichen ueber einem Kopf: ! ? ... Zz"""
        self.schriften.append(Schrift("blase", sek, wen=wen, zeichen=zeichen, farbe=farbe or K.C_AMBER))

    def tafel(self, zeile: str, sek: float = 1.6, klein: str = "") -> None:
        """Weisse Schrift auf schwarzem Bild, wie im Stummfilm."""
        self.schriften.append(Schrift("tafel", sek, zeile=zeile, klein=klein))

    # ── Schleier ────────────────────────────────────────────────────
    def auf(self, sek: float = 0.6) -> None:
        self._blendet = True
        self.ueber(sek, lambda w: setattr(self, "schwarz", w), self.schwarz, 0.0)

    def zu(self, sek: float = 0.6) -> None:
        self.ueber(sek, lambda w: setattr(self, "schwarz", w), self.schwarz, 1.0)

    def blitz(self, sek: float = 0.5, staerke: float = 1.0) -> None:
        self.ueber(sek, lambda w: setattr(self, "weiss", w), staerke, 0.0, "an")

    def klang(self, name: str, laut: float = 0.6) -> None:
        if name in K.KLANG_NAMEN and not self.b.stumm:
            self.app.klaenge.spielen(name, laut)

    # ── Platz ───────────────────────────────────────────────────────
    def feld(self, breite: int, hoehe: int, bei=None, nr: int = 0) -> "Feld":
        return Feld.suchen(self, breite, hoehe, bei, nr)

    def raeumen(self, rechteck) -> None:
        """Alles Feste, Loecher und Wasser in diesem Rechteck (Weltpixel) weg,
        damit dort etwas stehen oder fahren kann (seit 0.34.258). Der Boden
        kommt von der naechsten freien Kachel - so passt er zur Umgebung."""
        welt = self.b.welt
        e = welt.ebene(0)
        r = pygame.Rect(rechteck)

        def frei(x, y):
            d = e.daten(x, y)
            return not (d["fest"] or d.get("sperrt") or d.get("seicht") or d.get("loch") or d.get("treppe"))
        orte = [(x, y) for y in range(max(1, r.top // K.TILE), min(e.hoehe - 1, (r.bottom - 1) // K.TILE + 1))
                for x in range(max(1, r.left // K.TILE), min(e.breite - 1, (r.right - 1) // K.TILE + 1))]
        gut = [(x, y, e.kachel(x, y)) for x, y in orte if frei(x, y)]
        for x, y in orte:
            if not frei(x, y):
                e.setzen(x, y, min(gut, key=lambda g: (g[0] - x) ** 2 + (g[1] - y) ** 2)[2] if gut else K.BODEN)
        welt._wege = None

    # ── Besetzung ───────────────────────────────────────────────────
    def figur(self, ort, team: int = -1, skin: str = "", waffe: str = "sturm", blick: float = 0.0) -> Rolle:
        k = self.b.puppe_setzen(V(ort), 0, {"team": max(0, team), "waffe_figur": waffe, "aussehen": ""})
        k.team = team
        if team < 0:
            k.fraktion = "regie_%d" % k.nummer
        k.skin = skin if skin in K.FIGUREN else ""
        k.winkel = blick
        k.ziel = k.pos + V(100, 0).rotate(blick)
        r = Rolle(self, k)
        r.blick_winkel = blick
        self.b.rollen.append(r)
        return r

    @property
    def ich(self) -> dict:
        """Wer zuschaut: Name, Seite, Aussehen, Waffe (aus der Runde)."""
        return dict({"name": "", "team": 0, "skin": "nomad", "waffe": "sturm"}, **(self.lage.get("ich") or {}))

    def held(self, ort, blick: float = 0.0, waffe: str = "") -> Rolle:
        """Die Figur des Zuschauers, so wie er in der Runde aussah."""
        i = self.ich
        return self.figur(ort, i["team"], i["skin"], waffe or i["waffe"], blick)

    def trupp(self, orte, team: int = 0, skins=(), waffen=("sturm", "lmg", "mp", "scharf", "schrot"),
              blick: float = 0.0) -> list:
        """Mehrere Figuren, reihum mit Aussehen und Waffe."""
        skins = skins or K.SEQUENZ["trupp"]
        return [self.figur(o, team, skins[(i + team * 5) % len(skins)], waffen[i % len(waffen)], blick)
                for i, o in enumerate(orte)]

    def dekal(self, bild, ort) -> None:
        """Ein Bild auf den Boden legen - eine Flaeche oder ein Bildname."""
        flaeche = self.app.bilder.bild(bild) if isinstance(bild, str) else bild
        self.b.welt.ebene(0).dekal(flaeche, ort[0], ort[1])

    def bot(self, ort, team: int = 0, waffe: str = "zufall", leben: float = 1.0, skin: str = "zufall"):
        """Einer, der selbst denkt."""
        return self.b.bot_setzen(V(ort), 0, {"team": team, "waffe": waffe, "leben": leben,
                                             "hirn": "goap", "aussehen": skin})

    def wagen(self, art: str, ort, winkel: float = 0.0, team: int = 0, skin: str = "", leer: bool = False):
        b = self.b.fahrzeug_setzen(art, V(ort), 0, {"winkel": winkel})
        k = None
        if not leer:
            k = self.b.puppe_setzen(V(ort), 0, {"team": max(0, team), "waffe_figur": "sturm", "aussehen": ""})
            k.team = team
            k.skin = skin
            self.b._einsteigen(k, b)
        w = Wagen(self, b, k)
        self.b.rollen.append(w)
        return w

    def zombie(self, art: str, ort, ki: bool = True, leben: float = 1.0):
        return self.b.gegner_setzen(art, V(ort), 0, {"ki": ki, "hirn": "klassisch", "leben": leben})

    def tier(self, art: str, ort, farbe: int = 0) -> Ding:
        w = self.b.bewohner_setzen("tier", art, V(ort), 0, {"farbe_" + art: farbe})
        w.schritt = lambda dt: None
        d = Ding(self, w)
        self.b.rollen.append(d)
        return d

    def mensch(self, art: str, ort, winkel: float = 0.0) -> Ding:
        """Ein NPC (Haendler, Aerztin, Hirte ...)."""
        w = self.b.bewohner_setzen("npc", art, V(ort), 0, {"winkel": winkel})
        w.schritt = lambda dt: None
        d = Ding(self, w)
        self.b.rollen.append(d)
        return d

    def ding(self, bild: str, ort, winkel: float = 0.0, radius: float = 8.0, hoehe: float = 0.0) -> Ding:
        """Irgendein Bild des Spiels, das liegt oder steht."""
        from .testmodus import Bewohner
        w = Bewohner(V(ort), 0, bild, 1.0, radius, False, winkel, 1)
        w.schritt = lambda dt: None
        w.trefferbar = False
        w.hoehe_3d = hoehe
        self.b._einsetzen(w)
        d = Ding(self, w)
        self.b.rollen.append(d)
        return d

    # ── Knalleffekte ────────────────────────────────────────────────
    def explosion(self, ort, radius: float = 70.0, art: str = "spreng") -> None:
        """Nur zum Ansehen: ohne Schaden (die Figuren stehen noch gebraucht)."""
        self.b.welt.explosion(V(ort), 0, radius, art)

    def staub(self, ort, radius: float = 40.0) -> None:
        r = random.Random(int(ort[0]) + int(self.t * 100))
        effekte.staubwand(self.b.welt, r, ort[0], ort[1], 0, radius, 14)

    def funken(self, ort, anzahl: int = 14) -> None:
        effekte.funken(self.b.welt, self.rnd, ort[0], ort[1], 6.0, 0, anzahl, 160.0, 0.6)

    def rauch(self, ort, dauer: float = 6.0) -> None:
        from .entities import Rauchwolke
        self.b.welt.rauch.append(Rauchwolke(V(ort), 0))

    def kapsel(self, ort, team: int = 0, bot: bool = False):
        """Einer faellt in seiner Kapsel herunter und steigt aus."""
        k = self.b.kapsel_bot(V(ort), 0, {"team": max(0, team)})
        if not bot and k is not None:
            k.hirn = None
            k.ist_bot = False
            r = Rolle(self, k)
            self.b.rollen.append(r)
            return r
        return k

    # ── in der Luft (sequenz_flug.py, seit 0.34.228) ─────────────────
    def rakete(self, von, nach, sek: float = 1.2, **w):
        from .sequenz_flug import Rakete
        f = Rakete(self, von, nach, sek, **w)
        self.b.flug.append(f)
        return f

    def flieger(self, von, nach, tempo: float = 170.0, **w):
        from .sequenz_flug import Flieger
        f = Flieger(self, von, nach, tempo, **w)
        self.b.flug.append(f)
        return f

    def blaetter(self, ort, zahl: int = 60, **w):
        from .sequenz_flug import Blaetter
        f = Blaetter(self, ort, zahl, **w)
        self.b.flug.append(f)
        return f

    def wurf(self, von, nach, sek: float = 0.85, **w):
        from .sequenz_flug import Wurf
        f = Wurf(self, von, nach, sek, **w)
        self.b.flug.append(f)
        return f

    def steppenlaeufer(self, von, nach, tempo: float = 80.0, **w):
        from .sequenz_flug import Steppenlaeufer
        f = Steppenlaeufer(self, von, nach, tempo, **w)
        self.b.flug.append(f)
        return f

    def versinken(self, wagen, weg: float, sek: float = 4.2):
        """Der Wagen faehrt ins tiefe Wasser und geht unter. Wer drinsitzt,
        taucht erst mit `raus` wieder auf."""
        from .sequenz_flug import Versinken
        b = wagen.b
        f = Versinken(self, self.b.renderer.fahrzeug_ganz(b).copy(), b.pos, weg, sek)
        b.geschw.update(0, 0)
        if b in self.b.welt.wesen:
            self.b.welt.wesen.remove(b)
        if b in self.b.fahrzeuge:
            self.b.fahrzeuge.remove(b)
        if wagen in self.b.rollen:
            self.b.rollen.remove(wagen)
        self.b.flug.append(f)
        return f

    def raus(self, wagen, ort=None):
        """Wer am Steuer sitzt, steigt aus und ist ab da eine Figur."""
        k = wagen.k
        if k is None or not k.lebt:
            return None
        self.b._fahrzeug_loesen(k)
        wagen.k = None
        k.pos.update(ort if ort is not None else wagen.pos + V(0, 30).rotate(wagen.b.winkel))
        k.vorher.update(k.pos)
        r = Rolle(self, k)
        self.b.rollen.append(r)
        return r

    def werfer(self, ort, winkel: float = 0.0, team: int = 0, ziel=None) -> Wagen:
        """Ein Raketenwerfer in Stellung: Stuetzen unten, Gestell gehoben und
        schon auf `ziel` gerichtet (seit 0.34.258). Was in einer Szene als
        Raketenfeuer herunterkommt, hat so einen, den man sieht."""
        w = self.wagen("werfer", ort, winkel, team)
        b = w.b
        b.phase, b.fortschritt = 2, 1.0
        # Ein Zufallstreffer der Komparsen waere die groesste Explosion des Spiels.
        b.leben = b.max_leben = 1e6
        if ziel is not None:
            w.schau(V(ziel))
            weg = V(ziel) - b.rohr_mitte()
            b.rohr_rel = (math.degrees(math.atan2(weg.y, weg.x)) - b.winkel + 180.0) % 360.0 - 180.0
        return w

    def abschuss(self, werfer, nach, sek: float = 1.4, **w):
        """Eine einzelne Rakete aus dem naechsten vollen Rohr von `werfer`, mit
        Muendungsfeuer und Rueckstrahl. Alles Weitere wie bei `rakete`."""
        b = werfer.b
        folge = K.WERFER["salve"]["reihenfolge"]
        if not b.rohre:
            b.rohre = 63
        rohr = next(i for i in folge if b.rohre >> i & 1)
        von, hoehe = b.muendung(rohr), b.muendung_hoehe(rohr)
        self.b._werfer_start(b, rohr)            # Blitz, Rauch und Ton
        return self.rakete(von, nach, sek, ab=hoehe, **dict({"hoch": 130.0, "stumm": True}, **w))

    def salve(self, werfer, punkt) -> None:
        """Eine echte Salve des Raketenwerfers: sechs Raketen aus den Rohren,
        wie im Spiel - nur ohne auf Aufbau und Reichweite zu warten. `punkt`
        darf eine Liste sein: dann schlaegt jede genau dort ein."""
        b = werfer.b
        b.phase, b.fortschritt = 2, 1.0
        punkte = None if isinstance(punkt, V) or isinstance(punkt[0], (int, float)) else list(punkt)
        self.b._werfer_salve(b, V(punkte[0] if punkte else punkt), b.fahrer.team if b.fahrer is not None else 0)
        for e, p in zip(b.einschlaege, punkte or ()):
            e[1], e[2] = p[0], p[1]

    def qualm(self, ort, sek: float = 6.0, palette: str = "grau", dichte: float = 9.0, gross: float = 12.0,
              hoch: float = 4.0, glut: bool = False, vorlauf: float = 0.0) -> None:
        """Eine Rauchfahne aus Pixelballen: aus einem Motor, einer Fackel,
        einem Wrack. `ort` darf mitfahren (etwas mit `.pos`). Mit `vorlauf`
        raucht es schon so viele Sekunden, wenn das Bild aufgeht."""
        # Ein Ballen hat hoechstens zwanzig Teilchen: ein grosser waere nur
        # noch ein Schleier. Grosser Qualm besteht darum aus mehreren kleinen.
        ballen = max(1, int(round((gross / 17.0) ** 1.6)))
        einzeln = gross if ballen == 1 else gross * 0.62
        streut = gross - einzeln

        def puffen(alt: float) -> None:
            r, p = self.rnd, (ort.pos if hasattr(ort, "pos") else ort)
            for _ in range(ballen):
                w, weit = r.uniform(0, 2 * math.pi), streut * math.sqrt(r.random()) * min(1.0, 0.4 + 0.5 * alt)
                effekte.rauch(self.b.welt, r, p[0] + r.uniform(-4, 4) + math.cos(w) * weit + 11 * alt,
                              p[1] + r.uniform(-3, 3) + math.sin(w) * weit * 0.8, hoch + 28 * alt, 0, palette,
                              max(3, einzeln * min(1.0, 0.2 + 0.4 * alt)), einzeln * r.uniform(0.7, 1.15),
                              r.uniform(1.4, 2.4) * (1.3 if ballen > 1 else 1.0), vx=r.uniform(4, 18),
                              vy=r.uniform(-6, 4), vz=r.uniform(20, 38), zaeh=0.6,
                              dicht=1.5 if ballen > 1 else 1.0)
        for _ in range(int(vorlauf * dichte)):
            puffen(self.rnd.uniform(0.0, vorlauf))
        lauf = {"rest": sek, "takt": 0.0}

        def tun(dt):
            dt *= self.b.tempo
            lauf["rest"] -= dt
            lauf["takt"] += dt * dichte
            while lauf["takt"] >= 1.0:
                lauf["takt"] -= 1.0
                puffen(0.0)
                if glut:
                    p = ort.pos if hasattr(ort, "pos") else ort
                    effekte.funken(self.b.welt, self.rnd, p[0], p[1], hoch, 0, 2, 70.0, 0.4)
            return lauf["rest"] > 0.0
        self.spur(tun)

    def ruf(self, was: str, ort, team: int = 0, **w):
        w.setdefault("team", team)
        return self.b.nachschub_setzen(was, V(ort), w)

    # ── Bild ────────────────────────────────────────────────────────
    def zeichnen(self, ziel, alpha: float) -> None:
        self.b.zeichnen(ziel, alpha)
        if self.ton is not None:
            self._voll.fill(self.ton)
            if self.lichter:
                self._lichter_malen()
            for m in self.leuchten:
                m(self._voll, self)
            ziel.blit(self._voll, (0, 0), special_flags=pygame.BLEND_RGB_MULT)
        if self.wetter:
            self._wetter_malen(ziel)
        for m in self.malen:
            m(ziel, self)
        if self.weiss > 0.01:
            wert = int(255 * min(1.0, self.weiss))
            self._voll.fill((wert, wert, wert))
            ziel.blit(self._voll, (0, 0), special_flags=pygame.BLEND_RGB_ADD)
        if self.rahmen:
            self._rahmen_malen(ziel)
        if self.schwarz > 0.01:
            self._voll.fill((0, 0, 0))
            self._voll.set_alpha(int(255 * min(1.0, self.schwarz)))
            ziel.blit(self._voll, (0, 0))
            self._voll.set_alpha(None)

    def _lichter_malen(self) -> None:
        zoom = max(0.4, self.b.kamera.zoom)
        zu_bild = self.b.kamera.zu_bild
        for wer, radius, farbe, kegel in self.lichter:
            if getattr(getattr(wer, "k", None), "lebt", True) is False:
                continue
            ort = wer.pos if hasattr(wer, "pos") else V(wer)
            p = zu_bild(ort)
            r = int(radius / zoom)
            if not (-r < p.x < K.GAME_W + r and -r < p.y < K.GAME_H + r):
                continue
            wohin = 0.0
            if kegel:
                wohin = getattr(getattr(wer, "k", None), "winkel", 0.0)
                if isinstance(wer, Wagen):
                    # Der Scheinwerfer sitzt am Turm: er folgt dem Blick.
                    wohin = wer.b.winkel
                    if wer.blick is not None:
                        q = (wer.blick.pos if hasattr(wer.blick, "pos") else wer.blick) - ort
                        wohin = math.degrees(math.atan2(q.y, q.x))
            bild = lichtbild(r, farbe, kegel, wohin)
            self._voll.blit(bild, (p.x - bild.get_width() / 2, p.y - bild.get_height() / 2),
                            special_flags=pygame.BLEND_RGB_MAX)
        for rolle in self.b.rollen:
            k = getattr(rolle, "k", None)
            if k is not None and k.lebt and getattr(k, "feuert", False) and int(self.t * 22) % 2 == 0:
                p = zu_bild(k.pos)
                bild = lichtbild(int(95 / zoom), (255, 214, 150), 0, 0.0)
                self._voll.blit(bild, (p.x - bild.get_width() / 2, p.y - bild.get_height() / 2),
                                special_flags=pygame.BLEND_RGB_MAX)

    def _wetter_malen(self, ziel) -> None:
        w = K.SEQUENZ["wetter"][self.wetter]
        if len(self._flocken) != w["zahl"]:
            self._flocken = [[self.rnd.uniform(0, K.GAME_W), self.rnd.uniform(0, K.GAME_H),
                              self.rnd.uniform(0.6, 1.4)] for _ in range(w["zahl"])]
            self._flocken_t = self.t
        dt, self._flocken_t = self.t - self._flocken_t, self.t
        vx, vy = w["zug"]
        lang = w.get("lang", 0.0)
        for f in self._flocken:
            f[0] = (f[0] + (vx + math.sin(self.t * 1.5 + f[2] * 9.0) * w.get("schlinger", 0.0)) * f[2] * dt) % K.GAME_W
            f[1] = (f[1] + vy * f[2] * dt) % K.GAME_H
            if lang:
                pygame.draw.line(ziel, w["farbe"], (f[0], f[1]),
                                 (f[0] + vx * lang * f[2], f[1] + vy * lang * f[2]))
            else:
                d = 2 if f[2] > 1.05 else 1
                ziel.fill(w["farbe"], (int(f[0]), int(f[1]), d, d))
        if w.get("dunst"):
            self._schleier.fill(w["dunst"])
            ziel.blit(self._schleier, (0, 0))

    def _rahmen_malen(self, ziel) -> None:
        """DROHNE: der Sucher einer Kamera am Himmel. NACHTSICHT: gruen und
        mit Zeilen."""
        b, h = K.GAME_W, K.GAME_H
        if self.rahmen == "nachtsicht":
            self._voll.fill((70, 255, 110))
            ziel.blit(self._voll, (0, 0), special_flags=pygame.BLEND_RGB_MULT)
            for y in range(0, h, 3):
                pygame.draw.line(ziel, (6, 26, 10), (0, y), (b, y))
        farbe = (150, 255, 170) if self.rahmen == "nachtsicht" else (232, 236, 230)
        o = K.SEQUENZ["balken"] + 10
        for x, vx in ((14, 1), (b - 15, -1)):
            for y, vy in ((o, 1), (h - o, -1)):
                pygame.draw.line(ziel, farbe, (x, y), (x + 16 * vx, y))
                pygame.draw.line(ziel, farbe, (x, y), (x, y + 10 * vy))
        m = (b // 2, h // 2)
        for dx, dy in ((-14, 0), (6, 0), (0, -10), (0, 4)):
            pygame.draw.line(ziel, farbe, (m[0] + dx, m[1] + dy),
                             (m[0] + dx + (8 if dy == 0 else 0), m[1] + dy + (6 if dx == 0 else 0)))
        if int(self.t * 2) % 2 == 0:
            pygame.draw.circle(ziel, (226, 58, 40), (24, o + 9), 3)
        SCHRIFT.zeichnen(ziel, "AUFN.", 31, o + 6, farbe, 1)
        SCHRIFT.zeichnen(ziel, "%02d:%05.2f" % (int(self.t) // 60, self.t % 60.0), b - 20, o + 6, farbe, 1,
                         ausrichtung="rechts")
        p = self.b.kamera.pos
        SCHRIFT.zeichnen(ziel, "X %04d  Y %04d" % (p.x, p.y), b - 20, h - o - 10, farbe, 1, ausrichtung="rechts")

    def schriften_zeichnen(self, ziel) -> None:
        """Nach den Balken: Untertitel stehen im unteren."""
        balken = K.SEQUENZ["balken"]
        for s in self.schriften:
            w = s.werte
            if s.art == "titel":
                def malen(f, s=s, w=w):
                    if self.schwarz < 0.9:
                        # Ein dunkler Streifen dahinter: im Gefecht las man den
                        # Titel sonst nicht (gesehen in den ersten Bildboegen).
                        band = pygame.Surface((K.GAME_W, 76), pygame.SRCALPHA)
                        for i in range(76):
                            a = int(120 * min(1.0, i / 18.0, (75 - i) / 18.0) * s.deckung())
                            pygame.draw.line(band, (0, 0, 0, a), (0, i), (K.GAME_W, i))
                        ziel.blit(band, (0, w["mitte"] - 34))
                    # Die Buchstaben ruecken auseinander, solange der Titel steht.
                    abstand = 1 + int(min(5.0, s.alter * 1.6))
                    skala = 4 if SCHRIFT.breite(w["gross"], 4, 6) < K.GAME_W - 60 else 3
                    if SCHRIFT.breite(w["gross"], skala, 6) > K.GAME_W - 40:
                        skala = 2
                    y = w["mitte"] - 5 * skala
                    SCHRIFT.zeichnen(f, w["gross"], K.GAME_W // 2 + 2, y + 2, (0, 0, 0), skala, abstand, "mitte")
                    SCHRIFT.zeichnen(f, w["gross"], K.GAME_W // 2, y, w["farbe"], skala, abstand, "mitte")
                    breit = int(120 * _an(s.alter / 0.7))
                    yl = y + 8 * skala + 8
                    pygame.draw.line(f, K.C_AMBER, (K.GAME_W // 2 - breit, yl), (K.GAME_W // 2 + breit, yl))
                    if w["klein"]:
                        SCHRIFT.zeichnen(f, w["klein"], K.GAME_W // 2 + 1, yl + 8, (0, 0, 0), 1, 1, "mitte")
                        SCHRIFT.zeichnen(f, w["klein"], K.GAME_W // 2, yl + 7, K.C_CREAM, 1, 1, "mitte")
                _mit_deckung(ziel, s.deckung(), malen, self._schleier)
            elif s.art == "ort":
                n = int(s.alter * 26)
                y = K.GAME_H - balken - 34
                text = w["zeile"][:n]
                rest = max(0, n - len(w["zeile"]))
                unten = w["unten"][:rest]
                cursor = "_" if n < len(w["zeile"]) + len(w["unten"]) or int(s.alter * 3) % 2 == 0 else ""

                def malen(f, text=text, unten=unten, cursor=cursor, y=y, w=w):
                    pygame.draw.rect(f, K.C_AMBER, (20, y - 2, 2, 26 if w["unten"] else 14))
                    for dx, farbe in ((1, (0, 0, 0)), (0, K.C_CREAM)):
                        SCHRIFT.zeichnen(f, text + ("" if unten else cursor), 28 + dx, y + dx, farbe, 1, 1)
                        if unten:
                            SCHRIFT.zeichnen(f, unten + cursor, 28 + dx, y + 13 + dx,
                                             farbe if dx else K.C_AMBER, 1, 1)
                _mit_deckung(ziel, s.deckung(0.05, 0.4), malen, self._schleier)
            elif s.art == "sprich":
                n = int(s.alter * 42) + 1
                y = K.GAME_H - balken + 7
                kopf = w["wer"] + ": " if w["wer"] else ""
                from .menues import _umbrechen
                zeilen = _umbrechen(kopf + w["text"], K.GAME_W - 150)
                breit = max(SCHRIFT.breite(z, 1) for z in zeilen)
                x = (K.GAME_W - breit) // 2
                gezeigt = 0
                for i, z in enumerate(zeilen[:2]):
                    teil = z[:max(0, n - gezeigt)]
                    gezeigt += len(z)
                    xi = x
                    if i == 0 and kopf:
                        SCHRIFT.zeichnen(ziel, teil[:len(kopf)], xi, y, w["farbe"], 1)
                        xi += SCHRIFT.breite(kopf, 1)
                        teil = teil[len(kopf):]
                    SCHRIFT.zeichnen(ziel, teil, xi, y + i * 12, K.C_CREAM, 1)
            elif s.art == "blase":
                p = self.b.kamera.zu_bild(w["wen"].pos)
                hoch = (20 + 4 * _an(s.alter / 0.2)) / max(0.5, self.b.kamera.zoom)
                breit = SCHRIFT.breite(w["zeichen"], 1) + 8
                r = pygame.Rect(int(p.x - breit / 2), int(p.y - hoch - 12), breit, 13)
                if balken < r.top and r.bottom < K.GAME_H - balken:
                    pygame.draw.rect(ziel, (20, 16, 12), r)
                    pygame.draw.rect(ziel, w["farbe"], r, 1)
                    pygame.draw.polygon(ziel, w["farbe"], ((r.centerx - 3, r.bottom), (r.centerx + 3, r.bottom),
                                                           (r.centerx, r.bottom + 3)))
                    SCHRIFT.zeichnen(ziel, w["zeichen"], r.centerx + 1, r.y + 3, w["farbe"], 1, ausrichtung="mitte")
            elif s.art == "tafel":
                ziel.fill((0, 0, 0))

                def malen(f, w=w):
                    skala = 2 if SCHRIFT.breite(w["zeile"], 2, 2) < K.GAME_W - 40 else 1
                    SCHRIFT.zeichnen(f, w["zeile"], K.GAME_W // 2, K.GAME_H // 2 - 10, K.C_CREAM, skala, 2, "mitte")
                    if w["klein"]:
                        SCHRIFT.zeichnen(f, w["klein"], K.GAME_W // 2, K.GAME_H // 2 + 14, K.C_MUTED, 1, 1, "mitte")
                _mit_deckung(ziel, s.deckung(0.25, 0.25), malen, self._schleier)


# ══════════════════════════════════════════════════════════════════
# Platz auf der Karte
# ══════════════════════════════════════════════════════════════════

class Feld:
    """Ein freies Rechteck auf Ebene 0, in Kacheln. `f(3, 2)` ist die Mitte
    der Kachel (3, 2) als Weltpunkt; halbe Zahlen gehen auch."""

    def __init__(self, regie, tx: int, ty: int, breite: int, hoehe: int) -> None:
        self.regie, self.tx, self.ty, self.breite, self.hoehe = regie, tx, ty, breite, hoehe

    def __call__(self, x: float, y: float) -> V:
        return V((self.tx + x + 0.5) * K.TILE, (self.ty + y + 0.5) * K.TILE)

    @property
    def mitte(self) -> V:
        return self((self.breite - 1) / 2.0, (self.hoehe - 1) / 2.0)

    def bauen(self, art: int, *kacheln) -> None:
        """Kacheln setzen (K.KISTE, K.WAND ...): das Buehnenbild."""
        welt = self.regie.b.welt
        e = welt.ebene(0)
        for x, y in kacheln:
            e.setzen(self.tx + x, self.ty + y, art)
        welt._wege = None

    def kulisse(self, dichte: float = 0.5, innen: int = 2) -> "Feld":
        """Kram um das Feld: Kisten, Brocken, Schrott, Sandsaecke am Rand,
        alte Krater und Brandflecken in der Mitte. `innen`: so viele Reihen am
        oberen und unteren Rand duerfen zugestellt werden."""
        r = self.regie
        rnd = random.Random("%s/kulisse/%d" % (r.d.kennung, self.tx * 1000 + self.ty))
        welt = r.b.welt
        e = welt.ebene(0)
        arten = (K.BROCKEN, K.SCHROTT, K.HOLZKISTE, K.KISTE, K.KAKTUS, K.SANDSACK)
        for x in range(-3, self.breite + 3):
            for y in list(range(-3, innen)) + list(range(self.hoehe - innen, self.hoehe + 3)):
                if rnd.random() < 0.20 * dichte:
                    tx, ty = self.tx + x, self.ty + y
                    if not (1 <= tx < e.breite - 1 and 1 <= ty < e.hoehe - 1):
                        continue
                    d = e.daten(tx, ty)
                    if d["fest"] or d.get("sperrt") or d.get("seicht") or d.get("treppe") or d.get("loch"):
                        continue
                    art = rnd.choice(arten)
                    e.setzen(tx, ty, art)
                    if rnd.random() < 0.4:
                        d2 = e.daten(tx + 1, ty)
                        if not (d2["fest"] or d2.get("sperrt") or d2.get("treppe")):
                            e.setzen(tx + 1, ty, art)
        for _ in range(int(self.breite * self.hoehe * 0.02 * dichte) + 1):
            p = self(rnd.uniform(0, self.breite - 1), rnd.uniform(0, self.hoehe - 1))
            if rnd.random() < 0.55:
                welt.krater(p, 0, rnd.uniform(20, 44), rnd.randrange(1000))
            else:
                welt.brandfleck(p, 0, rnd.uniform(18, 40))
        welt._wege = None
        return self

    @staticmethod
    def _tafel(welt) -> tuple:
        """Summentafel der Kacheln, auf denen nichts gebaut werden darf - so
        ist jedes Rechteck mit vier Zugriffen geprueft, statt mit hunderten
        Fragen an die Welt."""
        e = welt.ebene(0)
        merk = welt.__dict__.get("_regie_tafel")
        if merk is not None:
            return merk
        b, h = e.breite, e.hoehe
        summe = [[0] * (b + 1) for _ in range(h + 1)]
        for y in range(h):
            zeile, vor, lauf = summe[y + 1], summe[y], 0
            for x in range(b):
                d = e.daten(x, y)
                voll = (d["fest"] or d.get("loch") or d.get("sperrt") or d.get("seicht")
                        or d.get("treppe") or d["bild"] == "steg")
                lauf += 1 if voll else 0
                zeile[x + 1] = vor[x + 1] + lauf
        welt._regie_tafel = (summe, b, h)
        return welt._regie_tafel

    @classmethod
    def suchen(cls, regie, breite: int, hoehe: int, bei=None, nr: int = 0) -> "Feld":
        """Das `nr`-beste freie Rechteck: nah an `bei` (Weltpunkt) oder der
        Kartenmitte. Ist keines gross genug, wird es kleiner - eine Szene
        soll auf jeder Karte spielen, nicht abbrechen."""
        summe, b, h = cls._tafel(regie.b.welt)
        m = V(bei) / K.TILE if bei is not None else V(b / 2.0, h / 2.0)
        bb, hh = breite, hoehe
        while bb >= 3 and hh >= 3:
            funde = []
            for ty in range(2, h - hh - 2):
                for tx in range(2, b - bb - 2):
                    if (summe[ty + hh][tx + bb] - summe[ty][tx + bb] - summe[ty + hh][tx] + summe[ty][tx]) == 0:
                        funde.append(((tx + bb / 2.0 - m.x) ** 2 + (ty + hh / 2.0 - m.y) ** 2, tx, ty))
            if funde:
                funde.sort()
                gewaehlt, letzte = funde[0], []
                for f in funde:
                    # Das naechste soll woanders liegen, nicht eine Kachel daneben.
                    if all(abs(f[1] - o[1]) >= bb or abs(f[2] - o[2]) >= hh for o in letzte):
                        letzte.append(f)
                        gewaehlt = f
                        if len(letzte) > nr:
                            break
                _, tx, ty = gewaehlt
                return cls(regie, tx - (breite - bb) // 2, ty - (hoehe - hh) // 2, breite, hoehe)
            bb, hh = bb - 1, hh - (1 if hh > 3 else 0)
        return cls(regie, b // 2 - breite // 2, h // 2 - hoehe // 2, breite, hoehe)


# ══════════════════════════════════════════════════════════════════
# Der Abspieler
# ══════════════════════════════════════════════════════════════════

def vorgabe_karte(kennung: str) -> str:
    """Wo eine Szene ohne eigene Karte im KINO spielt - je Szene fest, aber
    ueber die Karten verteilt, damit nicht alles auf derselben Wiese steht."""
    karten = K.SEQUENZ["karten"]
    return karten[sum(ord(c) for c in kennung) % len(karten)]


class Abspieler:
    """Spielt Szenen nacheinander. `liste`: Kennungen. `lage`: was die Runde
    mitgibt (karte, sieger, podest ...)."""

    def __init__(self, app, liste, lage: dict | None = None, saat: int | None = None,
                 hinweis: str = "", stumm: bool = False) -> None:
        self.app = app
        self.stumm = stumm              # die Vorschau im KINO toent nicht
        laden()
        self.liste = [k for k in liste if k in SZENEN]
        self.lage = dict(lage or {})
        self.saat = random.randrange(1 << 30) if saat is None else saat
        self.hinweis = hinweis
        self.nr = -1
        self.regie: Regie | None = None
        self.buehne: Buehne | None = None
        self.fertig = not self.liste
        self._ende = -1.0            # laeuft die Schlussblende, wie weit
        self._bereit = False         # ein schwarzes Bild stand schon da
        self._wege_bald = False      # das Wegenetz fehlt noch (SzenenDaten.wege)
        self._balken = 0.0
        self.gesehen: list = []

    @property
    def kennung(self) -> str:
        return self.liste[self.nr] if 0 <= self.nr < len(self.liste) else ""

    def _bauen(self) -> None:
        self.nr += 1
        d = SZENEN[self.liste[self.nr]]
        karte = d.karte or self.lage.get("karte") or vorgabe_karte(d.kennung)
        self._abbauen()
        self.buehne = Buehne(self.app, karte)
        self.buehne.stumm = self.stumm
        self.regie = Regie(self.buehne, d, self.saat, self.lage)
        # Der Aufbau zaehlt nicht als Spielzeit (sonst liefe der Anfang im
        # Zeitraffer), und die Gefechtsbitte um Speicherputz gilt hier nicht.
        self.app.speicher_bald = False
        self._wege_bald = d.wege
        self._uhr_neu()

    def _uhr_neu(self) -> None:
        takt_neu = getattr(self.app, "takt_neu", None)
        if takt_neu is not None:
            takt_neu()

    def _abbauen(self) -> None:
        if self.buehne is not None:
            self.buehne.abbauen()
        self.buehne = self.regie = None

    def schritt(self, dt: float) -> None:
        if self.fertig:
            return
        self._balken = min(1.0, self._balken + dt * 2.5)
        if self.regie is None:
            if self._bereit:
                self._bereit = False
                self._bauen()
            return
        self.regie.schritt(dt)
        if self._wege_bald:
            # Erst jetzt: im ersten Schritt stellt die Szene ihr Feld auf.
            self._wege_bald = False
            self.buehne.welt.wege.vorbauen((0,))
            self._uhr_neu()
        if self._ende >= 0.0:
            self._ende += dt
            if self._ende >= K.SEQUENZ["blende"]:
                self._naechste()
        elif self.regie.fertig:
            self._naechste()

    def _naechste(self) -> None:
        self.gesehen.append(self.kennung)
        self._ende = -1.0
        self._abbauen()
        if self.nr + 1 >= len(self.liste):
            self.fertig = True

    def weiter(self) -> None:
        """Die laufende Szene ueberspringen (kurze Blende)."""
        if self.regie is not None and self._ende < 0.0:
            self._ende = 0.0
            self.regie.zu(K.SEQUENZ["blende"])

    def schluss(self) -> None:
        """Alles ueberspringen."""
        self.liste = self.liste[:self.nr + 1]
        if self.regie is None:
            self.fertig = True
        self.weiter()

    def abbrechen(self) -> None:
        """Sofort weg, ohne Blende."""
        self._abbauen()
        self.fertig = True

    def ereignis(self, ev) -> bool:
        """Leertaste, Eingabe, Klick: die naechste. Escape: alle."""
        if ev.type == pygame.KEYDOWN:
            if ev.key in (pygame.K_SPACE, pygame.K_RETURN, pygame.K_KP_ENTER):
                self.weiter()
            elif ev.key == pygame.K_ESCAPE:
                self.schluss()
            return True
        if ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
            self.weiter()
            return True
        return False

    def zeichnen(self, ziel, alpha: float) -> None:
        if self.regie is None:
            ziel.fill((0, 0, 0))
            self._bereit = True
        else:
            self.regie.zeichnen(ziel, alpha)
        h = int(round(K.SEQUENZ["balken"] * weich(self._balken)))
        ziel.fill((0, 0, 0), (0, 0, K.GAME_W, h))
        ziel.fill((0, 0, 0), (0, K.GAME_H - h, K.GAME_W, h))
        if self.regie is not None:
            self.regie.schriften_zeichnen(ziel)
            if self.regie.t > 0.6 and not self.stumm:
                text = self.hinweis or ("LEERTASTE ÜBERSPRINGEN" if len(self.liste) - self.nr <= 1
                                        else "LEERTASTE WEITER   ESC ALLES ÜBERSPRINGEN")
                SCHRIFT.zeichnen(ziel, text, K.GAME_W - 10, 12, (96, 88, 78), 1, ausrichtung="rechts")


class Kino(Szene):
    """Der Abspieler als eigene Szene (Menues). `danach()` laeuft am Ende."""

    deckt_zu = True

    def __init__(self, app, liste, lage: dict | None = None, saat: int | None = None, danach=None,
                 taste_beendet: bool = False) -> None:
        super().__init__(app)
        self.abspieler = Abspieler(app, liste, lage, saat)
        self.danach = danach
        # Die Postkarten im Hauptmenue enden mit jeder Taste.
        self.taste_beendet = taste_beendet
        if taste_beendet:
            self.abspieler.hinweis = "TASTE DRÜCKEN"

    def ereignis(self, ev) -> None:
        if self.taste_beendet:
            # Auch wer nur die Maus anfasst, will zurueck ins Menue.
            if ev.type in (pygame.KEYDOWN, pygame.MOUSEBUTTONDOWN) or (
                    ev.type == pygame.MOUSEMOTION and abs(ev.rel[0]) + abs(ev.rel[1]) > 6):
                self.abspieler.schluss()
            return
        self.abspieler.ereignis(ev)

    def schritt(self, dt: float) -> None:
        self.abspieler.schritt(dt)
        if self.abspieler.fertig:
            gesehen_merken(self.app.opt, self.abspieler.gesehen)
            if self.app.oben is self:
                self.app.werfen()
            if self.danach is not None:
                danach, self.danach = self.danach, None
                danach()

    def zeichnen(self, ziel, alpha: float) -> None:
        self.abspieler.zeichnen(ziel, alpha)

    def verlassen(self) -> None:
        self.abspieler.abbrechen()


# ══════════════════════════════════════════════════════════════════
# Was man schon gesehen hat
# ══════════════════════════════════════════════════════════════════

def gesehen(opt) -> set:
    return {k for k in str(opt["kino_gesehen"] or "").split(",") if k}


def gesehen_merken(opt, kennungen) -> None:
    alt = gesehen(opt)
    neu = alt | {k for k in kennungen if k in SZENEN}
    if neu != alt:
        opt["kino_gesehen"] = ",".join(sorted(neu))
        opt.speichern()


def waehlen(gruppe: str, rnd=None, fuer: str = "", ohne=()) -> str:
    """Eine Szene dieser Gruppe - eine, die zu `fuer` gehoert, oder irgendeine."""
    rnd = rnd or random
    alle = [s for s in der_gruppe(gruppe) if s.kennung not in ohne]
    if fuer:
        alle = [s for s in alle if s.fuer == fuer]
    return rnd.choice(alle).kennung if alle else ""


def postkarten(opt, zahl: int = 3, rnd=None) -> list:
    """Welche Postkarten im Hauptmenue laufen: erst die noch unbekannten."""
    rnd = rnd or random
    laden()
    kennt = gesehen(opt)
    alle = [s.kennung for s in der_gruppe("postkarte")]
    rnd.shuffle(alle)
    alle.sort(key=lambda k: k in kennt)
    return alle[:zahl]
