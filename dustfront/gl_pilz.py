"""
DUSTFRONT - Der Atompilz auf der Grafikkarte
============================================

Derselbe Pilz wie in atompilz.py, nur rechnet ihn hier die Grafikkarte. In
Python kosten seine 1710 Ballen und 1300 Koerner je Bild rund 12 ms, und bei
drei Bomben zugleich fiel das Spiel auf 20 FPS (docs/GRAFIKKARTE.md).

Alles am Pilz folgt aus zwei Dingen: aus den Zufallszahlen, die jeder Ballen
beim Zuenden bekommt, und aus der Zeit. Die Zufallszahlen kommen einmal auf die
Grafikkarte, danach braucht sie je Bild nur noch die Zeit und den Ort: ein
Aufruf fuer alle Ballen, einer fuer die Koerner. Darum sieht jeder Pilz anders
aus, und es muss nichts vorausgerechnet werden (atompilz.vorausbauen).

**Die Ballen.** Welche Teilchen ein Ballen hat, malt weiter Python
(atompilz._gestalt), aber nur einmal: je Groesse, Gestalt und Zerfall ein
kleines Bild, in dem statt der Farbe steht, wie hell ein Teilchen im Ballen
liegt und wie es gewuerfelt hat. Die Farbe macht der Shader daraus, mit
denselben Tafeln und derselben Rechnung wie atompilz._ballen.

**Hinten und vorn** ordnet der Tiefenpuffer statt einer Sortierung.

Wer an der Rechnung in atompilz.py etwas aendert, aendert es auch hier. Der
Test "Atompilz: Grafikkarte und Prozessor" in tests/test_spiel.py vergleicht
beide.
"""

from __future__ import annotations

import math
import time
from array import array

import pygame

from . import atompilz as A
from . import config as K

_LAGEN = A.ZERFALL * 2                   # Zerfall 0..5, dasselbe noch einmal fuer den Staub
_MASSE = [r + 5 for r in A._GROESSEN]    # halbe Bildbreite je Groesse, wie in atompilz._ballen
_OBEN = [sum(2 * m for m in _MASSE[:i]) for i in range(len(_MASSE))]
_BREIT, _HOCH = 4 * 2 * _MASSE[-1], sum(2 * m for m in _MASSE)
_HELL_AB, _HELL_WEIT = -3.0, 6.0         # in diesem Bereich liegt `hell`
_PLAETZE = 32                            # so viele Pilze teilen sich den Tiefenpuffer


def _zahlen_setzen(prog, zahlen) -> None:
    """Der Treiber kuerzt das Feld auf das, was das Programm wirklich liest."""
    u = prog["P"]
    u.value = zahlen[:u.array_length]


def _tafel(farben) -> str:
    return ", ".join("vec3(%d.0, %d.0, %d.0)" % f for f in farben)


# ---- Was beide Programme der Ballen brauchen -----------------------------------
_RECHNUNG = """#version 330
const float PI = 3.14159265358979;
const vec3 LICHT = vec3(%f, %f, %f);
uniform vec2 ziel; uniform vec2 ort; uniform float P[24];
#define T P[0]
#define M P[1]
#define HOCH P[2]
#define RING P[3]
#define DICK P[4]
#define GLUT_ P[5]
#define ZERFALL P[6]
#define DRIFT P[7]
#define QUILLT P[8]
#define GEWAELZT P[9]
#define STEIGT P[10]
#define SCHATTEN P[11]
#define ZIEHT P[12]
#define HALS P[13]
#define DA P[14]
#define ROLLT P[15]
#define LEGT P[16]
#define HOEHE P[17]
#define WALZE P[18]
#define GEROLLT P[19]
#define WAECHST P[20]
#define STIEL P[21]
#define KRAGEN P[22]
#define FLACH P[23]
in vec4 in_a; in vec4 in_b; in float in_art;

// Der Fuss (atompilz.ballen_liste, letzte Schleife).
struct Fuss { bool da; float weit; float tiefe; float z; float licht; float hitze; float gross; float weg; vec2 richtung; };
Fuss fuss() {
    float phi = in_a.x, weit_ = in_a.y, rad = in_a.z, lage = in_a.w, los = in_b.y, tempo = in_b.z;
    Fuss f;
    f.weg = clamp(LEGT * 1.7 - los * 0.7, 0.0, 1.0);
    f.da = LEGT < 1.0 && T > 0.05 && f.weg < 1.0;
    float w = phi + 0.03 * sin(T + los * 6.0);
    float cp = cos(w), sp = sin(w), sinkt = 1.0 - 0.75 * f.weg, oben;
    vec3 n;
    if (weit_ > 0.70) {
        float th = lage * 2.0 * PI - GEROLLT * tempo, c = cos(th), s = sin(th);
        f.weit = (0.80 + 0.12 * tempo) * ROLLT + WALZE * c;
        f.z = 3.0 * M + WALZE * 0.80 * (1.0 + s) * sinkt;
        n = vec3(cp * c, sp * c, s);
        oben = 0.5 + 0.5 * s;
    } else {
        f.weit = (0.06 + 1.16 * weit_) * ROLLT * (0.6 + 0.4 * tempo);
        float huegel = 0.5 + 0.5 * sin(phi * 5.0 + weit_ * 9.0 + 0.35 * T);
        oben = lage * (0.45 + 0.55 * huegel);
        f.z = (2.0 * M + HOEHE * oben) * sinkt;
        n = vec3(cp * 0.4, sp * 0.4, 0.35 + 0.65 * oben);
    }
    float hell = n.x * LICHT.x + n.y * LICHT.y * 1.2 + n.z * LICHT.z;
    float naehe = max(0.0, 1.0 - f.weit / (170.0 * M));
    f.licht = 1.35 + hell * 2.5 + 1.55 * oben - SCHATTEN * 0.5 * max(0.0, 1.0 - weit_ * 1.3);
    f.hitze = GLUT_ * naehe * 0.9 + 0.3;
    f.gross = rad * (0.45 + 0.55 * WAECHST) * (0.80 + 0.22 * weit_) * (1.0 + 0.2 * f.weg);
    f.tiefe = f.weit * sp * 0.92;
    f.richtung = vec2(cp, sp);
    return f;
}
""" % A._LICHT

_BALLEN_VS = _RECHNUNG + """
uniform float halb[%d]; uniform float oben_[%d]; uniform vec2 platz;
out vec2 uv; flat out vec4 wie;
int stufe_(float r) {                       // bisect_left(_GRENZEN, r)
    int g = 0;
    for (int i = 0; i < %d; i++) if (halb[i] - 5.0 + 1.5 < r) g++;
    return g;
}
void main() {
    vec2 e = vec2(gl_VertexID & 1, gl_VertexID >> 1);
    gl_Position = vec4(2.0, 2.0, 2.0, 1.0);          // weg, bis das Gegenteil feststeht
    uv = vec2(0.0); wie = vec4(0.0);
    float tiefe, z, licht, heiss, gross, variante, zf = 0.0, x = 0.0;
    bool staub = false;
    if (in_art < 2.5) {
        // Jeder Ballen zerfaellt zu seiner Zeit.
        float los = in_art < 0.5 ? in_b.w : in_art < 1.5 ? in_b.x : in_b.z;
        if (ZERFALL > 0.0) {
            zf = trunc((ZERFALL * 1.7 - los * 0.7) * %d.0);
            if (zf >= %d.0) return;
            zf = max(zf, 0.0);
        }
    }
    if (in_art < 0.5) {                               // die Kappe
        float cp = in_a.x, sp = in_a.y, th = in_a.z + GEWAELZT * in_b.y, c = cos(th), s = sin(th);
        float weit = RING + DICK * in_a.w * c;
        z = max(6.0, HOCH + DICK * in_a.w * s * 0.82);
        licht = 3.35 + dot(vec3(cp * c, sp * c, s), LICHT) * 3.45;
        float innen = (s < 0.0 ? -s * 0.9 : 0.0) + (c < 0.0 ? -c * 0.8 : 0.0);
        heiss = GLUT_ * (0.42 + 0.6 * innen) + STEIGT * 5.0;
        gross = in_b.x * QUILLT; variante = in_b.z;
        tiefe = weit * sp * FLACH; x = DRIFT + weit * cp;
    } else if (in_art < 1.5) {                        // die Kuppel
        float cp = cos(in_a.x + T * 0.05), sp = sin(in_a.x + T * 0.05), weit_ = in_a.y, q = in_b.y;
        float weit = weit_ * (RING + DICK * 0.55) * 0.93, steil = sqrt(max(0.0, 1.0 - weit_ * weit_));
        z = HOCH + DICK * (0.24 + 0.74 * steil) + 5.0 * sin(T * 0.9 + q * 6.0) * M;
        licht = 3.1 + dot(vec3(cp * weit_, sp * weit_, steil), LICHT) * 3.2 + 0.8 * q;
        heiss = GLUT_ * 0.5 + STEIGT * 5.0;
        gross = in_a.z * QUILLT; variante = in_a.w;
        tiefe = weit * sp * FLACH; x = DRIFT + weit * cp;
    } else if (in_art < 2.5) {                        // der Stiel
        if (DA <= 0.0) return;
        float tempo = in_b.x, h = fract(in_a.y + ZIEHT * tempo), kopf = max(0.0, h - 0.34) / 0.66;
        z = h * HALS * DA;
        float weit = (STIEL * (0.94 + 0.12 * h) + KRAGEN * kopf * kopf) * M * in_a.z * (0.6 + 0.4 * DA);
        float w = in_a.x + T * 0.55 * tempo + h * 2.4, cp = cos(w), sp = sin(w);
        licht = 3.7 + (cp * LICHT.x * 1.35 + sp * LICHT.y * 1.1 + 0.16) * 3.6 - SCHATTEN * pow(kopf, 0.7);
        heiss = GLUT_ * (0.55 + 0.55 * h) + STEIGT * 5.0;
        gross = in_a.w * (0.95 + 0.25 * kopf); variante = in_b.y;
        tiefe = weit * sp * FLACH; x = DRIFT * h * h + weit * cp;
    } else {                                          // der Staub am Fuss
        Fuss f = fuss();
        if (!f.da) return;
        staub = true;
        z = f.z; licht = f.licht; heiss = f.hitze - 0.5; gross = f.gross; variante = in_b.x;
        tiefe = f.tiefe; x = f.weit * f.richtung.x; zf = trunc(f.weg * %d.0);
    }
    int gr = stufe_(gross);
    float m = halb[gr];
    vec2 p = floor(vec2(ort.x + x - m, ort.y + tiefe - z - m)) + e * 2.0 * m;
    uv = vec2(variante * 2.0 * m, oben_[gr]) + e * 2.0 * m;
    wie = vec4(clamp(trunc(licht + 0.5), 0.0, %d.0), clamp(trunc(heiss + 0.5), 0.0, %d.0),
               zf + (staub ? %d.0 : 0.0), staub ? 1.0 : 0.0);
    // Wer weiter vorn liegt, deckt zu; bei Gleichstand der spaetere.
    float vorn = clamp((tiefe + z * 0.32) / (4000.0 * M), -1.0, 1.0);
    gl_Position = vec4(p / ziel * 2.0 - 1.0, platz.x - vorn * platz.y, 1.0);
}
""" % (len(_MASSE), len(_MASSE), len(_MASSE) - 1, A.ZERFALL, A.ZERFALL, A.ZERFALL,
       A.LICHTSTUFEN - 1, A.HITZESTUFEN - 1, A.ZERFALL)

_BALLEN_FS = """#version 330
const vec3 RAUCH[%d] = vec3[](%s);
const vec3 STAUB[%d] = vec3[](%s);
const vec3 GLUT[%d] = vec3[](%s);
uniform sampler2DArray gestalt;
in vec2 uv; flat in vec4 wie; out vec4 aus;
void main() {
    vec4 t = texelFetch(gestalt, ivec3(ivec2(floor(uv)), int(wie.z + 0.5)), 0);
    if (t.a < 0.5) discard;
    float hell = (t.r * 255.0 * 256.0 + t.g * 255.0) / 65535.0 * %f + (%f), z = t.b;
    int s = clamp(int(wie.x + hell * 5.2 - 0.6), 0, %d);
    vec3 f = wie.w > 0.5 ? STAUB[s] : RAUCH[s];
    if (wie.y > 0.5) {
        float h = wie.y + (0.35 - hell) * 2.2 + (z - 0.5) * 1.4 - 1.0;
        if (h > 0.0) f = floor(f + (GLUT[min(%d, int(h))] - f) * min(1.0, 0.34 + 0.16 * h));
    }
    aus = vec4(f / 255.0, 1.0);
}
""" % (len(A._RAUCH), _tafel(A._RAUCH), len(A._FUSS), _tafel(A._FUSS), len(A._GLUT), _tafel(A._GLUT),
       _HELL_WEIT, _HELL_AB, A.LICHTSTUFEN - 1, A.HITZESTUFEN - 1)

# ---- Der Schatten des Staubs (atompilz._tupfer_liste, _tupfer) --------------------
_TUPFER_VS = _RECHNUNG + """
uniform float teiler; uniform vec2 ecke;
out vec2 von_mitte; flat out vec2 wie;
void main() {
    vec2 e = vec2(gl_VertexID & 1, gl_VertexID >> 1);
    gl_Position = vec4(2.0, 2.0, 2.0, 1.0);
    von_mitte = vec2(0.0); wie = vec2(1.0);
    if (in_art < 2.5) return;
    Fuss f = fuss();
    if (!f.da) return;
    vec2 q = vec2(ort.x + f.weit * f.richtung.x + f.z * 0.35 + 3.0,
                  ort.y + f.tiefe + f.z * 0.16 + f.gross * 0.42) / teiler;
    float r = max(1.0, trunc(f.gross * (1.0 - 0.85 * f.weg) / teiler * 1.12 + 0.5));
    vec2 p = floor(q - r - 0.5) + e * (2.0 * r + 1.0);
    von_mitte = e * (2.0 * r + 1.0) - r - 0.5;
    wie = vec2(r, trunc((1.0 - f.weg) * 3.99));
    gl_Position = vec4(p / ziel * 2.0 - 1.0, 0.0, 1.0);
}
"""

_TUPFER_FS = """#version 330
in vec2 von_mitte; flat in vec2 wie; out vec4 aus;
void main() {
    float d = length(von_mitte * vec2(1.0, 1.25)) / (wie.x + 0.5);
    if (d >= 1.0) discard;
    float a = floor((28.0 + 34.0 * wie.y) * (1.0 - d * d)) / 255.0;
    aus = vec4(vec3(16.0, 11.0, 9.0) / 255.0 * a, a);
}
"""

# ---- Koerner, Asche, Glutnester (atompilz._koerner_malen, _boden_malen) -----------------
_KORN_VS = """#version 330
const vec3 GLUT[%d] = vec3[](%s);
const vec3 RAUCH[%d] = vec3[](%s);
uniform vec2 ziel; uniform vec2 ort; uniform float t; uniform vec4 kappe; uniform vec3 asche;
in vec4 in_a; in vec4 in_b; in vec4 in_c; in float in_art;
flat out vec3 farbe;
void main() {
    vec2 e = vec2(gl_VertexID & 1, gl_VertexID >> 1), p;
    gl_Position = vec4(2.0, 2.0, 2.0, 1.0);
    farbe = vec3(0.0);
    float k;
    if (in_art < 0.5) {                            // aus dem Boden gerissen, im Bogen
        float a = t - in_a.w;
        if (t >= 5.0 || a <= 0.0) return;
        float z = in_a.z * a - 150.0 * a * a;
        if (z <= 0.0) {                             // gelandet: noch einen Augenblick glimmen
            float land = in_a.z / 150.0;
            if (a - land > 0.8) return;
            a = land; z = 0.0;
        }
        float weg = (1.0 - exp(-0.55 * a)) / 0.55;
        p = ort + in_a.xy * weg - vec2(0.0, z);
        k = in_b.x;
        if (p.x < 0.0 || p.y < 0.0) return;
        if (in_b.y > 0.5) {
            if (in_b.z < 0.5) {                     // der Schweif
                farbe = GLUT[max(0, 4 - int(a * 2.0))];
                p += vec2(-in_a.x * 0.02, -in_a.y * 0.02 + (in_a.z - 300.0 * a) * 0.022);
            } else farbe = GLUT[max(0, 7 - int(a * 2.4))];
        } else farbe = in_c.rgb;
    } else if (in_art < 1.5) {                     // Asche, die aus der Kappe rieselt
        float hoch = kappe.x, weite = kappe.y, drift = kappe.z, hitze = kappe.w;
        float ab = asche.x, ende = asche.y, a = t - ab - in_a.w * 2.0;
        if (t <= ab || ende <= 0.0 || in_a.w > ende || a <= 0.0) return;
        float strecke = hoch + 10.0, z = strecke - mod(a * in_a.z * 1.5 + in_b.x * 40.0, strecke);
        p = ort + vec2(drift * (z / strecke) + in_a.x * weite + sin(t * 1.3 + in_b.x) * 5.0,
                       in_a.y * weite * asche.z - z);
        k = in_b.y;
        farbe = in_b.z > 0.5 && hitze > 0.0 ? GLUT[2 + int(3.0 * hitze)] : RAUCH[2 + int(in_b.x) %% 4];
    } else {                                       // Glutnester am Boden
        if (t > in_a.z) return;
        float heiss = 5.6 * (1.0 - t / in_a.z) + 0.9 * sin(t * 5.0 + in_a.w);
        int i = int(heiss - abs(in_b.x) * 0.35);
        if (i < 0) return;
        farbe = GLUT[min(i, 6)];
        p = ort + in_a.xy + in_b.xy;
        k = in_b.z;
    }
    p = floor(p) + e * k;
    gl_Position = vec4(p / ziel * 2.0 - 1.0, 0.0, 1.0);
}
""" % (len(A._GLUT), _tafel(A._GLUT), len(A._RAUCH), _tafel(A._RAUCH))

_KORN_FS = """#version 330
flat in vec3 farbe; out vec4 aus;
void main() { aus = vec4(farbe / 255.0, 1.0); }
"""


class PilzMaler:
    """Die Programme und die Bilder der Ballen, einmal je Grafikkarte
    (gl_flaeche.Grafik.pilze)."""

    def __init__(self, grafik) -> None:
        self.g = grafik
        ctx = grafik.ctx
        self.ballen = ctx.program(vertex_shader=_BALLEN_VS, fragment_shader=_BALLEN_FS)
        self.tupfer = ctx.program(vertex_shader=_TUPFER_VS, fragment_shader=_TUPFER_FS)
        self.korn = ctx.program(vertex_shader=_KORN_VS, fragment_shader=_KORN_FS)
        self.ballen["halb"] = [float(m) for m in _MASSE]
        self.ballen["oben_"] = [float(y) for y in _OBEN]
        self.ballen["gestalt"] = 2
        self.tupfer["teiler"] = float(A.SCHATTEN_TEILER)
        self.gestalt = ctx.texture_array((_BREIT, _HOCH, _LAGEN), 4)
        self.gestalt.filter = (grafik.mgl.NEAREST, grafik.mgl.NEAREST)
        self.offen = [(lage, gr, v) for lage in range(_LAGEN) for gr in range(len(_MASSE)) for v in range(4)]
        self.offen.reverse()
        self.pilze: dict = {}            # id -> [Pilz, VBOs und VAOs, zuletzt gezeichnet, Anzahlen]
        self.tiefe_nr = 0                # der wievielte Pilz auf dieser Leinwand
        self.bild_nr = -1

    def freigeben(self) -> None:
        for e in self.pilze.values():
            for ding in e[1]:
                ding.release()
        self.pilze.clear()
        for ding in (self.ballen, self.tupfer, self.korn, self.gestalt):
            ding.release()

    # ---- Die Bilder der Ballen ------------------------------------------------
    def vorbauen(self, sekunden: float = 0.004) -> bool:
        """Malt die Gestalten auf Vorrat, hoechstens `sekunden` lang (in der
        Rueckzaehlung, je Bild einmal). True: fertig."""
        ab = time.perf_counter()
        while self.offen:
            self._gestalt(*self.offen.pop())
            if time.perf_counter() - ab > sekunden:
                return not self.offen
        return True

    def _gestalt(self, lage: int, gr: int, variante: int) -> None:
        """Ein Ballen, wie atompilz._ballen ihn malt - nur steht statt der Farbe
        da, wie hell das Teilchen liegt (rot und gruen) und sein Wurf (blau)."""
        radius, m = A._GROESSEN[gr], _MASSE[gr]
        staub, weg = lage >= A.ZERFALL, (lage % A.ZERFALL) / float(A.ZERFALL)
        s = pygame.Surface((2 * m, 2 * m), pygame.SRCALPHA)
        fuell = s.fill
        for x, y, k, hell, z in A._gestalt(radius, variante):
            if staub:
                if 0.86 * math.hypot(x, y) / radius + 0.22 * z > 1.08 - 0.94 * weg:
                    continue
                hell = hell * 1.15 - 0.34 * max(0.0, (y + 0.35 * x) / radius) ** 1.5
            elif z < weg:
                continue
            q = int((hell - _HELL_AB) / _HELL_WEIT * 65535.0 + 0.5)
            fuell((q >> 8, q & 255, int(z * 255.0 + 0.5), 255), (int(m + x - k / 2.0), int(m + y - k / 2.0), k, k))
        self.gestalt.write(pygame.image.tobytes(s, "RGBA"), viewport=(variante * 2 * m, _OBEN[gr], lage, 2 * m, 2 * m, 1))

    # ---- Ein Pilz ------------------------------------------------------------------
    def _anlegen(self, p) -> list:
        """Seine Zufallszahlen auf die Grafikkarte."""
        self.vorbauen(60.0)
        ctx = self.g.ctx
        d = array("f")
        for cp, sp, theta, tief, rad, tempo, variante, los in p.kappe:
            d.extend((cp, sp, theta, tief, rad, tempo, variante, los, 0.0))
        for phi, weit, rad, variante, los, q in p.kuppel:
            d.extend((phi, weit, rad, variante, los, q, 0.0, 0.0, 1.0))
        for phi, h0, aussen, rad, tempo, variante, los in p.stiel:
            d.extend((phi, h0, aussen, rad, tempo, variante, los, 0.0, 2.0))
        for phi, weit, rad, lage, variante, los, tempo in p.fuss:
            d.extend((phi, weit, rad, lage, variante, los, tempo, 0.0, 3.0))
        ballen = ctx.buffer(d)
        k = array("f")
        for vx, vy, vz, start, kante, glueht, ton in p.koerner:
            for teil in ((0.0, 1.0) if glueht else (1.0,)):
                k.extend((vx, vy, vz, start, kante, 1.0 if glueht else 0.0, teil, 0.0) + tuple(ton) + (0.0, 0.0))
        for qx, qy, faellt, lage, phase, kante, glueht in p.asche:
            k.extend((qx, qy, faellt, lage, phase, kante, 1.0 if glueht else 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0))
        koerner = ctx.buffer(k)
        n = array("f")
        for x, y, aus, phase, teile in p.nester:
            for dx, dy, kante in teile:
                n.extend((x, y, aus, phase, dx, dy, kante, 0.0, 0.0, 0.0, 0.0, 0.0, 2.0))
        nester = ctx.buffer(n)
        zwei, drei = "4f 4f 1f/i", "4f 4f 4f 1f/i"
        return [p, (ctx.vertex_array(self.ballen, [(ballen, zwei, "in_a", "in_b", "in_art")]),
                    ctx.vertex_array(self.tupfer, [(ballen, zwei, "in_a", "in_b", "in_art")]),
                    ctx.vertex_array(self.korn, [(koerner, drei, "in_a", "in_b", "in_c", "in_art")]),
                    ctx.vertex_array(self.korn, [(nester, drei, "in_a", "in_b", "in_c", "in_art")]),
                    ballen, koerner, nester), self.g.nr, (len(d) // 9, len(k) // 13, len(n) // 13)]

    def bereit(self, p) -> list:
        e = self.pilze.get(id(p))
        if e is None or e[0] is not p:
            for nummer in [i for i, q in self.pilze.items() if q[2] < self.g.nr - 600]:
                for ding in self.pilze.pop(nummer)[1]:
                    ding.release()
            e = self.pilze[id(p)] = self._anlegen(p)
        e[2] = self.g.nr
        return e

    def _zahlen(self, p, g) -> tuple:
        """Was fuer alle Ballen gleich ist (der Kopf von atompilz.ballen_liste)."""
        P = K.ATOMPILZ
        t, m, an, weich = p.alter, p.masse, A._an, A._weich
        return (t, m, g["hoch"], g["ring"], g["dick"], g["hitze"] * (A.HITZESTUFEN - 0.4), g["zerfall"], g["drift"],
                0.62 + 0.38 * an(t, 0.7), P["waelzt"] * an(t, 3.4) * 3.4, 1.0 - weich((t - 0.1) / 0.5),
                2.6 * weich((t - 1.0) / 1.5), P["zieht"] * an(t, 4.0) * 4.0,
                max(0.0, g["hoch"] - g["dick"] * 0.45), weich((t - 0.15) / 0.8),
                P["fuss"] * (0.3 * an(t, 0.18) + 0.7 * an(t, P["rollt"])) * m,
                max(0.0, (t - P["fuss_steht"]) / P["fuss_legt"]), P["fuss_hoehe"] * m * an(t, 0.8),
                P["fuss_walze"] * m * an(t, 0.9), P["fuss_dreht"] * an(t, 2.2) * 2.2, an(t, 0.9),
                P["stiel"], P["kragen"], P["flach"])

    def zeichnen(self, p, ziel, ex: float, ey: float) -> None:
        """Wie atompilz.Atompilz.zeichnen, in derselben Reihenfolge."""
        P = K.ATOMPILZ
        breite, hoehe = ziel.get_size()
        weit = P["fuss"] * 1.35 * p.masse
        if not (-weit < p.x - ex < breite + weit
                and -weit < p.y - ey < hoehe + weit + P["hoehe"] * 1.6 * p.masse):
            return
        grafik, mgl, ctx = self.g, self.g.mgl, self.g.ctx
        _p, (ballen, tupfer, koerner, nester, *_vbo), _nr, (n_ballen, n_koerner, n_nester) = self.bereit(p)
        g, t = p.mass(), p.alter
        ort = (p.x - ex, p.y - ey)
        zahlen = self._zahlen(p, g)
        if grafik.aktiv is not ziel:
            grafik.wechseln(ziel)
        # Glutnester, dann der Schatten der Kappe.
        grafik.spuelen()
        if t > 0.3:
            korn = self.korn
            korn["ziel"], korn["ort"], korn["t"] = (breite, hoehe), ort, t
            nester.render(mgl.TRIANGLE_STRIP, vertices=4, instances=n_nester)
        stark = A._weich((t - 1.2) / 1.6) * (1.0 - A._weich(g["zerfall"] * 1.4))
        if stark > 0.03:
            r = int((g["ring"] + g["dick"]) * 1.1)
            ziel.bild_in(A._schatten(), (int(ort[0] + g["drift"] + g["hoch"] * 0.22 - r),
                                         int(ort[1] + g["hoch"] * 0.10 - r * 0.72), 2 * r, int(2 * r * 0.72)),
                         int(255 * stark), weich=False)
        # Der Schatten des Staubs: klein gemalt, dann vergroessert.
        if zahlen[16] < 1.0 and t > 0.05:
            T = A.SCHATTEN_TEILER
            klein = grafik.vorrat("pilzschatten", (breite // T + 1, hoehe // T + 1), True)
            clip = ziel.clip
            klein.fill((0, 0, 0, 0))
            prog = self.tupfer
            prog["ziel"], prog["ort"] = klein.get_size(), ort
            _zahlen_setzen(prog, zahlen)
            tupfer.render(mgl.TRIANGLE_STRIP, vertices=4, instances=n_ballen)
            grafik.wechseln(ziel)
            ziel.set_clip(clip)
            grafik.schatten_auflegen(klein, (0, 0, klein.w * T, klein.h * T), P["fuss_dunkel"])
        # Die Ballen, alle auf einmal; der Tiefenpuffer ordnet sie.
        if self.bild_nr != grafik.nr or self.tiefe_nr >= _PLAETZE:
            # Der erste in diesem Bild: vorher haben ihn die Mauern benutzt.
            self.bild_nr, self.tiefe_nr = grafik.nr, 0
            grafik.tiefe_leeren()
        platz = 2.0 / _PLAETZE
        prog = self.ballen
        prog["ziel"], prog["ort"] = (breite, hoehe), ort
        _zahlen_setzen(prog, zahlen)
        prog["platz"] = (1.0 - (self.tiefe_nr + 0.5) * platz, 0.5 * platz)
        self.tiefe_nr += 1
        self.gestalt.use(2)
        ctx.enable(mgl.DEPTH_TEST)
        ctx.depth_func = "<="
        ballen.render(mgl.TRIANGLE_STRIP, vertices=4, instances=n_ballen)
        ctx.disable(mgl.DEPTH_TEST)
        # Koerner und Asche.
        korn = self.korn
        korn["ziel"], korn["ort"], korn["t"] = (breite, hoehe), ort, t
        korn["kappe"] = (g["hoch"], (g["ring"] + g["dick"]) * 1.12, g["drift"], g["hitze"])
        korn["asche"] = (P["steigt"] * 0.9, 1.0 - g["zerfall"], P["flach"])
        koerner.render(mgl.TRIANGLE_STRIP, vertices=4, instances=n_koerner)
        ziel.noch_leer = False
        self._schein(p, ziel, ort, g)

    def _schein(self, p, ziel, ort, g) -> None:
        """Das Licht (atompilz._schein_malen)."""
        P = K.ATOMPILZ
        t, m = p.alter, p.masse
        mitte = (ort[0] + g["drift"], ort[1] - g["hoch"] * 0.8)
        lichter = []
        hell = max(0.0, 1.0 - t / 0.9)
        if hell > 0.0:
            lichter.append(("weiss", (255, 246, 220), 1.4, mitte, (230 + 260 * A._an(t, 0.3)) * m, hell))
        warm = g["hitze"] ** 1.3
        if warm > 0.03:
            zuckt = 0.9 + 0.1 * math.sin(t * 17.0)
            lichter.append(("glut", (150, 66, 20), 1.7, mitte, (g["ring"] + g["dick"]) * 2.1, warm * zuckt))
            lichter.append(("boden", (120, 58, 22), 1.5, ort, P["fuss"] * 0.9 * m, warm * zuckt * 0.9))
        for name, farbe, hart, (x, y), radius, staerke in lichter:
            r = int(radius)
            ziel.bild_in(A._schein(name, farbe, hart), (int(x - r), int(y - r), 2 * r, 2 * r),
                         int(255 * max(0.0, min(1.0, staerke))), dazu=True)


def maler(grafik) -> PilzMaler:
    if grafik.pilze is None:
        grafik.pilze = PilzMaler(grafik)
    return grafik.pilze


def zeichnen(p, ziel, ex: float, ey: float) -> None:
    maler(ziel.g).zeichnen(p, ziel, ex, ey)


def vorbereiten(ziel, schlaege, radius: float) -> None:
    """In der Rueckzaehlung, je Bild einmal: erst die Gestalten der Ballen, dann
    der Boden, der bleibt, dann der Pilz jedes Schlags - so entsteht beim
    Zuenden nichts mehr neu (auch nicht, wenn mehrere zugleich kommen)."""
    m = maler(ziel.g)
    if not m.vorbauen() or not A._boden_weiter(int(radius), 0.004):
        return
    from . import atombombe
    if not atombombe.vorbauen():
        return
    for a in schlaege:
        schluessel = A._voraus_schluessel(a.pos, radius)
        if schluessel not in A._VORAUS:
            pilz = A.Atompilz(a.pos, 0, radius)
            A._VORAUS[schluessel] = dict(pilz=pilz)
            m.bereit(pilz)
            return
