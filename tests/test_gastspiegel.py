# -*- coding: utf-8 -*-
"""Gastspiegel ueber das ganze Spiel: Gastgeber und Gast nebeneinander.

Die Faelle kommen aus den Tabellen des Spiels (K.MODI, die Karten, K.WAFFEN,
K.KLASSEN, fahrzeug.ARTEN, testmodus.eintraege): was neu dazukommt, wird ohne
weiteres Zutun mitgeprueft. Drei Sorten:

* runde:<spielart>:<karte>  - eine Runde mit Bots, beide Menschen druecken
  zufaellige Tasten (aus der Saat, also wiederholbar)
* ding:<eintrag>            - alles aus dem Spawner, vor den Gast gestellt
* rolle:<was>:<name>        - dieselbe Handlung einmal als Gastgeber und
  einmal als Gast: Texte, Klaenge und Effekte muessen dieselben sein

    python tests/test_gastspiegel.py                 kurz (vor jeder Version)
    python tests/test_gastspiegel.py --lang          alle Karten, drei Saaten
    python tests/test_gastspiegel.py --nur rolle:wagen --bilder ORDNER
    python tests/test_gastspiegel.py --liste         nur die Faelle zeigen

--nur nimmt mehrere Muster, mit Komma getrennt.
Weitere Schalter: --saat N, --kerne N, --json DATEI (alle Funde).
"""

from __future__ import annotations

import argparse
import json
import multiprocessing
import os
import random
import re
import sys
import time
import traceback
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
# SDL faengt sonst SIGTERM ab: der Pool konnte seine Prozesse am Ende nicht
# beenden und wartete ewig, wenn einer noch lebte (seit 0.34.237).
os.environ.setdefault("SDL_NO_SIGNAL_HANDLERS", "1")
os.environ["DUSTFRONT_OHNE_LADEN"] = "1"
WURZEL = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(WURZEL), str(WURZEL / "tests")]

import pygame  # noqa: E402

from dustfront import config as K  # noqa: E402
from dustfront import fahrzeug as F  # noqa: E402
from dustfront import testmodus as T  # noqa: E402
from dustfront import world as W  # noqa: E402

TASTEN = ("vor", "zurueck", "links", "rechts", "feuer", "zweit", "dash", "nutzen", "nachladen", "heilen",
          "waffe_zuletzt", "waffe1", "waffe3", "waffe5", "waffe6", "feuermodus", "nahkampf", "granate",
          "faehigkeit", "werkzeug", "markieren", "ebenen")
_APP = None


def app():
    global _APP
    if _APP is None:
        from dustfront.core import App
        _APP = App("test", None, headless=True)
        _APP.opt["zwischensequenzen"] = "aus"
        _APP.opt["eigene_standardrunde"] = {}
    return _APP


def karten(modus: str) -> list:
    from dustfront import regeln as R
    feld = next(f for f in R.FELDER if f.schluessel == "karte")
    return [k for k in feld.werte(dict(R.vorgabe(modus=modus), modus=modus)) if k]


def faelle(lang: bool) -> list:
    raus = []
    for m in K.MODI:
        if m == "lobby":
            continue
        ks = karten(m)
        for k in ks if lang else ks[:1]:
            raus.append("runde:%s:%s" % (m, k))
    raus += ["ding:%s" % e.name for e in T.eintraege()]
    raus += ["rolle:waffe:%s" % w for w in K.WAFFEN]
    raus += ["rolle:klasse:%s" % k for k in K.KLASSEN]
    raus += ["rolle:wagen:%s" % a for a in F.ARTEN]
    raus.append("rolle:laufen:")
    return raus


# Eintraege des Spawners, die am Testmodus haengen und die ein Gast nie sieht.
# Klaenge, Effekte und Stand werden trotzdem verglichen, nur nicht das Bild.
OHNE_BILD = {
    "WASSER": "malt Kacheln in die eigene Karte",
    "EROBERUNGSPUNKT": "schaltet die Front auf einer Karte ohne Front ein - echt in runde:schlacht",
    "STELLUNG: FEINDLANDUNG": "eine Landung ohne die Spielart STELLUNG - echt in runde:stellung",
}


# ── Die drei Sorten ──────────────────────────────────────────────────

def runde(name: str, saat: int, sek: float, bilder) -> dict:
    import gastspiegel as GS
    _, modus, karte = name.split(":")
    s = GS.Spiegel(app(), modus, karte=karte, seed=saat, name=name, regeln={"bots": 6})
    rnd = random.Random(saat)
    try:
        for i in range(int(sek)):
            for r in (s.wirt, s.gast):
                for t in TASTEN:
                    r.taste(t, rnd.random() < (0.45 if t in TASTEN[:5] else 0.15))
                r.app.eingabe.maus.update(rnd.randint(50, 590), rnd.randint(40, 320))
            s.laufen(1.0)
            if i % 4 == 3:
                s.standbild("t%d" % i, bilder)
        return s.auswerten()
    finally:
        s.verlassen()


def platz(welt, rnd, weit: float = 150.0):
    """Eine freie Stelle auf der untersten Ebene mit viel Platz ringsum."""
    e = welt.ebene(0)
    beste, wert = None, -1
    for _ in range(400):
        p = pygame.Vector2(rnd.uniform(400, e.pixel_breite - 400), rnd.uniform(400, e.pixel_hoehe - 400))
        if not welt.frei(p, 14.0, 0, True) or welt.wasser(p, 0):
            continue
        frei = 0
        for r in (0.35, 0.7, 1.0):
            for w in range(0, 360, 30):
                q = p + pygame.Vector2(weit * r, 0).rotate(w)
                frei += welt.frei(q, 20.0, 0, True) and not welt.wasser(q, 0)
        if frei > wert:
            beste, wert = p, frei
        if frei == 36:
            break
    return beste


def hinstellen(k, pos) -> None:
    k.pos.update(pos)
    k.vorher.update(pos)
    k.ebene = 0
    k.flug = 0.0


def ding(name: str, saat: int, sek: float, bilder) -> dict:
    import gastspiegel as GS
    eintrag = next(e for e in T.eintraege() if e.name == name[5:])
    s = GS.Spiegel(app(), "team", karte="staubtal", seed=saat, name=name, test=True)
    try:
        t = s.w
        k = s.wirt_von()
        ort = platz(t.welt, random.Random(saat))
        hinstellen(k, ort)
        t._geist.pos.update(ort + pygame.Vector2(0, 60))
        k.unverwundbar = 1e9
        s.laufen(0.6)
        s.gast.maus_auf(ort + pygame.Vector2(120, 0))
        t.spawnen(eintrag, ort + pygame.Vector2(120, -20), 0)
        s.testmodus_angleichen()
        for i in range(int(sek)):
            s.laufen(1.0)
            # Bewohner (Leute, Tiere) gibt es nur im Testmodus und in
            # Zwischenszenen, und die spielt jeder bei sich ab.
            if any(isinstance(w, T.Bewohner) for w in t.welt.wesen):
                continue
            if i in (0, 2, int(sek) - 1) and not any(eintrag.name.startswith(n) for n in OHNE_BILD):
                s.standbild("t%d" % i, bilder)
        return s.auswerten()
    finally:
        s.verlassen()


def _tippen(t, name, dauer=0.12):
    return [(t, name, True), (t + dauer, name, False)]


def ablauf(sorte: str, was: str) -> tuple:
    """(Dauer, [(Zeit, Taste, an)]) - was der Handelnde drueckt."""
    p = []
    if sorte == "waffe":
        for t in (0.3, 0.8, 1.3):
            p += _tippen(t, "feuer")
        p += [(1.9, "feuer", True), (3.4, "feuer", False)]
        p += [(3.7, "zweit", True), (4.1, "feuer", True), (4.4, "feuer", False), (4.9, "zweit", False)]
        p += _tippen(5.0, "feuermodus") + _tippen(5.4, "feuer", 0.5) + _tippen(6.2, "nachladen")
        p += _tippen(9.2, "waffe_zuletzt") + _tippen(9.8, "nahkampf") + _tippen(10.4, "waffe_zuletzt")
        return 11.5, p
    if sorte == "klasse":
        # Seit 0.34.264 nimmt C sie in die Hand (Blick bei 1.1 und 7.3), und
        # der Linksklick legt sie hin; bei 2.4 und 4.4 laeuft die Pause.
        p += _tippen(0.4, "faehigkeit", 0.3) + _tippen(1.3, "feuer", 0.3)
        p += _tippen(2.4, "faehigkeit", 0.5) + _tippen(4.4, "faehigkeit", 0.5)
        p += _tippen(6.0, "werkzeug") + _tippen(6.6, "faehigkeit", 0.3) + _tippen(7.6, "feuer", 0.3)
        p += _tippen(8.4, "werkzeug") + _tippen(9.0, "faehigkeit", 0.6) + _tippen(10.0, "zweit")
        p += _tippen(10.4, "granate", 0.4) + _tippen(11.2, "feuer", 0.4)
        return 13.0, p
    if sorte == "wagen":
        p += _tippen(0.3, "nutzen", 0.2)
        p += [(1.2, "vor", True), (2.4, "rechts", True), (3.0, "rechts", False), (4.6, "vor", False)]
        p += _tippen(3.6, "feuer") + [(4.0, "feuer", True), (5.6, "feuer", False)]
        # Der Wagen steht dann. Eine ganze Sekunde: der Schild des Bollwerks
        # war nach einer halben gerade erst oben, und "OBEN" stand so kurz da,
        # dass die Bilder des Gasts es verfehlten (seit 0.34.237).
        p += [(5.9, "zweit", True), (6.9, "zweit", False)]
        p += _tippen(7.0, "faehigkeit") + _tippen(7.6, "werkzeug") + _tippen(8.2, "feuermodus")
        p += [(8.6, "zurueck", True), (9.4, "zurueck", False)] + _tippen(9.8, "dash", 0.4)
        p += _tippen(11.2, "nutzen", 0.2)
        return 12.5, p
    p += [(0.3, "vor", True), (1.3, "vor", False)] + _tippen(1.6, "dash") + _tippen(2.2, "heilen", 0.3)
    p += _tippen(4.0, "granate", 0.4) + _tippen(5.2, "markieren") + _tippen(5.8, "ebenen", 0.4)
    p += _tippen(6.6, "nahkampf") + _tippen(7.2, "tracer") + _tippen(7.8, "waffe2") + _tippen(8.4, "waffe4")
    return 10.0, p


def _norm(text: str, ich: str) -> str:
    text = text.replace(ich, "<ICH>").replace("BESUCH" if ich == "WIRT" else "WIRT", "<DU>")
    return re.sub(r"\d+([.,]\d+)?", "#", text)


def rolle_einmal(name: str, saat: int, als_gast: bool, bilder):
    import gastspiegel as GS
    _, sorte, was = name.split(":")
    s = GS.Spiegel(app(), "team", karte="staubtal", seed=saat, name=name + (":gast" if als_gast else ":wirt"),
                   regeln={"bots": 0, "faehigkeiten": True, "schutz": False})
    try:
        w = s.w
        gk, wk = s.wirt_von(), w.ich
        ich, du = (gk, wk) if als_gast else (wk, gk)
        r = s.gast if als_gast else s.wirt
        ort = platz(w.welt, random.Random(saat))
        ziel = ort + pygame.Vector2(120, 0)
        # Zwei Mannschaften, der andere steht als Ziel da und haelt alles aus.
        for k, team in ((ich, 0), (du, 1)):
            w._team_setzen(k, team) if hasattr(w, "_team_setzen") else setattr(k, "team", team)
            k.fraktion = w._fraktion_fuer(k.nummer, team)
        hinstellen(ich, ort)
        hinstellen(du, ziel)
        if sorte == "waffe":
            w._waffe_geben(ich, was)
        elif sorte == "klasse":
            w.klasse_geben(ich, was)
        elif sorte == "wagen":
            w.fahrzeug_setzen(was, ort + pygame.Vector2(30, 0), 0, {"winkel": 90})
        # Ob ein voller Treffer toetet, haengt sonst an 0.1 s Aufladung mehr.
        du.max_leben = du.leben = 1000.0
        s.laufen(2.6)                    # der Name der neuen Waffe ist wieder weg
        s.beginnen()
        dauer, plan = ablauf(sorte, was)
        plan = sorted(plan)
        # 6.6: zweite Taste im Wagen (Zielfernrohr des Jagdpanzers).
        blicke = [1.1, 3.3, 4.6, 6.0, 6.6, 7.3, 8.5, 9.9, 11.0]
        texte: dict = {}
        beginn = s.uhr
        n = 0
        # Waffen, die heiss werden: der erste Schuss des langen Haltens
        # ueberhitzt sie, auf beiden Seiten. Von allein lag der Spiegellaser
        # genau auf der Grenze - ob vor dem zehnten Schuss noch ein Teil
        # abgekuehlt war, entschied eine Leitungslaenge, und Kuehlton und
        # KUEHLT kamen mal nur beim Gast (seit 0.34.237).
        heiss_ab = 1.7 if sorte == "waffe" and K.WAFFEN[was].get("kuehlt") else None
        while s.uhr < beginn + dauer:
            while plan and plan[0][0] <= s.uhr - beginn:
                _t, taste, an = plan.pop(0)
                r.taste(taste, an)
            if heiss_ab is not None and s.uhr - beginn >= heiss_ab:
                heiss_ab = None
                ich.magazin[was] = 1
            if sorte != "wagen":
                r.maus_auf(ziel)
                du.leben = du.max_leben
                if n % 10 == 0 and du.lebt:
                    hinstellen(du, ziel)
            else:
                r.app.eingabe.maus.update(480, 120)
            ich.leben = ich.max_leben
            if n == 40 and getattr(ich, "fahrzeug", None) is not None:
                ich.fahrzeug.leben *= 0.6         # die Konsole muss es beim Gast auch zeigen
            s.laufen(0.05)
            n += 1
            if als_gast and blicke and s.uhr - beginn >= blicke[0]:
                s.standbild("s%d" % round(blicke.pop(0) * 10), bilder)
        for t, m in r.alle_texte.items():
            t = _norm(t, "BESUCH" if als_gast else "WIRT")
            texte[t] = texte.get(t, 0) + m
        klang = {x for x, _l, _t in r.app.klaenge.liste}
        # Was in der Welt entsteht, wenn dieser Spieler handelt - ob es beim
        # Gast ankommt, prueft auswerten().
        wirkung = {x for z in (s.w.sp_wirkung, s.w.sp_gemeldet) for (_l, x) in z}
        funde = s.auswerten()
        return funde, texte, klang, wirkung
    finally:
        s.verlassen()


def rolle(name: str, saat: int, sek: float, bilder) -> dict:
    """Dasselbe einmal als Gastgeber und einmal als Gast. Was nur auf einer
    Seite vorkam, muss sich mit zwei weiteren Zufaellen wiederholen: der Gast
    handelt eine Leitungslaenge spaeter, und ob eine Kugel abprallt oder ein
    Splitter trifft, ist dann ein anderer Wurf."""
    funde, unterschiede = _rolle_vergleichen(name, saat, bilder)
    for noch in (1, 2):
        if not unterschiede:
            break
        weitere, wieder = _rolle_vergleichen(name, saat + 1000 * noch, None)
        unterschiede = {f: v for f, v in unterschiede.items() if f in wieder}
        for f, v in weitere.items():
            funde.setdefault(f, v)
    funde.update(unterschiede)
    return funde


def _rolle_vergleichen(name: str, saat: int, bilder) -> tuple:
    import gastspiegel as GS
    _f, wt, wk, ww = rolle_einmal(name, saat, False, None)
    funde, gt, gk, gw = rolle_einmal(name, saat, True, bilder)
    unterschiede = {}
    for art, a, b, erlaubt in (("rolle-text", set(wt), set(gt), GS.ERLAUBT_TEXT),
                               ("rolle-klang", wk, gk, GS.ERLAUBT_KLANG),
                               ("rolle-wirkung", ww, gw, GS.ERLAUBT_WIRKUNG)):
        for richtung, x in (("fehlt beim Gast", a - b), ("nur beim Gast", b - a)):
            for t in sorted(x):
                if t.strip() and not any(re.fullmatch(m, t) for m in erlaubt):
                    unterschiede[(art, "%s: %s" % (richtung, t))] = [1, name, 0.0]
    return dict(funde), unterschiede


def ein_fall(auftrag):
    name, saat, sek, bilder = auftrag
    t = time.time()
    try:
        funde = {"runde": runde, "ding": ding, "rolle": rolle}[name.split(":")[0]](name, saat, sek, bilder)
        funde = [[a, w, n, b, u] for (a, w), (n, b, u) in sorted(funde.items())]
    except Exception:
        funde = [["absturz", traceback.format_exc().strip().splitlines()[-1], 1,
                  traceback.format_exc()[-1500:], 0.0]]
    return name, saat, funde, time.time() - t


def _kerne() -> int:
    """Alle Kerne, ab sechs einer weniger: der bleibt dem, der daran sitzt.
    Bis 0.34.237 blieben immer zwei frei - auf vier Kernen die Haelfte."""
    n = os.cpu_count() or 1
    return n if n < 6 else n - 1


# Was am laengsten dauert, zuerst: sonst rechnet am Ende ein Kern allein an
# einem Wagen, und die anderen sind fertig.
LANGE_FAELLE = ("runde:ueberfall", "runde:schlacht", "rolle:wagen", "rolle:waffe", "rolle:")


def _zuerst(name: str) -> int:
    return next((i for i, m in enumerate(LANGE_FAELLE) if name.startswith(m)), len(LANGE_FAELLE))


def main() -> int:
    a = argparse.ArgumentParser()
    a.add_argument("--lang", action="store_true")
    a.add_argument("--liste", action="store_true")
    a.add_argument("--nur", default="")
    a.add_argument("--saat", type=int, default=1)
    a.add_argument("--sek", type=float, default=0.0)
    a.add_argument("--kerne", type=int, default=_kerne())
    a.add_argument("--bilder", default="")
    a.add_argument("--json", default="")
    o = a.parse_args()
    muster = [m for m in o.nur.split(",") if m] or [""]
    alle = [f for f in faelle(o.lang) if any(m in f for m in muster)]
    if not alle:
        # Kein Fall ist kein gruener Fall: sonst hiesse ein Tippfehler "keine".
        print("FEHLER: kein Fall passt zu --nur %s" % o.nur)
        return 1
    if o.liste:
        print("\n".join(alle))
        return 0
    if o.bilder:
        os.makedirs(o.bilder, exist_ok=True)
    saaten = range(o.saat, o.saat + (3 if o.lang else 1))
    auftraege = [(f, s, o.sek or (24.0 if o.lang else 12.0) if f.startswith("runde") else o.sek or 6.0,
                  o.bilder or None) for s in saaten for f in sorted(alle, key=_zuerst)]
    beginn = time.time()
    gesamt: dict = {}
    fluechtig = 0
    with multiprocessing.get_context("spawn").Pool(min(o.kerne, len(auftraege) or 1), maxtasksperchild=25) as pool:
        offen = set((f, s) for f, s, _sek, _b in auftraege)
        lauf = pool.imap_unordered(ein_fall, auftraege)
        while offen:
            try:
                name, saat, funde, dauer = lauf.next(timeout=300)
            except multiprocessing.TimeoutError:
                # Ein Prozess ist hart gestorben (Absturz in pygame): sein Fall
                # kommt nie zurueck, der Pool wartete sonst ewig.
                for name, saat in sorted(offen):
                    gesamt.setdefault(("absturz", "Fall kam nicht zurueck: %s" % name), []).append(
                        (name, saat, 1, "Prozess hart beendet oder haengt", 0.0))
                pool.terminate()
                break
            offen.discard((name, saat))
            for f in [f for f in funde if f[0] == "fluechtig"]:
                funde.remove(f)
                fluechtig += 1
                print("      nur einen Augenblick lang: %s (%s, Saat %d) %s" % (f[1], name, saat, f[3]))
            print("%s  %s (Saat %d, %.1f s)%s" % ("FAIL" if funde else "  ok", name, saat, dauer,
                                                  "   %d Funde" % len(funde) if funde else ""), flush=True)
            for art, was, n, beispiel, uhr in funde:
                gesamt.setdefault((art, was), []).append((name, saat, n, beispiel, uhr))
    print("\n%d Faelle in %.0f s" % (len(auftraege), time.time() - beginn))
    for (art, was), wo in sorted(gesamt.items(), key=lambda x: (x[0][0], -len(x[1]))):
        print("%-14s %3d x  %s\n%20s %s, Saat %d, %s: %s" % (art, len(wo), was, "", wo[0][0], wo[0][1], wo[0][4],
                                                            wo[0][3][:300].replace("\n", " / ")))
    if fluechtig:
        print("%d Unterschiede nur einen Augenblick lang (Blinken, Uhren): kein Fehler" % fluechtig)
    if o.json:
        with open(o.json, "w", encoding="utf-8") as f:
            json.dump([[a_, w_, x] for (a_, w_), x in sorted(gesamt.items())], f, ensure_ascii=False, indent=1)
    print("FEHLER:", "keine" if not gesamt else len(gesamt))
    return 1 if gesamt else 0


if __name__ == "__main__":
    sys.exit(main())
