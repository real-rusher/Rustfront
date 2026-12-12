# -*- coding: utf-8 -*-
"""
Erzeugt karten/heerstrasse.txt - HEERSTRASSE, die Karte fuer UEBERFALL
(seit 0.34.195).

Gewuenscht: "eine neue sehr diverse und unterschiedliche und vielseitige
Karte", auf der man eine Kolonne ueberfaellt. Die Kolonne zieht auf der
HEERSTRASSE von West nach Ost - vom AUFMARSCH bis ins DEPOT - und kommt
dabei durch acht ganz verschiedene Gegenden:

    AUFMARSCH  Kieshof mit Sandsaecken, hier stellt sich die Kolonne auf
    DORF       Hauptstrasse mit Marktplatz, Kirche, Haeusern und Gaerten
    SCHLUCHT   eine Felsenge mit Nischen, Findlingen und Fusspfaden
    FLUSS      tief, mit der steinernen Bruecke und zwei Furten
    WALD       dicht, die Strasse als Schneise, Lichtungen, Holzstapel
    SUMPF      Tuempel und hohes Gras, die Strasse auf einem Damm
    RUINE      eine zerfallene Burg auf dem Huegel ueber der Strasse
    GUTSHOF    Felder, Hof und Scheune, dahinter das DEPOT mit Mauer

Neben der Heerstrasse zwei UMGEHUNGEN - ein Feldweg im Norden (um die
Schlucht herum, durch die Nordfurt, durch den Wald) und einer im Sueden
(Suedfurt, um den Sumpf). Sperrt jemand die Bruecke oder die Schlucht,
findet die Kolonne dort einen Umweg (kolonne.py).

Die STATIONEN (Basen von ROT im Kopf): nur dort steigt ROT wieder ein,
abseits der Strasse, ein paar mit Fahrzeugen. Der AUFMARSCH ist die Basis
von BLAU (dort stellt sich die Kolonne auf).

Im Kopf steht dazu `strasse:` (die Route der Kolonne, Kachel x,y je
Punkt) und `depot:` (der Bereich, in dem ein Zielfahrzeug in Sicherheit
ist, Kacheln x0 y0 x1 y1).

Die Datei ist genau die Ausgabe dieses Werkzeugs - wer die Karte aendern
will, aendert hier (tests/test_pruefung.py prueft das).

    python werkzeug_heerstrasse.py
"""
from __future__ import annotations

import math
from pathlib import Path

from werkzeug_schlachtkarte import FEST, Leinwand, glatt, zufall

BREITE, HOEHE = 360, 150
SAAT = 19501

# Die Heerstrasse: Stuetzpunkte (Kacheln), weich verbunden.
STRASSE_STUETZ = [(5, 96), (24, 96), (44, 93), (60, 87), (80, 85), (100, 86), (114, 81),
                  (128, 76), (142, 72), (157, 71), (172, 75), (186, 77), (200, 76), (214, 73),
                  (228, 67), (242, 64), (256, 70), (268, 78), (282, 82), (296, 79),
                  (308, 71), (320, 64), (334, 60), (348, 58)]
# Seit 0.34.205 9 Kacheln (vorher 7): die Kolonne faehrt in Reihen zu dritt
# nebeneinander (K.KOLONNE aufstellung), und die Begleiter brauchen Luft.
STRASSE_BREIT = 9
# Die Umgehungen (Feldwege, schmaler; seit 0.34.205 7 Kacheln statt 5, damit
# die Reihen dort gestaffelt durchkommen).
NORD_STUETZ = [(104, 85), (106, 70), (110, 52), (122, 38), (140, 32), (162, 31), (182, 36),
               (196, 42), (206, 44), (218, 46), (230, 52), (238, 60), (243, 64)]
SUED_STUETZ = [(186, 77), (190, 92), (196, 108), (204, 118), (216, 122), (236, 124),
               (258, 128), (280, 130), (298, 124), (306, 108), (310, 90), (312, 72)]
UMWEG_BREIT = 7

DEPOT = (338, 46, 357, 70)            # Kacheln x0 y0 x1 y1 (Mauer eingeschlossen)
AUFMARSCH = (22, 96)

# Die Stationen von ROT: (x, y, Name, Fahrzeuge).
STATIONEN = [
    (58, 58, "HOCHSITZ", "krad 1 0"),
    (84, 124, "MÜHLE", "buggy 1 0"),
    (148, 18, "STEINBRUCH", "buggy 1 0"),
    (214, 110, "FÄHRHAUS", "krad 1 0"),
    (236, 30, "FÖRSTEREI", ""),
    (276, 140, "MOORHÜTTE", "buggy 1 0"),
    (304, 20, "BURGRUINE", ""),
    (330, 108, "GUTSHOF", "krad 1 0"),
]

KOPF = [
    "# HEERSTRASSE - die Karte fuer UEBERFALL (seit 0.34.195).",
    "# Erzeugt mit werkzeug_heerstrasse.py (nicht von Hand aendern - neu erzeugen).",
    "# 360 x 150 Kacheln, eine Ebene. Satz gruen:",
    "#   . Wiese  : Feldweg  ; Kiesufer  \" hohe Wiese  _ Platten  = Dielen  | Bruecke",
    "#   # Feldsteinmauer  r Granit  b Findling  s Sandsack  h Holzkiste",
    "#   X Fass  k Baum  w Schrott  + seichtes Wasser  % tiefes Wasser",
    "#   R Station Rot  B Aufmarsch Blau",
    "# strasse: die Route der Kolonne (Kachel x,y je Punkt), West nach Ost.",
    "# umweg1/2: die Umgehungen, wenn die Strasse gesperrt ist (wie strasse).",
    "# depot: dort ist ein Zielfahrzeug in Sicherheit (Kacheln x0 y0 x1 y1).",
    "",
    "name: HEERSTRASSE",
    "satz: gruen",
    "je_seite: 8",
    "je_seite_bis: 16",
    "fahrer: 4",
]


def strasse_punkte() -> list:
    return glatt(STRASSE_STUETZ, 4)


def strasse_y(x: float) -> float:
    """Wo die Mitte der Strasse bei Spalte x liegt (Stuetzpunkte linear)."""
    pts = STRASSE_STUETZ
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        if x0 <= x <= x1:
            return y0 + (y1 - y0) * (x - x0) / float(max(1, x1 - x0))
    return pts[-1][1] if x > pts[-1][0] else pts[0][1]


def fluss_x(y: float) -> float:
    return 200.0 + 3.0 * math.sin(y / 9.0) + 1.5 * math.sin(y / 4.0)


def bauen() -> Leinwand:
    r = zufall(SAAT)
    lw = Leinwand(BREITE, HOEHE, ".")
    lw.spiegeln = False

    # ── Boden: Wiese mit hohem Gras und Kiesflecken ──────────────────────
    for _ in range(170):
        cx, cy = r.randrange(BREITE), r.randrange(HOEHE)
        lw.kreis(cx, cy, r.randint(2, 6), '"', rnd=r, dichte=0.6)
    for _ in range(40):
        cx, cy = r.randrange(BREITE), r.randrange(HOEHE)
        lw.kreis(cx, cy, r.randint(1, 3), ";", rnd=r, dichte=0.5)

    # ── AUFMARSCH (x 2..44): Kieshof, Sandsaecke, Kistenstapel ──────────
    lw.rechteck(4, 86, 40, 106, ";")
    for x in range(4, 41, 3):
        if not 92 <= 96 <= 100 or x % 2 == 0:
            lw.setze(x, 85, "s")
            lw.setze(x, 107, "s")
    for (x, y) in ((10, 89), (11, 89), (10, 90), (30, 103), (31, 103), (31, 102), (16, 104), (36, 88)):
        lw.setze(x, y, "h")
    for (x, y) in ((12, 89), (32, 102), (17, 104)):
        lw.setze(x, y, "X")
    # Baumreihen und Felsen dahinter, damit der Hof ein Ort ist.
    for x in range(2, 44, 2):
        lw.setze(x, 80 + r.randint(-1, 1), "k", nur=set('.";'))
        lw.setze(x, 112 + r.randint(-1, 1), "k", nur=set('.";'))

    # ── SCHLUCHT (x 114..182): Felsmassiv mit Enge ──────────────────────
    for x in range(112, 184):
        sy = strasse_y(x)
        oben = sy - 28 - 4 * math.sin(x / 7.0)
        unten = sy + 26 + 5 * math.sin(x / 9.0 + 1.0)
        # Am Anfang und Ende laeuft der Fels aus.
        rand = min(x - 112, 183 - x)
        enge = 6 if rand > 6 else 6 + (6 - rand)
        for y in range(int(oben), int(unten) + 1):
            d = abs(y - sy)
            if d <= enge:
                continue
            if rand < 3 and r.random() < 0.5:
                continue
            if y < oben + 2 and r.random() < 0.4:
                continue
            lw.setze(x, y, "r")
    # Nischen in den Felswaenden (Hinterhalt), mit Findling davor.
    for i, x in enumerate(range(122, 178, 9)):
        sy = int(round(strasse_y(x)))
        seite = 1 if i % 2 == 0 else -1
        y0 = sy + seite * 7
        for dx in range(-1, 3):
            for dy in range(0, 4):
                lw.setze(x + dx, y0 + seite * dy, ".")
        lw.setze(x, y0, "b")
    # Findlinge in der Enge (Deckung, aber die Mitte bleibt frei).
    for x in range(118, 180, 5):
        sy = strasse_y(x)
        y = int(round(sy + r.choice((-6, 6))))
        lw.setze(x, y, "b", nur=set('.";:'))
    # Zwei Fusspfade durch den Fels (nur zu Fuss: zwei Kacheln breit).
    for punkte in ([(134, 68), (132, 58), (136, 50), (132, 42)],
                   [(160, 78), (163, 88), (158, 96), (162, 104)]):
        for (ax, ay), (bx, by) in zip(punkte, punkte[1:]):
            n = max(abs(bx - ax), abs(by - ay), 1)
            for i in range(n + 1):
                x = round(ax + (bx - ax) * i / n)
                y = round(ay + (by - ay) * i / n)
                lw.setze(x, y, ";")
                lw.setze(x + 1, y, ";")

    # Steinbruch nordlich der Schlucht: Kiesgrube mit Brocken.
    lw.kreis(148, 22, 9, ";", quer=1.6)
    for _ in range(26):
        x, y = r.randrange(134, 162), r.randrange(15, 30)
        if math.hypot((x - 148) / 1.6, y - 22) > 4:
            lw.setze(x, y, r.choice("bbr"), nur=set(';."'))

    # ── FLUSS (x ~200): tief, seichte Raender, Kiesufer ──────────────────
    for y in range(HOEHE):
        fx = fluss_x(y)
        for dx in range(-6, 7):
            x = int(round(fx + dx))
            a = abs(dx)
            if a <= 2:
                lw.setze(x, y, "%")
            elif a == 3:
                lw.setze(x, y, "+")
            elif r.random() < 0.8:
                lw.setze(x, y, ";")
    # Ufergehoelz.
    for y in range(HOEHE):
        for seite in (-1, 1):
            if r.random() < 0.12:
                lw.setze(int(fluss_x(y) + seite * r.uniform(7, 12)), y, "k", nur=set('.";'))

    # ── WALD (x 212..258): dicht, mit Lichtungen ─────────────────────────
    for y in range(6, HOEHE - 6):
        for x in range(212, 259):
            rand = min(x - 212, 258 - x)
            dichte = 0.55 if rand > 3 else 0.2 + 0.1 * rand
            if r.random() < dichte:
                lw.setze(x, y, "k", nur=set('.";'))
            elif r.random() < 0.25:
                lw.setze(x, y, '"', nur=set('.;'))
    for (cx, cy, rad) in ((224, 92, 6), (246, 100, 5), (236, 30, 8), (250, 40, 4), (230, 134, 5)):
        lw.kreis(cx, cy, rad, ".", nur=set("k\""))
    # Holzstapel an der Strasse und auf den Lichtungen.
    for (x, y) in ((222, 62), (223, 62), (247, 74), (248, 74), (225, 94), (245, 101), (246, 101)):
        lw.setze(x, y, "h")

    # ── SUMPF (x 260..296): Tuempel im hohen Gras ────────────────────────
    for y in range(50, HOEHE - 4):
        for x in range(260, 297):
            if r.random() < 0.55:
                lw.setze(x, y, '"', nur=set('.;'))
    for _ in range(46):
        cx, cy = r.randrange(262, 296), r.randrange(56, HOEHE - 8)
        lw.kreis(cx, cy, r.uniform(1.5, 3.5), "+", quer=r.uniform(0.8, 1.8))
    for _ in range(12):
        cx, cy = r.randrange(264, 294), r.randrange(92, HOEHE - 10)
        lw.kreis(cx, cy, r.uniform(1.0, 2.2), "%", quer=r.uniform(0.9, 1.6))
    for _ in range(40):
        lw.setze(r.randrange(260, 297), r.randrange(52, HOEHE - 4), "k", nur=set('"'))

    # ── RUINE (x 296..326): Burg auf dem Huegel, Felsen ──────────────────
    for (cx, cy, rad, quer) in ((300, 54, 3, 1.5), (318, 44, 2.5, 1.2), (312, 96, 3, 1.4),
                                (296, 104, 2, 1.0), (322, 86, 2, 1.6)):
        lw.kreis(cx, cy, rad, "r", quer=quer)
        lw.kreis(cx, cy, rad + 1.5, "b", rnd=r, dichte=0.25, nur=set('.";'), quer=quer)
    lw.haus(298, 28, 20, 16, r, wand="#", boden=";", tueren=(("s", 8, 4), ("w", 6, 3)), fenster=0.08,
            kaputt=0.22, innen=9)
    for (x, y) in ((302, 32), (303, 32), (312, 38), (313, 38), (306, 40)):
        lw.setze(x, y, "s")
    for _ in range(18):
        lw.setze(r.randrange(294, 322), r.randrange(24, 50), "b", nur=set('.";'))

    # ── GUTSHOF und DEPOT (x 322..358) ───────────────────────────────────
    for y in range(80, 124):
        for x in range(320, 352):
            if (y // 3) % 2 == 0:
                lw.setze(x, y, '"', nur=set('.;'))
    lw.haus(322, 94, 12, 8, r, tueren=(("n", 5, 2),), fenster=0.1)
    lw.haus(338, 92, 14, 10, r, tueren=(("w", 3, 4), ("n", 6, 3)), fenster=0.05)     # Scheune
    for (x, y) in ((336, 104), (337, 104), (336, 105)):
        lw.setze(x, y, "h")
    x0, y0, x1, y1 = DEPOT
    lw.rechteck(x0, y0, x1, y1, "_")
    for x in range(x0, x1 + 1):
        lw.setze(x, y0, "#")
        lw.setze(x, y1, "#")
    for y in range(y0, y1 + 1):
        lw.setze(x0, y, "#")
        lw.setze(x1, y, "#")
    for y in range(52, 67):             # das Tor nach Westen, breit genug fuer die Kolonne (in Reihen)
        lw.setze(x0, y, "_")
    for (x, y) in ((342, 49), (343, 49), (344, 49), (352, 49), (353, 49), (342, 67), (343, 67),
                   (352, 67), (353, 67), (354, 67)):
        lw.setze(x, y, "X" if (x + y) % 3 == 0 else "h")

    # ── DORF (x 48..106): Hauptstrasse, Marktplatz, Kirche, Haeuser ─────
    # Haeuser beidseits, Tueren zur Strasse.
    haeuser = []
    x = 50
    while x < 104:
        b = r.randint(7, 11)
        h = r.randint(6, 9)
        sy = strasse_y(x + b / 2.0)
        haeuser.append((x, int(sy - STRASSE_BREIT / 2.0 - 3 - h), b, h, "s"))
        haeuser.append((x + r.randint(0, 3), int(sy + STRASSE_BREIT / 2.0 + 3), b, h, "n"))
        x += b + r.randint(3, 6)
    for (hx, hy, b, h, tuer) in haeuser:
        if 72 <= hx <= 84:
            continue                    # dort ist der Marktplatz
        lw.haus(hx, hy, b, h, r, tueren=((tuer, b // 2 - 1, 2),), fenster=0.12, kaputt=0.06)
    # Marktplatz mit Brunnen (ein Findling) und die Kirche im Norden.
    lw.kreis(78, 85, 7, "_")
    lw.haus(70, 62, 16, 12, r, tueren=(("s", 6, 4),), fenster=0.08, innen=10)
    for (x, y) in ((76, 79), (80, 91)):
        lw.setze(x, y, "b")
    # Gaerten hinter den Haeusern: Hecken (Baumreihen) mit Durchgang.
    for gx in range(52, 104, 13):
        for y in (60, 112):
            for i in range(10):
                if i not in (4, 5):
                    lw.setze(gx + i, y + r.randint(0, 1), "k", nur=set('.";'))
    # Autowracks am Strassenrand.
    for (x, y) in ((64, 93), (92, 79)):
        lw.setze(x, y, "w")
        lw.setze(x + 1, y, "w")

    # ── Was zwischen den Gegenden liegt ──────────────────────────────────
    # Der SEE suedlich der Schlucht: tief in der Mitte, Schilf am Ufer, ein Steg.
    lw.kreis(140, 128, 11, "+", quer=2.2)
    lw.kreis(140, 128, 7, "%", quer=2.4)
    for _ in range(60):
        w = r.uniform(0, math.tau)
        d = r.uniform(11.5, 14.0)
        lw.setze(140 + math.cos(w) * d * 2.2, 128 + math.sin(w) * d, '"', nur=set(".;"))
    for x in range(140, 147):
        lw.setze(x, 116, "|")
        lw.setze(x, 117, "|")
    lw.haus(146, 110, 7, 5, r, tueren=(("s", 2, 2),), fenster=0.1)       # Bootshaus
    # Der OBSTGARTEN noerdlich des Aufmarschs: Baeume im Raster.
    for y in range(28, 62, 4):
        for x in range(14, 46, 4):
            if r.random() < 0.85:
                lw.setze(x + (y // 4) % 2, y, "k", nur=set('.";'))
    # HECKENFELDER (Bocage) im Suedwesten: Felder mit Hecken und Durchlaessen.
    for fx0, fy0 in ((8, 116), (30, 116), (52, 122), (8, 132)):
        b, h = 18, 12
        for x in range(fx0, fx0 + b + 1):
            for y in (fy0, fy0 + h):
                if not (fx0 + 7 <= x <= fx0 + 10):
                    lw.setze(x, y, r.choice('kk"b'), nur=set('.";'))
        for y in range(fy0, fy0 + h + 1):
            for x in (fx0, fx0 + b):
                if not (fy0 + 4 <= y <= fy0 + 7):
                    lw.setze(x, y, r.choice('kk"'), nur=set('.";'))
    # Der FRIEDHOF bei der Kirche: niedrige Mauer, Grabsteine.
    for x in range(88, 101):
        for y in (60, 71):
            if x not in (93, 94):
                lw.setze(x, y, "#")
    for y in range(60, 72):
        lw.setze(88, y, "#")
        lw.setze(100, y, "#")
    for y in range(62, 70, 2):
        for x in range(90, 99, 2):
            lw.setze(x, y, "b")
    # Das GEROELLFELD im Nordosten: Brocken und Felsnasen.
    for _ in range(70):
        lw.setze(r.randrange(262, 296), r.randrange(8, 44), r.choice("bbbr"), nur=set('.";'))
    for (cx, cy) in ((270, 16), (284, 30), (276, 40)):
        lw.kreis(cx, cy, 2.2, "r", quer=1.4)
    # Granattrichter und Wracks an der Strasse (hier wurde schon gekaempft).
    for (px, py) in strasse_punkte()[8::11]:
        seite = r.choice((-1, 1))
        lw.kreis(px + r.uniform(-2, 2), py + seite * (STRASSE_BREIT / 2.0 + 3), 1.6, ";")
    for (x, y) in ((186, 83), (187, 83), (262, 70), (300, 86)):
        lw.setze(x, y, "w", nur=set('.";'))

    # ── Strassen: die Heerstrasse und die Umgehungen ─────────────────────
    nord = glatt(NORD_STUETZ, 4)
    sued = glatt(SUED_STUETZ, 4)
    for punkte, breit in ((nord, UMWEG_BREIT), (sued, UMWEG_BREIT), (strasse_punkte(), STRASSE_BREIT)):
        if breit == UMWEG_BREIT:
            # Kein tiefes Wasser direkt am Umweg: er laeuft lange am Fluss und
            # durch den Sumpf, und ein Wagen, der die Kurve schneidet, saesse
            # sonst fest. An der Heerstrasse nicht - dort soll die Bruecke der
            # einzige Weg ueber den Fluss bleiben.
            lw.linie(punkte, breit + 5, "+", nur=set("%"))
        # Erst ein Streifen Wiese daneben (keine Baeume an der Kante), dann der Weg.
        lw.linie(punkte, breit + 2, ".", nur=set('k"bhwXs#'))
        lw.linie(punkte, breit, ":", nicht=set("%+|_"))
        lw.linie(punkte, breit, ":", nur=set("%+"))
    # Die Bruecke ueber den Fluss: Heerstrasse; die Furten: seichtes Wasser.
    for y in range(HOEHE):
        fx = fluss_x(y)
        sy = strasse_y(fx)
        for dx in range(-4, 5):
            x = int(round(fx + dx))
            if abs(y - sy) <= STRASSE_BREIT / 2.0 + 0.5:
                lw.setze(x, y, "|")
    for (pts, y_ab, y_bis) in ((nord, 30, 56), (sued, 104, 134)):
        for (px, py) in pts:
            if y_ab <= py <= y_bis and abs(px - fluss_x(py)) <= 6:
                lw.kreis(px, py, UMWEG_BREIT / 2.0 + 1, "+", nur=set("%"))
    # Durch das Dorf gepflastert.
    for (px, py) in strasse_punkte():
        if 54 <= px <= 102:
            lw.kreis(px, py, STRASSE_BREIT / 2.0, "_", nur=set(":"))
    # Der Damm durch den Sumpf: Kies an den Raendern, kein Wasser direkt daneben.
    for (px, py) in strasse_punkte():
        if 260 <= px <= 296:
            lw.kreis(px, py, STRASSE_BREIT / 2.0 + 2, ";", nur=set('+%"k'))

    # ── Stationen von ROT ─────────────────────────────────────────────────
    for (sx, sy, name, fz) in STATIONEN:
        lw.kreis(sx, sy, 7, ".", nicht=set("|"))
        lw.kreis(sx, sy, 3, ";")
        # Ein halber Sandsackring zur Strasse hin, ein Zelt (Kisten) dahinter.
        hin = -1 if strasse_y(sx) > sy else 1
        for i in range(-3, 4):
            if abs(i) > 1:
                lw.setze(sx + i, sy + hin * 5, "s")
        lw.setze(sx - 4, sy - hin * 3, "h")
        lw.setze(sx - 4, sy - hin * 4, "h")
        lw.setze(sx + 4, sy - hin * 3, "X")
        lw.setze(sx, sy, "R")
        lw.basen.append((0, sx, sy, name, fz))
    # Wege von jeder Station zur naechsten Strasse (zu Fuss und mit dem Wagen).
    alle = strasse_punkte() + nord + sued
    for (sx, sy, _n, _fz) in STATIONEN:
        nx, ny = min(alle, key=lambda p: math.hypot(p[0] - sx, p[1] - sy))
        lw.linie([(sx, sy), (nx, ny)], 4, ":", nur=set('.";k'))
        lw.linie([(sx, sy), (nx, ny)], 4, ":", nur=set("b"))
    # Der Aufmarsch von BLAU.
    ax, ay = AUFMARSCH
    lw.setze(ax, ay, "B")
    lw.basen.insert(0, (1, ax, ay, "AUFMARSCH", ""))
    return lw


def fertig() -> Leinwand:
    lw = bauen()
    r = zufall(SAAT + 1)
    lw.rand(r, 3, "r")
    # Was man vom Aufmarsch aus nicht erreicht, wird Wald.
    lw.erreichbar_machen(AUFMARSCH, "k")
    lw.pruefen()
    return lw


def kopf_extra() -> list:
    """`strasse:` (jeder dritte Punkt der weichen Strasse) und `depot:`."""
    pts = strasse_punkte()
    auswahl = pts[::3]
    if auswahl[-1] != pts[-1]:
        auswahl.append(pts[-1])
    raus = ["strasse: " + " ".join("%d,%d" % (int(round(x)), int(round(y))) for x, y in auswahl)]
    # Die beiden Umgehungen (Nord ueber die Furt, Sued am Sumpf): dort weicht
    # die Kolonne aus, wenn die Heerstrasse gesperrt ist (kolonne.py).
    for i, stuetz in enumerate((NORD_STUETZ, SUED_STUETZ)):
        weich = glatt(stuetz, 4)
        teil = weich[::2]
        if teil[-1] != weich[-1]:
            teil.append(weich[-1])
        raus.append("umweg%d: " % (i + 1) + " ".join("%d,%d" % (int(round(x)), int(round(y))) for x, y in teil))
    raus.append("depot: %d %d %d %d" % DEPOT)
    return raus


def als_text(lw: Leinwand) -> str:
    return lw.als_text(KOPF + kopf_extra())


if __name__ == "__main__":
    ziel = Path(__file__).with_name("karten") / "heerstrasse.txt"
    ziel.write_text(als_text(fertig()), encoding="utf-8")
    print("geschrieben:", ziel)
