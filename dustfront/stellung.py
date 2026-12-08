"""
DUSTFRONT - STELLUNG: Koop-Verteidigung eines Lagers (seit 0.34.173)
===================================================================

Gewuenscht: *"Koop-Modi, wo man zum Beispiel eine Base, die du komplett
selber aufbaust, gegen Wellen an GOAP-Bots verteidigen soll."* Seit 0.34.185
neu, gewuenscht: *"ein klarer Bereich zu verteidigen, der auch gut Cover
bietet und wo klar auf der Map markiert Gegner-Drops und Spawns passieren,
wie im Defense Mode in Helldivers ... das Punktesystem fuer diesen Modus
umbauen ... einstellen koennen, ob man Friendly-AI-Support hat."*

* Alle Menschen sind ROT, dazu KI-Verbuendete, wenn die Regel
  KI-UNTERSTUETZUNG an ist (Anzahl einstellbar, bots.py `_bot_fehlen`).
  Die Karte (`karten/stellung.txt`) hat ein Lager - die ZONE im Kopf - mit
  dem Punkt KOMMANDOSTAND. Faellt er an BLAU, ist die Runde verloren.
* BLAU kommt in Wellen, und jede Welle in LANDUNGEN: ein Trupp Soldaten
  wird an einer Landezone der Karte (`landezoneN:`) angekuendigt, mit
  Countdown auf dem Boden, auf Karte und Minikarte und als Pfeil am
  Bildrand, und schlaegt dann in Kapseln ein (absprung.py, wie die
  Spieler). Mechs kommen am Schirm an einer Landezone, Fallschirmjaeger
  ueber einer, Fahrzeuge fahren vom Aufmarsch (Basen von BLAU) los - alles
  vorher angekuendigt. Wer landet, zieht zum Kommandostand.
* Punkte (K.STELLUNG punkte): je Angreifer, mehr fuer den, der vor der
  Mauer faellt; ein ganzer Trupp, der nie ins Lager kam, bringt LANDUNG
  ZERSCHLAGEN; nach der Welle KEIN DURCHBRUCH und OHNE VERLUSTE.
* Zwischen den Wellen ist Bauzeit. In der Nachschubtafel gibt es dann die
  Gruppe BAUEN: Sandsackwall, Mauer ausbessern, MG-Nest (`stellung_bauen`).
  Gebaut wird nur ueber `welt.kachel_aendern` (Netz, Wege, Kartenbild
  stimmen dann), nie auf jemandem. Jede Runde setzt die Karte zurueck.

Gerechnet wird beim Gastgeber; der Gast bekommt Welle, Phase, Restzeit,
die Landungen und ob die Welle durchgebrochen ist mit der Schlacht-Meldung
(`st`). Zone und Landezonen stehen im Kopf der Karte - die hat er selbst.
"""

from __future__ import annotations

import math

import pygame

from . import config as K

T = K.STELLUNG

# Was eine Landung bringt (Netz: als Kuerzel).
TRUPP, MECH, FAHRZEUG, SPRINGER = "t", "m", "f", "s"


def landung_was(l: dict) -> str:
    """Was da landet, fuer Anzeige und Meldung."""
    art, wert = l["art"], str(l["wert"])
    if art == TRUPP:
        return "FEINDLANDUNG"
    if art == SPRINGER:
        return "TRUPPENKAPSEL"           # seit 0.34.186 statt der Fallschirmjaeger
    name = getattr(K, wert.upper(), None)
    name = name.get("name", wert.upper()) if isinstance(name, dict) else wert.upper()
    return ("%s IM ANFLUG" if art == MECH else "%s RÜCKT AN") % name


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
        self.st_landungen = []
        self.st_trupps = {}
        self.st_durchbruch = False
        self.st_tode0 = 0
        self.st_lz_zuletzt = []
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

    # ---- Was die Karte sagt: Zone und Landezonen -------------------------------------
    def _st_kopf(self) -> dict:
        return getattr(self, "karte_kopf", None) or {}

    def stellung_zone(self):
        """Der Bereich, den ROT haelt (Pixel, pygame.Rect), aus `zone:` im Kopf
        der Karte - oder None."""
        kopf = self._st_kopf()
        merk = self.__dict__.get("_st_zone_merk")
        if merk is not None and merk[0] is kopf:
            return merk[1]
        zone = None
        try:
            x0, y0, x1, y1 = (int(v) for v in str(kopf["zone"]).split()[:4])
            zone = pygame.Rect(x0 * K.TILE, y0 * K.TILE, (x1 - x0 + 1) * K.TILE, (y1 - y0 + 1) * K.TILE)
        except (KeyError, TypeError, ValueError):
            pass
        self._st_zone_merk = (kopf, zone)
        return zone

    def stellung_im_lager(self, pos) -> bool:
        """Steht man im Lager? Ohne Zone auf der Karte: nahe am Kommandostand."""
        zone = self.stellung_zone()
        if zone is not None:
            return zone.collidepoint(pos.x, pos.y)
        ks = self.kommandostand()
        return ks is not None and ks.pos.distance_to(pos) < T["bau_weite"] * 0.5

    def stellung_landezonen(self) -> list:
        """[(Mitte in Pixeln, Name)] aus `landezoneN: x y NAME` im Kopf."""
        kopf = self._st_kopf()
        merk = self.__dict__.get("_st_lz_merk")
        if merk is not None and merk[0] is kopf:
            return merk[1]
        raus = []
        for schluessel in sorted((s for s in kopf if s.startswith("landezone")),
                                 key=lambda s: int("0" + "".join(c for c in s if c.isdigit()))):
            try:
                tx, ty, name = str(kopf[schluessel]).split(None, 2)
                raus.append((pygame.Vector2((int(tx) + 0.5) * K.TILE, (int(ty) + 0.5) * K.TILE),
                             name.strip()))
            except (TypeError, ValueError):
                continue
        self._st_lz_merk = (kopf, raus)
        return raus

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
        self.landungen_schritt(dt)
        if self.st_phase == "bau":
            self.st_rest -= dt
            if self.st_rest <= 0.0:
                self._welle_los()
            return
        self.st_zeit += dt
        self._stellung_nachschub(dt)
        self._stellung_wache(dt)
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
        self.st_durchbruch = False
        self.st_tode0 = sum(k.tode for k in self.stellung_menschen())
        w = self.st_welle
        menschen = max(1, len(self.stellung_menschen()))
        n = int((T["grund"] + T["je_welle"] * (w - 1)) * (1.0 + T["je_spieler"] * (menschen - 1))
                * self._st_stufe("anzahl"))           # Schwierigkeit (seit 0.34.179)
        n = max(1, min(T["hoechstens"], n))
        self.st_gesamt = n
        # In Trupps zu `trupp` Mann (der letzte nimmt den Rest).
        trupps = []
        while n > 0:
            g = min(n, self._bot_rnd.randint(*T["trupp"]))
            if 0 < n - g < T["trupp"][0]:
                g = n                                  # kein Trupp aus einem Mann am Ende
            trupps.append("%s:%d" % (TRUPP, g))
            n -= g
        # Fahrzeuge, Mechs und Springer zwischen die Trupps: der erste Trupp
        # kommt zuerst, das Schwere ab dem zweiten.
        schwer = (["%s:%s" % (FAHRZEUG, a) for a in T["fahrzeuge"].get(w, ())]
                  + ["%s:%s" % (MECH, a) for a in T["mechs"].get(w, ())]
                  + ["%s:%d" % (SPRINGER, K.TRUPPENKAPSEL["anzahl"])] * T["kapseln"].get(w, 0))
        plan = trupps[:1]
        rest = trupps[1:]
        while rest or schwer:
            if rest:
                plan.append(rest.pop(0))
            if schwer:
                plan.append(schwer.pop(0))
        self.st_plan = list(reversed(plan))            # pop() nimmt von hinten
        self.st_schub_rest = 0.0
        self.welt.klang("rundenstart", 0.8)
        self._meldung = "WELLE %d VON %d" % (w, T["wellen"])
        self._meldung_rest = 3.0

    def _welle_gehalten(self) -> None:
        self.st_phase = "bau"
        self.st_rest = float(T["bau"]) * self._st_stufe("zeit")
        bonus = T["bonus"] + T["bonus_je_welle"] * (self.st_welle - 1)
        p = T["punkte"]
        ohne_verluste = sum(k.tode for k in self.stellung_menschen()) <= self.st_tode0
        for k in self.kaempfer.values():
            if k.am_boden:
                k.aufhelfen()
        teile = ["WELLE %d GEHALTEN" % self.st_welle]
        if not self.st_durchbruch:
            teile.append("KEIN DURCHBRUCH")
        if ohne_verluste:
            teile.append("OHNE VERLUSTE")
        for k in self.stellung_menschen():
            if k.team != 0:
                continue
            self.schlacht_punkte(k, bonus, "WELLE GEHALTEN")
            if not self.st_durchbruch:
                self.schlacht_punkte(k, p["kein_durchbruch"], "KEIN DURCHBRUCH")
            if ohne_verluste:
                self.schlacht_punkte(k, p["ohne_verluste"], "OHNE VERLUSTE")
        self.st_trupps = {}
        self.welt.klang("aufheben", 0.9)
        self._meldung = "  -  ".join(teile) + "  -  BAUZEIT"
        self._meldung_rest = 4.0

    def _stellung_ende(self, gehalten: bool) -> None:
        self.sieger_team = 0 if gehalten else 1
        self.welle = self.st_welle
        self._runde_beenden(gewonnen=gehalten)

    def _stellung_unterwegs(self) -> int:
        """Was von der Welle noch nicht gelandet ist: angekuendigte Landungen
        und Abwuerfe am Schirm."""
        zonen = sum(1 for z in getattr(self, "dropzonen", ())
                    if getattr(z, "st_welle", False) and z.fahrzeug is None)
        return zonen + sum(1 for l in self.__dict__.get("st_landungen", ()) if l["rest"] > 0 or l["offen"] > 0)

    def _stellung_nachschub(self, dt: float) -> None:
        """Kuendigt die naechste Landung der Welle an - hoechstens
        `landungen_zugleich` auf einmal und nicht mehr Soldaten, als
        `gleichzeitig` auf der Karte sein duerfen."""
        if not self.st_plan:
            return
        self.st_schub_rest -= dt
        if self.st_schub_rest > 0.0:
            return
        angekuendigt = [l for l in self.st_landungen if l["rest"] > 0.0]
        if len(angekuendigt) >= T["landungen_zugleich"]:
            return
        was, _, wert = self.st_plan[-1].partition(":")
        kommen = sum(l["offen"] for l in self.st_landungen)
        if was == TRUPP and len(self.stellung_feinde()) + kommen + int(wert) > T["gleichzeitig"]:
            return
        self.st_plan.pop()
        if was == FAHRZEUG:
            basen = self.front_basen(1)
            lager = self._bot_rnd.choice(basen) if basen else None
            pos = pygame.Vector2(lager.pos) if lager is not None else self._stellung_lager()
            self.landung_ankuendigen(pos, FAHRZEUG, wert, lager.name if lager is not None else "AUFMARSCH")
        else:
            pos, name = self._landezone_waehlen()
            self.landung_ankuendigen(pos, was, wert, name)
        self.st_schub_rest = T["landung_pause"]

    def _landezone_waehlen(self):
        """Eine Landezone der Karte - nicht die, an der eben schon etwas
        landete (sonst stuende man nur an einer Seite). Ohne Landezonen:
        eine freie Stelle vor dem Stand (`stellung_landeplatz`)."""
        zonen = self.stellung_landezonen()
        if not zonen:
            p = self.stellung_landeplatz()
            ks = self.kommandostand()
            return (p if p is not None else (pygame.Vector2(ks.pos) if ks else pygame.Vector2())), "FELD"
        zuletzt = self.__dict__.setdefault("st_lz_zuletzt", [])
        belegt = {l["lz"] for l in self.__dict__.get("st_landungen", ()) if l["rest"] > 0}
        frei = [i for i in range(len(zonen)) if i not in zuletzt[-2:] and i not in belegt]
        if not frei:
            frei = [i for i in range(len(zonen)) if i not in belegt] or list(range(len(zonen)))
        i = self._bot_rnd.choice(frei)
        zuletzt.append(i)
        del zuletzt[:-4]
        return pygame.Vector2(zonen[i][0]), zonen[i][1]

    # ---- Landungen (Gastgeber; der Testmodus ruft sie auch) ------------------------
    def landung_ankuendigen(self, pos, art: str, wert, name: str, team: int = 1) -> dict:
        """Eine Landung an `pos`: `art` TRUPP (wert = Mann), MECH oder
        FAHRZEUG (wert = Art), SPRINGER. Sie steht `vorwarnung` Sekunden
        markiert, dann kommt sie."""
        liste = self.__dict__.setdefault("st_landungen", [])
        self._st_landung_nr = self.__dict__.get("_st_landung_nr", 0) + 1
        zonen = self.stellung_landezonen()
        lz = min(range(len(zonen)), key=lambda i: zonen[i][0].distance_to(pos)) if zonen else -1
        if lz >= 0 and zonen[lz][0].distance_to(pos) > T["lz_radius"]:
            lz = -1
        l = dict(nr=self._st_landung_nr, pos=pygame.Vector2(pos), art=art, wert=str(wert),
                 name=str(name), team=int(team), lz=lz, rest=float(T["vorwarnung"]),
                 offen=int(wert) if art in (TRUPP, SPRINGER) else 1, takt=0.0, nach=float(T["nachlauf"]))
        liste.append(l)
        if art == TRUPP:
            self.__dict__.setdefault("st_trupps", {})[l["nr"]] = dict(n=int(wert), leute=[], durch=False,
                                                                      fertig=False)
        self.welt.klang("funk_durch", 0.9)
        self._meldung = "%s: %s IN %d S" % (landung_was(l), l["name"], int(T["vorwarnung"]))
        self._meldung_rest = 3.0
        return l

    def landungen_schritt(self, dt: float) -> None:
        liste = self.__dict__.get("st_landungen")
        if not liste:
            return
        for l in list(liste):
            if l["rest"] > 0.0:
                l["rest"] = max(0.0, l["rest"] - dt)
                if l["rest"] > 0.0:
                    continue
                self._landung_ausloesen(l)
            if l["offen"] > 0:
                l["takt"] -= dt
                if l["takt"] <= 0.0:
                    self._kapsel_trupp(l)
                    l["offen"] -= 1
                    l["takt"] = T["kapsel_takt"]
                continue
            l["nach"] -= dt
            if l["nach"] <= 0.0:
                liste.remove(l)

    def _landung_ausloesen(self, l: dict) -> None:
        """Der Countdown ist um: was nicht in Kapseln kommt, kommt jetzt."""
        art, team = l["art"], l["team"]
        if art == MECH:
            from .schlacht import Dropzone
            ks = self.kommandostand()
            hin = (ks.pos - l["pos"]) if ks is not None else pygame.Vector2(-1, 0)
            zone = Dropzone(l["pos"], team, l["wert"], math.degrees(math.atan2(hin.y, hin.x)), einmalig=True)
            zone.rest = 0.05
            zone.st_welle = True
            self.dropzonen.append(zone)
            l["offen"] = 0
        elif art == FAHRZEUG:
            self._stellung_fahrzeug(l["wert"], l["pos"])
            l["offen"] = 0
        elif art == SPRINGER:
            # Eine Truppenkapsel (seit 0.34.186 statt der Fallschirmjaeger): die
            # Vorwarnung lief schon, also kurz Fackeln und dann der Fall. Bis sie
            # steht, zaehlt ihre Zone als unterwegs, danach ihre Bots.
            self.truppenkapsel_rufen(l["pos"], team, vorlauf=0.05, st_welle=True)
            l["offen"] = 0

    def _kapsel_trupp(self, l: dict) -> None:
        """Ein Soldat des Trupps in seiner Kapsel - gestreut um die Mitte der
        Landezone; er lenkt nicht (er landet, wo markiert ist)."""
        rnd = self._bot_rnd
        k = self._bot_dazu(l["team"], "goap")
        k.verstaerkung = True
        k.st_welle = True
        k.st_trupp = l["nr"]
        k.unverwundbar = 0.0
        k.darf_fahren = False           # Fahrzeuge bringt die Welle selbst mit
        ziel = l["pos"] + pygame.Vector2(rnd.uniform(0.0, T["lz_streuung"]), 0).rotate(rnd.uniform(0, 360))
        if not self.absprung_starten(k, ziel):
            k.pos.update(l["pos"])
            k.vorher.update(l["pos"])
        k.kapsel_bot_ziel = None
        trupp = self.__dict__.get("st_trupps", {}).get(l["nr"])
        if trupp is not None:
            trupp["leute"].append(k.nummer)
        # In eine Gruppe der Front, von hier aus geplant - die meisten mit dem
        # Kommandostand als Ziel.
        ziel = self.stellung_ziel(k)
        ks = self.kommandostand()
        if ziel is not None and ks is not None and ziel[0].distance_to(ks.pos) < 1.0:
            k._front_ziel = ("punkt", ks.nr)
        self.front_eingestiegen(k)

    def _stellung_wache(self, dt: float) -> None:
        """Wer von der Welle ins Lager kommt (DURCHBRUCH), und ob ein Trupp
        ganz gefallen ist, ohne hineinzukommen (LANDUNG ZERSCHLAGEN)."""
        self._st_wache_rest = self.__dict__.get("_st_wache_rest", 0.0) - dt
        if self._st_wache_rest > 0.0:
            return
        self._st_wache_rest = 0.25
        trupps = self.__dict__.setdefault("st_trupps", {})
        for k in self.stellung_feinde():
            if getattr(k, "st_drin", False) or getattr(k, "kapsel_rest", 0.0) > 0.0:
                continue
            if self.stellung_im_lager(k.pos):
                k.st_drin = True
                t = trupps.get(getattr(k, "st_trupp", -1))
                if t is not None:
                    t["durch"] = True
                self.st_durchbruch = True
                if self.welt.zeit >= self.__dict__.get("_st_alarm_bis", -1.0):
                    self._st_alarm_bis = self.welt.zeit + T["alarm_takt"]
                    self.welt.klang("piepen", 1.0)
                    self._meldung = "DURCHBRUCH - FEIND IM LAGER"
                    self._meldung_rest = 3.0
        for nr, t in trupps.items():
            if t["fertig"] or len(t["leute"]) < t["n"]:
                continue
            if all(not getattr(self.kaempfer.get(n), "lebt", False) for n in t["leute"]):
                t["fertig"] = True
                if not t["durch"]:
                    for m in self.stellung_menschen():
                        if m.team == 0:
                            self.schlacht_punkte(m, T["punkte"]["landung"], "LANDUNG ZERSCHLAGEN")

    def stellung_abschuss(self, opfer) -> tuple:
        """(Punkte, Grund) fuer einen Abschuss in STELLUNG: mehr fuer den, der
        noch vor der Mauer faellt."""
        p = T["punkte"]
        if getattr(opfer, "st_welle", False) and not getattr(opfer, "st_drin", False):
            return p["abschuss"] + p["vor_der_mauer"], "VOR DER MAUER"
        return p["abschuss"], "ABSCHUSS"

    def stellung_ziel(self, k):
        """Wohin ein Soldat der Welle zu Fuss zieht, wenn er niemanden sieht
        (seit 0.34.181): die meisten zum Kommandostand, jeder `vorposten_jeder`.
        zu einem Vorposten, den ROT noch haelt (wenn die Karte welche hat)."""
        ks = self.kommandostand()
        if ks is None:
            return None
        posten = [p for p in self.front_punkte() if p is not ks and p.besitzer != 1]
        if posten and k.nummer % T["vorposten_jeder"] == 0:
            p = min(posten, key=lambda p: p.pos.distance_squared_to(k.pos))
            return pygame.Vector2(p.pos), 0
        return pygame.Vector2(ks.pos), 0

    # ---- Fahrzeuge und Abwuerfe der Welle -----------------------------------------
    def _stellung_lager(self):
        """Ein Aufmarsch von BLAU (zufaellig), oder der rechte Rand."""
        basen = self.front_basen(1)
        if basen:
            return pygame.Vector2(self._bot_rnd.choice(basen).pos)
        e = self.welt.ebene(0)
        return pygame.Vector2(e.pixel_breite - 200.0, e.pixel_hoehe / 2.0)

    def _stellung_fahrzeug(self, art: str, lager=None):
        """Ein Fahrzeug von BLAU mit Fahrer am Aufmarsch (`lager`, sonst
        einem zufaelligen)."""
        from . import fahrzeug as fahrzeug_modul
        lager = pygame.Vector2(lager) if lager is not None else self._stellung_lager()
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

    def stellung_landeplatz(self):
        """Fuer Karten ohne Landezonen: eine freie Stelle in `abwurf_weite`
        um den Kommandostand, auf der Seite der Lager."""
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
        landungen = [[l["nr"], round(l["pos"].x), round(l["pos"].y), l["art"], l["wert"], l["name"],
                      round(l["rest"], 1), l["lz"], 1 if l["offen"] > 0 else 0]
                     for l in self.__dict__.get("st_landungen", ())]
        return [self.st_welle, 1 if self.st_phase == "bau" else 0, round(self.st_rest, 1),
                self._st_offen_zahl(), landungen, 1 if self.__dict__.get("st_durchbruch") else 0]

    def stellung_uebernehmen(self, m) -> None:
        try:
            welle, bau, rest, offen, landungen, durch = m
            neu = []
            for nr, x, y, art, wert, name, l_rest, lz, unterwegs in landungen:
                neu.append(dict(nr=int(nr), pos=pygame.Vector2(float(x), float(y)), art=str(art),
                                wert=str(wert), name=str(name), team=1, lz=int(lz), rest=float(l_rest),
                                offen=int(unterwegs), takt=0.0, nach=0.0))
        except (TypeError, ValueError):
            return
        self.st_welle = self.welle = int(welle)
        self.st_phase = "bau" if bau else "welle"
        self.st_rest = float(rest)
        self.st_offen = int(offen)
        self.st_landungen = neu
        self.st_durchbruch = bool(durch)

    def _st_offen_zahl(self) -> int:
        """Wie viele Angreifer der Welle noch kommen oder kaempfen."""
        if not self.ist_gastgeber:
            return int(self.__dict__.get("st_offen") or 0)
        plan = sum(int(w.partition(":")[2]) for w in self.__dict__.get("st_plan", ())
                   if w.partition(":")[0] in (TRUPP, SPRINGER))
        unterwegs = sum(l["offen"] for l in self.__dict__.get("st_landungen", ())
                        if l["art"] in (TRUPP, SPRINGER))
        kapseln = sum(K.TRUPPENKAPSEL["anzahl"] for z in getattr(self, "dropzonen", ())
                      if getattr(z, "st_welle", False) and z.art == "truppenkapsel")
        return len(self.stellung_feinde()) + plan + unterwegs + kapseln

    # ---- Anzeige ------------------------------------------------------------------------
    def stellung_text(self) -> str:
        """Was oben steht: Welle, Bauzeit oder wie viele noch kommen."""
        if not self.stellung or not hasattr(self, "st_phase"):
            return ""
        if self.st_phase == "bau":
            naechste = self.st_welle + 1
            return "BAUZEIT  -  WELLE %d VON %d IN %d S  [TAB] BAUEN" % (
                naechste, T["wellen"], max(0, int(math.ceil(self.st_rest))))
        return "WELLE %d VON %d  -  NOCH %d ANGREIFER" % (self.st_welle, T["wellen"], self._st_offen_zahl())

    def stellung_angekuendigt(self) -> list:
        """Die Landungen, die noch nicht da sind (Countdown laeuft), die
        naechste zuerst."""
        return sorted((l for l in self.__dict__.get("st_landungen", ()) if l["rest"] > 0.0),
                      key=lambda l: l["rest"])

    def stellung_zeichnen(self, ziel) -> None:
        """Oben: Welle oder Bauzeit, darunter die angekuendigten Landungen;
        am Bildrand Pfeile dorthin. Die Landungen auch ohne STELLUNG (aus dem
        Spawner des Testmodus)."""
        from .font import SCHRIFT
        text = self.stellung_text()
        # Unter der Leiste der Front (Teampunkte, Buchstaben der Punkte und,
        # wenn man im Kommandostand steht, dessen Fortschritt).
        y = max(48, int(self.__dict__.get("_front_unten", 0)) + 2) if getattr(self, "front_an", False) else 48
        if text:
            breite = SCHRIFT.breite(text, 1) + 16
            r = pygame.Rect(K.GAME_W // 2 - breite // 2, y, breite, 13)
            pygame.draw.rect(ziel, (18, 14, 10), r)
            pygame.draw.rect(ziel, K.C_AMBER if self.st_phase == "bau" else (180, 64, 48), r, 1)
            SCHRIFT.zeichnen(ziel, text, K.GAME_W // 2, r.y + 4, K.C_CREAM, 1, ausrichtung="mitte")
            y = r.bottom + 2
        elif not self.__dict__.get("st_landungen"):
            return
        blink = (pygame.time.get_ticks() // 300) % 2 == 0
        if text and self.st_phase == "welle" and self.__dict__.get("st_durchbruch") and blink:
            t = "DURCHBRUCH - FEIND IM LAGER"
            SCHRIFT.zeichnen(ziel, t, K.GAME_W // 2, y + 2, (255, 96, 72), 1, ausrichtung="mitte")
            y += 10
        # Die angekuendigten Landungen, je eine Zeile: was, wo, wann.
        for l in self.stellung_angekuendigt()[:3]:
            t = "%s  %s  %d S" % (landung_was(l), l["name"], int(math.ceil(l["rest"])))
            b = SCHRIFT.breite(t, 1) + 12
            zr = pygame.Rect(K.GAME_W // 2 - b // 2, y, b, 11)
            pygame.draw.rect(ziel, (40, 10, 8), zr)
            pygame.draw.rect(ziel, (232, 70, 48) if l["rest"] < 3.0 and blink else (150, 44, 32), zr, 1)
            SCHRIFT.zeichnen(ziel, t, K.GAME_W // 2, zr.y + 3, (255, 196, 170), 1, ausrichtung="mitte")
            y += 12
        self._landung_pfeile(ziel)

    def _landung_pfeile(self, ziel) -> None:
        """Ein Pfeil am Bildrand zu jeder Landung, die nicht im Bild ist, mit
        den Sekunden bis dahin."""
        kamera = getattr(self, "kamera", None)
        if kamera is None:
            return
        from .font import SCHRIFT
        rand = 14
        feld = pygame.Rect(rand, rand + 60, K.GAME_W - 2 * rand, K.GAME_H - 2 * rand - 90)
        mitte = pygame.Vector2(K.GAME_W / 2, K.GAME_H / 2)
        for l in self.__dict__.get("st_landungen", ()):
            if l["rest"] <= 0.0 and l["offen"] <= 0:
                continue
            q = kamera.zu_bild(l["pos"])
            if feld.collidepoint(q.x, q.y):
                continue
            hin = q - mitte
            if hin.length_squared() < 1.0:
                continue
            # Vom Bildmittelpunkt aus bis an den Rand des Feldes.
            f = min(abs((feld.w / 2) / hin.x) if hin.x else 1e9, abs((feld.h / 2) / hin.y) if hin.y else 1e9)
            p = mitte + hin * f
            p.y = max(feld.top, min(feld.bottom, p.y))
            v = hin.normalize()
            quer = pygame.Vector2(-v.y, v.x)
            spitze = p + v * 6
            pts = [spitze, p - v * 4 + quer * 6, p - v * 4 - quer * 6]
            farbe = (240, 72, 48) if l["art"] != FAHRZEUG else (240, 150, 48)
            pygame.draw.polygon(ziel, (20, 8, 6), [(x + 1, y + 1) for x, y in pts])
            pygame.draw.polygon(ziel, farbe, pts)
            t = "%d" % int(math.ceil(l["rest"])) if l["rest"] > 0.0 else "!"
            tp = p - v * 14
            SCHRIFT.zeichnen(ziel, t, int(tp.x), int(tp.y) - 3, farbe, 1, ausrichtung="mitte")

    # Rot fuer alles, was feindlich ankommt; Orange fuer Fahrzeuge vom Aufmarsch.
    _LZ_ROT = (226, 58, 40)
    _LZ_ORANGE = (236, 140, 44)

    def stellung_boden_zeichnen(self, flaeche, ebene: int, ecke) -> None:
        """Auf den Boden: jede Landezone schwach umrandet, eine angekuendigte
        Landung kraeftig - pulsierende Flaeche, laufender Ring, Pfeile nach
        innen, ein Ring, der mit dem Countdown zur Mitte schrumpft, und die
        Sekunden in der Mitte."""
        if ebene != 0:
            return
        jetzt = pygame.time.get_ticks() / 1000.0
        r_lz = T["lz_radius"]
        aktiv = {l["lz"] for l in self.__dict__.get("st_landungen", ()) if l["lz"] >= 0}
        for i, (pos, _name) in enumerate(self.stellung_landezonen() if self.stellung else ()):
            if i not in aktiv:
                self._lz_ruhig(flaeche, pos - ecke, r_lz)
        for l in self.__dict__.get("st_landungen", ()):
            self._lz_aktiv(flaeche, l, l["pos"] - ecke, r_lz if l["art"] != FAHRZEUG else 90.0, jetzt)

    def _lz_ruhig(self, flaeche, q, r: float) -> None:
        cache = self.__dict__.setdefault("_lz_bild", {})
        bild = cache.get(int(r))
        if bild is None:
            n = int(r) * 2 + 8
            bild = pygame.Surface((n, n), pygame.SRCALPHA)
            m = n // 2
            for i in range(24):                              # gestrichelter Ring
                a0, a1 = math.radians(i * 15), math.radians(i * 15 + 9)
                pygame.draw.arc(bild, self._LZ_ROT + (70,), (m - r, m - r, 2 * r, 2 * r), a0, a1, 2)
            for w in (45, 135, 225, 315):                    # vier Ecken eines Fadenkreuzes
                v = pygame.Vector2(1, 0).rotate(w)
                pygame.draw.line(bild, self._LZ_ROT + (60,), (m + v.x * 10, m + v.y * 10),
                                 (m + v.x * 22, m + v.y * 22), 2)
            cache[int(r)] = bild
        flaeche.blit(bild, (q.x - bild.get_width() / 2, q.y - bild.get_height() / 2))

    def _lz_aktiv(self, flaeche, l: dict, q, r: float, jetzt: float) -> None:
        farbe = self._LZ_ROT if l["art"] != FAHRZEUG else self._LZ_ORANGE
        n = int(r) * 2 + 24
        bild = pygame.Surface((n, n), pygame.SRCALPHA)
        m = n / 2
        vor = T["vorwarnung"]
        if l["rest"] > 0.0:
            anteil = l["rest"] / vor
            eilig = 1.0 + 2.0 * (1.0 - anteil)              # schneller, je naeher
            puls = 0.5 + 0.5 * math.sin(jetzt * 6.0 * eilig)
            pygame.draw.circle(bild, farbe + (int(26 + 34 * puls),), (m, m), r)
            dreh = jetzt * 40.0
            for i in range(18):
                a0 = math.radians(dreh + i * 20)
                pygame.draw.arc(bild, farbe + (220,), (m - r, m - r, 2 * r, 2 * r), a0, a0 + math.radians(12), 3)
            innen = max(8.0, r * anteil)
            pygame.draw.circle(bild, (255, 210, 190, 170), (m, m), innen, 1)
            for w in range(4):                               # Pfeile nach innen
                v = pygame.Vector2(1, 0).rotate(w * 90 + 45 + dreh * 0.25)
                quer = pygame.Vector2(-v.y, v.x)
                spitze = pygame.Vector2(m, m) + v * (r - 14)
                pts = [spitze, spitze + v * 10 + quer * 7, spitze + v * 10 - quer * 7]
                pygame.draw.polygon(bild, farbe + (235,), pts)
            from .font import SCHRIFT
            t = "%d" % int(math.ceil(l["rest"]))
            SCHRIFT.zeichnen(bild, t, int(m), int(m) - 7, (255, 236, 224), 2, ausrichtung="mitte")
            SCHRIFT.zeichnen(bild, l["name"], int(m), int(m + r * 0.45), (255, 214, 200), 1,
                             ausrichtung="mitte")
        else:
            # Gelandet: der Ring verblasst.
            a = max(0.0, min(1.0, l["nach"] / T["nachlauf"])) if l["offen"] <= 0 else 1.0
            pygame.draw.circle(bild, farbe + (int(170 * a),), (m, m), r, 2)
        flaeche.blit(bild, (q.x - m, q.y - m))

    def stellung_auf_karte(self, ziel, punkt, mass_px: float, m: float = 1.0, namen: bool = False) -> None:
        """Auf Karte und Minikarte: das Lager umrandet, jede Landezone als
        Kreis mit Kreuz, eine angekuendigte Landung gefuellt und blinkend -
        auf der grossen Karte mit Namen und Sekunden."""
        zone = self.stellung_zone() if self.stellung else None
        if zone is not None:
            a, b = punkt(pygame.Vector2(zone.topleft)), punkt(pygame.Vector2(zone.bottomright))
            farbe = K.TEAMS["kombi"][0]["hud"]
            pygame.draw.rect(ziel, farbe, (a[0], a[1], max(2, b[0] - a[0]), max(2, b[1] - a[1])),
                             max(1, int(round(m))))
        blink = (pygame.time.get_ticks() // 250) % 2 == 0
        r = max(3.0 * m, T["lz_radius"] * mass_px)
        aktiv = {}
        for l in self.__dict__.get("st_landungen", ()):
            if l["rest"] > 0.0 or l["offen"] > 0:
                aktiv.setdefault(l["lz"], l)
        from .font import SCHRIFT
        for i, (pos, name) in enumerate(self.stellung_landezonen() if self.stellung else ()):
            q = punkt(pos)
            if i in aktiv:
                continue
            pygame.draw.circle(ziel, (150, 50, 38), q, int(r), max(1, int(m)))
            d = max(1, int(r * 0.5))
            pygame.draw.line(ziel, (150, 50, 38), (q[0] - d, q[1]), (q[0] + d, q[1]))
            pygame.draw.line(ziel, (150, 50, 38), (q[0], q[1] - d), (q[0], q[1] + d))
            if namen:
                SCHRIFT.zeichnen(ziel, name, q[0], int(q[1] + r + 3), (190, 110, 96), 1, ausrichtung="mitte")
        for l in self.__dict__.get("st_landungen", ()):
            if l["rest"] <= 0.0 and l["offen"] <= 0:
                continue
            q = punkt(l["pos"])
            farbe = self._LZ_ROT if l["art"] != FAHRZEUG else self._LZ_ORANGE
            rr = int(r * (1.25 if blink else 1.0))
            if blink:
                pygame.draw.circle(ziel, farbe, q, rr)
            pygame.draw.circle(ziel, (255, 220, 200), q, rr, max(1, int(m)))
            if namen:
                t = "%s %s" % (l["name"], ("%d S" % math.ceil(l["rest"])) if l["rest"] > 0 else "")
                SCHRIFT.zeichnen(ziel, t.strip(), q[0], int(q[1] + rr + 3), (255, 196, 170), 1,
                                 ausrichtung="mitte")
