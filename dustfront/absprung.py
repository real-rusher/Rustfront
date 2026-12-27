"""
DUSTFRONT - Absprung in der Hoellenkapsel (seit 0.34.182)
========================================================

Gemeldet: "Der Spawn von Players oder Bots mit Hellpods scheint nicht zu
klappen, das Hellpod spawnt sofort am Boden, und wenn man sich sofort bewegt,
spawnt es sogar neben einem. Man soll erstmal sehen, exakt wie in Helldivers 2,
wie man aus etwas Hoehe mit dem Hellpod auf die Welt faellt, und wie in HD2
auch steuern koennen, und Entities treffen koennen, wobei das Steering auf Orte
und Bereiche, wo das Hellpod nicht richtig treffen kann, deaktiviert ist."

Der Ablauf fuer einen Kaempfer (Mensch oder Bot), alle Zahlen in K.ABSPRUNG:

1. **Fall** (`dauer` Sekunden, `kapsel_rest` zaehlt herunter). Die Kapsel kommt
   aus `hub` Bildpixeln Hoehe, immer schneller. Der Kaempfer steckt darin: man
   sieht ihn nicht, er ist kein Ziel, er tut nichts. `k.pos` ist die Stelle am
   Boden, auf die sie zufaellt - die Kamera folgt ihr.
2. **Lenken** mit W/A/S/D (oder dem Stick): die Stelle wandert mit `lenk_tempo`,
   hoechstens `lenk_weite` weit von dort, wo die Kapsel abgeworfen wurde. Die
   letzten `lenk_aus` Sekunden geht nichts mehr. Wohin sie nicht richtig
   einschlagen kann - Mauer, Fels, tiefes Wasser, Treppe, Kartenrand, eine
   abgeschlossene Ecke ohne Weg -, dorthin laesst sie sich nicht lenken: sie
   gleitet an der Grenze entlang (erst beide Richtungen, dann jede fuer sich).
   Der Gast rechnet das Lenken selbst voraus (wie seine Figur zu Fuss) - es
   reagiert sofort, und der Gastgeber hat dieselbe Rechnung.
3. **Einschlag**: Wer vom anderen Team (Zombies immer) darunter steht, nimmt
   `quetschen` Schaden, Fahrzeuge `fahrzeug`, Funkmasten `mast`. Eigene Leute
   werden zur Seite gestossen. Liegt die Stelle inzwischen unter einem Wagen,
   steigt man daneben aus.
4. **Aussteigen** nach `steckt` Sekunden: die Klappen fliegen ab
   (kapsel.auf), man steht in der offenen Kapsel und ist `schutz` Sekunden
   geschuetzt.

Bots lenken selbst: auf den naechsten Gegner (oder Funkmast) im Bereich, sonst
bleiben sie, wo sie abgeworfen wurden.

Ein Anteil des Gefechts wie SchlachtTeil. Gerechnet beim Gastgeber; der Gast
bekommt `kp` im Spielereintrag (Rest der Fallzeit, Rest im Boden, Abwurfstelle).
"""

from __future__ import annotations

import math
import random

import pygame

from . import config as K
from . import kapsel as kapsel_modul

A = K.ABSPRUNG


def seite_mit_lack(k) -> int:
    """Die Seite von `k` samt dem Lack seiner Kapsel (Demo-Shop, seit 0.34.224)."""
    return kapsel_modul.mit_lack(k.team, k.__dict__.get("zier_lack", ""))


def im_absprung(w) -> bool:
    """Faellt `w` gerade in einer Kapsel oder steckt noch darin?"""
    return getattr(w, "kapsel_rest", 0.0) > 0.0 or getattr(w, "kapsel_steckt", 0.0) > 0.0


def hub(rest: float) -> float:
    """So hoch (Bildpixel) ist die Kapsel, wenn sie noch `rest` Sekunden faellt:
    aus der Ruhe immer schneller, am Ende `hub * kurve / dauer` Bildpixel je
    Sekunde (seit 0.34.183 - vorher kroch sie 70 Pixel in 3,2 s herab)."""
    u = 1.0 - max(0.0, min(1.0, float(rest) / A["dauer"]))      # Anteil der Fallzeit, der vorbei ist
    return A["hub"] * max(0.0, 1.0 - u ** A["kurve"])


def huelle_an(k) -> None:
    """Die Kapsel steht am Boden: sie haelt Kugeln auf (seit 0.34.183, gemeldet:
    "keine Hitbox, Schuesse gehen durch, wenn sie kurz am Boden steht"). Der
    Kaempfer darin wird so gross wie sie und klingt wie Metall; Schaden nimmt
    er keinen (unverwundbar laeuft bis nach dem Aussteigen)."""
    if "_kp_radius" not in k.__dict__:
        k._kp_radius = k.radius
        k._kp_art = k.__dict__.get("treffer_art")
    k.radius = max(float(k._kp_radius), A["huelle"])
    k.treffer_art = "metall"
    k.trefferbar = True


def huelle_weg(k) -> None:
    """Ausgestiegen (oder gestorben): wieder so gross wie vorher."""
    if "_kp_radius" in k.__dict__:
        k.radius = k.__dict__.pop("_kp_radius")
        art = k.__dict__.pop("_kp_art", None)
        if art is None:
            k.__dict__.pop("treffer_art", None)
        else:
            k.treffer_art = art


class AbsprungTeil:
    """Was das Gefecht fuer den Absprung in der Kapsel tut."""

    # ---- Wo sie einschlagen kann (Gastgeber und Gast rechnen gleich) -------------
    def kapsel_platz_ok(self, p) -> bool:
        """Kann die Kapsel hier richtig einschlagen? Nur nach den Kacheln (die hat
        der Gast genauso) - Wagen und Leute darunter trifft sie."""
        welt = self.welt
        e0 = welt.ebene(0)
        rand = A["rand"]
        if not (rand <= p.x < e0.pixel_breite - rand and rand <= p.y < e0.pixel_hoehe - rand):
            return False
        eb = welt.oberste_ebene(p)
        e = welt.ebene(eb)
        tx, ty = int(p.x // K.TILE), int(p.y // K.TILE)
        if not e.begehbar(tx, ty):
            return False
        if e.daten(tx, ty).get("treppe") is not None:
            return False
        if welt.tief(p, eb):
            return False
        if not welt.frei(p, A["platz_radius"], eb):
            return False
        wege = welt.wege
        if wege is not None and wege.gebiet_bei(eb, p) < 0:
            return False
        return True

    def kapsel_lenken(self, p, start, will, rest: float, dt: float):
        """Ein Schritt Lenken: die neue Stelle am Boden (oder die alte, wenn es
        dorthin nicht geht)."""
        p = pygame.Vector2(p)
        if rest <= A["lenk_aus"] or will is None:
            return p
        w = pygame.Vector2(will)
        if w.length_squared() < 0.01:
            return p
        if w.length_squared() > 1.0:
            w.normalize_ip()
        neu = p + w * A["lenk_tempo"] * dt
        for kand in (neu, pygame.Vector2(neu.x, p.y), pygame.Vector2(p.x, neu.y)):
            if kand.distance_squared_to(p) < 1e-6:
                continue
            weg = kand - start
            if weg.length() > A["lenk_weite"]:
                kand = start + weg.normalize() * A["lenk_weite"]   # am Rand entlang
                if kand.distance_squared_to(p) < 1e-6:
                    continue
            if self.kapsel_platz_ok(kand):
                return kand
        return p

    def _kapsel_freie_stelle(self, um):
        """Die naechste Stelle um `um`, an der sie einschlagen kann - oder None."""
        um = pygame.Vector2(um)
        if self.kapsel_platz_ok(um):
            return um
        for r in range(12, int(A["suche_weit"]) + 1, 12):
            teile = max(8, int(2 * math.pi * r / 12))
            for i in range(teile):
                q = um + pygame.Vector2(r, 0).rotate(360.0 * i / teile)
                if self.kapsel_platz_ok(q):
                    return q
        return None

    # ---- Start (Gastgeber) ---------------------------------------------------
    def absprung_starten(self, k, ziel) -> bool:
        """`k` faellt in einer Kapsel auf `ziel` zu (oder die naechste Stelle,
        an der sie einschlagen kann). False: nirgends Platz - dann wie bisher."""
        stelle = self._kapsel_freie_stelle(ziel)
        if stelle is None:
            return False
        self._fahrzeug_loesen(k)
        k.pos.update(stelle)
        if hasattr(k, "vorher"):
            k.vorher.update(stelle)
        k.ebene = self.welt.oberste_ebene(stelle)
        k.kapsel_start = pygame.Vector2(stelle)
        k.kapsel_rest = float(A["dauer"])
        k.kapsel_steckt = 0.0
        huelle_weg(k)
        k.kapsel_will = pygame.Vector2(0, 0)
        k.kapsel_winkel = random.Random(k.nummer * 31 + int(self.welt.zeit * 10)).uniform(0.0, 360.0)
        k.trefferbar = False
        k.schiebbar = False
        k.unverwundbar = max(getattr(k, "unverwundbar", 0.0), A["dauer"] + A["steckt"] + A["schutz"])
        k.will.update(0, 0)
        k.tempo.update(0, 0)
        k.feuert = k.zielt = False
        k.kapsel_bot_ziel = self._kapsel_bot_ziel(k) if getattr(k, "ist_bot", False) else None
        self.welt.klang("anflug", 0.7, pygame.Vector2(stelle), int(k.ebene))
        return True

    def _kapsel_bot_ziel(self, k):
        """Wohin ein Bot lenkt: der naechste Gegner (oder Funkmast der anderen)
        im Bereich der Kapsel - sonst nirgends hin."""
        start = k.kapsel_start
        beste, weite = None, A["lenk_weite"] + 40.0
        for w in self.kaempfer.values():
            if w is k or not w.lebt or im_absprung(w) or getattr(w, "am_boden", False):
                continue
            if self.mit_teams and w.team == k.team:
                continue
            d = w.pos.distance_to(start)
            if d < weite:
                beste, weite = pygame.Vector2(w.pos), d
        for m in self.welt.__dict__.get("bot_ziele", ()):
            if m.lebt and getattr(m, "team", -1) != k.team:
                d = m.pos.distance_to(start)
                if d < weite:
                    beste, weite = pygame.Vector2(m.pos), d
        return beste

    # ---- Eingabe (Gastgeber) -----------------------------------------------------
    def absprung_eingabe(self, k, ein: dict) -> bool:
        """In der Kapsel lenkt W/A/S/D, sonst geht nichts. True: die Eingabe ist
        damit erledigt."""
        if not im_absprung(k):
            return False
        try:
            will = pygame.Vector2(float(ein["will"][0]), float(ein["will"][1]))
        except (KeyError, TypeError, ValueError, IndexError):
            will = pygame.Vector2(0, 0)
        if will.length_squared() > 1.0:
            will.normalize_ip()
        k.kapsel_will = will
        k.will.update(0, 0)
        k.tempo.update(0, 0)
        k.feuert = k.zielt = False
        try:
            k.ziel = pygame.Vector2(float(ein["ziel"][0]), float(ein["ziel"][1]))
        except (KeyError, TypeError, ValueError, IndexError):
            pass
        return True

    # ---- Schritt (Gastgeber) -------------------------------------------------------
    def absprung_schritt(self, dt: float) -> None:
        self.absprung_kamera()
        for k in list(self.kaempfer.values()):
            if not im_absprung(k):
                continue
            if "tk_ort" in k.__dict__:
                continue                    # sitzt in einer Truppenkapsel (seit 0.34.186, truppenkapsel.py)
            if not k.lebt:
                k.kapsel_rest = k.kapsel_steckt = 0.0
                huelle_weg(k)
                k.trefferbar = True
                k.schiebbar = True
                continue
            k.will.update(0, 0)
            k.tempo.update(0, 0)
            k.feuert = k.zielt = False
            if k.kapsel_rest > 0.0:
                if hasattr(k, "vorher"):
                    k.vorher.update(k.pos)
                will = k.__dict__.get("kapsel_will")
                ziel = k.__dict__.get("kapsel_bot_ziel")
                if getattr(k, "ist_bot", False):
                    will = None
                    if ziel is not None and ziel.distance_to(k.pos) > 6.0:
                        will = (ziel - k.pos).normalize()
                neu = self.kapsel_lenken(k.pos, k.kapsel_start, will, k.kapsel_rest, dt)
                k.pos.update(neu)
                k.ebene = self.welt.oberste_ebene(neu)
                k.kapsel_rest = max(0.0, k.kapsel_rest - dt)
                if k.kapsel_rest <= 0.0:
                    self._kapsel_einschlag(k)
                continue
            k.kapsel_steckt = max(0.0, k.kapsel_steckt - dt)
            if hasattr(k, "vorher"):
                k.vorher.update(k.pos)
            if k.kapsel_steckt <= 0.0:
                code = kapsel_modul.kodieren(A["laenge"], seite_mit_lack(k), k.kapsel_winkel)
                self.welt.explosion(pygame.Vector2(k.pos), int(k.ebene), code, "hoellenkapsel_auf")
                huelle_weg(k)
                k.trefferbar = True
                k.schiebbar = True
                k.unverwundbar = max(getattr(k, "unverwundbar", 0.0), A["schutz"])

    def _kapsel_einschlag(self, k) -> None:
        stelle = self._kapsel_freie_stelle(k.pos) or pygame.Vector2(k.pos)
        k.pos.update(stelle)
        if hasattr(k, "vorher"):
            k.vorher.update(stelle)
        ebene = self.welt.oberste_ebene(stelle)
        k.ebene = ebene
        code = kapsel_modul.kodieren(A["laenge"], seite_mit_lack(k), k.kapsel_winkel)
        self.welt.explosion(pygame.Vector2(stelle), ebene, code, "hoellenkapsel_einschlag")
        self._kapsel_treffen(k, stelle, ebene)
        k.kapsel_rest = 0.0
        k.kapsel_steckt = float(A["steckt"])
        # Auf einem Wagen gelandet (er ist hineingefahren): daneben aussteigen.
        if hasattr(self, "landeplatz_frei") and not self.landeplatz_frei("mensch", stelle):
            neben = self.freie_landestelle("mensch", stelle)
            if neben is not None:
                k.pos.update(neben)
                if hasattr(k, "vorher"):
                    k.vorher.update(neben)
                k.ebene = self.welt.oberste_ebene(neben)
        huelle_an(k)

    def _kapsel_treffen(self, k, p, ebene: int, werte=None, team=None) -> None:
        """Was unter der Kapsel steht, wenn sie einschlaegt. `werte`: Weite und
        Schaden (treffer_weite, quetschen, fahrzeug, mast) - seit 0.34.186 auch
        die der Truppenkapsel; `team`, wenn `k` fehlt."""
        from .entities import schaden_an
        A_ = A if werte is None else werte
        weite = A_["treffer_weite"]
        team = getattr(k, "team", -1) if team is None else int(team)
        for w in list(self.kaempfer.values()):
            if w is k or not w.lebt or int(w.ebene) != ebene or im_absprung(w):
                continue
            if getattr(w, "im_fahrzeug", False) or getattr(w, "mitfahrt", None) is not None:
                continue                      # der Wagen nimmt den Schlag
            d = w.pos.distance_to(p)
            if d > weite + w.radius:
                continue
            freund = self.mit_teams and team >= 0 and w.team == team
            if freund:
                weg = w.pos - p if d > 0.5 else pygame.Vector2(1, 0).rotate(w.nummer * 77.0)
                ort = p + weg.normalize() * (weite + w.radius + 2.0)
                if self.welt.frei(ort, w.radius, ebene):
                    w.pos.update(ort)
                continue
            schaden_an(w, A_["quetschen"], (w.pos - p) * 4.0, k, "spreng", p)
        # Alles andere, was getroffen werden kann und nicht zur eigenen Seite
        # gehoert: Zombies, Geraete, Drohnen am Boden.
        kaempfer = {id(x) for x in self.kaempfer.values()}
        fraktion = getattr(k, "fraktion", None)
        for w in list(self.welt.wesen):
            if w is k or id(w) in kaempfer or not getattr(w, "lebt", False) or int(getattr(w, "ebene", 0)) != ebene:
                continue
            if (getattr(w, "ist_fahrzeug", False) or getattr(w, "bot_ziel", False)
                    or not getattr(w, "trefferbar", False) or getattr(w, "fraktion", "") in ("geschoss", fraktion)):
                continue
            if w.pos.distance_to(p) <= weite + float(getattr(w, "radius", 10.0)):
                schaden_an(w, A_["quetschen"], (w.pos - p) * 4.0, k, "spreng", p)
        from .fahrzeug import seite_von
        for b in getattr(self, "fahrzeuge", ()):
            if b.kaputt or getattr(b, "nur_bild", False) or int(b.ebene) != ebene or getattr(b, "luft", False):
                continue
            if b.pos.distance_to(p) > weite + float(getattr(b, "huelle_radius", b.radius)):
                continue
            if self.mit_teams and team >= 0 and seite_von(b) == team:
                continue
            schaden_an(b, A_["fahrzeug"], None, k, "spreng", p)
        for m in list(self.welt.__dict__.get("bot_ziele", ())):
            if m.lebt and getattr(m, "team", -1) != team and int(getattr(m, "ebene", 0)) == ebene \
                    and m.pos.distance_to(p) <= weite + getattr(m, "radius", 10.0):
                schaden_an(m, A_["mast"], None, k, "spreng", p)

    # ---- Netz ------------------------------------------------------------------------
    @staticmethod
    def absprung_meldung(k):
        """Fuer den Spielereintrag: [Fall-Rest, Boden-Rest, Abwurf x, y, steht die
        Huelle (huelle_an)?] oder None."""
        if not im_absprung(k):
            return None
        s = k.__dict__.get("kapsel_start") or k.pos
        return [round(k.kapsel_rest, 3), round(getattr(k, "kapsel_steckt", 0.0), 2),
                round(s.x, 1), round(s.y, 1), 1 if "_kp_radius" in k.__dict__ else 0]

    def absprung_uebernehmen(self, k, eintrag: dict) -> None:
        kp = eintrag.get("kp")
        if not isinstance(kp, list) or len(kp) < 4:
            k.kapsel_rest = k.kapsel_steckt = 0.0
            k.__dict__.pop("_kp_wirt", None)
            huelle_weg(k)
            return
        try:
            k.kapsel_rest = max(0.0, min(A["dauer"], float(kp[0])))
            k.kapsel_steckt = max(0.0, min(5.0, float(kp[1])))
            k.kapsel_start = pygame.Vector2(float(kp[2]), float(kp[3]))
            ort = pygame.Vector2(float(eintrag["p"][0]), float(eintrag["p"][1]))
        except (KeyError, TypeError, ValueError, IndexError):
            return
        if len(kp) > 4 and kp[4]:
            huelle_an(k)                   # Schatten so gross wie beim Gastgeber (seit 0.34.234)
        if "kapsel_winkel" not in k.__dict__:
            k.kapsel_winkel = random.Random(k.nummer).uniform(0.0, 360.0)
        try:
            en, ea = int(eintrag["en"]), float(eintrag.get("ea", 0.0))
        except (KeyError, TypeError, ValueError):
            en, ea = None, 0.0
        k._kp_wirt = (ort, en, ea, k.kapsel_rest)

    def absprung_gast_schritt(self, dt: float) -> None:
        """Beim Gast: das eigene Lenken vorausrechnen - vom letzten Stand des
        Gastgebers aus alle Eingaben noch einmal, die er danach bekommt (wie
        der eigene Wagen, gastseite._wagen_abgleich). Sonst kaeme jedes Lenken
        erst einen Hin- und Rueckweg spaeter an."""
        k = self.ich
        if k is None or getattr(k, "kapsel_rest", 0.0) <= 0.0:
            self._kp_ort = None
            return
        stand = k.__dict__.get("_kp_wirt")
        if stand is None:
            return
        ort, en, ea, rest = stand
        p = pygame.Vector2(ort)
        start = k.__dict__.get("kapsel_start") or p
        verlauf = self.__dict__.get("_ein_verlauf") or ()
        if en is not None:
            for e in verlauf:
                if e[0] > en or (e[0] == en and e[1] > ea + K.FIXED_DT * 0.5):
                    p = self.kapsel_lenken(p, start, e[2], rest, K.FIXED_DT)
                    rest -= K.FIXED_DT
        alt = self.__dict__.get("_kp_ort")
        self._kp_ort = p
        k.pos.update(p)
        if hasattr(k, "vorher"):
            k.vorher.update(alt if alt is not None and alt.distance_to(p) < 60.0 else p)
        self.absprung_kamera()

    def absprung_kamera(self) -> None:
        """Beginnt der eigene Absprung weit weg, springt die Kamera hin, statt
        ueber die halbe Karte nachzuziehen - man soll die Kapsel fallen sehen."""
        k = self.ich
        drin = k is not None and getattr(k, "kapsel_rest", 0.0) > 0.0
        war = self.__dict__.get("_kp_kamera", False)
        self._kp_kamera = drin
        kamera = getattr(self, "kamera", None)
        if not drin or war or kamera is None:
            return
        if kamera.pos.distance_to(k.pos) > A["kamera_sprung"]:
            kamera.pos.update(k.pos)
            kamera.vorher.update(k.pos)
            if hasattr(kamera, "_nach_schritt"):
                kamera._nach_schritt.update(k.pos)

    # ---- Zeichnen -----------------------------------------------------------------------
    def absprung_zeichnen(self, ziel, misch: float) -> None:
        """Die fallenden Kapseln (art_kapsel.fall, von oben), dahinter ihre
        Rauchspur aus den letzten Orten, und fuer die eigene der Bereich, in
        den sie sich lenken laesst. In Weltpixeln wie die Abwuerfe."""
        from . import art_kapsel
        ich = self.ich
        zeit = self._zeit_jetzt() if hasattr(self, "_zeit_jetzt") else 0.0
        ecke = self.kamera.ecke
        breite, hoehe = self.kamera.breite, self.kamera.hoehe
        spuren = self.__dict__.setdefault("_kp_spuren", {})
        da = set()
        for k in self.kaempfer.values():
            rest = getattr(k, "kapsel_rest", 0.0)
            if rest <= 0.0 or not k.lebt:
                continue
            da.add(k.nummer)
            vorher = getattr(k, "vorher", k.pos)
            ort = vorher + (k.pos - vorher) * max(0.0, min(1.0, misch))
            anteil = hub(rest) / A["hub"]
            # Die Spur: alle paar Hundertstel ein Ort (Welt), mit seiner Hoehe.
            spur = spuren.get(k.nummer)
            if spur is None or (spur and spur[-1][2] > zeit + 0.5):
                spur = spuren[k.nummer] = []
            if not spur or zeit - spur[-1][2] >= A["spur_takt"]:
                spur.append((pygame.Vector2(ort), anteil, zeit))
                del spur[:-A["spur_laenge"]]
            boden = ort - ecke
            eigen = k is ich
            hub_px = A["hub"] if eigen else A["hub_fremd"]
            if not (-200 < boden.x < breite + 200 and -200 < boden.y < hoehe + hub_px + 100):
                continue
            if eigen:
                start = k.__dict__.get("kapsel_start")
                if start is not None:
                    self._kapsel_bereich(ziel, start - ecke, rest, zeit)
            liste = [((p.x - ecke.x, p.y - ecke.y), an, zeit - t) for p, an, t in spur[:-1]]
            art_kapsel.fall(ziel, (boden.x, boden.y), anteil, A["laenge"], seite_mit_lack(k),
                            k.__dict__.get("kapsel_winkel", 0.0), zeit, liste, eigen=eigen,
                            hub_px=hub_px, person=True, marke_an=not self.__dict__.get("ohne_marken"))
        for n in [n for n in spuren if n not in da]:
            del spuren[n]

    def _kapsel_bereich(self, ziel, mitte, rest: float, zeit: float) -> None:
        """Der Kreis, in den man lenken kann (gestrichelt in der Farbe der
        Seite) - grau, wenn nichts mehr geht."""
        r = int(A["lenk_weite"])
        an = rest > A["lenk_aus"]
        farbe = kapsel_modul.teamfarbe(self.ich.team) if an else (140, 130, 120)
        deck = (90 if an else 45) / 255.0
        mx, my = int(mitte[0]), int(mitte[1])
        rahmen = ziel.get_rect()
        teile = 48
        # Jeder Strich gleich mit dem Boden darunter gemischt (seit 0.34.223) -
        # vorher ging der Kreis je Bild ueber eine neue Flaeche von 884 x 884.
        for i in range(teile):
            w0 = math.radians(i * 360.0 / teile + zeit * 4.0)
            w1 = w0 + math.radians(360.0 / teile * 0.55)
            a = (mx + r * math.cos(w0), my + r * math.sin(w0))
            b = (mx + r * math.cos(w1), my + r * math.sin(w1))
            punkt = (int((a[0] + b[0]) / 2), int((a[1] + b[1]) / 2))
            if not rahmen.collidepoint(punkt):
                continue
            boden = ziel.get_at(punkt)
            pygame.draw.line(ziel, [int(boden[j] + (farbe[j] - boden[j]) * deck) for j in range(3)], a, b, 1)

    def absprung_zoom(self):
        """Wie weit das Bild waehrend des eigenen Falls hinauszoomt (oder None):
        oben weit (man sieht, wohin man lenken kann), zum Einschlag zurueck."""
        k = self.ich
        rest = getattr(k, "kapsel_rest", 0.0) if k is not None else 0.0
        if rest <= 0.0:
            return None
        f = max(0.0, min(1.0, (rest - A["lenk_aus"]) / max(0.01, A["dauer"] - A["lenk_aus"])))
        return 1.0 + (A["zoom"] - 1.0) * f ** 0.7

    def absprung_hinweis(self, ziel) -> None:
        """Oben in der Mitte: was man in der Kapsel tun kann."""
        k = self.ich
        if k is None or not im_absprung(k):
            return
        from .font import SCHRIFT
        rest = getattr(k, "kapsel_rest", 0.0)
        if rest > A["lenk_aus"]:
            text = "HÖLLENKAPSEL  -  [%s%s%s%s] LENKEN  -  %.1f S" % (
                self._tastenname("vor"), self._tastenname("links"), self._tastenname("zurueck"),
                self._tastenname("rechts"), rest)
        elif rest > 0.0:
            text = "AUFSCHLAG!"
        else:
            text = "KAPSEL ÖFFNET ..."
        breite = SCHRIFT.breite(text, 1) + 16
        r = pygame.Rect(K.GAME_W // 2 - breite // 2, 62, breite, 13)
        pygame.draw.rect(ziel, (16, 14, 12), r)
        pygame.draw.rect(ziel, K.C_AMBER, r, 1)
        SCHRIFT.zeichnen(ziel, text, K.GAME_W // 2, r.y + 4, K.C_CREAM, 1, ausrichtung="mitte")
