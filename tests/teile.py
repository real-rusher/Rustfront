# -*- coding: utf-8 -*-
"""
Teilt tests/test_spiel.py in Abschnitte, die einzeln laufen koennen.

test_spiel.py ist ein langes Skript: jede Pruefung steht auf der obersten
Ebene, und spaetere Abschnitte benutzen Namen, die fruehere angelegt haben
(`gefechtspaar`, `_TM87`, ...). Nacheinander dauerte das ueber eine
Viertelstunde und belegte am Ende fuenf Gigabyte, weil jede Welt bis zum
Schluss liegen blieb.

Hier wird das Skript an seinen Ueberschriften geschnitten. Ein Teil bekommt
seine eigenen Anweisungen und davor genau das, was er von frueher braucht:
der **Vorlauf**, aus den Namen gerechnet (`Skript.vorlauf`). Wer einen
Abschnitt ans Ende von test_spiel.py schreibt, muss dafuer nichts tun.

Jede Anweisung gehoert zu genau einem Teil: zusammen pruefen die Teile
dasselbe wie das Skript in einem Stueck (`--seriell`).
"""
from __future__ import annotations

import argparse
import ast
import bisect
import builtins
import contextlib
import dis
import json
import marshal
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import types
from concurrent.futures import ThreadPoolExecutor

# So viele Anweisungen hat ein Teil mindestens (dann bis zur naechsten
# Ueberschrift): kleiner heisst besser verteilt, aber oefter Vorlauf.
TEIL_ANWEISUNGEN = 250

# Eine Ueberschrift: "# ── Titel ──" oder print("\n-- Titel").
# Steht NEUER_TEIL in der Zeile davor, faengt dort immer ein neuer Teil an:
# fuer Abschnitte, die lange rechnen und nebeneinander laufen sollen.
NEUER_TEIL = "# teile.py: eigener Teil"
UEBERSCHRIFT = re.compile(r'^(?:# ── (?P<a>.+?)[ ─]*|print\("(?:\\n)?-- (?P<b>.+?)(?: --)?"\))$')
# Was jeder Teil frisch anlegt und was die Abschnitte untereinander nicht
# weiterreichen: Aendert ein frueherer Abschnitt etwas daran, gehoert das
# nicht zum Vorlauf eines spaeteren.
GEMEINSAM = {"app", "szene", "held", "e", "pruef", "fails", "K", "pygame", "random", "math", "os", "sys", "time",
             "_port", "_port59", "_spiel_nr", "__file__"}


def _evtl_ungesetzt(knoten) -> set:
    """Namen, die die Anweisung liest, ohne sie vorher sicher selbst gesetzt
    zu haben: in `for ..: if ..: x = 1` und danach `x` kann `x` von frueher
    sein."""
    raus: set = set()

    def ausdruck(k, da):
        raus.update(x.id for x in ast.walk(k) if isinstance(x, ast.Name) and isinstance(x.ctx, ast.Load)
                    and x.id not in da)

    def ziele(k) -> set:
        return {x.id for x in ast.walk(k) if isinstance(x, ast.Name) and isinstance(x.ctx, ast.Store)}

    def block(liste, da) -> set:
        """Geht einen Block durch und gibt zurueck, was danach sicher gesetzt ist."""
        da = set(da)
        for k in liste:
            if isinstance(k, (ast.For, ast.While, ast.If)):
                ausdruck(k.iter if isinstance(k, ast.For) else k.test, da)
                innen = block(k.body, da | (ziele(k.target) if isinstance(k, ast.For) else set()))
                sonst = block(k.orelse, da)
                if isinstance(k, ast.If):
                    da = innen & sonst
            elif isinstance(k, ast.With):
                for x in k.items:
                    ausdruck(x.context_expr, da)
                    if x.optional_vars is not None:
                        da |= ziele(x.optional_vars)
                da = block(k.body, da)
            elif isinstance(k, ast.Try):
                innen = block(k.body, da)
                for x in k.handlers:
                    block(x.body, da | ({x.name} if x.name else set()))
                block(k.orelse, innen)
                da = block(k.finalbody, da)
            else:
                ausdruck(k, da)
                da |= _ziele_fest(k)
        return da

    block([knoten], set())
    return raus


def _namen(knoten, pfad) -> tuple:
    """(gelesen, gesetzt, in Funktionen gelesen, zuerst selbst gesetzt) einer
    Anweisung - aus dem uebersetzten Code, also so, wie Python die Namen
    selbst zuordnet. Die Laufvariable einer Schleife ist "zuerst selbst
    gesetzt": was vorher so hiess, braucht die Anweisung nicht."""
    liest, setzt, spaeter, eigen = set(), set(), set(), set()

    def gehen(code, sofort):
        # Bis Python 3.11 sind [.. for ..] eigene Funktionen, laufen aber gleich.
        sofort = sofort and code.co_name in ("<module>", "<listcomp>", "<setcomp>", "<dictcomp>", "<genexpr>")
        for b in dis.get_instructions(code):
            if hasattr(b.argval, "co_code"):
                gehen(b.argval, sofort)
            elif b.opname in ("LOAD_NAME", "LOAD_GLOBAL"):
                if b.argval not in eigen:
                    (liest if sofort else spaeter).add(b.argval)
            elif b.opname in ("STORE_GLOBAL", "DELETE_GLOBAL") or sofort and b.opname in ("STORE_NAME", "DELETE_NAME"):
                # Eine Funktion mit `global x` setzt es erst beim Aufruf.
                (setzt if sofort else spaeter).add(b.argval)
                if sofort and b.argval not in liest and b.argval not in spaeter:
                    eigen.add(b.argval)

    gehen(compile(ast.Module([knoten], []), pfad, "exec"), True)
    return liest, setzt, {n for n in spaeter if not n.startswith("__")}, eigen - _evtl_ungesetzt(knoten)


def _ziele_fest(k) -> set:
    """Namen, die diese Anweisung sicher neu setzt."""
    if isinstance(k, (ast.FunctionDef, ast.ClassDef)):
        return {k.name}
    if isinstance(k, (ast.Import, ast.ImportFrom)):
        return {(z.asname or z.name).split(".")[0] for z in k.names}
    if isinstance(k, ast.Assign):
        raus = set()
        for z in k.targets:
            for x in z.elts if isinstance(z, (ast.Tuple, ast.List)) else [z]:
                if isinstance(x, ast.Name):
                    raus.add(x.id)
        return raus
    if isinstance(k, ast.For) and isinstance(k.iter, ast.Call) and getattr(k.iter.func, "id", "") == "range":
        # Eine Suche "bis zu 40000-mal wuerfeln" laeuft wenigstens einmal: was
        # sie vor der ersten Abzweigung setzt, ist danach gesetzt.
        raus = set()
        for x in k.body:
            if not isinstance(x, ast.Assign):
                break
            raus |= _ziele_fest(x)
        return raus
    return set()


# Diese Aufrufe veraendern nicht, was man ihnen gibt.
HARMLOS = {"pruef", "len", "str", "repr", "round", "abs", "min", "max", "sum", "any", "all", "sorted", "list", "tuple",
           "dict", "set", "int", "float", "bool", "zip", "range", "enumerate", "isinstance", "getattr", "hasattr",
           "type", "id", "print", "Vector2", "Rect"}


def _wurzel(k):
    """Der Name vorn in `a.b[0].c` - oder None."""
    while isinstance(k, (ast.Attribute, ast.Subscript, ast.Starred)):
        k = k.value
    return k.id if isinstance(k, ast.Name) else None


def _aendert(knoten) -> set:
    """Namen, deren Inhalt die Anweisung veraendern kann: ihr Feld gesetzt,
    ihre Methode gerufen, oder selbst einem Aufruf uebergeben. Wer sie nur
    vergleicht oder damit rechnet, aendert nichts."""
    raus = set()
    for k in ast.walk(knoten):
        if isinstance(k, (ast.Attribute, ast.Subscript)) and isinstance(k.ctx, (ast.Store, ast.Del)):
            raus.add(_wurzel(k))
        elif isinstance(k, ast.AugAssign):
            raus.add(_wurzel(k.target))
        elif isinstance(k, ast.Call):
            name = k.func.attr if isinstance(k.func, ast.Attribute) else getattr(k.func, "id", "")
            if isinstance(k.func, ast.Attribute):
                raus.add(_wurzel(k.func))
            if name not in HARMLOS:
                for x in list(k.args) + [y.value for y in k.keywords]:
                    for y in x.elts if isinstance(x, (ast.Tuple, ast.List)) else [x]:
                        raus.add(_wurzel(y))
    return raus - {None}


def _fester_wert(k) -> bool:
    """Eine Zahl, ein Text, eine Farbe - oder ein Wert aus config.py (`K.FIXED_DT`)."""
    if isinstance(k, ast.Tuple):
        return all(map(_fester_wert, k.elts))
    return isinstance(k, ast.Constant) or isinstance(k, ast.Attribute) and _wurzel(k) == "K"


class Skript:
    def __init__(self, pfad: str) -> None:
        self.pfad = pfad
        with open(pfad, encoding="utf-8") as f:
            self.text = f.read()
        self.baum = ast.parse(self.text, pfad).body
        self.namen = [_namen(k, pfad) for k in self.baum]
        self.fest = [_ziele_fest(k) for k in self.baum]
        # Namen, die Module, Funktionen oder Klassen sind: sie zu benutzen
        # veraendert nichts, was ein anderer Abschnitt braeuchte.
        # Der Kopf bis zur ersten Pruefung (Umgebung, App, eine Welt) gehoert
        # in jeden Teil.
        self.kopf = next((nr for nr, (liest, *_r) in enumerate(self.namen) if "pruef" in liest), 0)
        self.dinge = set(GEMEINSAM) | set(dir(builtins))
        for k in self.baum:
            if isinstance(k, (ast.FunctionDef, ast.ClassDef, ast.Import, ast.ImportFrom)):
                self.dinge |= _ziele_fest(k)
        # Farben und Zahlen aendern sich nicht (neu gesetzt wird trotzdem
        # beachtet). Auch eine Leinwand (pygame.Surface) ist nur Ablage: wer sie braucht,
        # malt sie selbst voll, was vorher darauf war, zaehlt nicht.
        for k in self.baum:
            if isinstance(k, ast.Assign) and (_fester_wert(k.value) or isinstance(k.value, ast.Call)
                                              and isinstance(k.value.func, ast.Attribute)
                                              and k.value.func.attr == "Surface"):
                self.dinge |= _ziele_fest(k)
        # Woran eine Funktion des Skripts herankommt, auch ueber andere: wer
        # `_waffe66("bolzer")` ruft, aendert die Figur, die sie anfasst.
        greift: dict = {}
        for _l, setzt, spaeter, _e in self.namen:
            if spaeter:
                for n in setzt:
                    greift.setdefault(n, set()).update(spaeter)
        while True:
            vorher = sum(map(len, greift.values()))
            for m in greift.values():
                for x in list(m):
                    m |= greift.get(x, set())
            if sum(map(len, greift.values())) == vorher:
                break
        # Was jede Anweisung braucht - von Funktionen zaehlt das erst dort,
        # wo sie gerufen werden: `_sim87()` nimmt das `_tm` von dann.
        self.braucht = []
        # Was sie davon veraendern kann; ueber eine Funktion alles, woran die
        # herankommt.
        self.aendert = []
        for k, (liest, _s, spaeter, eigen) in zip(self.baum, self.namen):
            n = set(liest).union(*(greift[x] for x in liest if x in greift))
            if not isinstance(k, (ast.FunctionDef, ast.ClassDef)):
                n |= spaeter
            self.braucht.append(n - eigen)
            weit = set().union(*(greift[x] for x in liest if x in greift))
            self.aendert.append((_aendert(k) & n | weit) - eigen - self.dinge
                                if not isinstance(k, (ast.FunctionDef, ast.ClassDef)) else set())

    def ueberschriften(self) -> list:
        """[(Zeile, Titel, faengt hier immer ein neuer Teil an?)]"""
        raus, davor = [], ""
        for nr, z in enumerate(self.text.split("\n"), 1):
            m = UEBERSCHRIFT.match(z)
            if m:
                raus.append((nr, (m.group("a") or m.group("b")).strip(), davor.startswith(NEUER_TEIL)))
            davor = z
        return raus

    def vorlauf(self, von: int, bis: int) -> list:
        """Die Nummern der Anweisungen vor `von`, die baum[von:bis] braucht."""
        offen: set = set()
        for nr in range(bis - 1, von - 1, -1):
            offen = (offen - self.fest[nr]) | self.braucht[nr]
        dabei = []
        for nr in range(von - 1, -1, -1):
            # Wer etwas Gebrauchtes setzt oder anfasst, gehoert dazu. Module,
            # Funktionen und Klassen zu benutzen aendert sie nicht.
            if nr >= self.kopf and not (self.namen[nr][1] & offen or self.aendert[nr] & offen):
                continue
            dabei.append(nr)
            offen = (offen - self.fest[nr]) | self.braucht[nr]
        return dabei[::-1]

    def abschnitte(self) -> list:
        """[(Titel, von, bis)] - lueckenlos, jede Anweisung genau einmal."""
        zeilen = [k.lineno for k in self.baum]
        grenzen = [(0, "Anfang")] + [(bisect.bisect_left(zeilen, z), t) for z, t, _neu in self.ueberschriften()]
        grenzen.append((len(self.baum), ""))
        return [(t, a, b) for (a, t), (b, _t) in zip(grenzen, grenzen[1:]) if a < b]

    def gruppen(self) -> list:
        """Die Abschnitte zu Teilen zusammengefasst: [(Titel, von, bis)]."""
        raus: list = []
        eigene = {t for _z, t, neu in self.ueberschriften() if neu}
        for titel, a, b in self.abschnitte():
            if raus and titel not in eigene and raus[-1][2] - raus[-1][1] < TEIL_ANWEISUNGEN:
                raus[-1] = (raus[-1][0] + [titel], raus[-1][1], b)
            else:
                raus.append(([titel], a, b))
        return raus

    def stuecke(self, von: int, bis: int) -> bytes:
        """Vorlauf und Teil, fertig uebersetzt: [(eigener Teil?, Code)]."""
        def code(knoten):
            return compile(ast.Module(knoten, []), self.pfad, "exec", dont_inherit=True)
        return marshal.dumps([(False, code([self.baum[n] for n in self.vorlauf(von, bis)])),
                              (True, code(self.baum[von:bis]))])


# ══════════════════════════════════════════════════════════════════
# Ein Teil in seinem eigenen Prozess
# ══════════════════════════════════════════════════════════════════

def zufall_fest(saat: int):
    """Auch die Wuerfel ohne eigenen Seed (`random`, `random.Random()`)
    fallen jedes Mal gleich: was heute rot ist, ist es morgen auch. Andere
    Wuerfe prueft --saat. Zurueck kommt eine Funktion, die mit einem Seed
    wieder von vorn anfaengt (fuer Szenen, die nacheinander laufen).

    Was Nebenlaeufe wuerfeln (Klaenge, Netz), zaehlt fuer sich - sonst
    hinge es an ihrem Tempo, was der Hauptlauf bekommt."""
    haupt_faden = threading.main_thread()
    zaehler = [0, 0]

    def von_vorn(seed: int) -> None:
        random.seed(seed)
        zaehler[0] = (saat * 1009 + seed) * 1000003

    class Fest(random.Random):
        def __new__(cls, x=None):
            return super().__new__(cls)

        def __init__(self, x=None) -> None:
            if x is None:
                i = 0 if threading.current_thread() is haupt_faden else 1
                zaehler[i] += 1
                x = zaehler[i] if i == 0 else -zaehler[i]
            super().__init__(x)

    von_vorn(saat)
    random.Random = Fest
    return von_vorn


def eigene_daten(ordner: str = "") -> dict:
    """Einstellungen und Konten in einen eigenen Ordner: die Pruefungen
    speichern welche, und die des Spielers an diesem Rechner gehen sie nichts
    an. Vor dem ersten `import dustfront` rufen."""
    ordner = ordner or tempfile.mkdtemp(prefix="dustfront_daten_")
    neu = {"APPDATA": ordner, "XDG_CONFIG_HOME": ordner}
    if sys.platform == "darwin":
        neu["HOME"] = ordner
    os.environ.update(neu)
    return neu


def _kind(datei: str, nr: int, saat: int) -> None:
    pfad = os.path.abspath(sys.modules["__main__"].__file__)
    zufall_fest(saat)
    os.mkdir(datei + "_daten")
    eigene_daten(datei + "_daten")
    with open(datei, "rb") as f:
        stuecke = marshal.loads(f.read())
    haupt = types.ModuleType("__main__")
    haupt.__file__ = pfad
    # Der Startport je Teil: gleichzeitige Teile nehmen einander keinen weg.
    haupt.TEIL_NR = nr
    sys.modules["__main__"] = haupt
    raum = haupt.__dict__
    for eigen, code in stuecke:
        if eigen:
            exec(code, raum)
            continue
        # Der Vorlauf ist schon in seinem eigenen Teil geprueft worden.
        with open(os.devnull, "w", encoding="utf-8") as weg, contextlib.redirect_stdout(weg):
            exec(code, raum)
        if "fails" in raum:
            del raum["fails"][:]
    with open(datei + ".json", "w", encoding="utf-8") as f:
        json.dump(raum["fails"], f)
    sys.stdout.flush()
    os._exit(0)                 # offene Faeden und Leitungen eines Teils halten nichts auf


# ══════════════════════════════════════════════════════════════════
# Alle Teile gleichzeitig
# ══════════════════════════════════════════════════════════════════

def _dauern(datei: str, neu: dict | None = None) -> dict:
    """Wie lange jeder Teil zuletzt brauchte: die laengsten fangen an."""
    try:
        with open(datei, encoding="utf-8") as f:
            alt = {str(k): float(v) for k, v in json.load(f).items()}
    except (OSError, ValueError, TypeError, AttributeError):
        alt = {}
    if neu:
        alt.update({k: round(v, 1) for k, v in neu.items()})
        try:
            with open(datei, "w", encoding="utf-8") as f:
                json.dump(alt, f, indent=0, sort_keys=True)
        except OSError:
            pass
    return alt


def haupt(pfad: str) -> int:
    a = argparse.ArgumentParser(description="Alle Pruefungen, in Teilen gleichzeitig.")
    a.add_argument("--nur", default="", help="nur Abschnitte, deren Titel das enthaelt (mehrere mit Komma)")
    a.add_argument("--liste", action="store_true", help="nur die Abschnitte zeigen")
    a.add_argument("--kerne", type=int, default=os.cpu_count() or 1)
    a.add_argument("--saat", type=int, default=1, help="anderer Zufall fuer alles, was selbst keinen festen hat")
    a.add_argument("--seriell", action="store_true", help="das Skript in einem Stueck, wie frueher")
    a.add_argument("--kind", nargs=2, help=argparse.SUPPRESS)
    o = a.parse_args()
    if o.kind:
        _kind(o.kind[0], int(o.kind[1]), o.saat)
    beginn = time.time()
    skript = Skript(pfad)
    if o.liste:
        for titel, von, _bis in skript.abschnitte():
            print("%6d  %s" % (skript.baum[von].lineno, titel))
        return 0
    if o.nur:
        muster = [m.strip().lower() for m in o.nur.split(",") if m.strip()]
        teile = [([t], von, bis) for t, von, bis in skript.abschnitte() if any(m in t.lower() for m in muster)]
        if not teile:
            print("FEHLER: kein Abschnitt passt zu --nur %s (--liste zeigt alle)" % o.nur)
            return 1
    else:
        teile = skript.gruppen()
    dauer_datei = os.path.join(os.path.dirname(pfad), ".spiel_dauer.json")
    alt = _dauern(dauer_datei)
    dauer: dict = {}
    ordner = tempfile.mkdtemp(prefix="dustfront_test_")

    def einer(nr: int) -> tuple:
        titel, von, bis = teile[nr]
        anfang = time.time()
        datei = os.path.join(ordner, "teil%d" % nr)
        with open(datei, "wb") as f:
            f.write(skript.stuecke(von, bis))
        umgebung = dict(os.environ, PYTHONHASHSEED=str(o.saat), PYTHONIOENCODING="utf-8")
        try:
            lauf = subprocess.run([sys.executable, pfad, "--kind", datei, str(nr), "--saat", str(o.saat)],
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=umgebung, timeout=1200)
            text, ende = lauf.stdout, "Rueckgabe %s" % lauf.returncode
        except subprocess.TimeoutExpired as grund:
            text, ende = grund.stdout or b"", "haengt"
        text = text.decode("utf-8", "replace")
        try:
            with open(datei + ".json", encoding="utf-8") as f:
                fehler = json.load(f)
        except (OSError, ValueError):
            # Kein Ergebnis ist kein gruenes Ergebnis.
            fehler = ["Teil %d (%s): abgebrochen, %s" % (nr + 1, titel[0], ende)]
        dauer[titel[0]] = time.time() - anfang
        return text, fehler

    reihe = sorted(range(len(teile)), key=lambda n: -alt.get(teile[n][0][0], 1e9))
    fehler, anzahl = [], 0
    try:
        with ThreadPoolExecutor(max_workers=max(1, min(len(teile), o.kerne))) as pool:
            ergebnisse = dict(zip(reihe, pool.map(einer, reihe)))
    finally:
        shutil.rmtree(ordner, ignore_errors=True)
    for nr in range(len(teile)):
        text, f = ergebnisse[nr]
        for z in text.splitlines():
            if not z.startswith(("FEHLER:", "pygame")):
                print(z)
                anzahl += z.startswith(("  ok  ", "FAIL  "))
        if f:
            fehler += f
            print("      ^ allein: python tests/%s --nur \"%s\"" % (os.path.basename(pfad), teile[nr][0][0]))
    if not o.nur:
        _dauern(dauer_datei, dauer)
    lang = sorted(dauer.items(), key=lambda x: -x[1])[:6]
    print("\n%d Pruefungen in %d Teilen, %.0f s; am laengsten: %s" % (
        anzahl, len(teile), time.time() - beginn, ", ".join("%s %.0f s" % (t[:32], d) for t, d in lang)))
    print("FEHLER:", fehler or "keine")
    return 1 if fehler else 0
