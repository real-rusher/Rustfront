"""
DUSTFRONT - Das Kartenbild (seit 0.34.100)
=========================================

Gewuenscht: "deutlich hoehere Resolution fuer die Minimap, generell was
schoener und lesbarer machen." Bis 0.34.99 war der Grundriss eine Flaeche
mit einem Pixel je Kachel, die dann ohne Glaettung verkleinert wurde - auf
STAUBTAL (300 Kacheln breit) fiel dabei jede zweite Kachel heraus, und die
Karte flimmerte zu Rauschen.

Hier entsteht der Grundriss einer Ebene einmal **gross** (mehrere Pixel je
Kachel, K.KARTENBILD), mit

* Boden je nach Art (Sand, Piste, Kies, Gestruepp, Pflaster, Dielen) und
  einem leisen Rauschen je Kachel, damit Flaechen nicht tot wirken,
* hohen Mauern und Fels hell, mit Lichtkante oben links und Schatten unten
  rechts auf dem Boden - so liest man sofort, wo es nicht weitergeht,
* niedriger Deckung (Sandsack, Kiste, Brocken ...) als kleineres Quadrat,
* Treppen, Luken und Aufzuegen tuerkis.

Wer es kleiner braucht (runde Karte, Nachschubkarte), holt es mit
`in_groesse` - weich verkleinert und je Groesse gemerkt.
"""

from __future__ import annotations

import pygame

from . import config as K

B = K.KARTENBILD

_TREPPEN = (K.TREPPE_HOCH, K.TREPPE_RUNTER, K.LUKE, K.AUFZUG_HOCH, K.AUFZUG_RUNTER)

# Je Kachelart, welche Farbe aus K.KARTENBILD der Boden hat.
_BODEN_SCHLUESSEL = {
    K.BODEN: "sand",
    K.PISTE: "piste",
    K.KIES: "kies",
    K.GESTRUEPP: "gestruepp",
    K.PFLASTER: "pflaster",
    K.DIELEN: "dielen",
    K.GITTER: "gitter",
    K.WASSER_SEICHT: "seicht",
    K.WASSER_TIEF: "wasser",
    K.BRUECKE: "dielen",
}


def _farben(ebene) -> dict:
    """Die Farben fuer den Kachelsatz der Ebene (seit 0.34.131): eine Wiese
    ist gruen, Asphalt grau - nicht alles sandbraun wie in der Wueste."""
    f = dict(B)
    f.update(B["saetze"].get(getattr(ebene, "satz", ""), {}))
    return f

# Gemerkt: je Ebene (Objekt) das grosse Bild, je (Ebene, Groesse) das kleine.
_gross: dict = {}
_klein: dict = {}


def _rauschen(tx: int, ty: int) -> int:
    """Ein fester Wert -1..1 je Kachel (immer derselbe, kein Zufall)."""
    h = (tx * 73856093) ^ (ty * 19349663)
    return (h >> 5) % 3 - 1


def _hell(farbe, um: int) -> tuple:
    return tuple(max(0, min(255, c + um)) for c in farbe)


def pixel_je_kachel(ebene) -> int:
    """So viele Pixel bekommt eine Kachel: grosse Karten weniger."""
    laengste = max(1, max(ebene.breite, ebene.hoehe))
    return max(B["mindest"], min(B["hoechstens"], int(B["ziel_pixel"] // laengste)))


def bild(ebene) -> pygame.Surface:
    """Der grosse Grundriss dieser Ebene (einmal gemalt, dann gemerkt)."""
    fertig = _gross.get(id(ebene))
    if fertig is not None and fertig[0] is ebene:
        return fertig[1]
    p = pixel_je_kachel(ebene)
    br, ho = ebene.breite, ebene.hoehe
    s = pygame.Surface((br * p, ho * p), pygame.SRCALPHA)
    s.fill((0, 0, 0, 0))
    kachel = ebene.kachel
    daten = K.KACHELN
    F = _farben(ebene)
    boden_farbe = {k: F[n] for k, n in _BODEN_SCHLUESSEL.items()}
    leer = K.LEER

    # Die Kacheln einmal als Zeilen holen, und was je Kachelart gilt, einmal
    # nachschlagen (seit 0.34.143): auf den grossen Schlachtkarten kostete
    # das Bild gemessen eine Sekunde, fast alles in Aufrufen je Kachel.
    zeilen = [[kachel(tx, ty) for tx in range(br)] for ty in range(ho)]
    hoch_arten = {a for a, d in daten.items() if d["fest"] and d["sicht"]}
    hochfeld = [[a in hoch_arten for a in z] for z in zeilen]

    def art(tx, ty):
        return zeilen[ty][tx]

    def hoch(tx, ty):
        return hochfeld[ty][tx]

    hell_merk = {}
    rausch_mass = B["rauschen"]

    # 1. Boden ueberall, wo kein Loch ist.
    for ty in range(ho):
        zeile = zeilen[ty]
        for tx in range(br):
            a = zeile[tx]
            if a == leer:
                continue
            grund = F["sand"] if daten[a]["fest"] else boden_farbe.get(a, F["sand"])
            um = _rauschen(tx, ty) * rausch_mass
            farbe = hell_merk.get((grund, um))
            if farbe is None:
                farbe = hell_merk[(grund, um)] = _hell(grund, um)
            s.fill(farbe, (tx * p, ty * p, p, p))
    # 2. Schatten der hohen Waende nach unten rechts auf den Boden.
    schatten = max(1, p // 3)
    for ty in range(ho):
        hz = hochfeld[ty]
        for tx in range(br):
            if not hz[tx]:
                continue
            if tx + 1 < br and not hoch(tx + 1, ty) and art(tx + 1, ty) != leer:
                s.fill(F["schatten"], ((tx + 1) * p, ty * p + schatten, schatten, p))
            if ty + 1 < ho and not hoch(tx, ty + 1) and art(tx, ty + 1) != leer:
                s.fill(F["schatten"], (tx * p + schatten, (ty + 1) * p, p, schatten))
    # 3. Hohe Waende, niedrige Deckung, Treppen.
    kante = max(1, p // 4)
    for ty in range(ho):
        zeile = zeilen[ty]
        for tx in range(br):
            a = zeile[tx]
            if a not in hoch_arten and a not in _TREPPEN and not daten[a]["fest"]:
                continue
            x, y = tx * p, ty * p
            if a in _TREPPEN:
                s.fill(B["treppe"], (x, y, p, p))
                continue
            if not daten[a]["fest"]:
                continue
            if daten[a]["sicht"]:
                # Gewachsener Fels etwas dunkler als gebaute Mauern: so liest
                # man auf STAUBTAL Haeuser vor dem Gebirge.
                farbe = F["fels"] if a == K.FELS else F["wand"]
                um = _rauschen(ty, tx) * rausch_mass
                hell = hell_merk.get((farbe, um))
                if hell is None:
                    hell = hell_merk[(farbe, um)] = _hell(farbe, um)
                s.fill(hell, (x, y, p, p))
                # Lichtkante oben und links, wo die Nachbarkachel nicht hoch ist.
                if ty == 0 or not hoch(tx, ty - 1):
                    s.fill(F["wand_licht"], (x, y, p, kante))
                if tx == 0 or not hoch(tx - 1, ty):
                    s.fill(F["wand_licht"], (x, y, kante, p))
                if ty + 1 >= ho or not hoch(tx, ty + 1):
                    s.fill(F["wand_dunkel"], (x, y + p - kante, p, kante))
                if tx + 1 >= br or not hoch(tx + 1, ty):
                    s.fill(F["wand_dunkel"], (x + p - kante, y, kante, p))
            elif a == K.KAKTUS and "baum" in F:
                # Ein Baum: eine runde, dunkelgruene Krone.
                pygame.draw.circle(s, F["baum"], (x + p // 2, y + p // 2), max(1, p // 2))
            else:
                rand = max(1, p // 5) if p >= 4 else 0
                s.fill(F["deckung_rand"], (x + rand, y + rand, p - 2 * rand, p - 2 * rand))
                innen = rand + max(1, p // 6) if p >= 4 else 0
                if p - 2 * innen > 0:
                    s.fill(F["deckung"], (x + innen, y + innen, p - 2 * innen, p - 2 * innen))
    # Nur das aelteste geht (seit 0.34.243) - alle zu leeren, warf mitten im
    # Vorbauen auch die eben gemalten Ebenen derselben Karte weg.
    while len(_gross) > 8:
        del _gross[next(iter(_gross))]
        _klein.clear()
    _gross[id(ebene)] = (ebene, s)
    return s


def kachel_neu(ebene, tx: int, ty: int) -> None:
    """Eine Kachel hat sich geaendert (seit 0.34.170, zerstoerung.py): im
    gemerkten Grundriss nur sie neu malen - das ganze Bild kostete auf den
    grossen Karten eine Sekunde. Faellt eine Mauer, bleibt der Schatten
    ihrer Nachbarn stehen; auf der Karte sieht man das nicht."""
    fertig = _gross.get(id(ebene))
    if fertig is None or fertig[0] is not ebene:
        return
    s = fertig[1]
    p = pixel_je_kachel(ebene)
    a = ebene.kachel(tx, ty)
    F = _farben(ebene)
    d = K.KACHELN[a]
    x, y = tx * p, ty * p
    if a == K.LEER:
        s.fill((0, 0, 0, 0), (x, y, p, p))
    elif not d["fest"]:
        grund = F.get(_BODEN_SCHLUESSEL.get(a, "sand"), F["sand"])
        s.fill(_hell(grund, _rauschen(tx, ty) * B["rauschen"]), (x, y, p, p))
    elif d["sicht"]:
        s.fill(F["fels"] if a == K.FELS else F["wand"], (x, y, p, p))
    else:
        s.fill(F["deckung"], (x, y, p, p))
    for k in [k for k, v in _klein.items() if v[0] is ebene]:
        del _klein[k]


def in_groesse(ebene, groesse) -> pygame.Surface:
    """Der Grundriss, weich auf `groesse` gebracht (je Groesse gemerkt)."""
    groesse = (max(1, int(groesse[0])), max(1, int(groesse[1])))
    schluessel = (id(ebene), groesse)
    fertig = _klein.get(schluessel)
    if fertig is not None and fertig[0] is ebene:
        return fertig[1]
    gross = bild(ebene)
    klein = gross if gross.get_size() == groesse else pygame.transform.smoothscale(gross, groesse)
    if len(_klein) > 24:
        _klein.clear()
    _klein[schluessel] = (ebene, klein)
    return klein
