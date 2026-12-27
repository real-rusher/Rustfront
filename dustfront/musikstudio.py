"""
DUSTFRONT - MUSIK-STUDIO (seit 0.34.230)
========================================

Eigene Musik je Situation hineinlegen und hoeren, wie sie im Spiel wirkt.
Gestartet mit MUSIK_STUDIO.bat / .command oder `python -m dustfront --musikstudio`.

Aufbau von links nach rechts, so wie man arbeitet:

1. SITUATIONEN - die Gruppen (Menue, Gefecht, Ereignisse ...), darunter
   ABLAEUFE: fertige Folgen (eine ganze Runde, kurze Gefechte ...).
2. Die Situationen der Gruppe. Ein Klick = das Spiel ist jetzt dort: die
   Musik blendet um, wie sie es im Spiel taete, und rechts laeuft der Clip.
3. Was zur Situation gehoert, in drei Reitern: STUECKE (Dateien), KLANG
   (Filter je Stueck) und UEBERGANG (wie sie ein- und ausblendet).
4. Was man sieht und hoert: Clip mit Spielgeraeuschen, welche Stuecke
   gerade klingen (und wie laut), und Probe-Regler GESAMT/MUSIK/EFFEKTE.

Die Musik spielt derselbe Spieler wie im Spiel (musikspieler.py): das Studio
sagt ihm nur, welche Lagen gerade gelten (`musik_lagen`). Was man hier hoert,
hoert man also auch im Spiel. Dateien werden nur kopiert, nie veraendert.
"""

from __future__ import annotations

import importlib.util
import os
import subprocess
import sys

import pygame

from . import config as K
from . import musiklagen as ML
from . import musikspieler as MS
from . import sequenz
from . import ui
from .font import SCHRIFT
from .menues import Menue, _umbrechen

GRUPPEN = tuple(K.MUSIK_GRUPPEN) + (("ablauf", "ABLÄUFE"),)
GRUPPE_TEXT = {
    "menue": "AUSSERHALB DER RUNDE.",
    "runde": "VOR DER RUNDE UND IN DER PAUSE.",
    "gefecht": "DIE GRUNDSTIMMUNG: JE MEHR LOS IST, DESTO WEITER UNTEN.",
    "ereignis": "GROSSE AUGENBLICKE. SIE GEHEN VOR DER GRUNDSTIMMUNG.",
    "ende": "WENN DIE RUNDE AUS IST.",
    "ablauf": "FERTIGE FOLGEN: SO WECHSELT DIE MUSIK IN EINER GANZEN RUNDE.",
}

# Spalten (Bild 640 x 360)
GRP = pygame.Rect(8, 32, 112, 302)
LAG = pygame.Rect(124, 32, 136, 302)
MIT = pygame.Rect(264, 32, 188, 302)
RE = pygame.Rect(456, 32, 176, 302)
SCHAU = pygame.Rect(457, 33, 174, 98)
ZEILE = 15

# Regler: (Feld, Text, von, bis, Schritt, Anzeige)
KLANG_REGLER = (
    ("laut", "LAUTSTÄRKE", -24.0, 6.0, 1.0, "%+.0f DB"),
    ("bass", "BASS", -12.0, 12.0, 1.0, "%+.0f DB"),
    ("hoehen", "HÖHEN", -12.0, 12.0, 1.0, "%+.0f DB"),
    ("dumpf", "DUMPF", 0.0, 100.0, 5.0, "%.0f %%"),
    ("breite", "BREITE", 0.0, 200.0, 10.0, "%.0f %%"),
    ("beginn", "BEGINNT BEI", 0.0, 600.0, 0.5, "zeit"),
    ("ende", "ENDET BEI", 0.0, 600.0, 0.5, "ende"),
)
NUR_MIT_NUMPY = ("bass", "hoehen", "dumpf", "breite")
LAGE_REGLER = (
    ("ein", "EINBLENDEN", 0.0, 10.0, 0.25, "%.2f S"),
    ("aus", "AUSBLENDEN", 0.0, 10.0, 0.25, "%.2f S"),
    ("halten", "NACHKLINGEN", 0.0, 30.0, 1.0, "%.0f S"),
    ("laut", "LAUTSTÄRKE", 0.0, 150.0, 5.0, "%.0f %%"),
    ("takt", "TAKT (BPM)", 0.0, 220.0, 1.0, "bpm"),
)
LAGE_WAHL = (
    ("wechsel", "WECHSEL", (("blenden", "ÜBERBLENDEN"), ("nacheinander", "NACHEINANDER"), ("sofort", "SOFORT"))),
    ("wiedergabe", "WIEDERGABE", (("schleife", "IM KREIS"), ("einmal", "EINMAL"))),
    ("reihe", "REIHENFOLGE", (("nacheinander", "DER REIHE NACH"), ("zufall", "ZUFÄLLIG"))),
    ("beginn", "WIEDER DRAN", (("vorn", "VON VORN"), ("weiter", "WO ES WAR"))),
)
REGLER_HILFE = {
    "laut": "LEISER GEHT IMMER. LAUTER ALS DIE DATEI NUR MIT FILTER (NUMPY).",
    "bass": "TIEFE TÖNE UNTER ETWA 110 HZ LAUTER ODER LEISER.",
    "hoehen": "HOHE TÖNE ÜBER ETWA 5 KHZ LAUTER ODER LEISER.",
    "dumpf": "WIE DURCH EINE WAND. 0: AUS.",
    "breite": "0: MONO, 100: WIE DIE DATEI, 200: BREITER.",
    "beginn": "DAS STÜCK BEGINNT ERST HIER (Z. B. STILLE AM ANFANG WEG).",
    "ende": "DAS STÜCK ENDET HIER. 0: BIS ZUM SCHLUSS.",
    "ein": "SO LANGE BLENDET DIE MUSIK DIESER SITUATION EIN.",
    "aus": "SO LANGE BLENDET SIE AUS, WENN ETWAS ANDERES DRAN IST.",
    "halten": "IM GEFECHT: SO LANGE KLINGT SIE NACH, WENN DIE SITUATION VORBEI IST.",
    "takt": "MIT TEMPO: GEWECHSELT WIRD NUR AUF DEN NÄCHSTEN TAKT. 0: SOFORT.",
    "wechsel": "ÜBERBLENDEN: ZUGLEICH. NACHEINANDER: ERST AUS, DANN EIN.",
    "wiedergabe": "EINMAL: DANACH KLINGT, WAS DARUNTER LIEGT.",
    "reihe": "WENN DIE SITUATION MEHRERE STÜCKE HAT.",
}
HALTEN_GRUPPEN = ("gefecht", "ereignis")
# Was ein Knopf tut - unten in der Fusszeile, solange die Maus darauf steht.
KNOPF_HILFE = {
    "kopf:ordner": "ÖFFNET DEN ORDNER MIT DEINER MUSIK (JE SITUATION EIN UNTERORDNER).",
    "kopf:an": "AUS: DAS SPIEL SPIELT NUR DIE EINGEBAUTE MUSIK. DEINE DATEIEN BLEIBEN.",
    "kopf:fueller": "AN: WO DU NOCH KEINE MUSIK HAST, SPIELT DIE EINGEBAUTE. AUS: DORT IST STILLE.",
    "kopf:funk": "AN: BEI FUNKSPRÜCHEN IM GEFECHT WIRD DIE MUSIK KURZ LEISER.",
    "dazu": "DATEIEN WÄHLEN. SIE WERDEN IN DEINEN MUSIKORDNER KOPIERT, NICHT VERÄNDERT.",
    "probe": "NUR DIESES STÜCK HÖREN, OHNE DIE SITUATION (NOCHMAL: ZURÜCK).",
    "weg": "NIMMT DAS STÜCK AUS DER SITUATION (DIE KOPIE WANDERT NACH _ENTFERNT).",
    "lage_ordner": "ÖFFNET DEN ORDNER DIESER SITUATION. DATEIEN, DIE DU DORT HINEINLEGST, ZÄHLEN AUCH.",
    "original": "UMSCHALTEN: DIE DATEI OHNE FILTER HÖREN - UND WIEDER MIT.",
    "k_null": "ALLE KLANGREGLER DIESES STÜCKS AUF NULL.",
    "hinher": "WECHSELT ALLE PAAR SEKUNDEN ZWISCHEN DIESER SITUATION UND DER DARUNTER.",
    "u_null": "EIN-/AUSBLENDEN UND CO. WIEDER WIE VORGEGEBEN.",
    "ablauf": "SPIELT DIE FOLGE AB: SO WECHSELT DIE MUSIK IN EINER GANZEN RUNDE.",
    "clip": "DER CLIP ZEIGT DIE SITUATION MIT DEN GERÄUSCHEN DES SPIELS.",
    "p_null": "DIE PROBE-REGLER WIE IN DEINEN SPIELEINSTELLUNGEN.",
    "stille": "ALS WÄRE GERADE NICHTS: DIE MUSIK BLENDET AUS.",
    "p:gesamt": "NUR ZUM PROBIEREN - DEINE SPIELEINSTELLUNGEN BLEIBEN, WIE SIE SIND.",
    "p:musik": "NUR ZUM PROBIEREN - DEINE SPIELEINSTELLUNGEN BLEIBEN, WIE SIE SIND.",
    "p:effekte": "LAUTSTÄRKE DER SPIELGERÄUSCHE IM CLIP (NUR ZUM PROBIEREN).",
}


class Feld(ui.Element):
    """Ein Eintrag, den die Seite selbst zeichnet (Gruppe, Situation, Stueck)."""

    def __init__(self, rect, seite, name: str, gesperrt: bool = False) -> None:
        super().__init__(rect, name, gesperrt)
        self.seite = seite

    def zeichnen(self, ziel) -> None:
        self.seite.feld_zeichnen(ziel, self)


class Schieber(ui.Element):
    """Regler mit eigenem Bereich (auch negativ, auch Kommazahlen)."""

    def __init__(self, rect, text: str, name: str, wert: float, von: float, bis: float,
                 schritt: float, anzeige: str, gesperrt: bool = False) -> None:
        super().__init__(rect, name, gesperrt)
        self.text, self.von, self.bis, self.schritt, self.anzeige = text, von, bis, schritt, anzeige
        self.wert = self._runden(wert)
        self.zieht = False

    def _runden(self, w: float) -> float:
        w = max(self.von, min(self.bis, float(w)))
        return round(round(w / self.schritt) * self.schritt, 4)

    @property
    def bahn(self) -> pygame.Rect:
        r = self.rect
        return pygame.Rect(r.x + 70, r.y + 3, r.width - 70 - 50, r.height - 6)

    def aus_x(self, x: int) -> float:
        b = self.bahn
        anteil = (x - b.x) / max(1.0, b.width - 1.0)
        return self._runden(self.von + anteil * (self.bis - self.von))

    def aendern(self, d: int) -> None:
        self.wert = self._runden(self.wert + d * self.schritt)

    def beschriftung(self) -> str:
        w = self.wert
        if self.anzeige == "zeit":
            return "%d:%04.1f" % (int(w // 60), w % 60)
        if self.anzeige == "ende":
            return "SCHLUSS" if w <= 0 else "%d:%04.1f" % (int(w // 60), w % 60)
        if self.anzeige == "bpm":
            return "AUS" if w <= 0 else "%.0f" % w
        return self.anzeige % w

    def zeichnen(self, ziel) -> None:
        r, hell = self.rect, (self.ueber or self.zieht) and not self.gesperrt
        farbe = K.C_MUTED_DK if self.gesperrt else (K.C_CREAM if hell else K.C_MUTED)
        SCHRIFT.zeichnen(ziel, ui.kuerzen(self.text, 66), r.x + 2, r.centery - 3, farbe, 1)
        b = self.bahn
        pygame.draw.rect(ziel, (32, 23, 16), b)
        if not self.gesperrt:
            anteil = (self.wert - self.von) / max(1e-6, self.bis - self.von)
            null = (0.0 - self.von) / max(1e-6, self.bis - self.von)
            # Von der Null aus gefuellt: so sieht man +/- auf einen Blick.
            a = int(b.x + b.width * max(0.0, min(1.0, null if self.von < 0 else 0.0)))
            e = int(b.x + b.width * anteil)
            pygame.draw.rect(ziel, K.C_AMBER if hell else (176, 120, 44), (min(a, e), b.y, max(1, abs(e - a)), b.height))
            if self.von < 0:
                pygame.draw.line(ziel, K.C_MUTED, (a, b.y - 1), (a, b.bottom))
        SCHRIFT.zeichnen(ziel, "-" if self.gesperrt else self.beschriftung(), r.right - 2, r.centery - 3,
                         farbe, 1, ausrichtung="rechts")


class Umschalter(ui.Element):
    """Blaettert per Klick durch wenige Werte (links: zurueck, rechts: vor)."""

    def __init__(self, rect, text: str, name: str, optionen, wert, gesperrt: bool = False) -> None:
        super().__init__(rect, name, gesperrt)
        self.text = text
        self.optionen = list(optionen)
        werte = [o[0] for o in self.optionen]
        self.index = werte.index(wert) if wert in werte else 0

    @property
    def wert(self):
        return self.optionen[self.index][0]

    def blaettern(self, d: int) -> None:
        self.index = (self.index + d) % len(self.optionen)

    def zeichnen(self, ziel) -> None:
        r, hell = self.rect, self.ueber
        farbe = K.C_CREAM if hell else K.C_MUTED
        SCHRIFT.zeichnen(ziel, ui.kuerzen(self.text, 66), r.x + 2, r.centery - 3, farbe, 1)
        k = pygame.Rect(r.x + 70, r.y + 1, r.width - 70, r.height - 2)
        ui.kasten(ziel, k, K.C_AMBER if hell else K.C_MUTED_DK, (24, 17, 12), 3)
        ui.pfeil(ziel, k.x + 6, k.centery, K.C_AMBER if hell else K.C_MUTED_DK, -1, 5)
        ui.pfeil(ziel, k.right - 6, k.centery, K.C_AMBER if hell else K.C_MUTED_DK, 1, 5)
        SCHRIFT.zeichnen(ziel, self.optionen[self.index][1], k.centerx, k.centery - 3,
                         K.C_AMBER_LT if hell else K.C_CREAM, 1, ausrichtung="mitte")


class MusikStudio(Menue):
    titel = "MUSIK-STUDIO"
    deckt_zu = True

    def __init__(self, app) -> None:
        sequenz.laden()
        self.tafel = pygame.Rect(0, 0, K.GAME_W, K.GAME_H)
        self.spieler = MS.spieler()
        self.bib = self.spieler.bib
        self.bib.neu_einlesen()
        self.gruppe = "menue"
        self.lage = "hauptmenue"
        self.ablauf_nr = 0
        self.reiter = "stuecke"
        self.stueck_nr = 0
        self.sim: set = ML.beispiel_lagen(self.lage)
        self.ablauf = None          # laeuft: {"t": Sekunden}
        self.hin_her = None         # laeuft: {"t": Sekunden}
        self.clip_an = True
        self._clip = None
        self._clip_von = ""
        self._clip_nr = 0
        self._clip_pause = 0.0
        self._clip_bild = pygame.Surface((K.GAME_W, K.GAME_H))
        self._dialog = None
        self._neu = []              # Stuecke, deren neue Fassung (Filter) laedt
        self._oben = 0              # erste sichtbare Zeile der Stueckliste
        self._zuletzt_regler = ""
        o = app.opt
        self.probe = {"gesamt": int(o["ton_gesamt"]), "musik": int(o["ton_musik"]), "effekte": int(o["ton_effekte"])}
        super().__init__(app)
        self._effekte_setzen()

    # ── Was das Spiel abfragt ────────────────────────────────────────
    def musik_lagen(self) -> set:
        """Die Lagen, die gerade "im Spiel" gelten (musik.aus_app fragt das)."""
        return set(self.sim)

    def musik_laut(self) -> float:
        return self.probe["gesamt"] / 100.0 * self.probe["musik"] / 100.0

    def _effekte_setzen(self) -> None:
        self.app.klaenge.lautstaerke_setzen(self.probe["gesamt"] / 100.0, self.probe["effekte"] / 100.0)

    # ── Was da ist ───────────────────────────────────────────────────
    def lagen(self, gruppe: str = "") -> list:
        g = gruppe or self.gruppe
        return [l for l in K.MUSIK_LAGEN if l["gruppe"] == g]

    def stuecke(self) -> list:
        return self.bib.stuecke(self.lage)

    def stueck(self):
        alle = self.stuecke()
        return alle[self.stueck_nr] if 0 <= self.stueck_nr < len(alle) else None

    # ── Aufbau ───────────────────────────────────────────────────────
    def aufbauen(self) -> None:
        e = []
        x = 166
        for name, text in (("ordner", "ORDNER ÖFFNEN"), ("an", "EIGENE MUSIK: %s" % self._an_aus("an")),
                           ("fueller", "LÜCKENFÜLLER: %s" % self._an_aus("fueller")),
                           ("funk", "FUNK LEISER: %s" % self._an_aus("funk_leiser"))):
            breite = {"ordner": 100, "an": 116, "fueller": 120, "funk": 110}[name]
            e.append(ui.Knopf((x, 7, breite, 17), text, "kopf:" + name))
            x += breite + 4
        for i, (g, _t) in enumerate(GRUPPEN):
            e.append(Feld((GRP.x + 1, GRP.y + 4 + i * 19 + (6 if g == "ablauf" else 0), GRP.width - 2, 18), self, "g:" + g))
        if self.gruppe == "ablauf":
            for i, (name, _f) in enumerate(K.MUSIK_ABLAEUFE):
                e.append(Feld((LAG.x + 1, LAG.y + 4 + i * ZEILE, LAG.width - 2, ZEILE - 1), self, "a:%d" % i))
            self._ablauf_aufbauen(e)
        else:
            for i, l in enumerate(self.lagen()):
                e.append(Feld((LAG.x + 1, LAG.y + 4 + i * ZEILE, LAG.width - 2, ZEILE - 1), self, "l:" + l["kennung"]))
            for i, (r, t) in enumerate((("stuecke", "STÜCKE"), ("klang", "KLANG"), ("uebergang", "ÜBERGANG"))):
                breite = (MIT.width - 12) // 3
                reiter = ui.Reiter((MIT.x + 4 + i * (breite + 2), MIT.y + 4, breite, 15), t, "r:" + r)
                reiter.aktiv = r == self.reiter
                e.append(reiter)
            getattr(self, "_" + self.reiter + "_aufbauen")(e)
        self._rechts_aufbauen(e)
        self.elemente = e
        self.wahl = min(self.wahl, len(e) - 1)

    def _an_aus(self, feld: str) -> str:
        return "AN" if self.bib.werte.get(feld, True) else "AUS"

    def _stuecke_aufbauen(self, e: list) -> None:
        alle = self.stuecke()
        self._oben = max(0, min(self._oben, len(alle) - 9))
        for i, s in enumerate(alle[self._oben:self._oben + 9]):
            nr = self._oben + i
            e.append(Feld((MIT.x + 4, MIT.y + 66 + i * 14, MIT.width - 8, 13), self, "s:%d" % nr))
        x, y, w = MIT.x + 6, MIT.bottom - 66, MIT.width - 12
        halb = (w - 4) // 2
        da = self.stueck() is not None
        probe = self.spieler.probe is not None and self.spieler.probe == self.stueck()
        e += [ui.Knopf((x, y, w, 17), "+ DATEIEN HINZUFÜGEN", "dazu"),
              ui.Knopf((x, y + 20, halb, 17), "STOPPEN" if probe else "ANHÖREN", "probe", not da),
              ui.Knopf((x + halb + 4, y + 20, halb, 17), "ENTFERNEN", "weg", not da),
              ui.Knopf((x, y + 40, w, 17), "ORDNER DIESER SITUATION", "lage_ordner")]

    def _klang_aufbauen(self, e: list) -> None:
        s = self.stueck()
        if s is None:
            return
        laenge = self._laenge(s)
        for i, (feld, text, von, bis, schritt, anz) in enumerate(KLANG_REGLER):
            if feld in ("beginn", "ende") and laenge:
                bis = max(schritt, round(laenge + float(self.bib.stueck_wert(s, "beginn") or 0.0), 1))
            gesperrt = feld in NUR_MIT_NUMPY and not MS.filter_moeglich()
            if feld == "laut" and not MS.filter_moeglich():
                bis = 0.0
            e.append(Schieber((MIT.x + 4, MIT.y + 50 + i * 16, MIT.width - 8, 14), text, "k:" + feld,
                              float(self.bib.stueck_wert(s, feld) or 0.0) if feld != "breite"
                              else float(self.bib.stueck_wert(s, "breite") or 100.0),
                              von, bis, schritt, anz, gesperrt))
        x, y, w = MIT.x + 6, MIT.bottom - 46, MIT.width - 12
        halb = (w - 4) // 2
        original = s.schluessel in self.bib.original
        probe = self.spieler.probe is not None and self.spieler.probe == s
        e += [ui.Knopf((x, y, halb, 17), "STOPPEN" if probe else "ANHÖREN", "probe"),
              ui.Knopf((x + halb + 4, y, halb, 17), "MIT FILTER" if original else "ORIGINAL", "original"),
              ui.Knopf((x, y + 20, w, 17), "ALLE FILTER ZURÜCKSETZEN", "k_null")]

    def _uebergang_aufbauen(self, e: list) -> None:
        l = ML.LAGEN[self.lage]
        y = MIT.y + 50
        for feld, text, von, bis, schritt, anz in LAGE_REGLER:
            gesperrt = feld == "halten" and l["gruppe"] not in HALTEN_GRUPPEN
            e.append(Schieber((MIT.x + 4, y, MIT.width - 8, 14), text, "u:" + feld,
                              float(self.bib.lage_wert(self.lage, feld) or 0.0), von, bis, schritt, anz, gesperrt))
            y += 16
        for feld, text, optionen in LAGE_WAHL:
            e.append(Umschalter((MIT.x + 4, y, MIT.width - 8, 15), text, "w:" + feld, optionen,
                                self.bib.lage_wert(self.lage, feld)))
            y += 17
        x, y, w = MIT.x + 6, MIT.bottom - 46, MIT.width - 12
        e += [ui.Knopf((x, y, w, 17), "WECHSEL STOPPEN" if self.hin_her else "WECHSEL TESTEN", "hinher"),
              ui.Knopf((x, y + 20, w, 17), "VORGABEN DIESER SITUATION", "u_null")]

    def _ablauf_aufbauen(self, e: list) -> None:
        x, w = MIT.x + 6, MIT.width - 12
        e.append(ui.Knopf((x, MIT.bottom - 26, w, 17), "ABLAUF ANHALTEN" if self.ablauf else "ABLAUF STARTEN", "ablauf"))

    def _rechts_aufbauen(self, e: list) -> None:
        x, w = RE.x + 4, RE.width - 8
        e.append(ui.Knopf((x, SCHAU.bottom + 4, w, 15), "CLIP MIT GERÄUSCHEN: %s" % ("AN" if self.clip_an else "AUS"), "clip"))
        y = RE.y + 222
        for feld, text in (("gesamt", "GESAMT"), ("musik", "MUSIK"), ("effekte", "EFFEKTE")):
            e.append(Schieber((x, y, w, 13), text, "p:" + feld, self.probe[feld], 0, 100, 5, "%.0f %%"))
            y += 14
        e += [ui.Knopf((x, RE.bottom - 20, 96, 16), "WIE IM SPIEL", "p_null"),
              ui.Knopf((x + 100, RE.bottom - 20, w - 100, 16), "STILLE", "stille")]

    # ── Bedienung ────────────────────────────────────────────────────
    def gruppe_waehlen(self, g: str) -> None:
        if g == self.gruppe:
            return
        self.gruppe = g
        self._haltet_an()
        if g != "ablauf":
            self.lage_waehlen(self.lagen()[0]["kennung"])
        else:
            self.aufbauen()

    def lage_waehlen(self, k: str) -> None:
        """Ins Spiel "springen": die Musik blendet um wie dort."""
        neu = k != self.lage
        self.lage = k
        if neu:
            self.stueck_nr, self._oben = 0, 0
        self._haltet_an()
        self.spieler.probe = None
        self.sim = ML.beispiel_lagen(k)
        for s in self.bib.stuecke(k, nur_an=True):
            self.spieler.lader.vormerken(s)     # gleich bereit, auch fuer KLANG
        self.aufbauen()

    def _haltet_an(self) -> None:
        self.ablauf = None
        self.hin_her = None

    def ausloesen(self, el) -> None:
        n = el.name
        if isinstance(el, (Schieber,)):
            el.zieht = True
            return
        if isinstance(el, Umschalter):
            return
        if n.startswith("g:"):
            self.gruppe_waehlen(n[2:])
        elif n.startswith("l:"):
            self.lage_waehlen(n[2:])
        elif n.startswith("a:"):
            self.ablauf_nr = int(n[2:])
            self.ablauf = None
            self.aufbauen()
        elif n.startswith("r:"):
            self.reiter = n[2:]
            self.aufbauen()
        elif n.startswith("s:"):
            self.stueck_nr = int(n[2:])
            self.aufbauen()
        elif n.startswith("kopf:"):
            self._kopf(n[5:])
        elif n == "dazu":
            self.dateifenster()
        elif n == "probe":
            s = self.stueck()
            self.spieler.probe = None if self.spieler.probe == s else s
            self.aufbauen()
        elif n == "weg":
            s = self.stueck()
            if s is not None and self.nachfragen("weg:" + s.schluessel, "NOCHMAL DRÜCKEN: %s AUS DER SITUATION NEHMEN" % s.name):
                if self.spieler.probe == s:
                    self.spieler.probe = None
                ok, text = self.bib.entfernen(s)
                self.sagen(text, 4.0)
                self.stueck_nr = max(0, min(self.stueck_nr, len(self.stuecke()) - 1))
                self.aufbauen()
        elif n == "lage_ordner":
            self.ordner_oeffnen(self.bib.ordner_fuer(self.lage))
        elif n == "original":
            s = self.stueck()
            if s is not None:
                self.bib.original ^= {s.schluessel}
                self._neu_fassung(s)
                self.aufbauen()
        elif n == "k_null":
            s = self.stueck()
            if s is not None:
                for feld in K.MUSIK_EIGEN["vorgabe_stueck"]:
                    self.bib.werte["stuecke"].get(s.schluessel, {}).pop(feld, None)
                self.bib.speichern()
                self._neu_fassung(s)
                self.sagen("FILTER ZURÜCKGESETZT")
                self.aufbauen()
        elif n == "u_null":
            self.bib.werte["lagen"].pop(self.lage, None)
            self.bib.speichern()
            self.sagen("VORGABEN FÜR %s" % ML.LAGEN[self.lage]["titel"])
            self.aufbauen()
        elif n == "hinher":
            self.hin_her = None if self.hin_her else {"t": 0.0}
            self.sim = ML.beispiel_lagen(self.lage)
            self.aufbauen()
        elif n == "ablauf":
            self.ablauf = None if self.ablauf else {"t": 0.0}
            self.spieler.probe = None
            self.aufbauen()
        elif n == "clip":
            self.clip_an = not self.clip_an
            self._clip_weg()
            self.aufbauen()
        elif n == "p_null":
            o = self.app.opt
            self.probe = {"gesamt": int(o["ton_gesamt"]), "musik": int(o["ton_musik"]), "effekte": int(o["ton_effekte"])}
            self._effekte_setzen()
            self.aufbauen()
        elif n == "stille":
            self._haltet_an()
            self.spieler.probe = None
            self.sim = set()
            self.aufbauen()

    def _kopf(self, was: str) -> None:
        if was == "ordner":
            self.ordner_oeffnen(self.bib.eigen)
            return
        feld = {"an": "an", "fueller": "fueller", "funk": "funk_leiser"}[was]
        self.bib.werte[feld] = not self.bib.werte.get(feld, True)
        self.bib.speichern()
        self.aufbauen()

    def geaendert(self, el) -> None:
        """Waehrend des Ziehens nur anzeigen; gespeichert wird beim Loslassen."""
        n = el.name
        if n.startswith("p:"):
            self.probe[n[2:]] = int(el.wert)
            self._effekte_setzen()
        self._zuletzt_regler = n[2:]

    def _fertig_gezogen(self, el) -> None:
        n, w = el.name, el.wert
        if n.startswith("k:"):
            s = self.stueck()
            if s is not None and float(self.bib.stueck_wert(s, n[2:]) or 0.0) != w:
                self.bib.stueck_setzen(s, n[2:], w)
                self._neu_fassung(s)
        elif n.startswith("u:"):
            self.bib.lage_setzen(self.lage, n[2:], w)
        elif n.startswith("w:"):
            self.bib.lage_setzen(self.lage, n[2:], el.wert)

    def _neu_fassung(self, s) -> None:
        """Nach einer Filteraenderung: neu laden und, wenn es laeuft, an derselben
        Stelle in die neue Fassung blenden."""
        self.spieler.lader.vormerken(s)
        if s not in self._neu:
            self._neu.append(s)

    # ── Dateien ──────────────────────────────────────────────────────
    def dazu(self, pfade) -> None:
        """Dateien (oder ganze Ordner) in die gewaehlte Situation kopieren."""
        if self.gruppe == "ablauf":
            self.sagen("ERST LINKS EINE SITUATION WÄHLEN", 4.0)
            return
        dateien = []
        for p in pfade:
            p = str(p).strip().strip('"')
            if not p:
                continue
            if os.path.isdir(p):
                dateien += sorted(os.path.join(p, n) for n in os.listdir(p)
                                  if os.path.splitext(n)[1].lower() in MS.endungen())
            else:
                dateien.append(p)
        texte, gut = [], 0
        for d in dateien:
            ok, text = self.bib.hinzufuegen(self.lage, d)
            gut += ok
            texte.append(text)
        if not texte:
            self.sagen("NICHTS GEFUNDEN, DAS SICH ABSPIELEN LÄSST", 4.0)
        elif len(texte) == 1:
            self.sagen(texte[0], 4.0)
        else:
            self.sagen("%d VON %d DATEIEN HINZUGEFÜGT: %s" % (gut, len(texte), ML.LAGEN[self.lage]["titel"]), 4.0)
        self.reiter = "stuecke"
        self.lage_waehlen(self.lage)

    def dateifenster(self) -> None:
        """Das Dateifenster des Systems - in einem eigenen Prozess, damit das
        Studio weiterlaeuft (und weil pygame und tkinter sich ein Fenster
        nicht gut teilen)."""
        if self._dialog is not None:
            return
        if importlib.util.find_spec("tkinter") is None:
            self.sagen("KEIN DATEIFENSTER DA - DATEIEN EINFACH INS STUDIO-FENSTER ZIEHEN", 5.0)
            return
        muster = " ".join("*" + e for e in MS.endungen())
        code = ("import sys,tkinter as t,tkinter.filedialog as f\n"
                "r=t.Tk();r.withdraw()\n"
                "try:\n r.attributes('-topmost',True)\nexcept Exception:\n pass\n"
                "n=f.askopenfilenames(title=sys.argv[1],filetypes=[('Musik',sys.argv[2]),('Alle Dateien','*')])\n"
                "print('\\n'.join(n))\n")
        try:
            self._dialog = subprocess.Popen([sys.executable, "-c", code, "Musik für: " + ML.LAGEN[self.lage]["titel"], muster],
                                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, universal_newlines=True)
            self.sagen("DATEIFENSTER OFFEN ...", 3.0)
        except OSError:
            self._dialog = None
            self.sagen("KEIN DATEIFENSTER DA - DATEIEN EINFACH INS STUDIO-FENSTER ZIEHEN", 5.0)

    def _dialog_pruefen(self) -> None:
        if self._dialog is None or self._dialog.poll() is None:
            return
        try:
            raus = self._dialog.communicate(timeout=1)[0] or ""
        except (subprocess.TimeoutExpired, OSError):
            raus = ""
        self._dialog = None
        pfade = [z for z in raus.splitlines() if z.strip()]
        if pfade:
            self.dazu(pfade)
        else:
            self.sagen("KEINE DATEI GEWÄHLT")

    def ordner_oeffnen(self, ordner) -> None:
        if ordner is None:
            self.sagen("KEIN DATENORDNER", 4.0)
            return
        try:
            os.makedirs(str(ordner), exist_ok=True)
            if sys.platform.startswith("win"):
                os.startfile(str(ordner))                   # noqa: S606
            elif sys.platform == "darwin":
                subprocess.Popen(["open", str(ordner)])
            else:
                subprocess.Popen(["xdg-open", str(ordner)], stderr=subprocess.DEVNULL, stdout=subprocess.DEVNULL)
            self.sagen("ORDNER GEÖFFNET", 2.0)
        except OSError:
            self.sagen(str(ordner).upper(), 8.0)

    # ── Eingaben ─────────────────────────────────────────────────────
    def ereignis(self, ev) -> None:
        if ev.type == pygame.DROPFILE:
            self.dazu([ev.file])
            return
        if ev.type == pygame.MOUSEBUTTONUP and ev.button == 1:
            for el in self.elemente:
                if isinstance(el, Schieber) and el.zieht:
                    el.zieht = False
                    self._fertig_gezogen(el)
            super().ereignis(ev)
            return
        if ev.type == pygame.MOUSEBUTTONDOWN and ev.button in (1, 3):
            pos = self.app.zu_spiel(ev.pos)
            for el in self.elemente:
                if isinstance(el, Umschalter) and el.klick(pos):
                    el.blaettern(-1 if (ev.button == 3 or pos.x < el.rect.x + 70 + (el.rect.width - 70) // 3) else 1)
                    self._fertig_gezogen(el)
                    self.klang("menue", 0.4)
                    return
                if isinstance(el, Schieber) and el.klick(pos) and ev.button == 1:
                    el.zieht = True
                    el.wert = el.aus_x(int(pos.x))
                    self.geaendert(el)
                    self.klang("menue", 0.3)
                    return
            if ev.button == 3:
                return
        if ev.type == pygame.MOUSEWHEEL:
            maus = self.app.zu_spiel(pygame.mouse.get_pos())
            el = self.gewaehlt()
            if isinstance(el, Schieber) and el.rect.collidepoint(maus) and not el.gesperrt:
                el.aendern(1 if ev.y > 0 else -1)
                self.geaendert(el)
                self._fertig_gezogen(el)
            elif isinstance(el, Umschalter) and el.rect.collidepoint(maus):
                el.blaettern(1 if ev.y > 0 else -1)
                self._fertig_gezogen(el)
            elif MIT.collidepoint(maus) and self.reiter == "stuecke":
                self._oben = max(0, self._oben + (-1 if ev.y > 0 else 1))
                self.aufbauen()
            elif LAG.collidepoint(maus) and self.gruppe != "ablauf":
                self._lage_schieben(-1 if ev.y > 0 else 1)
            return
        super().ereignis(ev)

    def _lage_schieben(self, d: int) -> None:
        namen = [l["kennung"] for l in self.lagen()]
        if self.lage in namen:
            self.lage_waehlen(namen[(namen.index(self.lage) + d) % len(namen)])
            self.klang("menue", 0.3)

    def taste(self, ev) -> None:
        k = ev.key
        if k == pygame.K_ESCAPE:
            self.zurueck()
        elif k in (pygame.K_UP, pygame.K_DOWN):
            d = -1 if k == pygame.K_UP else 1
            if self.gruppe == "ablauf":
                self.ablauf_nr = (self.ablauf_nr + d) % len(K.MUSIK_ABLAEUFE)
                self.ablauf = None
                self.aufbauen()
            else:
                self._lage_schieben(d)
        elif k in (pygame.K_LEFT, pygame.K_RIGHT):
            namen = [g for g, _t in GRUPPEN]
            self.gruppe_waehlen(namen[(namen.index(self.gruppe) + (-1 if k == pygame.K_LEFT else 1)) % len(namen)])
            self.klang("menue", 0.4)
        elif k == pygame.K_TAB and self.gruppe != "ablauf":
            folge = ("stuecke", "klang", "uebergang")
            self.reiter = folge[(folge.index(self.reiter) + 1) % 3]
            self.aufbauen()
        elif k == pygame.K_SPACE:
            if self.gruppe == "ablauf":
                self.ausloesen(ui.Element((0, 0, 0, 0), "ablauf"))
            elif self.stueck() is not None:
                self.ausloesen(ui.Element((0, 0, 0, 0), "probe"))
        elif k in (pygame.K_RETURN, pygame.K_KP_ENTER) and self.gruppe != "ablauf":
            self.lage_waehlen(self.lage)

    def zurueck(self) -> None:
        if self._dialog is not None:
            return
        self.app.werfen()

    def verlassen(self) -> None:
        self._clip_weg()
        self.spieler.probe = None
        self.bib.original.clear()
        o = self.app.opt
        self.app.klaenge.lautstaerke_setzen(o["ton_gesamt"] / 100.0, o["ton_effekte"] / 100.0)
        super().verlassen()

    # ── Ablauf ───────────────────────────────────────────────────────
    def schritt(self, dt: float) -> None:
        super().schritt(dt)
        maus = self.app.zu_spiel(pygame.mouse.get_pos())
        for el in self.elemente:
            if isinstance(el, Schieber) and el.zieht:
                alt = el.wert
                el.wert = el.aus_x(int(maus.x))
                if el.wert != alt:
                    self.geaendert(el)
        self._dialog_pruefen()
        for s in list(self._neu):
            if self.spieler.lader.bereit(s):
                self.spieler.neu_laden(s)
                self._neu.remove(s)
                self.aufbauen()
            elif self.spieler.lader.fehler(s):
                self._neu.remove(s)
        clip_lage = self.lage
        if self.ablauf is not None:
            clip_lage = self._ablauf_schritt(dt)
        elif self.hin_her is not None:
            self.hin_her["t"] += dt
            dauer = K.MUSIK_STUDIO["hin_her_s"]
            unten = ML.darunter(self.lage, None)
            an = int(self.hin_her["t"] // dauer) % 2 == 0
            self.sim = ML.beispiel_lagen(self.lage) if an else ML.beispiel_lagen(unten)
            clip_lage = self.lage if an else (unten or self.lage)
        if self.app.oben is not self:
            return
        self._clip_schritt(dt, clip_lage)

    def _ablauf_schritt(self, dt: float) -> str:
        name, folge = K.MUSIK_ABLAEUFE[self.ablauf_nr]
        self.ablauf["t"] += dt
        t = self.ablauf["t"]
        for lagen, dauer in folge:
            if t < dauer:
                teile = lagen.split("+")
                self.sim = set(teile)
                self.ablauf["jetzt"] = lagen
                return teile[0]
            t -= dauer
        self.ablauf = None
        self.sim = set()
        self.aufbauen()
        return self.lage

    def _clip_schritt(self, dt: float, lage: str) -> None:
        if not self.clip_an:
            return
        vorschau = [k for k in ML.LAGEN.get(lage, {}).get("vorschau", ()) if k in sequenz.SZENEN]
        if lage != self._clip_von:
            self._clip_weg()
            self._clip_von, self._clip_nr = lage, 0
        if not vorschau:
            return
        if self._clip is None:
            self._clip_pause -= dt
            if self._clip_pause > 0:
                return
            from .kinoseite import eigene_lage
            kennung = vorschau[self._clip_nr % len(vorschau)]
            self._clip = sequenz.Abspieler(self.app, [kennung], eigene_lage(self.app), hinweis=" ")
        self._clip.schritt(dt)
        if self._clip.fertig:
            self._clip_weg()
            self._clip_von = lage
            self._clip_nr += 1
            self._clip_pause = 0.4

    def _clip_weg(self) -> None:
        if self._clip is not None:
            self._clip.abbrechen()
        self._clip = None
        self._clip_von = ""

    # ── Bild ─────────────────────────────────────────────────────────
    def _laenge(self, s) -> float:
        g = self.spieler.lader._fertig.get(self.bib.klang_schluessel(s))
        return g.laenge if g is not None else 0.0

    def feld_zeichnen(self, ziel, el) -> None:
        art, name = el.name[0], el.name[2:]
        r = el.rect
        if art == "g":
            an = name == self.gruppe
            if an:
                ziel.fill((44, 30, 16), r)
                ziel.fill(K.C_AMBER, (r.x, r.y, 2, r.height))
            elif el.ueber:
                ziel.fill((26, 20, 15), r)
            SCHRIFT.zeichnen(ziel, dict(GRUPPEN)[name], r.x + 8, r.y + 6, K.C_AMBER_LT if an else K.C_CREAM, 1)
            if name != "ablauf":
                mit = self.bib.lagen_mit_musik()
                zahl = sum(1 for l in self.lagen(name) if l["kennung"] in mit)
                SCHRIFT.zeichnen(ziel, "%d/%d" % (zahl, len(self.lagen(name))), r.right - 4, r.y + 6,
                                 K.C_TEAL if zahl else K.C_MUTED_DK, 1, ausrichtung="rechts")
            return
        if art in ("l", "a"):
            if art == "l":
                an = name == self.lage
                titel = ML.LAGEN[name]["titel"]
                zahl = len(self.bib.stuecke(name, nur_an=True))
                klingt = self.spieler.lage == name
            else:
                an = int(name) == self.ablauf_nr
                titel = K.MUSIK_ABLAEUFE[int(name)][0]
                zahl, klingt = -1, an and self.ablauf is not None
            if an:
                pygame.draw.polygon(ziel, (176, 104, 32), ui.ecken(r, 3))
            elif el.ueber:
                ziel.fill((30, 22, 16), r)
            farbe = (20, 12, 8) if an else K.C_CREAM
            SCHRIFT.zeichnen(ziel, ui.kuerzen(titel, r.width - 30), r.x + 12, r.y + 4, farbe, 1)
            if klingt:
                self._lautsprecher(ziel, r.x + 3, r.y + 3, farbe if an else K.C_TEAL)
            if zahl > 0:
                SCHRIFT.zeichnen(ziel, str(zahl), r.right - 5, r.y + 4, farbe if an else K.C_TEAL, 1, ausrichtung="rechts")
            elif zahl == 0:
                SCHRIFT.zeichnen(ziel, "-", r.right - 5, r.y + 4, farbe if an else K.C_MUTED_DK, 1, ausrichtung="rechts")
            return
        if art == "s":
            nr = int(name)
            alle = self.stuecke()
            if nr >= len(alle):
                return
            s = alle[nr]
            an = nr == self.stueck_nr
            if an:
                ziel.fill((60, 40, 20), r)
                ziel.fill(K.C_AMBER, (r.x, r.y, 2, r.height))
            elif el.ueber:
                ziel.fill((30, 22, 16), r)
            ein = self.bib.stueck_wert(s, "an")
            # Kaestchen: im Spiel dabei oder nicht (Klick darauf schaltet).
            k = pygame.Rect(r.x + 4, r.y + 3, 7, 7)
            pygame.draw.rect(ziel, K.C_TEAL if ein else K.C_MUTED_DK, k, 1)
            if ein:
                ziel.fill(K.C_TEAL, k.inflate(-4, -4))
            klingt = any(st.stueck == s and st.hoerbar() > 0.02 for st in list(self.spieler.stimmen))
            if klingt:
                self._lautsprecher(ziel, r.x + 14, r.y + 2, K.C_AMBER_LT)
            lader = self.spieler.lader
            if lader.fehler(s):
                rechts, rf = "GEHT NICHT", K.C_RED
            elif lader.bereit(s):
                l = self._laenge(s)
                rechts, rf = "%d:%02d" % (int(l // 60), int(l % 60)), K.C_MUTED
            else:
                rechts, rf = "LÄDT", K.C_MUTED_DK
            farbe = K.C_CREAM if ein else K.C_MUTED
            SCHRIFT.zeichnen(ziel, ui.kuerzen(s.name, r.width - 30 - SCHRIFT.breite(rechts)), r.x + 24, r.y + 3, farbe, 1)
            SCHRIFT.zeichnen(ziel, rechts, r.right - 4, r.y + 3, rf, 1, ausrichtung="rechts")

    def _lautsprecher(self, ziel, x, y, farbe) -> None:
        pygame.draw.rect(ziel, farbe, (x, y + 2, 2, 4))
        pygame.draw.polygon(ziel, farbe, [(x + 2, y + 2), (x + 5, y), (x + 5, y + 8), (x + 2, y + 6)])

    def maus_druck(self, pos) -> None:
        # Das Kaestchen einer Stueckzeile schaltet, der Rest der Zeile waehlt.
        for el in self.elemente:
            if el.name.startswith("s:") and el.rect.collidepoint(pos) and pos.x < el.rect.x + 14:
                alle = self.stuecke()
                if int(el.name[2:]) >= len(alle):
                    return
                s = alle[int(el.name[2:])]
                self.bib.stueck_setzen(s, "an", not self.bib.stueck_wert(s, "an"))
                self.klang("menue_ok", 0.5)
                return
        super().maus_druck(pos)

    def rahmen_zeichnen(self, ziel) -> None:
        ziel.fill((12, 9, 8))
        SCHRIFT.zeichnen(ziel, "MUSIK-STUDIO", 10, 9, K.C_AMBER, 2)
        for r in (GRP, LAG, MIT, RE):
            ui.kasten(ziel, r, (62, 48, 34), (18, 14, 11), 4)

    def inhalt_zeichnen(self, ziel) -> None:
        self._links_zeichnen(ziel)
        if self.gruppe == "ablauf":
            self._ablauf_zeichnen(ziel)
        else:
            getattr(self, "_" + self.reiter + "_zeichnen")(ziel)
        self._rechts_zeichnen(ziel)

    def _text(self, ziel, text, x, y, breite, farbe=K.C_MUTED, zeilen=3) -> int:
        teile = _umbrechen(text, breite)[:zeilen]
        for i, z in enumerate(teile):
            SCHRIFT.zeichnen(ziel, z, x, y + i * 10, farbe, 1)
        return y + len(teile) * 10

    def _links_zeichnen(self, ziel) -> None:
        y = GRP.y + 134
        y = self._text(ziel, GRUPPE_TEXT[self.gruppe], GRP.x + 6, y, GRP.width - 12, K.C_MUTED, 5) + 8
        pygame.draw.line(ziel, K.C_LINE_DK, (GRP.x + 6, y - 4), (GRP.right - 7, y - 4))
        # Die Dateien liegen nicht im Spielordner - das soll man sehen.
        y = self._text(ziel, "DEINE DATEIEN LIEGEN IM DATENORDNER, NICHT IM SPIEL: AKTUALISIEREN UND "
                       "DATEIEN PRÜFEN LASSEN SIE IN RUHE.", GRP.x + 6, y, GRP.width - 12, K.C_MUTED_DK, 10) + 4
        filt = "FILTER: BEREIT" if MS.filter_moeglich() else "FILTER: NUMPY FEHLT"
        SCHRIFT.zeichnen(ziel, filt, GRP.x + 6, y, K.C_TEAL if MS.filter_moeglich() else K.C_ORANGE, 1)
        SCHRIFT.zeichnen(ziel, "FFMPEG: %s" % ("JA" if MS.ffmpeg_pfad() else "NEIN"), GRP.x + 6, y + 10,
                         K.C_TEAL if MS.ffmpeg_pfad() else K.C_MUTED_DK, 1)
        if self.gruppe != "ablauf":
            l = ML.LAGEN[self.lage]
            y = LAG.y + 4 + len(self.lagen()) * ZEILE + 10
            pygame.draw.line(ziel, K.C_LINE_DK, (LAG.x + 6, y - 5), (LAG.right - 7, y - 5))
            SCHRIFT.zeichnen(ziel, "WANN", LAG.x + 6, y, K.C_AMBER, 1)
            y = self._text(ziel, l["wann"], LAG.x + 6, y + 11, LAG.width - 12, K.C_CREAM, 6) + 6
            mit = self.bib.lagen_mit_musik()
            unten = ML.darunter(self.lage, mit)
            SCHRIFT.zeichnen(ziel, "SONST KLINGT", LAG.x + 6, y, K.C_AMBER, 1)
            ersatz = ML.LAGEN[unten]["titel"] if unten else ("DIE EINGEBAUTE MUSIK" if self.bib.werte.get("fueller", True) else "STILLE")
            y = self._text(ziel, ersatz, LAG.x + 6, y + 11, LAG.width - 12, K.C_CREAM, 2)
            self._text(ziel, "(WENN DIESE SITUATION ENDET ODER KEINE MUSIK HAT)", LAG.x + 6, y + 1,
                       LAG.width - 12, K.C_MUTED_DK, 3)

    def _kopf_mitte(self, ziel, unter: str) -> None:
        l = ML.LAGEN[self.lage]
        SCHRIFT.zeichnen(ziel, ui.kuerzen(l["titel"], MIT.width - 12), MIT.x + 6, MIT.y + 26, K.C_AMBER, 1)
        SCHRIFT.zeichnen(ziel, ui.kuerzen(unter, MIT.width - 12), MIT.x + 6, MIT.y + 37, K.C_MUTED, 1)

    def _stuecke_zeichnen(self, ziel) -> None:
        alle = self.stuecke()
        an = len(self.bib.stuecke(self.lage, nur_an=True))
        self._kopf_mitte(ziel, "%d STÜCK%s, %d IM SPIEL" % (len(alle), "" if len(alle) == 1 else "E", an))
        SCHRIFT.zeichnen(ziel, "IM SPIEL", MIT.x + 4, MIT.y + 56, K.C_MUTED_DK, 1)
        if not alle:
            y = MIT.y + 70
            y = self._text(ziel, "NOCH KEINE MUSIK FÜR DIESE SITUATION.", MIT.x + 8, y, MIT.width - 16, K.C_CREAM) + 6
            y = self._text(ziel, "DATEIEN EINFACH INS FENSTER ZIEHEN ODER UNTEN + DRÜCKEN. SIE WERDEN KOPIERT, "
                           "NICHT VERÄNDERT.", MIT.x + 8, y, MIT.width - 16, K.C_MUTED, 4) + 6
            formate = " ".join(e[1:].upper() for e in K.MUSIK_EIGEN["direkt"])
            y = self._text(ziel, "FORMATE: " + formate, MIT.x + 8, y, MIT.width - 16, K.C_MUTED_DK, 3)
            mit_ff = " ".join(e[1:].upper() for e in K.MUSIK_EIGEN["mit_ffmpeg"])
            self._text(ziel, ("MIT FFMPEG AUCH: " if MS.ffmpeg_pfad() else "NUR MIT FFMPEG: ") + mit_ff,
                       MIT.x + 8, y + 2, MIT.width - 16, K.C_MUTED_DK, 3)
        elif len(alle) > 9:
            SCHRIFT.zeichnen(ziel, "%d-%d VON %d (MAUSRAD)" % (self._oben + 1, min(len(alle), self._oben + 9), len(alle)),
                             MIT.right - 6, MIT.y + 56, K.C_MUTED_DK, 1, ausrichtung="rechts")
        if len(alle) > 1:
            reihe = "ZUFÄLLIG" if self.bib.lage_wert(self.lage, "reihe") == "zufall" else "DER REIHE NACH"
            SCHRIFT.zeichnen(ziel, "%s, ÜBERBLENDET" % reihe, MIT.x + 6, MIT.bottom - 78, K.C_MUTED_DK, 1)

    def _klang_zeichnen(self, ziel) -> None:
        s = self.stueck()
        if s is None:
            self._kopf_mitte(ziel, "KLANG JE STÜCK")
            self._text(ziel, "ERST UNTER STÜCKE EIN STÜCK HINZUFÜGEN UND WÄHLEN.", MIT.x + 8, MIT.y + 60,
                       MIT.width - 16, K.C_CREAM)
            return
        self._kopf_mitte(ziel, s.name)
        y = MIT.y + 50 + len(KLANG_REGLER) * 16 + 4
        el = self.gewaehlt()
        hilfe = REGLER_HILFE.get(el.name[2:], "") if el is not None and el.name[:2] in ("k:",) else ""
        if not MS.filter_moeglich():
            hilfe = "BASS, HÖHEN, DUMPF, BREITE BRAUCHEN NUMPY. MUSIK_STUDIO INSTALLIERT ES BEIM START."
        if s.schluessel in self.bib.original:
            hilfe = "DU HÖRST GERADE DAS ORIGINAL, OHNE FILTER."
        y = self._text(ziel, hilfe or "FILTER WIRKEN NUR BEIM ABSPIELEN. DIE DATEI SELBST BLEIBT, WIE SIE IST.",
                       MIT.x + 6, y, MIT.width - 12, K.C_TEAL if s.schluessel in self.bib.original else K.C_MUTED, 3)
        if s in self._neu:
            SCHRIFT.zeichnen(ziel, "NEUE FASSUNG LÄDT ...", MIT.x + 6, y + 2, K.C_AMBER, 1)

    def _uebergang_zeichnen(self, ziel) -> None:
        self._kopf_mitte(ziel, "WIE DIE MUSIK KOMMT UND GEHT")
        y = MIT.y + 50 + len(LAGE_REGLER) * 16 + len(LAGE_WAHL) * 17 + 3
        el = self.gewaehlt()
        hilfe = REGLER_HILFE.get(el.name[2:], "") if el is not None and el.name[:2] in ("u:", "w:") else ""
        if self.hin_her is not None:
            dauer = K.MUSIK_STUDIO["hin_her_s"]
            unten = ML.darunter(self.lage, None)
            an = int(self.hin_her["t"] // dauer) % 2 == 0
            rest = dauer - self.hin_her["t"] % dauer
            jetzt = ML.LAGEN[self.lage]["titel"] if an else (ML.LAGEN[unten]["titel"] if unten else "STILLE")
            hilfe = "JETZT: %s - WECHSEL IN %d S" % (jetzt, int(rest) + 1)
        self._text(ziel, hilfe or "ZEIGE AUF EINEN REGLER: HIER STEHT, WAS ER TUT.", MIT.x + 6, y, MIT.width - 12,
                   K.C_TEAL if self.hin_her is not None else K.C_MUTED, 2)

    def _ablauf_zeichnen(self, ziel) -> None:
        name, folge = K.MUSIK_ABLAEUFE[self.ablauf_nr]
        SCHRIFT.zeichnen(ziel, ui.kuerzen(name, MIT.width - 12), MIT.x + 6, MIT.y + 8, K.C_AMBER, 1)
        gesamt = sum(d for _l, d in folge)
        t = self.ablauf["t"] if self.ablauf else -1.0
        y, ab = MIT.y + 24, 0.0
        for lagen, dauer in folge:
            teile = lagen.split("+")
            jetzt = ab <= t < ab + dauer
            if jetzt:
                ziel.fill((60, 40, 20), (MIT.x + 4, y - 2, MIT.width - 8, 12))
            mit = self.bib.lagen_mit_musik()
            klingt = ML.hoechste(set(teile), mit)
            SCHRIFT.zeichnen(ziel, "%d:%02d" % (int(ab // 60), int(ab % 60)), MIT.x + 8, y, K.C_MUTED, 1)
            titel = ML.LAGEN[teile[0]]["titel"]
            SCHRIFT.zeichnen(ziel, ui.kuerzen(titel, 90), MIT.x + 40, y, K.C_AMBER_LT if jetzt else K.C_CREAM, 1)
            # Was dabei wirklich klingt (die hoechste mit Musik).
            ersatz = ML.LAGEN[klingt]["titel"] if klingt else "-"
            SCHRIFT.zeichnen(ziel, ui.kuerzen(ersatz, 60), MIT.right - 6, y,
                             K.C_TEAL if klingt == teile[0] else K.C_MUTED_DK, 1, ausrichtung="rechts")
            y += 13
            ab += dauer
        SCHRIFT.zeichnen(ziel, "RECHTS: WAS DABEI KLINGT", MIT.x + 8, y + 2, K.C_MUTED_DK, 1)
        # Zeitleiste
        b = pygame.Rect(MIT.x + 8, MIT.bottom - 44, MIT.width - 16, 10)
        pygame.draw.rect(ziel, (32, 23, 16), b)
        ab = 0.0
        for _l, dauer in folge:
            x = b.x + int(b.width * ab / gesamt)
            pygame.draw.line(ziel, K.C_MUTED_DK, (x, b.y), (x, b.bottom - 1))
            ab += dauer
        if self.ablauf:
            pygame.draw.rect(ziel, K.C_AMBER, (b.x, b.y + 3, int(b.width * min(1.0, t / gesamt)), b.height - 6))
        SCHRIFT.zeichnen(ziel, "%d:%02d" % (int(gesamt // 60), int(gesamt % 60)), b.right, b.y - 10, K.C_MUTED, 1,
                         ausrichtung="rechts")

    def _rechts_zeichnen(self, ziel) -> None:
        ziel.fill((0, 0, 0), SCHAU)
        if self.clip_an and self._clip is not None:
            self._clip.zeichnen(self._clip_bild, 1.0)
            pygame.transform.smoothscale(self._clip_bild, SCHAU.size, ziel.subsurface(SCHAU))
        else:
            lage = self._clip_von or self.lage
            text = ("CLIP AUS" if not self.clip_an else
                    ("%s: KEIN CLIP (IM MENÜ)" % ML.LAGEN.get(lage, {}).get("titel", "")))
            self._text(ziel, text, SCHAU.x + 8, SCHAU.centery - 4, SCHAU.width - 16, K.C_MUTED_DK, 2)
        y = SCHAU.bottom + 24
        SCHRIFT.zeichnen(ziel, "JETZT ZU HÖREN", RE.x + 6, y, K.C_AMBER, 1)
        y += 12
        stimmen = self.spieler.zustand()
        if not stimmen:
            SCHRIFT.zeichnen(ziel, "KEINE EIGENE MUSIK", RE.x + 6, y, K.C_MUTED_DK, 1)
            y += 11
        for titel, name, laut, richtung in stimmen[-4:]:
            self._balken(ziel, RE.x + 6, y, laut, K.C_AMBER if richtung != "aus" else K.C_MUTED)
            pfeil = {"ein": "+", "aus": "-"}.get(richtung, "")
            SCHRIFT.zeichnen(ziel, ui.kuerzen("%s%s %s" % (pfeil, titel, name), RE.width - 56), RE.x + 50, y,
                             K.C_CREAM if richtung != "aus" else K.C_MUTED, 1)
            y += 11
        from . import musik
        eingebaut = musik.MUSIK.anteil if musik.MUSIK.bereit else 0.0
        self._balken(ziel, RE.x + 6, y, eingebaut, K.C_TEAL_DK)
        SCHRIFT.zeichnen(ziel, "EINGEBAUTE MUSIK", RE.x + 50, y, K.C_MUTED, 1)
        y += 13
        verlauf = self.spieler.verlauf[-2:]
        for _t, text in verlauf:
            SCHRIFT.zeichnen(ziel, ui.kuerzen(text, RE.width - 12), RE.x + 6, y, K.C_MUTED_DK, 1)
            y += 10
        SCHRIFT.zeichnen(ziel, "PROBE-LAUTSTÄRKE", RE.x + 6, RE.y + 211, K.C_AMBER, 1)
        if self.spieler.fehler:
            SCHRIFT.zeichnen(ziel, ui.kuerzen(self.spieler.fehler, RE.width - 12), RE.x + 6, RE.y + 202, K.C_RED, 1)

    def _balken(self, ziel, x, y, wert, farbe) -> None:
        pygame.draw.rect(ziel, (32, 23, 16), (x, y, 40, 7))
        pygame.draw.rect(ziel, farbe, (x, y, int(40 * max(0.0, min(1.0, wert))), 7))

    def fusstext(self) -> str:
        if self.gruppe == "ablauf":
            return "[PFEILE] WÄHLEN   [LEER] ABLAUF STARTEN/ANHALTEN   [ESC] BEENDEN"
        return "DATEIEN INS FENSTER ZIEHEN   [OBEN/UNTEN] SITUATION   [TAB] REITER   [LEER] PROBE   [ESC] BEENDEN"

    def fuss_zeichnen(self, ziel) -> None:
        el = self.gewaehlt()
        maus = self.app.zu_spiel(pygame.mouse.get_pos())
        hilfe = KNOPF_HILFE.get(el.name, "") if el is not None and el.rect.collidepoint(maus) else ""
        text = self.meldung or hilfe or self.fusstext()
        SCHRIFT.zeichnen(ziel, ui.kuerzen(text, K.GAME_W - 16), K.GAME_W // 2, K.GAME_H - 16,
                         K.C_TEAL if self.meldung else K.C_MUTED_DK, 1, ausrichtung="mitte")


def starten() -> int:
    """`python -m dustfront --musikstudio` (und MUSIK_STUDIO.bat/.command)."""
    from .core import App
    from .main import asset_ordner
    app = App("DUSTFRONT - MUSIK-STUDIO", asset_ordner())
    app.schieben(MusikStudio(app))
    app.laufen()
    return 0
