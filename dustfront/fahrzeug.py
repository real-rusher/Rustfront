"""
DUSTFRONT - Der Buggy (seit 0.34.9)
===================================

Ein kleiner Wuestenbuggy, der dort steht, wo die Karte ein F hat. Man
steigt mit E ein und wieder aus; gelenkt wird wie ein Auto, nicht wie die
Figur: W gibt Gas, S bremst und faehrt dann rueckwaerts, A und D lenken -
und gelenkt wird nur, solange er rollt. Shift ist die Handbremse.

**Fahren (seit 0.34.16).** Gemeldet: "natuerlicher, Driften soll sich
realistisch anfuehlen". Vorher drehte er mit festen Grad je Sekunde, und
was seitlich rutschte, klang einfach ab - ein Wagen auf Schienen mit einem
Hauch Wischen. Jetzt ein Einspurmodell, wie es Rennspiele benutzen: eine
Vorder- und eine Hinterachse, jede mit einem Reifen, der seitlich mit dem
Schraeglauf mehr Kraft aufbaut - bis zu seiner Grenze. Darueber rutscht
er und haelt weniger (`gleiten`). Hinten haelt er weniger als vorn, Gas
kostet hinten Seitengriff (Heckantrieb), die Handbremse noch mehr. Daraus
folgt das Driften von selbst: in der schnellen Kurve kommt das Heck, mit
der Handbremse kommt es sofort.

Zwei Hilfen, ohne die es sich mit Tasten nicht fahren liesse: er lenkt
einen Teil des Driftwinkels selbst gegen (`gegenlenken`), und ab einem
Driftwinkel dreht ihn eine Stuetze zurueck, statt ihn sich drehen zu
lassen. Eine Tastatur kennt nur voll oder nichts; ein Fahrer mit Lenkrad
wuerde genau das mit den Haenden tun.

Wo er rutscht, bleiben Reifenspuren im Sand und Staub fliegt - beim Gast
genauso, aus dem gemeldeten `rutschen`. Ein Ton dazu ist seit 0.34.126 weg
(der Besitzer: "den moechte ich nie wieder hoeren" - er kam beim Driften und
beim Aufprall, weil ein Aufprall das Rutschen hochsetzt).

**Zerstoerbar (seit 0.34.18).** Bis dahin war er unzerstoerbar und kein
Ziel. Gemeldet: "autos sollen kaputt gehen koennen und dann respawnen random
auf der map". Jetzt ist der Wagen selbst das Ziel (`trefferbar`): Kugeln,
Splitter, Feuer und Schlaege treffen ihn - und damit auch Deckung, wenn er
leer dasteht. Wer am Steuer sitzt, ist solange selbst kein Ziel; der Wagen
reicht jeden Treffer an ihn weiter, und dort kommt wie bisher nur ein Teil
an (K.FAHRZEUG["schaden_anteil"], mehrspieler.Kaempfer.schaden). Bei null
Leben geht er hoch: Explosion, Schaden im Umkreis, der Fahrer fliegt heraus
und bekommt etwas ab. Das Wrack brennt eine Weile (`wrack_zeit`), dann ist
es weg, und etwas spaeter steht irgendwo auf der Karte ein neuer Wagen -
das Gefecht sucht den Platz (Gefecht._fahrzeuge_erneuern).

**Wer rechnet.** Wie alles im Gefecht der Gastgeber. Beim Gast steht ein
Buggy mit `nur_bild = True`: er wird an die gemeldete Stelle gesetzt und
nur gezeichnet, Staub macht er aus dem gemeldeten Tempo selbst.

**Anstossen.** Ein laenglicher Wagen passt nicht in einen Kreis. Er stoesst
deshalb mit zwei Kreisen an, einer vorn und einer hinten (K.FAHRZEUG
"kreis" und "achse"). Loecher zaehlen fuer Bots als Wand: ihr Wagen bleibt
vor einer Kante stehen. Seit 0.34.146 faehrt ein Mensch darueber hinaus, und
der Wagen faellt eine Ebene tiefer (`fahrzeug_sturz_beginnen`).
"""

from __future__ import annotations

import math
import struct

import pygame

from . import config as K
from .core import Bilder, naehern
from .gastwirkung import beidseitig
from .entities import (RND, Geschoss, Nagelfeld, Partikel, Rauchwolke, Wesen, abschuss_buchen,
                       huelse_werfen, schaden_an, tod_blut, wolke)


_SPURPUNKTE: dict = {}


def _spurpunkt(deck: int) -> pygame.Surface:
    """Ein Punkt Reifenspur: dunkel, halb durchsichtig, 3 x 3 Pixel. Je
    Deckkraft einmal gebaut - es sind viele, und alle gleich."""
    deck = max(0, min(255, deck // 10 * 10))
    s = _SPURPUNKTE.get(deck)
    if s is None:
        s = pygame.Surface((3, 3), pygame.SRCALPHA)
        s.fill((52, 40, 28, deck))
        s.set_at((0, 0), (0, 0, 0, 0))
        s.set_at((2, 2), (0, 0, 0, 0))
        _SPURPUNKTE[deck] = s
    return s


class Buggy(Wesen):
    fraktion = "neutral"
    # Welche Art (seit 0.34.59): geht so ans Netz und an die Karte. Und
    # die Werte, nach denen gefahren wird - der Panzerwagen faehrt mit
    # demselben Einspurmodell, nur mit einem zweiten Satz (K.PANZERWAGEN).
    art = "buggy"
    werte = K.FAHRZEUG
    # Seit 0.34.18 ein Ziel (siehe oben).
    trefferbar = True
    # Treffer am Blech zaehlen nicht als Treffer in der Statistik (die
    # zaehlt, wie oft man Spieler und Gegner trifft), und es spritzen
    # Funken statt Blut.
    zaehlt_treffer = False
    treffer_art = "metall"
    # Die weiche Abstossung der Welt kennt nur Kreise. Wer im Weg steht,
    # schiebt der Buggy selbst beiseite (_beiseite_schieben) - und wer selbst
    # hineinlaeuft, den setzt die Welt sofort wieder hinaus (figur_hinaus,
    # seit 0.34.157).
    schiebt = False
    ist_fahrzeug = True
    # Statt des runden Schattens der Figuren ein eigener, laenglicher
    # (Renderer.wesen_zeichnen fragt nach `schatten_bild`).
    schatten = False
    schatten_bild = "buggy_schatten"
    faellt = False
    hoehe_3d = K.FIGUREN_3D["buggy"]
    # C4 bleibt an ihm kleben und faehrt mit (seit 0.34.11, siehe
    # entities.C4Ladung). Er selbst nimmt keinen Schaden davon, wer drin
    # sitzt, schon.
    c4_haftet = True
    # Seit 0.34.235: Felder, die Bild oder Anzeige lesen, mit ihren
    # Nachkommastellen. Der Gastgeber meldet jedes, das nicht 0 ist, der Gast
    # setzt sie wieder. Ein neues Feld nur hier eintragen - den Rest der
    # Meldung (Gefecht._weltmeldung) muss niemand anfassen.
    NETZ_MEHR = {"ruck": 1, "landen": 0, "_bomben_rest": 1}
    _passt_merk = None        # siehe passt: nur innerhalb von schritt
    # Seit 0.34.154: die Vorhersage des eigenen Wagens beim Gast (gastseite.py)
    # rechnet mit einem Geist - einer Kopie, die nicht in der Welt steht. Er
    # kennt sein Vorbild (`geist_von`, an dem er nicht anstoesst) und die
    # anderen Wagen, wie der Gast sie sieht (`geist_hindernisse`): das Raster
    # der Welt (nahe) baut der Gast nicht.
    geist_von = None
    geist_hindernisse = ()
    # Seit 0.34.65: ein Fahrzeug fragt bei jedem Treffer nach der Art
    # (K.PANZERUNG, entities.schaden_an).
    ist_fahrzeug = True
    # Wie er hochgeht: der Buggy wie eine Granate, Panzer und Panzerwagen
    # mit dem Feuerball der Kanone (Welt.explosion, seit 0.34.59).
    explosion_art = "spreng"

    def __init__(self, pos, ebene: int = 0, winkel: float = 0.0,
                 nur_bild: bool = False) -> None:
        self.max_leben = self.werte["leben"]
        super().__init__(pos, ebene)
        f = self.werte
        self.radius = f.get("kreis", self.radius)
        self.winkel = float(winkel)
        self.fahrer = None            # der Kaempfer am Steuer, beim Gastgeber
        self.gas = 0.0                # -1 bis 1, aus W und S
        self.lenk = 0.0               # -1 bis 1, aus A und D
        self.handbremse = False       # Shift
        self.geschw = pygame.Vector2(0, 0)
        self.gier = 0.0               # Drehung um sich selbst, Radiant je Sekunde
        self.lenkwinkel = 0.0         # Radeinschlag jetzt, Radiant (+ = rechts)
        # 0 bis 1: wie sehr er gerade rutscht. Treibt Spuren, Staub und
        # Quietschen, und geht so an den Gast.
        self.rutschen = 0.0
        self._spur_letzte: dict = {}
        # Wo er zu Beginn stand. Zu jeder neuen Runde kommt er dorthin
        # zurueck, sonst steht nach drei Runden jeder Buggy irgendwo.
        self.start = (pygame.Vector2(pos), int(ebene), float(winkel))
        self.nur_bild = nur_bild
        # Beim Gast: ob jemand drinsitzt und aus welcher Mannschaft. Beim
        # Gastgeber folgt beides aus `fahrer`.
        self.besetzt = False
        self.team = -1
        # Und in welchem Aussehen (seit 0.34.60, art_figuren). Leer: die
        # alte Figur in den Farben der Mannschaft.
        self.skin = ""
        # Seit 0.34.65: wie lange ein EMP ihn noch stilllegt, wie lange die
        # Reifen noch platt sind, was er hinten heraus werfen kann, und
        # was ihn zuletzt traf (fuer die INFO-Ansicht des Testmodus).
        self.emp_rest = 0.0
        self.platt_rest = 0.0
        self._emp_funken = 0.0
        self.hilfe = {}
        self.hilfe_takt = {}
        self.hilfe_auffuellen()
        self.letzter_treffer = None
        self._staub_rest = 0.0
        # Kaputt (seit 0.34.18): ein Wrack, das noch `wrack_rest` brennt.
        # `kaputt_von` hat ihn erledigt - der bekommt auch den Fahrer.
        # `anteil` ist beim Gast das gemeldete Leben (0 bis 1).
        self.kaputt = False
        self.kaputt_von = None
        self.wrack_rest = 0.0
        self.anteil = 1.0
        self._rauch_rest = 0.0
        # Autoball (seit 0.34.232, autoball.py). `mit_boost`: dieser Wagen hat
        # einen Raketenschub; `boost` ist die Taste, `boostet` ob er gerade
        # brennt. `wagen_stoesse`: das Spielfeld loest Wagen an Wagen selbst,
        # andere solche Wagen und ihre Fahrer sind dann kein Hindernis fuer
        # `passt`. `besitzer`: die Spielernummer, wenn der Wagen jemandem gehoert.
        self.mit_boost = False
        self.boost = False
        self.boostet = False
        self.boost_vorrat = 0.0
        self.wagen_stoesse = False
        self.besitzer = None
        self._boost_rest = 0.0

    # ---- Bild ---------------------------------------------------------
    @property
    def bild(self) -> str:
        if self.kaputt:
            return "buggy_wrack"
        return self._insassen_bild("buggy")

    def zeichenpos(self, alpha: float) -> pygame.Vector2:
        """Beim Gast (nur_bild) seit 0.34.153 mit Weiterrollen: das Gefecht
        legt je Bild den ungekappten Anteil der Meldungen in die Welt
        (`misch_roh`), siehe netz_gezeigt."""
        fest = self.__dict__.get("_zeichen_fest")
        if fest is not None:
            return pygame.Vector2(fest)
        if self.__dict__.get("vh_aktiv") and self.welt is not None:
            # Der eigene Wagen des Gasts, vorhergesagt (seit 0.34.154,
            # gastseite.py): zwischen den eigenen Schritten mit dem Bildanteil.
            return self.vorher.lerp(self.pos, getattr(self.welt, "schritt_alpha", alpha))
        if self.nur_bild and self.welt is not None:
            roh = getattr(self.welt, "misch_roh", None)
            if roh is not None:
                return self.netz_gezeigt(roh, getattr(self.welt, "paket_takt", K.NETZ["takt"]))
        return self.vorher.lerp(self.pos, alpha)

    def netz_gezeigt(self, roh: float, takt: float) -> pygame.Vector2:
        """Wo der Wagen beim Gast steht, beim Anteil `roh` der Meldungen
        (0: die vorige, 1: die letzte). Ueber 1 - die naechste ist spaet -
        rollt er mit seinem gemeldeten Tempo weiter, hoechstens bis
        K.NETZ fahrzeug_vorhalt. Vorher blieb er dort stehen und holte mit der
        naechsten Meldung ruckartig auf: vor der ruhigen Welt sah das aus wie
        ein Reissen nach vorn und zurueck."""
        if roh <= 1.0:
            return self.vorher.lerp(self.pos, max(0.0, roh))
        mehr = min(roh, K.NETZ["fahrzeug_vorhalt"]) - 1.0
        return self.pos + self.geschw * (mehr * max(0.0, float(takt)))

    def _insassen_bild(self, grund: str) -> str:
        """Das Bild mit dem, der drinsitzt: leer, im Skin des Fahrers
        (`grund`_skin_<id>[_<team>], seit 0.34.60), sonst in den Farben
        seiner Mannschaft. Beim Gastgeber vom Fahrer, beim Gast gemeldet."""
        if self.fahrer is not None:
            besetzt = True
            team = getattr(self.fahrer, "team", -1)
            skin = getattr(self.fahrer, "skin", "")
        else:
            besetzt, team, skin = self.besetzt, self.team, self.skin
        if not besetzt:
            return grund
        kurz = (K.TEAMS["kombi"][team]["name"].lower()
                if 0 <= team < len(K.TEAMS["kombi"]) else "")
        if skin:
            name = "%s_skin_%s%s" % (grund, skin, "_" + kurz if kurz else "")
            # Nur wenn es das Muster gibt (art_figuren ist geladen) -
            # ohne Zeichnung bliebe sonst ein rotes Fehlbild stehen.
            if Bilder.mass(name):
                return name
        if kurz:
            name = "%s_%s_fahrer" % (grund, kurz)
            if name in K.BILD_MASS:
                return name
        return grund + "_fahrer"

    @property
    def vorn(self) -> pygame.Vector2:
        return pygame.Vector2(1, 0).rotate(self.winkel)

    @property
    def fahrt(self) -> float:
        """Tempo in Fahrtrichtung, rueckwaerts negativ."""
        return self.geschw.dot(self.vorn)

    @property
    def leben_anteil(self) -> float:
        if self.nur_bild:
            return self.anteil
        return max(0.0, self.leben / self.max_leben)

    def seite(self, herkunft) -> str:
        """Von wo ein Treffer kommt: "vorn", "seite" oder "hinten"."""
        if herkunft is None:
            return "seite"
        d = pygame.Vector2(herkunft) - self.pos
        if d.length_squared() < 1.0:
            return "seite"
        s = K.PANZER_SEITEN
        winkel = abs(self.vorn.angle_to(d))
        winkel = min(winkel, 360.0 - winkel)
        if winkel <= s["vorn_bis"]:
            return "vorn"
        if winkel >= s["hinten_ab"]:
            return "hinten"
        return "seite"

    def netz_mehr(self):
        """Fuer die Weltmeldung: {Name: Wert} aus NETZ_MEHR, dazu die Uhren
        eines Kampfhelis und wessen Wagen es ist. 0, wenn nichts davon laeuft."""
        d = {}
        for n, stellen in self.NETZ_MEHR.items():
            v = round(float(self.__dict__.get(n) or 0.0), stellen)
            if v:
                d[n] = v
        uhren = {n: round(v, 1) for n, v in self.__dict__.get("_uhr", {}).items() if v > 0.05}
        if uhren:
            d["uhr"] = uhren
        takt = {n: round(v, 2) for n, v in getattr(self, "takt", {}).items() if n != "kanone" and v > 0.0}
        if takt:
            d["takt"] = takt               # die Kanone steht schon in der Meldung
        magazine = [round(m.laden or 0.0, 2) for m in self._magazine()] if hasattr(self, "_magazine") else ()
        if any(magazine):
            d["mag"] = magazine
        team = getattr(self, "basis_team", None)
        if team in (0, 1):
            d["bt"] = team
        if self.blitz > 0:
            d["bl"] = 1
        if self.max_leben != self.werte["leben"]:
            d["lm"] = round(self.max_leben, 1)      # MECHKOENIG: seine Mechs halten mehr aus
        return d or 0

    def netz_mehr_setzen(self, d: dict) -> None:
        """Beim Gast: was netz_mehr gemeldet hat."""
        self.blitz = K.TREFFER["blitz"] if d.get("bl") else 0.0
        try:
            hoechstens = max(1.0, min(1e5, float(d.get("lm") or self.werte["leben"])))
        except (TypeError, ValueError):
            hoechstens = float(self.werte["leben"])
        self.max_leben = hoechstens
        try:
            for n, stellen in self.NETZ_MEHR.items():
                if n in self.__dict__:
                    v = max(-1e4, min(1e4, float(d.get(n, 0.0))))
                    setattr(self, n, v if stellen else bool(v))
            if "_uhr" in self.__dict__:
                uhren = d.get("uhr") or {}
                for n in self._uhr:
                    self._uhr[n] = max(0.0, min(600.0, float(uhren.get(n, 0.0))))
            if hasattr(self, "takt"):
                kanone = self.takt.get("kanone", 0.0)
                self.takt.clear()
                self.takt.update({str(n): max(0.0, min(600.0, float(v))) for n, v in (d.get("takt") or {}).items()},
                                 kanone=kanone)
            if hasattr(self, "_magazine"):
                magazine = d.get("mag") or ()
                for i, m in enumerate(self._magazine()):
                    m.laden = max(0.0, min(60.0, float(magazine[i]))) if i < len(magazine) else 0.0
        except (TypeError, ValueError, AttributeError):
            pass
        team = d.get("bt")
        if team in (0, 1):
            self.basis_team = team
        elif self.art != "funkwagen":            # der hat seine eigene Meldung (netz_extra)
            self.__dict__.pop("basis_team", None)

    def panzerung(self, art, herkunft=None) -> float:
        """So viel eines Treffers dieser Art kommt am Blech an (K.PANZERUNG,
        K.PANZER_SEITEN). Ohne Art: alles."""
        if art is None:
            return 1.0
        anteil = float(K.PANZERUNG.get(self.art, {}).get(art, 1.0))
        s = K.PANZER_SEITEN
        if art not in s["ohne"]:
            # Je Art eigene Faktoren (seit 0.34.107, Jagdpanzer: dicker vorn).
            eigene = self.werte.get("seiten")
            anteil *= (eigene or s)[self.seite(herkunft)]
        return anteil


    def schaden(self, menge, schub=None, von=None, kugel: bool = False,
                art=None, herkunft=None) -> None:
        """Ein Treffer am Wagen. Was drinsitzt, bekommt ihn auch (seinen
        Teil nimmt Kaempfer.schaden, `fahrer_anteil`) - die Panzerung
        schuetzt das Fahrzeug, nicht den Mann in der Luke. Die eigenen
        Leute treffen den Wagen, aber nicht den Fahrer: Freundfeuer gibt es
        sonst nicht. Weggestossen wird er nicht, `schub` bleibt ungenutzt.

        Seit 0.34.65 mit Art und Herkunft (K.PANZERUNG): eine Kugel
        zerkratzt den Panzer nur, eine Hohlladung geht durch, und hinten
        ist das Blech duenner als vorn. `kugel` ist die alte Schreibweise
        fuer art="kugel"."""
        if self.kaputt or self.nur_bild or not self.lebt:
            return
        menge = float(menge)
        if menge <= 0.0:
            return
        if art is None and kugel:
            art = "kugel"
        if self.freund_drin(von):
            return
        if self.sitzt_drin(von) and art not in K.EIGENES_FAHRZEUG_TRIFFT:
            # Das eigene Fahrzeug (seit 0.34.145): nur eine Explosion schadet
            # ihm - der Panzer, der in die Wand direkt vor sich schiesst.
            return
        gl = self.__dict__.get("kolonne")
        if gl is not None and gl.ist_ziel and getattr(getattr(von, "von", von), "team", -9) == gl.kolonne.team:
            # UEBERFALL (seit 0.34.195): einen gekaperten Zielwagen schiesst die
            # eigene Kolonne nicht kaputt - sonst schenkte sie ROT das Ziel, nur
            # weil einer eingestiegen ist (gesehen: in drei Sekunden zerschossen).
            # Sie jagt ihn und trifft den Fahrer, sobald er aussteigt.
            return
        k = self.fahrer
        if (k is not None and k.lebt and von is not k
                and (von is None or getattr(von, "fraktion", None) != k.fraktion)):
            k.schaden(menge, None, von)
        anteil = self.panzerung(art, herkunft)
        self.leben -= menge * anteil
        self.letzter_treffer = (art or "-", self.seite(herkunft), anteil, menge * anteil)
        if menge * anteil >= K.TREFFER["blitz_fahrzeug_ab"]:
            # Nur was wirklich etwas anrichtet, laesst das Blech aufleuchten (seit
            # 0.34.167): unter MG-Feuer stand ein Mech oder Panzer sonst fast
            # dauernd weiss da - jede Kugel, die nur den Lack kratzt, blitzte.
            self.blitz = K.TREFFER["blitz"]
        if self.leben <= 0.0:
            self._zerstoeren(von)

    def freund_drin(self, von) -> bool:
        """Sitzt ein Kamerad von `von` darin (nicht er selbst)? Dann macht
        sein Treffer dem Wagen nichts (seit 0.34.140, gewuenscht: "man soll
        Fahrzeugen, in denen Teammates sitzen, keinen Schaden mehr machen").
        Vorher ging der Wagen kaputt und nahm die Leute darin mit."""
        fraktion = getattr(von, "fraktion", None) if von is not None else None
        if not fraktion:
            return False
        for k in [self.fahrer] + list(self.__dict__.get("_mitfahrer") or ()):
            if k is not None and k is not von and getattr(k, "lebt", False) \
                    and getattr(k, "fraktion", None) == fraktion:
                return True
        return False

    def sitzt_drin(self, von) -> bool:
        """Sitzt `von` selbst darin (am Steuer oder mitfahrend)? Seit
        0.34.145 (gewuenscht: "dass man seinem eigenen Fahrzeug keinen
        Schaden macht, ausser mit einer Explosion"): dann schadet ihm nur,
        was in K.EIGENES_FAHRZEUG_TRIFFT steht."""
        if von is None:
            return False
        return von is self.fahrer or von in (self.__dict__.get("_mitfahrer") or ())

    # ---- EMP, Reifen, Heckhilfen (seit 0.34.65) ----------------------
    def emp_treffen(self, dauer: float) -> None:
        """Ein EMP: Motor, Lenkung und Waffen fallen fuer `dauer` aus."""
        if self.kaputt or self.nur_bild:
            return
        if self.emp_rest <= 0.0 and self.welt is not None:
            self.welt.klang("emp_aus", 0.8, self.pos, self.ebene)
        self.emp_rest = max(self.emp_rest, float(dauer))

    def platt_treffen(self, dauer: float) -> None:
        if self.kaputt or self.nur_bild:
            return
        self.platt_rest = max(self.platt_rest, float(dauer))
        if self.welt is not None:
            self.welt.klang("reifen_platt", 0.8, self.pos, self.ebene)

    def hilfe_auffuellen(self) -> None:
        """Volle Ladungen fuer das, was diese Art hinten heraus werfen kann."""
        self.hilfe = {n: int(h["ladungen"]) for n, h in K.FAHRZEUG_HILFE.items()
                      if self.art in h["arten"]}
        self.hilfe_takt = {}

    def heck(self, weiter: float = 0.0) -> pygame.Vector2:
        """Ein Punkt hinter dem Wagen."""
        f = self.werte
        hinten = f.get("hinten", -(f.get("achse", 14.0) + f.get("kreis", 13.0)))
        return self.pos + self.vorn * (hinten - 6.0 - weiter)

    def hilfe_nutzen(self, name: str) -> bool:
        """Hecknebel oder Nagelstreuer ausloesen. False: geht gerade nicht
        (keine Ladung, noch im Takt, EMP, Wrack, diese Art hat es nicht)."""
        w = self.welt
        if (w is None or self.kaputt or self.nur_bild or self.emp_rest > 0.0
                or self.hilfe.get(name, 0) <= 0 or self.hilfe_takt.get(name, 0.0) > 0.0):
            return False
        h = K.FAHRZEUG_HILFE[name]
        self.hilfe[name] -= 1
        self.hilfe_takt[name] = h["takt"]
        if name == "hecknebel":
            for i in range(h["wolken"]):
                w.rauch.append(Rauchwolke(self.heck(h["abstand"] * i), self.ebene,
                                          radius=h["radius"], dauer=h["dauer"]))
            w.explosion(self.heck(), self.ebene, 0.0, "rauch")
        elif name == "nagelstreuer":
            w.naegel.append(Nagelfeld(self.heck(K.NAEGEL["radius"] * 0.6), self.ebene,
                                      von=self.fahrer))
            w.klang("aufheben", 0.7, self.pos, self.ebene)
        return True

    @beidseitig
    def _emp_funkeln(self, dt: float) -> None:
        """Blaue Funken, solange der EMP wirkt - beim Gastgeber und beim Gast."""
        if self.emp_rest <= 0.0 or self.kaputt or self.welt is None:
            return
        self._emp_funken -= dt
        if self._emp_funken > 0.0:
            return
        self._emp_funken = K.EMP["funken_takt"]
        stelle = self.pos + pygame.Vector2(RND.uniform(-14, 14), RND.uniform(-10, 10)).rotate(self.winkel)
        wolke(self.welt, stelle, 2, 70, 0.25, (150, 220, 255), self.ebene, 1, "funke")

    def _zerstoeren(self, von) -> None:
        """Er geht hoch. Der Fahrer wird vom Gefecht herausgeholt
        (`kaputt` ist das Zeichen dafuer), alles im Umkreis bekommt
        Schaden."""
        f = self.werte
        self.kaputt = True
        self.kaputt_von = von
        self.leben = 0.0
        # Im Raster bleibt er: das Wrack haelt andere Wagen auf. Kugeln
        # gehen trotzdem hindurch - Welt.treffer nimmt nur, wer noch Leben hat.
        self.wrack_rest = f["wrack_zeit"]
        self.gas = self.lenk = 0.0
        self.handbremse = False
        w = self.welt
        if w is None:
            return
        r = f["explosion_radius"]
        w.explosion(self.pos, self.ebene, r, self.explosion_art, von)
        from . import zerstoerung
        zerstoerung.explosion(w, self.pos, self.ebene, "fahrzeug", von)
        w.klang("c4_explosion", 0.8, self.pos, self.ebene)
        for ding in list(w.nahe(self.pos, r + 30, self.ebene)):
            if (ding is self or ding is self.fahrer or not ding.lebt
                    or not getattr(ding, "trefferbar", False)):
                continue
            weit = self.pos.distance_to(ding.pos)
            if weit >= r:
                continue
            anteil = (1.0 - weit / r) * w.deckung_anteil(self.pos, ding.pos, self.ebene)
            schub = ding.pos - self.pos
            if schub.length_squared() > 0.01:
                schub = schub.normalize() * 240 * anteil
            schaden_an(ding, f["explosion_schaden"] * anteil, schub, von, "spreng", self.pos)

    @beidseitig
    def wrack_qualm(self, dt: float) -> None:
        """Das Wrack qualmt und glimmt - beim Gastgeber und beim Gast."""
        if not self.kaputt or self.welt is None:
            return
        self._rauch_rest -= dt
        if self._rauch_rest > 0.0:
            return
        self._rauch_rest = K.FAHRZEUG["rauch_takt"]
        wolke(self.welt, self.pos - self.vorn * 10, 1, 26, 1.6, (52, 48, 46),
              self.ebene, 3, "staub", 60, -90.0, 0.8)
        wolke(self.welt, self.pos - self.vorn * 14, 1, 40, 0.5, (255, 140, 50),
              self.ebene, 1, "funke", 90, -90.0, 2.0)

    # ---- Anstossen ----------------------------------------------------
    def kreise(self, pos=None, winkel=None) -> tuple:
        """Die beiden Kreise, mit denen er anstoesst: vorn und hinten."""
        pos = self.pos if pos is None else pos
        winkel = self.winkel if winkel is None else winkel
        achse = pygame.Vector2(self.werte["achse"], 0).rotate(winkel)
        m = self.werte.get("mitte", 0.0)
        if m:
            # Wo das Bild nicht mittig sitzt (seit 0.34.138, K.* mitte).
            pos = pos + pygame.Vector2(m, 0).rotate(winkel)
        return (pos + achse, pos - achse)

    def beruehrt(self, pos, radius: float) -> bool:
        """Liegt ein Kreis an `pos` am Wagen an?"""
        grenze = (self.radius + radius) ** 2
        return any(c.distance_squared_to(pos) <= grenze for c in self.kreise())

    def rand_punkt(self, pos) -> pygame.Vector2:
        """Der Punkt am Blech, der `pos` am naechsten ist (`pos` selbst,
        wenn es am Wagen oder darin liegt). Seit 0.34.95 fuer Raketen: ein
        Treffer am Bug ist ein Volltreffer, auch wenn die Mitte des Wagens
        weit weg liegt."""
        pos = pygame.Vector2(pos)
        c = min(self.kreise(), key=lambda k: k.distance_squared_to(pos))
        ab = pos - c
        if ab.length_squared() <= self.radius * self.radius:
            return pos
        return c + ab.normalize() * self.radius

    def passt(self, pos, winkel=None) -> bool:
        """Kann er hier stehen? Mauern, Loecher und alles Unverschiebbare
        (Zielpuppe, Koloss) halten ihn auf; Menschen und gewoehnliche
        Gegner nicht, die schiebt er beiseite."""
        w = self.welt
        if w is None:
            return True
        # Innerhalb des eigenen Schritts (seit 0.34.75): dieselbe Frage
        # zweimal - Drehen um null und Fahren um null, wenn er steht - hat
        # dieselbe Antwort, dazwischen bewegt sich in der Welt nichts.
        merk = self._passt_merk
        if merk is not None:
            schluessel = (pos.x, pos.y, self.winkel if winkel is None else winkel)
            if merk[0] == schluessel:
                return merk[1]
            antwort = self._passt_rechnen(w, pos, winkel)
            self._passt_merk = (schluessel, antwort)
            return antwort
        return self._passt_rechnen(w, pos, winkel)

    def _frei_gemerkt(self, w, nr: int, c, r: float) -> bool:
        """w.frei(c, r, ebene, True), je Kreis gemerkt (seit 0.34.75): ein
        stehender Wagen fragt jeden Schritt dasselbe. Die Antwort haengt nur
        an Ort und Radius und an den Kacheln unter dem Kreis - die werden
        jedesmal verglichen."""
        e = w.ebene(self.ebene)
        T = K.TILE
        lf = self.loch_ist_wand
        x0, x1 = int((c.x - r) // T), int((c.x + r) // T)
        y0, y1 = int((c.y - r) // T), int((c.y + r) // T)
        b = e.breite
        if not (0 <= x0 and x1 < b and 0 <= y0 and y1 < e.hoehe):
            return w.frei(c, r, self.ebene, lf)
        schluessel = (c.x, c.y, r, x0, y0, lf)
        merk = self.__dict__.get("_frei_merk")
        if merk is None:
            merk = self._frei_merk = {}
        hit = merk.get(nr)
        if hit is None or hit[0] != schluessel or hit[1] is not e:
            # Er faehrt (seit 0.34.142): die Kacheln erst merken, wenn er
            # wieder auf derselben Stelle steht - beim Fahren half der Zettel
            # nie und kostete jede Pruefung die Ausschnitte.
            antwort = w.frei(c, r, self.ebene, lf)
            merk[nr] = (schluessel, e, None, antwort)
            return antwort
        kacheln = e.kacheln
        reihen = [kacheln[ty * b + x0: ty * b + x1 + 1] for ty in range(y0, y1 + 1)]
        if hit[2] is not None and hit[2] == reihen:
            return hit[3]
        antwort = w.frei(c, r, self.ebene, lf)
        merk[nr] = (schluessel, e, reihen, antwort)
        return antwort

    def _nahe_fuer_passt(self, w, pos, weite: float) -> list:
        """Wer fuer passt in Frage kommt: aus dem Raster der Welt - beim Geist
        (siehe oben) die anderen Wagen des Gasts, ohne das eigene Vorbild."""
        # Was fliegt, haelt am Boden keinen auf (seit 0.34.214, gemeldet:
        # Tragschrauber "stuck"): ein Heli, der ueber der Startbahn schwebte,
        # hielt die Tragschrauber darunter fest - sie kamen nie auf Abhebetempo.
        if self.geist_von is None:
            return [a for a in w.nahe(pos, weite, self.ebene) if not getattr(a, "in_der_luft", False)]
        grenze = (weite + 40.0) ** 2
        return [a for a in self.geist_hindernisse
                if a is not self.geist_von and a.ebene == self.ebene
                and a.pos.distance_squared_to(pos) <= grenze and not getattr(a, "in_der_luft", False)]

    def _passt_rechnen(self, w, pos, winkel) -> bool:
        r = self.radius
        kreise = self.kreise(pos, winkel)
        for nr, c in enumerate(kreise):
            if not self._frei_gemerkt(w, nr, c, r):
                return False
        for a in self._nahe_fuer_passt(w, pos, self.werte["achse"] + r + 40):
            if getattr(a, "rechteckig", False):
                # Ein Panzer oder Panzerwagen (seit 0.34.59): Kreis an Rechteck.
                if a.lebt and self._haelt_auf(a, pos, winkel, lambda p_, w_, a=a: any(
                        a.beruehrt(c, r) for c in self.kreise(p_, w_))):
                    return False
                continue
            if self.wagen_stoesse and (getattr(a, "wagen_stoesse", False)
                                       or getattr(a, "im_fahrzeug", False)):
                # Autoball: Wagen an Wagen rechnet das Spielfeld (autoball.py)
                # mit Impuls, und ein Fahrer ist Teil seines Wagens. Als
                # Hindernis hier hielten sie zwei Wagen, die sich beruehren,
                # aneinander fest.
                continue
            if isinstance(a, Buggy) and a is not self:
                # Andere Wagen: Kreis an Kreis (seit 0.34.18 stehen sie im
                # Raster, weil man sie treffen kann - vorher hielt nur der
                # Fahrer des anderen Wagens einen auf, ein leerer gar nicht).
                if self._haelt_auf(a, pos, winkel, lambda p_, w_, a=a: any(
                        c.distance_squared_to(d) < (r + a.radius) ** 2
                        for c in self.kreise(p_, w_) for d in a.kreise())):
                    return False
                continue
            if (a is self.fahrer or not a.lebt or a.flug > 0
                    or getattr(a, "schiebbar", True)
                    or getattr(a, "am_boden", False)):
                continue
            if self._haelt_auf(a, pos, winkel, lambda p_, w_, a=a: any(
                    c.distance_squared_to(a.pos) < (r + a.radius) ** 2 for c in self.kreise(p_, w_))):
                return False
        return True

    def _haelt_auf(self, a, pos, winkel, trifft) -> bool:
        """Haelt `a` den Wagen an `pos` (mit `winkel`) auf? `trifft(pos,
        winkel)` sagt, ob sie sich dort beruehren.

        Seit 0.34.157 (gemeldet: "die Bewegung startet nicht bzw. nur um einen
        Pixel und stoppt dann", "aus engen Orten heraus manoevrieren ist
        unglaublich schwer"): steckt `a` schon jetzt im Wagen - zwei Wagen, die
        dicht nebeneinander abgesetzt wurden, einer, der angeschoben wurde -,
        haelt es ihn nur noch auf, wenn er naeher heranfaehrt. Vorher war jede
        Lage verboten, die sich noch beruehrte, also auch jede, die davon weg
        fuehrte: der Wagen sass fest, vorwaerts wie rueckwaerts.

        Nur innerhalb des eigenen Fahrschritts (`_passt_merk` gesetzt): wer
        einen Platz sucht (Spawner, Wiederaufbau, Aussteigen), fragt nach
        einem Ort, an dem nichts steckt - sonst passte dort, wo der Wagen
        gerade steht, auch ein zweiter."""
        if not trifft(pos, winkel):
            return False
        if self._passt_merk is None or not trifft(self.pos, self.winkel):
            return True
        return pos.distance_squared_to(a.pos) < self.pos.distance_squared_to(a.pos) - 1e-6

    # ---- Ablauf -------------------------------------------------------
    def schritt(self, dt: float) -> None:
        super().schritt(dt)
        if self.nur_bild or self.welt is None:
            return
        if self.sturz_rest > 0.0 or self.flug > 0.0:
            # Er faellt ueber eine Kante (seit 0.34.146, sturz_schritt): kein
            # Gas, keine Lenkung, keine Reibung - nur der Flug.
            self.tempo.update(self.geschw)
            return
        self._nachfedern(dt)
        if self.kaputt:
            self.wrack_rest = max(0.0, self.wrack_rest - dt)
            self.wrack_qualm(dt)
        for n in list(self.hilfe_takt):
            self.hilfe_takt[n] = max(0.0, self.hilfe_takt[n] - dt)
        self.platt_rest = max(0.0, self.platt_rest - dt)
        # Ein EMP legt alles still: kein Gas, keine Lenkung (seit 0.34.65).
        # Rollen und gebremst werden geht weiter - die Physik bleibt.
        stromlos = self.emp_rest > 0.0
        if stromlos:
            self.emp_rest = max(0.0, self.emp_rest - dt)
            self._emp_funkeln(dt)
        fahrer = self.fahrer is not None and not self.kaputt and not stromlos
        if (self.fahrer is None and not self.kaputt and self.geschw.length_squared() < 0.01
                and abs(getattr(self, "gier", 0.0)) < 1e-4):
            # Er steht leer und still (seit 0.34.131): keine Physik, kein
            # Drehen, kein Staub. Die Karten mit Front haben bis zu 15 Wagen
            # je Seite an ihren Basen - gemessen ein Sechstel jedes Schritts.
            # Was ihn anstoesst (Explosion, Rammen), gibt ihm Tempo und weckt ihn.
            self.tempo.update(0, 0)
            self._ruhe_takt = getattr(self, "_ruhe_takt", 0.0) - dt
            if self._ruhe_takt <= 0.0:
                self._ruhe_takt = 0.1
                self._beiseite_schieben()
            # Auch still: ueber die Kante gezogen oder geschoben, faellt er.
            self._kante_pruefen()
            return
        self._boost_fuehren(dt, fahrer)
        self._physik(dt, self.gas if fahrer else 0.0,
                     self.lenk if fahrer else 0.0,
                     bool(self.handbremse) and fahrer)
        if self.platt_rest > 0.0:
            # Platte Reifen: mehr als einen Teil des Hoechsttempos gibt es nicht.
            hoechst = self.werte["hoechst"] * K.NAEGEL["platt_tempo"]
            if self.geschw.length() > hoechst:
                self.geschw.scale_to_length(hoechst)
        if self.welt is not None and not getattr(self, "luft", False) \
                and self.welt.seicht(self.pos, self.ebene):
            # Durch die Furt (seit 0.34.131): langsamer, und es spritzt.
            hoechst = self.werte["hoechst"] * K.WASSER["seicht_fahrzeug"]
            v = self.geschw.length()
            if v > hoechst:
                self.geschw.scale_to_length(hoechst)
            self._spritz_rest = getattr(self, "_spritz_rest", 0.0) - dt
            if v > 20.0 and self._spritz_rest <= 0.0:
                self._spritz_rest = K.WASSER["spritzer_takt"]
                from . import effekte
                effekte.spritzer(self.welt, effekte.random, self.pos.x, self.pos.y, self.ebene,
                                 self.werte.get("halb", 16.0) * 1.8, 12, 60.0 + v * 0.3)
        self._mauer_befreien()
        if fahrer and self.welt is not None and getattr(self.welt, "zerstoerung_an", True):
            # Baeume umfahren, Holzkisten zermalmen
            # (seit 0.34.170) - vor dem Fahren, sonst haelt ihn der Baum auf.
            from . import zerstoerung
            zerstoerung.fahrzeug_kontakt(self, dt)
        self._passt_merk = ((), False)          # ab hier merken (passt)
        try:
            self._drehen(dt)
            self._fahren(dt)
        finally:
            self._passt_merk = None
        self.tempo.update(self.geschw)
        self._beiseite_schieben()
        self._staub(dt)
        self._spuren()
        self._boost_flamme(dt)
        if fahrer:
            self._motor(dt)
        self._kante_pruefen()

    # ---- Boost (Autoball, seit 0.34.232) ----------------------------------
    def _boost_fuehren(self, dt: float, fahrer: bool) -> None:
        """Brennt der Boost? Er braucht Vorrat; leer geht er aus und zuendet
        erst wieder ab einem kleinen Rest - sonst flackerte er an der Null.
        Ohne Druck laedt er langsam nach."""
        if not self.mit_boost:
            self.boostet = False
            return
        a = K.AUTOBALL
        will = bool(self.boost) and fahrer
        if will and (self.boostet or self.boost_vorrat >= a["boost_mindest"]):
            if not self.boostet and self.welt is not None:
                self.welt.klang("autoball_boost", 0.45, self.pos, self.ebene)
            self.boostet = self.boost_vorrat > 0.0
            self.boost_vorrat = max(0.0, self.boost_vorrat - a["boost_verbrauch"] * dt)
        else:
            self.boostet = False
            self.boost_vorrat = min(a["boost_voll"],
                                    self.boost_vorrat + a["boost_laden"] * dt)

    @beidseitig
    def _boost_flamme(self, dt: float) -> None:
        """Funken aus dem Auspuff, solange der Boost brennt - beim Gast
        aus dem gemeldeten `boostet`."""
        if not self.boostet or self.welt is None:
            self._boost_rest = 0.0
            return
        self._boost_rest -= dt
        if self._boost_rest > 0.0:
            return
        self._boost_rest = K.AUTOBALL["boost_takt"]
        hinten = self.pos - self.vorn * 25
        richtung = self.winkel + 180.0
        wolke(self.welt, hinten, 3, 160, 0.28, (255, 196, 92), self.ebene, 2,
              "funke", 30, richtung, 4.0)
        wolke(self.welt, hinten, 2, 90, 0.35, (255, 120, 50), self.ebene, 2,
              "funke", 50, richtung, 4.0)

    # ---- Ueber eine Kante: eine Ebene tiefer (seit 0.34.146) -----------------
    # Gewuenscht: "eine Animation, wenn ein Fahrzeug eine Ebene herunterfaellt".
    # Bis dahin waren Loecher fuer Fahrzeuge Waende - ein Wagen blieb an jeder
    # Kante stehen. Jetzt faehrt ein Mensch darueber hinaus: der Wagen fliegt
    # mit seinem Schwung weiter, senkt die Nase, faellt (gezeichnet mit dem
    # Massstab seiner Hoehe, render.fliegende_zeichnen; die Ansicht der
    # Insassen sinkt mit) und schlaegt unten auf (`fahrzeug_aufschlag`).
    sturz_kippen = 0.0              # Grad, so weit ist die Nase gesenkt (fuers Bild)

    @property
    def loch_ist_wand(self) -> bool:
        """Bots fahren nie ueber eine Kante: ihre Wege meiden Loecher, und wer
        so lenkt, soll nicht aus Versehen abstuerzen. Menschen schon - und ein
        leerer Wagen, den jemand schiebt."""
        k = self.fahrer
        return bool(k is not None and getattr(k, "ist_bot", False))

    def _kante_pruefen(self) -> None:
        if (self.ebene <= 0 or self.kaputt or getattr(self, "luft", False)
                or self.flug > 0.0 or self.sturz_rest > 0.0):
            return
        if self.welt.loch_unter(self):
            self.fahrzeug_sturz_beginnen()

    def fahrzeug_sturz_beginnen(self) -> None:
        """Die Mitte ist ueber dem Nichts: er faellt bis zur naechsten Ebene,
        die hier Boden hat. Wo er aufkommt, steht jetzt schon fest - vorn,
        wohin ihn sein Schwung traegt, oder daneben, wenn dort kein Platz ist."""
        w = self.welt
        f = K.FAHRZEUG_STURZ
        ziel = w.boden_unter(self.pos, self.ebene)
        dz = max(1.0, w.hoehe(self.ebene) - w.hoehe(ziel))
        dauer = math.sqrt(2.0 * dz / K.STURZ["schwerkraft"])
        self.geschw *= f["schwung"]
        start = pygame.Vector2(self.pos)
        lande = start + self.geschw * dauer
        self.ebene = ziel
        if not self.passt(lande):
            gefunden = None
            for weit in range(12, int(f["suche_weit"]) + 1, 12):
                for i in range(16):
                    p = lande + pygame.Vector2(weit, 0).rotate(i * 22.5)
                    if self.passt(p):
                        gefunden = p
                        break
                if gefunden is not None:
                    break
            lande = gefunden if gefunden is not None else lande
        self._sturz_start = start
        self._sturz_lande = lande
        # Faehrt er rueckwaerts hinunter, senkt sich das Heck.
        self._sturz_vorwaerts = self.geschw.dot(self.vorn) >= 0.0
        self.flug = dz
        self.sturz_hoehe = dz
        self.sturz_dauer = dauer
        self.sturz_rest = dauer
        self.sturz_ziel = None
        self.sturz_kippen = 0.0
        w.klang("sturz", 0.5, self.pos, ziel)

    def sturz_schritt(self, dt: float) -> None:
        """Wie die Figur faellt (Wesen.sturz_schritt), aber auf vorbestimmter
        Bahn vom Rand zum Landeplatz und mit gesenkter Nase."""
        if not hasattr(self, "_sturz_lande"):
            Wesen.sturz_schritt(self, dt)
            return
        self.sturz_rest -= dt
        t = max(0.0, self.sturz_dauer - self.sturz_rest)
        u = min(1.0, t / max(1e-6, self.sturz_dauer))
        self.flug = max(0.0, self.sturz_hoehe - 0.5 * K.STURZ["schwerkraft"] * t * t)
        self.pos.update(self._sturz_start.lerp(self._sturz_lande, u))
        self.sturz_kippen = K.FAHRZEUG_STURZ["kippen"] * min(1.0, u * 1.3) * (1 if self._sturz_vorwaerts else -1)
        if self.sturz_rest <= 0.0:
            self.flug = 0.0
            self.fahrzeug_aufschlag()

    def fahrzeug_aufschlag(self) -> None:
        """Unten: Staub, Brocken, Funken, ein Schlag - und Schaden je Fallhoehe,
        am Wagen, an den Insassen und an jedem, auf den er faellt."""
        f = K.FAHRZEUG_STURZ
        w = self.welt
        h = self.sturz_hoehe
        self.sturz_hoehe = 0.0
        self.__dict__.pop("_sturz_start", None)
        self.__dict__.pop("_sturz_lande", None)
        self.vorher.update(self.pos)
        self.geschw *= f["ausrollen"]
        self.tempo.update(self.geschw)
        self._federn = f["nachfedern"]
        # Staub, Brocken, Funken, Schlag und Ton - auch beim Gast (Welt.explosion).
        w.explosion(pygame.Vector2(self.pos), self.ebene, float(h), "fahrzeug_aufprall", None)
        # Wen er unter sich begraebt.
        reich = float(getattr(self, "huelle_radius", 0.0) or self.radius) + 4.0
        for a in list(w.nahe(self.pos, reich + 20.0, self.ebene)):
            if (a is self or not getattr(a, "lebt", False) or getattr(a, "ist_fahrzeug", False)
                    or getattr(a, "im_fahrzeug", False) or getattr(a, "fraktion", "") == "geschoss"
                    or a.pos.distance_to(self.pos) > reich + float(getattr(a, "radius", 8.0))):
                continue
            weg = a.pos - self.pos
            schub = weg.normalize() * 220.0 if weg.length_squared() > 1.0 else pygame.Vector2(220.0, 0)
            if hasattr(a, "schaden"):
                a.schaden(f["quetschen"], schub, None)
        # Die Insassen: der Schlag geht durch.
        for k in [self.fahrer] + list(self.__dict__.get("_mitfahrer") or ()):
            if k is None or not getattr(k, "lebt", False):
                continue
            menge = f["insassen_je_100"] * h / 100.0
            if hasattr(k, "sturz_schaden"):
                k.sturz_schaden(menge)
            elif hasattr(k, "schaden"):
                k.schaden(menge, None, None)
        self.schaden(self.max_leben * f["wagen_je_100"] * h / 100.0, None, None, art="ramm")

    def _nachfedern(self, dt: float) -> None:
        """Nach dem Aufschlag wippt er kurz nach (nur das Bild)."""
        rest = self.__dict__.get("_federn", 0.0)
        if rest <= 0.0:
            if self.sturz_kippen:
                self.sturz_kippen = 0.0
            return
        rest = max(0.0, rest - dt)
        self._federn = rest
        u = 1.0 - rest / K.FAHRZEUG_STURZ["nachfedern"]
        self.sturz_kippen = -12.0 * math.sin(u * math.pi * 2.0) * (1.0 - u)

    def _motor(self, dt: float) -> None:
        """Kein Motor als Schleife - ein kurzes Brummen in einem Takt, solange
        er faehrt. Seit 0.34.143 fuer jeden Wagen (vorher nur Panzer und
        Panzerwagen, und Jagdpanzer und Flakwagen suchten einen Ton, den es
        nicht gab); welcher, steht in den Werten (`motor_klang`). In der
        Luft dreht der Rotor immer, auch ohne Gas."""
        name = self.werte.get("motor_klang")
        if not name or self.welt is None:
            return
        self._motor_rest = getattr(self, "_motor_rest", 0.0) - dt
        if self._motor_rest > 0.0:
            return
        self._motor_rest = self.werte.get("motor_takt", 0.4)
        tempo = self.geschw.length()
        luft = bool(getattr(self, "luft", False))
        if (not luft and tempo < 3.0 and abs(getattr(self, "gier", 0.0)) < 0.05
                and abs(self.gas) < 0.1):
            return
        anteil = 1.0 if luft else min(1.0, tempo / max(1.0, self.werte["hoechst"]))
        self.welt.klang(name, 0.3 + 0.35 * anteil, self.pos, self.ebene)

    def _drehen(self, dt: float) -> None:
        """Drehen nur, wenn er danach noch passt - sonst klemmte er sich an
        einer Mauer fest. Stattdessen verliert er die Drehung."""
        neu = (self.winkel + math.degrees(self.gier * dt) + 180.0) % 360.0 - 180.0
        if self.passt(self.pos, neu):
            self.winkel = neu
        else:
            self.gier *= -0.2

    def stick_steuern(self, richtung) -> tuple:
        """(Gas, Lenkung) aus einer Richtung im Bild, fuer einen Stick.

        W/A/S/D auf einen Stick gelegt fuehlte sich falsch an (gemeldet):
        nach rechts gedrueckt lenkte er nach rechts *von sich aus*, also
        bei einem Wagen, der nach unten faehrt, im Bild nach links. Hier
        zeigt der Stick, wohin es gehen soll - wie beim Laufen. Er lenkt
        dorthin, gibt so viel Gas, wie weit der Stick gedrueckt ist, und
        wendet, wenn es hinter ihn geht. Fast genau entgegen bremst er,
        und steht er fast, faehrt er rueckwaerts."""
        f = self.werte
        r = pygame.Vector2(richtung)
        staerke = min(1.0, r.length())
        if staerke < f["stick_tot"]:
            return 0.0, 0.0
        soll = math.degrees(math.atan2(r.y, r.x))
        ab = (soll - self.winkel + 180.0) % 360.0 - 180.0
        if abs(ab) >= f["stick_zurueck"]:
            if self.fahrt > f["stick_bremsen_ab"]:
                return -1.0, 0.0                       # erst bremsen
            return -staerke, 0.0                       # dann rueckwaerts
        if self.fahrt < -K.FAHRZEUG_STICK["rueck_halten"]:
            # Noch zuegig rueckwaerts (seit 0.34.157 faehrt er schneller
            # zurueck): erst anhalten. Eingeschlagen drehte er rueckwaerts
            # gegen den Stick und kam nicht auf die Seite, die er zeigt.
            return 1.0, 0.0
        lenk =max(-1.0, min(1.0, ab / f["stick_voll_lenken"]))
        gas = staerke if abs(ab) < f["stick_wenden"] else staerke * 0.5
        return gas, lenk

    def fahr_eingabe(self, will, stick: bool = False) -> tuple:
        """(Gas, Lenkung) aus der Eingabe eines Menschen am Steuer: mit Stick
        (Touch) wie stick_steuern, sonst ist die Richtung W/A/S/D im Bild
        (W ist y < 0). Seit 0.34.154 an einer Stelle, weil Gastgeber und
        Vorhersage des Gasts genau dasselbe rechnen muessen."""
        if stick:
            return self.stick_steuern(will)
        gas = 1.0 if will.y < -0.3 else (-1.0 if will.y > 0.3 else 0.0)
        lenk = 1.0 if will.x > 0.3 else (-1.0 if will.x < -0.3 else 0.0)
        return gas, lenk

    def geist_schritt(self, dt: float, gas: float, lenk: float, handbremse: bool) -> None:
        """Ein Schritt nur der Fahrt, wie in schritt mit Fahrer (seit 0.34.154,
        fuer die Vorhersage beim Gast): Physik, Furt, Drehen, Fahren - ohne
        Staub, Spuren, Klang, Schieben und Sturz. Was davon abweicht (ein
        Gegner, den er rammt, ein Treffer), holt der Abgleich."""
        self.vorher.update(self.pos)
        self._physik(dt, gas, lenk, bool(handbremse))
        if self.welt is not None and self.welt.seicht(self.pos, self.ebene):
            hoechst = self.werte["hoechst"] * K.WASSER["seicht_fahrzeug"]
            if self.geschw.length() > hoechst:
                self.geschw.scale_to_length(hoechst)
        self._mauer_befreien()
        self._passt_merk = ((), False)
        try:
            self._drehen(dt)
            self._fahren(dt)
        finally:
            self._passt_merk = None
        self.tempo.update(self.geschw)

    def _mauer_frei(self, pos, winkel) -> bool:
        """Beruehrt er an `pos` keine Mauer und (wo sie Wand sind) kein Loch?"""
        lf = self.loch_ist_wand
        return all(self.welt.frei(c, self.radius, self.ebene, lf) for c in self.kreise(pos, winkel))

    def _mauer_befreien(self) -> None:
        """Steckt er in einer Mauer, auf die naechste freie Stelle daneben.

        Seit 0.34.157 (gemeldet: "aus engen Orten heraus manoevrieren ist
        unglaublich schwer"): stak ein Wagen auch nur 2 px in einer Mauer -
        von einem Stoss, einer Explosion, einer Landung -, war jede Lage
        verboten, auch die, die herausfuehrte, und er sass fest. Gesucht wird
        in wachsenden Ringen wie bei den Figuren (world.befreien), so nah wie
        moeglich - meist ist es ein Ruck von ein paar Pixeln."""
        if self.welt is None or getattr(self, "luft", False) or getattr(self, "sturz_rest", 0.0) > 0.0:
            return
        if self._mauer_frei(self.pos, self.winkel):
            return
        for r in K.FAHRZEUG_BEFREIEN["ringe"]:
            for i in range(12):
                a = math.tau * i / 12
                p = self.pos + pygame.Vector2(math.cos(a), math.sin(a)) * r
                if self._mauer_frei(p, self.winkel):
                    self.pos.update(p)
                    return

    # Merkzelle fuer _physik (seit 0.34.75): (Eingaben als Bytes, Werte,
    # Ergebnis). Ein stehender Wagen rechnet jeden Schritt dasselbe.
    _physik_merk = None
    _PHYSIK_FORM = struct.Struct("<8d??")

    def _physik(self, dt: float, gas: float, lenk: float, handbremse: bool) -> None:
        """_physik_rechnen, gemerkt. Die Rechnung haengt nur von Tempo,
        Gier, Lenkwinkel, Winkel, den Werten und den Eingaben ab; sind die
        bitgenau (auch das Vorzeichen einer Null) wie beim letzten Schritt,
        kommt genau dasselbe heraus - ohne die ganze Rechnung."""
        g = self.geschw
        schluessel = self._PHYSIK_FORM.pack(g.x, g.y, self.gier, self.lenkwinkel, self.winkel,
                                            dt, gas, lenk, bool(handbremse), self.boostet)
        merk = self._physik_merk
        f = self.werte
        # Ob ein Bot faehrt, gehoert dazu (seit 0.34.157, rueck_motor).
        bot = bool(getattr(self.fahrer, "ist_bot", False))
        if merk is not None and merk[0] == schluessel and merk[1] is f and merk[3] is bot:
            gx, gy, self.gier, self.lenkwinkel, self.rutschen = merk[2]
            g.update(gx, gy)
            return
        self._physik_rechnen(dt, gas, lenk, handbremse)
        g = self.geschw
        self._physik_merk = (schluessel, f, (g.x, g.y, self.gier, self.lenkwinkel,
                                             self.rutschen), bot)

    def _physik_rechnen(self, dt: float, gas: float, lenk: float, handbremse: bool) -> None:
        """Ein Schritt Einspurmodell: Kraefte an Vorder- und Hinterachse,
        daraus Beschleunigung und Drehung. Je Masse gerechnet.

        Mit dem Satz des Panzerwagens (seit 0.34.59) an zwei Stellen
        anders: der Motor zieht mit dem Tempo staerker (`motor_wachsen`),
        und der Radeinschlag folgt einem Wenderadius, der mit dem Tempo
        waechst (`wende_grund`) - zaeh, schnell, schlecht lenkbar."""
        f = self.werte
        vorn = self.vorn
        quer = pygame.Vector2(-vorn.y, vorn.x)        # rechts in Fahrtrichtung
        vx = self.geschw.dot(vorn)
        vy = self.geschw.dot(quer)
        tempo = self.geschw.length()

        # Lenkung: schnell, aber nicht sofort; bei Fahrt weniger Einschlag.
        # Dazu lenkt er einen Teil des Driftwinkels selbst gegen.
        lenk_max = math.radians(f["lenk_max"])
        if f.get("wende_grund"):
            radstand = f["achse_vorn"] + f["achse_hinten"]
            lenk_max = math.atan(radstand / (f["wende_grund"]
                                             + f["wende_je_tempo"] * abs(vx)))
            ziel = lenk * lenk_max
        else:
            ziel = lenk * lenk_max * (1.0 - f["lenk_abfall"]
                                      * min(1.0, abs(vx) / f["hoechst"]))
        if tempo > 40.0 and vx > 0.0:
            # GRUND fuer mehr ohne Lenktaste: mit Gas haelt ein Drift sich
            # sonst selbst - Heckantrieb und Gegenlenken im Gleichgewicht,
            # gemessen 31 Grad quer, endlos. Mit Lenkrad realistisch, mit
            # Tasten heisst Loslassen aber "geradeaus".
            gegen = f["gegenlenken"] if lenk else f["gegenlenken_los"]
            ziel += gegen * math.atan2(vy, vx)
            ziel = max(-lenk_max, min(lenk_max, ziel))
        schritt = math.radians(f["lenk_tempo"]) * dt
        self.lenkwinkel += max(-schritt, min(schritt, ziel - self.lenkwinkel))
        dl = self.lenkwinkel

        # Laengs: Motor, Bremse, Rollen, Luft. Angetrieben wird hinten.
        fx = 0.0
        if gas > 0.0:
            if vx < -5.0:
                fx += f["bremse"]
            elif f.get("motor_wachsen"):
                v = max(0.0, vx)
                fx += (f["motor"] + f["motor_wachsen"] * v) * gas \
                    * max(0.0, 1.0 - (v / f["hoechst"]) ** 3)
            else:
                fx += f["motor"] * gas * max(0.0, 1.0 - max(0.0, vx) / f["hoechst"])
        elif gas < 0.0:
            if vx > 5.0:
                fx -= f["bremse"]
            else:
                # Eigene Kraft rueckwaerts (seit 0.34.157, rueck_motor): die
                # Lastwagen ziehen vorwaerts mit dem Tempo an (motor_wachsen),
                # rueckwaerts blieb nur ihr kleiner Grundmotor - 6 px in der
                # ersten Sekunde (gemeldet: "rueckwaerts fahren ist
                # unglaublich schwer und langsam"). Nur am Steuer eines
                # Menschen: das Fahren der Bots (bots._lenken) setzt nach Zeit
                # zurueck und ist auf die alte Kraft abgestimmt - mit der neuen
                # setzte ein Bot-Panzerwagen in der Kolonne auf den Wagen hinter
                # ihm zurueck (test_verhalten, kolonne).
                kraft = f["motor"] * 0.6
                if not getattr(self.fahrer, "ist_bot", False):
                    kraft = f.get("rueck_motor", kraft)
                fx -= kraft * max(0.0, 1.0 - max(0.0, -vx) / f["rueckwaerts"])
        else:
            fx -= math.copysign(min(f["rollen"], abs(vx) / dt), vx)
        fx -= f["luft"] * vx * abs(vx)
        antrieb = fx if gas != 0.0 else 0.0
        durch = max(0.0, abs(antrieb) - f["griff_hinten"] * f["durchdrehen"])
        if durch > 0.0:
            fx -= math.copysign(durch, antrieb) * 0.5     # was durchdreht, schiebt nicht
        if handbremse:
            fx -= math.copysign(min(f["handbremse_bremse"], abs(vx) / dt), vx)
        if self.boostet:
            # Ein Raketenschub nach vorn. Er greift nicht ueber die Reifen,
            # steht darum nicht in `antrieb` und dreht nichts durch.
            ab = K.AUTOBALL
            fx += ab["boost_kraft"] * max(0.0, 1.0 - max(0.0, vx) / ab["boost_hoechst"])

        # Quer: Schraeglauf an beiden Achsen, Seitenkraft bis zur Grenze.
        a, b = f["achse_vorn"], f["achse_hinten"]
        vy_vorn = vy + self.gier * a
        quer_vorn = -math.sin(dl) * vx + math.cos(dl) * vy_vorn
        laengs_vorn = math.cos(dl) * vx + math.sin(dl) * vy_vorn
        a_vorn = math.atan2(quer_vorn, max(abs(laengs_vorn), f["v_min"]))
        a_hinten = math.atan2(vy - self.gier * b, max(abs(vx), f["v_min"]))
        spitze = math.radians(f["schlupf_spitze"])

        def griff(schraeg):
            ueber = max(0.0, abs(schraeg) - spitze)
            return 1.0 - (1.0 - f["gleiten"]) * min(1.0, ueber / 0.35)

        g_vorn = f["griff_vorn"] * griff(a_vorn)
        g_hinten = f["griff_hinten"] * griff(a_hinten)
        if handbremse:
            g_hinten *= f["handbremse_griff"]
        kreis = f["antrieb_kreis"] if lenk else f["antrieb_kreis_los"]
        g_hinten = math.sqrt(max(0.0, g_hinten ** 2 - min(g_hinten, abs(antrieb)) ** 2
                                 * kreis))
        if durch > 0.0:
            g_hinten *= f["gleiten"]
        k_vorn = max(-g_vorn, min(g_vorn, -f["steif"] * a_vorn))
        k_hinten = max(-g_hinten, min(g_hinten, -f["steif"] * a_hinten))

        ax = fx - math.sin(dl) * k_vorn
        ay = math.cos(dl) * k_vorn + k_hinten
        self.geschw += (vorn * ax + quer * ay) * dt
        moment = a * math.cos(dl) * k_vorn - b * k_hinten
        # Die Driftstuetze (siehe oben): dreht ihn zurueck, bevor er sich dreht.
        # Auch ueber 90 Grad hinaus - gerade dann, sonst dreht er sich ganz.
        # Rueckwaerts gefahren wird nicht gestuetzt (gas < 0, vx < 0).
        # Auch nicht beim Zurueckrollen (seit 0.34.140, gemeldet: "nach dem
        # Rueckwaertsfahren dreht sich das Fahrzeug auf einmal um 360 Grad"):
        # wer vom Rueckwaertsgas geht oder schon Vorwaertsgas gibt, rollt noch
        # zurueck - fuer die Stuetze war das ein Drift von 180 Grad, und sie
        # drehte den Wagen mit voller Kraft herum. Rollt er fast gerade nach
        # hinten (innerhalb `rueck_roll_grenze`), schleudert er nicht.
        rueck_rollt = vx < 0.0 and abs(vy) < -vx * math.tan(math.radians(f.get("rueck_roll_grenze", 60.0)))
        if tempo > 40.0 and not (gas < 0.0 and vx < 0.0) and not rueck_rollt:
            beta = math.atan2(vy, vx)
            ueber = abs(beta) - math.radians(f["drift_grenze_hb" if handbremse
                                               else "drift_grenze"])
            if ueber > 0.0:
                moment += math.copysign(1.0, beta) * f["drift_stuetze"] * ueber \
                    * min(1.0, tempo / 120.0)
        self.gier += moment / f["traegheit"] * dt
        if tempo < 8.0 and gas == 0.0:
            # Fast stehend: ausrollen lassen, nicht zittern.
            self.geschw *= 0.9
            self.gier *= 0.8

        schlupf = max(abs(vy - self.gier * b), abs(quer_vorn))
        self.rutschen = max(0.0, min(1.0, (schlupf - 25.0) / 90.0))
        if durch > 0.0 and gas > 0.0:
            # Anfahren mit durchdrehenden Raedern zeichnet auch.
            self.rutschen = max(self.rutschen, min(1.0, durch / 200.0))
        if handbremse and tempo > 30.0:
            self.rutschen = max(self.rutschen, 0.6)

    def _fahren(self, dt: float) -> None:
        """In kleinen Schritten vorwaerts. An einer Mauer gleitet er
        entlang, wenn eine Achse frei ist; sonst prallt er ab."""
        f = self.werte
        weg = self.geschw * dt
        n = max(1, int(weg.length() / 4.0) + 1)
        schritt = weg / n
        stoss = 0.0
        for _ in range(n):
            neu = self.pos + schritt
            if self.passt(neu):
                self.pos.update(neu)
                continue
            nur_x = self.pos + pygame.Vector2(schritt.x, 0)
            nur_y = self.pos + pygame.Vector2(0, schritt.y)
            if schritt.x and self.passt(nur_x):
                stoss = max(stoss, abs(self.geschw.y))
                self.pos.update(nur_x)
                self.geschw.y *= -f["aufprall"]
                schritt.y = 0.0
            elif schritt.y and self.passt(nur_y):
                stoss = max(stoss, abs(self.geschw.x))
                self.pos.update(nur_y)
                self.geschw.x *= -f["aufprall"]
                schritt.x = 0.0
            else:
                stoss = max(stoss, self.geschw.length())
                self.geschw *= -f["aufprall"]
                self.gier *= 0.3
                break
        if stoss >= f["aufprall_hart"] and self.geist_von is None:
            w = self.welt
            staerke = min(1.0, stoss / f["hoechst"])
            # Kein Klang mehr beim Anprall (seit 0.34.96, gewuenscht) - nur
            # Ruckeln und Staub.
            w.ruckeln(2.0 + 4.0 * staerke, "sturz", self.pos, self.ebene,
                      self.fahrer)
            wolke(w, self.pos + self.vorn * 20, 8, 90, 0.45, K.C_MUTED_DK,
                  self.ebene, 1, "staub")

    def _beiseite_schieben(self) -> None:
        """Wer vor dem Wagen steht, wird zur Seite geschoben - Freund,
        Feind und Zombie. Nur wohin Platz ist; wer an der Mauer klemmt,
        bleibt eben stehen, und der Wagen mit ihm (siehe passt)."""
        w = self.welt
        r = self.radius
        kreise = None
        for a in list(w.nahe(self.pos, self.werte["achse"] + r + 40, self.ebene)):
            if (a is self.fahrer or a is self or not a.lebt or a.flug > 0
                    or not getattr(a, "schiebt", True)
                    or not getattr(a, "schiebbar", True)
                    or getattr(a, "am_boden", False)
                    or getattr(a, "im_fahrzeug", False)):
                continue
            # Die Kreise einmal (seit 0.34.75): der Wagen bewegt sich in
            # dieser Schleife nicht, nur die Geschobenen.
            if kreise is None:
                kreise = self.kreise()
            self.figur_hinaus(a, kreise)

    def figur_hinaus(self, a, kreise=None, welt=None) -> bool:
        """Steht `a` im Wagen, auf dem kuerzesten Weg hinaus - ohne Stoss und
        ohne Schaden. True, wenn geschoben wurde. `welt`: fuer die Vorhersage
        des Gasts, dessen Wagen nur Bilder sind (nur_bild) - sonst gilt ein
        Bild nicht als Hindernis.

        Seit 0.34.157 fragt das auch die Welt, sobald eine Figur sich bewegt
        (world.auseinander; gemeldet: "teils laeuft man leicht in Fahrzeug-
        Hitboxen rein"): ein stehender Wagen schob nur alle 0,1 s, dazwischen
        lief man bis zu einer halben Figur weit hinein."""
        if (self.nur_bild and welt is None) or getattr(self, "luft", False):
            return False
        w = welt or self.welt
        r = self.radius
        geschoben = False
        for c in (self.kreise() if kreise is None else kreise):
            d = a.pos - c
            abstand = d.length()
            mindest = r + a.radius
            if abstand >= mindest:
                continue
            if abstand < 0.001:
                d = pygame.Vector2(-self.vorn.y, self.vorn.x)
                abstand = 0.0
            else:
                d /= abstand
            weg = d * (mindest - abstand)
            if w.frei(a.pos + weg, a.radius, a.ebene,
                      not getattr(a, "faellt", False)):
                a.pos += weg
                geschoben = True
        return geschoben

    @beidseitig
    def _staub(self, dt: float) -> None:
        """Staub hinter den Hinterraedern, sobald er schnell genug ist."""
        f = self.werte
        tempo = self.geschw.length()
        if tempo < f["staub_ab"] or self.welt is None:
            self._staub_rest = 0.0
            return
        self._staub_rest -= dt
        if self._staub_rest > 0.0:
            return
        self._staub_rest = f["staub_takt"]
        vorn = self.vorn
        quer = pygame.Vector2(-vorn.y, vorn.x)
        hinten = self.pos - vorn * f.get("staub_hinten", 15)
        richtung = math.degrees(math.atan2(-self.geschw.y, -self.geschw.x))
        menge = 1 + int(2 * min(1.0, tempo / f["hoechst"]))
        for seite in (-1, 1):
            wolke(self.welt, hinten + quer * (f.get("staub_quer", 13) * seite), menge,
                  30 + 40 * tempo / f["hoechst"], 0.8, f["staub_farbe"],
                  self.ebene, f["staub_groesse"], "staub", 70, richtung, 2.5)

    def staub_gast(self, dt: float) -> None:
        """Beim Gast: derselbe Staub, dieselben Spuren - aus dem gemeldeten
        Tempo und Rutschen."""
        self._staub(dt)
        self._spuren()
        self._boost_flamme(dt)
        self.wrack_qualm(dt)
        if self.emp_rest > 0.0:
            self.emp_rest = max(0.0, self.emp_rest - dt)
            self._emp_funkeln(dt)

    def _radstellen(self) -> list:
        """Wo die Raeder den Boden beruehren: hinten links, hinten rechts,
        vorn links, vorn rechts."""
        vorn = self.vorn
        quer = pygame.Vector2(-vorn.y, vorn.x)
        return [self.pos - vorn * 15 - quer * 12, self.pos - vorn * 15 + quer * 12,
                self.pos + vorn * 15 - quer * 11, self.pos + vorn * 15 + quer * 11]

    def _spuren(self) -> None:
        """Reifenspuren im Sand, wo er rutscht. Sie bleiben liegen (Dekal),
        wie Blut und Brandflecken - man sieht hinterher, wo gedriftet wurde."""
        f = self.werte
        if self.welt is None or self.rutschen < f["spur_ab"]:
            self._spur_letzte.clear()
            return
        ebene = self.welt.ebene(self.ebene)
        stellen = self._radstellen()
        # Vorn nur, wenn er richtig quer steht - sonst rollen sie.
        welche = range(4) if self.rutschen > 0.7 else range(2)
        deck = int(40 + 70 * self.rutschen)
        for i in welche:
            p = stellen[i]
            letzte = self._spur_letzte.get(i)
            if letzte is None:
                self._spur_letzte[i] = pygame.Vector2(p)
                continue
            weg = p.distance_to(letzte)
            if weg < f["spur_abstand"]:
                continue
            schritte = min(12, int(weg / f["spur_abstand"]))
            for s in range(1, schritte + 1):
                q = letzte.lerp(p, s / schritte)
                ebene.dekal(_spurpunkt(deck), q.x, q.y)
            self._spur_letzte[i] = pygame.Vector2(p)

    def zuruecksetzen(self) -> None:
        """Zurueck an den Platz vom Rundenbeginn, stehend und leer."""
        pos, ebene, winkel = self.start
        self.pos.update(pos)
        self.vorher.update(pos)
        self.ebene = ebene
        self.winkel = winkel
        self.geschw.update(0, 0)
        self.tempo.update(0, 0)
        self.gas = self.lenk = 0.0
        self.gier = self.lenkwinkel = self.rutschen = 0.0
        self.handbremse = False
        self.boost = self.boostet = False
        self._spur_letzte.clear()
        # Was vom vorigen Leben haengen blieb (seit 0.34.135): aufgegeben,
        # zuletzt gefahren von, Punkte schon gebucht.
        for merk in ("_aufgegeben", "_zuletzt_team", "_punkte_gebucht"):
            self.__dict__.pop(merk, None)
        self.leben = self.max_leben
        self.kaputt = False
        self.kaputt_von = None
        self.wrack_rest = 0.0
        self.emp_rest = self.platt_rest = 0.0
        self.hilfe_auffuellen()

    def ausstiegsorte(self, radius: float) -> list:
        """Wo man aussteigen kann, der Reihe nach: links, rechts, hinten,
        vorn. Links zuerst, weil dort der Fahrer sitzt - wie im Auto."""
        vorn = self.vorn
        quer = pygame.Vector2(vorn.y, -vorn.x)       # links in Fahrtrichtung
        seite = self.radius + radius + 3.0
        laenge = self.werte["achse"] + self.radius + radius + 3.0
        return [self.pos + quer * seite, self.pos - quer * seite,
                self.pos - vorn * laenge, self.pos + vorn * laenge,
                self.pos + quer * seite - vorn * 14, self.pos - quer * seite - vorn * 14,
                self.pos + quer * seite + vorn * 14, self.pos - quer * seite + vorn * 14]


# ══════════════════════════════════════════════════════════════════
# Panzer und Panzerwagen (seit 0.34.59)
# ══════════════════════════════════════════════════════════════════
#
# Entwurf und Abnahme aus dem Paket `rustfront_fahrzeuge`. Gemeinsam ist
# beiden, was den Buggy nicht betrifft:
#
# * **Ein Rechteck statt zweier Kreise.** Der Fussabdruck steht in den
#   Werten (`vorn`, `hinten`, `halb`, lokal, +x = vorn). Damit stoesst er
#   an Mauern, Loecher und andere Wagen, und damit wird er getroffen.
# * **Rammen.** Wer im Weg steht, wird an der Seite mit der geringsten
#   Eindringtiefe hinausgeschoben - nach jedem Schritt liegt niemand mehr
#   im Fussabdruck. Schaden gibt es nur ueber die Front und erst ab einer
#   Schwelle; wer dabei stirbt, fliegt noch ein Stueck (Welt.leichenflug).
# * **Ein Aufbau, der sich dreht.** Turm bzw. MG-Ring folgen dem
#   Mauszeiger des Fahrers mit ihrem eigenen Tempo, unabhaengig von der
#   Wanne (Weltwinkel `aufbau`). Gemeldet als Entscheidung: einer steuert
#   ein Fahrzeug - er faehrt und schiesst.
# * **Panzerung.** Seit 0.34.65 je Schadensart und Seite (K.PANZERUNG,
#   Buggy.panzerung): Kugeln zerkratzen nur, Hohlladungen gehen durch.
# * **Drei Zeichenebenen.** Erst Schatten und Wanne (Ketten und Raeder sind
#   niedrig), dann die Figuren, dann Turm und Ring (render.py). Sonst lag
#   alles, was noerdlich von ihm steht, unter seinen Ketten.

_SEITEN = {"vorn": pygame.Vector2(1, 0), "hinten": pygame.Vector2(-1, 0),
           "links": pygame.Vector2(0, -1), "rechts": pygame.Vector2(0, 1)}


def _projektion(ecken, achse) -> tuple:
    werte = [e.dot(achse) for e in ecken]
    return min(werte), max(werte)


def _vielecke_ueberlappen(a, b) -> bool:
    """Trennende Achsen fuer zwei konvexe Vierecke (je vier Ecken)."""
    for ecken in (a, b):
        for i in range(4):
            kante = ecken[(i + 1) % 4] - ecken[i]
            achse = pygame.Vector2(-kante.y, kante.x)
            a0, a1 = _projektion(a, achse)
            b0, b1 = _projektion(b, achse)
            if a1 <= b0 or b1 <= a0:
                return False
    return True


class Panzergranate(Geschoss):
    """Die Granate der Kanone: fliegt wie ein Geschoss, mit dicker
    Leuchtspur, und explodiert, wo sie aufschlaegt - an einem Wesen, einer
    Mauer oder am Ende ihrer Reichweite. Der Einschlag ist eine eigene
    Explosionsart (Welt.explosion "panzer"): groesser als Granate und C4,
    mit Feuerball, Rauch und einem unregelmaessigen Krater."""

    bild = "panzergranate"
    spur = (255, 226, 160)
    spur_dick = 2
    radius = 3.0

    def __init__(self, pos, richtung: float, daten: dict, ebene: int,
                 von=None, waffe: str = "kanone", traeger=None) -> None:
        super().__init__(pos, richtung, daten, ebene, von, waffe)
        self.daten = daten
        self.traeger = traeger

    def schritt(self, dt: float) -> None:
        super().schritt(dt)
        if self.lebt is False and self.rest <= 0 and not getattr(self, "_gezuendet", False):
            # Am Ende der Reichweite: sie zuendet in der Luft ueber dem Boden.
            self._zuenden(None)

    def einschlag(self, ziel) -> None:
        self.lebt = False
        self._zuenden(ziel)

    def _durchschlaegt(self, ziel) -> bool:
        """Die Jagdkanone (seit 0.34.154, `durch_leicht_ab`) geht durch Figuren
        und leicht gepanzerte Wagen - ob leicht, sagt der Kugelanteil in
        K.PANZERUNG (Buggy, Krad, Werfer ... ja, Panzerwagen und Panzer nein)."""
        leicht_ab = self.daten.get("durch_leicht_ab")
        if leicht_ab is None:
            return super()._durchschlaegt(ziel)
        if self.durch <= 0:
            return False
        if not getattr(ziel, "ist_fahrzeug", False):
            return True
        return K.PANZERUNG.get(getattr(ziel, "art", ""), {}).get("kugel", 1.0) >= leicht_ab

    def treffen(self, ziel) -> None:
        """Beim Durchschlagen (seit 0.34.155): dazu Ein- und Austritt als
        Effekt, den auch der Gast sieht."""
        super().treffen(ziel)
        if not self.daten.get("durch_leicht_ab") or self.welt is None:
            return
        richtung = int(round(math.degrees(math.atan2(self.tempo.y, self.tempo.x)))) % 360
        if getattr(ziel, "ist_fahrzeug", False):
            weite = 2.0 * float(getattr(ziel, "huelle_radius", 0.0) or getattr(ziel, "radius", 12.0))
        else:
            weite = 2.0 * float(getattr(ziel, "radius", 8.0)) + 2.0
        metall = 1 if getattr(ziel, "treffer_art", "") == "metall" or getattr(ziel, "ist_fahrzeug", False) else 0
        code = metall * 100000 + max(4, min(99, int(weite))) * 1000 + richtung
        self.welt.explosion(pygame.Vector2(self.pos), self.ebene, float(code), "jagd_durch", self.von)

    def _gelaende_durch(self, kachel: int) -> None:
        """Durch einen Baum oder Kaktus (seit 0.34.169): Holz als Effekt,
        den auch der Gast sieht. Weite: der Stamm (K.STEHEN-Huelle)."""
        if self.welt is None:
            return
        form, rx, ry, rb, rh = self.welt.huelle(kachel)
        richtung = int(round(math.degrees(math.atan2(self.tempo.y, self.tempo.x)))) % 360
        code = 200000 + max(4, min(99, int(rb))) * 1000 + richtung
        self.welt.explosion(pygame.Vector2(self.pos), self.ebene, float(code), "jagd_durch", self.von)

    def _abprallen(self, teil) -> None:
        """Nur wer flach auf die Mauer trifft, prallt ab (seit 0.34.154,
        `abprall_winkel`); steil schlaegt die Granate ein."""
        w = self.welt
        x_stoesst = w.schuss_halt(self.pos + pygame.Vector2(teil.x, 0), self.ebene, self.radius)
        y_stoesst = w.schuss_halt(self.pos + pygame.Vector2(0, teil.y), self.ebene, self.radius)
        v = pygame.Vector2(self.tempo)
        if v.length_squared() < 1e-6 or (x_stoesst and y_stoesst) or not (x_stoesst or y_stoesst):
            self.einschlag(None)
            return
        v = v.normalize()
        # Winkel zur Mauerflaeche: 0 Grad streift, 90 Grad trifft senkrecht.
        auf = math.degrees(math.asin(min(1.0, abs(v.x if x_stoesst else v.y))))
        if auf > float(self.daten.get("abprall_winkel", 90.0)):
            self.einschlag(None)
            return
        super()._abprallen(teil)
        # Welche Achse gespiegelt wurde (seit 0.34.155): daraus weiss der Effekt,
        # wo die Wand liegt - Rueckspritzer und Mauersplitter fliegen von ihr weg.
        achse = 0 if x_stoesst else 1
        w.explosion(pygame.Vector2(self.pos), self.ebene, (achse + 1) * 1000.0 + self.winkel % 360.0,
                    "jagd_abprall", self.von)

    def _zuenden(self, ziel) -> None:
        if getattr(self, "_gezuendet", False):
            return
        self._gezuendet = True
        self.lebt = False
        d = self.daten
        w = self.welt
        if w is None:
            return
        if ziel is not None and ziel.lebt:
            schub = pygame.Vector2(self.tempo)
            if schub.length_squared() > 0.01:
                schub.scale_to_length(d["schub"])
            lebte = ziel.lebt
            if hasattr(self.von, "zaehlen") and getattr(ziel, "zaehlt_treffer", True):
                self.von.zaehlen("treffer", 1.0, self.waffe)
            herkunft = None
            if self.tempo.length_squared() > 0.01:
                herkunft = self.pos - pygame.Vector2(self.tempo).normalize() * 40.0
            # schaden_wert: nach einem Abprall oder Durchschlag weniger (0.34.154).
            schaden_an(ziel, self.schaden_wert, schub, self.von, "panzerbrechend", herkunft)
            abschuss_buchen(self.von, ziel, self.waffe, lebte)
        if not d.get("explosion", True):
            # Die Jagdkanone (seit 0.34.154): keine Druckwelle, kein Feuerball -
            # nur der harte Einschlag (Funken, Staub, Schlag).
            richtung = math.degrees(math.atan2(self.tempo.y, self.tempo.x)) if self.tempo.length_squared() > 0.01 else 0.0
            w.explosion(pygame.Vector2(self.pos), self.ebene, richtung, "jagd_einschlag", self.von)
            return
        r = d["radius"]
        for a in list(w.nahe(self.pos, r + 60, self.ebene)):
            if not a.lebt or a is ziel or a is self or not getattr(a, "trefferbar", True):
                continue
            ab = a.pos - self.pos
            weit = ab.length()
            if weit > r + a.radius:
                continue
            anteil = (1.0 - 0.6 * min(1.0, weit / max(1.0, r)))
            anteil *= w.deckung_anteil(self.pos, a.pos, self.ebene)
            schub = ab.normalize() * d["schub"] * anteil if weit > 0.01 else None
            lebte = a.lebt
            schaden_an(a, d["flaeche"] * anteil, schub, self.von, "spreng", self.pos)
            abschuss_buchen(self.von, a, self.waffe, lebte)
        # Die Maschinenkanone der Mechs (seit 0.34.169) zuendet klein.
        art = d.get("explosion_art", "panzer")
        w.explosion(self.pos, self.ebene, d.get("explosion_groesse", r) if art != "panzer" else r,
                    art, self.von)
        from . import zerstoerung
        flug = (math.degrees(math.atan2(self.tempo.y, self.tempo.x))
                if self.tempo.length_squared() > 1.0 else None)
        zerstoerung.explosion(w, self.pos, self.ebene,
                              "panzer" if art == "panzer" else "maschinenkanone", self.von, flug)


class Flakgranate(Geschoss):
    """Die Granate des Flak-Vierlings (seit 0.34.118): fliegt wie jede Flak des
    zweiten Weltkriegs mit Zeitzuender - sie trifft keinen Koerper auf dem Weg
    (sie fliegt darueber) und platzt nach der Strecke bis zum Zielpunkt
    (`rest`, vom Geschuetz gesetzt) oder, ist ein Luftziel anvisiert, sobald
    sie ihm auf K.FLAK naeher kommt. Nur eine Mauer haelt sie vorher auf.

    Gegen Luftziele (Tragschrauber, Drohnen, Abwuerfe, Fallschirmjaeger) trifft
    die Wolke immer, mit `luft_schaden`; am Boden ist es nur ein kleiner
    Splitterkreis. Gezeichnet wird die Wolke dort, wo das Luftziel im Bild
    steht (Welt.explosion "flak").

    Seit 0.34.123 sieht man sie als Leuchtspur aus dem Effektsystem
    (effekte.flak_schuss, beim Gast ueber dieselbe Meldung): sie steigt im
    Bild zur Hoehe ihres Ziels. Die Granate selbst ist unsichtbar."""

    bild = "flak_leer"
    spur = None
    spur_dick = 1
    radius = 2.0

    def __init__(self, pos, richtung: float, daten: dict, ebene: int,
                 von=None, waffe: str = "flak_kanone", traeger=None) -> None:
        super().__init__(pos, richtung, daten, ebene, von, waffe)
        self.daten = daten
        self.traeger = traeger
        self._gezuendet = False

    def schritt(self, dt: float) -> None:
        self.vorher.update(self.pos)
        weg = self.tempo * dt
        schritte = max(1, int(weg.length() / 6.0))
        teil = weg / schritte
        for _ in range(schritte):
            self.pos += teil
            self.rest -= teil.length()
            if self.welt.schuss_halt(self.pos, self.ebene, self.radius, True):
                self.pos -= teil
                self._zuenden()
                return
            lz = self.luft_ziel
            if lz is not None and lz.lebt and self.pos.distance_to(lz.jetzt) <= K.FLAK["naeher"]:
                self._zuenden()
                return
            if self.rest <= 0.0:
                self._zuenden()
                return

    def _zuenden(self) -> None:
        if self._gezuendet:
            return
        self._gezuendet = True
        self.lebt = False
        w = self.welt
        if w is None:
            return
        F = K.FLAK
        lz = self.luft_ziel
        if lz is not None and lz.lebt:
            weit = self.pos.distance_to(lz.jetzt)
            reich = F["luft_radius"] + lz.radius
            if weit <= reich:
                anteil = 1.0 - F["luft_abfall"] * min(1.0, weit / reich)
                # Eigene Art "flak" (seit 0.34.192, K.PANZERUNG): die Wolke
                # zerreisst auch gepanzerte Helis - als "kugel" brauchte der
                # Kampfheli 21 Volltreffer.
                lz.treffen(F["luft_schaden"] * anteil, self.von, "flak")
            # Am Boden unter dem Ziel, Radius = Hoehe: die Wolke steht dort, wo
            # man den Flieger sieht (effekte.flak).
            w.explosion(pygame.Vector2(self.pos), self.ebene, float(lz.versatz), "flak", self.von)
            return
        # Am Boden: ein kleiner Splitterkreis um den Zuendpunkt.
        r = F["boden_radius"]
        d = self.daten
        for a in list(w.nahe(self.pos, r + 60, self.ebene)):
            if not a.lebt or a is self or not getattr(a, "trefferbar", True):
                continue
            ab = a.pos - self.pos
            weit = ab.length()
            if weit > r + a.radius:
                continue
            anteil = (1.0 - 0.6 * min(1.0, weit / max(1.0, r))) * w.deckung_anteil(self.pos, a.pos, self.ebene)
            schub = ab.normalize() * 160.0 * anteil if weit > 0.01 else None
            lebte = a.lebt
            schaden_an(a, d["schaden"] * anteil, schub, self.von, "spreng", self.pos,
                       F["boden_fahrzeug"] * anteil)
            abschuss_buchen(self.von, a, self.waffe, lebte)
        w.explosion(self.pos, self.ebene, 0.0, "flak", self.von)


class Schwer(Buggy):
    """Was Panzer und Panzerwagen gemeinsam haben (siehe oben)."""

    rechteckig = True
    werte = None
    # Gezeichnet wird er selbst, in zwei Teilen (render.wesen_zeichnen und
    # render.aufbauten_zeichnen), und vor allen Figuren.
    zeichnet_selbst = True
    schicht = 0
    hoehe_3d = 0.0
    explosion_art = "panzer"
    # Welches Bild der Aufbau hat ("panzer_turm" oder "panzerwagen_ring").
    aufbau_name = ""

    def __init__(self, pos, ebene: int = 0, winkel: float = 0.0,
                 nur_bild: bool = False) -> None:
        super().__init__(pos, ebene, winkel, nur_bild)
        f = self.werte
        self.radius = f["halb"]
        # So weit reicht er von der Mitte aus hoechstens (Welt.nahe).
        self.huelle_radius = math.hypot(max(f["vorn"], -f["hinten"]), f["halb"])
        self.aufbau = float(winkel)      # Weltwinkel von Turm bzw. Ring
        self.feuer = False               # linke Maustaste des Fahrers
        self.zweit = False               # rechte
        self.ruecklauf = 0.0             # Rohr bzw. Lauf, Pixel
        self.ruck = 0.0                  # die Wanne nach dem Kanonenschuss
        self.takt: dict = {}             # Waffe -> Sekunden bis zum naechsten Schuss
        self.ph_links = 0.0              # Ketten- bzw. Reifenphase, 0 bis 1
        self.ph_rechts = 0.0
        self._sperre: dict = {}          # id(Wesen) -> Sekunden ohne Rammschaden
        self._spur_weg = 0.0
        self._motor_rest = 0.0

    # ---- Werte -------------------------------------------------------
    @property
    def fahrer_anteil(self) -> float:
        """So viel von jedem Treffer kommt beim Fahrer an (Kaempfer.schaden)."""
        return float(self.werte["fahrer_anteil"])

    @property
    def bild(self) -> str:
        return "%s_wrack" % self.art if self.kaputt else self.art

    def aufbau_bild_name(self) -> str:
        """Turm bzw. Ring: leer, mit Insasse - in seinem Skin oder in den
        Farben seiner Mannschaft (Buggy._insassen_bild)."""
        return self._insassen_bild(self.aufbau_name)

    def aufbau_mitte(self, pos=None, winkel=None) -> pygame.Vector2:
        raise NotImplementedError

    # ---- Geometrie ---------------------------------------------------
    def lokal(self, punkt, pos=None, winkel=None) -> pygame.Vector2:
        pos = self.pos if pos is None else pos
        winkel = self.winkel if winkel is None else winkel
        return (pygame.Vector2(punkt) - pos).rotate(-winkel)

    def ecken(self, pos=None, winkel=None, rand: float = 0.0) -> list:
        """Die vier Ecken des Fussabdrucks in der Welt, im Uhrzeigersinn."""
        f = self.werte
        pos = self.pos if pos is None else pos
        winkel = self.winkel if winkel is None else winkel
        v, h, b = f["vorn"] + rand, f["hinten"] - rand, f["halb"] + rand
        return [pos + pygame.Vector2(x, y).rotate(winkel)
                for x, y in ((v, -b), (v, b), (h, b), (h, -b))]

    def beruehrt(self, pos, radius: float, eigene=None, winkel=None) -> bool:
        """Liegt ein Kreis an `pos` am Rechteck an (oder darin)?"""
        f = self.werte
        lok = self.lokal(pos, eigene, winkel)
        nx = max(f["hinten"], min(lok.x, f["vorn"]))
        ny = max(-f["halb"], min(lok.y, f["halb"]))
        return (lok.x - nx) ** 2 + (lok.y - ny) ** 2 <= radius * radius

    def rand_punkt(self, pos) -> pygame.Vector2:
        """Der naechste Punkt des Rechtecks (siehe Buggy)."""
        f = self.werte
        lok = self.lokal(pos)
        nx = max(f["hinten"], min(lok.x, f["vorn"]))
        ny = max(-f["halb"], min(lok.y, f["halb"]))
        return self.pos + pygame.Vector2(nx, ny).rotate(self.winkel)

    def kreise(self, pos=None, winkel=None) -> tuple:
        """Fuer alles, was nur Kreise kennt: drei Kreise entlang der Mitte."""
        pos = self.pos if pos is None else pos
        winkel = self.winkel if winkel is None else winkel
        f = self.werte
        mitte = (f["vorn"] + f["hinten"]) / 2.0
        schritt = (f["vorn"] - f["hinten"]) / 2.0 - f["halb"]
        return tuple(pos + pygame.Vector2(mitte + s * schritt, 0).rotate(winkel)
                     for s in (-1, 0, 1))

    def _kacheln_frei(self, pos, winkel) -> bool:
        """Mauern, Kisten, Faesser und Loecher (als Wand) gegen das Rechteck.

        Gemerkt (seit 0.34.75): ein stehender Panzer fragt jeden Schritt
        dasselbe. Die Antwort haengt nur an Ort und Winkel (bitgenau) und
        an den Kachelnummern im Rechteck darum - die werden jedesmal
        verglichen, eine zerstoerte oder gebaute Kachel faellt also auf."""
        w = self.welt
        e = w.ebene(self.ebene)
        schluessel = struct.pack("<3d?", pos.x, pos.y, winkel, self.loch_ist_wand)
        merk = self.__dict__.get("_kacheln_merk")
        if merk is not None and merk[0] == schluessel and merk[1] is e:
            x0, x1, y0, y1 = merk[2]
            b = e.breite
            kacheln = e.kacheln
            if [kacheln[ty * b + x0: ty * b + x1 + 1] for ty in range(y0, y1 + 1)] == merk[3]:
                return merk[4]
        antwort = self._kacheln_frei_rechnen(e, pos, winkel)
        bereich = self.__dict__.pop("_kacheln_bereich", None)
        if bereich is not None:
            x0, x1, y0, y1 = bereich
            if 0 <= x0 and x1 < e.breite and 0 <= y0 and y1 < e.hoehe:
                b = e.breite
                kacheln = e.kacheln
                self._kacheln_merk = (schluessel, e, bereich,
                                      [kacheln[ty * b + x0: ty * b + x1 + 1]
                                       for ty in range(y0, y1 + 1)], antwort)
        return antwort

    def _kacheln_frei_rechnen(self, e, pos, winkel) -> bool:
        w = self.welt
        ecken = self.ecken(pos, winkel)
        x0 = int(min(c.x for c in ecken) // K.TILE)
        x1 = int(max(c.x for c in ecken) // K.TILE)
        y0 = int(min(c.y for c in ecken) // K.TILE)
        y1 = int(max(c.y for c in ecken) // K.TILE)
        self._kacheln_bereich = (x0, x1, y0, y1)
        for ty in range(y0, y1 + 1):
            for tx in range(x0, x1 + 1):
                kachel = e.kachel(tx, ty)
                if K.KACHELN[kachel]["fest"]:
                    form, rx, ry, rb, rh = w.huelle(kachel)
                elif self.loch_ist_wand and e.loch(tx, ty):
                    form, rx, ry, rb, rh = "block", 0, 0, K.TILE, K.TILE
                else:
                    continue
                ax, ay = tx * K.TILE + rx, ty * K.TILE + ry
                if form == "rund":
                    mitte = pygame.Vector2(ax + rb / 2.0, ay + rh / 2.0)
                    if self.beruehrt(mitte, rb / 2.0, pos, winkel):
                        return False
                    continue
                block = [pygame.Vector2(ax, ay), pygame.Vector2(ax + rb, ay),
                         pygame.Vector2(ax + rb, ay + rh), pygame.Vector2(ax, ay + rh)]
                if _vielecke_ueberlappen(ecken, block):
                    return False
        return True

    def _passt_rechnen(self, w, pos, winkel) -> bool:
        """Kann er hier stehen? Mauern, Loecher, andere Wagen und alles
        Unverschiebbare (Zielpuppe, Koloss) halten ihn auf. Menschen und
        gewoehnliche Gegner nicht - die rammt er (`_beiseite_schieben`).
        Gefragt wird ueber Buggy.passt (seit 0.34.75, mit Merkzelle)."""
        winkel = self.winkel if winkel is None else winkel
        if not self._kacheln_frei(pos, winkel):
            return False
        meine = None
        for a in self._nahe_fuer_passt(w, pos, self.huelle_radius + 60):
            if a is self or not a.lebt or a is self.fahrer:
                continue
            if getattr(a, "rechteckig", False):
                if meine is None:
                    meine = self.ecken(pos, winkel)
                if _vielecke_ueberlappen(meine, a.ecken()) and self._haelt_auf(
                        a, pos, winkel, lambda p_, w_, a=a: _vielecke_ueberlappen(
                            self.ecken(p_, w_), a.ecken())):
                    return False
                continue
            if isinstance(a, Buggy):
                if self._haelt_auf(a, pos, winkel, lambda p_, w_, a=a: any(
                        self.beruehrt(c, a.radius, p_, w_) for c in a.kreise())):
                    return False
                continue
            if (a.flug > 0 or getattr(a, "schiebbar", True)
                    or getattr(a, "am_boden", False)):
                continue
            if self._haelt_auf(a, pos, winkel, lambda p_, w_, a=a: self.beruehrt(a.pos, a.radius, p_, w_)):
                return False
        return True

    def ausstiegsorte(self, radius: float) -> list:
        """Links zuerst, dann rechts, hinten, vorn - knapp neben der Wanne."""
        f = self.werte
        vorn = self.vorn
        links = pygame.Vector2(vorn.y, -vorn.x)
        seite = f["halb"] + radius + 3.0
        mitte = (f["vorn"] + f["hinten"]) / 2.0
        raus = []
        for x in (mitte, f["hinten"] * 0.5, f["vorn"] * 0.5):
            raus += [self.pos + vorn * x + links * seite, self.pos + vorn * x - links * seite]
        raus += [self.pos + vorn * (f["hinten"] - radius - 3.0),
                 self.pos + vorn * (f["vorn"] + radius + 3.0)]
        return raus

    # ---- Ablauf -------------------------------------------------------
    def schritt(self, dt: float) -> None:
        if self._sperre:
            for k in list(self._sperre):
                self._sperre[k] -= dt
                if self._sperre[k] <= 0.0:
                    del self._sperre[k]
        super().schritt(dt)
        if self.nur_bild or self.welt is None:
            return
        self._abklingen(dt)
        self._mg_kuehlen(dt)
        self._ketten(dt)
        if self.kaputt:
            return
        for k in list(self.takt):
            self.takt[k] = max(0.0, self.takt[k] - dt)
        if self.emp_rest > 0.0:
            # Stromlos: der Turm steht, die Waffen schweigen (seit 0.34.65).
            return
        self._aufbau_fuehren(dt)
        if self.fahrer is not None:
            self._schiessen()

    def _abklingen(self, dt: float) -> None:
        f = self.werte
        self.ruecklauf = max(0.0, self.ruecklauf
                             - f.get("ruecklauf_tempo", f.get("ring_ruecklauf_tempo", 14.0)) * dt)
        self.ruck = max(0.0, self.ruck - f.get("ruck_tempo", 10.0) * dt)

    def _ketten(self, dt: float) -> None:
        """Ketten bzw. Reifen laufen mit dem Weg (Gastgeber und Gast)."""

    def _aufbau_fuehren(self, dt: float) -> None:
        """Turm bzw. Ring drehen zum Zeiger des Fahrers, mit ihrem Tempo."""
        k = self.fahrer
        ziel = getattr(k, "ziel", None) if k is not None else None
        if ziel is None:
            return
        d = pygame.Vector2(ziel) - self.aufbau_mitte()
        if d.length_squared() < 16.0:
            return
        soll = math.degrees(math.atan2(d.y, d.x))
        diff = (soll - self.aufbau + 180.0) % 360.0 - 180.0
        schritt = self.aufbau_dreh * dt
        self.aufbau = (self.aufbau + max(-schritt, min(schritt, diff)) + 180.0) % 360.0 - 180.0

    def _schiessen(self) -> None:
        """Was die Maustasten des Fahrers ausloesen."""

    # Welches MG heiss wird (seit 0.34.154, K.FAHRZEUG_WAFFEN hitze) - je Art.
    mg_waffe = None
    mg_hitze = 0.0          # 0 kalt, 1 heiss
    mg_heiss = 0.0          # so viele Sekunden schweigt es noch

    def _mg_kuehlen(self, dt: float) -> None:
        """Das MG kuehlt ab: in der Sperre zaehlt sie herunter, danach ist es
        kalt; sonst nach einer kurzen Pause stetig."""
        h = K.FAHRZEUG_WAFFEN.get(self.mg_waffe or "", {}).get("hitze")
        if not h:
            return
        if self.mg_heiss > 0.0:
            self.mg_heiss = max(0.0, self.mg_heiss - dt)
            if self.mg_heiss <= 0.0:
                self.mg_hitze = 0.0
            return
        self._mg_seit = self.__dict__.get("_mg_seit", 0.0) + dt
        if self._mg_seit >= h["warten"]:
            self.mg_hitze = max(0.0, self.mg_hitze - h["abbau"] * dt)

    def _mg(self, waffe: str, muendung, richtung: float, huelse_von) -> None:
        """Ein Schuss aus einem MG: Geschoss, Knall, Huelse zur Seite."""
        d = K.FAHRZEUG_WAFFEN[waffe]
        h = d.get("hitze")
        if h:
            # Heiss (seit 0.34.154): es schweigt, bis die Sperre um ist.
            if self.mg_heiss > 0.0:
                return
            self.mg_hitze = min(1.0, self.mg_hitze + 1.0 / max(1, h["schuesse"]))
            self._mg_seit = 0.0
            if self.mg_hitze >= 1.0:
                self.mg_heiss = float(h["sperre"])
                self.welt.klang("ueberhitzt", 0.8, muendung, self.ebene)
                self.welt.explosion(pygame.Vector2(muendung), self.ebene, richtung, "mg_heiss", self.fahrer)
        self.takt[waffe] = d["takt"]
        a = richtung + RND.uniform(-d["streuung"], d["streuung"])
        g = Geschoss(muendung, a, d, self.ebene, self.fahrer, waffe)
        g.traeger = self
        self.welt.dazu(g)
        self.welt.schussknall(muendung, richtung, self.ebene, waffe, self.fahrer)
        if hasattr(self.fahrer, "zaehlen"):
            self.fahrer.zaehlen("schuesse", 1.0, waffe)
        aus = richtung + 90 + RND.uniform(-20, 20)
        # Vom Blech herunter, nie darauf liegen (seit 0.34.169, entities.huelse_werfen).
        huelse_werfen(self.welt, huelse_von,
                      pygame.Vector2(RND.uniform(60, 95), 0).rotate(aus) + self.geschw,
                      0.9, 3.0, self.ebene, self)

    # ---- Rammen -------------------------------------------------------
    def _beiseite_schieben(self) -> None:
        """Wer im Fussabdruck steht, wird an der Seite mit der geringsten
        Eindringtiefe hinausgeschoben. Ueber die Front und schnell genug
        gibt es Schaden und einen Stoss, der nach aussen aus der Bahn wirft;
        seitlich und hinten wird nur geschoben (Paket, RAMMEN)."""
        w = self.welt
        f = self.werte
        r_ = K.RAMMEN
        geschw_lok = self.geschw.rotate(-self.winkel)
        for a in list(w.nahe(self.pos, self.huelle_radius + 20, self.ebene)):
            if (a is self or a is self.fahrer or not a.lebt or a.flug > 0
                    or not getattr(a, "schiebt", True)
                    or not getattr(a, "schiebbar", True)
                    or getattr(a, "im_fahrzeug", False)):
                continue
            lok = self.lokal(a.pos)
            seite = self._hinaus_seite(a)
            if seite is None:
                continue                  # nicht im Wagen, oder klemmt an der Mauer
            n = _SEITEN[seite]
            # Das Tempo des Wagens an dieser Stelle, mit seiner Drehung.
            v_lok = geschw_lok + pygame.Vector2(-self.gier * lok.y, self.gier * lok.x)
            vn = v_lok.dot(n)
            if vn <= 0.0:
                continue
            nw = n.rotate(self.winkel)
            k = self.fahrer
            freund = k is not None and getattr(a, "fraktion", None) == k.fraktion
            if (seite == "vorn" and vn > f["ramm_schwelle"] and k is not None
                    and not freund and not getattr(a, "am_boden", False)
                    and self._sperre.get(id(a), 0.0) <= 0.0):
                self._sperre[id(a)] = r_["sperre"]
                if abs(lok.y) > 0.5:
                    seite_y = 1 if lok.y > 0 else -1
                else:
                    seite_y = RND.choice((-1, 1))
                quer = pygame.Vector2(0, seite_y * (0.45 + 0.6 * abs(lok.y) / f["halb"]))
                stoss = (nw + quer.rotate(self.winkel)) * (vn * f["ramm_stoss"] + f["ramm_extra"])
                lebte = a.lebt
                schaden_an(a, (vn - f["ramm_schwelle"]) * f["ramm_je_px"], stoss, k, "ramm",
                           self.pos)
                abschuss_buchen(k, a, "rammen", lebte)
                if lebte and not a.lebt and getattr(a, "bild", None):
                    dauer = min(r_["flug_lang"], r_["flug_kurz"] + stoss.length() * r_["flug_je_tempo"])
                    dreh = RND.uniform(-r_["flug_dreh"], r_["flug_dreh"]) \
                        * min(1.0, stoss.length() / 200.0)
                    w.leichenflug(a.pos, a.ebene, a.bild, a.winkel, stoss, dauer, dreh,
                                  tod_blut(a), a.radius)
                w.klang("rammen", min(1.0, 0.4 + vn / 250.0), a.pos, a.ebene)
                w.ruckeln(min(r_["wackeln"], 0.5 + vn / 80.0), "sturz", self.pos,
                          self.ebene, k)
            elif not getattr(a, "am_boden", False):
                t = getattr(a, "tempo", None)
                if t is not None and t.dot(nw) < vn:
                    t += nw * (vn - max(0.0, t.dot(nw)))

    def _mauer_frei(self, pos, winkel) -> bool:
        return self._kacheln_frei(pos, winkel)

    def _hinaus_seite(self, a, welt=None):
        """Steht `a` im Fussabdruck: an der Seite mit der geringsten
        Eindringtiefe hinaus, wo Platz ist. Gibt die Seite zurueck, oder None
        (nicht im Wagen, oder kein Platz)."""
        f = self.werte
        lok = self.lokal(a.pos)
        r = a.radius
        tiefe = {"vorn": f["vorn"] + r - lok.x, "hinten": lok.x - (f["hinten"] - r),
                 "links": lok.y + f["halb"] + r, "rechts": f["halb"] + r - lok.y}
        if min(tiefe.values()) <= 0.0:
            return None
        for s in sorted(tiefe, key=tiefe.get):
            neu = self.pos + (lok + _SEITEN[s] * (tiefe[s] + 0.3)).rotate(self.winkel)
            if (welt or self.welt).frei(neu, r, a.ebene, not getattr(a, "faellt", False)):
                a.pos.update(neu)
                return s
        return None

    def figur_hinaus(self, a, kreise=None, welt=None) -> bool:
        """Wie Buggy.figur_hinaus, am Rechteck (seit 0.34.157)."""
        if self.nur_bild and welt is None:
            return False
        return self._hinaus_seite(a, welt) is not None

    # ---- Zeichnen -----------------------------------------------------
    def _wanne_flaeche(self, bilder):
        from .art_fahrzeuge import wanne_bild
        if self.kaputt:
            return bilder.gedreht(self.bild, self.winkel)
        return wanne_bild(bilder, self.art, self.winkel, self.ph_links, self.ph_rechts,
                          self._unscharf())

    def _unscharf(self) -> bool:
        return False

    def _mitte_bild(self, p) -> tuple:
        """Die Bildmitte auf ganzen Pixeln, samt Ruck nach dem Schuss.

        GRUND: Wanne und Aufbau werden getrennt gezeichnet. Rundet jeder
        fuer sich, zittert der Turm gegen die Wanne (Stolperfalle 2 im
        Paket). Der Aufbau setzt sich deshalb auf diese gerundete Mitte."""
        ruck = pygame.Vector2(self.ruck, 0).rotate(self.winkel)
        return (round(p.x - ruck.x), round(p.y - ruck.y))

    def zeichnen_unten(self, renderer, ziel, p, dunkel=None) -> None:
        """Schatten und Wanne - vor allen Figuren."""
        bilder = renderer.bilder
        hx, hy = self._mitte_bild(p)
        sch = bilder.gedreht("%s_schatten" % self.art, self.winkel)
        ziel.blit(sch, sch.get_rect(center=(hx + 3, hy + 4)))
        s = self._wanne_flaeche(bilder)
        if dunkel is not None:
            s = renderer.dunkel(s, dunkel)
        elif self.blitz > 0:
            s = s.copy()
            s.fill((140, 140, 140), special_flags=pygame.BLEND_RGB_ADD)
        ziel.blit(s, s.get_rect(center=(hx, hy)))

    def zeichnen_oben(self, renderer, ziel, p, dunkel=None) -> None:
        """Turm bzw. Ring - nach allen Figuren: Rohr und MG liegen ueber
        dem, der davor steht."""
        if self.kaputt:
            return
        from .art_fahrzeuge import aufbau_bild
        hx, hy = self._mitte_bild(p)
        # Der Versatz dreht mit dem Winkel, auf den auch das Bild gerastert
        # wird (3 Grad), und liegt auf ganzen Pixeln.
        raster = int(round(self.winkel / 3.0)) * 3
        versatz = self.aufbau_mitte(pygame.Vector2(0, 0), raster)
        s = aufbau_bild(renderer.bilder, self.aufbau_bild_name(), self.aufbau, self.ruecklauf)
        if dunkel is not None:
            s = renderer.dunkel(s, dunkel)
        elif self.blitz > 0:
            s = s.copy()
            s.fill((140, 140, 140), special_flags=pygame.BLEND_RGB_ADD)
        ziel.blit(s, s.get_rect(center=(hx + round(versatz.x), hy + round(versatz.y))))

    # ---- Beim Gast ------------------------------------------------------
    def staub_gast(self, dt: float) -> None:
        """Ketten, Spuren, Staub und Wrackqualm aus dem gemeldeten Tempo."""
        self._ketten(dt)
        self._abklingen(dt)
        super().staub_gast(dt)

    def zuruecksetzen(self) -> None:
        super().zuruecksetzen()
        self.aufbau = self.winkel
        self.ruecklauf = self.ruck = 0.0
        self.takt = {}
        self._sperre = {}


class Panzer(Schwer):
    """Kettenfahrzeug: dreht auf der Stelle, driftet nicht, langsam. Turm
    mit Kanone (linke Maustaste), fest eingebautes Bug-MG in Fahrtrichtung
    (rechte Maustaste)."""

    art = "panzer"
    werte = K.PANZER
    aufbau_name = "panzer_turm"
    mg_waffe = "bug_mg"

    @property
    def aufbau_dreh(self) -> float:
        return self.werte["turm_dreh"]

    def aufbau_mitte(self, pos=None, winkel=None) -> pygame.Vector2:
        pos = self.pos if pos is None else pos
        winkel = self.winkel if winkel is None else winkel
        return pos + pygame.Vector2(self.werte["turm_vor"], 0).rotate(winkel)


    def _physik(self, dt: float, gas: float, lenk: float, handbremse: bool) -> None:
        """Kein Einspurmodell: Vorwaerts- und Drehtempo naehern sich dem,
        was die Tasten wollen. Seitlich rutscht nichts."""
        f = self.werte
        vorn = self.vorn
        vx = self.geschw.dot(vorn)
        if gas > 0.0:
            soll = f["hoechst"] * gas
        elif gas < 0.0:
            soll = f["rueckwaerts"] * gas
        else:
            soll = 0.0
        if soll == 0.0:
            rate = f["rollen"]
        elif soll * vx < 0.0:
            rate = f["bremse"]
        else:
            rate = f["beschleunigung"] if abs(soll) > abs(vx) else f["rollen"]
        vx = naehern(vx, soll, rate * dt)
        self.geschw = vorn * vx
        dreh = f["drehen"] * (1.0 - (1.0 - f["drehen_fahrt"])
                              * min(1.0, abs(vx) / f["hoechst"]))
        self.gier = naehern(self.gier, math.radians(lenk * dreh),
                            math.radians(f["dreh_beschl"]) * dt)
        self.lenkwinkel = 0.0
        self.rutschen = 0.0

    def _drehen(self, dt: float) -> None:
        neu = (self.winkel + math.degrees(self.gier * dt) + 180.0) % 360.0 - 180.0
        if self.passt(self.pos, neu):
            self.winkel = neu
        else:
            self.gier = 0.0

    def _ketten(self, dt: float) -> None:
        """Phase += Weg der Kettenseite / Teilung. In der Kurve laeuft die
        aeussere Kette schneller, auf der Stelle laufen beide gegeneinander."""
        f = self.werte
        vx = self.geschw.dot(self.vorn)
        quer = self.gier * f["ketten_abstand"]
        self.ph_links = (self.ph_links + (vx + quer) * dt / f["kette_teilung"]) % 1.0
        self.ph_rechts = (self.ph_rechts + (vx - quer) * dt / f["kette_teilung"]) % 1.0

    @beidseitig
    def _staub(self, dt: float) -> None:
        """Kein Fahrstaub wie beim Buggy - er ist zu langsam dafuer."""

    def _spuren(self) -> None:
        """Kettenspuren: zwei Baender im Sand, solange er sich bewegt - auch
        beim Drehen auf der Stelle."""
        f = self.werte
        if self.welt is None:
            return
        vx = self.geschw.dot(self.vorn)
        self._spur_weg += (abs(vx) + abs(self.gier) * f["ketten_abstand"]) * self.welt.schritt_dt
        if self._spur_weg < f["spur_abstand"]:
            return
        self._spur_weg = 0.0
        ebene = self.welt.ebene(self.ebene)
        vorn = self.vorn
        quer = pygame.Vector2(-vorn.y, vorn.x)
        punkt = _spurpunkt(f["spur_deckkraft"])
        for sy in (-1, 1):
            for x in (f["hinten"] * 0.75, f["vorn"] * 0.75):
                q = self.pos + vorn * x + quer * (sy * f["ketten_abstand"])
                ebene.dekal(punkt, q.x - 1, q.y - 1)

    def _schiessen(self) -> None:
        if self.feuer and self.takt.get("kanone", 0.0) <= 0.0:
            self._kanone()
        if self.zweit and self.takt.get("bug_mg", 0.0) <= 0.0:
            f = self.werte
            m = self.pos + pygame.Vector2(f["bug_mg"]).rotate(self.winkel)
            self._mg("bug_mg", m, self.winkel,
                     m - pygame.Vector2(8, 0).rotate(self.winkel))

    def _kanone(self) -> None:
        """Ein Schuss aus der Kanone: Granate, Rohrruecklauf, die Wanne
        ruckt zurueck, die Kamera wackelt. Der Staub am Boden vor der
        Muendung kommt mit dem Knall (Welt.schussknall) - auch beim Gast."""
        f = self.werte
        d = K.FAHRZEUG_WAFFEN[f.get("kanone", "kanone")]
        self.takt["kanone"] = d["takt"]
        mitte = self.aufbau_mitte()
        m = mitte + pygame.Vector2(f["muendung"] - self.ruecklauf, 0).rotate(self.aufbau)
        self.welt.dazu(Panzergranate(m, self.aufbau, d, self.ebene, self.fahrer,
                                     "kanone", self))
        self.ruecklauf = f["ruecklauf"]
        self.ruck = f["ruck"]
        self.welt.schussknall(m, self.aufbau, self.ebene, "kanone", self.fahrer)
        if hasattr(self.fahrer, "zaehlen"):
            self.fahrer.zaehlen("schuesse", 1.0, "kanone")


class Panzerwagen(Schwer):
    """Drei Achsen, Keilramme und ein MG-Ring auf dem Dach. Faehrt mit dem
    Einspurmodell des Buggys und seinen eigenen Werten: zieht zaeh an, wird
    sehr schnell, lenkt sehr schlecht."""

    art = "panzerwagen"
    mg_waffe = "ring_mg"
    werte = K.PANZERWAGEN
    aufbau_name = "panzerwagen_ring"

    @property
    def mitfahrer(self) -> list:
        """Wer hinten aufgesessen ist (seit 0.34.95, Truppentransporter).
        Beim Gast steht hier nichts; er kennt nur die Zahl (`besetzt_mit`)."""
        liste = self.__dict__.get("_mitfahrer")
        if liste is None:
            liste = self._mitfahrer = []
        return liste

    @property
    def aufbau_dreh(self) -> float:
        return self.werte["ring_dreh"]

    def aufbau_mitte(self, pos=None, winkel=None) -> pygame.Vector2:
        pos = self.pos if pos is None else pos
        winkel = self.winkel if winkel is None else winkel
        return pos + pygame.Vector2(self.werte["ring"]).rotate(winkel)

    def _abklingen(self, dt: float) -> None:
        self.ruecklauf = max(0.0, self.ruecklauf - self.werte["ring_ruecklauf_tempo"] * dt)

    def _ketten(self, dt: float) -> None:
        vx = self.geschw.dot(self.vorn)
        self.ph_links = (self.ph_links + vx * dt / self.werte["reifen_teilung"]) % 1.0
        self.ph_rechts = self.ph_links

    def _unscharf(self) -> bool:
        return abs(self.fahrt) > self.werte["unscharf_ab"]

    def _radstellen(self) -> list:
        f = self.werte
        vorn = self.vorn
        quer = pygame.Vector2(-vorn.y, vorn.x)
        hinten, vorne = -26.6, 25.2
        a = f["reifen_abstand"]
        return [self.pos + vorn * hinten - quer * a, self.pos + vorn * hinten + quer * a,
                self.pos + vorn * vorne - quer * a, self.pos + vorn * vorne + quer * a]

    def _schiessen(self) -> None:
        if self.feuer and self.takt.get("ring_mg", 0.0) <= 0.0:
            f = self.werte
            mitte = self.aufbau_mitte()
            m = mitte + pygame.Vector2(f["ring_muendung"] - self.ruecklauf, 0).rotate(self.aufbau)
            self._mg("ring_mg", m, self.aufbau,
                     mitte + pygame.Vector2(8, 3).rotate(self.aufbau))
            self.ruecklauf = f["ring_ruecklauf"]


class Krad(Buggy):
    """Motorrad mit Beiwagen (seit 0.34.107): faehrt wie der Buggy, nur
    leichter und schneller, und ohne jeden Schutz - was trifft, trifft auch
    die beiden, die darauf sitzen. Der Fahrer hat keine Waffe; im Beiwagen
    sitzt einer mit E auf (wie hinten auf dem Panzerwagen) und schiesst mit
    seiner eigenen Waffe. Beide verlieren das Leben, das der Wagen verliert."""

    art = "krad"
    werte = K.KRAD
    schatten_bild = "krad_schatten"
    besetzt_mit = 0                # beim Gast: wie viele im Beiwagen sitzen

    @property
    def mitfahrer(self) -> list:
        """Wer im Beiwagen sitzt. Beim Gast steht hier nichts; er kennt nur
        die Zahl (`besetzt_mit`)."""
        liste = self.__dict__.get("_mitfahrer")
        if liste is None:
            liste = self._mitfahrer = []
        return liste

    @property
    def fahrer_anteil(self) -> float:
        return float(self.werte["fahrer_anteil"])

    @property
    def bild(self) -> str:
        """Das Krad mit Fahrer, der Beiwagen leer: wer darin sitzt, zeichnet das
        Gefecht seit 0.34.121 selbst - mit seiner Waffe, in seiner Richtung
        (`beifahrer_sitz`, `beifahrer_klemmen`)."""
        if self.kaputt:
            return "krad_wrack"
        return self._insassen_bild("krad")

    def beifahrer_sitz(self, pos=None, winkel=None) -> pygame.Vector2:
        """Die Mitte der Sitzmulde im Beiwagen (Welt)."""
        pos = self.pos if pos is None else pos
        winkel = self.winkel if winkel is None else winkel
        return pos + pygame.Vector2(self.werte["beifahrer_sitz"]).rotate(winkel)

    def beifahrer_klemmen(self, winkel: float) -> float:
        """Die Richtung des Beifahrers, auf seinen Bogen begrenzt."""
        lo, hi = self.werte["beifahrer_bogen"]
        rel = (winkel - self.winkel + 180.0) % 360.0 - 180.0
        if rel < lo or rel > hi:
            # Ausserhalb: an die naehere Grenze (ueber den Ruecken gerechnet).
            d_lo = abs((rel - lo + 180.0) % 360.0 - 180.0)
            d_hi = abs((rel - hi + 180.0) % 360.0 - 180.0)
            rel = lo if d_lo <= d_hi else hi
        return (self.winkel + rel + 180.0) % 360.0 - 180.0

    def schaden(self, menge, schub=None, von=None, kugel: bool = False,
                art=None, herkunft=None) -> None:
        """Wie beim Buggy, und der Beifahrer bekommt es auch (der Fahrer
        wird in Buggy.schaden bedient). Die eigenen Leute verletzen einander
        nicht."""
        if (not (self.kaputt or self.nur_bild or not self.lebt) and float(menge) > 0.0
                and not self.freund_drin(von)
                and not (self.sitzt_drin(von) and art not in K.EIGENES_FAHRZEUG_TRIFFT)):
            for k in list(self.__dict__.get("_mitfahrer") or ()):
                if (k.lebt and von is not k
                        and (von is None or getattr(von, "fraktion", None) != k.fraktion)):
                    k.schaden(float(menge), None, von)
        super().schaden(menge, schub, von, kugel, art, herkunft)

    def zuruecksetzen(self) -> None:
        super().zuruecksetzen()
        self.__dict__.pop("_mitfahrer", None)


def seite_von(b):
    """Zu welcher Seite ein Fahrzeug gehoert: der Fahrer, sonst die Basis, aus
    der es kam (Nachschub und Basisfahrzeuge setzen `basis_team`). None:
    unbekannt - dann gilt es fuer jede Seite."""
    if b.fahrer is not None:
        return getattr(b.fahrer, "fraktion", None)
    team = getattr(b, "basis_team", None)
    return "team%d" % team if team is not None and team >= 0 else None


class Trosswagen(Buggy):
    """Munition, Medkits und Reparatur fuer die Front (seit 0.34.108,
    K.TROSSWAGEN). Fahren wie der Panzerwagen, nur langsamer. Aufsitzen kann
    niemand; wer HINTEN dransteht (die Zone `zone` hinter dem Wagen), holt
    sich mit E Munition und ein Medkit (`nachschub` Mal je Wagen, siehe
    Gefecht._nachschub_nehmen), und eigene Fahrzeuge in der Zone werden
    repariert, solange der Vorrat reicht - auch im Stehen. Der Fahrer sitzt
    unter dem Verdeck: das Bild zeigt ihn nicht."""

    art = "trosswagen"
    werte = K.TROSSWAGEN
    schatten_bild = "trosswagen_schatten"

    def __init__(self, pos, ebene: int = 0, winkel: float = 0.0,
                 nur_bild: bool = False) -> None:
        super().__init__(pos, ebene, winkel, nur_bild)
        self.nachschub = int(self.werte["entnahmen"])      # beim Gast: gemeldet
        self.reparatur = float(self.werte["reparatur"]["vorrat"])
        self._entnommen: dict = {}                         # Kaempfer -> Zeit der letzten Entnahme

    @property
    def bild(self) -> str:
        return "trosswagen_wrack" if self.kaputt else "trosswagen"

    def zone_mitte(self, pos=None, winkel=None) -> pygame.Vector2:
        """Die Mitte der Zone hinter dem Wagen, in der man Nachschub holt."""
        pos = self.pos if pos is None else pos
        winkel = self.winkel if winkel is None else winkel
        return pos - pygame.Vector2(self.werte["zone"]["abstand"], 0).rotate(winkel)

    def in_zone(self, punkt, radius: float = 0.0) -> bool:
        return self.zone_mitte().distance_to(punkt) <= self.werte["zone"]["radius"] + radius

    # ---- Abschleppen (seit 0.34.138) -------------------------------------
    # Gefragt: "ob es moeglich ist, mit dem Trosswagen was hinten dran zu
    # ziehen ... ich wuesste die Taste nicht. So etwas sollte immer klar und
    # intuitiv sein." Jetzt: rechte Maustaste am Steuer haengt einen leeren
    # Wagen in der Zone hinten an (oder ab); er folgt am Haken.
    anhang = None

    def haken(self, pos=None, winkel=None) -> pygame.Vector2:
        """Die Anhaengerkupplung: hinten am Wagen."""
        pos = self.pos if pos is None else pos
        winkel = self.winkel if winkel is None else winkel
        w = self.werte
        hinten = w["achse"] + w["kreis"] - w.get("mitte", 0.0)
        return pos - pygame.Vector2(hinten, 0).rotate(winkel)

    def anhang_kandidat(self, fahrzeuge):
        """Ein leerer Wagen in der Zone hinten, den er ziehen kann, oder None."""
        gew = K.SCHIEBEN["gewicht"]
        mein = gew.get(self.art, 2)
        beste, best_d = None, 1e9
        for a in fahrzeuge:
            if (a is self or a.ebene != self.ebene or getattr(a, "luft", False)
                    or a.fahrer is not None or getattr(a, "besetzt", False)):
                continue
            if gew.get(a.art, 2) > mein:
                continue
            d = a.pos.distance_to(self.zone_mitte())
            if d <= self.werte["zone"]["radius"] + K.ABSCHLEPPEN["fang"] and d < best_d:
                beste, best_d = a, d
        return beste

    def schritt(self, dt: float) -> None:
        super().schritt(dt)
        if self.nur_bild or self.welt is None or self.kaputt:
            return
        if self.reparatur > 0.0 and self.emp_rest <= 0.0:
            self._reparieren(dt)

    def _reparieren(self, dt: float) -> None:
        """Eigene Fahrzeuge in der Zone bekommen Leben, solange der Vorrat reicht."""
        w = self.welt
        r = self.werte["zone"]["radius"]
        mitte = self.zone_mitte()
        meine = seite_von(self)
        je = float(self.werte["reparatur"]["je_sekunde"]) * dt
        for a in w.nahe(mitte, r + 70.0, self.ebene):
            if (a is self or not getattr(a, "ist_fahrzeug", False) or not a.lebt or a.kaputt
                    or getattr(a, "nur_bild", False) or a.leben >= a.max_leben):
                continue
            if a.pos.distance_to(mitte) > r:
                continue
            seite = seite_von(a)
            if meine is not None and seite is not None and meine != seite:
                continue
            gut = min(je, a.max_leben - a.leben, self.reparatur)
            a.leben += gut
            self.reparatur -= gut
            if self.reparatur <= 0.0:
                break

    def zuruecksetzen(self) -> None:
        super().zuruecksetzen()
        self.nachschub = int(self.werte["entnahmen"])
        self.reparatur = float(self.werte["reparatur"]["vorrat"])
        self._entnommen = {}


class Spulenwagen(Buggy):
    """Erbeutete Chor-Technik (seit 0.34.110, K.SPULENWAGEN). Linke
    Maustaste: ein schwacher Kettenblitz vom Wagen zum Zeiger. Rechte: das
    EMP-Feld - der Wagen muss dafuer stehen und aufgebaut werden, dann
    pulsiert es am Ort (alle `takt` Sekunden legt ein Puls jedes fremde
    Fahrzeug im Kreis still), aber nur `dauer` Sekunden lang; danach laedt
    er. Eigene Fahrzeuge bleiben verschont.

    Phasen: 0 bereit, 1 baut auf, 2 Feld aktiv, 3 laedt. In 1 und 2 steht er."""

    art = "spulenwagen"
    werte = K.SPULENWAGEN
    schatten_bild = "spulenwagen_schatten"
    schiesst = True            # die Maustasten des Fahrers gelten (mehrspieler._fahren)

    def __init__(self, pos, ebene: int = 0, winkel: float = 0.0,
                 nur_bild: bool = False) -> None:
        super().__init__(pos, ebene, winkel, nur_bild)
        self.feuer = False
        self.zweit = False
        self.takt: dict = {}
        self.phase = 0
        self.phase_rest = 0.0      # Sekunden bis zur naechsten Phase (beim Gast gemeldet)
        self._zweit_alt = False
        self._puls_rest = 0.0

    @property
    def bild(self) -> str:
        if self.kaputt:
            return "spulenwagen_wrack"
        return "spulenwagen_aktiv" if self.phase == 2 else "spulenwagen"

    def spule_mitte(self, pos=None, winkel=None) -> pygame.Vector2:
        """Wo die Spule sitzt: von hier gehen Blitz und Puls aus."""
        pos = self.pos if pos is None else pos
        winkel = self.winkel if winkel is None else winkel
        return pos + pygame.Vector2(self.werte["spule"]).rotate(winkel)

    def schritt(self, dt: float) -> None:
        if not (self.nur_bild or self.welt is None) and self.phase in (1, 2):
            self.gas = self.lenk = 0.0          # aufgebaut steht er
            self.handbremse = True
        super().schritt(dt)
        if self.nur_bild or self.welt is None or self.kaputt:
            return
        for k in list(self.takt):
            self.takt[k] = max(0.0, self.takt[k] - dt)
        if self.emp_rest > 0.0:
            return
        self._phasen(dt)
        if self.feuer and self.fahrer is not None and self.takt.get("blitz", 0.0) <= 0.0:
            self._blitz()

    # ---- Das Feld ----------------------------------------------------
    def _phasen(self, dt: float) -> None:
        f = self.werte["feld"]
        druck = self.zweit and not self._zweit_alt
        self._zweit_alt = self.zweit
        if self.phase == 0 and druck and self.fahrer is not None \
                and self.geschw.length() <= f["stillstand"]:
            self.phase, self.phase_rest = 1, f["aufbau"]
            self.welt.klang("aufheben", 0.8, self.pos, self.ebene)
        elif self.phase == 1 and druck:
            self.phase, self.phase_rest = 0, 0.0              # abgebrochen, kostet nichts
        elif self.phase == 2 and druck:
            benutzt = 1.0 - self.phase_rest / f["dauer"]       # frueh aus: kuerzer laden
            self.phase, self.phase_rest = 3, max(4.0, f["laden"] * benutzt)
        elif self.phase == 1:
            self.phase_rest -= dt
            if self.phase_rest <= 0.0:
                self.phase, self.phase_rest, self._puls_rest = 2, f["dauer"], 0.0
        elif self.phase == 2:
            self.phase_rest -= dt
            self._puls_rest -= dt
            if self._puls_rest <= 0.0:
                self._puls_rest = f["takt"]
                self._puls()
            if self.phase_rest <= 0.0:
                self.phase, self.phase_rest = 3, f["laden"]
        elif self.phase == 3:
            self.phase_rest -= dt
            if self.phase_rest <= 0.0:
                self.phase, self.phase_rest = 0, 0.0

    def _puls(self) -> None:
        """Ein Puls: jedes fremde Fahrzeug (und jede Technik) im Kreis steht still."""
        f = self.werte["feld"]
        w = self.welt
        mitte = self.spule_mitte()
        meine = seite_von(self)
        for b in list(w.nahe(mitte, f["radius"] + 80.0, self.ebene)):
            if b is self or not b.lebt:
                continue
            if getattr(b, "ist_fahrzeug", False):
                s = seite_von(b)
                if b.kaputt or (meine is not None and s == meine):
                    continue
                if b.beruehrt(mitte, f["radius"]):
                    b.emp_treffen(f["emp"])
            elif (getattr(b, "technik", False) and getattr(b, "fraktion", None) != getattr(self.fahrer, "fraktion", "-")
                  and b.pos.distance_to(mitte) <= f["radius"] + b.radius):
                b.emp_treffen(f["emp"])
        w.explosion(mitte, self.ebene, f["radius"], "emp")

    # ---- Der Blitz ---------------------------------------------------
    def _blitz(self) -> None:
        """Der erste im Kegel zum Zeiger, dann von Koerper zu Koerper, jedes
        Mal schwaecher (wie der Kettenblitz zu Fuss, nur schwaecher)."""
        d = self.werte["blitz"]
        k = self.fahrer
        ziel = getattr(k, "ziel", None)
        if ziel is None:
            return
        mitte = self.spule_mitte()
        zu = pygame.Vector2(ziel) - mitte
        if zu.length_squared() < 4.0:
            return
        winkel = math.degrees(math.atan2(zu.y, zu.x))
        self.takt["blitz"] = d["takt"]
        w = self.welt
        meine = seite_von(self)
        punkte = [pygame.Vector2(mitte)]
        getroffen = []
        jetzt = pygame.Vector2(mitte)
        menge = d["schaden"]
        for sprung in range(d["spruenge"] + 1):
            bestes, beste_weite = None, 1e9
            weite_max = d["reichweite"] if sprung == 0 else d["sprung"]
            for z in w.nahe(jetzt, weite_max + 40.0, self.ebene):
                if (z is self or not z.lebt or z in getroffen
                        or getattr(z, "fraktion", "") in ("geschoss", k.fraktion)
                        or not getattr(z, "trefferbar", True)
                        or getattr(z, "im_fahrzeug", False)):
                    continue
                if getattr(z, "ist_fahrzeug", False) and meine is not None and seite_von(z) == meine:
                    continue
                ab = z.pos - jetzt
                weit = ab.length()
                if weit > weite_max + z.radius or weit >= beste_weite:
                    continue
                if sprung == 0:
                    delta = (math.degrees(math.atan2(ab.y, ab.x)) - winkel + 180) % 360 - 180
                    if abs(delta) > d["kegel"]:
                        continue
                if not w.sicht_frei(jetzt, z.pos, self.ebene):
                    continue
                bestes, beste_weite = z, weit
            if bestes is None:
                break
            lebte = bestes.lebt
            schaden_an(bestes, menge, None, k, d["schadensart"], jetzt)
            abschuss_buchen(k, bestes, "kettenblitz", lebte)
            getroffen.append(bestes)
            jetzt = pygame.Vector2(bestes.pos)
            punkte.append(jetzt)
            menge *= d["abfall"]
        if len(punkte) == 1:
            punkte.append(w.strahl(mitte, pygame.Vector2(1, 0).rotate(winkel),
                                   d["reichweite"] * 0.6, self.ebene))
        w.entladung(punkte, self.ebene, "blitz")

    def zuruecksetzen(self) -> None:
        super().zuruecksetzen()
        self.phase, self.phase_rest, self._puls_rest = 0, 0.0, 0.0
        self.takt = {}
        self.feuer = self.zweit = self._zweit_alt = False


class Aufbauwagen(Buggy):
    """Ein Wagen, den man aufbauen muss, bevor er wirkt (seit 0.34.111:
    Funkwagen, Werfer): die rechte Maustaste baut auf - nur im Stand, dauert
    `aufbau` Sekunden, und er steht dabei und danach. Noch einmal gedrueckt
    baut er wieder ab. Phasen: 0 faehrt, 1 baut auf, 2 aufgebaut."""

    schiesst = True            # die Maustasten des Fahrers gelten (mehrspieler._fahren)

    def __init__(self, pos, ebene: int = 0, winkel: float = 0.0,
                 nur_bild: bool = False) -> None:
        super().__init__(pos, ebene, winkel, nur_bild)
        self.feuer = False
        self.zweit = False
        self.takt: dict = {}
        self.phase = 0
        self.phase_rest = 0.0      # beim Gast gemeldet
        self._zweit_alt = False
        # Wie weit aufgebaut, weich (seit 0.34.120): 0 eingepackt, 1 steht. Er
        # waechst waehrend des Aufbaus und faellt beim Abbau - dasselbe Mass,
        # damit das Bild nicht von einer Stellung in die andere springt. Beim
        # Gast folgt er der gemeldeten Phase von selbst.
        self.fortschritt = 0.0

    @property
    def aufgebaut(self) -> bool:
        return self.phase == 2 and not self.kaputt

    def _fortschritt_nachziehen(self, dt: float) -> None:
        ziel = 1.0 if self.phase in (1, 2) and not self.kaputt else 0.0
        schritt = dt / max(0.2, float(self.werte["aufbau"]))
        if self.fortschritt < ziel:
            self.fortschritt = min(ziel, self.fortschritt + schritt)
        elif self.fortschritt > ziel:
            self.fortschritt = max(ziel, self.fortschritt - schritt)

    def staub_gast(self, dt: float) -> None:
        """Beim Gast (seit 0.34.235): der Aufbau folgt der gemeldeten Phase. Bis
        dahin rief das dort niemand - Mast, Stuetzen und Rohre blieben unten."""
        super().staub_gast(dt)
        self._aufbau_bild(dt)

    def _aufbau_bild(self, dt: float) -> None:
        """Was man am Aufbau sich bewegen sieht, aus Phase und Zielwerten."""
        self._fortschritt_nachziehen(dt)

    def schritt(self, dt: float) -> None:
        self._aufbau_bild(dt)
        # Aufgebaut oder noch beim Abbauen: er steht (seit 0.34.120 auch waehrend
        # des Einpackens - sonst fuhr er mit halb ausgefahrenem Mast los).
        if not (self.nur_bild or self.welt is None) and (self.phase in (1, 2) or self.fortschritt > 0.0):
            self.gas = self.lenk = 0.0
            self.handbremse = True
        super().schritt(dt)
        if self.nur_bild or self.welt is None or self.kaputt:
            return
        for k in list(self.takt):
            self.takt[k] = max(0.0, self.takt[k] - dt)
        if self.emp_rest > 0.0:
            return
        self._aufbauen(dt)

    def _aufbauen(self, dt: float) -> None:
        druck = self.zweit and not self._zweit_alt
        self._zweit_alt = self.zweit
        if self.phase == 0 and druck and self.fahrer is not None and self.fortschritt <= 0.02 \
                and self.geschw.length() <= self.werte["stillstand"]:
            self.phase, self.phase_rest = 1, self.werte["aufbau"]
            self.welt.klang("aufheben", 0.8, self.pos, self.ebene)
        elif self.phase in (1, 2) and druck:
            self.phase, self.phase_rest = 0, 0.0
            self.welt.klang("aufheben", 0.6, self.pos, self.ebene)
        elif self.phase == 1:
            self.phase_rest -= dt
            if self.phase_rest <= 0.0:
                self.phase, self.phase_rest = 2, 0.0

    def netz_extra(self):
        """Ein Zusatzwert fuer die Fahrzeugmeldung (Feld 20): Betriebsart,
        Einschlaege ... - was die Art braucht."""
        return 0

    def netz_extra_setzen(self, wert) -> None:
        pass

    def zuruecksetzen(self) -> None:
        super().zuruecksetzen()
        self.phase, self.phase_rest = 0, 0.0
        self.fortschritt = 0.0
        self.takt = {}
        self.feuer = self.zweit = self._zweit_alt = False


class Funkwagen(Aufbauwagen):
    """Mast und Peilrahmen (seit 0.34.111, K.FUNKWAGEN). Betriebsart 0 PEILEN
    oder 1 STOEREN (R); was sie bewirken, rechnet das Gefecht
    (mehrspieler.Gefecht.funkwagen_schritt) - hier steht nur der Zustand."""

    art = "funkwagen"
    werte = K.FUNKWAGEN
    schatten_bild = "funkwagen_schatten"

    def __init__(self, pos, ebene: int = 0, winkel: float = 0.0,
                 nur_bild: bool = False) -> None:
        super().__init__(pos, ebene, winkel, nur_bild)
        self.modus = 0
        self._wirk_rest = 0.0
        # Wie der Peilkopf auf dem Mast steht, Grad zur Fahrtrichtung (seit
        # 0.34.124). Nur fuers Bild, nicht im Netz: beim Gast folgt er der
        # gemeldeten Phase von selbst, wie `fortschritt`.
        self.kopf = 0.0

    @property
    def bild(self) -> str:
        # Seit 0.34.124 nur der Wagen: Mast, Kopf und Seile zeichnet luft.py
        # als 3D-Modell darueber (art_funkmast.py), aus `fortschritt` und `kopf`.
        return "funkwagen_wrack" if self.kaputt else "funkwagen"

    def _aufbau_bild(self, dt: float) -> None:
        super()._aufbau_bild(dt)
        dreh = float(self.werte["kopf_dreh"]) * dt
        if self.aufgebaut and self.fortschritt >= 1.0:
            self.kopf = (self.kopf + dreh) % 360.0
        else:
            # Erst zurueck in Fahrtrichtung, dann klappt er ein (schneller als er
            # sich dreht, damit er vor dem Einklappen dort ist).
            diff = (0.0 - self.kopf + 180.0) % 360.0 - 180.0
            self.kopf = (self.kopf + max(-3.0 * dreh, min(3.0 * dreh, diff))) % 360.0

    def mast_mitte(self, pos=None, winkel=None) -> pygame.Vector2:
        pos = self.pos if pos is None else pos
        winkel = self.winkel if winkel is None else winkel
        return pos + pygame.Vector2(self.werte["mast"]).rotate(winkel)

    @property
    def radius_wirkung(self) -> float:
        return self.werte["stoeren"] if self.modus == 1 else self.werte["peilen"]

    def modus_wechseln(self) -> None:
        if not self.kaputt and self.emp_rest <= 0.0:
            self.modus = 1 - self.modus
            if self.welt is not None:
                self.welt.klang("aufheben", 0.5, self.pos, self.ebene)

    def netz_extra(self):
        """[Betriebsart, Basis-Team]: der Gast braucht auch die Seite eines
        Wagens ohne Fahrer (Abwurf), um seine Minikarte zu stoeren (0.34.115)."""
        bt = getattr(self, "basis_team", None)
        return [self.modus, bt if bt is not None and bt >= 0 else -1]

    def netz_extra_setzen(self, wert) -> None:
        try:
            if isinstance(wert, (list, tuple)):
                self.modus = 1 if int(wert[0]) == 1 else 0
                self.basis_team = int(wert[1]) if len(wert) > 1 else -1
            else:
                self.modus = 1 if int(wert) == 1 else 0
        except (TypeError, ValueError, IndexError):
            self.modus = 0

    def zuruecksetzen(self) -> None:
        super().zuruecksetzen()
        self.modus = 0
        self._wirk_rest = 0.0
        self.kopf = 0.0


class Werfer(Aufbauwagen):
    """Steilfeuer (seit 0.34.112, K.WERFER): aufgebaut schiesst die linke
    Maustaste eine Salve Raketen auf einen Punkt, an dem die eigene Seite ein
    gueltiges Ziel hat (Gefecht.werfer_pruefen). Hier steht der Zustand: die
    Raketen in der Luft (`einschlaege`: [Restzeit, x, y, gestartet, Rohr]),
    ob eine Salve bereit ist, ob das Ziel unter dem Zeiger gilt (`ziel_grund`:
    0 ja, 1 zu nah, 2 zu weit, 3 kein Ziel).

    Seit 0.34.120 hat das Gestell einen eigenen Zustand (art_werfer.py,
    luft.py): es dreht sich weich zum Zeiger (`rohr_rel`, Grad zur
    Fahrtrichtung), hebt sich mit dem Aufbau (`stufe`), und jedes der sechs
    Rohre ist geladen oder leer (`rohre`, Maske): die Raketen starten
    nacheinander, die Rohre laden hinterher einzeln wieder (`nachladen`:
    [Restzeit, Rohr]). Sehr leicht zerstoert - dann die groesste Explosion des
    Spiels, ohne Wrack: nur Einzelteile."""

    art = "werfer"
    werte = K.WERFER
    schatten_bild = "werfer_schatten"
    explosion_art = "werfer_gross"

    def __init__(self, pos, ebene: int = 0, winkel: float = 0.0,
                 nur_bild: bool = False) -> None:
        super().__init__(pos, ebene, winkel, nur_bild)
        self.einschlaege: list = []
        self.bereit = False
        self.ziel_grund = 3
        self.rohr_rel = 0.0          # wohin das Gestell zeigt, Grad von der Fahrtrichtung
        self._rohr_soll = 0.0        # beim Gast: der gemeldete Wert, dem es folgt
        self.rohre = 63              # welche der sechs Rohre eine Rakete tragen (Bits)
        self.nachladen: list = []    # [Restzeit, Rohr]: wann ein leeres Rohr wieder laedt
        # Wie steil die Rohre stehen sollen (Grad), nach der Entfernung zum
        # Ziel (seit 0.34.123); gezeigt wird das mal dem Aufbau (`erhebung`).
        self.hub = float(self.werte["hub"][0])
        self._hub_soll = self.hub

    @property
    def stufe(self) -> int:
        """Wie hoch das Gestell steht, 0 (liegt auf der Pritsche) bis 8."""
        from .art_werfer import STUFEN
        h = max(0.0, min(1.0, (self.fortschritt - 0.3) / 0.7))
        return int(round(h * STUFEN))

    @property
    def bild(self) -> str:
        if self.kaputt:
            return "werfer_wrack"
        if self.fortschritt <= 0.0:
            return "werfer"
        # Die Stuetzen fahren in der ersten Haelfte des Aufbaus aus und senken
        # sich (seit 0.34.154: 16 Stellungen, art_neue_fahrzeuge._werfer_stuetzen).
        return "werfer_stuetze_%d" % max(1, min(16, int(math.ceil(min(1.0, self.fortschritt / 0.5) * 16.0))))

    def erhebung(self) -> float:
        """Wie steil das Gestell gerade steht (Grad): liegt flach, solange es
        nicht aufgebaut ist, und hebt sich mit dem Aufbau auf `hub`."""
        from .art_werfer import STUFEN
        return self.hub * self.stufe / float(STUFEN)

    def gestell_winkel(self) -> float:
        return self.winkel + self.rohr_rel

    def rohr_mitte(self, pos=None, winkel=None) -> pygame.Vector2:
        """Der Drehkranz, auf dem das Gestell sitzt."""
        pos = self.pos if pos is None else pos
        winkel = self.winkel if winkel is None else winkel
        return pos + pygame.Vector2(self.werte["rohr"]).rotate(winkel)

    def muendung(self, index: int) -> pygame.Vector2:
        """Wo Rohr `index` vorn endet, am Boden gesehen (Welt, Spielpixel)."""
        from .art_werfer import muendung3d
        x, y, _z = muendung3d(index, self.gestell_winkel(), self.erhebung())
        return self.rohr_mitte() + pygame.Vector2(x, y)

    def muendung_hoehe(self, index: int) -> float:
        """Wie hoch die Muendung von Rohr `index` steht (ueber der Pritsche,
        die im Bild am Boden liegt - so passt es zum gemalten Gestell)."""
        from .art_werfer import muendung3d
        return muendung3d(index, self.gestell_winkel(), self.erhebung())[2]

    def schritt(self, dt: float) -> None:
        vorher = self.fortschritt
        super().schritt(dt)
        if self.kaputt:
            return
        if not (self.nur_bild or self.welt is None) and vorher < 0.5 <= self.fortschritt:
            # Die Teller setzen auf (seit 0.34.154): Staub an allen vier Stuetzen.
            self.welt.explosion(pygame.Vector2(self.pos), self.ebene, float(self.winkel % 360.0),
                                "stuetze_auf", self.fahrer)
        if self.nur_bild or self.welt is None:
            soll = self._rohr_soll                 # Gast: dem gemeldeten Wert folgen
        else:
            soll = 0.0
            k = self.fahrer
            ziel = getattr(k, "ziel", None) if k is not None else None
            if self.phase == 2 and ziel is not None:
                d = pygame.Vector2(ziel) - self.rohr_mitte()
                if d.length_squared() > 16.0:
                    soll = (math.degrees(math.atan2(d.y, d.x)) - self.winkel + 180.0) % 360.0 - 180.0
                # Nah steil, weit flacher (wie ein Werfer eben zielt).
                sa = self.werte["salve"]
                weit = getattr(self, "_weite", sa["weit"])
                t = max(0.0, min(1.0, (d.length() - sa["nah"]) / max(1.0, weit - sa["nah"])))
                self._hub_soll = self.werte["hub"][0] + (self.werte["hub"][1] - self.werte["hub"][0]) * t
        self._rohre_drehen(dt, soll)

    def staub_gast(self, dt: float) -> None:
        super().staub_gast(dt)
        if not self.kaputt:
            self._rohre_drehen(dt, self._rohr_soll)

    def _rohre_drehen(self, dt: float, soll: float) -> None:
        h = float(self.werte["hub_dreh"]) * dt
        self.hub += max(-h, min(h, self._hub_soll - self.hub))
        diff = (soll - self.rohr_rel + 180.0) % 360.0 - 180.0
        schritt = float(self.werte["dreh"]) * dt
        self.rohr_rel = (self.rohr_rel + max(-schritt, min(schritt, diff)) + 180.0) % 360.0 - 180.0

    def netz_extra(self):
        return [int(self.bereit), self.ziel_grund, int(round(self.rohr_rel)), int(self.rohre),
                [[round(e[0], 1), int(e[1]), int(e[2]), int(e[4])] for e in self.einschlaege[:12]],
                int(round(self._hub_soll))]

    def netz_extra_setzen(self, wert) -> None:
        try:
            self.bereit = bool(int(wert[0]))
            self.ziel_grund = max(0, min(3, int(wert[1])))
            self._rohr_soll = float(wert[2])
            self.rohre = int(wert[3]) & 63
            self.einschlaege = [[max(0.0, min(30.0, float(e[0]))), float(e[1]), float(e[2]),
                                 float(e[0]) <= K.WERFER["salve"]["flug"],
                                 max(0, min(5, int(e[3])))]
                                for e in wert[4][:12]]
            if len(wert) > 5:
                self._hub_soll = max(0.0, min(80.0, float(wert[5])))
        except (TypeError, ValueError, IndexError):
            self.einschlaege = []

    def zuruecksetzen(self) -> None:
        super().zuruecksetzen()
        self.einschlaege = []
        self.nachladen = []
        self.rohre = 63
        self.rohr_rel = self._rohr_soll = 0.0
        self.hub = self._hub_soll = float(self.werte["hub"][0])
        self.bereit = False
        self.ziel_grund = 3

    def _zerstoeren(self, von) -> None:
        """Die groesste Explosion des Spiels (seit 0.34.120): der Fahrer stirbt
        sofort und alle im Umkreis `explosion_tot` mit ihm, bis `explosion_radius`
        reisst es noch viel mit (abfallend). Kein Wrack - der Wagen ist weg, am
        Boden bleiben Einzelteile (Welt.explosion "werfer_gross")."""
        f = self.werte
        self.kaputt = True
        self.kaputt_von = von
        self.leben = 0.0
        self.wrack_rest = f["wrack_zeit"]
        self.gas = self.lenk = 0.0
        self.handbremse = False
        self.einschlaege = []
        w = self.welt
        if w is None:
            return
        r = f["explosion_radius"]
        tot = f["explosion_tot"]
        w.explosion(self.pos, self.ebene, r, "werfer_gross", von)
        fahrer = self.fahrer
        for ding in list(w.nahe(self.pos, r + 40, self.ebene)) + ([fahrer] if fahrer is not None else []):
            if ding is self or not ding.lebt or not (getattr(ding, "trefferbar", False) or ding is fahrer):
                continue
            weit = self.pos.distance_to(ding.pos)
            if weit >= r and ding is not fahrer:
                continue
            ab = ding.pos - self.pos
            schub = ab.normalize() * 520.0 if ab.length_squared() > 0.01 else None
            if getattr(ding, "ist_fahrzeug", False):
                schaden_an(ding, f["explosion_fahrzeug"] * (1.0 - 0.6 * min(1.0, weit / r)), schub, von,
                           "spreng", self.pos)
                continue
            if ding is fahrer or weit <= tot:
                # Tot, sofort: bei einer Figur ohne Aufhelfen (am Boden gaebe es ein Aufstehen).
                lebte = ding.lebt
                schaden_an(ding, 99999.0, schub, von, "spreng", self.pos)
                if hasattr(ding, "am_boden") and ding.lebt:
                    ding.am_boden = True
                    ding.sterben(von)
                abschuss_buchen(von, ding, "werfer", lebte)
            else:
                anteil = (1.0 - (weit - tot) / max(1.0, r - tot))
                schaden_an(ding, 220.0 * anteil, schub, von, "spreng", self.pos)


class Tragschrauber(Buggy):
    """Fliegt (seit 0.34.113, K.TRAGSCHRAUBER). Am Boden ein kleiner Wagen; ab
    `abheben` px/s hebt er ab und fliegt ueber alles - Mauern, Felsen, Loecher
    -, mit mindestens `flug_min` (stehen geht nicht). E setzt zur Landung an;
    wo er aufsetzt, muss Platz sein, sonst stuerzt er ab. In der Luft ist er
    fuer Schuesse vom Boden unerreichbar - nur wer auf sein Bild zielt (luft.py)
    und Flak treffen ihn. Linke Maustaste wirft eine Bombe, er sieht die
    Gegner unter sich (Gefecht.tragschrauber_schritt)."""

    art = "tragschrauber"
    werte = K.TRAGSCHRAUBER
    schiesst = True
    # Fliegt er (seit 0.34.187 auch der Kampfheli)? Wer nach Luftfahrzeugen
    # fragt (luft.py, Bots, Karte), fragt das und nicht die Art.
    ist_heli = True

    def __init__(self, pos, ebene: int = 0, winkel: float = 0.0,
                 nur_bild: bool = False) -> None:
        super().__init__(pos, ebene, winkel, nur_bild)
        self.feuer = False
        self.zweit = False
        self.takt: dict = {}
        self.luft = False              # fliegt er (oder setzt er gerade zur Landung an)?
        self.hoehe = 0.0               # Pixel ueber seinem Schatten, im Bild
        self.landen = False
        self.flug_v = 0.0
        self.bomben = int(self.werte["bomben"])
        # In welcher Ebene er fliegt (seit 0.34.147): darunter kommt er nicht
        # ueber eine Tafel, die hoeher ist - er muss steigen.
        self.flugstufe = int(ebene)
        self.zu_tief = 0.0           # Sekunden, die der Hinweis STEIGEN noch steht
        self._zweit_alt = False
        self.bomben_fall: list = []    # [Restzeit, x, y, Richtung beim Abwurf]
        self._bomben_rest = 0.0
        self._feuer_alt = False
        self._aufkl_rest = 0.0
        # Abgeschossen in der Luft (seit 0.34.127): das Wrack faellt noch.
        self.stuerzt = False
        self.fall_v = 0.0              # px/s nach unten (im Bild: Hoehe nimmt ab)
        self._absturz_von = None
        self._absturz_rauch = 0.0
        self._flugrichtung = None

    schatten_bild = "tragschrauber_schatten"
    explosion_art = "absturz"
    # Anflug von oben (seit 0.34.188, gekauft mit Pilot): so viele px/s sinkt er
    # auf seine Flughoehe; 0 = er fliegt schon dort.
    anflug = 0.0

    @property
    def bild(self) -> str:
        if self.kaputt:
            return "tragschrauber_wrack"
        return self._insassen_bild("tragschrauber")

    @property
    def hoch_oben(self) -> bool:
        """Gezeichnet in der Schicht ueber allem (luft.py), solange er hoch ist -
        auch als Wrack, das noch faellt (seit 0.34.127)."""
        return self.hoehe > 2.0

    @property
    def in_der_luft(self) -> bool:
        return self.luft and self.hoehe > 10.0 and not self.kaputt

    def luft_abstand(self, p, pos=None) -> float:
        """Wie weit `p` (am Boden) vom Rumpf weg ist, als waere er dort, wo
        er in der Luft steht (0: darin). Seit 0.34.196 ein langer Rumpf
        (K luft_rumpf: hinten, vorn, halbe Breite), der sich mit ihm dreht -
        vorher ein Kreis, der beim Kampfheli das Heck nicht traf und
        seitlich weit ueber ihn hinausging (gemeldet: "Probleme mit der
        Hitbox von flying units")."""
        mitte = self.pos if pos is None else pos
        rumpf = self.werte.get("luft_rumpf")
        if not rumpf:
            return max(0.0, mitte.distance_to(p) - self.werte["luft_radius"])
        rel = (pygame.Vector2(p) - mitte).rotate(-self.winkel)
        x = max(rumpf[0], min(rumpf[1], rel.x))
        return max(0.0, math.hypot(rel.x - x, rel.y) - rumpf[2])

    def passt(self, pos, winkel=None) -> bool:
        if self.luft:
            return True
        return super().passt(pos, winkel)

    def _beiseite_schieben(self) -> None:
        if not self.luft:
            super()._beiseite_schieben()

    def schritt(self, dt: float) -> None:
        if self.kaputt and self.hoehe > 1.0 and self.welt is not None:
            self._absturz_qualm(dt)                     # beim Gast: staub_gast
        if self.stuerzt and not self.nur_bild and self.welt is not None:
            Wesen.schritt(self, dt)
            self._stuerzen(dt)
            self.trefferbar = False
            return
        if self.luft and not self.nur_bild and self.welt is not None and not self.kaputt:
            Wesen.schritt(self, dt)
            self._fliegen(dt)
            if self.fahrer is not None and self.emp_rest <= 0.0:
                self._motor(dt)
            self.trefferbar = not self.in_der_luft     # Bodenfeuer geht darunter durch
            return
        super().schritt(dt)
        self.trefferbar = True
        if self.nur_bild or self.welt is None or self.kaputt:
            return
        f = self.werte
        if (self.fahrer is not None and self.emp_rest <= 0.0 and self.fahrt >= f["abheben"]
                and not self.landen):
            self.luft = True                            # abgehoben
            self.flug_v = max(self.geschw.length(), f["abheben"])
            # Er steigt in die Ebene, von der er abhebt; ein Bot gleich ganz
            # hinauf - so bleibt er an keiner Tafel haengen (seit 0.34.147).
            self.flugstufe = self.ebene
            if getattr(self.fahrer, "ist_bot", False):
                self.flugstufe = len(self.welt.ebenen) - 1
            self.welt.klang("drohne", 0.7, self.pos, self.ebene)
        elif self.geschw.length() < 5.0 and self.bomben < f["bomben"]:
            self._bomben_rest -= dt
            if self._bomben_rest <= 0.0:
                self.bomben += 1
                self._bomben_rest = f["bomben_nachladen"]

    def _fliegen(self, dt: float) -> None:
        f = self.werte
        gas = self.gas if self.fahrer is not None and self.emp_rest <= 0.0 else 0.0
        if self.emp_rest > 0.0:
            self.emp_rest = max(0.0, self.emp_rest - dt)
            self.landen = True                          # kein Motor: runter
        ziel_v = f["flug_hoechst"] if gas > 0.3 else (f["flug_min"] if gas < -0.3 else f["flug_reise"])
        if self.landen:
            ziel_v = f["landen_tempo"]
        schritt = f["flug_beschl"] * dt
        vorher = self.flug_v
        self.flug_v += max(-schritt, min(schritt, ziel_v - self.flug_v))
        if f["flug_min"] > 0.0 and not self.landen:
            # Ein Tragschrauber schwebt nicht (seit 0.34.214, gewuenscht: "soll
            # eigentlich gar nicht hovern koennen"): sein Rotor traegt nur mit
            # Fahrt. Unter sein Mindesttempo wird er nie langsamer - nur gleich
            # nach dem Abheben ist er es noch und beschleunigt. Ein Zusammenstoss
            # in der Luft (luft_stoss_schritt) bremste ihn vorher bis fast zum
            # Stand, und er hing dort. Der Kampfheli (flug_min unter 0) schwebt.
            self.flug_v = max(self.flug_v, min(vorher, f["flug_min"]))
        lenk = self.lenk if self.fahrer is not None else 0.0
        # Im Schweben dreht ein Hubschrauber voll (K.KAMPFHELI dreh_stand), der
        # Tragschrauber nur langsam - er braucht Fahrt.
        stand = f.get("dreh_stand", 0.45)
        dreh = lenk * f["drehen"] * (stand + (1.0 - stand) * min(1.0, abs(self.flug_v) / f["flug_hoechst"]))
        self.winkel = (self.winkel + dreh * dt + 180.0) % 360.0 - 180.0
        neu = self.pos + self.vorn * self.flug_v * dt
        e = self.welt.ebene(self.ebene)
        neu.x = max(8.0, min(e.pixel_breite - 8.0, neu.x))
        neu.y = max(8.0, min(e.pixel_hoehe - 8.0, neu.y))
        # Er folgt dem Gelaende (seit 0.34.146): in der Luft gehoert er zur
        # obersten Ebene unter sich - ueber einer Tafel zur Tafel. So landet er
        # dort, wo man ihn sieht, und Insassen schauen auf diese Ebene.
        # Seit 0.34.147 fliegt er in einer Hoehe (`flugstufe`): eine Tafel, die
        # hoeher ist, ist fuer ihn eine Wand - er prallt ab und muss steigen.
        unten = self.welt.oberste_ebene(neu)
        if unten > self.flugstufe and not self.landen:
            self.flug_v *= f["tafel_abprall"]
            self.zu_tief = 1.6
        else:
            self.pos.update(neu)
            self.ebene = unten
        self.zu_tief = max(0.0, self.zu_tief - dt)
        self.flugstufe = max(self.flugstufe, self.ebene)
        self.geschw = self.vorn * self.flug_v
        self.tempo.update(self.geschw)
        if self.landen:
            self.flugstufe = self.ebene
            self.hoehe = max(0.0, self.hoehe - f["sinken"] * dt)
            if self.hoehe <= 0.0:
                self._aufsetzen()
        else:
            soll = f["hoehe"] + f["stufe_px"] * (self.flugstufe - self.ebene)
            if self.anflug > 0.0 and self.hoehe > soll:
                # Gleichmaessig herunter, nicht mit einem Satz aus 460 px Hoehe.
                self.hoehe = max(soll, self.hoehe - self.anflug * dt)
                if self.hoehe <= soll + 0.5:
                    self.anflug = 0.0
            else:
                self.anflug = 0.0
                self.hoehe += (soll - self.hoehe) * min(1.0, f["steigen"] * dt)

    def hoehe_wechseln(self, um: int) -> None:
        """Eine Ebene hoeher oder tiefer fliegen (RMB steigt, R sinkt; seit
        0.34.147) - nie unter den Boden, ueber dem er gerade ist, und nicht
        hoeher als die oberste Ebene der Karte."""
        if not self.luft or self.landen or self.kaputt or self.welt is None:
            return
        oben = len(self.welt.ebenen) - 1
        self.flugstufe = max(self.ebene, min(oben, self.flugstufe + int(um)))

    def landen_beginnen(self) -> None:
        if self.luft and not self.landen:
            self.landen = True

    def landen_abbrechen(self) -> None:
        """Die Landung abbrechen (seit 0.34.201): E losgelassen oder die
        Steigen-Taste gedrueckt - er steigt wieder auf seine Flughoehe. Ohne
        Motor (EMP) und als Wrack geht es nicht."""
        if (self.luft and self.landen and not self.kaputt and self.emp_rest <= 0.0
                and self.fahrer is not None):
            self.landen = False
            self._landen_halten = False

    def _aufsetzen(self) -> None:
        """Unten angekommen: ist Platz, rollt er aus, sonst Absturz."""
        self.hoehe = 0.0
        self.landen = False
        if Buggy.passt(self, self.pos):
            self.luft = False
            self.geschw = self.vorn * max(0.0, min(self.flug_v, self.werte["hoechst"] * 0.6))
            self.flug_v = 0.0
        else:
            self.luft = False
            self.schaden(self.leben + 1.0, None, None, art="ramm")

    def _insassen_toeten(self, von) -> None:
        """Wer drin sitzt, ist sofort tot (gewuenscht, 0.34.127) - auch wenn
        Insassen sonst geschuetzt sind (K.FAHRZEUG fahrer_geschuetzt) und man
        am Boden sonst nur umfiele."""
        leute = [self.fahrer] + list(self.__dict__.get("_mitfahrer") or [])
        for k in leute:
            if k is None or not getattr(k, "lebt", False):
                continue
            lebte = k.lebt
            schaden_an(k, 99999.0, None, von, "spreng", self.pos)
            if hasattr(k, "am_boden") and k.lebt:
                k.am_boden = True
                k.sterben(von)
            abschuss_buchen(von, k, self.art, lebte)

    def _zerstoeren(self, von) -> None:
        self._insassen_toeten(von)
        if self.luft and self.hoehe > 4.0 and self.welt is not None and not self.kaputt:
            # In der Luft getroffen: ein Feuerball dort oben, dann faellt das
            # Wrack mit seinem Schwung. Schaden am Boden erst beim Aufschlag.
            self.kaputt = True
            self.kaputt_von = von
            self.leben = 0.0
            self.stuerzt = True
            self._absturz_von = von
            self.luft = self.landen = False
            self.fall_v = 0.0
            self.geschw = self.vorn * self.flug_v
            self._flugrichtung = pygame.Vector2(self.vorn)
            self.flug_v = 0.0
            self.gas = self.lenk = 0.0
            self.wrack_rest = self.werte["wrack_zeit"] + 60.0     # erst nach dem Aufschlag zaehlen
            self.welt.explosion(pygame.Vector2(self.pos), self.ebene, float(self.hoehe), "heli_treffer", von)
            self.welt.klang("c4_explosion", 0.7, self.pos, self.ebene)
            return
        self.luft = self.landen = self.stuerzt = False
        self.hoehe = self.flug_v = 0.0
        super()._zerstoeren(von)

    def _stuerzen(self, dt: float) -> None:
        """Das Wrack faellt: weiter in seine Richtung, gebremst von der Luft,
        immer schneller nach unten, und es dreht sich. Was hoeher steht als
        es gerade (Mauer, Fels), haelt es auf - dort rutscht es herunter."""
        a = self.werte["absturz"]
        w = self.welt
        self.geschw *= math.exp(-a["bremse"] * dt)
        self.fall_v += a["schwere"] * dt
        self.hoehe = max(0.0, self.hoehe - self.fall_v * dt)
        self.winkel = (self.winkel + a["drehen"] * dt + 180.0) % 360.0 - 180.0
        neu = self.pos + self.geschw * dt
        e = w.ebene(self.ebene)
        neu.x = max(8.0, min(e.pixel_breite - 8.0, neu.x))
        neu.y = max(8.0, min(e.pixel_hoehe - 8.0, neu.y))
        # Ueber eine Kante (seit 0.34.146): tiefer unten faellt es weiter, an
        # einer hoeheren Tafel prallt es ab wie an einer Mauer - ausser es
        # ist noch hoch genug, um darueber hinwegzukommen.
        unten = w.oberste_ebene(neu)
        stufe = a["ebene_px"] * (unten - self.ebene)
        wand = stufe > 0.0 and self.hoehe <= stufe
        if unten != self.ebene and not wand:
            self.ebene = unten
            self.hoehe = max(0.0, self.hoehe - stufe)
        if self.geschw.length_squared() > 1.0 and (wand or w.kachel_hoehe(neu, self.ebene) >= self.hoehe):
            # Dagegen geprallt: Funken und Splitter an der Wand, der Schwung
            # ist weg (ein wenig zurueck), es faellt an der Wand herunter.
            if self.geschw.length() > 40.0:
                w.explosion(pygame.Vector2(self.pos) + self.geschw.normalize() * 10.0, self.ebene, 0.6,
                            "einschlag", self._absturz_von)
            self.geschw *= -a["abprall"]
        else:
            self.pos.update(neu)
        self.tempo.update(self.geschw)
        if self.hoehe <= 0.0:
            self._aufschlagen()

    def _aufschlagen(self) -> None:
        """Unten: liegt das Wrack in einer Mauer oder ueber einem Loch, rueckt
        es auf seiner Bahn zurueck, bis es Platz hat. Dann der Aufschlag mit
        Schaden ringsum (Buggy._zerstoeren, Art "absturz") und einem Feuerball."""
        self.stuerzt = False
        self.hoehe = self.fall_v = 0.0
        if not Buggy.passt(self, self.pos):
            # Auf einer Mauer gelandet (es war beim Ueberfliegen noch hoeher als
            # sie) oder ueber einem Loch: es rutscht herunter, zur naeheren
            # Seite entlang seiner Flugbahn - nicht entlang des Tempos, das nach
            # einem Abprall schon umgedreht ist.
            bahn = getattr(self, "_flugrichtung", None) or pygame.Vector2(self.vorn)
            gefunden = False
            for d in range(4, int(self.werte["absturz"]["zurueck"]) + 1, 4):
                for p in (self.pos - bahn * d, self.pos + bahn * d):
                    if Buggy.passt(self, p):
                        self.pos.update(p)
                        self.vorher.update(p)
                        gefunden = True
                        break
                if gefunden:
                    break
        self.geschw.update(0, 0)
        self.tempo.update(0, 0)
        von = self._absturz_von
        self.kaputt = False                      # Buggy._zerstoeren setzt es wieder
        Buggy._zerstoeren(self, von)
        self.welt.explosion(pygame.Vector2(self.pos), self.ebene, 1.2, "einschlag", von)

    def staub_gast(self, dt: float) -> None:
        """Beim Gast (seit 0.34.235): der Qualm des fallenden Wracks. Er haengt
        in schritt(), und den ruft beim Gast niemand - dort fiel es ohne Rauch."""
        super().staub_gast(dt)
        if self.kaputt and self.hoehe > 1.0 and self.welt is not None:
            self._absturz_qualm(dt)

    def _absturz_qualm(self, dt: float) -> None:
        """Das fallende Wrack brennt und zieht schwarzen Rauch hinter sich her."""
        from . import effekte
        self._absturz_rauch -= dt
        if self._absturz_rauch > 0.0:
            return
        self._absturz_rauch = self.werte["absturz"]["rauch_takt"]
        r = RND
        effekte.rauch(self.welt, r, self.pos.x, self.pos.y, self.hoehe + 4.0, self.ebene, "schwarz",
                      2, r.uniform(6, 10), r.uniform(1.4, 2.2), vz=r.uniform(4, 14), zaeh=2.2)
        effekte.feuer(self.welt, r, self.pos.x, self.pos.y, self.hoehe + 3.0, self.ebene, 2,
                      r.uniform(4, 6), 0.25)

    def netz_extra(self):
        # Seit 0.34.138 auch, wie lange die naechste Bombe noch laedt (die
        # Anzeige beim Fahrer, auch beim Gast).
        laedt = (round(max(0.0, self._bomben_rest), 1)
                 if self.bomben < int(self.werte["bomben"]) else 0.0)
        return [int(self.luft), int(self.hoehe), self.bomben,
                [[round(b[0], 2), int(b[1]), int(b[2]), int(b[3]) if len(b) > 3 else 0]
                 for b in self.bomben_fall[:4]], laedt,
                # Seit 0.34.147: in welcher Ebene er fliegt, und ob er gerade zu
                # tief an eine Tafel stiess (fuer die Anzeige beim Fahrer).
                self.flugstufe, int(self.zu_tief > 0.0)]

    def netz_extra_setzen(self, wert) -> None:
        try:
            self.luft = bool(int(wert[0]))
            # Bis 600 (seit 0.34.188): ein gekaufter Heli mit Pilot kommt von hoch oben.
            self.hoehe = max(0.0, min(600.0, float(wert[1])))
            self.bomben = max(0, min(9, int(wert[2])))
            self.bomben_fall = [[float(b[0]), float(b[1]), float(b[2]), float(b[3]) if len(b) > 3 else 0.0]
                                for b in wert[3][:4]]
            self._bomben_rest = max(0.0, min(60.0, float(wert[4]))) if len(wert) > 4 else 0.0
            if len(wert) > 6:
                self.flugstufe = max(0, min(9, int(wert[5])))
                self.zu_tief = 1.0 if int(wert[6]) else 0.0
        except (TypeError, ValueError, IndexError):
            self.bomben_fall = []

    def zuruecksetzen(self) -> None:
        super().zuruecksetzen()
        self.luft = self.landen = self.stuerzt = False
        self.hoehe = self.flug_v = self.fall_v = 0.0
        self._absturz_von = None
        self.bomben = int(self.werte["bomben"])
        self.bomben_fall = []
        self.takt = {}
        self.feuer = self.zweit = self._feuer_alt = False


class Kampfheli(Tragschrauber):
    """Der KAMPFHELI (seit 0.34.187, K.KAMPFHELI, Bild art_kampfheli.py):
    gepanzert, gut doppelt so gross wie der Tragschrauber, drei Waffen.

    Er fliegt wie der Tragschrauber (Abheben ab `abheben`, Flughoehe in
    Ebenen, Landen mit E, Absturz), kann aber in der Luft stehen: ohne Gas
    bremst er bis zum Schweben, [S] fliegt langsam rueckwaerts, gedreht
    wird auch im Stand. Gestiegen wird mit [Umschalt], gesunken mit [R].

    * [LMB] Kettenkanone im Kinnturm: dreht zum Zeiger (`kanone` bogen),
      jede Granate schlaegt nach ihrer Flugzeit dort ein, wohin der Lauf
      zeigt - von oben, also ueber Mauern hinweg.
    * [RMB] Raketensalve aus den Kaesten unter den Fluegeln, geradeaus.
    * [F] Lenkrakete auf das Fahrzeug unter dem Zeiger; sie fliegt ihm nach.

    Was einschlaegt, sammelt er in `treffer_neu`; Schaden und Explosion
    rechnet das Gefecht (luft.LuftTeil.kampfheli_schritt). `einschlaege`
    (Granaten und Raketen im Flug) und `lenk_flug` (Lenkraketen) gehen
    uebers Netz, damit der Gast Leuchtspur und Raketen sieht."""

    art = "kampfheli"
    werte = K.KAMPFHELI
    schatten_bild = "kampfheli_schatten"
    zeichnet_selbst = True
    ist_kampfheli = True
    besetzt_mit = 0                # beim Gast: ob vorn der Schuetze sitzt (0 oder 1)
    # In dieser Reihenfolge gehen die Lenkraketen weg (aussen zuerst, abwechselnd
    # links und rechts; Plaetze wie K.KAMPFHELI lenk_ort).
    LENK_REIHE = (1, 3, 0, 2)

    def __init__(self, pos, ebene: int = 0, winkel: float = 0.0,
                 nur_bild: bool = False) -> None:
        super().__init__(pos, ebene, winkel, nur_bild)
        w = self.werte
        self.kanone_winkel = float(winkel)     # wohin der Kinnturm zeigt (Grad, absolut)
        self.gurt = int(w["kanone"]["magazin"])
        self.raketen = int(w["raketen"]["magazin"])
        self.lenkraketen = int(w["lenkraketen"]["magazin"])
        self.lenk_wunsch = False               # [F] gedrueckt (Gefecht._fahren setzt es)
        # [F] gehalten: Zielerfassung wie beim Raketenwerfer (seit 0.34.201).
        self.lenk_halten = False
        self._lenk_halte_zeit = 0.0
        self.lenk_erfasst = None               # das Fahrzeug, das er erfasst (oder erfasst hat)
        self.lenk_erfassung = 0.0              # 0..1, 1 = eingerastet
        self._lenk_erfasst_rest = 0.0
        self._lenk_fest = None                 # das Ziel fuer die naechste Lenkrakete
        self._lenk_kennung = 0                 # zaehlt die Lenkraketen (Rauchfahne beim Gast)
        # [Rest, Gesamt, x, y, Art 0 Kanone / 1 Rakete, Hoehe am Ziel, Luftziel]
        # Hoehe und Luftziel seit 0.34.196: auf einen Heli in der Luft fliegt
        # der Schuss zu seiner Hoehe und trifft ihn dort (vorher schlug alles
        # am Boden unter ihm ein, gemeldet).
        self.einschlaege: list = []
        self.lenk_flug: list = []              # [x, y, Hoehe, Winkel, Tempo, Rest, Ziel, zx, zy]
        self.treffer_neu: list = []            # [x, y, Art, Richtung, Ziel] fuer das Gefecht
        self._uhr = dict(kanone=0.0, raketen=0.0, lenk=0.0, gurt=0.0, rak_laden=0.0,
                         lenk_laden=0.0, salve=0.0)
        self.salve_rest = 0
        self._rohr = 0
        self.muendung_rest = 0.0               # Sekunden, die das Muendungsfeuer noch steht

    @property
    def bild(self) -> str:
        if self.kaputt:
            return "kampfheli_wrack"
        return self._insassen_bild("kampfheli")

    # ---- Pilot und Schuetze (seit 0.34.188) ----------------------------
    # Gewuenscht: "Der Heli soll von zwei Leuten gesteuert werden, wobei einer
    # die Waffe dreht und die Raketen feuert, und der andere den Heli steuert."
    # Der Pilot ist `fahrer`; der Schuetze sitzt auf dem einen Platz
    # (`mitfahrer`, K.KAMPFHELI plaetze) wie hinten auf einem Panzerwagen.
    @property
    def mitfahrer(self) -> list:
        """Wer vorn als Schuetze sitzt (hoechstens einer). Beim Gast steht hier
        nichts; er kennt nur die Zahl (`besetzt_mit`)."""
        liste = self.__dict__.get("_mitfahrer")
        if liste is None:
            liste = self._mitfahrer = []
        return liste

    @property
    def schuetze(self):
        """Der Schuetze vorn (beim Gastgeber), sonst None."""
        for k in self.__dict__.get("_mitfahrer") or ():
            if getattr(k, "lebt", False):
                return k
        return None

    @property
    def waffen_fuehrer(self):
        """Wer die Waffen fuehrt: der Schuetze; ist der Platz leer, der Pilot
        selbst - allein ist man nicht wehrlos."""
        s = self.schuetze
        return s if s is not None else self.fahrer

    @property
    def mit_schuetze(self) -> bool:
        """Sitzt vorn jemand - beim Gastgeber aus der Liste, beim Gast gemeldet."""
        if self.nur_bild:
            return self.besetzt_mit > 0
        return self.schuetze is not None

    def _schuetzen_bild(self) -> str:
        """Die Auflage mit dem Schuetzen, in den Farben seiner Seite."""
        s = self.schuetze
        team = getattr(s, "team", -1) if s is not None else getattr(self, "team", -1)
        if 0 <= team < len(K.TEAMS["kombi"]):
            return "kampfheli_schuetze_%s_fahrer" % K.TEAMS["kombi"][team]["name"].lower()
        return "kampfheli_schuetze_fahrer"

    # ---- Ablauf ---------------------------------------------------------
    def schritt(self, dt: float) -> None:
        super().schritt(dt)
        self.muendung_rest = max(0.0, self.muendung_rest - dt)
        if self.nur_bild or self.welt is None:
            return
        self._flug_zaehlen(dt)
        if self.kaputt:
            self.einschlaege = []
            return
        self._kanone_fuehren(dt)
        self._nachladen(dt)
        for k in self._uhr:
            if k in ("kanone", "raketen", "lenk", "salve"):
                self._uhr[k] = max(0.0, self._uhr[k] - dt)
        self._lenk_erfassen(dt)
        if (self.waffen_fuehrer is not None and self.in_der_luft and self.emp_rest <= 0.0
                and not self.landen):
            self._schiessen_luft()
        else:
            self.salve_rest = 0
        self.lenk_wunsch = False
        self._lenk_fest = None

    def _lenk_erfassen(self, dt: float) -> None:
        """[F] gehalten (seit 0.34.201): erfasst das Fahrzeug am Zeiger wie der
        Raketenwerfer (Spieler._erfassung_fuehren); loslassen schiesst - auf das
        erfasste Ziel, wenn es eingerastet ist, sonst wie ein Tipp."""
        e = self.werte["lenkraketen"]["erfassen"]
        darf = (self.waffen_fuehrer is not None and self.in_der_luft and not self.landen
                and not self.kaputt and self.emp_rest <= 0.0)
        if self.lenk_halten and darf:
            self._lenk_halte_zeit += dt
            if self._lenk_halte_zeit < e["tipp"]:
                return
            kandidat = self.lenk_ziel(getattr(self.waffen_fuehrer, "ziel", None), e["fang"])
            alt = self.lenk_erfasst
            if kandidat is not None and (alt is None or kandidat is alt or self.lenk_erfassung < 1.0):
                if kandidat is not alt:
                    self.lenk_erfasst, self.lenk_erfassung = kandidat, 0.0
                vorher = self.lenk_erfassung
                self.lenk_erfassung = min(1.0, vorher + dt / max(0.05, e["dauer"]))
                if vorher < 1.0 <= self.lenk_erfassung and not getattr(self.waffen_fuehrer, "ist_bot", False):
                    self.welt.klang("erfasst", 0.8, self.pos, self.ebene)
                self._lenk_erfasst_rest = e["halten"]
                return
            # Nicht mehr am Zeiger: die Nachfrist laeuft.
            self._lenk_erfasst_rest = max(0.0, self._lenk_erfasst_rest - dt)
            if (self._lenk_erfasst_rest <= 0.0 or alt is None or not alt.lebt
                    or getattr(alt, "kaputt", False)):
                self.lenk_erfasst, self.lenk_erfassung = None, 0.0
            elif self.lenk_erfassung < 1.0:
                self.lenk_erfassung = max(0.0, self.lenk_erfassung - dt / max(0.05, e["dauer"]))
            return
        if self._lenk_halte_zeit > 0.0 and darf:
            # Losgelassen: jetzt fliegt sie.
            ziel = self.lenk_erfasst
            if (self.lenk_erfassung >= 1.0 and ziel is not None and ziel.lebt
                    and not getattr(ziel, "kaputt", False)):
                self._lenk_fest = ziel
            self.lenk_wunsch = True
        self._lenk_halte_zeit = 0.0
        self.lenk_erfasst, self.lenk_erfassung = None, 0.0

    def staub_gast(self, dt: float) -> None:
        """Beim Gast: was fliegt, zaehlt bis zur naechsten Meldung weiter."""
        super().staub_gast(dt)
        self.muendung_rest = max(0.0, self.muendung_rest - dt)
        for e in self.einschlaege:
            e[0] = max(0.0, e[0] - dt)
        # Lenkraketen fliegen bis zur naechsten Meldung geradeaus weiter (seit
        # 0.34.201 mit Tempo) - sonst stuenden sie 30-mal je Sekunde still.
        for f in self.lenk_flug:
            if f[4] > 0.0:
                f[0] += math.cos(math.radians(f[3])) * f[4] * dt
                f[1] += math.sin(math.radians(f[3])) * f[4] * dt

    def _kanone_fuehren(self, dt: float) -> None:
        """Der Kinnturm dreht zum Zeiger, hoechstens `bogen` Grad neben die Nase;
        ohne Fahrer zurueck nach vorn."""
        d = self.werte["kanone"]
        soll = self.winkel
        fuehrer = self.waffen_fuehrer
        ziel = getattr(fuehrer, "ziel", None) if fuehrer is not None else None
        if ziel is not None:
            weg = pygame.Vector2(ziel) - self.kanone_mitte()
            if weg.length_squared() > 64.0:
                rel = (math.degrees(math.atan2(weg.y, weg.x)) - self.winkel + 180.0) % 360.0 - 180.0
                soll = self.winkel + max(-d["bogen"], min(d["bogen"], rel))
        diff = (soll - self.kanone_winkel + 180.0) % 360.0 - 180.0
        schritt = d["dreh"] * dt
        self.kanone_winkel = (self.kanone_winkel + max(-schritt, min(schritt, diff)) + 180.0) % 360.0 - 180.0

    def kanone_mitte(self, pos=None) -> pygame.Vector2:
        pos = self.pos if pos is None else pos
        return pygame.Vector2(pos) + pygame.Vector2(self.werte["kanone_ort"]).rotate(self.winkel)

    def _nachladen(self, dt: float) -> None:
        """Der Gurt laedt leer ganz nach; Raketen und Lenkraketen einzeln, am
        Boden (stehend) schnell, in der Luft langsam."""
        w = self.werte
        u = self._uhr
        if self.gurt <= 0:
            u["gurt"] -= dt
            if u["gurt"] <= 0.0:
                self.gurt = int(w["kanone"]["magazin"])
        boden = not self.luft and self.geschw.length() < 5.0
        for name, zahl, uhr in (("raketen", "raketen", "rak_laden"), ("lenkraketen", "lenkraketen", "lenk_laden")):
            d = w[name]
            if getattr(self, zahl) >= d["magazin"]:
                u[uhr] = d["nachladen_luft"]
                continue
            u[uhr] = min(u[uhr], d["nachladen_boden"]) if boden else u[uhr]
            u[uhr] -= dt
            if u[uhr] <= 0.0:
                setattr(self, zahl, getattr(self, zahl) + 1)
                u[uhr] = d["nachladen_boden"] if boden else d["nachladen_luft"]

    def _schiessen_luft(self) -> None:
        w = self.werte
        u = self._uhr
        if self.feuer and self.gurt > 0 and u["kanone"] <= 0.0:
            u["kanone"] = w["kanone"]["takt"]
            self._granate()
        r = w["raketen"]
        if self.zweit and self.salve_rest <= 0 and self.raketen > 0 and u["raketen"] <= 0.0:
            u["raketen"] = r["takt"]
            self.salve_rest = min(int(r["salve"]), self.raketen)
            u["salve"] = 0.0
        if self.salve_rest > 0 and u["salve"] <= 0.0:
            u["salve"] = r["salve_takt"]
            self._rakete_ab()
        if self.lenk_wunsch and self.lenkraketen > 0 and u["lenk"] <= 0.0:
            u["lenk"] = w["lenkraketen"]["takt"]
            self._lenkrakete_ab()

    def _luft_auf(self) -> list:
        """[Hoehe, Luftziel] fuer einen Schuss (seit 0.34.196): zielt der
        Schuetze auf einen Heli in der Luft (luft.luft_zielen hat sein Ziel
        eingerastet), fliegt der Schuss zu dessen Hoehe; sonst zum Boden."""
        lz = getattr(self.waffen_fuehrer, "luft_ziel", None)
        if lz is not None and lz.lebt and lz.objekt is not self:
            return [float(lz.versatz), lz]
        return [0.0, None]

    def _zielweite(self, von, richtung: float, weite_min: float, weite_max: float) -> float:
        """So weit, wie der Zeiger in dieser Richtung liegt (projiziert)."""
        ziel = getattr(self.waffen_fuehrer, "ziel", None)
        if ziel is None:
            return weite_max * 0.6
        weg = pygame.Vector2(ziel) - von
        weit = weg.dot(pygame.Vector2(1, 0).rotate(richtung))
        return max(weite_min, min(weite_max, weit))

    def _granate(self) -> None:
        d = self.werte["kanone"]
        self.gurt -= 1
        if self.gurt <= 0:
            self._uhr["gurt"] = d["nachladen"]
        a = self.kanone_winkel
        m = self.kanone_mitte() + pygame.Vector2(d["lauf"], 0).rotate(a)
        weit = self._zielweite(m, a, 60.0, d["reichweite"])
        streu = d["streuung"] + d["streuung_je_px"] * weit
        p = m + pygame.Vector2(weit, 0).rotate(a) + pygame.Vector2(RND.gauss(0.0, streu * 0.5),
                                                                   RND.gauss(0.0, streu * 0.5))
        zeit = max(0.04, p.distance_to(m) / d["tempo"])
        self.einschlaege.append([zeit, zeit, p.x, p.y, 0] + self._luft_auf())
        self.muendung_rest = 0.05
        self.welt.klang(d["klang"], d["laut"], m, self.ebene)
        if hasattr(self.waffen_fuehrer, "zaehlen"):
            self.waffen_fuehrer.zaehlen("schuesse", 1.0, "heli_kanone")

    def _rakete_ab(self) -> None:
        r = self.werte["raketen"]
        self.salve_rest -= 1
        if self.raketen <= 0:
            self.salve_rest = 0
            return
        self.raketen -= 1
        seite = self._rohr
        self._rohr = 1 - self._rohr
        start = self.pos + pygame.Vector2(self.werte["raketen_ort"][seite]).rotate(self.winkel)
        richtung = self.winkel
        ziel = getattr(self.waffen_fuehrer, "ziel", None)
        if ziel is not None:
            weg = pygame.Vector2(ziel) - start
            if weg.length_squared() > 400.0:
                rel = (math.degrees(math.atan2(weg.y, weg.x)) - self.winkel + 180.0) % 360.0 - 180.0
                richtung += max(-r["bogen"], min(r["bogen"], rel))
        richtung += RND.uniform(-r["streuung"], r["streuung"])
        weit = self._zielweite(start, richtung, r["min_weite"], r["reichweite"])
        weit *= 1.0 + RND.uniform(-r["weite_streuung"], r["weite_streuung"])
        p = start + pygame.Vector2(weit, 0).rotate(richtung)
        zeit = max(0.08, weit / r["tempo"])
        self.einschlaege.append([zeit, zeit, p.x, p.y, 1] + self._luft_auf())
        self.welt.klang("rakete", 0.8, start, self.ebene)
        if hasattr(self.waffen_fuehrer, "zaehlen"):
            self.waffen_fuehrer.zaehlen("schuesse", 1.0, "heli_raketen")

    def lenk_ziel(self, punkt, fang=None):
        """Das Ziel einer Lenkrakete: ein fremdes Fahrzeug (oder ein Boss)
        hoechstens `fang` Pixel vom Zeiger, das naechste. Sonst None."""
        d = self.werte["lenkraketen"]
        if punkt is None or self.welt is None:
            return None
        punkt = pygame.Vector2(punkt)
        eigen = seite_von(self)
        beste, best_d = None, d["fang"] if fang is None else float(fang)
        for x in self.welt.wesen:
            if x is self or not x.lebt or getattr(x, "nur_bild", False):
                continue
            if getattr(x, "ist_fahrzeug", False):
                if x.kaputt or (eigen is not None and seite_von(x) == eigen):
                    continue
                ort = (pygame.Vector2(x.pos.x, x.pos.y - x.hoehe)
                       if getattr(x, "in_der_luft", False) else x.pos)
            elif getattr(x, "ist_boss", False):
                ort = x.pos
            else:
                continue
            ab = ort.distance_to(punkt)
            if ab <= best_d and x.pos.distance_to(self.pos) <= d["reichweite"]:
                beste, best_d = x, ab
        return beste

    def _lenkrakete_ab(self) -> None:
        d = self.werte["lenkraketen"]
        platz = self.LENK_REIHE[(int(d["magazin"]) - self.lenkraketen) % len(self.LENK_REIHE)]
        self.lenkraketen -= 1
        start = self.pos + pygame.Vector2(self.werte["lenk_ort"][platz]).rotate(self.winkel)
        punkt = getattr(self.waffen_fuehrer, "ziel", None)
        lz = getattr(self.waffen_fuehrer, "luft_ziel", None)
        fest = self._lenk_fest
        if fest is not None and fest.lebt and not getattr(fest, "kaputt", False):
            ziel = fest              # mit [F] gehalten erfasst (seit 0.34.201)
        elif lz is not None and lz.art == "fahrzeug" and lz.lebt and lz.objekt is not self:
            # Eingerastet auf einen Heli in der Luft (seit 0.34.196): sein Ziel
            # steht dann auf dem Vorhalt am Boden, nicht auf seinem Bild.
            ziel = lz.objekt
        else:
            ziel = self.lenk_ziel(punkt)
        zp = pygame.Vector2(punkt) if punkt is not None else start + self.vorn * 400.0
        self._lenk_kennung = self._lenk_kennung % 999 + 1
        # [.., 9 Kennung, 10 Alter] seit 0.34.201: Rauchfahne und Eindrehen.
        self.lenk_flug.append([start.x, start.y, float(self.hoehe), self.winkel, d["tempo"],
                               d["flugzeit"], ziel, zp.x, zp.y, self._lenk_kennung, 0.0])
        self.welt.klang("rakete", 1.0, start, self.ebene)
        if hasattr(self.waffen_fuehrer, "zaehlen"):
            self.waffen_fuehrer.zaehlen("schuesse", 1.0, "lenkrakete")

    def _flug_zaehlen(self, dt: float) -> None:
        """Granaten und Raketen im Flug: angekommen -> `treffer_neu`. Die
        Lenkraketen fliegen ihrem Ziel nach (die Hoehe sinkt mit der Strecke
        auf die des Ziels)."""
        for e in list(self.einschlaege):
            e[0] -= dt
            if e[0] <= 0.0:
                self.einschlaege.remove(e)
                flug = math.degrees(math.atan2(e[3] - self.pos.y, e[2] - self.pos.x))
                art = "kanone" if e[4] == 0 else "rakete"
                lz = e[6] if len(e) > 6 else None
                if lz is not None:
                    # Auf ein Luftziel: dort oben, wo der Schuss ankommt - trifft
                    # er es (wie eine Kugel: K.LUFT_ZIELEN treffer_extra), dann
                    # das Ziel, sonst platzt er in der Luft daneben.
                    nah = lz.lebt and lz.trifft(pygame.Vector2(e[2], e[3]), K.LUFT_ZIELEN["treffer_extra"])
                    self.treffer_neu.append([e[2], e[3], art + "_luft", flug, lz if nah else None, e[5]])
                    continue
                self.treffer_neu.append([e[2], e[3], art, flug, None])
        d = self.werte["lenkraketen"]
        for f in list(self.lenk_flug):
            ziel = f[6]
            if ziel is not None and (not ziel.lebt or getattr(ziel, "kaputt", False)):
                f[6] = ziel = None
            if ziel is not None:
                f[7], f[8] = ziel.pos.x, ziel.pos.y
            zh = float(getattr(ziel, "hoehe", 0.0)) if getattr(ziel, "in_der_luft", False) else 0.0
            # Erst faellt sie vom Traeger, dann zuendet der Motor und sie dreht
            # weich ein (seit 0.34.201, gewuenscht: "wie die Raketen vom Werfer
            # clean drehen").
            alter = f[10] = (f[10] if len(f) > 10 else 0.0) + dt
            motor = alter >= d["fall"]
            if motor:
                f[4] = min(d["tempo_max"], f[4] + d["beschl"] * dt)
            weg = pygame.Vector2(f[7] - f[0], f[8] - f[1])
            weit = weg.length()
            if weit > 0.5 and motor:
                soll = math.degrees(math.atan2(weg.y, weg.x))
                diff = (soll - f[3] + 180.0) % 360.0 - 180.0
                anteil = min(1.0, (alter - d["fall"]) / max(0.01, d["eindrehen"]))
                # Kurz vor dem Soll weicher, damit sie nicht um die Linie zittert.
                drehen = d["lenken"] * dt * anteil * min(1.0, 0.25 + abs(diff) / 30.0)
                f[3] = (f[3] + max(-drehen, min(drehen, diff)) + 180.0) % 360.0 - 180.0
            schritt = f[4] * dt
            f[0] += math.cos(math.radians(f[3])) * schritt
            f[1] += math.sin(math.radians(f[3])) * schritt
            f[2] += (zh - f[2]) * min(1.0, schritt / max(20.0, weit))
            f[5] -= dt
            if weit <= schritt + 10.0 or f[5] <= 0.0:
                self.lenk_flug.remove(f)
                ort = (f[7], f[8]) if weit <= schritt + 10.0 else (f[0], f[1])
                self.treffer_neu.append([ort[0], ort[1], "lenkrakete", f[3], ziel])
        if len(self.treffer_neu) > 64:          # ohne Gefecht (Tests) nicht endlos sammeln
            del self.treffer_neu[:-64]

    # ---- Zeichnen ---------------------------------------------------------
    def rumpf_zeichnen(self, renderer, ziel, mitte, dunkel=None) -> None:
        """Kinnkanone und Lenkraketen (unter dem Rumpf), dann der Rumpf - um
        `mitte` im Bild. Am Boden (zeichnen_unten) und in der Luft (luft.py)."""
        bilder = renderer.bilder
        teile = []
        if not self.kaputt:
            k = pygame.Vector2(self.werte["kanone_ort"]).rotate(self.winkel)
            teile.append(("kampfheli_kanone", self.kanone_winkel, k))
            voll = int(self.werte["lenkraketen"]["magazin"])
            weg = voll - max(0, min(voll, self.lenkraketen))
            for platz in self.LENK_REIHE[weg:]:
                teile.append(("kampfheli_lenkrakete", self.winkel,
                              pygame.Vector2(self.werte["lenk_ort"][platz]).rotate(self.winkel)))
        teile.append((self.bild, self.winkel, pygame.Vector2(0, 0)))
        if not self.kaputt and self.mit_schuetze:
            teile.append((self._schuetzen_bild(), self.winkel, pygame.Vector2(0, 0)))
        for name, winkel, versatz in teile:
            s = bilder.gedreht(name, winkel)
            if dunkel is not None:
                s = renderer.dunkel(s, dunkel)
            elif self.blitz > 0:
                s = s.copy()
                s.fill((140, 140, 140), special_flags=pygame.BLEND_RGB_ADD)
            ziel.blit(s, s.get_rect(center=(int(round(mitte.x + versatz.x)),
                                            int(round(mitte.y + versatz.y)))))

    def zeichnen_unten(self, renderer, ziel, p, dunkel=None) -> None:
        """Am Boden: Schatten und der ganze Hubschrauber. In der Luft zeichnet
        ihn luft.py ueber allem."""
        if self.hoch_oben:
            return
        sch = renderer.bilder.gedreht(self.schatten_bild, self.winkel)
        ziel.blit(sch, sch.get_rect(center=(int(p.x) + 3, int(p.y) + 4)))
        self.rumpf_zeichnen(renderer, ziel, pygame.Vector2(p), dunkel)

    def zeichnen_oben(self, renderer, ziel, p, dunkel=None) -> None:
        """Nichts: der Rotor kommt aus luft.py."""

    # ---- Anzeige ----------------------------------------------------------
    def munition_text(self) -> str:
        w = self.werte
        gurt = ("KANONE %d" % self.gurt if self.gurt > 0
                else "KANONE LÄDT %.1f" % max(0.0, self._uhr["gurt"]))
        return "%s  RAKETEN %d/%d  LENK %d/%d" % (gurt, self.raketen, w["raketen"]["magazin"],
                                                 self.lenkraketen, w["lenkraketen"]["magazin"])

    def info_text(self) -> str:
        """Fuer die INFO-Ansicht des Testmodus."""
        return "KANONE %d RAKETEN %d LENK %d IM FLUG %d" % (
            self.gurt, self.raketen, self.lenkraketen, len(self.einschlaege) + len(self.lenk_flug))

    # ---- Netz -------------------------------------------------------------
    def netz_extra(self):
        return [int(self.luft), int(self.hoehe), self.flugstufe, int(self.zu_tief > 0.0),
                int(round(self.kanone_winkel)), self.gurt, self.raketen, self.lenkraketen,
                [[round(e[0], 2), round(e[1], 2), int(e[2]), int(e[3]), int(e[4]),
                  int(e[5]) if len(e) > 5 else 0]
                 for e in self.einschlaege[-12:]],
                [[int(f[0]), int(f[1]), int(f[2]), int(f[3]), int(f[4]),
                  int(f[9]) if len(f) > 9 else 0] for f in self.lenk_flug[:4]],
                int(self.muendung_rest > 0.0),
                # Die Erfassung mit [F] (seit 0.34.201): Stand und Kennung des Ziels.
                round(self.lenk_erfassung, 2),
                int(getattr(self.lenk_erfasst, "kennung", 0) or 0) if self.lenk_erfasst is not None else 0]

    def netz_extra_setzen(self, wert) -> None:
        try:
            self.luft = bool(int(wert[0]))
            self.hoehe = max(0.0, min(300.0, float(wert[1])))
            self.flugstufe = max(0, min(9, int(wert[2])))
            self.zu_tief = 1.0 if int(wert[3]) else 0.0
            self.kanone_winkel = float(wert[4])
            self.gurt = max(0, min(999, int(wert[5])))
            self.raketen = max(0, min(99, int(wert[6])))
            self.lenkraketen = max(0, min(9, int(wert[7])))
            self.einschlaege = [[float(e[0]), max(0.01, float(e[1])), float(e[2]), float(e[3]), int(e[4]),
                                 max(0.0, min(300.0, float(e[5]))) if len(e) > 5 else 0.0]
                                for e in wert[8][:12]]
            self.lenk_flug = [[float(f[0]), float(f[1]), float(f[2]), float(f[3]),
                               float(f[4]) if len(f) > 4 else 0.0, 1.0, None, 0.0, 0.0,
                               int(f[5]) if len(f) > 5 else 0, 1.0]
                              for f in wert[9][:4]]
            if int(wert[10]):
                self.muendung_rest = 0.05
            self.lenk_erfassung = max(0.0, min(1.0, float(wert[11]))) if len(wert) > 11 else 0.0
            self._lenk_erfasst_kennung = int(wert[12]) if len(wert) > 12 else 0
        except (TypeError, ValueError, IndexError):
            self.einschlaege = []
            self.lenk_flug = []

    def zuruecksetzen(self) -> None:
        super().zuruecksetzen()
        w = self.werte
        self.bomben = 0
        self.kanone_winkel = self.winkel
        self.gurt = int(w["kanone"]["magazin"])
        self.raketen = int(w["raketen"]["magazin"])
        self.lenkraketen = int(w["lenkraketen"]["magazin"])
        self.einschlaege = []
        self.lenk_flug = []
        self.treffer_neu = []
        self.salve_rest = 0
        self.lenk_wunsch = False
        self.lenk_halten = False
        self._lenk_halte_zeit = 0.0
        self.lenk_erfasst, self.lenk_erfassung, self._lenk_fest = None, 0.0, None
        for k in self._uhr:
            self._uhr[k] = 0.0


class Jagdpanzer(Panzer):
    """Ein Panzer ohne Turm (seit 0.34.107): die Kanone sitzt fest im Bug und
    schwenkt nur ein paar Grad (K.JAGDPANZER "schwenk"); wer mehr will, muss
    die Wanne drehen. Dafuer reicht sie weit (1 400 statt 900 Pixel), und die
    Front ist die dickste im Spiel (K.JAGDPANZER "seiten"). Kein Bug-MG: die
    rechte Maustaste ist das Zielfernrohr. Der drehende Teil (Rohr samt
    Kommandant) schwenkt um die Mitte der Wanne."""

    art = "jagdpanzer"
    mg_waffe = None          # kein Bug-MG
    werte = K.JAGDPANZER
    aufbau_name = "jagdpanzer_rohr"

    def aufbau_bild_name(self) -> str:
        """Immer dasselbe Bild: die Luke ist zu, kein Fahrer und kein Skin."""
        return self.aufbau_name

    def _aufbau_fuehren(self, dt: float) -> None:
        """Das Rohr folgt dem Zeiger, aber nur im Schwenkbereich vor der Wanne."""
        k = self.fahrer
        ziel = getattr(k, "ziel", None) if k is not None else None
        soll = self.winkel
        if ziel is not None:
            d = pygame.Vector2(ziel) - self.aufbau_mitte()
            if d.length_squared() >= 16.0:
                bis = self.werte["schwenk"]
                rel = (math.degrees(math.atan2(d.y, d.x)) - self.winkel + 180.0) % 360.0 - 180.0
                soll = self.winkel + max(-bis, min(bis, rel))
        diff = (soll - self.aufbau + 180.0) % 360.0 - 180.0
        schritt = self.aufbau_dreh * dt
        self.aufbau = (self.aufbau + max(-schritt, min(schritt, diff)) + 180.0) % 360.0 - 180.0

    def _schiessen(self) -> None:
        if self.feuer and self.takt.get("kanone", 0.0) <= 0.0:
            self._kanone()

    def schussfeld_lage(self, ziel) -> str:
        """Wie die Kanone zu einem Punkt steht (seit 0.34.207, fuer die
        Anzeige des Schussfelds): "ausserhalb" - er liegt nicht im
        Schwenkbereich, die Wanne muss drehen; "richtet" - im Bereich, aber
        das Rohr ist noch unterwegs; "bereit" - das Rohr zeigt darauf."""
        d = pygame.Vector2(ziel) - self.aufbau_mitte()
        if d.length_squared() < 16.0:
            return "bereit"
        richtung = math.degrees(math.atan2(d.y, d.x))
        rel = (richtung - self.winkel + 180.0) % 360.0 - 180.0
        if abs(rel) > self.werte["schwenk"] + 0.5:
            return "ausserhalb"
        ab = (richtung - self.aufbau + 180.0) % 360.0 - 180.0
        if abs(ab) > self.werte["schussfeld"]["ausgerichtet"]:
            return "richtet"
        return "bereit"


class Flakwagen(Panzerwagen):
    """Ein Panzerwagen mit einem Flak-Vierling statt des MG-Rings (seit
    0.34.114, K.FLAKWAGEN). Nur Bots fahren ihn (`nur_bot`). Wer darin sitzt,
    rastet mit dem Zeiger auf Luftziele ein (`flak`, luft.py) - auch auf
    solche, die sonst niemand trifft: Abwuerfe am Schirm und Fallschirmjaeger.
    Die vier Rohre schiessen reihum; am Boden ist er ein schwaches MG."""

    art = "flakwagen"
    werte = K.FLAKWAGEN
    mg_waffe = None          # der Vierling wird nicht heiss (K.FAHRZEUG_WAFFEN hitze)
    aufbau_name = "flak_lafette"
    schatten_bild = "flakwagen_schatten"
    flak = True
    # Wo die vier Rohre sitzen (quer zur Lafette, Pixel).
    _ROHRE = (-12.2, 8.0, -8.0, 12.2)

    def _schiessen(self) -> None:
        """Ein Schuss: eine Granate aus dem naechsten der vier Rohre. Ihr
        Zeitzuender steht auf der Strecke bis zum Zeiger (K.FLAK)."""
        if not self.feuer or self.takt.get("flak_kanone", 0.0) > 0.0:
            return
        f = self.werte
        d = K.FAHRZEUG_WAFFEN["flak_kanone"]
        self.takt["flak_kanone"] = d["takt"]
        mitte = self.aufbau_mitte()
        rohr = self.__dict__.get("_rohr", 0)
        self._rohr = (rohr + 1) % len(self._ROHRE)
        quer = self._ROHRE[rohr]
        m = mitte + pygame.Vector2(f["ring_muendung"] - self.ruecklauf, quer).rotate(self.aufbau)
        a = self.aufbau + RND.uniform(-d["streuung"], d["streuung"])
        g = Flakgranate(m, a, d, self.ebene, self.fahrer, "flak_kanone", traeger=self)
        ziel = getattr(self.fahrer, "ziel", None)
        if ziel is not None:
            g.rest = max(80.0, min(d["reichweite"], m.distance_to(pygame.Vector2(ziel))))
        self.welt.dazu(g)
        self.welt.schussknall(m, self.aufbau, self.ebene, "flak_kanone", self.fahrer)
        # Die Leuchtspur (seit 0.34.123): Richtung, Strecke und Zielhoehe in
        # einer Zahl (effekte.flak_schuss).
        lz = getattr(self.fahrer, "luft_ziel", None)
        hoch = int(max(0.0, min(127.0, lz.versatz))) if lz is not None else 0
        code = int(round(a)) % 360 + 360 * (int(min(2047.0, g.rest)) + 2048 * hoch)
        self.welt.explosion(m, self.ebene, float(code), "flak_schuss", self.fahrer)
        if hasattr(self.fahrer, "zaehlen"):
            self.fahrer.zaehlen("schuesse", 1.0, "flak_kanone")
        self.ruecklauf = f["ring_ruecklauf"] * 2.0


class Flakpanzer(Panzer):
    """Der FLAKPANZER (seit 0.34.203, K.FLAKPANZER, art_flakpanzer.py): die
    Kettenwanne eines Panzers mit einem offenen Turm aus Panzerplatten,
    darin der Vierling des Flakwagens. Faehrt wie der Panzer, schiesst wie
    der Flakwagen (dieselben Granaten mit Zeitzuender, rastet auf Luftziele
    ein, `flak`) - haelt aber fast so viel aus wie ein Panzer. Kein Bug-MG."""

    art = "flakpanzer"
    werte = K.FLAKPANZER
    mg_waffe = None
    aufbau_name = "flakpanzer_turm"
    schatten_bild = "flakpanzer_schatten"
    flak = True
    _ROHRE = Flakwagen._ROHRE
    # Dieselbe Lafette, derselbe Schuss (Granate aus dem naechsten Rohr).
    _schiessen = Flakwagen._schiessen


class Schreiter(Panzer):
    """Der SCHREITER (seit 0.34.163): ein Mech wie die Exosuits aus
    Helldivers 1, gezeichnet im Stil des Panzers (art_mech.py).

    Er faehrt mit der Physik des Panzers - die Beine sind die Wanne, der
    Rumpf ist der Turm und dreht zum Zeiger. Linke Maustaste: das Zwillings-
    MG am linken Arm (die Rohre abwechselnd, es wird heiss). Rechte: eine
    Salve aus dem Raketenkasten am rechten Arm; die Raketen sind begrenzt und
    kommen langsam wieder (K.FAHRZEUG_WAFFEN "mech_raketen").

    Die Beine laufen mit dem Weg (`_ketten`): `ph_links` ist die Phase des
    Doppelschritts, `ph_rechts` die Schrittweite. Setzt ein Fuss auf, stampft
    es (`_stampfen`). Weil `_ketten` auch beim Gast laeuft (Schwer.staub_gast,
    aus dem gemeldeten Tempo), hoert und sieht er jeden Schritt selbst - uebers
    Netz geht dafuer nichts zusaetzlich, nur die Zahl der Raketen."""

    art = "schreiter"
    werte = K.SCHREITER
    aufbau_name = "schreiter_rumpf"
    mg_waffe = "mech_mg"
    # Seit 0.34.169 gibt es weitere Mechs (Unterklassen unten): wer nach
    # einem Mech fragt, fragt `ist_mech`, nicht die Art.
    ist_mech = True

    def __init__(self, pos, ebene: int = 0, winkel: float = 0.0,
                 nur_bild: bool = False) -> None:
        super().__init__(pos, ebene, winkel, nur_bild)
        self.raketen = int(K.FAHRZEUG_WAFFEN["mech_raketen"]["magazin"])
        self._raketen_laden = 0.0        # Sekunden, bis eine Rakete dazukommt
        self.salve_rest = 0              # so viele Raketen der Salve stehen noch aus
        self.salve_takt = 0.0
        self._rohr = 0                   # welches Rohr des Kastens als naechstes
        self._mg_lauf = 0                # welcher der beiden MG-Laeufe
        self._aufbau_alt = self.aufbau
        self.schritte = 0                # aufgesetzte Fuesse, gezaehlt (Tests, INFO)

    @property
    def massstab(self) -> float:
        """Entwurfspixel -> Spielpixel (wie art_mech.MG)."""
        return K.FAHRZEUG_BILD["groesse"] * self.werte["bild_faktor"]

    # ---- Die Beine ------------------------------------------------------
    def _ketten(self, dt: float) -> None:
        """Statt Ketten: die Phase des Doppelschritts laeuft mit dem Weg, und
        zwar so, dass der stehende Fuss am Boden bleibt - ein ganzer
        Doppelschritt ist vier halbe Schrittweiten lang. Dreht er auf der
        Stelle, tritt er dabei. Bleibt er stehen, setzt er den Fuss in der
        Luft noch ab, und die Schrittweite geht auf null (Fuesse beieinander)."""
        if self.kaputt or dt <= 0.0:
            return
        f = self.werte
        vx = self.geschw.dot(self.vorn)
        dreh = abs(self.gier) * f["ketten_abstand"]
        weg = vx + (dreh if vx >= 0.0 else -dreh)
        tempo = abs(weg)
        laeuft = tempo >= 2.0
        soll = (min(1.0, f["weite_min"] + (1.0 - f["weite_min"]) * tempo / f["hoechst"])
                if laeuft else 0.0)
        self.ph_rechts = naehern(self.ph_rechts, soll, f["weite_wechsel"] * dt)
        alt = self.ph_links
        if laeuft:
            zyklus = 4.0 * f["schritt"] * self.massstab * max(f["weite_min"], self.ph_rechts)
            neu = alt + weg * dt / zyklus
        elif alt in (0.0, 0.5):
            neu = alt
        else:
            # Stehen: weiter bis zum naechsten Punkt, an dem beide Fuesse stehen.
            neu = min(0.5 if alt < 0.5 else 1.0, alt + f["absetzen"] * dt)
        # Aufgesetzt wird an jeder halben Phase: vorwaerts bei 0 der linke Fuss
        # und bei 0,5 der rechte, rueckwaerts umgekehrt (art_mech.bein_lage).
        a, b = alt * 2.0, neu * 2.0
        if b > a:
            for m in range(int(math.floor(a)) + 1, int(math.floor(b)) + 1):
                self._stampfen(-1 if m % 2 == 0 else 1, 1.0)
        elif b < a:
            for m in range(int(math.ceil(a)) - 1, int(math.ceil(b)) - 1, -1):
                self._stampfen(1 if m % 2 == 0 else -1, -1.0)
        self.ph_links = neu % 1.0

    def fuss_ort(self, seite: int, richtung: float = 1.0) -> pygame.Vector2:
        """Wo der Fuss dieser Seite (-1 links, 1 rechts) gerade aufsetzt."""
        f = self.werte
        vorn = self.vorn
        quer = pygame.Vector2(-vorn.y, vorn.x)
        m = self.massstab
        vor = richtung * f["schritt"] * max(0.15, self.ph_rechts) * m
        return self.pos + vorn * vor + quer * (seite * f["bein_y"] * m)

    @beidseitig
    def _stampfen(self, seite: int, richtung: float) -> None:
        """Ein Fuss setzt auf: Klang, Staub, Fussabdruck und ein Schlag auf die
        Kamera - je weiter der Schritt, desto schwerer. In der Furt spritzt es,
        statt zu stauben."""
        w = self.welt
        if w is None:
            return
        f = self.werte
        self.schritte += 1
        p = self.fuss_ort(seite, richtung)
        schwer = 0.5 + 0.5 * self.ph_rechts
        w.klang("mech_schritt", f["stampf_laut"] * (0.55 + 0.45 * schwer), p, self.ebene)
        w.ruckeln(f["stampf_ruckeln"] * schwer, "schritt", p, self.ebene, self.fahrer)
        from . import effekte
        from .entities import wolke
        if w.seicht(p, self.ebene):
            effekte.spritzer(w, effekte.random, p.x, p.y, self.ebene, 24.0, 14, 90.0)
            return
        wolke(w, p, int(f["stampf_staub"] * schwer) + 2, 55.0, 0.7, K.C_SAND_KORN,
              self.ebene, 2, "bodenstaub")
        abdruck = self._abdruck()
        w.ebene(self.ebene).dekal(abdruck, p.x - abdruck.get_width() / 2.0,
                                  p.y - abdruck.get_height() / 2.0)

    def _abdruck(self):
        """Das Bild des Fussabdrucks (je Mech eigen, seit 0.34.169)."""
        from .art_mech import fussabdruck
        return fussabdruck(self.winkel)

    def _spuren(self) -> None:
        """Keine Kettenspuren - die Fuesse hinterlassen Abdruecke (_stampfen)."""

    # ---- Die Waffen -----------------------------------------------------
    def schritt(self, dt: float) -> None:
        super().schritt(dt)
        if self.nur_bild or self.welt is None or self.kaputt:
            return
        self._raketen_nachladen(dt)
        if self.salve_rest > 0:
            if self.fahrer is None or self.emp_rest > 0.0:
                self.salve_rest = 0
                return
            self.salve_takt -= dt
            if self.salve_takt <= 0.0:
                self._rakete()

    def _raketen_nachladen(self, dt: float) -> None:
        d = K.FAHRZEUG_WAFFEN["mech_raketen"]
        if self.raketen >= d["magazin"]:
            self._raketen_laden = d["nachladen"]
            return
        self._raketen_laden -= dt
        if self._raketen_laden <= 0.0:
            self.raketen += 1
            self._raketen_laden = d["nachladen"]

    def _richtung_zum_zeiger(self, von, schwenk: float) -> float:
        """Zum Zeiger des Fahrers, aber nur so weit neben der Rumpfrichtung -
        die Arme sitzen seitlich; geradeaus flogen die Kugeln am Zeiger vorbei."""
        ziel = getattr(self.fahrer, "ziel", None)
        if ziel is None:
            return self.aufbau
        d = pygame.Vector2(ziel) - von
        if d.length_squared() < 60.0 * 60.0:
            return self.aufbau
        rel = (math.degrees(math.atan2(d.y, d.x)) - self.aufbau + 180.0) % 360.0 - 180.0
        return self.aufbau + max(-schwenk, min(schwenk, rel))

    def _schiessen(self) -> None:
        f = self.werte
        if self.feuer and self.takt.get("mech_mg", 0.0) <= 0.0:
            lauf = f["mg_muendung"][self._mg_lauf]
            self._mg_lauf = (self._mg_lauf + 1) % len(f["mg_muendung"])
            m = self.aufbau_mitte() + pygame.Vector2(lauf).rotate(self.aufbau)
            richtung = self._richtung_zum_zeiger(m, f["mg_schwenk"])
            self._mg("mech_mg", m, richtung, m - pygame.Vector2(16, 0).rotate(self.aufbau))
            self.ruecklauf = f["ruecklauf"]
        d = K.FAHRZEUG_WAFFEN["mech_raketen"]
        if (self.zweit and self.salve_rest <= 0 and self.raketen > 0
                and self.takt.get("mech_raketen", 0.0) <= 0.0):
            self.takt["mech_raketen"] = d["takt"]
            self.salve_rest = min(int(d["salve"]), self.raketen)
            self.salve_takt = 0.0

    def _rakete(self) -> None:
        """Eine Rakete der Salve aus dem naechsten Rohr. Sie startet erst am
        Rand des eigenen Fussabdrucks - sonst traefe sie den eigenen Mech."""
        f = self.werte
        d = K.FAHRZEUG_WAFFEN["mech_raketen"]
        self.salve_rest -= 1
        self.salve_takt = d["salve_takt"]
        if self.raketen <= 0:
            self.salve_rest = 0
            return
        self.raketen -= 1
        rohr = f["raketen_rohre"][self._rohr]
        self._rohr = (self._rohr + 1) % len(f["raketen_rohre"])
        m = self.aufbau_mitte() + pygame.Vector2(rohr).rotate(self.aufbau)
        richtung = (self._richtung_zum_zeiger(m, f["raketen_schwenk"])
                    + RND.uniform(-d["streuung"], d["streuung"]))
        hin = pygame.Vector2(1, 0).rotate(richtung)
        start = pygame.Vector2(m)
        for _ in range(20):
            if not self.beruehrt(start, 6.0):
                break
            start += hin * 3.0
        from .entities import Rakete
        self.welt.dazu(Rakete(start, richtung, d, self.ebene, self.fahrer, None, "mech_raketen"))
        self.welt.raketenstart(m, richtung, self.ebene, self.fahrer, None)
        if hasattr(self.fahrer, "zaehlen"):
            self.fahrer.zaehlen("schuesse", 1.0, "mech_raketen")

    # ---- Zeichnen -------------------------------------------------------
    def _wanne_flaeche(self, bilder):
        if self.kaputt:
            return bilder.gedreht(self.bild, self.winkel)
        from .art_mech import beine_bild
        return beine_bild(bilder, self.winkel, self.ph_links, self.ph_rechts)

    def _wiegen(self) -> pygame.Vector2:
        """Das Gewicht liegt auf dem stehenden Bein: der Rumpf wiegt im Gang
        ein wenig zu ihm hin (links in der ersten Haelfte des Doppelschritts)."""
        quer = pygame.Vector2(-self.vorn.y, self.vorn.x)
        return quer * (-self.werte["wiegen"] * self.ph_rechts
                       * math.sin(2.0 * math.pi * self.ph_links))

    def zeichnen_oben(self, renderer, ziel, p, dunkel=None) -> None:
        """Wie beim Panzer, dazu der Schatten des Rumpfs auf den Beinen (der
        Rumpf steht hoeher - so liest man die Beine als darunter) und das
        Wiegen im Gang."""
        if self.kaputt:
            return
        from .art_fahrzeuge import aufbau_bild
        from .art_mech import rumpf_schatten
        hx, hy = self._mitte_bild(p)
        wiegen = self._wiegen()
        hx, hy = hx + round(wiegen.x), hy + round(wiegen.y)
        name = self.aufbau_bild_name()
        sch = rumpf_schatten(renderer.bilder, name, self.aufbau)
        ziel.blit(sch, sch.get_rect(center=(hx + 1, hy + 2)))
        s = aufbau_bild(renderer.bilder, name, self.aufbau, self.ruecklauf)
        if dunkel is not None:
            s = renderer.dunkel(s, dunkel)
        elif self.blitz > 0:
            s = s.copy()
            s.fill((140, 140, 140), special_flags=pygame.BLEND_RGB_ADD)
        ziel.blit(s, s.get_rect(center=(hx, hy)))

    # ---- Anzeige und Bots (seit 0.34.169 je Mech) -------------------------
    def steuer_hilfe(self) -> str:
        return "[MAUS L] ZWILLINGS-MG  [MAUS R] RAKETEN"

    def munition_text(self):
        """(Text, bereit?) unter dem Mech, fuer den, der ihn steuert."""
        voll = K.FAHRZEUG_WAFFEN["mech_raketen"]["magazin"]
        return "RAKETEN %d/%d" % (self.raketen, voll), self.raketen > 0

    def info_text(self) -> str:
        """Fuer die INFO-Ansicht des Testmodus."""
        return "RAKETEN %d" % self.raketen

    def bot_waffen(self, hirn, z, mitte, dist: float, fehl: float, ein: dict) -> None:
        """Wie ein Bot die Waffen bedient (bots.BotHirn._fahrzeug_feuern):
        das MG, wenn der Rumpf auf ihn zeigt; Raketen auf Fahrzeuge und auf
        mittlere Entfernung, nicht auf den, der schon an ihm klebt."""
        if z is None:
            return
        f = K.BOTS["fahren"]
        welt = self.welt
        mg = K.FAHRZEUG_WAFFEN["mech_mg"]
        frei = welt.sicht_frei(mitte, z.pos, self.ebene)
        ein["feuert"] = fehl <= f["mg_winkel"] and dist <= mg["reichweite"] and frei
        r = K.FAHRZEUG_WAFFEN["mech_raketen"]
        ein["zielt"] = (frei and self.raketen > 0 and fehl <= self.werte["raketen_schwenk"]
                        and r["radius"] * 3.0 <= dist <= r["reichweite"] * 0.8
                        and (getattr(z, "ist_fahrzeug", False) or dist >= 260.0))

    # ---- Netz -----------------------------------------------------------
    def netz_extra(self):
        """Wie viele Raketen noch im Kasten sind (fuer die Anzeige beim Gast)."""
        return int(self.raketen)

    def netz_extra_setzen(self, wert) -> None:
        try:
            self.raketen = max(0, min(99, int(wert)))
        except (TypeError, ValueError):
            pass

    def zuruecksetzen(self) -> None:
        super().zuruecksetzen()
        self.raketen = int(K.FAHRZEUG_WAFFEN["mech_raketen"]["magazin"])
        self._raketen_laden = 0.0
        self.salve_rest = 0
        self.ph_links = self.ph_rechts = 0.0
        self._aufbau_alt = self.aufbau


class _MechMagazin:
    """Ein Magazin, das sich leer von selbst nachlaedt (Arme der Mechs)."""

    def __init__(self, waffe: str) -> None:
        self.waffe = waffe
        self.voll = int(K.FAHRZEUG_WAFFEN[waffe]["magazin"])
        self.rest = self.voll
        self.laden = 0.0

    def schritt(self, dt: float) -> None:
        if self.rest <= 0:
            self.laden -= dt
            if self.laden <= 0.0:
                self.rest = self.voll

    def nehmen(self) -> bool:
        if self.rest <= 0:
            return False
        self.rest -= 1
        if self.rest <= 0:
            self.laden = float(K.FAHRZEUG_WAFFEN[self.waffe]["nachladen"])
        return True

    def text(self) -> str:
        return ("%d" % self.rest) if self.rest > 0 else "LÄDT %.1f" % max(0.0, self.laden)


class _WeitererMech(Schreiter):
    """Gemeinsames der weiteren Mechs (seit 0.34.169, art_mechs.py): eigene
    Beine, eigener Rumpf, eigener Fussabdruck; keine Raketen."""

    mg_waffe = None

    def _wanne_flaeche(self, bilder):
        if self.kaputt:
            return bilder.gedreht(self.bild, self.winkel)
        from .art_mechs import beine_bild
        return beine_bild(bilder, self.art, self.winkel, self.ph_links, self.ph_rechts)

    def _abdruck(self):
        from .art_mechs import fussabdruck
        return fussabdruck(self.art, self.winkel)

    def schritt(self, dt: float) -> None:
        Panzer.schritt(self, dt)
        if self.nur_bild or self.welt is None or self.kaputt:
            return
        for m in self._magazine():
            m.schritt(dt)

    def _magazine(self) -> tuple:
        return ()

    def _muendung(self, rohr) -> pygame.Vector2:
        return self.aufbau_mitte() + pygame.Vector2(rohr).rotate(self.aufbau)

    def _granate(self, waffe: str, rohr, schwenk: float, klasse=None) -> None:
        """Eine Granate aus diesem Rohr, zum Zeiger (hoechstens `schwenk`)."""
        d = K.FAHRZEUG_WAFFEN[waffe]
        m = self._muendung(rohr)
        richtung = self._richtung_zum_zeiger(m, schwenk) + RND.uniform(-d["streuung"], d["streuung"])
        start = pygame.Vector2(m)
        hin = pygame.Vector2(1, 0).rotate(richtung)
        for _ in range(20):
            if not self.beruehrt(start, 4.0):
                break
            start += hin * 3.0
        g = (klasse or Panzergranate)(start, richtung, d, self.ebene, self.fahrer, waffe, traeger=self)
        self.welt.dazu(g)
        self.welt.schussknall(m, richtung, self.ebene, waffe, self.fahrer)
        if hasattr(self.fahrer, "zaehlen"):
            self.fahrer.zaehlen("schuesse", 1.0, waffe)
        return g

    def netz_extra(self):
        """Je Magazin der Rest (0 bis 999), zu einer Zahl.

        Bis 0.34.234 hoechstens 99: der Gast las beim Glutstampfer 99 statt
        200."""
        wert = 0
        for m in self._magazine():
            wert = wert * 1000 + max(0, min(999, m.rest))
        return wert

    def netz_extra_setzen(self, wert) -> None:
        try:
            wert = int(wert)
        except (TypeError, ValueError):
            return
        for m in reversed(self._magazine()):
            m.rest = wert % 1000
            wert //= 1000

    def zuruecksetzen(self) -> None:
        super().zuruecksetzen()
        for m in self._magazine():
            m.rest = m.voll
            m.laden = 0.0

    def info_text(self) -> str:
        return self.munition_text()[0]


class Brecher(_WeitererMech):
    """Der BRECHER (seit 0.34.169): zwei Maschinenkanonen - links auf LMB,
    rechts auf RMB, je ein Magazin, das sich leer selbst nachlaedt. Die
    Granaten zuenden klein am Ziel und knacken Panzerung an."""

    art = "brecher"
    werte = K.BRECHER
    aufbau_name = "brecher_rumpf"

    def __init__(self, pos, ebene: int = 0, winkel: float = 0.0,
                 nur_bild: bool = False) -> None:
        super().__init__(pos, ebene, winkel, nur_bild)
        self.links = _MechMagazin("mech_maschinenkanone")
        self.rechts = _MechMagazin("mech_maschinenkanone")

    def _magazine(self) -> tuple:
        return (self.links, self.rechts)

    def _schiessen(self) -> None:
        f = self.werte
        d = K.FAHRZEUG_WAFFEN["mech_maschinenkanone"]
        for knopf, mag, rohr, takt in ((self.feuer, self.links, f["kanonen_muendung"][0], "links"),
                                       (self.zweit, self.rechts, f["kanonen_muendung"][1], "rechts")):
            if not knopf or self.takt.get(takt, 0.0) > 0.0 or not mag.nehmen():
                continue
            self.takt[takt] = d["takt"]
            self._granate("mech_maschinenkanone", rohr, f["kanonen_schwenk"])
            self.ruecklauf = f["ruecklauf"]

    def steuer_hilfe(self) -> str:
        return "[MAUS L] KANONE LINKS  [MAUS R] KANONE RECHTS"

    def munition_text(self):
        return ("KANONEN %s | %s" % (self.links.text(), self.rechts.text()),
                self.links.rest > 0 or self.rechts.rest > 0)

    def bot_waffen(self, hirn, z, mitte, dist: float, fehl: float, ein: dict) -> None:
        """Beide Kanonen, wenn der Rumpf auf ihn zeigt und er in Reichweite
        ist - die Granaten zuenden klein, nah dran reicht."""
        if z is None:
            return
        d = K.FAHRZEUG_WAFFEN["mech_maschinenkanone"]
        treffer = getattr(z, "radius", 9.0) + d["radius"] * 0.6
        vorbei = dist * math.sin(math.radians(min(fehl, 89.0)))
        frei = self.welt.sicht_frei(mitte, z.pos, self.ebene)
        schiesst = frei and vorbei <= treffer and d["radius"] * 1.5 <= dist <= d["reichweite"]
        ein["feuert"] = schiesst
        ein["zielt"] = schiesst


class Glutstampfer(_WeitererMech):
    """Der GLUTSTAMPFER (seit 0.34.169): links der Flammenwerfer (LMB, ein
    Tank, der sich leer nachfuellt), rechts die Panzerkanone (RMB, ein
    Vollgeschoss wie die Jagdkanone, nur kuerzer und schneller geladen)."""

    art = "glutstampfer"
    werte = K.GLUTSTAMPFER
    aufbau_name = "glutstampfer_rumpf"

    def __init__(self, pos, ebene: int = 0, winkel: float = 0.0,
                 nur_bild: bool = False) -> None:
        super().__init__(pos, ebene, winkel, nur_bild)
        self.tank = _MechMagazin("mech_flamme")
        self._streifen = 0.0

    def _magazine(self) -> tuple:
        return (self.tank,)

    def _schiessen(self) -> None:
        f = self.werte
        if self.feuer and self.takt.get("mech_flamme", 0.0) <= 0.0 and self.tank.nehmen():
            self._flamme()
        d = K.FAHRZEUG_WAFFEN["mech_panzerkanone"]
        if self.zweit and self.takt.get("mech_panzerkanone", 0.0) <= 0.0:
            self.takt["mech_panzerkanone"] = d["takt"]
            self._granate("mech_panzerkanone", f["kanone_muendung"], f["kanone_schwenk"])
            self.ruecklauf = f["ruecklauf"]
            self.welt.ruckeln(d["kamera"], "schuss", self.pos, self.ebene, self.fahrer)

    def _flamme(self) -> None:
        """Ein Zug Feuer (wie entities.Kaempfer._flammen): Schaden im Kegel,
        brennende Streifen, der Strom selbst ueber den Schussknall - so sieht
        ihn auch der Gast."""
        from .entities import Brandflaeche
        d = K.FAHRZEUG_WAFFEN["mech_flamme"]
        f = self.werte
        w = self.welt
        self.takt["mech_flamme"] = d["takt"]
        m = self._muendung(f["flamme_muendung"])
        richtung = self._richtung_zum_zeiger(m, f["flamme_schwenk"])
        hin = pygame.Vector2(1, 0).rotate(richtung)
        reich = d["reichweite"]
        ende = w.strahl(m, hin, reich, self.ebene)
        # Ein Schild, das zur Duese schaut, haelt den Strom (seit 0.34.213).
        ende = m + hin * w.schild_im_weg(m, hin, m.distance_to(ende), self.ebene)[0]
        from . import zerstoerung
        zerstoerung.waermen(w, ende + hin * 6.0, self.ebene, d["takt"] * 2.0, 10.0)
        for ziel in list(w.nahe(m + hin * reich * 0.5, reich * 0.6, self.ebene)):
            if ziel is self or ziel is self.fahrer or not ziel.lebt or not getattr(ziel, "trefferbar", True):
                continue
            ab = ziel.pos - m
            weit = ab.length()
            if weit > reich + getattr(ziel, "radius", 8.0) or weit < 1.0:
                continue
            if abs((math.degrees(math.atan2(ab.y, ab.x)) - richtung + 180.0) % 360.0 - 180.0) > d["winkel"]:
                continue
            if not w.sicht_frei(m, ziel.pos, self.ebene):
                continue
            if w.hinter_schild(m, ziel):
                continue
            lebte = ziel.lebt
            schaden_an(ziel, d["schaden"], None, self.fahrer, "feuer", m, strahl=True)
            abschuss_buchen(self.fahrer, ziel, "mech_flamme", lebte)
        self._streifen -= d["takt"]
        if self._streifen <= 0.0:
            self._streifen = d["streifen_takt"]
            ort = m.lerp(ende, RND.uniform(d["streifen_ab"], 1.0))
            w.feuer.append(Brandflaeche(ort, self.ebene, radius=d["streifen_radius"],
                                        dauer=d["streifen_dauer"], von=self.fahrer))
            if hasattr(self.fahrer, "zaehlen"):
                self.fahrer.zaehlen("schuesse", 1.0, "mech_flamme")
        for r in w.rauch:
            if r.ebene == self.ebene and r.pos.distance_to(ende) < r.radius:
                r.alter = max(r.alter, r.dauer - K.RAUCH["abbau"] * d["rauch_fressen"])
        w.schussknall(m, richtung, self.ebene, "mech_flamme", self.fahrer)

    def steuer_hilfe(self) -> str:
        return "[MAUS L] FLAMMENWERFER  [MAUS R] PANZERKANONE"

    def munition_text(self):
        rest = self.takt.get("mech_panzerkanone", 0.0)
        kanone = "BEREIT" if rest <= 0.0 else "%.1f" % rest
        return "TANK %s  KANONE %s" % (self.tank.text(), kanone), self.tank.rest > 0 or rest <= 0.0

    def bot_waffen(self, hirn, z, mitte, dist: float, fehl: float, ein: dict) -> None:
        """Nah die Flamme, auf Fahrzeuge und auf Weite die Kanone."""
        if z is None:
            return
        frei = self.welt.sicht_frei(mitte, z.pos, self.ebene)
        flamme = K.FAHRZEUG_WAFFEN["mech_flamme"]
        ein["feuert"] = frei and dist <= flamme["reichweite"] * 0.9 and fehl <= flamme["winkel"] * 0.7
        treffer = getattr(z, "radius", 9.0) + 5.0
        vorbei = dist * math.sin(math.radians(min(fehl, 89.0)))
        ein["zielt"] = (frei and vorbei <= treffer and dist <= K.FAHRZEUG_WAFFEN["mech_panzerkanone"]["reichweite"]
                        and (getattr(z, "ist_fahrzeug", False) or getattr(z, "im_fahrzeug", False)
                             or dist > flamme["reichweite"]))


class Bollwerk(_WeitererMech):
    """Das BOLLWERK (seit 0.34.169): rechts der Flak-Zwilling (LMB, Granaten
    mit Zeitzuender wie die Flak - gegen Flieger und Gruppen), links der
    Schild: RMB halten faehrt ihn vor den Rumpf. Oben haelt er von vorn den
    groessten Teil jedes Treffers ab, dafuer laeuft der Mech langsam. Unten
    deckt er die linke Flanke."""

    art = "bollwerk"
    werte = K.BOLLWERK
    aufbau_name = "bollwerk_rumpf"
    flak = False                 # kein Flakwagen (der zielt anders)

    def __init__(self, pos, ebene: int = 0, winkel: float = 0.0,
                 nur_bild: bool = False) -> None:
        super().__init__(pos, ebene, winkel, nur_bild)
        self.flak_mag = _MechMagazin("mech_flak")
        self.schild_stand = 0.0      # 0 an der Flanke, 1 vor dem Rumpf
        self._rohr = 0

    def _magazine(self) -> tuple:
        return (self.flak_mag,)

    @property
    def schild_oben(self) -> bool:
        return self.schild_stand >= 0.95

    def schritt(self, dt: float) -> None:
        if not self.kaputt and not self.nur_bild:
            f = self.werte
            soll = 1.0 if (self.zweit and self.fahrer is not None) else 0.0
            # Beim Gast kommt `zweit` nicht an; dort gilt der gemeldete Stand.
            if self.welt is not None and not getattr(self, "_gast_stand", False):
                self.schild_stand = naehern(self.schild_stand, soll, dt / f["schild_zeit"])
        super().schritt(dt)
        if self.schild_stand > 0.0 and not self.kaputt:
            # Mit dem Schild vorn schreitet er langsam (`schild_tempo`).
            f = self.werte
            grenze = f["hoechst"] * (1.0 - (1.0 - f["schild_tempo"]) * self.schild_stand)
            if self.geschw.length_squared() > grenze * grenze:
                self.geschw.scale_to_length(grenze)

    def _schiessen(self) -> None:
        f = self.werte
        d = K.FAHRZEUG_WAFFEN["mech_flak"]
        if not self.feuer or self.takt.get("mech_flak", 0.0) > 0.0 or not self.flak_mag.nehmen():
            return
        self.takt["mech_flak"] = d["takt"]
        rohr = f["flak_muendung"][self._rohr]
        self._rohr = (self._rohr + 1) % len(f["flak_muendung"])
        schwenk = f["flak_schwenk"] * (0.5 if self.schild_oben else 1.0)
        g = self._granate("mech_flak", rohr, schwenk, Flakgranate)
        m = self._muendung(rohr)
        ziel = getattr(self.fahrer, "ziel", None)
        if ziel is not None:
            g.rest = max(80.0, min(d["reichweite"], m.distance_to(pygame.Vector2(ziel))))
        # Die Leuchtspur wie beim Flakwagen (effekte.flak_schuss).
        a = math.degrees(math.atan2(g.tempo.y, g.tempo.x))
        lz = getattr(self.fahrer, "luft_ziel", None)
        hoch = int(max(0.0, min(127.0, lz.versatz))) if lz is not None else 0
        code = int(round(a)) % 360 + 360 * (int(min(2047.0, g.rest)) + 2048 * hoch)
        self.welt.explosion(pygame.Vector2(m), self.ebene, float(code), "flak_schuss", self.fahrer)
        self.ruecklauf = f["ruecklauf"]

    def schaden(self, menge, schub=None, von=None, kugel: bool = False,
                art=None, herkunft=None) -> None:
        """Der Schild haelt ab, was aus seiner Richtung kommt (seit 0.34.169)."""
        if herkunft is not None and not self.kaputt and self.schild_stand > 0.0:
            f = self.werte
            ab = pygame.Vector2(herkunft) - self.pos
            if ab.length_squared() > 1.0:
                rel = (math.degrees(math.atan2(ab.y, ab.x)) - self.aufbau + 180.0) % 360.0 - 180.0
                oben = self.schild_stand
                if oben >= 0.5 and abs(rel) <= f["schild_bogen"]:
                    menge = float(menge) * (1.0 - f["schild_halt"])
                    self._schild_funken(herkunft)
                elif oben < 0.5 and abs(rel + 90.0) <= f["schild_seite"]:
                    menge = float(menge) * (1.0 - f["schild_halt"] * 0.7)
                    self._schild_funken(herkunft)
        super().schaden(menge, schub, von, kugel, art, herkunft)

    def _schild_funken(self, herkunft) -> None:
        if self.welt is None:
            return
        from .entities import wolke
        hin = pygame.Vector2(herkunft) - self.pos
        if hin.length_squared() < 1.0:
            return
        hin = hin.normalize()
        ort = self.pos + hin * (self.werte["halb"] * 0.9)
        wolke(self.welt, ort, 5, 150, 0.2, (255, 220, 160), self.ebene, 1, "funke", 70,
              math.degrees(math.atan2(hin.y, hin.x)))

    def zeichnen_oben(self, renderer, ziel, p, dunkel=None) -> None:
        super().zeichnen_oben(renderer, ziel, p, dunkel)
        if self.kaputt:
            return
        from .art_mechs import schild_bild
        hx, hy = self._mitte_bild(p)
        wiegen = self._wiegen()
        s, versatz = schild_bild(renderer.bilder, self.aufbau, self.schild_stand)
        if dunkel is not None:
            s = renderer.dunkel(s, dunkel)
        mitte = (hx + round(wiegen.x + versatz.x), hy + round(wiegen.y + versatz.y))
        sch = pygame.mask.from_surface(s, 30).to_surface(setcolor=(0, 0, 0, 60), unsetcolor=(0, 0, 0, 0))
        ziel.blit(sch, sch.get_rect(center=(mitte[0] + 1, mitte[1] + 2)))
        ziel.blit(s, s.get_rect(center=mitte))

    def steuer_hilfe(self) -> str:
        return "[MAUS L] FLAK-ZWILLING  [MAUS R HALTEN] SCHILD"

    def munition_text(self):
        schild = "OBEN" if self.schild_oben else ("FÄHRT" if self.schild_stand > 0.05 else "UNTEN")
        return "FLAK %s  SCHILD %s" % (self.flak_mag.text(), schild), self.flak_mag.rest > 0

    def bot_waffen(self, hirn, z, mitte, dist: float, fehl: float, ein: dict) -> None:
        """Flak, wenn der Rumpf auf ihn zeigt; den Schild hoch, wenn er auf
        mittlere Weite ist und frei schiessen kann (dann schiesst er zurueck)."""
        if z is None:
            ein["zielt"] = False
            return
        d = K.FAHRZEUG_WAFFEN["mech_flak"]
        frei = self.welt.sicht_frei(mitte, z.pos, self.ebene)
        ein["feuert"] = frei and fehl <= K.BOTS["fahren"]["mg_winkel"] and dist <= d["reichweite"]
        ein["zielt"] = frei and 220.0 <= dist <= d["reichweite"]

    def netz_extra(self):
        """Flak-Rest und Schildstand (in Zehnteln) in einer Zahl."""
        return max(0, min(99, self.flak_mag.rest)) * 100 + int(round(self.schild_stand * 10))

    def netz_extra_setzen(self, wert) -> None:
        try:
            wert = int(wert)
        except (TypeError, ValueError):
            return
        self.flak_mag.rest = (wert // 100) % 100
        self.schild_stand = max(0.0, min(1.0, (wert % 100) / 10.0))
        self._gast_stand = True

    def zuruecksetzen(self) -> None:
        super().zuruecksetzen()
        self.schild_stand = 0.0


# Welche Art zu welcher Klasse und zu welchem Buchstaben in der Karte.
ARTEN = {"buggy": Buggy, "panzer": Panzer, "panzerwagen": Panzerwagen,
         "krad": Krad, "jagdpanzer": Jagdpanzer, "trosswagen": Trosswagen,
         "spulenwagen": Spulenwagen, "funkwagen": Funkwagen,
         "werfer": Werfer, "tragschrauber": Tragschrauber, "kampfheli": Kampfheli, "flakwagen": Flakwagen, "flakpanzer": Flakpanzer,
         "schreiter": Schreiter, "brecher": Brecher, "glutstampfer": Glutstampfer,
         "bollwerk": Bollwerk}


def marken() -> list:
    """(Buchstabe, Art) fuer jede Fahrzeugart, die eine Karte setzen kann."""
    return [(ARTEN[a].werte["marke"], a) for a in ("buggy", "panzer", "panzerwagen")]


def neu(art: str, pos, ebene: int = 0, winkel: float = 0.0, nur_bild: bool = False):
    """Ein Fahrzeug dieser Art. Unbekannt heisst Buggy - eine Meldung aus
    dem Netz soll nichts kaputt machen koennen."""
    return ARTEN.get(art, Buggy)(pygame.Vector2(pos), ebene, winkel, nur_bild)
