"""
DUSTFRONT - KONVOI: zwei Teams, Begleitschutz (seit 0.34.176)
============================================================

Gewuenscht: neue Spielmodi "mit verschiedenen Teams", inspiriert von anderen
Spielen (hier: die Fracht aus Overwatch und Team Fortress). ROT begleitet
einen Trosswagen quer ueber die Karte, BLAU haelt ihn auf.

* **Die Route** fuehrt ueber das Fahrwegenetz von der Einstiegszone ROTs zu
  der BLAUs (Gefecht._einstiegszonen_waehlen sucht die zwei weitesten
  Punkte). Der Wagen faehrt sie selbst ab - niemand sitzt am Steuer.
* **Er faehrt**, solange ein Angreifer nah dran ist und kein Verteidiger -
  mit mehr Angreifern schneller. Steht er `rueck_nach` Sekunden allein, rollt
  er langsam zurueck, aber nie hinter den letzten Kontrollpunkt.
* **Kontrollpunkte** bei einem und zwei Dritteln geben `zeit_bonus` Sekunden.
* ROT gewinnt am Ziel, BLAU, wenn die Zeit ablaeuft.
* Die Einstiege wandern mit: ROT steigt hinter dem Wagen ein, BLAU vor ihm.
  Bots ziehen ohne Gegner im Blick zum Wagen (`konvoi_ziel`).

Der Wagen faellt nicht (unverwundbar) - er ist das Spielfeld, kein Ziel.
Was ihm im Weg steht und zerstoerbar ist (Baum, Holzkiste, Sandsack), bricht
(zerstoerung.zerstoeren): so kann BLAU ihn mit Sandsaecken nicht ewig
aufhalten, aber Deckung an der Route verschwindet nach und nach.
"""

from __future__ import annotations

import math

import pygame

from . import config as K

KV = K.KONVOI


class KonvoiTeil:
    """Was das Gefecht fuer KONVOI tut. Ein Anteil wie SchlachtTeil."""

    @property
    def konvoi(self) -> bool:
        an = bool(getattr(self, "regeln", {}).get("konvoi")) or bool(self.__dict__.get("kv_test"))
        return an and not self.in_lobby

    # ---- Aufbau (Gastgeber) ------------------------------------------------------
    def kv_anlegen(self) -> None:
        zonen = getattr(self, "einstiegszonen", None) or []
        e = self.welt.ebene(0)
        if len(zonen) >= 2:
            a, b = pygame.Vector2(zonen[0]), pygame.Vector2(zonen[1])
        else:
            a = pygame.Vector2(e.pixel_breite * 0.15, e.pixel_hoehe / 2)
            b = pygame.Vector2(e.pixel_breite * 0.85, e.pixel_hoehe / 2)
        route = self._kv_route(a, b)
        # Hoechstens so lang (KONVOI laenge_hoechstens): das Ziel kommt dann frueher.
        gekuerzt, laenge = [route[0]], 0.0
        for p, q in zip(route, route[1:]):
            d = p.distance_to(q)
            if laenge + d >= KV["laenge_hoechstens"]:
                gekuerzt.append(p.lerp(q, (KV["laenge_hoechstens"] - laenge) / max(1e-6, d)))
                laenge = KV["laenge_hoechstens"]
                break
            gekuerzt.append(pygame.Vector2(q))
            laenge += d
        self.kv_route = gekuerzt
        self.kv_laenge = laenge
        self.kv_s = 0.0
        self.kv_boden = 0.0           # hinter diesen Stand rollt er nicht zurueck
        self.kv_allein = 0.0
        stufe = getattr(self, "stufe", None) or K.SCHWIERIGKEIT[K.SCHWIERIGKEIT_VORGABE]
        self.kv_rest = float(KV["zeit"]) * float(stufe.get("zeit", 1.0))     # Schwierigkeit (0.34.179)
        self.kv_punkte = [self.kv_laenge * f for f in KV["kontrollpunkte"]]
        self.kv_erreicht = 0
        self.kv_da = [0, 0]
        from . import fahrzeug as fahrzeug_modul
        start = self.kv_route[0]
        nach = self.kv_route[1] if len(self.kv_route) > 1 else start + pygame.Vector2(1, 0)
        w = math.degrees(math.atan2(nach.y - start.y, nach.x - start.x))
        wagen = fahrzeug_modul.neu("trosswagen", pygame.Vector2(start), 0, w)
        wagen.unverwundbar = 1e9
        wagen.kv_wagen = True
        wagen.basis_team = 0
        self.welt.dazu(wagen)
        self.fahrzeuge.append(wagen)
        self.kv_wagen = wagen

    def _kv_route(self, a, b) -> list:
        """Die Punkte von a nach b ueber das Fahrwegenetz (jede dritte
        Kachel), oder die Gerade, wenn es keinen Weg gibt."""
        netz = self.welt.fahrwege
        _s, feld = netz.feld_zu(0, b)
        punkte = [pygame.Vector2(a)]
        p = pygame.Vector2(a)
        for i in range(4000):
            q, rest = netz.schritt_ueber(0, feld, p)
            if q is None or rest <= 0:
                break
            p = q
            if i % 3 == 0:
                punkte.append(pygame.Vector2(p))
        punkte.append(pygame.Vector2(b))
        if len(punkte) < 3 or punkte[-2].distance_to(b) > K.TILE * 6:
            # Kein Weg (z. B. eine Insel): geradeaus, in Stuecken.
            n = max(2, int(a.distance_to(b) // 96))
            punkte = [a.lerp(b, i / n) for i in range(n + 1)]
        return punkte

    def kv_ort(self, s: float):
        """(Ort, Richtung in Grad) beim Stand `s` der Route."""
        route = self.kv_route
        rest = max(0.0, s)
        for p, q in zip(route, route[1:]):
            d = p.distance_to(q)
            if rest <= d or q is route[-1]:
                t = 0.0 if d < 1e-6 else min(1.0, rest / d)
                return p.lerp(q, t), math.degrees(math.atan2(q.y - p.y, q.x - p.x))
            rest -= d
        return pygame.Vector2(route[-1]), 0.0

    # ---- Schritt (Gastgeber) -------------------------------------------------------
    def kv_schritt(self, dt: float) -> None:
        if not self.konvoi or not self.ist_gastgeber or self.vorbei:
            return
        if not hasattr(self, "kv_route"):
            self.kv_anlegen()
        wagen = self.kv_wagen
        nah2 = KV["nah"] ** 2
        da = [0, 0]
        for k in self.kaempfer.values():
            if k.lebt and not k.am_boden and 0 <= k.team < 2 and int(k.ebene) == 0 \
                    and k.pos.distance_squared_to(wagen.pos) <= nah2:
                da[k.team] += 1
        self.kv_da = da
        if da[0] and not da[1]:
            tempo = KV["tempo"] * min(KV["hoechstens"], 1.0 + KV["mehr"] * (da[0] - 1))
            self.kv_s = min(self.kv_laenge, self.kv_s + tempo * dt)
            self.kv_allein = 0.0
        elif not da[0]:
            self.kv_allein += dt
            if self.kv_allein >= KV["rueck_nach"]:
                self.kv_s = max(self.kv_boden, self.kv_s - KV["rueck_tempo"] * dt)
        ort, richtung = self.kv_ort(self.kv_s)
        bewegt = ort - wagen.pos
        if bewegt.length_squared() > 0.01:
            self._kv_weg_frei(ort, richtung)
        wagen.pos.update(ort)
        if hasattr(wagen, "vorher"):
            wagen.vorher.update(ort)
        if bewegt.length_squared() > 0.01:
            wagen.winkel = richtung
            if hasattr(wagen, "aufbau"):
                wagen.aufbau = richtung
        if hasattr(wagen, "geschw"):
            wagen.geschw.update(0, 0)
        # Kontrollpunkte
        while self.kv_erreicht < len(self.kv_punkte) and self.kv_s >= self.kv_punkte[self.kv_erreicht]:
            self.kv_boden = self.kv_punkte[self.kv_erreicht]
            self.kv_erreicht += 1
            self.kv_rest += KV["zeit_bonus"]
            self.welt.klang("aufheben", 1.0, pygame.Vector2(ort), 0)
            self._meldung = "KONTROLLPUNKT %d - +%d S" % (self.kv_erreicht, int(KV["zeit_bonus"]))
            self._meldung_rest = 3.0
            for k in self.kaempfer.values():
                if k.team == 0 and hasattr(k, "zaehlen"):
                    k.zaehlen("erobert")
        self._kv_einstiege()
        if self.kv_s >= self.kv_laenge - 1.0:
            self._kv_ende(0)
            return
        self.kv_rest -= dt
        if self.kv_rest <= 0.0:
            self._kv_ende(1)

    def _kv_weg_frei(self, ort, richtung: float) -> None:
        """Was vor dem Wagen zerstoerbar ist und ihm im Weg steht, bricht."""
        if not getattr(self.welt, "zerstoerung_an", True):
            return
        from . import zerstoerung
        e = self.welt.ebene(0)
        T = K.TILE
        for ty in range(int((ort.y - 28) // T), int((ort.y + 28) // T) + 1):
            for tx in range(int((ort.x - 28) // T), int((ort.x + 28) // T) + 1):
                if zerstoerung.material(e.kachel(tx, ty)) in ("baum", "holz", "sandsack"):
                    zerstoerung.zerstoeren(self.welt, 0, tx, ty, richtung, 0.5)

    def _kv_einstiege(self) -> None:
        """ROT steigt hinter dem Wagen ein, BLAU vor ihm."""
        zonen = getattr(self, "einstiegszonen", None)
        if not zonen or len(zonen) < 2:
            return
        hinten, _w = self.kv_ort(self.kv_s - KV["einstieg_hinten"])
        vorn, _w = self.kv_ort(min(self.kv_laenge, self.kv_s + KV["einstieg_vorn"]))
        zonen[0] = pygame.Vector2(hinten)
        zonen[1] = pygame.Vector2(vorn)

    def _kv_ende(self, sieger: int) -> None:
        if self.__dict__.get("kv_test"):
            self.kv_test = False
            self.melde("KONVOI: %s GEWINNT" % K.TEAMS["namen"][sieger])
            return
        self.sieger_team = sieger
        self._runde_beenden(gewonnen=True)

    def konvoi_ziel(self, k):
        """Fuer Bots ohne Gegner im Blick: zum Wagen (ROT schiebt, BLAU faengt
        ihn ab - ein Stueck vor ihm)."""
        if not self.konvoi or not hasattr(self, "kv_route"):
            return None
        if k.team == 0:
            return pygame.Vector2(self.kv_wagen.pos), 0
        vorn, _w = self.kv_ort(min(self.kv_laenge, self.kv_s + KV["abfangen"]))
        return pygame.Vector2(vorn), 0

    # ---- Netz --------------------------------------------------------------------------
    def kv_meldung(self):
        if not self.konvoi or not hasattr(self, "kv_route"):
            return None
        return [round(self.kv_s / max(1.0, self.kv_laenge), 4), round(self.kv_rest, 1), self.kv_da,
                [round(p / max(1.0, self.kv_laenge), 3) for p in self.kv_punkte], self.kv_erreicht]

    def kv_uebernehmen(self, m) -> None:
        try:
            anteil, rest, da, punkte, erreicht = m
        except (TypeError, ValueError):
            return
        self.kv_anteil_gast = float(anteil)
        self.kv_rest = float(rest)
        self.kv_da = list(da)
        self.kv_punkte_anteil = [float(p) for p in punkte]
        self.kv_erreicht = int(erreicht)

    # ---- Anzeige --------------------------------------------------------------------------
    def kv_anteil(self) -> float:
        if hasattr(self, "kv_laenge") and self.ist_gastgeber:
            return self.kv_s / max(1.0, self.kv_laenge)
        return float(self.__dict__.get("kv_anteil_gast", 0.0))

    def kv_zeichnen(self, ziel) -> None:
        if not self.konvoi or not hasattr(self, "kv_rest"):
            return
        from .font import SCHRIFT
        breite = 260
        r = pygame.Rect(K.GAME_W // 2 - breite // 2, 26, breite, 16)
        pygame.draw.rect(ziel, (16, 14, 12), r)
        pygame.draw.rect(ziel, K.C_AMBER, r, 1)
        innen = r.inflate(-6, -10)
        innen.y = r.y + 10
        pygame.draw.rect(ziel, (50, 40, 30), innen)
        voll = int(innen.width * max(0.0, min(1.0, self.kv_anteil())))
        pygame.draw.rect(ziel, K.TEAMS["kombi"][0]["rumpf"], (innen.x, innen.y, voll, innen.height))
        punkte = (self.__dict__.get("kv_punkte_anteil")
                  or [p / max(1.0, self.__dict__.get("kv_laenge", 1.0)) for p in self.__dict__.get("kv_punkte", ())])
        for i, a in enumerate(punkte):
            x = innen.x + int(innen.width * a)
            pygame.draw.line(ziel, K.C_CREAM if i < self.kv_erreicht else K.C_MUTED, (x, innen.y - 1),
                             (x, innen.bottom), 1)
        da = self.__dict__.get("kv_da", [0, 0])
        lage = ("SCHIEBT" if da[0] and not da[1] else "UMKÄMPFT" if da[0] else
                "BLOCKIERT" if da[1] else "STEHT")
        SCHRIFT.zeichnen(ziel, "KONVOI %s  -  %d:%02d" % (lage, int(self.kv_rest) // 60, int(self.kv_rest) % 60),
                         K.GAME_W // 2, r.y + 2, K.C_CREAM, 1, ausrichtung="mitte")
