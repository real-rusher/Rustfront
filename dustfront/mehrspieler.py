"""
DUSTFRONT - Gefecht im LAN
==========================

Mehrspieler im LAN, in sechs Spielarten. **Dieser Zweig wird nicht mehr
weiterentwickelt** - er war ein Test und ist als solcher fertiggestellt.
Der Hauptzweig geht ohne Mehrspieler weiter, siehe docs/KARTE.md und
docs/MEHRSPIELER.md.

    pvp     Jeder gegen jeden. Endet nach Zeit oder nach Abschuessen,
            der Gastgeber waehlt.
    pve     Alle zusammen gegen Wellen. Endet, wenn alle am Boden liegen.
            Wer faellt, liegt am Boden und kann aufgeholfen bekommen;
            nach jeder Welle steht ohnehin wieder jeder.
    pvpve   Wellen, und dabei jeder gegen jeden. Endet wie pvp.
    team    Zwei Mannschaften, Abschuesse zaehlen fuer die Mannschaft.
            Endet nach Zeit oder nach Teamabschuessen.
    versus  Zwei Mannschaften, ein Leben je Runde. Wer faellt, liegt am
            Boden und kann von der eigenen Mannschaft aufgeholfen werden -
            danach ist er fuer diese Runde raus. Wer zuerst genug Runden
            gewonnen hat, gewinnt.
    huegel  Zwei Mannschaften und ein sichtbarer Kreis in der Kartenmitte.
            Wer dort die Mehrheit hat, laedt fuer seine Mannschaft.

**Mannschaften.** Nur drei Dinge unterscheiden sie vom Rest: die Fraktion
haengt am Team statt am Spieler (deshalb trifft man den Nebenmann nicht),
der Einstieg sucht einen Platz weit weg von den Fremden und nahe bei den
eigenen, und gezaehlt wird auf ein gemeinsames Konto. Neue Mitspieler gehen
in die kleinere Mannschaft, nicht abwechselnd - wer geht, hinterlaesst
sonst eine Luecke, die nie wieder gefuellt wird.

**Der Gastgeber rechnet alles.** Er hat die einzige echte Welt. Gaeste
schicken nur, was sie druecken, und bekommen zurueck, wo alles steht. Ein
Gast simuliert nichts - seine Figuren sind Attrappen, die an die Stellen
gesetzt werden, die der Gastgeber durchgibt.

**Warum eine eigene Fraktion je Spieler.** Die Trefferabfrage in world.py
ueberspringt alles, was zur selben Fraktion gehoert. Alle Spieler tragen
von Haus aus "mensch", koennten sich also nie treffen. In pvp bekommt hier
jeder seine eigene Fraktion; in pve teilen sich alle eine, damit man die
eigenen Leute nicht abschiesst. Am Spielkern aendert das keine Zeile.

**Was nicht synchronisiert wird:** Partikel, Huelsen, Blutflecken,
Staubwolken. Die entstehen bei jedem selbst und sind reine Kosmetik. Wer
sie mitschicken wollte, haette den zehnfachen Netzverkehr fuer nichts.
"""

from __future__ import annotations

import copy
import math
import random

import pygame

from . import bestenliste
from . import config as K
from . import plattform
from . import ablage
from . import atompilz
from . import schlaege
from .anzeige import RAND_OBEN, RAND_UNTEN, Anzeige
from . import konto as konto_modul
from . import netz
from . import regeln as R
from . import ui
from .bots import BotTeil
from .lobby import LobbyTeil, lobby_regeln
from .schlacht import SchlachtTeil
from .front import FrontTeil
from .stellung import StellungTeil
from .ueberfall import UeberfallTeil
from .evakuierung import EvakuierungTeil
from .mechkoenig import MechkoenigTeil
from .konvoi import KonvoiTeil
from .beutezug import BeutezugTeil
from .sturmlandung import SturmlandungTeil
from .autoball import AutoballTeil
from .absprung import AbsprungTeil, im_absprung
from .truppenkapsel import TruppenkapselTeil
from .front_karte import FrontKarteTeil, WerferKarteTeil
from .luft import LuftTeil
from .rauchspur import Rauchspuren
from .gastseite import GastTeil, WirtTeil
from .gastwirkung import WirkungTeil
from .werkzeug import WerkzeugTeil
from .sequenz_teil import SequenzTeil
from .komfort import KomfortTeil
from .spielerkosmetik import KosmetikTeil
from . import klassen as klassen_modul
from . import ausruestung as ausruestung_modul
from . import world as welt_modul
from . import art_figuren as figuren
from . import laden
from .core import Bilder, Szene
from .entities import (Aufsammler, Brandflaeche, C4Ladung, Gaswolke, Nagelfeld, Gegner, Geschoss, Granate,
                       Rakete, Rauchwolke, Spieler, Wesen, wolke)
from . import fahrzeug as fahrzeug_modul
from .fahrzeug import Buggy
from .font import SCHRIFT
from .render import Befinden, Kamera, Renderer, Trefferzeichen, Ueberblendung
from .world import Welt, freier_punkt, testkarte


# ══════════════════════════════════════════════════════════════════
# Wesen
# ══════════════════════════════════════════════════════════════════

class Kaempfer(Spieler):
    """Ein Spieler im Gefecht.

    Kann drei Dinge mehr als der gewoehnliche Spieler: er gehoert einer
    Seite an, er kann am Boden liegen statt zu sterben, und er hat einen
    Munitionsvorrat ausserhalb des Magazins.
    """

    # Ein Bot (seit 0.34.18, bots.py)? Dann hat er ein Hirn statt einer
    # Leitung. Beim Gast kommt das mit der Weltmeldung ("bo").
    ist_bot = False
    team_fest = False         # vom Gastgeber eingeteilt (Team-Manager, seit 0.34.26)
    hirn = None
    schwer = ""               # die gerufene Waffe, die er traegt (seit 0.34.154)
    kapsel_rest = 0.0         # faellt noch so lange in der Hoellenkapsel (seit 0.34.182, absprung.py)
    kapsel_steckt = 0.0       # ... steckt noch so lange in ihr am Boden
    tod_info = None           # wer ihn erwischt hat: [Name, Waffe, Meter, Leben] (seit 0.34.227, komfort.py)

    def __init__(self, pos, ebene: int, nummer: int, name: str,
                 fraktion: str, knapp: bool = False, team: int = -1,
                 loadout=None) -> None:
        super().__init__(pos, ebene)
        # Ein Loadout, wenn die Runde danach gespielt wird. Gesetzt wird es
        # **vor** allem anderen, weil Magazin und Vorrat je Waffe angelegt
        # werden: nachtraeglich haette die Figur Munition fuer Waffen, die
        # sie nicht traegt, und keine fuer die, die sie traegt.
        if loadout:
            plaetze = konto_modul.hotbar_aus_loadout(loadout)
            if plaetze:
                self.waffen = plaetze
                self.waffe = 0
                self.magazin = {w: K.WAFFEN[w]["magazin"] for w in self.waffen}
        else:
            # Ohne Loadout: jeder hat alles (seit 0.34.85 wirklich alles,
            # K.ALLES_GRUPPEN) - gleich von Anfang an. Kam die volle Liste
            # erst beim ersten Wiedereinstieg, war der Vorrat dabei jedes
            # Mal neu voll (tests: "Und bezahlt es aus dem Vorrat").
            self.waffen = K.alles_waffen()
            self.waffe = 0
            self.magazin = {w: K.WAFFEN[w]["magazin"] for w in self.waffen}
        self.loadout = dict(loadout) if loadout else None
        # Die Klasse (seit 0.34.73): Vorteile aus dem Satz.
        klassen_modul.anwenden(self)
        self.fraktion = fraktion
        self.nummer = nummer
        self.name = name
        self.team = team             # -1 = keine Mannschaft, sonst 0 oder 1
        self.raus = False            # in versus: diese Runde erledigt
        self.abschuesse = 0
        self.tode = 0
        # Wen dieser Kaempfer wie oft erwischt hat. Gebraucht fuer die
        # Zeile "am oeftesten erledigt" auf der Siegtafel - die Zahl, die
        # nach der Runde am meisten erzaehlt, weil sie sagt, wer gegen wen
        # gespielt hat und nicht nur wie gut.
        self.opfer: dict[int, int] = {}
        # Die Kennung seines Kontos, wenn er angemeldet ist - damit die
        # Statistik "wen wie oft erledigt" auch dann stimmt, wenn einer
        # seinen Namen aendert. Leer ohne Konto.
        self.konto = ""
        self.wieder_in = 0.0
        # Wo er nach dem Tod einsteigen will (seit 0.34.131, Front): "b0" eine
        # Basis, "p3" ein Punkt; leer = die Hauptbasis.
        self.einstieg_wahl = ""
        self.toeter = None           # wertet das Gefecht aus und raeumt weg
        # Womit der Toeter ihn erwischt hat (seit 0.31). Ein Spieler stirbt
        # erst am Ende der Bodenzeit, lange nach dem Treffer - dann weiss
        # niemand mehr, welche Waffe es war. Gemerkt wird sie darum beim
        # Treffer (entities.abschuss_buchen) und gebucht beim Abrechnen.
        self.toeter_waffe = ""
        self.abgerechnet = False     # ist dieser Tod schon verbucht?
        self.treppe_rest = 0.0       # Sperre nach einem Ebenenwechsel
        # Am Boden. Die beiden Zeiten stehen am Kaempfer und nicht fest im
        # Code, weil versus andere braucht als pve: dort soll eine Runde
        # laufen, hier soll eine Welle zu schaffen sein.
        self.revive_an = False
        self.boden_zeit = K.REVIVE["boden_zeit"]
        self.revive_dauer = K.REVIVE["dauer"]
        self.am_boden = False
        self.boden_rest = 0.0
        self.revive_stand = 0.0      # 0 bis 1, wie weit das Aufhelfen ist
        # Wem gerade geholfen wird - None, wenn niemandem. Bewusst nicht 0:
        # der Gastgeber ist Spieler 0, und eine 0 ist in Python falsch.
        # Genau daran haette niemand je dem Gastgeber aufhelfen koennen.
        self.hilft = None
        # Wen er gerade zieht (Nummer oder None), und von wem er gezogen
        # wird. Beides getrennt, weil beide Seiten es wissen muessen: der
        # Ziehende, um langsamer zu gehen, der Gezogene, um nicht zu
        # zweit an ihm zu zerren.
        self.zieht = None
        self.gezogen_von = None
        # Rufen am Boden: Sperre bis zum naechsten Ruf, und wie lange der
        # letzte noch zu sehen ist.
        self.ruf_sperre = 0.0
        self.ruf_zeigen = 0.0
        # Funkspruch eines Bots (seit 0.34.27): was ueber ihm steht, und
        # wie lange noch. Der Gast bekommt beides mit der Weltmeldung.
        self.funk = ""
        self.funk_rest = 0.0
        # Wie lange er noch funkt, auch ohne Untertitel (seit 0.34.96): das
        # Funkgeraet am Fahrzeug zeigt es.
        self.funkt_rest = 0.0
        self.hilf_zeit = 0.0          # so lange hilft er schon auf (seit 0.34.48)
        self.ausdauer = 1.0           # Sprint (seit 0.34.50, nur Bots): 1 voll, 0 leer
        self.sprintet = False
        self._staub_rest = 0.0
        # Der Buggy, in dem er sitzt (seit 0.34.9, beim Gastgeber), und
        # ob er drinsitzt (bei beiden - der Gast bekommt es gemeldet und
        # zeichnet die Figur dann nicht, sie ist Teil des Wagenbilds).
        self.fahrzeug = None
        self.im_fahrzeug = False
        # Hinten auf einem Panzerwagen (seit 0.34.95, beim Gastgeber).
        self.mitfahrt = None
        # Wie er aussieht (seit 0.34.60): eine Kennung aus K.FIGUREN, die
        # art_figuren.saeubern durchgelassen hat, oder leer fuer die alte
        # Figur. Geht mit der Weltmeldung an alle ("sk").
        self.skin = ""
        # Was er aus dem Demo-Shop angelegt hat (seit 0.34.224, laden.py):
        # Leuchtspur, Kapsellack, Auftritt, Titel - "zr" in der Weltmeldung.
        laden.zier_setzen(self, ("", "", "", ""))
        # Munitionsvorrat
        self.knapp = knapp
        self.vorrat = {w: self.vorrat_voll(w) for w in self.waffen}

    @property
    def team_vorsatz(self) -> str:
        """`rot_`, `blau_` oder leer - je nach Mannschaft.

        Leer heisst: keine Mannschaften im Spiel, also traegt niemand eine
        Farbe. In einem Jeder-gegen-jeden waere sie auch sinnlos.
        """
        if 0 <= self.team < len(K.TEAMS["kombi"]):
            return K.TEAMS["kombi"][self.team]["name"].lower() + "_"
        return ""

    @property
    def bild(self) -> str:
        """Am Boden eine eigene Figur, sonst die mit der Waffe - und beides
        in den Farben der Mannschaft.

        Zwei Dinge muss man einer Gestalt auf einen Blick ansehen, ohne
        Namen und ohne Balken:

        **Wer unten liegt.** Ohne das unterschied sich ein Liegender nur
        durch die Farbe seines Namens von einem Stehenden - im Gefecht viel
        zu wenig. Ein Gegner muss sofort erkennen, wen er liegen lassen
        kann und wo gleich jemand zum Helfen stehen bleibt.

        **Zu wem er gehoert.** Namen verschwinden im Rauch, auf Entfernung
        und eine Ebene tiefer. Die Farbe der Figur bleibt. Deshalb traegt
        sie die Mannschaftsfarbe und nicht nur die Schrift darueber.
        """
        vorsatz = self.team_vorsatz
        if self.am_boden:
            name = "spieler_%sboden" % vorsatz
            return name if name in K.BILD_MASS else "spieler_boden"
        # Das gewaehlte Aussehen (seit 0.34.60, art_figuren): dieselben
        # Bilder, nur als skin_<id>[_<team>][_<waffe>]. Die Mannschaft
        # zeigt dort die Neon-Markierung statt der Farbe des Rumpfs.
        skin = self.skin
        if self.schwingt:
            # Waffe verstaut, das Brecheisen in beiden Haenden (seit
            # 0.32.8 als Bildfolge, siehe art._figur_schwung).
            if skin:
                name = "%s_schwung_%d" % (figuren.bildname(skin, vorsatz),
                                          self.schwung_nummer())
                nk = self.__dict__.get("nahkampf_waffe")
                if nk and nk != K.NAHKAMPF["waffe"] and Bilder.mass(name + "_" + nk):
                    return name + "_" + nk      # mit der gewaehlten Nahkampfwaffe (0.34.140)
                if Bilder.mass(name):
                    return name
            return self.schwung_bild(vorsatz)
        # Beim Anlegen eines Medkits haelt die Figur das Medkit, nicht die
        # Waffe - fuer alle sichtbar, der Gast bekommt heilt_rest mit.
        gehalten = "medkit" if self.heilt_rest > 0 else self.waffe_name
        if self.zieht is not None or self.hilft is not None:
            # Beide Haende am Kameraden (seit 0.34.207): die Figur ohne
            # Arme, die Waffe umgehaengt - die Arme zeichnet _haende_zeichnen.
            gehalten = "greifen"
        if skin:
            # Ohne Bild fuer diese Waffe (C4) die Figur mit dem Stummel -
            # aber im eigenen Aussehen, nicht ploetzlich die alte.
            for name in (figuren.bildname(skin, vorsatz, gehalten),
                         figuren.bildname(skin, vorsatz)):
                if Bilder.mass(name):
                    return name
        name = "spieler_%s%s" % (vorsatz, gehalten)
        if name in K.BILD_MASS:
            return name
        # Ohne Bild fuer diese Waffe (C4): die Figur der eigenen Mannschaft
        # ohne Waffe (seit 0.34.201, gemeldet: "wenn man zu C4 wechselt, hat
        # man den Standard-Skin ohne zugewiesenes Team") - vorher die Figur
        # ganz ohne Farbe.
        ohne = "spieler_%s" % vorsatz.rstrip("_") if vorsatz else ""
        return ohne if ohne in K.BILD_MASS else super().bild

    # ---- Am Boden statt tot -------------------------------------------
    def sterben(self, von=None) -> None:
        # Der Tank des Flammenwerfers geht vielleicht hoch (seit 0.34.68),
        # schon beim Umfallen.
        if not self.am_boden:
            self.tank_pruefen()
        # Ein anderer Toeter, eine andere Waffe. Derselbe (die Bodenzeit
        # ist um) behaelt die, mit der er ihn umgeworfen hat.
        if von is not self.toeter:
            self.toeter_waffe = ""
        if self.revive_an and not self.am_boden:
            # Nicht tot, nur unten. lebt bleibt True, damit die Figur
            # weiter gezeichnet wird und ansprechbar bleibt.
            self.am_boden = True
            self.leben = K.REVIVE["boden_leben"]
            self.boden_rest = self.boden_zeit
            self.revive_stand = 0.0
            self.feuert = False
            self.toeter = von
            if self.welt is not None:
                self.welt.klang("downed_not_dead", 0.75, self.pos,
                                self.ebene)
            return
        super().sterben(von)
        self.toeter = von

    def _fahrzeug_werte(self) -> dict:
        """Die Werte des Fahrzeugs, in dem er sitzt oder mitfaehrt (seit
        0.34.107: das Krad schuetzt seine Insassen nicht)."""
        b = self.fahrzeug or self.mitfahrt
        return dict(K.FAHRZEUG, **(getattr(b, "werte", None) or {}))

    def sturz_schaden(self, menge) -> None:
        """Ein Schlag, der durch den Wagen geht (seit 0.34.146: er stuerzt ueber
        eine Kante). Davor schuetzt das Blech nicht - weder ganz noch zum Teil."""
        self.__dict__["_ungeschuetzt"] = True
        try:
            self.schaden(menge, None, None)
        finally:
            self.__dict__.pop("_ungeschuetzt", None)

    def schaden(self, menge, schub=None, von=None, durch: float = 0.0,
                schild_von=None) -> None:
        # Wer in einem Fahrzeug sitzt, nimmt keinen Schaden (seit 0.34.77,
        # K.FAHRZEUG["fahrer_geschuetzt"]) - ausser beim Sturz (sturz_schaden).
        ungeschuetzt = self.__dict__.get("_ungeschuetzt", False)
        if (self.im_fahrzeug and not ungeschuetzt
                and self._fahrzeug_werte().get("fahrer_geschuetzt", False)):
            return
        # Am Boden gibt es keinen Rueckstoss. Wer liegt, liegt - sonst
        # schoebe jede Salve, jede Granate und jeder Stampfer einen
        # Gefallenen ein Stueck weiter, und am Ende laege er ganz woanders
        # als dort, wo sein Team ihn zuletzt gesehen hat.
        if self.am_boden:
            schub = None
        seele = getattr(getattr(self, "hirn", None), "seele", None)
        if seele is not None and menge > 0:
            seele.getroffen(von)          # Modus MENSCH der Armeen (seit 0.34.161, seele.py)
        # Das Schild (seit 0.34.71, K.SCHILD): was aus der Richtung kommt,
        # in die er schaut, haelt es zum groessten Teil ab. Seit 0.34.212 nur
        # ein Treffer, der geradeaus kommt (`schild_von`: woher das Geschoss
        # flog, entities.schaden_an) - keine Explosion, kein Feuer, nichts von
        # oben, und nicht mehr alles, was ein Gegner vorn ausloest.
        if getattr(self, "schild", False) and schild_von is not None and von is not self \
                and not self.am_boden and self.welt is not None:
            weg = pygame.Vector2(schild_von) - self.pos
            if weg.length_squared() > 1.0:
                ab = abs((math.degrees(math.atan2(weg.y, weg.x)) - self.winkel + 180) % 360 - 180)
                if ab <= K.SCHILD["winkel"] and durch > K.SCHILD["anteil"]:
                    # Durchgeschlagen (seit 0.34.86): mehr kommt an, und es
                    # klingt anders - wer dahinter steht, soll es hoeren.
                    menge = float(menge) * durch
                    schub = None
                    self.welt.klang("schild_durch", 0.7, self.pos, self.ebene)
                elif ab <= K.SCHILD["winkel"]:
                    menge = float(menge) * K.SCHILD["anteil"]
                    schub = None
                    self.welt.klang("schild", 0.5, self.pos, self.ebene)
                    wolke(self.welt, self.pos + pygame.Vector2(10, 0).rotate(self.winkel), 3, 120,
                          0.15, (255, 222, 150), self.ebene, 1, "funke")
        # Im Buggy kommt nur ein Teil an, und weggestossen wird man nicht:
        # der Wagen haelt einen fest (seit 0.34.9, K.FAHRZEUG). Hier und
        # nicht beim Wagen, damit Statistik und Schadenszahl genau das
        # zaehlen, was wirklich angekommen ist.
        if self.im_fahrzeug and not ungeschuetzt:
            # Wie viel ankommt, sagt das Fahrzeug (seit 0.34.59): im Panzer
            # steht der Kommandant in der Luke, im Panzerwagen der Schuetze
            # im offenen Ring.
            anteil = getattr(self.fahrzeug or self.mitfahrt, "fahrer_anteil",
                             K.FAHRZEUG["schaden_anteil"])
            menge = float(menge) * anteil
            schub = None
        # In der Lobby entscheidet das Gefecht, wo es wehtut (lobby.py).
        # Gefragt wird die Welt, weil die Figur ihr Gefecht nicht kennt.
        pruefen = getattr(self.welt, "darf_treffen", None)
        if pruefen is not None and not pruefen(self, von):
            return
        # Wer zuletzt getroffen hat - ein Bot dreht sich dorthin (bots.py),
        # wie ein Mensch, der sieht, woher die Kugeln kommen.
        if von is not None and von is not self:
            self.zuletzt_von = von
            self.zuletzt_zeit = getattr(self.welt, "zeit", 0.0)
            # Woher es kam, schaetzen die Bots seiner Seite (seit 0.34.164,
            # bots.BotTeil.schuss_peilen) - auch wenn der Treffer toetet.
            peilen = getattr(self.welt, "schuss_gepeilt", None)
            if peilen is not None and menge > 0:
                peilen(self, von)
        super().schaden(menge, schub, von)

    def zeichenpos(self, alpha: float) -> pygame.Vector2:
        """Wo die Figur gezeichnet wird. Beim Ruf zuckt sie kurz.

        Nur das Bild bewegt sich, nicht die Figur - sonst verschoebe jeder
        Ruf den Gefallenen, und genau das soll am Boden nicht mehr gehen.
        """
        p = super().zeichenpos(alpha)
        if self.am_boden and self.ruf_zeigen > 0.0:
            frisch = self.ruf_zeigen - (K.RUFEN["zeigen"] - 0.45)
            if frisch > 0.0:
                t = self.ruf_zeigen * 58.0
                weit = K.RUFEN["zucken"] * min(1.0, frisch / 0.45)
                p = p + pygame.Vector2(math.sin(t) * weit,
                                       math.cos(t * 1.3) * weit * 0.6)
        return p

    def aufhelfen(self) -> None:
        """Wieder auf die Beine, mit angeschlagenem Leben."""
        self.am_boden = False
        self.boden_rest = 0.0
        self.revive_stand = 0.0
        self.gezogen_von = None
        self.toeter = None           # wer ihn umgeworfen hatte, hat es nicht geschafft
        self.toeter_waffe = ""
        self.leben = K.REVIVE["danach_leben"]
        self.unverwundbar = K.REVIVE["schutz"]

    # ---- Munition ------------------------------------------------------
    def nachladen(self) -> None:
        """Wie sonst, aber bei knapper Munition nur mit Vorrat."""
        if self.knapp and self.vorrat.get(self.waffe_name, 0) <= 0:
            return
        super().nachladen()

    def schritt(self, dt: float) -> None:
        self.treppe_rest = max(0.0, self.treppe_rest - dt)
        self.ruf_sperre = max(0.0, self.ruf_sperre - dt)
        self.ruf_zeigen = max(0.0, self.ruf_zeigen - dt)
        if not self.am_boden:
            self.ruf_zeigen = 0.0
        self.funk_rest = max(0.0, self.funk_rest - dt)
        self.funkt_rest = max(0.0, self.funkt_rest - dt)
        # Der Takt, in dem der Helfer drueckt (_haende_zeichnen).
        self.hilf_zeit = self.hilf_zeit + dt if self.hilft is not None else 0.0
        sp = K.SPRINT
        if self.sprintet:
            self.ausdauer = max(0.0, self.ausdauer - dt / sp["dauer"])
            if self.ausdauer <= 0.0:
                self.sprintet = False
        else:
            self.ausdauer = min(1.0, self.ausdauer + dt * sp["erholung"])
        name = self.waffe_name
        vorher = self.magazin.get(name, 0)
        war_am_laden = self.nachlade_rest > 0
        super().schritt(dt)
        if not (self.knapp and war_am_laden) or self.waffe_name != name:
            return
        # Der Spielkern hat das Magazin eben aufgefuellt - randvoll, oder
        # um eine Patrone (seit 0.34.62, nachladen_einzeln). Bei knapper
        # Munition wird das nachtraeglich bezahlt: nur so viel, wie der
        # Vorrat hergibt. Das nachher zu verrechnen ist einfacher, als in
        # entities.py einzugreifen - und dieser Zweig soll den Kern nicht
        # anfassen.
        gebraucht = self.magazin.get(name, 0) - vorher
        if gebraucht <= 0:
            return
        hat = self.vorrat.get(name, 0)
        gibt = max(0, min(gebraucht, hat))
        self.magazin[name] = vorher + gibt
        self.vorrat[name] = hat - gibt
        if gibt <= 0 or self.vorrat[name] <= 0:
            self.nachlade_rest = 0.0          # nichts mehr da: aufhoeren

    # Wie viele Magazine Vorrat (Regel MAGAZINE, seit 0.34.157) - setzt das
    # Gefecht je Schritt (Gefecht._munitions_regeln).
    magazine = K.MUNITION["magazine"]

    def vorrat_voll(self, name: str) -> int:
        """Der volle Vorrat dieser Waffe nach der Regel MAGAZINE."""
        return K.vorrat_voll(name, self.magazine)

    def auffuellen(self, anteil: float) -> bool:
        """Munitionskiste aufgesammelt. False, wenn schon alles voll ist."""
        genommen = False
        for name in self.waffen:
            voll = self.vorrat_voll(name)
            if voll <= 0:
                continue
            if name == self.schwer and not K.SCHLACHT["waffen_abwurf"]["kiste_fuellt"]:
                continue
            hat = self.vorrat.get(name, 0)
            if hat >= voll:
                continue
            self.vorrat[name] = min(voll, hat + int(voll * anteil) + 1)
            genommen = True
        return genommen

    def schwer_nehmen(self, name: str, magazin: int, vorrat: int) -> bool:
        """Eine gerufene Waffe aufheben (seit 0.34.154). Sie kommt auf den
        ersten Platz und ist gleich in der Hand. Nur eine zur Zeit, und keine,
        die man schon traegt - sonst gaebe es sie beim Tod doppelt."""
        if self.schwer or self.rpg or name in self.waffen or name not in K.WAFFEN:
            return False
        self.waffen.insert(0, name)
        self.waffe = 0
        self.magazin[name] = int(magazin)
        self.vorrat[name] = int(vorrat)
        self.schwer = name
        self.nachlade_rest = 0.0
        self.takt = 0.0
        self.abbrechen()
        return True

    def schwer_ablegen(self):
        """Die gerufene Waffe wieder hergeben: (Name, Magazin, Vorrat) oder
        None. Der Platz verschwindet; die anderen Waffen bleiben."""
        name = self.schwer
        if not name:
            return None
        self.schwer = ""
        rest = (name, int(self.magazin.get(name, 0)), int(self.vorrat.get(name, 0)))
        if name in (getattr(self, "rpg_waffen", None) or ()):
            # Traegt gerade das Rohr: die gerufene Waffe wartet in der Liste dahinter.
            self.rpg_waffen.remove(name)
            return rest
        if name not in self.waffen:
            return None
        gewaehlt = self.waffe_name
        self.waffen.remove(name)
        self.magazin.pop(name, None)
        self.vorrat.pop(name, None)
        if not self.waffen:
            self.waffen = list(K.HOTBAR)
        self.waffe = self.waffen.index(gewaehlt) if gewaehlt in self.waffen else 0
        return rest


class KampfBeute(Aufsammler):
    """Etwas zum Aufheben, das jeder Kaempfer nehmen kann.

    Der gewoehnliche Aufsammler schaut nur auf welt.held - im Einzelspieler
    gibt es ja nur einen. Im Gefecht waere das der Gastgeber, und kein Gast
    koennte je etwas aufheben.
    """

    gemeldet = False         # stand sie schon in einer Weltmeldung?
    BILDER = {"munition": "munikiste", "medkit": "medkit",
              "rakete": "rpg_kiste"}

    def __init__(self, pos, art: str, ebene: int, kaempfer: dict, inhalt=None) -> None:
        super().__init__(pos, art, ebene)
        # Eine gerufene Waffe (seit 0.34.154) heisst "waffe_<name>" und zeigt
        # ihr eigenes Bild; `inhalt` ist (Magazin, Vorrat) - wer sie fallen
        # laesst, gibt sie mit dem Rest weiter, nicht wieder voll. Nicht
        # `ladung`: so heisst die Aufladung der Chor-Waffen, die der Renderer
        # bei jedem Wesen abfragt.
        self.bild = art if art.startswith("waffe_") else self.BILDER.get(art, "medkit")
        self.inhalt = tuple(inhalt) if inhalt else None
        self._kaempfer = kaempfer

    @staticmethod
    def volle_ladung(name: str) -> tuple:
        """(Magazin, Vorrat) einer frisch gerufenen Waffe."""
        voll = K.MUNITION["vorrat"].get(name, 0)
        return (K.WAFFEN[name]["magazin"],
                int(round(voll * K.SCHLACHT["waffen_abwurf"]["vorrat"])))

    def schritt(self, dt: float) -> None:
        for k in list(self._kaempfer.values()):
            if not k.lebt or k.am_boden or k.ebene != self.ebene:
                continue
            # Bots heben nichts auf (seit 0.34.26): kein Medkit, keine
            # Munition. Ist alles verschossen, gehen sie in den Nahkampf.
            if k.ist_bot:
                continue
            if self.pos.distance_to(k.pos) > self.radius + k.radius + 3:
                continue
            genommen = False
            if self.art == "medkit" and k.medkits < K.MEDKIT["hoechstens"]:
                k.medkits += 1
                genommen = True
            elif self.art == "munition":
                genommen = k.auffuellen(K.MUNITION["kiste_gibt"])
            elif self.art == "rakete":
                # Wer schon einen traegt, laesst ihn liegen. Sonst waere
                # der Werfer einmal in der Runde eben doch zweimal da.
                genommen = k.rpg_nehmen()
            elif self.art.startswith("waffe_"):
                mag, vorrat = self.inhalt or self.volle_ladung(self.art[6:])
                genommen = k.schwer_nehmen(self.art[6:], mag, vorrat)
            if genommen:
                self.lebt = False
                k.zaehlen("beute")
                if self.gemeldet:
                    self.welt.beute_genommen(self.pos, self.ebene, self.art,
                                             k.nummer)
                else:
                    # Hingelegt und genommen zwischen zwei Weltmeldungen (seit
                    # 0.34.235): der Gast hatte sie nie in der Liste, kann ihr
                    # Verschwinden also nicht bemerken.
                    self.welt.beute_zeigen(self.pos, self.ebene, self.art)
                return


class FremdesBild(Wesen):
    """Was der Gast nur gemeldet bekommt, so wie render.wesen_zeichnen es
    lesen will (seit 0.34.235, _fremde_wesen). Nur fuer ein Bild gebaut."""

    f_vorlauf = 0.0
    faehigkeit = None
    obenauf = False

    def __init__(self, x: float, y: float, ebene: int, bild: str, winkel: float = 0.0,
                 schatten: float = 0.0, hoehe_3d: float = 0.0, blitz: bool = False) -> None:
        super().__init__(pygame.Vector2(x, y), ebene)
        self.bild, self.winkel = bild, winkel
        self.schatten, self.radius = schatten > 0, schatten
        self.hoehe_3d = hoehe_3d
        self.blitz = 1.0 if blitz else 0.0


class KampfGegner(Gegner):
    """Ein Gegner, der mit mehreren Spielern zurechtkommt.

    Der Gegner aus dem Einzelspieler laeuft immer auf `welt.held` zu - den
    einen Spieler, den es dort gibt. Zu viert waere das ein Rudel, das
    geschlossen auf denselben Mann zulaeuft, waehrend die anderen drei in
    Ruhe zielen. Das ist weder gefaehrlich noch interessant.

    Hier waehlt jeder Gegner selbst, und zwar nach drei Regeln:

    1. **Naehe zaehlt.** Der naechste ist der wahrscheinlichste.
    2. **Gedraenge schreckt ab.** Jeder Gegner, der schon an einem Ziel
       haengt, macht es unattraktiver. So verteilt sich das Rudel von
       selbst, ohne dass jemand die Verteilung ausrechnet.
    3. **Wer entschieden hat, bleibt dabei.** Ein Ziel wird ein paar
       Sekunden gehalten. Ohne das wechselt ein Gegner bei jedem Schritt
       und zappelt auf der Stelle, sobald zwei Spieler gleich weit weg
       sind.

    Wer am Boden liegt, zieht kaum noch Gegner an - sonst stehen alle um
    einen Gefallenen herum, statt die Helfer anzugreifen.
    """

    # Im Testmodus einzeln abschaltbar (Spawner, KI AUS).
    ki_aus = False
    # Zielorientierte KI (gegner_goap.py, seit 0.34.30), sonst None.
    hirn = None

    def __init__(self, pos, art: str, ebene: int, gefecht,
                 leben: float | None = None) -> None:
        super().__init__(pos, art, ebene, leben=leben)
        self._gefecht = gefecht
        # Die Schwierigkeit des Gefechts. Beim Boss steckt sie schon im
        # uebergebenen Leben (siehe _boss_setzen), sonst kommt sie hier
        # dazu. Schaden und Tempo gelten fuer beide.
        stufe = getattr(gefecht, "stufe", None)
        if (stufe is not None and stufe is not K.SCHWIERIGKEIT["normal"]
                and art not in K.UEBUNG):
            self.daten = K.gegner_verstaerkt(self.daten, stufe)
            self.fern = self.daten.get("fern")
            self.platzt = self.daten.get("platzt")
            self.faehigkeit = self.daten.get("faehigkeit")
            if leben is None:
                self.max_leben *= stufe["leben"]
                self.leben = self.max_leben
        self._ziel = None
        self._ziel_rest = 0.0
        # Zielpuppe im Schiessstand: wie lange seit dem letzten Treffer,
        # und was sich an Schaden fuer die naechste Zahl gesammelt hat.
        self.ist_puppe = art in K.UEBUNG
        self._ruhe = 0.0
        self._summe = 0.0
        self._summe_rest = 0.0
        # Haengerwache: bestes bisher erreichtes Naeherkommen und wie
        # lange es sich nicht gebessert hat.
        self._bestes = 1e18
        self._stockt = 0.0
        self._pruef_rest = K.GEGNER_MP["stockt_pruefung"]
        self._ungesehen = 0.0        # so lange schon ausser jeder Sicht
        regelwerk = getattr(gefecht, "regelwerk", None) or {}
        if not self.ist_puppe and regelwerk.get("gegner_ki") == "goap":
            self.hirn_setzen("goap")

    def hirn_setzen(self, art: str) -> None:
        """"goap": zielorientiert (gegner_goap.py), sonst klassisch."""
        if art == "goap" and not self.ist_puppe:
            from .gegner_goap import GegnerHirn
            self.hirn = GegnerHirn(self, rnd=getattr(self._gefecht, "_bot_rnd", None))
        else:
            self.hirn = None

    def _wohin(self, dt: float):
        if self.hirn is not None:
            return self.hirn.wohin(dt)
        return super()._wohin(dt)

    def _haenger_pruefen(self, dt: float) -> None:
        """Wer nicht naeher kommt, wird umgesetzt.

        Ohne das steht eine Runde still, sobald ein einziger Gegner
        haengt: eine Welle endet erst, wenn alle liegen. Gemessen auf
        STAUBTAL blieb ein Laeufer 120 Sekunden lang 323 Pixel entfernt
        an einer Plateauwand haengen, auf derselben Ebene wie die
        Spieler - in 300 Sekunden wurde Welle 2 nicht fertig.

        Umgesetzt statt getoetet: ein Gegner, der sich in Luft aufloest,
        ist ein Fehler, den man sieht. Einer, der aus einer anderen
        Richtung kommt, ist keiner - und er ist ausser Sicht, wenn es
        passiert, weil die Spawnstelle genau darauf geprueft wird.

        Ein Boss wird nie umgesetzt. Ihn zu suchen ist Teil der Aufgabe,
        und ein Boss, der hinter dem Ruecken neu auftaucht, ist unfair.
        """
        if self.ist_boss or getattr(self._gefecht, "in_lobby", False):
            # In der Lobby bleibt jeder im Gehege - umgesetzt wuerde er
            # irgendwohin auf den Platz, wo er nichts zu suchen hat.
            return
        if self._gefecht.sichtbar_fuer_jemanden(self.pos):
            self._ungesehen = 0.0
        else:
            self._ungesehen += dt
        self._pruef_rest -= dt
        if self._pruef_rest > 0.0:
            return
        g = K.GEGNER_MP
        self._pruef_rest = g["stockt_pruefung"]
        ziel = self._ziel
        if ziel is None or not ziel.lebt:
            self._bestes = 1e18
            self._stockt = 0.0
            return
        # Wer schon am Ziel ist, haengt nicht. Das fehlte in 0.26: ein
        # Gegner, der neben seinem Ziel stand und zuschlug, kam ja nicht
        # mehr "naeher" - die Wache hielt ihn nach sieben Sekunden fuer
        # festgefahren und setzte ihn weg. Wer stillstand und kaempfte,
        # verlor so regelmaessig seine Angreifer. Dasselbe gilt fuer einen
        # Speier, der im Halteband steht: er soll dort stehen.
        if ziel.ebene == self.ebene:
            nah = self.pos.distance_to(ziel.pos)
            reicht = self.daten["reichweite"] + ziel.radius + 18.0
            if self.fern:
                reicht = max(reicht, self.fern["reichweite"] + 10.0)
            if nah <= reicht:
                self._bestes = nah
                self._stockt = 0.0
                return
        # Auf dem Weg zu einer Treppe zaehlt der Weg dorthin, nicht der
        # Abstand zum Ziel: zur Rampe geht es oft erst einmal weg vom
        # Spieler, und das ist Fortschritt, kein Haenger.
        # Der Modus schliesst die Treppe ein: nach einem Ebenenwechsel geht
        # es zur naechsten, und deren Weg ist laenger als der letzte Rest
        # zur vorigen. Ohne das hielt die Wache genau den Gegner, der gut
        # vorankam, fuer festgefahren und setzte ihn um.
        modus = ("treppe", self.weg_nr, self.ebene) if self.weg_rest >= 0 \
            else ("direkt", -1, self.ebene)
        if modus != getattr(self, "_modus", modus):
            self._bestes = 1e18
            self._stockt = 0.0
        self._modus = modus
        if modus[0] == "treppe":
            weit = float(self.weg_rest * K.TILE)
        else:
            weit = self.pos.distance_to(ziel.pos)
            if ziel.ebene != self.ebene:
                weit += g["ebenen_strafe"]
        if weit < self._bestes - g["stockt_schritt"]:
            self._bestes = weit
            self._stockt = 0.0
            return
        self._stockt += g["stockt_pruefung"]
        if self._stockt < g["stockt_ab"]:
            return
        if self._ungesehen < g["unsichtbar_ab"]:
            # Haengt, aber jemand sieht ihn (oder sah ihn eben noch). Dann
            # bleibt er stehen, wo er ist - ein Gegner, der sich vor den
            # Augen der Spieler in Luft aufloest, sieht nach Fehler aus.
            return
        ebene, pos = self._gefecht._spawnstelle(bei=ziel)
        self.pos.update(pos)
        self.vorher.update(pos)
        self.ebene = ebene
        self.tempo.update(0, 0)
        self._bestes = 1e18
        self._stockt = 0.0
        self._ziel = None          # am neuen Ort neu entscheiden

    def _brut_erzeugen(self, punkt, art: str):
        """Was die Mutter ruft, ist ein KampfGegner und wird mitgezaehlt.

        Ohne das Mitzaehlen laeuft die Welle weiter, sobald die
        urspruenglichen Gegner liegen - die Brut stuende dann noch auf
        der Karte, waehrend schon die naechste Welle anfaengt. Und ohne
        KampfGegner suchte sie sich kein Ziel unter mehreren Spielern.
        """
        kind = KampfGegner(punkt, art, self.ebene, self._gefecht)
        if self.hirn is not None and kind.hirn is None:
            kind.hirn_setzen("goap")      # die Brut denkt wie die Mutter
        self._gefecht.gegner_offen.append(kind)
        return kind

    def _ziel_waehlen(self, dt: float):
        self._ziel_rest -= dt
        if (self._ziel is not None and self._ziel.lebt
                and not self._ziel.am_boden and self._ziel_rest > 0
                and not self._fliegt(self._ziel)):
            return self._ziel
        g = K.GEGNER_MP
        last = self._gefecht.gegnerlast
        bestes, bester_wert = None, 1e18
        lobby = getattr(self._gefecht, "in_lobby", False)
        for k in self._gefecht.kaempfer.values():
            if not k.lebt or getattr(k, "ki_unsichtbar", False):
                continue            # Gottmodus UNSICHTBAR (testmodus.py)
            if lobby and not self._gefecht.im_bereich(k, "pve"):
                continue       # im Gehege jagt er nur, wer drin ist
            if self.ist_boss and k.ebene != self.ebene:
                continue       # ein Boss wartet auf seiner Ebene
            if self._fliegt(k):
                continue       # im Heli in der Luft: der Naechste am Boden
            wert = self.pos.distance_to(k.pos)
            if k.ebene != self.ebene:
                wert += g["ebenen_strafe"]
            if k.am_boden:
                wert += g["boden_strafe"]
            wert *= 1.0 + last.get(k.nummer, 0) * g["gedraenge"]
            if wert < bester_wert:
                bestes, bester_wert = k, wert
        self._ziel = bestes
        self._ziel_rest = g["ziel_haltezeit"]
        if bestes is not None:
            # Die eigene Wahl sofort mitzaehlen, damit der naechste Gegner
            # sie schon sieht. Ohne das waehlen alle im selben Schritt
            # dasselbe Ziel: beim ersten Mal ist die Last ueberall null,
            # und eine frische Welle liefe geschlossen auf einen Mann zu.
            last[bestes.nummer] = last.get(bestes.nummer, 0) + 1
        return bestes

    def schritt(self, dt: float) -> None:
        # Gegner.schritt() liest welt.held. Statt entities.py anzufassen,
        # wird der Held fuer die Dauer des Schritts auf das eigene Ziel
        # gesetzt und danach zurueckgegeben. Der Spielkern bleibt dadurch
        # unveraendert, und dieser ganze Zweig laesst sich spaeter in einem
        # Stueck entfernen.
        if self.ist_puppe:
            self._puppe_schritt(dt)
            return
        if self.ki_aus or getattr(self._gefecht, "ki_stopp", False):
            # KI angehalten (Testmodus, seit 0.34.28): nur noch Physik -
            # ausrollen, Rueckstoss, Sturz. Kein Ziel, kein Schritt.
            Wesen.schritt(self, dt)
            return
        if self.gelaehmt:
            # Betaeubt oder gefroren (seit 0.34.66): nur noch Physik.
            Wesen.schritt(self, dt)
            return
        draht = getattr(self, "draht_rest", 0.0) > 0.0
        stand = pygame.Vector2(self.pos) if self.fest_rest > 0.0 or draht else None
        vorher = self.welt.held
        self.welt.held = self._fahrzeug_statt(self._ziel_waehlen(dt))
        try:
            super().schritt(dt)
        finally:
            self.welt.held = vorher
        if stand is not None and self.fest_rest > 0.0:
            # Festgenagelt: er schlaegt noch, aber vom Fleck kommt er nicht.
            self.pos.update(stand)
        elif stand is not None:
            # Im Stacheldraht (seit 0.34.69): nur ein Teil des Wegs.
            self.draht_rest -= dt
            self.pos.update(stand + (self.pos - stand) * K.AUSRUESTUNG["stacheldraht"]["tempo"])
        self._haenger_pruefen(dt)
        if getattr(self._gefecht, "in_lobby", False):
            self._gefecht._im_gehege_halten(self)

    @staticmethod
    def _fliegt(k) -> bool:
        """Sitzt dieser Kaempfer in einem Heli in der Luft (seit 0.34.223)?
        Den kann kein Monster erreichen; es waehlt ihn darum gar nicht erst."""
        wagen = getattr(k, "fahrzeug", None) or getattr(k, "mitfahrt", None)
        return wagen is not None and bool(getattr(wagen, "in_der_luft", False))

    @staticmethod
    def _fahrzeug_statt(ziel):
        """Sitzt das Ziel in einem Fahrzeug, greift er das Fahrzeug an (seit
        0.34.220, gewuenscht: "Monster sollen auch Spieler in Fahrzeugen
        angreifen koennen"). Vorher lief er hin und schlug auf einen, der im
        Wagen keinen Schaden nimmt."""
        if ziel is None or not getattr(ziel, "im_fahrzeug", False):
            return ziel
        wagen = getattr(ziel, "fahrzeug", None) or getattr(ziel, "mitfahrt", None)
        if wagen is None or not getattr(wagen, "lebt", False) or getattr(wagen, "kaputt", False):
            return ziel
        return wagen

    # ---- Die Zielpuppe ---------------------------------------------------
    def _puppe_schritt(self, dt: float) -> None:
        """Eine Puppe steht. Sie heilt sich und zeigt, was sie abbekam.

        Nur das Noetigste aus Wesen.schritt: das Aufleuchten beim Treffer
        soll abklingen, bewegt wird nichts.
        """
        self.vorher.update(self.pos)
        self.blitz = max(0.0, self.blitz - dt)
        self._ruhe += dt
        if self._ruhe >= K.LOBBY["puppe_heilt"]:
            self.leben = self.max_leben
        if self._summe > 0.0:
            self._summe_rest -= dt
            if self._summe_rest <= 0.0:
                self._zahl_zeigen(self._summe)
                self._summe = 0.0

    def _zahl_zeigen(self, menge: float) -> None:
        """Eine Zahl ueber der Puppe. Mehrere kurz nacheinander (Schrot,
        Salve) stehen versetzt nebeneinander statt aufeinander."""
        self._zahl_nr = (getattr(self, "_zahl_nr", -1) + 1) % 6
        dx = (-9, 9, 0, -14, 14, 0)[self._zahl_nr]
        dy = (0, 0, -7, -7, -7, -14)[self._zahl_nr]
        self._gefecht.schadenszahl(self.pos, self.ebene, menge, dx, dy)

    def schaden(self, menge, schub=None, von=None) -> None:
        if not self.ist_puppe:
            super().schaden(menge, schub, von)
            return
        # Seit 0.32 eine Zahl je Treffer (gemeldet: "nicht pro Sekunde,
        # sondern wirklich pro Schuss"). Nur Feuer trifft in jedem Schritt
        # mit einem Bruchteil eines Punkts - 120 Zahlen in der Sekunde
        # liest niemand. Was unter einem Punkt liegt, wird darum weiter je
        # Viertelsekunde zusammengezaehlt; ein Schuss liegt immer darueber.
        if float(menge) >= 1.0:
            self._zahl_zeigen(float(menge))
        else:
            if self._summe <= 0.0:
                self._summe_rest = 0.25
            self._summe += float(menge)
        self._ruhe = 0.0
        super().schaden(menge, None, von)

    def sterben(self, von=None) -> None:
        if self.ist_puppe:
            # Eine Puppe faellt nicht um, sie fuellt sich wieder auf.
            self.leben = self.max_leben
            return
        if self.lebt and hasattr(self._gefecht, "beutezug_gegner_tot"):
            # BEUTEZUG (seit 0.34.177): Punkte fuer das Team, beim Boss ein Mech.
            self._gefecht.beutezug_gegner_tot(self, von)
        super().sterben(von)


# ══════════════════════════════════════════════════════════════════
# Die Szene
# ══════════════════════════════════════════════════════════════════

def _version_kleiner(a: str, b: str) -> bool:
    """Ist Version a aelter als b? Unlesbares zaehlt als aelter."""
    def teile(v):
        try:
            return tuple(int(x) for x in v.split("."))
        except ValueError:
            return (-1,)
    return teile(a) < teile(b)


class Gefecht(Szene, LobbyTeil, KosmetikTeil, BotTeil, SchlachtTeil, StellungTeil, UeberfallTeil, EvakuierungTeil, MechkoenigTeil, KonvoiTeil, BeutezugTeil,
              SturmlandungTeil, AutoballTeil, AbsprungTeil, TruppenkapselTeil,
              FrontTeil, FrontKarteTeil,
              WerferKarteTeil, LuftTeil, GastTeil, WirtTeil, SequenzTeil, KomfortTeil, WirkungTeil,
              WerkzeugTeil):
    # Die Faehigkeiten der Klassen (Taste C, seit 0.34.73) legen Dinge aus
    # ausruestung.py hin. Bis 0.34.79 gingen die nicht ueber das Netz, und
    # nur der Testmodus schaltete sie ein. Seitdem stehen sie in der
    # Weltmeldung ("geraete"), und die Regel KLASSEN-FAEHIGKEITEN sagt, ob
    # sie gelten - der Testmodus setzt sie fest (`faehigkeiten_an = True`).
    faehigkeiten_regel = False
    _faehigkeiten_fest = None
    # Lage ohne Funk (wer einen Gegner sieht, meldet es seiner Seite) gilt
    # in SCHLACHT - und im Testmodus (seit 0.34.201), damit gerufene Wagen
    # dort zu den Gefechten fahren.
    LAGE_IMMER = False
    # Wer Wellen rechnet, baut das Wegenetz beim Laden; eine Szene nicht (sequenz.Buehne).
    wege_beim_laden = True

    @property
    def faehigkeiten_an(self) -> bool:
        if self._faehigkeiten_fest is not None:
            return self._faehigkeiten_fest
        # Mit Loadouts die Faehigkeit der Klasse, ohne (JEDER HAT ALLES)
        # seit 0.34.85 jedes Werkzeug (K.WERKZEUGE, Taste X wechselt).
        return bool(self.faehigkeiten_regel)

    @faehigkeiten_an.setter
    def faehigkeiten_an(self, an: bool) -> None:
        self._faehigkeiten_fest = bool(an)
    """Die Spielszene fuer den LAN-Test, beim Gastgeber wie beim Gast.

    Die Lobby und der Rundenplan stehen in lobby.py (LobbyTeil).
    """

    # Das Gefecht haelt eine Leitung offen und darf darum nie anhalten,
    # auch nicht, wenn ein Menue darueber liegt: der Gastgeber wirft
    # einen Gast nach K.NETZ["stumm_nach"] Sekunden ohne Lebenszeichen
    # hinaus. Gesteuert wird trotzdem nichts - siehe `pausiert`.
    weiterlaufen = True
    # Bots fliehen in Panik nicht (seit 0.34.56): in einer Runde sah das fuer
    # Spieler wie ein Fehler der KI aus (gemeldet: "in der kampagne ist das
    # sinnvoll aber hier wirkt es fuer spieler wie ein bug"). Panik bleibt -
    # sie verkriechen sich oder wechseln die Deckung. Die Kampagne schaltet
    # es ein; im Testmodus steht es im Testmenue.
    bot_fliehen = False
    # Kein Uebermut (seit 0.34.58): wer zuversichtlich ist, kaempft wie ein
    # Neutraler - der Trupp drueckt nicht ungedeckt nach vorn, keiner setzt
    # dem Gegner geradewegs nach, und Deckung ist ihm nicht weniger wert.
    # Gemeldet: die Ueberzahl stellte sich ohne Deckung in einer Linie vor
    # die Unterlegenen - gegen Bots ging das, gegen einen Spieler nicht.
    # Angst wirkt weiter. Wie bot_fliehen: die Kampagne kann es einschalten,
    # im Testmodus steht es im Testmenue.
    bot_uebermut = False

    def __init__(self, app, name: str, gastgeber=None, gast=None,
                 modus: str = K.MODUS_VORGABE, ende_art: str = "zeit",
                 ende_wert: float = 0.0, knapp: bool = False,
                 schutz: bool | None = None, medkits: int | None = None,
                 medkit_spawn: bool | None = None, runden: int | None = None,
                 team: int | None = None, passwort: str = "",
                 loadouts: str | None = None, rpg: bool | None = None,
                 rpg_lenkung: bool | None = None, karte: str = "",
                 seed: int | None = None, regeln: dict | None = None,
                 lobby: bool = False, ansagen: bool = False,
                 heimkehr: bool = False) -> None:
        super().__init__(app)
        self.name = netz.name_saeubern(name)
        self.gastgeber = gastgeber
        self.gast = gast
        # Seit 0.32 startet jeder in seiner eigenen Lobby (sitzung.py).
        # `heimkehr`: wer eine fremde Runde verlaesst oder aus ihr fliegt,
        # landet wieder in seiner eigenen Lobby statt vor dem Desktop.
        # Aus nur in den Pruefungen, die ein Gefecht von Hand bauen und
        # danach in Ruhe nachsehen wollen, was der Gast anzeigt.
        self.heimkehr = bool(heimkehr)
        self.wohin = ""              # beim Gast: wohin er verbunden ist
        # `ansagen`: die Lobby beantwortet die Suche aus lan.py. Nur beim
        # Gastgeber, und nicht in den Pruefungen - die sollen keinen
        # festen UDP-Port belegen.
        self.ansager = None
        self._ansagen = bool(ansagen)
        # Seit 0.34.13 nur, wenn die Lobby im LAN lauscht: wer nur auf
        # 127.0.0.1 lauscht, ist im LAN ohnehin nicht zu erreichen, und der
        # Ansager oeffnet eine UDP-Steckdose nach aussen - genau das, was
        # die Firewall-Abfrage ausloest.
        if ansagen and gastgeber is not None and not gastgeber.nur_lokal:
            from . import lan
            self.ansager = lan.Ansager()
        # Die Regeln der Runde, als eine Sammlung (siehe regeln.py). Die
        # einzelnen Parameter oben bleiben fuer die Kommandozeile und die
        # Pruefungen; `regeln` ist der Weg fuer Lobby und Rundenplan, die
        # eine ganze Sammlung auf einmal haben. Was davon gesetzt ist,
        # gewinnt, und `saeubern` macht aus beidem eine gueltige Sammlung.
        # Ein Gast bekommt sie mit dem Willkommen und stellt nichts selbst.
        roh = {"modus": modus, "ende_art": ende_art, "knapp": bool(knapp),
               "karte": karte}
        if ende_wert:
            roh["ende_wert"] = float(ende_wert)
        for schluessel, wert in (("schutz", schutz), ("medkits", medkits),
                                 ("medkit_spawn", medkit_spawn),
                                 ("runden", runden), ("loadouts", loadouts),
                                 ("rpg", rpg), ("rpg_lenkung", rpg_lenkung)):
            if wert is not None:
                roh[schluessel] = wert
        if regeln:
            roh.update(regeln)
        self.regelwerk = R.saeubern(roh, self._umfeld())
        # Mit Lobby (der Normalfall beim Aufmachen seit 0.27): was eben
        # zusammengestellt wurde, ist die erste geplante Runde, und
        # angefangen wird in der Lobby. Ohne Lobby geht es sofort los, wie
        # bisher - so laufen die Pruefungen und `--sofort`.
        self._lobby_anlegen(self.regelwerk if gastgeber is not None else None)
        if lobby and gastgeber is not None:
            self.regelwerk = lobby_regeln()
        self._regeln_setzen(self.regelwerk)
        # Gespielte Runden, Unentschieden mitgezaehlt. Die Siege stehen in
        # teampunkte; aus ihnen allein laesst sich nicht ablesen, ob alle
        # Runden durch sind.
        self.runden_gespielt = 0
        self._rpg_takt = K.GEFECHT["rpg_takt"] * 0.4
        # In welche Mannschaft man will: -1 heisst "such mir eine aus".
        self.team_wunsch = int(-1 if team is None else team)
        # Kennwort. Im eigenen Netz meist leer; ueber das Internet ist es
        # das Einzige, was zwischen der Runde und jedem steht, der die
        # Adresse kennt.
        self.passwort = netz.passwort_saeubern(passwort)
        self.abgewiesen = ""         # Grund, falls der Gastgeber absagt
        # Passen die Versionen nicht zusammen: (meine, die des Gastgebers).
        # Dann gibt es kein Gefecht, sondern eine Tafel, die sagt, warum.
        self.versionsfehler: tuple[str, str] | None = None
        # Ein Hinweis, der ein paar Sekunden stehen bleibt. `hinweis` wird
        # beim Gastgeber jedes Bild neu gesetzt - fuer etwas, das einmal
        # passiert (jemand wurde abgewiesen), waere er sofort wieder weg.
        self._meldung = ""
        self._meldung_rest = 0.0
        # Ansagen der Spielart an alle (seit 0.34.207): [Nummer, Text, Dauer].
        # Bis dahin sah sie nur der Gastgeber - "WELLE 3 VON 10", "STABSFUNK
        # ZERSTOERT", "DER MECH IST GELANDET" kamen beim Gast nie an.
        self._spielansage: list | None = None
        self._spielansage_bis = -1.0
        self._spielansage_gesehen = 0

        # Im Spiel ohne Seed, damit jede Runde anders ausfaellt. Die Tests
        # geben einen festen mit - ohne ihn haengt jede Pruefung daran, wo
        # der Gastgeber zufaellig eingestiegen ist, und eine Pruefung, die
        # mal gruen und mal rot ist, sagt nichts.
        self.rnd = random.Random(seed)
        # Die Bots wuerfeln mit eigenem Zufall: was sie tun, soll nicht
        # verschieben, wo die anderen einsteigen (Pruefungen mit Seed).
        self._bot_seed = None if seed is None else seed + 7
        self._bots_anlegen()
        self._schlacht_anlegen()
        self.renderer = Renderer(app.bilder)
        # Die Karte. Ohne Namen die eingebaute Testkarte; sonst eine
        # Datei aus `karten/`. Faellt sie aus, laeuft die Runde trotzdem -
        # eine fehlende Kartendatei darf kein Gefecht verhindern.
        self.karte = ""
        self.karte_kopf: dict = {}
        self.welt = None
        karte = self.regelwerk["karte"]
        if karte:
            gelesen, kopf = welt_modul.karte_lesen(karte)
            if gelesen is not None:
                self.welt, self.karte, self.karte_kopf = gelesen, karte, kopf
        if self.welt is None:
            self.welt = testkarte()
        # Feste Einstiegsseite je Mannschaft. Wird vor dem ersten Einstieg
        # gewaehlt und gilt die ganze Runde (siehe _einstiegszonen_waehlen).
        self.einstiegszonen: list = []
        self.kamera = Kamera()
        self.kaempfer: dict[int, Kaempfer] = {}
        self.gegnerlast: dict[int, int] = {}
        self.teampunkte = [0] * len(K.TEAMS["namen"])
        self.zone_stand = [0.0] * len(K.TEAMS["namen"])
        self.zone_mitte = pygame.Vector2(0, 0)
        self.zone_ebene = K.ZONE["ebene"]
        self.zone_name = ""
        self.zone_halter = -1        # wer den Kreis gerade haelt, -1 = niemand
        self.runde = 0               # in versus: welche Runde laeuft
        self.runde_sieger = -1       # wer die letzte Runde geholt hat
        self.runden_pause = 0.0
        self.sieger_team = -1
        self.rest = self.ende_wert if self.ende_art == "zeit" else 0.0
        self.runden_alter = 0.0       # seit wann die Runde laeuft (s, seit 0.34.129: FREISCHALTEN)
        self.welle = 0
        self.pause_rest = K.WELLEN_MP["pause"]
        self.gegner_offen: list = []
        # Was von der laufenden Welle noch nicht losgeschickt ist, und
        # wann der naechste Schub darf. Eine Welle steht nicht mehr auf
        # einmal da, sie kommt nach.
        self.welle_rest: list[str] = []
        self.schub_rest = 0.0
        self.boss_welle = False
        self.boss = None            # der Boss dieser Welle, solange er lebt
        self.vorbei = False
        self.gewonnen = False
        self._ende_ton_gespielt = False
        self.liste: list[dict] = []
        self.hinweis = ""
        self.blick = 0
        self.blick_hoehe = 0.0
        self.blick_rest = 0.0     # so lange bleibt die Ansicht verschoben
        # Ob die Etage ueber einem gezeichnet wird, wo sie ueber
        # Spielflaeche liegt. Nur hier, nie beim Gastgeber: was einer
        # sieht, ist seine Sache. Jede Partie faengt mit der Vorliebe aus
        # dem Konto an, Q schaltet waehrenddessen um.
        self.obere_zeigen = bool(app.opt["obere_ebenen"])
        self.ich = None
        self.meine_nummer = 0

        # Kennung der laufenden Partie. Der Gastgeber vergibt sie am
        # Rundenende und schickt sie mit; sie ist der Schluessel, unter
        # dem alle Rechner dieselbe Runde ablegen.
        self.partie = ""
        self._gebucht = ""
        self._runde_gebucht = False   # ist die laufende Runde schon gebucht?
        self.coins_runde = []         # was die letzte Runde brachte (laden.verdienst)
        self._zwischenstand = None    # beim Gast: seine letzten Zahlen
        self._seit_zwischenstand = 0.0
        self._spielernamen: dict[int, tuple] = {}   # Nummer -> (Name, Konto)
        self._rundenzeit = 0.0
        self._masken_durch = False
        # Die Zahlen, aus denen die Siegtafel gebaut wird. Beim Gastgeber
        # gerechnet, beim Gast aus der Endmeldung - beide Male dieselben.
        self.endwerte: dict = {}

        self._seit_senden = 0.0
        # Was seit der letzten Meldung an Wirkung entstanden ist. Wird mit
        # der Weltmeldung verschickt und dabei geleert.
        self._wirkung: list[list] = []
        self._fremde_schuesse: list[tuple] = []
        # Uhr fuer die Zwischenlagen beim Gast. Der Gastgeber meldet
        # sechzigmal in der Sekunde, gezeichnet wird bis zu dreihundertmal
        # - dazwischen muss weitergezeichnet werden, sonst steht das Bild
        # fuenf Bilder still und springt dann. Gemessen wird der Abstand
        # zweier Meldungen, nicht angenommen: eine ueberlastete Leitung
        # meldet eben seltener, und dann soll auch langsamer ueberblendet
        # werden statt frueh anzuhalten.
        self._seit_paket = 0.0
        self._paket_takt = float(K.NETZ["takt"])
        # Puffer und Vorhersage beim Gast (gastseite.py, seit 0.34.103).
        self._gastseite_anlegen()
        # Roter Rand, Herzschlag, dumpfe Welt - und das Medkit dagegen.
        # Gelesen wird nur das eigene Leben; beim Gast steht es genauso in
        # der Weltmeldung wie beim Gastgeber in seiner eigenen Figur.
        self.befinden = Befinden()
        self.trefferzeichen = Trefferzeichen()
        self.hud = Anzeige(self)
        self._kosmetik_anlegen()
        self._gegner_rest = 0        # beim Gast: so meldet es der Gastgeber
        self._leben_vorher = 0.0
        self._heilte = 0.0
        self._fremde_beute: list[tuple] = []
        self._fremde_gegner: list[tuple] = []
        self._fremde_geraete: list[tuple] = []
        self._fremde_blitze: set = set()          # Kennungen, die gerade aufleuchten (seit 0.34.235)
        self._geraete_blitze: set = set()
        self._schuss_mehr: dict = {}              # Kennung -> (Schatten, liegt obenauf), nur Granaten
        # Die Buggys der Karte (seit 0.34.9). Beim Gastgeber echte, beim
        # Gast Attrappen, die an die gemeldete Stelle gesetzt werden.
        self.fahrzeuge: list = []
        self._fahrhinweis_rest = 0.0  # so lange steht die Fahrhilfe noch da
        # Zerstoerte Buggys (seit 0.34.18): je einer die Sekunden, bis
        # irgendwo auf der Karte ein neuer steht.
        self._fahrzeug_warte: list = []
        # Das eigene Loadout, wie es zuletzt gemeldet (Gast) oder gesehen
        # (Gastgeber) wurde - siehe _loadout_beobachten.
        self._lo_zuletzt = None
        # Ebenso das eigene Aussehen (seit 0.34.60, _aussehen_beobachten).
        self._sk_zuletzt = ("", ("", "", "", ""))
        # Und der eigene Name mit Konto (seit 0.34.215, _name_beobachten):
        # woraus er sich ergibt (Anmeldung, Name aus der Lobbysuche) - nur
        # wenn sich das aendert, wird nachgesehen.
        self._name_quelle = self._name_quelle_lesen()
        self._war_im_fahrzeug = False
        self._in_wirkung = False      # siehe NETZKLAENGE
        self._kleinkram_zahl = 0      # je Meldung, gastwirkung.py
        self._knoepfe: set[str] = set()
        self._waffe_wunsch = -1
        self._admin_zeile = None
        self._admin_auftrag = ""
        self._rad = 0
        # Sichtweite (Mausrad): wohin der Zoom will, und die Flaechen, auf
        # die mit Zoom gezeichnet wird (siehe _zoom_zeichnen).
        self.zoom_ziel = K.ZOOM["start"]
        self._zoom_weich = K.ZOOM["start"]   # der weich nachgezogene Wert
        self._kamera_versatz = pygame.Vector2(0, 0)
        self._leinwand = None
        self._nebel = None
        self._seit_medkit = 0.0
        self._seit_muni = 0.0
        self._letzte_ebene = 0
        self._ueberblendung = Ueberblendung()
        self._ich_zuletzt = pygame.Vector2(0, 0)
        self._flughoehen: dict[int, float] = {}
        # Pausenmenue: None = zu, sonst die gewaehlte Zeile.
        self.menue = None
        self.menue_teams = False
        self.menue_zeile = 0
        self._menue_seit = 0.0
        self._feuer_sperre = False   # siehe _menue_zu
        self._ziel_zuletzt = None    # wohin gezielt wurde, bevor das Menue aufging
        self._zeit = 0.0             # laeuft mit, treibt den Puls des Kreises

        # AUTOBALL (seit 0.34.232, autoball.py): Ball, Tore, Anstoss.
        self._ab_anlegen()

        # Der Kreis liegt in der Mitte der Karte. Eine feste Stelle, die
        # alle kennen - das ist der Punkt an dieser Spielart.
        self.kreise = self._kreise_lesen()
        # Spawnmarken der Karte, einmal gelesen. Sie stehen dort als
        # Buchstaben, genau wie die Kreise.
        self._spawnmarken = self._spawnmarken_lesen()
        # Das Wegenetz jetzt bauen, beim Laden, und nicht, wenn der erste
        # Gegner es braucht: auf STAUBTAL kostet es 66 ms, und mitten in
        # einer Welle waere das ein Ruckler. Der Gast rechnet keine Gegner
        # und braucht es nicht.
        if self.ist_gastgeber and self.regeln["gegner"] and self.wege_beim_laden:
            self.welt.wege
        self.kreis_nr = 0
        self.kreis_rest = K.ZONE["wechsel"]
        self._kreis_setzen(0)

        self._welt_verdrahten()
        self._karte_geladen()
        self._fahrzeuge_aufstellen()
        self._lo_zuletzt = copy.deepcopy(self.mein_loadout())
        self._sk_zuletzt = (self.mein_aussehen(), self.meine_zier())
        self.wunsch = self._wunsch_lesen()

        if self.ist_gastgeber:
            # Erst die Seiten festlegen, dann einsteigen - sonst hat der
            # Gastgeber keine Zone und landet irgendwo.
            self._einstiegszonen_waehlen()
            self.ich = self._dazu(0, self.name, self.team_wunsch,
                                  self.mein_loadout())
            self.ich.konto = self._meine_kontokennung()
            self.ich.skin = self.mein_aussehen()
            laden.zier_setzen(self.ich, self.meine_zier())
            self._namen_merken(self.ich)
            if self.in_lobby:
                self._lobby_bestuecken()
            # Ohne Lobby gestartet (Pruefungen, --sofort): die Bots gleich.
            self._bots_fuehren(0.0, sofort=True)
            # Und bei AUTOBALL Ball und Wagen; mit Lobby erst mit der Runde.
            self._ab_runde_neu()
        else:
            self.gast.senden({"t": "hallo", "name": self.name,
                              "team": self.team_wunsch,
                              "wort": self.passwort,
                              # Gastgeber und Gast muessen genau dieselbe
                              # Version haben (siehe _version_passt).
                              "version": K.VERSION,
                              # Die Kontokennung (keine Anmeldedaten, nur die
                              # oeffentliche Nummer) - fuer "wen wie oft".
                              "kt": self._meine_kontokennung(),
                              # Das Loadout geht mit der Anmeldung mit. Der
                              # Gastgeber legt die Figur an, also muss er zu
                              # diesem Zeitpunkt wissen, was sie traegt.
                              "lo": self.mein_loadout(),
                              # Und wie sie aussieht (seit 0.34.60).
                              "sk": self.mein_aussehen(),
                              # Und was sie aus dem Shop traegt (seit 0.34.224).
                              "zi": list(self.meine_zier())})

    def _welt_verdrahten(self) -> None:
        """Die Rueckmeldungen der Welt anschliessen: Ton, Ruckeln, Flecken.

        Genau das hat hier lange gefehlt. Welt.klang und die anderen sind
        von Haus aus leere Methoden; der Einzelspieler haengt sich in
        play.py daran. Das Gefecht tat es nicht - und darum war im ganzen
        Mehrspieler kein Ton zu hoeren, kein Schuss zu spueren und kein
        Blutfleck zu sehen, bei Gastgeber und Gast gleichermassen.

        Eines bleibt bewusst weg: kurz_langsam. Die Zeitlupe beim Toeten
        wuerde beim Gastgeber die ganze Welt verlangsamen, also auch fuer
        alle Gaeste. Ein Abschuss darf nicht die Runde der anderen bremsen.

        Ruckeln und Klang haengen **nicht mehr stur** an Kamera und
        Tonausgabe. Genau das war der gemeldete Fehler: der Gastgeber
        rechnet die Welt aller Spieler, also lief bei ihm jeder Schuss
        der ganzen Runde auf seiner eigenen Kamera zusammen - gemessen
        2,09 Pixel Dauerzittern in 100 % der Bilder, waehrend der Gast
        bei 0,00 sass. Dazwischen liegt jetzt eine Rechnung, die fragt,
        ob die Meldung diesen Zuschauer ueberhaupt angeht.
        """
        self.app.speicher_bald = True        # seit 0.34.223, core.App._speicher_ordnen
        self.welt.ruckeln = self._ruckeln
        self.welt.klang = self._klang
        # Zerstoert wird nur, wo gerechnet wird (seit 0.34.170): der Gast
        # bekommt die Kacheln vom Gastgeber gemeldet (_kacheln_senden).
        self.welt.zerstoerung_an = getattr(self, "gast", None) is None
        # Wer wem schaden darf - ausser in der Lobby immer (lobby.py).
        self.welt.darf_treffen = self._darf_treffen
        self.welt.blutfleck = self._blutfleck
        self.welt.brandfleck = self._brandfleck
        self.welt.krater = self._krater
        self.welt.blitz = self._blitz
        self.welt.bild_dekal = self._bild_dekal
        if self.ist_gastgeber:
            # Nur beim Gastgeber: was in der Welt an Wirkung entsteht,
            # wird zusaetzlich mitgeschrieben und geht als Meldung an die
            # Gaeste, die selbst nichts rechnen. Siehe _wirkung_melden.
            self.welt.explosion = self._explosion_melden
            self.welt.schussknall = self._schussknall_melden
            self.welt.schlagknall = self._schlagknall_melden
            self.welt.raketenstart = self._raketenstart_melden
            self.welt.tod = self._tod_melden
            self.welt.leichenflug = self._leichenflug_melden
            self.welt.entladung = self._entladung_melden
            # Funken, Staub, Huelsen, Blut und Aufschriften (seit 0.34.235).
            self.welt.kleinkram = self._kleinkram_melden
            self.welt.aufschrift = self._aufschrift_melden
            # Laerm (seit 0.34.66): Bots hoeren ihn wie einen Knall.
            self.welt.laerm = lambda pos, ebene, quelle=None, weite=600.0: \
                self._bot_hoert(pos, ebene, quelle, weite)
            # Woher ein Treffer kam (seit 0.34.164): Bots peilen den Schuetzen.
            self.welt.schuss_gepeilt = self.schuss_peilen
        if not getattr(self.app, "headless", True):
            # Was das Bild je Ebene einmal rechnet, gleich beim Laden (seit
            # 0.34.58) - nicht erst beim ersten Blick auf eine andere Ebene,
            # mitten im Gefecht (gemessen 0,3 bis 0,9 s am Stueck). Ohne
            # Fenster (Tests) wie bisher beim ersten Zeichnen: Tests bauen
            # ihre Szenen in die Karte, nachdem sie geladen ist.
            self.renderer.ebenen_vorbereiten(self.welt)

    def _blutfleck(self, pos, ebene: int, radius: float, art: str = "mensch",
                   variante: int = 0) -> None:
        self.welt.ebene(ebene).dekal(self.renderer.blutfleck(radius, art, variante),
                                     pos.x, pos.y)

    def _brandfleck(self, pos, ebene: int, radius: float) -> None:
        self.welt.ebene(ebene).dekal(self.renderer.brandfleck(radius),
                                     pos.x, pos.y)

    def _bild_dekal(self, name: str, pos, ebene: int, winkel: float = 0.0) -> None:
        """Ein kleines Bild in den Boden (seit 0.34.66, Naegel)."""
        self.welt.ebene(ebene).dekal(self.renderer.bilder.gedreht(name, winkel), pos.x, pos.y)

    def _krater(self, pos, ebene: int, radius: float, saat: int) -> None:
        """Der Krater der Panzerkanone in den Boden (seit 0.34.59)."""
        self.welt.ebene(ebene).dekal(self.renderer.krater(radius, saat), pos.x, pos.y)

    def _blitz(self, pos, ebene: int, von=None) -> bool:
        """Eine Blendgranate ist gezuendet. Blendet sie **mich**?

        Gerechnet wird hier und nicht beim Gastgeber: es ist eine Frage
        des Bildes, nicht des Spiels, und gleiche Lage ergibt auf jedem
        Rechner dieselbe Antwort. Uebertragen werden muss dafuer nichts.
        """
        staerke = welt_modul.blend_wert(pos, ebene, self.ich, self.welt)
        if staerke > 0.0:
            self.befinden.blenden(staerke)
        # Bots blendet sie genauso (seit 0.34.18) - nach derselben Rechnung
        # und so lange, wie ein Mensch nichts saehe. Sonst waere die
        # Blendgranate gegen sie wirkungslos, und das waere ein Vorteil.
        for k in self._bots():
            st = welt_modul.blend_wert(pos, ebene, k, self.welt)
            if st > 0.0 and k.hirn is not None:
                b = K.BLENDEN
                k.hirn.blenden(b["mindest"] + (b["dauer"] - b["mindest"]) * st)
        # Spielerkosmetik des Werfers: sein Ton statt Knall und Pfeifen,
        # sein Bild im Weiss. Gehoert wird der Ton wie der Knall (seit
        # 0.32.7 deutlich leiser, wer weiter weg steht oder wegschaut,
        # blend_ton_wert). Barrierefreiheit, nur bei einem selbst: das
        # fremde Bild und der fremde Ton lassen sich getrennt abschalten.
        laut = welt_modul.blend_ton_wert(pos, ebene, self.ich)
        opt = self.app.opt
        if self.kosmetik_blitz(von, staerke, laut,
                               ton=opt["blendung_ton"] != "standard",
                               bild=opt["blendung"] == "normal"):
            return True
        # Den Knall selbst spielen statt der Welt zu ueberlassen: die
        # kennt nur die gewoehnliche Entfernungsdaempfung.
        if laut > 0.0:
            self.app.klaenge.spielen(K.skin("blend_knall"), laut)
        if staerke > 0.0:
            self.app.klaenge.spielen(K.skin("blend_pfeifen"), 0.35 + 0.5 * staerke)
        return True

    def _ruckeln(self, kraft: float, anlass: str = "", pos=None,
                 ebene: int = 0, quelle=None) -> None:
        self.kamera.stossen(welt_modul.ruckel_wert(kraft, anlass, pos, ebene,
                                                   quelle, self.ich))
        if self.ist_gastgeber:
            self._ruckeln_melden(kraft, anlass, pos, ebene, quelle)

    # Klaenge, die der Gastgeber an die Gaeste weiterreicht: seit 0.34.235
    # **alle**, die das Spiel kennt (K.KLANG_NAMEN), ausser denen, die der Gast
    # selbst macht (K.EIGENE_KLAENGE). Bis dahin stand hier eine Liste von Hand,
    # und jeder neue Klang, der darin vergessen wurde, blieb beim Gast stumm.
    # Was in Explosion, Schuss oder Schlag steckt, kommt mit deren eigener
    # Meldung (`_in_wirkung`) und geht hier nicht noch einmal hinaus.
    NETZKLAENGE = K.NETZKLAENGE

    def _klang(self, name: str, lautstaerke: float = 1.0, pos=None,
               ebene: int | None = None) -> None:
        laut = welt_modul.klang_wert(lautstaerke, pos, ebene or 0, self.ich)
        if laut > 0.0 and self._sz is None:      # waehrend einer Szene toent nur sie (seit 0.34.225)
            self.app.klaenge.spielen(name, laut)
        if (self.ist_gastgeber and name in self.NETZKLAENGE
                and not self._in_wirkung and not self.welt.beidseitig):
            if pos is None:
                x = y = -99999.0          # ohne Ort: ueberall gleich laut
            else:
                x, y = round(pos[0], 1), round(pos[1], 1)
            self._wirkung.append(["k", x, y, int(ebene or 0),
                                  round(float(lautstaerke), 2), str(name)])

    # ---- Wirkung, die an die Gaeste weitergeht -------------------------
    #
    # Ein Gast simuliert nichts. Bisher hiess das: er sah das Bild einer
    # Granate fliegen, und dann war es weg - kein Knall, keine Funken,
    # kein Brandfleck. Gemessen an einer Runde ueber echte Steckdosen:
    # Gastgeber 5 Partikel und ein Ton, Gast 0 und keiner. Auch am Lauf
    # blitzte bei ihm nie etwas, und im ganzen Mehrspieler war ausser dem
    # eigenen Nachladen kein Schuss zu hoeren.
    #
    # Es fehlte schlicht der Kanal. Jetzt schreibt der Gastgeber jede
    # Wirkung mit, schickt sie mit der Weltmeldung und der Gast ruft
    # damit **dieselbe** Funktion in seiner eigenen Welt auf. Damit kann
    # das Ergebnis gar nicht auseinanderlaufen: es ist derselbe Code.

    def _explosion_melden(self, pos, ebene: int, radius: float,
                          art: str = "spreng", von=None) -> None:
        self._in_wirkung = True
        try:
            Welt.explosion(self.welt, pos, ebene, radius, art, von)
        finally:
            self._in_wirkung = False
        # Als siebtes die Nummer des Werfers - der Gast braucht sie fuer
        # die Spielerkosmetik der Blendgranate. -1, wenn es keinen gibt.
        self._wirkung.append(["x", round(pos.x, 1), round(pos.y, 1),
                              int(ebene), round(radius, 1), str(art),
                              int(getattr(von, "nummer", -1))])
        self._bot_hoert(pos, ebene, von, K.BOTS["gehoer_knall"])

    def schadenszahl(self, pos, ebene: int, menge: float,
                     dx: float = 0.0, dy: float = 0.0) -> None:
        """Eine Zahl ueber einer Puppe: so viel hat es gerade getroffen.

        Beim Gastgeber in die eigene Welt, und als Wirkung an die Gaeste -
        die Puppen stehen bei ihnen ja nur als gemeldete Punkte. `dx`, `dy`
        versetzen sie, damit mehrere Treffer nebeneinander lesbar bleiben.
        """
        text = "%d" % max(1, round(menge))
        oben = pygame.Vector2(pos.x + dx, pos.y - 14 + dy)
        Welt.aufschrift(self.welt, oben, ebene, text, K.C_AMBER)
        if self.ist_gastgeber:
            self._wirkung.append(["t", round(oben.x, 1), round(oben.y, 1),
                                  int(ebene), 0, text])

    def _schussknall_melden(self, pos, winkel: float, ebene: int, waffe: str,
                            quelle=None) -> None:
        self._in_wirkung = True
        vorher = len(self.welt.muendungen)
        try:
            Welt.schussknall(self.welt, pos, winkel, ebene, waffe, quelle)
        finally:
            self._in_wirkung = False
        if waffe == "lmg":
            # Dauerfeuer, der Anfang einer Salve oder ein weiterer Schuss daraus:
            # davon haengt der Klang ab (seit 0.34.235).
            waffe += {"lmg_salve": ":salve", None: ":stumm"}.get(Welt.lmg_klang(quelle), "")
        eintrag = ["s", round(pos.x, 1), round(pos.y, 1), int(ebene), round(winkel, 1), waffe]
        # Wer geschossen hat und wo am Schuetzen (seit 0.34.160): der Gast
        # haengt den Blitz an die Figur, wie er sie zeichnet.
        anker = self.welt.muendungen[-1][5] if len(self.welt.muendungen) > vorher else None
        nummer = getattr(quelle, "nummer", None)
        if anker is not None and nummer is not None and self.kaempfer.get(nummer) is quelle:
            eintrag += [int(nummer), [round(anker[1].x, 1), round(anker[1].y, 1), round(anker[2], 1)]]
        self._wirkung.append(eintrag)
        self._bot_hoert(pos, ebene, quelle)
        waffe = waffe.partition(":")[0]
        if waffe in K.BOTS["peilung"]["laut"]:
            # Ein lauter Schuss (seit 0.34.164): weit zu hoeren, aber nur die
            # Richtung - die Bots peilen ihn (bots.BotTeil.knall_peilen).
            self.knall_peilen(pos, ebene, quelle, K.BOTS["peilung"]["laut"][waffe])

    def _schlagknall_melden(self, pos, winkel: float, ebene: int,
                            getroffen: bool = False, quelle=None,
                            treffer_art: str = "organisch") -> None:
        self._in_wirkung = True
        try:
            Welt.schlagknall(self.welt, pos, winkel, ebene, getroffen, quelle,
                             treffer_art)
        finally:
            self._in_wirkung = False
        self._wirkung.append(["n", round(pos.x, 1), round(pos.y, 1),
                              int(ebene), round(winkel, 1),
                              1 if getroffen else 0, treffer_art])

    def _raketenstart_melden(self, pos, winkel: float, ebene: int,
                             quelle=None, ziel=None) -> None:
        self._in_wirkung = True
        try:
            Welt.raketenstart(self.welt, pos, winkel, ebene, quelle, ziel)
        finally:
            self._in_wirkung = False
        self._wirkung.append(["r", round(pos.x, 1), round(pos.y, 1),
                              int(ebene), round(winkel, 1), 0])

    def _entladung_melden(self, punkte, ebene: int, art: str = "blitz") -> None:
        """Strahl und Blitz der Chor-Waffen (seit 0.34.68) - beim Gastgeber
        und als Meldung "b" bei jedem Gast (die Punkte flach als Liste)."""
        self._in_wirkung = True
        try:
            Welt.entladung(self.welt, punkte, ebene, art)
        finally:
            self._in_wirkung = False
        flach = []
        for p in punkte:
            flach += [round(p[0], 1), round(p[1], 1)]
        self._wirkung.append(["b", round(punkte[0][0], 1), round(punkte[0][1], 1),
                              int(ebene), str(art), flach])

    def _tod_melden(self, pos, ebene: int, blut: str, radius: float,
                    fall_winkel: float) -> None:
        """Ein Tod (seit 0.34.33): Fleck, Spritzer und Todeslaut beim
        Gastgeber und als Meldung "d" bei jedem Gast. Vorher verschwand ein
        Gegner beim Gast einfach aus der Weltmeldung - einen Fleck bekam er
        nie, und hoeren konnte er es auch nicht."""
        self._in_wirkung = True
        try:
            Welt.tod(self.welt, pos, ebene, blut, radius, fall_winkel)
        finally:
            self._in_wirkung = False
        self._wirkung.append(["d", round(pos.x, 1), round(pos.y, 1), int(ebene),
                              round(fall_winkel), str(blut), round(radius, 1)])

    def _leichenflug_melden(self, pos, ebene: int, bild: str, winkel: float, tempo,
                            dauer: float, dreh: float, blut: str, radius: float) -> None:
        """Wer beim Rammen stirbt, fliegt (seit 0.34.59) - beim Gastgeber
        und als Meldung "l" bei jedem Gast."""
        self._in_wirkung = True
        try:
            Welt.leichenflug(self.welt, pos, ebene, bild, winkel, tempo, dauer, dreh,
                             blut, radius)
        finally:
            self._in_wirkung = False
        self._wirkung.append(["l", round(pos.x, 1), round(pos.y, 1), int(ebene),
                              [round(winkel, 1), round(tempo.x, 1), round(tempo.y, 1),
                               round(dauer, 2), round(dreh), round(radius, 1)],
                              str(bild), str(blut)])

    def _wirkung_nachspielen(self, eintraege) -> None:
        """Beim Gast: die gemeldeten Wirkungen in der eigenen Welt ausloesen.

        Der Absender ist bewusst None. Damit gilt fuer den Gast alles als
        fremd, was nicht seine eigene Figur betrifft - und die Rechnung in
        `ruckel_wert` entscheidet nach Ebene und Entfernung, ob es ihn
        angeht. Der Schuss eines Mitspielers am anderen Ende der Karte ist
        dann zu hoeren, aber ruckelt nicht.
        """
        for e in eintraege:
            if not isinstance(e, (list, tuple)) or len(e) not in (6, 7, 8):
                continue
            try:
                art = str(e[0])
                pos = pygame.Vector2(float(e[1]), float(e[2]))
                ebene = int(e[3])
            except (TypeError, ValueError):
                continue
            if art == "x":
                try:
                    radius = float(e[4])
                except (TypeError, ValueError):
                    continue
                # Aeltere Gastgeber schicken hier noch 0 oder 1 statt
                # eines Namens. Beides soll ankommen.
                wirkung = e[5]
                if not isinstance(wirkung, str):
                    wirkung = "rauch" if wirkung else "spreng"
                von = None
                if len(e) == 7 and isinstance(e[6], int) and e[6] >= 0:
                    von = e[6]          # Nummer des Werfers
                self.welt.explosion(pos, ebene, radius, wirkung, von)
            elif art == "b":
                # Strahl oder Blitz (seit 0.34.68).
                try:
                    flach = [float(z) for z in e[5]][:40]
                except (TypeError, ValueError):
                    continue
                punkte = [pygame.Vector2(flach[i], flach[i + 1])
                          for i in range(0, len(flach) - 1, 2)]
                if len(punkte) >= 2 and str(e[4]) in K.ENTLADUNG["dauer"]:
                    self.welt.entladung(punkte, ebene, str(e[4]))
            elif art == "s":
                try:
                    winkel = float(e[4])
                except (TypeError, ValueError):
                    continue
                waffe, _, art_klang = str(e[5]).partition(":")
                if waffe in K.WAFFEN or waffe in K.FAHRZEUG_WAFFEN:
                    vorher = len(self.welt.muendungen)
                    self.welt.schussknall(pos, winkel, ebene, waffe, None, art_klang)
                    if len(e) >= 8 and len(self.welt.muendungen) > vorher:
                        # Am Schuetzen festmachen (seit 0.34.160, Welt.muendung_anker).
                        try:
                            k = self.kaempfer.get(int(e[6]))
                            lokal = pygame.Vector2(float(e[7][0]), float(e[7][1]))
                            dw = float(e[7][2])
                        except (TypeError, ValueError, IndexError):
                            k = None
                        if k is not None and not self.faehrt(k):
                            self.welt.muendungen[-1][5] = (k, lokal, dw)
            elif art == "n":
                try:
                    winkel = float(e[4])
                except (TypeError, ValueError):
                    continue
                treffer_art = str(e[6]) if len(e) > 6 else "organisch"
                if treffer_art not in ("organisch", "metall"):
                    treffer_art = "organisch"
                self.welt.schlagknall(pos, winkel, ebene, bool(e[5]), None,
                                      treffer_art)
            elif art == "k":
                try:
                    laut = float(e[4])
                except (TypeError, ValueError):
                    continue
                name = str(e[5])
                if name not in self.NETZKLAENGE:
                    continue       # nur, was auch geschickt werden darf
                if name == "ruf" and len(e) > 6:
                    # Der Ruf eines Gefallenen (seit 0.34.164 mit seiner Seite):
                    # den der Gegner hoert man nicht.
                    try:
                        if not self._ruf_hoerbar(int(e[6])):
                            continue
                    except (TypeError, ValueError):
                        pass
                ort = None if pos.x < -9e4 else pos
                self.welt.klang(name, laut, ort, ebene)
            elif art == "p":
                # Funken, Staub, Huelsen, Blut (seit 0.34.235, gastwirkung.py).
                self._kleinkram_zeigen(pos, ebene, e[4], e[5])
            elif art == "q":
                # Ein Stoss fuer die Kamera (seit 0.34.235): Treffer, Stampfer, Aufprall.
                try:
                    kraft, (anlass, nummer) = float(e[4]), e[5]
                    self.welt.ruckeln(max(0.0, min(40.0, kraft)), str(anlass), pos, ebene,
                                      self.kaempfer.get(int(nummer)))
                except (TypeError, ValueError):
                    continue
            elif art == "u":
                # Aufschrift ("STAMPFT", "NACHSCHUB" ..., seit 0.34.235).
                if (isinstance(e[4], list) and len(e[4]) == 3
                        and all(isinstance(c, int) and 0 <= c <= 255 for c in e[4])):
                    self.welt.aufschrift(pos, ebene, str(e[5])[:24], tuple(e[4]))
            elif art == "r":
                try:
                    winkel = float(e[4])
                except (TypeError, ValueError):
                    continue
                self.welt.raketenstart(pos, winkel, ebene)
            elif art == "t":
                # Eine Schadenszahl im Schiessstand. Nur Ziffern: was hier
                # ankommt, steht danach im Bild.
                text = str(e[5])[:6]
                if text.isdigit():
                    self.welt.aufschrift(pos, ebene, text, K.C_AMBER)
            elif art == "d" and len(e) == 7:
                # Ein Tod. Das Blut aus der Tabelle (Welt.tod faellt sonst auf
                # "mensch" zurueck), die Groesse begrenzt.
                try:
                    fall = float(e[4])
                    radius = max(2.0, min(60.0, float(e[6])))
                except (TypeError, ValueError):
                    continue
                self.welt.tod(pos, ebene, str(e[5])[:12], radius, fall)
            elif art == "l" and len(e) == 7:
                # Fliegt nach dem Rammen (seit 0.34.59). Das Bild nur, wenn
                # es das Spiel kennt - was hier ankommt, steht danach im Bild.
                try:
                    winkel, vx, vy, dauer, dreh, radius = (float(v) for v in e[4][:6])
                except (TypeError, ValueError, IndexError):
                    continue
                bild = str(e[5])
                if bild not in K.BILD_MASS:
                    continue
                self.welt.leichenflug(pos, ebene, bild, winkel, pygame.Vector2(vx, vy),
                                      max(0.0, min(1.0, dauer)), dreh,
                                      str(e[6])[:12], max(2.0, min(40.0, radius)))

    # ---- Grundsaetzliches --------------------------------------------
    @property
    def ist_gastgeber(self) -> bool:
        return self.gastgeber is not None

    @property
    def mit_gegnern(self) -> bool:
        return self.regeln["gegner"]

    @property
    def mit_teams(self) -> bool:
        return self.regeln["teams"]

    # ---- SCHLACHT (seit 0.34.95, K.SCHLACHT) ----------------------------
    @property
    def schlacht(self) -> bool:
        return bool(self.regeln.get("schlacht"))

    @property
    def ffa_nachschub(self) -> bool:
        """NACHSCHUB in jeder gegen jeden (seit 0.34.216, K.PVP_NACHSCHUB)."""
        return (not self.schlacht and not self.mit_teams
                and getattr(self, "modus", "") in K.PVP_NACHSCHUB["modi"]
                and bool(getattr(self, "regelwerk", {}).get("pvp_nachschub")))

    @property
    def kauf_an(self) -> bool:
        """Gibt es das Nachschubmenue (TAB) und Nachschubpunkte?"""
        return self.schlacht or self.ffa_nachschub

    @property
    def schlacht_seite(self) -> int:
        """So viele Kaempfer je Seite, Menschen und Bots zusammen. In STELLUNG
        und UEBERFALL steht die Regel nicht da - dort gilt die Vorgabe der
        Karte, nicht ein Wert aus einer frueheren SCHLACHT (seit 0.34.204)."""
        try:
            return int(R.wirksam(dict(self.regelwerk, karte=self.karte), "schlacht_seite"))
        except (TypeError, ValueError):
            return int(K.SCHLACHT["je_seite"])

    def _schlacht_punkte(self) -> tuple:
        """(Basis links, Basis rechts, Mitte) auf der untersten Ebene - je
        der freie Punkt, der einer festen Stelle der Karte am naechsten
        liegt. Gemerkt je Welt; gewuerfelt mit eigenem Zufall, damit die
        Basen bei derselben Karte immer dieselben sind und der Zufall des
        Gefechts nicht weiterlaeuft."""
        w = self.welt
        hit = getattr(w, "_schlacht_punkte", None)
        if hit is not None:
            return hit
        s = K.SCHLACHT
        e = w.ebene(0)
        breite, hoehe = e.pixel_breite, e.pixel_hoehe
        if self.schlachtplan is not None and self.hauptbasis(0) and self.hauptbasis(1):
            # Karte mit Front (seit 0.34.131): die Hauptlager aus dem Kopf.
            raus = (pygame.Vector2(self.hauptbasis(0).pos), pygame.Vector2(self.hauptbasis(1).pos),
                    pygame.Vector2(breite / 2, hoehe / 2))
            w._schlacht_punkte = raus
            return raus
        ziele = (pygame.Vector2(breite * s["basis_x"], hoehe / 2),
                 pygame.Vector2(breite * (1.0 - s["basis_x"]), hoehe / 2),
                 pygame.Vector2(breite / 2, hoehe / 2))
        zufall = random.Random(9500)
        proben = [freier_punkt(w, 0, zufall) for _ in range(s["basis_proben"] * 3)]
        raus = tuple(pygame.Vector2(min(proben, key=lambda p: p.distance_squared_to(z)))
                     for z in ziele)
        w._schlacht_punkte = raus
        return raus

    def schlacht_basis(self, team: int):
        """Die Basis einer Seite: ROT links, BLAU rechts. None ohne Schlacht."""
        if not self.schlacht or not 0 <= team < 2:
            return None
        return self._schlacht_punkte()[team]

    # ---- Funkwagen (seit 0.34.111, K.FUNKWAGEN) ---------------------------
    @staticmethod
    def _team_von_seite(seite):
        """"team0" -> 0, "team1" -> 1, sonst None."""
        if isinstance(seite, str) and seite in ("team0", "team1"):
            return int(seite[-1])
        return None

    def _funkwagen_aktiv(self, team: int):
        """Die aufgebauten Funkwagen dieser Seite."""
        for b in self.fahrzeuge:
            if (b.art == "funkwagen" and b.aufgebaut and not b.nur_bild and b.emp_rest <= 0.0
                    and self._team_von_seite(fahrzeug_modul.seite_von(b)) == team):
                yield b

    def _funkwagen_team(self, b):
        """Zu welcher Seite ein Funkwagen gehoert (0, 1 oder None). Beim Gast
        kennt der Wagen nur den Fahrer (`team`) und die Basis (`basis_team`,
        ueber die Zusatzwerte der Meldung)."""
        if b.nur_bild:
            if getattr(b, "team", -1) in (0, 1):
                return b.team                      # der Fahrer geht vor
            bt = getattr(b, "basis_team", -1)
            return bt if bt in (0, 1) else None
        return self._team_von_seite(fahrzeug_modul.seite_von(b))

    def funk_stoerer(self, punkt, team: int, ebene: int = 0) -> list:
        """Alle gegnerischen Funkwagen auf STOEREN, in deren Kreis `punkt`
        liegt (seit 0.34.115; beim Gast aus der Fahrzeugliste, darum zaehlt
        `nur_bild` hier nicht)."""
        if team not in (0, 1):
            return []
        liste = []
        for b in self.fahrzeuge:
            if (b.art == "funkwagen" and b.aufgebaut and b.modus == 1 and b.emp_rest <= 0.0
                    and b.ebene == ebene and self._funkwagen_team(b) == 1 - team
                    and b.mast_mitte().distance_to(punkt) <= b.werte["stoeren"]):
                liste.append(b)
        return liste

    def funk_gestoert_bei(self, punkt, team: int, ebene: int = 0) -> bool:
        """Liegt `punkt` im Stoerkreis eines gegnerischen Funkwagens?"""
        return bool(self.funk_stoerer(punkt, team, ebene))

    def funk_gestoert(self, k) -> bool:
        """Kann dieser Kaempfer gerade nicht funken (gestoert)?"""
        return self.funk_gestoert_bei(k.pos, getattr(k, "team", -1), k.ebene)

    def _funk_hoert(self, k, w) -> None:
        """Ein Bot sieht einen Gegner: steht ein Funkwagen seiner Seite in
        Reichweite, geht es ins Funknetz der Seite - der Gegner ist fuer alle
        markiert (nur mit der Regel FUNKSPRUECHE DER BOTS)."""
        team = getattr(k, "team", -1)
        if not self.funk_an or team not in (0, 1) or self.funk_gestoert(k):
            return
        for b in self._funkwagen_aktiv(team):
            if b.ebene == k.ebene and b.mast_mitte().distance_to(k.pos) <= b.werte["funk"]:
                ausruestung_modul.markieren(w, fuer=k.fraktion)
                return

    def funkwagen_schritt(self, dt: float) -> None:
        """Was aufgebaute Funkwagen bewirken: PEILEN markiert, STOEREN stoert."""
        for b in self.fahrzeuge:
            if b.art != "funkwagen" or not b.aufgebaut or b.nur_bild or b.emp_rest > 0.0:
                continue
            b._wirk_rest -= dt
            if b._wirk_rest > 0.0:
                continue
            b._wirk_rest = b.werte["takt"]
            team = self._team_von_seite(fahrzeug_modul.seite_von(b))
            if team is None:
                continue
            eigen, feind = "team%d" % team, "team%d" % (1 - team)
            mitte = b.mast_mitte()
            r = b.radius_wirkung
            for z in list(self.welt.nahe(mitte, r + 60.0, b.ebene)):
                if z is b or not z.lebt:
                    continue
                if b.modus == 0:
                    seite = (fahrzeug_modul.seite_von(z) if getattr(z, "ist_fahrzeug", False)
                             else getattr(z, "fraktion", None))
                    if (seite == feind and getattr(z, "trefferbar", True)
                            and z.pos.distance_to(mitte) <= r):
                        ausruestung_modul.markieren(z, fuer=eigen)
                else:
                    if z.pos.distance_to(mitte) > r:
                        continue
                    seite = (fahrzeug_modul.seite_von(z) if getattr(z, "ist_fahrzeug", False)
                             else getattr(z, "fraktion", None))
                    if getattr(z, "markiert_fuer", "") == feind and seite == eigen:
                        z.markiert_rest = 0.0        # was der Gegner von uns weiss, verfaellt
                    if isinstance(z, ausruestung_modul.Drohne) and z.fraktion == feind:
                        z.emp_treffen(K.EMP["dauer"])
            if b.modus == 1:
                ausruestung_modul.markieren(b, fuer=feind)    # er steht auf ihrer Karte

    # ---- Werfer (seit 0.34.112, K.WERFER) ----------------------------------
    def werfer_ziele(self, team: int) -> list:
        """Wohin die Werfer dieser Seite schiessen duerfen: Orte mit einem
        Radius. (1) Gegner und Fahrzeuge, die jemand der Seite sieht (Blick
        nicht verdeckt, hoechstens `sicht` weit), (2) alles, was fuer die Seite
        markiert ist (Drohne, Horchposten, Funkwagen), (3) die Hotzone.
        Weitere Objectives haengen sich hier an. Gemerkt fuer `pruefen`
        Sekunden."""
        merk = self.__dict__.setdefault("_wz_merk", {})
        jetzt = self.welt.zeit
        alt = merk.get(team)
        if alt is not None and jetzt - alt[0] < K.WERFER["salve"]["pruefen"]:
            return alt[1]
        eigen, feind = "team%d" % team, "team%d" % (1 - team)
        sicht2 = K.WERFER["salve"]["sicht"] ** 2
        # Auf jeder Ebene (seit 0.34.146): wer auf einer Tafel steht, sieht
        # dort und ist dort ein Ziel - Steilfeuer trifft die oberste Ebene.
        # Nur wer unter freiem Himmel steht, ist von oben zu treffen.
        w = self.welt
        freunde = [k for k in self.kaempfer.values()
                   if k.lebt and not k.am_boden and getattr(k, "team", -1) == team]
        gegner = [k for k in self.kaempfer.values()
                  if k.lebt and not k.am_boden and getattr(k, "team", -1) == 1 - team
                  and w.unter_freiem_himmel(k)]
        gegner += [b for b in self.fahrzeuge
                   if b.lebt and not b.kaputt and w.unter_freiem_himmel(b)
                   and fahrzeug_modul.seite_von(b) == feind]
        orte = []
        for g in gegner:
            gesehen = getattr(g, "markiert_rest", 0.0) > 0.0 and getattr(g, "markiert_fuer", "") == eigen
            if not gesehen:
                for f in freunde:
                    if (f.ebene == g.ebene and f.pos.distance_squared_to(g.pos) <= sicht2
                            and self.welt.sicht_frei(f.pos, g.pos, g.ebene)):
                        gesehen = True
                        break
            if gesehen:
                orte.append((pygame.Vector2(g.pos), 0.0))
        if self.regeln.get("zone"):
            orte.append((pygame.Vector2(self.zone_mitte), float(K.ZONE["radius"])))
        merk[team] = (jetzt, orte)
        return orte

    def _werfer_spuren_merken(self) -> None:
        """Wo Aufklaerung fliegt, bleibt eine Weile ein Fleck (seit 0.34.135,
        gewuenscht: "soll das eine gewisse Zeit lang so eine Area
        hinterlassen"). Laeuft beim Gastgeber und beim Gast gleich, aus dem,
        was beide kennen: die grossen Drohnen und Tragschrauber in der Luft."""
        z = K.WERFER["zonen"]
        jetzt = self._zeit
        if jetzt - self.__dict__.get("_wsp_zuletzt", -99.0) < z["spur_takt"]:
            return
        self._wsp_zuletzt = jetzt
        spuren = self.__dict__.setdefault("_werfer_spuren", [])
        spuren[:] = [x for x in spuren if jetzt - x[0] <= z["spur_dauer"]]
        drohnen = getattr(self, "_drohnen_fuer_karte", None)
        if drohnen is not None:
            r = float(K.SCHLACHT["aufklaerung"]["radius"])
            for pos, team in drohnen():
                spuren.append((jetzt, pygame.Vector2(pos), r, team))
        for b in getattr(self, "fahrzeuge", ()):
            if not getattr(b, "ist_heli", False) or b.kaputt or not getattr(b, "in_der_luft", False):
                continue
            team = self._team_von_seite(fahrzeug_modul.seite_von(b))
            if team in (0, 1):
                spuren.append((jetzt, pygame.Vector2(b.pos), float(b.werte["aufklaerung"]), team))

    def werfer_zonen(self, team: int) -> list:
        """[(Ort, Radius, Art)]: wohin die Werfer dieser Seite schiessen
        duerfen (seit 0.34.135). Art "sicht" (um die eigenen Leute, etwas
        weiter als sie sehen), "spur" (wo Aufklaerung war), "punkt"
        (Eroberungspunkte und Hotzone), "feind" (markierte Gegner). Beim
        Gast aus seinen eigenen Daten - so zeigt seine Karte dasselbe."""
        merk = self.__dict__.setdefault("_wzn_merk", {})
        jetzt = self._zeit
        alt = merk.get(team)
        if alt is not None and jetzt - alt[0] < K.WERFER["salve"]["pruefen"]:
            return alt[1]
        self._werfer_spuren_merken()
        z = K.WERFER["zonen"]
        eigen = "team%d" % team
        sicht = float(K.SCHLACHT["karte_sicht"]) + z["sicht_rand"]
        zonen = []
        for k in self.kaempfer.values():
            if not k.lebt:                         # jede Ebene (seit 0.34.146)
                continue
            if getattr(k, "team", -1) == team:
                zonen.append((pygame.Vector2(k.pos), sicht, "sicht"))
            elif (getattr(k, "team", -1) == 1 - team and getattr(k, "markiert_rest", 0.0) > 0.0
                  and getattr(k, "markiert_fuer", "") == eigen):
                zonen.append((pygame.Vector2(k.pos), z["feind"], "feind"))
        for b in getattr(self, "fahrzeuge", ()):
            if (not b.kaputt and getattr(b, "markiert_rest", 0.0) > 0.0
                    and getattr(b, "markiert_fuer", "") == eigen):
                zonen.append((pygame.Vector2(b.pos), z["feind"], "feind"))
        for _t, pos, r, t_team in self.__dict__.get("_werfer_spuren", ()):
            if t_team == team:
                zonen.append((pos, r, "spur"))
        punkte = getattr(self, "front_punkte", None)
        if punkte is not None and getattr(self, "schlachtplan", None) is not None:
            for p_ in punkte():
                zonen.append((pygame.Vector2(p_.pos), K.FRONT["radius"] + z["punkt_rand"], "punkt"))
        if self.regeln.get("zone"):
            zonen.append((pygame.Vector2(self.zone_mitte), float(K.ZONE["radius"]) + z["punkt_rand"], "punkt"))
        merk[team] = (jetzt, zonen)
        return zonen

    def werfer_weite(self) -> float:
        """Wie weit der Werfer reicht: seit 0.34.134 ueber die halbe Karte
        (gewuenscht), mindestens K.WERFER salve weit."""
        e = self.welt.ebene(0)
        return max(float(K.WERFER["salve"]["weit"]), e.pixel_breite * K.WERFER["salve"]["weit_karte"])

    def werfer_pruefen(self, b, team, punkt) -> int:
        """0: dort darf er hinschiessen. 1 zu nah, 2 zu weit, 3 kein gueltiges
        Ziel. Ohne bekannte Seite (Testmodus ohne Team) gilt jeder Punkt."""
        s = K.WERFER["salve"]
        weite = b.rohr_mitte().distance_to(punkt)
        if weite < s["nah"]:
            return 1
        if weite > self.werfer_weite():
            return 2
        if team not in (0, 1):
            return 0
        for ort, r, _art in self.werfer_zonen(team):
            if ort.distance_squared_to(punkt) <= r * r:
                return 0
        return 3

    def werfer_schritt(self, dt: float) -> None:
        for b in self.fahrzeuge:
            if b.art != "werfer" or b.nur_bild or b.kaputt:
                continue
            b._weite = self.werfer_weite()
            s = K.WERFER["salve"]
            for e in list(b.einschlaege):
                e[0] -= dt
                if e[0] <= s["flug"] and not e[3]:
                    e[3] = True
                    self._werfer_start(b, e[4])
                if e[0] <= s["anflug_ton"] and len(e) < 6:
                    # Das Heulen kurz vor dem Einschlag (seit 0.34.143), am
                    # Einschlagort - Warnung fuer alle, die dort stehen.
                    e.append(True)
                    self.welt.klang("werfer_anflug", 0.8, pygame.Vector2(e[1], e[2]), b.ebene)
                if e[0] <= 0.0:
                    b.einschlaege.remove(e)
                    self._werfer_einschlag(b, pygame.Vector2(e[1], e[2]))
            # Die leeren Rohre laden nacheinander wieder (seit 0.34.120).
            for r in list(b.nachladen):
                r[0] -= dt
                if r[0] <= 0.0:
                    b.nachladen.remove(r)
                    b.rohre |= 1 << r[1]
                    self.welt.klang("aufheben", 0.5, b.muendung(r[1]), b.ebene)
            b.bereit = (b.aufgebaut and not b.einschlaege and not b.nachladen and b.rohre == 63)
            k = b.fahrer
            ziel = getattr(k, "ziel", None) if k is not None else None
            team = self._team_von_seite(fahrzeug_modul.seite_von(b))
            b.ziel_grund = 3 if ziel is None or not b.aufgebaut else self.werfer_pruefen(b, team, pygame.Vector2(ziel))
            if b.feuer and b.bereit and b.emp_rest <= 0.0 and k is not None and b.ziel_grund == 0:
                self._werfer_salve(b, pygame.Vector2(ziel), team)

    def _werfer_salve(self, b, punkt, team) -> None:
        s = K.WERFER["salve"]
        b.bereit = False
        # Eine in die Mitte, die anderen im Ring darum (seit 0.34.135, vorher
        # gewuerfelt - das sah oft aus wie eine Linie); abwechselnd ueber den
        # Ring, damit die Einschlaege springen.
        dreh = random.uniform(0.0, 360.0)
        ring = max(1, s["raketen"] - 1)
        folge = [(j * 2) % ring if j * 2 < ring else (j * 2 - ring) | 1 for j in range(ring)]
        for i in range(s["raketen"]):
            if i == 0:
                p = pygame.Vector2(punkt)
            else:
                w = dreh + 360.0 * folge[(i - 1) % ring] / ring
                p = punkt + pygame.Vector2(s["streu"] * s["formation"], 0).rotate(w)
            p += pygame.Vector2(s["wackeln"] * math.sqrt(random.random()), 0).rotate(random.uniform(0.0, 360.0))
            rohr = s["reihenfolge"][i % len(s["reihenfolge"])]
            b.einschlaege.append([s["flug"] + i * s["abstand"], p.x, p.y, False, rohr])
            # Das Rohr laedt wieder, wenn alle gestartet sind und die Pause um ist -
            # eines nach dem anderen, in der Reihenfolge, in der sie leer wurden.
            b.nachladen.append([(s["raketen"] - 1) * s["abstand"] + s["nachladen_ab"] + i * s["nachladen_je"],
                                rohr])
        if hasattr(b.fahrer, "zaehlen"):
            b.fahrer.zaehlen("schuesse", float(s["raketen"]), "werfer")
        # Der Werfer verraet sich (Zeichen auf der Karte der Gegner).
        b.markiert_rest = max(getattr(b, "markiert_rest", 0.0), s["verraten"])
        if team in (0, 1):
            b.markiert_fuer = "team%d" % (1 - team)

    def _werfer_start(self, b, rohr: int) -> None:
        """Eine Rakete verlaesst ihr Rohr (seit 0.34.120): das Rohr ist leer, vorn
        blitzt es, hinten tritt der Rueckstrahl aus (Welt.explosion "werfer_start",
        der Radius ist hier die Richtung des Gestells - so geht es zum Gast)."""
        b.rohre &= ~(1 << rohr)
        pos = b.muendung(rohr)
        # Den Ton spielt seit 0.34.143 effekte.raketenstart ("werfer_start").
        # Seit 0.34.123 traegt der Radius Richtung und Steilheit:
        # Steilheit * 1000 + Richtung (effekte.raketenstart).
        code = int(round(b.erhebung())) * 1000 + int(round(b.gestell_winkel())) % 360
        self.welt.explosion(pos, b.ebene, float(code), "werfer_start", b.fahrer)

    def _werfer_einschlag(self, b, p) -> None:
        s = K.WERFER["salve"]
        # Steilfeuer kommt von oben: es trifft den obersten Boden am Zielort
        # (seit 0.34.146) - Gegner auf einer Tafel, nicht den Fels darunter.
        unten = self.welt.oberste_ebene(p)
        self.welt.explosion(p, unten, 1.0, "einschlag", b.fahrer)
        from . import zerstoerung
        zerstoerung.explosion(self.welt, p, unten, "werfer", b.fahrer)
        self.flaechenschaden(p, unten, s["radius"], s["schaden"], s["fahrzeug"], b.fahrer, "werfer",
                             s["volltreffer"])

    def _werfer_zeichnen_boden(self, flaeche, ebene: int, ecke) -> None:
        """Am Boden (seit 0.34.112): wo Raketen einschlagen - rote Kreise, die
        herunterzaehlen, fuer alle zu sehen - und, wer selbst am Werfer
        steht, der Zeiger mit seinem Streukreis (gruen: gilt, rot: gilt nicht)."""
        s = K.WERFER["salve"]
        mein = None
        ich = self.ich
        w = self.welt
        for b in self.fahrzeuge:
            if b.art != "werfer" or b.kaputt:
                continue
            if ich is not None and ich.im_fahrzeug and ich.pos.distance_squared_to(b.pos) < 9.0:
                mein = b
            for e in b.einschlaege:
                # Auf der Ebene, auf der sie einschlagen (seit 0.34.146).
                if w.oberste_ebene((e[1], e[2])) != ebene:
                    continue
                m = pygame.Vector2(e[1], e[2]) - ecke
                if not (-80 < m.x < flaeche.get_width() + 80 and -80 < m.y < flaeche.get_height() + 80):
                    continue
                r = s["radius"]
                rest = max(0.0, min(1.0, e[0] / s["flug"]))
                from . import effekte
                effekte.warnflaeche(flaeche, m, r, 1.0 - rest)
        zeiger = self.app.eingabe.ziel_welt(self.kamera, ich.pos) if mein is not None else None
        if mein is not None and mein.aufgebaut and w.oberste_ebene(zeiger) == ebene:
            p = zeiger - ecke
            farbe = K.C_TEAL if mein.ziel_grund == 0 else K.C_RED
            pygame.draw.circle(flaeche, farbe, (int(p.x), int(p.y)), int(s["streu"]), 1)
            pygame.draw.line(flaeche, farbe, (p.x - 5, p.y), (p.x + 5, p.y))
            pygame.draw.line(flaeche, farbe, (p.x, p.y - 5), (p.x, p.y + 5))

    def _raketen_zeichnen(self, ziel) -> None:
        """Raketen in der Luft (seit 0.34.123 neu): das kleine Bild
        (art_werfer.rakete), immer in Flugrichtung. Sie verlaesst ihr Rohr in
        dessen Richtung, steigt steil, kippt im Scheitel und stuerzt aufs Ziel
        (eine Bezierkurve: Anfang entlang des Rohrs, Ende im Ziel). Hinten
        brennt der Treibsatz, dahinter bleibt eine Rauchspur stehen
        (effekte.rauchspur); am Boden ein kleiner Schatten."""
        from . import effekte
        from .art_werfer import rakete, rakete_heck
        s = K.WERFER["salve"]
        ecke = self.kamera.ecke
        spur = self.__dict__.setdefault("_raketen_spur", {})
        jetzt = pygame.time.get_ticks() / 1000.0
        noch = set()
        w_, h_ = ziel.get_width(), ziel.get_height()
        for b in self.fahrzeuge:
            # In der Luft sieht man sie von jeder Ebene (seit 0.34.146).
            if b.art != "werfer" or b.kaputt:
                continue
            for e in b.einschlaege:
                if e[0] > s["flug"]:
                    continue
                bahn = self._raketen_bahn(b, e)
                q = max(0.0, min(1.0, 1.0 - e[0] / s["flug"]))
                x, y, z, gieren, kippen = bahn(q)
                schluessel = (id(b), int(e[1]), int(e[2]), e[4])
                noch.add(schluessel)
                # Rauchspur: seit dem letzten Bild alle 0.02 s ein Ballen.
                alt = spur.get(schluessel, q)
                n = int((q - alt) * s["flug"] / 0.02)
                if n > 0 or schluessel not in spur:
                    for i in range(1, min(n, 12) + 1):
                        qx = alt + (q - alt) * i / float(max(1, n))
                        px, py, pz, _g, _k = bahn(qx)
                        if -200 < px - ecke.x < w_ + 200 and -200 < py - pz - ecke.y < h_ + 200:
                            effekte.rauchspur(self.welt, px, py, pz, self.welt.oberste_ebene((px, py)),
                                              int(qx * 1000) + int(e[1]) * 7 + e[4])
                    spur[schluessel] = q
                sx, sy = x - ecke.x, y - ecke.y - z
                if not (-40 < sx < w_ + 40 and -40 < sy < h_ + 40):
                    continue
                gx, gy = x - ecke.x, y - ecke.y
                groesse = 2 + int(min(3, z / 60.0))
                schatten = pygame.Surface((groesse * 2 + 2, groesse + 2), pygame.SRCALPHA)
                pygame.draw.ellipse(schatten, (10, 8, 6, max(30, 110 - int(z * 0.2))), schatten.get_rect())
                ziel.blit(schatten, (int(gx) - groesse - 1, int(gy) - groesse // 2 - 1))
                hx, hy = rakete_heck(gieren, kippen)
                fx, fy = sx + hx, sy + hy
                flacker = 1 + int((jetzt * 37.0 + e[4]) % 2)
                pygame.draw.circle(ziel, (255, 120, 40), (int(fx), int(fy)), 2 + flacker)
                pygame.draw.circle(ziel, (255, 214, 120), (int(fx), int(fy)), 1 + flacker // 2)
                bild = rakete(gieren, kippen)
                ziel.blit(bild, bild.get_rect(center=(int(sx), int(sy))))
                pygame.draw.circle(ziel, (255, 246, 214), (int(fx), int(fy)), 1)
        for k in list(spur):
            if k not in noch:
                del spur[k]

    def _raketen_bahn(self, b, e):
        """Die Flugbahn einer Rakete als Funktion von 0 (Muendung) bis 1 (Ziel):
        (x, y, hoch, Richtung, Kippen). Start ist ihr Rohr beim Abschuss (beim
        Gastgeber gemerkt, beim Gast das Rohr, wie es jetzt steht)."""
        if len(e) > 9:
            p0, g, er = (e[5], e[6], e[7]), e[8], e[9]
        else:
            m = b.muendung(e[4])
            p0 = (m.x, m.y, b.muendung_hoehe(e[4]))
            g = math.radians(b.gestell_winkel())
            er = math.radians(max(10.0, b.erhebung()))
            if len(e) == 5 and e[3] and not b.nur_bild:
                e.extend((p0[0], p0[1], p0[2], g, er))
        ziel = (e[1], e[2], 0.0)
        weit = math.hypot(ziel[0] - p0[0], ziel[1] - p0[1])
        lang = (weit * 0.5) / max(0.2, math.cos(er))
        hoch = min(lang * math.sin(er), 700.0)
        p1 = (p0[0] + math.cos(g) * math.cos(er) * lang, p0[1] + math.sin(g) * math.cos(er) * lang, p0[2] + hoch)

        def punkt(q):
            a, c, d = (1 - q) * (1 - q), 2 * (1 - q) * q, q * q
            pos = [a * p0[i] + c * p1[i] + d * ziel[i] for i in range(3)]
            t = [2 * (1 - q) * (p1[i] - p0[i]) + 2 * q * (ziel[i] - p1[i]) for i in range(3)]
            gieren = math.degrees(math.atan2(t[1], t[0]))
            kippen = -math.degrees(math.atan2(t[2], math.hypot(t[0], t[1])))
            return pos[0], pos[1], pos[2], gieren, kippen
        return punkt

    def lage_melden(self, k, w) -> None:
        self._funk_hoert(k, w)
        self._lage_melden(k, w)

    def _lage_melden(self, k, w) -> None:
        """Ein Bot sieht einen Gegner (seit 0.34.96): in SCHLACHT erfaehrt es
        seine Seite, ohne Funk. Auf ein Raster, damit sich die Wegfelder
        teilen, und je Bot hoechstens alle `melde_takt` Sekunden."""
        if not (self.schlacht or self.LAGE_IMMER) or not 0 <= getattr(k, "team", -1) < 2 or w.ebene != 0:
            return
        s = K.SCHLACHT
        jetzt = self.welt.zeit
        if jetzt - k.__dict__.get("_gemeldet", -99.0) < s["melde_takt"]:
            return
        k._gemeldet = jetzt
        r = s["lage_raster"]
        p = pygame.Vector2((int(w.pos.x // r) + 0.5) * r, (int(w.pos.y // r) + 0.5) * r)
        if not self.welt.frei(p, 10.0, 0):
            p = pygame.Vector2(w.pos)
        liste = self.__dict__.setdefault("_lage", {}).setdefault(k.team, [])
        liste[:] = [e for e in liste if jetzt - e[1] < s["lage_alt"] and e[0] != p][-11:]
        liste.append((p, jetzt))

    def lage_nahe(self, team: int, pos, weite: float):
        """Der naechste frische gemeldete Kampf dieser Seite in `weite`."""
        jetzt = self.welt.zeit
        alt = K.SCHLACHT["lage_alt"]
        beste, abstand = None, weite
        for p, t in self.__dict__.get("_lage", {}).get(team, ()):
            if jetzt - t < alt:
                d = p.distance_to(pos)
                if d < abstand:
                    beste, abstand = p, d
        return beste

    def kampf_zuteilen(self, team: int, wer, pos, weite: float, hoechstens: int):
        """Ein gemeldeter Kampf fuer `wer` (Bot oder Gruppe): der naechste in
        `weite`, zu dem noch nicht `hoechstens` andere unterwegs sind - oder
        None (seit 0.34.133, gewuenscht: "nicht alle Bots zum selben Fight").
        Eine Zusage gilt `zulauf_halten` Sekunden; wer dort kaempft, fragt
        nicht mehr, und dann darf der Naechste nachruecken."""
        s = K.SCHLACHT
        jetzt = self.welt.zeit
        zulauf = self.__dict__.setdefault("_zulauf", {}).setdefault(team, {})
        for schl in list(zulauf):
            zulauf[schl] = {w: t for w, t in zulauf[schl].items() if jetzt - t < s["zulauf_halten"]}
            if not zulauf[schl]:
                del zulauf[schl]
        kandidaten = sorted((p.distance_to(pos), (int(p.x), int(p.y)), p)
                            for p, t in self.__dict__.get("_lage", {}).get(team, ())
                            if jetzt - t < s["lage_alt"] and p.distance_to(pos) <= weite)
        for _d, schl, p in kandidaten:
            dort = zulauf.get(schl, {})
            if wer in dort or len(dort) < hoechstens:
                zulauf.setdefault(schl, {})[wer] = jetzt
                return pygame.Vector2(p)
        return None

    def fahrer_kampf_ziel(self, k):
        """(Ort, 0) des naechsten gemeldeten Kampfs fuer einen Bot am Steuer,
        auch weit weg - oder None (seit 0.34.201, gemeldet: gerufene Wagen
        fuhren irgendwohin, waehrend anderswo grosse Gefechte liefen). Ein
        Wagen ist schnell genug dafuer. Nur mit Lage (SCHLACHT, Testmodus)
        und nicht, wenn die Front ihm ein Ziel gibt."""
        if (not (self.schlacht or self.LAGE_IMMER) or k.fahrzeug is None or self.front_an
                or not 0 <= getattr(k, "team", -1) < 2):
            return None
        s = K.SCHLACHT
        kampf = self.kampf_zuteilen(k.team, k.nummer, k.pos, s["fahrer_weite"], s["kampf_zulauf"])
        return (pygame.Vector2(kampf), 0) if kampf is not None else None

    def vorstoss_ziel(self, k, rnd):
        """Wohin ein Bot in SCHLACHT zieht, wenn er niemanden sieht: erst zur
        Mitte, von dort - oder wenn er schon weiter ist - zur Basis der
        anderen Seite (gewuenscht: "nicht die ganze Map absuchen"). (Ort,
        Ebene) oder None ausserhalb der Schlacht."""
        if self.ueberfall and 0 <= getattr(k, "team", -1) < 2:
            ziel = self.uf_bot_ziel(k)     # UEBERFALL (seit 0.34.195): zu den Zielen der Kolonne
            if ziel is not None:
                return ziel
        if self.konvoi and 0 <= getattr(k, "team", -1) < 2:
            return self.konvoi_ziel(k)     # KONVOI (seit 0.34.176): zum Wagen
        if self.sturmlandung and 0 <= getattr(k, "team", -1) < 2:
            return self.sturm_ziel(k)      # STURMLANDUNG (seit 0.34.178): zu den Masten
        if self.mechkoenig and 0 <= getattr(k, "team", -1) < 2:
            ziel = self.mk_bot_ziel(k)     # MECHKOENIG (seit 0.34.181): zum Mech
            if ziel is not None:
                return ziel
        if self.stellung and getattr(k, "st_welle", False) and k.fahrzeug is None:
            ziel = self.stellung_ziel(k)   # STELLUNG (seit 0.34.181): zur Festung
            if ziel is not None:
                return ziel
        an = self.schlacht or bool(self.__dict__.get("vorstoss_an"))   # Testmodus
        if not 0 <= getattr(k, "team", -1) < 2:
            return None
        s = K.SCHLACHT
        kampf = self.fahrer_kampf_ziel(k)
        if kampf is not None:
            return kampf
        if not an:
            return None
        if self.front_an:
            # Front (seit 0.34.131): am Steuer zum Ziel, das die Seite braucht;
            # zu Fuss ohne Gruppe zum naechsten Ziel der Front.
            if k.fahrzeug is not None:
                ort = self.front_fahrziel(k)
                if ort is not None:
                    return pygame.Vector2(ort), 0
            else:
                plan = self.__dict__.get("_front_plan", {}).get(k.team)
                if plan:
                    orte = [self._ziel_ort(z)[0] for z in plan]
                    orte = [o for o in orte if o is not None]
                    if orte:
                        return pygame.Vector2(min(orte, key=lambda o: o.distance_squared_to(k.pos))), 0
        basis_l, basis_r, mitte = self._schlacht_punkte()
        feind = 1 if k.team == 0 else 0
        feind_ort = (basis_l, basis_r)[feind]
        # Viele Bots: jeder in seinem Abschnitt der Front (seit 0.34.96).
        spur = None
        if sum(1 for x in self.kaempfer.values() if x.team == k.team and x.ist_bot) > s["front_ab"]:
            spur = k.nummer % s["spuren"]
        # "An der Mitte" heisst: an der Mitte seines Abschnitts (seit 0.34.133).
        # Vorher galt die Kartenmitte - wer in einem aeusseren Abschnitt seine
        # Mitte erreichte, bekam dasselbe Ziel immer wieder und blieb dort.
        if spur is not None:
            mitte = self._schlacht_ziele(spur)[2][0]
            feind_ort = self._schlacht_ziele(spur)[feind][0]
        wahl = 2
        if (k.ebene == 0 and k.pos.distance_to(mitte) < s["mitte_nah"]) \
                or k.pos.distance_to(feind_ort) < mitte.distance_to(feind_ort):
            wahl = feind
        # Stosstrupps (seit 0.34.133): ein Teil zieht in seinem Abschnitt
        # gleich zur Basis der anderen, statt erst zur Mitte - so wird an
        # verschiedenen Stellen und in verschiedener Tiefe gekaempft.
        if ((k.nummer * 2654435761) % 1000) / 1000.0 < s["stosstrupp"]:
            wahl = feind
        # Aus wenigen festen Punkten je Ziel: jedes neue Ziel kostet ein
        # eigenes Wegfeld (wege.feld_zu), und auf STAUBTAL ist eines teuer -
        # mit einem eigenen Punkt je Bot ging gemessen die Haelfte der Zeit
        # eines Schritts in die Wegsuche.
        # Ein gemeldeter Kampf in der Naehe geht vor (seit 0.34.96, ohne Funk).
        if self.schlacht or self.LAGE_IMMER:
            # Nur, solange noch nicht genug dorthin unterwegs sind (seit 0.34.133).
            kampf = self.kampf_zuteilen(k.team, k.nummer, k.pos, s["lage_weite"], s["kampf_zulauf"])
            if kampf is not None:
                return pygame.Vector2(kampf), 0
        ziele = self._schlacht_ziele(spur)[wahl]
        return pygame.Vector2(ziele[rnd.randrange(len(ziele))]), 0

    def _schlacht_ziele(self, spur=None) -> tuple:
        """Je Basis und fuer die Mitte ein paar freie Punkte darum herum
        (K.SCHLACHT ziele_je, streuung) - mit `spur` in diesem Abschnitt der
        Front, quer versetzt. Gemerkt je Welt."""
        w = self.welt
        merk = w.__dict__.setdefault("_schlacht_ziele", {})
        hit = merk.get(spur)
        if hit is not None:
            return hit
        s = K.SCHLACHT
        zufall = random.Random(9501 + (0 if spur is None else spur + 1))
        hoehe = w.ebene(0).pixel_hoehe
        raus = []
        # Seit 0.34.133 ueber drei Viertel der Kartenhoehe verteilt (vorher
        # fest 620 px je Abschnitt: auf STAUBTAL - OFFEN lagen alle Abschnitte
        # in gut einem Drittel der Hoehe, und gemessen standen drei Viertel
        # einer Seite in einem Knaeuel) - und die Mitte jedes Abschnitts in
        # anderer Tiefe: man trifft sich nicht auf einer Linie.
        abstand = max(s["spur_abstand"], hoehe * 0.75 / max(1, s["spuren"] - 1))
        for nr, anker in enumerate(self._schlacht_punkte()):
            if spur is not None:
                quer = (spur - (s["spuren"] - 1) / 2.0) * abstand
                tiefe = (((spur * 7) % 3) - 1) * s["spur_tiefe"] if nr == 2 else 0.0
                anker = pygame.Vector2(anker.x + tiefe, max(200.0, min(hoehe - 200.0, anker.y + quer)))
            punkte = []
            for _ in range(200):
                if len(punkte) >= s["ziele_je"]:
                    break
                p = anker + pygame.Vector2(zufall.uniform(-1.0, 1.0),
                                           zufall.uniform(-1.0, 1.0)) * s["streuung"]
                if w.frei(p, 12.0, 0):
                    punkte.append(pygame.Vector2(p))
            if not punkte:
                # Kein freier Punkt im Abschnitt: der naechste freie der Karte.
                proben = [freier_punkt(w, 0, zufall) for _ in range(120)]
                punkte = [min(proben, key=lambda p: p.distance_squared_to(anker))]
            raus.append(punkte)
        merk[spur] = tuple(raus)
        return merk[spur]

    @property
    def pausiert(self) -> bool:
        """Wird gerade nicht gespielt, obwohl die Welt weiterlaeuft?

        Zwei Faelle: das eigene Menue ist auf, oder eine andere Szene
        liegt darueber - Ausruestung, Konto. In beiden darf die Figur
        nicht laufen und nicht schiessen, sonst steht man im Menue und
        wird nebenbei erschossen, waehrend der Finger noch auf der Taste
        liegt.
        """
        if self.menue is not None or self.sequenz_haelt:
            return True
        # Gefragt wird nach dem Stapel und nicht nach `app.oben`: in den
        # Pruefungen laeuft ein Gefecht auch mal ganz ohne Stapel, und
        # das darf es nicht laehmen.
        stapel = getattr(self.app, "stapel", [])
        return self in stapel and stapel[-1] is not self

    # ---- Touch-Steuerung (touch.py, seit 0.34.20) ------------------------
    @property
    def touch_spielt(self) -> bool:
        """Gehoeren die Finger gerade der Steuerung? Nicht im Menue, nicht
        in der Admin-Zeile und nicht vor der Tafel einer falschen Version -
        dort tippt man auf Eintraege."""
        return (not self.pausiert and self._admin_zeile is None
                and self.versionsfehler is None and self.ich is not None)

    def touch_mitte(self):
        """Wo die eigene Figur auf dem Bild steht - von dort aus zielt der
        rechte Stick."""
        if self.ich is None:
            return None
        return self.kamera.zu_bild(self.ich.pos)

    def touch_hotbar(self) -> list:
        """Wo die Plaetze der Hotbar stehen - antippen waehlt die Waffe."""
        if self.ich is None or self.ich.im_fahrzeug:
            return []
        return self.hud.hotbar_plaetze(len(K.ALLES_GRUPPEN) if self.gruppen_hotbar
                                       else len(self.ich.waffen))

    def touch_waffen(self) -> tuple:
        """(welche Waffe gerade, wie viele) - fuer den Knopf WFF."""
        if self.ich is None:
            return 0, 1
        if self.gruppen_hotbar:
            # WFF (Touch) geht seit 0.34.87 von Gruppe zu Gruppe; in der
            # Gruppe schaltet erneutes Antippen ihres Feldes weiter.
            return max(0, self.gruppe_von(self.ich.waffe_name)), len(K.ALLES_GRUPPEN)
        return int(self.ich.waffe), max(1, len(self.ich.waffen))

    @property
    def mit_rpg(self) -> bool:
        return bool(self.rpg_an)

    @property
    def mit_loadouts(self) -> bool:
        """Ob Loadouts gelten - das eigene oder eines fuer alle."""
        return self.loadout_regel in ("eigenes", "gleich")

    def bot_staerke(self, k) -> tuple:
        """(Zielfehler, Reaktionszeit) als Faktor fuer diesen Bot (seit
        0.34.179): in den Spielarten mit Stufen aus der Schwierigkeit, in
        STELLUNG nur fuer die Angreifer (die Kameraden bleiben, wie sie sind)."""
        if not getattr(self, "regeln", {}).get("stufen") or not getattr(k, "ist_bot", False):
            return 1.0, 1.0
        if (self.stellung or self.ueberfall) and getattr(k, "team", -1) == 0:
            return 1.0, 1.0
        s = getattr(self, "stufe", None) or K.SCHWIERIGKEIT[K.SCHWIERIGKEIT_VORGABE]
        return float(s.get("bot_fehler", 1.0)), float(s.get("bot_reaktion", 1.0))

    def _umfeld(self) -> dict:
        """Was es fuer die Regeln nur hier gibt: Loadouts und Karten.

        Die Loadouts sind die des Gastgebers - aus ihnen waehlt er das eine,
        das bei "eines fuer alle" jeder traegt.
        """
        konto = getattr(self.app, "konto", None)
        # Wie viele Menschen da sind (seit 0.34.179): fuer die empfohlene
        # Schwierigkeit im Menue und in der Lobby.
        menschen = sum(1 for k in getattr(self, "kaempfer", {}).values() if not getattr(k, "ist_bot", False))
        return {"loadouts": list(konto.loadouts) if konto is not None else [],
                "karten": welt_modul.karten_liste(), "menschen": max(1, menschen)}

    def _regeln_setzen(self, d: dict) -> None:
        """Eine Regelsammlung in die Felder des Gefechts uebernehmen.

        Die Felder bleiben, weil der ganze Rest des Gefechts sie liest -
        `self.knapp` an vierzig Stellen durch `self.regelwerk["knapp"]` zu
        ersetzen, braechte nichts ausser Gelegenheiten fuer Tippfehler.
        Die Karte gehoert nicht hierher: sie zu wechseln heisst, eine Welt
        zu laden, und das macht `_karte_wechseln`.
        """
        self.regelwerk = dict(d)
        self.modus = d["modus"]
        self.regeln = K.MODI[self.modus]
        self.ende_art = d["ende_art"]
        self.ende_wert = float(d["ende_wert"])
        self.knapp = bool(d["knapp"])
        self.schutz_an = bool(d["schutz"])
        self.start_medkits = int(d["medkits"])
        self.medkits_spawnen = bool(d["medkit_spawn"])
        self.runden_anzahl = int(d["runden"])
        # Gelten Loadouts? "eigenes": jeder traegt seine zwei Waffen und
        # seine Wurfwaffe. "alles": jeder hat alles. "gleich": alle tragen
        # das eine, das der Gastgeber gewaehlt hat (loadout_nr).
        self.loadout_regel = d["loadouts"]
        self.loadout_nr = int(d["loadout_nr"])
        self.faehigkeiten_regel = bool(d.get("faehigkeiten", False))
        self.klasse_pflicht = bool(d.get("klasse_pflicht", False))
        self.rpg_an = bool(d["rpg"])
        self.rpg_lenkung = bool(d["rpg_lenkung"])
        self.mg_schub = bool(d.get("mg_schub", False))
        for k in getattr(self, "kaempfer", {}).values():
            k.mg_schub = self.mg_schub
        try:
            self.magazine = max(1, min(K.MUNITION["magazine_hoechstens"],
                                       int(d.get("magazine", K.MUNITION["magazine"]))))
        except (TypeError, ValueError):
            self.magazine = K.MUNITION["magazine"]
        self.schwierigkeit = d["schwierigkeit"]
        self.stufe = K.SCHWIERIGKEIT[self.schwierigkeit]
        self.bosse_an = bool(d["bosse"])
        self.huegel_zeit = float(d["huegel_zeit"])
        self.huegel_verfall = bool(d["huegel_verfall"])
        try:
            self.lauf_faktor = max(0.5, min(2.0, float(d.get("lauftempo", 100)) / 100.0))
        except (TypeError, ValueError):
            self.lauf_faktor = 1.0

    def _fest_loadout(self) -> dict | None:
        """Das Loadout, das bei "eines fuer alle" jeder traegt.

        Beim Gastgeber aus seinem Konto, mit der Nummer aus den Regeln.
        Gibt es die Nummer nicht mehr - er hat eines geloescht -, nimmt er
        sein gewaehltes; ohne Konto gibt es keines, und dann hat eben
        jeder alles.
        """
        konto = getattr(self.app, "konto", None)
        if konto is None or not konto.loadouts:
            return None
        if 0 <= self.loadout_nr < len(konto.loadouts):
            return dict(konto.loadouts[self.loadout_nr])
        return dict(konto.loadout)

    def _loadout_fuer(self, k, angemeldet=None) -> dict | None:
        """Was ein Kaempfer tragen soll, oder None fuer "alles".

        `angemeldet` ist das Loadout, das ein Gast beim Verbinden
        mitgeschickt hat; beim Gastgeber selbst gilt sein aktuelles.
        """
        if self.loadout_regel == "gleich":
            return self._mit_klasse(self._fest_loadout())
        if self.loadout_regel == "eigenes":
            if k is not None and k is self.ich:
                return self._mit_klasse(self.mein_loadout())
            return self._mit_klasse(angemeldet if angemeldet is not None else getattr(
                k, "loadout", None))
        return None

    def _mit_klasse(self, lo):
        """KLASSE PFLICHT (seit 0.34.91): ein Satz ohne Klasse bekommt
        K.KLASSE_PFLICHT_ERSATZ - mit seinen Waffen, soweit sie passen.
        Bots ohne Klasse bleiben, wie sie sind: sie waehlen nicht."""
        if (not lo or not getattr(self, "klasse_pflicht", False)
                or lo.get("klasse") or lo.get("name") == "BOT"):
            return lo
        neu = konto_modul.loadout_saeubern(dict(lo, klasse=K.KLASSE_PFLICHT_ERSATZ))
        return neu or lo

    def mein_loadout(self) -> dict | None:
        """Das eigene Loadout, oder None, wenn es keines gibt.

        Ohne Konto gibt es trotzdem eines: die Vorlagen stehen auch dem
        offen, der sich nie angemeldet hat. Ein Spiel, das ohne Anmeldung
        nur mit halber Ausruestung laeuft, waere eine Zumutung.
        """
        konto = getattr(self.app, "konto", None)
        if konto is None:
            return None
        return konto.loadout

    def mein_aussehen(self) -> str:
        """Das eigene Aussehen aus den Einstellungen (Menue AUSRUESTUNG,
        seit 0.34.60), leer fuer die alte Figur."""
        opt = getattr(self.app, "opt", None)
        if opt is None:
            return ""
        sk = figuren.saeubern(opt["aussehen"])
        # Eine Figur aus dem Shop nur, wenn sie einem gehoert.
        return "" if sk in laden.WAREN and not laden.hat(opt, sk) else sk

    def meine_zier(self) -> tuple:
        """Was man aus dem Demo-Shop angelegt hat (laden.meine_zier)."""
        return laden.meine_zier(getattr(self.app, "opt", None))

    @property
    def schutz_zeit(self) -> float:
        """Sekunden Unverwundbarkeit nach dem Einstieg, 0 wenn abgeschaltet.

        Gegen Spawnkilling: wer gerade erst eingestiegen ist, soll nicht
        von jemandem erledigt werden, der schon zielt. Abschaltbar, weil
        man den Schutz bei zweien auf einer kleinen Karte auch ausnutzen
        kann - man laeuft geschuetzt ins Gefecht.
        """
        return K.GEFECHT["schutz"] if self.schutz_an else 0.0

    def _team_fuer(self, wunsch: int = -1) -> int:
        """In welche Mannschaft ein Neuer kommt.

        Wer sich beim Starten eine ausgesucht hat, bekommt sie - aber nur,
        solange sie dadurch nicht groesser wird als die andere. Sonst
        stehen am Ende vier gegen einen, weil sich alle dieselbe Seite
        gewuenscht haben, und das Gefecht ist vorbei, bevor es anfaengt.

        Ohne Wunsch geht es in die kleinere Mannschaft. Ausgleichend statt
        abwechselnd: wer geht, hinterlaesst sonst eine Luecke, die nie
        wieder gefuellt wird.
        """
        if not self.mit_teams:
            return -1
        if self.stellung or self.ueberfall:
            return 0              # STELLUNG (seit 0.34.173), UEBERFALL (0.34.195): alle Menschen in ROT
        groessen = [0] * len(K.TEAMS["namen"])
        for k in self.kaempfer.values():
            if 0 <= k.team < len(groessen):
                groessen[k.team] += 1
        if 0 <= wunsch < len(groessen) and groessen[wunsch] <= min(groessen):
            return wunsch
        return groessen.index(min(groessen))

    def _teams_ausgleichen(self) -> None:
        """Bringt die Mannschaften ins Gleichgewicht, ohne sie zu wuerfeln.

        **Hier lag ein Fehler, der bei vier Leuten drei in dieselbe
        Mannschaft steckte.** Der alte Weg setzte beim Rundenstart fuer
        jeden einzeln `k.team = self._team_fuer()` - und `_team_fuer`
        zaehlt die Mannschaftsgroessen aus den Werten, die *gerade* an den
        Kaempfern stehen. Waehrend der Schleife sind das teils die alten,
        teils die neuen. Aus [0,0,1,1] wurde dadurch [0,0,0,1]:

            k0: Groessen [2,2] -> kleinste ist 0 -> bleibt 0
            k1: Groessen [2,2] -> kleinste ist 0 -> bleibt 0
            k2: Groessen [2,2] -> kleinste ist 0 -> **wechselt zu 0**
            k3: Groessen [3,1] -> kleinste ist 1 -> bleibt 1

        Je nach Ausgangslage ging es gut oder nicht - genau deshalb trat
        es "manchmal" auf.

        Jetzt bleibt jede Einteilung erhalten, die der Gastgeber vorgenommen
        hat, und ausgeglichen wird nur, wenn eine Mannschaft wirklich zu
        gross ist. Verschoben werden dann die zuletzt Hinzugekommenen -
        wer schon laenger dabei ist, behaelt seine Seite.
        """
        if not self.mit_teams:
            return
        anzahl = len(K.TEAMS["namen"])
        # Nur Menschen: Bots stellt `_bots_fuehren` danach dorthin, wo sie
        # fehlen (seit 0.34.26). Vorher wurden auch sie verschoben, und ein
        # Bot, den der Gastgeber fest in ROT haben wollte, landete in BLAU.
        leute = sorted((k for k in self.kaempfer.values()
                        if not getattr(k, "ist_bot", False)),
                       key=lambda k: k.nummer)
        if self.stellung or self.ueberfall:
            for k in leute:
                k.team = 0        # STELLUNG, UEBERFALL: alle Menschen in ROT, BLAU sind die Wellen / die Kolonne
            return
        # Wer noch keine Mannschaft hat - etwa, weil er aus der Lobby kommt,
        # wo es keine gibt -, bekommt zuerst die, die er sich beim
        # Verbinden gewuenscht hat, und sonst die kleinere. Vorher landeten
        # alle erst in der ersten und wurden dann nach Nummer verschoben;
        # der Wunsch ging dabei verloren.
        ohne = []
        for k in leute:
            if 0 <= k.team < anzahl:
                continue
            wunsch = getattr(k, "team_wunsch", -1)
            if 0 <= wunsch < anzahl:
                k.team = wunsch
            else:
                ohne.append(k)
        for k in ohne:
            groessen = [sum(1 for x in leute if x.team == i)
                        for i in range(anzahl)]
            k.team = groessen.index(min(groessen))
        # So lange den Groessten verkleinern, bis der Unterschied hoechstens
        # eins ist. Das endet immer, weil jeder Schritt ihn verringert.
        # Wen der Gastgeber im Team-Manager eingeteilt hat (`team_fest`),
        # der bleibt, wo er ist - auch wenn es dann ungleich steht. Das hat
        # er so gewollt.
        for _ in range(len(leute) + 1):
            gruppen = [[k for k in leute if k.team == i] for i in range(anzahl)]
            groesste = max(range(anzahl), key=lambda i: len(gruppen[i]))
            kleinste = min(range(anzahl), key=lambda i: len(gruppen[i]))
            if len(gruppen[groesste]) - len(gruppen[kleinste]) <= 1:
                break
            frei = [k for k in gruppen[groesste] if not getattr(k, "team_fest", False)]
            if not frei:
                break
            frei[-1].team = kleinste

    def _fraktion_fuer(self, nummer: int, team: int = -1) -> str:
        """Wer wen treffen kann.

        In pvp und pvpve ist jeder sein eigener Feind. In pve teilen sich
        alle eine Fraktion, damit man die eigenen Leute nicht abschiesst.
        Mit Mannschaften gehoert die Fraktion dem Team - so trifft man den
        Nebenmann nicht, den Gegner aber schon.
        """
        if self.mit_teams and team >= 0:
            return "team%d" % team
        if self.regeln["beute"]:
            return "kaempfer%d" % nummer
        return "mannschaft"

    def _dazu(self, nummer: int, name: str, wunsch: int = -1,
              loadout=None) -> Kaempfer:
        team = self._team_fuer(wunsch)
        pos = self._einstiegsort(team)
        angemeldet = dict(loadout) if loadout else None
        if self.loadout_regel == "gleich":
            loadout = self._fest_loadout()
        loadout = self._mit_klasse(loadout) if self.mit_loadouts else loadout
        k = Kaempfer(pos, 0, nummer, netz.name_saeubern(name),
                     self._fraktion_fuer(nummer, team), knapp=self.knapp,
                     team=team,
                     loadout=loadout if self.mit_loadouts else None)
        # Was er selbst mitgebracht hat, bleibt gemerkt - auch in einer
        # Runde, in der alle dasselbe tragen. Danach bekommt er es zurueck.
        k.angemeldet = angemeldet
        # Ebenso sein Mannschaftswunsch: in der Lobby gibt es keine
        # Mannschaften, der Wunsch soll aber in der ersten Teamrunde gelten.
        k.team_wunsch = int(wunsch)
        self._regeln_anlegen(k)
        k.unverwundbar = self.schutz_zeit
        k.medkits = self.start_medkits
        self.kaempfer[nummer] = k
        self.welt.dazu(k)
        self._namen_merken(k)
        # Bots gleich neu zaehlen: ein Mensch mehr heisst ein Bot weniger,
        # und das nicht erst in einer Sekunde (seit 0.34.18).
        self._bots_rest = 0.0
        return k

    def _rpg_regeln(self) -> None:
        """Jedem Kaempfer sagen, ob sein Werfer lenken darf.

        Der Gastgeber entscheidet das, nicht die Figur - sonst haette ein
        Gast mit geaenderter Datei eine Lenkung, die in dieser Runde gar
        nicht gilt.
        """
        for k in self.kaempfer.values():
            k.lenkbar = self.rpg_lenkung

    def _loadout_anlegen(self, k: Kaempfer) -> None:
        """Dem Kaempfer die Waffen geben, die gerade fuer ihn gelten.

        Ohne Loadout-Regel bekommt jeder alles zurueck - auch dann, wenn
        die Runde vorher mit Loadouts lief. Sonst liefe jemand nach einem
        Regelwechsel mit drei Plaetzen herum, waehrend alle anderen sechs
        haben.
        """
        if k.ist_bot:
            self._bot_loadout_anlegen(k)
            return
        if self.mit_loadouts:
            # Der Gastgeber kennt das Loadout jedes Gastes von dessen
            # Anmeldung; sein eigenes holt er sich frisch, damit eine
            # Aenderung im Menue ankommt. Bei "eines fuer alle" ist es fuer
            # jeden dasselbe - das eigene bleibt dabei an der Figur
            # gemerkt (`angemeldet`), damit es nach einer solchen Runde
            # wieder da ist.
            lo = self._loadout_fuer(k, getattr(k, "angemeldet", None))
            plaetze = konto_modul.hotbar_aus_loadout(lo) if lo else []
        else:
            lo = None
            # Jeder hat alles - seit 0.34.85 wirklich alles (K.ALLES_GRUPPEN),
            # dazu jedes Werkzeug auf C.
            plaetze = K.alles_waffen()
        k.alle_werkzeuge = not self.mit_loadouts
        if not plaetze or plaetze == k.waffen:
            self._nahkampf_setzen(k, lo)
            return
        k.loadout = dict(lo) if self.mit_loadouts and lo else None
        self._nahkampf_setzen(k, lo)
        k.schwer = ""            # eine gerufene Waffe ist mit dem neuen Satz weg
        k.waffen = plaetze
        k.waffe = 0
        k.magazin = {w: K.WAFFEN[w]["magazin"] for w in plaetze}
        k.vorrat = {w: k.vorrat_voll(w) for w in plaetze}
        klassen_modul.anwenden(k)

    def _nahkampf_setzen(self, k: Kaempfer, lo) -> None:
        """Die Waffe auf F aus dem Loadout (seit 0.34.96). Ohne Loadouts das
        eigene, wenn der Spieler eines gemeldet hat; sonst das Brecheisen."""
        if lo is None:
            lo = getattr(k, "angemeldet", None)
        nk = (lo or {}).get("nahkampf") if isinstance(lo, dict) else None
        k.nahkampf_waffe = nk if nk in K.NAHKAMPF["waehlbar"] else K.NAHKAMPF["waffe"]

    def _lobby_umruesten(self, k: Kaempfer) -> None:
        """In der Lobby gilt eine neue Ausruestung sofort (seit 0.34.79).

        Auch wenn nur die Klasse wechselt und die Waffen dieselben bleiben
        - `_loadout_anlegen` haette dann nichts zu tun und die Klasse
        bliebe die alte. Nur beim Gastgeber; im Gefecht wartet eine
        Aenderung weiter bis zum naechsten Einstieg.
        """
        if not self.ist_gastgeber or not self.in_lobby or not self.mit_loadouts:
            return
        if k is None or k.ist_bot:
            return
        lo = self._loadout_fuer(k, getattr(k, "angemeldet", None))
        if lo:
            k.loadout = dict(lo)
        self._loadout_anlegen(k)
        klassen_modul.anwenden(k)

    def _regeln_anlegen(self, k: Kaempfer) -> None:
        """Was die Spielart am einzelnen Kaempfer aendert."""
        # Werkzeuge fuer alle (seit 0.34.85): ohne Loadouts jedes, mit
        # Loadouts nur die Faehigkeit der Klasse. Bots nutzen C nicht.
        k.alle_werkzeuge = not self.mit_loadouts and not k.ist_bot
        # In SCHLACHT hilft man auf (seit 0.34.96: es bringt Punkte), ohne
        # dass die Runde endet, wenn alle liegen.
        k.revive_an = self.regeln["revive"] or self.schlacht
        k.mg_schub = getattr(self, "mg_schub", False)
        if self.regeln["runden"]:
            k.boden_zeit = K.VERSUS["boden_zeit"]
            k.revive_dauer = K.VERSUS["revive_dauer"]

    def _einstiegszonen_waehlen(self) -> None:
        """Legt fuer jede Mannschaft **eine** Seite der Karte fest.

        Vorher suchte jeder Einstieg neu nach "weit weg von den Gegnern,
        nahe bei den eigenen". Das ergab von Runde zu Runde andere Seiten,
        und mitten in der Runde wanderten die Mannschaften ueber die Karte,
        weil sich die Lage der Lebenden staendig aendert.

        Jetzt werden einmal je Runde zwei Ankerpunkte gesucht, die so weit
        wie moeglich auseinanderliegen, und jede Mannschaft bekommt einen.
        Der gilt die ganze Runde. Man weiss dadurch, wo die eigenen Leute
        einsteigen und aus welcher Richtung die anderen kommen - und genau
        das macht eine Karte lesbar.
        """
        anzahl = len(K.TEAMS["namen"])
        self.einstiegszonen = []
        if not self.mit_teams:
            return
        if self.schlacht:
            # SCHLACHT: fest links und rechts, jede Runde gleich.
            basen = self._schlacht_punkte()[:2]
            for i in range(anzahl):
                self.einstiegszonen.append(pygame.Vector2(basen[i % 2]))
            return
        # Kandidaten sammeln und das Paar mit dem groessten Abstand nehmen.
        punkte = [freier_punkt(self.welt, 0, self.rnd)
                  for _ in range(K.GEFECHT["zonen_proben"])]
        beste, bester_wert = None, -1.0
        for i, a in enumerate(punkte):
            for b in punkte[i + 1:]:
                d = a.distance_squared_to(b)
                if d > bester_wert:
                    beste, bester_wert = (a, b), d
        if beste is None:
            beste = (freier_punkt(self.welt, 0, self.rnd),
                     freier_punkt(self.welt, 0, self.rnd))
        for i in range(anzahl):
            self.einstiegszonen.append(pygame.Vector2(beste[i % 2]))

    def _einstiegsort(self, team: int = -1, ausser=None) -> pygame.Vector2:
        """Ein freier Platz zum Einsteigen.

        `ausser` ist der Kaempfer, der gerade eingesetzt wird. Er muss
        heraus, und das war ein echter Fehler: beim Rundenstart wird
        `lebt` gesetzt, *bevor* der Platz gesucht wird. Der Gastgeber zaehlte
        sich dadurch selbst zu den "eigenen Leuten", in deren Naehe man
        einsteigen soll - und stand prompt wieder da, wo er in der Runde
        davor gestanden hatte.

        Mit Mannschaften wird in der Zone der eigenen Mannschaft gesucht
        (siehe `_einstiegszonen_waehlen`), sonst einfach weit weg von allen
        anderen.
        """
        if self.in_lobby:
            platz = self._lobby_einstieg(ausser)
            if platz is not None:
                return platz
        if ausser is not None and 0 <= team < 2 and self.front_an:
            # Front (seit 0.34.131): am gewaehlten Einstieg, Bots nach Plan.
            return self.front_einstiegsort(ausser)
        eigene = [k.pos for k in self.kaempfer.values()
                  if k.lebt and k is not ausser and team >= 0 and k.team == team]
        fremde = [k.pos for k in self.kaempfer.values()
                  if k.lebt and k is not ausser and (team < 0 or k.team != team)]
        anker = None
        if self.mit_teams and 0 <= team < len(self.einstiegszonen):
            anker = self.einstiegszonen[team]
        if self.schlacht and anker is not None:
            # SCHLACHT (seit 0.34.95): in der eigenen Basis, nicht irgendwo
            # in ihrer Richtung - die Karte ist zu gross fuer Zufall.
            umkreis = K.SCHLACHT["spawn_umkreis"]
            for _ in range(80):
                p = anker + pygame.Vector2(self.rnd.uniform(-1.0, 1.0),
                                           self.rnd.uniform(-1.0, 1.0)) * umkreis
                if not self.welt.frei(p, 12.0, 0):
                    continue
                if min((p.distance_to(q) for q in fremde), default=9999.0) < 160.0:
                    continue
                return p

        bester, bester_wert = None, -1e18
        for _ in range(K.NETZ["hoechstens"] * 6):
            p = freier_punkt(self.welt, 0, self.rnd)
            zu_fremd = min((p.distance_to(q) for q in fremde), default=9999.0)
            if not self.mit_teams:
                if zu_fremd > K.GEFECHT["abstand"]:
                    return p
                continue
            zu_eigen = min((p.distance_to(q) for q in eigene), default=0.0)
            # Die eigene Zone zaehlt am meisten - sie haelt die Seite fest.
            # Abstand zu den Gegnern und Naehe zu den eigenen Leuten
            # entscheiden nur noch darueber, wo *innerhalb* der Zone.
            zur_zone = p.distance_to(anker) if anker is not None else 0.0
            wert = (-zur_zone * K.GEFECHT["zonen_zug"]
                    + zu_fremd * 0.35 - zu_eigen * 0.2)
            if wert > bester_wert:
                bester, bester_wert = p, wert
        return bester if bester is not None else freier_punkt(self.welt, 0, self.rnd)

    # ---- Eingabe ------------------------------------------------------
    # Einmalige Tastendruecke - Nachladen, Medkit, Zielhilfe, Waffenwahl -
    # werden **beim Ereignis** aufgehoben und nicht im Zeitschritt.
    #
    # Das ist kein Stil, das behebt einen Fehler. Die Ereignisschleife
    # laeuft je Bild und loescht dabei alles, was "gerade gedrueckt" ist.
    # Der Zeitschritt laeuft aber nur, wenn genug Zeit aufgelaufen ist -
    # bei 120 Schritten je Sekunde und unbegrenzter Bildrate gibt es reihum
    # Bilder ganz ohne Schritt. Wer in einem solchen Bild eine Taste
    # drueckt, dessen Druck sieht der Zeitschritt nie.
    #
    # Gemessen, mit der Schleife aus core.laufen:
    #
    #      60 Bilder/s    0 Prozent der Bilder ohne Schritt
    #     144 Bilder/s   17 Prozent
    #     300 Bilder/s   60 Prozent
    #
    # Und die Bildrate ist am Anfang einer Runde am hoechsten, weil noch
    # wenig auf der Karte steht. Genau deshalb ging Z "bei den ersten paar
    # Klicks" nicht - und Nachladen und Waffenwechsel ebenso, nur faellt es
    # dort weniger auf, weil man es sofort noch einmal drueckt.

    # Tasten, die als einzelner Druck zum Gastgeber gehen. An einer
    # Stelle, weil es sie zweimal braucht (Ereignis und Rueckfallebene) -
    # und eine Taste, die in der einen Liste steht und in der anderen
    # fehlt, geht genau dann nicht, wenn es darauf ankommt.
    DRUECKE = ("nachladen", "heilen", "tracer", "tracer_weit",
               "nahkampf", "feuermodus", "dash", "faehigkeit", "werkzeug", "granate")

    def _knopf_merken(self, taste) -> None:
        """Einen Tastendruck aufheben, bis das naechste Paket rausgeht."""
        tabelle = self.app.eingabe.tabelle
        # Was hier als Ereignis ankam, laesst knoepfe_sammeln in diesem
        # Bild aus - siehe dort.
        bild = getattr(self.app.eingabe, "bild", 0)
        if self.__dict__.get("_ereignis_bild") != bild:
            self._ereignis_bild = bild
            self._ereignis_namen = set()
        for name in self.DRUECKE:
            if taste in tabelle.get(name, ()):
                self._druck(name)
                self._ereignis_namen.add(name)
        # Der Druck auf E geht zusaetzlich als Ereignis mit. Daran haengen
        # Treppe und Ruf (am Boden) - beides soll genau einmal je Druck
        # passieren, und ein Ereignis geht nie verloren (siehe
        # netz._schlange_kuerzen). Gehalten wird E nur fuer das Aufhelfen.
        if taste in tabelle.get("nutzen", ()):
            self._knoepfe.add("nutzen")
        for nr in range(1, K.HOTBAR_PLAETZE + 1):
            if ((nr == 10 and taste == pygame.K_0)
                    or taste in tabelle.get("waffe%d" % nr, ())):
                self._ereignis_namen.add("waffe%d" % nr)
                self._platz_gedrueckt(nr - 1)

    def _druck(self, name: str) -> None:
        """Ein Druck aus DRUECKE: zum Gastgeber - nur die Faehigkeit nimmt
        man erst hier in die Hand (seit 0.34.264, werkzeug.py)."""
        if name == "faehigkeit":
            self.werkzeug_taste()
        else:
            self._knoepfe.add(name)

    def _maus_merken(self, knopf: int) -> None:
        """Ein Mausklick, der bis ins Spiel kam (kein Menue nahm ihn): mit
        einer Faehigkeit in der Hand legt er sie hin oder bricht ab."""
        name = {1: "feuer", 3: "zweit"}.get(knopf)
        if name is None:
            return
        bild = getattr(self.app.eingabe, "bild", 0)
        if self.__dict__.get("_ereignis_bild") != bild:
            self._ereignis_bild = bild
            self._ereignis_namen = set()
        self._ereignis_namen.add(name)
        self.werkzeug_klick(name)

    def knoepfe_sammeln(self) -> None:
        """Bleibt als Rueckfallebene fuer Tasten, die kein Ereignis erzeugen.

        Die Maustasten kommen weiterhin ueber `gehalten()` und brauchen das
        hier nicht; was hier steht, faengt nur den Fall ab, dass eine
        Belegung ohne Tastencode auskommt.
        """
        e = self.app.eingabe
        # Seit 0.34.95 nur einmal je Bild, und ohne was schon als Ereignis
        # kam. GRUND: das hier laeuft in jedem Rechenschritt, ein Druck
        # bleibt aber das ganze Bild ueber "gedrueckt". Bei zwei Schritten
        # im Bild ging X zwei Werkzeuge weiter und eine Zahl zwei Waffen
        # in der Gruppe - manche liessen sich so nie waehlen (gemeldet).
        bild = getattr(e, "bild", None)
        if bild is not None:
            if self.__dict__.get("_sammel_bild") == bild:
                return
            self._sammel_bild = bild
        schon = (self.__dict__.get("_ereignis_namen", ())
                 if self.__dict__.get("_ereignis_bild") == bild else ())
        for name in self.DRUECKE:
            if e.gedrueckt(name) and name not in schon:
                self._druck(name)
        # Der Daumen auf dem Touchschirm macht kein Mausereignis (touch.py).
        # Mit Sperre gehoerte der Klick einem Menue.
        for name in ("feuer", "zweit"):
            if e.gedrueckt(name) and name not in schon and not self._feuer_sperre:
                self.werkzeug_klick(name)
        if e.gedrueckt("nutzen"):
            self._knoepfe.add("nutzen")
        for nr in range(1, K.HOTBAR_PLAETZE + 1):
            if nr < 10 and e.gedrueckt("waffe%d" % nr) \
                    and "waffe%d" % nr not in schon:
                self._platz_gedrueckt(nr - 1)

    def _meine_eingabe(self) -> dict:
        e = self.app.eingabe
        offen = (self.pausiert or self._admin_zeile is not None
                 or getattr(self, "belohnung_offen", False))
        if offen and self._ziel_zuletzt is not None:
            # GRUND: Im Menue faehrt die Maus ueber die Eintraege. Folgte
            # die Figur ihr, drehte sie sich dabei wild im Kreis - fuer
            # alle anderen sichtbar, und das Menue sollte gerade *alle*
            # Eingaben vom Spiel fernhalten.
            ziel = self._ziel_zuletzt
        else:
            ziel = e.ziel_welt(self.kamera, self.ich.pos if self.ich else (0, 0))
            # Aufgebauter Werfer (seit 0.34.134): gezielt wird auf der Karte.
            karte = self.werfer_karte_ziel()
            if karte is not None:
                ziel = karte
            self._ziel_zuletzt = pygame.Vector2(ziel)
        if self._feuer_sperre and not (e.gehalten("feuer") or e.gehalten("zweit")):
            self._feuer_sperre = False
        # Mit einer Faehigkeit in der Hand schiesst und zielt man nicht.
        still = offen or self._feuer_sperre or bool(self.werkzeug_in_hand())
        meldung = {
            "t": "ein",
            "will": [0.0, 0.0] if offen else [round(v, 2) for v in e.richtung()],
            "ziel": [round(ziel.x, 1), round(ziel.y, 1)],
            "feuert": False if still else e.gehalten("feuer"),
            "zielt": False if still else e.gehalten("zweit"),
            # Nutzen wird gehalten, nicht gedrueckt: Treppe und Aufhelfen
            # haengen beide daran, und Aufhelfen braucht Zeit.
            "nutzen": False if offen else e.gehalten("nutzen"),
            "ziehen": False if offen else e.gehalten("ziehen"),
            # Die Dash-Taste gehalten: im Buggy die Handbremse (seit 0.34.16).
            "hb": False if offen else e.gehalten("dash"),
            # F gehalten (seit 0.34.201): der Kampfheli erfasst damit sein Ziel.
            "fh": False if still else e.gehalten("nahkampf"),
            # Kommt "will" von einem Stick? Dann lenkt der Wagen anders (_fahren).
            "rl": e.analog is not None,
            "waffe": self._waffe_wunsch,
            "knoepfe": sorted(self._knoepfe),
            "admin": self._admin_auftrag,
            # Am Boden R gehalten: aufgeben (seit 0.34.129). Gehalten statt
            # gedrueckt, damit es keiner aus Versehen tut.
            "ag": bool(not offen and self.ich is not None and self.ich.am_boden
                       and e.gehalten("nachladen")),
        }
        if "platzieren" in self._knoepfe and self._werkzeug_platz is not None:
            meldung["pl"] = self._werkzeug_platz      # was er dabei sah (seit 0.34.264)
        self._werkzeug_platz = None
        # Fuer die Anzeige: seit wann gehalten (der Gastgeber zaehlt selbst).
        if meldung["ag"]:
            if self.__dict__.get("_aufgeben_ab") is None:
                self._aufgeben_ab = self._zeit
        else:
            self._aufgeben_ab = None
        self._knoepfe.clear()
        self._waffe_wunsch = -1
        self._admin_auftrag = ""
        return meldung

    @property
    def gruppen_hotbar(self) -> bool:
        """Kategorien-Hotbar (seit 0.34.85): in JEDER HAT ALLES traegt man
        alle Waffen, und 1 bis 9 waehlen eine Gruppe (K.ALLES_GRUPPEN)."""
        k = self.ich
        return (self.loadout_regel == "alles" and k is not None
                and not getattr(k, "rpg", False) and len(k.waffen) > K.HOTBAR_PLAETZE)

    def gruppe_von(self, waffe: str) -> int:
        return K.ALLES_GRUPPE_VON.get(waffe, -1)

    def _platz_gedrueckt(self, platz: int) -> None:
        """Eine Zahl (oder ein Hotbarplatz) wurde gedrueckt. Seit 0.34.87
        wird die Gruppe **sofort** in eine Waffe umgerechnet und gemerkt,
        welche angefordert ist. Vorher geschah das erst beim Absenden und
        von der Waffe aus, die die Figur gerade hielt - beim Gast eine
        Netzrunde zu alt: zwei schnelle Druecke landeten auf derselben
        Waffe, und manche liessen sich so nie erreichen (gemeldet)."""
        ziel = self._waffe_aus_taste(platz)
        if ziel < 0:
            return
        self.werkzeug_weglegen()
        self._waffe_wunsch = ziel
        if self.gruppen_hotbar:
            self._waffe_soll = (ziel, self._zeit)

    def _waffe_aus_taste(self, platz: int) -> int:
        """Aus einem Druck auf 1 bis 9 die Waffe, die gemeint ist. Ohne
        Gruppen ist der Platz die Waffe. Mit Gruppen: steht man schon in
        der Gruppe, die naechste darin - sonst die, die man dort zuletzt
        hatte. Gerechnet beim Spieler selbst, auch beim Gast; ins Netz geht
        wie immer nur, welche Waffe er will."""
        k = self.ich
        if platz < 0 or k is None or not self.gruppen_hotbar:
            return platz
        if platz >= len(K.ALLES_GRUPPEN):
            return -1
        drin = [i for i, w in enumerate(k.waffen) if self.gruppe_von(w) == platz]
        if not drin:
            return -1
        merk = self.__dict__.setdefault("_gruppe_zuletzt", {})
        # Was zuletzt angefordert wurde, gilt als gehalten, bis der
        # Gastgeber es bestaetigt hat (oder kurz danach).
        jetzt = k.waffe
        soll = getattr(self, "_waffe_soll", None)
        if soll is not None and self._zeit - soll[1] < K.GEFECHT["waffe_soll_gilt"] \
                and soll[0] != k.waffe:
            jetzt = soll[0]
        if jetzt in drin:
            neu = drin[(drin.index(jetzt) + 1) % len(drin)]
        else:
            neu = merk.get(platz, drin[0])
            if neu not in drin:
                neu = drin[0]
        merk[platz] = neu
        return neu

    def _anwenden(self, k: Kaempfer, ein: dict) -> None:
        """Eine Eingabemeldung auf einen Kaempfer legen. Nur beim Gastgeber.

        Alles wird geprueft und begrenzt: die Meldung kommt von einem
        fremden Rechner und ist erst einmal nur ein Vorschlag.
        """
        if not k.lebt:
            return
        if self.absprung_eingabe(k, ein):
            return                          # in der Kapsel: nur lenken (seit 0.34.182)
        if self.truppenkapsel_eingabe(k, ein):
            return                          # die Rampe hinunter (seit 0.34.186)
        knoepfe = ein.get("knoepfe") or []
        if isinstance(knoepfe, list) and "aufgeben" in knoepfe:
            self.aufgeben(k)                # RESPAWN im Escape-Menue (seit 0.34.129)
            return
        k.aufgeben_halten = bool(ein.get("ag")) and k.am_boden
        befehl = ein.get("admin")
        if (isinstance(befehl, str) and befehl
                and k.name.strip().lower() == "admin" and k.konto):
            self._admin_befehl(k, befehl)
        try:
            will = pygame.Vector2(float(ein["will"][0]), float(ein["will"][1]))
            if will.length_squared() > 1.0:
                will.normalize_ip()
            k.ziel = pygame.Vector2(float(ein["ziel"][0]), float(ein["ziel"][1]))
        except (KeyError, TypeError, ValueError, IndexError):
            return
        zeiger = pygame.Vector2(k.ziel)       # wohin er wirklich zeigt, fuers Hinlegen
        self.luft_zielen(k)         # liegt der Zeiger auf einem Luftziel? (seit 0.34.113, luft.py)

        if k.am_boden:
            # Am Boden liegt man. Kein Kriechen mehr: wer getroffen wurde,
            # soll an der Stelle liegen bleiben, an der es passiert ist -
            # sonst zieht er sich aus jeder Gefahr heraus, und die
            # Entscheidung, ob jemand zu ihm vorlaeuft, kostet nichts.
            k.will.update(0, 0)
            k.tempo.update(0, 0)
            k.feuert = False
            k.zielt = False
            k.hilft = None
            k.zieht = None
            # Das Einzige, was man am Boden noch tun kann: rufen - mit
            # demselben Druck auf E, der sonst die Treppe nimmt.
            if self._e_gedrueckt(ein):
                self._rufen(k)
            return

        waffe = ein.get("waffe", -1)
        if isinstance(waffe, int) and 0 <= waffe < len(k.waffen):
            # Vor allem anderen und durch nichts zu sperren: die Waffe
            # laesst sich immer wechseln, auch beim Helfen.
            k.waffe_waehlen(waffe)

        if k.fahrzeug is not None:
            self._fahren(k, will, ein)
            return
        if getattr(k, "mitfahrt", None) is not None:
            self._mitfahren(k, ein)
            return

        k.will = will
        # Sprinten koennen nur Bots (seit 0.34.50) - der Gast schickt es
        # nicht, und kaeme es doch, zaehlte es nicht. Wer zieht, hilft oder
        # ein Medkit anlegt, sprintet nicht.
        sprint = (bool(ein.get("sprint")) and getattr(k, "hirn", None) is not None
                  and getattr(self, "bot_sprint", True)
                  and will.length_squared() > 0.01 and k.zieht is None and k.hilft is None
                  and k.heilt_rest <= 0)
        k.sprintet = sprint and (k.sprintet or k.ausdauer >= K.SPRINT["mindest"]) and k.ausdauer > 0.0
        # Waehrend des Schwungs ist die Waffe verstaut - dann wird auch
        # nicht geschossen. Sonst schluege man mit dem Eisen und feuerte
        # zugleich eine Waffe ab, die man gar nicht in der Hand hat.
        k.feuert = bool(ein.get("feuert")) and not (
            K.NAHKAMPF["sperrt_feuer"] and k.schwingt)
        k.zielt = bool(ein.get("zielt"))

        knoepfe = ein.get("knoepfe") or []
        if isinstance(knoepfe, list):
            if "nachladen" in knoepfe:
                k.nachladen()
            if "dash" in knoepfe:
                k.dashen()
            if "heilen" in knoepfe:
                k.heilen()
            if "tracer" in knoepfe:
                k.tracer = not k.tracer
            if "tracer_weit" in knoepfe:
                k.tracer_weit = not k.tracer_weit
            if "feuermodus" in knoepfe:
                # Die Betriebsart gehoert zur Figur und damit zum
                # Gastgeber - sonst schoesse der Gast im Dauerfeuer,
                # waehrend der Gastgeber eine Salve rechnet.
                neu = k.modus_wechseln()
                if neu:
                    # Seit 0.34.87 sagt es auch, was jetzt gilt.
                    self.hinweis_fuer(k, "%s: %s" % (K.WAFFEN[k.waffe_name]["name"],
                                                     k.waffe_daten.get("kurz", neu.upper())))
            if "werkzeug" in knoepfe:
                # Die naechste Faehigkeit fuer C (Werkzeug seit 0.34.85, die
                # Faehigkeiten einer Klasse seit 0.34.138).
                name = klassen_modul.faehigkeit_wechseln(k)
                if name:
                    self.hinweis_fuer(k, "{faehigkeit}: %s" % name)
            if "platzieren" in knoepfe:
                # Die Faehigkeit der Klasse (seit 0.34.73, Taste C): in die
                # Hand nimmt sie jeder bei sich, hier kommt der Linksklick an
                # (seit 0.34.264, werkzeug.py).
                self.werkzeug_platzieren(k, ein.get("pl"), zeiger)
            if "nahkampf" in knoepfe:
                # Das Brecheisen liegt auf einer eigenen Taste und braucht
                # keinen Waffenwechsel. Es schlaegt mit seinen eigenen
                # Werten, egal was gerade in der Hand ist.
                # Der eigentliche Treffer oder Schwung wird in
                # Spieler.schlagen -> Welt.schlagknall genau einmal gemeldet.
                k.nahkampf()
            if "granate" in knoepfe and not k.ist_bot and k.zieht is None \
                    and self._wen_ziehen(k, None) is None:
                # G (seit 0.34.96): die Granate fliegt sofort, ohne Wechsel.
                # Liegt jemand zum Ziehen in Reichweite, gehoert G dem Ziehen.
                k.schnellwurf()

        # Ziehen: gehalten, und solange es laeuft, gibt es nichts anderes.
        # Kein Schiessen und kein Aufhelfen - wer beide Haende an einem
        # Gefallenen hat, hat keine frei. Das ist der Preis dafuer, ihn aus
        # der Schusslinie holen zu koennen.
        hilft_vorher = k.hilft
        k.hilft = None
        if ein.get("ziehen"):
            wen = ein.get("wen")
            if k.zieht is not None and self._gemeint(wen) not in (None, self.kaempfer.get(k.zieht)):
                self._loslassen(k)          # er hatte den falschen in der Hand
            opfer = (self.kaempfer.get(k.zieht) if k.zieht is not None
                     else self._wen_ziehen(k, wen))
            if opfer is not None and self._ziehen_moeglich(k, opfer):
                k.zieht = opfer.nummer
                opfer.gezogen_von = k.nummer
                k.feuert = False
                k.zielt = False
                return
        self._loslassen(k)

        # Nutzen: erst jemandem aufhelfen, sonst die Treppe nehmen.
        gedrueckt = self._e_gedrueckt(ein)
        if self._uebernehmen_halten(k, ein):
            return
        if not ein.get("nutzen") and not gedrueckt:
            return
        opfer = self._wem_helfen(k, ein.get("wen"), hilft_vorher) if ein.get("nutzen") else None
        if opfer is not None:
            k.hilft = opfer.nummer
            # Wer aufhilft, hat die Haende voll: er steht still und
            # schiesst nicht. Das ist der Preis des Aufhelfens - und der
            # Grund, warum ein Gefallener die Gegenseite wirklich etwas
            # kostet, statt nur eine Taste zu erfordern. Die Waffe
            # umhaengen darf er trotzdem, das ist weiter oben erledigt.
            k.will.update(0, 0)
            k.tempo *= 0.2
            k.feuert = False
            k.zielt = False
            return
        if not gedrueckt and self._uebernehmen_nachgereicht(k):
            return
        # Treppe nehmen: nur auf einen **Druck**, nicht solange E gehalten
        # ist.
        #
        # Bis 0.27 hing die Treppe am gehaltenen Zustand, mit 1,5 s Sperre
        # dazwischen (0.19.0, siehe docs/MEHRSPIELER.md 12.16). Das hielt,
        # solange die Taste wirklich losgelassen wurde. Beim Gast ging das
        # schief: blieb sein E als gehalten stehen - etwa weil das Fenster
        # beim Loslassen den Fokus verloren hatte und das Loslassen nie
        # ankam -, ging er alle anderthalb Sekunden hoch, runter, hoch.
        # Jetzt zaehlt nur das Ereignis "E gedrueckt", das je Druck genau
        # einmal kommt. Die kurze Sperre bleibt gegen einen Doppeldruck.
        if not gedrueckt or k.treppe_rest > 0:
            return
        # Einsteigen geht vor der Treppe: wer neben einem Buggy auf einer
        # Rampe steht, will eher fahren als hochgehen.
        # Bots fahren nicht (gemeldet: "Sie sollen keine autos fahren
        # koennen") - ihr E nimmt nur Treppen und Aufzuege. Seit 0.34.71
        # duerfen es die, denen der Testmodus es erlaubt (`darf_fahren`,
        # gemeldet: "Mach mir mal das Bot Fahrzeuge steuern ... in den
        # Testmodus").
        # Hinten an einem Trosswagen (seit 0.34.108): Nachschub holen - vor dem
        # Einsteigen, denn die Zone liegt nah an der Mitte des Wagens.
        if not k.ist_bot and self._nachschub_nehmen(k):
            return
        darf = not k.ist_bot or getattr(k, "darf_fahren", False)
        wagen = self._freier_buggy(k) if darf else None
        if wagen is None and not k.ist_bot:
            wagen = self._bot_wagen_bei(k)
        if wagen is not None:
            if wagen.fahrer is not None:
                # Ein Bot der eigenen Seite am Steuer (seit 0.34.134): seit
                # 0.34.138 E **halten** (K.FAHRZEUG_UEBERNEHMEN halten) - ein
                # kurzer Druck soll nicht aus Versehen den Fahrer hinauswerfen
                # (gewuenscht). Das Halten fuehrt _uebernehmen_halten.
                k._uebernehmen = (wagen, self.welt.zeit, self._uebernahme_weite(wagen, self._wagen_damals(k, wagen)[1]))
                wagen._wartet_bis = self.welt.zeit + K.FAHRZEUG_UEBERNEHMEN["warten"]
                return
            self._einsteigen(k, wagen)
            return
        # Hinten auf einen Panzerwagen, den jemand faehrt (seit 0.34.95) -
        # Bots seit 0.34.96 in SCHLACHT (bots._aufsitzen_wollen), in den
        # Beiwagen eines Krads seit 0.34.143 ueberall, wo Bots fahren.
        transporter = self._transporter_bei(k)
        if (transporter is not None and k.ist_bot and not self.schlacht
                and transporter.art != "krad"):
            transporter = None
        if transporter is not None:
            self._aufsitzen(k, transporter)
            return
        ziel_ebene = self.welt.treppe_unter(k)
        if ziel_ebene is not None and self.welt.ebene_wechseln(k, ziel_ebene):
            k.treppe_rest = K.GEFECHT["treppe_takt"]
            wolke(self.welt, k.pos, 10, 90, 0.4, K.C_MUTED_DK, k.ebene, 1,
                  "staub")
            self.welt.klang("aufheben", 0.4, k.pos, k.ebene)
            return
        # E ging ins Leere: kommt gleich ein Bot-Wagen der eigenen Seite in
        # Reichweite und ist E noch gehalten, zaehlt der Druck dort
        # (_uebernehmen_nachgereicht, seit 0.34.181).
        if not k.ist_bot:
            k._e_leer = self.welt.zeit

    def _uebernehmen_nachgereicht(self, k) -> bool:
        """E gehalten, aber kein frischer Druck: war der letzte Druck vor
        hoechstens K.FAHRZEUG_UEBERNEHMEN druck_puffer Sekunden und ging ins
        Leere, beginnt das Halten an einem Bot-Wagen, der jetzt in Reichweite
        ist (seit 0.34.181). Gemeldet: "entweder diese Leiste beim Fahrzeug
        uebernehmen wird nicht angezeigt oder es geht gar nicht" - an einem
        fahrenden Wagen musste der Druck genau in das kurze Fenster fallen, in
        dem er nah genug war, und beim Gast kommt alles etwas spaeter an."""
        if k.ist_bot or k.fahrzeug is not None:
            return False
        leer = k.__dict__.get("_e_leer")
        if leer is None or self.welt.zeit - leer > K.FAHRZEUG_UEBERNEHMEN["druck_puffer"]:
            return False
        wagen = self._bot_wagen_bei(k)
        if wagen is None:
            return False
        k._e_leer = None
        k._uebernehmen = (wagen, self.welt.zeit, self._uebernahme_weite(wagen, self._wagen_damals(k, wagen)[1]))
        wagen._wartet_bis = self.welt.zeit + K.FAHRZEUG_UEBERNEHMEN["warten"]
        return True

    def _uebernehmen_halten(self, k, ein: dict) -> bool:
        """E gehalten an einem Wagen mit einem Bot der eigenen Seite (seit
        0.34.138): nach K.FAHRZEUG_UEBERNEHMEN halten Sekunden steigt der Bot
        aus und man selbst ein. Laesst man los oder geht weg, nichts. True,
        solange das Halten laeuft (E tut dann nichts anderes)."""
        lauf = k.__dict__.get("_uebernehmen")
        if lauf is None:
            return False
        wagen, seit, weite = lauf
        # Waehrend des Haltens gilt die Seite nicht mehr (seit 0.34.181): der
        # Wagen rollt beim Bremsen noch ein Stueck, und wer eben vorn an der
        # Tuer stand, stand danach an der Mitte - das Halten brach ab.
        if (not ein.get("nutzen") or wagen.kaputt or wagen.fahrer is None
                or not self._bot_raus_erlaubt(k, wagen, seite=False) or k.fahrzeug is not None
                or wagen.pos.distance_to(k.pos) > weite + K.FAHRZEUG_UEBERNEHMEN["halten_rand"]):
            k._uebernehmen = None
            return False
        # Solange gehalten wird, wartet der Bot am Steuer (seit 0.34.157,
        # gemeldet: "Bots aus Fahrzeugen kicken geht gar nicht mehr") - er
        # fuhr weiter, und nach dem Halten war der Wagen laengst ausser
        # Reichweite.
        wagen._wartet_bis = self.welt.zeit + K.FAHRZEUG_UEBERNEHMEN["warten"]
        if self.welt.zeit - seit < K.FAHRZEUG_UEBERNEHMEN["halten"]:
            k.feuert = False
            return True
        k._uebernehmen = None
        bot = wagen.fahrer
        self._aussteigen(bot)
        wagen._bot_wartet = bot      # geht man wieder raus, steigt er ein (_aussteigen)
        self._einsteigen(k, wagen)
        return True

    def uebernehmen_anteil(self, k) -> float:
        """Wie weit das Halten zum Uebernehmen ist (0 bis 1), fuer die Anzeige."""
        if not self.ist_gastgeber:
            # Beim Gast (seit 0.34.158, gemeldet: der Balken fehlte): das
            # Halten laeuft beim Gastgeber, der Gast zaehlt fuer den Balken
            # selbst mit (_gast_halten_fuehren).
            # Seit 0.34.181 wartet er auf den Gastgeber ("ue" im Spielereintrag):
            # bis der das Halten bestaetigt, laeuft der Balken nur bis
            # gast_vorlauf; kommt nach `bestaetigen` Sekunden nichts, hat der
            # Gastgeber den Druck nicht genommen, und der Balken verschwindet -
            # statt voll zu laufen, ohne dass etwas passiert (gemeldet).
            f = K.FAHRZEUG_UEBERNEHMEN
            lauf = self.__dict__.get("_gast_halten")
            if lauf is None or k is not self.ich:
                return 0.0
            lokal = max(0.0, min(1.0, (self._zeit - lauf[1]) / f["halten"]))
            wirt = float(k.__dict__.get("_ue_wirt", 0.0))
            if wirt > 0.0:
                if not lauf[2]:
                    self._gast_halten = (lauf[0], lauf[1], True)
                return max(lokal, min(1.0, wirt))
            if lauf[2]:
                return lokal
            if self._zeit - lauf[1] > f["bestaetigen"]:
                self._gast_halten = None
                return 0.0
            return min(lokal, f["gast_vorlauf"])
        lauf = k.__dict__.get("_uebernehmen") if k is not None else None
        if lauf is None:
            return 0.0
        return max(0.0, min(1.0, (self.welt.zeit - lauf[1]) / K.FAHRZEUG_UEBERNEHMEN["halten"]))

    def _gast_halten_fuehren(self, b) -> None:
        """Beim Gast: E an `b` (Bot der eigenen Seite am Steuer) gedrueckt
        und seither gehalten? Wie beim Gastgeber zaehlt nur ein Druck in
        Reichweite - wer E schon vorher hielt, wirft niemanden hinaus.
        `b` None: kein solcher Wagen in Reichweite."""
        e = self.app.eingabe
        offen = self.pausiert or self._admin_zeile is not None or getattr(self, "belohnung_offen", False)
        haelt = not offen and e.gehalten("nutzen")
        vorher = self.__dict__.get("_gast_e_vorher", False)
        self._gast_e_vorher = haelt
        if haelt and not vorher:
            self._gast_e_druck = self._zeit
        lauf = self.__dict__.get("_gast_halten")
        frisch = self._zeit - self.__dict__.get("_gast_e_druck", -99.0) <= K.FAHRZEUG_UEBERNEHMEN["druck_puffer"]
        if b is None or not haelt:
            self._gast_halten = None
        elif lauf is not None and lauf[0] is b:
            pass
        elif not vorher or frisch:
            # Wie beim Gastgeber (seit 0.34.181): auch ein Druck kurz davor,
            # solange E gehalten ist (_uebernehmen_nachgereicht).
            self._gast_halten = (b, self._zeit, False)
            self._gast_e_druck = -99.0
        else:
            self._gast_halten = None

    @staticmethod
    def _e_gedrueckt(ein: dict) -> bool:
        """Steht in dieser Eingabe ein Druck auf E?"""
        knoepfe = ein.get("knoepfe") or []
        return isinstance(knoepfe, list) and "nutzen" in knoepfe

    def _darf_helfen(self, helfer, liegender) -> bool:
        """Mit Mannschaften hilft man nur den eigenen Leuten.

        Ohne diese Zeile koennte man in versus den Gegner aufheben, den man
        gerade umgelegt hat - und die Runde nie beenden.
        """
        if helfer is None or liegender is None:
            return False
        # Wer selbst liegt, hilft niemandem auf. Die Pruefung fehlte hier,
        # und darum stand bei einem Gefallenen neben einem anderen
        # Gefallenen "[E]" - als koenne er ihn aufheben. Die Handlung selbst
        # war woanders schon gesperrt, der Hinweis nicht; jetzt sagen beide
        # dasselbe, weil beide hier fragen.
        if not helfer.lebt or getattr(helfer, "am_boden", False):
            return False
        if helfer is liegender:
            return False
        if not self.mit_teams:
            return True
        return helfer.team == liegender.team

    def bergen_an(self) -> bool:
        """Darf man Gefallene aufheben und ziehen? Mit der Regel AUFHELFEN -
        im Testmodus auch ohne (seit 0.34.40, VERWUNDETE BOTS). In der
        SCHLACHT immer (seit 0.34.98): dort fallen alle erst zu Boden - ohne
        das lief ihr Countdown nie ab, und sie lagen ewig."""
        return bool(self.regeln["revive"]) or bool(getattr(self, "schlacht", False))

    def _gemeint(self, wen):
        """Wen eine Eingabe ausdruecklich meint ("wen", eine Nummer) - oder
        None. Bots sagen es seit 0.34.55: lagen zwei nebeneinander, griff
        der Helfer den naechsten statt den, den er bergen wollte, zog ihn
        ein Stueck, merkte es, ging zurueck und griff wieder den falschen -
        gemessen sekundenlang (gemeldet: "eine laengere zeit in der der
        helfer neben dem kameraden steht oder rumlaeuft")."""
        if isinstance(wen, bool) or not isinstance(wen, int):
            return None
        return self.kaempfer.get(wen)

    def _wem_helfen(self, k: Kaempfer, wen=None, vorher=None):
        """Der naechste Gefallene in Reichweite, oder None. Ist `wen` in
        Reichweite und darf er ihm helfen, der. Wem er schon im Bild davor
        half (`vorher`), dem hilft er noch `halten` Pixel weiter weg (seit
        0.34.55): ein wenig Restschwung nach dem Hinknien trug ihn ueber die
        Grenze, und er fing neu an, waehrend der Fortschritt verfiel."""
        if not self.bergen_an():
            return None
        r = K.REVIVE

        def weite(x):
            return r["reichweite"] + (r["halten"] if x.nummer == vorher else 0.0)

        x = self._gemeint(wen)
        if x is not None:
            # Wer jemanden meint, bekommt nie einen anderen - sonst griffe
            # er wieder den falschen.
            ok = (x is not k and x.lebt and x.am_boden and x.ebene == k.ebene
                  and self._darf_helfen(k, x)
                  and k.pos.distance_to(x.pos) <= weite(x))
            return x if ok else None
        naechster, beste = None, 1e9
        for anderer in self.kaempfer.values():
            if anderer is k or not anderer.am_boden or not anderer.lebt:
                continue
            if anderer.ebene != k.ebene or not self._darf_helfen(k, anderer):
                continue
            d = k.pos.distance_to(anderer.pos)
            if d <= weite(anderer) and d < beste:
                naechster, beste = anderer, d
        return naechster

    # ---- Ziehen ---------------------------------------------------------
    def _wen_ziehen(self, k: Kaempfer, wen=None):
        """Wer sich ziehen laesst: dieselben Regeln wie beim Aufhelfen.

        Aus demselben Grund: wer einen Gefallenen aufheben duerfte, darf
        ihn auch aus der Schusslinie holen - und den Gegner, den man
        gerade umgelegt hat, darf man in beiden Faellen nicht anfassen.
        Wer schon gezogen wird, faellt raus: zu zweit an einem zu zerren,
        ergaebe einen Koerper, der zwischen zwei Leuten zittert. Ist `wen`
        in Reichweite und ziehbar, der (siehe `_gemeint`).
        """
        if not self.bergen_an():
            return None
        x = self._gemeint(wen)
        if x is not None:
            ok = (self._ziehen_moeglich(k, x) and x.gezogen_von in (None, k.nummer)
                  and k.pos.distance_to(x.pos) <= K.REVIVE["reichweite"])
            return x if ok else None
        naechster, beste = None, K.REVIVE["reichweite"]
        for anderer in self.kaempfer.values():
            if not self._ziehen_moeglich(k, anderer):
                continue
            if anderer.gezogen_von not in (None, k.nummer):
                continue
            d = k.pos.distance_to(anderer.pos)
            if d <= beste:
                naechster, beste = anderer, d
        return naechster

    def _ziehen_moeglich(self, k, opfer) -> bool:
        if opfer is None or opfer is k:
            return False
        if not (opfer.lebt and opfer.am_boden):
            return False
        if opfer.ebene != k.ebene or not self._darf_helfen(k, opfer):
            return False
        return k.pos.distance_to(opfer.pos) <= K.ZIEHEN["reisst"]

    def _loslassen(self, k: Kaempfer) -> None:
        if k.zieht is None:
            return
        opfer = self.kaempfer.get(k.zieht)
        if opfer is not None and opfer.gezogen_von == k.nummer:
            opfer.gezogen_von = None
        k.zieht = None

    def _ziehen(self, dt: float) -> None:
        """Gezogene folgen an einer kurzen Leine hinter dem Ziehenden.

        Die Figur wird verschoben, nicht gedreht - sie liegt, wie sie
        gefallen ist. Und sie wird nur dorthin gesetzt, wo Boden ist: ein
        Gefallener, den man ueber eine Kante zieht, soll nicht in die
        Tiefe fallen, sondern am Rand haengen bleiben.
        """
        for k in self.kaempfer.values():
            if k.zieht is None:
                continue
            opfer = self.kaempfer.get(k.zieht)
            if (opfer is None or not k.lebt or k.am_boden
                    or not self._ziehen_moeglich(k, opfer)):
                self._loslassen(k)
                continue
            weg = opfer.pos - k.pos
            if weg.length_squared() < 0.01:
                weg = pygame.Vector2(-1, 0)
            # Er schaut zu dem, den er zieht, und geht rueckwaerts - so
            # haelt man einen (seit 0.34.43). Die Haende: _haende_zeichnen.
            k.winkel = math.degrees(math.atan2(weg.y, weg.x))
            ziel = k.pos + weg.normalize() * K.ZIEHEN["leine"]
            schritt = ziel - opfer.pos
            if schritt.length_squared() < 0.04:
                continue
            # Geht es geradewegs nicht, rutscht er an der Wand entlang - wie
            # jeder, der laeuft (seit 0.34.52): sonst blieb er an einer
            # Mauerecke haengen, und der Retter zog ins Leere.
            for neu in (opfer.pos + schritt,
                        opfer.pos + pygame.Vector2(schritt.x, 0),
                        opfer.pos + pygame.Vector2(0, schritt.y)):
                if self.welt.frei(neu, opfer.radius * 0.8, opfer.ebene, True):
                    opfer.vorher.update(opfer.pos)
                    opfer.pos.update(neu)
                    break

    # ---- Rufen am Boden ---------------------------------------------------
    def _rufen(self, k: Kaempfer) -> None:
        """Ein Gefallener macht auf sich aufmerksam. Hoechstens alle 1,5 s."""
        if not k.am_boden or k.ruf_sperre > 0.0:
            return
        k.ruf_sperre = K.RUFEN["sperre"]
        k.ruf_zeigen = K.RUFEN["zeigen"]
        # Seit 0.34.164 hoert den Ruf nur die eigene Seite (gemeldet: "in
        # Schlachten hoert man die Rufe von gefallenen Gegnern"). Darum nicht
        # ueber welt.klang, das jeder hoert: hier selbst, und an die Gaeste mit
        # der Seite des Rufenden - jeder Gast entscheidet fuer sich (`k`, Feld 6).
        if self._ruf_hoerbar(getattr(k, "team", -1), k):
            laut = welt_modul.klang_wert(K.RUFEN["laut"], k.pos, k.ebene, self.ich)
            if laut > 0.0:
                self.app.klaenge.spielen("ruf", laut)
        if self.ist_gastgeber:
            self._wirkung.append(["k", round(k.pos.x, 1), round(k.pos.y, 1), int(k.ebene),
                                  round(float(K.RUFEN["laut"]), 2), "ruf", int(getattr(k, "team", -1))])

    def _ruf_hoerbar(self, team: int, k=None) -> bool:
        """Hoere ich den Ruf eines Gefallenen dieser Seite? Den eigenen und den
        der eigenen Seite ja, den der Gegner nicht; ohne Seiten (gegen Zombies
        und Gegnerwellen) jeden."""
        ich = self.ich
        if ich is None or k is ich or not self.mit_teams:
            return True
        return int(team) == int(getattr(ich, "team", -1))

    # ---- Schritt: Gastgeber -------------------------------------------
    # ---- Der Buggy (seit 0.34.9) ---------------------------------------
    def netz_umstellen(self) -> None:
        """Die Einstellungen NETZ uebernehmen, ohne die Lobby zu schliessen
        (seit 0.34.13). Wer schon drin ist, bleibt drin."""
        if not self.ist_gastgeber:
            return
        o = self.app.opt
        lan_an = bool(o["lan_offen"])
        if not self.gastgeber.lan_setzen(lan_an):
            self.melden("IM LAN GEHT GERADE NICHT: PORT %d BELEGT"
                        % self.gastgeber.port)
        if self._ansagen and not self.gastgeber.nur_lokal and self.ansager is None:
            from . import lan
            self.ansager = lan.Ansager()
        elif self.gastgeber.nur_lokal and self.ansager is not None:
            self.ansager.schliessen()
            self.ansager = None
        self.gastgeber.tunnel_setzen(bool(o["online_lobby"]))
        if o["online_lobby"]:
            from .ladebild import zeigen_wenn_noetig
            zeigen_wenn_noetig(self.app)      # cloudflared erst laden (0.34.150)

    def _loadout_beobachten(self) -> None:
        """Hat sich das eigene Loadout geaendert (Menue AUSRUESTUNG)?

        Dann bekommt der Gastgeber es mitgeteilt, und man selbst einen
        Hinweis, wann es gilt: ab dem naechsten Einstieg, nicht sofort -
        sonst waere es ein kostenloser Waffenwechsel mitten im Gefecht,
        ausgesucht nach dem Gegner, den man gerade vor sich hat. Beim
        Gastgeber holt sich _loadout_anlegen das eigene ohnehin frisch.
        """
        lo = self.mein_loadout()
        if lo == self._lo_zuletzt:
            return
        if self.ist_gastgeber and self.in_lobby and self.ich is not None:
            # In der Lobby gilt es sofort (seit 0.34.79): dort probiert
            # man aus, und niemand gewinnt etwas dadurch.
            self._lobby_umruesten(self.ich)
        if not self.ist_gastgeber:
            # Erst, wenn der Gastgeber einen angenommen hat. Vorher bleibt
            # der alte Stand stehen, damit es danach noch einmal versucht
            # wird - sonst ginge eine Aenderung waehrend des Verbindens
            # verloren.
            if not (self.gast.offen and self._kos_zugelassen):
                return
            self.gast.senden({"t": "loadout", "lo": lo})
        self._lo_zuletzt = copy.deepcopy(lo)
        if self.mit_loadouts and not self.in_lobby and not self.vorbei:
            self.melden("AUSRÜSTUNG GILT AB DEM NÄCHSTEN EINSTIEG")
        elif self.in_lobby and self.mit_loadouts:
            self.melden("AUSRÜSTUNG ANGELEGT")

    def _aussehen_beobachten(self) -> None:
        """Hat sich das eigene Aussehen geaendert (Menue AUSRUESTUNG)?
        Anders als das Loadout gilt es sofort: es ist nur ein Bild und kein
        Vorteil. Der Gast meldet es, der Gastgeber setzt es selbst."""
        sk, zier = self.mein_aussehen(), self.meine_zier()
        if (sk, zier) == self._sk_zuletzt:
            return
        if not self.ist_gastgeber:
            if not (self.gast.offen and self._kos_zugelassen):
                return
            self.gast.senden({"t": "aussehen", "sk": sk, "zi": list(zier)})
        elif self.ich is not None:
            self.ich.skin = sk
            laden.zier_setzen(self.ich, zier)
        self._sk_zuletzt = (sk, zier)

    def _name_quelle_lesen(self) -> tuple:
        """Woraus sich der eigene Name ergibt (sitzung.spielername): ob und
        als wer man angemeldet ist, und der Name aus der Lobbysuche. Billig
        genug fuer jedes Bild - die Adresse fragt erst spielername()."""
        konto = getattr(self.app, "konto", None)
        an = bool(konto is not None and getattr(konto, "angemeldet", False))
        try:
            eigen = str(self.app.opt["spielername"] or "")
        except (KeyError, TypeError, AttributeError):
            eigen = ""
        return (an, str(getattr(konto, "name", "") or "") if an else "",
                str(getattr(konto, "kennung", "") or "") if an else "", eigen)

    def _name_beobachten(self) -> None:
        """Hat man sich angemeldet, abgemeldet oder umbenannt (seit 0.34.215)?

        Gemeldet: statt des Namens stand bei manchen SPIELER120 oder
        SPIELER13, auch bei den anderen. Der Name wurde nur einmal gesetzt,
        als die Lobby aufging - wer sich erst danach anmeldete (beim ersten
        Mal fragt die Lobby selbst danach, oder ESC > KONTO), hiess weiter
        SPIELER mit dem Ende seiner Adresse, bis er die Lobby wechselte. Jetzt
        folgen Name und Konto der Anmeldung: beim Gastgeber gleich, der Gast
        meldet es ihm ("name").
        """
        quelle = self._name_quelle_lesen()
        if quelle == self._name_quelle:
            return
        from . import sitzung
        name = sitzung.spielername(self.app)
        kt = self._meine_kontokennung()
        if not self.ist_gastgeber:
            # Erst, wenn der Gastgeber einen angenommen hat - wie beim
            # Loadout; bis dahin bleibt die alte Quelle stehen, und es wird
            # danach noch einmal versucht.
            if not (self.gast.offen and self._kos_zugelassen):
                return
            self.gast.senden({"t": "name", "name": name, "kt": kt})
        elif self.ich is not None:
            self.ich.name = name
            self.ich.konto = kt
            self._namen_merken(self.ich)
        self.name = name
        self._name_quelle = quelle

    def _fahrzeuge_aufstellen(self) -> None:
        """Auf jedes F der Karte einen Buggy stellen. Nur beim Gastgeber;
        der Gast bekommt seine mit der Weltmeldung.

        Die Richtung steht nicht in der Karte: er schaut dorthin, wo von
        den vier Himmelsrichtungen am meisten Platz vor ihm ist - auf
        einer Strasse also die Strasse entlang und nicht gegen die
        naechste Hauswand."""
        for k in self.kaempfer.values():
            self._fahrzeug_loesen(k)
        self.fahrzeuge = []
        if not self.ist_gastgeber:
            return
        if self.schlacht and not self.in_lobby:
            # Seit 0.34.96 kommen sie an Fallschirmen in ihre Dropzonen.
            self.dropzonen_anlegen()
            return
        # Seit 0.34.59 drei Arten, jede mit ihrem Buchstaben: F Buggy,
        # P Panzer, L Panzerwagen (fahrzeug.marken).
        for marke, art in fahrzeug_modul.marken():
            for i, e in enumerate(self.welt.ebenen):
                for punkt in e.marken.get(marke, ()):
                    b = fahrzeug_modul.neu(art, punkt, i)
                    self.welt.dazu(b)
                    b.winkel = self._fahrzeug_richtung(b)
                    if hasattr(b, "aufbau"):
                        b.aufbau = b.winkel     # Turm und Ring schauen nach vorn
                    b.start = (pygame.Vector2(b.pos), b.ebene, b.winkel)
                    self.fahrzeuge.append(b)


    def _basis_fahrzeug(self, art: str, team: int):
        platz = self._fahrzeug_platz_bei(art, self.schlacht_basis(team),
                                         K.SCHLACHT["fahrzeug_umkreis"])
        if platz is None:
            return None
        pos, winkel = platz
        b = fahrzeug_modul.neu(art, pos, 0, winkel)
        self.welt.dazu(b)
        if hasattr(b, "aufbau"):
            b.aufbau = b.winkel
        b.start = (pygame.Vector2(pos), 0, winkel)
        b.basis_team = team
        self.fahrzeuge.append(b)
        return b

    def _fahrzeug_platz_bei(self, art: str, anker, umkreis: float,
                            abstand_zonen: bool = False):
        """(Ort, Richtung) fuer einen Wagen dieser Art nahe `anker`, oder
        None. Gesucht wird mit eigenem Zufall, je Versuch etwas weiter
        hinaus."""
        if anker is None:
            return None
        probe = fahrzeug_modul.neu(art, (0, 0), 0)
        probe.welt = self.welt
        zufall = random.Random(int(anker.x) * 7919 + int(anker.y) + len(self.fahrzeuge) * 31)
        # Nur, wo ein Fahrzeug auch zur Mitte kommt (seit 0.34.96): die
        # linke Basis auf STAUBTAL liegt in einem Hof, dessen Tore fuer das
        # Fahrwegenetz zu schmal sind - dort stand der Panzerwagen die ganze
        # Runde.
        netz = self.welt.fahrwege
        mitte = (self._schlacht_punkte()[2] if self.schlacht or self.__dict__.get("vorstoss_an")
                 else anker)
        mitte_frei = netz.naechste_frei(0, mitte, 12) or mitte
        haupt = netz.gebiet_bei(0, mitte_frei)
        # Liegt die Mitte in einer kleinen abgeschlossenen Ecke (seit 0.34.135
        # gesehen: auf dem neu erzeugten FLUSSTAL ein Fleck am Ufer bei der
        # Muehle), zaehlt das grosse Fahrgebiet - sonst fand kein Wagen einen Platz.
        if haupt >= 0 and netz.gebiet_groesse(0, haupt) * 20 < netz.gebiet_groesse(0, netz.groesstes_gebiet(0)):
            haupt = netz.groesstes_gebiet(0)
        for versuch in range(240):
            weit = umkreis * (0.25 + 1.75 * versuch / 240.0)
            p = anker + pygame.Vector2(zufall.uniform(-1, 1), zufall.uniform(-1, 1)) * weit
            if not self.welt.frei(p, 12.0, 0):
                continue
            if haupt >= 0 and netz.gebiet_bei(0, p) != haupt:
                continue
            probe.pos.update(p)
            hin = (mitte - p) if mitte is not anker else None
            winkel = self._fahrzeug_richtung(probe, hin)
            if (hin is not None and versuch < 200 and hin.length_squared() > 1.0
                    and pygame.Vector2(1, 0).rotate(winkel).dot(hin.normalize()) < 0.3):
                continue        # hier kaeme er nur verkehrt herum heraus: eine andere Stelle
            if not probe.passt(p, winkel):
                continue
            if any(b.lebt and b.pos.distance_to(p) < 90 for b in self.fahrzeuge):
                continue
            if abstand_zonen and any(z.pos.distance_to(p) < 110 for z in self.dropzonen):
                continue
            return pygame.Vector2(p), winkel
        return None

    @staticmethod
    def _fahrzeug_richtung(b, hin=None) -> float:
        """Wohin ein abgestellter Wagen schaut. Mit `hin` (seit 0.34.138,
        gemeldet: "manche droppen falsch rum, um 180 Grad gedreht - die Bots
        kriegen sie nie auf die Bahn"): moeglichst dorthin, in Achtelschritten,
        sofern er von dort ein Stueck weit frei losfahren kann; sonst die
        Richtung mit dem meisten Platz."""
        if hin is not None and pygame.Vector2(hin).length_squared() > 1.0:
            soll = pygame.Vector2(hin).as_polar()[1]
            for winkel in sorted((float(w) for w in range(-180, 180, 45)),
                                 key=lambda w: abs((w - soll + 180.0) % 360.0 - 180.0)):
                if abs((winkel - soll + 180.0) % 360.0 - 180.0) > 100.0:
                    break
                if not b.passt(b.pos, winkel):
                    continue
                vorn = pygame.Vector2(1, 0).rotate(winkel)
                if all(b.passt(b.pos + vorn * (8 * (i + 1)), winkel)
                       for i in range(K.SCHLACHT["drop_frei_vorn"])):
                    return winkel
        bester, weiteste = 0.0, -1
        for winkel in (0.0, 90.0, 180.0, -90.0):
            if not b.passt(b.pos, winkel):
                continue
            vorn = pygame.Vector2(1, 0).rotate(winkel)
            weit = 0
            while weit < 24 and b.passt(b.pos + vorn * (8 * (weit + 1)), winkel):
                weit += 1
            if weit > weiteste:
                bester, weiteste = winkel, weit
        return bester

    def _freier_buggy(self, k: Kaempfer):
        """Der naechste leere Buggy in Reichweite, oder None."""
        if (k.am_boden or k.flug > 0 or k.sturz_rest > 0
                or k.fahrzeug is not None):
            return None
        bester, abstand = None, 1e18
        # Ein Bot nimmt den Wagen, zu dem er ging (bots._zum_fahrzeug, seit
        # 0.34.195): neben dem Mech stand der Buggy, aus dem er eben
        # ausgestiegen war, naeher - er stieg dort ein und gleich wieder aus.
        gewollt = k.__dict__.get("bot_wagen") if k.ist_bot else None
        for b in self.fahrzeuge:
            if b.ebene != k.ebene or b.nur_bild or not b.lebt or b.kaputt:
                continue
            if b.fahrer is not None and not self._bot_raus_erlaubt(k, b):
                continue
            if k.ist_bot and b.werte.get("nur_mensch"):
                continue                # Jagdpanzer: noch nichts fuer Bots (seit 0.34.107)
            if not k.ist_bot and b.werte.get("nur_bot"):
                continue                # Flakwagen: nur Bots am Steuer (seit 0.34.114)
            d = b.pos.distance_squared_to(k.pos)
            # Jede Art hat ihre Reichweite: an einen Panzer kommt man nicht
            # so nah heran wie an einen Buggy (seit 0.34.59).
            if d <= b.werte["einsteigen"] ** 2:
                if b is gewollt:
                    return b
                if d < abstand:
                    bester, abstand = b, d
        return bester

    @staticmethod
    def _uebernahme_weite(b, v=None) -> float:
        """Bis zu diesem Abstand (zur Mitte) nimmt E einem Bot der eigenen
        Seite den Wagen ab (seit 0.34.158, gemeldet: "E hat tatsaechlich gar
        nichts gemacht"). Ein fahrender Wagen war weiter, bis das E beim
        Gastgeber ankam - der Gast sieht fremde Wagen etwas spaeter und
        seine eigene Figur kommt auch erst an. Darum waechst sie mit dem
        Tempo; gleich nach dem Druck bremst der Bot (_wartet_bis)."""
        f = K.FAHRZEUG_UEBERNEHMEN
        if v is None:
            geschw = getattr(b, "geschw", None)
            v = geschw.length() if geschw is not None else 0.0
        return b.werte["einsteigen"] + f["rand"] + v * f["nachlauf"]

    def _bot_wagen_bei(self, k: Kaempfer):
        """Der naechste Wagen mit einem Bot der eigenen Seite am Steuer in
        der Reichweite von _uebernahme_weite - oder None (beim Gastgeber)."""
        if (k.am_boden or k.flug > 0 or k.sturz_rest > 0 or k.fahrzeug is not None
                or getattr(k, "mitfahrt", None) is not None):
            return None
        bester, abstand = None, 1e18
        for b in self.fahrzeuge:
            if b.fahrer is None or b.ebene != k.ebene or b.nur_bild or not b.lebt or b.kaputt:
                continue
            wo, v = self._wagen_damals(k, b)
            if not self._bot_raus_erlaubt(k, b, wo=wo):
                continue
            d = wo.distance_squared_to(k.pos)
            if d <= self._uebernahme_weite(b, v) ** 2 and d < abstand:
                bester, abstand = b, d
        return bester

    def _wagen_gesehen(self, k, b) -> pygame.Vector2:
        """Wo ein Gast den Wagen `b` sah, als er E drueckte (seit 0.34.181):
        um seine Rueckrechnung (k.rueck, wie bei Treffern) zurueck. Gemeldet
        wurde, dass Uebernehmen beim Gast oft nicht ging - bei 250 ms Ping und
        einem schnellen Panzerwagen stand der Gast beim Gastgeber schon an
        dessen Mitte, als sein Druck ankam, und dort heisst E Aufsitzen."""
        return self._wagen_damals(k, b)[0]

    def _wagen_damals(self, k, b):
        """(Ort, Tempo) des Wagens, wie der Gast `k` ihn sah: aus den Lagen,
        die der Gastgeber fuer die Treffer-Rueckrechnung merkt (world.
        lagen_merken), sonst zurueckgerechnet. Das Tempo zaehlt mit: prallte
        der Wagen eben irgendwo an, sah der Gast ihn noch schnell (und mit der
        groesseren Reichweite, _uebernahme_weite), der Gastgeber schon stehen."""
        rueck = float(k.__dict__.get("rueck", 0.0) or 0.0)
        geschw = getattr(b, "geschw", None)
        v = geschw.length() if geschw is not None else 0.0
        if rueck <= 0.0 or geschw is None or k.ist_bot:
            return pygame.Vector2(b.pos), v
        jetzt = float(getattr(self, "_zeit", 0.0))
        welt = self.welt
        lage = welt._lagen_um(jetzt - rueck) if hasattr(welt, "_lagen_um") else None
        if lage and id(b) in lage:
            ort = pygame.Vector2(lage[id(b)][1])
            frueher = welt._lagen_um(jetzt - rueck - 0.1)
            if frueher and id(b) in frueher and frueher is not lage:
                v = max(v, ort.distance_to(pygame.Vector2(frueher[id(b)][1])) / 0.1)
            return ort, v
        return b.pos - geschw * rueck, v

    def _bot_raus_erlaubt(self, k: Kaempfer, b, seite: bool = True, wo=None) -> bool:
        """Darf `k` den Bot am Steuer von `b` hinauswerfen? Ein Mensch, der
        Bot ist von seiner Seite, nicht beim Flakwagen (nur Bots, seit
        0.34.114) - seit 0.34.134. `seite` False: ohne die Regel, an welcher
        Seite man stehen muss (waehrend des Haltens, seit 0.34.181)."""
        f = b.fahrer or self.kaempfer.get(getattr(b, "fahrer_nummer", -1))
        mitte = b.pos if wo is None else wo
        if not seite:
            pass
        elif b.art == "krad":
            # Krad (seit 0.34.157): am Beiwagen sitzt man auf, naeher am
            # Fahrer uebernimmt man. Vorher galt die Regel des Panzerwagens
            # (nur von vorn), und vor der Nase eines Krads steht niemand.
            # Seit 0.34.158 nach der Seite, nicht nach dem Abstand: die Figur
            # eines Gasts kommt beim Gastgeber etwas spaeter an, also hinter
            # einem fahrenden Krad - und hinten war man naeher am Beiwagen.
            vorn = b.vorn
            quer = pygame.Vector2(-vorn.y, vorn.x)
            seite = (b.beifahrer_sitz() - b.pos).dot(quer)
            if seite < 0.0:
                quer, seite = -quer, -seite
            if (k.pos - mitte).dot(quer) > seite * 0.5:
                return False
        elif "plaetze" in b.werte and (k.pos - mitte).dot(b.vorn) < b.werte.get("vorn", 40.0) * 0.25:
            # Ein Panzerwagen nimmt Leute mit: an der Mitte und hinten sitzt
            # man auf wie bisher - das Steuer uebernimmt, wer vorn an der
            # Seite steht (an der Fahrertuer).
            return False
        return (not k.ist_bot and getattr(f, "ist_bot", False) and 0 <= k.team == f.team
                and not b.werte.get("nur_bot") and not getattr(b, "luft", False))

    def _nachschub_nehmen(self, k: Kaempfer) -> bool:
        """E hinten an einem Trosswagen (seit 0.34.108, K.TROSSWAGEN): einmal
        Munition (die Magazine voll, dazu ein Teil des Vorrats) und ein
        Medkit, solange der Vorrat des Wagens reicht - auch an dem eines
        Gegners. Ein Spieler hoechstens alle `pause` Sekunden. True: E war
        dafuer da (auch wenn er gerade warten muss)."""
        if (k.fahrzeug is not None or getattr(k, "mitfahrt", None) is not None
                or k.am_boden or k.flug > 0 or k.sturz_rest > 0):
            return False
        for b in self.fahrzeuge:
            if (b.art != "trosswagen" or b.kaputt or b.nur_bild or not b.lebt
                    or b.ebene != k.ebene or b.nachschub <= 0
                    or not b.in_zone(k.pos, k.radius)):
                continue
            jetzt = self.welt.zeit
            if jetzt - b._entnommen.get(k.nummer, -1e9) < b.werte["pause"]:
                return True
            genommen = False
            if k.medkits < K.MEDKIT["hoechstens"]:
                k.medkits += 1
                genommen = True
            for name in k.waffen:
                d = K.WAFFEN.get(name, {})
                if d.get("magazin") and k.magazin.get(name, 0) < d["magazin"]:
                    k.magazin[name] = d["magazin"]
                    genommen = True
            if k.auffuellen(K.MUNITION["kiste_gibt"]):
                genommen = True
            if not genommen:
                return False            # alles voll: E tut, was es sonst tut
            b._entnommen[k.nummer] = jetzt
            b.nachschub -= 1
            self.welt.klang("aufheben", 0.7, b.zone_mitte(), b.ebene)
            self.welt.aufschrift(k.pos, k.ebene, "NACHSCHUB")
            return True
        return False

    def _einsteigen(self, k: Kaempfer, b, ton: bool = True) -> None:
        b.fahrer = k
        b.gas = b.lenk = 0.0
        k.fahrzeug = b
        k.im_fahrzeug = True
        # Am Steuer schiebt ihn niemand weg - er sitzt ja im Wagen.
        k.schiebbar = False
        # Und er ist kein eigenes Ziel mehr: getroffen wird der Wagen, und
        # der reicht es an ihn weiter (seit 0.34.18, fahrzeug.Buggy.schaden).
        k.trefferbar = False
        self._loslassen(k)
        k.hilft = None
        k.feuert = False
        k.zielt = False
        k.dash_rest = 0.0
        k.will.update(0, 0)
        k.tempo.update(0, 0)
        k.pos.update(b.pos)
        k.treppe_rest = K.GEFECHT["treppe_takt"]
        if ton:
            self.welt.klang("buggy_tuer", 0.8, b.pos, b.ebene)

    def _fahrzeug_loesen(self, k: Kaempfer) -> None:
        """Fahrer und Wagen trennen, ohne die Figur zu versetzen. Auch wer
        nur aufsitzt (seit 0.34.95), ist danach unten."""
        if getattr(k, "mitfahrt", None) is not None:
            self._absitzen(k, versetzen=False)
        k.funkt_rest = 0.0            # wer aussteigt, laesst das Funkgeraet
        b = getattr(k, "fahrzeug", None)
        if b is not None and b.fahrer is k:
            b.fahrer = None
            b.gas = b.lenk = 0.0
            b.feuer = b.zweit = False
        k.fahrzeug = None
        k.im_fahrzeug = False
        k.schiebbar = True
        k.trefferbar = True

    def _ausstieg_platz(self, b, k):
        """Wo `k` aus dem Wagen `b` steigt: der erste freie Platz am Ufer;
        gibt es keinen (mitten im Fluss), der erste im tiefen Wasser - dort
        schwimmt er (seit 0.34.140, gemeldet: "steigt man mitten im Fluss
        aus, ist man stuck"). None: nirgends Platz."""
        orte = b.ausstiegsorte(k.radius)
        for wasser in (False, True):
            if wasser and not k.ueber_wasser:
                break
            for p in orte:
                if self.welt.frei(p, k.radius, b.ebene, True, wasser):
                    return p
        return None

    def _aussteigen(self, k: Kaempfer) -> None:
        """Raus aus dem Wagen, auf den ersten freien Platz daneben."""
        b = k.fahrzeug
        self._fahrzeug_loesen(k)
        if b is None:
            return
        k.ebene = b.ebene
        p = self._ausstieg_platz(b, k)
        if p is not None:
            k.pos.update(p)
        # Kein Platz frei: dann bleibt er, wo der Wagen ist, und der
        # schiebt ihn im naechsten Schritt selbst hinaus.
        k.tempo.update(0, 0)
        k.treppe_rest = K.GEFECHT["treppe_takt"]
        self.welt.klang("buggy_tuer", 0.7, b.pos, b.ebene)
        # Hatte man einen Bot hinausgeworfen (seit 0.34.134): er steigt sofort
        # wieder ein, wenn er noch lebt und in der Naehe ist.
        bot = b.__dict__.pop("_bot_wartet", None)
        if (bot is not None and not k.ist_bot and bot.lebt and not bot.am_boden
                and bot.fahrzeug is None and getattr(bot, "mitfahrt", None) is None
                and self.kaempfer.get(bot.nummer) is bot and not b.kaputt
                and bot.pos.distance_to(b.pos) <= K.FAHRZEUG_UEBERNEHMEN["zurueck_weite"]):
            self._einsteigen(bot, b)

    # ---- Truppentransporter (seit 0.34.95) -------------------------------
    def _transporter_bei(self, k: Kaempfer):
        """Ein Panzerwagen in Reichweite, den jemand der eigenen Seite
        faehrt und auf dem noch Platz ist - oder None."""
        if (k.am_boden or k.flug > 0 or k.sturz_rest > 0 or k.fahrzeug is not None
                or getattr(k, "mitfahrt", None) is not None):
            return None
        bester, abstand = None, 1e18
        for b in self.fahrzeuge:
            if ("plaetze" not in b.werte or b.fahrer is None or b.kaputt or b.nur_bild
                    or not b.lebt or b.ebene != k.ebene):
                continue
            if b.fahrer.fraktion != k.fraktion:
                continue
            if len(b.mitfahrer) >= b.werte["plaetze"]:
                continue
            if getattr(b, "luft", False):
                continue                # in einen fliegenden Heli steigt niemand (seit 0.34.188)
            d = b.pos.distance_squared_to(k.pos)
            # Seit 0.34.138 zaehlt der Abstand zum Blech, nicht zur Mitte
            # (gemeldet: "hinten in den Panzerwagen einsteigen geht nicht so
            # ganz" - am Heck war man schon zu weit von der Mitte weg).
            nah = (b.beruehrt(k.pos, k.radius + K.FAHRZEUG_UEBERNEHMEN["aufsitzen_rand"])
                   if getattr(b, "rechteckig", False) else d <= b.werte["einsteigen"] ** 2)
            if nah and d < abstand:
                bester, abstand = b, d
        return bester

    def _aufsitzen(self, k: Kaempfer, b) -> None:
        b.mitfahrer.append(k)
        k.mitfahrt = b
        k.im_fahrzeug = True
        k.schiebbar = False
        k.trefferbar = False
        self._loslassen(k)
        k.hilft = None
        k.feuert = False
        k.zielt = False
        k.dash_rest = 0.0
        k.will.update(0, 0)
        k.tempo.update(0, 0)
        k.pos.update(b.pos)
        k.treppe_rest = K.GEFECHT["treppe_takt"]
        self.welt.klang("buggy_tuer", 0.7, b.pos, b.ebene)

    def _absitzen(self, k: Kaempfer, versetzen: bool = True) -> None:
        """Herunter vom Panzerwagen, auf den ersten freien Platz daneben."""
        b = getattr(k, "mitfahrt", None)
        k.mitfahrt = None
        k.im_fahrzeug = False
        k.schiebbar = True
        k.trefferbar = True
        if b is None:
            return
        if k in b.mitfahrer:
            b.mitfahrer.remove(k)
        if not versetzen:
            return
        k.ebene = b.ebene
        p = self._ausstieg_platz(b, k)
        if p is not None:
            k.pos.update(p)
        k.tempo.update(0, 0)
        k.treppe_rest = K.GEFECHT["treppe_takt"]
        self.welt.klang("buggy_tuer", 0.6, b.pos, b.ebene)

    def alle_absetzen(self, b) -> None:
        """Alle, die hinten aufsitzen, steigen ab (der Fahrer-Bot setzt ab)."""
        for k in list(b.__dict__.get("_mitfahrer") or ()):
            self._absitzen(k)

    def _mitfahren(self, k: Kaempfer, ein: dict) -> None:
        """Hinten auf dem Panzerwagen: mitfahren, sonst nichts. E steigt ab."""
        k.will.update(0, 0)
        k.tempo.update(0, 0)
        k.feuert = False
        k.zielt = False
        k.hilft = None
        self._loslassen(k)
        if getattr(k.mitfahrt, "art", "") == "krad":
            # Im Beiwagen schiesst man mit der eigenen Waffe (seit 0.34.107):
            # feuern, nachladen und die Waffe wechseln gehen wie zu Fuss; Dash,
            # Heilen, Werfen und Nahkampf nicht - man sitzt.
            k.feuert = bool(ein.get("feuert"))
            k.zielt = bool(ein.get("zielt"))
            knoepfe = ein.get("knoepfe") or []
            if isinstance(knoepfe, list) and "nachladen" in knoepfe:
                k.nachladen()
        wagen = k.mitfahrt
        if getattr(wagen, "ist_kampfheli", False):
            # Der Schuetze im Kampfheli (seit 0.34.188): der Zeiger dreht die
            # Kinnkanone, LMB feuert sie, RMB die Raketen, F die Lenkrakete.
            # Aussteigen erst am Boden - in der Luft tut E nichts.
            wagen.feuer = bool(ein.get("feuert"))
            wagen.zweit = bool(ein.get("zielt"))
            knoepfe = ein.get("knoepfe") or []
            # [F] gehalten erfasst, loslassen schiesst (seit 0.34.201); ein Tipp
            # zwischen zwei Meldungen (und jeder Bot) schiesst sofort.
            wagen.lenk_halten = bool(ein.get("fh"))
            if isinstance(knoepfe, list) and "nahkampf" in knoepfe and not ein.get("fh"):
                wagen.lenk_wunsch = True
            if self._e_gedrueckt(ein) and k.treppe_rest <= 0 and not getattr(wagen, "luft", False):
                self._absitzen(k)
            return
        if self._e_gedrueckt(ein) and k.treppe_rest <= 0:
            self._absitzen(k)

    def _mitfahrer_nachziehen(self) -> None:
        """Nach dem Weltschritt: wer aufsitzt, ist dort, wo der Wagen ist.
        Geht der Wagen hoch, fallen alle herunter und bekommen etwas ab."""
        for b in self.fahrzeuge:
            liste = b.__dict__.get("_mitfahrer")
            if not liste:
                continue
            for k in list(liste):
                if (k.mitfahrt is not b or not k.lebt
                        or self.kaempfer.get(k.nummer) is not k):
                    if k in liste:
                        liste.remove(k)
                    if k.mitfahrt is b:
                        self._absitzen(k, versetzen=False)
                    continue
                if b.kaputt or not b.lebt:
                    self._absitzen(k)
                    von = getattr(b, "kaputt_von", None)
                    if von is None or getattr(von, "fraktion", None) != k.fraktion or von is k:
                        k.schaden(b.werte["fahrer_schaden"], None, von)
                    continue
                if getattr(b, "ist_kampfheli", False) and b.fahrer is None:
                    # Der Pilot ist ausgestiegen (oder weg): der Schuetze rutscht
                    # ans Steuer (seit 0.34.188, gewuenscht).
                    self._absitzen(k, versetzen=False)
                    k.pos.update(b.pos)
                    self._einsteigen(k, b)
                    b.feuer = b.zweit = False
                    continue
                if k.am_boden or (b.art == "krad" and b.fahrer is None):
                    self._absitzen(k)
                    continue
                # Im Beiwagen sitzt er in der Mulde, nicht in der Mitte des Krads:
                # dort ist auch seine Muendung (seit 0.34.121).
                k.pos.update(b.beifahrer_sitz() if hasattr(b, "beifahrer_sitz") else b.pos)
                k.ebene = b.ebene
                k.tempo.update(0, 0)

    @staticmethod
    def _fahrer_zustand(k):
        """Fuer die Vorhersage des eigenen Wagens beim Gast (seit 0.34.154):
        alles, wovon die Fahrt abhaengt - Ort, Winkel, Tempo, Drehung,
        Radeinschlag, Kennung - und ob er gerade gar nicht selbst faehrt
        (`fest`: im Sturz, stromlos, beim Aufbauen, in der Luft, Wrack - und
        im AUTOBALL, wo Boost, Ball und die anderen Wagen mitschieben). Nur
        fuer einen Menschen am Steuer; genau, weil sich jede Rundung ueber die
        nachgerechneten Schritte aufaddiert."""
        b = k.fahrzeug
        if b is None or b.fahrer is not k or k.ist_bot:
            return None
        fest = (b.kaputt or b.emp_rest > 0.0 or b.sturz_rest > 0.0 or b.flug > 0.0
                or getattr(b, "luft", False) or b.art in K.NETZ["wagen_ohne_vorhersage"]
                or getattr(b, "phase", 0) in (1, 2) or getattr(b, "fortschritt", 0.0) > 0.0
                or getattr(b, "anhang", None) is not None or b.wagen_stoesse)
        return [round(b.pos.x, 3), round(b.pos.y, 3), round(b.winkel, 4),
                round(b.geschw.x, 3), round(b.geschw.y, 3), round(b.gier, 5),
                round(b.lenkwinkel, 5), b.kennung, b.ebene,
                1 if fest else 0]

    def _fahren(self, k: Kaempfer, will, ein: dict) -> None:
        """Am Steuer: vor und zurueck sind Gas und Bremse, links und
        rechts lenken. Geschossen, gedasht und geheilt wird nicht - die
        Haende sind am Lenkrad. E steigt aus.

        Panzer und Panzerwagen (seit 0.34.59): der Fahrer zielt mit der
        Maus, Turm bzw. MG-Ring folgen ihr (k.ziel ist schon gesetzt). Die
        linke Maustaste ist die Kanone bzw. das Ring-MG, die rechte das
        Bug-MG des Panzers. Geschossen wird mit dem Fahrzeug, nicht mit
        der eigenen Waffe."""
        b = k.fahrzeug
        # Der letzte Schritt zu Fuss darf nicht stehen bleiben: sonst laeuft
        # die Figur am Steuer weiter auf der Stelle und staubt (seit 0.34.235).
        k.will = pygame.Vector2()
        gl = ein.get("gl")
        if k.ist_bot and isinstance(gl, (list, tuple)) and len(gl) == 2:
            # Ein Bot lenkt selbst (seit 0.34.84, bots._lenken): wenden statt
            # weite Strecken rueckwaerts, der Panzer dreht auf der Stelle.
            try:
                b.gas = max(-1.0, min(1.0, float(gl[0])))
                b.lenk = max(-1.0, min(1.0, float(gl[1])))
            except (TypeError, ValueError):
                b.gas, b.lenk = 0.0, 0.0
        else:
            # Ein Stick (Touch, seit 0.34.22): der Wagen faehrt dorthin, wohin
            # er zeigt; sonst ist die Eingabe eine Richtung im Bild (W: y < 0).
            # Beides in Buggy.fahr_eingabe - die Vorhersage des Gasts rechnet
            # dasselbe (seit 0.34.154).
            b.gas, b.lenk = b.fahr_eingabe(will, bool(ein.get("rl")))
        b.handbremse = bool(ein.get("hb"))
        # AUTOBALL (seit 0.34.232): die Feuertaste ist der Boost. Beim
        # Anstoss und nach dem Ende steht alles.
        b.boost = b.mit_boost and bool(ein.get("feuert"))
        if self.mit_ball and (self.ab_anstoss > 0.0 or self.vorbei):
            b.gas = b.lenk = 0.0
            b.boost = False
        if k.ist_bot and b.__dict__.get("_wartet_bis", 0.0) > self.welt.zeit:
            # Ein Mitspieler haelt E, um zu uebernehmen: scharf anhalten und
            # warten - die Handbremse allein liess ihn 140 px weiterrutschen.
            b.gas = b.lenk = 0.0
            b.handbremse = True
            geschw = getattr(b, "geschw", None)
            v = geschw.length() if geschw is not None else 0.0
            if v > 0.0:
                geschw *= max(0.0, v - K.FAHRZEUG_UEBERNEHMEN["bremse"] * self.welt.schritt_dt) / v
        # Im Kampfheli fuehrt der Schuetze die Waffen, wenn einer vorn sitzt
        # (seit 0.34.188, Gefecht._mitfahren) - der Pilot fliegt nur.
        heli_schuetze = getattr(b, "ist_kampfheli", False) and b.schuetze is not None
        if (getattr(b, "rechteckig", False) or getattr(b, "schiesst", False)) and not heli_schuetze:
            b.feuer = bool(ein.get("feuert"))
            b.zweit = bool(ein.get("zielt"))
        if b.art == "trosswagen":
            # Rechte Maustaste: anhaengen oder abkoppeln (seit 0.34.138).
            zweit = bool(ein.get("zielt"))
            if zweit and not b.__dict__.get("_haken_alt", False):
                self._trosswagen_haken(b, k)
            b._haken_alt = zweit
        # Seit 0.34.65: was hinten heraus geht, auf den Tasten, die am
        # Steuer sonst nichts tun - R wirft Nebel, F streut Naegel.
        knoepfe = ein.get("knoepfe") or []
        if getattr(b, "ist_kampfheli", False):
            # Der Kampfheli (seit 0.34.187): RMB sind Raketen, also steigt er
            # mit Umschalt; R sinkt, F schiesst eine Lenkrakete.
            if isinstance(knoepfe, list):
                if getattr(b, "luft", False):
                    if "dash" in knoepfe:
                        if getattr(b, "landen", False):
                            b.landen_abbrechen()      # seit 0.34.201: steigen bricht ab
                        else:
                            b.hoehe_wechseln(+1)
                    if "nachladen" in knoepfe:
                        b.hoehe_wechseln(-1)
                        knoepfe = [x for x in knoepfe if x != "nachladen"]
                if not heli_schuetze:
                    b.lenk_halten = bool(ein.get("fh"))      # seit 0.34.201: halten erfasst
                if "nahkampf" in knoepfe:
                    if not heli_schuetze and not ein.get("fh"):
                        b.lenk_wunsch = True
                    knoepfe = [x for x in knoepfe if x != "nahkampf"]
        elif b.art == "tragschrauber" and getattr(b, "luft", False):
            # In der Luft (seit 0.34.147): RMB steigt eine Ebene, R sinkt eine.
            zweit = bool(ein.get("zielt"))
            if zweit and not b._zweit_alt:
                if b.landen:
                    b.landen_abbrechen()          # seit 0.34.201: steigen bricht ab
                else:
                    b.hoehe_wechseln(+1)
            b._zweit_alt = zweit
            if isinstance(knoepfe, list) and "nachladen" in knoepfe:
                b.hoehe_wechseln(-1)
                knoepfe = [x for x in knoepfe if x != "nachladen"]
        if isinstance(knoepfe, list) and not self.mit_ball:
            if "nachladen" in knoepfe:
                if b.art == "funkwagen":
                    b.modus_wechseln()          # PEILEN <-> STOEREN (seit 0.34.111)
                else:
                    b.hilfe_nutzen("hecknebel")
            if "nahkampf" in knoepfe:
                b.hilfe_nutzen("nagelstreuer")
        k.will.update(0, 0)
        k.tempo.update(0, 0)
        k.feuert = False
        k.zielt = False
        k.hilft = None
        self._loslassen(k)
        # Im AUTOBALL steigt keiner aus: zu Fuss zwischen den Wagen gaebe es
        # nur Unfaelle.
        if self._e_gedrueckt(ein) and k.treppe_rest <= 0 and not self.mit_ball:
            if getattr(b, "luft", False):
                b.landen_beginnen()             # Tragschrauber: zur Landung ansetzen
                # Ein Mensch haelt E, solange er landen will (seit 0.34.201,
                # gewuenscht: "dass man E halten muss, um zu landen"); ein Bot
                # drueckt einmal und landet.
                b._landen_halten = not getattr(k, "ist_bot", False)
            else:
                self._aussteigen(k)
        elif (getattr(b, "luft", False) and getattr(b, "landen", False)
              and b.__dict__.get("_landen_halten") and not ein.get("nutzen")):
            b.landen_abbrechen()                # E losgelassen: wieder hinauf

    def _trosswagen_haken(self, b, k) -> None:
        """Anhaengen oder abkoppeln (Trosswagen, rechte Maustaste)."""
        if b.anhang is not None:
            b.anhang._gezogen_von = None
            b.anhang = None
            self.welt.klang("buggy_tuer", 0.6, b.haken(), b.ebene)
            self.hinweis_fuer(k, "ABGEKOPPELT", 1.5)
            return
        a = b.anhang_kandidat(self.fahrzeuge)
        if a is None:
            self.hinweis_fuer(k, "NICHTS ZUM ANHÄNGEN - EIN LEERER WAGEN MUSS HINTEN STEHEN", 2.5)
            return
        b.anhang = a
        a._gezogen_von = b
        self.welt.klang("buggy_tuer", 0.8, b.haken(), b.ebene)
        self.hinweis_fuer(k, "%s ANGEHÄNGT" % a.werte.get("name", a.art.upper()), 1.5)

    def _anhaenger_ziehen(self, dt: float) -> None:
        """Was am Haken haengt, folgt der Kupplung: es dreht sich zu ihr hin und
        steht mit seiner Nase knapp dahinter (K.ABSCHLEPPEN)."""
        for b in self.fahrzeuge:
            a = getattr(b, "anhang", None)
            if a is None:
                continue
            if (b.kaputt or a not in self.fahrzeuge or a.fahrer is not None
                    or getattr(a, "luft", False) or a.ebene != b.ebene):
                b.anhang = None
                a._gezogen_von = None
                continue
            haken = b.haken()
            hin = haken - a.pos
            if hin.length_squared() < 1.0:
                continue
            winkel = math.degrees(math.atan2(hin.y, hin.x))
            nase = self._fahrzeug_vorn(a) + K.ABSCHLEPPEN["abstand"]
            neu = haken - pygame.Vector2(nase, 0).rotate(winkel)
            if a.passt(neu, winkel):
                a.pos.update(neu)
                a.winkel = winkel
                if hasattr(a, "aufbau") and not getattr(a, "fahrer", None):
                    a.aufbau = winkel
            elif a.pos.distance_to(haken) > nase + K.ABSCHLEPPEN["reissen"]:
                b.anhang = None
                a._gezogen_von = None
                self.welt.aufschrift(haken, b.ebene, "ABGERISSEN")

    def _abschleppseile_zeichnen(self, ziel) -> None:
        """Ein Seil von der Kupplung zur Nase des Anhaengers."""
        for b in self.fahrzeuge:
            a = getattr(b, "anhang", None)
            if a is None or b.ebene != self.blick:
                continue
            nase = a.pos + pygame.Vector2(self._fahrzeug_vorn(a), 0).rotate(a.winkel)
            p, q = self.kamera.zu_bild(b.haken()), self.kamera.zu_bild(nase)
            pygame.draw.line(ziel, (24, 18, 12), p, q, 3)
            pygame.draw.line(ziel, (150, 130, 96), p, q, 1)

    @staticmethod
    def _fahrzeug_vorn(v) -> float:
        """Wie weit die Nase eines Wagens vor seiner Mitte liegt."""
        w = v.werte
        if getattr(v, "rechteckig", False):
            return float(w["vorn"])
        return float(w.get("achse", 0.0)) + float(v.radius) + float(w.get("mitte", 0.0))

    def _fahrzeuge_schieben(self, dt: float) -> None:
        """Wer Gas gibt und an einen anderen Wagen stoesst, schiebt ihn, wenn
        er schwer genug ist (K.SCHIEBEN, seit 0.34.138). Bots blieben vorher
        oft an leer stehenden Wagen haengen."""
        f = K.SCHIEBEN
        gew = f["gewicht"]
        # Die Reichweite je Wagen einmal je Schritt (seit 0.34.149): vorher
        # zweimal je Paar neu gerechnet, 10 % eines ganzen Schritts. Sie
        # haengt nur an Art und Werten, nicht an der Lage - geschoben wird
        # unten nur die Lage, das Ergebnis ist also dasselbe.
        reichweite = None
        for a in self.fahrzeuge:
            if (a.fahrer is None or a.kaputt or a.nur_bild or getattr(a, "luft", False)
                    or a.wagen_stoesse          # AUTOBALL: das rechnet das Spielfeld
                    or abs(getattr(a, "gas", 0.0)) < f["gas"]):
                continue
            if reichweite is None:
                reichweite = {id(v): self._fahrzeug_reichweite(v) for v in self.fahrzeuge}
            ga = gew.get(a.art, 2)
            richtung = a.vorn * (1.0 if a.gas > 0 else -1.0)
            probe = a.pos + richtung * 4.0
            kreise = a.kreise(probe)
            ra = reichweite[id(a)]
            apos = a.pos
            for b in self.fahrzeuge:
                # Der Abstand zuerst (seit 0.34.242): fast alle sind zu weit weg.
                weit = ra + reichweite[id(b)] + 12.0
                if apos.distance_squared_to(b.pos) > weit * weit:
                    continue
                if b is a or b.nur_bild or b.ebene != a.ebene or getattr(b, "luft", False):
                    continue
                # Nur wer vorn (bzw. beim Rueckwaertsfahren hinten) im Weg
                # steht, wird geschoben (seit 0.34.157). Ein Wagen, der seitlich
                # anlag, wurde sonst in Fahrtrichtung mitgezogen und stand gleich
                # wieder im Weg - der eigene Wagen kam nicht los.
                d = b.pos - a.pos
                if d.dot(richtung) < f["vorn_anteil"] * d.length():
                    continue
                gb = gew.get(b.art, 2)
                if ga < gb or (gb > 1 and ga == 1):
                    continue
                if not any(b.beruehrt(c, a.radius) for c in kreise):
                    continue
                schub = richtung * (f["tempo"] * abs(a.gas) * dt)
                neu = b.pos + schub
                if b.passt(neu):
                    b.pos.update(neu)

    @staticmethod
    def _fahrzeug_reichweite(v) -> float:
        """So weit reicht ein Wagen hoechstens von seiner Mitte aus."""
        r = getattr(v, "huelle_radius", None)
        if r:
            return float(r)
        w = v.werte
        return float(w.get("achse", 0.0)) + float(v.radius) + abs(float(w.get("mitte", 0.0)))

    def _fahrzeuge_nachziehen(self) -> None:
        """Nach dem Weltschritt: jeder Fahrer sitzt dort, wo sein Wagen
        jetzt steht. Wer nicht mehr fahren kann - tot, am Boden, gegangen
        -, ist draussen."""
        for b in self.fahrzeuge:
            k = b.fahrer
            if k is None:
                continue
            if k.fahrzeug is not b:
                b.fahrer = None
                b.gas = b.lenk = 0.0
                continue
            if not k.lebt or self.kaempfer.get(k.nummer) is not k:
                self._fahrzeug_loesen(k)
                continue
            if b.kaputt:
                # Der Wagen ist hochgegangen: heraus, und etwas abbekommen
                # - von dem, der ihn erledigt hat. Die eigenen Leute
                # verletzen einander nicht (siehe Buggy.schaden).
                self._aussteigen(k)
                von = b.kaputt_von
                if von is None or getattr(von, "fraktion", None) != k.fraktion or von is k:
                    k.schaden(b.werte["fahrer_schaden"], None, von)
                continue
            if k.am_boden:
                # Wer am Steuer umfaellt, liegt neben dem Wagen - sonst
                # koennte ihm niemand aufhelfen.
                self._aussteigen(k)
                continue
            k.pos.update(b.pos)
            k.ebene = b.ebene
            k.tempo.update(0, 0)

    def _fahrzeuge_erneuern(self, dt: float) -> None:
        """Ausgebrannte Wracks wegraeumen und spaeter irgendwo einen neuen
        Wagen hinstellen (seit 0.34.18). Gemeldet: "respawnen random auf der
        map". Irgendwo heisst: auf der untersten Ebene, wo er passt, weit
        weg von allen und moeglichst dort, wo ihn gerade niemand sieht - ein
        Wagen, der vor den eigenen Augen aus dem Nichts erscheint, sieht
        nach Fehler aus."""
        # Je Wrack eine Wartezeit und die Art (seit 0.34.59): ein Panzer
        # kommt als Panzer wieder, nicht als Buggy.
        for b in list(self.fahrzeuge):
            if b.kaputt and b.wrack_rest <= 0.0 and b.fahrer is None:
                b.lebt = False
                self.fahrzeuge.remove(b)
                if getattr(b, "dropzone", None) is not None:
                    continue          # die Dropzone zaehlt selbst (schlacht.py)
                # In SCHLACHT kommt er an seiner Basis wieder (seit 0.34.95).
                self._fahrzeug_warte.append([b.werte["neu_nach"], b.art,
                                             getattr(b, "basis_team", -1)])
        if not self._fahrzeug_warte:
            return
        for eintrag in self._fahrzeug_warte:
            eintrag[0] -= dt
        if self._fahrzeug_warte[0][0] > 0.0:
            return
        art = self._fahrzeug_warte[0][1]
        team = self._fahrzeug_warte[0][2] if len(self._fahrzeug_warte[0]) > 2 else -1
        if team >= 0 and self.schlacht:
            if self._basis_fahrzeug(art, team) is None:
                self._fahrzeug_warte[0][0] = 1.0
            else:
                self._fahrzeug_warte.pop(0)
            return
        platz = self._fahrzeug_platz(art)
        if platz is None:
            self._fahrzeug_warte[0][0] = 1.0    # in einer Sekunde noch einmal
            return
        self._fahrzeug_warte.pop(0)
        pos, winkel = platz
        b = fahrzeug_modul.neu(art, pos, 0, winkel)
        self.welt.dazu(b)
        b.start = (pygame.Vector2(pos), 0, winkel)
        self.fahrzeuge.append(b)

    def _fahrzeug_platz(self, art: str = "buggy"):
        """(Ort, Richtung) fuer einen neuen Wagen dieser Art, oder None."""
        abstand = K.FAHRZEUG["neu_abstand"]
        probe = fahrzeug_modul.neu(art, (0, 0), 0)
        probe.welt = self.welt
        notfall = None
        for versuch in range(80):
            p = freier_punkt(self.welt, 0, self.rnd)
            probe.pos.update(p)
            winkel = self._fahrzeug_richtung(probe)
            if not probe.passt(p, winkel):
                continue
            if any(b.lebt and b.pos.distance_to(p) < 80 for b in self.fahrzeuge):
                continue
            if notfall is None:
                notfall = (pygame.Vector2(p), winkel)
            if any(k.lebt and k.pos.distance_to(p) < abstand
                   for k in self.kaempfer.values()):
                continue
            if self.sichtbar_fuer_jemanden(p):
                continue
            return pygame.Vector2(p), winkel
        return notfall

    def _fahrzeuge_neu_aufstellen(self) -> None:
        """Zu jeder neuen Runde: alle Wagen wieder heil an ihre Plaetze aus
        der Karte - auch die, die in der letzten Runde kaputt gingen."""
        for b in self.fahrzeuge:
            if b.fahrer is not None:
                self._fahrzeug_loesen(b.fahrer)
            b.lebt = False
        self._fahrzeug_warte = []
        self._fahrzeuge_aufstellen()

    def _fahrzeug_balken(self, ziel) -> None:
        """Ueber einem beschaedigten Wagen ein kleiner Balken - wie viel er
        noch aushaelt, fuer Fahrer und Angreifer gleich."""
        for b in self.fahrzeuge:
            anteil = b.leben_anteil
            if b.kaputt or anteil >= 0.999 or b.ebene != self.blick:
                continue
            # Ein Heli in der Luft (seit 0.34.196): ueber seinem Bild, nicht
            # ueber dem Boden darunter (gemeldet: Balken und Antenne standen
            # beim Schatten).
            hub = self._luft_hub(b)
            p = self.kamera.zu_bild(b.pos - pygame.Vector2(0, hub))
            if not (-40 < p.x < K.GAME_W + 40 and -40 < p.y < K.GAME_H + 40):
                continue
            breite = b.werte.get("balken_breite", K.FAHRZEUG["balken_breite"])
            hoch = 24 if not getattr(b, "rechteckig", False) else int(b.huelle_radius) + 4
            if getattr(b, "ist_heli", False):
                hoch = int(b.werte.get("balken_hoch", hoch))
            x, y = int(p.x - breite / 2), int(p.y - hoch)
            pygame.draw.rect(ziel, (12, 9, 7), (x - 1, y - 1, breite + 2, 5))
            farbe = K.C_AMBER if anteil > 0.35 else K.C_RED
            pygame.draw.rect(ziel, farbe, (x, y, max(1, int(breite * anteil)), 3))

    @staticmethod
    def _luft_hub(b) -> float:
        """Wie weit ueber seinem Ort am Boden ein Fahrzeug im Bild steht:
        die Hoehe eines Helis in der Luft, sonst 0 (seit 0.34.196)."""
        if getattr(b, "ist_heli", False) and getattr(b, "hoch_oben", False):
            return max(0.0, float(getattr(b, "hoehe", 0.0)))
        return 0.0

    @property
    def funk_an(self) -> bool:
        """Regel FUNKSPRUECHE DER BOTS (seit 0.34.96)."""
        return bool(getattr(self, "regelwerk", {}).get("funk", False))

    def _funkt(self, b) -> bool:
        """Funkt der Bot am Steuer gerade (seit 0.34.96 nur dann - wenn
        etwas passiert ist, wie bei den Funkern zu Fuss)?"""
        if b.kaputt:
            return False
        k = b.fahrer
        if k is None:
            k = self.kaempfer.get(getattr(b, "fahrer_nummer", -1))
        return (k is not None and bool(getattr(k, "ist_bot", False))
                and getattr(k, "funkt_rest", 0.0) > 0.0)

    def _funk_wellen(self, ziel) -> None:
        """Das Funkgeraet (K.FAHRZEUG_FUNK): ueber der Antenne gehen Wellen
        auf, solange ein Bot faehrt - fuer alle zu sehen, wie ein Wagen,
        der Meldung macht. Steigt er aus, ist Ruhe."""
        f = K.FAHRZEUG_FUNK
        zeit = self.welt.zeit if self.ist_gastgeber else self._zeit
        for b in self.fahrzeuge:
            if b.ebene != self.blick or not self._funkt(b):
                continue
            werte = b.werte
            lang = (werte.get("vorn", 22.0) - werte.get("hinten", -22.0)) / 2.0
            halb = werte.get("halb", 12.0)
            punkt = b.pos + pygame.Vector2(f["antenne"][0] * lang, f["antenne"][1] * halb).rotate(b.winkel)
            p = self.kamera.zu_bild(punkt - pygame.Vector2(0, self._luft_hub(b)))
            if not (-30 < p.x < K.GAME_W + 30 and -30 < p.y < K.GAME_H + 30):
                continue
            x, y = int(p.x), int(p.y)
            # Die Antenne: ein Strich nach oben mit einem Knopf.
            pygame.draw.line(ziel, (40, 34, 28), (x, y), (x, y - 7))
            pygame.draw.rect(ziel, f["farbe"], (x - 1, y - 8, 2, 2))
            phase = (zeit + b.kennung * 0.37) / f["takt"]
            for i in range(f["wellen"]):
                t = (phase + i / float(f["wellen"])) % 1.0
                r = f["radius"][0] + (f["radius"][1] - f["radius"][0]) * t
                hell = 1.0 - t
                farbe = tuple(int(c * hell + 20 * (1.0 - hell)) for c in f["farbe"])
                rect = pygame.Rect(0, 0, int(r * 2), int(r * 2))
                rect.center = (x, y - 7)
                pygame.draw.arc(ziel, farbe, rect, math.radians(35), math.radians(145), 1)

    def _mein_heli_als_schuetze(self, k):
        """Der Kampfheli, in dem `k` vorn als Schuetze sitzt - oder None. Beim
        Gast: der naechste Kampfheli mit besetztem Schuetzenplatz, auf dem er
        steht (er sitzt dort, wo der Heli ist)."""
        if self.ist_gastgeber:
            b = getattr(k, "mitfahrt", None)
            return b if getattr(b, "ist_kampfheli", False) else None
        for b in self.fahrzeuge:
            if (getattr(b, "ist_kampfheli", False) and getattr(b, "besetzt_mit", 0) > 0
                    and b.pos.distance_to(k.pos) < 12.0):
                return b
        return None

    def fahrhilfe_text(self) -> str:
        """Die Fahrhilfe: welche Taste im Fahrzeug was tut - seit 0.34.196 nur
        noch die ersten Sekunden nach dem Einsteigen (`_fahrhinweis_rest`)
        und unten in der Mitte (anzeige.py), nicht mehr dauernd unter dem
        Wagen. Leer, wenn nichts zu sagen ist."""
        ich = self.ich
        if (ich is None or not ich.lebt or ich.am_boden or self.vorbei
                or not ich.im_fahrzeug or self._fahrhinweis_rest <= 0.0):
            return ""
        if self.mit_ball:
            return self._ab_hinweis_text()
        t = self._tastenname
        taste_e = t("nutzen")
        lenken = "[%s/%s] FAHREN  [%s/%s] LENKEN" % (t("vor"), t("zurueck"), t("links"), t("rechts"))
        if self._ist_mitfahrer(ich):
            if self._mein_heli_als_schuetze(ich) is not None:
                return "[MAUS] KANONE DREHEN  [MAUS L] KANONE  [MAUS R] RAKETEN  [F] LENKRAKETE  [%s] AUSSTEIGEN" % taste_e
            return "AUFGESESSEN  [%s] ABSTEIGEN" % taste_e
        wagen = self._mein_wagen()
        if wagen is None:
            return ""
        if getattr(wagen, "ist_kampfheli", False):
            return "[%s/%s] VOR/ZURÜCK  [%s/%s] DREHEN  [UMSCHALT/%s] HÖHE  [%s HALTEN] LANDEN / AUSSTEIGEN" % (
                t("vor"), t("zurueck"), t("links"), t("rechts"), t("nachladen"), taste_e)
        if wagen.art == "tragschrauber":
            return "[%s/%s] GAS  [%s/%s] KURVE  [MAUS R/%s] HÖHE  [%s HALTEN] LANDEN / AUSSTEIGEN" % (
                t("vor"), t("zurueck"), t("links"), t("rechts"), t("nachladen"), taste_e)
        if getattr(wagen, "rechteckig", False):
            return "[%s/%s] FAHREN  [%s/%s] DREHEN  [MAUS] ZIELEN  [%s] AUSSTEIGEN" % (
                t("vor"), t("zurueck"), t("links"), t("rechts"), taste_e)
        if wagen.art == "funkwagen":
            return "%s  [R] PEILEN/STÖREN  [%s] AUSSTEIGEN" % (lenken, taste_e)
        if wagen.art in ("werfer", "spulenwagen", "trosswagen"):
            return "%s  [%s] AUSSTEIGEN" % (lenken, taste_e)
        return "[%s/%s] GAS  [%s/%s] LENKEN  [%s] HANDBREMSE  [%s] AUSSTEIGEN" % (
            t("vor"), t("zurueck"), t("links"), t("rechts"), t("dash"), taste_e)

    def _luft_sitz(self, k):
        """Das Luftfahrzeug (Tragschrauber, Kampfheli), in dem `k` sitzt, und
        sein Platz darin (0 Pilot, 1 Schuetze) - oder (None, 0). Beim Gast aus
        der Meldung: wer faehrt, und wer vorn im Kampfheli sitzt."""
        if not getattr(k, "im_fahrzeug", False):
            return None, 0
        if self.ist_gastgeber:
            b, platz = getattr(k, "fahrzeug", None), 0
            if b is None:
                b, platz = getattr(k, "mitfahrt", None), 1
        else:
            b, platz = None, 0
            for f in self.fahrzeuge:
                if getattr(f, "fahrer_nummer", -1) == k.nummer:
                    b = f
                    break
            if b is None:
                b, platz = self._mein_heli_als_schuetze(k), 1
        if b is None or not getattr(b, "ist_heli", False):
            return None, 0
        return b, platz

    def _schild_ort(self, k):
        """Wo Name, Balken und Zeichen von `k` stehen (seit 0.34.189), im Bild:
        der Ort, an dem man ihn sieht. Im Luftfahrzeug ueber dem Heli selbst -
        um seine Hoehe nach oben versetzt, wie luft.py ihn zeichnet -, der
        Schuetze eine Zeile ueber dem Piloten. Vorher standen beide bei ihrem
        Ort am Boden, also beim Schatten oder mitten auf dem Rumpf, und der
        Schuetze gar nicht. Zweiter Wert: ob er hoch oben fliegt (dann ueber
        allen Ebenen und keinem Dach)."""
        b, platz = self._luft_sitz(k)
        if b is None:
            # Am Fallschirm (seit 0.34.100) steht der Name bei der Figur oben,
            # nicht bei ihrem Schatten.
            return self.kamera.zu_bild(k.pos - pygame.Vector2(
                0, getattr(k, "schirm_hoehe", 0.0) * K.SCHLACHT["abwurf"]["bild_hub"])), False
        f = K.LUFT_SCHILD
        werte = getattr(b, "werte", {}) or {}
        halb = float(werte.get("achse", 0.0)) + float(werte.get("kreis", getattr(b, "radius", 12.0)))
        hub = max(0.0, float(getattr(b, "hoehe", 0.0))) if getattr(b, "hoch_oben", False) else 0.0
        # Abzueglich der 12 Pixel, die `_namen_zeichnen` jedem im Wagen noch
        # dazugibt - sonst kaeme die Zeile doppelt.
        # Hoehe und Rumpf in Weltpixeln (wie luft.py zeichnet: mit dem Zoom
        # kleiner), die Zeilen in Bildpixeln wie die Schrift - seit 0.34.191;
        # vorher stand alles herausgezoomt zu hoch ueber dem Heli.
        bild = self.kamera.zu_bild(b.pos - pygame.Vector2(0, hub + halb * f["ueber"]))
        return bild - pygame.Vector2(0, platz * f["zeile"] - 12.0), getattr(b, "hoch_oben", False)

    def _ist_mitfahrer(self, k) -> bool:
        """Sitzt `k` hinten auf einem Panzerwagen (und faehrt nicht)?"""
        if not k.im_fahrzeug:
            return False
        if self.ist_gastgeber:
            return getattr(k, "mitfahrt", None) is not None
        return not any(getattr(b, "fahrer_nummer", -1) == k.nummer for b in self.fahrzeuge)

    def faehrt(self, k) -> bool:
        """Sitzt `k` am Steuer? Bei Gastgeber und Gast gleich (seit 0.34.235):
        `k.fahrzeug` kennt nur der Gastgeber."""
        if getattr(k, "fahrzeug", None) is not None:
            return True
        return (not self.ist_gastgeber and bool(getattr(k, "im_fahrzeug", False))
                and not self._ist_mitfahrer(k))

    def _darf_aufsitzen(self, b) -> bool:
        """Kann ich auf diesen Wagen aufsitzen (Hinweis [E] AUFSITZEN)?"""
        ich = self.ich
        if "plaetze" not in b.werte or b.kaputt or ich is None:
            return False
        if self.ist_gastgeber:
            fahrer = b.fahrer
            frei = b.werte["plaetze"] - len(b.mitfahrer)
        else:
            fahrer = self.kaempfer.get(getattr(b, "fahrer_nummer", -1))
            frei = b.werte["plaetze"] - getattr(b, "besetzt_mit", 0)
        return (fahrer is not None and fahrer is not ich and frei > 0
                and fahrer.fraktion == ich.fraktion and not getattr(b, "luft", False))

    def _fahrzeuge_uebernehmen(self, eintraege) -> None:
        """Beim Gast: die gemeldeten Buggys hinstellen, mit Zwischenlage
        wie bei den Gegnern (vorher -> jetzt)."""
        if not isinstance(eintraege, list):
            eintraege = []
        alt = {getattr(b, "netz_kennung", 0): b for b in self.fahrzeuge}
        neu = []
        for e in eintraege:
            try:
                x, y = float(e[0]), float(e[1])
                winkel, ebene = float(e[2]), int(e[3])
                kennung, fahrer, fahrt = int(e[4]), int(e[5]), float(e[6])
                rutschen = float(e[7]) if len(e) > 7 else 0.0
                anteil = float(e[8]) if len(e) > 8 else 1.0
                # Seit 0.34.59: Art, Aufbau (Turm/Ring), Ruecklauf, Drehung,
                # und wie lange die Kanone noch laedt.
                art = str(e[9]) if len(e) > 9 else "buggy"
                aufbau = float(e[10]) if len(e) > 10 else winkel
                ruecklauf = float(e[11]) if len(e) > 11 else 0.0
                gier = float(e[12]) if len(e) > 12 else 0.0
                laden = float(e[13]) if len(e) > 13 else 0.0
                emp = float(e[14]) if len(e) > 14 else 0.0
                auf = int(e[15]) if len(e) > 15 else 0
                markiert_fuer = str(e[16])[:20] if len(e) > 16 and e[16] else ""
                nachschub = max(0, min(99, int(e[17]))) if len(e) > 17 else 0
                phase = max(0, min(3, int(e[18]))) if len(e) > 18 else 0
                phase_rest = max(0.0, min(60.0, float(e[19]))) if len(e) > 19 else 0.0
                extra = e[20] if len(e) > 20 else 0
                flug = max(0.0, min(2000.0, float(e[21]))) if len(e) > 21 else 0.0
                sturz_hoehe = max(0.0, min(2000.0, float(e[22]))) if len(e) > 22 else 0.0
                kippen = max(-90.0, min(90.0, float(e[23]))) if len(e) > 23 else 0.0
                mg_hitze = max(0.0, min(1.0, float(e[24]))) if len(e) > 24 else 0.0
                mg_heiss = max(0.0, min(30.0, float(e[25]))) if len(e) > 25 else 0.0
                boost_vorrat = max(0.0, min(K.AUTOBALL["boost_voll"], float(e[26]))) if len(e) > 26 else 0.0
                boostet = bool(e[27]) if len(e) > 27 else False
                mehr = e[28] if len(e) > 28 and isinstance(e[28], dict) else {}
            except (TypeError, ValueError, IndexError, KeyError):
                continue
            b = alt.get(kennung)
            if b is not None and b.art != art:
                b = None
            if b is None:
                b = fahrzeug_modul.neu(art, (x, y), ebene, winkel, nur_bild=True)
                b.netz_kennung = kennung
                b.welt = self.welt
            else:
                # Von dort, wo er gerade gezeichnet steht (seit 0.34.153) - vorher
                # von der vorigen Meldung: war die neue spaet, stand er dort
                # schon eine Weile, oder er war schon weitergerollt.
                gezeigt = b.netz_gezeigt(getattr(self, "_roh_vor_meldung", 1.0),
                                         getattr(self, "_takt_vor_meldung", K.NETZ["takt"]))
                if (gezeigt.distance_to((x, y)) > K.NETZ["fahrzeug_sprung"]
                        or b.ebene != ebene):
                    gezeigt = pygame.Vector2(x, y)
                b.vorher.update(gezeigt)
                b.pos.update(x, y)
            b.winkel = winkel
            b.ebene = ebene
            b.flug, b.sturz_hoehe, b.sturz_kippen = flug, sturz_hoehe, kippen
            b.mg_hitze, b.mg_heiss = mg_hitze, mg_heiss
            b.boost_vorrat, b.boostet = boost_vorrat, boostet
            k = self.kaempfer.get(fahrer) if fahrer >= 0 else None
            b.besetzt = fahrer >= 0
            b.team = k.team if k is not None else -1
            b.skin = k.skin if k is not None else ""
            # Seit 0.34.95: wer faehrt (fuer den Funk und das Aufsitzen) und
            # wie viele hinten aufsitzen.
            b.fahrer_nummer = fahrer
            b.funkt = k is not None and bool(getattr(k, "ist_bot", False))
            b.besetzt_mit = max(0, min(8, auf))
            b.markiert_fuer = markiert_fuer
            b.markiert_rest = 1.0 if markiert_fuer else 0.0
            if b.art == "trosswagen":
                b.nachschub = nachschub
            if hasattr(b, "phase"):
                b.phase, b.phase_rest = phase, phase_rest
            if hasattr(b, "netz_extra_setzen"):
                b.netz_extra_setzen(extra)
            b.netz_mehr_setzen(mehr)
            b.geschw = b.vorn * fahrt
            b.rutschen = max(0.0, min(1.0, rutschen))
            # Leben (seit 0.34.18): fuer den Balken und das Wrack.
            b.anteil = max(0.0, min(1.0, anteil))
            b.kaputt = b.anteil <= 0.0
            # Die Konsole zeigt Punkte: bis 0.34.234 stand sie beim Gast immer auf voll.
            b.leben = b.anteil * b.max_leben
            b.emp_rest = max(0.0, min(30.0, emp))
            if getattr(b, "rechteckig", False):
                b.aufbau = aufbau
                b.ruecklauf = max(0.0, min(8.0, ruecklauf))
                b.gier = max(-10.0, min(10.0, gier))
                b.takt["kanone"] = max(0.0, laden)
            neu.append(b)
        self.fahrzeuge = neu

    def _fahrhinweis_fuehren(self, dt: float) -> None:
        """Nach dem Einsteigen steht kurz, wie man faehrt und aussteigt."""
        drin = self.ich is not None and self.ich.im_fahrzeug
        if drin and not self._war_im_fahrzeug:
            self._fahrhinweis_rest = K.FAHRZEUG["hinweis_zeit"]
        self._war_im_fahrzeug = drin
        self._fahrhinweis_rest = (max(0.0, self._fahrhinweis_rest - dt)
                                  if drin else 0.0)

    def _fahrzeug_hinweis(self, ziel) -> None:
        """Neben einem leeren Buggy in Reichweite: [E] EINSTEIGEN. Im
        Wagen, die ersten Sekunden: wie man faehrt und wieder rauskommt."""
        self._gast_halten_gesehen = False
        self._fahrzeug_hinweis_zeichnen(ziel)
        if not self.ist_gastgeber and not self._gast_halten_gesehen:
            self._gast_halten_fuehren(None)       # kein Bot-Wagen in Reichweite

    def _uebernehmen_zeigen(self, ziel, b, ich, taste_e: str) -> None:
        """Unter einem Bot-Wagen der eigenen Seite: der Hinweis zum Halten
        und, solange gehalten wird, der Balken."""
        p = self.kamera.zu_bild(b.pos)
        unten = int(getattr(b, "huelle_radius", 22)) + 8
        anteil = self.uebernehmen_anteil(ich)
        SCHRIFT.zeichnen(ziel, "[%s] HALTEN: STEUER ÜBERNEHMEN" % taste_e, int(p.x),
                         int(p.y) + unten, K.C_CREAM, 1, ausrichtung="mitte")
        if anteil > 0.0:
            balken = pygame.Rect(int(p.x) - 30, int(p.y) + unten + 10, 60, 3)
            pygame.draw.rect(ziel, (20, 14, 10), balken.inflate(2, 2))
            pygame.draw.rect(ziel, K.C_TEAL, (balken.x, balken.y, int(60 * anteil), 3))

    def _laufendes_uebernehmen(self, ich):
        """Der Wagen, an dem `ich` gerade E zum Uebernehmen haelt, oder None."""
        if self.ist_gastgeber:
            lauf = ich.__dict__.get("_uebernehmen")
        else:
            lauf = self.__dict__.get("_gast_halten")
        if lauf is None:
            return None
        b = lauf[0]
        if b not in self.fahrzeuge or b.kaputt or b.ebene != ich.ebene:
            return None
        # Hat der Gastgeber das Halten bestaetigt, entscheidet er allein: seine
        # Reichweite gilt vom Beginn an, die hier schrumpft mit dem Bremsen -
        # und der Balken brach ab, obwohl die Uebernahme klappte (0.34.227).
        if (b.pos.distance_to(ich.pos) > self._uebernahme_weite(b) + K.FAHRZEUG_UEBERNEHMEN["halten_rand"]
                and (self.ist_gastgeber or ich.__dict__.get("_ue_wirt", 0.0) <= 0.0)):
            return None
        return b

    def _gast_halten_vom_wirt(self, ich) -> None:
        """Beim Gast: der Gastgeber meldet ein laufendes Halten ("ue"), das hier
        niemand zaehlt - dann zaehlt es ab jetzt mit (seit 0.34.227). Der Gast
        drueckt, was er eben noch sah: der Gastgeber rechnet dafuer zurueck und
        nimmt an, waehrend der Gast im eigenen Bild schon an der Mitte des
        Wagens steht. Dann fehlte der Balken ganz."""
        wirt = float(ich.__dict__.get("_ue_wirt", 0.0))
        if (self.ist_gastgeber or wirt <= 0.0 or self.__dict__.get("_gast_halten") is not None
                or not self.app.eingabe.gehalten("nutzen")):
            return
        wagen = [b for b in self.fahrzeuge if not b.kaputt and b.ebene == ich.ebene
                 and self._bot_raus_erlaubt(ich, b, seite=False)]
        if wagen:
            b = min(wagen, key=lambda w: w.pos.distance_squared_to(ich.pos))
            # Die Meldung ist mindestens einen Sendetakt alt.
            self._gast_halten = (b, self._zeit - wirt * K.FAHRZEUG_UEBERNEHMEN["halten"] - K.NETZ["takt"], True)

    def _fahrzeug_hinweis_zeichnen(self, ziel) -> None:
        ich = self.ich
        if ich is None or not ich.lebt or ich.am_boden or self.vorbei:
            return
        taste_e = self._tastenname("nutzen")
        if ich.im_fahrzeug:
            # Seit 0.34.196 steht im Fahrzeug nichts mehr am Wagen (gewuenscht:
            # "nicht mehr da einfach drunter schreiben die ganze Zeit, was
            # welcher Input macht"). Munition und Zustand zeigt die Konsole an
            # den Raendern (fahrzeug_konsole.py), die Fahrhilfe steht nach dem
            # Einsteigen kurz unten in der Mitte (anzeige.py, fahrhilfe_text).
            return
        if ich.flug > 0 or ich.ebene != self.blick:
            return
        for b in self.fahrzeuge:
            # Hinten am Trosswagen (seit 0.34.108): Nachschub holen.
            if (b.art == "trosswagen" and not b.kaputt and b.ebene == ich.ebene
                    and b.nachschub > 0 and b.in_zone(ich.pos, ich.radius)):
                p = self.kamera.zu_bild(b.zone_mitte())
                SCHRIFT.zeichnen(ziel, "[%s] NACHSCHUB (%d)" % (taste_e, b.nachschub),
                                 int(p.x), int(p.y) + 18, K.C_CREAM, 1, ausrichtung="mitte")
                return
        self._gast_halten_vom_wirt(ich)
        laeuft = self._laufendes_uebernehmen(ich)
        if laeuft is not None:
            # Wer schon haelt, sieht Text und Balken weiter, auch wenn der
            # Wagen beim Bremsen noch ein Stueck rollt (seit 0.34.181).
            if not self.ist_gastgeber:
                self._gast_halten_fuehren(laeuft)
                self._gast_halten_gesehen = True
            self._uebernehmen_zeigen(ziel, laeuft, ich, taste_e)
            return
        for b in self.fahrzeuge:
            besetzt = b.fahrer is not None or b.besetzt
            if b.kaputt or b.ebene != ich.ebene:
                continue
            d2 = b.pos.distance_squared_to(ich.pos)
            nah = d2 <= b.werte["einsteigen"] ** 2
            if besetzt and "plaetze" in b.werte and getattr(b, "rechteckig", False):
                # Aufsitzen nach dem Abstand zum Blech (seit 0.34.138).
                nah = nah or b.beruehrt(ich.pos, ich.radius + K.FAHRZEUG_UEBERNEHMEN["aufsitzen_rand"])
            fahrer = b.fahrer if self.ist_gastgeber else self.kaempfer.get(getattr(b, "fahrer_nummer", -1))
            bot_steuer = (besetzt and fahrer is not None and getattr(fahrer, "ist_bot", False)
                          and fahrer.fraktion == ich.fraktion and self._bot_raus_erlaubt(ich, b))
            if bot_steuer:
                # Dieselbe Reichweite wie das E beim Gastgeber (seit 0.34.158).
                nah = nah or d2 <= self._uebernahme_weite(b) ** 2
            if not nah:
                continue
            if bot_steuer:
                # Ein Bot der eigenen Seite am Steuer (seit 0.34.138: halten).
                if not self.ist_gastgeber:
                    self._gast_halten_fuehren(b)
                    self._gast_halten_gesehen = True
                self._uebernehmen_zeigen(ziel, b, ich, taste_e)
                return
            if besetzt and not self._darf_aufsitzen(b):
                continue
            p = self.kamera.zu_bild(b.pos)
            unten = int(b.huelle_radius) + 8 if getattr(b, "rechteckig", False) else 30
            if besetzt:
                drauf = len(b.mitfahrer) if self.ist_gastgeber else getattr(b, "besetzt_mit", 0)
                text = ("[%s] ALS SCHÜTZE EINSTEIGEN" % taste_e if getattr(b, "ist_kampfheli", False)
                        else "[%s] AUFSITZEN (%d/%d)" % (taste_e, drauf, b.werte["plaetze"]))
            else:
                text = "[%s] EINSTEIGEN" % taste_e
            SCHRIFT.zeichnen(ziel, text, int(p.x), int(p.y) + unten, K.C_CREAM, 1,
                             ausrichtung="mitte")
            return


    def _schritt_gastgeber(self, dt: float) -> None:
        self.hinweis = ""
        self._meldung_rest = max(0.0, self._meldung_rest - dt)
        if self._meldung_rest > 0:
            self.hinweis = self._meldung
        self.gastgeber.annehmen()
        if self.ansager is not None:
            self.ansager.schritt(self._ansage)
        self._aushang_fuehren(dt)

        for nummer, nachricht in self.gastgeber.holen():
            art = nachricht.get("t")
            if art == "hallo":
                if self.passwort and (netz.passwort_saeubern(
                        str(nachricht.get("wort", ""))) != self.passwort):
                    # Falsches Kennwort: hoeflich absagen und auflegen.
                    # Der Platz wird nicht belegt, der Name nicht
                    # uebernommen, und die Runde merkt nichts davon.
                    self.gastgeber.an_einen(nummer, {"t": "abgelehnt",
                                                     "grund": "KENNWORT FALSCH"})
                    leitung = self.gastgeber.leitungen.get(nummer)
                    if leitung is not None:
                        leitung.schliessen("Kennwort falsch")
                    continue
                if not self._version_passt(nummer, nachricht):
                    continue
                if nummer not in self.kaempfer:
                    try:
                        wunsch = int(nachricht.get("team", -1))
                    except (TypeError, ValueError):
                        wunsch = -1
                    k = self._dazu(nummer, nachricht.get("name", "GAST"),
                                   wunsch,
                                   konto_modul.loadout_saeubern(
                                       nachricht.get("lo")))
                    k.konto = str(nachricht.get("kt") or "")[:64]
                    k.skin = figuren.saeubern(nachricht.get("sk"))
                    laden.zier_setzen(k, laden.zier_saeubern(nachricht.get("zi")))
                    self._namen_merken(k)
                    self.gastgeber.an_einen(nummer, self._willkommen(nummer, k))
                    # Und gleich den Plan: wer in die Lobby kommt, soll
                    # sehen, was als Naechstes gespielt wird.
                    self.gastgeber.an_einen(nummer, self._plan_meldung())
                    # Dazu die Spielerkosmetik, die schon da ist.
                    self._kos_neuer_gast(nummer)
            elif art == "kacheln_bitte":
                # Ein Gast liegt zurueck (seit 0.34.170): die ganze Liste.
                self.gastgeber.an_einen(nummer, {
                    "t": "kacheln", "kr": int(getattr(self, "kachel_runde", 0)),
                    "liste": [z[:4] for z in self.welt.kachel_log]})
            elif art == "ein":
                k = self.kaempfer.get(nummer)
                if k is not None:
                    # Seit 0.34.104 ueber den Eingabepuffer (gastseite.WirtTeil):
                    # die Bewegung genau so lange, wie der Gast sie meinte,
                    # alles andere sofort.
                    self._eingabe_vom_gast(k, nachricht)
            elif art == "loadout":
                # Der Gast hat sein Loadout im Spiel geaendert (seit
                # 0.34.12). Bis dahin kannte der Gastgeber nur das aus dem
                # "hallo" - jede spaetere Aenderung kam nie an, auch nicht
                # zum naechsten Einstieg oder zur naechsten Runde.
                k = self.kaempfer.get(nummer)
                if k is not None:
                    lo = konto_modul.loadout_saeubern(nachricht.get("lo"))
                    if lo is not None:
                        k.angemeldet = lo
                        self._lobby_umruesten(k)
            elif art == "marke":
                # Ein Zeichen fuer sein Team (seit 0.34.227, komfort.py).
                k = self.kaempfer.get(nummer)
                if k is not None and k.lebt and not self.in_lobby and not self.vorbei:
                    self.marke_setzen(k, nachricht.get("x"), nachricht.get("y"), nachricht.get("e"))
            elif art == "ping":
                self.gastgeber.an_einen(nummer, {"t": "pong", "v": nachricht.get("v")})
            elif art == "einstieg":
                # Wo er nach dem Tod einsteigen will (seit 0.34.131, Front).
                k = self.kaempfer.get(nummer)
                if k is not None:
                    k.einstieg_wahl = str(nachricht.get("wahl", ""))[:6]
            elif art == "belohnung":
                # Ein Kauf im Nachschubmenue (seit 0.34.96, SCHLACHT).
                k = self.kaempfer.get(nummer)
                if k is not None and self.kauf_an:
                    try:
                        punkt = (float(nachricht.get("x", 0.0)), float(nachricht.get("y", 0.0)))
                        punkt2 = None
                        if "x2" in nachricht:
                            punkt2 = (float(nachricht.get("x2", 0.0)), float(nachricht.get("y2", 0.0)))
                        # "bots": gekaufte Besatzung (seit 0.34.188).
                        self.belohnung_kaufen(k, str(nachricht.get("was", "")), punkt,
                                              gratis=bool(nachricht.get("gratis")),
                                              punkt2=punkt2,
                                              besatzung=max(0, min(9, int(nachricht.get("bots", 0)))))
                    except (TypeError, ValueError):
                        pass
            elif art == "aussehen":
                # Ein anderes Aussehen (seit 0.34.60). Gilt sofort: es
                # aendert nichts am Gefecht, nur das Bild.
                k = self.kaempfer.get(nummer)
                if k is not None:
                    k.skin = figuren.saeubern(nachricht.get("sk"))
                    laden.zier_setzen(k, laden.zier_saeubern(nachricht.get("zi")))
            elif art == "auftakt":
                # Mit dem Vorspann durch (seit 0.34.225, sequenz_teil.py).
                if self.auftakt is not None and nachricht.get("nr") == self.auftakt[0]:
                    self._auftakt_durch.add(nummer)
            elif art == "szene":
                # Schaut er noch seine Schlussszene? Dann haelt die Uhr der Siegtafel.
                self._ende_schauen = (set(self._ende_schauen) | {nummer} if nachricht.get("an")
                                      else set(self._ende_schauen) - {nummer})
            elif art == "name":
                # Der Gast hat sich angemeldet oder umbenannt (seit
                # 0.34.215, _name_beobachten): Name und Konto gelten ab
                # jetzt, auch fuer die Statistik.
                k = self.kaempfer.get(nummer)
                if k is not None:
                    k.name = netz.name_saeubern(str(nachricht.get("name", "") or ""))
                    k.konto = str(nachricht.get("kt") or "")[:64]
                    self._namen_merken(k)
            elif art in ("kos", "kos_hat", "kos_weg"):
                # Spielerkosmetik - nur von dem, der schon dabei ist.
                if nummer in self.kaempfer:
                    self._kos_vom_gast(nummer, nachricht)

        for nummer in self.gastgeber.gegangen():
            k = self.kaempfer.pop(nummer, None)
            if k is not None:
                k.lebt = False
                self._schwer_fallen_lassen(k)     # wer geht, laesst sie da

        if self._auftakt_schritt(dt):
            # Noch laeuft bei jemandem der Vorspann (seit 0.34.225): die Welt
            # steht, nur das Netz geht weiter.
            self._kosmetik_schritt()
            self._welt_senden(dt)
            return

        if self.ich is not None:
            self._anwenden(self.ich, self._meine_eingabe())
        # Bots: nachzaehlen, dann jeder seine Eingabe wie ein Gast.
        self._bots_fuehren(dt)
        self.absprung_schritt(dt)           # Kapseln im Fall (seit 0.34.182)
        if self.mit_ball:
            self._ab_bots_steuern(dt)       # nur im Match-Test (Testmodus)
        else:
            self._bots_steuern(dt)
        self._markierungen_ablaufen(dt)
        self._kosmetik_schritt()

        if self.in_lobby:
            # Keine Wellen, keine Beute, kein Ende - nur das Gehege.
            self._lobby_schritt(dt)
        elif not self.vorbei:
            if self.mit_ball:
                self._autoball(dt)
            else:
                self._beute_nachlegen(dt)
            self._wellen(dt)
            self.evak_schritt(dt)         # EVAKUIERUNG (seit 0.34.174): Relais, Ruf, Landung
            self.mk_schritt(dt)           # MECHKOENIG (seit 0.34.175): Abwurf, Punkte je Sekunde
            self.kv_schritt(dt)           # KONVOI (seit 0.34.176): der Wagen faehrt, Kontrollpunkte
            self.sl_schritt(dt)           # STURMLANDUNG (seit 0.34.178): Masten, Sieg
            self._zone(dt)
            self._runden(dt)
        self._gegnerlast_zaehlen()
        self._rpg_regeln()
        self._bewegung_fuehren()
        self.welt.schritt(dt)
        self._bewegung_gezaehlt()
        # Nach den Wagen und vor den Fahrern: Ball und Stoesse (autoball.py).
        self._ab_physik(dt)
        if K.NETZ["rueck_an"] and self.gastgeber.leitungen:
            # Fuer die Treffer-Rueckrechnung (seit 0.34.105): wo alle stehen,
            # nach der Uhr, die auch in den Weltmeldungen steht ("zt").
            self.welt.lagen_merken(self._zeit)
        for k in self.kaempfer.values():
            if k.__dict__.get("ein_nr", -1) >= 0:
                k.ein_seit += dt
        self._fahrzeuge_nachziehen()
        self._mitfahrer_nachziehen()
        self._fahrzeuge_erneuern(dt)
        self._fahrzeuge_schieben(dt)       # seit 0.34.138
        self._anhaenger_ziehen(dt)          # seit 0.34.138
        self.funkwagen_schritt(dt)
        self.werfer_schritt(dt)
        self.sold_schritt(dt)                 # Punkte fuer alle (seit 0.34.138)
        self.tragschrauber_schritt(dt)
        self.kampfheli_schritt(dt)            # seit 0.34.187
        self.luft_stoss_schritt(dt)           # seit 0.34.196: Helis stossen aneinander
        if self.ffa_nachschub:
            # Jeder gegen jeden mit NACHSCHUB (seit 0.34.216): Abwuerfe laufen
            # wie im Testmodus, dazu die Startpunkte.
            self.nachschub_an = True
            self._ffa_punkte_geben()
        if not self.schlacht and self.__dict__.get("nachschub_an"):
            # Testmodus (seit 0.34.100): Abwuerfe, Drohnen und Fallschirmjaeger
            # aus dem Spawner, ohne SCHLACHT.
            self.schlacht_schritt(dt)
        self.front_schritt(dt)          # prueft selbst, ob die Front gilt (auch Testmodus)
        if not self.stellung and self.__dict__.get("st_landungen"):
            self.landungen_schritt(dt)  # Landungen aus dem Spawner des Testmodus (seit 0.34.185)
        if self.schlacht:
            self.schlacht_schritt(dt)
            self.stellung_schritt(dt)         # STELLUNG (seit 0.34.173): Wellen und Bauzeit
        if self.schlacht or self.__dict__.get("uf_test_kolonne") is not None:
            self.ueberfall_schritt(dt)        # UEBERFALL (seit 0.34.195): die Kolonne (auch im Testmodus)
            for b in self.fahrzeuge:
                if b.fahrer is not None and not b.kaputt:
                    b._zuletzt_team = (getattr(b.fahrer, "team", -1), self.welt.zeit)
                if b.kaputt and not getattr(b, "_punkte_gebucht", False):
                    b._punkte_gebucht = True
                    von = getattr(b.kaputt_von, "von", b.kaputt_von)
                    # Wem es gehoerte: wer es in den letzten Sekunden gefahren
                    # hat (seit 0.34.135, gemeldet: stieg ein Gegner-Bot aus
                    # einem Wagen der eigenen Basis und man zerstoerte ihn, gab
                    # es nichts), sonst die Seite seiner Basis.
                    zuletzt = b.__dict__.get("_zuletzt_team")
                    seite = (zuletzt[0] if zuletzt is not None
                             and self.welt.zeit - zuletzt[1] <= K.SCHLACHT["fahrzeug_zuletzt"]
                             else getattr(b, "basis_team", -2))
                    if von is not None and getattr(von, "team", -1) != seite:
                        if hasattr(von, "zaehlen"):
                            von.zaehlen("fahrzeuge")      # Statistik der Siegtafel (0.34.154)
                        self.schlacht_punkte(von, self.fahrzeug_punkte(b.art),
                                             "%s ZERSTÖRT" % b.werte.get("name", b.art.upper()))
                        self.serie_punkte(von, "fahrzeug")
        if self.in_lobby:
            self._lobby_munition()        # nach dem Schuss, siehe dort
        self._ziehen(dt)
        self._revive(dt)
        self._tote_abrechnen(dt)
        self.tod_info_fuehren()             # wer liegt, liest, wer das war (seit 0.34.227)
        self._ende_pruefen(dt)
        self._plan_fuehren(dt)

        self._zwischenstand_schicken(dt)
        self._welt_senden(dt)

    def _welt_senden(self, dt: float) -> None:
        self._seit_senden += dt
        if self._seit_senden >= K.NETZ["takt"]:
            # Abgezogen, nicht auf null gesetzt: sonst geht bei jedem
            # Senden der Rest verloren, und der tatsaechliche Takt haengt
            # davon ab, wie das Bildmass zum Netztakt passt. Bei 1/120 zu
            # 1/60 ginge es gerade auf, bei jedem anderen Verhaeltnis
            # schleicht sich ein Fehler ein, der die Meldungen ungleich
            # verteilt - und ungleich verteilte Meldungen sehen aus wie
            # springende Granaten.
            self._seit_senden -= K.NETZ["takt"]
            if self.gastgeber.leitungen:
                self.gastgeber.an_alle(self._weltmeldung())
            else:
                # Ohne Gast liest die Meldung niemand, und gebaut kostet sie
                # je Kaempfer ein grosses Woerterbuch - bei vielen Bots,
                # auch liegenden, ein spuerbarer Teil des Bildes (seit
                # 0.34.55, gemeldet: "die performance leidet noch immer
                # unter vielen bots am boden"). Die Wirkungen leeren wie
                # sonst, damit ein spaeter kommender Gast keine alten
                # Explosionen sieht.
                self._wirkung = []
                self._kleinkram_zahl = 0

    def _aushang_fuehren(self, dt: float) -> None:
        """Die eigene Lobby in der Serverliste (seit 0.34.155, serverliste.py):
        nur mit Online-Code, angemeldet und eingeschaltet. Der Testmodus und die
        Pruefungen (ohne Tunnel) haengen nie aus."""
        # Erst, wenn mit dem Code jemand hereinkommt (seit 0.34.254): sonst
        # stand die Lobby in der Liste, und jeder Beitritt scheiterte.
        code = self.gastgeber.code if getattr(self.gastgeber, "erreichbar", False) else ""
        if not code and self.__dict__.get("aushang") is None:
            return
        from . import serverliste
        if self.__dict__.get("aushang") is None:
            self.aushang = serverliste.Aushang(self.app)
        try:
            an = bool(self.app.opt["serverliste"])
        except (KeyError, TypeError, AttributeError):
            an = True
        self.aushang.schritt(dt, self._ansage, code, an)

    def _ansage(self) -> dict:
        """Was die Lobbysuche ueber diese Runde erfaehrt (lan.py).

        Nur, was man zum Waehlen braucht. Das Kennwort selbst geht nie
        hinaus, nur ob eines gilt.
        """
        return {"name": self.name, "port": self.gastgeber.port,
                "version": K.VERSION,
                # Nur echte Spieler (seit 0.34.239): Bots belegen keinen Platz,
                # und mit ihnen stand eine SCHLACHT in der Liste als VOLL.
                "spieler": sum(1 for k in self.kaempfer.values() if not k.ist_bot),
                # Der Gastgeber zaehlt mit: er ist einer der Spieler, aber
                # keiner der K.NETZ["hoechstens"] Gaeste.
                "hoechstens": K.NETZ["hoechstens"] + 1,
                "lobby": bool(self.in_lobby),
                "modus": K.MODI[self.modus]["name"],
                "karte": self.karte, "passwort": bool(self.passwort)}

    @property
    def aufgenommen(self) -> bool:
        """Beim Gast: hat der Gastgeber schon Willkommen gesagt?"""
        return bool(self._kos_zugelassen)

    def melden(self, text: str, dauer: float = 4.0) -> None:
        """Ein Hinweis, der ein paar Sekunden stehen bleibt."""
        self._meldung = str(text)
        self._meldung_rest = float(dauer)
        self.hinweis = self._meldung

    def ansagen(self, text: str, dauer: float = 4.0, funkbild: str = "") -> None:
        """Eine Ansage der Spielart, die alle lesen (seit 0.34.207). Anders
        als `melden` (das nur den eigenen Bildschirm meint, etwa "+20 PUNKTE")
        geht sie mit der Weltmeldung an jeden Gast. `funkbild` (seit 0.34.225):
        dazu das kleine Fenster am Rand (sequenz_teil.FUNKBILDER)."""
        self._meldung = str(text)
        self._meldung_rest = float(dauer)
        nr = (self._spielansage[0] if self._spielansage else 0) + 1
        self._spielansage = [nr, self._meldung, round(float(dauer), 1), str(funkbild)]
        if funkbild:
            self.funkbild(funkbild)
        self._spielansage_bis = self._zeit + float(dauer)

    def sichtbar_fuer_jemanden(self, pos) -> bool:
        """Liegt die Stelle im Bild irgendeines Spielers?

        Gerechnet mit der groessten Sichtweite und ohne Ebenen: wer auf
        einem Plateau steht, sieht auf den Sand hinunter. Lieber einmal zu
        oft "sichtbar" als ein Gegner, der vor jemandes Augen verschwindet.
        """
        bx, by = K.GEGNER_MP["sicht_halb"]
        for k in self.kaempfer.values():
            # Bots schauen auf keinen Bildschirm (seit 0.34.18).
            if not k.lebt or k.ist_bot or getattr(k, "ki_unsichtbar", False):
                continue
            if abs(k.pos.x - pos.x) < bx and abs(k.pos.y - pos.y) < by:
                return True
        return False

    def _gastgeber_name(self) -> str:
        """Beim Gast: wie der Gastgeber heisst. Er hat immer die Nummer 0."""
        k = self.kaempfer.get(0)
        return k.name if k is not None else ""

    def heim(self, hinweis: str = "") -> None:
        """Zurueck in die eigene Lobby. Ohne `heimkehr`: hinaus wie frueher."""
        if not self.heimkehr:
            self.app.laeuft = False
            return
        from . import sitzung
        if sitzung.eigene_lobby(self.app, hinweis) is None:
            # Kein Port frei - sehr unwahrscheinlich, aber dann lieber
            # sauber zu als ein Fenster ohne Szene.
            print("Keine eigene Lobby moeglich: alle Ports belegt.")
            self.app.laeuft = False

    def _willkommen(self, nummer: int, k: Kaempfer | None) -> dict:
        """Alle Regeln der Runde in einer Nachricht.

        Dieselbe Nachricht geht zweimal hinaus: beim Verbinden an einen
        Gast, und als "neustart" an alle, wenn der Gastgeber im Menue
        etwas geaendert hat. Sie darf darum keinen Gast voraussetzen -
        mit nummer = -1 gilt sie fuer alle.
        """
        # Die Regeln als eine Sammlung (regeln.py) - der Gast saeubert sie
        # mit derselben Tabelle, mit der sie hier gebaut wurden. Eine neue
        # Regel kommt dadurch ohne eine Zeile hier beim Gast an.
        return {"t": "willkommen", "id": nummer,
                "name": k.name if k is not None else "",
                "version": K.VERSION,
                "regeln": dict(self.regelwerk, karte=self.karte)}

    def _version_passt(self, nummer: int, hallo: dict) -> bool:
        """Beim Gastgeber: hat der Neue genau meine Version? Sonst absagen.

        Genau dieselbe, nicht "ungefaehr": Gastgeber und Gast teilen sich
        die Arbeit (der Gast schickt Druecke, der Gastgeber rechnet), und
        ein Fehler, der in einer Version behoben ist, kommt mit der
        anderen zurueck - so war es mit der Treppe in 0.27.0. Lieber gar
        kein Gefecht als eines, in dem sich Fehler einschleichen, die
        keiner mehr nachvollziehen kann.

        Der Grund ist kurz genug fuer die Anzeige alter Gaeste, die noch
        keine eigene Tafel dafuer haben (sie zeigen 24 Zeichen). Ein Gast
        von vor 0.27.1 schickt gar keine Version - auch er wird abgewiesen.
        """
        seine = str(hallo.get("version", "") or "")[:16]
        if seine == K.VERSION:
            return True
        self.gastgeber.an_einen(nummer, {
            "t": "abgelehnt", "grund": "VERSION %s NÖTIG" % K.VERSION,
            "version": K.VERSION, "deine": seine})
        leitung = self.gastgeber.leitungen.get(nummer)
        if leitung is not None:
            leitung.schliessen("Version passt nicht")
        name = netz.name_saeubern(str(hallo.get("name", "GAST")))
        print("Abgewiesen: %s hat Version %s, hier laeuft %s."
              % (name, seine or "vor 0.27.1", K.VERSION))
        self._meldung = "%s ABGEWIESEN: VERSION %s" % (name, seine or "ALT")
        self._meldung_rest = 4.0
        self.hinweis = self._meldung
        return False

    def _version_vom_gastgeber(self, nachricht: dict) -> bool:
        """Beim Gast: hat der Gastgeber genau meine Version?

        Die andere Richtung derselben Pruefung - fuer den Fall, dass der
        Gastgeber der Aeltere ist. Ein Gastgeber von vor 0.27.1 prueft
        selbst nicht und schickt keine Version; dann sagt der Gast ab.
        """
        seine = str(nachricht.get("version", "") or "")[:16]
        if seine == K.VERSION:
            return True
        self._version_falsch(seine)
        return False

    def _version_falsch(self, beim_gastgeber: str) -> None:
        self.versionsfehler = (K.VERSION, beim_gastgeber)
        self.abgewiesen = "FALSCHE VERSION"
        print("Falsche Version: du hast %s, der Gastgeber %s. Beide brauchen "
              "denselben Stand." % (K.VERSION, beim_gastgeber or "eine aeltere"))
        self.gast.schliessen()

    def _versionsfehler_zeichnen(self, ziel) -> None:
        """Die Tafel, wenn die Versionen nicht passen.

        Vorher stand bei jeder Absage eine Zeile "ABGEWIESEN: ..." unten im
        Bild, ueber einer leeren Testkarte. Bei einer falschen Version
        reicht das nicht: man muss wissen, **wer** die andere hat und was
        jetzt zu tun ist.
        """
        meine, seine = self.versionsfehler
        f = SCHRIFT
        ui.schleier(ziel, 225)
        r = pygame.Rect(K.GAME_W // 2 - 200, K.GAME_H // 2 - 78, 400, 156)
        ui.kasten(ziel, r, K.C_RED, (14, 9, 7), 5)
        mitte = r.centerx
        f.zeichnen(ziel, "FALSCHE VERSION", mitte, r.y + 12, K.C_RED, 2,
                   ausrichtung="mitte")
        f.zeichnen(ziel, "DU HAST", mitte - 60, r.y + 44, K.C_MUTED, 1,
                   ausrichtung="mitte")
        f.zeichnen(ziel, meine, mitte - 60, r.y + 56, K.C_CREAM, 2,
                   ausrichtung="mitte")
        f.zeichnen(ziel, "DER GASTGEBER", mitte + 60, r.y + 44, K.C_MUTED, 1,
                   ausrichtung="mitte")
        f.zeichnen(ziel, seine or "ÄLTER", mitte + 60, r.y + 56, K.C_AMBER, 2,
                   ausrichtung="mitte")
        if not seine or _version_kleiner(seine, meine):
            rat = "DER GASTGEBER MUSS SEIN SPIEL AKTUALISIEREN."
        else:
            rat = "DU MUSST DEIN SPIEL AKTUALISIEREN."
        f.zeichnen(ziel, "GASTGEBER UND GAST BRAUCHEN GENAU DIESELBE VERSION.",
                   mitte, r.y + 86, K.C_CREAM, 1, ausrichtung="mitte")
        f.zeichnen(ziel, rat, mitte, r.y + 100, K.C_AMBER, 1,
                   ausrichtung="mitte")
        f.zeichnen(ziel, "DIE NEUESTE VERSION LIEGT IM ZWEIG MULTIPLAYER-TEST.",
                   mitte, r.y + 114, K.C_MUTED, 1, ausrichtung="mitte")
        f.zeichnen(ziel, "[ESC] ZURÜCK", mitte, r.bottom - 16, K.C_MUTED_DK, 1,
                   ausrichtung="mitte")

    def _gegnerlast_zaehlen(self) -> None:
        """Wie viele Gegner gerade an welchem Spieler haengen.

        Einmal je Schritt gezaehlt statt von jedem Gegner einzeln - sonst
        rechnet jeder Gegner dieselbe Summe nochmal aus.
        """
        self.gegnerlast = {}
        for w in self.welt.wesen:
            if isinstance(w, KampfGegner) and w.lebt and w._ziel is not None:
                nr = w._ziel.nummer
                self.gegnerlast[nr] = self.gegnerlast.get(nr, 0) + 1

    # ---- Wellen -------------------------------------------------------
    def _wellen(self, dt: float) -> None:
        if not self.mit_gegnern:
            return
        self.gegner_offen = [g for g in self.gegner_offen if g.lebt]
        if self.boss is not None and not self.boss.lebt:
            self.boss = None
        # Erst nachschieben, was von der Welle noch aussteht.
        if self.welle_rest:
            self._nachschub(dt)
            return
        if self.gegner_offen:
            return
        self.pause_rest -= dt
        if self.pause_rest > 0:
            self._wellen_hinweis()
            return
        self._welle_starten()

    def _wellen_hinweis(self) -> None:
        """Wie lange es bis zur naechsten Welle dauert (Gastgeber und Gast)."""
        if self.welle > 0:
            self.hinweis = "NÄCHSTE WELLE IN %d" % max(1, int(self.pause_rest) + 1)

    def _welle_starten(self) -> None:
        w = K.WELLEN_MP
        stufe = self.stufe
        self.welle += 1
        self.pause_rest = stufe["pause"]
        # Nach jeder Welle steht wieder jeder auf. Das ist der Ausgleich
        # dafuer, dass eine Runde sonst mit dem ersten Fehler kippt.
        for k in self.kaempfer.values():
            if k.am_boden:
                k.aufhelfen()
        lebende = max(1, sum(1 for k in self.kaempfer.values() if k.lebt))
        anzahl = int(w["grund"] * stufe["anzahl"]
                     * (1.0 + w["je_welle"] * (self.welle - 1))
                     * (1.0 + w["je_spieler"] * (lebende - 1)))
        anzahl = max(1, min(w["hoechstens"], anzahl))

        # Ohne Bosse bleibt die Welle eine gewoehnliche, in voller Staerke.
        # Sie faellt nicht aus: wer Bosse abschaltet, will weiterspielen,
        # nicht eine Pause geschenkt bekommen.
        self.boss_welle = (self.bosse_an and self.welle >= w["boss_ab"]
                           and self.welle % w["boss_alle"] == 0)
        if self.boss_welle:
            # In einer Bosswelle kommt weniger Fussvolk. Der Boss ist die
            # Aufgabe; ein volles Rudel daneben macht ihn nicht schwerer,
            # sondern nur unuebersichtlich.
            anzahl = max(1, int(anzahl * w["boss_begleitung"]))
            self._boss_setzen(lebende)

        # Der Bauplan der Welle, einmal gezogen und dann abgearbeitet.
        # Vorher gezogen und nicht Stueck fuer Stueck, damit die Mischung
        # stimmt: wer je Gegner wuerfelt, bekommt bei sechs Gegnern mit
        # etwas Pech sechsmal dasselbe.
        self.welle_rest = self._welle_bauen(anzahl)
        self.schub_rest = 0.0
        self._nachschub(0.0)

    def _welle_bauen(self, anzahl: int) -> list[str]:
        """Woraus die Welle besteht - als Liste von Gegnerarten.

        Gezogen wird nach Gewichten aus `K.MISCHUNG`, die sich mit der
        Wellennummer verschieben. Der Laeufer hat ein fallendes Gewicht:
        er verschwindet nicht, aber er macht Platz. Ohne die Untergrenze
        `mindestens` waere er ab Welle 15 ganz weg, und dann besteht eine
        Welle nur noch aus Sonderfaellen - was ermuedet, weil nichts mehr
        gewoehnlich ist.
        """
        offen = []
        # Auf ALBTRAUM kommen neue Arten frueher, nie aber vor Welle 1.
        frueher = self.stufe.get("frueher", 0)
        for e in K.MISCHUNG:
            ab = max(1, e["ab"] - frueher)
            if self.welle < ab:
                continue
            g = e["gewicht"] + e.get("steigt", 0.0) * (self.welle - ab)
            g = max(e.get("mindestens", 0.0), g)
            if g > 0:
                offen.append((e["art"], g))
        if not offen:
            offen = [("laeufer", 1.0)]
        summe = sum(g for _a, g in offen)
        raus = []
        for _ in range(anzahl):
            wurf = self.rnd.uniform(0.0, summe)
            for art, g in offen:
                wurf -= g
                if wurf <= 0:
                    raus.append(art)
                    break
            else:
                raus.append(offen[0][0])
        return raus

    def _boss_setzen(self, lebende: int) -> None:
        """Den Boss dieser Welle aufstellen.

        Sein Leben waechst mit der Zahl der Spieler und mit der Zahl der
        Bosse, die schon lagen. Beides ist noetig: zu viert faellt ein
        fester Boss in Sekunden, und der dritte Koloss darf nicht
        derselbe sein wie der erste.
        """
        w = K.WELLEN_MP
        nummer = self.welle // w["boss_alle"]          # 1, 2, 3, ...
        art = K.BOSS_FOLGE[(nummer - 1) % len(K.BOSS_FOLGE)]
        leben = (K.BOSSE[art]["leben"] * self.stufe["boss"]
                 * (1.0 + w["boss_leben_je_spieler"] * (lebende - 1))
                 * (1.0 + w["boss_leben_je_runde"] * (nummer - 1)))
        ebene, pos = self._spawnstelle(boss=True)
        g = KampfGegner(pos, art, ebene, self, leben=leben)
        self.gegner_offen.append(g)
        self.welt.dazu(g)
        self.boss = g
        self.ansagen(K.BOSSE[art]["name"])
        self.welt.klang("boss_ansage", 1.0)

    def _nachschub(self, dt: float) -> None:
        """Den naechsten Schub losschicken, wenn Platz und Zeit da sind.

        Zwei Bremsen: `gleichzeitig` haelt die Zahl der Gegner auf der
        Karte im Rahmen (sonst faellt die Bildrate, und eine Welle, die
        ruckelt, ist keine Herausforderung, sondern ein Aergernis), und
        `schub_pause` gibt dem Rudel Zeit anzukommen, bevor das naechste
        losgeht. Kleine Wellen kommen weiter auf einmal - bei sechs
        Gegnern ist ein Nachschub nur eine Verzoegerung.
        """
        if not self.welle_rest:
            return
        w = K.WELLEN_MP
        self.schub_rest = max(0.0, self.schub_rest - dt)
        lebende = sum(1 for g in self.gegner_offen if g.lebt)
        auf_einmal = len(self.welle_rest) + lebende < w["schub_ab"]
        if not auf_einmal:
            if self.schub_rest > 0.0 or lebende >= w["gleichzeitig"]:
                return
        wie_viele = len(self.welle_rest) if auf_einmal else min(
            w["schub"], len(self.welle_rest), w["gleichzeitig"] - lebende)
        for _ in range(max(0, wie_viele)):
            art = self.welle_rest.pop()
            ebene, pos = self._spawnstelle()
            g = KampfGegner(pos, art, ebene, self)
            self.gegner_offen.append(g)
            self.welt.dazu(g)
        self.schub_rest = w["schub_pause"]

    # ---- Wo Gegner auftauchen -------------------------------------------
    def _spawnstelle(self, boss: bool = False, bei=None):
        """Eine Stelle im Band um die Spieler. Gibt (Ebene, Punkt).

        Vier Regeln, in dieser Reihenfolge:

        1. **Bei jemandem.** Gewuerfelt wird um einen lebenden Spieler
           herum, nicht ueber der Karte. Auf STAUBTAL war der Unterschied
           gemessen 1477 gegen jetzt rund 400 Pixel - also zwanzig
           Sekunden Fussmarsch gegen fuenf.
        2. **Nicht zu nah und nicht zu weit.** Zwischen `nah` und `weit`.
           Naeher waere ein Gegner, der aus dem Nichts im Ruecken steht;
           weiter waere wieder Fussmarsch.
        3. **Moeglichst ausser Sicht.** Es soll niemand vor den Augen
           entstehen. Geht das nicht - auf offenem Sand geht es oft
           nicht -, dann eben im Blickfeld; das ist besser als gar kein
           Gegner oder einer am anderen Ende der Karte.
        4. **Auf der Ebene des Spielers**, fast immer. Auf STAUBTAL sind
           die oberen Ebenen Plateaus, auf die nur Rampen fuehren - wer
           dort oben entsteht, waehrend unten gekaempft wird, kommt nie
           an. Frueher landeten dort vier von sechs.

        Findet sich gar nichts, bleibt es beim alten Verfahren. Lieber
        ein Gegner an einer maessigen Stelle als keiner.
        """
        s = K.SPAWN
        anker = [k for k in self.kaempfer.values() if k.lebt]
        if not anker:
            ebene = self.rnd.randrange(len(self.welt.ebenen))
            return ebene, freier_punkt(self.welt, ebene, self.rnd)
        # `bei`: um einen bestimmten Spieler, etwa den, dem ein umgesetzter
        # Gegner nachlief - sonst landete er beim anderen Ende der Karte und
        # jagte ploetzlich jemand anderen.
        wer = bei if (bei is not None and bei in anker) else self.rnd.choice(anker)
        weit = s["weit_boss"] if boss else s["weit"]

        # Kartenmarken zuerst: wer eine Karte baut, soll sagen duerfen,
        # wo die Dinger herkommen. Sie gelten aber nur, wenn sie auch in
        # der Naehe liegen - sonst waere es wieder ein Fussmarsch.
        marke = self._spawnmarke(wer, weit * s["marke_band"], anker)
        if marke is not None and self.rnd.random() < s["marke_anteil"]:
            return marke

        ebene = wer.ebene
        if self.rnd.random() > s["eigene_ebene"] and len(self.welt.ebenen) > 1:
            ebene = self.rnd.randrange(len(self.welt.ebenen))
        bester = None
        for versuch in range(s["versuche"]):
            winkel = self.rnd.uniform(0.0, 360.0)
            abstand = self.rnd.uniform(s["nah"], weit)
            p = wer.pos + pygame.Vector2(abstand, 0).rotate(winkel)
            e = self.welt.ebene(ebene)
            if not (8 < p.x < e.pixel_breite - 8 and 8 < p.y < e.pixel_hoehe - 8):
                continue
            # Mit Loechern als Wand: `frei()` allein haelt ein Loch fuer
            # freien Platz. Auf STAUBTAL ist die obere Ebene ausserhalb der
            # Plateaus nur Loch - und dort entstanden Gegner in der Luft,
            # die nicht fallen koennen und nie irgendwo ankamen.
            if not self.welt.frei(p, 14, ebene, True):
                continue
            # Der Abstand gilt gegen **jeden** Spieler, nicht nur gegen
            # den gewuerfelten. Stand hier einmal nur `wer`, und prompt
            # entstand auf der kleinen Testkarte ein Gegner 137 Pixel
            # neben dem zweiten Mann - die Spieler stehen dort naeher
            # beieinander als das Band breit ist.
            if self._zu_nah(p, ebene, anker):
                continue
            if bester is None:
                bester = p
            # Ausser Sicht ist besser, aber nur so lange gesucht, wie es
            # sich lohnt - danach zaehlt die erste brauchbare Stelle.
            if versuch < s["verdeckt_versuche"]:
                if ebene == wer.ebene and self.welt.sicht_frei(p, wer.pos, ebene):
                    continue
            return ebene, p
        if bester is not None:
            return ebene, bester
        # Nichts gefunden: dann wenigstens irgendwo mit Abstand. Die
        # kleine Testkarte ist klein genug, dass das vorkommt.
        for _ in range(20):
            p = freier_punkt(self.welt, ebene, self.rnd)
            if not self._zu_nah(p, ebene, anker):
                return ebene, p
        return ebene, freier_punkt(self.welt, ebene, self.rnd)

    def _zu_nah(self, punkt, ebene: int, anker) -> bool:
        """Steht diese Stelle jemandem im Gesicht? Auf seiner Ebene."""
        nah = K.SPAWN["nah"]
        return any(k.ebene == ebene and punkt.distance_to(k.pos) < nah
                   for k in anker)

    def _spawnmarke(self, wer, hoechstens: float, anker):
        """Eine Spawnmarke aus der Karte, die nah genug liegt.

        Die Marken stehen als Buchstaben in der Kartendatei, genau wie
        die Kreise - wer eine Karte baut, setzt ein Z hin und ist fertig.
        """
        if not self._spawnmarken:
            return None
        # Dieselbe Untergrenze wie beim Ring. Stand hier einmal die
        # Haelfte davon, und prompt entstand auf der Testkarte ein
        # Gegner 105 Pixel neben einem Spieler - eine Marke darf naeher
        # liegen als der Ring wuerfelt, aber nicht im Gesicht.
        nah = K.SPAWN["nah"]
        passend = [(e, p) for (e, p) in self._spawnmarken
                   if e == wer.ebene
                   and nah < p.distance_to(wer.pos) <= hoechstens
                   and not self._zu_nah(p, e, anker)]
        if not passend:
            return None
        ebene, punkt = self.rnd.choice(passend)
        # Etwas streuen, damit nicht alle auf demselben Pixel stehen.
        for _ in range(8):
            p = punkt + pygame.Vector2(self.rnd.uniform(-34, 34),
                                       self.rnd.uniform(-34, 34))
            if self._zu_nah(p, ebene, anker):
                continue          # die Streuung darf die Grenze nicht reissen
            if self.welt.frei(p, 14, ebene, True):
                return ebene, p
        return ebene, punkt

    def _spawnmarken_lesen(self) -> list:
        """Alle Spawnmarken der Karte: [(Ebene, Punkt), ...]."""
        raus = []
        for buchstabe in str(K.SPAWN["marken"]):
            for i, e in enumerate(self.welt.ebenen):
                for punkt in e.marken.get(buchstabe, ()):
                    raus.append((i, pygame.Vector2(punkt)))
        return raus

    # ---- Der Kreis in der Mitte -----------------------------------------
    def in_der_zone(self, k) -> bool:
        """Steht dieser Kaempfer im Kreis? Nur auf der richtigen Ebene."""
        if not k.lebt or k.am_boden:
            return False
        # Die Ebene kommt aus der Karte und nicht mehr fest aus der
        # Tabelle: auf STAUBTAL liegt einer der Kreise auf einem Plateau.
        if k.ebene != self.zone_ebene:
            return False
        return k.pos.distance_to(self.zone_mitte) <= K.ZONE["radius"]

    def _kreise_lesen(self) -> list[tuple]:
        """Wo die Kreise dieser Karte liegen: [(Ebene, Punkt, Name), ...].

        Sie stehen als Marken **in der Kartendatei**, nicht in einer
        Tabelle daneben: wer eine Karte baut, setzt dort ein A, ein B und
        ein C hin und ist fertig. Der Kopf sagt nur, welche Buchstaben
        Kreise sind und wie sie heissen.

        Hat eine Karte keine Marken, bleibt es bei der Mitte - so wie
        bisher und wie bei der Testkarte.
        """
        namen = str(self.karte_kopf.get("kreise", "")).split()
        raus = []
        for buchstabe in namen:
            for i, e in enumerate(self.welt.ebenen):
                for punkt in e.marken.get(buchstabe, ()):
                    raus.append((i, pygame.Vector2(punkt), buchstabe))
        if raus:
            return raus
        e = self.welt.ebene(min(K.ZONE["ebene"], len(self.welt.ebenen) - 1))
        return [(e.index, pygame.Vector2(e.pixel_breite / 2,
                                         e.pixel_hoehe / 2), "")]

    def _kreis_setzen(self, nr: int) -> None:
        nr = nr % max(1, len(self.kreise))
        self.kreis_nr = nr
        ebene, punkt, name = self.kreise[nr]
        self.zone_ebene = ebene
        self.zone_mitte.update(punkt)
        self.zone_name = name

    def _kreis_wandern(self, dt: float) -> None:
        """Bei mehreren Kreisen wandert er weiter.

        Eine sehr grosse Karte mit drei Kreisen zugleich ist keine grosse
        Karte, sondern drei kleine: die Mannschaften teilen sich auf und
        treffen sich nie. Ein Kreis, der weiterzieht, haelt sie beisammen
        und macht die Groesse trotzdem nutzbar - man muss den Weg gehen.
        """
        if len(self.kreise) < 2:
            return
        self.kreis_rest -= dt
        if self.kreis_rest > 0:
            return
        self.kreis_rest = K.ZONE["wechsel"]
        self._kreis_setzen(self.kreis_nr + 1)
        self.ansagen("DER KREIS ZIEHT WEITER", 3.0)
        self.welt.klang("erfasst", 0.5)

    @property
    def zone_faktor(self) -> float:
        """Wie viel schneller oder langsamer der Kreis laedt als bis 0.26.

        Die Haltezeit ist die Zeit, die einer allein ohne Gegenwehr
        braucht. Bis 0.26 waren das bis / je_sekunde = gut 14 Sekunden.
        """
        z = K.ZONE
        return (z["bis"] / z["je_sekunde"]) / max(1.0, self.huegel_zeit)

    def _zone(self, dt: float) -> None:
        """Wer die Mehrheit im Kreis hat, laedt fuer sein Team.

        Bei Gleichstand passiert nichts - auch nicht, wenn beide viele
        Leute drin haben. Das macht den Kreis zum Ort, an dem man sich
        trifft, statt ihn abwechselnd leerzuraeumen: wer allein hineinlaeuft
        laedt schnell, wer auf Widerstand trifft muss ihn erst wegraeumen.
        """
        if not self.regeln["zone"]:
            return
        self._kreis_wandern(dt)
        z = K.ZONE
        drin = [0] * len(self.teampunkte)
        for k in self.kaempfer.values():
            if 0 <= k.team < len(drin) and self.in_der_zone(k):
                drin[k.team] += 1
                # Die Zeit im Kreis zaehlt fuer jeden, der drin steht -
                # auch dann, wenn seine Mannschaft gerade nichts laedt.
                # Dagestanden hat er trotzdem.
                k.zaehlen("zonenzeit", dt)

        # Der Verfall im selben Verhaeltnis wie das Laden (siehe
        # ZONE["haltezeit"]), und gar keiner, wenn der Gastgeber ihn
        # abgeschaltet hat: dann bleibt jeder Stand, bis er voll ist.
        verfall = (z["verfall"] * self.zone_faktor
                   if self.huegel_verfall else 0.0)
        hoechste = max(drin)
        if hoechste == 0 or drin.count(hoechste) > 1:
            # Niemand drin, oder Gleichstand: der Stand verfaellt langsam.
            self.zone_halter = -1
            for i in range(len(self.zone_stand)):
                self.zone_stand[i] = max(0.0, self.zone_stand[i]
                                         - verfall * dt)
            return

        halter = drin.index(hoechste)
        self.zone_halter = halter
        mehrheit = hoechste - max(
            [d for i, d in enumerate(drin) if i != halter] or [0])
        tempo = self.zone_faktor * min(
            z["hoechstens"], z["je_sekunde"] + z["je_kopf"] * (mehrheit - 1))
        self.zone_stand[halter] = min(z["bis"],
                                      self.zone_stand[halter] + tempo * dt)
        for i in range(len(self.zone_stand)):
            if i != halter:
                self.zone_stand[i] = max(0.0, self.zone_stand[i]
                                         - verfall * dt)
        if self.zone_stand[halter] >= z["bis"]:
            self.sieger_team = halter
            self._runde_beenden(gewonnen=True)

    # ---- Runden (versus) -------------------------------------------------
    def _runden(self, dt: float) -> None:
        """Ein Leben je Runde. Wer zuerst genug Runden hat, gewinnt.

        Eine Runde ist zu Ende, wenn eine Mannschaft niemanden mehr auf den
        Beinen hat. Am Boden zaehlt noch als lebendig - solange jemand
        aufhelfen kann, ist die Runde nicht entschieden.
        """
        if not self.regeln["runden"]:
            return
        if not self._beide_besetzt():
            # Solange eine Mannschaft leer ist, waere jede Runde in dem
            # Augenblick entschieden, in dem sie anfaengt. Also wartet sie.
            self.runden_pause = K.VERSUS["pause"]
            return
        if self.runden_pause > 0:
            self.runden_pause -= dt
            if self.runden_pause <= 0:
                self._runde_aufbauen()
            return
        if self.runde == 0:
            self._runde_aufbauen()
            return

        # Wer zaehlt als "steht noch"? Nur, wer auf den Beinen ist.
        #
        # Bis 0.26 zaehlte auch, wer am Boden lag - "solange jemand
        # aufhelfen kann, ist die Runde nicht entschieden". Nur konnte, wer
        # am Boden lag, selbst niemandem aufhelfen. Lagen alle einer
        # Mannschaft, war die Runde also laengst entschieden, aber sie
        # lief weiter, bis der Bodentimer jedes einzelnen abgelaufen war:
        # zwanzig Sekunden Warten auf einen Sieg, der schon feststand.
        # Gemeldet als "man gewinnt erst, wenn man die Timer abwartet".
        steht = [0] * len(self.teampunkte)
        for k in self.kaempfer.values():
            if (0 <= k.team < len(steht) and k.lebt and not k.raus
                    and not k.am_boden):
                steht[k.team] += 1
        leer = [i for i, n in enumerate(steht) if n == 0]
        if not leer:
            return
        self.runden_gespielt += 1
        self.runden_pause = K.VERSUS["pause"]
        if len(leer) < len(steht):
            sieger = [i for i in range(len(steht)) if i not in leer]
            if len(sieger) == 1:
                self.teampunkte[sieger[0]] += 1
                self.runde_sieger = sieger[0]
        else:
            # Alle gleichzeitig hin: niemand bekommt den Punkt, aber die
            # Runde ist gespielt.
            self.runde_sieger = -1
        entschieden = self._match_sieger()
        if entschieden >= 0:
            self.sieger_team = entschieden
            self._runde_beenden(gewonnen=True)

    def _match_sieger(self) -> int:
        """Wer das Match gewonnen hat, oder -1, wenn es weitergeht.

        Zwei Wege zum Sieg: nicht mehr einzuholen sein, oder nach allen
        Runden vorne liegen. Steht es danach gleich, geht es weiter - jede
        weitere Runde ist dann Matchpoint.
        """
        punkte = self.teampunkte
        if len(punkte) < 2:
            return -1
        rest = max(0, self.runden_anzahl - self.runden_gespielt)
        for i, p in enumerate(punkte):
            andere = max(q for j, q in enumerate(punkte) if j != i)
            if p > andere + rest:
                return i
        return -1

    @property
    def matchpoint(self) -> bool:
        """Alle Runden gespielt und Gleichstand: die naechste entscheidet."""
        return (self.regeln["runden"]
                and self.runden_gespielt >= self.runden_anzahl
                and len(set(self.teampunkte)) == 1)

    def runden_text(self) -> str:
        if self.matchpoint:
            return "MATCHPOINT  %s" % ":".join(str(p) for p in self.teampunkte)
        runde = min(self.runden_gespielt + 1, self.runden_anzahl)
        return "RUNDE %d VON %d" % (runde, self.runden_anzahl)

    def _beide_besetzt(self) -> bool:
        """Hat jede Mannschaft mindestens einen Mitspieler?"""
        besetzt = [0] * len(self.teampunkte)
        for k in self.kaempfer.values():
            if 0 <= k.team < len(besetzt):
                besetzt[k.team] += 1
        return all(besetzt)

    def _runde_aufbauen(self) -> None:
        """Alle wieder auf die Beine, neue Plaetze, volle Magazine."""
        self.runde += 1
        self.runden_pause = 0.0
        self.welt.klang("rundenstart", 0.7)
        # Neue Runde, neue Seiten - aber innerhalb der Runde bleiben sie.
        self._einstiegszonen_waehlen()
        if self.schlachtplan is not None:
            self.front_anlegen()
        # EVAKUIERUNG (seit 0.34.174): neue Relais beim ersten Schritt der Runde.
        for name in ("ev_phase", "ev_relais", "ev_zone", "mk_rest", "mk_mech", "mk_zone"):
            self.__dict__.pop(name, None)
        alt = self.__dict__.pop("kv_wagen", None)
        if alt is not None:
            # KONVOI: der Wagen der letzten Runde geht, ein neuer kommt an den Start.
            alt.lebt = False
            if alt in self.fahrzeuge:
                self.fahrzeuge.remove(alt)
        for name in ("kv_route", "kv_rest", "kv_anteil_gast"):
            self.__dict__.pop(name, None)
        for m in self.__dict__.pop("sl_masten", ()):
            m.lebt = False                    # STURMLANDUNG: neue Masten in der neuen Runde
        if self.sturmlandung and self.ist_gastgeber:
            self.sl_anlegen()
        # Die Buggys zurueck an ihre Plaetze, leer und heil. Sonst stuende
        # nach ein paar Runden jeder irgendwo, und wer weiss, wo sie
        # stehen, waere im Vorteil.
        self._fahrzeuge_neu_aufstellen()
        for k in list(self.kaempfer.values()):
            k.raus = False
            self._wieder_einsteigen(k)

    # ---- Beute ---------------------------------------------------------
    def _beute_nachlegen(self, dt: float) -> None:
        # Medkits auf der Karte sind abschaltbar - dieselbe Idee wie bei
        # den Munitionskisten: ohne sie zaehlt, was man beim Einstieg
        # dabei hat, und ein Treffer wiegt schwerer.
        if self.medkits_spawnen:
            self._seit_medkit += dt
            if self._seit_medkit >= K.GEFECHT["medkit_takt"]:
                self._seit_medkit = 0.0
                self._beute_legen("medkit", K.GEFECHT["medkit_hoechstens"])
        if self.mit_rpg:
            # Vor der Munition und nicht danach: der Zweig darunter steigt
            # bei nicht-knapper Munition sofort aus, und dann laege nie
            # ein Werfer auf der Karte.
            self._rpg_takt -= dt
            if self._rpg_takt <= 0.0:
                self._rpg_takt = K.GEFECHT["rpg_takt"]
                # **Einer**. Weder liegen zwei herum, noch bekommt einer
                # den zweiten, waehrend er den ersten noch traegt.
                traegt = any(getattr(k, "rpg", False)
                             for k in self.kaempfer.values())
                if not traegt:
                    self._beute_legen("rakete", 1)
        if not self.knapp:
            return
        self._seit_muni += dt
        if self._seit_muni >= K.MUNITION["kiste_takt"]:
            self._seit_muni = 0.0
            self._beute_legen("munition", K.MUNITION["kiste_hoechstens"])

    # Regel MAGAZINE (seit 0.34.157); _regeln_setzen liest sie.
    magazine = K.MUNITION["magazine"]

    def _munitions_regeln(self) -> None:
        """Munitionskisten nur mit knapper Munition (seit 0.34.157, gemeldet:
        "Ammo crates sind, wenn unendlich Ammo aktiviert ist, sehr komisch
        vom Verhalten her, entfern sie, das Feld soll als nicht verfuegbar
        markiert sein"). Die Faehigkeit fragt klassen.verfuegbar; wird die
        Munition unendlich, verschwinden auch die Kisten, die schon stehen
        oder liegen."""
        aus = not self.knapp
        for k in self.kaempfer.values():
            k.munikiste_aus = aus
            k.magazine = self.magazine
        if aus and self.ist_gastgeber and self.__dict__.get("_munikiste_war") is not True:
            for w in self.welt.wesen:
                if ((getattr(w, "ist_ausruestung", False) and getattr(w, "art", "") == "munitionskiste")
                        or (isinstance(w, KampfBeute) and w.art == "munition")):
                    w.lebt = False
        self._munikiste_war = aus

    def _beute_legen(self, art: str, hoechstens: int) -> None:
        liegen = sum(1 for w in self.welt.wesen
                     if isinstance(w, KampfBeute) and w.lebt and w.art == art)
        if liegen >= hoechstens:
            return
        ebene = self.rnd.randrange(len(self.welt.ebenen))
        self.welt.dazu(KampfBeute(freier_punkt(self.welt, ebene, self.rnd),
                                  art, ebene, self.kaempfer))

    # ---- Am Boden und wieder auf ---------------------------------------
    def _revive(self, dt: float) -> None:
        # bergen_an statt der Regel (seit 0.34.40): im Testmodus liegen Bots
        # auch ohne AUFHELFEN - und muessen dann auch aufstehen oder
        # verbluten koennen.
        if not self.bergen_an():
            return
        self._niemand_hilft()
        # Wer hilft wem? Erst sammeln, dann anwenden - sonst haengt das
        # Ergebnis an der Reihenfolge im Woerterbuch.
        hilfe: dict[int, int] = {}
        for k in self.kaempfer.values():
            if k.lebt and not k.am_boden and k.hilft is not None:
                hilfe[k.hilft] = hilfe.get(k.hilft, 0) + 1
        for k in list(self.kaempfer.values()):
            if not (k.lebt and k.am_boden):
                continue
            if getattr(k, "aufgeben_halten", False):
                # R gehalten (seit 0.34.129): nach K.REVIVE["aufgeben"] gibt er auf.
                k.aufgeben_stand = getattr(k, "aufgeben_stand", 0.0) + dt
                if k.aufgeben_stand >= K.REVIVE["aufgeben"]:
                    self.aufgeben(k)
                    continue
            else:
                k.aufgeben_stand = 0.0
            helfer = hilfe.get(k.nummer, 0)
            if helfer:
                for helfer_k in self.kaempfer.values():
                    if helfer_k.hilft == k.nummer and helfer_k.lebt:
                        # Er schaut zu dem, dem er aufhilft (seit 0.34.48).
                        hin = k.pos - helfer_k.pos
                        if hin.length_squared() > 1.0:
                            helfer_k.winkel = math.degrees(math.atan2(hin.y, hin.x))
                # Zwei Helfer sind doppelt so schnell. Das belohnt, wenn
                # sich die Mannschaft sammelt.
                # Der Sanitaeter hilft schneller auf (seit 0.34.73).
                schnell = max((1.0 / getattr(h, "aufhelf_faktor", 1.0)
                               for h in self.kaempfer.values()
                               if h.hilft == k.nummer and h.lebt), default=1.0)
                k.revive_stand += dt * helfer * schnell / k.revive_dauer
                if k.revive_stand >= 1.0:
                    k.aufhelfen()
                    wolke(self.welt, k.pos, 10, 70, 0.5, K.C_TEAL, k.ebene, 1)
                    self.welt.klang("medkit", 0.7, k.pos, k.ebene)
                    # Aufhelfen zaehlt bei denen, die geholfen haben, nicht
                    # bei dem, dem geholfen wurde.
                    for helfer_k in self.kaempfer.values():
                        if helfer_k.hilft == k.nummer:
                            helfer_k.zaehlen("hilfen")
                            self.schlacht_punkte(helfer_k, K.SCHLACHT["punkte"]["aufhelfen"], "AUFGEHOLFEN")
            else:
                k.revive_stand = max(0.0, k.revive_stand - dt / k.revive_dauer)
                k.boden_rest -= dt
                if k.boden_rest <= 0:
                    k.am_boden = False
                    Spieler.sterben(k, k.toeter)

    def _niemand_hilft(self) -> None:
        """Liegt von einer Seite jeder, der noch lebt, am Boden, kann ihnen
        keiner mehr aufhelfen: liegende Bots sterben dann sofort (seit 0.34.207,
        gemeldet: "Wenn kein Bot mehr am Leben und am Stehen ist ... sollen sie
        alle sofort sterben" - in STELLUNG wartete man nach jeder Welle, bis der
        letzte verblutet war). Wie beim Verbluten zaehlt der Abschuss fuer den,
        der ihn umgeworfen hat. Ein Mensch behaelt seinen Countdown (er kann
        aufgeben); er zaehlt aber als Helfer fuer die Bots seiner Seite. Ohne
        Teams (jeder gegen jeden) bleibt alles wie bisher."""
        if not self.mit_teams:
            return
        stehen = {k.team for k in self.kaempfer.values() if k.lebt and not k.am_boden}
        for k in list(self.kaempfer.values()):
            if k.lebt and k.am_boden and getattr(k, "ist_bot", False) and k.team not in stehen:
                k.am_boden = False
                Spieler.sterben(k, k.toeter)

    def aufgeben(self, k) -> None:
        """Aufgeben bzw. RESPAWN (seit 0.34.129, gewuenscht): tot, und dann
        wie nach jedem Tod - neu eingesetzt, wo die Spielart das tut. Am
        Boden zaehlt es wie Verbluten (fuer den, der ihn umgeworfen hat).
        Im Stehen fuer den Gegner, der ihn zuletzt getroffen hat, wenn das
        keine `K.REVIVE["wertung"]` Sekunden her ist - sonst fuer niemanden."""
        if not k.lebt or getattr(k, "ist_bot", False):
            return
        k.aufgeben_halten = False
        k.aufgeben_stand = 0.0
        if k.am_boden:
            k.am_boden = False
            Spieler.sterben(k, k.toeter)
            return
        von = getattr(k, "zuletzt_von", None)
        frisch = (self.welt.zeit - getattr(k, "zuletzt_zeit", -1e9)) <= K.REVIVE["wertung"]
        if not (von is not None and frisch and getattr(von, "fraktion", None) != k.fraktion):
            von = None
        if von is not k.toeter:
            k.toeter_waffe = ""
        Spieler.sterben(k, von)
        k.toeter = von

    def _schwer_fallen_lassen(self, k: Kaempfer) -> None:
        """Die gerufene Waffe eines Toten bleibt liegen (seit 0.34.154) - mit
        dem, was noch drin ist. Leer geschossen liegt nichts da."""
        rest = k.schwer_ablegen()
        if rest is None:
            return
        name, mag, vorrat = rest
        if mag + vorrat <= 0:
            return
        ebene = k.ebene
        pos = pygame.Vector2(k.pos)
        if not self.welt.frei(pos, 6.0, ebene):
            pos = pygame.Vector2(getattr(k, "vorher", pos))
        self.welt.dazu(KampfBeute(pos, "waffe_" + name, ebene, self.kaempfer,
                                  inhalt=(mag, vorrat)))

    def _tote_abrechnen(self, dt: float) -> None:
        if self.schlacht:
            self._umgeworfen_buchen()
        for k in list(self.kaempfer.values()):
            if k.lebt:
                continue
            if not k.abgerechnet:
                # Jeder Tod wird genau einmal abgerechnet, auch der ohne
                # Toeter. Frueher hing das alles an "wenn es einen Toeter
                # gibt" - und ein Sturz toetet ohne Toeter. Die Folge war
                # ein wieder_in, das nie gesetzt wurde, also schon im
                # naechsten Bild abgelaufen war: wer sich zu Tode fiel,
                # stand ohne Todesbild sofort irgendwo anders auf der
                # Karte. Genau das sah aus wie ein Teleport beim
                # Hinunterspringen.
                k.abgerechnet = True
                self._schwer_fallen_lassen(k)
                toeter = getattr(k.toeter, "von", k.toeter)
                self.tod_merken(k, toeter)
                if isinstance(toeter, Kaempfer) and toeter is not k:
                    toeter.abschuesse += K.GEFECHT["punkt_abschuss"]
                    if not k.__dict__.pop("_down_gebucht", False):
                        # Nicht schon beim Umwerfen gebucht (seit 0.34.134).
                        self.schlacht_punkte(toeter, *self.abschuss_punkte(k))
                        self.serie_punkte(toeter, "abschuss")
                    toeter.opfer[k.nummer] = toeter.opfer.get(k.nummer, 0) + 1
                    if k.toeter_waffe:
                        # Je Waffe. Die Summe "abschuesse" kommt weiter aus
                        # toeter.abschuesse (werte_runde) - dieses zaehlen
                        # aendert sie nicht, es fuellt nur die Waffenzeile.
                        toeter.zaehlen("abschuesse", 1.0, k.toeter_waffe)
                    toeter.serie += 1
                    toeter.zaehler["serie"] = max(
                        toeter.zaehler.get("serie", 0), toeter.serie)
                    if (self.mit_teams and not self.mit_ball
                            and 0 <= toeter.team < len(self.teampunkte)):
                        # In "team" zaehlt der Abschuss fuer die Mannschaft.
                        # In "versus" nicht: dort zaehlen nur Rundensiege.
                        # In MECHKOENIG (seit 0.34.175) auch nicht: dort zaehlt die Zeit im Mech.
                        if not self.regeln["runden"] and not self.mechkoenig:
                            self.teampunkte[toeter.team] += 1
                elif toeter is k or toeter is None:
                    # Selbst erledigt oder gestuerzt: beides kostet Punkte.
                    k.abschuesse += K.GEFECHT["punkt_selbst"]
                k.toeter = None
                k.toeter_waffe = ""
                k.tode += 1
                k.serie = 0          # der eigene Tod beendet die Folge
                k.wieder_in = (K.LOBBY["wieder_nach"] if self.in_lobby
                               else K.FRONT["wieder_nach"] if self.front_an
                               else K.GEFECHT["wieder_nach"])
            if self.regeln["runden"]:
                k.raus = True     # in versus bleibt man bis zur naechsten Runde
                continue
            if self.regeln["revive"]:
                continue          # in pve steigt niemand von selbst wieder ein
            if self.ueberfall and self.uf_tot(k, dt):
                continue          # UEBERFALL: keine Leben mehr, oder alle Stationen gesperrt
            k.wieder_in -= dt
            if k.wieder_in <= 0 and not self.vorbei:
                if getattr(k, "verstaerkung", False):
                    # Fallschirmjaeger (seit 0.34.100) kommen nicht wieder.
                    self._bot_weg(k)
                else:
                    self._wieder_einsteigen(k)

    def _umgeworfen_buchen(self) -> None:
        """SCHLACHT (seit 0.34.134, gewuenscht): der Abschuss bringt seine
        Punkte sofort beim Umwerfen - egal, ob er danach aufgeholfen wird.
        Beim Tod wird dann nicht noch einmal gebucht."""
        for k in self.kaempfer.values():
            if not k.am_boden:
                if k.lebt and "_down_gebucht" in k.__dict__:
                    del k.__dict__["_down_gebucht"]      # aufgeholfen: das naechste Umwerfen zaehlt neu
                continue
            if k.__dict__.get("_down_gebucht"):
                continue
            k._down_gebucht = True
            toeter = getattr(k.toeter, "von", k.toeter)
            if isinstance(toeter, Kaempfer) and toeter is not k and toeter.team != k.team:
                self.schlacht_punkte(toeter, *self.abschuss_punkte(k))
                self.serie_punkte(toeter, "abschuss")
            else:
                k._down_gebucht = False                  # ohne Gegner: beim Tod wie bisher

    def _magazine_fuellen(self, k: Kaempfer) -> None:
        """Magazine beim Einstieg auffuellen.

        Ohne knappe Munition wie immer: alles randvoll, umsonst.

        **Mit knapper Munition kostet es Vorrat**, genau wie ein
        Nachladen. Genau hier lief die Begrenzung frueher ins Leere: jeder
        Wiedereinstieg schenkte alle Magazine neu - in einem Deathmatch
        also alle paar Sekunden sechzig Schuss, am Vorrat vorbei. Man kam
        nie in die Lage, aus dem Vorrat nachladen zu muessen; der blieb
        voll, und weil er voll blieb, liess sich auch keine
        Munitionskiste aufheben. Zwei gemeldete Fehler, eine Ursache.

        Bots haben ihre eigene Rechnung (`_bot_munition`).
        """
        if k.ist_bot:
            self._bot_munition(k)
            return
        if not self.knapp:
            k.magazin = {w: K.WAFFEN[w]["magazin"] for w in k.waffen}
            return
        for w in k.waffen:
            voll = K.WAFFEN[w]["magazin"]
            if not voll:
                continue
            fehlt = voll - k.magazin.get(w, 0)
            hat = k.vorrat.get(w, 0)
            gibt = max(0, min(fehlt, hat))
            k.magazin[w] = k.magazin.get(w, 0) + gibt
            k.vorrat[w] = hat - gibt

    def _wieder_einsteigen(self, k: Kaempfer) -> None:
        # Ein im Menue geaendertes Loadout gilt ab dem naechsten Leben.
        # Sofort waere ein kostenloser Waffenwechsel mitten im Gefecht -
        # man wuerde die Ausruestung nach dem Gegner aussuchen, den man
        # gerade vor sich hat, und die Entscheidung waere keine mehr.
        self._loadout_anlegen(k)
        self._fahrzeug_loesen(k)
        # Eine Kapsel aus dem alten Leben (oder der alten Runde) faellt nicht weiter.
        k.kapsel_rest = k.kapsel_steckt = 0.0
        from .absprung import huelle_weg
        huelle_weg(k)
        k.trefferbar = True
        k.schiebbar = True
        k.pos.update(self._einstiegsort(k.team, ausser=k))
        k.vorher.update(k.pos)
        k.tempo.update(0, 0)
        k.leben = k.max_leben
        k.ebene = 0
        k.flug = 0.0
        k.sturz_rest = 0.0
        k.brand_rest = 0.0          # wer brennend starb, kommt nicht brennend zurueck
        k.lebt = True
        k.abgerechnet = False
        k.toeter = None
        k.wieder_in = 0.0
        k.am_boden = False
        k.raus = False
        k.boden_rest = 0.0
        k.revive_stand = 0.0
        k.unverwundbar = self.schutz_zeit
        self.front_eingestiegen(k)
        # Genau die Medkits fuer den Anfang (seit 0.34.140, gemeldet: "Medkits
        # werden nach dem Tod nicht richtig zurueckgesetzt"): vorher blieben
        # die aufgesammelten aus dem alten Leben (max), bis zum Hoechstwert.
        k.medkits = 0 if k.ist_bot else self.start_medkits
        # Was beim Tod gerade lief, laeuft nicht weiter (seit 0.34.157,
        # gemeldet: "teils muss man, wenn man respawnt, noch immer Waffen
        # sofort nachladen"): wer beim Nachladen starb, lud nach dem
        # Wiedereinstieg bis zu zwei Sekunden weiter und konnte nicht schiessen.
        k.abbrechen()
        k.takt = 0.0
        # Auch nicht der Finger am Abzug (seit 0.34.235): wer als Gast feuernd
        # starb, gab nach dem Wiedereinstieg von selbst einen Schuss ab.
        k.feuert = k.zielt = False
        k.will = pygame.Vector2()
        if not k.ist_bot:
            # Was im alten Leben gerade lief, endet mit ihm: Dash, Hitze,
            # Zielerfassung. Nur fuer Menschen (gemeldet war es fuer sie).
            k.dash_ladungen, k.dash_laden, k.dash_rest, k.dash_sperre = K.DASH["ladungen"], 0.0, 0.0, 0.0
            k.anlauf = k.ladung = 0.0
            k.ueberhitzt, k._kuehl = {}, {}
            k.erfasst, k.erfassung, k.erfassung_rest = None, 0.0, 0.0
        if not k.ist_bot:
            # Jedes Leben mit vollem Vorrat und vollen Magazinen, Granaten
            # eingeschlossen (seit 0.34.96, gemeldet: "nicht immer
            # zuverlaessig aufgefuellt"). Bisher nur, wenn sich das Loadout
            # geaendert hatte - sonst ging das alte Leben mit leerem Vorrat
            # weiter. Knapp bleibt es innerhalb eines Lebens.
            k.magazine = self.magazine
            k.vorrat = {w: k.vorrat_voll(w) for w in k.waffen}
            k.magazin = {w: K.WAFFEN[w]["magazin"] for w in k.waffen}
        self._magazine_fuellen(k)
        if k not in self.welt.wesen and k not in self.welt.neue:
            self.welt.dazu(k)
        if k.hirn is not None:
            k.hirn.neues_leben()
        self.sl_landen(k)                     # STURMLANDUNG (seit 0.34.178): per Kapsel

    # ---- Ende ----------------------------------------------------------
    def _ende_pruefen(self, dt: float) -> None:
        if self.vorbei or not self.kaempfer or self.in_lobby:
            return
        self.runden_alter = getattr(self, "runden_alter", 0.0) + dt
        if self.mit_ball:
            return                # AUTOBALL: Uhr, Tore und Verlaengerung in _autoball
        if self.stellung or self.ueberfall:
            return                # STELLUNG / UEBERFALL enden selbst (stellung_schritt, ueberfall_schritt)
        if self.konvoi or self.sturmlandung:
            return                # KONVOI / STURMLANDUNG enden selbst (Ziel, Zeit, Masten)
        if self.mechkoenig and self.ende_art != "zeit":
            return                # MECHKOENIG endet selbst (mk_schritt), wenn ein Team das Ziel hat
        # Zone und Runden beenden sich selbst, sobald ein Team am Ziel ist.
        if self.regeln["zone"] or self.regeln["runden"]:
            if self.ende_art == "zeit" and self.ende_wert > 0:
                self.rest = max(0.0, self.rest - dt)
                if self.rest <= 0:
                    self.sieger_team = self._bestes_team()
                    self._runde_beenden(gewonnen=True)
            return
        if self.regeln["revive"]:
            # pve: vorbei, wenn niemand mehr steht
            steht_noch = any(k.lebt and not k.am_boden
                             for k in self.kaempfer.values())
            if not steht_noch:
                self._runde_beenden(gewonnen=False)
            return
        if self.ende_art == "zeit":
            self.rest = max(0.0, self.rest - dt)
            if self.rest <= 0:
                self.sieger_team = self._bestes_team()
                self._runde_beenden(gewonnen=True)
            return
        # Nach Abschuessen: mit Mannschaften zaehlt die Mannschaft
        if self.mit_teams:
            ziel = self.ende_wert or K.GEFECHT["team_abschuesse"]
            for i, punkte in enumerate(self.teampunkte):
                if punkte >= ziel:
                    self.sieger_team = i
                    self._runde_beenden(gewonnen=True)
                    return
            return
        if any(k.abschuesse >= self.ende_wert for k in self.kaempfer.values()):
            self._runde_beenden(gewonnen=True)

    def _uhr_laeuft(self) -> bool:
        """Ob die Rundenzeit zaehlt (seit 0.34.204): nicht in Spielarten, die
        selbst enden (KONVOI, STURMLANDUNG, STELLUNG, UEBERFALL, PVE ...) -
        dort stand sonst ein "NOCH 10:00", das nie weniger wurde."""
        return R.NACH_NAME["ende_wert"].gilt(getattr(self, "regelwerk", None) or {"modus": self.modus})

    def _bestes_team(self) -> int:
        """Wer vorne liegt, wenn die Zeit ablaeuft. -1 bei Gleichstand."""
        if not self.mit_teams:
            return -1
        stand = (self.zone_stand if self.regeln["zone"] else self.teampunkte)
        hoechster = max(stand)
        return stand.index(hoechster) if stand.count(hoechster) == 1 else -1

    def _runde_beenden(self, gewonnen: bool) -> None:
        self.vorbei = True
        self.gewonnen = gewonnen
        self._match_ende_ton()
        self.endwerte = self._mvp_werte()
        self.liste = self._endstand()
        # Bots kommen in keine Bestenliste (seit 0.34.18).
        bestenliste.eintragen([e for e in self.liste if not e.get("bot")])
        if self.ist_gastgeber:
            # Die Partiekennung vergibt **nur** der Gastgeber, und sie geht
            # an alle. Das ist der ganze Trick gegen auseinanderlaufende
            # Zahlen: jeder Rechner traegt dieselbe Runde unter derselben
            # Kennung ein, und die Tabelle laesst sie genau einmal zu. Ob
            # ein Gast die Meldung zweimal bekommt oder sein Abgleich
            # dreimal losgeht, ist damit gleichgueltig.
            self.partie = self.partie or ablage.kennung()
            self.gastgeber.an_alle({"t": "ende", "liste": self.liste,
                                    "gewonnen": gewonnen, "welle": self.welle,
                                    "sieger": self.sieger_team,
                                    "teampunkte": list(self.teampunkte),
                                    "partie": self.partie,
                                    "werte": self.endwerte})
        self._runde_buchen()
        self.schluss_beginnen()

    def _match_ende_ton(self) -> None:
        """Spielt die Sieges- oder Niederlagenmeldung fuer diesen Rechner."""
        if self._ende_ton_gespielt:
            return
        self._ende_ton_gespielt = True
        gewonnen = self._ich_gewonnen()
        konto = getattr(self.app, "konto", None)
        kosmetik = getattr(konto, "kosmetik", None)
        music = kosmetik.music_klang() if kosmetik is not None else None
        if music is not None:
            self.app.klaenge.ton_spielen(music, 0.7)
            return
        self.app.klaenge.spielen("won_match" if gewonnen else "lost_match",
                                 0.7)

    def _werte_aller(self) -> dict:
        """Die Zahlen jedes Spielers, nach Spielernummer.

        Gerechnet hat sie der Gastgeber - er ist der einzige, der die
        Welt simuliert und damit der einzige, der sie ueberhaupt kennen
        kann. Ein Gast bekommt seine eigenen zugeschickt und traegt nur
        die ein; so kann niemand seine eigene Statistik erfinden, und
        zwei Rechner koennen fuer dieselbe Runde keine zwei verschiedenen
        Zahlen ablegen.
        """
        return {str(k.nummer): self._werte_von(k) for k in self.kaempfer.values()}

    def _mvp_werte(self) -> dict:
        """Rundenergebnisse mit einer vergleichbaren MVP-Wertung versehen."""
        werte = self._werte_aller()
        sieger = self.sieger_team
        if not self.mit_teams and self.gewonnen and self.kaempfer:
            bester = max(k.abschuesse for k in self.kaempfer.values())
            fuehrende = [k for k in self.kaempfer.values()
                         if k.abschuesse == bester]
            sieger_nummer = (fuehrende[0].nummer if len(fuehrende) == 1
                             else -1)
        else:
            sieger_nummer = -1
        for nummer, eintrag in werte.items():
            bonus = (35.0 if sieger >= 0 and eintrag["team"] == sieger
                     else 35.0 if int(nummer) == sieger_nummer else 0.0)
            eintrag["werte"]["mvp_punkte"] = bestenliste.mvp_punkte(
                eintrag["werte"], bonus)
        punkte = [e["werte"]["mvp_punkte"] for e in werte.values()]
        hoechster = max(punkte) if punkte else 0.0
        mvp = next((n for n, e in werte.items()
                    if e["werte"]["mvp_punkte"] == hoechster), None)
        for nummer, eintrag in werte.items():
            eintrag["werte"]["mvp"] = int(nummer == mvp and hoechster > 0)
            eintrag["werte"]["mvp_auszeichnungen"] = int(
                nummer == mvp and hoechster > 0)
        return werte

    def _werte_von(self, k) -> dict:
        """Die Zahlen eines Kaempfers, so wie sie gebucht werden - und dazu
        (seit 0.34.154) `stat` fuer die Statistikseite der Siegtafel. Die geht
        nur an die Tafel, nicht ins Konto und nicht in die Bestenliste."""
        z = k.zaehler
        stat = {"schaden": int(z.get("schaden", 0)), "hilfen": int(z.get("hilfen", 0)),
                "fahrzeuge": int(z.get("fahrzeuge", 0)), "erobert": int(z.get("erobert", 0)),
                "punkte": int(z.get("punkte_verdient", 0)),
                "schuesse": int(z.get("schuesse", 0)), "treffer": int(z.get("treffer", 0)),
                "bot": int(bool(getattr(k, "ist_bot", False)))}
        return {"werte": k.werte_runde(), "waffen": k.waffen_runde(),
                "team": k.team, "name": k.name, "opfer": self._opfer_liste(k),
                "stat": stat}

    def _namen_merken(self, k) -> None:
        """Name und Konto je Nummer, auch fuer die, die schon gegangen sind:
        wer einen erledigt hat, der danach geht, soll ihn trotzdem in seiner
        Statistik behalten."""
        self._spielernamen[k.nummer] = (k.name, getattr(k, "konto", ""))

    def _opfer_liste(self, k) -> list:
        """Wen er wie oft erledigt hat - mit Namen und Konto statt Nummer.
        Die Nummer gilt nur in diesem Gefecht, der Name und das Konto
        auch danach."""
        raus = []
        for nummer, anzahl in sorted(k.opfer.items()):
            if anzahl <= 0:
                continue
            name, konto = self._spielernamen.get(nummer, ("", ""))
            if not name:
                name = getattr(self.kaempfer.get(nummer), "name", "") or "?"
            raus.append({"name": name, "konto": konto, "anzahl": int(anzahl)})
        return raus[:64]

    def _meine_kontokennung(self) -> str:
        konto = getattr(self.app, "konto", None)
        if konto is not None and konto.angemeldet:
            return str(konto.kennung or "")[:64]
        return ""

    def _runde_buchen(self, werte=None, abgebrochen: bool = False,
                      partie: str = "") -> None:
        """Die eigene Runde ins Journal des Kontos schreiben.

        Genau einmal je Runde, und nur die eigene Figur. `partie` kommt
        vom Gastgeber; ohne sie wird nicht gebucht, denn eine Runde ohne
        gemeinsame Kennung waere die eine, die doppelt zaehlen koennte.

        `abgebrochen`: die Runde endete nicht regulaer - Fenster zu,
        Verbindung weg, der Gastgeber hat abgebrochen (siehe
        _abbruch_buchen). Sie wird trotzdem hochgeladen, mit allem, was
        bis dahin gezaehlt war, aber als "abgebrochen" markiert: keine
        Runde, kein Sieg, sondern ein Abbruch. So bleibt "Abschuesse je
        Runde" richtig, und wer will, kann die Abbrueche trotzdem sehen.

        Jede Zeile traegt die Version, mit der gespielt wurde: wird spaeter
        etwas ausbalanciert, lassen sich die Zahlen davor und danach
        auseinanderhalten.
        """
        konto = getattr(self.app, "konto", None)
        partie = partie or self.partie
        if konto is None or self.ich is None or not partie:
            return
        if partie == self._gebucht or self._runde_gebucht:
            return
        self._gebucht = partie
        self._runde_gebucht = True
        if werte is None:
            if self.ist_gastgeber:
                werte = ((self.endwerte or {}).get(str(self.ich.nummer))
                         or self._werte_von(self.ich))
            else:
                werte = (self._zwischenstand or self._werte_von(self.ich))
        zahlen = dict(werte.get("werte") or {})
        art = K.MODUS_ART.get(self.modus, "")
        if art in ("pvp", "pve"):
            zahlen["schuesse_" + art] = zahlen.get("schuesse", 0)
            zahlen["treffer_" + art] = zahlen.get("treffer", 0)
        zahlen["spielzeit"] = round(self._rundenzeit, 1)
        if abgebrochen:
            gewonnen = False
            zahlen["runden"] = 0
            zahlen["siege"] = 0
            zahlen["abgebrochen"] = 1
        else:
            sieger = self.sieger_team
            gewonnen = (self.gewonnen if not self.mit_teams
                        else (sieger >= 0 and sieger == werte.get("team", -1)))
            zahlen["runden"] = 1
            zahlen["siege"] = 1 if gewonnen else 0
        opfer = werte.get("opfer")
        konto.runde_eintragen({
            "partie": partie, "modus": self.modus,
            "gastgeber": self.ist_gastgeber, "gewonnen": bool(gewonnen),
            "team": int(werte.get("team", -1)),
            "werte": zahlen, "waffen": dict(werte.get("waffen") or {}),
            "version": K.VERSION,
            "ende": "abgebrochen" if abgebrochen else "regulaer",
            "opfer": list(opfer)[:64] if isinstance(opfer, list) else [],
        })
        # Coins fuer den Shop (seit 0.34.236): nur fuer Runden, die wirklich zu
        # Ende gingen. Steht hinter der Sperre oben, also genau einmal je Runde.
        self.coins_runde = [] if abgebrochen else laden.verdienen(self.app, self._coins_posten(werte))

    def _coins_posten(self, werte: dict) -> list:
        """Was diese Runde auf diesem Rechner bringt. Beim Gast aus den Zahlen
        des Gastgebers, wie alles, was gebucht wird."""
        tore = self.tore_von.get(self.ich.nummer, 0) if self.mit_ball else 0
        return laden.verdienst(werte.get("werte") or {}, self._rundenzeit, self._ich_gewonnen(),
                               werte.get("stat"), self.welle - 1 if self.regeln["revive"] else 0, tore)

    @property
    def runde_laeuft(self) -> bool:
        """Laeuft eine Runde, die bei einem Abbruch gebucht werden muss?"""
        return (not self.in_lobby and not self.vorbei and not self._runde_gebucht
                and self._rundenzeit >= K.GEFECHT["abbruch_ab"])

    def _abbruch_buchen(self) -> None:
        """Die laufende Runde endet vor ihrer Zeit. Trotzdem buchen.

        Beim Gastgeber fuer alle: jeder Gast bekommt seine Zahlen und eine
        gemeinsame Kennung, wie beim regulaeren Ende. Beim Gast nur fuer
        sich, mit dem letzten Zwischenstand, den der Gastgeber geschickt
        hat - er selbst rechnet ja nichts.
        """
        if not self.runde_laeuft:
            return
        partie = "abbruch-" + ablage.kennung()
        if self.ist_gastgeber:
            try:
                self.gastgeber.an_alle({"t": "abbruch", "partie": partie,
                                        "werte": self._werte_aller()})
                self.gastgeber.spuelen()
            except OSError:
                pass
        self._runde_buchen(None, abgebrochen=True, partie=partie)

    def _zwischenstand_schicken(self, dt: float) -> None:
        """Jedem Gast alle paar Sekunden seine Zahlen.

        Damit er bei einem Abbruch, den der Gastgeber nicht mehr melden
        kann - Verbindung weg, eigenes Fenster zu -, trotzdem etwas zu
        buchen hat.
        """
        if self.in_lobby or self.vorbei:
            return
        self._seit_zwischenstand += dt
        if self._seit_zwischenstand < K.GEFECHT["zwischenstand_takt"]:
            return
        self._seit_zwischenstand = 0.0
        for k in self.kaempfer.values():
            if k is not self.ich and not k.ist_bot:
                self.gastgeber.an_einen(k.nummer, {"t": "stand",
                                                   "w": self._werte_von(k)})

    def _endstand(self) -> list[dict]:
        return bestenliste.sortiert(
            [{"name": k.name, "abschuesse": k.abschuesse, "tode": k.tode,
              "bot": k.ist_bot,
              "mvp_punkte": (self.endwerte or {}).get(str(k.nummer), {})
              .get("werte", {}).get("mvp_punkte", 0),
              "mvp": bool((self.endwerte or {}).get(str(k.nummer), {})
                          .get("werte", {}).get("mvp", 0))}
             for k in self.kaempfer.values()])

    # ---- Weltmeldung ----------------------------------------------------
    def _kacheln_delta(self) -> list:
        """[Runde, Zahl, neue Eintraege] - die Eintraege ohne den alten Wert."""
        log = self.welt.kachel_log
        ab = min(getattr(self, "_kacheln_gesendet", 0), len(log))
        self._kacheln_gesendet = len(log)
        return [int(getattr(self, "kachel_runde", 0)), len(log), [z[:4] for z in log[ab:]]]

    def _kacheln_lesen(self, kz) -> None:
        """Beim Gast: die gemeldeten Kacheln anwenden. Neue Runde: erst alles
        zurueck. Fehlt etwas (spaet gekommen), die ganze Liste erbitten."""
        if not isinstance(kz, (list, tuple)) or len(kz) != 3:
            return
        try:
            runde, zahl = int(kz[0]), int(kz[1])
        except (TypeError, ValueError):
            return
        if runde != getattr(self, "kachel_runde", 0):
            self.welt.kacheln_zuruecksetzen()
            self.kachel_runde = runde
        hat = len(self.welt.kachel_log)
        neu = kz[2] if isinstance(kz[2], list) else []
        if hat == zahl:
            return
        if hat + len(neu) == zahl:
            self.welt.kacheln_uebernehmen(neu)
            return
        if self.gast is not None and self.welt.zeit >= getattr(self, "_kacheln_gebeten", -9.0) + 1.0:
            self._kacheln_gebeten = self.welt.zeit
            self.gast.senden({"t": "kacheln_bitte"})

    def _weltmeldung(self) -> dict:
        spieler = []
        for k in self.kaempfer.values():
            spieler.append({
                "i": k.nummer, "n": k.name,
                "p": [round(k.pos.x, 1), round(k.pos.y, 1)],
                "w": round(k.winkel, 1), "e": k.ebene,
                "f": round(k.flug, 1),
                "l": round(max(0.0, k.leben), 1),
                # Wie viel er hoechstens hat - mit Klasse nicht mehr immer
                # SPIELER["leben"] (seit 0.34.73).
                "lm": round(k.max_leben, 1),
                "b": k.waffe_name, "a": k.abschuesse, "d": k.tode,
                "v": k.lebt,
                "m": k.magazin.get(k.waffe_name, 0),
                "vo": k.vorrat.get(k.waffe_name, 0),
                # Magazin und Vorrat **jeder** Waffe, nicht nur der
                # gehaltenen. Stand hier einmal nur die gehaltene, und der
                # Gast sah in der Hotbar fuer jede andere Waffe den Stand
                # vom Rundenbeginn - gemessen 30/90 fuers Sturmgewehr,
                # waehrend es in Wahrheit 1/60 hatte. Die Waffenliste geht
                # mit, damit beide Listen sicher zueinander gehoeren.
                # Dash: wie viele bereit, wie weit die naechste ist, und
                # ob gerade einer laeuft (fuer die Spur hinter der Figur).
                "dl": k.dash_ladungen, "dp": round(k.dash_laden, 2),
                "dr": round(k.dash_rest, 2),
                "df": round(k.dash_bild_rest, 3),
                # Wohin der Dash geht (seit 0.34.19). Fehlte bis dahin: beim
                # Gast zeigten die Windlinien darum immer nach rechts, egal
                # wohin jemand dashte (gemeldet).
                "dw": [round(k.dash_richtung.x, 2), round(k.dash_richtung.y, 2)],
                "wl": list(k.waffen),
                "ml": [k.magazin.get(n, 0) for n in k.waffen],
                "vl": [k.vorrat.get(n, 0) for n in k.waffen],
                # Seit 0.34.130: wie lange jede Waffe noch ueberhitzt ist (Chor).
                "ul": [round(k.ueberhitzt.get(n, 0.0), 1) for n in k.waffen] if k.ueberhitzt else 0,
                "nl": round(k.nachlade_rest, 2),
                "cr": round(k.c4_rest, 2),
                "fo": round(k.fokus, 2), "zi": k.zielt,
                "tr": k.tracer, "tw": k.tracer_weit,
                "mk": k.medkits, "hr": round(k.heilt_rest, 2),
                "sz": round(k.schlag_zeigen, 2),
                "wi": round(k.wieder_in, 1),
                "ab": k.am_boden, "br": round(k.boden_rest, 1),
                "rs": round(k.revive_stand, 2),
                "tm": k.team, "ra": k.raus,
                # Raketenwerfer und Zielerfassung. Der Gast zeichnet
                # daraus den Ring um sein Ziel und die Warnung, wenn er
                # selbst erfasst wird.
                "rp": k.rpg,
                "ef": -1 if k.erfasst is None else getattr(k.erfasst,
                                                           "nummer", -1),
                # Ein erfasstes Fahrzeug (seit 0.34.192, der Einwegwerfer):
                # seine Netzkennung, 0 fuer keines.
                "eb": (getattr(k.erfasst, "kennung", 0)
                       if getattr(k.erfasst, "ist_fahrzeug", False) else 0),
                "es": round(k.erfassung, 2),
                # Fliegt eine erfasste Rakete auf ihn oder seinen Wagen (seit
                # 0.34.192)? Fuer die scharfe Warnung beim Gast. Seit 0.34.193
                # der Abstand der naechsten plus 1 (0: keine) und wie viele
                # es sind - die Warnung richtet sich danach.
                "rw": self._raketen_meldung(k)[0],
                "rn": self._raketen_meldung(k)[1],
                # Wem gerade aufgeholfen wird: der Gast braucht es fuer
                # den blauen Schein am Rand, sonst weiss er nicht, warum
                # seine Figur festhaengt.
                "hf": -1 if k.hilft is None else k.hilft,
                # Ziehen und Rufen: wen er zieht, und wie lange sein Ruf
                # noch nachleuchtet.
                "zg": -1 if k.zieht is None else k.zieht,
                "sp": 1 if k.sprintet else 0,
                "rz": round(k.ruf_zeigen, 2),
                # Sitzt er im Buggy? Dann zeichnet der Gast ihn nicht.
                "fz": k.im_fahrzeug,
                # Zustaende (seit 0.34.66): betaeubt, gefroren, fest.
                "zs": [round(k.betaeubt_rest, 1), round(k.gefroren_rest, 1),
                       round(k.fest_rest, 1),
                       # Brennt er (seit 0.34.220, brennen.py)?
                       round(k.__dict__.get("brand_rest", 0.0), 1)],
                # Wie weit Spule oder Kettenblitz geladen sind (seit 0.34.68).
                "ld": round(k.ladung, 2),
                # Eigene Treffer und Erledigte, als Zaehler - daraus macht
                # der Gast sein Trefferzeichen (render.Trefferzeichen).
                "tz": k.treffer_marken, "tk": k.toedlich_marken,
                # Ein Bot (seit 0.34.18): fuer die Bestenliste des Gasts.
                "bo": k.ist_bot,
                # Sein Funkspruch (seit 0.34.27), nur solange er steht.
                "fk": k.funk if k.funk_rest > 0.0 else "",
                # Wer ihn gerade markiert hat (seit 0.34.95, Drohne und
                # Horchposten): die Fraktion, leer fuer niemand.
                "mf": (getattr(k, "markiert_fuer", "")
                       if getattr(k, "markiert_rest", 0.0) > 0.0 else ""),
                "fr": round(k.funk_rest, 1),
                # Funkt er gerade (seit 0.34.96), auch ohne Untertitel.
                "fu": round(k.funkt_rest, 1),
                # Was auf F liegt (seit 0.34.96).
                "nk": getattr(k, "nahkampf_waffe", K.NAHKAMPF["waffe"]),
                # Punkte fuer den Nachschub (seit 0.34.96, SCHLACHT).
                "pk": getattr(k, "schlacht_punkte", 0),
                # Noch am Fallschirm (seit 0.34.100): so hoch, 0 = am Boden.
                "sh": round(getattr(k, "schirm_hoehe", 0.0), 1),
                # In der Hoellenkapsel (seit 0.34.182): [Fall, Boden, Abwurf x, y].
                "kp": self.absprung_meldung(k),
                # Sein Aussehen (seit 0.34.60), leer fuer die alte Figur.
                "sk": k.skin,
                # Seine Klasse und wie lange jede Faehigkeit noch braucht
                # (seit 0.34.79): fuer das Schild im Bild und die Anzeige
                # [C] beim Gast.
                "kl": getattr(k, "klasse", ""),
                # Die Betriebsart der gehaltenen Waffe (seit 0.34.87) - bis
                # dahin zeigte der Gast immer die erste an (Revolver: GEZIELT).
                "mo": k.modus_von(k.waffe_name),
                # Werkzeuge fuer alle (seit 0.34.85): an? welches?
                "aw": 1 if getattr(k, "alle_werkzeuge", False) else 0,
                "wz": getattr(k, "werkzeug", 0),
                "fh": {a: round(r, 1) for a, r in
                       getattr(k, "faehigkeit_rest", {}).items() if r > 0.0},
            })
            uhren = [round(k.nahkampf_rest, 2), round(k.unverwundbar, 2), round(k.anlauf, 2),
                     round(k.ruf_sperre, 1)]
            if any(uhren):
                # Seit 0.34.235: Schwung und Balken der Nahkampfwaffe, Schutz nach
                # dem Einstieg, Anlauf des MGs, Sperre des Rufs - nur, was laeuft.
                spieler[-1]["ku"] = uhren
            if getattr(k, "faehigkeit_wahl", 0):
                spieler[-1]["fw"] = k.faehigkeit_wahl      # was X gewaehlt hat (seit 0.34.235)
            if k.blitz > 0:
                spieler[-1]["bl"] = 1                      # leuchtet nach einem Treffer auf (seit 0.34.235)
            if getattr(k, "schild", False):
                spieler[-1]["sc"] = 1                      # auch der Bot mit Schild (seit 0.34.235)
            hinweis = self._hinweis_eintrag(k)
            if hinweis is not None:
                spieler[-1]["hi"] = hinweis                # nur fuer ihn (seit 0.34.235)
            if any(k.zier):
                # Aus dem Demo-Shop (seit 0.34.224) - nur, wenn etwas angelegt ist.
                # Seit 0.34.227 ein eigener Schluessel: "zi" heisst schon
                # "zielt" - wer etwas trug, zielte beim Gast ununterbrochen.
                spieler[-1]["zr"] = list(k.zier)
            if k.tod_info is not None and not k.ist_bot:
                spieler[-1]["ti"] = list(k.tod_info)
            lauf = k.__dict__.get("_uebernehmen")
            if lauf is not None:
                # Wie weit das Halten zum Uebernehmen beim Gastgeber ist (seit
                # 0.34.181): der Balken des Gasts wartet darauf.
                spieler[-1]["ue"] = round(self.uebernehmen_anteil(k), 2)
            if k.__dict__.get("ein_nr", -1) >= 0:
                # Fuer die Vorhersage des Gasts (seit 0.34.103): die zuletzt
                # angewendete Eingabe, wie lange sie schon wirkt, das Tempo
                # und der Faktor, mit dem die Figur gerade laeuft. Damit
                # rechnet der Gast dieselbe Formel wie Spieler.schritt.
                spieler[-1].update({
                    "en": k.ein_nr, "ea": round(k.ein_seit, 4),
                    "tv": [round(k.tempo.x, 2), round(k.tempo.y, 2)],
                    # Genau: ein gerundeter Faktor laeuft ueber viele
                    # Schritte zu Zehntelpixeln auf (seit 0.34.104).
                    "lf": round(k.__dict__.get("_luft", 1.0), 7)})
                fz = self._fahrer_zustand(k)
                if fz is not None:
                    spieler[-1]["fz"] = fz
        flug = []
        gegner = []
        beute = []
        # Gerade Fluege (seit 0.34.106, docs/CLIENTSEITE.md Stufe E): jede
        # Kugel nur einmal - Start, Tempo, Uhrzeit -, den Rest rechnet der
        # Gast (Gefecht._fliegendes_uebernehmen). Neu gemeldet wird sie nur,
        # wenn sich ihr Tempo aendert (Abprallen).
        gerade = {} if K.NETZ["flug_beim_gast"] else None
        for w in self.welt.wesen:
            if not w.lebt:
                continue
            if isinstance(w, KampfGegner):
                # Die Kennung ist neu und der Grund, warum Gegner beim
                # Gast nicht mehr ruckeln - siehe _gegner_uebernehmen.
                # Der Vorlauf sagt, ob gerade eine Faehigkeit anliegt:
                # ohne ihn saehe der Gast den Stampfer erst am Schaden.
                gegner.append([round(w.pos.x, 1), round(w.pos.y, 1),
                               round(w.winkel, 1), w.ebene, w.art,
                               round(max(0.0, w.leben) / w.max_leben, 2),
                               w.kennung, round(w.f_vorlauf, 2),
                               # Brennt er (seit 0.34.220)? Fuer die Flammen beim Gast.
                               1 if w.__dict__.get("brand_rest", 0.0) > 0.0 else 0,
                               1 if w.blitz > 0 else 0])
                continue
            if isinstance(w, KampfBeute):
                w.gemeldet = True
                beute.append([round(w.pos.x, 1), round(w.pos.y, 1),
                              w.ebene, w.bild])
                continue
            # Alles, was fliegt - erkannt an der Art und **nicht** am
            # Bildnamen. Frueher stand hier eine Liste von Namen
            # ("geschoss", "granate", "rauchgranate"), und seit Molotow,
            # Blendgranate und Rakete eigene Bilder haben (Skins), kamen
            # sie beim Gast nie an: er sah nur die Explosion (gemeldet in
            # 0.30). Der Name geht als Bild mit, wie er ist.
            if gerade is not None and isinstance(w, Geschoss) and getattr(w, "flug", 0.0) <= 0.0:
                start = w.__dict__.get("_netz_start")
                if start is None or (start[2], start[3]) != (round(w.tempo.x, 1), round(w.tempo.y, 1)):
                    start = w._netz_start = [round(w.pos.x, 1), round(w.pos.y, 1),
                                             round(w.tempo.x, 1), round(w.tempo.y, 1), w.ebene,
                                             getattr(w, "bild", None) or "geschoss",
                                             round(self._zeit, 3)]
                gerade[str(w.kennung)] = start
                continue
            if isinstance(w, (Geschoss, Granate, Rakete, C4Ladung)):
                name = getattr(w, "bild", None) or "geschoss"
                # Die Flughoehe muss mit: eine Granate, die eine Ebene
                # tiefer faellt, haengt beim Gast sonst in der Luft. Und
                # die Kennung, damit der Gast dieselbe Granate von einem
                # Paket zum naechsten wiedererkennt und zwischen den
                # Paketen weiterzeichnen kann, statt sie springen zu
                # lassen.
                winkel_bild = w.winkel
                hub = getattr(w, "luft_hub", 0.0)
                if hub and hasattr(w, "bild_tempo"):
                    # Die Richtung im Bild, mit dem Steigen zum Heli (seit 0.34.201).
                    v_ = w.bild_tempo()
                    if v_ is not w.tempo and v_.length_squared() > 1:
                        winkel_bild = math.degrees(math.atan2(v_.y, v_.x))
                flug.append([round(w.pos.x, 1), round(w.pos.y, 1),
                             round(winkel_bild, 1), w.ebene, name,
                             round(getattr(w, "flug", 0.0), 1), w.kennung])
                if hub:
                    # Wie hoch sie im Bild steht (seit 0.34.192): die erfasste
                    # Rakete des Einwegwerfers steigt zum Heli hinauf.
                    flug[-1].append(round(hub, 1))
                elif w.hoehe_bild <= 0:
                    # Am Boden: ihr Schatten, und ob sie auf einem Wagen klebt (seit 0.34.235).
                    flug[-1] += [0, w.radius if w.schatten else 0, 1 if getattr(w, "obenauf", False) else 0]
        # Die Kennung muss mit. Ohne sie kann der Gast eine Wolke, die er
        # schon hat, nicht von einer neuen unterscheiden - und baut sie
        # deshalb bei jedem Paket neu (siehe _welt_uebernehmen).
        qualm = [[round(r.pos.x, 1), round(r.pos.y, 1), r.ebene,
                  round(r.radius, 1), round(r.alter, 2), r.kennung]
                 for r in self.welt.rauch if r.lebt]
        # Die Wirkungen gehen genau einmal hinaus. Was hier mitgeht, ist
        # geleert, bevor der naechste Schritt neue erzeugt - sonst
        # explodierte bei den Gaesten jede Granate wieder und wieder.
        wirkung, self._wirkung = self._wirkung, []
        self._kleinkram_zahl = 0
        # Brandflaechen wie der Rauch: mit Kennung, damit der Gast sie
        # wiedererkennt und nicht bei jedem Paket neu anlegt. Das war beim
        # Rauch der teure Fehler, und ein Feuerfeld kostet genauso viel.
        # Seit 0.34.130 mit Dauer und Art: ein Napalmfeuer brannte beim Gast mit
        # der gewoehnlichen Dauer und ging zu frueh aus.
        brand = [[round(b.pos.x, 1), round(b.pos.y, 1), b.ebene,
                  round(b.radius, 1), round(b.alter, 2), b.kennung,
                  round(b.dauer, 1), 1 if getattr(b, "napalm", False) else 0]
                 for b in self.welt.feuer if b.lebt]
        # Die Buggys (seit 0.34.9): Ort, Richtung, Ebene, Kennung, wer am
        # Steuer sitzt (-1 = niemand) und das Tempo in Fahrtrichtung - aus
        # dem macht der Gast den Staub selbst.
        wagen = [[round(b.pos.x, 1), round(b.pos.y, 1), round(b.winkel, 1),
                  b.ebene, b.kennung,
                  -1 if b.fahrer is None else b.fahrer.nummer,
                  round(b.fahrt),
                  # Wie sehr er rutscht: daraus macht der Gast Spuren und
                  # Staub (seit 0.34.16).
                  round(b.rutschen, 2),
                  # Wie viel er noch aushaelt, 0 = Wrack (seit 0.34.18).
                  round(b.leben_anteil, 3),
                  # Seit 0.34.59: welche Art, wohin Turm bzw. Ring zeigen,
                  # wie weit das Rohr zurueckgefahren ist, wie schnell er
                  # dreht (daraus laufen beim Gast die Ketten) und wie lange
                  # die Kanone noch laedt.
                  b.art, round(getattr(b, "aufbau", b.winkel), 1),
                  round(getattr(b, "ruecklauf", 0.0), 1), round(b.gier, 2),
                  round(getattr(b, "takt", {}).get("kanone", 0.0), 2),
                  # Seit 0.34.65: wie lange ein EMP ihn noch stilllegt.
                  round(b.emp_rest, 1),
                  # Seit 0.34.95: wie viele hinten aufsitzen.
                  len(b.__dict__.get("_mitfahrer") or ()),
                  # Seit 0.34.100: welche Seite ihn markiert hat (Drohne) - "".
                  (getattr(b, "markiert_fuer", "")
                   if getattr(b, "markiert_rest", 0.0) > 0.0 else ""),
                  # Seit 0.34.108: was der Trosswagen noch zu geben hat.
                  b.nachschub if b.art == "trosswagen" else 0,
                  # Seit 0.34.110: Phase des Spulenwagens (0 bereit, 1 baut auf,
                  # 2 Feld aktiv, 3 laedt) und wie lange sie noch dauert.
                  getattr(b, "phase", 0), round(getattr(b, "phase_rest", 0.0), 1),
                  # Seit 0.34.111: ein Zusatzwert je Art (Betriebsart des Funkwagens).
                  b.netz_extra() if hasattr(b, "netz_extra") else 0,
                  # Seit 0.34.146: im Sturz ueber eine Kante - Hoehe ueber dem Boden,
                  # wie hoch der Sturz war, und wie weit die Nase gesenkt ist.
                  round(b.flug, 1), round(getattr(b, "sturz_hoehe", 0.0), 1),
                  round(getattr(b, "sturz_kippen", 0.0), 1),
                  # Seit 0.34.154: Hitze des MGs (0..1) und wie lange es noch schweigt.
                  round(getattr(b, "mg_hitze", 0.0), 2), round(getattr(b, "mg_heiss", 0.0), 1),
                  # Seit 0.34.232 (AUTOBALL): Boostvorrat und ob er brennt.
                  int(b.boost_vorrat), 1 if b.boostet else 0,
                  # Seit 0.34.235: was die Anzeige sonst noch liest (Buggy.NETZ_MEHR).
                  b.netz_mehr()]
                 for b in self.fahrzeuge]
        # Nagelfelder (seit 0.34.65): wo die Naegel liegen, folgt aus der
        # Kennung (entities.Nagelfeld.stellen).
        naegel = [[round(n.pos.x, 1), round(n.pos.y, 1), n.ebene,
                   round(n.alter, 1), n.kennung]
                  for n in self.welt.naegel if n.lebt]
        # Was die Faehigkeiten hinlegen (seit 0.34.79, ausruestung.py):
        # Ort, Richtung, Ebene, Bild, Leben, Kennung, Hoehe. Eine
        # Sprengfalle hat kein Bild, solange sie niemand sieht - dann
        # geht sie gar nicht erst hinaus.
        geraete = []
        for w in self.welt.wesen:
            if not getattr(w, "ist_ausruestung", False) or not w.lebt:
                continue
            bild = w.bild
            if not bild:
                continue
            geraete.append([round(w.pos.x, 1), round(w.pos.y, 1), round(w.winkel, 1),
                            w.ebene, bild,
                            round(max(0.0, w.leben) / max(0.01, w.max_leben), 2),
                            w.kennung, round(getattr(w, "hoehe_3d", 0.0), 1),
                            # So gross ist sein Schatten, 0 = keiner (seit 0.34.235).
                            round(getattr(w, "schatten_radius", 0.0) or w.radius, 1) if w.schatten else 0,
                            # 1 = leuchtet auf, 2 = brennt
                            (1 if w.blitz > 0 else 0)
                            + (2 if w.__dict__.get("brand_rest", 0.0) > 0.0 else 0)])
        # Gaswolken (seit 0.34.67): Ort, Ebene, Alter, Kennung.
        gas = [[round(g.pos.x, 1), round(g.pos.y, 1), g.ebene, round(g.alter, 1), g.kennung]
               for g in self.welt.gas if g.lebt]
        return {"t": "welt", "rest": round(self.rest, 1), "rauch": qualm,
                # Seit 0.34.129: wie lange die Runde laeuft (FREISCHALTEN beim Gast).
                # Ganze Sekunden: aendert sich nur einmal je Sekunde, so geht es
                # in den Aenderungsmeldungen fast nie mit.
                "rlz": int(getattr(self, "runden_alter", 0.0)),
                # Die Uhr des Gastgebers (seit 0.34.103): danach spielt der
                # Gast die Meldungen gleichmaessig ab (Gefecht._puffer_*).
                "zt": round(self._zeit, 3),
                "feuer": brand, "fahrzeuge": wagen, "naegel": naegel, "gas": gas,
                "geraete": geraete,
                # SCHLACHT (seit 0.34.96): Dropzonen, Abwuerfe, Ueberfluege.
                "sl": (self.schlacht_meldung() if self.schlacht or self.__dict__.get("nachschub_an")
                       else None),
                # EVAKUIERUNG (seit 0.34.174): Phase, Restzeit, Relais, Landezone.
                "ev": self.evak_meldung(),
                # KONVOI (seit 0.34.176): Anteil der Route, Zeit, wer am Wagen ist.
                "kv": self.kv_meldung(),
                # STURMLANDUNG (seit 0.34.178): stehende Masten je Team.
                "sm": self.sl_meldung(),
                "wirkung": wirkung,
                # Zerstoerte Kacheln (seit 0.34.170): Runde, Zahl und was seit
                # der letzten Meldung dazukam. Wer zurueckliegt (spaet gekommen,
                # ein Paket verpasst), holt die ganze Liste ("kacheln_bitte").
                "kz": self._kacheln_delta(),
                "spieler": spieler, "schuesse": flug, "beute": beute,
                # Zeichen fuers Team (seit 0.34.227, komfort.py).
                "mz": self.marken_meldung(),
                # Ansage der Spielart, solange sie steht (seit 0.34.207).
                "an": self._spielansage if self._zeit < self._spielansage_bis else None,
                # Der Vorspann vor der Runde (seit 0.34.225, sequenz_teil.py).
                "au": self._auftakt_meldung(),
                "gs": gerade,
                "gegner": gegner, "welle": self.welle,
                "pause": round(self.pause_rest, 1),
                "offen": len(self.gegner_offen), "aus": self.vorbei,
                "gr": self.gegner_rest,
                # Mannschaften, Kreis und Runden. Der Gast rechnet nichts
                # davon selbst nach - er zeigt nur an, was hier steht.
                "tp": list(self.teampunkte),
                "zs": [round(s, 1) for s in self.zone_stand],
                "zh": self.zone_halter,
                "zk": self.kreis_nr,
                "rn": self.runde, "rp": round(self.runden_pause, 1),
                "rg": self.runden_gespielt, "rs": self.runde_sieger,
                "st": self.sieger_team,
                # Autoball: "ball" und "ab" (leer in jeder anderen Spielart).
                **self._ab_meldung()}

    # ---- Schritt: Gast -------------------------------------------------
    def _schritt_gast(self, dt: float) -> None:
        self.hinweis = ""
        self._meldung_rest = max(0.0, self._meldung_rest - dt)
        if self._meldung_rest > 0:
            self.hinweis = self._meldung
        if self.versionsfehler is not None:
            self.hinweis = ""
            return
        if self.abgewiesen:
            self.hinweis = "ABGEWIESEN: %s  [ESC]" % self.abgewiesen
            if self.heimkehr:
                self.heim("ABGEWIESEN: %s" % self.abgewiesen)
            return
        # Erst abspielen, was noch im Puffer liegt (seit 0.34.103): legt der
        # Gastgeber gleich nach "abbruch" oder "ende" auf, stand genau das
        # noch dort - und der Gast buchte die Runde unter eigener Kennung.
        if not self.gast.offen and not self._eingang:
            self.hinweis = "VERBINDUNG VERLOREN  [ESC]"
            zugang = getattr(self.gast, "zugang", None)
            if self.heimkehr and zugang is not None and not zugang.fehler:
                # cloudflared legt manchmal auf, bevor seine Zeile mit dem
                # Grund da ist (seit 0.34.227): kurz darauf warten, sonst
                # stand bei einem falschen Code nur "VERBINDUNG VERLOREN".
                zugang.schritt()
                self._grund_warten = self.__dict__.get("_grund_warten", 0.0) + dt
                if not zugang.fehler and self._grund_warten < K.KOMFORT["grund_warten"]:
                    return
            self._abbruch_buchen()          # mit dem letzten Zwischenstand
            if self.heimkehr and zugang is not None and zugang.fehler:
                # Ueber einen Online-Code: cloudflared weiss meist genauer,
                # woran es lag (Code falsch, Lobby zu, Cloudflare weg).
                self.heim(zugang.fehler)
            elif self.heimkehr:
                # Der Gastgeber hat aufgehoert oder die Leitung ist weg.
                # Zurueck in die eigene Lobby, mit dem Grund obendrauf.
                self.heim("VERBINDUNG ZU %s VERLOREN"
                          % (self._gastgeber_name() or "DER LOBBY"))
            return

        # Vor dem Lesen der Post hochgezaehlt, nicht danach: eine
        # Meldung setzt die Uhr auf null, und dann soll die Ueberblendung
        # bei null anfangen und nicht schon bei der Haelfte stehen.
        self._seit_paket += dt

        # Seit 0.34.103 durch den Puffer: was angekommen ist, wird nach der
        # Uhr des Gastgebers abgespielt (gastseite.py).
        post = self._puffer_eingang(self.komfort_post(list(self.gast.holen())))
        # Kommen mehrere Weltmeldungen auf einmal - der Gast rechnet gerade
        # langsam, oder der Gastgeber schickt im Schwall -, klingen ihre
        # Wirkungen ueber die Zeit verteilt, die seit der letzten Meldung
        # vergangen ist (seit 0.34.58). Vorher alle im selben Augenblick:
        # aus einem Feuerstoss wurde ein Knall je Bild.
        welten = sum(1 for n in post if isinstance(n, dict) and n.get("t") == "welt")
        abstand = (min(self._seit_paket, K.AUDIO["versatz_max"]) / welten
                   if welten else 0.0)
        klaenge = self.app.klaenge
        basis = klaenge.versatz
        nr_welt = 0
        for nachricht in post:
            art = nachricht.get("t")
            if art in ("willkommen", "neustart"):
                if not self._version_vom_gastgeber(nachricht):
                    return
                if art == "neustart":
                    # War die alte Runde noch nicht gebucht (ein Gastgeber
                    # von vor 0.31 schickt kein "abbruch"), ist das ihr
                    # Abbruch. Vor dem Lesen der neuen Regeln: danach
                    # stuende schon der neue Modus da, und die Runde
                    # landete unter dem falschen.
                    self._abbruch_buchen()
                self._willkommen_lesen(nachricht)
                # Aufgenommen: ab jetzt darf die eigene Kosmetik hinaus.
                self._kos_zugelassen = True
                if art == "neustart":
                    # Der Gastgeber hat die Regeln gewechselt. Alles, was
                    # von der alten Runde noch herumliegt, kommt weg.
                    self._runde_gebucht = False
                    self._zwischenstand = None
                    self._rundenzeit = 0.0
                    self.vorbei = False
                    self.liste = []
                    self.welt.rauch = []
                    self.welt.feuer = []
                    self.welt.naegel = []
                    self.welt.gas = []
                    self._fremde_beute = []
                    self._fremde_gegner = []
                    self._fremde_geraete = []
                    self._fremde_schuesse = []
                    self.welt.partikel = []
                    self.welt.flammen = []
                    self.welt.muendungen = []
                    self.hinweis = "NEUE RUNDE: %s" % K.MODI[self.modus]["name"]
                    self.obere_zeigen = bool(self.app.opt["obere_ebenen"])
                    # Wie beim Gastgeber (seit 0.34.143): die Minikarte jetzt
                    # bauen statt im ersten Bild, und die Zeit des Aufbaus
                    # nicht nachrechnen.
                    self._schwer_vorbauen()
                    takt_neu = getattr(self.app, "takt_neu", None)
                    if takt_neu is not None:
                        takt_neu()
            elif art == "welt":
                klaenge.versatz = basis + nr_welt * abstand
                nr_welt += 1
                try:
                    self._welt_uebernehmen(nachricht)
                    self._puffer_abgespielt(nachricht)
                finally:
                    klaenge.versatz = basis
            elif art == "kacheln":
                # Die ganze Liste der zerstoerten Kacheln (seit 0.34.170).
                self.welt.kacheln_zuruecksetzen()
                try:
                    self.kachel_runde = int(nachricht.get("kr", 0))
                except (TypeError, ValueError):
                    pass
                self.welt.kacheln_uebernehmen(nachricht.get("liste") or [])
            elif art == "stand":
                w = nachricht.get("w")
                if isinstance(w, dict):
                    self._zwischenstand = w
            elif art == "abbruch":
                # Der Gastgeber hat die Runde vor ihrem Ende beendet. Er
                # schickt die Zahlen und eine gemeinsame Kennung mit.
                alle = nachricht.get("werte")
                meine = alle.get(str(self.meine_nummer)) if isinstance(alle, dict) else None
                if self.runde_laeuft or (not self._runde_gebucht and not self.vorbei
                                         and not self.in_lobby):
                    self._runde_buchen(meine if isinstance(meine, dict) else None,
                                       abgebrochen=True,
                                       partie=str(nachricht.get("partie") or "")[:64])
            elif art == "plan":
                self._plan_lesen(nachricht)
            elif art in ("kos", "kos_index"):
                self._kos_beim_gast(nachricht)
            elif art == "abgelehnt":
                # Gemerkt und nicht nur angezeigt: der Gastgeber legt
                # gleich darauf auf, und im naechsten Bild wuerde sonst
                # "Verbindung verloren" daraus - die Meldung, die am
                # wenigsten erklaert.
                if "version" in nachricht:
                    # Abgesagt wegen der Version: eigene Tafel statt Zeile.
                    self._version_falsch(str(nachricht.get("version", ""))[:16])
                    return
                self.abgewiesen = str(nachricht.get("grund", ""))[:24]
                self.gast.schliessen()
                return
            elif art == "ende":
                self.vorbei = True
                self.gewonnen = bool(nachricht.get("gewonnen", False))
                self.liste = [e for e in nachricht.get("liste", [])
                              if isinstance(e, dict)]
                self.sieger_team = int(nachricht.get("sieger", -1))
                self._match_ende_ton()
                self._liste_uebernehmen(self.teampunkte,
                                        nachricht.get("teampunkte"), int)
                # Bots kommen in keine Bestenliste (seit 0.34.18).
                bestenliste.eintragen([e for e in self.liste if not e.get("bot")])
                # Die Zahlen rechnet der Gastgeber, der Gast traegt nur
                # seine eigenen ein - unter der Kennung, die von dort
                # kommt. Damit legen beide dieselbe Runde ab, und die
                # Tabelle laesst sie genau einmal zu.
                self.partie = str(nachricht.get("partie") or "")
                alle = nachricht.get("werte")
                meine = None
                if isinstance(alle, dict):
                    self.endwerte = alle
                    meine = alle.get(str(self.meine_nummer))
                self._runde_buchen(meine if isinstance(meine, dict) else None)
                self.schluss_beginnen()

        # Die eigene Figur vorausrechnen (seit 0.34.103, gastseite.py) - nach
        # dem Uebernehmen, das sie sonst auf den alten Stand zuruecksetzte.
        self._puffer_schritt(dt)
        self._vorhersage_schritt(dt)
        self._vorhersage_zeigen()
        # Der eigene Wagen ebenso (seit 0.34.154).
        self._wagen_vorhersage_schritt(dt)
        self._wagen_vorhersage_zeigen()
        # Das Lenken der eigenen Kapsel ebenso (seit 0.34.182).
        self.absprung_gast_schritt(dt)

        # Der Gast simuliert nichts, seine Rueckmeldungen muessen aber
        # trotzdem laufen: Staubringe und Aufschriften altern hier.
        # Auch die Uhr der Welt (seit 0.34.228): sie stand beim Gast still. Das
        # Bild blieb nach dem Atomschlag weiss, Schneespuren verblassten nie,
        # Flammen standen, und fehlende Kacheln erbat er nur ein einziges Mal.
        self.welt.zeit += dt
        self.welt.effekte_schritt(dt)
        # Flammen an brennenden Gegnern (seit 0.34.220) und Geraeten (seit
        # 0.34.235: Sandsack, Drohne ...): die kennt der Gast nur als Liste.
        brennen_da = self.__dict__.get("_fremde_brennen", []) + self.__dict__.get("_geraete_brennen", [])
        if brennen_da:
            from . import brennen
            brennen.fremde_bild(self.welt, dt, brennen_da)
        for b in self.fahrzeuge:
            b.staub_gast(dt)
        for k in self.kaempfer.values():
            # Der Takt der Haende beim Aufhelfen (seit 0.34.235, vorher standen sie).
            k.hilf_zeit = k.hilf_zeit + dt if k.hilft is not None else 0.0
        self._aufsetzen_erkennen()
        if self.gast.offen:
            self._kosmetik_schritt()

        if (self.mit_gegnern and not self.vorbei and self.pause_rest > 0.0
                and self.gegner_rest == 0):
            self._wellen_hinweis()             # seit 0.34.235 auch beim Gast

        self._seit_senden += dt
        eilig = bool(self._knoepfe) or self._waffe_wunsch >= 0
        # Eine neue Laufrichtung geht sofort hinaus (seit 0.34.103): die
        # Vorhersage bewegt die Figur erst mit der gesendeten Eingabe - sonst
        # laege bis zu ein Eingabetakt zwischen Taste und Bewegung.
        if K.NETZ["vorhersage_an"] and not self.pausiert:
            richtung = self.app.eingabe.richtung()
            if (pygame.Vector2(richtung) - self._ein_will).length_squared() > 0.01 \
                    and self._seit_senden >= K.NETZ["eingabe_mindest"]:
                eilig = True
        if eilig or self._seit_senden >= K.NETZ["eingabe_takt"]:
            # Bei einer eiligen Meldung faengt der Takt neu an, sonst wird
            # nur der Takt abgezogen - siehe die Begruendung beim
            # Gastgeber.
            self._seit_senden = (0.0 if eilig
                                 else self._seit_senden - K.NETZ["eingabe_takt"])
            meldung = self._meine_eingabe()
            self._vorhersage_gesendet(meldung)
            self.gast.senden(meldung)

    def _willkommen_lesen(self, nachricht: dict) -> None:
        """Der Gastgeber bestimmt die Spielart, nicht der Gast.

        Dieselbe Auswertung gilt fuer das Willkommen beim Verbinden und
        fuer den Neustart mitten im Gefecht. Beim Neustart steht -1 in
        der Nummer: die eigene bleibt dann, wie sie war.
        """
        try:
            nummer = int(nachricht.get("id", 0))
        except (TypeError, ValueError):
            nummer = -1
        if nummer >= 0:
            self.meine_nummer = nummer
        d = R.saeubern(nachricht.get("regeln"))
        self._regeln_setzen(d)
        if not self._karte_wechseln(d["karte"]):
            # Der Gastgeber bestimmt die Karte. Wer sie nicht hat, bleibt
            # auf der alten - dann stimmt zwar nichts mehr, aber er fliegt
            # wenigstens nicht heraus, und der Hinweis sagt es.
            self.hinweis = "KARTE %s FEHLT" % d["karte"].upper()

    def _karte_wechseln(self, name: str) -> bool:
        """Auf eine andere Karte wechseln, beim Gastgeber wie beim Gast.

        Gibt zurueck, ob die Karte jetzt gilt. Stand vorher zweimal da,
        und beide Male unvollstaendig: beim Gast fehlte der Rueckweg auf
        die eingebaute Karte (ein leerer Name wurde uebergangen), und die
        Kaempfer blieben in der alten Welt - auf der neuen Karte waren
        dann alle Mitspieler unsichtbar. In der Lobby wird die Karte mit
        jeder Runde gewechselt; dort waere das sofort aufgefallen.
        """
        name = str(name or "")
        if name == self.karte and self.welt is not None:
            return True
        if name:
            gelesen, kopf = welt_modul.karte_lesen(name)
            if gelesen is None:
                return False
        else:
            gelesen, kopf = testkarte(), {}
        self.welt = gelesen
        self._kacheln_gesendet = 0       # die neue Karte ist heil (seit 0.34.170)
        self.karte, self.karte_kopf = name, kopf
        self._welt_verdrahten()
        self.kreise = self._kreise_lesen()
        self._kreis_setzen(0)
        # Die Spawnmarken und das Wegenetz gehoeren zur Karte. Stand hier
        # einmal nicht - und nach einem Kartenwechsel kamen die Gegner an
        # den Marken der alten Karte heraus. Das Wegenetz braucht nur, wer
        # Gegner rechnet.
        self._spawnmarken = self._spawnmarken_lesen()
        if self.ist_gastgeber and self.regeln["gegner"]:
            self.welt.wege
        # Alles, was auf der alten Karte stand, gehoert nicht auf die neue
        # - die Kaempfer aber schon.
        for k in self.kaempfer.values():
            self.welt.dazu(k)
        self._karte_geladen()
        self._fahrzeuge_aufstellen()
        # Der Ball gehoert zur alten Welt. Der Gastgeber stellt mit der
        # Runde einen neuen auf, der Gast bekommt ihn gemeldet.
        self.ball = None
        return True

    @staticmethod
    def _liste_uebernehmen(ziel: list, werte, art) -> None:
        """Zahlenliste aus dem Netz uebernehmen, ohne ihre Laenge zu aendern.

        Was von aussen kommt, darf hier nichts kaputt machen: eine zu kurze
        oder falsch gefuellte Liste laesst den Rest einfach stehen.
        """
        if not isinstance(werte, (list, tuple)):
            return
        for i in range(min(len(ziel), len(werte))):
            try:
                ziel[i] = art(werte[i])
            except (TypeError, ValueError):
                pass

    def misch(self, alpha: float = 0.0) -> float:
        """Wie weit zwischen der vorletzten und der letzten Meldung.

        0 heisst: die letzte Meldung ist gerade angekommen, 1 heisst: die
        naechste ist faellig. Beim Gastgeber gibt es nichts zu mischen,
        der rechnet ja selbst - dort zaehlt der Bildanteil des Schrittes.

        `alpha` ist genau dieser Bildanteil und gehoert dazu: gerechnet
        wird nur alle 1/120 s, gezeichnet bis zu 300-mal in der Sekunde.
        Ohne ihn haette die Ueberblendung nur so viele Stufen, wie es
        Rechenschritte gibt, und zwei bis drei Bilder hintereinander
        zeigten dasselbe - gemessen stand die Granate dann in 61 % der
        Bilder still. Mit ihm laeuft sie in jedem Bild weiter.
        """
        return min(1.0, self.misch_roh(alpha))

    def misch_roh(self, alpha: float = 0.0) -> float:
        """Wie misch, aber nicht bei 1 gekappt: ueber 1 ist die naechste
        Meldung spaet (seit 0.34.153 fuer die Wagen beim Gast,
        Buggy.netz_gezeigt)."""
        vergangen = self._seit_paket + max(0.0, min(1.0, alpha)) * K.FIXED_DT
        return max(0.0, vergangen / max(1e-4, self._paket_takt))

    def _spielansage_lesen(self, an) -> None:
        """Beim Gast: eine neue Ansage des Gastgebers einmal zeigen."""
        try:
            nr, text, dauer, funkbild = an
            nr = int(nr)
        except (TypeError, ValueError):
            return
        if nr == self._spielansage_gesehen:
            return
        self._spielansage_gesehen = nr
        self._meldung = str(text)
        self._meldung_rest = float(dauer)
        if funkbild:
            self.funkbild(str(funkbild))

    def _welt_uebernehmen(self, meldung: dict) -> None:
        # Wo die Wagen gerade gezeichnet stehen (seit 0.34.153): von dort aus
        # gleiten sie zur neuen Meldung (_fahrzeuge_uebernehmen).
        self._roh_vor_meldung = self.misch_roh(0.0)
        self._takt_vor_meldung = self._paket_takt
        # Den Meldungsabstand messen und weich mitfuehren. Ein einzelnes
        # spaetes Paket soll die Ueberblendung nicht gleich umwerfen.
        if self._seit_paket > 0.0:
            self._paket_takt += (self._seit_paket - self._paket_takt) * 0.25
            self._paket_takt = max(K.NETZ["takt"] * 0.5,
                                   min(0.5, self._paket_takt))
        self._seit_paket = 0.0
        self.rest = float(meldung.get("rest", self.rest))
        try:
            self.runden_alter = float(meldung.get("rlz", getattr(self, "runden_alter", 0.0)))
        except (TypeError, ValueError):
            pass
        self.vorbei = bool(meldung.get("aus", False))
        self.marken_uebernehmen(meldung.get("mz"))
        self.welle = int(meldung.get("welle", 0))
        self.pause_rest = float(meldung.get("pause", 0.0))
        self._gegner_rest = int(meldung.get("gr", 0))
        self._liste_uebernehmen(self.teampunkte, meldung.get("tp"), int)
        self._liste_uebernehmen(self.zone_stand, meldung.get("zs"), float)
        self.zone_halter = int(meldung.get("zh", -1))
        kreis = int(meldung.get("zk", 0))
        if self.kreise and kreis != self.kreis_nr:
            self._kreis_setzen(kreis)
        self.runde = int(meldung.get("rn", 0))
        self.runden_pause = float(meldung.get("rp", 0.0))
        self.runden_gespielt = int(meldung.get("rg", 0))
        self.runde_sieger = int(meldung.get("rs", -1))
        self.sieger_team = int(meldung.get("st", -1))
        gesehen = set()
        for eintrag in meldung.get("spieler", []):
            try:
                nummer = int(eintrag["i"])
                x, y = float(eintrag["p"][0]), float(eintrag["p"][1])
            except (KeyError, TypeError, ValueError, IndexError):
                continue
            gesehen.add(nummer)
            k = self.kaempfer.get(nummer)
            team = int(eintrag.get("tm", -1))
            if k is None:
                k = Kaempfer(pygame.Vector2(x, y), 0, nummer,
                             str(eintrag.get("n", "GAST")),
                             self._fraktion_fuer(nummer, team),
                             knapp=self.knapp, team=team)
                self._regeln_anlegen(k)
                self.kaempfer[nummer] = k
                if nummer == self.meine_nummer:
                    self.ich = k
            k.team = team
            if "n" in eintrag:
                # Der Name kann sich aendern (seit 0.34.215: Anmeldung nach
                # dem Beitreten). Vorher galt nur der erste.
                k.name = str(eintrag.get("n") or "GAST")
            k.raus = bool(eintrag.get("ra", False))
            k.vorher.update(k.pos)
            k.pos.update(x, y)
            k.winkel = float(eintrag.get("w", k.winkel))
            k.ebene = int(eintrag.get("e", 0))
            k.flug = float(eintrag.get("f", 0.0))
            k.leben = float(eintrag.get("l", 0.0))
            try:
                k.max_leben = max(1.0, float(eintrag.get("lm", K.SPIELER["leben"])))
            except (TypeError, ValueError):
                pass
            k.abschuesse = int(eintrag.get("a", 0))
            k.tode = int(eintrag.get("d", 0))
            k.lebt = bool(eintrag.get("v", True))
            # Welche Waffen die Figur ueberhaupt traegt. Die Liste ging seit
            # 0.27 schon mit (fuer Magazin und Vorrat), wurde aber nie
            # uebernommen: mit eigenem Loadout zeigte die Hotbar des Gastes
            # alle neun Waffen, obwohl er nur drei hatte - und ein Druck auf
            # Platz 5 waehlte beim Gastgeber eine ganz andere. Sie enthaelt
            # auch den Raketenwerfer, wenn er getragen wird.
            namen = eintrag.get("wl")
            if (isinstance(namen, list) and namen and namen != k.waffen
                    and all(isinstance(n, str) and n in K.WAFFEN
                            for n in namen)):
                k.waffen = list(namen)
                for n in namen:
                    k.magazin.setdefault(n, 0)
                    k.vorrat.setdefault(n, 0)
                k.waffe = min(k.waffe, len(namen) - 1)
            waffe = eintrag.get("b")
            if waffe in k.waffen:
                k.waffe = k.waffen.index(waffe)
            k.magazin[k.waffe_name] = int(eintrag.get("m", 0))
            k.vorrat[k.waffe_name] = int(eintrag.get("vo", 0))
            namen, mags, vorr = (eintrag.get("wl"), eintrag.get("ml"),
                                 eintrag.get("vl"))
            if (isinstance(namen, list) and isinstance(mags, list)
                    and isinstance(vorr, list)
                    and len(namen) == len(mags) == len(vorr)):
                for n, m, v in zip(namen, mags, vorr):
                    try:
                        k.magazin[str(n)] = int(m)
                        k.vorrat[str(n)] = int(v)
                    except (TypeError, ValueError):
                        continue
            # Seit 0.34.181: wie weit das Halten zum Uebernehmen beim Gastgeber ist.
            try:
                k._ue_wirt = float(eintrag.get("ue", 0.0) or 0.0)
            except (TypeError, ValueError):
                k._ue_wirt = 0.0
            heiss = eintrag.get("ul", 0)
            k.ueberhitzt = {}
            if isinstance(heiss, list) and isinstance(namen, list) and len(heiss) == len(namen):
                for n, rest in zip(namen, heiss):
                    try:
                        if float(rest) > 0.0:
                            k.ueberhitzt[str(n)] = float(rest)
                    except (TypeError, ValueError):
                        continue
            k.nachlade_rest = float(eintrag.get("nl", 0.0))
            k.c4_netz_rest = float(eintrag.get("cr", -1.0))
            k.dash_ladungen = int(eintrag.get("dl", K.DASH["ladungen"]))
            k.dash_laden = float(eintrag.get("dp", 0.0))
            k.dash_rest = float(eintrag.get("dr", 0.0))
            k.dash_bild_rest = float(eintrag.get("df", 0.0))
            richtung = eintrag.get("dw")
            if isinstance(richtung, list) and len(richtung) == 2:
                try:
                    d = pygame.Vector2(float(richtung[0]), float(richtung[1]))
                    if d.length_squared() > 0.01:
                        k.dash_richtung = d
                except (TypeError, ValueError):
                    pass
            k.fokus = float(eintrag.get("fo", 0.0))
            k.zielt = bool(eintrag.get("zi", False))
            k.tracer = bool(eintrag.get("tr", False))
            k.tracer_weit = bool(eintrag.get("tw", False))
            k.medkits = int(eintrag.get("mk", 0))
            k.heilt_rest = float(eintrag.get("hr", 0.0))
            k.schlag_zeigen = float(eintrag.get("sz", 0.0))
            k.wieder_in = float(eintrag.get("wi", 0.0))
            k.am_boden = bool(eintrag.get("ab", False))
            k.boden_rest = float(eintrag.get("br", 0.0))
            k.revive_stand = float(eintrag.get("rs", 0.0))
            hilft = int(eintrag.get("hf", -1))
            k.hilft = None if hilft < 0 else hilft
            zieht = int(eintrag.get("zg", -1))
            k.zieht = None if zieht < 0 else zieht
            k.sprintet = bool(eintrag.get("sp", 0))
            k.ruf_zeigen = float(eintrag.get("rz", 0.0))
            k.im_fahrzeug = bool(eintrag.get("fz", False))
            try:
                k.schirm_hoehe = max(0.0, min(2000.0, float(eintrag.get("sh", 0.0))))
            except (TypeError, ValueError):
                k.schirm_hoehe = 0.0
            self.absprung_uebernehmen(k, eintrag)
            try:
                k.ladung = max(0.0, min(1.0, float(eintrag.get("ld", 0.0))))
            except (TypeError, ValueError):
                k.ladung = 0.0
            zs = eintrag.get("zs")
            if isinstance(zs, list) and len(zs) in (3, 4):
                try:
                    k.betaeubt_rest, k.gefroren_rest, k.fest_rest = (
                        max(0.0, float(z)) for z in zs[:3])
                    # Brennt er (seit 0.34.220)? Die Flammen legt der Gast selbst an.
                    k.brand_rest = max(0.0, float(zs[3])) if len(zs) > 3 else 0.0
                except (TypeError, ValueError):
                    pass
            # Auch vom Gastgeber nur, was es gibt - ein unbekannter Name
            # waere sonst ein rotes Fehlbild.
            # Jede bekannte Figur (seit 0.34.235): der Bot mit Schild und der
            # Panzerfahrer standen beim Gast als alte Figur da.
            sk = eintrag.get("sk", "")
            k.skin = sk if isinstance(sk, str) and sk in K.FIGUREN else ""
            k.tod_info = self.tod_info_lesen(eintrag.get("ti"))
            zier = laden.zier_saeubern(eintrag.get("zr"))
            if zier != k.zier:
                laden.zier_setzen(k, zier)
            kl = eintrag.get("kl", "")
            if isinstance(kl, str) and (kl in K.KLASSEN or kl == ""):
                if kl != getattr(k, "klasse", ""):
                    k.klasse = kl
            k.schild = bool(eintrag.get("sc", 0))
            k.blitz = K.TREFFER["blitz"] if eintrag.get("bl") else 0.0
            uhren = eintrag.get("ku")
            try:
                k.nahkampf_rest, k.unverwundbar, k.anlauf, k.ruf_sperre = (
                    [max(0.0, float(u)) for u in uhren] if uhren else (0.0,) * 4)
            except (TypeError, ValueError):
                pass
            fw = eintrag.get("fw", 0)
            k.faehigkeit_wahl = fw if isinstance(fw, int) else 0
            self._hinweis_lesen(k, eintrag.get("hi"))
            mo = eintrag.get("mo", "")
            if isinstance(mo, str) and mo and mo in (K.WAFFEN.get(k.waffe_name, {}).get("modi") or ()):
                k.modi[k.waffe_name] = mo
            k.alle_werkzeuge = bool(eintrag.get("aw", 0))
            try:
                k.werkzeug = int(eintrag.get("wz", 0)) % len(K.WERKZEUGE)
            except (TypeError, ValueError):
                k.werkzeug = 0
            fh = eintrag.get("fh")
            k.faehigkeit_rest = ({str(a): float(r) for a, r in fh.items()
                                  if isinstance(r, (int, float))}
                                 if isinstance(fh, dict) else {})
            k.treffer_marken = int(eintrag.get("tz", 0))
            k.ist_bot = bool(eintrag.get("bo", False))
            k.funk = str(eintrag.get("fk", "") or "")[:K.BOTS["funk_laenge"]]
            try:
                k.schlacht_punkte = max(0, int(eintrag.get("pk", 0)))
            except (TypeError, ValueError):
                k.schlacht_punkte = 0
            nk = eintrag.get("nk")
            k.nahkampf_waffe = nk if nk in K.NAHKAMPF["waehlbar"] else K.NAHKAMPF["waffe"]
            k.markiert_fuer = str(eintrag.get("mf", "") or "")[:24]
            k.markiert_rest = 1.0 if k.markiert_fuer else 0.0
            k.funk_rest = float(eintrag.get("fr", 0.0)) if k.funk else 0.0
            try:
                k.funkt_rest = max(0.0, min(10.0, float(eintrag.get("fu", 0.0))))
            except (TypeError, ValueError):
                k.funkt_rest = 0.0
            k.toedlich_marken = int(eintrag.get("tk", 0))
            k.rpg = bool(eintrag.get("rp", False))
            if k.rpg and k.waffen != ["rakete"]:
                # Beim Gast wird nichts simuliert: die Waffe muss aus der
                # Meldung folgen, sonst traegt seine Figur im Bild
                # weiterhin das Gewehr, waehrend sie in Wahrheit ein Rohr
                # auf der Schulter hat.
                k.rpg_waffen = list(k.waffen)
                k.waffen = ["rakete"]
                k.waffe = 0
                k.magazin.setdefault("rakete", 1)
            elif not k.rpg and k.waffen == ["rakete"]:
                k.waffen = k.rpg_waffen or list(K.HOTBAR)
                k.waffe = 0
            k.erfassung = float(eintrag.get("es", 0.0))
            k._erfasst_nummer = int(eintrag.get("ef", -1))
            k._erfasst_wagen = int(eintrag.get("eb", 0) or 0)
            rw = int(eintrag.get("rw", 0) or 0)
            k._rakete_auf = rw > 0
            k._rakete_weit = float(rw - 1) if rw > 0 else None
            k._raketen_zahl = int(eintrag.get("rn", 0) or 0)
        for nummer in list(self.kaempfer):
            if nummer not in gesehen:
                self.kaempfer.pop(nummer, None)
        # Erst jetzt, wo alle da sind, die Erfassung verknuepfen.
        for k in self.kaempfer.values():
            nr = getattr(k, "_erfasst_nummer", -1)
            k.erfasst = self.kaempfer.get(nr) if nr >= 0 else None
        # Der Renderer laeuft ueber welt.wesen: beim Gast wird die Liste
        # gesetzt statt simuliert.
        self._fahrzeuge_uebernehmen(meldung.get("fahrzeuge", []))
        self._ab_uebernehmen(meldung)
        wagen_nach_kennung = None
        for k in self.kaempfer.values():
            kennung = getattr(k, "_erfasst_wagen", 0)
            if kennung:
                if wagen_nach_kennung is None:
                    wagen_nach_kennung = {getattr(b, "netz_kennung", 0): b for b in self.fahrzeuge}
                k.erfasst = wagen_nach_kennung.get(kennung)
        self.welt.wesen = ([k for k in self.kaempfer.values() if k.lebt]
                           + list(self.fahrzeuge)
                           + ([self.ball] if self.ball is not None else []))
        self.welt.neue = []
        if self.ich is not None:
            self.welt.held = self.ich
        vorige_beute = self._fremde_beute
        self._fliegendes_uebernehmen(meldung.get("schuesse", []))
        self._gerade_uebernehmen(meldung.get("gs"), meldung.get("zt"))
        self._rauch_uebernehmen(meldung.get("rauch", []))
        self._feuer_uebernehmen(meldung.get("feuer", []))
        self._naegel_uebernehmen(meldung.get("naegel", []))
        self._gas_uebernehmen(meldung.get("gas", []))
        self._geraete_uebernehmen(meldung.get("geraete", []))
        if self.schlacht or meldung.get("sl"):
            self.schlacht_uebernehmen(meldung.get("sl"))
            if not self.schlacht:
                self.nachschub_an = True   # Abwuerfe ohne SCHLACHT (Mechs, Kapseln) zeichnen
        if meldung.get("sm"):
            self.sl_uebernehmen(meldung["sm"])
        if meldung.get("kv"):
            self.kv_uebernehmen(meldung["kv"])
        if meldung.get("ev"):
            self.evak_uebernehmen(meldung["ev"])
            self.nachschub_an = True       # Kapseln und Dropzonen zeichnen
        self._spielansage_lesen(meldung.get("an"))
        self._auftakt_lesen(meldung.get("au"))
        self._wirkung_nachspielen(meldung.get("wirkung", []))
        self._kacheln_lesen(meldung.get("kz"))
        self._fremde_beute = [tuple(b) for b in meldung.get("beute", [])
                              if isinstance(b, (list, tuple)) and len(b) == 4]
        self._gegner_uebernehmen(meldung.get("gegner", []))
        self._aufgehoben_erkennen(vorige_beute)

    def _gegner_uebernehmen(self, eintraege) -> None:
        """Gegner beim Gast nachfuehren, mit Zwischenlage.

        Genau dieselbe Ueberlegung wie bei den Geschossen, und genau
        derselbe Fehler: die Liste wurde bei jedem Paket weggeworfen und
        gezeichnet wurde die zuletzt gemeldete Stelle. Bei sechzig
        Paketen und 120 Bildern heisst das, dass jeder Gegner die Haelfte
        der Zeit stillsteht und dann springt. Bei einem Laeufer faellt
        das gerade noch durch; bei einem Koloss, der 58 Pixel breit ist
        und sich langsam bewegt, sieht man jeden Sprung.
        """
        vorher = {e[6]: e for e in self._fremde_gegner if len(e) > 6}
        raus = []
        # Brennende Gegner (seit 0.34.220): nur fuer die Flammen im Bild.
        self._fremde_brennen = []
        # Wer gerade getroffen wurde, leuchtet auf (seit 0.34.235).
        self._fremde_blitze = set()
        for e in eintraege:
            if not isinstance(e, (list, tuple)) or len(e) < 6:
                continue
            try:
                x, y = float(e[0]), float(e[1])
                winkel, ebene = float(e[2]), int(e[3])
                art, anteil = str(e[4]), float(e[5])
                # Aeltere Gastgeber schicken beides nicht. Dann gibt es
                # keine Zwischenlage und keine Ankuendigung, aber der
                # Gegner steht trotzdem da.
                kennung = int(e[6]) if len(e) > 6 else 0
                vorlauf = float(e[7]) if len(e) > 7 else 0.0
                if len(e) > 8 and e[8]:
                    self._fremde_brennen.append((x, y, ebene, 12.0))
                if len(e) > 9 and e[9]:
                    self._fremde_blitze.add(kennung)
            except (TypeError, ValueError):
                continue
            alt = vorher.get(kennung) if kennung else None
            vx, vy = (alt[0], alt[1]) if alt is not None else (x, y)
            raus.append((x, y, winkel, ebene, art, anteil, kennung, vorlauf,
                         vx, vy))
        self._fremde_gegner = raus

    def _fliegendes_uebernehmen(self, eintraege) -> None:
        """Geschosse und Granaten beim Gast nachfuehren, mit Zwischenlage.

        Der zweite Teil des gemeldeten Granatenfehlers steckte hier. Die
        Liste wurde bei jedem Paket weggeworfen und neu gesetzt, und
        gezeichnet wurde stur die zuletzt gemeldete Stelle. Bei sechzig
        Paketen und dreihundert Bildern in der Sekunde heisst das: fuenf
        Bilder lang steht die Granate still, dann springt sie um ihren
        ganzen Weg weiter - waehrend jeder Mitspieler daneben sauber
        zwischen zwei Meldungen laeuft, weil Kaempfer ein `vorher` haben.
        Eine Granate sprang also sichtbar und landete gefuehlt woanders,
        als sie geflogen war.

        Jetzt traegt jedes fliegende Ding seine Kennung. Was schon da
        war, behaelt seine letzte Lage als `vorher`, und gezeichnet wird
        dazwischen - genau wie bei den Figuren.
        """
        vorher = {e[6]: e for e in self._fremde_schuesse if len(e) > 6}
        raus = []
        self._schuss_mehr = {}
        for e in eintraege:
            if not isinstance(e, (list, tuple)) or len(e) < 6:
                continue
            try:
                x, y = float(e[0]), float(e[1])
                winkel, ebene = float(e[2]), int(e[3])
                name, hoehe = str(e[4]), float(e[5])
                # Aeltere Gastgeber schicken keine Kennung. Dann gibt es
                # eben keine Zwischenlage, aber alles andere geht weiter.
                kennung = int(e[6]) if len(e) > 6 else 0
                # Hoch zum Heli (seit 0.34.192): im Bild um so viel hoeher.
                y -= max(0.0, min(2000.0, float(e[7]))) if len(e) > 7 else 0.0
                if len(e) > 9:
                    self._schuss_mehr[kennung] = (max(0.0, min(60.0, float(e[8]))), bool(e[9]))
            except (TypeError, ValueError):
                continue
            alt = vorher.get(kennung) if kennung else None
            # Die bisher gemeldete Lage wird zur Ausgangslage. Zwischen
            # ihr und der neuen wird gezeichnet.
            vx, vy = (alt[0], alt[1]) if alt is not None else (x, y)
            raus.append((x, y, winkel, ebene, name, hoehe, kennung, vx, vy))
        self._fremde_schuesse = raus

    def _gerade_uebernehmen(self, gerade, zt) -> None:
        """Gerade Fluege beim Gast (seit 0.34.106): aus Start, Tempo und
        Uhrzeit die Lage zur Zeit der vorletzten und der letzten Meldung.
        Dazwischen zeichnet die Ueberblendung wie bei allem anderen - und
        weiter als bis zur letzten bekannten Zeit wird nie gerechnet: eine
        Kugel fliegt also nicht durch eine Mauer, in der sie beim Gastgeber
        schon steckt. Was nicht mehr gemeldet wird, ist weg."""
        if not isinstance(gerade, dict) or not isinstance(zt, (int, float)):
            return
        t_neu = float(zt)
        t_alt = self._zt_zuletzt if isinstance(self._zt_zuletzt, (int, float)) else t_neu
        t_alt = min(t_alt, t_neu)
        for kennung, e in gerade.items():
            try:
                x0, y0, vx, vy = float(e[0]), float(e[1]), float(e[2]), float(e[3])
                ebene, name, t0 = int(e[4]), str(e[5]), float(e[6])
            except (TypeError, ValueError, IndexError):
                continue
            a = max(0.0, t_alt - t0)
            b = max(0.0, t_neu - t0)
            winkel = math.degrees(math.atan2(vy, vx)) if (vx or vy) else 0.0
            self._fremde_schuesse.append((x0 + vx * b, y0 + vy * b, winkel, ebene, name, 0.0,
                                          -1, x0 + vx * a, y0 + vy * a))

    def _naegel_uebernehmen(self, eintraege) -> None:
        """Nagelfelder beim Gast (seit 0.34.65): nur Ort und Alter, die
        Naegel selbst legt die Kennung. Schaden rechnet der Gastgeber."""
        vorhanden = {n.kennung: n for n in self.welt.naegel}
        neu = []
        for e in eintraege if isinstance(eintraege, list) else []:
            try:
                x, y, ebene = float(e[0]), float(e[1]), int(e[2])
                alter, kennung = float(e[3]), int(e[4])
            except (TypeError, ValueError, IndexError):
                continue
            n = vorhanden.get(kennung)
            if n is None:
                n = Nagelfeld(pygame.Vector2(x, y), ebene, kennung=kennung, alter=alter)
            n.alter = alter
            neu.append(n)
        self.welt.naegel = neu

    def _geraete_uebernehmen(self, eintraege) -> None:
        """Was die Faehigkeiten hingelegt haben, beim Gast (seit 0.34.79).
        Nur zum Zeichnen: Schaden, Kugeln und Fallen rechnet der Gastgeber."""
        raus = []
        self._geraete_blitze = set()
        self._geraete_brennen = []
        for e in eintraege if isinstance(eintraege, list) else []:
            try:
                x, y, winkel = float(e[0]), float(e[1]), float(e[2])
                ebene, bild = int(e[3]), str(e[4])
                anteil, kennung = float(e[5]), int(e[6])
                hoehe = float(e[7]) if len(e) > 7 else 0.0
                schatten = max(0.0, min(60.0, float(e[8]))) if len(e) > 8 else 0.0
                zeichen = int(e[9]) if len(e) > 9 else 0
            except (TypeError, ValueError, IndexError):
                continue
            if bild not in K.BILD_MASS:
                continue                # ein unbekanntes Bild waere rot
            if zeichen & 1:
                self._geraete_blitze.add(kennung)
            if zeichen & 2:
                self._geraete_brennen.append((x, y, ebene, schatten or 10.0))
            raus.append((x, y, winkel, ebene, bild, anteil, kennung, hoehe, schatten))
        self._fremde_geraete = raus

    def _gas_uebernehmen(self, eintraege) -> None:
        """Gaswolken beim Gast (seit 0.34.67), wie die Nagelfelder."""
        vorhanden = {g.kennung: g for g in self.welt.gas}
        neu = []
        for e in eintraege if isinstance(eintraege, list) else []:
            try:
                x, y, ebene = float(e[0]), float(e[1]), int(e[2])
                alter, kennung = float(e[3]), int(e[4])
            except (TypeError, ValueError, IndexError):
                continue
            g = vorhanden.get(kennung)
            if g is None:
                g = Gaswolke(pygame.Vector2(x, y), ebene, kennung=kennung, alter=alter)
            g.alter = alter
            neu.append(g)
        self.welt.gas = neu

    def _feuer_uebernehmen(self, eintraege) -> None:
        """Brandflaechen beim Gast nachfuehren, ohne sie neu zu bauen.

        Wortwoertlich dieselbe Ueberlegung wie beim Rauch: eine Flaeche
        rechnet beim Anlegen ihr Dichtefeld, und das bei sechzig Paketen
        in der Sekunde neu zu tun kostet mehr als die halbe Rechenzeit.
        Die Kennung sagt, was schon da ist.

        Schaden macht hier nichts: der Gast rechnet die Welt nicht, und
        `Welt.schritt` laeuft bei ihm gar nicht erst. Die Flaechen altern
        nur mit, damit sie zuengeln und ausgehen.
        """
        vorhanden = {b.kennung: b for b in self.welt.feuer}
        behalten = []
        for eintrag in eintraege:
            if not isinstance(eintrag, (list, tuple)) or len(eintrag) < 6:
                continue
            try:
                x, y = float(eintrag[0]), float(eintrag[1])
                ebene, radius = int(eintrag[2]), float(eintrag[3])
                alter = float(eintrag[4])
                kennung = int(eintrag[5])
            except (TypeError, ValueError):
                continue
            try:
                dauer = float(eintrag[6]) if len(eintrag) > 6 else None
                napalm = bool(int(eintrag[7])) if len(eintrag) > 7 else False
            except (TypeError, ValueError):
                dauer, napalm = None, False
            alt = vorhanden.get(kennung)
            if alt is not None:
                alt.alter = alter
                alt.lebt = True
                behalten.append(alt)
                continue
            behalten.append(Brandflaeche(pygame.Vector2(x, y), ebene, radius, dauer=dauer,
                                         alter=alter, kennung=kennung, napalm=napalm))
        if K.FEUER["brandfleck"]:
            # Ausgebrannt (seit 0.34.235): derselbe Fleck wie in Brandflaeche.schritt.
            da = {b.kennung for b in behalten}
            for b in self.welt.feuer:
                if b.kennung not in da and b.alter > b.dauer - 0.5:
                    self.welt.brandfleck(b.pos, b.ebene, b.radius * 0.8)
        self.welt.feuer = behalten

    def _rauch_uebernehmen(self, eintraege) -> None:
        """Rauchwolken beim Gast nachfuehren - **ohne sie neu zu bauen**.

        Hier lag der Fehler, der sich als "Desync" gezeigt hat. Vorher warf
        der Gast bei *jedem* Netzpaket alle Wolken weg und legte sie neu an.
        Eine Wolke rechnet beim Anlegen ihr Dichtefeld, und das kostet:
        gemessen **9 Millisekunden fuer zwei Wolken**. Bei sechzig Paketen
        je Sekunde sind das 550 Millisekunden Rechenzeit je Sekunde - mehr
        als die Haelfte des Rechners, nur fuer Rauch.

        Das Bild des Gastes brach dadurch ein, sobald Rauch stand. Was man
        sah, waren ruckelnde Mitspieler und Granaten, die zu springen
        schienen - also genau das, was nach Desync aussieht, in Wahrheit
        aber eine ueberlastete Anzeige war.

        Jede Wolke traegt jetzt eine Kennung. Was der Gast schon hat,
        bekommt nur sein neues Alter; neu ist nur, was wirklich neu ist,
        und weg ist, was der Gastgeber nicht mehr meldet.
        """
        vorhanden = {r.kennung: r for r in self.welt.rauch}
        behalten = []
        for eintrag in eintraege:
            if not isinstance(eintrag, (list, tuple)) or len(eintrag) < 5:
                continue
            try:
                x, y = float(eintrag[0]), float(eintrag[1])
                ebene, radius = int(eintrag[2]), float(eintrag[3])
                alter = float(eintrag[4])
                # Aeltere Gastgeber senden keine Kennung. Dann dient die
                # Lage als Ersatz: eine Wolke bewegt sich nicht.
                kennung = int(eintrag[5]) if len(eintrag) > 5 else \
                    hash((round(x), round(y), ebene)) & 0x7FFFFFFF
            except (TypeError, ValueError):
                continue
            alt = vorhanden.get(kennung)
            if alt is not None:
                alt.alter = alter
                alt.lebt = True
                behalten.append(alt)
                continue
            behalten.append(Rauchwolke(pygame.Vector2(x, y), ebene, radius,
                                       alter=alter, kennung=kennung))
        self.welt.rauch = behalten

    def _aufgehoben_erkennen(self, vorher: list) -> None:
        """Beim Gast: was aus der Beuteliste verschwindet, wurde aufgehoben.

        Kein eigener Kanal im Protokoll, weil keiner noetig ist: eine
        Kiste verschwindet ausschliesslich dann, wenn jemand sie nimmt.
        Der Gast vergleicht also zwei aufeinanderfolgende Listen und macht
        an der frei gewordenen Stelle dieselbe Rueckmeldung, die der
        Gastgeber bei sich macht - Funken, Aufschrift, Ton.
        """
        if not vorher:
            return
        jetzt = {(round(x), round(y), e) for (x, y, e, _b) in self._fremde_beute}
        for (x, y, ebene, bild) in vorher:
            if (round(x), round(y), ebene) in jetzt:
                continue
            # Seit 0.34.235 auch Raketenkiste und gerufene Waffen: vorher stand
            # beim Gast fuer alles ausser Munition "+ MEDKIT".
            art = {b: a for a, b in KampfBeute.BILDER.items()}.get(bild, bild)
            Welt.beute_genommen(self.welt, pygame.Vector2(x, y), ebene, art)

    def _aufsetzen_erkennen(self) -> None:
        """Beim Gast: wessen Flughoehe auf null faellt, der ist gelandet.

        Auch das steht schon in der Weltmeldung, es muss nur gelesen
        werden. Den Kameraschlag bekommt nur, wer selbst aufgesetzt ist -
        der Sturz eines anderen soll einem nicht das Bild verreissen.
        """
        for k in self.kaempfer.values():
            vorher = self._flughoehen.get(k.nummer, 0.0)
            if vorher > 1.0 and k.flug <= 0.01 and k.lebt:
                wucht = min(1.0, vorher / 240.0)
                self.welt.aufschlagstaub(k.pos, k.ebene, wucht)
                wolke(self.welt, k.pos, int(K.STURZ["staub"] * 0.6),
                      140, 0.5, K.C_MUTED_DK, k.ebene, 1, "staub")
                self.welt.klang("sturz", 0.55 + 0.45 * wucht, k.pos, k.ebene)
                # Dieselbe Rechnung wie ueberall, mit `quelle=k`: der eigene
                # Aufschlag zaehlt voll, der eines anderen nach Ebene und
                # Entfernung.
                self.welt.ruckeln(K.STURZ["ruckeln"] + vorher * 0.035, "sturz",
                                  k.pos, k.ebene, k)
            self._flughoehen[k.nummer] = k.flug

    # ---- Szene ---------------------------------------------------------
    def auf_grafikkarte(self) -> bool:
        """Nur das Gefecht selbst (gl_flaeche.py): Ladebild und
        Zwischensequenzen zeichnet noch der Prozessor (docs/GRAFIKKARTE.md)."""
        return getattr(self, "_start_bald", None) is None and self._sz is None

    def takt_grob_erlaubt(self) -> bool:
        """Grosse Schlachten allein mit Bots (seit 0.34.242, K.TAKT_GROB).
        Mit Gaesten nicht: ihre Vorhersage rechnet in feinen Schritten nach.
        AUTOBALL nicht: der Ball lebt vom feinen Takt. UEBERFALL nicht: im
        groben Takt fielen Zielwagen der Kolonne hinter ihre Begleiter zurueck
        (test_verhalten, ueberfall_marsch: 0,84 statt 1,00)."""
        return bool(self.ist_gastgeber and not self.mit_ball and not self.in_lobby
                    and getattr(self, "uf_kolonne", None) is None
                    and not self.gastgeber.leitungen)

    def schritt(self, dt: float) -> None:
        if getattr(self, "_start_bald", None) is not None:
            # Erst das Ladebild, dann der Aufbau (LobbyTeil.plan_starten_bald).
            self._start_ausfuehren()
            return
        self.sequenz_schritt(dt)            # Vorspann und Schlussszene (seit 0.34.225)
        self.funkbild_schritt(dt)
        self._zeit += dt
        self.komfort_schritt(dt)            # seit 0.34.227
        # LAUFTEMPO (seit 0.34.221): die Figuren lesen es aus der Welt - die
        # wird mit jeder Karte neu angelegt, deshalb hier je Schritt.
        self.welt.lauf_faktor = getattr(self, "lauf_faktor", 1.0)
        self._munitions_regeln()
        if not self.vorbei:
            if self.auftakt is None:
                self._rundenzeit += dt
            # Die Siegtafel faengt wieder auf der Uebersicht an (0.34.154).
            self._tafel_ab = None
            self._tafel_seite_fest = None
        if getattr(self, "_sl_meldung_rest", 0.0) > 0.0:
            self._sl_meldung_rest -= dt
        if self.vorbei or self.in_lobby or not self.kauf_an:
            self.belohnung_offen = False
        self._start_masken()
        if self.schlacht or self.__dict__.get("front_test"):
            self._werfer_spuren_merken()
        if not self.pausiert and not self.belohnung_offen:
            self.knoepfe_sammeln()
        elif self.belohnung_offen:
            # Im Nachschubmenue kommt nichts ins Spiel (seit 0.34.100): die
            # Zahlen 1-7 waehlen dort aus und wechselten vorher nebenbei
            # die Waffe, F schlug zu, G warf eine Granate.
            self._knoepfe.clear()
            self._waffe_wunsch = -1
            self._rad = 0
        else:
            # Im Menue wird nicht gelaufen und nicht geschossen. Die Welt
            # laeuft trotzdem weiter - beim Gastgeber haengen alle Gaeste
            # daran, und auch der Gast will nicht einfrieren, nur weil er
            # kurz nachsieht, wie die Runde endet.
            self._knoepfe.clear()
            self._waffe_wunsch = -1
            self._rad = 0
        self.werkzeug_schritt()
        if self.ist_gastgeber:
            self._schritt_gastgeber(dt)
        else:
            self._schritt_gast(dt)
        self._sprint_staub(dt)
        self._loadout_beobachten()
        self._aussehen_beobachten()
        self._name_beobachten()

        if not self.ist_gastgeber and self.plan_weiter > 0:
            # Beim Gast nur Anzeige: die Zahl auf der Siegtafel soll
            # herunterzaehlen, auch wenn keine neue Meldung kommt.
            self.plan_weiter = max(0.0, self.plan_weiter - dt)
        if self.ich is None:
            return
        if not self.ist_gastgeber:
            self._eigenes_zielen()
        self._bereich_melden()
        self._fahrhinweis_fuehren(dt)
        ton = self.trefferzeichen.beobachten(self.ich, dt)
        if ton:
            self.app.klaenge.spielen(ton, K.TREFFERMARKE["laut"])
        self._befinden_fuehren(dt)
        self._ueberblendung.schritt(dt)
        if self.ich.ebene != self._letzte_ebene:
            self._letzte_ebene = self.ich.ebene
            self.blick = self.ich.ebene
            self.blick_rest = 0.0
            wagen = self._mein_wagen()
            gleitet = getattr(wagen, "hoch_oben", False) or getattr(wagen, "flug", 0.0) > 0.0
            if self.ich.flug <= 0 and not gleitet:
                # Treppe, Luke, Aufzug: sofort dort, das alte Bild blendet
                # aus (K.EBENENWECHSEL). Ein Sturz sinkt weiter mit - und im
                # Tragschrauber ueber einer Kante oder im fallenden Wagen
                # gleitet die Ansicht (seit 0.34.146), statt zu springen.
                self.blick_hoehe = float(self.welt.hoehe(self.ich.ebene))
                self._ueberblendung.starten()
                # Der Aufzug setzt eine Kachel weiter ab. Die Kamera geht
                # den Schritt mit, damit die Figur im Bild stehen bleibt
                # und nur die Umgebung ueberblendet - sonst huepfte sie.
                sprung = self.ich.pos - self._ich_zuletzt
                if sprung.length_squared() <= (2 * K.TILE) ** 2:
                    self.kamera.pos += sprung
                    self.kamera.vorher += sprung
        self._ich_zuletzt.update(self.ich.pos)
        if self._rad:
            self.blick = max(0, min(len(self.welt.ebenen) - 1,
                                    self.blick + (1 if self._rad > 0 else -1)))
            self._rad = 0
            self.blick_rest = K.GEFECHT["blick_zurueck"]
        elif self.blick != self.ich.ebene:
            # Die verschobene Ansicht kommt von selbst zurueck.
            #
            # Genau hier verschwand die Ziellinie und kam nicht wieder:
            # Zielhilfen gehoeren zu der Ebene, auf der die Figur steht,
            # und werden darum nur gezeichnet, solange man diese auch
            # anschaut. Wer einmal am Mausrad gedreht hat - oft
            # versehentlich - schaute fuer den Rest der Runde eine Etage
            # daneben. Nichts holte ihn zurueck, und der Hinweis dazu
            # konnte von einem anderen Hinweis verdraengt werden.
            self.blick_rest = max(0.0, self.blick_rest - dt)
            if self.blick_rest <= 0:
                self.blick = self.ich.ebene
        ziel_h = float(self.welt.hoehe(self.blick))
        # Im Wagen, der ueber eine Kante faellt, sinkt die Ansicht mit ihm
        # (seit 0.34.146) - wie bei der eigenen Figur im Sturz.
        wagen = self._mein_wagen()
        flug = max(self.ich.flug, float(getattr(wagen, "flug", 0.0) or 0.0))
        if flug > 0 and self.blick == self.ich.ebene:
            self.blick_hoehe = self.welt.hoehe(self.ich.ebene) + flug
        else:
            self.blick_hoehe += (ziel_h - self.blick_hoehe) * min(1.0, 9.0 * dt)
        if self.blick != self.ich.ebene:
            # Hat Vorrang vor jedem anderen Hinweis: solange die Ansicht
            # verschoben ist, fehlen die Zielhilfen, und das muss man
            # wissen.
            self.hinweis = ("ANSICHT EBENE %d - ZURÜCK IN %.0f"
                            % (self.blick, self.blick_rest + 0.9))
        ebene = self.welt.ebene(self.ich.ebene)
        # Die Einstellung greift bei jedem Bild neu: wer das Wackeln
        # im Pausenmenue abschaltet, sieht es sofort stehen.
        self.kamera.anteil = self.app.opt.ruckel_anteil()
        self.kamera.vorausschau = self.app.opt.blick_weite()
        # Der Zoom zieht weich nach - ein Sprung auf die doppelte Weite
        # in einem Bild verliert einen voellig.
        self._zoom_begrenzen()
        z = self._zoom_weich
        soll = self.zoom_ziel
        kapsel_zoom = self.absprung_zoom()
        if kapsel_zoom is not None:
            soll = max(soll, kapsel_zoom)     # in der Hoellenkapsel weiter hinaus (seit 0.34.182)
        if self._pilz_im_blick():
            soll = max(soll, K.ATOMPILZ["zoom"])     # den Atompilz sehen (seit 0.34.228)
        z += (soll - z) * min(1.0, K.ZOOM["weich"] * dt)
        self._zoom_weich = soll if abs(soll - z) < 0.004 else z
        # Gezeichnet wird in Stufen von 1/40. GRUND: Die Leinwand ist
        # 640 x 360 mal Zoom, gerundet - und bei jedem anderen Zoom ergab
        # das Rundungen in Breite und Hoehe, die nicht zueinander passten.
        # Beim Zoomen wechselte das Seitenverhaeltnis darum in jedem Bild
        # ein wenig, und das Bild wackelte zur Seite und nach oben. Bei
        # Vielfachen von 1/40 ist die Leinwand 16 x 9 Pixel genau.
        self.kamera.zoom = round(self._zoom_weich * 40.0) / 40.0
        if not self.pausiert:
            # Im Menue faehrt die Maus ueber die Eintraege - die Kamera
            # soll ihr dabei nicht folgen.
            self._kamera_versatz = self.app.eingabe.blick_versatz(self.kamera)
        self._zum_pilz_ruecken(dt)
        self.kamera.schritt(dt, self._ab_kamera_ziel(self._kamera_ziel()), self.ich.ziel,
                            (ebene.pixel_breite, ebene.pixel_hoehe),
                            versatz=self._kamera_versatz, scope=self.scope_an())

    def _gast_wagen(self):
        """Beim Gast der Wagen, den man selbst faehrt - sonst None. Der Gast
        kennt ihn nur aus der Meldung (`fahrer_nummer`), `ich.fahrzeug` ist
        bei ihm immer leer."""
        ich = self.ich
        if self.ist_gastgeber or ich is None or not getattr(ich, "im_fahrzeug", False):
            return None
        wagen = self._mein_wagen()
        if wagen is None or getattr(wagen, "fahrer_nummer", -1) != ich.nummer:
            return None
        return wagen

    def _kamera_ziel(self):
        """Wem die Kamera folgt: der eigenen Figur - beim Gast am Steuer aber
        dem Wagen, genau dort, wo er gezeichnet wird (seit 0.34.153).

        Gemeldet: "wenn man mit dem Fahrzeug faehrt, wird es die ganze Zeit
        hin und her gerissen, vor und zurueck, zum Teil zur Seite". Nur beim
        Gast: der Wagen wird zwischen zwei Meldungen uebergeblendet (misch),
        die Figur darin stand aber immer auf der neuesten - die Kamera folgte
        ihr und sprang mit jeder Meldung eine ganze Strecke vor, der Wagen
        holte gleitend auf. Ueber das Internet, wo Meldungen unregelmaessig
        kommen, sind das etliche Pixel je Meldung. `misch(1.0)` ist die
        Stelle am Ende dieses Schritts: die Kamera blendet von Schritt zu
        Schritt mit dem Bildanteil weiter und trifft so in jedem Bild genau
        die Ueberblendung des Wagens."""
        wagen = self._gast_wagen()
        if wagen is not None:
            if wagen.__dict__.get("vh_aktiv"):
                # Vorhergesagt (seit 0.34.154): Schritt fuer Schritt wie die Figur.
                return pygame.Vector2(wagen.pos)
            return wagen.netz_gezeigt(self.misch_roh(1.0), self._paket_takt)
        return self.ich.pos

    def _kamera_folgt_mir(self) -> bool:
        """Folgt die Kamera der eigenen Figur? (Der Testmodus hat einen
        Beobachter, dem sie ebenso folgt - er sagt es selbst.)"""
        return True

    def _befinden_fuehren(self, dt: float) -> None:
        """Den roten Rand und den Herzschlag nachfuehren.

        Gelesen wird ausschliesslich das eigene Leben - beim Gast steht es
        in der Weltmeldung, beim Gastgeber in seiner Figur, und beide
        Wege fuehren hier zusammen. Ein Treffer wird am Unterschied
        erkannt und nicht gemeldet: dann gilt dieselbe Rechnung fuer
        Kugeln, Granaten, Stuerze und alles, was noch kommt.
        """
        ich = self.ich
        if ich is None:
            return
        leben = max(0.0, ich.leben) if ich.lebt else 0.0
        if leben < self._leben_vorher - 0.01:
            self.befinden.treffer((self._leben_vorher - leben) / 40.0)
        elif leben > self._leben_vorher + 20.0:
            # Deutlich mehr Leben als eben: Wiedereinstieg oder
            # Aufgeholfen. Dann faengt alles von vorn an.
            self.befinden.zuruecksetzen()
        self._leben_vorher = leben
        if ich.heilt_rest <= 0 < self._heilte:
            self.befinden.medkit()
        self._heilte = ich.heilt_rest
        self.befinden.schritt(dt, leben / max(1.0, ich.max_leben), self._klang)
        self.app.klaenge.daempfung_setzen(self.befinden.dumpf)
        if self.befinden.dumpf > 0.0:
            self.app.klaenge.dumpf_nachziehen()

    def _eigenes_zielen(self) -> None:
        """Beim Gast: die eigene Figur sofort dorthin ausrichten, wo die
        Maus steht.

        Ein Gast simuliert nichts, er setzt seine Figuren dorthin, wo der
        Gastgeber sie meldet. Das Zielen war davon mitbetroffen: `ziel`
        steht in keiner Weltmeldung, also blieb es auf dem Wert aus dem
        Baukasten stehen - dem Einstiegspunkt. Die Ziellinie zeigte darum
        beim Gast sein Leben lang auf die Stelle, an der er eingestiegen
        ist, egal wohin er die Maus hielt.

        Hier wird es einmal je Bild aus der eigenen Maus gesetzt, nicht
        aus dem Netz. Das ist zugleich das Richtigere: Zielen soll ohne
        einen Hin- und Rueckweg Verzoegerung folgen. Geschossen wird
        weiterhin nur dort, wo der Gastgeber es ausrechnet - die Linie ist
        Anzeige, keine Entscheidung.
        """
        if self.pausiert:
            return                  # im Menue zielt man nicht (_meine_eingabe)
        ziel = self.app.eingabe.ziel_welt(self.kamera, self.ich.pos)
        self.ich.ziel = ziel
        ab = ziel - self.ich.pos
        nr = self.ich.zieht if self.ich.zieht is not None else self.ich.hilft
        opfer = self.kaempfer.get(nr) if nr is not None else None
        if opfer is not None:
            ab = opfer.pos - self.ich.pos     # wer zieht oder aufhilft, schaut zu ihm (seit 0.34.43)
        if ab.length_squared() > 1:
            self.ich.winkel = math.degrees(math.atan2(ab.y, ab.x))

    # ---- Pausenmenue ----------------------------------------------------
    #
    # Bewusst ein Deckel **in** dieser Szene und keine eigene Szene darueber.
    # Eine geschobene Szene wuerde das Gefecht anhalten - beim Gastgeber
    # heisst das: jeder Gast friert ein, solange einer ins Menue schaut.
    # Hier laeuft die Welt weiter, nur die eigene Eingabe ist stillgelegt.

    def _menue_baut(self) -> list:
        """Die Eintraege, wie sie gerade gelten. Je nach Rolle und Ort.

        Seit 0.32 nur noch Taten, keine Regelzeilen. GRUND: Bis dahin
        stand beim Gastgeber jede Regel der Runde hier (beim Huegel
        neunzehn Zeilen) - dieselben, die auch die Rundentafel (P) stellt.
        Zwei Stellen fuer dasselbe, und die laengere davon im Weg, wenn man
        nur weiterspielen will. Die naechste Runde stellt man jetzt an
        einer Stelle ein: NAECHSTE RUNDE oeffnet die Tafel.
        """
        eintraege = [("weiter", "WEITER", "")]
        konto = getattr(self.app, "konto", None)
        if self.ist_gastgeber:
            # Der Online-Code (seit 0.34.13) - auswaehlen kopiert ihn. Er
            # selbst steht rechts im Kasten: der von Cloudflare hat vier
            # Woerter, die passen nicht in die Spalte.
            eintraege.append(("code", "ONLINE-CODE",
                              "KOPIEREN" if self.gastgeber.code else ""))
        if self.in_lobby:
            if self.ist_gastgeber:
                if self.kos_index:
                    da, noetig = self.kosmetik_stand()
                    eintraege.append(("starten_kos", "STARTEN MIT KOSMETIK",
                                      "BEREIT" if da >= noetig
                                      else "LÄDT %d/%d" % (da, noetig)))
                    eintraege.append(("starten", "STARTEN OHNE KOSMETIK",
                                      R.kurz(self.plan[0], self._umfeld())))
                else:
                    eintraege.append(("starten", "RUNDE STARTEN",
                                      R.kurz(self.plan[0], self._umfeld())))
                eintraege.append(("planen", "RUNDE EINSTELLEN", ""))
                eintraege.append(("teams", "TEAMS UND BOTS", ""))
            else:
                eintraege.append(("planen", "NÄCHSTE RUNDE ANSEHEN", ""))
        elif self.ist_gastgeber:
            eintraege.append(("planen", "NÄCHSTE RUNDE EINSTELLEN", ""))
            eintraege.append(("neu", "RUNDE NEU STARTEN", ""))
            if self.mit_teams or self.regeln.get("beute"):
                eintraege.append(("teams", "TEAMS UND BOTS", ""))
        else:
            eintraege.append(("planen", "NÄCHSTE RUNDE ANSEHEN", ""))
        if self.ich is not None and self.ich.lebt and not self.in_lobby:
            # Seit 0.34.129 (gewuenscht): festgefahren, verirrt, am Boden ohne
            # Hilfe - einfach neu anfangen.
            eintraege.append(("respawn", "RESPAWN", "AM BODEN: [%s] HALTEN" % self._tastenname("nachladen")
                              if self.ich.am_boden else ""))
        eintraege.append(("ausruestung", "AUSRÜSTUNG",
                          konto.loadout["name"] if konto else ""))
        eintraege.append(("konto", "KONTO",
                          konto.name.upper() if konto and konto.angemeldet
                          else "NICHT ANGEMELDET"))
        eintraege.append(("kosmetik", "KOSMETIK", "BLENDGRANATE: TON UND BILD"))
        eintraege.append(("shop", "SHOP", "DEMO"))
        if self.in_lobby:
            # Nur in der Lobby: mitten in der Runde saehe man sonst Szenen,
            # waehrend die eigene Figur draussen steht.
            eintraege.append(("kino", "KINO", ""))
        eintraege.append(("einstellungen", "EINSTELLUNGEN", ""))
        if self.in_lobby:
            # Von Lobby zu Lobby (seit 0.32): beitreten geht aus jeder
            # Lobby, auch aus einer fremden - man steigt dann direkt um.
            eintraege.append(("suchen", "ANDERER LOBBY BEITRETEN", ""))
            eintraege.append(("freunde", "FREUNDE", ""))
            if not self.ist_gastgeber:
                eintraege.append(("raus", "LOBBY VERLASSEN",
                                  "IN DEINE LOBBY" if self.heimkehr else ""))
        elif self.ist_gastgeber:
            # GRUND: Der Gastgeber ist der Server. Geht er allein, ist die
            # Runde fuer alle vorbei - "Gefecht verlassen" heisst bei ihm
            # darum: alle zusammen zurueck in die Lobby.
            eintraege.append(("lobby", "GEFECHT VERLASSEN", "ALLE IN DIE LOBBY"))
        else:
            eintraege.append(("raus", "GEFECHT VERLASSEN",
                              "IN DEINE LOBBY" if self.heimkehr else ""))
        eintraege.append(("beenden", "SPIEL BEENDEN", self._beenden_wohin()))
        return eintraege

    def _beenden_wohin(self) -> str:
        """Wohin SPIEL BEENDEN fuehrt: vom Hauptmenue gestartet dorthin."""
        return "ZUM HAUPTMENÜ" if getattr(self.app, "hauptmenue", False) else ""

    def _menue_auf(self) -> None:
        self.menue = 0
        self.menue_teams = False
        self.menue_zeile = 0
        # Ab wann die Eintraege aufklappen (siehe _menue_zeichnen).
        self._menue_seit = self._zeit
        # Nichts soll weiterlaufen, was man vor dem Aufmachen gedrueckt hat.
        self._knoepfe.clear()
        self._waffe_wunsch = -1

    def _menue_zu(self) -> None:
        self.menue = None
        self.menue_teams = False
        # GRUND: Wer WEITER anklickt, hat die linke Maustaste noch unten,
        # wenn das Menue zugeht - und die ist der Abzug. Ohne Sperre ging
        # mit dem Klick auf WEITER der erste Schuss los. Sie faellt, sobald
        # beide Maustasten einmal oben waren (_meine_eingabe).
        self._feuer_sperre = True

    def _admin_befehl(self, ausfuehrer: Kaempfer, zeile: str) -> None:
        """Fuehrt einen Admin-Befehl nur auf dem autoritaeren Rechner aus."""
        teile = zeile.strip().split()
        if not teile:
            return
        befehl = teile[0].lower().lstrip("/")
        zielname = teile[1].lower() if len(teile) > 1 else "@s"
        try:
            wert = float(teile[2]) if len(teile) > 2 else 100.0
        except ValueError:
            self.hinweis = "ADMIN: UNGÜLTIGE ZAHL"
            return
        spieler = list(self.kaempfer.values())
        alle = list(self.welt.wesen)
        if zielname == "@e":
            ziele = alle
        elif zielname == "@a":
            ziele = spieler
        elif zielname == "@s":
            ziele = [ausfuehrer]
        elif zielname == "@t":
            ziele = ([p for p in spieler if p.team == ausfuehrer.team]
                     if ausfuehrer.team >= 0 else [ausfuehrer])
        elif zielname == "@g":
            ziele = ([p for p in spieler if p.team != ausfuehrer.team]
                     if self.mit_teams and ausfuehrer.team >= 0 else
                     [w for w in alle if getattr(w, "fraktion", "") == "feind"])
        else:
            ziele = [p for p in spieler if p.name.lower() == zielname]
        ziele = [w for w in ziele if w.lebt]
        if befehl in ("heal", "heilen"):
            for w in ziele:
                w.leben = min(w.max_leben, w.leben + wert)
        elif befehl in ("damage", "schaden"):
            for w in ziele:
                w.schaden(wert, None, ausfuehrer)
        elif befehl in ("kill", "toeten", "töten"):
            for w in ziele:
                w.schaden(w.leben + 1, None, ausfuehrer)
        elif befehl in ("speed", "tempo"):
            for w in ziele:
                w.tempo *= max(0.0, min(5.0, wert))
        elif befehl in ("ammo", "munition"):
            for w in ziele:
                if hasattr(w, "magazin"):
                    for name in w.magazin:
                        w.magazin[name] = int(max(0, min(999, wert)))
        else:
            self.hinweis = "ADMIN: heal|damage|kill|speed|ammo @ziel [wert]"
            return
        self.hinweis = "ADMIN: %s (%d)" % (befehl.upper(), len(ziele))

    def ereignis(self, ev) -> None:
        if self.sequenz_ereignis(ev):
            return
        if self._admin_zeile is not None:
            if ev.type == pygame.KEYDOWN:
                if ev.key == pygame.K_ESCAPE:
                    self._admin_zeile = None
                elif ev.key == pygame.K_RETURN:
                    self._admin_auftrag = self._admin_zeile
                    self._admin_zeile = None
                elif ev.key == pygame.K_BACKSPACE:
                    self._admin_zeile = self._admin_zeile[:-1]
                elif ev.unicode and ev.unicode.isprintable() and len(self._admin_zeile) < 100:
                    self._admin_zeile += ev.unicode
            return
        if self.kauf_an and self.menue is None and self.belohnung_ereignis(ev):
            return
        if self.menue is None and self.einstieg_ereignis(ev):
            return
        if (self.vorbei and self.menue is None and ev.type == pygame.KEYDOWN
                and ev.key in self.app.opt.codes("inventar")):
            # Auf der Siegtafel blaettert TAB zwischen Uebersicht und
            # Statistik (seit 0.34.154); dann wechselt sie nicht mehr von selbst.
            self._tafel_seite_fest = 1 - self.tafel_seite()
            return
        if (self.kauf_an and self.menue is None and not self.in_lobby and not self.vorbei
                and ev.type == pygame.KEYDOWN and ev.key in self.app.opt.codes("inventar")):
            # TAB oeffnet in SCHLACHT den Nachschub (seit 0.34.96), seit
            # 0.34.217 auch in PVP/PVPVE mit NACHSCHUB AN - dort war TAB
            # vorher nur die Punktetafel, und das Menue ging nie auf.
            self.belohnung_oeffnen()
            return
        if self.menue is not None and self.versionsfehler is None and ev.type in (
                pygame.MOUSEMOTION, pygame.MOUSEBUTTONDOWN, pygame.MOUSEWHEEL):
            # Im Menue gehoert die Maus dem Menue und nichts davon dem
            # Spiel: kein Zoom, kein Schuss, kein Zielen (siehe pausiert).
            self._menue_maus(ev)
            return
        if ev.type == pygame.MOUSEWHEEL and self.menue is None:
            # Das Rad aendert die Sichtweite; mit Strg wie frueher die
            # angeschaute Ebene.
            if pygame.key.get_mods() & pygame.KMOD_CTRL:
                self._rad += ev.y
            elif ev.y:
                self.zoom_stufe(-1 if ev.y > 0 else 1)
            return
        if ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 2 and self.menue is None:
            self.markieren_druck()
            return
        if ev.type == pygame.MOUSEBUTTONDOWN and self.menue is None and not self.pausiert:
            self._maus_merken(ev.button)
            return
        if ev.type != pygame.KEYDOWN:
            return
        if self.versionsfehler is not None:
            # Hier gibt es nichts mehr zu spielen: Esc fuehrt hinaus,
            # nicht ins Pausenmenue hinter der Tafel.
            if ev.key in self.app.opt.codes("pause"):
                self.heim("FALSCHE VERSION - NICHT BEIGETRETEN")
            return
        if self.menue is None:
            konto = getattr(self.app, "_konto", None)
            if (ev.key == pygame.K_t and konto is not None
                    and konto.angemeldet and konto.name.strip().lower() == "admin"):
                self._admin_zeile = ""
                return
            self._knopf_merken(ev.key)
            if ev.key in self.app.opt.codes("ebenen"):
                self.obere_umschalten()
            if ev.key in self.app.opt.codes("waffe_zuletzt"):
                self.waffe_zuletzt()
            if ev.key in self.app.opt.codes("markieren"):
                self.markieren_druck()
            if ev.key in self.app.opt.codes("ansicht_hoch"):
                self._rad += 1
            if ev.key in self.app.opt.codes("ansicht_runter"):
                self._rad -= 1
            if ev.key in self.app.opt.codes("planen"):
                self.planung_oeffnen()
                return
        if ev.key in self.app.opt.codes("pause"):
            # Esc beendete frueher das ganze Spiel. Jetzt macht es auf und
            # wieder zu, und hinaus geht es nur ueber den Eintrag dafuer.
            if self.menue is None:
                self._menue_auf()
            elif self.menue_teams:
                self.menue_teams = False
            else:
                self._menue_zu()
            return
        if self.menue is None:
            return
        self._menue_taste(ev.key)

    def obere_umschalten(self) -> None:
        """Q: die Etage darueber ein- oder ausblenden.

        Geht nicht zum Gastgeber - es aendert nur, was man selbst sieht.
        Der Hinweis sagt, was jetzt gilt; ohne ihn weiss man nach einem
        Druck auf einer Karte ohne Obergeschoss nicht, ob er ankam.
        """
        self.obere_zeigen = not self.obere_zeigen
        self.hinweis = ("OBERE EBENEN SICHTBAR" if self.obere_zeigen
                        else "OBERE EBENEN AUSGEBLENDET")
        self.app.klaenge.spielen("menue", 0.3)

    def _menue_taste(self, taste) -> None:
        codes = self.app.opt.codes
        hoch = taste in codes("vor") or taste == pygame.K_UP
        runter = taste in codes("zurueck") or taste == pygame.K_DOWN
        links = taste in codes("links") or taste == pygame.K_LEFT
        rechts = taste in codes("rechts") or taste == pygame.K_RIGHT
        waehlen = taste in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE)

        if self.menue_teams:
            self._menue_teams_taste(hoch, runter, links, rechts, waehlen)
            return

        eintraege = self._menue_baut()
        if hoch or runter:
            self.menue = (self.menue + (1 if runter else -1)) % len(eintraege)
            self.app.klaenge.spielen("menue", 0.4)
            return
        if not (links or rechts or waehlen):
            return
        schluessel = eintraege[max(0, min(len(eintraege) - 1, self.menue))][0]
        self._menue_wirken(schluessel, rechts or waehlen, waehlen)

    # Eintraege, die etwas *tun*, statt einen Wert zu verstellen. Sie
    # reagieren nur auf Enter. Auf einen Pfeil zu hoeren waere hier
    # gefaehrlich: ein Druck daneben haette das Gefecht beendet.
    TATEN = ("weiter", "raus", "teams", "neu", "ausruestung", "konto", "kosmetik",
             "planen", "starten", "starten_kos", "lobby", "suchen",
             "beenden", "einstellungen", "code", "respawn", "shop", "kino",
             "freunde")

    def _menue_wirken(self, schluessel: str, vor: bool, waehlen: bool) -> None:
        if schluessel in self.TATEN and not waehlen:
            return
        self.app.klaenge.spielen("menue_ok" if waehlen else "menue", 0.5)
        if not self.menue_sicher(schluessel):
            return                  # erst beim zweiten Druck (seit 0.34.227)
        if schluessel == "weiter":
            self._menue_zu()
            return
        if schluessel == "respawn":
            # Geht als Tastendruck zum Gastgeber wie jede andere Eingabe:
            # dort wird entschieden, was ein Tod ist.
            self._menue_zu()
            self._knoepfe.add("aufgeben")
            return
        if schluessel == "raus":
            self._menue_zu()
            if self.ist_gastgeber:
                self.lobby_betreten()
            else:
                self.heim("")
            return
        if schluessel == "beenden":
            self.app.laeuft = False
            return
        if schluessel == "code":
            from .sitzung import code_kopieren
            self.melden(code_kopieren(self), 5.0)
            return
        if schluessel == "suchen":
            from .sitzung import LobbySuche
            self._menue_zu()
            self.app.schieben(LobbySuche(self.app, self))
            return
        if schluessel == "freunde":
            # Seit 0.34.240: einladen und beitreten; die Lobby laeuft darunter weiter.
            from .freundeseite import Freunde
            self._menue_zu()
            self.app.schieben(Freunde(self.app, self))
            return
        if schluessel == "einstellungen":
            # Als Szene darueber, wie die Ausruestung: das Gefecht laeuft
            # darunter weiter und bekommt keine Eingaben (pausiert).
            from .menues import Einstellungen
            self._menue_zu()
            self.app.schieben(Einstellungen(self.app))
            return
        if schluessel == "planen":
            self._menue_zu()
            self.planung_oeffnen()
            return
        if schluessel == "shop":
            # Der Demo-Shop (seit 0.34.224); das Gefecht laeuft darunter weiter.
            from .ladenseite import Shop
            self._menue_zu()
            self.app.schieben(Shop(self.app))
            return
        if schluessel == "kino":
            # Alle Zwischensequenzen (seit 0.34.225); die Lobby laeuft darunter weiter.
            from .kinoseite import KinoSeite
            self._menue_zu()
            self.app.schieben(KinoSeite(self.app))
            return
        if schluessel == "kosmetik":
            # Seit 0.34.135 im Spiel (gewuenscht); das Gefecht laeuft darunter
            # weiter, und ein neuer Ton geht von selbst an alle (KosmetikTeil).
            from .kosmetik_bearbeiten import KosmetikBearbeiten
            self._menue_zu()
            self.app.schieben(KosmetikBearbeiten(self.app))
            return
        if schluessel in ("ausruestung", "konto"):
            # Als eigene Szene und nicht als Unterseite: die beiden
            # Masken gehoeren dem Konto, nicht dem Gefecht, und der
            # Einzelspieler oeffnet genau dieselben. Das Gefecht laeuft
            # darunter weiter (Szene.weiterlaufen), sonst faellt die
            # Leitung tot.
            from .menues import Anmeldung, Ausruestung
            self._menue_zu()
            self.app.schieben(Ausruestung(self.app)
                              if schluessel == "ausruestung"
                              else Anmeldung(self.app))
            return
        if not self.ist_gastgeber:
            return
        if schluessel == "teams":
            self.menue_teams = True
            self.menue_zeile = 0
        elif schluessel == "neu":
            self._runde_neu()
            self._runde_aufgebaut()
            self._menue_zu()
        elif schluessel in ("starten", "starten_kos"):
            if self.plan_starten_bald(0, kosmetik=(schluessel == "starten_kos")):
                self._menue_zu()
        elif schluessel == "lobby":
            self._menue_zu()
            self.lobby_betreten()

    # ── Team-Manager (seit 0.34.26) ──────────────────────────────────
    #
    # Gemeldet: "Fuegt dafuer auch einen Team-Manager-Editor fuer den Host
    # hinzu, im Spiel oder vor dem Spiel." Aus der Unterseite MANNSCHAFTEN
    # des Pausenmenues, die bis dahin nur Spieler umsetzen konnte. Jetzt
    # auch: Bots auffuellen, Bots fest in jede Mannschaft (oder ohne
    # Mannschaften dazu), und das schon in der Lobby fuer die naechste
    # Runde. In der Lobby verstellt sie den Plan (der geht an alle), im
    # Gefecht die laufende Runde - sofort, ohne Neustart.

    def _tm_regeln(self) -> dict:
        """Die Regeln, die der Team-Manager zeigt und verstellt."""
        if self.in_lobby:
            return self.plan[0] if self.plan else {}
        return self.regelwerk

    def _tm_teams(self) -> bool:
        if not self.in_lobby:
            return self.mit_teams
        return bool(K.MODI.get(self._tm_regeln().get("modus"), {}).get("teams"))

    def _tm_bots(self) -> bool:
        """Gibt es in der gezeigten Runde ueberhaupt Bots?"""
        if not self.in_lobby:
            return bool(self.regeln.get("beute"))
        return bool(K.MODI.get(self._tm_regeln().get("modus"), {}).get("beute"))

    def _tm_menschen(self) -> list:
        return sorted((k for k in self.kaempfer.values()
                       if not getattr(k, "ist_bot", False)),
                      key=lambda k: k.nummer)

    def _tm_zeilen(self) -> list:
        """Die Zeilen der Tafel: (Art, Wert). Art ist "fuellen", "bots"
        (Wert: Mannschaft, -1 ohne) oder "mensch" (Wert: Nummer)."""
        zeilen = []
        if self._tm_bots():
            zeilen.append(("fuellen", None))
            if self._tm_teams():
                zeilen += [("bots", i) for i in range(len(K.TEAMS["namen"]))]
            else:
                zeilen.append(("bots", -1))
        if self._tm_teams():
            zeilen += [("mensch", k.nummer) for k in self._tm_menschen()]
        return zeilen

    def _tm_setzen(self, schluessel: str, wert) -> None:
        """Eine Bot-Regel setzen: in der Lobby im Plan, sonst sofort."""
        if self.in_lobby:
            self.plan_verstellen(0, schluessel, wert)
            return
        self.regelwerk[schluessel] = wert
        # Auch im Plan, damit die Runde beim naechsten Durchlauf (Schleife)
        # wieder so aussieht.
        if self.plan_laeuft and 0 <= self.plan_pos < len(self.plan):
            self.plan_verstellen(self.plan_pos, schluessel, wert)
        self._bots_fuehren(0.0, sofort=True)

    def tm_verstellen(self, zeile: tuple, schritt: int) -> None:
        """Eine Zeile des Team-Managers einen Schritt weiter (oder zurueck)."""
        if not self.ist_gastgeber:
            return
        art, wert = zeile
        d = self._tm_regeln()
        if art == "fuellen":
            werte = list(K.BOTS["auffuellen"])
            jetzt = int(d.get("bots", 0) or 0)
            i = werte.index(jetzt) if jetzt in werte else 0
            self._tm_setzen("bots", werte[max(0, min(len(werte) - 1, i + schritt))])
        elif art == "bots":
            schluessel = "bots_dazu" if wert < 0 else "bots_t%d" % wert
            jetzt = int(d.get(schluessel, 0) or 0)
            self._tm_setzen(schluessel, max(0, min(K.BOTS["je_team_hoechstens"],
                                                   jetzt + schritt)))
        elif art == "mensch":
            k = self.kaempfer.get(wert)
            if k is None:
                return
            anzahl = len(K.TEAMS["namen"])
            if self.in_lobby:
                # Vor der Runde: AUTOMATISCH, dann jede Mannschaft der Reihe
                # nach. Gilt, sobald die naechste Runde Mannschaften hat.
                wahl = list(range(-1, anzahl))
                jetzt = k.team_wunsch if k.team_wunsch in wahl else -1
                neu = wahl[(wahl.index(jetzt) + schritt) % len(wahl)]
                k.team_wunsch = neu
                k.team_fest = neu >= 0
            else:
                neu = (k.team + schritt) % anzahl
                self._team_setzen(k, neu)
                k.team_wunsch = neu
                k.team_fest = True
                self._bots_fuehren(0.0, sofort=True)

    def tm_text(self, zeile: tuple) -> tuple:
        """(Beschriftung, Wert, Farbe des Werts) einer Zeile."""
        art, wert = zeile
        d = self._tm_regeln()
        if art == "fuellen":
            v = int(d.get("bots", 0) or 0)
            return "AUFFÜLLEN BIS", ("AUS" if not v else "%d SPIELER" % v), K.C_CREAM
        if art == "bots":
            if wert < 0:
                v = int(d.get("bots_dazu", 0) or 0)
                return "BOTS DAZU", ("KEINE" if not v else str(v)), K.C_CREAM
            v = int(d.get("bots_t%d" % wert, 0) or 0)
            return ("BOTS IN %s" % K.TEAMS["namen"][wert],
                    ("KEINE" if not v else str(v)), K.TEAMS["farben"][wert])
        k = self.kaempfer.get(wert)
        if k is None:
            return "", "", K.C_MUTED
        team = k.team_wunsch if self.in_lobby else k.team
        if 0 <= team < len(K.TEAMS["namen"]):
            return k.name, K.TEAMS["namen"][team], K.TEAMS["farben"][team]
        return k.name, "AUTOMATISCH", K.C_MUTED

    def _menue_teams_taste(self, hoch, runter, links, rechts, waehlen) -> None:
        zeilen = self._tm_zeilen()
        if not zeilen:
            self.menue_teams = False
            return
        if hoch or runter:
            self.menue_zeile = (self.menue_zeile
                                + (1 if runter else -1)) % len(zeilen)
            self.app.klaenge.spielen("menue", 0.4)
            return
        if links or rechts or waehlen:
            zeile = zeilen[max(0, min(len(zeilen) - 1, self.menue_zeile))]
            self.tm_verstellen(zeile, -1 if links else 1)
            self.app.klaenge.spielen("menue_ok", 0.5)

    def _team_setzen(self, k, team: int) -> None:
        """Einen Mitspieler in die andere Mannschaft stecken.

        Sofort, nicht erst zur naechsten Runde: der Gastgeber macht das,
        weil es gerade ungleich steht, und dann soll es auch gerade
        gerade werden. Die Fraktion muss mit, sonst schiesst der Mann
        weiter auf seine neuen Leute.
        """
        if not self.mit_teams:
            return
        k.team = max(0, min(len(K.TEAMS["namen"]) - 1, int(team)))
        k.fraktion = self._fraktion_fuer(k.nummer, k.team)
        k.pos.update(self._einstiegsort(k.team, ausser=k))
        k.vorher.update(k.pos)
        k.unverwundbar = self.schutz_zeit

    def _runde_neu(self) -> None:
        """Alles zuruecksetzen und mit den gewuenschten Regeln neu anfangen.

        Der Gastgeber allein entscheidet das, und die Gaeste bekommen die
        neuen Regeln geschickt wie beim Verbinden. Ohne diese Nachricht
        spielten sie die Runde mit den alten weiter.
        """
        # Laeuft noch eine Runde, ist das hier ihr Abbruch: neue Runde,
        # zurueck in die Lobby. Gebucht wird sie trotzdem (_abbruch_buchen).
        self._abbruch_buchen()
        self.wunsch = R.saeubern(self.wunsch, self._umfeld())
        self._regeln_setzen(self.wunsch)
        self._karte_wechseln(self.wunsch["karte"])

        self.marken = ()
        self.teampunkte = [0] * len(K.TEAMS["namen"])
        self.zone_stand = [0.0] * len(self.teampunkte)
        self.zone_halter = -1
        self.runde = 0
        self.runden_gespielt = 0
        self.runde_sieger = -1
        self.runden_pause = 0.0
        self.sieger_team = -1
        self.welle = 0
        self.uf_zuruecksetzen()       # UEBERFALL: die Kolonne kommt im ersten Schritt neu
        self.pause_rest = self.stufe["pause"]
        self.vorbei = False
        self.gewonnen = False
        self._ende_ton_gespielt = False
        self.liste = []
        self.rest = self.ende_wert if self.ende_art == "zeit" else 0.0
        self.runden_alter = 0.0       # seit wann die Runde laeuft (s, seit 0.34.129: FREISCHALTEN)
        self.obere_zeigen = bool(self.app.opt["obere_ebenen"])

        # Alles, was herumliegt oder herumlaeuft, kommt weg: eine neue
        # Runde faengt nicht mit den Granaten der alten an.
        for g in self.gegner_offen:
            g.lebt = False
        self.gegner_offen = []
        for x in list(self.welt.wesen) + list(self.welt.neue):
            # Die Buggys gehoeren zur Karte, nicht zur Runde (seit 0.34.11).
            # Bis dahin wurden sie hier mit weggeraeumt - gleich nachdem
            # der Kartenwechsel sie aufgestellt hatte. Beim Gastgeber
            # waren sie dann weg und standen still, beim Gast standen sie
            # weiter da (gemeldet: "beim Host nicht zu sehen, fahren geht
            # nicht").
            if not isinstance(x, (Kaempfer, Buggy)):
                x.lebt = False
        # Kaputte inklusive: zur neuen Runde stehen alle wieder heil da.
        self._fahrzeuge_neu_aufstellen()
        # Zerstoertes steht wieder (seit 0.34.170); die Gaeste sehen es an
        # der neuen Rundennummer und setzen ebenso zurueck.
        self.welt.kacheln_zuruecksetzen()
        self.kachel_runde = int(getattr(self, "kachel_runde", 0)) + 1
        self._kacheln_gesendet = 0
        self.welt.rauch = []
        self.welt.feuer = []
        self.welt.naegel = []
        self.welt.gas = []
        # Auch die Wirkungen, die noch nicht hinaus sind: sonst knallt
        # bei den Gaesten im ersten Bild der neuen Runde noch die letzte
        # Granate der alten.
        self._wirkung = []
        self.welt.partikel = []
        self.welt.flammen = []
        self.welt.muendungen = []
        # Eine neue Partie faengt bei null an - auch beim Zaehlen.
        self.partie = ""
        self._rundenzeit = 0.0
        self._runde_gebucht = False
        self._zwischenstand = None
        self.endwerte = {}
        for k in self.kaempfer.values():
            k.zaehler_leeren()
            k.opfer = {}
            k.rpg_ablegen()
            self._loadout_anlegen(k)

        # Die Bots der alten Runde gehen; die neue stellt ihre eigenen auf,
        # nachdem die Menschen eingeteilt sind.
        self._bots_alle_weg()
        self._teams_ausgleichen()
        self._einstiegszonen_waehlen()
        for k in self.kaempfer.values():
            k.abschuesse = 0
            k.tode = 0
            k.schlacht_punkte = 0          # Nachschubpunkte gelten je Runde (seit 0.34.98)
        self.__dict__.pop("_ffa_bepunktet", None)   # Startpunkte neu (0.34.216)
        for k in self.kaempfer.values():
            # Bots haben immer begrenzte Munition (seit 0.34.26).
            k.knapp = self.knapp or k.ist_bot
            k.magazine = self.magazine
            k.vorrat = {v: k.vorrat_voll(v) for v in k.waffen}
            if not self.mit_teams:
                k.team = -1
            k.fraktion = self._fraktion_fuer(k.nummer, k.team)
            self._regeln_anlegen(k)
            k.lebt = True
            self._wieder_einsteigen(k)
        if self.ueberfall and self.ist_gastgeber:
            # UEBERFALL (seit 0.34.195): die Kolonne steht, bevor die Runde
            # laeuft, und ROT steigt noch einmal ein - an der Station vor ihr
            # (vorher, ohne Kolonne, an der ersten, mitten in ihr Feuer).
            self.ueberfall_anlegen()
            self._uf_stationen_pruefen()
            for k in list(self.kaempfer.values()):
                if k.team == 0:
                    self._wieder_einsteigen(k)

        if self.in_lobby:
            self._lobby_bestuecken()
        self._bots_fuehren(0.0, sofort=True)
        self._ab_runde_neu()

        if self.ist_gastgeber:
            self.gastgeber.an_alle(dict(self._willkommen(-1, None),
                                        t="neustart"))

    def _start_masken(self) -> None:
        """Einmal beim Betreten: anmelden, und wenn noetig ausruesten.

        Beides **einmal** und beides wegdrueckbar. Wer "OHNE KONTO
        SPIELEN" waehlt, wird nicht wieder gefragt; wer sich ein Loadout
        zusammengestellt hat, auch nicht. Eine Maske, die bei jedem Start
        wieder auftaucht, lernt man wegzuklicken, ohne sie zu lesen - und
        dann haette sie auch gleich wegbleiben koennen.
        """
        if self._masken_durch:
            return
        stapel = getattr(self.app, "stapel", [])
        if self not in stapel or stapel[-1] is not self:
            return
        self._masken_durch = True
        konto = getattr(self.app, "konto", None)
        if konto is None:
            return
        from .menues import Anmeldung, Ausruestung

        def ausruesten(_szene=None):
            # Nur bei "eigenes": bei "eines fuer alle" waehlt der
            # Gastgeber, und die eigene Wahl aendert nichts.
            # In der Lobby nicht (seit 0.34.79 gilt dort auch "eigenes"):
            # wer ankommt, soll erst einmal herumlaufen koennen, und ein
            # Satz ist ohnehin da.
            if (self.loadout_regel == "eigenes" and not self.in_lobby
                    and not konto.loadout_gewaehlt_je):
                self.app.schieben(Ausruestung(self.app))

        if not konto.angemeldet and not konto.werte.get("anmeldung_gefragt"):
            konto.werte["anmeldung_gefragt"] = True
            konto.profil_sichern()
            self.app.schieben(Anmeldung(self.app, danach=ausruesten))
            return
        ausruesten()

    def _wunsch_lesen(self) -> dict:
        """Die Regeln, die gerade gelten, als Ausgangspunkt fuers Menue."""
        return dict(self.regelwerk, karte=self.karte)


    # ---- Bild ----------------------------------------------------------
    def musik_staerke(self):
        """Wie heftig es gerade fuer mich ist, 0 bis 1 - fuer die Spielmusik
        (musik.py, seit 0.34.221). None in der Lobby: dort laeuft die ruhige
        Menuemusik. Schiessen, getroffen werden und Feinde in der Naehe
        heben den Wert; er faellt in gut zehn Sekunden wieder ab."""
        if getattr(self, "in_lobby", False) or self.ich is None:
            return None
        ich, w = self.ich, self.welt
        jetzt = w.zeit
        alt = self.__dict__.get("_musik", None)
        if alt is None:
            alt = self._musik = {"wert": 0.0, "zeit": jetzt, "leben": ich.leben}
        dt = max(0.0, min(0.5, jetzt - alt["zeit"]))
        alt["zeit"] = jetzt
        anstoss = 0.0
        if getattr(ich, "takt", 0.0) > 0.0:
            anstoss += 0.5 * dt                     # schiesst gerade
        if ich.leben < alt["leben"] - 0.5:
            anstoss += 0.25                         # getroffen
        alt["leben"] = ich.leben
        if int(jetzt * 2) != alt.get("zaehl"):
            # Feinde in der Naehe nur zweimal je Sekunde zaehlen - reicht fuer
            # Musik, und w.nahe kostet in einer vollen Kolonne.
            alt["zaehl"] = int(jetzt * 2)
            feinde = 0
            for x in w.nahe(ich.pos, 360, ich.ebene):
                if x is ich or not getattr(x, "lebt", False) or not hasattr(x, "leben"):
                    continue
                if getattr(x, "ist_fahrzeug", False):
                    continue
                if getattr(x, "raus", False) or getattr(x, "ist_puppe", False):
                    continue
                if getattr(x, "fraktion", "") != getattr(ich, "fraktion", ""):
                    feinde += 1
            alt["nah"] = min(1.0, feinde / 6.0)
        boden = alt.get("nah", 0.0) * 0.6
        wert = alt["wert"] + anstoss - dt * 0.09
        alt["wert"] = max(boden, min(1.0, wert))
        return alt["wert"]

    def zeichnen(self, ziel, alpha: float) -> None:
        if getattr(self, "_start_bald", None) is not None:
            self._ladebild(ziel)
            return
        if self.sequenz_zeichnen(ziel, alpha):
            return
        # Beim Gast wird nicht zwischen zwei Rechenschritten ueberblendet,
        # sondern zwischen zwei Meldungen. `vorher` und `pos` eines
        # Mitspielers stehen bei ihm eine Sechzigstelsekunde auseinander,
        # nicht eine Hundertzwanzigstel - mit dem Bildanteil waere die
        # Bewegung nach der halben Zeit fertig und stuende dann still.
        # Genau das sah man als Ruckeln der Mitspieler.
        misch = alpha if self.ist_gastgeber else self.misch(alpha)
        if not self.ist_gastgeber and self.welt is not None:
            # Fuer die Wagen beim Gast (seit 0.34.153, Buggy.zeichenpos).
            self.welt.misch_roh = self.misch_roh(alpha)
            self.welt.paket_takt = self._paket_takt
            self.welt.schritt_alpha = alpha       # der vorhergesagte Wagen (seit 0.34.154)
        # Die Kamera laeuft hier wie dort mit den eigenen Rechenschritten -
        # also mit dem Bildanteil, nicht mit dem Anteil der Meldungen.
        self.kamera.alpha = alpha
        self._greifen_ausrichten()
        # Wem die Kamera folgt, der steht ruhig im Bild (seit 0.34.95,
        # render.Kamera.fest_im_bild) - die eigene Figur oder ihr Wagen.
        fest = []
        self._hoch_korrektur = (0.0, 0.0)
        if self.ich is not None and self._kamera_folgt_mir():
            # Die eigene Figur rechnet der Gast selbst voraus, Schritt fuer
            # Schritt wie die Kamera: also mit dem Bildanteil, nicht mit dem
            # Anteil der Meldungen (seit 0.34.141).
            eigen = alpha if self.__dict__.get("_vh_gezeigt") is not None else misch
            # Beim Gast steht der eigene Wagen nicht in ich.fahrzeug (seit
            # 0.34.153 ueber die Meldung, _gast_wagen) - vorher wurde er dort
            # nie festgehalten.
            wagen = getattr(self.ich, "fahrzeug", None) or self._gast_wagen()
            for w in (self.ich, wagen):
                if w is not None:
                    genau = w.zeichenpos(eigen if w is self.ich else misch)
                    w._zeichen_fest = self.kamera.fest_im_bild(genau)
                    fest.append(w)
                    # Fuer BESTE QUALITAET BEIM ZOOM (seit 0.34.140): um so viel
                    # liegt die Figur auf ganzen Weltpixeln neben ihrer genauen
                    # Stelle - der Wagen, wenn man darin sitzt.
                    self._hoch_korrektur = (genau.x - w._zeichen_fest.x, genau.y - w._zeichen_fest.y)
        self.renderer.vignette_an = self._vignette_an()
        # Zeichnet die Grafikkarte, liegen auch die Hilfsflaechen dort.
        self.renderer._vorrat.grafik = getattr(ziel, "g", None)
        try:
            # Mit BESTE QUALITAET BEIM ZOOM auch ohne Zoom (seit 0.34.141): sonst
            # stand das Bild bei Zoom 1 auf dem groben Raster, ein Spielpixel
            # drei Fensterpixel, und Figur und Wagen sprangen darauf.
            if (abs(self.kamera.zoom - 1.0) < 0.004 and self.sicht_welt() is None
                    and not (self._hochaufloesend_an() and self._ins_fenster(ziel))):
                self._welt_bild(ziel, misch)
            else:
                self._zoom_zeichnen(ziel, misch)
        finally:
            for w in fest:
                w.__dict__.pop("_zeichen_fest", None)
        self._ueberblendung.zeichnen(ziel)
        self._ueberblendung.merken(ziel)
        self._haende_zeichnen(ziel)
        self._namen_zeichnen(ziel)
        self.luft_zeiger_zeichnen(ziel)     # seit 0.34.138
        self._abschleppseile_zeichnen(ziel)  # seit 0.34.138
        self._fahrzeug_balken(ziel)
        self._funk_wellen(ziel)
        self._fahrzeug_hinweis(ziel)
        self._kreispfeil(ziel)
        self._ab_ballpfeil(ziel)
        self._randpfeile(ziel)
        self._erfassung_zeichnen(ziel)
        self._schussfeld_text(ziel)          # seit 0.34.207, im Jagdpanzer
        self._werkzeug_text(ziel)            # seit 0.34.264, KEIN PLATZ
        if self.menue is None:
            # Am Zeiger, also dort, wo man hinschaut (render.Trefferzeichen).
            self.trefferzeichen.zeichnen(ziel, self.app.eingabe.maus)
        if self.marken and not self.vorbei:
            self.marken_zeichnen(ziel)       # seit 0.34.227 (komfort.py)
        # Der rote Rand liegt ueber der Welt, aber unter der Anzeige: die
        # Zahlen sollen lesbar bleiben, auch wenn es einem schlecht geht.
        self.befinden.zeichnen(ziel)
        if self.ich is not None and self.ich.hilft is not None:
            # Blauer Schein am Rand, solange man jemanden aufhilft. Er
            # sagt, warum die Figur gerade nicht laeuft und nicht
            # schiesst - ohne ihn haelt man es fuer einen Haenger.
            opfer = self.kaempfer.get(self.ich.hilft)
            stand = opfer.revive_stand if opfer is not None else 0.0
            self.renderer.randglut(ziel, K.C_TEAL, 0.45 + 0.55 * stand)
        # Die Anzeige bleibt weg, sobald die Runde vorbei ist: Lebensbalken
        # und Hotbar sagen dann nichts mehr, und sie standen quer durch die
        # Siegtafel.
        if not self.vorbei:
            self._ab_mitte_zeichnen(ziel)
            self._anzeige(ziel)
            self.front_leiste(ziel)
            self.stellung_zeichnen(ziel)      # STELLUNG: Welle und Bauzeit oben
            self.uf_zeichnen(ziel)            # UEBERFALL: Ziele, Kolonne, Leben oben
            self.evak_zeichnen(ziel)          # EVAKUIERUNG: Auftrag oben
            self.mk_merken()
            self.mk_zeichnen(ziel)            # MECHKOENIG: Stand oben, Pfeil zum Mech
            self.kv_zeichnen(ziel)            # KONVOI: Fortschritt und Zeit oben
            self.sl_zeichnen(ziel)            # STURMLANDUNG: Masten oben
            self.absprung_hinweis(ziel)       # in der Kapsel: Lenken und Zeit
            self.werfer_karte_zeichnen(ziel)
            self.einstieg_zeichnen(ziel)
            if self.kauf_an:
                if self.belohnung_offen:
                    self.belohnung_zeichnen(ziel)
                elif self.ich is not None and not self.einstieg_offen:
                    SCHRIFT.zeichnen(ziel, "NACHSCHUB %d P  [%s]" % (
                        getattr(self.ich, "schlacht_punkte", 0), self._tastenname("inventar")),
                        10, 30, K.C_AMBER, 1)
            self.funkbild_zeichnen(ziel)
            self.auftakt_warten_zeichnen(ziel)
            self.leistung_zeichnen(ziel)     # seit 0.34.227
        elif not self.schluss_wort_zeichnen(ziel):
            self._endtafel(ziel)
        if self.menue is not None:
            self._menue_zeichnen(ziel)
        if self.versionsfehler is not None:
            self._versionsfehler_zeichnen(ziel)
            return
        # Zuletzt und ueber allem: das Weiss einer Blendgranate. Es liegt
        # auch ueber der Anzeige - geblendet ist geblendet. Darin, wenn der
        # Werfer eines hat, sein Bild (Spielerkosmetik).
        # Barrierefreiheit (seit 0.32, nur bei einem selbst): NUR WEISS und
        # NUR SCHWARZ zeigen eine Flaeche ohne das Bild des Werfers.
        art = self.app.opt["blendung"]
        self.befinden.blendung_zeichnen(
            ziel, (0, 0, 0) if art == "schwarz" else (255, 255, 255))
        if art in ("weiss", "schwarz"):
            self.kos_zeigen = None
        else:
            self._kosmetik_bild_zeichnen(ziel)
        if self._admin_zeile is not None:
            plattform.tastatur_wuenschen((16, 12, K.GAME_W - 32, 28))
            pygame.draw.rect(ziel, (12, 10, 9), (16, 12, K.GAME_W - 32, 28))
            pygame.draw.rect(ziel, K.C_AMBER, (16, 12, K.GAME_W - 32, 28), 1)
            SCHRIFT.zeichnen(ziel, "> " + self._admin_zeile, 24, 21,
                             K.C_CREAM, 1)

    def _raketen_bilder(self) -> set:
        """Die Bildnamen aller Raketen (fuer die Rauchfahne beim Gast)."""
        menge = self.__dict__.get("_raketen_bilder_menge")
        if menge is None:
            menge = {"flugrakete"}
            for d in K.WAFFEN.values():
                if d.get("art") == "rakete" and d.get("bild"):
                    menge.add(d["bild"])
            self._raketen_bilder_menge = menge
        return menge

    def _rauchspuren_zeichnen(self, ziel, misch: float) -> None:
        """Die Rauchfahnen hinter den Raketen (seit 0.34.193, rauchspur.py).
        Jede Seite baut sie aus den Raketen, die sie zeichnet: der
        Gastgeber aus der Welt, der Gast aus den gemeldeten Fluegen."""
        spuren = self.__dict__.get("_rauchspuren")
        if spuren is None:
            spuren = self._rauchspuren = Rauchspuren()
        raketen = []
        if self.ist_gastgeber:
            for w in self.welt.wesen:
                if isinstance(w, Rakete) and w.lebt and getattr(w, "flug", 0.0) <= 0.0:
                    p = w.zeichenpos(misch)
                    raketen.append((w.kennung, p.x, p.y - w.luft_hub, w.ebene))
        else:
            bilder = self._raketen_bilder()
            for (x, y, _w, ebene, name, hoehe, kennung, vx, vy) in self._fremde_schuesse:
                if kennung and kennung > 0 and hoehe <= 0 and name in bilder:
                    x, y = self._gemischt(x, y, vx, vy, misch)
                    raketen.append((kennung, x, y, ebene))   # schon mit der Hoehe
        # Die Raketen der Kampfhelis (seit 0.34.201): wo sie im letzten Bild
        # standen (luft._kampfheli_schuesse_zeichnen), auf der gezeigten Ebene.
        heli = self.__dict__.get("_heli_raketen_punkte")
        if heli:
            raketen.extend((kennung, x, y, self.blick) for kennung, x, y in heli)
            heli.clear()
        spuren.fuehren(self._zeit, raketen)
        spuren.zeichnen(ziel, self.kamera.ecke, self._zeit, self.blick)

    def _drohnen_zeichnen(self, ziel, misch: float) -> None:
        """Alles, was hoch oben fliegt, ueber allen Ebenen (seit 0.34.96)."""
        ecke = self.kamera.ecke
        r = self.renderer
        if self.ist_gastgeber:
            for w in self.welt.wesen:
                if (getattr(w, "hoch_oben", False) and w.lebt and w.bild
                        and not getattr(w, "ist_fahrzeug", False)):      # Fahrzeuge: luft.py
                    r.hoch_oben_zeichnen(ziel, w.bild, w.zeichenpos(misch) - ecke, w.winkel)
        else:
            for (x, y, winkel, _eb, bild, _a, _kn, _h, _s) in getattr(self, "_fremde_geraete", ()):
                if bild.startswith("teil_drohne"):
                    r.hoch_oben_zeichnen(ziel, bild, pygame.Vector2(x - ecke.x, y - ecke.y), winkel)


    def _mein_wagen(self):
        """Der Wagen, in dem man sitzt - beim Gast aus der Meldung (wer faehrt)."""
        ich = self.ich
        if ich is None or not getattr(ich, "im_fahrzeug", False):
            return None
        wagen = getattr(ich, "fahrzeug", None) or getattr(ich, "mitfahrt", None)
        if wagen is None:
            for b in self.fahrzeuge:
                if getattr(b, "fahrer_nummer", -2) == ich.nummer:
                    return b
        return wagen

    def _welt_bild(self, ziel, misch: float) -> None:
        """Alles, was in Weltkoordinaten liegt: die Welt, beim Gast die
        gemeldeten Wesen, Ziellinie und Streukegel."""
        # Beim Gast kommt, was er nur gemeldet bekommt, an dieselben Stellen
        # der Zeichenfolge wie beim Gastgeber - Gegner vor die Mauern,
        # Geschosse dahinter mit Sichtpruefung, Balken obenauf. Bis 0.34.4
        # lag alles davon ueber der ganzen Welt, auch ueber Mauern und
        # Plateaus.
        gast = not self.ist_gastgeber
        # Gestell, Mast und Beifahrer je Ebene (seit 0.34.146, luft.py).
        self.renderer.fahrzeug_aufbauten = (
            lambda f, i, e, d: self.fahrzeug_aufbauten_zeichnen(f, i, e, d, misch))
        self.renderer.fahrzeug_aufbau_einzeln = (
            lambda f, b, m: self.fahrzeug_aufbau_einzeln(f, b, m, misch))
        self.renderer.fremde_wesen = (lambda i: self._fremde_wesen(i, misch)) if gast else None
        try:
            self.renderer.welt_zeichnen(
                ziel, self.welt, self.kamera, misch,
                self.blick_hoehe, blick=self.blick,
                boden=self._kreis_zeichnen,
                oben_aus=not self.obere_zeigen,
                luft=(lambda f, i, e: self._fremde_luft(f, i, e, misch)) if gast else None,
                anzeige=(lambda f, i, e: self._fremde_anzeige(f, i, e, misch)) if gast else None)
        finally:
            self.renderer.fahrzeug_aufbauten = None
            self.renderer.fremde_wesen = None
            self.renderer.fahrzeug_aufbau_einzeln = None
        if self.renderer.nur_inhalt_in is not None:
            # Im Nebel steht nichts davon (_zoom_zeichnen nimmt es wieder weg).
            e = self.kamera.ecke
            ziel.set_clip(self.renderer.nur_inhalt_in.move(-int(e.x), -int(e.y)))
        if gast:
            self._fremde_fallende(ziel, misch)
        self._rauchspuren_zeichnen(ziel, misch)
        self._drohnen_zeichnen(ziel, misch)
        self._luftfahrzeuge_zeichnen(ziel, misch)
        self._raketen_zeichnen(ziel)
        self.absprung_zeichnen(ziel, misch)         # Kapseln im Fall (seit 0.34.182)
        if self.schlacht or self.__dict__.get("nachschub_an"):
            self.ueberfluege_zeichnen(ziel)
            self.abwuerfe_zeichnen(ziel, misch)
            self.napalm_bomben_zeichnen(ziel)       # seit 0.34.130
            schlaege.zeichnen(self, ziel)           # Heilfeld, Atomschlag (seit 0.34.220)
        if self.welt.atompilze:
            atompilz.zeichnen(self.welt, ziel, self.kamera.ecke)      # seit 0.34.228, ueber allem
        schlaege.blitz_zeichnen(self, ziel)         # der Blitz des Atomschlags (seit 0.34.220)
        # Ziellinie und Streukegel nicht, solange man ein Medkit anlegt:
        # dann schiesst man nicht, und eine Linie saehe aus, als ob.
        if not self.__dict__.get("_zielhilfen_spaeter"):
            self._zielhilfen_zeichnen(ziel)
            self._schussfeld_zeichnen(ziel)
        self._werkzeug_vorschau(ziel)       # was C in der Hand hat (werkzeug.py)

    def _schussfeld_zeichnen(self, ziel) -> None:
        """Im Jagdpanzer (seit 0.34.207): sein Schwenkbereich als zwei Linien
        vor der Wanne, mit einem Bogen dazwischen, das Rohr als hellere Linie
        bis auf die Hoehe des Zeigers, dort ein Ring in der Farbe des
        Zustands; der Text dazu steht am Zeiger (_schussfeld_text). Gemeldet:
        "man scoped irgendwo hin, schiesst, aber der Jagdpanzer schiesst ganz
        woanders hin"."""
        wagen = self._schussfeld_wagen()
        if wagen is None:
            return
        ich = self.ich
        f = wagen.werte
        sf = f["schussfeld"]
        ecke = self.kamera.ecke
        mitte = wagen.aufbau_mitte()
        zeiger = self.app.eingabe.ziel_welt(self.kamera, ich.pos)
        weite = max(sf["bogen"] + 20.0, min(K.FAHRZEUG_WAFFEN[f["kanone"]]["reichweite"],
                                           mitte.distance_to(zeiger) + 40.0))
        lage = wagen.schussfeld_lage(zeiger)
        farbe = {"bereit": sf["bereit"], "richtet": sf["richtet"]}.get(lage, sf["ausserhalb"])
        linie = self.renderer._linie
        linie.fill((0, 0, 0, 0))
        a = mitte - ecke
        for vz in (-1, 1):
            b = a + pygame.Vector2(weite, 0).rotate(wagen.winkel + f["schwenk"] * vz)
            pygame.draw.line(linie, (*sf["linie"], sf["deckung"]), a, b, 1)
        # Der Bogen: dort sieht man auf einen Blick, wie schmal das Feld ist.
        punkte = [a + pygame.Vector2(sf["bogen"], 0).rotate(wagen.winkel + w_)
                  for w_ in range(-int(f["schwenk"]), int(f["schwenk"]) + 1, 2)]
        if len(punkte) >= 2:
            # Der Bogen in der Farbe des Zustands: liegt der Zeiger draussen,
            # leuchtet das Feld rot.
            pygame.draw.lines(linie, (*farbe, min(255, sf["deckung"] + 60)), False, punkte, 2)
        # Das Rohr: wohin der naechste Schuss geht.
        rohr = a + pygame.Vector2(min(weite, mitte.distance_to(zeiger)), 0).rotate(wagen.aufbau)
        pygame.draw.line(linie, (*sf["rohr"], 150), a + pygame.Vector2(f["muendung"], 0).rotate(wagen.aufbau),
                         rohr, 1)
        pygame.draw.circle(linie, (*farbe, 230), (int(rohr.x), int(rohr.y)), 3, 1)
        ziel.blit(linie, (0, 0))

    def _schussfeld_wagen(self):
        """Der Jagdpanzer, den man selbst faehrt - sonst None."""
        ich = self.ich
        if ich is None or not ich.lebt or ich.am_boden or self.blick != ich.ebene:
            return None
        wagen = self._mein_wagen()
        if wagen is None or wagen.art != "jagdpanzer" or wagen.kaputt:
            return None
        if getattr(ich, "fahrzeug", None) is not wagen and getattr(wagen, "fahrer_nummer", -2) != ich.nummer:
            return None
        return wagen

    def _schussfeld_text(self, ziel) -> None:
        """Der Zustand am Zeiger, in Bildpunkten (nach dem Zoom - so bleibt
        er lesbar, wie weit man auch hinausschaut)."""
        wagen = self._schussfeld_wagen()
        if wagen is None or self.menue is not None:
            return
        sf = wagen.werte["schussfeld"]
        zeiger = self.app.eingabe.ziel_welt(self.kamera, self.ich.pos)
        lage = wagen.schussfeld_lage(zeiger)
        farbe = {"bereit": sf["bereit"], "richtet": sf["richtet"]}.get(lage, sf["ausserhalb"])
        text = {"bereit": "BEREIT", "richtet": "RICHTET AUS"}.get(lage, "WANNE DREHEN")
        q = self.kamera.zu_bild(zeiger)        # auch mit dem Stick dort, wo gezielt wird
        SCHRIFT.zeichnen(ziel, text, int(q.x), int(q.y) + 12, farbe, 1, ausrichtung="mitte")

    def _eigene_waffe_im_wagen(self) -> bool:
        """Zeigt die Anzeige die eigene Waffe (Streukegel, Ziellinie, Munition)?
        Zu Fuss ja; im Fahrzeug nur, wer hinten aufsitzt oder im Beiwagen
        sitzt und mit ihr schiesst (seit 0.34.140, gemeldet: "das Scope und
        die Munition sollen im Fahrzeug nicht mehr angezeigt werden") - am
        Steuer schiesst man mit dem Wagen oder gar nicht."""
        ich = self.ich
        return ich is None or not getattr(ich, "im_fahrzeug", False) or self._ist_mitfahrer(ich)

    def _zielhilfen_zeichnen(self, ziel) -> None:
        if (self.ich is not None and self.ich.lebt and not self.ich.am_boden
                and self.blick == self.ich.ebene and self.ich.heilt_rest <= 0
                and self._eigene_waffe_im_wagen() and not self.werkzeug_in_hand()):
            self.renderer.zielhilfen(ziel, self.welt, self.kamera, self.ich)
            self.renderer.tracer(ziel, self.welt, self.kamera, self.ich)

    # ---- Sichtweite und Nebel -------------------------------------------
    def zoom_grenzen(self) -> tuple:
        """(hoechster Zoom, klar bis) gerade jetzt (seit 0.34.135): mehr
        im aufgebauten Funkwagen und im fliegenden Tragschrauber (K.ZOOM
        fahrzeug), sonst K.ZOOM hoechst und klar."""
        z = K.ZOOM
        hoechst, klar = z["hoechst"], z["klar"]
        ich = self.ich
        if ich is not None and ich.lebt and getattr(ich, "im_fahrzeug", False):
            b = self._mein_wagen()
            regel = z["fahrzeug"].get(b.art) if b is not None and not b.kaputt else None
            if regel is not None and (
                    (regel[2] == "aufgebaut" and getattr(b, "phase", 0) == 2)
                    or (regel[2] == "luft" and getattr(b, "in_der_luft", False))):
                hoechst, klar = max(hoechst, regel[0]), max(klar, regel[1])
        if self._pilz_im_blick():
            klar = max(klar, K.ATOMPILZ["zoom"])
        return hoechst, klar

    def _pilz_im_blick(self) -> bool:
        """Waechst gerade ein Atompilz in der Naehe (seit 0.34.228)? Dann geht
        das Bild von selbst so weit hinaus wie das Mausrad: wer rechtzeitig aus
        dem Kreis gelaufen ist, saehe sonst nur den Rand der Staubwolke."""
        if not self.welt.atompilze or self.ich is None:
            return False
        p = atompilz.frisch(self.welt)
        return p is not None and self.ich.pos.distance_to((p.x, p.y)) < K.ATOMPILZ["zoom_weite"]

    def _zum_pilz_ruecken(self, dt: float) -> None:
        """Solange der Pilz waechst, rueckt das Bild ein Stueck zu ihm hin -
        die Kappe steht weit ueber dem Einschlag und laege sonst oft ausserhalb
        des Bildes. Die eigene Figur bleibt dabei immer im Bild."""
        soll = pygame.Vector2()
        if self._pilz_im_blick() and self.ich is not None and not self.scope_an():
            p, (hx, hy) = atompilz.frisch(self.welt), K.ATOMPILZ["rueckt"]
            weg = pygame.Vector2(p.x, p.y - K.ATOMPILZ["hoehe"] * 0.7) - self.ich.pos
            soll.update(max(-hx, min(hx, weg.x * 0.5)), max(-hy, min(hy, weg.y * 0.6)))
        ist = self.__dict__.get("_pilz_versatz")
        if ist is None:
            if not soll:
                return
            ist = self._pilz_versatz = pygame.Vector2()
        ist += (soll - ist) * min(1.0, K.ATOMPILZ["rueckt_tempo"] * dt)
        if not soll and ist.length() < 0.5:
            self._pilz_versatz = None
            return
        self._kamera_versatz = pygame.Vector2(self._kamera_versatz or (0, 0)) + ist

    def _zoom_begrenzen(self) -> None:
        """Faellt die Erlaubnis weg (Funkwagen faehrt los, Tragschrauber
        landet), springt der Zoom auf die hoechste erlaubte Stufe zurueck;
        kommt sie dazu, zoomt das Bild einmal so weit hinaus."""
        hoechst, _klar = self.zoom_grenzen()
        vorher = self.__dict__.get("_zoom_hoechst_vorher", K.ZOOM["hoechst"])
        self._zoom_hoechst_vorher = hoechst
        erlaubt = [x for x in K.ZOOM["stufen"] if x <= hoechst + 1e-6]
        if hoechst > vorher + 1e-6 and hoechst > K.ZOOM["hoechst"] + 1e-6:
            self.zoom_ziel = erlaubt[-1]
        elif self.zoom_ziel > hoechst + 1e-6:
            self.zoom_ziel = erlaubt[-1]

    def zoom_stufe(self, schritt: int) -> None:
        """Eine Stufe weiter oder naeher (Mausrad), seit 0.34.135 nur bis
        zur Grenze des Augenblicks (zoom_grenzen)."""
        hoechst, _klar = self.zoom_grenzen()
        stufen = [x for x in K.ZOOM["stufen"] if x <= hoechst + 1e-6]
        jetzt = min(range(len(stufen)), key=lambda i: abs(stufen[i] - self.zoom_ziel))
        self.zoom_ziel = stufen[max(0, min(len(stufen) - 1, jetzt + schritt))]

    def _sicht_mitte(self, klar: float = 1.0) -> pygame.Vector2:
        """Wo das klare Bild (Zoom `klar`) jetzt stuende - dieselbe Rechnung
        wie Kamera.schritt, nur mit dieser Groesse."""
        if self.ich is None:
            return pygame.Vector2(self.kamera.pos)
        k = K.KAMERA
        vor = pygame.Vector2(self._kamera_versatz) / (1.0 - k["maus_zug"])
        if vor.length() > k["maus_max"]:
            vor.scale_to_length(k["maus_max"])
        m = self.ich.pos + vor * k["maus_zug"]
        e = self.welt.ebene(self.ich.ebene)
        for achse, bild, karte in ((0, K.GAME_W * klar, e.pixel_breite),
                                   (1, K.GAME_H * klar, e.pixel_hoehe)):
            if karte > bild:
                m[achse] = max(bild / 2, min(karte - bild / 2, m[achse]))
            else:
                m[achse] = karte / 2
        return m

    def sicht_welt(self) -> pygame.Rect | None:
        """Was klar zu sehen ist, in Weltpixeln - ausserhalb liegt der
        Nebel. Seit 0.34.95 mehr als das normale Bild (K.ZOOM klar,
        gemeldet: auf grossen Karten mit vielen Bots sah man nur, was
        direkt neben einem stand). None, wenn nichts im Nebel liegt."""
        if self.mit_ball:
            # AUTOBALL ist Sport, kein Versteckspiel: wer weiter wegzoomt,
            # soll Ball und Wagen auch sehen.
            return None
        klar = self.zoom_grenzen()[1]
        if self.kamera.zoom <= klar + 0.004 and not self.scope_an():
            return None
        mitte = self._sicht_mitte(klar)
        r = pygame.Rect(0, 0, int(round(K.GAME_W * klar)), int(round(K.GAME_H * klar)))
        r.center = (round(mitte.x), round(mitte.y))
        return r

    def scope_an(self) -> bool:
        """Schaut man gerade durchs Zielfernrohr (seit 0.34.96)? Rechte
        Maustaste mit einer Waffe, die eines hat. Dann liegt auch bei
        Zoom 1 alles ausser dem klaren Bereich um die Figur im Nebel -
        sonst saehe man mit dem weit vorgelaufenen Bild durch Waende."""
        ich = self.ich
        if ich is None or not ich.lebt or ich.am_boden or self.pausiert:
            return False
        if self._feuer_sperre or self.werkzeug_in_hand():
            return False                # die rechte Taste brach gerade etwas ab (werkzeug.py)
        if ich.im_fahrzeug:
            # Der Jagdpanzer hat eines (seit 0.34.107, K.JAGDPANZER).
            wagen = self._mein_wagen()
            if wagen is None or not wagen.werte.get("zielfernrohr") or wagen.kaputt:
                return False
        elif not K.WAFFEN.get(ich.waffe_name, {}).get("scope"):
            return False
        return bool(self.app.eingabe.gehalten("zweit"))

    def scope_ende(self):
        """Wohin der Blick durchs Zielfernrohr reicht: bis zum Mauszeiger,
        aber nicht durch Mauern oder Fahrzeuge."""
        ich = self.ich
        # Beim Gast steht der eigene Wagen nicht an der Figur (ich.fahrzeug ist
        # leer): bis 0.34.234 versperrte er ihm selbst den Blick, und die Linse
        # des Jagdpanzers klebte am Panzer.
        mein = self._mein_wagen()
        # Der eigene Mauspunkt (beim Gast ist ich.ziel eine Netzrunde alt).
        weg = self.app.eingabe.ziel_welt(self.kamera, ich.pos) - ich.pos
        weit = weg.length()
        if weit < 1.0:
            return pygame.Vector2(ich.pos)
        richtung = weg / weit
        ende = self.welt.strahl(ich.pos, richtung, weit, ich.ebene)
        schritt = 12.0
        n = int(ich.pos.distance_to(ende) / schritt)
        for i in range(1, n + 1):
            p = ich.pos + richtung * (i * schritt)
            for b in self.fahrzeuge:
                if b.ebene == ich.ebene and b is not mein and not b.kaputt \
                        and b.beruehrt(p, 2.0):
                    return p
        return ende

    def _scope_linse(self, lw, misch: float, bild_sicht) -> None:
        """Der klare Kreis um den Endpunkt des Blicks, auch im Nebel."""
        s = K.SCOPE
        ecke = self.kamera.ecke
        mitte = self.scope_ende() - ecke
        r = int(s["linse"])
        rect = pygame.Rect(int(mitte.x) - r, int(mitte.y) - r, 2 * r, 2 * r)
        rect = rect.clip(lw.get_rect())
        if rect.width <= 0 or rect.height <= 0:
            return
        if not bild_sicht.contains(rect) and hasattr(lw, "schleier"):
            # Auf der Grafikkarte: die klare Welt auf eine zweite Flaeche, davon
            # nur den Kreis auflegen.
            linse = lw.g.vorrat("linse", lw.get_size(), tiefe=True)
            linse.fill(K.C_VOID)
            linse.set_clip(rect)
            self._zielhilfen_spaeter = True
            try:
                self._welt_bild(linse, misch)
            finally:
                linse.set_clip(None)
                self._zielhilfen_spaeter = False
            lw.g.kreis_auflegen(lw, linse, (int(mitte.x), int(mitte.y)), r)
        elif not bild_sicht.contains(rect):
            alt = lw.subsurface(rect).copy().convert_alpha()
            lw.set_clip(rect)
            self._zielhilfen_spaeter = True
            try:
                self._welt_bild(lw, misch)
            finally:
                lw.set_clip(None)
                self._zielhilfen_spaeter = False
            # Ausserhalb des Kreises wieder der Nebel von vorher.
            pygame.draw.circle(alt, (0, 0, 0, 0), (int(mitte.x) - rect.x, int(mitte.y) - rect.y), r)
            lw.blit(alt, rect.topleft)
        pygame.draw.circle(lw, s["ring"], (int(mitte.x), int(mitte.y)), r, 2)
        f = s["fadenkreuz"]
        mx, my = int(mitte.x), int(mitte.y)
        pygame.draw.line(lw, f, (mx - r + 6, my), (mx - 6, my))
        pygame.draw.line(lw, f, (mx + 6, my), (mx + r - 6, my))
        pygame.draw.line(lw, f, (mx, my - r + 6), (mx, my - 6))
        pygame.draw.line(lw, f, (mx, my + 6), (mx, my + r - 6))

    def im_licht(self, pos) -> bool:
        """Liegt der Weltpunkt ausserhalb des Nebels?"""
        r = self.sicht_welt()
        return r is None or r.collidepoint(pos.x, pos.y)

    def _zoom_zeichnen(self, ziel, misch: float) -> None:
        """Die Welt mit Zoom: groesser zeichnen, Nebel, verkleinern.

        1. Auf eine Flaeche in Zoomgroesse, mit dem Renderer auf dieser
           Groesse - die Kamera rechnet mit derselben (Kamera.zoom).
        2. Weiter weg als klar (K.ZOOM klar): das Gelaende ueberall, Figuren
           und Wirkungen beschnitten auf den klaren Bereich, darum herum der
           Nebel. Was draussen steht, wird also gar nicht erst gezeichnet;
           der Nebel verbirgt nicht nur, er ist leer.
        3. Auf 640 x 360 bringen: verkleinert weich, vergroessert hart.
           Die Vignette kommt erst danach, auf das fertige Bild.
        """
        z = self.kamera.zoom
        groesse = (max(1, int(round(K.GAME_W * z))), max(1, int(round(K.GAME_H * z))))
        # Abtastraster an der Welt (seit 0.34.77, wie render._tiefen_plan): die
        # Ecke rastet auf ein Vielfaches von q ein, nach dem Leinwand und
        # Bild wieder zusammenpassen, der Rest wird ein ganzer Pixel Versatz
        # beim Auflegen. Vorher fiel beim Skalieren jedes Bild ein anderes
        # Muster aus der Textur, und beim Umschauen flimmerte alles.
        sicht = self.sicht_welt()
        qx = groesse[0] // math.gcd(groesse[0], K.GAME_W)
        qy = groesse[1] // math.gcd(groesse[1], K.GAME_H)
        kam = self.kamera
        kamera_vorher = pygame.Vector2(kam.pos)
        # Die ungerundete Ecke (seit 0.34.138): fuer BESTE QUALITAET BEIM ZOOM
        # wird die Leinwand genau dort ins Fenster gelegt, ohne Raster.
        _m = kam.mitte
        ecke_genau = (_m.x - kam.breite / 2 + kam.versatz.x, _m.y - kam.hoehe / 2 + kam.versatz.y)
        ziel_groesse, versatz = (K.GAME_W, K.GAME_H), (0, 0)
        hoch = self._hochaufloesend_an() and self._ins_fenster(ziel)
        if hoch:
            # Fuer BESTE QUALITAET kein Einrasten (seit 0.34.141): die Leinwand
            # sprang dabei um bis zu 11 Weltpixel, mit ihr die Perspektive der
            # Figuren - gemessen zitterte die eigene Figur bei Zoom 1,75 um
            # 1,6 Fensterpixel je Bild. Dafuer rundum `rand` Pixel mehr, damit
            # die genau gelegte Leinwand den Ausschnitt immer ganz deckt.
            m = K.TIEFENRASTER["hoch_rand"]
            e = kam.ecke
            for _ in range(3):
                jetzt = kam.ecke
                if (jetzt.x, jetzt.y) == (e.x - m, e.y - m):
                    break
                kam.pos.x += e.x - m - jetzt.x
                kam.pos.y += e.y - m - jetzt.y
            if (kam.ecke.x, kam.ecke.y) == (e.x - m, e.y - m):
                bx, by = K.GAME_W / groesse[0], K.GAME_H / groesse[1]
                versatz = (round(m * bx), round(m * by))
                groesse = (groesse[0] + 2 * m, groesse[1] + 2 * m)
                ziel_groesse = (K.GAME_W + round(2 * m * bx), K.GAME_H + round(2 * m * by))
            else:
                kam.pos.update(kamera_vorher)
        elif max(qx, qy) <= K.TIEFENRASTER["groesstes"]:
            e = kam.ecke
            ex0, ey0 = (int(e.x) // qx) * qx, (int(e.y) // qy) * qy
            for _ in range(3):                  # round() rundet halbe zur geraden Zahl
                jetzt = kam.ecke
                if (jetzt.x, jetzt.y) == (ex0, ey0):
                    break
                kam.pos.x += ex0 - jetzt.x
                kam.pos.y += ey0 - jetzt.y
            if (kam.ecke.x, kam.ecke.y) == (ex0, ey0):
                bx, by = K.GAME_W / groesse[0], K.GAME_H / groesse[1]
                versatz = (round((e.x - ex0) * bx), round((e.y - ey0) * by))
                groesse = (groesse[0] + qx, groesse[1] + qy)
                ziel_groesse = (K.GAME_W + round(qx * bx), K.GAME_H + round(qy * by))
            else:
                kam.pos.update(kamera_vorher)
        abwarten = getattr(self.app, "hoch_abwarten", None)
        if abwarten is not None:
            abwarten()                    # liest noch jemand aus der Leinwand?
        r = self.renderer
        lw = self._leinwand = r._vorrat.holen("leinwand", groesse, 0, ziel)
        r.groesse, r.vignette_an = groesse, False
        ecke_lw = pygame.Vector2(kam.ecke)
        try:
            lw.fill(K.C_VOID)
            if sicht is None:
                self._welt_bild(lw, misch)
            else:
                ecke = self.kamera.ecke
                bild_sicht = sicht.move(-int(ecke.x), -int(ecke.y))
                # Alles in einem Durchgang (seit 0.34.241, gemeldet: "wenn man
                # rauszoomt, fallen die FPS von 80 auf unter 30"): das Gelaende
                # ueberall, alles andere nur im klaren Bereich
                # (Renderer.nur_inhalt_in), zuletzt der Nebel um ihn herum.
                # Vorher lief ab der Stufe mit Nebel das ganze Gelaende zweimal.
                # Die eigene Ziellinie und der Streukegel reichen in den Nebel
                # (seit 0.34.96, gemeldet): sie zeigen nichts, was dort steht.
                self._zielhilfen_spaeter = True
                r.nur_inhalt_in = sicht
                try:
                    self._welt_bild(lw, misch)
                finally:
                    r.nur_inhalt_in = None
                    lw.set_clip(None)
                    self._zielhilfen_spaeter = False
                # Der Nebel: ein schmales, einmal gefuelltes Band, nur in vier
                # Streifen um das klare Bild aufgelegt. Schmal (seit 0.34.241),
                # weil es ueberall dieselbe Farbe ist: ein Band in voller
                # Bildgroesse musste jedes Bild ganz aus dem Speicher kommen.
                b, h = groesse
                band = 16
                if self._nebel is None or self._nebel.get_width() < b:
                    self._nebel = pygame.Surface((max(b, int(K.GAME_W * max(K.ZOOM["stufen"])) + 8), band),
                                                 pygame.SRCALPHA)
                    self._nebel.fill(K.ZOOM["nebel"])
                s = bild_sicht.clip(pygame.Rect(0, 0, b, h))
                for streifen in (pygame.Rect(0, 0, b, s.top),
                                 pygame.Rect(0, s.bottom, b, h - s.bottom),
                                 pygame.Rect(0, s.top, s.left, s.height),
                                 pygame.Rect(s.right, s.top, b - s.right, s.height)):
                    if streifen.width > 0 and streifen.height > 0:
                        lw.blits([(self._nebel, (streifen.left, y),
                                   (0, 0, streifen.width, min(band, streifen.bottom - y)))
                                  for y in range(streifen.top, streifen.bottom, band)], False)
                if self.scope_an():
                    self._scope_linse(lw, misch, bild_sicht)
                self._zielhilfen_zeichnen(lw)
                pygame.draw.rect(lw, K.ZOOM["nebel_rand"], bild_sicht.inflate(2, 2), 1)
        finally:
            r.groesse, r.vignette_an = (K.GAME_W, K.GAME_H), self._vignette_an()
            kam.pos.update(kamera_vorher)
        if r._vorrat.grafik is not None:
            # Die Grafikkarte vergroessert die Leinwand beim Zusammensetzen
            # (Grafik.zusammensetzen), an ihre genaue Stelle - siehe unten.
            kx, ky = getattr(self, "_hoch_korrektur", (0.0, 0.0))
            ziel.g.welt_zeigen(lw, ((ecke_lw.x - ecke_genau[0] + kx) / z,
                                    (ecke_lw.y - ecke_genau[1] + ky) / z), z)
            if self._vignette_an():
                ziel.blit(r._vignette, (0, 0))
            return
        lage = (-versatz[0], -versatz[1])
        hoch_aus_fenster = self._hochaufloesend_an() and ziel is getattr(self.app, "flaeche", None)
        if z > 1.0 and not hoch_aus_fenster:
            ziel.blit(pygame.transform.smoothscale(lw, ziel_groesse), lage)
        else:
            ziel.blit(pygame.transform.scale(lw, ziel_groesse), lage)
        if self._vignette_an():
            ziel.blit(r._vignette, (0, 0))
        if self._hochaufloesend_an() and ziel is getattr(self.app, "flaeche", None):
            # Das Fenster legt die Leinwand selbst auf (core.App.ausgeben),
            # in voller Aufloesung; `flach` ist das Weltbild auf 640 x 360,
            # um nachher zu erkennen, was die Anzeige darueber gemalt hat.
            # Die Leinwand wird um den Rest der eigenen Figur verschoben (seit
            # 0.34.140, gemeldet: "die Figuren bewegen sich weiter komisch,
            # wenn ich weiter rauszoome"). Die Figur kann auf der Leinwand nur
            # auf ganzen Weltpixeln stehen, ein Weltpixel sind hier mehrere
            # Fensterpixel - lag die Leinwand genau, sprang sie darum je Bild
            # bis zu einem halben Weltpixel. So steht sie genau, und die Welt
            # rastet um sie herum ein wie ohne Zoom.
            kx, ky = getattr(self, "_hoch_korrektur", (0.0, 0.0))
            fest = getattr(self.ich, "_zeichen_fest", None) if self.ich is not None else None
            flach = self.__dict__.get("_flach_puffer")
            if flach is None or flach.get_size() != ziel.get_size():
                flach = self._flach_puffer = ziel.copy()
            else:
                flach.blit(ziel, (0, 0))
            self.app.welt_hoch = {"leinwand": lw, "zoom": z, "flach": flach,
                                  "ecke": ((ecke_lw.x - ecke_genau[0] + kx) / z,
                                           (ecke_lw.y - ecke_genau[1] + ky) / z),
                                  # Wo die eigene Figur auf der Leinwand steht (fuer die Probe).
                                  "figur": None if fest is None else ((fest.x - ecke_lw.x) / z,
                                                                      (fest.y - ecke_lw.y) / z)}
            vorziehen = getattr(self.app, "hoch_vorziehen", None)
            if vorziehen is not None:
                vorziehen(self.app.welt_hoch)          # seit 0.34.241, neben der Anzeige her

    def _ins_fenster(self, ziel) -> bool:
        """Kommt `ziel` so ins Fenster (und nicht in ein Bild dafuer, etwa eine
        Aufnahme)?"""
        return ziel is getattr(self.app, "flaeche", None) or self.renderer._vorrat.grafik is not None

    def _hochaufloesend_an(self) -> bool:
        """BESTE QUALITAET BEIM ZOOM (GRAFIK, seit 0.34.138)."""
        if self.renderer._vorrat.grafik is not None:
            return True                  # auf der Grafikkarte immer, dort kostet es nichts
        if getattr(self.app, "grafik", None) is not None:
            return False                 # OPENGL an, aber dieses Bild malt der Prozessor
        try:
            # Mit der Grafikkarte nur, wenn ihr Renderer die Welt aufnimmt
            # (seit 0.34.148, core.App._gpu_ausgeben).
            return bool(self.app.opt["zoom_hochaufloesend"]) and (
                not getattr(self.app, "gpu", False) or self.app.__dict__.get("gpu_renderer") is not None)
        except (KeyError, TypeError, AttributeError):
            return False

    def _vignette_an(self) -> bool:
        """Die dunklen Ecken - seit 0.32 haengen sie am Schalter in GRAFIK.

        Der Schalter stand seit 0.12 im Menue und hing an nichts; die
        Ecken wurden immer gezeichnet.
        """
        try:
            return bool(self.app.opt["vignette"])
        except (KeyError, TypeError, AttributeError):
            return True

    def _spulen_zeichnen(self, flaeche, ebene: int, ecke) -> None:
        """Das Feld eines aufgebauten Spulenwagens (seit 0.34.110): ein
        Kranz am Boden, beim Aufbauen duenn, aktiv pulsierend, mit dem Rest
        als Bogen."""
        for b in self.fahrzeuge:
            if b.art == "funkwagen" and not b.kaputt and b.ebene == ebene and b.phase in (1, 2):
                self._funk_kranz(flaeche, b, ecke)
                continue
            if b.art != "spulenwagen" or b.kaputt or b.ebene != ebene or b.phase not in (1, 2):
                continue
            f = K.SPULENWAGEN["feld"]
            m = b.spule_mitte() - ecke
            if not (-f["radius"] < m.x < flaeche.get_width() + f["radius"]
                    and -f["radius"] < m.y < flaeche.get_height() + f["radius"]):
                continue
            t = self.welt.zeit
            aktiv = b.phase == 2
            r = f["radius"] if aktiv else f["radius"] * (1.0 - b.phase_rest / f["aufbau"])
            s = pygame.Surface((int(r * 2 + 8), int(r * 2 + 8)), pygame.SRCALPHA)
            c = (s.get_width() // 2, s.get_height() // 2)
            pygame.draw.circle(s, K.C_TEAL + (22 if aktiv else 12,), c, int(r))
            pygame.draw.circle(s, K.C_TEAL + (150 if aktiv else 80,), c, int(r), 1)
            if aktiv:
                # Mit jedem Takt zucken Blitze vom Mast in die Flaeche (seit
                # 0.34.228, vorher ein Ring, der nach aussen lief).
                takt = f["takt"]
                puls = (t % takt) / takt
                wurf = random.Random(int(t / takt) * 31 + int(m.x + ecke.x))
                for _ in range(5):
                    w_ = wurf.uniform(0.0, 2 * math.pi)
                    weit = r * wurf.uniform(0.45, 0.95)
                    pts = [c]
                    for j in range(1, 6):
                        q_ = weit * j / 5.0
                        quer = wurf.uniform(-9.0, 9.0) if j < 5 else 0.0
                        pts.append((c[0] + math.cos(w_) * q_ - math.sin(w_) * quer,
                                    c[1] + math.sin(w_) * q_ + math.cos(w_) * quer))
                    if puls < 0.55:
                        pygame.draw.lines(s, (214, 255, 246, int(210 * (1.0 - puls / 0.55))), False, pts, 1)
                rest = max(0.0, min(1.0, b.phase_rest / f["dauer"]))
                rect = pygame.Rect(0, 0, int(r * 2 - 10), int(r * 2 - 10))
                rect.center = c
                pygame.draw.arc(s, (250, 208, 133, 200), rect, math.pi / 2,
                                math.pi / 2 + 2 * math.pi * rest, 2)
            flaeche.blit(s, (m.x - c[0], m.y - c[1]))

    def _funk_kranz(self, flaeche, b, ecke) -> None:
        """Der Kreis eines Funkwagens (seit 0.34.111): beim Aufbauen waechst
        er, aufgebaut steht er - PEILEN tuerkis mit einem Strahl, der sich wie
        beim Radar dreht, STOEREN bernstein mit Rauschen in der Flaeche (seit
        0.34.228, vorher lief bei beiden ein Ring nach aussen)."""
        f = b.werte
        r0 = b.radius_wirkung
        m = b.mast_mitte() - ecke
        if not (-r0 < m.x < flaeche.get_width() + r0 and -r0 < m.y < flaeche.get_height() + r0):
            return
        r = r0 if b.phase == 2 else r0 * (1.0 - b.phase_rest / f["aufbau"])
        farbe = K.C_AMBER if b.modus == 1 else K.C_TEAL
        s = pygame.Surface((int(r * 2 + 8), int(r * 2 + 8)), pygame.SRCALPHA)
        c = (s.get_width() // 2, s.get_height() // 2)
        pygame.draw.circle(s, farbe + (16 if b.phase == 2 else 8,), c, int(r))
        pygame.draw.circle(s, farbe + (150 if b.phase == 2 else 70,), c, int(r), 1)
        if b.phase == 2 and b.modus == 1:
            wurf = random.Random(int(self.welt.zeit * 9.0))
            for _ in range(46):
                w_, d_ = wurf.uniform(0.0, 2 * math.pi), r * wurf.random() ** 0.5
                s.fill(farbe + (wurf.randrange(60, 170),),
                       (int(c[0] + math.cos(w_) * d_), int(c[1] + math.sin(w_) * d_), wurf.randrange(3, 16), 1))
        elif b.phase == 2:
            dreht = self.welt.zeit * 1.5
            for j in range(12):
                w0, w1 = dreht - j * 0.055, dreht - (j + 1) * 0.055
                pygame.draw.polygon(s, farbe + (int(62 * (1.0 - j / 12.0)),), [
                    c, (c[0] + math.cos(w0) * r, c[1] + math.sin(w0) * r),
                    (c[0] + math.cos(w1) * r, c[1] + math.sin(w1) * r)])
        flaeche.blit(s, (m.x - c[0], m.y - c[1]))

    def _kreis_zeichnen(self, flaeche, ebene: int, ecke) -> None:
        self._spulen_zeichnen(flaeche, ebene, ecke)
        self._werfer_zeichnen_boden(flaeche, ebene, ecke)
        if self.schlacht or self.__dict__.get("nachschub_an"):
            self.dropzonen_zeichnen(flaeche, ebene, ecke)
        self.front_boden_zeichnen(flaeche, ebene, ecke)
        self.evak_boden_zeichnen(flaeche, ebene, ecke)     # EVAKUIERUNG: Relais und Landezone
        self.stellung_boden_zeichnen(flaeche, ebene, ecke)  # STELLUNG: Landezonen (seit 0.34.185)
        self.uf_boden_zeichnen(flaeche, ebene, ecke)        # UEBERFALL: Ziele und Stationen
        self._zonenkreis_zeichnen(flaeche, ebene, ecke)

    def _zonenkreis_zeichnen(self, flaeche, ebene: int, ecke) -> None:
        """Der Kreis in der Kartenmitte, auf den Boden seiner Ebene.

        Wird vom Renderer je Ebene aufgerufen, noch bevor die Figuren
        darauf stehen. Auf den verkleinerten Tiefenflaechen stimmt er
        dadurch von selbst: dort ist die Flaeche groesser und wird
        hinterher als Ganzes verkleinert.

        Die Farbe gehoert dem, der gerade haelt. Haelt niemand, bleibt sie
        neutral - man soll auf einen Blick sehen, ob der Kreis umkaempft
        ist oder laeuft.
        """
        self._ab_feld_zeichnen(flaeche, ebene, ecke)
        if not self.regeln["zone"] or ebene != self.zone_ebene:
            return
        z = K.ZONE
        farbe, anteil = self._zonenfarbe()
        self.renderer.kreis_zone(flaeche, self.zone_mitte - ecke, z["radius"],
                                 farbe, anteil, self._zeit / z["puls"],
                                 z["ring"], z["fuellung"])
        # Wohin er als naechstes zieht: ein ">" auf dem Boden (seit 0.34.8).
        naechster = self._naechster_kreis()
        if naechster is not None:
            self.renderer.kreis_weiter(flaeche, self.zone_mitte - ecke, z["radius"],
                                       naechster[1] - self.zone_mitte, farbe, self._zeit)

    def _zonenfarbe(self):
        """Farbe und Ladestand des Kreises: die des Teams, das gerade
        haelt; haelt niemand, neutral - man soll auf einen Blick sehen, ob
        er umkaempft ist oder laeuft. Pfeil am Rand und ">" haben dieselbe."""
        z = K.ZONE
        halter = self.zone_halter
        if 0 <= halter < len(K.TEAMS["farben"]):
            return K.TEAMS["farben"][halter], self.zone_stand[halter] / z["bis"]
        anteil = max(self.zone_stand) / z["bis"] if self.zone_stand else 0.0
        return K.C_CREAM, anteil

    def _naechster_kreis(self):
        """Der Kreis, zu dem dieser als naechstes zieht, oder None (nur
        einer auf der Karte). Der Gast kennt die Kreise aus seiner
        Kartendatei und die Nummer aus der Meldung - mehr braucht es nicht."""
        if len(self.kreise) < 2:
            return None
        return self.kreise[(self.kreis_nr + 1) % len(self.kreise)]

    def _randstelle(self, richtung, rand: float) -> pygame.Vector2:
        """Wo ein Pfeil in `richtung` (von der Bildmitte aus) am Bildrand
        sitzt: im Streifen zwischen oberer und unterer Anzeige, und nicht
        auf der Minikarte."""
        oben, unten = RAND_OBEN, K.GAME_H - RAND_UNTEN
        mitte = pygame.Vector2(K.GAME_W / 2, (oben + unten) / 2)
        halb = pygame.Vector2(K.GAME_W / 2 - rand, (unten - oben) / 2 - rand / 2)
        teiler = max(abs(richtung.x) / halb.x, abs(richtung.y) / max(1.0, halb.y))
        stelle = mitte + richtung / max(1e-6, teiler)
        karte_unten = self.hud._karte_unten
        if karte_unten and stelle.y < karte_unten + rand + 10 \
                and stelle.x < K.MINIKARTE["links"] + K.MINIKARTE["breite"] + rand:
            stelle.y = karte_unten + rand + 10
        return stelle

    def _kreispfeil(self, ziel) -> None:
        """Wo der Kreis liegt, wenn man ihn nicht sieht (seit 0.34.8).

        Ein grosser Pfeil in der Farbe des Kreises am Bildrand, dahinter
        sein Name und - liegt er auf einer anderen Ebene - welche. Er
        steht, sobald die Mitte des Kreises nicht im Bild ist oder der
        Kreis auf einer anderen Ebene liegt als die, die man ansieht.
        """
        if self.ich is None or self.vorbei or not self.regeln.get("zone"):
            return
        z = K.ZONE
        oben, unten = RAND_OBEN, K.GAME_H - RAND_UNTEN
        p = self.kamera.zu_bild(self.zone_mitte)
        if (self.zone_ebene == self.blick and 0 <= p.x <= K.GAME_W
                and oben <= p.y <= unten):
            return
        mitte = pygame.Vector2(K.GAME_W / 2, (oben + unten) / 2)
        richtung = p - mitte
        if richtung.length_squared() < 1.0:
            richtung = pygame.Vector2(0, -1)      # genau darueber oder darunter
        stelle = self._randstelle(richtung, z["randpfeil_abstand"])
        winkel = math.degrees(math.atan2(richtung.y, richtung.x))
        farbe, _anteil = self._zonenfarbe()
        g = z["randpfeil"] * (1.0 + 0.08 * math.sin(self._zeit * math.tau / z["puls"]))
        # Pfeil mit Schaft, Spitze nach +x, um die Mitte gedreht.
        form = [(g, 0), (-0.1 * g, 0.8 * g), (-0.1 * g, 0.32 * g), (-g, 0.32 * g),
                (-g, -0.32 * g), (-0.1 * g, -0.32 * g), (-0.1 * g, -0.8 * g)]
        punkte = [stelle + pygame.Vector2(x, y).rotate(winkel) for x, y in form]
        pygame.draw.polygon(ziel, (16, 11, 8), [q + (1, 1) for q in punkte])
        pygame.draw.polygon(ziel, (16, 11, 8), punkte, 3)
        pygame.draw.polygon(ziel, farbe, punkte)
        text = getattr(self, "zone_name", "") or ""
        if self.zone_ebene != self.blick:
            text = (text + " E%d" % self.zone_ebene).strip()
        if text:
            hinten = stelle - pygame.Vector2(g + 10, 0).rotate(winkel)
            SCHRIFT.zeichnen(ziel, text, int(hinten.x), int(hinten.y) - 3,
                             farbe, 1, ausrichtung="mitte")

    # Was der Gast nur gemeldet bekommt: Gegner, Beute, Geschosse und
    # geworfene Granaten. Ohne das fliegt einem eine Granate ins Gesicht,
    # die man nie gesehen hat, und die Wellen sind unsichtbar. Gezeichnet
    # wird es auf der angeschauten Ebene, in drei Schichten wie beim
    # Gastgeber (render.Renderer._ebene_inhalt).
    _LUFT_BILDER = ("geschoss", "flugrakete")

    @staticmethod
    def _gemischt(x, y, vx, vy, misch):
        # Zwischen der vorletzten und der letzten Meldung. Ohne das steht
        # jeder Gegner die halbe Zeit, und eine Granate springt.
        return vx + (x - vx) * misch, vy + (y - vy) * misch

    def _fremde_wesen(self, ebene_i: int, misch: float) -> list:
        """Am Boden: Beute, Geraete, Gegner und liegende Granaten - als Bilder
        (FremdesBild), die render.wesen_zeichnen zwischen die Figuren einreiht.

        Bis 0.34.234 malte der Gast sie hier selbst, nach allen Figuren: die
        Sandsaecke lagen ueber dem, der davorstand, und Schatten, Aufleuchten
        und die Ankuendigung der Bosse waren ein zweites Mal gebaut. Jetzt
        geht alles denselben Weg wie beim Gastgeber."""
        raus = []
        for (x, y, ebene, bild) in self._fremde_beute:
            if ebene == ebene_i:
                raus.append(FremdesBild(x, y, ebene, bild, schatten=KampfBeute.radius,
                                        hoehe_3d=KampfBeute.hoehe_3d))
        for (x, y, winkel, ebene, bild, _anteil, kennung, hoehe, schatten) in self._fremde_geraete:
            if ebene == ebene_i and not bild.startswith("teil_drohne"):   # die fliegt oben (_drohnen_zeichnen)
                raus.append(FremdesBild(x, y, ebene, bild, winkel, schatten=schatten, hoehe_3d=hoehe,
                                        blitz=kennung in self._geraete_blitze))
        for (x, y, winkel, ebene, art, _anteil, kennung, vorlauf, vx, vy) in self._fremde_gegner:
            if ebene != ebene_i:
                continue
            d = K.gegner_daten(art)
            w = FremdesBild(*self._gemischt(x, y, vx, vy, misch), ebene, d.get("bild", "gegner_laeufer"), winkel,
                            schatten=d.get("radius", 9), blitz=kennung in self._fremde_blitze)
            w.f_vorlauf, w.faehigkeit = vorlauf, d.get("faehigkeit")
            raus.append(w)
        for (x, y, winkel, ebene, name, hoehe, kennung, vx, vy) in self._fremde_schuesse:
            if ebene != ebene_i or name.startswith(self._LUFT_BILDER):
                continue
            schatten, obenauf = self._schuss_mehr.get(kennung, (0.0, False))
            w = FremdesBild(*self._gemischt(x, y, vx, vy, misch), ebene, name, winkel, schatten=schatten)
            # Faellt sie eine Ebene tiefer, liegt hier nur ihr Schatten (_fremde_fallende).
            w.flug, w.obenauf = hoehe, obenauf
            raus.append(w)
        return raus

    def _fremde_luft(self, ziel, ebene_i: int, ecke, misch: float) -> None:
        """In Laufhoehe: Geschosse und Raketen - nur, wo keine Mauer davor."""
        if ebene_i != self.blick:
            return
        for (x, y, winkel, ebene, name, hoehe, _kn, vx, vy) in self._fremde_schuesse:
            if hoehe > 0 or ebene != ebene_i or not name.startswith(self._LUFT_BILDER):
                continue
            x, y = self._gemischt(x, y, vx, vy, misch)
            if self.renderer.verdeckt(self.welt, ebene_i, (x, y), K.HOEHEN["lauf"]):
                continue
            if name.startswith("geschoss"):
                # Die Linie dahinter wie beim Gastgeber (seit 0.34.224,
                # render.luft_zeichnen): bis dahin flog beim Gast nur der Kopf.
                dunkel, farbe = laden.spur_farben(name)
                r = pygame.Vector2(1, 0).rotate(winkel)
                p = pygame.Vector2(x - ecke.x, y - ecke.y)
                pygame.draw.line(ziel, dunkel, p - r * 17, p - r * 5, 1)
                pygame.draw.line(ziel, farbe, p - r * 6, p, 1)
            s = self.renderer.bilder.gedreht(name, winkel)
            ziel.blit(s, (x - ecke.x - s.get_width() / 2,
                          y - ecke.y - s.get_height() / 2))

    def _fremde_anzeige(self, ziel, ebene_i: int, ecke, misch: float) -> None:
        """Lebensbalken der gemeldeten Gegner - Anzeige, ueber den Mauern."""
        if ebene_i != self.blick:
            return
        for (x, y, winkel, ebene, art, anteil, _kn, vorlauf,
             vx, vy) in self._fremde_gegner:
            if ebene != ebene_i or anteil >= 0.999:
                continue
            x, y = self._gemischt(x, y, vx, vy, misch)
            d = K.gegner_daten(art)
            boss = K.ist_boss(art)
            breite = 34 if boss else 20
            hoch = int(d.get("radius", 9)) + 11
            px, py = int(x - ecke.x), int(y - ecke.y)
            pygame.draw.rect(ziel, (16, 11, 8),
                             (px - breite // 2, py - hoch, breite, 3 if boss else 2))
            pygame.draw.rect(ziel, K.C_AMBER if boss else K.C_RED,
                             (px - breite // 2, py - hoch,
                              int(breite * anteil), 3 if boss else 2))

    def _fremde_fallende(self, ziel, misch: float) -> None:
        """Was gerade eine Ebene tiefer faellt: mit dem Massstab seiner
        eigenen Hoehe, nach allen Ebenen - wie beim Gastgeber."""
        for (x, y, winkel, ebene, name, hoehe, _kn, vx, vy) in self._fremde_schuesse:
            if hoehe <= 0:
                continue
            x, y = self._gemischt(x, y, vx, vy, misch)
            self.renderer.fliegendes(ziel, self.welt, self.kamera, self.blick_hoehe,
                                     pygame.Vector2(x, y), winkel, ebene, hoehe, name)

    def _erfassung_zeichnen(self, ziel) -> None:
        """Der Ring um das erfasste Ziel - und die Warnung, wenn man es ist.

        Zwei Sachen in einer Methode, weil sie zusammengehoeren: derselbe
        Vorgang, einmal von der Seite des Schuetzen und einmal von der des
        Getroffenen. Wer erfasst wird, **muss** es merken; eine Waffe, die
        ohne Vorwarnung um die Ecke kommt, ist keine Entscheidung mehr.
        """
        ich = self.ich
        if ich is None:
            return
        e = K.ERFASSUNG

        # 1. Was ich selbst gerade erfasse.
        opfer = getattr(ich, "erfasst", None)
        stand = getattr(ich, "erfassung", 0.0)
        heli = self._mein_kampfheli()
        if heli is not None and heli.lenk_erfassung > 0.0:
            # Mit [F] im Kampfheli (seit 0.34.201): derselbe Ring.
            opfer, stand = self._heli_erfasst(heli), heli.lenk_erfassung
        if opfer is not None and stand > 0.0 and opfer.lebt:
            fest = stand >= 1.0
            farbe = e["farbe_fest"] if fest else e["farbe"]
            # Der Kreis zieht sich zusammen, waehrend die Erfassung laeuft.
            r = int(e["ring_gross"]
                    + (e["ring_klein"] - e["ring_gross"]) * min(1.0, stand))
            ort = pygame.Vector2(opfer.pos)
            if getattr(opfer, "ist_heli", False) and getattr(opfer, "hoch_oben", False):
                # Ein Heli in der Luft (seit 0.34.192): der Ring um sein Bild.
                ort.y -= max(0.0, getattr(opfer, "hoehe", 0.0))
            p = self.kamera.zu_bild(ort)
            if 0 <= p.x <= K.GAME_W and 0 <= p.y <= K.GAME_H:
                pygame.draw.circle(ziel, farbe, (int(p.x), int(p.y)), r, 1)
                if fest:
                    # Steht sie, kommt ein zweiter Ring dazu und vier
                    # Ecken - man soll es nicht uebersehen koennen.
                    pygame.draw.circle(ziel, farbe, (int(p.x), int(p.y)),
                                       r + 3, 1)
                    for dx, dy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
                        ex, ey = int(p.x) + dx * (r + 3), int(p.y) + dy * (r + 3)
                        pygame.draw.line(ziel, farbe, (ex, ey),
                                         (ex - dx * 4, ey), 1)
                        pygame.draw.line(ziel, farbe, (ex, ey),
                                         (ex, ey - dy * 4), 1)

        # 2. Ob mich jemand erfasst - und ob schon geschossen wurde.
        # Seit 0.34.192 auch, wenn man im erfassten Fahrzeug sitzt (der
        # Einwegwerfer erfasst Fahrzeuge und Helis): dann warnt es Fahrer,
        # Schuetzen und Mitfahrer.
        meine = [ich, self._mein_wagen(), self._luft_sitz(ich)[0]]
        erfasst_mich = 0.0
        for k in self.kaempfer.values():
            if k is ich:
                continue
            e_ziel = getattr(k, "erfasst", None)
            if e_ziel is not None and any(e_ziel is m for m in meine):
                erfasst_mich = max(erfasst_mich, getattr(k, "erfassung", 0.0))
        for b in self.fahrzeuge:
            # Ein Kampfheli, der mich mit [F] erfasst (seit 0.34.201).
            if getattr(b, "ist_kampfheli", False) and getattr(b, "lenk_erfassung", 0.0) > 0.0:
                e_ziel = self._heli_erfasst(b)
                if e_ziel is not None and any(e_ziel is m for m in meine if m is not None):
                    erfasst_mich = max(erfasst_mich, b.lenk_erfassung)
        if self.ist_gastgeber:
            weit, zahl = self._raketen_nah(ich)
        else:
            weit = getattr(ich, "_rakete_weit", None)
            zahl = int(getattr(ich, "_raketen_zahl", 0) or (1 if weit is not None else 0))
        staerke = self._raketen_warnung(weit, zahl)
        if staerke > 0.0:
            # Die Rakete ist unterwegs: anderer Ton, und er pulst - je naeher,
            # desto staerker und schneller (seit 0.34.193).
            n_ = self.__dict__.get("_warn_naehe", 0.0)
            br, de = K.ERFASSUNG["warn_breite"], K.ERFASSUNG["warn_deckung"]
            self.renderer.randglut(ziel, K.ERFASSUNG["warnung_scharf"], staerke,
                                   br[0] + (br[1] - br[0]) * n_, de[0] + (de[1] - de[0]) * n_)
        elif erfasst_mich > 0.0:
            self.renderer.randglut(ziel, K.ERFASSUNG["warnung"],
                                   0.25 + 0.45 * erfasst_mich)

    def _mein_kampfheli(self):
        """Der Kampfheli, dessen Waffen ich fuehre (Pilot ohne Schuetzen oder
        Schuetze) - oder None."""
        ich = self.ich
        for wagen in (self._mein_wagen(), getattr(ich, "mitfahrt", None)):
            if getattr(wagen, "ist_kampfheli", False):
                return wagen
        return None

    def _heli_erfasst(self, heli):
        """Wen der Kampfheli mit [F] erfasst: beim Gastgeber das Objekt, beim
        Gast der Wagen zur gemeldeten Kennung."""
        if self.ist_gastgeber:
            return heli.lenk_erfasst
        kennung = getattr(heli, "_lenk_erfasst_kennung", 0)
        if not kennung:
            return None
        for b in self.fahrzeuge:
            if getattr(b, "kennung", 0) == kennung:
                return b
        return None

    def _raketen_warnung(self, weit, zahl: int) -> float:
        """Wie stark der Rand gerade glueht, wenn Raketen auf einen zufliegen
        (seit 0.34.193, gewuenscht: "staerker und frequenter, wenn die Rakete
        naeher kommt, entspannter, wenn sich die Entfernung vergroessert";
        "auch mit mehreren"). Es zaehlt die naechste; jede weitere legt etwas
        Takt und Staerke drauf. Die Naehe folgt weich (K.ERFASSUNG
        warn_folgen), damit beim Gast nichts springt, wenn ein Paket kommt.
        Der Takt laeuft als Phase weiter, damit ein schnellerer Takt den
        Puls nicht ruckartig versetzt. Ist keine Rakete mehr unterwegs,
        klingt sie in K.ERFASSUNG warn_abklang Sekunden aus (seit 0.34.194),
        danach 0.0 - Ruhe."""
        e = K.ERFASSUNG
        jetzt = self._zeit
        dt = max(0.0, min(0.1, jetzt - self.__dict__.get("_warn_zeit", jetzt)))
        self._warn_zeit = jetzt
        alt = self.__dict__.get("_warn_naehe")
        if not zahl or weit is None:
            # Abklingen: Lautstaerke (rest) faellt gleichmaessig, der Puls
            # wird langsamer; wer gerade knapp entkommen ist, soll das noch
            # nachzittern sehen, statt dass der Rand schlagartig weg ist.
            rest = self.__dict__.get("_warn_rest", 0.0) - dt / max(0.01, e["warn_abklang"])
            if rest <= 0.0 or alt is None or self.__dict__.get("_warn_phase", 0.0) == 0.0:
                self._warn_naehe = 0.0
                self._warn_phase = 0.0
                self._warn_rest = 0.0
                return 0.0
            self._warn_rest = rest
            naehe = alt * max(0.0, 1.0 - e["warn_abklang_takt"] * dt)
            mehr = self.__dict__.get("_warn_mehr", 0) if rest > 0.5 else 0
        else:
            self._warn_rest = 1.0
            soll = max(0.0, min(1.0, (e["warn_weit"] - weit) / max(1.0, e["warn_weit"] - e["warn_nah"])))
            if alt is None or self.__dict__.get("_warn_phase", 0.0) == 0.0:
                naehe = soll                # die erste Meldung: gleich dort
            else:
                naehe = alt + (soll - alt) * min(1.0, e["warn_folgen"] * dt)
            mehr = max(0, zahl - 1)
            self._warn_mehr = mehr
        self._warn_naehe = naehe
        rest = self._warn_rest
        takt = (e["warn_takt_weit"] + (e["warn_takt_nah"] - e["warn_takt_weit"]) * naehe ** 1.5
                + e["warn_takt_mehr"] * mehr)
        self._warn_phase = self.__dict__.get("_warn_phase", 0.0) + takt * dt * 2.0 * math.pi + 1e-6
        puls = (0.5 + 0.5 * math.sin(self._warn_phase)) ** 2
        grund = (e["warn_staerke_weit"] + (e["warn_staerke_nah"] - e["warn_staerke_weit"]) * naehe
                 + e["warn_staerke_mehr"] * mehr)
        tiefe = 0.35 + 0.45 * naehe         # nah: harte Schlaege, weit: sanftes Atmen
        self._warn_takt = takt
        # Beim Abklingen (rest < 1) gleichmaessig ausblenden; zusammen mit
        # der sinkenden Naehe wird es zuerst deutlich weniger, dann sanft aus.
        return max(0.05 * rest, min(1.0, grund * (1.0 - tiefe + tiefe * puls)) * rest)

    def _rakete_auf(self, k) -> bool:
        """Fliegt eine erfasste Rakete auf `k` oder den Wagen, in dem er
        sitzt (seit 0.34.192)? Der Gast bekommt es als "rw" gemeldet."""
        return self._raketen_nah(k)[1] > 0

    def _raketen_nah(self, k):
        """(Abstand der naechsten, Anzahl) der erfassten Raketen, die auf `k`
        oder seinen Wagen fliegen (seit 0.34.193); (None, 0) fuer keine.
        Beim Gastgeber je Rechenschritt einmal fuer alle gesammelt."""
        jetzt = self.welt.zeit
        merk = self.__dict__.get("_rz_merk")
        if merk is None or merk[0] != jetzt:
            je = {}
            for r in self.welt.wesen:
                if isinstance(r, Rakete) and r.lebt and r.ziel is not None:
                    je.setdefault(id(r.ziel), []).append(r.pos.distance_to(r.ziel.pos))
            merk = self._rz_merk = (jetzt, je)
        if not merk[1]:
            return None, 0
        weiten = []
        gesehen = set()
        for x in (k, getattr(k, "fahrzeug", None), getattr(k, "mitfahrt", None)):
            if x is not None and id(x) not in gesehen:
                gesehen.add(id(x))
                weiten.extend(merk[1].get(id(x), ()))
        if not weiten:
            return None, 0
        return min(weiten), len(weiten)

    def _raketen_meldung(self, k):
        """Fuer das Netz: ("rw", "rn") - Abstand+1 (0: keine) und Anzahl."""
        weit, n = self._raketen_nah(k)
        if not n:
            return 0, 0
        return int(min(60000.0, weit)) + 1, n

    def _markierungen_ablaufen(self, dt: float) -> None:
        """Was Drohne und Horchposten markiert haben, haelt nur eine Weile
        (K.AUSRUESTUNG markiert). Bis 0.34.94 lief es im Gefecht nie ab -
        und wurde nirgends gezeigt."""
        for k in list(self.kaempfer.values()) + list(getattr(self, "fahrzeuge", ())):
            rest = getattr(k, "markiert_rest", 0.0)
            if rest > 0.0:
                k.markiert_rest = max(0.0, rest - dt)

    def fuer_mich_markiert(self, k) -> bool:
        """Hat eine Drohne oder ein Horchposten meiner Seite `k` gerade
        markiert? Dann zeigt ihn die Karte, und im Nebel steht eine Raute
        (seit 0.34.95)."""
        ich = self.ich
        return (ich is not None and getattr(k, "markiert_rest", 0.0) > 0.0
                and getattr(k, "markiert_fuer", "") == ich.fraktion
                and k.fraktion != ich.fraktion)

    def gegner_fuer_karte(self) -> list[tuple]:
        """Zombies und Bosse fuer die Minikarte: (x, y, ebene).

        Nur, wo es in dieser Runde Gegner gibt - und in der Lobby das
        Gehege. Die Puppen im Schiessstand sind Ziele, keine Gegner. Beim
        Gastgeber aus der Welt, beim Gast aus der letzten Weltmeldung.
        """
        if not (self.mit_gegnern or self.in_lobby):
            return []
        if self.ist_gastgeber:
            return [(w.pos.x, w.pos.y, int(w.ebene)) for w in self.welt.wesen
                    if isinstance(w, KampfGegner) and w.lebt and w.art != "puppe"]
        return [(e[0], e[1], int(e[3])) for e in self._fremde_gegner
                if e[4] != "puppe"]

    def _farbe_fuer(self, k, eigen: bool = False):
        """In welcher Farbe ein Mitspieler auftaucht.

        Mit Mannschaften zaehlt die Mannschaft, nicht die eigene Figur: wer
        im Gefecht ueberlegen muss, ob der da drueben zu ihm gehoert, hat
        schon verloren. Die eigene Mannschaft bekommt die helle Farbe, die
        fremde die dunkle.
        """
        if k.am_boden:
            return K.C_RED
        if self.mit_teams and 0 <= k.team < len(K.TEAMS["kombi"]):
            # Dieselbe Farbkombination wie die Figur selbst, damit Schrift
            # und Gestalt zusammengehoeren. Die eigene Mannschaft kraeftig,
            # die fremde gedaempft - so bleibt der Blick bei den eigenen
            # Leuten haengen und nicht bei jedem Namen im Bild.
            kombi = K.TEAMS["kombi"][k.team]
            eigenes_team = (self.ich is not None and k.team == self.ich.team)
            return kombi["hud"] if eigenes_team else kombi["hud_dunkel"]
        if eigen:
            return K.C_TEAL
        if self.regeln["beute"]:
            return K.C_AMBER
        return K.C_HULL                   # eigene Mannschaft, kein Ziel

    def _tastenname(self, aktion: str) -> str:
        """Die erste Taste einer Aktion, so wie der Spieler sie belegt hat."""
        tasten = getattr(getattr(self.app, "opt", None), "tasten", {}) or {}
        namen = tasten.get(aktion) or []
        return (namen[0] if namen else aktion).upper()[:6]

    def _verbuendet(self, k) -> bool:
        """Gehoert er zu mir - so, dass ich ihm aufhelfen koennte?"""
        if self.ich is None or k is self.ich or not self.bergen_an():
            return False
        return (not self.mit_teams) or k.team == self.ich.team

    def _ruf_marke(self, ziel, p, k) -> None:
        """Ueber einem Rufenden: ein Zeichen, das blinkt.

        Fuer den, der ihn im Bild hat. Das Blinken ist schnell und kurz -
        es soll den Blick ziehen, nicht nerven.
        """
        an = int(k.ruf_zeigen * 9.0) % 2 == 0
        farbe = K.C_AMBER if an else K.C_CREAM
        x, y = int(p.x), int(p.y) - 40
        pygame.draw.polygon(ziel, (16, 11, 8), [(x, y - 7), (x + 7, y),
                                                (x, y + 7), (x - 7, y)])
        pygame.draw.polygon(ziel, farbe, [(x, y - 6), (x + 6, y),
                                          (x, y + 6), (x - 6, y)], 1)
        SCHRIFT.zeichnen(ziel, "!", x, y - 3, farbe, 1, ausrichtung="mitte")

    def _randpfeile(self, ziel) -> None:
        """Wo ein Gefallener aus dem eigenen Team liegt, den man nicht sieht.

        Ein Pfeil am Bildrand, der auf ihn zeigt, mit den Sekunden, die er
        noch hat. Ruft er, leuchtet der Pfeil auf und wird groesser.
        Gezeigt wird er, sobald der Gefallene nicht im Bild ist - oder auf
        einer anderen Ebene liegt, denn dann sieht man ihn ja auch nicht.
        """
        if self.ich is None or self.vorbei:
            return
        rand = 16
        # Oben und unten liegt die Anzeige - die Pfeile bleiben im Streifen
        # dazwischen, sonst lagen sie unten auf der Waffe und der Panzerung.
        oben, unten = RAND_OBEN, K.GAME_H - RAND_UNTEN
        mitte = pygame.Vector2(K.GAME_W / 2, (oben + unten) / 2)
        for k in self.kaempfer.values():
            if not (k.lebt and k.am_boden and self._verbuendet(k)):
                continue
            p = self.kamera.zu_bild(k.pos)
            # Im Nebel sieht man ihn nicht - dann zeigt der Pfeil.
            im_bild = (rand <= p.x <= K.GAME_W - rand
                       and rand <= p.y <= K.GAME_H - rand and self.im_licht(k.pos))
            if im_bild and k.ebene == self.blick:
                continue
            richtung = p - mitte
            if richtung.length_squared() < 1.0:
                richtung = pygame.Vector2(0, -1)
            # Schnitt mit dem Rechteck zwischen den Anzeigestreifen.
            halb = pygame.Vector2(K.GAME_W / 2 - rand, (unten - oben) / 2)
            teiler = max(abs(richtung.x) / halb.x, abs(richtung.y) / halb.y)
            stelle = mitte + richtung / teiler
            # Oben links steht die Minikarte, darunter Spielart und Karte.
            # Ein Pfeil, der dort landete, rutscht darunter - wo der
            # Gefallene liegt, zeigt die Karte ja ohnehin.
            karte_unten = self.hud._karte_unten
            if karte_unten and stelle.y < karte_unten + 26 \
                    and stelle.x < K.MINIKARTE["links"] + K.MINIKARTE["breite"] + 10:
                stelle.y = karte_unten + 26
            winkel = math.degrees(math.atan2(richtung.y, richtung.x))
            ruft = k.ruf_zeigen > 0.0
            puls = 1.0
            if ruft:
                puls = 1.0 + 0.45 * abs(math.sin(k.ruf_zeigen * 11.0))
            groesse = 7.0 * puls
            farbe = (K.C_AMBER if (ruft and int(k.ruf_zeigen * 9) % 2 == 0)
                     else self._farbe_fuer(k, False))
            spitze = stelle + pygame.Vector2(groesse, 0).rotate(winkel)
            links = stelle + pygame.Vector2(-groesse * 0.7, groesse * 0.75).rotate(winkel)
            rechts = stelle + pygame.Vector2(-groesse * 0.7, -groesse * 0.75).rotate(winkel)
            pygame.draw.polygon(ziel, (16, 11, 8),
                                [spitze + (1, 1), links + (1, 1), rechts + (1, 1)])
            pygame.draw.polygon(ziel, farbe, [spitze, links, rechts])
            # Die Zeit, die er noch hat, und ob er eine Ebene woanders liegt.
            text = "%d" % max(0, int(k.boden_rest + 0.99))
            if k.ebene != self.blick:
                text += " E%d" % k.ebene
            hinten = stelle - pygame.Vector2(groesse + 9, 0).rotate(winkel)
            SCHRIFT.zeichnen(ziel, text, int(hinten.x), int(hinten.y) - 3,
                             farbe, 1, ausrichtung="mitte")

    def _funk_hoerbar(self, k) -> bool:
        """Wer einen Funkspruch mitbekommt (seit 0.34.27): mit Mannschaften
        nur die eigene - sonst wuesste der Gegner, wo gleich flankiert
        wird. Ohne Mannschaften alle; dort spricht ohnehin keiner mit
        jemandem, und es zeigt, was der Bot vorhat."""
        if not self.mit_teams or K.BOTS["funk_fuer_alle"]:
            return True
        return self.ich is not None and k.team == self.ich.team

    def _funk_zeichnen(self, ziel, k, p) -> None:
        """Ein Funkspruch als kleiner Untertitel ueber Name und Schutzleiste.
        Ein dunkles Kaestchen dahinter, damit er auf hellem Sand lesbar
        bleibt; die letzten Zehntel blendet die Schrift zum Kasten hin aus,
        statt hart zu verschwinden."""
        text = k.funk
        breite = SCHRIFT.breite(text) + 6
        x = int(p.x) - breite // 2
        y = int(p.y) - 46
        rect = pygame.Rect(x, y, breite, 11)
        pygame.draw.rect(ziel, (14, 10, 8), rect)
        kombi = (K.TEAMS["kombi"][k.team] if self.mit_teams
                 and 0 <= k.team < len(K.TEAMS["kombi"]) else None)
        rand = kombi["hud"] if kombi else K.C_MUTED
        pygame.draw.rect(ziel, rand, rect, 1)
        anteil = max(0.0, min(1.0, k.funk_rest / 0.35))
        farbe = tuple(int(14 + (c - 14) * anteil) for c in K.C_CREAM[:3])
        SCHRIFT.zeichnen(ziel, text, int(p.x), y + 2, farbe, 1,
                         ausrichtung="mitte")

    def _sprint_staub(self, dt: float) -> None:
        """Wer sprintet, wirbelt hinter sich Staub auf (seit 0.34.50) -
        bei beiden, Gastgeber und Gast, jeder in seiner eigenen Welt."""
        sp = K.SPRINT
        for k in self.kaempfer.values():
            if not (k.sprintet and k.lebt) or k.tempo.length_squared() < 400.0:
                continue
            k._staub_rest -= dt
            if k._staub_rest > 0.0:
                continue
            k._staub_rest = sp["staub_takt"]
            hinten = k.pos - k.tempo.normalize() * (k.radius - 1)
            richtung = math.degrees(math.atan2(-k.tempo.y, -k.tempo.x))
            wolke(self.welt, hinten, 2, 26, 0.45, K.C_SAND_KORN, k.ebene, 2,
                  streuung=70.0, richtung=richtung)

    def _greifen_ausrichten(self) -> None:
        """Wer zieht oder aufhilft, wird zum Liegenden hin gezeichnet (seit
        0.34.207, render._gezeigter_winkel) - auch beim Gast und auch die
        eigene Figur, deren Blick sonst der Maus folgt: seine Arme gehen
        dorthin, und die Schultern muessen zu ihnen passen."""
        for k in self.kaempfer.values():
            nr = k.zieht if k.zieht is not None else k.hilft
            opfer = self.kaempfer.get(nr) if nr is not None and k.lebt and not k.am_boden else None
            if opfer is None or opfer.ebene != k.ebene or opfer.pos.distance_squared_to(k.pos) < 1.0:
                k.__dict__.pop("_greif_winkel", None)
                continue
            d = opfer.pos - k.pos
            k._greif_winkel = math.degrees(math.atan2(d.y, d.x))

    def _arm_farben(self, k) -> tuple:
        """(Kante, Aermel oder None, Hand) - die Farben seiner Figur: der
        Skin, sonst die Mannschaft, sonst die alte Grundfigur. Dieselben
        Farben, mit denen art_figuren._arme die Arme der Figur malt."""
        from .art_figuren import _HAUT
        skin = getattr(k, "skin", "")
        d = K.FIGUREN.get(skin) if skin else None
        if d is not None:
            return d["kante"], d.get("aermel"), d.get("handschuh", d.get("haut", _HAUT))
        team = getattr(k, "team", -1)
        if self.mit_teams and 0 <= team < len(K.TEAMS["kombi"]):
            return K.TEAMS["kombi"][team]["kante"], None, _HAUT
        return K.C_HULL_SH, None, _HAUT

    def _haende_zeichnen(self, ziel) -> None:
        """Wer zieht oder aufhilft, haelt den Gefallenen mit beiden Haenden
        (seit 0.34.48). Seit 0.34.207 neu (gemeldet: "Die passen ueberhaupt
        nicht zum Stil und haben nichts mit den Charakteren zu tun. Ausserdem
        sieht man dann auch noch die normalen Arme der Figur"): die Figur
        selbst hat dann keine Arme und die Waffe auf dem Ruecken (Bild
        "greifen", art_figuren._umgehaengt), und hier kommen ihre Arme dazu -
        von ihren Schultern, in ihrer Kantenfarbe, mit Handschuhen wie im
        Bild der Figur. Beim Ziehen fassen sie den Liegenden am Kragen, beim
        Aufhelfen druecken sie im Takt auf einen Verband. Um den Liegenden
        ein Ring, wie weit es ist."""
        z = 1.0 / max(0.5, self.kamera.zoom)
        zi = K.ZIEHEN
        for k in self.kaempfer.values():
            nr = k.zieht if k.zieht is not None else k.hilft
            if nr is None or not k.lebt or k.am_boden or k.ebene != self.blick:
                continue
            opfer = self.kaempfer.get(nr)
            if opfer is None or opfer.ebene != k.ebene:
                continue
            if self.welt.verdeckt(k.pos, k.ebene) or not self.im_licht(k.pos):
                continue
            a = self.kamera.zu_bild(k.pos)
            b = self.kamera.zu_bild(opfer.pos)
            d = b - a
            if d.length_squared() < 1.0:
                continue
            r = d.normalize()
            q = pygame.Vector2(-r.y, r.x)
            hilft = k.zieht is None
            # Bis zum Kragen (ziehen) oder zur Brust (helfen), hoechstens so
            # weit, wie ein Arm reicht.
            bis = d.length() - (zi["griff_vor"] * z if not hilft else 2.0 * z)
            reich = max(4.0 * z, min(bis, zi["arm_reich"] * z))
            if hilft:
                reich -= 2.5 * z * abs(math.sin(k.hilf_zeit * K.REVIVE["takt"]))
            kante, aermel, hand_farbe = self._arm_farben(k)
            vor, seit = zi["arm_schulter"]
            breit = zi["hand_helfen" if hilft else "hand_ziehen"]
            dick = max(2, int(round(3 * z)))
            haende = []
            for seite in (-1.0, 1.0):
                schulter = a + q * (seite * seit * z) + r * (vor * z)
                hand = a + q * (seite * breit * z) + r * reich
                if aermel is not None:
                    pygame.draw.line(ziel, kante, schulter, hand, dick + 1)
                    pygame.draw.line(ziel, aermel, schulter, hand, max(1, dick - 1))
                else:
                    pygame.draw.line(ziel, kante, schulter, hand, dick)
                haende.append(hand)
            gross = max(2, int(round(2 * z)))
            for hand in haende:
                pygame.draw.circle(ziel, kante, (int(hand.x), int(hand.y)), gross)
                pygame.draw.circle(ziel, hand_farbe, (int(hand.x), int(hand.y)), max(1, gross - 1))
            if hilft:
                m = (haende[0] + haende[1]) / 2 + r * (1.5 * z)
                g = max(3, int(3 * z))
                pygame.draw.rect(ziel, K.C_CREAM, (int(m.x) - g, int(m.y) - g, 2 * g + 1, 2 * g + 1))
                pygame.draw.line(ziel, K.C_TEAL, (int(m.x) - g + 1, int(m.y)), (int(m.x) + g - 1, int(m.y)))
                pygame.draw.line(ziel, K.C_TEAL, (int(m.x), int(m.y) - g + 1), (int(m.x), int(m.y) + g - 1))
        # Um jeden, dem gerade aufgeholfen wird: wie weit es ist.
        for k in self.kaempfer.values():
            if not (k.lebt and k.am_boden and k.revive_stand > 0.0 and k.ebene == self.blick):
                continue
            if self.welt.verdeckt(k.pos, k.ebene) or not self.im_licht(k.pos):
                continue
            p = self.kamera.zu_bild(k.pos)
            radius = int(13 * z)
            feld = pygame.Rect(int(p.x) - radius, int(p.y) - radius, radius * 2, radius * 2)
            pygame.draw.circle(ziel, (16, 11, 8), (int(p.x), int(p.y)), radius, 3)
            ende = math.radians(90.0)
            anfang = ende - 2.0 * math.pi * min(1.0, k.revive_stand)
            pygame.draw.arc(ziel, K.C_TEAL, feld, anfang, ende, 2)

    def _namen_zeichnen(self, ziel) -> None:
        """Ueber jedem Mitspieler sein Name, sein Leben und sein Schutz.

        Wer im dichten Rauch steht, bekommt nichts davon - sonst waere
        eine Rauchwand wertlos: man saehe zwar die Gestalt nicht mehr,
        aber ihr Name schwebte weiter ueber der Wolke und zeigte genau,
        wo sie steht. Gefragt wird nach der Ebene des Verborgenen, nicht
        nach der des Zuschauers: auch von oben sieht man in eine
        Rauchwand nicht hinein.
        """
        belegt = []
        # Markierte Fahrzeuge (seit 0.34.100): dieselbe Raute, hoeher, und sie
        # faehrt mit - auch im Nebel.
        for b in getattr(self, "fahrzeuge", ()):
            oben = getattr(b, "hoch_oben", False)
            if ((int(getattr(b, "ebene", 0)) == self.blick or oben) and not getattr(b, "kaputt", False)
                    and self.fahrzeug_fuer_mich_markiert(b)):
                # Hoch oben ueber dem Heli, nicht ueber seinem Schatten (0.34.189)
                m = self.kamera.zu_bild(b.pos - pygame.Vector2(
                    0, max(0.0, float(getattr(b, "hoehe", 0.0))) if oben else 0.0))
                if 0 <= m.x <= K.GAME_W and 0 <= m.y <= K.GAME_H:
                    x, y = int(m.x), int(m.y) - 36
                    raute = [(x, y - 5), (x + 5, y), (x, y + 5), (x - 5, y)]
                    pygame.draw.polygon(ziel, (16, 11, 8), [(a, c + 1) for a, c in raute])
                    pygame.draw.polygon(ziel, K.C_RED, raute)
        for k in self.kaempfer.values():
            if not k.lebt:
                continue
            # Im Heli steht alles ueber dem Heli, und hoch oben von jeder
            # Ebene aus und ueber jedem Dach - wie der Heli selbst (0.34.189).
            p, oben = self._schild_ort(k)
            if k.ebene != self.blick and not oben:
                continue
            if self.fuer_mich_markiert(k):
                # Markiert (seit 0.34.95): eine rote Raute, auch im Nebel und
                # im Rauch - die Drohne hat ihn von oben gesehen.
                m = p
                if 0 <= m.x <= K.GAME_W and 0 <= m.y <= K.GAME_H:
                    x, y = int(m.x), int(m.y) - 20
                    raute = [(x, y - 4), (x + 4, y), (x, y + 4), (x - 4, y)]
                    pygame.draw.polygon(ziel, (16, 11, 8), [(a, b + 1) for a, b in raute])
                    pygame.draw.polygon(ziel, K.C_RED, raute)
            if k is not self.ich and not oben and self.welt.verdeckt(k.pos, k.ebene):
                continue
            if not self.im_licht(k.pos):
                continue                # im Nebel steht auch kein Name
            if (k is not self.ich and self._ist_mitfahrer(k)
                    and self._luft_sitz(k)[0] is None):
                continue                # hinten auf dem Wagen: der Fahrer steht dort
            if im_absprung(k):
                continue                # in der Kapsel (seit 0.34.182)
            if not (0 <= p.x <= K.GAME_W and 0 <= p.y <= K.GAME_H):
                continue
            eigen = (k is self.ich)
            farbe = self._farbe_fuer(k, eigen)
            if k.im_fahrzeug:
                # Im Buggy steht alles ein Stueck hoeher, sonst laegen
                # Name und Balken mitten auf dem Wagen.
                p = p - pygame.Vector2(0, 12)
            # Namen, die sich ueberdecken wuerden, ruecken hoeher (seit
            # 0.34.96, gemeldet mit einem Bild: zwei Namen uebereinander).
            breit = SCHRIFT.breite(k.name)
            feld = pygame.Rect(int(p.x) - breit // 2, int(p.y) - 26, breit, 8)
            for _ in range(3):
                if feld.collidelist(belegt) < 0:
                    break
                feld.y -= 9
            belegt.append(feld)
            SCHRIFT.zeichnen(ziel, k.name, int(p.x), feld.y, farbe, 1,
                             ausrichtung="mitte")
            if self.in_lobby and k.zier_titel:
                # Der Titel aus dem Demo-Shop (seit 0.34.224) - nur in der
                # Lobby und auf dem Podest, im Gefecht stoerte er.
                feld_t = pygame.Rect(feld.x, feld.y - 10, feld.width, 8)
                belegt.append(feld_t)
                SCHRIFT.zeichnen(ziel, laden.titel_text(k.zier_titel), int(p.x), feld_t.y,
                                 laden.stufe(k.zier_titel)["farbe"], 1, ausrichtung="mitte")
            # Auch was ein anderer Gastgeber noch schickt, bleibt weg, solange
            # die Untertitel aus sind (seit 0.34.46).
            if (K.BOTS["callouts"] or self.funk_an) and k.funk and k.funk_rest > 0.0 \
                    and self._funk_hoerbar(k):
                self._funk_zeichnen(ziel, k, p)
            if self.schutz_an and k.unverwundbar > 0 and not k.am_boden:
                # Eine Leiste, solange der Einstiegsschutz haelt, und ein
                # Ring um die Figur. Ohne beides sieht man nur, dass
                # Treffer nichts tun, und haelt es fuer einen Fehler.
                anteil = max(0.0, min(1.0, k.unverwundbar / K.GEFECHT["schutz"]))
                breit = 24
                pygame.draw.rect(ziel, (16, 11, 8),
                                 (int(p.x) - breit // 2, int(p.y) - 34, breit, 3))
                pygame.draw.rect(ziel, K.C_TEAL,
                                 (int(p.x) - breit // 2, int(p.y) - 34,
                                  int(breit * anteil), 3))
                pygame.draw.circle(ziel, K.C_TEAL, (int(p.x), int(p.y)),
                                   int(13 + 5 * anteil), 1)
            if eigen and self.mit_teams:
                # Mit Mannschaften traegt auch die eigene Figur die
                # Mannschaftsfarbe. Der Strich darueber sagt: das bist du.
                pygame.draw.rect(ziel, K.C_CREAM,
                                 (int(p.x) - 3, int(p.y) - 31, 7, 1))
            breite = 24
            if k.am_boden:
                # Am Boden zeigt der Balken, wie weit das Aufhelfen ist -
                # wichtiger als das Leben, das ohnehin null ist.
                pygame.draw.rect(ziel, (16, 11, 8),
                                 (int(p.x) - breite // 2, int(p.y) - 18, breite, 3))
                pygame.draw.rect(ziel, K.C_TEAL,
                                 (int(p.x) - breite // 2, int(p.y) - 18,
                                  int(breite * k.revive_stand), 3))
                if (not eigen and self._darf_helfen(self.ich, k)
                        and self.ich.pos.distance_to(k.pos)
                        <= K.REVIVE["reichweite"] * 2.5):
                    # In Reichweite: was geht. Das Ziehen steht dabei, weil
                    # man es sonst nie entdeckt - es ist die eine Taste,
                    # die man nur in dieser Lage braucht.
                    taste_e = self._tastenname("nutzen")
                    taste_g = self._tastenname("ziehen")
                    SCHRIFT.zeichnen(ziel, "[%s] AUF  [%s] ZIEHEN"
                                     % (taste_e, taste_g),
                                     int(p.x), int(p.y) + 14, K.C_TEAL, 1,
                                     ausrichtung="mitte")
                if k.ruf_zeigen > 0.0:
                    self._ruf_marke(ziel, p, k)
                continue
            anteil = max(0.0, min(1.0, k.leben / k.max_leben))
            pygame.draw.rect(ziel, (16, 11, 8),
                             (int(p.x) - breite // 2, int(p.y) - 18, breite, 3))
            pygame.draw.rect(ziel, farbe,
                             (int(p.x) - breite // 2, int(p.y) - 18,
                              int(breite * anteil), 3))

    @staticmethod
    def _teamzeichen(ziel, x: int, y: int, kombi: dict) -> None:
        """Das Farbzeichen einer Mannschaft: Rumpffarbe mit Akzentpunkt.

        Dieselben beiden Farben, die auch die Figur traegt. Sie stehen hier
        nicht zur Zierde: wer sie einmal neben dem Mannschaftsnamen gesehen
        hat, erkennt die Gestalt auf der anderen Seite des Raums wieder,
        ohne ihren Namen lesen zu muessen.
        """
        pygame.draw.rect(ziel, (14, 10, 7), (x - 1, y - 1, 9, 9))
        pygame.draw.rect(ziel, kombi["kante"], (x, y, 7, 7))
        pygame.draw.rect(ziel, kombi["rumpf"], (x + 1, y + 1, 5, 5))
        pygame.draw.rect(ziel, kombi["akzent"], (x + 2, y + 2, 3, 3))

    def _anzeige(self, ziel) -> None:
        """Die Anzeige steht seit 0.27 in anzeige.py."""
        self.hud.zeichnen(ziel)

    @property
    def gegner_rest(self) -> int:
        """Wie viele Gegner die laufende Welle noch hat - auch die, die noch
        nicht losgeschickt sind. Beim Gast, was der Gastgeber meldet."""
        if self.ist_gastgeber:
            return (sum(1 for g in self.gegner_offen if g.lebt)
                    + len(self.welle_rest))
        return self._gegner_rest

    def boss_stand(self):
        """(Name, Anteil Leben) des Bosses dieser Welle, oder None.

        Beim Gast aus den gemeldeten Gegnern - einen Boss gibt es je Welle
        hoechstens einmal, also ist der erste, den man findet, der richtige.
        """
        if self.ist_gastgeber:
            b = self.boss
            if b is None or not b.lebt:
                return None
            return K.BOSSE[b.art]["name"], max(0.0, b.leben) / b.max_leben
        for eintrag in self._fremde_gegner:
            art = eintrag[4]
            if K.ist_boss(art):
                return K.BOSSE[art]["name"], float(eintrag[5])
        return None

    # Das Pausenmenue seit 0.32, nach dem Vorbild von Helldivers 2: kein
    # Kasten in der Mitte, sondern eine dunkle Spalte am linken Rand, in
    # der die Eintraege nacheinander aufklappen, und rechts eine Tafel mit
    # dem, was man wissen will - welche Runde, was als Naechstes kommt,
    # und was der gewaehlte Eintrag tut. Das Gefecht bleibt rechts davon
    # sichtbar: es laeuft weiter, und das soll man sehen.
    MENUE_SPALTE = 230              # Breite der linken Spalte
    MENUE_OBEN = 76                 # erster Eintrag
    MENUE_ZEILE = 22                # Abstand der Eintraege
    MENUE_HILFE = {
        "weiter": "ZURÜCK INS SPIEL.",
        "starten": "STARTET DIE NÄCHSTE GEPLANTE RUNDE FÜR ALLE.",
        "starten_kos": "STARTET, SOBALD ALLE DIE KOSMETIK GELADEN HABEN.",
        "planen": "SPIELART, KARTE UND REGELN DER NÄCHSTEN RUNDE. GEHT AUCH MIT P.",
        "neu": "BRICHT DIE RUNDE AB UND STARTET SIE NEU.",
        "teams": "BOTS EINSTELLEN UND SPIELER EINEM TEAM ZUTEILEN.",
        "ausruestung": "KLASSE, WAFFEN, AUSSEHEN. IN DER LOBBY SOFORT, IN EINER "
                       "RUNDE AB DEM NÄCHSTEN EINSTIEG.",
        "konto": "ANMELDEN, ABMELDEN UND DEINE ZAHLEN ANSEHEN.",
        "kosmetik": "TON UND BILD DEINER BLENDGRANATE BEARBEITEN.",
        "shop": "FIGUREN, LEUCHTSPUREN, KAPSELN UND MEHR. EINE DEMO: KEIN ECHTES GELD.",
        "kino": "ALLE ZWISCHENSEQUENZEN ZUM ANSEHEN. DIE LOBBY LÄUFT WEITER.",
        "einstellungen": "BILD, TON, TASTEN, BARRIEREFREIHEIT UND NETZ.",
        "code": "KOPIERT DEN CODE. WER IHN UNTER LOBBY BEITRETEN EINGIBT, KOMMT ZU DIR.",
        "suchen": "OFFENE LOBBYS ANSEHEN ODER EINEN CODE EINGEBEN.",
        "freunde": "FREUNDE IN DEINE LOBBY EINLADEN ODER ZU IHNEN GEHEN.",
        "raus": "ZURÜCK IN DEINE EIGENE LOBBY.",
        "respawn": "DU STIRBST UND STEIGST NEU EIN. HAT DICH GERADE EIN GEGNER GETROFFEN, ZÄHLT DER ABSCHUSS FÜR IHN.",
        "lobby": "BEENDET DIE RUNDE. ALLE GEHEN ZURÜCK IN DIE LOBBY.",
        "beenden": "SCHLIESST DAS SPIEL.",
    }

    def _menue_flaechen(self) -> list:
        """Wo die Eintraege stehen - fuer das Bild und fuer die Maus."""
        n = len(self._menue_baut())
        # Viele Eintraege ruecken zusammen (seit 0.34.225): beim Gastgeber in der
        # Lobby stand SPIEL BEENDEN sonst auf den Tastenhinweisen am unteren Rand.
        schritt = min(self.MENUE_ZEILE, (K.GAME_H - 34 - self.MENUE_OBEN) // max(1, n))
        return [pygame.Rect(16, self.MENUE_OBEN + i * schritt,
                            self.MENUE_SPALTE - 30, min(19, schritt - 1))
                for i in range(n)]

    def _teams_flaechen(self) -> list:
        """Je Zeile des Team-Managers ihr Rechteck. Bot-Zeilen und Spieler
        stehen in zwei Bloecken mit etwas Luft dazwischen."""
        raus = []
        zeilen = self._tm_zeilen()
        # Bei vielen Spielern enger, damit alles auf die Tafel passt.
        platz = K.GAME_H - 52 + 8 - 64 - 86 - 14
        schritt = max(10, min(15, platz // max(1, len(zeilen))))
        y = 86
        vorher = None
        for art, _wert in zeilen:
            if vorher is not None and (art == "mensch") != (vorher == "mensch"):
                y += 14
            raus.append(pygame.Rect(140, y - 3, 360, min(13, schritt - 1)))
            y += schritt
            vorher = art
        return raus

    def _menue_maus(self, ev) -> None:
        """Die Maus im Menue: zeigen waehlt, Linksklick loest aus.

        Rechtsklick geht eine Ebene zurueck wie Esc. Das Rad blaettert.
        """
        if ev.type == pygame.MOUSEWHEEL:
            if ev.y:
                self._menue_taste(pygame.K_UP if ev.y > 0 else pygame.K_DOWN)
            return
        pos = self.app.zu_spiel(ev.pos)
        if self.menue_teams:
            for i, r in enumerate(self._teams_flaechen()):
                if r.collidepoint(pos):
                    self.menue_zeile = i
                    if ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
                        # Links vom Wert ("<") zurueck, sonst weiter.
                        self._menue_taste(pygame.K_LEFT if pos[0] < r.right - 70
                                          and pos[0] >= r.right - 110
                                          else pygame.K_RETURN)
                    break
            if ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 3:
                self.menue_teams = False
            return
        if ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 3:
            self._menue_zu()
            return
        for i, r in enumerate(self._menue_flaechen()):
            if r.collidepoint(pos):
                if self.menue != i and ev.type == pygame.MOUSEMOTION:
                    self.app.klaenge.spielen("menue", 0.25)
                self.menue = i
                if ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
                    eintraege = self._menue_baut()
                    self._menue_wirken(eintraege[i][0], True, True)
                return

    def _aufklappen(self, i: int) -> float:
        """0 bis 1: wie weit Eintrag i schon aufgeklappt ist."""
        return ui.aufklappen(self._zeit - self._menue_seit, i)

    def _menue_zeichnen(self, ziel) -> None:
        """Der Deckel ueber dem laufenden Gefecht.

        Halb durchsichtig, damit man sieht, dass es weitergeht - das ist
        keine Kosmetik, sondern eine Warnung: wer hier steht, steht auch
        in der Welt herum und kann erschossen werden.
        """
        f = SCHRIFT
        deckel = pygame.Surface((K.GAME_W, K.GAME_H), pygame.SRCALPHA)
        deckel.fill((9, 6, 5, 120))
        ziel.blit(deckel, (0, 0))

        if self.menue_teams:
            deckel.fill((9, 6, 5, 110))
            ziel.blit(deckel, (0, 0))
            self._menue_teams_zeichnen(ziel)
            return

        sp = self.MENUE_SPALTE
        spalte = pygame.Surface((sp, K.GAME_H), pygame.SRCALPHA)
        # Fast deckend: Minikarte und Lebensbalken liegen unter der Spalte
        # und sollen nicht durch die Eintraege scheinen.
        spalte.fill((9, 6, 5, 246))
        ziel.blit(spalte, (0, 0))
        pygame.draw.line(ziel, K.C_MUTED_DK, (sp, 0), (sp, K.GAME_H))

        auf = self._aufklappen(0)
        f.zeichnen(ziel, "PAUSE", 16 - int((1 - auf) * 20), 20, K.C_AMBER, 3)
        f.zeichnen(ziel, "DIE LOBBY LÄUFT WEITER" if self.in_lobby
                   else "DAS GEFECHT LÄUFT WEITER", 16, 48, K.C_RED, 1)
        pygame.draw.line(ziel, K.C_MUTED_DK, (16, 62), (sp - 14, 62))

        eintraege = self._menue_baut()
        self.menue = max(0, min(len(eintraege) - 1, self.menue))
        flaechen = self._menue_flaechen()
        for i, ((schluessel, text, wert), r) in enumerate(zip(eintraege, flaechen)):
            p = self._aufklappen(i + 1)
            if p <= 0.0:
                continue
            r = r.move(-int((1.0 - p) * 36), 0)
            if self.menue_fragt(schluessel):
                text, wert = "SICHER? NOCH EINMAL DRÜCKEN", ""
            ui.spalteneintrag(ziel, r, text, i == self.menue,
                              schluessel in ("beenden", "raus", "lobby"), wert)
            # Eine Trennlinie vor dem Weg hinaus: was ins Spiel fuehrt,
            # und was aus ihm heraus, soll man nicht verwechseln.
            if i + 1 < len(eintraege) and eintraege[i + 1][0] in (
                    "suchen", "raus", "lobby") and schluessel not in (
                    "suchen", "raus", "lobby"):
                pygame.draw.line(ziel, K.C_MUTED_DK, (r.x, r.bottom + 1),
                                 (r.right, r.bottom + 1))

        f.zeichnen(ziel, "MAUS ODER PFEILE, ENTER", 16, K.GAME_H - 30,
                   K.C_MUTED_DK, 1)
        f.zeichnen(ziel, "[ESC] ODER RECHTSKLICK: ZURÜCK", 16, K.GAME_H - 19,
                   K.C_MUTED_DK, 1)
        self._menue_tafel(ziel, eintraege[self.menue][0] if eintraege else "")

    def _menue_tafel(self, ziel, gewaehlt: str) -> None:
        """Rechts: diese Runde, die naechste, und was der Eintrag tut."""
        f = SCHRIFT
        p = self._aufklappen(2)
        if p <= 0.0:
            return
        breite = 226
        r = pygame.Rect(K.GAME_W - breite - 18 + int((1.0 - p) * 40), 20,
                        breite, 0)
        zeilen: list[tuple] = []        # (text, farbe, skala)
        if self.in_lobby:
            zeilen.append(("LOBBY", K.C_TEAL, 2))
        else:
            zeilen.append((K.MODI[self.modus]["name"], K.C_AMBER, 2))
        karte = (self.karte_kopf.get("name") or self.karte or "TESTKARTE")
        zeilen.append(("KARTE  %s" % str(karte).upper(), K.C_MUTED, 1))
        zeilen.append(("SPIELER  %d" % len(self.kaempfer), K.C_MUTED, 1))
        if not self.in_lobby:
            if self.regeln["runden"]:
                zeilen.append((self.runden_text(), K.C_MUTED, 1))
            elif self.ende_art == "zeit" and self.rest > 0 and self._uhr_laeuft():
                m, sek = divmod(int(self.rest), 60)
                zeilen.append(("NOCH  %d:%02d" % (m, sek), K.C_MUTED, 1))
            if self.mit_teams:
                zeilen.append(("PUNKTE  %s" % " : ".join(
                    str(x) for x in self.teampunkte), K.C_MUTED, 1))
        zeilen.append(("", K.C_MUTED, 1))
        zeilen.append(("NÄCHSTE RUNDE", K.C_AMBER, 1))
        if self.in_lobby or not self.plan_laeuft:
            naechste = R.kurz(self.plan[0], self._umfeld()) if self.plan else "-"
        else:
            naechste = self.plan_ausblick()
        zeilen.append((naechste, K.C_CREAM, 1))
        if self.ist_gastgeber:
            from .sitzung import code_zeile
            zeilen.append(("", K.C_MUTED, 1))
            zeilen.append(("ONLINE-CODE", K.C_AMBER, 1))
            zeilen.append((code_zeile(self),
                           K.C_CREAM if self.gastgeber.code else K.C_MUTED, 1))
            if not self.gastgeber.nur_lokal:
                zeilen.append(("LAN  %s" % self.gastgeber.adresse,
                               K.C_MUTED_DK, 1))
        hilfe = self.MENUE_HILFE.get(gewaehlt, "")
        # Hoehe ausrechnen, dann zeichnen: Text, der sich umbricht, zaehlt
        # mehrfach.
        def umbrechen(text, skala):
            worte, raus, zeile = text.split(), [], ""
            for w in worte:
                probe = (zeile + " " + w).strip()
                if f.breite(probe, skala) > breite - 20 and zeile:
                    raus.append(zeile)
                    zeile = w
                else:
                    zeile = probe
            return raus + ([zeile] if zeile else [""])
        gesetzt = []
        for text, farbe, skala in zeilen:
            for t in umbrechen(text, skala):
                gesetzt.append((t, farbe, skala))
        hoehe = 14 + sum(18 if sk == 2 else 10 for _t, _f, sk in gesetzt)
        if hilfe:
            hilfe_zeilen = umbrechen(hilfe, 1)
            hoehe += 12 + 10 * len(hilfe_zeilen)
        r.height = hoehe
        ui.kasten(ziel, r, K.C_MUTED_DK, (12, 9, 7), 5)
        y = r.y + 8
        for text, farbe, skala in gesetzt:
            f.zeichnen(ziel, text, r.x + 10, y, farbe, skala)
            y += 18 if skala == 2 else 10
        if hilfe:
            y += 4
            pygame.draw.line(ziel, K.C_MUTED_DK, (r.x + 10, y), (r.right - 10, y))
            y += 6
            for t in hilfe_zeilen:
                f.zeichnen(ziel, t, r.x + 10, y, K.C_TEAL, 1)
                y += 10

    def _menue_teams_zeichnen(self, ziel) -> None:
        f = SCHRIFT
        mitte = K.GAME_W // 2
        # Eine deckende Tafel: Lobbykopf, Hotbar und Punktestand lagen
        # sonst unter der Schrift und machten sie unleserlich.
        tafel = pygame.Rect(110, 8, K.GAME_W - 220, K.GAME_H - 52)
        ui.kasten(ziel, tafel, K.C_MUTED_DK, (12, 9, 7), 5)
        f.zeichnen(ziel, "TEAMS UND BOTS", mitte, 24, K.C_AMBER, 3,
                   ausrichtung="mitte")
        if self.in_lobby:
            unter = "NÄCHSTE RUNDE: " + R.kurz(self._tm_regeln(), self._umfeld())
        else:
            unter = "GILT SOFORT, IN DER LAUFENDEN RUNDE"
        f.zeichnen(ziel, ui.kuerzen(unter, 440), mitte, 48, K.C_MUTED, 1,
                   ausrichtung="mitte")
        f.zeichnen(ziel, "PFEILE ODER KLICK: VERSTELLEN", mitte, 60,
                   K.C_MUTED_DK, 1, ausrichtung="mitte")
        zeilen = self._tm_zeilen()
        flaechen = self._teams_flaechen()
        if zeilen:
            self.menue_zeile = max(0, min(len(zeilen) - 1, self.menue_zeile))
        else:
            f.zeichnen(ziel, "IN DIESER SPIELART GIBT ES WEDER BOTS NOCH TEAMS.",
                       mitte, 100, K.C_MUTED, 1, ausrichtung="mitte")
        for i, (zeile, r) in enumerate(zip(zeilen, flaechen)):
            aktiv = (i == self.menue_zeile)
            if aktiv:
                pygame.draw.rect(ziel, (24, 17, 12), r)
                pygame.draw.rect(ziel, K.C_AMBER, (r.x, r.y, 3, r.h))
            name, wert, farbe = self.tm_text(zeile)
            if zeile[0] == "mensch":
                k = self.kaempfer.get(zeile[1])
                if k is not None and k.team_fest:
                    name += "  (FEST)"
            f.zeichnen(ziel, name, r.x + 14, r.y + 3,
                       K.C_CREAM if aktiv else K.C_MUTED, 1)
            f.zeichnen(ziel, "<", r.right - 100, r.y + 3,
                       K.C_AMBER if aktiv else K.C_MUTED_DK, 1)
            f.zeichnen(ziel, wert, r.right - 52, r.y + 3, farbe, 1,
                       ausrichtung="mitte")
            f.zeichnen(ziel, ">", r.right - 10, r.y + 3,
                       K.C_AMBER if aktiv else K.C_MUTED_DK, 1)
        y = (flaechen[-1].bottom + 14) if flaechen else 120
        # Wie es steht: Menschen und Bots je Mannschaft.
        if self._tm_teams():
            teile = []
            for i, n in enumerate(K.TEAMS["namen"]):
                if self.in_lobby:
                    menschen = sum(1 for k in self._tm_menschen() if k.team_wunsch == i)
                    teile.append("%s %d" % (n, menschen))
                else:
                    menschen = sum(1 for k in self._tm_menschen() if k.team == i)
                    bots = sum(1 for k in self._bots() if k.team == i)
                    teile.append("%s %d + %d BOTS" % (n, menschen, bots))
            f.zeichnen(ziel, "   ".join(teile), mitte, y, K.C_MUTED, 1,
                       ausrichtung="mitte")
        elif not self.in_lobby and self._tm_bots():
            f.zeichnen(ziel, "%d SPIELER, %d BOTS" % (len(self._tm_menschen()),
                                                     len(self._bots())),
                       mitte, y, K.C_MUTED, 1, ausrichtung="mitte")
        # Was die gewaehlte Zeile tut.
        hilfe = ""
        if zeilen:
            art = zeilen[self.menue_zeile][0]
            hilfe = {
                "fuellen": "FÜLLT DIE TEAMS MIT BOTS GLEICH GROSS AUF. WER DAZUKOMMT, ERSETZT EINEN BOT.",
                "bots": "SO VIELE BOTS SPIELEN IMMER MIT. ZUSAMMEN MIT AUFFÜLLEN GILT DIE GRÖSSERE ZAHL.",
                "mensch": ("IN DIESEM TEAM IST DER SPIELER IN DER NÄCHSTEN RUNDE."
                           if self.in_lobby else "DER SPIELER WECHSELT SOFORT UND STEIGT IM NEUEN TEAM EIN."),
            }.get(art, "")
        if hilfe:
            # Zwei Zeilen, wenn noetig - die Tafel ist schmaler als das Bild.
            worte, zeilen_h, jetzt = hilfe.split(), [], ""
            for w in worte:
                if f.breite(jetzt + " " + w) > tafel.width - 30 and jetzt:
                    zeilen_h.append(jetzt)
                    jetzt = w
                else:
                    jetzt = (jetzt + " " + w).strip()
            zeilen_h.append(jetzt)
            for j, z in enumerate(zeilen_h[-2:]):
                f.zeichnen(ziel, z, mitte, tafel.bottom - 40 + j * 11,
                           K.C_TEAL, 1, ausrichtung="mitte")
        f.zeichnen(ziel, "[ESC] ZURÜCK", mitte, tafel.bottom - 14,
                   K.C_MUTED_DK, 1, ausrichtung="mitte")

    # ── Siegtafel ────────────────────────────────────────────────────
    #
    # Gebaut wie in den Spielen, die das seit Jahren machen: die beiden
    # Mannschaften nebeneinander, jede in ihrer Farbe, innerhalb der
    # Mannschaft sortiert. Der Sinn ist nicht Zierde - man soll nach einer
    # Runde in drei Sekunden sehen, wie sie gelaufen ist, und dafuer
    # muessen die eigenen Leute beieinander stehen und nicht zwischen den
    # Gegnern verteilt.
    #
    # Je Zeile: Platz, Name, das **Zeichen** der meistbenutzten Waffe
    # (kein Name - auf zwanzig Pixel passt keiner, und ein Zeichen liest
    # sich schneller), Abschuesse, Tode, das Verhaeltnis der Runde und
    # der, den man am oeftesten erwischt hat.

    def _tafel_zeilen(self) -> list[dict]:
        """Was auf der Siegtafel steht, je Spieler eine Zeile.

        Die Zahlen kommen aus `endwerte` - beim Gastgeber gerechnet, beim
        Gast aus der Endmeldung. Faellt das aus (eine aeltere Gegenstelle
        zum Beispiel), wird aus den Kaempfern gebaut, was noch da ist:
        lieber eine magere Tafel als gar keine.
        """
        zeilen = []
        for nummer, eintrag in sorted((self.endwerte or {}).items(),
                                      key=lambda p: int(p[0])):
            if not isinstance(eintrag, dict):
                continue
            werte = eintrag.get("werte") or {}
            zeilen.append({
                "nummer": int(nummer),
                "name": str(eintrag.get("name")
                            or getattr(self.kaempfer.get(int(nummer)),
                                       "name", "?")),
                "team": int(eintrag.get("team", -1)),
                "abschuesse": int(werte.get("abschuesse", 0)),
                "tode": int(werte.get("tode", 0)),
                "waffe": self._lieblingswaffe(eintrag.get("waffen")),
                "opfer": self._haeufigstes_opfer(eintrag.get("opfer")),
                "mvp_punkte": float(werte.get("mvp_punkte", 0) or 0),
                "mvp": bool(werte.get("mvp", 0)),
                "stat": eintrag.get("stat") if isinstance(eintrag.get("stat"), dict) else {},
            })
        if not zeilen:
            for k in self.kaempfer.values():
                zeilen.append({"nummer": k.nummer, "name": k.name,
                               "team": k.team, "abschuesse": k.abschuesse,
                               "tode": k.tode, "waffe": "", "opfer": "",
                               "mvp_punkte": 0.0, "mvp": False, "stat": {}})
        zeilen.sort(key=lambda z: (-z["mvp_punkte"], -z["abschuesse"],
                                   z["tode"], z["name"]))
        return zeilen

    @staticmethod
    def _lieblingswaffe(waffen) -> str:
        """Womit am meisten geschossen wurde. Leer, wenn mit nichts.

        Gezaehlt wird nach Schuessen und nicht nach Abschuessen: gefragt
        ist, was jemand **benutzt** hat, und wer eine Runde lang mit dem
        Scharfschuetzen danebenhaelt, hat trotzdem mit ihm gespielt.
        """
        if not isinstance(waffen, dict) or not waffen:
            return ""
        bestes, meiste = "", 0
        for name, zahlen in waffen.items():
            if not isinstance(zahlen, dict) or name not in K.WAFFEN:
                continue
            wieviel = int(zahlen.get("schuesse", 0) or 0)
            if wieviel > meiste:
                bestes, meiste = name, wieviel
        return bestes

    def _haeufigstes_opfer(self, opfer) -> str:
        """Wen dieser Spieler am oeftesten erwischt hat.

        Seit 0.31 kommt `opfer` als Liste mit Namen (_opfer_liste) - so,
        wie es auch gebucht wird. Ein Gastgeber von davor schickte ein
        Woerterbuch nach Spielernummer; das geht weiter.
        """
        if isinstance(opfer, list):
            bester, meiste = "", 0
            for o in opfer:
                if not isinstance(o, dict):
                    continue
                try:
                    zahl = int(o.get("anzahl", 0))
                except (TypeError, ValueError):
                    continue
                if zahl > meiste and o.get("name"):
                    bester, meiste = str(o["name"])[:24], zahl
            return bester
        if not isinstance(opfer, dict) or not opfer:
            return ""
        bester, meiste = "", 0
        for nummer, zahl in opfer.items():
            try:
                zahl = int(zahl)
                nummer = int(nummer)
            except (TypeError, ValueError):
                continue
            if zahl <= meiste:
                continue
            eintrag = (self.endwerte or {}).get(str(nummer)) or {}
            name = eintrag.get("name") or getattr(
                self.kaempfer.get(nummer), "name", "")
            if name:
                bester, meiste = str(name), zahl
        return bester

    def tafel_seite(self) -> int:
        """Welche Seite der Siegtafel steht (seit 0.34.154): 0 Uebersicht,
        1 Statistik. Von selbst alle K.SIEGTAFEL wechsel Sekunden, mit TAB fest."""
        fest = self.__dict__.get("_tafel_seite_fest")
        if fest is not None:
            return int(fest)
        ab = self.__dict__.get("_tafel_ab")
        if ab is None:
            self._tafel_ab = ab = self._zeit
        return int((self._zeit - ab) // K.SIEGTAFEL["wechsel"]) % 2

    def _endtafel(self, ziel) -> None:
        # Fast blickdicht. Vorher schimmerten Namen und die ganze Anzeige
        # durch die Tafel, und beides stand quer durch die Zahlen, die man
        # eigentlich lesen wollte.
        deckel = pygame.Surface((K.GAME_W, K.GAME_H), pygame.SRCALPHA)
        deckel.fill((9, 6, 5, 246))
        ziel.blit(deckel, (0, 0))
        f = SCHRIFT
        farbe_kopf = K.C_AMBER
        if self.mit_teams:
            if 0 <= self.sieger_team < len(K.TEAMS["namen"]):
                kopf = "%s GEWINNT" % K.TEAMS["namen"][self.sieger_team]
                farbe_kopf = K.TEAMS["kombi"][self.sieger_team]["hud"]
            else:
                kopf = "UNENTSCHIEDEN"
            if self.regeln["zone"]:
                unter = "%d : %d IM KREIS" % (int(self.zone_stand[0]),
                                              int(self.zone_stand[1]))
            else:
                unter = "%s %d : %d %s" % (K.TEAMS["namen"][0],
                                           self.teampunkte[0],
                                           self.teampunkte[1],
                                           K.TEAMS["namen"][1])
        elif self.regeln["revive"]:
            kopf = "ALLE GEFALLEN"
            unter = "WELLE %d ERREICHT" % max(1, self.welle)
        else:
            kopf = "RUNDE VORBEI"
            unter = "WELLE %d" % self.welle if self.mit_gegnern else ""
        f.zeichnen(ziel, kopf, K.GAME_W // 2, 22, farbe_kopf, 3,
                   ausrichtung="mitte")
        if unter:
            f.zeichnen(ziel, unter, K.GAME_W // 2, 48, K.C_MUTED, 1,
                       ausrichtung="mitte")

        zeilen = self._tafel_zeilen()
        statistik = self.tafel_seite() == 1
        # Welche Seite: beide Namen, die aktive hell (seit 0.34.154).
        for i_, (text_, links_) in enumerate((("ÜBERSICHT", True), ("STATISTIK", False))):
            f.zeichnen(ziel, text_, K.GAME_W // 2 + (-8 if links_ else 8), 71,
                       K.C_CREAM if (i_ == 1) == statistik else K.C_MUTED_DK, 1,
                       ausrichtung="rechts" if links_ else "links")
        mvp = next((z for z in zeilen if z.get("mvp")), None)
        if mvp is not None:
            f.zeichnen(ziel, "MVP: %s  ·  %.0f PUNKTE" % (
                mvp["name"], mvp["mvp_punkte"]), K.GAME_W // 2, 62,
                K.C_AMBER, 1, ausrichtung="mitte")
        if self.mit_teams:
            breite = 300
            hoch = self._tafel_hoehe(max(
                len([z for z in zeilen if z["team"] == 0]),
                len([z for z in zeilen if z["team"] == 1])))
            oben = max(78, (K.GAME_H - hoch) // 2)
            for seite in range(2):
                x = 10 + seite * (K.GAME_W - 2 * 10 - breite)
                self._tafel_spalte(ziel, x, oben, breite,
                                   [z for z in zeilen if z["team"] == seite],
                                   seite)
            ohne = [z for z in zeilen if not 0 <= z["team"] < 2]
            if ohne:
                self._tafel_spalte(ziel, (K.GAME_W - breite) // 2,
                                   oben + hoch + 8, breite, ohne, -1)
        else:
            breite = 360
            oben = max(78, (K.GAME_H - self._tafel_hoehe(len(zeilen))) // 2)
            self._tafel_spalte(ziel, (K.GAME_W - breite) // 2, oben, breite,
                               zeilen, -1)
        laden.verdienst_zeichnen(ziel, self.coins_runde, K.GAME_W // 2, K.GAME_H - 52)
        if self.plan_laeuft and self.plan_weiter >= 0:
            # Was als Naechstes kommt, und wann. Ohne das stand man vor der
            # Tafel und wusste nicht, ob noch etwas passiert.
            f.zeichnen(ziel, "WEITER IN %d:  %s" % (
                int(self.plan_weiter + 0.99), self.plan_ausblick()),
                K.GAME_W // 2, K.GAME_H - 30, K.C_AMBER, 1,
                ausrichtung="mitte")
        f.zeichnen(ziel, "[%s] ANDERE TAFEL  ·  [ESC] MENÜ" % self._tastenname("inventar"),
                   K.GAME_W // 2, K.GAME_H - 18, K.C_MUTED_DK, 1, ausrichtung="mitte")

    @staticmethod
    def _tafel_hoehe(zeilen: int) -> int:
        return 16 + 11 * max(1, zeilen) + 14

    def _tafel_spalte(self, ziel, x: int, y: int, breite: int, zeilen: list,
                      team: int) -> None:
        """Eine Mannschaft als Block: Kopf, Spaltentitel, Zeilen."""
        f = SCHRIFT
        if 0 <= team < len(K.TEAMS["kombi"]):
            kombi = K.TEAMS["kombi"][team]
            hell, dunkel = kombi["hud"], kombi["hud_dunkel"]
            name = kombi["name"]
        else:
            hell, dunkel, name = K.C_CREAM, K.C_MUTED_DK, "ALLE"
        rand = pygame.Rect(x, y, breite, self._tafel_hoehe(len(zeilen)))
        pygame.draw.rect(ziel, (14, 10, 8), rand)
        pygame.draw.rect(ziel, dunkel, rand, 1)
        # Ein voller Balken in der Mannschaftsfarbe ueber dem Block: die
        # Farbe muss man sehen, bevor man einen Namen liest.
        pygame.draw.rect(ziel, hell, (x, y, breite, 2))
        if 0 <= team < len(K.TEAMS["kombi"]):
            self._teamzeichen(ziel, x + 5, y + 6, K.TEAMS["kombi"][team])
        f.zeichnen(ziel, name, x + (16 if team >= 0 else 5), y + 6, hell, 1)
        if self.tafel_seite() == 1:
            self._statistik_block(ziel, x, y, breite, zeilen, hell, dunkel)
            return

        # Spaltentitel. "K/D" steht fuer die Runde, nicht fuer die
        # Bestenliste - deshalb "RUNDE" darunter und nicht mehr.
        sx = self._tafel_spalten(x, breite)
        kopfzeile = y + 6
        if self.mit_ball:
            # Autoball: nur die Tore. Abschuesse, Tode und Opfer gibt es
            # dort nicht, sie stuenden als lauter Nullen da.
            f.zeichnen(ziel, "TORE", sx["abschuesse"], kopfzeile, dunkel, 1, 1, "rechts")
            zy = y + 18
            for platz, z in enumerate(zeilen, 1):
                eigen = (self.ich is not None and z["nummer"] == self.ich.nummer)
                if eigen:
                    pygame.draw.rect(ziel, (30, 22, 16), (x + 2, zy - 2, breite - 4, 11))
                farbe = hell if eigen else (K.C_CREAM if platz == 1 else K.C_MUTED)
                f.zeichnen(ziel, "%d" % platz, x + 6, zy, dunkel, 1)
                f.zeichnen(ziel, ui.kuerzen(z["name"], sx["waffe"] - x - 20),
                           x + 16, zy, farbe, 1)
                f.zeichnen(ziel, "%d" % self.tore_von.get(z["nummer"], 0),
                           sx["abschuesse"], zy, farbe, 1, 1, "rechts")
                zy += 11
            return
        f.zeichnen(ziel, "A", sx["abschuesse"], kopfzeile, dunkel, 1, 1, "rechts")
        f.zeichnen(ziel, "T", sx["tode"], kopfzeile, dunkel, 1, 1, "rechts")
        f.zeichnen(ziel, "K/D", sx["kd"], kopfzeile, dunkel, 1, 1, "rechts")
        f.zeichnen(ziel, "ERLEDIGT", sx["opfer"], kopfzeile, dunkel, 1)

        zy = y + 18
        for platz, z in enumerate(zeilen, 1):
            eigen = (self.ich is not None and z["nummer"] == self.ich.nummer)
            if eigen:
                pygame.draw.rect(ziel, (30, 22, 16), (x + 2, zy - 2,
                                                      breite - 4, 11))
            farbe = hell if eigen else (K.C_CREAM if platz == 1 else K.C_MUTED)
            f.zeichnen(ziel, "%d" % platz, x + 6, zy, dunkel, 1)
            f.zeichnen(ziel, ui.kuerzen(z["name"], sx["waffe"] - x - 20),
                       x + 16, zy, farbe, 1)
            # Nur das Zeichen der Waffe. Ein Name passt nicht, und ein
            # abgeschnittener Name sagt weniger als ein Umriss.
            if z["waffe"]:
                bild = self.renderer.bilder.bild("waffe_" + z["waffe"])
                ziel.blit(bild, (sx["waffe"], zy + 3 - bild.get_height() // 2))
            f.zeichnen(ziel, "%d" % z["abschuesse"], sx["abschuesse"], zy,
                       farbe, 1, 1, "rechts")
            f.zeichnen(ziel, "%d" % z["tode"], sx["tode"], zy, K.C_MUTED, 1,
                       1, "rechts")
            f.zeichnen(ziel, self._kd_text(z), sx["kd"], zy,
                       K.C_MUTED if z["tode"] else K.C_TEAL, 1, 1, "rechts")
            if z["opfer"]:
                f.zeichnen(ziel, ui.kuerzen(z["opfer"], x + breite - 6
                                            - sx["opfer"]),
                           sx["opfer"], zy, K.C_MUTED_DK, 1)
            zy += 11

    # Die Statistikseite (seit 0.34.154, gewuenscht nach "Statistiktafel nach
    # der Runde: wer wie viele Fahrzeuge zerstoert, wiederbelebt, erobert hat").
    _STAT_SPALTEN = (("punkte", "PKT", 182), ("schaden", "SCHADEN", 122), ("fahrzeuge", "FZG", 90),
                     ("hilfen", "HILF", 62), ("erobert", "EROB", 34), ("genau", "TREFF", 0))

    @staticmethod
    def _stat_wert(stat: dict, schluessel: str) -> int:
        if schluessel == "genau":
            schuesse = int(stat.get("schuesse", 0) or 0)
            return int(round(100.0 * int(stat.get("treffer", 0) or 0) / schuesse)) if schuesse else -1
        return int(stat.get(schluessel, 0) or 0)

    def _statistik_block(self, ziel, x: int, y: int, breite: int, zeilen: list,
                         hell, dunkel) -> None:
        """Je Spieler: verdiente Punkte, Schaden, zerstoerte Fahrzeuge,
        Wiederbelebungen, eroberte Punkte, Trefferquote. Der Beste je Spalte
        steht in Bernstein; was null ist, als Strich."""
        f = SCHRIFT
        rechts = x + breite - 6
        kopfzeile = y + 6
        for schluessel, titel, ab in self._STAT_SPALTEN:
            f.zeichnen(ziel, titel, rechts - ab, kopfzeile, dunkel, 1, 1, "rechts")
        beste = {s: max([self._stat_wert(z.get("stat") or {}, s) for z in zeilen] or [0])
                 for s, _t, _a in self._STAT_SPALTEN}
        zy = y + 18
        for platz, z in enumerate(zeilen, 1):
            stat = z.get("stat") or {}
            eigen = (self.ich is not None and z["nummer"] == self.ich.nummer)
            if eigen:
                pygame.draw.rect(ziel, (30, 22, 16), (x + 2, zy - 2, breite - 4, 11))
            farbe = hell if eigen else K.C_MUTED
            f.zeichnen(ziel, ui.kuerzen(z["name"], rechts - 200 - x - 16), x + 16, zy, farbe, 1)
            for schluessel, _titel, ab in self._STAT_SPALTEN:
                wert = self._stat_wert(stat, schluessel)
                if wert <= 0:
                    text, f_ = "-", K.C_MUTED_DK
                else:
                    text = "%d%%" % wert if schluessel == "genau" else "%d" % wert
                    f_ = K.C_AMBER if wert == beste[schluessel] else (hell if eigen else K.C_CREAM)
                f.zeichnen(ziel, text, rechts - ab, zy, f_, 1, 1, "rechts")
            zy += 11

    @staticmethod
    def _tafel_spalten(x: int, breite: int) -> dict:
        """Wo die Spalten liegen. Einmal gerechnet, zweimal benutzt -
        Kopfzeile und Zeilen muessen uebereinanderstehen."""
        rechts = x + breite - 6
        return {"waffe": rechts - 158, "abschuesse": rechts - 116,
                "tode": rechts - 96, "kd": rechts - 68, "opfer": rechts - 58}

    @staticmethod
    def _kd_text(z: dict) -> str:
        """Abschuesse je Tod. Ohne Tod steht die Zahl allein da."""
        if not z["tode"]:
            return "%d" % z["abschuesse"] if z["abschuesse"] else "-"
        return "%.1f" % (z["abschuesse"] / z["tode"])

    def verlassen(self) -> None:
        # Wer mitten in einer Runde geht - Menue, Fenster zu -, bucht sie
        # als abgebrochen; der Gastgeber auch fuer alle Gaeste.
        try:
            self._abbruch_buchen()
        except Exception:               # gehen darf daran nie scheitern
            pass
        if self.ansager is not None:
            self.ansager.schliessen()
            self.ansager = None
        aushang = self.__dict__.get("aushang")
        if aushang is not None:
            aushang.schliessen()          # aus der Serverliste (seit 0.34.155)
            self.aushang = None
        if self.ist_gastgeber:
            self.gastgeber.schliessen()
        elif self.gast is not None:
            self.gast.schliessen()
