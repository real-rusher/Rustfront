"""
DUSTFRONT - Was in der Luft ist (seit 0.34.113)
===============================================

Gemeldet fuer den Tragschrauber: "wieder das Problem, dass Spieler den nicht
anvisieren koennten ... es soll spaeter mehr Helis geben, und man soll auch
hoch auf andere Etagen schiessen koennen". Die Regel, die das loest:

**Man schiesst auf das, worauf der Mauszeiger liegt - auch in der Luft.**
Alles, was in der Luft ist, wird um seine Hoehe nach oben versetzt gezeichnet.
Liegt der Mauszeiger auf diesem *Bild* (nicht auf seinem Schatten am Boden),
rastet das Ziel des Schuetzen auf den Ort darunter ein, und seine Kugeln
gehen auf das Luftziel: sie fliegen am Boden entlang (Mauern halten sie
auf), alles, was dazwischen steht, laesst sie durch, und sie treffen, wenn
sie unter dem Luftziel ankommen. Liegt der Zeiger daneben, schiesst man wie
immer auf den Boden. Dieselbe Regel gilt fuer jeden Schuetzen - Menschen,
Bots und Fahrzeuge - und fuer jedes Luftziel; fuer Helis und spaeter fuer
Ziele auf anderen Etagen kommt nur ein weiterer Eintrag in `luft_ziele`.

Was heute ein Luftziel ist, steht in `luft_ziele`. Wen alle treffen koennen
(Tragschrauber, Drohnen) und was nur Flak trifft (Abwuerfe am Schirm,
Fallschirmjaeger), sagt `nur_flak`.

Ausserdem hier: der Flug des Tragschraubers im Gefecht (Bomben, Aufklaerung)
und sein Zeichnen ueber allem.
"""

from __future__ import annotations

import math
import random

import pygame

from . import ausruestung as ausruestung_modul
from . import config as K
from . import fahrzeug as fahrzeug_modul
from . import effekte
from . import kapsel as kapsel_modul
from .font import SCHRIFT

S = K.SCHLACHT


class LuftZiel:
    """Ein Ziel in der Luft, wie die Zielregel es sieht. `pos` ist der Ort
    am Boden darunter, `versatz` wie viele Pixel hoeher sein Bild gezeichnet
    wird, `radius` wie gross es als Ziel ist (um sein Bild)."""

    __slots__ = ("objekt", "art", "fraktion", "pos", "versatz", "radius", "nur_flak", "_treffen")

    def __init__(self, objekt, art: str, fraktion, pos, versatz: float, radius: float,
                 nur_flak: bool, treffen) -> None:
        self.objekt = objekt
        self.art = art
        self.fraktion = fraktion
        self.pos = pygame.Vector2(pos)
        self.versatz = float(versatz)
        self.radius = float(radius)
        self.nur_flak = bool(nur_flak)
        self._treffen = treffen

    @property
    def bild_pos(self) -> pygame.Vector2:
        """Wo man es im Bild sieht (und wohin der Mauszeiger zeigt)."""
        return pygame.Vector2(self.pos.x, self.pos.y - self.versatz)

    @property
    def jetzt(self) -> pygame.Vector2:
        """Wo es *jetzt* ist (seit 0.34.135): eine Kugel prueft ihren Treffer
        hier. Vorher gegen `pos` - den Ort beim Schuss -, und ein fliegender
        Tragschrauber war dort nie mehr, wenn sie ankam."""
        p = getattr(self.objekt, "pos", None)
        return p if p is not None else self.pos

    @property
    def lebt(self) -> bool:
        return bool(getattr(self.objekt, "lebt", True))

    def trifft(self, p, extra: float, jetzt: bool = True) -> bool:
        """Liegt `p` (ein Ort am Boden) hoechstens `extra` vom Ziel weg? Ein
        Heli mit seinem langen Rumpf (fahrzeug.Tragschrauber.luft_abstand,
        seit 0.34.196), alles andere als Kreis. `jetzt`: wo es jetzt ist,
        sonst wo es beim Sammeln war."""
        ort = self.jetzt if jetzt else self.pos
        mass = getattr(self.objekt, "luft_abstand", None)
        if mass is not None:
            return mass(p, ort) <= extra
        return pygame.Vector2(p).distance_to(ort) <= self.radius + extra

    def treffen(self, menge: float, von, art=None, fahrzeug_menge=None, herkunft=None) -> None:
        """Seit 0.34.192 mit Schadensart, Blechschaden und Herkunft: ein
        Fahrzeug in der Luft nimmt sie wie am Boden (K.PANZERUNG). Alles
        andere in der Luft (Schirme, Springer, Drohnen) kennt keine Art."""
        if self.art == "fahrzeug":
            self._treffen(self, float(menge), von, art, fahrzeug_menge, herkunft)
            return
        self._treffen(self, float(menge), von)


class LuftTeil:
    """Ein Anteil des Gefechts."""

    # ---- Wer ist ein Luftziel ----------------------------------------------
    def luft_ziele(self) -> list:
        """Alle Luftziele (Gastgeber), je Rechenschritt einmal gemerkt."""
        jetzt = self.welt.zeit
        merk = self.__dict__.get("_lz_merk")
        if merk is not None and merk[0] == jetzt:
            return merk[1]
        liste = []
        hub = S["abwurf"]["bild_hub"]
        for ab in getattr(self, "abwuerfe", ()):
            if (getattr(ab, "gerissen", 0.0) > 0.0 or kapsel_modul.ist_kapsel(str(getattr(ab, "art", "")))
                    or getattr(ab, "art", "") == "truppenkapsel"):
                # Der Schirm ist ab, oder es ist eine Kapsel (seit 0.34.155, eine
                # halbe Sekunde im Fall; seit 0.34.164 auch Medkits und Munition,
                # seit 0.34.186 die Truppenkapsel): daran ist nichts zu schiessen.
                continue
            liste.append(LuftZiel(ab, "abwurf", "team%d" % ab.team if ab.team >= 0 else "", ab.pos,
                                  max(0.0, ab.hoehe) * hub, 26.0, True, self._abwurf_treffer))
        for k in self.kaempfer.values():
            hoch = getattr(k, "schirm_hoehe", 0.0)
            if hoch > 0.0 and k.lebt:
                liste.append(LuftZiel(k, "springer", k.fraktion, k.pos,
                                      hoch * S["abwurf"]["bild_hub"], 14.0, True,
                                      self._springer_treffer))
        for w in self.welt.wesen:
            if getattr(w, "hoch_oben", False) and w.lebt and isinstance(w, ausruestung_modul.Drohne):
                liste.append(LuftZiel(w, "drohne", getattr(w, "fraktion", ""), w.pos,
                                      K.HOCH_OBEN["hoehe"], 14.0, False, self._drohne_treffer))
        for b in getattr(self, "fahrzeuge", ()):
            if getattr(b, "ist_heli", False) and b.in_der_luft and not b.nur_bild:
                liste.append(LuftZiel(b, "fahrzeug", fahrzeug_modul.seite_von(b) or "", b.pos, b.hoehe,
                                      b.werte["luft_radius"], False, self._fahrzeug_luft_treffer))
        self._lz_merk = (jetzt, liste)
        return liste

    def luft_zeiger_zeichnen(self, ziel) -> None:
        """Zeigt der eigene Zeiger auf ein Luftziel, legt sich eine
        Zielklammer darum, mit LUFT (seit 0.34.138, gemeldet: "es soll
        visuell klarer sein, wann man in die Luft schiesst und wann nicht").
        Beim Gastgeber und beim Gast aus dem, was beide kennen."""
        ich = self.ich
        # Von jeder Ebene aus (seit 0.34.146): auch von einer Tafel schiesst man
        # in die Luft. Vorher nur von Ebene 0.
        if ich is None or not ich.lebt or self.pausiert:
            return
        maus = self.app.zu_spiel(pygame.mouse.get_pos())
        welt_maus = self.kamera.zu_welt(maus)
        # Der eigene Wagen ueber `_mein_wagen` (seit 0.34.235): `ich.fahrzeug` ist
        # beim Gast immer leer, sein Flakwagen bekam deshalb keine Klammer.
        mein = self._mein_wagen()
        flak = bool(getattr(mein, "flak", False))
        kandidaten = []
        for b in getattr(self, "fahrzeuge", ()):
            if getattr(b, "ist_heli", False) and getattr(b, "luft", False) and not b.kaputt:
                if b is mein or fahrzeug_modul.seite_von(b) == ich.fraktion:
                    continue
                kandidaten.append((pygame.Vector2(b.pos.x, b.pos.y - b.hoehe), b.werte["luft_radius"], b))
        for w in self.welt.wesen:
            if (getattr(w, "hoch_oben", False) and w.lebt and isinstance(w, ausruestung_modul.Drohne)
                    and getattr(w, "fraktion", "") != ich.fraktion):
                kandidaten.append((pygame.Vector2(w.pos.x, w.pos.y - K.HOCH_OBEN["hoehe"]), 14.0))
        if flak:
            for ab in getattr(self, "abwuerfe", ()):
                if kapsel_modul.ist_kapsel(str(getattr(ab, "art", ""))) or getattr(ab, "art", "") == "truppenkapsel":
                    continue
                hoch = max(0.0, getattr(ab, "hoehe", 0.0)) * S["abwurf"]["bild_hub"]
                kandidaten.append((pygame.Vector2(ab.pos.x, ab.pos.y - hoch), 26.0))
        fang = K.LUFT_ZIELEN["fang_extra"]
        for eintrag in kandidaten:
            ort, r = eintrag[0], eintrag[1]
            heli = eintrag[2] if len(eintrag) > 2 else None
            # Ein Heli mit seinem Rumpf (seit 0.34.196), wie luft_zielen.
            drauf = (heli.luft_abstand(welt_maus + pygame.Vector2(0, heli.hoehe)) <= fang
                     if heli is not None else ort.distance_to(welt_maus) <= r + fang)
            if drauf:
                z = self.kamera.zoom
                m = self.kamera.zu_bild(ort)
                g = int((r + 6) / z) + 3
                farbe = K.C_TEAL
                for sx in (-1, 1):
                    for sy in (-1, 1):
                        ex, ey = int(m.x + sx * g), int(m.y + sy * g)
                        pygame.draw.line(ziel, farbe, (ex, ey), (ex - sx * 5, ey), 1)
                        pygame.draw.line(ziel, farbe, (ex, ey), (ex, ey - sy * 5), 1)
                SCHRIFT.zeichnen(ziel, "LUFT", int(m.x), int(m.y - g - 9), farbe, 1, ausrichtung="mitte")
                return

    # ---- Einrasten ----------------------------------------------------------
    def luft_zielen(self, k) -> None:
        """Nach jeder Eingabe (Gastgeber): liegt der Zeiger auf dem Bild eines
        Luftziels, das `k` treffen darf und das nicht zu seiner Seite gehoert,
        rastet sein Ziel auf den Ort darunter ein."""
        k.luft_ziel = None
        ziel = getattr(k, "ziel", None)
        if ziel is None:
            return
        flak = bool(getattr(getattr(k, "fahrzeug", None), "flak", False))
        for lz in self.luft_ziele():
            if lz.nur_flak and not flak:
                continue
            if lz.fraktion and lz.fraktion == k.fraktion or lz.objekt is k:
                continue
            if lz.objekt is getattr(k, "fahrzeug", None):
                continue
            if lz.trifft(pygame.Vector2(ziel) + pygame.Vector2(0, lz.versatz), K.LUFT_ZIELEN["fang_extra"], False):
                k.luft_ziel = lz
                # Seit 0.34.135 haelt jeder vor, nicht nur die Flak (gemeldet:
                # "das Schiessen auf den Heli geht noch gar nicht ausser von
                # Bots im Flakwagen") - die Kugel flog dorthin, wo er beim Schuss
                # war, und kam an, wenn er laengst weiter war.
                k.ziel = self._vorhalten(k, lz)
                if getattr(k, "ist_bot", False) and not getattr(getattr(k, "fahrzeug", None), "flak", False):
                    # Ein Bot zu Fuss trifft nicht wie ein Mensch, der ruhig
                    # zielt (seit 0.34.138): ein Fehler im Kreis um den
                    # Vorhalt - etwa jede zweite Kugel geht vorbei. Seit
                    # 0.34.201 wandert er weich statt je Schritt neu.
                    k.ziel = k.ziel + self._luft_fehler(k, lz.radius * K.BOTS["luft_fehler"])
                # Nicht dicht vor die eigenen Fuesse (seit 0.34.201): sonst dreht
                # sich die Figur unter einem Heli im Kreis.
                nah = K.LUFT_ZIELEN["nah_mindest"]
                weg = k.ziel - k.pos
                if weg.length_squared() < nah * nah:
                    bild = pygame.Vector2(ziel) - k.pos
                    if bild.length_squared() < 1.0:
                        bild = pygame.Vector2(0, -1)
                    k.ziel = k.pos + bild.normalize() * nah
                return

    def _luft_fehler(self, k, fehl: float) -> pygame.Vector2:
        """Der Zielfehler eines Bots auf ein Luftziel: alle `luft_fehler_takt` s
        ein neuer Punkt im Kreis `fehl`, und dorthin gleitet er."""
        b = K.BOTS
        jetzt = float(getattr(self.welt, "zeit", 0.0))
        d = k.__dict__
        if jetzt >= d.get("_lf_bis", -1.0):
            d["_lf_soll"] = pygame.Vector2(fehl * math.sqrt(random.random()), 0).rotate(random.uniform(0.0, 360.0))
            d["_lf_bis"] = jetzt + b["luft_fehler_takt"]
        ist = d.get("_lf_ist")
        if ist is None:
            ist = d["_lf_ist"] = pygame.Vector2(d["_lf_soll"])
        dt = max(0.0, min(0.1, jetzt - d.get("_lf_zeit", jetzt)))
        d["_lf_zeit"] = jetzt
        ist += (d["_lf_soll"] - ist) * min(1.0, dt / max(0.01, b["luft_fehler_gleiten"]))
        return pygame.Vector2(ist)

    def _vorhalten(self, k, lz) -> pygame.Vector2:
        """Flak haelt vor (seit 0.34.114): die Lafette zielt dorthin, wo das
        Luftziel ankommt, bis die Kugel da ist. Die Kugel prueft ihren Abstand
        zum Ziel an dessen *jetzigem* Ort (entities.Geschoss.schritt) - ein
        fliegender Tragschrauber waere sonst nicht zu treffen. Ohne Eigengeschwindigkeit
        (Schirme, Abwuerfe) gilt der Ort selbst."""
        v = getattr(lz.objekt, "geschw", None)
        fz = getattr(k, "fahrzeug", None) or getattr(k, "mitfahrt", None)
        mitte = fz.aufbau_mitte() if hasattr(fz, "aufbau_mitte") else k.pos
        if getattr(fz, "ist_kampfheli", False):
            # Die Kanone des Kampfhelis (seit 0.34.196; vorher galt fuer den
            # Schuetzen das Tempo der Waffe in seiner Hand).
            mitte = fz.kanone_mitte()
            tempo = fz.werte["kanone"]["tempo"]
        elif getattr(fz, "flak", False):
            tempo = K.FAHRZEUG_WAFFEN["flak_kanone"]["tempo"]
        elif fz is not None:
            tempo = K.FAHRZEUG_WAFFEN.get("ring_mg", {}).get("tempo", 900.0)
        else:
            lesen = getattr(k, "_waffe_lesen", None)
            tempo = float((lesen() if lesen is not None else {}).get("tempo", 700.0) or 700.0)
        if v is None or tempo <= 0.0:
            return pygame.Vector2(lz.pos)
        # Zweimal nachrechnen: die Flugzeit haengt vom Abstand zum Vorhalt-Ort ab.
        ort = pygame.Vector2(lz.pos)
        for _ in range(2):
            ort = lz.pos + pygame.Vector2(v) * (ort.distance_to(mitte) / tempo)
        return ort

    # ---- Treffer ------------------------------------------------------------
    def _abwurf_treffer(self, lz, menge: float, von) -> None:
        """Ein Treffer an einem Abwurf am Schirm (seit 0.34.118). Kisten und
        Medkits platzen, ein Fahrzeug haelt `fahrzeug_leben` aus: dann reisst
        der Schirm, und es faellt schnell hinunter (Abwurf.gerissen)."""
        ab = lz.objekt
        if ab not in self.abwuerfe or getattr(ab, "gerissen", 0.0) > 0.0:
            return
        F = K.FLAK
        gross = ab.art in fahrzeug_modul.ARTEN
        leben = getattr(ab, "luft_leben", None)
        if leben is None:
            leben = F["fahrzeug_leben"] if gross else F["kiste_leben"]
        leben -= menge
        ab.luft_leben = leben
        if leben > 0.0:
            return
        if gross:
            ab.gerissen = 0.001
            self._lz_merk = None
            # Radius = Hoehe * 10 + Seite (effekte.py): die Fetzen fallen aus der
            # Hoehe des Schirms, in seinen Farben.
            self.welt.explosion(pygame.Vector2(lz.pos), 0,
                                float(int(lz.versatz) * 10 + (ab.team if ab.team in (0, 1) else 0)),
                                "fallschirm_riss", von)
            return
        self.abwuerfe.remove(ab)
        self._lz_merk = None
        zone = getattr(ab, "zone", None)
        if zone is not None and zone.einmalig and zone in self.dropzonen:
            self.dropzonen.remove(zone)
        self.welt.explosion(pygame.Vector2(lz.pos), 0, float(lz.versatz), "luft_kiste", von)

    def _springer_treffer(self, lz, menge: float, von) -> None:
        k = lz.objekt
        k.schaden(menge, None, von)
        if k.am_boden or not k.lebt:
            # In der Luft gibt es kein Aufhelfen: er stirbt gleich, mit eigener
            # Animation (seit 0.34.118).
            if k.lebt:
                k.am_boden = True
                k.sterben(von)
            k.schirm_hoehe = 0.0
            self.welt.explosion(pygame.Vector2(lz.pos), 0, float(lz.versatz), "luft_mensch", von)
            self._lz_merk = None

    def _drohne_treffer(self, lz, menge: float, von) -> None:
        lz.objekt.schaden(menge, None, von)

    def _fahrzeug_luft_treffer(self, lz, menge: float, von, art=None, fahrzeug_menge=None,
                               herkunft=None) -> None:
        """Ein Treffer an einem Heli in der Luft. Bis 0.34.191 zaehlte hier
        alles als "kugel" mit dem Schaden an Figuren - die Panzerbuechse
        machte dem Kampfheli in der Luft 38 statt 212 (gemeldet, gewuenscht:
        "Luft-Treffer behalten ihre Art"). Jetzt wie am Boden: die Art der
        Waffe, ihr Blechschaden, die Seite, von der sie kommt."""
        from .entities import schaden_an
        if herkunft is None:
            herkunft = getattr(von, "pos", None)
        schaden_an(lz.objekt, menge, None, von, art or "kugel", herkunft, fahrzeug_menge)

    # ---- Flaechenschaden (Bomben, Raketen) -----------------------------------
    def flaechenschaden(self, p, ebene: int, radius: float, schaden: float, fahrzeug: float,
                        von, waffe: str, direkt: float = 1.0, art: str = "hohlladung") -> None:
        """Ein Einschlag wirkt im Kreis: nach aussen weniger, durch Deckung
        weniger (wie die Kanone des Panzers). Seit 0.34.138: landet er auf
        einem Fahrzeug (Volltreffer), wirkt er dort voll und `direkt`-fach -
        er schlaegt durch die Panzerung, statt daneben aufzuschlagen.
        `art` ist die Schadensart am Blech (K.PANZERUNG, seit 0.34.212)."""
        from .entities import abschuss_buchen, schaden_an
        w = self.welt
        for a in list(w.nahe(p, radius + 70.0, ebene)):
            if not a.lebt or not getattr(a, "trefferbar", True) or getattr(a, "fraktion", "") == "geschoss":
                continue
            voll = False
            if getattr(a, "ist_fahrzeug", False):
                if not a.beruehrt(p, radius):
                    continue
                voll = direkt != 1.0 and a.beruehrt(p, K.LUFT_ZIELEN["volltreffer"])
            elif a.pos.distance_to(p) > radius + a.radius:
                continue
            weit = a.pos.distance_to(p)
            if voll:
                anteil, mal = 1.0, direkt
            else:
                anteil = (1.0 - 0.6 * min(1.0, weit / max(1.0, radius))) * w.deckung_anteil(p, a.pos, ebene)
                mal = 1.0
            schub = (a.pos - p).normalize() * 260.0 * anteil if weit > 0.01 else None
            lebte = a.lebt
            schaden_an(a, schaden * anteil, schub, von, art, p, fahrzeug * anteil * mal)
            abschuss_buchen(von, a, waffe, lebte)

    # ---- Der Tragschrauber im Gefecht -----------------------------------------
    def tragschrauber_schritt(self, dt: float) -> None:
        f = K.TRAGSCHRAUBER
        bo = f["bombe"]
        for b in self.fahrzeuge:
            if b.art != "tragschrauber" or b.nur_bild or b.kaputt:
                continue
            druck = b.feuer and not b._feuer_alt
            b._feuer_alt = b.feuer
            # Eine Bombe nach der anderen (seit 0.34.123 neu): der Fahrer zuendet
            # eine Schrottbombe und laesst sie rechts neben der Kanzel fallen.
            # Seit 0.34.135 behaelt sie einen Teil seines Schwungs (bombe schwung).
            if (druck and b.in_der_luft and b.bomben > 0 and b.emp_rest <= 0.0
                    and b.fahrer is not None and not b.landen and not b.bomben_fall):
                b.bomben -= 1
                b._bomben_rest = f["bomben_nachladen_luft"]
                # Mit einem Teil seines Schwungs (seit 0.34.135, gewuenscht): sie
                # schlaegt vor ihm auf, nicht senkrecht unter ihm.
                los = b.pos + pygame.Vector2(bo["abwurf"]).rotate(b.winkel)
                ort = los + b.vorn * (b.flug_v * bo["fall"] * bo["schwung"])
                b.bomben_fall.append([bo["fall"], ort.x, ort.y, b.winkel])
                # Gezuendet wird an der Kanzel; einschlagen tut sie vorn (ort).
                self.welt.explosion(los, b.ebene, float(b.hoehe), "bombe_los", b.fahrer)
                self.welt.klang("bombe_ab", 0.7, b.pos, b.ebene)
                self.welt.klang("bombe_fall", 0.5, b.pos, b.ebene)
            for e in list(b.bomben_fall):
                e[0] -= dt
                if e[0] <= 0.0:
                    b.bomben_fall.remove(e)
                    p = pygame.Vector2(e[1], e[2])
                    # Sie schlaegt auf dem obersten Boden dort ein (seit 0.34.146):
                    # ueber einer Tafel auf der Tafel, nicht im Fels darunter.
                    unten = self.welt.oberste_ebene(p)
                    self.welt.explosion(p, unten, bo["radius"], "bombe", b.fahrer)
                    from . import zerstoerung
                    zerstoerung.explosion(self.welt, p, unten, "bombe", b.fahrer)
                    self.flaechenschaden(p, unten, bo["radius"], bo["schaden"], bo["fahrzeug"],
                                         b.fahrer, "bombe", bo["volltreffer"])
            if b.in_der_luft and b.bomben < f["bomben"] and not b.bomben_fall:
                # Auch in der Luft laden die Bomben nach (seit 0.34.135, gemeldet:
                # "laden sich nicht nach") - langsamer als am Boden.
                b._bomben_rest -= dt
                if b._bomben_rest <= 0.0:
                    b.bomben += 1
                    b._bomben_rest = f["bomben_nachladen_luft"]
            if b.in_der_luft and b.fahrer is not None and b.emp_rest <= 0.0:
                b._aufkl_rest -= dt
                if b._aufkl_rest <= 0.0:
                    b._aufkl_rest = f["aufklaerung_takt"]
                    self._tragschrauber_aufklaeren(b)

    # ---- Der Kampfheli im Gefecht (seit 0.34.187) -------------------------------
    def kampfheli_schritt(self, dt: float) -> None:
        """Was die Waffen des Kampfhelis treffen (fahrzeug.Kampfheli sammelt
        es in `treffer_neu`): Explosion, Zerstoerung, Schaden. Dazu sieht er
        wie der Tragschrauber die Gegner unter sich."""
        from . import zerstoerung
        f = K.KAMPFHELI
        for b in self.fahrzeuge:
            if not getattr(b, "ist_kampfheli", False) or b.nur_bild:
                continue
            treffer, b.treffer_neu = b.treffer_neu, []
            von = b.waffen_fuehrer          # der Schuetze, sonst der Pilot (seit 0.34.188)
            for eintrag in treffer:
                x, y, art, richtung, ziel = eintrag[:5]
                p = pygame.Vector2(x, y)
                unten = self.welt.oberste_ebene(p)
                if art in ("kanone_luft", "rakete_luft"):
                    self._heli_schuss_luft(b, p, art, ziel, eintrag[5] if len(eintrag) > 5 else 0.0, von)
                    continue
                if art == "kanone":
                    d = f["kanone"]
                    self.welt.explosion(p, unten, richtung, "jagd_einschlag", von)
                    zerstoerung.explosion(self.welt, p, unten, "maschinenkanone", von, richtung)
                    self.flaechenschaden(p, unten, d["radius"], d["schaden"], d["fahrzeug"], von,
                                         "heli_kanone")
                elif art == "rakete":
                    d = f["raketen"]
                    # Seit 0.34.188 ein eigener Einschlag (effekte.rakete_einschlag):
                    # Feuerball, Erdfontaene und Splitter in Flugrichtung, Rauch.
                    self.welt.explosion(p, unten, effekte.raketen_code(richtung, f["einschlag_rakete"]),
                                        "rakete_einschlag", von)
                    zerstoerung.explosion(self.welt, p, unten, "klein", von)
                    self.flaechenschaden(p, unten, d["radius"], d["schaden"], d["fahrzeug"], von,
                                         "heli_raketen", art=d["art"])
                else:
                    d = f["lenkraketen"]
                    if ziel is not None and getattr(ziel, "in_der_luft", False):
                        # Ein Luftziel: dort oben, voll
                        from .entities import abschuss_buchen
                        lebte = ziel.lebt
                        ziel.schaden(d["fahrzeug"], None, von, art="hohlladung",
                                     herkunft=pygame.Vector2(b.pos))
                        abschuss_buchen(von, ziel, "lenkrakete", lebte)
                        self.welt.explosion(pygame.Vector2(ziel.pos), ziel.ebene, float(ziel.hoehe),
                                            "heli_treffer", von)
                        continue
                    self.welt.explosion(p, unten, d["radius"], "panzer", von)
                    self.welt.explosion(p, unten, effekte.raketen_code(richtung, f["einschlag_lenk"]),
                                        "rakete_einschlag", von)
                    zerstoerung.explosion(self.welt, p, unten, "panzer", von, richtung)
                    self.flaechenschaden(p, unten, d["radius"], d["schaden"], d["fahrzeug"], von,
                                         "lenkrakete", d["volltreffer"])
            if b.in_der_luft and b.fahrer is not None and b.emp_rest <= 0.0 and not b.kaputt:
                b._aufkl_rest -= dt
                if b._aufkl_rest <= 0.0:
                    b._aufkl_rest = b.werte["aufklaerung_takt"]
                    self._tragschrauber_aufklaeren(b)

    def luft_stoss_schritt(self, dt: float) -> None:
        """Fliegende Helis stossen aneinander (seit 0.34.196, K.LUFT_STOSS):
        vorher flogen sie durcheinander hindurch. Auseinanderschieben, der
        leichtere weiter; wer schnell zusammenprallt, nimmt Schaden."""
        f = K.LUFT_STOSS
        helis = [b for b in self.fahrzeuge
                 if getattr(b, "ist_heli", False) and not b.nur_bild and not b.kaputt and b.in_der_luft]
        for i, a in enumerate(helis):
            for b in helis[i + 1:]:
                ra = a.werte["luft_radius"] * f["anteil"]
                rb = b.werte["luft_radius"] * f["anteil"]
                n = b.pos - a.pos
                d = n.length()
                if d >= ra + rb:
                    continue
                n = n / d if d > 0.01 else pygame.Vector2(1, 0).rotate(a.winkel + 90.0)
                ma = f["masse"].get(a.art, 1.0)
                mb = f["masse"].get(b.art, 1.0)
                tief = ra + rb - d
                a.pos -= n * (tief * mb / (ma + mb))
                b.pos += n * (tief * ma / (ma + mb))
                for x in (a, b):
                    e = self.welt.ebene(x.ebene)
                    x.pos.x = max(8.0, min(e.pixel_breite - 8.0, x.pos.x))
                    x.pos.y = max(8.0, min(e.pixel_hoehe - 8.0, x.pos.y))
                zu = (a.geschw - b.geschw).dot(n)         # > 0: sie fliegen aufeinander zu
                if zu <= 0.0:
                    continue
                for x in (a, b):
                    vorher = x.flug_v
                    x.flug_v *= 1.0 - f["bremse"]
                    # Ein Tragschrauber schwebt nicht, auch nach einem Stoss
                    # nicht (seit 0.34.214): unter sein Mindesttempo bremst
                    # ihn keiner (Fahrzeug._fliegen sagt, warum).
                    fm = getattr(x, "werte", {}).get("flug_min", 0.0)
                    if fm > 0.0 and not getattr(x, "landen", False):
                        x.flug_v = max(x.flug_v, min(vorher, fm))
                if zu <= f["schaden_ab"] or self.welt.zeit < a.__dict__.get("_stoss_bis", 0.0):
                    continue
                a._stoss_bis = b._stoss_bis = self.welt.zeit + f["pause"]
                menge = (zu - f["schaden_ab"]) * f["schaden_je"]
                mitte = a.pos + n * ra
                hoehe = (a.hoehe + b.hoehe) * 0.5
                self.welt.explosion(mitte, a.ebene, hoehe, "flak", None)
                self.welt.klang("rammen", min(1.0, 0.5 + zu / 300.0), mitte, a.ebene)
                from .entities import abschuss_buchen
                from .fahrzeug import seite_von
                feinde = seite_von(a) != seite_von(b)
                for x, gegen in ((a, b), (b, a)):
                    # Ein Zusammenstoss trifft auch die eigenen Leute: dann
                    # ohne Verursacher, sonst hielte der Freundschutz
                    # (Fahrzeug.freund_drin) ihn auf.
                    von = gegen.fahrer if feinde else None
                    lebte = x.lebt
                    x.schaden(menge, None, von, herkunft=pygame.Vector2(gegen.pos))
                    abschuss_buchen(von, x, "rammen", lebte)

    def _heli_schuss_luft(self, b, p, art: str, lz, hoehe: float, von) -> None:
        """Kanone oder Rakete des Kampfhelis auf ein Luftziel (seit 0.34.196,
        gemeldet: "2 Helis, die gegeneinander kaempfen, schiessen auf 2 Punkte,
        die jeweils weit unter dem anderen Heli sind"). Getroffen: Schaden wie
        am Boden ein Volltreffer (Hohlladung, Blechschaden). Daneben: der
        Zuender platzt in der Luft - am Boden darunter passiert nichts."""
        from .entities import abschuss_buchen
        d = K.KAMPFHELI["kanone" if art == "kanone_luft" else "raketen"]
        if lz is not None and lz.lebt:
            lebte = lz.lebt
            f = K.LUFT_ZIELEN["heli_waffen"]
            lz.treffen(d["schaden"] * f, von, d.get("art", "hohlladung"), d["fahrzeug"] * f, pygame.Vector2(b.pos))
            abschuss_buchen(von, lz.objekt, "heli_kanone" if art == "kanone_luft" else "heli_raketen", lebte)
            ort = pygame.Vector2(lz.jetzt)
            self.welt.explosion(ort, lz.objekt.ebene if hasattr(lz.objekt, "ebene") else b.ebene,
                                float(lz.versatz), "heli_treffer" if art == "rakete_luft" else "flak", von)
            return
        self.welt.explosion(p, b.ebene, float(hoehe), "flak", von)

    def _tragschrauber_aufklaeren(self, b) -> None:
        """Alles Gegnerische unter dem Tragschrauber ist fuer die Seite markiert."""
        team = self._team_von_seite(fahrzeug_modul.seite_von(b))
        if team is None:
            return
        eigen, feind = "team%d" % team, "team%d" % (1 - team)
        r = b.werte["aufklaerung"]
        w = self.welt
        # Von oben sieht er auf jeder Ebene, was unter freiem Himmel steht
        # (seit 0.34.146) - auch auf einer Tafel, ueber die er fliegt.
        kandidaten = []
        for i in range(len(w.ebenen)):
            kandidaten.extend(w.nahe(b.pos, r + 60.0, i))
        for z in kandidaten:
            if z is b or not z.lebt or z.pos.distance_to(b.pos) > r:
                continue
            if not w.unter_freiem_himmel(z):
                continue
            seite = (fahrzeug_modul.seite_von(z) if getattr(z, "ist_fahrzeug", False)
                     else getattr(z, "fraktion", None))
            if seite == feind and getattr(z, "trefferbar", True):
                ausruestung_modul.markieren(z, fuer=eigen)

    # ---- Der Beifahrer im Krad (seit 0.34.121) ---------------------------------
    def _beifahrer_im_krad(self, b):
        """Wer im Beiwagen sitzt: beim Gastgeber aus der Liste, beim Gast der
        Kaempfer im Fahrzeug, der an der Sitzmulde steht und nicht faehrt."""
        if not b.nur_bild:
            liste = b.__dict__.get("_mitfahrer") or []
            return liste[0] if liste else None
        if getattr(b, "besetzt_mit", 0) <= 0:
            return None
        sitz = b.beifahrer_sitz()
        for k in self.kaempfer.values():
            if (getattr(k, "im_fahrzeug", False) and k.lebt and k.nummer != getattr(b, "fahrer_nummer", -1)
                    and k.ebene == b.ebene and (k.pos.distance_to(sitz) < 6.0 or k.pos.distance_to(b.pos) < 3.0)):
                return k
        return None

    def fahrzeug_aufbauten_zeichnen(self, ziel, ebene: int, ecke, dunkel, misch: float) -> None:
        """Was auf einem Fahrzeug sitzt und mit ihm am Boden steht - Beifahrer
        im Krad, Raketengestell, Funkmast. Seit 0.34.146 je Ebene mit deren
        Inhalt gezeichnet (Renderer.fahrzeug_aufbauten): auf einer anderen
        Ebene als der angeschauten wird es mit ihr verkleinert, abgedunkelt
        und verdeckt wie der Wagen selbst. Vorher fehlte es dort ganz - vom
        Tafelrand aus stand ein Werfer im Tal ohne Gestell."""
        self._beifahrer_zeichnen(ziel, misch, ebene, ecke, dunkel)
        self._werfer_gestelle_zeichnen(ziel, misch, ebene, ecke, dunkel)
        self._funkmasten_zeichnen(ziel, misch, ebene, ecke, dunkel)

    def fahrzeug_aufbau_einzeln(self, ziel, b, mitte, misch: float) -> None:
        """Dasselbe fuer einen einzelnen Wagen, um `mitte` in `ziel` - fuer
        das Bild eines Wagens, der gerade ueber eine Kante faellt
        (render.fahrzeug_ganz, seit 0.34.146)."""
        ecke = b.zeichenpos(misch) - pygame.Vector2(mitte)
        self._beifahrer_zeichnen(ziel, misch, b.ebene, ecke, None, nur=b)
        self._werfer_gestelle_zeichnen(ziel, misch, b.ebene, ecke, None, nur=b)
        self._funkmasten_zeichnen(ziel, misch, b.ebene, ecke, None, nur=b)

    @staticmethod
    def _aufbau_zeigen(b, art: str, ebene: int, nur) -> bool:
        """Gehoert dieser Wagen in diese Zeichnung? Mit `nur`: genau er, auch im
        Sturz; sonst jeder dieser Art auf der Ebene, der nicht gerade faellt."""
        if b.art != art or b.kaputt:
            return False
        if nur is not None:
            return b is nur
        return b.ebene == ebene and getattr(b, "flug", 0.0) <= 0.0

    def _dunkel_oder(self, bild, dunkel):
        return bild if dunkel is None else self.renderer.dunkel(bild, dunkel)

    def _beifahrer_zeichnen(self, ziel, misch: float, ebene=None, ecke=None, dunkel=None, nur=None) -> None:
        """Der Beifahrer sitzt im Beiwagen und zeigt seine Waffe in die Richtung,
        in die er zielt - nur so weit, wie der Sitz es erlaubt (K.KRAD
        `beifahrer_bogen`). Er wird mit dem Krad gezeichnet, aus dessen Lage,
        damit er nicht neben dem Beiwagen schwebt."""
        ecke = self.kamera.ecke if ecke is None else ecke
        ebene = self.blick if ebene is None else ebene
        r = self.renderer
        # Mit `nur` genau dieser Wagen, auch wenn er (noch) nicht in der Welt
        # steht - die Fracht am Schirm (schlacht._fracht_ganz, seit 0.34.201).
        for b in ((nur,) if nur is not None else self.fahrzeuge):
            if not self._aufbau_zeigen(b, "krad", ebene, nur):
                continue
            k = self._beifahrer_im_krad(b)
            if k is None:
                continue
            boden = b.zeichenpos(misch)
            sitz = b.beifahrer_sitz(boden) - ecke
            if not (-60 < sitz.x < ziel.get_width() + 60 and -60 < sitz.y < ziel.get_height() + 60):
                continue
            name = k.bild
            if not name:
                continue
            s = self._dunkel_oder(r.bilder.gedreht(name, b.beifahrer_klemmen(k.winkel)), dunkel)
            ziel.blit(s, s.get_rect(center=(int(round(sitz.x)), int(round(sitz.y)))))

    # ---- Das Raketengestell des Werfers (seit 0.34.120) -------------------------
    def _werfer_gestelle_zeichnen(self, ziel, misch: float, ebene=None, ecke=None, dunkel=None,
                                  nur=None) -> None:
        """Das Raketengestell (art_werfer.py, seit 0.34.126 klassisch gemalt): fuer
        jede Richtung und Steilheit neu gemalt, mit Schatten auf der Pritsche.
        Es dreht sich weich zum Zeiger und richtet die Rohre nach der
        Entfernung auf. Beim Gastgeber und beim Gast (Zustand aus der Meldung)."""
        from .art_werfer import gestell_zugeschnitten
        ecke = self.kamera.ecke if ecke is None else ecke
        ebene = self.blick if ebene is None else ebene
        # Mit `nur` genau dieser Wagen, auch wenn er (noch) nicht in der Welt
        # steht - die Fracht am Schirm (schlacht._fracht_ganz, seit 0.34.201).
        for b in ((nur,) if nur is not None else self.fahrzeuge):
            if not self._aufbau_zeigen(b, "werfer", ebene, nur):
                continue
            p = b.zeichenpos(misch) - ecke
            if not (-120 < p.x < ziel.get_width() + 120 and -120 < p.y < ziel.get_height() + 120):
                continue
            mitte = p + pygame.Vector2(b.werte["rohr"]).rotate(b.winkel)
            bild, bv, schatten, sv = gestell_zugeschnitten(b.gestell_winkel(), b.erhebung(), b.rohre)
            bild = self._dunkel_oder(bild, dunkel)
            ziel.blit(schatten, (int(round(mitte.x + sv[0])), int(round(mitte.y + sv[1]))))
            ziel.blit(bild, (int(round(mitte.x + bv[0])), int(round(mitte.y + bv[1]))))

    # ---- Der Mast des Funkwagens (seit 0.34.124) ------------------------------
    def _funkmasten_zeichnen(self, ziel, misch: float, ebene=None, ecke=None, dunkel=None,
                             nur=None) -> None:
        """Mast, Peilkopf und Abspannseile des Funkwagens als 3D-Modell
        (art_funkmast.py), mit Schatten: der Mast liegt eingepackt auf dem
        Dach, richtet sich beim Aufbau auf, faehrt aus, der Kopf klappt auf
        und dreht sich. Beim Gastgeber und beim Gast (aus `fortschritt`)."""
        from .art_funkmast import MITTE, funkmast_zugeschnitten, schatten_zugeschnitten
        ecke = self.kamera.ecke if ecke is None else ecke
        ebene = self.blick if ebene is None else ebene
        # Mit `nur` genau dieser Wagen, auch wenn er (noch) nicht in der Welt
        # steht - die Fracht am Schirm (schlacht._fracht_ganz, seit 0.34.201).
        for b in ((nur,) if nur is not None else self.fahrzeuge):
            if not self._aufbau_zeigen(b, "funkwagen", ebene, nur):
                continue
            p = b.zeichenpos(misch) - ecke
            if not (-140 < p.x < ziel.get_width() + 140 and -140 < p.y < ziel.get_height() + 140):
                continue
            fuss = p + pygame.Vector2(b.werte["mast"]).rotate(b.winkel)
            mx, my = fuss.x + MITTE[0], fuss.y + MITTE[1]
            kopf = getattr(b, "kopf", 0.0)
            for i, (teil, (vx, vy)) in enumerate((schatten_zugeschnitten(b.winkel, b.fortschritt, kopf),
                                                  funkmast_zugeschnitten(b.winkel, b.fortschritt, kopf))):
                if i == 1:
                    teil = self._dunkel_oder(teil, dunkel)
                ziel.blit(teil, (int(round(mx + vx)), int(round(my + vy))))

    # ---- Zeichnen (Gastgeber und Gast) -----------------------------------------
    def _luftfahrzeuge_zeichnen(self, ziel, misch: float) -> None:
        """Tragschrauber: der Rotor immer (auch am Boden, solange er besetzt
        ist), und in der Luft der ganze Wagen ueber allem - mit Schatten."""
        ecke = self.kamera.ecke
        r = self.renderer
        for b in self.fahrzeuge:
            # Ein Wrack nur, solange es noch faellt (seit 0.34.127); am Boden
            # zeichnet es der Renderer wie jedes Wrack.
            # In der Luft ueber allem und von jeder Ebene zu sehen (seit 0.34.146);
            # am Boden nur auf der angeschauten Ebene (dort steht sein Rotor).
            if (not getattr(b, "ist_heli", False) or (b.kaputt and b.hoehe <= 2.0)
                    or (b.ebene != self.blick and not b.hoch_oben)):
                continue
            p = b.zeichenpos(misch) - ecke
            if not (-180 < p.x < ziel.get_width() + 180 and -260 < p.y < ziel.get_height() + 260):
                continue
            h = max(0.0, b.hoehe)
            besetzt = (b.fahrer is not None or getattr(b, "besetzt", False)) and not b.kaputt
            st = self._rotor_bild(b, h, besetzt)
            if getattr(b, "ist_kampfheli", False):
                self._kampfheli_zeichnen(ziel, b, p, h, st, besetzt, ecke)
                continue
            # Der Schatten (seit 0.34.119 genau der Umriss des Tragschraubers und
            # seines Rotors - kein Oval): faellt schraeg nach rechts unten, je
            # hoeher, desto weiter weg.
            versatz = pygame.Vector2(h * 0.32, h * 0.12)
            rotor_boden = p + pygame.Vector2(-3.4, 0).rotate(b.winkel)
            if b.hoch_oben:
                sch = r.bilder.gedreht(b.schatten_bild, b.winkel)
                ziel.blit(sch, sch.get_rect(center=(int(p.x + versatz.x), int(p.y + versatz.y))))
                if h > 2.0 and not b.kaputt:
                    rs = r.bilder.bild("rotor_schatten_%d" % st)
                    ziel.blit(rs, rs.get_rect(center=(int(rotor_boden.x + versatz.x),
                                                      int(rotor_boden.y + versatz.y))))
                s = r.bilder.gedreht(b.bild, b.winkel)
                ziel.blit(s, s.get_rect(center=(int(p.x), int(p.y - h))))
            if not b.kaputt:     # das Wrack hat keinen Rotor mehr
                rotor = r.bilder.bild("rotor_%d" % st)
                m = p + pygame.Vector2(-3.4, 0).rotate(b.winkel) - pygame.Vector2(0, h + 6.0)
                ziel.blit(rotor, rotor.get_rect(center=(int(m.x), int(m.y))))
            self._bomben_fallend_zeichnen(ziel, b, ecke)

    def _rotor_bild(self, b, h: float, besetzt: bool) -> int:
        """Welches Rotorbild (seit 0.34.196): die Drehzahl laeuft hoch, wenn
        jemand drin sitzt oder er fliegt (`rotor_anlauf` s), und laeuft nach
        dem Aussteigen langsam aus (`rotor_auslauf` s) - vorher drehte er
        sofort voll oder stand. Je Drehzahl eine Stufe Unschaerfe. Nur Bild:
        Gastgeber und Gast rechnen es jeder aus der Uhr der Welt."""
        from .art_neue_fahrzeuge import ROTOR_STELLUNGEN, rotor_bild_nr
        f = b.werte
        jetzt = self.welt.zeit
        dt = max(0.0, min(0.1, jetzt - b.__dict__.get("_rotor_t", jetzt)))
        b._rotor_t = jetzt
        soll = 0.0
        if not b.kaputt:
            soll = 1.0 if h > 2.0 else (f["rotor_boden"] if besetzt else 0.0)
        n = b.__dict__.get("_rotor_n")
        if n is None:
            n = soll                       # zum ersten Mal gesehen: wie er gerade ist
        elif n < soll:
            n = min(soll, n + dt / f["rotor_anlauf"])
        else:
            n = max(soll, n - dt / f["rotor_auslauf"])
        b._rotor_n = n
        w = (b.__dict__.get("_rotor_w", float((id(b) // 16) % 360)) + n * f["rotor_dreh"] * dt) % 360.0
        b._rotor_w = w
        stufe = 0 if n < f["rotor_stufen"][0] else (1 if n < f["rotor_stufen"][1] else 2)
        periode = 360.0 / f["rotor_blaetter"]
        return rotor_bild_nr(stufe, int((w % periode) / periode * ROTOR_STELLUNGEN) % ROTOR_STELLUNGEN)

    def _kampfheli_zeichnen(self, ziel, b, p, h: float, st: int, besetzt: bool, ecke) -> None:
        """Der Kampfheli (seit 0.34.187): in der Luft Schatten, Rumpf samt
        Kanone und Lenkraketen (fahrzeug.Kampfheli.rumpf_zeichnen) und Rotor
        ueber allem; am Boden nur der Rotor (den Rumpf zeichnet der Renderer).
        Dazu was er verschiesst - beim Gastgeber und beim Gast aus denselben
        Listen."""
        r = self.renderer
        f = b.werte
        oben = p - pygame.Vector2(0, h)
        if b.hoch_oben:
            versatz = pygame.Vector2(h * 0.32, h * 0.12)
            sch = r.bilder.gedreht(b.schatten_bild, b.winkel)
            ziel.blit(sch, sch.get_rect(center=(int(p.x + versatz.x), int(p.y + versatz.y))))
            if h > 2.0 and not b.kaputt:
                rs = r.bilder.bild("kampfheli_rotor_schatten_%d" % st)
                ziel.blit(rs, rs.get_rect(center=(int(p.x + versatz.x), int(p.y + versatz.y))))
            b.rumpf_zeichnen(r, ziel, oben)
        if not b.kaputt:
            self._kampfheli_schuesse_zeichnen(ziel, b, p, h, ecke)
            rotor = r.bilder.bild("kampfheli_rotor_%d" % st)
            m = oben - pygame.Vector2(0, f["rotor_hoehe"])
            ziel.blit(rotor, rotor.get_rect(center=(int(m.x), int(m.y))))

    def _kampfheli_schuesse_zeichnen(self, ziel, b, p, h: float, ecke) -> None:
        """Leuchtspur der Kanone, Raketen mit Rauchfaden, Lenkraketen und das
        Muendungsfeuer. Alles faellt von seiner Hoehe auf den Boden: der
        Bildort ist der Bodenort minus die Hoehe, die mit dem Weg abnimmt."""
        f = b.werte
        # Wo seine Raketen gerade im Bild stehen (Weltpunkte) - daraus baut
        # _rauchspuren_zeichnen im naechsten Bild die Rauchfahnen (seit 0.34.201,
        # gewuenscht: "wirklich was hinter sich herziehen an Rauch" statt des
        # Fadens, der mit der Rakete mitlief).
        punkte = self.__dict__.setdefault("_heli_raketen_punkte", [])
        nr = int(getattr(b, "kennung", 0) or id(b) % 100000)
        lauf = pygame.Vector2(f["kanone_ort"]).rotate(b.winkel) + pygame.Vector2(
            f["kanone"]["lauf"], 0).rotate(b.kanone_winkel)
        mund = p + lauf - pygame.Vector2(0, h)
        for e in b.einschlaege:
            u = max(0.0, min(1.0, 1.0 - e[0] / max(0.01, e[1])))
            # Auf einen Heli in der Luft endet er auf dessen Hoehe (seit 0.34.196).
            ende = pygame.Vector2(e[2], e[3] - (e[5] if len(e) > 5 else 0.0)) - ecke
            if e[4] == 0:
                start = mund
            else:
                # Aus dem Kasten, aus dem sie kam (links oder rechts)
                seite = 0 if int(e[2] + e[3]) % 2 else 1
                start = p + pygame.Vector2(f["raketen_ort"][seite]).rotate(b.winkel) - pygame.Vector2(0, h)
            jetzt_p = start + (ende - start) * u
            weg = ende - start
            if weg.length_squared() < 1.0:
                continue
            rich = weg.normalize()
            if e[4] == 0:
                # Leuchtspur: ein heller Strich mit warmem Saum
                hinten = jetzt_p - rich * 16.0
                pygame.draw.line(ziel, (255, 150, 60), hinten, jetzt_p, 3)
                pygame.draw.line(ziel, (255, 240, 190), hinten + rich * 6.0, jetzt_p, 1)
            else:
                duese = jetzt_p - rich * 5.0
                punkte.append((("kh", nr, int(e[2]), int(e[3])), duese.x + ecke.x, duese.y + ecke.y))
                pygame.draw.circle(ziel, (255, 180, 70), (int(jetzt_p.x - rich.x * 4), int(jetzt_p.y - rich.y * 4)), 3)
                pygame.draw.line(ziel, (40, 40, 34), jetzt_p - rich * 5.0, jetzt_p + rich * 3.0, 3)
                pygame.draw.line(ziel, (150, 150, 130), jetzt_p - rich * 4.0, jetzt_p + rich * 2.0, 1)
        for fl in b.lenk_flug:
            q = pygame.Vector2(fl[0], fl[1] - fl[2]) - ecke
            rich = pygame.Vector2(1, 0).rotate(fl[3])
            flamme = q - rich * 9.0
            # Erst nach dem Zuenden (beim Gast: sofort) brennt der Motor und raucht.
            if len(fl) <= 10 or fl[10] >= f["lenkraketen"]["fall"]:
                if len(fl) > 9 and fl[9]:
                    punkte.append((("kl", nr, int(fl[9])), flamme.x + ecke.x, flamme.y + ecke.y))
                pygame.draw.circle(ziel, (255, 170, 60), (int(flamme.x), int(flamme.y)), 3)
                pygame.draw.circle(ziel, (255, 240, 190), (int(flamme.x), int(flamme.y)), 1)
            s = self.renderer.bilder.gedreht("kampfheli_lenkrakete", fl[3])
            ziel.blit(s, s.get_rect(center=(int(q.x), int(q.y))))
        if b.muendung_rest > 0.0 and h > 2.0:
            rich = pygame.Vector2(1, 0).rotate(b.kanone_winkel)
            pygame.draw.circle(ziel, (255, 170, 60), (int(mund.x + rich.x * 3), int(mund.y + rich.y * 3)), 5)
            pygame.draw.circle(ziel, (255, 246, 210), (int(mund.x + rich.x * 3), int(mund.y + rich.y * 3)), 2)
            for a in (-28, 0, 28):
                spitze = mund + rich.rotate(a) * (12 if a == 0 else 7)
                pygame.draw.line(ziel, (255, 214, 120), mund, spitze, 2 if a == 0 else 1)

    def _bomben_fallend_zeichnen(self, ziel, b, ecke) -> None:
        """Fallende Schrottbomben (seit 0.34.123 neu, art_bombe.py): klein,
        senkrecht und immer schneller nach unten, dabei ueberschlaegt sich
        die Dose langsam. Die Lunte glimmt, sprueht Funken und zieht einen
        duennen Rauchfaden hinter sich her. Darunter waechst ihr Schatten."""
        from .art_bombe import lunte_spitze, schrottbombe
        bo = K.TRAGSCHRAUBER["bombe"]
        z0 = max(4.0, float(getattr(b, "hoehe", K.TRAGSCHRAUBER["hoehe"])) - 4.0)   # seine Hoehe (0.34.147)
        jetzt = pygame.time.get_ticks() / 1000.0
        for e in b.bomben_fall:
            # Hoehe und Lage nur aus Zeit und Abwurfort: so sieht der Gast
            # dasselbe wie der Gastgeber.
            dreh = 1 if int(e[1] + e[2]) % 2 else -1
            start = (e[1] * 7.0 + e[2] * 3.0) % 360.0

            def lage(t, start=start, dreh=dreh):
                t = max(0.0, min(bo["fall"], t))
                u = t / bo["fall"]
                return z0 * (1.0 - u * u), start + dreh * bo["ueberschlag"] * t

            t = bo["fall"] - max(0.0, e[0])
            hoch, winkel = lage(t)
            u = t / bo["fall"]
            # Sie fliegt mit dem Schwung des Tragschraubers nach vorn (seit
            # 0.34.135): bis zum Aufschlag noch so viel davor.
            drift = pygame.Vector2(1, 0).rotate(e[3]) * (K.TRAGSCHRAUBER["flug_reise"] * bo["fall"] * bo["schwung"])
            boden = pygame.Vector2(e[1], e[2]) - drift * (1.0 - u) - ecke
            sw = int(2 + 4 * u)
            sch = pygame.Surface((sw * 2 + 2, sw + 2), pygame.SRCALPHA)
            pygame.draw.ellipse(sch, (10, 8, 6, int(40 + 130 * u)), sch.get_rect())
            ziel.blit(sch, (int(boden.x) - sw - 1, int(boden.y) - sw // 2 - 1))
            # Rauchfaden: wo die Lunte eben noch war; er steigt etwas und
            # wird nach hinten heller und dicker.
            for k in range(9, 0, -1):
                if k > 4 and k % 2:
                    continue                    # hinten reisst der Faden auf
                h, w = lage(t - k * 0.035)
                lx, ly = lunte_spitze(w)
                grau = 92 + k * 8
                pygame.draw.circle(ziel, (grau, grau - 4, grau - 10),
                                   (int(boden.x + lx + k * 0.3), int(boden.y - h + ly - k * 0.8)),
                                   1 if k < 5 else 2)
            bild = schrottbombe(winkel)
            mitte = (int(boden.x), int(boden.y - hoch))
            ziel.blit(bild, bild.get_rect(center=mitte))
            # Die Glut an der Lunte und ein paar Funken drumherum.
            lx, ly = lunte_spitze(winkel)
            gx, gy = mitte[0] + lx, mitte[1] + ly
            hell = math.sin(jetzt * 47.0 + e[1]) > -0.4
            pygame.draw.circle(ziel, (255, 150, 40), (int(gx), int(gy)), 2)
            pygame.draw.circle(ziel, (255, 236, 160) if hell else (255, 200, 90), (int(gx), int(gy)), 1)
            for i in range(4):
                w = jetzt * 9.0 + i * 1.7 + e[2]
                d = 2.0 + ((jetzt * 23.0 + i * 0.37) % 1.0) * 4.0
                ziel.set_at((int(gx + math.cos(w * 3.1) * d), int(gy + math.sin(w * 2.3) * d - d * 0.4)),
                            (255, 210 - i * 20, 90))
