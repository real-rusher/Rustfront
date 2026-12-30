"""
DUSTFRONT - Das Lagerfeuer der Zwischensequenzen (seit 0.34.260)
================================================================

Gewuenscht: "Mach mal bitte alle Lagerfeuer komplett neu". Vorher waren es
drei braune Striche und fuenfzehn Kreise, die sich drehten.

Drei Teile, weil jeder an anderer Stelle ins Bild gehoert:

* **Die Feuerstelle** (`feuerstelle`): Steinring, Asche, verkohlte Scheite. Ein
  Dekal am Boden - Figuren stehen davor, das Licht faellt darauf.
* **Das Licht** (`_licht`): waermer statt nur heller, und wer am Feuer steht,
  wirft einen Schatten nach aussen. Kommt in die Lichtkarte der Regie.
* **Flammen, Glut, Funken** (`_flammen`): leuchten selbst, also zuletzt.

Alles in Weltpixeln gemalt und dann vergroessert: so sind die Bildpunkte des
Feuers so gross wie die der Figuren daneben.
"""

from __future__ import annotations

import math
import random

import pygame

from . import config as K

V = pygame.Vector2

# Das Feld der Flammen in Weltpixeln, und wo darin die Mitte der Glut liegt.
_BREIT, _HOCH = 46, 66
_FUSS = (23, 50)
_STELLE = (76, 68)                       # Groesse der Feuerstelle
# Die Lichtkarte entsteht klein und wird weich vergroessert: das spart Zeit,
# und die Schatten bekommen von selbst weiche Raender.
_KLEIN = 4

_MERK: dict = {}


def _heller(farbe, d: float) -> tuple:
    return tuple(max(0, min(255, int(c + d))) for c in farbe)


# ── Die Feuerstelle ─────────────────────────────────────────────────

def _scheit(s, rnd, a, b, dick: int) -> None:
    """Ein Rundholz von aussen `a` nach innen `b`: Schnittflaeche aussen,
    Rinde mit Licht von oben, zur Glut hin verkohlt."""
    a, b = V(a), V(b)
    pygame.draw.line(s, (18, 12, 10), a, b, dick + 2)
    lang = (b - a).length()
    laengs = (b - a) / lang
    quer = V(-laengs.y, laengs.x)
    if quer.y > 0:
        quer = -quer                     # zeigt nach oben, dorther kommt das Licht
    rinde = _heller((86, 68, 56), rnd.uniform(-12, 10))
    for i in range(int(lang * 2)):
        f = i / (lang * 2)
        kohle = max(0.0, min(1.0, (f - 0.38) / 0.3))
        for j in range(-dick, dick + 1):
            h = j / float(dick)
            grund = [c * (1 - kohle) + d * kohle for c, d in zip(rinde, (34, 27, 27))]
            p = a + laengs * (lang * f) + quer * (h * (dick - 1) / 2.0)
            s.set_at((int(p.x), int(p.y)), _heller(grund, h * 24 * (1 - 0.6 * kohle) + rnd.choice((-9, 0, 0, 5))))
    p = V(int(a.x), int(a.y))
    # Die Schnittflaeche steht schraeg zum Betrachter: schmal in Laufrichtung.
    for i in range(-dick, dick + 1):
        for j in range(-dick, dick + 1):
            h, l = i / 2.0, j / 2.0
            d = math.hypot(h / (dick / 2.0), l / (dick / 3.4))
            if d <= 1.0:
                q = p + quer * h + laengs * l
                s.set_at((int(round(q.x)), int(round(q.y))), (146, 122, 92) if d > 0.45 else (108, 88, 66))


def _stein(s, rnd, x: float, y: float, r: float) -> None:
    ton = rnd.choice(((124, 116, 108), (108, 102, 100), (138, 126, 112)))
    ecken = []
    for i in range(8):
        w = math.radians(i * 45 + rnd.uniform(-12, 12))
        weit = r * rnd.uniform(0.88, 1.12)
        ecken.append((x + math.cos(w) * weit * 1.12, y + math.sin(w) * weit * 0.92))
    pygame.draw.polygon(s, (16, 12, 12), [(px + (1 if px > x else -1), py + (1.6 if py > y else -1))
                                          for px, py in ecken])
    pygame.draw.polygon(s, _heller(ton, -42), ecken)
    # Oberseite: etwas hoeher und kleiner, darunter bleibt die Front dunkel.
    pygame.draw.polygon(s, ton, [(x + (px - x) * 0.86, y - 1 + (py - y) * 0.74) for px, py in ecken])
    pygame.draw.polygon(s, _heller(ton, 26), [(x - 0.6 + (px - x) * 0.45, y - 1.8 + (py - y) * 0.38) for px, py in ecken])


def feuerstelle() -> pygame.Surface:
    """Russ, Asche, Steinring und Scheite, von oben gesehen. Einmal gemalt."""
    s = _MERK.get("stelle")
    if s is not None:
        return s
    k = K.LAGERFEUER["gross"]            # verkleinert wird die Form, nicht das Bild: die Bildpunkte bleiben gleich gross
    rnd = random.Random(1207)
    s = pygame.Surface(_STELLE, pygame.SRCALPHA)
    mx, my = _STELLE[0] / 2.0, _STELLE[1] / 2.0
    for y in range(_STELLE[1]):
        for x in range(_STELLE[0]):
            d = math.hypot((x - mx) / 1.06, (y - my) / 0.94) / k
            # Russ, nach aussen in Flocken aufgeloest statt mit glattem Rand.
            if d < 17 or rnd.random() < 1.0 - (d - 17) / 13.0:
                s.set_at((x, y), (22, 16, 14, int(150 * max(0.25, min(1.0, 1.7 - d / 17.0)))))
            if d < 13.5:
                asche = rnd.choice(((58, 52, 50), (70, 64, 60), (46, 40, 39), (88, 82, 78)))
                s.set_at((x, y), asche if d > 7 else _heller(asche, -20))
    zahl = 11
    steine = []
    for i in range(zahl):
        w = math.radians(i * 360.0 / zahl + rnd.uniform(-5, 5))
        steine.append((my + math.sin(w) * 14.6 * k, mx + math.cos(w) * 16.4 * k, rnd.uniform(3.2, 4.3) * k))
    steine.sort()
    for y, x, r in steine:
        _stein(s, rnd, x, y, r)
    # Die Scheite liegen auf dem Ring auf und ragen ein Stueck heraus.
    for w, weit in ((258, 18), (203, 23), (-27, 22), (146, 22), (40, 23)):
        a = V(mx, my) + V(weit * k, 0).rotate(w).elementwise() * V(1.0, 0.9)
        _scheit(s, rnd, a, V(mx, my - 2 * k) + V(2 * k, 0).rotate(w), max(3, int(round(5 * k))))
    _MERK["stelle"] = s
    return s


# ── Flammen, Glut, Funken ───────────────────────────────────────────

def _fleck(r: float, wert: int) -> pygame.Surface:
    """Hitze als Rotwert, in der Mitte am groessten (wie beim Flammenwerfer)."""
    rq = max(2, int(round(r * 2)))
    s = _MERK.get((rq, wert))
    if s is None:
        rr = rq / 2.0
        m, n = int(math.ceil(rr)), int(math.ceil(rr * 1.7))
        s = pygame.Surface((2 * m + 1, 2 * n + 1))
        for y in range(2 * n + 1):
            for x in range(2 * m + 1):
                # Nach oben laenger als breit und oben spitz: eine Zunge, kein Ball.
                dy = (y - n) / 1.7
                breiter = 1.0 if dy > 0 else 1.0 + 0.55 * -dy / rr
                q = 1.0 - (((x - m) * breiter) ** 2 + dy * dy) / (rr * rr)
                if q > 0.0:
                    s.set_at((x, y), (min(255, int(q * wert)), 0, 0))
        _MERK[(rq, wert)] = s
    return s


def flammenbild(t: float) -> pygame.Surface:
    """Die Flammen zur Zeit `t`: Ballen steigen aus der Glut, werden schmaler
    und kuehler; wo sich ihre Hitze addiert, ist es heller."""
    f = K.LAGERFEUER
    k = f["gross"]
    hitze = pygame.Surface((_BREIT, _HOCH))
    fx, fy = _FUSS
    zahl = f["ballen"]
    for i in range(zahl):
        # Der goldene Schnitt verteilt sie immer gleichmaessig ueber die Hoehe;
        # mit eigenem Tempo je Ballen faellt das Feuer ab und zu in sich zusammen.
        lauf = t * f["steigt"] + i * 0.618034
        runde, alt = math.floor(lauf), lauf % 1.0
        # Je Umlauf ein anderer Ort, aber fuer dieselbe Zeit immer derselbe.
        wurf = math.sin(i * 12.9898 + runde * 78.233) * 43758.5453
        neben = (wurf - math.floor(wurf) - 0.5) * 2.0
        # Jeder dritte Ballen steigt hoeher: das sind die Zungen.
        hoehe = f["hoehe"] * (1.0 - 0.5 * abs(neben)) * (1.15 if i % 3 == 0 else 0.72)
        x = fx + k * (neben * 10.0 * (1.0 - 0.6 * alt) + math.sin(t * 7.1 - alt * 6.0 + neben * 2.0) * 4.2 * alt)
        y = fy + k * ((1.0 - abs(neben)) * 2.5 - alt * hoehe)
        r = k * (5.6 * (1.0 - alt) ** 0.8 * min(1.0, 0.5 + alt * 4.0) + 0.8)
        bild = _fleck(r, int(f["hitze"] * (1.0 - 0.5 * alt)) // 6 * 6)
        hitze.blit(bild, (int(round(x)) - bild.get_width() // 2, int(round(y)) - bild.get_height() // 2),
                   special_flags=pygame.BLEND_RGB_ADD)
    aus = pygame.Surface((_BREIT, _HOCH), pygame.SRCALPHA)
    for ab, farbe in f["stufen"]:
        maske = pygame.mask.from_threshold(hitze, (255, 0, 0, 255), (256 - ab, 1, 1, 255))
        maske.to_surface(aus, setcolor=farbe, unsetcolor=None)
    return aus


def _schein() -> pygame.Surface:
    """Ein runder Verlauf von Weiss nach Schwarz, 128 x 128."""
    s = _MERK.get("schein")
    if s is None:
        s = pygame.Surface((128, 128))
        for i in range(64, 0, -1):
            c = int(255 * (1.0 - i / 64.0) ** 1.35)
            pygame.draw.circle(s, (c, c, c), (64, 64), i)
        _MERK["schein"] = s
    return s


def _zuckt(t: float) -> float:
    """Wie hell es gerade brennt, um 1 herum. Ruhig: es soll nicht blinken."""
    return 1.0 + 0.045 * math.sin(t * 7.3) + 0.035 * math.sin(t * 12.7 + 1.0) + 0.025 * math.sin(t * 21.1)


class Lagerfeuer:
    """Ein brennendes Feuer bei `m` (Weltpixel) fuer den Rest der Szene."""

    def __init__(self, r, m) -> None:
        self.m = V(m)
        rnd = random.Random(77)
        self.glut = [(rnd.gauss(0, 5.0), rnd.gauss(0, 3.6) + 2, rnd.uniform(0, 6.28), rnd.uniform(1.6, 3.6))
                     for _ in range(34)]
        self.funken = [(rnd.uniform(0, 1), rnd.uniform(0.30, 0.52), rnd.uniform(-7, 7), rnd.uniform(-16, 20),
                        rnd.uniform(46, 88), rnd.uniform(0, 6.28)) for _ in range(K.LAGERFEUER["funken"])]
        r.dekal(feuerstelle(), self.m)
        r.ton = K.LAGERFEUER["nacht"]
        r.leuchten.append(self._licht)
        r.malen.append(self._flammen)
        r.qualm(self.m + V(0, -6), 60.0, "grau", dichte=2.6, gross=5.0, hoch=20.0, vorlauf=2.0)

    def _licht(self, karte, regie) -> None:
        f = K.LAGERFEUER
        t = regie.t
        zoom = max(0.35, regie.b.kamera.zoom)
        breit, hoch = K.GAME_W // _KLEIN, K.GAME_H // _KLEIN
        p = regie.b.kamera.zu_bild(self.m) / _KLEIN
        weit = f["weit"] / zoom / _KLEIN * (0.97 + 0.03 * _zuckt(t))
        if not (-weit < p.x < breit + weit and -weit < p.y < hoch + weit):
            return
        klein = pygame.Surface((breit, hoch))
        schein = pygame.transform.smoothscale(_schein(), (int(2 * weit), int(2 * weit)))
        klein.blit(schein, (p.x - weit, p.y - weit))
        # Schatten: vom Feuer weg, hinter jedem, der daneben steht. Die Quelle
        # wandert mit den Flammen ein wenig, darum tanzen sie.
        quelle = self.m + V(math.sin(t * 5.7) + 0.6 * math.sin(t * 11.3), math.cos(t * 4.9)) * 1.3
        maske = pygame.Surface((breit, hoch))
        maske.fill((255, 255, 255))
        stuecke, zu_bild = 10, regie.b.kamera.zu_bild
        for w in regie.b.welt.wesen:
            if not getattr(w, "lebt", True) or getattr(w, "ebene", 0) != 0:
                continue
            weg = V(w.pos) - quelle
            d = weg.length()
            if not 20.0 < d < f["weit"]:
                continue
            weg /= d
            r = min(16.0, getattr(w, "radius", 9.0) * 0.8)
            quer = V(-weg.y, weg.x)
            vorn, lang = V(w.pos) + weg * r * 0.7, f["schatten"]
            # In Stuecken, von aussen nach innen: am Fuss am dunkelsten, zum
            # Ende hin holt das Licht den Schatten wieder ein.
            for i in range(stuecke, 0, -1):
                l = lang * i / stuecke
                b = r * (d + l) / d
                ecken = [zu_bild(e) / _KLEIN for e in (vorn + quer * r, vorn - quer * r, vorn + weg * l - quer * b,
                                                       vorn + weg * l + quer * b)]
                c = int(255 * (1.0 - f["schatten_tief"] * (1.0 - (i - 1) / stuecke)))
                pygame.draw.polygon(maske, (c, c, c), ecken)
        klein.blit(maske, (0, 0), special_flags=pygame.BLEND_RGB_MULT)
        hell = min(1.0, 0.89 * _zuckt(t))
        klein.fill(tuple(int(c * hell) for c in f["licht"]), special_flags=pygame.BLEND_RGB_MULT)
        karte.blit(pygame.transform.smoothscale(klein, (K.GAME_W, K.GAME_H)), (0, 0),
                   special_flags=pygame.BLEND_RGB_ADD)

    def _flammen(self, ziel, regie) -> None:
        f = K.LAGERFEUER
        t = regie.t
        k = f["gross"]
        p = regie.b.kamera.zu_bild(self.m)
        g = 1.0 / max(0.35, regie.b.kamera.zoom)
        punkt = max(1, int(round(g)))
        # Glut zwischen den Scheiten: jede Stelle atmet fuer sich.
        for x, y, ab, takt in self.glut:
            h = 0.5 + 0.5 * math.sin(t * takt + ab)
            ziel.fill((int(150 + 105 * h), int(40 + 90 * h), int(16 + 20 * h)),
                      (int(p.x + x * k * g), int(p.y + y * k * g), punkt, punkt))
        # Ein warmer Hof um die Flammen, dann sie selbst.
        hof = int(f["hof"] * k * g)
        warm = pygame.transform.scale(_schein(), (2 * hof, 2 * hof))
        warm.fill(tuple(int(c * 0.9 * _zuckt(t)) for c in f["hof_farbe"]), special_flags=pygame.BLEND_RGB_MULT)
        ziel.blit(warm, (p.x - hof, p.y - 10 * k * g - hof), special_flags=pygame.BLEND_RGB_ADD)
        bild = flammenbild(int(t * f["takt"]) / float(f["takt"]))
        ziel.blit(pygame.transform.scale(bild, (int(_BREIT * g), int(_HOCH * g))),
                  (int(p.x - _FUSS[0] * g), int(p.y - _FUSS[1] * g)))
        for ab, tempo, x0, zug, hoch, w in self.funken:
            alt = (t * tempo + ab) % 1.0
            if alt > 0.93:
                continue
            x = x0 * (1 - 0.5 * alt) + zug * alt * alt + math.sin(alt * 9 + w) * 3.0 * alt
            y = -8 - hoch * alt ** 0.85
            farbe = (255, 226, 140) if alt < 0.25 else (255, 160, 62) if alt < 0.6 else (190, 74, 34)
            d = punkt if alt < 0.7 else max(1, punkt - 1)
            ziel.fill(farbe, (int(p.x + x * k * g), int(p.y + y * k * g), d, d))
