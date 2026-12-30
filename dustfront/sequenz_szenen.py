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
from . import effekte
from .font import SCHRIFT
from .sequenz import V, szene

ABEND = (255, 206, 160)
NACHT = (146, 160, 202)
MORGEN = (255, 226, 196)
KALT = (206, 222, 244)


def _reihe(f, x: float, y: float, zahl: int, dx: float = 0.0, dy: float = 1.4) -> list:
    return [f(x + dx * i, y + dy * i) for i in range(zahl)]


def ring(mitte, zahl: int, weite: float, ab: float = 0.0) -> list:
    return [V(mitte) + V(weite, 0).rotate(ab + i * 360.0 / zahl) for i in range(zahl)]


# ══════════════════════════════════════════════════════════════════
# Vorspann
# ══════════════════════════════════════════════════════════════════

@szene("vorspann", "vorspann", "STAUB", "Der Vorspann des Spiels.", karte="staubtal_offen", dauer=28.5)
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
    a.haelt = True
    a.schau(p), b.schau(p)
    r.fahrt(f(16, 5.5), 2.5, 1.25)
    yield 1.3
    # Die Sanitaeterin hat noch etwas dabei: man sieht die Rakete fliegen.
    r.zeitlupe(0.4)
    treffer = []
    r.rakete(b.pos, p.pos, 0.75, hoch=16, wucht=1.2, danach=lambda: (p.zerstoeren(), treffer.append(1)))
    yield from r.bis(lambda: treffer, 3.0)
    r.zeitlupe(0.25)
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
    # Das Raketenfeuer am Schluss kommt aus zwei Werfern hinter ihnen.
    feuer = [r.werfer(g(-2.4, y), 0, 0, g(19, 6.5)) for y in (4.2, 8.8)]
    r.kamera(g(4, 7), 1.0)
    r.auf(0.3)
    r.fahrt(g(10.4, 7), 7.0, 1.5)
    yield 2.6
    for i in range(5):
        r.nach(i * 0.45, lambda i=i: r.abschuss(feuer[i % 2], g(17 + 1.2 * i, 1.5 + (i * 5) % 11), 1.3))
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
    r.kamera(m, 1.1)
    r.fahrt(m, 5.5, 0.86)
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
    r.fahrt(m, 0.4, 1.05)
    r.beben(3)
    yield 1.1
    r.titel("PVP", "JEDER GEGEN JEDEN. AUCH DU.", 2.4)
    for k in leute:
        k.gehe(k.pos + (k.pos - m) * 1.6)
    yield 2.3


@szene("m_pve", "spielart", "RÜCKEN AN RÜCKEN", "PVE: Drei Leute, eine Lampe, sehr viele Zähne.",
       karte="", dauer=10, fuer="pve", wege=True)
def _pve(r):
    f = r.feld(20, 12).kulisse()
    m = f.mitte
    r.ton = NACHT
    leute = r.trupp(ring(m, 3, 26, 90), 0, ("mg_schuetze", "nomad", "sanitaeter"), ("lmg", "sturm", "schrot"))
    for i, k in enumerate(leute):
        k.schau(m + (k.pos - m) * 10)
        k.pendel = 20
    r.lichter = [(k, 330, (255, 244, 214), 64) for k in leute] + [(m, 120, (230, 214, 186), 0)]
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
       karte="", dauer=11.0, fuer="pvpve", wege=True)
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
       karte="", dauer=11.5, fuer="versus")
def _versus(r):
    f = r.feld(20, 9).kulisse()
    m = f.mitte
    r.ton, r.wetter = ABEND, "staub"
    a = r.figur(m - V(210, 0), 0, "nomad", "revolver", 0)
    b = r.figur(m + V(210, 0), 1, "wolf", "revolver", 180)
    r.steppenlaeufer(m + V(330, -70), m + V(-420, 70), 95)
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
    # Beide ziehen gleichzeitig: in Zeitlupe sieht man die Kugeln fliegen.
    r.zeitlupe(0.22)
    a.feuer(0.12), b.feuer(0.12)
    r.fahrt(m, 1.0, 0.7)
    r.beben(3)
    yield 1.3
    r.zeitlupe(1.0)
    huhn = r.tier("huhn", m + V(-6, 6))
    r.blase(huhn, "GACK?", 1.6)
    r.titel("VERSUS", "EIN LEBEN JE RUNDE", 2.4)
    yield 2.6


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
       karte="", dauer=12.5, fuer="schlacht")
def _schlacht(r):
    f = r.feld(30, 15).kulisse()
    kolonne = [r.wagen("panzer", f(1, 2), 0, 0), r.wagen("panzer", f(2, 11), 0, 0),
               r.wagen("panzerwagen", f(0, 6.5), 0, 0), r.wagen("buggy", f(4, 8.7), 0, 0)]
    for w, y in zip(kolonne, (2, 11, 6.5, 8.7)):
        w.fahre(f(26, y), hoechst=85)
    leute = r.trupp([f(3 + (i % 3), 3.6 + 0.9 * i) for i in range(7)], 0)
    for i, k in enumerate(leute):
        k.gehe(f(15, 3.6 + 0.9 * i), gang=0.7)
    # Die andere Seite: Blau wartet rechts, hinter Sandsaecken.
    f.bauen(K.SANDSACK, *[(23, y) for y in (3, 4, 5, 8, 9, 10)])
    gegen = [r.wagen("panzer", f(27, 2.4), 180, 1), r.wagen("jagdpanzer", f(28, 7), 180, 1),
             r.wagen("panzerwagen", f(27, 11.6), 180, 1)]
    blau = r.trupp([f(24.3, 3 + 0.95 * i) for i in range(8)], 1, blick=180)
    for k in blau:
        k.schau(f(8, 6.5))
    # Jede Seite hat ihren Werfer im Bild: von dort kommt nachher das Raketenfeuer.
    feuer = [r.werfer(f(1.2, 4.2), 0, 0, f(23, 6.5)), r.werfer(f(29.2, 9.4), 180, 1, f(9, 6.5))]
    r.kamera(f(2, 6), 0.8)
    r.ort("FRONTABSCHNITT", "VERSTÄRKUNG IST UNTERWEGS. SIE SIND ES.")
    r.fahrt(f(8, 6.5), 3.0, 1.0)
    yield 2.8
    r.schriften = []
    r.kamera(f(27, 6.5), 0.85)
    r.fahrt(f(25, 6.5), 1.8, 0.9)
    r.blase(blau[3], "!", 1.0)
    yield 1.5
    # Beide Seiten im Bild. Panzer und Leute schiessen wirklich aufeinander,
    # dazu faellt Raketenfeuer dazwischen.
    r.kamera(f(15, 6.8), 1.5)
    r.fahrt(f(16, 6.8), 5.0, 1.65)
    for w, z in zip(kolonne[:3], gegen):
        w.schau(z).haelt = True
    for w, z in zip(gegen, kolonne):
        w.schau(z).haelt = True
    for i, k in enumerate(leute):
        k.schau(blau[i]).haelt = True
    for i, k in enumerate(blau):
        k.schau(leute[i % len(leute)]).haelt = True
    for i in range(8):
        wer, nach = (feuer[0], f(20 + (i * 3) % 8, 1.5 + (i * 5) % 11)) if i % 2 else \
            (feuer[1], f(4 + (i * 5) % 11, 1.5 + (i * 7) % 11))
        r.nach(0.35 * i, lambda wer=wer, nach=nach: r.abschuss(wer, nach, 1.4, hoch=150, wucht=0.9))
    yield 1.2
    heli = r.wagen("kampfheli", f(-6, 4), 0, 0)
    heli.b.luft = True
    heli.b.hoehe = 90.0
    heli.fahre(f(40, 6), hoechst=400)
    yield 1.6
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


def _fackeln(r, orte, sek: float) -> None:
    """Signalfackeln am Boden: Glut, Funken und je eine schmale Rauchfahne."""
    def glut(ziel, regie):
        kam = regie.b.kamera
        g = 1.0 / max(0.4, kam.zoom)
        for i, p in enumerate(orte):
            q = kam.zu_bild(V(p))
            an = 0.75 + 0.25 * math.sin(regie.t * 27 + i * 2)
            pygame.draw.circle(ziel, (int(255 * an), int(90 * an), int(60 * an)), q, max(2, int(3 * g)))
            pygame.draw.circle(ziel, (255, 232, 200), q, max(1, int(1.4 * g)))
    r.malen.append(glut)
    for p in orte:
        r.qualm(p, sek, "staub", dichte=6.0, gross=6.0, hoch=3.0, glut=True)


@szene("m_evakuierung", "spielart", "DER LETZTE FLUG", "EVAKUIERUNG: Der Pilot wartet nicht gern.",
       karte="", dauer=13, fuer="evakuierung", wege=True)
def _evakuierung(r):
    f = r.feld(20, 12).kulisse()
    m = f.mitte
    r.ton = NACHT
    # Vier Signalfackeln, von jeder eine duenne Rauchfahne.
    fackeln = [m + V(x, y) for x, y in ((-64, -52), (64, -52), (-64, 52), (64, 52))]
    _fackeln(r, fackeln, 11.0)
    leute = r.trupp([m + V(-104, 40), m + V(-96, -44), m + V(106, 10)], 0, ("sanitaeter", "nomad", "funker"),
                    ("mp", "sturm", "schrot"))
    for k in leute:
        k.schau(k.pos + (k.pos - m) * 3)
        k.pendel = 30
    r.lichter = [(k, 260, (255, 240, 206), 56) for k in leute] + [(p, 150, (255, 130, 100), 0) for p in fackeln]
    r.kamera(m, 0.7)
    r.sprich("FUNK", "Landezone ist markiert. Wo bleibt der Heli?")
    r.fahrt(m, 4.0, 1.0)
    yield 3.0
    heli = r.wagen("kampfheli", m + V(-420, -150), 20, 0)
    heli.b.luft = True
    heli.b.hoehe = 90.0
    heli.fahre(m, hoechst=260)
    r.lichter.append((heli, 190, (240, 246, 255), 0))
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
    # Er setzt auf, alle steigen ein, er hebt ab.
    heli.halt()
    yield 0.5
    m = V(heli.pos)
    r.ueber(1.3, lambda h: setattr(heli.b, "hoehe", h), heli.b.hoehe, 0.0)
    yield 1.3
    heli.b.luft = False
    r.staub(m, 60)
    for i, k in enumerate(leute):
        k.ruhe().gehe(m + (k.pos - m) * 0.12)
        r.nach(1.1 + 0.25 * i, k.ab)
    r.titel("EVAKUIERUNG", "RELAIS HOCHFAHREN, HELI RUFEN, EINSTEIGEN", 3.4)
    yield 1.7
    heli.b.luft = True
    r.ueber(1.2, lambda h: setattr(heli.b, "hoehe", h), 0.0, 90.0)
    r.fahrt(m, 1.6, 1.25)
    yield 0.6
    heli.fahre(m + V(900, -260), hoechst=300)
    yield 1.6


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


@szene("m_autoball", "spielart", "ANPFIFF", "AUTOBALL: Zwei Tore, ein Ball, keine Bremsen.",
       karte="", dauer=7.2, fuer="autoball")
def _autoball(r):
    f = r.feld(26, 12)
    # Der Ball ist der echte (autoball.py): die Wagen stossen ihn wirklich.
    m = f(13, 5.5)
    ball = r.b.ab_ball_setzen(m)
    rot = [r.wagen("buggy", f(1.5, y), 0, 0) for y in (3.2, 5.5, 7.8)]
    blau = [r.wagen("buggy", f(24.5, y), 180, 1) for y in (3.2, 5.5, 7.8)]
    for w in (rot[1], blau[1]):
        w.b.mit_boost, w.b.boost_vorrat = True, K.AUTOBALL["boost_voll"]
    r.kamera(m, 1.25)
    r.ort("ARENA", "EIN BALL, ZWEI TORE")
    r.fahrt(m, 2.2, 0.8)
    yield 1.8
    r.klang("autoball_pfiff", 0.6)
    for w, y in zip(rot + blau, (3.2, 5.5, 7.8) * 2):
        w.fahre(f(25 if w in rot else 1, y), hoechst=330.0)
    rot[1].haelt = True                       # Feuertaste: der Boost
    yield from r.bis(lambda: ball.geschw.length() > 60.0, 3.0)
    r.beben(3)
    r.klang("autoball_stoss", 0.8)
    r.zeitlupe(0.35)
    r.folge(ball)
    yield 0.8
    r.zeitlupe(1.0)
    r.titel("AUTOBALL", "DER BALL MUSS INS FREMDE TOR", 3.0)
    yield 3.0


@szene("m_konvoi", "spielart", "BITTE NICHT ÜBERHOLEN", "KONVOI: Die Fracht kommt an. So der Plan.",
       karte="", dauer=12.5, fuer="konvoi")
def _konvoi(r):
    f = r.feld(34, 9).kulisse()
    wagen = [r.wagen(a, f(x, 4), 0, 0) for a, x in (("panzerwagen", 12), ("trosswagen", 6.3), ("trosswagen", 0.6))]
    for w, h in zip(wagen, (62, 60, 58)):
        w.fahre(f(46, 4), hoechst=h)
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
    # Aus dem Hinterhalt, knapp vorbei: man sieht, wer da schiesst.
    feinde = r.trupp([wagen[1].pos + V(150 + 40 * i, -190 + 14 * i) for i in range(5)], 1)
    schuetze = feinde[2]
    for k in feinde:
        k.schau(wagen[0])
    r.fahrt(None, 0.5, 1.25)
    yield 0.4
    r.rakete(schuetze.pos, wagen[0].pos + V(96, -34), 0.55, hoch=8, wucht=0.9)
    yield 0.55
    r.blase(neben[0], "!")
    for w in wagen:
        w.halt()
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
       karte="", dauer=12, fuer="sturmlandung", wege=True)
def _sturmlandung(r):
    from . import sequenz_ende
    # Das Feld vor dem Blick ins Innere (seit 0.34.250): danach gesucht und
    # gebaut, stand das Bild beim Schnitt nach draussen.
    f = r.feld(24, 13).kulisse()
    yield from sequenz_ende.kapsel_innen(r, 4.2)
    r.kamera(f(12, 6), 1.3)
    r.auf(0.25)
    # Die ersten sind im ersten Bild schon unterwegs.
    for x, y in ((9, 9), (13, 4)):
        r.kapsel(f(x, y), 0)
    r.vorspulen(0.9)
    for i, (x, y) in enumerate(((5, 3), (17, 8), (20, 3), (7, 6))):
        r.nach(0.3 * i, lambda x=x, y=y: r.kapsel(f(x, y), 0))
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
    # Dicht genug, dass auch der Panzer am Ende noch ins Bild kommt.
    zug = [r.wagen(a, f(-3.6 * i + 8, 3.5), 0, 1) for i, a in enumerate(arten)]
    for w in zug:
        w.fahre(f(60, 3.5), hoechst=64)
    begleiter = r.trupp([f(-4 * i + 8, 5.4) for i in range(5)] + [f(-4 * i + 5, 1.4) for i in range(4)], 1)
    for k in begleiter:
        k.gehe(k.pos + V(1500, 0), gang=0.6)
        k.pendel = 16
    r.kamera(f(16, 9.4), 0.65)
    r.ort("HEERSTRASSE, KILOMETER 31", "SIE SIND PÜNKTLICH")
    r.sprich("FUNK", "Keiner schießt, bevor ich es sage.")
    yield 1.8
    r.fahrt(f(12.6, 6.6), 3.0, 1.3)
    yield 2.6
    r.sprich("FUNK", "Noch nicht.")
    yield 1.4
    r.sprich("FUNK", "Noch ni...")
    yield 0.8
    # Einer konnte nicht warten: die Rakete fliegt sichtbar von der Lauer zum Krad.
    r.blase(lauer[1], "UPS", 0.9)
    getroffen = []
    r.zeitlupe(0.55)
    r.rakete(lauer[1].pos, zug[0].pos + V(26, 0), 0.62, hoch=10, wucht=1.1,
             danach=lambda: (zug[0].zerstoeren(), getroffen.append(1)))
    yield from r.bis(lambda: getroffen, 2.0)
    r.zeitlupe(1.0)
    r.beben(5)
    r.rakete(lauer[0].pos, zug[1].pos, 0.8, hoch=10, wucht=1.0)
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
    yield 0.3
    r.sprich("FUNKER", "Leitstelle, wir hätten da gern etwas Größeres.")
    yield 2.5
    r.sprich("LEITSTELLE", "Definieren Sie größer.")
    yield 1.7
    r.sprich("FUNKER", "Ja.")
    yield 1.0
    # Hinueber zum Ziel: noch steht der Hof.
    r.kamera(ziel + V(-40, 10), 1.0)
    r.fahrt(ziel + V(0, -20), 3.2, 1.3)
    yield 2.6
    r.kamera(f(3, 8), 0.7)
    r.sprich("SANITÄTERIN", "Ist das weit genug weg?")
    yield 1.2
    r.blase(leute[0], "?", 0.8)
    # Die Totale: links der Trupp, rechts das Ziel, darueber Platz fuer den Pilz.
    r.nach(0.9, lambda: r.kamera(ziel + V(-240, -185), 2.05))
    yield from r.bis(lambda: bool(r.b.welt.atompilze), 7.0)
    r.zeitlupe(0.55)
    yield 1.6
    r.zeitlupe(1.0)
    yield 2.2
    # Er waechst weiter - die Kamera weicht zurueck, damit der Hut ganz im Bild bleibt.
    r.fahrt(ziel + V(-60, -265), 5.0, 2.3)
    alt = r.ton or (255, 255, 255)
    r.ueber(5.0, lambda w: setattr(r, "ton", tuple(int(a + (b - a) * w) for a, b in zip(alt, ABEND))))
    yield 2.0
    r.wetter = "asche"
    yield 2.0
    # Beim Trupp kommt der Staub an: eine Wand, die ueber sie hinwegfegt.
    r.kamera(f(3, 8), 0.6)
    for i in range(16):
        r.nach(0.05 * i, lambda i=i: effekte.staubwand(r.b.welt, r.rnd, f(9.5 - 0.75 * i, 0).x, f(0, 5 + 1.6 * (i % 5)).y,
                                                       0, 60, 9))
    for i, k in enumerate(leute):
        r.nach(0.25 + 0.08 * i, lambda k=k: k.gehe(k.pos - V(46, 0), gang=0.9))
    r.beben(5)
    yield 1.1
    for k in leute:
        k.schau(ziel)
    r.sprich("SANITÄTERIN", "Ich glaube, das hat gereicht.")
    yield 2.4
    # Zurueck zum Pilz: er steht noch, wird dunkel und verweht.
    r.kamera(ziel + V(-60, -290), 2.4)
    r.fahrt(ziel + V(-40, -300), 5.5, 2.55)
    yield 1.0
    r.sprich("LEITSTELLE", "Steht der Hof noch?")
    # Der Pilz ist verweht: wo die Mauern standen, ist verbrannte Erde.
    yield from r.bis(lambda: not r.b.welt.atompilze, 6.0)
    r.kamera(ziel + V(-60, 20), 1.35)
    r.fahrt(ziel, 4.0, 1.2)
    yield 0.7
    r.sprich("FUNKER", "Welcher Hof?")
    yield 3.0


@szene("e_koloss", "ereignis", "DER KOLOSS", "Er hat keine Eile. Er hat auch keinen Hals.",
       karte="staubtal_offen", dauer=10.5, fuer="koloss", wege=True)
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
       karte="kanalstadt", dauer=10, fuer="mutter", wege=True)
def _mutter(r):
    f = r.feld(18, 10).kulisse()
    m = f.mitte
    r.ton = (190, 160, 166)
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


def _flasche(r, boss, wohin) -> None:
    """Der Brandstifter wirft: die Flasche fliegt im Bogen und brennt dort,
    wo sie zerspringt."""
    from .entities import Brandflaeche
    ziel = V(wohin)

    def brennt():
        r.b.welt.feuer.append(Brandflaeche(ziel, 0, radius=46.0, von=boss, verschont="feind"))
        r.klang("molotov", 0.6)
        r.funken(ziel, 16)
        r.staub(ziel, 14)
    r.wurf(boss.pos + V(-16, -8), ziel, 0.9, danach=brennt)


@szene("e_brandstifter", "ereignis", "ES RIECHT NACH GRILL", "Der Brandstifter wirft, wo du stehst.",
       karte="staubtal_offen", dauer=10, fuer="brandstifter")
def _brandstifter(r):
    f = r.feld(20, 10).kulisse()
    m = f.mitte
    r.ton, r.wetter = (242, 186, 150), "glut"
    boss = r.zombie("brandstifter", m + V(150, 0), ki=False, leben=9.0)
    boss.winkel = 180.0
    leute = r.trupp([m + V(-140, -40), m + V(-150, 30)], 0, ("rekrut", "wolf"), ("sturm", "lmg"))
    for k in leute:
        k.schau(boss)
    r.kamera(m + V(150, 0), 0.45)
    r.fahrt(m + V(120, 0), 3.0, 0.7)
    yield 1.4
    r.klang("boss_ansage", 0.8)
    r.titel("BRANDSTIFTER", "BLEIB IN BEWEGUNG", 2.6, K.C_RED)
    yield 2.4
    r.fahrt(m + V(-10, 0), 1.2, 1.0)
    yield 1.0
    # Man sieht jede Flasche fliegen - und wo sie zerspringt.
    _flasche(r, boss, leute[0].pos)
    yield 0.45
    r.blase(leute[0], "HEISS", 1.0)
    leute[0].druecke("dash").gehe(m + V(-60, -96))
    yield 0.7
    _flasche(r, boss, leute[1].pos + V(10, 10))
    yield 0.35
    leute[1].gehe(m + V(-60, 92))
    leute[0].haelt = leute[1].haelt = True
    yield 1.1
    _flasche(r, boss, leute[0].pos + V(-30, 8))
    r.sprich("REKRUT", "Steht das Feuer im Dienstplan?")
    leute[0].gehe(m + V(-10, -60))
    yield 2.6


@szene("e_kapsel", "ereignis", "FREIER FALL", "Ein Blick aus der Kapsel. Es gibt kein Fenster.",
       karte="flusstal", dauer=10.0, wege=True)
def _kapsel(r):
    from . import sequenz_ende
    f = r.feld(14, 9).kulisse()             # vor dem Blick ins Innere, wie in _sturmlandung
    yield from sequenz_ende.kapsel_innen(r, 5.0)
    r.kamera(f.mitte, 1.0)
    k = r.kapsel(f.mitte, 0)
    r.vorspulen(1.7)
    r.auf(0.2)
    r.zeitlupe(0.7)
    r.fahrt(f.mitte, 3.0, 0.6)
    yield 2.0
    r.zeitlupe(1.0)
    yield 1.2
    if k is not None:
        r.blase(k, "UFF", 1.2)
    yield 1.4


@szene("e_truppen", "ereignis", "SECHS AUF EINEN STREICH", "Die Truppenkapsel. Bitte einzeln aussteigen.",
       karte="kanalstadt", dauer=9.5, wege=True)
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


class _Rakete3:
    """Die Rakete Nummer `nr` einer laufenden Salve, fuer die Kamera."""

    def __init__(self, r, b, nr: int) -> None:
        self.r, self.b = r, b
        self.e = b.einschlaege[min(nr, len(b.einschlaege) - 1)]
        self._zuletzt = V(b.pos)

    @property
    def pos(self) -> V:
        flug = K.WERFER["salve"]["flug"]
        if self.e in self.b.einschlaege and self.e[0] <= flug:
            x, y, z, _g, _k = self.r.b._raketen_bahn(self.b, self.e)(max(0.0, min(1.0, 1.0 - self.e[0] / flug)))
            self._zuletzt = V(x, y - z)
        return self._zuletzt


@szene("e_artillerie", "ereignis", "FEUERWALZE", "Raketenwerfer. Der Boden macht mit.",
       karte="staubtal_offen", dauer=15.5)
def _artillerie(r):
    f = r.feld(36, 13).kulisse(0.4)
    ziel = f(29, 6.5)
    werfer = [r.wagen("werfer", f(2, 4.2), 0, 0), r.wagen("werfer", f(2, 8.8), 0, 0)]
    a = r.figur(f(5.5, 6.4), 0, "funker", "mp", 0)
    b = r.figur(f(4.6, 7.8), 0, "grenadier", "sturm", 0)
    # Das Ziel: eine Stellung mit Mauern, Kisten und Wagen. In der Mitte steht einer.
    f.bauen(K.WAND, *[(x, y) for x in range(25, 34) for y in (3, 10) if x not in (28, 29, 30)])
    f.bauen(K.SANDSACK, (26, 5), (26, 6), (26, 7), (26, 8), (32, 5), (32, 8))
    f.bauen(K.HOLZKISTE, (27, 4), (28, 4), (31, 9), (32, 9))
    wagen = [r.wagen("trosswagen", f(28, 9), 200, 1, leer=True), r.wagen("buggy", f(31, 4.4), 120, 1, leer=True)]
    mitte = r.figur(ziel, 1, "rekrut", "sturm", 180)
    leute = r.trupp([f(27.4, 6), f(27, 8), f(31, 7)], 1, blick=180)
    for k in leute + [mitte]:
        k.pendel = 24
    for w in werfer:
        w.schau(ziel)
        w.b.phase = 2                    # die Gestelle heben sich
    # Beide Werfer ganz im Bild, auch neben den schwarzen Balken.
    r.kamera(f(4.4, 6.5), 0.9)
    r.fahrt(f(5.0, 6.4), 3.0, 1.0)
    r.sprich("FUNKER", "Zielkoordinaten durch. Ohren zu.")
    yield 2.7
    # Eine echte Salve: zwoelf Raketen aus zwoelf Rohren. Wo sie einschlagen,
    # steht fest - rundherum um den in der Mitte.
    kranz = [ziel + V(weit, 0).rotate(w) for w, weit in zip(range(0, 360, 30), (112, 150, 118) * 4)]
    kranz = [V(p.x, ziel.y + (p.y - ziel.y) * 0.95) for p in kranz]
    r.salve(werfer[0], kranz[0::2])
    r.nach(0.25, lambda: r.salve(werfer[1], kranz[1::2]))
    for k in (a, b):
        r.nach(0.5, lambda k=k: k.schau(f(30, -6)))
    r.fahrt(f(5.6, 5.6), 2.4, 1.15)
    r.beben(2)
    yield 2.0
    # Mit ihnen fliegen: die Kamera haengt an der dritten Rakete.
    flug = _Rakete3(r, werfer[0].b, 2)
    r.kamera(flug.pos, 1.0)
    r.folge(flug, (30, 0), 30.0)
    yield 1.5
    # ... und unten sieht einer nach oben.
    r.kamera(ziel, 0.55)
    mitte.pendel = 0
    mitte.schau(ziel + V(-60, -200))
    r.blase(mitte, "?", 0.8)
    yield 0.55
    r.fahrt(ziel + V(0, -30), 0.9, 1.15)
    for k in leute:
        k.gehe(k.pos + V(300, 60 if k.pos.y > ziel.y else -60), gang=1.0)
    yield from r.bis(lambda: not (werfer[0].b.einschlaege or werfer[1].b.einschlaege), 7.0)
    for w in wagen:
        if not w.b.kaputt:
            w.zerstoeren()
    yield 0.7
    r.fahrt(ziel, 1.6, 0.6)
    yield 1.5
    r.blase(mitte, "...", 1.4)
    yield 1.4
    r.schriften = []
    r.kamera(f(4.6, 7.7), 0.7)
    a.schau(b)
    b.schau(a)
    r.sprich("FUNKER", "Vielleicht etwas weiter links.")
    yield 2.4


@szene("e_heli", "ereignis", "LUFTHOHEIT", "Der Kampfheli. Man hört ihn, bevor man ihn bereut.",
       karte="heerstrasse", dauer=10.5)
def _heli(r):
    f = r.feld(28, 11).kulisse()
    ziele = [r.wagen("panzerwagen", f(17, 5), 0, 1), r.wagen("trosswagen", f(12.5, 5), 0, 1)]
    for w in ziele:
        w.fahre(f(40, 5), hoechst=42)
    leute = r.trupp([f(10 + 2.4 * i, 3 + 4.2 * (i % 2)) for i in range(5)], 1)
    for k in leute:
        k.gehe(k.pos + V(900, 0), gang=0.42)
        k.pendel = 14
    r.kamera(f(14, 5), 0.8)
    r.fahrt(f(17, 5), 3.2, 0.9)
    r.ort("NACHSCHUBSTRASSE", "FREIER HIMMEL. NOCH.")
    yield 1.7
    r.klang("rotor", 0.7)
    heli = r.wagen("kampfheli", f(-6, 2.4), 0, 0)
    heli.b.luft = True
    heli.b.hoehe = 90.0
    heli.fahre(f(9, 4), hoechst=330).schau(ziele[0])
    r.blase(leute[1], "?", 0.8)
    leute[1].schau(heli)
    yield 0.8
    r.schriften = []
    for w in ziele:
        w.halt()
    for i, k in enumerate(leute):
        k.pendel = 0
        r.blase(k, "!", 0.6)
        k.schau(None).gehe(k.pos + V(260 + 50 * i, -170 if i % 2 == 0 else 190), gang=1.0)
    r.fahrt(f(14, 5), 1.0, 1.3)
    yield 0.7
    heli.haelt = True
    yield from r.bis(lambda: heli.pos.x > f(4.5, 0).x, 2.0)
    # Aus den Behaeltern unter den Stummelfluegeln: erst der vordere, dann der hintere.
    fahrer = []
    for nr, w in enumerate(ziele):
        for seite in (-1, 1):
            ende = (lambda w=w: (w.zerstoeren(), r.beben(4))) if seite > 0 else None
            r.nach(0.6 * nr + 0.1 * (seite + 1), lambda w=w, ende=ende, s=seite: r.rakete(
                heli.pos + V(26, 24 * s).rotate(heli.b.winkel), w.pos + V(-10, 12 * s), 0.7, ab=88.0, wucht=1.0, danach=ende))
        # Der Fahrer springt noch rechtzeitig heraus und rennt.
        r.nach(0.6 * nr + 0.35, lambda w=w: fahrer.append(r.raus(w, w.pos + V(-10, 44))))
        r.nach(0.6 * nr + 0.4, lambda: fahrer[-1] is not None and fahrer[-1].gehe(
            fahrer[-1].pos + V(420, 160), gang=1.0))
    yield 2.3
    heli.haelt = False
    heli.fahre(f(46, 0), hoechst=400)
    r.fahrt(f(17, 5), 2.0, 1.15)
    yield 1.2
    r.sprich("PILOT", "Straße ist frei. Und breiter.")
    yield 2.8


@szene("e_letzter", "ereignis", "DER LETZTE STEHT", "Alle liegen. Einer nicht. Noch nicht.",
       karte="staubtal_offen", dauer=8.0, wege=True)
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
       karte="stellung", dauer=8, wege=True)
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
       karte="kanalstadt", dauer=12.0)
def _mech(r):
    f = r.feld(26, 13).kulisse()
    r.ton = KALT
    arten = ("schreiter", "brecher", "glutstampfer", "bollwerk")
    # Vier freie Gassen nach unten: die Mechs schieben die Wracks vor sich her,
    # und an einer Kiste am Feldrand blieben sie damit stehen (gemeldet).
    for i in range(4):
        r.raeumen((f(4 + 6 * i, 0).x - 64, f(0, 0).y, 128, 21 * K.TILE))
    mechs = [r.wagen(a, f(4 + 6 * i, 2.6), 90, 0) for i, a in enumerate(arten)]
    texte = ("SCHNELL", "NAH DRAN", "HEISS", "SCHWER")
    # Die geparkten Autos, um die es am Ende geht.
    autos = [r.wagen(a, f(4 + 6 * i, 8.6), 90 + 20 * (i % 2), 0, leer=True)
             for i, a in enumerate(("buggy", "krad", "buggy", "funkwagen"))]
    for i, (w, t) in enumerate(zip(mechs, texte)):
        r.kamera(w.pos + V(0, 16), 0.46)
        r.fahrt(w.pos + V(0, 24), 1.6, 0.54, "gerade")
        w.schau(w.pos + V(160 if i % 2 else -160, 120))
        r.klang("mech_schritt", 0.6)
        r.schriften = []
        r.titel(w.b.werte.get("name", w.b.art.upper()), t, 1.5)
        yield 1.6
    r.schriften = []
    r.kamera(f(13, 5), 1.15)
    for w in mechs:
        w.schau(None)
        w.fahre(w.pos + V(0, 345), hoechst=70)
    r.fahrt(f(13, 9), 4.5, 1.4)
    r.sprich("FUNK", "Vorsicht mit den Autos. Die gehören...")

    def platt(dt):
        # Wer auf ein Auto tritt, tritt es platt.
        for w in mechs:
            for a in autos:
                # Der Funkwagen ist laenger: sonst schoebe ihn der Mech nur.
                nah = 100.0 if a.b.art == "funkwagen" else 76.0
                if not a.b.kaputt and w.pos.distance_to(a.pos) < nah:
                    a.zerstoeren()
                    r.beben(4)
        return any(not a.b.kaputt for a in autos)
    r.spur(platt)
    for i in range(7):
        r.nach(0.5 * i, lambda: (r.beben(1.8), r.klang("mech_schritt", 0.7)))
    yield from r.bis(lambda: all(a.b.kaputt for a in autos), 4.5)
    yield 0.5
    r.sprich("FUNK", "...ach, egal.")
    yield 2.2


@szene("e_kolonne", "ereignis", "INVENTUR", "Alles, was das Spiel an Rädern und Ketten hat.",
       karte="heerstrasse", dauer=18)
def _kolonne(r):
    f = r.feld(44, 8).kulisse()
    # Jeder mit so viel Luft vor sich, wie er lang ist (Kacheln zum Vordermann).
    arten = (("krad", 0), ("buggy", 2.6), ("funkwagen", 3.6), ("trosswagen", 4.4), ("panzerwagen", 4.4),
             ("flakwagen", 4.0), ("werfer", 4.6), ("jagdpanzer", 5.6), ("panzer", 4.8), ("flakpanzer", 4.6))
    zug, x = [], 42.0
    for a, luft in arten:
        x -= luft
        zug.append(r.wagen(a, f(x, 3.5), 0, 0))
    for w in zug:
        w.fahre(f(120, 3.5), hoechst=46)
    namen = {b.b: b.b.werte.get("name", b.b.art.upper()) for b in zug}
    r.kamera(f(43, 3.5), 0.62)
    r.fahrt(f(19, 3.5), 14.6, 0.72, "gerade")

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
    yield 11.8
    r.malen.remove(schild)
    r.fahrt(f(31, 3.5), 1.6, 2.1)
    yield 2.6


@szene("e_flak", "ereignis", "HIMMEL ZU", "Flak. Der Himmel ist heute geschlossen.",
       karte="stellung", dauer=15)
def _flak(r):
    f = r.feld(24, 12).kulisse()
    m = f.mitte
    r.ton = (156, 172, 210)
    flak = [r.wagen("flakpanzer", m + V(-120, 70), 0, 0), r.wagen("flakwagen", m + V(110, 84), 180, 0)]
    a = r.figur(m + V(-20, 96), 0, "gefreiter", "sturm", -90)
    a.pendel = 20
    r.lichter = [(w, 340, (246, 250, 255), 26) for w in flak] + [(m + V(0, 90), 150, (210, 206, 190), 0)]
    r.kamera(m + V(0, 40), 0.8)
    r.ort("FLAKSTELLUNG", "BESUCHSZEIT: KEINE")
    r.klang("bomber", 0.7)
    # Drei Transporter in Keilform, von links nach rechts.
    zug = [r.flieger(m + V(x - 620, y), m + V(1300, y), 165.0, hoch=118.0, team=1)
           for x, y in ((0, 10), (-120, -86), (-120, 92))]
    r.lichter += [(w, 170, (226, 232, 246), 0) for w in zug]
    yield 1.3
    r.blase(a, "!", 0.9)
    a.pendel = 0
    a.schau(m + V(-300, -200))
    for w in flak:
        w.schau(zug[0])
    r.fahrt(m + V(-20, -20), 1.6, 1.15)
    yield 1.1
    for w in flak:
        w.haelt = True

    def puff():
        from . import effekte
        z = zug[r.rnd.randrange(3)]
        if z.lebt and not z.brennt:
            p = z.ort + V(r.rnd.uniform(-10, 120), r.rnd.uniform(-70, 60))
            effekte.flak(r.b.welt, p, 0, z.hoch)
    for i in range(26):
        r.nach(0.15 * i, puff)
    yield 2.0
    # Der hintere bekommt etwas ab: er brennt, trudelt und faellt rechts hinter die Mauer.
    r.zeitlupe(0.6)
    zug[2].getroffen(lambda: r.klang("werfer_explosion", 0.8))
    r.fahrt(m + V(130, 40), 1.8, 1.3)
    r.lichter.append((zug[2], 260, (255, 190, 110), 0))
    yield 1.3
    r.zeitlupe(1.0)
    # Die anderen werfen ab, was sie dabeihaben.
    for z in zug[:2]:
        r.nach(0.2, lambda z=z: r.blaetter(z.ort, 46, hoch=z.hoch, breit=150.0, liegen=9.0))
    yield 1.6
    for w in flak:
        w.haelt = False
    r.fahrt(m + V(-10, 60), 2.0, 0.75)
    yield 2.4
    r.sprich("RICHTSCHÜTZE", "Das sind Prospekte.")
    yield 2.0
    a.schau(m + V(40, 140))
    r.sprich("GEFREITER", "Sandsäcke. Drei zum Preis von vier.")
    yield 3.0
