"""
DUSTFRONT - Die Bots als zielorientierte KI (seit 0.34.29)
==========================================================

Ein `GoapHirn` ist ein `bots.BotHirn`, das nur eines anders macht: die
Entscheidung (`_entscheiden`). Statt der festen Reihenfolge der
klassischen KI ("sieht er jemanden, kaempft er, sonst ...") waehlt ein
GOAP-Gehirn (goap.py) das dringendste Ziel und plant dafuer eine Folge
von Aktionen. Ziele, Aktionen und Merkmale stehen in `wesen/bots.txt`.

Alles andere bleibt, wie es ist - und damit auch die Fairness: Sehen,
Hoeren, Zielen mit Fehler und Drehgrenze, Feuerstoesse, Wege, Treppen.
Was eine Aktion **tut**, ist meist ein Stueck der klassischen KI
(`TUN`); neu ist, wann sie es tut.

**Ein Mensch, kein Rechner (seit 0.34.38).** Gemeldet: "Dadurch, dass die
Gegner immer das Optimale ueberlegen, gehen sie aus der Deckung raus,
geben dir ein paar Schuesse ab, werden beschossen ... selbst wenn der
Gegner quasi tot ist, gehen sie dann eher in Deckung ... Ein Mensch
entscheidet nicht die ganze Zeit und fuehrt es sofort aus." Darum:

* **Innenleben** (innenleben.py): Stress und Zuversicht. Ereignisse -
  Kugeln, Treffer, ein Kamerad faellt, eine Granate - aendern sie; daraus
  Panik, Schreck, Uebermut. Wann er in Deckung geht, entscheidet der
  Stress, nicht jede einzelne Kugel.
* **Bindung**: ein Ziel haelt er eine Weile (goap.Ziel `bindung`), nur
  ein hoeherer Rang (Granate, Panik) reisst ihn sofort heraus.
* **Bedenkzeit**: wechselt er das Ziel, macht er noch kurz weiter, was er
  tat, bevor er das Neue angeht.
* **Hoeren** (`lagebild`): Schuesse, Explosionen und die Schritte eines
  Gegners in der Naehe, auch hinter einer Wand. Er schaut dorthin und
  sucht sich keine Deckung mitten zwischen Gegnern, die er kennt.
* **Umschauen**: ab und zu schaut er weg vom Ziel; unter Stress seltener -
  dann wirkt eine Flanke.
* **Granaten**: liegt eine neben ihm, rennt er weg - vor allem anderen.

Welche KI ein Bot hat, sagt die Regel BOT-KI (KLASSISCH / GOAP), im
Testmodus der Spawner. Was er gerade denkt, zeigt der Testmodus (Taste 8,
zweimal: Gedanken). Was spaeter noch kommt: docs/KI.md.
"""

from __future__ import annotations

import heapq
import math

import pygame

from . import config as K
from . import wesen_daten
from .bots import BotHirn, _winkel_diff, _winkel_zu
from .bottaktik import braucht_schutz, kampffaehig, rolle_frei
from .entities import Granate
from .innenleben import Innenleben, zuversicht_rechnen
from .trupp import an_deckung, richtung_wort, sieht_durch_rauch


# Zum Pruefen des Merkzettels (seit 0.34.208, tests/test_spiel.py): an,
# rechnet jede gemerkte Antwort trotzdem frisch und schreibt jede
# Abweichung hierher - es darf keine geben.
MERK_PRUEFEN = False
MERK_ABWEICHUNGEN = []

# Doppelte Orte ueber ein Raster aussortieren (seit 0.34.208): so breit wie
# die groesste Pruefweite (60 px, Lagebild) - dann liegt jeder Ort, der
# naeher ist, in einer der neun Zellen um den eigenen. Vorher verglich
# feind_orte jeden Ort mit jedem: gemessen mit 156 Bots 57 Millionen
# Vergleiche in 16 s Gefecht.
_ZELLE = 60.0


def _raster_dazu(raster: dict, o) -> None:
    schl = (int(o.x // _ZELLE), int(o.y // _ZELLE))
    liste = raster.get(schl)
    if liste is None:
        raster[schl] = [o]
    else:
        liste.append(o)


def _raster_nah(raster: dict, o, grenze_q: float) -> bool:
    """Liegt einer der Orte im Raster naeher als die Grenze (im Quadrat)?"""
    cx = int(o.x // _ZELLE)
    cy = int(o.y // _ZELLE)
    hole = raster.get
    for ix in (cx - 1, cx, cx + 1):
        for iy in (cy - 1, cy, cy + 1):
            liste = hole((ix, iy))
            if liste is not None:
                for p in liste:
                    if o.distance_squared_to(p) < grenze_q:
                        return True
    return False


def _gleich(a: list, b: list) -> bool:
    return len(a) == len(b) and all(x == y for x, y in zip(a, b))


def _in_armee(hirn) -> bool:
    """Gehoert der Bot zu einem Trupp einer Armee? Die angemeldete Deckung
    (seit 0.34.206) gilt nur dort - wie alles Neue an der Kampflinie
    (trupp.Trupp._in_armee)."""
    t = getattr(hirn, "trupp", None)
    return t is not None and getattr(t, "armee", None) is not None


def _nichts(status: str):
    """Stehen, nichts tun - jedes Mal ein neuer Vektor, weil der Aufrufer
    die Laufrichtung weiterrechnet."""
    return pygame.Vector2(0, 0), None, False, False, status


def _abstand_zur_strecke(p, a, b) -> float:
    ab = b - a
    lang = ab.length_squared()
    if lang < 1.0:
        return p.distance_to(a)
    t = max(0.0, min(1.0, (p - a).dot(ab) / lang))
    return p.distance_to(a + ab * t)


def staerke(w) -> float:
    """Wie viel einer im Gefecht zaehlt (s bei Days Gone): Leben, Waffe,
    niedergehalten. Ein Zombie zaehlt nach seinem Leben, weniger als ein
    Mensch mit Gewehr."""
    m = K.MORAL
    if not getattr(w, "lebt", False) or getattr(w, "am_boden", False):
        return 0.0
    if not hasattr(w, "nummer"):
        return min(3.0, 0.25 + getattr(w, "max_leben", 60.0) / 260.0)
    anteil = max(0.15, w.leben / max(1.0, w.max_leben))
    s = anteil * m["staerke_waffe"].get(getattr(w, "waffe_name", ""), 1.0)
    hirn = getattr(w, "hirn", None)
    if hirn is not None and getattr(hirn, "unterdrueckt", 0.0) > 0.0:
        s *= m["staerke_unterdrueckt"]
    return s


def faktor_von(w) -> float:
    """Wie zuversichtlich einer wirkt: ein GOAP-Bot nach seinem
    Innenleben, jeder andere neutral."""
    innen = getattr(getattr(w, "hirn", None), "innen", None)
    return innen.faktor if innen is not None else 1.0


def _ist_granate(w) -> bool:
    """Fuer Welt.wesen_auszug (GoapHirn.granate_nah)."""
    return isinstance(w, Granate)


class GoapHirn(BotHirn):
    """Ein Bot, der plant, statt einer festen Reihenfolge zu folgen."""

    ist_goap = True

    def __init__(self, gefecht, k, rnd, spezies: str = "mp_bot") -> None:
        self.spezies = spezies
        self.merkmale = None
        self.gehirn = None
        # Sein Trupp (seit 0.34.39, trupp.py) - gehoert zum Bot, nicht zum
        # Leben, wie die Merkmale.
        self.trupp = None
        super().__init__(gefecht, k, rnd)

    def liegt(self) -> None:
        """Am Boden: das Gehirn hat kein Ziel und keinen Plan mehr - er
        stirbt, er flankiert nicht (seit 0.34.46, gemeldet: "da steht dann
        immer noch, ich flankiere")."""
        super().liegt()
        if self.gehirn is not None and (self.gehirn.plan or self.gehirn.ziel is not None):
            self.gehirn.log("AM BODEN")
            self.gehirn.plan = []
            self.gehirn.ziel = None
        self._aktion_lief = None
        self._vorige = None
        self._bedenk_rest = 0.0
        self._lehnen = None
        self._ecke = None
        self._flucht = None
        self._wechsel = None
        self._umstellen = None
        self.funk_laeuft = None
        self.zuruf = None                 # am Boden ruft man niemandem etwas zu
        self.wurf_phase = 0.0

    def neues_leben(self) -> None:
        super().neues_leben()
        self.gehirn_neu()
        self._deckung_platz = None    # wo er in Deckung gegangen ist
        self.innen = Innenleben(self.merkmale or {}, self.rnd)
        self.lagebild = []            # gehoerte Orte: [Ort, Ebene, Zeit, Art]
        self._kameraden_da = {}       # Nummer -> Kaempfer, der eben noch stand
        self._feinde_da = {}          # Wesen -> zuletzt gesehen, solange es lebt
        self._abschuesse = []         # (Zeit, Staerke) der eigenen Seite in der Naehe
        self._verluste = []
        self._zuversicht_rest = 0.0
        self._umschau_rest = self.rnd.uniform(*K.MORAL["umschau"])
        self._umschau_bis = 0.0
        self._umschau_punkt = None
        self._bedenk_rest = 0.0
        self._vorige = None           # die Aktion vor dem Wechsel (Bedenkzeit)
        self._rang_vorher = 0.0
        self._feuerte = False
        self._flucht = None           # (Ort, bis wann)
        self._panik_vorher = False
        self._abwarten = 0.0          # so lange wartet er schon in der Deckung
        self._lehnen = None           # aus der Deckung schiessen: dict(phase, platz, punkt, bis)
        self._ecke = None             # Panik in Deckung: wohin er sich verkriecht
        self._wechsel = None          # Panik: die bessere Deckung, zu der er laeuft (0.34.48)
        self.erinnerung = {}          # Wesen -> (Ort, Ebene, Zeit), laenger als gesehen (0.34.50)
        self.beschossen_von = {}      # Wesen -> (Ort, Ebene, Zeit): wer ihn zuletzt traf (0.34.50)
        self.zuruf = None             # was er gerade zuruft: dict(feinde, bis, text) (0.34.50)
        self.zugerufen = {}           # Wesen -> (Ort, Ebene, Zeit): was ihm zugerufen wurde
        self._angesagt = {}           # Wesen -> Zeit: wen er zuletzt angesagt hat
        self._umstellen = None        # wohin er geht, um nicht flankiert zu sein (0.34.50)
        self.funk_laeuft = None       # dict(art, bis, text): er spricht gerade in sein Funkgeraet
        # Wie sein letzter Spruch ausging (seit 0.34.58): (Zeit, "durch" oder
        # "abgebrochen") - der Testmodus zeigt es am Funker.
        self.funk_ende = None
        self._rede_rest = self.rnd.uniform(3.0, 6.0)   # bis er beim Suchen etwas sagt

    def gehirn_neu(self) -> None:
        """Ein frisches Gehirn aus den Daten - zu jedem Leben, und im
        Testmodus nach KI-DATEN NEU LADEN."""
        d = wesen_daten.daten()
        sp = d.spezies.get(self.spezies)
        if self.merkmale is None:
            # Merkmale gehoeren zum Bot, nicht zum Leben: wer mutig ist,
            # bleibt es auch nach dem Wiedereinstieg.
            self.merkmale = sp.merkmale_wuerfeln(self.rnd) if sp else {}
        erzwungen = self.gehirn.erzwungen if self.gehirn is not None else None
        self.gehirn = d.gehirn(self.spezies, self.merkmale, self.rnd) if sp else None
        if self.gehirn is not None:
            self.gehirn.erzwungen = erzwungen
        self.goap_rest = 0.0
        self._aktion_lief = None
        self._druck_lief = False

    # ── Ereignisse fuer das Innenleben ────────────────────────────
    def kugel_vorbei(self) -> None:
        self.innen.ereignis("vorbei")

    def _getroffen(self) -> None:
        super()._getroffen()
        k = self.k
        von = getattr(k, "zuletzt_von", None)
        von = getattr(von, "von", von)
        if (von is not None and hasattr(von, "pos") and von is not k and getattr(von, "lebt", False)
                and self.ist_feind(von)):
            # Wer auf ihn schiesst (seit 0.34.50): den nimmt er als Naechsten,
            # und von dort her darf er nicht offen stehen (flankiert). Nur ein
            # Gegner (seit 0.34.58): traf ihn die Streuung eines Kameraden,
            # stand der als Gegner in der Lage des Trupps, und ein Abschnitt
            # schaute zu ihm.
            self.beschossen_von[von] = (pygame.Vector2(von.pos), getattr(von, "ebene", k.ebene),
                                        self.g.welt.zeit)
            t = self.trupp
            if t is not None and kampffaehig(von) and t.in_kontakt(k):
                # Wer getroffen wird, schreit es heraus - woher, weiss dann
                # jeder in Hoerweite (seit 0.34.54). Sonst schoss einer den
                # Retter nieder, und die anderen wussten nichts von ihm.
                t.lage[von] = [pygame.Vector2(von.pos), getattr(von, "ebene", k.ebene), self.g.welt.zeit]
                self._merk_vergessen()
        self.innen.ereignis("getroffen")
        if k.leben < K.BOTS["deckung_leben"]:
            self.innen.ereignis("angeschlagen")
        von = getattr(k, "zuletzt_von", None)
        von = getattr(von, "von", von)
        if von is not None and hasattr(von, "pos"):
            richtung = math.degrees(math.atan2(von.pos.y - k.pos.y, von.pos.x - k.pos.x))
            ab = (richtung - self.blick + 180.0) % 360.0 - 180.0
            if abs(ab) > 70.0:
                self.innen.ereignis("seite")

    def fehler_faktor(self) -> float:
        """Unter Stress zittert die Hand, in Panik schiesst er fast blind -
        und wer eben wiederbelebt wurde, zielt schlechter (0.34.40)."""
        f = 1.0 + 0.8 * self.innen.stress
        if self.innen.panik:
            f *= 2.5
        if self.geschwaecht:
            f *= K.VERWUNDET["danach_fehler"]
        return f

    def traut_sich(self) -> bool:
        """Im Freien stehen bleiben und anlegen (seit 0.34.169, K.BOTS
        anlegen): nicht unterdrueckt, keine Panik, wenig Stress - und
        zuversichtlich, ein Draufgaenger oder ganz ruhig."""
        a = K.BOTS["anlegen"]
        innen = self.innen
        if self.unterdrueckt > 0.0 or innen.panik or innen.stress > a["stress_bis"]:
            return False
        if self.gehirn is not None and self.gehirn.fakten.get("bergung_halten"):
            return False             # waehrend einer geborgen wird: nicht offen stehen
        return (innen.stufe >= a["stufe_ab"] or innen.stress <= a["ruhig_bis"]
                or self._draufgaenger())

    # ── Sinne ─────────────────────────────────────────────────────
    def _gefahr(self):
        """Wo der Gegner ist, vor dem er sich in Acht nimmt: (Ort, Ebene,
        Wesen) - der, den er sieht, sonst der zuletzt gesehene. Waehrend
        einer geborgen wird, der, der den Retter treffen koennte (0.34.54)."""
        z = self.ziel
        if z is not None and self.ziel_ok(z):
            return pygame.Vector2(z.pos), z.ebene, z
        if self.gehirn is not None and self.gehirn.fakten.get("bergung_halten"):
            b = self.bergung_bedrohung()
            if b is not None:
                return b
        return self.letzter_feind()

    def _blick_ohne_ziel(self, will):
        """Kennt er einen Gegner, behaelt er ihn im Blick, auch wenn er
        gerade nichts anvisiert - wer sich umsetzt, ausweicht oder zur
        Stellung geht, dreht ihm nicht den Ruecken zu (seit 0.34.55).
        Vorher schaute er in die Laufrichtung, und mit dem Umschauen
        dazwischen drehte er sich dabei oft einmal ganz um sich selbst
        (gemeldet: "teils drehen sich bots ... um 360 grad, wobei das nie
        irgendeinen vorteil oder sinn hat"). In Panik rennt er und schaut,
        wohin er rennt.

        Kennt er keinen, schaut er in seinen Sektor im Trupp, sonst - ohne
        Kontakt - in die Richtung der Linie (die dreht sich traege), solange
        er nicht entgegengesetzt laeuft; sonst dorthin, wo er etwas
        vermutet. Erst wenn nichts davon passt, wohin er geht: wer langsam
        einen Bogen zur Stellung lief, drehte sich sonst mit ihm."""
        k = self.k
        nah = K.BOTS["blick_gefahr_nah"]
        gefahr = self._gefahr() if not self.innen.panik else None
        naechster = self._naechster_bekannter() if gefahr is not None else None
        if naechster is not None and k.pos.distance_to(naechster) < k.pos.distance_to(gefahr[0]) \
                * K.BOTS["blick_naechster_anteil"]:
            # Ein bekannter Gegner viel naeher als der zuletzt gesehene (seit
            # 0.34.212, gemeldet: "Bots laufen auf Gegner zu, waehrend sie von
            # ihnen weggedreht sind"): ihn im Blick - vorher blieb der Blick
            # beim alten, und er ging dem gemeldeten mit dem Ruecken entgegen.
            return naechster
        if gefahr is not None and gefahr[1] == k.ebene and k.pos.distance_to(gefahr[0]) > nah:
            return pygame.Vector2(gefahr[0])
        if self.innen.panik:
            return super()._blick_ohne_ziel(will)
        t = self.trupp
        if t is not None:
            sektor = t.blicke.get(k.nummer)
            if sektor is not None and k.pos.distance_to(sektor) > nah:
                return pygame.Vector2(sektor)
            richtung = getattr(t, "_linie_richtung", None)
            if t.front is None and richtung is not None:
                abweichung = abs((richtung.angle_to(will) + 180.0) % 360.0 - 180.0) \
                    if will.length_squared() > 0.01 else 0.0
                if abweichung <= K.BOTS["blick_linie_weit"]:
                    return k.pos + richtung * 120
        v = self.verdacht
        if v is not None and v[1] == k.ebene and v[2] >= self.g.welt.zeit and k.pos.distance_to(v[0]) > nah:
            return pygame.Vector2(v[0])
        erinnert = self._erinnerter_feind()
        if erinnert is not None:
            return erinnert
        return super()._blick_ohne_ziel(will)

    def _naechster_bekannter(self):
        """Der naechste Gegner, den er kennt (selbst gesehen, vom Trupp gemeldet,
        zugerufen) - frisch, auf seiner Ebene, naeher als blick_naechster."""
        k = self.k
        b = K.BOTS
        jetzt = self.g.welt.zeit
        orte = [ort for w, (ort, ebene, zeit) in self.gesehen.items()
                if ebene == k.ebene and jetzt - zeit <= b["blick_gedaechtnis"] and kampffaehig(w)]
        if self.trupp is not None:
            orte += [ort for ort, ebene, w in self.trupp.feinde(k.ebene) if kampffaehig(w)]
        orte += [ort for w, (ort, ebene, zeit) in self.zugerufen.items()
                 if ebene == k.ebene and kampffaehig(w) and jetzt - zeit <= K.SPRECHEN["gedaechtnis"]]
        bester, best_d = None, b["blick_naechster"]
        for ort in orte:
            d = k.pos.distance_to(ort)
            if b["blick_gefahr_nah"] < d < best_d:
                bester, best_d = pygame.Vector2(ort), d
        return bester

    def _erinnerter_feind(self):
        """Die letzte Stelle des Gegners, den er zuletzt sah - auch wenn er fuer
        die Taktik schon zu alt ist (seit 0.34.207, K.BOTS blick_gedaechtnis):
        dorthin schaut er beim Gehen, statt in die Laufrichtung. Gemeldet:
        Bots liefen "mit dem Ruecken zum Gegner um eine Ecke rum"."""
        k = self.k
        b = K.BOTS
        jetzt = self.g.welt.zeit
        bestes = None
        for w, (ort, ebene, zeit) in self.gesehen.items():
            if ebene != k.ebene or jetzt - zeit > b["blick_gedaechtnis"]:
                continue
            if not getattr(w, "lebt", False) or getattr(w, "am_boden", False):
                continue
            d = k.pos.distance_to(ort)
            if d <= b["blick_gefahr_nah"] or d > b["blick_erinnern_weite"]:
                continue
            if bestes is None or zeit > bestes[1]:
                bestes = (ort, zeit)
        return pygame.Vector2(bestes[0]) if bestes is not None else None

    def druck_pause_faktor(self) -> float:
        """Feuerschutz fuer einen Retter (seit 0.34.54): kurze Pausen, damit
        der Gegner den Kopf unten behaelt."""
        if self.gehirn is not None and self.gehirn.fakten.get("bergung_halten"):
            return K.BOTS["schutz_pause"]
        return 1.0

    def bedroht_bergung(self, ort, ebene) -> bool:
        """Koennte, wer bei `ort` steht, den Retter oder den Liegenden
        treffen? Nur im Trupp, waehrend einer geborgen wird."""
        t = self.trupp
        b = t.bergung if t is not None else None
        if b is None:
            return False
        welt = self.g.welt
        ziele = [b["opfer"]] + [m for m in t.lebende() if m.nummer in b["retter"]]
        reicht = max(K.BOTS["reichweite"].values())
        return any(x.ebene == ebene and x.pos.distance_to(ort) <= reicht
                   and welt.deckung(ort, x.pos, ebene) == "" for x in ziele)

    def bergung_bedrohung(self):
        """Der bekannte Gegner, der den Retter oder den Liegenden treffen
        koennte, der naechste zu ihm - (Ort, Ebene, Wesen) oder None."""
        k = self.k
        jetzt = self.g.welt.zeit
        # Einen Denktakt lang gilt die Antwort: _gefahr fragt fast jeden
        # Schritt, und jede Antwort kostet je Kandidat eine Sichtlinie zu
        # Retter und Liegendem - gemessen der teuerste Teil eines Gefechts
        # mit vielen Liegenden (seit 0.34.55).
        merk = getattr(self, "_bedrohung_merk", None)
        if merk is not None and 0.0 <= jetzt - merk[0] < K.BOTS["takt"]:
            return merk[1]
        wert = self._bergung_bedrohung_suchen(k, jetzt)
        self._bedrohung_merk = (jetzt, wert)
        return wert

    def _bergung_bedrohung_suchen(self, k, jetzt):
        kandidaten = list(self.trupp.feinde(k.ebene)) if self.trupp is not None else []
        for w, (ort, ebene, zeit) in self.gesehen.items():
            if kampffaehig(w) and ebene == k.ebene and jetzt - zeit <= K.BOTS["gedaechtnis"]:
                kandidaten.append((pygame.Vector2(w.pos if jetzt - zeit < 0.2 else ort), ebene, w))
        # Wer schiesst, ist zu hoeren, auch hinter Mauer und Rauch: dorthin
        # haelt er nieder, auch ohne ihn zu sehen.
        freunde = [x.pos for x in self.kameraden() if x.ebene == k.ebene] + [k.pos]
        for ort, ebene, zeit, art in self.lagebild:
            if art == "schuss" and ebene == k.ebene and jetzt - zeit <= K.BOTS["schutz_hoeren"] \
                    and all(ort.distance_to(f) > K.BOTS["schutz_fremd"] for f in freunde):
                # Was mitten zwischen den eigenen Leuten knallte, war eine
                # Granate, kein Schuetze - dorthin nicht (gesehen 0.34.54).
                kandidaten.append((pygame.Vector2(ort), ebene, None))
        # Wer ist am gefaehrlichsten fuer den, der birgt? Seit 0.34.80 nicht
        # mehr der naechste zum Schuetzen selbst (gemeldet: "Feuerschutz ist
        # da, aber er schuetzt nicht unbedingt genau die bergende Person"),
        # sondern zuerst wer freie Linie auf einen Retter hat.
        b = K.BOTS
        welt = self.g.welt
        t = self.trupp
        berg = t.bergung if t is not None else None
        retter = ([m for m in t.lebende() if m.nummer in berg["retter"]]
                  if berg is not None else [])
        bester = None
        for ort, ebene, w in kandidaten:
            if (w is not None and not kampffaehig(w)) or not self.bedroht_bergung(ort, ebene):
                continue
            # Vom Schuetzen aus gemessen: wer einen fernen Gegner waehlt,
            # muss sich dafuer oft offen hinstellen (tests/test_verhalten.py).
            d = k.pos.distance_to(ort)
            if any(x.ebene == ebene and welt.deckung(ort, x.pos, ebene) == ""
                   for x in retter):
                d -= b["schutz_retter_linie"]
            if bester is None or d < bester[0]:
                bester = (d, (pygame.Vector2(ort), ebene, w))
        return None if bester is None else bester[1]

    def _in_deckung(self) -> bool:
        p = self._deckung_platz
        if p is None:
            return False
        # Wer gerade aus der Deckung heraus schiesst (tun_aus_deckung), steht
        # ein Stueck daneben - und ist trotzdem in seiner Deckung.
        lehnt = self._lehnen is not None and self._lehnen["platz"] == p
        # Wer sich in Panik verkriecht (tun_verkriechen), geht nur einen Weg,
        # der ganz gedeckt ist - auch der zaehlt noch als seine Deckung, sonst
        # plante er mitten darin die Flucht.
        kriecht = self._ecke is not None
        weite = 20.0
        if lehnt:
            weite = K.BOTS["lehnen_weite"]
        elif kriecht:
            weite = K.BOTS["ecke_radien"][-1] + 20.0
        if self.k.pos.distance_to(p) > weite:
            return False
        gefahr = self._gefahr()
        if lehnt or kriecht or gefahr is None:
            return True
        return self.dicht_gedeckt(self.k.pos, gefahr[0])

    def dicht_gedeckt(self, p, gegen) -> bool:
        """Steht die Deckung zwischen ihm und `gegen` dicht vor ihm? Weit
        hinter einer Kiste, die nur irgendwo dazwischen steht, ist er nicht
        in Deckung (seit 0.34.48, gemeldet: "dass sie trotzdem denken, dass
        sie in Deckung sind, wenn sie recht weit hinter der Deckung stehen
        ... sie sollen schon an die Deckung rangehen")."""
        welt = self.g.welt
        k = self.k
        gegen = pygame.Vector2(gegen)
        hin = gegen - p
        if hin.length_squared() < 1.0:
            return False
        nah = p + hin.normalize() * min(hin.length(), K.BOTS["deckung_dicht"])
        return welt.deckung(gegen, p, k.ebene) != "" and welt.deckung(nah, p, k.ebene) != ""

    def erinnern(self) -> None:
        """Wo er Gegner zuletzt sah, laenger als `gesehen` (seit 0.34.50):
        hinter Rauch vergass er sie sonst nach vier Sekunden - und hielt den
        Verwundeten fuer gedeckt, sobald der Rauch stand."""
        jetzt = self.g.welt.zeit
        for w, (ort, ebene, zeit) in self.gesehen.items():
            alt = self.erinnerung.get(w)
            if alt is None or zeit > alt[2]:
                self.erinnerung[w] = (pygame.Vector2(ort), ebene, zeit)
        for w in list(self.erinnerung):
            if (not w.lebt or getattr(w, "am_boden", False)
                    or jetzt - self.erinnerung[w][2] > K.BOTS["erinnerung"]):
                del self.erinnerung[w]
        self._merk_vergessen()

    # ── Denktakt nach Lage (seit 0.34.208, bots.BotHirn.denk_klasse) ─
    def _in_not(self) -> bool:
        return bool(self.gehirn is not None and self.gehirn.fakten.get("granate_nah"))

    def _kennt_feinde(self) -> bool:
        if super()._kennt_feinde() or self.zugerufen or self.lagebild or self.beschossen_von:
            return True
        if self.sturm is not None or self.peilung is not None:
            return True
        t = self.trupp
        if t is not None and t.lage:
            return True
        f = self.gehirn.fakten if self.gehirn is not None else {}
        return bool(f.get("feind_bekannt") or f.get("feind_gehoert") or f.get("spur_offen")
                    or f.get("schuetze_gepeilt") or f.get("kamerad_liegt"))

    def geweckt(self) -> None:
        super().geweckt()
        self.goap_rest = 0.0              # gleich neu entscheiden

    def _bald_entscheiden(self) -> None:
        self.goap_rest = 0.0              # beim naechsten Denken neu entscheiden

    # ── Merkzettel (seit 0.34.208) ────────────────────────────────
    def _merk_vergessen(self) -> None:
        """Sein Wissen hat sich geaendert: was er sich in diesem Denkschritt
        gemerkt hat (BotHirn.eingabe), gilt nicht mehr."""
        merk = self._merk
        if merk:
            merk.clear()

    def _gemerkt(self, name: str, rechnen):
        """Die Liste von Orten, einmal je Denkschritt gerechnet - jedes Mal
        als neue Liste mit neuen Vektoren, weil Aufrufer sie veraendern."""
        merk = self._merk
        if merk is None:
            return rechnen()
        basis = merk.get(name)
        if basis is None:
            basis = merk[name] = rechnen()
        elif MERK_PRUEFEN:
            self._merk = None             # ganz frisch, auch was darunter gemerkt ist
            try:
                frisch = rechnen()
            finally:
                self._merk = merk
            if not _gleich(basis, frisch):
                MERK_ABWEICHUNGEN.append((self.g.welt.zeit, self.k.name, name, len(basis), len(frisch)))
        return [pygame.Vector2(o) for o in basis]

    def bedrohungs_orte(self) -> list:
        """Was er weiss (feind_orte) und woran er sich erinnert."""
        return self._gemerkt("bedrohungs_orte", self._bedrohungs_orte_rechnen)

    def _bedrohungs_orte_rechnen(self) -> list:
        raus = self.feind_orte()
        if not self.erinnerung:
            return raus
        raster = {}
        for o in raus:
            _raster_dazu(raster, o)
        for w, (ort, ebene, _z) in self.erinnerung.items():
            if ebene == self.k.ebene and not _raster_nah(raster, ort, 1600.0):
                o = pygame.Vector2(ort)
                raus.append(o)
                _raster_dazu(raster, o)
        return raus

    def fest_gedeckt(self, pos, ebene, orte=None) -> bool:
        """Dicht gedeckt vor jedem Gegner, den er kennt oder an den er sich
        erinnert - ohne Rauch: dorthin zieht er einen Verwundeten, bevor er
        ihm aufhilft (seit 0.34.48)."""
        # So weit wie beim Bedrohen eines Liegenden (gedeckt): wer etwas
        # weiter weg steht als ein Bot sieht, trifft trotzdem noch - mit der
        # Sicht als Grenze galt einer nach drei Schritten als gedeckt.
        weite_q = (K.VERWUNDET["bedrohung"] * 1.5) ** 2
        for o in (self.bedrohungs_orte() if orte is None else orte):
            if o.distance_squared_to(pos) <= weite_q and not self.dicht_gedeckt(pos, o):
                return False
        return True

    def sicher_gedeckt(self, pos, ebene) -> bool:
        """Fest gedeckt - und auch ein Stueck daneben noch (seit 0.34.52).
        Wer genau auf der Kante lag, war ein Bild gedeckt und das naechste
        nicht: der Retter suchte jedes Mal einen neuen Platz und zog ihn an
        der Mauer vorbei ins Freie."""
        # Je Stelle einmal je Denkschritt (seit 0.34.208): das Bergen fragt
        # fuer den Liegenden in fuehlen und gleich wieder beim Ziehen.
        merk = self._merk
        schl = ("sicher_gedeckt", float(pos[0]), float(pos[1]), ebene)
        if merk is not None and schl in merk and not MERK_PRUEFEN:
            return merk[schl]
        orte = self.bedrohungs_orte()
        r = K.VERWUNDET["deckung_rand"]
        pos = pygame.Vector2(pos)
        wert = all(self.fest_gedeckt(pos + d, ebene, orte)
                   for d in (pygame.Vector2(0, 0), pygame.Vector2(r, 0), pygame.Vector2(-r, 0),
                             pygame.Vector2(0, r), pygame.Vector2(0, -r)))
        if merk is not None:
            if MERK_PRUEFEN and schl in merk and merk[schl] != wert:
                MERK_ABWEICHUNGEN.append((self.g.welt.zeit, self.k.name, "sicher_gedeckt", merk[schl], wert))
            merk[schl] = wert
        return wert

    def feind_orte(self, ohne=None) -> list:
        """Alle Orte auf seiner Ebene, an denen er Gegner weiss: gesehen
        (frisch), gehoert und - im Trupp - gesagt bekommen. `ohne`: diesen
        Ort nicht."""
        raus = self._gemerkt("feind_orte", self._feind_orte_rechnen)
        if ohne is not None:
            raus = [o for o in raus if o.distance_squared_to(ohne) > 900.0]
        return raus

    def _feind_orte_rechnen(self) -> list:
        k = self.k
        ebene_k = k.ebene
        jetzt = self.g.welt.zeit
        raus = []
        raster = {}
        gedaechtnis = K.BOTS["gedaechtnis"]
        for w, (ort, ebene, zeit) in self.gesehen.items():
            if kampffaehig(w) and ebene == ebene_k and jetzt - zeit <= gedaechtnis:
                o = pygame.Vector2(w.pos if jetzt - zeit < 0.2 else ort)
                raus.append(o)
                _raster_dazu(raster, o)
        if self.trupp is not None:
            for ort, ebene, w in self.trupp.feinde(ebene_k):
                if not _raster_nah(raster, ort, 1600.0):
                    raus.append(ort)
                    _raster_dazu(raster, ort)
        gedaechtnis = K.SPRECHEN["gedaechtnis"]
        for w, (ort, ebene, zeit) in self.zugerufen.items():
            if (ebene == ebene_k and jetzt - zeit <= gedaechtnis and kampffaehig(w)
                    and not _raster_nah(raster, ort, 1600.0)):
                o = pygame.Vector2(ort)
                raus.append(o)
                _raster_dazu(raster, o)
        for ort, ebene, zeit, _art in self.lagebild:
            if ebene == ebene_k and not _raster_nah(raster, ort, 3600.0):
                o = pygame.Vector2(ort)
                raus.append(o)
                _raster_dazu(raster, o)
        return raus

    def _lagebild_auffrischen(self) -> None:
        """Was er hoert: Schuesse und Knalle der anderen Seite, und die
        Schritte eines Gegners in der Naehe - durch eine Wand nur naeher.
        Alles nur ungefaehr, wie ein Mensch es hoert."""
        k = self.k
        b = K.BOTS
        g = self.g
        jetzt = g.welt.zeit
        neu = []
        for (ort, ebene, zeit, fraktion, weite) in getattr(g, "_bot_geraeusche", ()):
            if jetzt - zeit > 0.25 or fraktion == k.fraktion:
                continue
            if k.pos.distance_to(ort) <= weite:
                neu.append((ort, ebene, "schuss", 55.0))
        if self.geblendet <= 0.0:
            for w in self._kandidaten():
                if w in self.gesehen and jetzt - self.gesehen[w][2] < 0.2:
                    continue
                tempo = getattr(w, "tempo", None)
                v = tempo.length() if tempo is not None else 0.0
                if v >= b["schritte_tempo"][0]:
                    weite = b["schritte"][0]
                elif v >= b["schritte_tempo"][1]:
                    weite = b["schritte"][1]
                else:
                    continue
                if w.ebene != k.ebene:
                    continue
                # Die Sichtlinie nur, wo sie etwas aendert: weiter weg hoert
                # er ihn ohnehin nicht, naeher auch durch die Wand (seit
                # 0.34.57 - vorher fuer jeden Laufenden auf der Karte).
                d = k.pos.distance_to(w.pos)
                if d > weite:
                    continue
                if (d > weite * b["schritte_wand"]
                        and not g.welt.sicht_frei(k.pos, w.pos, k.ebene)):
                    continue
                neu.append((w.pos, w.ebene, "schritte", 25.0))
        for ort, ebene, art, unscharf in neu:
            p = pygame.Vector2(ort) + pygame.Vector2(self.rnd.uniform(-unscharf, unscharf),
                                                     self.rnd.uniform(-unscharf, unscharf))
            for eintrag in self.lagebild:
                if eintrag[1] == ebene and eintrag[0].distance_to(p) < 70.0:
                    eintrag[0] = (eintrag[0] + p) / 2
                    eintrag[2] = jetzt
                    eintrag[3] = art
                    break
            else:
                self.lagebild.append([p, int(ebene), jetzt, art])
                if not self._erklaert(p, ebene):
                    self.innen.ereignis("gehoert")
                    self._umschau_rest = 0.0       # gleich hinsehen
        self.lagebild = [e for e in self.lagebild if jetzt - e[2] <= b["lagebild"]][-12:]
        self._merk_vergessen()

    def _erklaert(self, ort, ebene) -> bool:
        """Sieht er dort schon einen Gegner? Dann ist das Geraeusch nichts Neues."""
        jetzt = self.g.welt.zeit
        for w, (o, e, zeit) in self.gesehen.items():
            if e == ebene and jetzt - zeit < 0.5 and w.pos.distance_to(ort) < 90.0:
                return True
        return False

    def unerklaert(self):
        """Das frischeste Geraeusch, zu dem er keinen Gegner sieht - oder None."""
        jetzt = self.g.welt.zeit
        for ort, ebene, zeit, _art in reversed(self.lagebild):
            if ebene == self.k.ebene and jetzt - zeit < 3.0 and not self._erklaert(ort, ebene):
                return ort
        return None

    def granate_nah(self):
        """Eine scharfe Granate (oder ein Molotow im Flug), die er sieht und
        deren Wirkungskreis ihn erreicht: (Ort, Radius) - oder None."""
        k = self.k
        welt = self.g.welt
        b = K.BOTS
        if self.geblendet > 0.0:
            return None
        beste = None
        # Die Granaten einmal je Schritt herausgesucht (seit 0.34.149,
        # Welt.wesen_auszug) statt je Bot alle Wesen durchzugehen.
        for w in welt.wesen_auszug("granaten", _ist_granate):
            if not isinstance(w, Granate) or not w.lebt or w.ebene != k.ebene:
                continue
            d = w.daten
            if d.get("rauch") or d.get("blend") or d.get("knaller") or d.get("gerade"):
                continue
            # Gas wie Feuer (seit 0.34.70): auch eine Gasdose meidet er.
            r = d.get("radius", 0.0) or (40.0 if d.get("feuer") or d.get("gas") else 0.0)
            if r <= 0.0:
                continue
            ab = k.pos.distance_to(w.pos)
            if ab > b["granate_sieht"] or ab > r + b["granate_abstand"]:
                continue
            if not welt.sicht_frei(k.pos, w.pos, k.ebene):
                continue
            if beste is None or ab < beste[2]:
                beste = (pygame.Vector2(w.pos), r, ab)
        return None if beste is None else beste[:2]

    def _zuversicht_rechnen(self) -> None:
        """Days Gone: eigene Seite gegen andere Seite, was er weiss."""
        k = self.k
        m = K.MORAL
        jetzt = self.g.welt.zeit
        weite = m["zuversicht_weite"]
        freunde = [(staerke(x), faktor_von(x)) for x in self.kameraden()
                   if x.ebene == k.ebene and x.pos.distance_to(k.pos) <= weite]
        feinde = []
        for w, (ort, ebene, zeit) in self.gesehen.items():
            if not kampffaehig(w) or jetzt - zeit > K.BOTS["gedaechtnis"]:
                continue
            c = faktor_von(w)
            # Wer auf ihn zustuermt, macht Eindruck (Days Gone: wer den
            # Spieler angreifen laesst, belohnt ihn fuer Mut).
            tempo = getattr(w, "tempo", None)
            if tempo is not None and tempo.length() > 60.0 * K.BEWEGUNG["lauf"]:
                hin = k.pos - w.pos
                if hin.length_squared() > 1.0 and tempo.normalize().dot(hin.normalize()) > 0.6:
                    c *= 1.3
            feinde.append((staerke(w), c))
        for ort, ebene, zeit, _art in self.lagebild:
            if ebene == k.ebene and not self._erklaert(ort, ebene):
                feinde.append((0.6, 1.0))     # gehoert, nicht gesehen: halb so schwer
        abbau = m["verlust_abbau"]
        getoetet = sum(s * math.exp(-(jetzt - t) / abbau) for t, s in self._abschuesse)
        verloren = sum(s * math.exp(-(jetzt - t) / abbau) for t, s in self._verluste)
        self.innen.zuversicht_setzen(zuversicht_rechnen(staerke(k), freunde, feinde,
                                                        getoetet, verloren))

    def _verluste_zaehlen(self) -> None:
        """Wer von der eigenen Seite eben fiel, und wen sie erwischt hat."""
        k = self.k
        jetzt = self.g.welt.zeit
        weite = K.MORAL["zuversicht_weite"]
        da = {}
        for x in self.kameraden():
            if not getattr(x, "am_boden", False):
                da[x.nummer] = x
        for nummer, x in self._kameraden_da.items():
            if nummer in da:
                continue
            if x.ebene == k.ebene and x.pos.distance_to(k.pos) <= weite * 1.4:
                self._verluste.append((jetzt, max(0.5, staerke(x) or 1.0)))
                self.innen.ereignis("kamerad")
        self._kameraden_da = da
        for w in list(self._feinde_da):
            if not w.lebt or getattr(w, "am_boden", False):
                ort = self._feinde_da.pop(w)
                if ort.distance_to(k.pos) <= weite * 1.4:
                    self._abschuesse.append((jetzt, 1.0))
                    self.innen.ereignis("abschuss")
        for w, (ort, ebene, zeit) in self.gesehen.items():
            # Ein Liegender kam sonst jedes Bild wieder dazu - und zaehlte im
            # naechsten wieder als Abschuss (gefunden 0.34.52).
            if kampffaehig(w) and jetzt - zeit < 1.0:
                self._feinde_da[w] = pygame.Vector2(ort)
        self._abschuesse = self._abschuesse[-10:]
        self._verluste = self._verluste[-10:]

    def fuehlen(self):
        """(Fakten, Zahlen) - was er ueber seine Lage weiss. Welche es gibt,
        steht oben in wesen/bots.txt."""
        k = self.k
        g = self.g
        z = self.ziel
        self.erinnern()
        self._ansagen()
        for w in list(self.zugerufen):
            if not kampffaehig(w) or self.g.welt.zeit - self.zugerufen[w][2] > K.SPRECHEN["gedaechtnis"]:
                del self.zugerufen[w]
        self._merk_vergessen()
        sichtbar = z is not None and self.ziel_ok(z)
        gefahr = self._gefahr()
        zone = self._zone()
        im_kreis = (zone is not None and k.ebene == zone[1]
                    and k.pos.distance_to(zone[0]) <= K.ZONE["radius"] * 0.75)
        d = k.waffe_daten
        magazin_leer = k.nachlade_rest > 0 or (d.get("art") == "schuss"
                                               and k.magazin.get(k.waffe_name, 0) <= 0)
        gegen = gefahr[2] if gefahr is not None else None
        innen = self.innen
        waffe = k.waffe_name
        ziel_leben = (z.leben / max(1.0, getattr(z, "max_leben", 100.0))) if sichtbar else 1.0
        fakten = dict(
            feind_sichtbar=sichtbar,
            linie_frei=sichtbar and self.linie != "hindernis",
            feind_bekannt=gefahr is not None,
            feind_gehoert=self.unerklaert() is not None,
            # Eine Stelle, an der ein verschwundener Gegner zuletzt war
            # (seit 0.34.80, bots.Hirn.spur_offen).
            spur_offen=gefahr is None and self.spur_offen() is not None,
            munition_da=bool(self._waffen_mit_munition()),
            magazin_leer=magazin_leer,
            granate_da=self._wurf_platz() >= 0
            and K.WAFFEN[k.waffen[self._wurf_platz()]].get("radius", 0.0) > 0.0,
            angeschlagen=k.leben < K.BOTS["deckung_leben"],
            getroffen=self.getroffen_rest > 0.0,
            unterdrueckt=self.unterdrueckt > 0.0,
            in_deckung=self._in_deckung(),
            beruhigt=innen.stress < 0.3,
            kamerad_liegt=self._wem_helfen() is not None,
            kamerad_braucht_schutz=any(braucht_schutz(x) for x in self.kameraden()),
            kamerad_flankiert=gegen is not None and not rolle_frei(g, gegen, "flanke", k),
            flanke_frei=(gegen is not None and self.flanke_pause <= 0.0
                         and rolle_frei(g, gegen, "flanke", k)),
            zone_aktiv=zone is not None,
            im_kreis=im_kreis,
            sturm_plan=self.sturm is not None,
            granate_nah=self.granate_nah() is not None,
            panik=innen.panik,
            darf_fliehen=bool(getattr(g, "bot_fliehen", False)),
            eingeschossen=innen.eingeschossen >= K.MORAL["eingeschossen_ab"],
            waffe_mg=waffe == "lmg",
            waffe_auto=waffe in K.BOTS["feuer"],
            feinde_gruppe=sichtbar and len(self.gruppe_um(z)) >= 2,
            ziel_fast_tot=sichtbar and ziel_leben < 0.3,
            flankiert=self.flankiert(),
        )
        # Ein Schuetze, den keiner sieht, aber dessen Kugeln man gepeilt hat
        # (seit 0.34.168): Feuer auf die Stelle oder in die Richtung.
        peil = self.peil_lage() if not sichtbar and gefahr is None else None
        fakten["schuetze_gepeilt"] = peil is not None
        fakten["gepeilt_viele"] = peil is not None and peil["viele"]
        fakten.update(self._trupp_fakten())
        fakten.update(self._bergung_fakten())
        fakten["geschwaecht"] = self.geschwaecht
        werte = dict(leben=k.leben / max(1.0, k.max_leben),
                     abstand=k.pos.distance_to(gefahr[0]) if gefahr else 9999.0,
                     stress=round(innen.stress, 3),
                     zuversicht=self._zuversicht_wert(),
                     unschaerfe=innen.unschaerfe())
        return fakten, werte

    def _zuversicht_wert(self) -> float:
        """Die Zuversicht fuer seine Entscheidungen, 0 bis 1. Ohne Uebermut
        (Gefecht.bot_uebermut, seit 0.34.58) hoechstens neutral: Angst
        zaehlt, Uebermut nicht."""
        wert = self.innen.stufe / 4.0
        if not getattr(self.g, "bot_uebermut", False):
            wert = min(wert, 0.5)
        return wert

    # ── Im Trupp (seit 0.34.39) ───────────────────────────────────
    def _trupp_fakten(self) -> dict:
        """Was er ueber seinen Trupp weiss. Ohne Trupp - oder als Letzter
        uebrig - ist alles falsch, und er ist ein Bot wie jeder andere."""
        t = self.trupp
        k = self.k
        leer = dict(im_trupp=False, ist_fuehrer=False, hat_funk=False, allein=False,
                    in_formation=True, trupp_rueckzug=False, trupp_druck=False,
                    trupp_halten=False, welle_dran=False, flanke_rolle=False,
                    trupp_unterlegen=False, hilfe_gerufen=False, lage_neu=False,
                    antwort_offen=False, hilfe_zugesagt=False, rauch_da=False,
                    trupp_igel=False, trupp_engstelle=False, funk_sendet=False,
                    funk_fast_durch=False, stelle_befohlen=False)
        rauch = self._rauch_platz() >= 0
        leute = t.lebende() if t is not None else None
        if t is None or len(leute) < 2 or k not in leute:
            leer["rauch_da"] = rauch
            return leer
        fuehrer = t.fuehrt(k)
        funk = bool(getattr(k, "funkgeraet", False))
        p = t.stellung(k)
        return dict(
            im_trupp=True,
            ist_fuehrer=fuehrer,
            hat_funk=funk,
            allein=not t.in_kontakt(k),
            # Im Marsch weiter (seit 0.34.58): wer ein paar Schritte neben
            # seinem Platz im Keil ging, rannte sonst hin, blieb stehen und
            # fiel wieder zurueck - Stop and Go.
            in_formation=p is None or (k.pos.distance_to(p) <= K.TRUPP[
                "marsch_toleranz" if t.marsch else "stellung_weite"]
                and not (t.marsch and t.fuehrer is not None and t.fuehrer.ebene != k.ebene)),
            trupp_rueckzug=t.zustand == "rueckzug",
            trupp_druck=t.zustand == "druck",
            trupp_halten=t.zustand == "halten",
            welle_dran=k.nummer in t.welle,
            flanke_rolle=k.nummer in t.flanker,
            trupp_unterlegen=t.unterlegen(),
            hilfe_gerufen=t.hilfe_gerufen(),
            lage_neu=fuehrer and funk and t.lage_neu(),
            antwort_offen=fuehrer and funk and t.antwort_offen(),
            # Er spricht schon (seit 0.34.58): dann hebt bots.txt den Rang
            # des Funkziels - vorher wuergte jede andere Aktion den Spruch ab,
            # und durch kam im Gefecht praktisch keiner.
            funk_sendet=funk and self.funk_laeuft is not None
            and self.funk_laeuft.get("phase") == "senden",
            # Fast durch: auch waehrend einer geborgen wird, spricht er zu
            # Ende (bots.txt) - sonst kam beim Bergen kein Spruch mehr durch.
            funk_fast_durch=funk and self.funk_laeuft is not None
            and self.funk_laeuft.get("phase") == "senden"
            and self.funk_laeuft["bis"] - self.g.welt.zeit <= K.TRUPP["funk_rest_vorrang"],
            hilfe_zugesagt=t.hilfe is not None and bool(t.hilfe.get("zugesagt")),
            rauch_da=rauch,
            trupp_igel=t.zustand == "igel",
            trupp_engstelle=t.zustand == "engstelle",
            # Plaetze, die auch im Kampf gelten (seit 0.34.195, Entern in
            # UEBERFALL): dann geht der Platz vor das Schiessen (bots.txt).
            stelle_befohlen=bool(t.auftrag.get("plaetze") and t.auftrag.get("plaetze_im_kampf")),
        )

    # ── Bergen (seit 0.34.40) ─────────────────────────────────────
    def _opfer(self):
        """Wen er bergen soll: im Trupp den, den der Trupp birgt; sonst den
        naechsten Gefallenen seiner Mannschaft. Wen er schon zieht oder dem
        er schon aufhilft, den zuerst (seit 0.34.55): fiel im eigenen Trupp
        einer, liess er den fremden Liegenden bei sechs Zehnteln liegen und
        lief zum eigenen."""
        k = self.k
        for nummer in (k.hilft, k.zieht):
            x = self.g.kaempfer.get(nummer) if nummer is not None else None
            if x is not None and x.lebt and getattr(x, "am_boden", False):
                return x
        t = self.trupp
        if t is not None and t.bergung is not None:
            x = t.bergung["opfer"]
            if x.lebt and getattr(x, "am_boden", False):
                return x
        return self._wem_helfen()

    def bedrohung(self, x) -> int:
        """Wie viele Gegner, von denen er weiss, den Liegenden sehen - nah
        genug und ohne Rauch dazwischen."""
        welt = self.g.welt
        n = 0
        weite_q = K.VERWUNDET["bedrohung"] ** 2
        for o in self.feind_orte():
            if o.distance_squared_to(x.pos) > weite_q:
                continue
            if sieht_durch_rauch(welt, o, x.pos, x.ebene):
                n += 1
        return n

    def _im_rauch(self, pos, ebene) -> bool:
        return any(r.ebene == ebene and r.deckt(pos, ebene) for r in self.g.welt.rauch)

    def gedeckt(self, pos, ebene) -> bool:
        """Liegt diese Stelle vor jedem Gegner, den er kennt, in Deckung
        (oder im Rauch)?"""
        if self._im_rauch(pos, ebene):
            return True
        welt = self.g.welt
        weite_q = (K.VERWUNDET["bedrohung"] * 1.5) ** 2
        for o in self.feind_orte():
            if o.distance_squared_to(pos) <= weite_q \
                    and welt.deckung(o, pos, ebene) == "" and sieht_durch_rauch(welt, o, pos, ebene):
                return False
        return True

    def _bergung_fakten(self) -> dict:
        k = self.k
        x = self._opfer()
        t = self.trupp
        # Wird im Trupp einer geborgen und er ist nicht der Retter, bleibt er
        # in Deckung (seit 0.34.53, gemeldet: "alle Bots haben ihre Deckung
        # verlassen, um zu bergen") - auch wenn er selbst keinen Liegenden kennt.
        halten = (t is not None and t.bergung is not None and t.mehrere()
                  and k.nummer not in t.bergung["retter"]
                  # Wartet die Bergung auf einen Schuetzen, den man nur gepeilt
                  # hat (seit 0.34.168), tritt sie zurueck: die anderen schiessen
                  # auf ihn, ruecken vor oder flankieren, statt stillzuhalten.
                  and not (t.bergung.get("peilung") and not t.bergung.get("sicher")))
        if x is None:
            return dict(bei_kamerad=False, kamerad_gedeckt=False, ich_berge=False,
                        bergen_sicher=False, bergung_laeuft=False, anderer_zieht=False,
                        bergung_halten=halten, hilft_schon=False, fast_fertig=False,
                        anderer_hilft=False)
        # Die Kameraden einmal fuer alle Fragen (seit 0.34.75, seit 0.34.208
        # auch fuer die Retter-Wahl) - dazwischen aendert sich nichts.
        kameraden = self.kameraden()
        if t is not None and t.bergung is not None and t.bergung["opfer"] is x:
            ich = k.nummer in t.bergung["retter"]
            sicher = t.bergung["sicher"]
        else:
            # Ohne Trupp: die zwei, die am naechsten sind, und nur, wenn ihn
            # keiner sieht - ausser er ist sich seiner Sache sehr sicher.
            # nsmallest statt sorted (seit 0.34.208): dieselben zwei, ohne
            # die ganze Mannschaft zu ordnen.
            ziel = x.pos
            naechste = heapq.nsmallest(
                K.VERWUNDET["retter"],
                (m for m in kameraden + [k] if not getattr(m, "am_boden", False) and m.ebene == x.ebene),
                key=lambda m: m.pos.distance_squared_to(ziel))
            ich = k in naechste
            sicher = None                 # unten - nur fuer einen Retter
        # Wer schon zieht oder aufhilft, bringt es zu Ende (seit 0.34.55):
        # kam ein anderer naeher, war er nicht mehr "der Naechste" und ging
        # mitten im Aufhelfen weg; tauchte ein Gegner auf, brach er bei neun
        # Zehnteln ab, und der Fortschritt verfiel. Gemeldet: "eine laengere
        # zeit in der der helfer neben dem kameraden steht oder rumlaeuft".
        dran = k.zieht == x.nummer or k.hilft == x.nummer
        ich = ich or dran
        hilft_schon = k.hilft == x.nummer and x.revive_stand > 0.0
        fast_fertig = hilft_schon and x.revive_stand >= K.VERWUNDET["zu_ende"]
        if fast_fertig:
            sicher = True
        # Ob es sicher ist und ob der Liegende gedeckt liegt, fragt nur noch,
        # wer ihn bergen wuerde (seit 0.34.208): beides zaehlt nur fuer das
        # Ziel kamerad_bergen, und das ist ohne ich_berge und bergen_sicher
        # nie dringlich (wesen/bots.txt). Vorher rechnete jeder, der einen
        # Liegenden kannte, bei jedem Denken fuenf Stellen gegen jeden
        # bekannten Gegner durch - gemessen ein Drittel der ganzen Rechenzeit
        # eines grossen Gefechts. Ein erzwungenes Ziel (Testmodus) fragt immer.
        frei = self.gehirn is not None and self.gehirn.erzwungen is not None
        if sicher is None:
            sicher = (ich or frei) and (self.bedrohung(x) == 0 or self.innen.stufe >= 3)
        gedeckt = (ich and sicher) or frei
        laeuft = any(getattr(m, "zieht", None) == x.nummer or getattr(m, "hilft", None) == x.nummer
                     for m in kameraden + [k])
        # Ziehen kann nur einer (seit 0.34.50): zogen beide, hing der zweite
        # bei kamerad_ziehen fest, statt ihnen Deckung zu geben.
        anderer = any(getattr(m, "zieht", None) == x.nummer for m in kameraden)
        # Hilft ihm schon einer auf, zieht ihn keiner weg (seit 0.34.55) -
        # sonst zog der eine ihn dem anderen unter den Haenden fort, und
        # dessen Fortschritt verfiel. Mithelfen geht (doppelt so schnell).
        anderer_hilft = any(getattr(m, "hilft", None) == x.nummer for m in kameraden)
        return dict(bei_kamerad=x.ebene == k.ebene
                    and k.pos.distance_to(x.pos) <= K.REVIVE["reichweite"]
                    + (K.REVIVE["halten"] - 1 if dran else -4),
                    # Fest gedeckt, nicht nur im Rauch: erst dorthin ziehen, dann
                    # aufhelfen (seit 0.34.48, gemeldet: "die Teammates immer
                    # erst hinter eine gute und sichere Deckung bergen").
                    kamerad_gedeckt=gedeckt and self.sicher_gedeckt(x.pos, x.ebene),
                    ich_berge=ich, bergen_sicher=sicher, bergung_laeuft=laeuft,
                    anderer_zieht=anderer, bergung_halten=halten,
                    hilft_schon=hilft_schon, fast_fertig=fast_fertig,
                    anderer_hilft=anderer_hilft)

    def bergeplatz(self, x):
        """Wohin er den Liegenden zieht: die naechste Stelle um ihn, die vor
        jedem bekannten Gegner gedeckt ist und die er geradewegs erreicht."""
        k = self.k
        welt = self.g.welt
        wege = welt.wege
        # Zu Fuss gemessen, nicht geradeaus: hinter eine Mauer geht es nur
        # um sie herum (seit 0.34.48 - vorher fand er dort nie einen Platz
        # und half ihm im Freien auf).
        _s, feld = wege.feld_zu(x.ebene, x.pos)
        breite = wege.breite[x.ebene]
        orte = self.bedrohungs_orte()
        mitte = sum(orte, pygame.Vector2(0, 0)) / len(orte) if orte else None
        bestes, beste = None, 1e9
        n = K.VERWUNDET["deckung_richtungen"]
        for r in K.VERWUNDET["deckung_radien"]:
            for i in range(n):
                p = x.pos + pygame.Vector2(r, 0).rotate(i * 360.0 / n)
                if not welt.frei(p, k.radius + 2, x.ebene, True):
                    continue
                if not self.fest_gedeckt(p, x.ebene, orte):
                    continue
                # An die Deckung heran (seit 0.34.52): mitten im Schatten
                # haelt sie auch ein Stueck daneben noch (sicher_gedeckt).
                if mitte is not None:
                    p = an_deckung(welt, p, k.radius, x.ebene, mitte)
                if not self.sicher_gedeckt(p, x.ebene):
                    continue
                tx, ty = wege.kachel(p)
                schritte = feld[ty * breite + tx] if 0 <= tx < breite and 0 <= ty < wege.hoehe[x.ebene] else -1
                if schritte < 0 or schritte * K.TILE > r * 1.8 + K.TILE:
                    continue
                wert = schritte * K.TILE + 0.5 * p.distance_to(k.pos)
                if mitte is not None and welt.deckung(mitte, p, x.ebene) == "wand":
                    wert -= K.BOTS["deckung_wand"]    # hinter eine Mauer, lieber als hinter ein Fass
                if wert < beste:
                    bestes, beste = p, wert
            if bestes is not None:
                return bestes
        return None

    def _wurf_platz(self) -> int:
        """Wie bei der klassischen KI, aber ohne Rauch: den wirft er nur
        gezielt (rauch_legen, tun_rauch), nicht im Kampf als Granate."""
        k = self.k
        for i, name in enumerate(k.waffen):
            d = K.WAFFEN[name]
            if d.get("art") != "wurf" or name == "c4" or d.get("rauch"):
                continue
            if k.magazin.get(name, 0) > 0 or k.vorrat.get(name, 0) > 0:
                return i
        return -1

    def _rauch_platz(self) -> int:
        k = self.k
        for i, name in enumerate(k.waffen):
            if K.WAFFEN[name].get("rauch") and (k.magazin.get(name, 0) > 0
                                                or k.vorrat.get(name, 0) > 0):
                return i
        return -1

    def _stellung(self):
        t = self.trupp
        if t is None or not t.mehrere():
            return None
        return t.stellung(self.k)

    def letzter_feind(self):
        """Wen er zuletzt gesehen hat - oder, im Trupp, wen ihm einer
        gesagt hat (die Lage des Trupps)."""
        eigen = super().letzter_feind()
        if eigen is not None and self.im_abschnitt(eigen[0]) is not False:
            return eigen
        k = self.k
        jetzt = self.g.welt.zeit
        bester = None
        kandidaten = list(self.trupp.feinde(k.ebene)) if self.trupp is not None else []
        if eigen is not None:
            kandidaten.append(eigen)
        # Was ihm einer zugerufen hat (seit 0.34.50) - auch ohne Trupp.
        for w, (ort, ebene, zeit) in self.zugerufen.items():
            if kampffaehig(w) and ebene == k.ebene and jetzt - zeit <= K.SPRECHEN["gedaechtnis"]:
                kandidaten.append((pygame.Vector2(ort), ebene, w))
        if eigen is not None:
            # Geknickte Front (seit 0.34.52): der in seinem Abschnitt zuerst -
            # sonst hielt er nieder, wohin schon die anderen schossen.
            drin = [c for c in kandidaten if self.im_abschnitt(c[0])]
            kandidaten = drin or kandidaten
        for ort, ebene, w in kandidaten:
            d = k.pos.distance_to(ort)
            if bester is None or d < bester[0]:
                bester = (d, (ort, ebene, w))
        return None if bester is None else bester[1]

    # ── Zurufe (seit 0.34.50) ─────────────────────────────────────
    def hoerer(self) -> list:
        """Wer ihn hoert, wenn er ruft: die eigenen Bots in Sprechweite auf
        seiner Ebene, die noch stehen."""
        k = self.k
        weite = K.TRUPP["sprech_weite"]
        return [x for x in self.kameraden()
                if getattr(x, "hirn", None) is not None and hasattr(x.hirn, "zuruf_hoeren")
                and x.ebene == k.ebene and not getattr(x, "am_boden", False)
                and x.pos.distance_to(k.pos) <= weite]

    def zuruf_starten(self, feinde, text: str, funk: bool = False) -> None:
        """Er ruft den anderen etwas zu: wer wo ist. Haben werden sie es
        erst, wenn der Satz durch ist (K.SPRECHEN["dauer"]); laeuft schon
        einer, kommt es dazu."""
        jetzt = self.g.welt.zeit
        if self.zuruf is not None:
            bekannt = {id(w) for w, _o, _e in self.zuruf["feinde"]}
            self.zuruf["feinde"] += [f for f in feinde if id(f[0]) not in bekannt]
            return
        self.zuruf = dict(feinde=list(feinde), text=text, anfang=jetzt, funk=funk,
                          bis=jetzt + self.rnd.uniform(*K.SPRECHEN["dauer"]))

    def _zuruf_fuehren(self) -> None:
        """Ist der Satz durch, haben ihn alle, die ihn hoeren - im Trupp
        auch der Trupp selbst."""
        z = self.zuruf
        if z is None or self.g.welt.zeit < z["bis"]:
            return
        self.zuruf = None
        jetzt = self.g.welt.zeit
        self.sagen(z["text"], wichtig=True)
        t = self.trupp
        # Was ueber Funk kam, wissen die Leute jetzt - es ist aber nicht die
        # Lage am eigenen Trupp: sonst hielt sich ein Trupp ohne Gegner fuer
        # unterlegen und rief selbst um Hilfe, statt zuzusagen.
        for w, ort, ebene in z["feinde"]:
            if t is not None and kampffaehig(w) and not z.get("funk"):
                t.lage[w] = [pygame.Vector2(ort), ebene, jetzt]
        self._merk_vergessen()            # der Trupp weiss jetzt mehr
        for x in self.hoerer():
            x.hirn.zuruf_hoeren(z["feinde"], self.k)
        netz = self.g.__dict__.setdefault("_zurufnetz", [])
        netz.append(Zuruf(self.k.name, z["text"], jetzt))
        del netz[:-K.SPRECHEN["zeigen"]]

    def zuruf_hoeren(self, feinde, von) -> None:
        """Ihm wurde zugerufen, wer wo ist. Wer nichts von ihnen wusste,
        denkt sofort neu - wer sucht, hoert auf damit."""
        jetzt = self.g.welt.zeit
        neu = False
        for w, ort, ebene in feinde:
            if not kampffaehig(w):
                continue
            if w not in self.gesehen and w not in self.zugerufen:
                neu = True
            self.zugerufen[w] = (pygame.Vector2(ort), ebene, jetzt)
            self._angesagt[w] = jetzt         # schon gesagt: nicht noch einmal
        self._merk_vergessen()
        if neu:
            self.goap_rest = 0.0
            self.wecken("zuruf")          # und denkt im naechsten Schritt (seit 0.34.208)

    def _ansagen(self) -> None:
        """Wen er neu sieht und noch keiner gesagt hat, sagt er an - wenn
        einer da ist, der es hoert."""
        from .trupp import richtung_wort, zahl_wort
        jetzt = self.g.welt.zeit
        k = self.k
        t = self.trupp
        neue = []
        for w, (ort, ebene, zeit) in self.gesehen.items():
            if not w.lebt or getattr(w, "am_boden", False) or jetzt - zeit > 0.4:
                continue
            if jetzt - self._angesagt.get(w, -1e9) < K.SPRECHEN["wiederholen"]:
                continue
            if t is not None and w in t.lage:
                continue
            neue.append((w, pygame.Vector2(w.pos), w.ebene))
        if not neue or not self.hoerer():
            return
        for w, _o, _e in neue:
            self._angesagt[w] = jetzt
        self.zuruf_starten(neue, "%s IM %s!" % (zahl_wort(len(neue)), richtung_wort(k.pos, neue[0][1])))

    def _sprint_lohnt(self, tut: str) -> bool:
        """Wann er sprintet (seit 0.34.50): weg von einer Granate, in Panik
        weg oder in eine bessere Deckung, beim Umstellen, wenn er dabei
        beschossen wird, und in Deckung, wenn es eng ist. Sonst geht er -
        Ausdauer ist knapp (Kaempfer.ausdauer)."""
        if tut == "ausweichen":
            return True
        if tut in ("fliehen", "deckung_wechseln"):
            return self.innen.panik
        eng = self.getroffen_rest > 0.0 or self.unterdrueckt > 0.0 or self.innen.stress > 0.6
        if tut in ("umstellen", "deckung"):
            return eng
        return False

    def _schiesst_auf_mich(self, w) -> bool:
        """Hat `w` ihn eben getroffen - oder zielt er gerade auf ihn und
        schiesst? Wie ein Mensch es merkt: am Einschlag, am Muendungsfeuer."""
        jetzt = self.g.welt.zeit
        eintrag = self.beschossen_von.get(w)
        if eintrag is not None and jetzt - eintrag[2] <= K.BOTS["schuetze_merken"]:
            return True
        if not getattr(w, "feuert", False):
            return False
        hin = self.k.pos - w.pos
        if hin.length_squared() < 1.0:
            return False
        richtung = math.degrees(math.atan2(hin.y, hin.x))
        return abs((richtung - getattr(w, "winkel", 0.0) + 180.0) % 360.0 - 180.0) < 10.0

    def _wahrnehmen(self) -> None:
        """Wie die klassische KI - und wer auf ihn schiesst, ist sofort sein
        Ziel, sobald der laufende Stoss durch ist (seit 0.34.50, gemeldet:
        "nicht auf den Gegner an ihrer Front schiessen, waehrend sie von
        der Seite noch angeschossen werden")."""
        super()._wahrnehmen()
        self._merk_vergessen()            # er hat neu hingesehen
        jetzt = self.g.welt.zeit
        for w in list(self.beschossen_von):
            if not kampffaehig(w) or jetzt - self.beschossen_von[w][2] > K.BOTS["schuetze_merken"]:
                del self.beschossen_von[w]
        if self.stoss_rest > 0.0:
            return
        k = self.k
        z = self.ziel
        if z is not None and self._schiesst_auf_mich(z):
            return
        for w, (ort, ebene, zeit) in self.gesehen.items():
            if (w is not z and w.lebt and not getattr(w, "am_boden", False)
                    and jetzt - zeit < 0.3 and self._schiesst_auf_mich(w)):
                self.feuerschutz_fuer = None
                self._neues_ziel(w, False)
                self.linie = self.g.welt.deckung(k.pos, w.pos, k.ebene)
                return

    def im_abschnitt(self, ort):
        """Liegt `ort` in seinem Abschnitt der geknickten Front? None, wenn
        die Front nicht geknickt ist oder er keinen Abschnitt hat."""
        t = self.trupp
        if t is None or t.abschnitte <= 1:
            return None
        blick = t.blick_fuer(self.k)
        if blick is None:
            return None
        k = self.k
        b = pygame.Vector2(ort) - k.pos
        if b.length_squared() < 1.0:
            return True

        def winkel(p):
            a = pygame.Vector2(p) - k.pos
            if a.length_squared() < 1.0:
                return 0.0
            return abs((a.angle_to(b) + 180.0) % 360.0 - 180.0)

        eigen = winkel(blick)
        if eigen > K.TRUPP["abschnitt_winkel"]:
            return False
        # Liegen zwei Gruppen enger beisammen als zwei Abschnitte breit sind,
        # gehoert er zu der, zu der er naeher schaut.
        return all(eigen <= winkel(p) for p in t.blicke.values() if p.distance_to(blick) > 1.0)

    def _ziel_erlaubt(self, w) -> bool:
        """Geknickte Front (seit 0.34.52): aus seinem Abschnitt heraus nur
        auf den, der auf ihn schiesst oder ihm zu nahe kommt - solange er in
        seinem Abschnitt Gegner weiss. Gemeldet: "Alle Bots haben in eine
        bestimmte Richtung geschossen": wer zuerst ein Ziel hatte, behielt
        es, auch nachdem die Front geknickt war."""
        im = self.im_abschnitt(w.pos)
        if im is None or im:
            return True
        if self._schiesst_auf_mich(w) or self.k.pos.distance_to(w.pos) < K.TRUPP["abschnitt_nah"]:
            return True
        return not any(self.im_abschnitt(o) for o in self.feind_orte())

    def _retter_linie(self, w) -> bool:
        """Hat `w` freie Linie auf einen, der gerade birgt? (seit 0.34.80)"""
        t = self.trupp
        b = t.bergung if t is not None else None
        if b is None:
            return False
        welt = self.g.welt
        reicht = max(K.BOTS["reichweite"].values())
        return any(m.nummer in b["retter"] and m.ebene == w.ebene
                   and m.pos.distance_to(w.pos) <= reicht
                   and welt.deckung(w.pos, m.pos, w.ebene) == ""
                   for m in t.lebende())

    def _ziel_bonus(self, w) -> float:
        """Wer auf ihn schiesst, zuerst (seit 0.34.50). Im Trupp: wer dem
        Anfuehrer zu nahe kommt - und lieber der, auf den schon ein Kamerad
        schiesst (Feuer buendeln, Killzone)."""
        bonus = K.BOTS["schuetze_bonus"] if self._schiesst_auf_mich(w) else 0.0
        seele = self.__dict__.get("seele")
        if seele is not None and seele.rache_ziel is w:
            bonus += K.SEELE["rache_bonus"]   # er erschoss seinen Freund (seele.py)
        t = self.trupp
        if t is None:
            return bonus
        f = t.fuehrer
        if (f is not None and f is not self.k and f.lebt and f.ebene == w.ebene
                and f.pos.distance_to(w.pos) < K.TRUPP["fuehrer_schutz"]):
            bonus += K.TRUPP["fuehrer_bonus"]
        if any(getattr(m.hirn, "ziel", None) is w for m in t.lebende() if m is not self.k):
            bonus += K.TRUPP["buendeln_bonus"]
        if self.bedroht_bergung(w.pos, w.ebene):
            bonus += K.TRUPP["bergung_bonus"]     # wer den Retter trifft, zuerst (0.34.54)
            if self._retter_linie(w):
                bonus += K.BOTS["schutz_retter_linie"]   # ... mit freier Linie noch eher (0.34.80)
        blick = t.blick_fuer(self.k)
        if blick is not None and t.abschnitte > 1:
            # Geknickte Front (0.34.50): jeder nimmt die Gegner in seinem
            # Abschnitt - so schaut immer einer zu jeder Gruppe.
            a, b = blick - self.k.pos, w.pos - self.k.pos
            if (a.length_squared() > 1.0 and b.length_squared() > 1.0
                    and abs((a.angle_to(b) + 180.0) % 360.0 - 180.0) < 40.0):
                bonus += K.TRUPP["abschnitt_bonus"]
        return bonus

    def _kampfbewegung(self, abstand: float, z, ein=None):
        """Im Trupp kaempft er von seiner Stellung aus (seiner Bahn), statt
        frei hin und her zu laufen - so stehen sie nebeneinander und nicht
        in einer Reihe."""
        p = self._stellung()
        if p is None:
            return super()._kampfbewegung(abstand, z, ein)
        k = self.k
        if self.trupp.gedeckt_hier(p, k.ebene, z.pos):
            # Eine gedeckte Stellung (seit 0.34.52): genau dorthin und dort
            # stehen - kein Hin und Her, das ihn aus der Deckung traegt.
            return self._an_stelle(p, ein)
        if k.pos.distance_to(p) > K.TRUPP["stellung_weite"]:
            return self._weg_richtung(p, k.ebene, ein)
        if self.seite_rest <= 0.0:
            self.seite_rest = self.rnd.uniform(0.7, 1.6)
            self.seite = -self.seite
        hin = z.pos - k.pos
        if hin.length_squared() < 1.0:
            return pygame.Vector2(0, 0)
        hin = hin.normalize()
        return pygame.Vector2(-hin.y, hin.x) * self.seite * 0.35

    def _an_stelle(self, p, ein):
        """Laufrichtung genau an eine Stelle: von weit her den Weg, die
        letzten Pixel langsamer, damit er nicht darueber hinaus laeuft."""
        k = self.k
        d = pygame.Vector2(p) - k.pos
        weit = d.length()
        if weit <= K.TRUPP["deckung_genau"]:
            return pygame.Vector2(0, 0)
        if weit > K.TRUPP["stellung_weite"]:
            return self._weg_richtung(p, k.ebene, ein)
        return d / weit * max(0.35, min(1.0, weit / K.TRUPP["stellung_weite"]))

    def _unterwegs(self, dt: float, ein: dict):
        """Ohne Kontakt im Trupp: im Marsch (seit 0.34.58) geht der Anfuehrer
        im Patrouillentempo vor, die anderen im Keil oder auf seiner Spur
        hinterher (_marschieren), und am Ziel sichert der Trupp. Haelt er
        eine Stellung, stehen sie in der Linie und schauen nach aussen. Ab
        und zu sagt einer, was er sieht - oder dass nichts ist."""
        t = self.trupp
        k = self.k
        befohlen = self.__dict__.get("armee_gehe")
        if befohlen is not None:
            # Ein Gehbefehl der Armee (seit 0.34.161): der VIP zu seinem Ziel,
            # wer zoegert oder verweigert, bleibt stehen, wer desertiert, geht
            # (armee.py, seele.py). Gilt nur ohne Kontakt - wer einen Gegner
            # sieht, kaempft (oder flieht) nach seinem Hirn.
            ort, ebene, tempo = befohlen
            if k.ebene == ebene and k.pos.distance_to(ort) < 18.0:
                return pygame.Vector2(0, 0), None
            return self._weg_richtung(ort, ebene, ein) * (tempo or 1.0), None
        leute = t.lebende() if t is not None else None
        if t is None or len(leute) < 2 or k not in leute:
            return super()._unterwegs(dt, ein)
        if (self.peil_lage() is not None and self.spur_offen() is not None
                and not self._draufgaenger()):
            # Ein Schuetze, den man nur gepeilt hat (seit 0.34.168): nicht im
            # Keil hinter dem Anfuehrer durchs Freie, sondern jeder fuer sich
            # von Deckung zu Deckung (bots.BotHirn._peil_sprung).
            return super()._unterwegs(dt, ein)
        self.stoss_rest = 0.0
        if k is t.fuehrer and not (t.auftrag.get("plaetze") and not t.marsch and t.stellung(k) is not None):
            # Hat die Armee Plaetze befohlen, geht auch der Anfuehrer an seinen
            # (seit 0.34.206) - vorher ging er an den Ort des Auftrags, oft
            # mitten auf den Platz eines anderen, und zwei standen auf einem Fleck.
            return self._fuehren(dt, ein)
        p = t.stellung(k)
        if p is None:
            return super()._unterwegs(dt, ein)
        f = t.fuehrer
        if t.marsch:
            will, blick = self._marschieren(p, ein)
        else:
            will = pygame.Vector2(0, 0)
            if k.pos.distance_to(p) > 10.0:
                will = self._weg_richtung(p, k.ebene, ein)
            # Nach aussen schauen: zur Seite, auf der er in der Linie steht.
            blick = None
            if f is not None and f.lebt:
                aussen = k.pos - f.pos
                if aussen.length_squared() > 1.0:
                    vor = pygame.Vector2(1, 0).rotate(f.hirn.blick)
                    blick = k.pos + (aussen.normalize() + vor).normalize() * 120.0
        self._rede_rest -= dt
        if self._rede_rest <= 0.0:
            self._rede_rest = self.rnd.uniform(5.0, 9.0)
            seite = "LINKS" if f is not None and (k.pos - f.pos).cross(
                pygame.Vector2(1, 0).rotate(f.hirn.blick)) > 0 else "RECHTS"
            ort = self.unerklaert()
            if ort is not None:
                self.sagen("DA WAR WAS, %s!" % richtung_wort(k.pos, ort))
            else:
                self.sagen(self.rnd.choice(("%s FREI." % seite, "NICHTS ZU SEHEN.",
                                            "%s SAUBER." % seite)))
        return will, blick

    def _fuehren(self, dt: float, ein: dict):
        """Der Anfuehrer ohne Kontakt: zum Ziel des Trupps oder auf Streife.
        Im Marsch geht er im Patrouillentempo, am Streifziel haelt er an und
        sichert, und faellt einer zurueck, geht er langsamer (seit 0.34.58).
        Vorher ging er ohne Halt von Punkt zu Punkt, so schnell er konnte,
        und blieb stehen, sobald einer weit zurueck war."""
        t = self.trupp
        k = self.k
        tr = K.TRUPP
        jetzt = self.g.welt.zeit
        if t.marsch and t.halt_bis > jetzt:
            # Sichern: stehen und nach vorn schauen, langsam hin und her -
            # die anderen schauen derweil zur Seite und nach hinten. Ein
            # bekannter Gegner geht vor (_blick_ohne_ziel).
            if self._gefahr() is not None:
                return pygame.Vector2(0, 0), None
            r = t.marsch_richtung or pygame.Vector2(1, 0).rotate(self.blick)
            schwenk = math.sin(jetzt * 0.9 + k.nummer) * 55.0
            return pygame.Vector2(0, 0), k.pos + r.rotate(schwenk) * 120.0
        eilt = t.hilfe is not None and t.hilfe.get("zugesagt")
        if t.marsch and not eilt:
            if t.naechster_halt is None:
                t.naechster_halt = jetzt + self.rnd.uniform(*tr["halt_abstand"])
            elif jetzt >= t.naechster_halt:
                # Unterwegs ab und zu stehen bleiben und horchen, wie eine
                # echte Streife - nicht nur am Ziel (das liegt oft weit weg).
                t.naechster_halt = jetzt + self.rnd.uniform(*tr["halt_abstand"])
                t.halt_bis = jetzt + self.rnd.uniform(*tr["halt_zeit"])
                return pygame.Vector2(0, 0), None
        ziel = t.ziel_ort()
        if ziel is not None:
            will = self._weg_richtung(ziel, t.auftrag.get("ebene", k.ebene), ein)
            if k.pos.distance_to(ziel) < 40.0:
                will = pygame.Vector2(0, 0)
            blick = None
        else:
            s = self.streifzug
            if (t.marsch and s is not None and k.ebene == s[1] and k.pos.distance_to(s[0]) < 40.0
                    and not (self.verdacht is not None and self.verdacht[2] >= jetzt)):
                # Angekommen: erst sichern, dann ein neues Ziel.
                t.halt_bis = jetzt + self.rnd.uniform(*tr["halt_zeit"])
                self.streifzug = None
                return pygame.Vector2(0, 0), None
            will, blick = super()._unterwegs(dt, ein)
        if not t.marsch:
            weit = tr["linie_abstand"] * tr["linie_warten"]
            for m in t.lebende():
                q = t.stellung(m)
                if m is not k and q is not None and m.pos.distance_to(q) > weit:
                    will = will * 0.2          # warten, bis sie aufschliessen
                    break
            return will, blick
        if not eilt:
            will = will * tr["marsch_tempo"]   # zur Hilfe eilt er, sonst geht er
        # Warten nur auf die, die hinter ihrem Platz sind. Wer davor steht
        # (nach einer Kehre), laesst ihn vorbei - wartete er auch auf die,
        # verkeilten sich alle in engen Gaengen.
        r = t.marsch_richtung or pygame.Vector2(1, 0).rotate(self.blick)
        zurueck = 0.0
        for m in t.lebende():
            q = t.stellung(m)
            if m is not k and m.ebene != k.ebene:
                zurueck = max(zurueck, tr["marsch_warten"] + 1.0)   # kommt noch die Treppe herauf
            elif m is not k and q is not None and (q - m.pos).dot(r) > 0.0:
                zurueck = max(zurueck, m.pos.distance_to(q))
        if zurueck > tr["linie_abstand"] * tr["linie_warten"]:
            will = will * 0.2
        elif zurueck > tr["marsch_warten"]:
            will = will * 0.6
        return will, blick

    def _marschieren(self, p, ein):
        """Im Marsch folgen (seit 0.34.58): so schnell wie der Anfuehrer geht
        und dazu, was zum Platz fehlt - gleichmaessig statt Stop and Go.
        Wer mit dem Trupp geht, schaut in die Marschrichtung, ein wenig zu
        der Seite seines Platzes; wer quer oder zurueck geht, um
        aufzuschliessen, schaut, wohin er geht - so gleitet keiner
        seitwaerts. Steht der Trupp, schaut jeder in seinen Sektor: links,
        rechts, der Letzte nach hinten.

        Gemeldet: ohne Gegner "sliden sie komisch in bestimmten Richtungen
        ... ohne irgendeine Koordination beim Laufen"."""
        t = self.trupp
        k = self.k
        tr = K.TRUPP
        f = t.fuehrer
        if f is not None and f.lebt and f.ebene != k.ebene:
            # Der Anfuehrer ging eine Treppe hinauf oder hinunter: ihm nach.
            # Sein Platz laege hier unten in der Mauer des Hauses oben.
            will = self._weg_richtung(f.pos, f.ebene, ein)
            return will, (k.pos + will.normalize() * 120.0 if will.length_squared() > 0.01 else None)
        if f is not None and t.marsch_bezug is not None:
            # Der Platz geht mit dem Anfuehrer mit: gerechnet wird er nur
            # je Takt des Trupps, und bis dahin ist er ein Stueck weiter.
            mit_ihm = p + (f.pos - t.marsch_bezug)
            if self.g.welt.frei(mit_ihm, k.radius + 2, k.ebene, True):
                p = mit_ihm
        hin = pygame.Vector2(p) - k.pos
        weit = hin.length()
        # Die Richtung an seinem Platz: wohin der Anfuehrer dort auf seiner
        # Spur ging - um eine Ecke herum eine andere als vorn.
        r = t.marsch_vor.get(k.nummer) or t.marsch_richtung or pygame.Vector2(1, 0).rotate(self.blick)
        steht = f is None or not f.lebt or f.tempo.length() < tr["marsch_mindest"]
        if (k.nummer in t.marsch_noch and f is not None and not steht
                and k.pos.distance_to(f.pos) < tr["marsch_warten"] * 1.5):
            # Der Anfuehrer geht gerade erst los: warten, bis die Spur bis zu
            # seinem Platz reicht (Trupp.marsch_noch), dann einreihen.
            will = pygame.Vector2(0, 0)
        elif weit > tr["folgen_weite"] or not self.g.welt.wege.gerade_frei(k.ebene, k.pos, p, k.radius):
            if t.halt_bis <= self.g.welt.zeit and hin.dot(r) < -0.3 * weit:
                # Sein Platz liegt hinter ihm - der Anfuehrer kommt ihm nach
                # einer Kehre (oder beim Losgehen) entgegen: stehen und ihn
                # vorbeilassen, statt rueckwaerts durch die anderen oder im
                # Bogen um ihn herum zu laufen (dabei drehte er sich einmal
                # ganz um sich selbst).
                will = pygame.Vector2(0, 0)
            else:
                will = self._weg_richtung(p, k.ebene, ein)
        else:
            mit = (f.tempo / K.SPIELER["tempo"]) if f is not None and f.lebt else pygame.Vector2(0, 0)
            will = mit + hin / tr["folgen_weite"]
            if weit < 4.0 and mit.length_squared() < 0.01:
                will = pygame.Vector2(0, 0)
            elif will.length_squared() > 1.0:
                will.scale_to_length(1.0)
        if self._gefahr() is not None:
            return will, None                 # ein bekannter Gegner geht vor (_blick_ohne_ziel)
        seite = t.marsch_seite.get(k.nummer, 1)
        if steht and will.length_squared() < 0.04:
            return will, k.pos + r.rotate(180.0 if seite == 0 else seite * 75.0) * 120.0
        if will.length_squared() > 0.04 and abs((r.angle_to(will) + 180.0) % 360.0 - 180.0) > 40.0:
            # Quer oder zurueck, um aufzuschliessen: wohin er geht.
            return will, k.pos + will.normalize() * 120.0
        # Mit dem Trupp: in die Marschrichtung, ein wenig zu seiner Seite -
        # nicht jeder Wendung seines Weges nach (die Richtung dreht traege;
        # folgte der Blick dem Weg, drehte sich mancher in einer Kurve des
        # Anfuehrers einmal ganz um sich selbst).
        return will, k.pos + r.rotate(seite * 20.0) * 120.0

    def _streifziel(self):
        """Ein Anfuehrer sucht die Karte ab (seit 0.34.58): von einigen
        moeglichen Zielen das, wo sein Trupp am laengsten nicht war - nicht
        immer wieder dieselben Ecken."""
        t = self.trupp
        if t is None or t.fuehrer is not self.k or not t.mehrere():
            return super()._streifziel()
        z = K.TRUPP["besuch_zelle"] * K.TILE
        jetzt = self.g.welt.zeit
        alt = K.TRUPP["besuch_alt"]
        bestes, beste = None, -1e9
        for _ in range(5):
            ort, ebene = super()._streifziel()
            war = t.besucht.get((int(ort.x // z), int(ort.y // z), ebene))
            wert = min(alt, jetzt - war) if war is not None else alt * 1.5
            wert += self.rnd.uniform(0.0, alt * 0.3)
            if wert > beste:
                bestes, beste = (ort, ebene), wert
        return bestes

    # ── Entscheiden ───────────────────────────────────────────────
    def _entscheiden(self, dt: float, ein: dict):
        if self.gehirn is None:
            return super()._entscheiden(dt, ein)
        innen = self.innen
        self._zuruf_fuehren()
        innen.schritt(dt, self._in_deckung(), self._feuerte)
        self._zuversicht_rest -= dt
        self.goap_rest -= dt
        if self.goap_rest <= 0.0 or self.gehirn.aktion is None:
            self.goap_rest = K.GOAP["takt"]
            self._lagebild_auffrischen()
            self._verluste_zaehlen()
            if self._zuversicht_rest <= 0.0:
                self._zuversicht_rest = 0.5
                self._zuversicht_rechnen()
            if self.granate_nah() is not None:
                innen.ereignis("granate")
            fakten, werte = self.fuehlen()
            vorher = self._aktion_lief
            self.gehirn.denken(self.g.welt.zeit, fakten, werte)
            rang = self.gehirn.raenge.get(self.gehirn.ziel.name, 0.0) if self.gehirn.ziel else 0.0
            if (self.gehirn.gewechselt and vorher is not None and rang <= self._rang_vorher
                    and rang < 2):
                # Bedenkzeit: kurz macht er weiter, was er tat - ein Mensch
                # schaltet nicht im selben Augenblick um.
                lo, hi = K.MORAL["bedenkzeit"]
                drill = float(self.merkmale.get("drill", 0.0)) if self.merkmale else 0.0
                self._bedenk_rest = (self.rnd.uniform(lo, hi) * (1.0 + innen.stress)
                                     * (1.0 - 0.5 * drill))
                self._vorige = vorher
            elif rang >= 2:
                self._bedenk_rest = 0.0
            self._rang_vorher = rang
        if innen.panik and not self._panik_vorher:
            self.funken("panik", wichtig=True)
        self._panik_vorher = innen.panik
        # Schreck: einen Augenblick tut er gar nichts. Nur eine Granate
        # vor den Fuessen und die Panik sind staerker.
        if innen.erschrocken and not innen.panik and not self.gehirn.fakten.get("granate_nah"):
            self._feuerte = False
            gefahr = self._gefahr()
            return pygame.Vector2(0, 0), (gefahr[0] if gefahr else None), False, False
        # Die Aktion vor diesem Schritt: endet ein Wurf, meldet sie sich im
        # selben Schritt fertig - der Wurf gehoert trotzdem zu ihr.
        a = self.gehirn.aktion
        will, punkt, feuern, zielt = self._handeln(dt, ein)
        will, punkt, feuern = self._umschauen(dt, will, punkt, feuern)
        if (self.k._waffe_lesen().get("rauch") and self.wurf_phase <= 0.0
                and (a is None or a.tut != "rauch")):
            # Die Rauchgranate in der Hand, aber keine Rauchaktion: zurueck
            # zur Waffe, und nicht damit "schiessen" - sonst flog der Rauch
            # fuer den Verwundeten beim naechsten Feuerstoss irgendwohin.
            # Nur der Rauch: eine Sprenggranate wirft auch der Kampf selbst
            # (bots._kaempfen), die darf er nicht verlieren.
            feuern = False
            beste = self._beste_waffe(self.k.pos.distance_to(punkt) if punkt is not None else 220.0)
            if beste is not None and self.waffen_rest <= 0.0:
                ein["waffe"] = beste[0]
                self.waffen_rest = 0.4
        if a is not None and a.tut in ("kaempfen", "dauerfeuer") and will.length_squared() > 0.01:
            # Im Kampf nicht wieder in die Zange laufen (seit 0.34.50): ein
            # Schritt, der die Gegner weiter auseinanderzieht als die Grenze,
            # unterbleibt - sonst fuehrte ihn das Ausweichen gleich nach dem
            # Umstellen wieder dorthin, wo er flankiert war.
            orte = self.bedrohungs_richtungen()
            p = self._stellung()
            if p is not None and (p - self.k.pos).length_squared() > 1.0 \
                    and will.dot((p - self.k.pos).normalize()) > 0.5:
                # Zu seiner Stellung darf er (seit 0.34.52): die hat der Trupp
                # fuer die geknickte Front gesetzt - sonst blieb er im Freien
                # stehen, 130 px vor seiner Kiste.
                orte = []
            if len(orte) >= 2:
                vor = self.k.pos + will * 14.0
                spanne = self._spanne(vor, orte)
                if spanne > K.BOTS["flanke_spanne"] and spanne > self._spanne(self.k.pos, orte):
                    will = pygame.Vector2(0, 0)
        if a is not None and self._sprint_lohnt(a.tut):
            ein["sprint"] = True
        if feuern and punkt is not None and self.vorn_zu(punkt):
            # Die eigene Deckung steht davor: nicht hineinschiessen, keine
            # Granate dagegen. Ein Wurf, der so nicht geht, faellt aus.
            feuern = False
            if self.wurf_phase > 0.0:
                self.wurf_phase = 0.0
        self._feuerte = bool(feuern)
        return will, punkt, feuern, zielt

    def _handeln(self, dt: float, ein: dict):
        a = self.gehirn.aktion
        if self._bedenk_rest > 0.0:
            self._bedenk_rest -= dt
            alt = self._vorige
            tun = TUN.get(alt.tut) if alt is not None else None
            if tun is not None:
                will, punkt, feuern, zielt, status = tun(self, dt, ein)
                if status == "laeuft":
                    return will, punkt, feuern, zielt
            self._vorige = None
            gefahr = self._gefahr()
            return pygame.Vector2(0, 0), (gefahr[0] if gefahr else None), False, False
        if a is None:
            # Nichts zu tun: herumgehen und suchen, wie die klassische KI.
            will, punkt = self._unterwegs(dt, ein)
            ort = self.unerklaert()
            if ort is not None:
                punkt = pygame.Vector2(ort)
            return will, punkt, False, False
        if a is not self._aktion_lief:
            self._aktion_lief = a
            self._druck_lief = False
            self._abwarten = 0.0
            if a.tut != "aus_deckung":
                self._lehnen = None           # sonst zaehlte der Lehnpunkt weiter als Deckung
            if a.tut != "verkriechen":
                self._ecke = None
            if a.tut != "deckung_wechseln":
                self._wechsel = None
            if a.tut != "umstellen":
                self._umstellen = None
            if a.tut not in ("rauch", "werfen"):
                # Ein angefangener Wurf gehoert zur alten Aktion - sonst warf
                # die neue ihn zu Ende, auf ihr eigenes Ziel (gesehen: der
                # Rauch fuer den Verwundeten flog beim Funken irgendwohin).
                self.wurf_phase = 0.0
            if not a.tut.startswith("funk"):
                self._funk_abbrechen()        # unterbrochen: der Spruch ist nicht raus
            if a.funk:
                self.funken(a.funk)
            if a.tut == "deckung" and self.k.leben < K.BOTS["deckung_leben"]:
                self.funken("getroffen")
        tun = TUN.get(a.tut)
        if tun is None:
            self.gehirn.melden("gescheitert")
            return pygame.Vector2(0, 0), None, False, False
        will, punkt, feuern, zielt, status = tun(self, dt, ein)
        if status != "laeuft":
            self.gehirn.melden(status)
            self._aktion_lief = None
            self.goap_rest = 0.0            # gleich neu denken
        return will, punkt, feuern, zielt

    def _umschauen(self, dt: float, will, punkt, feuern):
        """Ab und zu weg vom Ziel schauen - zu dem, was er hoert, oder zur
        Seite. Nie mitten im Feuerstoss, nie in Panik; unter Stress seltener
        (Tunnelblick). Waehrend er wegschaut, schiesst er nicht, und danach
        muss er sich wieder einzielen."""
        m = K.MORAL
        jetzt = self.g.welt.zeit
        # Wer einen Gegner vor sich sieht und ihn bekaempft, schaut nicht weg
        # (seit 0.34.55): ein Geraeusch nach dem anderen zog seinen Blick
        # immer wieder zur Seite, gemessen anderthalb Sekunden lang, und
        # dabei drehte er sich mehr als einmal ganz herum.
        # Ebenso nicht, wer einen Kameraden zieht oder ihm aufhilft: er hat
        # die Haende an ihm, und sein Blick gehoert dorthin.
        z = self.ziel
        if ((z is not None and self.ziel_ok(z) and self.gehirn is not None
                and self.gehirn.fakten.get("feind_sichtbar"))
                or self.k.hilft is not None or self.k.zieht is not None):
            self._umschau_bis = 0.0
            return will, punkt, feuern
        if jetzt < self._umschau_bis and self._umschau_punkt is not None:
            return will, pygame.Vector2(self._umschau_punkt), False
        self._umschau_rest -= dt
        if (self._umschau_rest > 0.0 or feuern or self.stoss_rest > 0.0 or self.innen.panik
                or self.wurf_phase > 0.0):
            return will, punkt, feuern
        self._umschau_rest = self.rnd.uniform(*m["umschau"]) * (1.0 + 2.0 * self.innen.stress)
        k = self.k
        ort = self.unerklaert()
        if ort is None:
            gefahr = self._gefahr()
            if gefahr is None:
                return will, punkt, feuern
            # Zur Seite: dorthin, wo keiner ist, von dem er weiss.
            hin = gefahr[0] - k.pos
            if hin.length_squared() < 1.0:
                return will, punkt, feuern
            # Zur Flanke, nicht nach hinten (seit 0.34.55, vorher bis 150
            # Grad): von fast hinten kehrte der Blick oft nicht zurueck,
            # sondern lief weiter herum - eine ganze Drehung ohne Sinn.
            ort = k.pos + hin.normalize().rotate(self.rnd.choice((-1, 1))
                                                 * self.rnd.uniform(*m["umschau_winkel"])) * 120.0
        self._umschau_punkt = pygame.Vector2(ort)
        self._umschau_bis = jetzt + self.rnd.uniform(*m["umschau_dauer"])
        self.fehler_zeit *= 0.5
        return will, pygame.Vector2(ort), False

    # ── Deckung mit Ueberblick ────────────────────────────────────
    deckung_weiter = 1                # bots._deckung_suchen: einen Ring weiter
    def _deckung_wert(self, p, gefahr, zone):
        """Wie bei der klassischen KI, dazu jeder andere Gegner, den er
        kennt: keine Deckung mitten zwischen ihnen, keine, die zu einem
        anderen offen ist, und kein Weg dorthin an ihnen vorbei. In Panik
        sieht er nur den einen, vor dem er wegrennt (Tunnelblick)."""
        wert = super()._deckung_wert(p, gefahr, zone)
        if wert is None or self.innen.panik:
            return wert
        k = self.k
        welt = self.g.welt
        for o in self.feind_orte(ohne=gefahr):
            d = p.distance_to(o)
            if d < 110.0 and d < k.pos.distance_to(o):
                return None                   # mitten hinein: nein
            if _abstand_zur_strecke(o, k.pos, p) < 70.0:
                wert += 260.0                 # der Weg fuehrt an ihm vorbei
            if welt.deckung(o, p, k.ebene) == "":
                wert += 90.0                  # gegen ihn deckt sie nicht
        return wert + self._deckung_guete(p, gefahr)

    def _deckung_guete(self, p, gefahr) -> float:
        """Volle Deckung vor halber (seit 0.34.46). Gemeldet: "sie sollen
        eher volle Deckung wie Mauern priorisieren und sich dann an den
        Endpunkten der Mauern splitten ... nicht jeder hinter einen Barrel."
        Eine Mauer (sichtdicht) zaehlt mehr als ein Fass; eine Stelle, die
        schon ein leicht flankierender Gegner trifft, weniger; eine, von der
        aus er sich herauslehnen kann (Mauerende), mehr; und eine, an der
        schon ein Kamerad sitzt, weniger."""
        b = K.BOTS
        k = self.k
        welt = self.g.welt
        gefahr = pygame.Vector2(gefahr)
        if not self.dicht_gedeckt(p, gefahr):
            return 1e6                        # nur hinter, nicht weit hinter einer Deckung
        wert = 0.0
        # Zu nah am Gegner fuer seine Waffe: lieber eine weiter hinten.
        nah = K.BOTS["wunschabstand"].get(k.waffe_name, 220.0) * b["deckung_mindest"]
        d = p.distance_to(gefahr)
        if d < nah:
            wert += (nah - d) * b["deckung_zu_nah"]
        if welt.deckung(gefahr, p, k.ebene) == "wand":
            wert -= b["deckung_wand"]
        hin = gefahr - p
        for w in (-b["deckung_flanke_winkel"], b["deckung_flanke_winkel"]):
            if welt.deckung(p + hin.rotate(w), p, k.ebene) == "":
                wert += b["deckung_flanke"]
        if self.lehnpunkt(p, gefahr) is not None:
            wert -= b["deckung_ecke"]
        trupp = self.trupp_mitte()
        if trupp is not None:
            weg = p.distance_to(trupp) - K.TRUPP["zusammen"]
            if weg > 0:
                wert += weg * b["deckung_trupp_weg"]   # weg vom Trupp: lieber nicht
        for x in self.kameraden():
            if x.ebene != k.ebene:
                continue
            platz = getattr(getattr(x, "hirn", None), "deckung_ort", None)
            if platz is None:
                platz = x.pos
            if pygame.Vector2(platz).distance_to(p) < b["deckung_belegt"]:
                wert += b["deckung_belegt_strafe"]
        if self._platz_belegt(p) is not None:
            return 1e6                        # dort passt er nicht mehr hin (seit 0.34.206)
        return wert

    def _anspruch(self):
        """Die Stelle, die er fuer sich haelt (seit 0.34.206): die Deckung,
        zu der er geht, oder die, in die er nach dem Herauslehnen
        zurueckkehrt - oder None. Nur waehrend der Aktion, die dorthin
        fuehrt: ein liegen gebliebener Ort sperrte sonst die Stelle. Und nur,
        solange er nahe daran ist (`anspruch_weite`) und geradewegs hinkommt:
        ein Retter auf der anderen Seite einer Mauer, 57 px entfernt, hielt
        sonst sekundenlang eine Stelle, die er nie erreichte, und der
        Kamerad, der dort haette schiessen koennen, wich aus (Feuerschutz
        beim Bergen)."""
        tut = getattr(self._aktion_lief, "tut", None)
        ort = None
        if tut == "deckung" and self.deckung_ort is not None:
            ort = self.deckung_ort
        elif tut == "aus_deckung" and self._lehnen is not None and self._deckung_platz is not None:
            ort = self._deckung_platz
        k = self.k
        if ort is None or k.pos.distance_to(ort) > K.BOTS["anspruch_weite"]:
            return None
        if not self.g.welt.wege.gerade_frei(k.ebene, k.pos, ort, k.radius):
            return None
        return ort

    def _platz_belegt(self, p, vorrang: bool = False):
        """Der Kamerad, der dort steht oder dort hin will, wo fuer ihn kein
        Platz mehr ist (naeher als zwei Koerper) - oder None (seit
        0.34.206). Gemessen: zwei Maenner aus verschiedenen Trupps wollten
        an zwei Stellen derselben Kiste, 7 px auseinander, und drueckten
        sich bis zu zehn Sekunden gegeneinander. Mit `vorrang` zaehlt nur,
        wer naeher an seiner Stelle ist (gleich nah: die kleinere Nummer)
        - so weicht von zweien genau einer."""
        if not _in_armee(self):
            return None                       # nur in einer Armee (Trupp._in_armee)
        k = self.k
        p = pygame.Vector2(p)
        mein = k.pos.distance_to(p)
        for x in self.kameraden():
            if x.ebene != k.ebene or getattr(x, "am_boden", False):
                continue
            h = getattr(x, "hirn", None)
            if not _in_armee(h):
                continue
            eng = k.radius + getattr(x, "radius", 9.0) - 1.0
            sein = h._anspruch() if isinstance(h, GoapHirn) else None
            if sein is not None and sein.distance_to(p) < eng:
                if not vorrang:
                    return x
                d = x.pos.distance_to(sein)
                if d < mein - 1.0 or (abs(d - mein) <= 1.0 and x.nummer < k.nummer):
                    return x
            elif not vorrang and x.pos.distance_to(p) < eng:
                return x                      # er steht gerade dort
        return None

    # ── Was die Aktionen tun ──────────────────────────────────────
    # Jede gibt (Laufrichtung, Zielpunkt, feuern, zielen, Zustand) zurueck;
    # Zustand ist "laeuft", "fertig" oder "gescheitert".

    def tun_kaempfen(self, dt, ein):
        z = self.ziel
        if z is None or not self.ziel_ok(z):
            return _nichts("fertig")
        return self._kaempfen(dt, ein, mit_deckung=False) + ("laeuft",)

    def tun_dauerfeuer(self, dt, ein):
        """Auf eine Gruppe halten: stehen bleiben, lange Stoesse, ueber die
        ganze Gruppe schwenken (das Schwenken macht _kaempfen). Ohne Gruppe
        ist es vorbei."""
        z = self.ziel
        if z is None or not self.ziel_ok(z):
            return _nichts("fertig")
        if len(self.gruppe_um(z)) < 2:
            return _nichts("fertig")
        will, punkt, feuern, zielt = self._kaempfen(dt, ein, mit_deckung=False)
        if self.wurf_phase <= 0.0:
            will = pygame.Vector2(0, 0)
            p = self._stellung()
            if p is not None and self.trupp.gedeckt_hier(p, self.k.ebene, z.pos):
                will = self._an_stelle(p, ein)     # genau an die Deckung (0.34.52)
            elif p is not None and self.k.pos.distance_to(p) > K.TRUPP["stellung_weite"] * 1.5:
                # Im Trupp erst an seine Stellung (seit 0.34.51), dann stehend
                # halten - sonst blieb er stehen, wo das Feuer begann.
                will = self._weg_richtung(p, self.k.ebene, ein)
        return will, punkt, feuern, zielt, "laeuft"

    def tun_werfen(self, dt, ein):
        """Die Granate in eine Gruppe (in ihre Mitte, bots._werfen)."""
        z = self.ziel
        if self.wurf_phase <= 0.0:
            if z is None or not self.ziel_ok(z):
                return _nichts("gescheitert")
            self.wurf_platz = self._wurf_platz()
            nah, weit = K.BOTS["wurf_weite"]
            if self.wurf_platz < 0 or not (nah <= self.k.pos.distance_to(z.pos) <= weit * 1.1):
                return _nichts("gescheitert")
            if self.vorn_zu(z.pos):
                return _nichts("gescheitert")     # erst aus der Deckung heraus
            self.wurf_phase = 0.45
            self.wurf_rest = self.rnd.uniform(*K.BOTS["wurf_pause"])
            self.funken("granate", wichtig=True)
        ziel = z if (z is not None and z.lebt) else None
        if ziel is None:
            self.wurf_phase = 0.0
            return _nichts("gescheitert")
        will, punkt, werfen, zielt = self._werfen(dt, ein, ziel)
        return will, punkt, werfen, zielt, ("fertig" if werfen else "laeuft")

    def tun_nahkampf(self, dt, ein):
        z = self.ziel
        if z is None or not self.ziel_ok(z):
            return _nichts("fertig")
        return self._nahkampf(ein, z, self.k.pos.distance_to(z.pos)) + ("laeuft",)

    def tun_flankieren(self, dt, ein):
        k = self.k
        gefahr = self._gefahr()
        if gefahr is None:
            return _nichts("gescheitert")
        ort, ebene, gegen = gefahr
        z = self.ziel
        if z is not None and self.ziel_ok(z) and self.linie == "":
            # Er hat freie Bahn: die Flanke hat ihr Ziel erreicht.
            self.taktik = None
            return _nichts("fertig")
        if self.taktik is None or self.taktik.get("gegen") is not gegen:
            if not self.flanke_starten(gegen, ort, ebene):
                return _nichts("gescheitert")
        t = self.taktik
        if self.g.welt.zeit > t["bis"] or k.pos.distance_to(t["ort"]) < 14.0:
            self.taktik = None
            self.flanke_pause = K.BOTS["flanke_pause"]
            return _nichts("fertig")
        will = self._weg_richtung(t["ort"], t["ebene"], ein)
        return will, pygame.Vector2(ort), False, False, "laeuft"

    def tun_peilfeuer(self, dt, ein):
        """Auf einen Schuetzen, den man nur gepeilt hat (seit 0.34.168,
        gewuenscht: "auf ungefaehr die Position schiessen, wenn sie sich gut
        triangulieren laesst, sonst in die Richtung hin und her schwenken").
        Aus der Deckung, in Stoessen: drin warten, herauslehnen, ein Stoss,
        zurueck. Mehrere vermutete Schuetzen: kurze Stoesse, lange drin."""
        lage = self.peil_lage()
        z = self.ziel
        if lage is None or (z is not None and self.ziel_ok(z)):
            return _nichts("fertig")
        if not self._munition_reicht():
            return _nichts("gescheitert")
        p = K.BOTS["peilung"]
        k = self.k
        welt = self.g.welt
        jetzt = welt.zeit
        ort = lage["ort"]
        if lage["genau"]:
            punkt = pygame.Vector2(ort)
        else:
            hin = ort - k.pos
            w = p["schwenk_grad"] * math.sin(jetzt * p["schwenk_takt"] * math.tau + (k.nummer % 7))
            punkt = k.pos + hin.rotate(w)
        pf = self.__dict__.get("_peilfeuer")
        if pf is None or pf["ort"].distance_to(ort) > p["zusammen"] or jetzt > pf["neu"]:
            platz = self._deckung_suchen(ort) or pygame.Vector2(k.pos)
            pf = self._peilfeuer = dict(ort=pygame.Vector2(ort), platz=platz, neu=jetzt + 6.0,
                                        phase="drin", rest=self.rnd.uniform(0.2, 0.6))
        viele = lage["viele"]
        pf["rest"] -= dt
        if pf["rest"] <= 0.0:
            if pf["phase"] == "drin":
                pf["phase"] = "raus"
                pf["rest"] = self.rnd.uniform(*(p["stoss_viele"] if viele else p["stoss"]))
            else:
                pf["phase"] = "drin"
                pf["rest"] = self.rnd.uniform(*(p["warten_viele"] if viele else p["warten"]))
        feuern = False
        if pf["phase"] == "raus":
            lp = self.lehnpunkt(pf["platz"], ort) if welt.deckung(pf["platz"], ort, k.ebene) != "" else pf["platz"]
            stelle = lp if lp is not None else pf["platz"]
            will = self._an_stelle(stelle, ein)
            d = k.waffe_daten
            if d.get("art") == "schuss" and k.magazin.get(k.waffe_name, 0) <= 0:
                if k.nachlade_rest <= 0:
                    ein["knoepfe"].append("nachladen")
            elif (will.length_squared() < 0.01 and k.nachlade_rest <= 0
                    and abs(_winkel_diff(self.blick, _winkel_zu(k.pos, punkt))) <= 7.0
                    and not self.vorn_zu(punkt) and not self.kamerad_im_weg(k.pos.distance_to(punkt))):
                feuern = True
        else:
            will = self._an_stelle(pf["platz"], ein)
        return will, punkt, feuern, False, "laeuft"

    def tun_niederhalten(self, dt, ein):
        gefahr = self._gefahr()
        if gefahr is None or not self._munition_reicht():
            return _nichts("gescheitert")
        ort, ebene, gegen = gefahr
        if self.druck_rest <= 0.0 and self.gehirn.fakten.get("bergung_halten"):
            # Feuerschutz fuer den Retter ohne Pause (seit 0.34.54): zwischen
            # zwei Stoessen lagen sonst dreieinhalb Sekunden Ruhe.
            self.druck_pause = 0.0
            self._druck_lief = False
        if self.druck_rest <= 0.0:
            if self._druck_lief:
                return _nichts("fertig")
            if not self.druck_starten(gegen):
                return _nichts("gescheitert")
            self._druck_lief = True
        punkt = self.druckpunkt(ort, ebene)
        weiteste = max((self.druck_reichweite(n) for _nr, n in self._waffen_mit_munition()),
                       default=0.0)
        if self.k.pos.distance_to(punkt) > weiteste and not self._sieht_druck_gegen():
            # Keine Waffe reicht so weit (seit 0.34.169), und er sieht den
            # Schuetzen nicht: nicht stumm in der Stellung stehen, sondern
            # etwas anderes planen (naeher heran).
            self.druck_rest = 0.0
            return _nichts("gescheitert")
        will = pygame.Vector2(0, 0)
        p = self._stellung()
        if p is not None and self.trupp.gedeckt_hier(p, self.k.ebene, ort):
            # Im Trupp haelt er aus seiner gedeckten Stellung nieder (seit
            # 0.34.52) - nach dem Rauchwurf blieb er sonst im Freien stehen.
            will = self._an_stelle(p, ein)
            if self.gehirn.fakten.get("bergung_halten") and (
                    self.vorn_zu(punkt) or self.g.welt.deckung(self.k.pos, punkt, self.k.ebene) == "wand"):
                # Feuerschutz fuer den Retter (seit 0.34.54): steht die eigene
                # Deckung im Weg, lehnt er sich neben ihr heraus - halb in
                # Deckung, statt in die Kiste zu zielen.
                lp = self.lehnpunkt(p, ort)
                if lp is not None:
                    will = self._an_stelle(lp, ein)
        if will.length_squared() < 0.01 and self.g.welt.deckung(self.k.pos, punkt, self.k.ebene) == "wand":
            # Eine Mauer steht dazwischen, und er geht nirgendwohin, wo er
            # schiessen koennte (seit 0.34.54): niederhalten geht so nicht -
            # sonst zielte er nur stumm auf die Mauer, bis die Zeit um war.
            self.druck_rest = 0.0
            return _nichts("gescheitert")
        return will, punkt, self._abdruecken(dt, punkt, ein), False, "laeuft"

    def tun_deckung(self, dt, ein):
        k = self.k
        gefahr = self._gefahr()
        if gefahr is None:
            # Vor niemandem in Deckung: wo er steht, ist er sicher genug.
            self._deckung_platz = pygame.Vector2(k.pos)
            return _nichts("fertig")
        p = self._stellung()
        if (p is not None and self.gehirn.fakten.get("bergung_halten")
                and self.trupp.gedeckt_hier(p, k.ebene, gefahr[0])):
            # Waehrend einer geborgen wird, in die Deckung, die der Trupp ihm
            # gibt (seit 0.34.53) - nach dem Rauchwurf suchte er sich sonst
            # eine eigene, weiter vorn, und lehnte sich von dort hinaus. Auf
            # dem Weg dorthin, nicht geradeaus: oft steht die Mauer dazwischen.
            self.deckung_ort = None
            if k.pos.distance_to(p) <= K.TRUPP["deckung_genau"]:
                self._deckung_platz = pygame.Vector2(k.pos)
                return _nichts("fertig" if self._in_deckung() else "gescheitert")
            return self._an_stelle(p, ein), pygame.Vector2(gefahr[0]), False, False, "laeuft"
        if self.deckung_ort is not None and self.deckung_suche <= 0.0 \
                and self.dicht_gedeckt(self.deckung_ort, gefahr[0]):
            # Deckt der Platz noch, bleibt er (seit 0.34.52): kurz davor lag
            # er schon innerhalb des kleinsten Suchrings, die neue Suche fand
            # nichts, und er blieb eine Armlaenge vor der Kiste im Freien.
            self.deckung_suche = 0.6
        if self.deckung_ort is None or self.deckung_suche <= 0.0:
            self.deckung_ort = self._deckung_suchen(pygame.Vector2(gefahr[0]))
            self.deckung_suche = 0.6
            if self.deckung_ort is not None:
                # Bis an das Hindernis (seit 0.34.52), nicht eine Armlaenge davor.
                self.deckung_ort = an_deckung(self.g.welt, self.deckung_ort, k.radius, k.ebene, gefahr[0])
        if self.deckung_ort is not None and self._platz_belegt(self.deckung_ort, vorrang=True) is not None:
            # Ein Kamerad naeher an derselben Stelle (seit 0.34.206): nicht
            # beide hin - sonst drueckten sie sich dort gegeneinander.
            self.deckung_ort = None
            self.deckung_suche = 0.0
            return _nichts("gescheitert")
        if self.deckung_ort is None:
            return _nichts("gescheitert")
        d = self.deckung_ort - k.pos
        if d.length() < 5.0:
            self._deckung_platz = pygame.Vector2(k.pos)
            self.deckung_ort = None
            # Der Gegner ist inzwischen woanders und die Stelle deckt nicht
            # mehr: gescheitert, sonst plante er im selben Augenblick
            # wieder dieselbe Deckung (und so fort).
            return _nichts("fertig" if self._in_deckung() else "gescheitert")
        return d.normalize(), pygame.Vector2(gefahr[0]), False, False, "laeuft"

    def tun_abwarten(self, dt, ein):
        """In der Deckung bleiben, bis er sich gefangen hat - nachladen,
        wenn es sich lohnt, und dorthin schauen, wo der Gegner war. Laenger
        als `abwarten` haelt es keiner aus."""
        k = self.k
        if not self._in_deckung():
            return _nichts("gescheitert")
        if self.innen.stress < 0.3:
            return _nichts("fertig")
        self._abwarten += dt
        if self._abwarten > 4.0:
            self._abwarten = 0.0
            return _nichts("fertig")
        d = k.waffe_daten
        if (d.get("art") == "schuss" and k.nachlade_rest <= 0
                and k.magazin.get(k.waffe_name, 0) < d.get("magazin", 0) * 0.5
                and (not k.knapp or k.vorrat.get(k.waffe_name, 0) > 0)):
            ein["knoepfe"].append("nachladen")
        gefahr = self._gefahr()
        return pygame.Vector2(0, 0), (gefahr[0] if gefahr else None), False, False, "laeuft"

    def tun_nachladen(self, dt, ein):
        k = self.k
        name = k.waffe_name
        if k.nachlade_rest > 0:
            gefahr = self._gefahr()
            punkt = pygame.Vector2(gefahr[0]) if gefahr else None
            return pygame.Vector2(0, 0), punkt, False, False, "laeuft"
        if K.WAFFEN[name].get("art") == "schuss" and k.magazin.get(name, 0) > 0:
            return _nichts("fertig")
        # Lieber die andere Waffe nehmen, wenn die noch geladen ist - das
        # geht schneller als nachladen, und so macht es jeder Mensch auch.
        for i, n in enumerate(k.waffen):
            if n != name and K.WAFFEN[n].get("art") == "schuss" and k.magazin.get(n, 0) > 0:
                if self.waffen_rest <= 0.0:
                    ein["waffe"] = i
                    self.waffen_rest = 1.2
                return _nichts("laeuft")
        if k.knapp and k.vorrat.get(name, 0) <= 0:
            return _nichts("gescheitert")
        ein["knoepfe"].append("nachladen")
        return _nichts("laeuft")

    def tun_ausweichen(self, dt, ein):
        """Weg von der Granate - geradewegs, so schnell es geht. Wohin, ist
        egal, solange es weg ist; nur nicht in eine Wand."""
        k = self.k
        gr = self.granate_nah()
        if gr is None:
            return _nichts("fertig")
        ort, _r = gr
        weg = k.pos - ort
        if weg.length_squared() < 1.0:
            weg = pygame.Vector2(1, 0).rotate(self.rnd.uniform(0, 360))
        self.funken("granate_weg", wichtig=True)
        self.stoss_rest = 0.0
        return weg.normalize(), None, False, False, "laeuft"

    # ── Aus der Deckung (seit 0.34.43) ───────────────────────────
    def lehnpunkt(self, platz, gefahr):
        """Eine Stelle dicht neben der Deckung, von der aus nichts zwischen
        ihm und dem Gegner steht - dort lehnt er sich heraus."""
        k = self.k
        welt = self.g.welt
        hin = gefahr - platz
        if hin.length_squared() < 1.0:
            return None
        hin = hin.normalize()
        quer = pygame.Vector2(-hin.y, hin.x)
        for d in K.BOTS["lehnen_versatz"]:
            for seite in (self.seite, -self.seite):
                p = platz + quer * (seite * d) + hin * 4.0
                if not welt.frei(p, k.radius + 1, k.ebene, True):
                    continue
                if not welt.wege.gerade_frei(k.ebene, platz, p, k.radius):
                    continue
                if welt.deckung(p, gefahr, k.ebene) == "":
                    return p
        return None

    def tun_aus_deckung(self, dt, ein):
        """Aus der Deckung kaempfen, wie man es tut: drin warten, sich zur
        Seite herauslehnen, ein Feuerstoss, zurueck - und wieder. Gemeldet:
        "Bots blieben teils immer noch im Freien stehen und gruppierten
        sich dort. Sie sollen schon priorisieren, in Deckung zu gehen."
        Sieht er den Gegner vom Lehnpunkt aus nicht mehr, haelt er dorthin
        nieder, wo er war."""
        k = self.k
        b = K.BOTS
        jetzt = self.g.welt.zeit
        gefahr = self._gefahr()
        platz = self._deckung_platz
        if gefahr is None:
            self._lehnen = None
            return _nichts("fertig")
        if platz is None:
            return _nichts("gescheitert")
        st = self._lehnen
        if st is None or st["platz"] != platz:
            st = self._lehnen = dict(phase="drin", platz=pygame.Vector2(platz), punkt=None,
                                     bis=jetzt + self.rnd.uniform(*b["lehnen_warten"]) * 0.5,
                                     geschossen=False)
        ort = pygame.Vector2(gefahr[0])
        if st["phase"] in ("drin", "zurueck") and k.pos.distance_to(platz) > 4.0 \
                and self._platz_belegt(platz, vorrang=True) is not None:
            # Ein Kamerad will an dieselbe Stelle und ist naeher dran (seit
            # 0.34.206): eine andere Deckung suchen, statt ihn wegzuschieben.
            self._lehnen = None
            self._deckung_platz = None
            return _nichts("gescheitert")
        if st["phase"] == "drin":
            if k.pos.distance_to(platz) > 4.0:
                return self._weg_richtung(platz, k.ebene, ein), ort, False, False, "laeuft"
            if jetzt >= st["bis"]:
                punkt = self.lehnpunkt(platz, ort)
                if punkt is None:
                    self._lehnen = None
                    return _nichts("gescheitert")
                st.update(phase="raus", punkt=punkt, bis=jetzt + b["lehnen_raus"], geschossen=False)
            return pygame.Vector2(0, 0), ort, False, False, "laeuft"
        if st["phase"] == "raus":
            if k.pos.distance_to(st["punkt"]) > 4.0 and not st["geschossen"]:
                return self._weg_richtung(st["punkt"], k.ebene, ein), ort, False, False, "laeuft"
            z = self.ziel
            if z is not None and self.ziel_ok(z) and self.linie == "":
                _w, punkt, feuern, zielt = self._kaempfen(dt, ein, mit_deckung=False)
                if feuern:
                    st["geschossen"] = True
                fertig = st["geschossen"] and self.stoss_rest <= 0.0
                will = pygame.Vector2(0, 0)
            else:
                punkt = self.druckpunkt(ort, gefahr[1])
                feuern = self._munition_reicht() and self._abdruecken(dt, punkt, ein)
                if feuern:
                    st["geschossen"] = True
                fertig = st["geschossen"] and self.stoss_rest <= 0.0
                zielt = False
                will = pygame.Vector2(0, 0)
            if fertig or jetzt >= st["bis"]:
                st["phase"] = "zurueck"
            return will, punkt, feuern, zielt, "laeuft"
        # zurueck
        if k.pos.distance_to(platz) > 4.0:
            return self._weg_richtung(platz, k.ebene, ein), ort, False, False, "laeuft"
        lo, hi = b["lehnen_warten"]
        warten = self.rnd.uniform(lo, hi) * (1.0 + self.innen.stress)
        if self.gehirn.fakten.get("bergung_halten"):
            warten *= b["schutz_warten"]      # Feuerschutz fuer den Retter: oefter heraus (0.34.54)
        st.update(phase="drin", bis=jetzt + warten)
        return pygame.Vector2(0, 0), ort, False, False, "laeuft"

    def ecke(self):
        """Panik in der Deckung: die beste Stelle in der Naehe, die er
        erreicht, ohne die Deckung zu verlassen - dort, wo am meisten um ihn
        herum steht (in einem Haus die Ecke) und er vor jedem bekannten
        Gegner gedeckt ist. Gemeldet: "nicht probieren, am Gegner
        vorbeizurennen, sondern sich an die krasseste Deckung begeben, die
        sie erreichen koennen, ohne ihre bisherige Deckung zu verlassen." """
        from .trupp import deckung_ringsum
        k = self.k
        welt = self.g.welt
        orte = self.feind_orte()
        bestes, beste = None, 1e9
        for r in K.BOTS["ecke_radien"]:
            for i in range(12):
                p = k.pos + pygame.Vector2(r, 0).rotate(i * 30.0)
                if not welt.frei(p, k.radius + 1, k.ebene, True):
                    continue
                if not welt.wege.gerade_frei(k.ebene, k.pos, p, k.radius):
                    continue
                # Auf dem ganzen Weg gedeckt: sonst verliesse er die Deckung.
                if not (self.gedeckt(p, k.ebene) and self.gedeckt((k.pos + p) / 2, k.ebene)):
                    continue
                wert = -45.0 * deckung_ringsum(welt, p, k.ebene) + 0.4 * r
                if orte:
                    wert -= 0.3 * min(o.distance_to(p) for o in orte)
                if wert < beste:
                    bestes, beste = p, wert
        return bestes

    def tun_verkriechen(self, dt, ein):
        """Panik, aber schon in Deckung: in die beste Ecke, und dort bleiben,
        bis die Panik vorbei ist. Kommt einer zu nahe, ein Stoss blind."""
        k = self.k
        if not self.innen.panik:
            self._ecke = None
            return _nichts("fertig")
        if self._ecke is None:
            ecke = self.ecke()
            # Keine bessere Ecke: zurueck an seine Deckung, nicht stehen
            # bleiben, wo er sich gerade herauslehnt.
            platz = self._deckung_platz if self._deckung_platz is not None else k.pos
            self._ecke = ecke if ecke is not None else pygame.Vector2(platz)
        will = pygame.Vector2(0, 0)
        if k.pos.distance_to(self._ecke) > 4.0:
            will = self._weg_richtung(self._ecke, k.ebene, ein)
        else:
            self._deckung_platz = pygame.Vector2(self._ecke)
        z = self.ziel
        feuern = False
        punkt = None
        if z is not None and self.ziel_ok(z) and k.pos.distance_to(z.pos) < 120.0:
            punkt = pygame.Vector2(z.pos)
            feuern = self.rnd.random() < 0.5 and k.magazin.get(k.waffe_name, 0) > 0
        return will, punkt, feuern, False, "laeuft"

    def trupp_mitte(self):
        """Die Mitte der anderen aus seinem Trupp auf seiner Ebene - oder
        None ohne Trupp."""
        t = self.trupp
        k = self.k
        if t is None:
            return None
        andere = [m for m in t.lebende() if m is not k and m.ebene == k.ebene]
        if not andere:
            return None
        return sum((pygame.Vector2(m.pos) for m in andere), pygame.Vector2(0, 0)) / len(andere)

    def bedrohungs_richtungen(self, p=None) -> list:
        """Woher Gefahr kommt, von `p` aus (sonst von ihm): wen er frisch
        sieht oder hoert, und wer eben auf ihn schoss."""
        k = self.k
        jetzt = self.g.welt.zeit
        p = k.pos if p is None else p
        orte = []
        # In einer geknickten Front (0.34.51) zaehlt nur, was in seinem
        # Abschnitt steht - die andere Gruppe hat ein Kamerad im Blick. Wer
        # auf ihn schiesst, zaehlt immer. Welcher Abschnitt, entscheidet seit
        # 0.34.52 dieselbe Regel wie beim Ziel (im_abschnitt): mit nur 70 Grad
        # lagen zwei nahe Gruppen beide darin, und er stellte sich dauernd um.
        for w, (ort, ebene, zeit) in self.gesehen.items():
            if kampffaehig(w) and ebene == k.ebene and jetzt - zeit < 2.0:
                o = pygame.Vector2(w.pos if jetzt - zeit < 0.2 else ort)
                if self.im_abschnitt(o) is False:
                    continue
                orte.append(o)
        for w, (ort, ebene, zeit) in self.beschossen_von.items():
            if ebene == k.ebene and not any(ort.distance_to(o) < 50.0 for o in orte):
                orte.append(pygame.Vector2(ort))
        return orte

    @staticmethod
    def _spanne(p, orte) -> float:
        """Wie weit die Gegner von `p` aus auseinander stehen, in Grad: der
        kleinste Bogen, der alle Richtungen enthaelt."""
        winkel = sorted(math.degrees(math.atan2(o.y - p.y, o.x - p.x)) % 360.0
                        for o in orte if o.distance_to(p) > 1.0)
        if len(winkel) < 2:
            return 0.0
        luecken = [b - a for a, b in zip(winkel, winkel[1:])] + [winkel[0] + 360.0 - winkel[-1]]
        return 360.0 - max(luecken)

    def flankiert(self) -> bool:
        """Steht er zwischen Gegnern, die ihn von mehr als einer Seite
        sehen koennen? Gedeckt vor jedem ist er nicht flankiert."""
        orte = self.bedrohungs_richtungen()
        if len(orte) < 2 or self._spanne(self.k.pos, orte) <= K.BOTS["flanke_spanne"]:
            return False
        return not all(self.dicht_gedeckt(self.k.pos, o) for o in orte)

    def umstellplatz(self):
        """Ein Platz in der Naehe, von dem aus er alle Gegner vor sich hat
        (oder vor jedem gedeckt ist), nicht naeher an einem von ihnen, beim
        Trupp und auf einem Weg, der an keinem vorbeifuehrt."""
        k = self.k
        welt = self.g.welt
        b = K.BOTS
        orte = self.bedrohungs_richtungen()
        if len(orte) < 2:
            return None
        wege = welt.wege
        _s, feld = wege.feld_zu(k.ebene, k.pos)
        breite, hoehe = wege.breite[k.ebene], wege.hoehe[k.ebene]
        trupp = self.trupp_mitte()
        nah_jetzt = min(o.distance_to(k.pos) for o in orte)
        bestes, beste = None, 1e9
        for r in b["umstell_radien"]:
            for i in range(16):
                p = k.pos + pygame.Vector2(r, 0).rotate(i * 22.5)
                if not welt.frei(p, k.radius + 2, k.ebene, True):
                    continue
                if min(o.distance_to(p) for o in orte) < nah_jetzt - 20.0:
                    continue
                if any(_abstand_zur_strecke(o, k.pos, p) < 80.0 for o in orte):
                    continue
                if trupp is not None and p.distance_to(trupp) > K.TRUPP["zusammen"]:
                    continue
                tx, ty = wege.kachel(p)
                schritte = feld[ty * breite + tx] if 0 <= tx < breite and 0 <= ty < hoehe else -1
                if schritte < 0 or schritte * K.TILE > r * 1.8 + K.TILE:
                    continue
                gedeckt = all(self.dicht_gedeckt(p, o) for o in orte)
                spanne = self._spanne(p, orte)
                if spanne > b["flanke_spanne"] and not gedeckt:
                    continue
                wert = 2.0 * spanne + 0.5 * schritte * K.TILE - (b["deckung_wand"] if gedeckt else 0.0)
                if wert < beste:
                    bestes, beste = p, wert
        return bestes

    def tun_umstellen(self, dt, ein):
        """Flankiert: hinueber an einen Platz, von dem aus alle Gegner vor
        ihm stehen - im Gehen schiesst er auf den, der auf ihn schiesst."""
        k = self.k
        if not self.flankiert():
            self._umstellen = None
            return _nichts("fertig")
        if self._umstellen is None:
            self._umstellen = self.umstellplatz()
            if self._umstellen is None:
                return _nichts("gescheitert")
        if k.pos.distance_to(self._umstellen) < 6.0:
            self._umstellen = None
            self._deckung_platz = pygame.Vector2(k.pos)
            return _nichts("fertig")
        will, punkt, feuern, zielt = self._hin_und_kaempfen(dt, ein, self._umstellen)
        return will, punkt, feuern, zielt, "laeuft"

    def bessere_deckung(self):
        """Panik: eine Deckung weiter weg von jedem Gegner, den er kennt,
        dicht gedeckt vor allen, erreichbar auf geradem Weg, der an keinem
        vorbeifuehrt - lieber eine Mauer (seit 0.34.48)."""
        k = self.k
        welt = self.g.welt
        orte = self.feind_orte()
        if not orte:
            return None
        mitte = sum(orte, pygame.Vector2(0, 0)) / len(orte)
        jetzt_weit = min(o.distance_to(k.pos) for o in orte)
        bestes, beste = None, 1e9
        nah, fern, schritt = K.BOTS["wechsel_weg"]
        wege = welt.wege
        trupp = self.trupp_mitte()
        _s, feld = wege.feld_zu(k.ebene, k.pos)     # zu Fuss, um Mauern herum
        breite, hoehe = wege.breite[k.ebene], wege.hoehe[k.ebene]
        # In jeder Richtung in kleinen Schritten, bis zur ersten Stelle, die
        # dicht gedeckt ist: dicht hinter einer Mauer ist nur ein schmaler
        # Streifen, den wenige grosse Ringe nie trafen.
        for i in range(16):
            richtung = pygame.Vector2(1, 0).rotate(i * 22.5)
            r = nah
            while r <= fern:
                p = k.pos + richtung * r
                r += schritt
                if not welt.frei(p, k.radius + 2, k.ebene, True):
                    continue
                weit = min(o.distance_to(p) for o in orte)
                if weit < jetzt_weit + K.BOTS["wechsel_weiter"]:
                    continue
                if any(_abstand_zur_strecke(o, k.pos, p) < 90.0 for o in orte):
                    break                     # nicht am Gegner vorbei - und weiter erst recht nicht
                if trupp is not None and p.distance_to(trupp) > K.TRUPP["zusammen"]:
                    continue                  # nicht weg vom Trupp
                if not all(self.dicht_gedeckt(p, o) for o in orte):
                    continue
                tx, ty = wege.kachel(p)
                schritte = feld[ty * breite + tx] if 0 <= tx < breite and 0 <= ty < hoehe else -1
                if schritte < 0 or schritte * K.TILE > fern * 1.5:
                    break
                wert = 0.5 * schritte * K.TILE - 0.4 * weit
                if welt.deckung(mitte, p, k.ebene) == "wand":
                    wert -= K.BOTS["deckung_wand"]
                if wert < beste:
                    bestes, beste = p, wert
                break
        return bestes

    def tun_deckung_wechseln(self, dt, ein):
        """Panik: hinueber in eine bessere Deckung, dann ist er dort sicher
        (und verkriecht sich, wenn die Panik bleibt). Gibt es keine, ist es
        gescheitert - dann bleibt er oder rennt."""
        k = self.k
        if not self.innen.panik:
            self._wechsel = None
            return _nichts("fertig")
        if getattr(self, "_wechsel", None) is None:
            self._wechsel = self.bessere_deckung()
            if self._wechsel is None:
                return _nichts("gescheitert")
        if k.pos.distance_to(self._wechsel) < 5.0:
            self._deckung_platz = pygame.Vector2(self._wechsel)
            self._wechsel = None
            return _nichts("fertig")
        gefahr = self._gefahr()
        return (self._weg_richtung(self._wechsel, k.ebene, ein),
                (gefahr[0] if gefahr else None), False, False, "laeuft")

    def tun_fliehen(self, dt, ein):
        """Panik: weg vom Gegner, zu den eigenen Leuten, wenn welche da
        sind, die weiter weg vom Gegner stehen. Wer ihm zu nahe kommt,
        bekommt einen Stoss blind hinterher. Auftraege, Feuerschutz, der
        Kreis - alles egal, bis die Panik vorbei ist."""
        k = self.k
        if not self.innen.panik:
            self._flucht = None
            return _nichts("fertig")
        jetzt = self.g.welt.zeit
        orte = self.feind_orte()
        if self._flucht is None or jetzt > self._flucht[1]:
            if orte:
                mitte = sum(orte, pygame.Vector2(0, 0)) / len(orte)
                weg = k.pos - mitte
                if weg.length_squared() < 1.0:
                    weg = pygame.Vector2(1, 0)
                ziel = k.pos + weg.normalize() * 220.0
                trupp = self.trupp_mitte()
                if trupp is not None:
                    # Im Trupp: zu den eigenen Leuten, knapp hinter sie - nicht
                    # allein weg ins Freie (seit 0.34.50, gemeldet: "sie sollen
                    # auf der ungefaehren Hoehe ihres Trupps bleiben ... nicht
                    # alle einfach wegrennen").
                    hinten = trupp - mitte
                    ziel = trupp + (hinten.normalize() if hinten.length_squared() > 1.0
                                    else weg.normalize()) * K.TRUPP["flucht_hinter"]
                else:
                    for x in self.kameraden():
                        if x.ebene == k.ebene and x.pos.distance_to(mitte) > k.pos.distance_to(mitte):
                            ziel = (ziel + x.pos) / 2
                            break
            else:
                ziel = k.pos + pygame.Vector2(200, 0).rotate(self.rnd.uniform(0, 360))
            self._flucht = (ziel, jetzt + 1.0)
        will = self._weg_richtung(self._flucht[0], k.ebene, ein)
        z = self.ziel
        feuern = False
        punkt = None
        if z is not None and self.ziel_ok(z) and k.pos.distance_to(z.pos) < 140.0:
            punkt = pygame.Vector2(z.pos)
            feuern = self.rnd.random() < 0.5 and k.magazin.get(k.waffe_name, 0) > 0
        return will, punkt, feuern, False, "laeuft"

    def tun_nachsetzen(self, dt, ein):
        """Uebermut: dorthin, wo er den Gegner zuletzt sah - geradewegs,
        ohne Deckung, ohne auf die anderen zu warten."""
        k = self.k
        z = self.ziel
        if z is not None and self.ziel_ok(z):
            return _nichts("fertig")
        gefahr = self.letzter_feind()
        if gefahr is None:
            return _nichts("gescheitert")
        ort, ebene, _w = gefahr
        if k.pos.distance_to(ort) < 24.0:
            return _nichts("fertig")
        return self._weg_richtung(ort, ebene, ein), pygame.Vector2(ort), False, False, "laeuft"

    def tun_zum_kreis(self, dt, ein):
        k = self.k
        zone = self._zone()
        if zone is None:
            return _nichts("gescheitert")
        if k.ebene == zone[1] and k.pos.distance_to(zone[0]) <= K.ZONE["radius"] * 0.75:
            return _nichts("fertig")
        z = self.ziel
        if z is not None and self.ziel_ok(z):
            # Kaempfen auf dem Weg: die Kampfbewegung zieht ihn ohnehin
            # zum Kreis (bots._kampfbewegung).
            return self._kaempfen(dt, ein, mit_deckung=False) + ("laeuft",)
        return self._weg_richtung(zone[0], zone[1], ein), None, False, False, "laeuft"

    def tun_helfen(self, dt, ein):
        x = self._opfer()
        if x is None:
            return _nichts("fertig")
        will, punkt = self._helfen(x, ein)
        return will, punkt, False, False, "laeuft"

    def tun_sturm(self, dt, ein):
        r = self.taktik_sturm(dt, ein)
        if r is None:
            return _nichts("fertig")
        will, punkt, feuern = r
        return will, punkt, feuern, False, "laeuft"

    def tun_suchen(self, dt, ein):
        z = self.ziel
        if z is not None and self.ziel_ok(z):
            if self.linie == "":
                return _nichts("fertig")
            # Er sieht ihn, aber eine Kiste steht dazwischen. "Fertig" hiesse
            # hier: angreifen geht nicht (keine freie Linie), also wieder
            # suchen, wieder fertig - und er stand dabei still im Feuer
            # (gesehen in der Aufnahme, 0.34.31). Die Kampfbewegung geht
            # zur Seite, bis die Bahn frei ist.
            return self._kaempfen(dt, ein, mit_deckung=False) + ("laeuft",)
        # Gehoert, aber nicht gesehen: dorthin, wo es war.
        ort = self.unerklaert()
        if ort is not None and self.verdacht is None:
            self.verdacht = (pygame.Vector2(ort), self.k.ebene, self.g.welt.zeit + 3.0)
        will, punkt = self._unterwegs(dt, ein)
        return will, punkt, False, False, "laeuft"


    # ── Bergen (seit 0.34.40) ─────────────────────────────────────
    def tun_zum_kameraden(self, dt, ein):
        """Hin zu dem, der liegt."""
        k = self.k
        x = self._opfer()
        if x is None:
            return _nichts("fertig")
        if x.ebene == k.ebene and k.pos.distance_to(x.pos) <= K.REVIVE["reichweite"] - 6:
            return _nichts("fertig")
        will = self._weg_richtung(x.pos, x.ebene, ein)
        gefahr = self._gefahr()
        return will, (gefahr[0] if gefahr else None), False, False, "laeuft"

    def tun_ziehen(self, dt, ein):
        """Den Liegenden an eine gedeckte Stelle ziehen. Er haengt an einer
        kurzen Leine hinter ihm (Gefecht._ziehen), also geht er ein Stueck
        ueber die Stelle hinaus. Beide Haende am Kameraden: kein Schuss."""
        k = self.k
        x = self._opfer()
        if x is None:
            self._berge_ort = None
            return _nichts("fertig")
        if self.sicher_gedeckt(x.pos, x.ebene):
            self._berge_ort = None
            return _nichts("fertig")
        # Der Platz bleibt, solange er deckt - auch wenn er nicht mehr ganz
        # sicher ist: lieber dorthin als dauernd woandershin.
        ort = getattr(self, "_berge_ort", None)
        if ort is None or not self.fest_gedeckt(ort, x.ebene):
            ort = self._berge_ort = self.bergeplatz(x)
        if ort is None:
            return _nichts("gescheitert")
        if k.pos.distance_to(x.pos) > K.REVIVE["reichweite"] - 2 and k.zieht is None:
            return self._weg_richtung(x.pos, x.ebene, ein), None, False, False, "laeuft"
        ein["ziehen"] = True
        ein["wen"] = x.nummer            # ihn, nicht den, der daneben liegt (0.34.55)
        weg = ort - x.pos
        if weg.length() < 8.0:
            self._berge_ort = None
            return _nichts("fertig")
        hin = ort + weg.normalize() * K.ZIEHEN["leine"]
        will = self._weg_richtung(hin, x.ebene, ein)
        gefahr = self._gefahr()
        return will, (gefahr[0] if gefahr else None), False, False, "laeuft"

    # ── Aktionen im Trupp (seit 0.34.39) ─────────────────────────
    def _hin_und_kaempfen(self, dt, ein, p, ebene=None):
        """Zu einem Ort - und wenn er dabei einen Gegner frei vor sich hat,
        schiesst er im Gehen."""
        k = self.k
        will = self._weg_richtung(p, k.ebene if ebene is None else ebene, ein)
        z = self.ziel
        if z is not None and self.ziel_ok(z) and self.linie == "":
            _w, punkt, feuern, zielt = self._kaempfen(dt, ein, mit_deckung=False)
            return will, punkt, feuern, zielt
        gefahr = self._gefahr()
        return will, (gefahr[0] if gefahr else None), False, False

    def tun_zur_stelle(self, dt, ein):
        """An seine Stellung im Trupp (seine Bahn, seinen Platz in der Linie)."""
        p = self._stellung()
        if p is None:
            return _nichts("fertig")
        t = self.trupp
        k = self.k
        if t.marsch and self._gefahr() is None:
            # Im Marsch aufschliessen wie beim Folgen (seit 0.34.58) - nicht
            # hinrennen und stehen bleiben. Fertig erst auf der Ebene des
            # Anfuehrers: sonst hiess es "fertig", gleich wieder "nicht in
            # Formation", und er stand an der Treppe und zuckte.
            f = t.fuehrer
            if (f is None or f.ebene == k.ebene) and k.pos.distance_to(p) <= K.TRUPP["folgen_weite"]:
                return _nichts("fertig")
            will, blick = self._marschieren(p, ein)
            return will, blick, False, False, "laeuft"
        if k.pos.distance_to(p) <= K.TRUPP["stellung_weite"] * 0.6:
            return _nichts("fertig")
        r = self._hin_und_kaempfen(dt, ein, p)
        tempo = t.auftrag.get("tempo") if t is not None else None
        if tempo and self._gefahr() is None:
            # Ein Auftrag der Armee mit Tempo (seit 0.34.161): Lager, Kolonne,
            # VIP - gehen, nicht rennen.
            r = (r[0] * tempo,) + tuple(r[1:])
        return r + ("laeuft",)

    def tun_welle(self, dt, ein):
        """Rueckzug oder Druck in Wellen: wer dran ist, zieht an seine neue
        Stellung (und schiesst dabei, wenn er kann); wer nicht dran ist,
        deckt - kaempft von da, wo er steht, oder haelt nieder."""
        t = self.trupp
        if t is None or t.zustand not in ("rueckzug", "druck"):
            return _nichts("fertig")
        k = self.k
        p = t.stellung(k)
        if (k.nummer in t.welle or k.nummer in t.flanker) and p is not None \
                and k.pos.distance_to(p) > K.TRUPP["stellung_weite"] * 0.6:
            return self._hin_und_kaempfen(dt, ein, p) + ("laeuft",)
        z = self.ziel
        if z is not None and self.ziel_ok(z) and self.linie == "":
            _w, punkt, feuern, zielt = self._kaempfen(dt, ein, mit_deckung=False)
            return pygame.Vector2(0, 0), punkt, feuern, zielt, "laeuft"
        gefahr = self._gefahr()
        if gefahr is not None and self._munition_reicht():
            punkt = self.druckpunkt(gefahr[0], gefahr[1])
            return pygame.Vector2(0, 0), punkt, self._abdruecken(dt, punkt, ein), False, "laeuft"
        return _nichts("laeuft")

    def tun_sektor(self, dt, ein):
        """Igel und Engstelle: an seine Stellung im Ring (oder im Bogen),
        dann dort bleiben und in seinen Sektor schauen. Wer dort auftaucht,
        ist fuer angreifen - das Ziel kommt von selbst, sobald er ihn sieht."""
        t = self.trupp
        if t is None or t.zustand not in ("igel", "engstelle"):
            return _nichts("fertig")
        k = self.k
        p = t.stellung(k)
        if p is not None and k.pos.distance_to(p) > K.TRUPP["stellung_weite"] * 0.6:
            return self._hin_und_kaempfen(dt, ein, p) + ("laeuft",)
        blick = t.blick_fuer(k)
        ort = self.unerklaert()
        if ort is not None and blick is not None and (ort - k.pos).dot(blick - k.pos) > 0:
            blick = ort                       # etwas in seinem Sektor: dorthin
        return pygame.Vector2(0, 0), (pygame.Vector2(blick) if blick else None), False, False, "laeuft"

    def tun_verlegen(self, dt, ein):
        """Zu einem anderen Trupp, der um Hilfe gerufen hat: der Anfuehrer
        geht vor, die anderen in ihrer Linie hinterher (_unterwegs)."""
        t = self.trupp
        if t is None or t.hilfe is None:
            return _nichts("fertig")
        z = self.ziel
        if z is not None and self.ziel_ok(z):
            return _nichts("fertig")              # unterwegs Kontakt: erst der
        will, punkt = self._unterwegs(dt, ein)
        return will, punkt, False, False, "laeuft"

    def funkplatz(self):
        """Wo er in Ruhe funken kann: wenigstens `funk_abstand` von jedem
        Gegner weg, den er kennt - lieber dort, wo er auch gedeckt ist -, auf
        geradem Weg, der nicht an ihnen vorbeifuehrt. None: wo er steht, geht
        es schon, oder es gibt keinen solchen Platz."""
        k = self.k
        welt = self.g.welt
        t = K.TRUPP
        orte = self.feind_orte()

        def weit_genug(p):
            return all(o.distance_to(p) >= t["funk_abstand"] for o in orte)

        if not orte or weit_genug(k.pos):
            return None
        bestes, beste = None, 1e9
        for r in t["funk_weg_radien"]:
            for i in range(12):
                p = k.pos + pygame.Vector2(r, 0).rotate(i * 30.0)
                if not welt.frei(p, k.radius + 2, k.ebene, True) or not weit_genug(p):
                    continue
                if any(_abstand_zur_strecke(o, k.pos, p) < 110.0 for o in orte):
                    continue
                if not welt.wege.gerade_frei(k.ebene, k.pos, p, k.radius + 1):
                    continue
                wert = r - 0.3 * min(o.distance_to(p) for o in orte)
                if all(self.dicht_gedeckt(p, o) for o in orte):
                    wert -= K.BOTS["deckung_wand"]    # dort auch gedeckt: besser
                if wert < beste:
                    bestes, beste = p, wert
            if bestes is not None:
                return bestes
        return None

    def _funken_tun(self, art: str):
        """Ein Spruch ins Funkgeraet (seit 0.34.48 in zwei Teilen): erst
        zieht er sich zurueck, an einen gedeckten Platz weit genug weg vom
        Gegner (`funkplatz`), dann spricht er, bis er durch ist
        (K.TRUPP["funk_dauer"]) - erst dann haben ihn die anderen. Trifft
        ihn dabei eine Kugel oder sieht er einen Gegner dicht vor sich, ist
        der Spruch nicht raus: wer einen Trupp ueberrascht, laesst ihn nicht
        funken."""
        t = self.trupp
        k = self.k
        if t is None or not getattr(k, "funkgeraet", False):
            return _nichts("gescheitert")
        T = K.TRUPP
        jetzt = self.g.welt.zeit
        # Eben gestoert: erst nach einer Pause wieder versuchen (0.34.115).
        if jetzt < self.__dict__.get("funk_gestoert_bis", 0.0):
            return _nichts("gescheitert")
        laeuft = self.funk_laeuft
        gefahr = self._gefahr()
        blick = gefahr[0] if gefahr else None
        if laeuft is None or laeuft["art"] != art:
            dauer = T["funk_dauer"] * (0.5 if art == "zusage" else 1.0)
            self.funk_laeuft = laeuft = dict(art=art, dauer=dauer, phase="weg", ort=self.funkplatz(),
                                             weg_bis=jetzt + T["funk_weg_zeit"],
                                             text=t.funk_text(art, (t.hilfe or {}).get("fuer")),
                                             anfang=jetzt, bis=jetzt + dauer, leben=k.leben)
        if laeuft["phase"] == "weg":
            ort = laeuft["ort"]
            if ort is not None and k.pos.distance_to(ort) > 6.0 and jetzt < laeuft["weg_bis"]:
                return self._weg_richtung(ort, k.ebene, ein=None), blick, False, False, "laeuft"
            laeuft.update(phase="senden", anfang=jetzt, bis=jetzt + laeuft["dauer"], leben=k.leben)
        # Im Stoerkreis eines gegnerischen Funkwagens (seit 0.34.115) rauscht
        # es nur: der Spruch kommt nicht durch. Man sieht es am Funker wie bei
        # jedem anderen Abbruch (grauer, zerrissener Ring, rotes Kreuz).
        gestoert = getattr(self.g, "funk_gestoert", None)
        if gestoert is not None and gestoert(k):
            self.funk_gestoert_bis = jetzt + T["funk_gestoert_pause"]
            self._funk_abbrechen()
            return _nichts("gescheitert")
        # Ueberrascht ist er, wenn einer dicht dran ist oder auf ihn schiesst
        # - nicht schon, weil einer in Sicht steht.
        nah = False
        for w, (ort, ebene, zeit) in self.gesehen.items():
            if not w.lebt or getattr(w, "am_boden", False) or jetzt - zeit > 0.3:
                continue
            if k.pos.distance_to(w.pos) < T["funk_stoer"] or self._schiesst_auf_mich(w):
                nah = True
                break
        if k.leben < laeuft["leben"] - 0.5 or nah:
            self._funk_abbrechen()
            return _nichts("gescheitert")
        if jetzt >= laeuft["bis"]:
            t.funk_senden(art)
            self.funk_laeuft = None
            # Durch (seit 0.34.58): ein Ton und ein Zeichen am Funker -
            # gemeldet: man sah nie, ob ein Spruch ankam.
            self.funk_ende = (jetzt, "durch")
            self.g.welt.klang("funk_durch", 0.7, k.pos, k.ebene)
            return _nichts("fertig")
        return pygame.Vector2(0, 0), blick, False, False, "laeuft"

    def _funk_abbrechen(self) -> None:
        """Der Spruch ist nicht raus. Sprach er schon, sieht man es am
        Funker (seit 0.34.58); auf dem Weg zum Funkplatz hatte noch keiner
        etwas gehoert."""
        laeuft = self.funk_laeuft
        self.funk_laeuft = None
        if laeuft is None:
            return
        self.gehirn.log("FUNK ABGEBROCHEN")
        if laeuft.get("phase") == "senden" and self.k.lebt and not getattr(self.k, "am_boden", False):
            self.funk_ende = (self.g.welt.zeit, "abgebrochen")

    def tun_funk_hilfe(self, dt, ein):
        return self._funken_tun("hilfe")

    def tun_funk_lage(self, dt, ein):
        return self._funken_tun("lage")

    def tun_funk_zusage(self, dt, ein):
        return self._funken_tun("zusage")

    def tun_rauch(self, dt, ein):
        """Rauch genau dorthin, wo er gebraucht wird (seit 0.34.46): auf den
        Liegenden - in den Rauch hinein sieht keiner, und die Retter sind
        darin auch verborgen -, beim Rueckzug auf den Trupp selbst. Vorher
        lag er zwischen dem Trupp und dem Gegner; gemeldet: "nicht einfach
        nur zwischen Gegner und den Kameraden, das bringt ja nichts. Man
        kann ja darueber hinwegschauen." Ist der Ort weiter als der Wurf,
        geht er erst naeher heran. Geworfen wird wie jede Wurfwaffe."""
        k = self.k
        gefahr = self._gefahr()
        if gefahr is None or self.g.welt.zeit < getattr(self, "_rauch_pause_bis", 0.0):
            return _nichts("gescheitert")
        soll = self.rauch_ort(gefahr[0])
        if self.wurf_phase <= 0.0:
            self.wurf_platz = self._rauch_platz()
            if self.wurf_platz < 0:
                return _nichts("gescheitert")
            weit = K.WAFFEN[k.waffen[self.wurf_platz]]["wurf_max"] * 0.9
            # Zu weit, oder etwas steht im Weg (seine eigene Deckung): erst
            # dorthin, wo er frei werfen kann - sonst brach vorn_zu den Wurf
            # bei jedem Bild ab und er stand ewig da (gesehen in der Aufnahme).
            if k.pos.distance_to(soll) > weit or not self.wurfbahn_frei(soll):
                # Hoechstens ein paar Sekunden dorthin (seit 0.34.55): hinter
                # einer langen Mauer lief der Anfuehrer zwoelf Sekunden lang
                # um sie herum, statt Feuerschutz zu geben - und der Retter
                # stand allein. Dann eben ohne Rauch, eine Weile lang.
                jetzt = self.g.welt.zeit
                lauf = getattr(self, "_rauch_lauf", None)
                if lauf is None or jetzt - lauf[1] > 0.5:
                    lauf = (jetzt, jetzt)
                self._rauch_lauf = (lauf[0], jetzt)
                if jetzt - lauf[0] > K.BOTS["rauch_laufen"]:
                    self._rauch_lauf = None
                    self._rauch_pause_bis = jetzt + K.BOTS["rauch_pause"]
                    return _nichts("gescheitert")
                return self._weg_richtung(soll, k.ebene, ein), pygame.Vector2(gefahr[0]), False, False, "laeuft"
            self._rauch_lauf = None
            self.wurf_phase = 0.45
            self.sagen("RAUCH!", wichtig=True)
        ziel = _Stelle(soll, k.ebene)
        ziel.genau = True                 # nicht auf 40 Prozent des Weges (bots._werfen)
        will, punkt, werfen, zielt = self._werfen(dt, ein, ziel)
        return will, punkt, werfen, zielt, ("fertig" if werfen else "laeuft")

    def wurfbahn_frei(self, nach) -> bool:
        """Fliegt eine Granate von ihm bis `nach`, ohne anzustossen? Nicht
        nur die Mitte, auch ihre Breite zu beiden Seiten (seit 0.34.52): wer
        am Ende einer Mauer stand, streifte deren Ecke, und der Rauch prallte
        drei Kacheln am Verwundeten vorbei."""
        k = self.k
        welt = self.g.welt
        hin = pygame.Vector2(nach) - k.pos
        if hin.length_squared() < 1.0:
            return True
        quer = pygame.Vector2(-hin.y, hin.x).normalize() * K.BOTS["wurf_breite"]
        return all(welt.deckung(k.pos + q, pygame.Vector2(nach) + q, k.ebene) == ""
                   for q in (pygame.Vector2(0, 0), quer, -quer))

    def rauch_ort(self, gefahr):
        """Wohin der Rauch gehoert: auf den Liegenden, ein Stueck zum Gegner
        hin (dort laufen die Retter hinein); sonst auf die Mitte des
        Trupps."""
        k = self.k
        x = self._opfer()
        if x is not None and self.gehirn.fakten.get("kamerad_liegt"):
            mitte = pygame.Vector2(x.pos)
        else:
            leute = self.trupp.lebende() if self.trupp is not None else [k]
            leute = [m for m in leute if m.ebene == k.ebene] or [k]
            mitte = sum((pygame.Vector2(m.pos) for m in leute), pygame.Vector2(0, 0)) / len(leute)
        hin = pygame.Vector2(gefahr) - mitte
        if hin.length_squared() > 1.0:
            mitte += hin.normalize() * K.BOTS["rauch_vor"]
        return mitte


class Zuruf:
    """Ein Zuruf fuer die Anzeige im Testmodus: wer, was, wann."""

    def __init__(self, name: str, text: str, zeit: float) -> None:
        self.name = name
        self.text = text
        self.zeit = zeit


class _Stelle:
    """Ein Ort, auf den sich zielen laesst wie auf ein Wesen (pos, ebene)."""

    radius = 9.0
    genau = False                     # True: Rauch genau hierhin (tun_rauch)

    def __init__(self, pos, ebene: int) -> None:
        self.pos = pygame.Vector2(pos)
        self.ebene = int(ebene)


# Was `tut:` in wesen/bots.txt heissen darf, und was es dann tut.
TUN = {name[4:]: getattr(GoapHirn, name) for name in dir(GoapHirn)
       if name.startswith("tun_")}
