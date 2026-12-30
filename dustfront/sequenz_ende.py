"""
DUSTFRONT - Zwischensequenzen: Sieg, Niederlage, Podest (seit 0.34.225)
=======================================================================

Nach einer Runde spielt erst eine Szene zum Ausgang, dann das Podest mit den
besten drei. Wer dort steht, kommt aus `lage["podest"]`: je Platz ein dict mit
name, team, skin, waffe, titel, auftritt, wert (sequenz_teil.podest_daten).
"""

from __future__ import annotations

import math

import pygame

from . import art_figuren as figuren
from . import auftritt
from . import config as K
from . import effekte
from . import podest_bild
from .font import SCHRIFT
from .sequenz import V, szene

ABEND = (255, 206, 160)
NACHT = (146, 160, 202)
GRAU = (184, 188, 198)
SCHEIN = (255, 236, 200)


def _team(r) -> int:
    """Um wessen Leute es geht: beim Sieg die Sieger, sonst die eigenen."""
    t = r.lage.get("sieger", -1) if r.d.gruppe == "sieg" else r.ich["team"]
    return t if t in (0, 1) else 0


# ══════════════════════════════════════════════════════════════════
# In der Kapsel (auch fuer STURMLANDUNG und FREIER FALL)
# ══════════════════════════════════════════════════════════════════

def kapsel_innen(r, sek: float):
    """Der Schnitt durch eine Truppenkapsel im Fall: sechs Sitze, ein rotes
    Licht, ein Hoehenmesser. Gemalt, nicht gespielt."""
    ich = r.ich
    vorsatz = ("rot_", "blau_")[ich["team"]] if ich["team"] in (0, 1) else ""
    leute = [(ich["skin"], ich["waffe"])] + [(s, "sturm") for s in K.SEQUENZ["trupp"] if s != ich["skin"]][:5]
    bilder = r.app.bilder
    start = r.t

    def malen(ziel, regie):
        t = regie.t - start
        ziel.fill((10, 12, 18))
        ruck = V(math.sin(t * 61) * 1.6 + math.sin(t * 23) * 1.2, math.cos(t * 53) * 1.6)
        # Draussen: Luft, die sehr schnell vorbeikommt.
        for i in range(46):
            w = i * 137.5
            weit = 118 + (i * 53 + t * 420) % 260
            a, b = V(weit, 0).rotate(w), V(weit + 26, 0).rotate(w)
            m = V(K.GAME_W / 2, K.GAME_H / 2)
            pygame.draw.line(ziel, (54, 62, 76), m + a, m + b)
        m = V(K.GAME_W / 2, K.GAME_H / 2) + ruck
        rot = 0.55 + 0.45 * math.sin(t * 7.0)
        pygame.draw.circle(ziel, (22, 20, 20), m, 118)
        pygame.draw.circle(ziel, (74, 66, 58), m, 114)
        pygame.draw.circle(ziel, (44, 38, 34), m, 104)
        for i in range(24):
            p = m + V(109, 0).rotate(i * 15)
            pygame.draw.circle(ziel, (108, 96, 82), p, 2)
        pygame.draw.circle(ziel, (56, 48, 42), m, 66)
        for i in range(12):
            pygame.draw.line(ziel, (46, 39, 35), m + V(24, 0).rotate(i * 30), m + V(66, 0).rotate(i * 30))
        for i, (skin, waffe) in enumerate(leute):
            w = i * 60 + 30
            p = m + V(80, 0).rotate(w)
            sitz = pygame.Surface((36, 36), pygame.SRCALPHA)
            pygame.draw.rect(sitz, (30, 26, 24), (2, 2, 32, 32), border_radius=5)
            pygame.draw.rect(sitz, (92, 60, 40), (2, 2, 32, 32), 2, border_radius=5)
            g = pygame.transform.rotate(sitz, -w)
            ziel.blit(g, g.get_rect(center=p))
            n = figuren.bildname(skin, vorsatz, waffe)
            n = n if bilder.mass(n) else figuren.bildname(skin, vorsatz)
            wackel = math.sin(t * 13 + i * 2.1) * 7
            s = bilder.gedreht(n, w + 180 + wackel)
            ziel.blit(s, s.get_rect(center=p + V(math.sin(t * 31 + i), math.cos(t * 27 + i)) * 1.2))
        # Die Lampe in der Mitte.
        pygame.draw.circle(ziel, (int(90 + 165 * rot), 34, 22), m, 9)
        pygame.draw.circle(ziel, (24, 18, 16), m, 9, 2)
        licht = pygame.Surface((K.GAME_W, K.GAME_H))
        licht.fill((int(10 + 26 * rot), 3, 2))
        ziel.blit(licht, (0, 0), special_flags=pygame.BLEND_RGB_ADD)
        # Der Hoehenmesser.
        hoch = max(0, int(3400 * (1.0 - t / max(0.1, sek)) ** 1.0))
        x = K.GAME_W - 118
        pygame.draw.rect(ziel, (12, 10, 9), (x, 92, 96, 34))
        pygame.draw.rect(ziel, K.C_AMBER, (x, 92, 96, 34), 1)
        SCHRIFT.zeichnen(ziel, "HÖHE", x + 6, 97, K.C_MUTED, 1)
        SCHRIFT.zeichnen(ziel, "%d M" % hoch, x + 90, 107, K.C_RED if hoch < 900 else K.C_CREAM, 2, 1, "rechts")

    r.malen.append(malen)
    r.klang("anflug", 0.5)
    r.auf(0.3)
    r.sprich("PILOTIN" if r.rnd.random() < 0.5 else "PILOT", "Der Ausstieg ist unten. Sie sind es auch gleich.")
    yield sek * 0.62
    r.sprich("TRUPP", r.rnd.choice(("Wer bremst hier?", "Ist das normal, dass es raucht?",
                                    "Ich habe den Gurt in der Hand.", "Hat jemand den Boden gesehen?")))
    yield sek * 0.38
    r.malen.remove(malen)
    r.schriften = []
    r.klang("sturz", 0.8)
    r.beben(5)
    r.schwarz = 1.0
    yield 0.18


# ══════════════════════════════════════════════════════════════════
# Sieg
# ══════════════════════════════════════════════════════════════════

def _sieg_titel(r, klein: str, sek: float = 2.8) -> None:
    t = r.lage.get("sieger", -1)
    if t in (0, 1) and r.lage.get("mit_teams", True):
        r.titel("%s GEWINNT" % K.TEAMS["namen"][t], klein, sek, K.TEAMS["kombi"][t]["hud"])
    else:
        r.titel("GEWONNEN", klein, sek, K.C_AMBER)


@szene("s_salut", "sieg", "SALUT", "In die Luft schießen ist auch eine Meinung.", karte="", dauer=7.0)
def _salut(r):
    f = r.feld(16, 10).kulisse()
    m = f.mitte
    t = _team(r)
    r.ton = ABEND
    leute = [r.held(m + V(0, -10), 0) if t == r.ich["team"] else r.figur(m + V(0, -10), t, "nomad")]
    leute += r.trupp([m + V(-70, 24), m + V(66, 30), m + V(-34, -58), m + V(40, -60), m + V(4, 66)], t)
    for k in leute:
        k.schau(k.pos + (k.pos - m + V(0, -30)) * 6)
    r.kamera(m, 0.45)
    r.fahrt(m, 3.0, 0.7)
    yield 1.2
    r.sprich("FUNK", "Bestätigt. Es ist vorbei. Ihr dürft jetzt aufhören.")
    yield 1.6
    for i, k in enumerate(leute):
        r.nach(0.08 * i, lambda k=k: k.feuer(2.6))
        k.pendel = 40
    start = r.t
    r.malen.append(lambda ziel, _r: auftritt.zeichnen(ziel, "feuerwerk", (K.GAME_W // 2, 250),
                                                      r.t - start, 420, 170))
    _sieg_titel(r, "DIE MUNITION WAR SOWIESO ÜBRIG")
    r.klang("won_match", 0.7)
    yield 3.4
    for k in leute:
        k.pendel = 0
        k.ruhe()
    yield 0.6


@szene("s_parade", "sieg", "PARADE", "Alles, was noch fährt, fährt vorbei.", karte="", dauer=9.5)
def _parade(r):
    f = r.feld(30, 10).kulisse()
    t = _team(r)
    r.ton = ABEND
    zug = [r.wagen(a, f(x, 3.6), 0, t) for a, x in (("buggy", 12), ("panzer", 7.6), ("schreiter", 3), ("krad", -0.6))]
    for w in zug:
        w.fahre(f(60, 3.6), hoechst=64)
    zu = r.trupp([f(6 + 2.6 * i, 6.6 + 0.4 * (i % 2)) for i in range(7)], t, blick=-90)
    huhn = r.tier("huhn", f(12.6, 5.2))
    for k in zu:
        k.schau(zug[1])
    r.kamera(f(9, 5), 0.8)
    r.fahrt(f(17, 5), 8.5, 0.9, "gerade")
    r.klang("won_match", 0.7)
    yield 1.6
    _sieg_titel(r, "BITTE WINKEN SIE MIT BEIDEN HÄNDEN")
    huhn.huepft = 5
    huhn.gehe(f(20, 3.6), f(40, 3.6), tempo=86)
    for i, k in enumerate(zu):
        if i % 2:
            r.nach(0.3 * i, lambda k=k: k.druecke("dash"))
    yield 3.0
    r.sprich("FUNK", "Wer hat das Huhn in die Parade gelassen?")
    yield 2.6
    r.sprich("FUNK", "...es führt sie an.")
    yield 1.9


@szene("s_fahne", "sieg", "FLAGGE ZEIGEN", "Irgendwer hatte noch ein Bettlaken dabei.", karte="", dauer=9)
def _fahne(r):
    f = r.feld(16, 11).kulisse()
    m = f.mitte
    t = _team(r)
    farbe = K.TEAMS["kombi"][t]["hud"]
    dunkel = K.TEAMS["kombi"][t]["hud_dunkel"]
    leute = r.trupp([m + V(-24, 34), m + V(30, 36), m + V(0, 48)], t)
    leute.append(r.held(m + V(-6, 20), -90))
    for k in leute:
        k.schau(m + V(20, -100))
    r.ton = ABEND
    zustand = {"hoch": 0.0}

    def fahne(ziel, regie):
        kam = regie.b.kamera
        fuss = kam.zu_bild(m)
        z = max(0.4, kam.zoom)
        lang = 96 / z * zustand["hoch"]
        spitze = fuss + V(10 / z, -lang)
        pygame.draw.line(ziel, (28, 22, 18), fuss + V(1, 1), spitze + V(1, 1), 4)
        pygame.draw.line(ziel, (150, 138, 120), fuss, spitze, 2)
        if zustand["hoch"] < 0.35:
            return
        b, h = 62 / z, 34 / z
        oben, unten = [], []
        for i in range(13):
            x = i / 12.0
            y = math.sin(regie.t * 5.4 - i * 0.62) * 4.6 / z * x
            oben.append(spitze + V(b * x, y + 2))
            unten.append(spitze + V(b * x, y + h))
        pygame.draw.polygon(ziel, farbe, oben + unten[::-1])
        for i in range(12):
            if math.cos(regie.t * 5.4 - i * 0.62) > 0.25:
                pygame.draw.polygon(ziel, dunkel, (oben[i], oben[i + 1], unten[i + 1], unten[i]))
        pygame.draw.lines(ziel, (28, 22, 18), True, oben + unten[::-1], 1)
    r.malen.append(fahne)
    r.kamera(m, 0.42)
    yield 0.8
    r.sprich("PIONIER", "Drei, zwei, eins, hoch damit.")
    r.ueber(1.8, lambda x: zustand.__setitem__("hoch", x))
    r.fahrt(m + V(20, -30), 3.2, 0.6)
    yield 2.4
    r.klang("won_match", 0.7)
    _sieg_titel(r, "DER HÜGEL GEHÖRT UNS. AUCH WENN ES KEINER IST.")
    for k in leute:
        k.pendel = 14
    yield 3.0
    r.sprich("FUNK", "Hängt schief.")
    yield 2.0


@szene("s_heimflug", "sieg", "HEIMFLUG", "Einsteigen, anschnallen, einschlafen.", karte="", dauer=10.5)
def _heimflug(r):
    f = r.feld(20, 12).kulisse()
    m = f.mitte
    t = _team(r)
    r.ton = (255, 190, 140)
    heli = r.wagen("tragschrauber", m + V(60, -20), 200, t)
    leute = r.trupp([f(1 + i * 1.3, 6 + (i % 2) * 1.4) for i in range(4)], t)
    leute.append(r.held(f(0, 7), 0))
    for i, k in enumerate(leute):
        k.gehe(m + V(24, 10 + 6 * i), gang=0.55)
    r.kamera(f(5, 6), 0.55)
    r.fahrt(m, 4.0, 0.8)
    r.sprich("PILOTIN", "Bitte die Waffen sichern. Alle. Auch die, die ihr versteckt.")
    yield 4.4
    for i, k in enumerate(leute):
        r.nach(0.25 * i, k.ab)
    yield 1.4
    heli.fahre(m + V(900, -300), hoechst=260)
    heli.b.luft = True
    heli.b.hoehe = 90.0
    r.klang("won_match", 0.7)
    _sieg_titel(r, "GETRÄNKE GEHEN AUFS HAUPTQUARTIER")
    huhn = r.tier("huhn", m + V(-60, 40))
    huhn.gehe(m + V(10, 20), tempo=30)
    yield 2.6
    r.blase(huhn, "?", 1.4)
    r.fahrt(m + V(10, 20), 1.4, 0.45)
    yield 1.8


@szene("s_feuer", "sieg", "FEIERABEND", "Ein Lagerfeuer. Diesmal absichtlich.", karte="", dauer=10)
def _feuer(r):
    f = r.feld(14, 10).kulisse()
    m = f.mitte
    t = _team(r)
    r.ton = NACHT
    plaetze = [m + V(52, 0).rotate(a) for a in (20, 90, 160, 215, 325)]
    leute = r.trupp(plaetze[1:], t) + [r.held(plaetze[0], 0)]
    for k in leute:
        k.schau(m)
    _lagerfeuer(r, m)
    r.kamera(m, 0.42)
    r.fahrt(m, 7.0, 0.6)
    yield 1.0
    r.sprich("SANITÄTERIN", "Wer hat die Bohnen in den Helm geschüttet?")
    yield 2.8
    r.sprich("PIONIER", "Das war kein Helm?")
    yield 2.0
    r.klang("won_match", 0.5)
    _sieg_titel(r, "MORGEN WIEDER. ABER HEUTE NICHT.", 3.0)
    yield 3.4


def _lagerfeuer(r, m) -> None:
    """Ein Feuer, das flackert und leuchtet (gemalt, es verbrennt keinen)."""
    r.lichter.append((m, 190, (255, 206, 140), 0))

    def feuer(ziel, regie):
        kam = regie.b.kamera
        p = kam.zu_bild(m)
        z = max(0.35, kam.zoom)
        g = 1.0 / z
        for a in (25, 85, 145):
            q = V(9 * g, 0).rotate(a)
            pygame.draw.line(ziel, (52, 32, 20), p - q, p + q, max(2, int(3 * g)))
        for lage_, farbe in ((7.5, (190, 62, 22)), (5.4, (238, 128, 36)), (3.2, (255, 214, 110))):
            for i in range(5):
                w = i * 72 + regie.t * 40
                d = lage_ * (0.8 + 0.3 * math.sin(regie.t * 11 + i * 2.4))
                q = p + V(d * 0.45 * g, 0).rotate(w)
                pygame.draw.circle(ziel, farbe, q, max(1, int(d * 0.62 * g)))
        for i in range(9):
            alter = (regie.t * 0.7 + i * 0.137) % 1.0
            q = p + V(math.sin(i * 9.1 + alter * 5) * 9 * g, -alter * 46 * g)
            if alter < 0.9:
                ziel.fill((255, int(210 - 130 * alter), 70), (int(q.x), int(q.y), 1 + (i % 2), 1 + (i % 2)))
    r.malen.append(feuer)

    def flackern(dt):
        wer, _, farbe, kegel = r.lichter[0]
        r.lichter[0] = (wer, 176 + 14 * math.sin(r.t * 9) + 8 * math.sin(r.t * 23), farbe, kegel)
        return True
    r.spur(flackern)


class _HuhnAmSteuer:
    """Das Huhn, sobald es auf den Panzer steigt: gemalt, weil Tuerme ueber
    allem stehen, was in der Welt herumlaeuft. Erst sitzt niemand im Panzer,
    danach nur das Huhn - die Luke steht offen, und im Turm ist sonst keiner
    zu sehen."""
    LUKE = V(-4.5, -4.5)                 # Mitte der Kommandantenluke auf dem Turm

    def __init__(self, r, wagen, von) -> None:
        self.r, self.wagen, self.von = r, wagen, V(von)
        self.start = r.t
        self.offen = 0.0                 # Luke: 0 zu, 1 offen
        self.kopf = 0.0                  # so weit schaut es heraus (0 bis 1)
        r.malen.append(self.malen)

    def luke(self) -> V:
        b = self.wagen.b
        return b.aufbau_mitte() + self.LUKE.rotate(b.aufbau)

    @property
    def pos(self) -> V:
        t = self.r.t - self.start
        if t >= 1.5:
            return self.luke()
        # Zwei Huepfer: vom Boden aufs Heck, vom Heck auf den Turm.
        heck = self.wagen.b.pos + V(-34, -2).rotate(self.wagen.b.winkel)
        if t < 0.6:
            return self.von.lerp(heck, min(1.0, t / 0.45))
        return heck.lerp(self.luke(), min(1.0, max(0.0, (t - 0.75) / 0.45)))

    def hub(self) -> float:
        t = self.r.t - self.start
        if t < 0.45:
            return math.sin(math.pi * t / 0.45) * 15.0
        if 0.75 < t < 1.2:
            return math.sin(math.pi * (t - 0.75) / 0.45) * 13.0
        return 0.0

    def malen(self, ziel, regie) -> None:
        g = 1.0 / max(0.4, regie.b.kamera.zoom)
        zu = regie.b.kamera.zu_bild
        b, t = self.wagen.b, self.r.t - self.start
        if self.offen > 0.0:
            q = zu(self.luke())
            rad = 7.2 * g
            # Der Deckel, nach hinten geklappt, und das dunkle Loch.
            d = zu(self.luke() + V(-11.5 * self.offen, 0).rotate(b.aufbau))
            pygame.draw.circle(ziel, (26, 22, 14), (int(d.x), int(d.y)), int(rad + g))
            pygame.draw.circle(ziel, (150, 124, 78), (int(d.x), int(d.y)), int(rad))
            pygame.draw.circle(ziel, (108, 88, 54), (int(d.x), int(d.y)), int(rad * 0.62))
            pygame.draw.circle(ziel, (12, 9, 7), (int(q.x), int(q.y)), int(rad))
            pygame.draw.circle(ziel, (74, 60, 38), (int(q.x), int(q.y)), int(rad), max(1, int(g)))
        unten = t > 1.5
        if unten and self.kopf <= 0.02:
            return
        gross = 1.15 * (self.kopf if unten else 1.0)
        if unten:
            # Es schaut dahin, wohin es faehrt, und nickt dabei.
            winkel = b.winkel + math.sin(regie.t * 5.0) * 10.0
            p = self.luke() + V(1.5 * math.sin(regie.t * 9.0), 0).rotate(b.winkel)
        else:
            weg = self.luke() - self.von
            winkel = math.degrees(math.atan2(weg.y, weg.x))
            p = self.pos
        s = regie.app.bilder.gedreht("tier_huhn_weiss", winkel)
        s = pygame.transform.scale(s, (max(2, int(s.get_width() * g * gross)), max(2, int(s.get_height() * g * gross))))
        s.fill(tuple(min(255, int(c)) for c in regie.ton) if regie.ton else (255, 255, 255),
               special_flags=pygame.BLEND_RGB_MULT)
        q = zu(p) - V(0, self.hub() * g)
        if not unten:
            sch = pygame.mask.from_surface(s).to_surface(setcolor=(8, 6, 6, 110), unsetcolor=(0, 0, 0, 0))
            ziel.blit(sch, sch.get_rect(center=zu(p) + V(3 * g, 4 * g)))
        ziel.blit(s, s.get_rect(center=q))
        if unten and self.kopf > 0.9:
            # Ein Stahlhelm. Sicherheit geht vor.
            h = q + V(3.4 * g * gross, 0).rotate(winkel)
            pygame.draw.circle(ziel, (22, 24, 16), (int(h.x), int(h.y)), int(3.6 * g))
            pygame.draw.circle(ziel, (92, 100, 62), (int(h.x), int(h.y)), int(2.8 * g))
            pygame.draw.circle(ziel, (138, 146, 96), (int(h.x - g), int(h.y - g)), max(1, int(1.1 * g)))


@szene("s_huhn", "sieg", "DAS MASKOTTCHEN", "Ein Huhn, ein Panzer, keine Fragen.", karte="", dauer=17)
def _maskottchen(r):
    """Das Huhn steigt in den leeren Panzer und faehrt damit weg. Am Steuer
    sitzt fuer die Welt eine Figur der Regie - gezeigt wird sie nirgends."""
    f = r.feld(34, 13).kulisse()
    t = _team(r)
    r.ton = (255, 232, 206)
    p = r.wagen("panzer", f(7, 6), 0, t, leer=True)
    p.b.aufbau_bild_name = lambda: p.b.aufbau_name      # nie ein Kopf im Turm
    leute = r.trupp([f(x, y) for x, y in ((10.4, 3.4), (11.9, 2.9), (13.0, 4.2), (10.8, 8.4), (12.4, 9.0), (13.6, 7.8))], t)
    for i, k in enumerate(leute):                       # zwei Gruppen, die sich unterhalten
        k.schau(f(11.8, 3.6) if i < 3 else f(12.3, 8.3))
    huhn = r.tier("huhn", f(1.4, 7.4), 1)
    r.kamera(f(4.6, 6.2), 0.4)
    huhn.gehe(f(3.2, 7.2), tempo=46)
    yield 1.0
    r.blase(huhn, "GACK", 0.9)
    yield 0.8
    huhn.gehe(p.pos + V(-62, 6), tempo=62)
    r.fahrt(p.pos + V(-6, 0), 1.2, 0.36)
    yield from r.bis(lambda: huhn.da, 4.0)
    yield 0.25
    am_steuer = _HuhnAmSteuer(r, p, huhn.pos)
    huhn.ab()
    r.klang("klebt", 0.5)
    yield 0.95
    r.klang("buggy_tuer", 0.9)
    r.ueber(0.3, lambda w: setattr(am_steuer, "offen", w))
    yield 1.1
    # Von hier an faehrt jemand. Nur nicht, wen man erwartet.
    k = r.b.puppe_setzen(p.pos, 0, {"team": max(0, t), "waffe_figur": "sturm", "aussehen": ""})
    k.team = t
    r.b._einsteigen(k, p.b)
    p.k = k
    r.klang("panzer_motor", 0.8)
    r.beben(2.5)
    for i in range(5):                                  # der Motor spuckt kurz schwarz
        r.nach(0.12 * i, lambda i=i: effekte.rauch(
            r.b.welt, r.rnd, p.pos.x - 42, p.pos.y + (9 if i % 2 else -9), 5.0, 0, "schwarz", 4, 11, 1.2,
            vx=-46.0, vz=20.0, deckung=0.8))
    r.fahrt(f(9.3, 6), 0.9, 0.72)
    p.schau(f(9, 1))
    yield 0.7
    for i, s in enumerate(leute):
        s.schau(p)
        r.blase(s, "!" if i % 2 else "?", 1.0)
    p.schau(f(12, 11))
    r.sprich("KURT", "Wer sitzt da drin?")
    yield 1.5
    r.klang("buggy_tuer", 0.5)
    r.ueber(0.25, lambda w: setattr(am_steuer, "kopf", w))
    r.fahrt(p.pos + V(10, 0), 0.5, 0.36)
    p.schau(f(30, 6))
    yield 0.5
    r.blase(am_steuer, "GACK", 1.2)
    yield 1.3
    r.sprich("ÖZLEM", "Das Huhn.")
    p.fahre(f(12, 4.4), f(16, 7.8), f(21, 4.2), f(26, 7.6), f(40, 6), hoechst=66)
    r.fahrt(p.pos + V(60, 0), 0.8, 0.6)
    # Wer im Weg steht, springt - und rennt dann hinterher.
    for i, s in enumerate(leute):
        s.gehe(s.pos + V(-24, -50 if i < 3 else 46), gang=1.5)
    yield 0.9
    r.folge(p, (-34, -34))
    lauf = {"n": 0.0}

    def hinterher(dt):
        lauf["n"] -= dt
        if lauf["n"] <= 0:
            lauf["n"] = 0.35
            for i, s in enumerate(leute):
                s.gehe(p.pos + V(-74 - 22 * (i % 3), (-1 if i < 3 else 1) * (26 + 13 * (i % 3))), gang=1.35)
                s.schau(p)
        return True
    r.nach(0.5, lambda: r.spur(hinterher))
    r.klang("won_match", 0.7)
    yield 1.4
    _sieg_titel(r, "ALLE ENTSCHEIDUNGEN TRAF DAS HUHN")
    yield 3.0
    r.sprich("FUNK", "Jawohl, Kommandant.")
    yield 2.4


@szene("s_tanz", "sieg", "DER TANZ", "Zwölf Tonnen Rhythmusgefühl.", karte="", dauer=9)
def _tanz(r):
    f = r.feld(16, 11).kulisse()
    m = f.mitte
    t = _team(r)
    r.ton = NACHT
    mech = r.wagen("schreiter", m, 90, t)
    leute = r.trupp([m + V(104, 0).rotate(i * 45 + 22) for i in range(8)], t)
    r.lichter = [(m, 230, (255, 210, 235), 0)] + [(m + V(150, 0).rotate(a), 90, c, 0) for a, c in (
        (30, (255, 120, 120)), (150, (120, 200, 255)), (270, (180, 255, 140)))]
    takt = {"n": -1}

    def tanzen(dt):
        n = int(r.t / 0.5)
        if n != takt["n"]:
            takt["n"] = n
            r.klang("mech_schritt", 0.55)
            r.beben(1.0)
            mech.schau(m + V(240, 0).rotate(90 + (70 if n % 2 else -70)))
            for i, k in enumerate(leute):
                k.schau(m + V(240, 0).rotate(i * 45 + 22 + (90 if (n + i) % 2 else -90)))
                k.gehe(m + V(92 if (n + i) % 2 else 112, 0).rotate(i * 45 + 22 + n * 9))
        for i in range(1, 4):
            wer, rad, c, kegel = r.lichter[i]
            r.lichter[i] = (m + V(130, 0).rotate(i * 120 + r.t * 70), rad, c, kegel)
        return True
    r.spur(tanzen)
    r.kamera(m, 0.5)
    r.fahrt(m, 6.5, 0.75)
    r.klang("won_match", 0.7)
    yield 2.0
    _sieg_titel(r, "DER BODEN WAR VORHER GANZ")
    yield 3.6
    r.sprich("FUNK", "Wir empfangen hier leichte Erdstöße.")
    yield 2.8


# ══════════════════════════════════════════════════════════════════
# Niederlage
# ══════════════════════════════════════════════════════════════════

def _nieder_titel(r, klein: str, sek: float = 2.8) -> None:
    r.titel("VERLOREN", klein, sek, K.C_RED)


@szene("n_rueckzug", "niederlage", "GEORDNETER RÜCKZUG", "Er war weder das eine noch das andere.",
       karte="", dauer=9.5)
def _rueckzug(r):
    f = r.feld(26, 10).kulisse()
    t = _team(r)
    r.ton, r.wetter = (206, 206, 212), "asche"
    leute = r.trupp([f(20 + (i % 3), 1.6 + 1.5 * i) for i in range(5)], t)
    leute.append(r.held(f(23, 5), 180))
    for i, k in enumerate(leute):
        r.nach(0.12 * i, lambda k=k: k.gehe(V(f(-14, 0).x, k.pos.y), gang=1.0))
    # Hinter ihnen steht, was sie vertreibt; die Kamera weicht mit zurueck und
    # wird dabei weiter, damit man den Werfer noch schiessen sieht.
    feuer = r.werfer(f(26.6, 2.6), 180, 1 - t, f(12, 5))
    r.kamera(f(19.5, 5), 1.15)
    r.fahrt(f(9, 5), 3.8, 1.35)
    # Von dort kommt die Antwort: jede Rakete knapp hinter den Letzten.
    for i in range(7):
        p = f(22.5 - 2.3 * i, 1 + (i * 3) % 8)
        r.nach(0.1 + 0.46 * i, lambda p=p: r.abschuss(feuer, p, 0.75, hoch=60, wucht=0.9))
    r.sprich("FUNK", "Wir ziehen uns geordnet zurück!")
    yield 3.8
    r.fahrt(f(6, 5), 0.6, 0.7)
    _nieder_titel(r, "ABER DAS TEMPO WAR GUT")
    r.klang("lost_match", 0.7)
    yield 2.0
    einer = leute[2]
    einer.k.pos = f(-6, 4.6)
    einer.gehe(f(6, 4.8))
    kasten = r.ding("medkit", f(6.6, 4.8))
    yield 1.5
    r.blase(einer, "MEINS", 0.9)
    kasten.ab()
    einer.gehe(f(-16, 4.6))
    yield 1.6


@szene("n_panne", "niederlage", "PANNE", "Der Fluchtwagen floh als Erster.", karte="", dauer=12.5)
def _panne(r):
    f = r.feld(20, 10).kulisse()
    m = f.mitte
    t = _team(r)
    r.ton = GRAU
    w = r.wagen("buggy", m, 8, t, leer=True)

    class Haube:
        @property
        def pos(self):
            return w.pos + V(20, 0).rotate(w.b.winkel)
    r.qualm(Haube(), 20.0, "grau", dichte=9.0, gross=13.0, hoch=8.0)
    leute = r.trupp([m + V(-10, 46), m + V(44, 40), m + V(52, -36)], t)
    leute.append(r.held(m + V(-54, 20), 0))
    for k in leute:
        k.schau(w)
    r.kamera(m, 0.45)
    r.fahrt(m, 6.0, 0.55)
    yield 1.0
    r.sprich("FAHRER", "Er macht so ein Geräusch.")
    yield 2.0
    r.sprich("SANITÄTERIN", "Was für eins?")
    yield 1.7
    r.sprich("FAHRER", "Keins.")
    yield 1.4
    for k in leute:
        k.gehe(k.pos + V(-560, 0), gang=0.35)
    r.fahrt(m + V(-20, 0), 1.6, 0.7)
    yield 1.5
    # Kaum sind sie weg, springt er an - und faehrt allein in die andere Richtung.
    r.klang("buggy_motor", 0.7)
    r.funken(Haube().pos, 18)
    ab = r.t

    def fliehen(dt):
        tempo = min(150.0, 90.0 * max(0.0, r.t - ab - 0.4)) + 8.0 * math.sin(r.t * 30) * (r.t - ab < 0.6)
        w.b.pos += V(tempo * dt, 0).rotate(w.b.winkel)
        return r.t - ab < 6.0
    r.spur(fliehen)
    yield 0.7
    for k in leute:
        k.halt().schau(w)
    r.blase(leute[-1], "HE!", 1.2)
    r.klang("lost_match", 0.7)
    _nieder_titel(r, "ZU FUSS IST AUCH SCHÖN")
    yield 1.2
    for k in leute[1:]:
        k.gehe(k.pos + V(700, 0), gang=0.9)
    yield 2.4


@szene("n_horde", "niederlage", "BUFFET", "Für die Zombies war es ein schöner Abend.", karte="", dauer=9)
def _horde(r):
    f = r.feld(16, 11).kulisse()
    m = f.mitte
    r.ton = NACHT
    _lagerfeuer(r, m)
    for i, p in enumerate((V(-60, -22), V(66, 18), V(-20, 62), V(30, -64))):
        r.trupp([m + p], _team(r))[0].stirb()
    horde = [r.zombie(("laeufer", "renner", "brecher")[i % 3], m + V(74, 0).rotate(i * 30), ki=False)
             for i in range(12)]

    def reigen(dt):
        for i, z in enumerate(horde):
            w = i * 30 + r.t * 34
            z.pos = m + V(82 + 7 * math.sin(r.t * 6 + i), 0).rotate(w)
            z.winkel = w + 90 + 26 * math.sin(r.t * 6 + i)
        return True
    r.spur(reigen)
    r.kamera(m, 0.48)
    r.fahrt(m, 7.0, 0.7)
    yield 1.6
    r.klang("speien", 0.4)
    r.klang("lost_match", 0.7)
    _nieder_titel(r, "DIE ANDEREN FANDEN ES GELUNGEN")
    yield 3.4
    r.blase(_Punkt(m + V(80, -10)), "MJAM", 1.4)
    yield 1.4
    r.sprich("FUNK", "Leitstelle an alle. An... irgendwen?")
    yield 2.4


class _Punkt:
    """Ein Ort, der sich wie eine Rolle verhaelt (fuer Blasen)."""

    def __init__(self, pos) -> None:
        self.pos = V(pos)


@szene("n_kapsel", "niederlage", "VERSTÄRKUNG IST DA", "Pünktlich, nur nicht rechtzeitig.", karte="", dauer=10.0)
def _zuspaet(r):
    f = r.feld(14, 10).kulisse()
    m = f.mitte
    r.ton, r.wetter = GRAU, "asche"
    for p in ((-70, 30), (60, -40), (84, 44)):
        r.b.welt.krater(m + V(p), 0, 34, 3)
    huhn = r.tier("huhn", m + V(70, 14))
    r.kamera(m, 0.75)
    r.klang("anflug", 0.6)
    k = r.kapsel(m, _team(r))
    yield 0.4
    r.sprich("LEITSTELLE", "Haltet durch! Verstärkung ist unterwegs!")
    yield 3.0
    r.fahrt(m, 1.6, 0.45)
    if k is not None:
        k.gehe(m + V(10, 30))
        yield 0.9
        for w in (0, 180, 90):
            k.schau(m + V(200, 0).rotate(w))
            yield 0.45
        r.blase(k, "HALLO?", 1.2)
    yield 1.2
    r.blase(huhn, "...", 1.4)
    r.klang("lost_match", 0.7)
    _nieder_titel(r, "KNAPP DANEBEN IST AUCH EIN TREFFPUNKT")
    yield 2.6


@szene("n_regen", "niederlage", "REGEN", "Ausgerechnet heute.", karte="", dauer=8.0)
def _regen(r):
    f = r.feld(12, 9).kulisse()
    m = f.mitte
    r.ton, r.wetter = (158, 172, 202), "regen"
    # Pfuetzen, und jeder Tropfen darin spritzt.
    pfuetzen = [(m + V(x, y), b) for x, y, b in ((-46, 26, 44), (52, 30, 34), (18, -44, 52), (-110, -30, 40), (120, -20, 46))]
    for ort, b in pfuetzen:
        s = pygame.Surface((b, b // 2), pygame.SRCALPHA)
        pygame.draw.ellipse(s, (44, 58, 78, 150), s.get_rect())
        pygame.draw.ellipse(s, (92, 116, 146, 150), s.get_rect().inflate(-b // 4, -b // 5))
        pygame.draw.ellipse(s, (150, 176, 204, 130), (b // 4, b // 9, b // 4, max(2, b // 14)))
        r.dekal(s, ort)

    def tropfen(dt):
        if r.rnd.random() < 0.22:
            ort, b = r.rnd.choice(pfuetzen)
            effekte.spritzer(r.b.welt, r.rnd, ort.x + r.rnd.uniform(-b, b) * 0.35, ort.y + r.rnd.uniform(-b, b) * 0.14,
                             0, 5, 3, 22.0)
        return True
    r.spur(tropfen)
    k = r.held(m, 90)
    k.schau(m + V(0, 300))
    huhn = r.tier("huhn", m + V(40, 4))
    huhn.blick = k
    r.kamera(m + V(0, -10), 0.36)
    r.fahrt(m, 7.0, 0.8)
    yield 1.6
    r.sprich("FUNK", "Hier regnet es nie, haben sie gesagt.")
    yield 2.6
    r.klang("lost_match", 0.7)
    _nieder_titel(r, "NASS UND ZWEITER")
    k.gehe(m + V(-300, 60), gang=0.3)
    yield 0.9
    huhn.gehe(m + V(-260, 62), tempo=30)
    huhn.huepft = 2
    yield 2.5


@szene("n_abschlepp", "niederlage", "ABSCHLEPPDIENST", "Wer verliert, räumt auf.", karte="", dauer=10.5)
def _abschlepp(r):
    f = r.feld(26, 9).kulisse()
    t = _team(r)
    r.ton = GRAU
    tross = r.wagen("trosswagen", f(10, 4.4), 0, t)
    wracks = [r.wagen(a, f(x, y), w, t, leer=True) for a, x, y, w in (
        ("panzer", 6, 4.4, 4), ("buggy", 21, 7.6, 200), ("panzerwagen", 15, 1.6, 164))]
    for w in wracks:
        w.zerstoeren()
    r.b.schritt(K.FIXED_DT)
    # Der Panzer haengt schon am Haken: er steht genau eine Seillaenge dahinter.
    a, b = wracks[0].b, tross.b
    a.pos.update(b.haken() - V(r.b._fahrzeug_vorn(a) + K.ABSCHLEPPEN["abstand"], 0))
    a.winkel = 0.0
    r.qualm(a.pos + V(-10, 0), 2.0, "schwarz", dichte=7.0, gross=12.0, hoch=8.0)
    mann = r.figur(b.haken() + V(-6, 30), t, "pionier", "brecheisen", 270)
    mann.schau(b.haken())
    r.kamera(f(8, 4.6), 0.62)
    yield 0.9
    r.klang("metall_bruch", 0.5)
    r.funken(b.haken(), 10)
    b.anhang, a._gezogen_von = a, b
    r.blase(mann, "FERTIG!", 1.0)
    yield 1.0
    tross.fahre(f(60, 4.4), hoechst=62)
    schleif = {"weg": V(a.pos)}

    def schleifen(dt):
        # Ohne Ketten zieht er Furchen, und es kreischt.
        if a.pos.distance_to(schleif["weg"]) > 7.0:
            schleif["weg"] = V(a.pos)
            for s in (-15, 15):
                p = a.pos + V(-26, s).rotate(a.winkel)
                furche = pygame.Surface((9, 4), pygame.SRCALPHA)
                furche.fill((38, 28, 20, 120))
                r.dekal(pygame.transform.rotate(furche, -a.winkel), p)
                if r.rnd.random() < 0.3:
                    r.funken(p, 4)
        return True
    r.spur(schleifen)
    r.fahrt(f(13, 4.6), 5.0, 0.8, "gerade")
    yield 1.4
    r.sprich("LAGERIST", "Die waren alle geliehen.")
    yield 2.3
    r.sprich("FUNK", "Von wem?")
    yield 1.4
    r.sprich("LAGERIST", "Von den anderen.")
    r.klang("lost_match", 0.7)
    r.fahrt(f(17, 4.6), 3.4, 0.85, "gerade")
    _nieder_titel(r, "DIE KAUTION IST WEG", 2.9)
    yield 3.2


# ══════════════════════════════════════════════════════════════════
# Unentschieden
# ══════════════════════════════════════════════════════════════════

@szene("u_muenze", "remis", "KOPF ODER ZAHL", "Am Ende entscheidet das Huhn.", karte="", dauer=10)
def _muenze(r):
    f = r.feld(16, 9).kulisse()
    m = f.mitte
    a = r.figur(m - V(34, 0), 0, "nomad", "sturm", 0)
    b = r.figur(m + V(34, 0), 1, "viper", "sturm", 180)
    r.trupp([m + V(-120, -30 + 26 * i) for i in range(3)], 0)
    r.trupp([m + V(120, -30 + 26 * i) for i in range(3)], 1, blick=180)
    a.schau(b), b.schau(a)
    muenze = {"t0": None, "da": True}

    def malen(ziel, regie):
        if muenze["t0"] is None or not muenze["da"]:
            return
        x = min(1.0, (regie.t - muenze["t0"]) / 1.5)
        hoch = 4 * x * (1 - x)
        p = regie.b.kamera.zu_bild(m) + V(0, -70 * hoch)
        breit = max(1, int(abs(math.cos(regie.t * 14)) * (5 + 5 * hoch))) if x < 1 else 5
        pygame.draw.ellipse(ziel, (120, 84, 30), (p.x - breit, p.y - 5, 2 * breit, 11))
        pygame.draw.ellipse(ziel, (244, 200, 88), (p.x - breit, p.y - 6, 2 * breit, 10))
    r.malen.append(malen)
    r.kamera(m, 0.5)
    r.sprich("NOMADE", "Kopf: wir. Zahl: auch wir.")
    yield 2.6
    muenze["t0"] = r.t
    r.klang("aufheben", 0.6)
    huhn = r.tier("huhn", m + V(20, 130))
    huhn.gehe(m + V(0, 6), tempo=74)
    yield 1.9
    r.blase(huhn, "HAPS", 1.1)
    muenze["da"] = False
    r.klang("aufheben", 0.8)
    yield 0.8
    r.blase(a, "...", 1.4)
    r.blase(b, "...", 1.4)
    huhn.gehe(m + V(-40, -190), tempo=90)
    r.fahrt(m, 2.0, 0.7)
    yield 1.6
    r.titel("UNENTSCHIEDEN", "DIE MÜNZE BLEIBT IM HUHN", 2.8)
    yield 2.8


@szene("u_feuer", "remis", "GETEILTES FEUER", "Eine Seite hat Holz, die andere Streichhölzer.", karte="", dauer=9.5)
def _geteilt(r):
    f = r.feld(16, 10).kulisse()
    m = f.mitte
    r.ton = NACHT
    _lagerfeuer(r, m)
    rot = r.trupp([m + V(54, 0).rotate(a) for a in (130, 180, 230)], 0)
    blau = r.trupp([m + V(54, 0).rotate(a) for a in (-50, 0, 50)], 1)
    for k in rot + blau:
        k.schau(m)
    r.kamera(m, 0.42)
    r.fahrt(m, 7.0, 0.62)
    yield 1.4
    r.sprich("ROT", "Morgen wieder um neun?")
    yield 2.2
    r.sprich("BLAU", "Zehn. Wir haben noch Wäsche.")
    yield 2.4
    r.titel("UNENTSCHIEDEN", "MAN MUSS AUCH GÖNNEN KÖNNEN", 3.0)
    yield 3.2


# ══════════════════════════════════════════════════════════════════
# Das Podest
# ══════════════════════════════════════════════════════════════════

_BEISPIEL = (dict(name="ERSTER", team=0, skin="ronin", waffe="sturm", titel="", auftritt="konfetti", wert="MVP"),
             dict(name="ZWEITER", team=1, skin="viper", waffe="mp", titel="", auftritt="", wert=""),
             dict(name="DRITTER", team=0, skin="wolf", waffe="lmg", titel="", auftritt="", wert=""))

def _podest_leute(r) -> list:
    return [dict(d) for d in (r.lage.get("podest") or _BEISPIEL)[:3]]


def _podest_bauen(r, m, ohne_ersten: bool = False) -> list:
    """Das Podest hinstellen (podest_bild.py, seit 0.34.228 mit Hoehe). Gibt
    zurueck, wo man auf den Bloecken steht.

    Es ist ein Ding der Welt, kein Bild auf dem Boden: Krater und Brandflecken
    liegen darunter, und wer darauf steht, wird danach gezeichnet.

    Vorher wird der Platz geraeumt (gemeldet: "Büsche befinden sich auf dem
    Podest", der Panzer steckte im Gelaende): Kisten, Baeume und Mauern werden
    sonst durch das Podest hindurch gezeichnet. Mit Rampe auch die Anfahrt
    des Panzers, sonst der Weg der drei von links und rechts."""
    r.raeumen((m.x - 210, m.y - 170, 420, 480 if ohne_ersten else 310))
    if not ohne_ersten:
        r.raeumen((m.x - 290, m.y - 30, 560, 90))
    bild = podest_bild.bild(ohne_ersten)
    d = r.ding("kiste", m - V(0, 60), 0.0, 1.0)
    d.w.schatten = False
    d.w.schiebbar = False
    d.w.schicht = -1                 # vor allem anderen, auch vor Panzern
    d.w.zeichnet_selbst = True
    mx, my = podest_bild.MITTE

    def unten(_renderer, ziel, p, _dunkel=None):
        ziel.blit(bild, (int(round(p.x - mx)), int(round(p.y + 60 - my))))
    d.w.zeichnen_unten = unten
    d.w.zeichnen_oben = lambda *_a, **_k: None
    return [m + V(podest_bild.ort(nr)) for nr in range(3)]


def _podest_weg(m, platz: int) -> list:
    return [m + V(p) for p in podest_bild.weg(platz)]


def _podest_schilder(r, leute, rollen, zeigen) -> None:
    """Namen, Titel und Auftritt - gemalt, weil sie zu Figuren gehoeren, die
    sich bewegen, und weil sie gross und scharf sein sollen."""
    def hinten(ziel, regie):
        kam = regie.b.kamera
        for nr, d in enumerate(leute):
            if zeigen[nr] is None or rollen[nr] is None:
                continue
            p = kam.zu_bild(rollen[nr].pos)
            t = regie.t - zeigen[nr]
            if d.get("auftritt"):
                auftritt.zeichnen(ziel, d["auftritt"], (p.x, p.y + 34), t, 230, 150)
            hoch = p.y - 38 - (10 if d.get("titel") else 0)
            deck = min(1.0, t / 0.3)
            hud = K.TEAMS["kombi"][d["team"]]["hud"] if d.get("team") in (0, 1) else K.C_CREAM
            name = str(d["name"])[:16]
            breit = max(SCHRIFT.breite(name, 2 if nr == 0 else 1),
                        SCHRIFT.breite(d.get("titel", ""), 1), SCHRIFT.breite(d.get("wert", ""), 1)) + 12
            hoehe = (18 if nr == 0 else 11) + (10 if d.get("titel") else 0) + (10 if d.get("wert") else 0)
            y = max(K.SEQUENZ["balken"] + 4, int(hoch - hoehe * deck + 6))
            x = int(max(6 + breit / 2, min(K.GAME_W - 6 - breit / 2, p.x)))
            feld = pygame.Surface((int(breit), hoehe + 4), pygame.SRCALPHA)
            feld.fill((10, 8, 7, int(190 * deck)))
            ziel.blit(feld, (int(x - breit / 2), y - 3))
            pygame.draw.rect(ziel, hud, (int(x - breit / 2), y - 4, int(breit * deck), 1))
            SCHRIFT.zeichnen(ziel, name, x, y, hud, 2 if nr == 0 else 1, ausrichtung="mitte")
            y += 18 if nr == 0 else 11
            if d.get("titel"):
                SCHRIFT.zeichnen(ziel, d["titel"], x, y, K.C_AMBER_LT, 1, ausrichtung="mitte")
                y += 10
            if d.get("wert"):
                SCHRIFT.zeichnen(ziel, d["wert"], x, y, K.C_MUTED, 1, ausrichtung="mitte")
    r.malen.append(hinten)


def _podest_licht(r, m) -> None:
    """Halbdunkel; hell wird es erst, wenn jemand aufgerufen ist."""
    r.ton = (112, 112, 132)
    r.lichter = [(m + V(0, -10), 330, (196, 190, 184), 0)]
    r.kegel = []

    def malen(ziel, regie):
        # Die Scheinwerfer: Lichtkegel von oben, addiert.
        for wer, ab in regie.kegel:
            t = min(1.0, (regie.t - ab) / 0.25)
            f = t * (0.86 + 0.06 * math.sin(regie.t * 9.0))
            p = regie.b.kamera.zu_bild(wer.pos)
            z = max(0.4, regie.b.kamera.zoom)
            s = _kegelbild(int(46 / z), max(8, int(p.y)) + int(12 / z))
            s = s.copy()
            w = int(255 * f)
            s.fill((w, w, w), special_flags=pygame.BLEND_RGB_MULT)
            ziel.blit(s, (int(p.x - s.get_width() / 2), 0), special_flags=pygame.BLEND_RGB_ADD)
    r.malen.append(malen)


_KEGEL: dict = {}


def _kegelbild(radius: int, hoch: int) -> pygame.Surface:
    """Ein Strahl von oben, unten so breit wie der Lichtfleck. In 8er-Stufen
    gemerkt, damit eine Kamerafahrt nicht jedes Bild einen neuen baut."""
    radius, hoch = max(8, radius // 4 * 4), max(16, (hoch + 7) // 8 * 8)
    s = _KEGEL.get((radius, hoch))
    if s is None:
        s = pygame.Surface((2 * radius, hoch))
        for y in range(hoch):
            a = y / hoch
            halb = radius * (0.24 + 0.76 * a)
            for k in range(6):
                h = halb * (1.0 - k / 6.0)
                ton = int((4 + 3 * a) * (k + 1) * 0.62)
                s.fill((ton, int(ton * 0.95), int(ton * 0.78)), (int(radius - h), y, int(2 * h), 1))
        # Unten rund auslaufen lassen: der Fleck auf dem Block ist eine Ellipse.
        rund = pygame.Surface(s.get_size())
        rund.fill((255, 255, 255), (0, 0, 2 * radius, hoch - radius // 2))
        pygame.draw.ellipse(rund, (255, 255, 255), (0, hoch - radius, 2 * radius, radius))
        s.blit(rund, (0, 0), special_flags=pygame.BLEND_RGB_MULT)
        if len(_KEGEL) > 60:
            _KEGEL.clear()
        _KEGEL[(radius, hoch)] = s
    return s


def _podest_aufruf(r, m, rollen, zeigen, nr: int) -> None:
    """Platz `nr` wird aufgerufen: Scheinwerfer an, Name hoch, Beifall."""
    zeigen[nr] = r.t
    r.kegel.append((rollen[nr], r.t))
    r.lichter.append((rollen[nr], 90, (255, 246, 224), 0))
    r.klang("trefferzeichen_toedlich" if nr else "won_match", 0.6)
    if nr == 0:
        r.beben(1.5)


def _podest_zuschauer(r, m) -> list:
    """Beide Seiten stehen vorn am Teppich und schauen hinauf."""
    zu = r.trupp([m + V(x, y) for x, y in ((-150, 92), (-108, 104), (-66, 92), (66, 94), (106, 106), (148, 92))],
                 0, blick=-90)
    for i, k in enumerate(zu):
        k.k.team = i % 2
        k.schau(m + V(0, -20))
    return zu


def _podest_blicke(rollen, m) -> None:
    for k in rollen:
        if k is not None:
            k.schau(m + V(0, 400))


@szene("p_marsch", "podest", "EINMARSCH", "Die besten drei gehen selbst hin.", karte="", dauer=10)
def _p_marsch(r):
    f = r.feld(16, 10).kulisse(0.7)
    m = f.mitte
    leute = _podest_leute(r)
    _podest_bauen(r, m)
    _podest_licht(r, m)
    zu = _podest_zuschauer(r, m)
    rollen, zeigen = [None] * 3, [None] * 3
    # Platz 1 geht vor Platz 2: beide nehmen die Stufen links.
    for nr, d in enumerate(leute):
        von = m + (V(-214, 14), V(-262, 18), V(226, 14))[nr]
        rollen[nr] = r.figur(von, d.get("team", -1), d.get("skin", ""), d.get("waffe") or "sturm", 180 if nr == 2 else 0)
    _podest_schilder(r, leute, rollen, zeigen)
    r.kamera(m + V(0, -6), 0.72)
    r.fahrt(m + V(0, -26), 5.2, 0.58)
    for nr in range(len(leute)):
        rollen[nr].gehe(*_podest_weg(m, nr), gang=0.62)
    for nr in range(len(leute)):
        yield from r.bis(lambda nr=nr: rollen[nr].da, 4.5)
        rollen[nr].schau(m + V(0, 400))
    yield 0.5
    for nr in range(len(leute) - 1, -1, -1):
        _podest_aufruf(r, m, rollen, zeigen, nr)
        if nr == 0:
            for k in zu:
                k.pendel = 34
        yield 0.75
    yield 3.0


@szene("p_kapseln", "podest", "PUNKTLANDUNG", "Drei Kapseln, drei Blöcke, keine Übung.", karte="", dauer=14)
def _p_kapseln(r):
    f = r.feld(16, 10).kulisse(0.7)
    m = f.mitte
    leute = _podest_leute(r)
    orte = _podest_bauen(r, m)
    _podest_licht(r, m)
    zu = _podest_zuschauer(r, m)
    rollen, zeigen = [None] * 3, [None] * 3
    _podest_schilder(r, leute, rollen, zeigen)
    r.spur(lambda dt: _kapsel_verglueht(r, m))
    r.kamera(m + V(0, -44), 0.78)
    r.klang("anflug", 0.6)
    # Sie fallen mit rund 900 px/s: ohne Zeitlupe saehe man sie zwei Bilder lang.
    r.nach(1.75, lambda: r.zeitlupe(0.4))
    for nr in range(len(leute) - 1, -1, -1):
        d = leute[nr]
        k = r.kapsel(orte[nr], d.get("team", -1))
        if k is None:
            k = r.figur(orte[nr], d.get("team", -1), d.get("skin", ""), d.get("waffe") or "sturm", 90)
        k.k.skin = d.get("skin", "") if d.get("skin", "") in K.FIGUREN else ""
        k.k.team = d.get("team", -1)
        rollen[nr] = k
        k.schau(m + V(0, 400))
        yield 0.55
    yield from r.bis(lambda: all(k is None or k.k.kapsel_rest <= 0.0 for k in rollen), 4.0)
    yield 0.25
    r.zeitlupe(0.75)
    yield from r.bis(lambda: all(k is None or k.k.kapsel_steckt <= 0.0 for k in rollen), 3.0)
    yield 0.5
    r.zeitlupe(1.0)
    r.fahrt(m + V(0, -26), 3.0, 0.58)
    yield 0.9
    for nr in range(len(leute) - 1, -1, -1):
        rollen[nr].gehe(orte[nr])
        _podest_aufruf(r, m, rollen, zeigen, nr)
        if nr == 0:
            for k in zu:
                k.pendel = 34
        yield 0.75
    yield 3.0


def _kapsel_verglueht(r, m) -> bool:
    """Auf dem Podest bleibt von einer Kapsel nichts liegen (gemeldet: die
    Wrackteile lagen "so komisch drauf"). In dem Augenblick, in dem sie ihre
    Wand absprengt, geht sie in einem Feuerball auf: die vier Teile rasen
    auseinander und vergluehen im Flug, der Bodenring ist im Feuer weg."""
    welt = r.b.welt
    feld = pygame.Rect(int(m.x - 185), int(m.y - 110), 370, 170)
    for f in welt.effekte:
        if not feld.collidepoint(f.x, f.y):
            continue
        if f.art == "hk_offen":
            f.dauer = 0.01
            p = V(f.x, f.y)
            r.explosion(p, 44)
            effekte.knall(welt, p, 0, "c4")      # gross genug, dass die Teile darin verschwinden
            r.funken(p, 34)
            r.beben(2.5)
        elif f.art == "hk_teil" and f.prallt:
            f.prallt = False
            f.liegt = 0.0
            f.dauer = 0.2
            f.vx, f.vy, f.vz, f.g = f.vx * 4.2, f.vy * 3.0, f.vz * 2.2, 120.0
        elif f.art in ("brocken", "fetzen", "stueck") and f.z <= 0.5 and f.dauer > f.alter + 0.2:
            f.dauer = f.alter + 0.2              # Truemmer rollen nicht auf dem Block herum
    return True


@szene("p_panzer", "podest", "VORFAHRT", "Der erste Platz kommt nicht zu Fuß. Er bleibt gleich oben stehen.",
       karte="", dauer=17)
def _p_panzer(r):
    """Statt Block 1 steht dort eine Rampe. Der Panzer von Platz 1 faehrt sie
    hinauf, dreht den Turm zum Publikum, und wer drin sitzt, steigt oben aus:
    der Panzer IST der Block."""
    f = r.feld(18, 14).kulisse(0.7)
    m = f.mitte + V(0, -60)
    leute = _podest_leute(r)
    orte = _podest_bauen(r, m, ohne_ersten=True)
    _podest_licht(r, m)
    rollen, zeigen = [None] * 3, [None] * 3
    for nr in range(1, len(leute)):
        d = leute[nr]
        rollen[nr] = r.figur(orte[nr], d.get("team", -1), d.get("skin", ""), d.get("waffe") or "sturm", 90)
        rollen[nr].schau(m + V(0, 400))
    erster = leute[0]
    p = r.wagen("panzer", m + V(0, 222), -90, max(0, erster.get("team", -1)), erster.get("skin", ""))
    p.schau(m + V(0, -400))
    r.lichter.append((p, 260, (255, 240, 206), 46))
    zu = r.trupp([m + V(x, y) for x, y in ((-160, 84), (-118, 98), (-78, 110), (82, 108), (120, 98), (160, 86))], 0,
                 blick=-90)
    for i, k in enumerate(zu):
        k.k.team = i % 2
        k.schau(p)
    _podest_schilder(r, leute, rollen, zeigen)
    # Erst die Luecke zeigen: zwei stehen schon, in der Mitte fehlt jemand.
    r.kamera(m + V(0, -24), 0.62)
    yield 0.4
    for nr in range(len(leute) - 1, 0, -1):
        _podest_aufruf(r, m, rollen, zeigen, nr)
        yield 0.5
    for nr in range(1, len(leute)):
        r.blase(rollen[nr], "?", 0.9)
        rollen[nr].schau(p)
    yield 0.4
    p.fahre(m + V(0, -108), hoechst=110)
    r.fahrt(m + V(0, 64), 0.9, 0.9)
    yield from r.bis(lambda: p.pos.y < m.y + 128, 5.0)
    p.hoechst = 66
    r.beben(1.6)                                   # die Ketten greifen auf der Rampe
    r.klang("buggy_aufprall", 0.5)
    r.fahrt(m + V(0, -30), 2.2, 0.7)
    yield from r.bis(lambda: p.pos.y < m.y - 62, 5.0)
    p.halt()
    r.beben(1.2)
    r.lichter = [x for x in r.lichter if x[0] is not p]
    p.schau(m + V(0, 500))                         # der Turm dreht sich zum Publikum
    yield from r.bis(lambda: abs((p.b.aufbau - 90.0 + 180.0) % 360.0 - 180.0) < 6.0, 4.5)
    yield 0.3
    rollen[0] = _AufDemTurm(r, p, erster)
    r.klang("buggy_tuer", 0.9)
    yield 0.7
    for nr in range(1, len(leute)):
        rollen[nr].schau(m + V(0, 400))
    r.fahrt(m + V(0, -52), 1.4, 0.62)
    _podest_aufruf(r, m, rollen, zeigen, 0)
    for k in zu:
        k.schau(m)
        k.pendel = 34
    yield 4.0


class _AufDemTurm:
    """Wer aus der Turmluke steigt und oben stehen bleibt. Gemalt, weil Tuerme
    ueber allen Figuren gezeichnet werden: eine Figur der Welt stuende hier
    unter dem Turm. Vom Augenblick des Aussteigens an sitzt niemand mehr drin."""

    def __init__(self, r, wagen, d: dict) -> None:
        self.r, self.wagen, self.start = r, wagen, r.t
        k = wagen.k
        r.b._fahrzeug_loesen(k)
        r.b.loeschen(k)
        wagen.k = None
        team, skin = d.get("team", -1), d.get("skin", "")
        vorsatz = ("rot_", "blau_")[team] if team in (0, 1) else ""
        n = figuren.bildname(skin, vorsatz, d.get("waffe") or "sturm")
        self.bild = n if r.app.bilder.mass(n) else figuren.bildname(skin, vorsatz)
        r.malen.append(self.malen)

    @property
    def pos(self) -> V:
        t = max(0.0, min(1.0, (self.r.t - self.start) / 0.6))
        # Aus der Luke heraus und einen Schritt auf das Turmdach.
        return self.wagen.b.pos + V(0, -4 - 10 * math.sin(math.pi * t) - 4 * t)

    def malen(self, ziel, regie) -> None:
        t = max(0.0, min(1.0, (regie.t - self.start) / 0.6))
        g = (0.82 + 0.18 * t) / max(0.4, regie.b.kamera.zoom)
        s = regie.app.bilder.gedreht(self.bild, 90.0 + math.sin(regie.t * 1.6) * 16.0)
        s = pygame.transform.scale(s, (int(s.get_width() * g), int(s.get_height() * g)))
        q = regie.b.kamera.zu_bild(self.pos)
        sch = pygame.mask.from_surface(s).to_surface(setcolor=(8, 6, 6, 130), unsetcolor=(0, 0, 0, 0))
        ziel.blit(sch, sch.get_rect(center=(q.x + 4 * g, q.y + 7 * g)))
        ziel.blit(s, s.get_rect(center=q))
