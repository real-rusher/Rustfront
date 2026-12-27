"""
Gastprobe: ein Gast wie im echten Spiel, im Test (seit 0.34.181)
===============================================================

Gemeldet: "Du musst vielleicht mal deinen Gasttest neu coden, weil du kannst
diese Gastprobleme ... bis jetzt nie wirklich finden." Die alten Gasttests
(test_spiel.py, `_paar59`, `_paar303`) hatten drei Luecken, die im echten
Spiel nie vorkommen:

* **Eine Tastatur fuer beide.** Gastgeber und Gast hingen an derselben App
  und lasen dieselben Tasten; viele Tests setzten die Eingabe des Gasts
  direkt (`_meine_eingabe` ersetzt) und gingen so an Tastendruck, Ereignis
  und Bildtakt vorbei.
* **Gleicher Takt.** Beide rechneten abwechselnd je einen Schritt. Im Spiel
  laufen zwei Rechner mit eigenem Bildtakt (60 und 45 Bilder, schwankend),
  und in einem Bild laufen null, ein oder zwei Rechenschritte.
* **Keine Leitung.** Die Post kam im selben Schritt an.

Hier hat jeder `Rechner` eine eigene App-Huelle mit eigener Tastatur. Tasten
gehen als echte pygame-Ereignisse hinein (KEYDOWN/KEYUP, Maustasten), so wie
App.ereignisse sie verteilt. Jeder Rechner hat seinen Bildtakt mit
Schwankung und rechnet je Bild wie App._rechnen; gezeichnet wird auch (die
Hinweise, die der Gast sieht, werden mitgeschrieben). Die Leitung bekommt
Ping, Schwankung und Aussetzer nach der Uhr der Probe - TCP: in Reihenfolge.

    probe = Probe(app, "schlacht", karte="staubtal", ping=0.15, schwank=0.04)
    probe.gast.taste("vor", True)
    probe.laufen(2.0)
    probe.wirt_von(probe.gast.ich)   # der Kaempfer des Gasts beim Gastgeber
"""

from __future__ import annotations

import random
import socket

import pygame

from dustfront import config as K
from dustfront import netz
from dustfront.core import Eingabe, MAUSTASTEN
from dustfront.mehrspieler import Gefecht


class AppHuelle:
    """Eine App mit eigener Tastatur und eigener Bildflaeche; alles andere
    (Bilder, Klaenge, Einstellungen) teilt sie mit der echten."""

    def __init__(self, app) -> None:
        self.__dict__["_app"] = app
        self.eingabe = Eingabe(app.opt.tastentabelle())
        self.flaeche = pygame.Surface((K.GAME_W, K.GAME_H))
        self.hochaufgeloest = []
        self.zeitlupe = 0.0

    def __getattr__(self, name):
        return getattr(self.__dict__["_app"], name)


_TEXTE: list = []          # wohin gerade gezeichnete Schrift geht (None: nirgends)


def _schrift_mitschreiben() -> None:
    """Was ein Rechner beim Zeichnen schreibt, merkt er sich (Hinweise wie
    "[E] HALTEN: STEUER UEBERNEHMEN")."""
    from dustfront.font import SCHRIFT
    # Am Haken selbst erkannt, nicht an einer Marke an der Schrift: ein Test,
    # der seinen eigenen Haken mit `del SCHRIFT.zeichnen` wieder wegnahm,
    # nahm diesen mit, und jede Probe danach las keinen Text mehr (0.34.207).
    if getattr(SCHRIFT.zeichnen, "_probe", False):
        return
    alt = SCHRIFT.zeichnen

    def zeichnen(ziel, text, *a, **kw):
        if _TEXTE and _TEXTE[-1] is not None:
            _TEXTE[-1].append(str(text))
        return alt(ziel, text, *a, **kw)
    zeichnen._probe = True
    SCHRIFT.zeichnen = zeichnen


class Rechner:
    """Ein Spielrechner: App-Huelle, Szene, Bildtakt."""

    def __init__(self, name: str, huelle: AppHuelle, fps: float, schwank: float, rnd) -> None:
        self.name = name
        self.app = huelle
        self.szene = None
        self.fps = float(fps)
        self.schwank = float(schwank)       # Anteil, um den ein Bild laenger/kuerzer dauert
        self.rnd = rnd
        self.naechstes = 0.0                # Uhrzeit des naechsten Bildes
        self._rest = 0.0
        self._post: list = []              # Ereignisse fuer das naechste Bild
        self.texte: list = []              # was im letzten Bild geschrieben wurde
        self.bilder = 0
        self.zeichnen_an = True

    # ---- Eingaben --------------------------------------------------------------
    def taste(self, name: str, an: bool) -> None:
        """Eine benannte Taste (`vor`, `nutzen`, `feuer` ...) druecken oder
        loslassen - als echtes Ereignis im naechsten Bild."""
        if name in MAUSTASTEN:
            art = pygame.MOUSEBUTTONDOWN if an else pygame.MOUSEBUTTONUP
            ev = pygame.event.Event(art, button=MAUSTASTEN[name], pos=(0, 0))
        else:
            codes = self.app.eingabe.tabelle.get(name) or ()
            if not codes:
                raise KeyError("keine Taste fuer %s" % name)
            art = pygame.KEYDOWN if an else pygame.KEYUP
            ev = pygame.event.Event(art, key=codes[0], mod=0, unicode="", scancode=0)
        self._post.append(ev)

    def tasten(self, namen, an: bool = True) -> None:
        for n in namen:
            self.taste(n, an)

    def maus_auf(self, welt_punkt) -> None:
        """Die Maus auf einen Punkt der Welt stellen (im naechsten Bild)."""
        if self.szene is not None and self.szene.kamera is not None:
            self.app.eingabe.maus.update(self.szene.kamera.zu_bild(pygame.Vector2(welt_punkt)))

    @property
    def ich(self):
        return getattr(self.szene, "ich", None)

    # ---- Ein Bild ----------------------------------------------------------------
    def bild(self, jetzt: float) -> None:
        """Ein Bild wie App.lauf: Ereignisse, Rechenschritte, Zeichnen."""
        dauer = (1.0 / self.fps) * (1.0 + self.rnd.uniform(-self.schwank, self.schwank))
        self.naechstes = jetzt + dauer
        e = self.app.eingabe
        e.neues_bild()
        post, self._post = self._post, []
        for ev in post:
            e.ereignis(ev)
            self.szene.ereignis(ev)
        self._rest += dauer
        schritte = 0
        while self._rest >= K.FIXED_DT and schritte < K.MAX_SCHRITTE:
            self.szene.schritt(K.FIXED_DT)
            self._rest -= K.FIXED_DT
            schritte += 1
        if self._rest >= K.FIXED_DT:
            self._rest = 0.0
        self.texte = []
        if self.zeichnen_an:
            _TEXTE.append(self.texte)
            try:
                self.app.flaeche.fill(K.C_VOID)
                self.szene.zeichnen(self.app.flaeche, min(1.0, max(0.0, self._rest / K.FIXED_DT)))
            finally:
                _TEXTE.pop()
        self.bilder += 1


class Leitung:
    """Verzoegert, was eine netz.Leitung abholt (nach der Uhr der Probe)."""

    def __init__(self, probe, leitung, rnd) -> None:
        self.probe = probe
        self.alt = leitung.holen
        self.warte: list = []
        self.letzte = 0.0
        self.rnd = rnd
        leitung.holen = self.holen

    def holen(self):
        p = self.probe
        jetzt = p.uhr
        for m in self.alt():
            t = jetzt + p.ping / 2.0 + self.rnd.uniform(-p.schwank, p.schwank)
            for a, b in p.aussetzer:
                if a <= t <= b:
                    t = b
            t = max(self.letzte, t)            # TCP: in Reihenfolge
            self.letzte = t
            self.warte.append((t, m))
        raus = [m for t, m in self.warte if t <= jetzt]
        self.warte = [(t, m) for t, m in self.warte if t > jetzt]
        return raus


import os as _os
# Je Prozess ein eigener Bereich: test_verhalten laeuft auf allen Kernen.
_PORT = [20000 + (_os.getpid() * 37) % 30000]


def _freier_port() -> int:
    while True:
        _PORT[0] += 1
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            s.bind(("", _PORT[0]))
            return _PORT[0]
        except OSError:
            continue
        finally:
            s.close()


def _gastgeber():
    """Ein Gastgeber auf einem freien Port. Zwischen dem Fragen und dem Aufmachen
    kann ihn ein anderer Prozess nehmen (Windows, 14 Laeufe zugleich): dann
    der naechste."""
    for _ in range(50):
        try:
            return netz.Gastgeber(_freier_port())
        except OSError:
            continue
    raise OSError("kein freier Port fuer die Gastprobe")


class Probe:
    """Gastgeber und ein Gast, jeder auf seinem Rechner, mit Leitung dazwischen."""

    def __init__(self, app, modus: str = "team", karte: str = "staubtal", regeln: dict | None = None,
                 ping: float = 0.12, schwank: float = 0.03, aussetzer=(), seed: int = 1,
                 wirt_fps: float = 60.0, gast_fps: float = 50.0, bild_schwank: float = 0.25,
                 vorlauf: float = 1.5, wirt_klasse=Gefecht, gast_klasse=Gefecht,
                 testmodus=None) -> None:
        """`wirt_klasse`, `gast_klasse`: eigene Szenen, die mitschreiben
        (gastspiegel.py). `testmodus`: eine Klasse von Testmodus - dann ist
        der Gastgeber der Testmodus, und alles aus seinem Spawner laesst sich
        vor einem echten Gast aufstellen."""
        from dustfront import regeln as R
        _schrift_mitschreiben()
        self.uhr = 0.0
        self.ping = float(ping)
        self.schwank = float(schwank)
        self.aussetzer = list(aussetzer)
        rnd = random.Random(seed)
        self.wirt = Rechner("WIRT", AppHuelle(app), wirt_fps, bild_schwank, random.Random(seed + 1))
        self.gast = Rechner("GAST", AppHuelle(app), gast_fps, bild_schwank, random.Random(seed + 2))
        if testmodus is not None:
            # Der Testmodus nimmt sonst immer dieselben Ports, und viele
            # Prozesse zugleich finden irgendwann keinen freien mehr.
            fest = K.TESTMODUS["port"]
            K.TESTMODUS["port"] = _freier_port()
            try:
                self.wirt.szene = testmodus(self.wirt.app, karte=karte)
            finally:
                K.TESTMODUS["port"] = fest
            port = self.wirt.szene.gastgeber.port
        else:
            wirt_netz = _gastgeber()
            port = wirt_netz.port
            self.wirt.szene = wirt_klasse(self.wirt.app, "WIRT", gastgeber=wirt_netz, modus=modus,
                                          seed=seed, karte=karte, regeln=dict(regeln or {}))
        self.gast.szene = gast_klasse(self.gast.app, "BESUCH", gast=netz.Gast("127.0.0.1:%d" % port),
                                      passwort=self.wirt.szene.passwort)
        # Verbinden ohne Verzoegerung (Lobby), dann die Runde mit den Regeln.
        for _ in range(40):
            self.wirt.szene.schritt(K.NETZ["takt"])
            self.gast.szene.schritt(K.NETZ["takt"])
        if testmodus is None:
            d = dict(R.vorgabe(), modus=modus, karte=karte, bots=0)
            d.update(regeln or {})
            self.wirt.szene._regeln_setzen(R.saeubern(d))
            # Der Gast hat das Willkommen schon gelesen, im Spiel wechseln die
            # Regeln nur mit einer neuen Runde: hier von Hand hinueber.
            self.gast.szene._regeln_setzen(R.saeubern(d))
        for _ in range(40):
            self.wirt.szene.schritt(K.NETZ["takt"])
            self.gast.szene.schritt(K.NETZ["takt"])
        self.leitungen = [Leitung(self, self.gast.szene.gast.leitung, random.Random(seed + 3))]
        for l in self.wirt.szene.gastgeber.leitungen.values():
            self.leitungen.append(Leitung(self, l, random.Random(seed + 4)))
        self.rnd = rnd
        self.laufen(vorlauf)

    @property
    def w(self):
        return self.wirt.szene

    @property
    def g(self):
        return self.gast.szene

    def wirt_von(self, k=None):
        """Der Kaempfer des Gasts beim Gastgeber."""
        return self.w.kaempfer.get(self.g.meine_nummer)

    def laufen(self, sek: float, je=None) -> None:
        """`sek` Sekunden Uhrzeit: jeder Rechner macht seine Bilder, wenn sie
        dran sind. `je(probe)` nach jedem Bild des Gasts."""
        ende = self.uhr + sek
        while True:
            naechster = min(self.wirt, self.gast, key=lambda r: r.naechstes)
            if naechster.naechstes > ende:
                break
            self.uhr = max(self.uhr, naechster.naechstes)
            naechster.bild(self.uhr)
            if je is not None and naechster is self.gast:
                je(self)
        self.uhr = ende

    def verlassen(self) -> None:
        for r in (self.gast, self.wirt):
            try:
                r.szene.verlassen()
            except Exception:
                pass
