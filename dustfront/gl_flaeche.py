"""
DUSTFRONT - Die Zeichenschicht auf der Grafikkarte
==================================================

Gewuenscht: "Wie koennen wir dafuer sorgen, dass die Hardware wirklich
genutzt wird?" Bis hierher kopierte ein Kern des Prozessors jedes Pixel
selbst. Hier bekommt die Grafikkarte die Arbeit (docs/GRAFIKKARTE.md).

**GLFlaeche** sieht fuer das Spiel aus wie eine pygame.Surface: `blit`,
`blits`, `fblits`, `fill`, `set_clip` ... und `pygame.draw.*` nimmt sie als
Ziel. Sie malt aber nichts selbst, sie schreibt auf, was wohin soll, und
schickt es in einem Schwung an die Grafikkarte. So bleibt der Code des Spiels,
wie er ist, und dasselbe `ziel.blit(bild, ort)` laeuft mit beiden Wegen.

**Der Bogen.** Jedes Bild wird einmal auf die Grafikkarte geladen und bleibt
dort liegen, auf einem grossen Bogen neben allen anderen. Danach kostet es nur
noch 17 Zahlen je Blit. Woran erkennt die Schicht, dass ein Bild bleibt? Daran,
dass es in einem spaeteren Bild wiederkommt. Was nur einmal auftaucht (fuer
dieses Bild gebaut und weggeworfen), kommt auf eine Lage, die jedes Bild neu
beschrieben wird.

**Gemerkte Flaechen, die jemand spaeter uebermalt**, sind der eine Fall, den
man nicht sieht: ihr Bild auf der Grafikkarte waere veraltet. Wer so eine
Flaeche benutzt, meldet sie mit `wechselhaft(flaeche)` an. Und falls es jemand
vergisst: eine Stichprobe je Bild vergleicht, was auf dem Bogen liegt, mit dem
Original und lernt dazu (`_stichprobe`).

**Was die Schicht nicht kann**, sagt sie mit `GLNichtMoeglich`. Dann zeichnet
der Prozessor das Bild wie frueher (core.App._gl_bild).

Farben sind auf den Flaechen mit ihrer Deckkraft malgenommen (premultiplied):
so gehen gewoehnliches Auflegen und Addieren in einem Schwung, und Schichten
mit durchsichtigen Stellen mischen sich richtig.
"""

from __future__ import annotations

import math
import weakref
import zlib
from array import array

import pygame

from . import config as K

ZAHLEN = 17                      # so viele Zahlen beschreiben ein Stueck
# Was ein Stueck ist (die Zahl `art` im Shader).
BILD, FARBE, KREIS, EINZEL, FERTIG, SCHATTEN = 0.0, 1.0, 2.0, 3.0, 4.0, 5.0
# Wie ein Stueck auf die Flaeche kommt.
MISCHEN, ERSETZEN, MALNEHMEN = 0, 1, 2

_VERTEX = """#version 330
in vec2 in_ort; in vec4 in_seiten; in vec4 in_uv; in vec3 in_wahl; in vec4 in_farbe;
uniform vec2 ziel; uniform float kopf;
out vec2 uv; flat out vec3 wahl; flat out vec4 farbe;
void main() {
    vec2 e = vec2(gl_VertexID & 1, gl_VertexID >> 1);
    // Dreieck: die vierte Ecke faellt auf die dritte.
    if (gl_VertexID == 3 && in_wahl.y == 1.0 && in_wahl.z == 2.0) e = vec2(0.0, 1.0);
    vec2 p = in_ort + in_seiten.xy * e.x + in_seiten.zw * e.y;
    uv = in_uv.xy + in_uv.zw * e;
    wahl = in_wahl; farbe = in_farbe;
    gl_Position = vec4(p.x / ziel.x * 2.0 - 1.0, (p.y / ziel.y * 2.0 - 1.0) * kopf, 0.0, 1.0);
}
"""

_FRAGMENT = """#version 330
uniform sampler2DArray bogen; uniform sampler2D einzel; uniform vec3 loch;
in vec2 uv; flat in vec3 wahl; flat in vec4 farbe;
out vec4 aus;
void main() {
    if (loch.z > 0.0 && distance(gl_FragCoord.xy, loch.xy) > loch.z) discard;
    vec4 c;
    if (wahl.y < 0.5) {
        c = texelFetch(bogen, ivec3(ivec2(floor(uv)), int(wahl.x + 0.5)), 0) * farbe;
        if (c.a == 0.0 && wahl.z != 1.0) discard;     // wichtig fuer ERSETZEN
    }
    else if (wahl.y < 1.5) c = farbe;
    else if (wahl.y < 2.5) {
        float d = length(uv);
        if (d > wahl.x || (wahl.z > 0.0 && d <= wahl.x - wahl.z)) discard;
        aus = vec4(farbe.rgb * farbe.a, farbe.a);
        return;
    }
    else if (wahl.y < 3.5) c = texture(einzel, uv) * farbe;
    else if (wahl.y < 4.5) { aus = texture(einzel, uv) * farbe.a; return; }
    else {                                    // nie dunkler als farbe.a (gl_pilz.py)
        c = texture(einzel, uv);
        aus = c.a > farbe.a ? c * (farbe.a / c.a) : c;
        return;
    }
    // `zusatz` 1: addieren wie BLEND_RGB_ADD, die Deckkraft zaehlt nicht.
    aus = wahl.z == 1.0 ? vec4(c.rgb, 0.0) : vec4(c.rgb * c.a, c.a);
}
"""


class GLNichtMoeglich(Exception):
    """Das kann die Zeichenschicht nicht - der Prozessor zeichnet dieses Bild."""


def vorhanden() -> bool:
    """Ist moderngl installiert? Ohne gibt es den Weg nicht."""
    try:
        import moderngl  # noqa: F401
    except ImportError:
        return False
    return True


# ══════════════════════════════════════════════════════════════════
# Die Flaeche
# ══════════════════════════════════════════════════════════════════

class GLFlaeche:
    """Eine Flaeche auf der Grafikkarte, zu benutzen wie eine pygame.Surface.

    `alpha`: hat sie durchsichtige Stellen, die man sieht (wie SRCALPHA)? Auf
    einer ohne nimmt pygame die vierte Zahl einer Farbe nicht ernst: ein
    draw mit (r, g, b, 60) malt deckend. So auch hier."""

    __slots__ = ("g", "w", "h", "alpha", "fbo", "tex", "mass", "clip", "noch_leer", "deck",
                 "quelle", "weich", "tiefe", "__weakref__")

    def __init__(self, grafik, groesse, alpha: bool = False, tiefe: bool = False) -> None:
        self.g = grafik
        self.w = self.h = 0
        self.alpha = bool(alpha)
        self.fbo = self.tex = None
        self.mass = (0, 0)
        self.clip = None
        self.noch_leer = True
        self.deck = 255
        self.quelle = None              # steht fuer eine andere, vergroessert (transform.scale)
        self.weich = False
        self.tiefe = bool(tiefe)        # mit Tiefenpuffer (gl_pilz.py)
        self.groesse_setzen(groesse)

    # ---- Masse -----------------------------------------------------------
    def groesse_setzen(self, groesse) -> None:
        """Eine andere Groesse. Der Speicher waechst in Stufen und schrumpft
        nie: beim Zoomen braucht jedes Bild eine andere."""
        w, h = max(1, int(groesse[0])), max(1, int(groesse[1]))
        if (w, h) == (self.w, self.h):
            return
        if self.g.aktiv is self:
            self.g.wechseln(None)
        self.w, self.h = w, h
        self.clip = None

    def anlegen(self) -> None:
        """Den Speicher auf der Grafikkarte, erst wenn wirklich gemalt wird."""
        if self.fbo is not None and self.mass[0] >= self.w and self.mass[1] >= self.h:
            return
        stufe = 128
        b = max(self.mass[0], (self.w + stufe - 1) // stufe * stufe)
        h = max(self.mass[1], (self.h + stufe - 1) // stufe * stufe)
        self.freigeben()
        ctx = self.g.ctx
        self.tex = ctx.texture((b, h), 4)
        self.tex.repeat_x = self.tex.repeat_y = False
        self.fbo = ctx.framebuffer([self.tex], ctx.depth_renderbuffer((b, h)) if self.tiefe else None)
        self.mass = (b, h)
        self.fbo.clear(0.0, 0.0, 0.0, 0.0)

    def freigeben(self) -> None:
        for ding in (self.fbo, self.tex):
            if ding is not None:
                ding.release()
        self.fbo = self.tex = None
        self.mass = (0, 0)

    def get_size(self) -> tuple:
        return (self.w, self.h)

    def get_width(self) -> int:
        return self.w

    def get_height(self) -> int:
        return self.h

    def get_rect(self, **ort) -> pygame.Rect:
        r = pygame.Rect(0, 0, self.w, self.h)
        for name, wert in ort.items():
            setattr(r, name, wert)
        return r

    def get_flags(self) -> int:
        return pygame.SRCALPHA if self.alpha else 0

    def get_bitsize(self) -> int:
        return 32

    def get_masks(self) -> tuple:
        return (0xff0000, 0xff00, 0xff, 0xff000000 if self.alpha else 0)

    def set_alpha(self, wert, flags: int = 0) -> None:
        self.deck = 255 if wert is None else max(0, min(255, int(wert)))

    def get_alpha(self) -> int:
        return self.deck

    def get_clip(self) -> pygame.Rect:
        return pygame.Rect(self.clip) if self.clip is not None else pygame.Rect(0, 0, self.w, self.h)

    def set_clip(self, rect=None) -> None:
        neu = None if rect is None else pygame.Rect(rect).clip((0, 0, self.w, self.h))
        if neu is not None and neu == (0, 0, self.w, self.h):
            neu = None
        if neu == self.clip:
            return
        g = self.g
        if g.aktiv is self:
            g.spuelen()
        self.clip = neu
        if g.aktiv is self:
            g.ausschnitt()

    # ---- Bilder auflegen ---------------------------------------------------
    def blit(self, bild, ort=(0, 0), teil=None, special_flags: int = 0) -> None:
        g = self.g
        if g.aktiv is not self:
            g.wechseln(self)
        if g.modus:
            g.modus_setzen(MISCHEN)
        if type(bild) is GLFlaeche:
            return self._blit_flaeche(bild, ort, teil, special_flags)
        zusatz = 0.0
        if special_flags:
            if special_flags not in (pygame.BLEND_RGB_ADD, pygame.BLEND_RGBA_ADD):
                raise GLNichtMoeglich("blit mit special_flags %d" % special_flags)
            zusatz = 1.0
        e = g.platz.get(id(bild))
        if e is None or e[0]() is not bild:
            e = g.einordnen(bild, teil)
            if e is None:
                return None
        g.stueck(e, bild, ort, teil, zusatz)
        return None

    def blits(self, folge, doreturn=True) -> None:
        self._viele(folge)

    def fblits(self, folge, special_flags: int = 0) -> None:
        self._viele(folge, special_flags)

    def _viele(self, folge, flags: int = 0) -> None:
        g = self.g
        if g.aktiv is not self:
            g.wechseln(self)
        if g.modus:
            g.modus_setzen(MISCHEN)
        platz, stueck = g.platz, g.stueck
        zusatz = 0.0
        if flags:
            if flags not in (pygame.BLEND_RGB_ADD, pygame.BLEND_RGBA_ADD):
                raise GLNichtMoeglich("fblits mit special_flags %d" % flags)
            zusatz = 1.0
        letztes = e = None
        for q in folge:
            bild = q[0]
            if bild is not letztes or e is None:
                if type(bild) is GLFlaeche or len(q) > 3:
                    self.blit(*q)
                    continue
                e = platz.get(id(bild))
                if e is None or e[0]() is not bild:
                    e = g.einordnen(bild, None)
                    if e is None:
                        continue
                letztes = bild
            stueck(e, bild, q[1], q[2] if len(q) > 2 else None, zusatz)

    def _blit_flaeche(self, quelle, ort, teil, flags) -> None:
        """Eine andere Flaeche der Grafikkarte auflegen."""
        if flags:
            raise GLNichtMoeglich("GLFlaeche mit special_flags")
        w, h, deck, weich = quelle.w, quelle.h, quelle.deck, quelle.weich
        if quelle.quelle is not None:
            if teil is not None:
                raise GLNichtMoeglich("Teil einer vergroesserten GLFlaeche")
            quelle = quelle.quelle
        self.g.flaeche_auflegen(quelle, int(ort[0]), int(ort[1]), w, h, deck, weich, teil)
        self.noch_leer = False

    def bild_in(self, bild, rect, deckung: int = 255, dazu: bool = False, weich: bool = True) -> None:
        """Ein Bild auf ein Rechteck vergroessert auflegen - die Grafikkarte
        vergroessert, der Prozessor baut keine grosse Flaeche dafuer. Den
        Zwilling fuer pygame hat `aufziehen` unten."""
        g = self.g
        if g.aktiv is not self:
            g.wechseln(self)
        if g.modus:
            g.modus_setzen(MISCHEN)
        g.einzeln_auflegen(bild, rect, deckung, dazu, weich)
        self.noch_leer = False

    # ---- Farbe ---------------------------------------------------------------
    def fill(self, farbe, rect=None, special_flags: int = 0) -> None:
        g = self.g
        if self.quelle is not None:
            if special_flags == pygame.BLEND_RGBA_MULT and rect is None:
                self.deck = self.deck * farbe[3] // 255      # plattform.deckkraft
                return
            self.quelle = None
        r, gr, b, a = _farbe(farbe)
        if special_flags == 0:
            if not self.alpha and a != 1.0:
                a = 1.0
            if rect is None and self.clip is None:
                g.leeren(self, r, gr, b, a)
                self.noch_leer = a == 0.0
                return
            modus = MISCHEN if a == 1.0 else ERSETZEN
        elif special_flags == pygame.BLEND_RGBA_MULT and r == gr == b == 1.0:
            modus = MALNEHMEN
        elif special_flags in (pygame.BLEND_RGB_ADD, pygame.BLEND_RGBA_ADD):
            modus = MISCHEN
        else:
            raise GLNichtMoeglich("fill mit special_flags %d" % special_flags)
        if g.aktiv is not self:
            g.wechseln(self)
        if g.modus != modus:
            g.modus_setzen(modus)
        if rect is None:
            x, y, w, h = 0, 0, self.w, self.h
        else:
            x, y, w, h = _rect(rect)
        if w > 0 and h > 0:
            g.dazu((x, y, w, 0.0, 0.0, h, 0.0, 0.0, 0.0, 0.0, 0.0, FARBE,
                    1.0 if special_flags and modus == MISCHEN else 0.0, r, gr, b, a))
            self.noch_leer = False

    def schleier(self, farbe, rect=None) -> None:
        """Eine Farbe mit Deckkraft ueber alles (oder ein Rechteck) legen."""
        g = self.g
        if g.aktiv is not self:
            g.wechseln(self)
        if g.modus:
            g.modus_setzen(MISCHEN)
        r, gr, b, a = _farbe(farbe)
        x, y, w, h = (0, 0, self.w, self.h) if rect is None else _rect(rect)
        g.dazu((x, y, w, 0.0, 0.0, h, 0.0, 0.0, 0.0, 0.0, 0.0, FARBE, 0.0, r, gr, b, a))
        self.noch_leer = False

    def set_at(self, ort, farbe) -> None:
        x, y = int(ort[0]), int(ort[1])
        if 0 <= x < self.w and 0 <= y < self.h:
            self.fill(farbe, (x, y, 1, 1))

    # ---- pygame.draw ------------------------------------------------------------
    def _deck(self, farbe) -> tuple:
        """Die Farbe wie pygame.draw sie nimmt: ohne Alphakanal deckend."""
        f = _farbe(farbe)
        if f[3] != 1.0:
            if self.alpha:
                # Dort schreibt pygame.draw die Farbe samt Deckkraft hin, statt
                # sie zu mischen. Zurueck stellt es, wer als Naechstes mischt.
                if self.g.modus != ERSETZEN:
                    self.g.modus_setzen(ERSETZEN)
            else:
                f = f[:3] + (1.0,)
        return f

    def _kasten(self, x, y, w, h, f) -> None:
        self.g.dazu((x, y, w, 0.0, 0.0, h, 0.0, 0.0, 0.0, 0.0, 0.0, FARBE, 0.0) + f)

    def draw_rect(self, farbe, rect, width=0, border_radius=0, *ecken, **mehr) -> None:
        g = self.g
        if g.aktiv is not self:
            g.wechseln(self)
        self.noch_leer = False
        if width < 0:
            return
        x, y, w, h = _rect(rect)
        if w < 0:
            x, w = x + w, -w
        if h < 0:
            y, h = y + h, -h
        if border_radius > 0 or any(q > 0 for q in ecken) or mehr:
            self._form("rect", farbe, x, y, w, h, 0, pygame.Rect(0, 0, w, h), width, border_radius, *ecken, **mehr)
            return
        f = self._deck(farbe)
        if w <= 0 or h <= 0:
            return
        if width == 0 or 2 * width >= min(w, h):
            self._kasten(x, y, w, h, f)
            return
        self._kasten(x, y, w, width, f)
        self._kasten(x, y + h - width, w, width, f)
        self._kasten(x, y + width, width, h - 2 * width, f)
        self._kasten(x + w - width, y + width, width, h - 2 * width, f)

    def draw_line(self, farbe, von, bis, width=1) -> None:
        g = self.g
        if g.aktiv is not self:
            g.wechseln(self)
        self.noch_leer = False
        if width >= 1:
            self._linie(self._deck(farbe), int(von[0]), int(von[1]), int(bis[0]), int(bis[1]), int(width))

    def _linie(self, f, x0, y0, x1, y1, dick) -> None:
        # Ein Parallelogramm, das in jeder Spalte (flache Linie) oder Zeile
        # (steile) genau `dick` Pixelmitten trifft - dieselben Pixel wie die
        # Linie von pygame.
        dx, dy = x1 - x0, y1 - y0
        if abs(dx) > abs(dy) or not dy:      # genau schraeg zaehlt bei pygame als steil
            # Genau zwischen zwei Pixeln bleibt pygame auf dem, von dem es kommt.
            knapp = -0.01
            if dx < 0:
                x0, y0, x1, y1, dx, dy, knapp = x1, y1, x0, y0, -dx, -dy, 0.01
            s = dy / dx if dx else 0.0
            oben = y0 + 0.5 - 0.5 * s - dick * 0.5 if dick & 1 else y0 - 0.5 * s - dick // 2 + 1.0
            oben += knapp if s > 0 else -knapp
            self.g.dazu((x0, oben, dx + 1, s * (dx + 1), 0.0, dick,
                         0.0, 0.0, 0.0, 0.0, 0.0, FARBE, 0.0) + f)
        else:
            knapp = -0.01
            if dy < 0:
                x0, y0, x1, y1, dx, dy, knapp = x1, y1, x0, y0, -dx, -dy, 0.01
            s = dx / dy
            links = x0 + 0.5 - 0.5 * s - dick * 0.5 if dick & 1 else x0 - 0.5 * s - dick // 2 + 1.0
            links += knapp if s > 0 else -knapp
            self.g.dazu((links, y0, s * (dy + 1), dy + 1, dick, 0.0,
                         0.0, 0.0, 0.0, 0.0, 0.0, FARBE, 0.0) + f)

    def draw_lines(self, farbe, geschlossen, punkte, width=1) -> None:
        g = self.g
        if g.aktiv is not self:
            g.wechseln(self)
        self.noch_leer = False
        if width < 1:
            return
        f = self._deck(farbe)
        p = [(int(q[0]), int(q[1])) for q in punkte]
        for a, b in zip(p, p[1:]):
            self._linie(f, a[0], a[1], b[0], b[1], int(width))
        if geschlossen and len(p) > 2:
            self._linie(f, p[-1][0], p[-1][1], p[0][0], p[0][1], int(width))

    def draw_aaline(self, farbe, von, bis, *mehr, **noch) -> None:
        self.draw_line(farbe, von, bis, 1)

    def draw_aalines(self, farbe, geschlossen, punkte, *mehr, **noch) -> None:
        self.draw_lines(farbe, geschlossen, punkte, 1)

    def draw_circle(self, farbe, mitte, radius, width=0, *viertel, **mehr) -> None:
        g = self.g
        if g.aktiv is not self:
            g.wechseln(self)
        self.noch_leer = False
        r, width = int(radius), int(width)
        if r < 1 or width < 0:
            return
        x, y = int(mitte[0]), int(mitte[1])
        if x + r < 0 or y + r < 0 or x - r > self.w or y - r > self.h:
            return
        if width >= r:
            width = 0
        f = self._deck(farbe)
        if r <= K.OPENGL["kreis_als_bild"] or any(viertel) or mehr:
            # Kleine Kreise als weisses Bild, eingefaerbt: Pixel fuer Pixel der
            # Kreis von pygame, und jeder Radius entsteht nur einmal.
            schluessel = (r, width, viertel, tuple(sorted(mehr.items())))
            s = g.kreise.get(schluessel)
            if s is None:
                if len(g.kreise) > 600:
                    g.kreise.clear()
                s = pygame.Surface((2 * r + 2, 2 * r + 2), pygame.SRCALPHA)
                g.draw["circle"](s, (255, 255, 255, 255), (r + 1, r + 1), r, width, *viertel, **mehr)
                g.kreise[schluessel] = s
            e = g.platz.get(id(s))
            if e is None or e[0]() is not s:
                e = g.einordnen(s, None, True)
            _r, u, v, lage, w, h = e
            g.dazu((x - r - 1, y - r - 1, w, 0.0, 0.0, h, u, v, w, h, lage, BILD, 0.0) + f)
            return
        g.dazu((x - r, y - r, 2 * r, 0.0, 0.0, 2 * r, -r, -r, 2 * r, 2 * r, r, KREIS, float(width)) + f)

    def draw_polygon(self, farbe, punkte, width=0) -> None:
        if width:
            self.draw_lines(farbe, True, punkte, width)
            return
        g = self.g
        if g.aktiv is not self:
            g.wechseln(self)
        self.noch_leer = False
        f = self._deck(farbe)
        p = [(int(q[0]), int(q[1])) for q in punkte]
        n = len(p)
        if n < 3:
            raise ValueError("points argument must contain more than 2 points")
        if n > 3 and not _faecher(p):
            x0, y0 = min(q[0] for q in p), min(q[1] for q in p)
            x1, y1 = max(q[0] for q in p), max(q[1] for q in p)
            self._form("polygon", farbe, x0, y0, x1 - x0 + 1, y1 - y0 + 1, 0,
                       tuple((q[0] - x0, q[1] - y0) for q in p))
            return
        # pygame fuellt je Zeile vom linken bis zum rechten Schnittpunkt, beide
        # mit - ein Pixel mehr, als eine Grafikkarte fuellt. Das ist das Vieleck
        # zweimal, um je ein halbes Pixel nach links und rechts geschoben. Am
        # Rand bleibt hier und da ein Pixel Unterschied: pygame rundet jede
        # Kante zu ihrem Anfang hin, das laesst sich so nicht nachmachen.
        # Waagerechte Kanten malt es ausserdem ganz.
        dazu = g.dazu
        ax, ay = p[0][0] + 1.0, p[0][1] + 0.75
        for i in range(1, n - 1):
            bx, by = p[i][0] + 1.0 - ax, p[i][1] + 0.75 - ay
            cx, cy = p[i + 1][0] + 1.0 - ax, p[i + 1][1] + 0.75 - ay
            # Ein Dreieck ist ein Stueck, dessen vierte Ecke auf der dritten
            # liegt (`zusatz` 2, siehe _VERTEX) - so bleibt es in derselben
            # Reihenfolge wie alles andere.
            dazu((ax, ay, bx, by, cx, cy, 0.0, 0.0, 0.0, 0.0, 0.0, FARBE, 2.0) + f)
            dazu((ax - 1.0, ay, bx, by, cx, cy, 0.0, 0.0, 0.0, 0.0, 0.0, FARBE, 2.0) + f)
        for a, b in zip(p, p[1:] + p[:1]):
            if a[1] == b[1]:
                x = min(a[0], b[0])
                dazu((x, a[1], abs(a[0] - b[0]) + 1, 0.0, 0.0, 1, 0.0, 0.0, 0.0, 0.0, 0.0, FARBE, 0.0) + f)

    def draw_ellipse(self, farbe, rect, width=0) -> None:
        self.noch_leer = False
        x, y, w, h = _rect(rect)
        if w > 0 and h > 0:
            self._form("ellipse", farbe, x, y, w, h, 0, pygame.Rect(0, 0, w, h), width)

    def draw_arc(self, farbe, rect, von, bis, width=1) -> None:
        self.noch_leer = False
        x, y, w, h = _rect(rect)
        if w > 0 and h > 0:
            self._form("arc", farbe, x, y, w, h, 0, pygame.Rect(0, 0, w, h), von, bis, width)

    def _form(self, name, farbe, x, y, w, h, rand, *angaben, **mehr) -> None:
        """Eine Form, die pygame weiss auf ein kleines Bild malt; das Bild wird
        gemerkt und eingefaerbt. Fuer alles, was keine eigene Rechnung hat."""
        g = self.g
        if g.aktiv is not self:
            g.wechseln(self)
        f = self._deck(farbe)
        if x > self.w or y > self.h or x + w < 0 or y + h < 0:
            return
        if w > K.OPENGL["bogen"] or h > K.OPENGL["bogen"]:
            raise GLNichtMoeglich("%s groesser als der Bogen" % name)
        schluessel = (name, w, h) + tuple(tuple(q) if isinstance(q, pygame.Rect) else q for q in angaben
                                          ) + tuple(sorted(mehr.items()))
        s = g.formen.get(schluessel)
        if s is None:
            if len(g.formen) > 400:
                g.formen.clear()
            s = pygame.Surface((w, h), pygame.SRCALPHA)
            g.draw[name](s, (255, 255, 255, 255), *angaben, **mehr)
            g.formen[schluessel] = s
        e = g.platz.get(id(s))
        if e is None or e[0]() is not s:
            e = g.einordnen(s, None)
            if e is None:
                return
        _r, u, v, lage, b, hh = e
        g.dazu((x, y, b, 0.0, 0.0, hh, u, v, b, hh, lage, BILD, 0.0) + f)

    # ---- Was es nicht gibt ----------------------------------------------------------
    def _nicht(self, *a, **k):
        raise GLNichtMoeglich("auf der Grafikkarte nicht zu lesen")

    copy = subsurface = get_at = get_buffer = get_view = convert = convert_alpha = scroll = _nicht
    lock = unlock = _nicht


_FARBEN: dict = {}


def _farbe(farbe) -> tuple:
    """(r, g, b, a) von 0 bis 1, gemerkt: es sind immer dieselben paar hundert."""
    if type(farbe) is not tuple:
        farbe = tuple(pygame.Color(farbe)) if isinstance(farbe, (str, int)) else tuple(farbe)
    f = _FARBEN.get(farbe)
    if f is None:
        if len(_FARBEN) > 5000:
            _FARBEN.clear()
        r, g, b = farbe[:3]
        a = farbe[3] if len(farbe) > 3 else 255
        f = _FARBEN[farbe] = (r / 255.0, g / 255.0, b / 255.0, a / 255.0)
    return f


def _rect(rect) -> tuple:
    if type(rect) is tuple and len(rect) == 4:
        return int(rect[0]), int(rect[1]), int(rect[2]), int(rect[3])
    r = pygame.Rect(rect)
    return r.x, r.y, r.w, r.h


def _faecher(p) -> bool:
    """Laesst sich das Vieleck von seiner ersten Ecke aus wie ein Faecher in
    Dreiecke schneiden? Ja, wenn die anderen Ecken von dort aus gesehen immer
    in derselben Richtung weitergehen."""
    ax, ay = p[0]
    art = 0
    bx, by = p[1][0] - ax, p[1][1] - ay
    for q in p[2:]:
        cx, cy = q[0] - ax, q[1] - ay
        k = bx * cy - by * cx
        if k:
            if art and (k > 0) != (art > 0):
                return False
            art = k
        bx, by = cx, cy
    if len(p) < 6:
        return True
    # Viele Ecken koennten auch mehr als einmal herum fuehren.
    dreht, bx, by = 0.0, p[1][0] - ax, p[1][1] - ay
    for q in p[2:]:
        cx, cy = q[0] - ax, q[1] - ay
        dreht += abs(math.atan2(bx * cy - by * cx, bx * cx + by * cy))
        bx, by = cx, cy
    return dreht < 2 * math.pi


# ══════════════════════════════════════════════════════════════════
# Die Grafikkarte
# ══════════════════════════════════════════════════════════════════

class Grafik:
    """Der Weg zur Grafikkarte: der Bogen mit allen Bildern, die Liste der
    Stuecke, die noch hinueber muessen, und das Zusammensetzen im Fenster."""

    def __init__(self, ctx, schirm=None) -> None:
        import moderngl
        self.mgl = moderngl
        self.ctx = ctx
        O = K.OPENGL
        self.schirm = schirm if schirm is not None else ctx.screen
        self.name = str(ctx.info.get("GL_RENDERER", "?"))
        self.nr = 1                      # das wievielte Bild
        self.aktiv = None                # die Flaeche, auf die gerade gemalt wird
        self.modus = MISCHEN
        self.daten = array("f")
        self.dazu = self.daten.extend
        self.prog = ctx.program(vertex_shader=_VERTEX, fragment_shader=_FRAGMENT)
        self.prog["bogen"] = 0
        self.prog["einzel"] = 1
        self.prog["loch"] = (0.0, 0.0, 0.0)
        self.kopf = None                 # welcher `kopf` gerade im Shader steht
        self._platz_vbo = 4096
        self._vbo_anlegen()
        # Der Bogen: Lage 0 ist fuer Fluechtiges, der Rest fuer Bleibendes.
        self.seite = int(O["bogen"])
        self.lagen = int(O["lagen"][0])
        self.platz: dict = {}            # id -> (Verweis, u, v, Lage, Breite, Hoehe)
        self.bogen = None
        self.bogen_nr = 0
        self._bogen_neu()
        self.gesehen: dict = {}          # id -> (Verweis, Bild Nr.), noch nicht auf dem Bogen
        self.wechselnd: dict = {}        # id -> Verweis: wird uebermalt (wechselhaft)
        self.staende: dict = {}          # id -> (Verweis, Stand), siehe frisch
        self.einzeln: dict = {}          # id -> [Verweis, Textur, weich, zuletzt, neu laden?]
        self.kreise: dict = {}
        self.formen: dict = {}
        self.flaechen: dict = {}         # Zweck -> GLFlaeche (vorrat)
        self.draw: dict = {}             # die echten pygame.draw (einhaengen)
        self.welt = None                 # was zusammensetzen zeigt, siehe welt_zeigen
        self.blende = None               # das vorige Weltbild (render.Ueberblendung)
        self.veraltet: list = []         # was die Pruefung gefunden hat
        self.mauern = None               # gl_mauern.MauerMaler, beim ersten Gefecht
        self.pilze = None                # gl_pilz.PilzMaler, beim ersten Atomschlag
        self._runde: list = []           # die Stichprobe: was noch drankommt ...
        self._zurueck: list = []         # ... und was in dieser Runde schon dran war
        self._letzte_welt = None         # die Welt des letzten Bildes (welt_festhalten)
        self.zaehler = dict(stuecke=0, schwuenge=0, hoch=0)
        ctx.enable(moderngl.BLEND)
        ctx.disable(moderngl.DEPTH_TEST)
        ctx.disable(moderngl.CULL_FACE)
        self._blend(MISCHEN)
        self.einhaengen()

    def _vbo_anlegen(self) -> None:
        self.vbo = self.ctx.buffer(reserve=self._platz_vbo * ZAHLEN * 4, dynamic=True)
        self.vao = self.ctx.vertex_array(self.prog, [
            (self.vbo, "2f 4f 4f 3f 4f/i", "in_ort", "in_seiten", "in_uv", "in_wahl", "in_farbe")])

    def pruefen(self) -> None:
        """Ab jetzt jeden Blit gegen das Original halten (Tests, langsam). Was
        nicht mehr stimmt, steht danach mit der Stelle im Code in `veraltet`."""
        self.platz = _Pruefplatz(self)

    # ---- Einhaengen -------------------------------------------------------
    def einhaengen(self) -> None:
        """pygame.draw und pygame.transform.scale erkennen von jetzt an eine
        GLFlaeche. GRUND, warum hier und nicht an jeder Stelle im Spiel: es sind
        ueber tausend, und jede neue muesste daran denken."""
        global _ECHT
        if _ECHT is None:
            _ECHT = ({n: getattr(pygame.draw, n) for n in _FORMEN if hasattr(pygame.draw, n)},
                     pygame.transform.scale)
            for n, echt in _ECHT[0].items():
                setattr(pygame.draw, n, _huelle(n, echt))
            pygame.transform.scale = _scale(_ECHT[1])
        self.draw = _ECHT[0]

    @staticmethod
    def aushaengen() -> None:
        global _ECHT
        if _ECHT is not None:
            for n, echt in _ECHT[0].items():
                setattr(pygame.draw, n, echt)
            pygame.transform.scale = _ECHT[1]
            _ECHT = None

    def freigeben(self) -> None:
        """Alles loslassen, solange es das Fenster noch gibt."""
        self.aushaengen()
        self.aktiv = None
        for ding in (self.pilze, self.mauern):
            if ding is not None:
                ding.freigeben()
        self.pilze = self.mauern = None
        for f in self.flaechen.values():
            f.freigeben()
        self.flaechen.clear()
        for e in self.einzeln.values():
            e[1].release()
        self.einzeln.clear()
        for ding in (self.bogen, self.vao, self.vbo, self.prog):
            ding.release()
        self.platz.clear()

    # ---- Flaechen ------------------------------------------------------------
    def vorrat(self, name: str, groesse, alpha: bool = False, tiefe: bool = False) -> GLFlaeche:
        """Eine Flaeche je Zweck, wie render.Flaechenvorrat."""
        f = self.flaechen.get(name)
        if f is None:
            f = self.flaechen[name] = GLFlaeche(self, groesse, alpha, tiefe)
        else:
            f.groesse_setzen(groesse)
        f.quelle = None
        f.deck = 255
        return f

    def wechseln(self, flaeche) -> None:
        """Ab jetzt wird auf `flaeche` gemalt; vorher alles hinueber, was noch
        fuer die alte aussteht."""
        self.spuelen()
        if self.modus:
            self.modus_setzen(MISCHEN)
        self.aktiv = flaeche
        if flaeche is None:
            return
        if flaeche.fbo is None or flaeche.mass[0] < flaeche.w or flaeche.mass[1] < flaeche.h:
            flaeche.anlegen()
        flaeche.quelle = None
        flaeche.fbo.use()
        flaeche.fbo.viewport = (0, 0, flaeche.w, flaeche.h)
        self.prog["ziel"] = (flaeche.w, flaeche.h)
        if self.kopf != 1.0:
            self.kopf = self.prog["kopf"] = 1.0
        self.ausschnitt()

    def ausschnitt(self) -> None:
        f = self.aktiv
        c = f.clip
        f.fbo.scissor = (0, 0, f.w, f.h) if c is None else (c.x, c.y, c.w, c.h)

    def leeren(self, flaeche, r, g, b, a) -> None:
        """Die ganze Flaeche in einer Farbe. Was fuer sie noch aussteht, sieht
        niemand mehr."""
        if self.aktiv is flaeche:
            del self.daten[:]
        else:
            self.wechseln(flaeche)
        flaeche.fbo.clear(r * a, g * a, b * a, a, 1.0, viewport=(0, 0, flaeche.w, flaeche.h))

    def tiefe_leeren(self) -> None:
        """Den Tiefenpuffer der aktiven Flaeche, ihre Farben bleiben."""
        self.spuelen()
        f = self.aktiv.fbo
        # Die Sperre der Farben gilt in moderngl erst ab dem naechsten `use` -
        # ohne das zweite kaeme danach keine Farbe mehr an.
        f.color_mask = (False, False, False, False)
        f.use()
        f.clear(depth=1.0)
        f.color_mask = (True, True, True, True)
        f.use()

    # ---- Der Schwung ------------------------------------------------------------
    def _blend(self, modus: int) -> None:
        m = self.mgl
        self.ctx.blend_func = ((m.ONE, m.ONE_MINUS_SRC_ALPHA) if modus == MISCHEN else
                               (m.ONE, m.ZERO) if modus == ERSETZEN else (m.ZERO, m.SRC_ALPHA))

    def verwerfen(self) -> None:
        """Ein angefangenes Bild fallen lassen (GLNichtMoeglich)."""
        del self.daten[:]
        if self.blende is not None:
            self.blende[1] = 0
        self.prog["loch"] = (0.0, 0.0, 0.0)
        if self.modus != MISCHEN:
            self.modus_setzen(MISCHEN)
        for f in self.flaechen.values():
            f.clip = None
        self.wechseln(None)

    def modus_setzen(self, modus: int) -> None:
        self.spuelen()
        self.modus = modus
        self._blend(modus)

    def spuelen(self) -> None:
        """Alles, was aufgeschrieben ist, an die Grafikkarte."""
        daten = self.daten
        n = len(daten) // ZAHLEN
        if not n:
            return
        if n > self._platz_vbo:
            self._platz_vbo = 2 * n
            self.vao.release()
            self.vbo.release()
            self._vbo_anlegen()
        self.bogen.use(0)
        self.vbo.orphan()
        self.vbo.write(daten)
        self.vao.render(self.mgl.TRIANGLE_STRIP, vertices=4, instances=n)
        del daten[:]
        self.zaehler["stuecke"] += n
        self.zaehler["schwuenge"] += 1

    def stueck(self, e, bild, ort, teil, zusatz) -> None:
        """Ein Bild vom Bogen (oder als einzelne Textur) aufschreiben."""
        x, y = int(ort[0]), int(ort[1])
        verweis, u, v, lage, w, h = e
        if verweis is None and type(e) is _Stelle:
            # Nur ein Teil des Bildes ist geladen (_fluechtig_laden).
            teil = e.teil if teil is None else pygame.Rect(teil).clip(e.teil)
            if teil.w <= 0 or teil.h <= 0:
                return
            if e.versetzt:
                x, y = x + teil.x, y + teil.y
        if teil is not None:
            tx, ty, tw, th = _rect(teil)
            if tx < 0:
                tw, x, tx = tw + tx, x - tx, 0
            if ty < 0:
                th, y, ty = th + ty, y - ty, 0
            w, h = min(tw, w - tx), min(th, h - ty)
            if w <= 0 or h <= 0:
                return
        else:
            tx = ty = 0
        f = self.aktiv
        if x >= f.w or y >= f.h or x + w <= 0 or y + h <= 0:
            return
        f.noch_leer = False
        a = bild.get_alpha()
        a = 1.0 if a is None else a / 255.0
        if lage < 0:
            return self._einzeln_stueck(e, bild, x, y, tx, ty, w, h, a, zusatz)
        self.dazu((x, y, w, 0.0, 0.0, h, u + tx, v + ty, w, h, lage, BILD, zusatz, 1.0, 1.0, 1.0, a))

    # ---- Der Bogen -----------------------------------------------------------------
    def _bogen_neu(self) -> None:
        """Ein leerer Bogen. Was gebraucht wird, kommt von selbst wieder."""
        self.spuelen()
        if self.bogen is not None:
            self.bogen.release()
        self.bogen = self.ctx.texture_array((self.seite, self.seite, self.lagen), 4)
        self.bogen.filter = (self.mgl.NEAREST, self.mgl.NEAREST)
        self.bogen.repeat_x = self.bogen.repeat_y = False
        self.bogen_nr += 1               # wer sich Orte gemerkt hat, merkt es daran
        self.platz.clear()
        self.regale: list = []           # [Lage, y, Hoehe, frei ab x]
        self._naechste = (1, 0)          # Lage und y des naechsten Regals
        self._fluechtig = [0, 0, 0]      # x, y, Hoehe der Zeile auf Lage 0

    def _regal(self, w: int, h: int):
        """Ein Platz (Lage, x, y) fuer w x h Pixel, oder None: der Bogen ist voll."""
        for r in self.regale:
            if r[2] >= h and r[2] <= h * 1.35 + 4 and self.seite - r[3] >= w:
                x = r[3]
                r[3] += w
                return r[0], x, r[1]
        lage, y = self._naechste
        hoch = min(self.seite, (h + 7) // 8 * 8)
        if y + hoch > self.seite:
            lage, y = lage + 1, 0
        if lage >= self.lagen:
            return None
        self._naechste = (lage, y + hoch)
        self.regale.append([lage, y, hoch, w])
        return lage, 0, y

    def wechselhaft(self, flaeche) -> None:
        """Diese Flaeche wird immer wieder uebermalt: jedes Mal neu laden."""
        self.wechselnd[id(flaeche)] = weakref.ref(flaeche)
        self.platz.pop(id(flaeche), None)
        self._einzeln_weg(id(flaeche))

    def frisch(self, bild, stand) -> None:
        """Dieses Bild wird manchmal uebermalt, und `stand` sagt, wann (die
        Flecken am Boden, World.dekal_stand): nur dann neu laden, an
        denselben Platz."""
        nummer = id(bild)
        alt = self.staende.get(nummer)
        if alt is not None and alt[0]() is bild and alt[1] == stand:
            return
        self.staende[nummer] = (weakref.ref(bild), stand)
        e = dict.get(self.platz, nummer)     # an der Pruefung vorbei: hier wird es ja neu
        if e is not None and e[0]() is bild:
            self.spuelen()
            self.bogen.write(_bytes(bild), viewport=(e[1], e[2], e[3], e[4], e[5], 1))
            self.platz[nummer] = e
            self.zaehler["hoch"] += 1

    def geaendert(self, bild) -> None:
        """Dieses grosse Bild wurde gerade neu gemalt (App._gl_hoch)."""
        self.staende[id(bild)] = (weakref.ref(bild), self.nr)
        e = self.einzeln.get(id(bild))
        if e is not None:
            e[4] = True

    def _ist_wechselhaft(self, bild) -> bool:
        v = self.wechselnd.get(id(bild))
        return v is not None and v() is bild

    def einordnen(self, bild, teil, bleibt: bool = False):
        """Wo liegt dieses Bild auf der Grafikkarte? Ist es neu, kommt es hin."""
        w, h = bild.get_size()
        if w <= 0 or h <= 0:
            return None
        nummer = id(bild)
        wechselt = self._ist_wechselhaft(bild)
        if not bleibt and not wechselt:
            v = self.gesehen.get(nummer)
            if v is not None and v[0]() is bild:
                bleibt = v[1] != self.nr
            else:
                self.gesehen[nummer] = (weakref.ref(bild), self.nr)
        gross = K.OPENGL["einzeln_ab"]
        if (w > gross or h > gross) and (bleibt or w > self.seite or h > self.seite):
            return (None, 0, 0, -1, w, h)            # eine Textur fuer sich
        if not bleibt:
            return self._fluechtig_laden(bild, w, h, teil)
        ort = self._regal(w, h)
        if ort is None:
            # Voll: mit doppelt so vielen Lagen neu anfangen, bis zur Grenze.
            self.lagen = min(int(K.OPENGL["lagen"][1]), self.lagen * 2)
            self._bogen_neu()
            ort = self._regal(w, h)
        lage, x, y = ort
        self.bogen.write(_bytes(bild), viewport=(x, y, lage, w, h, 1))
        self.zaehler["hoch"] += 1
        self.gesehen.pop(nummer, None)
        e = self.platz[nummer] = (weakref.ref(bild), x, y, lage, w, h)
        if not bild.get_flags() & pygame.RLEACCEL:
            # RLE-Bilder uebermalt niemand, und ihre Bytes zu lesen hiesse sie
            # jedes Mal auspacken: die Stichprobe laesst sie aus.
            self._runde.append([e[0], None])
        return e

    def _fluechtig_laden(self, bild, w, h, teil):
        """Auf Lage 0, nur fuer jetzt - von einer grossen Flaeche nur, wo etwas ist."""
        dx = dy = 0
        if teil is not None:
            r = pygame.Rect(teil).clip((0, 0, w, h))
        elif w * h > 16384 and bild.get_flags() & pygame.SRCALPHA:
            r = bild.get_bounding_rect()
        else:
            r = None
        if r is not None:
            if r.w <= 0 or r.h <= 0:
                return None
            if r.size != (w, h):
                dx, dy = r.x, r.y
                quelle, lw, lh = bild.subsurface(r), r.w, r.h
            else:
                r = None
        if r is None:
            quelle, lw, lh = bild, w, h
        x, y, zeile = self._fluechtig
        if x + lw > self.seite:
            x, y, zeile = 0, y + zeile, 0
        if y + lh > self.seite:
            self.spuelen()               # was dort liegt, wird noch gebraucht
            x = y = zeile = 0
        self.bogen.write(_bytes(quelle), viewport=(x, y, 0, lw, lh, 1))
        self.zaehler["hoch"] += 1
        self._fluechtig = [x + lw, y, max(zeile, lh)]
        if r is None:
            return (None, x, y, 0, w, h)
        # Ohne `teil` soll das ganze Bild hin: dann rueckt das Stueck um seinen
        # Ort im Bild weiter. Mit `teil` zaehlt der Ort schon fuer den Teil.
        return _Stelle((None, x - dx, y - dy, 0, w, h), r, teil is None)

    # ---- Grosse Bilder: eine Textur fuer sich -----------------------------------------
    def _einzeln_weg(self, nummer) -> None:
        e = self.einzeln.pop(nummer, None)
        if e is not None:
            self.spuelen()
            e[1].release()

    def _einzeln_textur(self, bild, weich: bool, stand=None):
        """Die Textur eines grossen (oder zu vergroessernden) Bildes."""
        nummer = id(bild)
        e = self.einzeln.get(nummer)
        if e is not None and e[0]() is not bild:
            self._einzeln_weg(nummer)
            e = None
        if e is None:
            tex = self.ctx.texture(bild.get_size(), 4, _bytes(bild))
            tex.repeat_x = tex.repeat_y = False
            tex.filter = (self.mgl.NEAREST, self.mgl.NEAREST)
            self.zaehler["hoch"] += 1
            e = self.einzeln[nummer] = [weakref.ref(bild), tex, False, self.nr, False]
            self._runde.append([e[0], None])
        elif e[4] or self._ist_wechselhaft(bild):
            self.spuelen()
            e[4] = False
            e[1].write(_bytes(bild))
            self.zaehler["hoch"] += 1
        if e[2] != weich:
            self.spuelen()
            e[2] = weich
            f = self.mgl.LINEAR if weich else self.mgl.NEAREST
            e[1].filter = (f, f)
        e[3] = self.nr
        return e[1]

    def _einzeln_stueck(self, e, bild, x, y, tx, ty, w, h, a, zusatz) -> None:
        tex = self._einzeln_textur(bild, False)
        b, hh = float(e[4]), float(e[5])
        self.spuelen()
        tex.use(1)
        self.dazu((x, y, w, 0.0, 0.0, h, tx / b, ty / hh, w / b, h / hh, 0.0, EINZEL, zusatz, 1.0, 1.0, 1.0, a))
        self.spuelen()

    def einzeln_auflegen(self, bild, rect, deckung, dazu, weich) -> None:
        tex = self._einzeln_textur(bild, weich)
        x, y, w, h = _rect(rect)
        self.spuelen()
        tex.use(1)
        s = deckung / 255.0
        # Zum Addieren steckt die Staerke in der Farbe, die Deckkraft zaehlt dort nicht.
        farbe = (s, s, s, 1.0) if dazu else (1.0, 1.0, 1.0, s)
        self.dazu((x, y, w, 0.0, 0.0, h, 0.0, 0.0, 1.0, 1.0, 0.0, EINZEL, 1.0 if dazu else 0.0) + farbe)
        self.spuelen()

    def flaeche_auflegen(self, quelle, x, y, w, h, deck, weich, teil=None) -> None:
        """Eine GLFlaeche (oder ein Teil davon) als Bild auf die aktive."""
        self.spuelen()
        self._flaeche_binden(quelle, weich)
        mb, mh = float(quelle.mass[0]), float(quelle.mass[1])
        r = pygame.Rect(0, 0, quelle.w, quelle.h)
        if teil is not None:
            r = pygame.Rect(teil).clip(r)
            w, h = r.w, r.h
        self.dazu((x, y, w, 0.0, 0.0, h, r.x / mb, r.y / mh, r.w / mb, r.h / mh, 0.0, FERTIG, 0.0,
                   1.0, 1.0, 1.0, deck / 255.0))
        self.spuelen()

    def kreis_auflegen(self, ziel, quelle, mitte, radius: int) -> None:
        """Von `quelle` (so gross wie `ziel`) nur einen Kreis, an dieselbe Stelle."""
        self.wechseln(ziel)
        self.prog["loch"] = (float(mitte[0]), float(mitte[1]), float(radius))
        self.flaeche_auflegen(quelle, 0, 0, quelle.w, quelle.h, 255, False)
        self.prog["loch"] = (0.0, 0.0, 0.0)

    def schatten_auflegen(self, quelle, rect, hoechstens: int) -> None:
        """Eine GLFlaeche vergroessert auf die aktive, nirgends deckender als
        `hoechstens`."""
        self.spuelen()
        self._flaeche_binden(quelle, False)
        x, y, w, h = _rect(rect)
        self.dazu((x, y, w, 0.0, 0.0, h, 0.0, 0.0, quelle.w / float(quelle.mass[0]), quelle.h / float(quelle.mass[1]),
                   0.0, SCHATTEN, 0.0, 1.0, 1.0, 1.0, hoechstens / 255.0))
        self.spuelen()

    def _flaeche_binden(self, quelle, weich) -> None:
        if quelle.fbo is None:
            quelle.anlegen()
        f = self.mgl.LINEAR if weich else self.mgl.NEAREST
        quelle.tex.filter = (f, f)
        quelle.tex.use(1)

    # ---- Ist noch richtig, was auf dem Bogen liegt? --------------------------------------
    def _stichprobe(self) -> None:
        """Ein paar gemerkte Bilder je Bild gegen ihr Original halten. Hat sich
        eines geaendert, uebermalt es jemand: ab jetzt jedes Mal neu laden."""
        n = K.OPENGL["stichprobe"]
        runde = self._runde
        for _ in range(min(n, len(runde))):
            eintrag = runde.pop()
            bild = eintrag[0]()
            if bild is None:
                continue
            if id(bild) in self.staende or self._ist_wechselhaft(bild):
                continue                 # sagt selbst Bescheid (frisch) oder laedt ohnehin jedes Mal
            stand = _stand(bild)
            if eintrag[1] is not None and eintrag[1] != stand:
                self._gemeldet(bild)
                continue
            eintrag[1] = stand
            self._zurueck.append(eintrag)
        if not runde:
            self._runde, self._zurueck = self._zurueck, []

    def _gemeldet(self, bild) -> None:
        self.veraltet.append((bild.get_size(), self.nr))
        del self.veraltet[:-50]
        self.wechselhaft(bild)

    # ---- Ein Bild ---------------------------------------------------------------------------
    def beginnen(self) -> None:
        """Ein neues Bild faengt an."""
        self.nr += 1
        self._fluechtig = [0, 0, 0]
        self.welt = None
        if self.blende is not None:
            # Nur wer jetzt ausblendet, zeigt es auch (Ueberblendung.zeichnen):
            # sonst blieb es stehen, wenn mittendrin der Prozessor uebernahm.
            self.blende[1] = 0
        self._stichprobe()
        if self.nr % 240 == 0:
            self._aufraeumen()

    def _aufraeumen(self) -> None:
        """Was es nicht mehr gibt, vergessen."""
        for d in (self.gesehen, self.wechselnd, self.platz, self.staende):
            for k in [k for k, v in d.items() if (v[0] if type(v) is tuple else v)() is None]:
                del d[k]
        alt = self.nr - K.OPENGL["einzeln_frist"]
        for k in [k for k, e in self.einzeln.items() if e[0]() is None or e[3] < alt]:
            self._einzeln_weg(k)

    def welt_zeigen(self, flaeche, ecke, zoom: float) -> None:
        """Diese Flaeche ist die Welt: sie kommt beim Zusammensetzen in voller
        Fensteraufloesung unter die Anzeige, an die Stelle `ecke` (im 640 x
        360-Bild, darf krumm sein)."""
        self.welt = (flaeche, (float(ecke[0]), float(ecke[1])), float(zoom))

    def welt_festhalten(self) -> None:
        """Die Welt des letzten Bildes aufheben (render.Ueberblendung)."""
        if self._letzte_welt is None:
            self.blende = None
            return
        f, ecke, zoom = self._letzte_welt
        self.wechseln(None)
        g = self.vorrat("ueberblendung", (f.w, f.h))
        self.wechseln(g)
        self.flaeche_auflegen(f, 0, 0, f.w, f.h, 255, False)
        self.blende = [(g, ecke, zoom), 0]

    def _auf_schirm(self, masse) -> None:
        self.wechseln(None)
        s = self.schirm
        s.use()
        s.viewport = s.scissor = (0, 0) + tuple(masse)
        self.prog["ziel"] = tuple(masse)
        if self.kopf != -1.0:
            self.kopf = self.prog["kopf"] = -1.0

    def zusammensetzen(self, masse, viewport, anzeige, weich: bool, hoch=()) -> None:
        """Alles ins Fenster: die Welt, das ausblendende Bild davor, die
        Anzeige (640 x 360) und was in Fensteraufloesung gemalt wird."""
        self._auf_schirm(masse)
        self.schirm.clear(*(c / 255.0 for c in K.C_VOID))
        vp = pygame.Rect(viewport)
        sk = vp.width / float(K.GAME_W)
        innen = vp.clip((0, 0) + tuple(masse))
        # Fenster von oben gezaehlt, OpenGL zaehlt von unten.
        self.schirm.scissor = (innen.x, masse[1] - innen.bottom, innen.w, innen.h)
        for lage, deck in ((self.welt, 255), (self.blende[0], self.blende[1]) if self.blende else (None, 0)):
            if lage is None or deck <= 0:
                continue
            f, (ox, oy), z = lage
            # Hart, solange ein Weltpixel mindestens zwei Fensterpixel deckt.
            self._flaeche_binden(f, sk / z < 2.0)
            mb, mh = f.mass
            self.dazu((vp.x + ox * sk, vp.y + oy * sk, f.w * sk / z, 0.0, 0.0, f.h * sk / z,
                       0.0, 0.0, f.w / mb, f.h / mh, 0.0, FERTIG, 0.0, 1.0, 1.0, 1.0, deck / 255.0))
            self.spuelen()
        if anzeige is not None:
            self._flaeche_binden(anzeige, weich)
            mb, mh = anzeige.mass
            self.dazu((vp.x, vp.y, vp.w, 0.0, 0.0, vp.h, 0.0, 0.0, anzeige.w / mb, anzeige.h / mh,
                       0.0, FERTIG, 0.0, 1.0, 1.0, 1.0, 1.0))
            self.spuelen()
        for bild, rect in hoch:
            x, y, w, h = _rect(rect)
            tex = self._einzeln_textur(bild, False)
            tex.use(1)
            self.dazu((x, y, w, 0.0, 0.0, h, 0.0, 0.0, 1.0, 1.0, 0.0, EINZEL, 0.0, 1.0, 1.0, 1.0, 1.0))
            self.spuelen()
        self._letzte_welt = self.welt

    def bild_zeigen(self, masse, viewport, bild, weich: bool, hoch=()) -> None:
        """Ein fertiges pygame-Bild ins Fenster (was der Prozessor gezeichnet hat)."""
        f = self.vorrat("fertig", bild.get_size())
        if f.fbo is None or f.mass[0] < f.w or f.mass[1] < f.h:
            f.anlegen()
        self.wechselhaft(bild)
        self.wechseln(f)
        self.einzeln_auflegen(bild, (0, 0) + bild.get_size(), 255, False, False)
        self.welt = None
        self.zusammensetzen(masse, viewport, f, weich, hoch)
        self._letzte_welt = None

    def foto(self, masse) -> pygame.Surface:
        """Was im Fenster steht, als Flaeche."""
        roh = self.schirm.read(viewport=(0, 0) + tuple(masse), components=3, alignment=1)
        return pygame.transform.flip(pygame.image.frombytes(roh, tuple(masse), "RGB"), False, True)


class _Pruefplatz(dict):
    """Das Verzeichnis des Bogens fuer Tests: jedes Nachschlagen prueft, ob das
    Bild noch so ist, wie es geladen wurde (Grafik.pruefen)."""

    def __init__(self, grafik) -> None:
        super().__init__()
        self.grafik = grafik
        self.stand: dict = {}

    def __setitem__(self, nummer, e) -> None:
        self.stand[nummer] = _stand(e[0]())
        super().__setitem__(nummer, e)

    def get(self, nummer, sonst=None):
        e = super().get(nummer)
        if e is None:
            return sonst
        bild = e[0]()
        if bild is not None and self.stand.get(nummer) != _stand(bild):
            import traceback
            stelle = [f for f in traceback.extract_stack() if "gl_flaeche" not in f.filename][-1]
            self.grafik.veraltet.append((bild.get_size(), "%s:%d" % (stelle.filename.split("/")[-1], stelle.lineno)))
            self.pop(nummer)
            return sonst
        return e


class _Stelle(tuple):
    """Ein Platz fuer einen Teil eines Bildes: nur `teil` davon ist geladen."""
    def __new__(cls, werte, teil, versetzt):
        s = super().__new__(cls, werte)
        s.teil, s.versetzt = teil, versetzt
        return s


def _bytes(bild) -> bytes:
    """Die Pixel als RGBA. Ein Farbschluessel wird dabei durchsichtig."""
    return pygame.image.tobytes(bild, "RGBA")


def _stand(bild) -> int:
    """Ein Abdruck der Pixel, zum Vergleichen."""
    try:
        return zlib.crc32(bild.get_buffer().raw if bild.get_pitch() * bild.get_height() < 65536
                          else pygame.image.tobytes(bild, "RGBA"))
    except (pygame.error, ValueError, BufferError):
        return 0


# ---- Die Huellen um pygame.draw (Grafik.einhaengen) ------------------------------

_FORMEN = ("rect", "line", "lines", "aaline", "aalines", "circle", "polygon", "ellipse", "arc")
_ECHT = None


def _huelle(name: str, echt):
    malen = getattr(GLFlaeche, "draw_" + name)

    def neu(ziel, *a, **k):
        if type(ziel) is GLFlaeche:
            return malen(ziel, *a, **k)
        return echt(ziel, *a, **k)
    neu.__name__ = name
    return neu


def _scale(echt):
    def scale(quelle, groesse, ziel=None):
        if type(quelle) is not GLFlaeche:
            return echt(quelle, groesse) if ziel is None else echt(quelle, groesse, ziel)
        # Vergroessern heisst hier nur: mit anderen Massen auflegen.
        if type(ziel) is not GLFlaeche:
            ziel = GLFlaeche(quelle.g, groesse, quelle.alpha)
        ziel.quelle, ziel.deck, ziel.weich = quelle, 255, False
        return ziel
    return scale


# ══════════════════════════════════════════════════════════════════
# Dasselbe mit und ohne Grafikkarte
# ══════════════════════════════════════════════════════════════════

def wechselhaft(ziel, flaeche) -> None:
    """`flaeche` wird jedes Bild neu bemalt und dann auf `ziel` gelegt."""
    if type(ziel) is GLFlaeche:
        ziel.g.wechselhaft(flaeche)


def hilfsflaeche(ziel, name: str, groesse):
    """Eine leere, durchsichtige Flaeche dort, wo auch `ziel` liegt - oder None,
    wenn das der Prozessor ist (dann nimmt der Aufrufer seine eigene)."""
    if type(ziel) is not GLFlaeche:
        return None
    f = ziel.g.vorrat(name, groesse, True)
    f.fill((0, 0, 0, 0))
    return f


def strich(ziel, farbe, deckung: float, von, bis) -> None:
    """Eine Linie, `deckung` (0..1) stark mit dem gemischt, was darunter liegt.
    Der Prozessor liest dazu die Farbe in der Mitte der Linie; auf der
    Grafikkarte laesst sich nichts lesen, dort mischt sie selbst."""
    if type(ziel) is GLFlaeche:
        g = ziel.g
        if g.aktiv is not ziel:
            g.wechseln(ziel)
        if g.modus:
            g.modus_setzen(MISCHEN)
        ziel.noch_leer = False
        ziel._linie(_farbe(tuple(farbe[:3]) + (int(deckung * 255),)),
                    int(von[0]), int(von[1]), int(bis[0]), int(bis[1]), 1)
        return
    boden = ziel.get_at((int((von[0] + bis[0]) / 2), int((von[1] + bis[1]) / 2)))
    pygame.draw.line(ziel, [int(boden[j] + (farbe[j] - boden[j]) * deckung) for j in range(3)], von, bis, 1)


def aufziehen(ziel, bild, rect, deckung: int = 255, dazu: bool = False) -> None:
    """`bild` weich auf `rect` vergroessert auflegen, wahlweise addiert. Mit der
    Grafikkarte vergroessert sie, sonst pygame."""
    if type(ziel) is GLFlaeche:
        ziel.bild_in(bild, rect, deckung, dazu)
        return
    r = pygame.Rect(rect)
    gross = pygame.transform.smoothscale(bild, r.size)
    if deckung < 255:
        if dazu:
            gross.fill((deckung, deckung, deckung), special_flags=pygame.BLEND_RGB_MULT)
        else:
            gross.set_alpha(deckung)
    ziel.blit(gross, r.topleft, special_flags=pygame.BLEND_RGB_ADD if dazu else 0)
