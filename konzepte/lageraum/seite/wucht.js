/* Wucht: was im Raum passiert, wenn hundert Meter Stahl einen Schritt machen.
   Jeder Tritt ist ein Stoss. Er geht in Federn (der Rumpf sackt durch, kippt zum Standbein, schwingt nach), in ein kurzes Klirren und in alles, was lose ist:
   Ketten, Lampe, Fahnen, Geraete, Figuren auf dem Globus, Staub aus der Decke. Dazwischen wiegt der Gang selbst.
   Jedes Gestell geht anders. Der Regler Bildwackeln bestimmt die Staerke, bei 0 steht alles still. */
"use strict";
class Feder { constructor(f, d) { this.w = f * 6.28318; this.d = d; this.x = 0; this.v = 0; } schritt(h) { this.v += (-this.w * this.w * this.x - 2 * this.d * this.w * this.v) * h; this.x += this.v * h; } }
/* takt: Sekunden fuer einen ganzen Gang; tritte: [wann im Gang, Seite, Staerke]; wiege, wanken, nick, gier: wie weit der Rumpf mitgeht; rollen: Grundbeben bei Ketten */
const GANGART = [
  { takt: 2.90, tritte: [[0, 1, 1], [.5, -1, .94]], wucht: 1.00, wiege: 1.00, hub: 1.0, gier: 1.0, rollen: .05 },                                              // Koloss: langsam und schwer
  { takt: 2.05, tritte: [[0, 1, .9], [.5, -1, 1]], wucht: .66, wiege: .72, hub: 1.7, gier: .6, rollen: .03 },                                                  // Laeufer: federt
  { takt: 1.70, tritte: [[0, 1, 1], [.18, -1, .35], [.5, -1, .92], [.68, 1, .35]], wucht: .40, wiege: .34, hub: .5, gier: .3, rollen: .06 },                     // Krabbe: trippelt
  { takt: 2.70, tritte: [[0, 1, 1], [.22, -1, .72], [.5, -1, .95], [.72, 1, .72]], wucht: .74, wiege: .58, hub: .7, gier: .5, rollen: .06 },                     // Bulle: vier Beine, vier Schlaege
  { takt: 3.40, tritte: [], wucht: .55, wiege: .30, hub: .4, gier: .2, rollen: 1.0 }];                                                                         // Kettenburg: rollt, rumpelt, faellt in Loecher
const rausch1 = (t, s) => Math.sin(t * 1.0 + s * 12.9) * .5 + Math.sin(t * 1.73 + s * 78.2) * .33 + Math.sin(t * 2.91 + s * 37.7) * .24;

class Wucht {
  constructor() {
    this.hub = new Feder(3.1, .20); this.nick = new Feder(2.5, .22); this.roll = new Feder(1.75, .20); this.quer = new Feder(2.1, .24); this.klirr = 0; this.zuck = 0; this.t = 0; this.war = 0; this.letzter = 0; this.w = 0; this.neu = []; this.alt = 0; this.folge = [];
    this.pendel = [new Feder(.62, .035), new Feder(.74, .035), new Feder(.55, .05), new Feder(.50, .05), new Feder(.46, .030)];          // Kette rechts, Kette links, Fahnen, Lampe
    this.geraet = { start: [new Feder(2.0, .17), new Feder(1.25, .13), new Feder(1.5, .15)], karte: [new Feder(3.0, .22), new Feder(2.1, .20), new Feder(2.4, .2)], bank: [new Feder(3.0, .22), new Feder(2.1, .20), new Feder(2.4, .2)] };      // hoch, quer, Drehung
    this.kamera = [0, 0, 0, 0, 0]; this.welt = { x: 0, z: 0, roll: 0, nick: 0, gier: 0, vor: 0 }; this.staub = []; this.huepf = 9; this.schlaege = 0;
  }
  /* Ein Tritt: s ist die Seite (1 links, -1 rechts), k die Staerke */
  tritt(s, k, nach = false) {
    k *= .84 + Math.random() * .32; this.hub.v -= .98 * k; this.nick.v += .150 * k; this.roll.v += s * .096 * k; this.quer.v += s * .150 * k; this.klirr = Math.min(1.5, this.klirr + k); this.zuck = Math.min(1.3, this.zuck + k * (Math.random() < .22 ? 1.6 : .8)); this.huepf = 0; this.huepfK = k; this.schlaege++;
    this.pendel.forEach((p, i) => { p.v += (s * .20 + (Math.random() - .5) * .22) * k * (i === 4 ? .55 : 1); }); for (const n in this.geraet) { const [h, q, d] = this.geraet[n]; h.v += 92 * k; q.v += s * 40 * k; d.v += s * .030 * k; }
    if (!nach) { this.neu.push({ s, k }); if (k > .5) this.folge.push([.115 + Math.random() * .02, s, k * .42]); if (Math.random() < .35 + k * .6) this.riesel(k); }      // erst die Ferse, dann die Sohle
  }
  /* Ein Einschlag in der Naehe: kein Schritt, aber die Scheiben klirren */
  knall(k) { this.klirr = Math.min(1.5, this.klirr + .55 * k); this.nick.v += .030 * k; this.hub.v -= .12 * k; this.quer.v += (Math.random() - .5) * .10 * k; this.zuck = Math.min(1.3, this.zuck + .6 * k); this.pendel.forEach(p => { p.v += (Math.random() - .5) * .16 * k; }); if (k > .5) this.riesel(k); }
  /* Staub rieselt aus den Fugen der Decke */
  riesel(k) { const n = 1 + Math.round(Math.random() * 1.6 * k); for (let i = 0; i < n; i++) { const [x, y, z] = [[-2.9, 3.1, 4.25], [2.55, 2.7, 4.55], [-1.5, 4.5, 4.05], [1.7, 4.55, 4.05], [.55, 2.6, 5.05], [-.9, 2.2, 5.0], [3.2, 1.4, 4.0], [-3.3, 1.2, 3.85], [2.2, .4, 4.7]][Math.floor(Math.random() * 9)], m = 16 + Math.floor(Math.random() * 20 * k); for (let j = 0; j < m; j++) if (this.staub.length < 420) this.staub.push({ p: [x + (Math.random() - .5) * .30, y + (Math.random() - .5) * .10, z], v: [(Math.random() - .5) * .10, (Math.random() - .5) * .10, -.15 - Math.random() * .5], t: -Math.random() * .7, g: .5 + Math.random() * .9, a: .25 + Math.random() * .55 }); } }
  /* gang 0 bis 2 Pi, tempo 0 bis 1, art Gestell, staerke 0 bis 1 */
  schritt(dt, gang, tempo, art, staerke) {
    const A = GANGART[art] || GANGART[0], an = staerke > 0; this.t += dt; this.w += (staerke - this.w) * Math.min(1, dt * 8); const u = ((gang / 6.28318) % 1 + 1) % 1; this.neu.length = 0;
    // Tritte: genau dann, wenn auf dem Globus der Fuss aufsetzt
    if (tempo > .12) { for (const [p, s, k] of A.tritte) { const a = this.alt, da = a <= u ? p > a && p <= u : p > a || p <= u; if (da) this.tritt(s, k * A.wucht * Math.pow(tempo, 1.3)); } if (!A.tritte.length && (this.loch = (this.loch ?? 1) - dt * tempo) < 0) { this.loch = .7 + Math.random() * 2.2; this.tritt(Math.random() < .5 ? 1 : -1, A.wucht * (.5 + Math.random() * .8)); } } this.alt = u;
    for (const f of this.folge) if ((f[0] -= dt) <= 0) this.tritt(f[1], f[2], true); this.folge = this.folge.filter(f => f[0] > 0);
    // Losgehen: Maschinen laufen hoch, der Rumpf lehnt sich zurueck. Anhalten: er sackt nach vorn und federt aus.
    if (tempo > .05 && !this.war && tempo > this.letzter) { this.war = 1; this.nick.v -= .050; this.hub.v += .16; this.klirr = Math.max(this.klirr, .45); this.zuck = 1.1; this.neu.push({ an: 1 }); } else if (tempo < .30 && this.war && this.letzter > tempo) { this.war = 0; this.nick.v += .085 * A.wucht; this.hub.v -= .30 * A.wucht; this.neu.push({ aus: 1 }); } this.letzter = tempo;
    const n = Math.max(1, Math.ceil(dt * 240)), h = dt / n; for (let i = 0; i < n; i++) { this.hub.schritt(h); this.nick.schritt(h); this.roll.schritt(h); this.quer.schritt(h); for (const p of this.pendel) p.schritt(h); for (const k in this.geraet) for (const f of this.geraet[k]) f.schritt(h); }
    this.klirr *= Math.exp(-dt / .17); this.zuck *= Math.exp(-dt / .10); this.huepf += dt; const t = this.t, kl = this.klirr + A.rollen * tempo * .42, W = this.w, sg = Math.sin(gang), cg = Math.cos(gang), c2 = Math.cos(gang * 2), wg = A.wiege * tempo;
    // Gelaende: bei Ketten wiegt der ganze Rumpf ueber den Boden
    const bo = A.rollen * tempo, b1 = rausch1(t * 1.15, 1) * bo, b2 = rausch1(t * .93, 5) * bo;
    // Der Kopf des Betrachters haengt hinterher: er spuert den Stoss ganz, das Wiegen nur zum Teil
    this.kamera = [(this.quer.x + wg * .017 * sg + kl * .0030 * rausch1(t * 84, 2)) * W, (-this.hub.x * .92 - wg * A.hub * .0070 * c2 + kl * .0042 * rausch1(t * 97, 3)) * W, (this.nick.x * .62 + kl * .0017 * rausch1(t * 91, 4)) * W, (this.roll.x * .66 + wg * .0046 * sg + b1 * .0030 + kl * .0016 * rausch1(t * 79, 6)) * W, (wg * A.gier * .0030 * cg + kl * .0010 * rausch1(t * 88, 7)) * W];
    // Der Raum gegen die Welt draussen: viel groesser, darum kippt der Horizont im Fenster
    this.welt = { x: (-wg * 1.7 * sg + this.quer.x * 26) * W, z: (wg * A.hub * 1.25 * c2 + this.hub.x * 24 + b2 * .5) * W, roll: (wg * .0215 * sg + this.roll.x * 1.55 + b1 * .016 + kl * .0015 * rausch1(t * 83, 8)) * W, nick: (wg * .0070 * Math.sin(gang * 2 + .7) + this.nick.x * 1.45 + b2 * .010 + kl * .0014 * rausch1(t * 95, 9)) * W, gier: wg * A.gier * .0135 * cg * W, vor: wg * .9 * Math.sin(gang * 2 - .4) * W };
    for (const p of this.staub) { p.t += dt; if (p.t < 0) continue; p.v[2] -= dt * 4.6; p.v[2] *= Math.exp(-dt * .9); p.p[0] += (p.v[0] + Math.sin(t * 3 + p.g * 40) * .03) * dt; p.p[1] += p.v[1] * dt; p.p[2] += p.v[2] * dt; } if (this.staub.length) this.staub = this.staub.filter(p => p.t < 1.7 && p.p[2] > .05);
    if (!an && W < .01) { this.kamera = [0, 0, 0, 0, 0]; this.welt = { x: 0, z: 0, roll: 0, nick: 0, gier: 0, vor: 0 }; }
  }
  /* Wie hoch Figur Nummer i gerade huepft (in Globusradien) und wie schief sie dabei steht */
  sprung(i) { i = +i || 0; const q = Math.sin(i * 91.7) * .5 + .5, k = (this.huepfK || 0) * this.w, t = this.huepf - q * .035, T = .11 + q * .07; if (t < 0 || t > T * 1.75 || k < .05) return [0, 0]; const e = t < T ? t / T : (t - T) / (T * .75), a = t < T ? 1 : .30; return [Math.sin(e * Math.PI) * a * (.007 + .010 * q) * k, Math.sin(e * 6.28 + q * 9) * a * .11 * k * (q > .5 ? 1 : -1)]; }
  /* Geraet am Arm: Versatz in Punkten und Drehung */
  arm(n) { const g = this.geraet[n]; return g ? [g[1].x * this.w, g[0].x * this.w, g[2].x * this.w] : [0, 0, 0]; }
  licht() { return 1 - Math.min(.20, this.zuck * .085 * (.55 + .45 * Math.sign(Math.sin(this.t * 71)))) * this.w; }
}
/* Staub zeichnen: kleine helle Koerner, die im Fensterlicht aufleuchten */
const STAUB_VS = `#version 300 es
layout(location=0) in vec4 p; uniform mat4 uVP; uniform float uGr; out float a; void main(){ gl_Position=uVP*vec4(p.xyz,1.); float g=fract(p.w)*2.; gl_PointSize=clamp(uGr*g/gl_Position.w,1.,9.); a=floor(p.w)/100.*min(1.,uGr*g/gl_Position.w); }`;
const STAUB_FS = `#version 300 es
precision mediump float; in float a; uniform vec3 uF; out vec4 aus; void main(){ vec2 q=gl_PointCoord*2.-1.; float d=smoothstep(1.,.15,dot(q,q)); aus=vec4(uF*a*d,a*d*.35); }`;
class Staubregen {
  constructor(K) { const g = this.g = K.g; this.K = K; this.p = K.bau(STAUB_VS, STAUB_FS); this.b = g.createBuffer(); this.v = g.createVertexArray(); g.bindVertexArray(this.v); g.bindBuffer(g.ARRAY_BUFFER, this.b); g.enableVertexAttribArray(0); g.vertexAttribPointer(0, 4, g.FLOAT, false, 0, 0); g.bindVertexArray(null); }
  malen(l, farbe) { if (!l.length) return; const g = this.g, K = this.K, D = []; for (const q of l) if (q.t > 0) D.push(...q.p, Math.round(Math.min(1, q.t * 9) * Math.min(1, (1.7 - q.t) * 2) * q.a * 100) + Math.min(.98, q.g * .5)); if (!D.length) return; g.useProgram(this.p.p); g.uniformMatrix4fv(this.p.u.uVP, false, K.VP); g.uniform1f(this.p.u.uGr, .011 * K.c.width / (K.f[1] - K.f[0])); g.uniform3f(this.p.u.uF, ...farbe.map(x => x * K.hell)); g.bindBuffer(g.ARRAY_BUFFER, this.b); g.bufferData(g.ARRAY_BUFFER, new Float32Array(D), g.DYNAMIC_DRAW); g.disable(g.DEPTH_TEST); g.enable(g.BLEND); g.blendFunc(g.ONE, g.ONE_MINUS_SRC_ALPHA); g.bindVertexArray(this.v); g.drawArrays(g.POINTS, 0, D.length / 4); g.bindVertexArray(null); }
}
