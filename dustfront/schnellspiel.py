"""
DUSTFRONT - Schnelles Spiel (seit 0.34.239)
===========================================

Ein Knopf im Menue MEHRSPIELER: suchen, beitreten, spielen. Gewuenscht: "bau
das mal so das es nur offenen runden mit echten spielern beitritt."

**Was zaehlt.** Eine Lobby oder laufende Runde aus der Serverliste
(serverliste.py) oder, mit IM LAN SICHTBAR, aus dem eigenen Netz (lan.py), die

* dieselbe Version hat, einen Platz frei und kein Kennwort, und
* in der mindestens ein echter Spieler ist. Bots zaehlen nicht - schon die
  Ansage des Gastgebers laesst sie weg (Gefecht._ansage).

Zuerst kommt die mit den meisten echten Spielern, bei Gleichstand eine
laufende Runde vor einer wartenden Lobby.

**Nie eine Runde mit Bots als Ersatz.** Ist nichts offen, sucht es weiter und
bietet an, selbst eine Lobby aufzumachen.

**Keine eigene Lobby waehrend der Suche** (anders als LobbySuche). GRUND: Sie
hinge in der Serverliste aus, und zwei Suchende traeten einander bei - jeder
verliesse dabei genau die Lobby, in die der andere gerade will.

**Erst aufgenommen, dann umgestiegen.** Die Serverliste ist bis zu 90 Sekunden
alt: eine Lobby darin kann zu, voll oder nicht mehr erreichbar sein. Darum
laeuft das neue Gefecht zuerst unter dieser Tafel (Szene.weiterlaufen, ohne
Eingaben), und erst mit dem Willkommen des Gastgebers geht sie weg. Sagt er ab
oder antwortet er nicht, kommt die naechste Lobby dran.
"""

from __future__ import annotations

import time

import pygame

from . import config as K
from . import lan
from . import netz
from . import online
from . import serverliste
from . import sitzung
from . import ui
from .font import SCHRIFT
from .menues import Menue, _mitte


def passt(e: dict) -> bool:
    """Darf SCHNELLES SPIEL dieser Lobby beitreten?"""
    return (e.get("version") == K.VERSION and not e.get("passwort")
            and 1 <= e.get("spieler", 0) < e.get("hoechstens", 0))


def reihenfolge(liste: list) -> list:
    """Die passenden Lobbys, die beste zuerst."""
    return sorted((e for e in liste if passt(e)),
                  key=lambda e: (-e["spieler"], bool(e["lobby"]), bool(e.get("online"))))


class SchnellesSpiel(Menue):
    """Die Tafel waehrend der Suche. Sie tritt von selbst bei."""

    titel = "SCHNELLES SPIEL"
    deckt_zu = True              # darunter liegt hoechstens das halbe Gefecht

    def __init__(self, app) -> None:
        self.tafel = _mitte(380, 176)
        self.sucher = lan.Sucher() if sitzung._wahl(app, "lan_offen") else None
        self.online = serverliste.Suche(app)
        self.gesucht = 0.0           # Sekunden seit dem Beginn der Suche
        self.gesperrt: dict = {}     # Adresse -> bis wann nicht noch einmal
        self.ziel: dict | None = None    # die Lobby, die gerade dran ist
        self.angehalten = ""         # Grund, wenn Weitersuchen nichts bringt
        self._zugang = None
        self._gefecht = None         # das Gefecht vor dem Willkommen
        self._absage = False
        self._wartet = 0.0
        super().__init__(app)

    # ---- Aufbau --------------------------------------------------------
    def aufbauen(self) -> None:
        r = self.tafel
        breite = (r.width - 36 - 8) // 2
        y = r.bottom - 40
        self.elemente = [
            ui.Knopf((r.x + 18, y, breite, 19), "EIGENE LOBBY ÖFFNEN", "eigene"),
            ui.Knopf((r.x + 26 + breite, y, breite, 19), "ABBRECHEN", "zurueck")]
        if self.angehalten:
            self.elemente.insert(0, ui.Knopf((r.x + 18, y - 24, r.width - 36, 19),
                                             "NOCH EINMAL SUCHEN", "nochmal"))
        self.wahl = min(self.wahl, len(self.elemente) - 1)

    def ausloesen(self, el) -> None:
        if el.name == "zurueck":
            self.zurueck()
        elif el.name == "nochmal":
            self._anhalten("")
        elif el.name == "eigene":
            self._loslassen()
            if sitzung.eigene_lobby(self.app) is None:
                self.sagen("KEINE LOBBY MÖGLICH: ALLE PORTS SIND BELEGT", 5.0)

    def zurueck(self) -> None:
        self._loslassen()            # sonst bliebe das Gefecht allein liegen
        super().zurueck()

    # ---- Suchen --------------------------------------------------------
    def _liste(self) -> list:
        return ((self.sucher.liste() if self.sucher is not None else [])
                + self.online.liste())

    def kandidaten(self) -> list:
        jetzt = time.monotonic()
        return [e for e in reihenfolge(self._liste())
                if self.gesperrt.get(e["adresse"], 0.0) <= jetzt]

    def schritt(self, dt: float) -> None:
        super().schritt(dt)
        if self.sucher is not None:
            self.sucher.schritt(dt)
        self.online.schritt(dt)
        if self.angehalten:
            return
        if self._gefecht is not None:
            self._aufnahme_fuehren(dt)
        elif self._zugang is not None:
            self._zugang_fuehren()
        else:
            self._suchen(dt)

    def _suchen(self, dt: float) -> None:
        S = K.ONLINE["schnellspiel"]
        self.gesucht += dt
        # Erst beide Listen abwarten: sonst gewaenne immer das eigene Netz,
        # weil es schneller antwortet, und nicht die vollste Runde.
        if self.gesucht < (S["mindestens"] if self.online.geantwortet else S["warten"]):
            return
        frei = self.kandidaten()
        if not frei:
            return
        self.ziel = frei[0]
        code = online.code_lesen(self.ziel["adresse"])
        if code:
            self._zugang = online.Zugang(code)
            from .ladebild import zeigen_wenn_noetig
            zeigen_wenn_noetig(self.app)      # cloudflared erst laden (0.34.150)
        else:
            self._verbinden(self.ziel["adresse"])

    def _zugang_fuehren(self) -> None:
        z = self._zugang
        lud = getattr(z, "laedt", False)
        z.schritt()
        if z.fehler:
            self._zugang = None
            z.schliessen()
            if lud:
                # cloudflared kam nicht an (oder ESC im Ladebild): das liegt
                # nicht an dieser Lobby, bei der naechsten ginge es genauso.
                self.ziel = None
                self._anhalten(z.fehler)
            else:
                self._naechste()
        elif z.bereit:
            self._zugang = None
            self._verbinden(z.adresse, z)

    def _verbinden(self, adresse: str, zugang=None) -> None:
        from .mehrspieler import Gefecht
        gast = netz.Gast(adresse, zugang=zugang)
        if not gast.offen:
            gast.schliessen()
            self._naechste()
            return
        g = Gefecht(self.app, sitzung.spielername(self.app), gast=gast, heimkehr=True)
        g.wohin = online.anzeige(zugang.code) if zugang is not None else adresse
        # Vor dem Willkommen fuehrt "heim" nicht in die eigene Lobby, sondern
        # zur naechsten auf der Liste (_aufnahme_fuehren).
        g.heim = self._absagen
        self._absage = False
        self._wartet = 0.0
        self._gefecht = g
        self.app.stapel.insert(self.app.stapel.index(self), g)
        g.betreten()

    def _absagen(self, hinweis: str = "") -> None:
        self._absage = True

    def _aufnahme_fuehren(self, dt: float) -> None:
        g = self._gefecht
        self._wartet += dt
        if g.aufgenommen:
            self._gefecht = None
            del g.heim               # ab jetzt wieder die eigene Lobby
            code = online.code_lesen(self.ziel["adresse"])
            if code:
                self.app.opt["letzter_code"] = code
                self.app.opt["letzter_code_zeit"] = int(time.time())
                self.app.opt.speichern()
            g.melden("DU SPIELST BEI %s" % self.ziel["name"], 5.0)
            self.app.werfen()        # die Tafel weg, das Gefecht liegt frei
        elif (self._absage or g.versionsfehler is not None
              or self._wartet > K.ONLINE["schnellspiel"]["aufnahme"]):
            self._naechste()

    def _naechste(self) -> None:
        """Diese Lobby ging nicht: eine Weile auslassen und weitersuchen."""
        if self.ziel is not None:
            self.gesperrt[self.ziel["adresse"]] = (
                time.monotonic() + K.ONLINE["schnellspiel"]["sperre"])
        self._loslassen()

    def _loslassen(self) -> None:
        self.ziel = None
        g, self._gefecht = self._gefecht, None
        if g is not None:
            if g in self.app.stapel:
                self.app.stapel.remove(g)
            g.verlassen()
        z, self._zugang = self._zugang, None
        if z is not None:
            z.schliessen()

    def _anhalten(self, grund: str) -> None:
        self.angehalten = grund
        self.aufbauen()

    def verlassen(self) -> None:
        super().verlassen()
        self._loslassen()
        if self.sucher is not None:
            self.sucher.schliessen()
        self.online.schliessen()

    # ---- Bild ----------------------------------------------------------
    def stand(self) -> tuple:
        """Zwei Zeilen: was gerade passiert, und was man dazu wissen will."""
        if self.angehalten:
            return "SUCHE ANGEHALTEN", self.angehalten
        if self.ziel is not None:
            n = self.ziel["spieler"]
            return ("TRITT BEI: %s" % self.ziel["name"],
                    "%s, %s" % ("IN DER LOBBY" if self.ziel["lobby"]
                                else self.ziel["modus"] or "RUNDE LÄUFT",
                                "1 SPIELER" if n == 1 else "%d SPIELER" % n))
        if self.gesucht < K.ONLINE["schnellspiel"]["warten"]:
            return "SUCHE OFFENE RUNDEN ...", "NUR MIT ECHTEN SPIELERN"
        if not self.online.gelesen and self.online.geantwortet:
            return "SUCHE WEITER ...", self.online.zustand
        if any(e["version"] != K.VERSION for e in self._liste()):
            return "KEINE PASSENDE RUNDE OFFEN", "ES GIBT WELCHE, ABER MIT EINER ANDEREN VERSION DES SPIELS."
        return "GERADE IST KEINE RUNDE OFFEN", "ES WIRD WEITER GESUCHT, DU TRITTST VON SELBST BEI."

    def zeichnen(self, ziel, alpha: float) -> None:
        ziel.fill(K.C_VOID)
        super().zeichnen(ziel, alpha)

    def inhalt_zeichnen(self, ziel) -> None:
        r = self.tafel
        oben, unten = self.stand()
        SCHRIFT.zeichnen(ziel, ui.kuerzen(oben, r.width // 2 - 20), r.centerx, r.y + 42,
                         K.C_RED if self.angehalten else K.C_AMBER, 2, ausrichtung="mitte")
        SCHRIFT.zeichnen(ziel, ui.kuerzen(unten, r.width - 40), r.centerx, r.y + 64,
                         K.C_MUTED, 1, ausrichtung="mitte")
        if self.angehalten:
            return
        # Ein wandernder Block: es tut sich etwas, auch wenn nichts da ist.
        balken = pygame.Rect(r.x + 60, r.y + 80, r.width - 120, 6)
        ui.kasten(ziel, balken, K.C_MUTED_DK, (12, 9, 7), 2)
        innen = balken.inflate(-4, -4)
        x = innen.x + int((self.zeit * 90) % (innen.width + 40)) - 40
        pygame.draw.rect(ziel, K.C_AMBER, pygame.Rect(x, innen.y, 40, innen.height).clip(innen))
        if self.ziel is not None:
            return
        # In der Serverliste haengt nur aus, wer angemeldet ist (serverliste.py).
        SCHRIFT.zeichnen(ziel, "MACHST DU EINE LOBBY AUF, KÖNNEN ANDERE DICH FINDEN."
                         if serverliste.angemeldet_mit_server(self.app)
                         else "MIT KONTO FINDEN ANDERE AUCH DEINE EIGENE LOBBY.",
                         r.centerx, r.y + 104, K.C_MUTED_DK, 1, ausrichtung="mitte")

    def fusstext(self) -> str:
        return "[ENTER] WÄHLEN   [ESC] ABBRECHEN"
