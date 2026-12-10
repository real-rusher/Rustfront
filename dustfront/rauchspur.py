"""Rauchfahnen hinter Raketen (seit 0.34.193).

Gewuenscht: "ein sichtbarer Smoke Trail hinter der Rocket wie in War
Thunder" - eine dichte Spur, die lange stehen bleibt, breiter wird,
verblasst und langsam verweht. Man soll sehen, woher eine Rakete kam und
welchen Bogen sie flog.

Die Spur ist reines Bild. Gastgeber und Gast bauen sie jeder fuer sich aus
den Raketen, die sie gerade zeichnen (Ort im Bild, also schon mit der
Hoehe zum Heli hinauf) - uebers Netz geht dafuer nichts. Jede Rakete hat
ihre eigene Spur unter ihrer Kennung; ist sie weg, steht ihre Spur noch,
bis der letzte Punkt verweht ist.
"""
from __future__ import annotations

import math
import random

import pygame

from . import config as K


class Rauchspuren:
    """Alle Rauchfahnen einer Ansicht."""

    def __init__(self) -> None:
        # Kennung -> Liste von [x, y, zeit, ebene, dx, dy], aelteste zuerst;
        # (dx, dy) ist die eigene Driftrichtung des Punkts - so quillt die
        # Spur nach hinten unregelmaessig auf statt als glatter Strich.
        self.spuren: dict = {}
        self._puffe: dict = {}
        self._rnd = random.Random(193)      # nur fuers Bild, nicht fuer das Spiel

    def _punkt(self, x, y, jetzt, ebene) -> list:
        w = self._rnd.uniform(0.0, 2.0 * math.pi)
        st = self._rnd.uniform(0.3, 1.0)
        return [x, y, jetzt, ebene, math.cos(w) * st, math.sin(w) * st]

    def fuehren(self, jetzt: float, raketen) -> None:
        """Neue Punkte hinter die Raketen legen und Verwehtes wegnehmen.

        `raketen`: (kennung, x, y, ebene) je Rakete, so wie sie gerade im
        Bild steht."""
        r = K.RAUCHSPUR
        for kennung, x, y, ebene in raketen:
            spur = self.spuren.setdefault(kennung, [])
            if spur:
                lx, ly = spur[-1][0], spur[-1][1]
                weit = math.hypot(x - lx, y - ly)
                if weit < r["abstand"]:
                    continue
                # Zwischen zwei Bildern kann sie weiter fliegen als der
                # Abstand: dann die Luecke mit Punkten fuellen, sonst
                # zerfaellt die Spur bei wenig Bildern je Sekunde in Perlen.
                schritte = min(40, int(weit // r["abstand"]))
                for i in range(1, schritte):
                    a = i / schritte
                    spur.append(self._punkt(lx + (x - lx) * a, ly + (y - ly) * a, jetzt, ebene))
            spur.append(self._punkt(x, y, jetzt, ebene))
            if len(spur) > r["hoechstens"]:
                del spur[:len(spur) - r["hoechstens"]]
        weg = []
        for kennung, spur in self.spuren.items():
            n = 0
            while n < len(spur) and jetzt - spur[n][2] > r["dauer"]:
                n += 1
            if n:
                del spur[:n]
            if not spur:
                weg.append(kennung)
        for kennung in weg:
            del self.spuren[kennung]

    def _puff(self, radius: int, farbe, deckung: int) -> pygame.Surface:
        """Ein weicher Rauchball, zwischengespeichert (Radius, Farbe und
        Deckung grob gestuft, damit es wenige verschiedene gibt)."""
        schluessel = (radius, farbe, deckung)
        s = self._puffe.get(schluessel)
        if s is None:
            groesse = radius * 2 + 2
            s = pygame.Surface((groesse, groesse), pygame.SRCALPHA)
            for i in range(radius, 0, -1):
                # aussen duenn, innen dicht
                a = int(deckung * (1.0 - (i / (radius + 1.0)) ** 2))
                pygame.draw.circle(s, (*farbe, max(0, min(255, a))),
                                   (radius + 1, radius + 1), i)
            if len(self._puffe) > 600:
                self._puffe.clear()
            self._puffe[schluessel] = s
        return s

    def zeichnen(self, ziel, ecke, jetzt: float, ebene: int) -> None:
        r = K.RAUCHSPUR
        dauer = max(0.01, r["dauer"])
        fr, fa, gl = r["farbe_frisch"], r["farbe_alt"], r["glut"]
        breite, hoehe = ziel.get_size()
        for spur in self.spuren.values():
            letzter = len(spur) - 1
            for i, (x, y, t, eb, dx, dy) in enumerate(spur):
                if eb != ebene:
                    continue
                alter = max(0.0, jetzt - t)
                f = min(1.0, alter / dauer)
                radius = int(round(r["r_start"] + (r["r_ende"] - r["r_start"]) * math.sqrt(f)))
                deckung = int(r["deckung"] * (1.0 - f) ** 1.6) // 8 * 8
                if deckung <= 0:
                    continue
                quellen = r["quellen"] * math.sqrt(alter)
                px = x - ecke.x + r["wind"][0] * alter + dx * quellen
                py = y - ecke.y + r["wind"][1] * alter - r["aufstieg"] * alter + dy * quellen
                if not (-radius <= px < breite + radius and -radius <= py < hoehe + radius):
                    continue
                g = min(1.0, f * 3.0)
                farbe = tuple(int(fr[k] + (fa[k] - fr[k]) * g) // 6 * 6 for k in range(3))
                if i >= letzter - 1 and alter < 0.12:
                    farbe = gl          # der Schein direkt an der Duese
                s = self._puff(max(1, radius), farbe, deckung)
                ziel.blit(s, (px - s.get_width() / 2, py - s.get_height() / 2))
