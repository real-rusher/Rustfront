"""
Erzeugt karten/stellung.txt - die Karte fuer STELLUNG (seit 0.34.173).

    python werkzeug_stellung.py

Eine Festung links der Mitte (Feldsteinmauer mit drei Toren, Hof mit
Holzkisten und Faessern, Sandsackring um den KOMMANDOSTAND), davor
Schuetzengraeben aus Sandsaecken, zwei Vorposten im Norden und Sueden, ein
Bach mit Furten, Waeldchen und Felsen im Osten, und am Ostrand die drei
Lager, aus denen die Wellen kommen. Fester Zufall: die Datei kommt immer
gleich heraus.
"""

from __future__ import annotations

import random
from pathlib import Path

B, H = 150, 96
RND = random.Random(1730)
g = [["." for _ in range(B)] for _ in range(H)]


def setze(x, y, z):
    if 0 <= x < B and 0 <= y < H:
        g[y][x] = z


def rechteck(x0, y0, x1, y1, z):
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            setze(x, y, z)


def linie(punkte, z, breite=1):
    """Ein Weg zwischen den Punkten (Kachelkoordinaten)."""
    for (ax, ay), (bx, by) in zip(punkte, punkte[1:]):
        n = max(abs(bx - ax), abs(by - ay), 1)
        for i in range(n + 1):
            x = round(ax + (bx - ax) * i / n)
            y = round(ay + (by - ay) * i / n)
            for dx in range(-(breite // 2), breite - breite // 2):
                for dy in range(-(breite // 2), breite - breite // 2):
                    if g[y + dy][x + dx] in '."':
                        setze(x + dx, y + dy, ":")


# Hohe Wiese in Flecken.
for _ in range(70):
    cx, cy = RND.randrange(B), RND.randrange(H)
    for _ in range(RND.randint(6, 26)):
        setze(cx + RND.randint(-4, 4), cy + RND.randint(-3, 3), '"')

# Die Wege der Angreifer (wie die weg-Zeilen im Kopf).
WEGE = [
    [(142, 16), (122, 17), (104, 19), (78, 18), (60, 22), (42, 27), (42, 48)],
    [(142, 48), (122, 47), (104, 48), (86, 48), (64, 48), (42, 48)],
    [(142, 80), (122, 79), (104, 77), (78, 78), (60, 74), (42, 69), (42, 48)],
    [(78, 18), (86, 48), (78, 78)],
]

# Bach von Nord nach Sued, mit tiefen Kolken und Furten an den Wegen.
for y in range(H):
    x = 100 + round(3 * __import__("math").sin(y / 9.0))
    for dx in range(3):
        setze(x + dx, y, "+")
    if RND.random() < 0.18 and not any(abs(y - fy) < 6 for fy in (19, 48, 77)):
        setze(x + 1, y, "%")

# Waeldchen und Felsen im Osten (Deckung fuer die Angreifer).
for _ in range(26):
    cx, cy = RND.randrange(84, 138), RND.randrange(4, H - 4)
    for _ in range(RND.randint(5, 14)):
        x, y = cx + RND.randint(-3, 3), cy + RND.randint(-3, 3)
        if g[y % H][x % B] in '."':
            setze(x, y, "k")
for _ in range(18):
    cx, cy = RND.randrange(70, 140), RND.randrange(4, H - 4)
    for _ in range(RND.randint(1, 4)):
        x, y = cx + RND.randint(-1, 1), cy + RND.randint(-1, 1)
        if g[y % H][x % B] in '."':
            setze(x, y, RND.choice("rrb"))
# Ein paar Baeume auch im Westen, hinter der Festung.
for _ in range(10):
    cx, cy = RND.randrange(3, 18), RND.randrange(4, H - 4)
    for _ in range(RND.randint(3, 8)):
        setze(cx + RND.randint(-2, 2), cy + RND.randint(-2, 2), "k")

# Die Festung: Hof aus Platten, Mauer rundherum, drei Tore.
X0, Y0, X1, Y1 = 22, 30, 62, 66
rechteck(X0, Y0, X1, Y1, "_")
for x in range(X0, X1 + 1):
    setze(x, Y0, "#")
    setze(x, Y1, "#")
for y in range(Y0, Y1 + 1):
    setze(X0, y, "#")
    setze(X1, y, "#")
# Ecktuerme: doppelte Mauer.
for (cx, cy) in ((X0, Y0), (X1 - 1, Y0), (X0, Y1 - 1), (X1 - 1, Y1 - 1)):
    rechteck(cx, cy, cx + 1, cy + 1, "#")
# Tore: Osten (zu den Lagern), Norden, Sueden - je drei Kacheln breit.
for y in range(46, 51):
    setze(X1, y, ":")
for x in range(40, 45):
    setze(x, Y0, ":")
    setze(x, Y1, ":")
# Hinter den Toren Sandsackstellungen, mit Luecke.
for y in (44, 52):
    for x in range(X1 - 4, X1 - 1):
        setze(x, y, "s")
for x in (37, 47):
    for y in range(Y0 + 2, Y0 + 4):
        setze(x, y, "s")
    for y in range(Y1 - 3, Y1 - 1):
        setze(x, y, "s")
# Der Kommandostand: ein Ring aus Sandsaecken mit vier Durchgaengen.
KX, KY = 42, 48
for dx in range(-4, 5):
    for dy in (-4, 4):
        if abs(dx) > 1:
            setze(KX + dx, KY + dy, "s")
for dy in range(-4, 5):
    for dx in (-4, 4):
        if abs(dy) > 1:
            setze(KX + dx, KY + dy, "s")
# Kisten, Faesser und Lagerhaeuschen im Hof.
for (x, y) in ((27, 34), (28, 34), (27, 35), (56, 35), (57, 35), (57, 36), (27, 61), (28, 61),
               (56, 61), (56, 62), (34, 40), (50, 56), (33, 57), (51, 40)):
    setze(x, y, "h")
for (x, y) in ((29, 34), (55, 36), (29, 61), (55, 62), (35, 40), (49, 56)):
    setze(x, y, "X")
for (x0, y0) in ((25, 44), (25, 52)):                 # zwei kleine Bunker an der Westmauer
    rechteck(x0, y0, x0 + 4, y0 + 1, "#")
# Schuetzengraeben vor der Ostmauer und den Vorposten.
for x in (68, 69):
    for y in list(range(38, 45)) + list(range(52, 59)):
        if (x + y) % 5:
            setze(x, y, "s")
for (cx, cy) in ((78, 18), (78, 78)):
    for dx in range(-3, 4):
        for dy in (-3, 3):
            if abs(dx) > 1:
                setze(cx + dx, cy + dy, "s")
    for dy in range(-2, 3):
        if dy:
            setze(cx + 3, cy + dy, "s")
    setze(cx - 4, cy - 1, "h")
    setze(cx - 4, cy + 1, "X")

# Die Wege freimachen (Feldweg), auch durch Wald und Bach (Furt).
for w in WEGE:
    linie(w, ":", 3)
    for (ax, ay), (bx, by) in zip(w, w[1:]):
        n = max(abs(bx - ax), abs(by - ay), 1)
        for i in range(n + 1):
            x = round(ax + (bx - ax) * i / n)
            y = round(ay + (by - ay) * i / n)
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    z = g[y + dy][x + dx]
                    if z in "kbr%":
                        setze(x + dx, y + dy, ":")
                    elif z == "+":
                        setze(x + dx, y + dy, "+")       # Furt: seicht bleibt
# Der Kommandostand selbst und die Lager: frei.
rechteck(KX - 1, KY - 1, KX + 1, KY + 1, "_")
for (lx, ly) in ((142, 16), (142, 48), (142, 80)):
    rechteck(lx - 5, ly - 4, lx + 5, ly + 4, ":")
    for x in range(lx - 6, lx + 7, 3):
        setze(x, ly - 5, "w")
# Rand: Felsen.
for x in range(B):
    setze(x, 0, "r")
    setze(x, H - 1, "r")
for y in range(H):
    setze(0, y, "r")
    setze(B - 1, y, "r")

# Was von der Festung aus nicht zu erreichen ist (ein Feld zwischen Baeumen),
# wird Wald - sonst laege dort ein Bodenfeld, zu dem kein Weg fuehrt.
FREI = set('."_:+')
erreicht = {(42, 48)}
offen = [(42, 48)]
while offen:
    x, y = offen.pop()
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        q = (x + dx, y + dy)
        if 0 <= q[0] < B and 0 <= q[1] < H and q not in erreicht and g[q[1]][q[0]] in FREI:
            erreicht.add(q)
            offen.append(q)
for y in range(H):
    for x in range(B):
        if g[y][x] in FREI and (x, y) not in erreicht:
            g[y][x] = "k"

KOPF = """# STELLUNG - eine Festung gegen Wellen (seit 0.34.173).
# Erzeugt mit werkzeug_stellung.py (nicht von Hand aendern - neu erzeugen).
# 150 x 96 Kacheln, eine Ebene. Satz gruen:
#   . Wiese  : Feldweg  " hohe Wiese  _ Platten  # Feldsteinmauer  r Granit  b Findling
#   s Sandsack  h Holzkiste  X Fass  k Baum  w Schrott  + seichtes Wasser  % tiefes Wasser

name: STELLUNG
satz: gruen
je_seite: 8
je_seite_bis: 16
fahrer: 4
basis1: 0 32 48 FESTUNG | trosswagen 1 0
basis2: 1 142 16 NORDLAGER |
basis3: 1 142 48 OSTLAGER |
basis4: 1 142 80 SÜDLAGER |
punkt1: 42 48 KOMMANDOSTAND
punkt2: 78 18 NORDPOSTEN
punkt3: 78 78 SÜDPOSTEN
"""
zeilen = [KOPF]
for i, w in enumerate(WEGE):
    zeilen.append("weg%d: %s\n" % (i + 1, " ".join("%d,%d" % p for p in w)))
zeilen.append("\n--- ebene 0 ---\n")
zeilen.extend("".join(r) + "\n" for r in g)
Path(__file__).with_name("karten").joinpath("stellung.txt").write_text("".join(zeilen), encoding="utf-8")
print("karten/stellung.txt geschrieben")
