"""
DUSTFRONT - was in den Szenen durch die Luft fliegt (seit 0.34.228)
===================================================================

Gewuenscht: "bestimmte Sachen wurden nicht angezeigt, wie zum Beispiel die
Raketen, die fliegen vom Werfer - da wurden einfach nur diese Explosionen
gezeigt". Darum gilt in den Szenen: was einschlaegt, sieht man vorher kommen.

* `Rakete`  - vom Rohr bis ins Ziel, mit Treibsatz, Rauchspur und Schatten.
* `Flieger` - ein Flugzeug hoch ueber dem Boden; getroffen qualmt es,
              trudelt und schlaegt auf.
* `Blaetter` - Flugblaetter, die herunterflattern und liegen bleiben.
* `Versinken` - ein Wagen geht im tiefen Wasser unter.

Alles hier wird von der Buehne in der Welt gemalt (Buehne._raketen_zeichnen),
also mit Zoom und unter dem Licht der Szene.
"""

from __future__ import annotations

import math
import random

import pygame

from . import config as K
from . import effekte

V = pygame.Vector2


def _schatten(ziel, x: float, y: float, breit: int, deckung: int) -> None:
    s = pygame.Surface((breit * 2, max(2, breit)), pygame.SRCALPHA)
    pygame.draw.ellipse(s, (10, 8, 6, deckung), s.get_rect())
    ziel.blit(s, (x - breit, y - breit // 2))


# ══════════════════════════════════════════════════════════════════
# Raketen
# ══════════════════════════════════════════════════════════════════

class Rakete:
    """Eine Rakete im Bogen von `von` nach `nach`. `hoch` ist der Scheitel in
    Pixeln: 0 ist ein flacher Schuss aus der Schulter, 200 kommt von oben."""

    def __init__(self, regie, von, nach, sek: float = 1.2, hoch: float = 0.0, ab: float = 14.0,
                 wucht: float = 1.0, danach=None, stumm: bool = False, bis: float = 0.0) -> None:
        self.regie = regie
        self.von, self.nach = V(von), V(nach)
        self.sek, self.hoch, self.ab, self.bis = sek, hoch, ab, bis
        self.wucht, self.danach, self.stumm = wucht, danach, stumm
        self.t = 0.0
        self._spur = 0.0
        self.lebt = True
        self.saat = int(self.von.x * 7 + self.nach.y * 13)
        if not stumm:
            regie.klang("werfer_start", 0.45)

    def punkt(self, q: float) -> tuple:
        """(x, y, z) bei q von 0 bis 1."""
        p = self.von + (self.nach - self.von) * q
        return p.x, p.y, self.ab * (1.0 - q) + self.bis * q + 4.0 * self.hoch * q * (1.0 - q)

    def _q(self, t: float) -> float:
        # Der Treibsatz schiebt noch: langsam los, schnell hinein.
        f = max(0.0, min(1.0, t / self.sek))
        return f * (0.45 + 0.55 * f)

    @property
    def pos(self) -> V:
        """Dort steht sie im Bild (fuer Kamera und Lichter)."""
        x, y, z = self.punkt(self._q(self.t))
        return V(x, y - z)

    def schritt(self, dt: float) -> None:
        self.t += dt
        self._spur += dt
        while self._spur >= 0.018:
            self._spur -= 0.018
            x, y, z = self.punkt(self._q(self.t - self._spur))
            self.saat += 1
            effekte.rauchspur(self.regie.b.welt, x, y, z, 0, self.saat)
            if self.saat % 2:
                r = self.regie.rnd
                effekte.rauch(self.regie.b.welt, r, x, y, z, 0, "weiss", 3, r.uniform(8, 12), r.uniform(1.0, 1.7),
                              vx=r.uniform(-9, 9), vy=r.uniform(-7, 7), vz=r.uniform(2, 10), zaeh=1.8)
        if self.t >= self.sek:
            self.lebt = False
            if self.wucht > 0.0:
                self.regie.b.welt.explosion(V(self.nach.x, self.nach.y - self.bis), 0, self.wucht, "einschlag")
                self.regie.beben(2.5 * self.wucht)
            if self.danach is not None:
                self.danach()

    def zeichnen(self, ziel, ecke) -> None:
        from .art_werfer import rakete, rakete_heck
        q = self._q(self.t)
        x, y, z = self.punkt(q)
        x2, y2, z2 = self.punkt(min(1.0, q + 0.02))
        gieren = math.degrees(math.atan2(y2 - y, x2 - x))
        kippen = -math.degrees(math.atan2(z2 - z, max(0.01, math.hypot(x2 - x, y2 - y))))
        sx, sy = x - ecke.x, y - ecke.y - z
        if not (-60 < sx < ziel.get_width() + 60 and -60 < sy < ziel.get_height() + 60):
            return
        _schatten(ziel, x - ecke.x, y - ecke.y, 3 + int(min(4, z / 60.0)), max(30, 110 - int(z * 0.25)))
        hx, hy = rakete_heck(gieren, kippen)
        fx, fy = int(sx + hx), int(sy + hy)
        flacker = 1 + int(self.t * 37.0 + self.saat) % 2
        schein = _schein(34 + 6 * flacker)
        ziel.blit(schein, (fx - schein.get_width() // 2, fy - schein.get_height() // 2),
                  special_flags=pygame.BLEND_RGB_ADD)
        # Die Flamme: ein Zug Kloetze gegen die Flugrichtung.
        weg = V(sx - fx, sy - fy)
        weg = weg.normalize() if weg.length_squared() > 0.1 else V(1, 0)
        for i in range(6 + 2 * flacker):
            c = ((255, 246, 214), (255, 220, 130), (255, 170, 70), (240, 110, 44), (190, 70, 36))[min(4, i)]
            d = max(2, 5 - i // 2)
            ziel.fill(c, (int(fx - weg.x * i * 2) - d // 2, int(fy - weg.y * i * 2) - d // 2, d, d))
        bild = rakete(gieren, kippen)
        # In der Totalen etwas groesser, sonst sieht man sie nicht.
        g = max(1.15, min(2.0, self.regie.b.kamera.zoom * 1.05))
        bild = pygame.transform.scale(bild, (int(bild.get_width() * g), int(bild.get_height() * g)))
        ziel.blit(bild, bild.get_rect(center=(int(sx), int(sy))))


_SCHEINE: dict = {}


def _schein(r: int) -> pygame.Surface:
    bild = _SCHEINE.get(r)
    if bild is None:
        bild = pygame.Surface((2 * r, 2 * r))
        for i in range(r, 0, -1):
            f = (1.0 - i / r) ** 2
            pygame.draw.circle(bild, (int(120 * f), int(70 * f), int(26 * f)), (r, r), i)
        _SCHEINE[r] = bild
    return bild


# ══════════════════════════════════════════════════════════════════
# Flugzeuge
# ══════════════════════════════════════════════════════════════════

_FLIEGER: dict = {}


def flieger_bild(team: int) -> pygame.Surface:
    """Ein alter Transporter mit zwei Propellern, von oben, Nase nach rechts:
    zusammengeflickt, mit ungleichen Blechen und dem Streifen der Seite."""
    bild = _FLIEGER.get(team)
    if bild is not None:
        return bild
    b, h = 124, 150
    s = pygame.Surface((b, h), pygame.SRCALPHA)
    mx, my = 70, h // 2
    kombi = K.TEAMS["kombi"][team] if 0 <= team < 2 else None
    seite = kombi["hud"] if kombi else K.C_TEAL
    rand, dunkel, mittel, hell = (30, 28, 28), (92, 88, 80), (128, 124, 112), (164, 160, 144)
    r = random.Random(5 + team)

    def flaeche(punkte, farbe, licht):
        p = [(mx + x, my + y) for x, y in punkte]
        pygame.draw.polygon(s, farbe, p)
        pygame.draw.polygon(s, rand, p, 1)
        if licht:
            pygame.draw.line(s, licht, p[0], p[1])
    # Leitwerk, Tragflaechen: vorn hell, hinten dunkel (die Sonne steht vorn).
    flaeche([(-46, -24), (-56, -24), (-60, -3), (-60, 3), (-56, 24), (-46, 24), (-42, 3), (-42, -3)], mittel, None)
    for v in (-1, 1):
        flaeche([(12, 8 * v), (6, 70 * v), (-6, 70 * v), (-16, 8 * v)], mittel, None)
        for i in range(9):                                       # Bleche, jedes etwas anders
            y0 = 10 + i * 7
            c = tuple(max(0, min(255, x + r.randint(-16, 14))) for x in mittel)
            pygame.draw.polygon(s, c, [(mx + 10 - i * 0.6, my + v * y0), (mx + 9 - i * 0.6, my + v * (y0 + 6)),
                                       (mx - 12 + i * 0.9, my + v * (y0 + 6)), (mx - 13 + i * 0.9, my + v * y0)])
        pygame.draw.line(s, hell, (mx + 11, my + 9 * v), (mx + 6, my + 69 * v))
        pygame.draw.line(s, dunkel, (mx - 14, my + 10 * v), (mx - 6, my + 69 * v), 2)
        pygame.draw.polygon(s, seite, [(mx + 6, my + 58 * v), (mx + 6, my + 64 * v), (mx - 6, my + 64 * v),
                                       (mx - 7, my + 58 * v)])
        # Triebwerk: Gondel vor der Kante, Ausdruck von Russ dahinter.
        pygame.draw.rect(s, rand, (mx - 8, my + 27 * v - 6, 33, 12))
        pygame.draw.rect(s, dunkel, (mx - 7, my + 27 * v - 5, 31, 10))
        pygame.draw.rect(s, hell, (mx - 4, my + 27 * v - 4, 24, 2))
        pygame.draw.rect(s, (44, 38, 34), (mx - 20, my + 27 * v - 2, 13, 4))
        pygame.draw.rect(s, rand, (mx + 24, my + 27 * v - 2, 4, 4))
    # Rumpf: rund, darum in der Mitte am hellsten.
    for i, c in ((9, rand), (8, dunkel), (6, mittel), (3, hell)):
        pygame.draw.polygon(s, c, [(mx - 58, my - i * 0.45), (mx - 20, my - i), (mx + 34, my - i), (mx + 48, my - i * 0.5),
                                   (mx + 48, my + i * 0.5), (mx + 34, my + i), (mx - 20, my + i),
                                   (mx - 58, my + i * 0.45)])
    pygame.draw.polygon(s, (44, 60, 70), [(mx + 36, my - 5), (mx + 43, my - 3), (mx + 43, my + 3), (mx + 36, my + 5)])
    pygame.draw.line(s, (130, 160, 172), (mx + 37, my - 4), (mx + 42, my - 2))
    for x in (-30, -8, 14):                                       # Flicken aus Rost
        pygame.draw.rect(s, (136, 82, 48), (mx + x, my - 5 + r.randint(0, 5), 8, 4))
    pygame.draw.line(s, rand, (mx - 60, my), (mx - 42, my), 2)     # Seitenflosse von oben
    _FLIEGER[team] = s
    return s


class Flieger:
    """Ein Flugzeug auf gerader Bahn, `hoch` Pixel ueber dem Boden."""

    def __init__(self, regie, von, nach, tempo: float = 170.0, hoch: float = 150.0, team: int = 1) -> None:
        self.regie, self.ort, self.nach = regie, V(von), V(nach)
        weg = self.nach - self.ort
        self.richtung = weg.normalize() if weg.length_squared() > 1.0 else V(1, 0)
        self.tempo, self.hoch, self.team = tempo, hoch, team
        self.winkel = math.degrees(math.atan2(self.richtung.y, self.richtung.x))
        self.t = 0.0
        self.lebt = True
        self.brennt = False
        self._fall = 0.0
        self._qualm = 0.0
        self.danach = None
        self._saat = random.Random(int(self.ort.x) + int(self.ort.y))

    @property
    def pos(self) -> V:
        return V(self.ort.x, self.ort.y - self.hoch)

    def getroffen(self, danach=None) -> None:
        """Ein Triebwerk brennt: er zieht Rauch, kippt weg und stuerzt ab."""
        self.brennt = True
        self.danach = danach
        effekte.knall(self.regie.b.welt, (self.ort.x, self.ort.y - self.hoch), 0, "klein")

    def schritt(self, dt: float) -> None:
        self.t += dt
        w = self.regie.b.welt
        if self.brennt:
            self._fall += dt
            self.winkel += 16.0 * dt * min(2.5, self._fall)
            self.richtung = V(1, 0).rotate(self.winkel)
            self.hoch -= (18.0 + 60.0 * self._fall) * dt
            self._qualm += dt
            while self._qualm > 0.022:
                self._qualm -= 0.022
                r = self._saat
                p = self.ort + V(-6, 27).rotate(self.winkel)
                effekte.rauch(w, r, p.x + r.uniform(-3, 3), p.y + r.uniform(-3, 3), self.hoch, 0, "schwarz", 4,
                              r.uniform(10, 15), r.uniform(1.6, 2.6), vx=r.uniform(-8, 8), vy=r.uniform(-6, 6),
                              vz=r.uniform(4, 16), zaeh=1.2)
                effekte.feuer(w, r, p.x, p.y, self.hoch, 0, 4, r.uniform(6, 9), 0.3)
            if self.hoch <= 4.0:
                self.lebt = False
                w.explosion(V(self.ort), 0, 1.7, "einschlag")
                self.regie.beben(6)
                self._wrack()
                if self.danach is not None:
                    self.danach()
                return
        self.ort += self.richtung * self.tempo * dt
        if not self.brennt and (self.nach - self.ort).dot(self.richtung) < 0.0:
            self.lebt = False

    def _wrack(self) -> None:
        """Was am Boden bleibt: drei verkohlte Stuecke und eine Rauchfahne."""
        bild = flieger_bild(self.team).copy()
        bild.fill((84, 72, 66), special_flags=pygame.BLEND_RGB_MULT)
        b, h = bild.get_size()
        vorn = V(1, 0).rotate(self.winkel)
        quer = V(0, 1).rotate(self.winkel)
        for (x, y, bb, hh), weg, dreh in (((0, h // 2 - 26, b, 52), V(0, 0), 0.0), ((b // 2 - 12, 0, 40, h // 2 - 26),
                                          vorn * -26 - quer * 54, 34.0),
                                          ((b // 2 - 12, h // 2 + 26, 40, h // 2 - 26), vorn * 22 + quer * 58, -48.0)):
            teil = pygame.transform.rotate(bild.subsurface((x, y, bb, hh)), -self.winkel + dreh)
            self.regie.dekal(teil, self.ort + weg)
        self.regie.qualm(self.ort + V(4, -6), 12.0, "schwarz", dichte=11.0, gross=15.0, hoch=8.0, glut=True)

    def zeichnen(self, ziel, ecke) -> None:
        # Hoch oben kleiner Schatten, weit weg; er kommt naeher, wenn er faellt.
        bild = flieger_bild(self.team)
        wk = -round(self.winkel / 3.0) * 3
        gedreht = pygame.transform.rotate(bild, wk)
        schl = ("schatten", self.team, wk % 360)
        sch = _FLIEGER.get(schl)
        if sch is None:
            sch = pygame.mask.from_surface(gedreht).to_surface(setcolor=(10, 8, 6, 78), unsetcolor=(0, 0, 0, 0))
            sch = pygame.transform.smoothscale(sch, (int(sch.get_width() * 0.8), int(sch.get_height() * 0.8)))
            _FLIEGER[schl] = sch
        p = self.ort - ecke
        ziel.blit(sch, sch.get_rect(center=(int(p.x + self.hoch * 0.16), int(p.y + self.hoch * 0.08))))
        m = V(p.x, p.y - self.hoch)
        ziel.blit(gedreht, gedreht.get_rect(center=(int(m.x), int(m.y))))
        # Die Propeller: helle Striche, die flackern.
        for v in (-1, 1):
            if self.brennt and v == 1:
                continue
            nabe = m + V(30, 27 * v).rotate(self.winkel)
            lang = 13 if int(self.t * 40) % 2 else 9
            quer = V(0, lang).rotate(self.winkel)
            pygame.draw.line(ziel, (206, 202, 190), nabe - quer, nabe + quer)


class Blaetter:
    """Flugblaetter: `zahl` helle Zettel, die sich im Fallen drehen."""

    FARBEN = ((236, 230, 208), (222, 214, 190), (240, 236, 222), (214, 180, 120))

    def __init__(self, regie, ort, zahl: int = 60, hoch: float = 140.0, breit: float = 120.0,
                 liegen: float = 8.0) -> None:
        r = regie.rnd
        self.lebt = True
        self.liegen = liegen
        self.t = 0.0
        # x, y, z, Fallen, Phase, Farbe
        self.alle = [[ort[0] + r.uniform(-breit, breit), ort[1] + r.uniform(-breit, breit) * 0.45,
                      hoch + r.uniform(-20, 40), r.uniform(20, 36), r.uniform(0, 6.3), r.choice(self.FARBEN)]
                     for _ in range(zahl)]

    def schritt(self, dt: float) -> None:
        self.t += dt
        fliegt = False
        for b in self.alle:
            if b[2] > 0.0:
                fliegt = True
                b[2] -= b[3] * dt
                b[0] += math.sin(self.t * 2.6 + b[4]) * 26.0 * dt
                b[1] += math.cos(self.t * 1.9 + b[4]) * 8.0 * dt
        if not fliegt:
            self.liegen -= dt
            self.lebt = self.liegen > 0.0

    def zeichnen(self, ziel, ecke) -> None:
        for x, y, z, _f, phase, farbe in self.alle:
            sx, sy = int(x - ecke.x), int(y - ecke.y - max(0.0, z))
            if z <= 0.0:
                ziel.fill((60, 50, 40), (sx, sy + 1, 5, 3))
                ziel.fill(farbe, (sx, sy, 5, 3))
                continue
            dreh = abs(math.sin(self.t * 5.0 + phase))
            hell = tuple(int(c * (0.68 + 0.32 * dreh)) for c in farbe)
            ziel.fill(hell, (sx, sy, 5, 1 + int(3 * dreh)))


# ══════════════════════════════════════════════════════════════════
# Geworfenes und Gerolltes
# ══════════════════════════════════════════════════════════════════

class Wurf:
    """Eine brennende Flasche im Bogen: sie dreht sich und zieht eine Flamme."""

    def __init__(self, regie, von, nach, sek: float = 0.85, hoch: float = 46.0, danach=None) -> None:
        self.regie, self.von, self.nach = regie, V(von), V(nach)
        self.sek, self.scheitel, self.danach = sek, hoch, danach
        self.t = 0.0
        self._spur = 0.0
        self.lebt = True

    def _ort(self) -> tuple:
        q = min(1.0, self.t / self.sek)
        p = self.von + (self.nach - self.von) * q
        return p.x, p.y, 16.0 * (1.0 - q) + 4.0 * self.scheitel * q * (1.0 - q)

    @property
    def pos(self) -> V:
        x, y, z = self._ort()
        return V(x, y - z)

    def schritt(self, dt: float) -> None:
        self.t += dt
        self._spur += dt
        x, y, z = self._ort()
        while self._spur >= 0.03:
            self._spur -= 0.03
            effekte.feuer(self.regie.b.welt, self.regie.rnd, x, y, z + 3, 0, 3, 6, 0.32, vz=14.0)
        if self.t >= self.sek:
            self.lebt = False
            if self.danach is not None:
                self.danach()

    def zeichnen(self, ziel, ecke) -> None:
        x, y, z = self._ort()
        _schatten(ziel, x - ecke.x, y - ecke.y, 4, 100)
        m = V(x - ecke.x, y - ecke.y - z)
        lang = V(5, 0).rotate(self.t * 900.0)
        pygame.draw.line(ziel, (24, 40, 26), m - lang, m + lang, 5)
        pygame.draw.line(ziel, (96, 150, 92), m - lang * 0.8, m + lang * 0.5, 3)
        pygame.draw.line(ziel, (232, 224, 200), m + lang * 0.7, m + lang * 1.5, 2)


_LAEUFER: list = []


def _steppenlaeufer() -> list:
    """Acht Drehstellungen eines Steppenlaeufers: lauter duenne, trockene
    Zweige im Kreis, oben hell, unten dunkel."""
    if _LAEUFER:
        return _LAEUFER
    n = 30
    r = random.Random(4)
    zweige = [(r.uniform(0, 360), r.uniform(0, 360), r.uniform(5, 13), r.uniform(-40, 40)) for _ in range(46)]
    for stellung in range(8):
        s = pygame.Surface((n, n), pygame.SRCALPHA)
        m = V(n / 2, n / 2)
        pygame.draw.circle(s, (58, 42, 28, 90), m, 11)
        for i, (wo, wohin, weit, bogen) in enumerate(zweige):
            a = m + V(weit * 0.7, 0).rotate(wo + stellung * 45)
            b = m + V(12.5, 0).rotate(wo + 60 + wohin * 0.3 + stellung * 45)
            q = (a + b) / 2 + V(4, 0).rotate(bogen + stellung * 45)
            hell = 0.62 + 0.38 * (1.0 - (a.y + b.y) / (2.0 * n)) + 0.1 * (i % 3)
            c = tuple(int(min(255, x * hell)) for x in (206, 164, 104))
            pygame.draw.lines(s, c, False, (a, q, b))
        _LAEUFER.append(s)
    return _LAEUFER


class Steppenlaeufer:
    """Rollt und huepft mit dem Wind von `von` nach `nach`."""

    def __init__(self, regie, von, nach, tempo: float = 80.0, huepft: float = 9.0) -> None:
        self.regie, self.ort, self.nach = regie, V(von), V(nach)
        self.tempo, self.huepft = tempo, huepft
        self.t = 0.0
        self.lebt = True

    @property
    def pos(self) -> V:
        return self.ort

    def _hub(self) -> float:
        return abs(math.sin(self.t * 4.2)) * self.huepft * (0.6 + 0.4 * math.sin(self.t * 1.3))

    def schritt(self, dt: float) -> None:
        vorher = self._hub()
        self.t += dt
        weg = self.nach - self.ort
        if weg.length() <= self.tempo * dt:
            self.lebt = False
            return
        self.ort += weg.normalize() * self.tempo * dt
        if vorher > self._hub() and self._hub() < 0.8:
            effekte.rauch(self.regie.b.welt, self.regie.rnd, self.ort.x, self.ort.y + 4, 0, 0, "staub", 2, 7, 0.7,
                          boden=True, deckung=0.6)

    def zeichnen(self, ziel, ecke) -> None:
        hub = self._hub()
        x, y = self.ort.x - ecke.x, self.ort.y - ecke.y
        _schatten(ziel, x + 3, y + 9, int(12 - hub * 0.3), 90)
        s = _steppenlaeufer()[int(self.t * self.tempo / 11.0) % 8]
        ziel.blit(s, s.get_rect(center=(int(x), int(y - hub))))


# ══════════════════════════════════════════════════════════════════
# Wasser
# ══════════════════════════════════════════════════════════════════

class Versinken:
    """Ein Wagen geht im tiefen Wasser unter (er faehrt dabei nach rechts oder
    links): er gleitet aus, die Nase taucht zuerst ein, das Wasser steigt bis
    ans Heck, und am Ende kommen nur noch Blasen."""

    def __init__(self, regie, bild, ort, weg: float, sek: float = 4.2) -> None:
        self.regie, self.bild = regie, bild
        self.von, self.weg, self.sek = V(ort), weg, sek
        self.t = 0.0
        self.lebt = True
        self._takt = 0.0
        self.blasen: list = []

    @property
    def pos(self) -> V:
        f = 1.0 - (1.0 - min(1.0, self.t / (self.sek * 0.55))) ** 3
        return self.von + V(self.weg * f, 0)

    def schritt(self, dt: float) -> None:
        self.t += dt
        q, rnd, p = self.t / self.sek, self.regie.rnd, self.pos
        self._takt += dt * (26.0 if q < 0.5 else 11.0 if q < 1.5 else 0.0)
        while self._takt >= 1.0:
            self._takt -= 1.0
            if q < 0.5:
                # Bugwelle: spritzt vorn und an den Seiten.
                s = 1 if self.weg > 0 else -1
                effekte.spritzer(self.regie.b.welt, rnd, p.x + s * rnd.uniform(4, 24), p.y + rnd.uniform(-15, 15), 0,
                                 14, 3, 46.0 * (1.0 - q))
            else:
                self.blasen.append([p.x + rnd.uniform(-22, 22), p.y + rnd.uniform(-11, 11), 0.0, rnd.choice((1, 2, 2, 3))])
        for b in self.blasen:
            b[2] += dt
        self.blasen = [b for b in self.blasen if b[2] < 0.7]
        if q > 2.0 and not self.blasen:
            self.lebt = False

    def zeichnen(self, ziel, ecke) -> None:
        p, q = self.pos - ecke, self.t / self.sek
        bild = self.bild
        breit, hoch = bild.get_size()
        kasten = bild.get_bounding_rect()
        rechts = self.weg > 0
        for x in range(kasten.left, kasten.right, 2):
            # 0 am Heck, 1 an der Nase: die Nase ist zuerst unten.
            vorn = (x - kasten.left) / max(1.0, kasten.width)
            vorn = vorn if rechts else 1.0 - vorn
            tief = min(1.0, max(0.0, q * 1.7 - (1.0 - vorn) * 0.7))
            if tief >= 1.0:
                continue
            streifen = bild.subsurface((x, kasten.top, min(2, breit - x), kasten.height)).copy()
            if tief > 0.0:
                m = 1.0 - tief
                streifen.fill((int(255 * (0.35 + 0.65 * m)), int(255 * (0.55 + 0.45 * m)), int(255 * (0.7 + 0.3 * m)),
                               int(255 * min(1.0, 1.25 * m))), special_flags=pygame.BLEND_RGBA_MULT)
            ziel.blit(streifen, (int(p.x - breit / 2) + x, int(p.y - hoch / 2 + kasten.top + tief * 5)))
        for x, y, t, r in self.blasen:
            r = max(1, int(r * min(1.0, 0.4 + t * 2.0)))
            bx, by = int(x - ecke.x), int(y - ecke.y - t * 6)
            pygame.draw.circle(ziel, (150, 206, 222), (bx, by), r)
            pygame.draw.circle(ziel, (232, 248, 252), (bx, by), r, 1)
