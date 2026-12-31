"""
DUSTFRONT - Faehigkeiten in der Hand (seit 0.34.264)
====================================================

Gewuenscht: "einmal C und dann hat man die quasi ausgewaehlt und sieht erst
dann, wo man sie hinplatzieren kann ... mit Rechtsklick kannst du abbrechen
und mit Linksklick platzieren". Jede Faehigkeit und jedes Werkzeug ist darum
ein Ausruestungsplatz wie eine Waffe:

* **C** nimmt sie in die Hand (noch einmal C, eine Waffe waehlen oder
  einsteigen legt sie wieder weg). Vorher zeigt das Spiel nichts davon.
* In der Hand zeigt die **Vorschau**, was wohin kommt: hell, wenn es passt,
  bernstein, solange die Pause laeuft, rot, wo kein Platz ist.
* **Linksklick** legt sie hin, **Rechtsklick** bricht ab. Solange schiesst und
  zielt man nicht, und die Hilfslinien der Waffe sind weg.

Die Vorschau liegt in Weltkoordinaten auf der Leinwand, die danach erst
verkleinert wird (Gefecht._zoom_zeichnen). Bis 0.34.263 rechnete sie den Zoom
schon selbst ein, er galt also doppelt: bei Zoom 1,75 stand sie 178 Bildpunkte
daneben (gemeldet: "je nach Zoom-Stufe komplett buggy").

Netz: in der Hand hat sie nur der Spieler selbst. Hinaus geht erst der Klick,
als Druck "platzieren" mit "pl" = [Art, von x, von y, Zeiger x, Zeiger y] -
also genau dem, was er dabei sah. Ob es geht, entscheidet der Gastgeber.
"""

from __future__ import annotations

import math
from types import SimpleNamespace

import pygame

from . import ausruestung, config as K, klassen
from .entities import Nagelfeld
from .font import SCHRIFT


def _name(art: str) -> str:
    return klassen.FAEHIGKEIT_NAMEN.get(art, art.upper())


def _teile(art: str) -> list:
    """Was die Faehigkeit hinlegt, als (Bild, Versatz, Winkel) fuer den Winkel
    0 - aus denselben Dingen gebaut, die nachher dort stehen."""
    if art == "kraehenfuesse":
        return [("nagel", pygame.Vector2(x, y), w) for x, y, w in Nagelfeld((0, 0), 0, kennung=0).stellen()]
    dinge = ausruestung.bauen(klassen.FAEHIGKEIT_ARTEN[art], (0, 0), 0, "neutral", 0.0)
    return [(d.bild or d._bild, pygame.Vector2(d.pos), 0.0) for d in dinge]


class WerkzeugTeil:
    """Mixin fuer `Gefecht`."""

    _werkzeug_an = False              # ist die Faehigkeit gerade in der Hand?
    _werkzeug_platz = None            # was der letzte Klick meinte, bis es hinausgeht

    # ---- In der Hand -----------------------------------------------------------
    def werkzeug_in_hand(self) -> str:
        """Welche Faehigkeit man in der Hand hat (X wechselt sie), sonst ""."""
        if not self._werkzeug_an:
            return ""
        ich = self.ich
        if (ich is None or not ich.lebt or getattr(ich, "am_boden", False) or self.vorbei
                or getattr(ich, "im_fahrzeug", False) or not self.faehigkeiten_an):
            return ""
        wahl = klassen.faehigkeit_gewaehlt(ich)
        return wahl[0] if wahl else ""

    def werkzeug_weglegen(self) -> None:
        self._werkzeug_an = False

    def werkzeug_schritt(self) -> None:
        """Gefallen, eingestiegen, Runde vorbei: dann ist die Hand leer - und
        bleibt es, auch wenn es danach wieder ginge."""
        if self._werkzeug_an and not self.werkzeug_in_hand():
            self._werkzeug_an = False

    def werkzeug_rest(self, art: str) -> float:
        """Wie lange die Pause dieser Faehigkeit noch laeuft."""
        return float((getattr(self.ich, "faehigkeit_rest", {}) or {}).get(art, 0.0))

    def _werkzeug_wartet(self, art: str) -> bool:
        """Laeuft die Pause noch? Dann sagt ein Hinweis, wie lange."""
        rest = self.werkzeug_rest(art)
        if rest > 0.0:
            self.melden("%s: NOCH %d S" % (_name(art), math.ceil(rest)), 1.5)
        return rest > 0.0

    # ---- Tasten ----------------------------------------------------------------
    def werkzeug_taste(self) -> None:
        """C: in die Hand nehmen oder wieder weglegen."""
        if self._werkzeug_an:
            self.werkzeug_weglegen()
            return
        self._werkzeug_an = True
        art = self.werkzeug_in_hand()
        if not art or self._werkzeug_wartet(art):
            self._werkzeug_an = False
            return
        self.klang_hier("menue", 0.3)

    def werkzeug_klick(self, name: str) -> bool:
        """Eine Maustaste ("feuer" oder "zweit"). True, wenn sie der Faehigkeit
        in der Hand galt - dann ist sie kein Schuss."""
        art = self.werkzeug_in_hand()
        if not art:
            return False
        if name == "zweit":
            self.werkzeug_weglegen()
            self._feuer_sperre = True         # der Klick ist kein Zielen
            return True
        if self._werkzeug_wartet(art):
            return True
        lage = self.werkzeug_lage()
        if lage is None or not lage[2]:
            self.melden("%s: KEIN PLATZ" % _name(art), 1.5)
            return True
        ich, zeiger = self.ich, self._ziel_zuletzt
        self._werkzeug_platz = [art] + [round(float(v), 1) for v in (ich.pos.x, ich.pos.y, zeiger.x, zeiger.y)]
        self._knoepfe.add("platzieren")
        self.werkzeug_weglegen()
        self._feuer_sperre = True             # der Klick ist kein Schuss
        return True

    # ---- Beim Gastgeber ----------------------------------------------------------
    def werkzeug_platzieren(self, k, pl, zeiger) -> None:
        """Der Klick von `k` ist da: hinlegen. `pl` kommt von einem fremden
        Rechner - was daran nicht stimmt, zaehlt nicht."""
        von = None
        if isinstance(pl, (list, tuple)) and len(pl) == 5:
            wahl = klassen.faehigkeit_gewaehlt(k)
            if wahl is None or pl[0] != wahl[0]:
                return                        # inzwischen gilt eine andere (X)
            try:
                zahlen = [float(v) for v in pl[1:]]
            except (TypeError, ValueError):
                zahlen = [math.nan]
            if all(math.isfinite(v) for v in zahlen):
                von, zeiger = pygame.Vector2(zahlen[:2]), pygame.Vector2(zahlen[2:])
                if (von.distance_to(k.pos) > K.WERKZEUG_HAND["gast_abstand"]
                        or not self.welt.sicht_frei(k.pos, von, k.ebene)):
                    von = None
        was = klassen.faehigkeit_nutzen(self, k, zeiger, von)
        if was:
            self.hinweis_fuer(k, was)
            return
        wahl = klassen.faehigkeit_gewaehlt(k)
        rest = (getattr(k, "faehigkeit_rest", {}) or {}).get(wahl[0], 0.0) if wahl else 0.0
        if rest > 0.0:
            self.hinweis_fuer(k, "%s: NOCH %d S" % (_name(wahl[0]), math.ceil(rest)))

    # ---- Vorschau ----------------------------------------------------------------
    def werkzeug_lage(self):
        """(Mitte, Winkel, passt) dessen, was man in der Hand hat - oder None."""
        art = self.werkzeug_in_hand()
        if not art or self._ziel_zuletzt is None:
            return None
        ich = self.ich
        return ausruestung.werkzeug_lage(self.welt, art, ich.pos, ich.ebene, self._ziel_zuletzt, ich.winkel,
                                         self._werkzeug_im_weg())

    def _werkzeug_im_weg(self) -> list:
        """Beim Gast: wer auf seiner Ebene im Weg stehen kann. Er rechnet die
        Welt nicht, Welt.nahe ist bei ihm leer - die Vorschau versprach darum
        einen Platz, auf dem jemand stand, und der Gastgeber lehnte ihn ab."""
        if self.ist_gastgeber:
            return []
        ebene = self.ich.ebene
        raus = [a for a in list(self.kaempfer.values()) + list(self.fahrzeuge)
                if a.ebene == ebene and not getattr(a, "im_fahrzeug", False)]
        raus += [SimpleNamespace(pos=pygame.Vector2(g[0], g[1]), lebt=True,
                                 radius=float(K.gegner_daten(g[4]).get("radius", 9.0)))
                 for g in self._fremde_gegner if g[3] == ebene]
        return raus

    def _werkzeug_vorschau(self, ziel) -> None:
        """Was wohin kommt, in Weltkoordinaten auf die Leinwand (Welt minus Ecke
        der Kamera, ohne Zoom - den bekommt die ganze Leinwand danach)."""
        lage = self.werkzeug_lage()
        if lage is None or self.blick != self.ich.ebene:
            return
        art = self.werkzeug_in_hand()
        mitte, winkel, passt = lage
        h, a = K.WERKZEUG_HAND, K.AUSRUESTUNG
        bereit = self.werkzeug_rest(art) <= 0.0
        farbe = h["kein_platz"] if not passt else h["passt"] if bereit else h["wartet"]
        p = mitte - self.kamera.ecke
        # Weit hinausgezoomt waere ein Strich duenner als ein Bildpunkt.
        dick = max(1, int(round(self.kamera.zoom)))
        self._werkzeug_wirkkreis(ziel, art, p, winkel, farbe, dick)
        merk = self.__dict__.setdefault("_werkzeug_teile", {})
        if art not in merk:
            merk[art] = _teile(art)
        draht = art in ("stacheldraht", "stolperdraht")
        for name, versatz, dreh in merk[art]:
            q = p + versatz.rotate(winkel)
            bild = self.renderer.bilder.gedreht(name, winkel + dreh)
            ort = (int(q.x - bild.get_width() / 2), int(q.y - bild.get_height() / 2))
            if passt:
                blass = bild.copy()
                blass.set_alpha(h["deckung"] if bereit else h["deckung_wartet"])
                ziel.blit(blass, ort)
            if not draht and name != "nagel":
                # Das groesste Stueck: gedreht liegen manchmal einzelne Pixel lose daneben.
                rand = pygame.mask.from_surface(bild).connected_component().outline()
                if len(rand) > 2:
                    pygame.draw.lines(ziel, farbe, True, [(ort[0] + x, ort[1] + y) for x, y in rand], dick)
        if draht:
            # Als Rechteck so gross, wie er wirkt: das ist mehr als sein Bild.
            if art == "stacheldraht":
                lang, breit, laengs = a["stacheldraht"]["laenge"], a["stacheldraht"]["breite"], winkel
            else:
                # Der Draht liegt um 90 Grad zum Winkel der Falle (Sprengfalle.draht_enden).
                lang, breit, laengs = a["sprengfalle"]["draht"], 8.0, winkel + 90.0
            x = pygame.Vector2(lang / 2.0, 0).rotate(laengs)
            y = pygame.Vector2(0, breit / 2.0).rotate(laengs)
            pygame.draw.lines(ziel, farbe, True, [(int(e.x), int(e.y)) for e in (
                p + x + y, p + x - y, p - x - y, p - x + y)], dick)

    def _werkzeug_wirkkreis(self, ziel, art: str, p, winkel: float, farbe, dick: int) -> None:
        """Wie weit es wirkt, soweit man das beim Hinlegen wissen will: der
        Kreis der Taschen, Kisten und Naegel, der Bogen der Anlage, die Bahn
        der Drohne."""
        h, a = K.WERKZEUG_HAND, K.AUSRUESTUNG
        if art == "geschuetz":
            for vz in (-1, 1):
                r = pygame.Vector2(1, 0).rotate(winkel + vz * a["geschuetz"]["bogen"] / 2.0)
                pygame.draw.line(ziel, farbe, p + r * 14.0, p + r * h["bogen"], dick)
            return
        radius = (K.NAEGEL["radius"] if art == "kraehenfuesse"
                  else a["drohne"]["kreis"] if art == "drohne"
                  else a[art]["radius"] if art in ("sanitasche", "munitionskiste") else 0.0)
        if radius <= 0.0:
            return
        r = int(radius)
        flaeche = pygame.Surface((2 * r + 2, 2 * r + 2), pygame.SRCALPHA)
        pygame.draw.circle(flaeche, tuple(farbe) + (h["kreis"],), (r + 1, r + 1), r, dick)
        ziel.blit(flaeche, (int(p.x) - r - 1, int(p.y) - r - 1))

    def _werkzeug_text(self, ziel) -> None:
        """KEIN PLATZ unter der Vorschau, in Bildpunkten (nach dem Zoom - so
        bleibt es lesbar, wie weit man auch hinausschaut)."""
        lage = self.werkzeug_lage()
        if lage is None or lage[2] or self.menue is not None or self.blick != self.ich.ebene:
            return
        q = self.kamera.zu_bild(lage[0])
        SCHRIFT.zeichnen(ziel, "KEIN PLATZ", int(q.x), int(q.y) + 14, K.WERKZEUG_HAND["kein_platz"], 1,
                         ausrichtung="mitte")

    def werkzeug_hilfe(self) -> str:
        """Die Zeile ueber der Hotbar, solange man etwas in der Hand hat."""
        art = self.werkzeug_in_hand()
        if not art:
            return ""
        return "LINKSKLICK: %s   RECHTSKLICK: ABBRECHEN" % ("STARTEN" if art == "drohne" else "PLATZIEREN")
