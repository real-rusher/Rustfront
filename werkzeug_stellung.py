"""
Erzeugt karten/stellung.txt - die Karte fuer STELLUNG (neu seit 0.34.185).

    python werkzeug_stellung.py

Gewuenscht: "ein klarer Bereich zu verteidigen, der auch gut Cover bietet
und wo klar auf der Map markiert Gegner-Drops und Spawns passieren, wie im
Defense Mode in Helldivers".

* Das LAGER in der Mitte (Satz festung): eine HESCO-Wall rundherum mit
  Bastionen an den Ecken, drei Tore (Nord, Ost, Sued) mit Betonbloecken
  als Schikane davor, Schiessscharten in der Mauer. Innen Betonplatten,
  hinter jedem Tor ein Halbbogen aus Sandsaecken und Bloecken, Bunker aus
  HESCO, Munitionslager, in der Mitte der KOMMANDOSTAND im Sandsackring.
  Der Bereich steht als `zone:` im Kopf (er wird auf Boden und Karte
  umrandet).
* Im Westen ein Fluss und Felsen: der Ruecken des Lagers. Von dort kommt
  niemand.
* Rundherum fuenf LANDEZONEN (`landezoneN:` im Kopf): freie Felder, auf
  denen die Wellen in Kapseln landen - angekuendigt und markiert
  (stellung.py). Zwischen ihnen und dem Lager Deckung fuer beide Seiten:
  Felsen, Baeume, Panzerigel in Guerteln, Betonbloecke, hohes Gras.
* Am Ostrand drei Aufmarschplaetze von BLAU (Basen) - von dort fahren die
  Fahrzeuge der spaeteren Wellen los.

Fester Zufall: die Datei kommt immer gleich heraus.
"""

from __future__ import annotations

import math
import random
from pathlib import Path

B, H = 128, 92
RND = random.Random(1850)
g = [["." for _ in range(B)] for _ in range(H)]

# Das Lager (Kacheln, Mauer eingeschlossen) und der Kommandostand.
X0, Y0, X1, Y1 = 44, 28, 80, 64
KX, KY = 62, 46
TOR_N = range(60, 65)          # Nord- und Suedtor: x 60..64
TOR_O = range(44, 49)          # Osttor: y 44..48

# Die Landezonen: (x, y, Name). Freie Felder rundherum, nie im Westen.
LANDEZONEN = [
    (62, 9, "NORDFELD"),
    (101, 14, "STEINBRUCH"),
    (108, 46, "OSTWIESE"),
    (101, 78, "SENKE"),
    (62, 83, "SÜDFELD"),
]
LZ_RADIUS = 5
# Aufmarsch von BLAU am Ostrand (Fahrzeuge).
AUFMARSCH = [(121, 10, "AUFMARSCH NORD"), (121, 46, "AUFMARSCH OST"), (121, 82, "AUFMARSCH SÜD")]


def setze(x, y, z):
    if 0 <= x < B and 0 <= y < H:
        g[y][x] = z


def hole(x, y):
    return g[y][x] if 0 <= x < B and 0 <= y < H else "r"


def rechteck(x0, y0, x1, y1, z):
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            setze(x, y, z)


def im_lager(x, y, rand=0):
    return X0 - rand <= x <= X1 + rand and Y0 - rand <= y <= Y1 + rand


def nah_lz(x, y, extra=0):
    return any(math.hypot(x - lx, y - ly) <= LZ_RADIUS + extra for lx, ly, _n in LANDEZONEN)


def strecke(punkte):
    """Alle Kacheln auf den Linien zwischen den Punkten."""
    for (ax, ay), (bx, by) in zip(punkte, punkte[1:]):
        n = max(abs(bx - ax), abs(by - ay), 1)
        for i in range(n + 1):
            yield round(ax + (bx - ax) * i / n), round(ay + (by - ay) * i / n)


# ── Gelaende: hohe Wiese in Flecken, Baumgruppen, Felsen ──────────────────
for _ in range(80):
    cx, cy = RND.randrange(B), RND.randrange(H)
    for _ in range(RND.randint(6, 26)):
        setze(cx + RND.randint(-4, 4), cy + RND.randint(-3, 3), '"')

# Der Fluss im Westen (tief, mit seichten Ufern) und dahinter Wald.
for y in range(H):
    x = 17 + round(2.5 * math.sin(y / 8.0) + 1.2 * math.sin(y / 3.1))
    for dx in range(-2, 4):
        setze(x + dx, y, "+" if dx in (-2, 3) else "%")
for _ in range(30):
    cx, cy = RND.randrange(2, 13), RND.randrange(3, H - 3)
    for _ in range(RND.randint(4, 10)):
        setze(cx + RND.randint(-2, 2), cy + RND.randint(-2, 2), "k")
# Felsruecken zwischen Fluss und Lager: die Westflanke ist zu.
for y in range(14, 79):
    x = 29 + round(1.5 * math.sin(y / 5.0))
    for dx in range(RND.randint(2, 4)):
        setze(x + dx, y, "r")
for y in (31, 32, 60, 61):                     # zwei Pfade durch den Ruecken
    for x in range(26, 36):
        if hole(x, y) == "r":
            setze(x, y, ":")

# Baumgruppen und Felsen vor dem Lager (Deckung - fuer beide Seiten).
for _ in range(34):
    cx, cy = RND.randrange(36, B - 10), RND.randrange(3, H - 3)
    if im_lager(cx, cy, 6) or nah_lz(cx, cy, 3):
        continue
    for _ in range(RND.randint(3, 9)):
        x, y = cx + RND.randint(-2, 2), cy + RND.randint(-2, 2)
        if hole(x, y) in '."' and not im_lager(x, y, 4) and not nah_lz(x, y, 2):
            setze(x, y, "k")
for _ in range(30):
    cx, cy = RND.randrange(36, B - 8), RND.randrange(3, H - 3)
    if im_lager(cx, cy, 5) or nah_lz(cx, cy, 2):
        continue
    for _ in range(RND.randint(1, 4)):
        x, y = cx + RND.randint(-1, 1), cy + RND.randint(-1, 1)
        if hole(x, y) in '."' and not im_lager(x, y, 4):
            setze(x, y, "r")

# ── Das Lager ───────────────────────────────────────────────────────────────
rechteck(X0, Y0, X1, Y1, "_")
for x in range(X0, X1 + 1):
    setze(x, Y0, "#")
    setze(x, Y1, "#")
for y in range(Y0, Y1 + 1):
    setze(X0, y, "#")
    setze(X1, y, "#")
# Bastionen an den Ecken: drei mal drei HESCO, nach aussen gesetzt.
for (cx, cy) in ((X0 - 2, Y0 - 2), (X1, Y0 - 2), (X0 - 2, Y1), (X1, Y1)):
    rechteck(cx, cy, cx + 2, cy + 2, "#")
# Die Tore.
for x in TOR_N:
    setze(x, Y0, "_")
    setze(x, Y1, "_")
for y in TOR_O:
    setze(X1, y, "_")
# Schiessscharten: je eine Kachel Luecke, alle sechs Kacheln - man schiesst
# hindurch, passt aber nur einzeln durch.
for x in list(range(X0 + 5, TOR_N[0] - 2, 6)) + list(range(TOR_N[-1] + 4, X1 - 3, 6)):
    setze(x, Y0, "_")
    setze(x, Y1, "_")
for y in list(range(Y0 + 5, TOR_O[0] - 2, 6)) + list(range(TOR_O[-1] + 4, Y1 - 3, 6)):
    setze(X1, y, "_")
for y in range(Y0 + 6, Y1 - 4, 8):
    setze(X0, y, "_")              # auch nach Westen, zum Ruecken hin

# Hinter jedem Tor ein Halbbogen: Sandsaecke links und rechts, in der Mitte
# zwei Betonbloecke mit Abstand, dazu Bloecke an den Torpfosten.
def bogen_nord_sued(y_mauer, richtung):
    y1 = y_mauer + richtung * 5
    y2 = y_mauer + richtung * 4
    for x in (56, 57, 58):
        setze(x, y1 if x != 58 else y2, "s")
    for x in (66, 67, 68):
        setze(x, y1 if x != 66 else y2, "s")
    setze(61, y_mauer + richtung * 7, "w")
    setze(63, y_mauer + richtung * 7, "w")
    setze(59, y_mauer + richtung * 1, "w")
    setze(65, y_mauer + richtung * 1, "w")


bogen_nord_sued(Y0, 1)
bogen_nord_sued(Y1, -1)
for y in (40, 41, 42):
    setze(X1 - 5 if y != 42 else X1 - 4, y, "s")
for y in (50, 51, 52):
    setze(X1 - 5 if y != 50 else X1 - 4, y, "s")
setze(X1 - 7, 45, "w")
setze(X1 - 7, 47, "w")
setze(X1 - 1, 43, "w")
setze(X1 - 1, 49, "w")

# Der Kommandostand: ein Ring aus Sandsaecken mit vier Durchgaengen, die
# Ecken aus Beton.
for d in range(-4, 5):
    for (x, y) in ((KX + d, KY - 4), (KX + d, KY + 4), (KX - 4, KY + d), (KX + 4, KY + d)):
        if abs(d) > 1:
            setze(x, y, "w" if abs(d) == 4 else "s")
# Bunker aus HESCO in den vier Vierteln (harte Deckung) und Munitionslager.
for (x0, y0, x1, y1) in ((49, 33, 51, 34), (73, 33, 74, 35), (49, 58, 51, 59), (73, 57, 74, 59)):
    rechteck(x0, y0, x1, y1, "#")
for (x, y) in ((47, 31), (48, 31), (47, 32), (47, 61), (48, 61), (47, 60), (54, 38), (70, 54),
               (54, 54), (70, 38)):
    setze(x, y, "h")
for (x, y) in ((48, 32), (48, 60), (55, 38), (69, 54)):
    setze(x, y, "X")
# Ein paar Betonbloecke verstreut als Deckung auf dem Weg zum Stand.
for (x, y) in ((56, 42), (68, 50), (56, 50), (68, 42), (52, 46), (72, 46)):
    setze(x, y, "w")
# Der Platz fuer den Kommandostand und die Spawnstelle im Westen: frei.
rechteck(KX - 1, KY - 1, KX + 1, KY + 1, "_")
rechteck(48, 44, 52, 48, "_")

# ── Vor dem Lager ────────────────────────────────────────────────────────────
# Schikanen vor den Toren: Betonbloecke versetzt, man muss sich durchwinden.
for (x, y) in ((58, 23), (59, 23), (65, 21), (66, 21), (58, 69), (59, 69), (65, 71), (66, 71),
               (85, 42), (85, 43), (87, 49), (87, 50)):
    setze(x, y, "w")
# Panzerigel in Guerteln um das Lager, mit Luecken (Fahrzeuge muessen durch
# die Luecken, Fusstruppen finden dazwischen Deckung).
for i in range(0, 360, 7):
    w = math.radians(i)
    x = round(KX + math.cos(w) * 28)
    y = round(KY + math.sin(w) * 25)
    if (i // 7) % 4 == 3 or nah_lz(x, y, 1) or x < 38:
        continue
    if hole(x, y) in '."':
        setze(x, y, "b")
# Deckung zwischen Landezonen und Lager: Betonbloecke in Paaren.
for _ in range(26):
    x, y = RND.randrange(36, B - 10), RND.randrange(4, H - 4)
    if im_lager(x, y, 3) or nah_lz(x, y, 1):
        continue
    for dx in range(RND.choice((1, 2, 2, 3))):
        if hole(x + dx, y) in '."':
            setze(x + dx, y, "w")

# Die Landezonen: frei geraeumt, mit verbrannter Erde (Kies) in der Mitte
# und Felsbrocken am Rand.
for (lx, ly, _n) in LANDEZONEN:
    for y in range(ly - LZ_RADIUS, ly + LZ_RADIUS + 1):
        for x in range(lx - LZ_RADIUS, lx + LZ_RADIUS + 1):
            d = math.hypot(x - lx, y - ly)
            if d <= LZ_RADIUS:
                setze(x, y, ";" if d < 2.5 or (d < 4 and RND.random() < 0.3) else ".")
    for i in range(6):
        w = math.radians(i * 60 + RND.uniform(-15, 15))
        setze(round(lx + math.cos(w) * (LZ_RADIUS + 2)), round(ly + math.sin(w) * (LZ_RADIUS + 2)), "r")

# Die Wege (wie die weg-Zeilen im Kopf): von den Landezonen zu den Toren,
# vom Aufmarsch zu den Landezonen, durch die Tore zum Stand.
WEGE = [
    [(62, 9), (62, 18), (62, 28), (KX, KY)],
    [(101, 14), (88, 20), (70, 22), (62, 28)],
    [(101, 14), (96, 30), (90, 46)],
    [(108, 46), (90, 46), (80, 46), (KX, KY)],
    [(101, 78), (96, 62), (90, 46)],
    [(101, 78), (88, 72), (70, 70), (62, 64)],
    [(62, 83), (62, 74), (62, 64), (KX, KY)],
    [(121, 10), (110, 12), (101, 14)],
    [(121, 46), (108, 46)],
    [(121, 82), (110, 80), (101, 78)],
    [(50, 46), (KX, KY)],
]
for w in WEGE:
    for x, y in strecke(w):
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                z = hole(x + dx, y + dy)
                if im_lager(x + dx, y + dy):
                    if z in "kbrw":
                        setze(x + dx, y + dy, "_")
                elif z in '."kbr':
                    setze(x + dx, y + dy, ":")
                elif z == "%":
                    setze(x + dx, y + dy, "+")       # Furt
# Die Tore bleiben offen, auch wenn ein Weg daneben vorbeiging.
for x in TOR_N:
    for y in (Y0 - 1, Y0, Y0 + 1, Y1 - 1, Y1, Y1 + 1):
        if hole(x, y) not in "_:":
            setze(x, y, "_")
for y in TOR_O:
    for x in (X1 - 1, X1, X1 + 1):
        if hole(x, y) not in "_:":
            setze(x, y, "_")
# Aufmarschplaetze.
for (ax, ay, _n) in AUFMARSCH:
    rechteck(ax - 4, ay - 4, ax + 4, ay + 4, ":")

# Rand: Felsen.
for x in range(B):
    setze(x, 0, "r")
    setze(x, H - 1, "r")
for y in range(H):
    setze(0, y, "r")
    setze(B - 1, y, "r")

# Was vom Stand aus nicht zu erreichen ist, wird Wald - sonst laege dort
# ein Bodenfeld, zu dem kein Weg fuehrt.
FREI = set('."_:;+')
erreicht = {(KX, KY)}
offen = [(KX, KY)]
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
            g[y][x] = "k" if g[y][x] != "+" else "%"
for (lx, ly, n) in LANDEZONEN + AUFMARSCH:
    assert (lx, ly) in erreicht, n

KOPF = """# STELLUNG - ein Lager gegen Wellen (seit 0.34.173, neu seit 0.34.185).
# Erzeugt mit werkzeug_stellung.py (nicht von Hand aendern - neu erzeugen).
# %d x %d Kacheln, eine Ebene. Satz festung (FLUSSTAL mit Lager):
#   . Wiese  : Feldweg  ; Kies  " hohe Wiese  _ Betonplatten  # HESCO-Wall
#   r Granit  b Panzerigel  w Betonblock  s Sandsack  h Holzkiste  X Fass
#   k Baum  + seichtes Wasser  %% tiefes Wasser
# zone: der Bereich, den ROT haelt (Kacheln x0 y0 x1 y1).
# landezoneN: wo die Wellen landen (x y NAME) - angekuendigt und markiert.

name: STELLUNG
satz: festung
je_seite: 8
je_seite_bis: 16
fahrer: 4
basis1: 0 50 46 LAGER | trosswagen 1 0
""" % (B, H)
for i, (x, y, n) in enumerate(AUFMARSCH):
    KOPF += "basis%d: 1 %d %d %s |\n" % (i + 2, x, y, n)
KOPF += "punkt1: %d %d KOMMANDOSTAND\n" % (KX, KY)
KOPF += "zone: %d %d %d %d\n" % (X0, Y0, X1, Y1)
for i, (x, y, n) in enumerate(LANDEZONEN):
    KOPF += "landezone%d: %d %d %s\n" % (i + 1, x, y, n)
zeilen = [KOPF]
for i, w in enumerate(WEGE):
    zeilen.append("weg%d: %s\n" % (i + 1, " ".join("%d,%d" % p for p in w)))
zeilen.append("\n--- ebene 0 ---\n")
zeilen.extend("".join(r) + "\n" for r in g)
Path(__file__).with_name("karten").joinpath("stellung.txt").write_text("".join(zeilen), encoding="utf-8")
print("karten/stellung.txt geschrieben")
