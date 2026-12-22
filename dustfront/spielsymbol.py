"""
DUSTFRONT - das Spiel-Icon (seit 0.34.221)
==========================================

Gewuenscht (Liste "Neue Sachen"): "Spiel-Icon neu". Vorher war das Icon der
Rumpf des Laeufers aus dem Hauptmenue, auf 64 px verkleinert - im Fenster
und in der Taskleiste ein brauner Fleck.

Jetzt ein Abzeichen, das man auch klein erkennt: ein Helm mit Sehschlitz
(die Spielfigur von vorn) vor einer rostroten Scheibe, darunter das flache
Plateau der Karten. Gezeichnet mit pygame, in jeder Groesse, ohne Datei -
so braucht das neue Icon keinen Download.
"""

from __future__ import annotations

import pygame

from . import config as K


def zeichnen(groesse: int = 256) -> pygame.Surface:
    """Das Icon in `groesse` x `groesse`, mit Durchsicht an den Ecken.
    Gezeichnet wird viermal so gross und dann geglaettet verkleinert."""
    g = max(16, int(groesse)) * 4
    s = pygame.Surface((g, g), pygame.SRCALPHA)
    e = g / 64.0                          # eine Einheit des 64er-Rasters

    def r(x, y, w, h):
        return pygame.Rect(int(x * e), int(y * e), int(w * e), int(h * e))

    def p(*punkte):
        return [(int(x * e), int(y * e)) for x, y in punkte]

    # Grundplatte: dunkel, abgerundet, mit Rostkante.
    pygame.draw.rect(s, (60, 30, 18), r(1, 1, 62, 62), border_radius=int(12 * e))
    pygame.draw.rect(s, (24, 16, 12), r(3, 3, 58, 58), border_radius=int(10 * e))
    # Die Sonne im Staub: eine rostrote Scheibe, oben etwas heller.
    pygame.draw.circle(s, K.C_RUST, (int(32 * e), int(28 * e)), int(21 * e))
    pygame.draw.circle(s, K.C_ORANGE, (int(32 * e), int(25 * e)), int(17 * e))
    pygame.draw.circle(s, (240, 140, 70), (int(32 * e), int(22 * e)), int(11 * e))
    # Plateau am Horizont: flach, mit steilen Kanten (wie die Karten).
    pygame.draw.polygon(s, (52, 40, 28), p((3, 46), (10, 46), (13, 40), (25, 40), (28, 46),
                                            (37, 46), (40, 42), (52, 42), (55, 46), (61, 46),
                                            (61, 61), (3, 61)))
    pygame.draw.rect(s, (40, 30, 22), r(3, 50, 58, 11))
    # Der Helm von vorn: Kuppel, Rand, Sehschlitz.
    pygame.draw.ellipse(s, (20, 14, 11), r(15, 15, 34, 32))
    pygame.draw.ellipse(s, (78, 70, 52), r(17, 16, 30, 29))           # olivgrau
    pygame.draw.ellipse(s, (100, 92, 70), r(21, 18, 18, 12))         # Glanz oben links
    pygame.draw.ellipse(s, (78, 70, 52), r(19, 21, 26, 20))
    pygame.draw.rect(s, (20, 14, 11), r(12, 35, 40, 7), border_radius=int(2 * e))
    pygame.draw.rect(s, (64, 56, 42), r(13, 36, 38, 5), border_radius=int(2 * e))
    # Sehschlitz mit glimmendem Visier.
    pygame.draw.rect(s, (14, 10, 8), r(21, 28, 22, 6), border_radius=int(2 * e))
    pygame.draw.rect(s, K.C_CREAM, r(23, 30, 18, 2))
    # Kinnteil und Atemfilter.
    pygame.draw.polygon(s, (20, 14, 11), p((24, 42), (40, 42), (37, 52), (27, 52)))
    pygame.draw.polygon(s, (58, 52, 40), p((25, 42), (39, 42), (36, 51), (28, 51)))
    pygame.draw.circle(s, (20, 14, 11), (int(32 * e), int(47 * e)), int(3 * e))
    pygame.draw.circle(s, K.C_RUST, (int(32 * e), int(47 * e)), int(2 * e))
    # Alles ausserhalb der abgerundeten Platte wegschneiden (das Plateau
    # reicht sonst in die Ecken) und die Rostkante obenauf.
    maske = pygame.Surface((g, g), pygame.SRCALPHA)
    pygame.draw.rect(maske, (255, 255, 255, 255), r(1, 1, 62, 62), border_radius=int(12 * e))
    s.blit(maske, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
    pygame.draw.rect(s, (60, 30, 18), r(1, 1, 62, 62), width=int(2 * e), border_radius=int(12 * e))
    return pygame.transform.smoothscale(s, (groesse, groesse))
