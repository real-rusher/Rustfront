"""
DUSTFRONT - Das Aussehen der Hoellenkapsel, von oben (seit 0.34.182)
===================================================================

Gemeldet zum ersten Entwurf des Absprungs: "Macht das Design komplett neu, viel
hochwertiger. Es muss ja auch zum restlichen Stil passen ... von oben schauen."
Vorher stand die fallende Kapsel wie eine Rakete von der Seite im Bild, und die
gelandete hatte eine Seitenwand, die es bei keinem anderen Ding im Spiel gibt.

Jetzt ist alles Draufsicht wie die Fahrzeuge: dunkle Umrisslinie, Stahl in
gedeckten Toenen, Licht von oben links, Fugen, Nieten, Russ und Kratzer.

* `rumpf(d, team, licht, winkel)`: die geschlossene Kapsel mit `d` Pixeln
  Durchmesser - aussen ein verbrannter Panzerring mit Nieten und vier
  Steuerflossen, innen vier Klappen mit dem Streifen der Seite und einem
  Warnband, in der Mitte die Luke mit dem Leitlicht. Gezeichnet in der Groesse,
  in der sie erscheint (nicht vergroessert): auch hoch oben, wo sie gross ist,
  bleiben die Pixel so fein wie alles andere.
* `ring(d, team)`: was nach dem Aufsprengen stehen bleibt - der Panzerring mit
  den Scharnieren, innen Gitterboden, rote Innenlampen.
* `klappe(d, team, k)`: eine der vier Klappen, genau aus dem Rumpf geschnitten.
* `fall(...)`: die fallende Kapsel. Von oben gesehen kommt sie auf einen zu:
  oben gross und unscharf vom Hitzeschein, am Boden so gross wie gelandet.
  Unter ihr gluehen Hitzeschild und Rand (sie faellt mit dem Schild voran),
  hinter ihr steht eine Rauchspur in der Luft (die Spur ihrer letzten Orte -
  lenkt man, biegt sie sich). Auf dem Boden: der Schatten, der dunkler und
  schaerfer wird, ein Lichtschein, der waechst, und die Zielmarke.
* `marke(...)`: die Zielmarke am Boden - vier Winkel, die sich zusammenziehen,
  der Kreis, in dem sie trifft, zuletzt rot.

Alle Bilder werden gemerkt (je Groesse, Seite, Licht, Winkel in Stufen).
"""

from __future__ import annotations

import math
import random

import pygame

from . import config as K

# Stahl wie die Fahrzeuge (gedeckt, nicht blau), Russ, Hitzeanlauf.
STAHL = (92, 96, 90)
STAHL_HELL = (128, 132, 122)
STAHL_LICHT = (164, 166, 152)
STAHL_DUNKEL = (60, 63, 61)
STAHL_TIEF = (40, 42, 42)
KANTE = (22, 22, 24)
RUSS = (36, 31, 28)
ANLAUF = (104, 82, 76)           # Stahl nach dem Wiedereintritt: braun-violett angelaufen
WARN = (214, 172, 58)
WARN_DUNKEL = (40, 34, 24)
INNEN = (46, 48, 50)
INNEN_GITTER = (30, 31, 33)
LAMPE = (210, 70, 50)
GLUT = ((255, 250, 228), (255, 216, 130), (250, 150, 56), (206, 82, 34), (120, 40, 20))

_MERK: dict = {}
_WINKEL_STUFE = 6.0              # Grad je gemerktem Winkel


def _merk(schluessel, bauen):
    s = _MERK.get(schluessel)
    if s is None:
        if len(_MERK) > 900:
            _MERK.clear()
        s = _MERK[schluessel] = bauen()
    return s


def _misch(a, b, t: float) -> tuple:
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def _hell(farbe, f: float) -> tuple:
    return tuple(max(0, min(255, int(c * f))) for c in farbe)


def teamfarbe(team: int) -> tuple:
    if 0 <= team < len(K.TEAMS["kombi"]):
        return tuple(K.TEAMS["kombi"][team]["hud"])
    return (190, 186, 170)


def _seite(team: int) -> tuple:
    """Die Farbe der Seite auf dem Blech: gedeckt wie aufgemalt, nicht leuchtend."""
    return _misch(teamfarbe(team), (96, 94, 86), 0.32)


def _achteck(mx: float, my: float, r: float, dreh: float = 22.5) -> list:
    return [(mx + r * math.cos(math.radians(dreh + 45 * i)),
             my + r * math.sin(math.radians(dreh + 45 * i))) for i in range(8)]


def _licht(winkel_grad: float) -> float:
    """Wie hell eine Flaeche ist, die in diese Richtung zeigt (Licht von oben links)."""
    return math.cos(math.radians(winkel_grad - 225.0))


def _drehen(bild: pygame.Surface, grad: float) -> pygame.Surface:
    if abs(grad % 360.0) < 0.01:
        return bild
    from .core import drehen_mittig
    return drehen_mittig(bild, -grad)


def _stufe(winkel: float) -> float:
    return (round(float(winkel) / _WINKEL_STUFE) * _WINKEL_STUFE) % 360.0


# ══════════════════════════════════════════════════════════════════
# Der Rumpf
# ══════════════════════════════════════════════════════════════════

def _flossen(f, mx: float, my: float, r: float) -> None:
    """Vier Steuerflossen schraeg nach aussen, mit Duese an der Spitze."""
    for k in range(4):
        w = math.radians(45 + 90 * k)
        cw, sw = math.cos(w), math.sin(w)
        qx, qy = -sw, cw
        innen, aussen = r * 0.74, r * 1.16
        bi, ba = r * 0.21, r * 0.11
        pk = [(mx + cw * innen + qx * bi, my + sw * innen + qy * bi),
              (mx + cw * aussen + qx * ba, my + sw * aussen + qy * ba),
              (mx + cw * aussen - qx * ba, my + sw * aussen - qy * ba),
              (mx + cw * innen - qx * bi, my + sw * innen - qy * bi)]
        hell = 0.78 + 0.25 * _licht(45 + 90 * k)
        pygame.draw.polygon(f, _hell(STAHL_DUNKEL, hell), pk)
        # Eine Rippe in der Mitte, die Duese am Ende.
        pygame.draw.line(f, _hell(STAHL_DUNKEL, hell * 1.25),
                         (mx + cw * innen, my + sw * innen), (mx + cw * aussen * 0.97, my + sw * aussen * 0.97), 1)
        pygame.draw.polygon(f, KANTE, pk, 1)
        d = (int(round(mx + cw * aussen)), int(round(my + sw * aussen)))
        pygame.draw.circle(f, RUSS, d, max(1, int(r * 0.07)))


def _polar(x: float, y: float, mx: float, my: float, r: float):
    """(Anteil am Achteck-Radius, Winkel in Grad) eines Punkts: 1 = am Rand."""
    dx, dy = x - mx, y - my
    w = math.degrees(math.atan2(dy, dx))
    grenze = r * math.cos(math.radians(22.5)) / math.cos(math.radians(((w - 22.5) % 45) - 22.5))
    return math.sqrt(dx * dx + dy * dy) / max(0.001, grenze), w % 360.0


def _rumpf_roh(d: int, team: int, licht: bool) -> pygame.Surface:
    """Die geschlossene Kapsel, ungedreht, Durchmesser `d` (ohne Flossen).

    Pixel fuer Pixel schattiert: der Panzerring aussen faellt nach aussen ab
    (Licht von oben links), die Klappen woelben sich zur Mitte hin leicht auf.
    Darauf: Warnring, Fugen, Streifen der Seite, Nieten, Luke, Russ."""
    r = d / 2.0
    n = int(d * 1.34) + 4
    n += n % 2 + 1
    f = pygame.Surface((n, n), pygame.SRCALPHA)
    mx = my = n / 2.0
    rnd = random.Random(d * 7 + 3)
    _flossen(f, mx, my, r)
    seite = _seite(team)
    ring0, warn0, warn1 = 0.82, 0.74, 0.81
    for y in range(n):
        for x in range(n):
            rho, w = _polar(x + 0.5, y + 0.5, mx, my, r)
            if rho > 1.0:
                continue
            licht_w = _licht(w)
            if rho >= ring0:
                # Der Panzerring: je Achteckflaeche eine Platte, nach aussen
                # abfallend, angelaufen.
                flaeche = 22.5 + 45 * int(((w - 22.5) % 360) // 45) + 22.5
                hell = 0.74 + 0.3 * _licht(flaeche) * (0.6 + 0.4 * (rho - ring0) / (1 - ring0))
                farbe = _hell(_misch(STAHL, ANLAUF, 0.35 + 0.4 * (rho - ring0) / (1 - ring0)), hell)
            elif rho >= warn0:
                # Der Warnring: gelb und schwarz im Wechsel, schraeg.
                streifen = int((w / 360.0) * d * 2.2 + rho * 6) % 4 < 2
                farbe = _hell(WARN if streifen else WARN_DUNKEL, 0.9 + 0.12 * licht_w)
            elif rho >= 0.27:
                # Die Klappen: leicht gewoelbt.
                hell = 0.9 + 0.2 * licht_w * (0.3 + 0.7 * rho)
                farbe = _hell(STAHL, hell)
                # Der Streifen der Seite: ein schmales Band je Klappe.
                ww = w % 90.0
                if 0.6 <= rho <= 0.68 and 14.0 <= ww <= 76.0:
                    farbe = _hell(seite, 0.92 + 0.14 * licht_w)
            else:
                farbe = STAHL_DUNKEL
            rausch = rnd.randint(-5, 5)
            f.set_at((x, y), tuple(max(0, min(255, c + rausch)) for c in farbe))
    # Kanten der Bereiche.
    pygame.draw.polygon(f, KANTE, _achteck(mx, my, r * ring0), 1)
    pygame.draw.polygon(f, _hell(STAHL_DUNKEL, 0.9), _achteck(mx, my, r * warn0), 1)
    # Die Fugen der Klappen: dunkel, daneben eine helle Fase.
    for k in range(4):
        w = math.radians(90 * k)
        a = (mx + r * 0.27 * math.cos(w), my + r * 0.27 * math.sin(w))
        b = (mx + r * warn0 * math.cos(w), my + r * warn0 * math.sin(w))
        ver = (-math.sin(w), math.cos(w))
        pygame.draw.line(f, STAHL_LICHT, (a[0] + ver[0], a[1] + ver[1]), (b[0] + ver[0], b[1] + ver[1]), 1)
        pygame.draw.line(f, KANTE, a, b, 1)
    # Plattenfugen im Ring an den Ecken des Achtecks.
    for e in _achteck(mx, my, 1.0):
        ex, ey = e[0] - mx, e[1] - my
        pygame.draw.line(f, STAHL_TIEF, (mx + ex * r * ring0, my + ey * r * ring0), (mx + ex * r, my + ey * r), 1)
    # Nieten auf dem Ring (hell, mit Schatten unten rechts).
    for i in range(8):
        for t in (-0.28, 0.28):
            w = math.radians(45 * i + 45 + t * 45)
            rr = r * (ring0 + 1.0) / 2.0
            p = (int(round(mx + rr * math.cos(w))), int(round(my + rr * math.sin(w))))
            f.set_at((p[0] + 1, p[1] + 1), STAHL_TIEF)
            f.set_at(p, STAHL_LICHT)
    # Luftschlitze und Griffe auf den Klappen.
    if d >= 28:
        for k in range(4):
            ww = math.radians(90 * k + 45)
            cw, sw = math.cos(ww), math.sin(ww)
            for s_ in range(3):
                rr = r * (0.38 + 0.065 * s_)
                p = (mx + rr * cw, my + rr * sw)
                q = r * 0.09
                pygame.draw.line(f, STAHL_TIEF, (p[0] - sw * q, p[1] + cw * q), (p[0] + sw * q, p[1] - cw * q), 1)
    # Russ und Kratzer, mehr nach aussen hin (da war die Hitze).
    for _ in range(int(d * d * 0.06)):
        w = rnd.uniform(0, math.tau)
        rr = r * math.sqrt(rnd.uniform(0.08, 0.97))
        x, y = int(mx + rr * math.cos(w)), int(my + rr * math.sin(w))
        alt = f.get_at((x, y))
        if alt[3] == 0:
            continue
        if rnd.random() < 0.3 + 0.55 * rr / r:
            f.set_at((x, y), _misch(alt[:3], RUSS, 0.35 + 0.3 * rr / r))
        else:
            f.set_at((x, y), _misch(alt[:3], STAHL_LICHT, 0.3))
    # Die Luke: ein Ring mit vier Bolzen, das Leitlicht in der Mitte.
    rl = max(3, int(round(r * 0.27)))
    c = (int(mx), int(my))
    pygame.draw.circle(f, STAHL_DUNKEL, c, rl)
    pygame.draw.circle(f, _hell(STAHL, 1.05), c, max(2, rl - 2))
    pygame.draw.circle(f, KANTE, c, rl, 1)
    if rl >= 5:
        pygame.draw.circle(f, STAHL_TIEF, c, max(2, rl - 2), 1)
    for k in range(4):
        w = math.radians(45 + 90 * k)
        f.set_at((int(round(mx + (rl - 1.5) * math.cos(w))), int(round(my + (rl - 1.5) * math.sin(w)))), STAHL_LICHT)
    rb = max(1, int(round(r * 0.11)))
    if licht:
        pygame.draw.circle(f, _misch(teamfarbe(team), (255, 255, 255), 0.5), c, rb)
        f.set_at((c[0] - (1 if rb > 1 else 0), c[1] - (1 if rb > 1 else 0)), (255, 255, 250))
    else:
        pygame.draw.circle(f, _hell(teamfarbe(team), 0.45), c, rb)
    # Licht oben links auf der Aussenkante, dann der Umriss.
    aussen = _achteck(mx, my, r)
    for i in (4, 5, 6):
        pygame.draw.line(f, STAHL_LICHT, aussen[i], aussen[(i + 1) % 8], 1)
    pygame.draw.polygon(f, KANTE, aussen, 1)
    return f


def rumpf(d: int, team: int, licht: bool, winkel: float = 0.0) -> pygame.Surface:
    d = max(14, int(d))
    w = _stufe(winkel)
    roh = _merk(("rumpf", d, team, licht, 0.0), lambda: _rumpf_roh(d, team, licht))
    if w == 0.0:
        return roh
    return _merk(("rumpf", d, team, licht, w), lambda: _drehen(roh, w))


# ══════════════════════════════════════════════════════════════════
# Offen und Klappen
# ══════════════════════════════════════════════════════════════════

def _ring_roh(d: int, team: int) -> pygame.Surface:
    r = d / 2.0
    n = int(d * 1.34) + 4
    n += n % 2 + 1
    f = pygame.Surface((n, n), pygame.SRCALPHA)
    mx = my = n / 2.0
    rnd = random.Random(d * 11 + 5)
    _flossen(f, mx, my, r)
    aussen = _achteck(mx, my, r)
    for i in range(8):
        a, b = aussen[i], aussen[(i + 1) % 8]
        hell = 0.8 + 0.24 * _licht(45 * i + 45)
        pygame.draw.polygon(f, _hell(_misch(STAHL, ANLAUF, 0.5), hell), [(mx, my), a, b])
    innen = _achteck(mx, my, r * 0.78)
    pygame.draw.polygon(f, INNEN, innen)
    # Gitterboden: Rillen, in der Mitte die Halterung (Sitz bzw. Waffenhalter).
    ri = r * 0.78
    for j in range(-int(ri), int(ri) + 1, 3):
        for x0 in range(-int(ri), int(ri) + 1):
            p = (mx + x0, my + j)
            if _innen(p, mx, my, ri - 1.0):
                f.set_at((int(p[0]), int(p[1])), INNEN_GITTER)
    pygame.draw.rect(f, STAHL_DUNKEL, (int(mx - r * 0.18), int(my - r * 0.3), max(2, int(r * 0.36)), max(3, int(r * 0.6))), 1)
    # Der Schatten des Rings innen (Licht von oben links: innen oben links dunkel).
    for i in (4, 5, 6):
        a, b = innen[i], innen[(i + 1) % 8]
        pygame.draw.line(f, STAHL_TIEF, a, b, 2)
    # Rote Lampen innen.
    for k in range(4):
        w = math.radians(90 * k)
        p = (int(round(mx + r * 0.66 * math.cos(w))), int(round(my + r * 0.66 * math.sin(w))))
        f.set_at(p, LAMPE)
    # Scharniere, wo die Klappen sassen (Seitenfarbe).
    for k in range(4):
        w = math.radians(45 + 90 * k)
        p = (mx + r * 0.84 * math.cos(w), my + r * 0.84 * math.sin(w))
        g = max(2, int(r * 0.16))
        pygame.draw.rect(f, STAHL_DUNKEL, (int(p[0]) - g // 2 - 1, int(p[1]) - g // 2 - 1, g + 2, g + 2))
        pygame.draw.rect(f, _seite(team), (int(p[0]) - g // 2, int(p[1]) - g // 2, g, g))
        pygame.draw.rect(f, KANTE, (int(p[0]) - g // 2 - 1, int(p[1]) - g // 2 - 1, g + 2, g + 2), 1)
    for i in range(16):
        w = math.radians(11.25 + 22.5 * i)
        p = (int(round(mx + r * 0.9 * math.cos(w))), int(round(my + r * 0.9 * math.sin(w))))
        f.set_at(p, STAHL_LICHT)
    for _ in range(int(d * d * 0.05)):
        w = rnd.uniform(0, math.tau)
        rr = r * rnd.uniform(0.8, 0.98)
        x, y = int(mx + rr * math.cos(w)), int(my + rr * math.sin(w))
        if f.get_at((x, y))[3]:
            f.set_at((x, y), _misch(f.get_at((x, y))[:3], RUSS, 0.6))
    pygame.draw.polygon(f, KANTE, innen, 1)
    for i in (4, 5, 6):
        pygame.draw.line(f, STAHL_LICHT, aussen[i], aussen[(i + 1) % 8], 1)
    pygame.draw.polygon(f, KANTE, aussen, 1)
    return f


def _innen(p, mx: float, my: float, r: float) -> bool:
    """Liegt p im Achteck mit Eckradius r?"""
    dx, dy = p[0] - mx, p[1] - my
    w = math.degrees(math.atan2(dy, dx))
    grenze = r * math.cos(math.radians(22.5)) / math.cos(math.radians(((w - 22.5) % 45) - 22.5))
    return dx * dx + dy * dy <= grenze * grenze


def ring(d: int, team: int, winkel: float = 0.0) -> pygame.Surface:
    d = max(14, int(d))
    w = _stufe(winkel)
    roh = _merk(("ring", d, team, 0.0), lambda: _ring_roh(d, team))
    if w == 0.0:
        return roh
    return _merk(("ring", d, team, w), lambda: _drehen(roh, w))


def _klappe_roh(d: int, team: int, k: int) -> pygame.Surface:
    """Klappe `k` (Viertel um 45 + 90 k Grad), aus dem Rumpf geschnitten,
    um ihre Mitte."""
    voll = rumpf(d, team, False, 0.0)
    n = voll.get_width()
    mx = my = n / 2.0
    r = d / 2.0
    w0 = 90 * k
    pk = []
    for j in range(0, 91, 15):
        ww = math.radians(w0 + j)
        rr = r * 0.80 * math.cos(math.radians(22.5)) / math.cos(math.radians(((w0 + j - 22.5) % 45) - 22.5))
        pk.append((mx + rr * math.cos(ww), my + rr * math.sin(ww)))
    for j in range(90, -1, -15):
        ww = math.radians(w0 + j)
        pk.append((mx + r * 0.27 * math.cos(ww), my + r * 0.27 * math.sin(ww)))
    x0 = int(min(p[0] for p in pk)) - 1
    y0 = int(min(p[1] for p in pk)) - 1
    x1 = int(max(p[0] for p in pk)) + 2
    y1 = int(max(p[1] for p in pk)) + 2
    maske = pygame.Surface((x1 - x0, y1 - y0), pygame.SRCALPHA)
    pygame.draw.polygon(maske, (255, 255, 255, 255), [(px - x0, py - y0) for px, py in pk])
    teil = pygame.Surface((x1 - x0, y1 - y0), pygame.SRCALPHA)
    teil.blit(voll, (-x0, -y0))
    teil.blit(maske, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
    pygame.draw.polygon(teil, KANTE, [(px - x0, py - y0) for px, py in pk], 1)
    # Um die Mitte der Klappe (der Winkel dreht dann um sie).
    cx = sum(p[0] for p in pk) / len(pk) - x0
    cy = sum(p[1] for p in pk) / len(pk) - y0
    m = int(max(cx, teil.get_width() - cx, cy, teil.get_height() - cy)) + 1
    raus = pygame.Surface((m * 2 + 1, m * 2 + 1), pygame.SRCALPHA)
    raus.blit(teil, (int(m - cx), int(m - cy)))
    return raus


def klappe(d: int, team: int, k: int, winkel: float = 0.0, kipp: float = 1.0) -> pygame.Surface:
    """Klappe `k`, um `winkel` weitergedreht, beim Ueberschlagen um `kipp`
    gestaucht (0..1, in Stufen)."""
    d = max(14, int(d))
    k = int(k) % 4
    w = _stufe(winkel)
    kp = max(0.15, round(float(kipp) * 6.0) / 6.0)
    roh = _merk(("klappe", d, team, k), lambda: _klappe_roh(d, team, k))

    def bauen():
        s = roh
        if kp < 0.99:
            s = pygame.transform.scale(s, (s.get_width(), max(2, int(s.get_height() * kp))))
            dunkel = int(70 * (1.0 - kp))
            s.fill((dunkel, dunkel, dunkel), special_flags=pygame.BLEND_RGB_SUB)
        return _drehen(s, w)
    return _merk(("klappe", d, team, k, w, kp), bauen)


# ══════════════════════════════════════════════════════════════════
# Der Fall
# ══════════════════════════════════════════════════════════════════

def groesse_im_fall(laenge: int, anteil: float) -> int:
    """So gross erscheint sie bei diesem Anteil der Hoehe (1 = ganz oben):
    nah an der Kamera gross, am Boden wie gelandet. Gerade Zahlen, damit
    sie von Bild zu Bild nicht um einen halben Pixel springt."""
    a = max(0.0, min(1.0, float(anteil)))
    d = laenge * (1.0 + K.ABSPRUNG["perspektive"] * a ** 1.15)
    return int(d / 2) * 2


def _schein(radius: int, farbe, deck: int) -> pygame.Surface:
    """Ein weicher Lichtfleck (zum Addieren), aus Pixelringen."""
    radius = max(2, int(radius))
    deck = max(0, min(255, int(deck) // 8 * 8))

    def bauen():
        s = pygame.Surface((radius * 2 + 2, radius * 2 + 2), pygame.SRCALPHA)
        for i in range(radius, 0, -max(1, radius // 7)):
            t = i / float(radius)
            a = int(deck * (1.0 - t) ** 1.6)
            pygame.draw.circle(s, tuple(int(c * a / 255) for c in farbe), (radius + 1, radius + 1), i)
        return s
    return _merk(("schein", radius, farbe, deck), bauen)


def _schatten(radius: int, deck: int) -> pygame.Surface:
    radius = max(2, int(radius))
    deck = max(0, min(255, int(deck) // 6 * 6))

    def bauen():
        s = pygame.Surface((radius * 2 + 2, radius * 2 + 2), pygame.SRCALPHA)
        for i in range(radius, 0, -1):
            t = i / float(radius)
            pygame.draw.circle(s, (10, 8, 6, int(deck * min(1.0, (1.0 - t) * 2.2))), (radius + 1, radius + 1), i)
        return s
    return _merk(("schatten", radius, deck), bauen)


def marke(ziel, boden, anteil: float, team: int, zeit: float, eigen: bool, treffer: float) -> None:
    """Die Zielmarke am Boden: vier Winkel im Quadrat, die sich mit dem Fall
    zusammenziehen und langsam drehen; der Kreis, in dem die Kapsel trifft
    (gestrichelt, zuletzt rot pulsierend); ein Punkt in der Mitte."""
    bx, by = float(boden[0]), float(boden[1])
    a = max(0.0, min(1.0, anteil))
    farbe = _misch(teamfarbe(team), (255, 255, 255), 0.2)
    deck = 230 if eigen else 150
    rr = treffer * 0.95 + 20.0 * a           # halbe Diagonale des Quadrats bis zur Ecke / 1,41
    dreh = zeit * 25.0
    lang = rr * 0.42
    gr = int(rr * 1.5 + 16)
    s = pygame.Surface((gr * 2, gr * 2), pygame.SRCALPHA)
    m = gr
    ecken = []
    for k in range(4):
        w = math.radians(dreh + 45 + 90 * k)
        ecken.append((m + math.cos(w) * rr * 1.414, m + math.sin(w) * rr * 1.414))
    for k in range(4):
        e = ecken[k]
        schenkel = []
        for nb in (ecken[(k + 1) % 4], ecken[(k - 1) % 4]):
            dx, dy = nb[0] - e[0], nb[1] - e[1]
            ln = math.hypot(dx, dy) or 1.0
            schenkel.append((e[0] + dx / ln * lang, e[1] + dy / ln * lang))
        for dx, dy, fb, dk in ((1, 1, (12, 10, 8), deck // 2), (0, 0, farbe, deck)):
            pygame.draw.lines(s, fb + (dk,), False, [(schenkel[0][0] + dx, schenkel[0][1] + dy), (e[0] + dx, e[1] + dy),
                                                     (schenkel[1][0] + dx, schenkel[1][1] + dy)], 2)
    rot = a < 0.3
    puls = 0.5 + 0.5 * math.sin(zeit * (18.0 if rot else 5.0))
    kreis = (230, 66, 46) if rot else WARN
    kd = int(((150 + 100 * puls) if rot else (80 + 50 * puls)) * (1.0 if eigen else 0.7))
    for i in range(20):
        w0 = math.radians(zeit * -20.0 + i * 18.0)
        w1 = w0 + math.radians(10.0)
        pygame.draw.line(s, kreis + (kd,), (m + treffer * math.cos(w0), m + treffer * math.sin(w0)),
                         (m + treffer * math.cos(w1), m + treffer * math.sin(w1)), 1)
    pygame.draw.rect(s, (12, 10, 8, deck // 2), (m - 1, m - 1, 3, 3))
    pygame.draw.rect(s, farbe + (deck,), (m - 1, m - 1, 2, 2))
    ziel.blit(s, (int(bx - m), int(by - m)))


def _feuerrand(ziel, px: float, py: float, d: int, hitze: float, zeit: float) -> None:
    """Der Rand des Hitzeschilds, der unter der Kapsel hervorschlaegt: ein
    unruhiger Saum aus Glutpixeln rund um sie, innen weiss, aussen rot."""
    r = d / 2.0
    n = int(d * 1.7) + 4
    s = pygame.Surface((n, n))
    m = n / 2.0
    rnd = random.Random(int(zeit * 30))
    teile = int(d * 3.2)
    for i in range(teile):
        w = math.tau * i / teile + rnd.uniform(-0.04, 0.04)
        grenze = r * math.cos(math.radians(22.5)) / math.cos(math.radians(((math.degrees(w) - 22.5) % 45) - 22.5))
        welle = math.sin(w * 5.0 + zeit * 17.0) * 0.5 + math.sin(w * 11.0 - zeit * 29.0) * 0.5
        weit = grenze + (1.5 + r * 0.22 * (0.6 + 0.4 * welle)) * (0.6 + 0.6 * hitze) * rnd.uniform(0.4, 1.0)
        for j, t in enumerate((0.0, 0.45, 0.8)):
            rr = grenze + (weit - grenze) * t
            farbe = GLUT[min(4, j + (1 if rnd.random() < 0.4 else 0))]
            g = 2 if (j == 0 and d > 50) else 1
            k = hitze * (1.0 - 0.25 * j)
            s.fill(tuple(int(c * k) for c in farbe), (int(m + math.cos(w) * rr), int(m + math.sin(w) * rr), g, g))
    ziel.blit(s, (int(px - m), int(py - m)), special_flags=pygame.BLEND_RGB_ADD)


def fall(ziel, boden, anteil: float, laenge: int, team: int, winkel: float, zeit: float,
         spur=(), eigen: bool = False, marke_an: bool = True) -> None:
    """Die fallende Kapsel ueber `boden` (Bildpunkt ihrer Stelle am Boden).
    `anteil`: 1 = ganz oben, 0 = am Boden. `spur`: [(Bildpunkt am Boden,
    Anteil, Alter in s)] ihrer letzten Orte fuer die Rauchspur."""
    from . import effekte as fx
    a = max(0.0, min(1.0, float(anteil)))
    bx, by = float(boden[0]), float(boden[1])
    hub = K.ABSPRUNG["bild_hoch"]
    # Am Boden: Schatten (dunkler und schaerfer, je naeher), der Lichtschein
    # der Glut, die Zielmarke.
    nah = 1.0 - a
    sr = int(laenge * (0.45 + 0.5 * a))
    sch = _schatten(sr, 40 + 120 * nah ** 1.5)
    ziel.blit(sch, (int(bx - sch.get_width() / 2 + 2), int(by - sch.get_height() / 2 + 3)))
    if nah > 0.25:
        g = _schein(int(laenge * (0.7 + 0.9 * nah)), GLUT[2], int(150 * (nah - 0.25) / 0.75))
        ziel.blit(g, (int(bx - g.get_width() / 2), int(by - g.get_height() / 2)), special_flags=pygame.BLEND_RGB_ADD)
    if marke_an:
        marke(ziel, (bx, by), a, team, zeit, eigen, K.ABSPRUNG["treffer_weite"])
    # Die Rauchspur in der Luft: aeltere Orte hoeher, groesser, blasser;
    # die juengsten gluehen noch.
    for (p, an, alter) in spur:
        if alter > 1.4:
            continue
        px, py = float(p[0]), float(p[1]) - hub * an
        dgr = groesse_im_fall(laenge, an)
        rad = int(dgr * (0.28 + 0.35 * min(1.0, alter / 0.7)))
        deck = int(210 * (1.0 - alter / 1.4) ** 1.4)
        if deck <= 10 or rad < 2:
            continue
        rauch = fx.ballen(rad, "grau", int(px * 3 + py) % 4)
        rauch.set_alpha(deck)
        ziel.blit(rauch, (int(px - rauch.get_width() / 2), int(py - rauch.get_height() / 2)))
        rauch.set_alpha(None)
        if alter < 0.22:
            fl = fx.flamme(max(2, int(rad * 0.7)), int(px + py) % 4)
            ziel.blit(fl, (int(px - fl.get_width() / 2), int(py - fl.get_height() / 2)),
                      special_flags=pygame.BLEND_RGB_ADD)
    # Die Kapsel: gross, solange sie hoch ist, mit der Glut des Hitzeschilds
    # rundherum (sie faellt mit dem Schild voran, er strahlt unter ihr hervor).
    d = groesse_im_fall(laenge, a)
    px, py = bx, by - hub * a
    flacker = 0.75 + 0.25 * math.sin(zeit * 53.0 + laenge) * math.sin(zeit * 31.0)
    hitze = (0.55 + 0.45 * nah) * flacker
    for (rf, farbe, dk) in ((0.95, GLUT[3], 120), (0.78, GLUT[2], 170), (0.64, GLUT[1], 200)):
        g = _schein(int(d * rf), farbe, int(dk * hitze))
        ziel.blit(g, (int(px - g.get_width() / 2), int(py - g.get_height() / 2)), special_flags=pygame.BLEND_RGB_ADD)
    _feuerrand(ziel, px, py, d, hitze, zeit)
    licht = int(zeit * (4.0 + 10.0 * nah)) % 2 == 0
    s = rumpf(d, team, licht, winkel + zeit * K.ABSPRUNG["drall"] * (0.3 + 0.7 * a))
    ziel.blit(s, (int(round(px - s.get_width() / 2)), int(round(py - s.get_height() / 2))))
    # Der Rand gluehend (aufaddiert), am Ende fast weiss.
    rand = _schein(int(d * 0.56), GLUT[1], int(90 * hitze * nah))
    ziel.blit(rand, (int(px - rand.get_width() / 2), int(py - rand.get_height() / 2)), special_flags=pygame.BLEND_RGB_ADD)
    if licht:
        lp = _schein(max(3, int(d * 0.16)), teamfarbe(team), 160)
        ziel.blit(lp, (int(px - lp.get_width() / 2), int(py - lp.get_height() / 2)), special_flags=pygame.BLEND_RGB_ADD)
