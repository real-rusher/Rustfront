"""
DUSTFRONT - UEBERFALL: Koop gegen eine Kolonne (seit 0.34.195)
==============================================================

Gewuenscht: *"ein neuer Modus, Ueberfall, wo man auf einer neuen, sehr
diversen und vielseitigen Karte eine Kolonne ueberfallen muss, die mit vielen
Bots und Fahrzeugen (alle sollen vertreten sein und laufende Bots) sich in
einer Formation bewegt. Man muss bestimmte Fahrzeuge von denen zerstoeren und
hat dafuer pro Spieler sehr viele Punkte zur Verfuegung. Respawns sind
begrenzt und passieren nur an bestimmten Stationen auf der Map."*

* Alle Menschen sind ROT (dazu KI-Verbuendete nach der Regel
  KI-UNTERSTUETZUNG). BLAU ist nur die Kolonne: alle Fahrzeugarten mit
  Fahrer und mehrere Trupps zu Fuss (kolonne.py, K.KOLONNE aufstellung).
* Die Kolonne faehrt die `strasse:` der Karte (HEERSTRASSE) zum `depot:`.
  Drei Wagen sind **Ziele** (K.UEBERFALL ziele): auf dem Boden, am Bildrand,
  auf Karte und Minikarte markiert. Sind alle zerstoert, gewinnt ROT. Kommt
  einer ins Depot und keiner ist mehr unterwegs - oder hat ROT keine Leben
  mehr, oder ist die Zeit um -, gewinnt BLAU.
* Jeder hat zu Beginn viele Nachschubpunkte (Regel STARTPUNKTE) und alles
  ist frei (kein FREISCHALTEN). Nichts faellt naeher als `abwurf_abstand` an
  der Kolonne.
* **Stationen** (die Basen von ROT auf der Karte): nur dort steigt man
  wieder ein, und nur so oft, wie die Regel WIEDEREINSTIEG sagt. Ist die
  Kolonne naeher als `station_sperre`, ist die Station gesperrt.

Gerechnet wird beim Gastgeber; der Gast bekommt Ziele, Fortschritt, Form,
Zeit, gesperrte Stationen und die Leben mit der Schlacht-Meldung (`uf`).
"""

from __future__ import annotations

import math
import random

import pygame

from . import config as K
from .kolonne import Kolonne

UF = K.UEBERFALL
UNTERWEGS, ZERSTOERT, DURCH = 0, 1, 2
ZIEL_FARBE = (255, 70, 190)


def strecke_lesen(text) -> list:
    """`x,y x,y ...` (Kacheln) -> Punkte in Pixeln (Kachelmitte)."""
    raus = []
    for teil in str(text or "").split():
        try:
            x, y = teil.split(",")
            raus.append(pygame.Vector2((int(x) + 0.5) * K.TILE, (int(y) + 0.5) * K.TILE))
        except ValueError:
            continue
    return raus


class UeberfallTeil:
    """Was das Gefecht fuer UEBERFALL tut. Ein Anteil wie StellungTeil."""

    @property
    def ueberfall(self) -> bool:
        return bool(getattr(self, "regeln", {}).get("ueberfall")) and not self.in_lobby

    # ---- Karte -------------------------------------------------------------------
    def _uf_kopf(self) -> dict:
        return getattr(self, "karte_kopf", None) or {}

    def uf_strasse(self) -> list:
        """Die Route der Kolonne. Ohne `strasse:` im Kopf: vom Aufmarsch
        (Basis BLAU) zur Basis ROT, die am weitesten weg ist, zu Fuss gesucht."""
        pts = strecke_lesen(self._uf_kopf().get("strasse"))
        if len(pts) >= 2:
            return pts
        from .armee import route_suchen
        start = self.schlacht_basis(1) if hasattr(self, "schlacht_basis") else None
        e = self.welt.ebene(0)
        if start is None:
            start = pygame.Vector2(200.0, e.pixel_hoehe / 2.0)
        basen = self.front_basen(0) if hasattr(self, "front_basen") else []
        ende = max((b.pos for b in basen), key=lambda p: p.distance_to(start), default=None)
        if ende is None:
            ende = pygame.Vector2(e.pixel_breite - 200.0, e.pixel_hoehe / 2.0)
        route = route_suchen(self.welt, 0, start, ende)
        return route if len(route) >= 2 else [pygame.Vector2(start), pygame.Vector2(ende)]

    def uf_depot(self):
        try:
            x0, y0, x1, y1 = (int(v) for v in str(self._uf_kopf()["depot"]).split()[:4])
            return pygame.Rect(x0 * K.TILE, y0 * K.TILE, (x1 - x0 + 1) * K.TILE, (y1 - y0 + 1) * K.TILE)
        except (KeyError, TypeError, ValueError):
            strasse = self.uf_strasse()
            p = strasse[-1]
            return pygame.Rect(int(p.x) - 4 * K.TILE, int(p.y) - 4 * K.TILE, 8 * K.TILE, 8 * K.TILE)

    def uf_stationen(self) -> list:
        """Die Stationen von ROT (Basen der Seite 0)."""
        return self.front_basen(0) if hasattr(self, "front_basen") else []

    # ---- Aufbau (Gastgeber) -----------------------------------------------------
    def uf_zuruecksetzen(self) -> None:
        """Zu einer neuen Partie: die Kolonne der alten ist weg (ihre Wagen
        und Bots raeumt das Gefecht selbst)."""
        for name in ("uf_kolonne", "uf_status", "uf_rest", "uf_gesperrt", "uf_ende", "_uf_takt",
                     "uf_gast", "uf_leben_gast", "_uf_begleiter"):
            self.__dict__.pop(name, None)

    def _uf_stufe(self, wert: str) -> float:
        s = getattr(self, "stufe", None) or K.SCHWIERIGKEIT[K.SCHWIERIGKEIT_VORGABE]
        return float(s.get(wert, 1.0))

    def ueberfall_anlegen(self) -> None:
        KO = K.KOLONNE
        menschen = [k for k in self.kaempfer.values() if not getattr(k, "ist_bot", False)]
        groesse = KO["trupp"] * self._uf_stufe("anzahl") * (1.0 + KO["trupp_je_spieler"] * max(0, len(menschen) - 1))
        groesse = max(3, min(8, int(round(groesse))))
        umwege = [strecke_lesen(self._uf_kopf().get("umweg%d" % i)) for i in range(1, 5)]
        rnd = random.Random(self._bot_rnd.random())
        self.uf_kolonne = kol = Kolonne(self, 1, self.uf_strasse(), [u for u in umwege if len(u) >= 2],
                                        self.uf_depot(), rnd)
        kol.aufstellen(KO["aufstellung"], groesse, {art: name for art, name in UF["ziele"]})
        self.uf_status = {gl.ziel_name: UNTERWEGS for gl in kol.ziele()}
        self.uf_rest = float(UF["zeit"]) * self._uf_stufe("zeit")
        self.uf_gesperrt = set()
        self._uf_begleiter = set()
        self._uf_bepunktet = set()
        self.welt.explosion_log = []
        self.welt.klang("rundenstart", 0.8)
        self._meldung = "ÜBERFALL: DIE KOLONNE RÜCKT AN - ZERSTÖRT %d ZIELE" % len(self.uf_status)
        self._meldung_rest = 4.0

    # ---- Schritt (Gastgeber) -------------------------------------------------------
    def ueberfall_schritt(self, dt: float) -> None:
        tk = self.__dict__.get("uf_test_kolonne")
        if tk is not None and self.ist_gastgeber:
            tk.schritt(dt)            # Testmodus: die Kolonne aus dem Spawner (seit 0.34.195)
        if not self.ueberfall or not self.ist_gastgeber or self.vorbei:
            return
        if "uf_kolonne" not in self.__dict__:
            self.ueberfall_anlegen()
        kol = self.uf_kolonne
        kol.schritt(dt)
        self._uf_takt = self.__dict__.get("_uf_takt", 0.0) - dt
        if self._uf_takt > 0.0:
            return
        self._uf_takt = 0.25
        self._uf_punkte_geben()
        self._uf_stationen_pruefen()
        self._uf_ziele_buchen()
        self.uf_rest = max(0.0, self.uf_rest - 0.25)
        self._uf_ende_pruefen()

    def _uf_punkte_geben(self) -> None:
        """Die Startpunkte (Regel STARTPUNKTE) - einmal je Mensch und Partie,
        auch wer spaeter dazukommt."""
        punkte = int(getattr(self, "regelwerk", {}).get("uf_punkte", UF["punkte_start"]) or 0)
        for k in self.kaempfer.values():
            if getattr(k, "ist_bot", False) or k.team != 0 or k.nummer in self._uf_bepunktet:
                continue
            self._uf_bepunktet.add(k.nummer)
            k.schlacht_punkte = max(int(getattr(k, "schlacht_punkte", 0)), punkte)

    def uf_station_vorgabe(self):
        """Wo ROT ohne eigene Wahl einsteigt: an der ersten freien Station
        vor der Kolonne mit etwas Vorsprung (dort legt man den Hinterhalt) -
        sonst an der freien, die ihr am naechsten ist."""
        frei = [b for b in self.uf_stationen() if not self.uf_station_gesperrt(b.nr)]
        if not frei:
            return None
        kol = self.__dict__.get("uf_kolonne")
        if kol is None:
            return frei[0]
        voraus = []
        for b in frei:
            s, _ab = kol.strasse.projektion(b.pos)
            if s >= kol.kopf + UF["vorsprung"]:
                voraus.append((s, b))
        if voraus:
            return min(voraus, key=lambda x: x[0])[1]
        mitte = kol.mitte()
        return min(frei, key=lambda b: b.pos.distance_to(mitte)) if mitte is not None else frei[0]

    def _uf_stationen_pruefen(self) -> None:
        orte = [gl.ort() for gl in self.uf_kolonne.glieder if gl.lebt() and gl.rolle != "luft"]
        orte = [o for o in orte if o is not None]
        weite2 = UF["station_sperre"] ** 2
        self.uf_gesperrt = {b.nr for b in self.uf_stationen()
                            if any(o.distance_squared_to(b.pos) < weite2 for o in orte)}

    def _uf_ziele_buchen(self) -> None:
        """Zerstoerte Ziele: Punkte fuer alle von ROT und noch einmal fuer den,
        der es war. Andere Wagen der Kolonne: ein kleiner Zuschlag."""
        p = UF["punkte"]
        for gl in self.uf_kolonne.glieder:
            b = gl.fahrzeug
            if b is None:
                continue
            if gl.ist_ziel:
                alt = self.uf_status.get(gl.ziel_name, UNTERWEGS)
                if alt == UNTERWEGS and b.kaputt:
                    self.uf_status[gl.ziel_name] = ZERSTOERT
                    von = getattr(b.kaputt_von, "von", b.kaputt_von)
                    for k in self.kaempfer.values():
                        if k.team == 0:
                            self.schlacht_punkte(k, p["ziel"], "%s ZERSTÖRT" % gl.ziel_name)
                    if von is not None and getattr(von, "team", -1) == 0:
                        self.schlacht_punkte(von, p["ziel_selbst"], "VOLLTREFFER")
                        if hasattr(von, "zaehlen"):
                            von.zaehlen("erobert")
                    offen = sum(1 for s in self.uf_status.values() if s == UNTERWEGS)
                    self._meldung = "%s ZERSTÖRT - NOCH %d" % (gl.ziel_name, offen)
                    self._meldung_rest = 3.5
                    self.welt.klang("aufheben", 1.0)
                elif alt == UNTERWEGS and gl.durch:
                    self.uf_status[gl.ziel_name] = DURCH
                    self._meldung = "%s HAT DAS DEPOT ERREICHT" % gl.ziel_name
                    self._meldung_rest = 3.5
                    self.welt.klang("piepen", 1.0)
            elif b.kaputt and id(b) not in self._uf_begleiter:
                self._uf_begleiter.add(id(b))
                von = getattr(b.kaputt_von, "von", b.kaputt_von)
                if von is not None and getattr(von, "team", -1) == 0:
                    self.schlacht_punkte(von, p["begleiter"], "KOLONNE GETROFFEN")

    def _uf_ende_pruefen(self) -> None:
        status = list(self.uf_status.values())
        if status and all(s == ZERSTOERT for s in status):
            self._uf_ende(True, "ALLE ZIELE ZERSTÖRT")
            return
        if status and UNTERWEGS not in status:
            self._uf_ende(False, "DIE KOLONNE HAT DAS DEPOT ERREICHT")
            return
        menschen = [k for k in self.kaempfer.values() if not getattr(k, "ist_bot", False) and k.team == 0]
        if menschen and all(not k.lebt and self.uf_raus(k) for k in menschen):
            self._uf_ende(False, "KEINE LEBEN MEHR")
            return
        if self.uf_rest <= 0.0:
            self._uf_ende(False, "ZEIT ABGELAUFEN")

    def _uf_ende(self, rot_gewinnt: bool, grund: str) -> None:
        self.uf_ende = grund
        self.sieger_team = 0 if rot_gewinnt else 1
        self._meldung = grund
        self._meldung_rest = 5.0
        self._runde_beenden(gewonnen=rot_gewinnt)

    # ---- Leben und Stationen -------------------------------------------------------
    def uf_leben_rest(self, k):
        """Wie oft `k` noch einsteigen darf - None: ohne Grenze."""
        if not self.ist_gastgeber:
            werte = self.__dict__.get("uf_leben_gast") or {}
            return werte.get(getattr(k, "nummer", -1))
        regel = int(getattr(self, "regelwerk", {}).get("uf_leben", UF["leben"]) or 0)
        if regel <= 0:
            return None
        return max(0, regel - int(getattr(k, "tode", 0)))

    def uf_raus(self, k) -> bool:
        """Gastgeber: hat `k` alle Wiedereinstiege verbraucht? Bei 6 steigt
        man nach dem 1. bis 6. Tod wieder ein, nach dem 7. nicht mehr."""
        regel = int(getattr(self, "regelwerk", {}).get("uf_leben", UF["leben"]) or 0)
        return regel > 0 and int(getattr(k, "tode", 0)) > regel

    def uf_station_gesperrt(self, nr: int) -> bool:
        return nr in (self.__dict__.get("uf_gesperrt") or ())

    def uf_station_frei(self, team: int) -> bool:
        return any(not self.uf_station_gesperrt(b.nr) for b in self.uf_stationen())

    def uf_tot(self, k, dt: float) -> bool:
        """Aus `_tote_abrechnen`: True, wenn `k` jetzt (noch) nicht wieder
        einsteigt - keine Leben mehr (dann `raus`) oder alle Stationen gesperrt."""
        if k.team != 0 or getattr(k, "verstaerkung", False):
            return False
        if self.uf_raus(k):
            k.raus = True
            return True
        if k.wieder_in - dt <= 0.0 and not self.uf_station_frei(0):
            k.wieder_in = 0.25            # alle Stationen gesperrt: warten
            return True
        return False

    # ---- Kaufen, Punkte, Ziele der Bots ------------------------------------------------
    def uf_kauf_pruefen(self, k, was: str, punkt) -> str:
        """Leer, wenn der Abwurf hier geht: nicht auf die Kolonne."""
        kol = self.__dict__.get("uf_kolonne")
        if kol is None:
            return ""
        for gl in kol.glieder:
            o = gl.ort() if gl.lebt() else None
            if o is not None and o.distance_to(punkt) < UF["abwurf_abstand"]:
                return "ZU NAH AN DER KOLONNE"
        return ""

    def uf_abschuss(self, opfer) -> tuple:
        return UF["punkte"]["abschuss"], "ABSCHUSS"

    def uf_bot_ziel(self, k):
        """Wohin ein Bot zieht, der niemanden sieht: ROT zum naechsten Ziel,
        ein versprengter Bot der Kolonne zu ihrer Mitte."""
        kol = self.__dict__.get("uf_kolonne")
        if kol is None:
            return None
        if k.team == 1:
            m = kol.mitte()
            return (pygame.Vector2(m), 0) if m is not None else None
        orte = [gl.ort() for gl in kol.ziele() if gl.lebt() and not gl.durch]
        orte = [o for o in orte if o is not None]
        if not orte:
            return None
        return pygame.Vector2(min(orte, key=lambda o: o.distance_squared_to(k.pos))), 0

    # ---- Netz -------------------------------------------------------------------------
    def uf_meldung(self) -> list:
        kol = self.__dict__.get("uf_kolonne")
        if not self.ueberfall or kol is None:
            return []
        ziele = []
        for gl in kol.ziele():
            b = gl.fahrzeug
            ziele.append([gl.ziel_name, b.art, round(b.pos.x), round(b.pos.y),
                          self.uf_status.get(gl.ziel_name, UNTERWEGS),
                          int(round(100.0 * max(0.0, b.leben) / max(1.0, b.max_leben)))])
        leben = []
        for k in self.kaempfer.values():
            if k.team == 0 and not getattr(k, "verstaerkung", False):
                r = self.uf_leben_rest(k)
                leben.append([k.nummer, -1 if r is None else int(r)])
        return [kol.form_text(), int(round(kol.fortschritt() * 1000)), round(self.uf_rest, 1), ziele,
                sorted(self.uf_gesperrt), leben, kol.angekuendigt[:48]]

    def uf_uebernehmen(self, m) -> None:
        try:
            form, fort, rest, ziele, gesperrt, leben, funk = m
            self.uf_gast = dict(form=str(form), fortschritt=int(fort) / 1000.0, funk=str(funk),
                                ziele=[(str(n), str(a), pygame.Vector2(float(x), float(y)), int(s), int(l))
                                       for n, a, x, y, s, l in ziele])
            self.uf_rest = float(rest)
            self.uf_gesperrt = {int(n) for n in gesperrt}
            self.uf_leben_gast = {int(n): (None if int(r) < 0 else int(r)) for n, r in leben}
        except (TypeError, ValueError):
            return

    def uf_ziele_jetzt(self) -> list:
        """[(Name, Art, Ort, Status, Leben in Prozent)] - beim Gastgeber aus
        der Kolonne, beim Gast aus der Meldung."""
        if not self.ist_gastgeber:
            return list((self.__dict__.get("uf_gast") or {}).get("ziele", ()))
        kol = self.__dict__.get("uf_kolonne")
        if kol is None:
            return []
        raus = []
        for gl in kol.ziele():
            b = gl.fahrzeug
            raus.append((gl.ziel_name, b.art, pygame.Vector2(b.pos), self.uf_status.get(gl.ziel_name, UNTERWEGS),
                         int(round(100.0 * max(0.0, b.leben) / max(1.0, b.max_leben)))))
        return raus

    def _uf_anzeige(self) -> dict:
        if not self.ist_gastgeber:
            return self.__dict__.get("uf_gast") or {}
        kol = self.__dict__.get("uf_kolonne")
        if kol is None:
            return {}
        return dict(form=kol.form_text(), fortschritt=kol.fortschritt(), funk=kol.angekuendigt)

    # ---- Anzeige ---------------------------------------------------------------------
    def uf_zeichnen(self, ziel) -> None:
        """Oben: Ziele, Fortschritt der Kolonne, ihre Form, die Zeit. Darunter
        die eigenen Leben. Am Bildrand Pfeile zu den Zielen."""
        if not self.ueberfall:
            return
        from .font import SCHRIFT
        ziele = self.uf_ziele_jetzt()
        if not ziele:
            return
        a = self._uf_anzeige()
        offen = sum(1 for z in ziele if z[3] == UNTERWEGS)
        rest = max(0, int(math.ceil(float(self.__dict__.get("uf_rest", 0.0)))))
        text = "ÜBERFALL  -  ZIELE %d VON %d  -  KOLONNE %d%%  -  %s  -  %d:%02d" % (
            len(ziele) - offen, len(ziele), int(100 * float(a.get("fortschritt", 0.0))),
            a.get("form", ""), rest // 60, rest % 60)
        y = max(48, int(self.__dict__.get("_front_unten", 0)) + 2) if getattr(self, "front_an", False) else 48
        breite = SCHRIFT.breite(text, 1) + 16
        r = pygame.Rect(K.GAME_W // 2 - breite // 2, y, breite, 13)
        pygame.draw.rect(ziel, (18, 12, 16), r)
        pygame.draw.rect(ziel, ZIEL_FARBE, r, 1)
        SCHRIFT.zeichnen(ziel, text, K.GAME_W // 2, r.y + 4, K.C_CREAM, 1, ausrichtung="mitte")
        y = r.bottom + 2
        # Die Ziele einzeln: Name, Zustand.
        teile = []
        for name, _art, _ort, status, leben in ziele:
            teile.append(name + (" ZERSTÖRT" if status == ZERSTOERT else " IM DEPOT" if status == DURCH else " %d%%" % leben))
        zeile = "   ".join(teile)
        SCHRIFT.zeichnen(ziel, zeile, K.GAME_W // 2, y + 2, (255, 170, 220), 1, ausrichtung="mitte")
        y += 11
        ich = getattr(self, "ich", None)
        if ich is not None and ich.team == 0:
            r_leben = self.uf_leben_rest(ich)
            t = "WIEDEREINSTIEG: OHNE GRENZE" if r_leben is None else "WIEDEREINSTIEG: NOCH %d" % r_leben
            if not ich.lebt and not self.uf_station_frei(0):
                t += "  -  ALLE STATIONEN GESPERRT (KOLONNE NAH)"
            elif not ich.lebt and r_leben == 0:
                t = "KEINE LEBEN MEHR - ZUSCHAUEN"
            SCHRIFT.zeichnen(ziel, t, K.GAME_W // 2, y + 2, K.C_AMBER if r_leben != 0 else (255, 96, 72), 1,
                             ausrichtung="mitte")
        self._uf_pfeile(ziel, ziele)

    def _uf_pfeile(self, ziel, ziele) -> None:
        kamera = getattr(self, "kamera", None)
        if kamera is None:
            return
        from .font import SCHRIFT
        rand = 14
        feld = pygame.Rect(rand, rand + 70, K.GAME_W - 2 * rand, K.GAME_H - 2 * rand - 100)
        mitte = pygame.Vector2(K.GAME_W / 2, K.GAME_H / 2)
        belegt = []
        for name, _art, ort, status, _l in ziele:
            if status != UNTERWEGS:
                continue
            q = kamera.zu_bild(ort)
            if feld.collidepoint(q.x, q.y):
                continue
            hin = q - mitte
            if hin.length_squared() < 1.0:
                continue
            f = min(abs((feld.w / 2) / hin.x) if hin.x else 1e9, abs((feld.h / 2) / hin.y) if hin.y else 1e9)
            p = mitte + hin * f
            v = hin.normalize()
            quer = pygame.Vector2(-v.y, v.x)
            spitze = p + v * 7
            pts = [spitze, p - v * 5 + quer * 7, p - v * 5 - quer * 7]
            pygame.draw.polygon(ziel, (20, 6, 14), [(x + 1, y + 1) for x, y in pts])
            pygame.draw.polygon(ziel, ZIEL_FARBE, pts)
            tp = p - v * 16
            # Liegen zwei Ziele in derselben Richtung, die Namen untereinander
            # (sonst lagen sie uebereinander und waren nicht zu lesen).
            while any(abs(tp.x - alt.x) < 36.0 and abs(tp.y - alt.y) < 9.0 for alt in belegt):
                tp.y += 9.0
            belegt.append(pygame.Vector2(tp))
            SCHRIFT.zeichnen(ziel, name[:6], int(tp.x), int(tp.y) - 3, ZIEL_FARBE, 1, ausrichtung="mitte")

    def uf_boden_zeichnen(self, flaeche, ebene: int, ecke) -> None:
        """Auf den Boden: ein Ring um jedes Ziel (pulsierend, mit Namen) und
        jede Station - gesperrt mit rotem Kreuz."""
        if not self.ueberfall or ebene != 0:
            return
        from .font import SCHRIFT
        jetzt = pygame.time.get_ticks() / 1000.0
        for b in self.uf_stationen():
            q = b.pos - ecke
            gesperrt = self.uf_station_gesperrt(b.nr)
            farbe = (220, 60, 50) if gesperrt else (110, 220, 140)
            pygame.draw.circle(flaeche, farbe, (int(q.x), int(q.y)), 46, 2)
            if gesperrt:
                pygame.draw.line(flaeche, farbe, (q.x - 20, q.y - 20), (q.x + 20, q.y + 20), 3)
                pygame.draw.line(flaeche, farbe, (q.x - 20, q.y + 20), (q.x + 20, q.y - 20), 3)
            SCHRIFT.zeichnen(flaeche, "STATION " + b.name + (" - GESPERRT" if gesperrt else ""),
                             int(q.x), int(q.y) + 50, farbe, 1, ausrichtung="mitte")
        for name, _art, ort, status, _l in self.uf_ziele_jetzt():
            if status != UNTERWEGS:
                continue
            q = ort - ecke
            puls = 0.5 + 0.5 * math.sin(jetzt * 5.0)
            r = int(40 + 6 * puls)
            pygame.draw.circle(flaeche, ZIEL_FARBE, (int(q.x), int(q.y)), r, 2)
            for i in range(4):
                v = pygame.Vector2(1, 0).rotate(i * 90 + jetzt * 30.0)
                pygame.draw.line(flaeche, ZIEL_FARBE, q + v * (r + 3), q + v * (r + 11), 2)
            SCHRIFT.zeichnen(flaeche, "ZIEL: " + name, int(q.x), int(q.y) - r - 10, ZIEL_FARBE, 1,
                             ausrichtung="mitte")

    def uf_auf_karte(self, ziel, punkt, mass_px: float, m: float = 1.0, namen: bool = False) -> None:
        """Karte und Minikarte: die Strasse, das Depot, die Ziele (Raute) und
        die Stationen (gesperrt rot)."""
        if not self.ueberfall:
            return
        pts = [punkt(p) for p in self.uf_strasse()]
        if len(pts) > 1:
            pygame.draw.lines(ziel, (150, 120, 90), False, pts, max(1, int(round(m))))
        d = self.uf_depot()
        a, b = punkt(pygame.Vector2(d.topleft)), punkt(pygame.Vector2(d.bottomright))
        pygame.draw.rect(ziel, K.TEAMS["kombi"][1]["hud"], (a[0], a[1], max(2, b[0] - a[0]), max(2, b[1] - a[1])),
                         max(1, int(round(m))))
        from .font import SCHRIFT
        for st in self.uf_stationen():
            q = punkt(st.pos)
            farbe = (220, 60, 50) if self.uf_station_gesperrt(st.nr) else (110, 220, 140)
            pygame.draw.circle(ziel, farbe, q, max(2, int(3 * m)), max(1, int(m)))
            if namen:
                SCHRIFT.zeichnen(ziel, st.name, q[0], int(q[1] + 4 * m + 2), farbe, 1, ausrichtung="mitte")
        blink = (pygame.time.get_ticks() // 300) % 2 == 0
        for name, _art, ort, status, _l in self.uf_ziele_jetzt():
            if status != UNTERWEGS:
                continue
            q = punkt(ort)
            r = max(3, int(4 * m * (1.25 if blink else 1.0)))
            rauten = [(q[0], q[1] - r), (q[0] + r, q[1]), (q[0], q[1] + r), (q[0] - r, q[1])]
            pygame.draw.polygon(ziel, ZIEL_FARBE, rauten)
            pygame.draw.polygon(ziel, (255, 230, 245), rauten, 1)
            if namen:
                SCHRIFT.zeichnen(ziel, name, q[0], int(q[1] + r + 3), ZIEL_FARBE, 1, ausrichtung="mitte")
