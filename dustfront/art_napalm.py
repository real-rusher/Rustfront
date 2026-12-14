"""
DUSTFRONT - Das Bild des Napalms (seit 0.34.213)
================================================

Gewuenscht: "eine wirklich hochwertige Textur fuer Napalm, die auch zum
restlichen Spiel passt". Vorher war Napalm dasselbe Dichtefeld wie ein
Molotow, nur roeter und mit dunklem Rand - ein Feuerfleck.

Napalm ist klebriges Gel, das brennt. Darum hier in Schichten, alle im
Raster des Feuers (K.FEUER napalm_bild korn) und mit dem Licht von oben
links wie die Kacheln:

1. **Lache aus Teer.** Eine hingeklatschte Form, in eine Richtung gezogen,
   mit Spritzern und Tropfenspuren ringsum. Schwarz, an den Kanten zum
   Licht ein oeliger Glanz, zur Gegenseite dunkler; darum ein Hauch Russ.
2. **Brennendes Gel.** Innen liegt jede Stelle auf einer Hitzestufe und
   einer Wellenlage. Wie hell sie ist, sagt die Palette - und die wechselt
   je Bild (Palettenwechsel wie in alten Pixelspielen): das Gel wallt in
   Wellen auf, ohne dass je Bild eine Stelle neu gerechnet wird. Wo es
   gerade nicht lodert, glimmt es dunkel.
3. **Blasen**, die wachsen und aufgehen.
4. **Flammenzungen**, die nach oben schlagen (oben ist im Spiel die Hoehe,
   wie bei Funken und Rauch), hell am Fuss, rot an der Spitze.
5. **Schein**: warmes Licht auf dem Boden ringsum, addiert.

Alles haengt an der Kennung und der Lage des Feuers, nicht am Zufall des
Rechners: Gastgeber und Gast sehen dasselbe, ohne dass etwas uebertragen
wird. Die Form wird einmal je Feuer gerechnet (mit pygame in C:
smoothscale fuer das Rauschen, Bytes fuer die Bilder), je Bild nur die
Palette, die Blasen und die Zungen.
"""

from __future__ import annotations

import math
import random

import pygame

from . import config as K

_VORLAGEN: dict = {}     # Kennung -> Vorlage (Form, Teer, Gel, Zungen)
_BILDER: dict = {}       # Kennung -> (Schluessel, Bild, Ecke)
_SCHEIN: dict = {}       # (Radius, Stufe) -> Bild


def _zahl(ix: int, iy: int, saat: int) -> float:
    """Eine feste Zahl zwischen 0 und 1 (wie entities._zufall)."""
    h = (ix * 374761393) ^ (iy * 668265263) ^ (saat * 2246822519)
    h = (h ^ (h >> 13)) * 1274126177
    return ((h ^ (h >> 16)) & 0xFFFF) / 65535.0


def _rauschen(breite: int, masche: float, saat: int, ox: int, oy: int) -> list:
    """Glattes Rauschen (0..1) auf breite x breite Bildpunkten: ein grobes
    Zufallsgitter, von smoothscale weich vergroessert. `ox`, `oy`: wo das
    Gitter in der Welt liegt - so haengt es an der Stelle."""
    n = max(2, int(breite / max(1.0, masche)) + 2)
    klein = pygame.Surface((n, n))
    for gy in range(n):
        for gx in range(n):
            v = int(_zahl(ox + gx, oy + gy, saat) * 255)
            klein.set_at((gx, gy), (v, v, v))
    # Etwas groesser vergroessern und die Mitte nehmen: smoothscale laesst
    # den aeussersten Rand sonst hart.
    rand = max(1, int(breite / n))
    gross = pygame.transform.smoothscale(klein, (breite + 2 * rand, breite + 2 * rand))
    roh = pygame.image.tobytes(gross.subsurface((rand, rand, breite, breite)), "RGB")
    return [roh[i] / 255.0 for i in range(0, len(roh), 3)]


def _farbe(e: float, nb: dict) -> tuple:
    """Die Farbe einer Stelle mit der Hitze `e` (unter 0: Glut)."""
    if e <= 0.0:
        return nb["glut"][1] if e > -0.16 else nb["glut"][0]
    for bis, ton in nb["rampe"]:
        if e < bis:
            return ton
    return nb["rampe"][-1][1]


class _Vorlage:
    """Was an einem Napalmfeuer fest ist: Form, Teer, Gel-Stufen,
    Blasen und Zungen. Einmal je Feuer."""

    def __init__(self, brand, korn: int) -> None:
        nb = K.FEUER["napalm_bild"]
        saat = int(getattr(brand, "_saat", 0)) ^ (int(brand.kennung) * 7919)
        rnd = random.Random(saat)
        r = max(8.0, float(brand.radius))
        spanne = r * nb["spanne"]
        self.korn = korn
        self.oben = nb["zungen_hoehe"][1] + 1          # Platz fuer die Zungen
        self.x0 = int((brand.pos.x - spanne) // korn) * korn
        self.y0 = int((brand.pos.y - spanne) // korn) * korn - self.oben * korn
        b = self.breite = max(4, int(spanne * 2 / korn) + 1)
        h = self.hoehe = b + self.oben
        ox, oy = int(self.x0 // korn), int(self.y0 // korn)
        form = _rauschen(b, nb["gitter"][0] / korn, saat, ox, oy)
        hitze = _rauschen(b, nb["gitter"][1] / korn, saat + 1, ox, oy)
        welle = _rauschen(b, nb["gitter"][2] / korn, saat + 2, ox, oy)
        # Eine zweite, feinere Lage fuer den Rand: mit nur einer wird er
        # eckig (smoothscale verbindet die Gitterpunkte gerade).
        fein = _rauschen(b, nb["gitter"][0] * 0.4 / korn, saat + 3, ox, oy)

        # Hingeklatscht: in eine Richtung gezogen.
        richtung = rnd.uniform(0.0, math.tau)
        c, s = math.cos(richtung), math.sin(richtung)
        streck = rnd.uniform(*nb["streckung"])
        # Lappen: die Lache laeuft in ein paar Zungen aus, wie hingeklatscht.
        lappen = [(rnd.randint(3, 7), rnd.uniform(0.0, math.tau), rnd.uniform(0.08, 0.2))
                  for _ in range(2)]
        mx = (brand.pos.x - self.x0) / korn
        my = (brand.pos.y - self.y0) / korn - self.oben
        rz = r / korn
        # Spritzer: meist in Zugrichtung (vorn und hinten), einige irgendwohin;
        # manche ziehen eine Tropfenspur zur Lache hin.
        tropfen = []
        for _ in range(rnd.randint(*nb["spritzer"])):
            if rnd.random() < 0.65:
                a = richtung + (0.0 if rnd.random() < 0.5 else math.pi) + rnd.gauss(0.0, 0.45)
            else:
                a = rnd.uniform(0.0, math.tau)
            weit = rnd.uniform(*nb["spritzer_weite"]) * rz
            gross = rnd.uniform(*nb["spritzer_gross"])
            tropfen.append((mx + math.cos(a) * weit, my + math.sin(a) * weit, gross))
            if rnd.random() < 0.5:
                for j in range(1, rnd.randint(2, 4)):
                    w2 = weit * (1.0 - 0.12 * j)
                    tropfen.append((mx + math.cos(a) * w2, my + math.sin(a) * w2,
                                    max(0.6, gross * (1.0 - 0.28 * j))))

        dichte = [-1.0] * (b * b)
        for gy in range(b):
            for gx in range(b):
                dx = (gx + 0.5 - mx) / rz
                dy = (gy + 0.5 - my) / rz
                entlang = (dx * c + dy * s) / streck
                quer = (-dx * s + dy * c) * (0.5 + 0.5 * streck)
                i = gy * b + gx
                winkel = math.atan2(dy, dx)
                lappig = sum(st * math.sin(k * winkel + ph) for k, ph, st in lappen)
                dichte[i] = (1.0 - (entlang * entlang + quer * quer) + lappig
                             + 0.42 * (form[i] - 0.5) + 0.3 * (fein[i] - 0.5))
        for tx, ty, gross in tropfen:
            for gy in range(max(0, int(ty - gross) - 1), min(b, int(ty + gross) + 2)):
                for gx in range(max(0, int(tx - gross) - 1), min(b, int(tx + gross) + 2)):
                    d2 = ((gx + 0.5 - tx) ** 2 + (gy + 0.5 - ty) ** 2) / (gross * gross)
                    if d2 < 1.0:
                        i = gy * b + gx
                        dichte[i] = max(dichte[i], (1.0 - d2) * 0.55 + 0.1 * (form[i] - 0.5))
        self.dichte = dichte

        # Teer: Lache, Glanz zum Licht (oben links), dunkel zur Gegenseite,
        # Russ ringsum.
        teer = bytearray(b * h * 4)
        versatz = self.oben * b
        drin = [d > 0.0 for d in dichte]
        for gy in range(b):
            for gx in range(b):
                i = gy * b + gx
                o = (versatz + i) * 4
                d = dichte[i]
                if not drin[i]:
                    if d > -nb["russ_weite"]:
                        teer[o:o + 4] = bytes((*nb["russ"], int(nb["russ_deckung"] * (1.0 + d / nb["russ_weite"]))))
                    continue
                ol = drin[i - b - 1] if gx > 0 and gy > 0 else False
                o1 = drin[i - b] if gy > 0 else False
                l1 = drin[i - 1] if gx > 0 else False
                ur = drin[i + b + 1] if gx < b - 1 and gy < b - 1 else False
                u1 = drin[i + b] if gy < b - 1 else False
                r1 = drin[i + 1] if gx < b - 1 else False
                ton = nb["teer"]
                if not (ol and o1 and l1):
                    ton = nb["glanz"]                    # Kante zum Licht
                elif not (ur and u1 and r1):
                    ton = nb["teer_rand"]                # Kante im Schatten
                elif hitze[i] > nb["glanz_ab"] and gx > 0 and gy > 0 \
                        and hitze[i - b - 1] < hitze[i] - 0.02:
                    # Oeliger Glanz auf der Lache: wo die Oberflaeche zum Licht kippt.
                    ton = nb["glanz_hell"] if hitze[i] > nb["glanz_ab"] + 0.12 else nb["glanz"]
                teer[o:o + 4] = bytes((*ton, nb["teer_deckung"]))
        self.teer = pygame.image.frombytes(bytes(teer), (b, h), "RGBA")

        # Gel: je Stelle Hitzestufe und Wellenlage -> Farbnummer (0 leer).
        stufen, phasen = nb["stufen"], nb["phasen"]
        roh = [0.0] * (b * b)
        for i in range(b * b):
            d = dichte[i]
            if d > nb["rand"]:
                roh[i] = (d - nb["rand"]) * (0.45 + 0.9 * hitze[i])
        hoechst = max(roh) or 1.0
        gel = bytearray(b * h)
        self.heiss = []
        for i in range(b * b):
            if roh[i] <= 0.0:
                continue
            w = roh[i] / hoechst
            stufe = min(stufen - 1, int(w * stufen))
            lage = int(welle[i] * phasen * 2.0) % phasen
            gel[versatz + i] = 1 + stufe * phasen + lage
            if w > 0.35:
                self.heiss.append((i % b, i // b, w))
        self.gel = pygame.image.frombytes(bytes(gel), (b, h), "P")
        self.gel.set_colorkey(0)
        self.palette = [(255, 0, 255)] * 256

        # Blasen: im Gel, je eigener Takt.
        gel_zahl = sum(1 for x in gel if x)
        self.blasen = []
        stellen = [(i % b, i // b) for i in range(b * b) if roh[i] > 0.0]
        for _ in range(int(gel_zahl * nb["blasen"]) + 1):
            if not stellen:
                break
            x, y = stellen[rnd.randrange(len(stellen))]
            self.blasen.append((x, y + self.oben, rnd.uniform(*nb["blasen_takt"]), rnd.random()))

        # Zungen: an heissen Stellen, nicht zu dicht.
        self.zungen = []
        abstand = nb["zungen_abstand"]
        # Gemischt, nicht nach Hitze sortiert: sonst stehen sie im Kern wie
        # ein Raster aus Kerzen.
        kandidaten = list(self.heiss)
        rnd.shuffle(kandidaten)
        zahl = max(3, int(len(self.heiss) * nb["zungen"]))
        for x, y, w in kandidaten:
            if len(self.zungen) >= zahl:
                break
            if rnd.random() > w * w:
                continue
            # Ein paar grosse, mehr kleine.
            w = w * (1.0 if rnd.random() < 0.3 else rnd.uniform(0.35, 0.7))
            if any(abs(x - zx) < abstand and abs(y + self.oben - zy) < abstand for zx, zy, *_r in self.zungen):
                continue
            self.zungen.append((x, y + self.oben, w, rnd.uniform(0.0, math.tau),
                                rnd.uniform(1.6, 3.2), rnd.uniform(0.9, 2.0)))

    def bild(self, zeit: float, staerke: float, kennung: int) -> pygame.Surface:
        """Das Feuer (Gel, Blasen, Zungen) zur Zeit `zeit` in Bildpunkten,
        noch nicht vergroessert - ohne den Teer: den zeichnet der Renderer
        vorher fuer alle Napalmfeuer, sonst laege der Rand der einen Lache
        ueber dem Feuer der naechsten."""
        nb = K.FEUER["napalm_bild"]
        stufen, phasen = nb["stufen"], nb["phasen"]
        takt = int(zeit / nb["takt"])
        # Die Schwelle wandert (wie beim Feuer, aus Kennung und Takt): mal
        # lodert mehr, mal weniger - auf jedem Rechner gleich.
        zunge = ((kennung * 2654435761 + takt * 40503) % 1000) / 1000.0
        lo, hi = nb["schwelle"]
        schwelle = lo + (hi - lo) * zunge
        glut = max(0.0, staerke) ** 0.7
        pal = self.palette
        for lage in range(phasen):
            welle = nb["wellen"] * math.sin(math.tau * (zeit * nb["wellen_tempo"] + lage / phasen))
            for stufe in range(stufen):
                e = ((stufe + 0.5) / stufen) * glut + welle * glut - schwelle
                pal[1 + stufe * phasen + lage] = _farbe(e, nb)
        self.gel.set_palette(pal)
        bild = pygame.Surface((self.breite, self.hoehe), pygame.SRCALPHA)
        bild.blit(self.gel, (0, 0))
        # Blasen: wachsen, werden heller, gehen auf.
        for x, y, dauer, versatz in self.blasen:
            t = ((zeit / dauer) + versatz) % 1.0
            if t < 0.45 or glut < 0.2:
                continue
            if t > 0.92:
                bild.set_at((x, y), nb["zungen_toene"][0])           # sie geht auf
                continue
            rand, kern = nb["glut"][1], nb["rampe"][4][1] if t > 0.7 else nb["rampe"][3][1]
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                if 0 <= x + dx < self.breite and 0 <= y + dy < self.hoehe:
                    bild.set_at((x + dx, y + dy), rand)
            bild.set_at((x, y), kern)
        # Zungen: schlagen nach oben, flackern, wiegen sich.
        toene = nb["zungen_toene"]
        hmin, hmax = nb["zungen_hoehe"]
        letzte = len(toene) - 1
        for x, y, w, phase, tempo, wiegen in self.zungen:
            hoch = (hmin + (hmax - hmin) * w) * (0.55 + 0.45 * abs(math.sin(zeit * tempo + phase))) * glut
            n = int(hoch + 0.5)
            for k in range(n):
                anteil = k / max(1, n)
                yy = y - k
                if yy < 0:
                    break
                # Unten breit (drei Bildpunkte), oben eine Spitze, die sich
                # wiegt; innen heller als am Rand.
                seite = int(round(math.sin(zeit * wiegen * 2.0 + phase + k * 0.7) * anteil * 1.4))
                breit = 1 if anteil < 0.34 else 0
                stufe = min(letzte, 1 + int(anteil * letzte))
                deck = 255 if anteil < 0.7 else 200
                for dx in range(-breit - 1, breit + 2):
                    xx = x + seite + dx
                    if not 0 <= xx < self.breite:
                        continue
                    if abs(dx) > breit:
                        # Der Saum: ein dunkler Rand macht die Zunge lesbar,
                        # auch vor hellem Gel.
                        if anteil < 0.85:
                            bild.set_at((xx, yy), (*nb["zungen_rand"], 210))
                        continue
                    ton = toene[min(letzte, stufe + (1 if dx else 0))]
                    if dx == 0 and k == 0:
                        ton = toene[0]                  # der heisse Fuss
                    bild.set_at((xx, yy), (*ton, deck))
            if 0 < n and 0 <= y - n < self.hoehe and 0 <= x + seite < self.breite:
                bild.set_at((x + seite, y - n), (*nb["zungen_rand"], 160))   # die Spitze
        return bild


def vorlage(brand, korn: int) -> _Vorlage:
    v = _VORLAGEN.get(brand.kennung)
    if v is None or v.korn != korn:
        if len(_VORLAGEN) > 160:
            _VORLAGEN.clear()
            _BILDER.clear()
        v = _VORLAGEN[brand.kennung] = _Vorlage(brand, korn)
    return v


def _deckung(brand, eigene_ebene: bool) -> float:
    return min(1.0, brand.staerke * 3.0) * (1.0 if eigene_ebene else 0.65)


def teer(brand, eigene_ebene: bool = True):
    """(Bild, Weltecke) der Lache: Teer, Glanz, Russ - fest, einmal
    vergroessert. Der Renderer zeichnet sie fuer alle Napalmfeuer zuerst."""
    nb = K.FEUER["napalm_bild"]
    korn = nb["korn"]
    v = vorlage(brand, korn)
    gross = v.__dict__.get("teer_gross")
    if gross is None:
        gross = v.teer_gross = pygame.transform.scale(v.teer, (v.breite * korn, v.hoehe * korn))
    deckung = _deckung(brand, eigene_ebene)
    # 255 statt None: None schaltet bei einem Bild mit eigener Deckkraft das
    # Mischen ab, der Teer kaeme als schwarzes Viereck.
    gross.set_alpha(255 if deckung >= 0.999 else int(255 * deckung))
    return gross, (v.x0, v.y0)


def bild(brand, zeit: float, eigene_ebene: bool = True):
    """(Bild, Weltecke) des brennenden Gels mit Blasen und Zungen, gemerkt
    je Takt."""
    nb = K.FEUER["napalm_bild"]
    korn = nb["korn"]
    takt = int(zeit / nb["takt"])
    schluessel = (takt, round(brand.staerke, 2), eigene_ebene)
    hit = _BILDER.get(brand.kennung)
    if hit is not None and hit[0] == schluessel:
        return hit[1], hit[2]
    v = vorlage(brand, korn)
    klein = v.bild(takt * nb["takt"], brand.staerke, brand.kennung)
    gross = pygame.transform.scale(klein, (v.breite * korn, v.hoehe * korn))
    deckung = _deckung(brand, eigene_ebene)
    if deckung < 0.999:
        gross.set_alpha(int(255 * deckung))
    _BILDER[brand.kennung] = (schluessel, gross, (v.x0, v.y0))
    return gross, (v.x0, v.y0)


def schein(brand, zeit: float):
    """(Bild, Weltecke) des Lichts auf dem Boden - zum Addieren
    (BLEND_RGB_ADD); None, wenn es zu schwach ist."""
    nb = K.FEUER["napalm_bild"]
    takt = int(zeit / nb["takt"])
    flackern = 0.82 + 0.18 * (((brand.kennung * 2654435761 + takt * 40503) % 1000) / 1000.0)
    stufe = int(brand.staerke * flackern * nb["schein_stufen"] + 0.5)
    if stufe <= 0:
        return None
    r = int(brand.radius * nb["schein_weite"] / 8.0 + 0.5) * 8
    s = _SCHEIN.get((r, stufe))
    if s is None:
        n = 24
        klein = pygame.Surface((n, n))
        for gy in range(n):
            for gx in range(n):
                u = math.hypot(gx + 0.5 - n / 2, gy + 0.5 - n / 2) / (n / 2)
                a = max(0.0, 1.0 - u) ** 1.6 * stufe / nb["schein_stufen"]
                klein.set_at((gx, gy), tuple(int(c * a) for c in nb["schein"]))
        s = _SCHEIN[(r, stufe)] = pygame.transform.smoothscale(klein, (2 * r, 2 * r))
    return s, (brand.pos.x - r, brand.pos.y - r)
