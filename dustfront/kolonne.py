"""
DUSTFRONT - Die Kolonne: Formation und Fuehrung (seit 0.34.195, UEBERFALL)
========================================================================

Gewuenscht: *"eine Kolonne ... die mit vielen Bots und Fahrzeugen (alle sollen
vertreten sein und laufende Bots) sich in einer Formation bewegt ... Die
Bot-KI soll extrem gut auf alle moeglichen Taktiken, auch auf absurde
reagieren, und die Bots duerfen in der Formation auch gerne mehrere Trupps
haben, und bestimmte Rollen untereinander aufgeteilt. Sie sollen z.B. die
Formation auch fliessend anpassen, aber dabei die Hauptziele im Hinterkopf
behalten."*

Eine `Kolonne` ist, was die Fuehrung weiss und befiehlt. Wie bei den Trupps
(trupp.py) entscheidet sie nicht, wie einer schiesst oder Deckung sucht - das
tut sein eigenes Gehirn. Sie sagt jedem **Glied** (ein Fahrzeug mit Fahrer
oder ein Trupp zu Fuss), wo sein Platz ist.

* **Die Reihe**: von vorn nach hinten nach `K.KOLONNE["aufstellung"]`, jedes
  Glied mit Rolle (Spitze, Vorhut, Geleit, Ziel, Flanke, Flak, Reserve,
  Schwer, Nachhut, Luft). Sein Platz ist ein Abstand hinter dem **Kopf** auf
  der Route und eine Seite quer dazu. Seit 0.34.205 fahren Wagen auch in
  **Reihen nebeneinander**: jeder Zielwagen in der Mitte, links und rechts
  ein Begleiter. In einer Spur (Breite 0, SPUR HALTEN) faedeln sie sich
  hintereinander ein (`einzeln`), fliessend dazwischen.
* **Fliessend**: Dehnung (Abstaende), Breite (Seiten) und Schirm (wohin die
  Begleiter ruecken) gleiten zu ihrem Soll - nichts springt. Ein Zielwagen,
  der viel abbekommen hat, rueckt in die Mitte der Reihe.
* **Das Lagebild**: was die Leute sehen und von wem sie getroffen werden,
  Einschlaege ohne Schuetzen (Artillerie, Sprengfallen), Flieger, Schuetzen
  auf Distanz, Sperren auf der Strasse, gekaperte Wagen.
* **Die Form** (mit Haltezeit, ausser im Notfall): MARSCH, KONTAKT (der
  Schirm zur Seite des Feindes, weiterziehen - oder halten, wenn er vorn
  steht), IGEL (von mehreren Seiten: die Ziele in die Mitte, alle im Ring),
  SPERRE (Umweg, wenn es einen gibt, sonst raeumen die Pioniere),
  AUFGELOCKERT (Artillerie oder Flieger: weit auseinander und schneller),
  MINEN (Sprengfalle vorn: langsam und alle in einer Spur), VERFOLGUNG (ein
  Zielwagen gekapert), DURCHBRUCH (zu wenig uebrig: Vollgas zum Depot).
* **Auftraege** neben der Form: Gegenstoss der Reserve, Jagd auf einen
  Schuetzen auf Distanz, Ersatzfahrer fuer einen Wagen ohne Fahrer. Jeder an
  einer **Leine** (`leine`, `leine_zeit`): das Hauptziel sind die Zielwagen.
* **Der Kolonnenfuehrer** faehrt den Stabsfunk. Faellt er, ist die Kolonne
  `fuehrer_pause` Sekunden fuehrungslos (keine neue Lage), dann uebernimmt
  der Naechste.

Gerechnet wird nur beim Gastgeber (UeberfallTeil.ueberfall_schritt). Was
Fahrzeuge daraus machen, steht in bots.py (`_kolonne_fahren`), was die Trupps
tun, in trupp.py (Auftrag "halten" mit Plaetzen, "angriff", "igel").
"""

from __future__ import annotations

import bisect
import math
import random

import pygame

from . import config as K

KO = K.KOLONNE

# Explosionen, die nur Bild sind (Mauerbruch, Naegel, Treffer am Heli ...):
# daraus liest die Kolonne nichts (bei "bruch" ist der Radius sogar ein Code).
NUR_BILD = frozenset(("bruch", "nagel", "heli_treffer", "rauch", "blend", "funke", "emp", "boden"))

# Formen, wie sie angezeigt werden.
FORMEN = {
    "aufmarsch": "AUFMARSCH", "marsch": "MARSCH", "kontakt": "KONTAKT", "halt": "HALT - FEIND VORAUS",
    "igel": "IGEL", "sperre": "SPERRE", "umweg": "UMWEG", "raeumen": "SPERRE RÄUMEN",
    "aufgelockert": "AUFGELOCKERT", "minen": "SPUR HALTEN", "verfolgung": "VERFOLGUNG",
    "durchbruch": "DURCHBRUCH", "depot": "IM DEPOT",
}
# Rollen, die bei Kontakt zur bedrohten Seite ruecken (Schirm).
SCHIRM_ROLLEN = ("geleit", "schwer", "flanke", "vorhut", "flak")
# Fahrzeuge, die einen Gegenstoss gegen Fahrzeuge und Mechs fahren duerfen.
STOSS_ROLLEN = ("schwer", "vorhut", "nachhut")
LUFT_ARTEN = ("kampfheli", "tragschrauber")


class Strecke:
    """Eine Route aus Punkten mit gemerkten Laengen: Punkt bei `s`,
    Richtung dort und die Projektion eines Ortes darauf."""

    def __init__(self, punkte) -> None:
        self.p = [pygame.Vector2(q) for q in punkte]
        if len(self.p) < 2:
            self.p = self.p + [self.p[0] + pygame.Vector2(1, 0)] if self.p else \
                [pygame.Vector2(0, 0), pygame.Vector2(1, 0)]
        self.kum = [0.0]
        for a, b in zip(self.p, self.p[1:]):
            self.kum.append(self.kum[-1] + a.distance_to(b))
        self.laenge = self.kum[-1]

    def _roh(self, s: float) -> pygame.Vector2:
        s = max(0.0, min(self.laenge, s))
        i = max(0, min(len(self.p) - 2, bisect.bisect_right(self.kum, s) - 1))
        seg = max(1e-6, self.kum[i + 1] - self.kum[i])
        return self.p[i].lerp(self.p[i + 1], max(0.0, min(1.0, (s - self.kum[i]) / seg)))

    def punkt(self, s: float):
        """(Ort, Richtung) bei `s`. Die Richtung ueber 40 px geglaettet: an
        einem Knick sprang sonst jeder Seitenplatz um."""
        p = self._roh(s)
        r = self._roh(s + 40.0) - self._roh(s - 40.0)
        if r.length_squared() < 1e-6:
            r = self.p[-1] - self.p[-2]
        return p, (r.normalize() if r.length_squared() > 1e-6 else pygame.Vector2(1, 0))

    def projektion(self, pos, hinweis: float = -1.0, fenster: int = 0):
        """(s, Abstand) des naechsten Punktes der Route zu `pos`. Mit
        `hinweis` und `fenster` nur die Stuecke um dort (schneller)."""
        n = len(self.p) - 1
        if hinweis >= 0.0 and fenster > 0:
            i0 = max(0, bisect.bisect_right(self.kum, hinweis) - 1 - fenster)
            i1 = min(n, i0 + 2 * fenster + 1)
        else:
            i0, i1 = 0, n
        bestes, bester_s = 1e18, 0.0
        px, py = pos.x, pos.y
        for i in range(i0, i1):
            a, b = self.p[i], self.p[i + 1]
            dx, dy = b.x - a.x, b.y - a.y
            l2 = dx * dx + dy * dy
            t = 0.0 if l2 <= 1e-9 else max(0.0, min(1.0, ((px - a.x) * dx + (py - a.y) * dy) / l2))
            qx, qy = a.x + dx * t, a.y + dy * t
            d2 = (px - qx) ** 2 + (py - qy) ** 2
            if d2 < bestes:
                bestes, bester_s = d2, self.kum[i] + t * math.sqrt(l2)
        return bester_s, math.sqrt(bestes)


class Glied:
    """Ein Teil der Kolonne: ein Fahrzeug (mit Fahrer) oder ein Trupp."""

    def __init__(self, kolonne, nr: int, rolle: str, art: str) -> None:
        self.kolonne = kolonne
        self.team = kolonne.team
        self.nr = nr
        self.rolle = rolle
        self.art = art
        self.fahrzeug = None
        self.trupp = None
        self.ziel_name = ""           # ein Zielfahrzeug: sein Name (MUNITIONSTROSS ...)
        self.versatz = 0.0            # so weit hinter dem Kopf (px auf der Route, bei Dehnung 1)
        self.seite = 0.0              # quer zur Strasse (px, + rechts in Fahrtrichtung)
        self.einzeln = 0.0            # ... und hinter dem Kopf, wenn alle in einer Spur fahren
        self.reihe = -1               # Nummer der Reihe nebeneinander (-1: allein)
        self.platz = None             # wo er jetzt sein soll
        self.blick = None             # wohin er dort schauen soll
        self.s_platz = 0.0            # sein Platz auf der Route
        self.s = 0.0                  # wo er steht (Projektion auf die Route)
        self.quer_ab = 0.0            # so weit neben der Route
        self.auftrag = "marsch"       # marsch, igel, stoss, jagd, raeumen, verfolgung, depot, halten
        self.auftrag_ort = None
        self.auftrag_seit = 0.0
        self.durch = False            # ein Zielwagen im Depot
        self.in_mitte = False         # angeschlagen und schon in die Mitte gerueckt
        self.warten_seit = None       # seit wann die Spitze auf ihn wartet
        self.zurueck = False          # zu lange nicht gekommen: die Kolonne wartet nicht mehr

    # ── Wer und wo ────────────────────────────────────────────────
    @property
    def ist_fahrzeug(self) -> bool:
        return self.fahrzeug is not None

    @property
    def ist_ziel(self) -> bool:
        return bool(self.ziel_name)

    def lebt(self) -> bool:
        if self.fahrzeug is not None:
            return not self.fahrzeug.kaputt and self.fahrzeug.lebt
        return self.trupp is not None and bool(self.trupp.lebende())

    def leute(self) -> list:
        """Die lebenden Kaempfer des Glieds (Fahrer oder Trupp)."""
        if self.fahrzeug is not None:
            f = self.fahrzeug.fahrer
            return [f] if f is not None and f.lebt else []
        return self.trupp.lebende() if self.trupp is not None else []

    def ort(self):
        if self.fahrzeug is not None:
            return pygame.Vector2(self.fahrzeug.pos)
        leute = self.leute()
        if not leute:
            return None
        return sum((pygame.Vector2(m.pos) for m in leute), pygame.Vector2(0, 0)) / len(leute)

    def fahrer_feind(self) -> bool:
        """Sitzt ein Gegner am Steuer (gekapert)?"""
        b = self.fahrzeug
        f = b.fahrer if b is not None else None
        return f is not None and f.lebt and getattr(f, "team", -1) != self.team

    def ohne_fahrer(self) -> bool:
        b = self.fahrzeug
        return b is not None and not b.kaputt and (b.fahrer is None or not b.fahrer.lebt)

    def staerke(self) -> float:
        """Was das Glied im Kampf wiegt (wie die Gegner, K.KOLONNE gewicht)."""
        if not self.lebt():
            return 0.0
        g = KO["gewicht"]
        if self.fahrzeug is not None:
            if self.fahrzeug.art in K.MECH_ARTEN:
                return g["mech"]
            if self.fahrzeug.art in LUFT_ARTEN:
                return g["luft"]
            return g["fahrzeug"]
        return g["fuss"] * len(self.leute())

    def name(self) -> str:
        if self.ziel_name:
            return self.ziel_name
        if self.trupp is not None:
            return self.trupp.name
        b = self.fahrzeug
        return b.werte.get("name", b.art.upper()) if b is not None else self.art.upper()


class Kolonne:
    """Fuehrung und Formation. Siehe oben."""

    def __init__(self, g, team: int, strasse, umwege=(), depot=None, rnd=None) -> None:
        self.g = g
        self.team = team
        self.rnd = rnd or random.Random(7)
        self.strasse = Strecke(strasse)
        self.umwege = [Strecke(u) for u in umwege if len(u) >= 2]
        self.weg = self.strasse
        self.weg_name = "HEERSTRASSE"
        self.umweg_genommen = set()   # Nummern der Umwege, die schon gefahren werden
        self.depot = depot            # pygame.Rect in Pixeln oder None
        self.glieder: list = []
        self.kopf = 0.0
        self.tempo = 0.0
        self.tempo_soll = 0.0
        self.dehnung = 1.0
        self.breite = 1.0
        self.schirm = pygame.Vector2(0, 0)   # quer zur Strasse: wohin die Begleiter ruecken (-1..1)
        self.form = "aufmarsch"
        self.form_seit = 0.0
        self.form_grund = ""
        self.lage: dict = {}          # Wesen -> dict(ort, zeit, art, gewicht)
        self.einschlaege: list = []   # [Ort, Zeit, Art] - "fern", "luft", "falle"
        self.minen_bis = -1e9
        self.feuer_bis = -1e9
        self.letzter_treffer = -1e9   # wann zuletzt einer der Kolonne getroffen wurde
        self.vorbei_seit = None       # seit wann sie am schwachen Feind vorn vorbeifaehrt
        self.fern_treffer: dict = {}  # Schuetze -> [Zeiten]
        self.jagd = None              # dict(wer, glied, seit)
        self.stoss = None             # dict(ort, glieder, seit)
        self.sperre = None            # dict(s, ort, seit, art)
        self.raeumen = None           # dict(ort, rest, glied)
        self.igel = None              # dict(mitte, plaetze, seit)
        self.verfolgung = None        # Glied, das gekapert ist
        self.enterer = None           # das Glied, dessen Trupp den gekaperten Wagen entert
        self.fuehrer = None           # der Kolonnenfuehrer (Kaempfer)
        self.fuehrer_pause_bis = -1e9
        self.funk: list = []          # [(Zeit, Text)] - fuer die INFO-Ansicht
        self.staerke_start = 1.0
        self._takt = 0.0
        self._treffer_merk: dict = {} # Nummer -> zuletzt_zeit, die schon gezaehlt ist
        self.bedrohung_mitte = None   # wo der Feind im Schnitt steht (fuer die Anzeige)
        self.angekuendigt = ""        # was zuletzt laut gesagt wurde
        self.laenge_reihe = 1.0       # so lang ist die Reihe bei Dehnung 1 (aufstellen)
        self.laenge_einzeln = 1.0     # ... und in einer Spur hintereinander
        self.sperre_versuche: dict = {}   # Stelle (s, gerundet) -> wie oft dort schon geraeumt wurde

    # ══════════════════════════════════════════════════════════════
    # Aufstellen
    # ══════════════════════════════════════════════════════════════
    def aufstellen(self, aufstellung=None, trupp_groesse: int = 0, ziele=None) -> None:
        """Alle Glieder mit Fahrern und Trupps anlegen, an ihren Plaetzen am
        Anfang der Route. `ziele`: {Art: Name} der Zielfahrzeuge."""
        aufstellung = aufstellung or KO["aufstellung"]
        ziele = dict(ziele or {})
        trupp_groesse = int(trupp_groesse or KO["trupp"])
        versatz = 0.0                 # die Plaetze der Reihen (nebeneinander, wie aufgestellt)
        einzeln = 0.0                 # ... und in einer Spur (alle hintereinander)
        vorne = [0.0]
        flanke = [1.0]
        nr = 0
        for reihe_nr, eintrag in enumerate(aufstellung):
            # (Rolle, Art) allein oder eine Reihe solcher Paare nebeneinander.
            reihe = [eintrag] if isinstance(eintrag[0], str) else list(eintrag)
            breit = len(reihe) > 1
            # Eine Reihe Wagen braucht mehr Platz nach hinten als ein Wagen in
            # der Spur: der Begleiter vorn hielt sonst dem Ziel dahinter die
            # Strasse zu, und es hing staendig hinter seinem Platz.
            lang_reihe = max(KO["abstand_trupp"] if a == "trupp" else KO["reihe_abstand" if breit else "abstand"]
                             for _r, a in reihe)
            # Zu zweit auf die aeusseren Bahnen: die Mitte bleibt den Zielwagen.
            quer = KO["reihe_quer"] * (2.0 if len(reihe) == 2 else 1.0)
            in_der_reihe = False
            for i, (rolle, art) in enumerate(reihe):
                gl = Glied(self, nr, rolle, art)
                nr += 1
                if rolle == "spitze":
                    gl.versatz = -self.rnd.uniform(*KO["spitze_vor"]) + vorne[0]
                    gl.einzeln = gl.versatz
                    vorne[0] += 70.0
                    gl.seite = 26.0 if nr % 2 else -26.0
                elif rolle == "luft":
                    gl.versatz = versatz * 0.5
                    gl.einzeln = einzeln * 0.5
                    gl.seite = 0.0
                else:
                    in_der_reihe = True
                    lang = KO["abstand_trupp"] if art == "trupp" else KO["abstand"]
                    gl.versatz = versatz + lang_reihe * 0.5
                    gl.einzeln = einzeln + lang * 0.5
                    einzeln += lang
                    if breit:
                        gl.reihe = reihe_nr
                        gl.seite = (i - (len(reihe) - 1) / 2.0) * quer
                    elif rolle == "flanke":
                        gl.seite = KO["flanke_seite"] * flanke[0]
                        flanke[0] = -flanke[0]
                    elif art != "trupp":
                        gl.seite = 18.0 if nr % 2 else -18.0
                if art in ziele and not any(x.ziel_name == ziele[art] for x in self.glieder):
                    gl.ziel_name = ziele[art]
                self.glieder.append(gl)
            if in_der_reihe:
                versatz += lang_reihe
        self.laenge_reihe = versatz
        self.laenge_einzeln = einzeln
        # Der Aufmarsch: die Reihe zusammengeschoben am Anfang der Route; sie
        # zieht sich beim Anfahren auseinander (der Kopf faehrt, das Ende wartet).
        self.dehnung = KO["aufmarsch_dehnung"]
        self.kopf = self.laenge() * self.dehnung + 60.0
        for gl in self.glieder:
            self._platz_rechnen(gl)
        for gl in self.glieder:
            if gl.art == "trupp":
                self._trupp_bauen(gl, trupp_groesse)
            else:
                self._fahrzeug_bauen(gl)
        self.glieder = [gl for gl in self.glieder if gl.fahrzeug is not None or gl.trupp is not None]
        self.staerke_start = max(1.0, sum(gl.staerke() for gl in self.glieder))
        self._fuehrer_waehlen(still=True)
        self.form_seit = self.g.welt.zeit

    def _spur(self) -> float:
        """0 = alle in einer Spur hintereinander, 1 = in Reihen nebeneinander
        (seit 0.34.205): aus der Breite, fliessend dazwischen."""
        return max(0.0, min(1.0, self.breite))

    def laenge(self) -> float:
        """So lang ist die Kolonne jetzt bei Dehnung 1."""
        return self.laenge_einzeln + (self.laenge_reihe - self.laenge_einzeln) * self._spur()

    def _versatz(self, gl) -> float:
        """So weit hinter dem Kopf ist der Platz des Glieds (bei Dehnung 1):
        in der Reihe, in einer Spur - oder dazwischen, waehrend die Kolonne
        sich in eine Spur einfaedelt (gestaffelt, links zuerst)."""
        return gl.einzeln + (gl.versatz - gl.einzeln) * self._spur()

    def _reihe_mit_ziel(self, nr: int) -> bool:
        return nr >= 0 and any(x.reihe == nr and x.ist_ziel and x.lebt() and not x.durch for x in self.glieder)

    @staticmethod
    def _tauschen(a, b, nur_spur: bool = False) -> None:
        """Zwei Glieder tauschen die Plaetze - mit `nur_spur` nur den in der
        Spur, sonst auch den in der Reihe (Abstand, Seite, Reihe)."""
        a.einzeln, b.einzeln = b.einzeln, a.einzeln
        if not nur_spur:
            a.versatz, b.versatz = b.versatz, a.versatz
            a.seite, b.seite = b.seite, a.seite
            a.reihe, b.reihe = b.reihe, a.reihe

    def _fahrzeug_bauen(self, gl) -> None:
        from . import fahrzeug as fahrzeug_modul
        g = self.g
        p, r = self.weg.punkt(gl.s_platz)
        winkel = math.degrees(math.atan2(r.y, r.x))
        stelle = gl.platz if g.welt.frei(gl.platz, 30.0, 0, True) else None
        if stelle is None:
            stelle = g._freie_stelle(gl.platz, 34.0, 260.0) if hasattr(g, "_freie_stelle") else None
        if stelle is None:
            return
        try:
            b = fahrzeug_modul.neu(gl.art, stelle, 0, winkel)
        except (KeyError, ValueError):
            return
        g.welt.dazu(b)
        if hasattr(b, "aufbau"):
            b.aufbau = b.winkel
        b.start = (pygame.Vector2(stelle), 0, winkel)
        b.basis_team = self.team
        b.gekauft = True             # gehoert zur Runde, nicht zur Karte
        b.kolonne = gl
        if gl.ist_ziel:
            # Die Ziele halten mehr aus (K.UEBERFALL ziel_leben): sonst fiele der
            # Werfer mit 160 Leben beim ersten Treffer.
            faktor = K.UEBERFALL["ziel_leben"]
            b.max_leben = b.max_leben * faktor
            b.leben = b.max_leben
            b.uf_ziel = gl.ziel_name
        g.fahrzeuge.append(b)
        gl.fahrzeug = b
        k = g.bot_ans_steuer(b, self.team)
        self._kolonne_bot(k)
        if gl.rolle == "luft" and hasattr(b, "flug_v"):
            # Die Hubschrauber kommen schon in der Luft: am Boden zwischen den
            # Wagen fehlte ihnen die Bahn zum Abheben (der Kampfheli stand fest).
            f = b.werte
            b.luft = True
            b.flug_v = f["flug_reise"]
            b.flugstufe = len(g.welt.ebenen) - 1
            b.hoehe = f["hoehe"] + f["stufe_px"] * (b.flugstufe - b.ebene)

    def _trupp_bauen(self, gl, n: int) -> None:
        """Ein Trupp GOAP-Bots wie im Testmodus (trupp_setzen): ein Anfuehrer
        mit Repetierer und Rauch, dazu MG, Schrot, Scharfschuetze, Sturm."""
        from . import konto as konto_modul
        from .trupp import Trupp, trupps
        g = self.g
        namen = {"vorhut": "VORHUT", "flanke": "FLANKE", "reserve": "RESERVE", "nachhut": "NACHHUT"}
        name = namen.get(gl.rolle, gl.rolle.upper())
        if gl.rolle == "flanke":
            name += " RECHTS" if gl.seite > 0 else " LINKS"
        trupp = Trupp(g, self.team, name)
        trupp.kolonne = gl
        p, r = self.weg.punkt(gl.s_platz)
        quer = pygame.Vector2(-r.y, r.x)
        for i in range(n):
            ort = gl.platz + quer * ((i % 2) * 2 - 1) * KO["trupp_quer"] * 0.5 - r * (i // 2) * 28.0
            if not g.welt.frei(ort, 12.0, 0, True):
                ort = pygame.Vector2(g.welt.landeplatz(ort, 12.0, 0))
            k = g._bot_dazu(self.team, "goap")
            k.pos.update(ort)
            k.vorher.update(ort)
            k.ebene = 0
            k.tempo.update(0, 0)
            if hasattr(k.hirn, "neues_leben"):
                k.hirn.neues_leben()
            if i == 0:
                lo = dict(K.TRUPP["fuehrer_loadout"], name="BOT")
                k.loadout = lo
                k.waffen = konto_modul.hotbar_aus_loadout(lo)
                k.waffe = 0
                g._bot_munition(k)
                k.funkgeraet = True
                trupp.fuehrer = k
            else:
                mischung = K.TRUPP["mischung"]
                waffe = mischung[i - 1] if i - 1 < len(mischung) else None
                if waffe is not None:
                    from .bots import bot_waffen_gewichten
                    andere = [x for x in K.BOTS["waffen"] if x != waffe]
                    zweite = bot_waffen_gewichten([waffe, self.rnd.choice(andere)], self.rnd)[1]
                    lo = {"name": "BOT", "waffen": [waffe, zweite], "wuerfe": ["granate"]}
                    k.loadout = lo
                    k.waffen = konto_modul.hotbar_aus_loadout(lo)
                    k.waffe = k.waffen.index(waffe) if waffe in k.waffen else 0
                    g._bot_munition(k)
            self._kolonne_bot(k)
            k.hirn.trupp = trupp
            trupp.mitglieder.append(k)
        if trupp.fuehrer is None and trupp.mitglieder:
            trupp.fuehrer = trupp.mitglieder[0]
        trupps(g).append(trupp)
        gl.trupp = trupp
        self._trupp_befehlen(gl)

    def _kolonne_bot(self, k) -> None:
        """Was jeder Bot der Kolonne mitbekommt: Verstaerkung (kommt nicht
        wieder, zaehlt beim Auffuellen nicht), kein eigener Wagen, keine Front."""
        k.verstaerkung = True
        k.uf_kolonne = True
        k.darf_fahren = False
        k.unverwundbar = 0.0
        g = self.g
        for grp in g.__dict__.get("_gruppen", ()):
            if k in grp.mitglieder:
                grp.mitglieder.remove(k)

    # ══════════════════════════════════════════════════════════════
    # Der Schritt (Gastgeber)
    # ══════════════════════════════════════════════════════════════
    def schritt(self, dt: float) -> None:
        jetzt = self.g.welt.zeit
        self._takt -= dt
        if self._takt <= 0.0:
            self._takt = KO["takt"]
            self._lage_sammeln(jetzt)
            fuehrungslos = jetzt < self.fuehrer_pause_bis
            if not fuehrungslos:
                self._fuehrer_pruefen(jetzt)
            if jetzt >= self.fuehrer_pause_bis:
                self._sperre_pruefen(jetzt)
                self._form_waehlen(jetzt)
                self._auftraege(jetzt)
            self._ziele_pruefen(jetzt)
            self._warten_pruefen(jetzt)
            self._plaetze_tauschen()
            for gl in self.glieder:
                if gl.trupp is not None and gl.lebt():
                    self._trupp_befehlen(gl)
        self._fliessen(dt)
        self.kopf = min(self.kopf + self.tempo * dt, self.weg.laenge + self.laenge() * 2.0 + 400.0)
        for gl in self.glieder:
            if gl.lebt():
                self._platz_rechnen(gl)

    # ── Was die Kolonne weiss ─────────────────────────────────────
    def _feind(self, w) -> bool:
        team = getattr(w, "team", -9)
        return (getattr(w, "lebt", False) and team >= 0 and team != self.team
                and not getattr(w, "am_boden", False) and not getattr(w, "raus", False)
                and self.g.kaempfer.get(getattr(w, "nummer", -1)) is w)

    def _art_von(self, w) -> str:
        b = getattr(w, "fahrzeug", None)
        if b is None:
            return "fuss"
        if b.art in K.MECH_ARTEN:
            return "mech"
        if b.art in LUFT_ARTEN and getattr(b, "in_der_luft", getattr(b, "luft", False)):
            return "luft"
        return "fahrzeug"

    def _lage_sammeln(self, jetzt: float) -> None:
        """Was die Leute sehen, wer sie trifft, was einschlaegt."""
        neu = {}
        for gl in self.glieder:
            for m in gl.leute():
                h = getattr(m, "hirn", None)
                if h is None:
                    continue
                for w, (ort, _e, zeit) in list(getattr(h, "gesehen", {}).items()):
                    if jetzt - zeit <= 1.0 and self._feind(w):
                        neu[w] = (pygame.Vector2(w.pos), zeit)
                for w, (ort, _e, zeit) in list(getattr(h, "beschossen_von", {}).items()):
                    if jetzt - zeit <= 1.0 and self._feind(w):
                        neu.setdefault(w, (pygame.Vector2(ort), zeit))
                # Getroffen (auch der Fahrer, wenn es seinen Wagen trifft):
                # woher, und von wie weit - so faellt ein Schuetze auf Distanz auf.
                von = getattr(m, "zuletzt_von", None)
                von = getattr(von, "von", von)
                z = getattr(m, "zuletzt_zeit", -1e9)
                if von is not None and jetzt - z <= 1.5 and self._feind(von):
                    if self._treffer_merk.get(m.nummer) != z:
                        self._treffer_merk[m.nummer] = z
                        self.letzter_treffer = max(self.__dict__.get("letzter_treffer", -1e9), z)
                        neu.setdefault(von, (pygame.Vector2(von.pos), z))
                        if von.pos.distance_to(m.pos) > KO["fern_ab"]:
                            self.fern_treffer.setdefault(von, []).append(z)
        # Flieger der Gegner sieht jeder, der nach oben schaut.
        mitte = self.mitte()
        if mitte is not None:
            for k in self.g.kaempfer.values():
                b = getattr(k, "fahrzeug", None)
                if (b is not None and b.art in LUFT_ARTEN and self._feind(k)
                        and getattr(b, "in_der_luft", getattr(b, "luft", False))
                        and b.pos.distance_to(mitte) < KO["nah_weite"]):
                    neu[k] = (pygame.Vector2(b.pos), jetzt)
        for w, (ort, zeit) in neu.items():
            art = self._art_von(w)
            alt = self.lage.get(w)
            if alt is None or zeit >= alt["zeit"]:
                self.lage[w] = dict(ort=ort, zeit=zeit, art=art, gewicht=KO["gewicht"][art])
        for w in list(self.lage):
            if not self._feind(w) or jetzt - self.lage[w]["zeit"] > KO["gedaechtnis"]:
                del self.lage[w]
        for w in list(self.fern_treffer):
            self.fern_treffer[w] = [t for t in self.fern_treffer[w] if jetzt - t <= KO["jagd_merken"]]
            if not self.fern_treffer[w] or not self._feind(w):
                del self.fern_treffer[w]
        self._einschlaege_lesen(jetzt)

    def _einschlaege_lesen(self, jetzt: float) -> None:
        """Explosionen nahe der Kolonne (welt.explosion_log): wer sie
        ausgeloest hat und von wo. Ohne Schuetzen in der Naehe: Artillerie
        oder - vorn auf der Strasse - eine Sprengfalle."""
        log = self.g.welt.__dict__.get("explosion_log")
        if log is None:
            self.g.welt.explosion_log = []
            return
        eintraege = list(log)
        del log[:]
        if not eintraege:
            self.einschlaege = [e for e in self.einschlaege if jetzt - e[1] <= KO["minen_merken"]]
            return
        vorn = [gl for gl in self.glieder if gl.lebt() and gl.rolle in ("spitze", "vorhut")]
        for pos, ebene, radius, art, von, zeit in eintraege:
            if ebene != 0 or art in NUR_BILD:
                continue
            von = getattr(von, "von", von)
            if von is not None and not self._feind(von):
                continue                   # eine eigene Granate, ein eigener Schuss
            nah = None
            for gl in self.glieder:
                o = gl.ort() if gl.lebt() else None
                if o is not None and o.distance_to(pos) < 220.0 + radius:
                    nah = gl
                    break
            if nah is None:
                continue
            schuetze = von
            if schuetze is not None and self._art_von(schuetze) == "luft":
                self.einschlaege.append([pygame.Vector2(pos), zeit, "luft"])
                self.lage[schuetze] = dict(ort=pygame.Vector2(schuetze.pos), zeit=jetzt, art="luft",
                                           gewicht=KO["gewicht"]["luft"])
            elif schuetze is not None and schuetze.pos.distance_to(pos) > KO["nah_weite"] * 0.8:
                self.einschlaege.append([pygame.Vector2(pos), zeit, "fern"])
            elif schuetze is not None and schuetze in self.lage:
                pass                       # eine Granate von einem, den man kennt: Kontakt
            elif any(gl.ort() is not None and gl.ort().distance_to(pos) < 260.0 for gl in vorn) \
                    or nah.rolle in ("spitze", "vorhut"):
                self.einschlaege.append([pygame.Vector2(pos), zeit, "falle"])
                self.minen_bis = jetzt + KO["minen_merken"]
            else:
                self.einschlaege.append([pygame.Vector2(pos), zeit, "fern"])
        self.einschlaege = [e for e in self.einschlaege if jetzt - e[1] <= KO["minen_merken"]]

    def mitte(self):
        """Der Schwerpunkt der Kolonne: die Zielwagen, sonst alle."""
        orte = [gl.ort() for gl in self.glieder if gl.ist_ziel and gl.lebt() and not gl.durch
                and not gl.fahrer_feind()]      # ein gekaperter zieht die Mitte nicht weg
        orte = [o for o in orte if o is not None]
        if not orte:
            orte = [o for o in (gl.ort() for gl in self.glieder if gl.lebt() and not gl.fahrer_feind())
                    if o is not None]
        if not orte:
            return None
        return sum(orte, pygame.Vector2(0, 0)) / len(orte)

    def staerke(self) -> float:
        return sum(gl.staerke() for gl in self.glieder if gl.rolle != "luft" or gl.lebt())

    def bedrohungen(self, weite=None) -> list:
        """[(Wesen, Eintrag, Abstand zur naechsten eigenen Stelle)] der Lage."""
        weite = KO["nah_weite"] if weite is None else weite
        orte = [o for o in (gl.ort() for gl in self.glieder if gl.lebt()) if o is not None]
        raus = []
        for w, e in self.lage.items():
            d = min((o.distance_to(e["ort"]) for o in orte), default=1e9)
            if d <= weite:
                raus.append((w, e, d))
        return raus

    # ── Die Form ──────────────────────────────────────────────────
    def _form_waehlen(self, jetzt: float) -> None:
        alt = self.form
        neu, grund = self._form_wunsch(jetzt)
        notfall = neu in ("igel", "verfolgung", "durchbruch", "depot") or alt == "aufmarsch"
        if neu != alt and (notfall or jetzt - self.form_seit >= KO["form_halten"]):
            self.form = neu
            self.form_seit = jetzt
            self.form_grund = grund
            self._form_ansagen(neu, grund)
            if neu != "igel":
                self.igel = None
                self._igel_anker = None
        elif neu == alt:
            self.form_grund = grund

    def _form_wunsch(self, jetzt: float):
        """(Form, Grund) nach der Lage - der Reihe nach das Dringendste."""
        ziele = [gl for gl in self.glieder if gl.ist_ziel and gl.lebt() and not gl.durch]
        if not ziele:
            return "depot", ""
        if all(gl.s_platz >= self.weg.laenge - 10.0 for gl in ziele):
            return "depot", ""
        gekapert = [gl for gl in ziele if gl.fahrer_feind()]
        self.verfolgung = gekapert[0] if gekapert else None
        if gekapert and not self._verfolgung_aufgegeben():
            return "verfolgung", "%s GEKAPERT" % gekapert[0].name()
        if self.staerke() < self.staerke_start * KO["durchbruch_unter"]:
            return "durchbruch", "ZU VIELE VERLUSTE"
        if self.form == "aufmarsch" and self.dehnung < 0.95 and not self.lage:
            return "aufmarsch", ""
        nah = self.bedrohungen()
        mitte = self.mitte()
        if nah and mitte is not None:
            seiten = self._seiten(nah, mitte)
            druck = sum(e["gewicht"] for _w, e, d in nah if d < 600.0)
            eigen = sum(gl.staerke() for gl in self.glieder
                        if gl.lebt() and gl.ort() is not None and gl.ort().distance_to(mitte) < 900.0)
            if seiten >= KO["igel_seiten"] or druck > KO["igel_druck"] * max(1.0, eigen):
                self.igel_bis = jetzt + KO["igel_raus"]
                return "igel", "VON %d SEITEN" % seiten if seiten >= KO["igel_seiten"] else "ÜBERMACHT"
        if self.form == "igel" and jetzt < self.__dict__.get("igel_bis", -1.0):
            return "igel", self.form_grund
        if self.raeumen is not None:
            return "raeumen", "PIONIERE VOR"
        if self.sperre is not None:
            return "sperre", "STRASSE GESPERRT"
        luft = any(e["art"] == "luft" for _w, e, _d in nah)
        fern = sum(1 for e in self.einschlaege if jetzt - e[1] <= KO["feuer_merken"] and e[2] in ("fern", "luft"))
        if luft or fern >= 2:
            self.feuer_bis = jetzt + KO["feuer_merken"]
            return "aufgelockert", "FLIEGER" if luft else "ARTILLERIE"
        if jetzt < self.feuer_bis:
            return "aufgelockert", self.form_grund
        if jetzt < self.minen_bis:
            return "minen", "SPRENGFALLE"
        if nah:
            vorn = [e for _w, e, _d in nah if self._vor_dem_kopf(e["ort"])]
            if vorn and not self._vorbei_ziehen(jetzt, vorn):
                return "halt", "FEIND VORAUS"
            if not vorn:
                self.vorbei_seit = None
            # "VORBEI" steht dann im Funk und in der INFO-Ansicht: man sieht,
            # dass sie den Feind vorn kennt und trotzdem faehrt
            return "kontakt", ("VORBEI, " if vorn else "") + self._richtung_text(nah)
        self.vorbei_seit = None
        return "marsch", ""

    def _vorbei_ziehen(self, jetzt: float, vorn) -> bool:
        """Am schwachen Feind vorn vorbei, statt zu warten (seit 0.34.197,
        gesehen: 20 s HALT, weil sich der letzte Mann des Hinterhalts in einem
        Haus hielt, das von der Strasse kaum einer sah). Ist vorn nicht mehr
        als KO halt_schwach (ein Mann) und trifft er seit halt_ruhe Sekunden
        keinen, faehrt die Kolonne nach halt_hoechstens Sekunden HALT mit dem
        Schirm zu ihm weiter (KONTAKT). Trifft er wieder, haelt sie wieder."""
        treffer = self.__dict__.get("letzter_treffer", -1e9)
        seit = self.__dict__.get("vorbei_seit")
        stark = sum(e["gewicht"] for e in vorn) > KO["halt_schwach"]
        if seit is not None:
            if treffer > seit or (stark and not self.__dict__.get("vorbei_stark", False)):
                self.vorbei_seit = None
                return False
            return True
        if self.form != "halt" or jetzt - self.form_seit < KO["halt_hoechstens"] \
                or jetzt - treffer < KO["halt_ruhe"]:
            return False
        # Auch an einem starken Feind, der nichts tut (seit 0.34.212, gemeldet:
        # "der Tross ist einfach stehen geblieben ... erst als ich mit dem
        # Tragschrauber drueber geflogen bin, sind sie weitergefahren"): ein
        # gelandeter Heli oder ein stiller Wagen vorn hielt die Kolonne ewig
        # an - im HALT gibt es keinen Gegenstoss. Nach halt_lang s ohne Treffer
        # zieht sie unter Schirm weiter; trifft er wieder, haelt sie wieder.
        if stark and (jetzt - self.form_seit < KO["halt_lang"] or jetzt - treffer < KO["halt_lang"]):
            return False
        self.vorbei_seit = jetzt
        self.vorbei_stark = stark
        return True

    def _vor_dem_kopf(self, ort) -> bool:
        """Steht der Feind vorn auf dem Weg (nicht neben der Reihe)?"""
        s, ab = self.weg.projektion(ort)
        return self.kopf + 40.0 < s < self.kopf + 700.0 and ab < 420.0

    def _seiten(self, nah, mitte) -> int:
        """Aus wie vielen Richtungen (Vierteln) der Feind kommt - gerechnet
        zur Fahrtrichtung an der Mitte."""
        s, _ab = self.weg.projektion(mitte)
        _p, r = self.weg.punkt(s)
        viertel = set()
        for _w, e, d in nah:
            if d > 700.0:
                continue
            hin = e["ort"] - mitte
            if hin.length_squared() < 1.0:
                continue
            winkel = (r.angle_to(hin) + 360.0) % 360.0
            viertel.add(int(((winkel + 45.0) % 360.0) // 90.0))
        return len(viertel)

    def _richtung_text(self, nah) -> str:
        mitte = self.mitte()
        if mitte is None or not nah:
            return ""
        from .trupp import richtung_wort
        schwer = sum((e["ort"] * e["gewicht"] for _w, e, _d in nah), pygame.Vector2(0, 0)) \
            / max(0.01, sum(e["gewicht"] for _w, e, _d in nah))
        return "FEIND IM %s" % richtung_wort(mitte, schwer)

    def _form_ansagen(self, form: str, grund: str) -> None:
        """Der Kolonnenfuehrer sagt es laut (sein Funk) - und die INFO-Ansicht
        schreibt es mit."""
        text = {
            "marsch": "WEITER - MARSCHORDNUNG", "kontakt": "KONTAKT! SCHIRM ZUR SEITE, WEITERFAHREN",
            "halt": "HALT! VORHUT VOR", "igel": "IGEL! ZIELE IN DIE MITTE",
            "sperre": "SPERRE VORAUS", "raeumen": "PIONIERE, RÄUMEN!",
            "aufgelockert": "AUSEINANDER! TEMPO!", "minen": "ALLE IN DIE SPUR!",
            "verfolgung": "WAGEN GEKAPERT - HINTERHER!", "durchbruch": "DURCHBRUCH! VOLLGAS ZUM DEPOT",
            "depot": "IM DEPOT", "umweg": "UMWEG",
        }.get(form, FORMEN.get(form, form.upper()))
        self.melden(text + (" (%s)" % grund if grund and form not in ("marsch",) else ""))

    def melden(self, text: str) -> None:
        jetzt = self.g.welt.zeit
        self.funk.append((jetzt, text))
        del self.funk[:-8]
        self.angekuendigt = text
        f = self.fuehrer
        if f is not None and f.lebt and getattr(f, "hirn", None) is not None:
            try:
                f.hirn.sagen(text[:40], True)
            except TypeError:
                pass

    # ── Sperre und Umweg ──────────────────────────────────────────
    def _hindernis(self, p) -> bool:
        """Liegt an dieser Stelle etwas, wo ein Wagen nicht durchkommt: eine
        feste Kachel, ein Wrack, ein abgestellter fremder Wagen?"""
        if not self.g.welt.frei(p, 22.0, 0, True):
            return True
        for b in self.g.fahrzeuge:
            if getattr(b, "kolonne", None) is not None and not b.kaputt:
                continue
            if b.lebt and b.pos.distance_squared_to(p) < 46.0 ** 2:
                if b.kaputt or b.fahrer is None or getattr(b.fahrer, "team", -1) != self.team:
                    return True
        return False

    def _gesperrt_bei(self, strecke, s: float) -> bool:
        p, r = strecke.punkt(s)
        quer = pygame.Vector2(-r.y, r.x)
        for off in (0.0, -40.0, 40.0, -80.0, 80.0):
            if not self._hindernis(p + quer * off):
                return False
        return True

    def _sperre_pruefen(self, jetzt: float) -> None:
        """Vor dem Kopf die Strasse abtasten. Gesperrt: Umweg, wenn es einen
        gibt, der frei ist und noch nicht hinter uns liegt; sonst raeumen."""
        if self.form in ("igel", "verfolgung", "depot"):
            return
        if self.raeumen is not None:
            self._raeumen_schritt(jetzt)
            return
        gefunden = None
        s = self.kopf + 60.0
        ende = min(self.weg.laenge - 20.0, self.kopf + KO["sperre_vor"])
        while s < ende:
            if self.sperre_versuche.get(int(s // 160), 0) < 2 and self._gesperrt_bei(self.weg, s):
                gefunden = s
                break
            s += 48.0
        if gefunden is None:
            if self.sperre is not None:
                self.melden("STRASSE FREI")
            self.sperre = None
            return
        if self.sperre is None or abs(self.sperre["s"] - gefunden) > 120.0:
            p, _r = self.weg.punkt(gefunden)
            self.sperre = dict(s=gefunden, ort=p, seit=jetzt)
            if not self._umweg_nehmen(gefunden):
                self._raeumen_anfangen(p, jetzt)

    def _umweg_nehmen(self, s_sperre: float) -> bool:
        if self.weg is not self.strasse:
            return False              # schon auf einem Umweg: dann raeumen
        beste = None
        for i, u in enumerate(self.umwege):
            if i in self.umweg_genommen:
                continue
            s0, ab0 = self.strasse.projektion(u.p[0])
            s1, ab1 = self.strasse.projektion(u.p[-1])
            if ab0 > 200.0 or ab1 > 200.0 or not (s0 < s_sperre < s1):
                continue
            if s0 < self.kopf - 40.0:
                continue              # die Abzweigung liegt schon hinter dem Kopf
            if u.laenge > (s1 - s0) * KO["sperre_umweg"]:
                continue
            frei = all(not self._gesperrt_bei(u, t) for t in range(60, int(u.laenge) - 60, 64))
            if frei and (beste is None or u.laenge < beste[1].laenge):
                beste = (i, u, s0, s1)
        if beste is None:
            return False
        i, u, s0, s1 = beste
        punkte = [q for q, k in zip(self.strasse.p, self.strasse.kum) if k < s0]
        punkte += list(u.p)
        punkte += [q for q, k in zip(self.strasse.p, self.strasse.kum) if k > s1]
        self.weg = Strecke(punkte)
        self.umweg_genommen.add(i)
        self.weg_name = "UMWEG %s" % ("NORD" if u.p[len(u.p) // 2].y < self.strasse.punkt(s0)[0].y else "SÜD")
        self.sperre = None
        self.melden("SPERRE - %s" % self.weg_name)
        return True

    def _raeumen_anfangen(self, ort, jetzt: float) -> None:
        pioniere = [gl for gl in self.glieder if gl.trupp is not None and gl.lebt()
                    and gl.rolle in ("vorhut", "reserve", "flanke")]
        if not pioniere:
            pioniere = [gl for gl in self.glieder if gl.trupp is not None and gl.lebt()]
        gl = min(pioniere, key=lambda x: x.ort().distance_to(ort)) if pioniere else None
        self.raeumen = dict(ort=pygame.Vector2(ort), rest=KO["raeumen_zeit"], glied=gl, seit=jetzt)
        if gl is not None:
            gl.auftrag = "raeumen"
            gl.auftrag_ort = pygame.Vector2(ort)
            gl.auftrag_seit = jetzt
        self.melden("SPERRE - PIONIERE VOR")

    def _raeumen_schritt(self, jetzt: float) -> None:
        """Die Pioniere stehen an der Sperre: die Zeit laeuft, solange einer
        dort ist und kein Feind ganz nah. Dann wird gesprengt."""
        r = self.raeumen
        gl = r["glied"]
        if gl is None or not gl.lebt():
            # Keine Pioniere mehr: der schwerste Wagen schiebt sich durch
            # (langsamer, aber er kommt durch).
            r["rest"] -= KO["takt"] * 0.4
        else:
            da = any(m.pos.distance_to(r["ort"]) < KO["raeumen_weite"] for m in gl.leute())
            feind_nah = any(e["ort"].distance_to(r["ort"]) < 200.0 for e in self.lage.values())
            if da and not feind_nah:
                r["rest"] -= KO["takt"]
        if r["rest"] > 0.0 and jetzt - r["seit"] < KO["raeumen_zeit"] * 6.0:
            return
        stelle = int(self.weg.projektion(r["ort"])[0] // 160)
        for i in (stelle - 1, stelle, stelle + 1):
            # Wer hier zweimal vergeblich geraeumt hat, versucht es nicht ewig:
            # die Fahrer suchen sich selbst einen Weg (Wegenetz).
            self.sperre_versuche[i] = self.sperre_versuche.get(i, 0) + 1
        self._sprengen(r["ort"], gl)
        if gl is not None:
            gl.auftrag = "marsch"
            gl.auftrag_ort = None
        self.raeumen = None
        self.sperre = None
        self.melden("SPERRE GERÄUMT")

    def _sprengen(self, ort, gl) -> None:
        """Was auf der Strasse liegt, fliegt weg: Wracks und fremde Wagen,
        zerstoerbare Kacheln - mit einem Knall (der auch beim Gast knallt)."""
        g = self.g
        von = gl.leute()[0] if gl is not None and gl.leute() else None
        weite = KO["raeumen_weite"]
        for b in list(g.fahrzeuge):
            if getattr(b, "kolonne", None) is not None and not b.kaputt:
                continue
            if b.pos.distance_to(ort) > weite:
                continue
            if b.fahrer is not None and b.fahrer.lebt:
                continue              # wer drinsitzt, ist ein Gegner, kein Hindernis
            b.lebt = False
            g.fahrzeuge.remove(b)
        from . import zerstoerung
        e = g.welt.ebene(0)
        T = K.TILE
        r = int(weite * 0.6 // T) + 1
        tx0, ty0 = int(ort.x // T), int(ort.y // T)
        for ty in range(ty0 - r, ty0 + r + 1):
            for tx in range(tx0 - r, tx0 + r + 1):
                if zerstoerung.material(e.kachel(tx, ty)) is not None:
                    mitte = pygame.Vector2((tx + 0.5) * T, (ty + 0.5) * T)
                    if mitte.distance_to(ort) <= weite * 0.6:
                        richtung = math.degrees(math.atan2(mitte.y - ort.y, mitte.x - ort.x))
                        zerstoerung.zerstoeren(g.welt, 0, tx, ty, richtung, 0.8, von)
        melden = getattr(g, "_explosion_melden", None)
        if melden is not None:
            melden(pygame.Vector2(ort), 0, 70.0, "spreng", von)

    # ── Ziele, Wartende, Fuehrer ──────────────────────────────────
    def _ziele_pruefen(self, jetzt: float) -> None:
        """Ein Zielwagen im Depot ist durch. Einer, der viel abbekommen hat,
        rueckt in die Mitte der Reihe (einmal)."""
        for gl in self.glieder:
            if not gl.ist_ziel or not gl.lebt() or gl.durch:
                continue
            b = gl.fahrzeug
            if self.depot is not None and self.depot.inflate(-K.TILE * 2, -K.TILE * 2).collidepoint(b.pos):
                if not gl.fahrer_feind():
                    gl.durch = True
                    self.melden("%s IM DEPOT" % gl.ziel_name)
                    continue
            if not gl.in_mitte and b.leben < b.max_leben * KO["ziel_angeschlagen"]:
                gl.in_mitte = True
                self._in_die_mitte(gl)

    def _in_die_mitte(self, gl) -> None:
        """Der Zielwagen tauscht mit dem Wagen auf dem Platz in der Mitte der
        Strasse, der der Mitte der Kolonne am naechsten ist. Seit 0.34.205
        nur mit einem solchen: in den Reihen ist das die Mitte einer Reihe,
        und die Begleiter daneben bleiben ihm (vorher bekam er auch den
        Platz eines Begleiters am Rand)."""
        reihe = sorted((x for x in self.glieder if x.rolle not in ("spitze", "luft") and x.lebt()),
                       key=self._versatz)
        if len(reihe) < 3:
            return
        mitte_v = self._versatz(reihe[len(reihe) // 2])
        plaetze = [x for x in reihe if x.fahrzeug is not None and abs(x.seite) < 30.0 and not x.fahrer_feind()]
        if not plaetze:
            return
        mitte = min(plaetze, key=lambda x: abs(self._versatz(x) - mitte_v))
        if mitte is gl:
            self.melden("%s GETROFFEN - BLEIBT IN DER MITTE" % gl.ziel_name)
            return
        self._tauschen(gl, mitte)
        self.melden("%s GETROFFEN - IN DIE MITTE" % gl.ziel_name)

    def _plaetze_tauschen(self) -> None:
        """Fliessend: zwei Wagen, die auf der Strasse verkehrt herum fahren
        (der hintere ist am vorderen vorbei), tauschen die Plaetze. Gesehen:
        der Stabsfunk ueberholte beim Anfahren den Flakwagen; der hing dann
        hinter ihm und zwischen den Trupps, kam nie an seinen Platz, und die
        Kolonne wartete auf ihn. Spitze, Nachhut und Hubschrauber bleiben,
        wo sie sind (die Reihenfolge Spitze - Ziele - Nachhut haelt).
        In Reihen (seit 0.34.205) nur auf derselben Bahn - links, Mitte,
        rechts: ein Zielwagen bleibt in der Mitte zwischen seinen
        Begleitern. In einer Spur tauschen sie nur die Plaetze darin. Ein
        angeschlagenes Ziel (`in_mitte`) tauscht nicht mehr."""
        if self.form in ("igel", "verfolgung", "depot", "raeumen"):
            return
        spur = self._spur() < 0.5
        wagen = [gl for gl in self.glieder
                 if gl.lebt() and gl.fahrzeug is not None and gl.trupp is None
                 and gl.rolle not in ("spitze", "nachhut", "luft") and gl.auftrag == "marsch"
                 and gl.s > 0.0 and gl.quer_ab < 130.0 and not gl.fahrer_feind()]

        def bahn(gl):
            if spur or abs(gl.seite) < 30.0:
                return 0
            return 1 if gl.seite > 0.0 else -1
        for b in (0, -1, 1):
            liste = sorted((gl for gl in wagen if bahn(gl) == b), key=self._versatz)
            for vorn, hinten in zip(liste, liste[1:]):
                if self._versatz(hinten) - self._versatz(vorn) < 1.0:
                    continue            # nebeneinander in einer Reihe
                if vorn.in_mitte or hinten.in_mitte:
                    # Ein angeschlagenes Ziel behaelt seinen Platz in der Mitte:
                    # nach dem Tausch faehrt es erst hin, und der Wagen, der ihm
                    # Platz machte, ist noch vor ihm - das Ueberholen tauschte
                    # sonst im selben Takt zurueck (gesehen in tests/test_spiel.py
                    # 0.34.195: "STABSFUNK VOR RAKETENWERFER").
                    continue
                if hinten.s - vorn.s > KO["tauschen_ab"]:
                    self._tauschen(vorn, hinten, nur_spur=spur)
                    vorn.warten_seit = hinten.warten_seit = None
                    self.melden("%s VOR %s" % (hinten.name(), vorn.name()))
                    return              # einer je Takt: die Plaetze springen sonst

    def _warten_pruefen(self, jetzt: float) -> None:
        """Wer weit hinter seinem Platz ist, haelt die Spitze an - ein
        Zielwagen immer, die anderen eine Weile. Danach faehrt sie ohne ihn
        weiter (er holt auf)."""
        for gl in self.glieder:
            if not gl.lebt() or gl.rolle in ("spitze", "luft") or gl.auftrag != "marsch" or gl.fahrer_feind():
                gl.warten_seit = None
                continue
            o = gl.ort()
            if o is None:
                continue
            s, ab = self.weg.projektion(o, gl.s, 8) if gl.s > 0 else self.weg.projektion(o)
            if ab > 150.0:
                s, ab = self.weg.projektion(o)      # nach einem Umweg: die ganze Route
            gl.s, gl.quer_ab = s, ab
            hinten = gl.s_platz - s
            if hinten > KO["warten"] * (1.0 if gl.ist_ziel else 1.6):
                if gl.warten_seit is None:
                    gl.warten_seit = jetzt
                gl.zurueck = not gl.ist_ziel and jetzt - gl.warten_seit > 25.0
            else:
                gl.warten_seit = None
                gl.zurueck = False

    def _fuehrer_waehlen(self, still: bool = False) -> None:
        """Der Kolonnenfuehrer: im Stabsfunk, sonst im staerksten Wagen,
        sonst der Anfuehrer eines Trupps."""
        rang = {"funkwagen": 0, "panzerwagen": 1, "panzer": 2, "bollwerk": 3, "schreiter": 4}
        kandidaten = []
        for gl in self.glieder:
            if not gl.lebt():
                continue
            if gl.fahrzeug is not None and gl.fahrzeug.fahrer is not None and gl.fahrzeug.fahrer.lebt \
                    and getattr(gl.fahrzeug.fahrer, "team", -1) == self.team:
                kandidaten.append((rang.get(gl.fahrzeug.art, 9), gl.nr, gl.fahrzeug.fahrer))
            elif gl.trupp is not None and gl.trupp.fuehrer is not None and gl.trupp.fuehrer.lebt \
                    and not getattr(gl.trupp.fuehrer, "am_boden", False):
                kandidaten.append((20, gl.nr, gl.trupp.fuehrer))
        self.fuehrer = min(kandidaten, key=lambda x: (x[0], x[1]))[2] if kandidaten else None
        if self.fuehrer is not None and not still:
            self.melden("%s FÜHRT DIE KOLONNE" % self.fuehrer.name.replace("BOT-", ""))

    def _fuehrer_pruefen(self, jetzt: float) -> None:
        f = self.fuehrer
        # Wer verwundet am Boden liegt, fuehrt nicht mehr (ohne das galt ein
        # Fuehrer, der aus dem Stabsfunk geschossen wurde, weiter als Fuehrer).
        if f is not None and f.lebt and not getattr(f, "am_boden", False) \
                and self.g.kaempfer.get(f.nummer) is f:
            return
        if f is not None and not self.__dict__.get("_pause_gemeldet"):
            # Gerade gefallen: eine Weile weiss keiner, was gilt.
            self._pause_gemeldet = True
            self.fuehrer_pause_bis = jetzt + KO["fuehrer_pause"]
            self.funk.append((jetzt, "KOLONNENFÜHRER GEFALLEN"))
            self.angekuendigt = "KOLONNENFÜHRER GEFALLEN"
            self.fuehrer = None
            return
        self._pause_gemeldet = False
        self._fuehrer_waehlen()

    @property
    def fuehrungslos(self) -> bool:
        return self.g.welt.zeit < self.fuehrer_pause_bis

    # ── Auftraege neben der Form ──────────────────────────────────
    def _auftraege(self, jetzt: float) -> None:
        self._leine(jetzt)
        self._ersatzfahrer()
        if self.form in ("igel", "depot"):
            for gl in self.glieder:
                if gl.auftrag in ("stoss", "jagd"):
                    gl.auftrag = "marsch"
            self.stoss = self.jagd = None
            return
        if self.form == "verfolgung":
            self._verfolgen(jetzt)
            return
        for gl in self.glieder:
            if gl.auftrag == "verfolgung":
                gl.auftrag = "marsch"
        self._jagd_pruefen(jetzt)
        self._stoss_pruefen(jetzt)

    def _leine(self, jetzt: float) -> None:
        """Wer zu weit von seinem Platz ist oder zu lange weg, kommt zurueck."""
        for gl in self.glieder:
            if gl.auftrag not in ("stoss", "jagd", "verfolgung"):
                continue
            o = gl.ort()
            if o is None:
                continue
            leine = KO["leine"] * (1.6 if gl.auftrag == "verfolgung" else 1.0)
            weit = self._marschplatz(gl).distance_to(o) > leine
            lange = jetzt - gl.auftrag_seit > KO["leine_zeit"] * (2.0 if gl.auftrag == "verfolgung" else 1.0)
            ziel_weg = gl.auftrag == "jagd" and (self.jagd is None or not self._feind(self.jagd["wer"]))
            if weit or lange or ziel_weg:
                gl.auftrag = "marsch"
                gl.auftrag_ort = None
                self.melden("%s ZURÜCK IN DIE KOLONNE" % gl.name())
        if self.jagd is not None and all(gl.auftrag != "jagd" for gl in self.glieder):
            self.jagd = None
        if self.stoss is not None and all(gl.auftrag != "stoss" for gl in self.glieder):
            self.stoss = None

    def _ersatzfahrer(self) -> None:
        """Ein Wagen der Kolonne ohne Fahrer (der Fahrer fiel): der naechste
        Soldat in Reichweite steigt ein - die Zielwagen zuerst."""
        meiden = K.BOTS["fahren"]["wrack_meiden"]
        # Wer sitzt, liegt oder tot ist, ist nicht mehr unterwegs (gesehen: ein
        # verwundeter Ersatzfahrer hielt den Platz, und keiner kam nach).
        for k in self.g.kaempfer.values():
            e = k.__dict__.get("kolonne_ersatz")
            if e is not None and (not k.lebt or getattr(k, "am_boden", False) or k.fahrzeug is e or e.kaputt):
                k.__dict__.pop("kolonne_ersatz", None)
        wagen = sorted((gl for gl in self.glieder if gl.ohne_fahrer() and gl.lebt()
                        and "_aufgegeben" not in gl.fahrzeug.__dict__
                        and gl.fahrzeug.leben >= gl.fahrzeug.max_leben * meiden),
                       key=lambda gl: (0 if gl.ist_ziel else 1, gl.nr))
        for gl in wagen:
            b = gl.fahrzeug
            unterwegs = [k for k in self.g.kaempfer.values()
                         if k.lebt and k.__dict__.get("kolonne_ersatz") is b]
            if unterwegs:
                continue
            beste, weite = None, KO["ersatz_weite"]
            for x in self.glieder:
                if x.trupp is None:
                    continue
                for m in x.trupp.lebende():
                    if m is x.trupp.fuehrer and len(x.trupp.lebende()) > 1:
                        continue      # der Anfuehrer bleibt bei seinen Leuten
                    d = m.pos.distance_to(b.pos)
                    if d < weite:
                        beste, weite = (x, m), d
            if beste is None:
                continue
            x, m = beste
            if m in x.trupp.mitglieder:
                x.trupp.mitglieder.remove(m)
            m.hirn.trupp = None
            m.kolonne_ersatz = b
            m.darf_fahren = True
            self.melden("%s: ERSATZFAHRER" % gl.name())

    def _jagd_pruefen(self, jetzt: float) -> None:
        """Ein Schuetze auf Distanz, der immer wieder trifft: die Schnellen
        (Spitze), sonst ein Flankentrupp, jagen ihn - an der Leine."""
        if self.jagd is not None:
            wer = self.jagd["wer"]
            for gl in self.glieder:
                if gl.auftrag == "jagd" and wer in self.lage:
                    gl.auftrag_ort = pygame.Vector2(self.lage[wer]["ort"])
            return
        for wer, zeiten in self.fern_treffer.items():
            if len(zeiten) < KO["jagd_treffer"] or wer not in self.lage:
                continue
            ort = pygame.Vector2(self.lage[wer]["ort"])
            jaeger = [gl for gl in self.glieder if gl.lebt() and gl.auftrag == "marsch"
                      and gl.rolle == "spitze" and gl.fahrzeug is not None and not gl.fahrer_feind()]
            if not jaeger:
                jaeger = [gl for gl in self.glieder if gl.lebt() and gl.auftrag == "marsch"
                          and gl.rolle == "flanke"]
                jaeger = sorted(jaeger, key=lambda gl: gl.ort().distance_to(ort))[:1]
            if not jaeger:
                return
            for gl in jaeger:
                gl.auftrag = "jagd"
                gl.auftrag_ort = ort
                gl.auftrag_seit = jetzt
            self.jagd = dict(wer=wer, seit=jetzt)
            self.melden("SCHARFSCHÜTZE - %s JAGT IHN" % jaeger[0].name())
            return

    def _stoss_pruefen(self, jetzt: float) -> None:
        """Gegenstoss: Feind nah an der Kolonne und nicht zu stark - die
        Reserve (und gegen Wagen die schweren Fahrzeuge) greift an."""
        nah = [(w, e, d) for w, e, d in self.bedrohungen(KO["gegenstoss_weite"]) if e["art"] != "luft"]
        if self.stoss is not None:
            if nah:
                ziel = min(nah, key=lambda x: x[2])[1]["ort"]
                for gl in self.glieder:
                    if gl.auftrag == "stoss":
                        gl.auftrag_ort = pygame.Vector2(ziel)
            return
        if not nah or self.form in ("halt",):
            return
        feind = sum(e["gewicht"] for _w, e, _d in nah)
        schwer = [e for _w, e, _d in nah if e["art"] in ("fahrzeug", "mech")]
        stoss = [gl for gl in self.glieder if gl.lebt() and gl.auftrag == "marsch" and gl.rolle == "reserve"]
        if schwer:
            stoss += [gl for gl in self.glieder if gl.lebt() and gl.auftrag == "marsch"
                      and gl.rolle in STOSS_ROLLEN and gl.fahrzeug is not None and not gl.fahrer_feind()][:2]
        eigen = sum(gl.staerke() for gl in stoss)
        if not stoss or feind > eigen * KO["gegenstoss_staerke"]:
            return
        ziel = min(nah, key=lambda x: x[2])[1]["ort"]
        for gl in stoss:
            gl.auftrag = "stoss"
            gl.auftrag_ort = pygame.Vector2(ziel)
            gl.auftrag_seit = jetzt
        self.stoss = dict(ort=pygame.Vector2(ziel), seit=jetzt)
        self.melden("GEGENSTOSS: %s" % ", ".join(gl.name() for gl in stoss[:2]))

    def _verfolgen(self, jetzt: float) -> None:
        """Ein Zielwagen gekapert: die Schnellen, die Reserve und die
        schweren Wagen hinterher. Der Rest haelt. Wer zu Fuss an den Wagen
        herankommt, entert ihn (der Fahrer muss raus). Ist er weit weg, gibt
        die Kolonne ihn auf und zieht mit den anderen Zielen weiter."""
        gl_ziel = self.verfolgung
        if gl_ziel is None:
            return
        if self._verfolgung_aufgegeben():
            return
        self._entern(gl_ziel)
        ort = pygame.Vector2(gl_ziel.fahrzeug.pos)
        for gl in self.glieder:
            if not gl.lebt() or gl is gl_ziel:
                continue
            if gl.rolle in ("spitze", "reserve", "schwer", "vorhut", "luft") or gl.auftrag == "verfolgung":
                if gl.auftrag != "verfolgung":
                    gl.auftrag_seit = jetzt
                gl.auftrag = "verfolgung"
                gl.auftrag_ort = ort
        # Der Trupp, der dem Wagen am naechsten ist, rueckt ganz heran und
        # entert; die anderen geben Feuerschutz (angriff auf Abstand). Alle
        # an den Wagen waeren ein leichtes Ziel fuer die Angreifer daneben.
        nah, bester = None, 1e18
        for gl in self.glieder:
            if gl.auftrag != "verfolgung" or gl.trupp is None:
                continue
            for m in gl.trupp.lebende():
                d = m.pos.distance_squared_to(ort)
                if d < bester:
                    nah, bester = gl, d
        self.enterer = nah

    def _verfolgung_aufgegeben(self) -> bool:
        """Ist der gekaperte Wagen weiter als `verfolgung_weite` von den
        anderen Zielen? Dann laeuft keiner mehr hinterher (die Leine holt
        sie zurueck), und die Kolonne zieht weiter."""
        gl_ziel = self.verfolgung
        if gl_ziel is None:
            return False
        andere = [o for o in (gl.ort() for gl in self.glieder
                              if gl.ist_ziel and gl.lebt() and not gl.durch and gl is not gl_ziel) if o is not None]
        if not andere:
            return False
        weit = min(o.distance_to(gl_ziel.fahrzeug.pos) for o in andere) > KO["verfolgung_weite"]
        if weit and not self.__dict__.get("_aufgegeben_gemeldet"):
            self._aufgegeben_gemeldet = True
            self.melden("%s VERLOREN - WEITER MIT DEN ANDEREN" % gl_ziel.name())
            for gl in self.glieder:
                if gl.auftrag == "verfolgung":
                    gl.auftrag = "marsch"
                    gl.auftrag_ort = None
        elif not weit:
            self._aufgegeben_gemeldet = False
        return weit

    def _entern(self, gl_ziel) -> None:
        """Ein Soldat der Kolonne steht am gekaperten Wagen, und der faehrt
        langsam: nach `entern_dauer` Sekunden zieht er den Fahrer heraus
        (wie das Uebernehmen mit E halten). Dann steigt ein Ersatzfahrer ein."""
        b = gl_ziel.fahrzeug
        feind = b.fahrer
        if feind is None or not gl_ziel.fahrer_feind():
            self.__dict__["_entern_seit"] = 0.0
            return
        # Am Blech gemessen, nicht an der Mitte (ein langer Wagen: wer am Heck
        # steht, ist von der Mitte 90 px weg).
        nah = abs(b.fahrt) < KO["entern_tempo"] and any(
            b.beruehrt(m.pos, m.radius + KO["entern_weite"])
            for x in self.glieder if x.trupp is not None for m in x.trupp.lebende())
        if not nah:
            self.__dict__["_entern_seit"] = 0.0
            return
        self._entern_seit = self.__dict__.get("_entern_seit", 0.0) + KO["takt"]
        if self._entern_seit < KO["entern_dauer"]:
            return
        self._entern_seit = 0.0
        aussteigen = getattr(self.g, "_aussteigen", None)
        if aussteigen is not None:
            aussteigen(feind)
            self.melden("%s GEENTERT - FAHRER RAUS" % gl_ziel.name())

    # ── Fliessend: Tempo, Dehnung, Breite, Schirm ─────────────────
    def _soll(self):
        """(Tempo, Dehnung, Breite, Schirm) nach der Form."""
        form = self.form
        tempo, dehnung, breite = KO["tempo"], 1.0, 1.0
        schirm = pygame.Vector2(0, 0)
        if form == "aufmarsch":
            tempo = KO["tempo"]
        elif form == "kontakt":
            # Weiterziehen, die Ziele vorn im Kopf: angeschlagene Ziele
            # schneller aus dem Feuer.
            tempo = KO["tempo_eilig"] if any(gl.in_mitte for gl in self.glieder if gl.ist_ziel) \
                else KO["tempo_kontakt"]
            dehnung = 0.85
            schirm = self._schirm_richtung()
        elif form in ("halt", "igel", "sperre", "raeumen", "verfolgung"):
            tempo = 0.0
            dehnung = 0.85 if form != "igel" else 1.0
            if form == "halt":
                schirm = self._schirm_richtung()
        elif form == "aufgelockert":
            tempo, dehnung, breite = KO["tempo_eilig"], KO["dehnung_feuer"], 1.3
        elif form == "minen":
            tempo, dehnung, breite = KO["tempo_minen"], 1.2, 0.0
        elif form == "durchbruch":
            tempo, dehnung = KO["tempo_eilig"], 0.8
        elif form == "depot":
            tempo = KO["tempo_eilig"]
        if self.fuehrungslos:
            tempo = min(tempo, KO["tempo_kontakt"])
        return tempo, dehnung, breite, schirm

    def _schirm_richtung(self) -> pygame.Vector2:
        """Quer zur Strasse, zur Seite des Feindes (-1 links .. 1 rechts),
        und vorn/hinten egal."""
        mitte = self.mitte()
        nah = self.bedrohungen()
        if mitte is None or not nah:
            return pygame.Vector2(0, 0)
        s, _ab = self.weg.projektion(mitte)
        _p, r = self.weg.punkt(s)
        quer = pygame.Vector2(-r.y, r.x)
        summe = 0.0
        gewicht = 0.0
        for _w, e, _d in nah:
            summe += (e["ort"] - mitte).dot(quer) / max(1.0, (e["ort"] - mitte).length()) * e["gewicht"]
            gewicht += e["gewicht"]
        x = max(-1.0, min(1.0, summe / max(0.01, gewicht)))
        self.bedrohung_mitte = sum((e["ort"] * e["gewicht"] for _w, e, _d in nah), pygame.Vector2(0, 0)) \
            / max(0.01, gewicht)
        return pygame.Vector2(x, 0)

    def _fliessen(self, dt: float) -> None:
        tempo, dehnung, breite, schirm = self._soll()
        # Warten: ein Zielwagen (oder ein anderer, eine Weile) zu weit hinten.
        # Wer eilig muss (Flieger, Artillerie, Durchbruch), wartet nur auf die
        # Ziele: Panzer und Mechs schaffen das Tempo nicht (45-70 px/s), und
        # die Kolonne stand sonst mitten im Angriff (gesehen: 15 s unter dem Heli).
        eilig = tempo > KO["tempo"]
        if any(gl.warten_seit is not None and not gl.zurueck and (gl.ist_ziel or not eilig)
               for gl in self.glieder if gl.lebt()):
            tempo = 0.0
        if self.sperre is not None and self.raeumen is None:
            # Nicht in die Sperre hinein.
            tempo = min(tempo, max(0.0, (self.sperre["s"] - 160.0 - self.kopf)))
        self.tempo_soll = tempo
        schritt = KO["beschleunigen"] * dt
        self.tempo += max(-schritt * 2.0, min(schritt, tempo - self.tempo))
        # Die Dehnung waechst hoechstens so schnell, dass das Ende der Reihe
        # nicht zurueckfaehrt; sie schrumpft so schnell, wie hinten aufgeholt wird.
        lang = max(1.0, self.laenge())
        auf = max(0.004, self.tempo / lang * 0.9) * dt
        ab = 0.012 * dt
        self.dehnung += max(-ab, min(auf, dehnung - self.dehnung))
        # Aus einer Spur zurueck in die Reihen (seit 0.34.205) nur so schnell,
        # wie die hinteren aufholen: ihre Plaetze ruecken dabei nach vorn, und
        # sprangen sie, hielt die Spitze an, bis alle wieder dran waren.
        breiter = 0.5
        if self.breite < 1.0:
            mehr = max(1.0, (self.laenge_einzeln - self.laenge_reihe) * self.dehnung)
            breiter = min(0.5, KO["aufholen"] * 0.6 / mehr)
        self.breite += max(-0.5 * dt, min(breiter * dt, breite - self.breite))
        self.schirm.x += max(-0.6 * dt, min(0.6 * dt, schirm.x - self.schirm.x))

    # ── Plaetze ────────────────────────────────────────────────────
    def _marschplatz(self, gl) -> pygame.Vector2:
        s = self.kopf - self._versatz(gl) * self.dehnung
        p, r = self.weg.punkt(min(s, self.weg.laenge))
        quer = pygame.Vector2(-r.y, r.x)
        return p + quer * gl.seite * self.breite

    def _platz_rechnen(self, gl) -> None:
        """Wo das Glied jetzt sein soll (und wohin es schaut)."""
        welt = self.g.welt
        auftrag = gl.auftrag
        if auftrag in ("stoss", "jagd", "verfolgung", "raeumen") and gl.auftrag_ort is not None:
            gl.platz = pygame.Vector2(gl.auftrag_ort)
            gl.blick = pygame.Vector2(gl.auftrag_ort)
            gl.s_platz = self.kopf - self._versatz(gl) * self.dehnung
            return
        if self.form == "igel" and gl.rolle != "luft":
            p = self._igel_platz(gl)
            if p is not None:
                gl.platz, gl.blick = p
                gl.s_platz = self.kopf - self._versatz(gl) * self.dehnung
                return
        if gl.rolle == "luft":
            gl.platz = self._luft_platz(gl)
            gl.blick = None
            gl.s_platz = self.kopf - self._versatz(gl) * self.dehnung
            return
        dehnung = self.dehnung
        versatz = self._versatz(gl)
        if gl.rolle == "spitze" and self.form in ("halt", "kontakt", "igel"):
            versatz = versatz * 0.25             # die Spitze faellt auf die Vorhut zurueck
        s = self.kopf - versatz * dehnung
        gl.s_platz = s
        if s > self.weg.laenge and self.depot is not None:
            gl.platz = self._depot_platz(gl)
            gl.blick = None
            return
        p, r = self.weg.punkt(max(0.0, s))
        quer = pygame.Vector2(-r.y, r.x)
        seite = gl.seite * self.breite
        if self._reihe_mit_ziel(gl.reihe):
            # In einer Reihe mit Zielwagen (seit 0.34.205) rueckt die ganze
            # Reihe vom Feind weg, und der Begleiter auf der bedrohten Seite
            # nur ein Stueck hin: er bleibt dicht neben dem Ziel, zwischen ihm
            # und dem Feind. Wie bei den anderen (unten) rueckte er 170 px
            # hinaus, und ein Jagdpanzer schoss an ihm vorbei auf das Ziel.
            seite -= self.schirm.x * KO["schirm_ziel"]
            if not gl.ist_ziel and gl.seite * self.schirm.x > 0.0:
                seite += self.schirm.x * KO["schirm_reihe"]
        elif gl.rolle in SCHIRM_ROLLEN and gl.rolle != "flanke":
            seite += self.schirm.x * KO["schirm"]
        elif gl.ist_ziel:
            seite -= self.schirm.x * KO["schirm_ziel"]
        elif gl.rolle == "flanke" and abs(self.schirm.x) > 0.3 and (gl.seite > 0) != (self.schirm.x > 0):
            seite *= 0.4                         # die Flanke auf der ruhigen Seite rueckt naeher
        platz = p + quer * seite
        radius = 30.0 if gl.fahrzeug is not None else 12.0
        if not welt.frei(platz, radius, 0, True):
            # Zur Strasse hin, bis es frei ist.
            for anteil in (0.66, 0.33, 0.0):
                q = p + quer * seite * anteil
                if welt.frei(q, radius, 0, True):
                    platz = q
                    break
        gl.platz = platz
        gl.seite_jetzt = (platz - p).dot(quer)
        gl.blick = p + r * 260.0 + quer * (200.0 if seite >= 0 else -200.0) \
            if gl.trupp is not None else p + r * 200.0

    def _depot_platz(self, gl) -> pygame.Vector2:
        """Ein Stellplatz im Depot, die Ziele zuerst ganz hinten."""
        d = self.depot
        T = K.TILE
        drin = sorted((x for x in self.glieder if x.lebt() and x.s_platz > self.weg.laenge),
                      key=lambda x: (0 if x.ist_ziel else 1, x.nr))
        i = drin.index(gl) if gl in drin else 0
        spalten = max(1, int((d.width - 4 * T) // (2 * T)))
        x = d.right - 2 * T - (i % spalten) * 2 * T
        y = d.top + 3 * T + (i // spalten) * 2 * T
        return pygame.Vector2(x, min(d.bottom - 2 * T, y))

    def _igel_platz(self, gl):
        """Im Igel: die Ziele bleiben, wo sie sind (eng beieinander), die
        Wagen im inneren Ring, die Trupps im aeusseren - mehr zur Seite, von
        der der Feind kommt."""
        mitte = self._igel_mitte()
        if mitte is None:
            return None
        if self.igel is None or self.igel["mitte"].distance_to(mitte) > 140.0:
            self.igel = dict(mitte=pygame.Vector2(mitte), plaetze={}, seit=self.g.welt.zeit)
            self._igel_verteilen()
        p = self.igel["plaetze"].get(gl.nr)
        if p is None:
            return None
        return p

    def _igel_mitte(self):
        """Wo der Igel steht: bei dem Zielwagen, zu dem die anderen den
        kuerzesten Weg haben - wer dafuer wenden muss, zaehlt `igel_wenden`
        px mehr. Fast immer der vorderste: ein schwerer Wagen wendet schlecht
        (gesehen: ein Munitionstross wendete mit der Nase in eine Hauswand,
        ein anderer in einen engen Feldweg, und beide standen dort, bis der
        Igel vorbei war - auch bei 800 px zurueck). Einmal gewaehlt, bleibt
        es dieser Wagen,
        solange er lebt - der Igel springt nicht hin und her. Einmal je
        halben Takt gerechnet."""
        jetzt = self.g.welt.zeit
        merk = self.__dict__.get("_igel_mitte_merk")
        if merk is not None and jetzt - merk[0] < KO["takt"] * 0.5:
            return merk[1]
        ziele = [gl for gl in self.glieder if gl.ist_ziel and gl.lebt() and not gl.durch
                 and not gl.fahrer_feind() and gl.ort() is not None]
        anker = self.__dict__.get("_igel_anker")
        if anker not in ziele:
            anker = None
        if anker is None and ziele:
            s_von = dict((gl, self.weg.projektion(gl.ort())[0]) for gl in ziele)
            def kosten(gl):
                s0 = s_von[gl]
                return max(abs(s - s0) + (KO["igel_wenden"] if s > s0 else 0.0) for s in s_von.values())
            anker = min(ziele, key=lambda gl: (kosten(gl), -s_von[gl]))
        self._igel_anker = anker
        if anker is not None:
            mitte = pygame.Vector2(anker.ort())
        else:
            mitte = self.mitte()
        self._igel_mitte_merk = (jetzt, mitte)
        return mitte

    def _igel_verteilen(self) -> None:
        mitte = self.igel["mitte"]
        welt = self.g.welt
        nah = self.bedrohungen()
        richtungen = [math.degrees(math.atan2(e["ort"].y - mitte.y, e["ort"].x - mitte.x))
                      for _w, e, _d in nah]
        # Die Ziele eng in die Mitte (gewuenscht: "die Hauptziele im Hinterkopf"):
        # im Dreieck um sie, je naeher an ihrem Wagen, desto eher seiner. Vorher
        # rueckten sie nur halb heran und standen noch 800 px auseinander.
        ziele = [gl for gl in self.glieder if gl.ist_ziel and gl.lebt() and not gl.fahrer_feind()]
        frei_z = list(range(len(ziele)))
        for gl in sorted(ziele, key=lambda x: x.ort().distance_to(mitte)):
            o = gl.ort()
            eigen = math.degrees(math.atan2(o.y - mitte.y, o.x - mitte.x))
            j = min(frei_z, key=lambda i: abs((360.0 * i / max(1, len(ziele)) - eigen + 180.0) % 360.0 - 180.0))
            frei_z.remove(j)
            v = pygame.Vector2(1, 0).rotate(360.0 * j / max(1, len(ziele)))
            p = mitte + v * KO["igel_ziele"]
            for f in (1.0, 1.5, 0.5, 2.0):
                q = mitte + v * KO["igel_ziele"] * f
                if welt.frei(q, 30.0, 0, True):
                    p = q
                    break
            self.igel["plaetze"][gl.nr] = (p, None)
        for art, radius in (("wagen", KO["igel_ring"][0]), ("trupp", KO["igel_ring"][1])):
            liste = [gl for gl in self.glieder if gl.lebt() and not gl.ist_ziel and gl.rolle != "luft"
                     and ((gl.trupp is not None) == (art == "trupp"))]
            n = len(liste)
            if not n:
                continue
            winkel = []
            for i in range(n):
                w = 360.0 * i / n
                if richtungen:
                    # Zur naechsten Feindrichtung hin gezogen (halb so weit).
                    zu = min(richtungen, key=lambda r: abs((r - w + 180.0) % 360.0 - 180.0))
                    w += ((zu - w + 180.0) % 360.0 - 180.0) * 0.35
                winkel.append(w)
            frei = list(range(n))
            for gl in sorted(liste, key=lambda x: x.nr):
                o = gl.ort() or mitte
                eigen = math.degrees(math.atan2(o.y - mitte.y, o.x - mitte.x))
                j = min(frei, key=lambda i: abs((winkel[i] - eigen + 180.0) % 360.0 - 180.0))
                frei.remove(j)
                v = pygame.Vector2(1, 0).rotate(winkel[j])
                p = mitte + v * radius
                rr = 12.0 if art == "trupp" else 30.0
                if not welt.frei(p, rr, 0, True):
                    for f in (0.8, 0.6, 1.2, 0.4):
                        q = mitte + v * radius * f
                        if welt.frei(q, rr, 0, True):
                            p = q
                            break
                self.igel["plaetze"][gl.nr] = (p, mitte + v * (radius + 300.0))

    def _luft_platz(self, gl) -> pygame.Vector2:
        """Die Hubschrauber kreisen um die Kolonne - bei Kontakt ueber der
        Seite des Feindes, bei Verfolgung ueber dem gekaperten Wagen."""
        if self.form == "verfolgung" and self.verfolgung is not None:
            return pygame.Vector2(self.verfolgung.fahrzeug.pos)
        mitte = self.mitte() or self.weg.punkt(self.kopf)[0]
        # Jeder Hubschrauber auf seiner Seite (seit 0.34.205): mit der kuerzeren
        # Kolonne in Reihen kreuzten sich ihre Kreise, und der schnelle
        # Tragschrauber rammte den Kampfheli.
        luft = [x for x in self.glieder if x.rolle == "luft" and x.lebt()]
        i = luft.index(gl) if gl in luft else 0
        n = max(1, len(luft))
        if self.bedrohung_mitte is not None and self.form in ("kontakt", "halt", "igel"):
            hin = self.bedrohung_mitte - mitte
            if hin.length_squared() > 1.0:
                quer = pygame.Vector2(-hin.y, hin.x).normalize()
                return mitte + hin.normalize() * min(hin.length(), KO["luft_hoehe"] * 1.5) \
                    + quer * (i - (n - 1) / 2.0) * KO["luft_abstand"]
        winkel = (self.g.welt.zeit * 9.0 + 360.0 * i / n) % 360.0
        return mitte + pygame.Vector2(KO["luft_hoehe"], 0).rotate(winkel)

    # ── Trupps ────────────────────────────────────────────────────
    def _trupp_befehlen(self, gl) -> None:
        """Der Auftrag des Trupps aus seinem Platz: halten mit Plaetzen (im
        Marsch und im Igel), angreifen (Gegenstoss, Jagd, Verfolgung)."""
        t = gl.trupp
        if t is None:
            return
        leute = t.lebende()
        n = max(1, len(leute))
        if gl.auftrag == "verfolgung" and gl.auftrag_ort is not None and self.enterer is gl \
                and self.verfolgung is not None:
            # Rings um den gekaperten Wagen, dicht am Blech (nicht um seine
            # Mitte: beim langen Munitionstross lagen diese Plaetze im Wagen,
            # und die Leute blieben 100 px davor stehen).
            b = self.verfolgung.fahrzeug
            ort = pygame.Vector2(b.pos)
            plaetze = []
            for i in range(n):
                d = pygame.Vector2(1, 0).rotate(360.0 * i / n + b.winkel)
                p = ort + d * b.radius
                for _k in range(30):
                    if not b.beruehrt(p, KO["entern_weite"] * 0.4):
                        break
                    p = p + d * 6.0
                plaetze.append((p, ort))
            t.auftrag = dict(art="halten", ort=ort, ebene=0, wichtig=True, plaetze=plaetze, tempo=None,
                             plaetze_im_kampf=True)
            return
        if gl.auftrag in ("stoss", "jagd", "verfolgung") and gl.auftrag_ort is not None:
            t.auftrag = dict(art="angriff", ort=pygame.Vector2(gl.auftrag_ort), ebene=0, wichtig=False)
            return
        if gl.auftrag == "raeumen" and gl.auftrag_ort is not None:
            ort = gl.auftrag_ort
            plaetze = [(ort + pygame.Vector2(40.0, 0).rotate(360.0 * i / n), ort) for i in range(n)]
            t.auftrag = dict(art="halten", ort=pygame.Vector2(ort), ebene=0, wichtig=True,
                             plaetze=plaetze, tempo=None)
            return
        if self.form == "durchbruch":
            # Zu Fuss kommt keiner mehr mit: sie halten, wo sie sind, und
            # decken den Rest (Nachhut).
            o = gl.ort() or gl.platz
            t.auftrag = dict(art="halten", ort=pygame.Vector2(o), ebene=0, wichtig=True)
            return
        if gl.platz is None:
            return
        p0 = gl.platz
        if self.form == "igel":
            mitte = self.igel["mitte"] if self.igel else p0
            hin = p0 - mitte
            hin = hin.normalize() if hin.length_squared() > 1.0 else pygame.Vector2(1, 0)
            quer = pygame.Vector2(-hin.y, hin.x)
            plaetze = []
            for i in range(n):
                q = p0 + quer * (i - (n - 1) / 2.0) * 34.0
                plaetze.append((q, q + hin * 300.0))
            t.auftrag = dict(art="halten", ort=pygame.Vector2(p0), ebene=0, wichtig=True,
                             plaetze=plaetze, tempo=None)
            return
        _p, r = self.weg.punkt(max(0.0, gl.s_platz))
        quer = pygame.Vector2(-r.y, r.x)
        # Ein wenig voraus: bis der Trupp den Platz bezieht, ist die Kolonne
        # schon weiter (er ging sonst immer hinterher).
        vor = r * self.tempo * 0.6
        plaetze = []
        for i in range(n):
            seite = 1.0 if i % 2 == 0 else -1.0
            if gl.rolle == "flanke":
                q = p0 + vor - r * (i - (n - 1) / 2.0) * 36.0
                blick = q + quer * (300.0 if gl.seite > 0 else -300.0)
            else:
                q = p0 + vor + quer * seite * KO["trupp_quer"] * self.breite - r * (i // 2) * 34.0
                blick = q + quer * seite * 300.0 + r * 120.0
            plaetze.append((q, blick))
        lauf = K.SPIELER["tempo"]
        tempo = max(0.4, min(1.0, (self.tempo + 30.0) / max(1.0, lauf)))
        t.auftrag = dict(art="halten", ort=pygame.Vector2(p0), ebene=0,
                         wichtig=self.form in ("halt", "kontakt"), plaetze=plaetze, tempo=tempo)

    # ══════════════════════════════════════════════════════════════
    # Was die Fahrzeuge fragen (bots.py)
    # ══════════════════════════════════════════════════════════════
    def fahrauftrag(self, b) -> dict:
        """Fuer den Fahrer: wohin (Ort), wie schnell hoechstens (Tempo), ob
        er stehen soll und wohin die Nase zeigt. `frei`: der Ort liegt
        abseits der Route - der Fahrer sucht den Weg selbst (Wegenetz)."""
        gl = b.kolonne
        platz = gl.platz if gl.platz is not None else pygame.Vector2(b.pos)
        eilig = KO["tempo_eilig"] + KO["aufholen"]
        if self.form == "igel" and self.igel is not None and gl.auftrag == "marsch":
            # Weit hinter dem Igel: auf der Strasse aufschliessen, erst nahe
            # am Igel frei zum Platz. Ueber das Wegenetz nahm der Raketenwerfer
            # sonst einen Umweg querfeldein und blieb dort haengen. (Wer davor
            # steht, auf der Strasse wenden lassen war schlechter: er stand
            # dabei der Kolonne im Weg.)
            s, ab = self.weg.projektion(b.pos, gl.s if gl.s > 0 else -1.0, 6)
            if ab > 150.0:
                s, ab = self.weg.projektion(b.pos)
            s_igel = self.weg.projektion(self.igel["mitte"])[0]
            if ab < KO["igel_strasse_quer"] and s < s_igel - KO["igel_strasse"]:
                gl.s, gl.quer_ab = s, ab
                p, r = self.weg.punkt(min(self.weg.laenge, s + 120.0))
                return dict(ort=p, tempo=eilig, halten=False, blick=None, frei=False)
        if gl.auftrag in ("stoss", "jagd", "verfolgung") or self.form in ("igel", "depot") \
                or gl.s_platz > self.weg.laenge:
            d = b.pos.distance_to(platz)
            halten = d < KO["platz_nah"] * 1.5 or (gl.auftrag == "stoss" and d < 260.0)
            return dict(ort=platz, tempo=eilig, halten=halten, blick=gl.blick, frei=True)
        s, ab = self.weg.projektion(b.pos, gl.s if gl.s > 0 else -1.0, 6)
        if ab > 150.0:
            s, ab = self.weg.projektion(b.pos)
        gl.s, gl.quer_ab = s, ab
        if ab > 130.0:
            # Weit neben der Route (abgedraengt, vom Umweg zurueck): ueber das Wegenetz hin.
            return dict(ort=self.weg.punkt(min(self.weg.laenge, max(s, gl.s_platz)))[0],
                        tempo=eilig, halten=False, blick=None, frei=True)
        hinten = gl.s_platz - s
        tempo = self.tempo + max(-self.tempo, min(KO["aufholen"], hinten * 0.6))
        if hinten < -30.0:
            tempo = 0.0                     # zu weit vorn: warten, bis der Platz kommt
        stehen = self.tempo < 2.0 and abs(hinten) < KO["platz_nah"] and b.pos.distance_to(platz) < 60.0
        vor = max(48.0, min(150.0, hinten + 48.0))
        p, r = self.weg.punkt(min(self.weg.laenge, s + vor))
        quer = pygame.Vector2(-r.y, r.x)
        ort = p + quer * gl.__dict__.get("seite_jetzt", gl.seite)
        if hinten < KO["platz_nah"] and hinten > -30.0:
            if self.tempo > 2.0:
                # Im Fahren auf einen Punkt vor dem Platz, nicht auf ihn selbst
                # (seit 0.34.205): lag er eine Handbreit neben dem Wagen, schlug
                # der quer ein - in einer Reihe auf den Nachbarn zu, wich ihm
                # aus und fuhr von der Strasse (gesehen: der Spulenwagen im Dorf
                # in einem Autowrack).
                ort = platz + r * KO["platz_vor"]
            else:
                ort = platz if b.pos.distance_to(platz) > 8.0 else ort
        return dict(ort=ort, tempo=tempo, halten=stehen, blick=b.pos + r * 200.0, frei=False)

    def luft_ziel(self, b):
        gl = b.kolonne
        return pygame.Vector2(gl.platz) if gl.platz is not None else self.mitte()

    # ══════════════════════════════════════════════════════════════
    # Fuer Anzeige und Netz
    # ══════════════════════════════════════════════════════════════
    def form_text(self) -> str:
        t = FORMEN.get(self.form, self.form.upper())
        if self.weg is not self.strasse and self.form in ("marsch", "kontakt", "aufgelockert"):
            t += " - " + self.weg_name
        if self.fuehrungslos:
            t = "FÜHRUNGSLOS"
        return t

    def fortschritt(self) -> float:
        """Wie weit der vorderste Zielwagen ist (0..1 der Strecke)."""
        bestes = 0.0
        for gl in self.glieder:
            if gl.ist_ziel and gl.lebt():
                if gl.durch:
                    return 1.0
                bestes = max(bestes, gl.s / max(1.0, self.weg.laenge))
        return max(0.0, min(1.0, bestes))

    def ziele(self) -> list:
        return [gl for gl in self.glieder if gl.ist_ziel]

    def info_zeichnen(self, ziel, zu_bild) -> None:
        """Testmodus INFO (Taste 8): die Route, jeder Platz mit einer Linie
        vom Glied dorthin, die Form am Kopf, die Lage (rote Kreuze), Sperre
        und Igel."""
        from .font import SCHRIFT
        farben = {"spitze": (240, 220, 90), "vorhut": (240, 160, 60), "geleit": (120, 200, 255),
                  "ziel": (255, 90, 200), "flanke": (130, 240, 130), "flak": (200, 200, 255),
                  "reserve": (255, 140, 140), "schwer": (200, 120, 255), "nachhut": (170, 170, 170),
                  "luft": (90, 240, 240)}
        pts = [zu_bild(p) for p in self.weg.p]
        if len(pts) > 1:
            pygame.draw.lines(ziel, (90, 110, 150), False, [(q.x, q.y) for q in pts], 1)
        for gl in self.glieder:
            if not gl.lebt() or gl.platz is None:
                continue
            f = farben.get(gl.rolle, K.C_CREAM)
            q = zu_bild(gl.platz)
            o = gl.ort()
            if o is not None:
                a = zu_bild(o)
                pygame.draw.line(ziel, f, (a.x, a.y), (q.x, q.y), 1)
            pygame.draw.circle(ziel, f, (int(q.x), int(q.y)), 4, 1)
            SCHRIFT.zeichnen(ziel, gl.name()[:12] + ("" if gl.auftrag == "marsch" else " " + gl.auftrag.upper()),
                             int(q.x) + 6, int(q.y) - 3, f, 1)
        # Die Reihen nebeneinander (seit 0.34.205): eine Linie quer durch ihre
        # Plaetze, rosa mit einem Zielwagen darin.
        reihen = {}
        for gl in self.glieder:
            if gl.reihe >= 0 and gl.lebt() and gl.platz is not None and gl.auftrag == "marsch":
                reihen.setdefault(gl.reihe, []).append(gl)
        for nr, liste in reihen.items():
            if len(liste) > 1:
                liste.sort(key=lambda x: x.seite)
                pygame.draw.lines(ziel, (255, 90, 200) if self._reihe_mit_ziel(nr) else (150, 150, 170), False,
                                  [tuple(zu_bild(x.platz)) for x in liste], 1)
        for w, e in self.lage.items():
            q = zu_bild(e["ort"])
            pygame.draw.line(ziel, (255, 70, 60), (q.x - 5, q.y - 5), (q.x + 5, q.y + 5), 2)
            pygame.draw.line(ziel, (255, 70, 60), (q.x - 5, q.y + 5), (q.x + 5, q.y - 5), 2)
        if self.sperre is not None:
            q = zu_bild(self.sperre["ort"])
            pygame.draw.circle(ziel, (255, 160, 40), (int(q.x), int(q.y)), 18, 2)
        if self.igel is not None and self.form == "igel":
            q = zu_bild(self.igel["mitte"])
            pygame.draw.circle(ziel, (255, 230, 120), (int(q.x), int(q.y)), 10, 1)
        kopf = zu_bild(self.weg.punkt(min(self.kopf, self.weg.laenge))[0])
        spur = self._spur()
        reihen_text = "IN REIHEN" if spur > 0.97 else ("EINE SPUR" if spur < 0.03 else "EINFÄDELN %d%%" % int(spur * 100))
        text = "%s  %d PX/S  DEHNUNG %.2f  %s" % (self.form_text(), int(self.tempo), self.dehnung, reihen_text)
        SCHRIFT.zeichnen(ziel, text, int(kopf.x), int(kopf.y) - 22, (255, 236, 160), 1, ausrichtung="mitte")
        if self.form_grund:
            SCHRIFT.zeichnen(ziel, self.form_grund, int(kopf.x), int(kopf.y) - 13, (255, 200, 160), 1,
                             ausrichtung="mitte")
