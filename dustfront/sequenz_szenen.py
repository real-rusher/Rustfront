"""
DUSTFRONT - Zwischensequenzen: Vorspann, Spielarten, Ereignisse (seit 0.34.225)
==============================================================================

Jede Szene ist eine Funktion mit `@szene(...)` davor. Sie bekommt die Regie
(sequenz.Regie) und wartet mit `yield sekunden`. Ortsangaben sind Kacheln in
einem freien Feld der Karte: `f(3, 2)`.

Bewusst keine Geschichte: das hier sind Bilder zum Spiel, kein Storymodus.
"""

from __future__ import annotations

import math

import pygame

from . import config as K
from .font import SCHRIFT
from .sequenz import V, szene

ABEND = (255, 206, 160)
NACHT = (92, 108, 150)
MORGEN = (255, 226, 196)
KALT = (206, 222, 244)


def _reihe(f, x: float, y: float, zahl: int, dx: float = 0.0, dy: float = 1.4) -> list:
    return [f(x + dx * i, y + dy * i) for i in range(zahl)]


def ring(mitte, zahl: int, weite: float, ab: float = 0.0) -> list:
    return [V(mitte) + V(weite, 0).rotate(ab + i * 360.0 / zahl) for i in range(zahl)]


# ══════════════════════════════════════════════════════════════════
# Vorspann
# ══════════════════════════════════════════════════════════════════

@szene("vorspann", "vorspann", "STAUB", "Der Vorspann des Spiels.", karte="staubtal_offen", dauer=27)
def _vorspann(r):
    f = r.feld(26, 12).kulisse()
    r.ton, r.wetter = ABEND, "staub"
    r.tafel("KEIN REGEN.", 1.7)
    yield 1.8
    huhn = r.tier("huhn", f(4, 6))
    r.kamera(f(8, 6), 0.6)
    r.auf(1.0)
    huhn.gehe(f(9, 6.4), tempo=26)
    r.fahrt(f(9, 6), 3.2, 0.7)
    yield 3.2
    r.schwarz = 1.0
    r.tafel("KEIN FUNK.", 1.6)
    yield 1.7
    a = r.figur(f(2, 5), 0, "nomad", "sturm", 0)
    b = r.figur(f(1, 6.3), 0, "sanitaeter", "mp", 0)
    c = r.figur(f(0, 4), 0, "mg_schuetze", "lmg", 0)
    huhn.gehe(f(24, 11), tempo=60)
    r.kamera(f(5, 5), 0.75)
    r.auf(0.4)
    for w, y in ((a, 5), (b, 6.3), (c, 4)):
        w.gehe(f(13, y), gang=0.55)
    r.fahrt(f(10, 5), 4.0, 1.0)
    yield 3.4
    r.schwarz = 1.0
    r.tafel("KEIN PLAN.", 1.5)
    yield 1.6
    p = r.wagen("panzer", f(23, 5), 180, 1)
    for w, y in ((a, 5), (b, 7.5), (c, 2.5)):
        w.halt().schau(p)
    r.kamera(f(15, 5), 0.9)
    r.auf(0.15)
    r.blase(a, "!")
    yield 0.8
    p.schau(a).haelt = True
    a.druecke("dash").gehe(f(12, 9))
    b.gehe(f(8, 10))
    c.gehe(f(10, 1)).haelt = True
    yield 0.9
    p.haelt = False
    r.explosion(f(12, 5), 90)
    r.beben(4)
    a.haelt = b.haelt = True
    a.schau(p), b.schau(p)
    r.fahrt(f(15, 5), 2.5, 1.25)
    yield 1.6
    r.zeitlupe(0.25)
    p.zerstoeren()
    r.beben(5)
    yield 2.0
    r.zeitlupe(1.0)
    for w in (a, b, c):
        w.ruhe()
    r.schwarz = 1.0
    r.tafel("ABER JEDE MENGE MUNITION.", 2.0)
    yield 2.1
    g = r.feld(24, 14, nr=1).kulisse(1.0)
    r.trupp(_reihe(g, 2, 3, 5), 0)
    wagen = [r.wagen("panzer", g(1, 2), 0, 0), r.wagen("panzerwagen", g(0, 6), 0, 0),
             r.wagen("schreiter", g(1, 11), 0, 0)]
    for i, w in enumerate(wagen):
        w.fahre(g(22, (2, 6, 11)[i]), hoechst=70)
    leute = [x for x in r.b.rollen if hasattr(x, "gang")][3:]
    for i, w in enumerate(leute):
        w.gehe(g(22, 3 + 1.4 * i), gang=0.6)
    r.kamera(g(4, 7), 1.0)
    r.auf(0.3)
    r.fahrt(g(12, 7), 7.0, 1.5)
    yield 2.6
    for i in range(3):
        r.nach(0.4 + i * 0.5, lambda i=i: (r.explosion(g(18 + i, 3 + 4 * i), 80), r.beben(2)))
    r.titel("DUSTFRONT", "SCHROTT, STAUB UND SCHLECHTE ENTSCHEIDUNGEN", 5.0, K.C_AMBER)
    yield 4.6
    r.zu(0.6)
    yield 0.7


# ══════════════════════════════════════════════════════════════════
# Spielarten - vor der Runde
# ══════════════════════════════════════════════════════════════════

@szene("m_pvp", "spielart", "SECHS UND EIN HUHN", "PVP: Alle warten darauf, dass einer blinzelt.",
       karte="", dauer=9.5, fuer="pvp")
def _pvp(r):
    f = r.feld(16, 10).kulisse()
    m = f.mitte
    skins = ("nomad", "viper", "ronin", "wolf", "ghost", "jackal")
    leute = [r.figur(p, -1, skins[i], w, 0) for i, (p, w) in enumerate(
        zip(ring(m, 6, 128, 12), ("revolver", "schrot", "sturm", "mp", "unterhebel", "doppelflinte")))]
    for i, k in enumerate(leute):
        k.blick_winkel = (m - k.pos).as_polar()[1]
        k.schau(m)
        k.pendel = 26
    huhn = r.tier("huhn", m - V(150, -30))
    huhn.gehe(m + V(-14, 4), m + V(20, -6), tempo=44)
    r.kamera(m, 0.95)
    r.fahrt(m, 5.5, 0.62)
    yield 2.0
    r.blase(leute[1], "...")
    yield 1.6
    r.blase(leute[4], "?")
    yield 1.6
    r.blase(huhn, "GACK", 0.9)
    yield 0.7
    for i, k in enumerate(leute):
        k.pendel = 0
        k.schau(leute[(i + 3) % 6]).haelt = True
    huhn.gehe(m + V(10, 260), tempo=190)
    r.fahrt(m, 0.4, 0.9)
    r.beben(3)
    yield 1.1
    r.titel("PVP", "JEDER GEGEN JEDEN. AUCH DU.", 2.4)
    for k in leute:
        k.gehe(k.pos + (k.pos - m) * 1.6)
    yield 2.3


@szene("m_pve", "spielart", "RÜCKEN AN RÜCKEN", "PVE: Drei Leute, eine Lampe, sehr viele Zähne.",
       karte="", dauer=10, fuer="pve")
def _pve(r):
    f = r.feld(20, 12).kulisse()
    m = f.mitte
    r.ton = NACHT
    leute = r.trupp(ring(m, 3, 26, 90), 0, ("mg_schuetze", "nomad", "sanitaeter"), ("lmg", "sturm", "schrot"))
    for i, k in enumerate(leute):
        k.schau(m + (k.pos - m) * 10)
        k.pendel = 20
    r.lichter = [(k, 230, (255, 240, 206), 52) for k in leute] + [(m, 60, (190, 180, 160), 0)]
    r.kamera(m, 0.55)
    r.ort("IRGENDWO DRAUSSEN", "ES IST ZU STILL")
    r.fahrt(m, 4.0, 0.9)
    yield 2.4
    r.klang("speien", 0.3)
    r.blase(leute[1], "?")
    yield 1.4
    horde = []
    for i, p in enumerate(ring(m, 26, 300, 5)):
        art = ("laeufer", "laeufer", "renner", "laeufer", "brecher")[i % 5]
        horde.append(r.zombie(art, p + V(r.rnd.uniform(-30, 30), r.rnd.uniform(-30, 30))))
    r.fahrt(m, 2.2, 1.35)
    for i, k in enumerate(leute):
        k.pendel = 0
        naechste = sorted(horde, key=lambda z: z.pos.distance_to(k.pos + (k.pos - m) * 8))
        k.schau(naechste[0]).haelt = True
    yield 2.4
    r.titel("PVE", "ZUSAMMEN DURCHHALTEN, WELLE FÜR WELLE", 3.2)
    for _ in range(6):
        for k in leute:
            leben = [z for z in horde if z.lebt]
            if leben:
                k.schau(min(leben, key=lambda z: z.pos.distance_to(k.pos)))
        yield 0.5


@szene("m_pvpve", "spielart", "SCHLECHTER ZEITPUNKT", "PVPVE: Zwei streiten. Der Dritte ist viele.",
       karte="", dauer=11.0, fuer="pvpve")
def _pvpve(r):
    f = r.feld(18, 10).kulisse()
    m = f.mitte
    a = r.figur(m - V(90, 0), 0, "ronin", "sturm", 0)
    b = r.figur(m + V(90, 0), 1, "viper", "mp", 180)
    a.schau(b), b.schau(a)
    r.kamera(m, 0.6)
    r.fahrt(m, 3.0, 0.75)
    yield 1.4
    r.blase(a, "!", 0.8)
    r.blase(b, "!", 0.8)
    yield 1.2
    horde = [r.zombie(("renner", "laeufer")[i % 2], m + V(r.rnd.uniform(-150, 150), 230 + 14 * i))
             for i in range(11)]
    r.fahrt(m + V(0, 40), 1.4, 1.1)
    yield 1.0
    for k in (a, b):
        k.schau(m + V(0, 220))
    r.blase(a, "?!", 0.7)
    yield 0.6
    a.haelt = b.haelt = True
    a.gehe(m - V(34, 20)), b.gehe(m + V(34, -20))
    for _ in range(7):
        for k in (a, b):
            leben = [z for z in horde if z.lebt]
            if leben:
                k.schau(min(leben, key=lambda z: z.pos.distance_to(k.pos)))
        yield 0.4
    for z in horde:
        if z.lebt:
            r.b.toeten(z)
    a.ruhe(), b.ruhe()
    r.fahrt(m, 1.0, 0.6)
    yield 0.8
    a.schau(b), b.schau(a)
    r.blase(b, "...", 1.0)
    yield 1.0
    r.titel("PVPVE", "ERST DIE ZOMBIES. DANN IHR.", 2.2)
    yield 2.0


@szene("m_team", "spielart", "DIE LINIE", "TEAM: Links Rot, rechts Blau, in der Mitte nichts Gutes.",
       karte="", dauer=9, fuer="team")
def _team(r):
    f = r.feld(26, 11).kulisse()
    rot = r.trupp(_reihe(f, 1, 1.5, 6, 0.0, 1.6), 0, blick=0)
    blau = r.trupp(_reihe(f, 24, 1.5, 6, 0.0, 1.6), 1, blick=180)
    for i, k in enumerate(rot):
        k.gehe(f(9 + (i % 2), 1.5 + 1.6 * i), gang=0.6)
    for i, k in enumerate(blau):
        k.gehe(f(16 - (i % 2), 1.5 + 1.6 * i), gang=0.6)
    r.kamera(f(2, 5), 0.8)
    r.fahrt(f(9, 5), 2.6, 0.8, "gerade")
    yield 2.2
    r.schwarz = 1.0
    yield 0.12
    r.kamera(f(23, 5), 0.8)
    r.schwarz = 0.0
    r.fahrt(f(16, 5), 2.4, 0.8, "gerade")
    yield 2.2
    r.kamera(f(12.5, 5), 1.0)
    r.fahrt(f(12.5, 5), 3.5, 1.25)
    for k, g in zip(rot, blau):
        k.schau(g), g.schau(k)
    yield 0.7
    r.titel("ROT GEGEN BLAU", "BLEIB BEI DEINEN LEUTEN", 2.8)
    yield 1.4
    for k in rot + blau:
        k.haelt = True
    r.beben(2)
    yield 1.6


@szene("m_versus", "spielart", "HIGH NOON", "VERSUS: Ein Leben, eine Runde, ein Strohballen.",
       karte="", dauer=9.5, fuer="versus")
def _versus(r):
    f = r.feld(20, 9).kulisse()
    m = f.mitte
    r.ton, r.wetter = ABEND, "staub"
    a = r.figur(m - V(210, 0), 0, "nomad", "revolver", 0)
    b = r.figur(m + V(210, 0), 1, "wolf", "revolver", 180)
    ballen = r.ding("gestruepp", m + V(160, -70), 0, 7)
    ballen.dreh, ballen.huepft = -260, 5
    ballen.gehe(m + V(-260, 60), tempo=70)
    r.kamera(m - V(170, 0), 0.5)
    r.ort("KURZ VOR ZWÖLF", "NIEMAND HAT ES EILIG")
    yield 1.8
    r.kamera(m + V(170, 0), 0.5)
    yield 1.6
    r.kamera(m, 0.95)
    r.fahrt(m, 3.0, 0.85)
    a.gehe(m - V(150, 0), gang=0.35)
    b.gehe(m + V(150, 0), gang=0.35)
    yield 2.0
    for i, z in enumerate(("3", "2", "1")):
        r.titel(z, "", 0.6, K.C_AMBER)
        r.klang("menue", 0.5)
        yield 0.6
    a.feuer(0.1), b.feuer(0.1)
    r.beben(3)
    r.blitz(0.4, 0.8)
    r.schwarz = 1.0
    yield 0.15
    r.titel("VERSUS", "EIN LEBEN JE RUNDE", 2.0)
    yield 2.0


@szene("m_huegel", "spielart", "MEIN KREIS", "HÜGEL: Es ist kein schöner Kreis. Aber es ist deiner.",
       karte="", dauer=9.5, fuer="huegel")
def _huegel(r):
    f = r.feld(18, 12).kulisse()
    m = f.mitte
    kreis = pygame.Surface((184, 184), pygame.SRCALPHA)
    pygame.draw.circle(kreis, (*K.C_AMBER, 34), (92, 92), 90)
    pygame.draw.circle(kreis, (*K.C_AMBER, 210), (92, 92), 90, 2)
    r.dekal(kreis, m)
    r.kamera(m, 0.7)
    a = r.figur(m - V(260, 60), 0, "gefreiter", "sturm", 0)
    a.gehe(m, gang=1.0)
    r.fahrt(m, 3.0, 0.62)
    yield 2.4
    a.pendel = 40
    r.blase(a, "MEINS", 1.2)
    yield 1.2
    andere = [r.figur(p, 1 if i % 2 else 0, s, w) for i, (p, s, w) in enumerate(zip(
        ring(m, 5, 270, 40), ("viper", "wolf", "jackal", "ronin", "havoc"),
        ("mp", "schrot", "lmg", "sturm", "doppelflinte")))]
    for i, k in enumerate(andere):
        k.gehe(ring(m, 5, 58, 40)[i]).schau(m)
    r.fahrt(m, 1.6, 1.0)
    a.pendel = 0
    yield 1.4
    r.blase(a, "UNSERS?", 1.1)
    yield 1.1
    for i, k in enumerate(andere):
        k.schau(andere[(i + 1) % 5]).haelt = True
    a.druecke("dash").gehe(m - V(0, 200))
    r.beben(3)
    r.titel("HÜGEL", "MEHR LEUTE IM KREIS ALS DIE ANDEREN", 2.8)
    yield 2.6


@szene("m_schlacht", "spielart", "ALLES, WAS ROLLT", "SCHLACHT: Zwei Armeen und sehr wenig Rücksicht.",
       karte="", dauer=12, fuer="schlacht")
def _schlacht(r):
    f = r.feld(30, 15).kulisse()
    kolonne = [r.wagen("panzer", f(1, 2), 0, 0), r.wagen("panzer", f(2, 11), 0, 0),
               r.wagen("panzerwagen", f(0, 6.5), 0, 0), r.wagen("buggy", f(4, 8.7), 0, 0)]
    for w, y in zip(kolonne, (2, 11, 6.5, 8.7)):
        w.fahre(f(26, y), hoechst=85)
    leute = r.trupp([f(3 + (i % 3), 3.6 + 0.9 * i) for i in range(7)], 0)
    for i, k in enumerate(leute):
        k.gehe(f(27, 3.6 + 0.9 * i), gang=0.7)
    r.kamera(f(2, 6), 0.8)
    r.ort("FRONTABSCHNITT", "VERSTÄRKUNG IST UNTERWEGS. SIE SIND ES.")
    r.fahrt(f(8, 6.5), 3.6, 1.0)
    yield 3.4
    for i in range(7):
        r.nach(0.35 * i, lambda i=i: (r.explosion(f(11 + (i * 5) % 9, 1 + (i * 4) % 12), 70 + 8 * (i % 3)),
                                      r.beben(2)))
    r.fahrt(f(14, 7), 3.0, 1.5)
    yield 1.2
    heli = r.wagen("kampfheli", f(-6, 4), 0, 0)
    heli.b.luft = True
    heli.b.hoehe = 90.0
    heli.fahre(f(40, 6), hoechst=400)
    for k in leute:
        k.haelt = True
    yield 2.0
    r.sprich("FUNK", "An alle: vorwärts. An den Rest: auch vorwärts.")
    yield 2.0
    r.titel("SCHLACHT", "PUNKTE EINNEHMEN, NACHSCHUB RUFEN, FRONT VERSCHIEBEN", 3.2)
    yield 3.0


@szene("m_stellung", "spielart", "BAUZEIT", "STELLUNG: Noch dreißig Sekunden. Wer hat den Hammer?",
       karte="", dauer=10.0, fuer="stellung")
def _stellung(r):
    f = r.feld(22, 11).kulisse()
    r.ton = MORGEN
    leute = r.trupp([f(4, 3), f(5, 6), f(3, 8)], 0, ("pionier", "gefreiter", "mg_schuetze"), ("mp", "sturm", "lmg"))
    r.kamera(f(8, 5), 0.8)
    r.ort("DAS LAGER", "BAUZEIT: 00:30")
    platz = [(10, 1), (10, 2), (10, 3), (10, 6), (10, 7), (10, 8)]
    for i, (x, y) in enumerate(platz):
        k = leute[i % 3]
        k.gehe(f(8.6, y))
        yield 0.55

        def setzen(x=x, y=y):
            f.bauen(K.SANDSACK, (x, y))
            r.staub(f(x, y), 16)
            r.klang("klebt", 0.5)
        setzen()
    r.sprich("PIONIER", "Hält. Vermutlich.")
    for k, y in zip(leute, (2, 4.5, 7)):
        k.gehe(f(8.2, y)).schau(f(22, y))
    yield 1.6
    r.beben(1.5)
    r.blase(leute[1], "!")
    feinde = [r.wagen("panzerwagen", f(24, 5), 180, 1)]
    feinde[0].fahre(f(17, 5), hoechst=80)
    r.trupp([f(23 + (i % 2), 1 + i * 1.5) for i in range(6)], 1)
    for k in r.b.rollen[-6:]:
        k.gehe(k.pos - V(260, 0), gang=0.8)
    r.fahrt(f(14, 5), 2.0, 1.15)
    yield 1.8
    for k in leute:
        k.haelt = True
    r.titel("STELLUNG", "BAUEN, HALTEN, NACHLADEN, WIEDERHOLEN", 3.0)
    yield 2.8


@szene("m_evakuierung", "spielart", "DER LETZTE FLUG", "EVAKUIERUNG: Der Pilot wartet nicht gern.",
       karte="", dauer=10.5, fuer="evakuierung")
def _evakuierung(r):
    f = r.feld(20, 12).kulisse()
    m = f.mitte
    r.ton = NACHT
    r.rauch(m)
    leute = r.trupp([m + V(-70, 40), m + V(-60, -44), m + V(76, 10)], 0, ("sanitaeter", "nomad", "funker"),
                    ("mp", "sturm", "schrot"))
    for k in leute:
        k.schau(k.pos + (k.pos - m) * 3)
        k.pendel = 30
    r.lichter = [(k, 200, (255, 236, 200), 48) for k in leute] + [(m, 210, (255, 120, 90), 0)]
    r.kamera(m, 0.7)
    r.sprich("FUNK", "Landezone ist markiert. Wo bleibt der Heli?")
    r.fahrt(m, 4.0, 1.0)
    yield 3.0
    heli = r.wagen("kampfheli", m + V(-420, -150), 20, 0)
    heli.b.luft = True
    heli.b.hoehe = 90.0
    heli.fahre(m + V(0, -10), hoechst=260)
    yield 0.6
    r.sprich("PILOT", "Zwei Minuten. Wer dann nicht drin ist, läuft.")
    horde = [r.zombie(("renner", "laeufer", "laeufer")[i % 3], p) for i, p in enumerate(ring(m, 16, 330, 10))]
    for k in leute:
        k.pendel = 0
        k.haelt = True
    for _ in range(8):
        for k in leute:
            leben = [z for z in horde if z.lebt]
            if leben:
                k.schau(min(leben, key=lambda z: z.pos.distance_to(k.pos)))
        yield 0.4
    r.titel("EVAKUIERUNG", "RELAIS HOCHFAHREN, HELI RUFEN, EINSTEIGEN", 3.2)
    for k in leute:
        k.gehe(m + (k.pos - m) * 0.4)
    yield 3.2


@szene("m_mechkoenig", "spielart", "ES GIBT NUR EINEN", "MECHKÖNIG: Ein Mech, viele Interessenten.",
       karte="", dauer=10.0, fuer="mechkoenig")
def _mechkoenig(r):
    f = r.feld(18, 12).kulisse()
    m = f.mitte
    leute = [r.figur(p, i % 2, s, w) for i, (p, s, w) in enumerate(zip(
        ring(m, 6, 150, 0), ("nomad", "viper", "ronin", "wolf", "havoc", "jackal"),
        ("sturm", "mp", "schrot", "lmg", "sturm", "mp")))]
    for k in leute:
        k.schau(m)
    r.ruf("schreiter", m, 0)
    r.vorspulen(4.6)
    r.kamera(m, 0.9)
    r.ort("GLEICH FÄLLT ETWAS", "BITTE ABSTAND HALTEN")
    r.fahrt(m, 3.0, 0.75)
    yield 1.0
    for k in leute:
        k.gehe(m + (k.pos - m) * 1.35)
    yield from r.bis(lambda: any(b.art == "schreiter" for b in r.b.fahrzeuge), 5.0)
    r.beben(3)
    yield 0.6
    for i, k in enumerate(leute):
        k.gehe(m + (k.pos - m) * 0.35)
        if i:
            k.haelt = True
            k.schau(leute[(i + 1) % 6])
    yield 1.6
    mechs = [b for b in r.b.fahrzeuge if b.art == "schreiter"]
    if mechs:
        r.b._einsteigen(leute[0].k, mechs[0])
        r.klang("mech_schritt", 0.8)
        r.fahrt(mechs[0].pos, 1.0, 0.7)
    for k in leute[1:]:
        k.ruhe().gehe(m + (k.pos - m) * 5)
        r.blase(k, "!", 0.8)
    yield 0.6
    r.titel("MECHKÖNIG", "WER DRINSITZT, REGIERT", 2.8)
    yield 2.6


@szene("m_konvoi", "spielart", "BITTE NICHT ÜBERHOLEN", "KONVOI: Die Fracht kommt an. So der Plan.",
       karte="", dauer=11.5, fuer="konvoi")
def _konvoi(r):
    f = r.feld(30, 9).kulisse()
    wagen = [r.wagen(a, f(x, 4), 0, 0) for a, x in (("panzerwagen", 9), ("trosswagen", 5), ("trosswagen", 1))]
    for w in wagen:
        w.fahre(f(40, 4), hoechst=62)
    neben = r.trupp([f(4, 2), f(7, 6.2), f(2, 6.2), f(9, 2)], 0, ("gefreiter", "funker", "nomad", "sanitaeter"))
    for k in neben:
        k.gehe(k.pos + V(1200, 0), gang=0.62)
        k.pendel = 22
    r.kamera(f(3, 4), 0.75)
    r.folge(wagen[1], (30, 0))
    r.ort("STRECKE 9", "LADUNG: WICHTIG. INHALT: GEHEIM.")
    yield 3.8
    r.sprich("FAHRER", "Sind wir bald da?")
    yield 1.9
    r.sprich("FUNK", "Nein.")
    yield 1.2
    r.explosion(wagen[0].pos + V(150, -20), 85)
    r.beben(3)
    r.blase(neben[0], "!")
    for w in wagen:
        w.halt()
    feinde = r.trupp([wagen[1].pos + V(150 + 40 * i, -190 + 14 * i) for i in range(5)], 1)
    for k in feinde:
        k.gehe(wagen[1].pos + V(80, -80)).haelt = True
        k.schau(wagen[1])
    for k in neben:
        k.halt().schau(feinde[0]).haelt = True
        k.pendel = 0
    r.fahrt(None, 1.0, 1.1)
    yield 1.4
    r.titel("KONVOI", "ROT BEGLEITET DEN WAGEN, BLAU HÄLT IHN AUF", 3.0)
    yield 2.8


@szene("m_beutezug", "spielart", "FUNDSACHEN", "BEUTEZUG: Gehört niemandem. Also allen.",
       karte="", dauer=10.5, fuer="beutezug")
def _beutezug(r):
    f = r.feld(20, 11).kulisse()
    m = f.mitte
    r.kamera(m, 0.9)
    r.ort("ABWURF VERZEICHNET", "BESITZER: UNBEKANNT")
    yield 0.8
    r.ruf("waffe_minigun", m + V(-30, 0), 0)
    r.ruf("medkit", m + V(70, 40), 0)
    r.fahrt(m, 2.5, 0.7)
    yield 2.8
    a = r.figur(m + V(-250, 20), 0, "schmuggler", "mp", 0)
    a.gehe(m + V(-60, 0), gang=0.7)
    yield 1.4
    r.blase(a, "OH.", 0.9)
    yield 0.9
    b = r.figur(m + V(260, -30), 1, "viper", "schrot", 180)
    c = r.figur(m + V(40, 200), 1, "wolf", "sturm", 270)
    b.gehe(m + V(60, -10)).schau(a)
    c.gehe(m + V(20, 70)).schau(a)
    r.fahrt(m, 1.2, 0.95)
    yield 1.1
    r.blase(b, "MEINS", 0.9)
    r.blase(c, "MEINS", 0.9)
    yield 0.6
    for k in (a, b, c):
        k.haelt = True
    r.beben(2)
    r.titel("BEUTEZUG", "ZOMBIES BRINGEN PUNKTE, DER BOSS EINEN MECH", 2.8)
    yield 2.6


@szene("m_sturmlandung", "spielart", "TÜREN AUF", "STURMLANDUNG: Aussteigen geht schneller als Einsteigen.",
       karte="", dauer=12, fuer="sturmlandung")
def _sturmlandung(r):
    from . import sequenz_ende
    yield from sequenz_ende.kapsel_innen(r, 4.2)
    f = r.feld(24, 13).kulisse()
    r.kamera(f(12, 6), 1.3)
    r.auf(0.25)
    for i, (x, y) in enumerate(((5, 3), (9, 9), (13, 4), (17, 8), (20, 3), (7, 6))):
        r.nach(0.35 * i, lambda x=x, y=y: r.kapsel(f(x, y), 0))
    r.fahrt(f(12, 6), 4.5, 1.0)
    yield 3.4
    r.beben(3)
    yield 1.0
    r.titel("STURMLANDUNG", "ZERSTÖRT IHRE FUNKMASTEN, BEVOR EURE FALLEN", 3.2)
    for rolle in r.b.rollen:
        if hasattr(rolle, "gang"):
            rolle.gehe(rolle.pos + V(260, 0), gang=0.9)
            rolle.haelt = True
    yield 3.2


@szene("m_ueberfall", "spielart", "AUF MEIN ZEICHEN", "ÜBERFALL: Lang, laut und schlecht gelaunt - die Kolonne.",
       karte="", dauer=13, fuer="ueberfall")
def _ueberfall(r):
    f = r.feld(32, 12).kulisse()
    f.bauen(K.BROCKEN, (14, 10), (15, 10), (18, 10), (19, 10))
    lauer = [r.held(f(14.5, 11.1), -90), r.figur(f(18.5, 11.1), 0, "wolf", "scharf", -90)]
    for k in lauer:
        k.schau(f(14, 3))
    arten = ("krad", "panzerwagen", "trosswagen", "funkwagen", "werfer", "panzer")
    zug = [r.wagen(a, f(-4 * i + 2, 3.5), 0, 1) for i, a in enumerate(arten)]
    for w in zug:
        w.fahre(f(60, 3.5), hoechst=64)
    begleiter = r.trupp([f(-4 * i + 3, 5.4) for i in range(5)] + [f(-4 * i, 1.4) for i in range(4)], 1)
    for k in begleiter:
        k.gehe(k.pos + V(1500, 0), gang=0.6)
        k.pendel = 16
    r.kamera(f(16, 10), 0.6)
    r.ort("HEERSTRASSE, KILOMETER 31", "SIE SIND PÜNKTLICH")
    r.sprich("FUNK", "Keiner schießt, bevor ich es sage.")
    yield 3.0
    r.fahrt(f(14, 5), 3.5, 1.05)
    yield 3.0
    r.sprich("FUNK", "Noch nicht.")
    yield 1.4
    r.sprich("FUNK", "Noch ni...")
    yield 0.9
    r.explosion(zug[0].pos, 95)
    zug[0].zerstoeren()
    r.beben(5)
    for k in lauer:
        k.haelt = True
        k.schau(zug[1])
    for w in zug[1:]:
        w.halt()
    for i, k in enumerate(begleiter):
        k.pendel = 0
        k.schau(lauer[0]).gehe(k.pos + V(0, 40 + 10 * (i % 3)))
        k.haelt = i % 2 == 0
    yield 1.4
    r.titel("ÜBERFALL", "ZERSTÖRT DIE ZIELE, BEVOR SIE DURCH SIND", 3.0)
    yield 3.0


# ══════════════════════════════════════════════════════════════════
# Ereignisse
# ══════════════════════════════════════════════════════════════════

@szene("e_atom", "ereignis", "FÜNF VOR ZWÖLF", "Atomschlag. Sonnenbrille empfohlen.",
       karte="staubtal_offen", dauer=34)
def _atom(r):
    f = r.feld(36, 14).kulisse(0.35)
    ziel = f(31, 8)
    # Das Ziel: ein ummauerter Hof mit Kisten. Hinterher steht davon nichts mehr.
    f.bauen(K.WAND, *[(x, y) for x in range(27, 36) for y in (5, 11) if x not in (30, 31)])
    f.bauen(K.WAND, *[(x, y) for x in (27, 35) for y in range(6, 11) if y != 8])
    f.bauen(K.HOLZKISTE, (28, 6), (29, 6), (28, 7), (33, 10), (34, 10))
    f.bauen(K.SANDSACK, (29, 9), (30, 9), (32, 7), (33, 7))
    r.wagen("buggy", f(33, 8), 200, 1, leer=True)
    # Der Trupp steht knapp ausserhalb von `rand`: naeher ueberlebt es niemand.
    leute = r.trupp([f(2, 7), f(3.2, 8.4), f(1.6, 9)], 0, ("funker", "nomad", "sanitaeter"))
    for k in leute:
        k.schau(ziel)
    r.ruf("atomschlag", ziel, 0)
    r.kamera(f(4, 8), 0.6)
    yield 0.4
    r.sprich("FUNKER", "Leitstelle, wir hätten da gern etwas Größeres.")
    yield 2.8
    r.sprich("LEITSTELLE", "Definieren Sie größer.")
    yield 2.0
    r.sprich("FUNKER", "Ja.")
    yield 1.4
    # Hinueber zum Ziel: der rote Kreis zaehlt schon.
    r.kamera(ziel + V(-40, 10), 1.0)
    r.fahrt(ziel + V(0, -20), 3.2, 1.3)
    yield 3.0
    r.kamera(f(3, 8), 0.7)
    r.sprich("SANITÄTERIN", "Ist das weit genug weg?")
    yield 1.2
    r.blase(leute[0], "?", 0.8)
    # Die Totale: links der Trupp, rechts das Ziel, darueber Platz fuer den Pilz.
    r.nach(0.9, lambda: r.kamera(ziel + V(-250, -165), 2.0))
    yield from r.bis(lambda: bool(r.b.welt.atompilze), 6.0)
    r.zeitlupe(0.55)
    yield 1.6
    r.zeitlupe(1.0)
    yield 2.6
    r.fahrt(ziel + V(-40, -205), 6.0, 1.75)
    yield 4.4
    r.ton = ABEND
    r.wetter = "asche"
    yield 1.6
    r.kamera(f(3, 8), 0.6)
    r.sprich("SANITÄTERIN", "Ich glaube, das hat gereicht.")
    yield 3.0
    r.sprich("LEITSTELLE", "Steht der Hof noch?")
    yield 2.4
    # Der Pilz ist verweht: wo die Mauern standen, ist verbrannte Erde.
    yield from r.bis(lambda: not r.b.welt.atompilze, 6.0)
    r.kamera(ziel + V(-60, 20), 1.35)
    r.fahrt(ziel, 4.0, 1.2)
    yield 0.7
    r.sprich("FUNKER", "Welcher Hof?")
    yield 3.0


@szene("e_koloss", "ereignis", "DER KOLOSS", "Er hat keine Eile. Er hat auch keinen Hals.",
       karte="staubtal_offen", dauer=10.5, fuer="koloss")
def _koloss(r):
    f = r.feld(22, 11).kulisse()
    r.ton = NACHT
    a = r.figur(f(4, 5), 0, "gefreiter", "sturm", 0)
    a.pendel = 24
    r.lichter = [(a, 300, (255, 240, 206), 44)]
    r.kamera(f(5, 5), 0.6)
    yield 1.0
    boss = r.zombie("koloss", f(20, 5), leben=9.0)
    for i in range(4):
        r.nach(0.6 * i, lambda i=i: (r.beben(1.4 + i * 0.7), r.klang("mech_schritt", 0.35 + 0.15 * i)))
    yield 0.7
    a.pendel = 0
    a.schau(boss)
    r.blase(a, "?", 0.8)
    r.fahrt(f(16, 5), 2.4, 0.55)
    yield 2.2
    r.klang("boss_ansage", 0.8)
    r.titel("KOLOSS", "WENN ER STAMPFT, LAUF", 2.6, K.C_RED)
    r.beben(4)
    yield 2.4
    a.haelt = True
    r.fahrt(f(9, 5), 1.4, 0.9)
    yield 1.6
    r.sprich("GEFREITER", "Mein Magazin ist leer. Er nicht mal sauer.")
    a.ruhe().gehe(f(-6, 5))
    yield 2.4


@szene("e_mutter", "ereignis", "FAMILIENTREFFEN", "Die Mutter bringt die Kinder mit. Alle.",
       karte="kanalstadt", dauer=10, fuer="mutter")
def _mutter(r):
    f = r.feld(18, 10).kulisse()
    m = f.mitte
    r.ton = (150, 120, 128)
    boss = r.zombie("mutter", m, ki=False, leben=9.0)
    r.kamera(m, 0.4)
    r.fahrt(m, 3.4, 0.7)
    yield 1.2
    r.klang("speien", 0.6)
    brut = []
    for i, p in enumerate(ring(m, 14, 42, 0)):
        def da(p=p, i=i):
            z = r.zombie("renner", p, ki=False)
            brut.append(z)
            r.staub(p, 10)
        r.nach(0.14 * i, da)
    yield 2.2
    r.klang("boss_ansage", 0.8)
    r.titel("MUTTER", "SIE HÖRT ERST AUF, WENN SIE LIEGT", 2.8, K.C_RED)
    yield 2.2
    a = r.figur(m + V(-230, 0), 0, "nomad", "flammenwerfer", 0)
    a.gehe(m + V(-120, 0), gang=0.7).schau(boss)
    for z in brut:
        z.ki_aus = False
    r.fahrt(m - V(60, 0), 1.6, 0.9)
    yield 1.2
    a.haelt = True
    r.sprich("NOMADE", "Ich habe Wärme mitgebracht.")
    yield 2.6


@szene("e_brandstifter", "ereignis", "ES RIECHT NACH GRILL", "Der Brandstifter wirft, wo du stehst.",
       karte="staubtal_offen", dauer=10, fuer="brandstifter")
def _brandstifter(r):
    f = r.feld(20, 10).kulisse()
    m = f.mitte
    r.ton, r.wetter = (196, 120, 92), "glut"
    boss = r.zombie("brandstifter", m + V(150, 0), leben=9.0)
    leute = r.trupp([m + V(-140, -40), m + V(-150, 30)], 0, ("rekrut", "wolf"), ("sturm", "lmg"))
    for k in leute:
        k.schau(boss)
    r.kamera(m + V(150, 0), 0.45)
    r.fahrt(m + V(120, 0), 3.0, 0.7)
    yield 1.4
    r.klang("boss_ansage", 0.8)
    r.titel("BRANDSTIFTER", "BLEIB IN BEWEGUNG", 2.6, K.C_RED)
    yield 2.4
    r.fahrt(m, 1.4, 1.0)
    yield 0.8
    r.blase(leute[0], "HEISS", 1.0)
    leute[0].druecke("dash").gehe(m + V(-220, -120))
    leute[1].gehe(m + V(-170, 120))
    leute[0].haelt = leute[1].haelt = True
    yield 2.0
    r.sprich("REKRUT", "Steht das Feuer im Dienstplan?")
    yield 2.6


@szene("e_kapsel", "ereignis", "FREIER FALL", "Ein Blick aus der Kapsel. Es gibt kein Fenster.",
       karte="flusstal", dauer=10.0)
def _kapsel(r):
    from . import sequenz_ende
    yield from sequenz_ende.kapsel_innen(r, 5.0)
    f = r.feld(14, 9).kulisse()
    r.kamera(f.mitte, 1.0)
    r.auf(0.2)
    k = r.kapsel(f.mitte, 0)
    r.fahrt(f.mitte, 3.0, 0.6)
    yield 3.0
    if k is not None:
        r.blase(k, "UFF", 1.2)
    yield 1.4


@szene("e_truppen", "ereignis", "SECHS AUF EINEN STREICH", "Die Truppenkapsel. Bitte einzeln aussteigen.",
       karte="kanalstadt", dauer=9.5)
def _truppen(r):
    f = r.feld(18, 12).kulisse()
    m = f.mitte
    r.kamera(m, 1.2)
    r.ort("SEKTOR OST", "SECHS SITZPLÄTZE, KEINE GURTE")
    r.ruf("truppenkapsel", m, 0)
    r.klang("anflug", 0.6)
    r.fahrt(m, 4.0, 0.75)
    yield 4.5
    r.sprich("LEITSTELLE", "Alle da? Durchzählen.")
    yield 2.2
    r.sprich("TRUPP", "Eins. Zwei. Vier.")
    yield 2.4


@szene("e_artillerie", "ereignis", "FEUERWALZE", "Raketenwerfer. Der Boden macht mit.",
       karte="flusstal", dauer=11)
def _artillerie(r):
    f = r.feld(28, 12).kulisse()
    w = [r.wagen("werfer", f(2, 3), 0, 0), r.wagen("werfer", f(2, 8), 0, 0)]
    a = r.figur(f(5, 5.5), 0, "funker", "mp", 0)
    r.kamera(f(4, 5.5), 0.7)
    r.sprich("FUNKER", "Zielkoordinaten durch. Ohren zu.")
    yield 2.2
    for i in range(8):
        r.nach(0.16 * i, lambda i=i: (r.staub(w[i % 2].pos + V(-40, 0), 26), r.funken(w[i % 2].pos, 18),
                                      r.klang("werfer_start", 0.4), r.beben(1.2)))
    yield 1.6
    r.fahrt(f(20, 6), 1.2, 1.2)
    yield 1.2
    for i in range(14):
        r.nach(0.16 * i, lambda i=i: (r.explosion(f(13 + i, 2 + (i * 5) % 9), 86), r.beben(3)))
    r.fahrt(f(22, 6), 3.0, 1.4)
    yield 2.8
    r.fahrt(f(6, 5.5), 1.0, 0.7)
    yield 1.0
    a.schau(f(20, 6))
    r.sprich("FUNKER", "Vielleicht etwas weiter links.")
    yield 2.2


@szene("e_heli", "ereignis", "LUFTHOHEIT", "Der Kampfheli. Man hört ihn, bevor man ihn bereut.",
       karte="heerstrasse", dauer=9.5)
def _heli(r):
    f = r.feld(26, 11).kulisse()
    m = f.mitte
    ziele = [r.wagen("trosswagen", f(16, 3), 180, 1), r.wagen("panzerwagen", f(20, 7), 180, 1)]
    r.trupp([f(15, 6), f(18, 5), f(21, 4)], 1)
    r.kamera(f(18, 5), 0.8)
    r.ort("NACHSCHUBSTRASSE", "FREIER HIMMEL. NOCH.")
    yield 1.8
    heli = r.wagen("kampfheli", f(-8, 5), 0, 0)
    heli.b.luft = True
    heli.b.hoehe = 90.0
    heli.fahre(f(12, 5), hoechst=300).schau(ziele[0])
    r.fahrt(m, 1.6, 1.25)
    yield 1.4
    heli.haelt = True
    r.beben(2)
    yield 1.0
    for z in ziele:
        r.explosion(z.pos, 90)
        z.zerstoeren()
        r.beben(4)
        yield 0.5
    heli.haelt = False
    heli.fahre(f(44, 2), hoechst=400)
    yield 1.0
    r.sprich("PILOT", "Straße ist frei. Und breiter.")
    yield 2.6


@szene("e_letzter", "ereignis", "DER LETZTE STEHT", "Alle liegen. Einer nicht. Noch nicht.",
       karte="staubtal_offen", dauer=8.0)
def _letzter(r):
    f = r.feld(18, 10).kulisse()
    m = f.mitte
    r.ton, r.wetter = (170, 150, 150), "asche"
    for i, p in enumerate((m + V(-60, 30), m + V(50, 50), m + V(-20, -60), m + V(90, -30))):
        r.trupp([p], 0)[0].stirb()
    a = r.held(m)
    r.kamera(m, 0.5)
    r.fahrt(m, 3.2, 0.9)
    yield 1.6
    r.klang("herzschlag", 0.8)
    r.sprich("FUNK", "Ist da noch jemand?")
    yield 2.2
    horde = [r.zombie(("renner", "laeufer")[i % 2], p) for i, p in enumerate(ring(m, 18, 260))]
    r.zeitlupe(0.5)
    a.dreh = 200
    a.schau(horde[0]).haelt = True
    yield 1.0
    r.sprich("FUNK", "Hallo?")
    r.blase(a, "JA.", 1.6)
    for i in range(6):
        leben = [z for z in horde if z.lebt]
        if leben:
            a.schau(leben[(i * 5) % len(leben)])
        yield 0.4
    r.zeitlupe(1.0)
    yield 0.6


@szene("e_welle", "ereignis", "UND NOCH EINE", "Die nächste Welle hat sich beeilt.",
       karte="stellung", dauer=8)
def _welle(r):
    f = r.feld(20, 10).kulisse()
    m = f.mitte
    a, b = r.trupp([m + V(-160, -20), m + V(-160, 30)], 0, ("mg_schuetze", "sanitaeter"), ("lmg", "mp"))
    r.kamera(m + V(-150, 0), 0.6)
    r.sprich("SANITÄTERIN", "War das die letzte?")
    yield 2.0
    r.blase(a, "...", 1.0)
    yield 1.0
    for i in range(22):
        r.zombie(("laeufer", "renner", "speier", "laeufer")[i % 4],
                 m + V(200 + 22 * (i % 6), -140 + 14 * i))
    a.schau(m + V(200, 0)), b.schau(m + V(200, 0))
    r.fahrt(m + V(20, 0), 1.8, 1.05)
    r.beben(2)
    yield 1.6
    a.haelt = b.haelt = True
    r.titel("NÄCHSTE WELLE", "NEIN, WAR SIE NICHT", 2.4)
    yield 2.6


@szene("e_mech", "ereignis", "GUTEN MORGEN", "Vier Mechs wachen auf. Keiner hatte Kaffee.",
       karte="kanalstadt", dauer=11)
def _mech(r):
    f = r.feld(26, 10).kulisse()
    r.ton = KALT
    arten = ("schreiter", "brecher", "glutstampfer", "bollwerk")
    mechs = [r.wagen(a, f(4 + 6 * i, 4), 90, 0) for i, a in enumerate(arten)]
    texte = ("SCHNELL", "NAH DRAN", "HEISS", "SCHWER")
    r.kamera(mechs[0].pos, 0.4)
    for i, (w, t) in enumerate(zip(mechs, texte)):
        r.kamera(w.pos, 0.42)
        r.fahrt(w.pos + V(0, 8), 1.6, 0.5, "gerade")
        w.schau(w.pos + V(160 if i % 2 else -160, 120))
        r.klang("mech_schritt", 0.6)
        r.schriften = []
        r.titel(w.b.werte.get("name", w.b.art.upper()), t, 1.5)
        yield 1.6
    r.schriften = []
    r.kamera(f(13, 4), 1.0)
    for w in mechs:
        w.schau(None)
        w.fahre(w.pos + V(0, 260), hoechst=60)
    r.fahrt(f(13, 7), 3.5, 1.35)
    for i in range(5):
        r.nach(0.55 * i, lambda: (r.beben(2.4), r.klang("mech_schritt", 0.7)))
    yield 1.4
    r.sprich("FUNK", "Vorsicht mit den Autos. Die gehören je... egal.")
    yield 3.0


@szene("e_kolonne", "ereignis", "INVENTUR", "Alles, was das Spiel an Rädern und Ketten hat.",
       karte="heerstrasse", dauer=16)
def _kolonne(r):
    f = r.feld(34, 8).kulisse()
    arten = ("krad", "buggy", "funkwagen", "trosswagen", "panzerwagen", "flakwagen", "werfer", "jagdpanzer",
             "panzer", "flakpanzer")
    zug = [r.wagen(a, f(30 - 3.4 * i, 3.5), 0, 0) for i, a in enumerate(arten)]
    for w in zug:
        w.fahre(f(90, 3.5), hoechst=46)
    namen = {b.b: b.b.werte.get("name", b.b.art.upper()) for b in zug}
    r.kamera(f(33, 3.5), 0.6)
    r.fahrt(f(17.5, 3.5), 13.0, 0.7, "gerade")

    def schild(ziel, regie):
        kam = regie.b.kamera
        nah = min(zug, key=lambda w: abs(w.pos.x - kam.pos.x))
        p = kam.zu_bild(nah.pos)
        if abs(p.x - K.GAME_W / 2) < 90:
            y = int(p.y + 62)
            SCHRIFT.zeichnen(ziel, namen[nah.b], int(p.x) + 1, y + 1, (0, 0, 0), 2, 1, "mitte")
            SCHRIFT.zeichnen(ziel, namen[nah.b], int(p.x), y, K.C_CREAM, 2, 1, "mitte")
    r.malen.append(schild)
    yield 3.0
    r.sprich("LAGERIST", "Zehn Fahrzeuge raus. Null zurück. Wie immer.")
    yield 10.4
    r.malen.clear()
    r.fahrt(f(26, 3.5), 1.6, 1.8)
    yield 2.4


@szene("e_flak", "ereignis", "HIMMEL ZU", "Flak. Der Himmel ist heute geschlossen.",
       karte="stellung", dauer=9)
def _flak(r):
    f = r.feld(22, 11).kulisse()
    m = f.mitte
    r.ton = NACHT
    flak = [r.wagen("flakpanzer", m + V(-120, 40), 0, 0), r.wagen("flakwagen", m + V(110, 60), 180, 0)]
    r.lichter = [(flak[0], 260, (240, 246, 255), 30), (flak[1], 260, (240, 246, 255), 30)]
    r.kamera(m, 0.9)
    r.ort("FLAKSTELLUNG", "BESUCHSZEIT: KEINE")
    yield 1.6
    r.klang("bomber", 0.7)
    for w in flak:
        w.schau(m + V(0, -200))
        w.haelt = True
    for i in range(16):
        p = m + V(r.rnd.uniform(-260, 260), r.rnd.uniform(-170, -20))

        def puff(p=p):
            from . import effekte
            effekte.flak(r.b.welt, p, 0, 60.0)
            r.klang("flak_burst", 0.4)
        r.nach(0.6 + 0.24 * i, puff)
    r.fahrt(m + V(0, -40), 4.0, 1.3)
    yield 4.4
    r.beben(3)
    r.explosion(m + V(190, -90), 80)
    r.sprich("RICHTSCHÜTZE", "Der wollte eh nur Prospekte abwerfen.")
    yield 2.9
