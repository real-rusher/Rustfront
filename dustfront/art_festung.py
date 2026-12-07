"""
DUSTFRONT - Kachelsatz "festung" fuer STELLUNG (seit 0.34.185)
==============================================================

Gewuenscht: ein Verteidigungsmodus "wie im defense mode in Helldivers",
mit einem klaren Bereich, der gute Deckung bietet - und "bei neuen
Texturen den Fokus auf extrem hochwertige Designs".

Der Satz baut auf FLUSSTAL (Wiese, Feldweg, Granit) und malt die Stellung
selbst neu (K.KARTENSAETZE "festung"):

* Mauer  -> HESCO-Wall: Drahtkoerbe mit Geotextil, mit Erde gefuellt.
* Schrott -> Betonblock: Deckungsblock mit Fase, Hebeoesen, Abplatzern.
* Brocken -> Panzerigel: drei verschweisste Stahltraeger (Form "offen":
  der Renderer zeichnet nur das Bild, keinen Block darunter).
* Platten -> Betonboden: Fertigteilplatten mit Fugen, Kies im Beton,
  Oelflecken, Risse, Ausbesserungen.

Wie gemalt wird: Flaechen Pixel fuer Pixel aus zwei Rauschen (grob fuer
Flecken, fein fuer Korn) mit Licht von oben links; Formen (Traeger, Oesen)
vierfach gross gezeichnet und weich verkleinert, damit die Kanten nicht
treppen. Alles mit fester Saat - jedes Bild kommt immer gleich heraus.
"""

from __future__ import annotations

import math
import random

import pygame

from . import config as K
from .core import platzhalter

T = K.TILE


# ──────────────────────────────── Werkzeug

def _flaeche(w, h) -> pygame.Surface:
    return pygame.Surface((w, h), pygame.SRCALPHA)


def _hash(x: int, y: int, saat: int) -> float:
    """Ein fester Wert 0..1 je Pixel."""
    h = (x * 374761393 + y * 668265263 + saat * 2147483647) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((h ^ (h >> 16)) & 0xFFFF) / 65535.0


def _glatt(t: float) -> float:
    return t * t * (3.0 - 2.0 * t)


def _rauschen(x: float, y: float, gross: float, saat: int, kachel: int = 0) -> float:
    """Wertrauschen 0..1 mit Zellen der Groesse `gross`. Mit `kachel` (in
    Pixeln) wiederholt es sich nach so vielen Pixeln - eine Bodenkachel
    passt dann an jeder Seite an sich selbst."""
    gx, gy = x / gross, y / gross
    x0, y0 = int(math.floor(gx)), int(math.floor(gy))
    fx, fy = _glatt(gx - x0), _glatt(gy - y0)
    n = int(round(kachel / gross)) if kachel else 0

    def ecke(i, j):
        if n:
            i, j = i % n, j % n
        return _hash(i, j, saat)
    a = ecke(x0, y0) + (ecke(x0 + 1, y0) - ecke(x0, y0)) * fx
    b = ecke(x0, y0 + 1) + (ecke(x0 + 1, y0 + 1) - ecke(x0, y0 + 1)) * fx
    return a + (b - a) * fy


def _ton(farbe, um: float) -> tuple:
    return tuple(max(0, min(255, int(round(c + um)))) for c in farbe[:3])


def _mal(farbe, f: float) -> tuple:
    return tuple(max(0, min(255, int(round(c * f)))) for c in farbe[:3])


def _misch(a, b, t: float) -> tuple:
    t = max(0.0, min(1.0, t))
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))


def _fein(w: int, h: int, zeichner, faktor: int = 4) -> pygame.Surface:
    """`zeichner(s, f)` malt auf eine `faktor`-fach grosse Flaeche (f ist
    der Faktor); heraus kommt sie weich verkleinert - glatte Kanten."""
    gross = _flaeche(w * faktor, h * faktor)
    zeichner(gross, faktor)
    return pygame.transform.smoothscale(gross, (w, h))


def _reihe(name: str, zeichner, saaten) -> None:
    """Registriert name, name_2 ... mit je einer Saat."""
    for i, saat in enumerate(saaten):
        n = name if i == 0 else "%s_%d" % (name, i + 1)
        platzhalter(n)(lambda saat=saat: zeichner(saat))


def _reihe_oben(name: str, zeichner, saaten) -> None:
    """Registriert name_oben, name_2_oben ... mit je einer Saat und Nummer."""
    for i, saat in enumerate(saaten):
        n = name + "_oben" if i == 0 else "%s_%d_oben" % (name, i + 1)
        platzhalter(n)(lambda saat=saat, i=i: zeichner(saat, i))


# ──────────────────────────────── HESCO-Wall

_TEXTIL = (186, 170, 128)        # Geotextil, sandfarben
_ERDE = (112, 94, 66)            # Fuellung
_DRAHT = (96, 100, 98)           # verzinkter Stahl
_DRAHT_HELL = (184, 190, 186)


def _hesco_seite(saat) -> pygame.Surface:
    """Die HESCO-Wand von der Seite: Geotextil, das sich zwischen den
    Drahtstaeben nach aussen woelbt, Gitter in Rechtecken, Staub unten.
    Der Renderer nimmt daraus die mittlere Farbe der Seiten."""
    s = _flaeche(T, T)
    for y in range(T):
        for x in range(T):
            zelle_x = (x % 8) / 7.0
            woelb = math.sin(zelle_x * math.pi)              # Bauch zwischen den Staeben
            n = _rauschen(x, y, 6, saat, T) - 0.5
            f = 0.86 + 0.16 * woelb + 0.10 * n - 0.10 * (y / T) ** 2
            s.set_at((x, y), _mal(_TEXTIL, f))
    for x in range(0, T, 8):                                    # senkrechte Staebe
        pygame.draw.line(s, _DRAHT, (x, 0), (x, T - 1))
    for y in range(3, T, 8):                                    # waagrechte Draehte
        pygame.draw.line(s, _mal(_DRAHT, 1.1), (0, y), (T - 1, y))
    for x in range(0, T, 8):
        for y in range(3, T, 8):
            s.set_at((x, y), _DRAHT_HELL)
    r = random.Random(saat)
    for _ in range(5):                                          # Spritzer von Erde
        x, y = r.randrange(T), r.randrange(T // 2, T)
        s.set_at((x, y), _mal(_ERDE, 0.9))
    return s


def _hesco_oben(saat, nr) -> pygame.Surface:
    """Die HESCO-Wand von oben: zwei mal zwei Koerbe je Kachel. Jeder Korb
    hat einen Drahtrahmen mit Knoten, innen den Rand aus Geotextil, der sich
    ueber die Fuellung woelbt, und darin Erde mit Kieseln, mal Gras, mal
    eine Pfuetze. Die Draehte liegen auf den Kachelkanten, so laeuft das
    Gitter ueber eine ganze Mauer ohne Naht weiter."""
    s = _flaeche(T, T)
    zelle = 16
    r = random.Random(saat)
    for cy in range(2):
        for cx in range(2):
            ksaat = saat * 7 + cy * 2 + cx
            art = _hash(cx + nr * 3, cy, saat)
            for y in range(1, zelle):
                for x in range(1, zelle):
                    px, py = cx * zelle + x, cy * zelle + y
                    # Abstand zum Rand des Korbs (0 am Draht, 7 in der Mitte).
                    rand = min(x - 1, y - 1, zelle - 1 - x, zelle - 1 - y)
                    if rand <= 1:
                        # Geotextil: im Licht oben links hell, unten rechts im Schatten.
                        licht = 0.0
                        if x - 1 <= 1 or y - 1 <= 1:
                            licht += 0.10
                        if zelle - 1 - x <= 1 or zelle - 1 - y <= 1:
                            licht -= 0.12
                        n = _rauschen(px, py, 3, ksaat) - 0.5
                        farbe = _mal(_TEXTIL, 1.0 + licht + 0.10 * n - (0.06 if rand == 1 else 0.0))
                    else:
                        # Erde: in der Mitte leicht gewoelbt (heller), am Rand
                        # vom Textil verschattet - oben links mehr (Licht von dort).
                        mx, my = (x - zelle / 2) / (zelle / 2), (y - zelle / 2) / (zelle / 2)
                        woelb = 1.0 - 0.5 * (mx * mx + my * my)
                        schatten = 0.0
                        if rand == 2:
                            schatten = 0.18 if (x - 1 <= 2 or y - 1 <= 2) else 0.08
                        grob = _rauschen(px, py, 5, ksaat + 11) - 0.5
                        korn = _hash(px, py, ksaat) - 0.5
                        f = 0.82 + 0.22 * woelb + 0.22 * grob + 0.12 * korn - schatten
                        farbe = _mal(_ERDE, f)
                        if art < 0.22 and grob > 0.02 and rand >= 3:
                            # Gras, das in der Erde wuchs.
                            g = _misch((70, 96, 46), (104, 132, 62), _hash(px, py, ksaat + 5))
                            farbe = _misch(farbe, g, 0.55 + 0.9 * grob)
                        elif 0.22 <= art < 0.32 and woelb > 0.82 and grob < -0.05:
                            # Eine Pfuetze in der Mulde, mit hellem Glanz.
                            farbe = _misch(farbe, (58, 66, 70), 0.75)
                            if _hash(px, py, ksaat + 9) > 0.9:
                                farbe = (150, 162, 166)
                    s.set_at((px, py), farbe)
            # Kiesel und Steine in der Erde, mit Licht und Schatten.
            for _ in range(r.randrange(1, 4)):
                x = cx * zelle + r.randrange(4, zelle - 3)
                y = cy * zelle + r.randrange(4, zelle - 3)
                stein = r.choice(((150, 144, 130), (132, 126, 114), (164, 156, 140)))
                # Ein Kiesel aus zwei mal zwei Pixeln: oben links im Licht, der
                # Schatten faellt nach unten rechts auf die Erde.
                s.set_at((x + 2, y + 1), _mal(s.get_at((x + 2, y + 1)), 0.7))
                s.set_at((x + 1, y + 2), _mal(s.get_at((x + 1, y + 2)), 0.7))
                s.set_at((x + 2, y + 2), _mal(s.get_at((x + 2, y + 2)), 0.62))
                s.set_at((x + 1, y), _mal(stein, 0.86))
                s.set_at((x, y + 1), _mal(stein, 0.86))
                s.set_at((x + 1, y + 1), _mal(stein, 0.72))
                s.set_at((x, y), _ton(stein, 26))
    # Der Drahtrahmen auf den Kanten (x und y = 0, 16) mit Knoten alle 4 px
    # und den Spiralverbindern an den Ecken der Koerbe.
    for i in range(T):
        for k in (0, zelle):
            for (x, y) in ((k, i), (i, k)):
                knoten = (i % 4) == 0
                s.set_at((x, y), _DRAHT_HELL if knoten else _DRAHT)
    for k in (0, zelle):
        for i in range(T):
            if i % 4 == 2:
                # Der Draht wirft einen Schatten auf das Textil daneben.
                for (x, y) in ((k + 1, i), (i, k + 1)):
                    s.set_at((x, y), _mal(s.get_at((x, y)), 0.78))
    for (x, y) in ((0, 0), (zelle, 0), (0, zelle), (zelle, zelle)):
        pygame.draw.rect(s, (70, 74, 72), (x - 1, y - 1, 3, 3))
        s.set_at((x, y), (214, 220, 216))
    return s


_reihe("hesco", _hesco_seite, (3101, 3103, 3107))
_reihe_oben("hesco", _hesco_oben, (3111, 3113, 3117))


# ──────────────────────────────── Betonblock (Deckung)

_BETON = (150, 148, 140)
_BLOCK = 28                       # Groesse der Oberseite (K.STEHEN betonblock rahmen)


def _beton_pixel(px, py, saat, grund=_BETON) -> tuple:
    """Ein Pixel Beton: Wolken, Korn und Zuschlag (Kiesel im Beton)."""
    grob = _rauschen(px, py, 7, saat) - 0.5
    mittel = _rauschen(px, py, 2.5, saat + 3) - 0.5
    korn = _hash(px, py, saat) - 0.5
    f = 1.0 + 0.10 * grob + 0.05 * mittel + 0.06 * korn
    farbe = _mal(grund, f)
    z = _hash(px, py, saat + 7)
    if z > 0.965:
        farbe = _ton(farbe, 22)
    elif z < 0.03:
        farbe = _ton(farbe, -26)
    return farbe


def _betonblock_seite(saat) -> pygame.Surface:
    s = _flaeche(T, T)
    for y in range(T):
        for x in range(T):
            s.set_at((x, y), _mal(_beton_pixel(x, y, saat), 0.92 - 0.12 * (y / T)))
    return s


def _betonblock_oben(saat, nr) -> pygame.Surface:
    """Ein Deckungsblock aus Beton von oben: umlaufende Fase (oben und links
    im Licht, unten und rechts im Schatten), die Deckflaeche mit Zuschlag,
    zwei eingelassene Hebeoesen aus rostigem Stahl, abgeplatzte Kanten.
    Drei Fassungen: neu mit Warnstreifen, verwittert mit Moos und Riss,
    verrusst nach einem Treffer."""
    b = _BLOCK
    s = _flaeche(b, b)
    fase = 3
    r = random.Random(saat)
    for y in range(b):
        for x in range(b):
            farbe = _beton_pixel(x, y, saat)
            # Die Fase: je Seite ein Licht, an den Ecken das staerkere.
            links, oben_, rechts, unten = x, y, b - 1 - x, b - 1 - y
            rand = min(links, oben_, rechts, unten)
            if rand < fase:
                seite = min(((links, 0.20), (oben_, 0.26), (rechts, -0.24), (unten, -0.34)))
                f = 1.0 + seite[1] * (1.0 - 0.25 * rand)
                farbe = _mal(farbe, f)
                if rand == 0:
                    farbe = _mal(farbe, 0.86)            # die Aussenkante
            else:
                # Die Deckflaeche: zur Mitte hin minimal heller (Wasser laeuft ab,
                # der Rand bleibt schmutziger).
                mitte = 1.0 - ((x - b / 2) ** 2 + (y - b / 2) ** 2) / (b * b / 2.0)
                farbe = _mal(farbe, 0.95 + 0.07 * mitte)
            if nr == 1:
                # Verwittert: gruenliche Flecken am Rand, dunkle Laufspuren.
                m = _rauschen(x, y, 4, saat + 21)
                if m > 0.62 and rand < 7:
                    farbe = _misch(farbe, (84, 104, 58), (m - 0.62) * 2.4)
            elif nr == 2:
                # Verrusst: ein Brandfleck von unten rechts her.
                d = math.hypot(x - b * 0.78, y - b * 0.74) / b
                russ = max(0.0, 0.62 - d) * 1.5 * (0.7 + 0.6 * _rauschen(x, y, 3, saat + 4))
                farbe = _mal(farbe, 1.0 - min(0.65, russ))
            s.set_at((x, y), farbe)
    # Kante zur Deckflaeche: eine helle Linie oben links, eine dunkle unten rechts.
    for i in range(fase, b - fase):
        s.set_at((i, fase), _ton(s.get_at((i, fase)), 14))
        s.set_at((fase, i), _ton(s.get_at((fase, i)), 10))
        s.set_at((i, b - 1 - fase), _ton(s.get_at((i, b - 1 - fase)), -18))
        s.set_at((b - 1 - fase, i), _ton(s.get_at((b - 1 - fase, i)), -14))
    # Abplatzer an den Kanten: der Zuschlag liegt frei.
    for _ in range(r.randrange(3, 6)):
        seite = r.randrange(4)
        t = r.randrange(4, b - 6)
        x, y = ((t, 0), (b - 3, t), (t, b - 3), (0, t))[seite]
        for dx in range(r.randrange(2, 4)):
            for dy in range(2):
                q = (min(b - 1, x + (dx if seite % 2 == 0 else dy)),
                     min(b - 1, y + (dy if seite % 2 == 0 else dx)))
                s.set_at(q, _mal(_beton_pixel(q[0], q[1], saat + 40, (124, 118, 108)), 0.95))
    # Warnstreifen quer ueber die Fassung 1 (neu).
    if nr == 0:
        for y in range(fase + 2, fase + 6):
            for x in range(fase + 1, b - fase - 1):
                gelb = ((x + y) // 3) % 2 == 0
                alt = _hash(x, y, saat + 77)
                farbe = (196, 160, 52) if gelb else (40, 38, 34)
                if alt < 0.18:
                    continue                                 # abgenutzt, Beton schaut durch
                s.set_at((x, y), _misch(s.get_at((x, y)), farbe, 0.78))
    # Ein Riss mit hellem Rand (Fassung 2: verwittert).
    if nr == 1:
        x, y = b * 0.3, b * 0.2
        for _ in range(14):
            nx, ny = x + r.uniform(-0.6, 1.4), y + r.uniform(0.6, 1.4)
            s.set_at((int(x), int(y)), (82, 80, 74))
            if int(x) + 1 < b:
                s.set_at((int(x) + 1, int(y)), _ton(s.get_at((int(x) + 1, int(y))), 18))
            x, y = min(b - 4, nx), min(b - 4, ny)

    # Zwei Hebeoesen: eine Mulde im Beton, darin ein Buegel aus Stahl.
    def oesen(g, f):
        for ox in (0.3, 0.7):
            mx, my = ox * b * f, 0.58 * b * f
            mulde = pygame.Rect(0, 0, int(6 * f), int(5 * f))
            mulde.center = (int(mx), int(my))
            pygame.draw.ellipse(g, (60, 58, 54, 220), mulde)
            pygame.draw.ellipse(g, (96, 94, 88, 255), mulde.inflate(-f, -f))
            pygame.draw.ellipse(g, (178, 176, 168, 160), mulde.inflate(2, 2), max(1, f // 2))
            buegel = pygame.Rect(0, 0, int(4 * f), int(3.4 * f))
            buegel.center = (int(mx), int(my - 0.3 * f))
            pygame.draw.arc(g, (60, 34, 22, 255), buegel.move(int(0.4 * f), int(0.4 * f)), 0, math.pi, int(f))
            pygame.draw.arc(g, (156, 92, 52, 255), buegel, 0, math.pi, int(f))
            pygame.draw.arc(g, (214, 150, 96, 255), buegel.inflate(-f, -f), 0.6, 2.2, max(1, f // 2))
    s.blit(_fein(b, b, oesen), (0, 0))
    return s


_reihe("betonblock", _betonblock_seite, (3201, 3203, 3207))
_reihe_oben("betonblock", _betonblock_oben, (3211, 3213, 3217))


# ──────────────────────────────── Panzerigel

_IGEL = 26                        # Groesse (K.STEHEN panzerigel rahmen)
_ROST = (92, 70, 56)


def _panzerigel_seite(saat) -> pygame.Surface:
    s = _flaeche(T, T)
    for y in range(T):
        for x in range(T):
            n = _rauschen(x, y, 4, saat) - 0.5
            s.set_at((x, y), _mal(_ROST, 0.8 + 0.3 * n))
    return s


def _panzerigel_oben(saat, nr) -> pygame.Surface:
    """Ein Panzerigel von oben: drei Doppel-T-Traeger, ueber Kreuz
    verschweisst. Jeder Traeger mit Obergurt (hell, Licht oben links), Steg
    im Schatten und Kanten; Rost in Flecken, blanke Stellen, wo Ketten
    daruebergeschrammt sind. Darunter sein eigener weicher Schatten nach
    unten rechts - die Kachel zeichnet nur das Bild (Form "offen")."""
    b = _IGEL
    drehung = (0.0, 17.0, -23.0)[nr % 3]
    # Drei Traeger, von unten nach oben gezeichnet; der oberste ist am
    # hellsten (naeher am Licht), die Enden ragen unterschiedlich weit.
    traeger = [(drehung + 90.0, 0.84, 0.82), (drehung + 30.0, 0.92, 0.92), (drehung - 30.0, 1.0, 1.0)]
    r = random.Random(saat)

    def malen(g, f):
        m = b * f / 2.0
        breite = 2.9 * f
        # Schatten aller Traeger zuerst.
        for winkel, laenge, _l in traeger:
            v = pygame.Vector2(1, 0).rotate(winkel) * (b * 0.46 * laenge * f)
            q = pygame.Vector2(v.y, -v.x).normalize() * breite * 0.75
            sx, sy = 2.2 * f, 2.8 * f
            pts = [(m - v.x + q.x + sx, m - v.y + q.y + sy), (m + v.x + q.x + sx, m + v.y + q.y + sy),
                   (m + v.x - q.x + sx, m + v.y - q.y + sy), (m - v.x - q.x + sx, m - v.y - q.y + sy)]
            pygame.draw.polygon(g, (0, 0, 0, 92), pts)
        for winkel, laenge, licht in traeger:
            v = pygame.Vector2(1, 0).rotate(winkel) * (b * 0.46 * laenge * f)
            quer = pygame.Vector2(v.y, -v.x).normalize()

            def band(a, z, farbe):
                pts = [(m - v.x + quer.x * a, m - v.y + quer.y * a), (m + v.x + quer.x * a, m + v.y + quer.y * a),
                       (m + v.x + quer.x * z, m + v.y + quer.y * z), (m - v.x + quer.x * z, m - v.y + quer.y * z)]
                pygame.draw.polygon(g, farbe, pts)
            # Ob die Lichtseite oben links liegt: dann ist "a" die helle Kante.
            hell_oben = (quer.x + quer.y) < 0
            k = 1 if hell_oben else -1
            band(-breite * 0.75, breite * 0.75, _mal((34, 24, 18), 1.0) + (255,))      # Umriss
            band(-breite * 0.62, breite * 0.62, _mal(_ROST, 0.78 * licht) + (255,))    # Untergurt/Steg
            band(k * breite * 0.62, k * breite * 0.05, _mal((128, 104, 86), licht) + (255,))   # Obergurt hell
            band(k * breite * 0.62, k * breite * 0.42, _mal((178, 160, 140), licht) + (255,))  # Lichtkante
            band(-k * breite * 0.05, -k * breite * 0.18, _mal((44, 30, 22), 1.0) + (255,))    # Steg im Schatten
            # Rost- und Kratzstellen auf dem Gurt.
            for _ in range(5):
                t = r.uniform(-0.85, 0.85)
                p = pygame.Vector2(m, m) + v * t + quer * (k * breite * r.uniform(0.1, 0.5))
                farbe = r.choice(((126, 52, 30, 255), (172, 158, 140, 255), (88, 46, 30, 255)))
                pygame.draw.circle(g, farbe, (int(p.x), int(p.y)), max(1, int(f * 0.6)))
            # Die Enden: schraeg abgebrannt, eine dunkle Schnittflaeche quer.
            for ende in (-1, 1):
                p = pygame.Vector2(m, m) + v * ende
                innen = p - v.normalize() * ende * 1.6 * f
                pts = [(p.x + quer.x * breite * 0.75, p.y + quer.y * breite * 0.75),
                       (p.x - quer.x * breite * 0.75, p.y - quer.y * breite * 0.75),
                       (innen.x - quer.x * breite * 0.75, innen.y - quer.y * breite * 0.75),
                       (innen.x + quer.x * breite * 0.75, innen.y + quer.y * breite * 0.75)]
                pygame.draw.polygon(g, (52, 40, 34, 255), pts)
        # Die Schweissnaht in der Mitte: ein Knoten mit Raupe.
        pygame.draw.circle(g, (40, 30, 24, 255), (int(m), int(m)), int(breite * 0.95))
        pygame.draw.circle(g, (118, 96, 80, 255), (int(m), int(m)), int(breite * 0.78))
        for i in range(10):
            w = i * 36.0
            p = pygame.Vector2(m, m) + pygame.Vector2(breite * 0.6, 0).rotate(w)
            pygame.draw.circle(g, (160, 140, 120, 255), (int(p.x), int(p.y)), max(1, int(f * 0.45)))
        pygame.draw.circle(g, (190, 170, 150, 255), (int(m - f * 0.6), int(m - f * 0.6)), int(f * 0.6))
    return _fein(b, b, malen)


_reihe("panzerigel", _panzerigel_seite, (3301, 3303, 3307))
_reihe_oben("panzerigel", _panzerigel_oben, (3311, 3313, 3317))


# ──────────────────────────────── Betonboden

_BODEN = (128, 126, 118)


def _betonboden(saat, nr) -> pygame.Surface:
    """Ein Feld aus Fertigteilplatten: die Fuge laeuft oben und links an der
    Kachel (so wird es ueber viele Kacheln ein sauberes Raster), mit dunkler
    Rinne und heller Kante. Darauf Beton mit Wolken und Kieseln, Reifenspuren
    in einer Richtung, und je Fassung etwas Eigenes: ein Oelfleck, ein Riss,
    eine ausgebesserte Stelle. Die Wolken wiederholen sich nach einer Kachel,
    darum gibt es an den Raendern keine Kante im Muster."""
    s = _flaeche(T, T)
    r = random.Random(saat)
    for y in range(T):
        for x in range(T):
            grob = _rauschen(x, y, 8, saat, T) - 0.5
            mittel = _rauschen(x, y, 4, saat + 1, T) - 0.5
            korn = _hash(x, y, saat) - 0.5
            f = 1.0 + 0.07 * grob + 0.04 * mittel + 0.05 * korn
            # Reifenspuren: zwei weiche Baender, quer zur Fuge.
            spur = math.exp(-((x - 9) ** 2) / 6.0) + math.exp(-((x - 23) ** 2) / 6.0)
            f -= 0.035 * spur * (0.6 + _rauschen(x, y, 3, saat + 5, T))
            farbe = _mal(_BODEN, f)
            z = _hash(x, y, saat + 2)
            if z > 0.975:
                farbe = _ton(farbe, 20)
            elif z < 0.02:
                farbe = _ton(farbe, -20)
            s.set_at((x, y), farbe)
    if nr == 1:
        # Ein Oelfleck: dunkel, am Rand ausgefranst, innen ein matter Glanz.
        mx, my = r.uniform(11, 21), r.uniform(11, 21)
        for y in range(T):
            for x in range(T):
                d = math.hypot((x - mx) / 1.35, y - my) / 7.0
                d += (_rauschen(x, y, 5, saat + 9) - 0.5) * 0.45
                if d < 1.0:
                    s.set_at((x, y), _misch(s.get_at((x, y)), (40, 38, 36), 0.55 * (1.0 - d ** 2)))
                    if 0.35 < d < 0.45 and _hash(x, y, saat + 4) > 0.55:
                        s.set_at((x, y), _ton(s.get_at((x, y)), 16))
    elif nr == 2:
        # Ein Riss, der sich teilt, mit einer hellen Abbruchkante daneben.
        x, y = r.uniform(5, 10), r.uniform(4, 8)
        ast = None
        for i in range(26):
            px, py = int(x), int(y)
            if 1 <= px < T - 1 and 1 <= py < T - 1:
                s.set_at((px, py), (72, 70, 64))
                s.set_at((px + 1, py), _ton(s.get_at((px + 1, py)), 14))
            if i == 10:
                ast = (x, y)
            x += r.uniform(0.2, 1.1)
            y += r.uniform(0.4, 1.0)
        if ast is not None:
            x, y = ast
            for _ in range(8):
                x -= r.uniform(0.3, 1.0)
                y += r.uniform(0.4, 1.0)
                if 1 <= int(x) < T - 1 and 1 <= int(y) < T - 1:
                    s.set_at((int(x), int(y)), (84, 82, 76))
    elif nr == 3:
        # Eine ausgebesserte Stelle: dunklerer, frischer Beton mit Rand.
        rx, ry = r.randrange(6, 12), r.randrange(6, 12)
        rb, rh = r.randrange(9, 14), r.randrange(7, 12)
        for y in range(ry, ry + rh):
            for x in range(rx, rx + rb):
                farbe = _mal(_beton_pixel(x, y, saat + 50, (112, 112, 108)), 1.0)
                if y == ry or x == rx:
                    farbe = _ton(farbe, -16)
                elif y == ry + rh - 1 or x == rx + rb - 1:
                    farbe = _ton(farbe, 12)
                s.set_at((x, y), farbe)
    # Die Fuge oben und links: eine dunkle Rinne, rechts und unten davon
    # eine helle Kante der naechsten Platte, darin etwas Sand und Gras.
    for i in range(T):
        s.set_at((i, 0), (70, 68, 62))
        s.set_at((0, i), (70, 68, 62))
        s.set_at((i, 1), _ton(s.get_at((i, 1)), 12))
        s.set_at((1, i), _ton(s.get_at((1, i)), 10))
        if _hash(i, 0, saat + 30) > 0.84:
            s.set_at((i, 0), (98, 116, 62))                    # Gras in der Fuge
        if _hash(0, i, saat + 31) > 0.86:
            s.set_at((0, i), (150, 132, 98))                   # Sand in der Fuge
    return s


# Je Kachel eine Fassung (K.KARTENSAETZE festung): meist schlichte Platten
# (vier Saaten), seltener ein Oelfleck, ein Riss, eine Ausbesserung - sonst
# saehe das Lager aus wie ein Muster aus lauter Flecken.
for _i, (_saat, _nr) in enumerate(((3401, 0), (3403, 1), (3407, 2), (3409, 3),
                                   (3411, 0), (3413, 0), (3417, 0))):
    platzhalter("betonboden" if _i == 0 else "betonboden_%d" % (_i + 1))(
        lambda saat=_saat, nr=_nr: _betonboden(saat, nr))
