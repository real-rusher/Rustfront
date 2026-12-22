"""
DUSTFRONT - Wer brennt, brennt nach (seit 0.34.220)
===================================================

Gewuenscht (Liste "Neue Sachen"): "Feuer soll Bots/Spieler anzuenden" und
"Feuer zuendet mehr Gegenstaende an".

Bis hierher machte Feuer nur Schaden, solange man darin stand. Jetzt faengt,
wer Feuer abbekommt (Molotow, Brandflaeche, Napalm, Flammenwerfer), selbst
Feuer: `brand_rest` Sekunden brennt er weiter, auch wenn er schon heraus
ist - mit Flammen an der Figur, die jeder sieht, auch der Gast. Neues Feuer
frischt das auf (hoechstens `dauer`). Aus geht es

* von selbst nach `dauer` Sekunden,
* sofort im Wasser (seicht oder tief),
* sofort, wenn man in ein Fahrzeug steigt.

Wer brennt, waermt Holzkisten und Kakteen, an denen er vorbeilaeuft - so
kann ein brennender Zombie eine Deckung in Brand stecken.

Wer selbst Feuer legt (Brandstifter, K.BRENNEN `feuerfest`), brennt nicht.
Der Flammentrupp (`feuer_schutz`) brennt kuerzer und schwaecher. Wer gerade
nicht verletzt werden kann (Einstiegsschutz, Kapsel) oder hier nicht getroffen
werden darf (Lobby), faengt auch kein Feuer (seit 0.34.223).

Zahlen in K.BRENNEN. Gerechnet beim Gastgeber (`schritt`); die Flammen im
Bild (`bild_schritt`) legt jeder Rechner selbst an - der Gast aus dem, was
der Gastgeber meldet (Kaempfer: viertes Feld in "zs", Gegner: neuntes Feld).
"""

from __future__ import annotations

import random

import pygame

from . import config as K

_RND = random.Random(7310)


def brennbar(ziel) -> bool:
    """Kann dieses Wesen Feuer fangen? Fahrzeuge und Geschosse nicht, und wer
    selbst Feuer legt auch nicht."""
    if getattr(ziel, "ist_fahrzeug", False) or getattr(ziel, "fraktion", "") == "geschoss":
        return False
    if not hasattr(ziel, "leben"):
        return False
    if getattr(ziel, "art", "") in K.BRENNEN["feuerfest"]:
        return False
    if getattr(ziel, "im_fahrzeug", False) or getattr(ziel, "kapsel_rest", 0.0) > 0.0:
        return False
    return True


def anzuenden(ziel, von=None) -> None:
    """Feuer abbekommen: `ziel` brennt jetzt (wieder) volle Zeit nach."""
    if not brennbar(ziel) or getattr(ziel, "unverwundbar", 0.0) > 0.0:
        return
    darf = getattr(getattr(ziel, "welt", None), "darf_treffen", None)
    if darf is not None and hasattr(ziel, "am_boden") and not darf(ziel, von):
        return
    b = K.BRENNEN
    dauer = b["dauer"] * min(1.0, float(getattr(ziel, "feuer_schutz", 1.0)))
    if dauer <= 0.0:
        return
    if getattr(ziel, "brand_rest", 0.0) < dauer:
        ziel.brand_rest = dauer
    ziel.brand_von = von


def brennt(ziel) -> bool:
    return getattr(ziel, "brand_rest", 0.0) > 0.0


def loeschen(ziel) -> None:
    if getattr(ziel, "brand_rest", 0.0) > 0.0:
        ziel.brand_rest = 0.0


def schritt(welt, dt: float) -> None:
    """Beim Gastgeber: Nachbrennen, Loeschen, Kisten waermen."""
    b = K.BRENNEN
    from .entities import schaden_an
    zerst = None
    for w in welt.wesen:
        rest = w.__dict__.get("brand_rest", 0.0)
        if rest <= 0.0:
            continue
        if not w.lebt or not brennbar(w) or welt.wasser(w.pos, w.ebene) > 0:
            w.brand_rest = 0.0
            continue
        w.brand_rest = max(0.0, rest - dt)
        # Wie die Brandflaeche: der Schaden geht auf den, der das Feuer
        # gelegt hat (Wesen.schaden merkt sich den Urheber).
        # `feuer_schutz` rechnet schaden_an - hier noch einmal waere doppelt.
        schaden_an(w, b["schaden"] * dt, None, w.__dict__.get("brand_von"), "brand")
        if b["waermen"] and getattr(welt, "zerstoerung_an", True):
            if zerst is None:
                from . import zerstoerung as zerst
            zerst.waermen(welt, w.pos, w.ebene, dt * b["waermen"], w.radius + 4.0)


def _flammen(welt, pos, ebene: int, radius: float, dt: float, staerke: float) -> None:
    """Ein paar Flammen und Funken an einer brennenden Figur."""
    b = K.BRENNEN
    from .entities import Partikel
    rest = welt.__dict__.get("_brand_bild_rest", 0.0) + b["flammen"] * dt * staerke
    toene = K.FEUER["toene"]
    while rest >= 1.0:
        rest -= 1.0
        stelle = pygame.Vector2(pos) + pygame.Vector2(_RND.uniform(-0.8, 0.8) * radius,
                                                      _RND.uniform(-0.6, 0.6) * radius)
        farbe = toene[_RND.choice((1, 2, 2, 3, 3))]
        welt.partikel.append(Partikel(stelle, (_RND.uniform(-10, 10), _RND.uniform(-56, -30)),
                                      _RND.uniform(0.18, 0.42), farbe, _RND.choice((1, 2, 2)),
                                      "funke", 1.6, ebene))
    welt._brand_bild_rest = rest


def bild_schritt(welt, dt: float) -> None:
    """Auf jedem Rechner: Flammen an allem in `welt.wesen`, was brennt."""
    if not getattr(welt, "partikel_an", True):
        return
    for w in welt.wesen:
        if w.__dict__.get("brand_rest", 0.0) > 0.0 and w.lebt and not getattr(w, "im_fahrzeug", False):
            _flammen(welt, w.pos, w.ebene, max(6.0, getattr(w, "radius", 10.0)), dt,
                     min(1.0, 0.4 + w.brand_rest / K.BRENNEN["dauer"]))


def fremde_bild(welt, dt: float, fremde) -> None:
    """Beim Gast: Flammen an Stellen (x, y, ebene, radius) - die Gegner, die
    er nur als Liste kennt, nicht als Wesen."""
    if not getattr(welt, "partikel_an", True):
        return
    for x, y, ebene, radius in fremde:
        _flammen(welt, (x, y), ebene, max(6.0, radius), dt, 1.0)
