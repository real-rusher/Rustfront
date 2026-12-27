"""
DUSTFRONT - Zwischensequenzen im Mehrspieler (seit 0.34.225)
============================================================

Wo die Szenen (sequenz.py) in eine Runde hineinpassen, ohne sie zu stoeren:

* **Auftakt**, vor der ersten Sekunde. Die Runde ist schon gebaut, der
  Gastgeber rechnet aber noch nicht: er sagt allen, welche Szene laeuft
  (`au` in der Weltmeldung), jeder spielt sie bei sich, und wer fertig ist
  oder ueberspringt, meldet das ({"t": "auftakt"}). Sind alle durch, geht es
  los - spaetestens nach K.SEQUENZ["auftakt_hoechstens"]. So startet niemand
  frueher als der andere.
* **Schluss**, nach der Runde. Jeder sieht seinen eigenen (Sieg, Niederlage,
  Podest), und der Gastgeber haelt die Uhr der Siegtafel an, solange jemand
  noch zuschaut ({"t": "szene"}).
* **Funkbild**, mitten im Gefecht. Ein kleines Fenster am Rand mit einer Zeile,
  die hilft (Boss, Atomschlag, letzte Welle ...). Es haelt nichts an und kostet
  fast nichts: ein vergroessertes Bild, keine zweite Welt.

Ob und wie oft, sagt die Einstellung ZWISCHENSEQUENZEN: AN, NUR NEUE (jede
Szene einmal) oder AUS. Die Funkbilder haben ihren eigenen Schalter.
"""

from __future__ import annotations

import math
import random

import pygame

from . import art_figuren as figuren
from . import config as K
from . import laden
from .font import SCHRIFT

_S = K.SEQUENZ

# Funkbilder: Kennung -> (Bild, Vergroesserung, wer spricht, Zeile). Die Zeile
# sagt, was zu tun ist - die Ansage oben sagt schon, was passiert.
FUNKBILDER = {
    "koloss": ("boss_koloss", 2.0, "KOLOSS", "LANGSAM, ABER ER STAMPFT. DECKUNG HILFT NICHT, ABSTAND SCHON."),
    "mutter": ("boss_mutter", 2.0, "MUTTER", "SIE RUFT IMMER NEUE RENNER. ERST SIE, DANN DIE BRUT."),
    "brandstifter": ("boss_brandstifter", 2.0, "BRANDSTIFTER",
                     "ER WIRFT FEUER DORTHIN, WO IHR STEHT. BLEIBT IN BEWEGUNG."),
    "atom": ("figur:funker", 2.6, "FUNK", "RAUS AUS DEM ROTEN KREIS. MAUERN HELFEN NICHT."),
    "heli_ruf": ("figur:fallschirmjaeger", 2.6, "PILOTIN", "BIN UNTERWEGS. HALTET MIR DEN PLATZ FREI."),
    "heli_da": ("figur:fallschirmjaeger", 2.6, "PILOTIN", "ICH STEHE. ICH WARTE NICHT EWIG. ALLE REIN!"),
    "mech_da": ("figur:panzerfahrer", 2.6, "MECHANIKER", "ER GEHÖRT DEM, DER ZUERST DRINSITZT. LAUFT!"),
    "kolonne": ("figur:funker", 2.6, "SPÄHER", "ZIELE SIND MARKIERT. KEINES DARF DAS DEPOT ERREICHEN."),
    "ziel_weg": ("figur:funker", 2.6, "SPÄHER", "TREFFER BESTÄTIGT. WEITER ZUM NÄCHSTEN."),
    "durchbruch": ("figur:grenadier", 2.6, "WACHE", "SIE SIND IM LAGER! ALLE ZURÜCK ZUM KOMMANDOSTAND."),
    "letzte_welle": ("figur:grenadier", 2.6, "WACHE", "DAS IST DIE LETZTE. ALLES RAUS, WAS WIR HABEN."),
    "letzter": ("figur:sanitaeter", 2.6, "FUNK", "DU BIST DER LETZTE, DER NOCH STEHT. HILF EINEM AUF ODER HALTE DURCH."),
}


def _waffe_von(k) -> str:
    """Was der Kaempfer gerade in der Hand hat ("" ohne)."""
    waffen, nr = getattr(k, "waffen", ()), getattr(k, "waffe", 0)
    name = waffen[nr] if waffen and 0 <= nr < len(waffen) else ""
    return name if name in K.WAFFEN else ""


def funkbild_bild(app, kennung: str):
    """Das vergroesserte Bild eines Funkbilds, einmal gebaut."""
    speicher = app.__dict__.setdefault("_funkbilder", {}) if hasattr(app, "__dict__") else {}
    fertig = speicher.get(kennung)
    if fertig is None:
        bild, faktor = FUNKBILDER[kennung][:2]
        if bild.startswith("figur:"):
            # Menschen nah heran: Helm und Schultern fuellen das Feld, der Lauf
            # ragt oben hinaus.
            skin = bild[6:]
            roh = app.bilder.gedreht(figuren.bildname(skin if skin in K.FIGUREN else "gefreiter", "", "sturm"), -78)
        else:
            roh = app.bilder.gedreht(bild, -90)
            roh = roh.subsurface(roh.get_bounding_rect()).copy()
            # Eingepasst: ein Koloss ist doppelt so breit wie die anderen.
            faktor = min(faktor, (_S["fenster"]["bild"] - 4) / max(1, max(roh.get_size())))
        fertig = pygame.transform.scale(roh, (max(1, int(roh.get_width() * faktor)),
                                              max(1, int(roh.get_height() * faktor))))
        speicher[kennung] = fertig
    return fertig


class SequenzTeil:
    """Haengt an Gefecht. Klassenwerte statt __init__: Testmodus, Buehne und die
    Proben bauen ein Gefecht auf eigenen Wegen."""

    sequenzen_moeglich = True      # Testmodus und Buehne: keine Szene vor oder nach "Runden"
    funkbild_moeglich = True       # die Buehne einer Szene zeigt keine Funkbilder

    auftakt = None                 # [nr, kennung, rest, wie viele noch zuschauen]
    _auftakt_nr = 0
    _auftakt_gesehen = 0           # beim Gast: welcher Auftakt schon lief
    _auftakt_zuletzt = ""
    _auftakt_durch = frozenset()   # beim Gastgeber: wer fertig ist

    _sz = None                     # der laufende Abspieler
    _sz_art = ""                   # "auftakt" | "ende"
    _ende_plan = None              # [Sekunden bis zur Szene, Liste, Lage, Wort, Farbe]
    _ende_schauen = frozenset()    # beim Gastgeber: welche Gaeste ihre Schlussszene noch sehen
    _ende_seit = 0.0

    _fb = None                     # [Kennung, Alter, Zeile]
    _fb_warte = ()
    _fb_stand = None

    # ── Einstellungen ───────────────────────────────────────────────
    def _sequenz_wunsch(self) -> str:
        if not self.sequenzen_moeglich:
            return "aus"
        try:
            return str(self.app.opt["zwischensequenzen"])
        except (KeyError, TypeError, AttributeError):
            return "aus"

    def _sequenz_zeigen(self, kennung: str) -> bool:
        """Will dieser Rechner die Szene sehen?"""
        wunsch = self._sequenz_wunsch()
        if wunsch == "aus":
            return False
        if wunsch == "neu":
            from . import sequenz
            return kennung not in sequenz.gesehen(self.app.opt)
        return True

    # ── Auftakt ─────────────────────────────────────────────────────
    def _auftakt_waehlen(self) -> str:
        """Welche Szene vor diese Runde passt: erst die der Spielart, dann die
        der Karte, wenn sie noch neu sind; danach reihum."""
        from . import sequenz
        sequenz.laden()
        gesehen = sequenz.gesehen(self.app.opt)
        passend = ([s.kennung for s in sequenz.der_gruppe("spielart") if s.fuer == self.modus]
                   + [s.kennung for s in sequenz.der_gruppe("karte") if s.fuer == self.karte])
        neu = [k for k in passend if k not in gesehen]
        if neu:
            return neu[0]
        if self._sequenz_wunsch() == "neu":
            return ""
        alle = [k for k in passend + [s.kennung for s in sequenz.der_gruppe("karte") if not s.fuer]
                if k != self._auftakt_zuletzt]
        return random.choice(alle) if alle else ""

    def auftakt_beginnen(self) -> None:
        """Beim Gastgeber, gleich nach dem Start einer geplanten Runde. Ob es
        einen Auftakt gibt, sagt seine Einstellung: er haelt alle auf."""
        if not self.ist_gastgeber or self.in_lobby or self._sequenz_wunsch() == "aus":
            return
        kennung = self._auftakt_waehlen()
        if not kennung:
            return
        self._auftakt_nr += 1
        self._auftakt_zuletzt = kennung
        self._auftakt_durch = set()
        self.auftakt = [self._auftakt_nr, kennung, float(_S["auftakt_hoechstens"]), 1]
        self._sz_starten([kennung], "auftakt")

    def _auftakt_schritt(self, dt: float) -> bool:
        """Gastgeber: wartet die Runde noch? Rechnet solange nichts."""
        if self.auftakt is None:
            return False
        if self._sz is None:
            self._auftakt_durch.add(0 if self.ich is None else self.ich.nummer)
        offen = {k.nummer for k in self.kaempfer.values()
                 if not getattr(k, "ist_bot", False)} - set(self._auftakt_durch)
        self.auftakt[2] -= dt
        self.auftakt[3] = len(offen)
        if offen and self.auftakt[2] > 0.0:
            return True
        self._auftakt_ende()
        return False

    def _auftakt_ende(self) -> None:
        self.auftakt = None
        if self._sz_art == "auftakt":
            self._sz_weg()

    def _auftakt_meldung(self):
        """Fuer die Weltmeldung: Nummer, Szene, Sekunden, wie viele noch schauen."""
        if self.auftakt is None:
            return None
        nr, kennung, rest, offen = self.auftakt
        return [nr, kennung, int(math.ceil(max(0.0, rest))), offen]

    def _auftakt_lesen(self, au) -> None:
        """Beim Gast: was der Gastgeber zum Auftakt sagt."""
        if au is None:
            if self.auftakt is not None:
                self._auftakt_ende()
            return
        try:
            nr, kennung, rest, offen = int(au[0]), str(au[1])[:32], float(au[2]), int(au[3])
        except (TypeError, ValueError, IndexError):
            return
        self.auftakt = [nr, kennung, rest, offen]
        if nr == self._auftakt_gesehen:
            return
        self._auftakt_gesehen = nr
        from . import sequenz
        if sequenz.laden().get(kennung) is not None and self._sequenz_zeigen(kennung):
            self._sz_starten([kennung], "auftakt")
        else:
            self._auftakt_fertig_melden()

    def _auftakt_fertig_melden(self) -> None:
        if not self.ist_gastgeber and self.gast is not None and self.gast.offen:
            self.gast.senden({"t": "auftakt", "nr": self._auftakt_gesehen})

    # ── Schluss ─────────────────────────────────────────────────────
    def _ich_gewonnen(self) -> bool:
        """Hat dieser Rechner gewonnen? (Ton und Schlussszene fragen dasselbe.)"""
        if self.mit_teams and self.ich is not None:
            return self.sieger_team >= 0 and self.ich.team == self.sieger_team
        if (self.ich is not None and self.gewonnen and self.kaempfer
                and not self.regeln["revive"]):
            bester = max(k.abschuesse for k in self.kaempfer.values())
            fuehrende = [k for k in self.kaempfer.values() if k.abschuesse == bester]
            return len(fuehrende) == 1 and fuehrende[0] is self.ich
        return bool(self.gewonnen)

    def podest_daten(self) -> list:
        """Die besten drei fuer das Podest, wie sequenz_ende sie braucht."""
        raus = []
        for z in self._tafel_zeilen()[:3]:
            k = self.kaempfer.get(z["nummer"])
            waffe = z["waffe"] or _waffe_von(k)
            n = z["abschuesse"]
            raus.append(dict(
                name=str(z["name"])[:16], team=z["team"],
                skin=figuren.saeubern(getattr(k, "skin", "")) or "gefreiter",
                waffe=waffe if waffe in K.WAFFEN else "sturm",
                titel=laden.titel_text(getattr(k, "zier_titel", "") or ""),
                auftritt=getattr(k, "zier_auftritt", "") or "",
                wert="%d ABSCHUSS" % n if n == 1 else "%d ABSCHÜSSE" % n))
        return raus

    def _ende_auswahl(self) -> tuple:
        """(Szenen, Wort, Farbe) fuer den Schluss auf diesem Rechner."""
        from . import sequenz
        jeder_gegen_jeden = not self.mit_teams and not self.regeln["revive"] and not self.regeln.get("koop")
        leute = self._tafel_zeilen()
        if jeder_gegen_jeden:
            wort, farbe = ("SIEG", K.C_AMBER) if self._ich_gewonnen() else ("RUNDE VORBEI", K.C_CREAM)
            return ([sequenz.waehlen("podest")] if len(leute) > 1 else []), wort, farbe
        if self.mit_teams and self.sieger_team < 0:
            gruppe, wort, farbe = "remis", "UNENTSCHIEDEN", K.C_CREAM
        elif self._ich_gewonnen():
            gruppe, wort, farbe = "sieg", "SIEG", K.C_AMBER
        else:
            gruppe, wort, farbe = "niederlage", "NIEDERLAGE", K.C_RED
        liste = [sequenz.waehlen(gruppe)]
        # Das Podest dazu nur nach laengeren Runden mit genug Leuten: nach zwei
        # Minuten will man weiterspielen und keine Siegerehrung.
        if len(leute) >= 3 and self._rundenzeit >= _S["podest_ab"]:
            liste.append(sequenz.waehlen("podest"))
        return liste, wort, farbe

    def schluss_beginnen(self) -> None:
        """Nach der Endmeldung, auf jedem Rechner fuer sich."""
        self._ende_seit = 0.0
        if self.in_lobby or self._sequenz_wunsch() == "aus":
            return
        from . import sequenz
        sequenz.laden()
        liste, wort, farbe = self._ende_auswahl()
        liste = [k for k in liste if k and self._sequenz_zeigen(k)]
        if not liste:
            return
        ich = self.ich
        lage = {"karte": self.karte, "sieger": self.sieger_team, "mit_teams": self.mit_teams,
                "podest": self.podest_daten()}
        if ich is not None:
            lage["ich"] = dict(name=ich.name, team=ich.team, skin=figuren.saeubern(ich.skin) or "gefreiter",
                               waffe=_waffe_von(ich) or "sturm")
        self._ende_plan = [float(_S["schluss_wort"]), liste, lage, wort, farbe]
        self._schauen_melden(True)

    def _schauen_melden(self, an: bool) -> None:
        if not self.ist_gastgeber and self.gast is not None and self.gast.offen:
            self.gast.senden({"t": "szene", "an": 1 if an else 0})

    def _schluss_haelt(self, dt: float) -> bool:
        """Gastgeber: schaut noch jemand seine Schlussszene? Dann steht die Uhr
        der Siegtafel - hoechstens K.SEQUENZ["ende_hoechstens"] lang."""
        self._ende_seit += dt
        dabei = set(self._ende_schauen) & set(self.kaempfer)
        return (self._ende_seit < _S["ende_hoechstens"]
                and (bool(dabei) or self._ende_plan is not None or self._sz_art == "ende"))

    # ── Abspielen ───────────────────────────────────────────────────
    def _sz_starten(self, liste, art: str, lage: dict | None = None) -> None:
        from .sequenz import Abspieler
        self._sz_weg()
        ich = self.ich
        if lage is None:
            lage = {"karte": self.karte}
            if ich is not None:
                lage["ich"] = dict(name=ich.name, team=ich.team,
                                   skin=figuren.saeubern(ich.skin) or "gefreiter", waffe="sturm")
        self._sz = Abspieler(self.app, liste, lage)
        self._sz_art = art
        self._fb, self._fb_warte = None, ()

    def _sz_weg(self) -> None:
        sz, self._sz = self._sz, None
        self._sz_art = ""
        if sz is None:
            return
        from . import sequenz
        sz.abbrechen()
        sequenz.gesehen_merken(self.app.opt, sz.gesehen + ([sz.kennung] if sz.kennung else []))
        # Die Buehne war eine ganze Welt: jetzt aufraeumen, nicht im Gefecht.
        self.app.speicher_bald = True
        takt_neu = getattr(self.app, "takt_neu", None)
        if takt_neu is not None:
            takt_neu()

    def sequenz_schritt(self, dt: float) -> None:
        """In jedem Schritt, vor der Runde (Gefecht.schritt)."""
        if self._ende_plan is not None:
            if not self.vorbei:
                self._ende_plan = None      # schon die naechste Runde
                self._schauen_melden(False)
            else:
                self._ende_plan[0] -= dt
                if self._ende_plan[0] <= 0.0:
                    _rest, liste, lage, _wort, _farbe = self._ende_plan
                    self._ende_plan = None
                    self._sz_starten(liste, "ende", lage)
        if self._sz is None:
            return
        if self._sz_art == "ende" and not self.vorbei:
            self._sz_weg()                  # der Gastgeber hat weitergeschaltet
            self._schauen_melden(False)
            return
        self._sz.schritt(dt)
        if self._sz.fertig:
            art = self._sz_art
            self._sz_weg()
            if art == "auftakt":
                self._auftakt_fertig_melden()
            else:
                self._schauen_melden(False)

    @property
    def sequenz_haelt(self) -> bool:
        """Steht die eigene Figur still, weil eine Szene laeuft oder die Runde
        noch auf die anderen wartet? (Gefecht.pausiert)"""
        return self._sz is not None or self.auftakt is not None

    def sequenz_ereignis(self, ev) -> bool:
        """Solange eine Szene laeuft, gehoeren alle Tasten ihr."""
        if self._sz is not None:
            self._sz.ereignis(ev)
            return True
        if self._ende_plan is not None and ev.type == pygame.KEYDOWN and ev.key in (
                pygame.K_SPACE, pygame.K_RETURN, pygame.K_ESCAPE):
            # Schon beim grossen Wort weggedrueckt: gleich die Siegtafel.
            self._ende_plan = None
            self._schauen_melden(False)
            return True
        return False

    def sequenz_zeichnen(self, ziel, alpha: float) -> bool:
        """Die Szene statt der Welt. False: es laeuft keine."""
        if self._sz is None:
            return False
        self._sz.zeichnen(ziel, alpha)
        return True

    def schluss_wort_zeichnen(self, ziel) -> bool:
        """Zwischen dem letzten Schuss und der Schlussszene: ein grosses Wort."""
        if self._ende_plan is None:
            return self._sz_art == "ende"
        rest, _l, _lage, wort, farbe = self._ende_plan
        t = max(0.0, min(1.0, 1.0 - rest / _S["schluss_wort"]))
        schatten = pygame.Surface((K.GAME_W, K.GAME_H), pygame.SRCALPHA)
        schatten.fill((0, 0, 0, int(150 * min(1.0, t * 2.0))))
        ziel.blit(schatten, (0, 0))
        h = int(34 * min(1.0, t * 5.0))
        y = K.GAME_H // 2
        ziel.fill((8, 7, 6), (0, y - h, K.GAME_W, h * 2))
        ziel.fill(farbe, (0, y - h - 1, K.GAME_W, 1))
        ziel.fill(farbe, (0, y + h, K.GAME_W, 1))
        if h > 20:
            SCHRIFT.zeichnen(ziel, wort, K.GAME_W // 2, y - 14, farbe, 4, ausrichtung="mitte")
        return True

    def auftakt_warten_zeichnen(self, ziel) -> None:
        """Selbst schon fertig, aber die Runde wartet noch auf andere."""
        if self.auftakt is None or self._sz is not None:
            return
        _nr, _k, rest, offen = self.auftakt
        y = K.GAME_H // 2 - 22
        ziel.fill((8, 7, 6), (0, y, K.GAME_W, 44))
        ziel.fill(K.C_AMBER, (0, y, K.GAME_W, 1))
        ziel.fill(K.C_AMBER, (0, y + 43, K.GAME_W, 1))
        SCHRIFT.zeichnen(ziel, "GLEICH GEHT ES LOS", K.GAME_W // 2, y + 8, K.C_CREAM, 2, ausrichtung="mitte")
        wer = "EINER SIEHT" if offen == 1 else "%d SEHEN" % offen
        SCHRIFT.zeichnen(ziel, "%s NOCH DEN VORSPANN - HÖCHSTENS %d S" % (wer, int(math.ceil(max(0.0, rest)))),
                         K.GAME_W // 2, y + 28, K.C_MUTED, 1, ausrichtung="mitte")

    # ── Funkbilder ──────────────────────────────────────────────────
    def funkbild(self, kennung: str, zeile: str = "") -> None:
        """Ein Funkbild zeigen; laeuft schon eines, wartet es (hoechstens zwei)."""
        # Die eigene Musik merkt sich den Anlass auch, wenn Funkbilder aus sind.
        from . import musiklagen
        musiklagen.funk_merken(self, kennung)
        if kennung not in FUNKBILDER or not self.funkbild_moeglich:
            return
        try:
            if not self.app.opt["funkbilder"]:
                return
        except (KeyError, TypeError, AttributeError):
            return
        eintrag = [kennung, 0.0, zeile or FUNKBILDER[kennung][3]]
        if self._fb is None:
            self._fb = eintrag
            self.app.klaenge.spielen("menue", 0.5)
        elif len(self._fb_warte) < 2 and kennung not in [self._fb[0]] + [e[0] for e in self._fb_warte]:
            self._fb_warte = tuple(self._fb_warte) + (eintrag,)

    def funkbild_schritt(self, dt: float) -> None:
        """Beobachten, was beide Seiten sehen (Gastgeber und Gast gleich), und
        das laufende Fenster altern lassen."""
        F = _S["fenster"]
        if self._fb is not None:
            self._fb[1] += dt
            if self._fb[1] >= F["dauer"]:
                self._fb = None
                if self._fb_warte:
                    naechstes, self._fb_warte = self._fb_warte[0], self._fb_warte[1:]
                    self._fb = naechstes
                    self.app.klaenge.spielen("menue", 0.5)
        if not self.funkbild_moeglich:
            return
        if self.vorbei or self.in_lobby:
            self._fb, self._fb_warte, self._fb_stand = None, (), None
            return
        stand = (self._funk_boss(), len(getattr(self, "atomschlaege", ()) or ()), self._funk_letzter())
        alt, self._fb_stand = self._fb_stand, stand
        if alt is None:
            return
        if stand[0] and stand[0] != alt[0]:
            self.funkbild(stand[0])
        if stand[1] > alt[1]:
            self.funkbild("atom")
        if stand[2] and not alt[2]:
            self.funkbild("letzter")

    def _funk_boss(self) -> str:
        if self.ist_gastgeber:
            b = self.boss
            return b.art if b is not None and b.lebt and b.art in K.BOSSE else ""
        for eintrag in self._fremde_gegner:
            if K.ist_boss(eintrag[4]):
                return str(eintrag[4])
        return ""

    def _funk_letzter(self) -> bool:
        """Steht von der eigenen Seite nur noch man selbst? Nur, wo niemand
        einfach wieder einsteigt (VERSUS und die Koop-Runden)."""
        ich = self.ich
        if ich is None or not ich.lebt or ich.am_boden:
            return False
        if not (self.regeln["runden"] or self.regeln["revive"]):
            return False
        meine = [k for k in self.kaempfer.values() if not self.mit_teams or k.team == ich.team]
        return len(meine) >= 3 and all(k is ich or not k.lebt or k.am_boden for k in meine)

    def funkbild_zeichnen(self, ziel) -> None:
        if self._fb is None or self.menue is not None:
            return
        # Im Fahrzeug steht rechts die Konsole: dann links daneben.
        rand = K.KONSOLE["rechts_breite"] + 10 if self._mein_wagen() is not None else 6
        funkbild_malen(self.app, ziel, *self._fb, rand=rand)


_RASTER: dict = {}


def _raster(groesse) -> pygame.Surface:
    """Die Zeilen eines alten Bildschirms, einmal gebaut."""
    s = _RASTER.get(tuple(groesse))
    if s is None:
        s = _RASTER[tuple(groesse)] = pygame.Surface(groesse, pygame.SRCALPHA)
        for y in range(0, groesse[1], 3):
            s.fill((0, 0, 0, 84), (0, y, groesse[0], 1))
    return s


def funkbild_malen(app, ziel, kennung: str, alter: float, zeile: str, rand: int = 6) -> None:
    """Das Fenster am rechten Rand (`rand` Pixel davor): links das Bild mit
    Rauschen, rechts der Text, der sich schreibt. Faehrt herein und hinaus."""
    F = _S["fenster"]
    b, h, feld = F["breite"], F["hoehe"], F["bild"]
    rein = min(1.0, alter / F["rein"])
    raus = min(1.0, max(0.0, (F["dauer"] - alter) / F["rein"]))
    auf = min(rein, raus)
    auf = auf * auf * (3 - 2 * auf)
    x, y = int(K.GAME_W - (b + rand) * auf), F["oben"]
    _bild, _f, wer, _z = FUNKBILDER[kennung]
    boss = kennung in K.BOSSE
    farbe = K.C_RED if boss or kennung in ("atom", "durchbruch", "letzter") else K.C_AMBER
    ziel.fill((10, 9, 8), (x, y, b, h))
    # Das Bildfeld: schraege Streifen, die ziehen, davor die Figur, die atmet.
    rahmen = pygame.Rect(x + 3, y + 3, feld, h - 6)
    ziel.fill((34, 26, 20) if boss else (24, 30, 28), rahmen)
    alt = ziel.get_clip()
    ziel.set_clip(rahmen.clip(alt))
    schritt = int(alter * 26) % 16
    for i in range(-h, feld + h, 16):
        sx = rahmen.x + i + schritt
        pygame.draw.line(ziel, (48, 34, 26) if boss else (32, 42, 38), (sx, rahmen.bottom), (sx + h, rahmen.y), 5)
    figur = funkbild_bild(app, kennung)
    wackeln = math.sin(alter * 7.0) * (1.6 if boss else 0.8)
    tiefer = 0 if boss else 8           # bei Menschen ragt oben der Lauf hinaus
    ziel.blit(figur, (rahmen.centerx - figur.get_width() // 2 + int(round(math.sin(alter * 3.1) * 1.4)),
                      rahmen.centery - figur.get_height() // 2 + tiefer + int(round(wackeln))))
    # Bildrauschen: am Anfang stark, dann nur noch ab und zu eine Zeile.
    rausch = random.Random(int(alter * 24) * 31 + len(kennung))
    staerke = max(0.0, 1.0 - alter / 0.45)
    for _ in range(int(2 + 22 * staerke)):
        ry = rausch.randrange(rahmen.y, rahmen.bottom)
        if staerke > 0.0 or rausch.random() < 0.3:
            grau = rausch.randrange(60, 170)
            ziel.fill((grau, grau, grau), (rahmen.x + rausch.randrange(-10, feld), ry, rausch.randrange(8, 40), 1))
    ziel.blit(_raster(rahmen.size), rahmen)
    ziel.set_clip(alt)
    pygame.draw.rect(ziel, farbe, (x, y, b, h), 1)
    pygame.draw.line(ziel, farbe, (rahmen.right + 2, y + 3), (rahmen.right + 2, y + h - 4))
    tx = rahmen.right + 8
    SCHRIFT.zeichnen(ziel, wer, tx, y + 6, farbe, 1)
    if int(alter * 3) % 2 == 0:
        ziel.fill(K.C_RED, (x + b - 9, y + 7, 4, 4))
    gezeigt = zeile[:max(0, int((alter - F["rein"]) * F["zeichen_je_s"]))]
    from .menues import _umbrechen
    # Umgebrochen wird die ganze Zeile, sonst springen Woerter beim Schreiben.
    rest = len(gezeigt)
    for i, teil in enumerate(_umbrechen(zeile, b - feld - 18)[:5]):
        if rest <= 0:
            break
        SCHRIFT.zeichnen(ziel, teil[:rest], tx, y + 18 + i * 10, K.C_CREAM, 1)
        rest -= len(teil) + 1
