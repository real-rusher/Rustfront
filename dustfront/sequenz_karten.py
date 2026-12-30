"""
DUSTFRONT - Zwischensequenzen: die Karten (seit 0.34.225)
=========================================================

Je Karte ein Rundflug ueber ihre Orte und eine kleine Szene, die nur dort
geht. Orte in Kacheln, so wie sie im Kopf der Kartendateien stehen.
"""

from __future__ import annotations

import math
import random

import pygame

from . import config as K
from . import effekte
from .sequenz import V, szene

ABEND = (255, 206, 160)
NACHT = (146, 160, 202)
MORGEN = (255, 226, 196)
KALT = (206, 222, 244)


def _k(x: float, y: float) -> V:
    return V(x * K.TILE + K.TILE / 2, y * K.TILE + K.TILE / 2)


def _flug(r, orte, sek: float = 2.6, drift=(110, 30)):
    """Von Ort zu Ort: harter Schnitt, dann langsam weiterschweben. Zeigt je
    Ort Namen und Zeile. `orte`: (x, y, NAME, Zeile, Zoom, Leben) - Leben(r, m)
    stellt auf, was dort gerade los ist (seit 0.34.228: vorher sah man nur
    leere Gegend)."""
    for nr, (x, y, name, zeile, zoom, leben) in enumerate(orte):
        d = V(drift).rotate(nr * 97)
        r.schriften = []
        r.kamera(_k(x, y) - d * 0.5, zoom)
        r.fahrt(_k(x, y) + d * 0.5, sek + 0.4, zoom * 0.94, "gerade")
        r.ort(name, zeile, sek)
        leben(r, _k(x, y))
        if nr:
            r.blitz(0.16, 0.22)
            r.klang("menue", 0.25)
        yield sek


def _gang(r, orte, weg, team: int = 0, gang: float = 0.5, zombie: bool = False, tempo: float = 60.0):
    """Ein paar Leute (oder Zombies) unterwegs, alle in dieselbe Richtung."""
    if not zombie:
        leute = r.trupp(orte, team)
        for k in leute:
            k.gehe(k.pos + V(weg), gang=gang)
        return leute
    horde = [r.zombie(("laeufer", "renner", "laeufer", "brecher")[i % 4], o, ki=False) for i, o in enumerate(orte)]
    richtung = V(weg).normalize()
    winkel = V(1, 0).angle_to(richtung)
    ab = r.t

    def schlurfen(dt):
        for i, z in enumerate(horde):
            z.pos += richtung * tempo * dt * r.b.tempo * (0.8 + 0.1 * (i % 4))
            z.winkel = winkel + 9 * math.sin(r.t * 5 + i)
        return r.t - ab < 9.0
    r.spur(schlurfen)
    return horde


def _duell(r, links, rechts, sek: float = 6.0) -> None:
    """Zwei Trupps schiessen aufeinander, abwechselnd und in Stoessen."""
    a, b = r.trupp(links, 0), r.trupp(rechts, 1, blick=180)
    for i, k in enumerate(a):
        k.schau(b[i % len(b)].pos + V(40, 0))
    for i, k in enumerate(b):
        k.schau(a[i % len(a)].pos - V(40, 0))
    alle = [k for paar in zip(a, b) for k in paar]
    for n in range(int(sek / 0.34)):
        r.nach(0.2 + 0.34 * n, lambda n=n: alle[n % len(alle)].feuer(0.3))


@szene("k_flusstal", "karte", "FLUSSTAL", "Idylle mit Einschlägen.", karte="flusstal", dauer=17, fuer="flusstal")
def _flusstal(r):
    r.ton = MORGEN

    def bruecke(r, m):
        r.wagen("buggy", m + V(-190, 18), 0, 0).fahre(m + V(620, 18), hoechst=110)
        r.wagen("panzerwagen", m + V(-400, 18), 0, 0).fahre(m + V(620, 18), hoechst=100)
        _gang(r, [m + V(150 + 44 * i, -44 + 14 * (i % 2)) for i in range(4)], (-500, 0), 0, 0.5)

    def kapelle(r, m):
        for i, (x, y) in enumerate(((-250, -60), (-190, 30), (-290, 90), (230, -30), (290, 60), (200, 120))):
            s = r.tier("schaf", m + V(x, y), i % 3)
            s.gehe(s.pos + V(60 if i % 2 else -50, 24), tempo=14)
        r.mensch("pilger", m + V(0, 96), 270)
        r.mensch("hirte", m + V(-140, 120), 200)

    def muehle(r, m):
        for i in range(6):
            h = r.tier("huhn", m + V(130 + 22 * i, -50 + 34 * (i % 3)), i % 3)
            h.gehe(h.pos + V(-70, 30), h.pos + V(40, -20), h.pos, tempo=34)
        _gang(r, [m + V(-330 - 40 * i, 4) for i in range(3)], (640, 0), 0, 0.55)

    def ostdorf(r, m):
        for i in range(6):
            z = r.tier("ziege", m + V(-260 - 34 * i, 110 + 20 * (i % 3)), i % 3)
            z.gehe(z.pos + V(700, 0), tempo=74)
        k = r.mensch("fluechtling", m + V(-330, 130), 0)
        k.gehe(k.pos + V(500, 0), tempo=70)
        r.blase(k, "HE!", 1.4)
        r.wagen("trosswagen", m + V(80, 190), 0, 0, leer=True)

    def suedbruecke(r, m):
        _duell(r, [m + V(-230, -60), m + V(-250, 0), m + V(-225, 60)], [m + V(250, -60), m + V(270, 10), m + V(245, 64)])
        r.nach(0.5, lambda: r.rakete(m + V(300, 26), m + V(-120, 20), 0.9))

    yield from _flug(r, (
        (160, 38, "NORDBRÜCKE", "TRAGLAST: HAT NIE JEMAND GEPRÜFT", 1.45, bruecke),
        (112, 21, "KAPELLE", "HEUTE KEIN GOTTESDIENST", 1.75, kapelle),
        (170, 104, "MÜHLE", "MAHLT NUR NOCH ZÄHNE", 1.6, muehle),
        (239, 93, "OSTDORF", "EINWOHNER: SIEHE ANDERE SEITE", 1.75, ostdorf),
        (179, 171, "SÜDBRÜCKE", "WIE DIE NORDBRÜCKE, NUR SÜDLICHER", 1.45, suedbruecke)))
    m = _k(164, 92)
    r.schriften = []
    # Der Werfer steht auf der Wiese am anderen Ufer und trifft meistens den Fluss.
    feuer = r.werfer(m + V(430, -130), 180, 1, m + V(60, 0))
    r.kamera(m + V(-60, 30), 1.7)
    r.fahrt(m + V(20, -20), 3.8, 1.95)
    for i, (x, y, wasser) in enumerate(((-60, -120, True), (190, -40, False), (-20, 60, True), (240, 110, False))):
        p = m + V(x, y)

        def klatsch(p=p):
            effekte.spritzer(r.b.welt, r.rnd, p.x, p.y, 0, 60, 34, 130.0)
            r.klang("platsch", 0.8)
            r.beben(2.5)
        r.nach(0.5 + 0.55 * i, lambda p=p, wasser=wasser, klatsch=klatsch: r.abschuss(
            feuer, p, 0.95, hoch=110, wucht=0.0 if wasser else 1.1, danach=klatsch if wasser else None))
    r.titel("FLUSSTAL", "SCHÖN HIER. LEIDER WISSEN DAS ALLE.", 3.4)
    yield 3.7


@szene("k_kanalstadt", "karte", "KANALSTADT", "Zentral gelegen, renovierungsbedürftig.", karte="kanalstadt",
       dauer=17, fuer="kanalstadt")
def _kanalstadt(r):
    r.ton, r.wetter = KALT, "asche"

    def bahnhof(r, m):
        # Der Bahnsteig: wer lange genug wartet, sieht so aus.
        for i in range(8):
            z = r.zombie(("laeufer", "speier", "laeufer", "brecher")[i % 4], m + V(-150 + 44 * i, 60 + 6 * (i % 2)), ki=False)
            z.winkel = 270
        k = r.mensch("fluechtling", m + V(-210, 62), 270)
        r.nach(0.7, lambda: setattr(k, "blick", m + V(0, 62)))
        r.nach(1.0, lambda: r.blase(k, "?", 1.2))

    def rathaus(r, m):
        arten = ("aerztin", "pilger", "schmuggler", "wissenschaftler", "haendler", "ueberlebende", "hirte")
        for i, a in enumerate(arten):
            k = r.mensch(a, m + V(-26 + 34 * i, -64 + 10 * math.sin(i * 1.4)), 180)
            if i:
                k.gehe(k.pos + V(-9, 0), tempo=6)
        r.wagen("krad", m + V(-150, 60), 300, 0, leer=True)

    def bruecke(r, m):
        a = r.wagen("panzerwagen", m + V(-420, -40), 0, 0)
        a.fahre(m + V(-170, -40), hoechst=110)
        b = r.wagen("buggy", m + V(430, -40), 180, 1)
        b.fahre(m + V(190, -40), hoechst=120)
        r.nach(1.7, lambda: (r.blase(a, "...", 1.0), r.blase(b, "...", 1.0)))

    def markthalle(r, m):
        # Sie schiessen an den Enden der Saecke vorbei, nicht hinein.
        _duell(r, [m + V(-290, -152), m + V(-286, 34), m + V(-330, 60)],
               [m + V(286, -152), m + V(282, 34), m + V(326, 58)])
        k = r.mensch("haendler", m + V(-20, 40), 90)
        k.gehe(k.pos + V(0, 60), tempo=60)
        r.blase(k, "!", 0.8)

    def kraftwerk(r, m):
        for x, y, farbe in ((92, -104, "schwarz"), (128, -92, "schwarz"), (160, -60, "grau"), (112, -40, "schwarz"),
                            (190, -110, "grau"), (178, -14, "grau")):
            r.qualm(m + V(x, y), 5.0, farbe, dichte=11.0, gross=30.0, hoch=26.0, vorlauf=2.2)
        w = r.wagen("schreiter", m + V(-250, -150), 90, 0)
        w.fahre(m + V(-250, 260), hoechst=70)
        _gang(r, [m + V(-180, -170), m + V(-320, -180)], (0, 420), 0, 0.45)

    yield from _flug(r, (
        (93, 21, "BAHNHOF", "DER NÄCHSTE ZUG HAT 41 JAHRE VERSPÄTUNG", 1.5, bahnhof),
        (93, 93, "RATHAUS", "SPRECHZEITEN: NEIN", 1.4, rathaus),
        (159, 110, "ALTE BRÜCKE", "DIE NEUE IST AUCH KAPUTT", 1.6, bruecke),
        (226, 128, "MARKTHALLE", "HEUTE IM ANGEBOT: DECKUNG", 1.6, markthalle),
        (228, 57, "KRAFTWERK", "KRAFT: WENIG. WERK: AUCH.", 1.7, kraftwerk)))
    m = _k(160, 109)
    r.schriften = []
    r.kamera(m + V(-80, 40), 1.8)
    r.fahrt(m + V(20, -10), 3.8, 2.05)
    r.flieger(m + V(-760, 150), m + V(900, -190), 330, team=1)
    r.nach(1.5, lambda: r.blaetter(m + V(-40, 20), 70))
    r.titel("KANALSTADT", "HINTER JEDER ECKE WARTET EINE ECKE", 3.4)
    yield 3.7


@szene("k_heerstrasse", "karte", "HEERSTRASSE", "Eine Straße, viele Meinungen.", karte="heerstrasse",
       dauer=17, fuer="heerstrasse")
def _heerstrasse(r):
    r.ton = ABEND

    def aufmarsch(r, m):
        for i, a in enumerate(("panzer", "flakwagen", "trosswagen", "panzerwagen")):
            r.wagen(a, m + V(210 - 150 * i, 0), 0, 1).fahre(m + V(900 - 150 * i, 0), hoechst=66)
        _gang(r, [m + V(180 - 90 * i, 74 * (1 if i % 2 else -1)) for i in range(6)], (600, 0), 1, 0.5)

    def hohlweg(r, m):
        r.trupp([m + V(-250, -128), m + V(-200, -140), m + V(90, -120)], 0, blick=90)
        for i, x in enumerate((-60, 30, 170)):
            k = r.figur(m + V(x, 180), 0, ("wolf", "viper", "ronin")[i], ("sturm", "lmg", "scharf")[i], -90)
            k.schau(m + V(0, 0))
        r.wagen("krad", m + V(-430, 20), 0, 1).fahre(m + V(700, -10), hoechst=210)

    def bruecke(r, m):
        r.wagen("bollwerk", m + V(-60, 0), 0, 1).fahre(m + V(700, 0), hoechst=60)
        r.wagen("werfer", m + V(-260, 6), 0, 1).fahre(m + V(700, 0), hoechst=60)
        _gang(r, [m + V(60, -60), m + V(60, 60), m + V(-140, -64), m + V(-140, 66)], (500, 0), 1, 0.45)

    def ruine(r, m):
        r.qualm(m + V(-70, 20), 5.0, "grau", dichte=12.0, gross=20.0, hoch=6.0, glut=True)
        for i, w in enumerate((200, 260, 320, 20)):
            p = m + V(-70, 20) + V(46, 0).rotate(w)
            r.figur(p, 0, ("sanitaeter", "nomad", "funker", "jackal")[i], "sturm", w + 180)
        z = r.tier("ziege", m + V(70, 60), 1)
        z.gehe(m + V(120, 90), m + V(60, 110), tempo=18)

    def depot(r, m):
        for i in range(4):
            r.wagen(("panzer", "panzerwagen", "trosswagen", "buggy")[i], m + V(-60 + 90 * i, -90), 90, 1, leer=True)
        _gang(r, [m + V(-150, 40 + 30 * i) for i in range(3)], (420, 0), 1, 0.45)

    yield from _flug(r, (
        (22, 96, "KILOMETER 0", "AB HIER WIRD ES HOLPRIG", 1.6, aufmarsch),
        (146, 72, "HOHLWEG", "GUTE AUSSICHT. VOR ALLEM AUF EUCH.", 1.6, hohlweg),
        (199, 76, "BRÜCKE", "TRAGLAST: WIRD GERADE ERMITTELT", 1.45, bruecke),
        (304, 34, "BURGRUINE", "VIEL PLATZ. KEIN DACH.", 1.5, ruine),
        (346, 57, "DEPOT", "ANKUNFT: EHER THEORETISCH", 1.5, depot)))
    # Zum Schluss sieht man, wofuer die Karte da ist: der Hinterhalt im Wald.
    m = _k(232, 66)
    r.schriften = []
    zug = [r.wagen(a, m + V(-60 - 170 * i, 40 + 62 * i), -20, 1)
           for i, a in enumerate(("panzerwagen", "trosswagen", "flakwagen"))]
    for i, w in enumerate(zug):
        w.fahre(m + V(420 - 150 * i, -140 + 56 * i), hoechst=80)
    r.trupp([m + V(-250, -150), m + V(-200, -130)], 0, blick=60)
    r.kamera(m + V(-30, 20), 1.4)
    r.fahrt(m + V(10, 0), 3.8, 1.65)
    r.titel("HEERSTRASSE", "ENDSTATION DEPOT. BITTE ALLE AUSSTEIGEN.", 3.4)
    r.nach(0.7, lambda: r.rakete(m + V(-200, -130), zug[1].pos + V(70, -20), 0.7, danach=zug[1].zerstoeren))
    r.nach(1.5, lambda: r.rakete(m + V(-250, -150), zug[0].pos + V(66, -22), 0.8, danach=zug[0].zerstoeren))
    yield 3.7


@szene("k_staubtal", "karte", "STAUBTAL", "Drei Etagen Wüste, keine Aufzugmusik.", karte="staubtal",
       dauer=12.5, fuer="staubtal")
def _staubtal(r):
    r.ton, r.wetter = ABEND, "staub"

    def kreuzung(r, m):
        a = r.wagen("buggy", m + V(-420, 10), 0, 0)
        b = r.wagen("panzerwagen", m + V(430, 36), 180, 1)
        c = r.wagen("krad", m + V(0, 330), 270, 0)
        a.fahre(m + V(-90, 10), hoechst=150)
        b.fahre(m + V(110, 26), hoechst=140)
        c.fahre(m + V(0, 110), hoechst=120)
        for i, w in enumerate((a, b, c)):
            r.nach(1.8 + 0.18 * i, lambda w=w: r.blase(w, "?", 0.8))

    def fort(r, m):
        _gang(r, [m + V(-14 + 28 * (i % 2), 210 + 40 * (i // 2)) for i in range(6)], (0, -420), 0, 0.5)
        r.trupp([m + V(-150, -60), m + V(180, -60)], 0, blick=-90)
        r.wagen("panzer", m + V(200, -10), 200, 0, leer=True)

    def schrott(r, m):
        r.wagen("trosswagen", m + V(-170, -40), 330, 0, leer=True)
        a = r.figur(m + V(-40, 20), 0, "pionier", "brecheisen", 90)
        b = r.figur(m + V(90, -60), 0, "funker", "brecheisen", 180)
        for n in range(4):
            r.nach(0.3 + 0.5 * n, lambda: (r.funken(m + V(-38, 48), 9), r.klang("metall_abprall", 0.3)))
        b.gehe(m + V(-90, -50), gang=0.4)
        r.nach(1.2, lambda: r.blase(a, "PASST!", 1.3))

    yield from _flug(r, (
        (150, 137, "KREUZUNG", "RECHTS VOR LINKS GILT NICHT MEHR", 1.5, kreuzung),
        (150, 205, "FORT", "TÜR OFFEN, STIMMUNG ZU", 1.7, fort),
        (246, 226, "SCHROTTPLATZ", "ERSATZTEILE. WOFÜR, WEISS KEINER MEHR", 1.5, schrott)), 2.8)
    m = _k(80, 188)
    r.schriften = []
    r.kamera(m + V(-60, 20), 1.8)
    r.fahrt(m + V(60, -10), 3.8, 2.0)
    for i in range(3):
        r.steppenlaeufer(m + V(-620 - 130 * i, 60 - 90 * i), m + V(900, 130 - 90 * i), 260 - 30 * i)
    _gang(r, [m + V(-60 - 40 * i, 60 + 12 * (i % 2)) for i in range(4)], (460, 60), 0, 0.6)
    r.titel("STAUBTAL", "SAND IM GETRIEBE IST HIER SERIENMÄSSIG", 3.4)
    yield 3.7


@szene("k_offen", "karte", "STAUBTAL - OFFEN", "Dasselbe Tal, noch weniger Deckung.", karte="staubtal_offen",
       dauer=13.5, fuer="staubtal_offen")
def _offen(r):
    r.ton, r.wetter = ABEND, "staub"
    b = r.wagen("buggy", _k(112, 98), 0, 0)
    b.fahre(_k(150, 100), _k(176, 101), hoechst=250)
    jaeger = [r.wagen("krad", _k(105, 97), 0, 1), r.wagen("buggy", _k(100, 101.5), 0, 1)]
    jaeger[0].fahre(_k(150, 98.5), _k(172, 99), hoechst=245)
    jaeger[1].fahre(_k(150, 101.5), _k(170, 103), hoechst=240)
    for i in range(6):
        r.steppenlaeufer(_k(116 + 10 * i, 88 + 3 * (i % 2)), _k(134 + 10 * i, 116), 150 + 20 * (i % 3))
    r.kamera(b.pos + V(40, 0), 1.1)
    r.folge(b, (50, 0), 5.0)
    r.fahrt(None, 5.0, 1.6, "gerade")
    r.ort("STAUBTAL - OFFEN", "SICHTWEITE: BIS ZUM NÄCHSTEN SCHARFSCHÜTZEN", 3.4)
    yield 1.6
    jaeger[1].haelt = True
    jaeger[1].schau(b)
    yield 2.6
    # Und da ist er schon.
    schuetze = r.figur(_k(178, 95), 0, "ghost", "scharf", 160)
    schuetze.schau(jaeger[1])
    yield from r.bis(lambda: b.pos.x > _k(166, 0).x, 4.0)
    r.fahrt(_k(172, 98), 1.4, 1.3)
    schuetze.feuer(0.1)
    yield 0.35
    r.funken(jaeger[1].pos + V(20, 0), 22)
    jaeger[1].zerstoeren()
    r.beben(3)
    yield 0.9
    r.blase(schuetze, "EINER.", 1.2)
    r.titel("STAUBTAL - OFFEN", "DECKUNG IST NUR EIN WORT", 3.2)
    r.fahrt(_k(168, 99), 3.2, 1.8)
    yield 3.4


@szene("k_schneefeld", "karte", "SCHNEEFELD", "Klein, kalt, weiß.", karte="schneefeld", dauer=13,
       fuer="schneefeld")
def _schneefeld(r):
    r.ton, r.wetter = KALT, "schnee"
    k = r.figur(_k(8, 21), 0, "rekrut", "sturm", 0)
    k.gehe(_k(44, 21.5), gang=0.55)
    verfolger = r.trupp([_k(2.6, 20.6), _k(1.4, 21.4)], 1, ("viper", "wolf"))
    r.kamera(k.pos + V(60, 0), 0.62)
    r.folge(k, (24, 0), 4.0)
    r.ort("SCHNEEFELD", "TEMPERATUR: JA", 3.0)
    yield 3.0
    r.sprich("REKRUT", "Wer hat hier 'Sommerausrüstung' angekreuzt?")
    yield 3.0
    for i, w in enumerate(verfolger):
        w.k.pos.update(k.pos - V(330 + 34 * i, 6 - 12 * i))
        w.gehe(_k(42 - i, 21.5), gang=0.55)
    r.fahrt(None, 1.6, 1.25)
    r.folge(k, (-130, 0), 2.4)
    yield 1.7
    r.sprich("VERFOLGER", "Schwer zu finden, der Kerl.")
    yield 1.6
    r.titel("SCHNEEFELD", "SPUREN VERRATEN DICH. ZÄHNEKLAPPERN AUCH.", 3.2)
    yield 3.4


@szene("k_stellung", "karte", "DAS LAGER", "Vier Wände, fünf Landezonen.", karte="stellung", dauer=16.0,
       fuer="stellung", wege=True)
def _stellung(r):
    r.ton = MORGEN

    def stand(r, m):
        _gang(r, [m + V(-260 + 30 * i, 120) for i in range(3)], (460, 0), 0, 0.5)
        koch = r.mensch("haendler", m + V(0, -10), 90)
        r.qualm(m + V(26, 10), 4.0, "weiss", dichte=8.0, gross=8.0, hoch=4.0)
        for i in range(4):
            r.figur(m + V(-60 + 34 * i, 50), 0, ("nomad", "viper", "jackal", "funker")[i], "sturm", 270)
        r.nach(1.0, lambda: r.blase(koch, "BOHNEN!", 1.4))

    def norden(r, m):
        _gang(r, [m + V(-70 + 46 * (i % 4), -190 + 48 * (i // 4) + 14 * (i % 2)) for i in range(12)], (0, 400), 0,
              zombie=True, tempo=92.0)

    def steinbruch(r, m):
        r.wagen("panzer", m + V(230, -70), 165, 1).fahre(m + V(-560, 150), hoechst=80)
        _gang(r, [m + V(140 + 34 * i, -20 + 22 * (i % 2)) for i in range(5)], (-600, 130), 1, 0.7)

    def osten(r, m):
        for i, a in enumerate(("panzerwagen", "buggy", "krad")):
            r.wagen(a, m + V(200 + 130 * i, 0), 180, 1).fahre(m + V(-700, 0), hoechst=130)
        # Fuer den naechsten Halt: die Kapseln fallen schon, wenn man hinsieht.
        s = _k(62, 81)
        for i, (x, y) in enumerate(((-120, 20), (40, -50), (150, 50))):
            r.nach(0.5 + 0.4 * i, lambda x=x, y=y: r.kapsel(s + V(x, y), 1))

    def sueden(r, m):
        r.trupp([m + V(-30, -210), m + V(20, -200)], 0, blick=90)

    yield from _flug(r, (
        (62, 46, "KOMMANDOSTAND", "HIER WIRD ENTSCHIEDEN, WER KOCHT", 1.5, stand),
        (62, 11, "NORDFELD", "GÄSTE KOMMEN GERN VON HIER", 1.5, norden),
        (101, 14, "STEINBRUCH", "UND VON HIER", 1.5, steinbruch),
        (106, 46, "OSTWIESE", "UND VON HIER", 1.5, osten),
        (62, 81, "SÜDFELD", "WIR SEHEN DAS MUSTER AUCH", 1.5, sueden)), 2.4)
    # Das Lager wehrt sich, nach allen Seiten.
    m = _k(62, 46)
    r.schriften = []
    for i in range(8):
        p = m + V(150, 0).rotate(22 + 45 * i) * (1.0 + 0.25 * (i % 2))
        k = r.figur(p, 0, K.SEQUENZ["trupp"][i % len(K.SEQUENZ["trupp"])], ("lmg", "sturm")[i % 2])
        k.schau(m + (p - m) * 5)
        for n in range(4):
            r.nach(0.2 + 0.1 * i + 0.85 * n, lambda k=k: k.feuer(0.4))
    r.kamera(m + V(-30, 20), 1.2)
    r.fahrt(m, 3.8, 1.6)
    r.titel("DAS LAGER", "WÄNDE SIND NUR SO GUT WIE DIE NÄCHSTE WELLE", 3.4)
    yield 3.7


# ══════════════════════════════════════════════════════════════════
# Was nur dort geht
# ══════════════════════════════════════════════════════════════════

@szene("o_furt", "karte", "DIE ABKÜRZUNG", "Die Karte sagte Furt. Der Buggy sagte blubb.", karte="flusstal",
       dauer=13.5)
def _furt(r):
    r.ton = MORGEN
    ufer = _k(152, 87)                      # links Wiese, zwei Kacheln seicht, dann tief
    r.kamera(ufer + V(-90, 0), 0.75)
    b = r.wagen("buggy", ufer + V(-330, 0), 0, 0)
    a = r.figur(ufer + V(-66, 66), 0, "pionier", "mp", 200)
    a.schau(b)
    b.fahre(ufer + V(400, 0), hoechst=190)
    r.fahrt(ufer + V(20, 6), 2.2, 0.72)
    r.sprich("FAHRER", "Ich kenne hier eine Abkürzung!")
    yield from r.bis(lambda: b.pos.x > ufer.x + 4, 5.0)
    r.klang("platsch", 1.0)
    r.beben(2.5)
    a.schau(ufer + V(110, 0))
    f = r.versinken(b, 104)
    r.fahrt(ufer + V(60, 4), 1.4, 0.55)
    yield 1.5
    r.sprich("FAHRER", "Tiefer als sonst.")
    yield 1.5
    k = r.raus(b, f.pos + V(-6, 20))
    if k is not None:
        k.gehe(ufer + V(-34, 24), gang=0.8)
    yield 1.2
    r.blase(f, "BLUBB", 1.6)
    r.klang("platsch", 0.4)
    yield 2.2
    r.blase(a, "...", 1.4)
    if k is not None:
        k.schau(a)
    r.fahrt(ufer + V(0, 24), 1.8, 0.5)
    yield 1.4
    r.sprich("PIONIER", "Das war die Abkürzung zum Grund.")
    yield 3.0


def _wasserrand(r) -> V:
    """Ein Ufer, an dem man von Westen gerade ins tiefe Wasser faehrt: links
    zwoelf freie Kacheln, rechts Wasser."""
    e = r.b.welt.ebene(0)
    bestes = None
    for ty in range(20, e.hoehe - 20):
        for tx in range(20, e.breite - 20):
            d = e.daten(tx, ty)
            if not (d.get("seicht") or d.get("sperrt")):
                continue
            if e.daten(tx - 1, ty).get("seicht") or e.daten(tx - 1, ty).get("sperrt"):
                continue
            frei = all(not (e.daten(tx - x, ty + y)["fest"] or e.daten(tx - x, ty + y).get("sperrt"))
                       for x in range(1, 12) for y in (-1, 0, 1))
            if frei:
                abstand = abs(tx - e.breite / 2) + abs(ty - e.hoehe / 2)
                if bestes is None or abstand < bestes[0]:
                    bestes = (abstand, tx, ty)
    return _k(bestes[1], bestes[2]) if bestes else V(e.pixel_breite / 2, e.pixel_hoehe / 2)


@szene("o_ampel", "karte", "ROTPHASE", "In der Kanalstadt gelten noch Regeln. Eine.", karte="kanalstadt", dauer=10.5)
def _ampel(r):
    r.ton = KALT
    f = r.feld(20, 9)
    m = f.mitte
    zustand = {"rot": True}

    def ampel(ziel, regie):
        import pygame
        p = regie.b.kamera.zu_bild(m + V(40, -70))
        z = max(0.5, regie.b.kamera.zoom)
        b, h = int(12 / z), int(26 / z)
        pygame.draw.rect(ziel, (24, 22, 22), (p.x - b / 2, p.y - h / 2, b, h))
        pygame.draw.rect(ziel, (90, 84, 78), (p.x - b / 2, p.y - h / 2, b, h), 1)
        rad = max(2, int(4 / z))
        pygame.draw.circle(ziel, (236, 60, 44) if zustand["rot"] else (70, 24, 20), (p.x, p.y - h / 4), rad)
        pygame.draw.circle(ziel, (90, 226, 110) if not zustand["rot"] else (22, 60, 30), (p.x, p.y + h / 4), rad)
    r.malen.append(ampel)
    zug = [r.wagen("panzer", m + V(-300, 0), 0, 0), r.wagen("schreiter", m + V(-430, 0), 0, 0)]
    zug[0].fahre(m + V(-60, 0), hoechst=80)
    zug[1].fahre(m + V(-170, 0), hoechst=80)
    r.kamera(m + V(-80, -20), 0.8)
    r.fahrt(m + V(-30, -20), 5.0, 0.7)
    yield 3.2
    huhn = r.tier("huhn", m + V(16, 120))
    huhn.gehe(m + V(16, -130), tempo=46)
    r.sprich("FAHRER", "Rot ist rot.")
    yield 2.4
    r.sprich("MECHPILOTIN", "Hier fährt seit vierzig Jahren niemand.")
    yield 2.4
    zustand["rot"] = False
    r.klang("menue_ok", 0.6)
    for w in zug:
        w.fahre(m + V(800, 0), hoechst=130)
    r.sprich("FAHRER", "Grün.")
    yield 2.2


@szene("o_sandsturm", "karte", "SICHTWEITE NULL", "Im Sandsturm sind alle gleich. Gleich verloren.",
       karte="staubtal_offen", dauer=10)
def _sandsturm(r):
    r.ton, r.wetter = (220, 170, 120), "sturm"
    f = r.feld(18, 10).kulisse()
    m = f.mitte
    a = r.trupp([m + V(-180 - 34 * i, -30 + 14 * (i % 2)) for i in range(3)], 0)
    b = r.trupp([m + V(180 + 34 * i, 40 + 14 * (i % 2)) for i in range(3)], 1, blick=180)
    for k in a:
        k.gehe(k.pos + V(420, 20), gang=0.4)
    for k in b:
        k.gehe(k.pos + V(-420, -20), gang=0.4)
    # Sandfahnen jagen durchs Bild: mal sieht man drei Meter weit, mal keinen.
    fahnen = [_sandfahne(1), _sandfahne(2)]
    lage = {"dicht": 0.45}

    def sand(ziel, regie):
        breit = fahnen[0].get_width()
        for nr, tempo in enumerate((520.0, 860.0)):
            x = int(regie.t * tempo) % breit
            fahnen[nr].set_alpha(int(255 * lage["dicht"] * (0.75 + 0.25 * math.sin(regie.t * (1.7 + nr)))))
            ziel.blit(fahnen[nr], (x - breit, 0))
            ziel.blit(fahnen[nr], (x, 0))
    r.malen.append(sand)
    r.ueber(5.5, lambda w: lage.__setitem__("dicht", w), 0.45, 0.8)
    r.kamera(m, 0.8)
    r.fahrt(m, 6.0, 0.62)
    r.sprich("ROT", "Siehst du was?")
    yield 2.4
    r.sprich("BLAU", "Nein. Du?")
    yield 1.8
    r.sprich("ROT", "Auch nicht.")
    yield 1.6
    r.blase(a[0], "...", 1.0)
    r.blase(b[0], "...", 1.0)
    yield 0.6
    # Fuer einen Augenblick reisst es auf.
    r.ueber(0.7, lambda w: lage.__setitem__("dicht", w), 0.8, 0.15)
    yield 0.8
    r.blase(a[0], "!", 0.8)
    r.blase(b[0], "!", 0.8)
    for k in a:
        k.gehe(k.pos + V(-500, -60), gang=1.0)
    for k in b:
        k.gehe(k.pos + V(500, 60), gang=1.0)
    r.ueber(2.0, lambda w: lage.__setitem__("dicht", w), 0.15, 1.0)
    yield 2.4


def _sandfahne(saat: int) -> pygame.Surface:
    """Eine Lage Sandwolken, 960 Pixel breit und nahtlos: ein Rauschen in drei
    Groessen, in Windrichtung gestreckt und in fuenf Stufen gebrochen - weiche
    Schwaden in groben Bildpunkten statt harter Striche."""
    rnd = random.Random("sand%d" % saat)
    b, h, p = 240, 90, 4
    lagen = []
    for spalten, zeilen, stark in ((5, 5, 0.55), (12, 11, 0.3), (30, 26, 0.15)):
        netz = [[rnd.random() for _ in range(spalten)] for _ in range(zeilen + 2)]
        lagen.append((spalten, zeilen, stark, netz))
    klein = pygame.Surface((b, h), pygame.SRCALPHA)
    stufen = (None, (176, 128, 78, 70), (190, 142, 88, 118), (204, 156, 100, 165), (218, 172, 116, 205))
    for y in range(h):
        for x in range(b):
            wert = 0.0
            for spalten, zeilen, stark, netz in lagen:
                # Die Schwaden haengen schraeg: der Wind drueckt sie nach unten.
                fx, fy = ((x + y * 0.5) / b * spalten) % spalten, y / h * zeilen
                ix, iy = int(fx), int(fy)
                qx, qy = fx - ix, fy - iy
                qx, qy = qx * qx * (3 - 2 * qx), qy * qy * (3 - 2 * qy)
                n = (ix + 1) % spalten
                oben = netz[iy][ix] * (1 - qx) + netz[iy][n] * qx
                unten = netz[iy + 1][ix] * (1 - qx) + netz[iy + 1][n] * qx
                wert += stark * (oben * (1 - qy) + unten * qy)
            # Ein Schachbrettraster an den Stufen, wie bei allem Rauch im Spiel.
            stufe = int((wert - 0.3) * 9.0 + (0.5 if (x + y) & 1 else 0.0))
            if stufe > 0:
                klein.set_at((x, y), stufen[min(4, stufe)])
    return pygame.transform.scale(klein, (b * p, h * p))


@szene("o_lager", "karte", "SCHICHTWECHSEL", "Im Lager geht alles seinen Gang. Meistens im Kreis.",
       karte="stellung", dauer=11.0)
def _lager(r):
    r.ton = MORGEN
    f = r.feld(16, 10)
    m = f.mitte
    a = r.figur(m + V(-120, 0), 0, "gefreiter", "sturm", 0)
    b = r.figur(m + V(120, 0), 0, "gefreiter", "sturm", 180)
    a.gehe(m + V(-18, 0), gang=0.5)
    b.gehe(m + V(18, 0), gang=0.5)
    r.kamera(m, 0.6)
    r.fahrt(m, 3.0, 0.42)
    yield 2.6
    r.sprich("WACHE A", "Parole?")
    yield 1.6
    r.sprich("WACHE B", "Du hast sie mir gestern gesagt.")
    yield 2.2
    r.sprich("WACHE A", "Stimmt. Und wie war sie?")
    yield 2.2
    r.blase(b, "...", 1.6)
    r.fahrt(m, 2.0, 0.8)
    yield 1.8
