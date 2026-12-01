"""
DUSTFRONT - EVAKUIERUNG: Koop, Zombies mit Auftrag (seit 0.34.174)
=================================================================

Gewuenscht: Koop-Modi, "Zombies zum Teil einbauen, gerne mit anderen
Konzepten kombiniert", Hoellenkapseln auf neue Arten einsetzen. Vorbild ist
die Extraktion aus Helldivers und Left 4 Dead:

1. **Relais**: Auf der Karte liegen drei Funkrelais. Wer im Kreis steht, faehrt
   es hoch (`halten` Sekunden, mit mehr Leuten schneller). Waehrenddessen
   kommt die Horde dichter. Ist eines oben, schlaegt eine Hoellenkapsel mit
   Munition und eine mit Sanitaetszeug daneben ein (kapsel.py) - sie
   zerquetscht, was darunter steht.
2. **Ruf**: Sind alle drei oben, kommt der Tragschrauber - in `ruf`
   Sekunden, an eine Landezone weit weg. Die Horde wird zur Flut.
3. **Landung**: Er steht `warten` Sekunden. Wer dann in der Zone steht, ist
   gerettet. Gewonnen, wenn mindestens einer es schafft; verloren, wenn alle
   liegen (wie PVE) oder er ohne jemanden abhebt.

Die Zombies sind die Wellen aus PVE (Gefecht._wellen), dazu Horden, die bei
den Relais und an der Landezone auftauchen (`_horde`). Zerstoerung: nichts
hier ist eine Kachel; Kapseln und Explosionen duerfen alles, was sie sonst
duerfen.

Gerechnet beim Gastgeber; der Gast bekommt `ev` in der Weltmeldung.
"""

from __future__ import annotations

import math
import random

import pygame

from . import config as K

E = K.EVAKUIERUNG


class Relais:
    def __init__(self, pos) -> None:
        self.pos = pygame.Vector2(pos)
        self.stand = 0.0          # 0 .. 1
        self.da = 0               # wie viele gerade im Kreis stehen
        self.oben = False


class EvakuierungTeil:
    """Was das Gefecht fuer EVAKUIERUNG tut. Ein Anteil wie SchlachtTeil."""

    @property
    def evakuierung(self) -> bool:
        # Im Testmodus auch ohne die Spielart (Zeile EVAKUIERUNG HIER, `ev_test`).
        an = bool(getattr(self, "regeln", {}).get("evakuierung")) or bool(self.__dict__.get("ev_test"))
        return an and not self.in_lobby

    def _ev_stufe(self, wert: str) -> float:
        """Ein Faktor der Schwierigkeit (K.SCHWIERIGKEIT, seit 0.34.179):
        `zeit` macht Relais schneller, den Ruf kuerzer und das Warten laenger
        (LEICHT) oder umgekehrt, `anzahl` die Horde dichter."""
        s = getattr(self, "stufe", None) or K.SCHWIERIGKEIT[K.SCHWIERIGKEIT_VORGABE]
        return float(s.get(wert, 1.0))

    # ---- Aufbau ---------------------------------------------------------------
    def evak_anlegen(self) -> None:
        """Zu Rundenbeginn (Gastgeber): drei Relais weit auseinander, weit
        weg vom Einstieg und im selben Gebiet des Wegenetzes."""
        rnd = random.Random(getattr(self, "_bot_seed", None) or self.welt.zeit + 7)
        start = self._evak_start()
        self.ev_relais = []
        self.ev_phase = "relais"
        self.ev_rest = 0.0
        self.ev_zone = None
        self.ev_horde_rest = 0.0
        self.ev_drinnen = 0.0
        self.ev_gerettet = []
        e = self.welt.ebene(0)
        gross = min(e.pixel_breite, e.pixel_hoehe)
        abstand = min(E["relais_abstand"], gross * 0.35)
        for _ in range(E["relais"]):
            p = self._evak_punkt(rnd, [start] + [r.pos for r in self.ev_relais], abstand)
            self.ev_relais.append(Relais(p))
        self.nachschub_an = True             # Hoellenkapseln und Dropzonen laufen (schlacht.py)

    def _evak_start(self) -> pygame.Vector2:
        leute = [k.pos for k in self.kaempfer.values() if k.lebt]
        if leute:
            return pygame.Vector2(sum(p.x for p in leute) / len(leute), sum(p.y for p in leute) / len(leute))
        e = self.welt.ebene(0)
        return pygame.Vector2(e.pixel_breite / 2, e.pixel_hoehe / 2)

    def _evak_punkt(self, rnd, weg_von: list, abstand: float) -> pygame.Vector2:
        """Ein freier, erreichbarer Punkt mit Abstand zu allen in `weg_von`."""
        from .world import freier_punkt
        start = weg_von[0]
        wege = self.welt.wege
        gebiet = wege.gebiet_bei(0, start) if wege is not None else None
        bestes, bester = None, -1.0
        for versuch in range(160):
            p = freier_punkt(self.welt, 0, rnd)
            if not self.welt.frei(p, E["radius"] * 0.5, 0):
                continue
            if gebiet is not None and wege.gebiet_bei(0, p) != gebiet:
                continue
            naechster = min(p.distance_to(q) for q in weg_von)
            if naechster >= abstand:
                return p
            if naechster > bester:
                bestes, bester = p, naechster
        return bestes if bestes is not None else pygame.Vector2(start)

    # ---- Schritt (Gastgeber) ----------------------------------------------------
    def evak_schritt(self, dt: float) -> None:
        if not self.evakuierung:
            return
        self.nachschub_an = True
        if not self.ist_gastgeber or self.vorbei:
            return
        if not hasattr(self, "ev_phase"):
            self.evak_anlegen()
        stehen = [k for k in self.kaempfer.values()
                  if k.lebt and not k.am_boden and not getattr(k, "ist_bot", False)]
        if self.ev_phase == "relais":
            aktiv = None
            for r in self.ev_relais:
                if r.oben:
                    continue
                r.da = sum(1 for k in stehen if k.pos.distance_to(r.pos) <= E["radius"])
                if r.da:
                    aktiv = r
                    tempo = (1.0 + E["mehr"] * (r.da - 1)) / (E["halten"] / self._ev_stufe("zeit"))
                    r.stand = min(1.0, r.stand + tempo * dt)
                    if r.stand >= 1.0:
                        self._relais_oben(r)
            if aktiv is not None:
                self._horde(dt, aktiv.pos, E["horde_relais"])
            if all(r.oben for r in self.ev_relais):
                self._evak_ruf()
        elif self.ev_phase == "ruf":
            self.ev_rest -= dt
            self._horde(dt, self.ev_zone, E["horde_ruf"])
            if self.ev_rest <= 0.0:
                self._evak_landung()
        elif self.ev_phase == "landung":
            self.ev_rest -= dt
            self._horde(dt, self.ev_zone, E["horde_ruf"])
            drin = [k for k in stehen if k.pos.distance_to(self.ev_zone) <= E["zone_radius"]]
            # Alle, die noch stehen, sind drin: er hebt nach kurzem ab.
            if stehen and len(drin) == len(stehen):
                self.ev_drinnen += dt
            else:
                self.ev_drinnen = 0.0
            if self.ev_drinnen >= E["einsteigen"] or self.ev_rest <= 0.0:
                self.ev_gerettet = [k.nummer for k in drin]
                self._evak_ende(bool(drin))

    def _relais_oben(self, r: Relais) -> None:
        r.oben = True
        r.stand = 1.0
        self.welt.klang("aufheben", 1.0, r.pos, 0)
        n = sum(1 for x in self.ev_relais if x.oben)
        self._meldung = "RELAIS %d VON %d OBEN - NACHSCHUB KOMMT" % (n, len(self.ev_relais))
        self._meldung_rest = 3.0
        # Belohnung: zwei Hoellenkapseln neben dem Relais.
        from . import kapsel as kapsel_modul
        from .schlacht import Dropzone
        for i, art in enumerate(("munition", "medkit")):
            p = r.pos + pygame.Vector2(E["radius"] * 0.7, 0).rotate(90 + 180 * i)
            if not self.welt.frei(p, 14.0, 0):
                p = pygame.Vector2(r.pos)
            zone = Dropzone(p, 0, art, 0.0, einmalig=True)
            zone.rest = kapsel_modul.daten()["vorlauf"] if kapsel_modul.ist_kapsel(art) else 2.0
            self.dropzonen.append(zone)
        for k in self.kaempfer.values():
            if not getattr(k, "ist_bot", False) and hasattr(k, "zaehlen"):
                k.zaehlen("erobert")

    def _evak_ruf(self) -> None:
        rnd = random.Random(int(self.welt.zeit * 10) + 3)
        weg = [self._evak_start()] + [r.pos for r in self.ev_relais]
        e = self.welt.ebene(0)
        self.ev_zone = self._evak_punkt(rnd, weg, min(E["zone_abstand"],
                                                      min(e.pixel_breite, e.pixel_hoehe) * 0.3))
        self.ev_phase = "ruf"
        self.ev_rest = float(E["ruf"]) / self._ev_stufe("zeit")
        self.welt.klang("anflug", 0.9)
        self._meldung = "TRAGSCHRAUBER GERUFEN - ZUR LANDEZONE!"
        self._meldung_rest = 4.0

    def _evak_landung(self) -> None:
        from . import fahrzeug as fahrzeug_modul
        self.ev_phase = "landung"
        self.ev_rest = float(E["warten"]) * self._ev_stufe("zeit")
        self.ev_drinnen = 0.0
        b = fahrzeug_modul.neu("tragschrauber", pygame.Vector2(self.ev_zone), 0, -90.0)
        b.unverwundbar = 1e9          # der Retter faellt nicht (er wartet nur kurz)
        b.ev_retter = True
        self.welt.dazu(b)
        self.fahrzeuge.append(b)
        self.welt.klang("buggy_tuer", 1.0, pygame.Vector2(self.ev_zone), 0)
        self._meldung = "ER IST DA - ALLE IN DIE ZONE!"
        self._meldung_rest = 4.0

    def _evak_ende(self, gerettet: bool) -> None:
        self.ev_phase = "ende"
        if self.__dict__.get("ev_test"):
            # Testmodus: keine Runde zu beenden - nur sagen, wie es ausging.
            self.ev_test = False
            self.melde("EVAKUIERUNG: %s" % ("GERETTET" if gerettet else "NIEMAND GERETTET"))
            return
        self.welle = sum(1 for r in self.ev_relais if r.oben)
        self._runde_beenden(gewonnen=gerettet)

    def _horde(self, dt: float, wo, je_minute: float) -> None:
        """Zusaetzliche Zombies, die bei `wo` auftauchen (zu den Wellen dazu)."""
        if wo is None:
            return
        self.ev_horde_rest -= dt
        if self.ev_horde_rest > 0.0:
            return
        self.ev_horde_rest = E["horde_takt"]
        lebende = sum(1 for g in self.gegner_offen if g.lebt)
        if lebende >= E["horde_hoechstens"]:
            return
        n = max(1, int(round(je_minute * self._ev_stufe("anzahl") * E["horde_takt"] / 60.0)))
        from .mehrspieler import KampfGegner
        arten = [a for a, ab in E["horde_arten"] if self.welle >= ab] or ["laeufer"]
        rnd = random.Random(int(self.welt.zeit * 31))
        # Um den Menschen, der dem Ort am naechsten ist (_spawnstelle wuerfelt
        # im Band um einen Spieler, ausserhalb seiner Sicht).
        leute = [k for k in self.kaempfer.values() if k.lebt and not getattr(k, "ist_bot", False)]
        bei = min(leute, key=lambda k: k.pos.distance_to(wo)) if leute else None
        for _ in range(n):
            ebene, pos = self._spawnstelle(bei=bei)
            g = KampfGegner(pos, rnd.choice(arten), ebene, self)
            self.gegner_offen.append(g)
            self.welt.dazu(g)

    # ---- Netz ---------------------------------------------------------------------
    def evak_meldung(self):
        if not self.evakuierung or not hasattr(self, "ev_phase"):
            return None
        return [self.ev_phase, round(self.ev_rest, 1),
                [[round(r.pos.x), round(r.pos.y), round(r.stand, 3), r.da, 1 if r.oben else 0]
                 for r in self.ev_relais],
                [round(self.ev_zone.x), round(self.ev_zone.y)] if self.ev_zone is not None else None]

    def evak_uebernehmen(self, m) -> None:
        try:
            phase, rest, relais, zone = m
        except (TypeError, ValueError):
            return
        self.ev_phase, self.ev_rest = str(phase), float(rest)
        self.ev_relais = []
        for x, y, stand, da, oben in relais:
            r = Relais((x, y))
            r.stand, r.da, r.oben = float(stand), int(da), bool(oben)
            self.ev_relais.append(r)
        self.ev_zone = pygame.Vector2(zone) if zone else None

    # ---- Anzeige ----------------------------------------------------------------------
    def evak_text(self) -> str:
        if not self.evakuierung or not hasattr(self, "ev_phase"):
            return ""
        if self.ev_phase == "relais":
            oben = sum(1 for r in self.ev_relais if r.oben)
            return "RELAIS HOCHFAHREN: %d VON %d  -  STELLT EUCH IN DEN KREIS" % (oben, len(self.ev_relais))
        if self.ev_phase == "ruf":
            return "TRAGSCHRAUBER IN %d S  -  ZUR LANDEZONE" % max(0, int(math.ceil(self.ev_rest)))
        if self.ev_phase == "landung":
            return "EINSTEIGEN!  ER HEBT IN %d S AB" % max(0, int(math.ceil(self.ev_rest)))
        return ""

    def evak_zeichnen(self, ziel) -> None:
        text = self.evak_text()
        if not text:
            return
        from .font import SCHRIFT
        breite = SCHRIFT.breite(text, 1) + 16
        r = pygame.Rect(K.GAME_W // 2 - breite // 2, 26, breite, 13)
        pygame.draw.rect(ziel, (14, 18, 20), r)
        pygame.draw.rect(ziel, (110, 180, 255) if self.ev_phase != "relais" else K.C_TEAL, r, 1)
        SCHRIFT.zeichnen(ziel, text, K.GAME_W // 2, r.y + 4, K.C_CREAM, 1, ausrichtung="mitte")

    def evak_boden_zeichnen(self, flaeche, ebene: int, ecke) -> None:
        """Relais (Kreis, Fortschrittsring, Mast) und die Landezone."""
        if not self.evakuierung or ebene != 0 or not hasattr(self, "ev_relais"):
            return
        t = self.welt.zeit
        for r in self.ev_relais:
            c = (int(r.pos.x - ecke.x), int(r.pos.y - ecke.y))
            farbe = (90, 230, 200) if r.oben else (240, 200, 90) if r.da else (180, 170, 140)
            rad = int(E["radius"])
            pygame.draw.circle(flaeche, farbe, c, rad, 1)
            if not r.oben and r.stand > 0.0:
                ende = -math.pi / 2 + 2 * math.pi * r.stand
                pygame.draw.arc(flaeche, farbe, (c[0] - rad + 3, c[1] - rad + 3, 2 * rad - 6, 2 * rad - 6),
                                -ende, math.pi / 2, 3)
            # Der Mast: Fuss, Stange, blinkende Spitze.
            pygame.draw.rect(flaeche, (60, 58, 52), (c[0] - 5, c[1] - 4, 10, 8))
            pygame.draw.line(flaeche, (40, 40, 38), (c[0], c[1]), (c[0], c[1] - 22), 2)
            for i in range(3):
                y = c[1] - 8 - i * 6
                pygame.draw.line(flaeche, (70, 70, 66), (c[0] - 4 + i, y), (c[0] + 4 - i, y), 1)
            if r.oben or int(t * 3) % 2:
                pygame.draw.circle(flaeche, farbe, (c[0], c[1] - 23), 2)
        if self.ev_zone is not None:
            c = (int(self.ev_zone.x - ecke.x), int(self.ev_zone.y - ecke.y))
            rad = int(E["zone_radius"])
            puls = int(3 * math.sin(t * 4.0))
            pygame.draw.circle(flaeche, (110, 180, 255), c, rad + puls, 2)
            for i in range(4):
                w = math.radians(45 + 90 * i)
                q = (int(c[0] + math.cos(w) * rad), int(c[1] + math.sin(w) * rad))
                pygame.draw.circle(flaeche, (150, 210, 255) if int(t * 5 + i) % 2 else (60, 110, 200), q, 3)
