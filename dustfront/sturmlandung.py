"""
DUSTFRONT - STURMLANDUNG: zwei Teams, alles per Kapsel (seit 0.34.178)
=====================================================================

Gewuenscht: Hoellenkapseln "auf neue und innovative Arten" einsetzen, Modi
mit Teams. Hier kommt jeder per Kapsel ins Gefecht:

* **Keine Basis.** Wer (wieder) einsteigt, schlaegt in einer Hoellenkapsel
  ein - nahe einem lebenden Kameraden oder einem eigenen Funkmasten, sonst
  irgendwo in der eigenen Haelfte. Wer darunter steht und zum anderen Team
  gehoert, wird zerquetscht (`quetschen`); man landet mit einem Moment
  Schutz (`schutz`).
* **Drei Funkmasten je Team** (neue Objekte, `Funkmast`) stehen weit verteilt
  in der eigenen Haelfte. Wer alle des anderen Teams zerstoert, gewinnt.
  Sprengstoff, Raketen und Mechs helfen; Kugeln auch, nur langsam.
* Bots ziehen ohne Gegner im Blick zu den Masten der anderen (die meisten)
  oder bewachen die eigenen.

Die Masten sind Wesen (Ausruestung), keine Kacheln - die Zerstoerung der
Karte trifft sie nicht anders als sonst ein Geraet.
"""

from __future__ import annotations

import math
import random

import pygame

from . import config as K
from .absprung import seite_mit_lack
from .ausruestung import Ausruestung

SL = K.STURMLANDUNG


class Funkmast(Ausruestung):
    """Ein Funkmast einer Seite: steht, haelt viel aus, faellt mit Getoese."""

    technik = True
    treffer_art = "metall"
    bot_ziel = True              # Bots schiessen darauf (schlecht, bots.py) - seit 0.34.179
    bot_ziel_schlecht = True     # ... und zielen schlecht (die Selbstschussanlage nicht, seit 0.34.201)

    def __init__(self, pos, team: int, fraktion: str) -> None:
        super().__init__(pos, 0, fraktion, "funkmast")
        self.team = int(team)
        self.max_leben = float(SL["mast_leben"])
        self.leben = self.max_leben
        self.radius = float(SL["mast_radius"])
        self.bild = "funkmast_%s" % ("rot" if self.team == 0 else "blau")
        self.winkel = 0.0
        self._gemeldet = False

    def schritt(self, dt: float) -> None:
        super().schritt(dt)
        if not self._gemeldet and self.welt is not None:
            # In die Liste der Ziele, die Bots sehen (bots._roh_kandidaten).
            ziele = self.welt.__dict__.setdefault("bot_ziele", [])
            ziele[:] = [w for w in ziele if w.lebt]
            ziele.append(self)
            self._gemeldet = True

    def sterben(self, von=None) -> None:
        if self.welt is not None:
            self.welt.explosion(pygame.Vector2(self.pos), self.ebene, 1.0, "einschlag")
            self.welt.klang("metall_bruch", 1.0, pygame.Vector2(self.pos), self.ebene)
        super().sterben(von)


class SturmlandungTeil:
    """Was das Gefecht fuer STURMLANDUNG tut. Ein Anteil wie SchlachtTeil."""

    @property
    def sturmlandung(self) -> bool:
        return bool(getattr(self, "regeln", {}).get("sturmlandung")) and not self.in_lobby

    # ---- Aufbau (Gastgeber) ------------------------------------------------------
    def sl_anlegen(self) -> None:
        """Drei Masten je Team, verteilt um den Anker der eigenen Seite."""
        for m in self.__dict__.get("sl_masten", ()):
            m.lebt = False
        self.sl_masten = []
        zonen = getattr(self, "einstiegszonen", None) or []
        e = self.welt.ebene(0)
        rnd = random.Random(getattr(self, "_bot_seed", None) or 1780)
        anker = [pygame.Vector2(zonen[i]) if i < len(zonen) else
                 pygame.Vector2(e.pixel_breite * (0.2 + 0.6 * i), e.pixel_hoehe / 2) for i in (0, 1)]
        wege = self.welt.wege
        for team in (0, 1):
            grund = rnd.uniform(0, 360)
            gesetzt = []
            for i in range(SL["masten"]):
                stelle = None
                # Erst streng, dann lockerer (kleine Karten, Fels um den Anker):
                # Abstand und Weite schrumpfen, das Gebiet muss weiter stimmen.
                for faktor in (1.0, 0.7, 0.45, 0.25):
                    for _ in range(120):
                        w = grund + i * 360.0 / SL["masten"] + rnd.uniform(-40, 40) / faktor
                        d = rnd.uniform(SL["mast_weite"][0] * faktor, SL["mast_weite"][1])
                        p = anker[team] + pygame.Vector2(d, 0).rotate(w)
                        if not (64 < p.x < e.pixel_breite - 64 and 64 < p.y < e.pixel_hoehe - 64):
                            continue
                        if not self.welt.frei(p, SL["mast_radius"] + 10, 0):
                            continue
                        if wege is not None and wege.gebiet_bei(0, p) != wege.gebiet_bei(0, anker[team]):
                            continue
                        if any(p.distance_to(q) < SL["mast_abstand"] * faktor for q in gesetzt):
                            continue
                        stelle = p
                        break
                    if stelle is not None:
                        break
                if stelle is None:
                    stelle = pygame.Vector2(anker[team]) + pygame.Vector2(60 * i, 40)
                gesetzt.append(stelle)
                m = Funkmast(stelle, team, self._fraktion_fuer(0, team))
                self.welt.dazu(m)
                self.sl_masten.append(m)

    def sl_stehend(self, team: int) -> list:
        return [m for m in self.__dict__.get("sl_masten", ()) if m.team == team and m.lebt]

    # ---- Schritt (Gastgeber) -------------------------------------------------------
    def sl_schritt(self, dt: float) -> None:
        if not self.sturmlandung or not self.ist_gastgeber or self.vorbei:
            return
        if "sl_masten" not in self.__dict__:
            self.sl_anlegen()
        for team in (0, 1):
            if not self.sl_stehend(team):
                self.sieger_team = 1 - team
                self._runde_beenden(gewonnen=True)
                return

    # ---- Landung per Kapsel ------------------------------------------------------------
    def sl_landen(self, k) -> None:
        """Nach dem Einstieg: der Ort wird eine Kapsellandung."""
        if not self.sturmlandung or not self.ist_gastgeber or not 0 <= getattr(k, "team", -1) < 2:
            return
        ziel = self._sl_landeplatz(k)
        if ziel is None:
            return
        # Seit 0.34.182 faellt man aus der Hoehe und lenkt (absprung.py) -
        # vorher stand man sofort unten (gemeldet).
        if self.absprung_starten(k, ziel):
            return
        k.pos.update(ziel)
        if hasattr(k, "vorher"):
            k.vorher.update(ziel)
        k.unverwundbar = max(getattr(k, "unverwundbar", 0.0), SL["schutz"])
        from . import kapsel as kapsel_modul
        from .entities import schaden_an
        winkel = random.uniform(0, 360)
        self.welt.explosion(pygame.Vector2(ziel), 0, kapsel_modul.kodieren(SL["kapsel_laenge"], seite_mit_lack(k), winkel),
                            "kapsel_einschlag")
        # Alle Kaempfer direkt (nicht welt.nahe: das Raster zieht erst im
        # naechsten Schritt nach, wer gerade eingesetzt wurde, fehlte darin).
        for w in list(self.kaempfer.values()):
            if w is k or not w.lebt or w.team == k.team or int(w.ebene) != 0:
                continue
            if w.pos.distance_to(ziel) <= SL["quetschen_weite"]:
                schaden_an(w, SL["quetschen"], (w.pos - ziel) * 4.0, k, "spreng", ziel)

    def _sl_landeplatz(self, k):
        rnd = random.Random()
        anker = [m.pos for m in self.sl_stehend(k.team)]
        anker += [x.pos for x in self.kaempfer.values()
                  if x is not k and x.team == k.team and x.lebt and not x.am_boden and int(x.ebene) == 0]
        e = self.welt.ebene(0)
        wege = self.welt.wege
        for _ in range(60):
            if anker:
                p = rnd.choice(anker) + pygame.Vector2(rnd.uniform(*SL["landen_weite"]), 0).rotate(rnd.uniform(0, 360))
            else:
                p = pygame.Vector2(rnd.uniform(64, e.pixel_breite - 64), rnd.uniform(64, e.pixel_hoehe - 64))
            if not (32 < p.x < e.pixel_breite - 32 and 32 < p.y < e.pixel_hoehe - 32):
                continue
            if not self.welt.frei(p, 14.0, 0):
                continue
            if not e.begehbar(int(p.x // K.TILE), int(p.y // K.TILE)):
                continue
            if wege is not None and anker and wege.gebiet_bei(0, p) < 0:
                continue
            return p
        return None

    def sturm_ziel(self, k):
        """Fuer Bots ohne Gegner im Blick: zu einem Masten der anderen (die
        meisten) oder zu einem eigenen, der bedroht sein koennte."""
        if not self.sturmlandung:
            return None
        rnd = random.Random(k.nummer * 7 + int(self.welt.zeit // 20))
        feind = self.sl_stehend(1 - k.team)
        eigen = self.sl_stehend(k.team)
        if feind and (not eigen or rnd.random() < SL["bots_angriff"]):
            m = min(feind, key=lambda m: m.pos.distance_to(k.pos) + rnd.uniform(0, 600))
        elif eigen:
            m = rnd.choice(eigen)
        else:
            return None
        return pygame.Vector2(m.pos), 0

    # ---- Netz und Anzeige ---------------------------------------------------------------
    def sl_meldung(self):
        if not self.sturmlandung or "sl_masten" not in self.__dict__:
            return None
        return [len(self.sl_stehend(0)), len(self.sl_stehend(1))]

    def sl_uebernehmen(self, m) -> None:
        try:
            self.sl_zahl = [int(m[0]), int(m[1])]
        except (TypeError, ValueError, IndexError):
            pass

    def sl_text(self) -> str:
        if not self.sturmlandung:
            return ""
        if self.ist_gastgeber and "sl_masten" in self.__dict__:
            zahl = [len(self.sl_stehend(0)), len(self.sl_stehend(1))]
        else:
            zahl = self.__dict__.get("sl_zahl")
            if zahl is None:
                return ""
        return "STURMLANDUNG  -  FUNKMASTEN  %s %d : %d %s" % (
            K.TEAMS["namen"][0], zahl[0], zahl[1], K.TEAMS["namen"][1])

    def sl_zeichnen(self, ziel) -> None:
        text = self.sl_text()
        if not text:
            return
        from .font import SCHRIFT
        breite = SCHRIFT.breite(text, 1) + 16
        r = pygame.Rect(K.GAME_W // 2 - breite // 2, 26, breite, 13)
        pygame.draw.rect(ziel, (16, 14, 12), r)
        pygame.draw.rect(ziel, K.C_AMBER, r, 1)
        SCHRIFT.zeichnen(ziel, text, K.GAME_W // 2, r.y + 4, K.C_CREAM, 1, ausrichtung="mitte")


# Das Bild der Masten steht in art.py (funkmast_rot, funkmast_blau): dort
# registriert, bevor irgendein Spiel laeuft (Test: jedes BILD_MASS hat einen Zeichner).
