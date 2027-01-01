"""
DUSTFRONT - Testmodus (seit 0.34.28)
====================================

Gemeldet: "Mach mir bitte einen separaten Gamemode, den man aus dem
Hauptmenue waehlt. Das soll quasi ein temporaerer Testmodus sein, wo ich
neue Features schneller testen kann ... im Spectator-Modus spawnen ... mit
extrem hoher Geschwindigkeit ueber die Map fliegen ... ELEMENTAR, dass
NICHTS in der kompletten Welt, auch spaeter nicht, mich wahrnehmen oder
beeinflussen kann ... alle Spezialaktionen ueber das Numpad ... das Numpad
soll immer on screen angezeigt werden ... alles mit Fokus auf Effizienz
und Kontrolle statt auf Verstaendlichkeit und Gefuehl."

Ein Gefecht (mehrspieler.Gefecht) als Gastgeber, das nur lokal lauscht
und ein Zufallskennwort hat - beitreten kann niemand. Gebucht wird nichts
(`_runde_buchen` und `_abbruch_buchen` sind leer): Statistiken sollen nie
auseinanderlaufen, und ein Test ist keine Runde.

**Der Beobachter.** Die eigene Figur des Gastgebers wird nach dem
Anlegen sofort wieder aus der Welt (`welt.wesen`) und aus der
Kaempferliste (`kaempfer`) genommen. Alles, was in diesem Spiel etwas
wahrnimmt oder trifft, schaut in eine dieser beiden Listen - Kugeln und
Explosionen ins Raster der Welt, Bots und Gegner in die Kaempfer, Beute
auch. Die Figur ist danach nur noch der Punkt, dem die Kamera folgt, und
kann von nichts gefunden werden, auch nicht von etwas, das spaeter dazu
kommt. Blendgranaten und Kameraruckeln treffen den Beobachter auch nicht
(abschaltbar, `blend_beobachter` / `ruckeln_beobachter`).

**Die Zeit.** Gerechnet wird in festen Schritten wie immer; der Zeitfaktor
sagt nur, wie viele davon je Bild laufen (Zeitlupe laesst Bilder aus,
Zeitraffer rechnet mehrere). Steht die Zeit, laeuft gar nichts - kein
Wesen, kein Partikel, keine Uhr eines Bots. Kamera, Menues und Spawner
laufen weiter, und was man dann spawnt, steht sofort in der Welt.

**Steuerung** (alles auch per Klick auf den Ziffernblock am Bildrand):

    0  Zeit an/aus            .  ein Schritt (1/10 s)
    +  schneller              -  langsamer
    /  KI an/aus             *  alles weg (ausser der eigenen Figur)
    7  Ebene runter           9  Ebene hoch           8  Info an/aus
    4  Spawner                5  nochmal spawnen      6  Gottmodus weiter
    1  Bot am Zeiger          2  Puppe am Zeiger      3  Figur uebernehmen
    Enter  loeschen, was am Zeiger liegt
    NUM (angeklickt)  Testmenue
    Esc  Testmenue (Karte, Einstellungen, Gottmodus einzeln, Hauptmenue)
    W A S D  fliegen, Umschalt  schneller, Mausrad  Sichtweite (bis zur
    ganzen Karte, fernsicht.py)

**Neue Features gehoeren hierher.** Was ab 0.34.28 neu ins Spiel kommt,
muss hier ausprobierbar sein: als Eintrag im Spawner (`EINTRAEGE`), als
Taste oder als Zeile im Testmenue. Siehe AGENTS.md und docs/TESTMODUS.md.
"""

from __future__ import annotations

import math
import random
import types

import pygame

from . import config as K
from . import konto as konto_modul
from . import netz
from . import plattform
from . import ui
from .anzeige import Anzeige
from . import art_figuren as figuren
from . import laden
from . import musiklagen
from .entities import Granate, Nagelfeld, Rakete, Wesen, Wurfkoerper, tod_zeigen
from . import ausruestung as ausruestung_modul
from . import fahrzeug as fahrzeug_modul
from .fahrzeug import Buggy
from .fernsicht import FernsichtTeil
from .font import SCHRIFT
from .goap import erfuellt as goap_erfuellt
from .mehrspieler import Gefecht, Kaempfer, KampfBeute, KampfGegner
from .sequenz_teil import FUNKBILDER


def verfuegbar() -> bool:
    """Den Testmodus gibt es ueberall (seit 0.34.63 auch auf iPhone und iPad).
    Mit Touch: der Ziffernblock wird angetippt, der linke Stick fliegt, der
    rechte bewegt den Zeiger, Spawner und Testmenue sind mit dem Finger zu
    bedienen (siehe touch_tippen, touch_knoepfe)."""
    return True


# ── Match-Test (seit 0.34.212) ────────────────────────────────────
# Gewuenscht: "einen Testmodus fuer Matches - Punkte zaehlen nicht, das Match
# laeuft endlos, ausser es hat ein eigenes Ende wie Ueberfall ... jede
# Match-Art testbar, mit der Testmodus-Ansicht ... Bots gegen Bots zuschauen".
def match_arten() -> list:
    """Die Spielarten, die man im Testmodus als Match laufen lassen kann."""
    return [m for m in K.MODI if not K.MODI[m].get("lobby")]


def match_eigenes_ende(modus: str) -> bool:
    """Endet diese Spielart an ihrem Ziel (Kolonne im Depot, Masten weg,
    Wagen am Ziel, gerettet)? Dann endet auch der Match-Test - und beginnt
    neu. Alles nach Punkten, Abschuessen oder Zeit laeuft endlos."""
    return bool(K.MODI.get(modus, {}).get("eigenes_ende")) or modus in K.TESTMODUS["match"]["auch_ende"]


def match_karte(modus: str, jetzt: str = "") -> str:
    """Die Karte fuer ein Match dieser Spielart: die jetzige, wenn sie passt,
    sonst die, fuer die die Spielart gebaut ist (wie die Lobby, regeln.py)."""
    from . import regeln as regel_modul
    d = {"modus": modus}
    if jetzt and jetzt in regel_modul._karten_passend(d, None):
        return jetzt
    return regel_modul._karte_wechsel(d, None) or "staubtal"


# ══════════════════════════════════════════════════════════════════
# Der Ziffernblock
# ══════════════════════════════════════════════════════════════════

# (Taste, Spalte, Zeile, Breite, Hoehe, Aufschrift auf der Taste)
# Wie ein echter Ziffernblock: + und Enter sind zwei Zeilen hoch, die 0
# zwei Spalten breit.
TASTEN = (
    ("num", 0, 0, 1, 1, "NUM"),
    ("/", 1, 0, 1, 1, "/"), ("*", 2, 0, 1, 1, "*"), ("-", 3, 0, 1, 1, "-"),
    ("7", 0, 1, 1, 1, "7"), ("8", 1, 1, 1, 1, "8"), ("9", 2, 1, 1, 1, "9"),
    ("+", 3, 1, 1, 2, "+"),
    ("4", 0, 2, 1, 1, "4"), ("5", 1, 2, 1, 1, "5"), ("6", 2, 2, 1, 1, "6"),
    ("1", 0, 3, 1, 1, "1"), ("2", 1, 3, 1, 1, "2"), ("3", 2, 3, 1, 1, "3"),
    ("enter", 3, 3, 1, 2, "ENT"),
    ("0", 0, 4, 2, 1, "0"), (".", 2, 4, 1, 1, "."),
)

# pygame-Taste -> Name im Ziffernblock. Ueber den Tastencode und, falls
# der fehlt, ueber den Scancode: mit ausgeschaltetem NumLock schicken
# manche Systeme statt KP_7 ein HOME, der Scancode bleibt aber derselbe.
_CODES = {
    pygame.K_KP0: "0", pygame.K_KP1: "1", pygame.K_KP2: "2", pygame.K_KP3: "3",
    pygame.K_KP4: "4", pygame.K_KP5: "5", pygame.K_KP6: "6", pygame.K_KP7: "7",
    pygame.K_KP8: "8", pygame.K_KP9: "9", pygame.K_KP_PERIOD: ".",
    pygame.K_KP_PLUS: "+", pygame.K_KP_MINUS: "-", pygame.K_KP_MULTIPLY: "*",
    pygame.K_KP_DIVIDE: "/", pygame.K_KP_ENTER: "enter",
}
_SCANCODES = {}
for _name, _taste in (("0", "KP_0"), ("1", "KP_1"), ("2", "KP_2"), ("3", "KP_3"),
                      ("4", "KP_4"), ("5", "KP_5"), ("6", "KP_6"), ("7", "KP_7"),
                      ("8", "KP_8"), ("9", "KP_9"), (".", "KP_PERIOD"),
                      ("+", "KP_PLUS"), ("-", "KP_MINUS"), ("*", "KP_MULTIPLY"),
                      ("/", "KP_DIVIDE"), ("enter", "KP_ENTER")):
    _code = getattr(pygame, "KSCAN_" + _taste, None)
    if _code is not None:
        _SCANCODES[_code] = _name


def numpad_name(ev):
    """Welche Taste des Ziffernblocks ein KEYDOWN ist, oder None."""
    name = _CODES.get(getattr(ev, "key", None))
    if name is None:
        name = _SCANCODES.get(getattr(ev, "scancode", None))
    return name


# Gottmodus. Die Stufen, durch die die 6 schaltet; einzeln an und aus im
# Testmenue. Gilt fuer die Figur, die man gerade steuert.
GOTT = (
    ("AUS", frozenset()),
    ("UNVERWUNDBAR", frozenset({"unverwundbar"})),
    ("UNSTERBLICH", frozenset({"unsterblich"})),
    ("UNSICHTBAR", frozenset({"unsichtbar"})),
    ("ALLES", frozenset({"unverwundbar", "unsichtbar", "munition"})),
)
GOTT_ARTEN = (
    ("unverwundbar", "UNVERWUNDBAR", "KEIN SCHADEN, KEIN RÜCKSTOSS"),
    ("unsterblich", "UNSTERBLICH", "NIMMT SCHADEN, FÄLLT NIE UNTER 1 LEBEN"),
    ("unsichtbar", "UNSICHTBAR FÜR KI", "BOTS UND GEGNER NEHMEN DICH NICHT WAHR"),
    ("munition", "UNENDLICH MUNITION", "MAGAZIN UND VORRAT BLEIBEN VOLL"),
    # Seit 0.34.201 (gewuenscht: "dass ich meine Faehigkeiten ohne Cooldown
    # verwenden kann").
    ("faehigkeiten", "FÄHIGKEITEN OHNE PAUSE", "TASTE C IST SOFORT WIEDER BEREIT"),
)


# ══════════════════════════════════════════════════════════════════
# Der Spawner
# ══════════════════════════════════════════════════════════════════

def _team_text(v) -> str:
    return K.TEAMS["namen"][v] if 0 <= v < len(K.TEAMS["namen"]) else "FREI"


def testmodus_waffen() -> list:
    """Was eine Figur im Testmodus tragen kann (seit 0.34.201): jede Waffe zum
    Schiessen - die waehlbaren, die Spezialwaffen aus dem Nachschub und der
    Raketenwerfer. Wurfwaffen liegen bei ALLE in ihrer Gruppe."""
    raus = list(K.LOADOUT["auswahl_waffen"]) + list(K.LOADOUT["nur_nachschub"]) + ["rakete"]
    return [w for w in dict.fromkeys(raus)
            if w in K.WAFFEN and K.WAFFEN[w].get("art") not in ("wurf", "nahkampf")]


def testmodus_alle() -> list:
    """ALLE im Testmodus (seit 0.34.201): jede Waffe aus K.ALLES_GRUPPEN, auch
    die nur aus dem Nachschub - auf der Gruppen-Hotbar (1 bis 8, nochmal
    druecken: naechste der Gruppe)."""
    return [w for _n, waffen in K.ALLES_GRUPPEN for w in waffen if w in K.WAFFEN]


# Einstellungen, die ein Eintrag haben kann: (Beschriftung, Werte, Text).
OPTIONEN = {
    "anzahl": ("ANZAHL", lambda: list(K.TESTMODUS["anzahlen"]), str),
    "streuung": ("STREUUNG", lambda: list(K.TESTMODUS["streuungen"]),
                 lambda v: "%d PX" % v),
    "team": ("TEAM", lambda: list(range(len(K.TEAMS["namen"]))) + [-1], _team_text),
    "waffe": ("WAFFE", lambda: ["zufall"] + list(K.LOADOUT["auswahl_waffen"]),
              lambda v: "ZUFALL" if v == "zufall" else K.WAFFEN[v]["name"]),
    "leben": ("LEBEN", lambda: list(K.TESTMODUS["leben"]),
              lambda v: "%d %%" % round(v * 100)),
    "ki": ("KI", lambda: [True, False], lambda v: "AN" if v else "AUS"),
    "winkel": ("RICHTUNG", lambda: [0, 90, 180, 270], lambda v: "%d GRAD" % v),
    # Seit 0.34.195: wie gross die Kolonne aus UEBERFALL wird.
    "umfang": ("UMFANG", lambda: ["klein", "ganz"],
               lambda v: "KLEIN (5 GLIEDER)" if v == "klein" else "GANZ (WIE IM SPIEL)"),
    "zuender": ("ZÜNDER", lambda: ["liegt", "sofort"],
                lambda v: "LIEGT, ZÜNDET" if v == "liegt" else "SOFORT"),
    # Seit 0.34.29: klassische oder zielorientierte KI (bot_goap.py).
    "hirn": ("HIRN", lambda: list(K.GOAP["arten"]), lambda v: v.upper()),
    # Seit 0.34.39: Trupps (trupp.py).
    "groesse": ("GRÖSSE", lambda: list(K.TRUPP["groessen"]), lambda v: "%d MANN" % v),
    "vorlage": ("VORLAGE", lambda: list(K.TRUPP_VORLAGEN), lambda v: v),
    # Seit 0.34.73: die Klasse (K.KLASSEN) - Waffen, Vorteile, Faehigkeit (C).
    "klasse": ("KLASSE", lambda: [""] + list(K.KLASSEN),
               lambda v: K.KLASSEN[v]["name"] if v in K.KLASSEN else "KEINE"),
    "fahrzeug": ("FAHRZEUG", lambda: ["panzer", "panzerwagen", "buggy", "krad", "jagdpanzer", "trosswagen", "spulenwagen", "funkwagen", "werfer", "tragschrauber", "kampfheli", "flakwagen", "flakpanzer", "schreiter", "brecher", "glutstampfer", "bollwerk"],
                 lambda v: v.upper()),
    "fuehrer": ("ANFÜHRER", lambda: ["funk", "ohne", "keiner"],
                lambda v: {"funk": "MIT FUNK", "ohne": "OHNE FUNK", "keiner": "KEINER"}[v]),
    "mischung": ("WAFFEN", lambda: ["gemischt", "zufall"],
                 lambda v: "GEMISCHT" if v == "gemischt" else "ZUFALL"),
    "wichtig": ("WICHTIG", lambda: [True, False], lambda v: "JA" if v else "NEIN"),
    # Seit 0.34.60: das Aussehen einer Figur (art_figuren). ZUFALL ist bei
    # Bots ein Soldat wie im Spiel, sonst irgendeins.
    "aussehen": ("AUSSEHEN", lambda: ["zufall", ""] + figuren.waehlbar() + list(K.FIGUREN_GRUPPEN["LADEN"]),
                 lambda v: "ZUFALL" if v == "zufall" else figuren.name_zeigen(v)),
    # Wer selbst eine Figur steuert: als Vorgabe das eigene Aussehen.
    "aussehen_ich": ("AUSSEHEN", lambda: ["eigen", ""] + figuren.waehlbar() + list(K.FIGUREN_GRUPPEN["LADEN"]),
                     lambda v: "EIGENES" if v == "eigen" else figuren.name_zeigen(v)),
    # Seit 0.34.61: jede Waffe aus dem Waffenpaket, auch die noch nicht
    # spielbaren - zum Ansehen an einer Figur.
    "paket_waffe": ("WAFFE", lambda: list(K.PAKET_HAND), lambda v: K.PAKET_HAND[v]),
    # Seit 0.34.62: womit eine Spielerfigur anfaengt - ALLE ist die Hotbar
    # wie sonst, jede andere Wahl ein Loadout mit dieser Waffe vorn.
    # Seit 0.34.201 auch die Spezialwaffen aus dem Nachschub (gewuenscht:
    # "dass auch Spezialwaffen dort einfach ausruestbar sind").
    "waffe_figur": ("WAFFE", lambda: ["alle"] + testmodus_waffen(),
                    lambda v: "ALLE WAFFEN" if v == "alle" else K.WAFFEN[v]["name"]),
    # Seit 0.34.131: wie gross ein Wasserfleck wird (Kacheln Radius).
    "radius": ("RADIUS", lambda: [2, 4, 7], lambda v: "%d KACHELN" % v),
    # Seit 0.34.161: Armeen (armee.py).
    "armee_groesse": ("GRÖSSE", lambda: list(K.ARMEE["groessen"]), lambda v: "%d MANN" % v),
    "armee_modus": ("MODUS", lambda: list(K.ARMEE["modi"]),
                    lambda v: "PERFEKT (GOAP)" if v == "perfekt" else "MENSCH (SEELE)"),
    "trupp_groesse": ("TRUPPS", lambda: list(K.ARMEE["trupp_groessen"]), lambda v: "JE %d MANN" % v),
    "armee_radius": ("RADIUS", lambda: [200, 350, 550, 800, 1200], lambda v: "%d PX" % v),
    "wachsamkeit": ("WACHSAMKEIT", lambda: [0, 1, 2, 3], lambda v: K.ARMEE["wach_namen"][v]),
    "front_art": ("FRONT", lambda: ["halten", "angriff"], lambda v: "HALTEN" if v == "halten" else "ANGRIFF"),
    "stirnband": ("STIRNBAND", lambda: [""] + [K.bild_kennung(n) for n, _f in K.STIRNBAND_FARBEN],
                  lambda v: "VORGABE" if not v else
                  next(n for n, _f in K.STIRNBAND_FARBEN if K.bild_kennung(n) == v)),
}
# Gekaufte Besatzung (seit 0.34.188): so viele Bots sitzen schon drin, der
# erste am Steuer. Je Fahrzeug (seit 0.34.196, gemeldet: "beim Flakwagen kann
# man gar nicht einstellen, wie viele Bots damit droppen, bei den anderen 5"):
# nur so viele, wie der Wagen im Spiel Plaetze hat (SchlachtTeil.besatzung_plaetze).
def _besatzung_werte(art: str) -> list:
    from .schlacht import SchlachtTeil
    return list(range(0, SchlachtTeil.besatzung_plaetze(art) + 1))


for _art_f in fahrzeug_modul.ARTEN:
    OPTIONEN["bots_" + _art_f] = (
        "BOTS", (lambda a=_art_f: _besatzung_werte(a)),
        (lambda v: "KEINE" if not v else ("%d (AM STEUER)" % v if v == 1 else "%d" % v)))

# Je Tier eine eigene Farbwahl: jedes hat andere Farben.
for _art_t, _tier in K.TIERE.items():
    OPTIONEN["farbe_" + _art_t] = (
        "FARBE", (lambda a=_art_t: list(range(len(K.TIERE[a]["farben"]))) + ["zufall"]),
        (lambda v, a=_art_t: "ZUFALL" if v == "zufall" else K.TIERE[a]["farben"][v][0]))

# Taste 8 schaltet durch: aus, kurz (Linien und Zustand), Gedanken (dazu
# links die Ziele, der Plan und das Protokoll einer GOAP-Figur).
INFO_STUFEN = ("AUS", "KURZ", "GEDANKEN")

# Was einen Bot zuletzt weckte (seit 0.34.208, bots.BotHirn.wecken).
WECK_TEXT = {"treffer": "TREFFER", "kamerad": "KAMERAD FÄLLT", "befehl": "NEUER BEFEHL",
             "zuruf": "ZURUF", "schuss": "SCHUSS NAH"}


class Eintrag:
    """Ein Ding, das der Spawner setzen kann."""

    def __init__(self, name: str, gruppe: str, optionen, setzen, mehrfach=True):
        self.name = name
        self.gruppe = gruppe
        self.optionen = tuple(optionen)
        self.setzen = setzen          # setzen(testmodus, pos, ebene, werte)
        self.mehrfach = mehrfach      # einmal je Anzahl (sonst einmal ueberhaupt)


def eintraege() -> list:
    """Alles, was sich spawnen laesst - in Gruppen, in Menuereihenfolge.

    HIER GEHOERT JEDES NEUE DING HIN (seit 0.34.28, siehe AGENTS.md):
    eine neue Gegnerart, Waffe, Wurfwaffe, Beute oder ein neues Objekt
    bekommt einen Eintrag, damit es sich im Testmodus setzen laesst.
    Gegner, Bosse und Zielpuppen kommen von selbst aus der Tabelle."""
    raus = [
        Eintrag("BOT", "FIGUREN", ("anzahl", "streuung", "team", "waffe", "leben", "hirn",
                                   "aussehen", "klasse"),
                lambda t, p, e, w: t.bot_setzen(p, e, w)),
        # Seit 0.34.71: wer faehrt und wer das Schild traegt.
        Eintrag("FAHRER MIT FAHRZEUG", "FIGUREN", ("fahrzeug", "team", "hirn", "winkel"),
                lambda t, p, e, w: t.fahrer_setzen(p, e, w, mit_fahrzeug=True)),
        Eintrag("FAHRER OHNE FAHRZEUG", "FIGUREN", ("team", "hirn"),
                lambda t, p, e, w: t.fahrer_setzen(p, e, w, mit_fahrzeug=False)),
        # Seit 0.34.95: ein Bot mit Panzerbuechse und Raketen, wie sie in
        # Runden mit Fahrzeugen von selbst auftauchen.
        Eintrag("PANZERJÄGER", "FIGUREN", ("anzahl", "streuung", "team", "hirn", "leben"),
                lambda t, p, e, w: t.panzerjaeger_setzen(p, e, w)),
        Eintrag("SCHILDTRÄGER", "FIGUREN", ("anzahl", "streuung", "team", "hirn", "leben"),
                lambda t, p, e, w: t.schildtraeger_setzen(p, e, w)),
        Eintrag("SPIELER, STEHT", "FIGUREN", ("anzahl", "streuung", "team", "leben",
                                              "waffe_figur", "aussehen"),
                lambda t, p, e, w: t.puppe_setzen(p, e, w)),
        Eintrag("SPIELER, ICH", "FIGUREN", ("team", "leben", "waffe_figur", "aussehen_ich",
                                            "klasse"),
                lambda t, p, e, w: t.ich_setzen(p, e, w), mehrfach=False),
        # Seit 0.34.182 (absprung.py): aus der Hoellenkapsel - man faellt aus der
        # Hoehe auf die Stelle, lenkt mit W/A/S/D und trifft, was darunter steht.
        Eintrag("HÖLLENKAPSEL: ICH", "FIGUREN", ("team", "leben", "waffe_figur", "aussehen_ich", "klasse"),
                lambda t, p, e, w: t.kapsel_ich(p, e, w), mehrfach=False),
        Eintrag("HÖLLENKAPSEL: BOT", "FIGUREN", ("team", "hirn", "leben"),
                lambda t, p, e, w: t.kapsel_bot(p, e, w), mehrfach=False),
        # Seit 0.34.39: ein ganzer Trupp mit Anfuehrer (trupp.py), und was
        # der naechste Trupp einer Mannschaft tun soll.
        Eintrag("TRUPP", "TRUPPS", ("groesse", "team", "fuehrer", "mischung", "leben"),
                lambda t, p, e, w: t.trupp_setzen(p, e, w), mehrfach=False),
        # Seit 0.34.71: Trupps aus Vorlagen - mit Fahrzeug, Schildtraegern,
        # jedes Mitglied in seinem Aussehen. Der Standard-Trupp bleibt.
        Eintrag("TRUPP AUS VORLAGE", "TRUPPS", ("vorlage", "team", "leben"),
                lambda t, p, e, w: t.vorlage_setzen(p, e, w), mehrfach=False),
        Eintrag("TRUPP: HALTEN HIER", "TRUPPS", ("team", "wichtig"),
                lambda t, p, e, w: t.trupp_auftrag("halten", p, e, w), mehrfach=False),
        Eintrag("TRUPP: ANGRIFF HIER", "TRUPPS", ("team",),
                lambda t, p, e, w: t.trupp_auftrag("angriff", p, e, w), mehrfach=False),
        Eintrag("TRUPP: FREI", "TRUPPS", ("team",),
                lambda t, p, e, w: t.trupp_auftrag("frei", p, e, w), mehrfach=False),
        # Seit 0.34.41: einigeln, wo der Zeiger ist (sonst nur, wenn er
        # von allen Seiten bedroht wird).
        Eintrag("TRUPP: IGEL HIER", "TRUPPS", ("team",),
                lambda t, p, e, w: t.trupp_auftrag("igel", p, e, w), mehrfach=False),
        # Seit 0.34.161 (experimentell): ganze Armeen mit Stab, Zuegen und
        # Funk (armee.py), im Modus MENSCH mit Seele (seele.py). Die Befehle
        # gehen an die Armee der Mannschaft; mehrere gelten gleichzeitig.
        Eintrag("ARMEE", "ARMEEN", ("armee_groesse", "team", "armee_modus", "trupp_groesse"),
                lambda t, p, e, w: t.armee_setzen(p, e, w), mehrfach=False),
        Eintrag("ARMEE: RÄUMEN HIER", "ARMEEN", ("team", "armee_radius"),
                lambda t, p, e, w: t.armee_befehl("raeumen", p, e, w), mehrfach=False),
        Eintrag("ARMEE: RUHE HIER", "ARMEEN", ("team", "wachsamkeit", "armee_radius"),
                lambda t, p, e, w: t.armee_befehl("ruhe", p, e, w), mehrfach=False),
        Eintrag("ARMEE: VERTEIDIGEN HIER", "ARMEEN", ("team", "armee_radius"),
                lambda t, p, e, w: t.armee_befehl("verteidigen", p, e, w), mehrfach=False),
        Eintrag("ARMEE: VIP SCHÜTZEN", "ARMEEN", ("team",),
                lambda t, p, e, w: t.armee_befehl("vip", p, e, w), mehrfach=False),
        Eintrag("ARMEE: VIP-ZIEL HIER", "ARMEEN", ("team",),
                lambda t, p, e, w: t.armee_befehl("vip_ziel", p, e, w), mehrfach=False),
        Eintrag("ARMEE: DURCHQUEREN BIS HIER", "ARMEEN", ("team",),
                lambda t, p, e, w: t.armee_befehl("durchqueren", p, e, w), mehrfach=False),
        Eintrag("ARMEE: FRONT HIER", "ARMEEN", ("team", "front_art"),
                lambda t, p, e, w: t.armee_befehl("kampf", p, e, w), mehrfach=False),
        Eintrag("ARMEE: BEFEHLE AUFHEBEN", "ARMEEN", ("team",),
                lambda t, p, e, w: t.armee_befehl("aufheben", p, e, w), mehrfach=False),
    ]
    for art in sorted(K.GEGNER):
        raus.append(Eintrag(K.GEGNER[art].get("name", art.upper()), "GEGNER",
                            ("anzahl", "streuung", "leben", "ki", "hirn"),
                            _gegner_setzer(art)))
    for art in sorted(K.BOSSE):
        raus.append(Eintrag(K.BOSSE[art].get("name", art.upper()), "BOSSE",
                            ("anzahl", "streuung", "leben", "ki", "hirn"),
                            _gegner_setzer(art)))
    for art in sorted(K.UEBUNG):
        raus.append(Eintrag(K.UEBUNG[art].get("name", art.upper()), "ZIELE",
                            ("anzahl", "streuung"), _gegner_setzer(art)))
    raus += [
        Eintrag("BUGGY", "OBJEKTE", ("anzahl", "streuung", "winkel"),
                lambda t, p, e, w: t.buggy_setzen(p, e, w)),
        # Seit 0.34.59: Panzer und Panzerwagen. Einsteigen mit E, wenn man
        # eine Figur steuert (SPIELER, ICH oder Taste 3).
        # AUTOBALL (seit 0.34.232, autoball.py): der Ball ohne Tore - jeder Buggy
        # stoesst ihn -, und ein Buggy, der auf die Feuertaste schiebt.
        Eintrag("AUTOBALL-BALL", "OBJEKTE", (),
                lambda t, p, e, w: t.ab_ball_setzen(p, e), mehrfach=False),
        Eintrag("BUGGY MIT BOOST", "OBJEKTE", ("anzahl", "streuung", "winkel"),
                lambda t, p, e, w: t.boost_buggy_setzen(p, e, w)),
        Eintrag("PANZER", "OBJEKTE", ("anzahl", "streuung", "winkel"),
                lambda t, p, e, w: t.fahrzeug_setzen("panzer", p, e, w)),
        Eintrag("PANZERWAGEN", "OBJEKTE", ("anzahl", "streuung", "winkel"),
                lambda t, p, e, w: t.fahrzeug_setzen("panzerwagen", p, e, w)),
        # Seit 0.34.107: Krad (Beifahrer sitzt mit E auf und schiesst) und
        # Jagdpanzer (starre Kanone, Zielfernrohr auf der rechten Maustaste).
        Eintrag("KRAD", "OBJEKTE", ("anzahl", "streuung", "winkel"),
                lambda t, p, e, w: t.fahrzeug_setzen("krad", p, e, w)),
        Eintrag("JAGDPANZER", "OBJEKTE", ("anzahl", "streuung", "winkel"),
                lambda t, p, e, w: t.fahrzeug_setzen("jagdpanzer", p, e, w)),
        # Seit 0.34.163: der Mech. Mit E hinein; laufen, der Rumpf folgt dem
        # Zeiger, LMB Zwillings-MG, RMB Raketensalve. INFO (8) zeigt die Fuesse.
        Eintrag("SCHREITER", "OBJEKTE", ("anzahl", "streuung", "winkel"),
                lambda t, p, e, w: t.fahrzeug_setzen("schreiter", p, e, w)),
        # Seit 0.34.169 testweise die weiteren Mechs (art_mechs.py): BRECHER
        # mit zwei Maschinenkanonen (LMB links, RMB rechts), GLUTSTAMPFER mit
        # Flammenwerfer (LMB) und Panzerkanone (RMB), BOLLWERK mit Flak-Zwilling
        # (LMB) und Schild (RMB halten). Noch nicht im Nachschub.
        Eintrag("BRECHER (MECH)", "OBJEKTE", ("anzahl", "streuung", "winkel"),
                lambda t, p, e, w: t.fahrzeug_setzen("brecher", p, e, w)),
        Eintrag("GLUTSTAMPFER (MECH)", "OBJEKTE", ("anzahl", "streuung", "winkel"),
                lambda t, p, e, w: t.fahrzeug_setzen("glutstampfer", p, e, w)),
        Eintrag("BOLLWERK (MECH)", "OBJEKTE", ("anzahl", "streuung", "winkel"),
                lambda t, p, e, w: t.fahrzeug_setzen("bollwerk", p, e, w)),
        # Seit 0.34.108: Nachschub fuer die Front. Mit einer Figur (SPIELER,
        # ICH) hinten dranstellen und E druecken.
        Eintrag("TROSSWAGEN", "OBJEKTE", ("anzahl", "streuung", "winkel"),
                lambda t, p, e, w: t.fahrzeug_setzen("trosswagen", p, e, w)),
        # Seit 0.34.110: Linke Taste Blitz, rechte Taste das EMP-Feld (steht
        # still, baut auf, pulsiert, laedt).
        Eintrag("SPULENWAGEN", "OBJEKTE", ("anzahl", "streuung", "winkel"),
                lambda t, p, e, w: t.fahrzeug_setzen("spulenwagen", p, e, w)),
        # Seit 0.34.111: Rechte Taste baut den Mast auf, R schaltet PEILEN und
        # STOEREN. Das Team gilt aus dem Fahrer (SPIELER, ICH).
        Eintrag("FUNKWAGEN", "OBJEKTE", ("anzahl", "streuung", "winkel"),
                lambda t, p, e, w: t.fahrzeug_setzen("funkwagen", p, e, w)),
        # Seit 0.34.112: Steilfeuer. Rechte Taste baut auf, die linke schiesst
        # eine Salve - nur dorthin, wo ein gueltiges Ziel der eigenen Seite ist.
        Eintrag("WERFER", "OBJEKTE", ("anzahl", "streuung", "winkel"),
                lambda t, p, e, w: t.fahrzeug_setzen("werfer", p, e, w)),
        # Seit 0.34.113: fliegt. Mit Figur einsteigen (E), Gas bis er abhebt, E
        # landet. Zum Draufschiessen: die Maus auf sein Bild legen.
        Eintrag("TRAGSCHRAUBER", "OBJEKTE", ("anzahl", "streuung", "winkel"),
                lambda t, p, e, w: t.fahrzeug_setzen("tragschrauber", p, e, w)),
        # Seit 0.34.187: der gepanzerte Kampfheli. Einsteigen (E), Gas bis er
        # abhebt; ohne Gas schwebt er. LMB Kanone, RMB Raketen, F Lenkrakete,
        # Umschalt steigt, R sinkt, E landet.
        Eintrag("KAMPFHELI", "OBJEKTE", ("anzahl", "streuung", "winkel"),
                lambda t, p, e, w: t.fahrzeug_setzen("kampfheli", p, e, w)),
        # Seit 0.34.114: nur Bots fahren ihn. Hier steht er leer (ein Bot der Seite
        # steigt von selbst ein, wenn er fahren darf); mit einem Fahrer gleich
        # drin: FIGUREN, FAHRER MIT FAHRZEUG, FAHRZEUG FLAKWAGEN.
        Eintrag("FLAKWAGEN", "OBJEKTE", ("anzahl", "streuung", "winkel"),
                lambda t, p, e, w: t.fahrzeug_setzen("flakwagen", p, e, w)),
        # Seit 0.34.203: der schwer gepanzerte Bruder auf Ketten.
        Eintrag("FLAKPANZER", "OBJEKTE", ("anzahl", "streuung", "winkel"),
                lambda t, p, e, w: t.fahrzeug_setzen("flakpanzer", p, e, w)),
        # Seit 0.34.65: was der Nagelstreuer eines Wagens hinterlaesst.
        Eintrag("NAGELFELD", "OBJEKTE", ("anzahl", "streuung"),
                lambda t, p, e, w: t.nagelfeld_setzen(p, e)),
        Eintrag("HOTZONE HIER", "OBJEKTE", (),
                lambda t, p, e, w: t.zone_setzen(p, e), mehrfach=False),
        Eintrag("HOTZONE AUS", "OBJEKTE", (),
                lambda t, p, e, w: t.zone_aus(), mehrfach=False),
        # Seit 0.34.131: die Front (front.py) - Eroberungspunkte, Startbasen,
        # Wasser. Ein Punkt oder eine Basis schaltet die Front ein.
        Eintrag("EROBERUNGSPUNKT", "OBJEKTE", ("team",),
                lambda t, p, e, w: t.eroberungspunkt_setzen(p, w), mehrfach=False),
        Eintrag("STARTBASIS", "OBJEKTE", ("team",),
                lambda t, p, e, w: t.startbasis_setzen(p, w), mehrfach=False),
        # Seit 0.34.170: Zerstoerbares zum Ausprobieren (zerstoerung.py) - eine
        # Reihe von 5 Kacheln quer zum Blick; mit C4, Granate, Panzer, Werfer,
        # Flammenwerfer daran. Im Testmenue KARTE HEILEN setzt alles zurueck.
        Eintrag("ZERSTÖRBAR: BAUMREIHE", "OBJEKTE", (),
                lambda t, p, e, w: t.reihe_setzen(p, e, K.KAKTUS), mehrfach=False),
        Eintrag("ZERSTÖRBAR: HOLZKISTEN", "OBJEKTE", (),
                lambda t, p, e, w: t.reihe_setzen(p, e, K.HOLZKISTE), mehrfach=False),
        Eintrag("ZERSTÖRBAR: FÄSSER", "OBJEKTE", (),
                lambda t, p, e, w: t.reihe_setzen(p, e, K.KISTE), mehrfach=False),
        Eintrag("ZERSTÖRBAR: SANDSÄCKE", "OBJEKTE", (),
                lambda t, p, e, w: t.reihe_setzen(p, e, K.SANDSACK), mehrfach=False),
        Eintrag("ZERSTÖRBAR: MAUER", "OBJEKTE", (),
                lambda t, p, e, w: t.reihe_setzen(p, e, K.WAND), mehrfach=False),
        Eintrag("WASSER: SEICHT", "OBJEKTE", ("radius",),
                lambda t, p, e, w: t.wasser_setzen(p, e, w, K.WASSER_SEICHT), mehrfach=False),
        Eintrag("WASSER: TIEF", "OBJEKTE", ("radius",),
                lambda t, p, e, w: t.wasser_setzen(p, e, w, K.WASSER_TIEF), mehrfach=False),
        # Seit 0.34.100: alles aus dem Nachschub der SCHLACHT, auch ohne sie -
        # Abwuerfe am Fallschirm (sie weichen aus, wenn unten etwas steht),
        # die Aufklaerungsdrohne und die Fallschirmjaeger.
        # STELLUNG (seit 0.34.173): ein Trupp der Wellen - fuenf GOAP-Soldaten
        # einer Seite um die Stelle, wie sie auf die Festung zulaufen.
        # STURMLANDUNG (seit 0.34.178): ein Funkmast der gewaehlten Seite.
        Eintrag("STURMLANDUNG: FUNKMAST", "NACHSCHUB", ("team",),
                lambda t, p, e, w: t.funkmast_setzen(p, w), mehrfach=False),
        # UEBERFALL (seit 0.34.195): die Kolonne in Formation, auf einer Route
        # vom Zeiger aus in RICHTUNG (ueber das Wegenetz).
        Eintrag("ÜBERFALL: KOLONNE", "NACHSCHUB", ("team", "winkel", "umfang"),
                lambda t, p, e, w: t.kolonne_setzen(p, w), mehrfach=False),
        Eintrag("STELLUNG: ANGRIFFSTRUPP", "NACHSCHUB", ("team",),
                lambda t, p, e, w: t.angriffstrupp_setzen(p, w), mehrfach=False),
        # STELLUNG (seit 0.34.185): eine angekuendigte Landung wie in den
        # Wellen - markiert, Countdown, dann ein Trupp in Kapseln.
        Eintrag("STELLUNG: FEINDLANDUNG", "NACHSCHUB", ("team", "anzahl"),
                lambda t, p, e, w: t.feindlandung_setzen(p, w), mehrfach=False),
        Eintrag("ABWURF: MUNITION", "NACHSCHUB", ("team",),
                lambda t, p, e, w: t.nachschub_setzen("munition", p, w), mehrfach=False),
        Eintrag("ABWURF: MEDKITS", "NACHSCHUB", ("team",),
                lambda t, p, e, w: t.nachschub_setzen("medkit", p, w), mehrfach=False),
        Eintrag("ABWURF: BUGGY", "NACHSCHUB", ("team", "bots_buggy"),
                lambda t, p, e, w: t.nachschub_setzen("buggy", p, w), mehrfach=False),
        Eintrag("ABWURF: KRAD", "NACHSCHUB", ("team", "bots_krad"),
                lambda t, p, e, w: t.nachschub_setzen("krad", p, w), mehrfach=False),
        Eintrag("ABWURF: JAGDPANZER", "NACHSCHUB", ("team", "bots_jagdpanzer"),
                lambda t, p, e, w: t.nachschub_setzen("jagdpanzer", p, w), mehrfach=False),
        Eintrag("ABWURF: SCHREITER", "NACHSCHUB", ("team", "bots_schreiter"),
                lambda t, p, e, w: t.nachschub_setzen("schreiter", p, w), mehrfach=False),
        Eintrag("ABWURF: TRAGSCHRAUBER", "NACHSCHUB", ("team", "bots_tragschrauber"),
                lambda t, p, e, w: t.nachschub_setzen("tragschrauber", p, w), mehrfach=False),
        Eintrag("ABWURF: KAMPFHELI", "NACHSCHUB", ("team", "bots_kampfheli"),
                lambda t, p, e, w: t.nachschub_setzen("kampfheli", p, w), mehrfach=False),
        Eintrag("ABWURF: FLAKWAGEN", "NACHSCHUB", ("team", "bots_flakwagen"),
                lambda t, p, e, w: t.nachschub_setzen("flakwagen", p, w), mehrfach=False),
        Eintrag("ABWURF: FLAKPANZER", "NACHSCHUB", ("team", "bots_flakpanzer"),
                lambda t, p, e, w: t.nachschub_setzen("flakpanzer", p, w), mehrfach=False),
        Eintrag("ABWURF: WERFER", "NACHSCHUB", ("team", "bots_werfer"),
                lambda t, p, e, w: t.nachschub_setzen("werfer", p, w), mehrfach=False),
        Eintrag("ABWURF: FUNKWAGEN", "NACHSCHUB", ("team", "bots_funkwagen"),
                lambda t, p, e, w: t.nachschub_setzen("funkwagen", p, w), mehrfach=False),
        Eintrag("ABWURF: SPULENWAGEN", "NACHSCHUB", ("team", "bots_spulenwagen"),
                lambda t, p, e, w: t.nachschub_setzen("spulenwagen", p, w), mehrfach=False),
        Eintrag("ABWURF: PANZERWAGEN", "NACHSCHUB", ("team", "bots_panzerwagen"),
                lambda t, p, e, w: t.nachschub_setzen("panzerwagen", p, w), mehrfach=False),
        Eintrag("ABWURF: PANZER", "NACHSCHUB", ("team", "bots_panzer"),
                lambda t, p, e, w: t.nachschub_setzen("panzer", p, w), mehrfach=False),
        Eintrag("AUFKLÄRUNGSDROHNE", "NACHSCHUB", ("team",),
                lambda t, p, e, w: t.nachschub_setzen("aufklaerung", p, w), mehrfach=False),
        # Seit 0.34.101: der Napalm-Angriff. Die Bahn beginnt am Zeiger und
        # fuehrt in Richtung WINKEL (im Spiel: zweiter Klick auf der Karte).
        Eintrag("NAPALM-ANGRIFF", "NACHSCHUB", ("team", "winkel"),
                lambda t, p, e, w: t.nachschub_setzen("napalm", p, w), mehrfach=False),
        # Seit 0.34.213: eine einzelne Napalmlache am Zeiger, ohne Bomber -
        # um das neue Bild (art_napalm.py) aus der Naehe anzusehen.
        Eintrag("NAPALM-LACHE", "NACHSCHUB", (),
                lambda t, p, e, w: t.napalm_lache_setzen(p, e), mehrfach=False),
        # Seit 0.34.186 statt der Fallschirmjaeger: die Truppenkapsel mit vier
        # Bots, die ueber die sechs Rampen aussteigen (truppenkapsel.py).
        Eintrag("TRUPPENKAPSEL", "NACHSCHUB", ("team",),
                lambda t, p, e, w: t.nachschub_setzen("truppenkapsel", p, w), mehrfach=False),
        # Seit 0.34.220 (schlaege.py): heilt die Seite TEAM im Kreis.
        Eintrag("HEILFELD", "NACHSCHUB", ("team",),
                lambda t, p, e, w: t.nachschub_setzen("heilfeld", p, w), mehrfach=False),
        # Seit 0.34.220: der Atomschlag - Warnung, dann stirbt alles im Kreis.
        Eintrag("ATOMSCHLAG", "NACHSCHUB", ("team",),
                lambda t, p, e, w: t.nachschub_setzen("atomschlag", p, w), mehrfach=False),
        Eintrag("MEDKIT", "BEUTE", ("anzahl", "streuung"), _beute_setzer("medkit")),
        Eintrag("MUNITIONSKISTE", "BEUTE", ("anzahl", "streuung"),
                _beute_setzer("munition")),
        Eintrag("RAKETENWERFER", "BEUTE", ("anzahl", "streuung"),
                _beute_setzer("rakete")),
    ]
    # Seit 0.34.154: die gerufenen Waffen - am Schirm wie aus dem Nachschub,
    # oder gleich am Boden (wie nach dem Tod ihres Traegers).
    for art, _kosten, text in K.SCHLACHT["belohnungen"]:
        if not art.startswith("waffe_"):
            continue
        name = K.WAFFEN[art[6:]]["name"]
        raus.append(Eintrag("ABWURF: " + name, "NACHSCHUB", ("team",),
                            (lambda a: lambda t, p, e, w: t.nachschub_setzen(a, p, w))(art),
                            mehrfach=False))
        raus.append(Eintrag("GERUFEN: " + name, "BEUTE", ("anzahl", "streuung"),
                            _beute_setzer(art)))
    # Haftladung und EMP-Granate seit 0.34.65, Gas, Kuller, Knaller und
    # Schneeball seit 0.34.67.
    for art in ("granate", "rauch", "molotov", "blend", "haftladung", "emp",
                "gas", "kuller", "knaller", "schneeball"):
        raus.append(Eintrag(K.WAFFEN[art]["name"], "WURF",
                            ("anzahl", "streuung", "zuender"), _wurf_setzer(art)))
    # Seit 0.34.69: Bauen, Fallen, Aufklaerung, Hilfe (ausruestung.py) -
    # gemeldet "erstmal nur fuer den Testmodus". TEAM sagt, wem es gehoert.
    for name, (_klasse, gruppe) in ausruestung_modul.ARTEN.items():
        raus.append(Eintrag(name, gruppe, ("anzahl", "streuung", "team", "winkel"),
                            (lambda n: lambda t, p, e, w: t.ausruestung_setzen(n, p, e, w))(name)))
    # Seit 0.34.60: die NPCs und Tiere aus dem Figurenpaket. Sie stehen
    # bzw. laufen herum, nehmen Schaden und sterben - mehr tun sie noch
    # nicht (ihr Verhalten kommt mit der Kampagne, docs/KI.md).
    for skin in K.FIGUREN_GRUPPEN["NPC"]:
        raus.append(Eintrag(K.FIGUREN[skin]["name"], "NPC",
                            ("anzahl", "streuung", "winkel")
                            + (("stirnband",) if skin == "ueberlebende" else ()),
                            _npc_setzer(skin)))
    for art in K.TIERE:
        raus.append(Eintrag(K.TIERE[art]["name"], "TIERE",
                            ("anzahl", "streuung", "farbe_" + art), _tier_setzer(art)))
    # Seit 0.34.61: die Bilder aus dem Waffenpaket an einer stehenden Figur.
    raus.append(Eintrag("FIGUR MIT WAFFE", "WAFFENBILDER", ("paket_waffe", "team", "winkel"),
                        lambda t, p, e, w: t.waffenfigur_setzen(p, e, w), mehrfach=False))
    return raus


def _gegner_setzer(art):
    return lambda t, p, e, w: t.gegner_setzen(art, p, e, w)


def _beute_setzer(art):
    return lambda t, p, e, w: t.beute_setzen(art, p, e)


def _wurf_setzer(art):
    return lambda t, p, e, w: t.wurf_setzen(art, p, e, w)


def _npc_setzer(skin):
    return lambda t, p, e, w: t.bewohner_setzen("npc", skin, p, e, w)


def _tier_setzer(art):
    return lambda t, p, e, w: t.bewohner_setzen("tier", art, p, e, w)


class Bewohner(Wesen):
    """Ein NPC oder ein Tier aus dem Figurenpaket (seit 0.34.60, nur im
    Testmodus). Ein NPC steht, ein Tier laeuft ein Stueck und bleibt
    stehen (K.TIER_LAUFEN). Beide nehmen Schaden und sterben mit Fleck
    und Laut (K.TOD["wesen"]["zivil"]).

    Die Fraktion "zivil" gehoert zu niemandem: Bots und Gegner suchen ihre
    Ziele in `kaempfer` und unter den Gegnern, dort steht ein Bewohner
    nicht - er wird also nicht angegriffen, kann aber getroffen werden."""

    fraktion = "zivil"
    art = "zivil"                 # fuer entities.tod_blut

    def __init__(self, pos, ebene: int, bild: str, leben: float, radius: float,
                 tier: bool, winkel: float = 0.0, saat: int = 0) -> None:
        super().__init__(pos, ebene)
        self.bild = bild
        self.max_leben = float(leben)
        self.leben = self.max_leben
        self.radius = float(radius)
        self.tier = tier
        self.winkel = float(winkel)
        # Wohin das Tier gerade laeuft (None: es steht) - auch fuer die
        # INFO-Ansicht.
        self.ziel = None
        self._rnd = random.Random(saat)
        self.warten = self._rnd.uniform(*K.TIER_LAUFEN["pause"])
        self._lauf = 0.0

    def schritt(self, dt: float) -> None:
        super().schritt(dt)
        if not self.lebt or self.welt is None:
            return
        tl = K.TIER_LAUFEN
        if self.tier:
            self._laufen(dt, tl)
        # Ein Stoss (Treffer, Explosion) klingt ab.
        if self.tempo.length_squared() > 0.01:
            self.welt.bewegen(self, self.tempo.x * dt, self.tempo.y * dt)
            self.tempo *= max(0.0, 1.0 - tl["reibung"] * dt)

    def _laufen(self, dt: float, tl: dict) -> None:
        if self.ziel is None:
            self.warten -= dt
            if self.warten > 0.0:
                return
            weg = pygame.Vector2(self._rnd.uniform(*tl["weite"]), 0).rotate(
                self._rnd.uniform(0, 360))
            ziel = self.pos + weg
            if self.welt.frei(ziel, self.radius, self.ebene, True):
                self.ziel = ziel
                self._lauf = self._rnd.uniform(*tl["tempo"])
            else:
                self.warten = 0.4
            return
        weg = self.ziel - self.pos
        if weg.length() < 2.0:
            self.ziel = None
            self.warten = self._rnd.uniform(*tl["pause"])
            return
        self.winkel = math.degrees(math.atan2(weg.y, weg.x))
        schritt = weg.normalize() * min(weg.length(), self._lauf * dt)
        x_an, y_an = self.welt.bewegen(self, schritt.x, schritt.y)
        if x_an or y_an:
            # An eine Wand gelaufen: stehen bleiben, gleich etwas anderes.
            self.ziel = None
            self.warten = self._rnd.uniform(0.3, 1.0)

    def sterben(self, von=None) -> None:
        if not self.lebt:
            return
        self.lebt = False
        tod_zeigen(self, von)


class Leiche(Wesen):
    """Die zweite Leiche eines Bots (seit 0.34.40, VERWUNDETE BOTS): wer
    nach dem Wiederbeleben noch einmal faellt - oder am Boden verblutet -,
    bleibt so liegen (ein eigenes Bild, art._figur_leiche) und ist nach
    K.VERWUNDET["leiche_zeit"] weg. Nichts nimmt sie wahr, nichts trifft sie."""

    fraktion = "leiche"
    schiebt = False
    trefferbar = False
    schatten = False
    radius = 8.0

    def __init__(self, pos, ebene: int, team: int, winkel: float) -> None:
        super().__init__(pos, ebene)
        teams = K.TEAMS["kombi"]
        self.bild = ("leiche_%s" % teams[team]["name"].lower()
                     if 0 <= team < len(teams) else "leiche")
        self.winkel = winkel
        self.rest = K.VERWUNDET["leiche_zeit"]

    def schritt(self, dt: float) -> None:
        self.rest -= dt
        if self.rest <= 0.0:
            self.lebt = False

    def schaden(self, menge, schub=None, von=None) -> None:
        """Eine Leiche nimmt keinen Schaden mehr."""


def _aufhelfen_einmal(k) -> None:
    """Statt Kaempfer.aufhelfen bei Bots mit VERWUNDETE BOTS: einmal geht
    es - danach ist er geschwaecht (weniger Leben, langsamer, zielt
    schlechter, haelt Abstand), und der naechste Fall ist der letzte."""
    type(k).aufhelfen(k)
    v = K.VERWUNDET
    k.wiederbelebt = True
    k.revive_an = False
    k.max_leben = getattr(k, "_max_leben_voll", k.max_leben) * v["danach_max"]
    k.leben = min(k.leben, k.max_leben)
    k.tempo_anteil = v["danach_tempo"]
    hirn = getattr(k, "hirn", None)
    if hirn is not None:
        hirn.geschwaecht = True
        hirn.abstand_mehr = v["danach_abstand"]


def _schaden_mit_gott(k, menge, schub=None, von=None, **schild):
    """Statt Kaempfer.schaden, solange der Testmodus die Figur steuert:
    UNSTERBLICH laesst das Leben nie unter 1 fallen. `schild` (durch,
    schild_von) geht weiter - mit einem Schild in der Hand gab es sonst einen
    Fehler beim ersten Treffer (seit 0.34.212)."""
    tm = getattr(k, "_testmodus", None)
    if tm is not None and tm.ich is k and not tm.beobachter and "unsterblich" in tm.gott:
        menge = min(float(menge), max(0.0, k.leben - 1.0))
    type(k).schaden(k, menge, schub, von, **schild)


class _TestAnzeige(Anzeige):
    """Die gewoehnliche Anzeige der gesteuerten Figur, ohne Rundenuhr und
    ohne Wellenzaehler - beides heisst im Testmodus nichts (Wellen nur,
    wenn sie im Testmenue an sind)."""

    @property
    def _mit_uhr(self) -> bool:
        return False

    def _welle(self, ziel, mitte, y) -> int:
        if not getattr(self.g, "wellen_an", False):
            return y
        return super()._welle(ziel, mitte, y)


# ══════════════════════════════════════════════════════════════════
# Das Gefecht
# ══════════════════════════════════════════════════════════════════

# Die Stufen der Zeile SKINS: RUECKEN (seit 0.34.210).
RUECKEN_PROBEN = ("WIE IM SPIEL - OHNE GEPÄCK", "GEMERKTES ZEIGEN", "GHILLIE AN ALLEN (PROBE)")

# Die Stufen der Zeile SHOP-WARE (seit 0.34.224): (Text, Leuchtspur, Kapsellack).
LADEN_PROBEN = (("AUS - WIE IM SPIEL", "", ""),) + tuple(
    ("%s + %s" % (K.LADEN["waren"][s]["name"], K.LADEN["waren"][k]["name"]), s, k)
    for s, k in zip(K.LADEN["spuren"], K.LADEN["lacke"]))


class Testmodus(FernsichtTeil, Gefecht):
    """Ein Gefecht zum Ausprobieren. Siehe oben."""

    ki_stopp = False
    LAGE_IMMER = True
    sequenzen_moeglich = False      # hier laufen Szenen nur aus dem KINO (Testmenue)
    funk_probe = -1                 # welches Funkbild die Zeile im Testmenue zuletzt zeigte

    def __init__(self, app, karte: str = "staubtal", zustand: dict | None = None) -> None:
        z = dict(zustand or {})
        # Was den Kartenwechsel ueberlebt (Zeitfaktor, Gottmodus ...).
        self.zeit_stopp = bool(z.get("zeit_stopp", False))
        self.faktor_nr = int(z.get("faktor_nr", list(K.TESTMODUS["zeitfaktoren"]).index(1.0)))
        self.ki_stopp = bool(z.get("ki_stopp", False))
        self.gott = frozenset(z.get("gott", ()))
        self.info = int(z.get("info", 1)) % len(INFO_STUFEN)
        self._denker = None           # wessen Gedanken die INFO zeigt
        self._innen_nr = 0            # was INNENLEBEN im Testmenue ausloest
        self.flug_nr = int(z.get("flug_nr", 1))
        self.wiedereinstieg = bool(z.get("wiedereinstieg", True))
        # Faehigkeiten der Klassen (Taste C, seit 0.34.73) - wie Bauen und
        # Fallen erst im Testmodus.
        self.faehigkeiten_an = True
        self.wellen_an = bool(z.get("wellen_an", False))
        self.beute_an = bool(z.get("beute_an", False))
        self.blend_beobachter = bool(z.get("blend_beobachter", False))
        self.ruckeln_beobachter = bool(z.get("ruckeln_beobachter", False))
        # Saubere Ansicht (seit 0.34.32): nur die Welt und ueber jedem Kopf,
        # was er gerade tut - fuer Aufnahmen (werkzeug_aufnahme.py).
        self.sauber = bool(z.get("sauber", False))
        # Aufnahmen koennen in der sauberen Ansicht die Trupps zeigen (seit
        # 0.34.51): Front, Stellungen, Blickrichtungen - fuer die Szene, die
        # die geknickte Front zeigt.
        self.sauber_trupps = False
        # Seit 0.34.77, gemeldet: "mit einem Knopf wie eine normale Runde
        # aussehen" - kein Ziffernblock, keine Kreise, kein Status, keine
        # INFO; nur das Spiel mit seiner Anzeige (Taste F2, Testmenue).
        self.wie_runde = bool(z.get("wie_runde", False))
        # Minikarte, die alles zeigt (seit 0.34.77): alle Kaempfer in ihren
        # Farben, Zombies und Tiere - auch als Beobachter.
        self.karte_allwissend = bool(z.get("karte_allwissend", False))
        # Nachschub am Kartenrand (seit 0.34.77): solange an, kommen in einer
        # Schlacht immer neue Bots vom Rand (K.TESTMODUS["nachschub"]).
        # Seit 0.34.199 eine eigene Einstellung, aus, bis man sie ausdruecklich
        # anmacht (gewuenscht) - und unter neuem Namen gemerkt, damit ein
        # frueher gemerktes AN nicht mitkommt. Vorher war es dieselbe wie
        # `nachschub_an`: jeder Abwurf aus dem Spawner schaltete den Rand mit
        # an, und wer ihn ausschaltete, hielt auch alle Abwuerfe, Kapseln und
        # Dropzonen an - deren Bots verschwanden.
        self.rand_nachschub = bool(z.get("rand_nachschub", False))
        # Abwuerfe, Kapseln, Dropzonen und Drohnen aus dem Spawner (schlacht.py)
        # laufen im Testmodus immer.
        self.nachschub_an = True
        self._nachschub_rest = 0.0
        # Was ENTF mit dem tut, was am Zeiger liegt (seit 0.34.33): loeschen
        # (verschwindet, keine Leiche) oder toeten (stirbt wie im Spiel).
        self.entf_toetet = bool(z.get("entf_toetet", False))
        # Verwundete Bots (seit 0.34.40): ein Bot faellt erst zu Boden und
        # kann einmal gerettet werden. Gemeldet: "im Testmodus mal so, dass
        # immer Leichen ... gedroppt werden, nur bei den Bots".
        self.verwundete = bool(z.get("verwundete", True))
        # Sprinten der Bots (seit 0.34.50), zum Vergleichen abschaltbar.
        self.bot_sprint = bool(z.get("bot_sprint", True))
        # Denktakt nach Lage und Weckreize (seit 0.34.208, K.BOTS denktakt),
        # zum Vergleichen abschaltbar - wirkt erst ab 30 Bots.
        self.denktakt_lage = bool(z.get("denktakt_lage", K.BOTS["denktakt"]["an"]))
        # Das Fernglas (seit 0.34.69): die gesteuerte Figur markiert im
        # Kegel zum Mauszeiger.
        self.fernglas = bool(z.get("fernglas", False))
        # Der Nebel jenseits des normalen Bildes (seit 0.34.54), abschaltbar:
        # herausgezoomt sieht man dann jeden Gegner bis an den Rand. Seit
        # 0.34.91 aus als Vorgabe (gewuenscht) - einschalten wie bisher.
        self.nebel = bool(z.get("nebel", False))
        # Flucht in Panik (seit 0.34.56): in Runden aus, wie im Spiel; zum
        # Ansehen, wie es in der Kampagne waere, einschaltbar.
        self.bot_fliehen = bool(z.get("bot_fliehen", False))
        # Wasser ohne Kachelraster (seit 0.34.209, wasser_bild.py): zum
        # Vergleichen auf die alten Kachelbilder umschaltbar.
        self.wasser_neu = bool(z.get("wasser_neu", True))
        # Skins (seit 0.34.210): 0 wie im Spiel (Gepaeck abgelegt, Ruecken wie die
        # Standardfigur), 1 das Gemerkte zeigen, 2 den Ghillie an allen probieren.
        self.ruecken_probe = int(z.get("ruecken_probe", 0)) % 3
        self.laden_probe = int(z.get("laden_probe", 0)) % len(LADEN_PROBEN)
        # Uebermut (seit 0.34.58): wie die Flucht in Runden aus, zum
        # Vergleichen einschaltbar.
        self.bot_uebermut = bool(z.get("bot_uebermut", False))
        # Seit 0.34.95: wie in echten Runden mehr verschiedene Waffen und
        # Panzerjaeger bei den Bots - hier aus als Vorgabe, die Szenen in
        # tests/test_verhalten.py rechnen mit den alten fuenf Waffen.
        self.bots_vielfalt = bool(z.get("bots_vielfalt", False))
        self.panzerjaeger_an = bool(z.get("panzerjaeger_an", False))
        # Vorstoss wie in SCHLACHT: Bots ohne Gegner ziehen zur Mitte und
        # dann zur Basis der anderen Seite (links ROT, rechts BLAU).
        self.vorstoss_an = bool(z.get("vorstoss_an", False))
        # Die Front (seit 0.34.131): auf einer Karte mit Punkten (FLUSSTAL,
        # KANALSTADT) wie in SCHLACHT - Punkte einnehmen, Gruppen, Formationen.
        self.front_test = bool(z.get("front_test", False))
        # Gebremste Bildrate (seit 0.34.58), zum Hoeren: kommen die Schuesse
        # eines Feuerstosses auch bei 8 Bildern je Sekunde einzeln?
        self.bildrate_nr = int(z.get("bildrate_nr", 0)) % len(K.TESTMODUS["bildraten"])
        self._sp_werte = dict(z.get("sp_werte", {}))
        self._sp_nr = int(z.get("sp_nr", 0))
        self._welt_schritte = 1
        self._einzel = 0
        self._konto = 0.0
        self._zone_an = False
        self.beobachter = True
        self.spawner_offen = False
        self._num_auf = False         # Ziffernblock auf Touch mit Figur aufgeklappt
        self.menue_offen = False
        self._sp_fokus = "liste"
        self._sp_opt = 0
        self._tm_zeile = 0
        self._zeiger_welt = pygame.Vector2(0, 0)
        self._zuletzt = None          # der zuletzt gespawnte Eintrag (Taste 5)
        self._meldung_tm = ""
        self._meldung_tm_rest = 0.0
        self._naechste_figur = K.TESTMODUS["figur_ab"]
        self.eintraege = eintraege()
        wirt = self._wirt_oeffnen()
        # Ein Match (seit 0.34.212): die Spielart mit ihren Zielen, Bots fuellen
        # die Mannschaften - der Beobachter schaut zu. Ohne: TEAM wie bisher.
        self.match = str(z.get("match", "") or "")
        if self.match not in match_arten():
            self.match = ""
        self._match_wahl = self.match or str(z.get("match_wahl", "") or "")
        self._match_neu_rest = -1.0
        self.match_bots = int(z.get("match_bots", K.TESTMODUS["match"]["bots"]))
        regeln = {"bots": 0, "schutz": False}
        if self.match:
            # Ohne Menschen: in UEBERFALL und STELLUNG stellt ROT nur Kameraden
            # (K.UEBERFALL kameraden) - im Match-Test die Haelfte der Bots.
            regeln.update(bots=self.match_bots, kameraden_zahl=max(1, self.match_bots // 2))
        super().__init__(app, "BEOBACHTER", gastgeber=wirt, modus=self.match or "team",
                         karte=karte, lobby=False, heimkehr=False,
                         passwort="%08x" % random.getrandbits(32),
                         regeln=regeln)
        # Der Beobachter: aus Welt und Kaempferliste heraus (siehe oben).
        self._geist = self.ich
        self.kaempfer.pop(self._geist.nummer, None)
        self.welt.neue[:] = [w for w in self.welt.neue if w is not self._geist]
        self.welt.wesen[:] = [w for w in self.welt.wesen if w is not self._geist]
        self._geist.ebene = 0
        self._geist.unverwundbar = 0.0
        self.hud = _TestAnzeige(self)
        self.renderer.wasser_neu = self.wasser_neu
        self._ruecken_probe_setzen()
        if self.bildrate_nr:
            self.bildrate_anwenden()        # ueber einen Kartenwechsel hinweg
        self.melde("TESTMODUS - ZIFFERNBLOCK STEUERT, ESC FÜR DAS MENÜ")
        if self.match:
            self.melde("MATCH-TEST: %s - BOTS GEGEN BOTS, %s" % (
                K.MODI[self.match]["name"],
                "ENDET AM ZIEL, DANN NEU" if match_eigenes_ende(self.match) else "ENDLOS, PUNKTE ZÄHLEN NICHT"))
        if not getattr(app, "headless", True):
            self._alles_vorbauen()

    def _alles_vorbauen(self) -> None:
        """Wegenetze und Minikarte aller Ebenen gleich beim Laden (seit
        0.34.243). Hier laesst sich jederzeit alles setzen und jede Ebene
        ansehen; beim ersten fahrenden Bot und beim ersten Blick nach oben
        stand das Bild sonst rund 0,1 s. Ohne Fenster (Tests) wie bisher beim
        ersten Gebrauch: die bauen ihre Szenen erst danach in die Karte."""
        from . import kartenbild
        self.welt.wege.vorbauen()
        self.welt.fahrwege.vorbauen()
        for e in self.welt.ebenen:
            kartenbild.bild(e)

    def _wirt_oeffnen(self):
        """Die Leitung, an der die Runde haengt. Eine eigene Methode, weil die
        Buehne der Zwischensequenzen keine braucht (seit 0.34.225, sequenz.py)."""
        for versuch in range(20):
            try:
                return netz.Gastgeber(K.TESTMODUS["port"] + versuch, nur_lokal=True)
            except OSError:
                continue
        raise OSError("Kein freier Port fuer den Testmodus")

    # ── Was ein Test nicht tut ─────────────────────────────────────
    def _start_masken(self) -> None:
        """Keine Anmeldung, kein Loadout-Dialog."""

    def _runde_buchen(self, werte=None, abgebrochen: bool = False, *a, **kw):
        """Nichts buchen: ein Test ist keine Runde."""

    def _abbruch_buchen(self) -> None:
        pass

    def _zwischenstand_schicken(self, dt: float) -> None:
        pass

    def _bots_fuehren(self, dt: float, sofort: bool = False) -> None:
        """Bots kommen nur aus dem Spawner - im Match-Test fuellen sie die
        Mannschaften wie in einer Runde."""
        if self.match:
            super()._bots_fuehren(dt, sofort)

    @property
    def bots_aktiv(self) -> bool:
        """Im Match-Test spielen Bots in jeder Spielart (auch PVE und
        EVAKUIERUNG, wo sonst nur Menschen gegen Zombies stehen)."""
        if getattr(self, "match", ""):
            return not self.in_lobby
        return Gefecht.bots_aktiv.fget(self)

    def match_bots_setzen(self, n: int) -> None:
        """BOTS IM MATCH (Testmenue): gilt sofort, _bots_fuehren gleicht an."""
        self.match_bots = max(2, int(n))
        rw = getattr(self, "regelwerk", None)
        if rw is not None:
            rw["bots"] = self.match_bots
            rw["kameraden_zahl"] = max(1, self.match_bots // 2)
        self._bots_rest = 0.0

    def _ende_pruefen(self, dt: float) -> None:
        """Nach Abschuessen oder Zeit endet nichts, auch kein Match-Test."""

    def _runden(self, dt: float) -> None:
        if self.match:
            super()._runden(dt)          # VERSUS: Runde um Runde, nur ohne Sieger

    def _runde_beenden(self, gewonnen: bool) -> None:
        """Im Match-Test: ein eigenes Ziel (UEBERFALL ...) beendet das Match
        - gemeldet, nichts gebucht, nach einer Weile neu. Ein Punktestand
        (Kreis, Runden, Mechkoenig ...) beendet nichts: er faengt von vorn an."""
        if not self.match:
            super()._runde_beenden(gewonnen)
            return
        sieger = getattr(self, "sieger_team", -1)
        namen = K.TEAMS["namen"]
        wer = namen[sieger] if 0 <= sieger < len(namen) else ("GEWONNEN" if gewonnen else "VERLOREN")
        if match_eigenes_ende(self.match):
            # vorbei haelt die Spielart an (ihre Schritte fragen es); gebucht
            # wird nichts, keine Bestenliste, keine Partiekennung.
            self.vorbei = True
            self.gewonnen = bool(gewonnen)
            self.endwerte = self._mvp_werte()
            self.liste = self._endstand()
            self._match_neu_rest = float(K.TESTMODUS["match"]["neustart"])
            self.melde("MATCH VORBEI: %s - NEUSTART IN %d S" % (wer, int(self._match_neu_rest)))
            return
        self.melde("%s HÄTTE GEWONNEN - PUNKTE ZÄHLEN NICHT, ES GEHT WEITER" % wer)
        self.teampunkte = [0 for _ in self.teampunkte]
        if getattr(self, "zone_stand", None):
            self.zone_stand = [0.0 for _ in self.zone_stand]
        self.sieger_team = -1

    def _wellen(self, dt: float) -> None:
        if self.wellen_an:
            super()._wellen(dt)

    def _beute_nachlegen(self, dt: float) -> None:
        if self.beute_an:
            super()._beute_nachlegen(dt)

    def bergen_an(self) -> bool:
        """Mit VERWUNDETE BOTS darf man Gefallene ziehen und aufheben, auch
        ohne die Regel AUFHELFEN - die abzuschalten hiesse sonst: keiner
        steigt mehr von selbst ein (Gefecht._tote_abrechnen)."""
        return bool(getattr(self, "verwundete", False)) or super().bergen_an()

    def _verbuendet(self, k) -> bool:
        """Der Beobachter hilft niemandem auf - also auch kein "[E] AUF"
        ueber einem Liegenden (seit 0.34.41, gesehen in der Aufnahme)."""
        if self.beobachter:
            return False
        return super()._verbuendet(k)

    def _rufen(self, k) -> None:
        """Als Beobachter ruft keiner (seit 0.34.58): kein Ausrufezeichen,
        kein Zucken, kein Ruf. Gemeldet: bei allen Teams zeigten die
        Liegenden es die ganze Zeit an und spielten den Ton - fuer einen,
        der niemandem aufhelfen kann. Steuert man eine Figur, rufen sie wie
        im Spiel. Die Bots selbst hoeren den Ruf nicht; er ist nur fuer
        Menschen."""
        if self.beobachter:
            return
        super()._rufen(k)

    def _darf_helfen(self, helfer, liegender) -> bool:
        """Dasselbe fuer den Hinweis ueber dem Kopf: der fragt hier, nicht
        _verbuendet - mit 0.34.42 stand "[E] AUF" darum weiter in der
        Aufnahme (seit 0.34.44)."""
        if self.beobachter and helfer is self.ich:
            return False
        return super()._darf_helfen(helfer, liegender)

    def _regeln_anlegen(self, k) -> None:
        super()._regeln_anlegen(k)
        k.revive_an = (bool(getattr(self, "verwundete", False)) and getattr(k, "ist_bot", False)
                       and not getattr(k, "wiederbelebt", False))
        k.boden_zeit = K.VERWUNDET["boden_zeit"]

    def verwundete_setzen(self, an: bool) -> None:
        """VERWUNDETE BOTS an oder aus - fuer alle Bots, die schon da sind."""
        self.verwundete = bool(an)
        for k in self._bots():
            k.revive_an = self.verwundete and not getattr(k, "wiederbelebt", False)

    def _wieder_einsteigen(self, k) -> None:
        """Ein neues Leben: wieder ganz, und wieder einmal zu retten."""
        k.wiederbelebt = False
        k.tempo_anteil = 1.0
        if hasattr(k, "_max_leben_voll"):
            k.max_leben = k._max_leben_voll
        super()._wieder_einsteigen(k)
        k.revive_an = self.verwundete and getattr(k, "ist_bot", False)

    def _regeln_setzen(self, d: dict) -> None:
        """Wie ein TEAM-Gefecht, aber mit Gegnern und ohne Kreis, bis einer
        gesetzt wird. Eine eigene Kopie: K.MODI selbst bleibt unberuehrt.
        Im Match-Test die Regeln der Spielart (auch als Kopie)."""
        super()._regeln_setzen(d)
        if getattr(self, "match", ""):
            self.regeln = dict(K.MODI[self.match])
            return
        self.regeln = dict(K.MODI["team"])
        self.regeln.update(gegner=True, zone=bool(getattr(self, "_zone_an", False)))

    # ── Der Beobachter wird von nichts beruehrt ────────────────────
    def _blitz(self, pos, ebene: int, von=None) -> bool:
        if not self.beobachter or self.blend_beobachter:
            return super()._blitz(pos, ebene, von)
        # Nur die Bots: sie sollen geblendet werden wie immer.
        from . import world as welt_modul
        b = K.BLENDEN
        for k in self._bots():
            st = welt_modul.blend_wert(pos, ebene, k, self.welt)
            if st > 0.0 and k.hirn is not None:
                k.hirn.blenden(b["mindest"] + (b["dauer"] - b["mindest"]) * st)
        return False

    def _ruckeln(self, kraft: float, anlass: str = "", pos=None,
                 ebene: int = 0, quelle=None) -> None:
        if self.beobachter and not self.ruckeln_beobachter:
            return
        super()._ruckeln(kraft, anlass, pos, ebene, quelle)

    def _meine_eingabe(self) -> dict:
        ein = super()._meine_eingabe()
        if self.beobachter or self._tm_offen:
            ein.update(will=[0.0, 0.0], feuert=False, zielt=False, nutzen=False,
                       ziehen=False, hb=False, knoepfe=[], waffe=-1)
        return ein

    @property
    def _tm_offen(self) -> bool:
        return self.spawner_offen or self.menue_offen

    @property
    def pausiert(self) -> bool:
        return self._tm_offen or Gefecht.pausiert.fget(self)

    def zielt_mit_maus(self) -> bool:
        """Das Fadenkreuz (seit 0.34.227) nur mit Figur - der Beobachter
        klickt auf Tasten und Karte, dem hilft der Pfeil mehr."""
        return not self.beobachter and super().zielt_mit_maus()

    def _marken_probe(self) -> None:
        """Alle drei Zeichen auf einmal: ein Ort, der naechste Gegner, der
        naechste Wagen (seit 0.34.227, komfort.py) - ohne Figur, die sie setzt."""
        mitte = pygame.Vector2(self.ich.pos)
        neu = [("ort", "", mitte + pygame.Vector2(60, -40), self.blick)]
        for art, liste in (("feind", [w for w in list(self.kaempfer.values()) + list(self.welt.wesen)
                                      if getattr(w, "lebt", False) and hasattr(w, "max_leben")
                                      and not getattr(w, "ist_fahrzeug", False) and w is not self.ich]),
                           ("wagen", [b for b in self.fahrzeuge if not getattr(b, "kaputt", False)])):
            if liste:
                w = min(liste, key=lambda w: w.pos.distance_to(mitte))
                neu.append((art, self.marke_name(w), pygame.Vector2(w.pos), int(w.ebene)))
        self.marken = tuple(dict(von=self.ich.nummer, team=-1, fraktion=self.ich.fraktion, pos=ort, ebene=eb,
                                 art=art, name=name, rest=K.MARKE["dauer"]) for art, name, ort, eb in neu)
        self.melde("%d ZEICHEN GESETZT" % len(neu))

    def _bots_steuern(self, dt: float) -> None:
        if not self.ki_stopp:
            super()._bots_steuern(dt)
            return
        # KI aus: jeder Bot steht und tut nichts - dieselbe Eingabe wie
        # ein Gast, der die Hand von der Tastatur nimmt.
        for k in self._bots():
            self._anwenden(k, {"t": "ein", "will": [0.0, 0.0],
                               "ziel": [k.ziel.x, k.ziel.y], "feuert": False,
                               "zielt": False, "knoepfe": []})

    def _tote_abrechnen(self, dt: float) -> None:
        if self.verwundete:
            # Wer jetzt erst richtig tot ist, bleibt als Leiche liegen -
            # ein paar Sekunden lang (Leiche).
            for k in self.kaempfer.values():
                if (not k.lebt and not k.abgerechnet and getattr(k, "ist_bot", False)
                        and getattr(k, "_leiche_gelegt", None) is not k.tode):
                    k._leiche_gelegt = k.tode
                    self._einsetzen(Leiche(k.pos, k.ebene, k.team, k.winkel))
        # Ein toter Bot kommt nur wieder, wenn NACHSCHUB AM KARTENRAND an ist
        # (seit 0.34.201, gemeldet: "als ob die automatischen Respawns an der
        # Karte immer noch an sind, obwohl das deaktiviert ist") - vorher stieg
        # jeder gefallene Bot mit WIEDEREINSTIEG am Rand wieder ein, und das sah
        # aus wie Nachschub. WIEDEREINSTIEG gilt jetzt fuer die eigene Figur.
        if not self.rand_nachschub:
            for nummer, k in list(self.kaempfer.items()):
                if (not k.lebt and k.abgerechnet and getattr(k, "ist_bot", False)
                        and k is not self.ich):
                    self.kaempfer.pop(nummer, None)
        super()._tote_abrechnen(dt)
        if not self.rand_nachschub:
            for nummer, k in list(self.kaempfer.items()):
                if (not k.lebt and k.abgerechnet and getattr(k, "ist_bot", False)
                        and k is not self.ich):
                    self.kaempfer.pop(nummer, None)
        if self.wiedereinstieg:
            return
        for nummer, k in list(self.kaempfer.items()):
            if not k.lebt and k.abgerechnet:
                self.kaempfer.pop(nummer, None)
                if k is self.ich:
                    self.beobachten()

    # ── Die Zeit ───────────────────────────────────────────────────
    @property
    def zeitfaktor(self) -> float:
        f = K.TESTMODUS["zeitfaktoren"]
        return float(f[max(0, min(len(f) - 1, self.faktor_nr))])

    def schritt(self, dt: float) -> None:
        self._meldung_tm_rest = max(0.0, self._meldung_tm_rest - dt)
        self._fliegen(dt)
        self._aufklaeren(dt)
        self._gott_anwenden()
        if self.zeit_stopp:
            n, self._einzel = self._einzel, 0
        else:
            self._konto += dt * self.zeitfaktor
            n = int(self._konto / dt + 1e-9)
            self._konto -= n * dt
        self._welt_schritte = min(n, max(K.TESTMODUS["hoechstens_schritte"],
                                         K.TESTMODUS["einzelschritt"]))
        super().schritt(dt)
        self._gott_anwenden()
        if self._match_neu_rest >= 0.0:
            self._match_neu_rest -= dt
            if self._match_neu_rest < 0.0:
                self.karte_laden(self.karte)     # dasselbe Match noch einmal

    def _fern_menschen(self) -> list:
        # Zielpuppen sind keine Menschen (seit 0.34.142): nur die Figur, die
        # man selbst steuert, zaehlt fuer die Fernregel der Bots.
        k = self.ich
        if self.beobachter or k is None or k not in self.kaempfer.values():
            return []
        return [(k.pos, k.ebene)]

    def _bot_vielfalt(self) -> bool:
        # Hier nur, wenn eingeschaltet (BOTS: VIELE WAFFEN) - siehe oben.
        return self.bots_vielfalt

    def _panzerjaeger_an(self) -> bool:
        return self.panzerjaeger_an and bool(self.fahrzeuge)

    def _markierungen_ablaufen(self, dt: float) -> None:
        # Das macht hier _aufklaeren, fuer alle Wesen und mit der Zeitlupe.
        pass

    def _aufklaeren(self, dt: float) -> None:
        """Markierungen laufen ab; mit dem FERNGLAS (seit 0.34.69) markiert
        die gesteuerte Figur jeden Gegner im Kegel zum Mauszeiger, den sie
        sehen kann."""
        if not self.zeit_stopp:
            for w in self.welt.wesen:
                if getattr(w, "markiert_rest", 0.0) > 0.0:
                    w.markiert_rest = max(0.0, w.markiert_rest - dt * self.zeitfaktor)
        k = self.ich
        if not self.fernglas or k is None or self.beobachter or not k.lebt:
            return
        f = K.AUSRUESTUNG["fernglas"]
        blick = k.ziel - k.pos
        if blick.length_squared() < 1.0:
            return
        winkel = math.degrees(math.atan2(blick.y, blick.x))
        for w in self.welt.nahe(k.pos, f["weite"], k.ebene):
            if w is k or not ausruestung_modul.ist_gegner(w, k.fraktion):
                continue
            ab = w.pos - k.pos
            if ab.length() > f["weite"]:
                continue
            delta = (math.degrees(math.atan2(ab.y, ab.x)) - winkel + 180) % 360 - 180
            if abs(delta) <= f["kegel"] and self.welt.sicht_frei(k.pos, w.pos, k.ebene):
                ausruestung_modul.markieren(w)

    def _ausruestung_zeichnen(self, ziel) -> None:
        """Markierte Gegner (eine rote Raute ueber ihnen), und in INFO auch
        versteckte Fallen, die Reichweite von Geschuetz, Drohne und
        Horchposten und der Kegel des Fernglases (seit 0.34.69)."""
        kam = self.kamera
        for w in self.welt.wesen:
            if w.ebene != self.blick or not w.lebt:
                continue
            if getattr(w, "markiert_rest", 0.0) > 0.0:
                p = kam.zu_bild(w.pos)
                y = int(p.y) - int(w.radius) - 8
                pygame.draw.polygon(ziel, K.C_RED, [(int(p.x), y - 4), (int(p.x) + 3, y),
                                                    (int(p.x), y + 4), (int(p.x) - 3, y)], 1)
            if not self.info or not getattr(w, "ist_ausruestung", False):
                continue
            p = kam.zu_bild(w.pos)
            # Bildpunkte je Weltpixel. Bis 0.34.263 stand hier der Zoom selbst:
            # herausgezoomt wuchsen die Kreise, statt mitzuschrumpfen.
            z = 1.0 / kam.zoom
            if isinstance(w, ausruestung_modul.Sprengfalle):
                if w.ausloeser == "draht":
                    a, b = w.draht_enden()
                    pygame.draw.line(ziel, K.C_AMBER, kam.zu_bild(a), kam.zu_bild(b), 1)
                else:
                    pygame.draw.circle(ziel, K.C_AMBER, p,
                                       max(2, int(K.AUSRUESTUNG["sprengfalle"]["radius"] * z)), 1)
            elif isinstance(w, ausruestung_modul.Geschuetz):
                # Ihr Bogen (seit 0.34.201): nur dort schiesst sie.
                g_ = K.AUSRUESTUNG["geschuetz"]
                r_ = g_["reichweite"] * z
                halb_ = g_["bogen"] / 2.0
                punkte_ = [p] + [p + pygame.Vector2(r_, 0).rotate(w.grund_winkel - halb_ + i_ * g_["bogen"] / 12.0)
                                 for i_ in range(13)] + [p]
                pygame.draw.lines(ziel, (150, 60, 50), False, punkte_, 1)
                if w.ziel is not None and w.ziel.lebt:
                    pygame.draw.line(ziel, K.C_RED, p, kam.zu_bild(w.ziel.pos), 1)
                text = "EMP" if w.emp_rest > 0 else ("LÄDT" if w.nachlade_rest > 0 else
                                                      "%d SCHUSS" % w.magazin)
                SCHRIFT.zeichnen(ziel, text, int(p.x), int(p.y) + 14, K.C_AMBER, 1,
                                 ausrichtung="mitte")
            elif isinstance(w, ausruestung_modul.Drohne):
                pygame.draw.circle(ziel, (120, 170, 255), p,
                                   int(K.AUSRUESTUNG["drohne"]["sicht"] * z), 1)
            elif isinstance(w, ausruestung_modul.Horchposten):
                r = int(K.AUSRUESTUNG["horchposten"]["weite"] * z * (1.0 - w.welle / 0.6))
                if w.welle > 0.0 and r > 2:
                    pygame.draw.circle(ziel, K.C_TEAL, p, r, 1)
        k = self.ich
        if self.fernglas and k is not None and not self.beobachter and k.ebene == self.blick:
            f = K.AUSRUESTUNG["fernglas"]
            blick = k.ziel - k.pos
            if blick.length_squared() > 1.0:
                p = kam.zu_bild(k.pos)
                for seite in (-1, 1):
                    rand = k.pos + blick.normalize().rotate(f["kegel"] * seite) * f["weite"]
                    pygame.draw.line(ziel, K.C_MUTED, p, kam.zu_bild(rand), 1)

    def _schritt_gastgeber(self, dt: float) -> None:
        """So oft rechnen, wie der Zeitfaktor sagt - auch keinmal."""
        n = self._welt_schritte
        if n <= 0:
            # Die Leitung bleibt offen, gerechnet wird nichts.
            self.gastgeber.annehmen()
            for _nummer, _nachricht in self.gastgeber.holen():
                pass
            self.hinweis = self._meldung_tm if self._meldung_tm_rest > 0 else ""
            return
        for _ in range(n):
            super()._schritt_gastgeber(dt)
            self._nachschub(dt)
        if self._meldung_tm_rest > 0:
            self.hinweis = self._meldung_tm

    # ── Nachschub am Kartenrand (seit 0.34.77) ──────────────────────────
    def _nachschub(self, dt: float) -> None:
        """Im Takt ein neuer Bot am Rand der Karte, fuer die Seite mit den
        wenigsten - bis K.TESTMODUS["nachschub"]["hoechstens"] Bots. Seite 0
        kommt von Westen, Seite 1 von Osten. Gemeldet: "einstellen, ob im
        Testmodus durchgehend in Schlachten neue Bots am Rand spawnen"."""
        if not self.rand_nachschub:
            return
        n = K.TESTMODUS["nachschub"]
        self._nachschub_rest -= dt
        if self._nachschub_rest > 0.0:
            return
        self._nachschub_rest = n["takt"]
        bots = [k for k in self._bots() if k.lebt]
        if len(bots) >= n["hoechstens"]:
            return
        je_team = [sum(1 for k in bots if getattr(k, "team", 0) == t) for t in (0, 1)]
        team = 0 if je_team[0] <= je_team[1] else 1
        pos = self._randplatz(team)
        if pos is None:
            return
        self.bot_setzen(pos, 0, {"team": team, "hirn": n["hirn"]})

    def _randplatz(self, team: int):
        """Ein freier Platz am West- (Seite 0) oder Ostrand der untersten
        Ebene, oder None."""
        e = self.welt.ebene(0)
        T = K.TILE
        rand = K.TESTMODUS["nachschub"]["rand"]
        for _ in range(60):
            tx = (self.rnd.randrange(rand, rand + 6) if team == 0
                  else e.breite - 1 - self.rnd.randrange(rand, rand + 6))
            ty = self.rnd.randrange(rand, max(rand + 1, e.hoehe - rand))
            if not e.begehbar(tx, ty):
                continue
            p = pygame.Vector2((tx + 0.5) * T, (ty + 0.5) * T)
            if self.welt.frei(p, K.SPIELER["radius"], 0, True):
                return p
        return None

    def melde(self, text: str, dauer: float = 2.5) -> None:
        self._meldung_tm = text
        self._meldung_tm_rest = dauer
        self.hinweis = text

    # ── Fliegen ────────────────────────────────────────────────────
    def _fliegen(self, dt: float) -> None:
        e = self.app.eingabe
        if not self._tm_offen and self.menue is None:
            self._zeiger_welt = pygame.Vector2(e.ziel_welt(self.kamera, self.ich.pos))
        if not self.beobachter or self._tm_offen or self.menue is not None:
            return
        g = self._geist
        richtung = e.richtung()
        tempo = K.TESTMODUS["flug"][self.flug_nr % len(K.TESTMODUS["flug"])]
        if pygame.key.get_mods() & pygame.KMOD_SHIFT:
            tempo *= K.TESTMODUS["turbo"]
        # Mit Zoom fliegt man im Bild gleich schnell: weiter herausgezoomt
        # ist die Welt kleiner, also muss man in ihr schneller sein.
        tempo *= max(1.0, self.kamera.zoom)
        g.pos += richtung * tempo * dt
        ebene = self.welt.ebene(g.ebene)
        g.pos.x = max(0.0, min(float(ebene.pixel_breite), g.pos.x))
        g.pos.y = max(0.0, min(float(ebene.pixel_hoehe), g.pos.y))
        g.vorher.update(g.pos)
        self._fern_flug_begrenzen()
        # Kein Vorausschauen zur Maus: die Kamera bleibt, wo man hinfliegt.
        g.ziel = pygame.Vector2(g.pos)

    # ── Figuren uebernehmen ────────────────────────────────────────
    def uebernehmen(self, k) -> None:
        """Eine Figur steuern. War sie ein Bot, ruht sein Hirn so lange."""
        if not self.beobachter:
            self.beobachten()
        if getattr(k, "ist_bot", False):
            k._bot_hirn = k.hirn
            k.hirn = None
            k.ist_bot = False
        k._testmodus = self
        k.schaden = types.MethodType(_schaden_mit_gott, k)
        self._geist.pos.update(k.pos)
        self.ich = k
        self._letzte_figur = k
        self.meine_nummer = k.nummer
        self.beobachter = False
        self.blick = k.ebene
        # Auf Touch klappt der Ziffernblock zu: die Knoepfe der Figur liegen
        # dort, wo er steht (NUM oben klappt ihn wieder auf).
        self._num_auf = False
        self.melde("DU STEUERST %s - 3: ZURÜCK ZUM BEOBACHTER" % k.name)

    def beobachten(self) -> None:
        """Zurueck zum Beobachter. Ein Bot bekommt sein Hirn zurueck, eine
        Figur ohne Hirn bleibt stehen, wo sie ist."""
        k = self.ich
        if k is not None and k is not self._geist:
            self._gott_aufheben(k)
            hirn = getattr(k, "_bot_hirn", None)
            if hirn is not None:
                k.hirn = hirn
                k.ist_bot = True
                k._bot_hirn = None
                hirn.neues_leben()
            self._geist.pos.update(k.pos)
            self._geist.ebene = k.ebene
            if k is self.__dict__.get("_ich_figur"):
                # Das ICH verschwindet mit dem Beobachter (seit 0.34.196,
                # gewuenscht: "wenn man den Beobachter verlaesst, waehrend man
                # tot ist, respawnt das Ich trotzdem und kaempft dann als
                # Bot"). Taste 3 setzt es neu am Zeiger, im selben Team.
                self._ich_team = k.team
                self._fahrzeug_loesen(k)
                self.loeschen(k)
                self._ich_figur = None
                if self.__dict__.get("_letzte_figur") is k:
                    self._letzte_figur = None
        self.ich = self._geist
        self.meine_nummer = self._geist.nummer
        self.beobachter = True
        self.melde("BEOBACHTER")

    def _gott_anwenden(self) -> None:
        k = self.ich
        if self.beobachter or k is None:
            return
        if "unverwundbar" in self.gott:
            k.unverwundbar = max(k.unverwundbar, 0.5)
        elif getattr(k, "_gott_unverwundbar", False):
            k.unverwundbar = 0.0
        k._gott_unverwundbar = "unverwundbar" in self.gott
        k.ki_unsichtbar = "unsichtbar" in self.gott
        if "munition" in self.gott:
            for name in k.waffen:
                d = K.WAFFEN[name]
                if d.get("magazin"):
                    k.magazin[name] = d["magazin"]
                k.vorrat[name] = max(k.vorrat.get(name, 0), k.vorrat_voll(name))
        if "faehigkeiten" in self.gott and getattr(k, "faehigkeit_rest", None):
            k.faehigkeit_rest.clear()

    def _gott_aufheben(self, k) -> None:
        if getattr(k, "_gott_unverwundbar", False):
            k.unverwundbar = 0.0
        k._gott_unverwundbar = False
        k.ki_unsichtbar = False

    # ── Setzen ─────────────────────────────────────────────────────
    def _einsetzen(self, w) -> None:
        """In die Welt - sofort, auch wenn die Zeit steht."""
        self.welt.dazu(w)
        self.welt.wesen.extend(self.welt.neue)
        self.welt.neue.clear()

    def _stelle(self, pos, ebene: int, radius: float, streuung: float, rnd):
        p = pygame.Vector2(pos)
        if streuung > 0:
            p += pygame.Vector2(rnd.uniform(0, streuung), 0).rotate(rnd.uniform(0, 360))
        if not self.welt.in_karte(p, ebene, K.TILE + radius):
            # Hinter dem Rand der Karte (seit 0.34.206): frei() haelt den
            # Boden dort fuer frei, aber es fuehrt kein Weg herein.
            return self.welt.platz_innen(p, radius, ebene)
        if not self.welt.frei(p, radius, ebene, True):
            p = pygame.Vector2(self.welt.landeplatz(p, radius, ebene))
        return p

    def _figur_platz(self, k, pos, ebene: int) -> None:
        k.pos.update(pos)
        k.vorher.update(pos)
        k.ebene = ebene
        k.tempo.update(0, 0)
        k.unverwundbar = 0.0

    def _figur_einstellen(self, k, team: int, leben: float) -> None:
        k.team = team
        k.team_wunsch = team
        k.team_fest = True
        k.fraktion = self._fraktion_fuer(k.nummer, team)
        k.max_leben = K.SPIELER["leben"] * float(leben)
        k.leben = k.max_leben

    def bot_setzen(self, pos, ebene: int, w: dict):
        k = self._bot_dazu(w.get("team", 0), w.get("hirn"))
        self._figur_einstellen(k, w.get("team", 0), w.get("leben", 1.0))
        # ZUFALL: der Soldat, den _bot_dazu ihm schon gegeben hat.
        if w.get("aussehen", "zufall") != "zufall":
            k.skin = figuren.saeubern(w["aussehen"])
        self._laden_probe_an(k)
        if w.get("waffe", "zufall") != "zufall":
            # Die zweite aus den Waffen der Bots (seit 0.34.62): mit den
            # neuen in der Auswahl hielt ein Bot sonst oft eine, mit der er
            # nicht umgehen kann - und jede Szene mit festem Seed lief anders.
            from .bots import bot_waffen_gewichten
            andere = [x for x in K.BOTS["waffen"] if x != w["waffe"]]
            zweite = bot_waffen_gewichten([w["waffe"], self._bot_rnd.choice(andere)], self._bot_rnd)[1]
            lo = {"name": "BOT", "waffen": [w["waffe"], zweite],
                  "wuerfe": ["granate"]}
            k.loadout = lo
            k.waffen = konto_modul.hotbar_aus_loadout(lo)
            k.waffe = k.waffen.index(w["waffe"])
            self._bot_munition(k)
        if w.get("klasse"):
            self.klasse_geben(k, w["klasse"])
        self._figur_platz(k, pos, ebene)
        self.welt.wesen.extend(self.welt.neue)
        self.welt.neue.clear()
        k.hirn.neues_leben()
        k._max_leben_voll = k.max_leben
        k.aufhelfen = types.MethodType(_aufhelfen_einmal, k)
        k.revive_an = self.verwundete
        return k

    def trupp_setzen(self, pos, ebene: int, w: dict):
        """Ein Trupp aus GOAP-Bots mit einem Anfuehrer (seit 0.34.39). Der
        Anfuehrer traegt einen Repetierer und eine Rauchgranate, mit FUNK
        dazu das Funkgeraet. GEMISCHT: einer mit MG, einer mit Schrot, einer
        mit Scharfschuetzengewehr, der Rest Sturmgewehr."""
        from .trupp import Trupp, trupps
        team = w.get("team", 0)
        liste = trupps(self)
        vergeben = {t.name for t in liste}
        name = next((n for n in K.TRUPP["namen"] if n not in vergeben),
                    "TRUPP %d" % (len(liste) + 1))
        trupp = Trupp(self, team, name)
        n = int(w.get("groesse", 4))
        # Aus dem Zufall der Bots (seit 0.34.52): mit festem Seed ist dann
        # auch die Aufstellung jedes Mal dieselbe (tests/test_verhalten.py).
        rnd = random.Random(self._bot_rnd.random())
        fuehrer = w.get("fuehrer", "funk")
        for i in range(n):
            p = self._stelle(pos + pygame.Vector2(26 * (i % 3) - 26, 26 * (i // 3)),
                             ebene, 12.0, 0.0, rnd)
            ist_fuehrer = i == 0 and fuehrer != "keiner"
            waffe = "zufall"
            if not ist_fuehrer and w.get("mischung", "gemischt") == "gemischt":
                nr = i - (1 if fuehrer != "keiner" else 0)
                mischung = K.TRUPP["mischung"]
                waffe = mischung[nr] if nr < len(mischung) else "sturm"
            k = self.bot_setzen(p, ebene, {"team": team, "hirn": "goap", "waffe": waffe,
                                           "leben": w.get("leben", 1.0)})
            if ist_fuehrer:
                lo = dict(K.TRUPP["fuehrer_loadout"], name="BOT")
                k.loadout = lo
                k.waffen = konto_modul.hotbar_aus_loadout(lo)
                k.waffe = 0
                self._bot_munition(k)
                k.funkgeraet = fuehrer == "funk"
                trupp.fuehrer = k
            k.hirn.trupp = trupp
            trupp.mitglieder.append(k)
        if trupp.fuehrer is None:
            trupp.fuehrer = trupp.mitglieder[0]
        liste.append(trupp)
        return trupp

    def panzerjaeger_setzen(self, pos, ebene: int, w: dict):
        """Ein Panzerjaeger (seit 0.34.95, bots.panzerjaeger_waffen): eine
        Panzerabwehrwaffe (meist Raketen) und eine gewoehnliche."""
        from .bots import panzerjaeger_waffen
        k = self.bot_setzen(pos, ebene, w)
        lo = {"name": "BOT", "waffen": panzerjaeger_waffen(k.nummer, k.waffen[0] if k.waffen else "sturm"),
              "wuerfe": ["granate"]}
        k.loadout = lo
        k.waffen = konto_modul.hotbar_aus_loadout(lo)
        k.waffe = 0
        k.panzerjaeger = True
        self._bot_munition(k)
        return k

    def fahrer_setzen(self, pos, ebene: int, w: dict, mit_fahrzeug: bool = True):
        """Ein Bot, der fahren darf (seit 0.34.71) - im Aussehen des
        Panzerfahrers. Mit Fahrzeug sitzt er gleich drin; ohne geht er zum
        naechsten freien (bots.BotHirn._zum_fahrzeug)."""
        k = self.bot_setzen(pos, ebene, {"team": w.get("team", 0), "hirn": w.get("hirn", "goap"),
                                         "aussehen": "panzerfahrer"})
        k.darf_fahren = True
        # Direkt und nicht ueber figuren.saeubern: der Panzerfahrer haelt im
        # Bild fest eine Pistole und ist darum fuer Spieler nicht waehlbar.
        # Im Testmodus (ohne Netz) soll man ihn aber sehen.
        k.skin = "panzerfahrer"
        if mit_fahrzeug:
            b = self.fahrzeug_setzen(w.get("fahrzeug", "panzer"), pos, ebene, w)
            self._einsteigen(k, b)
        return k

    def napalm_lache_setzen(self, pos, ebene: int):
        """Eine Napalmlache wie aus dem Angriff (Groesse und Dauer in der
        Mitte von K.SCHLACHT napalm), am Zeiger."""
        from .entities import Brandflaeche
        n = K.SCHLACHT["napalm"]
        brand = Brandflaeche(pygame.Vector2(pos), ebene, radius=sum(n["radius"]) / 2.0,
                             dauer=sum(n["dauer"]) / 2.0, napalm=True)
        self.welt.feuer.append(brand)
        return brand

    def schildtraeger_setzen(self, pos, ebene: int, w: dict):
        """Ein Bot mit grossem Schild und Pistole (seit 0.34.71, K.SCHILD)."""
        k = self.bot_setzen(pos, ebene, {"team": w.get("team", 0), "hirn": w.get("hirn", "goap"),
                                         "aussehen": "schildtraeger", "waffe": K.SCHILD["waffe"],
                                         "leben": w.get("leben", 1.0)})
        k.schild = True
        k.skin = "schildtraeger"     # wie beim Fahrer: das Schild ist fest im Bild
        return k

    def vorlage_setzen(self, pos, ebene: int, w: dict):
        """Ein Trupp aus einer Vorlage (K.TRUPP_VORLAGEN, seit 0.34.71): jedes
        Mitglied mit Aussehen, Waffe und Wurfwaffe, Schildtraeger mit
        Schild, und - wenn die Vorlage eines hat - ein Fahrzeug mit Fahrer."""
        from .trupp import Trupp, trupps
        v = K.TRUPP_VORLAGEN[w.get("vorlage", next(iter(K.TRUPP_VORLAGEN)))]
        team = w.get("team", 0)
        liste = trupps(self)
        vergeben = {t.name for t in liste}
        name = next((n for n in K.TRUPP["namen"] if n not in vergeben),
                    "TRUPP %d" % (len(liste) + 1))
        trupp = Trupp(self, team, name)
        rnd = random.Random(self._bot_rnd.random())
        for i, (aussehen, waffe, wurf, schild) in enumerate(v["mitglieder"]):
            p = self._stelle(pos + pygame.Vector2(26 * (i % 3) - 26, 26 * (i // 3)),
                             ebene, 12.0, 0.0, rnd)
            k = self.bot_setzen(p, ebene, {"team": team, "hirn": "goap", "waffe": waffe,
                                           "aussehen": aussehen, "leben": w.get("leben", 1.0)})
            lo = {"name": "BOT", "waffen": [waffe] + [x for x in k.loadout["waffen"]
                                                      if x != waffe][:1],
                  "wuerfe": [wurf]}
            k.loadout = lo
            k.waffen = konto_modul.hotbar_aus_loadout(lo)
            k.waffe = k.waffen.index(waffe)
            self._bot_munition(k)
            k.skin = aussehen if aussehen in K.FIGUREN else k.skin
            if schild:
                k.schild = True
            if i == 0:
                k.funkgeraet = True
                trupp.fuehrer = k
            k.hirn.trupp = trupp
            trupp.mitglieder.append(k)
        liste.append(trupp)
        if v["fahrzeug"]:
            hinten = pygame.Vector2(pos) + pygame.Vector2(0, 90)
            self.fahrer_setzen(hinten, ebene, {"team": team, "fahrzeug": v["fahrzeug"],
                                               "winkel": 0.0}, mit_fahrzeug=True)
            fahrer = self.fahrzeuge[-1].fahrer
            if fahrer is not None and v["fahrer"]:
                fahrer.skin = v["fahrer"]
        return trupp

    def trupp_auftrag(self, art: str, pos, ebene: int, w: dict):
        """Dem naechsten Trupp der Mannschaft einen Auftrag: hier halten,
        hierher angreifen, oder frei suchen."""
        from .trupp import trupps
        team = w.get("team", 0)
        eigene = [t for t in trupps(self) if t.team == team and t.lebende()]
        if not eigene:
            self.melde("KEIN TRUPP IN %s" % _team_text(team))
            return None
        t = min(eigene, key=lambda t: t.lebende()[0].pos.distance_to(pos))
        if art == "frei":
            t.auftrag = dict(art="frei", ort=None, ebene=ebene, wichtig=False)
        else:
            t.auftrag = dict(art=art, ort=pygame.Vector2(pos), ebene=ebene,
                             wichtig=bool(w.get("wichtig", False)) and art == "halten")
        return t

    def _armee_modus_text(self) -> str:
        from .armee import armeen
        liste = armeen(self)
        if not liste:
            return "KEINE ARMEE"
        modi = {a.modus for a in liste}
        return "GEMISCHT" if len(modi) > 1 else ("PERFEKT" if "perfekt" in modi else "MENSCH")

    def armee_modus_wechseln(self) -> None:
        """Alle Armeen PERFEKT <-> MENSCH. Wer MENSCH wird, bekommt eine
        Seele; wer PERFEKT wird, verliert sie (und kommt zurueck zum Trupp)."""
        from .armee import armeen
        from .seele import seelen_geben
        for a in armeen(self):
            if a.modus == "perfekt":
                a.modus = "mensch"
                seelen_geben(a)
            else:
                a.modus = "perfekt"
                for m in list(self.kaempfer.values()):
                    s = getattr(getattr(m, "hirn", None), "seele", None)
                    if s is not None and s.armee is a:
                        if s.abseits is not None and s.zustand not in ("desertiert", "uebergelaufen"):
                            s._zurueck()
                        m.hirn.seele = None

    def armee_setzen(self, pos, ebene: int, w: dict):
        """Eine ganze Armee (seit 0.34.161, armee.py): Stab in der Mitte,
        Zuege aus Trupps ringsum."""
        from .armee import armee_bauen
        rnd = random.Random(self._bot_rnd.random())
        return armee_bauen(self, pygame.Vector2(pos), ebene, int(w.get("armee_groesse", 40)),
                           w.get("team", 0), w.get("armee_modus", "perfekt"),
                           int(w.get("trupp_groesse", 5)), self.trupp_setzen, rnd)

    def armee_befehl(self, art: str, pos, ebene: int, w: dict):
        """Der Armee der Mannschaft einen Befehl am Zeiger geben."""
        from .armee import armeen, Befehl
        team = w.get("team", 0)
        eigene = [a for a in armeen(self) if a.team == team and a.leute()]
        if not eigene:
            self.melde("KEINE ARMEE IN %s" % _team_text(team))
            return None
        a = min(eigene, key=lambda a: (a.hq_ort or pos).distance_to(pos))
        pos = pygame.Vector2(pos)
        radius = float(w.get("armee_radius", 350))
        if art == "aufheben":
            a.befehle_loeschen()
            return a
        if art == "vip":
            vip = self.bot_setzen(pos, ebene, {"team": team, "hirn": "goap", "aussehen": "zufall",
                                               "waffe": "zufall", "leben": 1.0})
            vip.name = "VIP"
            return a.befehl_geben(Befehl("vip", pos, ebene, vip=vip))
        if art == "vip_ziel":
            b = next((b for b in reversed(a.befehle) if b.art == "vip" and not b.fertig), None)
            if b is None:
                self.melde("KEIN VIP")
                return None
            b.ziel = pos
            return b
        if art == "durchqueren":
            return a.befehl_geben(Befehl("durchqueren", pos, ebene, ziel=pos))
        if art == "kampf":
            return a.befehl_geben(Befehl("kampf", pos, ebene, angreifen=w.get("front_art") == "angriff"))
        return a.befehl_geben(Befehl(art, pos, ebene, radius=radius,
                                     stufe=int(w.get("wachsamkeit", 1))))

    def puppe_setzen(self, pos, ebene: int, w: dict, name: str = ""):
        nummer = self._naechste_figur
        while nummer in self.kaempfer:
            nummer += 1
        self._naechste_figur = nummer + 1
        k = self._dazu(nummer, name or "PUPPE %d" % (nummer - K.TESTMODUS["figur_ab"] + 1),
                       w.get("team", 0), None)
        self._figur_einstellen(k, w.get("team", 0), w.get("leben", 1.0))
        aussehen = w.get("aussehen", "")
        if aussehen == "zufall":
            # Aus dem Namen, wie bei den Bots - ohne deren Zufall.
            alle = figuren.waehlbar()
            aussehen = random.Random(k.name).choice(alle) if alle else ""
        k.skin = figuren.saeubern(aussehen)
        self._laden_probe_an(k)
        self._waffe_geben(k, w.get("waffe_figur", "alle"))
        self._figur_platz(k, pos, ebene)
        self.welt.wesen.extend(self.welt.neue)
        self.welt.neue.clear()
        return k

    def _loadout_anlegen(self, k) -> None:
        """Wie im Gefecht - aber JEDER HAT ALLES heisst hier auch die
        Spezialwaffen aus dem Nachschub (seit 0.34.201)."""
        super()._loadout_anlegen(k)
        if k.ist_bot or self.mit_loadouts or getattr(k, "loadout", None) or getattr(k, "rpg", False):
            return
        alle = testmodus_alle()
        if list(k.waffen) != alle and set(k.waffen) <= set(alle):
            halten = k.waffe_name if k.waffen else ""
            k.waffen = alle
            k.waffe = alle.index(halten) if halten in alle else 0
            for n in alle:
                k.magazin.setdefault(n, K.WAFFEN[n]["magazin"])
                k.vorrat.setdefault(n, k.vorrat_voll(n))

    def _waffe_geben(self, k, waffe: str) -> None:
        """Eine Spielerfigur mit dieser Waffe vorn (seit 0.34.62), dazu das
        Sturmgewehr (oder der Repetierer) und eine Granate - volle
        Magazine, voller Vorrat. Gemerkt als ihr Loadout, damit sie die
        Waffe nach dem Wiedereinstieg wieder hat."""
        if not waffe or waffe == "alle" or waffe not in K.WAFFEN:
            # ALLE: wirklich alle, auch die Spezialwaffen (seit 0.34.201).
            alle = testmodus_alle()
            k.loadout = None
            k.waffen = alle
            k.waffe = 0
            k.magazin = {n: K.WAFFEN[n]["magazin"] for n in alle}
            k.vorrat = {n: k.vorrat_voll(n) for n in alle}
            return
        zweite = "sturm" if waffe != "sturm" else "repetierer"
        lo = {"name": "TEST", "waffen": [waffe, zweite], "wuerfe": ["granate"]}
        k.loadout = lo
        k.angemeldet = dict(lo)
        k.waffen = konto_modul.hotbar_aus_loadout(lo)
        k.waffe = k.waffen.index(waffe)
        k.magazin = {n: K.WAFFEN[n]["magazin"] for n in k.waffen}
        k.vorrat = {n: k.vorrat_voll(n) for n in k.waffen}

    def ich_setzen(self, pos, ebene: int, w: dict):
        w = dict(w)
        ich = w.pop("aussehen_ich", "eigen")
        klasse = w.pop("klasse", "")
        w["aussehen"] = self.mein_aussehen() if ich == "eigen" else ich
        # Es gibt nur ein ICH (seit 0.34.164, gemeldet: "nach dem Respawn ist
        # meine Entitaet woanders noch gespawnt und macht nichts"): das alte
        # verschwindet, statt ohne Steuerung stehen zu bleiben.
        alt = self.__dict__.get("_ich_figur")
        if alt is not None and any(x is alt for x in self.kaempfer.values()):
            if self.ich is alt:
                self.beobachten()
            self._fahrzeug_loesen(alt)
            self.loeschen(alt)
        k = self.puppe_setzen(pos, ebene, w, name="ICH")
        if klasse:
            self.klasse_geben(k, klasse)
        self._ich_figur = k
        self.uebernehmen(k)
        return k

    def kapsel_ich(self, pos, ebene: int, w: dict):
        """Die eigene Figur kommt per Hoellenkapsel (seit 0.34.182): sie faellt
        auf die Stelle, man lenkt sie und steigt unten aus."""
        k = self.ich_setzen(pos, ebene, w)
        if not self.absprung_starten(k, pygame.Vector2(pos)):
            self.melde("KEIN PLATZ FÜR DIE KAPSEL")
        return k

    def kapsel_bot(self, pos, ebene: int, w: dict):
        """Ein Bot per Hoellenkapsel (seit 0.34.182): er lenkt auf den naechsten
        Gegner im Bereich und zerquetscht ihn, wenn er ihn trifft."""
        k = self.bot_setzen(pos, ebene, dict(w, anzahl=1))
        if isinstance(k, list):
            k = k[0] if k else None
        if k is None or not self.absprung_starten(k, pygame.Vector2(pos)):
            self.melde("KEIN PLATZ FÜR DIE KAPSEL")
        return k

    def klasse_geben(self, k, klasse: str) -> None:
        """Eine Klasse (seit 0.34.73): ihr Satz - die erste Waffe aus WAFFE,
        wenn sie zur Klasse gehoert, sonst die ersten beiden der Klasse -,
        ihre Vorteile und die Faehigkeit auf C."""
        vorher = [w for w in getattr(k, "waffen", ()) if K.WAFFEN.get(w, {}).get("art") != "wurf"]
        lo = konto_modul.loadout_saeubern({"name": "TEST", "klasse": klasse,
                                           "waffen": vorher[:1], "wuerfe": []})
        k.loadout = lo
        k.angemeldet = dict(lo)
        k.waffen = konto_modul.hotbar_aus_loadout(lo)
        k.waffe = 0
        k.magazin = {n: K.WAFFEN[n]["magazin"] for n in k.waffen}
        k.vorrat = {n: k.vorrat_voll(n) for n in k.waffen}
        from . import klassen as klassen_modul
        klassen_modul.anwenden(k)
        k.leben = k.max_leben

    def gegner_setzen(self, art: str, pos, ebene: int, w: dict):
        g = KampfGegner(pygame.Vector2(pos), art, ebene, self)
        g.max_leben *= float(w.get("leben", 1.0))
        g.leben = g.max_leben
        g.ki_aus = not w.get("ki", True)
        if w.get("hirn"):
            g.hirn_setzen(w["hirn"])
        self._einsetzen(g)
        if K.ist_boss(art):
            self.boss = g
        return g

    def buggy_setzen(self, pos, ebene: int, w: dict):
        return self.fahrzeug_setzen("buggy", pos, ebene, w)

    def boost_buggy_setzen(self, pos, ebene: int, w: dict):
        """Ein Buggy mit dem Raketenschub aus AUTOBALL, voll geladen. Er
        stoesst an andere Wagen wie jeder Buggy."""
        b = self.fahrzeug_setzen("buggy", pos, ebene, w)
        b.mit_boost = True
        b.boost_vorrat = K.AUTOBALL["boost_voll"]
        return b

    def fahrzeug_setzen(self, art: str, pos, ebene: int, w: dict):
        """Ein Fahrzeug dieser Art (fahrzeug.ARTEN). Wo es nicht hinpasst,
        sucht es den naechsten freien Platz in wachsenden Ringen - ein
        Panzer ist groesser als die Stelle, die der Spawner prueft."""
        b = fahrzeug_modul.neu(art, pos, ebene, float(w.get("winkel", 0)))
        b.welt = self.welt
        # Das Raster neu, bevor gesucht wird: ein eben gesetzter Wagen
        # steht sonst erst nach dem naechsten Schritt darin, und der
        # zweite landete genau auf dem ersten (gefunden mit dem Test).
        self.welt._raster_bauen()
        if not b.passt(b.pos):
            for r in range(8, 200, 8):
                frei = None
                for i in range(16):
                    p = pygame.Vector2(pos) + pygame.Vector2(r, 0).rotate(i * 22.5)
                    if b.passt(p):
                        frei = p
                        break
                if frei is not None:
                    b.pos.update(frei)
                    b.vorher.update(frei)
                    break
        if hasattr(b, "aufbau"):
            b.aufbau = b.winkel
        b.start = (pygame.Vector2(b.pos), b.ebene, b.winkel)
        self.fahrzeuge.append(b)
        self._einsetzen(b)
        return b

    def bewohner_setzen(self, gruppe: str, art: str, pos, ebene: int, w: dict):
        """Ein NPC (`gruppe` "npc", `art` eine Kennung aus K.FIGUREN) oder ein
        Tier ("tier", eine Art aus K.TIERE). Der Zufall kommt aus der
        Stelle, nicht aus dem Zufall der Bots."""
        saat = int(pos.x) * 7919 + int(pos.y)
        if gruppe == "tier":
            t = K.TIERE[art]
            farbe = w.get("farbe_" + art, 0)
            if farbe == "zufall":
                farbe = random.Random(saat).randrange(len(t["farben"]))
            b = Bewohner(pos, ebene, figuren.tier_bildname(art, int(farbe)),
                         t["leben"], t["radius"], True,
                         random.Random(saat + 1).uniform(0, 360), saat)
        else:
            band = w.get("stirnband", "") if art == "ueberlebende" else ""
            bild = "npc_%s_%s" % (art, band) if band else "npc_" + art
            b = Bewohner(pos, ebene, bild, K.NPC["leben"], K.NPC["radius"], False,
                         float(w.get("winkel", 0)), saat)
        self._einsetzen(b)
        return b

    def waffenfigur_setzen(self, pos, ebene: int, w: dict):
        """Eine Figur, die eine Waffe aus dem Waffenpaket haelt (seit
        0.34.61) - nur das Bild: sie steht, nimmt Schaden und faellt um
        wie ein NPC, schiesst aber nicht."""
        teams = K.TEAMS["kombi"]
        team = w.get("team", 0)
        vorsatz = teams[team]["name"].lower() + "_" if 0 <= team < len(teams) else ""
        waffe = w.get("paket_waffe", next(iter(K.PAKET_HAND)))
        b = Bewohner(pos, ebene, "spieler_%s%s" % (vorsatz, waffe), K.NPC["leben"],
                     K.NPC["radius"], False, float(w.get("winkel", 0)))
        self._einsetzen(b)
        return b

    def beute_setzen(self, art: str, pos, ebene: int):
        b = KampfBeute(pygame.Vector2(pos), art, ebene, self.kaempfer)
        self._einsetzen(b)
        return b

    def ausruestung_setzen(self, name: str, pos, ebene: int, w: dict) -> list:
        """Bauen, Fallen, Aufklaerung, Hilfe (seit 0.34.69)."""
        team = w.get("team", 0)
        fraktion = "team%d" % team if team >= 0 else "frei"
        dinge = ausruestung_modul.bauen(name, pos, ebene, fraktion, float(w.get("winkel", 0)))
        for d in dinge:
            self._einsetzen(d)
        return dinge

    def nachschub_setzen(self, was: str, pos, w: dict):
        """Ein Nachschub wie aus dem Menue der SCHLACHT (seit 0.34.100): ohne
        Punkte und ohne Pruefung, ob es dort erlaubt waere - nur der Abwurf
        sucht sich wie immer eine freie Landestelle."""
        from .schlacht import Dropzone, Ueberflug
        team = max(0, int(w.get("team", 0)))
        pos = pygame.Vector2(pos)
        if was == "aufklaerung":
            fraktion = self._fraktion_fuer(K.BOTS["nummer_ab"], team)
            u = Ueberflug(pos, team, fraktion, self.welt.ebene(0).pixel_breite)
            self.ueberfluege.append(u)
            return u
        if was == "fallschirmjaeger":
            return self.fallschirmjaeger_abwerfen(pos, team)
        if was == "truppenkapsel":
            return self.truppenkapsel_rufen(pos, team, vorlauf=1.0)
        if was in ("heilfeld", "atomschlag"):
            # Seit 0.34.220 (schlaege.py): wie gekauft, ohne Rufer.
            from . import schlaege
            if was == "heilfeld":
                f_ = schlaege.Heilfeld(pos, team)
                self.heilfelder.append(f_)
                return f_
            a_ = schlaege.Atomschlag(pos, team)
            self.atomschlaege.append(a_)
            self.ansagen("ATOMSCHLAG IN %d SEKUNDEN" % int(K.ATOMSCHLAG["vorlauf"]), 3.0)
            return a_
        if was == "napalm":
            from .schlacht import Luftangriff
            richtung = pygame.Vector2(1, 0).rotate(float(w.get("winkel", 0.0) or 0.0))
            ende = self.napalm_ende(pos, pos + richtung)
            fraktion = self._fraktion_fuer(K.BOTS["nummer_ab"], team)
            la = Luftangriff(pos, ende, team, fraktion)
            self.luftangriffe.append(la)
            return la
        zone = Dropzone(pos, team, was, 0.0, einmalig=True)
        zone.rest = 1.0
        # Besatzung (seit 0.34.188): ein Heli mit Pilot kommt dann von oben.
        # Je Fahrzeug eine eigene Einstellung (bots_<art>, seit 0.34.196).
        bots = w.get("bots_" + was, w.get("bots", 0))
        zone.besatzung = max(0, min(self.besatzung_plaetze(was), int(bots or 0)))
        self.dropzonen.append(zone)
        return zone

    def nagelfeld_setzen(self, pos, ebene: int):
        n = Nagelfeld(pygame.Vector2(pos), ebene)
        self.welt.naegel.append(n)
        return n

    def wurf_setzen(self, art: str, pos, ebene: int, w: dict):
        if K.WAFFEN[art].get("gerade"):
            # Der Schneeball ist auch im Spiel keine Granate (entities.feuern):
            # er trifft, wer dort steht, sonst zerfaellt er. Als Granate mit
            # Umkreis 0 teilte er beim Zuenden durch null, sobald er auf einer
            # Figur lag, und das Spiel stuerzte ab (seit 0.34.266).
            ball = Wurfkoerper(pygame.Vector2(pos), 0.0, K.WAFFEN[art], ebene, von=None, weite=0.0, waffe=art)
            self._einsetzen(ball)
            return ball
        gr = Granate(pygame.Vector2(pos), 0.0, K.WAFFEN[art], ebene, von=None, weite=0.0)
        if w.get("zuender") == "sofort":
            gr.welt = self.welt
            gr.zuenden()
            return gr
        self._einsetzen(gr)
        return gr

    def zone_setzen(self, pos, ebene: int) -> None:
        """Den Kreis hierher. Ab jetzt wird um ihn gekaempft wie in HUEGEL,
        und die Bots wollen hinein."""
        self._zone_an = True
        self.regeln["zone"] = True
        self.kreise = [(ebene, pygame.Vector2(pos), "T")]
        self.kreis_nr = 0
        self.kreis_rest = 1e9         # er wandert nicht
        self._kreis_setzen(0)
        self.zone_stand = [0.0] * len(K.TEAMS["namen"])
        self.zone_halter = -1

    def zone_aus(self) -> None:
        self._zone_an = False
        self.regeln["zone"] = False

    def spawnen(self, eintrag=None, pos=None, ebene=None) -> list:
        """Den Eintrag so oft setzen, wie eingestellt ist. Gibt zurueck,
        was gesetzt wurde."""
        eintrag = eintrag or self.eintraege[self._sp_nr]
        pos = pygame.Vector2(self._zeiger_welt if pos is None else pos)
        ebene = self.blick if ebene is None else ebene
        w = self.werte(eintrag)
        anzahl = int(w.get("anzahl", 1)) if eintrag.mehrfach else 1
        rnd = random.Random(self._bot_rnd.random())     # wie trupp_setzen
        raus = []
        for _ in range(anzahl):
            p = self._stelle(pos, ebene, 12.0, float(w.get("streuung", 0)), rnd)
            ding = eintrag.setzen(self, p, ebene, w)
            if ding is not None:
                raus.append(ding)
        self._zuletzt = eintrag
        self.melde("%d x %s" % (max(1, len(raus)), eintrag.name))
        return raus

    def werte(self, eintrag) -> dict:
        """Die eingestellten Werte eines Eintrags (Schluessel -> Wert)."""
        gemerkt = self._sp_werte.setdefault(eintrag.name, {})
        raus = {}
        for o in eintrag.optionen:
            werte = OPTIONEN[o][1]()
            i = gemerkt.get(o, 0)
            raus[o] = werte[max(0, min(len(werte) - 1, i))]
        return raus

    def wert_verstellen(self, eintrag, option: str, schritt: int) -> None:
        gemerkt = self._sp_werte.setdefault(eintrag.name, {})
        werte = OPTIONEN[option][1]()
        gemerkt[option] = (gemerkt.get(option, 0) + schritt) % len(werte)

    # ── Wegnehmen ──────────────────────────────────────────────────
    def alles_weg(self) -> None:
        """Alles aus der Welt ausser der Figur, die man steuert - auch das
        Wasser, das der Spawner gemalt hat (seit 0.34.131)."""
        alt = self.__dict__.pop("_wasser_alt", None)
        if alt:
            for ebene, tx, ty, kachel in reversed(alt):
                self.welt.ebene(ebene).setzen(tx, ty, kachel)
            self._wege_neu(alt[0][0])
        bleibt = None if self.beobachter else self.ich
        for w in self.welt.wesen + self.welt.neue:
            if w is not bleibt:
                w.lebt = False
        self.welt.neue.clear()
        self.welt.wesen[:] = [w for w in self.welt.wesen if w is bleibt]
        for nummer, k in list(self.kaempfer.items()):
            if k is not bleibt:
                self.kaempfer.pop(nummer, None)
        self.fahrzeuge = []
        self._fahrzeug_warte = []
        self.welt.feuer.clear()
        self.welt.naegel.clear()
        self.welt.gas.clear()
        self.welt.rauch.clear()
        self.welt.partikel.clear()
        self.welt.flammen.clear()
        self.welt.muendungen.clear()
        # Seit 0.34.207 auch alles, was liegen blieb (gemeldet: LEEREN soll
        # "Hoellenkapseln, die noch stehen, Flecken auf dem Boden und Wracks"
        # loeschen): Kapselteile, Truemmer und Wrackbrocken (Effekte),
        # Feuerbaelle, fliegende Leichen, Blut-, Brand- und Kraterflecken,
        # Schneespuren, und die Kapseln und Abwuerfe der SCHLACHT.
        for name in ("effekte", "atompilze", "feuerbaelle", "flugleichen", "aufschriften",
                     "lichtblitze", "entladungen", "schneespuren"):
            liste = getattr(self.welt, name, None)
            if isinstance(liste, list):
                liste.clear()
        self.welt.brennt.clear()
        for e in self.welt.ebenen:
            e.dekale.clear()
        for name in ("abwuerfe", "kapseln", "truppenkapseln", "ueberfluege", "luftangriffe",
                     "heilfelder", "atomschlaege"):
            if isinstance(getattr(self, name, None), list):
                setattr(self, name, [])
        if isinstance(self.__dict__.get("_bot_geraeusche"), list):
            self._bot_geraeusche = []
        self.gegner_offen = []
        self.welle_rest = []
        self.boss = None
        self._stuerme = []
        self._bot_rollen = {}
        self._trupps = []
        self._funknetz = []
        self.__dict__.pop("uf_test_kolonne", None)
        self.zone_aus()
        self.melde("ALLES WEG")

    def am_zeiger(self, pos=None):
        """Das Wesen, das dem Zeiger am naechsten liegt (auf der angeschauten
        Ebene), oder None."""
        pos = pygame.Vector2(self._zeiger_welt if pos is None else pos)
        # In der Fernsicht zaehlen Bildpunkte: 40 Weltpixel waeren dort zwei.
        bestes, weite = None, max(K.TESTMODUS["greifen"], K.TESTMODUS["fern"]["greifen"] * self.kamera.zoom)
        for w in self.welt.wesen + self.welt.neue:
            if not w.lebt or w is self.ich or w.ebene != self.blick:
                continue
            d = w.pos.distance_to(pos) - getattr(w, "radius", 0.0)
            if d < weite:
                bestes, weite = w, d
        return bestes

    def toeten(self, w) -> bool:
        """Sterben lassen wie im Spiel - mit Fleck und Todeslaut (seit 0.34.33).
        Ein Buggy geht hoch. Was nicht sterben kann (Zielpuppe, Beute, eine
        Granate), gibt False zurueck und wird stattdessen geloescht."""
        if getattr(w, "ist_puppe", False):
            return False
        if isinstance(w, Buggy):
            if not w.kaputt:
                w._zerstoeren(None)
            return True
        if isinstance(w, Bewohner):
            w.leben = 0.0
            w.sterben(None)
            return True
        if not isinstance(w, (Kaempfer, KampfGegner)):
            return False
        if (self.verwundete and getattr(w, "revive_an", False) and w.lebt
                and not getattr(w, "am_boden", False)):
            # Mit VERWUNDETE BOTS erst zu Boden - nochmal ENTF, und er ist tot.
            # So laesst sich das Bergen ausprobieren.
            w.leben = 0.0
            w.sterben(None)
            return True
        for _ in range(2):
            # Zweimal: mit AUFHELFEN liegt einer nach dem ersten Mal nur.
            if w.lebt:
                w.leben = 0.0
                w.sterben(None)
        return True

    def loeschen(self, w) -> None:
        w.lebt = False
        self.welt.wesen[:] = [x for x in self.welt.wesen if x is not w]
        self.welt.neue[:] = [x for x in self.welt.neue if x is not w]
        for nummer, k in list(self.kaempfer.items()):
            if k is w:
                self.kaempfer.pop(nummer, None)
        if w in self.fahrzeuge:
            self.fahrzeuge.remove(w)
        if w is self.boss:
            self.boss = None

    # ── Der Ziffernblock ───────────────────────────────────────────
    def taste(self, name: str) -> None:
        """Eine Taste des Ziffernblocks - gedrueckt oder angeklickt."""
        f = K.TESTMODUS
        if name == "0":
            self.zeit_stopp = not self.zeit_stopp
            self.melde("ZEIT STEHT" if self.zeit_stopp else "ZEIT LÄUFT")
        elif name == ".":
            self.zeit_stopp = True
            self._einzel = f["einzelschritt"]
            self.melde("EIN SCHRITT")
        elif name in ("+", "-"):
            n = len(f["zeitfaktoren"])
            self.faktor_nr = max(0, min(n - 1, self.faktor_nr + (1 if name == "+" else -1)))
            self.melde("ZEIT x%g" % self.zeitfaktor)
        elif name == "/":
            self.ki_stopp = not self.ki_stopp
            self.melde("KI STEHT" if self.ki_stopp else "KI LÄUFT")
        elif name == "*":
            self.alles_weg()
        elif name in ("7", "9"):
            schritt = 1 if name == "9" else -1
            if self.beobachter:
                g = self._geist
                g.ebene = max(0, min(len(self.welt.ebenen) - 1, g.ebene + schritt))
                self.melde("EBENE %d" % g.ebene)
            else:
                self._rad += schritt
        elif name == "8":
            self.info = (self.info + 1) % len(INFO_STUFEN)
            self.melde("INFO: %s" % INFO_STUFEN[self.info])
        elif name == "4":
            self.spawner_offen = not self.spawner_offen
            self.menue_offen = False
        elif name == "5":
            self.spawnen(self._zuletzt or self.eintraege[self._sp_nr])
        elif name == "6":
            stufen = [s for _n, s in GOTT]
            i = stufen.index(self.gott) if self.gott in stufen else 0
            self.gott = stufen[(i + 1) % len(stufen)]
            self.melde("GOTT: %s" % self.gott_name())
        elif name == "1":
            self._schnell_figur("BOT")
        elif name == "2":
            self._schnell_figur("SPIELER, STEHT")
        elif name == "3":
            if not self.beobachter:
                self.beobachten()
            else:
                w = self.am_zeiger()
                letzte = self.__dict__.get("_letzte_figur")
                if isinstance(w, Kaempfer):
                    self.uebernehmen(w)
                else:
                    # Ein neues ICH am Zeiger (seit 0.34.196; vorher holte Taste 3
                    # die Figur von eben zurueck, wo sie stand). Im Team der
                    # Figur von eben (seit 0.34.164, gemeldet: "vom roten Team
                    # auf das Standardteam zurueckgesetzt").
                    team = self.__dict__.get("_ich_team")
                    if team is None and letzte is not None:
                        team = letzte.team
                    neu = self.spawnen(self._eintrag("SPIELER, ICH"))
                    if team is not None and neu and neu[0].team != team:
                        self._figur_einstellen(neu[0], team, neu[0].max_leben / K.SPIELER["leben"])
        elif name == "num_auf":
            self._num_auf = not self._num_auf
        elif name == "num":
            # Die NumLock-Taste selbst schaltet nur NumLock; angeklickt
            # oeffnet das Feld das Testmenue (wie Esc).
            self.menue_offen = not self.menue_offen
            self.spawner_offen = False
        elif name == "enter":
            w = self.am_zeiger()
            if w is not None:
                name_w = getattr(w, "name", None) or getattr(w, "art", type(w).__name__).upper()
                if self.entf_toetet and self.toeten(w):
                    self.melde("GETÖTET: %s" % name_w)
                else:
                    self.loeschen(w)
                    self.melde("GELÖSCHT: %s" % name_w)

    def _eintrag(self, name: str):
        for e in self.eintraege:
            if e.name == name:
                return e
        return self.eintraege[0]

    def _schnell_figur(self, name: str) -> None:
        """1 und 2: eine einzelne Figur, mit den Einstellungen aus dem
        Spawner, aber immer nur eine."""
        e = self._eintrag(name)
        w = self.werte(e)
        p = self._stelle(self._zeiger_welt, self.blick, 12.0, 0.0, random.Random())
        e.setzen(self, p, self.blick, w)
        self.melde("1 x %s (%s)" % (name, _team_text(w.get("team", 0))))

    def gott_name(self) -> str:
        for name, stufe in GOTT:
            if stufe == self.gott:
                return name
        return "+".join(sorted(self.gott)).upper() or "AUS"

    def _tastentext(self, name: str) -> tuple:
        """(Aufschrift, an?) einer Taste des Ziffernblocks."""
        if name == "0":
            return ("ZEIT STEHT" if self.zeit_stopp else "ZEIT LÄUFT"), self.zeit_stopp
        if name == "/":
            return ("KI AUS" if self.ki_stopp else "KI AN"), self.ki_stopp
        if name == "8":
            return ("DENKT" if self.info == 2 else "INFO"), bool(self.info)
        if name == "6":
            return "GOTT", bool(self.gott)
        if name == "4":
            return "SPAWN", self.spawner_offen
        if name == "num":
            return "MENÜ", self.menue_offen
        if name == "3":
            return ("BEOB." if not self.beobachter else "ICH"), not self.beobachter
        if name == "num_auf":
            return "NUM", self._num_auf
        # Hoechstens sechs Zeichen: mehr passt nicht auf eine Taste.
        return {"*": "LEEREN", "-": "ZEIT-", "+": "ZEIT+",
                "7": "EBENE-", "9": "EBENE+", "5": "WIEDER", "1": "BOT",
                "2": "PUPPE", "enter": "TÖTEN" if self.entf_toetet else "ENTF",
                ".": "EINZEL"}.get(name, ""), False

    @property
    def numpad_klein(self) -> bool:
        """Auf Touch mit einer Figur: der Ziffernblock ist zu, bis man NUM
        antippt (seit 0.34.63). Er laege sonst unter den Knoepfen fuer
        Dash, E und Zielen."""
        return (plattform.touch_an() and not self.beobachter
                and not self._num_auf)

    def tasten_flaechen(self) -> list:
        """(Name, Rechteck) je Taste, am rechten Bildrand. Auf Touch mit einer
        Figur dazu die Taste NUM oben ("num_auf"), die ihn auf- und zuklappt."""
        raus = []
        if plattform.touch_an() and not self.beobachter:
            raus.append(("num_auf", pygame.Rect(K.TESTMODUS["touch_num"])))
            if self.numpad_klein:
                return raus
        b, h, l = 44, 22, 2
        x0 = K.GAME_W - 4 * b - 3 * l - 4
        y0 = 104
        for name, sp, ze, br, ho, _a in TASTEN:
            raus.append((name, pygame.Rect(x0 + sp * (b + l), y0 + ze * (h + l),
                                           br * b + (br - 1) * l, ho * h + (ho - 1) * l)))
        return raus

    # ── Touch (seit 0.34.63) ───────────────────────────────────────
    def touch_tippen(self, punkt) -> bool:
        """Ein Finger (touch.py), im Spiel wie in Spawner und Testmenue: auf
        einer Taste des Ziffernblocks gehoert er ihr, nicht dem Stick
        darunter. Die Maus, die iOS aus demselben Finger macht, laesst
        `ereignis` dort liegen - GRUND: sonst kaeme jeder Tipp zweimal an,
        und je nach Reihenfolge ginge der Spawner auf und gleich wieder zu.

        In ANSICHT WIE RUNDE (seit 0.34.88) gibt es keinen Ziffernblock -
        dann nimmt auch keine unsichtbare Taste den Finger weg."""
        if self.wie_runde:
            return False
        for name, r in self.tasten_flaechen():
            if r.collidepoint(punkt):
                self.taste(name)
                return True
        return False

    def touch_knoepfe(self):
        """Welche Touch-Knoepfe gelten: der Beobachter braucht nur Pause
        (das Testmenue) und die oberen Ebenen; mit offenem Ziffernblock
        auch eine Figur nur Pause - die anderen lagen unter den Tasten."""
        if self.beobachter:
            return ("pause", "ebenen")
        if self._num_auf:
            return ("pause",)
        return None

    def _touch_schritt(self, ev, pos, r) -> int:
        """Vor oder zurueck beim Antippen einer Einstellung: ohne rechte
        Maustaste zaehlt auf Touch das linke Drittel als zurueck."""
        if ev.button != 1:
            return -1
        if plattform.touch_an() and pos[0] < r.x + r.width * K.TESTMODUS["touch_zurueck"]:
            return -1
        return 1

    # ── Ereignisse ─────────────────────────────────────────────────
    def ereignis(self, ev) -> None:
        if ev.type == pygame.KEYDOWN:
            name = numpad_name(ev)
            if name is not None:
                self.taste(name)
                return
            if ev.key == pygame.K_F2 and self.menue is None:
                self.wie_runde = not self.wie_runde
                self.melde("ANSICHT WIE RUNDE" if self.wie_runde else "ANSICHT TESTMODUS")
                return
            if ev.key in self.app.opt.codes("pause") and self.menue is None:
                if self.spawner_offen:
                    self.spawner_offen = False
                else:
                    self.menue_offen = not self.menue_offen
                return
            if self.spawner_offen:
                self._spawner_taste(ev)
                return
            if self.menue_offen:
                self._menue_taste_tm(ev)
                return
        if ev.type == pygame.MOUSEBUTTONDOWN and ev.button in (1, 3):
            pos = self.app.zu_spiel(ev.pos)
            # Aus einem Finger gemacht? Den Tipp auf den Ziffernblock hat der
            # Finger schon (touch_tippen).
            aus_finger = getattr(ev, "touch", False) and self.app.touch is not None
            # In ANSICHT WIE RUNDE ist der Ziffernblock weg - auch fuer die Maus.
            for name, r in ([] if self.wie_runde else self.tasten_flaechen()):
                if r.collidepoint(pos):
                    if ev.button == 1 and not aus_finger:
                        self.taste(name)
                    self._feuer_sperre = True     # der Klick ist kein Schuss
                    return
            if self.spawner_offen:
                self._spawner_maus(ev, pos)
                return
            if self.menue_offen:
                self._menue_maus_tm(ev, pos)
                return
        if self.spawner_offen and ev.type == pygame.MOUSEWHEEL and ev.y:
            # Blaettern in der Liste - am Rechner mit dem Rad, auf Touch mit
            # zwei Fingern (seit 0.34.63).
            self._sp_nr = (self._sp_nr - (1 if ev.y > 0 else -1)) % len(self.eintraege)
            self._sp_fokus = "liste"
            return
        if self._tm_offen and ev.type in (pygame.MOUSEWHEEL, pygame.MOUSEBUTTONDOWN):
            return
        super().ereignis(ev)

    # ── Spawner: Bedienung ─────────────────────────────────────────
    SPAWNER = pygame.Rect(6, 96, 300, 258)

    def _spawner_zeilen(self) -> list:
        """("kopf", Gruppe) oder ("eintrag", Nummer), in Menuereihenfolge."""
        raus, gruppe = [], None
        for i, e in enumerate(self.eintraege):
            if e.gruppe != gruppe:
                gruppe = e.gruppe
                raus.append(("kopf", gruppe))
            raus.append(("eintrag", i))
        return raus

    def _spawner_taste(self, ev) -> None:
        e = self.eintraege[self._sp_nr]
        hoch = ev.key in (pygame.K_UP, pygame.K_w)
        runter = ev.key in (pygame.K_DOWN, pygame.K_s)
        links = ev.key in (pygame.K_LEFT, pygame.K_a)
        rechts = ev.key in (pygame.K_RIGHT, pygame.K_d)
        if ev.key == pygame.K_TAB:
            self._sp_fokus = "optionen" if (self._sp_fokus == "liste" and e.optionen) else "liste"
            self._sp_opt = 0
        elif ev.key in (pygame.K_RETURN, pygame.K_SPACE):
            self.spawnen(e)
        elif self._sp_fokus == "liste":
            if hoch or runter:
                self._sp_nr = (self._sp_nr + (1 if runter else -1)) % len(self.eintraege)
            elif rechts and e.optionen:
                self._sp_fokus = "optionen"
                self._sp_opt = 0
        else:
            if not e.optionen:
                self._sp_fokus = "liste"
            elif hoch or runter:
                self._sp_opt = (self._sp_opt + (1 if runter else -1)) % len(e.optionen)
            elif links or rechts:
                self.wert_verstellen(e, e.optionen[self._sp_opt], 1 if rechts else -1)

    def _spawner_flaechen(self) -> tuple:
        """(Zeilen der Liste als (Nummer, Rechteck), Optionen als
        (Schluessel, Rechteck))."""
        r = self.SPAWNER
        zeilen = self._spawner_zeilen()
        sichtbar = (r.height - 40) // 10
        wo = next((i for i, z in enumerate(zeilen) if z == ("eintrag", self._sp_nr)), 0)
        anfang = max(0, min(len(zeilen) - sichtbar, wo - sichtbar // 2))
        liste = []
        for j, z in enumerate(zeilen[anfang:anfang + sichtbar]):
            liste.append((z, pygame.Rect(r.x + 6, r.y + 22 + j * 10, 146, 10)))
        e = self.eintraege[self._sp_nr]
        optionen = [(o, pygame.Rect(r.x + 158, r.y + 34 + i * 12, 136, 11))
                    for i, o in enumerate(e.optionen)]
        return liste, optionen

    def _spawner_maus(self, ev, pos) -> None:
        r = self.SPAWNER
        if not r.collidepoint(pos):
            if ev.button == 1:
                # Ein Klick in die Welt: dort spawnen.
                welt = self.kamera.zu_welt(pos)
                self._zeiger_welt = pygame.Vector2(welt)
                self.spawnen(pos=welt)
                self._feuer_sperre = True
            return
        liste, optionen = self._spawner_flaechen()
        for z, rr in liste:
            if rr.collidepoint(pos) and z[0] == "eintrag":
                self._sp_nr = z[1]
                self._sp_fokus = "liste"
                return
        e = self.eintraege[self._sp_nr]
        for i, (o, rr) in enumerate(optionen):
            if rr.collidepoint(pos):
                self._sp_fokus = "optionen"
                self._sp_opt = i
                self.wert_verstellen(e, o, self._touch_schritt(ev, pos, rr))
                return

    # ── Testmenue ──────────────────────────────────────────────────
    # Hoch genug fuer alle Zeilen (seit 0.34.32 geprueft: mit den Zeilen aus
    # 0.34.29 lief das Menue unten aus seinem Kasten).
    # Hoeher und weiter oben (seit 0.34.56): mit BOTS FLIEHEN IN PANIK passten
    # 27 Zeilen nicht mehr, und der Hilfetext unten lag auf der letzten.
    # Seit 0.34.58 oben hoeher und unten laenger: mit BOTS UEBERMUETIG und
    # BILDRATE stand die letzte Zeile sonst auf dem Rahmen.
    # Seit 0.34.171 breiter und in Bereiche gegliedert (gemeldet: "das Menue im
    # Testmodus ist cramped und ueberladen"): links die Bereiche, rechts nur die
    # Zeilen des gewaehlten, mit Luft dazwischen.
    MENUE = pygame.Rect(92, 12, 456, 336)
    MENUE_BEREICHE = (
        ("SPIEL", ("karte", "match", "match_bots", "neu", "respawn", "wieder", "heilen", "einstellungen", "hauptmenue")),
        ("ZEIT / ANSICHT", ("zeit", "faktor", "lauftempo", "flug", "ganze_karte", "info", "sauber", "runde", "karte_alles",
                            "nebel", "fernglas", "wasser", "ruecken", "laden", "coins", "kino", "freunde", "funk", "marken", "bildrate", "opengl", "blend", "ruckeln")),
        ("GOTT", ("gott:",)),
        ("KI DER BOTS", ("ki", "ki_daten", "erzwingen", "innen", "verwundete", "sprint", "denktakt", "fliehen",
                         "uebermut", "vielfalt", "panzerjaeger", "vorstoss", "armee_modus")),
        ("WELT", ("wellen", "beute", "munition", "nachschub", "entf", "kante", "anzuenden", "evak", "mk", "kv", "bz",
                  "uf")),
        ("FRONT", ("front", "front_punkte")),
    )
    MENUE_ZEILE = 16              # Hoehe einer Zeile (vorher 8 bis 11 - alles in einer Spalte)

    def _menue_bereich_von(self, schluessel: str) -> int:
        for i, (_name, schluessel_liste) in enumerate(self.MENUE_BEREICHE):
            for s in schluessel_liste:
                if schluessel == s or (s.endswith(":") and schluessel.startswith(s)):
                    return i
        return len(self.MENUE_BEREICHE)          # SONST: was keinem Bereich zugeordnet ist

    def _menue_spannen(self, zeilen=None) -> list:
        """(Name, erste Zeile, hinter der letzten) je Bereich, der Zeilen hat."""
        zeilen = self._menue_zeilen() if zeilen is None else zeilen
        namen = [n for n, _s in self.MENUE_BEREICHE] + ["SONST"]
        raus = []
        for i, z in enumerate(zeilen):
            b = self._menue_bereich_von(z[0])
            if raus and raus[-1][3] == b:
                raus[-1][2] = i + 1
            else:
                raus.append([namen[b], i, i + 1, b])
        return [(n, a, e) for n, a, e, _b in raus]

    def _menue_aktive_spanne(self, zeilen=None):
        spannen = self._menue_spannen(zeilen)
        for nr, (n, a, e) in enumerate(spannen):
            if a <= self._tm_zeile < e:
                return nr, spannen
        return 0, spannen

    def _menue_reiter(self) -> list:
        """Die Flaechen der Bereiche links (zum Anklicken)."""
        r = self.MENUE
        return [pygame.Rect(r.x + 8, r.y + 30 + i * 22, 112, 18)
                for i in range(len(self._menue_spannen()))]

    # ---- Die Front (seit 0.34.131, front.py) ----------------------------------
    def _front_plan_holen(self):
        """Der Plan der Karte - oder ein leerer, in den der Spawner Punkte
        und Basen setzt (Karten ohne Front)."""
        plan = self.schlachtplan
        if plan is None:
            from .front import Schlachtplan
            plan = Schlachtplan()
            self.welt._schlachtplan = plan
        return plan

    def _an_netz(self, plan, pos) -> int:
        """Ein neuer Knoten des Wegenetzes an `pos`, verbunden mit den zwei naechsten."""
        i = len(plan.knoten)
        plan.knoten.append(pygame.Vector2(pos))
        plan.kanten[i] = []
        for j in sorted(range(i), key=lambda j: plan.knoten[j].distance_squared_to(pos))[:2]:
            plan._verbinden(i, j)
        return i

    def eroberungspunkt_setzen(self, pos, werte) -> None:
        from .front import Punkt
        plan = self._front_plan_holen()
        team = int(werte.get("team", -1))
        p = Punkt(len(plan.punkte), pygame.Vector2(pos), "PUNKT %d" % (len(plan.punkte) + 1))
        p.buchstabe = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"[p.nr % 26]
        p.besitzer = team if team in (0, 1) else -1
        p.stand = {0: -1.0, 1: 1.0}.get(team, 0.0)
        p.knoten = self._an_netz(plan, p.pos)
        plan.punkte.append(p)
        self.front_test = True
        self.front_zustand()
        self.melde("PUNKT %s (%s)" % (p.buchstabe, _team_text(team)))

    def startbasis_setzen(self, pos, werte) -> None:
        from .front import Basis
        plan = self._front_plan_holen()
        team = int(werte.get("team", 0))
        team = team if team in (0, 1) else 0
        b = Basis(len(plan.basen), team, pygame.Vector2(pos), "BASIS %d" % (len(plan.basen) + 1), [])
        b.knoten = self._an_netz(plan, b.pos)
        plan.basen.append(b)
        self.welt.__dict__.pop("_schlacht_punkte", None)
        self.front_test = True
        self.front_zustand()
        self.melde("STARTBASIS %s" % _team_text(team))

    def _ruecken_probe_setzen(self, stufe=None) -> None:
        """Stellt art_figuren.PROBE und laesst die Bilder neu zeichnen, wenn
        sich etwas aendert (sie liegen sonst fertig im Speicher)."""
        stufe = self.ruecken_probe if stufe is None else stufe
        neu = {"gemerkt": stufe == 1, "ghillie_alle": stufe == 2}
        if neu != figuren.PROBE:
            figuren.PROBE.update(neu)
            self.app.bilder.vergessen()

    def _laden_probe_an(self, k) -> None:
        """Leuchtspur und Kapsellack der Stufe an einen Kaempfer (seit 0.34.224)."""
        _text, spur, lack = LADEN_PROBEN[self.laden_probe]
        laden.zier_setzen(k, (spur, lack, "", "") if spur or lack else
                          (self.meine_zier() if k is self.ich else ("", "", "", "")))

    def verlassen(self) -> None:
        # Ausserhalb des Testmodus zeichnet jede Figur wie im Spiel.
        self._ruecken_probe_setzen(0)
        self._fernsicht = None          # die Karte im Kleinen, einige zehn MB
        super().verlassen()

    def wasser_setzen(self, pos, ebene: int, werte, kachel: int) -> None:
        """Ein runder Wasserfleck; Wege und Fahrwege werden neu gerechnet."""
        e = self.welt.ebene(ebene)
        rad = int(werte.get("radius", 4))
        cx, cy = int(pos.x // K.TILE), int(pos.y // K.TILE)
        for ty in range(cy - rad, cy + rad + 1):
            for tx in range(cx - rad, cx + rad + 1):
                if (tx - cx) ** 2 + (ty - cy) ** 2 <= rad * rad and 0 < tx < e.breite - 1 \
                        and 0 < ty < e.hoehe - 1 and not K.KACHELN[e.kachel(tx, ty)]["fest"] \
                        and e.kachel(tx, ty) != K.LEER:
                    self.__dict__.setdefault("_wasser_alt", []).append((ebene, tx, ty, e.kachel(tx, ty)))
                    e.setzen(tx, ty, kachel)
        self._wege_neu(ebene)
        self.melde("WASSER %s" % ("TIEF" if kachel == K.WASSER_TIEF else "SEICHT"))

    def funkmast_setzen(self, pos, w: dict):
        """Ein Funkmast wie in STURMLANDUNG (Seite aus den Einstellungen)."""
        from .sturmlandung import Funkmast
        team = int(w.get("team", 1)) if str(w.get("team", 1)).lstrip("-").isdigit() else 1
        team = team if team in (0, 1) else 1
        m = Funkmast(pygame.Vector2(pos), team, "team%d" % team)
        self.welt.dazu(m)
        return m

    def angriffstrupp_setzen(self, pos, w: dict) -> list:
        """Ein Angriffstrupp wie in STELLUNG: fuenf GOAP-Soldaten der Seite um
        `pos`, die nicht wiederkommen (verstaerkung)."""
        team = int(w.get("team", 1)) if str(w.get("team", 1)).lstrip("-").isdigit() else 1
        team = team if team in (0, 1) else 1
        raus = []
        for i in range(5):
            k = self._bot_dazu(team, "goap")
            k.verstaerkung = True
            k.darf_fahren = False
            stelle = pygame.Vector2(pos) + pygame.Vector2(26 * (i % 3) - 26, 26 * (i // 3))
            if not self.welt.frei(stelle, 9.0, 0):
                stelle = pygame.Vector2(pos)
            k.pos.update(stelle)
            k.vorher.update(stelle)
            raus.append(k)
        return raus

    def feindlandung_setzen(self, pos, w: dict) -> dict:
        """Eine Landung wie in STELLUNG (seit 0.34.185): `vorwarnung` Sekunden
        markiert (Boden, Karte, Pfeil am Rand), dann schlaegt ein Trupp der
        Seite in Kapseln ein - so viele wie ANZAHL, hoechstens 8."""
        from .stellung import TRUPP
        team = int(w.get("team", 1)) if str(w.get("team", 1)).lstrip("-").isdigit() else 1
        team = team if team in (0, 1) else 1
        try:
            n = max(1, min(8, int(w.get("anzahl", 4))))
        except (TypeError, ValueError):
            n = 4
        return self.landung_ankuendigen(pygame.Vector2(pos), TRUPP, n, "TESTLANDUNG", team)

    def kisten_anzuenden(self, mitte, weite: float = 420.0) -> int:
        """Holzkisten um `mitte` so heiss machen, dass sie im naechsten
        Schritt Feuer fangen (zerstoerung.brand_schritt) - dieselbe Regel wie
        im Spiel, nur ohne Flammenwerfer. Gibt die Zahl zurueck."""
        T = K.TILE
        e = self.welt.ebene(0)
        zahl = 0
        for ty in range(int((mitte.y - weite) // T), int((mitte.y + weite) // T) + 1):
            for tx in range(int((mitte.x - weite) // T), int((mitte.x + weite) // T) + 1):
                if e.kachel(tx, ty) != K.HOLZKISTE or (0, tx, ty) in self.welt.brennt:
                    continue
                self.welt.brennt[(0, tx, ty)] = [K.ZERSTOERUNG["brand"]["zuenden"] + 0.5, -1.0, self.welt.zeit]
                zahl += 1
        return zahl

    def reihe_setzen(self, pos, ebene: int, kachel: int) -> None:
        """Fuenf Kacheln senkrecht untereinander, wo frei ist (seit 0.34.170).
        Ueber Welt.kachel_aendern: Wege und Karte bleiben aktuell, und KARTE
        HEILEN nimmt sie wieder weg."""
        e = self.welt.ebene(ebene)
        cx, cy = int(pos.x // K.TILE), int(pos.y // K.TILE)
        for ty in range(cy - 2, cy + 3):
            if 0 < cx < e.breite - 1 and 0 < ty < e.hoehe - 1 and e.begehbar(cx, ty):
                self.welt.kachel_aendern(ebene, cx, ty, kachel)
        self.melde("REIHE: %s" % K.KACHELN[kachel]["name"].upper())

    def _wege_neu(self, ebene: int) -> None:
        """Nach geaenderten Kacheln: Wegenetze und Kartenbild neu."""
        self.welt.__dict__.pop("_wege", None)
        self.welt.__dict__.pop("_fahrwege", None)
        from . import kartenbild
        kartenbild._gross.pop(id(self.welt.ebene(ebene)), None)
        kartenbild._klein.clear()

    def front_punkte_verteilen(self) -> None:
        """Alle Punkte reihum: alle ROT, alle BLAU, alle frei, geteilt (West ROT)."""
        punkte = self.front_punkte()
        if not punkte:
            self.melde("KEINE PUNKTE")
            return
        self._verteilt = (self.__dict__.get("_verteilt", -1) + 1) % 4
        mitte = self.welt.ebene(0).pixel_breite / 2.0
        for p in punkte:
            team = (0, 1, -1, 0 if p.pos.x < mitte else 1)[self._verteilt]
            p.besitzer = team
            p.stand = {0: -1.0, 1: 1.0}.get(team, 0.0)
        self.melde(("ALLE ROT", "ALLE BLAU", "ALLE FREI", "GETEILT: WESTEN ROT")[self._verteilt])

    def _front_info(self, ziel) -> None:
        """INFO der Front: je Gruppe der Weg (gestrichelt), Linien vom
        Anfuehrer zu den Plaetzen, darueber Formation und Ziel."""
        kam = self.kamera
        for g in self.__dict__.get("_gruppen", ()):
            leute = g.lebende()
            if not leute:
                continue
            f = leute[0]
            farbe = K.TEAMS["kombi"][g.team]["hud"] if g.team in (0, 1) else K.C_CREAM
            vorher = kam.zu_bild(f.pos)
            for q in g.weg[g.schritt:]:
                b_ = kam.zu_bild(q)
                pygame.draw.line(ziel, farbe, (int(vorher.x), int(vorher.y)), (int(b_.x), int(b_.y)), 1)
                pygame.draw.circle(ziel, farbe, (int(b_.x), int(b_.y)), 2)
                vorher = b_
            for m in leute[1:]:
                platz = self.form_platz(g, leute, m, f)
                a_, b_ = kam.zu_bild(m.pos), kam.zu_bild(platz)
                pygame.draw.line(ziel, K.C_MUTED, (int(a_.x), int(a_.y)), (int(b_.x), int(b_.y)), 1)
            ort, _kn = self._ziel_ort(g.ziel)
            name = ""
            if g.ziel[0] == "punkt" and 0 <= g.ziel[1] < len(self.front_punkte()):
                pk = self.front_punkte()[g.ziel[1]]
                name = "%s %s" % (pk.buchstabe, pk.name)
            elif g.ziel[0] == "basis":
                name = "BASIS"
            zustand = "HÄLT" if g.am_ziel else ("SAMMELT" if self.welt.zeit < g.sammeln_bis else "GEHT")
            p_ = kam.zu_bild(f.pos)
            SCHRIFT.zeichnen(ziel, "G%d %s %s > %s" % (g.nr, g.form.upper(), zustand, name),
                             int(p_.x), int(p_.y) - 28, farbe, 1, ausrichtung="mitte")

    def _menue_zeilen(self) -> list:
        """(Schluessel, Beschriftung, Wert) - was im Testmenue steht."""
        karte = self._karten()[self._karte_nr()]
        raus = [
            ("karte", "KARTE (ENTER LÄDT)", (karte or "testkarte").upper()),
            # Seit 0.34.212: ein Match zum Zuschauen (PFEILE: Spielart, ENTER: starten).
            ("match", "MATCH (ENTER STARTET)", self._match_text()),
            ("match_bots", "BOTS IM MATCH", "%d%s" % (self.match_bots, "" if self.match else " (BEIM START)")),
            ("neu", "NEU LADEN", ""),
            # Seit 0.34.129: wie RESPAWN im Escape-Menue einer Runde, fuer die
            # gesteuerte Figur (am Boden: R halten gibt auf).
            ("respawn", "RESPAWN (GESTEUERTE FIGUR)", "" if not self.beobachter else "ERST FIGUR STEUERN"),
            ("zeit", "ZEIT", "STEHT" if self.zeit_stopp else "LÄUFT"),
            ("faktor", "ZEITFAKTOR", "x%g" % self.zeitfaktor),
            ("ki", "KI", "STOP" if self.ki_stopp else "AN"),
            ("flug", "FLUGTEMPO", "%d PX/S" % K.TESTMODUS["flug"][self.flug_nr % len(K.TESTMODUS["flug"])]),
            # Seit 0.34.265 (fernsicht.py): so weit hinaus wie das Mausrad ganz am Ende.
            ("ganze_karte", "GANZE KARTE ZEIGEN (MAUSRAD)",
             "ENTER" if self.fern_erlaubt() else "NUR OHNE NEBEL"),
            # Die Lobby-Regel LAUFTEMPO (seit 0.34.221) zum Ausprobieren.
            ("lauftempo", "LAUFTEMPO (FIGUREN)", "%d %%" % round(getattr(self, "lauf_faktor", 1.0) * 100)),
            ("info", "INFO (TASTE 8)", INFO_STUFEN[self.info]),
            ("ki_daten", "KI-DATEN NEU LADEN (WESEN/)", ""),
            ("erzwingen", "ZIEL ERZWINGEN (GEDANKEN)", self._erzwungen_text()),
            ("innen", "INNENLEBEN (ENTER: AM GEZEIGTEN)",
             self.INNEN_WAHL[self._innen_nr % len(self.INNEN_WAHL)][1]),
        ]
        for schluessel, name, _hilfe in GOTT_ARTEN:
            raus.append(("gott:" + schluessel, "GOTT: " + name,
                         "AN" if schluessel in self.gott else "AUS"))
        raus += [
            ("wieder", "WIEDEREINSTIEG (EIGENE FIGUR)", "AN" if self.wiedereinstieg else "AUS"),
            # Seit 0.34.170: was zerstoert (oder gesetzt) wurde, wieder wie auf der Karte.
            ("heilen", "KARTE HEILEN (ZERSTÖRTES ZURÜCK)", "%d KACHELN" % len(self.welt.kachel_log)),
            # Seit 0.34.172: Holzkisten im Bild brennen sofort (das neue Brandbild).
            # Seit 0.34.174: der Auftrag aus EVAKUIERUNG um die Kamera.
            ("evak", "EVAKUIERUNG HIER (RELAIS, RUF, LANDUNG)",
             self.evak_text()[:22] if self.__dict__.get("ev_test") else "AUS"),
            # Seit 0.34.175: der Mech aus MECHKOENIG (Abwurf, Punkte je Sekunde).
            ("mk", "MECHKÖNIG HIER", self.mk_text()[11:30] if self.__dict__.get("mk_test") else "AUS"),
            # Seit 0.34.176: der Trosswagen aus KONVOI (ROT schiebt, BLAU blockt).
            ("kv", "KONVOI HIER", ("%d %%" % int(100 * self.kv_anteil())) if self.__dict__.get("kv_test") else "AUS"),
            # Seit 0.34.177: BEUTEZUG - ein erlegter Boss bringt dem Team des Schuetzen einen Mech.
            ("bz", "BEUTEZUG: BOSS BRINGT MECH", "AN" if self.__dict__.get("bz_test") else "AUS"),
            # Seit 0.34.195: die Kolonne aus UEBERFALL auf die Probe stellen
            # (PFEILE: was, ENTER: ausloesen) - gesetzt wird sie im Spawner.
            ("uf", "KOLONNE (ENTER): " + self._uf_test_art()[1], self._uf_test_text()),
            ("anzuenden", "HOLZKISTEN IM BILD ANZÜNDEN", "%d BRENNEN" % sum(
                len(getattr(e_, "glut", {}) or {}) for e_ in self.welt.ebenen)),
            ("wellen", "ZOMBIEWELLEN", "AN" if self.wellen_an else "AUS"),
            ("beute", "BEUTE NACHLEGEN", "AN" if self.beute_an else "AUS"),
            # Seit 0.34.157: Munition unendlich (dann keine Munitionskisten)
            # oder knapp mit 1 bis 9 Magazinen je Waffe (Regel MAGAZINE).
            ("munition", "MUNITION",
             "KNAPP: %d MAGAZINE" % self.magazine if self.knapp else "UNENDLICH - KEINE MUNITIONSKISTEN"),
            # Seit 0.34.161: der Modus aller Armeen (armee.py) - PERFEKT
            # (GOAP ohne Gefuehle) oder MENSCH (mit Seele, seele.py).
            ("armee_modus", "ARMEEN: MODUS", self._armee_modus_text()),
            ("blend", "BEOBACHTER BLENDEN", "AN" if self.blend_beobachter else "AUS"),
            ("ruckeln", "BEOBACHTER RUCKELN", "AN" if self.ruckeln_beobachter else "AUS"),
            ("sauber", "SAUBERE ANSICHT (NUR AKTIONEN)", "AN" if self.sauber else "AUS"),
            ("runde", "ANSICHT WIE RUNDE (F2)", "AN" if self.wie_runde else "AUS"),
            ("karte_alles", "MINIKARTE ALLWISSEND", "AN" if self.karte_allwissend else "AUS"),
            ("nachschub", "NACHSCHUB AM KARTENRAND",
             "AN - BIS %d BOTS" % K.TESTMODUS["nachschub"]["hoechstens"]
             if self.rand_nachschub else "AUS"),
            ("entf", "ENTF-TASTE", "TÖTET" if self.entf_toetet else "LÖSCHT"),
            ("verwundete", "VERWUNDETE BOTS (LIEGEN, BERGEN)", "AN" if self.verwundete else "AUS"),
            ("sprint", "BOTS SPRINTEN", "AN" if self.bot_sprint else "AUS"),
            # Seit 0.34.208: in Not oefter denken, ruhig seltener, Weckreize.
            ("denktakt", "BOTS: DENKTAKT NACH LAGE (AB 30)", "AN" if self.denktakt_lage else "AUS - NUR NACH ZAHL"),
            ("fernglas", "FERNGLAS (MIT FIGUR)", "AN" if self.fernglas else "AUS"),
            ("nebel", "NEBEL (SICHTWEITE)", "AN" if self.nebel else "AUS - ALLES SICHTBAR"),
            # Seit 0.34.209: das Wasser in einem Stueck oder (zum Vergleich) in Kacheln.
            ("wasser", "WASSER", "OHNE KACHELN" if self.wasser_neu else "ALT - KACHELBILDER"),
            # Seit 0.34.210: was die Skins am Ruecken abgelegt haben.
            ("ruecken", "SKINS: RÜCKEN", RUECKEN_PROBEN[self.ruecken_probe]),
            # Seit 0.34.224: Leuchtspur und Kapsellack aus dem Demo-Shop an allen Figuren.
            ("laden", "SHOP-WARE AN ALLEN FIGUREN", LADEN_PROBEN[self.laden_probe][0]),
            # Seit 0.34.236: was die Runde bis hierher an Coins braechte.
            ("coins", "COINS DER RUNDE (NUR ANZEIGE)", "ENTER"),
            # Seit 0.34.225: alle Zwischensequenzen, und die Funkbilder mitten in der Welt.
            ("kino", "KINO: ALLE ZWISCHENSEQUENZEN", "ENTER"),
            # Seit 0.34.240: Freundesliste und Einladungen, mit Beispielfreunden.
            ("freunde", "FREUNDE UND EINLADUNGEN", "ENTER"),
            ("funk", "FUNKBILD ZEIGEN (ENTER: NÄCHSTES)", self._funk_probe_text()),
            # Seit 0.34.227 (komfort.py): wie die Zeichen fuers Team aussehen.
            ("marken", "ZEICHEN: ORT, GEGNER, FAHRZEUG", "ENTER"),
            ("fliehen", "BOTS FLIEHEN IN PANIK", "AN - WIE KAMPAGNE" if self.bot_fliehen else "AUS - WIE IN RUNDEN"),
            ("uebermut", "BOTS ÜBERMÜTIG", "AN - WIE KAMPAGNE" if self.bot_uebermut else "AUS - WIE IN RUNDEN"),
            ("vielfalt", "BOTS: VIELE WAFFEN", "AN - WIE IN RUNDEN" if self.bots_vielfalt else "AUS - DIE FÜNF"),
            ("panzerjaeger", "BOTS: PANZERJÄGER (BEI FAHRZEUGEN)",
             "AN - WIE IN RUNDEN" if self.panzerjaeger_an else "AUS"),
            ("vorstoss", "BOTS: VORSTOSS WIE IN SCHLACHT",
             "AN - MITTE, DANN FEINDBASIS" if self.vorstoss_an else "AUS"),
            ("front", "FRONT: PUNKTE, GRUPPEN, FORMATIONEN",
             ("AN - %d PUNKTE" % len(self.front_punkte())) if self.front_test
             else ("AUS" if self.schlachtplan is not None else "AUS - KARTE OHNE PUNKTE")),
            ("front_punkte", "FRONT: PUNKTE VERTEILEN (ENTER)", ""),
            # Seit 0.34.146: ein Wagen faellt ueber eine Kante eine Ebene tiefer.
            ("kante", "FAHRZEUG ÜBER DIE KANTE (ENTER)", self._kante_art().upper()),
            ("bildrate", "BILDRATE (KLÄNGE PRÜFEN)", self._bildrate_text()),
            # Alt und neu im selben Augenblick vergleichen (docs/GRAFIKKARTE.md).
            ("opengl", "OPENGL (GRAFIKKARTE ZEICHNET)", self._opengl_text()),
            ("einstellungen", "EINSTELLUNGEN", ""),
            ("hauptmenue", "ZUM HAUPTMENÜ", ""),
        ]
        # Nach Bereichen geordnet (seit 0.34.171), innerhalb wie bisher.
        raus.sort(key=lambda z: self._menue_bereich_von(z[0]))
        return raus

    def _karten(self) -> list:
        from . import world as welt_modul
        return [""] + list(welt_modul.karten_liste())

    def _karte_nr(self) -> int:
        karten = self._karten()
        wahl = getattr(self, "_karte_wahl", None)
        if wahl is None:
            wahl = self.karte if self.karte in karten else ""
        return karten.index(wahl) if wahl in karten else 0

    def zustand(self) -> dict:
        """Was ueber einen Kartenwechsel erhalten bleibt."""
        return dict(zeit_stopp=self.zeit_stopp, faktor_nr=self.faktor_nr,
                    ki_stopp=self.ki_stopp, gott=sorted(self.gott), info=self.info,
                    flug_nr=self.flug_nr, wiedereinstieg=self.wiedereinstieg,
                    wellen_an=self.wellen_an, beute_an=self.beute_an,
                    blend_beobachter=self.blend_beobachter,
                    ruckeln_beobachter=self.ruckeln_beobachter, sauber=self.sauber,
                    wie_runde=self.wie_runde, karte_allwissend=self.karte_allwissend,
                    rand_nachschub=self.rand_nachschub,
                    entf_toetet=self.entf_toetet, verwundete=self.verwundete,
                    bot_sprint=self.bot_sprint, denktakt_lage=self.denktakt_lage,
                    fernglas=self.fernglas, nebel=self.nebel, bot_fliehen=self.bot_fliehen,
                    wasser_neu=self.wasser_neu, ruecken_probe=self.ruecken_probe, laden_probe=self.laden_probe,
                    bot_uebermut=self.bot_uebermut, bildrate_nr=self.bildrate_nr,
                    bots_vielfalt=self.bots_vielfalt, panzerjaeger_an=self.panzerjaeger_an,
                    vorstoss_an=self.vorstoss_an, front_test=self.front_test,
                    sp_werte=self._sp_werte, sp_nr=self._sp_nr,
                    match=self.match, match_wahl=self._match_wahl, match_bots=self.match_bots)

    def _bildrate_text(self) -> str:
        wert = K.TESTMODUS["bildraten"][self.bildrate_nr]
        return "%d BILDER/S" % wert if wert else "WIE EINGESTELLT"

    def auf_grafikkarte(self) -> bool:
        """Nicht in der Fernsicht (fernsicht.py): sie merkt sich kleine Bilder
        der Karte und malt mit fester Zeit je Bild daran weiter - dafuer ist sie
        gebaut, und der Prozessor kommt damit aus."""
        return not self.fern_an() and super().auf_grafikkarte()

    def _opengl_text(self) -> str:
        if not self.app.opt["opengl"]:
            return "AUS"
        if getattr(self.app, "grafik", None) is None:
            return "AN - " + (self.app.grafik_grund or "GEHT HIER NICHT")
        return "AN" if not self.app.grafik_grund else "AN, DIESE ANSICHT NICHT"

    def bildrate_anwenden(self) -> None:
        """Die Bremse aus dem Testmenue an die Spielschleife geben - oder,
        auf WIE EINGESTELLT, die Grenze aus den Einstellungen zurueck."""
        wert = K.TESTMODUS["bildraten"][self.bildrate_nr]
        self.app.fps_grenze = wert or int(self.app.opt["bildrate"] or 0)

    # ---- UEBERFALL: die Kolonne (seit 0.34.195) ----------------------------------
    UF_TEST = (("falle", "SPRENGFALLE VOR DEM KOPF"), ("sperre", "STRASSE VOR DEM KOPF SPERREN"),
               ("fuehrer", "FÜHRER AUSSCHALTEN"), ("ziel", "EIN ZIEL ANSCHLAGEN"),
               ("fahrer", "FAHRER EINES ZIELS AUSSCHALTEN"), ("weg", "KOLONNE ENTFERNEN"))

    def _uf_test_art(self) -> tuple:
        return self.UF_TEST[self.__dict__.get("_uf_test_nr", 0) % len(self.UF_TEST)]

    def _uf_test_text(self) -> str:
        kol = self.__dict__.get("uf_test_kolonne")
        if kol is None:
            return "KEINE - SPAWNER: NACHSCHUB"
        return "%s, %d PX/S" % (kol.form_text(), int(kol.tempo))

    def kolonne_setzen(self, pos, w: dict):
        """Eine Kolonne wie in UEBERFALL (seit 0.34.195): die Route geht vom
        Zeiger aus in RICHTUNG, so weit es geht (Wegenetz), am Ende ein Depot.
        KLEIN: Krad, Trupp, Panzerwagen, Munitionstross, Trupp; GANZ: die
        Aufstellung aus K.KOLONNE. Eine alte Testkolonne geht."""
        from .armee import route_suchen
        from .kolonne import Kolonne
        self.kolonne_pruefen("weg")
        team = int(w.get("team", 1)) if str(w.get("team", 1)).lstrip("-").isdigit() else 1
        team = team if team in (0, 1) else 1
        start = pygame.Vector2(pos)
        richtung = pygame.Vector2(1, 0).rotate(float(w.get("winkel", 0) or 0))
        e = self.welt.ebene(0)
        weite = K.KOLONNE["test_weite"]
        ende = start + richtung * weite
        ende.x = max(K.TILE * 2.0, min(e.pixel_breite - K.TILE * 2.0, ende.x))
        ende.y = max(K.TILE * 2.0, min(e.pixel_hoehe - K.TILE * 2.0, ende.y))
        netz = self.welt.fahrwege
        a = netz.naechste_frei(0, start) or start
        b = netz.naechste_frei(0, ende) or ende
        route = route_suchen(self.welt, 0, pygame.Vector2(a), pygame.Vector2(b))
        if len(route) < 2 or sum(route[i].distance_to(route[i + 1]) for i in range(len(route) - 1)) < 600.0:
            self.melde("KOLONNE: HIER IST KEIN WEG (ZU KURZ)")
            return None
        depot = pygame.Rect(int(route[-1].x) - 4 * K.TILE, int(route[-1].y) - 4 * K.TILE, 8 * K.TILE, 8 * K.TILE)
        kol = Kolonne(self, team, route, [], depot, random.Random(self._bot_rnd.random()))
        aufstellung = K.KOLONNE["test_klein"] if w.get("umfang", "klein") == "klein" else K.KOLONNE["aufstellung"]
        kol.aufstellen(aufstellung, K.KOLONNE["trupp"], {art: name for art, name in K.UEBERFALL["ziele"]})
        self.uf_test_kolonne = kol
        self.welt.explosion_log = []
        self.melde("KOLONNE: %d GLIEDER, %d PX ROUTE" % (len(kol.glieder), int(kol.weg.laenge)))
        return kol

    def kolonne_pruefen(self, art: str) -> str:
        """Die Ausloeser der Menuezeile KOLONNE (seit 0.34.195)."""
        kol = self.__dict__.get("uf_test_kolonne")
        if kol is None:
            return "KEINE KOLONNE - SPAWNER: NACHSCHUB > ÜBERFALL: KOLONNE"
        if art == "weg":
            for gl in kol.glieder:
                for m in gl.leute():
                    self._bot_weg(m)
                b = gl.fahrzeug
                if b is not None:
                    b.lebt = False
                    if b in self.fahrzeuge:
                        self.fahrzeuge.remove(b)
            self.__dict__.pop("uf_test_kolonne", None)
            return "KOLONNE ENTFERNT"
        if art == "falle":
            p, r = kol.weg.punkt(min(kol.weg.laenge, kol.kopf + 120.0))
            self.welt.explosion(p, 0, 60.0, "spreng")
            return "SPRENGFALLE VOR DEM KOPF"
        if art == "sperre":
            s0 = min(kol.weg.laenge - 10.0, kol.kopf + K.KOLONNE["sperre_vor"] * 0.7)
            p, r = kol.weg.punkt(s0)
            quer = pygame.Vector2(-r.y, r.x)
            n = 0
            for i in range(-6, 7):
                q = p + quer * (i * K.TILE)
                for vor in (0, 1):
                    q2 = q + r * (vor * K.TILE)
                    if self.welt.kachel_aendern(0, int(q2.x // K.TILE), int(q2.y // K.TILE), K.WAND):
                        n += 1
            return "STRASSE GESPERRT (%d STEINE)" % n
        if art == "fuehrer":
            f = kol.fuehrer
            if f is None or not f.lebt:
                return "KEIN FÜHRER"
            self.toeten(f)              # im Wagen schuetzt ihn die Panzerung - so faellt er wirklich
            return "FÜHRER %s AUSGESCHALTET" % f.name.replace("BOT-", "")
        ziele = [gl for gl in kol.ziele() if gl.lebt() and not gl.durch]
        if not ziele:
            return "KEIN ZIEL MEHR"
        gl = ziele[0]
        if art == "ziel":
            gl.fahrzeug.leben = gl.fahrzeug.max_leben * 0.35
            return "%s AUF 35 %%" % gl.ziel_name
        if art == "fahrer":
            f = gl.fahrzeug.fahrer
            if f is None:
                return "%s HAT KEINEN FAHRER" % gl.ziel_name
            self.toeten(f)
            return "FAHRER VON %s AUSGESCHALTET" % gl.ziel_name
        return ""

    def _kante_art(self) -> str:
        from . import fahrzeug as fahrzeug_modul
        arten = [a for a in sorted(fahrzeug_modul.ARTEN) if a not in ("tragschrauber", "kampfheli")]
        return arten[self.__dict__.get("_kante_nr", 0) % len(arten)]

    def kante_sturz(self, art=None):
        """Testmenue FAHRZEUG ÜBER DIE KANTE (seit 0.34.146): an der naechsten
        Kante einer oberen Ebene im Bild steht ein Wagen der gewaehlten Art und
        faehrt hinunter - er faellt eine Ebene tiefer (Buggy.fahrzeug_sturz_beginnen).
        Gibt den Wagen zurueck oder None, wenn keine Kante in der Naehe ist."""
        w = self.welt
        art = art or self._kante_art()
        T = K.TILE
        mitte = pygame.Vector2(self.kamera.pos)
        cx, cy = int(mitte.x // T), int(mitte.y // T)
        beste = None
        for nr in range(len(w.ebenen) - 1, 0, -1):
            e = w.ebene(nr)
            for ty in range(max(1, cy - 40), min(e.hoehe - 1, cy + 40)):
                for tx in range(max(1, cx - 50), min(e.breite - 1, cx + 50)):
                    if not e.loch(tx, ty):
                        continue
                    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        # Drei Kacheln Anlauf auf Boden, dann das Loch.
                        if all(e.begehbar(tx - dx * i, ty - dy * i) for i in range(1, 4)):
                            d = (tx - cx) ** 2 + (ty - cy) ** 2
                            if beste is None or d < beste[0]:
                                beste = (d, nr, tx, ty, dx, dy)
            if beste is not None:
                break
        if beste is None:
            self.melde("KEINE KANTE EINER OBEREN EBENE IN DER NÄHE")
            return None
        _d, nr, tx, ty, dx, dy = beste
        richtung = pygame.Vector2(dx, dy)
        loch = pygame.Vector2((tx + 0.5) * T, (ty + 0.5) * T)
        b = self.fahrzeug_setzen(art, loch, nr, {"winkel": math.degrees(math.atan2(dy, dx))})
        if b is None:
            return None
        b.pos.update(loch)                   # genau an der Kante, nicht daneben gesucht
        b.vorher.update(loch)
        b.geschw = richtung * b.werte["hoechst"] * 0.6
        b.fahrzeug_sturz_beginnen()
        self.melde("%s FÄLLT ÜBER DIE KANTE" % art.upper())
        return b

    def menue_wirken(self, schluessel: str, schritt: int = 1, ausloesen: bool = False) -> None:
        if schluessel == "uf":
            if ausloesen:
                self.melde(self.kolonne_pruefen(self._uf_test_art()[0]))
            else:
                self._uf_test_nr = self.__dict__.get("_uf_test_nr", 0) + schritt
            return
        if schluessel == "kante":
            if ausloesen:
                self.kante_sturz()
            else:
                self._kante_nr = self.__dict__.get("_kante_nr", 0) + schritt
            return
        if schluessel == "match":
            arten = [""] + match_arten()
            wahl = self._match_wahl if self._match_wahl in arten else ""
            if ausloesen:
                self.match_starten(wahl)
            else:
                self._match_wahl = arten[(arten.index(wahl) + schritt) % len(arten)]
            return
        if schluessel == "lauftempo":
            wahl = list(K.LAUFTEMPO["wahl"])
            jetzt = int(round(getattr(self, "lauf_faktor", 1.0) * 100))
            nr = min(range(len(wahl)), key=lambda i: abs(wahl[i] - jetzt))
            self.lauf_faktor = wahl[(nr + schritt) % len(wahl)] / 100.0
            self.welt.lauf_faktor = self.lauf_faktor
            return
        if schluessel == "match_bots":
            zahlen = list(K.TESTMODUS["match"]["bot_zahlen"])
            nr = min(range(len(zahlen)), key=lambda i: abs(zahlen[i] - self.match_bots))
            self.match_bots_setzen(zahlen[(nr + schritt) % len(zahlen)])
            return
        if schluessel == "karte":
            karten = self._karten()
            if ausloesen:
                self.karte_laden(karten[self._karte_nr()])
                return
            self._karte_wahl = karten[(self._karte_nr() + schritt) % len(karten)]
        elif schluessel == "neu" and ausloesen:
            self.karte_laden(self.karte)
        elif schluessel == "respawn" and ausloesen:
            if self.beobachter or self.ich is None or self.ich is self._geist:
                self.melde("ERST EINE FIGUR STEUERN (3)")
            else:
                self.aufgeben(self.ich)
                self.melde("RESPAWN")
        elif schluessel == "zeit":
            self.taste("0")
        elif schluessel == "faktor":
            self.taste("+" if schritt > 0 else "-")
        elif schluessel == "ki":
            self.taste("/")
        elif schluessel == "flug":
            self.flug_nr = (self.flug_nr + schritt) % len(K.TESTMODUS["flug"])
        elif schluessel == "info":
            self.info = (self.info + schritt) % len(INFO_STUFEN)
        elif schluessel == "ki_daten" and ausloesen:
            self.ki_daten_laden()
        elif schluessel == "erzwingen":
            self.ziel_erzwingen(schritt)
        elif schluessel == "innen":
            if ausloesen:
                self.innen_wirken()
            else:
                self._innen_nr = (self._innen_nr + schritt) % len(self.INNEN_WAHL)
        elif schluessel.startswith("gott:"):
            art = schluessel[5:]
            self.gott = frozenset(self.gott ^ {art})
        elif schluessel == "wieder":
            self.wiedereinstieg = not self.wiedereinstieg
        elif schluessel == "heilen":
            self.welt.kacheln_zuruecksetzen()
            self.melde("KARTE HEIL")
        elif schluessel == "evak":
            if self.__dict__.get("ev_test"):
                self.ev_test = False
                for name in ("ev_phase", "ev_relais", "ev_zone"):
                    self.__dict__.pop(name, None)
                self.melde("EVAKUIERUNG AUS")
            else:
                self.ev_test = True
                for name in ("ev_phase", "ev_relais", "ev_zone"):
                    self.__dict__.pop(name, None)
                self.melde("EVAKUIERUNG: DREI RELAIS AUF DER KARTE")
        elif schluessel == "mk":
            for name in ("mk_rest", "mk_mech", "mk_zone"):
                self.__dict__.pop(name, None)
            self.mk_test = not self.__dict__.get("mk_test")
            self.melde("MECHKÖNIG %s" % ("AN - DER MECH KOMMT" if self.mk_test else "AUS"))
        elif schluessel == "kv":
            alt = self.__dict__.pop("kv_wagen", None)
            if alt is not None:
                alt.lebt = False
                if alt in self.fahrzeuge:
                    self.fahrzeuge.remove(alt)
            self.__dict__.pop("kv_route", None)
            self.kv_test = not self.__dict__.get("kv_test")
            if self.kv_test:
                # Die Route von hier ein Stueck weit ueber die Karte.
                mitte = pygame.Vector2(self.kamera.pos)
                self.einstiegszonen = [mitte, mitte + pygame.Vector2(1400, 0)]
            self.melde("KONVOI %s" % ("AN - DER WAGEN STEHT" if self.kv_test else "AUS"))
        elif schluessel == "bz":
            self.bz_test = not self.__dict__.get("bz_test")
            self.melde("BEUTEZUG %s" % ("AN" if self.bz_test else "AUS"))
        elif schluessel == "anzuenden":
            self.melde("%d HOLZKISTEN BRENNEN" % self.kisten_anzuenden(pygame.Vector2(self.kamera.pos)))
        elif schluessel == "wellen":
            self.wellen_an = not self.wellen_an
        elif schluessel == "beute":
            self.beute_an = not self.beute_an
        elif schluessel == "munition":
            # UNENDLICH, KNAPP 1 ... 9 MAGAZINE - im Kreis, beide Richtungen.
            stufen = [None] + list(range(1, K.MUNITION["magazine_hoechstens"] + 1))
            i = stufen.index(self.magazine if self.knapp else None)
            neu = stufen[(i + (schritt or 1)) % len(stufen)]
            self.knapp = neu is not None
            self.magazine = neu if neu is not None else K.MUNITION["magazine"]
            if isinstance(getattr(self, "regelwerk", None), dict):
                self.regelwerk["knapp"], self.regelwerk["magazine"] = self.knapp, self.magazine
            for k in self.kaempfer.values():
                k.knapp = self.knapp or k.ist_bot
                k.magazine = self.magazine
                k.vorrat = {n: k.vorrat_voll(n) for n in k.waffen}
        elif schluessel == "armee_modus":
            self.armee_modus_wechseln()
        elif schluessel == "blend":
            self.blend_beobachter = not self.blend_beobachter
        elif schluessel == "ruckeln":
            self.ruckeln_beobachter = not self.ruckeln_beobachter
        elif schluessel == "ganze_karte":
            if ausloesen and self.ganze_karte():
                self.menue_offen = False         # man will sie ja sehen
        elif schluessel == "sauber":
            self.sauber = not self.sauber
        elif schluessel == "runde":
            self.wie_runde = not self.wie_runde
        elif schluessel == "karte_alles":
            self.karte_allwissend = not self.karte_allwissend
        elif schluessel == "nachschub":
            self.rand_nachschub = not self.rand_nachschub
            self._nachschub_rest = 0.0
        elif schluessel == "entf":
            self.entf_toetet = not self.entf_toetet
        elif schluessel == "verwundete":
            self.verwundete_setzen(not self.verwundete)
        elif schluessel == "sprint":
            self.bot_sprint = not self.bot_sprint
        elif schluessel == "denktakt":
            self.denktakt_lage = not self.denktakt_lage
        elif schluessel == "fernglas":
            self.fernglas = not self.fernglas
        elif schluessel == "nebel":
            self.nebel = not self.nebel
        elif schluessel == "wasser":
            # Der Renderer merkt sich die Bloecke je Art: beim Umschalten
            # wird nichts weggeworfen, die andere Art kommt aus dem Speicher.
            self.wasser_neu = not self.wasser_neu
            self.renderer.wasser_neu = self.wasser_neu
        elif schluessel == "ruecken":
            self.ruecken_probe = (self.ruecken_probe + 1) % len(RUECKEN_PROBEN)
            self._ruecken_probe_setzen()
        elif schluessel == "laden":
            self.laden_probe = (self.laden_probe + 1) % len(LADEN_PROBEN)
            for k in self.kaempfer.values():
                self._laden_probe_an(k)
        elif schluessel == "coins" and ausloesen:
            # Nur gezeigt, nie gutgeschrieben: ein Test ist keine Runde.
            posten = self._coins_posten(self._werte_von(self.ich)) if self.ich is not None else []
            self.melde("COINS: " + (", ".join("%s %d" % p for p in posten) or "NOCH KEINE"))
        elif schluessel == "marken" and ausloesen:
            self._marken_probe()
        elif schluessel == "kino" and ausloesen:
            from .kinoseite import KinoSeite
            self.menue_offen = False
            self.app.schieben(KinoSeite(self.app))
        elif schluessel == "freunde" and ausloesen:
            from .freundeseite import Freunde
            self.menue_offen = False
            self.app.schieben(Freunde(self.app, test=True))
        elif schluessel == "funk":
            arten = list(FUNKBILDER)
            self.funk_probe = (self.funk_probe + schritt) % len(arten)
            self._fb, self._fb_warte = None, ()
            self.funkbild(arten[self.funk_probe])
        elif schluessel == "fliehen":
            self.bot_fliehen = not self.bot_fliehen
        elif schluessel == "uebermut":
            self.bot_uebermut = not self.bot_uebermut
        elif schluessel == "vielfalt":
            self.bots_vielfalt = not self.bots_vielfalt
        elif schluessel == "panzerjaeger":
            self.panzerjaeger_an = not self.panzerjaeger_an
        elif schluessel == "vorstoss":
            self.vorstoss_an = not self.vorstoss_an
        elif schluessel == "front":
            self.front_test = not self.front_test
            if self.front_test:
                self._front_plan_holen()
                self.front_zustand()
            self.melde("FRONT AN" if self.front_test else "FRONT AUS")
        elif schluessel == "front_punkte" and ausloesen:
            self.front_punkte_verteilen()
        elif schluessel == "bildrate":
            self.bildrate_nr = (self.bildrate_nr + schritt) % len(K.TESTMODUS["bildraten"])
            self.bildrate_anwenden()
        elif schluessel == "opengl":
            self.app.opt["opengl"] = not self.app.opt["opengl"]
            self.__dict__.pop("_gl_nicht", None)
            self.app.anzeige_uebernehmen()
        elif schluessel == "einstellungen" and ausloesen:
            from .menues import Einstellungen
            self.menue_offen = False
            self.app.schieben(Einstellungen(self.app))
        elif schluessel == "hauptmenue" and ausloesen:
            self.app.laeuft = False

    def _funk_probe_text(self) -> str:
        if self.funk_probe < 0:
            return "KEINS"
        from .kinoseite import FUNK_NAMEN
        art = list(FUNKBILDER)[self.funk_probe]
        return FUNK_NAMEN.get(art) or FUNKBILDER[art][2]

    def _match_text(self) -> str:
        wahl = self._match_wahl if self._match_wahl in match_arten() else ""
        name = K.MODI[wahl]["name"] if wahl else "AUS"
        if self.match and wahl == self.match:
            return "LÄUFT: " + name
        return name

    def match_starten(self, modus: str) -> None:
        """Ein Match-Test dieser Spielart (leer: zurueck zum gewohnten
        Testmodus) - auf ihrer Karte, mit allen Einstellungen."""
        self._match_wahl = modus
        self.match = modus
        karte = match_karte(modus, self.karte) if modus else self.karte
        self.karte_laden(karte)

    def karte_laden(self, karte: str) -> None:
        """Eine andere Karte (oder dieselbe frisch): ein neuer Testmodus mit
        denselben Einstellungen."""
        neu = Testmodus(self.app, karte=karte, zustand=self.zustand())
        self.app.ersetzen(neu)

    def _menue_taste_tm(self, ev) -> None:
        zeilen = self._menue_zeilen()
        self._tm_zeile = max(0, min(len(zeilen) - 1, self._tm_zeile))
        schluessel = zeilen[self._tm_zeile][0]
        if ev.key in (pygame.K_TAB, pygame.K_PAGEDOWN, pygame.K_PAGEUP):
            # Bereich wechseln (seit 0.34.171): Tab/Bild runter weiter, Umschalt+Tab/Bild hoch zurueck.
            nr, spannen = self._menue_aktive_spanne(zeilen)
            zurueck = ev.key == pygame.K_PAGEUP or (ev.key == pygame.K_TAB
                                                    and getattr(ev, "mod", 0) & pygame.KMOD_SHIFT)
            nr = (nr + (-1 if zurueck else 1)) % len(spannen)
            self._tm_zeile = spannen[nr][1]
        elif ev.key in (pygame.K_UP, pygame.K_w):
            self._tm_zeile = (self._tm_zeile - 1) % len(zeilen)
        elif ev.key in (pygame.K_DOWN, pygame.K_s):
            self._tm_zeile = (self._tm_zeile + 1) % len(zeilen)
        elif ev.key in (pygame.K_LEFT, pygame.K_a):
            self.menue_wirken(schluessel, -1)
        elif ev.key in (pygame.K_RIGHT, pygame.K_d):
            self.menue_wirken(schluessel, 1)
        elif ev.key in (pygame.K_RETURN, pygame.K_SPACE):
            self.menue_wirken(schluessel, 1, ausloesen=True)

    def _menue_flaechen(self) -> list:
        r = self.MENUE
        # Seit 0.34.171 nur die Zeilen des gewaehlten Bereichs, rechts neben den
        # Reitern und mit Luft; die anderen haben eine leere Flaeche (nicht
        # anklickbar). Vorher standen alle untereinander, zuletzt 8 px je Zeile.
        zeilen = self._menue_zeilen()
        _nr, spannen = self._menue_aktive_spanne(zeilen)
        a, e = (spannen[_nr][1], spannen[_nr][2]) if spannen else (0, 0)
        links = r.x + 128
        schritt = min(float(self.MENUE_ZEILE), (r.height - 56) / float(max(1, e - a)))
        raus = []
        for i in range(len(zeilen)):
            if a <= i < e:
                raus.append(pygame.Rect(links, r.y + 30 + int((i - a) * schritt), r.right - 8 - links,
                                        int(schritt) - 2))
            else:
                raus.append(pygame.Rect(0, 0, 0, 0))
        return raus

    def _menue_maus_tm(self, ev, pos) -> None:
        zeilen = self._menue_zeilen()
        spannen = self._menue_spannen(zeilen)
        for (_n, a, _e), rr in zip(spannen, self._menue_reiter()):
            if rr.collidepoint(pos):
                self._tm_zeile = a
                return
        for i, rr in enumerate(self._menue_flaechen()):
            if rr.collidepoint(pos):
                self._tm_zeile = i
                schritt = self._touch_schritt(ev, pos, rr)
                self.menue_wirken(zeilen[i][0], schritt, ausloesen=schritt > 0)
                return

    # ── Zeichnen ───────────────────────────────────────────────────
    def _funk_hoerbar(self, k) -> bool:
        """Der Beobachter liest den Funk beider Mannschaften mit - ausser in
        der sauberen Ansicht: dort steht ueber dem Kopf nur die Aktion."""
        return not self.sauber

    def _welt_bild(self, ziel, misch: float) -> None:
        if self._fern_kamera is not None:
            # Weit herausgezoomt (seit 0.34.265, fernsicht.py).
            self._fernsicht.zeichnen(ziel, self.kamera, self._fern_kamera, misch)
            return
        if not self.beobachter:
            super()._welt_bild(ziel, misch)
            return
        # Keine Ziellinie am Beobachter: er hat keine Waffe in der Welt.
        g = self._geist
        g.lebt = False
        try:
            super()._welt_bild(ziel, misch)
        finally:
            g.lebt = True

    def _anzeige(self, ziel) -> None:
        if not self.beobachter:
            super()._anzeige(ziel)

    def sicht_welt(self):
        """In der sauberen Ansicht kein Nebel: herausgezoomt zeichnet das
        Gefecht Figuren sonst nur im normalen Bild um den Beobachter - am
        Rand fehlten sie in den ersten Aufnahmen ganz. Ebenso mit NEBEL AUS
        im Testmenue (seit 0.34.54): die Sichtweite reicht dann bis an den
        Rand des Bildes, wie weit man auch herauszoomt."""
        if self.sauber or not self.nebel or self._fern_kamera is not None:
            return None
        return super().sicht_welt()

    def takt_grob_erlaubt(self) -> bool:
        """Hier nie: der Zeitfaktor zaehlt selbst in feinen Schritten."""
        return False

    def welt_anteil(self, alpha: float) -> float:
        """Wie weit die Welt zwischen ihrem letzten Schritt und dem naechsten
        steht - fuer das Zeichnen zwischen `vorher` und `pos`.

        Der Bildanteil der Spielschleife gilt nur, wenn die Welt jeden
        Schritt mitrechnet. Steht die Zeit, rechnet sie gar nicht, und mit
        dem springenden Bildanteil zuckten die Figuren zwischen ihren
        beiden letzten Lagen hin und her (gemeldet, seit 0.34.58 behoben).
        Unter Zeitfaktor 1 rechnet sie nur jeden soundsovielten Schritt:
        dann zaehlt, wie weit der naechste Weltschritt angespart ist."""
        if self.zeit_stopp:
            return 1.0
        f = self.zeitfaktor
        if f < 1.0:
            return max(0.0, min(1.0, (self._konto + alpha * K.FIXED_DT * f) / K.FIXED_DT))
        return alpha

    def zeichnen(self, ziel, alpha: float) -> None:
        super().zeichnen(ziel, self.welt_anteil(alpha))
        if self.wie_runde:
            # Wie eine Runde: nur Welt und Anzeige des Spiels. Spawner und
            # Menue erscheinen nur, wenn man sie oeffnet.
            if self.beobachter:
                # Seit 0.34.88 hat auch der Beobachter immer eine
                # Minikarte; ALLWISSEND legt fest, was darauf ist.
                self.hud.minikarte.zeichnen(ziel, self)
            if self.spawner_offen:
                self._spawner_zeichnen(ziel)
            if self.menue_offen:
                self._testmenue_zeichnen(ziel)
            return
        if self.beobachter:
            self.hud.minikarte.zeichnen(ziel, self)
        if self.sauber:
            # Nur die Welt und die Aktionen. Spawner und Menue bleiben
            # bedienbar, wenn man sie oeffnet (Esc, Taste 4). Wer funkt,
            # ist auch hier zu sehen (seit 0.34.39; die Wellen liegen seit 0.34.46
            # am Boden, _funkwellen_zeichnen).
            if self.sauber_trupps:
                self._trupps_zeichnen(ziel)
                self._armeen_zeichnen(ziel)
            if not self.fern_texte_weg():
                self._aktionen_zeichnen(ziel)
                self._zurufe_zeichnen(ziel)
                self._funk_zeichen_zeichnen(ziel)
            if self.spawner_offen:
                self._spawner_zeichnen(ziel)
            if self.menue_offen:
                self._testmenue_zeichnen(ziel)
            return
        if self.fern_texte_weg():
            # Weit draussen (seit 0.34.265) nur die Linien und Kreise der INFO:
            # der Text ueber hundert Koepfen laege aufeinander.
            with self.fern_ohne_schrift():
                self._ausruestung_zeichnen(ziel)
                if self.info:
                    self._info_zeichnen(ziel)
                    self._trupps_zeichnen(ziel)
                    self._armeen_zeichnen(ziel)
        else:
            self._zurufe_zeichnen(ziel)
            self._funk_zeichen_zeichnen(ziel)
            self._ausruestung_zeichnen(ziel)
            if self.info:
                self._info_zeichnen(ziel)
                self._trupps_zeichnen(ziel)
                self._armeen_zeichnen(ziel)
        if self.info:
            self._funk_liste_zeichnen(ziel)
        if self.info == 2:
            self._gedanken_zeichnen(ziel)
        self._zeiger_zeichnen(ziel)
        self._status_zeichnen(ziel)
        self._numpad_zeichnen(ziel)
        if self.spawner_offen:
            self._spawner_zeichnen(ziel)
        if self.menue_offen:
            self._testmenue_zeichnen(ziel)

    def _zeiger_zeichnen(self, ziel) -> None:
        """Wo gespawnt wird: ein Fadenkreuz mit Weltkoordinaten."""
        p = self.kamera.zu_bild(self._zeiger_welt)
        x, y = int(p.x), int(p.y)
        pygame.draw.line(ziel, K.C_AMBER, (x - 6, y), (x - 2, y))
        pygame.draw.line(ziel, K.C_AMBER, (x + 2, y), (x + 6, y))
        pygame.draw.line(ziel, K.C_AMBER, (x, y - 6), (x, y - 2))
        pygame.draw.line(ziel, K.C_AMBER, (x, y + 2), (x, y + 6))
        SCHRIFT.zeichnen(ziel, "%d,%d E%d" % (self._zeiger_welt.x, self._zeiger_welt.y,
                                               self.blick), x + 8, y + 4, K.C_MUTED, 1)
        w = self.am_zeiger()
        if w is not None:
            q = self.kamera.zu_bild(w.pos)
            pygame.draw.circle(ziel, K.C_RED, (int(q.x), int(q.y)),
                               int(getattr(w, "radius", 8) / self.kamera.zoom) + 4, 1)

    def _status_zeichnen(self, ziel) -> None:
        bots = len(self._bots())
        gegner = sum(1 for w in self.welt.wesen
                     if isinstance(w, KampfGegner) and w.lebt)
        zeilen = [
            ("TESTMODUS", K.C_AMBER),
            ("ZEIT %s x%g" % ("STEHT" if self.zeit_stopp else "LÄUFT", self.zeitfaktor),
             K.C_RED if self.zeit_stopp else K.C_CREAM),
            ("KI %s" % ("STOP" if self.ki_stopp else "AN"),
             K.C_RED if self.ki_stopp else K.C_CREAM),
            ("GOTT %s" % self.gott_name(), K.C_TEAL if self.gott else K.C_MUTED),
            (("BEOBACHTER E%d" % self._geist.ebene) if self.beobachter
             else ("STEUERE %s" % self.ich.name), K.C_CREAM),
            ("BOTS %d  GEGNER %d  WESEN %d" % (bots, gegner, len(self.welt.wesen)),
             K.C_MUTED),
            # Seit 0.34.230: welche Situation die eigene Musik gerade sieht.
            (musiklagen.anzeige(self), K.C_MUTED),
        ]
        # Als Beobachter oben rechts, wo sonst nichts steht; mit Figur
        # links unter der Minikarte (rechts oben steht dann die Rangliste).
        if self.beobachter:
            x, y = K.GAME_W - 186, 30
        elif self.spawner_offen:
            return
        else:
            x, y = 6, 100
        for text, farbe in zeilen:
            SCHRIFT.zeichnen(ziel, text, x, y, farbe, 1)
            y += 10

    def _numpad_zeichnen(self, ziel) -> None:
        # Gemerkt als eine Flaeche (seit 0.34.89): die Tasten aendern sich
        # selten, gezeichnet wurden sie jedes Bild neu - Dutzende Rechtecke
        # und Schriften. Alles daran ist ganz deckend (Rechtecke, Schrift
        # ohne Halbtoene), und Pixel mit Alpha 0 lassen ein deckendes Ziel,
        # wie es war: auf ein deckendes Ziel kommt also genau dasselbe Bild.
        tasten = [(name, r) + tuple(self._tastentext(name)) for name, r in self.tasten_flaechen()]
        if not tasten:
            return
        if ziel.get_flags() & pygame.SRCALPHA:
            self._numpad_malen(ziel, tasten, 0, 0)
            return
        schluessel = tuple((name, tuple(r), text, an) for name, r, text, an in tasten)
        merk = self.__dict__.get("_numpad_merk")
        if merk is None or merk[0] != schluessel:
            rahmen = tasten[0][1].unionall([r for _n, r, _t, _a in tasten])
            bild = pygame.Surface(rahmen.size, pygame.SRCALPHA)
            self._numpad_malen(bild, tasten, rahmen.x, rahmen.y)
            merk = self._numpad_merk = (schluessel, bild, rahmen.topleft)
        ziel.blit(merk[1], merk[2])

    def _numpad_malen(self, ziel, tasten, ox: int, oy: int) -> None:
        """Die Tasten des Ziffernblocks, um (ox, oy) verschoben."""
        for name, r, text, an in tasten:
            r = r.move(-ox, -oy)
            if name == "num_auf":
                pygame.draw.rect(ziel, (24, 30, 26) if an else (12, 10, 9), r)
                pygame.draw.rect(ziel, K.C_TEAL if an else K.C_MUTED_DK, r, 1)
                SCHRIFT.zeichnen(ziel, text, r.centerx, r.centery - 3,
                                 K.C_CREAM if an else K.C_MUTED, 1, ausrichtung="mitte")
                continue
            glyph = next(a for n, *_x, a in TASTEN if n == name)
            pygame.draw.rect(ziel, (24, 30, 26) if an else (12, 10, 9), r)
            pygame.draw.rect(ziel, K.C_TEAL if an else K.C_MUTED_DK, r, 1)
            SCHRIFT.zeichnen(ziel, glyph, r.x + 3, r.y + 2,
                             K.C_AMBER if an else K.C_MUTED, 1)
            SCHRIFT.zeichnen(ziel, ui.kuerzen(text, r.width - 4), r.centerx,
                             r.bottom - 10, K.C_CREAM if an else K.C_MUTED, 1,
                             ausrichtung="mitte")

    @staticmethod
    def _klassisch_zustand(h) -> str:
        """Was ein Bot mit der klassischen KI gerade tut, in einem Wort."""
        zustand = "UNTERWEGS"
        if h.ziel is not None:
            zustand = "KAMPF"
        if h.druck_rest > 0:
            zustand = "DRUCK"
        if h.taktik is not None:
            zustand = "FLANKE"
        if h.deckung_ort is not None:
            zustand = "DECKUNG"
        if h.sturm is not None:
            zustand = "STURM:%s" % h.sturm["phase"].upper()
            # Die Zange (seit 0.34.207): von welcher Seite er kommt.
            if h.k.nummer in h.sturm.get("zange_leute", ()):
                zustand += " ZANGE"
        # Schreck (seit 0.34.207): ein Gegner tauchte nah seitlich oder hinter
        # ihm auf - er bleibt kurz stehen und dreht sich schnell zu ihm.
        g_ = getattr(h, "g", None)
        if g_ is not None and h.__dict__.get("_schreck_bis", 0.0) > g_.welt.zeit:
            zustand += " DREHT SICH UM"
        # Brennt er (seit 0.34.220, brennen.py)?
        if h.k.__dict__.get("brand_rest", 0.0) > 0.0:
            zustand += " BRENNT"
        return zustand

    def aktion_text(self, w) -> str:
        """Was ein Wesen gerade tut, fuer die saubere Ansicht: bei GOAP die
        Aktion, bei einem klassischen Bot sein Zustand, sonst nichts."""
        h = getattr(w, "hirn", None)
        if h is None or self.ki_stopp or getattr(w, "ki_aus", False):
            return ""
        if getattr(w, "am_boden", False):
            return "VERWUNDET"            # er denkt nicht mehr (seit 0.34.46)
        gehirn = getattr(h, "gehirn", None)
        if gehirn is not None:
            return gehirn.aktion.name.replace("_", " ").upper() if gehirn.aktion else ""
        if getattr(w, "ist_bot", False):
            return self._klassisch_zustand(h)
        return ""

    def _aktionen_zeichnen(self, ziel) -> list:
        """Ueber jedem Kopf, was er gerade tut - in einem dunklen Feld, damit
        es auf Sand und Fels gleich gut lesbar ist. Liegen zwei Felder
        aufeinander (ein Rudel), rueckt das spaetere hoch; findet es keinen
        Platz, faellt es weg - lieber eines weniger als ein Knaeuel."""
        kam = self.kamera
        belegt = []
        # Bots zuerst: wird es eng, faellt eher ein Zombie aus einem Rudel weg.
        for w in sorted(self.welt.wesen,
                        key=lambda w: (not getattr(w, "ist_bot", False), -w.pos.y)):
            if not w.lebt or w.ebene != self.blick:
                continue
            text = self.aktion_text(w)
            if not text:
                continue
            p = kam.zu_bild(w.pos)
            # Ueber dem Namensschild der Bots, bei Gegnern ueber dem Balken.
            hoch = 30 if getattr(w, "ist_bot", False) else 22
            x, y = int(p.x), int(p.y - getattr(w, "radius", 8) / kam.zoom) - hoch
            b = SCHRIFT.breite(text) + 6
            feld = pygame.Rect(x - b // 2, y - 2, b, 10)
            for _ in range(K.TESTMODUS["aktion_ausweichen"]):
                if feld.collidelist(belegt) < 0:
                    break
                feld.y -= 11
            if feld.collidelist(belegt) >= 0:
                continue
            belegt.append(feld)
            y = feld.y + 2
            pygame.draw.rect(ziel, (10, 8, 7), feld)
            team = getattr(w, "team", -1)
            farbe = ((255, 196, 150) if team == 0 else (170, 210, 255) if team == 1
                     else (230, 150, 140))
            SCHRIFT.zeichnen(ziel, text, x, y, farbe, 1, ausrichtung="mitte")
        return belegt

    def _kampfheli_info(self, ziel) -> None:
        """Der Kampfheli (seit 0.34.187): Linien zu den Einschlaegen im Flug
        (gelb Kanone, orange Raketen), zu jeder Lenkrakete und ihrem Ziel
        (rot), dazu Munition und Flughoehe."""
        kam = self.kamera
        for b in self.fahrzeuge:
            if not getattr(b, "ist_kampfheli", False) or b.kaputt:
                continue
            if b.ebene != self.blick and not b.hoch_oben:
                continue
            p = kam.zu_bild(b.pos)
            for e in b.einschlaege:
                q = kam.zu_bild(pygame.Vector2(e[2], e[3]))
                pygame.draw.line(ziel, (230, 210, 90) if e[4] == 0 else (240, 150, 60), p, q, 1)
            for f in b.lenk_flug:
                q = kam.zu_bild(pygame.Vector2(f[0], f[1]))
                z = kam.zu_bild(pygame.Vector2(f[7], f[8]))
                pygame.draw.line(ziel, (230, 70, 60), q, z, 1)
                pygame.draw.circle(ziel, (230, 70, 60), (int(z.x), int(z.y)), 6, 1)
            SCHRIFT.zeichnen(ziel, "%s  HÖHE %d  EBENE %d  (%s)" % (
                b.info_text(), int(b.hoehe), int(b.flugstufe), b.werte["name"]),
                int(p.x), int(p.y) + 40, K.C_TEAL, 1, ausrichtung="mitte")

    def _schreiter_info(self, ziel) -> None:
        """Der SCHREITER (seit 0.34.163): wo die Fuesse aufsetzen (Kreuz links,
        Kreis rechts), Gang, Schritte und Raketen."""
        kam = self.kamera
        for b in self.fahrzeuge:
            if not getattr(b, "ist_mech", False) or b.ebene != self.blick or b.kaputt:
                continue
            for seite in (-1, 1):
                q = kam.zu_bild(b.fuss_ort(seite))
                if seite < 0:
                    pygame.draw.line(ziel, K.C_TEAL, (q.x - 3, q.y - 3), (q.x + 3, q.y + 3), 1)
                    pygame.draw.line(ziel, K.C_TEAL, (q.x - 3, q.y + 3), (q.x + 3, q.y - 3), 1)
                else:
                    pygame.draw.circle(ziel, K.C_TEAL, (int(q.x), int(q.y)), 3, 1)
            p = kam.zu_bild(b.pos)
            SCHRIFT.zeichnen(ziel, "GANG %.2f  WEITE %.2f  SCHRITTE %d  %s  (%s)" % (
                b.ph_links, b.ph_rechts, b.schritte, b.info_text(), b.werte["name"]),
                int(p.x), int(p.y) - int(b.huelle_radius) - 12, K.C_TEAL, 1, ausrichtung="mitte")

    def _raketen_info(self, ziel) -> None:
        """Erfasste Raketen (seit 0.34.193): eine Linie zu dem, den sie sucht,
        mit dem Abstand - danach richten sich die Warnung am Rand und ihr
        Takt. Eine, die ihn verloren hat, steht als VERLOREN da."""
        kam = self.kamera
        for r in self.welt.wesen:
            if not isinstance(r, Rakete) or not r.lebt or r.ebene != self.blick:
                continue
            p = kam.zu_bild(r.pos - pygame.Vector2(0, r.luft_hub))
            z = r.ziel
            if z is None:
                if getattr(r, "_luft_frei", 0.0) > 0.0:
                    SCHRIFT.zeichnen(ziel, "VERLOREN", int(p.x), int(p.y) - 12, K.C_MUTED, 1,
                                     ausrichtung="mitte")
                continue
            ort = pygame.Vector2(z.pos)
            if getattr(z, "ist_heli", False) and getattr(z, "hoch_oben", False):
                ort.y -= max(0.0, getattr(z, "hoehe", 0.0))
            pygame.draw.line(ziel, K.ERFASSUNG["warnung_scharf"], p, kam.zu_bild(ort), 1)
            SCHRIFT.zeichnen(ziel, "RAKETE %d PX" % int(r.pos.distance_to(z.pos)), int(p.x), int(p.y) - 12,
                             K.ERFASSUNG["warnung_scharf"], 1, ausrichtung="mitte")

    def _info_zeichnen(self, ziel) -> None:
        """Was die KI gerade denkt: Linien zu Ziel, Flanke, Deckung und
        Sammelpunkt, darueber der Zustand."""
        kam = self.kamera
        if self.vorstoss_an and self.blick == 0:
            # Vorstoss wie in SCHLACHT (seit 0.34.95): die beiden Basen und
            # die Mitte, auf die die Bots ohne Gegner zuziehen.
            for (q, name) in zip(self._schlacht_punkte(), ("BASIS ROT", "BASIS BLAU", "MITTE")):
                b_ = kam.zu_bild(q)
                pygame.draw.circle(ziel, K.C_AMBER, (int(b_.x), int(b_.y)), 6, 1)
                SCHRIFT.zeichnen(ziel, name, int(b_.x), int(b_.y) - 14, K.C_AMBER, 1,
                                 ausrichtung="mitte")
        if self.front_an and self.blick == 0:
            self._front_info(ziel)
        kol = self.__dict__.get("uf_test_kolonne") or self.__dict__.get("uf_kolonne")
        if kol is not None and self.blick == 0:
            kol.info_zeichnen(ziel, kam.zu_bild)    # UEBERFALL (seit 0.34.195): Plaetze, Form, Lage
        self._schreiter_info(ziel)
        self._kampfheli_info(ziel)
        self._raketen_info(ziel)
        for k in self._bots():
            if k.ebene != self.blick or not k.lebt or k.hirn is None:
                continue
            h = k.hirn
            p = kam.zu_bild(k.pos)
            if getattr(k, "am_boden", False):
                # Wer liegt, denkt nicht: nur das (seit 0.34.55) - die volle
                # Anzeige je Liegendem kostete nach einer Schlacht spuerbar.
                SCHRIFT.zeichnen(ziel, "VERWUNDET", int(p.x), int(p.y) + 14, K.C_AMBER, 1,
                                 ausrichtung="mitte")
                continue
            if "tk_ort" in k.__dict__:
                # In der Truppenkapsel (seit 0.34.186): sitzt noch, oder laeuft
                # seine Rampe hinunter (Linie: wohin).
                if k.kapsel_steckt > 0.0:
                    text = "TRUPPENKAPSEL: SITZT %.1f S" % k.kapsel_steckt
                else:
                    from .truppenkapsel import tuer_richtung, rampe_ende
                    raus = k.tk_ort + tuer_richtung(k.tk_tuer) * rampe_ende()
                    pygame.draw.line(ziel, K.C_TEAL, p, kam.zu_bild(raus), 1)
                    text = "TRUPPENKAPSEL: RAUS, LUKE %d" % (k.tk_tuer + 1)
                SCHRIFT.zeichnen(ziel, text, int(p.x), int(p.y) + 14, K.C_AMBER, 1, ausrichtung="mitte")
                continue
            if getattr(k, "kapsel_rest", 0.0) > 0.0:
                # In der Hoellenkapsel (seit 0.34.182): wohin er lenkt.
                lenk = k.__dict__.get("kapsel_bot_ziel")
                if lenk is not None:
                    pygame.draw.line(ziel, K.C_RED, p, kam.zu_bild(lenk), 1)
                SCHRIFT.zeichnen(ziel, "KAPSEL %.1f S%s" % (k.kapsel_rest, "  LENKT" if lenk is not None else ""),
                                 int(p.x), int(p.y) + 14, K.C_AMBER, 1, ausrichtung="mitte")
                continue
            zustand = self._klassisch_zustand(h)
            if h.ziel is not None:
                pygame.draw.line(ziel, K.C_RED, p, kam.zu_bild(h.ziel.pos), 1)
            if h.taktik is not None:
                pygame.draw.line(ziel, K.C_AMBER, p, kam.zu_bild(h.taktik["ort"]), 1)
            if h.deckung_ort is not None:
                pygame.draw.line(ziel, K.C_TEAL, p, kam.zu_bild(h.deckung_ort), 1)
            # Fahrziel am Steuer (seit 0.34.201): wohin ein Fahrer ohne Auftrag
            # faehrt - zum gemeldeten Kampf oder (ohne Meldung) auf Streife.
            fz_ = getattr(k, "fahrzeug", None)
            so_ = getattr(h, "streif_ort", None)
            if fz_ is not None and so_ is not None and so_[1] == self.blick:
                q = kam.zu_bild(so_[0])
                pygame.draw.line(ziel, (120, 200, 255), p, q, 1)
                pygame.draw.circle(ziel, (120, 200, 255), (int(q.x), int(q.y)), 5, 1)
            # Peilung (seit 0.34.164): von dort, wo die Kugel ankam, zur
            # geschaetzten Stelle des Schuetzen - eine Weile nach dem Schuss.
            if hasattr(h, "im_glas") and h.im_glas():
                # Zielfernrohr (seit 0.34.168): der Kegel, in dem er weit sieht.
                zf = K.BOTS["zielfernrohr"]
                for w_ in (-zf["kegel"], zf["kegel"]):
                    ende = k.pos + pygame.Vector2(zf["sicht"], 0).rotate(h.blick + w_)
                    pygame.draw.line(ziel, (150, 200, 255), p, kam.zu_bild(ende), 1)
            pl = getattr(h, "peilung", None)
            if pl is not None and pl[1] == self.blick and self.welt.zeit - pl[2] < 8.0:
                a_, b_ = kam.zu_bild(pl[3]), kam.zu_bild(pl[0])
                pygame.draw.line(ziel, (240, 120, 200), a_, b_, 1)
                pygame.draw.circle(ziel, (240, 120, 200), (int(b_.x), int(b_.y)), 7, 1)
            # Spuren (seit 0.34.80): wo verschwundene Gegner zuletzt waren -
            # ein kleines Kreuz, die naechste offene mit gestrichelter Linie.
            for s_ in getattr(h, "spuren", ()):
                if s_[1] != self.blick:
                    continue
                q = kam.zu_bild(s_[0])
                pygame.draw.line(ziel, (200, 140, 220), (q.x - 4, q.y - 4), (q.x + 4, q.y + 4), 1)
                pygame.draw.line(ziel, (200, 140, 220), (q.x - 4, q.y + 4), (q.x + 4, q.y - 4), 1)
            if getattr(h, "spuren", None) and h.ziel is None:
                naechste = min((s_ for s_ in h.spuren if s_[1] == k.ebene),
                               key=lambda s_: k.pos.distance_squared_to(s_[0]), default=None)
                if naechste is not None:
                    q = kam.zu_bild(naechste[0])
                    for i_ in range(0, 10, 2):
                        a_ = p + (q - p) * (i_ / 10.0)
                        b_ = p + (q - p) * ((i_ + 1) / 10.0)
                        pygame.draw.line(ziel, (200, 140, 220), a_, b_, 1)
            if h.sturm is not None:
                # In der Zange (seit 0.34.207) zu seinem eigenen Sammelpunkt,
                # und vom Sammelpunkt weiter zum Ziel: man sieht beide Seiten.
                sammel_ = h.sturm.get("plaetze", {}).get(k.nummer, h.sturm["sammel"])
                pygame.draw.line(ziel, (120, 170, 255), p, kam.zu_bild(sammel_), 1)
                pygame.draw.line(ziel, (70, 110, 200), kam.zu_bild(sammel_), kam.zu_bild(h.sturm["ziel"]), 1)
            gehirn = getattr(h, "gehirn", None)
            if gehirn is not None:
                # GOAP: was er will und was er dafuer gerade tut.
                zustand = "%s > %s" % (
                    gehirn.ziel.name.upper() if gehirn.ziel else "-",
                    gehirn.aktion.name.upper() if gehirn.aktion else "-")
            if h.unterdrueckt > 0:
                zustand += " (NIEDERGEH.)"
            if hasattr(h, "flankiert") and h.flankiert():
                zustand += " FLANKIERT"
            if getattr(h, "_schuss_will", 0.0) > 0.0:
                # Anlegen (seit 0.34.169): wie weit der Fokus ist, und ob er
                # sich traut, dafuer im Freien stehen zu bleiben.
                zustand += " LEGT AN %d%%%s" % (int(k.fokus * 100),
                                                " (TRAUT SICH)" if getattr(h, "_mutig_angelegt", False) else "")
            if getattr(k, "erfasst", None) is not None and getattr(k, "erfassung", 0.0) > 0.0:
                # Zielerfassung mit dem Einwegwerfer (seit 0.34.193): wie weit,
                # und die Linie zum Fahrzeug (beim Heli zu seinem Bild oben).
                ez_ = k.erfasst
                zustand += " ERFASST %d%%" % int(k.erfassung * 100)
                ort_ = pygame.Vector2(ez_.pos)
                if getattr(ez_, "ist_heli", False) and getattr(ez_, "hoch_oben", False):
                    ort_.y -= max(0.0, getattr(ez_, "hoehe", 0.0))
                pygame.draw.line(ziel, K.ERFASSUNG["farbe_fest"] if k.erfassung >= 1.0 else K.ERFASSUNG["farbe"],
                                 p, kam.zu_bild(ort_), 1)
            if gehirn is not None and gehirn.aktion is not None and gehirn.aktion.name in ("niederhalten", "peilfeuer"):
                # Niederhalten auf Weite (seit 0.34.169): wie weit er reicht.
                zustand += " BIS %d PX" % int(h.druck_reichweite())
            # Seit 0.34.71: wer faehrt, wer ein Schild traegt.
            if k.fahrzeug is not None:
                zustand = "FÄHRT %s" % k.fahrzeug.art.upper()
                # Seit 0.34.84: deckt er einen Liegenden, die Linie dorthin.
                schutz = h._schutz_ort(k.fahrzeug) if hasattr(h, "_schutz_ort") else None
                if schutz is not None:
                    zustand += " > DECKT LIEGENDEN"
                    pygame.draw.line(ziel, (120, 220, 160), p, kam.zu_bild(schutz[0]), 1)
                elif h.ziel is not None:
                    zustand += " > ZIEL"
                # Seit 0.34.114: der Flakwagen haelt auf einen Flieger - die
                # Linie geht zu dessen Bild, nicht zum Schatten.
                fz_ = getattr(h, "flak_ziel", None)
                if getattr(k.fahrzeug, "flak", False) and fz_ is not None and fz_.lebt:
                    zustand += " > FLAK"
                    pygame.draw.line(ziel, K.C_AMBER, p, kam.zu_bild(fz_.bild_pos), 1)
                # Kolonne und Gegenverkehr (seit 0.34.140, bots._kolonne).
                kol_ = k.fahrzeug.__dict__.get("_kolonne_info")
                if kol_ is not None and self.welt.zeit - kol_[2] < 0.3:
                    if kol_[0] == "folgen":
                        zustand += " > KOLONNE"
                        pygame.draw.line(ziel, K.C_TEAL, p, kam.zu_bild(kol_[1].pos), 1)
                    else:
                        zustand += " > RECHTS HALTEN"
                # Flieger (seit 0.34.214): wohin er fliegt - ohne Front sucht
                # er (Verdacht, Spur, Meldung, Streife) statt ueber der Mitte
                # zu schweben; der Tragschrauber im Anlauf setzt notfalls zurueck.
                if k.fahrzeug.art in ("tragschrauber", "kampfheli"):
                    fl_ = h.__dict__.get("_flug_ziel")
                    if getattr(k.fahrzeug, "luft", False) and fl_ is not None:
                        q = kam.zu_bild(fl_)
                        pygame.draw.line(ziel, (120, 200, 255), p, q, 1)
                        pygame.draw.circle(ziel, (120, 200, 255), (int(q.x), int(q.y)), 8, 1)
                        if not self.front_an and h.ziel is None:
                            zustand += " > SUCHT"
                    elif h.__dict__.get("_anlauf_zurueck") is not None:
                        zustand += " > SETZT ZURÜCK"
                    elif not getattr(k.fahrzeug, "luft", False):
                        zustand += " > ANLAUF"
            elif getattr(k, "darf_fahren", False) and h.ziel is None:
                zustand += " (SUCHT FAHRZEUG)"
            # Krad zu zweit (seit 0.34.143, bots._beiwagen_kampf, _krad_wartet):
            # wer im Beiwagen sitzt, und ob der Fahrer kreist oder wartet.
            wagen_ = getattr(k, "mitfahrt", None)
            if getattr(wagen_, "art", "") == "krad":
                zustand += " IM BEIWAGEN"
            elif getattr(wagen_, "ist_kampfheli", False):
                # Seit 0.34.188: der Schuetze fuehrt die Waffen (bots._heli_schuetze).
                zustand += " SCHÜTZE" + (" > ZIEL" if h.ziel is not None else "")
                if h.ziel is not None:
                    pygame.draw.line(ziel, K.C_RED, p, kam.zu_bild(h.ziel.pos), 1)
            elif wagen_ is not None:
                # Hinten drauf (bots._hinten_drauf): wie lange schon, wie lange der Wagen steht.
                hm_ = h.__dict__.get("_hinten")
                if hm_ is not None and hm_[0] is wagen_:
                    zustand += " HINTEN %ds STEHT %.0fs" % (int(self.welt.zeit - hm_[1]), hm_[2])
            if getattr(k, "besatzung", False):
                zustand += " (BESATZUNG)"
            fz_k = getattr(k, "fahrzeug", None)
            if getattr(fz_k, "art", "") == "krad":
                if fz_k.__dict__.get("_mitfahrer"):
                    zustand += " > KREIST" if (h.ziel is not None and h.ziel_ok(h.ziel)) else " ZU ZWEIT"
                elif (fz_k.__dict__.get("_krad_seit") is not None
                      and self.welt.zeit - fz_k._krad_seit[1] <= K.BOTS["fahren"]["krad_warten"]):
                    zustand += " > WARTET AUF BEIFAHRER"
            if getattr(k, "schild", False):
                zustand += " SCHILD"
            if getattr(k, "_fern", False):
                # Weit weg von jedem Menschen: denkt seltener, rechnet im halben Takt (0.34.142).
                zustand += " FERN"
            if self.__dict__.get("_denktakt_lage"):
                # Denktakt nach Lage (seit 0.34.208): wie oft er gerade denkt
                # (BRENNT: in Not, RUHIG: ohne Gegner) und was ihn zuletzt weckte.
                zustand += " DENKT 1/%d%s" % (h.__dict__.get("_denk_jede", 1), {
                    "brennt": " BRENNT", "ruhig": " RUHIG"}.get(h.__dict__.get("_denk_klasse"), ""))
                wz_ = h.__dict__.get("_weck_zeigen")
                if wz_ is not None and self.welt.zeit - wz_[1] < 1.0:
                    zustand += " GEWECKT: " + WECK_TEXT.get(wz_[0], str(wz_[0]).upper())
            # Seit 0.34.100: Fallschirmjaeger in der Luft, und wer gegen sie in
            # Stellung geht (bots.BotHirn._springer_reaktion).
            if getattr(k, "schirm_hoehe", 0.0) > 0.0:
                zustand = "AM SCHIRM %d" % int(k.schirm_hoehe)
            elif (getattr(h, "springer_gesehen", None) is not None and h.ziel is None
                  and self.welt.zeit - h.springer_gesehen[1] <= K.BOTS["springer_merken"]):
                zustand += " > SPRINGER: IN STELLUNG"
                ort = h.springer_gesehen[0]
                q = self.kamera.zu_bild(ort)
                pygame.draw.line(ziel, K.C_TEAL, (int(p.x), int(p.y)), (int(q.x), int(q.y)), 1)
            # Seit 0.34.66: was ihn gerade festhaelt.
            if k.betaeubt_rest > 0.0:
                zustand += " BETÄUBT"
            if k.gefroren_rest > 0.0:
                zustand += " GEFROREN"
            if k.fest_rest > 0.0:
                zustand += " FEST"
            SCHRIFT.zeichnen(ziel, zustand, int(p.x), int(p.y) + 14, K.C_AMBER, 1,
                             ausrichtung="mitte")
            # Seit 0.34.50: wer auf ihn schoss (orange), und die Ausdauer.
            for w, (ort, ebene, _z) in getattr(h, "beschossen_von", {}).items():
                if ebene == self.blick:
                    pygame.draw.line(ziel, K.C_ORANGE, p, kam.zu_bild(ort), 1)
            if self.fern_texte_weg():
                continue                # auch die Balken gehoeren zum Text
            pygame.draw.rect(ziel, (30, 26, 22), (int(p.x) - 12, int(p.y) + 30, 24, 2))
            pygame.draw.rect(ziel, K.C_CREAM if getattr(k, "sprintet", False) else K.C_MUTED,
                             (int(p.x) - 12, int(p.y) + 30, int(round(24 * getattr(k, "ausdauer", 1.0))), 2))
            innen = getattr(h, "innen", None)
            if innen is not None:
                self._innen_zeichnen(ziel, h, innen, p)
        for w in self.welt.wesen:
            if isinstance(w, Bewohner) and w.tier and w.lebt and w.ebene == self.blick:
                # Seit 0.34.60: wohin ein Tier gerade laeuft.
                q = kam.zu_bild(w.pos)
                if w.ziel is not None:
                    pygame.draw.line(ziel, (150, 190, 120), q, kam.zu_bild(w.ziel), 1)
                SCHRIFT.zeichnen(ziel, "LÄUFT" if w.ziel is not None else "STEHT",
                                 int(q.x), int(q.y) + 10, (150, 190, 120), 1,
                                 ausrichtung="mitte")
                continue
            if isinstance(w, KampfGegner) and w.lebt and w.ebene == self.blick:
                ziel_w = getattr(w, "_ziel", None)
                if ziel_w is not None and ziel_w.lebt:
                    pygame.draw.line(ziel, (150, 40, 40), kam.zu_bild(w.pos),
                                     kam.zu_bild(ziel_w.pos), 1)
                q = kam.zu_bild(w.pos)
                if w.ki_aus or self.ki_stopp:
                    SCHRIFT.zeichnen(ziel, "KI AUS", int(q.x), int(q.y) + 12,
                                     K.C_MUTED, 1, ausrichtung="mitte")
                elif w.hirn is not None and w.hirn.gehirn is not None:
                    gh = w.hirn.gehirn
                    SCHRIFT.zeichnen(ziel, "%s > %s" % (
                        gh.ziel.name.upper() if gh.ziel else "-",
                        gh.aktion.name.upper() if gh.aktion else "-"),
                        int(q.x), int(q.y) + 12, (200, 120, 110), 1, ausrichtung="mitte")
        # Seit 0.34.65: Fahrzeuge - Leben, der letzte Treffer (Art, Seite,
        # Anteil, was ankam), EMP, platte Reifen und die Heckhilfen.
        for b in self.fahrzeuge:
            if b.ebene != self.blick or b.kaputt:
                continue
            q = kam.zu_bild(b.pos)
            zeilen = ["%d/%d" % (round(b.leben), round(b.max_leben))]
            t = b.letzter_treffer
            if t is not None:
                zeilen.append("%s %s x%.2f = %.0f" % (t[0].upper(), t[1].upper(), t[2], t[3]))
            zustand = []
            if b.emp_rest > 0.0:
                zustand.append("EMP %.1f" % b.emp_rest)
            if b.platt_rest > 0.0:
                zustand.append("PLATT %.1f" % b.platt_rest)
            for n, zahl in sorted(b.hilfe.items()):
                zustand.append("%s %d" % ("NEBEL" if n == "hecknebel" else "NÄGEL", zahl))
            if zustand:
                zeilen.append(" ".join(zustand))
            for i, z in enumerate(zeilen):
                SCHRIFT.zeichnen(ziel, z, int(q.x), int(q.y) + 30 + 9 * i, (150, 200, 230), 1,
                                 ausrichtung="mitte")

    def _innen_zeichnen(self, ziel, h, innen, p) -> None:
        """Seit 0.34.38: unter dem Zustand ein Balken fuer den Stress, die
        Stufe der Zuversicht als Buchstabe, PANIK oder SCHRECK - und graue
        Punkte, wo er etwas gehoert hat."""
        kam = self.kamera
        x, y = int(p.x) - 12, int(p.y) + 24
        pygame.draw.rect(ziel, (30, 26, 22), (x, y, 24, 3))
        breite = int(round(24 * innen.stress))
        if breite > 0:
            farbe = (K.C_TEAL if innen.stress < 0.4 else K.C_AMBER if innen.stress < 0.75
                     else K.C_RED)
            pygame.draw.rect(ziel, farbe, (x, y, breite, 3))
        zeichen = innen.stufen_name()[0]
        text = zeichen
        if innen.panik:
            text = "PANIK"
        elif innen.erschrocken:
            text = "SCHRECK"
        SCHRIFT.zeichnen(ziel, text, x + 28, y - 3,
                         K.C_RED if innen.panik or innen.erschrocken else K.C_MUTED, 1)
        for ort, ebene, _zeit, _art in getattr(h, "lagebild", ()):
            if ebene != self.blick:
                continue
            q = kam.zu_bild(ort)
            pygame.draw.circle(ziel, (130, 130, 120), (int(q.x), int(q.y)), 3, 1)
            pygame.draw.line(ziel, (70, 70, 64), p, q, 1)

    # ── Trupps und Funk (seit 0.34.39) ──────────────────────────────
    def _trupps_zeichnen(self, ziel) -> None:
        """Je Trupp: die Frontlinie, fuer jeden seine Stellung (ein
        kleines Kaestchen mit Linie), ueber dem Anfuehrer Name und Zustand."""
        from .trupp import trupps
        kam = self.kamera
        for t in trupps(self):
            leute = [m for m in t.lebende() if m.ebene == self.blick]
            if not leute:
                continue
            farbe = (255, 196, 150) if t.team == 0 else (170, 210, 255)
            f = t.front
            if t.abschnitte > 1 and f is not None and f["ebene"] == self.blick:
                # Geknickte Front (0.34.50): jeder Abschnitt eine Linie mit
                # einem Strich zu seiner Gruppe hin.
                for ab in t.abschnitt_linien:
                    a = kam.zu_bild(ab["mitte"] + ab["quer"] * (ab["breite"] / 2))
                    b = kam.zu_bild(ab["mitte"] - ab["quer"] * (ab["breite"] / 2))
                    pygame.draw.line(ziel, farbe, a, b, 2)
                    m_ = kam.zu_bild(ab["mitte"])
                    pygame.draw.line(ziel, farbe, m_, kam.zu_bild(ab["mitte"] + ab["richtung"] * 24), 1)
            elif f is not None and f["ebene"] == self.blick:
                a = kam.zu_bild(f["linie"] + f["quer"] * (f["breite"] / 2))
                b = kam.zu_bild(f["linie"] - f["quer"] * (f["breite"] / 2))
                pygame.draw.line(ziel, farbe, a, b, 1)
                m_ = kam.zu_bild(f["linie"])
                pygame.draw.line(ziel, farbe, m_, kam.zu_bild(f["linie"] + f["richtung"] * 20), 1)
                if f.get("voll_breite", f["breite"]) > f["breite"] + 1.0:
                    # Mit Nachbarn geteilt (seit 0.34.206, Trupp._front_teilen):
                    # Querstriche an den Enden, wo das Stueck des Nachbarn beginnt.
                    for e_ in (1.0, -1.0):
                        ende = f["linie"] + f["quer"] * (e_ * f["breite"] / 2)
                        pygame.draw.line(ziel, farbe, kam.zu_bild(ende - f["richtung"] * 6),
                                         kam.zu_bild(ende + f["richtung"] * 6), 1)
                    SCHRIFT.zeichnen(ziel, "GETEILT", int(m_.x), int(m_.y) + 4, farbe, 1, ausrichtung="mitte")
            for m in leute:
                q = t.stellung(m)
                if q is None:
                    continue
                pq = kam.zu_bild(q)
                pygame.draw.rect(ziel, farbe, (int(pq.x) - 2, int(pq.y) - 2, 4, 4), 1)
                pygame.draw.line(ziel, (90, 80, 70), kam.zu_bild(m.pos), pq, 1)
            if t.zustand == "igel" and t.igel is not None and t.igel["ebene"] == self.blick:
                # Der Platz, an dem er sich einigelt (seit 0.34.41).
                q = kam.zu_bild(t.igel["ort"])
                pygame.draw.circle(ziel, farbe, (int(q.x), int(q.y)), 8, 1)
                SCHRIFT.zeichnen(ziel, "IGEL", int(q.x), int(q.y) - 4, farbe, 1, ausrichtung="mitte")
            if t.zustand == "engstelle" and t.enge is not None and t.enge["ebene"] == self.blick:
                e_ = t.enge
                q = kam.zu_bild(e_["ort"])
                quer = pygame.Vector2(-e_["achse"].y, e_["achse"].x) * (e_["breite"] / 2)
                pygame.draw.line(ziel, K.C_RED, kam.zu_bild(e_["ort"] + quer),
                                 kam.zu_bild(e_["ort"] - quer), 2)
                SCHRIFT.zeichnen(ziel, "ENGSTELLE %d PX" % e_["breite"], int(q.x), int(q.y) + 6,
                                 K.C_RED, 1, ausrichtung="mitte")
            for m in leute:
                bl = t.blick_fuer(m)
                if bl is not None:
                    a_ = kam.zu_bild(m.pos)
                    r_ = (bl - m.pos)
                    if r_.length_squared() > 1.0:
                        pygame.draw.line(ziel, (120, 110, 70), a_,
                                         kam.zu_bild(m.pos + r_.normalize() * 28), 1)
            b = t.bergung
            if b is not None and b["opfer"].ebene == self.blick:
                # Wer liegt, und ob der Trupp es fuer sicher genug haelt, ihn
                # zu holen (seit 0.34.40); Linien von den Rettern zu ihm.
                q = kam.zu_bild(b["opfer"].pos)
                farbe_b = K.C_TEAL if b["sicher"] else K.C_RED
                pygame.draw.circle(ziel, farbe_b, (int(q.x), int(q.y)), 14, 1)
                for m in leute:
                    if m.nummer in b["retter"]:
                        pygame.draw.line(ziel, farbe_b, kam.zu_bild(m.pos), q, 1)
                SCHRIFT.zeichnen(ziel, "BERGEN: %s (%d)" % ("SICHER" if b["sicher"] else "ZU GEFÄHRLICH",
                                                            b["bedrohung"]),
                                 int(q.x), int(q.y) + 16, farbe_b, 1, ausrichtung="mitte")
            fuehrer = t.fuehrer if t.fuehrer in leute else leute[0]
            p = kam.zu_bild(fuehrer.pos)
            text = "%s %s%s" % (t.name, t.zustand.upper(),
                                " (FUNK)" if getattr(fuehrer, "funkgeraet", False) else "")
            if t.hilfe is not None:
                text += " > %s" % t.hilfe["fuer"].name
            SCHRIFT.zeichnen(ziel, text, int(p.x), int(p.y) + 34, farbe, 1, ausrichtung="mitte")

    def _armeen_zeichnen(self, ziel) -> None:
        """Armeen (seit 0.34.161): die Befehle auf der Karte (Gebiet, Zellen,
        Route, Front, VIP), ueber jedem Mann, was er in RUHE tut oder was
        seine Seele gerade mit ihm macht, oben rechts Stab und Zuege."""
        from .armee import armeen, punkt_auf
        liste = armeen(self)
        if not liste:
            return
        kam = self.kamera
        y = 112                         # links unter der Minikarte, frei von den Statuszeilen
        for a in liste:
            farbe = (255, 196, 150) if a.team == 0 else (170, 210, 255)
            for b in a.befehle:
                if b.ebene != self.blick or b.fertig:
                    continue
                if b.ort is not None and b.art in ("raeumen", "ruhe", "verteidigen"):
                    m_ = kam.zu_bild(b.ort)
                    r_ = max(4, int(b.radius / kam.zoom))
                    pygame.draw.circle(ziel, farbe, (int(m_.x), int(m_.y)), r_, 1)
                    SCHRIFT.zeichnen(ziel, b.text(), int(m_.x), int(m_.y) - r_ - 10, farbe, 1,
                                     ausrichtung="mitte")
                if b.art == "raeumen":
                    for i, z in enumerate(b.zellen):
                        q = kam.zu_bild(z)
                        f_ = K.C_TEAL if i in b.sauber else K.C_RED
                        pygame.draw.rect(ziel, f_, (int(q.x) - 3, int(q.y) - 3, 6, 6), 0 if i in b.sauber else 1)
                if b.art == "durchqueren" and len(b.route) > 1:
                    pygame.draw.lines(ziel, farbe, False, [kam.zu_bild(p) for p in b.route], 1)
                    kopf, _r = punkt_auf(b.route, min(b.kopf, b.route_laenge))
                    q = kam.zu_bild(kopf)
                    pygame.draw.circle(ziel, farbe, (int(q.x), int(q.y)), 5, 0)
                    SCHRIFT.zeichnen(ziel, "SPITZE", int(q.x), int(q.y) + 7, farbe, 1, ausrichtung="mitte")
                if b.art == "kampf" and b.richtung is not None:
                    quer = pygame.Vector2(-b.richtung.y, b.richtung.x)
                    n_ = sum(1 for z in a.zuege if z.befehl is b)
                    breite = max(1, n_) * K.ARMEE["trupps_je_zug"] * K.ARMEE["front_breite"] / 2.0
                    pygame.draw.line(ziel, K.C_RED, kam.zu_bild(b.ort + quer * breite),
                                     kam.zu_bild(b.ort - quer * breite), 2)
                    pygame.draw.line(ziel, K.C_RED, kam.zu_bild(b.ort), kam.zu_bild(b.ort + b.richtung * 40), 2)
                    q = kam.zu_bild(b.ort)
                    SCHRIFT.zeichnen(ziel, "FRONT (%d ZÜGE)%s" % (n_, " ANGRIFF" if b.angreifen else ""),
                                     int(q.x), int(q.y) + 8, K.C_RED, 1, ausrichtung="mitte")
                if b.art == "vip" and b.vip is not None and b.vip.lebt:
                    q = kam.zu_bild(b.vip.pos)
                    pygame.draw.circle(ziel, K.C_AMBER, (int(q.x), int(q.y)),
                                       max(4, int(K.ARMEE["vip_aussen"] / kam.zoom)), 1)
                    SCHRIFT.zeichnen(ziel, "VIP", int(q.x), int(q.y) - 22, K.C_AMBER, 1, ausrichtung="mitte")
                    if b.ziel is not None:
                        pygame.draw.line(ziel, K.C_AMBER, q, kam.zu_bild(b.ziel), 1)
            # Ueber den Koepfen: Taetigkeit (RUHE) und Seele.
            for m in list(self.kaempfer.values()):
                h = getattr(m, "hirn", None)
                if h is None or not m.lebt or m.ebene != self.blick:
                    continue
                s = getattr(h, "seele", None)
                if s is not None and s.armee is not a:
                    continue
                if s is None and getattr(getattr(h, "trupp", None), "armee", None) is not a:
                    continue
                text = ""
                if s is not None and s.zustand != "dabei":
                    text = s.zustand.upper()
                elif h.armee_tut:
                    text = K.ARMEE["aktivitaet_namen"].get(h.armee_tut, h.armee_tut.upper())
                if text:
                    # Unter der Figur: ueber ihr stehen Name und Ziel.
                    q = kam.zu_bild(m.pos)
                    f_ = K.C_RED if s is not None and s.zustand != "dabei" else (205, 190, 150)
                    SCHRIFT.zeichnen(ziel, text, int(q.x), int(q.y) + 12, f_, 1, ausrichtung="mitte")
                if a.kommandeur is m:
                    q = kam.zu_bild(m.pos)
                    SCHRIFT.zeichnen(ziel, "KOMMANDEUR", int(q.x), int(q.y) + 24, farbe, 1, ausrichtung="mitte")
            if self.info == 2:
                continue                      # in GEDANKEN steht rechts die Figur
            x = 6
            SCHRIFT.zeichnen(ziel, "%s (%s) %d MANN, KDR %s" % (
                a.name, a.modus.upper(), a.staerke(),
                a.kommandeur.name if a.kommandeur is not None else "-"), x, y, farbe, 1)
            y += 10
            for z in a.alle_zuege():
                SCHRIFT.zeichnen(ziel, "  " + z.text() + (" KONTAKT" if z.in_kontakt() else ""),
                                 x, y, K.C_RED if z.in_kontakt() else K.C_CREAM, 1)
                y += 9
            for _t, text in a.texte[-3:]:
                SCHRIFT.zeichnen(ziel, "  " + text, x, y, K.C_MUTED, 1)
                y += 9
            y += 4

    def _kreis_zeichnen(self, flaeche, ebene: int, ecke) -> None:
        """Auf den Boden jeder Ebene, noch unter die Figuren: dazu die
        Funkwellen (seit 0.34.46)."""
        super()._kreis_zeichnen(flaeche, ebene, ecke)
        self._funkwellen_zeichnen(flaeche, ebene, ecke)

    def _funkwellen_zeichnen(self, flaeche, ebene: int, ecke) -> None:
        """Wer funkt, sendet Wellen (seit 0.34.43). Seit 0.34.46 klein, rot
        und am Boden unter ihm, wie ein Teil der Figur. Gemeldet: "auf rot
        und deutlich kleiner ... als Teil des Bots selber erkennbar ... ein
        bisschen mehr zum Design passend". Solange er spricht, laufen Ringe
        von ihm weg; beim Anfuehrer, der den Spruch bekommt, laeuft ein Ring
        nach innen. Was gesagt wurde, steht in INFO unten links."""
        from .trupp import trupps
        jetzt = self.welt.zeit
        t = K.TESTMODUS
        weg = t["welle_weite"] - t["welle_start"]
        for k in self._bots():
            laeuft = getattr(k.hirn, "funk_laeuft", None)
            if laeuft is None or not k.lebt or k.ebene != ebene or laeuft.get("phase") == "weg":
                continue                      # erst, wenn er spricht (nicht auf dem Weg dorthin)
            seit = jetzt - laeuft["anfang"]
            for i in range(int(seit / t["welle_takt"]) + 1):
                r = t["welle_start"] + (seit - i * t["welle_takt"]) * t["welle_tempo"]
                self._welle_ring(flaeche, k.pos - ecke, r)
        for tr in trupps(self):
            alter = jetzt - getattr(tr, "empfangen_zeit", -1e9)
            f = tr.fuehrer
            if 0.0 <= alter < t["empfang_zeigen"] and f is not None and f.lebt and f.ebene == ebene:
                r = t["welle_weite"] - weg * alter / t["empfang_zeigen"]
                self._welle_ring(flaeche, f.pos - ecke, r)
        # Wie der Spruch ausging (seit 0.34.58, gemeldet: man sah nie, ob er
        # ankam): durch - drei tuerkise Ringe schnell nach aussen; abgebrochen
        # - der Ring faellt grau und zerrissen in sich zusammen.
        for k in self._bots():
            ende = getattr(k.hirn, "funk_ende", None)
            if ende is None or not k.lebt or k.ebene != ebene:
                continue
            anteil = (jetzt - ende[0]) / t["funk_blitz"]
            if not 0.0 <= anteil < 1.0:
                continue
            if ende[1] == "durch":
                for i in range(3):
                    r = t["welle_start"] + (anteil * 1.5 - i * 0.25) * weg
                    self._welle_ring(flaeche, k.pos - ecke, r, K.C_TEAL)
            else:
                self._welle_ring(flaeche, k.pos - ecke, t["welle_weite"] - anteil * weg,
                                 K.C_MUTED, striche=3)

    def _funk_zeichen_zeichnen(self, ziel) -> None:
        """Ueber dem Kopf des Funkers, eine Weile nach seinem Spruch (seit
        0.34.58): ein tuerkiser Haken, wenn er durch ist, ein rotes Kreuz,
        wenn er abbrach. Links neben der Sprechblase der Zurufe."""
        kam = self.kamera
        jetzt = self.welt.zeit
        for k in self._bots():
            ende = getattr(k.hirn, "funk_ende", None)
            if ende is None or not k.lebt or k.ebene != self.blick:
                continue
            if not 0.0 <= jetzt - ende[0] < K.TRUPP["funk_zeichen"] or not self.im_licht(k.pos):
                continue
            p = kam.zu_bild(k.pos)
            x, y = int(p.x) - 17, int(p.y) - 23
            pygame.draw.rect(ziel, K.C_WAND_KANTE, (x - 1, y - 1, 11, 11))
            pygame.draw.rect(ziel, (16, 11, 8), (x, y, 9, 9))
            if ende[1] == "durch":
                pygame.draw.lines(ziel, K.C_TEAL, False, [(x + 1, y + 4), (x + 3, y + 7), (x + 7, y + 1)], 2)
            else:
                pygame.draw.line(ziel, K.C_RED, (x + 1, y + 1), (x + 7, y + 7), 2)
                pygame.draw.line(ziel, K.C_RED, (x + 7, y + 1), (x + 1, y + 7), 2)

    def _welle_ring(self, flaeche, p, radius: float, farbe=None, striche: int | None = None) -> bool:
        """Ein Ring der Funkwelle in Weltpixeln, scharf wie die Figuren, mit
        einer dunklen Kante. Seit 0.34.48 nur in Rot (hell, dann tiefer) und
        gestrichelt, die Striche drehen sich - etwas abstrakt, damit man ihn
        nicht fuer etwas in der Welt haelt (gemeldet: "eher rot ... etwas
        abstrakt und von der Welt unterschiedlich"). False, wenn er schon
        (oder noch) unsichtbar ist."""
        t = K.TESTMODUS
        if not (t["welle_start"] <= radius <= t["welle_weite"]):
            return False
        anteil = (radius - t["welle_start"]) / max(1.0, t["welle_weite"] - t["welle_start"])
        if farbe is None:
            farbe = t["welle_farben"][min(len(t["welle_farben"]) - 1, int(anteil * len(t["welle_farben"])))]
        r = int(radius)
        n = striche or t["welle_striche"]
        dreh = self.welt.zeit * t["welle_dreh"]
        for mitte, f, breite in (((int(p.x), int(p.y) + 1), K.C_VOID, 1), ((int(p.x), int(p.y)), farbe, 1)):
            feld = pygame.Rect(mitte[0] - r, mitte[1] - r, 2 * r, 2 * r)
            for i in range(n):
                a = dreh + i * 2.0 * math.pi / n
                pygame.draw.arc(flaeche, f, feld, a, a + math.pi / n, breite)
        return True

    def _zurufe_zeichnen(self, ziel) -> None:
        """Wer gerade etwas zuruft (seit 0.34.50): eine kleine Sprechblase
        mit drei Punkten ueber dem Kopf - kein Text, der steht unten links."""
        kam = self.kamera
        for k in self._bots():
            if getattr(k.hirn, "zuruf", None) is None or not k.lebt or k.ebene != self.blick:
                continue
            if not self.im_licht(k.pos):
                continue
            p = kam.zu_bild(k.pos)
            x, y = int(p.x) + 7, int(p.y) - 22
            pygame.draw.rect(ziel, K.C_WAND_KANTE, (x - 1, y - 1, 13, 8))
            pygame.draw.rect(ziel, K.C_CREAM, (x, y, 11, 6))
            pygame.draw.polygon(ziel, K.C_CREAM, [(x + 1, y + 5), (x + 4, y + 5), (x, y + 8)])
            for i in range(3):
                pygame.draw.rect(ziel, K.C_WAND_KANTE, (x + 2 + i * 3, y + 2, 1, 2))

    def _funk_liste_zeichnen(self, ziel) -> None:
        """Unten links die letzten Funksprueche und Zurufe (seit 0.34.50),
        der neueste unten. Funk in Tuerkis, Zurufe hell mit dem Namen."""
        netz = [(s_.zeit, s_.text, True) for s_ in (getattr(self, "_funknetz", None) or [])]
        # Der Funk der Armeen (seit 0.34.161): was nicht ankam, steht dabei.
        for a_ in (getattr(self, "_armeen", None) or []):
            netz += [(s_.zeit, s_.text + (" (VERLOREN)" if s_.verloren else ""), True)
                     for s_ in a_.funk.protokoll]
        netz += [(z.zeit, "%s: %s" % (z.name, z.text), False) for z in (getattr(self, "_zurufnetz", None) or [])]
        if not netz or self.info == 2:
            return
        netz.sort(key=lambda e: e[0])
        jetzt = self.welt.zeit
        y = K.GAME_H - 14 - 10 * min(6, len(netz))
        for zeit, text, funk in netz[-6:]:
            alt = jetzt - zeit
            farbe = (K.C_TEAL if funk else K.C_CREAM) if alt < 4.0 else K.C_MUTED
            SCHRIFT.zeichnen(ziel, "%5.0fs  %s" % (-alt, text), 6, y, farbe, 1)
            y += 10

    # Was INNENLEBEN im Testmenue mit der gezeigten Figur tut (seit 0.34.38).
    INNEN_WAHL = (("panik", "PANIK"), ("stress", "STRESS +0,3"), ("kamerad", "KAMERAD FÄLLT"),
                  ("granate", "GRANATE NEBEN IHM"), ("ruhe", "RUHE"))

    def innen_wirken(self, art: str | None = None) -> bool:
        """Das Innenleben der gezeigten GOAP-Figur verstellen: Panik, Stress,
        ein Ereignis - oder alles zur Ruhe. False ohne Bot mit Innenleben."""
        d = self.denker()
        innen = getattr(getattr(d, "hirn", None), "innen", None)
        if innen is None:
            self.melde("KEIN GOAP-BOT AM ZEIGER")
            return False
        art = art or self.INNEN_WAHL[self._innen_nr % len(self.INNEN_WAHL)][0]
        if art == "panik":
            innen.panik_setzen()
        elif art == "stress":
            innen.stress = min(1.0, innen.stress + 0.3)
        elif art == "ruhe":
            innen.beruhigen()
        else:
            innen.ereignis(art)
        self.melde("%s: %s (STRESS %.2f)" % (d.name, art.upper(), innen.stress))
        return True

    # ── Gedanken (GOAP, seit 0.34.29) ─────────────────────────────────
    def _denkende(self) -> list:
        """Alles mit einem GOAP-Gehirn: Bots und (seit 0.34.30) Gegner."""
        return [w for w in self.welt.wesen
                if w.lebt and getattr(getattr(w, "hirn", None), "gehirn", None) is not None]

    def denker(self):
        """Wessen Gedanken die INFO zeigt: die GOAP-Figur am Zeiger, sonst
        die zuletzt gezeigte, sonst die erste, die es gibt."""
        w = self.am_zeiger()
        if w is not None and getattr(getattr(w, "hirn", None), "gehirn", None) is not None:
            self._denker = w
        denkende = self._denkende()
        if self._denker in denkende:
            return self._denker
        self._denker = denkende[0] if denkende else None
        return self._denker

    def _erzwungen_text(self) -> str:
        d = self._denker
        gehirn = getattr(getattr(d, "hirn", None), "gehirn", None)
        if gehirn is None:
            return "KEINE GOAP-FIGUR"
        return (gehirn.erzwungen or "-").upper()

    def ziel_erzwingen(self, schritt: int = 1) -> None:
        """Der gezeigten Figur ein Ziel aufzwingen, egal wie dringlich -
        oder wieder frei denken lassen ("-")."""
        d = self.denker()
        if d is None:
            self.melde("KEINE GOAP-FIGUR (BOT ODER GEGNER MIT HIRN GOAP)")
            return
        gehirn = d.hirn.gehirn
        namen = [None] + [z.name for z in gehirn.ziele]
        i = namen.index(gehirn.erzwungen) if gehirn.erzwungen in namen else 0
        gehirn.erzwungen = namen[(i + schritt) % len(namen)]
        gehirn.plan = []
        self.melde("%s: ZIEL %s" % (getattr(d, "name", None) or d.art.upper(),
                                     (gehirn.erzwungen or "FREI").upper()))

    def ki_daten_laden(self) -> None:
        """wesen/*.txt neu lesen und jeder GOAP-Figur ein neues Gehirn
        geben - aendern und ausprobieren, ohne neu zu starten."""
        from . import wesen_daten
        d = wesen_daten.neu_laden()
        n = 0
        for w in self._denkende():
            w.hirn.gehirn_neu()
            n += 1
        fehler = wesen_daten.pruefen(d)
        self.melde("KI-DATEN: %d FEHLER" % len(fehler) if fehler
                   else "KI-DATEN NEU GELADEN (%d FIGUREN)" % n)

    def _gedanken_zeichnen(self, ziel) -> None:
        """Links: Merkmale, Ziele mit Dringlichkeit, Plan, Fakten und das
        Protokoll der GOAP-Figur, die gerade gezeigt wird."""
        d = self.denker()
        r = pygame.Rect(4, 28, 252, K.GAME_H - 56)
        if d is None:
            SCHRIFT.zeichnen(ziel, "GEDANKEN: KEINE GOAP-FIGUR - HIRN GOAP SPAWNEN",
                             r.x + 2, r.y, K.C_MUTED, 1)
            return
        h = d.hirn
        gehirn = h.gehirn
        bild = pygame.Surface(r.size, pygame.SRCALPHA)
        bild.fill((8, 6, 5, 200))
        ziel.blit(bild, r.topleft)
        pygame.draw.rect(ziel, K.C_MUTED_DK, r, 1)
        x, y = r.x + 4, r.y + 4
        breit = r.width - 8

        def zeile(text, farbe=K.C_CREAM, einzug=0):
            nonlocal y
            if y > r.bottom - 10:
                return
            SCHRIFT.zeichnen(ziel, ui.kuerzen(text.replace("_", " "), breit - einzug),
                             x + einzug, y, farbe, 1)
            y += 9

        name = getattr(d, "name", None) or d.daten.get("name", d.art.upper())
        zeile("%s - %s" % (name, h.spezies.upper()), K.C_AMBER)
        zeile("  ".join("%s %.2f" % (n, v) for n, v in sorted(gehirn.merkmale.items())),
              K.C_MUTED)
        if gehirn.erzwungen:
            zeile("ERZWUNGEN: %s" % gehirn.erzwungen, K.C_RED)
        innen = getattr(h, "innen", None)
        if innen is not None:
            v = innen.verhaeltnis
            zeile("STRESS %.2f  ZUVERSICHT %s%s" % (
                innen.stress, innen.stufen_name(), "" if v is None else " (%.2f)" % v),
                K.C_RED if innen.panik else K.C_CREAM)
            zeile("PANIK %.1f  SCHRECK %.1f  EINGESCH. %.1f  ZULETZT %s" % (
                innen.panik_rest, innen.schreck_rest, innen.eingeschossen,
                innen.zuletzt or "-"), K.C_MUTED)
            zeile("GEBUNDEN %.1f  BEDENKT %.1f  GEHÖRT %d%s" % (
                gehirn.gebunden, getattr(h, "_bedenk_rest", 0.0),
                len(getattr(h, "lagebild", ())),
                "  GESCHWÄCHT" if getattr(h, "geschwaecht", False) else ""), K.C_MUTED)
        t = getattr(h, "trupp", None)
        zug_ = getattr(t, "zug", None) if t is not None else None
        if zug_ is not None:
            # Armee (seit 0.34.161): Zug, Befehl, was er gerade tut.
            a_ = zug_.armee
            zeile("ARMEE %s (%s): ZUG %s%s, %s%s" % (
                a_.name, a_.modus.upper(), zug_.name,
                " - ZUGFÜHRER" if zug_.fuehrer is d else "",
                zug_.befehl.text() if zug_.befehl is not None else "SICHERN",
                (", " + K.ARMEE["aktivitaet_namen"].get(h.armee_tut, h.armee_tut)) if h.armee_tut else ""),
                K.C_AMBER)
        seele_ = getattr(h, "seele", None)
        if seele_ is not None:
            for text_ in seele_.zeilen():
                zeile(text_, (255, 190, 210))
        if t is not None:
            rolle = ("ANFÜHRER" if t.fuehrer is d else
                     "FLANKE" if d.nummer in t.flanker else
                     "WELLE" if d.nummer in t.welle else "MANN")
            # Im Marsch (seit 0.34.58): ob der Trupp gerade sichert und ob
            # dieser Mann noch wartet, bis die Spur seinen Platz erreicht.
            marsch = ""
            if getattr(t, "marsch", False):
                marsch = ", MARSCH" + (" (SICHERT)" if t.halt_bis > self.welt.zeit else "") \
                    + (" (WARTET)" if d.nummer in t.marsch_noch else "")
            zeile("TRUPP %s: %s, %s, ZUV %d, LAGE %d%s%s" % (
                t.name, rolle, t.zustand.upper(), t.zuversicht, len(t.lage), marsch,
                ", HILFE > %s" % t.hilfe["fuer"].name if t.hilfe else ""), K.C_TEAL)
        zeile("PLAN: %s" % (" > ".join(a.name for a in gehirn.plan) or "-"), K.C_TEAL)
        y += 3
        zeile("ZIELE", K.C_MUTED_DK)
        for z in sorted(gehirn.ziele, key=lambda z: -gehirn.dringlichkeiten.get(z.name, 0.0)):
            wert = gehirn.dringlichkeiten.get(z.name, 0.0)
            erledigt = goap_erfuellt(gehirn.fakten, z.will)
            farbe = (K.C_AMBER if z is gehirn.ziel else
                     K.C_MUTED_DK if wert <= 0 or erledigt else K.C_CREAM)
            zeile("%s %3d %s%s" % (">" if z is gehirn.ziel else " ", round(wert), z.name,
                                   "  (ERFÜLLT)" if erledigt and wert > 0 else ""), farbe, 4)
        y += 3
        zeile("FAKTEN", K.C_MUTED_DK)
        wahr = [n for n, v in sorted(gehirn.fakten.items()) if v]
        stueck = ""
        for n in wahr:
            probe = (stueck + "  " + n) if stueck else n
            if SCHRIFT.breite(probe.replace("_", " ")) > breit - 4:
                zeile(stueck, K.C_CREAM, 4)
                stueck = n
            else:
                stueck = probe
        zeile(stueck or "-", K.C_CREAM, 4)
        zeile("  ".join("%s %.2f" % (n, v) if v < 100 else "%s %d" % (n, v)
                        for n, v in sorted(gehirn.werte.items())), K.C_MUTED, 4)
        y += 3
        zeile("PROTOKOLL", K.C_MUTED_DK)
        platz = max(0, (r.bottom - 10 - y) // 9)
        for zeit, text in list(gehirn.protokoll)[-platz:] if platz else ():
            zeile("%6.1f %s" % (zeit, text), K.C_MUTED, 4)

    def _spawner_zeichnen(self, ziel) -> None:
        r = self.SPAWNER
        ui.kasten(ziel, r, K.C_AMBER, (10, 8, 7), 4)
        SCHRIFT.zeichnen(ziel, "SPAWNER", r.x + 6, r.y + 6, K.C_AMBER, 1)
        SCHRIFT.zeichnen(ziel, "ZEIT STEHT - SPAWNEN GEHT TROTZDEM" if self.zeit_stopp else "",
                         r.x + 60, r.y + 6, K.C_MUTED, 1)
        liste, optionen = self._spawner_flaechen()
        for z, rr in liste:
            if z[0] == "kopf":
                SCHRIFT.zeichnen(ziel, z[1], rr.x, rr.y + 1, K.C_MUTED_DK, 1)
                continue
            e = self.eintraege[z[1]]
            aktiv = z[1] == self._sp_nr
            if aktiv:
                pygame.draw.rect(ziel, (34, 24, 16), rr)
                if self._sp_fokus == "liste":
                    pygame.draw.rect(ziel, K.C_AMBER, (rr.x, rr.y, 2, rr.h))
            SCHRIFT.zeichnen(ziel, ui.kuerzen(e.name, rr.width - 12), rr.x + 6, rr.y + 1,
                             K.C_CREAM if aktiv else K.C_MUTED, 1)
        e = self.eintraege[self._sp_nr]
        SCHRIFT.zeichnen(ziel, ui.kuerzen(e.name, 136), r.x + 158, r.y + 22, K.C_AMBER, 1)
        w = self.werte(e)
        for i, (o, rr) in enumerate(optionen):
            aktiv = self._sp_fokus == "optionen" and i == self._sp_opt
            if aktiv:
                pygame.draw.rect(ziel, (34, 24, 16), rr)
            name, _werte, text = OPTIONEN[o]
            SCHRIFT.zeichnen(ziel, name, rr.x + 2, rr.y + 2,
                             K.C_CREAM if aktiv else K.C_MUTED, 1)
            SCHRIFT.zeichnen(ziel, ui.kuerzen(text(w[o]), 70), rr.right - 2, rr.y + 2,
                             K.C_AMBER if aktiv else K.C_CREAM, 1, ausrichtung="rechts")
        if not e.optionen:
            SCHRIFT.zeichnen(ziel, "KEINE EINSTELLUNGEN", r.x + 158, r.y + 36, K.C_MUTED_DK, 1)
        for i, text in enumerate(("ENTER / KLICK IN DIE WELT: SPAWNEN",
                                  "PFEILE: WAHL  TAB: EINSTELLUNGEN  4/ESC: ZU")):
            SCHRIFT.zeichnen(ziel, text, r.x + 6, r.bottom - 22 + i * 10, K.C_MUTED, 1)

    def _testmenue_zeichnen(self, ziel) -> None:
        r = self.MENUE
        ui.kasten(ziel, r, K.C_AMBER, (10, 8, 7), 4)
        SCHRIFT.zeichnen(ziel, "TESTMENÜ", r.x + 8, r.y + 9, K.C_AMBER, 1)
        SCHRIFT.zeichnen(ziel, "TAB: BEREICH  PFEILE: ZEILE / WERT  ENTER: LÖST AUS", r.right - 8, r.y + 9,
                         K.C_MUTED_DK, 1, ausrichtung="rechts")
        pygame.draw.line(ziel, (60, 44, 30), (r.x + 8, r.y + 22), (r.right - 8, r.y + 22))
        zeilen = self._menue_zeilen()
        nr, spannen = self._menue_aktive_spanne(zeilen)
        # Links die Bereiche, mit der Zahl ihrer Zeilen.
        for j, ((name, a, e), rr) in enumerate(zip(spannen, self._menue_reiter())):
            aktiv = j == nr
            if aktiv:
                pygame.draw.rect(ziel, (40, 28, 18), rr)
                pygame.draw.rect(ziel, K.C_AMBER, (rr.x, rr.y, 2, rr.h))
            SCHRIFT.zeichnen(ziel, name, rr.x + 7, rr.y + 5, K.C_AMBER if aktiv else K.C_MUTED, 1)
            SCHRIFT.zeichnen(ziel, str(e - a), rr.right - 5, rr.y + 5, K.C_MUTED_DK, 1,
                             ausrichtung="rechts")
        x_trenn = r.x + 122
        pygame.draw.line(ziel, (60, 44, 30), (x_trenn, r.y + 28), (x_trenn, r.bottom - 22))
        for i, ((schluessel, name, wert), rr) in enumerate(zip(zeilen, self._menue_flaechen())):
            if rr.w <= 0:
                continue
            aktiv = i == self._tm_zeile
            if aktiv:
                pygame.draw.rect(ziel, (34, 24, 16), rr)
                pygame.draw.rect(ziel, K.C_AMBER, (rr.x, rr.y, 2, rr.h))
            ty = rr.y + max(1, (rr.h - 7) // 2)
            SCHRIFT.zeichnen(ziel, name, rr.x + 6, ty, K.C_CREAM if aktiv else K.C_MUTED, 1)
            SCHRIFT.zeichnen(ziel, wert, rr.right - 4, ty,
                             K.C_AMBER if aktiv else K.C_CREAM, 1, ausrichtung="rechts")
        hilfe = ""
        schluessel = zeilen[max(0, min(len(zeilen) - 1, self._tm_zeile))][0]
        for art, _n, text in GOTT_ARTEN:
            if schluessel == "gott:" + art:
                hilfe = text
        if hilfe:
            SCHRIFT.zeichnen(ziel, hilfe, r.centerx, r.bottom - 12, K.C_TEAL, 1,
                             ausrichtung="mitte")
