"""Der FLAKPANZER (seit 0.34.203, gewuenscht: "einen komplett neuen
Flakpanzer, inspiriert von den Flakpanzern, die Deutschland im Zweiten
Weltkrieg hatte - ein Flakwagen, der stark gepanzert ist und deutlich mehr
kostet").

Gezeichnet wie art_fahrzeuge.py auf derselben Zeichenflaeche (`_Blatt`):
eine lange Kettenwanne mit Schuerzen ueber den Ketten und Tarnanstrich in
Dunkelgelb mit gruenen und braunen Streifen, darauf ein offener,
neuneckiger Turm aus duennen Platten. Im Turm sitzt der Vierling des
Flakwagens (art_neue_fahrzeuge.flak_lafette) - dieselben vier Rohre, nur
hinter Panzerplatten. Wie beim Panzer sind Wanne (`flakpanzer`, mit
Kettenphasen) und Turm (`flakpanzer_turm`, Drehpunkt in der Bildmitte)
getrennte Bilder."""

from __future__ import annotations

import math
import random

import pygame

from . import config as K
from .art_fahrzeuge import (GROESSE, N, _Blatt, _kette, _kombi_fahrer, _schatten, _staub,
                            _wrack)
from .core import platzhalter

G = GROESSE
_NEUTRAL = (K.C_HULL, K.C_HULL_SH, K.C_TEAL)

# Dunkelgelb mit Streifen in Olivgruen und Rotbraun.
FP_LACK = (170, 150, 96)
FP_DK = (82, 70, 42)
FP_HELL = (206, 188, 132)
FP_SCHATTEN = (130, 114, 72)
FP_GRUEN = (98, 108, 62)
FP_BRAUN = (118, 80, 50)
_STAUB_FP = [(170, 156, 116), (138, 124, 88), (190, 176, 136), (118, 104, 72)]


def _tarnung(b, rnd, umriss, n, dicke) -> None:
    """Schraege, weiche Baender ueber die Flaeche `umriss`, abwechselnd gruen
    und braun - nur innerhalb des Umrisses (eine eigene Schicht, mit dem
    Umriss als Maske). Der Zufall ist fest: jedes Bild sieht gleich aus."""
    alt = b.s
    schicht = pygame.Surface(alt.get_size(), pygame.SRCALPHA)
    xs = [p[0] for p in umriss]
    ys = [p[1] for p in umriss]
    y0, y1 = min(ys) - 2.0, max(ys) + 2.0
    b.s = schicht
    for i in range(n):
        farbe = FP_GRUEN if i % 2 == 0 else FP_BRAUN
        x = rnd.uniform(min(xs) - 4.0, max(xs))
        punkte = []
        y = y0
        while y <= y1:
            punkte.append((x + (y - y0) * 0.45 + math.sin(y * 0.4 + i * 1.7) * 1.6, y))
            y += 1.0
        b.linien(farbe, punkte, dicke)
    maske = pygame.Surface(alt.get_size(), pygame.SRCALPHA)
    b.s = maske
    b.poly((255, 255, 255, 255), umriss)
    schicht.blit(maske, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
    b.s = alt
    alt.blit(schicht, (0, 0))


def flakpanzer_wanne(ph_links: float = 0.0, ph_rechts: float = 0.0) -> pygame.Surface:
    """Die Wanne: lang und kastig, Ketten mit Schuerzen (nur vorn und hinten
    sieht man die Glieder laufen), Fahrersehklappe und Funkerluke vorn,
    Motordeck hinten, in der Mitte der Drehkranz des Turms."""
    b = _Blatt()
    rnd = random.Random(20301)
    _kette(b, -32.5, 32.5, -17.4, 8.6, ph_links)
    _kette(b, -32.5, 32.5, 17.4, 8.6, ph_rechts)
    umriss = [(30, -9), (27.5, -14.4), (-28, -14.4), (-31.5, -12), (-31.5, 12),
              (-28, 14.4), (27.5, 14.4), (30, 9)]
    b.poly(FP_DK, umriss)
    innen = [(x * 0.95 - 0.2, y * 0.9) for x, y in umriss]
    b.poly(FP_LACK, innen)
    _tarnung(b, rnd, innen, 6, 2.6)
    # Bugplatte, schraeg und dicker als beim Panzer (heller: Licht von vorn oben)
    bug = [(29.4, -8.6), (27, -13), (19, -13), (19, 13), (27, 13), (29.4, 8.6)]
    b.poly(FP_HELL, bug)
    b.linie(FP_DK, (19, -13), (19, 13), 0.8)
    for i in range(5):                                   # Ersatzglieder auf dem Bug
        b.rect((60, 56, 48), 22.2, -10.4 + i * 2.2, 3.8, 1.8, 0.3)
        b.linie((110, 104, 92), (22.6, -10.1 + i * 2.2), (25.6, -10.1 + i * 2.2), 0.3)
    # Fahrersehklappe links, Funkerluke rechts mit Kugelblende
    b.rect(FP_DK, 15.6, -10.6, 3.2, 6.4, 0.6)
    b.rect((40, 50, 56), 17.6, -9.4, 0.8, 4.0, 0.2)
    b.kreis(FP_DK, (16.4, 7.2), 2.6)
    b.kreis(FP_SCHATTEN, (16.4, 7.2), 2.0)
    b.kreis(FP_HELL, (15.9, 6.7), 0.7)
    for sy in (-1, 1):
        b.kreis((40, 34, 28), (27.6, sy * 11.6), 1.3)     # Scheinwerfer mit Tarnkappe
        b.rect((30, 28, 24), 27.0, sy * 11.6 - 0.6, 1.0, 1.2, 0.2)
    # Drehkranz des Turms
    c = (K.FLAKPANZER["turm_vor"] / G, 0.0)
    b.kreis((30, 28, 24), c, 12.6)
    b.kreis(FP_SCHATTEN, c, 12.0)
    b.kreis((58, 54, 44), c, 11.0)
    for i in range(14):
        a = i * math.pi / 7
        b.kreis((36, 32, 26), (c[0] + math.cos(a) * 11.8, c[1] + math.sin(a) * 11.8), 0.35)
    # Motordeck mit Gittern, Auspufftopf quer am Heck, Werkzeug
    for sx in (-27.2, -20.6):
        b.rect((40, 38, 32), sx, -8.6, 5.6, 17.2, 0.8)
        b.rect((76, 70, 56), sx + 0.3, -8.3, 5.0, 16.6, 0.6)
        for i in range(7):
            y = -7.2 + i * 2.4
            b.linie((34, 32, 26), (sx + 0.6, y), (sx + 5.0, y), 0.7)
    b.rect((44, 40, 34), -33.4, -9.4, 2.6, 18.8, 1.0)
    b.rect((96, 72, 52), -33.0, -8.8, 1.8, 17.6, 0.8)
    b.kreis((18, 16, 14), (-32.4, 6.8), 0.8)
    b.rohr((-14, -12.6), (2, -12.6), 0.9, (118, 96, 62), (46, 36, 24))   # Spaten
    b.rohr((-12, 12.6), (6, 12.6), 0.8, (92, 92, 86), (34, 32, 30))     # Brechstange
    # Schuerzen: Platten ueber der Kettenmitte, leicht versetzt, mit Haltern
    for sy in (-1, 1):
        y = sy * 17.4
        for i in range(5):
            x0 = -22 + i * 9.0
            dy = (0.25 if i % 2 else -0.25) * sy
            b.rect(FP_DK, x0, y - 4.6 + dy, 8.8, 9.2, 0.4)
            b.rect(FP_LACK if sy < 0 else FP_SCHATTEN, x0 + 0.4, y - 4.2 + dy, 8.0, 8.4, 0.3)
            b.linie(FP_HELL if sy < 0 else FP_LACK, (x0 + 0.6, y - 4.0 + dy), (x0 + 7.8, y - 4.0 + dy), 0.4)
            b.kreis(FP_DK, (x0 + 4.4, y - 3.2 * sy + dy), 0.4)
        _tarnung(b, rnd, [(-21.6, y - 4.0), (22.6, y - 4.0), (22.6, y + 4.0), (-21.6, y + 4.0)], 4, 2.2)
    for x in range(-18, 16, 4):                          # Nieten am Rand
        for sy in (-1, 1):
            b.kreis(FP_DK, (x, sy * 12.2), 0.4)
    _staub(b, rnd, 70, -30, 28, -13, 13, _STAUB_FP)
    return b.fertig()


def flakpanzer_turm(fahrer=None, rueckstoss: float = 0.0) -> pygame.Surface:
    """Der Turm: neun schraege Platten, oben offen, darin Boden, Munitions-
    kaesten an den Waenden und der Vierling mit seinem Schuetzen
    (art_neue_fahrzeuge.flak_lafette). Drehpunkt in der Bildmitte, die Rohre
    zeigen nach +x und ragen ueber die vordere Platte."""
    from .art_neue_fahrzeuge import flak_lafette
    b = _Blatt(N, G)
    rnd = random.Random(20302)
    aussen, innen = 14.2, 12.4
    ecken_a = [(math.cos(math.radians(20 + i * 40)) * aussen,
                math.sin(math.radians(20 + i * 40)) * aussen) for i in range(9)]
    ecken_i = [(math.cos(math.radians(20 + i * 40)) * innen,
                math.sin(math.radians(20 + i * 40)) * innen) for i in range(9)]
    b.poly((34, 30, 22), [(x * 1.06, y * 1.06) for x, y in ecken_a])
    b.poly(FP_DK, ecken_a)
    lack = [(x * 0.97, y * 0.97) for x, y in ecken_a]
    b.poly(FP_LACK, lack)
    _tarnung(b, rnd, lack, 4, 2.4)
    # Oben offen: der Boden innen, dunkel, mit Kaesten an den Waenden
    b.poly((44, 40, 32), ecken_i)
    b.poly((66, 60, 48), [(x * 0.94, y * 0.94) for x, y in ecken_i])
    for a in (130, 180, 230):
        x, y = math.cos(math.radians(a)) * 9.6, math.sin(math.radians(a)) * 9.6
        b.rect((40, 50, 34), x - 1.8, y - 1.6, 3.6, 3.2, 0.4)
        b.rect((86, 104, 62), x - 1.4, y - 1.2, 2.8, 2.4, 0.3)
    # Plattenkanten: Licht von oben links auf den Oberkanten
    for i in range(9):
        a0, a1 = ecken_a[i], ecken_a[(i + 1) % 9]
        mitte = math.degrees(math.atan2((a0[1] + a1[1]) / 2, (a0[0] + a1[0]) / 2))
        hell = -170 < mitte < -20
        b.linie(FP_HELL if hell else FP_SCHATTEN, a0, a1, 0.6)
        b.kreis(FP_DK, a0, 0.5)
    s = b.fertig()
    lafette = flak_lafette(fahrer, rueckstoss)
    s.blit(lafette, lafette.get_rect(center=(N // 2, N // 2)))
    return s


def _ganz(fahrer=None) -> pygame.Surface:
    s = flakpanzer_wanne().copy()
    t = flakpanzer_turm(fahrer)
    s.blit(t, t.get_rect(center=(N // 2 + int(K.FLAKPANZER["turm_vor"]), N // 2)))
    return s


@platzhalter("flakpanzer")
def _flakpanzer():
    return flakpanzer_wanne()


@platzhalter("flakpanzer_turm")
def _flakpanzer_turm():
    return flakpanzer_turm()


@platzhalter("flakpanzer_turm_fahrer")
def _flakpanzer_turm_fahrer():
    return flakpanzer_turm(_NEUTRAL)


@platzhalter("flakpanzer_wrack")
def _flakpanzer_wrack():
    return _wrack(_ganz(), 20303)


@platzhalter("flakpanzer_schatten")
def _flakpanzer_schatten():
    return _schatten(int(66 * G), int(36 * G), 11)


def _turm_team(kombi):
    def z():
        return flakpanzer_turm(_kombi_fahrer(kombi))
    return z


for _kombi in K.TEAMS["kombi"]:
    platzhalter("flakpanzer_turm_%s_fahrer" % _kombi["name"].lower())(_turm_team(_kombi))
