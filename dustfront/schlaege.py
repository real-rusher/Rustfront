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

Seit 0.34.234 sieht man die Bombe fallen (atombombe.py): kurz vor dem Ende der
Rueckzaehlung hoert man ein Flugzeug, dann stuerzt sie herunter und schlaegt mit
der Null auf. Die Warnung am Boden ist seit 0.34.231 keine rote Flaeche mehr,
sondern ein Feld aus Warnzeichen mit Wellen und einem umlaufenden Strahl; wer
darin steht, sieht den Bildrand gluehen. Und fliegende Helis stuerzen ab.

Je Seite immer nur einer zugleich. Gerechnet beim Gastgeber; der Gast
bekommt Kreise und Rueckzaehlung in "hl" der Schlachtmeldung, das Bild der
Explosion ueber die Wirkung "atom" (atompilz.zuenden).

Zahlen in K.HEILFELD und K.ATOMSCHLAG.
"""

from __future__ import annotations

import math

import pygame

from . import atombombe
from . import atompilz
from . import config as K
from . import gl_flaeche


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
    __slots__ = ("pos", "team", "von", "alter", "gezuendet", "empfangen")

    def __init__(self, pos, team: int, von=None) -> None:
        self.pos = pygame.Vector2(pos)
        self.team = int(team)
        self.von = von
        self.alter = 0.0
        self.gezuendet = False
        self.empfangen = None          # beim Gast: wann die Meldung kam (seit 0.34.231)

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
        # Kein Propellerton beim Kauf: das Flugzeug hoert man erst, wenn es kommt.
        g.welt.klang("erfasst", 0.8, pygame.Vector2(punkt), 0)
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
        alt = a.alter
        a.alter += dt
        _klaenge(g, a, alt)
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


def _klaenge(g, a, alt: float) -> None:
    """Was man vor dem Einschlag hoert (seit 0.34.234): erst kommt das Flugzeug,
    dann faellt die Bombe. Beim Gastgeber; die Gaeste bekommen es gemeldet
    (Gefecht.NETZKLAENGE)."""
    B = K.ATOMBOMBE
    ab = atombombe.abwurf()
    for wann, name, laut in ((ab - B["hoeren"], "atom_flug", B["flug_laut"]), (ab, "atom_fall", B["fall_laut"])):
        if alt < wann <= a.alter:
            g.welt.klang(name, laut, pygame.Vector2(a.pos), 0)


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
        # Wer in der Luft ist, ist sonst nicht `trefferbar` (Bodenfeuer geht
        # darunter durch). Den Atomschlag trifft er seit 0.34.231 trotzdem.
        luft = bool(getattr(z, "in_der_luft", False))
        if not z.lebt or getattr(z, "fraktion", "") == "geschoss" or not (getattr(z, "trefferbar", True) or luft):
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
        if (weit <= A["radius"] and getattr(z, "ist_fahrzeug", False) and not getattr(z, "kaputt", True)
                and not getattr(z, "nur_bild", False)):
            # Im Kreis bleibt kein Fahrzeug heil (seit 0.34.231): auch keins, in
            # dem Kameraden des Rufers sitzen (das schuetzt sonst vor Freundfeuer,
            # Fahrzeug.freund_drin), und kein Heli - der stuerzt ab.
            z.leben = 0.0
            z._zerstoeren(a.von)
        if getattr(z, "lebt", False) and weit <= A["radius"] and not luft:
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
    faellt = []
    for nr, e in enumerate(w.ebenen):
        for ty in range(max(1, int((p.y - radius) // T)), min(e.hoehe - 1, int((p.y + radius) // T) + 1)):
            for tx in range(max(1, int((p.x - radius) // T)), min(e.breite - 1, int((p.x + radius) // T) + 1)):
                if e.kachel(tx, ty) not in weg:
                    continue
                mx, my = (tx + 0.5) * T - p.x, (ty + 0.5) * T - p.y
                if mx * mx + my * my <= r2:
                    faellt.append((nr, tx, ty, K.BODEN))
    w.kacheln_aendern(faellt)


# ---- Netz ----------------------------------------------------------------------

def meldung(g) -> list:
    raus = [[0, round(f.pos.x), round(f.pos.y), f.team, round(f.alter, 1)]
            for f in getattr(g, "heilfelder", ())]
    raus += [[1, round(a.pos.x), round(a.pos.y), a.team, round(a.alter, 2)]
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
            # Zwischen zwei Meldungen laeuft die Zeit weiter (_alter): sonst
            # ruckelte die Bombe im Takt des Netzes.
            a.empfangen = g._zeit_jetzt() if hasattr(g, "_zeit_jetzt") else None
            schlaege.append(a)
    g.heilfelder = felder
    g.atomschlaege = schlaege


# ---- Bild ------------------------------------------------------------------------

_SCHEIBE = {}
_WARN = {}

# Die Farben der Warnung: Bernstein innen, zum Rand hin ein tiefes Rot.
_BERNSTEIN = (255, 176, 58)
_GLUTROT = (214, 52, 26)
_STREIF_GELB = (246, 186, 48)
_STREIF_DUNKEL = (26, 20, 16)


def _misch(a, b, f: float) -> tuple:
    return tuple(int(a[i] + (b[i] - a[i]) * f) for i in range(3))


def _warnfeld(r: int) -> pygame.Surface:
    """Der Grund der Warnung, einmal gebaut (seit 0.34.231 neu; gemeldet:
    "dieses Rote ... zu simpel, zu low quality ... nicht so einfarbig").

    Kaum getoent in der Mitte, zum Rand hin waermer und dichter; darueber ein
    feines Raster wie aus einem Zielgeraet, am Rand ein Band aus
    Warnstreifen. Grob gemalt und hart vergroessert, wie alles am Boden."""
    bild = _WARN.get(("feld", r))
    if bild is not None:
        return bild
    W = K.ATOMWARNUNG
    n = r // 2 + 2
    klein = pygame.Surface((2 * n, 2 * n), pygame.SRCALPHA)
    innen = n - 2
    stufen = 40
    for i in range(stufen):
        f = 1.0 - i / float(stufen)                 # 1 aussen, 0 in der Mitte
        farbe = _misch(_BERNSTEIN, _GLUTROT, f ** 1.6)
        pygame.draw.circle(klein, farbe + (int(10 + 62 * f ** 2.2),), (n, n), max(1, int(innen * f)))
    # Das Raster: Linien in Abstand, im Wechsel lang und kurz gestrichelt.
    raster = pygame.Surface((2 * n, 2 * n), pygame.SRCALPHA)
    schritt = 12
    for k in range(0, 2 * n, schritt):
        for t in range(0, 2 * n, 6):
            deck = 34 if (k // schritt) % 4 == 0 else 16
            raster.fill(_BERNSTEIN + (deck,), (k, t, 1, 4))
            raster.fill(_BERNSTEIN + (deck,), (t, k, 4, 1))
    klein.blit(raster, (0, 0))
    # Nur im Kreis.
    maske = pygame.Surface((2 * n, 2 * n), pygame.SRCALPHA)
    pygame.draw.circle(maske, (255, 255, 255, 255), (n, n), innen)
    klein.blit(maske, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    # Das Band am Rand: schraege Streifen, gelb und dunkel, mit Kanten.
    band = max(3, W["band"] // 2)
    teile = max(24, int(r / 6))
    aussen, rand_innen = innen, innen - band
    schraeg = 2 * math.pi * 0.35 / teile
    for i in range(teile):
        w0, w1 = 2 * math.pi * i / teile, 2 * math.pi * (i + 0.5) / teile
        w2 = 2 * math.pi * (i + 1) / teile
        for farbe, a0, a1 in ((_STREIF_GELB + (220,), w0, w1), (_STREIF_DUNKEL + (190,), w1, w2)):
            pygame.draw.polygon(klein, farbe, [
                (n + math.cos(a0) * aussen, n + math.sin(a0) * aussen),
                (n + math.cos(a1) * aussen, n + math.sin(a1) * aussen),
                (n + math.cos(a1 + schraeg) * rand_innen, n + math.sin(a1 + schraeg) * rand_innen),
                (n + math.cos(a0 + schraeg) * rand_innen, n + math.sin(a0 + schraeg) * rand_innen)])
    pygame.draw.circle(klein, (40, 14, 10, 230), (n, n), aussen, 1)
    pygame.draw.circle(klein, (255, 214, 120, 170), (n, n), rand_innen, 1)
    bild = _WARN[("feld", r)] = pygame.transform.scale(klein, (4 * n, 4 * n))
    return bild


def _warnzeichen(stufe: int) -> pygame.Surface:
    """Ein Strahlenwarnzeichen fuer den Boden, 17 x 17, in acht Helligkeiten."""
    bild = _WARN.get(("zeichen", stufe))
    if bild is not None:
        return bild
    s = pygame.Surface((17, 17), pygame.SRCALPHA)
    hell = stufe / 7.0
    for y in range(17):
        for x in range(17):
            dx, dy = x - 8, y - 8
            d = math.hypot(dx, dy)
            w = math.degrees(math.atan2(-dy, dx)) % 360.0
            blatt = any(abs(((w - mitte + 180.0) % 360.0) - 180.0) < 30.0 for mitte in (90.0, 210.0, 330.0))
            if d < 1.6 or (2.8 < d < 7.6 and blatt):
                licht = 0.25 if dx + dy > 0 else 0.0          # unten rechts etwas dunkler
                farbe = _misch(_STREIF_GELB, (255, 236, 170), hell * 0.6 - licht * 0.4)
                s.set_at((x, y), farbe + (int(60 + 150 * hell),))
    # Ein dunkler Rand, damit es auf hellem Sand steht.
    maske = pygame.mask.from_surface(s, 10)
    rand = pygame.Surface((17, 17), pygame.SRCALPHA)
    for x, y in maske.outline():
        for ox, oy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            if 0 <= x + ox < 17 and 0 <= y + oy < 17 and not maske.get_at((x + ox, y + oy)):
                rand.set_at((x + ox, y + oy), _STREIF_DUNKEL + (int(50 + 90 * hell),))
    rand.blit(s, (0, 0))
    _WARN[("zeichen", stufe)] = rand
    return rand


def _lage(groesse) -> pygame.Surface:
    """Eine Folie in Bildgroesse fuer Strahl und Zeichen, je Bild geleert."""
    s = _WARN.get(("lage", groesse))
    if s is None:
        s = _WARN[("lage", groesse)] = pygame.Surface(groesse, pygame.SRCALPHA)
    s.fill((0, 0, 0, 0))
    return s


def _alter(g, a) -> float:
    """Das Alter jetzt. Beim Gast laeuft es seit der letzten Meldung weiter."""
    if a.empfangen is not None and hasattr(g, "_zeit_jetzt"):
        return a.alter + max(0.0, min(0.6, g._zeit_jetzt() - a.empfangen))
    return a.alter


def _scheibe(r: int, farbe) -> pygame.Surface:
    """Eine gefuellte Scheibe, einmal gebaut (seit 0.34.223): vorher entstand
    fuer den Atomkreis in jedem Bild eine neue Flaeche von 864 x 864."""
    s = _SCHEIBE.get((r, farbe))
    if s is None:
        s = pygame.Surface((r * 2 + 4, r * 2 + 4), pygame.SRCALPHA)
        pygame.draw.circle(s, farbe, (r + 2, r + 2), r)
        _SCHEIBE[(r, farbe)] = s
    return s


def _tempo(paar, fort: float) -> float:
    return paar[0] + (paar[1] - paar[0]) * fort * fort


def _warnung_zeichnen(ziel, a, m, alter: float) -> None:
    """Die Warnung eines Atomschlags: Grund, Strahl, Warnzeichen, Mitte."""
    A = K.ATOMSCHLAG
    W = K.ATOMWARNUNG
    r = int(A["radius"])
    fort = max(0.0, min(1.0, alter / A["vorlauf"]))
    grund = _warnfeld(r)
    ziel.blit(grund, grund.get_rect(center=m))
    breite, hoehe = ziel.get_size()
    lage = gl_flaeche.hilfsflaeche(ziel, "warnung", (breite, hoehe)) or _lage((breite, hoehe))
    innen = r - W["band"] - 6
    # Der Strahl: ein Faecher, der wie ein Radar umlaeuft und hinter sich
    # verblasst. Je naeher der Einschlag, desto schneller.
    um, schnell, bogen = W["strahl"]
    winkel = 2 * math.pi * (um * alter + (schnell - um) * alter * fort / 3.0)
    teile = 10
    for i in range(teile):
        w0 = winkel - bogen * i / teile
        w1 = winkel - bogen * (i + 1) / teile
        deck = int(64 * (1.0 - i / teile) ** 1.5)
        punkte = [m] + [(m[0] + math.cos(w0 + (w1 - w0) * j / 4.0) * innen,
                         m[1] + math.sin(w0 + (w1 - w0) * j / 4.0) * innen) for j in range(5)]
        pygame.draw.polygon(lage, (255, 206, 120, deck), punkte)
    pygame.draw.line(lage, (255, 232, 170, 150), m,
                     (m[0] + math.cos(winkel) * innen, m[1] + math.sin(winkel) * innen), 2)
    # Die Warnzeichen auf einem Wabengitter um das Ziel. Wellen laufen von
    # aussen nach innen durch sie hindurch, zum Schluss immer dichter.
    lang, w_an, w_ende = W["welle"]
    phase = w_an * alter + (w_ende - w_an) * alter * fort / 3.0
    d = W["zeichen_abstand"]
    zeile = d * 0.866
    oben = max(-innen, -m[1] - 20)
    unten = min(innen, hoehe - m[1] + 20)
    j0, j1 = int(math.floor(oben / zeile)), int(math.ceil(unten / zeile))
    links = max(-innen, -m[0] - 20)
    rechts = min(innen, breite - m[0] + 20)
    for j in range(j0, j1 + 1):
        dy = j * zeile
        versatz = d * 0.5 if j % 2 else 0.0
        i0 = int(math.floor((links - versatz) / d))
        i1 = int(math.ceil((rechts - versatz) / d))
        for i in range(i0, i1 + 1):
            dx = i * d + versatz
            weit = math.hypot(dx, dy)
            if weit > innen - 14 or weit < 40:
                continue
            welle = 0.5 + 0.5 * math.cos(2 * math.pi * (weit / lang + phase))
            stufe = int(7 * (0.18 + 0.82 * welle ** 3) + 0.5)
            zeichen = _warnzeichen(stufe)
            lage.blit(zeichen, (int(m[0] + dx - 8), int(m[1] + dy - 8)))
    ziel.blit(lage, (0, 0))
    # Die Mitte: Winkel wie im Sucher, darin das Zeichen und die Sekunden.
    puls = 0.5 + 0.5 * math.sin(alter * (3.0 + 9.0 * fort))
    ecke_farbe = _misch(_STREIF_GELB, (255, 250, 220), puls * 0.5)
    for sx in (-1, 1):
        for sy in (-1, 1):
            for farbe, dicke, aus in ((_STREIF_DUNKEL, 4, 1), (ecke_farbe, 2, 0)):
                x0, y0 = m[0] + sx * (24 + aus), m[1] + sy * (24 + aus)
                pygame.draw.line(ziel, farbe, (x0, y0), (x0 - sx * (9 + aus), y0), dicke)
                pygame.draw.line(ziel, farbe, (x0, y0), (x0, y0 - sy * (9 + aus)), dicke)
    pygame.draw.circle(ziel, _STREIF_DUNKEL, m, 15)
    pygame.draw.circle(ziel, (250, 210, 40), m, 14)
    for i in range(3):
        w = math.radians(90 + 120 * i)
        pts = [m, (m[0] + math.cos(w - 0.5) * 12, m[1] - math.sin(w - 0.5) * 12),
               (m[0] + math.cos(w + 0.5) * 12, m[1] - math.sin(w + 0.5) * 12)]
        pygame.draw.polygon(ziel, (20, 20, 20), pts)
    pygame.draw.circle(ziel, (250, 210, 40), m, 3)
    from .font import SCHRIFT
    rest = max(0.0, A["vorlauf"] - alter)
    SCHRIFT.zeichnen(ziel, "%d" % int(math.ceil(rest)), m[0], m[1] + 30, (255, 214, 120), 2,
                     ausrichtung="mitte", schatten=(0, 0, 0))


def zeichnen(g, ziel) -> None:
    """Am Boden: gruen das Heilfeld, die Warnung des Atomschlags; darueber
    die fallende Bombe (atombombe.py)."""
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
    # Vorgebaut wird nur fuer den, der als erster zuendet: laufen zwei zugleich
    # (je Mannschaft einer), verwuerfen sie sonst jedes Bild den Pilz des anderen.
    naechster = max((a for a in schlaege if not a.gezuendet), key=lambda a: a.alter, default=None)
    if naechster is not None and hasattr(ziel, "schleier"):
        # Auf der Grafikkarte ist weniger vorzubereiten, dafuer fuer alle.
        from . import gl_pilz
        gl_pilz.vorbereiten(ziel, [a for a in schlaege if not a.gezuendet], K.ATOMSCHLAG["radius"])
        naechster = None
    for a in schlaege:
        if a.gezuendet:
            continue
        alter = _alter(g, a)
        # Die Bilder des Pilzes schon jetzt malen, je Bild ein wenig: sonst
        # stockte das Spiel genau im Augenblick der Explosion.
        # Der Pilz zuerst, er ist schnell fertig; danach die Bombe, zuletzt die
        # selteneren Ballen des Pilzes genau an diesem Ort (seit 0.34.248).
        if a is naechster and atompilz.vorbauen() and atombombe.vorbauen():
            atompilz.vorausbauen(a.pos, K.ATOMSCHLAG["radius"], rest=K.ATOMSCHLAG["vorlauf"] - alter)
        m = (int(a.pos.x - ecke.x), int(a.pos.y - ecke.y))
        _warnung_zeichnen(ziel, a, m, alter)
    for a in schlaege:
        if not a.gezuendet:
            atombombe.zeichnen(ziel, a, _alter(g, a), ecke)


def _rand_glut(groesse) -> pygame.Surface:
    """Ein Rahmen aus Glut fuer den Bildrand, nach innen auslaufend."""
    s = _WARN.get(("glut", groesse))
    if s is None:
        breite, hoehe = groesse
        s = pygame.Surface(groesse, pygame.SRCALPHA)
        tief = max(12, min(breite, hoehe) // 7)
        for i in range(tief, -1, -1):
            f = (1.0 - i / float(tief)) ** 2.4
            pygame.draw.rect(s, _misch(_BERNSTEIN, _GLUTROT, 0.4 + 0.6 * f) + (int(255 * f),),
                             (i, i, breite - 2 * i, hoehe - 2 * i), 1)
        _WARN[("glut", groesse)] = s
    return s


def drin_zeichnen(g, ziel) -> None:
    """Wer im Kreis steht, sieht den Rand des Bildes gluehen - je naeher der
    Einschlag, desto heller und schneller (seit 0.34.231). So weiss man es,
    auch wenn man die Kante des Kreises nicht sieht."""
    ich = getattr(g, "ich", None)
    if ich is None:
        return
    W = K.ATOMWARNUNG
    staerke = 0.0
    for a in getattr(g, "atomschlaege", ()):
        if a.gezuendet or ich.pos.distance_to(a.pos) > K.ATOMSCHLAG["radius"]:
            continue
        alter = _alter(g, a)
        fort = max(0.0, min(1.0, alter / K.ATOMSCHLAG["vorlauf"]))
        puls = 0.5 + 0.5 * math.sin(alter * (3.0 + 9.0 * fort))
        klein, gross = W["rand_glut"]
        staerke = max(staerke, (klein + (gross - klein) * fort) * (0.7 + 0.3 * puls))
    if staerke <= 0.0:
        return
    glut = _rand_glut(ziel.get_size())
    glut.set_alpha(int(staerke))
    ziel.blit(glut, (0, 0))


def blitz_zeichnen(g, ziel) -> None:
    """Der weisse Blitz ueber dem ganzen Bild: je naeher man war, desto
    laenger. Er haengt am Alter des Pilzes, nicht an der Uhr der Welt: die
    stand beim Gast bis 0.34.227 still, und das Bild blieb weiss."""
    drin_zeichnen(g, ziel)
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
    # Ein schmales Band, Streifen fuer Streifen aufgelegt (seit 0.34.248): es ist
    # ueberall dieselbe Farbe. Eine Flaeche in Bildgroesse musste jedes Bild neu
    # angelegt, gefuellt und ganz aus dem Speicher geholt werden.
    breite, hoehe = ziel.get_size()
    band = 16
    schleier = pygame.Surface((breite, band))
    # Wer in den Optionen BLENDUNG auf SCHWARZ hat, vertraegt kein grelles Bild.
    opt = getattr(getattr(g, "app", None), "opt", None)
    schwarz = opt is not None and opt["blendung"] == "schwarz"
    schleier.fill((0, 0, 0) if schwarz else (255, 250, 235))
    schleier.set_alpha(int(255 * hell * hell))
    ziel.blits([(schleier, (0, y)) for y in range(0, hoehe, band)], False)
