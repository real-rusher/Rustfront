"""
DUSTFRONT - Die Seite FREUNDE (seit 0.34.240)
=============================================

Zwei Reiter: die Freundesliste (BEITRETEN, EINLADEN, austragen) und die
Einladungen. Was dahinter steckt und was davon echt ist, steht in freunde.py.

Beigetreten wird ueber die Lobbysuche (sitzung.LobbySuche.verbinden), damit es
nur einen Weg in eine fremde Lobby gibt - mit Kennwort, Ladebild und allem.
"""

from __future__ import annotations

import time

import pygame

from . import config as K
from . import freunde
from . import online
from . import serverliste
from . import ui
from .font import SCHRIFT
from .menues import Menue, _mitte

ZEILEN = 7                   # so viele stehen auf einmal da
HOEHE = 24                   # Abstand der Zeilen
PUNKT = {"einladung": K.C_TEAL, "anfrage": K.C_AMBER, "lobby": K.C_TEAL, "runde": K.C_AMBER, "online": K.C_TEAL}


class Kreuz(ui.Element):
    """Der kleine Knopf zum Austragen - fuer Text ist er zu schmal."""

    def zeichnen(self, ziel) -> None:
        rahmen, fuellung, schrift = ui.ZUSTAND_FARBEN[self.zustand()]
        ui.kasten(ziel, self.rect, rahmen, fuellung, 4)
        SCHRIFT.zeichnen(ziel, "X", self.rect.centerx, self.rect.centery - 3, schrift, 1, 1, "mitte")


class Freunde(Menue):
    titel = "FREUNDE"

    def __init__(self, app, gefecht=None, reiter: str = "liste", test: bool = False) -> None:
        self.gefecht = gefecht
        self.test = test                 # aus dem Testmodus: Beispiele auch angemeldet
        app.konto                        # laden, sonst weiss niemand, wer man ist
        self.dienst = app.freunde
        self.dienst.seite = self
        self.reiter = reiter
        self.blatt = 0
        self.tippt = False
        self.tafel = _mitte(460, 312)
        self.suche = serverliste.Suche(app)
        self._stand = None               # woran die Seite zuletzt gebaut wurde
        super().__init__(app)

    # ---- Was da ist ---------------------------------------------------
    def eintraege(self) -> list:
        if self.reiter == "post":
            return self.post()
        jetzt, opt = time.time(), self.app.opt
        if not self.netz:
            return freunde.liste(opt, self.suche.liste(), jetzt)
        if self.dienst.stand is None:
            return []
        return freunde.sortiert(freunde.vom_server(self.dienst.stand, opt)
                                + (freunde.beispiele(opt, jetzt) if self.test else []))

    def post(self) -> list:
        echt = freunde.post(self.dienst.stand) if self.netz and self.dienst.stand else []
        return echt + (freunde.SITZUNG.eingang(self.app.opt, time.time()) if self.mit_beispielen else [])

    @property
    def netz(self) -> bool:
        return self.dienst.aktiv

    @property
    def mit_beispielen(self) -> bool:
        return self.test or not self.netz

    def ich(self) -> str:
        from .sitzung import spielername
        return spielername(self.app)

    @property
    def feld(self):
        return next((e for e in self.elemente if isinstance(e, ui.Textfeld)), None)

    # ---- Aufbau -------------------------------------------------------
    def aufbauen(self) -> None:
        r = self.tafel
        x, b = r.x + 18, r.width - 36
        alt = getattr(self.feld, "wert", "")
        vorher = getattr(self.gewaehlt(), "name", "")
        post = self.post()
        neu = []
        for i, (name, text) in enumerate((("liste", "FREUNDE"), ("post", "EINLADUNGEN (%d)" % len(post)))):
            t = ui.Reiter((x + i * 116, r.y + 30, 112, 15), text, "reiter:" + name)
            t.aktiv = (name == self.reiter)
            neu.append(t)
        alle = self.eintraege()
        self.blatt = max(0, min(self.blatt, (len(alle) - 1) // ZEILEN))
        self.zeilen = alle[self.blatt * ZEILEN:(self.blatt + 1) * ZEILEN]
        for i, e in enumerate(self.zeilen):
            neu += self._zeilen_knoepfe(e, r.right - 18, r.y + 52 + i * HOEHE + 3)
        y = r.bottom - 60
        if self.reiter == "liste":
            neu.append(ui.Textfeld((x, y, b - 96, 17), "NAME", "name", wert=alt,
                                   laenge=24 if self.netz else K.NETZ["namenslaenge"], label_breite=44,
                                   erlaubt=lambda c: c.isalnum() or c in "-_"))
            neu.append(ui.Knopf((x + b - 90, y, 90, 17), "ANFRAGEN" if self.netz else "EINTRAGEN", "dazu"))
        if self.mit_beispielen:
            neu.append(ui.Schalter((x, y + 21, b - 96, 17), "BEISPIELFREUNDE (TEST)", "beispiele",
                                   bool(self.app.opt["freunde_beispiele"]), spalte=150))
        neu.append(ui.Knopf((x + b - 90, y + 21, 90, 17), "ZURÜCK", "zurueck"))
        self.elemente = neu
        if self.feld is None:
            self.tippt = False
        else:
            self.feld.aktiv = self.tippt
        # Die Liste baut sich neu, waehrend man sie liest: die Auswahl bleibt
        # auf demselben Knopf, nicht auf derselben Stelle.
        gleich = [i for i, e in enumerate(neu) if e.name == vorher and not e.gesperrt]
        self.wahl = gleich[0] if gleich else min(self.wahl, len(neu) - 1)

    def _zeilen_knoepfe(self, e: dict, rechts: int, y: int) -> list:
        art = "test" if e["test"] else "netz" if e["konto"] else "echt"
        ziel = "%s:%s" % (art, e["konto"] or e["name"])
        if self.reiter == "post":
            grund = freunde.hindernis(e)
            return [ui.Knopf((rechts - 156, y, 76, 17), grund or "ANNEHMEN", "annehmen:" + ziel, bool(grund)),
                    ui.Knopf((rechts - 76, y, 72, 17), "ABLEHNEN", "ablehnen:" + ziel)]
        raus = []
        # Aus der eigenen Lobby heraus laedt man ein, statt sie zu verlassen.
        gastgeber = art == "netz" and getattr(self.gefecht, "ist_gastgeber", False)
        if e["zustand"] == "lokal":
            raus.append(ui.Knopf((rechts - 108, y, 82, 17), "ANFRAGEN", "anfragen:" + ziel))
        elif e["zustand"] in ("lobby", "runde") and not gastgeber:
            grund = freunde.hindernis(e)
            raus.append(ui.Knopf((rechts - 108, y, 82, 17), grund or "BEITRETEN", "beitreten:" + ziel, bool(grund)))
        elif e["zustand"] not in ("offline", "gestellt"):
            wartet = e["test"] and e["name"] in freunde.SITZUNG.offen
            raus.append(ui.Knopf((rechts - 108, y, 82, 17), "WARTET ..." if wartet else "EINLADEN",
                                 "einladen:" + ziel, wartet))
        if not e["test"]:
            raus.append(Kreuz((rechts - 22, y, 18, 17), "weg:" + ziel))
        return raus

    # ---- Ablauf -------------------------------------------------------
    def schritt(self, dt: float) -> None:
        super().schritt(dt)
        if self.feld is not None:
            self.feld.schritt(dt)
        self.suche.schritt(dt)
        for name, kommt in freunde.SITZUNG.schritt(dt):
            self.sagen("TEST: %s %s" % (name, "WÜRDE JETZT ZU DIR KOMMEN" if kommt
                                        else "HAT GERADE KEINE ZEIT"), 5.0)
        stand = (self.reiter, self.netz, len(self.post()), repr(self.eintraege()), tuple(freunde.SITZUNG.offen))
        if stand != self._stand:
            self._stand = stand
            self.aufbauen()

    def verlassen(self) -> None:
        super().verlassen()
        self.suche.schliessen()
        if self.dienst.seite is self:
            self.dienst.seite = None

    def _sichern(self) -> None:
        self.app.opt.speichern()
        self.app.konto_sichern()

    def ausloesen(self, el) -> None:
        was, _, rest = el.name.partition(":")
        art, _, name = rest.partition(":")
        if was == "zurueck":
            self.zurueck()
        elif was == "reiter":
            self.reiter, self.blatt = rest, 0
            self.aufbauen()
        elif was == "dazu":
            self._eintragen()
        elif art == "netz":
            self._netz_ausloesen(was, el.name, rest.partition(":")[2])
        elif was == "anfragen":
            self.dienst.anfragen(name)
            self.sagen("FRAGE BEIM SERVER ...")
        elif was == "weg":
            if self.nachfragen(el.name, "NOCH EINMAL DRÜCKEN: %s AUSTRAGEN" % name):
                freunde.entfernen(self.app.opt, name)
                self._sichern()
                self.sagen("%s STEHT NICHT MEHR IN DER LISTE" % name)
                self.aufbauen()
        elif was in ("annehmen", "ablehnen"):
            freunde.SITZUNG.erledigen(name, time.time())
            self.aufbauen()
            self.sagen("ABGELEHNT" if was == "ablehnen" else self._nur_beispiel(name), 5.0)
        elif was == "beitreten":
            if art == "test":
                self.sagen(self._nur_beispiel(name), 5.0)
            else:
                self._beitreten(name)
        elif was == "einladen":
            self._einladen(name, art == "test")

    def _netz_ausloesen(self, was: str, knopf: str, konto: str) -> None:
        """Ein Knopf an jemandem, der vom Server kommt."""
        e = next((e for e in self.eintraege() if e["konto"] == konto), None)
        if e is None:
            return
        if was == "weg":
            text = "ANFRAGE ZURÜCKNEHMEN" if e["zustand"] == "gestellt" else "%s AUSTRAGEN" % e["name"]
            if self.nachfragen(knopf, "NOCH EINMAL DRÜCKEN: " + text):
                self.dienst.entfernen(konto)
        elif was == "beitreten":
            self._hingehen(e)
        elif was == "einladen":
            code = self._eigener_code()
            if code:
                self.dienst.einladen(konto, code)
        elif e["zustand"] == "anfrage":
            self.dienst.antworten(konto, was == "annehmen")
        else:
            self.dienst.einladung_weg(konto)
            if was == "annehmen":
                self._hingehen(e)
                return
        self.aufbauen()

    @staticmethod
    def _nur_beispiel(name: str) -> str:
        return "TEST: %s IST ERFUNDEN UND HAT KEINE ECHTE LOBBY" % name

    def geaendert(self, el) -> None:
        if el.name == "beispiele":
            self.app.opt["freunde_beispiele"] = bool(el.an)
            self._sichern()
            self.aufbauen()

    def _eintragen(self) -> None:
        wert = self.feld.wert if self.feld is not None else ""
        if self.netz:
            if not wert.strip():
                self.sagen("GIB ZUERST EINEN KONTONAMEN EIN")
                return
            self.feld.wert = ""
            self.dienst.anfragen(wert)
            self.sagen("FRAGE BEIM SERVER ...")
            return
        grund = freunde.hinzufuegen(self.app.opt, wert, self.ich())
        if grund:
            self.sagen(grund, 4.0)
            return
        self.feld.wert = ""
        self._sichern()
        self.sagen("EINGETRAGEN", 3.0)
        self.aufbauen()

    def _beitreten(self, name: str) -> None:
        e = next((e for e in self.eintraege() if e["name"] == name and not e["test"]), None)
        if e is None or e["lobby"] is None or freunde.hindernis(e):
            self.sagen("DIE LOBBY VON %s IST GERADE ZU" % name)
            return
        self._hingehen(e)

    def _hingehen(self, e: dict) -> None:
        if e["lobby"] is None or freunde.hindernis(e):
            return
        from .sitzung import LobbySuche
        suche = LobbySuche(self.app, self.gefecht)
        for f in suche.felder:
            if f.name == "adresse":
                f.wert = online.anzeige(e["lobby"]["adresse"]).lower()
        self.app.werfen()
        self.app.schieben(suche)
        if e["lobby"]["passwort"]:
            suche._feld_setzen([f.name for f in suche.felder].index("wort"))
            suche.sagen("DIESE LOBBY HAT EIN KENNWORT - GIB ES UNTEN EIN", 6.0)
        else:
            suche.verbinden(e["lobby"]["adresse"])

    def _einladen(self, name: str, test: bool) -> None:
        if test:
            freunde.SITZUNG.schicken(name)
            self.sagen("TEST: EINLADUNG AN %s ..." % name, 5.0)
            self.aufbauen()
            return
        # Ohne Server geht es nur ueber den Code: den schickt man selbst.
        code = self._eigener_code()
        if not code:
            return
        code = online.anzeige(code)
        if online.kopieren(code):
            self.sagen("CODE KOPIERT - SCHICK IHN AN %s" % name, 6.0)
        else:
            self.sagen("SCHICK %s DIESEN CODE: %s" % (name, code), 10.0)

    def _eigener_code(self) -> str:
        """Der Code der eigenen Lobby. Gibt es keinen, sagt die Seite, warum."""
        g = self.gefecht
        if g is None:
            self.sagen("MACH ZUERST EINE LOBBY AUF: LOBBY ERSTELLEN", 5.0)
        elif not g.ist_gastgeber:
            self.sagen("HIER KANN NUR DER GASTGEBER EINLADEN", 5.0)
        elif not g.gastgeber.code:
            from .sitzung import code_zeile
            self.sagen("NOCH KEIN CODE: %s" % code_zeile(g), 5.0)
        else:
            return g.gastgeber.code
        return ""

    # ---- Eingabe ------------------------------------------------------
    def _tippen_setzen(self, an: bool) -> None:
        self.tippt = bool(an and self.feld is not None)
        if self.feld is not None:
            self.feld.aktiv = self.tippt

    def taste(self, ev) -> None:
        if self.tippt:
            if ev.key == pygame.K_ESCAPE or ev.key == pygame.K_TAB:
                self._tippen_setzen(False)
                return
            if ev.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                self._eintragen()
                return
            if self.feld.tippen(ev):
                return
            self._tippen_setzen(False)
        if ev.key == pygame.K_TAB:
            self.reiter, self.blatt = ("post" if self.reiter == "liste" else "liste"), 0
            self.aufbauen()
            return
        if ev.key in (pygame.K_PAGEDOWN, pygame.K_PAGEUP):
            self.blatt += 1 if ev.key == pygame.K_PAGEDOWN else -1
            self.aufbauen()
            return
        if ev.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE) \
                and isinstance(self.gewaehlt(), ui.Textfeld):
            self._tippen_setzen(True)
            return
        super().taste(ev)

    def reiter_blaettern(self, d: int) -> None:
        self.reiter, self.blatt = ("post" if self.reiter == "liste" else "liste"), 0
        self.aufbauen()

    def maus_druck(self, pos) -> None:
        f = self.feld
        self._tippen_setzen(f is not None and f.rect.collidepoint(pos))
        if not self.tippt:
            super().maus_druck(pos)

    # ---- Bild ---------------------------------------------------------
    def inhalt_zeichnen(self, ziel) -> None:
        r = self.tafel
        for i, e in enumerate(self.zeilen):
            self._zeile_zeichnen(ziel, e, pygame.Rect(r.x + 18, r.y + 52 + i * HOEHE, r.width - 36, HOEHE - 2))
        if not self.zeilen:
            if self.netz and self.dienst.stand is None:
                texte = ("FREUNDE WERDEN GELADEN ..." if not self.dienst.fehler else "DER SERVER ANTWORTET NICHT.",
                         ui.kuerzen(self.dienst.fehler, r.width - 60), "")
            elif self.netz:
                texte = (("NICHTS DA.", "HIER STEHEN FREUNDSCHAFTSANFRAGEN UND EINLADUNGEN", "IN DIE LOBBY VON FREUNDEN.")
                         if self.reiter == "post" else
                         ("NOCH KEINE FREUNDE.", "SCHREIB UNTEN EINEN KONTONAMEN HINEIN UND FRAG AN.", ""))
            else:
                texte = (("KEINE EINLADUNGEN.", "VON ECHTEN FREUNDEN KOMMEN SIE NUR, WENN DU",
                      "BEIM KONTO ANGEMELDET BIST.")
                     if self.reiter == "post" else
                     ("NOCH KEINE FREUNDE EINGETRAGEN.", "SCHREIB UNTEN EINEN NAMEN HINEIN.", ""))
            for i, t in enumerate(texte):
                SCHRIFT.zeichnen(ziel, t, r.centerx, r.y + 100 + i * 12,
                                 K.C_MUTED if i == 0 else K.C_MUTED_DK, 1, 1, "mitte")
        alle = len(self.eintraege())
        if alle > ZEILEN:
            SCHRIFT.zeichnen(ziel, "SEITE %d/%d  [BILD HOCH/RUNTER]" % (self.blatt + 1, (alle - 1) // ZEILEN + 1),
                             r.right - 20, r.y + 34, K.C_MUTED_DK, 1, 1, "rechts")
        if self.reiter == "liste":
            if self.netz:
                text = "DEIN KONTONAME: %s" % str(self.app.konto.name).upper()
            elif serverliste.angemeldet_mit_server(self.app):
                text = "DU BIST %s. FREUNDE TRAGEN DIESEN NAMEN EIN." % self.ich()
            else:
                text = "MELDE DICH BEIM KONTO AN: DANN GEHEN ANFRAGEN UND EINLADUNGEN."
            SCHRIFT.zeichnen(ziel, text, r.x + 22, r.bottom - 72, K.C_MUTED_DK, 1)

    def _zeile_zeichnen(self, ziel, e: dict, r) -> None:
        pygame.draw.line(ziel, (34, 25, 18), (r.x, r.bottom), (r.right, r.bottom))
        y = r.centery - 3
        farbe = PUNKT.get(e["zustand"])
        punkt = pygame.Rect(r.x + 4, r.centery - 2, 5, 5)
        if farbe:
            pygame.draw.rect(ziel, farbe, punkt)
        else:
            pygame.draw.rect(ziel, K.C_MUTED_DK, punkt, 1)
        SCHRIFT.zeichnen(ziel, ui.kuerzen(e["name"], 70 if e["test"] else 106), r.x + 16, y, K.C_CREAM if farbe else K.C_MUTED, 1)
        if e["test"]:
            schild = pygame.Rect(r.x + 88, r.centery - 6, 30, 11)
            pygame.draw.rect(ziel, K.C_RUST, schild, 1)
            SCHRIFT.zeichnen(ziel, "TEST", schild.centerx, y, K.C_ORANGE, 1, 1, "mitte")
        knopf = 160 if self.reiter == "post" else 112
        SCHRIFT.zeichnen(ziel, ui.kuerzen(freunde.zustand_text(e), r.width - 128 - knopf),
                         r.x + 126, y, farbe or K.C_MUTED_DK, 1)

    def fusstext(self) -> str:
        return "[ENTER] AUSLÖSEN   [TAB] REITER   [ESC] ZURÜCK"
