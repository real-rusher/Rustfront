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

    def treffen(self, menge: float, von) -> None:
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
                # seit 0.34.183 die Truppenkapsel): daran ist nichts zu schiessen.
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
            if b.art == "tragschrauber" and b.in_der_luft and not b.nur_bild:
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
        flak = bool(getattr(getattr(ich, "fahrzeug", None), "flak", False))
        kandidaten = []
        for b in getattr(self, "fahrzeuge", ()):
            if b.art == "tragschrauber" and getattr(b, "luft", False) and not b.kaputt:
                if b is getattr(ich, "fahrzeug", None) or fahrzeug_modul.seite_von(b) == ich.fraktion:
                    continue
                kandidaten.append((pygame.Vector2(b.pos.x, b.pos.y - b.hoehe), b.werte["luft_radius"]))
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
        for ort, r in kandidaten:
            if ort.distance_to(welt_maus) <= r + fang:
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
            if lz.bild_pos.distance_to(ziel) <= lz.radius + K.LUFT_ZIELEN["fang_extra"]:
                k.luft_ziel = lz
                # Seit 0.34.135 haelt jeder vor, nicht nur die Flak (gemeldet:
                # "das Schiessen auf den Heli geht noch gar nicht ausser von
                # Bots im Flakwagen") - die Kugel flog dorthin, wo er beim Schuss
                # war, und kam an, wenn er laengst weiter war.
                k.ziel = self._vorhalten(k, lz)
                if getattr(k, "ist_bot", False) and not getattr(getattr(k, "fahrzeug", None), "flak", False):
                    # Ein Bot zu Fuss trifft nicht wie ein Mensch, der ruhig
                    # zielt (seit 0.34.138): ein Fehler im Kreis um den
                    # Vorhalt, je Schritt neu - etwa jede zweite Kugel geht vorbei.
                    fehl = lz.radius * K.BOTS["luft_fehler"]
                    k.ziel = k.ziel + pygame.Vector2(fehl * math.sqrt(random.random()), 0).rotate(
                        random.uniform(0.0, 360.0))
                return

    def _vorhalten(self, k, lz) -> pygame.Vector2:
        """Flak haelt vor (seit 0.34.114): die Lafette zielt dorthin, wo das
        Luftziel ankommt, bis die Kugel da ist. Die Kugel prueft ihren Abstand
        zum Ziel an dessen *jetzigem* Ort (entities.Geschoss.schritt) - ein
        fliegender Tragschrauber waere sonst nicht zu treffen. Ohne Eigengeschwindigkeit
        (Schirme, Abwuerfe) gilt der Ort selbst."""
        v = getattr(lz.objekt, "geschw", None)
        fz = getattr(k, "fahrzeug", None)
        mitte = fz.aufbau_mitte() if hasattr(fz, "aufbau_mitte") else k.pos
        if getattr(fz, "flak", False):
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

    def _fahrzeug_luft_treffer(self, lz, menge: float, von) -> None:
        b = lz.objekt
        b.schaden(menge, None, von, art="kugel", herkunft=getattr(von, "pos", None))

    # ---- Flaechenschaden (Bomben, Raketen) -----------------------------------
    def flaechenschaden(self, p, ebene: int, radius: float, schaden: float, fahrzeug: float,
                        von, waffe: str, direkt: float = 1.0) -> None:
        """Ein Einschlag wirkt im Kreis: nach aussen weniger, durch Deckung
        weniger (wie die Kanone des Panzers). Seit 0.34.138: landet er auf
        einem Fahrzeug (Volltreffer), wirkt er dort voll und `direkt`-fach -
        er schlaegt durch die Panzerung, statt daneben aufzuschlagen."""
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
            schaden_an(a, schaden * anteil, schub, von, "hohlladung", p, fahrzeug * anteil * mal)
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

    def _tragschrauber_aufklaeren(self, b) -> None:
        """Alles Gegnerische unter dem Tragschrauber ist fuer die Seite markiert."""
        team = self._team_von_seite(fahrzeug_modul.seite_von(b))
        if team is None:
            return
        eigen, feind = "team%d" % team, "team%d" % (1 - team)
        r = K.TRAGSCHRAUBER["aufklaerung"]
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
        for b in self.fahrzeuge:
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
        for b in self.fahrzeuge:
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
        for b in self.fahrzeuge:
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
        t = self.welt.zeit
        for b in self.fahrzeuge:
            # Ein Wrack nur, solange es noch faellt (seit 0.34.127); am Boden
            # zeichnet es der Renderer wie jedes Wrack.
            # In der Luft ueber allem und von jeder Ebene zu sehen (seit 0.34.146);
            # am Boden nur auf der angeschauten Ebene (dort steht sein Rotor).
            if b.art != "tragschrauber" or (b.kaputt and b.hoehe <= 2.0) or (b.ebene != self.blick and not b.hoch_oben):
                continue
            p = b.zeichenpos(misch) - ecke
            if not (-120 < p.x < ziel.get_width() + 120 and -200 < p.y < ziel.get_height() + 200):
                continue
            h = max(0.0, b.hoehe)
            besetzt = (b.fahrer is not None or getattr(b, "besetzt", False)) and not b.kaputt
            st = int(t * 40.0) % 6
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
            if (h > 2.0 or besetzt) and not b.kaputt:     # das Wrack hat keinen Rotor mehr
                rotor = r.bilder.bild("rotor_%d" % st)
                m = p + pygame.Vector2(-3.4, 0).rotate(b.winkel) - pygame.Vector2(0, h + 6.0)
                ziel.blit(rotor, rotor.get_rect(center=(int(m.x), int(m.y))))
            self._bomben_fallend_zeichnen(ziel, b, ecke)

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
