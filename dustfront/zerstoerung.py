"""
DUSTFRONT - Zerstoerbare Karte (seit 0.34.170)
==============================================

Gewuenscht: Baeume, Kisten, Faesser, Sandsaecke und Mauern sollen kaputt
gehen koennen - "entweder gar nicht oder sofort", ohne Lebens-System (die
Idee dafuer steht in docs/ZERSTOERUNG.md). Was kaputt geht, verschwindet
ganz: es bleibt Boden, kein Stumpf. Seine Truemmer (Stuecke aus dem
Kachelbild, seit 0.34.172) fallen und fliegen ein kurzes Stueck dorthin, wohin
die Kraft ging - in Fahrtrichtung, in Flugrichtung
der Granate, von der Explosion weg -, je staerker, desto enger, weiter und
mehr. Mauersplitter schaden und stossen, alle anderen stossen nur.

Was womit kaputt geht, steht in K.ZERSTOERUNG:

* **Baum/Kaktus** - jede Explosion in der Naehe; schwere Fahrzeuge fahren
  ihn um (Panzer und Mechs auch im Anlauf, die anderen ab einem Tempo;
  Buggy, Krad und Tragschrauber nicht).
* **Holzkiste** - kleine Explosionen; Panzer und Mechs zermalmen sie; Feuer,
  das eine Weile an ihr bleibt, steckt sie in Brand (`brand_schritt`).
* **Fass/Metallkiste** - erst groessere Explosionen (Rakete, Kanone, C4 ...);
  Kugeln prallen manchmal mit Klang ab (entities.Geschoss).
* **Sandsack** - Explosionen (geschoben wird er seit 0.34.172 nicht mehr).
* **Mauer** - nur schwere Sprengung: Kanone (ein Stein), Bombe, Werfer und
  C4 - C4 an der Mauer reisst ein grosses Loch, zum Breachen.
* **Fels, Beton, Brocken/Truemmer, Wrack** - nie.

Nur wer die Welt rechnet, zerstoert (`Welt.zerstoerung_an`). Jede Aenderung
geht ueber Welt.kachel_aendern: dort werden Wegenetz und Fahrwegenetz an der
Stelle nachgefuehrt (die Bots laufen und fahren gleich durch das Loch), das
Kartenbild nachgemalt und die Aenderung fuer die Gaeste gemerkt. Den Splitter-
effekt sieht der Gast ueber die Explosionsart "bruch".
"""

from __future__ import annotations

import math

import pygame

from . import config as K

_MAT_NR = {"baum": 0, "holz": 1, "fass": 2, "sandsack": 3, "mauer": 4}
MATERIALIEN = tuple(_MAT_NR)


def material(kachel: int):
    """Wie diese Kachel bricht - oder None, wenn sie nie kaputt geht."""
    return K.ZERSTOERUNG["material"].get(kachel)


def _mitte(tx: int, ty: int) -> pygame.Vector2:
    return pygame.Vector2((tx + 0.5) * K.TILE, (ty + 0.5) * K.TILE)


def _abstand_zur_kachel(pos, tx: int, ty: int) -> float:
    """Von `pos` bis zum naechsten Punkt der Kachel (0 darin)."""
    T = K.TILE
    nx = max(tx * T, min(pos.x, (tx + 1) * T))
    ny = max(ty * T, min(pos.y, (ty + 1) * T))
    return math.hypot(pos.x - nx, pos.y - ny)


def kodieren(mat: str, kraft: float, richtung: float) -> float:
    """Fuer die Explosionsart "bruch": Material, Kraft (0..99), Richtung."""
    k = max(0, min(99, int(round(kraft * 99))))
    return float(_MAT_NR[mat] * 100000 + k * 1000 + int(round(richtung)) % 360)


def dekodieren(code: float) -> tuple:
    c = int(round(code))
    nr = max(0, min(len(MATERIALIEN) - 1, c // 100000))
    return MATERIALIEN[nr], ((c // 1000) % 100) / 99.0, float(c % 1000 % 360)


# ──────────────────────────────── Zerstoeren

def zerstoeren(welt, ebene: int, tx: int, ty: int, richtung: float, kraft: float,
               von=None) -> bool:
    """Diese Kachel geht kaputt: weg (Boden), Splitter in einem Kegel um
    `richtung` (Grad) mit `kraft` (0 bis 1). Gibt zurueck, ob etwas brach."""
    if not getattr(welt, "zerstoerung_an", True):
        return False
    e = welt.ebene(ebene)
    mat = material(e.kachel(tx, ty))
    if mat is None:
        return False
    if not welt.kachel_aendern(ebene, tx, ty, K.BODEN):
        return False
    kraft = max(0.05, min(1.0, float(kraft)))
    mitte = _mitte(tx, ty)
    welt.explosion(mitte, ebene, kodieren(mat, kraft, richtung), "bruch", von)
    _splitter_wirken(welt, mitte, ebene, mat, richtung, kraft, von)
    return True


def _splitter_wirken(welt, mitte, ebene: int, mat: str, richtung: float, kraft: float,
                     von) -> None:
    """Was in den Kegel geraet, wird gestossen - von Mauersplittern auch
    getroffen (ein wenig)."""
    s = K.ZERSTOERUNG["splitter"]
    weite = s["weite"][0] + (s["weite"][1] - s["weite"][0]) * kraft
    kegel = s["kegel_weit"] + (s["kegel_eng"] - s["kegel_weit"]) * kraft
    stoss = s["stoss"][0] + (s["stoss"][1] - s["stoss"][0]) * kraft
    from .entities import schaden_an
    for w in list(welt.nahe(mitte, weite + 20.0, ebene)):
        if not getattr(w, "lebt", False) or getattr(w, "fraktion", "") == "geschoss":
            continue
        if getattr(w, "ist_fahrzeug", False) or getattr(w, "am_boden", False):
            continue
        ab = w.pos - mitte
        d = ab.length()
        if d > weite + getattr(w, "radius", 8.0) or d < 0.5:
            continue
        winkel = math.degrees(math.atan2(ab.y, ab.x))
        if abs((winkel - richtung + 180.0) % 360.0 - 180.0) > kegel:
            continue
        anteil = 1.0 - min(1.0, d / max(1.0, weite))
        schub = ab.normalize() * stoss * anteil
        if mat == "mauer":
            menge = (s["mauer_schaden"][0] + (s["mauer_schaden"][1] - s["mauer_schaden"][0]) * kraft) * anteil
            schaden_an(w, menge, schub, von, "spreng", mitte)
        elif hasattr(w, "tempo"):
            w.tempo += schub


def explosion(welt, pos, ebene: int, ursache: str, von=None, richtung=None) -> int:
    """Was eine Explosion zerstoert (K.ZERSTOERUNG explosion[ursache]): jede
    Kachel, deren naechster Punkt naeher liegt als der Radius ihres Materials.
    `richtung` (Grad): wohin das Geschoss flog - die Splitter fliegen halb in
    diese Richtung, halb von der Mitte weg. Gibt die Zahl zurueck."""
    if not getattr(welt, "zerstoerung_an", True):
        return 0
    radien = K.ZERSTOERUNG["explosion"].get(ursache)
    if not radien:
        return 0
    kraft0 = K.ZERSTOERUNG["kraft"].get(ursache, 0.5)
    pos = pygame.Vector2(pos)
    e = welt.ebene(ebene)
    weit = max(radien.values())
    T = K.TILE
    x0, x1 = int((pos.x - weit) // T), int((pos.x + weit) // T)
    y0, y1 = int((pos.y - weit) // T), int((pos.y + weit) // T)
    flug = pygame.Vector2(1, 0).rotate(richtung) if richtung is not None else None
    zahl = 0
    for ty in range(y0, y1 + 1):
        for tx in range(x0, x1 + 1):
            mat = material(e.kachel(tx, ty))
            if mat is None:
                continue
            r = radien.get(mat, 0.0)
            if r <= 0.0:
                continue
            d = _abstand_zur_kachel(pos, tx, ty)
            if d > r:
                continue
            weg = _mitte(tx, ty) - pos
            if weg.length_squared() < 1.0:
                weg = flug if flug is not None else pygame.Vector2(1, 0)
            weg = weg.normalize()
            if flug is not None:
                weg = weg + flug
                if weg.length_squared() < 1e-6:
                    weg = flug
                weg = weg.normalize()
            kraft = kraft0 * (1.0 - 0.5 * min(1.0, d / r))
            if zerstoeren(welt, ebene, tx, ty, math.degrees(math.atan2(weg.y, weg.x)), kraft, von):
                zahl += 1
    return zahl


# ──────────────────────────────── Fahrzeuge

def fahrzeug_kontakt(fz, dt: float) -> None:
    """Ein schwerer Wagen faehrt an Baum oder Holzkiste (vor dem
    Fahrschritt, damit er nicht erst daran haengen bleibt): Baeume faellt er
    ab seinem Tempo, Holzkisten zermalmen Panzer und Mechs. Sandsaecke
    halten ihn auf - geschoben werden sie seit 0.34.172 nicht mehr
    (gemeldet: "sieht nicht gut aus, kannst du komplett rausnehmen")."""
    welt = fz.welt
    if welt is None or not getattr(welt, "zerstoerung_an", True) or fz.kaputt:
        return
    Z = K.ZERSTOERUNG["fahrzeug"]
    ab = Z["baum_ab"].get(fz.art)
    if ab is None or getattr(fz, "luft", False) or getattr(fz, "flug", 0.0) > 0.0:
        return
    vorn = fz.vorn
    vx = fz.geschw.dot(vorn)
    gas = float(getattr(fz, "gas", 0.0) or 0.0)
    if abs(vx) < 1.0 and abs(gas) < 0.2:
        return
    richtung_sgn = 1.0 if (vx > 0.5 or (abs(vx) <= 0.5 and gas > 0)) else -1.0
    fahrt = vorn * richtung_sgn
    tempo = abs(vx)
    hoechst = max(1.0, float(fz.werte.get("hoechst", 60.0)))
    # Wer schwer genug ist, drueckt auch aus dem Stand (Panzer, Mechs).
    druck = tempo if ab > 0.0 else max(tempo, abs(gas) * hoechst * 0.5)
    vor = fz.pos + fahrt * (Z["voraus"] + tempo * dt)
    e = welt.ebene(fz.ebene)
    radius = float(getattr(fz, "huelle_radius", 0.0) or fz.werte.get("halb", 20.0) * 1.6)
    T = K.TILE
    x0, x1 = int((vor.x - radius) // T), int((vor.x + radius) // T)
    y0, y1 = int((vor.y - radius) // T), int((vor.y + radius) // T)
    winkel = math.degrees(math.atan2(fahrt.y, fahrt.x))
    for ty in range(y0, y1 + 1):
        for tx in range(x0, x1 + 1):
            kachel = e.kachel(tx, ty)
            mat = material(kachel)
            if mat not in ("baum", "holz"):
                continue
            mitte = _mitte(tx, ty)
            form, rx, ry, rb, rh = welt.huelle(kachel)
            r = rb / 2.0 if form == "rund" else min(rb, rh) / 2.0
            if not _beruehrt(fz, vor, mitte, r):
                continue
            # Nur, was vor ihm liegt (nicht, woran er seitlich vorbeischrammt).
            hin = mitte - fz.pos
            if hin.length_squared() > 1.0 and hin.normalize().dot(fahrt) < 0.2:
                continue
            kraft = min(1.0, 0.25 + druck / hoechst)
            if mat == "baum" and druck >= ab:
                zerstoeren(welt, fz.ebene, tx, ty, winkel, kraft, fz.fahrer)
            elif mat == "holz" and fz.art in Z["holz"]:
                zerstoeren(welt, fz.ebene, tx, ty, winkel, kraft, fz.fahrer)


def _beruehrt(fz, vor, mitte, r: float) -> bool:
    """Liegt die Kachel (Kreis um `mitte`) am Wagen, wenn er bei `vor` stuende?"""
    try:
        return fz.beruehrt(mitte, r, vor)
    except TypeError:
        alt = pygame.Vector2(fz.pos)
        fz.pos.update(vor)
        try:
            return fz.beruehrt(mitte, r)
        finally:
            fz.pos.update(alt)


# ──────────────────────────────── Feuer an Holzkisten

def waermen(welt, pos, ebene: int, dt: float, radius: float = 0.0,
            ohne_gestruepp: bool = False) -> None:
    """Feuer ist an dieser Stelle (eine Brandflaeche, der Flammenstrahl):
    Holzkisten darin werden warm. `brand_schritt` kuehlt sie wieder ab."""
    if not getattr(welt, "zerstoerung_an", True):
        return
    e = welt.ebene(ebene)
    T = K.TILE
    r = max(1.0, radius)
    for ty in range(int((pos.y - r) // T), int((pos.y + r) // T) + 1):
        for tx in range(int((pos.x - r) // T), int((pos.x + r) // T) + 1):
            kachel = e.kachel(tx, ty)
            if not brennbar(kachel) or (ohne_gestruepp and kachel == K.GESTRUEPP):
                continue
            if _abstand_zur_kachel(pygame.Vector2(pos), tx, ty) > r:
                continue
            eintrag = welt.brennt.setdefault((ebene, tx, ty), [0.0, -1.0, welt.zeit])
            eintrag[0] += dt
            eintrag[2] = welt.zeit


def brennbar(kachel: int) -> bool:
    """Faengt diese Kachel Feuer? Holzkisten, seit 0.34.220 auch Kakteen und
    Gestruepp (K.ZERSTOERUNG brand andere)."""
    return kachel == K.HOLZKISTE or kachel in K.ZERSTOERUNG["brand"]["andere"]


def _brand_werte(kachel: int) -> tuple:
    """(zuenden, brenndauer) fuer diese Kachel."""
    b = K.ZERSTOERUNG["brand"]
    eigen = b["andere"].get(kachel, {})
    return eigen.get("zuenden", b["zuenden"]), eigen.get("brenndauer", b["brenndauer"])


def brand_schritt(welt, dt: float) -> None:
    """Warme Kisten kuehlen ab; heiss genug faengt eine Feuer (eine
    Brandflaeche auf ihr), und nach der Brenndauer ist sie weg."""
    if not welt.brennt or not getattr(welt, "zerstoerung_an", True):
        return
    b = K.ZERSTOERUNG["brand"]
    from .entities import Brandflaeche
    for schluessel, eintrag in list(welt.brennt.items()):
        ebene, tx, ty = schluessel
        kachel = welt.ebene(ebene).kachel(tx, ty)
        if not brennbar(kachel):
            welt.brennt.pop(schluessel, None)
            continue
        zuenden, brenndauer = _brand_werte(kachel)
        if eintrag[1] < 0.0:
            if welt.zeit - eintrag[2] > dt * 1.5:
                eintrag[0] -= b["abkuehlen"] * dt
                if eintrag[0] <= 0.0:
                    welt.brennt.pop(schluessel, None)
                    continue
            if eintrag[0] >= zuenden:
                eintrag[1] = welt.zeit
                flaeche = Brandflaeche(_mitte(tx, ty), ebene, radius=b["radius"],
                                       dauer=brenndauer + 1.0)
                flaeche.kachelbrand = True
                welt.feuer.append(flaeche)
        elif welt.zeit - eintrag[1] >= brenndauer:
            welt.brennt.pop(schluessel, None)
            if material(kachel) is not None:
                zerstoeren(welt, ebene, tx, ty, -90.0, 0.25)
            else:
                welt.kachel_aendern(ebene, tx, ty, K.BODEN)   # Gestruepp brennt ab


# ──────────────────────────────── Scheinschaden (nur Splitter)

def anschlag(welt, pos, ebene: int, richtung: float, schaden: float) -> None:
    """Eine Kugel schlaegt in eine Holzkiste oder Mauer ein, die sie nicht
    zerstoeren kann: Splitter, Staub - als graebe man sich hinein. Je mehr
    Schaden, desto mehr. Fliegt beim Gast genauso (die Kugeln rechnet er mit)."""
    e = welt.ebene(ebene)
    kachel = e.kachel(int(pos.x // K.TILE), int(pos.y // K.TILE))
    mat = material(kachel)
    if mat not in ("holz", "mauer", "sandsack", "baum"):
        return
    from . import effekte
    effekte.anschlag(welt, pos, ebene, mat, richtung, schaden)
