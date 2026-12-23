"""
DUSTFRONT - Zwischensequenzen: die Karten (seit 0.34.225)
=========================================================

Je Karte ein Rundflug ueber ihre Orte und eine kleine Szene, die nur dort
geht. Orte in Kacheln, so wie sie im Kopf der Kartendateien stehen.
"""

from __future__ import annotations

from . import config as K
from .sequenz import V, szene

ABEND = (255, 206, 160)
NACHT = (146, 160, 202)
MORGEN = (255, 226, 196)
KALT = (206, 222, 244)


def _k(x: float, y: float) -> V:
    return V(x * K.TILE + K.TILE / 2, y * K.TILE + K.TILE / 2)


def _flug(r, orte, sek: float = 2.3, drift=(150, 40)):
    """Von Ort zu Ort: harter Schnitt, dann langsam weiterschweben. Zeigt je
    Ort Namen und Zeile. `orte`: (x, y, NAME, Zeile, Zoom)."""
    for nr, (x, y, name, zeile, zoom) in enumerate(orte):
        d = V(drift).rotate(nr * 97)
        r.schriften = []
        r.kamera(_k(x, y) - d * 0.5, zoom)
        r.fahrt(_k(x, y) + d * 0.5, sek + 0.4, zoom * 0.92, "gerade")
        r.ort(name, zeile, sek)
        if nr:
            r.blitz(0.16, 0.22)
            r.klang("menue", 0.25)
        yield sek


@szene("k_flusstal", "karte", "FLUSSTAL", "Idylle mit Einschlägen.", karte="flusstal", dauer=14, fuer="flusstal")
def _flusstal(r):
    r.ton = MORGEN
    r.wagen("buggy", _k(150, 38), 0, 0).fahre(_k(174, 38), hoechst=120)
    yield from _flug(r, (
        (160, 38, "NORDBRÜCKE", "TRAGLAST: HAT NIE JEMAND GEPRÜFT", 1.2),
        (112, 32, "KAPELLE", "HEUTE KEIN GOTTESDIENST", 1.0),
        (169, 98, "MÜHLE", "MAHLT NUR NOCH ZÄHNE", 1.1),
        (239, 97, "OSTDORF", "EINWOHNER: SIEHE ANDERE SEITE", 1.1),
        (179, 171, "SÜDBRÜCKE", "WIE DIE NORDBRÜCKE, NUR SÜDLICHER", 1.2)), 2.25)
    r.kamera(_k(170, 105), 1.7)
    r.fahrt(_k(170, 95), 2.6, 2.0)
    r.titel("FLUSSTAL", "SCHÖN HIER. LEIDER WISSEN DAS ALLE.", 2.5)
    yield 2.4


@szene("k_kanalstadt", "karte", "KANALSTADT", "Zentral gelegen, renovierungsbedürftig.", karte="kanalstadt",
       dauer=14, fuer="kanalstadt")
def _kanalstadt(r):
    r.ton, r.wetter = KALT, "asche"
    yield from _flug(r, (
        (93, 19, "BAHNHOF", "DER NÄCHSTE ZUG HAT 41 JAHRE VERSPÄTUNG", 1.1),
        (93, 94, "RATHAUS", "SPRECHZEITEN: NEIN", 1.1),
        (159, 108, "ALTE BRÜCKE", "DIE NEUE IST AUCH KAPUTT", 1.1),
        (226, 129, "MARKTHALLE", "HEUTE IM ANGEBOT: DECKUNG", 1.1),
        (224, 57, "KRAFTWERK", "KRAFT: WENIG. WERK: AUCH.", 1.1)), 2.25)
    r.kamera(_k(160, 116), 1.7)
    r.fahrt(_k(160, 104), 2.6, 2.0)
    r.titel("KANALSTADT", "HINTER JEDER ECKE WARTET EINE ECKE", 2.5)
    yield 2.4


@szene("k_heerstrasse", "karte", "HEERSTRASSE", "Eine Straße, viele Meinungen.", karte="heerstrasse",
       dauer=13, fuer="heerstrasse")
def _heerstrasse(r):
    r.ton = ABEND
    punkte = [(19, 96), (75, 85), (124, 77), (179, 76), (232, 66), (282, 82), (342, 59)]
    r.kamera(_k(*punkte[0]), 1.3)
    r.ort("KILOMETER 0", "AB HIER WIRD ES HOLPRIG", 2.6)
    for i, p in enumerate(punkte[1:]):
        r.fahrt(_k(*p), 1.7, 1.45, "gerade")
        if i == 2:
            r.schriften = []
            r.ort("KILOMETER 5", "DIE HÄLFTE. DER REST IST SCHLIMMER.", 2.6)
        yield 1.7
    r.schriften = []
    r.titel("HEERSTRASSE", "ENDSTATION DEPOT. BITTE ALLE AUSSTEIGEN.", 2.6)
    r.fahrt(_k(347, 58), 2.6, 1.7)
    yield 2.5


@szene("k_staubtal", "karte", "STAUBTAL", "Drei Etagen Wüste, keine Aufzugmusik.", karte="staubtal",
       dauer=11, fuer="staubtal")
def _staubtal(r):
    r.ton, r.wetter = ABEND, "staub"
    yield from _flug(r, (
        (150, 137, "KREUZUNG", "RECHTS VOR LINKS GILT NICHT MEHR", 1.2),
        (150, 197, "FORT", "TÜR OFFEN, STIMMUNG ZU", 1.2),
        (150, 48, "UNTER DER FUNKSTATION", "OBEN IST DER EMPFANG BESSER", 1.2)), 2.6)
    r.kamera(_k(150, 130), 1.7)
    r.fahrt(_k(150, 142), 2.8, 2.0)
    r.titel("STAUBTAL", "SAND IM GETRIEBE IST HIER SERIENMÄSSIG", 2.7)
    yield 2.6


@szene("k_offen", "karte", "STAUBTAL - OFFEN", "Dasselbe Tal, noch weniger Deckung.", karte="staubtal_offen",
       dauer=9.0, fuer="staubtal_offen")
def _offen(r):
    r.ton, r.wetter = ABEND, "sturm"
    r.kamera(_k(110, 100), 1.0)
    r.fahrt(_k(190, 100), 9.0, 1.5, "gerade")
    r.ort("STAUBTAL - OFFEN", "SICHTWEITE: BIS ZUM NÄCHSTEN SCHARFSCHÜTZEN", 3.2)
    ballen = r.ding("gestruepp", _k(118, 98), 0, 7)
    ballen.dreh, ballen.huepft = 300, 6
    ballen.gehe(_k(200, 104), tempo=300)
    yield 5.8
    r.titel("STAUBTAL - OFFEN", "DECKUNG IST NUR EIN WORT", 2.8)
    yield 2.8


@szene("k_schneefeld", "karte", "SCHNEEFELD", "Klein, kalt, weiß.", karte="schneefeld", dauer=9.5,
       fuer="schneefeld")
def _schneefeld(r):
    r.ton, r.wetter = KALT, "schnee"
    r.kamera(_k(10, 28), 0.9)
    r.fahrt(_k(40, 22), 7.0, 1.3, "gerade")
    r.ort("SCHNEEFELD", "TEMPERATUR: JA", 3.0)
    k = r.figur(_k(8, 30), 0, "rekrut", "sturm", 0)
    k.gehe(_k(30, 29), gang=0.6)
    yield 3.4
    r.sprich("REKRUT", "Wer hat hier 'Sommerausrüstung' angekreuzt?")
    yield 2.8
    r.titel("SCHNEEFELD", "SPUREN VERRATEN DICH. ZÄHNEKLAPPERN AUCH.", 2.8)
    yield 2.8


@szene("k_stellung", "karte", "DAS LAGER", "Vier Wände, fünf Landezonen.", karte="stellung", dauer=13.0,
       fuer="stellung")
def _stellung(r):
    r.ton = MORGEN
    yield from _flug(r, (
        (62, 46, "KOMMANDOSTAND", "HIER WIRD ENTSCHIEDEN, WER KOCHT", 1.2),
        (62, 9, "NORDFELD", "GÄSTE KOMMEN GERN VON HIER", 1.2),
        (101, 14, "STEINBRUCH", "UND VON HIER", 1.2),
        (108, 46, "OSTWIESE", "UND VON HIER", 1.2),
        (62, 83, "SÜDFELD", "WIR SEHEN DAS MUSTER AUCH", 1.2)), 2.0)
    r.kamera(_k(62, 50), 1.4)
    r.fahrt(_k(64, 46), 2.8, 2.0)
    r.titel("STELLUNG", "WÄNDE SIND NUR SO GUT WIE DIE NÄCHSTE WELLE", 2.7)
    yield 2.6


# ══════════════════════════════════════════════════════════════════
# Was nur dort geht
# ══════════════════════════════════════════════════════════════════

@szene("o_furt", "karte", "DIE ABKÜRZUNG", "Die Karte sagte Furt. Der Buggy sagte blubb.", karte="flusstal",
       dauer=9.5)
def _furt(r):
    r.ton = MORGEN
    ufer = _wasserrand(r)
    r.kamera(ufer + V(-60, 0), 0.7)
    b = r.wagen("buggy", ufer + V(-300, 0), 0, 0)
    a = r.figur(ufer + V(-90, 70), 0, "pionier", "mp", 0)
    a.schau(b)
    b.fahre(ufer + V(240, 0), hoechst=170)
    r.fahrt(ufer, 2.4, 0.75)
    r.sprich("FAHRER", "Ich kenne hier eine Abkürzung!")
    yield 2.6
    r.klang("platsch", 0.9)
    a.schau(ufer + V(200, 0))
    yield 2.0
    r.blase(a, "...", 1.6)
    yield 1.6
    r.sprich("PIONIER", "Das war die Abkürzung zum Grund.")
    yield 2.8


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
    yield 1.2
    r.blase(a[0], "!", 0.8)
    r.blase(b[0], "!", 0.8)
    for k in a:
        k.gehe(k.pos + V(-500, -60), gang=1.0)
    for k in b:
        k.gehe(k.pos + V(500, 60), gang=1.0)
    yield 2.4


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
