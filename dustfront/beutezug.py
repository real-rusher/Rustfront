"""
DUSTFRONT - BEUTEZUG: zwei Teams und die Horde (seit 0.34.177)
==============================================================

Gewuenscht: Zombies "mit anderen Konzepten kombinieren", Modi mit Teams,
Hoellenkapseln und die neuen Fahrzeuge auf neue Arten einsetzen.

* Zwei Teams kaempfen gegeneinander - und die Zombiewellen aus PVE gegen
  beide. Jeder Zombie bringt seinem Team `zombie` Punkte, jeder Gegner aus
  Fleisch und Blut einen (wie in TEAM).
* **Die Beute** ist der Boss einer Welle: wer ihn erlegt, bringt seinem Team
  `boss` Punkte - und eine Hoellenkapsel mit einem Mech schlaegt neben ihm
  ein (die Arten der Reihe nach). Man jagt also den Boss, waehrend das andere
  Team einem genau das wegschnappen will.
* Wer zuerst die Punkte der Runde hat (ENDE NACH ABSCHUESSEN), gewinnt.
"""

from __future__ import annotations

import pygame

from . import config as K

BZ = K.BEUTEZUG


class BeutezugTeil:
    """Was das Gefecht fuer BEUTEZUG tut. Ein Anteil wie SchlachtTeil."""

    @property
    def beutezug(self) -> bool:
        # Im Testmodus auch ohne die Spielart (Zeile BEUTEZUG, `bz_test`).
        an = bool(getattr(self, "regeln", {}).get("beutezug")) or bool(self.__dict__.get("bz_test"))
        return an and not self.in_lobby

    def beutezug_gegner_tot(self, g, von) -> None:
        """Ein Zombie oder Boss ist gefallen (Gastgeber, KampfGegner.sterben)."""
        if not self.beutezug or not self.ist_gastgeber or self.vorbei:
            return
        wer = getattr(von, "von", von)
        team = getattr(wer, "team", -1)
        if not 0 <= team < len(self.teampunkte):
            return
        boss = bool(getattr(g, "ist_boss", False))
        self.teampunkte[team] += BZ["boss"] if boss else BZ["zombie"]
        if not boss:
            return
        self.nachschub_an = True
        from .schlacht import Dropzone
        arten = BZ["mechs"]
        nr = self.__dict__.get("bz_nummer", 0)
        self.bz_nummer = nr + 1
        art = arten[nr % len(arten)]
        punkt = pygame.Vector2(g.pos)
        for r in range(0, 260, 20):
            q = punkt + pygame.Vector2(r, 0).rotate(37.0 * r)
            if self.welt.frei(q, 40.0, 0):
                punkt = q
                break
        zone = Dropzone(punkt, team, art, 0.0, einmalig=True)
        zone.rest = K.SCHLACHT["abwurf"]["vorlauf_kauf"]
        self.dropzonen.append(zone)
        self.welt.klang("anflug", 1.0)
        self._meldung = "%s ERLEGT DEN BOSS - %s KOMMT" % (
            K.TEAMS["namen"][team], K.MECHS.get(art, {}).get("name", "EIN MECH"))
        self._meldung_rest = 4.0
