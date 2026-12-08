"""
DUSTFRONT - STELLUNG: Koop-Verteidigung einer Festung (seit 0.34.173)
====================================================================

Gewuenscht: *"Koop-Modi, wo man zum Beispiel eine Base, die du komplett
selber aufbaust, gegen Wellen an GOAP-Bots verteidigen soll."*

* Alle Menschen sind ROT, dazu ein paar Bot-Kameraden (K.STELLUNG
  kameraden). Die Karte (`karten/stellung.txt`) hat eine Festung mit dem
  Punkt KOMMANDOSTAND. Faellt er an BLAU, ist die Runde verloren.
* BLAU kommt nur in Wellen: GOAP-Soldaten, die nicht wiederkommen
  (`verstaerkung`), von den Lagern am Rand. Spaeter Fahrzeuge mit Fahrer,
  Mechs am Schirm und Fallschirmjaeger hinter der Mauer. Wo sie hinlaufen,
  plant die Front (front.py) - die Punkte der Karte gehoeren am Anfang ROT,
  also greift BLAU sie an.
* Zwischen den Wellen ist Bauzeit. In der Nachschubtafel gibt es dann die
  Gruppe BAUEN: Sandsackwall, Mauer ausbessern, MG-Nest (`stellung_bauen`).
  Was die Angreifer sprengen (Zerstoerung, zerstoerung.py), kann man so
  wieder schliessen.
* Die Zerstoerung macht keine Probleme: der Kommandostand ist ein Punkt,
  keine Kachel - er bricht nicht. Gebaut wird nur ueber
  `welt.kachel_aendern` (Netz, Wege, Kartenbild stimmen dann), nie auf
  jemandem. Jede Runde setzt die Karte zurueck (`kacheln_zuruecksetzen`).

Gerechnet wird beim Gastgeber; der Gast bekommt Welle, Phase und Restzeit
mit der Schlacht-Meldung (`st`) und zeichnet daraus die Anzeige.
"""

from __future__ import annotations

import math

import pygame

from . import config as K

T = K.STELLUNG


class StellungTeil:
    """Was das Gefecht fuer STELLUNG tut. Ein Anteil wie SchlachtTeil."""

    @property
    def stellung(self) -> bool:
        return bool(getattr(self, "regeln", {}).get("stellung")) and not self.in_lobby

    # ---- Aufbau ---------------------------------------------------------------
    def stellung_anlegen(self) -> None:
        """Zu Rundenbeginn: Bauzeit, Welle 0, alle Punkte gehoeren ROT."""
        self.st_welle = 0
        self.st_phase = "bau"
        self.st_rest = float(T["erste_bau"]) * self._st_stufe("zeit")
        self.st_plan = []
        self.st_schub_rest = 0.0
        self.st_zeit = 0.0
        self.welle = 0
        for p in self.front_punkte():
            p.stand, p.besitzer = -1.0, 0

    def _st_stufe(self, wert: str) -> float:
        """Ein Faktor der Schwierigkeit (K.SCHWIERIGKEIT, seit 0.34.179)."""
        s = getattr(self, "stufe", None) or K.SCHWIERIGKEIT[K.SCHWIERIGKEIT_VORGABE]
        return float(s.get(wert, 1.0))

    def kommandostand(self):
        """Der Punkt, der nicht fallen darf (oder der erste, wenn die Karte
        keinen so nennt)."""
        punkte = self.front_punkte()
        for p in punkte:
            if p.name.upper() == T["kommandostand"]:
                return p
        return punkte[0] if punkte else None

    def stellung_menschen(self) -> list:
        return [k for k in self.kaempfer.values() if not getattr(k, "ist_bot", False)]

    def stellung_feinde(self) -> list:
        """Wer von der Welle noch kaempft (lebt oder liegt)."""
        return [k for k in self.kaempfer.values()
                if getattr(k, "st_welle", False) and k.lebt]

    def _stellung_unterwegs(self) -> int:
        """Abwuerfe der Welle, die noch nicht gelandet sind."""
        zonen = sum(1 for z in getattr(self, "dropzonen", ())
                    if getattr(z, "st_welle", False) and z.fahrzeug is None)
        return zonen

    # ---- Schritt (Gastgeber) ------------------------------------------------------
    def stellung_schritt(self, dt: float) -> None:
        if not self.stellung or not self.ist_gastgeber or self.vorbei:
            return
        if not hasattr(self, "st_phase"):
            self.stellung_anlegen()
        ks = self.kommandostand()
        if ks is not None and ks.besitzer == 1:
            self._stellung_ende(False)
            return
        if self.st_phase == "bau":
            self.st_rest -= dt
            if self.st_rest <= 0.0:
                self._welle_los()
            return
        self.st_zeit += dt
        self._stellung_nachschub(dt)
        feinde = self.stellung_feinde()
        if not self.st_plan and not feinde and not self._stellung_unterwegs():
            if self.st_welle >= T["wellen"]:
                self._stellung_ende(True)
            else:
                self._welle_gehalten()
            return
        if self.st_zeit > T["frist"] and not self.st_plan and len(feinde) <= T["frist_rest"]:
            # Wer sich nach so langer Zeit irgendwo festgelaufen hat, haelt die
            # Runde nicht auf (die Welle gilt dann als gehalten).
            for k in feinde:
                self._bot_weg(k)

    def _welle_los(self) -> None:
        self.st_welle += 1
        self.welle = self.st_welle
        self.st_phase = "welle"
        self.st_zeit = 0.0
        w = self.st_welle
        menschen = max(1, len(self.stellung_menschen()))
        n = int((T["grund"] + T["je_welle"] * (w - 1)) * (1.0 + T["je_spieler"] * (menschen - 1))
                * self._st_stufe("anzahl"))           # Schwierigkeit (seit 0.34.179)
        self.st_plan = ["soldat"] * max(1, min(T["hoechstens"], n))
        # Fahrzeuge zuerst: sie brauchen am laengsten bis zur Festung.
        self.st_plan = ["fz:" + a for a in T["fahrzeuge"].get(w, ())] + self.st_plan
        self.st_plan.reverse()                 # pop() nimmt von hinten
        for art in T["mechs"].get(w, ()):
            self._stellung_abwurf(art)
        # Truppenkapseln (seit 0.34.183 statt Fallschirmjaegern): ihre Bots
        # gehoeren zur Welle; bis sie gelandet ist, zaehlt ihre Zone als unterwegs.
        for _ in range(T["kapseln"].get(w, 0)):
            punkt = self.stellung_landeplatz()
            if punkt is not None:
                self.truppenkapsel_rufen(punkt, 1, st_welle=True)
        self.st_schub_rest = 0.0
        self.welt.klang("rundenstart", 0.8)
        self._meldung = "WELLE %d VON %d" % (w, T["wellen"])
        self._meldung_rest = 3.0

    def _welle_gehalten(self) -> None:
        self.st_phase = "bau"
        self.st_rest = float(T["bau"]) * self._st_stufe("zeit")
        bonus = T["bonus"] + T["bonus_je_welle"] * (self.st_welle - 1)
        for k in self.kaempfer.values():
            if k.am_boden:
                k.aufhelfen()
            if not getattr(k, "ist_bot", False) and k.team == 0:
                self.schlacht_punkte(k, bonus, "WELLE GEHALTEN")
        self.welt.klang("aufheben", 0.9)
        self._meldung = "WELLE %d GEHALTEN - BAUZEIT" % self.st_welle
        self._meldung_rest = 3.0

    def _stellung_ende(self, gehalten: bool) -> None:
        self.sieger_team = 0 if gehalten else 1
        self.welle = self.st_welle
        self._runde_beenden(gewonnen=gehalten)

    def _stellung_nachschub(self, dt: float) -> None:
        """Schickt die naechsten Soldaten oder Fahrzeuge der Welle los."""
        if not self.st_plan:
            return
        self.st_schub_rest -= dt
        lebende = len(self.stellung_feinde())
        if self.st_schub_rest > 0.0 or lebende >= T["gleichzeitig"]:
            return
        for _ in range(min(T["schub"], T["gleichzeitig"] - lebende)):
            if not self.st_plan:
                break
            was = self.st_plan.pop()
            if was.startswith("fz:"):
                self._stellung_fahrzeug(was[3:])
            else:
                k = self._bot_dazu(1, "goap")
                k.verstaerkung = True
                k.st_welle = True
                k.unverwundbar = 0.0
                stelle = self._stellung_anmarsch()
                if stelle is not None:
                    k.pos.update(stelle)
                    k.vorher.update(stelle)
                    k.ebene = 0
                    # Neu in eine Gruppe der Front, von hier aus geplant (sonst
                    # gilt der Weg ab dem Lager, und er laeuft erst dorthin zurueck)
                    # - die meisten mit dem Kommandostand als Ziel.
                    ziel = self.stellung_ziel(k)
                    ks = self.kommandostand()
                    if ziel is not None and ks is not None and ziel[0].distance_to(ks.pos) < 1.0:
                        k._front_ziel = ("punkt", ks.nr)
                    self.front_eingestiegen(k)
                # Zu Fuss: Fahrzeuge bringt die Welle selbst mit (sonst kaperten
                # sie den Trosswagen der Festung).
                k.darf_fahren = False
        self.st_schub_rest = T["schub_pause"]

    def stellung_ziel(self, k):
        """Wohin ein Soldat der Welle zu Fuss zieht, wenn er niemanden sieht
        (seit 0.34.181): die meisten zum Kommandostand, jeder `vorposten_jeder`.
        zu einem Vorposten, den ROT noch haelt. Vorher zogen alle zum naechsten
        Punkt der Front - den Vorposten seitlich -, und an der Festung kam lange
        keiner an (gemeldet: "es kommen lange keine Gegner")."""
        ks = self.kommandostand()
        if ks is None:
            return None
        posten = [p for p in self.front_punkte() if p is not ks and p.besitzer != 1]
        if posten and k.nummer % T["vorposten_jeder"] == 0:
            p = min(posten, key=lambda p: p.pos.distance_squared_to(k.pos))
            return pygame.Vector2(p.pos), 0
        return pygame.Vector2(ks.pos), 0

    def _stellung_anmarsch(self):
        """Wo ein Soldat der Welle auftaucht (seit 0.34.181): auf dem Weg vom
        Lager zur Festung, `anmarsch` vom Kommandostand, ausser Sicht der
        Menschen. Gemeldet: "es kommen lange keine Gegner, das bockt nicht" -
        vom Lager am Kartenrand liefen sie ueber eine halbe Minute, nach
        35 s Bauzeit sah man in der ersten Minute keinen. None: wie bisher am
        Lager."""
        ks = self.kommandostand()
        if ks is None:
            return None
        lager = self._stellung_lager()
        hin = lager - ks.pos
        if hin.length() < T["anmarsch"] + 100.0:
            return None
        hin.scale_to_length(1.0)
        quer = pygame.Vector2(-hin.y, hin.x)
        wege = self.welt.wege
        menschen = [k for k in self.stellung_menschen() if k.lebt]
        rnd = self._bot_rnd
        for _ in range(40):
            p = ks.pos + hin * (T["anmarsch"] + rnd.uniform(0.0, 250.0)) + quer * rnd.uniform(-350.0, 350.0)
            if not self.welt.frei(p, 14.0, 0):
                continue
            if wege is not None and wege.gebiet_bei(0, p) != wege.gebiet_bei(0, lager):
                continue
            if any(m.pos.distance_to(p) < 420.0 or (m.pos.distance_to(p) < 900.0
                                                     and self.welt.sicht_frei(m.pos, p, 0))
                   for m in menschen):
                continue
            return p
        return None

    # ---- Fahrzeuge und Abwuerfe der Welle -----------------------------------------
    def _stellung_lager(self):
        """Ein Lager von BLAU (zufaellig), oder der rechte Rand."""
        basen = self.front_basen(1)
        if basen:
            return pygame.Vector2(self._bot_rnd.choice(basen).pos)
        e = self.welt.ebene(0)
        return pygame.Vector2(e.pixel_breite - 200.0, e.pixel_hoehe / 2.0)

    def _stellung_fahrzeug(self, art: str):
        """Ein Fahrzeug von BLAU mit Fahrer an einem Lager."""
        from . import fahrzeug as fahrzeug_modul
        lager = self._stellung_lager()
        ziel = self.kommandostand()
        hin = (ziel.pos - lager) if ziel is not None else pygame.Vector2(-1, 0)
        winkel = math.degrees(math.atan2(hin.y, hin.x))
        stelle = self._freie_stelle(lager, 46.0, 360.0)
        if stelle is None:
            return None
        b = fahrzeug_modul.neu(art, stelle, 0, winkel)
        self.welt.dazu(b)
        if hasattr(b, "aufbau"):
            b.aufbau = b.winkel
        b.start = (pygame.Vector2(stelle), 0, winkel)
        b.basis_team = 1
        b.gekauft = True
        self.fahrzeuge.append(b)
        k = self.bot_ans_steuer(b, 1)
        k.st_welle = True
        return b

    def _stellung_abwurf(self, art: str) -> None:
        """Ein Mech (oder Wagen) von BLAU am Schirm nahe der Festung."""
        from .schlacht import Dropzone
        punkt = self.stellung_landeplatz()
        if punkt is None:
            return
        ks = self.kommandostand()
        hin = (ks.pos - punkt) if ks is not None else pygame.Vector2(-1, 0)
        zone = Dropzone(punkt, 1, art, math.degrees(math.atan2(hin.y, hin.x)), einmalig=True)
        zone.rest = K.SCHLACHT["abwurf"]["vorlauf_kauf"]
        zone.st_welle = True
        self.dropzonen.append(zone)

    def stellung_landeplatz(self):
        """Eine freie Stelle in `abwurf_weite` um den Kommandostand, auf der
        Seite der Lager (nicht hinter der Festung)."""
        ks = self.kommandostand()
        if ks is None:
            return None
        lager = self._stellung_lager()
        grund = math.degrees(math.atan2(lager.y - ks.pos.y, lager.x - ks.pos.x))
        e = self.welt.ebene(0)
        for _ in range(60):
            w = grund + self._bot_rnd.uniform(-70.0, 70.0)
            d = self._bot_rnd.uniform(*T["abwurf_weite"])
            p = ks.pos + pygame.Vector2(d, 0).rotate(w)
            if not (80 < p.x < e.pixel_breite - 80 and 80 < p.y < e.pixel_hoehe - 80):
                continue
            if self.welt.frei(p, 40.0, 0) and e.begehbar(int(p.x // K.TILE), int(p.y // K.TILE)):
                return p
        return None

    def _freie_stelle(self, um, radius: float, weite: float):
        """Ein freier Platz fuer etwas mit `radius` in `weite` um `um`."""
        for r in range(0, int(weite) + 1, 24):
            n = max(1, r // 12)
            for i in range(n):
                p = um + pygame.Vector2(r, 0).rotate(360.0 * i / n + 13.0 * r)
                if not self.welt.frei(p, radius, 0):
                    continue
                if any(getattr(b, "lebt", True) and not getattr(b, "kaputt", False)
                       and b.pos.distance_to(p) < radius * 2.2 for b in self.fahrzeuge):
                    continue
                return p
        return None

    # ---- Bauen (Nachschub, Gruppe BAUEN) --------------------------------------------
    def stellung_bau_pruefen(self, k, was: str, punkt) -> str:
        """Leer, wenn der Bau hier geht - sonst warum nicht."""
        if not self.stellung:
            return "NUR IN STELLUNG"
        if self.__dict__.get("st_phase") != "bau":
            return "NUR IN DER BAUZEIT"
        ks = self.kommandostand()
        if ks is not None and punkt.distance_to(ks.pos) > T["bau_weite"]:
            return "ZU WEIT VON DER FESTUNG"
        if was == "bau_sandsack" and not self._sandsack_stellen(punkt):
            return "KEIN PLATZ FÜR SANDSÄCKE"
        if was == "bau_ausbessern" and not self._ausbessern_stellen(punkt):
            return "HIER IST NICHTS KAPUTT"
        if was == "bau_mg" and not self.welt.frei(punkt, 12.0, 0):
            return "KEIN PLATZ"
        return ""

    def _belegt(self, tx: int, ty: int) -> bool:
        """Steht jemand oder etwas auf dieser Kachel (dann wird dort nicht gebaut)?"""
        mitte = pygame.Vector2((tx + 0.5) * K.TILE, (ty + 0.5) * K.TILE)
        for w in self.welt.nahe(mitte, K.TILE * 1.5, 0):
            if not getattr(w, "lebt", False) or getattr(w, "fraktion", "") == "geschoss":
                continue
            if w.pos.distance_to(mitte) < K.TILE * 0.5 + getattr(w, "radius", 8.0) + 4.0:
                return True
        for b in getattr(self, "fahrzeuge", ()):
            if not getattr(b, "kaputt", False) and b.pos.distance_to(mitte) < K.TILE * 1.6:
                return True
        ks = self.kommandostand()
        return ks is not None and ks.pos.distance_to(mitte) < K.TILE * 2.0

    def _sandsack_stellen(self, punkt) -> list:
        """Die Kacheln fuer einen Wall quer zur Richtung Festung -> Klick."""
        e = self.welt.ebene(0)
        ks = self.kommandostand()
        weg = (punkt - ks.pos) if ks is not None else pygame.Vector2(1, 0)
        quer_x = abs(weg.x) >= abs(weg.y)          # Feind kommt von der Seite: Wall senkrecht
        tx0, ty0 = int(punkt.x // K.TILE), int(punkt.y // K.TILE)
        n = T["sandsack_laenge"]
        raus = []
        for i in range(-(n // 2), n - n // 2):
            tx, ty = (tx0, ty0 + i) if quer_x else (tx0 + i, ty0)
            kachel = e.kachel(tx, ty)
            if (kachel == K.SANDSACK or not e.begehbar(tx, ty)
                    or K.KACHELN[kachel].get("treppe") is not None or self._belegt(tx, ty)):
                continue
            raus.append((tx, ty))
        return raus

    def _ausbessern_stellen(self, punkt) -> list:
        """Was um den Klick zerstoert wurde und wieder hin kann: [(tx, ty, alt)]."""
        e = self.welt.ebene(0)
        weite2 = T["ausbessern_weite"] ** 2
        raus = {}
        for ebene, tx, ty, _neu, alt in self.welt.kachel_log:
            if ebene != 0 or alt not in (K.WAND, K.SANDSACK, K.HOLZKISTE):
                continue
            mitte = pygame.Vector2((tx + 0.5) * K.TILE, (ty + 0.5) * K.TILE)
            if mitte.distance_squared_to(punkt) > weite2:
                continue
            if not e.begehbar(tx, ty) or self._belegt(tx, ty):
                continue
            # Die aelteste Fassung zaehlt (wie auf der Karte).
            raus.setdefault((tx, ty), alt)
        return [(tx, ty, alt) for (tx, ty), alt in raus.items()]

    def stellung_bauen(self, k, was: str, punkt) -> None:
        """Beim Gastgeber, nach bestandener Pruefung und bezahlt."""
        from .entities import wolke
        if was == "bau_sandsack":
            for tx, ty in self._sandsack_stellen(punkt):
                self.welt.kachel_aendern(0, tx, ty, K.SANDSACK)
            self.welt.klang("sand_bruch", 0.6, pygame.Vector2(punkt), 0)
        elif was == "bau_ausbessern":
            for tx, ty, alt in self._ausbessern_stellen(punkt):
                self.welt.kachel_aendern(0, tx, ty, alt)
                wolke(self.welt, pygame.Vector2((tx + 0.5) * K.TILE, (ty + 0.5) * K.TILE), 6, 60, 0.5,
                      K.C_SAND_KORN, 0, 2, "bodenstaub")
            self.welt.klang("buggy_tuer", 0.7, pygame.Vector2(punkt), 0)
        elif was == "bau_mg":
            from .ausruestung import Geschuetz
            g = Geschuetz(pygame.Vector2(punkt), 0, k.fraktion)
            g.besitzer = k
            self.welt.dazu(g)
            self.welt.klang("buggy_tuer", 0.7, pygame.Vector2(punkt), 0)

    # ---- Netz -------------------------------------------------------------------------
    def stellung_meldung(self) -> list:
        if not self.stellung or not hasattr(self, "st_phase"):
            return []
        return [self.st_welle, 1 if self.st_phase == "bau" else 0, round(self.st_rest, 1),
                len(self.stellung_feinde()) + len(self.st_plan)]

    def stellung_uebernehmen(self, m) -> None:
        try:
            welle, bau, rest, offen = m
        except (TypeError, ValueError):
            return
        self.st_welle = self.welle = int(welle)
        self.st_phase = "bau" if bau else "welle"
        self.st_rest = float(rest)
        self.st_offen = int(offen)

    # ---- Anzeige ------------------------------------------------------------------------
    def stellung_text(self) -> str:
        """Was oben steht: Welle, Bauzeit oder wie viele noch kommen."""
        if not self.stellung or not hasattr(self, "st_phase"):
            return ""
        if self.st_phase == "bau":
            naechste = self.st_welle + 1
            return "BAUZEIT  -  WELLE %d VON %d IN %d S  [TAB] BAUEN" % (
                naechste, T["wellen"], max(0, int(math.ceil(self.st_rest))))
        offen = self.__dict__.get("st_offen")
        if offen is None and self.ist_gastgeber:
            offen = len(self.stellung_feinde()) + len(self.st_plan)
        return "WELLE %d VON %d  -  NOCH %d ANGREIFER" % (self.st_welle, T["wellen"], int(offen or 0))

    def stellung_zeichnen(self, ziel) -> None:
        text = self.stellung_text()
        if not text:
            return
        from .font import SCHRIFT
        breite = SCHRIFT.breite(text, 1) + 16
        # Unter der Leiste der Front (Teampunkte und Buchstaben der Punkte).
        r = pygame.Rect(K.GAME_W // 2 - breite // 2, 48, breite, 13)
        pygame.draw.rect(ziel, (18, 14, 10), r)
        pygame.draw.rect(ziel, K.C_AMBER if self.st_phase == "bau" else (180, 64, 48), r, 1)
        SCHRIFT.zeichnen(ziel, text, K.GAME_W // 2, r.y + 4, K.C_CREAM, 1, ausrichtung="mitte")
