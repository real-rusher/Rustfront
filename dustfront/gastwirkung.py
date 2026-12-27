"""
DUSTFRONT - Was beim Gast ankommen muss, ohne dass jemand daran denkt
=====================================================================

Seit 0.34.234. Gewuenscht: "es kommen naemlich pro Version immer mehrere neue
[Fehler beim Gast], die ich erst nach Stunden Playtesting finde". Der Grund
war immer derselbe: alles, was der Gast sehen, hoeren oder lesen soll, musste
jemand von Hand in die Weltmeldung oder auf eine Liste schreiben. Wer es
vergass, merkte am eigenen Rechner nichts - dort spielt der Gastgeber.

Hier ist es umgekehrt: was beim Gastgeber entsteht, geht hinaus, ausser es ist
ausdruecklich ausgenommen.

* **Kleinkram** (Wirkung "p"): Funken, Blut, Staub, Huelsen, Splitter,
  Spritzer und Schneespuren. Die Zeichenhelfer (entities.wolke,
  huelse_werfen, effekte.anschlag, spritzer) melden sich selbst bei
  `welt.kleinkram`. Gemeldet wird nur, was ein Gast im Bild haben kann, und
  hoechstens K.NETZ["kleinkram_hoechstens"] Stueck je Meldung.
* **Klaenge** (Wirkung "k"): jeder Klang der Welt, siehe Gefecht._klang.
* **Aufschriften** (Wirkung "u"): Text, der ueber einer Stelle aufsteigt.
* **Kameraschlaege** (Wirkung "q"): Treffer, Stampfer, Aufprall.
* **Hinweise** (Spielerfeld "hi"): `hinweis_fuer(k, text)` sagt es dem, den es
  angeht - egal, an welchem Rechner er sitzt. Nie `self.hinweis = ...` fuer
  etwas, das zu einem Spieler gehoert. "{faehigkeit}" im Text wird zur Taste
  dessen, der es liest.

Was beide Seiten selbst rechnen (Staub hinter Wagen, Aufsetzen nach einem
Sturz), traegt `@beidseitig`: es geht dann nicht noch einmal hinaus.

Geprueft wird das alles von tests/test_gastspiegel.py.
"""

from __future__ import annotations

import functools

import pygame

from . import config as K


def beidseitig(fn):
    """Eine Methode, die Gastgeber und Gast beide selbst ausfuehren: was sie an
    Effekten und Klaengen macht, wird nicht gemeldet."""
    @functools.wraps(fn)
    def mit(self, *a, **kw):
        # Die Welt selbst (Welt.beute_genommen) oder etwas, das eine hat.
        w = self if hasattr(self, "ebenen") else getattr(self, "welt", None)
        if w is None or w.beidseitig:
            return fn(self, *a, **kw)
        w.beidseitig = True
        try:
            return fn(self, *a, **kw)
        finally:
            w.beidseitig = False
    return mit


# Je Art: Name der Funktion und wie viele Werte sie braucht.
_ARTEN = {"w": 9, "h": 4, "a": 3, "s": 3, "f": 2, "b": 1}


class WirkungTeil:
    """Gemischt in Gefecht."""

    # ---- Kleinkram ----------------------------------------------------------
    def _kleinkram_melden(self, art: str, pos, ebene: int, *werte) -> None:
        """Beim Gastgeber, aus den Zeichenhelfern heraus."""
        if self._in_wirkung or self.welt.beidseitig or not self.gastgeber.leitungen:
            return
        if self._kleinkram_zahl >= K.NETZ["kleinkram_hoechstens"] or not self._gast_sieht(pos):
            return
        self._kleinkram_zahl += 1
        self._wirkung.append(["p", round(pos[0], 1), round(pos[1], 1), int(ebene), art, list(werte)])

    def _gast_sieht(self, pos) -> bool:
        """Kann ein Gast die Stelle im Bild haben? Nach dem Ort seiner Figur;
        wer tot ist oder zuschaut, sieht die Figur, der er folgt - das weiss
        der Gastgeber nicht, darum gilt dann jede Stelle bei einem Kaempfer."""
        weit = K.NETZ["kleinkram_weite"] ** 2
        x, y = pos[0], pos[1]
        for k in self.kaempfer.values():
            if k is self.ich or k.ist_bot:
                continue
            if not k.lebt:
                return True
            dx, dy = k.pos.x - x, k.pos.y - y
            if dx * dx + dy * dy <= weit:
                return True
        return False

    def _kleinkram_zeigen(self, pos, ebene: int, art, werte) -> None:
        """Beim Gast: derselbe Helfer mit denselben Werten."""
        from . import effekte
        from .entities import huelse_werfen, schneespur, wolke
        if art not in _ARTEN or not isinstance(werte, list) or len(werte) != _ARTEN[art]:
            return
        if not 0 <= ebene < len(self.welt.ebenen):
            return
        try:
            if art == "w":
                anzahl, tempo, dauer, farbe, groesse, was, streuung, richtung, reibung = werte
                wolke(self.welt, pos, max(0, min(60, int(anzahl))), float(tempo),
                      max(0.0, min(5.0, float(dauer))),
                      tuple(max(0, min(255, int(c))) for c in farbe[:3]), ebene,
                      max(1, min(6, int(groesse))), str(was), float(streuung), float(richtung), float(reibung))
            elif art == "h":
                vx, vy, dauer, reibung = (float(v) for v in werte)
                huelse_werfen(self.welt, pos, pygame.Vector2(vx, vy), max(0.0, min(30.0, dauer)), reibung, ebene)
            elif art == "a":
                if str(werte[0]) in effekte._BRUCH:
                    effekte.anschlag(self.welt, pos, ebene, str(werte[0]), float(werte[1]), float(werte[2]))
            elif art == "s":
                weite, anzahl, hoch = werte
                effekte.spritzer(self.welt, effekte.random, pos.x, pos.y, ebene, float(weite),
                                 max(0, min(60, int(anzahl))), float(hoch))
            elif art == "f":
                schneespur(self.welt, pos, ebene, pygame.Vector2(float(werte[0]), float(werte[1])))
            elif art == "b":
                self.welt.aufschlagstaub(pos, ebene, max(0.0, min(5.0, float(werte[0]))))
        except (TypeError, ValueError, IndexError):
            return

    def _aufschrift_melden(self, pos, ebene: int, text: str, farbe=K.C_CREAM) -> None:
        """Beim Gastgeber: Welt.aufschrift, und als Meldung "u" an die Gaeste."""
        from .world import Welt
        Welt.aufschrift(self.welt, pos, ebene, text, farbe)
        if text and not self._in_wirkung and not self.welt.beidseitig:
            self._wirkung.append(["u", round(pos[0], 1), round(pos[1], 1), int(ebene),
                                  [int(c) for c in farbe[:3]], str(text)])

    def _ruckeln_melden(self, kraft: float, anlass: str, pos, ebene: int, quelle) -> None:
        """Beim Gastgeber: ein Kameraschlag, der in keiner anderen Meldung
        steckt, als "q" - jeder Gast rechnet selbst, ob er ihn angeht."""
        if (self._in_wirkung or self.welt.beidseitig or pos is None or not self.gastgeber.leitungen
                or K.RUCKELN["anlass"].get(anlass, 1.0) <= 0.0 or not self._gast_sieht(pos)):
            return
        self._wirkung.append(["q", round(pos[0], 1), round(pos[1], 1), int(ebene), round(float(kraft), 2),
                              [str(anlass), int(getattr(quelle, "nummer", -1))]])

    # ---- Klaenge der eigenen Bedienung ----------------------------------------
    def klang_hier(self, name: str, laut: float = 1.0) -> None:
        """Ein Klick im eigenen Menue: nur an diesem Rechner, nie im Netz."""
        self.app.klaenge.spielen(name, laut)

    # ---- Hinweise an einen Spieler -----------------------------------------------
    def hinweis_fuer(self, k, text: str, dauer: float = 1.5) -> None:
        """Ein Hinweis unten im Bild von `k` - beim Gastgeber selbst oder ueber
        die Weltmeldung bei seinem Gast."""
        if not text or k is None:
            return
        if k is self.ich:
            self.melden(text.replace("{faehigkeit}", self._tastenname("faehigkeit")[:1]), dauer)
        elif self.ist_gastgeber and not k.ist_bot:
            alt = k.__dict__.get("_hinweis_netz") or (0, "", 0.0, 0.0)
            k._hinweis_netz = (alt[0] + 1, str(text), float(dauer), self._zeit)

    def _hinweis_eintrag(self, k):
        """Fuer die Weltmeldung: [Nummer, Text, Dauer], solange er steht."""
        h = k.__dict__.get("_hinweis_netz")
        if h is None or self._zeit > h[3] + max(1.0, h[2]):
            return None
        return [h[0], h[1], round(h[2], 1)]

    def _hinweis_lesen(self, k, eintrag) -> None:
        """Beim Gast: ein neuer Hinweis an die eigene Figur."""
        if k is not self.ich or not isinstance(eintrag, list) or len(eintrag) != 3:
            return
        try:
            nr, text, dauer = int(eintrag[0]), str(eintrag[1])[:90], min(10.0, float(eintrag[2]))
        except (TypeError, ValueError):
            return
        if nr != self.__dict__.get("_hinweis_gesehen"):
            self._hinweis_gesehen = nr
            self.melden(text.replace("{faehigkeit}", self._tastenname("faehigkeit")[:1]), dauer)
