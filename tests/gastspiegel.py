# -*- coding: utf-8 -*-
"""
Gastspiegel: sieht, hoert und kann der Gast dasselbe wie der Gastgeber?
=======================================================================

Gewuenscht: "es kommen naemlich pro Version immer mehrere neue [Gastfehler],
die ich erst nach Stunden Playtesting finde". Die Gastprobe (gastprobe.py)
stellt einen gemeldeten Fehler nach; der Spiegel sucht selbst:

* **Stand** (`_vergleichen`): bei jeder n-ten Weltmeldung haelt der
  Gastgeber fest, was in seinen Figuren, Wagen und im Gefecht steht. Hat der
  Gast genau diese Meldung uebernommen, muss dasselbe bei ihm stehen. Geprueft
  wird, was beim **Zeichnen gelesen** wird (`Leser`) - ein neues Feld, das die
  Anzeige benutzt und das nicht uebertragen wird, faellt von selbst auf.
* **Bild** (`standbild`): die Welt steht still, der Gast hat den letzten
  Stand. Dann zeichnet der Gastgeber das Bild *aus den Augen des Gasts* und
  der Gast sein eigenes. Jede Schrift und jeder Bildteil muss gleich sein.
* **Wirkung** (`Merkliste`, `_klang`): jeder Klang und jede Stelle im Code,
  die beim Gastgeber einen Effekt erzeugt, muss es auch beim Gast tun.
* **Rollentausch** (`rolle_spielen`): dieselbe Handlung einmal als Gastgeber
  und einmal als Gast - Hinweise, Klaenge und Folgen muessen dieselben sein.

Was sich unterscheiden **darf**, steht in ERLAUBT_*, jedes mit Grund.
"""

from __future__ import annotations

import collections
import json
import os
import random
import re
import sys

import pygame

from dustfront import config as K
from dustfront import entities as ENT
from dustfront import netz
from dustfront import regeln as R
from dustfront import schlaege
from dustfront import world as W
from dustfront.fahrzeug import Buggy
from dustfront.mehrspieler import Gefecht, Kaempfer
from dustfront.testmodus import Testmodus

import gastprobe


# ══════════════════════════════════════════════════════════════════
# Erlaubte Unterschiede - jeder mit Grund
# ══════════════════════════════════════════════════════════════════

# Felder, die beim Zeichnen gelesen werden und beim Gast anders sein duerfen.
# Ob das **Bild** trotzdem stimmt, prueft das Standbild.
_SELBST = "jede Seite legt die Bilder zwischen zwei Meldungen selbst"
ERLAUBT_FIGUR: dict = {
    "fraktion": "nur fuer die Trefferabfrage; gezeichnet wird nur, ob es \"feind\" ist",
    "vorher": _SELBST, "tempo": _SELBST,
    "will": "liest nur die eigene Zielhilfe, und der Gast ist da eine Leitung weiter (test_spiel, 0.34.235)",
    "ziel": "der Gast kennt nur den Blickwinkel der anderen; seinen eigenen Zeiger hat er selbst",
    "fahrzeug": "beim Gast steht der Fahrer am Wagen (fahrer_nummer)",
    "mitfahrt": "beim Gast steht der Platz in der Meldung (im_fahrzeug, besetzt_mit)",
    "_zeichen_fest": "nur fuer die Dauer eines Bildes gesetzt",
}
ERLAUBT_WAGEN: dict = {
    "vorher": _SELBST, "tempo": _SELBST,
    "geschw": "beim Gast aus zwei Meldungen gemessen, nur zum Weiterrollen",
    "nur_bild": "genau das unterscheidet die Seiten", 
    "ph_links": "Ketten und Beine laufen auf jeder Seite aus dem Tempo", "ph_rechts": "ebenso",
    "_rotor_w": "der Rotor dreht auf jeder Seite selbst", "_rotor_n": "ebenso",
    "kennung": "beim Gast steht die Nummer des Gastgebers in netz_kennung",
    "fahrer": "beim Gast als fahrer_nummer", "_mitfahrer": "beim Gast als besetzt_mit",
    "_zeichen_fest": "nur fuer die Dauer eines Bildes gesetzt",
}
ERLAUBT_GEFECHT: dict = {
    "ich": "jeder ist ein anderer", "_ziel_zuletzt": "der eigene Zeiger",
    "_fremde_beute": "der Gastgeber zeichnet die Wesen selbst", "_fremde_gegner": "ebenso",
    "_fremde_schuesse": "ebenso", "_fremde_geraete": "ebenso", "_fremde_blitze": "ebenso",
    "_geraete_blitze": "ebenso", "_schuss_mehr": "ebenso",
    "hinweis": "gilt nur dem, der ihn liest - prueft der Rollentausch und das Standbild (Texte)",
    "blick": "die Ebene, auf die die eigene Kamera schaut", "blick_hoehe": "ebenso",
    "obere_zeigen": "eigene Einstellung", "_gruppe_zuletzt": "die eigene Waffenleiste",
    "_fahrhinweis_rest": "zaehlt fuer die eigene Figur", "_gast_halten_gesehen": "gibt es nur beim Gast",
    "_fb": "Funk an die eigene Figur (DU BIST DER LETZTE) oder eigene Uhr", "kv_laenge": "nur zum Rechnen beim Gastgeber",
    "_ueberfluege_gast": "beim Gastgeber _ueberfluege",
    "coins_runde": "jeder verdient seine eigenen Coins, nach seiner eigenen Rundenzeit (test_spiel, 0.34.236)",
    "_werkzeug_an": "in der Hand hat jeder nur seine eigene Faehigkeit (werkzeug.py)",
    "_feuer_sperre": "die eigene Maustaste, bis sie losgelassen ist",
    "_kamera_versatz": "jeder hat seine Kamera", "kamera": "jeder hat seine", "hud": "jeder hat seine",
}
# Was nur die eigene Figur betrifft: bei anderen Figuren braucht es der Gast nicht.
NUR_ICH = {"tod_info", "magazin", "vorrat", "modi", "anlauf", "waffen", "waffe", "nachladen_rest"}
# Laufende Uhren: um so viel darf der Gast daneben liegen (Leitung, Meldetakt).
SPIELRAUM = {"marken": 0.6, "einschlaege": 1.1, "hoehe": 1.1, "kanone_winkel": 1.1, "_uhr": 0.11,
             "_zeit": 5.0,     # beim Standbild laeuft nur der Gast weiter
              "boost_vorrat": 1.1, "anteil": 0.012, "winkel": 0.2,
             "fortschritt": 0.17, "kopf": 25.0, "rohr_rel": 25.0, "hub": 12.0, "hilf_zeit": 0.25}      # laufen beim Gast nach
ERLAUBT_KLANG: dict = {"herzschlag": "das eigene Leben: jeder hoert nur seinen"}
ERLAUBT_WIRKUNG: dict = {}
ERLAUBT_TEXT: dict = {}


# ══════════════════════════════════════════════════════════════════
# Mitschreiben
# ══════════════════════════════════════════════════════════════════

class Hoerer:
    """Die Klaenge eines Rechners: nichts toent, alles wird notiert."""

    def __init__(self, echt) -> None:
        self.__dict__["_echt"] = echt
        self.versatz = 0.0
        self.daempfung = 0.0
        self.liste: list = []          # (Name, Lautstaerke)
        self.tippt = False             # gerade aus Gefecht._klang heraus

    def __getattr__(self, name):
        return getattr(self.__dict__["_echt"], name)

    def spielen(self, name, lautstaerke: float = 1.0) -> None:
        if lautstaerke > 0.0:
            self.liste.append((str(name), float(lautstaerke), self.tippt))

    def ton_spielen(self, ton, lautstaerke: float = 1.0) -> None:
        self.liste.append(("(ton)", float(lautstaerke), False))

    def daempfung_setzen(self, wert) -> None:
        self.daempfung = float(wert)

    def dumpf_nachziehen(self) -> bool:
        return False

    def dumpf_vorbereiten(self) -> None:
        pass


HILFSNAMEN = {"wolke", "append", "extend", "_dazu", "lichtblitz", "<listcomp>", "<genexpr>", "_neu", "_fx", "aufschlagstaub", "_aufschrift_melden", "aufschrift"}

# Die Zeichenhelfer in effekte.py: wer sie ruft, zaehlt. Sonst laege der Rauch
# einer brennenden Kiste (beide Seiten) mit dem einer Explosion in einem Topf.
HILFSEFFEKTE = {"_teilchen_wolke", "rauch", "feuer", "blitz", "funken", "brockenwurf", "fetzen",
                "staubstoss", "spritzer", "staubwand", "_teile"}


# Was sich selbst beim Gastgeber meldet (dustfront/gastwirkung.py).
# Diese Klaenge wuerfelt jede Seite fuer sich (world.schussknall): sie
# muessen kommen, aber nicht gleich oft.
WUERFELKLANG = {"flammenwerfer"}

# Was der Gast an anderer Stelle selbst nachbaut: Stelle beim Gastgeber ->
# Stelle beim Gast. Fehlt die beim Gast, ist es trotzdem ein Fund.
GEGENSTUECK = {"entities._aufschlag": "mehrspieler._aufsetzen_erkennen"}

MELDER = {"wolke", "aufschlagstaub", "huelse_werfen", "schneespur", "anschlag", "spritzer"}


def _gemeldet(szene) -> bool:
    """Geht das, was der Gastgeber gerade hinlegt, von selbst an die Gaeste?"""
    if not szene.ist_gastgeber:
        return False
    if szene._in_wirkung:
        return True
    if szene.welt.beidseitig:
        return False
    f = sys._getframe(3)
    while f is not None:
        name = f.f_code.co_name
        if name in MELDER or name == "_aufschrift_melden":
            return True
        f = f.f_back
    return False


def _stelle(tiefe: int = 2) -> str:
    """Welche Funktion den Effekt erzeugt - ohne die reinen Helfer."""
    f = sys._getframe(tiefe)
    letzte = ""
    while f is not None:
        name = f.f_code.co_name
        datei = os.path.basename(f.f_code.co_filename)[:-3]
        letzte = "%s.%s" % (datei, name)
        if (name not in HILFSNAMEN and datei != "gastspiegel"
                and not (datei == "effekte" and name in HILFSEFFEKTE)):
            if name == "explosion":
                return "%s:%s" % (letzte, f.f_locals.get("art"))
            return letzte
        f = f.f_back
    return letzte


class Merkliste(list):
    """Eine Effektliste der Welt, die sich merkt, wer etwas hineinlegt."""

    def __init__(self, inhalt, name: str, szene) -> None:
        super().__init__(inhalt)
        self.name, self.szene = name, szene

    def _merken(self, n: int = 1) -> None:
        if n:
            s = self.szene
            if _gemeldet(s):
                s.sp_gemeldet[(self.name, _stelle(3))] += n
            elif s.__dict__.get("sp_nach"):
                s.sp_nachgespielt[self.name] += n
            else:
                s.sp_wirkung[(self.name, _stelle(3))] += n

    def append(self, x) -> None:
        self._merken()
        super().append(x)

    def extend(self, xs) -> None:
        xs = list(xs)
        self._merken(len(xs))
        super().extend(xs)


# Listen der Welt, die Stand sind und kein Effekt - die prueft der Stand.
KEINE_WIRKUNG = {"ebenen", "wesen", "neue", "_gross", "kachel_log", "rauch", "feuer", "naegel", "gas",
                 "schneespuren"}


class Mitschnitt:
    """Vor Gefecht oder Testmodus gemischt: schreibt mit, was passiert."""

    spiegel = None                 # der Spiegel, wenn er laeuft

    def __init__(self, *a, **kw) -> None:
        self.sp_klang = collections.Counter()        # was die Welt ausgeloest hat (Name)
        self.sp_klang_orte: dict = {}
        self.sp_wirkung = collections.Counter()      # (Liste, Stelle)
        self.sp_gemeldet = collections.Counter()     # ebenso, geht von selbst an die Gaeste
        self.sp_nachgespielt = collections.Counter() # beim Gast aus einer Meldung entstanden (Liste)
        self.sp_eintraege = collections.Counter()    # Eintraege "wirkung": gesendet bzw. nachgespielt
        self.sp_dekal = collections.Counter()
        super().__init__(*a, **kw)

    # ---- Wirkung ------------------------------------------------------------
    def _wirkung_nachspielen(self, eintraege) -> None:
        self.sp_nach = True
        self._eintraege_zaehlen(eintraege)
        try:
            super()._wirkung_nachspielen(eintraege)
        finally:
            self.sp_nach = False

    def _eintraege_zaehlen(self, eintraege) -> None:
        for e in eintraege:
            art = str(e[0])
            self.sp_eintraege[art + ":" + str(e[4]) if art == "p" else art] += 1

    def _listen_wickeln(self) -> None:
        w = self.welt
        if w is None:
            return
        if "effekte_schritt" not in w.__dict__:
            # Er legt neue Listen an: gleich wieder einwickeln, sonst faellt
            # weg, was danach noch im selben Schritt entsteht.
            def schritt(dt, _w=w, _echt=w.effekte_schritt):
                _echt(dt)
                if self.welt is _w:
                    self._listen_wickeln()
            w.effekte_schritt = schritt
        for name, wert in list(w.__dict__.items()):
            if type(wert) is list and name not in KEINE_WIRKUNG and not name.startswith("_"):
                w.__dict__[name] = Merkliste(wert, name, self)

    def _klang(self, name, lautstaerke=1.0, pos=None, ebene=None) -> None:
        if self.spiegel is not None:
            self.spiegel.klang_vom(self, name, lautstaerke, pos, ebene)
        h = self.app.klaenge
        h.tippt = True
        try:
            super()._klang(name, lautstaerke, pos, ebene)
        finally:
            h.tippt = False

    def _blutfleck(self, *a, **kw) -> None:
        self.sp_dekal["blutfleck"] += 1
        super()._blutfleck(*a, **kw)

    def _brandfleck(self, *a, **kw) -> None:
        self.sp_dekal["brandfleck"] += 1
        super()._brandfleck(*a, **kw)

    def _krater(self, *a, **kw) -> None:
        self.sp_dekal["krater"] += 1
        super()._krater(*a, **kw)

    def _bild_dekal(self, name, *a, **kw) -> None:
        self.sp_dekal["dekal:" + str(name)] += 1
        super()._bild_dekal(name, *a, **kw)

    def _ruckeln(self, kraft, anlass="", pos=None, ebene=0, quelle=None) -> None:
        if self.spiegel is not None:
            self.spiegel.ruck_vom(self, kraft, anlass, pos, ebene, quelle)
        super()._ruckeln(kraft, anlass, pos, ebene, quelle)

    # ---- Stand --------------------------------------------------------------
    def _weltmeldung(self):
        m = super()._weltmeldung()
        if self.spiegel is not None:
            self.spiegel.meldung_vom_wirt(self, m)
            self._eintraege_zaehlen(m["wirkung"])
        return m

    def _welt_uebernehmen(self, meldung) -> None:
        super()._welt_uebernehmen(meldung)
        if self.spiegel is not None:
            self.spiegel.meldung_beim_gast(self, meldung)

    def schritt(self, dt) -> None:
        self._listen_wickeln()
        super().schritt(dt)

    def zeichnen(self, *a, **kw) -> None:
        """Was hier gelesen wird, muss beim Gast stimmen (siehe `Leser`)."""
        sp = self.spiegel
        if sp is not None and sp.lesen_an and self is sp.g:
            with sp.leser:
                super().zeichnen(*a, **kw)
        else:
            super().zeichnen(*a, **kw)


class SpiegelGefecht(Mitschnitt, Gefecht):
    """Ein Gefecht, dem man wie im Testmodus etwas hinstellen kann."""
    _waffe_geben = Testmodus._waffe_geben
    klasse_geben = Testmodus.klasse_geben
    fahrzeug_setzen = Testmodus.fahrzeug_setzen
    _einsetzen = Testmodus._einsetzen


class SpiegelTestmodus(Mitschnitt, Testmodus):
    def _wirt_oeffnen(self):
        # Eigener Port je Lauf: viele Laeufe gleichzeitig (test_gastspiegel).
        return netz.Gastgeber(gastprobe._freier_port(), nur_lokal=True)


# ══════════════════════════════════════════════════════════════════
# Was beim Zeichnen gelesen wird
# ══════════════════════════════════════════════════════════════════

class Leser:
    """Merkt sich waehrend eines Bildes, welche Felder von Figuren, Wagen und
    Gefecht gelesen werden."""

    KLASSEN = ((Kaempfer, "figur"), (Buggy, "wagen"), (Gefecht, "gefecht"))

    def __init__(self) -> None:
        self.felder = {"figur": {}, "wagen": {}, "gefecht": {}}

    def __enter__(self):
        for kl, art in self.KLASSEN:
            felder = self.felder[art]

            def holen(selbst, name, _f=felder, _o=object.__getattribute__):
                if name not in _f and name[:2] != "__":
                    f = sys._getframe(1)
                    _f[name] = "%s:%d" % (os.path.basename(f.f_code.co_filename), f.f_lineno)
                return _o(selbst, name)
            kl.__getattribute__ = holen
        return self

    def __exit__(self, *a):
        for kl, _art in self.KLASSEN:
            del kl.__getattribute__


def kurz(wert, tief: int = 0):
    """Ein Wert, wie man ihn vergleichen kann - Wesen als ihre Nummer."""
    if wert is None or isinstance(wert, (bool, int, str)):
        return wert
    if isinstance(wert, float):
        return wert
    if isinstance(wert, pygame.Vector2):
        return (wert.x, wert.y)
    if isinstance(wert, Kaempfer):
        return "K%d" % wert.nummer
    if isinstance(wert, Buggy):
        return "W%d" % (getattr(wert, "netz_kennung", 0) or wert.kennung)
    if tief < 3:
        if isinstance(wert, (list, tuple, collections.deque)) and len(wert) < 200:
            return tuple(kurz(x, tief + 1) for x in wert)
        if isinstance(wert, (set, frozenset)) and len(wert) < 200:
            return tuple(sorted((kurz(x, tief + 1) for x in wert), key=repr))
        if isinstance(wert, dict) and len(wert) < 200:
            return tuple(sorted(((str(a), kurz(b, tief + 1)) for a, b in wert.items()), key=repr))
    return UNKLAR


UNKLAR = "(nicht vergleichbar)"


def gleich(a, b, spiel: float = 0.11) -> bool:
    if a == b:
        return True
    if a == UNKLAR or b == UNKLAR:
        return True
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(float(a) - float(b)) <= spiel
    if isinstance(a, tuple) and isinstance(b, tuple):
        return len(a) == len(b) and all(gleich(x, y, spiel) for x, y in zip(a, b))
    return False


# ══════════════════════════════════════════════════════════════════
# Der Spiegel
# ══════════════════════════════════════════════════════════════════

class Spiegel(gastprobe.Probe):
    """Eine Gastprobe, die beide Seiten vergleicht. Die Funde stehen in
    `funde`: Schluessel -> [Anzahl, erstes Beispiel, Uhrzeit]."""

    STAND_JEDE = 9                 # jede wievielte Weltmeldung verglichen wird
    ZEICHNEN_JEDE = 6              # jedes wievielte Bild wirklich gezeichnet wird

    def __init__(self, app, modus="team", karte="staubtal", seed=1, name="", test=False, **kw) -> None:
        self.name = name or "%s/%s" % (modus, karte)
        self.test = False
        self.funde: dict = {}
        self.leser = Leser()
        self.lesen_an = False
        self._stand: dict = {}
        self._meldungen = 0
        self.erwartet = collections.Counter()        # Klaenge, die der Gast hoeren muesste
        self.spaeter = collections.Counter()         # ... und was im Nachlauf noch dazukommt
        self.nachlauf = False
        self.erwartet_laut: dict = {}
        self.doppelt = collections.Counter()         # was der Gast selbst spielt und dazu gemeldet bekommt
        self.ruck_soll = collections.Counter()       # Ruckeln je Anlass, wie es der Gast spueren muesste
        self.ruck_ist = collections.Counter()
        self.seed = seed
        random.seed(seed)
        ENT.RND.seed(seed)
        alt = gastprobe.AppHuelle.__init__

        def huelle(selbst, a, _alt=alt):
            _alt(selbst, a)
            selbst.klaenge = Hoerer(a.klaenge)
        gastprobe.AppHuelle.__init__ = huelle
        try:
            super().__init__(app, modus, karte=karte, seed=seed, wirt_klasse=SpiegelGefecht,
                             gast_klasse=SpiegelGefecht, testmodus=SpiegelTestmodus if test else None, **kw)
        finally:
            gastprobe.AppHuelle.__init__ = alt
        self.test = test
        self.testmodus_angleichen()
        self.beginnen()

    VON_HAND = ("nachschub_an", "front_test", "kreise", "zone_mitte", "zone_ebene", "zone_name",
                "_plan_gesetzt", "karte_kopf")

    def testmodus_angleichen(self) -> None:
        """Der Testmodus schaltet Wellen, Kreis, Front und Faehigkeiten von Hand
        zu - einen Gast gibt es dort im Spiel nie. Er bekommt die Schalter hier,
        damit der Rest vergleichbar ist."""
        if not self.test:
            return
        w, g = self.w, self.g
        g.regeln = dict(w.regeln)
        g._faehigkeiten_fest = w._faehigkeiten_fest
        for n in self.VON_HAND:
            if n in w.__dict__:
                g.__dict__[n] = w.__dict__[n]

    def beginnen(self) -> None:
        """Ab hier zaehlt es: Verbinden und Einschwingen sind vorbei."""
        for r in (self.wirt, self.gast):
            r.app.klaenge.liste.clear()
            r.alle_texte = collections.Counter()
            for z in (r.szene.sp_klang, r.szene.sp_wirkung, r.szene.sp_dekal, r.szene.sp_gemeldet,
                      r.szene.sp_nachgespielt, r.szene.sp_eintraege):
                z.clear()
            r.szene.spiegel = self
        for z in (self.erwartet, self.doppelt, self.ruck_soll, self.ruck_ist):
            z.clear()

    # ---- Funde ----------------------------------------------------------------
    def fund(self, art: str, was: str, beispiel="") -> None:
        s = (art, was)
        if s in self.funde:
            self.funde[s][0] += 1
        else:
            self.funde[s] = [1, str(beispiel)[:400], round(self.uhr, 2)]

    # ---- Klang und Ruckeln ------------------------------------------------------
    def _gast_beim_wirt(self):
        return self.w.kaempfer.get(self.g.meine_nummer)

    def klang_vom(self, szene, name, laut, pos, ebene) -> None:
        szene.sp_klang[name] += 1
        if szene is not self.wirt.szene:
            # Doppelt ist, was der Gast selbst macht und was ihm gleich darauf
            # (oder eben erst) von derselben Stelle noch gemeldet wird.
            nach = bool(szene.__dict__.get("sp_nach"))
            ort = (round(pos[0]), round(pos[1])) if pos is not None else None
            liste = self.__dict__.setdefault("_gast_klang", {}).setdefault(name, collections.deque(maxlen=40))
            for uhr, anders, wo in liste:
                if anders != nach and self.uhr - uhr < 0.2 and (
                        wo == ort or None not in (wo, ort) and abs(wo[0] - ort[0]) + abs(wo[1] - ort[1]) < 24):
                    self.doppelt[name] += 1
                    break
            liste.append((self.uhr, nach, ort))
            return
        k = self._gast_beim_wirt()
        if k is None:
            return
        hoerbar = W.klang_wert(laut, pos, ebene or 0, k)
        if hoerbar > 0.03 and self.nachlauf:
            self.spaeter[name] += 1
        elif hoerbar > 0.03:
            self.erwartet[name] += 1
            szene.sp_klang_orte.setdefault(name, _stelle(3))
            self.erwartet_laut[name] = max(self.erwartet_laut.get(name, 0.0), hoerbar)

    def ruck_vom(self, szene, kraft, anlass, pos, ebene, quelle) -> None:
        if szene is self.wirt.szene:
            k = self._gast_beim_wirt()
            if k is not None:
                self.ruck_soll[anlass] += W.ruckel_wert(kraft, anlass, pos, ebene, quelle, k)
        else:
            self.ruck_ist[anlass] += W.ruckel_wert(kraft, anlass, pos, ebene, quelle, szene.ich)

    # ---- Stand ------------------------------------------------------------------
    def meldung_vom_wirt(self, w, m) -> None:
        self._meldungen += 1
        if self._meldungen % self.STAND_JEDE and not self.__dict__.get("_stand_bald"):
            return
        self._stand_bald = False
        self._stand[m["zt"]] = self._stand_holen(w)
        while len(self._stand) > 60:
            self._stand.pop(next(iter(self._stand)))

    @staticmethod
    def _felder(ding) -> dict:
        d = {n: kurz(v) for n, v in ding.__dict__.items()}
        if isinstance(ding, Buggy) and not ding.nur_bild:
            # Was der Gastgeber beim Zeichnen vom Fahrer abliest, bekommt der
            # Gast gemeldet: beides auf dieselbe Form bringen.
            f = ding.fahrer
            d["besetzt"] = f is not None
            d["fahrer_nummer"] = f.nummer if f is not None else -1
            if f is not None:
                d["team"], d["skin"] = f.team, f.skin
            d["besetzt_mit"] = len(ding.__dict__.get("_mitfahrer") or ())
            d["anteil"] = ding.leben_anteil
        if isinstance(ding, Buggy):
            d["leben"] = max(0.0, ding.leben / ding.max_leben)      # gemeldet als Anteil
            if "takt" in d:                    # {} oder {"kanone": 0}; gemeldet auf Hundertstel
                d["takt"] = tuple(sorted((n, round(v, 1)) for n, v in ding.takt.items() if v > 0.0))
            if "bomben_fall" in d:             # auf ganze Pixel gemeldet
                d["bomben_fall"] = tuple(tuple(int(x) for x in b) for b in ding.bomben_fall)
            if getattr(ding, "basis_team", None) not in (0, 1):
                d["basis_team"] = -1
            if "einschlaege" in d:             # der Gast bekommt die ersten sechs Werte
                d["einschlaege"] = tuple(tuple(x[:6]) for x in d["einschlaege"])
        if isinstance(ding, (Buggy, Kaempfer)):
            # Markiert ist, wessen Uhr noch laeuft - wie lange, liest niemand.
            an = getattr(ding, "markiert_rest", 0.0) > 0.0
            d["markiert_rest"] = float(an)
            d["markiert_fuer"] = getattr(ding, "markiert_fuer", "") if an else ""
        if isinstance(ding, Kaempfer):
            d["leben"] = max(0.0, ding.leben)
            d["modi"] = ((ding.waffe_name, ding.modus_von(ding.waffe_name)),)
            d["c4_netz_rest"] = 0.0            # gibt es nur beim Gast, `c4_rest` steht daneben
        if isinstance(ding, Gefecht) and ding.ist_gastgeber:
            d["_gegner_rest"] = ding.gegner_rest
            # Der Gast nimmt nur saubere Regeln an, so wie sie aus der Lobby kommen.
            d["regelwerk"] = kurz(R.saeubern(dict(ding.regelwerk)))
        if isinstance(ding, Gefecht):
            d["marken"] = tuple((m["von"], round(m["pos"].x), round(m["pos"].y), m["ebene"], m["art"], m["name"],
                                 m["rest"], m["fraktion"]) for m in ding.marken)
            # JE TEAM liest nur der Gastgeber (er stellt die Bots auf).
            d["regelwerk"] = tuple(x for x in d.get("regelwerk", ()) if x[0] != "schlacht_seite")
        return d

    def _stand_holen(self, s) -> dict:
        w = s.welt
        return {
            "figur": {k.nummer: (self._felder(k), k) for k in s.kaempfer.values()},
            "wagen": {(getattr(b, "netz_kennung", 0) or b.kennung): (self._felder(b), b) for b in s.fahrzeuge},
            "gefecht": {0: (self._felder(s), s)},
            "welt": {n: len(getattr(w, n)) for n in ("rauch", "feuer", "naegel", "gas", "kachel_log")},
        }

    def meldung_beim_gast(self, g, m) -> None:
        soll = self._stand.pop(m.get("zt"), None)
        if soll is None:
            return
        self.testmodus_angleichen()
        ist = self._stand_holen(g)
        for art, erlaubt in (("figur", ERLAUBT_FIGUR), ("wagen", ERLAUBT_WAGEN), ("gefecht", ERLAUBT_GEFECHT)):
            for nr in soll[art]:
                if nr not in ist[art]:
                    self.fund("stand", "%s fehlt beim Gast" % art, nr)
            for nr in ist[art]:
                if nr not in soll[art]:
                    self.fund("stand", "%s nur beim Gast" % art, nr)
        for n, v in soll["welt"].items():
            if ist["welt"][n] != v and n != "kachel_log":
                self.fund("stand", "welt.%s" % n, "%s statt %s" % (ist["welt"][n], v))
        # Die Werte erst am Ende: welche Felder zaehlen, weiss erst der Leser.
        self.__dict__.setdefault("_paare", []).append((round(self.uhr, 2), soll, ist))
        if len(self._paare) > 400:
            self._werte_vergleichen()

    def _werte_vergleichen(self) -> None:
        paare, self._paare = self.__dict__.get("_paare", []), []
        for uhr, soll, ist in paare:
            for art, erlaubt in (("figur", ERLAUBT_FIGUR), ("wagen", ERLAUBT_WAGEN),
                                 ("gefecht", ERLAUBT_GEFECHT)):
                gelesen = self.leser.felder[art]
                for nr, (a, ding_a) in soll[art].items():
                    if nr not in ist[art]:
                        continue
                    b, ding_b = ist[art][nr]
                    for n in gelesen:
                        if n in erlaubt:
                            continue
                        if self.test and art == "gefecht" and (n in self.VON_HAND or n == "regeln"):
                            continue            # von Hand uebertragen, der Meldung voraus
                        if n not in a and n not in b:
                            continue
                        va = a[n] if n in a else kurz(getattr(type(ding_a), n, None))
                        vb = b[n] if n in b else kurz(getattr(type(ding_b), n, None))
                        if n not in a and not vb or n not in b and not va or va is None and vb == -1:
                            continue            # nur auf einer Seite angelegt, und leer
                        if n in ("magazin", "vorrat") and va and vb:
                            # Der Gast behaelt die Zahlen abgelegter Waffen, zeigt sie aber nie.
                            vb = tuple(x for x in vb if x[0] in dict(va))
                        if art == "figur" and n in NUR_ICH and nr != self.g.meine_nummer:
                            continue
                        if n == "regelwerk":
                            da, db = dict(va), dict(vb)
                            for x in sorted(set(da) | set(db)):
                                feld = R.NACH_NAME.get(x)
                                if feld is not None and feld.gilt is not None and not feld.gilt(da):
                                    continue            # gilt in dieser Spielart nicht
                                if not gleich(da.get(x), db.get(x)):
                                    self.fund("stand", "regel %s" % x, "Gastgeber %r, Gast %r" % (da.get(x), db.get(x)))
                            continue
                        if n in ("takt", "ueberhitzt") and va is not None and vb is not None:
                            # Eine abgelaufene Uhr fehlt auf der einen Seite schon.
                            da, db = dict(va), dict(vb)
                            if all(abs(da.get(x, 0.0) - db.get(x, 0.0)) <= 0.11 for x in set(da) | set(db)):
                                continue
                        if not gleich(va, vb, SPIELRAUM.get(n, 0.11)):
                            self.fund("stand", "%s.%s" % (art, n), "%s %s: Gastgeber %r, Gast %r (gelesen %s, t=%s)"
                                      % (art, nr, va, vb, gelesen[n], uhr))

    # ---- Laufen -----------------------------------------------------------------
    def laufen(self, sek, je=None) -> None:
        for r in (self.wirt, self.gast):
            r.__dict__.setdefault("_echt_bild", r.bild)
            r.bild = self._bild_von(r)
        super().laufen(sek, je)

    def _bild_von(self, r):
        def bild(jetzt):
            if self.test and r is self.gast:
                self.testmodus_angleichen()
            r.zeichnen_an = r.bilder % self.ZEICHNEN_JEDE == 0
            self.lesen_an = r is self.gast and r.zeichnen_an and r.bilder % (self.ZEICHNEN_JEDE * 5) == 0
            r._echt_bild(jetzt)
            self.lesen_an = False
            if r.zeichnen_an:
                r.__dict__.setdefault("alle_texte", collections.Counter()).update(r.texte)
        return bild

    # ---- Standbild ----------------------------------------------------------------
    def einfrieren(self) -> bool:
        """Der Gastgeber steht still und meldet ein letztes Mal; der Gast
        laeuft, bis er genau diese Meldung zeigt."""
        w, g = self.w, self.g
        self._stand_bald = True
        w._seit_senden = K.NETZ["takt"]
        w._welt_senden(0.0)
        for l in w.gastgeber.leitungen.values():
            if hasattr(l, "schritt"):
                l.schritt()
        ziel = round(w._zeit, 3)
        for _ in range(600):
            self.uhr = max(self.uhr, self.gast.naechstes)
            self.gast.zeichnen_an = False
            self.gast._echt_bild(self.uhr)
            if g._zt_zuletzt is not None and g._zt_zuletzt >= ziel - 0.0006:
                return True
        self.fund("stand", "Gast bekommt die letzte Meldung nicht", "%s statt %s" % (g._zt_zuletzt, ziel))
        return False

    def auftauen(self) -> None:
        self.wirt.naechstes = max(self.wirt.naechstes, self.uhr)
        self.g._uhr_versatz = None

    NOCHMAL = 0.15                 # Sekunden bis zum zweiten Blick

    def standbild(self, name: str = "", merken=None) -> None:
        """Dasselbe Bild von beiden Seiten. Was abweicht, wird gleich darauf
        noch einmal angesehen: springt ein Blinken, eine Uhr oder ein Balken
        nur einen Rechenschritt spaeter um, ist es dann weg und steht unter
        "fluechtig" (wird gezeigt, zaehlt aber nicht als Fehler)."""
        texte, flecken = self._blick(name, merken)
        if not texte and not flecken:
            return
        self.laufen(self.NOCHMAL)
        texte2, flecken2 = self._blick(name + "b", merken)
        texte2 = {was for was, _b in texte2}
        for was, beispiel in texte:
            self.fund("text" if was in texte2 else "fluechtig", was, beispiel)
        for f in flecken:
            bleibt = any(f.inflate(48, 48).colliderect(f2) for f2 in flecken2)
            self.fund("bild" if bleibt else "fluechtig", "%s bei %d,%d" % (
                name, f.centerx // 64 * 64, f.centery // 60 * 60), "%s %s" % (tuple(f), self.name))

    def _blick(self, name: str, merken) -> tuple:
        """(Textunterschiede als [(was, Beispiel)], Rechtecke im Bild)."""
        if not self.einfrieren():
            self.auftauen()
            return [], []
        w, g = self.w, self.g
        nr = g.meine_nummer
        k = w.kaempfer.get(nr)
        if k is None or g.ich is None:
            self.auftauen()
            return [], []
        gb, gt = self._malen(g, None)
        wb, wt = self._malen(w, g)
        self.auftauen()
        texte = self._texte_vergleichen(name, wt, gt)
        flecken = self._bilder_vergleichen(wb, gb)
        if merken and (flecken or merken == "immer"):
            merken_als = os.path.join(merken if merken != "immer" else ".", re.sub(r"\W+", "_", self.name + "_" + name))
            blatt = pygame.Surface((K.GAME_W * 2, K.GAME_H))
            blatt.blit(wb, (0, 0))
            blatt.blit(gb, (K.GAME_W, 0))
            for f in flecken:
                pygame.draw.rect(blatt, (255, 0, 255), f, 1)
                pygame.draw.rect(blatt, (255, 0, 255), f.move(K.GAME_W, 0), 1)
            pygame.image.save(blatt, merken_als + ".png")
        return texte, [f for f in flecken if f.width * f.height >= 24 * 24 and min(f.size) > 8]

    ZUFALLSLISTEN = ("partikel", "effekte", "entladungen", "aufschriften", "feuerbaelle", "flugleichen",
                     "lichtblitze", "muendungen", "flammen", "rauch", "feuer", "gas")

    @staticmethod
    def _zur_uhr(welt, uhr, fn, *a):
        """`fn` rufen, waehrend die Uhr der Welt auf `uhr` steht."""
        alt, welt.zeit = welt.zeit, uhr
        try:
            return fn(*a)
        finally:
            welt.zeit = alt

    def _malen(self, s, wie):
        """Ein Bild der Szene `s`; mit `wie` aus den Augen des Gasts `wie`."""
        app = s.app
        alt = dict(s.__dict__)
        welt_alt = {n: s.welt.__dict__.get(n) for n in self.ZUFALLSLISTEN + ("atompilze",)}
        maus = pygame.Vector2(app.eingabe.maus)
        gehalten = set(app.eingabe._gehalten)
        flaeche = pygame.Surface((K.GAME_W, K.GAME_H))
        klasse = s.__class__
        texte: list = []
        kam = {n: (pygame.Vector2(v) if isinstance(v, pygame.Vector2) else v)
               for n, v in s.kamera.__dict__.items()}
        held = s.welt.held
        ebenen = [(e, e.__dict__.get("_dekal_zaehler")) for e in s.welt.ebenen]
        del ebenen
        wagen_alt = None
        phasen: list = []
        ruhe: list = []
        try:
            for n in self.ZUFALLSLISTEN:
                if n in s.welt.__dict__:
                    s.welt.__dict__[n] = []
            # Der Pilz entscheidet mit ueber Zoom und Nebel (_pilz_im_blick):
            # er bleibt stehen, und beide zeichnen denselben.
            s.welt.atompilze = (wie or s).welt.atompilze
            s.spiegel = None
            s.hinweis = ""
            s._rauchspuren = None
            if wie is not None:
                s._fb = wie.__dict__.get("_fb")
            if wie is not None:
                g = wie
                s._tafel_seite_fest = g.tafel_seite()    # die Siegtafel blaettert auf jeder Seite fuer sich
                s.ich = s.kaempfer[g.meine_nummer]
                s.meine_nummer = g.meine_nummer
                s.welt.held = s.ich
                if isinstance(s, Testmodus):
                    s.beobachter = False
                    s.wie_runde = True
                    s._num_auf = False
                for n in ("blick", "blick_hoehe", "blick_rest", "zoom_ziel", "_zoom_weich", "obere_zeigen",
                          "menue", "menue_zeile", "menue_teams", "belohnung_offen", "einstieg_offen",
                          "_ziel_zuletzt", "befinden", "trefferzeichen", "_ueberblendung", "_fahrhinweis_rest",
                          "_zeit", "_aufgeben_ab", "_admin_zeile", "_kamera_versatz", "_sz", "auftakt",
                          "_funkbild", "_fb", "coins_runde", "app", "_werkzeug_an"):
                    if n in g.__dict__:
                        s.__dict__[n] = g.__dict__[n]
                # Reiner Schmuck (Zielmarke der Kapsel dreht, Kaesten pendeln)
                # laeuft nach der Uhr jeder Seite: hier dieselbe.
                s._zeit_jetzt = g._zeit_jetzt
                s._kp_spuren = {n: list(v) for n, v in g.__dict__.get("_kp_spuren", {}).items()}
                for n, v in g.kamera.__dict__.items():
                    s.kamera.__dict__[n] = pygame.Vector2(v) if isinstance(v, pygame.Vector2) else v
                from dustfront.anzeige import Anzeige
                s.hud = Anzeige(s)
                for n, v in g.hud.__dict__.items():
                    if n not in ("g", "minikarte", "konsole"):
                        s.hud.__dict__[n] = v
                # Das Magazin am Zeiger blinkt und zeigt den Waffennamen nach der
                # Uhr der Welt: hier dieselbe.
                s.hud._munition = (lambda flaeche_, ich_, _h=s.hud, _w=s.welt, _u=g.welt.zeit:
                                   self._zur_uhr(_w, _u, type(_h)._munition, _h, flaeche_, ich_))
                # Die Konsole im Wagen schiebt sich herein: so weit wie beim Gast.
                gk, sk = g.hud.__dict__.get("konsole"), s.hud.__dict__.get("konsole")
                gw, ww = g._gast_wagen(), getattr(s.ich, "fahrzeug", None)
                if gk is not None and sk is not None:
                    sk.__dict__.update(gk.__dict__)
                    # BEREIT pulsiert nach der Uhr der Welt: hier dieselbe.
                    sk.zeichnen = (lambda ziel, sz, b, platz, _jetzt, _z=type(sk).zeichnen, _k=sk, _u=g.welt.zeit:
                                   _z(_k, ziel, sz, b, platz, _u))
                    if gw is not None and ww is not None and sk._wagen_id == id(gw):
                        sk._wagen_id = id(ww)
                # Ketten, Beine und Rotoren drehen auf jeder Seite fuer sich.
                nach = {getattr(b, "netz_kennung", 0): b for b in g.fahrzeuge}
                for b in s.fahrzeuge:
                    if b.kennung in nach:
                        phasen.append((b, {}))
                        for n in ("ph_links", "ph_rechts", "_rotor_w", "_rotor_n"):
                            if n in b.__dict__ and n in nach[b.kennung].__dict__:
                                phasen[-1][1][n] = b.__dict__[n]
                                b.__dict__[n] = nach[b.kennung].__dict__[n]
                # Der Atomschlag zaehlt auf jeder Seite weiter, sein Strahl kreist.
                for a, b in zip(getattr(s, "atomschlaege", ()), getattr(g, "atomschlaege", ())):
                    phasen.append((a, {"alter": a.alter}))
                    a.alter = schlaege._alter(g, b)
                k = s.ich
                k_alt = (pygame.Vector2(k.pos), pygame.Vector2(k.vorher), k.winkel, k.ziel)
                k.ziel = pygame.Vector2(g.ich.ziel)
                k.winkel = g.ich.winkel          # der eigene Blick geht ueber den Zeiger
            else:
                # Der eigene Gast steht, wo ihn der Gastgeber meldet - die
                # Vorhersage prueft ihr eigener Test (test_spiel, 303 ff.).
                k = s.ich
                k_alt = (pygame.Vector2(k.pos), pygame.Vector2(k.vorher), k.winkel, k.ziel)
                wk = self.w.kaempfer[s.meine_nummer]
                k.pos.update(round(wk.pos.x, 1), round(wk.pos.y, 1))
                k.vorher.update(k.pos)
                s.__dict__.pop("_vh_gezeigt", None)
                # Genau der Stand der letzten Meldung, nichts weitergerollt.
                s.misch_roh = lambda alpha=0.0: 1.0
                gw = s._gast_wagen()
                ww = getattr(wk, "fahrzeug", None)
                if gw is not None and ww is not None:
                    wagen_alt = (gw, dict(gw.__dict__), pygame.Vector2(gw.pos), pygame.Vector2(gw.vorher))
                    gw.vh_aktiv = False
                    gw.pos.update(round(ww.pos.x, 1), round(ww.pos.y, 1))
                    gw.vorher.update(gw.pos)
                    gw.winkel = ww.winkel
            # Beide drehen die Figuren frisch: der Winkel "mit etwas Ruhe" und
            # die gesparten Drehungen haengen an den Bildern davor.
            for x in list(s.welt.wesen) + list(s.kaempfer.values()) + list(s.fahrzeuge):
                if "_winkel_gezeigt" in x.__dict__:
                    ruhe.append((x, x.__dict__.pop("_winkel_gezeigt")))
            for b in s.fahrzeuge:
                if "_rotor_t" in b.__dict__:
                    b._rotor_t = s.welt.zeit         # der Rotor steht still wie die Welt
            neu_je_bild = K.DREHEN["neu_je_bild"]
            K.DREHEN["neu_je_bild"] = 10 ** 6
            # Auf Zehntel wie in der Meldung: zum Schluss blinkt eine Marke danach.
            s.marken = tuple(dict(m, rest=round(m["rest"], 1)) for m in s.marken)
            gastprobe._TEXTE.append(texte)
            try:
                flaeche.fill(K.C_VOID)
                Gefecht.zeichnen(s, flaeche, 1.0)
            finally:
                gastprobe._TEXTE.pop()
                K.DREHEN["neu_je_bild"] = neu_je_bild
        finally:
            k.pos.update(k_alt[0])
            k.vorher.update(k_alt[1])
            k.winkel, k.ziel = k_alt[2], k_alt[3]
            for b, felder in phasen:
                for n, v in felder.items():      # der Atomschlag hat __slots__
                    setattr(b, n, v)
            for x, winkel in ruhe:
                x._winkel_gezeigt = winkel
            if wagen_alt is not None:
                gw, felder, pos, vorher = wagen_alt
                gw.__dict__.clear()
                gw.__dict__.update(felder)
                gw.pos.update(pos)
                gw.vorher.update(vorher)
            s.__dict__.clear()
            s.__dict__.update(alt)
            for n, v in welt_alt.items():
                if v is not None:
                    s.welt.__dict__[n] = v
            s.kamera.__dict__.update(kam)
            s.welt.held = held
            app.eingabe.maus.update(maus)
            app.eingabe._gehalten = gehalten
            assert s.__class__ is klasse
        return flaeche, texte

    def _texte_vergleichen(self, name, wt, gt) -> list:
        raus = []
        a, b = collections.Counter(wt), collections.Counter(gt)
        # Laufende Uhren springen auf jeder Seite einen Augenblick frueher um.
        fehlt, zuviel = list((a - b).elements()), list((b - a).elements())
        for t in fehlt:
            for u in zuviel:
                if re.sub(r"\d+", "#", t) == re.sub(r"\d+", "#", u) and all(
                        abs(int(x) - int(y)) <= 1 for x, y in zip(re.findall(r"\d+", t), re.findall(r"\d+", u))):
                    a[t] -= 1
                    b[u] -= 1
                    zuviel.remove(u)
                    break
        # Eine Ladung auf ihrem letzten Schritt: hier noch 99%, dort schon BEREIT.
        for x, y in ((a, b), (b, a)):
            if (x - y)["BEREIT"] and any((y - x)[z] for z in ("98%", "99%")):
                x["BEREIT"] -= 1
                y["99%" if (y - x)["99%"] else "98%"] -= 1
        for t in (a - b):
            if t.strip() and not self._text_erlaubt(t):
                raus.append(("fehlt beim Gast: %s" % re.sub(r"\d+", "#", t), "%s | %s" % (name, t)))
        for t in (b - a):
            if t.strip() and not self._text_erlaubt(t):
                raus.append(("nur beim Gast: %s" % re.sub(r"\d+", "#", t), "%s | %s" % (name, t)))
        return raus

    @staticmethod
    def _text_erlaubt(t: str) -> bool:
        return any(re.fullmatch(muster, t) for muster in ERLAUBT_TEXT)

    @staticmethod
    def _bilder_vergleichen(a, b, schwelle: int = 40) -> list:
        """Rechtecke, in denen sich die Bilder deutlich unterscheiden."""
        maske = pygame.mask.from_threshold(a, (0, 0, 0), (schwelle, schwelle, schwelle, 255), b)
        maske.invert()
        kachel = 8
        klein = pygame.mask.Mask((K.GAME_W // kachel, K.GAME_H // kachel))
        voll = pygame.mask.Mask((kachel, kachel), fill=True)
        for y in range(K.GAME_H // kachel):
            for x in range(K.GAME_W // kachel):
                if (maske.overlap_area(voll, (x * kachel, y * kachel)) >= 16
                        and not Spiegel._nur_verrutscht(a, b, x * kachel, y * kachel, kachel, schwelle)):
                    klein.set_at((x, y))
        return [pygame.Rect(r.x * kachel, r.y * kachel, r.w * kachel, r.h * kachel)
                for r in klein.get_bounding_rects()]

    @staticmethod
    def _nur_verrutscht(a, b, x: int, y: int, kachel: int, schwelle: int) -> bool:
        """Dieselbe Kachel, nur um einen Pixel verschoben? Die Orte kommen auf
        eine Zehntelstelle gerundet an, und jedes Teil rundet fuer sich auf
        ganze Pixel. Was fehlt oder anders aussieht, passt auch verschoben nicht."""
        if not (0 < x < K.GAME_W - kachel and 0 < y < K.GAME_H - kachel):
            return False
        teil = a.subsurface((x, y, kachel, kachel))
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                if dx or dy:
                    m = pygame.mask.from_threshold(teil, (0, 0, 0), (schwelle, schwelle, schwelle, 255),
                                                   b.subsurface((x + dx, y + dy, kachel, kachel)))
                    if kachel * kachel - m.count() < 16:
                        return True
        return False

    # ---- Schluss ------------------------------------------------------------------
    def auswerten(self) -> dict:
        """Nach dem Lauf: Klaenge, Wirkungen, Flecken und Stand vergleichen."""
        # Was der Gastgeber ab jetzt noch macht, muss nicht mehr ankommen -
        # es darf aber: seine Klaenge zaehlen getrennt (spaeter).
        self.nachlauf = True
        merk = ("sp_wirkung", "sp_gemeldet", "sp_dekal", "sp_eintraege")
        stand = {n: collections.Counter(getattr(self.w, n)) for n in merk}
        soll = (self.ruck_soll.copy(), self.doppelt.copy())
        self.laufen(0.6)                       # was noch unterwegs ist, ankommen lassen
        self.ruck_soll, self.doppelt = soll
        self.w.spiegel = None
        self.w.__dict__.update(stand)
        self._werte_vergleichen()
        gehoert = collections.Counter(n for n, _l, _t in self.gast.app.klaenge.liste)
        for name, n in self.erwartet.items():
            if name in ERLAUBT_KLANG:
                continue
            if not gehoert.get(name) and (name not in WUERFELKLANG or n >= 4):
                self.fund("klang", "fehlt beim Gast: %s" % name, "%d mal beim Gastgeber, bis %.2f laut (%s)" % (
                    n, self.erwartet_laut[name], self.w.sp_klang_orte.get(name)))
            elif n >= 4 and name not in WUERFELKLANG and not (
                    0.5 * n <= gehoert[name] <= 2.0 * (n + self.spaeter[name])):
                self.fund("klang", "Zahl weicht ab: %s" % name, "Gastgeber %d, Gast %d" % (n, gehoert[name]))
        gast_stellen = {s for (_l, s) in self.g.sp_wirkung}
        for (liste, stelle), n in self.w.sp_wirkung.items():
            if stelle in ERLAUBT_WIRKUNG or stelle in gast_stellen or GEGENSTUECK.get(stelle) in gast_stellen:
                continue
            self.fund("wirkung", "fehlt beim Gast: %s" % stelle, "%s, %d mal" % (liste, n))
        # Was der Gastgeber meldet und der Gast ausserdem selbst macht, ist dort
        # doppelt; und was gemeldet wurde, muss beim Gast auch ankommen.
        for (_liste, stelle), n in self.w.sp_gemeldet.items():
            if stelle in gast_stellen:
                self.fund("wirkung", "doppelt beim Gast: %s" % stelle, "%d mal" % n)
        for name, n in self.doppelt.items():
            if n >= 2 or n and self.erwartet.get(name) == 1:
                self.fund("klang", "doppelt beim Gast: %s" % name, "%d mal" % n)
        for anlass, n in self.ruck_soll.items():
            if n >= 1.0 and self.ruck_ist[anlass] < 0.25 * n:
                self.fund("ruckeln", "fehlt beim Gast: %s" % anlass, "%.1f statt %.1f" % (self.ruck_ist[anlass], n))
        for art, n in self.w.sp_eintraege.items():
            if self.g.sp_eintraege.get(art, 0) < n - max(3, 0.1 * n):
                self.fund("wirkung", "Eintraege \"%s\" kommen nicht an" % art,
                          "%d gesendet, %d nachgespielt" % (n, self.g.sp_eintraege.get(art, 0)))
        for was, n in self.w.sp_dekal.items():
            if not self.g.sp_dekal.get(was):
                self.fund("wirkung", "Bodenbild fehlt beim Gast: %s" % was, "%d mal" % n)
        return self.funde
