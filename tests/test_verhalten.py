# -*- coding: utf-8 -*-
"""
Verhaltenstests der Bots (seit 0.34.52): ganze Szenen im Testmodus, jede
mit mehreren Seeds, gemessen wird, was die Bots tun - nicht, wie sie es
intern rechnen.

Gebaut, weil der Besitzer meldete: "viele von den Systemen funktionieren
einfach noch nicht richtig ... kannst du wirklich auch gerne mega viele
Test-Suites schreiben, um zu sehen, dass das Verhalten auch funktioniert."

    python tests/test_verhalten.py                       alles, je Szene ein Prozess
    python tests/test_verhalten.py marsch ueberfall_marsch   nur diese Szenen
    python tests/test_verhalten.py --liste               die Namen der Szenen
    python tests/test_verhalten.py --saat 3              mit anderen Wuerfeln
    python tests/test_verhalten.py --seriell             nacheinander, ein Prozess

Mit derselben Saat geht jede Szene gleich aus, auch einzeln (seit 0.34.238).
Am Ende steht "FEHLER: keine" oder die Liste dessen, was nicht hielt.
"""
import math
import os
import random
import sys
import time

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ["DUSTFRONT_OHNE_LADEN"] = "1"      # nie cloudflared aus dem Netz (0.34.150)
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import teile as TE  # noqa: E402

SAAT = int(sys.argv[sys.argv.index("--saat") + 1]) if "--saat" in sys.argv else 0
# Bis 0.34.237 wuerfelte jeder Testmodus seine Einstiege ohne Seed, und
# dieselbe Szene ging mal so, mal so aus (Seed 72 im Hinterhalt).
von_vorn = TE.zufall_fest(SAAT)
TE.eigene_daten()

import pygame  # noqa: E402

from dustfront import config as K  # noqa: E402
from dustfront import testmodus as TM  # noqa: E402
from dustfront import bot_goap as BG  # noqa: E402
from dustfront import bots as BO  # noqa: E402
from dustfront.core import App  # noqa: E402
from dustfront import entities as ENT  # noqa: E402
from dustfront.entities import Geschoss  # noqa: E402

import werkzeug_aufnahme as W  # noqa: E402

app = App("verhalten", None, headless=True)
# Runden ohne Vorspann und Schlussszene: hier zaehlt, was die Bots tun.
app.opt["zwischensequenzen"] = "aus"
fails = []
DT = K.FIXED_DT


def pruef(text, ok, zusatz=""):
    print(("  ok    " if ok else "FEHLER  ") + text + (("   " + zusatz) if zusatz else ""))
    if not ok:
        fails.append(text)


def neu(seed):
    """Ein frischer Testmodus wie fuer eine Aufnahme, mit festem Zufall."""
    von_vorn(seed)
    tm = TM.Testmodus(app, karte="staubtal")
    tm._bot_rnd.seed(seed)            # Merkmale, Namen, Aufstellung: jedes Mal dieselben
    ENT.RND.seed(seed)                # Streuung der Schuesse: unabhaengig vom Abschnitt davor
    # Auch die Einstiegszonen der Mannschaften (seit 0.34.58): der Testmodus
    # wuerfelt sie ohne festen Seed, und ein Bot auf Streife geht zur Zone
    # der anderen - dieselbe Szene lief dann je nach Prozess anders (gesehen:
    # Feuerschutz einmal 1,2, einmal 0,2 Schuss je Sekunde).
    tm.rnd.seed(seed)
    tm._einstiegszonen_waehlen()
    tm.wiedereinstieg = False
    tm.verwundete_setzen(True)
    # Panzer und Panzerwagen (seit 0.34.59) stehen auf STAUBTAL dicht neben
    # zwei der Schlachtflaechen: die Bots liefen gegen sie und schossen in
    # ihr Blech, und die Szenen waren nicht mehr die, an denen die Grenzen
    # hier gemessen sind. Um geparkte Fahrzeuge herumzugehen lernen die
    # Bots noch nicht (wie beim Buggy) - diese Szenen pruefen ihre Taktik.
    for b in [b for b in tm.fahrzeuge if getattr(b, "rechteckig", False)]:
        tm.loeschen(b)
    return tm


def laufen(tm, sekunden, je_schritt=None, bis=None):
    """`bis` (alle 0,25 s gefragt): vorher aufhoeren, sobald feststeht, was
    die Szene zeigen soll. Nur fuer "irgendwann muss es soweit sein" - was
    die ganze Zeit gelten soll, braucht auch die ganze Zeit."""
    takt = max(1, int(0.25 / DT))
    for i in range(int(sekunden / DT)):
        tm.schritt(DT)
        if je_schritt is not None:
            je_schritt()
        if bis is not None and i % takt == takt - 1 and bis():
            break


class Schuesse:
    """Zaehlt jedes Geschoss, das ein Wesen aus `schuetzen` neu abfeuert -
    mit Ort und Richtung beim Abschuss."""

    def __init__(self, tm, schuetzen):
        self.tm = tm
        self.schuetzen = set(id(s) for s in schuetzen)
        # Die Wesen selbst festhalten, nicht nur ihre id(): ein verschwundenes
        # Geschoss gibt sonst seine Nummer frei, und ein neues mit derselben
        # wurde uebersehen (unter Python 3.8 oft).
        self.gesehen = {id(w): w for w in tm.welt.wesen}
        self.liste = []

    def schritt(self):
        for w in self.tm.welt.wesen:
            if id(w) in self.gesehen:
                continue
            self.gesehen[id(w)] = w
            if isinstance(w, Geschoss) and id(getattr(w, "von", None)) in self.schuetzen:
                self.liste.append((self.tm.welt.zeit, w.von, pygame.Vector2(w.pos),
                                   pygame.Vector2(1, 0).rotate(w.winkel)))


def abstand_zur_strecke(p, a, b):
    ab = b - a
    if ab.length_squared() < 1e-6:
        return p.distance_to(a)
    t = max(0.0, min(1.0, (p - a).dot(ab) / ab.length_squared()))
    return p.distance_to(a + ab * t)


def anteil(liste):
    return sum(1 for x in liste if x) / max(1, len(liste))


SEEDS = (11, 12, 13, 14, 15)


# ══════════════════════════════════════════════════════════════════
def nach_der_schlacht():
    print("\n-- Nach der Schlacht: die andere Seite liegt")
    schuesse_danach, denken_liegend, zeiten = [], [], []
    for seed in SEEDS:
        tm = neu(seed)
        tx, ty, v = W.flaeche(tm, random.Random(seed), 20, 11)
        rot = [tm.bot_setzen(v(14, 3 + 2 * i), 0, {"team": 0, "hirn": "goap"}) for i in range(4)]
        blau = [tm.bot_setzen(v(4, 3 + 2 * i), 0, {"team": 1, "hirn": "goap"}) for i in range(4)]
        W.kennen(rot, blau, tm)
        W.kennen(blau, rot, tm)
        laufen(tm, 1.0)
        for b in blau:
            if b.lebt and not b.am_boden:
                tm.toeten(b)
        zaehler = Schuesse(tm, rot)
        gefallen = tm.welt.zeit
        gedacht = {"n": 0}
        alt = BG.GoapHirn.fuehlen

        def fuehlen(self, alt=alt, gedacht=gedacht, blau=blau):
            if self.k in blau:
                gedacht["n"] += 1
            return alt(self)

        BG.GoapHirn.fuehlen = fuehlen
        t0 = time.perf_counter()
        laufen(tm, 8.0, zaehler.schritt)
        zeiten.append(time.perf_counter() - t0)
        BG.GoapHirn.fuehlen = alt
        # Bis er das naechste Mal hinsieht (takt), darf noch eine Kugel fliegen.
        frist = K.BOTS["takt"] + 0.1
        schuesse_danach.append(sum(1 for z, *_ in zaehler.liste if z - gefallen > frist))
        denken_liegend.append(gedacht["n"])
        tm.verlassen()
    pruef("Liegt die andere Seite ganz, schiesst keiner mehr",
          all(n == 0 for n in schuesse_danach), str(schuesse_danach))
    pruef("... und wer liegt, denkt nicht (kein fuehlen)", all(n == 0 for n in denken_liegend), str(denken_liegend))

    # Die Last: was ein Liegender selbst kostet (sein Denken und sein
    # Schritt), verglichen mit einem, der steht - gemeldet: "die Framerate
    # geht oft runter, wenn die eine Partei quasi vollstaendig verwundet ist".
    # Gemessen je Figur, nicht die ganze Szene: was die Stehenden tun,
    # haengt davon ab, was sie hoeren, und schwankte von Lauf zu Lauf.
    from dustfront.mehrspieler import Kaempfer

    def last(trupps, seed):
        tm = neu(seed)
        tx, ty, v = W.flaeche(tm, random.Random(seed), 22, 12)
        if trupps:
            a = tm.trupp_setzen(v(18, 6), 0, {"groesse": 6, "team": 0, "fuehrer": "funk", "mischung": "gemischt"})
            b = tm.trupp_setzen(v(4, 6), 0, {"groesse": 6, "team": 1, "fuehrer": "funk", "mischung": "gemischt"})
            rot, blau = a.mitglieder, b.mitglieder
        else:
            rot = [tm.bot_setzen(v(16, 3 + 2 * i), 0, {"team": 0, "hirn": "goap"}) for i in range(4)]
            blau = [tm.bot_setzen(v(3 + (i % 2) * 3, 1 + i), 0, {"team": 1, "hirn": "goap"}) for i in range(8)]
        W.kennen(rot, blau, tm)
        W.kennen(blau, rot, tm)
        laufen(tm, 0.5)
        # Einer von BLAU bleibt stehen (und unverwundbar): sonst stuende
        # keiner mehr, der helfen koennte, und die Liegenden stuerben seit
        # 0.34.207 sofort (Gefecht._niemand_hilft) - es gaebe nichts zu messen.
        blau[0].unverwundbar = 1e9
        for x in blau[1:]:
            if x.lebt and not x.am_boden:
                tm.toeten(x)
        laufen(tm, 0.5)
        zeit = {True: 0.0, False: 0.0}
        zahl = {True: 0, False: 0}
        alt_schritt, alt_eingabe = Kaempfer.schritt, BO.BotHirn.eingabe

        def gemessen(alt, figur):
            def f(self, *a):
                k = figur(self)
                liegt = bool(getattr(k, "am_boden", False))
                t0 = time.perf_counter()
                r = alt(self, *a)
                zeit[liegt] += time.perf_counter() - t0
                zahl[liegt] += 1
                return r
            return f

        Kaempfer.schritt = gemessen(alt_schritt, lambda s: s)
        BO.BotHirn.eingabe = gemessen(alt_eingabe, lambda s: s.k)
        try:
            laufen(tm, 4.0)
        finally:
            Kaempfer.schritt, BO.BotHirn.eingabe = alt_schritt, alt_eingabe
        tm.verlassen()
        return zeit, zahl

    for trupps, text in ((False, "Ein Liegender"), (True, "Ein Liegender im Trupp")):
        zeit, zahl = {True: 0.0, False: 0.0}, {True: 0, False: 0}
        for seed in SEEDS[:3]:
            z, n = last(trupps, seed)
            for x in (True, False):
                zeit[x] += z[x]
                zahl[x] += n[x]
        liegt = zeit[True] / max(1, zahl[True])
        steht = zeit[False] / max(1, zahl[False])
        pruef("%s kostet je Bild hoechstens ein Fuenftel von einem, der steht" % text,
              zahl[True] > 0 and liegt <= steht * 0.2,
              "%.4f ms / %.4f ms (x%.2f)" % (liegt * 1e3, steht * 1e3, liegt / max(1e-9, steht)))


# ══════════════════════════════════════════════════════════════════
def kein_fehlfeuer():
    print("\n-- Kein Feuer ins Leere, auf Geraeusche, auf Kameraden")
    leer, kamerad = [], []
    for seed in SEEDS:
        # Er hoert nur einen Schuss - sieht aber niemanden.
        tm = neu(seed)
        tx, ty, v = W.flaeche(tm, random.Random(seed), 20, 11)
        b = tm.bot_setzen(v(14, 5), 0, {"team": 0, "hirn": "goap"})
        zaehler = Schuesse(tm, [b])

        def hoeren(tm=tm, v=v):
            g = tm.__dict__.setdefault("_bot_geraeusche", [])
            if int(tm.welt.zeit / DT) % 60 == 0:
                g.append((v(2, 5), 0, tm.welt.zeit, "fremd", 900.0))

        laufen(tm, 5.0, lambda: (hoeren(), zaehler.schritt()))
        leer.append(len(zaehler.liste))
        tm.verlassen()

        # Ein Kamerad steht in der Schusslinie.
        tm = neu(seed)
        tx, ty, v = W.flaeche(tm, random.Random(seed), 20, 11)
        a = tm.bot_setzen(v(15, 5), 0, {"team": 0, "hirn": "goap", "waffe": "sturm"})
        a.unverwundbar = 1e9
        mitte = tm.puppe_setzen(v(9, 5), 0, {"team": 0, "leben": 10.0})
        mitte.unverwundbar = 1e9
        ziel = tm.puppe_setzen(v(3, 5), 0, {"team": 1, "leben": 10.0})
        ziel.unverwundbar = 1e9
        zaehler = Schuesse(tm, [a])
        laufen(tm, 4.0, zaehler.schritt)
        durch = [1 for _z, _w, p, r in zaehler.liste
                 if abstand_zur_strecke(mitte.pos, p, p + r * p.distance_to(ziel.pos)) < 14.0]
        kamerad.append(len(durch))
        tm.verlassen()
    pruef("Wer nur einen Schuss hoert und niemanden sieht, schiesst nicht ins Leere",
          all(n == 0 for n in leer), str(leer))
    pruef("Steht ein Kamerad in der Schusslinie, schiesst er nicht durch ihn hindurch",
          all(n == 0 for n in kamerad), str(kamerad))


# ══════════════════════════════════════════════════════════════════
def luecke(tm, k):
    """Wie viele Pixel zwischen dem Rand der Figur und der naechsten festen
    Kachel frei sind (negativ: sie beruehrt sie schraeg)."""
    T = K.TILE
    e = tm.welt.ebene(k.ebene)
    cx, cy = int(k.pos.x // T), int(k.pos.y // T)
    best = 1e9
    for ty in range(cy - 3, cy + 4):
        for tx in range(cx - 3, cx + 4):
            if not K.KACHELN[e.kachel(tx, ty)]["fest"]:
                continue
            nx = max(tx * T, min(k.pos.x, (tx + 1) * T))
            ny = max(ty * T, min(k.pos.y, (ty + 1) * T))
            best = min(best, math.hypot(k.pos.x - nx, k.pos.y - ny) - k.radius)
    return best


def mitte_von(liste, sonst=99.0):
    return sorted(liste)[len(liste) // 2] if liste else sonst


def deckung_dicht():
    print("\n-- Dicht an die Deckung, wenn auf ihn geschossen wird")
    dicht, gedeckt_ende = [], []
    for seed in SEEDS:
        tm = neu(seed)
        tx, ty, v = W.flaeche(tm, random.Random(seed), 20, 11)
        W.setzen(tm, tx, ty, [(9, 4), (9, 5), (9, 6)], K.KISTE)
        b = tm.bot_setzen(v(13, 5), 0, {"team": 0, "hirn": "goap", "waffe": "sturm"})
        b.hirn.merkmale["mut"] = 0.2
        # Nicht unverwundbar: Treffer muss er spueren (Stress), sonst hat er
        # keinen Grund, sich zu decken. Viel Leben, damit er nicht faellt.
        b.max_leben = b.leben = 2000.0
        # Der Gegner schiesst wirklich - sonst hat er keinen Grund, sich zu
        # decken. Er geht nicht zu Boden.
        g = tm.bot_setzen(v(3, 5), 0, {"team": 1, "hirn": "goap", "waffe": "sturm"})
        g.hirn.merkmale["mut"] = 0.9
        g.unverwundbar = 1e9
        W.kennen([b], [g], tm)
        W.kennen([g], [b], tm)
        proben = []

        def messen(tm=tm, b=b, proben=proben):
            if int(tm.welt.zeit / DT) % 12 != 0 or not b.hirn._in_deckung():
                return
            if b.hirn._lehnen is not None and b.hirn._lehnen["phase"] != "drin":
                return
            proben.append(luecke(tm, b))

        laufen(tm, 10.0, messen)
        if len(proben) >= 3:
            dicht.append(mitte_von(proben))
        gedeckt_ende.append(len(proben) >= 3)
        tm.verlassen()
    # Die Luecke zaehlt nur, wo er in Deckung war - ob er es war, prueft
    # die naechste Zeile.
    pruef("Wer in Deckung geht, steht dicht dahinter (Mitte der Proben hoechstens 12 px Luecke)",
          len(dicht) >= 3 and anteil([d <= 12.0 for d in dicht]) >= 0.75, "Luecken %s" % [round(d) for d in dicht])
    pruef("... und er ist ueberhaupt in Deckung gegangen", anteil(gedeckt_ende) >= 0.8, str(gedeckt_ende))


# ══════════════════════════════════════════════════════════════════
def abschnitte():
    print("\n-- Geknickte Front (die Szene aus der Aufnahme): jeder Abschnitt schiesst auf seine Gruppe")
    treu, beide, dicht, wechsel = [], [], [], []
    for seed in SEEDS:
        tm = neu(seed)
        titel, leute, _f, dauer, _z = W.szene_abschnitte(tm, random.Random(seed))
        trupp = leute[0].hirn.trupp
        feinde = [k for k in tm.kaempfer.values() if k.team == 1]
        ziele, luecken, gruppe_von = [], [], {}
        st = {"wechsel": 0}

        def gruppe(ort, feinde=feinde):
            # Die Gruppe, deren Mitte dem Blickpunkt am naechsten ist.
            nah = min(feinde, key=lambda q: q.pos.distance_to(ort))
            return "W" if nah.pos.x < min(q.pos.x for q in feinde) + 64 else "N"

        def merken(tm=tm, trupp=trupp, ziele=ziele, luecken=luecken, gruppe_von=gruppe_von, st=st):
            if trupp.abschnitte < 2:
                return
            for m in trupp.lebende():
                bl = trupp.blick_fuer(m)
                if bl is None:
                    continue
                g = gruppe(bl)
                if gruppe_von.get(m.nummer, g) != g:
                    st["wechsel"] += 1
                gruppe_von[m.nummer] = g
                z = m.hirn.ziel
                if m.feuert and z is not None:
                    ziele.append((gruppe(z.pos) == g, gruppe(z.pos)))
                if tm.welt.zeit > dauer * 0.5 and int(tm.welt.zeit / DT) % 30 == 0:
                    luecken.append(luecke(tm, m))

        laufen(tm, dauer, merken)
        treu.append(anteil([a for a, _g in ziele]) if ziele else 0.0)
        beide.append(len(set(g for _a, g in ziele)) == 2)
        dicht.append(mitte_von(luecken))
        wechsel.append(st["wechsel"])
        tm.verlassen()
    pruef("Wer zu einer Gruppe schaut, schiesst auf sie (wenigstens 90 Prozent)",
          anteil([t >= 0.9 for t in treu]) >= 0.8, str([round(t, 2) for t in treu]))
    pruef("... beide Gruppen bekommen Feuer", anteil(beide) >= 0.8, str(beide))
    pruef("... in der zweiten Haelfte stehen sie dicht an den Kisten (Mitte hoechstens 16 px)",
          anteil([d <= 16.0 for d in dicht]) >= 0.8, str([round(d) for d in dicht]))
    pruef("... und keiner wechselt dauernd den Abschnitt (hoechstens 3 Wechsel je Szene)",
          all(n <= 3 for n in wechsel), str(wechsel))


# ══════════════════════════════════════════════════════════════════
def bergen():
    print("\n-- Bergen: der Naechste zieht ihn hinter die Mauer, dort hilft er auf - die anderen bleiben in Deckung")
    from dustfront.trupp import sieht_durch_rauch
    gelungen, gedeckt, gezogen, naechster = [], [], [], []
    einer, andere_offen, werfer_offen = [], [], []
    reicht = max(K.BOTS["reichweite"].values())
    for seed in SEEDS:
        tm = neu(seed)
        tx, ty, v = W.flaeche(tm, random.Random(seed), 20, 11)
        W.setzen(tm, tx, ty, [(13, y) for y in range(2, 9)], K.WAND)
        trupp = tm.trupp_setzen(v(15, 5), 0, {"groesse": 4, "team": 0, "fuehrer": "funk", "mischung": "gemischt"})
        feinde = [tm.puppe_setzen(v(2, 4 + 2 * i), 0, {"team": 1, "leben": 10.0}) for i in range(2)]
        for f in feinde:
            f.unverwundbar = 1e9
        opfer = next(m for m in trupp.mitglieder if m is not trupp.fuehrer)
        opfer.pos.update(v(9, 5))
        opfer.vorher.update(opfer.pos)
        W.kennen(trupp.mitglieder, feinde, tm)
        laufen(tm, 1.0)
        tm.toeten(opfer)
        nah = sorted((m for m in trupp.lebende() if m is not opfer and m is not trupp.fuehrer),
                     key=lambda m: m.pos.distance_to(opfer.pos))[:1]
        st = {"zieh": 0, "zieher": None, "hilf_ort": None, "holen": set(), "werfer": set(), "offen": {}}

        def offen(m, tm=tm, feinde=feinde):
            # Offen ist, wen ein Gegner in Reichweite sieht und treffen kann.
            return any(f.pos.distance_to(m.pos) <= reicht and tm.welt.deckung(f.pos, m.pos, 0) == ""
                       and sieht_durch_rauch(tm.welt, f.pos, m.pos, 0) for f in feinde)

        def beobachten(trupp=trupp, opfer=opfer, st=st):
            for m in trupp.mitglieder:
                if m is opfer or m.am_boden:
                    continue
                a = m.hirn.gehirn.aktion.name if m.hirn.gehirn.aktion else ""
                if a in ("zum_kameraden", "kamerad_ziehen", "aufhelfen", "aufhelfen_offen") \
                        or m.zieht == opfer.nummer or m.hilft == opfer.nummer:
                    st["holen"].add(m.nummer)
                if a == "rauch_werfen":
                    st["werfer"].add(m.nummer)
                # Zum Feuerschutz darf er sich herauslehnen (seit 0.34.54,
                # gemeldet: "dass sie Gegner davon abhalten, die Person, die
                # gerade am Bergen ist, anzugreifen") - sonst nicht offen.
                # Der Schritt zurueck in die Deckung gehoert dazu (seit
                # 0.34.207): gezaehlt wurde nur "raus", und wer oft Feuerschutz
                # gab, sammelte die Rueckwege an (gemessen bis 1,8 s in 20 s) -
                # mehr als die Zeit, die er wirklich offen stand.
                lehnt = (m.hirn._lehnen is not None and m.hirn._lehnen["phase"] in ("raus", "zurueck")) or m.feuert
                if offen(m) and not lehnt:
                    st["offen"][m.nummer] = st["offen"].get(m.nummer, 0.0) + DT
                if m.zieht == opfer.nummer:
                    st["zieh"] += 1
                    st["zieher"] = st["zieher"] or m
                if m.hilft == opfer.nummer and st["hilf_ort"] is None:
                    st["hilf_ort"] = pygame.Vector2(opfer.pos)

        for _ in range(int(30.0 / DT)):
            tm.schritt(DT)
            beobachten()
            if opfer.lebt and not opfer.am_boden:
                break
        gelungen.append(opfer.lebt and not opfer.am_boden)
        # Gedeckt vor jedem, der ihn von dort aus treffen koennte - weiter
        # weg als jede Waffe reicht, schadet freie Sicht nicht.
        reicht = max(K.BOTS["reichweite"].values())
        gedeckt.append(st["hilf_ort"] is not None
                       and all(tm.welt.deckung(f.pos, st["hilf_ort"], 0) != ""
                               or f.pos.distance_to(st["hilf_ort"]) > reicht for f in feinde))
        gezogen.append(st["zieh"] * DT >= 1.0)
        naechster.append(st["zieher"] is not None and st["zieher"] in nah)
        einer.append(len(st["holen"]) == 1)
        andere_offen.append(max([t for n, t in st["offen"].items()
                                 if n not in st["holen"] and n not in st["werfer"]] or [0.0]))
        werfer_offen.append(max([st["offen"].get(n, 0.0) for n in st["werfer"]] or [0.0]))
        tm.verlassen()
    pruef("Der Verwundete steht nach hoechstens 30 Sekunden wieder (wenigstens 4 von 5)",
          anteil(gelungen) >= 0.8, str(gelungen))
    pruef("... aufgeholfen wird gedeckt vor jedem Gegner, der ihn treffen koennte", anteil(gedeckt) >= 0.8, str(gedeckt))
    pruef("... vorher wurde er wirklich gezogen (wenigstens eine Sekunde)", anteil(gezogen) >= 0.8, str(gezogen))
    pruef("... und gezogen hat der, der ihm am naechsten war (nicht der Anfuehrer)", anteil(naechster) >= 0.8, str(naechster))
    # Gemeldet (0.34.53): "alle Bots haben ihre Deckung verlassen, um zu
    # bergen" - das macht das Bergen zur Todesfalle.
    pruef("Nur einer holt ihn - nicht der ganze Trupp", all(einer), str(einer))
    pruef("... wer weder holt noch Rauch wirft, steht waehrenddessen nicht offen, ausser zum Feuern (hoechstens 0,5 s)",
          all(t <= 0.5 for t in andere_offen), str([round(t, 1) for t in andere_offen]))
    pruef("... und wer den Rauch wirft, steht nur kurz offen, ausser zum Feuern (hoechstens 3 s)",
          all(t <= 3.0 for t in werfer_offen), str([round(t, 1) for t in werfer_offen]))


# ══════════════════════════════════════════════════════════════════
def feuerschutz():
    print("\n-- Feuerschutz beim Bergen: ein Gegner, der schiesst - die anderen halten ihn nieder")
    # Gemeldet (0.34.54): "Wenn ich spiele, dann kann ich tatsaechlich einfach
    # einen anschiessen, bis er stirbt. Dann kommt ein anderer raus und ich
    # kann ihn einfach wieder anschiessen, werde dabei nicht beschossen."
    from dustfront.trupp import sieht_durch_rauch
    reicht = max(K.BOTS["reichweite"].values())
    je_s, nieder, offen_anteil = [], [], []
    # Der Gegner steht fuer einen Spieler, der trifft. Seit 0.34.91 streut
    # das Sturmgewehr mehr (gewuenscht); geprueft wird hier aber der
    # Feuerschutz, nicht die Waffe - darum in dieser Szene die Streuung von
    # vorher. Mit der neuen kam der Gegner in einem Lauf ungetroffen bis
    # hinter die Mauer, und es gab dort nichts mehr zu decken.
    alt_sturm = dict(K.WAFFEN["sturm"])
    K.WAFFEN["sturm"].update(streuung=2.2, streuung_lauf=3.6)
    # Ebenso der Abpraller am Fass (seit 0.34.170): die Kisten hier sind Faesser,
    # und ein Streifschuss, der abprallt, brachte den Ablauf des ersten Seeds
    # durcheinander (0,0 statt 0,37 Schuss je Sekunde) - geprueft wird der
    # Feuerschutz, nicht das Fass (das prueft test_spiel, Abschnitt 0.34.170).
    alt_abprall = K.ZERSTOERUNG["fass_abprall"]
    K.ZERSTOERUNG["fass_abprall"] = 0.0
    # Ebenso der Schwenk beim Flaechenfeuer (seit 0.34.212 hoechstens 12 Grad
    # zu jeder Seite): der Gegner schwenkte damit anders ueber den Trupp, und
    # der Ablauf von Seed 14 kippte (0,21 statt 0,89 Schuss je Sekunde) - auf
    # zehn anderen Seeds aenderte der Winkel nichts. Ein Spieler schwenkt
    # ohnehin nicht wie ein Bot; geprueft wird der Feuerschutz des Trupps.
    alt_flaeche = K.BOTS["flaeche_winkel"]
    K.BOTS["flaeche_winkel"] = 90.0
    try:
        for seed in SEEDS:
            tm = neu(seed)
            tx, ty, v = W.flaeche(tm, random.Random(seed), 20, 11)
            W.setzen(tm, tx, ty, [(13, y) for y in range(2, 9)], K.WAND)
            W.setzen(tm, tx, ty, [(14, 1), (14, 9)], K.KISTE)
            trupp = tm.trupp_setzen(v(15, 5), 0, {"groesse": 4, "team": 0, "fuehrer": "funk", "mischung": "gemischt"})
            # Der Gegner steht fuer den Spieler: er schiesst, und er faellt nicht.
            g = tm.bot_setzen(v(6, 2), 0, {"team": 1, "hirn": "goap", "waffe": "sturm"})
            g.unverwundbar = 1e9
            g.hirn.merkmale["mut"] = 0.9
            opfer = next(m for m in trupp.mitglieder if m is not trupp.fuehrer)
            opfer.pos.update(v(9, 5))
            opfer.vorher.update(opfer.pos)
            for m in trupp.mitglieder:
                m.max_leben = m.leben = 2000.0      # sie spueren Treffer, fallen aber nicht
            W.kennen(trupp.mitglieder, [g], tm)
            W.kennen([g], trupp.mitglieder, tm)
            laufen(tm, 1.0)
            tm.toeten(opfer)
            zaehler = Schuesse(tm, trupp.mitglieder)
            gort, st = [], {"nieder": 0.0, "offen": 0.0, "da": 0.0}
            for _ in range(int(20.0 / DT)):
                n = len(zaehler.liste)
                tm.schritt(DT)
                zaehler.schritt()
                gort += [pygame.Vector2(g.pos)] * (len(zaehler.liste) - n)
                if getattr(g.hirn, "unterdrueckt", 0.0) > 0.0:
                    st["nieder"] += DT
                b = trupp.bergung or {}
                for m in trupp.lebende():
                    if m is opfer or m.nummer in b.get("retter", ()):
                        continue
                    st["da"] += DT
                    lehnt = (m.hirn._lehnen is not None and m.hirn._lehnen["phase"] == "raus") or m.feuert
                    if (not lehnt and g.pos.distance_to(m.pos) <= reicht and tm.welt.deckung(g.pos, m.pos, 0) == ""
                            and sieht_durch_rauch(tm.welt, g.pos, m.pos, 0)):
                        st["offen"] += DT
                if opfer.lebt and not opfer.am_boden:
                    break
            dauer = max(1.0, tm.welt.zeit - 2.0)
            retter = set((trupp.bergung or {}).get("retter", ()))
            auf_ihn = [1 for (_z, w, p, r), go in zip(zaehler.liste, gort)
                       if w.nummer not in retter and abs((r.angle_to(go - p) + 180.0) % 360.0 - 180.0) < 15.0]
            je_s.append(len(auf_ihn) / dauer)
            nieder.append(st["nieder"] / dauer)
            offen_anteil.append(st["offen"] / max(1e-6, st["da"]))
            tm.verlassen()
    finally:
        K.WAFFEN["sturm"].clear()
        K.WAFFEN["sturm"].update(alt_sturm)
        K.ZERSTOERUNG["fass_abprall"] = alt_abprall
        K.BOTS["flaeche_winkel"] = alt_flaeche
    pruef("Die anderen schiessen auf den, der den Retter bedroht (im Schnitt wenigstens 0,8 Schuss je Sekunde, keiner unter 0,3)",
          sum(je_s) / len(je_s) >= 0.8 and min(je_s) >= 0.3, str([round(x, 2) for x in je_s]))
    pruef("... er ist dabei meist niedergehalten (wenigstens 40 Prozent der Zeit)",
          sum(nieder) / len(nieder) >= 0.4, str([round(x, 2) for x in nieder]))
    pruef("... und offen stehen sie nur zum Feuern - sonst hoechstens ein Viertel der Zeit",
          sum(offen_anteil) / len(offen_anteil) <= 0.25, str([round(x, 2) for x in offen_anteil]))


# ══════════════════════════════════════════════════════════════════
def mauern():
    print("\n-- Nicht durch Mauern: zwei Trupps, Mauern und Kisten dazwischen")
    # Gemeldet (0.34.54): "Bots versuchen oft durch Mauern zu schiessen" -
    # gemessen waren es 17 Prozent aller Bilder, in denen sie feuerten.
    zahl = {"wand": 0, "hindernis": 0, "frei": 0}
    alt = BO.BotHirn.eingabe

    def eingabe(self, dt):
        ein = alt(self, dt)
        k = self.k
        if ein.get("feuert") and k.waffe_daten.get("art") == "schuss":
            d = self.g.welt.deckung(k.pos, pygame.Vector2(ein["ziel"]), k.ebene)
            zahl[d or "frei"] += 1
        return ein

    BO.BotHirn.eingabe = eingabe
    try:
        for seed in SEEDS[:3]:
            tm = neu(seed)
            tx, ty, v = W.flaeche(tm, random.Random(seed), 24, 13)
            W.setzen(tm, tx, ty, [(12, y) for y in (2, 3, 4, 8, 9, 10)] + [(7, 6), (17, 6)], K.WAND)
            W.setzen(tm, tx, ty, [(9, 3), (15, 9)], K.KISTE)
            a = tm.trupp_setzen(v(20, 6), 0, {"groesse": 5, "team": 0, "fuehrer": "funk", "mischung": "gemischt"})
            b = tm.trupp_setzen(v(4, 6), 0, {"groesse": 5, "team": 1, "fuehrer": "funk", "mischung": "gemischt"})
            for m in a.mitglieder + b.mitglieder:
                m.max_leben = m.leben = 1500.0
            W.kennen(a.mitglieder, b.mitglieder, tm)
            W.kennen(b.mitglieder, a.mitglieder, tm)
            laufen(tm, 15.0)
            tm.verlassen()
    finally:
        BO.BotHirn.eingabe = alt
    pruef("Keiner feuert, wenn eine Mauer zwischen ihm und dem Punkt steht, auf den er zielt",
          zahl["wand"] == 0, str(zahl))
    pruef("... gefeuert wird trotzdem (das Gefecht findet statt)", zahl["frei"] > 500, str(zahl))


def beobachtet(tm, sekunden, beob):
    """laufen() mit einem Beobachter, der `tm` kennt und je Schritt misst."""
    if beob is not None:
        beob.tm = tm
    laufen(tm, sekunden, beob.schritt if beob is not None else None)


def schlacht(seed, sekunden, beob=None):
    """Drei Trupps gegen drei, frei auf einer Flaeche: am Ende liegen viele."""
    tm = neu(seed)
    tx, ty, v = W.flaeche(tm, random.Random(seed), 30, 16)
    for i in range(3):
        tm.trupp_setzen(v(24, 3 + i * 5), 0, {"groesse": 6, "team": 0, "fuehrer": "funk", "mischung": "gemischt"})
        tm.trupp_setzen(v(4, 3 + i * 5), 0, {"groesse": 6, "team": 1, "fuehrer": "funk", "mischung": "gemischt"})
    beobachtet(tm, sekunden, beob)
    return tm


class Planzaehler:
    """Gemeldet (0.34.55): "die performance leidet noch immer unter vielen
    bots am boden". Gemessen: solange einer geborgen wurde, lief der Planer
    fuer Ziele ohne Weg jedes Mal bis an seine Grenze (400 Zustaende, rund
    3 ms) - im Mittel 170 bis 290 Zustaende je Plan, das Bild brauchte
    doppelt so lange. Gezaehlt statt gestoppt, damit der Test nicht von der
    Maschine abhaengt."""

    def __init__(self):
        self.tm = None
        self.zahl = {"plaene": 0, "knoten": 0, "hoechstens": 0}
        self.liegend = {}

    def schritt(self):
        self.liegend[id(self.tm)] = max(self.liegend.get(id(self.tm), 0),
                                        sum(1 for k in self.tm.kaempfer.values() if k.lebt and k.am_boden))

    def __enter__(self):
        import dustfront.goap as G
        import heapq
        zahl = self.zahl

        class Zaehler:
            heappop = staticmethod(heapq.heappop)

            @staticmethod
            def heappush(liste, eintrag):
                zahl["knoten"] += 1
                heapq.heappush(liste, eintrag)

        self._alt = alt = G.planen

        def planen(*a, **k):
            vorher = zahl["knoten"]
            zahl["plaene"] += 1
            p = alt(*a, **k)
            zahl["hoechstens"] = max(zahl["hoechstens"], zahl["knoten"] - vorher)
            return p

        G.heapq, G.planen = Zaehler, planen
        return self

    def __exit__(self, *_grund):
        import dustfront.goap as G
        import heapq
        G.heapq, G.planen = heapq, self._alt


def bergen_szene(seed, sekunden, beob=None):
    """Wie in bergen(): ein Trupp hinter einer Mauer, einer liegt davor."""
    tm = neu(seed)
    tx, ty, v = W.flaeche(tm, random.Random(seed), 20, 11)
    W.setzen(tm, tx, ty, [(13, y) for y in range(2, 9)], K.WAND)
    trupp = tm.trupp_setzen(v(15, 5), 0, {"groesse": 4, "team": 0, "fuehrer": "funk", "mischung": "gemischt"})
    feinde = [tm.puppe_setzen(v(2, 4 + 2 * i), 0, {"team": 1, "leben": 10.0}) for i in range(2)]
    for f in feinde:
        f.unverwundbar = 1e9
    opfer = next(m for m in trupp.mitglieder if m is not trupp.fuehrer)
    opfer.pos.update(v(9, 5))
    opfer.vorher.update(opfer.pos)
    W.kennen(trupp.mitglieder, feinde, tm)
    laufen(tm, 1.0)
    tm.toeten(opfer)
    beobachtet(tm, sekunden, beob)
    return tm


class Helfer:
    """Was Helfer am Liegenden tun: wie lange einer, der bergen will,
    in Reichweite steht, ohne zu ziehen oder aufzuhelfen; wie oft einer
    das Aufhelfen nach der Haelfte abbricht; wie oft einer einen anderen
    zieht oder aufhebt, als den, den er bergen will."""

    def __init__(self):
        self.tm = None
        self.warten = {}
        self.vorher = {}
        self.ab_halb = 0
        self.falsch = 0
        self.ab_warum = []
        self.fasste = {}
        self.hilfen = 0

    def schritt(self):
        tm = self.tm
        reich = K.REVIVE["reichweite"]
        for k in tm.kaempfer.values():
            alt = self.vorher.get(k.nummer)
            jetzt = k.hilft if k.lebt and not k.am_boden else None
            if alt is not None and jetzt != alt and k.lebt and not k.am_boden:
                x = tm.kaempfer.get(alt)
                g = getattr(getattr(k, "hirn", None), "gehirn", None)
                warum = g.ziel.name if g is not None and g.ziel is not None else "-"
                # Einer Granate weicht er aus - das ist kein Fehler.
                if (x is not None and x.lebt and x.am_boden and x.revive_stand >= K.VERWUNDET["zu_ende"]
                        and warum != "granate_ausweichen"):
                    self.ab_halb += 1
                    self.ab_warum.append(warum)
            self.vorher[k.nummer] = jetzt
            h = getattr(k, "hirn", None)
            g = getattr(h, "gehirn", None)
            if g is None or not k.lebt or k.am_boden:
                continue
            x = h._opfer()
            if x is None:
                continue
            # Wen er neu anfasst: ist es ein anderer als der, den er bergen
            # will, hat er den Falschen gegriffen. Gezaehlt wird das Zugreifen,
            # nicht jedes Bild - im Bild, in dem einer aufsteht, wechselt sein
            # Opfer schon, waehrend "hilft" noch auf dem alten steht.
            fasst = k.zieht if k.zieht is not None else k.hilft
            if fasst is not None and fasst != self.fasste.get((id(tm), k.nummer)) and fasst != x.nummer:
                self.falsch += 1
            self.fasste[(id(tm), k.nummer)] = fasst
            if (g.ziel is not None and g.ziel.name == "kamerad_bergen" and x.ebene == k.ebene
                    and k.pos.distance_to(x.pos) <= reich and k.zieht is None and k.hilft is None):
                schluessel = (id(tm), k.nummer, x.nummer)
                self.warten[schluessel] = self.warten.get(schluessel, 0.0) + DT


class Drehungen:
    """Zaehlt, wie oft sich ein Bot binnen drei Sekunden um wenigstens 330
    Grad in eine Richtung dreht - und ob er dabei fast auf der Stelle stand
    (weniger als 80 px vom Anfang des Fensters)."""

    def __init__(self):
        self.tm = None
        self.spur = {}
        self.stand = 0
        self.alle = 0
        self.wo = []

    def schritt(self):
        jetzt = self.tm.welt.zeit
        for k in self.tm.kaempfer.values():
            h = getattr(k, "hirn", None)
            # Je Szene und Kaempfer: die Nummern beginnen in jeder Szene neu.
            schluessel = (id(self.tm), k.nummer)
            if h is None or not k.lebt or k.am_boden:
                self.spur.pop(schluessel, None)
                continue
            s = self.spur.setdefault(schluessel, {"w": h.blick, "q": []})
            d = (h.blick - s["w"] + 180.0) % 360.0 - 180.0
            s["w"] = h.blick
            s["q"].append((jetzt, d, pygame.Vector2(k.pos)))
            while s["q"] and s["q"][0][0] < jetzt - 3.0:
                s["q"].pop(0)
            if abs(sum(x[1] for x in s["q"])) >= 330.0:
                self.alle += 1
                if s["q"][0][2].distance_to(k.pos) < 80.0:
                    self.stand += 1
                    g = getattr(h, "gehirn", None)
                    self.wo.append("%s %.1f %s" % (k.name, jetzt, g.ziel.name if g and g.ziel else "-"))
                s["q"] = []


class Flucht:
    """Zaehlt Bilder, in denen ein Bot in Panik ist, und solche, in denen
    er flieht."""

    def __init__(self):
        self.tm = None
        self.panik = 0
        self.flieht = 0

    def schritt(self):
        for k in self.tm.kaempfer.values():
            g = getattr(getattr(k, "hirn", None), "gehirn", None)
            if g is None or not k.lebt or k.am_boden:
                continue
            if k.hirn.innen.panik:
                self.panik += 1
            if g.aktion is not None and g.aktion.name == "fliehen":
                self.flieht += 1


class Alle:
    """Mehrere Beobachter auf derselben Szene."""

    def __init__(self, *beob):
        self.beob = beob

    def __setattr__(self, name, wert):
        if name == "tm":
            for b in self.beob:
                b.tm = wert
        else:
            super().__setattr__(name, wert)

    def schritt(self):
        for b in self.beob:
            b.schritt()


def beobachtete_gefechte():
    """Drei Schlachten (sechs Trupps, viele Liegende) und fuenfmal ein
    Trupp, der einen Liegenden birgt - mit allen Beobachtern zugleich. Bis
    0.34.237 rechneten vier Szenen (planer, bergen_fluessig, drehen,
    keine_flucht) dieselben Gefechte mit denselben Seeds je fuer sich.

    Bergen (gemeldet 0.34.55): "Oft gibt es eine laengere zeit in der der
    helfer neben dem kameraden steht oder rumlaeuft bevor er anfaengt ihn
    zu ziehen oder wiederzubeleben." Gemessen waren es bis zu 18 s: lag ein
    zweiter daneben, griff er den falschen, zog ihn ein Stueck, ging
    zurueck und griff wieder den falschen; mitten im Aufhelfen plante er
    das Ziehen fuer billiger und liess los; zwei Helfer schoben einander
    an die Grenze der Reichweite und fielen abwechselnd heraus.

    Drehen (gemeldet 0.34.55): "teils drehen sich bots in verschiedensten
    Situationen um 360 grad, wobei das nie irgendeinen vorteil oder sinn
    hat." Gemessen in diesen Szenen vorher 7 bis 8 Mal, vier- bis
    siebenmal davon fast auf der Stelle - der Blick folgte jedem
    Trippelschritt zur Stellung, das Umschauen ging bis fast nach hinten und
    kehrte "vorwaerts" zurueck, Geraeusche zogen den Blick vom Gegner weg,
    den er gerade bekaempfte, und die Linie des Trupps schwenkte mit jedem
    Blick des Anfuehrers. Danach 1 bis 2, im Stand 0 bis 1.

    Flucht (gemeldet 0.34.56): "Entfern fliehen bitte einmal aus dem ablauf
    in runden, in der kampagne ist das sinnvoll aber hier wirkt es fuer
    spieler wie ein bug oder fehlerhafte AI." Panik gibt es weiter - nur
    rennt keiner weg."""
    print("\n-- Drei Schlachten und fuenfmal Bergen: Planer, Helfer, Drehungen, Flucht")
    h, d, f, pl = Helfer(), Drehungen(), Flucht(), Planzaehler()
    # Gezaehlt wird, worueber die Grenzen gemessen sind: das Drehen in je
    # drei Bergungen und zwei Schlachten, das Helfen in fuenf und zwei.
    for seed in SEEDS:
        tm = bergen_szene(seed, 25.0, Alle(h, d) if seed in (11, 12, 13) else h)
        h.hilfen += sum(int(getattr(x, "zaehler", {}).get("hilfen", 0)) for x in tm.kaempfer.values())
        tm.verlassen()
    with pl:
        for seed in (31, 32, 33):
            tm = schlacht(seed, 40.0, Alle(*[b for b, wo in ((h, (31, 33)), (d, (31, 32)), (f, (31, 32, 33)),
                                                             (pl, (31, 32, 33))) if seed in wo]))
            if seed != 32:
                h.hilfen += sum(int(getattr(x, "zaehler", {}).get("hilfen", 0)) for x in tm.kaempfer.values())
            tm.verlassen()
    zahl, liegend = pl.zahl, list(pl.liegend.values())
    schnitt = zahl["knoten"] / max(1, zahl["plaene"])
    pruef("Im Gefecht mit vielen Liegenden braucht ein Plan im Mittel hoechstens 10 Zustaende",
          schnitt <= 10.0, "%.1f je Plan, %s, liegend %s" % (schnitt, zahl, liegend))
    pruef("... und keiner laeuft bis an die Grenze", zahl["hoechstens"] < K.GOAP["knoten"] / 4, str(zahl))
    pruef("... es lagen dabei wirklich viele", sum(liegend) >= 12, str(liegend))
    am_laengsten = max(h.warten.values() or [0.0])
    pruef("Wer bergen will und in Reichweite steht, faengt nach hoechstens einer Sekunde an",
          am_laengsten <= 1.0, "laengstens %.2f s, %d Faelle" % (am_laengsten, len(h.warten)))
    pruef("... keiner zieht oder hebt einen anderen als den, den er bergen will", h.falsch == 0, str(h.falsch))
    # Vorher 6 bis 12 (Granaten nicht gezaehlt: denen weicht er aus).
    pruef("... kaum einer hoert nach der Haelfte mit dem Aufhelfen auf (solange er steht und keiner Granate "
          "ausweicht, hoechstens einmal)", h.ab_halb <= 1, "%d %s" % (h.ab_halb, h.ab_warum))
    pruef("... und es wird wirklich aufgeholfen", h.hilfen >= 6, str(h.hilfen))
    pruef("Fast auf der Stelle dreht sich kaum einer einmal ganz um sich selbst (hoechstens zweimal in allen Szenen)",
          d.stand <= 2, "%d: %s" % (d.stand, d.wo))
    pruef("... und auch mit dem Laufen zusammen selten (hoechstens viermal, vorher 7 bis 8)", d.alle <= 4, str(d.alle))
    pruef("In drei grossen Gefechten flieht kein Bot", f.flieht == 0, str(f.flieht))
    pruef("... obwohl einige in Panik geraten (die Szene prueft also etwas)", f.panik > 0, str(f.panik))


class Marsch:
    """Misst einen Trupp ohne Gegner: wie oft einer seitwaerts gleitet
    (Blick mehr als 60 Grad neben der Laufrichtung), wie oft einer vor dem
    Anfuehrer geht, und wie oft der Trupp unterwegs sichert."""

    def __init__(self):
        self.tm = None
        self.trupp = None
        self.richtung = None
        self.laufen = self.gleiten = self.vorn = self.gesamt = self.halte = 0
        self._halt = False

    def schritt(self):
        tm = self.tm
        if int(tm.welt.zeit / DT) % 6:
            return
        t = self.trupp
        f = t.fuehrer
        if f is None or not f.lebt:
            return
        halt = t.halt_bis > tm.welt.zeit
        if halt and not self._halt:
            self.halte += 1
        self._halt = halt
        if f.tempo.length() > 20.0:
            r = f.tempo.normalize()
            self.richtung = r if self.richtung is None else (self.richtung * 0.8 + r * 0.2).normalize()
        for m in t.lebende():
            if m.tempo.length() > 20.0:
                self.laufen += 1
                w = abs((pygame.Vector2(1, 0).rotate(m.winkel).angle_to(m.tempo) + 180.0) % 360.0 - 180.0)
                self.gleiten += w > 60.0
            if m is not f and self.richtung is not None and f.tempo.length() > 20.0:
                self.gesamt += 1
                self.vorn += (m.pos - f.pos).dot(self.richtung) > 10.0


def marsch_szene(seed, groesse, sekunden, beob):
    """Ein Trupp allein auf der Karte, ohne Auftrag: er geht auf Streife."""
    tm = neu(seed)
    tx, ty, v = W.flaeche(tm, random.Random(seed), 20, 12)
    beob.trupp = tm.trupp_setzen(v(10, 6), 0, {"groesse": groesse, "team": 0, "fuehrer": "funk",
                                               "mischung": "gemischt"})
    beob.richtung = None
    beob._halt = False
    beobachtet(tm, sekunden, beob)
    return tm


def marsch():
    """Gemeldet (0.34.58): ohne Gegner "sliden sie komisch in bestimmten
    Richtungen ... alle zusammen, ohne irgendeine Koordination beim
    Laufen, laufen alle Single-File hintereinander. Die Front zu bilden
    machen sie auch, wenn keine Gegner da sind." Gemessen mit 0.34.57: mit
    sechs Mann 50 bis 94 Prozent der Laufzeit seitwaerts geglitten, mit
    zehn 47 bis 59, und mit zehn 37 bis 40 Prozent vor dem Anfuehrer.
    Jetzt 4 bis 7 und 1 bis 7."""
    print("\n-- Unterwegs ohne Gegner: im Keil hinter dem Anfuehrer, Blick in Laufrichtung, Sicherungshalte")
    for groesse, seeds in ((6, (1, 2, 3)), (10, (1, 2))):
        b = Marsch()
        for seed in seeds:
            marsch_szene(seed, groesse, 45.0, b).verlassen()
        pruef("%d Mann: seitwaerts gleiten hoechstens 12 Prozent der Laufzeit" % groesse,
              b.laufen > 200 and b.gleiten <= 0.12 * b.laufen, "%d von %d" % (b.gleiten, b.laufen))
        pruef("... vor dem Anfuehrer hoechstens 12 Prozent", b.gesamt > 200 and b.vorn <= 0.12 * b.gesamt,
              "%d von %d" % (b.vorn, b.gesamt))
        pruef("... und unterwegs sichert der Trupp (wenigstens einmal je Lauf)", b.halte >= len(seeds), str(b.halte))


def grosse_trupps():
    """Gemeldet (0.34.58): "bei groesseren Trupps funktioniert das
    Koordinieren ... irgendwie noch nicht so wirklich" - sie klebten an
    denselben Kisten. Gemessen mit 0.34.57 in genau dieser Szene: 28
    Prozent der Stellungen dichter als 22 px an einer anderen, die meisten
    aus dem Feuerschutz beim Bergen, an derselben Hauswand oder in einer
    Welle. Jetzt 6 bis 17 - die Laeufe streuen (PYTHONHASHSEED), darum die
    Grenze mit Abstand."""
    print("\n-- Grosse Trupps im Gefecht: keine zwei Stellungen auf einem Fleck")
    zahl = {"dicht": 0, "alle": 0}
    for seed in (1, 2):
        tm = neu(seed)
        a, b = W.stelle(tm, random.Random(seed), 480, "")
        rot = tm.trupp_setzen(a, 0, {"groesse": 10, "team": 0, "fuehrer": "funk", "mischung": "gemischt",
                                     "leben": 2.0})
        blau = tm.trupp_setzen(b, 0, {"groesse": 10, "team": 1, "fuehrer": "funk", "mischung": "gemischt",
                                      "leben": 2.0})
        tm.trupp_auftrag("angriff", b, 0, {"team": 0})
        tm.trupp_auftrag("angriff", a, 0, {"team": 1})

        def messen(tm=tm, trupps=(rot, blau)):
            if int(tm.welt.zeit / DT) % 30:
                return
            for t in trupps:
                if t.front is None:
                    continue
                orte = [(m, t.stellung(m)) for m in t.lebende()
                        if not getattr(m, "am_boden", False) and t.stellung(m) is not None]
                for m, p in orte:
                    zahl["alle"] += 1
                    if any(p.distance_to(q) < 22.0 for x, q in orte if x is not m):
                        zahl["dicht"] += 1

        laufen(tm, 30.0, messen)
        tm.verlassen()
    pruef("Zehn gegen zehn: hoechstens jede fuenfte Stellung dichter als 22 px an einer anderen (vorher 28 Prozent)",
          zahl["alle"] > 200 and zahl["dicht"] <= 0.20 * zahl["alle"], "%d von %d" % (zahl["dicht"], zahl["alle"]))


class ImFeuer:
    """Zaehlt, wie oft ein Bot in einer Brandflaeche steht (seit 0.34.70)."""

    def __init__(self):
        self.tm = None
        self.drin = self.gesamt = 0

    def schritt(self):
        tm = self.tm
        if int(tm.welt.zeit / DT) % 6:
            return
        for k in tm._bots():
            if not k.lebt or k.am_boden:
                continue
            self.gesamt += 1
            if any(b.lebt and b.ebene == k.ebene and b.brennt(k.pos, k.ebene) > 0.3
                   for b in tm.welt.feuer):
                self.drin += 1


def gefahren():
    """Gemeldet (0.34.63): "aeltere Sachen, die sie noch nicht erkennen,
    sollten sie jetzt erkennen ... z.B. Molotow". Mitten in einer Schlacht
    brennen immer wieder Flaechen; die Bots sollen darum herumgehen."""
    print("\n-- Bots meiden brennenden Boden")
    f = ImFeuer()
    for seed in (41, 42, 43):
        tm = neu(seed)
        tx, ty, v = W.flaeche(tm, random.Random(seed), 30, 16)
        for i in range(2):
            tm.trupp_setzen(v(24, 4 + i * 6), 0, {"groesse": 5, "team": 0, "fuehrer": "funk",
                                                 "mischung": "gemischt"})
            tm.trupp_setzen(v(4, 4 + i * 6), 0, {"groesse": 5, "team": 1, "fuehrer": "funk",
                                                "mischung": "gemischt"})
        zufall = random.Random(seed)

        def legen(tm=tm, zufall=zufall, v=v):
            if int(tm.welt.zeit / DT) % int(2.0 / DT) == 0:
                p = v(zufall.randint(8, 20), zufall.randint(2, 14))
                tm.welt.feuer.append(ENT.Brandflaeche(pygame.Vector2(p), 0))
            f.schritt()
        f.tm = tm
        laufen(tm, 20.0, legen)
        tm.verlassen()
    pruef("In drei Schlachten mit brennendem Boden steht kaum ein Bot im Feuer (unter 1,5 %; ohne Erkennung waren es 3,9 %)",
          f.gesamt > 200 and f.drin <= 0.015 * f.gesamt, "%d von %d" % (f.drin, f.gesamt))


def panzer_bot():
    """Gemeldet (0.34.63): "Mach mir mal das Bot Fahrzeuge steuern." Ein
    Bot am Steuer eines Panzers gegen einen Trupp: er faehrt, dreht den
    Turm und schiesst - in jeder Szene."""
    print("\n-- Ein Bot faehrt den Panzer und kaempft")
    from dustfront.fahrzeug import Panzergranate
    for seed in (51, 52, 53):
        tm = neu(seed)
        tx, ty, v = W.flaeche(tm, random.Random(seed), 30, 16)
        fahrer = tm.fahrer_setzen(v(26, 8), 0, {"team": 0, "fahrzeug": "panzer", "winkel": 180.0})
        pz = fahrer.fahrzeug
        tm.trupp_setzen(v(4, 6), 0, {"groesse": 5, "team": 1, "fuehrer": "funk",
                                     "mischung": "gemischt"})
        start = pygame.Vector2(pz.pos)
        zahl = {"schuss": 0, "weg": 0.0}

        def messen(tm=tm, pz=pz, zahl=zahl):
            zahl["schuss"] += sum(1 for g in tm.welt.neue if isinstance(g, Panzergranate))
            zahl["weg"] = max(zahl["weg"], pz.pos.distance_to(start))
        laufen(tm, 20.0, messen)
        tm.verlassen()
        pruef("Seed %d: der Bot faehrt den Panzer und schiesst mit der Kanone" % seed,
              zahl["schuss"] >= 2 and zahl["weg"] > 20.0,
              "%d Schuss, %.0f px" % (zahl["schuss"], zahl["weg"]))


def schreiter_bot():
    """Seit 0.34.163: ein Bot am Steuer des SCHREITERS (Mech) gegen einen
    Trupp - er laeuft (die Beine treten), dreht den Rumpf, schiesst mit dem
    Zwillings-MG und schickt Raketen, ohne sich selbst zu treffen."""
    print("\n-- Ein Bot steuert den SCHREITER und kaempft")
    from dustfront.entities import Geschoss, Rakete
    for seed in (51, 52, 53):
        tm = neu(seed)
        tx, ty, v = W.flaeche(tm, random.Random(seed), 30, 16)
        fahrer = tm.fahrer_setzen(v(26, 8), 0, {"team": 0, "fahrzeug": "schreiter", "winkel": 180.0})
        m = fahrer.fahrzeug
        tm.trupp_setzen(v(4, 6), 0, {"groesse": 5, "team": 1, "fuehrer": "funk",
                                     "mischung": "gemischt"})
        leben = m.leben
        zahl = {"mg": 0, "rakete": 0, "drehen": 0.0, "alt": m.aufbau}

        def messen(tm=tm, m=m, zahl=zahl):
            for g in tm.welt.neue:
                if isinstance(g, Rakete) and getattr(g, "waffe", "") == "mech_raketen":
                    zahl["rakete"] += 1
                elif isinstance(g, Geschoss) and getattr(g, "waffe", "") == "mech_mg":
                    zahl["mg"] += 1
            zahl["drehen"] += abs((m.aufbau - zahl["alt"] + 180.0) % 360.0 - 180.0)
            zahl["alt"] = m.aufbau
        laufen(tm, 20.0, messen)
        tm.verlassen()
        pruef("Seed %d: der Bot dreht den Rumpf, schiesst MG und Raketen" % seed,
              zahl["mg"] >= 10 and zahl["rakete"] >= 1 and zahl["drehen"] > 20.0,
              "%d MG, %d Raketen, %.0f Grad, %d Schritte, Leben %.0f -> %.0f" % (
                  zahl["mg"], zahl["rakete"], zahl["drehen"], m.schritte, leben, m.leben))


def mechs_bot():
    """Seit 0.34.169 (testweise): die weiteren Mechs mit Bot am Steuer gegen
    einen Trupp - jeder bedient seine Waffen (Schreiter.bot_waffen): der
    BRECHER beide Kanonen, der GLUTSTAMPFER Flamme oder Kanone, das BOLLWERK
    die Flak und hebt den Schild."""
    print("\n-- Bots steuern BRECHER, GLUTSTAMPFER und BOLLWERK")
    from dustfront.entities import Geschoss
    for art, seed in (("brecher", 54), ("glutstampfer", 55), ("bollwerk", 56)):
        tm = neu(seed)
        tx, ty, v = W.flaeche(tm, random.Random(seed), 30, 16)
        fahrer = tm.fahrer_setzen(v(26, 8), 0, {"team": 0, "fahrzeug": art, "winkel": 180.0})
        m = fahrer.fahrzeug
        tm.trupp_setzen(v(6, 6), 0, {"groesse": 5, "team": 1, "fuehrer": "funk",
                                     "mischung": "gemischt"})
        zahl = {"schuss": 0, "zweit": 0, "schild": 0.0, "brand": 0}

        def messen(tm=tm, m=m, zahl=zahl):
            for g in tm.welt.neue:
                if isinstance(g, Geschoss) and getattr(g, "traeger", None) is m:
                    zahl["schuss"] += 1
            if m.zweit:
                zahl["zweit"] += 1
            zahl["schild"] = max(zahl["schild"], getattr(m, "schild_stand", 0.0))
            zahl["brand"] = max(zahl["brand"], len(tm.welt.feuer))
        laufen(tm, 20.0, messen)
        tm.verlassen()
        if art == "glutstampfer":
            ok = zahl["brand"] >= 1 or zahl["schuss"] >= 1
        elif art == "bollwerk":
            ok = zahl["schuss"] >= 5 and zahl["schild"] >= 0.95
        else:
            ok = zahl["schuss"] >= 6
        pruef("%s: der Bot bedient die Waffen" % art.upper(), ok,
              "%d Granaten, RMB %d Bilder, Schild %.2f, Brand %d, %d Schritte" % (
                  zahl["schuss"], zahl["zweit"], zahl["schild"], zahl["brand"], m.schritte))


def durchs_loch():
    """Seit 0.34.170 (gewuenscht: "Bots sollen die Aenderungen ohne Probleme
    erkennen und in ihre Navigation einbeziehen"): eine lange Mauer trennt
    einen Bot von dem Gegner, den er kennt; dann sprengt C4 ein Loch genau
    zwischen ihnen. Der Weg fuehrt sofort hindurch (die Wege werden nicht neu
    gebaut, nur dort nachgefuehrt, wege.kacheln_geaendert) - und der Bot geht
    hindurch oder kaempft durch das Loch, statt aussen herum zu laufen."""
    print("\n-- Ein Loch in der Mauer: Weg und Bot nehmen es")
    from dustfront import zerstoerung as Z
    wege, kampf = [], []
    for seed in (81, 82, 83):
        tm = neu(seed)
        tx, ty, v = W.flaeche(tm, random.Random(seed), 20, 30)
        W.setzen(tm, tx, ty, [(10, y) for y in range(0, 30)], K.WAND)
        netz = tm.welt.wege
        bot = tm.bot_setzen(v(6, 15), 0, {"team": 0, "hirn": "goap", "waffe": "sturm"})
        feind = tm.puppe_setzen(v(15, 15), 0, {"team": 1})
        feind.unverwundbar = 1e9
        W.kennen([bot], [feind], tm)

        def schritte(netz=netz, bot=bot, feind=feind):
            _s, feld = netz.feld_zu(0, feind.pos)
            bx, by = netz.kachel(bot.pos)
            return feld[by * netz.breite[0] + bx]
        laufen(tm, 0.5)
        vorher = schritte()
        Z.explosion(tm.welt, v(10, 15) - pygame.Vector2(K.TILE * 0.5 + 3, 0), 0, "c4")
        nachher = schritte()
        wege.append((vorher, nachher))
        st = {"durch": False, "schiesst_durch": 0}

        def messen(tm=tm, bot=bot, st=st, v=v, feind=feind):
            if bot.pos.x > v(10, 15).x + K.TILE and abs(bot.pos.y - v(10, 15).y) < 4 * K.TILE:
                st["durch"] = True
            if bot.feuert and bot.hirn.sieht(feind) and abs(bot.pos.y - v(10, 15).y) < 8 * K.TILE:
                st["schiesst_durch"] += 1
        laufen(tm, 15.0, messen)
        tm.verlassen()
        kampf.append((st["durch"], st["schiesst_durch"]))
    pruef("Der Weg fuehrt sofort durch das Loch (vorher aussen herum)",
          all(n_ >= 0 and (v_ < 0 or n_ * 2 < v_) for v_, n_ in wege), str(wege))
    pruef("... und der Bot geht hindurch oder kaempft durch das Loch (jeder Seed)",
          all(d_ or f_ >= 10 for d_, f_ in kampf), str(kampf))


def sniper_finden():
    """Gemeldet (0.34.163): "Bots koennen nicht gut rausfinden, wo ein Sniper
    ist. Ich konnte sie die ganze Zeit snipen ... sie sollen die ungefaehre
    Richtung wissen, wo Kugeln herkommen, und dann Patrouillen dahin
    schicken." Je Seed: ein Trupp, gut 1 200 px weiter ein Scharfschuetze,
    den keiner sieht; er schiesst alle 1,6 s auf den naechsten. Seit 0.34.164
    peilen sie (Treffer, Vorbeipfeifen, der laute Knall) und suchen die Linie
    ab - vorher fanden ihn zwei von fuenf Seeds nie."""
    print("\n-- Scharfschuetze: der Trupp peilt und findet ihn")
    for seed in (61, 62, 63, 64):
        tm = neu(seed)
        tx, ty, v = W.flaeche(tm, random.Random(seed), 40, 12)
        sn = tm.puppe_setzen(v(2, 6), 0, {"team": 0, "waffe_figur": "scharf"}, name="SNIPER")
        sn.leben = sn.max_leben = 400.0
        sn.waffe = sn.waffen.index("scharf")
        tm.trupp_setzen(v(36, 6), 0, {"groesse": 5, "team": 1, "fuehrer": "funk",
                                      "mischung": "gemischt"})
        start = sn.pos.distance_to(v(36, 6))
        st = {"nah": 1e9, "gesehen": None, "n": 0}

        def messen(tm=tm, sn=sn, st=st):
            st["n"] += 1
            lebend = [k for k in tm._bots() if k.team == 1 and k.lebt and not k.am_boden]
            if not lebend:
                return
            st["nah"] = min(st["nah"], min(k.pos.distance_to(sn.pos) for k in lebend))
            if st["gesehen"] is None and any(k.hirn is not None and k.hirn.ziel is sn for k in lebend):
                st["gesehen"] = tm.welt.zeit
            feuer = st["n"] % int(1.6 / K.FIXED_DT) == 0
            z = min(lebend, key=lambda k: k.pos.distance_to(sn.pos))
            if feuer:
                sn.magazin["scharf"] = 5
            tm._anwenden(sn, {"will": [0, 0], "ziel": [z.pos.x, z.pos.y], "knoepfe": [],
                              "feuert": feuer})
        laufen(tm, 45.0, messen)
        tm.verlassen()
        pruef("Seed %d: aus %.0f px gefunden - einer sieht ihn (in 45 s) und kommt nah heran"
              % (seed, start), st["gesehen"] is not None and st["nah"] < K.BOTS["sicht"],
              "gesehen nach %s s, naechster %.0f px" % (
                  "nie" if st["gesehen"] is None else "%.1f" % st["gesehen"], st["nah"]))


def sniper_anlegen():
    """Gemeldet (0.34.168): "die Sniper von den Bots ... viel zu ungenau ...
    keiner der Shots hat auch nur ansatzweise getroffen." Seit 0.34.169
    legen sie an (Fokus, stehen, wer sich traut) und halten vor. Je Seed ein
    Bot mit dem Scharfschuetzengewehr gegen ein Ziel, das 870 px weit quer
    hin und her laeuft. Vorher (gemessen auf 12 Seeds): aus 550 px und mehr
    1 Treffer bei 47 Schuss, im Laufen ohne Fokus; jetzt (8 Seeds) 4 bei 19."""
    print("\n-- Scharfschuetze legt an und haelt vor")
    from dustfront.entities import Geschoss
    lang_s = lang_t = 0
    im_lauf = 0
    for seed in (71, 72, 73, 74, 75, 76, 77, 78):
        tm = neu(seed)
        tx, ty, v = W.flaeche(tm, random.Random(seed), 32, 12)
        bot = tm.bot_setzen(v(2, 6), 0, {"team": 0, "hirn": "goap", "waffe": "scharf"})
        feind = tm.puppe_setzen(v(29, 6), 0, {"team": 1, "leben": 10.0})
        feind.max_leben = feind.leben = 1e7
        W.kennen([bot], [feind], tm)
        st = {"n": 0, "alt": set(id(w) for w in tm.welt.wesen), "kugeln": []}

        def messen(tm=tm, bot=bot, feind=feind, st=st):
            nonlocal lang_s, lang_t, im_lauf
            st["n"] += 1
            r = 1 if (st["n"] * DT) % 6 < 3 else -1
            tm._anwenden(feind, {"will": [0, r], "ziel": [bot.pos.x, bot.pos.y], "knoepfe": [],
                                 "feuert": False})
            for w in tm.welt.neue + tm.welt.wesen:
                if isinstance(w, Geschoss) and w.von is bot and id(w) not in st["alt"]:
                    st["alt"].add(id(w))
                    weit = bot.pos.distance_to(feind.pos)
                    st["kugeln"].append([w, weit, None])
                    if weit >= 550:
                        lang_s += 1
                        if bot.will.length_squared() > 0.01:
                            im_lauf += 1
            for e in st["kugeln"]:
                if e[2] is None and not e[0].lebt:
                    e[2] = e[0].pos.distance_to(feind.pos) <= feind.radius + 6
                    if e[2] and e[1] >= 550:
                        lang_t += 1
            bot.magazin["scharf"] = 5
        laufen(tm, 25.0, messen)
        tm.verlassen()
    pruef("Aus 550 px und mehr: mindestens jeder sechste Schuss trifft ein laufendes Ziel",
          lang_s >= 8 and lang_t * 6 >= lang_s, "%d von %d" % (lang_t, lang_s))
    pruef("... und keiner davon im Laufen", im_lauf == 0, "%d im Laufen" % im_lauf)


def mg_niederhalten_weit():
    """Gemeldet (0.34.168): MG-Schuetzen gehen in Stellung, um auf einen
    Scharfschuetzen Feuerschutz zu geben, "machen es dann aber doch nicht -
    sie stehen einfach da". Gemessen: "niederhalten" fragte die Reichweite
    fuer gezielte Schuesse (330 px), der Schuetze stand 400 bis 1000 px weit -
    2 690 Bilder Stehen, kein Schuss. Je Seed der Trupp gegen einen
    Scharfschuetzen gut 1 100 px weit, der alle 1,6 s schiesst."""
    print("\n-- MG haelt auch auf Weite nieder")
    from collections import Counter
    zahl = Counter()
    for seed in (61, 62, 63, 64):
        tm = neu(seed)
        tx, ty, v = W.flaeche(tm, random.Random(seed), 40, 12)
        sn = tm.puppe_setzen(v(2, 6), 0, {"team": 0, "waffe_figur": "scharf"}, name="SNIPER")
        sn.leben = sn.max_leben = 1e6
        sn.waffe = sn.waffen.index("scharf")
        tm.trupp_setzen(v(36, 6), 0, {"groesse": 5, "team": 1, "fuehrer": "funk",
                                      "mischung": "gemischt"})
        st = {"n": 0}

        def messen(tm=tm, sn=sn, st=st):
            st["n"] += 1
            lebend = [k for k in tm._bots() if k.team == 1 and k.lebt and not k.am_boden]
            if not lebend:
                return
            feuer = st["n"] % int(1.6 / DT) == 0
            z = min(lebend, key=lambda k: k.pos.distance_to(sn.pos))
            if feuer:
                sn.magazin["scharf"] = 5
            tm._anwenden(sn, {"will": [0, 0], "ziel": [z.pos.x, z.pos.y], "knoepfe": [],
                              "feuert": feuer})
            for k in lebend:
                if k.waffe_name != "lmg" or k.hirn is None or k.hirn.gehirn is None:
                    continue
                a = k.hirn.gehirn.aktion
                if a is not None and a.name == "niederhalten":
                    zahl["feuert" if k.feuert else "still"] += 1
        laufen(tm, 40.0, messen)
        tm.verlassen()
    pruef("Der MG-Schuetze schiesst beim Niederhalten (mindestens ein Drittel der Zeit)",
          zahl["feuert"] >= 100 and zahl["feuert"] * 3 >= zahl["feuert"] + zahl["still"], str(dict(zahl)))


def spuren():
    """Gemeldet (0.34.80): "Bots vergessen Gegner sehr sehr schnell ... wenn
    die Bots entscheiden, dass der Gegner weg ist, sollten sie wenigstens
    erst vorsichtig seine letzten Spots pruefen." Ein Bot weiss, wo ein
    Gegner stand, sieht ihn aber nicht mehr - er soll dort nachsehen,
    langsam, statt ihn zu vergessen."""
    print("\n-- Spuren: wo ein Gegner verschwand, sieht er vorsichtig nach")
    geprueft, gesehen_dort, langsam = [], [], []

    def szene(seed, mut):
        tm = neu(seed)
        tx, ty, v = W.flaeche(tm, random.Random(seed), 24, 11)
        bot = tm.bot_setzen(v(3, 5), 0, {"team": 0, "hirn": "goap", "waffe": "sturm"})
        bot.hirn.merkmale["mut"] = mut
        feind = tm.puppe_setzen(v(14, 5), 0, {"team": 1, "leben": 10.0})
        feind.unverwundbar = 1e9
        stelle = pygame.Vector2(feind.pos)
        W.kennen([bot], [feind], tm)
        # Er ist weg: weit hinaus, wo ihn keiner mehr sieht.
        feind.pos.update(stelle + pygame.Vector2(0, 3000))
        feind.vorher.update(feind.pos)
        st = {"spur": False, "nah": 9999.0, "weg": 0.0, "zeit": 0.0, "fertig": None,
              "alt": pygame.Vector2(bot.pos)}

        def messen(tm=tm, bot=bot, st=st, stelle=stelle):
            h = bot.hirn
            if h.spuren and h.ziel is None:
                st["spur"] = True
                st["weg"] += bot.pos.distance_to(st["alt"])
                st["zeit"] += DT
            st["alt"] = pygame.Vector2(bot.pos)
            if (bot.pos.distance_to(stelle) <= K.BOTS["spur_blick"]
                    and tm.welt.sicht_frei(bot.pos, stelle, 0)):
                st["nah"] = min(st["nah"], bot.pos.distance_to(stelle))
            if st["spur"] and not h.spuren and st["fertig"] is None:
                st["fertig"] = tm.welt.zeit
        laufen(tm, 25.0, messen)
        tm.verlassen()
        return st

    for seed in (61, 62, 63):
        st = szene(seed, 0.3)
        mutig = szene(seed, 0.95)
        geprueft.append(st["spur"] and st["fertig"] is not None)
        gesehen_dort.append(st["nah"] <= K.BOTS["spur_blick"])
        langsam.append((st["weg"] / max(1e-6, st["zeit"]), mutig["weg"] / max(1e-6, mutig["zeit"])))
    pruef("Er vergisst ihn nicht einfach: es bleibt eine Spur, und er prueft sie (3 von 3)",
          all(geprueft), str(geprueft))
    pruef("... geprueft heisst: er hat die Stelle selbst gesehen", all(gesehen_dort), str(gesehen_dort))
    pruef("... der Vorsichtige (Mut 0,3) geht dabei langsamer als ein Draufgaenger (Mut 0,95)",
          all(0.0 < a_ < 0.85 * b_ for a_, b_ in langsam),
          str([(round(a_), round(b_)) for a_, b_ in langsam]))


def feuer_umweg():
    """Gemeldet (0.34.80): "Bots laufen noch oefters in Molotovs rein, also
    kurz und dann wieder rueckwaerts raus." Ein Bot will auf die andere
    Seite einer Brandflaeche - er soll aussen herum gehen."""
    print("\n-- Feuer auf dem Weg: aussen herum statt hinein und zurueck")
    drin, an, rein = [], [], []
    for seed in (71, 72, 73):
        tm = neu(seed)
        tx, ty, v = W.flaeche(tm, random.Random(seed), 24, 11)
        # Ein Gang, 5 Kacheln hoch; das Feuer liegt nicht in der Mitte, nur
        # oben bleibt ein Durchgang - wer erst davor merkt, dass es brennt,
        # dreht zur falschen Seite und laeuft hinein.
        W.setzen(tm, tx, ty, [(x, 2) for x in range(6, 17)] + [(x, 8) for x in range(6, 17)], K.WAND)
        bot = tm.bot_setzen(v(3, 5), 0, {"team": 0, "hirn": "goap", "waffe": "sturm"})
        ziel = pygame.Vector2(v(20, 5))
        feuer = ENT.Brandflaeche(pygame.Vector2(v(11, 5)) + pygame.Vector2(0, 14), 0, dauer=1e9)
        tm.welt.feuer.append(feuer)
        st = {"drin": 0, "an": False, "rein": 0, "war": False}

        def messen(tm=tm, bot=bot, st=st, ziel=ziel, feuer=feuer):
            bot.hirn.verdacht = (ziel, 0, tm.welt.zeit + 30.0)
            ist = feuer.brennt(bot.pos, 0) > 0.3
            if ist:
                st["drin"] += 1
            if ist and not st["war"]:
                st["rein"] += 1
            st["war"] = ist
            if bot.pos.distance_to(ziel) < 48.0:
                st["an"] = True
        laufen(tm, 20.0, messen)
        drin.append(st["drin"] * DT)
        an.append(st["an"])
        rein.append(st["rein"])
        tm.verlassen()
    pruef("Er kommt auf der anderen Seite an (3 von 3)", all(an), str(an))
    pruef("... ohne in das Feuer zu laufen (hoechstens 0,2 s darin, nie zweimal hinein)",
          all(t <= 0.2 for t in drin) and all(r <= 1 for r in rein),
          "%s s, %s mal" % ([round(t, 2) for t in drin], rein))


def fahrzeug_bots():
    """Gemeldet (0.34.84) nach einer grossen Fahrzeugschlacht: Bots kommen
    nicht in den Panzerwagen (stehen vorn oder hinten dran), fahren lange
    Strecken rueckwaerts, die Panzerkanone feuert kaum, das Bug-MG wird
    nicht ausgerichtet - und neu: ein Fahrzeug soll Liegende decken."""
    print("\n-- Bots im Fahrzeug: einsteigen, wenden, Kanone, Bug-MG, Liegende decken")
    drin, rueck, ausgerichtet, mg, schuss, gedeckt = [], [], [], [], [], []
    for seed in (81, 82, 83):
        # 1. Einsteigen: er steht vor dem Panzerwagen.
        tm = neu(seed)
        tx, ty, v = W.flaeche(tm, random.Random(seed), 24, 12)
        pw = tm.fahrzeug_setzen("panzerwagen", v(12, 6), 0, {"winkel": 0})
        k = tm.fahrer_setzen(v(12, 6) + pygame.Vector2(K.PANZERWAGEN["vorn"] + 14, 0), 0,
                             {"team": 0}, mit_fahrzeug=False)
        laufen(tm, 8.0)
        drin.append(k.fahrzeug is pw)
        tm.verlassen()
        # 2. Wenden: ein Gegner weit hinter dem Panzerwagen.
        tm = neu(seed)
        # Platz zum Wenden: 14 Kacheln hoch (ein Panzerwagen wendet weit).
        tx, ty, v = W.flaeche(tm, random.Random(seed), 28, 14)
        f = tm.fahrer_setzen(v(23, 7), 0, {"team": 0, "fahrzeug": "panzerwagen", "winkel": 0})
        pw = f.fahrzeug
        g = tm.puppe_setzen(v(2, 7), 0, {"team": 1, "leben": 10.0})
        g.unverwundbar = 1e9
        W.kennen([f], [g], tm)
        st = {"rueck": 0.0, "zeit": 0.0}

        def zaehlen(pw=pw, st=st):
            st["zeit"] += DT
            if pw.fahrt < -5.0:
                st["rueck"] += DT
        laufen(tm, 10.0, zaehlen)
        rueck.append(st["rueck"] / st["zeit"])
        tm.verlassen()
        # 3. Panzer haelt: Wanne zum Gegner, Bug-MG; Kanone auf Deckung.
        tm = neu(seed)
        tx, ty, v = W.flaeche(tm, random.Random(seed), 20, 14)
        f = tm.fahrer_setzen(v(10, 10), 0, {"team": 0, "fahrzeug": "panzer", "winkel": 0})
        pz = f.fahrzeug
        g = tm.puppe_setzen(v(10, 3), 0, {"team": 1, "leben": 10.0})
        g.leben = g.max_leben = 1e6          # haelt alles aus, zaehlt aber mit
        W.kennen([f], [g], tm)
        st = {"mg": False, "schuss": 0}

        def mg_messen(tm=tm, pz=pz, st=st):
            st["mg"] = st["mg"] or pz.zweit
            st["schuss"] += sum(1 for x in tm.welt.neue if type(x).__name__ == "Panzergranate")
        laufen(tm, 8.0, mg_messen)
        hin = g.pos - pz.pos
        soll = math.degrees(math.atan2(hin.y, hin.x))
        ausgerichtet.append(abs((soll - pz.winkel + 180.0) % 360.0 - 180.0) <= 12.0)
        mg.append(st["mg"])
        schuss.append((st["schuss"], g.max_leben - g.leben))
        tm.verlassen()
        # 4. Ein Kamerad liegt zwischen Panzer und Gegner: der Panzer deckt ihn.
        tm = neu(seed)
        tx, ty, v = W.flaeche(tm, random.Random(seed), 24, 12)
        # Freie Bahn (die Flaeche kann Mauern enthalten - dann faehrt er
        # bewusst nicht hin, siehe bots._schutz_ort).
        W.setzen(tm, tx, ty, [(x_, y_) for x_ in range(24) for y_ in range(12)], K.BODEN)
        f = tm.fahrer_setzen(v(20, 6), 0, {"team": 0, "fahrzeug": "panzer", "winkel": 180})
        pz = f.fahrzeug
        x = tm.bot_setzen(v(12, 6), 0, {"team": 0, "hirn": "goap"})
        g = tm.puppe_setzen(v(3, 6), 0, {"team": 1, "leben": 10.0})
        g.unverwundbar = 1e9
        laufen(tm, 0.5)
        tm.toeten(x)
        W.kennen([f], [g], tm)
        laufen(tm, 12.0)
        # Gedeckt: der Wagen steht zwischen ihm und dem Gegner, nah bei ihm.
        hin = g.pos - x.pos
        vor = (pz.pos - x.pos).dot(hin.normalize())
        quer = abs((pz.pos - x.pos).cross(hin.normalize()))
        gedeckt.append(x.am_boden and 20.0 < vor < 140.0 and quer < 45.0)
        tm.verlassen()
    pruef("Er steigt in den Panzerwagen, auch wenn er vorn davor steht (3 von 3)",
          all(drin), str(drin))
    pruef("... faehrt zu einem Gegner hinter sich kaum rueckwaerts, er wendet (unter 15 Prozent der Zeit)",
          all(r_ < 0.15 for r_ in rueck), str([round(r_, 2) for r_ in rueck]))
    pruef("Der Panzer, der haelt, dreht die Wanne zum Gegner (Bug-MG) und schiesst damit",
          all(ausgerichtet) and all(mg), "%s %s" % (ausgerichtet, mg))
    pruef("... und die Kanone feuert in 8 s wenigstens zweimal - und trifft",
          all(n_ >= 2 and s_ > 0 for n_, s_ in schuss), str([(n_, round(s_)) for n_, s_ in schuss]))
    pruef("Ein Kamerad liegt: der Panzer faehrt zwischen ihn und den Gegner (3 von 3)",
          all(gedeckt), str(gedeckt))


def vorstoss():
    """SCHLACHT (seit 0.34.95, gewuenscht): Bots - zu Fuss und im Fahrzeug -,
    die niemanden sehen, suchen nicht die ganze Karte ab, sondern ziehen
    von ihrer Basis zur Mitte (und von dort zur Basis der anderen). Im
    Testmodus mit BOTS: VORSTOSS WIE IN SCHLACHT."""
    print("\n-- Vorstoss wie in SCHLACHT: von der Basis zur Mitte, zu Fuss und im Fahrzeug")
    zu_fuss, gefahren_, richtung = [], [], []
    for seed in (91, 92, 93):
        tm = neu(seed)
        tm.vorstoss_an = True
        basis, _rechts, mitte = tm._schlacht_punkte()
        leute = [tm.bot_setzen(basis + pygame.Vector2(0, 30 * i), 0, {"team": 0, "hirn": "goap"})
                 for i in range(3)]
        # Wie im Spiel seit 0.34.96: das Fahrzeug steht dort an der Basis,
        # von wo ein Fahrweg zur Mitte fuehrt (Gefecht._fahrzeug_platz_bei) -
        # die linke Basis auf STAUBTAL liegt in einem Hof mit engen Toren.
        platz = tm._fahrzeug_platz_bei("panzerwagen", basis, K.SCHLACHT["fahrzeug_umkreis"])
        f = tm.fahrer_setzen(platz[0] if platz else basis + pygame.Vector2(120, 0), 0,
                             {"team": 0, "fahrzeug": "panzerwagen", "winkel": 0})
        pw = f.fahrzeug
        vorher = [k.pos.distance_to(mitte) for k in leute]
        pw_vorher = pw.pos.distance_to(mitte)
        # Am naechsten an der Mitte (seit 0.34.140): wer sie erreicht, zieht
        # weiter zur Basis der anderen - gemessen am Ende war ein Panzerwagen,
        # der schneller durchkam, wieder "weiter weg" (814 statt 4170 px).
        naechst = {"pw": pw_vorher}

        def messen(pw=pw, mitte=mitte, naechst=naechst):
            naechst["pw"] = min(naechst["pw"], pw.pos.distance_to(mitte))
        laufen(tm, 40.0, messen)
        zu_fuss.append(sum(v_ - k.pos.distance_to(mitte) for v_, k in zip(vorher, leute)) / len(leute))
        gefahren_.append(pw_vorher - naechst["pw"])
        # Niemand zieht in die Gegenrichtung oder streift woandershin.
        richtung.append(all(k.pos.distance_to(mitte) < v_ for v_, k in zip(vorher, leute)))
        tm.verlassen()
    pruef("Zu Fuss: in 40 s im Mittel wenigstens 800 px naeher an der Mitte",
          all(z_ >= 800.0 for z_ in zu_fuss), str([round(z_) for z_ in zu_fuss]))
    pruef("... und jeder einzelne naeher als vorher (3 von 3)", all(richtung), str(richtung))
    pruef("Im Panzerwagen: in 40 s wenigstens 1500 px naeher an der Mitte (am naechsten)",
          all(g_ >= 1500.0 for g_ in gefahren_), str([round(g_) for g_ in gefahren_]))


def fallschirmjaeger():
    """Gewuenscht (0.34.100): Fallschirmjaeger tun vor dem Landen nichts, sehen
    aber schon; die Gegner sehen sie kommen, schiessen aber nicht, bevor sie
    gelandet sind, und gehen erst einmal in Stellung. Nach der Landung wird
    gekaempft wie immer."""
    print("\n-- Fallschirmjaeger: in der Luft kein Ziel, die Gegner gehen in Stellung")
    for seed in (61, 62, 63):
        tm = neu(seed)
        tx, ty, v = W.flaeche(tm, random.Random(seed), 30, 16)
        rote = [tm.bot_setzen(v(4 + 2 * i, 8), 0, {"team": 0, "hirn": "goap" if i % 2 else "klassisch"})
                for i in range(4)]
        tm.nachschub_setzen("fallschirmjaeger", v(17, 8), {"team": 1})
        blaue = [k for k in tm.kaempfer.values() if getattr(k, "verstaerkung", False)]
        zahl = {"ziel_luft": 0, "feuer_luft": 0, "schuss_springer": 0}
        schuesse = Schuesse(tm, blaue)

        def messen(tm=tm, zahl=zahl, schuesse=schuesse):
            schuesse.schritt()
            luft = [k for k in blaue if k.schirm_hoehe > 0]
            if not luft:
                return
            for k in rote:
                if k.lebt and k.hirn.ziel in luft:
                    zahl["ziel_luft"] += 1
            zahl["schuss_springer"] = len(schuesse.liste)
        laufen(tm, 6.0, messen)
        reagiert = sum(1 for k in rote if getattr(k.hirn, "springer_gesehen", None) is not None)
        pruef("Seed %d: niemand nimmt einen Springer in der Luft ins Ziel, kein Springer schiesst" % seed,
              zahl["ziel_luft"] == 0 and zahl["schuss_springer"] == 0,
              "%d / %d" % (zahl["ziel_luft"], zahl["schuss_springer"]))
        pruef("Seed %d: die Gegner haben sie kommen sehen" % seed, reagiert >= 2,
              "%d von %d" % (reagiert, len(rote)))
        laufen(tm, 8.0)
        gelandet = all(k.schirm_hoehe == 0.0 for k in blaue)
        im_kampf = any(k.lebt and k.hirn.ziel in blaue for k in rote) or any(
            not k.lebt or k.am_boden for k in blaue + rote)
        tm.verlassen()
        pruef("Seed %d: gelandet, und dann wird gekaempft" % seed, gelandet and im_kampf)


def truppenkapsel():
    """Gewuenscht (0.34.186): die Truppenkapsel ersetzt die Fallschirmjaeger.
    Vier Bots sitzen darin, bis die Rampen liegen - so lange ist keiner ein
    Ziel, und keiner schiesst (auch nicht auf der Rampe). Die Gegner sehen
    sie aber und gehen in Stellung. Dann laufen sie ueber ihre Rampen
    hinaus, und es wird gekaempft wie immer."""
    from dustfront import truppenkapsel as TKM
    print("\n-- Truppenkapsel: wer darin sitzt, ist kein Ziel; ueber die Rampen hinaus, dann Kampf")
    for seed in (61, 62, 63):
        tm = neu(seed)
        tx, ty, v = W.flaeche(tm, random.Random(seed), 30, 16)
        rote = [tm.bot_setzen(v(4 + 2 * i, 8), 0, {"team": 0, "hirn": "goap" if i % 2 else "klassisch"})
                for i in range(4)]
        tm.nachschub_setzen("truppenkapsel", v(19, 8), {"team": 1})
        blaue = []
        for _ in range(int(6.0 / DT)):
            tm.schritt(DT)
            blaue = [k for k in tm.kaempfer.values() if getattr(k, "truppenkapsel", False)]
            if blaue:
                break
        ort = pygame.Vector2(blaue[0].tk_ort) if blaue else pygame.Vector2(v(19, 8))
        zahl = {"ziel_drin": 0, "schuss_drin": 0}
        raus = {}                 # Bot -> (Stelle, Luke), wo er fertig war
        tueren = {id(k): k.__dict__.get("tk_tuer") for k in blaue}
        schuesse = Schuesse(tm, blaue)

        def messen(tm=tm, zahl=zahl, schuesse=schuesse, blaue=blaue, raus=raus, tueren=tueren):
            n0 = len(schuesse.liste)
            schuesse.schritt()
            drin = [k for k in blaue if "tk_ort" in k.__dict__]
            for _t, von, _p, _r in schuesse.liste[n0:]:
                if von in drin:
                    zahl["schuss_drin"] += 1
            sitzen = [k for k in drin if k.kapsel_steckt > 0.0]
            for k in rote:
                if k.lebt and k.hirn.ziel in sitzen:
                    zahl["ziel_drin"] += 1
            for k in blaue:
                if id(k) not in raus and "tk_ort" not in k.__dict__ and k.lebt:
                    raus[id(k)] = (pygame.Vector2(k.pos), tueren[id(k)])
        laufen(tm, TKM.offen_zeit() + 4.0, messen)
        reagiert = sum(1 for k in rote if getattr(k.hirn, "springer_gesehen", None) is not None)
        pruef("Seed %d: alle Bots in der Kapsel; keiner ist Ziel, solange er sitzt, keiner schiesst vor dem Rampenende"
              % seed, len(blaue) == K.TRUPPENKAPSEL["anzahl"] and zahl["ziel_drin"] == 0 and zahl["schuss_drin"] == 0,
              "%d Bots, %d / %d" % (len(blaue), zahl["ziel_drin"], zahl["schuss_drin"]))
        pruef("Seed %d: die Gegner haben sie gesehen (und gehen in Stellung)" % seed, reagiert >= 2,
              "%d von %d" % (reagiert, len(rote)))
        # Jeder ist ueber seine eigene Rampe hinaus: am Ende draussen, in Richtung seiner Luke.
        ueber = [p_.distance_to(ort) >= TKM.rampe_ende() - 2.0
                 and TKM.tuer_richtung(t_).dot((p_ - ort).normalize()) > 0.9
                 for p_, t_ in raus.values()]
        pruef("Seed %d: alle laufen ueber ihre eigene Rampe hinaus" % seed,
              len(raus) == len(blaue) and blaue and all(ueber),
              str([(round(p_.distance_to(ort)), t_) for p_, t_ in raus.values()]))
        laufen(tm, 10.0)
        im_kampf = any(k.lebt and k.hirn.ziel in blaue for k in rote) or any(
            k.lebt and k.hirn.ziel in rote for k in blaue) or any(
            not k.lebt or k.am_boden for k in blaue + rote)
        tm.verlassen()
        pruef("Seed %d: draussen wird gekaempft" % seed, im_kampf)


def napalm():
    """Gewuenscht (0.34.101): ein Napalm-Angriff setzt eine Bahn unregelmaessig
    in Brand. Bots meiden die Feuer und laufen hinaus; wer darin steht,
    bleibt nicht stehen. Und die Bahn brennt nie ganz: es gibt Durchgaenge."""
    print("\n-- Napalm-Angriff: Bots laufen aus dem Feuer, die Bahn hat Luecken")
    from dustfront.schlacht import bomben_planen
    for seed in (71, 72, 73):
        tm = neu(seed)
        tx, ty, v = W.flaeche(tm, random.Random(seed), 30, 16)
        leute = [tm.bot_setzen(v(8 + 3 * i, 8), 0, {"team": i % 2, "hirn": "goap" if i % 2 else "klassisch"})
                 for i in range(5)]
        for k in leute:
            k.unverwundbar = 999.0       # nur das Laufen zaehlt, nicht wer stirbt
        la = tm.nachschub_setzen("napalm", v(2, 8), {"team": 0, "winkel": 0.0})
        zeit = {"im_feuer": 0.0, "vorher": 0.0}

        def messen(tm=tm, zeit=zeit, leute=leute):
            for k in leute:
                if k.lebt and any(f.brennt(k.pos, k.ebene) > 0.2 for f in tm.welt.feuer):
                    zeit["im_feuer"] += DT
        laufen(tm, la.dauer + 6.0, messen)
        feuer = len([f for f in tm.welt.feuer if f.lebt])
        tm.verlassen()
        pruef("Seed %d: es brennt (%d Feuer), und kein Bot bleibt im Feuer stehen" % (seed, feuer),
              feuer >= 5 and zeit["im_feuer"] / len(leute) < 2.5,
              "%.1f s je Bot im Feuer" % (zeit["im_feuer"] / len(leute)))
    # Die Bahn: nie ganz in Brand, an vielen Stellen ein Durchgang.
    for n_ in range(20):
        start = pygame.Vector2(1000 + 37 * n_, 900 + 53 * n_)
        ende = start + pygame.Vector2(3200, 0).rotate(n_ * 17)
        plan = bomben_planen(start, ende)
        vorn = (ende - start).normalize()
        quer = pygame.Vector2(-vorn.y, vorn.x)
        frei = sum(1 for i in range(0, 3200, 20)
                   if not any((start + vorn * i + quer * j).distance_to(p) < r
                              for j in range(-110, 111, 10) for _t, p, r, _d in plan))
        if frei < 20:
            break
    pruef("20 Bahnen: jede hat viele Durchgaenge (wenigstens 20 freie Querschnitte)",
          frei >= 20, "zuletzt %d" % frei)


def front():
    """Gewuenscht (0.34.131): in SCHLACHT laufen die Bots nicht alle in die
    Mitte, sondern in kleinen Gruppen (auch mal einer oder zwei) auf
    verschiedenen Wegen zu verschiedenen Punkten, in Formation - eine Front,
    kein grosser Ball. FLUSSTAL mit Front, je Seite zehn Bots am Hauptlager."""
    print("\n-- Front auf FLUSSTAL: Gruppen, verschiedene Ziele, Formation, kein Knaeuel")
    ziele_n, spreizung, formation, gruppen_ok = [], [], [], []
    for seed in (41, 42, 43):
        von_vorn(seed)
        tm = TM.Testmodus(app, karte="flusstal")
        tm._bot_rnd.seed(seed)
        ENT.RND.seed(seed)
        tm.rnd.seed(seed)
        tm.wiedereinstieg = False
        tm.front_test = True
        tm.front_anlegen()
        tm._front_rnd.seed(seed)
        for team in (0, 1):
            basis = tm.hauptbasis(team).pos
            for i in range(10):
                tm.bot_setzen(basis + pygame.Vector2(30 * (i % 5) - 60, 30 * (i // 5) - 15), 0,
                              {"team": team, "hirn": "goap" if i % 2 else "klassisch"})
        abstand = []

        def messen(tm=tm, abstand=abstand):
            if int(tm.welt.zeit / DT) % 120:
                return
            for g in tm._gruppen:
                leute = g.lebende()
                if len(leute) >= 2 and not g.am_ziel and tm.welt.zeit >= g.sammeln_bis:
                    abstand.extend(m.pos.distance_to(leute[0].pos) for m in leute[1:])
        laufen(tm, 50.0, messen)
        rot = [g for g in tm._gruppen if g.team == 0 and g.lebende()]
        ziele_n.append(len({g.ziel for g in rot}))
        gruppen_ok.append(bool(rot) and all(1 <= len(g.mitglieder) <= 4 for g in tm._gruppen))
        orte = [k.pos for k in tm.kaempfer.values() if k.team == 0 and k.lebt]
        mitte = sum(orte, pygame.Vector2(0, 0)) / max(1, len(orte))
        spreizung.append(max(q.distance_to(mitte) for q in orte) if orte else 0.0)
        formation.append(sum(abstand) / max(1, len(abstand)))
        tm.verlassen()
    pruef("Gruppen von 1 bis 4 Bots (je Seite mehrere)", all(gruppen_ok), str(gruppen_ok))
    pruef("ROT zieht zu wenigstens zwei verschiedenen Punkten (3 von 3 Seeds)",
          all(n_ >= 2 for n_ in ziele_n), str(ziele_n))
    pruef("... und steht nicht als ein Knaeuel: die Bots sind ueber 900 px verteilt",
          all(s_ > 900.0 for s_ in spreizung), str([round(s_) for s_ in spreizung]))
    pruef("Unterwegs bleibt eine Gruppe beisammen (im Mittel unter 220 px zum Anfuehrer)",
          all(0.0 < f_ < 220.0 for f_ in formation), str([round(f_) for f_ in formation]))


def verteilung():
    """Gewuenscht (0.34.133): in SCHLACHT rennen nicht alle Bots zum selben
    Kampf, sondern haben eigene Ziele und stossen an verschiedenen Stellen
    vor. STAUBTAL - OFFEN ohne Front, 14 je Seite, 2 Minuten: wie viele einer
    Seite (ausser an der Basis) stehen im groessten Knaeuel (500 px)? Vor
    0.34.133 gemessen im Mittel 0,68-0,75, in der Spitze 0,95.

    Seit 0.34.207 vier Seeds und deren Mittel: ueber 16 Seeds gemessen liegt
    ein Seed bei 0,47 im Mittel, streut aber um 0,08 - mit "jeder von zwei
    Seeds hoechstens 0,58" fiel schon 0.34.205 bei 1 von 16 Seeds durch, und
    jede Aenderung am Zufall der Bots machte die Pruefung rot oder gruen. Das
    Mittel aus vier streut um 0,04; 0,55 faengt einen Rueckfall auf 0,68
    sicher und schlaegt ohne einen kaum je falsch an."""
    print("\n-- SCHLACHT ohne Front: kein grosses Knaeuel, Kaempfe an mehreren Stellen")
    from dustfront.mehrspieler import Gefecht
    from dustfront import netz, regeln
    mittel, orte = [], []
    for seed in (1, 2, 3, 4):
        von_vorn(seed)
        ENT.RND.seed(seed)
        w = Gefecht(app, "WIRT", gastgeber=netz.Gastgeber(47450 + seed), modus="schlacht", seed=seed,
                    karte="staubtal_offen")
        w._regeln_setzen(dict(regeln.vorgabe(), modus="schlacht", karte="staubtal_offen", schlacht_seite=14))
        w._einstiegszonen_waehlen()
        w._fahrzeuge_neu_aufstellen()
        w._bots_fuehren(0.0, sofort=True)
        w.ich.lebt = False
        w.ich.wieder_in = 1e9
        anteile, n_orte = [], []

        def messen(w=w, anteile=anteile, n_orte=n_orte):
            if w.welt.zeit < 50.0 or int(w.welt.zeit / DT) % int(5.0 / DT):
                return
            for team in (0, 1):
                basis = w.schlacht_basis(team)
                leute = [k.pos for k in w.kaempfer.values() if k.team == team and k.lebt and k.ist_bot
                         and k.pos.distance_to(basis) > 1000]
                if len(leute) < 4:
                    continue
                anteile.append(max(sum(1 for q in leute if q.distance_to(p) < 500) for p in leute) / len(leute))
                rest, n = list(leute), 0
                while rest:
                    p = rest[0]
                    rest = [q for q in rest if q.distance_to(p) >= 500]
                    n += 1
                n_orte.append(n)
        laufen(w, 120.0, messen)
        mittel.append(sum(anteile) / max(1, len(anteile)))
        orte.append(sum(n_orte) / max(1, len(n_orte)))
        w.verlassen()
    pruef("Im groessten Knaeuel steht im Mittel hoechstens gut die Haelfte einer Seite (4 Seeds, Mittel <= 0,55)",
          sum(mittel) / len(mittel) <= 0.55,
          "%.2f aus %s" % (sum(mittel) / len(mittel), [round(m_, 2) for m_ in mittel]))
    pruef("... und gekaempft wird an mehreren Stellen (im Mittel wenigstens 4 Orte)",
          all(o_ >= 4.0 for o_ in orte), str([round(o_, 1) for o_ in orte]))


def ausweichen():
    """Gewuenscht (0.34.139): Bots fahren nirgendwo gegen - nicht gegen leere
    Wagen, Wracks oder die eigenen Leute. Je Seed ein Bot im Buggy oder
    Panzerwagen, der quer ueber eine freie Flaeche faehrt; auf seinem Weg
    stehen ein leerer Panzer, ein leerer Panzerwagen (leicht versetzt, damit
    die Gasse nicht immer gleich ist) und ein eigener Mann. Vor 0.34.139
    gemessen: der Buggy schob 2 Sekunden am Panzer entlang, der Panzerwagen
    kam nie an."""
    print("\n-- Bots am Steuer weichen leeren Wagen und eigenen Leuten aus")
    werte = []
    for seed in SEEDS:
        tm = neu(seed)
        rnd = random.Random(seed)
        tx, ty, v = W.flaeche(tm, rnd, 60, 16)
        art = ("buggy", "panzerwagen")[seed % 2]
        f = tm.fahrer_setzen(v(3, 8), 0, {"team": 0, "fahrzeug": art}, mit_fahrzeug=True)
        b = f.fahrzeug
        b.winkel = 0.0
        hin = [tm.fahrzeug_setzen("panzer", v(18, 8 + rnd.choice((-1, 0, 1))), 0,
                                  {"winkel": rnd.choice((0, 45, 90))}),
               tm.fahrzeug_setzen("panzerwagen", v(34, 8 + rnd.choice((-1, 0, 1))), 0,
                                  {"winkel": rnd.choice((0, 90, 135))})]
        mann = tm.puppe_setzen(v(47, 8 + rnd.choice((-1, 0, 1))), 0, {"team": 0}, name="KAMERAD")
        ziel = v(56, 8)
        st = {"stoss": 0, "an": None}

        def messen(tm=tm, b=b, f=f, hin=hin, mann=mann, ziel=ziel, st=st):
            f.hirn.streif_ort = (ziel, 0)
            f.hirn.ziel = None
            if any(h.beruehrt(c, b.radius + 1.0) for h in hin for c in b.kreise()) \
                    or any(c.distance_to(mann.pos) < b.radius + mann.radius for c in b.kreise()):
                st["stoss"] += 1
            if st["an"] is None and b.pos.distance_to(ziel) < 90:
                st["an"] = tm.welt.zeit
        laufen(tm, 30.0, messen)
        werte.append((art, st["stoss"], st["an"]))
        tm.verlassen()
    print("   ", [(a, s, None if t is None else round(t, 1)) for a, s, t in werte])
    pruef("Kein Bot beruehrt einen leeren Wagen oder den eigenen Mann (%d Seeds)" % len(SEEDS),
          all(s == 0 for _, s, _t in werte), str([s for _, s, _t in werte]))
    pruef("... und alle kommen an ihrem Ziel an", all(t is not None for _, _s, t in werte),
          str([t for _, _s, t in werte]))


def kolonne():
    """Gemeldet (0.34.140, mit Bild): fuenf Bot-Wagen verkeilt an einer
    Engstelle. Gewuenscht: hinter einem eigenen Wagen anstellen statt
    vorbeidraengeln, bei Gegenverkehr rechts halten. Je Seed: (a) ein Buggy
    faehrt hinter einem Panzerwagen zum selben Ziel, (b) zwei Buggys fahren
    einander auf derselben Linie entgegen. Gezaehlt: Bilder mit Beruehrung,
    und ob alle ankommen."""
    print("\n-- Bots am Steuer: Kolonne und Gegenverkehr")
    werte = []
    for seed in SEEDS:
        tm = neu(seed)
        rnd = random.Random(seed)
        tx, ty, v = W.flaeche(tm, rnd, 60, 16)
        y = 8 + rnd.choice((-1, 0, 1))
        vorn = tm.fahrer_setzen(v(12, y), 0, {"team": 0, "fahrzeug": "panzerwagen"}, mit_fahrzeug=True)
        hinten = tm.fahrer_setzen(v(3, y), 0, {"team": 0, "fahrzeug": "buggy"}, mit_fahrzeug=True)
        links = tm.fahrer_setzen(v(30, 3), 0, {"team": 0, "fahrzeug": "buggy"}, mit_fahrzeug=True)
        rechts = tm.fahrer_setzen(v(56, 3), 0, {"team": 0, "fahrzeug": "buggy"}, mit_fahrzeug=True)
        vorn.fahrzeug.winkel = hinten.fahrzeug.winkel = links.fahrzeug.winkel = 0.0
        rechts.fahrzeug.winkel = 180.0
        # Der Hintere will kurz vor den Vorderen (nicht auf denselben Punkt -
        # dort kreisten sie umeinander, das ist kein Stau).
        auftrag = [(vorn, v(56, y)), (hinten, v(47, y)), (links, v(56, 3)), (rechts, v(30, 3))]
        st = {"stoss_k": 0, "stoss_g": 0, "an": set()}

        def messen(tm=tm, auftrag=auftrag, st=st):
            for k, ziel in auftrag:
                k.hirn.streif_ort = (ziel, 0)
                k.hirn.ziel = None
                if k.fahrzeug is not None and k.fahrzeug.pos.distance_to(ziel) < 90:
                    st["an"].add(id(k))
            a, b = auftrag[0][0].fahrzeug, auftrag[1][0].fahrzeug
            if a is not None and b is not None and any(a.beruehrt(c, b.radius + 1.0) for c in b.kreise()):
                st["stoss_k"] += 1
            a, b = auftrag[2][0].fahrzeug, auftrag[3][0].fahrzeug
            if a is not None and b is not None and a.pos.distance_to(b.pos) < 2 * (a.radius + b.radius) \
                    and any(c.distance_to(d) < a.radius + b.radius for c in a.kreise() for d in b.kreise()):
                st["stoss_g"] += 1
        laufen(tm, 25.0, messen)
        werte.append((st["stoss_k"], st["stoss_g"], len(st["an"])))
        tm.verlassen()
    print("   ", werte)
    pruef("Kolonne: der Buggy faehrt dem Panzerwagen nicht auf (%d Seeds)" % len(SEEDS),
          all(k_ == 0 for k_, _g, _a in werte), str([k_ for k_, _g, _a in werte]))
    pruef("... Gegenverkehr: die zwei Buggys stossen nicht zusammen",
          all(g_ == 0 for _k, g_, _a in werte), str([g_ for _k, g_, _a in werte]))
    pruef("... und alle vier kommen an", all(a_ == 4 for _k, _g, a_ in werte), str([a_ for _k, _g, a_ in werte]))


def krad_zu_zweit():
    """Seit 0.34.143 (gewuenscht: "Bots mit dem Krad sollen oefter zu zweit
    umherfahren, wobei das Herumfahren um den Gegner wieder Sinn macht, weil
    der Beifahrer dann schiesst"). Je Seed: ein Bot auf dem
    Krad, ein Kamerad ohne Aufgabe daneben - er sitzt im Beiwagen auf. Dann
    ein Gegner: der Fahrer kreist um ihn, der Beifahrer schiesst."""
    print("\n-- Krad zu zweit: aufsitzen, kreisen, aus dem Beiwagen schiessen")
    werte = []
    for seed in SEEDS[:3]:
        tm = neu(seed)
        rnd = random.Random(seed)
        tx, ty, v = W.flaeche(tm, rnd, 30, 16)
        fahrer = tm.fahrer_setzen(v(10, 8), 0, {"team": 0, "fahrzeug": "krad", "waffe": "sturm"},
                                  mit_fahrzeug=True)
        kr = fahrer.fahrzeug
        bei = tm.bot_setzen(v(6, 8), 0, {"team": 0, "waffe": "sturm"})
        laufen(tm, 4.0)
        drin = bei.mitfahrt is kr
        feind = tm.puppe_setzen(kr.pos + pygame.Vector2(260, 0), 0, {"team": 1}, name="ZIEL")
        feind.leben = feind.max_leben = 9999.0
        st = {"abst": [], "n": 0}

        def messen(st=st, kr=kr, feind=feind):
            st["n"] += 1
            if st["n"] % 60 == 0:
                st["abst"].append(kr.pos.distance_to(feind.pos))
        laufen(tm, 8.0, messen)
        nah = [a_ for a_ in st["abst"][2:]]
        werte.append((drin, round(9999.0 - feind.leben),
                      round(sum(nah) / max(1, len(nah))), bei.mitfahrt is kr))
        tm.verlassen()
    print("   ", werte)
    pruef("Krad: der Kamerad sitzt im Beiwagen auf (%d Seeds)" % len(werte),
          all(w_[0] for w_ in werte), str([w_[0] for w_ in werte]))
    pruef("... der Beifahrer trifft den Gegner aus dem Beiwagen",
          all(w_[1] >= 100 for w_ in werte), str([w_[1] for w_ in werte]))
    pruef("... der Fahrer kreist um ihn (im Mittel 60 bis 240 px), statt ihn anzufahren",
          all(60 <= w_[2] <= 240 for w_ in werte), str([w_[2] for w_ in werte]))
    pruef("... und der Beifahrer bleibt sitzen (kein Absetzen beim Krad)",
          all(w_[3] for w_ in werte), str([w_[3] for w_ in werte]))


def besatzung():
    """Seit 0.34.188 (gewuenscht: "stell sicher, dass wenn man quasi einen
    vollen oder fast vollen Truppentransporter in dieser Form kauft, die Bots
    auch irgendwann an einer sinnvollen Stelle aussteigen"). Ein Panzerwagen
    mit fuenf Bots faellt; weiter vorn stehen Gegner. Der Bot am Steuer
    faehrt los, und die vier hinten steigen ab - nicht dort, wo er gelandet
    ist, und nicht erst nach Minuten -, und unten wird gekaempft. Dann fuer
    sich ein Kampfheli mit Pilot und Schuetze ueber Gegnern: er sinkt von
    oben, landet nicht, und der Schuetze schiesst."""
    print("\n-- Besatzung: voller Panzerwagen setzt ab, Kampfheli zu zweit")
    werte = []
    for seed in (71, 72, 73):
        tm = neu(seed)
        tx, ty, v = W.flaeche(tm, random.Random(seed), 46, 14)
        blaue = [tm.bot_setzen(v(42, 4 + 2 * i), 0, {"team": 1, "hirn": "klassisch"}) for i in range(4)]
        tm.nachschub_setzen("panzerwagen", v(6, 7), {"team": 0, "bots": 5})
        st = {"pw": None, "start": None, "ab": None, "rote": []}

        def messen(tm=tm, st=st):
            if st["pw"] is None:
                st["pw"] = next((b for b in tm.fahrzeuge if b.art == "panzerwagen"
                                 and getattr(b, "gekauft", False)), None)
                if st["pw"] is not None:
                    st["start"] = (tm.welt.zeit, pygame.Vector2(st["pw"].pos), len(st["pw"].mitfahrer))
                    st["rote"] = [k for k in st["pw"].mitfahrer]
            elif st["ab"] is None and not st["pw"].mitfahrer:
                st["ab"] = (tm.welt.zeit, pygame.Vector2(st["pw"].pos),
                            min(k.pos.distance_to(st["pw"].pos) for k in blaue))
        laufen(tm, 45.0, messen)
        start, ab = st["start"], st["ab"]
        unten = [k for k in st["rote"] if k.mitfahrt is None]
        gekaempft = any(not k.lebt or k.am_boden for k in blaue + st["rote"]) or any(
            k.lebt and k.hirn.ziel in blaue for k in unten)
        w_ = dict(voll=start[2] if start else 0,
                  ab=round(ab[0] - start[0], 1) if ab and start else None,
                  weg=round(ab[1].distance_to(start[1])) if ab and start else 0,
                  feind=round(ab[2]) if ab else -1, kampf=gekaempft)
        tm.verlassen()
        # Der Kampfheli fuer sich: ueber den Gegnern herunter (ohne Front fliegt
        # der Pilot sonst irgendwohin, und der Schuetze saehe nie einen).
        tm = neu(seed)
        tx, ty, v = W.flaeche(tm, random.Random(seed), 46, 14)
        blaue = [tm.bot_setzen(v(42, 4 + 2 * i), 0, {"team": 1, "hirn": "klassisch"}) for i in range(4)]
        tm.nachschub_setzen("kampfheli", v(36, 7), {"team": 0, "bots": 2})
        st = {"heli": None, "gelandet": False}

        def heli_messen(tm=tm, st=st):
            if st["heli"] is None:
                st["heli"] = next((b for b in tm.fahrzeuge if b.art == "kampfheli"), None)
            elif not st["heli"].luft:
                st["gelandet"] = True
        laufen(tm, 15.0, heli_messen)
        heli = st["heli"]
        w_["heli"] = heli is not None and heli.luft and not st["gelandet"]
        w_["schuss"] = heli is not None and (heli.gurt < K.KAMPFHELI["kanone"]["magazin"]
                                             or heli.raketen < K.KAMPFHELI["raketen"]["magazin"])
        tm.verlassen()
        werte.append(w_)
    print("   ", werte)
    pruef("Panzerwagen mit 5 Bots: landet voll (4 hinten drauf, %d Seeds)" % len(werte),
          all(w_["voll"] == 4 for w_ in werte), str([w_["voll"] for w_ in werte]))
    # Sinnvoll heisst: weit weg vom Landeplatz, nachdem er gefahren ist - oder
    # gleich, wenn die Gegner schon nah sind (Seed 73: sie laufen auf ihn zu).
    pruef("... die vier steigen in 45 s ab: nach der Fahrt (weit weg vom Landeplatz) oder gleich, wenn Gegner nah sind",
          all(w_["ab"] is not None and (w_["weg"] > 400 or w_["feind"] <= K.SCHLACHT["absetzen_vor"])
              for w_ in werte),
          str([(w_["ab"], w_["weg"], w_["feind"]) for w_ in werte]))
    pruef("... in der Naehe der Gegner (hoechstens 1500 px), und es wird gekaempft",
          all(0 <= w_["feind"] <= 1500 and w_["kampf"] for w_ in werte),
          str([(w_["feind"], w_["kampf"]) for w_ in werte]))
    pruef("Kampfheli mit Pilot und Schuetze: bleibt in der Luft (landet nicht), der Schuetze schiesst",
          all(w_["heli"] and w_["schuss"] for w_ in werte), str([(w_["heli"], w_["schuss"]) for w_ in werte]))


def panzerbuechse_schuetze():
    """Gemeldet (0.34.142): "Bots mit der Panzerbuechse brauchen extrem lang
    zum Schiessen, wechseln sehr oft den Punkt, auf den sie zielen." Je Seed:
    ein Bot mit Panzerbuechse, vor ihm ein Panzer mit Fahrer. Gezaehlt: die
    Schuesse in 20 s (hoechstens 5: Takt und Nachladen) und wie weit sein
    Zeiger je Viertelsekunde springt."""
    print("\n-- Panzerbuechse: schiesst zuegig, Zeiger bleibt auf dem Blech")
    werte = []
    for seed in SEEDS[:3]:
        tm = neu(seed)
        rnd = random.Random(seed)
        tx, ty, v = W.flaeche(tm, rnd, 30, 8)
        pz = tm.fahrzeug_setzen("panzer", v(18, 4), 0, {"winkel": 180})
        f = tm.puppe_setzen(pz.ausstiegsorte(9.0)[0], 0, {"team": 1}, name="FAHRER")
        tm._anwenden(f, {"will": [0, 0], "ziel": [0, 0], "knoepfe": ["nutzen"]})
        pz.leben = pz.max_leben = 99999.0
        bot = tm.bot_setzen(v(9, 4), 0, {"team": 0, "waffe": "panzerbuechse"})
        bot.hirn.blick = 0.0
        bot.winkel = 0.0
        st = {"schuss": 0, "alt": bot.magazin.get("panzerbuechse", 0), "zeiger": [], "n": 0}

        def messen(st=st, bot=bot):
            m = bot.magazin.get("panzerbuechse", 0)
            if m < st["alt"]:
                st["schuss"] += 1
            st["alt"] = m
            st["n"] += 1
            if st["n"] % 30 == 0 and bot.hirn.ziel is not None and bot.waffe_name == "panzerbuechse":
                st["zeiger"].append(pygame.Vector2(bot.ziel))
        laufen(tm, 20.0, messen)
        z_ = st["zeiger"]
        sprung = sum(z_[j].distance_to(z_[j + 1]) for j in range(len(z_) - 1)) / max(1, len(z_) - 1)
        werte.append((st["schuss"], round(sprung)))
        tm.verlassen()
    print("   ", werte)
    pruef("Panzerbuechse: mindestens 4 Schuesse in 20 s auf den Panzer (%d Seeds; vorher meist 0 bis 2)"
          % len(werte), all(s_ >= 4 for s_, _z in werte), str([s_ for s_, _z in werte]))
    pruef("... der Zeiger springt im Mittel unter 25 px je Viertelsekunde (vorher 40 bis 100)",
          all(z_ < 25 for _s, z_ in werte), str([z_ for _s, z_ in werte]))
    pruef("... der Wunschabstand liegt in der eigenen Schussweite",
          K.BOTS["wunschabstand"]["panzerbuechse"] <= K.BOTS["reichweite"]["panzerbuechse"])


def einweg_erfassen():
    """Gewuenscht (0.34.193): Bots nutzen die Zielerfassung des Einwegwerfers.
    Je Seed ein Bot mit Einwegwerfer (in der Hand zuerst das Gewehr) unter
    einem schwebenden Kampfheli, und einer vor einem Panzer mit Fahrer. Er
    soll die Waffe nehmen, erfassen und erst dann schiessen - und treffen."""
    print("\n-- Einwegwerfer: Bots erfassen Heli und Panzer, dann schiessen sie")
    werte = []
    for seed in SEEDS[:3]:
        for art in ("kampfheli", "panzer"):
            tm = neu(seed)
            rnd = random.Random(seed)
            tx, ty, v = W.flaeche(tm, rnd, 30, 16)
            wagen = tm.fahrzeug_setzen(art, v(15, 3), 0, {"winkel": 0})
            f = tm.puppe_setzen(wagen.ausstiegsorte(9.0)[0], 0, {"team": 1}, name="FAHRER")
            tm._anwenden(f, {"will": [0, 0], "ziel": [0, 0], "knoepfe": ["nutzen"]})
            laufen(tm, 0.3)
            if art == "kampfheli":
                for _ in range(int(1.5 / DT)):
                    tm._anwenden(f, {"will": [0, -1], "ziel": [0, 0], "knoepfe": []})
                    tm.schritt(DT)
                for _ in range(int(0.6 / DT)):
                    tm._anwenden(f, {"will": [0, 0], "ziel": [0, 0], "knoepfe": []})
                    tm.schritt(DT)
            wagen.leben = wagen.max_leben = 99999.0
            bot = tm.bot_setzen(v(15, 13), 0, {"team": 0, "waffe": "einwegwerfer"})
            bot.waffe = next(i for i, w in enumerate(bot.waffen)
                             if w != "einwegwerfer" and K.WAFFEN[w].get("art") == "schuss")
            st = {"erfasst_beim_schuss": None, "treffer": False}

            def messen(st=st, bot=bot, wagen=wagen, f=f, art=art):
                if art == "kampfheli":
                    tm._anwenden(f, {"will": [0, 0], "ziel": [0, 0], "knoepfe": []})
                if st["erfasst_beim_schuss"] is None and any(
                        isinstance(w, ENT.Rakete) and w.von is bot for w in tm.welt.wesen):
                    st["erfasst_beim_schuss"] = next(w.ziel for w in tm.welt.wesen
                                                     if isinstance(w, ENT.Rakete) and w.von is bot) is wagen
                if wagen.leben < 99999.0 - 50.0:
                    st["treffer"] = True
            laufen(tm, 12.0, messen)
            werte.append((art, seed, st["erfasst_beim_schuss"], st["treffer"],
                          getattr(wagen, "in_der_luft", False)))
            tm.verlassen()
    print("   ", werte)
    pruef("Einwegwerfer: der Bot schiesst erst mit stehender Erfassung (%d Szenen)" % len(werte),
          all(e_ is True for _a, _s, e_, _t, _l in werte), str(werte))
    pruef("... und trifft - den Heli oben in der Luft, den Panzer am Boden",
          all(t_ for _a, _s, _e, t_, _l in werte)
          and all(l_ for a_, _s, _e, _t, l_ in werte if a_ == "kampfheli"), str(werte))


# Einzeln: python tests/test_verhalten.py bergen abschnitte
# ══════════════════════════════════════════════════════════════════
# Armeen (seit 0.34.161, experimentell): armee.py, seele.py
# ══════════════════════════════════════════════════════════════════

# ══════════════════════════════════════════════════════════════════
# UEBERFALL (seit 0.34.195): die Kolonne auf der HEERSTRASSE
# ══════════════════════════════════════════════════════════════════
UF_SEEDS = (71, 72, 73)


def _uf_neu(seed, umfang="ganz"):
    """Die Kolonne wie in einer Partie UEBERFALL, auf ihrer Route der Karte
    HEERSTRASSE, im Testmodus (ohne die Wagen der Karte)."""
    from dustfront.kolonne import Kolonne
    from dustfront.ueberfall import strecke_lesen
    von_vorn(seed)
    tm = TM.Testmodus(app, karte="heerstrasse")
    tm._bot_rnd.seed(seed)
    ENT.RND.seed(seed)
    tm.rnd.seed(seed)
    tm.wiedereinstieg = False
    for b in list(tm.fahrzeuge):
        tm.loeschen(b)
    umwege = [strecke_lesen(tm._uf_kopf().get("umweg%d" % i)) for i in range(1, 5)]
    kol = Kolonne(tm, 1, tm.uf_strasse(), [u for u in umwege if len(u) >= 2], tm.uf_depot(),
                  random.Random(seed))
    kol.aufstellen(K.KOLONNE["aufstellung"] if umfang == "ganz" else K.KOLONNE["test_klein"],
                   K.KOLONNE["trupp"], {a: n for a, n in K.UEBERFALL["ziele"]})
    tm.uf_test_kolonne = kol
    tm.welt.explosion_log = []
    return tm, kol


def _uf_quer(kol, ort):
    """Ein Punkt auf der Route bei `ort`, die Richtung dort und quer dazu."""
    s, _ab = kol.weg.projektion(ort)
    p, r = kol.weg.punkt(s)
    return p, r, pygame.Vector2(-r.y, r.x)


def _uf_rote(tm, orte):
    return [tm.bot_setzen(pygame.Vector2(tm.welt.landeplatz(o, 12.0, 0)), 0, {"team": 0, "hirn": "goap"})
            for o in orte]


def ueberfall_marsch():
    """Gewuenscht (0.34.195): "eine Kolonne ... mit vielen Bots und
    Fahrzeugen (alle sollen vertreten sein und laufende Bots), die sich in
    einer Formation bewegt". Ohne Feind: sie faehrt an, die Reihe zieht sich
    auseinander, jeder bleibt an seinem Platz, die Reihenfolge stimmt, die
    Hubschrauber kreisen ueber ihr, und keiner faehrt einem anderen ins Blech.
    Seit 0.34.205 (gewuenscht: "dass halt immer noch Fahrzeuge neben ihnen
    fahren"): jeder Zielwagen faehrt zwischen zwei Begleitern."""
    print("\n-- UEBERFALL: die Kolonne marschiert in Formation")
    for seed in UF_SEEDS:
        tm, kol = _uf_neu(seed)
        kopf0 = kol.kopf
        neben = []

        def messen(tm=tm, kol=kol, neben=neben):
            # Seit 0.34.205 in Reihen: steht neben jedem Zielwagen links und
            # rechts ein Begleiter (quer weg, laengs nicht weit davor/dahinter)?
            if tm.welt.zeit < 20.0 or int(tm.welt.zeit / DT) % 30:
                return
            for z in kol.ziele():
                if not z.lebt() or z.reihe < 0:
                    continue
                _p, r, q = _uf_quer(kol, z.fahrzeug.pos)
                for x in kol.glieder:
                    if x is not z and x.reihe == z.reihe and x.lebt():
                        rel = x.fahrzeug.pos - z.fahrzeug.pos
                        neben.append(abs(rel.dot(r)) < 70.0 and abs(rel.dot(q)) > 45.0)
        laufen(tm, 45.0, messen)
        boden = [gl for gl in kol.glieder if gl.fahrzeug is not None and gl.rolle != "luft"]
        am_platz = [gl.fahrzeug.pos.distance_to(gl.platz) < 260.0 for gl in boden]
        trupps = [gl for gl in kol.glieder if gl.trupp is not None]
        trupp_ab = [sum(m.pos.distance_to(gl.platz) for m in gl.leute()) / max(1, len(gl.leute())) for gl in trupps]
        s = {gl.nr: kol.weg.projektion(gl.ort())[0] for gl in kol.glieder if gl.lebt() and gl.ort() is not None}
        spitze = [s[gl.nr] for gl in kol.glieder if gl.rolle == "spitze"]
        nachhut = [s[gl.nr] for gl in kol.glieder if gl.rolle == "nachhut"]
        ziele = [s[gl.nr] for gl in kol.ziele()]
        luft = [gl.fahrzeug for gl in kol.glieder if gl.rolle == "luft"]
        beschaedigt = [gl.art for gl in kol.glieder if gl.fahrzeug is not None and gl.fahrzeug.leben < gl.fahrzeug.max_leben]
        tm.verlassen()
        pruef("Seed %d: die Kolonne faehrt (Kopf weiter, Marsch, Reihe auseinandergezogen)" % seed,
              kol.kopf - kopf0 > 1200.0 and kol.form == "marsch" and kol.dehnung > 0.95,
              "%.0f px, %s, %.2f" % (kol.kopf - kopf0, kol.form, kol.dehnung))
        pruef("Seed %d: die Reihenfolge stimmt (Spitze vor den Zielen, Nachhut dahinter)" % seed,
              min(spitze) > max(ziele) and max(nachhut) < min(ziele),
              "spitze %s ziele %s nachhut %s" % ([int(x) for x in spitze], [int(x) for x in ziele],
                                                 [int(x) for x in nachhut]))
        pruef("Seed %d: die Wagen an ihren Plaetzen, die Trupps bei ihrem Platz" % seed,
              anteil(am_platz) >= 0.8 and max(trupp_ab) < 160.0,
              "%.2f, %s" % (anteil(am_platz), [int(x) for x in trupp_ab]))
        pruef("Seed %d: jeder Zielwagen faehrt zwischen seinen Begleitern (links und rechts daneben)" % seed,
              len(neben) > 100 and anteil(neben) >= 0.85, "%.2f von %d" % (anteil(neben), len(neben)))
        pruef("Seed %d: die Hubschrauber fliegen ueber der Kolonne; keiner hat Blechschaden" % seed,
              all(getattr(b, "luft", False) and b.pos.distance_to(kol.mitte()) < 900.0 for b in luft)
              and not beschaedigt,
              "%s %s" % ([(b.art, int(b.pos.distance_to(kol.mitte()))) for b in luft], beschaedigt))


def ueberfall_hinterhalt():
    """Ein Hinterhalt (gewuenscht: "extrem gut auf alle moeglichen Taktiken
    reagieren ... aber dabei die Hauptziele im Hinterkopf behalten"): fuenf
    Gegner an der Seite (Seed 72: vorn auf der Strasse). Die Kolonne merkt
    es, der Schirm rueckt zur Seite (oder die Spitze haelt), die Reserve
    stoesst vor - die Zielwagen bleiben in der Reihe. Danach zieht sie weiter."""
    print("\n-- UEBERFALL: Hinterhalt - Schirm, Gegenstoss, die Ziele bleiben in der Reihe")
    for seed in UF_SEEDS:
        tm, kol = _uf_neu(seed)
        laufen(tm, 15.0)
        if seed == 72:
            p, r = kol.weg.punkt(kol.kopf + 350.0)
            q = pygame.Vector2(-r.y, r.x)
            orte = [p + q * 330.0 + r * (i * 40.0 - 80.0) for i in range(5)]
        else:
            p, r, q = _uf_quer(kol, kol.mitte())
            q = q if seed == 71 else -q
            orte = [p + q * 400.0 + r * (i * 40.0 - 80.0) for i in range(5)]
        rote = _uf_rote(tm, orte)
        kopf_da = kol.kopf
        st = {"formen": set(), "schirm": 0.0, "ziel_weg": 0.0, "ziel_auftrag": set(), "reagiert": None}

        def messen(tm=tm, kol=kol, st=st, q=q):
            st["formen"].add(kol.form)
            st["schirm"] = max(st["schirm"], abs(kol.schirm.x))
            if st["reagiert"] is None and (kol.form in ("kontakt", "halt", "igel") or kol.stoss is not None):
                st["reagiert"] = tm.welt.zeit
            for gl in kol.ziele():
                if gl.lebt():
                    st["ziel_auftrag"].add(gl.auftrag)
                    st["ziel_weg"] = max(st["ziel_weg"], gl.fahrzeug.pos.distance_to(kol._marschplatz(gl)))

        def stehen(rote=rote):
            return sum(1 for k in rote if k.lebt and not k.am_boden)
        t0 = tm.welt.zeit
        # Liegt der letzte Rote und zieht die Kolonne weiter, kommt nichts mehr.
        # Bis 0.34.237 zaehlte der Stand nach festen 30 s: der letzte Rote
        # fiel je nach Wuerfel mal in Sekunde 20, mal in Sekunde 32.
        laufen(tm, 60.0, messen, bis=lambda: stehen() == 0 and kol.kopf > kopf_da + 150.0 and kol.form == "marsch")
        rote_stehen = stehen()
        ziele_heil = sum(1 for gl in kol.ziele() if gl.lebt())
        tm.verlassen()
        pruef("Seed %d: die Kolonne merkt den Hinterhalt schnell (Kontakt, Halt oder Gegenstoss)" % seed,
              st["reagiert"] is not None and st["reagiert"] - t0 < 6.0,
              "%s nach %s s, Formen %s" % (st["reagiert"] and round(st["reagiert"] - t0, 1), st["reagiert"],
                                          sorted(st["formen"])))
        pruef("Seed %d: die Zielwagen bleiben in der Reihe (nie Gegenstoss, nie weit weg)" % seed,
              st["ziel_auftrag"] <= {"marsch"} and st["ziel_weg"] < K.KOLONNE["leine"],
              "%s %.0f px" % (sorted(st["ziel_auftrag"]), st["ziel_weg"]))
        pruef("Seed %d: der Hinterhalt ist geschlagen, alle Ziele heil, und die Kolonne zieht weiter" % seed,
              rote_stehen <= 1 and ziele_heil == 3 and kol.kopf > kopf_da + 150.0,
              "%d stehen, %d Ziele, %.0f px weiter" % (rote_stehen, ziele_heil, kol.kopf - kopf_da))


def ueberfall_sperre_falle():
    """Absurde und gemeine Taktiken: die Strasse vor der Spitze zumauern,
    eine Sprengfalle vor den Kopf. Die Kolonne raeumt die Sperre mit
    Pionieren (oder nimmt einen Umweg) und kommt durch; nach der Falle faehrt
    sie langsam und alle in einer Spur, dann wieder Marsch."""
    print("\n-- UEBERFALL: Sperre und Sprengfalle")
    for seed in UF_SEEDS:
        tm, kol = _uf_neu(seed, "klein" if seed == 73 else "ganz")
        laufen(tm, 12.0)
        text = tm.kolonne_pruefen("sperre")
        s_sperre = min(kol.weg.laenge - 10.0, kol.kopf + K.KOLONNE["sperre_vor"] * 0.7)
        st = {"formen": set()}

        def messen(kol=kol, st=st):
            st["formen"].add(kol.form)

        def durch(kol=kol, s_sperre=s_sperre):
            ziele = [kol.weg.projektion(gl.ort())[0] for gl in kol.ziele() if gl.lebt()]
            return kol.kopf > s_sperre + 200.0 and ziele and max(ziele) > s_sperre and kol.form == "marsch"
        # Eine ganze Kolonne ist lang: die Ziele fahren weit hinter dem Kopf.
        # Hoechstens 60 s, bis das erste Ziel die Sperre hinter sich hat.
        laufen(tm, 60.0, messen, bis=durch)
        ziele_s = [kol.weg.projektion(gl.ort())[0] for gl in kol.ziele() if gl.lebt()]
        weg = kol.weg_name
        pruef("Seed %d: die Sperre (%s) wird erkannt und geraeumt oder umfahren" % (seed, text),
              ({"raeumen", "sperre"} & st["formen"] or weg != "HEERSTRASSE")
              and kol.kopf > s_sperre + 200.0 and ziele_s and max(ziele_s) > s_sperre,
              "%s %s kopf %.0f sperre %.0f ziele %s" % (sorted(st["formen"]), weg, kol.kopf, s_sperre,
                                                         [int(x) for x in ziele_s]))
        laufen(tm, 4.0)
        tm.kolonne_pruefen("falle")
        st2 = {"minen": None, "tempo": 99.0}

        def messen2(tm=tm, kol=kol, st=st2):
            if kol.form == "minen" and st["minen"] is None:
                st["minen"] = tm.welt.zeit
            if st["minen"] is not None and tm.welt.zeit - st["minen"] > 4.0:
                st["tempo"] = min(st["tempo"], kol.tempo)
        t0 = tm.welt.zeit
        laufen(tm, 10.0, messen2)
        tm.verlassen()
        pruef("Seed %d: Sprengfalle vorn - SPUR HALTEN und langsam" % seed,
              st2["minen"] is not None and st2["minen"] - t0 < 1.5
              and st2["tempo"] <= K.KOLONNE["tempo_minen"] + 1.0,
              "%s %.1f" % (st2["minen"] and round(st2["minen"] - t0, 1), st2["tempo"]))


def ueberfall_kapern():
    """Wer einem Zielwagen den Fahrer nimmt, sieht gleich einen Ersatzfahrer
    kommen. Wer ihn kapert, wird verfolgt und geentert (der Fahrer muss
    raus) - und die Kolonne schiesst ihren eigenen Zielwagen dabei nicht
    kaputt (sonst haette ROT ihn geschenkt bekommen)."""
    print("\n-- UEBERFALL: Fahrer weg, Wagen gekapert")
    for seed in UF_SEEDS:
        tm, kol = _uf_neu(seed)
        laufen(tm, 12.0)
        z = kol.ziele()[0]
        b = z.fahrzeug
        tm.kolonne_pruefen("fahrer")
        st = {"ersatz": None}

        def messen(tm=tm, b=b, st=st):
            f = b.fahrer
            if st["ersatz"] is None and f is not None and f.lebt and f.team == 1:
                st["ersatz"] = tm.welt.zeit
        t0 = tm.welt.zeit
        laufen(tm, 10.0, messen, bis=lambda: st["ersatz"] is not None)
        pruef("Seed %d: Fahrer des %s weg - ein Ersatzfahrer sitzt bald drin" % (seed, z.ziel_name),
              st["ersatz"] is not None and st["ersatz"] - t0 < 8.0,
              str(st["ersatz"] and round(st["ersatz"] - t0, 1)))
        # Jetzt kapert ihn einer von ROT.
        if b.fahrer is not None:
            tm.toeten(b.fahrer)
        laufen(tm, 0.3)
        kaper = tm.bot_ans_steuer(b, 0)
        drin = b.fahrer is kaper
        leben = b.leben
        st = {"verfolgung": None, "zurueck": None, "formen": set()}

        def messen2(tm=tm, b=b, kol=kol, st=st):
            st["formen"].add(kol.form)
            if st["verfolgung"] is None and kol.form == "verfolgung":
                st["verfolgung"] = tm.welt.zeit
            f = b.fahrer
            if st["zurueck"] is None and f is not None and f.lebt and f.team == 1:
                st["zurueck"] = tm.welt.zeit
        t0 = tm.welt.zeit
        laufen(tm, 25.0, messen2)
        tm.verlassen()
        pruef("Seed %d: gekapert - die Kolonne verfolgt ihn sofort" % seed,
              drin and st["verfolgung"] is not None and st["verfolgung"] - t0 < 1.5,
              "%s %s" % (st["verfolgung"] and round(st["verfolgung"] - t0, 1), sorted(st["formen"])))
        # Schaden kann er nur von ROT haben (der Gekaperte schiesst nach dem
        # Aussteigen auf ihn) - die Kolonne selbst trifft ihn nicht (test_spiel).
        pruef("Seed %d: ... und holt ihn zurueck (geentert oder der Fahrer faellt), ohne ihn selbst zu zerschiessen"
              % seed, st["zurueck"] is not None and not b.kaputt and kol.form != "verfolgung",
              "zurueck %s, leben %.0f -> %.0f, %s, %s" % (st["zurueck"] and round(st["zurueck"] - t0, 1), leben,
                                                         b.leben, kol.form, [t for _z, t in kol.funk[-3:]]))


def ueberfall_luft_igel():
    """Ein Kampfheli ueber der Kolonne: AUSEINANDER, TEMPO - sie faehrt
    schneller weiter (und wartet nicht auf die langsamen Panzer), die Flak
    holt ihn herunter. Von allen Seiten umstellt: IGEL, die Ziele eng in
    der Mitte, alle im Ring."""
    print("\n-- UEBERFALL: Flieger und Igel")
    for seed in UF_SEEDS:
        tm, kol = _uf_neu(seed)
        laufen(tm, 12.0)
        k = tm.fahrer_setzen(kol.mitte() + pygame.Vector2(0, -500), 0, {"team": 0, "fahrzeug": "kampfheli"},
                             mit_fahrzeug=True)
        heli = k.fahrzeug
        f = heli.werte
        heli.luft = True
        heli.flug_v = f["flug_reise"]
        heli.flugstufe = len(tm.welt.ebenen) - 1
        heli.hoehe = f["hoehe"] + f["stufe_px"] * (heli.flugstufe - heli.ebene)
        laufen(tm, 2.0)
        form = kol.form
        kopf = kol.kopf
        laufen(tm, 8.0)
        weiter = kol.kopf - kopf
        laufen(tm, 15.0, bis=lambda: heli.kaputt)
        pruef("Seed %d: Flieger - AUSEINANDER, und sie faehrt weiter (wartet nicht auf die Panzer)" % seed,
              form == "aufgelockert" and weiter > 250.0, "%s %.0f px in 8 s" % (form, weiter))
        pruef("Seed %d: ... die Flak (und wer sonst kann) holt den Heli herunter" % seed,
              heli.kaputt or heli.leben < heli.max_leben * 0.5, "%.0f / %.0f" % (heli.leben, heli.max_leben))
        tm.verlassen()
        # Umstellt, von vier Seiten je drei - eine neue Kolonne im Marsch: nach
        # dem Heli steht sie noch AUSEINANDER (Ziele bis 2300 px voneinander),
        # das ist ein anderer Fall als der Igel.
        tm, kol = _uf_neu(seed)
        laufen(tm, 20.0)
        p, r, q = _uf_quer(kol, kol.mitte())
        m = kol.mitte()
        rote = _uf_rote(tm, [m + d + r * (j * 30.0) for d in (r * 460.0, q * 400.0, -q * 400.0, -r * 460.0)
                             for j in range(3)])
        def weite(kol=kol):
            ziele = [gl.fahrzeug.pos for gl in kol.ziele() if gl.lebt()]
            return max((a.distance_to(b_) for a in ziele for b_ in ziele), default=0.0)
        vorher = weite()
        laufen(tm, 1.5)
        igel = kol.form
        # Am engsten, solange der Igel steht: die Ziele liegen in der Reihe bis
        # 2000 px auseinander, und der Igel endet, sobald die Roten tot sind
        # (danach fahren sie wieder in Reihe).
        eng = weite()
        dauer = 1.5
        for _i in range(20):
            laufen(tm, 0.5)
            if kol.form != "igel":
                break
            dauer += 0.5
            eng = min(eng, weite())
        tm.verlassen()
        pruef("Seed %d: von allen Seiten - IGEL, die Ziele ruecken zusammen (in die Mitte)" % seed,
              igel == "igel" and eng < vorher * 0.6, "%s, %.0f -> %.0f px (Igel %.1f s)" % (igel, vorher, eng, dauer))


ARMEE_SEEDS = (11, 12, 13)


def _armee_szene(seed, groesse=40, modus="perfekt", team=0, versatz=(0, 0)):
    from dustfront.armee import armeen
    tm = neu(seed)
    tx, ty, v = W.flaeche(tm, random.Random(seed), 24, 16)
    mitte = v(12, 8)
    a = tm.armee_setzen(mitte + pygame.Vector2(versatz), 0, {"armee_groesse": groesse, "team": team,
                                                             "armee_modus": modus, "trupp_groesse": 5})
    return tm, a, mitte


def denktakt():
    """Denktakt nach Lage (seit 0.34.208): eine Armee von 40 Mann im Marsch
    denkt seltener (RUHIG) - und wird sie aus der Flanke angegriffen,
    antwortet sie so schnell wie mit dem Takt nur nach Zahl (Weckreize:
    Schuss, Treffer, Zuruf, Kamerad faellt)."""
    print("\n-- Denktakt nach Lage: Marsch und Angriff aus der Flanke (40 Mann, mit und ohne)")
    from dustfront.armee import Befehl
    werte = []
    for seed in ARMEE_SEEDS:
        lauf = {}
        for lage in (True, False):
            tm, a, mitte = _armee_szene(seed)
            tm.denktakt_lage = lage
            rnd = random.Random(seed)
            ziel = None
            for _v in range(400):
                p = mitte + pygame.Vector2(rnd.uniform(900, 1100), 0).rotate(rnd.uniform(0, 360))
                if tm.welt.frei(p, 14, 0) and tm.welt.wege.gebiet_bei(0, p) == tm.welt.wege.gebiet_bei(0, mitte):
                    ziel = p
                    break
            a.befehl_geben(Befehl("durchqueren", ziel, 0, ziel=ziel))
            laufen(tm, 4.0)
            # Im Marsch: wie oft jeder denkt.
            gezaehlt = [0]
            alt_eingabe = BO.BotHirn.eingabe

            def zaehlen(self, dt_, _alt=alt_eingabe):
                gezaehlt[0] += 1
                return _alt(self, dt_)

            BO.BotHirn.eingabe = zaehlen
            try:
                laufen(tm, 3.0)
            finally:
                BO.BotHirn.eingabe = alt_eingabe
            leute = [k for k in a.leute() if k.lebt]
            ruhig = sum(1 for k in leute if k.hirn.__dict__.get("_denk_klasse") == "ruhig")
            # Angriff aus der Flanke: vier Rote 380 px seitlich der Mitte.
            m = sum((k.pos for k in leute), pygame.Vector2(0, 0)) / len(leute)
            quer = (ziel - m).rotate(90)
            quer = quer.normalize() if quer.length_squared() > 1 else pygame.Vector2(0, 1)
            ort = tm.welt.platz_innen(m + quer * 380.0, 14, 0)
            rote = tm.trupp_setzen(ort, 0, {"groesse": 4, "team": 1, "fuehrer": "funk",
                                            "mischung": "gemischt"}).lebende()
            start = tm.welt.zeit
            antwort = None
            for _i in range(int(8.0 / DT)):
                tm.schritt(DT)
                n = sum(1 for k in leute if k.lebt and k.hirn.ziel in rote)
                if n >= 5:
                    antwort = tm.welt.zeit - start
                    break
            lauf[lage] = (gezaehlt[0], ruhig, len(leute), antwort)
            tm.verlassen()
        werte.append(lauf)
    print("   (Eingaben im Marsch 3 s, ruhig, Leute, Antwort s) mit / ohne:",
          [(w[True], w[False]) for w in werte])
    pruef("Denktakt: im Marsch sind die meisten RUHIG und denken seltener - hoechstens 60 %% der Denkschritte "
          "(%d Seeds)" % len(werte),
          all(w[True][1] >= 0.6 * w[True][2] and w[True][0] <= 0.6 * w[False][0] for w in werte),
          str([(w[True][0], w[False][0], w[True][1]) for w in werte]))
    pruef("... und aus der Flanke angegriffen, haben 5 Mann die Roten so schnell im Visier wie ohne (+0,1 s)",
          all(w[True][3] is not None and w[False][3] is not None and w[True][3] <= w[False][3] + 0.1
              for w in werte),
          str([(w[True][3] and round(w[True][3], 2), w[False][3] and round(w[False][3], 2)) for w in werte]))


def armee_raeumen():
    """Ein Gebiet raeumen: drei Gegner stehen versteckt darin. Jede Zelle
    wird betreten und gesichert, und die Gegner werden gefunden."""
    print("\n-- Armee: Gebiet raeumen (40 Mann, Radius 420 px, 3 versteckte Gegner)")
    from dustfront.armee import Befehl
    werte = []
    for seed in ARMEE_SEEDS:
        tm, a, mitte = _armee_szene(seed)
        ziel = mitte + pygame.Vector2(380, 0)
        rnd = random.Random(seed)
        feinde = []
        for _ in range(3):
            for _v in range(200):
                p = ziel + pygame.Vector2(rnd.uniform(60, 360), 0).rotate(rnd.uniform(0, 360))
                if tm.welt.frei(p, 12, 0):
                    break
            g = tm.puppe_setzen(p, 0, {"team": 1, "leben": 0.3})
            g.unverwundbar = 0.0
            feinde.append(g)
        b = a.befehl_geben(Befehl("raeumen", ziel, 0, radius=420))
        zeit = None
        for i in range(int(150.0 / DT)):
            tm.schritt(DT)
            if b.fertig and all(not f.lebt or getattr(f, "am_boden", False) for f in feinde):
                zeit = tm.welt.zeit
                break
        werte.append((len(b.zellen), len(b.sauber), sum(1 for f in feinde if f.lebt and not f.am_boden),
                      None if zeit is None else round(zeit)))
        tm.verlassen()
    print("   (Zellen, sauber, Gegner uebrig, Sekunden)", werte)
    pruef("Raeumen: jede Zelle sauber, alle Gegner gefunden, in unter 150 s (%d Seeds)" % len(ARMEE_SEEDS),
          all(z_ == s_ and r_ == 0 and t_ is not None for z_, s_, r_, t_ in werte), str(werte))


def armee_kolonne():
    """Durchqueren: die Kolonne zieht in versetzter Reihe die Route entlang
    und kommt an - die Leute an ihren Plaetzen, nicht als Haufen."""
    print("\n-- Armee: Kolonne (40 Mann, rund 900 px)")
    from dustfront.armee import Befehl
    werte = []
    for seed in ARMEE_SEEDS:
        tm, a, mitte = _armee_szene(seed)
        ziel = None
        rnd = random.Random(seed)
        for _v in range(400):
            p = mitte + pygame.Vector2(rnd.uniform(800, 1000), 0).rotate(rnd.uniform(0, 360))
            if tm.welt.frei(p, 14, 0) and tm.welt.wege.gebiet_bei(0, p) == tm.welt.wege.gebiet_bei(0, mitte):
                ziel = p
                break
        b = a.befehl_geben(Befehl("durchqueren", ziel, 0, ziel=ziel))
        abstaende = []
        zeit = None
        folge, wechsel = None, 0
        for i in range(int(150.0 / DT)):
            tm.schritt(DT)
            if i % 12 == 0 and b.kolonne:
                jetzt_folge = [z.name for z in b.kolonne]
                if folge is not None and jetzt_folge != folge and set(jetzt_folge) == set(folge):
                    wechsel += 1
                folge = jetzt_folge
            if i % 120 == 0 and tm.welt.zeit > 15.0 and not b.fertig:
                for z in a.alle_zuege():
                    for t in z.trupps:
                        for m in t.lebende():
                            q = t.stellung(m)
                            if q is not None:
                                abstaende.append(m.pos.distance_to(q))
            if b.fertig:
                zeit = tm.welt.zeit
                break
        abstaende.sort()
        median = abstaende[len(abstaende) // 2] if abstaende else 999
        werte.append((None if zeit is None else round(zeit), round(median), round(b.route_laenge), wechsel))
        tm.verlassen()
    print("   (Sekunden bis zum Ziel, Median Abstand zum Platz, Routenlaenge, Wechsel der Folge)", werte)
    pruef("Kolonne: die Spitze kommt an (unter 150 s), unterwegs steht jeder nahe an seinem Platz (Median unter 40 px)",
          all(t_ is not None and m_ < 40 for t_, m_, _l, _w in werte), str(werte))
    # Seit 0.34.206: gemessen mit 0.34.205 wechselte die Folge der Zuege in
    # 70 s 65 mal (wer der Route gerade naeher war) - jeder lief fast doppelt
    # so weit wie die Spitze.
    pruef("... und die Folge der Zuege bleibt, wie sie beim Abmarsch war (hoechstens zwei Wechsel je Lauf)",
          all(w_ <= 2 for _t, _m, _l, w_ in werte), str(werte))


def armee_vip():
    """VIP schuetzen: er geht zu seinem Ziel, die Wache im Ring um ihn."""
    print("\n-- Armee: VIP zum Ziel bringen (40 Mann, 600 px)")
    from dustfront.armee import Befehl
    werte = []
    for seed in ARMEE_SEEDS:
        tm, a, mitte = _armee_szene(seed)
        vip = tm.bot_setzen(mitte + pygame.Vector2(30, 0), 0, {"team": 0, "hirn": "goap"})
        vip.unverwundbar = 1e9
        ziel = None
        rnd = random.Random(seed)
        for _v in range(400):
            p = mitte + pygame.Vector2(rnd.uniform(500, 650), 0).rotate(rnd.uniform(0, 360))
            if tm.welt.frei(p, 14, 0) and tm.welt.wege.gebiet_bei(0, p) == tm.welt.wege.gebiet_bei(0, mitte):
                ziel = p
                break
        b = a.befehl_geben(Befehl("vip", vip.pos, 0, vip=vip, ziel=ziel))
        zeit = None
        nah = []
        for i in range(int(90.0 / DT)):
            tm.schritt(DT)
            if i % 120 == 0 and tm.welt.zeit > 10.0:
                wache = [m for z in a.zuege if z.befehl is b for m in z.leute()]
                if wache:
                    nah.append(sum(1 for m in wache if m.pos.distance_to(vip.pos) < 150) / float(len(wache)))
            if b.fertig:
                zeit = tm.welt.zeit
                break
        werte.append((None if zeit is None else round(zeit), round(sum(nah) / max(1, len(nah)), 2)))
        tm.verlassen()
    print("   (Sekunden bis zum Ziel, Anteil der Wache unter 150 px)", werte)
    pruef("VIP: er kommt an (unter 90 s), und die Wache bleibt um ihn (im Schnitt ueber 60 Prozent nah)",
          all(t_ is not None and n_ > 0.6 for t_, n_ in werte), str(werte))


def armee_verteidigen():
    """Verteidigen: Abschnitte am Rand, nach aussen. Kommt der Gegner an
    einer Seite mit Uebermacht, geht die Reserve dorthin."""
    print("\n-- Armee: Verteidigen (40 Mann, Radius 360 px), Uebermacht an einer Seite")
    from dustfront.armee import Befehl
    werte = []
    for seed in ARMEE_SEEDS:
        tm, a, mitte = _armee_szene(seed)
        b = a.befehl_geben(Befehl("verteidigen", mitte, 0, radius=360))
        for i in range(int(25.0 / DT)):
            tm.schritt(DT)
        aussen = []
        for z in a.zuege:
            for t in z.trupps:
                if t is z.reserve:
                    continue
                for m in t.lebende():
                    q = t.stellung(m)
                    bl = t.blicke.get(m.nummer)
                    if q is not None and bl is not None:
                        r = q - mitte
                        aussen.append(r.length() > 360 * 0.6 and (bl - q).dot(r) > 0)
        anteil = sum(aussen) / float(max(1, len(aussen)))
        # Uebermacht an einer Seite (unverwundbar, sie bleiben stehen).
        rnd = random.Random(seed)
        seite = rnd.uniform(0, 360)
        for i in range(12):
            for _v in range(100):
                p = mitte + pygame.Vector2(430 + rnd.uniform(0, 80), 0).rotate(seite + rnd.uniform(-20, 20))
                if tm.welt.frei(p, 12, 0):
                    break
            g = tm.puppe_setzen(p, 0, {"team": 1, "leben": 1.0})
            g.unverwundbar = 1e9
        reserve = None
        for i in range(int(40.0 / DT)):
            tm.schritt(DT)
            if any("RESERVE VERSTÄRKT" in t_ for _z, t_ in a.texte):
                reserve = tm.welt.zeit - 25.0
                break
        werte.append((round(anteil, 2), None if reserve is None else round(reserve)))
        tm.verlassen()
    print("   (Anteil am Rand und nach aussen, Sekunden bis die Reserve geht)", werte)
    pruef("Verteidigen: die vorderen Trupps stehen am Rand und schauen nach aussen (ueber 80 Prozent)",
          all(a_ > 0.8 for a_, _r in werte), str(werte))
    pruef("... unter Uebermacht an einer Seite geht die Reserve dorthin (unter 40 s)",
          all(r_ is not None for _a, r_ in werte), str(werte))


def _armeen_gegeneinander(modi):
    """Zwei Armeen (je 40) im Modus MENSCH gegeneinander, zwei Seeds:
    Zustaende der Seelen und Verluste je Lauf."""
    from dustfront.armee import Befehl
    werte = {}
    for modus in modi:
        werte[modus] = []
        for seed in ARMEE_SEEDS[:2]:
            tm = neu(seed)
            tx, ty, v = W.flaeche(tm, random.Random(seed), 24, 16)
            mitte = v(12, 8)
            rot = tm.armee_setzen(mitte + pygame.Vector2(-650, 0), 0, {"armee_groesse": 40, "team": 0,
                                                                       "armee_modus": modus})
            blau = tm.armee_setzen(mitte + pygame.Vector2(650, 0), 0, {"armee_groesse": 40, "team": 1,
                                                                       "armee_modus": modus})
            rot.befehl_geben(Befehl("kampf", mitte, 0, angreifen=True))
            blau.befehl_geben(Befehl("verteidigen", mitte + pygame.Vector2(550, 0), 0, radius=320))
            zustaende = set()
            for i in range(int(50.0 / DT)):
                tm.schritt(DT)
                if i % 60 == 0:
                    for m in list(tm.kaempfer.values()):
                        s = getattr(getattr(m, "hirn", None), "seele", None)
                        if s is not None and s.zustand != "dabei":
                            zustaende.add(s.zustand)
                    # Beide haben Verluste, und einer hat gezoegert: mehr wird
                    # nicht gefragt, und beides nimmt niemand mehr zurueck.
                    if zustaende and rot.staerke() < 38 and blau.staerke() < 38:
                        break
            verluste = (38 - rot.staerke(), 38 - blau.staerke())
            werte[modus].append((sorted(zustaende), verluste))
            tm.verlassen()
    return werte


def armee_menschen():
    """Zwei Armeen im Modus MENSCH gegeneinander: sie kaempfen - und es gibt
    Menschen, die zoegern, verweigern, in Panik geraten oder gehen."""
    print("\n-- Armeen MENSCH gegen MENSCH (je 40)")
    werte = _armeen_gegeneinander(("mensch",))
    print("   MENSCH (Zustaende, Verluste rot/blau):", werte["mensch"])
    pruef("Armeen kaempfen gegeneinander: beide Seiten haben Verluste (jeder Lauf, MENSCH)",
          all(v_[0] > 0 and v_[1] > 0 for _z, v_ in werte["mensch"]), str(werte))
    pruef("MENSCH: es gibt Menschen, die zoegern, verweigern, in Panik geraten, erstarren oder gehen (jeder Lauf)",
          all(z_ for z_, _v in werte["mensch"]), str(werte["mensch"]))


def armee_schlacht():
    """Gemeldet (0.34.206): "Die Einheiten in der Armee bilden immer noch
    diese dummen Fronten ... Pathfinding-Fehler, da gibt es wirklich
    extrem viele von." Zwei Armeen greifen sich an. Gemessen mit 0.34.205
    (STAUBTAL und SCHNEEFELD, sechs Laeufe): 35 Prozent der Maenner im
    Kampf mit drei Kameraden in 50 px, und 51 hingen fest - wollten
    laufen und kamen 1,5 s nicht voran, meist zwei aus verschiedenen
    Trupps, die an dieselbe Stelle einer Kiste wollten. Mit 0.34.206 24
    Prozent und 10.

    In denselben Laeufen (seit 0.34.238, vorher eine eigene Szene mit den
    gleichen Armeen): im Modus PERFEKT zoegert, verweigert und geht keine
    Seele, und beide Seiten haben Verluste."""
    print("\n-- Armee gegen Armee (je 40): keine Knaeuel, keiner haengt fest")
    from dustfront.armee import Befehl
    werte, perfekt = [], []
    for seed in ARMEE_SEEDS[:2]:
        tm = neu(seed)
        tx, ty, v = W.flaeche(tm, random.Random(seed), 24, 16)
        mitte = v(12, 8)
        rot = tm.armee_setzen(mitte + pygame.Vector2(-650, 0), 0, {"armee_groesse": 40, "team": 0,
                                                                   "armee_modus": "perfekt"})
        blau = tm.armee_setzen(mitte + pygame.Vector2(650, 0), 0, {"armee_groesse": 40, "team": 1,
                                                                   "armee_modus": "perfekt"})
        rot.befehl_geben(Befehl("kampf", mitte, 0, angreifen=True))
        blau.befehl_geben(Befehl("kampf", mitte, 0, angreifen=True))
        z = {"klumpen": 0, "proben": 0, "haenger": 0, "i": 0}
        spur, drueckt, seelen = {}, set(), set()

        def messen(tm=tm, z=z, spur=spur, drueckt=drueckt, seelen=seelen):
            z["i"] += 1
            if z["i"] % 12:
                return
            if z["i"] % 60 == 0:
                for m in tm.kaempfer.values():
                    s = getattr(getattr(m, "hirn", None), "seele", None)
                    if s is not None and s.zustand != "dabei":
                        seelen.add(s.zustand)
            leute = [o for o in tm.kaempfer.values() if o.lebt and not getattr(o, "im_fahrzeug", False)
                     and not getattr(o, "am_boden", False) and o is not getattr(tm, "ich", None)]
            for o in leute:
                will = pygame.Vector2(o.will).length() if getattr(o, "will", None) is not None else 0.0
                h = spur.setdefault(o.nummer, [])
                h.append((tm.welt.zeit, pygame.Vector2(o.pos), will))
                while h and tm.welt.zeit - h[0][0] > 1.5:
                    h.pop(0)
                weg = sum(a_[1].distance_to(b_[1]) for a_, b_ in zip(h, h[1:]))
                if len(h) >= 14 and weg < 6.0 and sum(1 for x in h if x[2] > 0.3) >= 0.85 * len(h):
                    if o.nummer not in drueckt:
                        z["haenger"] += 1
                        drueckt.add(o.nummer)
                else:
                    drueckt.discard(o.nummer)
            if z["i"] % 60:
                return
            for o in leute:
                t = getattr(o.hirn, "trupp", None)
                if t is None or t.front is None:
                    continue
                z["proben"] += 1
                if sum(1 for x in leute if x is not o and x.team == o.team
                       and x.pos.distance_to(o.pos) < 50.0) >= 3:
                    z["klumpen"] += 1

        laufen(tm, 45.0, messen)
        werte.append((round(z["klumpen"] / max(1, z["proben"]), 2), z["haenger"], z["proben"]))
        perfekt.append((sorted(seelen), (38 - rot.staerke(), 38 - blau.staerke())))
        tm.verlassen()
    print("   (Anteil im Knaeuel, Haenger, Proben)", werte)
    print("   PERFEKT (Zustaende, Verluste rot/blau):", perfekt)
    pruef("Armeen kaempfen gegeneinander: beide Seiten haben Verluste (jeder Lauf, PERFEKT)",
          all(v_[0] > 0 and v_[1] > 0 for _z, v_ in perfekt), str(perfekt))
    pruef("PERFEKT: keine Seele, nichts davon", all(not z_ for z_, _v in perfekt), str(perfekt))
    pruef("Im Kampf hoechstens 30 Prozent mit drei Kameraden in 50 px (0.34.205: 35 Prozent)",
          all(p_ > 100 and k_ <= 0.30 for k_, _h, p_ in werte), str(werte))
    pruef("... und hoechstens 6 haengen fest je Lauf (0.34.205: 51 in sechs Laeufen)",
          all(h_ <= 6 for _k, h_, _p in werte), str(werte))


def luft_beschuss():
    """Seit 0.34.196 (gemeldet: "fuer Bots scheinbar unmoeglich, auf fliegende
    Einheiten zu schiessen"): Bots zu Fuss zielen auf das Bild des Helis in
    der Hoehe, nicht auf seinen Schatten - und treffen ihn."""
    print("\n-- Bots zu Fuss gegen einen fliegenden Kampfheli")
    for seed in (61, 62, 63):
        tm = neu(seed)
        tx, ty, v = W.flaeche(tm, random.Random(seed), 30, 16)
        tm.nachschub_setzen("kampfheli", v(22, 4), {"team": 1, "bots_kampfheli": 1})
        laufen(tm, 5.0)
        heli = next((b for b in tm.fahrzeuge if b.art == "kampfheli"), None)
        if heli is None or not heli.in_der_luft:
            pruef("Seed %d: der Kampfheli fliegt" % seed, False)
            tm.verlassen()
            continue
        # Ueber die Flaeche gesetzt (er schwebt nach dem Start, wohin er will)
        # und die Bots ein paar Schritte daneben.
        heli.pos.update(v(20, 4))
        heli.vorher.update(heli.pos)
        fuss = [tm.bot_setzen(v(8 + i * 2, 12), 0, {"team": 0, "waffe": w})
                for i, w in enumerate(("sturm", "lmg", "repetierer", "scharf", "sturm"))]
        for k in fuss:
            k.leben = k.max_leben = 5000
        vorher = heli.leben
        # Wie schnell sie sich drehen (seit 0.34.201, gemeldet: Einheiten, die
        # auf den Heli zielen, "drehen sich hin und her oder die ganze Zeit um
        # sich rum"). Gemessen vorher 1100 bis 2300 Grad je Sekunde im Mittel.
        dreh = {k.nummer: [0.0, k.winkel] for k in fuss}

        def je():
            for k in fuss:
                d_ = dreh[k.nummer]
                d_[0] += abs((k.winkel - d_[1] + 180.0) % 360.0 - 180.0)
                d_[1] = k.winkel
        laufen(tm, 10.0, je)
        tm.verlassen()
        pruef("Seed %d: fuenf Bots zu Fuss setzen dem Heli in 10 s zu" % seed,
              heli.kaputt or vorher - heli.leben > 100.0,
              "Leben %.0f -> %.0f" % (vorher, heli.leben))
        mittel = max(d_[0] for d_ in dreh.values()) / 10.0
        pruef("Seed %d: ... und drehen sich dabei ruhig (im Mittel unter 200 Grad je Sekunde)" % seed,
              mittel < 200.0, "%.0f Grad/s" % mittel)


def tragschrauber_jagd():
    """Seit 0.34.196 (gemeldet: die Tragschrauber "fliegen die ganze Zeit
    Kreise um den grossen Kampfheli"): der Bot im Tragschrauber sucht sich
    Gegner am Boden, fliegt hin und wirft seine Bomben."""
    print("\n-- Der Tragschrauber-Bot jagt Gegner am Boden")
    for seed in (64, 65, 66):
        tm = neu(seed)
        tx, ty, v = W.flaeche(tm, random.Random(seed), 30, 16)
        tm.nachschub_setzen("kampfheli", v(4, 4), {"team": 1, "bots_kampfheli": 2})
        tm.nachschub_setzen("tragschrauber", v(4, 12), {"team": 1, "bots_tragschrauber": 1})
        feinde = [tm.bot_setzen(v(24 + i, 6 + i * 2), 0, {"team": 0, "waffe": "sturm"}) for i in range(4)]
        for k in feinde:
            k.leben = k.max_leben = 3000
        zahl = {"nah": 9999.0, "bombe": False}

        def messen(tm=tm, feinde=feinde, zahl=zahl):
            ts = next((b for b in tm.fahrzeuge if b.art == "tragschrauber"), None)
            if ts is None or ts.kaputt:
                return
            zahl["nah"] = min(zahl["nah"], min(f.pos.distance_to(ts.pos) for f in feinde))
            if ts.bomben < int(ts.werte["bomben"]) or getattr(ts, "bomben_fall", None):
                zahl["bombe"] = True
        laufen(tm, 25.0, messen)
        tm.verlassen()
        pruef("Seed %d: er fliegt zu den Gegnern und wirft eine Bombe" % seed,
              zahl["nah"] < 250.0 and zahl["bombe"], "naechster Abstand %.0f, Bombe %s" % (
                  zahl["nah"], zahl["bombe"]))


def luft_ohne_stillstand():
    """Seit 0.34.214 (gemeldet: "tragschrauber und helis sind oft noch so
    stuck oder bewegen sich nicht. und tragschrauber sollen eigentlich gar
    nicht hovern koennen"). Ohne Front flogen alle Flieger zur Mitte der
    Karte: die Kampfhelis schwebten dort (vorher 0 px in 10 s), die
    Tragschrauber stiessen kreisend zusammen und bremsten bis fast zum Stand.
    Am Boden drehten zwei Nachbarn im Anlauf ineinander und hoben nie ab.
    Jetzt: sie suchen, ein Tragschrauber faellt nie unter sein Mindesttempo,
    und dicht nebeneinander stehende heben alle ab."""
    print("\n-- Flieger ohne Front: suchen, schweben nicht, heben alle ab")
    for seed in (67, 68, 69):
        tm = neu(seed)
        tx, ty, v = W.flaeche(tm, random.Random(seed), 30, 16)
        for x in (4, 9):
            tm.nachschub_setzen("kampfheli", v(x, 4), {"team": 0, "bots_kampfheli": 2})
        for x in (4, 6, 8):
            tm.nachschub_setzen("tragschrauber", v(x, 8), {"team": 0, "bots_tragschrauber": 1})
        # Drei am Boden, Seite an Seite (40 px) und gleich ausgerichtet.
        boden = [tm.fahrer_setzen(v(14, 13) + pygame.Vector2(i * 40, 0), 0,
                                  {"team": 0, "fahrzeug": "tragschrauber", "winkel": -90.0}).fahrzeug
                 for i in range(3)]
        z = {"t": 0.0, "schweb": 0.0, "weg": {}, "alt": {}, "auf": {}}

        def messen(tm=tm, z=z, boden=boden):
            z["t"] += DT
            for b in tm.fahrzeuge:
                if b.kaputt or b.art not in ("tragschrauber", "kampfheli"):
                    continue
                if b.art == "tragschrauber":
                    # Unter dem Mindesttempo nur gleich nach dem Abheben, und
                    # dann nie langsamer werdend.
                    vor = z["alt"].get(id(b))
                    if b.luft and not b.landen and vor is not None and b.flug_v < b.werte["flug_min"]:
                        z["schweb"] = max(z["schweb"], vor - b.flug_v)
                    z["alt"][id(b)] = b.flug_v if b.luft else None
                    if b in boden and b.luft and id(b) not in z["auf"]:
                        z["auf"][id(b)] = z["t"]
                elif z["t"] > 15.0:
                    a = z["alt"].get(id(b))
                    if a is not None:
                        z["weg"][id(b)] = z["weg"].get(id(b), 0.0) + a.distance_to(b.pos)
                    z["alt"][id(b)] = pygame.Vector2(b.pos)
        laufen(tm, 25.0, messen)
        tm.verlassen()
        pruef("Seed %d: die Kampfhelis bewegen sich (je > 400 px in 10 s)" % seed,
              len(z["weg"]) == 2 and min(z["weg"].values()) > 400.0,
              str([round(w_) for w_ in z["weg"].values()]))
        pruef("Seed %d: kein Tragschrauber schwebt (unter seinem Mindesttempo nie langsamer)" % seed,
              z["schweb"] <= 0.01, "%.1f px/s langsamer" % z["schweb"])
        pruef("Seed %d: die drei am Boden heben alle ab (in 20 s)" % seed,
              len(z["auf"]) == 3 and max(z["auf"].values()) < 20.0,
              str(sorted(round(t_, 1) for t_ in z["auf"].values())))

def zielen_quer():
    """Gemeldet (0.34.207): "schiessen sie mehrere Salven lang, waehrend der
    Gegner sich bewegt, immer um einen perfekten Abstand neben ihnen. Das hat
    nichts mit Ungenauigkeit zu tun." Der Fehler lag immer auf einem Kreis
    gleicher Laenge, und auf ein bewegtes Ziel hielt nur das Scharfschuetzen-
    gewehr vor - die Kugeln lagen Salve um Salve gleich weit dahinter.
    Gemessen (Sturmgewehr, 250 px, 6 Seeds): quer mit 100 px/s vorher 13 %
    Treffer, danach 21 %; im Stand vorher 35 %, danach 32 % - fair bleibt
    es, nur das Danebenschiessen sieht nicht mehr gewollt aus."""
    print("\n-- Zielen: auf ein quer laufendes Ziel nicht Salven lang gleich weit daneben")

    def lauf(tempo, seed, sek=15.0):
        von_vorn(seed)
        tm = TM.Testmodus(app, karte="staubtal_offen")
        ENT.RND.seed(seed)
        tm._bot_rnd.seed(seed)
        e = tm.welt.ebene(0)
        for ty in range(1, e.hoehe - 1):
            for tx in range(1, e.breite - 1):
                e.setzen(tx, ty, K.BODEN)
        tm.welt._raster_bauen()
        m = pygame.Vector2(e.breite, e.hoehe) * K.TILE / 2
        b = tm.bot_setzen(m, 0, {"team": 1, "anzahl": 1, "waffe": "sturm"})
        b = b[0] if isinstance(b, list) else b
        p = tm.puppe_setzen(m + pygame.Vector2(250, 0), 0, {"team": 0, "waffe_figur": "sturm"})
        bpos = pygame.Vector2(b.pos)
        y0 = p.pos.y
        t = 0.0
        while t < sek:
            if tempo > 0:
                phase = (t * tempo) % 480.0
                p.pos.update(m.x + 250, y0 - 120 + (phase if phase < 240 else 480 - phase))
                p.tempo = pygame.Vector2(0, (1 if phase < 240 else -1) * tempo)
            p.leben = getattr(p, "max_leben", 100.0)
            b.pos.update(bpos)
            tm.schritt(DT)
            t += DT
        s, h = b.zaehler.get("schuesse", 0), b.zaehler.get("treffer", 0)
        tm.verlassen()
        return s, h

    quoten = {}
    for tempo in (0, 100):
        S = H = 0
        for seed in (1, 2, 3, 4):
            s, h = lauf(tempo, seed)
            S += s
            H += h
        quoten[tempo] = H / max(1, S)
    pruef("Quer mit 100 px/s trifft er wenigstens 17 von 100 Schuessen (vorher 13)",
          quoten[100] >= 0.17, "%.2f" % quoten[100])
    pruef("... im Stand nicht oefter als vorher (hoechstens 38 von 100)",
          quoten[0] <= 0.38, "%.2f" % quoten[0])


def zange():
    """Gewuenscht (0.34.207): "mehr zusammen agieren und mit ihrem Trupp von
    mehreren Seiten stuermen". Vier Bots wissen, wo einer steckt: ab drei
    sammelt sich jeder Zweite an einem zweiten verdeckten Punkt auf einer
    anderen Seite, und auf REIN kommen sie von beiden Seiten. Vorher kamen
    alle von einer Seite (Spreizung unter 20 Grad)."""
    print("\n-- Sturm in der Zange: von zwei Seiten")
    from dustfront.mehrspieler import Gefecht
    from dustfront import netz
    from dustfront import bottaktik as BT
    from dustfront.world import freier_punkt
    zangen, spreiz = 0, []
    for seed in (1, 3, 5, 6, 7):
        von_vorn(seed)
        ENT.RND.seed(seed)
        w = Gefecht(app, "WIRT", gastgeber=netz.Gastgeber(47470 + seed), modus="team",
                    karte="staubtal", seed=seed, regeln={"bots_t0": 0, "bots_t1": 4})
        ich = w.ich
        trupp = [b for b in w._bots() if b.team != ich.team]
        rnd = random.Random(seed)
        plan = None
        for _ in range(300):
            ort = freier_punkt(w.welt, 0, rnd)
            s = trupp[0].hirn.sammelpunkt(ort, 0)
            if s is None:
                continue
            ich.pos.update(ort)
            ich.ebene = 0
            for i, b in enumerate(trupp):
                b.pos.update(s + pygame.Vector2(20 * i, 0))
                b.vorher.update(b.pos)
                b.ebene = 0
                b.hirn.neues_leben()
                b.hirn.gesehen[ich] = (pygame.Vector2(ort), 0, w.welt.zeit)
            w._sturm_pause = {}
            w._sturm_takt = 0.0
            BT.stuerme_fuehren(w, DT)
            if w._stuerme:
                plan = w._stuerme[0]
                break
        if plan is None or plan.get("zange") is None:
            w.verlassen()
            continue
        zangen += 1
        nahe = {}
        for _ in range(int(20.0 / DT)):
            ich.pos.update(plan["ziel"])
            ich.leben = ich.max_leben
            ich.lebt = True
            w.schritt(DT)
            if plan["phase"] == "rein" or plan.get("aus"):
                for b in plan["alle"]:
                    if b.nummer not in nahe and (b.hirn.ziel is ich or b.pos.distance_to(plan["ziel"]) < 60):
                        nahe[b.nummer] = (b.pos - plan["ziel"]).angle_to(plan["sammel"] - plan["ziel"])
        ws = sorted((x + 180.0) % 360.0 - 180.0 for x in nahe.values())
        spreiz.append(ws[-1] - ws[0] if len(ws) > 1 else 0.0)
        w.verlassen()
    pruef("In wenigstens drei von fuenf Szenen sammelt sich der Sturm in der Zange",
          zangen >= 3, str(zangen))
    pruef("... und in den meisten kommen sie von Seiten wenigstens 60 Grad auseinander",
          sum(1 for x in spreiz if x >= 60.0) * 2 > len(spreiz), str([round(x) for x in spreiz]))


def _szenen_teil(nr, von=4):
    """Ein Viertel aller Zwischensequenzen (seit 0.34.225) von vorn bis hinten:
    jede laeuft ohne Fehler durch, dauert so lange, wie sie sagt, zeigt etwas,
    das sich bewegt, und kein Text ragt aus dem Bild."""
    from dustfront import sequenz as S
    from dustfront.font import SCHRIFT
    S.laden()
    kaputt, laenge, still, raus = [], [], [], []
    texte = []
    echt = SCHRIFT.zeichnen

    def mitlesen(ziel, text, x, y, farbe=None, skala=1, abstand=None, *rest, **kw):
        art = kw.get("ausrichtung", rest[0] if rest else "links")
        b = SCHRIFT.breite(str(text), skala, abstand) if abstand is not None else SCHRIFT.breite(str(text), skala)
        links = x - b if art == "rechts" else x - b // 2 if art == "mitte" else x
        texte.append((str(text), links, links + b, ziel.get_width()))
        if abstand is not None:
            return echt(ziel, text, x, y, farbe, skala, abstand, *rest, **kw)
        return echt(ziel, text, x, y, farbe, skala, *rest, **kw)

    flaeche = pygame.Surface((K.GAME_W, K.GAME_H))
    for kennung in sorted(S.SZENEN)[nr::von]:
        d = S.SZENEN[kennung]
        a = S.Abspieler(app, [kennung], None, saat=11)
        bilder, t = [], 0.0
        try:
            a.zeichnen(flaeche, 1.0)
            a.schritt(DT)
            SCHRIFT.zeichnen = mitlesen
            naechstes = 0.8
            while not a.fertig and t < d.dauer + 8.0:
                a.schritt(DT)
                t += DT
                if t >= naechstes and not a.fertig:
                    naechstes += 1.3
                    texte.clear()
                    a.zeichnen(flaeche, 1.0)
                    raus += [(kennung, x[0]) for x in texte if x[3] == K.GAME_W and (x[1] < 0 or x[2] > K.GAME_W)]
                    klein = pygame.transform.scale(flaeche.subsurface((0, 45, K.GAME_W, 265)), (64, 27))
                    bilder.append(bytes(pygame.image.tobytes(klein, "RGB")))
        except Exception as grund:                       # noqa: BLE001
            kaputt.append("%s bei %.1f s: %r" % (kennung, t, grund))
        finally:
            SCHRIFT.__dict__.pop("zeichnen", None)
            a.abbrechen()
        if abs(t - d.dauer) > 1.0:
            laenge.append("%s %.1f statt %.1f" % (kennung, t, d.dauer))
        # "Zeigt etwas": wenigstens drei verschiedene Bilder und keines fast leer.
        bunt = max([len({b[i:i + 3] for i in range(0, len(b), 3)}) for b in bilder] or [0])
        if len(set(bilder)) < 3 or bunt < 24:
            still.append("%s (%d Bilder, %d Farben)" % (kennung, len(set(bilder)), bunt))
    pruef("Szenen, Teil %d: jede laeuft ohne Fehler bis zum Ende" % (nr + 1), not kaputt, str(kaputt))
    pruef("... und dauert so lange, wie sie angibt (auf eine Sekunde)", not laenge, str(laenge))
    pruef("... es ist etwas zu sehen, und es bewegt sich", not still, str(still))
    pruef("... kein Text ragt aus dem Bild", not raus, str(sorted(set(raus))[:6]))


def szenen_1():
    _szenen_teil(0)


def szenen_2():
    _szenen_teil(1)


def szenen_3():
    _szenen_teil(2)


def szenen_4():
    _szenen_teil(3)


TEILE = [nach_der_schlacht, kein_fehlfeuer, deckung_dicht, abschnitte, bergen, feuerschutz, mauern,
         beobachtete_gefechte, marsch, grosse_trupps, gefahren,
         panzer_bot, schreiter_bot, mechs_bot, durchs_loch, sniper_finden, sniper_anlegen, mg_niederhalten_weit, spuren, feuer_umweg, fahrzeug_bots, vorstoss, fallschirmjaeger, truppenkapsel, napalm, front, verteilung, ausweichen, kolonne,
         krad_zu_zweit, panzerbuechse_schuetze, besatzung, einweg_erfassen,
         armee_raeumen, armee_kolonne, armee_vip, armee_verteidigen, armee_menschen, armee_schlacht,
         denktakt,
         ueberfall_marsch, ueberfall_hinterhalt, ueberfall_sperre_falle, ueberfall_kapern, ueberfall_luft_igel,
         zielen_quer, zange, szenen_1, szenen_2, szenen_3, szenen_4,
         luft_beschuss, tragschrauber_jagd, luft_ohne_stillstand]
#
# Ohne Angabe laufen die Szenen seit 0.34.94 gleichzeitig, je eine in einem
# eigenen Prozess, so viele wie Kerne da sind (hoechstens TEILE). Jede
# Szene setzt ihren Zufall selbst (neu(seed)), haengt also nicht davon ab,
# was vorher lief - das Ergebnis ist dasselbe wie nacheinander, nur in
# einem Drittel der Zeit. --seriell laesst sie wie frueher nacheinander
# laufen (zum Vergleichen, oder wo es nur einen Kern gibt).


# Die laengsten Szenen zuerst (seit 0.34.207): sonst startete eine lange
# Szene, die hinten in TEILE steht, erst, wenn die anderen fertig waren, und
# lief dann allein auf einem Kern weiter, waehrend die anderen Kerne nichts
# taten. Wie lange jede dauert, merkt sich der letzte Lauf in DAUER_DATEI
# (nicht im Repo); ohne sie gilt die Reihenfolge von TEILE.
DAUER_DATEI = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".verhalten_dauer.json")


def _dauern_lesen() -> dict:
    import json
    try:
        with open(DAUER_DATEI, encoding="utf-8") as f:
            d = json.load(f)
        return {str(k): float(v) for k, v in d.items()}
    except (OSError, ValueError, TypeError, AttributeError):
        return {}


def _dauern_schreiben(dauer: dict) -> None:
    import json
    try:
        with open(DAUER_DATEI, "w", encoding="utf-8") as f:
            json.dump({k: round(v, 1) for k, v in dauer.items()}, f, indent=0, sort_keys=True)
    except OSError:
        pass


def _alle_gleichzeitig():
    import ast
    import subprocess
    from concurrent.futures import ThreadPoolExecutor

    alt = _dauern_lesen()
    # Unbekannte (neue) Szenen zuerst: sie koennten die laengsten sein.
    umgebung = dict(os.environ, PYTHONHASHSEED=str(SAAT))
    gewaehlt = [tl for tl in TEILE if not NUR or tl.__name__ in NUR]
    reihe = sorted(gewaehlt, key=lambda tl: -alt.get(tl.__name__, 1e9))
    dauer = {}

    def eine(teil):
        anfang = time.time()
        lauf = subprocess.run([sys.executable, os.path.abspath(__file__), "--kind", "--saat", str(SAAT),
                               teil.__name__], capture_output=True, text=True, env=umgebung)
        dauer[teil.__name__] = time.time() - anfang
        text = lauf.stdout
        fehler = []
        for zeile in reversed(text.splitlines()):
            if zeile.startswith("FEHLER:"):
                rest = zeile[len("FEHLER:"):].strip()
                fehler = [] if rest == "keine" else ast.literal_eval(rest)
                break
        else:
            fehler = ["%s: abgebrochen (Rueckgabe %s)" % (teil.__name__, lauf.returncode)]
            text += lauf.stderr[-2000:]
        return text, fehler

    anfang = time.time()
    with ThreadPoolExecutor(max_workers=max(1, min(len(gewaehlt), os.cpu_count() or 1))) as pool:
        ergebnisse = dict(zip(reihe, pool.map(eine, reihe)))
    _dauern_schreiben(dict(alt, **dauer))
    # Ausgegeben wird in der Reihenfolge von TEILE, wie immer.
    for teil in gewaehlt:
        text, fehler = ergebnisse[teil]
        # Nur die Pruefungen der Szene, nicht ihr eigenes Schlusswort.
        print("\n".join(z for z in text.splitlines()
                        if not z.startswith("FEHLER:") and not z.startswith("pygame")).rstrip())
        fails.extend(fehler)
    lang = sorted(dauer.items(), key=lambda x: -x[1])[:8]
    print("\nDAUER: %.0f s gesamt; am laengsten: %s" % (
        time.time() - anfang, ", ".join("%s %.0f s" % (n, d) for n, d in lang)))


NUR = [a for i, a in enumerate(sys.argv[1:], 1) if not a.startswith("--") and sys.argv[i - 1] != "--saat"]
if "--liste" in sys.argv:
    print("\n".join(tl.__name__ for tl in TEILE))
    sys.exit(0)
fremd = sorted(set(NUR) - {tl.__name__ for tl in TEILE})
if fremd:
    # Ein Tippfehler darf nicht wie "keine Fehler" aussehen.
    sys.exit("Unbekannte Szenen: %s (--liste zeigt alle)" % ", ".join(fremd))
if "--kind" not in sys.argv and "--seriell" not in sys.argv:
    _alle_gleichzeitig()
else:
    for teil in TEILE:
        if not NUR or teil.__name__ in NUR:
            teil()
print()
print("FEHLER:", fails or "keine")
pygame.quit()
sys.exit(1 if fails else 0)
