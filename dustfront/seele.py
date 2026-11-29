"""
DUSTFRONT - Die Seele eines Soldaten (experimentell, seit 0.34.161)
==================================================================

Gewuenscht: "den Anfang der Umsetzung fuer spaeter, also mit Backstorys,
Beziehungen, Gefuehlsentwicklungen durch internen Dialog, Verrat,
Misstrauen, Angst, Missachtung von Befehlen, echter Panik usw."

Nur im Modus MENSCH der Armeen (armee.py) - nie in Runden: dort sind Bots
loyal (docs/KI.md 2.16). Darunter liegt weiter das Innenleben jedes
GOAP-Bots (innenleben.py: Stress, Zuversicht, Panik); die Seele ist das,
was ein Mensch mitbringt und was sich ueber Minuten aendert.

* **Vorgeschichte**: Herkunft, Beruf vorher, wen er zuhause hat, warum er
  kaempft, was ihn gepraegt hat (K.SEELE vorgeschichte). Sie fuellt die
  Gedanken mit Namen und Orten - und der Grund pragt ihn: wer aus Zwang
  dabei ist, ist weniger treu; wer Rache will, wird schneller wuetend.
* **Persoenlichkeit** (0 bis 1, gewuerfelt): Mut, Treue, Empathie,
  Misstrauen, Stolz, Glaube, Neurotizismus.
* **Gefuehle** (0 bis 1): Angst, Wut, Trauer, Scham, Hoffnung - und das
  Vertrauen in die Fuehrung. Ereignisse schieben sie (K.SEELE ereignisse),
  mit der Zeit gehen sie zurueck.
* **Beziehungen** zu den Kameraden: Vertrauen, Zuneigung, Groll. Manche
  sind Freunde (aus demselben Ort), manche Rivalen. Faellt ein Freund,
  trifft es ihn hart, und wer ihn erschoss, wird sein Ziel (Rache).
* **Innerer Dialog**: alle paar Sekunden denkt er etwas zu dem Gefuehl, das
  gerade oben ist. Das ist nicht nur Anzeige: wer gruebelt
  (Neurotizismus), dem waechst das Gefuehl beim Denken; wer Glauben oder
  Stolz hat, haelt sich mit einer Gegenstimme ("REISS DICH ZUSAMMEN.")
  selbst. So entwickeln sich die Gefuehle aus dem Gedachten.
* **Befehle**: ein riskanter Befehl wird gegen Angst, Vertrauen, Treue und
  Disziplin gewogen - gehorchen, zoegern (ein paar Sekunden bleibt er,
  wo er ist) oder verweigern (er bleibt laenger zurueck und sagt es).
  Ein Zugfuehrer kann so einen Befehl des Stabs ablehnen; zweimal, und er
  wird abgeloest (armee.Armee._abloesen).
* **Misstrauen** waechst, wenn unter einem Befehl Kameraden fallen, wenn
  der Fuehrer flieht oder wenn die eigenen Leute auf einen schiessen. In
  Ruhepausen reden sie darueber (`tratschen`): Meinungen ueber den Fuehrer
  gleichen sich an - Misstrauen steckt an, Vertrauen auch.
* **Echte Panik**: ab genug Angst (der Mut verschiebt die Schwelle) rennt
  er weg und schreit - oder er erstarrt (Neurotizismus) und tut nichts.
  Das ist laenger und tiefer als die Panik des Innenlebens.
* **Desertieren**: Angst und Misstrauen zusammen hoch - er geht, weg von
  den Gegnern, und kommt nicht wieder.
* **Verrat**: kein Vertrauen mehr in die Fuehrung, viel Groll, wenig Treue
  - er laeuft ueber und sagt den anderen, wo seine alten Kameraden stehen.
"""

from __future__ import annotations

import math

import pygame

from . import config as K


GEFUEHLE = ("angst", "wut", "trauer", "scham", "hoffnung")
ZUEGE = ("mut", "treue", "empathie", "misstrauen", "stolz", "glaube", "neurotik")


class Seele:
    def __init__(self, k, armee, rnd) -> None:
        self.k = k
        self.armee = armee
        self.rnd = rnd
        v = K.SEELE["vorgeschichte"]
        self.vorgeschichte = dict(herkunft=rnd.choice(v["herkunft"]), beruf=rnd.choice(v["beruf"]),
                                  familie=rnd.choice(v["familie"]), grund=rnd.choice(v["grund"]),
                                  narbe=rnd.choice(v["narbe"]))
        self.zuege = {z: rnd.uniform(0.1, 0.9) for z in ZUEGE}
        # Der Mut des Hirns ist derselbe Mensch.
        mut = getattr(k.hirn, "merkmale", {}).get("mut")
        if mut is not None:
            self.zuege["mut"] = float(mut)
        grund = self.vorgeschichte["grund"]
        if grund == "ZWANG":
            self.zuege["treue"] *= 0.5
        elif grund in ("PFLICHT", "UEBERZEUGUNG"):
            self.zuege["treue"] = min(1.0, self.zuege["treue"] + 0.3)
        narbe = self.vorgeschichte["narbe"]
        self.gefuehle = dict(angst=0.15 if narbe != "WAR NOCH NIE IM GEFECHT" else 0.3,
                             wut=0.2 if grund == "RACHE" else 0.05, trauer=0.05, scham=0.0,
                             hoffnung=0.5)
        self.vertrauen = rnd.uniform(0.45, 0.85)   # in die Fuehrung
        self.beziehungen: dict = {}                 # Nummer -> dict(vertrauen, zuneigung, groll, art)
        self.gedanken: list = []                    # (Zeit, Text)
        self.gedanke_rest = rnd.uniform(*K.SEELE["gedanke_alle"])
        self.zustand = "dabei"     # dabei, zoegert, verweigert, panik, erstarrt, desertiert, uebergelaufen
        self.zustand_bis = 0.0
        self.rache_ziel = None
        self.verlorene_freunde: list = []
        self.befehl_zuletzt = None
        self.abseits = None        # dict(trupp, alt) solange er nicht beim Trupp ist
        self.verzweiflung = 0.0    # waechst, solange Angst und Misstrauen zu viel sind
        self.panik_sperre_bis = 0.0
        self.zuletzt = ""

    # ── Hilfen ────────────────────────────────────────────────────
    def _fuellen(self, text: str) -> str:
        fuehrer = self.armee.kommandeur
        zug = self._zug()
        if zug is not None and zug.fuehrer is not None and zug.fuehrer is not self.k:
            fuehrer = zug.fuehrer
        if fuehrer is self.k:
            fuehrer = None            # wer selbst fuehrt, denkt ueber "die da oben"
        freund = self._freund()
        return (text.replace("{f}", self.vorgeschichte["familie"])
                .replace("{h}", self.vorgeschichte["herkunft"].replace("AUS ", "").replace("VON ", ""))
                .replace("{b}", self.vorgeschichte["beruf"])
                .replace("{fu}", fuehrer.name if fuehrer is not None else "DER STAB")
                .replace("{fr}", freund or "ER"))

    def _freund(self):
        if self.verlorene_freunde:
            return self.verlorene_freunde[-1]
        for nr, b in self.beziehungen.items():
            if b["art"] == "freund":
                k = self.armee.g.kaempfer.get(nr)
                if k is not None:
                    return k.name
        return None

    def _zug(self):
        t = getattr(self.k.hirn, "trupp", None)
        return getattr(t, "zug", None) if t is not None else (self.abseits or {}).get("zug")

    def denken(self, text: str) -> None:
        self.gedanken.append((self.armee.g.welt.zeit, self._fuellen(text)))
        del self.gedanken[:-K.SEELE["gedanken_merken"]]

    def sagen(self, art: str, wichtig: bool = True) -> None:
        saetze = K.SEELE["saetze"].get(art)
        if saetze and hasattr(self.k.hirn, "sagen"):
            self.k.hirn.sagen(self._fuellen(self.rnd.choice(saetze)), wichtig=wichtig)

    def _aendern(self, aenderung: dict, anteil: float = 1.0) -> None:
        z = self.zuege
        for g, d in aenderung.items():
            d *= anteil
            if g == "angst" and d > 0:
                d *= 1.3 - 0.6 * z["mut"]
            if g == "wut" and d > 0 and self.vorgeschichte["grund"] == "RACHE":
                d *= 1.5
            if g == "trauer" and d > 0:
                d *= 0.6 + 0.8 * z["empathie"]
            self.gefuehle[g] = max(0.0, min(1.0, self.gefuehle[g] + d))

    def dominant(self) -> str:
        """Woran er gerade denkt."""
        g = dict(self.gefuehle)
        g["misstrauen"] = (1.0 - self.vertrauen) * (0.5 + self.zuege["misstrauen"])
        art = max(g, key=g.get)
        if g[art] < 0.25:
            return "ruhe"
        if art == "scham":
            return "angst"
        return art

    # ── Ereignisse ────────────────────────────────────────────────
    def ereignis(self, art: str, wer=None, anteil: float = 1.0) -> None:
        self.zuletzt = art
        e = K.SEELE["ereignisse"].get(art)
        if e:
            self._aendern(e, anteil)
        if art == "fuehrer_tot":
            self.vertrauen = max(0.0, self.vertrauen - 0.1)
        elif art == "abgeloest":
            self.gefuehle["scham"] = min(1.0, self.gefuehle["scham"] + 0.5)
            self.gefuehle["wut"] = min(1.0, self.gefuehle["wut"] + 0.3)
            self.vertrauen = max(0.0, self.vertrauen - 0.3)
            self.denken("DIE HABEN MICH ABGESÄGT.")
        elif art == "sieg":
            self.vertrauen = min(1.0, self.vertrauen + 0.08)
        # Ein starkes Ereignis geht nicht spurlos am Innenleben vorbei.
        innen = getattr(self.k.hirn, "innen", None)
        if innen is not None and art in ("freund_tot", "fuehrer_tot"):
            innen.ereignis("kamerad")

    def getroffen(self, von) -> None:
        if von is not None and getattr(von, "team", -2) == self.k.team and von is not self.k:
            # Die eigenen Leute schiessen auf mich.
            self.ereignis("eigenbeschuss")
            b = self.beziehung(von)
            b["groll"] = min(1.0, b["groll"] + 0.4)
            b["vertrauen"] = max(0.0, b["vertrauen"] - 0.3)
            self.vertrauen = max(0.0, self.vertrauen - 0.05)
            self.denken("DER IDIOT HAT AUF MICH GESCHOSSEN!")
        else:
            self.ereignis("getroffen")

    def beziehung(self, k) -> dict:
        nr = getattr(k, "nummer", k)
        b = self.beziehungen.get(nr)
        if b is None:
            b = self.beziehungen[nr] = dict(vertrauen=0.5, zuneigung=0.4, groll=0.0, art="kamerad")
        return b

    # ── Befehle ───────────────────────────────────────────────────
    def widerstand(self, befehl) -> float:
        """Wie sehr sich alles in ihm gegen diesen Befehl straeubt (0 bis 1)."""
        risiko = K.SEELE["risiko"].get(befehl.art, 0.3)
        z = self.zuege
        disziplin = getattr(self.k.hirn, "merkmale", {}).get("disziplin", 0.5)
        w = (risiko * (0.4 + self.gefuehle["angst"]) * (1.2 - z["mut"])
             + (1.0 - self.vertrauen) * 0.55 + self.gefuehle["wut"] * 0.2
             - z["treue"] * 0.35 - disziplin * 0.3 + 0.18)
        return max(0.0, min(1.0, w))

    def befehl_pruefen(self, befehl, von) -> str:
        """Ein Zugfuehrer bekommt einen Befehl des Stabs: gehorchen, zoegern
        oder verweigern."""
        w = self.widerstand(befehl)
        s = K.SEELE
        if befehl.art != "ruhe" and w >= s["verweigern_ab"]:
            self.denken("NICHT MIT MEINEN LEUTEN.")
            self.sagen("verweigern")
            self.zuletzt = "verweigert (Befehl %s)" % befehl.name
            return "verweigern"
        if befehl.art != "ruhe" and w >= s["zoegern_ab"]:
            self.denken("DAS GEFAELLT MIR NICHT.")
            return "gehorchen"
        return "gehorchen"

    def befehl_bekommen(self, befehl, zug) -> None:
        """Ein Mann hoert vom neuen Befehl seines Zugs."""
        if self.zustand not in ("dabei",) or befehl is self.befehl_zuletzt:
            return
        self.befehl_zuletzt = befehl
        risiko = K.SEELE["risiko"].get(befehl.art, 0.3)
        if risiko > 0.4:
            self.ereignis("riskanter_befehl")
        w = self.widerstand(befehl)
        s = K.SEELE
        if befehl.art == "ruhe":
            return
        if w >= s["verweigern_ab"]:
            self.sagen("verweigern")
            self.denken("DAS IST SELBSTMORD. NICHT MIT MIR.")
            self._abkoppeln("verweigert", self.rnd.uniform(*s["verweigern_dauer"]))
        elif w >= s["zoegern_ab"]:
            self.sagen("zoegern", wichtig=False)
            self.denken("NOCH EINEN MOMENT...")
            self._abkoppeln("zoegert", self.rnd.uniform(*s["zoegern_dauer"]))

    # ── Abseits: nicht beim Trupp ─────────────────────────────────
    def _abkoppeln(self, zustand: str, dauer: float, ziel=None, tempo=None) -> None:
        """Er ist nicht mehr beim Trupp: steht, wo er ist (zoegert,
        verweigert, erstarrt), oder geht (desertiert) - ueber den Gehbefehl
        seines Hirns (`armee_gehe`). Panik macht das Innenleben."""
        k = self.k
        alt = getattr(k.hirn, "trupp", None)
        if self.abseits is None:
            if alt is not None and k in alt.mitglieder:
                alt.mitglieder.remove(k)
                if alt.fuehrer is k:
                    rest = alt.lebende()
                    alt.fuehrer = rest[0] if rest else None
            self.abseits = dict(alt=alt, zug=getattr(alt, "zug", None))
            k.hirn.trupp = None
        ort = pygame.Vector2(k.pos) if ziel is None else pygame.Vector2(ziel)
        k.hirn.armee_gehe = (ort, k.ebene, tempo)
        self.zustand = zustand
        self.zustand_bis = self.armee.g.welt.zeit + dauer

    def _zurueck(self) -> None:
        a = self.abseits
        k = self.k
        k.hirn.armee_gehe = None
        if a is None:
            self.zustand = "dabei"
            return
        ziel = a["alt"]
        if ziel is None or not ziel.lebende():
            zug = a.get("zug")
            kandidaten = [u for u in (zug.trupps if zug is not None else []) if u.lebende()]
            ziel = min(kandidaten, key=lambda u: u.lebende()[0].pos.distance_to(k.pos)) if kandidaten else None
        if ziel is not None:
            ziel.mitglieder.append(k)
            k.hirn.trupp = ziel
        self.abseits = None
        self.zustand = "dabei"
        self.denken("ALSO GUT. WEITER.")

    # ── Der Schritt ───────────────────────────────────────────────
    def schritt(self, dt: float) -> None:
        k = self.k
        if not k.lebt or self.zustand in ("desertiert", "uebergelaufen"):
            return
        s = K.SEELE
        jetzt = self.armee.g.welt.zeit
        # Gefuehle gehen zurueck (die Hoffnung zu 0,5).
        for g, ab in s["abbau"].items():
            ziel = 0.5 if g == "hoffnung" else (0.1 if g == "angst" else 0.0)
            v = self.gefuehle[g]
            self.gefuehle[g] = v - ab * dt if v > ziel else min(ziel, v + ab * dt * 0.5)
        innen = getattr(k.hirn, "innen", None)
        if innen is not None:
            # Was das Innenleben gerade aushaelt, steigt langsam in die Angst
            # (ein Schreck ist noch keine Angst, die bleibt).
            ziel_angst = innen.stress * s["stress_angst"]
            if ziel_angst > self.gefuehle["angst"]:
                self.gefuehle["angst"] += (ziel_angst - self.gefuehle["angst"]) * min(1.0, dt * s["angst_folgt"])
        self.gedanke_rest -= dt
        if self.gedanke_rest <= 0.0:
            self.gedanke_rest = self.rnd.uniform(*s["gedanke_alle"])
            self._innerer_dialog()
        # Zustaende
        if self.zustand in ("zoegert", "verweigert") and jetzt >= self.zustand_bis:
            self._zurueck()
        if self.zustand in ("panik", "erstarrt") and jetzt >= self.zustand_bis:
            self.gefuehle["scham"] = min(1.0, self.gefuehle["scham"] + 0.3)
            self.denken("WAS HABE ICH GETAN...")
            self._zurueck()
        if self.zustand == "dabei":
            self._pruefen(dt)

    def _innerer_dialog(self) -> None:
        """Ein Gedanke zum Gefuehl, das oben ist - und was das Denken mit ihm
        macht: Gruebeln verstaerkt es, eine Gegenstimme daempft es."""
        s = K.SEELE
        thema = self.dominant()
        saetze = s["gedanken"].get(thema) or s["gedanken"]["ruhe"]
        self.denken(self.rnd.choice(saetze))
        z = self.zuege
        if thema in ("angst", "wut", "trauer"):
            self.gefuehle[thema] = min(1.0, self.gefuehle[thema] + s["gruebeln"] * z["neurotik"])
            halt = (z["glaube"] + z["stolz"]) / 2.0
            if self.rnd.random() < halt:
                self.denken(self.rnd.choice(s["gedanken"]["trost"]))
                self.gefuehle[thema] = max(0.0, self.gefuehle[thema] - s["trost"] * (0.5 + halt))
                self.gefuehle["hoffnung"] = min(1.0, self.gefuehle["hoffnung"] + 0.02)
        elif thema == "misstrauen":
            self.vertrauen = max(0.0, self.vertrauen - 0.02 * z["neurotik"])
        elif thema == "hoffnung":
            self.gefuehle["angst"] = max(0.0, self.gefuehle["angst"] - 0.03)

    def _pruefen(self, dt: float) -> None:
        s = K.SEELE
        z = self.zuege
        angst = self.gefuehle["angst"]
        # Echte Panik: rennen oder erstarren.
        jetzt = self.armee.g.welt.zeit
        if angst >= s["panik_angst"] + 0.15 * z["mut"] and jetzt >= self.panik_sperre_bis:
            dauer = self.rnd.uniform(*s["panik_dauer"])
            innen = getattr(self.k.hirn, "innen", None)
            if z["neurotik"] >= s["erstarren"] and self.rnd.random() < z["neurotik"]:
                self.sagen("erstarren")
                self.denken("ICH KANN MICH NICHT BEWEGEN.")
                self._abkoppeln("erstarrt", dauer)
                if innen is not None:
                    innen.schreck_rest = dauer      # er tut nichts, auch nicht schiessen
            else:
                self.sagen("panik")
                self.denken("WEG HIER! EINFACH WEG!")
                self._abkoppeln("panik", dauer)
                if innen is not None:
                    innen.panik_setzen(dauer)
            self.gefuehle["angst"] = max(0.0, angst - 0.35)
            self.panik_sperre_bis = jetzt + dauer + s["panik_sperre"]
            return
        # Desertieren: nicht aus einem Schreck, sondern wenn Angst und
        # Misstrauen eine Weile zusammen zu viel sind (Verzweiflung).
        wert = angst + (1.0 - self.vertrauen) * 0.6 - z["treue"] * 0.4 - s["desertieren_ab"]
        if wert > 0.0:
            self.verzweiflung += wert * s["verzweiflung_tempo"] * dt
        else:
            self.verzweiflung = max(0.0, self.verzweiflung - s["verzweiflung_abbau"] * dt)
        if self.verzweiflung >= 1.0:
            self._desertieren()
            return
        # Verrat.
        groll_fuehrung = self._groll_fuehrung()
        if (self.vertrauen <= s["verrat_vertrauen"] and groll_fuehrung >= s["verrat_groll"]
                and z["treue"] <= s["verrat_treue"]):
            self._ueberlaufen()

    def _groll_fuehrung(self) -> float:
        zug = self._zug()
        f = zug.fuehrer if zug is not None else None
        g = self.beziehungen.get(f.nummer, {}).get("groll", 0.0) if f is not None else 0.0
        return max(g, self.gefuehle["wut"] * (1.0 - self.vertrauen))

    def _weg_von_feinden(self):
        k = self.k
        welt = self.armee.g.welt
        feinde = [w for w in self.armee.g.kaempfer.values()
                  if w.lebt and getattr(w, "team", -1) != k.team and getattr(w, "team", -1) >= 0]
        if feinde:
            m = sum((pygame.Vector2(w.pos) for w in feinde), pygame.Vector2()) / len(feinde)
            weg = k.pos - m
        else:
            weg = pygame.Vector2(1, 0).rotate(self.rnd.uniform(0, 360))
        if weg.length_squared() < 1:
            weg = pygame.Vector2(1, 0)
        for weit in (900.0, 600.0, 350.0, 200.0):
            p = k.pos + weg.normalize() * weit
            if welt.frei(p, 10.0, k.ebene):
                return p
        return pygame.Vector2(k.pos)

    def _desertieren(self) -> None:
        self.sagen("desertieren")
        self.denken("ICH GEH NACH HAUSE ZU {f}.")
        self._abkoppeln("desertiert", 1e9, ziel=self._weg_von_feinden(), tempo=0.6)
        self.zustand = "desertiert"
        self.armee.melden_text("%s DESERTIERT" % self.k.name)

    def _ueberlaufen(self) -> None:
        """Er geht zur anderen Seite - und sagt ihnen, was er weiss."""
        from .trupp import trupps
        k = self.k
        g = self.armee.g
        andere = [t for t in trupps(g) if t.team != k.team and t.team >= 0 and t.lebende()]
        if not andere:
            return
        neu = min(andere, key=lambda t: t.lebende()[0].pos.distance_to(k.pos))
        alt_team = k.team
        self.sagen("verrat")
        self.denken("SOLLEN SIE DOCH SEHEN, WIE ES IST.")
        alt = getattr(k.hirn, "trupp", None)
        if alt is not None and k in alt.mitglieder:
            alt.mitglieder.remove(k)
            if alt.fuehrer is k:
                rest = alt.lebende()
                alt.fuehrer = rest[0] if rest else None
        k.team = neu.team
        k.team_wunsch = neu.team
        fraktion = getattr(g, "_fraktion_fuer", None)
        if fraktion is not None:
            k.fraktion = fraktion(k.nummer, neu.team)
        neu.mitglieder.append(k)
        k.hirn.trupp = neu
        k.hirn.ziel = None
        k.hirn.gesehen = {}
        # Verraten, wo die alten Kameraden stehen.
        jetzt = g.welt.zeit
        for m in self.armee.leute():
            if m is not k and m.team == alt_team:
                neu.lage[m] = [pygame.Vector2(m.pos), m.ebene, jetzt]
        self.abseits = None
        k.hirn.armee_gehe = None
        self.zustand = "uebergelaufen"
        self.armee.melden_text("%s LÄUFT ÜBER UND VERRÄT DIE STELLUNGEN" % k.name)
        for m in self.armee.leute():
            s = getattr(m.hirn, "seele", None)
            if s is not None and m.pos.distance_to(k.pos) < 400:
                s.vertrauen = max(0.0, s.vertrauen - 0.15)
                s.denken("%s IST ÜBERGELAUFEN? DEM HABE ICH VERTRAUT." % k.name)

    # ── Reden in der Ruhe ─────────────────────────────────────────
    def tratschen(self, partner, zug) -> None:
        """Zwei reden: ueber den Fuehrer, ueber zuhause. Die Meinungen ueber
        die Fuehrung gleichen sich an - Misstrauen steckt an."""
        andere = getattr(partner.hirn, "seele", None)
        self.sagen("tratsch", wichtig=False)
        if andere is None:
            return
        anteil = K.SEELE["tratsch_anteil"] * (0.5 + self.beziehung(partner)["zuneigung"])
        mitte = (self.vertrauen + andere.vertrauen) / 2.0
        self.vertrauen += (mitte - self.vertrauen) * anteil
        andere.vertrauen += (mitte - andere.vertrauen) * anteil
        for s_, o_ in ((self, partner), (andere, self.k)):
            b = s_.beziehung(o_)
            b["zuneigung"] = min(1.0, b["zuneigung"] + 0.04)
            b["vertrauen"] = min(1.0, b["vertrauen"] + 0.03)
        andere.gefuehle["angst"] = max(0.0, andere.gefuehle["angst"] - 0.03)
        self.gefuehle["angst"] = max(0.0, self.gefuehle["angst"] - 0.03)

    # ── Anzeige ───────────────────────────────────────────────────
    def zeilen(self) -> list:
        v = self.vorgeschichte
        g = self.gefuehle
        raus = ["SEELE: %s" % self.zustand.upper(),
                "%s, VORHER %s. KÄMPFT FÜR %s. %s." % (v["herkunft"], v["beruf"], v["grund"], v["narbe"]),
                "ZUHAUSE: %s" % v["familie"],
                "ANGST %.2f  WUT %.2f  TRAUER %.2f  SCHAM %.2f  HOFFNUNG %.2f" % (
                    g["angst"], g["wut"], g["trauer"], g["scham"], g["hoffnung"]),
                "VERTRAUEN IN DIE FÜHRUNG %.2f  MUT %.2f  TREUE %.2f  NEUROTIK %.2f" % (
                    self.vertrauen, self.zuege["mut"], self.zuege["treue"], self.zuege["neurotik"])]
        freunde = [(nr, b) for nr, b in self.beziehungen.items() if b["art"] != "kamerad" or b["groll"] > 0.3]
        for nr, b in freunde[:3]:
            k = self.armee.g.kaempfer.get(nr)
            raus.append("%s: %s (VERTRAUEN %.1f, GROLL %.1f)" % (
                b["art"].upper(), k.name if k is not None else "?", b["vertrauen"], b["groll"]))
        if self.rache_ziel is not None:
            raus.append("RACHE AN %s" % getattr(self.rache_ziel, "name", "?"))
        for _z, text in self.gedanken[-3:]:
            raus.append('"%s"' % text)
        return raus


# ══════════════════════════════════════════════════════════════════
# Fuer die Armee
# ══════════════════════════════════════════════════════════════════

def seelen_geben(armee) -> None:
    """Jedem Mann der Armee eine Seele, dazu Freunde und Rivalen im Zug."""
    rnd = armee.rnd
    s = K.SEELE
    for z in armee.alle_zuege():
        leute = z.leute()
        for m in leute:
            m.hirn.seele = Seele(m, armee, rnd)
        for i, a in enumerate(leute):
            for b in leute[i + 1:]:
                x = rnd.random()
                sa, sb = a.hirn.seele, b.hirn.seele
                if x < s["freund_chance"]:
                    for s1, o in ((sa, b), (sb, a)):
                        r = s1.beziehung(o)
                        r.update(art="freund", zuneigung=0.85, vertrauen=0.8)
                    sb.vorgeschichte["herkunft"] = sa.vorgeschichte["herkunft"]   # aus demselben Ort
                elif x < s["freund_chance"] + s["rivale_chance"]:
                    for s1, o in ((sa, b), (sb, a)):
                        r = s1.beziehung(o)
                        r.update(art="rivale", zuneigung=0.15, vertrauen=0.3, groll=0.35)


def seelen_schritt(armee, dt: float) -> None:
    for m in armee.leute():
        s = getattr(m.hirn, "seele", None)
        if s is not None:
            s.schritt(dt)
    # Wer abseits ist (zoegert, Panik, desertiert), zaehlt nicht zu armee.leute():
    for m in list(armee.g.kaempfer.values()):
        s = getattr(getattr(m, "hirn", None), "seele", None)
        if s is not None and s.armee is armee and s.abseits is not None:
            s.schritt(dt)


def tod_verarbeiten(armee, zug, nummer: int) -> None:
    """Einer aus dem Zug ist gefallen: Freunde trauern und wollen Rache,
    alle anderen bekommen Angst - und unter einem riskanten Befehl sinkt das
    Vertrauen in den, der ihn gab."""
    tot = armee.g.kaempfer.get(nummer)
    name = tot.name if tot is not None else "?"
    toeter = getattr(tot, "toeter", None) if tot is not None else None
    b = zug.befehl
    riskant = b is not None and K.SEELE["risiko"].get(b.art, 0.3) >= 0.4
    for m in zug.leute():
        s = getattr(m.hirn, "seele", None)
        if s is None:
            continue
        r = s.beziehungen.get(nummer)
        if r is not None and r["art"] == "freund":
            s.ereignis("freund_tot")
            s.verlorene_freunde.append(name)
            s.denken("NEIN. NICHT {fr}.")
            if toeter is not None and getattr(toeter, "team", -2) != m.team:
                s.rache_ziel = toeter
                s.sagen("rache", wichtig=False)
        else:
            s.ereignis("kamerad_tot", anteil=anteil_von(m, tot))
        if riskant and zug.fuehrer is not None and zug.fuehrer is not m:
            s.vertrauen = max(0.0, s.vertrauen - 0.06)
            fb = s.beziehung(zug.fuehrer)
            fb["groll"] = min(1.0, fb["groll"] + 0.07)


def anteil_von(m, tot) -> float:
    """Ein Kamerad, den er sieht, trifft mehr als einer, von dem er hoert."""
    if tot is None:
        return 0.5
    return 1.0 if m.pos.distance_to(tot.pos) < K.TRUPP["sprech_weite"] else 0.5
