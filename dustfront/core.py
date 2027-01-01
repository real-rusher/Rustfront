"""
DUSTFRONT - Kern
================

Fenster, Zeit, Eingabe, Bilder. Alles, was nichts mit dem Spiel selbst zu tun
hat, aber unter allem liegt.

Vier Entscheidungen, die hier festgezurrt sind und spaeter nicht mehr
angefasst werden muessen:

1. **Fester Zeitschritt.** Die Simulation laeuft immer in Schritten von
   1/120 s, unabhaengig von der Bildrate. Gezeichnet wird dazwischen
   interpoliert. Ohne das haengt spaeter jede Physik an der Bildrate, und das
   nachtraeglich einzubauen heisst, jede Bewegung neu zu schreiben.

2. **Alles rendert auf eine feste Flaeche.** 640x360, danach einmal
   hochskaliert. Pixel bleiben Pixel, jedes Fensterverhaeltnis geht.

3. **Eingabe laeuft ueber Aktionen, nicht ueber Tasten.** Der Spielcode fragt
   "wird VOR gedrueckt", nicht "ist W unten". Tastenbelegung aendern heisst
   dann ein Eintrag in TASTEN.

4. **Bilder kommen aus der Registratur.** Gibt es assets/<name>.png, wird die
   Datei benutzt, sonst ein im Code erzeugter Platzhalter. Beim Austausch
   gegen echte Pixel-Art aendert sich am Spielcode nichts. Fuer Klaenge gilt
   dasselbe, siehe audio.py.
"""

from __future__ import annotations

import gc
import math
import os
import time
import warnings
from pathlib import Path

import pygame

from . import config as K
from . import plattform
from .audio import Klaenge
from .einstellungen import Einstellungen

# ══════════════════════════════════════════════════════════════════
# Eingabe
# ══════════════════════════════════════════════════════════════════

# Rueckfallebene, falls keine Einstellungen geladen werden konnten. Im
# Normalfall kommt die Tabelle aus einstellungen.py und ist umlegbar.
TASTEN = {
    "vor":      [pygame.K_w, pygame.K_UP],
    "zurueck":  [pygame.K_s, pygame.K_DOWN],
    "links":    [pygame.K_a, pygame.K_LEFT],
    "rechts":   [pygame.K_d, pygame.K_RIGHT],
    "dash":     [pygame.K_LSHIFT, pygame.K_RSHIFT],
    "ziehen":   [pygame.K_g],
    "ebenen":   [pygame.K_q],
    "planen":   [pygame.K_p],
    "nutzen":   [pygame.K_e],
    "nachladen": [pygame.K_r],
    "tracer":   [pygame.K_t],
    "tracer_weit": [pygame.K_z],
    "waffe1":   [pygame.K_1],
    "waffe2":   [pygame.K_2],
    "waffe3":   [pygame.K_3],
    "waffe4":   [pygame.K_4],
    "waffe5":   [pygame.K_5],
    "waffe6":   [pygame.K_6],
    "waffe7":   [pygame.K_7],
    "waffe8":   [pygame.K_8],
    "waffe9":   [pygame.K_9],
    "waffe10":  [pygame.K_0],
    "feuermodus": [pygame.K_v],
    # Die Ebene anschauen. Im Gefecht gehoert das Mausrad seit 0.30 dem
    # Zoom; die Ebenen gehen dort mit Strg + Mausrad oder diesen Tasten.
    "ansicht_hoch": [pygame.K_PAGEUP],
    "ansicht_runter": [pygame.K_PAGEDOWN],
    "heilen":   [pygame.K_h],
    "nahkampf": [pygame.K_f],
    # Granate sofort werfen (seit 0.34.96) - auf G wie das Ziehen: wer
    # neben einem Gefallenen steht, zieht ihn, sonst fliegt die Granate.
    "granate":  [pygame.K_g],
    "faehigkeit": [pygame.K_c],     # Faehigkeit der Klasse (seit 0.34.73)
    "inventar": [pygame.K_TAB],
    "pause":    [pygame.K_ESCAPE],
    "waffe_zuletzt": [pygame.K_SPACE],   # seit 0.34.227, komfort.py
    "markieren": [pygame.K_b],
    "foto":     [pygame.K_F12],
    "debug":    [pygame.K_F3],
    "vollbild": [pygame.K_F11],
}
MAUSTASTEN = {"feuer": 1, "zweit": 3}




def _gpu_hinweise_weg() -> None:
    """Die Umgebungsvariablen fuer SCALED wieder weg (siehe App._gpu_setzen)."""
    os.environ.pop("SDL_HINT_RENDER_SCALE_QUALITY", None)
    os.environ.pop("SDL_RENDER_SCALE_QUALITY", None)


def _renderer_holen():
    """Der SDL-Renderer, den pygame.SCALED fuer das Fenster angelegt hat
    (seit 0.34.148) - oder None, wenn die pygame-Version ihn nicht hergibt.
    Mit ihm zeichnet die Grafikkarte Texturen in voller Fensteraufloesung
    (App._gpu_ausgeben)."""
    try:
        from pygame._sdl2 import video
    except ImportError:
        return None
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            fenster = video.Window.from_display_module()
            return video.Renderer.from_window(fenster)
    except (pygame.error, AttributeError, TypeError, ValueError):
        return None


def _fenster_objekt():
    """Das Fenster als pygame.Window (pygame-ce ab 2.4), sonst None."""
    fenster = getattr(pygame, "Window", None)
    if fenster is None or not hasattr(fenster, "from_display_module"):
        return None
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            return fenster.from_display_module()
    except (pygame.error, AttributeError):
        return None

class Eingabe:
    """Uebersetzt Tasten und Maus in benannte Aktionen."""

    def __init__(self, tabelle: dict | None = None) -> None:
        self.tabelle = dict(tabelle) if tabelle else dict(TASTEN)
        self._gehalten: set[str] = set()
        self._gedrueckt: set[str] = set()
        self._losgelassen: set[str] = set()
        # Zaehlt die Bilder (seit 0.34.95). GRUND: ein Druck gilt ein ganzes
        # Bild, in einem Bild laufen aber oft zwei oder drei Rechenschritte.
        # Wer Druecke je Schritt liest, merkt so, ob er dieses Bild schon
        # gelesen hat - sonst zaehlt ein Druck doppelt.
        self.bild = 0
        self.maus = pygame.Vector2(0, 0)      # in Spielkoordinaten der Flaeche
        self.rad = 0
        # Ein Stick statt WASD (touch.py, seit 0.34.20): der Bewegungswunsch
        # mit seiner Laenge, 0 bis 1. None heisst Tastatur.
        self.analog: pygame.Vector2 | None = None
        # Der rechte Stick (seit 0.34.22): wohin gezielt wird, als Versatz
        # von der eigenen Figur in Pixeln des Bildes. None heisst Maus.
        # GRUND: Aus dem Mauspunkt gerechnet hing das Ziel an der Kamera,
        # und die folgt selbst dem Ziel - beim Laufen wackelte es, mit dem
        # Scharfschuetzengewehr deutlich (gemeldet).
        self.ziel_versatz: pygame.Vector2 | None = None

    def neues_bild(self) -> None:
        self.bild += 1
        self._gedrueckt.clear()
        self._losgelassen.clear()
        self.rad = 0

    def ereignis(self, ev) -> None:
        if ev.type == pygame.KEYDOWN:
            for name, tasten in self.tabelle.items():
                if ev.key in tasten:
                    self._gehalten.add(name)
                    self._gedrueckt.add(name)
        elif ev.type == pygame.KEYUP:
            for name, tasten in self.tabelle.items():
                if ev.key in tasten:
                    self._gehalten.discard(name)
                    self._losgelassen.add(name)
        elif ev.type == pygame.MOUSEBUTTONDOWN:
            for name, knopf in MAUSTASTEN.items():
                if ev.button == knopf:
                    self._gehalten.add(name)
                    self._gedrueckt.add(name)
        elif ev.type == pygame.MOUSEBUTTONUP:
            for name, knopf in MAUSTASTEN.items():
                if ev.button == knopf:
                    self._gehalten.discard(name)
                    self._losgelassen.add(name)
        elif ev.type == pygame.MOUSEWHEEL:
            self.rad += ev.y

    def gehalten(self, name: str) -> bool:
        return name in self._gehalten

    def gedrueckt(self, name: str) -> bool:
        return name in self._gedrueckt

    def losgelassen(self, name: str) -> bool:
        return name in self._losgelassen

    def richtung(self) -> pygame.Vector2:
        """Bewegungswunsch als Vektor der Laenge 0 oder 1 - mit einem Stick
        auch dazwischen: halb gedrueckt heisst langsamer gehen."""
        if self.analog is not None and self.analog.length_squared() > 1e-6:
            v = pygame.Vector2(self.analog)
            if v.length_squared() > 1.0:
                v.normalize_ip()
            return v
        v = pygame.Vector2(
            (1 if self.gehalten("rechts") else 0) - (1 if self.gehalten("links") else 0),
            (1 if self.gehalten("zurueck") else 0) - (1 if self.gehalten("vor") else 0))
        if v.length_squared() > 1e-6:
            v.normalize_ip()
        return v

    def ziel_welt(self, kamera, figur) -> pygame.Vector2:
        """Der Zielpunkt in der Welt: unter der Maus, oder mit dem Stick
        von der Figur aus."""
        if self.ziel_versatz is not None:
            return pygame.Vector2(figur) + self.ziel_versatz * kamera.zoom
        return kamera.zu_welt(self.maus)

    def blick_versatz(self, kamera) -> pygame.Vector2:
        """Wie weit die Kamera in Blickrichtung vorausschaut (Welt-Pixel)."""
        if self.ziel_versatz is not None:
            return self.ziel_versatz * kamera.zoom
        return (self.maus - pygame.Vector2(K.GAME_W / 2, K.GAME_H / 2)) * kamera.zoom

    def tabelle_setzen(self, tabelle: dict) -> None:
        """Nach einer Aenderung im Menue neu uebernehmen."""
        self.tabelle = {k: list(v) for k, v in tabelle.items() if v}
        self.alles_loslassen()

    def alles_loslassen(self) -> None:
        self._gehalten.clear()
        self._gedrueckt.clear()
        self._losgelassen.clear()


# ══════════════════════════════════════════════════════════════════
# Bilder
# ══════════════════════════════════════════════════════════════════

_PLATZHALTER = {}
# Zeichner fuer ganze Familien von Namen (seit 0.34.60): (Anfang, Zeichner).
# Der Zeichner bekommt den vollen Namen und gibt eine Flaeche zurueck oder
# None, wenn er ihn nicht kennt. GRUND: 31 Aussehen mal Mannschaft mal Waffe
# waeren ueber tausend einzelne Eintraege - die meisten nie gebraucht.
_MUSTER: list = []
# Und ihr Sollmass: (Anfang, Funktion Name -> (b, h) oder None).
_MUSTER_MASS: list = []


def platzhalter(name):
    """Registriert einen Zeichner fuer ein Bild, das es noch nicht gibt."""
    def deko(fn):
        _PLATZHALTER[name] = fn
        return fn
    return deko


# Name -> (Zahl der Muster beim Rechnen, Sollmass), siehe Bilder.mass.
_MASS_MERK: dict = {}


def platzhalter_muster(anfang: str, zeichner, mass=None) -> None:
    """Registriert einen Zeichner fuer alle Namen, die mit `anfang`
    beginnen (siehe art_figuren.py). `mass(name)` sagt das Sollmass, damit
    eine hingelegte Datei auch hier auf die richtige Groesse kommt."""
    _MUSTER.append((anfang, zeichner))
    if mass is not None:
        _MUSTER_MASS.append((anfang, mass))


# Wie viele Bilder waehrend eines Bildes der Welt schon neu gedreht wurden
# (seit 0.34.207). render.welt_zeichnen setzt "an" und zaehlt von vorn;
# ausserhalb davon gilt keine Grenze. "neu" zaehlt die Wannen und Beine
# (art_fahrzeuge), "neu_bilder" alles, was ueber Bilder.gedreht geht.
SPARSAM = {"an": False, "neu": 0, "neu_bilder": 0}


def _dreh_mass(w: int, h: int, grad: float) -> tuple:
    """So gross macht pygame.transform.rotate ein Bild von w x h."""
    bogen = math.radians(grad)
    c, s = abs(math.cos(bogen)), abs(math.sin(bogen))
    return int(w * c + h * s), int(w * s + h * c)


def _dreh_zuschnitt(w: int, h: int, quelle: pygame.Rect, k: float, f: int):
    """Der kleinste Ausschnitt um die Bildmitte, der fuer die Drehung reicht
    (seit 0.34.247). Rings um `quelle` bleibt ein leerer Rand, und gedreht hat
    er (`f`-fach) in Breite und Hoehe dieselbe Paritaet wie das ganze Bild:
    nur dann wird er an denselben Stellen abgetastet."""
    rand = 3
    rx = min(quelle.left, w - quelle.right) - rand
    ry = min(quelle.top, h - quelle.bottom) - rand
    rx, ry = max(0, rx), max(0, ry)
    if rx + ry == 0:
        return None
    if k % 90 == 0:
        return pygame.Rect(rx, ry, w - 2 * rx, h - 2 * ry)
    gw, gh = _dreh_mass(w * f, h * f, k)
    for weniger in range(8):
        for i in range(weniger + 1):
            x, y = rx - i, ry - (weniger - i)
            if x < 0 or y < 0:
                continue
            zw, zh = _dreh_mass((w - 2 * x) * f, (h - 2 * y) * f, k)
            if (zw - gw) % 2 == 0 and (zh - gh) % 2 == 0:
                return pygame.Rect(x, y, w - 2 * x, h - 2 * y)
    return None


def drehen_mittig(bild: pygame.Surface, grad: float) -> pygame.Surface:
    """Wie pygame.transform.rotate(bild, grad), aber die Mitte des Bildes
    liegt bei jedem Winkel genau auf dem mittleren Pixel, und Breite und Hoehe
    sind immer ungerade (seit 0.34.141, K.DREHEN). Sonst sprang ein Bild, das
    sich dreht, um einen halben Pixel hin und her - je nachdem, ob rotate eine
    gerade oder ungerade Breite lieferte.

    Wie: das Bild `fein`-fach vergroessern (harte Pixel), drehen und dann je
    Pixel genau einmal abtasten, im Raster um die Mitte herum. Das ist eine
    Drehung mit naechstem Nachbarn, nur mit fester Mitte - es bleibt Pixel-Art."""
    d = K.DREHEN
    if not d["an"]:
        return pygame.transform.rotate(bild, grad)
    # Auch ungedreht (0 Grad) auf ungerade Masse: dieselbe Mitte wie gedreht.
    k = grad % 360
    f = max(1, int(d["fein"]))
    w, h = bild.get_size()
    quelle = bild.get_bounding_rect()
    if quelle.width == 0 or quelle.height == 0:
        return pygame.transform.rotate(bild, grad)
    # Leerer Rand wird nicht mitgedreht (seit 0.34.247): die Wanne eines
    # Panzers fuellt nur ein Drittel ihrer Flaeche, und das Drehen im
    # 16-mal groesseren Bild war der teuerste Schritt.
    ganz = bild
    enger = _dreh_zuschnitt(w, h, quelle, k, f)
    if enger is not None:
        bild = bild.subsurface(enger)
        quelle = quelle.move(-enger.x, -enger.y)
        w, h = enger.size
    gross = pygame.transform.scale(bild, (w * f, h * f))
    gedreht = pygame.transform.rotate(gross, k) if k else gross
    gw, gh = gedreht.get_size()
    # Bei gerader Breite liegt die Mitte zwischen zwei Pixeln. Abgetastet wird
    # dann einen halben Pixel links (oben) davon: so liegt das Bild ungedreht
    # genau wie vorher, wenn es an seiner Mitte aufgelegt wird (p - Breite/2),
    # und gedreht ebenso fest.
    cx = gw / 2.0 - (f / 2.0 if w % 2 == 0 else 0.0)
    cy = gh / 2.0 - (f / 2.0 if h % 2 == 0 else 0.0)
    # Wie weit das Gedrehte hoechstens reicht, aus den Ecken des deckenden
    # Rechtecks gerechnet (seit 0.34.207). Vorher suchte get_bounding_rect
    # das im 16-mal groesseren gedrehten Bild - die Haelfte der Zeit, und an
    # der Kolonne in UEBERFALL wird mit laufenden Ketten und Beinen fast jedes
    # Bild neu gedreht. Das hier ist eher zu gross; beschnitten wird unten,
    # auf dem kleinen Ergebnis. Der halbe Pixel der geraden Breite und ein
    # ganzer fuer das Runden von rotate kommen dazu.
    bogen = math.radians(k)
    c, s = abs(math.cos(bogen)), abs(math.sin(bogen))
    mx = max(abs(quelle.left - w / 2.0), abs(quelle.right - w / 2.0)) * f
    my = max(abs(quelle.top - h / 2.0), abs(quelle.bottom - h / 2.0)) * f
    hx = int(math.ceil((mx * c + my * s + 1.5 * f) / f))
    hy = int(math.ceil((mx * s + my * c + 1.5 * f) / f))
    bw, bh = 2 * hx + 1, 2 * hy + 1
    # Abgetastet wird je Pixel die Stelle seiner Mitte: der mittlere Pixel
    # (hx, hy) bei (cx, cy), die anderen im Abstand von `f`.
    # transform.scale nimmt beim Verkleinern um `f` je Block den Pixel bei
    # f // 2 (gemessen) - darum so viel frueher anfangen.
    x0 = int(math.floor(cx - hx * f)) - f // 2
    y0 = int(math.floor(cy - hy * f)) - f // 2
    if x0 >= 0 and y0 >= 0 and x0 + bw * f <= gw and y0 + bh * f <= gh and gedreht.get_flags() & pygame.SRCALPHA:
        flaeche = gedreht.subsurface((x0, y0, bw * f, bh * f))     # ohne Umkopieren
    else:
        flaeche = pygame.Surface((bw * f, bh * f), pygame.SRCALPHA, gedreht)
        flaeche.fill((0, 0, 0, 0))
        flaeche.blit(gedreht, (-x0, -y0))
    klein = pygame.transform.scale(flaeche, (bw, bh))
    # Auf das Deckende beschneiden, gleich weit um den mittleren Pixel: die
    # Mitte bleibt, wo sie war, und kein Rand ist breiter als noetig (jedes
    # Bild wird je Bild der Anzeige gezeichnet).
    rahmen = klein.get_bounding_rect()
    if rahmen.width == 0 or rahmen.height == 0:
        return pygame.transform.rotate(ganz, grad)
    nx = max(hx - rahmen.left, rahmen.right - 1 - hx)
    ny = max(hy - rahmen.top, rahmen.bottom - 1 - hy)
    if nx < hx or ny < hy:
        klein = klein.subsurface((hx - nx, hy - ny, 2 * nx + 1, 2 * ny + 1)).copy()
    return klein


def _geaenderte_stuecke(jetzt, vorher):
    """Rechtecke, ausserhalb derer beide Flaechen Byte fuer Byte gleich sind,
    oder None, wenn sich das nicht sagen laesst (seit 0.34.241).

    So muss der Vergleich Pixel fuer Pixel (Farbe, mit Spielraum) nur dort
    laufen, wo die Anzeige liegt. Erst je Streifen von acht Zeilen, dann je
    Zeile, dann je Feld von 32 Pixeln - gleiche Bytes vergleicht der Rechner
    fast umsonst."""
    b, h = jetzt.get_size()
    zeile = jetzt.get_pitch()
    if (jetzt.get_bytesize() != 4 or vorher.get_bytesize() != 4 or vorher.get_size() != (b, h)
            or vorher.get_pitch() != zeile or jetzt.get_parent() or vorher.get_parent()):
        return None
    neu, alt = jetzt.get_buffer().raw, vorher.get_buffer().raw
    felder = [(x, x * 4, min(x + 32, b) * 4) for x in range(0, b, 32)]
    stuecke = []
    for y in range(0, h, _RASTER):
        unten = min(y + _RASTER, h)
        if neu[y * zeile:unten * zeile] == alt[y * zeile:unten * zeile]:
            continue
        offen, da = felder, []
        for y_ in range(y, unten):
            o = y_ * zeile
            if neu[o:o + zeile] == alt[o:o + zeile]:
                continue
            rest = []
            for feld in offen:
                if neu[o + feld[1]:o + feld[2]] == alt[o + feld[1]:o + feld[2]]:
                    rest.append(feld)
                else:
                    da.append(feld)
            offen = rest
            if not offen:
                break
        stuecke.extend((x, y, min(32, b - x), unten - y) for x, _a, _e in da)
    return [pygame.Rect(s) for s in stuecke]


# Rastergroesse in Spielpixeln, siehe _zusammenfassen (teilt 640 und 360).
_RASTER = 8


def _zusammenfassen(stuecke: list) -> list:
    """Viele kleine Rechtecke (Buchstaben, Felder einer Leiste) zu wenigen
    groesseren, die sie ganz decken: wenige sind schneller hochzuziehen.

    Seit 0.34.241 auf einem festen Raster, je Zeile eine Zahl als Bitmaske.
    Vorher wurde jedes Rechteck mit jedem verglichen - mit vielen Namen und
    Balken im Bild, also gerade herausgezoomt, gemessen ueber 2 ms je Bild."""
    zeilen: dict = {}
    for r in stuecke:
        x0 = r.left // _RASTER
        maske = ((1 << ((r.right - 1) // _RASTER - x0 + 1)) - 1) << x0
        for y in range(r.top // _RASTER, (r.bottom - 1) // _RASTER + 1):
            zeilen[y] = zeilen.get(y, 0) | maske
    fertig, offen, vorige = [], {}, None
    for y in sorted(zeilen):
        maske, laeufe = zeilen[y], {}
        while maske:
            x0 = (maske & -maske).bit_length() - 1
            rest = maske >> x0
            breit = (~rest & (rest + 1)).bit_length() - 1
            maske &= ~(((1 << breit) - 1) << x0)
            # Derselbe Lauf wie in der Zeile darueber: das Stueck waechst.
            r = offen.get((x0, breit)) if vorige == y - 1 else None
            if r is None:
                r = pygame.Rect(x0 * _RASTER, y * _RASTER, breit * _RASTER, _RASTER)
                fertig.append(r)
            else:
                r.height += _RASTER
            laeufe[(x0, breit)] = r
        offen, vorige = laeufe, y
    return fertig


class Bilder:
    """Registratur fuer Sprites.

    `bild("wand")` liefert `assets/wand.png`, falls vorhanden, sonst den im
    Code erzeugten Platzhalter. Gedrehte Fassungen werden zwischengespeichert,
    damit pro Bild nicht neu rotiert wird.

    Drei Dinge nimmt die Registratur dem Zeichner ab, damit eine hingelegte
    Datei wirklich ohne Codeaenderung passt:

    1. **Endung egal.** Gesucht wird in der Reihenfolge aus
       `K.ASSETS["bild_endungen"]`, also erst .png, dann .webp, dann .bmp.
    2. **Groesse egal.** Passt die Datei nicht auf das Sollmass aus
       `K.BILD_MASS`, wird sie hart darauf gebracht, Pixel fuer Pixel und
       ohne Weichzeichnen. Wer in doppelter Groesse malt, bekommt sauberes
       Herunterrechnen; wer danebenliegt, reisst trotzdem kein Loch in die
       Karte.
    3. **Kaputte Datei kostet nichts.** Laesst sie sich nicht lesen, kommt
       der Platzhalter, und der Grund landet in `fehler`.
    """

    DREH_SCHRITT = 3        # Grad

    def __init__(self, ordner: Path | None = None) -> None:
        self.ordner = ordner
        self._cache: dict[str, pygame.Surface] = {}
        self._dreh: dict[tuple, pygame.Surface] = {}
        self._winkel: dict[str, list] = {}      # Name -> gedrehte Winkel
        self.aus_datei: set[str] = set()
        self.fehler: list[str] = []

    # ---- Suchen -----------------------------------------------------
    def datei(self, name: str) -> Path | None:
        """Die erste Datei, die zu diesem Namen passt, oder None."""
        if self.ordner is None:
            return None
        for endung in K.ASSETS["bild_endungen"]:
            pfad = self.ordner / (name + endung)
            if pfad.is_file():
                return pfad
        return None

    @staticmethod
    def mass(name: str) -> tuple[int, int] | None:
        """Das Sollmass des Bildes, oder None, wenn keines festgelegt ist.

        Gemerkt je Name (seit 0.34.75): jede Figur fragt jedes Bild danach,
        und fuer Skins hiess das, den Namen jedesmal neu zu zerlegen.
        BILD_MASS aendert sich nach dem Laden nicht; kommt ein Muster spaeter
        dazu (Import-Reihenfolge), gilt der Merkzettel nicht mehr."""
        merk = _MASS_MERK.get(name)
        if merk is not None and merk[0] == len(_MUSTER_MASS):
            return merk[1]
        m = K.BILD_MASS.get(name)
        if not m:
            for anfang, mass in _MUSTER_MASS:
                if name.startswith(anfang):
                    m = mass(name)
                    if m:
                        break
        raus = (int(m[0]), int(m[1])) if m else None
        if len(_MASS_MERK) > 20000:
            _MASS_MERK.clear()
        _MASS_MERK[name] = (len(_MUSTER_MASS), raus)
        return raus

    def _laden(self, name: str) -> pygame.Surface | None:
        pfad = self.datei(name)
        if pfad is None:
            return None
        try:
            surf = pygame.image.load(str(pfad)).convert_alpha()
        except (pygame.error, OSError) as grund:
            self.fehler.append("%s: %s" % (pfad.name, grund))
            return None
        soll = self.mass(name)
        if soll is not None and surf.get_size() != soll:
            # Hart skalieren, nicht weichzeichnen: sonst verschmieren die
            # Kanten und die Pixel-Art sieht aus wie ein Foto.
            surf = pygame.transform.scale(surf, soll)
        self.aus_datei.add(name)
        return surf

    def bild(self, name: str) -> pygame.Surface:
        hit = self._cache.get(name)
        if hit is not None:
            return hit
        surf = self._laden(name)
        if surf is None:
            surf = self.platzhalter(name)
        self._cache[name] = surf
        return surf

    def platzhalter(self, name: str) -> pygame.Surface:
        """Die im Code gezeichnete Fassung, unabhaengig von jeder Datei.

        Wird auch von `--vorlagen` gebraucht: dort soll die Vorlage aus dem
        Code kommen, selbst wenn schon eine Datei danebenliegt.
        """
        zeichner = _PLATZHALTER.get(name)
        if zeichner is None:
            for anfang, muster in _MUSTER:
                if name.startswith(anfang):
                    surf = muster(name)
                    if surf is not None:
                        return surf
            soll = self.mass(name) or (K.TILE, K.TILE)
            surf = pygame.Surface(soll, pygame.SRCALPHA)
            surf.fill(K.C_FEHLT)                       # auffaellig fehlend
            self.fehler.append("%s: weder Datei noch Platzhalter" % name)
            return surf
        return zeichner()

    def gedreht(self, name: str, winkel: float) -> pygame.Surface:
        k = int(round(winkel / self.DREH_SCHRITT)) * self.DREH_SCHRITT % 360
        key = (name, k)
        hit = self._dreh.get(key)
        if hit is None:
            # Waehrend eines Bildes der Welt nur wenige neue Drehungen
            # (SPARSAM, seit 0.34.207): kommen auf einmal viele Figuren ins
            # Bild, die sich drehen, zeigt eine fuer dieses eine Bild den
            # naechsten schon gedrehten Winkel - hoechstens `naechster` Grad
            # daneben. Gibt es keinen, wird gedreht.
            if SPARSAM["an"] and SPARSAM["neu_bilder"] >= K.DREHEN["neu_je_bild"]:
                nah = self._naechster(name, k)
                if nah is not None:
                    return nah
            if SPARSAM["an"]:
                SPARSAM["neu_bilder"] += 1
            hit = drehen_mittig(self.bild(name), -k)
            self._dreh[key] = hit
            self._winkel.setdefault(name, []).append(k)
        return hit

    def _naechster(self, name: str, k: int):
        beste, abstand = None, K.DREHEN["naechster"] + 0.5
        for w in self._winkel.get(name, ()):
            d = abs((w - k + 180) % 360 - 180)
            if d < abstand:
                beste, abstand = w, d
        return None if beste is None else self._dreh.get((name, beste))

    def vergessen(self) -> None:
        """Alles neu laden. Fuer den Fall, dass jemand im laufenden Spiel
        eine Datei dazulegt oder austauscht."""
        self._cache.clear()
        self._dreh.clear()
        self._winkel.clear()
        self.aus_datei.clear()
        self.fehler.clear()


# ══════════════════════════════════════════════════════════════════
# Szenen
# ══════════════════════════════════════════════════════════════════

class Szene:
    """Ein Zustand des Spiels. Die App haelt einen Stapel davon."""

    deckt_zu = True          # False = darunterliegende Szene wird mitgezeichnet
    # True = diese Szene rechnet weiter, auch wenn eine andere ueber ihr
    # liegt. Genau eine Art von Szene braucht das: eine, die an einer
    # Leitung haengt. Ein LAN-Gefecht, das stillsteht, waehrend jemand
    # sein Loadout aendert, hoert auf zu antworten - und der Gastgeber
    # wirft ihn nach acht Sekunden als stumm hinaus. Eingaben bekommt sie
    # trotzdem nicht: die gehen immer nur an die oberste Szene.
    weiterlaufen = False

    def __init__(self, app: "App") -> None:
        self.app = app

    def betreten(self) -> None:
        pass

    def verlassen(self) -> None:
        pass

    def ereignis(self, ev) -> None:
        pass

    def schritt(self, dt: float) -> None:
        """Fester Simulationsschritt. dt ist K.FIXED_DT, unter grosser Last das
        Doppelte - nur, wenn takt_grob_erlaubt() es zulaesst."""

    def takt_grob_erlaubt(self) -> bool:
        """Darf App sie bei Ueberlast in doppelten Schritten rechnen?"""
        return False

    def auf_grafikkarte(self) -> bool:
        """Darf `ziel` beim Zeichnen eine Flaeche der Grafikkarte sein
        (gl_flaeche.GLFlaeche)? Was ueber einer anderen Szene liegt, ja; ganze
        Seiten zeichnet weiter der Prozessor - dort kommt es auf Tempo nicht an."""
        return not self.deckt_zu

    def zeichnen(self, ziel: pygame.Surface, alpha: float) -> None:
        """alpha = 0..1 zwischen vorletztem und letztem Schritt."""


# ══════════════════════════════════════════════════════════════════
# Anwendung
# ══════════════════════════════════════════════════════════════════

class App:
    # Zeichnen auf der Grafikkarte (gl_flaeche.py): None, solange es aus ist.
    grafik = None
    # Warum es nicht ging, obwohl es an ist - steht bei der Bildrate (F3).
    grafik_grund = ""

    def __init__(self, titel="DUSTFRONT", asset_ordner: Path | None = None,
                 headless=False) -> None:
        self.headless = headless
        pygame.init()
        # Keine Tastenwiederholung im Spiel. Das Hauptmenue schaltet sie
        # fuer sich ein; im Spiel waere jede Wiederholung ein neuer Druck -
        # E gehalten hiesse dann: Treppe hoch, runter, hoch.
        pygame.key.set_repeat()
        self.opt = Einstellungen()
        self.flaeche = pygame.Surface((K.GAME_W, K.GAME_H))
        self.fenster_groesse = self.opt.aufloesung_paar()
        self.vollbild = self.opt["fenstermodus"] != "fenster"
        self.anzeige_setzen()
        pygame.display.set_caption(titel)
        self.flaeche = self.flaeche.convert()
        # Finger statt Maus und Tastatur (seit 0.34.20): auf iOS immer, auf
        # dem Rechner mit DUSTFRONT_TOUCH=1.
        self.touch = None
        if plattform.touch_an():
            from .touch import Touchsteuerung
            self.touch = Touchsteuerung(self)
        plattform.zu_fenster = self.zu_fenster

        self.bilder = Bilder(asset_ordner)
        # Mit Fenster die geteilte Werkstatt, die alle Klaenge im Hintergrund
        # baut (seit 0.34.58) - vorher hielt der erste Schuss jeder Waffe
        # das Spiel bis zu 380 ms an. Ohne Fenster (Tests, Werkzeuge) eine
        # eigene, die erst baut, wonach gefragt wird.
        if headless:
            self.klaenge = Klaenge(asset_ordner)
        else:
            self.klaenge = Klaenge.geteilt(asset_ordner)
            self.klaenge.vorbauen()
            # Spielmusik (seit 0.34.221): erzeugt sich beim ersten Mal im
            # Hintergrund, ohne Fenster (Tests) nie.
            from . import musik
            musik.MUSIK.starten()
            # Die Bilder der fallenden Hoellenkapsel (seit 0.34.222): vorher
            # baute der erste Absprung jedes einzeln, mitten im Fall. Beim
            # zweiten Spiel im selben Lauf sind sie schon da.
            import threading
            from . import art_kapsel, art_truppenkapsel

            def bauen():
                art_kapsel.fall_vorbauen()
                art_truppenkapsel.vorbauen()            # seit 0.34.223
            threading.Thread(target=bauen, name="kapselbilder", daemon=True).start()
        self.klaenge.lautstaerke_setzen(self.opt["ton_gesamt"] / 100.0,
                                        self.opt["ton_effekte"] / 100.0)
        self.eingabe = Eingabe(self.opt.tastentabelle())
        self.uhr = pygame.time.Clock()
        self.stapel: list[Szene] = []
        self.laeuft = True
        # Fadenkreuz, festgehaltene Maus, Bildschirmfoto (seit 0.34.227).
        from .zeiger import Zeiger
        self.zeiger = Zeiger(self)
        self.foto_bald = False
        self.ansage = ("", 0.0)        # eine Zeile unten im Bild, ueber jeder Szene
        self.fps_grenze = int(self.opt["bildrate"] or 0)
        self.debug = False
        self.zeitlupe = 0.0            # Restsekunden kurzer Verlangsamung
        self.speicher_bald = False     # ein Gefecht hat begonnen, siehe _speicher_ordnen
        self._rest = 0.0
        self.fps = 0.0
        # Das Konto. Es haengt an der App und nicht an einer Szene: eine
        # Anmeldung soll einen Szenenwechsel ueberleben, und das Journal
        # soll auch dann weiterlaufen, wenn man gerade im Menue steht.
        # Angelegt wird es traege - wer nur die Testkarte startet, soll
        # deswegen keine Datei anlegen und keinen Faden starten.
        self._konto = None
        self._freunde = None

    @property
    def konto(self):
        """Das Konto des Spielers. Wird beim ersten Zugriff angelegt."""
        if self._konto is None:
            from .konto import Konto
            self._konto = Konto()
            # Was im Konto steht, gilt fuer die Einstellungen: wer sich
            # an einem anderen Rechner anmeldet, bringt sein Bildwackeln
            # und seine Lautstaerken mit.
            if self._konto.angemeldet and self._konto.werte:
                self.opt.konto_uebernehmen(self._konto.werte)
        return self._konto

    @property
    def freunde(self):
        """Freunde und Einladungen vom Server (freunde.Dienst, seit 0.34.253)."""
        if self._freunde is None:
            from .freunde import Dienst
            self._freunde = Dienst(self)
        return self._freunde

    def konto_sichern(self) -> None:
        """Die eigenen Einstellungen ins Konto uebernehmen und ablegen.

        Aufgerufen, wenn im Menue etwas geaendert wurde. Ohne Anmeldung
        bleibt es bei der Datei auf diesem Rechner - das ist kein
        Sonderfall, sondern der Normalfall vor der ersten Anmeldung.
        """
        jetzt = self.opt.konto_werte()
        if self._konto is None:
            # Noch nicht geladen (seit 0.34.143): erst laden - das Laden
            # uebernimmt den alten Stand des Kontos in die Einstellungen -,
            # dann gilt wieder, was gerade gewaehlt wurde. Vorher ging die
            # Aenderung hier verloren, und beim ersten Zugriff aufs Konto
            # (Rundenstart) setzte der alte Stand das Aussehen zurueck
            # (gemeldet: "ich spawne oft mit dem Standard-Skin").
            self.konto
            self.opt.konto_uebernehmen(jetzt)
        self._konto.werte.update(jetzt)
        self._konto.profil_sichern()

    # ---- Anzeige ----------------------------------------------------
    def anzeige_setzen(self) -> None:
        # Erst die Texturen der Grafikkarte freigeben, solange ihr Renderer noch
        # lebt: set_mode legt das Fenster neu an und raeumt den Renderer ab -
        # wer danach noch eine Textur haelt, gibt sie ein zweites Mal frei.
        war_gpu = self.__dict__.get("gpu", False)
        self.gl_freigeben()
        self.gpu_freigeben()
        self.gpu = False
        if self.headless:
            self.fenster = pygame.display.set_mode(K.START_FENSTER)
            self.viewport_rechnen()
            return
        try:
            # Das Spiel-Icon (seit 0.34.221) - vor set_mode, sonst greift es
            # unter Windows erst beim naechsten Fenster.
            from . import spielsymbol
            pygame.display.set_icon(spielsymbol.zeichnen(64))
        except pygame.error:
            pass
        modus = self.opt["fenstermodus"] if self.vollbild else "fenster"
        if self._gl_gewuenscht() and self._gl_setzen(modus):
            return
        if war_gpu and self._gpu_gewuenscht():
            # GRUND (seit 0.34.150, mit valgrind gefunden): pygame-ce 2.5 liest
            # beim Wechsel von SCALED zu SCALED Speicher, den es gerade
            # freigegeben hat, sobald das Fenster vergroessert war - und das ist
            # es mit GPU SKALIERT immer. Ueber ein gewoehnliches Fenster
            # dazwischen geht es sauber. Kostet ein Neuanlegen mehr, nur beim
            # Umstellen der Anzeige.
            try:
                pygame.display.set_mode(tuple(self.fenster_groesse), pygame.RESIZABLE)
            except pygame.error:
                pass
        if self._gpu_gewuenscht() and self._gpu_setzen(modus):
            self.viewport_rechnen()
            return
        _gpu_hinweise_weg()
        for groesse, flags in self._fenster_versuche(modus):
            try:
                self.fenster = pygame.display.set_mode(groesse, flags)
            except pygame.error:
                continue
            self._fenster_hinlegen(modus)
            self.viewport_rechnen()
            return
        self.vollbild = False
        self.fenster = pygame.display.set_mode(self._fenster_passend(), pygame.RESIZABLE)
        self._fenster_hinlegen("fenster")
        self.viewport_rechnen()

    def _fenster_versuche(self, modus: str) -> list:
        """[(Groesse, Flags)]: womit das Fenster der Reihe nach versucht wird."""
        if plattform.nur_vollbild():
            # iOS: der ganze Bildschirm, in der Groesse, die er hat.
            return [((0, 0), pygame.FULLSCREEN)]
        if modus == "randlos":
            return [(self.desktop_groesse(), pygame.NOFRAME),
                    (self.desktop_groesse(), pygame.FULLSCREEN)]
        if modus == "vollbild":
            return [(self.desktop_groesse(), pygame.FULLSCREEN),
                    ((0, 0), pygame.FULLSCREEN)]
        return [(self._fenster_passend(), pygame.RESIZABLE)]

    # ---- Zeichnen auf der Grafikkarte (gl_flaeche.py) ------------------------
    def _gl_gewuenscht(self) -> bool:
        """OPENGL an, und geht es hier ueberhaupt? Nicht mit Touch-Steuerung
        (iOS) und nicht ohne moderngl."""
        self.grafik_grund = ""
        if self.headless or not self.opt["opengl"] or plattform.touch_an() or plattform.nur_vollbild():
            return False
        from . import gl_flaeche
        if not gl_flaeche.vorhanden():
            self.grafik_grund = "MODERNGL FEHLT"
            return False
        return True

    def _gl_setzen(self, modus: str) -> bool:
        """Das Fenster mit OpenGL. False, wenn es nicht geht oder der Treiber
        nur auf dem Prozessor rechnet - dann der alte Weg."""
        import moderngl
        from . import gl_flaeche
        try:
            for was, wert in (("GL_CONTEXT_MAJOR_VERSION", 3), ("GL_CONTEXT_MINOR_VERSION", 3),
                              ("GL_CONTEXT_PROFILE_MASK", pygame.GL_CONTEXT_PROFILE_CORE),
                              ("GL_CONTEXT_FORWARD_COMPATIBLE_FLAG", 1), ("GL_DOUBLEBUFFER", 1)):
                # Mac OS gibt OpenGL 3.3 nur mit FORWARD_COMPATIBLE heraus.
                if hasattr(pygame, was):
                    pygame.display.gl_set_attribute(getattr(pygame, was), wert)
        except pygame.error:
            pass
        for groesse, flags in self._fenster_versuche(modus):
            try:
                self.fenster = pygame.display.set_mode(groesse, flags | pygame.OPENGL | pygame.DOUBLEBUF)
                ctx = moderngl.create_context(require=330)
            except Exception as fehler:      # noqa: BLE001  jeder Treiber scheitert anders
                self.grafik_grund = "GEHT NICHT: %s" % str(fehler)[:60].upper()
                continue
            if modus == "fenster" and tuple(pygame.display.get_window_size()) != tuple(groesse):
                # GRUND: aus dem Vollbild zurueck behaelt ein OpenGL-Fenster in
                # pygame-ce 2.5 die Groesse des Bildschirms.
                fenster_obj = _fenster_objekt()
                if fenster_obj is not None:
                    try:
                        fenster_obj.size = tuple(groesse)
                    except (pygame.error, ValueError, TypeError):
                        pass
            name = str(ctx.info.get("GL_RENDERER", "")).lower()
            if any(e in name for e in K.OPENGL["ersatz"]) and not K.OPENGL["ohne_grafikkarte"]:
                self.grafik_grund = "KEINE GRAFIKKARTE GEFUNDEN"
                ctx.release()
                break
            try:
                self.grafik = gl_flaeche.Grafik(ctx)
            except Exception as fehler:      # noqa: BLE001
                gl_flaeche.Grafik.aushaengen()
                self.grafik_grund = "GEHT NICHT: %s" % str(fehler)[:60].upper()
                break
            self._fenster_hinlegen(modus)
            self.viewport_rechnen()
            # Auch wenn das Programm ohne laufen() endet: vor pygame.quit.
            import atexit
            atexit.register(self.gl_freigeben)
            return True
        return False

    def gl_freigeben(self) -> None:
        """Alles auf der Grafikkarte loslassen, solange es das Fenster gibt."""
        g = self.grafik
        self.grafik = None
        if g is not None:
            try:
                g.freigeben()
                g.ctx.release()
            except Exception:                # noqa: BLE001  das Fenster ist schon weg
                pass

    def _gl_bild(self, alpha: float, bild_dauer: float) -> bool:
        """Ein Bild ueber die Grafikkarte. False: OPENGL ist aus.

        Kann eine Szene etwas nicht dorthin zeichnen (GLNichtMoeglich), malt
        dieses Bild der Prozessor, und die Grafikkarte zeigt es nur. Nach
        K.OPENGL["nochmal"] s probiert sie es wieder: oft war es nur ein
        kurzer Effekt."""
        g = self.grafik
        if g is None:
            return False
        from .gl_flaeche import GLNichtMoeglich
        g.beginnen()
        szenen = self._sichtbar()
        masse = self._fenster_masse()
        weich = self.opt["pixelraster"] == "ruhig"
        self.hochaufgeloest = []
        jetzt = time.perf_counter()
        if self.touch is None and szenen and all(
                s.auf_grafikkarte() and jetzt - s.__dict__.get("_gl_nicht", ("", -1e9))[1] > K.OPENGL["nochmal"]
                for s in szenen):
            szene = None
            try:
                ziel = g.vorrat("anzeige", (K.GAME_W, K.GAME_H))
                g.leeren(ziel, 0.0, 0.0, 0.0, 0.0)
                for szene in szenen:
                    szene.zeichnen(ziel, alpha)
                szene = None
                self._ansage_zeichnen(bild_dauer, ziel)
                g.zusammensetzen(masse, self.viewport, ziel, weich, self._gl_hoch())
                self._gl_zeigen(masse)
                self.grafik_grund = ""
                return True
            except GLNichtMoeglich as grund:
                g.verwerfen()
                if szene is not None:
                    szene._gl_nicht = (str(grund), jetzt)
                self.grafik_grund = str(grund).upper()
        self.hochaufgeloest = []
        self.flaeche.fill(K.C_VOID)
        for szene in szenen:
            szene.zeichnen(self.flaeche, alpha)
        self._ansage_zeichnen(bild_dauer)
        g.bild_zeigen(masse, self.viewport, self.flaeche, weich, self._gl_hoch())
        self._gl_zeigen(masse)
        return True

    def _gl_zeigen(self, masse) -> None:
        if self.__dict__.get("foto_bald"):
            self._foto(self.grafik.foto(masse))
        pygame.display.flip()

    def _gl_hoch(self) -> list:
        """Was in Fensteraufloesung gemalt wird (hoch_auflegen), als Bilder:
        [(Flaeche, Rechteck im Fenster)]. Gemalt wird das noch vom Prozessor -
        darum hoechstens K.OPENGL["hoch_takt"] mal je Sekunde, dazwischen bleibt
        das Bild stehen (die Minikarte: ihre Punkte sind ohnehin klein)."""
        raus = []
        liste, self.hochaufgeloest = self.hochaufgeloest, []
        merk = self.__dict__.setdefault("_gl_hoch_merk", {})
        jetzt = time.perf_counter()
        if len(liste) != len(merk):
            merk.clear()                 # etwas ging auf oder zu: alles frisch
        for nr, (rect, maler) in enumerate(liste):
            ziel = self.zu_fenster(rect)
            e = merk.get(nr)
            if e is None or e[1] != tuple(rect) or e[0].get_size() != ziel.size:
                e = merk[nr] = [pygame.Surface(ziel.size, pygame.SRCALPHA), tuple(rect), 0.0]
            if jetzt - e[2] >= 1.0 / K.OPENGL["hoch_takt"]:
                e[2] = jetzt
                e[0].fill((0, 0, 0, 0))
                try:
                    maler(e[0], self.skala)
                except (pygame.error, ValueError):
                    continue
                self.grafik.geaendert(e[0])
            raus.append((e[0], ziel))
        return raus

    def _fenster_passend(self) -> tuple:
        """Die Fenstergroesse, die auf den Bildschirm passt (seit 0.34.200).

        GRUND: AUFLOESUNG 1280 x 720 (die Vorgabe) ist auf einem Bildschirm
        mit 1366 x 768 samt Titelleiste und Taskleiste hoeher als der Platz -
        unten fehlte ein Stueck des Bildes. Zu gross: so weit verkleinert,
        dass es mit K.FENSTER_PLATZ Rand passt, im selben Seitenverhaeltnis.
        Die Einstellung selbst bleibt, wie sie ist."""
        b, h = (int(x) for x in self.fenster_groesse)
        db, dh = self.desktop_groesse()
        frei_b, frei_h = db - K.FENSTER_PLATZ[0], dh - K.FENSTER_PLATZ[1]
        if (b <= frei_b and h <= frei_h) or frei_b < 320 or frei_h < 180:
            return (b, h)
        f = min(frei_b / float(b), frei_h / float(h))
        return (max(320, int(b * f)), max(180, int(h * f)))

    def _fenster_hinlegen(self, modus: str) -> None:
        """Das Fenster an seinen Platz (seit 0.34.200, gemeldet: "im
        Vollbild-Modus ist man immer rangezoomt und sieht nicht alles").

        GRUND: pygame laesst ein Fenster beim neuen set_mode, wo es war.
        RANDLOS ist ein Fenster in Bildschirmgroesse ohne Rahmen - kam es aus
        dem Fenster (1280 x 720 in der Mitte) oder legte das System es beim
        Start an seine Kaskadenstelle, ragte es rechts und unten ueber den
        Bildschirm hinaus: das Bild sah vergroessert aus, die Anzeige am
        rechten und unteren Rand fehlte. Darum randlos immer in die Ecke
        des Bildschirms, und zurueck ins Fenster in die Mitte - sonst laege
        dessen Titelleiste oben ausserhalb des Bildschirms."""
        if plattform.nur_vollbild():
            return
        vorher = self.__dict__.get("_modus_vorher", "fenster")
        self._modus_vorher = modus
        if modus == "randlos":
            ziel = (0, 0)
        elif modus == "fenster" and vorher != "fenster":
            ziel = getattr(pygame, "WINDOWPOS_CENTERED", None)
            if ziel is None:
                return
            ziel = (ziel, ziel)
        else:
            return
        fenster_obj = _fenster_objekt()
        if fenster_obj is None:
            return
        try:
            fenster_obj.position = ziel
        except (pygame.error, ValueError, TypeError):
            pass

    # ---- Hochskalieren auf der Grafikkarte (seit 0.34.90) -------------
    def _gpu_gewuenscht(self) -> bool:
        """Soll die Grafikkarte das Bild aufs Fenster vergroessern? Nur auf
        Wunsch (GRAFIKKARTE SKALIERT) und nicht mit Touch-Steuerung: die
        rechnet Finger selbst ins Fenster um (touch.py), und auf iOS bleibt
        alles, wie es erprobt ist."""
        # BESTE QUALITAET BEIM ZOOM geht vor (seit 0.34.141): sie legt die Welt
        # selbst in Fensteraufloesung auf - mit SCALED ging das nicht, und der
        # Schalter wirkte stillschweigend gar nicht.
        # Seit 0.34.148 geht beides zusammen: die Grafikkarte zeichnet die
        # Welt dann selbst in Fensteraufloesung (_gpu_ausgeben) - ohne den
        # Renderer dazu bleibt BESTE QUALITAET beim alten Weg. Seit 0.34.149
        # nur mit dem Schalter BILD AUF DER GPU (gpu_bild).
        if self.opt["zoom_hochaufloesend"] and not self.opt["gpu_bild"]:
            return False
        return (bool(self.opt["grafikkarte"]) and not self.headless
                and not plattform.touch_an() and not plattform.nur_vollbild()
                and hasattr(pygame, "SCALED"))

    def _gpu_setzen(self, modus: str) -> bool:
        """Das Fenster mit pygame.SCALED: gezeichnet wird weiter in 640 x 360,
        die Grafikkarte vergroessert es beim flip() aufs Fenster - samt
        schwarzem Rand und Mauskoordinaten, die pygame zurueckrechnet. Das
        spart das Vergroessern auf dem Prozessor (transform.scale), bei
        1920 x 1080 rund 2 Millionen Pixel je Bild.

        False, wenn es nicht geht oder nur ein langsamer Ersatz ohne
        Grafikkarte da ist ("no fast renderer") - dann der alte Weg."""
        raster = self.opt["pixelraster"]
        # GRUND fuer die zwei Umgebungsvariablen: pygame fragt beim Anlegen
        # "SDL_HINT_RENDER_SCALE_QUALITY" als Schalter fuer krumme Faktoren
        # (sonst nur 2x, 3x ... im Fenster), SDL die Glaettung beim
        # Vergroessern. GANZE PIXEL: nur ganze Faktoren; OHNE FLIMMERN:
        # geglaettet; sonst scharf und fuellend.
        os.environ["SDL_HINT_RENDER_SCALE_QUALITY"] = "0" if raster == "ganzzahlig" else "1"
        os.environ["SDL_RENDER_SCALE_QUALITY"] = "linear" if raster == "ruhig" else "nearest"
        ganz_vollbild = False
        if modus == "vollbild" and raster == "ganzzahlig":
            # GRUND (seit 0.34.200): pygame schaltet bei SCALED | FULLSCREEN
            # die ganzen Faktoren immer ab - GANZE PIXEL wirkte im Vollbild
            # mit GPU SKALIERT nicht. Ohne FULLSCREEN angelegt behaelt der
            # Renderer sie, danach erst wird es Vollbild (unten).
            flags, groesse, ganz_vollbild = pygame.SCALED | pygame.NOFRAME, None, True
        elif modus == "vollbild":
            flags, groesse = pygame.SCALED | pygame.FULLSCREEN, None
        elif modus == "randlos":
            flags, groesse = pygame.SCALED | pygame.NOFRAME, self.desktop_groesse()
        else:
            flags, groesse = pygame.SCALED | pygame.RESIZABLE, self._fenster_passend()
        try:
            with warnings.catch_warnings(record=True) as meldungen:
                warnings.simplefilter("always")
                fenster = pygame.display.set_mode((K.GAME_W, K.GAME_H), flags)
        except pygame.error:
            return False
        langsam = any("no fast renderer" in str(m.message) for m in meldungen)
        if langsam and not K.ANZEIGE["gpu_ohne_grafikkarte"]:
            return False
        # Den Renderer nur mit BILD AUF DER GPU (seit 0.34.149 ein eigener
        # Schalter); ohne ihn ist alles wie vor 0.34.148.
        renderer = _renderer_holen() if self.opt["gpu_bild"] else None
        if renderer is None and self.opt["zoom_hochaufloesend"]:
            return False                  # BESTE QUALITAET braucht dann den alten Weg
        self.fenster = fenster
        self.gpu = True
        self.gpu_renderer = renderer
        self._gpu_texturen = {}
        if renderer is not None:
            # Auch wenn das Programm ohne laufen() endet: vor pygame.quit (das
            # atexit spaeter ausfuehrt, die Reihenfolge ist umgekehrt).
            import atexit
            atexit.register(self.gpu_freigeben)
        if groesse is not None:
            fenster_obj = _fenster_objekt()
            if fenster_obj is not None:
                try:
                    fenster_obj.size = tuple(groesse)
                except (pygame.error, ValueError, TypeError):
                    pass
        if ganz_vollbild:
            fenster_obj = _fenster_objekt()
            try:
                fenster_obj.set_fullscreen(desktop=True)
            except (pygame.error, AttributeError, TypeError):
                pass
        self._fenster_hinlegen(modus)
        return True

    def _fenster_masse(self) -> tuple:
        """Wie gross das Fenster wirklich ist - mit SCALED meldet die
        Anzeigeflaeche nur 640 x 360."""
        if self.grafik is not None:
            # Mit OPENGL behaelt die Anzeigeflaeche die Groesse vom Anlegen.
            return tuple(pygame.display.get_window_size())
        if getattr(self, "gpu", False):
            fenster_obj = _fenster_objekt()
            if fenster_obj is not None:
                return tuple(fenster_obj.size)
            return tuple(self.fenster_groesse)
        return self.fenster.get_size()

    @staticmethod
    def desktop_groesse() -> tuple[int, int]:
        try:
            return pygame.display.get_desktop_sizes()[0]
        except (pygame.error, AttributeError, IndexError):
            info = pygame.display.Info()
            if info.current_w > 0:
                return (info.current_w, info.current_h)
            return tuple(K.START_FENSTER)

    def anzeige_uebernehmen(self) -> None:
        """Nach einer Aenderung in den Einstellungen neu aufsetzen."""
        self.fenster_groesse = self.opt.aufloesung_paar()
        self.vollbild = self.opt["fenstermodus"] != "fenster"
        self.fps_grenze = int(self.opt["bildrate"] or 0)
        self.anzeige_setzen()
        self.zeiger.neu_setzen()
        self.klaenge.lautstaerke_setzen(self.opt["ton_gesamt"] / 100.0,
                                        self.opt["ton_effekte"] / 100.0)

    def viewport_rechnen(self) -> None:
        fw, fh = self.fenster.get_size() if self.grafik is None else self._fenster_masse()
        roh = min(fw / K.GAME_W, fh / K.GAME_H)
        ganz = round(roh)
        # Nach oben eingerastet wird das Bild groesser als das Fenster und
        # verliert seinen Rand. Seit 0.34.200 nur noch um so wenig, wie
        # K.FENSTER_EINRASTEN_UEBER erlaubt (Spielpixel je Seite) - vorher
        # bis 4 %: ein maximiertes Fenster auf 1366 x 768 schnitt oben und
        # unten fast 4 Spielpixel der Anzeige ab ("sieht nicht alles").
        ueber = max(K.GAME_W * ganz - fw, K.GAME_H * ganz - fh) / 2.0 / max(1, ganz)
        if self.opt["pixelraster"] == "ganzzahlig":
            self.skala = max(1.0, float(int(roh)))
        elif (ganz >= 1 and abs(roh - ganz) <= K.FENSTER_EINRASTEN * ganz
              and ueber <= K.FENSTER_EINRASTEN_UEBER):
            # Fast ein ganzes Vielfaches: genau das (K.FENSTER_EINRASTEN).
            self.skala = float(ganz)
        else:
            self.skala = max(0.25, roh)
        w, h = int(K.GAME_W * self.skala), int(K.GAME_H * self.skala)
        self.viewport = pygame.Rect((fw - w) // 2, (fh - h) // 2, w, h)

    def vollbild_wechseln(self) -> None:
        if plattform.nur_vollbild():
            return
        self.opt["fenstermodus"] = ("fenster" if self.opt["fenstermodus"] != "fenster"
                                    else "vollbild")
        self.opt.speichern()
        self.anzeige_uebernehmen()

    def zu_spiel(self, pos) -> pygame.Vector2:
        """Fensterkoordinate in Koordinate der Spielflaeche."""
        return pygame.Vector2((pos[0] - self.viewport.x) / self.skala,
                              (pos[1] - self.viewport.y) / self.skala)

    def hoch_auflegen(self, rect, maler) -> bool:
        """Etwas in Fensteraufloesung ueber das Bild legen (seit 0.34.100).

        Die Spielflaeche ist 640 x 360 gross und wird aufs Fenster
        vergroessert - eine Karte darin hat nie mehr Pixel als das. Gewuenscht
        war "deutlich hoehere Resolution fuer die Minimap": wer hier
        anmeldet, malt sein Rechteck (`rect`, Koordinaten der Spielflaeche)
        nach dem Vergroessern noch einmal in voller Fenstergroesse.
        `maler(flaeche, mass)` bekommt eine Flaeche in Fenstergroesse und den
        Faktor Fenster/Spielflaeche. Was gleichzeitig auf der Spielflaeche
        steht, bleibt der Ersatz, wenn es nichts zu vergroessern gibt (die
        Grafikkarte skaliert, Touch-Steuerung, ohne Fenster)."""
        if getattr(self, "grafik", None) is not None:
            self.__dict__.setdefault("hochaufgeloest", []).append((pygame.Rect(rect), maler))
            return True
        if getattr(self, "gpu", False):
            # Mit dem Renderer (seit 0.34.148): in Fensteraufloesung als Textur.
            if self.__dict__.get("gpu_renderer") is None or getattr(self, "touch", None) is not None:
                return False
            self.__dict__.setdefault("hochaufgeloest", []).append((pygame.Rect(rect), maler))
            return True
        if (getattr(self, "touch", None) is not None
                or getattr(self, "skala", 1.0) <= 1.0 or getattr(self, "fenster", None) is None):
            return False
        self.__dict__.setdefault("hochaufgeloest", []).append((pygame.Rect(rect), maler))
        return True

    def _hoch_zeichnen(self, f) -> None:
        liste = self.__dict__.get("hochaufgeloest") or []
        if not liste:
            return
        rand = f.get_rect()
        for rect, maler in liste:
            ziel = self.zu_fenster(rect).clip(rand)
            if ziel.width <= 0 or ziel.height <= 0:
                continue
            try:
                maler(f.subsurface(ziel), self.skala)
            except (pygame.error, ValueError):
                continue
        self.hochaufgeloest = []

    def zu_fenster(self, rect) -> pygame.Rect:
        """Ein Rechteck der Spielflaeche im Fenster (fuer die Tastatur)."""
        r = pygame.Rect(rect)
        return pygame.Rect(round(self.viewport.x + r.x * self.skala),
                           round(self.viewport.y + r.y * self.skala),
                           max(1, round(r.width * self.skala)),
                           max(1, round(r.height * self.skala)))

    # ---- Szenenstapel -----------------------------------------------
    def schieben(self, szene: Szene) -> None:
        self.stapel.append(szene)
        szene.betreten()

    def werfen(self) -> None:
        if self.stapel:
            self.stapel.pop().verlassen()

    def ersetzen(self, szene: Szene) -> None:
        while self.stapel:
            self.werfen()
        self.schieben(szene)

    @property
    def oben(self) -> Szene | None:
        return self.stapel[-1] if self.stapel else None

    # ---- Schleife ---------------------------------------------------
    def ereignisse(self) -> None:
        self.eingabe.neues_bild()
        touch = self.touch
        for ev in plattform.text_umsetzen(pygame.event.get()):
            if touch is not None:
                if ev.type in (pygame.FINGERDOWN, pygame.FINGERUP, pygame.FINGERMOTION):
                    for neu in touch.ereignis(ev):
                        self._weiterreichen(neu)
                    continue
                if getattr(ev, "touch", False) and ev.type in (
                        pygame.MOUSEMOTION, pygame.MOUSEBUTTONDOWN,
                        pygame.MOUSEBUTTONUP, pygame.MOUSEWHEEL) \
                        and touch.schluckt(ev):
                    # Die Maus, die SDL aus einem Finger macht: im Spiel
                    # gehoert der Finger der Steuerung (touch.py).
                    continue
            if ev.type == pygame.QUIT:
                self.laeuft = False
                return
            if ev.type == pygame.WINDOWFOCUSLOST:
                # Wer das Fenster wechselt, waehrend er eine Taste haelt,
                # laesst sie im anderen Fenster los - dieses hier erfaehrt
                # davon nie. Ohne das blieb die Taste als gehalten stehen:
                # die Figur lief weiter, schoss weiter, und beim Gast nahm
                # ein festhaengendes E immer wieder die Treppe.
                self.eingabe.alles_loslassen()
                if touch is not None:
                    # Auf iOS: die App geht in den Hintergrund. Finger, die
                    # dabei lagen, melden sich nie mehr ab.
                    for neu in touch.alles_los():
                        self._weiterreichen(neu)
                self.fokus(False)
                continue
            if ev.type == pygame.WINDOWFOCUSGAINED:
                self.fokus(True)
                continue
            if ev.type in (pygame.WINDOWSIZECHANGED, pygame.VIDEORESIZE):
                surf = pygame.display.get_surface()
                if surf is not None:
                    self.fenster = surf
                    if not self.vollbild and not self.headless:
                        self.fenster_groesse = self._fenster_masse()
                self.viewport_rechnen()
                continue
            if ev.type == pygame.KEYDOWN:
                if ev.key in self.eingabe.tabelle.get("vollbild", ()):
                    self.vollbild_wechseln()
                    continue
                if ev.key in self.eingabe.tabelle.get("debug", ()):
                    self.debug = not self.debug
                    continue
                if ev.key in self.eingabe.tabelle.get("foto", ()):
                    self.foto_bald = True
                    continue
            self._weiterreichen(ev)
        self.eingabe.maus = self.zu_spiel(pygame.mouse.get_pos())
        if touch is not None:
            # Die Sticks nach allem, was in diesem Bild kam: Zielpunkt,
            # Laufen und Feuer stehen jetzt fest. Beim Wechsel zwischen
            # Spiel und Menue kommt hier zurueck, was loszulassen ist.
            for neu in touch.bild():
                self._weiterreichen(neu)

    def fokus(self, da: bool) -> None:
        """Das Fenster ist nach vorn gekommen oder in den Hintergrund
        gegangen (seit 0.34.227): Maus freigeben, auf Wunsch den Ton aus, und
        ein Spiel, das man anhalten kann, haelt an."""
        self.zeiger.fokus(da)
        stumm = not da and not self.opt["ton_hintergrund"]
        self.stumm = stumm
        self.klaenge.lautstaerke_setzen(0.0 if stumm else self.opt["ton_gesamt"] / 100.0,
                                        self.opt["ton_effekte"] / 100.0)
        if stumm:
            self.klaenge.stille()
        weg = getattr(self.oben, "fokus_verloren", None)
        if not da and callable(weg):
            weg()

    def ansagen(self, text: str, dauer: float = 4.0) -> None:
        self.ansage = (text, dauer)

    def _ansage_zeichnen(self, echt: float, ziel=None) -> None:
        text, rest = self.ansage
        if rest <= 0.0:
            return
        self.ansage = (text, rest - echt)
        ziel = self.flaeche if ziel is None else ziel
        from . import ui
        from .font import SCHRIFT
        text = ui.kuerzen(text, K.GAME_W - 40)
        r = pygame.Rect(0, 0, SCHRIFT.breite(text, 1) + 16, 15)
        r.midbottom = (K.GAME_W // 2, K.GAME_H - 6)
        ui.kasten(ziel, r, K.C_TEAL, (11, 8, 6), 3)
        SCHRIFT.zeichnen(ziel, text, r.centerx, r.y + 4, K.C_CREAM, 1, ausrichtung="mitte")

    def _foto(self, quelle) -> None:
        """Das fertige Bild sichern (F12). `quelle`: was gerade im Fenster steht."""
        self.foto_bald = False
        from .zeiger import foto_sichern
        bild = quelle.copy()
        if bild.get_width() < 2 * K.GAME_W:
            # Die Grafikkarte vergroessert, hier liegt nur das kleine Bild.
            bild = pygame.transform.scale_by(bild, 3)
        self.ansagen(foto_sichern(bild))
        self.klaenge.spielen("menue_ok", 0.5)

    def _weiterreichen(self, ev) -> None:
        self.eingabe.ereignis(ev)
        if self.oben is not None:
            self.oben.ereignis(ev)

    def laufen(self, beenden: bool = True) -> None:
        """Die Spielschleife.

        beenden=False laesst pygame am Leben, wenn die Schleife endet. Das
        braucht das Hauptmenue: es hat pygame selbst hochgefahren und will
        danach weiterlaufen, statt mit dem Spiel zusammen abgeraeumt zu
        werden.
        """
        while self.laeuft and self.stapel:
            echt = self.uhr.tick(self.fps_grenze) / 1000.0
            self.fps = self.uhr.get_fps()
            echt = min(echt, 0.25)
            bild_dauer = echt              # wirklich vergangen, ohne Zeitlupe
            if self.zeitlupe > 0.0:
                self.zeitlupe -= echt
                echt *= 0.25

            self.ereignisse()
            if not self.laeuft or not self.stapel:
                break
            self.zeiger.fuehren()
            if self.speicher_bald:
                self._speicher_ordnen()

            # Das Konto laeuft mit der echten Zeit, nicht mit dem festen
            # Schritt: es simuliert nichts, es holt nur Antworten ab.
            if self._konto is not None:
                self._konto.schritt(echt)
                self.freunde.schritt(echt)

            self._rechnen(echt, bild_dauer)
            if not self.headless:
                from . import musik
                musik.aus_app(self)

            # Begrenzt auf 0..1: pygame-ce wirft bei lerp sonst einen Fehler.
            alpha = min(1.0, max(0.0, self._rest / self._schritt_dt()))
            if not self._gl_bild(alpha, bild_dauer):
                self.hochaufgeloest = []
                self.flaeche.fill(K.C_VOID)
                for szene in self._sichtbar():
                    szene.zeichnen(self.flaeche, alpha)
                if self.touch is not None:
                    self.touch.zeichnen(self.flaeche)
                self._ansage_zeichnen(bild_dauer)
                self.ausgeben()
            plattform.tastatur_abgleichen()
        gc.unfreeze()                  # siehe _speicher_ordnen
        self.zeiger.loslassen()
        if not self.laeuft:
            self._fenster_zu()
        self.klaenge.stille()
        # Auch wenn das Hauptmenue weiterlaeuft: es legt gleich ein eigenes
        # Fenster an, und mit dem alten geht alles auf der Grafikkarte unter.
        self.gl_freigeben()
        if beenden:
            from . import musik
            musik.MUSIK.anhalten()
            self.klaenge.werkstatt_anhalten()
            self.gpu_freigeben()
            pygame.quit()

    def _speicher_ordnen(self) -> None:
        """Einmal zu Beginn eines Gefechts (seit 0.34.223): Muell wegraeumen
        und alles, was jetzt da ist (Karte, Bilder, Module), von Pythons
        Speicherbereinigung ausnehmen. Sonst durchsucht sie das alles mitten im
        Kampf immer wieder - gemessen 44 ms Stillstand, meist genau dann, wenn
        viel Neues entsteht. `unfreeze` zuerst, damit die Welt der letzten Runde
        frei wird."""
        self.speicher_bald = False
        gc.unfreeze()
        gc.collect()
        gc.freeze()
        self.takt_neu()

    def takt_neu(self) -> None:
        """Die Uhr neu stellen, nach einem langen Aufbau (seit 0.34.143):
        die Zeit, die er gedauert hat, wird nicht nachgerechnet - sonst
        liefen danach Bild fuer Bild die meisten Schritte, die erlaubt sind,
        und die ersten Sekunden ruckelten."""
        self._rest = 0.0
        uhr = getattr(self, "uhr", None)
        if uhr is not None:
            uhr.tick()

    def _rechnen(self, echt: float, bild_dauer: float) -> int:
        """Die Rechenschritte eines Bildes: so viele feste Schritte, wie in
        `echt` Spielzeit passen (hoechstens MAX_SCHRITTE). Gibt ihre Zahl
        zurueck.

        Die Schritte laufen im Block, das Bild zeigt erst ihr Ende. Ihre
        Klaenge dagegen werden ueber die echte Dauer des Bildes verteilt
        (`Klaenge.versatz`, seit 0.34.58): der k-te von n Schritten klingt
        um k/n der Bilddauer spaeter. Vorher erklangen alle zugleich, und
        bei 10 Bildern je Sekunde wurde aus einem Feuerstoss ein Knall je
        Bild. Geteilt wird die echte Dauer, nicht die Spielzeit: laeuft das
        Spiel unter MAX_SCHRITTE in Zeitlupe, klingt es im selben Takt, in
        dem man es sieht."""
        self._takt_waehlen()
        dt = self._schritt_dt()
        # Je Bild hoechstens dieselbe Spielzeit, ob fein oder grob.
        hoechstens = K.MAX_SCHRITTE if dt <= K.FIXED_DT else (K.MAX_SCHRITTE + 1) // 2
        self._rest += echt
        n, rest = 0, self._rest
        while rest >= dt and n < hoechstens:
            rest -= dt
            n += 1
        abstand = bild_dauer / n if n else 0.0
        schritte = 0
        try:
            while self._rest >= dt and schritte < hoechstens:
                self.klaenge.versatz = schritte * abstand
                beginn = time.perf_counter()
                for szene in self._aktive():
                    szene.schritt(dt)
                # Was ein Schritt kostet, als Anteil der Zeit, die er abdeckt;
                # ein einzelner Haenger zaehlt hoechstens wie volle Last.
                last = min(1.5, (time.perf_counter() - beginn) / dt)
                alt = self.__dict__.get("_takt_last", 0.0)
                self._takt_last = alt + (last - alt) * K.TAKT_GROB["glaetten"]
                # Nie unter null (seit 0.34.152, gemeldet: Absturz "Argument 2
                # must be in range [0, 1]" in lerp): ruft ein Schritt takt_neu()
                # auf (Rundenstart nach langem Aufbau), steht der Rest schon auf
                # null - ein weiterer Abzug machte ihn negativ, und das Bild
                # danach ueberblendete mit -1.
                self._rest = max(0.0, self._rest - dt)
                schritte += 1
        finally:
            # Was zwischen den Bildern klingt (Menue, Tasten), sofort.
            self.klaenge.versatz = 0.0
        if schritte == hoechstens:
            self._rest = 0.0          # aufgelaufene Zeit verwerfen
        return schritte

    def _schritt_dt(self) -> float:
        """Wie lang ein Rechenschritt gerade ist (seit 0.34.242)."""
        return K.FIXED_DT * (2 if self.__dict__.get("_takt_grob") else 1)

    def _takt_waehlen(self) -> None:
        """Grober oder feiner Takt (K.TAKT_GROB). GRUND: das Rechnen laeuft
        mit fester Rate. Kostet es fast die ganze Zeit, bleibt keine zum
        Zeichnen, und mehr als MAX_SCHRITTE je Bild gibt es nicht - die FPS
        fallen dann schlagartig, egal wie schnell gezeichnet wird."""
        grob = bool(self.__dict__.get("_takt_grob"))
        # Eine genuegt: das Gefecht, ueber dem ein Menue offen steht.
        if not any(isinstance(szene, Szene) and szene.takt_grob_erlaubt()
                   for szene in self._aktive()):
            neu = False
        else:
            last = self.__dict__.get("_takt_last", 0.0)
            neu = last > K.TAKT_GROB["aus"] if grob else last > K.TAKT_GROB["an"]
        if neu != grob:
            self._takt_grob = neu
            # Weiter mit dem Wert, der im anderen Takt zu erwarten ist.
            self._takt_last = self.__dict__.get("_takt_last", 0.0) * (0.5 if neu else 2.0)

    def _fenster_zu(self) -> None:
        """Das Fenster wurde geschlossen: aufraeumen, bevor alles weg ist.

        Erst jede Szene verlassen, oberste zuerst - genau wie mit ESC. Das
        ist der Weg, auf dem ein laufendes Gefecht seine Runde als
        abgebrochen bucht und die Gaeste es erfahren (seit 0.31; vorher
        endete die Schleife einfach, und die Runde war fuer alle weg).
        Dann das Konto: was im Journal offen ist, noch hochladen.

        Jeder Schritt fuer sich gefangen. Ein Fehler beim Aufraeumen darf
        das Schliessen nicht verhindern - wer auf X klickt, will, dass
        das Fenster zugeht.
        """
        while self.stapel:
            try:
                self.werfen()
            except Exception:                      # noqa: BLE001
                pass
        if self._konto is not None:
            try:
                # Laeuft im Faden gerade derselbe Abgleich, schadet das
                # nicht: dieselbe Partie zweimal ist dieselbe Zeile (3.2).
                self._konto.hochladen_vor_ende()
            except Exception:                      # noqa: BLE001
                pass

    def _aktive(self) -> list[Szene]:
        """Die oberste Szene rechnet - und alles darunter, was muss.

        "Muss" heisst: `weiterlaufen`. Das hat nur, wer an einer Leitung
        haengt und nicht einfach anhalten kann, ohne dass die Gegenseite
        ihn fuer weg haelt. Alles andere steht still, solange ein Menue
        darueber liegt - so war es immer, und so soll es bleiben.
        """
        if len(self.stapel) < 2:
            return self.stapel[-1:]
        raus = [self.stapel[-1]]
        for szene in reversed(self.stapel[:-1]):
            if not szene.weiterlaufen:
                break
            raus.insert(0, szene)
        return raus

    def _sichtbar(self) -> list[Szene]:
        i = len(self.stapel) - 1
        while i > 0 and not self.stapel[i].deckt_zu:
            i -= 1
        return self.stapel[i:]

    def ausgeben(self) -> None:
        # Direkt in den Ausschnitt des Fensters skalieren und nur den Rand
        # darum fuellen (seit 0.34.57). Vorher entstand jedes Bild eine neue
        # Flaeche in voller Fenstergroesse, die dann noch einmal kopiert
        # wurde - gemessen 6 ms je Bild bei 1920x1080, mehr als das Zeichnen
        # der Welt. Der Ausschnitt wird jedes Bild neu genommen (kostet
        # nichts) und nicht gemerkt: legt set_mode das Fenster neu an, zeigte
        # ein gemerkter Ausschnitt auf Speicher, den es nicht mehr gibt.
        f = self.fenster
        if getattr(self, "gpu", False):
            renderer = self.__dict__.get("gpu_renderer")
            if renderer is not None and self._gpu_ausgeben(renderer):
                return
            # Die Grafikkarte vergroessert (GRAFIKKARTE SKALIERT): nur die
            # 640 x 360 hineinkopieren, den Rest macht flip().
            self.__dict__.pop("welt_hoch", None)
            self.hochaufgeloest = []
            f.blit(self.flaeche, (0, 0))
            self._zeigen(f)
            return
        vp = self.viewport
        fb, fh = f.get_size()
        innen = vp.left >= 0 and vp.top >= 0 and vp.right <= fb and vp.bottom <= fh
        if innen and self.__dict__.get("welt_hoch"):
            # BESTE QUALITAET (seit 0.34.141): die Welt deckt den ganzen
            # Ausschnitt - das 640 x 360-Bild vorher aufs Fenster zu ziehen war
            # umsonst (gemessen der groesste Posten je Bild).
            self._rand_fuellen(f, vp, fb, fh)
            if self._welt_hoch_auflegen(f, vp):
                self._hoch_zeichnen(f)
                self._zeigen(f)
                return
        if (self.opt["pixelraster"] == "ruhig" and abs(self.skala - round(self.skala)) > 1e-6
                and self.skala > 1.0):
            self._ruhig_ausgeben(f, vp, fb, fh)
        elif innen:
            self._rand_fuellen(f, vp, fb, fh)
            pygame.transform.scale(self.flaeche, vp.size, f.subsurface(vp))
        else:
            # Groesser als das Fenster (eingerastet, K.FENSTER_EINRASTEN):
            # in eine gemerkte Flaeche, der Rand faellt beim Auflegen weg.
            f.fill(K.C_VOID)
            puffer = getattr(self, "_gross_puffer", None)
            if puffer is None or puffer.get_size() != vp.size:
                puffer = self._gross_puffer = pygame.Surface(vp.size, 0, self.flaeche)
            pygame.transform.scale(self.flaeche, vp.size, puffer)
            f.blit(puffer, vp.topleft)
        self._welt_hoch_auflegen(f, vp)
        self._hoch_zeichnen(f)
        self._zeigen(f)

    def _zeigen(self, f) -> None:
        if self.__dict__.get("foto_bald"):
            self._foto(f)
        pygame.display.flip()

    # ---- Ausgabe ueber den Renderer der Grafikkarte (seit 0.34.148) ----------
    def gpu_freigeben(self) -> None:
        """Die Texturen und den Renderer loslassen (vor set_mode und pygame.quit)."""
        merk = self.__dict__.get("_gpu_texturen")
        if merk:
            merk.clear()
        self.gpu_renderer = None

    def gpu_skala(self) -> float:
        """Fensterpixel je Spielpixel, wenn die Grafikkarte vergroessert."""
        fb, fh = self._fenster_masse()
        return max(1.0, min(fb / float(K.GAME_W), fh / float(K.GAME_H)))

    def _gpu_textur(self, renderer, name: str, groesse, weich: bool, streaming: bool = True):
        """Eine gemerkte Textur je Zweck und Groesse. `weich`: beim Vergroessern
        geglaettet (SDL liest die Wahl beim Anlegen, darum je Wahl eine)."""
        from pygame._sdl2 import video
        schluessel = (name, tuple(groesse), bool(weich))
        merk = self.__dict__.setdefault("_gpu_texturen", {})
        t = merk.get(schluessel)
        if t is None:
            alt = os.environ.get("SDL_RENDER_SCALE_QUALITY")
            os.environ["SDL_RENDER_SCALE_QUALITY"] = "linear" if weich else "nearest"
            try:
                t = video.Texture(renderer, tuple(groesse), streaming=streaming)
            finally:
                if alt is None:
                    os.environ.pop("SDL_RENDER_SCALE_QUALITY", None)
                else:
                    os.environ["SDL_RENDER_SCALE_QUALITY"] = alt
            for k in [k for k in merk if k[0] == name]:
                del merk[k]             # die alte Groesse dieses Zwecks weg
            merk[schluessel] = t
        return t

    def _gpu_ausgeben(self, renderer) -> bool:
        """GRAFIKKARTE (seit 0.34.148, gewuenscht: "Weg 1" - das Bild auf der
        Grafikkarte zusammensetzen statt auf dem Prozessor). Mit BESTE
        QUALITAET kommt die gezoomte Welt als Textur in voller Aufloesung ins
        Fenster, darueber die Anzeige als zweite Textur; Hochaufgeloestes
        (Minikarte) als weitere. Vorher zog der Prozessor die Leinwand auf
        Fenstergroesse, und flip() lud das ganze Fenster (bei 1920 x 1080
        rund 8 MB je Bild) noch einmal hoch. False: dann der alte Weg."""
        from pygame._sdl2 import video
        hoch = self.__dict__.pop("welt_hoch", None)
        hochaufgeloest = self.__dict__.get("hochaufgeloest") or []
        self.hochaufgeloest = []
        try:
            renderer.draw_color = tuple(K.C_VOID) + (255,)
            renderer.clear()
            sk = self.gpu_skala()
            if hoch:
                lw, z = hoch["leinwand"], hoch["zoom"]
                ox, oy = hoch["ecke"]
                # Hart vergroessert, solange ein Leinwandpixel mindestens zwei
                # Fensterpixel deckt (scharfe Pixel), sonst geglaettet - wie bisher.
                welt = self._gpu_textur(renderer, "welt", lw.get_size(), sk / z < 2.0)
                welt.update(lw)
                welt.draw(dstrect=pygame.FRect(ox, oy, lw.get_width() / z, lw.get_height() / z))
                schicht = self._anzeige_schicht(hoch["flach"])
                if schicht is not None:
                    video.Texture.from_surface(renderer, schicht).draw(dstrect=(0, 0, K.GAME_W, K.GAME_H))
            else:
                bild = self._gpu_textur(renderer, "bild", self.flaeche.get_size(),
                                        self.opt["pixelraster"] == "ruhig")
                bild.update(self.flaeche)
                bild.draw(dstrect=(0, 0, K.GAME_W, K.GAME_H))
            for rect, maler in hochaufgeloest:
                b, h = max(1, int(round(rect.width * sk))), max(1, int(round(rect.height * sk)))
                teil = pygame.Surface((b, h), pygame.SRCALPHA)
                maler(teil, sk)
                video.Texture.from_surface(renderer, teil).draw(dstrect=rect)
            if self.__dict__.get("foto_bald"):
                self._foto(renderer.to_surface())
            renderer.present()
            return True
        except (pygame.error, ValueError, KeyError, TypeError, AttributeError):
            return False

    def _anzeige_schicht(self, flach):
        """Was die Anzeige ueber das Weltbild gemalt hat - jedes Pixel der
        Spielflaeche, das sich vom reinen Weltbild unterscheidet; der Rest
        durchsichtig (Farbschluessel). None, wenn nichts darueber liegt."""
        stuecke = self._anzeige_stuecke(flach)
        if not stuecke:
            return None
        schicht = pygame.Surface(self.flaeche.get_size(), 0, self.flaeche)
        schicht.fill(self._LEER)
        for r, teil in stuecke:
            schicht.blit(teil, r.topleft)
        schicht.set_colorkey(self._LEER)
        return schicht

    def _anzeige_stuecke(self, flach) -> list:
        """[(Rechteck, Flaeche)]: was sich auf der Spielflaeche vom reinen
        Weltbild unterscheidet, in Stuecken; gleiche Pixel haben die Farbe
        _LEER. Pixel fuer Pixel verglichen wird nur, wo sich ueberhaupt etwas
        geaendert hat (seit 0.34.241, vorher das ganze Bild)."""
        jetzt = self.flaeche
        rand = jetzt.get_rect()
        geaendert = _geaenderte_stuecke(jetzt, flach)
        raus = []
        for r in [rand] if geaendert is None else _zusammenfassen(geaendert):
            r = r.clip(rand)
            teil = jetzt.subsurface(r)
            gleich = pygame.mask.from_threshold(teil, (0, 0, 0, 0), (3, 3, 3, 255),
                                                flach.subsurface(r))
            if gleich.count() == r.width * r.height:
                continue
            schicht = teil.copy()
            gleich.to_surface(schicht, setcolor=self._LEER, unsetcolor=None)
            raus.append((r, schicht))
        return raus

    @staticmethod
    def _rand_fuellen(f, vp, fb, fh) -> None:
        for rand in ((0, 0, fb, vp.top), (0, vp.bottom, fb, fh - vp.bottom),
                     (0, vp.top, vp.left, vp.height),
                     (vp.right, vp.top, fb - vp.right, vp.height)):
            if rand[2] > 0 and rand[3] > 0:
                f.fill(K.C_VOID, rand)

    # Die Farbe, die in der Anzeige-Schicht "hier nichts" heisst.
    _LEER = (255, 0, 254)

    # ---- Die Leinwand nebenher vergroessern (seit 0.34.241) ------------------
    def hoch_abwarten(self) -> None:
        """Wartet, bis niemand mehr aus der Leinwand liest. Vor jedem neuen
        Bild der Welt aufgerufen, sonst mischten sich zwei Bilder."""
        lauf = self.__dict__.get("_hoch_lauf")
        if lauf is not None:
            self._hoch_lauf = None
            try:
                lauf.result()
            except (pygame.error, ValueError):
                pass                      # dann zieht _hoch_gross sie selbst hoch

    @staticmethod
    def _hoch_masse(hoch, vp) -> tuple:
        lw, sk, z = hoch["leinwand"], vp.width / float(K.GAME_W), hoch["zoom"]
        return (max(1, int(round(lw.get_width() * sk / z))),
                max(1, int(round(lw.get_height() * sk / z))))

    def hoch_vorziehen(self, hoch) -> None:
        """Die fertige Leinwand schon auf Fenstergroesse bringen, waehrend der
        Hauptfaden die Anzeige malt. GRUND: das ist der groesste Posten beim
        Zeichnen mit BESTE QUALITAET, und pygame gibt dabei Pythons Sperre
        frei - auf einem zweiten Kern kostet es fast nichts. Das Bild ist
        Pixel fuer Pixel dasselbe."""
        vp = getattr(self, "viewport", None)
        if getattr(self, "gpu", False) or vp is None or vp.width <= 0 or vp.height <= 0:
            return
        self.hoch_abwarten()
        faden = self.__dict__.get("_hoch_faden")
        if faden is None:
            from concurrent.futures import ThreadPoolExecutor
            faden = self._hoch_faden = ThreadPoolExecutor(1, "hochziehen")
        import threading
        los = threading.Event()

        def ziehen():
            los.set()
            return self._hochziehen(hoch["leinwand"], masse)

        masse = self._hoch_masse(hoch, vp)
        self._hoch_lauf = hoch["lauf"] = faden.submit(ziehen)
        # Kurz abgeben, damit der Faden wirklich anfaengt: sonst bekommt er
        # Pythons Sperre erst nach bis zu 5 ms (sys.getswitchinterval).
        los.wait(0.05)

    def _hochziehen(self, lw, masse):
        # In eine gemerkte Flaeche: jedes Bild eine neue mit 8 MB kostete
        # gemessen noch einmal ein Drittel der Zeit. Etwas groesser angelegt,
        # weil die Masse beim Zoomen jedes Bild um ein paar Pixel wechseln.
        puffer = self.__dict__.get("_hoch_puffer")
        if (puffer is None or puffer.get_width() < masse[0] or puffer.get_height() < masse[1]
                or puffer.get_masks() != lw.get_masks() or puffer.get_bitsize() != lw.get_bitsize()
                or puffer.get_width() > masse[0] + 256 or puffer.get_height() > masse[1] + 256):
            puffer = self._hoch_puffer = pygame.Surface((masse[0] + 32, masse[1] + 32), 0, lw)
        gross = puffer.subsurface((0, 0) + tuple(masse))
        # Groesser: hart, solange es mindestens doppelt ist (scharfe
        # Pixel); sonst weich (kein Flimmern bei krummen Faktoren).
        if masse[0] >= 2 * lw.get_width():
            pygame.transform.scale(lw, masse, gross)
        else:
            pygame.transform.smoothscale(lw, masse, gross)
        return gross

    def _hoch_gross(self, hoch, vp):
        masse = self._hoch_masse(hoch, vp)
        lauf = hoch.get("lauf")
        if lauf is not None and lauf is self.__dict__.get("_hoch_lauf"):
            self._hoch_lauf = None
            gross = lauf.result()
            if gross.get_size() == masse:
                return gross
        self.hoch_abwarten()
        return self._hochziehen(hoch["leinwand"], masse)

    def _welt_hoch_auflegen(self, f, vp) -> bool:
        """BESTE QUALITAET BEIM ZOOM (seit 0.34.138, gewuenscht: "dass das
        Spiel immer am bestmoeglichsten aussieht, egal wie weit man
        rausgezoomt hat"): die gezoomte Welt kommt in Fensteraufloesung ins
        Fenster, an ihre ungerundete Stelle - nicht erst auf 640 x 360
        verkleinert. Damit faellt auch das Zittern der eigenen Figur weg: auf
        dem groben Raster lagen Kamera und Figur je Bild bis zu 0,4 Pixel
        gegeneinander verschoben. Darueber kommt, was die Anzeige gemalt hat:
        jedes Bildpixel, das sich vom reinen Weltbild unterscheidet."""
        hoch = self.__dict__.pop("welt_hoch", None)
        if not hoch or vp.width <= 0 or vp.height <= 0:
            return False
        try:
            sk = vp.width / float(K.GAME_W)
            ox, oy = hoch["ecke"]
            # Erst die Anzeige vergleichen, dann auf die Leinwand warten: die
            # wird nebenher noch gross gezogen (hoch_vorziehen).
            anzeige = self._anzeige_stuecke(hoch["flach"])
            gross = self._hoch_gross(hoch, vp)
            alt = f.get_clip()
            f.set_clip(vp)
            f.blit(gross, (vp.x + int(round(ox * sk)), vp.y + int(round(oy * sk))))
            # Die Anzeige: was sich vom reinen Weltbild unterscheidet.
            sy = vp.height / float(K.GAME_H)
            for r, schicht in anzeige:
                x0, x1 = int(round(r.left * sk)), int(round(r.right * sk))
                y0, y1 = int(round(r.top * sy)), int(round(r.bottom * sy))
                if x1 <= x0 or y1 <= y0:
                    continue
                teil = pygame.transform.scale(schicht, (x1 - x0, y1 - y0))
                teil.set_colorkey(self._LEER)
                f.blit(teil, (vp.x + x0, vp.y + y0))
            f.set_clip(alt)
            return True
        except (pygame.error, ValueError, KeyError, TypeError):
            return False

    def _ruhig_ausgeben(self, f, vp, fb, fh) -> None:
        """PIXELRASTER OHNE FLIMMERN (seit 0.34.77): erst um den naechsten
        ganzen Faktor vergroessern - jedes Spielpixel gleich gross -, dann
        weich auf die Fenstergroesse. Ein krummer Faktor zeigt so keine
        Reihe doppelt und die naechste dreifach; die Kanten werden dafuer
        etwas weicher, und es kostet einige Millisekunden je Bild."""
        n = int(self.skala) + 1
        gross = (K.GAME_W * n, K.GAME_H * n)
        puffer = getattr(self, "_ruhig_puffer", None)
        if puffer is None or puffer.get_size() != gross:
            puffer = self._ruhig_puffer = pygame.Surface(gross, 0, self.flaeche)
        pygame.transform.scale(self.flaeche, gross, puffer)
        f.fill(K.C_VOID)
        klein = pygame.transform.smoothscale(puffer, vp.size)
        f.blit(klein, vp.topleft)


# ══════════════════════════════════════════════════════════════════
# Kleine Helfer
# ══════════════════════════════════════════════════════════════════


def naehern(wert: float, ziel: float, schritt: float) -> float:
    """Bewegt wert um hoechstens schritt in Richtung ziel."""
    if wert < ziel:
        return min(ziel, wert + schritt)
    return max(ziel, wert - schritt)


