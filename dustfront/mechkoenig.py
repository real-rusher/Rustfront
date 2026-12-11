"""
DUSTFRONT - MECHKOENIG: klein und schnell, zwei Teams (seit 0.34.175)
====================================================================

Gewuenscht: neue Spielmodi, "auch simplere, die nur fuer ein paar Spieler
gemacht sind", mit den neuen Fahrzeugen. Hier ist es ein einziger Mech:

* Zu Rundenbeginn landet ein Mech am Schirm irgendwo in der Mitte der Karte
  (Dropzone mit Leuchtfackeln, schlacht.py). Wer drinsitzt, bringt seinem
  Team je Sekunde `punkte_je_s` Punkte. Abschuesse zaehlen nicht.
* Faellt der Mech, landet nach `pause` Sekunden ein anderer (die Arten der
  Reihe nach) an einer anderen Stelle. Er hat `leben_faktor` mal so viel
  Leben wie sonst - jeder will ihn, also schiesst jeder auf ihn.
* Wer zuerst `ziel` Punkte hat, gewinnt.

Die Zerstoerung gilt wie sonst: der Mech zertritt Kisten und faellt Baeume,
Explosionen reissen Deckung weg - die Mitte wird von Runde zu Runde offener.
"""

from __future__ import annotations

import math
import random

import pygame

from . import config as K

MK = K.MECHKOENIG


class MechkoenigTeil:
    """Was das Gefecht fuer MECHKOENIG tut. Ein Anteil wie SchlachtTeil."""

    @property
    def mechkoenig(self) -> bool:
        # Im Testmodus auch ohne die Spielart (Zeile MECHKOENIG HIER, `mk_test`).
        an = bool(getattr(self, "regeln", {}).get("mechkoenig")) or bool(self.__dict__.get("mk_test"))
        return an and not self.in_lobby

    def mk_anlegen(self) -> None:
        self.mk_nummer = 0
        self.mk_rest = float(MK["erster"])
        self.mk_mech = None
        self.mk_zone = None
        self.mk_konto = [0.0, 0.0]
        self.nachschub_an = True

    def mk_schritt(self, dt: float) -> None:
        if not self.mechkoenig:
            return
        self.nachschub_an = True
        if not self.ist_gastgeber or self.vorbei:
            return
        if not hasattr(self, "mk_rest"):
            self.mk_anlegen()
        b = self.mk_mech
        if b is None and self.mk_zone is not None and self.mk_zone.fahrzeug is not None:
            # Gelandet: das ist der Koenig.
            b = self.mk_mech = self.mk_zone.fahrzeug
            b.max_leben *= MK["leben_faktor"]
            b.leben = b.max_leben
            b.mk_koenig = True
            self.mk_zone = None
            self._meldung = "DER MECH IST GELANDET"
            self._meldung_rest = 2.5
        if b is not None and (getattr(b, "kaputt", False) or not getattr(b, "lebt", True)):
            self.mk_mech = None
            self.mk_rest = float(MK["pause"])
            self._meldung = "DER MECH IST GEFALLEN - DER NAECHSTE KOMMT"
            self._meldung_rest = 2.5
            b = None
        if b is None and self.mk_zone is None:
            self.mk_rest -= dt
            if self.mk_rest <= 0.0:
                self._mk_abwurf()
            return
        if b is None:
            return
        fahrer = getattr(b, "fahrer", None)
        team = getattr(fahrer, "team", -1)
        if 0 <= team < 2:
            self.mk_konto[team] += MK["punkte_je_s"] * dt
            ganz = int(self.mk_konto[team])
            if ganz:
                self.mk_konto[team] -= ganz
                self.teampunkte[team] += ganz
                if hasattr(fahrer, "zaehlen"):
                    fahrer.zaehlen("erobert", float(ganz))
            if self.teampunkte[team] >= self.mk_ziel():
                if self.__dict__.get("mk_test"):
                    self.mk_test = False           # Testmodus: nur melden
                    self.melde("MECHKÖNIG: %s GEWINNT" % K.TEAMS["namen"][team])
                    return
                self.sieger_team = team
                self._runde_beenden(gewonnen=True)

    def mk_bot_ziel(self, k):
        """Wohin ein Bot ohne Gegner im Blick zieht (seit 0.34.181, gemeldet:
        manche Spielarten "funktionieren ueberhaupt nicht" - in MECHKOENIG
        stieg kein Bot ein, und mit Bots stand es nach Minuten 0:0): zum Mech,
        ist er frei oder faehrt ihn das andere Team; faehrt ihn das eigene, in
        seine Naehe (Geleit); ist keiner da, zur Stelle, an der er landet."""
        b = self.__dict__.get("mk_mech")
        if k.fahrzeug is not None and (k.fahrzeug is b or getattr(k.fahrzeug, "ist_mech", False)):
            return None
        # Seit 0.34.195 auch am Steuer eines anderen Wagens: zum Mech, und
        # daneben steigt er um (mk_umsteigen). Sonst fuhren die Bots, die zu
        # Rundenbeginn einen Buggy nahmen, ziellos ueber die Karte, und zu Fuss
        # kam keiner rechtzeitig hin - es stand oft lange 0:0.
        if b is not None and not getattr(b, "kaputt", False):
            fahrer = getattr(b, "fahrer", None)
            if fahrer is not None and getattr(fahrer, "team", -1) == k.team:
                rnd = random.Random(k.nummer * 13 + int(self.welt.zeit // 8))
                return b.pos + pygame.Vector2(rnd.uniform(120, 260), 0).rotate(rnd.uniform(0, 360)), 0
            return pygame.Vector2(b.pos), 0
        zone = self.__dict__.get("mk_zone")
        if zone is not None:
            return pygame.Vector2(zone.pos), 0
        e = self.welt.ebene(0)
        return pygame.Vector2(e.pixel_breite / 2, e.pixel_hoehe / 2), 0

    def mk_umsteigen(self, k, b) -> bool:
        """Ein Bot am Steuer eines anderen Wagens steigt neben dem freien Mech
        aus (seit 0.34.195) - danach nimmt er den Mech (bots._zum_fahrzeug zieht
        ihn jedem Buggy vor, FAHRZEUG_VORZUG)."""
        if not self.mechkoenig or b is None or not getattr(k, "darf_fahren", False):
            return False                # wer nicht fahren darf, stuende sonst nur davor
        m = self.__dict__.get("mk_mech")
        if m is None or m is b or getattr(m, "kaputt", False) or getattr(m, "fahrer", None) is not None:
            return False
        return b.pos.distance_to(m.pos) <= MK["umsteigen"]

    def mk_ziel(self) -> int:
        return int(self.ende_wert) if self.ende_art == "abschuesse" and self.ende_wert else int(MK["ziel"])

    def _mk_abwurf(self) -> None:
        from .schlacht import Dropzone
        arten = MK["arten"]
        art = arten[self.mk_nummer % len(arten)]
        self.mk_nummer += 1
        punkt = self._mk_landeplatz()
        zone = Dropzone(punkt, -1, art, self._bot_rnd.uniform(0, 360) if hasattr(self, "_bot_rnd") else 0.0,
                        einmalig=True)
        zone.rest = K.SCHLACHT["abwurf"]["vorlauf_kauf"]
        self.dropzonen.append(zone)
        self.mk_zone = zone
        self.welt.klang("anflug", 0.9)
        self._meldung = "%s IM ANFLUG" % K.MECHS[art]["name"] if art in K.MECHS else "MECH IM ANFLUG"
        self._meldung_rest = 3.0

    def _mk_landeplatz(self) -> pygame.Vector2:
        """Frei und erreichbar, im mittleren Teil der Karte, nicht da, wo
        der letzte lag."""
        from .world import freier_punkt
        e = self.welt.ebene(0)
        mitte = pygame.Vector2(e.pixel_breite / 2, e.pixel_hoehe / 2)
        rnd = random.Random(int(self.welt.zeit * 13) + self.mk_nummer)
        alt = self.__dict__.get("_mk_alt")
        for _ in range(200):
            p = freier_punkt(self.welt, 0, rnd)
            if p.distance_to(mitte) > min(e.pixel_breite, e.pixel_hoehe) * MK["mitte_anteil"]:
                continue
            if alt is not None and p.distance_to(alt) < MK["weg_vom_letzten"]:
                continue
            if not self.welt.frei(p, 40.0, 0):
                continue
            self._mk_alt = p
            return p
        self._mk_alt = mitte
        return mitte

    def mk_text(self) -> str:
        if not self.mechkoenig:
            return ""
        rot, blau = (self.teampunkte + [0, 0])[:2]
        return "MECHKÖNIG  -  %s %d : %d %s  -  ZIEL %d" % (
            K.TEAMS["namen"][0], rot, blau, K.TEAMS["namen"][1], self.mk_ziel())

    def mk_zeichnen(self, ziel) -> None:
        text = self.mk_text()
        if not text:
            return
        from .font import SCHRIFT
        breite = SCHRIFT.breite(text, 1) + 16
        r = pygame.Rect(K.GAME_W // 2 - breite // 2, 26, breite, 13)
        pygame.draw.rect(ziel, (16, 14, 12), r)
        pygame.draw.rect(ziel, K.C_AMBER, r, 1)
        SCHRIFT.zeichnen(ziel, text, K.GAME_W // 2, r.y + 4, K.C_CREAM, 1, ausrichtung="mitte")
        # Ein Pfeil am Rand zeigt, wo der Mech ist (oder landet).
        ich = self.ich
        b = self.__dict__.get("mk_mech_pos")
        if ich is None or b is None or not hasattr(self, "kamera"):
            return
        p = self.kamera.zu_bild(pygame.Vector2(b))
        if 0 <= p.x < K.GAME_W and 0 <= p.y < K.GAME_H:
            return
        mitte = pygame.Vector2(K.GAME_W / 2, K.GAME_H / 2)
        hin = pygame.Vector2(p) - mitte
        if hin.length_squared() < 1.0:
            return
        hin.scale_to_length(min(K.GAME_W, K.GAME_H) * 0.42)
        q = mitte + hin
        w = math.atan2(hin.y, hin.x)
        spitze = [(q.x + math.cos(w) * 8, q.y + math.sin(w) * 8),
                  (q.x + math.cos(w + 2.5) * 6, q.y + math.sin(w + 2.5) * 6),
                  (q.x + math.cos(w - 2.5) * 6, q.y + math.sin(w - 2.5) * 6)]
        pygame.draw.polygon(ziel, K.C_AMBER, spitze)

    def mk_merken(self) -> None:
        """Wo der Mech (oder seine Landezone) ist - fuer den Pfeil, auch beim
        Gast (aus den Fahrzeugen und Dropzonen, die er ohnehin bekommt)."""
        if not self.mechkoenig:
            return
        pos = None
        for b in getattr(self, "fahrzeuge", ()):
            if getattr(b, "ist_mech", False) and not getattr(b, "kaputt", False):
                pos = (b.pos.x, b.pos.y)
                break
        if pos is None:
            for z in getattr(self, "dropzonen", ()):
                if z.art in K.MECH_ARTEN:
                    pos = (z.pos.x, z.pos.y)
                    break
        self.mk_mech_pos = pos
