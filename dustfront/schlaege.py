"""
DUSTFRONT - Heilfeld und Atomschlag (seit 0.34.220)
===================================================

Gewuenscht (Liste "Neue Sachen"): "Heil feld?" und "eine Nuke". Beides
kommt ueber den Nachschub (TAB), wie Napalm und Aufklaerung.

**Heilfeld.** Ein Sanitaetsbaken faellt (`vorlauf` s Markierung), dann
leuchtet `dauer` s lang ein gruener Kreis. Wer von der eigenen Seite darin
steht und nicht liegt, bekommt `heilung` Leben je Sekunde, bis er voll ist.
Bei jeder gegen jeden heilt es nur den, der es gerufen hat.

**Atomschlag.** Der teuerste Eintrag. Nach dem Kauf steht `vorlauf` s lang
ein roter Kreis auf der Karte, eine Sirene heult und jeder liest die
Ansage mit der Rueckzaehlung - Zeit genug, um wegzulaufen (Bots tun das,
bots._gefahren_sammeln). Dann:

* ein weisser Blitz ueber den ganzen Bildschirm (je naeher, desto laenger),
* alles im Kreis `radius` stirbt, egal auf welcher Seite, bis `rand`
  nimmt der Schaden nach aussen ab; Fahrzeuge nehmen `fahrzeug`,
* was zerstoerbar ist, ist im Kreis `zerstoeren` weg (Kisten, Kakteen,
  Sandsaecke, Mauern),
* eine Druckwelle laeuft ueber den Boden, eine Pilzwolke steigt auf,
  ringsum brennt es (`feuer` Brandflaechen), ein schwarzer Krater bleibt.

Je Seite immer nur einer zugleich. Gerechnet beim Gastgeber; der Gast
bekommt Kreise und Rueckzaehlung in "hl" der Schlachtmeldung, das Bild der
Explosion ueber die Wirkung "atom" (effekte.atom).

Zahlen in K.HEILFELD und K.ATOMSCHLAG.
"""

from __future__ import annotations

import math

import pygame

from . import config as K


class Heilfeld:
    __slots__ = ("pos", "team", "von", "alter", "kennung")
    _naechste = 0

    def __init__(self, pos, team: int, von=None, alter: float = 0.0) -> None:
        self.pos = pygame.Vector2(pos)
        self.team = int(team)
        self.von = von
        self.alter = float(alter)
        Heilfeld._naechste += 1
        self.kennung = Heilfeld._naechste

    @property
    def aktiv(self) -> bool:
        h = K.HEILFELD
        return h["vorlauf"] <= self.alter < h["vorlauf"] + h["dauer"]

    @property
    def vorbei(self) -> bool:
        h = K.HEILFELD
        return self.alter >= h["vorlauf"] + h["dauer"]


class Atomschlag:
    __slots__ = ("pos", "team", "von", "alter", "gezuendet")

    def __init__(self, pos, team: int, von=None) -> None:
        self.pos = pygame.Vector2(pos)
        self.team = int(team)
        self.von = von
        self.alter = 0.0
        self.gezuendet = False

    @property
    def rest(self) -> float:
        return max(0.0, K.ATOMSCHLAG["vorlauf"] - self.alter)


# ---- Beim Gastgeber -----------------------------------------------------------

def anlegen(g) -> None:
    g.heilfelder = []
    g.atomschlaege = []


def rufen(g, k, was: str, punkt) -> None:
    """Gekauft (SchlachtTeil.belohnung_kaufen)."""
    if was == "heilfeld":
        g.heilfelder.append(Heilfeld(punkt, k.team, von=k))
        g.welt.klang("aufheben", 0.6, pygame.Vector2(punkt), 0)
    elif was == "atomschlag":
        g.atomschlaege.append(Atomschlag(punkt, k.team, von=k))
        g.welt.klang("anflug", 1.0, pygame.Vector2(punkt), 0)
        g.ansagen("ATOMSCHLAG IN %d SEKUNDEN - RAUS AUS DEM ROTEN KREIS!" % int(K.ATOMSCHLAG["vorlauf"]),
                  3.0)


def nicht_hier(g, was: str) -> bool:
    """Gibt es das in dieser Spielart gar nicht (seit 0.34.223)?"""
    return was == "atomschlag" and any(getattr(g, art, False) for art in K.ATOMSCHLAG["gesperrt"])


def gesperrt(g, k, was: str) -> str:
    """Ein Grund, warum es gerade nicht geht, sonst leer."""
    if was == "atomschlag":
        for a in getattr(g, "atomschlaege", ()):
            if a.team == k.team and (k.team >= 0 or a.von is k):
                return "NOCH EIN ATOMSCHLAG UNTERWEGS"
    return ""


def _verbuendet(g, feld, k) -> bool:
    if feld.team < 0 or not getattr(g, "mit_teams", True):
        return k is feld.von
    return k.team == feld.team


def schritt(g, dt: float) -> None:
    for feld in list(getattr(g, "heilfelder", ())):
        feld.alter += dt
        if feld.vorbei:
            g.heilfelder.remove(feld)
            continue
        if not feld.aktiv:
            continue
        h = K.HEILFELD
        for k in g.kaempfer.values():
            if (not k.lebt or k.am_boden or k.im_fahrzeug or k.ebene != 0
                    or k.pos.distance_to(feld.pos) > h["radius"] or not _verbuendet(g, feld, k)):
                continue
            hoechst = getattr(k, "max_leben", 100.0)
            if k.leben < hoechst:
                k.leben = min(hoechst, k.leben + h["heilung"] * dt)
    for a in list(getattr(g, "atomschlaege", ())):
        vorher = a.rest
        a.alter += dt
        if not a.gezuendet:
            # Die Rueckzaehlung fuer alle, in ganzen Sekunden. Der Text erst ab
            # `zaehlen_ab`: sonst verdraengte er nach einer Sekunde die Ansage,
            # dass man aus dem Kreis laufen soll.
            if int(math.ceil(vorher)) != int(math.ceil(a.rest)) and a.rest > 0.0:
                if a.rest <= K.ATOMSCHLAG["zaehlen_ab"]:
                    g.ansagen("ATOMSCHLAG IN %d" % int(math.ceil(a.rest)), 1.1)
                g.welt.klang("erfasst", 0.8, a.pos, 0)
            if a.rest <= 0.0:
                a.gezuendet = True
                zuenden(g, a)
        elif a.alter >= K.ATOMSCHLAG["vorlauf"] + K.ATOMSCHLAG["nach"]:
            g.atomschlaege.remove(a)


def zuenden(g, a) -> None:
    """Die Explosion: Schaden, Zerstoerung, Feuer, das Bild fuer alle."""
    from .entities import Brandflaeche, schaden_an
    A = K.ATOMSCHLAG
    w = g.welt
    p = a.pos
    # Das Bild zuerst: es geht als Wirkung an jeden Gast.
    w.explosion(pygame.Vector2(p), 0, A["radius"], "atom", a.von)
    if hasattr(w, "knall_urheber"):
        w.knall_urheber(a.von)
    for z in list(w.wesen):
        if not z.lebt or getattr(z, "fraktion", "") == "geschoss" or not getattr(z, "trefferbar", True):
            continue
        weit = z.pos.distance_to(p) - getattr(z, "radius", 0.0)
        if weit > A["rand"]:
            continue
        if weit <= A["radius"]:
            anteil = 1.0
        else:
            anteil = 1.0 - (weit - A["radius"]) / max(1.0, A["rand"] - A["radius"])
        ab = z.pos - p
        schub = ab.normalize() * 600.0 * anteil if ab.length_squared() > 1.0 else None
        # Ein Wagen nimmt `fahrzeug`; wer drin sitzt, teilt sein Schicksal. Wer
        # noch in der Kapsel faellt oder fliegt, ist nicht `trefferbar` (oben).
        schaden_an(z, A["schaden"] * anteil, schub, a.von, "spreng", p, A["fahrzeug"] * anteil)
        if getattr(z, "lebt", False) and anteil > 0.3:
            from . import brennen
            brennen.anzuenden(z, a.von)
    # Unverwundbar? Nicht im Kreis. Wer im Einstiegsschutz steht, stirbt auch.
    for k in g.kaempfer.values():
        if k.lebt and not k.am_boden and k.pos.distance_to(p) <= A["radius"] \
                and getattr(k, "unverwundbar", 0.0) > 0.0:
            k.unverwundbar = 0.0
            schaden_an(k, A["schaden"], None, a.von, "spreng", p)
    _zerstoeren(w, p, A["zerstoeren"])
    for i in range(A["feuer"]):
        winkel = 360.0 * i / A["feuer"]
        ort = p + pygame.Vector2(A["radius"] * 0.55, 0).rotate(winkel)
        if w.frei(ort, 4, 0) and w.wasser(ort, 0) == 0:
            w.feuer.append(Brandflaeche(ort, 0, radius=70.0, dauer=14.0, von=a.von))
    if hasattr(w, "brandfleck"):
        w.brandfleck(pygame.Vector2(p), 0, A["radius"] * 0.5)


def _zerstoeren(w, p, radius: float) -> None:
    """Alles Zerstoerbare im Kreis weg - ohne Splitterbild je Kachel (das
    waeren Hunderte Wirkungen auf einmal): die Kacheln werden Boden, die
    Aenderung geht wie jede andere ans Netz (Welt.kachel_log)."""
    if not getattr(w, "zerstoerung_an", True):
        return
    from . import zerstoerung
    e = w.ebene(0)
    T = K.TILE
    r2 = radius * radius
    for ty in range(max(0, int((p.y - radius) // T)), min(e.hoehe, int((p.y + radius) // T) + 1)):
        for tx in range(max(0, int((p.x - radius) // T)), min(e.breite, int((p.x + radius) // T) + 1)):
            mx, my = (tx + 0.5) * T - p.x, (ty + 0.5) * T - p.y
            if mx * mx + my * my > r2:
                continue
            kachel = e.kachel(tx, ty)
            if zerstoerung.material(kachel) is not None or kachel == K.GESTRUEPP:
                w.kachel_aendern(0, tx, ty, K.BODEN)


# ---- Netz ----------------------------------------------------------------------

def meldung(g) -> list:
    raus = [[0, round(f.pos.x), round(f.pos.y), f.team, round(f.alter, 1)]
            for f in getattr(g, "heilfelder", ())]
    raus += [[1, round(a.pos.x), round(a.pos.y), a.team, round(a.alter, 1)]
             for a in getattr(g, "atomschlaege", ())]
    return raus


def uebernehmen(g, eintraege) -> None:
    """Beim Gast: nur fuers Bild."""
    felder, schlaege = [], []
    for e in eintraege or ():
        try:
            art, x, y, team, alter = int(e[0]), float(e[1]), float(e[2]), int(e[3]), float(e[4])
        except (TypeError, ValueError, IndexError):
            continue
        if art == 0:
            felder.append(Heilfeld((x, y), team, alter=alter))
        else:
            a = Atomschlag((x, y), team)
            a.alter = alter
            a.gezuendet = alter >= K.ATOMSCHLAG["vorlauf"]
            schlaege.append(a)
    g.heilfelder = felder
    g.atomschlaege = schlaege


# ---- Bild ------------------------------------------------------------------------

_SCHEIBE = {}


def _scheibe(r: int, farbe) -> pygame.Surface:
    """Eine gefuellte Scheibe, einmal gebaut (seit 0.34.223): vorher entstand
    fuer den Atomkreis in jedem Bild eine neue Flaeche von 864 x 864."""
    s = _SCHEIBE.get((r, farbe))
    if s is None:
        s = pygame.Surface((r * 2 + 4, r * 2 + 4), pygame.SRCALPHA)
        pygame.draw.circle(s, farbe, (r + 2, r + 2), r)
        _SCHEIBE[(r, farbe)] = s
    return s


def zeichnen(g, ziel) -> None:
    """Kreise am Boden: gruen fuer das Heilfeld, rot fuer den Atomschlag."""
    felder = getattr(g, "heilfelder", ())
    schlaege = getattr(g, "atomschlaege", ())
    if not felder and not schlaege:
        return
    ecke = g.kamera.ecke
    zeit = g.welt.zeit
    for f in felder:
        h = K.HEILFELD
        m = (int(f.pos.x - ecke.x), int(f.pos.y - ecke.y))
        r = int(h["radius"])
        flaeche = pygame.Surface((r * 2 + 4, r * 2 + 4), pygame.SRCALPHA)
        c = r + 2
        if f.aktiv:
            puls = 0.5 + 0.5 * math.sin(zeit * 4.0)
            pygame.draw.circle(flaeche, (90, 230, 120, int(26 + 22 * puls)), (c, c), r)
            pygame.draw.circle(flaeche, (140, 255, 160, 170), (c, c), r, 2)
            # Ein Ring, der nach innen laeuft: man sieht, dass es wirkt.
            ri = int(r * (1.0 - (zeit * 0.6) % 1.0))
            if ri > 3:
                pygame.draw.circle(flaeche, (170, 255, 190, 90), (c, c), ri, 1)
        else:
            pygame.draw.circle(flaeche, (140, 255, 160, 110), (c, c), r, 1)
        ziel.blit(flaeche, (m[0] - c, m[1] - c))
        # Das Baken in der Mitte: ein Kreuz.
        pygame.draw.rect(ziel, (30, 40, 30), (m[0] - 6, m[1] - 6, 12, 12))
        pygame.draw.rect(ziel, (120, 240, 140), (m[0] - 1, m[1] - 4, 3, 9))
        pygame.draw.rect(ziel, (120, 240, 140), (m[0] - 4, m[1] - 1, 9, 3))
    for a in schlaege:
        A = K.ATOMSCHLAG
        m = (int(a.pos.x - ecke.x), int(a.pos.y - ecke.y))
        if a.gezuendet:
            continue
        r = int(A["radius"])
        flaeche = _scheibe(r, (220, 40, 30))
        c = r + 2
        schnell = 2.0 + 10.0 * (1.0 - a.rest / A["vorlauf"])
        puls = 0.5 + 0.5 * math.sin(zeit * schnell)
        flaeche.set_alpha(int(20 + 30 * puls))
        ziel.blit(flaeche, (m[0] - c, m[1] - c))
        pygame.draw.circle(ziel, (232, 72, 54), m, r, 3)
        # Das Warnzeichen in der Mitte und die Rueckzaehlung.
        pygame.draw.circle(ziel, (250, 210, 40), m, 14)
        for i in range(3):
            w = math.radians(90 + 120 * i)
            pts = [m, (m[0] + math.cos(w - 0.5) * 12, m[1] - math.sin(w - 0.5) * 12),
                   (m[0] + math.cos(w + 0.5) * 12, m[1] - math.sin(w + 0.5) * 12)]
            pygame.draw.polygon(ziel, (20, 20, 20), pts)
        pygame.draw.circle(ziel, (250, 210, 40), m, 3)
        from .font import SCHRIFT
        SCHRIFT.zeichnen(ziel, "%d" % int(math.ceil(a.rest)), m[0], m[1] + 20, (255, 90, 70), 2,
                         ausrichtung="mitte", schatten=(0, 0, 0))


def blitz_zeichnen(g, ziel) -> None:
    """Der weisse Blitz ueber dem ganzen Bild (effekte.atom merkt ihn sich in
    der Welt): je naeher man war, desto heller und laenger."""
    b = g.welt.__dict__.get("atom_blitz")
    if not b:
        return
    zeit, pos = b
    alter = g.welt.zeit - zeit
    A = K.ATOMSCHLAG
    ich = getattr(g, "ich", None)
    weit = ich.pos.distance_to(pos) if ich is not None else 0.0
    dauer = A["blitz"] * (1.0 if weit < A["rand"] * 2 else 0.5)
    if alter > dauer or alter < 0.0:
        return
    hell = 1.0 - alter / dauer
    schleier = pygame.Surface(ziel.get_size())
    # Wer in den Optionen BLENDUNG auf SCHWARZ hat, vertraegt kein grelles Bild.
    opt = getattr(getattr(g, "app", None), "opt", None)
    schwarz = opt is not None and opt["blendung"] == "schwarz"
    schleier.fill((0, 0, 0) if schwarz else (255, 250, 235))
    schleier.set_alpha(int(255 * hell * hell))
    ziel.blit(schleier, (0, 0))
