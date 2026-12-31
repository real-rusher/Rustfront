"""
DUSTFRONT - Pausenmenue, Einstellungen, Steuerung, Mitwirkende
==============================================================

Vier Szenen, die alle dasselbe Muster haben:

    Tafel mit Eckwinkeln  ->  Kopfzeile  ->  Liste von Elementen  ->  Fusszeile

Alle liegen als Szene **ueber** dem Spiel, nicht statt ihm. `deckt_zu = False`
heisst: das Spiel wird weiter gezeichnet, nur eingefroren und abgedunkelt. Man
sieht also die Welle, in der man steckt, waehrend man am Ton dreht.

Bedient wird alles zweifach, mit Maus und mit Tastatur. Wer im Gefecht Escape
drueckt, will nicht erst die Maus suchen muessen; wer im Menue ist, will
klicken. Pfeiltasten waehlen, Enter bestaetigt, Links und Rechts aendern den
Wert der gewaehlten Zeile, Escape geht eine Ebene zurueck.

Gespeichert wird sofort bei jeder Aenderung, nicht erst beim Verlassen. Ein
Absturz oder ein hartes Beenden kostet damit keine Einstellung.
"""

from __future__ import annotations

import math

import pygame

from . import art_figuren as figuren
from . import config as K
from . import einstellungen as E
from . import pfade
from . import ui
from .core import Szene
from .font import SCHRIFT

# ══════════════════════════════════════════════════ Masse

TAFEL_GROSS = pygame.Rect(64, 30, 512, 300)
# Einstellungen und Steuerung (seit 0.32): fast das ganze Bild. Fuenf
# Reiter und die Tastenbelegung in zwei Spalten passen sonst nicht, und
# beim Wechsel zwischen den Reitern soll die Tafel nicht springen.
TAFEL_BREIT = pygame.Rect(16, 10, 608, 340)
ZEILE_H = 16
ZEILE_ABSTAND = 4


def _umbrechen(text: str, breite: int) -> list:
    """Woerter zu Zeilen, die in `breite` Pixel passen (Schrift 1)."""
    zeilen, jetzt = [], ""
    for wort in text.split():
        probe = (jetzt + " " + wort).strip()
        if jetzt and SCHRIFT.breite(probe) > breite:
            zeilen.append(jetzt)
            jetzt = wort
        else:
            jetzt = probe
    if jetzt:
        zeilen.append(jetzt)
    return zeilen


def _mitte(breite: int, hoehe: int) -> pygame.Rect:
    return pygame.Rect((K.GAME_W - breite) // 2, (K.GAME_H - hoehe) // 2,
                       breite, hoehe)


class Menue(Szene):
    """Gemeinsames Verhalten: Tastaturauswahl, Maus, Klang, Zurueck.

    Die Unterklassen bauen nur ihre Elementliste in `aufbauen()` und
    beantworten in `ausloesen(el)`, was ein Druck auf ein Element bedeutet.
    """

    deckt_zu = False
    titel = ""
    unterzeile = ""

    def __init__(self, app) -> None:
        super().__init__(app)
        self.elemente: list[ui.Element] = []
        self.wahl = 0
        self.zeit = 0.0
        self.meldung = ""
        self.meldung_rest = 0.0
        self.aufbauen()

    # ---- Von den Unterklassen zu fuellen -----------------------------
    def aufbauen(self) -> None:
        pass

    def ausloesen(self, el: ui.Element) -> None:
        pass

    def geaendert(self, el: ui.Element) -> None:
        """Ein Regler, Schalter oder eine Wahl hat einen neuen Wert."""

    def inhalt_zeichnen(self, ziel) -> None:
        pass

    # ---- Hilfen ------------------------------------------------------
    def klang(self, name: str, laut: float = 0.7) -> None:
        self.app.klaenge.spielen(name, laut)

    def sagen(self, text: str, dauer: float = 2.6) -> None:
        self.meldung = text
        self.meldung_rest = dauer

    def nachfragen(self, was: str, text: str) -> bool:
        """Erst beim zweiten Druck auf dasselbe True (seit 0.34.227): was
        sich nicht zurueckholen laesst, soll kein Klick daneben ausloesen."""
        jetzt = self.zeit
        alt, ab = self.__dict__.get("_frage", ("", -99.0))
        if alt == was and jetzt - ab <= K.KOMFORT["frage"]:
            self._frage = ("", -99.0)
            return True
        self._frage = (was, jetzt)
        self.sagen(text, K.KOMFORT["frage"])
        return False

    @property
    def waehlbar(self) -> list[ui.Element]:
        return [e for e in self.elemente if not e.gesperrt]

    def wahl_schieben(self, d: int) -> None:
        w = self.waehlbar
        if not w:
            return
        jetzt = self.elemente[self.wahl] if 0 <= self.wahl < len(self.elemente) else None
        i = w.index(jetzt) if jetzt in w else 0
        neu = w[(i + d) % len(w)]
        self.wahl = self.elemente.index(neu)
        self.klang("menue", 0.35)

    def gewaehlt(self) -> ui.Element | None:
        if 0 <= self.wahl < len(self.elemente):
            return self.elemente[self.wahl]
        return None

    def zurueck(self) -> None:
        self.app.werfen()

    # ---- Ablauf ------------------------------------------------------
    def betreten(self) -> None:
        self.app.eingabe.alles_loslassen()
        w = self.waehlbar
        if w and self.elemente[self.wahl].gesperrt:
            self.wahl = self.elemente.index(w[0])

    def verlassen(self) -> None:
        self.app.eingabe.alles_loslassen()

    def schritt(self, dt: float) -> None:
        self.zeit += dt
        self.meldung_rest = max(0.0, self.meldung_rest - dt)
        if self.meldung_rest <= 0:
            self.meldung = ""
        maus = self.app.zu_spiel(pygame.mouse.get_pos())
        for i, el in enumerate(self.elemente):
            if el.maus(maus):
                self.wahl = i
            if isinstance(el, ui.Regler) and el.zieht:
                alt = el.wert
                el.wert = el.aus_x(int(maus.x))
                if el.wert != alt:
                    self.geaendert(el)

    def ereignis(self, ev) -> None:
        if ev.type == pygame.KEYDOWN:
            self.taste(ev)
        elif ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
            self.maus_druck(self.app.zu_spiel(ev.pos))
        elif ev.type == pygame.MOUSEBUTTONUP and ev.button == 1:
            for el in self.elemente:
                if isinstance(el, ui.Regler) and el.zieht:
                    el.zieht = False
                    self.geaendert(el)
                el.gedrueckt = False
        elif ev.type == pygame.MOUSEWHEEL:
            el = self.gewaehlt()
            if isinstance(el, (ui.Regler,)):
                el.aendern(1 if ev.y > 0 else -1)
                self.geaendert(el)
            elif isinstance(el, ui.Wahl):
                el.blaettern(1 if ev.y > 0 else -1)
                self.geaendert(el)
            else:
                self.wahl_schieben(-1 if ev.y > 0 else 1)

    def taste(self, ev) -> None:
        if ev.key == pygame.K_ESCAPE:
            self.klang("menue", 0.4)
            self.zurueck()
            return
        if ev.key in (pygame.K_UP, pygame.K_w):
            self.wahl_schieben(-1)
        elif ev.key in (pygame.K_DOWN, pygame.K_s):
            self.wahl_schieben(1)
        elif ev.key in (pygame.K_LEFT, pygame.K_a, pygame.K_RIGHT, pygame.K_d):
            d = -1 if ev.key in (pygame.K_LEFT, pygame.K_a) else 1
            el = self.gewaehlt()
            if isinstance(el, ui.Regler):
                el.aendern(d)
                self.geaendert(el)
            elif isinstance(el, ui.Wahl):
                el.blaettern(d)
                self.geaendert(el)
            elif isinstance(el, ui.Schalter):
                el.an = not el.an
                self.geaendert(el)
            elif isinstance(el, ui.Reiter):
                self.reiter_blaettern(d)
        elif ev.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
            el = self.gewaehlt()
            if el is not None and not el.gesperrt:
                self.klang("menue_ok", 0.6)
                if isinstance(el, ui.Schalter):
                    el.an = not el.an
                    self.geaendert(el)
                elif isinstance(el, ui.Wahl):
                    el.blaettern(1)
                    self.geaendert(el)
                else:
                    self.ausloesen(el)

    def reiter_blaettern(self, d: int) -> None:
        pass

    def maus_druck(self, pos) -> None:
        for el in self.elemente:
            if el.gesperrt:
                continue
            if isinstance(el, ui.Regler):
                if el.rect.collidepoint(pos):
                    el.zieht = True
                    el.wert = el.aus_x(int(pos.x))
                    self.geaendert(el)
                    self.klang("menue", 0.3)
                    return
            elif isinstance(el, ui.Wahl):
                if el.klick(pos):
                    self.geaendert(el)
                    self.klang("menue", 0.4)
                    return
            elif isinstance(el, ui.Schalter):
                if el.rect.collidepoint(pos):
                    el.an = not el.an
                    self.geaendert(el)
                    self.klang("menue_ok", 0.5)
                    return
            elif el.klick(pos):
                el.gedrueckt = True
                self.klang("menue_ok", 0.6)
                self.ausloesen(el)
                return

    # ---- Bild --------------------------------------------------------
    @property
    def oben_auf(self) -> bool:
        """Liegt noch ein Menue darueber, zeichnet dieses hier gar nichts.

        Sonst staffelten sich zwei Schleier und zwei Tafeln uebereinander,
        und das Bild wuerde mit jeder Ebene dunkler und unruhiger.
        """
        return self.app.oben is self

    def zeichnen(self, ziel, alpha: float) -> None:
        if not self.oben_auf:
            return
        ui.schleier(ziel, 178)
        self.rahmen_zeichnen(ziel)
        for i, el in enumerate(self.elemente):
            el.ueber = (i == self.wahl) and not el.gesperrt
            el.zeichnen(ziel)
        self.inhalt_zeichnen(ziel)
        self.fuss_zeichnen(ziel)

    def rahmen_zeichnen(self, ziel) -> None:
        r = getattr(self, "tafel", TAFEL_GROSS)
        ui.tafel(ziel, r)
        if self.titel:
            SCHRIFT.zeichnen(ziel, self.titel, r.centerx, r.y + 8, K.C_AMBER, 2,
                             2, "mitte")
            pygame.draw.line(ziel, K.C_MUTED_DK, (r.x + 18, r.y + 24),
                             (r.right - 19, r.y + 24))
        if self.unterzeile:
            SCHRIFT.zeichnen(ziel, self.unterzeile, r.centerx, r.y + 28,
                             K.C_MUTED, 1, 1, "mitte")

    def fuss_zeichnen(self, ziel) -> None:
        r = getattr(self, "tafel", TAFEL_GROSS)
        if self.meldung:
            SCHRIFT.zeichnen(ziel, self.meldung, r.centerx, r.bottom - 13,
                             K.C_TEAL, 1, 1, "mitte")
            return
        hinweis = self.fusstext()
        if hinweis:
            SCHRIFT.zeichnen(ziel, hinweis, r.centerx, r.bottom - 13,
                             K.C_MUTED_DK, 1, 1, "mitte")

    def fusstext(self) -> str:
        return "[PFEILE] WÄHLEN   [ENTER] ÖFFNEN   [ESC] ZURÜCK"


# ══════════════════════════════════════════════════════════════════
# Pause
# ══════════════════════════════════════════════════════════════════

# Was ein Eintrag der Pause tut (seit 0.34.79) - rechts unter dem Stand.
PAUSE_HILFE = {
    "weiter": "ZURÜCK INS SPIEL.",
    "ausruestung": "KLASSE, WAFFEN UND AUSSEHEN WÄHLEN.",
    "konto": "ANMELDEN, ANLEGEN UND DEINE ZAHLEN ANSEHEN.",
    "kosmetik": "TON UND BILD DEINER BLENDGRANATE BEARBEITEN.",
    "shop": "FIGUREN, LEUCHTSPUREN, KAPSELN. EINE DEMO: KEIN ECHTES GELD.",
    "kino": "ALLE ZWISCHENSEQUENZEN ZUM NACHSEHEN.",
    "opt": "BILD, TON, GRAFIK, TASTEN, BARRIEREFREIHEIT UND NETZ.",
    "tasten": "ALLE TASTEN ANSEHEN UND ÄNDERN.",
    "credits": "WER DAS SPIEL GEMACHT HAT.",
    "raus": "BEENDET DIE RUNDE. DEIN STAND GEHT VERLOREN.",
}


class Pause(Menue):
    """Was man sieht, wenn man mitten im Spiel Escape drueckt.

    Seit 0.32 wie das Pausenmenue im Gefecht (mehrspieler.py), nach dem
    Vorbild von Helldivers 2: eine dunkle Spalte links, in der die
    Eintraege nacheinander aufklappen, rechts eine kleine Tafel mit dem
    Stand. Das Spiel bleibt daneben sichtbar.
    """

    titel = "PAUSE"
    SPALTE = 230

    def __init__(self, app, spiel) -> None:
        self.spiel = spiel
        self.tafel = pygame.Rect(0, 0, self.SPALTE, K.GAME_H)
        super().__init__(app)

    def aufbauen(self) -> None:
        # "AUFGEBEN" hiess bis 0.34.78, was das Spiel beendet - vom
        # Hauptmenue aus fuehrt es aber dorthin zurueck. Jetzt sagt der
        # Eintrag, wohin.
        raus = ("ZUM HAUPTMENÜ" if getattr(self.app, "hauptmenue", False)
                else "SPIEL BEENDEN")
        eintraege = [
            ("FORTSETZEN", "weiter"),
            ("AUSRÜSTUNG", "ausruestung"),
            ("KONTO", "konto"),
            ("KOSMETIK", "kosmetik"),
            ("SHOP (DEMO)", "shop"),
            ("KINO", "kino"),
            ("EINSTELLUNGEN", "opt"),
            ("STEUERUNG", "tasten"),
            ("MITWIRKENDE", "credits"),
            (raus, "raus"),
        ]
        self.elemente = [
            ui.SpaltenKnopf((16, 76 + i * 22, self.SPALTE - 30, 19), text, name,
                            nr=i, gehen=(name == "raus"))
            for i, (text, name) in enumerate(eintraege)
        ]

    def ausloesen(self, el) -> None:
        if el.name == "weiter":
            self.zurueck()
        elif el.name == "konto":
            self.app.schieben(Anmeldung(self.app))
        elif el.name == "ausruestung":
            self.app.schieben(Ausruestung(self.app))
        elif el.name == "kosmetik":
            from .kosmetik_bearbeiten import KosmetikBearbeiten
            self.app.schieben(KosmetikBearbeiten(self.app))
        elif el.name == "shop":
            from .ladenseite import Shop
            self.app.schieben(Shop(self.app))
        elif el.name == "kino":
            from .kinoseite import KinoSeite
            self.app.schieben(KinoSeite(self.app))
        elif el.name == "opt":
            self.app.schieben(Einstellungen(self.app))
        elif el.name == "tasten":
            self.app.schieben(Steuerung(self.app))
        elif el.name == "credits":
            self.app.schieben(Mitwirkende(self.app))
        elif el.name == "raus":
            if self.nachfragen("raus", "NOCH EINMAL DRÜCKEN: AUFHÖREN"):
                self.app.laeuft = False

    def ereignis(self, ev) -> None:
        # Rechtsklick geht zurueck wie Esc - wie im Gefecht.
        if ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 3:
            self.klang("menue", 0.4)
            self.zurueck()
            return
        super().ereignis(ev)

    def zeichnen(self, ziel, alpha: float) -> None:
        if not self.oben_auf:
            return
        ui.schleier(ziel, 110)
        spalte = pygame.Surface((self.SPALTE, K.GAME_H), pygame.SRCALPHA)
        spalte.fill((9, 6, 5, 246))
        ziel.blit(spalte, (0, 0))
        pygame.draw.line(ziel, K.C_MUTED_DK, (self.SPALTE, 0),
                         (self.SPALTE, K.GAME_H))
        auf = ui.aufklappen(self.zeit, 0)
        SCHRIFT.zeichnen(ziel, "PAUSE", 16 - int((1 - auf) * 20), 20,
                         K.C_AMBER, 3)
        SCHRIFT.zeichnen(ziel, "DAS SPIEL IST ANGEHALTEN", 16, 48, K.C_MUTED, 1)
        pygame.draw.line(ziel, K.C_MUTED_DK, (16, 62), (self.SPALTE - 14, 62))
        for i, el in enumerate(self.elemente):
            el.ueber = (i == self.wahl) and not el.gesperrt
            el.seit = self.zeit
            el.zeichnen(ziel)
        self.inhalt_zeichnen(ziel)
        text = self.meldung or "MAUS ODER PFEILE, ENTER"
        SCHRIFT.zeichnen(ziel, text, 16, K.GAME_H - 30,
                         K.C_TEAL if self.meldung else K.C_MUTED_DK, 1)
        SCHRIFT.zeichnen(ziel, "[ESC] ODER RECHTSKLICK: WEITER", 16,
                         K.GAME_H - 19, K.C_MUTED_DK, 1)

    def inhalt_zeichnen(self, ziel) -> None:
        p = ui.aufklappen(self.zeit, 2)
        if p <= 0.0:
            return
        s = self.spiel
        r = pygame.Rect(K.GAME_W - 200 + int((1.0 - p) * 40), 20, 182, 70)
        ui.kasten(ziel, r, K.C_MUTED_DK, (12, 9, 7), 5)
        SCHRIFT.zeichnen(ziel, "WELLE %d" % s.welle, r.x + 10, r.y + 8,
                         K.C_AMBER, 2)
        SCHRIFT.zeichnen(ziel, "SCHROTT %d" % s.held.punkte, r.x + 10,
                         r.y + 28, K.C_MUTED, 1)
        SCHRIFT.zeichnen(ziel, "EBENE %d" % s.held.ebene, r.x + 10, r.y + 38,
                         K.C_MUTED, 1)
        SCHRIFT.zeichnen(ziel, "%s %s" % (K.PHASE, K.VERSION), r.x + 10,
                         r.y + 54, K.C_MUTED_DK, 1)
        # Was der gewaehlte Eintrag tut (seit 0.34.79), wie im Gefecht.
        el = self.gewaehlt()
        text = PAUSE_HILFE.get(getattr(el, "name", ""), "")
        if text:
            zeilen = _umbrechen(text, r.width - 20)
            h = 16 + 10 * len(zeilen)
            k = pygame.Rect(r.x, r.bottom + 8, r.width, h)
            ui.kasten(ziel, k, K.C_MUTED_DK, (12, 9, 7), 5)
            for i, z in enumerate(zeilen):
                SCHRIFT.zeichnen(ziel, z, k.x + 10, k.y + 8 + i * 10, K.C_TEAL, 1)

    def fusstext(self) -> str:
        return "[ESC] WEITERSPIELEN"


# ══════════════════════════════════════════════════════════════════
# Einstellungen
# ══════════════════════════════════════════════════════════════════

# Was die gewaehlte Zeile bewirkt, in zwei bis drei kurzen Saetzen. Steht
# hier und nicht im Elementnamen, damit die Erklaerung wachsen kann, ohne
# dass das Menue umgebaut werden muss.
HILFE = {
    "_": ["ZEILE WÄHLEN, UM MEHR ZU ERFAHREN."],
    "fenstermodus": [
        "FENSTER LÄSST SICH VERSCHIEBEN UND IN DER GRÖSSE ZIEHEN.",
        "RANDLOS FÜLLT DEN BILDSCHIRM, ALT+TAB BLEIBT SCHNELL.",
        "VOLLBILD HAT DEN BILDSCHIRM FÜR SICH ALLEIN.",
    ],
    "aufloesung": [
        "GRÖSSE DES FENSTERS. IM VOLLBILD GILT DIE DES BILDSCHIRMS.",
        "DAS SPIEL RECHNET IMMER MIT 640 X 360 UND VERGRÖSSERT DANN.",
    ],
    "bildrate": [
        "HÖCHSTENS SO VIELE BILDER JE SEKUNDE.",
        "UNBEGRENZT IST FLÜSSIGER, EINE GRENZE SCHONT AKKU UND LÜFTER.",
        "DAS TEMPO DES SPIELS ÄNDERT SICH DADURCH NICHT.",
    ],
    "pixelraster": [
        "FÜLLT DAS FENSTER: NUTZT DEN GANZEN PLATZ, KANN LEICHT FLIMMERN.",
        "GANZE PIXEL: GESTOCHEN SCHARF, ABER AUSSEN BLEIBT EIN SCHWARZER",
        "RAND, WENN DAS FENSTER KEINE 2-, 3- ODER 4-FACHE GRÖSSE HAT.",
        "FÜLLT, OHNE FLIMMERN: GLÄTTET KRUMME GRÖSSEN WIE 1440 X 900.",
        "ETWAS WEICHER UND KOSTET LEISTUNG.",
    ],
    "grafikkarte": [
        "AN: DIE GRAFIKKARTE VERGRÖSSERT DAS BILD. DAS MACHT DAS SPIEL",
        "SCHNELLER, VOR ALLEM IN GROSSEN FENSTERN UND IM VOLLBILD.",
        "AUS: DER PROZESSOR MACHT ES. AUF SEHR SCHWACHEN GRAFIKCHIPS",
        "KANN DAS SCHNELLER SEIN.",
    ],
    "gpu_bild": [
        "BRAUCHT GPU SKALIERT. DIE GRAFIKKARTE SETZT DANN DAS GANZE BILD",
        "ZUSAMMEN. DAS ENTLASTET DEN PROZESSOR, VOR ALLEM IN GROSSEN",
        "FENSTERN UND MIT BESTE QUALITÄT.",
        "FLACKERT ES ODER WIRD ES LANGSAMER: AUSSCHALTEN.",
    ],
    "opengl": [
        "NEU, NOCH IN ARBEIT: DIE GRAFIKKARTE ZEICHNET DAS GANZE GEFECHT.",
        "VIEL SCHNELLER, VOR ALLEM HERAUSGEZOOMT UND BEI ATOMSCHLÄGEN.",
        "BRAUCHT MODERNGL (KOMMT MIT DER STARTDATEI). GEHT ES NICHT,",
        "ZEICHNET DER PROZESSOR WIE BISHER. F3 ZEIGT, WAS GERADE LÄUFT.",
    ],
    "maus_halten": [
        "BEIM SPIELEN BLEIBT DIE MAUS IM FENSTER. GUT MIT ZWEI BILDSCHIRMEN.",
        "IN JEDEM MENÜ UND BEIM WECHSEL DES FENSTERS IST SIE SOFORT FREI.",
        "IM VOLLBILD: NUR IM VOLLBILD UND RANDLOS.",
    ],
    "fadenkreuz": [
        "WOMIT DU IM GEFECHT ZIELST. IN MENÜS BLEIBT ES DER MAUSPFEIL.",
        "DARUNTER SIEHST DU ES AUF SAND, AUF SCHNEE UND BEI NACHT.",
        "WIRD IM KONTO GESPEICHERT.",
    ],
    "fadenkreuz_farbe": ["NIMM EINE, DIE DU AUF JEDEM BODEN SOFORT FINDEST."],
    "fadenkreuz_groesse": ["AUF GROSSEN BILDSCHIRMEN IST GROSS LEICHTER ZU FINDEN."],
    "ton_hintergrund": [
        "AUS: TON UND MUSIK VERSTUMMEN, SOLANGE EIN ANDERES FENSTER VORN IST.",
        "AN: DU HÖRST WEITER, WAS IM GEFECHT PASSIERT.",
    ],
    "leistung_zeigen": [
        "ZEIGT OBEN RECHTS DIE BILDER JE SEKUNDE UND, ALS GAST, DEN PING:",
        "WIE VIELE TAUSENDSTEL EINE NACHRICHT ZUM GASTGEBER UND ZURÜCK",
        "BRAUCHT. UNTER 80 MERKST DU NICHTS. IM SPIEL SCHALTET F3 UM.",
    ],
    "ton_gesamt": ["DIE LAUTSTÄRKE VON ALLEM ZUSAMMEN."],
    "ton_effekte": [
        "SCHÜSSE, SCHRITTE, EINSCHLÄGE.",
        "DER REGLER GESAMT GILT ZUSÄTZLICH.",
    ],
    "ton_musik": [
        "DIE MUSIK IST IM MENÜ RUHIG UND WIRD IM GEFECHT LAUTER,",
        "JE MEHR LOS IST.",
    ],
    "probe": ["SPIELT EINEN SCHUSS AB, DAMIT DU DIE LAUTSTÄRKE HÖRST."],
    "vignette": ["DUNKLERE ECKEN, DIE DEN BLICK ZUR MITTE LENKEN."],
    "zoom_hochaufloesend": [
        "ZEICHNET DIE WELT IN DER VOLLEN AUFLÖSUNG DES FENSTERS.",
        "SCHÄRFER, UND FIGUR UND FAHRZEUG ZITTERN NICHT. GILT SOFORT.",
        "BRAUCHT MEHR LEISTUNG, MIT BILD AUF DER GPU DEUTLICH WENIGER.",
    ],
    "bildschirm_ruckeln": [
        "WIE STARK DAS BILD BEI EXPLOSIONEN UND TREFFERN WACKELT.",
        "ES ZÄHLT NUR, WAS NAH UND AUF DEINER EBENE PASSIERT.",
        "BEI 0 STEHT DAS BILD VÖLLIG STILL.",
        "WIRD IM KONTO GESPEICHERT.",
    ],
    "obere_ebenen": [
        "ZEIGT IM MEHRSPIELER DIE ETAGE ÜBER DIR, SOBALD EINE RUNDE",
        "BEGINNT. PLATEAUS SIEHST DU IMMER. IN DER RUNDE SCHALTET Q SIE",
        "EIN UND AUS. WIRD IM KONTO GESPEICHERT.",
    ],
    "blendung": [
        "WIE EINE BLENDGRANATE BEI DIR AUSSIEHT.",
        "WIE VOM WERFER: WEISS, MIT DEM BILD, DAS ER GEWÄHLT HAT.",
        "NUR WEISS ODER NUR SCHWARZ: OHNE FREMDES BILD.",
        "DIE WIRKUNG BLEIBT IMMER GLEICH.",
    ],
    "kamera_blick": [
        "NOCH EIN VERSUCH: DIE KAMERA SCHAUT DORTHIN VORAUS, WOHIN DU",
        "ZIELST. DU SIEHST MEHR VON DEM, WAS VOR DIR LIEGT.",
        "WIRD IM KONTO GESPEICHERT.",
    ],
    "blendung_ton": [
        "WIE EINE BLENDGRANATE BEI DIR KLINGT.",
        "WIE VOM WERFER: MIT DEM TON, DEN ER GEWÄHLT HAT.",
        "NUR STANDARD: IMMER DER NORMALE KNALL.",
    ],
    "kamera_blick_weite": [
        "WIE WEIT DIE KAMERA VORAUSSCHAUT, WENN BLICK VORAUS AN IST.",
        "WENIGER: DEINE FIGUR BLEIBT NÄHER AN DER BILDMITTE.",
    ],
    "menue_crt": [
        "BILDZEILEN UND LEICHTES FLIMMERN IM HAUPTMENÜ,",
        "WIE AUF EINEM ALTEN RÖHRENFERNSEHER. IM SPIEL NICHT.",
    ],
    "intro": [
        "DIE KURZE STARTSEQUENZ VOR DEM HAUPTMENÜ.",
        "MIT ESC KANNST DU SIE IMMER ÜBERSPRINGEN.",
    ],
    "reset": [
        "SETZT NUR DIESE SEITE AUF DIE VORGABE ZURÜCK.",
        "GEKAUFTES, DEIN AUSSEHEN UND DEIN NAME BLEIBEN IMMER.",
    ],
    "zurueck": ["ZURÜCK. ALLES IST SCHON GESPEICHERT."],
    "zwischensequenzen": [
        "KURZE SZENEN VOR UND NACH DER RUNDE. JEDE LÄSST SICH ÜBERSPRINGEN.",
        "NUR NEUE: JEDE SZENE LÄUFT GENAU EINMAL. IM KINO SIND ALLE DA.",
        "BIST DU GASTGEBER, ENTSCHEIDET DEINE WAHL, OB ES VOR DER RUNDE",
        "EINEN VORSPANN FÜR ALLE GIBT. AUS: ES GEHT SOFORT LOS.",
    ],
    "funkbilder": [
        "EIN KLEINES FENSTER AM RAND, WENN IM GEFECHT ETWAS GROSSES",
        "PASSIERT: BOSS, ATOMSCHLAG, LETZTE WELLE. MIT EINEM KURZEN TIPP.",
    ],
    "reiter_video": ["FENSTER, AUFLÖSUNG, BILDRATE, PIXELRASTER, MAUS."],
    "reiter_audio": ["LAUTSTÄRKEN UND TON IM HINTERGRUND."],
    "reiter_grafik": ["FADENKREUZ, VIGNETTE, RÖHRENBILD, QUALITÄT."],
    "reiter_spiel": ["ZWISCHENSEQUENZEN, FUNKBILDER, BILDRATE UND PING, INTRO."],
    "reiter_steuerung": ["DIE TASTENBELEGUNG."],
    "reiter_zugang": ["BLENDGRANATE, BILDWACKELN, KAMERA."],
    "reiter_netz": ["ONLINE-CODE UND LAN."],
    "online_lobby": [
        "DEINE LOBBY BEKOMMT EINEN CODE AUS VIER ENGLISCHEN WÖRTERN.",
        "WER IHN UNTER LOBBY BEITRETEN EINGIBT, KOMMT ÜBER DAS INTERNET",
        "ZU DIR. AM ROUTER MUSST DU NICHTS EINSTELLEN.",
    ],
    "serverliste": [
        "ALLE SEHEN DEINE LOBBY IN DER LISTE UNTER LOBBY BEITRETEN UND",
        "KÖNNEN MITSPIELEN. DAFÜR MUSST DU ANGEMELDET SEIN UND EINEN",
        "ONLINE-CODE HABEN. NUR FÜR FREUNDE? DANN SETZ EIN KENNWORT.",
    ],
    "lan_offen": [
        "WER IM SELBEN NETZ IST, SIEHT DEINE LOBBY, UND DU SIEHST SEINE.",
        "BEIM ERSTEN MAL FRAGT WINDOWS, OB DAS SPIEL DAS DARF (FIREWALL).",
        "AUS: MAN FINDET SICH NUR ÜBER DEN CODE.",
    ],
}


# So viele Zeilen zeigt der Erklaerkasten der Einstellungen.
HILFE_ZEILEN = 5


# Die Reiter der Einstellungen, in dieser Reihenfolge. STEUERUNG ist
# eine eigene Szene (die Tastenbelegung braucht die ganze Tafel); ihr
# Reiter tauscht die Szene aus, und die Steuerung zeigt dieselben Reiter.
SEITEN = [("VIDEO", "video"), ("AUDIO", "audio"), ("GRAFIK", "grafik"),
          ("STEUERUNG", "steuerung"), ("BARRIEREFREIHEIT", "zugang"),
          ("NETZ", "netz"), ("SPIEL", "spiel")]
SEITE_STEUERUNG = 3


def reiter_bauen(menue, r, aktiv: int) -> list:
    """Die Reiterleiste oben an der Tafel, je so breit wie ihr Text."""
    breiten = [SCHRIFT.breite(text, 1) + 18 for text, _ in SEITEN]
    x = r.centerx - (sum(breiten) + 4 * (len(SEITEN) - 1)) // 2
    raus = []
    for i, ((text, name), b) in enumerate(zip(SEITEN, breiten)):
        t = ui.Reiter((x, r.y + 30, b, 15), text, "reiter_" + name)
        t.aktiv = (i == aktiv)
        raus.append(t)
        x += b + 4
    return raus


def seite_oeffnen(app, nr: int) -> None:
    """Von einer Einstellungsseite zur anderen - auch ueber die Szene hinweg."""
    app.werfen()
    app.schieben(Steuerung(app, reiter=True) if nr == SEITE_STEUERUNG
                 else Einstellungen(app, nr))


class Einstellungen(Menue):
    """Video, Audio, Grafik, Steuerung, Barrierefreiheit, Netz (seit 0.32).

    Bis 0.34.78 stand, was es noch nicht gibt, als grauer Platzhalter da
    (NICHT VERFUEGBAR). Fuer Neue war das eine Liste von Dingen, die nicht
    gehen; seit dem Aufraeumen der Menues steht nur noch da, was wirkt.
    Seitdem ist das hier auch der einzige Ort fuer Einstellungen - das
    Hauptmenue oeffnet genau diese Szene.
    """

    titel = "EINSTELLUNGEN"
    SEITEN = SEITEN

    def __init__(self, app, seite: int = 0) -> None:
        self.seite = seite if seite != SEITE_STEUERUNG else 0
        self.tafel = TAFEL_BREIT.copy()
        super().__init__(app)
        # Beim Oeffnen steht die Auswahl auf der ersten echten Zeile, nicht
        # auf dem Reiter. Sonst erklaert der Kasten unten den Reiter.
        self.wahl = len(self.reiter)

    # ---- Aufbau ------------------------------------------------------
    def aufbauen(self) -> None:
        r = self.tafel
        self.reiter = reiter_bauen(self, r, self.seite)
        self.elemente = list(self.reiter)
        zx, zw = r.x + 26, r.width - 52
        zy = r.y + 56
        baue = {0: self._seite_video, 1: self._seite_audio,
                2: self._seite_grafik, 4: self._seite_zugang,
                5: self._seite_netz, 6: self._seite_spiel}[self.seite]
        baue(zx, zy, zw)

        # Fussknoepfe
        fy = r.bottom - 40
        self.elemente.append(ui.Knopf((r.x + 26, fy, 120, 18), "ZURÜCKSETZEN",
                                      "reset"))
        self.elemente.append(ui.Knopf((r.right - 26 - 96, fy, 96, 18), "ZURÜCK",
                                      "zurueck"))

    def _reihe(self, zx, zy, zw, i):
        return (zx, zy + i * (ZEILE_H + ZEILE_ABSTAND), zw, ZEILE_H)

    def _seite_video(self, zx, zy, zw) -> None:
        o = self.app.opt
        self.elemente += [
            ui.Wahl(self._reihe(zx, zy, zw, 0), "FENSTERMODUS", "fenstermodus",
                    E.FENSTERMODI, self._index(E.FENSTERMODI, o["fenstermodus"]),
                    E.BESCHRIFTUNG["fenstermodus"]),
            ui.Wahl(self._reihe(zx, zy, zw, 1), "AUFLÖSUNG", "aufloesung",
                    E.AUFLOESUNGEN, self._index(E.AUFLOESUNGEN, o["aufloesung"])),
            ui.Wahl(self._reihe(zx, zy, zw, 2), "BILDRATE", "bildrate",
                    E.BILDRATEN, self._index(E.BILDRATEN, o["bildrate"]),
                    E.BESCHRIFTUNG["bildrate"]),
            ui.Wahl(self._reihe(zx, zy, zw, 3), "PIXELRASTER", "pixelraster",
                    E.RASTER, self._index(E.RASTER, o["pixelraster"]),
                    E.BESCHRIFTUNG["pixelraster"]),
            # Kurz genug fuer die Spalte (vorher "GRAFIKKARTE SKALI>").
            ui.Schalter(self._reihe(zx, zy, zw, 4), "GPU SKALIERT",
                        "grafikkarte", o["grafikkarte"]),
            # Eingerueckt wie WIE WEIT VORAUS: wirkt nur mit GPU SKALIERT.
            ui.Schalter(self._reihe(zx, zy, zw, 5), "  BILD AUF DER GPU",
                        "gpu_bild", o["gpu_bild"]),
            ui.Schalter(self._reihe(zx, zy, zw, 6), "OPENGL (IN ARBEIT)",
                        "opengl", o["opengl"]),
            ui.Wahl(self._reihe(zx, zy, zw, 7), "MAUS FESTHALTEN", "maus_halten",
                    E.MAUS_HALTEN, self._index(E.MAUS_HALTEN, o["maus_halten"]),
                    E.BESCHRIFTUNG["maus_halten"]),
        ]

    def _seite_audio(self, zx, zy, zw) -> None:
        o = self.app.opt
        self.elemente += [
            ui.Regler(self._reihe(zx, zy, zw, 0), "GESAMT", "ton_gesamt",
                      o["ton_gesamt"]),
            ui.Regler(self._reihe(zx, zy, zw, 1), "EFFEKTE", "ton_effekte",
                      o["ton_effekte"]),
            # Seit 0.34.221 gibt es Musik (musik.py) - und damit den Regler.
            ui.Regler(self._reihe(zx, zy, zw, 2), "MUSIK", "ton_musik",
                      o["ton_musik"]),
            ui.Schalter(self._reihe(zx, zy, zw, 3), "TON IM HINTERGRUND",
                        "ton_hintergrund", o["ton_hintergrund"]),
        ]
        # Das Brummen im Hauptmenue und sein Regler sind seit 0.34.136 weg
        # (gewuenscht); der Wert ton_menue bleibt in der Datei.
        self.elemente.append(ui.Knopf(self._reihe(zx, zy, 128, 5), "PROBE HÖREN",
                                      "probe"))

    def _seite_grafik(self, zx, zy, zw) -> None:
        o = self.app.opt
        self.elemente += [
            ui.Schalter(self._reihe(zx, zy, zw, 0), "VIGNETTE", "vignette",
                        o["vignette"]),
            ui.Schalter(self._reihe(zx, zy, zw, 1), "MENÜ: RÖHRENBILD",
                        "menue_crt", o["menue_crt"]),
            ui.Schalter(self._reihe(zx, zy, zw, 2), "BESTE QUALITÄT",
                        "zoom_hochaufloesend", o["zoom_hochaufloesend"]),
            # Seit 0.34.227 (zeiger.py); rechts daneben eine Probe.
            ui.Wahl(self._reihe(zx, zy, zw, 3), "FADENKREUZ", "fadenkreuz",
                    E.FADENKREUZE, self._index(E.FADENKREUZE, o["fadenkreuz"]),
                    E.BESCHRIFTUNG["fadenkreuz"]),
            ui.Wahl(self._reihe(zx, zy, zw, 4), "  FARBE", "fadenkreuz_farbe",
                    E.FADENKREUZ_FARBEN, self._index(E.FADENKREUZ_FARBEN, o["fadenkreuz_farbe"]),
                    E.BESCHRIFTUNG["fadenkreuz_farbe"]),
            ui.Wahl(self._reihe(zx, zy, zw, 5), "  GRÖSSE", "fadenkreuz_groesse",
                    E.FADENKREUZ_GROESSEN, self._index(E.FADENKREUZ_GROESSEN, o["fadenkreuz_groesse"]),
                    E.BESCHRIFTUNG["fadenkreuz_groesse"]),
        ]

    def _seite_spiel(self, zx, zy, zw) -> None:
        """Seit 0.34.225: was weder Bild noch Ton ist."""
        o = self.app.opt
        self.elemente += [
            ui.Wahl(self._reihe(zx, zy, zw, 0), "ZWISCHENSEQUENZEN", "zwischensequenzen",
                    E.SEQUENZ_WAHL, self._index(E.SEQUENZ_WAHL, o["zwischensequenzen"]),
                    E.BESCHRIFTUNG["zwischensequenzen"]),
            ui.Schalter(self._reihe(zx, zy, zw, 1), "FUNKBILDER", "funkbilder", o["funkbilder"]),
            ui.Schalter(self._reihe(zx, zy, zw, 2), "OBERE EBENEN",
                        "obere_ebenen", o["obere_ebenen"]),
            ui.Schalter(self._reihe(zx, zy, zw, 3), "INTRO BEIM START",
                        "intro", o["intro"]),
            ui.Schalter(self._reihe(zx, zy, zw, 4), "BILDRATE UND PING",
                        "leistung_zeigen", o["leistung_zeigen"]),
        ]

    def _seite_zugang(self, zx, zy, zw) -> None:
        o = self.app.opt
        self.elemente += [
            ui.Wahl(self._reihe(zx, zy, zw, 0), "BLENDGRANATE", "blendung",
                    E.BLENDUNGEN, self._index(E.BLENDUNGEN, o["blendung"]),
                    E.BESCHRIFTUNG["blendung"]),
            ui.Wahl(self._reihe(zx, zy, zw, 1), "BLENDGRANATE TON", "blendung_ton",
                    E.BLEND_TOENE, self._index(E.BLEND_TOENE, o["blendung_ton"]),
                    E.BESCHRIFTUNG["blendung_ton"]),
            ui.Regler(self._reihe(zx, zy, zw, 2), "BILDWACKELN",
                      "bildschirm_ruckeln", o["bildschirm_ruckeln"]),
            ui.Schalter(self._reihe(zx, zy, zw, 3), "BLICK VORAUS",
                        "kamera_blick", o["kamera_blick"]),
            ui.Wahl(self._reihe(zx, zy, zw, 4), "  WIE WEIT VORAUS",
                    "kamera_blick_weite", E.BLICK_WEITEN,
                    self._index(E.BLICK_WEITEN, o["kamera_blick_weite"]),
                    E.BESCHRIFTUNG["kamera_blick_weite"]),
        ]

    def _seite_netz(self, zx, zy, zw) -> None:
        o = self.app.opt
        self.elemente += [
            ui.Schalter(self._reihe(zx, zy, zw, 0), "ONLINE-LOBBY",
                        "online_lobby", o["online_lobby"]),
            ui.Schalter(self._reihe(zx, zy, zw, 1), "IN DER SERVERLISTE",
                        "serverliste", o["serverliste"]),
            ui.Schalter(self._reihe(zx, zy, zw, 2), "IM LAN SICHTBAR",
                        "lan_offen", o["lan_offen"]),
        ]

    @staticmethod
    def _index(liste, wert) -> int:
        try:
            return liste.index(wert)
        except ValueError:
            return 0

    # ---- Reaktion ----------------------------------------------------
    def reiter_blaettern(self, d: int) -> None:
        self.seite_wechseln((self.seite + d) % len(self.SEITEN))

    def seite_wechseln(self, nr: int) -> None:
        if nr == self.seite:
            return
        if nr == SEITE_STEUERUNG:
            self.klang("menue", 0.45)
            seite_oeffnen(self.app, nr)
            return
        self.seite = nr
        merk = self.wahl
        self.aufbauen()
        # Kam die Auswahl aus einem Reiter, bleibt sie dort. Kam sie aus dem
        # Inhalt, landet sie auf der ersten Zeile der neuen Seite.
        self.wahl = merk if merk < len(self.reiter) else len(self.reiter)
        self.klang("menue", 0.45)

    def ausloesen(self, el) -> None:
        if el.name.startswith("reiter_"):
            self.seite_wechseln([n for _, n in self.SEITEN].index(el.name[7:]))
        elif el.name == "probe":
            self.klang("schuss_sturm", 0.9)
        elif el.name == "reset":
            # Seit 0.34.227 nur, was man gerade sieht, und erst beim zweiten
            # Druck: ein Klick daneben stellte sonst alles um.
            if not self.nachfragen("reset", "NOCH EINMAL DRÜCKEN: DIESE SEITE ZURÜCKSETZEN"):
                return
            namen = [e.name for e in self.elemente if e.name in E.VORGABE]
            self.app.opt.zuruecksetzen_werte(namen)
            if any(n in E.KONTO_WERTE for n in namen):
                self.app.konto_sichern()
            if any(n in ("online_lobby", "lan_offen") for n in namen):
                self._netz_umstellen()
            self.app.anzeige_uebernehmen()
            self.aufbauen()
            self.sagen("DIESE SEITE STEHT WIEDER AUF DER VORGABE")
        elif el.name == "zurueck":
            self.zurueck()

    def geaendert(self, el) -> None:
        o = self.app.opt
        if isinstance(el, ui.Wahl):
            o[el.name] = el.wert
        elif isinstance(el, ui.Regler):
            o[el.name] = el.wert
        elif isinstance(el, ui.Schalter):
            o[el.name] = el.an
        o.speichern()
        if el.name in E.KONTO_WERTE:
            # Was zum Spieler gehoert, wandert mit dem Konto.
            self.app.konto_sichern()
        if el.name in ("online_lobby", "lan_offen"):
            self._netz_umstellen()
        if el.name in ("fenstermodus", "aufloesung", "bildrate", "pixelraster", "grafikkarte",
                       "gpu_bild", "opengl", "zoom_hochaufloesend"):
            self.app.anzeige_uebernehmen()
            self.aufbauen()
        elif el.name in ("ton_gesamt", "ton_effekte"):
            self.app.klaenge.lautstaerke_setzen(o["ton_gesamt"] / 100.0,
                                                o["ton_effekte"] / 100.0)
            if not getattr(el, "zieht", False):
                self.klang("menue_ok", 0.8)

    def _netz_umstellen(self) -> None:
        # Gilt sofort, nicht erst in der naechsten Lobby: die eigene
        # Lobby liegt im Stapel unter den Einstellungen.
        for szene in getattr(self.app, "stapel", []):
            if hasattr(szene, "netz_umstellen"):
                szene.netz_umstellen()

    # ---- Bild --------------------------------------------------------
    def _fadenkreuz_probe(self, ziel) -> None:
        """Das Fadenkreuz in echter Groesse auf Sand, Schnee und bei Nacht."""
        from . import zeiger
        o = self.app.opt
        bild = zeiger.bild(o["fadenkreuz"], o["fadenkreuz_farbe"], o["fadenkreuz_groesse"], self.app.zeiger.mass())
        # So viele Bildschirmpixel hat ein Spielpixel (seit 0.34.255):
        # die Probe zeigt es so gross, wie es im Gefecht wirklich ist.
        echt = zeiger.fenster_skala(self.app)
        for i, boden in enumerate(((122, 94, 62), (206, 212, 216), (26, 24, 30))):
            r = pygame.Rect(self.tafel.centerx - 98 + i * 68, self.tafel.y + 178, 60, 38)

            def malen(f, mass, boden=boden):
                f.fill(boden)
                pygame.draw.rect(f, K.C_MUTED_DK, f.get_rect(), 1)
                if bild is not None:
                    n = max(5, round(bild.get_width() * mass / echt))
                    b = bild if n == bild.get_width() else pygame.transform.smoothscale(bild, (n, n))
                    f.blit(b, b.get_rect(center=f.get_rect().center))
            malen(ziel.subsurface(r), 1.0)
            # Der Zeiger hat Fensterpixel, dieses Bild wird vergroessert: die
            # echte Groesse zeigt nur die Schicht in Fensteraufloesung.
            self.app.hoch_auflegen(r, malen)

    def inhalt_zeichnen(self, ziel) -> None:
        r = self.tafel
        # Erklaerkasten: sagt zur gerade gewaehlten Zeile, was sie bewirkt.
        # So muss niemand raten, was "PIXELRASTER" bedeutet. Seit 0.34.79
        # mit Platz fuer fuenf Zeilen: bis dahin fielen bei PIXELRASTER und
        # BILDWACKELN die letzten zwei einfach weg.
        kasten_r = pygame.Rect(r.x + 26, r.bottom - 120, r.width - 52, 70)
        ui.kasten(ziel, kasten_r, (40, 31, 23), (10, 7, 6), 4)
        el = self.gewaehlt()
        zeilen = HILFE.get(getattr(el, "name", ""), HILFE["_"])
        SCHRIFT.zeichnen(ziel, getattr(el, "text", "") or "EINSTELLUNGEN",
                         kasten_r.x + 8, kasten_r.y + 7, K.C_AMBER, 1)
        for i, z in enumerate(zeilen[:HILFE_ZEILEN]):
            SCHRIFT.zeichnen(ziel, z, kasten_r.x + 8, kasten_r.y + 20 + i * 10,
                             K.C_MUTED, 1)
        if self.seite == 2:
            self._fadenkreuz_probe(ziel)
        if self.seite == 5:
            # Wo Einstellungen, Konto und Bestenliste liegen - gehoert zu
            # NETZ und nicht ueber jede Seite (stand bis 0.34.78 ueberall).
            SCHRIFT.zeichnen(ziel, ui.kuerzen("ABLAGE  " + pfade.beschreibung(),
                                             r.width - 52), r.x + 26,
                             r.bottom - 134, K.C_MUTED_DK, 1)

    def taste(self, ev) -> None:
        # Q und E blaettern die Reiter, wie in vielen Spielen.
        if ev.key in (pygame.K_q, pygame.K_e):
            self.reiter_blaettern(-1 if ev.key == pygame.K_q else 1)
            return
        super().taste(ev)

    def fusstext(self) -> str:
        return "[LINKS/RECHTS] ÄNDERN   [Q/E] SEITE   [ESC] ZURÜCK"


# ══════════════════════════════════════════════════════════════════
# Steuerung
# ══════════════════════════════════════════════════════════════════

class Steuerung(Menue):
    """Tastenbelegung. Zeile anklicken, neue Taste druecken, fertig.

    Seit 0.32 ein Reiter der Einstellungen (SEITEN): dieselbe Tafel,
    dieselben Reiter, nur eine eigene Szene, weil die Belegung die ganze
    Tafel braucht.
    """

    titel = "EINSTELLUNGEN"

    def __init__(self, app, reiter: bool = True) -> None:
        self.tafel = TAFEL_BREIT.copy()
        self.wartet_auf: str | None = None
        super().__init__(app)
        self.wahl = len(self.reiter)

    def aufbauen(self) -> None:
        r = self.tafel
        o = self.app.opt
        self.reiter = reiter_bauen(self, r, SEITE_STEUERUNG)
        self.elemente = list(self.reiter)
        spalten = 2
        je_spalte = math.ceil(len(E.TASTEN_VORGABE) / spalten)
        sw = (r.width - 52 - 24) // spalten
        for i, (name, label, _) in enumerate(E.TASTEN_VORGABE):
            sp, zi = divmod(i, je_spalte)
            x = r.x + 26 + sp * (sw + 24)
            # Seit 0.34.227 enger: drei Tasten mehr, und beide Spalten
            # sollen ohne Blaettern auf die Tafel passen.
            y = r.y + 50 + zi * 11
            self.elemente.append(
                ui.Zeile((x, y, sw, 11), label, name,
                         E.belegung_text(o.tasten.get(name, [])),
                         gesperrt=(name in E.FEST), label_breite=130))
        fy = r.bottom - 40
        self.elemente.append(ui.Knopf((r.x + 26, fy, 120, 18), "ZURÜCKSETZEN",
                                      "reset"))
        self.elemente.append(ui.Knopf((r.right - 26 - 96, fy, 96, 18), "ZURÜCK",
                                      "zurueck"))

    def reiter_blaettern(self, d: int) -> None:
        self.klang("menue", 0.45)
        seite_oeffnen(self.app, (SEITE_STEUERUNG + d) % len(SEITEN))

    def ausloesen(self, el) -> None:
        if el.name.startswith("reiter_"):
            nr = [n for _, n in SEITEN].index(el.name[7:])
            if nr != SEITE_STEUERUNG:
                self.klang("menue", 0.45)
                seite_oeffnen(self.app, nr)
            return
        if el.name == "reset":
            if not self.nachfragen("reset", "NOCH EINMAL DRÜCKEN: ALLE TASTEN ZURÜCKSETZEN"):
                return
            self.app.opt.zuruecksetzen_tasten()
            self.app.eingabe.tabelle_setzen(self.app.opt.tastentabelle())
            self.aufbauen()
            self.sagen("BELEGUNG AUF VORGABE ZURÜCKGESETZT")
        elif el.name == "zurueck":
            self.zurueck()
        elif isinstance(el, ui.Zeile):
            self.warten(el)

    def warten(self, zeile: ui.Zeile) -> None:
        for el in self.elemente:
            if isinstance(el, ui.Zeile):
                el.wartet = False
        zeile.wartet = True
        self.wartet_auf = zeile.name
        self.sagen("NEUE TASTE FÜR %s   [ESC] ABBRECHEN" % zeile.text, 30.0)

    def abbrechen(self) -> None:
        self.wartet_auf = None
        for el in self.elemente:
            if isinstance(el, ui.Zeile):
                el.wartet = False
        self.meldung, self.meldung_rest = "", 0.0

    # Solange eine Zeile wartet, faengt sie jeden Tastendruck ab.
    def taste(self, ev) -> None:
        if self.wartet_auf is None:
            if ev.key in (pygame.K_q, pygame.K_e):
                self.reiter_blaettern(-1 if ev.key == pygame.K_q else 1)
                return
            super().taste(ev)
            return
        if ev.key == pygame.K_ESCAPE:
            self.klang("menue", 0.4)
            self.abbrechen()
            return
        aktion = self.wartet_auf
        verdraengt = self.app.opt.belegen(aktion, ev.key)
        self.app.eingabe.tabelle_setzen(self.app.opt.tastentabelle())
        merk = self.wahl
        self.abbrechen()
        self.aufbauen()
        self.wahl = merk
        self.klang("menue_ok", 0.7)
        name = E.taste_kurz(E.taste_name(ev.key))
        if verdraengt:
            label = dict((n, l) for n, l, _ in E.TASTEN_VORGABE).get(verdraengt,
                                                                    verdraengt)
            self.sagen("%s BELEGT - %s IST JETZT FREI" % (name, label))
        else:
            self.sagen("%s BELEGT" % name)

    def maus_druck(self, pos) -> None:
        if self.wartet_auf is not None:
            self.abbrechen()
            return
        super().maus_druck(pos)

    def inhalt_zeichnen(self, ziel) -> None:
        r = self.tafel
        kasten_r = pygame.Rect(r.x + 26, r.bottom - 76, r.width - 52, 30)
        ui.kasten(ziel, kasten_r, (40, 31, 23), (10, 7, 6), 4)
        for i, z in enumerate((
                "ZEILE WÄHLEN, DANN NEUE TASTE DRÜCKEN. JEDE TASTE KANN NUR EINES. PAUSE BLEIBT FEST.",
                "IMMER GLEICH: MAUS L SCHIESST, MAUS R ZIELT, MAUSRAD ZOOMT, KLICK AUFS RAD MARKIERT.")):
            SCHRIFT.zeichnen(ziel, z, kasten_r.x + 8, kasten_r.y + 6 + i * 10,
                             K.C_MUTED, 1)

    def fusstext(self) -> str:
        return "[ENTER] UMLEGEN   [Q/E] SEITE   [ESC] ZURÜCK"


# ══════════════════════════════════════════════════════════════════
# Mitwirkende
# ══════════════════════════════════════════════════════════════════

# Aufbau: ("art", "text"). Die Arten bestimmen Groesse und Farbe.
#   kopf   grosse Ueberschrift
#   teil   Abschnittstitel
#   name   eine Zeile mit Namen
#   rolle  was diese Person gemacht hat, unter dem Namen
#   text   normale Zeile
#   luft   Abstand
MITWIRKENDE = [
    ("luft", ""),
    ("kopf", "DUSTFRONT"),
    ("text", "%s %s" % (K.PHASE, K.VERSION)),
    ("luft", ""),
    ("luft", ""),
    ("teil", "ENTWURF UND UMSETZUNG"),
    ("name", "NICOLAS"),
    ("name", "NIKOLAUS"),
    ("name", "MARLON"),
    ("name", "ALFRED"),
    ("luft", ""),
    ("teil", "WELT"),
    ("rolle", "KARTEN, EBENEN UND DIE WEGE DAZWISCHEN"),
    ("rolle", "VOM STAUBTAL BIS ZUR HEERSTRASSE"),
    ("luft", ""),
    ("teil", "GESTALTUNG"),
    ("rolle", "FAST ALLES IM CODE GEZEICHNET, 640 MAL 360"),
    ("rolle", "GEKAPPTE ECKEN, EIN PIXEL LINIE, BERNSTEIN AUF RUSS"),
    ("luft", ""),
    ("teil", "TON"),
    ("rolle", "DIE MEISTEN KLÄNGE GERECHNET, EINIGE AUFGENOMMEN"),
    ("rolle", "MODALE SYNTHESE FÜR HOLZ UND METALL"),
    ("rolle", "GEFILTERTES RAUSCHEN FÜR ALLES, WAS STAUBT"),
    ("luft", ""),
    ("teil", "WERKZEUG"),
    ("text", "PYTHON UND PYGAME-CE"),
    ("text", "GESCHRIEBEN OHNE SPIEL-BAUKASTEN"),
    ("luft", ""),
    ("teil", "DANK"),
    ("text", "AN ALLE, DIE EINE FRÜHE FASSUNG ERTRAGEN HABEN"),
    ("text", "UND TROTZDEM GESAGT HABEN, WAS NICHT STIMMT"),
    ("luft", ""),
    ("luft", ""),
    ("text", "IN THE GRIM DARKNESS OF THE FAR FUTURE,"),
    ("text", "THERE IS ONLY WAR"),
    ("luft", ""),
    ("luft", ""),
]

STIL = {
    "kopf":  (3, K.C_AMBER, 28),
    "teil":  (1, K.C_ORANGE, 14),
    "name":  (2, K.C_CREAM, 16),
    "rolle": (1, K.C_MUTED, 10),
    "text":  (1, K.C_MUTED, 10),
    "luft":  (1, K.C_MUTED, 9),
}


class Mitwirkende(Menue):
    """Ein Abspann, der von selbst laeuft und den man anhalten kann."""

    titel = ""
    TEMPO = 17.0          # Pixel je Sekunde

    def __init__(self, app) -> None:
        self.tafel = TAFEL_GROSS.copy()
        self.versatz = 0.0
        self.laeuft = True
        super().__init__(app)
        self.hoehe = sum(STIL[art][2] for art, _ in MITWIRKENDE)

    def aufbauen(self) -> None:
        r = self.tafel
        self.elemente = [ui.Knopf((r.centerx - 48, r.bottom - 44, 96, 18),
                                  "ZURÜCK", "zurueck")]

    def ausloesen(self, el) -> None:
        self.zurueck()

    @property
    def sicht(self) -> pygame.Rect:
        r = self.tafel
        return pygame.Rect(r.x + 14, r.y + 14, r.width - 28, r.height - 66)

    # Farbe der Tafelfuellung. Der Abspann laeuft nach oben und unten in
    # genau diesen Ton aus, nicht nach Schwarz - sonst saehe man dort zwei
    # dunkle Balken stehen statt eines weichen Uebergangs.
    GRUND = (9, 6, 5)

    @classmethod
    def _verlauf(cls, breite: int, hoehe: int, unten: bool) -> pygame.Surface:
        """Streifen in Tafelfarbe, der nach innen durchsichtig wird.

        Wird auf die fertige Flaeche geblittet, nicht in das Band gezeichnet:
        eine Linie mit Alpha wuerde die Pixel darunter ersetzen statt sie zu
        mischen, und der Abspann bekaeme einen harten Rand.
        """
        s = pygame.Surface((breite, hoehe), pygame.SRCALPHA)
        for i in range(hoehe):
            a = int(255 * (1.0 - i / float(hoehe)) ** 1.6)
            y = (hoehe - 1 - i) if unten else i
            pygame.draw.line(s, cls.GRUND + (a,), (0, y), (breite, y))
        return s

    def schritt(self, dt: float) -> None:
        super().schritt(dt)
        if self.laeuft:
            self.versatz += self.TEMPO * dt
            # Am Ende von vorn, damit man nie auf eine leere Tafel schaut
            if self.versatz > self.hoehe:
                self.versatz = -self.sicht.height * 0.4

    def taste(self, ev) -> None:
        if ev.key == pygame.K_SPACE:
            self.laeuft = not self.laeuft
            self.klang("menue", 0.4)
            return
        if ev.key in (pygame.K_UP, pygame.K_w, pygame.K_DOWN, pygame.K_s):
            self.laeuft = False
            self.versatz += -12 if ev.key in (pygame.K_UP, pygame.K_w) else 12
            return
        super().taste(ev)

    def ereignis(self, ev) -> None:
        if ev.type == pygame.MOUSEWHEEL:
            self.laeuft = False
            self.versatz -= ev.y * 14
            return
        super().ereignis(ev)

    def zeichnen(self, ziel, alpha: float) -> None:
        if not self.oben_auf:
            return
        ui.schleier(ziel, 200)
        r = self.tafel
        ui.tafel(ziel, r)

        s = self.sicht
        band = pygame.Surface(s.size, pygame.SRCALPHA)
        y = -self.versatz + s.height * 0.32
        for art, text in MITWIRKENDE:
            skala, farbe, schritt = STIL[art]
            if text and -20 < y < s.height + 20:
                SCHRIFT.zeichnen(band, text, s.width // 2, int(y), farbe, skala,
                                 2 if skala > 1 else 1, "mitte")
            y += schritt
        ziel.blit(band, s.topleft)
        # Oben und unten weich auslaufen lassen, damit nichts hart abschneidet
        ziel.blit(self._verlauf(s.width, 26, False), s.topleft)
        ziel.blit(self._verlauf(s.width, 26, True), (s.x, s.bottom - 26))

        for i, el in enumerate(self.elemente):
            el.ueber = (i == self.wahl)
            el.zeichnen(ziel)
        SCHRIFT.zeichnen(ziel, "[LEERTASTE] ANHALTEN   [ESC] ZURÜCK", r.centerx,
                         r.bottom - 15, K.C_MUTED_DK, 1, 1, "mitte")


# ══════════════════════════════════════════════════════════════════
# Anmeldung
# ══════════════════════════════════════════════════════════════════

class Anmeldung(Menue):
    """Name und Kennwort. Die einzige Maske im Spiel, in die getippt wird.

    Sie ist mit Absicht eine **Einladung und keine Schranke**. Wer sie
    wegdrueckt, spielt sofort weiter; seine Runden landen trotzdem im
    Journal und wandern beim spaeteren Anmelden mit. Ein Spiel, das ohne
    Anmeldung nicht anfaengt, ist kaputt.

    Wo das Konto gilt, steht oben in der Maske: an diesem Rechner oder
    ueberall. Das ist keine Kleinigkeit fuer den, der davor sitzt - der
    Unterschied entscheidet, ob seine Zahlen den naechsten Rechner
    erreichen.
    """

    titel = "KONTO"

    def __init__(self, app, danach=None) -> None:
        self.tafel = _mitte(300, 208)
        # Was nach einer erfolgreichen Anmeldung passieren soll. Gebraucht
        # wird das beim Start einer LAN-Runde: erst anmelden, dann - wenn
        # noch kein Loadout gewaehlt ist - gleich die Ausruestung.
        self.danach = danach
        self.tippt = 0          # welches Textfeld gerade dran ist
        super().__init__(app)

    def aufbauen(self) -> None:
        from . import ablage

        r = self.tafel
        konto = self.app.konto
        bx, bw = r.x + 22, r.width - 44
        y = r.y + 58
        if konto.angemeldet:
            self.elemente = [
                ui.Knopf((bx, y, bw, 20), "AUSRÜSTUNG", "ausruestung"),
                ui.Knopf((bx, y + 26, bw, 20), "ABMELDEN", "abmelden"),
                ui.Knopf((bx, y + 52, bw, 20), "ZURÜCK", "zurueck"),
            ]
            return
        self.elemente = [
            ui.Textfeld((bx, y, bw, 18), "NAME", "name",
                        laenge=ablage.NAMENSLAENGE,
                        erlaubt=lambda c: c.isalnum() or c in "-_"),
            ui.Textfeld((bx, y + 24, bw, 18), "KENNWORT", "wort",
                        verdeckt=True, laenge=ablage.WORTLAENGE),
            ui.Knopf((bx, y + 52, bw // 2 - 3, 20), "ANMELDEN", "anmelden"),
            ui.Knopf((bx + bw // 2 + 3, y + 52, bw // 2 - 3, 20),
                     "KONTO ANLEGEN", "anlegen"),
            ui.Knopf((bx, y + 78, bw, 18), "OHNE KONTO SPIELEN", "ohne"),
        ]
        self._feld_setzen(0)

    # ---- Textfelder ---------------------------------------------------
    @property
    def felder(self) -> list:
        return [e for e in self.elemente if isinstance(e, ui.Textfeld)]

    def _feld_setzen(self, i: int) -> None:
        felder = self.felder
        if not felder:
            return
        self.tippt = i % len(felder)
        for j, f in enumerate(felder):
            f.aktiv = (j == self.tippt)

    def _wert(self, name: str) -> str:
        for f in self.felder:
            if f.name == name:
                return f.wert
        return ""

    def taste(self, ev) -> None:
        """Erst die Tastatur ans Feld, dann erst ans Menue.

        Sonst waehlte jedes `w` eine Zeile weiter oben, statt ein w in den
        Namen zu schreiben - und genau das ist der Fehler, den man in
        jedem zweiten Spiel mit selbstgebautem Menue findet.
        """
        felder = self.felder
        if felder and 0 <= self.tippt < len(felder):
            if felder[self.tippt].tippen(ev):
                self.fehler_leeren()
                return
        if ev.key == pygame.K_TAB or (ev.key == pygame.K_DOWN and felder):
            self._feld_setzen(self.tippt + 1)
            return
        if ev.key == pygame.K_UP and felder:
            self._feld_setzen(self.tippt - 1)
            return
        if ev.key in (pygame.K_RETURN, pygame.K_KP_ENTER) and felder:
            # Enter im letzten Feld meldet an - das erwartet jeder.
            if self.tippt < len(felder) - 1:
                self._feld_setzen(self.tippt + 1)
            else:
                self.ausloesen(ui.Knopf((0, 0, 1, 1), "", "anmelden"))
            return
        super().taste(ev)

    def fehler_leeren(self) -> None:
        self.app.konto.fehler = ""

    def maus_druck(self, pos) -> None:
        for i, f in enumerate(self.felder):
            if f.rect.collidepoint(pos):
                self._feld_setzen(i)
                return
        super().maus_druck(pos)

    # ---- Ablauf -------------------------------------------------------
    def schritt(self, dt: float) -> None:
        super().schritt(dt)
        for f in self.felder:
            f.schritt(dt)
        konto = self.app.konto
        if konto.angemeldet and self.felder:
            # Gerade durchgekommen: die Maske baut sich neu und zeigt von
            # jetzt an, was ein Angemeldeter braucht.
            self.aufbauen()
            self.wahl = 0
            self._weiter()

    def _weiter(self) -> None:
        """Nach der Anmeldung: weiter zu dem, was uns hergeschickt hat."""
        if self.danach is None:
            return
        naechste, self.danach = self.danach, None
        naechste(self)

    def ausloesen(self, el) -> None:
        konto = self.app.konto
        if el.name == "zurueck" or el.name == "ohne":
            self._weiter()
            self.zurueck()
        elif el.name == "ausruestung":
            self.app.schieben(Ausruestung(self.app))
        elif el.name == "abmelden":
            konto.abmelden()
            self.aufbauen()
            self.wahl = 0
        elif el.name in ("anmelden", "anlegen"):
            name, wort = self._wert("name"), self._wert("wort")
            if el.name == "anmelden":
                konto.anmelden(name, wort)
            else:
                konto.anlegen(name, wort)

    def inhalt_zeichnen(self, ziel) -> None:
        r = self.tafel
        konto = self.app.konto
        SCHRIFT.zeichnen(ziel, konto.beschreibung(), r.centerx, r.y + 26,
                         K.C_MUTED, 1, 1, "mitte")
        if konto.angemeldet:
            SCHRIFT.zeichnen(ziel, "ANGEMELDET ALS %s" % konto.name.upper(),
                             r.centerx, r.y + 40, K.C_TEAL, 1, 1, "mitte")
            uebersicht = konto.uebersicht()
            offen = len(konto.journal.offen())
            runden = uebersicht.get("runden", 0)
            zeilen = [
                "%d RUNDE%s  %d ABSCHÜSSE  %d TODE"
                % (runden, "" if runden == 1 else "N",
                   uebersicht.get("abschuesse", 0), uebersicht.get("tode", 0)),
                ("%d RUNDE WARTET AUF DEN ABGLEICH" % offen if offen == 1
                 else "%d RUNDEN WARTEN AUF DEN ABGLEICH" % offen) if offen
                else "ALLES ABGEGLICHEN",
            ]
            for i, zeile in enumerate(zeilen):
                SCHRIFT.zeichnen(ziel, zeile, r.centerx, r.bottom - 44 + i * 10,
                                 K.C_MUTED, 1, 1, "mitte")
            return
        y = r.bottom - 44
        if konto.laeuft:
            SCHRIFT.zeichnen(ziel, "EINEN AUGENBLICK ...", r.centerx, y,
                             K.C_AMBER, 1, 1, "mitte")
        elif konto.fehler:
            SCHRIFT.zeichnen(ziel, ui.kuerzen(konto.fehler, r.width - 24), r.centerx, y,
                             K.C_RED, 1, 1, "mitte")
            # Beim Zertifikat dazu, was genau los ist und wer es
            # ausgestellt hat. Ohne Eingabeaufforderung ist das die
            # einzige Stelle, an der man es erfaehrt (docs/KONTO.md 9).
            from . import ablage
            stand = ablage.TLS_STAND
            if "ZERTIFIKAT" in konto.fehler and stand:
                zeilen = ["GRUND: %s" % stand.get("grund", "?")]
                if stand.get("aussteller"):
                    zeilen.append("VON: %s" % stand["aussteller"])
                for i, zeile in enumerate(zeilen):
                    SCHRIFT.zeichnen(ziel, zeile[:46], r.centerx, y + 10 + i * 9,
                                     K.C_MUTED, 1, 1, "mitte")
        else:
            SCHRIFT.zeichnen(ziel, "AUCH OHNE KONTO ZÄHLT ALLES MIT.",
                             r.centerx, y, K.C_MUTED_DK, 1, 1, "mitte")
            SCHRIFT.zeichnen(ziel, "BEIM ANMELDEN KOMMT ES INS KONTO.",
                             r.centerx, y + 10, K.C_MUTED_DK, 1, 1, "mitte")

    def fusstext(self) -> str:
        if self.app.konto.angemeldet:
            return "[ESC] ZURÜCK"
        return "[TAB] FELD  [ENTER] ANMELDEN  [ESC] SPÄTER"


# ══════════════════════════════════════════════════════════════════
# Ausruestung
# ══════════════════════════════════════════════════════════════════

class Ausruestung(Menue):
    """Drei Saetze aus Haupt- und Seitenwaffe (je nach Klasse dazu einer
    Spezialwaffe, mit Schild nur der Seitenwaffe) und einer Wurfwaffe.

    Bewusst eine einzige Seite und keine Unterseiten: wer sich ausruestet,
    will alle drei Entscheidungen zugleich sehen. Der gewaehlte Satz ist
    zugleich der, den man traegt - es gibt kein zweites Bestaetigen, das
    man vergessen koennte.
    """

    titel = "AUSRÜSTUNG"
    # Links die Waehler, rechts (seit 0.34.60) die Vorschau des Aussehens.
    LINKS = 272
    VORSCHAU = 150

    def __init__(self, app, danach=None) -> None:
        # 236 -> 280 (seit 0.34.73): eine Zeile fuer die Klasse und eine
        # fuer das, was sie kann.
        # 280 -> 300 (seit 0.34.91): Platz fuer die dritte Waffenzeile;
        # 300 -> 324 (seit 0.34.94) fuer die Zeile NAME.
        self.tafel = _mitte(22 + self.LINKS + 18 + self.VORSCHAU + 14, 324)
        self.danach = danach
        super().__init__(app)

    @property
    def konto(self):
        return self.app.konto

    def aufbauen(self) -> None:
        r = self.tafel
        lo = K.LOADOUT
        konto = self.konto
        satz = konto.loadout
        bx, bw = r.x + 22, self.LINKS
        y = r.y + 54
        # Beliebig viele Saetze (seit 0.34.94): die Wahl geht ueber alle,
        # darunter der Name zum Selbertippen.
        from .font import darstellbar
        self.elemente = [
            ui.Wahl((bx, y, bw, 16), "LOADOUT", "satz",
                    [str(i) for i in range(len(konto.loadouts))],
                    max(0, min(len(konto.loadouts) - 1, konto.gewaehlt)),
                    {str(i): "%d - %s" % (i + 1, konto.loadouts[i]["name"])
                     for i in range(len(konto.loadouts))}),
            ui.Textfeld((bx, y + 22, bw, 16), "NAME", "satzname", satz["name"],
                        laenge=lo["namenslaenge"], label_breite=96,
                        erlaubt=lambda c: c.isprintable() and darstellbar(c)),
        ]
        y += 46
        # Die Klasse (seit 0.34.73): sie bestimmt, woraus die Waffen und
        # die Wurfwaffe gewaehlt werden.
        from . import klassen as klassen_modul
        klasse = satz.get("klasse", "")
        alle_klassen = [""] + list(K.KLASSEN)
        self.elemente.append(ui.Wahl(
            (bx, y, bw, 16), "KLASSE", "klasse", alle_klassen,
            alle_klassen.index(klasse) if klasse in alle_klassen else 0,
            {kl: klassen_modul.name(kl) for kl in alle_klassen}))
        y += 24
        auswahl_g = list(klassen_modul.wuerfe_von(klasse))
        # Je Platz eine Zeile (seit 0.34.91): Haupt-, Seiten- und je nach
        # Klasse Spezialwaffe - mit Schild nur die Seitenwaffe.
        plaetze = klassen_modul.plaetze_von(klasse)
        for nr, platz in enumerate(plaetze):
            auswahl_w = list(klassen_modul.waffen_von(klasse, platz))
            jetzt = (satz["waffen"][nr] if nr < len(satz["waffen"])
                     else auswahl_w[0])
            if jetzt not in auswahl_w:
                jetzt = auswahl_w[0]
            self.elemente.append(ui.Wahl(
                (bx, y + nr * 20, bw, 16), K.PLATZ_NAMEN[platz],
                "waffe%d" % nr, auswahl_w, auswahl_w.index(jetzt),
                {w: K.WAFFEN[w]["name"] for w in auswahl_w}))
        # Immer Platz fuer drei Zeilen, damit darunter nichts springt.
        y += 3 * 20
        for nr in range(lo["wuerfe"]):
            jetzt = (satz["wuerfe"][nr] if nr < len(satz["wuerfe"])
                     else auswahl_g[0])
            if jetzt not in auswahl_g:
                jetzt = auswahl_g[0]
            self.elemente.append(ui.Wahl(
                (bx, y + nr * 20, bw, 16), "WURFWAFFE",
                "wurf%d" % nr, auswahl_g, auswahl_g.index(jetzt),
                {w: K.WAFFEN[w]["name"] for w in auswahl_g}))
        y += lo["wuerfe"] * 20
        # Die Waffe auf F (seit 0.34.96): statt des Brecheisens, ohne Platz.
        nk = list(K.NAHKAMPF["waehlbar"])
        jetzt_nk = satz.get("nahkampf", K.NAHKAMPF["waffe"])
        self.elemente.append(ui.Wahl(
            (bx, y, bw, 16), "NAHKAMPF (F)", "nahkampf", nk,
            nk.index(jetzt_nk) if jetzt_nk in nk else 0,
            {w: K.WAFFEN[w]["name"] for w in nk}))
        y += 24
        # Das Aussehen (seit 0.34.60). Haengt nicht am Satz: man ist
        # derselbe, egal was man traegt.
        from . import laden
        aussehen = ([""] + figuren.waehlbar()
                    # Dazu, was man im Demo-Shop gekauft hat (seit 0.34.224).
                    + [i for i in laden.besitz(self.app.opt) if laden.WAREN[i]["art"] == "figur"])
        jetzt = figuren.saeubern(self.app.opt["aussehen"])
        if jetzt not in aussehen:
            jetzt = ""
        self.elemente.append(ui.Wahl(
            (bx, y, bw, 16), "AUSSEHEN", "aussehen", aussehen,
            aussehen.index(jetzt), {k: figuren.name_zeigen(k) for k in aussehen}))
        drittel = (bw - 8) // 3
        self.elemente += [
            ui.Knopf((bx, r.bottom - 40, drittel, 20), "NEU", "neu"),
            ui.Knopf((bx + drittel + 4, r.bottom - 40, drittel, 20), "LÖSCHEN", "loeschen"),
            ui.Knopf((bx + 2 * (drittel + 4), r.bottom - 40, drittel, 20), "FERTIG", "fertig"),
        ]
        self.elemente[-2].gesperrt = len(konto.loadouts) <= 1

    def geaendert(self, el) -> None:
        """Jede Aenderung wirkt sofort und wird sofort abgelegt.

        Kein Speichern-Knopf. Was man sieht, ist der Stand - und wer das
        Menue zumacht, hat nichts verloren.
        """
        konto = self.konto
        if el.name == "aussehen":
            self.app.opt["aussehen"] = el.wert
            self.app.opt.speichern()
            # Auch ins Konto (seit 0.34.143): das Aussehen wandert mit dem
            # Konto (einstellungen.KONTO_WERTE). Stand es nur hier, setzte das
            # angemeldete Konto beim naechsten Start seinen alten Wert wieder
            # ein (gemeldet: "ich spawne oft mit dem Standard-Skin").
            self.app.konto_sichern()
            return
        if el.name == "satz":
            konto.loadout_waehlen(int(el.wert))
            self.aufbauen()
            self.wahl = 0
            return
        waffen, wuerfe = [], []
        klasse = ""
        nahkampf = K.NAHKAMPF["waffe"]
        for e in self.elemente:
            if isinstance(e, ui.Textfeld):
                continue
            if e.name.startswith("waffe"):
                waffen.append(e.wert)
            elif e.name.startswith("wurf"):
                wuerfe.append(e.wert)
            elif e.name == "klasse":
                klasse = e.wert
            elif e.name == "nahkampf":
                nahkampf = e.wert
        if el.name == "klasse":
            # Eine andere Klasse: Waffen, die sie nicht hat, fallen heraus
            # (konto.loadout_saeubern fuellt aus ihrer Auswahl auf).
            alt = konto.loadout
            konto.loadout_setzen(konto.gewaehlt, {"name": alt["name"], "klasse": klasse,
                                                  "waffen": waffen, "wuerfe": wuerfe,
                                                  "nahkampf": nahkampf})
            self.aufbauen()
            return
        # Je Platz eine Waffe aus seiner eigenen Auswahl (seit 0.34.91):
        # zwei gleiche kann es nicht mehr geben.
        sauber = list(waffen)
        alt = konto.loadout
        konto.loadout_setzen(konto.gewaehlt,
                             {"name": alt["name"], "klasse": klasse, "waffen": sauber,
                              "wuerfe": wuerfe, "nahkampf": nahkampf})
        if sauber != waffen:
            self.aufbauen()

    # ---- Der Name (seit 0.34.94) ----------------------------------------
    def _namensfeld(self):
        return next((e for e in self.elemente if isinstance(e, ui.Textfeld)), None)

    def taste(self, ev) -> None:
        """Steht die Wahl auf NAME, geht die Tastatur zuerst ans Feld - sonst
        waehlte jedes w eine Zeile weiter oben (wie in der Anmeldung)."""
        feld = self._namensfeld()
        if feld is not None and self.gewaehlt() is feld:
            if ev.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                self.wahl_schieben(1)
                return
            if feld.tippen(ev):
                self._name_sichern(feld.wert)
                return
        super().taste(ev)

    def _name_sichern(self, name: str) -> None:
        konto = self.konto
        alt = dict(konto.loadout)
        alt["name"] = name
        konto.loadout_setzen(konto.gewaehlt, alt)
        # Nur die Satzwahl neu beschriften - das Feld behaelt, was getippt
        # wird (auch ein Leerzeichen am Ende).
        for e in self.elemente:
            if e.name == "satz" and isinstance(e, ui.Wahl):
                e.anzeige = {str(i): "%d - %s" % (i + 1, konto.loadouts[i]["name"])
                           for i in range(len(konto.loadouts))}

    def schritt(self, dt: float) -> None:
        super().schritt(dt)
        feld = self._namensfeld()
        if feld is not None:
            feld.aktiv = self.gewaehlt() is feld
            feld.schritt(dt)

    def ausloesen(self, el) -> None:
        if el.name == "neu":
            self.konto.loadout_neu()
            self.aufbauen()
            self.wahl = next(i for i, e in enumerate(self.elemente) if e.name == "satzname")
            return
        if el.name == "loeschen":
            if self.konto.loadout_loeschen(self.konto.gewaehlt):
                self.aufbauen()
                self.wahl = 0
            return
        if el.name == "fertig":
            self.konto.loadout_bestaetigen()
            naechste, self.danach = self.danach, None
            self.zurueck()
            if naechste is not None:
                naechste(self)

    def zurueck(self) -> None:
        # Auch wer mit Escape hinausgeht, hat gewaehlt. Sonst fragt die
        # naechste Runde wieder, und das waere nur laestig.
        self.konto.loadout_bestaetigen()
        super().zurueck()

    def inhalt_zeichnen(self, ziel) -> None:
        r = self.tafel
        satz = self.konto.loadout
        mitte = r.x + 22 + self.LINKS // 2
        SCHRIFT.zeichnen(ziel, "HAUPT- UND SEITENWAFFE, EINE WURFWAFFE", mitte,
                         r.y + 28, K.C_MUTED, 1, 1, "mitte")
        # Was die Klasse kann (seit 0.34.73). Seit 0.34.97 hier oben statt
        # unter dem Aussehen: dort lag sie seit der Zeile NAHKAMPF (F) auf
        # AUSSEHEN. Der alte Satz "das Brecheisen liegt auf F und ist immer
        # da" stimmte auch nicht mehr - F ist jetzt waehlbar.
        from . import klassen as klassen_modul
        d = klassen_modul.daten(satz.get("klasse", ""))
        # Seit 0.34.79 nur Name und Faehigkeit: die ganze Beschreibung
        # steht rechts, sobald die Zeile KLASSE gewaehlt ist.
        text = d["name"] if satz.get("klasse") else d["text"].upper()
        if d.get("faehigkeit"):
            text += " - C: " + ", ".join(klassen_modul.FAEHIGKEIT_NAMEN.get(a, a.upper())
                                         for a, _ in d["faehigkeit"])
        SCHRIFT.zeichnen(ziel, ui.kuerzen(text, self.LINKS), mitte, r.y + 38,
                         K.C_AMBER, 1, 1, "mitte")
        # Die drei Plaetze so zeigen, wie sie im Gefecht liegen. Wer die
        # Reihenfolge kennt, greift blind - und sieht hier, wo was liegt.
        from .konto import hotbar_aus_loadout
        plaetze = hotbar_aus_loadout(satz)
        # Rechts steht seit 0.34.79, was zur gewaehlten Zeile gehoert: bei
        # KLASSE ihre Vorteile und ihre Faehigkeit, bei einer Waffe deren
        # Werte, sonst das Aussehen. Vorher stand dort immer die Figur,
        # und was eine Klasse kann, passte in eine gekuerzte Zeile.
        el = self.gewaehlt()
        name = getattr(el, "name", "")
        if name == "klasse":
            self._klasse_zeigen(ziel, satz.get("klasse", ""))
        elif (name.startswith("waffe") or name.startswith("wurf")) and isinstance(el, ui.Wahl):
            self._waffe_zeigen(ziel, el.wert)
        else:
            self._vorschau(ziel, plaetze[0] if plaetze else "")
        # Schmaler, wenn es mehr Plaetze sind (seit 0.34.91 bis zu vier):
        # alles bleibt ueber den Waehlern.
        luft = 6
        breite = min(82, (self.LINKS - (len(plaetze) - 1) * luft) // max(1, len(plaetze)))
        gesamt = len(plaetze) * breite + (len(plaetze) - 1) * luft
        x = mitte - gesamt // 2
        y = r.bottom - 66
        for i, waffe in enumerate(plaetze):
            kasten = pygame.Rect(x + i * (breite + luft), y, breite, 18)
            ui.kasten(ziel, kasten, K.C_MUTED_DK, (18, 13, 9), 3)
            SCHRIFT.zeichnen(ziel, str(i + 1), kasten.x + 3, kasten.y + 2,
                             K.C_MUTED_DK, 1)
            SCHRIFT.zeichnen(ziel, ui.kuerzen(K.WAFFEN[waffe]["name"],
                                              breite - 14),
                             kasten.centerx + 3, kasten.centery - 3,
                             K.C_CREAM, 1, 1, "mitte")

    def _feld(self) -> pygame.Rect:
        r = self.tafel
        return pygame.Rect(r.x + 22 + self.LINKS + 18, r.y + 24,
                           self.VORSCHAU, r.height - 38)

    def _zeilen(self, ziel, feld, y, texte, farbe, abstand=10) -> int:
        for text in texte:
            for zeile in _umbrechen(text.upper(), feld.width - 14):
                if y > feld.bottom - 12:
                    return y
                SCHRIFT.zeichnen(ziel, zeile, feld.x + 7, y, farbe, 1)
                y += abstand
        return y

    def _klasse_zeigen(self, ziel, klasse: str) -> None:
        """Rechts: was die Klasse kann - Vorteile, Faehigkeit, Auswahl."""
        from . import klassen as klassen_modul
        feld = self._feld()
        ui.kasten(ziel, feld, K.C_MUTED_DK, (18, 13, 9), 3)
        d = klassen_modul.daten(klasse)
        SCHRIFT.zeichnen(ziel, d["name"], feld.centerx, feld.y + 6,
                         K.C_AMBER, 1, 1, "mitte")
        y = self._zeilen(ziel, feld, feld.y + 22, [d["text"]], K.C_CREAM)
        vorteile = klassen_modul.vorteile(klasse)
        if vorteile:
            y = self._zeilen(ziel, feld, y + 6, ["VORTEILE"], K.C_MUTED_DK)
            y = self._zeilen(ziel, feld, y, vorteile, K.C_TEAL)
        if d.get("faehigkeit"):
            y = self._zeilen(ziel, feld, y + 6, ["FÄHIGKEIT (TASTE C)"], K.C_MUTED_DK)
            y = self._zeilen(ziel, feld, y, [
                "%s (%d S)%s" % (klassen_modul.FAEHIGKEIT_NAMEN.get(a, a.upper()), p,
                                 (" - " + klassen_modul.FAEHIGKEIT_NUR[a]) if a in klassen_modul.FAEHIGKEIT_NUR else "")
                for a, p in d["faehigkeit"]], K.C_ORANGE)
        if klasse:
            y = self._zeilen(ziel, feld, y + 6, [
                "%d WAFFEN UND %d WURFWAFFEN ZUR WAHL"
                % (len(klassen_modul.waffen_von(klasse)),
                   len(klassen_modul.wuerfe_von(klasse)))], K.C_MUTED)
        else:
            self._zeilen(ziel, feld, y + 6, ["JEDE WAFFE ZUR WAHL. WÄHLE EINE "
                                             "KLASSE FÜR VORTEILE UND EINE "
                                             "FÄHIGKEIT."], K.C_MUTED)

    def _waffe_zeigen(self, ziel, waffe: str) -> None:
        """Rechts: die Werte der gewaehlten Waffe und welche Klassen sie haben."""
        feld = self._feld()
        ui.kasten(ziel, feld, K.C_MUTED_DK, (18, 13, 9), 3)
        w = K.WAFFEN.get(waffe, {})
        SCHRIFT.zeichnen(ziel, w.get("name", waffe.upper()), feld.centerx,
                         feld.y + 6, K.C_AMBER, 1, 1, "mitte")
        y = feld.y + 20
        # Das grosse Menuebild (seit 0.34.82, assets/menue), sonst das
        # Pixelbild aus dem Spiel doppelt so gross.
        from . import menuebilder
        gemaelde = menuebilder.bild(waffe, feld.width - 8)
        if gemaelde is not None:
            ziel.blit(gemaelde, (feld.x + 4, y - 4))
            pygame.draw.rect(ziel, K.C_MUTED_DK, (feld.x + 4, y - 4, gemaelde.get_width(),
                                                  gemaelde.get_height()), 1)
            y += gemaelde.get_height() + 2
        else:
            bild = self.app.bilder.bild("waffe_" + waffe) if ("waffe_" + waffe) in K.BILD_MASS else None
            if bild is not None:
                gross = pygame.transform.scale(bild, (bild.get_width() * 2, bild.get_height() * 2))
                ziel.blit(gross, gross.get_rect(midtop=(feld.centerx, y)))
                y += gross.get_height() + 6
        werte = []
        if w.get("schaden"):
            n = int(w.get("geschosse", 1) or 1)
            werte.append("SCHADEN %d%s" % (round(w["schaden"]), (" X %d" % n) if n > 1 else ""))
        if w.get("radius") and w.get("art") == "wurf":
            werte.append("RADIUS %d" % round(w["radius"]))
        if w.get("takt"):
            werte.append("%.1f SCHUSS/S" % (1.0 / max(0.01, w["takt"])))
        if w.get("magazin"):
            werte.append("MAGAZIN %d" % w["magazin"])
        if w.get("nachladen"):
            werte.append("NACHLADEN %.1f S" % w["nachladen"])
        if w.get("reichweite") and w.get("art") != "wurf":
            werte.append("REICHWEITE %d" % round(w["reichweite"]))
        y = self._zeilen(ziel, feld, y, werte, K.C_CREAM)
        from . import klassen as klassen_modul
        bei = [d["name"] for k, d in K.KLASSEN.items()
               if waffe in klassen_modul.waffen_von(k) or waffe in klassen_modul.wuerfe_von(k)]
        if bei:
            y = self._zeilen(ziel, feld, y + 6, ["FÜR DIE KLASSEN"], K.C_MUTED_DK)
            self._zeilen(ziel, feld, y, [", ".join(bei)], K.C_MUTED)

    def _vorschau(self, ziel, waffe: str) -> None:
        """Rechts: wie man aussieht, mit der ersten Waffe in der Hand -
        gross, darunter in beiden Mannschaften (die Neon-Markierung), und
        was das Paket ueber die Figur sagt."""
        feld = self._feld()
        ui.kasten(ziel, feld, K.C_MUTED_DK, (18, 13, 9), 3)
        skin = figuren.saeubern(self.app.opt["aussehen"])
        bilder = self.app.bilder

        def name(vorsatz):
            if skin:
                n = figuren.bildname(skin, vorsatz, waffe)
                return n if bilder.mass(n) else figuren.bildname(skin, vorsatz)
            n = "spieler_%s%s" % (vorsatz, waffe)
            return n if n in K.BILD_MASS else "spieler_" + vorsatz.rstrip("_")

        SCHRIFT.zeichnen(ziel, figuren.name_zeigen(skin), feld.centerx,
                         feld.y + 6, K.C_CREAM, 1, 1, "mitte")
        gross = bilder.bild(name(""))
        gross = pygame.transform.scale(gross, (gross.get_width() * 2,
                                               gross.get_height() * 2))
        ziel.blit(gross, gross.get_rect(center=(feld.centerx, feld.y + 56)))
        for i, kombi in enumerate(K.TEAMS["kombi"][:2]):
            klein = bilder.bild(name(kombi["name"].lower() + "_"))
            ziel.blit(klein, klein.get_rect(
                center=(feld.centerx + (i * 2 - 1) * 34, feld.y + 112)))
        text = (K.FIGUREN[skin]["text"] if skin
                else "DIE KLASSISCHE FIGUR IN DEN FARBEN DEINES TEAMS.")
        y = feld.y + 140
        for zeile in _umbrechen(text.upper(), feld.width - 12)[:5]:
            SCHRIFT.zeichnen(ziel, zeile, feld.centerx, y, K.C_MUTED, 1, 1, "mitte")
            y += 10

    def fusstext(self) -> str:
        return "[LINKS/RECHTS] ÄNDERN   [ESC] FERTIG"
