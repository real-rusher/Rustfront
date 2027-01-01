# -*- coding: utf-8 -*-
"""Zeichnen auf der Grafikkarte (OPENGL, dustfront/gl_*.py): sieht es gleich aus?

Dieselbe Welt wird zweimal gezeichnet, einmal ueber OpenGL und einmal vom
Prozessor, und die Bilder werden verglichen. Dazu alles aus dem Spawner
(testmodus.eintraege): was neu dazukommt, wird ohne weiteres Zutun mitgeprueft.

    python tests/test_grafikkarte.py
    python tests/test_grafikkarte.py --nur spawner     nur ein Abschnitt
    python tests/test_grafikkarte.py --bilder ORDNER   Bilder, die abweichen, ablegen

Gerechnet wird auch ohne Grafikkarte, mit dem Ersatztreiber auf dem Prozessor
(Mesa). Gibt es gar kein OpenGL 3.3 oder kein moderngl, laufen nur die
Pruefungen, die keins brauchen.

WAS EIN FEHLER BEDEUTET (docs/GRAFIKKARTE.md):
* "nicht zu lesen": neuer Code liest vom Ziel (get_at, copy, subsurface ...).
  Das geht dort nicht; fuer dieses Bild zeichnet dann der Prozessor.
* "veraltet": eine gemerkte Flaeche wird uebermalt, ohne dass es die Schicht
  weiss - gl_flaeche.wechselhaft(ziel, flaeche) davor.
"""
import argparse
import os
import random
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

_WEG = tempfile.mkdtemp(prefix="dustfront_test_")
os.environ["APPDATA"] = _WEG                       # Windows
os.environ["XDG_CONFIG_HOME"] = _WEG               # Linux
os.environ["HOME"] = _WEG                          # macOS
# Nicht "dummy": der kennt kein OpenGL. "offscreen" ist auch ohne Bildschirm.
os.environ["SDL_VIDEODRIVER"] = "offscreen"
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ["DUSTFRONT_OHNE_LADEN"] = "1"
WURZEL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WURZEL))

import pygame  # noqa: E402

from dustfront import config as K  # noqa: E402
from dustfront import einstellungen, entities, gl_flaeche, netz, regeln, schlaege  # noqa: E402
from dustfront import atompilz as AP  # noqa: E402
from dustfront import menues as M  # noqa: E402
from dustfront import testmodus as TM  # noqa: E402
from dustfront.core import App  # noqa: E402
from dustfront.mehrspieler import Gefecht  # noqa: E402

_arg = argparse.ArgumentParser()
_arg.add_argument("--nur", default="")
_arg.add_argument("--bilder", default="")
ARG = _arg.parse_args()
fehler = []


def pruef(text, ok, zusatz=""):
    print(("  ok    " if ok else "FEHLER  ") + text + (("   " + str(zusatz)) if zusatz and not ok else ""))
    sys.stdout.flush()
    if not ok:
        fehler.append(text)


def will(name) -> bool:
    return not ARG.nur or name in ARG.nur.split(",")


def anders(a, b, schwelle=40) -> float:
    """Wie viel Prozent der Pixel sich um mehr als `schwelle` Stufen unterscheiden."""
    m = pygame.mask.from_threshold(a, (0, 0, 0), (schwelle, schwelle, schwelle, 255), b)
    return 100.0 * (1.0 - m.count() / float(a.get_width() * a.get_height()))


# ══════════════════════════════════════════════════════════════════
if will("aus"):
    print("\n-- Ohne: OPENGL ist aus, und das Spiel merkt nichts davon")
    pruef("In den Einstellungen ist es aus, bis man es anschaltet", einstellungen.VORGABE["opengl"] is False)
    _raus = subprocess.run(
        [sys.executable, "-c", "import sys; sys.modules['moderngl'] = None\n"
         "import dustfront.mehrspieler, dustfront.testmodus, dustfront.atompilz\n"
         "from dustfront import gl_flaeche; print(gl_flaeche.vorhanden())"],
        cwd=str(WURZEL), capture_output=True, text=True, timeout=120)
    pruef("Ohne moderngl startet das Spiel trotzdem", _raus.stdout.strip().endswith("False"), _raus.stderr[-300:])
    for _datei in ("DUSTFRONT.bat", "DUSTFRONT.command"):
        _text = (WURZEL / _datei).read_text(encoding="utf-8", errors="replace")
        pruef("%s holt moderngl und startet auch, wenn das nicht geht" % _datei,
              "pip install" in _text and "moderngl" in _text and ".ohne_moderngl" in _text)

app = App("test", None, headless=True)
pruef("Ohne Fenster bleibt es aus", app.grafik is None and not app._gl_gewuenscht())
app.headless = False
app._fenster_passend = lambda: tuple(app.fenster_groesse)      # der Bildschirm hier ist klein
app.opt["fenstermodus"] = "fenster"
app.opt["aufloesung"] = "1280x720"
app.opt["zoom_hochaufloesend"] = True
app.opt["vignette"] = False
app.anzeige_uebernehmen()
pruef("Aus: gezeichnet wird wie immer", app.grafik is None and app.grafik_grund == "")
_echt_linie = pygame.draw.line
app.opt["opengl"] = True
_vorhanden, gl_flaeche.vorhanden = gl_flaeche.vorhanden, lambda: False
app.anzeige_uebernehmen()
pruef("An, aber moderngl fehlt: es geht mit dem Prozessor weiter und sagt warum",
      app.grafik is None and app.grafik_grund == "MODERNGL FEHLT", app.grafik_grund)
gl_flaeche.vorhanden = _vorhanden
if will("aus"):
    K.OPENGL["ohne_grafikkarte"] = False
    app.anzeige_uebernehmen()
    pruef("Ohne echte Grafikkarte zeichnet der Prozessor (der Ersatztreiber waere langsamer)",
          app.grafik is not None or app.grafik_grund != "", app.grafik_grund)
K.OPENGL["ohne_grafikkarte"] = True
app.anzeige_uebernehmen()
g = app.grafik
if g is None:
    print("\nHier gibt es kein OpenGL 3.3 (%s): die Bildvergleiche entfallen." % app.grafik_grund)
    print("\nFEHLER:", ", ".join(fehler) if fehler else "keine")
    sys.stdout.flush()
    shutil.rmtree(_WEG, ignore_errors=True)
    os._exit(1 if fehler else 0)
print("   gerechnet von:", g.name)
g.pruefen()
_alt_fenster = pygame.Surface(app._fenster_masse(), 0, 32)


def bild_gl():
    """Was im Fenster steht, gezeichnet von der Grafikkarte. Zweimal: beim
    ersten Mal liegt noch nicht jedes Bild auf dem Bogen."""
    app._gl_bild(0.5, 0.01)
    app._gl_bild(0.5, 0.01)
    return app.grafik.foto(app._fenster_masse())


def bild_alt():
    """Dasselbe Bild vom Prozessor."""
    merk, fenster, flip = app.grafik, app.fenster, pygame.display.flip
    app.grafik, app.fenster, pygame.display.flip = None, _alt_fenster, lambda: None
    try:
        app.hochaufgeloest = []
        app.flaeche.fill(K.C_VOID)
        for s in app._sichtbar():
            s.zeichnen(app.flaeche, 0.5)
        app._ansage_zeichnen(0.01)
        app.ausgeben()
    finally:
        app.grafik, app.fenster, pygame.display.flip = merk, fenster, flip
    return _alt_fenster.copy()


def vergleich(name) -> float:
    b = bild_gl()
    a = bild_alt()
    d = anders(a, b)
    if ARG.bilder and d > 1.5:
        os.makedirs(ARG.bilder, exist_ok=True)
        pygame.image.save(a, os.path.join(ARG.bilder, "%s_prozessor.png" % name))
        pygame.image.save(b, os.path.join(ARG.bilder, "%s_grafikkarte.png" % name))
    return d


def weiter(szene, sekunden):
    for _ in range(int(sekunden / K.FIXED_DT)):
        szene.schritt(K.FIXED_DT)


def rueckfall() -> str:
    """Warum eine Szene zuletzt doch der Prozessor zeichnen musste."""
    grund, app.grafik_grund = app.grafik_grund, ""
    for s in app.stapel:
        s.__dict__.pop("_gl_nicht", None)
    return grund


_port = [47600 + random.randrange(2000)]


def gefecht(modus, karte, seite=0):
    entities.RND.seed(1)
    random.seed(1)
    _port[0] += 1
    s = Gefecht(app, "WIRT", gastgeber=netz.Gastgeber(_port[0]), modus=modus, seed=1, karte=karte)
    r = dict(regeln.vorgabe(), modus=modus, karte=karte)
    if seite:
        r["schlacht_seite" if modus == "schlacht" else "bots"] = seite
    s._regeln_setzen(r)
    if modus == "schlacht":
        s._einstiegszonen_waehlen()
        s._fahrzeuge_neu_aufstellen()
    s._bots_fuehren(0.0, sofort=True)
    app.stapel = [s]
    return s


# ══════════════════════════════════════════════════════════════════
if will("formen"):
    print("\n-- Formen und Bilder: Pixel fuer Pixel wie pygame")
    F = (250, 200, 20)
    bunt = pygame.Surface((30, 20), pygame.SRCALPHA)
    for _x in range(30):
        for _y in range(20):
            bunt.set_at((_x, _y), (_x * 8, _y * 12, 90, (_x * 37 + _y * 11) % 256))
    voll = pygame.Surface((30, 20))
    voll.fill((200, 30, 90))
    schluessel = voll.copy()
    schluessel.fill((1, 2, 3), (5, 5, 10, 10))
    schluessel.set_colorkey((1, 2, 3))
    halb = voll.copy()
    halb.set_alpha(120)

    def ort(r):
        return r.randint(-10, 170), r.randint(-10, 130)

    def kasten(r):
        return ort(r) + (r.randint(2, 60), r.randint(2, 60))

    def neu(z, r):
        s = pygame.Surface((150, 140), pygame.SRCALPHA)
        pygame.draw.circle(s, (255, 0, 0, 90), (70, 60), 30)
        z.blit(s, ort(r))

    def ausschnitt(z, r):
        z.set_clip((20, 10, 70, 50))
        z.fill((9, 99, 9))
        z.blit(voll, ort(r))
        z.set_clip(None)
        z.blit(voll, ort(r))

    def formen_vergleich(malen, mal=12) -> float:
        """So viele falsche Pixel je Bild im Mittel."""
        r0, falsch = random.Random(3), 0
        for _ in range(mal):
            saat = r0.randrange(10 ** 9)
            a = pygame.Surface((160, 120))
            a.fill((40, 60, 80))
            malen(a, random.Random(saat))
            g.beginnen()
            b = g.vorrat("probe", (160, 120))
            b.fill((40, 60, 80))
            malen(b, random.Random(saat))
            g.wechseln(None)
            c = pygame.image.frombytes(b.fbo.read(viewport=(0, 0, 160, 120), components=3, alignment=1),
                                       (160, 120), "RGB")
            falsch += round(anders(a.convert(24), c, 3) / 100.0 * 160 * 120)
        return falsch / float(mal)

    for _name, _malen, _darf in (
            ("Rechtecke", lambda z, r: pygame.draw.rect(z, F, kasten(r), r.randint(0, 3)), 0),
            ("Linien, 1 bis 4 dick", lambda z, r: pygame.draw.line(z, F, ort(r), ort(r), r.randint(1, 4)), 3),
            ("Linienzug", lambda z, r: pygame.draw.lines(z, F, True, [ort(r) for _ in range(5)], 1), 4),
            ("Kreise", lambda z, r: pygame.draw.circle(z, F, ort(r), r.randint(1, 50), r.randint(0, 3)), 0),
            ("Vielecke", lambda z, r: pygame.draw.polygon(z, F, [ort(r) for _ in range(4)], r.randint(0, 1)), 25),
            ("Ellipsen", lambda z, r: pygame.draw.ellipse(z, F, kasten(r), r.randint(0, 2)), 0),
            ("Kreisbogen", lambda z, r: pygame.draw.arc(z, F, ort(r) + (40, 40), r.random() * 3, 3 + r.random() * 3, 2), 1),
            ("Bild mit Alpha", lambda z, r: z.blit(bunt, ort(r)), 0),
            ("Bild mit Farbschluessel", lambda z, r: z.blit(schluessel, ort(r)), 0),
            ("Bild mit Deckkraft", lambda z, r: z.blit(halb, ort(r)), 0),
            ("Teil eines Bildes", lambda z, r: z.blit(bunt, ort(r), (r.randint(-5, 20), r.randint(-5, 15), 12, 9)), 0),
            ("addiert", lambda z, r: z.blit(voll, ort(r), special_flags=pygame.BLEND_RGB_ADD), 0),
            ("viele auf einmal", lambda z, r: z.fblits([(bunt, ort(r)) for _ in range(9)]), 12),
            ("jedes Bild neu gebaut", neu, 0), ("mit Ausschnitt", ausschnitt, 0)):
        _n = formen_vergleich(_malen)
        pruef("%s (hoechstens %d von 19200 Pixeln anders)" % (_name, _darf), _n <= _darf, "%.2f" % _n)

    # Lesen geht dort nicht, und das muss man merken.
    for _name, _tun in (("get_at", lambda z: z.get_at((3, 3))), ("copy", lambda z: z.copy()),
                        ("subsurface", lambda z: z.subsurface((0, 0, 4, 4)))):
        try:
            _tun(g.vorrat("probe", (160, 120)))
            _ok = False
        except gl_flaeche.GLNichtMoeglich:
            _ok = True
        pruef("%s auf der Grafikkarte sagt, dass es nicht geht" % _name, _ok)

    # Ein gemerktes Bild, das jemand uebermalt.
    _b = pygame.Surface((20, 20))
    for _i in range(4):
        g.beginnen()
        _z = g.vorrat("probe", (160, 120))
        _b.fill((10, 10, 10) if _i < 3 else (240, 10, 10))
        _z.blit(_b, (0, 0))
        g.wechseln(None)
    pruef("Die Pruefung findet ein Bild, das ohne Anmeldung uebermalt wurde", len(g.veraltet) == 1, g.veraltet)
    del g.veraltet[:]
    _b = pygame.Surface((20, 20))
    for _i in range(6):
        g.beginnen()
        _z = g.vorrat("probe", (160, 120))
        _b.fill((40 * _i, 10, 10))
        gl_flaeche.wechselhaft(_z, _b)
        _z.blit(_b, (0, 0))
        g.wechseln(None)
        _farbe = _z.fbo.read(viewport=(4, 4, 1, 1), components=3, alignment=1)
    pruef("Angemeldet (wechselhaft) steht immer das neue da", not g.veraltet and _farbe[0] == 200,
          "%s %s" % (g.veraltet, tuple(_farbe)))

# ══════════════════════════════════════════════════════════════════
if will("pilz"):
    print("\n-- Atompilz: Grafikkarte und Prozessor")
    from dustfront import gl_pilz
    _schlimm = 0.0
    _p = AP.Atompilz((5640.0, 3420.0), 0, 700.0)
    for _t in (0.1, 0.8, 2.5, 6.0, 10.0, 14.0):
        _p.alter = _t
        _p.liste = None
        _p.koerner_da = (-1, [])
        _a = pygame.Surface((1280, 720))
        _a.fill((70, 90, 60))
        _p.zeichnen(_a, 5000.0, 3000.0)
        g.beginnen()
        _f = g.vorrat("leinwand", (1280, 720), False, True)
        _f.fill((70, 90, 60))
        gl_pilz.zeichnen(_p, _f, 5000.0, 3000.0)
        g.wechseln(None)
        _b = pygame.image.frombytes(_f.fbo.read(viewport=(0, 0, 1280, 720), components=3, alignment=1),
                                    (1280, 720), "RGB")
        _schlimm = max(_schlimm, anders(_a.convert(24), _b))
    pruef("Zu sechs Zeiten sieht er gleich aus (hoechstens 1 % der Pixel deutlich anders)", _schlimm <= 1.0,
          "%.2f %%" % _schlimm)

# ══════════════════════════════════════════════════════════════════
if will("gefecht"):
    print("\n-- Gefecht: Grafikkarte und Prozessor")
    for _modus, _karte, _seite in (("schlacht", "flusstal", 6), ("pve", "schneefeld", 0), ("team", "kanalstadt", 4)):
        _s = gefecht(_modus, _karte, _seite)
        weiter(_s, 4)
        _werte = []
        for _i, _z in enumerate((1.0, 1.25, 2.0, 0.75)):
            if _i == 2 and _s.ich is not None:
                _a = schlaege.Atomschlag(pygame.Vector2(_s.ich.pos) + (100, 0), 0)
                _a.alter = K.ATOMSCHLAG["vorlauf"] - 0.6
                _s.atomschlaege.append(_a)
            _s.kamera.zoom = _z
            weiter(_s, 0.5)
            _werte.append(vergleich("%s_%d" % (_modus, _i)))
        pruef("%s auf %s: dasselbe Bild (im Mittel hoechstens 1,5 %% anders, keins ueber 6 %%)" % (_modus, _karte),
              sum(_werte) / len(_werte) <= 1.5 and max(_werte) <= 6.0, _werte)
        pruef("... und alles davon zeichnet die Grafikkarte", not app.grafik_grund, rueckfall())
        if _modus == "schlacht":
            _s.ich.leben = 1e9
            _s.scope_an = lambda: True
            weiter(_s, 0.5)
            _d = vergleich("zielfernrohr")
            pruef("Durchs Zielfernrohr auch", _d <= 3.0 and not app.grafik_grund, "%.2f %s" % (_d, rueckfall()))
            del _s.scope_an
            app.schieben(M.Pause(app, _s))
            _d = vergleich("pause")
            pruef("Die Pause darueber auch", _d <= 3.0 and not app.grafik_grund, "%.2f %s" % (_d, rueckfall()))
            app.werfen()

            # Etwas, das die Schicht nicht kann.
            _zeichnen = _s.zeichnen
            _mal = [0]

            def _liest(ziel, alpha):
                _zeichnen(ziel, alpha)
                if _mal[0] < 1:
                    _mal[0] += 1
                    ziel.get_at((0, 0))
            _s.zeichnen = _liest
            _ging = app._gl_bild(0.5, 0.01)
            _b = app.grafik.foto(app._fenster_masse())
            pruef("Kann sie etwas nicht, zeichnet dieses Bild der Prozessor - und es stimmt",
                  _ging and "NICHT ZU LESEN" in app.grafik_grund and anders(bild_alt(), _b) <= 0.5,
                  "%s %.2f" % (app.grafik_grund, anders(bild_alt(), _b)))
            _merk, K.OPENGL["nochmal"] = K.OPENGL["nochmal"], 0.05
            time.sleep(0.1)
            app._gl_bild(0.5, 0.01)
            pruef("Kurz danach versucht sie es wieder", app.grafik_grund == "", app.grafik_grund)
            K.OPENGL["nochmal"] = _merk
            del _s.zeichnen
            rueckfall()
        _s.verlassen()
    pruef("Kein Bild auf der Grafikkarte war veraltet", not g.veraltet, g.veraltet[:6])
    del g.veraltet[:]

# ══════════════════════════════════════════════════════════════════
if will("spawner"):
    print("\n-- Alles aus dem Spawner")
    random.seed(5)
    entities.RND.seed(5)
    _alle = TM.eintraege()
    _werte, _gruende, _veraltet = [], {}, {}
    _je = 9
    for _n in range(0, len(_alle), _je):
        _s = TM.Testmodus(app, karte="staubtal")
        app.stapel = [_s]
        weiter(_s, 0.1)
        for _k, _e in enumerate(_alle[_n:_n + _je]):
            _s.spawnen(_e, pygame.Vector2(_s.kamera.mitte) + pygame.Vector2(130, 0).rotate(_k * 40), 0)
        for _wie, _zeit in enumerate((0.25, 0.9)):
            weiter(_s, _zeit)
            _werte.append((vergleich("spawner_%03d_%d" % (_n, _wie)), _n))
            _grund = rueckfall()
            if _grund:
                _gruende[_grund] = [e.name for e in _alle[_n:_n + _je]]
            for _v in g.veraltet:
                _veraltet[str(_v)] = [e.name for e in _alle[_n:_n + _je]]
            del g.veraltet[:]
        _s.verlassen()
    pruef("%d Eintraege: alles zeichnet die Grafikkarte" % len(_alle), not _gruende, _gruende)
    pruef("... kein gemerktes Bild ist veraltet", not _veraltet, _veraltet)
    pruef("... und es sieht gleich aus (hoechstens 4 % anders)", max(_werte)[0] <= 4.0,
          sorted(_werte, reverse=True)[:4])

# ══════════════════════════════════════════════════════════════════
if will("voll"):
    print("\n-- Der Bogen laeuft ueber, und die Ansicht springt")
    # Ein kleiner Bogen: er faengt dauernd neu an, auch mitten im Bild. Gefunden
    # damit: Mauern mit Orten vom vorigen Bogen, und beim Ebenenwechsel blieb
    # das alte Bild stehen, wenn mittendrin der Prozessor zeichnete.
    _merk = dict(K.OPENGL)
    K.OPENGL.update(bogen=1024, lagen=(2, 2))
    app.anzeige_uebernehmen()
    g = app.grafik
    g.pruefen()
    _anfang = g.bogen_nr
    _R = random.Random(4)
    random.seed(4)
    _s = TM.Testmodus(app, karte="staubtal")
    app.stapel = [_s]
    weiter(_s, 0.1)
    _eb = _s.welt.ebenen[0]
    _alle, _werte = TM.eintraege(), []
    for _n in range(45):
        _p = (_R.uniform(200, _eb.pixel_breite - 200), _R.uniform(200, _eb.pixel_hoehe - 200))
        _s.ich.pos.update(_p)
        _s.ich.vorher.update(_p)
        _s.kamera.mitte.update(_p)
        _s.kamera.zoom = _R.choice(K.ZOOM["stufen"])
        _s.spawnen(_R.choice(_alle), pygame.Vector2(_p) + (_R.uniform(-200, 200), _R.uniform(-150, 150)), 0)
        weiter(_s, 0.05)
        if _n % 9 == 8:
            _s._ueberblendung.starten()
        app._gl_bild(0.5, 0.01)
        _werte.append((anders(bild_alt(), app.grafik.foto(app._fenster_masse())), _n))
        rueckfall()
    pruef("Er fing oft neu an (sonst prueft das hier nichts)", g.bogen_nr - _anfang >= 5, g.bogen_nr - _anfang)
    _werte.sort(reverse=True)
    pruef("Trotzdem steht jedes Bild richtig da (hoechstens 4 % anders)", _werte[0][0] <= 4.0, _werte[:4])
    pruef("... und kein gemerktes war veraltet", not g.veraltet, g.veraltet[:4])
    _s.verlassen()
    K.OPENGL.update(_merk)
    app.anzeige_uebernehmen()
    g = app.grafik
    g.pruefen()

    # Mitten im Ausblenden uebernimmt der Prozessor.
    _s = TM.Testmodus(app, karte="staubtal")
    app.stapel = [_s]
    weiter(_s, 0.2)
    app._gl_bild(0.5, 0.01)
    _s._ueberblendung.starten()
    weiter(_s, 0.02)
    app._gl_bild(0.5, 0.01)
    pruef("Beim Ebenenwechsel blendet das alte Bild aus", g.blende is not None and g.blende[1] > 0, g.blende)
    _s.auf_grafikkarte = lambda: False
    app._gl_bild(0.5, 0.01)
    pruef("Zeichnet mittendrin der Prozessor, bleibt es nicht stehen", g.blende is None or g.blende[1] == 0, g.blende)
    del _s.auf_grafikkarte
    _s.verlassen()

# ══════════════════════════════════════════════════════════════════
if will("umschalten"):
    print("\n-- Umschalten im laufenden Spiel")
    _s = TM.Testmodus(app, karte="staubtal")
    app.stapel = [_s]
    weiter(_s, 0.2)
    pruef("Im Testmenue steht der Schalter OPENGL und sagt, ob es laeuft",
          any("opengl" in zeilen for _b, zeilen in TM.Testmodus.MENUE_BEREICHE) and _s._opengl_text() == "AN",
          _s._opengl_text())
    pruef("In den Einstellungen steht eine Erklaerung dazu", "opengl" in M.HILFE)
    _s.kamera.zoom = _s.zoom_ganze_karte()
    _b = bild_gl()
    _d = anders(bild_alt(), _b)
    pruef("Die ganze Karte (Fernsicht) zeichnet der Prozessor, und sie kommt richtig ins Fenster",
          _s.fern_an() and not _s.auf_grafikkarte() and _d <= 6.0 and not app.grafik_grund,
          "%.2f %s" % (_d, app.grafik_grund))
    _s.kamera.zoom = 1.0
    _d = vergleich("nach_der_fernsicht")
    pruef("... und danach wieder die Grafikkarte", _d <= 3.0 and not app.grafik_grund, "%.2f" % _d)
    pruef("An: pygame.draw kennt die Flaechen der Grafikkarte", pygame.draw.line is not _echt_linie)
    app.opt["opengl"] = False
    app.anzeige_uebernehmen()
    pruef("Aus: pygame.draw ist wieder das echte", app.grafik is None and pygame.draw.line is _echt_linie)
    app.opt["opengl"] = True
    app.anzeige_uebernehmen()
    g = app.grafik
    _d = vergleich("wieder_an") if g is not None else 100.0
    pruef("Wieder an: das Bild steht gleich da", _d <= 3.0 and not app.grafik_grund, "%.2f" % _d)
    for _art in ("1600x900", "960x540"):
        app.opt["aufloesung"] = _art
        app.anzeige_uebernehmen()
        _b = bild_gl() if app.grafik is not None else None
        pruef("In %s fuellt es das Fenster" % _art, _b is not None and _b.get_size() == tuple(
            int(x) for x in _art.split("x")) and pygame.transform.average_color(
                _b, (0, _b.get_height() // 2, _b.get_width(), _b.get_height() // 2))[:3] != (0, 0, 0))
    _s.verlassen()

app.gl_freigeben()
pruef("Am Ende ist pygame.draw wieder das echte", pygame.draw.line is _echt_linie)
print()
print("FEHLER:", ", ".join(fehler) if fehler else "keine")
sys.stdout.flush()
pygame.quit()
shutil.rmtree(_WEG, ignore_errors=True)
sys.exit(1 if fehler else 0)
