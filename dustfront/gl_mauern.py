"""
DUSTFRONT - Mauern, Kisten und Faesser auf der Grafikkarte
==========================================================

Dieselben Waende wie in render.Renderer._stehende_zeichnen, nur rechnet ihre
Perspektive hier die Grafikkarte. In Python lief dafuer jedes Bild eine Schleife
ueber jede sichtbare Mauerkachel - herausgezoomt war das der groesste Posten,
der dem Prozessor noch blieb (docs/GRAFIKKARTE.md).

An einer Mauer aendert sich von Bild zu Bild nur, von wo man sie ansieht. Ihre
Masse, Farben und Bilder liegen darum fest auf der Grafikkarte, je Block von
render.BODEN_STUECK Kacheln einmal, bis sich dort eine Kachel aendert. Je Bild
gehen nur noch die Kamera und die Augenhoehe hinueber.

**Die Reihenfolge** (erst alle Seiten von aussen nach innen, dann alle
Oberseiten, zuletzt die Kanten) macht der Tiefenpuffer: wer weiter von der
Bildmitte weg liegt, liegt tiefer.

**Brennende Kisten** (Ebene.glut) flackern und wechseln ihr Bild. Die nimmt der
Block aus, sie zeichnet weiter render._stehende_zeichnen.

Wer an der Rechnung dort etwas aendert, aendert es auch hier; der Test
"Gefecht: Grafikkarte und Prozessor" in tests/test_grafikkarte.py vergleicht.
"""

from __future__ import annotations

import math
from array import array

from . import config as K

_ZAHLEN = 15
# Was ein Stueck ist (`art` im Shader).
SCHATTEN, FLACH, SEITE, FUGE, SOHLE, KREIS, OBEN, KANTE = range(8)
NORD, SUED, WEST, OST = range(4)

_VERTEX = """#version 330
in vec4 in_kasten;                      // x0, y0 (Weltpixel), Breite, Hoehe im Grundriss
in vec4 in_wie;                         // art, seite, Hoehe der Mauer, was sonst (siehe unten)
in vec3 in_farbe; in vec4 in_bild;      // Farbe 0..255; u, v, Lage auf dem Bogen, was sonst
uniform vec2 ziel; uniform vec2 ecke; uniform float auge; uniform float hell;
out vec2 uv; flat out vec4 wahl; flat out vec3 farbe;
vec2 rund(vec2 p) { return floor(p + 0.5); }
void main() {
    vec2 e = vec2(gl_VertexID & 1, gl_VertexID >> 1);
    gl_Position = vec4(2.0, 2.0, 2.0, 1.0);          // weg, bis das Gegenteil feststeht
    uv = vec2(0.0); wahl = vec4(0.0); farbe = in_farbe;
    int art = int(in_wie.x + 0.5), seite = int(in_wie.y + 0.5);
    vec2 a = in_kasten.xy - ecke, b = a + in_kasten.zw;            // der Grundriss
    if (art <= 1) {                                                // liegt flach: ein Bild
        vec2 p = trunc(a) + e * in_kasten.zw;
        uv = in_bild.xy + e * in_kasten.zw;
        wahl = vec4(1.0, in_bild.z, 0.0, 0.0);
        gl_Position = vec4(p / ziel * 2.0 - 1.0, 0.999, 1.0);
        return;
    }
    vec2 m = ziel * 0.5;
    float k = auge / max(1.0, auge - in_wie.z);
    vec2 oa = m + (a - m) * k, ob = m + (b - m) * k;               // die Oberseite
    vec2 weg = (a + b) * 0.5 - m;
    float weit = min(dot(weg, weg) / 4.0e7, 1.0);
    float tief = 0.5 + 0.49 * weit;                                // Seiten hinter allen Oberseiten
    vec2 p;
    if (art <= 4) {
        // Eine Seite sieht man nur, wo sich die Oberseite von ihr weg neigt.
        bool da = seite == 0 ? oa.y > a.y + 0.5 : seite == 1 ? ob.y < b.y - 0.5
                : seite == 2 ? oa.x > a.x + 0.5 : ob.x < b.x - 0.5;
        if (!da) return;
        // Von der Sohle (t = 0) zum Kopf (t = 1), laengs von l0 nach l1.
        bool quer = seite <= 1;
        float t = art == 2 ? 0.0 : in_wie.w;
        float s0 = quer ? (seite == 0 ? a.y : b.y) : (seite == 2 ? a.x : b.x);
        float s1 = quer ? (seite == 0 ? oa.y : ob.y) : (seite == 2 ? oa.x : ob.x);
        vec2 l = quer ? vec2(a.x, b.x) : vec2(a.y, b.y), ol = quer ? vec2(oa.x, ob.x) : vec2(oa.y, ob.y);
        float laengs, hoch;
        if (art == 2) {
            // Das Trapez. Jede Ecke auf ganze Pixel, der Rand gehoert dazu.
            float unten = trunc(s0), oben = trunc(s1);
            bool kopf = e.y > 0.5;
            laengs = trunc(kopf ? (e.x > 0.5 ? ol.y : ol.x) : (e.x > 0.5 ? l.y : l.x)) + e.x;
            hoch = kopf ? oben + (oben >= unten ? 1.0 : 0.0) : unten + (oben >= unten ? 0.0 : 1.0);
        } else {
            vec2 q = trunc(mix(l, ol, t));
            laengs = e.x > 0.5 ? q.y + 1.0 : q.x;
            hoch = trunc(mix(s0, s1, t)) + e.y;
        }
        p = quer ? vec2(laengs, hoch) : vec2(hoch, laengs);
    } else if (art == 5) {
        // Ein Fass: Kreise vom Fuss bis zum Deckel, unten dunkel, oben hell.
        vec2 fuss = (a + b) * 0.5, deckel = (oa + ob) * 0.5;
        float schritte = max(2.0, trunc(abs(deckel.x - fuss.x) + abs(deckel.y - fuss.y)) + 1.0), i = in_wie.w;
        if (i > schritte) return;
        float t = i / schritte, f = (0.45 + 0.4 * t) * hell, r0 = (b.x - a.x) * 0.5, r1 = (ob.x - oa.x) * 0.5;
        for (float j = 1.0; j <= in_bild.w; j += 1.0)
            if (trunc(schritte * j / (in_bild.w + 1.0)) == i) { f *= 0.62; break; }
        farbe = trunc(in_farbe * f);
        float r = max(1.0, floor(r0 + (r1 - r0) * t + 0.5));
        uv = (e * 2.0 - 1.0) * r;
        p = rund(fuss + (deckel - fuss) * t) + uv;
        wahl = vec4(2.0, r, 0.0, 0.0);
    } else {
        vec2 ra = rund(oa), rb = rund(ob);
        if (art == 6) {                                            // die Oberseite: ein Bild
            p = ra + e * (rb - ra);
            uv = in_bild.xy + e * (rb - ra);
            wahl = vec4(1.0, in_bild.z, 0.0, 0.0);
            tief = 0.49 * weit;
        } else {                                                   // ihre Kante: eine Linie
            vec2 q0 = seite == 1 ? vec2(ra.x, rb.y - 1.0) : seite == 3 ? vec2(rb.x - 1.0, ra.y) : ra;
            vec2 q1 = seite <= 1 ? vec2(rb.x, q0.y + 1.0) : vec2(q0.x + 1.0, rb.y);
            p = q0 + e * (q1 - q0);
            tief = -0.5;
        }
    }
    gl_Position = vec4(p / ziel * 2.0 - 1.0, tief, 1.0);
}
"""

_FRAGMENT = """#version 330
uniform sampler2DArray bogen;
in vec2 uv; flat in vec4 wahl; flat in vec3 farbe; out vec4 aus;
void main() {
    if (wahl.x < 0.5) { aus = vec4(farbe / 255.0, 1.0); return; }
    if (wahl.x > 1.5) {
        if (length(uv) > wahl.y) discard;
        aus = vec4(farbe / 255.0, 1.0);
        return;
    }
    vec4 c = texelFetch(bogen, ivec3(ivec2(floor(uv)), int(wahl.y + 0.5)), 0);
    if (c.a == 0.0) discard;
    aus = vec4(c.rgb * c.a, c.a);
}
"""


class MauerMaler:
    """Das Programm und die fertigen Bloecke (gl_flaeche.Grafik.mauern)."""

    def __init__(self, grafik) -> None:
        self.g = grafik
        self.prog = grafik.ctx.program(vertex_shader=_VERTEX, fragment_shader=_FRAGMENT)
        self.prog["bogen"] = 0
        # (id der Liste fester Kacheln aus render._bodenstueck, Helligkeit, Auge)
        #   -> [Liste, [(VAO, VBO, Anzahl) oder None] fuer Schatten und Mauern,
        #       Nummer des Bogens, zuletzt gebraucht, was darin brennt, Bilder]
        self.bloecke: dict = {}
        self.bilder: list = []

    def freigeben(self) -> None:
        for e in self.bloecke.values():
            self._weg(e)
        self.bloecke.clear()
        self.prog.release()

    @staticmethod
    def _weg(e) -> None:
        for teil in e[1]:
            if teil is not None:
                teil[0].release()
                teil[1].release()

    # ---- Bauen ---------------------------------------------------------------
    def _block(self, r, e, fest, dunkel, auge: float, brennt) -> list:
        """Die Mauern eines Blocks auf die Grafikkarte. `r` ist der Renderer:
        von ihm kommen die Bilder, wie sie auch der Prozessor nimmt."""
        g = self.g
        nr = g.bogen_nr                  # laeuft der Bogen beim Bauen ueber, gelten die Orte nicht
        T = K.TILE
        hell = 1.0 if dunkel is None else dunkel / 255.0
        licht = {NORD: 0.56, SUED: 0.82, WEST: 0.74, OST: 0.66}
        unten, d = array("f"), array("f")

        def ton(grund, f, faktor=1.0):
            return tuple(max(0, min(255, int(c * f * faktor))) for c in grund)

        def bild(s):
            """Wo das Bild auf dem Bogen liegt: (u, v, Lage) und seine Masse."""
            ort = g.platz.get(id(s))
            if ort is None or ort[0]() is not s:
                ort = g.einordnen(s, None, True)
            self.bilder.append(s)              # festhalten: der Bogen merkt es sich nur, solange es lebt
            return (float(ort[1]), float(ort[2]), float(ort[3])), (float(ort[4]), float(ort[5]))

        self.bilder = []
        wand = r._wandschatten if dunkel is None else r.dunkel(r._wandschatten, dunkel)
        for (tx, ty, name, info) in fest:
            if (tx, ty) in brennt:
                continue
            st = info[0]
            x, y = float(tx * T), float(ty * T)
            if st is None:
                ort, (b, h) = bild(wand)
                unten.extend((x, y, b, h, SCHATTEN, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0) + ort + (0.0,))
                s = r.bilder.bild(name)
                ort, (b, h) = bild(s if dunkel is None else r.dunkel(s, dunkel))
                d.extend((x, y, b, h, FLACH, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0) + ort + (0.0,))
                continue
            (st, voll_k, offen_n, offen_s, offen_w, offen_o, grund, rx, ry, rb, rh, hoehe, ist_rund, zu, innen) = info
            if not innen and st["form"] != "offen":
                ort, (b, h) = bild(wand if voll_k else r._kleinschatten(st, dunkel))
                unten.extend((x, y, b, h, SCHATTEN, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0) + ort + (0.0,))
            k = auge / max(1.0, auge - hoehe)
            kasten = (x + rx, y + ry, float(rb), float(rh))
            n = st["fugen"]
            if st["form"] != "offen" and ist_rund:
                # So viele Kreise, wie es am Rand des weitesten Bildes braucht.
                viele = min(64, int((k - 1.0) * K.GAME_W * 2.2) + 4)
                for i in range(viele):
                    d.extend(kasten + (KREIS, 0.0, hoehe, i) + tuple(grund) + (0.0, 0.0, 0.0, n))
            elif st["form"] != "offen" and not zu:
                for seite, offen in ((NORD, offen_n), (SUED, offen_s), (WEST, offen_w), (OST, offen_o)):
                    if not offen:
                        continue
                    f = licht[seite] * hell
                    leer = (0.0, 0.0, 0.0, 0.0)
                    d.extend(kasten + (SEITE, seite, hoehe, 0.0) + ton(grund, f) + leer)
                    # Querfugen: Steinlagen an der Mauer, Bretter an der Kiste.
                    for i in range(1, n + 1):
                        d.extend(kasten + (FUGE, seite, hoehe, i / (n + 1)) + ton(grund, f, 0.68) + leer)
                    d.extend(kasten + (SOHLE, seite, hoehe, 0.0) + ton(grund, f, 0.42) + leer)
            masse = max(1, int(math.ceil(rb * k - 1e-6))), max(1, int(math.ceil(rh * k - 1e-6)))
            ort, _masse = bild(r._oberseite(name, masse[0], masse[1], dunkel))
            d.extend(kasten + (OBEN, 0.0, hoehe, 0.0, 0.0, 0.0, 0.0) + ort + (0.0,))
            if st["form"] != "offen" and not ist_rund and not zu:
                for seite, offen, im_licht in ((NORD, offen_n, True), (WEST, offen_w, True),
                                               (SUED, offen_s, False), (OST, offen_o, False)):
                    if offen:
                        d.extend(kasten + (KANTE, seite, hoehe, 0.0) + ton(grund, (1.45 if im_licht else 0.38) * hell)
                                 + (0.0, 0.0, 0.0, 0.0))
        ctx, felder = g.ctx, ("in_kasten", "in_wie", "in_farbe", "in_bild")
        teile = []
        for zahlen in (unten, d):              # was unter den Figuren liegt, und was ueber ihnen
            if zahlen:
                vbo = ctx.buffer(zahlen)
                teile.append((ctx.vertex_array(self.prog, [(vbo, "4f 4f 3f 4f/i") + felder]), vbo,
                              len(zahlen) // _ZAHLEN))
            else:
                teile.append(None)
        return [fest, teile, nr, g.nr, brennt, self.bilder]

    def holen(self, r, e, listen, dunkel, auge: float) -> list:
        """Die Bloecke zu diesen Listen, neue werden gebaut. Faengt der Bogen
        dabei neu an (er war voll), stimmen die schon geholten nicht mehr: dann
        noch einmal von vorn."""
        for _ in range(3):
            raus = self._holen(r, e, listen, dunkel, auge)
            if self.gilt(raus):
                break
        return raus

    def gilt(self, bloecke) -> bool:
        """Liegen ihre Bilder noch, wo sie beim Bauen lagen?"""
        return all(b[2] == self.g.bogen_nr for b in bloecke)

    def _holen(self, r, e, listen, dunkel, auge: float) -> list:
        g = self.g
        glut = getattr(e, "glut", None)
        raus = []
        for fest in listen:
            if not fest:
                continue
            brennt = frozenset((tx, ty) for tx, ty, _n, _i in fest if (tx, ty) in glut) if glut else frozenset()
            schluessel = (id(fest), dunkel, auge)
            b = self.bloecke.get(schluessel)
            if b is None or b[0] is not fest or b[2] != g.bogen_nr or b[4] != brennt:
                if b is not None:
                    self._weg(b)
                b = self.bloecke[schluessel] = self._block(r, e, fest, dunkel, auge, brennt)
            b[3] = g.nr
            raus.append(b)
        if len(self.bloecke) > 400:
            for s in [s for s, b in self.bloecke.items() if b[3] < g.nr - 60]:
                self._weg(self.bloecke.pop(s))
        return raus

    # ---- Zeichnen --------------------------------------------------------------
    def _bereit(self, ziel, ecke, auge, dunkel) -> None:
        g = self.g
        if g.aktiv is not ziel:
            g.wechseln(ziel)
        g.spuelen()
        g.bogen.use(0)
        p = self.prog
        p["ziel"], p["ecke"], p["auge"] = ziel.get_size(), (ecke.x, ecke.y), auge
        p["hell"] = 1.0 if dunkel is None else dunkel / 255.0
        ziel.noch_leer = False

    def schatten(self, ziel, bloecke, ecke, auge, dunkel) -> None:
        """Die Schlagschatten am Boden, unter allem, was dort steht."""
        self._bereit(ziel, ecke, auge, dunkel)
        for b in bloecke:
            if b[1][0] is not None:
                b[1][0][0].render(self.g.mgl.TRIANGLE_STRIP, vertices=4, instances=b[1][0][2])

    def zeichnen(self, ziel, bloecke, ecke, auge, dunkel) -> None:
        """Seiten, Oberseiten und Kanten."""
        self._bereit(ziel, ecke, auge, dunkel)
        g = self.g
        g.tiefe_leeren()
        g.ctx.enable(g.mgl.DEPTH_TEST)
        g.ctx.depth_func = "<="
        for b in bloecke:
            if b[1][1] is not None:
                b[1][1][0].render(g.mgl.TRIANGLE_STRIP, vertices=4, instances=b[1][1][2])
        g.ctx.disable(g.mgl.DEPTH_TEST)


def maler(grafik) -> MauerMaler:
    if grafik.mauern is None:
        grafik.mauern = MauerMaler(grafik)
    return grafik.mauern


class Auftrag:
    """Die Mauern einer Ebene, bis die Figuren stehen (render.stehende_nachholen)."""

    def __init__(self, renderer, ziel, e, satz, listen, ecke, dunkel, auge: float) -> None:
        m = self.maler = maler(ziel.g)
        self.woher = (e, listen, dunkel, auge)
        self.was = (ziel, m.holen(renderer, e, listen, dunkel, auge), ecke, auge, dunkel)
        m.schatten(*self.was)
        # Was brennt, zeichnet der alte Weg darueber (Kachel, Bild, Zeile im Bild).
        brennt = [(tx, ty, name, ty * K.TILE - ecke.y, info) for b in self.was[1] if b[4]
                  for tx, ty, name, info in b[0] if (tx, ty) in b[4]]
        self.rest = (ziel, e, satz, brennt, ecke, dunkel, auge) if brennt else None

    def zeichnen(self, renderer) -> None:
        m = self.maler
        if not m.gilt(self.was[1]):
            # Zwischen Schatten und Mauern kamen die Figuren - und mit ihnen
            # vielleicht ein neuer Bogen.
            self.was = self.was[:1] + (m.holen(renderer, *self.woher),) + self.was[2:]
        m.zeichnen(*self.was)
        if self.rest is not None:
            renderer._stehende_zeichnen(*self.rest)
