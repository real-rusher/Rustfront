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
* was zerstoerbar ist, ist im Kreis `zerstoeren` weg - auch jede Mauer
  (seit 0.34.228 im ganzen Kreis, vorher nur in der Mitte),
* der Atompilz steigt auf (seit 0.34.228, atompilz.py), verbrannte Erde und
  ein Krater bleiben.

Je Seite immer nur einer zugleich. Gerechnet beim Gastgeber; der Gast
bekommt Kreise und Rueckzaehlung in "hl" der Schlachtmeldung, das Bild der
Explosion ueber die Wirkung "atom" (atompilz.zuenden).

Zahlen in K.HEILFELD und K.ATOMSCHLAG.
"""

from __future__ import annotations

import math

import pygame

from . import atompilz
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
    """Die Explosion: Schaden, Zerstoerung, das Bild fuer alle. Brandflaechen
    legt sie seit 0.34.228 keine mehr: sie standen im Kreis um den Pilz und
    sahen aus wie jedes andere Feuer. Was nachglueht, malt atompilz.py."""
    from .entities import schaden_an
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
            anteil, leute, wagen = 1.0, A["schaden"], A["fahrzeug"]
        else:
            anteil = 1.0 - (weit - A["radius"]) / max(1.0, A["rand"] - A["radius"])
            leute, wagen = (s * anteil for s in A["rand_schaden"])
        ab = z.pos - p
        schub = ab.normalize() * 600.0 * anteil if ab.length_squared() > 1.0 else None
        # Ein Wagen nimmt `fahrzeug`; wer drin sitzt, teilt sein Schicksal. Wer
        # noch in der Kapsel faellt oder fliegt, ist nicht `trefferbar` (oben).
        schaden_an(z, leute, schub, a.von, "spreng", p, wagen)
        if getattr(z, "lebt", False) and weit <= A["radius"]:
            from . import brennen
            brennen.anzuenden(z, a.von)
    # Unverwundbar? Nicht im Kreis. Wer im Einstiegsschutz steht, stirbt auch.
    for k in g.kaempfer.values():
        if k.lebt and not k.am_boden and k.pos.distance_to(p) <= A["radius"] \
                and getattr(k, "unverwundbar", 0.0) > 0.0:
            k.unverwundbar = 0.0
            schaden_an(k, A["schaden"], None, a.von, "spreng", p)
    _zerstoeren(w, p, A["zerstoeren"])


def _zerstoeren(w, p, radius: float) -> None:
    """Alles Zerstoerbare im Kreis weg - ohne Splitterbild je Kachel (das
    waeren Hunderte Wirkungen auf einmal): die Kacheln werden Boden, die
    Aenderung geht wie jede andere ans Netz (Welt.kachel_log). Seit 0.34.228
    im ganzen Kreis und auf allen Ebenen: jede Mauer faellt, dazu, was sonst
    nichts kaputt macht (K.ATOMSCHLAG `verdampft`). Gewachsener Fels bleibt,
    er traegt die Plateaus, und die aeusserste Reihe der Karte auch."""
    if not getattr(w, "zerstoerung_an", True):
        return
    from . import zerstoerung
    T = K.TILE
    r2 = radius * radius
    weg = set(k for k, d in K.KACHELN.items()
              if zerstoerung.material(k) is not None or d["name"] in K.ATOMSCHLAG["verdampft"])
    for nr, e in enumerate(w.ebenen):
        for ty in range(max(1, int((p.y - radius) // T)), min(e.hoehe - 1, int((p.y + radius) // T) + 1)):
            for tx in range(max(1, int((p.x - radius) // T)), min(e.breite - 1, int((p.x + radius) // T) + 1)):
                if e.kachel(tx, ty) not in weg:
                    continue
                mx, my = (tx + 0.5) * T - p.x, (ty + 0.5) * T - p.y
                if mx * mx + my * my <= r2:
                    w.kachel_aendern(nr, tx, ty, K.BODEN)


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


def _warnfeld(r: int) -> pygame.Surface:
    """Der Boden, auf dem gleich nichts mehr steht: rot geflutet, nach aussen
    dichter, und am Rand ein Band aus Warnstreifen. Bis 0.34.227 lag hier ein
    duenner Ring - man sah eine Linie, keine Flaeche (Wunsch: keine Ringe)."""
    bild = _WARNFELD.get(r)
    if bild is None:
        # In groben Punkten gemalt und vergroessert, wie alles am Boden.
        n = r // 2 + 2
        klein = pygame.Surface((2 * n, 2 * n), pygame.SRCALPHA)
        for i in range(6):
            pygame.draw.circle(klein, (206, 38, 26, 34 + 13 * i), (n, n), n - 2)
            if i < 5:
                pygame.draw.circle(klein, (0, 0, 0, 0), (n, n), int((n - 2) * (0.95 - 0.13 * i)))
                pygame.draw.circle(klein, (206, 38, 26, 86 - 13 * i), (n, n), int((n - 2) * (0.95 - 0.13 * i)))
        band, teile = 6, max(24, int(r / 6))
        for i in range(teile):
            w0, w1 = 2 * math.pi * i / teile, 2 * math.pi * (i + 0.5) / teile
            schraeg = 2 * math.pi * 0.35 / teile
            aussen, innen = n - 2, n - 2 - band
            pygame.draw.polygon(klein, (246, 178, 44, 210), [
                (n + math.cos(w0) * aussen, n + math.sin(w0) * aussen),
                (n + math.cos(w1) * aussen, n + math.sin(w1) * aussen),
                (n + math.cos(w1 + schraeg) * innen, n + math.sin(w1 + schraeg) * innen),
                (n + math.cos(w0 + schraeg) * innen, n + math.sin(w0 + schraeg) * innen)])
        bild = _WARNFELD[r] = pygame.transform.scale(klein, (4 * n, 4 * n))
    return bild


_WARNFELD = {}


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
            # Kleine Kreuze, die aufsteigen: man sieht, dass es wirkt (seit
            # 0.34.228, vorher ein Ring, der nach innen lief).
            for i in range(9):
                lauf = (zeit * 0.55 + i * 0.37) % 1.0
                w_ = i * 2.4 + int(zeit * 0.55 + i * 0.37) * 1.7
                x_ = c + int(math.cos(w_) * r * (0.2 + 0.09 * i * 0.9))
                y_ = c + int(math.sin(w_) * r * (0.2 + 0.09 * i * 0.9) - 20 * lauf)
                deck = int(230 * math.sin(math.pi * lauf))
                flaeche.fill((190, 255, 205, deck), (x_ - 2, y_, 5, 1))
                flaeche.fill((190, 255, 205, deck), (x_, y_ - 2, 1, 5))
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
        # Die Bilder des Pilzes schon jetzt malen, je Bild ein wenig: sonst
        # stockte das Spiel genau im Augenblick der Explosion.
        atompilz.vorbauen()
        r = int(A["radius"])
        schnell = 2.0 + 10.0 * (1.0 - a.rest / A["vorlauf"])
        puls = 0.5 + 0.5 * math.sin(zeit * schnell)
        flaeche = _warnfeld(r)
        flaeche.set_alpha(int(150 + 90 * puls))
        ziel.blit(flaeche, flaeche.get_rect(center=m))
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
    """Der weisse Blitz ueber dem ganzen Bild: je naeher man war, desto
    laenger. Er haengt am Alter des Pilzes, nicht an der Uhr der Welt: die
    laeuft nur beim Gastgeber, beim Gast blieb das Bild sonst weiss."""
    if not g.welt.atompilze:
        return
    pilz = g.welt.atompilze[-1]
    alter = pilz.alter
    A = K.ATOMSCHLAG
    ich = getattr(g, "ich", None)
    weit = ich.pos.distance_to((pilz.x, pilz.y)) if ich is not None else 0.0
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
