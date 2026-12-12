"""
DUSTFRONT - Armeen (experimentell, seit 0.34.161)
=================================================

Gewuenscht: "die Bots sollen in ganzen Armeen zusammenarbeiten koennen, mit
teils 50-100 Bots, mit einer Kommandostruktur, Funkverkehr und Fallbacks,
wenn Dinge schiefgehen ... clearing eines Bereiches jeder Groesse, idling auf
verschiedene Arten (verschiedene Level an Wachsamkeit und Aktivitaeten),
verteidigen eines Bereiches jeder Groesse, schuetzen eines VIP,
durchqueren eines Gebiets (wie eine Kolonne), klassischer Kampf mit
verschieden vielen Fronten, und auch mehrere davon gleichzeitig."

Aufbau, von oben nach unten - jede Ebene weiss nur, was ihr gemeldet wurde:

* **Armee** (der Stab): ein Kommandeur mit Funk. Er kennt die Befehle der
  Armee und verteilt seine Zuege darauf (`_zuteilen`), nach Rang (K.ARMEE
  prio) und Bedarf. Sein Lagebild kommt nur aus Meldungen (`lagebild`):
  was kein Zug gefunkt hat, weiss er nicht (docs/KI.md 2.8).
* **Zug** (3 Trupps, ein Zugfuehrer mit Funk): fuehrt den Befehl aus, den er
  *bekommen* hat - nicht den, den der Stab gerade im Kopf hat. Er rechnet
  fuer jeden Trupp einen Auftrag (Plaetze, Ziel, Tempo) und meldet.
* **Trupp** (trupp.py): wie bisher - ohne Kontakt bezieht er die Plaetze
  seines Auftrags (`Trupp._plaetze_beziehen`), mit Kontakt kaempft er
  selbst (Front, Wellen, Igel, Bergen).
* **Mann** (bot_goap.GoapHirn): sein eigenes Hirn.

**Befehle** (`Befehl`): RAEUMEN (das Gebiet in Zellen, jede wird betreten
und gesichert), RUHE (Lager mit Wachsamkeit 0 bis 3: Posten, Streife,
schlafen, reden, rauchen ...), VERTEIDIGEN (Abschnitte am Rand, Reserve,
zweite Linie), VIP (ein Ring, der mit ihm geht; bedroht stellt sich die
Wache dazwischen), DURCHQUEREN (Kolonne in versetzter Reihe: Vorhut,
Hauptteil, Nachhut; die Spitze wartet auf Nachzuegler) und KAMPF (eine
Front; mehrere Kampfbefehle sind mehrere Fronten, Reserve und Verstaerkung
nach den Meldungen). Mehrere Befehle gelten gleichzeitig.

**Funk** (`Funknetz`): ein Spruch braucht Zeit, kommt nur an, wenn Sender
und Empfaenger leben und ein Geraet haben (und kein Stoerwagen dazwischen
ist), und wird quittiert. Ohne Quittung: wiederholen, dann an den
Stellvertreter.

**Fallbacks**: faellt der Kommandeur, uebernimmt der beste Zugfuehrer; faellt
ein Zugfuehrer, der beste Truppfuehrer; ein Trupp mit zu wenigen schliesst
sich einem anderen an; ohne Funk vom Stab handelt ein Zug nach seinem
letzten Befehl (Auftragstaktik), ist der erfuellt, sichert er, wo er ist;
schwere Verluste: Abbruch und zurueck zum Stab; eine Verteidigung, die zu
schwach wird, geht auf die zweite Linie; ein Abschnitt unter Druck bekommt
die Reserve.

Im Modus MENSCH hat jeder Mann eine Seele (seele.py): Befehle koennen
verweigert werden, Zugfuehrer werden abgeloest, Leute laufen weg oder
ueber. Im Modus PERFEKT gehorcht jeder, und es gibt keine Gefuehle ausser
dem Innenleben, das jeder GOAP-Bot hat.

Nur der Gastgeber rechnet das (wie alle KI, docs/KI.md 3.2).
"""

from __future__ import annotations

import math
import random

import pygame

from . import config as K


# ══════════════════════════════════════════════════════════════════
# Befehle
# ══════════════════════════════════════════════════════════════════

BEFEHL_NAMEN = dict(raeumen="RÄUMEN", ruhe="RUHE", verteidigen="VERTEIDIGEN", vip="VIP SCHÜTZEN",
                    durchqueren="DURCHQUEREN", kampf="FRONT")


class Befehl:
    """Was die Armee tun soll. `art` siehe oben; dazu, was die Art braucht."""

    _zaehler = 0

    def __init__(self, art: str, ort=None, ebene: int = 0, radius: float = 0.0, stufe: int = 1,
                 vip=None, ziel=None, richtung=None, angreifen: bool = False) -> None:
        Befehl._zaehler += 1
        self.nr = Befehl._zaehler
        self.art = art
        self.ort = pygame.Vector2(ort) if ort is not None else None
        self.ebene = int(ebene)
        self.radius = float(radius)
        self.stufe = int(stufe)              # Ruhe: Wachsamkeit 0 bis 3
        self.vip = vip                       # VIP: wen
        self.ziel = pygame.Vector2(ziel) if ziel is not None else None   # Kolonne, VIP: wohin
        self.richtung = (pygame.Vector2(richtung).normalize()
                         if richtung is not None and pygame.Vector2(richtung).length_squared() > 0
                         else None)          # Kampf: zum Feind
        self.angreifen = bool(angreifen)
        self.fertig = False
        self.grund = ""                      # warum fertig (Anzeige)
        # Raeumen
        self.zellen: list = []               # Mitten der Zellen
        self.sauber: set = set()             # Nummern der sauberen Zellen (wie der Stab es weiss)
        # Kolonne
        self.route: list = []
        self.route_laenge = 0.0
        self.kopf = 0.0                      # wie weit die Spitze auf der Route ist (px)
        self.kolonne: list = []              # Zuege in der Reihenfolge
        self.folge: list | None = None       # ... ihre Namen, fest seit dem Abmarsch (0.34.206)
        self.warten_seit: dict = {}          # Nummer -> seit wann die Spitze auf ihn wartet
        self.nachzuegler: set = set()
        self.steht = 0.0                     # so lange wartet die Spitze schon
        # Kampf
        self.zweite_linie = False

    @property
    def name(self) -> str:
        return BEFEHL_NAMEN.get(self.art, self.art.upper())

    def text(self) -> str:
        if self.art == "ruhe":
            return "%s (%s)" % (self.name, K.ARMEE["wach_namen"][self.stufe])
        if self.art == "raeumen" and self.zellen:
            return "%s %d/%d" % (self.name, len(self.sauber), len(self.zellen))
        return self.name


# ══════════════════════════════════════════════════════════════════
# Funk
# ══════════════════════════════════════════════════════════════════

class Spruch:
    """Ein Funkspruch der Armee. Fuer die Anzeige (testmodus) wie
    trupp.Funkspruch: `zeit` und `text`."""

    def __init__(self, von, an, art: str, text: str, inhalt, ab: float, an_zeit: float) -> None:
        self.von = von            # Kaempfer
        self.an = an              # Zug, Armee oder None (an alle)
        self.art = art
        self.text = text
        self.inhalt = inhalt
        self.ab = ab
        self.zeit = an_zeit       # wann er ankommt (und angezeigt wird)
        self.angekommen = False
        self.verloren = False
        self.quittiert = False
        self.versuche = 0


class Funknetz:
    """Das Netz einer Armee: Sprueche mit Laufzeit, nur zwischen Geraeten."""

    def __init__(self, armee) -> None:
        self.armee = armee
        self.unterwegs: list = []
        self.protokoll: list = []

    def kann_funken(self, k) -> bool:
        g = self.armee.g
        if k is None or not k.lebt or getattr(k, "am_boden", False) or not getattr(k, "funkgeraet", False):
            return False
        gestoert = getattr(g, "funk_gestoert", None)
        return not (gestoert is not None and gestoert(k))

    def senden(self, von, an, art: str, text: str, inhalt=None):
        """Abschicken. None, wenn der Sender nicht funken kann."""
        if not self.kann_funken(von):
            return None
        jetzt = self.armee.g.welt.zeit
        a = K.ARMEE
        dauer = a["funk_laufzeit"] + a["funk_je_zeichen"] * len(text)
        s = Spruch(von, an, art, text, inhalt, jetzt, jetzt + dauer)
        self.unterwegs.append(s)
        # Wer funkt, spricht (Untertitel und Wellen wie beim Trupp).
        hirn = getattr(von, "hirn", None)
        if hirn is not None and hasattr(hirn, "sagen"):
            hirn.sagen(text[:K.BOTS["funk_laenge"]], wichtig=True)
        return s

    def schritt(self) -> None:
        jetzt = self.armee.g.welt.zeit
        for s in list(self.unterwegs):
            if s.zeit > jetzt:
                continue
            self.unterwegs.remove(s)
            # Erst beim Ankommen: lebt der Sender noch (er musste ausreden),
            # und hoert ihn einer mit Geraet?
            empfaenger = self.armee.empfaenger(s.an)
            if not self.kann_funken(s.von) or (s.an is not None and not self.kann_funken(empfaenger)):
                s.verloren = True
            else:
                s.angekommen = True
            self.protokoll.append(s)
            del self.protokoll[:-K.ARMEE["funk_gedaechtnis"]]
            if s.angekommen:
                self.armee.empfangen(s)


# ══════════════════════════════════════════════════════════════════
# Hilfen
# ══════════════════════════════════════════════════════════════════

def _mitte(leute):
    if not leute:
        return None
    return sum((pygame.Vector2(m.pos) for m in leute), pygame.Vector2(0, 0)) / len(leute)


def _frei(welt, p, ebene, radius=10.0, weit=60.0):
    """Ein freier Punkt nahe p (oder p selbst) - in der Karte: dahinter haelt
    frei() den Boden fuer frei (seit 0.34.206; vorher stand eine Armee nahe
    am Rand mit einem Trupp hinter dem Felsrand)."""
    p = pygame.Vector2(p)
    rand = K.TILE + radius
    if welt.in_karte(p, ebene, rand) and welt.frei(p, radius, ebene):
        return p
    for r in (12.0, 24.0, 36.0, 48.0, weit):
        for i in range(12):
            q = p + pygame.Vector2(r, 0).rotate(i * 30)
            if welt.in_karte(q, ebene, rand) and welt.frei(q, radius, ebene):
                return q
    return None


def route_suchen(welt, ebene: int, von, nach) -> list:
    """Ein Weg zu Fuss von `von` nach `nach` auf einer Ebene, als Punkte -
    aus dem Wegfeld (wege.py), dann vereinfacht (gerade Stuecke, die frei
    sind, werden zusammengefasst)."""
    wege = welt.wege
    von, nach = pygame.Vector2(von), pygame.Vector2(nach)
    if wege.gerade_frei(ebene, von, nach, 12.0):
        return [von, nach]
    _s, feld = wege.feld_zu(ebene, nach)
    punkte = [von]
    p = pygame.Vector2(von)
    for _ in range(600):
        q, rest = wege.schritt_ueber(ebene, feld, p)
        if q is None or q.distance_to(p) < 1.0:
            break
        p = pygame.Vector2(q)
        punkte.append(p)
        if p.distance_to(nach) < K.TILE * 1.5:
            break
    punkte.append(nach)
    # Vereinfachen: vom letzten behaltenen Punkt so weit wie gerade frei.
    raus = [punkte[0]]
    i = 0
    while i < len(punkte) - 1:
        j = len(punkte) - 1
        while j > i + 1 and not wege.gerade_frei(ebene, punkte[i], punkte[j], 12.0):
            j -= 1
        raus.append(punkte[j])
        i = j
    return raus


def punkt_auf(route: list, s: float):
    """Der Punkt `s` px weit auf der Route und die Richtung dort."""
    if not route:
        return None, pygame.Vector2(1, 0)
    if s <= 0.0 or len(route) == 1:
        r = (route[1] - route[0]) if len(route) > 1 else pygame.Vector2(1, 0)
        return pygame.Vector2(route[0]) + (r.normalize() * s if r.length_squared() > 0 else pygame.Vector2()), \
            (r.normalize() if r.length_squared() > 0 else pygame.Vector2(1, 0))
    for a, b in zip(route, route[1:]):
        d = a.distance_to(b)
        if s <= d and d > 0:
            r = (b - a) / d
            return a + r * s, r
        s -= d
    a, b = route[-2], route[-1]
    r = (b - a)
    return pygame.Vector2(b), (r.normalize() if r.length_squared() > 0 else pygame.Vector2(1, 0))


def _winkel(v) -> float:
    return math.atan2(v.y, v.x)


def _gewichtet(rnd, liste):
    summe = sum(g for _n, g in liste)
    x = rnd.uniform(0, summe)
    for n, g in liste:
        x -= g
        if x <= 0:
            return n
    return liste[-1][0]


# ══════════════════════════════════════════════════════════════════
# Zug
# ══════════════════════════════════════════════════════════════════

class Zug:
    """Drei Trupps unter einem Zugfuehrer. Fuehrt den Befehl aus, den er
    zuletzt ueber Funk bekommen hat."""

    def __init__(self, armee, name: str, trupps: list, stab: bool = False) -> None:
        self.armee = armee
        self.name = name
        self.trupps = list(trupps)
        self.stab = stab
        self.fuehrer = self.trupps[0].fuehrer if self.trupps else None
        self.befehl = None            # was er ausfuehrt
        self.befehl_seit = 0.0
        self.rolle: dict = {}         # was der Stab ihm darin zugedacht hat
        self.kontakt_zeit = 0.0       # zuletzt Funk vom Stab
        self.gemeldet_zeit = -1e9
        self.start_staerke = sum(len(t.lebende()) for t in self.trupps)
        self.befehl_staerke = self.start_staerke
        self.alarm_bis = -1e9
        self.zellen_plan: dict = {}   # Trupp -> Liste der Zellen (Nummern) in Reihenfolge
        self.zelle_seit: dict = {}    # Trupp -> (Zelle, seit) zum Sichern
        self.reserve = None           # Verteidigung: der Trupp in Reserve
        self.reserve_bei = None       # ... und wohin er geschickt ist
        self.aktivitaet: dict = {}    # Nummer -> (art, bis, partner)
        self.streife_nr = 0
        self.lagerplatz = None
        self.ablehnungen = 0
        self.ereignisse: list = []    # Text fuer die Anzeige
        self._lebend_vorher: set = set()
        self.zuletzt_text = ""

    # ── Wer ───────────────────────────────────────────────────────
    def leute(self) -> list:
        raus = []
        for t in self.trupps:
            raus += t.lebende()
        return raus

    def staerke(self) -> int:
        return len(self.leute())

    def mitte(self):
        return _mitte(self.leute())

    def feinde(self) -> int:
        n = set()
        for t in self.trupps:
            n.update(t.lage.keys())
        return len(n)

    def in_kontakt(self) -> bool:
        return any(t.lage for t in self.trupps)

    def text(self) -> str:
        b = (self.befehl.text() if self.befehl is not None and not self.befehl.fertig
             else "SICHERN")
        return "%s (%d) %s" % (self.name, self.staerke(), b)

    # ── Fuehrung und Fallbacks ────────────────────────────────────
    def _fuehrung_pruefen(self) -> None:
        a = self.armee
        self.trupps = [t for t in self.trupps if t.lebende()]
        # Ein Trupp mit zu wenigen geht im naechsten auf (seit 0.34.161).
        if len(self.trupps) > 1:
            for t in list(self.trupps):
                leute = t.lebende()
                if len(leute) > K.ARMEE["zusammen_ab"] or len(self.trupps) <= 1:
                    continue
                andere = [u for u in self.trupps if u is not t and u.lebende()]
                if not andere:
                    continue
                ziel = min(andere, key=lambda u: u.lebende()[0].pos.distance_to(leute[0].pos))
                for m in leute:
                    t.mitglieder.remove(m)
                    ziel.mitglieder.append(m)
                    m.hirn.trupp = ziel
                self.trupps.remove(t)
                a.melden_text("%s: %s GEHT IN %s AUF" % (self.name, t.name, ziel.name))
        leute = self.leute()
        if not leute:
            return
        if self.fuehrer is None or self.fuehrer not in leute:
            alt = self.fuehrer
            # Der beste Truppfuehrer mit Funk, sonst der mit der meisten Disziplin.
            kandidaten = [t.fuehrer for t in self.trupps if t.fuehrer in leute] or leute
            self.fuehrer = max(kandidaten, key=lambda m: (getattr(m, "funkgeraet", False),
                                                          m.hirn.merkmale.get("disziplin", 0.5)))
            self.fuehrer.funkgeraet = True     # er nimmt das Geraet des Gefallenen
            if alt is not None:
                a.funk.senden(self.fuehrer, a, "nachfolge",
                              "%s: ZUGFÜHRER GEFALLEN, %s ÜBERNIMMT." % (self.name, self.fuehrer.name))
                a.seelen_ereignis(self, "fuehrer_tot")

    def _verluste_pruefen(self) -> None:
        """Wer ist seit dem letzten Mal gefallen? Fuer die Seelen. Nur wer
        wirklich tot ist - wer liegt oder abseits ist (Seele), nicht."""
        hole = self.armee.g.kaempfer.get
        tot = [nr for nr in self._lebend_vorher
               if hole(nr) is None or not hole(nr).lebt]
        jetzt = set()
        for t in self.trupps:
            for m in t.mitglieder:
                if m.lebt and hole(m.nummer) is m:
                    jetzt.add(m.nummer)
        self._lebend_vorher = jetzt
        if tot and self.armee.modus == "mensch":
            for nr in tot:
                self.armee.tod_gemeldet(self, nr)

    # ── Der Schritt ───────────────────────────────────────────────
    def schritt(self, dt: float) -> None:
        a = self.armee
        jetzt = a.g.welt.zeit
        self._fuehrung_pruefen()
        self._verluste_pruefen()
        leute = self.leute()
        if not leute:
            return
        for m in leute:
            # Wachsamkeit und Taetigkeit gelten nur, solange RUHE sie setzt.
            m.hirn.wach_faktor = 1.0
            m.hirn.armee_tut = ""
        b = self.befehl
        if b is not None and b.fertig:
            b = None
        # Ohne Kontakt zum Stab: weiter nach dem letzten Befehl (Auftragstaktik);
        # ohne Befehl sichern, wo man ist.
        if b is None:
            self._sichern(leute)
        else:
            # Schwere Verluste unter diesem Befehl: abbrechen, zurueck zum Stab.
            if (b.art not in ("ruhe",) and self.befehl_staerke > 0
                    and len(leute) < self.befehl_staerke * K.ARMEE["abbruch_ab"] and not self.stab):
                a.funk.senden(self.fuehrer, a, "abbruch",
                              "%s: SCHWERE VERLUSTE, %d MANN. BRECHE AB!" % (self.name, len(leute)))
                self.befehl = None
                a.abgebrochen(self, b)
                self._sichern(leute)
            else:
                getattr(self, "_" + b.art)(b, leute)
        if self.in_kontakt():
            if jetzt > self.alarm_bis:
                f = self.fuehrer
                if f is not None and f.lebt and hasattr(f.hirn, "sagen"):
                    f.hirn.sagen("ALARM! KONTAKT!", wichtig=True)
            self.alarm_bis = jetzt + K.ARMEE["alarm_haelt"]
        self._melden(jetzt)

    def _melden(self, jetzt: float) -> None:
        a = self.armee
        kontakt = self.in_kontakt()
        neu = kontakt != getattr(self, "_kontakt_gemeldet", False)
        if jetzt - self.gemeldet_zeit < K.ARMEE["melden"] and not neu:
            return
        self._kontakt_gemeldet = kontakt
        self.gemeldet_zeit = jetzt
        b = self.befehl
        fort = ""
        if b is not None and b.art == "raeumen":
            fort = ", %d SAUBER" % len(self._sauber_eigen(b))
        text = "%s: %d MANN, %s%s." % (self.name, self.staerke(),
                                       ("KONTAKT, %d FEINDE" % self.feinde()) if kontakt else "RUHIG", fort)
        inhalt = dict(staerke=self.staerke(), feinde=self.feinde(), ort=self.mitte(),
                      befehl=b.nr if b is not None else None,
                      sauber=set(self._sauber_eigen(b)) if b is not None and b.art == "raeumen" else set(),
                      druck=self._druck(), zeit=jetzt)
        a.funk.senden(self.fuehrer, a, "lage", text, inhalt)

    def _druck(self) -> bool:
        n = max(1, self.staerke())
        return self.feinde() >= n * K.ARMEE["front_druck"] or any(
            t.zustand == "rueckzug" for t in self.trupps)

    # ── Auftraege an die Trupps ───────────────────────────────────
    @staticmethod
    def _auftrag(t, art: str, ort, ebene: int, plaetze=None, tempo=None, wichtig=False) -> None:
        alt = t.auftrag
        t.auftrag = dict(art=art, ort=pygame.Vector2(ort) if ort is not None else None, ebene=ebene,
                         wichtig=wichtig, plaetze=plaetze, tempo=tempo, armee=True)
        if alt.get("art") != art:
            t.__dict__.pop("_platz_wahl", None)

    def _sichern(self, leute) -> None:
        """Ohne Befehl: Rundum sichern, wo der Zug steht (Wachsam)."""
        if self.lagerplatz is None:
            self.lagerplatz = self.mitte()
        ebene = leute[0].ebene
        b = Befehl("ruhe", self.lagerplatz, ebene, 110.0 + 18.0 * len(leute), stufe=2)
        b.nr = -1
        self._ruhe(b, leute)

    # ── RUHE ──────────────────────────────────────────────────────
    def _ruhe(self, b, leute) -> None:
        a = self.armee
        jetzt = a.g.welt.zeit
        stufe = 3 if jetzt < self.alarm_bis else b.stufe
        welt = a.g.welt
        r = max(60.0, b.radius)
        n_trupp = len(self.trupps)
        # Jeder Trupp hat ein Lager auf einem Ring um die Mitte (der Zug
        # liegt beieinander, aber nicht auf einem Haufen).
        teil = self.rolle.get("teil", 0)
        teile = max(1, self.rolle.get("teile", 1))
        for i, t in enumerate(self.trupps):
            tl = t.lebende()
            if not tl:
                continue
            w = (teil * n_trupp + i) * 360.0 / max(1, teile * n_trupp) + 17.0
            lager = b.ort + pygame.Vector2(r * 0.45, 0).rotate(w) if teile * n_trupp > 1 else pygame.Vector2(b.ort)
            lager = _frei(welt, lager, b.ebene, 14.0) or pygame.Vector2(b.ort)
            posten_n = min(len(tl), K.ARMEE["posten_je_trupp"][stufe])
            streife = (stufe >= K.ARMEE["streife_ab"] and stufe < 3 and i == self.streife_nr % max(1, n_trupp)
                       and n_trupp > 1 and not self.stab)
            plaetze = []
            if streife:
                # Der Streifentrupp geht aussen herum, Punkt fuer Punkt.
                ziel_w = (jetzt * 6.0 + teil * 90.0) % 360.0
                ziel = _frei(welt, b.ort + pygame.Vector2(r * 1.05, 0).rotate(ziel_w), b.ebene, 12.0)
                ziel = ziel or lager
                for j, m in enumerate(tl):
                    p = ziel - pygame.Vector2(24.0 * j, 0).rotate(ziel_w + 90.0)
                    plaetze.append((p, p + pygame.Vector2(120, 0).rotate(ziel_w)))
                    self._aktiv(m, "streife", b)
                self._auftrag(t, "halten", ziel, b.ebene, plaetze, tempo=0.55)
                continue
            for j, m in enumerate(tl):
                if j < posten_n:
                    # Posten am Rand, nach aussen.
                    winkel = w + (j - (posten_n - 1) / 2.0) * (360.0 / max(1, teile * n_trupp * max(1, posten_n)))
                    if stufe >= 3:
                        winkel = w + (j - (len(tl) - 1) / 2.0) * (360.0 / max(1, teile * n_trupp * len(tl)))
                    p = b.ort + pygame.Vector2(r * K.ARMEE["posten_radius"], 0).rotate(winkel)
                    p = _frei(welt, p, b.ebene, 10.0) or lager
                    aussen = p + (p - b.ort).normalize() * 140.0 if (p - b.ort).length_squared() > 1 else p
                    plaetze.append((p, aussen))
                    self._aktiv(m, "posten", b)
                else:
                    art = self._aktiv(m, None, b, stufe)
                    kreis = K.ARMEE["lager_radius"]
                    sitz = j * 360.0 / max(1, len(tl) - posten_n)
                    p = lager + pygame.Vector2(kreis, 0).rotate(sitz)
                    if art == "umhergehen":
                        p = lager + pygame.Vector2(kreis * 2.2, 0).rotate(sitz + jetzt * 8.0)
                    p = _frei(welt, p, b.ebene, 9.0) or lager
                    if art in ("reden", "karten", "essen", "rauchen"):
                        blick = lager            # zur Mitte, zu den anderen
                    elif art == "umschauen" or art == "waffe_pflegen":
                        blick = p + pygame.Vector2(120, 0).rotate(sitz + 40.0 * math.sin(jetzt * 0.4 + m.nummer))
                    else:
                        blick = p + (p - lager) * 3.0
                    plaetze.append((p, blick))
            self._auftrag(t, "halten", lager, b.ebene, plaetze,
                          tempo=0.5 if stufe < 3 else None, wichtig=stufe >= 3)
            # Gesprochenes in der Runde (ohne Kontakt).
            if stufe < 3 and not t.lage:
                self._plaudern(tl)
        if (stufe >= K.ARMEE["streife_ab"] and int(jetzt) % 40 == 0
                and jetzt - getattr(self, "_streife_wechsel", -1e9) > 20.0):
            self._streife_wechsel = jetzt
            self.streife_nr += 1

    def _aktiv(self, m, fest, b, stufe=None) -> str:
        """Was einer gerade tut (Ruhe). Fest: Posten, Streife. Sonst wechselt
        es von Zeit zu Zeit; danach richtet sich, wie schnell er reagiert."""
        a = self.armee
        jetzt = a.g.welt.zeit
        alt = self.aktivitaet.get(m.nummer)
        if fest is not None:
            art = fest
            self.aktivitaet[m.nummer] = (art, jetzt + 5.0, None)
        elif alt is None or alt[1] <= jetzt or alt[0] in ("posten", "streife"):
            liste = K.ARMEE["aktivitaeten"][stufe if stufe is not None else b.stufe]
            art = _gewichtet(a.rnd, liste)
            self.aktivitaet[m.nummer] = (art, jetzt + a.rnd.uniform(*K.ARMEE["aktivitaet_dauer"]), None)
        else:
            art = alt[0]
        st = stufe if stufe is not None else b.stufe
        faktor = K.ARMEE["wach_faktor"][st] if art not in ("posten", "streife") else min(
            1.0, K.ARMEE["wach_faktor"][st])
        if art == "schlafen":
            faktor = K.ARMEE["schlaf_faktor"]
        m.hirn.wach_faktor = faktor
        m.hirn.armee_tut = art
        return art

    def _plaudern(self, tl) -> None:
        a = self.armee
        if a.rnd.random() > 0.06:
            return
        redner = [m for m in tl if self.aktivitaet.get(m.nummer, ("",))[0] in ("reden", "karten", "rauchen", "essen")]
        if len(redner) < 2:
            return
        m = a.rnd.choice(redner)
        partner = min((x for x in redner if x is not m), key=lambda x: x.pos.distance_to(m.pos))
        seele = getattr(m.hirn, "seele", None)
        if seele is not None:
            seele.tratschen(partner, self)
        elif hasattr(m.hirn, "sagen"):
            m.hirn.sagen(a.rnd.choice(("WIE LANGE NOCH?", "NOCH KAFFEE DA?", "RUHIG HEUTE.",
                                       "HAST DU WAS GEHOERT?", "MEINE FUESSE...")))

    # ── VERTEIDIGEN ──────────────────────────────────────────────
    def _verteidigen(self, b, leute) -> None:
        a = self.armee
        welt = a.g.welt
        r = max(80.0, b.radius)
        zurueck = len(leute) < self.befehl_staerke * K.ARMEE["zurueck_ab"]
        if zurueck and not self.rolle.get("zurueck"):
            self.rolle["zurueck"] = True
            a.funk.senden(self.fuehrer, a, "lage", "%s: ZU SCHWACH, ZURÜCK AUF DIE ZWEITE LINIE!" % self.name)
            if self.fuehrer is not None and hasattr(self.fuehrer.hirn, "sagen"):
                self.fuehrer.hirn.sagen("ZURÜCK! ZWEITE LINIE!", wichtig=True)
        linie = r * (K.ARMEE["innen_anteil"] if self.rolle.get("zurueck") else K.ARMEE["rand_anteil"])
        # Mein Bogen: der Stab teilt den Umfang auf die Zuege (rolle teil/teile).
        teil = self.rolle.get("teil", 0)
        teile = max(1, self.rolle.get("teile", 1))
        bogen = 360.0 / teile
        start = teil * bogen
        reserve = None
        if len(self.trupps) >= K.ARMEE["reserve_ab"]:
            reserve = self.reserve if self.reserve in self.trupps else self.trupps[-1]
        self.reserve = reserve
        vorne = [t for t in self.trupps if t is not reserve]
        for i, t in enumerate(vorne):
            tl = t.lebende()
            w = start + (i + 0.5) * bogen / max(1, len(vorne))
            mitte = b.ort + pygame.Vector2(linie, 0).rotate(w)
            mitte = _frei(welt, mitte, b.ebene, 12.0) or pygame.Vector2(b.ort)
            aussen = (mitte - b.ort)
            aussen = aussen.normalize() if aussen.length_squared() > 1 else pygame.Vector2(1, 0)
            quer = pygame.Vector2(-aussen.y, aussen.x)
            breite = min(K.ARMEE["front_breite"], 2 * math.pi * linie / max(1, len(vorne) * teile))
            plaetze = []
            for j, _m in enumerate(tl):
                p = mitte + quer * ((j - (len(tl) - 1) / 2.0) * breite / max(1, len(tl)))
                p = _frei(welt, p, b.ebene, 10.0) or mitte
                plaetze.append((p, p + aussen * 160.0))
            self._auftrag(t, "halten", mitte, b.ebene, plaetze, wichtig=True)
            t.armee_abschnitt = w
        if reserve is not None:
            tl = reserve.lebende()
            # Die Reserve verstaerkt den Abschnitt unter Druck (wie der Zug ihn kennt).
            druck = [t for t in vorne if t.lage and (t.unterlegen() or t.zustand == "rueckzug")]
            if druck:
                ziel_t = max(druck, key=lambda t: len(t.lage))
                if self.reserve_bei is not ziel_t:
                    self.reserve_bei = ziel_t
                    if self.fuehrer is not None and hasattr(self.fuehrer.hirn, "sagen"):
                        self.fuehrer.hirn.sagen("RESERVE ZU %s!" % ziel_t.name, wichtig=True)
                    a.melden_text("%s: RESERVE VERSTÄRKT %s" % (self.name, ziel_t.name))
                ort = ziel_t.auftrag.get("ort") or b.ort
                innen = pygame.Vector2(b.ort) + (pygame.Vector2(ort) - b.ort) * 0.8
            else:
                self.reserve_bei = None
                innen = pygame.Vector2(b.ort) + pygame.Vector2(r * 0.15, 0).rotate(start + bogen / 2.0)
            innen = _frei(welt, innen, b.ebene, 12.0) or pygame.Vector2(b.ort)
            plaetze = [((_frei(welt, innen + pygame.Vector2(26, 0).rotate(j * 360.0 / max(1, len(tl))),
                               b.ebene, 9.0) or innen), None) for j in range(len(tl))]
            self._auftrag(reserve, "halten", innen, b.ebene, plaetze, wichtig=True)

    # ── VIP ──────────────────────────────────────────────────────
    def _vip(self, b, leute) -> None:
        a = self.armee
        welt = a.g.welt
        vip = b.vip
        if vip is None or not vip.lebt:
            if not b.fertig:
                b.fertig = True
                b.grund = "VIP GEFALLEN"
                a.funk.senden(self.fuehrer, a, "lage", "%s: VIP IST GEFALLEN!" % self.name)
                a.seelen_ereignis(self, "kamerad_tot")
            return
        ort = pygame.Vector2(vip.pos)
        ebene = vip.ebene
        # Bedroht? Der naechste Gegner, den einer der Wache kennt.
        gefahr = None
        for t in self.trupps:
            for w, (o, e, _z) in t.lage.items():
                if e == ebene and pygame.Vector2(o).distance_to(ort) < K.ARMEE["vip_bedroht"] and (
                        gefahr is None or pygame.Vector2(o).distance_to(ort) < gefahr.distance_to(ort)):
                    gefahr = pygame.Vector2(o)
        # Wohin der VIP geht (wenn er ein Bot ist und ein Ziel hat): in kleinen
        # Stuecken, nur wenn die Wache um ihn ist; bedroht weg vom Gegner.
        self._vip_fuehren(b, vip, leute, gefahr)
        vorn = getattr(vip, "_armee_richtung", None) or pygame.Vector2(1, 0)
        if gefahr is not None and (gefahr - ort).length_squared() > 1:
            vorn = (gefahr - ort).normalize()
        trupps = self.trupps
        for i, t in enumerate(trupps):
            tl = t.lebende()
            plaetze = []
            innen = i == 0
            r = K.ARMEE["vip_innen"] if innen else K.ARMEE["vip_aussen"]
            for j, _m in enumerate(tl):
                if innen and gefahr is not None:
                    # Leibwache: zwischen ihn und den Gegner, in einem Bogen.
                    w = (j - (len(tl) - 1) / 2.0) * 34.0
                    p = ort + vorn.rotate(w) * r
                else:
                    anteil = (j + i * 0.5) / max(1, len(tl))
                    w = 360.0 * anteil + (0.0 if innen else 360.0 / max(1, len(trupps)) * i)
                    p = ort + vorn.rotate(w) * r
                p = _frei(welt, p, ebene, 9.0) or ort
                blick = (p + (p - ort).normalize() * 150.0) if (p - ort).length_squared() > 1 else None
                if gefahr is not None:
                    blick = gefahr
                plaetze.append((p, blick))
            self._auftrag(t, "halten", ort, ebene, plaetze, wichtig=True, tempo=None)

    def _vip_fuehren(self, b, vip, leute, gefahr) -> None:
        """Ein VIP, der ein Bot ist, geht zu seinem Ziel - nur wenn die Wache
        um ihn steht (sonst wartet er), bedroht weg vom Gegner. Ueber den
        Gehbefehl seines Hirns (`armee_gehe`, GoapHirn._unterwegs)."""
        a = self.armee
        hirn = getattr(vip, "hirn", None)
        if hirn is None:
            return
        ort = pygame.Vector2(vip.pos)
        if b.ziel is not None and not getattr(b, "_ziel_frei", False):
            b.ziel = _frei(a.g.welt, b.ziel, vip.ebene, 12.0) or b.ziel
            b._ziel_frei = True
        ziel = b.ziel
        if gefahr is not None:
            weg = ort - gefahr
            ziel = ort + (weg.normalize() * 160.0 if weg.length_squared() > 1 else pygame.Vector2())
            ziel = _frei(a.g.welt, ziel, vip.ebene, 12.0) or ort
        if ziel is None:
            hirn.armee_gehe = (ort, vip.ebene, None)
            return
        if ort.distance_to(ziel) < K.ARMEE["vip_am_ziel"] and gefahr is None:
            if b.ziel is not None and not b.fertig:
                b.fertig = True
                b.grund = "VIP AM ZIEL"
                a.funk.senden(self.fuehrer, a, "lage", "%s: VIP IST AM ZIEL." % self.name)
            hirn.armee_gehe = (ort, vip.ebene, None)
            return
        nah = sum(1 for m in leute if m.pos.distance_to(ort) < K.ARMEE["vip_aussen"] * 1.5)
        hin = ziel - ort
        vip._armee_richtung = hin.normalize() if hin.length_squared() > 1 else None
        if nah >= len(leute) * 0.6 or gefahr is not None:
            hirn.armee_gehe = (pygame.Vector2(ziel), vip.ebene, K.ARMEE["vip_tempo"])
        else:
            hirn.armee_gehe = (ort, vip.ebene, None)

    # ── RAEUMEN ──────────────────────────────────────────────────
    def _sauber_eigen(self, b) -> set:
        return self.armee.sauber_bei.setdefault(id(self), {}).setdefault(b.nr, set())

    def _raeumen(self, b, leute) -> None:
        a = self.armee
        jetzt = a.g.welt.zeit
        eigen = self._sauber_eigen(b)
        meine = self.rolle.get("zellen", list(range(len(b.zellen))))
        offen = [z for z in meine if z not in eigen and z not in b.sauber]
        # Was einer im Vorbeigehen gesehen hat, ist sauber (ohne Gegner).
        for t in self.trupps:
            if t.lage:
                continue
            for m in t.lebende():
                for z in offen:
                    if m.pos.distance_to(b.zellen[z]) < K.ARMEE["raeum_nah"] * 0.6:
                        eigen.add(z)
        offen = [z for z in offen if z not in eigen]
        if not offen:
            if not self.rolle.get("fertig_gemeldet"):
                self.rolle["fertig_gemeldet"] = True
                a.funk.senden(self.fuehrer, a, "fertig", "%s: MEIN TEIL IST SAUBER." % self.name,
                              dict(befehl=b.nr, sauber=set(eigen)))
            # Bis der Stab etwas Neues sagt: am Rand des eigenen Teils sichern.
            self._sichern(leute)
            return
        frei_t = [t for t in self.trupps if t.lebende()]
        vergeben = set()
        for t in frei_t:
            tl = t.lebende()
            fuehrer = t.fuehrer if t.fuehrer in tl else tl[0]
            aktuell = self.zelle_seit.get(t)
            if aktuell is not None and (aktuell[0] in eigen or aktuell[0] in vergeben):
                aktuell = None
            if aktuell is None:
                kandidaten = [z for z in offen if z not in vergeben] or offen
                z = min(kandidaten, key=lambda z: fuehrer.pos.distance_to(b.zellen[z]))
                aktuell = (z, None)
            z, seit = aktuell
            vergeben.add(z)
            ziel = b.zellen[z]
            if fuehrer.pos.distance_to(ziel) < K.ARMEE["raeum_nah"] and not t.lage:
                if seit is None:
                    seit = jetzt
                    if hasattr(fuehrer.hirn, "sagen"):
                        fuehrer.hirn.sagen(a.rnd.choice(("SICHERN!", "AUGEN AUF!", "LINKS UND RECHTS!")))
                elif jetzt - seit >= K.ARMEE["raeum_sichern"]:
                    eigen.add(z)
                    if hasattr(fuehrer.hirn, "sagen"):
                        fuehrer.hirn.sagen(a.rnd.choice(("SAUBER!", "HIER NICHTS.", "WEITER!")))
                    seit = None
                    aktuell = None
            elif t.lage:
                seit = None
            self.zelle_seit[t] = (z, seit) if aktuell is not None else None
            # Der Trupp geht hin, als Linie ausgefaechert (Suchen).
            self._auftrag(t, "angriff", ziel, b.ebene, None, tempo=K.ARMEE["raeum_tempo"])

    # ── DURCHQUEREN ──────────────────────────────────────────────
    def _durchqueren(self, b, leute) -> None:
        """Die Plaetze kommen aus der Kolonne der Armee (Armee._kolonne)."""
        plaetze = self.armee.kolonne_plaetze.get(id(self))
        if plaetze is None:
            self._sichern(leute)
            return
        for t in self.trupps:
            p = plaetze.get(t)
            if not p:
                continue
            self._auftrag(t, "halten", p[0][0], b.ebene, p, tempo=K.ARMEE["kolonne_vor"])

    # ── KAMPF ────────────────────────────────────────────────────
    def _kampf(self, b, leute) -> None:
        a = self.armee
        welt = a.g.welt
        richtung = b.richtung or pygame.Vector2(1, 0)
        quer = pygame.Vector2(-richtung.y, richtung.x)
        teil = self.rolle.get("teil", 0)
        teile = max(1, self.rolle.get("teile", 1))
        zurueck = len(leute) < self.befehl_staerke * K.ARMEE["zurueck_ab"]
        if zurueck and not self.rolle.get("zurueck"):
            self.rolle["zurueck"] = True
            a.funk.senden(self.fuehrer, a, "lage", "%s: WEICHE AUF ZWEITE LINIE AUS!" % self.name)
        tiefe = K.ARMEE["front_tiefe"] if self.rolle.get("zurueck") else 0.0
        k = K.ARMEE
        breite = k["front_breite"]
        schritt = breite + k["front_luecke"]
        # Zwei vorn, einer zurueck (seit 0.34.206, gemeldet: "die Einheiten in
        # der Armee bilden immer noch diese dummen Fronten"): bis dahin standen
        # alle Trupps aller Zuege Schulter an Schulter auf einer schnurgeraden
        # Linie, 1300 px lang. Jetzt haelt jeder Zug einen Abschnitt mit zwei
        # Trupps vorn, einer Luecke dazwischen, und der dritte steht dahinter.
        vorne = self.trupps[:2] if len(self.trupps) >= 3 else list(self.trupps)
        hinten = [t for t in self.trupps if t not in vorne]
        vorn_je = self.rolle.get("vorn")
        if vorn_je and len(vorn_je) == teile:
            zug_mitte = (sum(vorn_je[:teil]) + vorn_je[teil] / 2.0 - sum(vorn_je) / 2.0) * schritt
        else:
            zug_mitte = (teil - (teile - 1) / 2.0) * 2 * schritt
        plan = [(t, zug_mitte + (i - (len(vorne) - 1) / 2.0) * schritt, 0.0) for i, t in enumerate(vorne)]
        plan += [(t, zug_mitte + (i - (len(hinten) - 1) / 2.0) * schritt, k["front_zweite"])
                 for i, t in enumerate(hinten)]
        for t, seitlich, zurueck_t in plan:
            tl = t.lebende()
            mitte = b.ort + quer * seitlich - richtung * (tiefe + zurueck_t)
            if b.angreifen and not self.rolle.get("zurueck"):
                ziel = mitte + richtung * 400.0
                ziel = _frei(welt, ziel, b.ebene, 12.0) or mitte
                self._auftrag(t, "angriff", ziel, b.ebene, None)
                continue
            mitte = _frei(welt, mitte, b.ebene, 12.0) or pygame.Vector2(b.ort)
            feind = mitte + richtung * k["front_feind"]
            plaetze = []
            for j, _m in enumerate(tl):
                s = (j - (len(tl) - 1) / 2.0) * breite / max(1, len(tl))
                sx, sy = self._streuung(t.name, j)
                p = (mitte + quer * (s + sx * k["front_streuung"])
                     - richtung * (k["front_staffel"] * (j % 2) + sy * k["front_streuung"]))
                p = self._front_deckung(p, feind, b.ebene)
                p = _frei(welt, p, b.ebene, 10.0) or mitte
                # Die am Rand schauen etwas nach aussen: der Abschnitt sieht mehr.
                blick = richtung.rotate(k["front_faecher"] * s / max(1.0, breite / 2.0))
                plaetze.append((p, p + blick * 180.0))
            self._auftrag(t, "halten", mitte, b.ebene, plaetze, wichtig=True)

    def _streuung(self, name: str, j: int) -> tuple:
        """Eine feste kleine Abweichung je Platz (seit 0.34.206), in [-1, 1]
        quer und in die Tiefe - sie bleibt, solange der Befehl gilt, damit
        keiner hin und her laeuft. Ohne hash() (das streut je Prozess)."""
        merk = self.__dict__.setdefault("_streu_merk", {})
        schl = (name, j)
        if schl not in merk:
            r = random.Random("%s/%s/%d" % (self.name, name, j))
            merk[schl] = (r.uniform(-1.0, 1.0), r.uniform(-1.0, 1.0))
        return merk[schl]

    def _front_deckung(self, p, feind, ebene: int):
        """Ein Platz der Front an die naechste Deckung zum Feind hin (seit
        0.34.206): wer eine Kiste in der Naehe hat, stellt sich dahinter
        statt daneben ins Freie. Gemerkt je Stelle - die Front wird in
        jedem Takt neu gerechnet."""
        from .trupp import an_deckung
        welt = self.armee.g.welt
        merk = self.__dict__.setdefault("_deckung_merk", {})
        schl = (int(p.x) // 8, int(p.y) // 8, int(feind.x) // 32, int(feind.y) // 32, ebene)
        if schl in merk:
            return pygame.Vector2(merk[schl])
        if len(merk) > 400:
            merk.clear()
        hin = feind - p
        nah = K.TRUPP["deckung_nah"]

        def gedeckt(q):
            vor = q + hin.normalize() * nah if hin.length_squared() > 1.0 else q
            return welt.deckung(vor, q, ebene) != "" and welt.deckung(feind, q, ebene) != ""

        raus = pygame.Vector2(p)
        if gedeckt(p):
            raus = an_deckung(welt, p, 9.0, ebene, feind)
        else:
            for r in K.ARMEE["front_deckung"]:
                treffer = None
                for i in range(8):
                    q = p + pygame.Vector2(r, 0).rotate(i * 45.0)
                    if welt.frei(q, 11.0, ebene, True) and gedeckt(q):
                        treffer = an_deckung(welt, q, 9.0, ebene, feind)
                        break
                if treffer is not None:
                    raus = treffer
                    break
        merk[schl] = pygame.Vector2(raus)
        return raus


# ══════════════════════════════════════════════════════════════════
# Armee
# ══════════════════════════════════════════════════════════════════

class Armee:
    """Der Stab: Kommandeur, Zuege, Befehle, Funk."""

    def __init__(self, g, team: int, name: str, modus: str = "perfekt", seed=None) -> None:
        self.g = g
        self.team = team
        self.name = name
        self.modus = modus if modus in K.ARMEE["modi"] else "perfekt"
        self.rnd = random.Random(seed)
        self.kommandeur = None
        self.stab = None              # der Zug des Stabs (Kommandeur und zwei Mann)
        self.zuege: list = []
        self.befehle: list = []
        self.funk = Funknetz(self)
        self.lagebild: dict = {}      # Zugname -> letzte Meldung (dict)
        self.zuteilung: dict = {}     # Zugname -> Befehlsnummer, die der Stab ihm gab
        self.offen: dict = {}         # Zugname -> (Spruch, Befehl, Rolle) ohne Quittung
        self.sauber_bei: dict = {}    # id(Zug) -> {Befehl -> Zellen}
        self.kolonne_plaetze: dict = {}
        self.hq_ort = None
        self.hq_ebene = 0
        self._takt = 0.0
        self.texte: list = []         # (Zeit, Text) fuer die Anzeige
        self.abgeloest = 0

    # ── Wer ───────────────────────────────────────────────────────
    def alle_zuege(self) -> list:
        return ([self.stab] if self.stab is not None else []) + self.zuege

    def leute(self) -> list:
        raus = []
        for z in self.alle_zuege():
            raus += z.leute()
        return raus

    def staerke(self) -> int:
        return len(self.leute())

    def empfaenger(self, an):
        if an is None:
            return None
        if an is self:
            return self.kommandeur
        return getattr(an, "fuehrer", None)

    def melden_text(self, text: str) -> None:
        self.texte.append((self.g.welt.zeit, text))
        del self.texte[:-12]

    # ── Befehle von aussen (Testmodus, spaeter der Spielmodus) ────
    def befehl_geben(self, b: Befehl) -> Befehl:
        welt = self.g.welt
        if b.art == "raeumen":
            self._zellen_rechnen(b)
            if not b.zellen:
                b.fertig = True
                b.grund = "KEIN BODEN"
        if b.art == "durchqueren":
            start = _mitte(self.leute()) or b.ort
            b.route = route_suchen(welt, b.ebene, start, b.ziel or b.ort)
            b.route_laenge = sum(p.distance_to(q) for p, q in zip(b.route, b.route[1:]))
            b.kopf = 0.0
        if b.art == "kampf" and b.richtung is None:
            herkunft = self.hq_ort or (_mitte(self.leute()) or b.ort)
            d = b.ort - herkunft
            b.richtung = d.normalize() if d.length_squared() > 1 else pygame.Vector2(1, 0)
        if b.art == "ruhe":
            # Nur ein Lager zugleich: eine neue Ruhe ersetzt die alte.
            for alt in self.befehle:
                if alt.art == "ruhe" and not alt.fertig:
                    alt.fertig = True
                    alt.grund = "ERSETZT"
        self.befehle.append(b)
        self.melden_text("BEFEHL: %s" % b.text())
        return b

    def befehle_loeschen(self) -> None:
        for b in self.befehle:
            b.fertig = True
            b.grund = "AUFGEHOBEN"
        self.befehle = []

    def _zellen_rechnen(self, b) -> None:
        welt = self.g.welt
        a = K.ARMEE
        c = a["raeum_zelle"]
        n = int(math.ceil(b.radius / c))
        zellen = []
        for ix in range(-n, n + 1):
            for iy in range(-n, n + 1):
                p = b.ort + pygame.Vector2(ix * c, iy * c)
                if p.distance_to(b.ort) > b.radius + c * 0.3:
                    continue
                q = _frei(welt, p, b.ebene, 12.0, weit=c * 0.45)
                if q is not None and welt.wege.gebiet_bei(b.ebene, q) == welt.wege.gebiet_bei(
                        b.ebene, _frei(welt, b.ort, b.ebene, 12.0) or b.ort):
                    zellen.append(q)
        b.zellen = zellen

    # ── Funk empfangen ────────────────────────────────────────────
    def empfangen(self, s: Spruch) -> None:
        if s.an is self:
            # Beim Stab: Meldungen und Quittungen.
            z = next((z for z in self.alle_zuege() if z.fuehrer is s.von), None)
            if s.art == "quittung" and z is not None:
                offen = self.offen.get(z.name)
                if offen is not None and offen[1].nr == s.inhalt:
                    del self.offen[z.name]
            elif s.art == "ablehnung" and z is not None:
                self.offen.pop(z.name, None)
                self.zuteilung.pop(z.name, None)
                z.ablehnungen += 1
                if z.ablehnungen >= 2 and self.kommandeur is not None:
                    self._abloesen(z)
            elif s.art in ("lage", "fertig") and z is not None and isinstance(s.inhalt, dict):
                alt = self.lagebild.get(z.name, {})
                neu = dict(alt)
                neu.update(s.inhalt)
                self.lagebild[z.name] = neu
                b = next((b for b in self.befehle if b.nr == s.inhalt.get("befehl")), None)
                if b is not None and b.art == "raeumen":
                    b.sauber.update(s.inhalt.get("sauber", ()))
            return
        if isinstance(s.an, Zug) and s.art == "befehl":
            z = s.an
            b, rolle = s.inhalt
            z.kontakt_zeit = self.g.welt.zeit
            antwort = "gehorchen"
            seele = getattr(z.fuehrer.hirn, "seele", None) if z.fuehrer is not None else None
            if self.modus == "mensch" and seele is not None:
                antwort = seele.befehl_pruefen(b, self.kommandeur)
            if antwort == "verweigern":
                self.funk.senden(z.fuehrer, self, "ablehnung", "%s: NEGATIV! %s MACHEN WIR NICHT."
                                 % (z.name, b.name), b.nr)
                return
            if z.befehl is not b:
                z.befehl = b
                z.befehl_seit = self.g.welt.zeit
                z.befehl_staerke = z.staerke()
                z.lagerplatz = None
            z.rolle = dict(rolle)
            self.funk.senden(z.fuehrer, self, "quittung", "%s: VERSTANDEN, %s." % (z.name, b.name), b.nr)
            if self.modus == "mensch":
                self.seelen_befehl(z, b)
            return
        if isinstance(s.an, Zug) and s.art == "abgeloest":
            z = s.an
            z.kontakt_zeit = self.g.welt.zeit

    def _abloesen(self, z: Zug) -> None:
        """Zweimal verweigert: der Zugfuehrer wird abgeloest (Modus MENSCH)."""
        leute = [t.fuehrer for t in z.trupps if t.fuehrer is not None and t.fuehrer.lebt
                 and t.fuehrer is not z.fuehrer]
        if not leute:
            return
        alt = z.fuehrer
        neu = max(leute, key=lambda m: m.hirn.merkmale.get("disziplin", 0.5))
        self.funk.senden(self.kommandeur, z, "abgeloest",
                         "%s: %s IST ABGELÖST, %s ÜBERNIMMT!" % (z.name, alt.name, neu.name))
        neu.funkgeraet = True
        z.fuehrer = neu
        z.ablehnungen = 0
        self.abgeloest += 1
        self.zuteilung.pop(z.name, None)
        seele = getattr(alt.hirn, "seele", None)
        if seele is not None:
            seele.ereignis("abgeloest")

    # ── Der Schritt ───────────────────────────────────────────────
    def schritt(self, dt: float) -> None:
        self.funk.schritt()
        self._takt -= dt
        if self._takt > 0.0:
            return
        self._takt = K.ARMEE["takt"]
        jetzt = self.g.welt.zeit
        self.zuege = [z for z in self.zuege if z.staerke() > 0]
        self._kommando_pruefen()
        self.befehle = [b for b in self.befehle if not b.fertig or jetzt - getattr(b, "_fertig_zeit", jetzt) < 5.0]
        for b in self.befehle:
            if b.fertig and not hasattr(b, "_fertig_zeit"):
                b._fertig_zeit = jetzt
            if b.art == "raeumen" and not b.fertig and b.zellen and len(b.sauber) >= len(b.zellen):
                b.fertig = True
                b.grund = "GEBIET SAUBER"
                self.melden_text("%s: GEBIET GERÄUMT" % b.name)
                if self.modus == "mensch":
                    for z in self.alle_zuege():
                        self.seelen_ereignis(z, "sieg")
        self._zuteilen()
        self._kolonne()
        for z in self.alle_zuege():
            z.schritt(K.ARMEE["takt"])
        if self.modus == "mensch":
            from .seele import seelen_schritt
            seelen_schritt(self, K.ARMEE["takt"])

    def _kommando_pruefen(self) -> None:
        """Faellt der Kommandeur, uebernimmt der beste Zugfuehrer mit Funk."""
        k = self.kommandeur
        if k is not None and k.lebt and not getattr(k, "am_boden", False):
            return
        kandidaten = [z.fuehrer for z in self.alle_zuege() if z.fuehrer is not None and z.fuehrer.lebt
                      and not getattr(z.fuehrer, "am_boden", False)]
        if not kandidaten:
            self.kommandeur = None
            return
        neu = max(kandidaten, key=lambda m: (getattr(m, "funkgeraet", False),
                                             m.hirn.merkmale.get("disziplin", 0.5)))
        alt = k
        self.kommandeur = neu
        neu.funkgeraet = True
        if alt is not None:
            self.funk.senden(neu, None, "nachfolge", "AN ALLE: KOMMANDEUR GEFALLEN. %s ÜBERNIMMT DAS KOMMANDO."
                             % neu.name)
            self.melden_text("KOMMANDO AN %s" % neu.name)
            if self.modus == "mensch":
                for z in self.alle_zuege():
                    self.seelen_ereignis(z, "fuehrer_tot")
            # Was der Alte wusste, ist weg - die Zuteilung wird neu gefunkt.
            self.zuteilung = {}
            self.offen = {}

    # ── Zuteilen ──────────────────────────────────────────────────
    def _bedarf(self, b: Befehl) -> int:
        a = K.ARMEE
        if b.art == "vip":
            return 1
        if b.art == "verteidigen":
            return max(1, int(math.ceil(2 * math.pi * max(60.0, b.radius) * a["rand_anteil"]
                                        / a["verteidigen_je_zug"])))
        if b.art == "raeumen":
            return max(1, int(math.ceil(max(1, len(b.zellen) - len(b.sauber)) / float(a["raeum_je_zug"]))))
        if b.art == "kampf":
            return 1
        return 999                    # Kolonne und Ruhe nehmen alle, die uebrig sind

    def _zuteilen(self) -> None:
        """Welcher Zug welchen Befehl bekommt. Wer einen offenen hat, behaelt
        ihn, solange er dort gebraucht wird; die anderen gehen nach Rang an
        die offenen Befehle (die naechsten zuerst). Was uebrig bleibt: an die
        Front mit dem meisten Druck (nach den Meldungen), sonst Reserve beim
        Stab."""
        jetzt = self.g.welt.zeit
        offene = [b for b in self.befehle if not b.fertig]
        offene.sort(key=lambda b: (K.ARMEE["prio"].get(b.art, 9), b.nr))
        zuege = [z for z in self.zuege if z.staerke() > 0]
        wunsch = {}                   # Zugname -> Befehl
        frei = list(zuege)
        anzahl = {b.nr: 0 for b in offene}
        rang = {b.nr: i for i, b in enumerate(offene)}
        # Nach Rang: jeder Befehl behaelt zuerst seine Zuege (so wenig Wechsel
        # wie moeglich), dann nimmt er freie - zuerst die, die nichts oder
        # etwas mit geringerem Rang haben (die gibt er ab: ein VIP geht vor
        # einer Front, eine Verteidigung vor dem Raeumen).
        for b in offene:
            for z in [z for z in frei if self.zuteilung.get(z.name) == b.nr]:
                if anzahl[b.nr] >= self._bedarf(b):
                    break
                wunsch[z.name] = b
                anzahl[b.nr] += 1
                frei.remove(z)
            while anzahl[b.nr] < self._bedarf(b) and frei:
                ziel = b.ort if b.ort is not None else (b.vip.pos if b.vip is not None else None)

                def wahl(z, ziel=ziel):
                    alt = rang.get(self.zuteilung.get(z.name), 999)
                    weg = (z.mitte() or ziel).distance_to(ziel) if ziel is not None else 0.0
                    return (alt < 999 and alt > rang[b.nr], weg)
                # Wer frei ist, zuerst; wer einen geringeren Befehl hat, danach.
                z = min(frei, key=wahl)
                wunsch[z.name] = b
                anzahl[b.nr] += 1
                frei.remove(z)
        # 3. Der Rest: Fronten unter Druck, dann Reserve.
        fronten = [b for b in offene if b.art == "kampf"]
        for z in list(frei):
            if fronten:
                def druck(b):
                    meld = [self.lagebild.get(n, {}) for n, bb in wunsch.items() if bb is b]
                    return sum(m.get("feinde", 0) for m in meld) - sum(m.get("staerke", 0) for m in meld)
                b = max(fronten, key=druck)
                if druck(b) > 0 or not any(x.art in ("ruhe", "durchqueren") for x in offene):
                    wunsch[z.name] = b
                    anzahl[b.nr] += 1
                    frei.remove(z)
                    if self.zuteilung.get(z.name) != b.nr:
                        self.melden_text("RESERVE %s AN %s" % (z.name, b.text()))
        # Rollen: wer an einem Befehl mit mehreren Zuegen welchen Teil hat.
        je = {}
        for z in zuege:
            b = wunsch.get(z.name)
            if b is not None:
                je.setdefault(b.nr, []).append(z)
        rollen = {}
        for nr, liste in je.items():
            b = next(b for b in offene if b.nr == nr)
            if b.ort is not None:
                liste.sort(key=lambda z: _winkel((z.mitte() or b.ort) - b.ort))
            for i, z in enumerate(liste):
                rolle = dict(teil=i, teile=len(liste))
                if b.art == "kampf":
                    # Wie viele Trupps jeder Zug nach vorn stellt (Zug._kampf):
                    # so breit wird sein Abschnitt (seit 0.34.206).
                    rolle["vorn"] = [min(2, len(x.trupps)) for x in liste]
                if b.art == "raeumen":
                    rolle["zellen"] = self._zellen_teil(b, i, len(liste))
                rollen[z.name] = rolle
        # Funken, was neu ist (und wiederholen, was nicht quittiert wurde).
        for z in zuege:
            b = wunsch.get(z.name)
            if b is None:
                if self.zuteilung.get(z.name) is not None:
                    self.zuteilung.pop(z.name, None)
                continue
            rolle = rollen.get(z.name, {})
            alt_nr = self.zuteilung.get(z.name)
            offen = self.offen.get(z.name)
            if alt_nr == b.nr and offen is None:
                continue
            if offen is not None and offen[1] is b:
                if jetzt - offen[0].ab < K.ARMEE["quittung"]:
                    continue
                if offen[0].versuche >= K.ARMEE["versuche"]:
                    # Der Zugfuehrer antwortet nicht: an den Stellvertreter.
                    z.fuehrer = None
                    z._fuehrung_pruefen()
                    self.offen.pop(z.name, None)
                    self.melden_text("%s ANTWORTET NICHT - STELLVERTRETER" % z.name)
                    continue
            versuche = (offen[0].versuche + 1) if offen is not None and offen[1] is b else 0
            text = "%s, %s: %s!" % (z.name, self.name, self._befehl_text(b, rolle))
            s = self.funk.senden(self.kommandeur, z, "befehl", text, (b, rolle))
            if s is None:
                continue                      # kein Kommandeur mit Funk: Auftragstaktik
            s.versuche = versuche
            self.offen[z.name] = (s, b, rolle)
            self.zuteilung[z.name] = b.nr
        # Der Stab: haelt seinen Platz (oder geht mit der Kolonne).
        if self.stab is not None:
            kolonne = next((b for b in offene if b.art == "durchqueren"), None)
            if kolonne is not None:
                self.stab.befehl = kolonne
            elif self.hq_ort is not None:
                if self.stab.befehl is None or self.stab.befehl.fertig or self.stab.befehl.art != "ruhe" \
                        or self.stab.befehl.ort.distance_to(self.hq_ort) > 1:
                    hq = Befehl("ruhe", self.hq_ort, self.hq_ebene, 60.0, stufe=2)
                    hq.nr = -2
                    self.stab.befehl = hq

    def _zellen_teil(self, b: Befehl, i: int, n: int) -> list:
        """Die Zellen eines Zugs: ein Tortenstueck des Gebiets."""
        offen = [z for z in range(len(b.zellen)) if z not in b.sauber]
        offen.sort(key=lambda z: math.atan2(b.zellen[z].y - b.ort.y, b.zellen[z].x - b.ort.x))
        if n <= 1:
            return offen
        je = int(math.ceil(len(offen) / float(n)))
        return offen[i * je:(i + 1) * je]

    @staticmethod
    def _befehl_text(b: Befehl, rolle: dict) -> str:
        if b.art == "ruhe":
            return "RUHE, %s" % K.ARMEE["wach_namen"][b.stufe]
        if b.art == "raeumen":
            return "RÄUMEN, %d ZELLEN" % len(rolle.get("zellen", ()))
        if b.art == "kampf":
            return "ANGRIFF AN DER FRONT" if b.angreifen else "FRONT HALTEN"
        if b.art == "durchqueren":
            return "KOLONNE, ABMARSCH"
        if b.art == "vip":
            return "VIP SCHÜTZEN"
        return "VERTEIDIGEN"

    def abgebrochen(self, z: Zug, b: Befehl) -> None:
        self.zuteilung.pop(z.name, None)
        self.melden_text("%s BRICHT %s AB" % (z.name, b.name))
        z.lagerplatz = pygame.Vector2(self.hq_ort) if self.hq_ort is not None else None

    # ── Kolonne ──────────────────────────────────────────────────
    def _kolonne(self) -> None:
        """Die Kolonne: die Spitze geht die Route entlang, jeder Trupp hat
        seinen Abschnitt dahinter, versetzte Reihe. Die Spitze wartet, wenn
        einer zu weit von seinem Platz ist, und haelt bei Kontakt."""
        self.kolonne_plaetze = {}
        b = next((b for b in self.befehle if b.art == "durchqueren" and not b.fertig), None)
        if b is None or not b.route:
            return
        a = K.ARMEE
        teilnehmer = [z for z in self.alle_zuege() if z.befehl is b and z.staerke() > 0]
        if not teilnehmer:
            return
        # Reihenfolge: wer naeher am Anfang ist, geht vorn (Vorhut), der Stab in
        # der Mitte. Sie steht fest, sobald die Kolonne abmarschiert (seit
        # 0.34.206): vorher wurde sie jeden Takt neu nach dem Abstand zum
        # Anfang sortiert - zwei Zuege, die fast gleich weit waren, tauschten
        # staendig die Plaetze, ihre Leute liefen die Route hin und her und
        # verkeilten sich in Engstellen (gemessen: 65 Wechsel in 70 s, jeder
        # lief fast doppelt so weit wie die Spitze). Wer neu dazukommt,
        # reiht sich hinten ein.
        start = b.route[0]
        nach_name = {z.name: z for z in teilnehmer}
        if b.folge is None:
            zuege = [z for z in teilnehmer if not z.stab]
            zuege.sort(key=lambda z: (z.mitte() or start).distance_to(start))
            if self.stab in teilnehmer:
                zuege.insert(len(zuege) // 2, self.stab)
        else:
            zuege = [nach_name[n] for n in b.folge if n in nach_name]
            dazu = [z for z in teilnehmer if z.name not in b.folge]
            dazu.sort(key=lambda z: (z.mitte() or start).distance_to(start))
            zuege += dazu
        b.folge = [z.name for z in zuege]
        b.kolonne = zuege
        abstand = 0.0
        alle_da = True
        kontakt = False
        for z in zuege:
            plaetze_z = {}
            for t in z.trupps:
                tl = t.lebende()
                if not tl:
                    continue
                plaetze = []
                wartet = b.kopf - abstand - a["kolonne_abstand"] * len(tl) < 0.0
                for j, m in enumerate(tl):
                    s = b.kopf - abstand
                    p, r = punkt_auf(b.route, max(0.0, s))
                    quer = pygame.Vector2(-r.y, r.x)
                    seite = 1 if j % 2 == 0 else -1
                    if wartet:
                        # Noch nicht dran: der Trupp wartet in seinem
                        # Bereitstellungsraum, wo er steht, und reiht sich ein,
                        # wenn sein Platz auf der Route frei wird. Alle am
                        # Anfang der Route hiess: ein Knaeuel, durch das auch
                        # die Vorhut nicht mehr kam.
                        p = pygame.Vector2(m.pos)
                    else:
                        p = p + quer * (seite * a["kolonne_versatz"])
                        p = _frei(self.g.welt, p, b.ebene, 9.0) or p
                    plaetze.append((p, p + quer * seite * 140.0 + r * 60.0))
                    abstand += a["kolonne_abstand"]
                jetzt = self.g.welt.zeit
                for m in tl:
                    # Jeder an seinem Platz (wie ihn der Trupp vergeben hat).
                    # Wer zu lange nicht hinkommt, wird zurueckgelassen.
                    q = t.stellung(m)
                    if q is not None and m.pos.distance_to(q) > a["kolonne_warten"]:
                        seit = b.warten_seit.setdefault(m.nummer, jetzt)
                        if jetzt - seit < a["nachzuegler"]:
                            alle_da = False
                        elif m.nummer not in b.nachzuegler:
                            b.nachzuegler.add(m.nummer)
                            self.melden_text("KOLONNE: %s BLEIBT ZURÜCK" % m.name)
                    else:
                        b.warten_seit.pop(m.nummer, None)
                        b.nachzuegler.discard(m.nummer)
                abstand += a["kolonne_trupp"]
                if t.lage:
                    kontakt = True
                plaetze_z[t] = plaetze
            self.kolonne_plaetze[id(z)] = plaetze_z
        if kontakt:
            if not getattr(b, "_halt_gemeldet", False):
                b._halt_gemeldet = True
                self.melden_text("KOLONNE HÄLT: KONTAKT")
            return
        b._halt_gemeldet = False
        if alle_da or b.kopf <= abstand * 0.3:
            b.kopf += a["kolonne_tempo"] * a["takt"]
            b.steht = 0.0
        else:
            # Wartet die Spitze schon zu lange (immer wieder ein anderer),
            # geht sie langsam weiter - die Hinteren holen auf.
            b.steht += a["takt"]
            if b.steht >= a["nachzuegler"]:
                b.kopf += a["kolonne_tempo"] * a["takt"] * 0.5
        if b.kopf >= b.route_laenge:
            # Die Spitze ist am Ziel: die Kolonne haelt, jeder Zug sichert, wo
            # er steht (Zug._sichern) - nicht alle auf den Endpunkt.
            b.kopf = b.route_laenge
            for z in zuege:
                z.lagerplatz = z.mitte()
            if not b.fertig:
                b.fertig = True
                b.grund = "AM ZIEL"
                self.melden_text("KOLONNE AM ZIEL")
                if self.kommandeur is not None:
                    self.funk.senden(self.kommandeur, None, "lage", "AN ALLE: WIR SIND DURCH. SICHERN!")
        b.kopf = min(b.kopf, b.route_laenge + abstand)

    # ── Seelen (Modus MENSCH) ─────────────────────────────────────
    def seelen_ereignis(self, z: Zug, art: str, wer=None) -> None:
        if self.modus != "mensch":
            return
        for m in z.leute():
            s = getattr(m.hirn, "seele", None)
            if s is not None:
                s.ereignis(art, wer)

    def seelen_befehl(self, z: Zug, b: Befehl) -> None:
        for m in z.leute():
            s = getattr(m.hirn, "seele", None)
            if s is not None and m is not z.fuehrer:
                s.befehl_bekommen(b, z)

    def tod_gemeldet(self, z: Zug, nummer: int) -> None:
        from .seele import tod_verarbeiten
        tod_verarbeiten(self, z, nummer)


# ══════════════════════════════════════════════════════════════════
# Fuer das Gefecht
# ══════════════════════════════════════════════════════════════════

def armeen(g) -> list:
    return g.__dict__.setdefault("_armeen", [])


def armeen_fuehren(g, dt: float) -> None:
    """Beim Gastgeber, einmal je Schritt (nach den Trupps)."""
    for a in list(armeen(g)):
        if not a.leute():
            armeen(g).remove(a)
            continue
        a.schritt(dt)


def armee_bauen(g, pos, ebene: int, groesse: int, team: int, modus: str = "perfekt",
                trupp_groesse: int = 5, trupp_setzen=None, rnd=None):
    """Eine Armee aus Trupps (Testmodus: trupp_setzen ist Testmodus.trupp_setzen).
    Der Stab steht in der Mitte, die Zuege ringsum."""
    rnd = rnd or random.Random()
    liste = armeen(g)
    vergeben = {a.name for a in liste}
    name = next((n for n in K.ARMEE["armee_namen"] if n not in vergeben), "ARMEE %d" % (len(liste) + 1))
    a = Armee(g, team, name, modus, seed=rnd.random())
    a.hq_ort = pygame.Vector2(pos)
    a.hq_ebene = ebene
    stab_n = K.ARMEE["stab"]
    rest = max(trupp_groesse, groesse - stab_n)
    n_trupps = max(1, int(round(rest / float(trupp_groesse))))
    stab_t = trupp_setzen(pos, ebene, {"groesse": stab_n, "team": team, "fuehrer": "funk",
                                       "mischung": "zufall", "leben": 1.0})
    stab_t.name = "STAB"
    a.kommandeur = stab_t.fuehrer
    a.stab = Zug(a, "STAB", [stab_t], stab=True)
    je = K.ARMEE["trupps_je_zug"]
    n_zuege = int(math.ceil(n_trupps / float(je)))
    zug_namen = K.ARMEE["zug_namen"]
    nr_t = 0
    for zi in range(n_zuege):
        w = zi * 360.0 / max(1, n_zuege)
        zentrum = pygame.Vector2(pos) + pygame.Vector2(150.0 + 20.0 * n_zuege, 0).rotate(w)
        zentrum = _frei(g.welt, zentrum, ebene, 14.0, weit=120.0) or pygame.Vector2(pos)
        trupps_z = []
        for ti in range(je):
            if nr_t >= n_trupps:
                break
            ort = zentrum + pygame.Vector2(70.0, 0).rotate(w + (ti - 1) * 70.0)
            ort = _frei(g.welt, ort, ebene, 14.0, weit=90.0) or zentrum
            t = trupp_setzen(ort, ebene, {"groesse": trupp_groesse, "team": team, "fuehrer": "funk",
                                          "mischung": "gemischt", "leben": 1.0})
            t.name = "%s-%d" % (zug_namen[zi % len(zug_namen)], ti + 1)
            trupps_z.append(t)
            nr_t += 1
        if trupps_z:
            z = Zug(a, zug_namen[zi % len(zug_namen)], trupps_z)
            a.zuege.append(z)
    for z in a.alle_zuege():
        z._lebend_vorher = {m.nummer for m in z.leute()}
        z.kontakt_zeit = g.welt.zeit
        for t in z.trupps:
            t.armee = a
            t.zug = z
    if a.modus == "mensch":
        from .seele import seelen_geben
        seelen_geben(a)
    liste.append(a)
    return a
