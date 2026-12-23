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
from .font import SCHRIFT
from .sequenz import V, szene

ABEND = (255, 206, 160)
NACHT = (92, 108, 150)
GRAU = (150, 156, 170)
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


@szene("s_parade", "sieg", "PARADE", "Alles, was noch fährt, fährt jetzt im Kreis.", karte="", dauer=9.5)
def _parade(r):
    f = r.feld(28, 10).kulisse()
    t = _team(r)
    r.ton = ABEND
    zug = [r.wagen(a, f(x, 3.6), 0, t) for a, x in (("buggy", 7), ("panzer", 3), ("schreiter", -1), ("krad", -4))]
    for w in zug:
        w.fahre(f(60, 3.6), hoechst=74)
    zu = r.trupp([f(5 + 2.6 * i, 6.6 + 0.4 * (i % 2)) for i in range(7)], t, blick=-90)
    huhn = r.tier("huhn", f(10, 6.2))
    for k in zu:
        k.schau(zug[1])
    r.kamera(f(6, 5), 0.7)
    r.fahrt(f(15, 5), 7.0, 0.85, "gerade")
    r.klang("won_match", 0.7)
    yield 1.6
    _sieg_titel(r, "BITTE WINKEN SIE MIT BEIDEN HÄNDEN")
    huhn.huepft = 5
    huhn.gehe(f(22, 5.6), tempo=70)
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


@szene("s_huhn", "sieg", "DAS MASKOTTCHEN", "Ein Huhn, ein Panzer, keine Fragen.", karte="", dauer=9)
def _maskottchen(r):
    f = r.feld(24, 9).kulisse()
    t = _team(r)
    r.ton = ABEND
    p = r.wagen("panzer", f(2, 4), 0, t)
    huhn = _Punkt(p.pos)
    r.spur(lambda dt: huhn.pos.update(p.pos + V(-6, -4)) or True)

    def sitzen(ziel, regie):
        # Gemalt, damit es obenauf sitzt: als Tier der Welt stuende es unter
        # dem Panzer.
        s = regie.app.bilder.gedreht(K.TIERE["huhn"].get("bild", "tier_huhn"), math.sin(regie.t * 2) * 30)
        g = 1.5 / max(0.4, regie.b.kamera.zoom)
        s = pygame.transform.scale(s, (int(s.get_width() * g), int(s.get_height() * g)))
        q = regie.b.kamera.zu_bild(huhn.pos) + V(math.sin(regie.t * 7), abs(math.sin(regie.t * 5)) * -3)
        ziel.blit(s, s.get_rect(center=q))
    r.malen.append(sitzen)
    leute = r.trupp([f(5 + 2.4 * i, 1.4 if i % 2 else 6.8) for i in range(8)], t)
    for k in leute:
        k.schau(huhn)
    p.fahre(f(40, 4), hoechst=52)
    r.kamera(f(4, 4), 0.5)
    r.folge(p, (14, 0))
    r.klang("won_match", 0.7)
    yield 1.8
    _sieg_titel(r, "ALLE ENTSCHEIDUNGEN TRAF DAS HUHN")
    for i, k in enumerate(leute):
        r.nach(0.35 * i, lambda k=k: k.gehe(k.pos + V(180, 0), gang=0.8))
    yield 3.2
    r.blase(huhn, "GACK", 1.4)
    yield 1.6
    r.sprich("FUNK", "Jawohl, Kommandant.")
    yield 2.2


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
       karte="", dauer=9)
def _rueckzug(r):
    f = r.feld(26, 10).kulisse()
    t = _team(r)
    r.ton, r.wetter = GRAU, "asche"
    leute = r.trupp([f(20 + (i % 3), 1.6 + 1.5 * i) for i in range(5)], t)
    leute.append(r.held(f(23, 5), 180))
    for i, k in enumerate(leute):
        r.nach(0.12 * i, lambda k=k: k.gehe(V(f(-14, 0).x, k.pos.y), gang=1.0))
    r.kamera(f(18, 5), 0.8)
    r.fahrt(f(8, 5), 3.6, 0.8, "gerade")
    for i in range(6):
        r.nach(0.4 * i, lambda i=i: (r.explosion(f(24 - 1.6 * i, 1 + (i * 3) % 8), 70), r.beben(2)))
    r.sprich("FUNK", "Wir ziehen uns geordnet zurück!")
    yield 3.8
    r.fahrt(f(6, 5), 0.6, 0.7)
    _nieder_titel(r, "ABER DAS TEMPO WAR GUT")
    r.klang("lost_match", 0.7)
    yield 2.0
    einer = leute[2]
    einer.k.pos = f(-6, 4.6)
    einer.gehe(f(6, 4.8))
    helm = r.ding("medkit", f(6.6, 4.8))
    yield 1.5
    r.blase(einer, "MEINS", 0.9)
    helm.ab()
    einer.gehe(f(-16, 4.6))
    yield 1.6


@szene("n_panne", "niederlage", "PANNE", "Der Fluchtwagen floh als Erster.", karte="", dauer=9.5)
def _panne(r):
    f = r.feld(16, 10).kulisse()
    m = f.mitte
    t = _team(r)
    r.ton = GRAU
    w = r.wagen("buggy", m, 12, t, leer=True)

    def qualm(ziel, regie):
        # Ein duenner Faden aus der Haube. Die Rauchwolke des Spiels deckt
        # alles zu, was man hier sehen soll.
        for i in range(14):
            alter = (regie.t * 0.42 + i / 14.0) % 1.0
            q = regie.b.kamera.zu_bild(m + V(22 + 14 * math.sin(alter * 6 + i), -4 - 90 * alter))
            s = _ballen(int(4 + 16 * alter), int(120 * (1 - alter)))
            ziel.blit(s, s.get_rect(center=q))
    r.malen.append(qualm)
    leute = r.trupp([m + V(-10, 46), m + V(44, 40), m + V(52, -36)], t)
    leute.append(r.held(m + V(-54, 20), 0))
    for k in leute:
        k.schau(w)
    r.kamera(m, 0.45)
    r.fahrt(m, 6.0, 0.62)
    yield 1.0
    r.sprich("FAHRER", "Er macht so ein Geräusch.")
    yield 2.0
    r.sprich("SANITÄTERIN", "Was für eins?")
    yield 1.7
    r.sprich("FAHRER", "Keins.")
    yield 1.4
    for k in leute:
        k.gehe(k.pos + V(-560, 0), gang=0.35)
    r.klang("lost_match", 0.7)
    _nieder_titel(r, "ZU FUSS IST AUCH SCHÖN")
    yield 3.0


_QUALM: dict = {}


def _ballen(rad: int, deck: int) -> pygame.Surface:
    """Ein weicher grauer Ballen, gemerkt."""
    schluessel = (rad, deck // 12)
    s = _QUALM.get(schluessel)
    if s is None:
        s = pygame.Surface((2 * rad, 2 * rad), pygame.SRCALPHA)
        for i in range(3):
            pygame.draw.circle(s, (150 + 14 * i, 146 + 14 * i, 142 + 14 * i, (deck // 12) * 12), (rad, rad),
                               max(1, rad - i * rad // 4))
        _QUALM[schluessel] = s
    return s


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
    r.ton, r.wetter = (120, 134, 164), "regen"
    k = r.held(m, 90)
    k.schau(m + V(0, 300))
    r.kamera(m + V(0, -10), 0.36)
    r.fahrt(m, 7.0, 0.9)
    yield 1.6
    r.sprich("FUNK", "Hier regnet es nie, haben sie gesagt.")
    yield 2.6
    r.klang("lost_match", 0.7)
    _nieder_titel(r, "NASS UND ZWEITER")
    k.gehe(m + V(-300, 60), gang=0.3)
    yield 3.4


@szene("n_abschlepp", "niederlage", "ABSCHLEPPDIENST", "Wer verliert, räumt auf.", karte="", dauer=9.5)
def _abschlepp(r):
    f = r.feld(24, 9).kulisse()
    t = _team(r)
    r.ton = GRAU
    wracks = [r.wagen(a, f(x, y), w, t, leer=True) for a, x, y, w in (
        ("panzer", 14, 3, 30), ("buggy", 18, 6, 200), ("panzerwagen", 10, 6, 100))]
    for w in wracks:
        w.zerstoeren()
    r.b.schritt(K.FIXED_DT)
    tross = r.wagen("trosswagen", f(-1, 4.6), 0, t)
    tross.fahre(f(7, 4.6), hoechst=70)
    r.kamera(f(13, 4.5), 0.9)
    r.fahrt(f(9, 4.5), 4.0, 0.8)
    yield 2.8
    r.sprich("LAGERIST", "Die waren alle geliehen.")
    yield 2.4
    r.sprich("FUNK", "Von wem?")
    yield 1.4
    r.sprich("LAGERIST", "Von den anderen.")
    r.klang("lost_match", 0.7)
    _nieder_titel(r, "DIE KAUTION IST WEG", 2.6)
    yield 2.9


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
    r.trupp([m + V(120, -30 + 26 * i) for i in range(3)], 1)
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

# Je Platz: Versatz des Blocks, Groesse, Farbe der Zahl.
_BLOECKE = ((V(0, -16), (66, 54), (240, 192, 84)), (V(-78, 2), (62, 46), (196, 204, 212)),
            (V(78, 8), (62, 42), (206, 134, 84)))


def _podest_leute(r) -> list:
    return [dict(d) for d in (r.lage.get("podest") or _BEISPIEL)[:3]]


def _podest_bauen(r, m) -> list:
    """Drei Betonbloecke als Bild auf den Boden. Gibt die Standorte zurueck."""
    orte = []
    for nr, (ab, (b, h), farbe) in enumerate(_BLOECKE):
        tief = (15, 9, 5)[nr]
        s = pygame.Surface((b + 8, h + tief + 8), pygame.SRCALPHA)
        pygame.draw.rect(s, (0, 0, 0, 90), (6, 8, b, h + tief))
        pygame.draw.rect(s, (58, 52, 48), (2, 2, b, h + tief))
        pygame.draw.rect(s, (128, 120, 110), (2, 2, b, h))
        pygame.draw.rect(s, (150, 142, 130), (2, 2, b, 3))
        pygame.draw.rect(s, (30, 26, 24), (2, 2, b, h + tief), 1)
        for i in range(9):
            x, y = 6 + (i * 29 + nr * 13) % (b - 10), 7 + (i * 17) % (h - 10)
            s.fill((112, 104, 95), (x, y, 2 + i % 3, 1))
        pygame.draw.rect(s, farbe, (4, h + 3, b - 4, 2))
        SCHRIFT.zeichnen(s, str(nr + 1), 2 + b // 2, h - 11, farbe, 1, ausrichtung="mitte")
        r.dekal(s, m + ab + V(0, tief / 2))
        orte.append(m + ab - V(0, 4))
    return orte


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
    r.ton = (84, 86, 108)
    r.lichter = [(m + V(0, -10), 300, (255, 246, 228), 0)]


def _podest_blicke(rollen, m) -> None:
    for k in rollen:
        if k is not None:
            k.schau(m + V(0, 400))


@szene("p_marsch", "podest", "EINMARSCH", "Die besten drei gehen selbst hin.", karte="", dauer=9.5)
def _p_marsch(r):
    f = r.feld(16, 10).kulisse(0.7)
    m = f.mitte
    leute = _podest_leute(r)
    orte = _podest_bauen(r, m)
    _podest_licht(r, m)
    zu = r.trupp([m + V(-150 + 50 * i, 104 + 8 * (i % 2)) for i in range(7)], 0, blick=-90)
    for i, k in enumerate(zu):
        k.k.team = i % 2
        k.schau(m)
    rollen, zeigen = [None] * 3, [None] * 3
    for nr, d in enumerate(leute):
        von = m + (V(0, -140), V(-214, 10), V(214, 14))[nr]
        rollen[nr] = r.figur(von, d.get("team", -1), d.get("skin", ""), d.get("waffe") or "sturm", 90)
    _podest_schilder(r, leute, rollen, zeigen)
    r.kamera(m, 0.62)
    r.fahrt(m + V(0, -14), 6.5, 0.46)
    for nr in range(len(leute) - 1, -1, -1):
        rollen[nr].gehe(orte[nr], gang=0.9)
        yield from r.bis(lambda nr=nr: rollen[nr].da, 2.0)
        rollen[nr].schau(m + V(0, 400))
        zeigen[nr] = r.t
        r.klang("trefferzeichen_toedlich" if nr else "won_match", 0.6)
        if nr == 0:
            r.beben(1.5)
            for k in zu:
                k.pendel = 34
        yield 0.35
    yield 3.2


@szene("p_kapseln", "podest", "PUNKTLANDUNG", "Drei Kapseln, drei Blöcke, keine Übung.", karte="", dauer=9)
def _p_kapseln(r):
    f = r.feld(16, 10).kulisse(0.7)
    m = f.mitte
    leute = _podest_leute(r)
    orte = _podest_bauen(r, m)
    _podest_licht(r, m)
    rollen, zeigen = [None] * 3, [None] * 3
    _podest_schilder(r, leute, rollen, zeigen)
    r.kamera(m, 0.72)
    r.klang("anflug", 0.6)
    for nr in range(len(leute) - 1, -1, -1):
        d = leute[nr]
        k = r.kapsel(orte[nr], d.get("team", -1))
        if k is None:
            k = r.figur(orte[nr], d.get("team", -1), d.get("skin", ""), d.get("waffe") or "sturm", 90)
        k.k.skin = d.get("skin", "") if d.get("skin", "") in K.FIGUREN else ""
        k.k.team = d.get("team", -1)
        rollen[nr] = k
        k.schau(m + V(0, 400))
        yield 0.5
    yield 2.0
    r.fahrt(m + V(0, -14), 3.0, 0.46)
    for nr in range(len(leute) - 1, -1, -1):
        rollen[nr].gehe(orte[nr])
        zeigen[nr] = r.t
        r.klang("trefferzeichen_toedlich" if nr else "won_match", 0.6)
        yield 0.55
    yield 3.4


@szene("p_panzer", "podest", "VORFAHRT", "Der erste Platz kommt nicht zu Fuß.", karte="", dauer=10.5)
def _p_panzer(r):
    f = r.feld(22, 11).kulisse(0.7)
    m = f.mitte + V(40, 0)
    leute = _podest_leute(r)
    orte = _podest_bauen(r, m)
    _podest_licht(r, m)
    rollen, zeigen = [None] * 3, [None] * 3
    for nr in range(1, len(leute)):
        d = leute[nr]
        rollen[nr] = r.figur(orte[nr], d.get("team", -1), d.get("skin", ""), d.get("waffe") or "sturm", 90)
    erster = leute[0]
    p = r.wagen("panzer", m + V(-370, -92), 0, max(0, erster.get("team", 0)))
    p.fahre(m + V(-20, -92), hoechst=150)
    _podest_schilder(r, leute, rollen, zeigen)
    r.kamera(m, 0.6)
    for nr in range(len(leute) - 1, 0, -1):
        zeigen[nr] = r.t
        rollen[nr].schau(p)
        r.klang("trefferzeichen_toedlich", 0.5)
        yield 0.5
    r.fahrt(m + V(-20, -36), 1.6, 0.8)
    yield from r.bis(lambda: p.pos.x > m.x - 90, 4.0)
    p.halt()
    rollen[0] = r.figur(m + V(-20, -50), erster.get("team", -1), erster.get("skin", ""),
                        erster.get("waffe") or "sturm", 90)
    r.klang("buggy_tuer", 0.8)
    rollen[0].gehe(orte[0], gang=0.8)
    yield 0.8
    r.fahrt(m + V(0, -14), 1.8, 0.46)
    _podest_blicke(rollen, m)
    zeigen[0] = r.t
    r.klang("won_match", 0.7)
    r.beben(1.5)
    yield 4.2
