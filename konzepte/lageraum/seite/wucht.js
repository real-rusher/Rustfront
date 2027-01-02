/* Wucht: was im Raum passiert, wenn hundert Meter Stahl einen Schritt machen.
   Es gibt nur eine Uhr: die Fuesse. Die Phase, mit der der kleine Mech auf dem Globus laeuft, sagt auch hier, wann ein Fuss aufsetzt.
   Alles andere folgt daraus: das Wiegen des Rumpfs, der Stoss, Ketten, Fahnen, Kabel, Lampe, Geraete, Figuren, Staub und Ton. Nichts hat einen eigenen Takt,
   nichts zittert schneller, als ein Bildschirm es zeigen kann, und das Licht bleibt ruhig. Bildwackeln bestimmt die Staerke, bei 0 steht alles still. */
"use strict";
const TAU = 6.283185307;
/* Antwort auf einen Schlag: beginnt bei 0, ist kurz danach am weitesten weg (genau 1) und kommt gedaempft zurueck. f in Hertz, d Daempfung */
class Stoss { constructor(f, d) { const w = f * TAU, q = w * Math.sqrt(1 - d * d), t = Math.atan2(q, d * w) / q; this.a = d * w; this.q = q; this.n = 1 / (Math.exp(-this.a * t) * Math.sin(q * t)); } x(t) { return t <= 0 || t > 3 ? 0 : Math.exp(-this.a * t) * Math.sin(this.q * t) * this.n; } }
/* Was haengt. Es folgt dem Rumpf (soll) und bekommt bei jedem Tritt einen Schubs; die Daempfung ist so gross, dass es nach zwei Schritten im Takt geht */
class Pendel { constructor(f, d) { this.w = f * TAU; this.d = d; this.x = 0; this.v = 0; } schritt(h, soll) { this.v += (-this.w * this.w * (this.x - soll) - 2 * this.d * this.w * this.v) * h; this.x += this.v * h; } }
/* takt: Sekunden fuer linken und rechten Fuss zusammen. Alle Gestelle setzen ihre Fuesse bei 0 und bei einem halben Gang auf (Krabbe drei, Bulle zwei auf einmal).
   wucht: Staerke des Tritts; wiege, hub, gier: wie weit der Rumpf mitgeht; f, d: wie er einen Stoss schluckt; rollt: Ketten, statt Tritten kommen Bodenwellen */
const GANGART = [
  { takt: 2.90, wucht: 1.00, wiege: 1.00, hub: 1.00, gier: 1.0, f: 2.3, d: .42 },                 // Koloss: langsam und schwer
  { takt: 2.05, wucht: .72, wiege: .74, hub: 1.45, gier: .6, f: 2.8, d: .40 },                    // Laeufer: federt
  { takt: 1.70, wucht: .46, wiege: .30, hub: .60, gier: .3, f: 3.5, d: .46 },                     // Krabbe: trippelt
  { takt: 2.70, wucht: .84, wiege: .52, hub: .80, gier: .5, f: 2.6, d: .44 },                     // Bulle: stampft
  { takt: 3.40, wucht: .66, wiege: .36, hub: .90, gier: .2, f: 1.9, d: .40, rollt: 1 }];          // Kettenburg: rollt ueber alles drueber
/* Ab und zu sinkt ein Fuss tiefer ein. Dann wackelt es mehr, klingt lauter, und von der Decke rieselt es */
const TIEFER = [0, 0, 1, 0, 0, 0, 1, 0, 1, 0, 0, 0, 0, 1, 0, 0, 1, 0, 0, 0, 1];
/* Wie fest der Rumpf gerade auf den Beinen lastet: 1 kurz nach dem Aufsetzen, dazwischen schwebt er (bis etwa -.6). gang in Bogenmass */
const last = gang => { const x = 2 * gang - .28; return (Math.cos(x) + .34 * Math.cos(2 * x) + .10 * Math.cos(3 * x)) / 1.44; };
/* Kippen zur Seite: schnell nach dem Aufsetzen, langsam zurueck. Plus, solange der linke Fuss traegt */
const kippen = g => (Math.sin(g) + .22 * Math.sin(3 * g) + .17 * Math.cos(g) - .17 * Math.cos(3 * g)) / 1.02;

class Wucht {
  constructor() {
    this.t = 0; this.w = 0; this.alt = 0; this.traege = 0; this.war = 0; this.nr = Math.floor(Math.random() * TIEFER.length); this.schlaege = []; this.neu = []; this.sack = GANGART.map(a => new Stoss(a.f, a.d)); this.fein = new Stoss(6.2, .24); this.huepfT = -9; this.huepfK = 0; this.ruck = 0;
    // l: Laenge in Metern, daraus folgt, wie schnell es schwingt. s: wie weit der Gang es mitnimmt, k: wie stark ein Tritt es wirft
    const h = (l, d, s, k) => ({ l, s, k, q: new Pendel(.4985 / Math.sqrt(l), d), v: new Pendel(.4985 / Math.sqrt(l), d + .06), z: new Pendel(1.148 / Math.sqrt(l), .16) }); this.haengt = { lampe: h(2.6, .22, .012, .030), kette_r: h(1.95, .19, .020, .085), kette_l: h(1.35, .19, .020, .100), fahne: h(1.0, .34, .040, .150), kabel: h(.46, .25, .045, .190) };
    this.kamera = [0, 0, 0, 0, 0]; this.welt = { x: 0, z: 0, roll: 0, nick: 0, gier: 0, vor: 0 }; this.armX = 0; this.armY = 0; this.armD = 0;
  }
  /* Ein Tritt: s ist die Seite (1 links, -1 rechts), k die Staerke, t die genaue Zeit */
  tritt(s, k, t = this.t, mehr = {}) { this.schlaege.push({ s, k, t }); this.huepfT = t; this.huepfK = k; for (const n in this.haengt) { const h = this.haengt[n]; h.q.v -= s * h.k * k; h.v.v += h.k * .62 * k; h.z.v -= s * h.k * 1.5 * k; } this.neu.push({ s, k, t, ...mehr }); }
  /* Ein Einschlag draussen. Im Gehen geht er im Stampfen unter: dort gibt nur der Schritt den Takt an */
  knall(k) { if (this.war || this.traege > .05) return; this.schlaege.push({ s: 0, k: .16 * k, t: this.t }); for (const n in this.haengt) { const h = this.haengt[n]; h.v.v += h.k * .14 * k; } }
  /* gang: laeuft immer weiter, bei jedem Vielfachen von Pi setzt ein Fuss auf; tempo 0 bis 1; art: Gestell; staerke 0 bis 1; noch: so viele Tritte kommen noch, bis er steht */
  schritt(dt, gang, tempo, art, staerke, noch = 9) {
    const A = GANGART[art] || GANGART[0], t0 = this.t, u = gang / Math.PI, v = this.alt; this.t += dt; this.w += (staerke - this.w) * Math.min(1, dt * 8); this.neu.length = 0;
    if (tempo > .05 && !this.war && noch > 0) { this.war = 1; this.neu.push({ an: 1 }); } if (this.probe) { this.tritt(this.probe, 1); this.probe = 0; }      // Probe: ein einzelner Tritt, wenn man am Regler Bildwackeln dreht
    if (tempo > .08 && u > v && u - v < 1 && Math.floor(u) > Math.floor(v)) {
      const n = Math.floor(u), t = this.t - dt * (u - n) / (u - v), z = Math.abs(Math.sin(++this.nr * 12.9898) * 43758.5453) % 1, tief = TIEFER[this.nr % TIEFER.length] && tempo > .55, k = A.wucht * Math.pow(tempo, 1.3) * (A.rollt ? (tief ? 1.15 : .22 + .42 * z) : tief ? 1.20 : .86 + .10 * z), takt = A.takt / 2;
      this.tritt(n % 2 ? -1 : 1, k, t, { tief: tief ? 1 : 0, takt, rollt: A.rollt }); if (noch === 0) { this.war = 0; this.neu.push({ aus: 1 }); } }
    this.alt = u; if (this.schlaege.length && this.t - this.schlaege[0].t > 2.4) this.schlaege.shift();
    // Der Gang selbst, am Ende jedes kleinen Rechenschritts ausgewertet: so bleibt alles im Takt, egal wie viele Bilder der Bildschirm schafft
    const g = tempo * tempo * (3 - 2 * tempo), wg = A.wiege * g, hu = A.hub * g, n = Math.max(1, Math.ceil(dt * 240)), h = dt / n, du = Math.abs(u - v) < 1 ? (u - v) * Math.PI : 0;
    for (let i = 1; i <= n; i++) { const p = gang - du * (1 - i / n), sq = -Math.sin(p) * wg, sv = last(p) * hu; for (const k in this.haengt) { const q = this.haengt[k]; q.q.schritt(h, sq * q.s); q.v.schritt(h, sv * q.s * .5); q.z.schritt(h, 0); } }
    const S = this.sack[art] || this.sack[0]; let P = 0, Q = 0, F = 0; for (const q of this.schlaege) { const a = S.x(this.t - q.t) * q.k; P += a; Q += a * q.s; F += this.fein.x(this.t - q.t) * q.k; }
    this.traege += (tempo - this.traege) * Math.min(1, dt * 1.2); const le = tempo - this.traege, W = this.w, sg = Math.sin(gang), la = last(gang) * hu, ki = kippen(gang) * wg, cg = Math.cos(gang) * wg * A.gier;      // le: beim Loslaufen lehnt er sich zurueck, beim Anhalten nach vorn
    // Der Betrachter steht auf dem Boden, der Kopf haengt hinterher: setzt der Fuss auf, wird er in die Knie gedrueckt und zur Seite geworfen
    this.kamera = [(-sg * wg * .011 - Q * .010) * W, (-la * .0062 - P * .027 + F * .0030) * W, (P * .0048 - F * .0006 - le * .010) * W, (ki * .0046 + Q * .0036) * W, cg * .0030 * W];
    // Der Rumpf gegen die Welt draussen (Meter und Bogenmass): er sackt auf das neue Standbein, kippt und dreht sich in der Huefte
    this.welt = { x: (-sg * wg * 1.5 - Q * .5) * W, z: (-la * 1.0 - P * .9) * W, roll: (ki * .0205 + Q * .0075) * W, nick: (P * .0088 + Math.sin(2 * gang + .6) * wg * .0035 - le * .020) * W, gier: cg * .0135 * W, vor: (wg * .8 * Math.sin(2 * gang - .4) - P * .4) * W };
    // Geraete am Arm, in Punkten bei 760 Hoehe: derselbe Stoss, naeher am Auge und darum etwas groesser
    this.armX = (-Math.sin(gang - .35) * wg * 3.0 - Q * 1.6) * W; this.armY = (-P * 8.0 - la * 1.9 + F * 1.1) * W; this.armD = (Math.sin(gang - .35) * wg * .0030 + Q * .0015) * W; this.ruck = P * W;
  }
  /* Wie hoch Figur Nummer i gerade huepft (in Globusradien) und wie schief sie dabei steht */
  sprung(i) { i = +i || 0; const q = Math.sin(i * 91.7) * .5 + .5, k = this.huepfK * this.w, t = this.t - this.huepfT - .012, T = .10 + q * .05; if (t < 0 || t > T * 1.75 || k < .05) return [0, 0]; const e = t < T ? t / T : (t - T) / (T * .75), a = t < T ? 1 : .28; return [Math.sin(e * Math.PI) * a * (.006 + .008 * q) * k, Math.sin(e * 6.28) * a * .10 * k * (q > .5 ? 1 : -1)]; }
  /* Geraet am Arm: Versatz in Punkten und Drehung. Die Tafel im Startraum haengt von oben, die anderen stehen auf einem Arm */
  arm(n) { return n === "start" ? [this.armX, this.armY, this.armD] : n === "karte" || n === "bank" ? [-this.armX * .5, this.armY * .8, this.armD * .5] : [0, 0, 0]; }
  /* Was haengt, fuer kern.js: [quer, laengs, zweite Schwingung, Geschwindigkeit quer, laengs, Zeit seit dem Tritt, seine Staerke] */
  haengen(n) { const q = this.haengt[n] || this.haengt.kabel, W = this.w; return [q.q.x * W, q.v.x * W, q.z.x * W, q.q.v * W, q.v.v * W, this.t - this.huepfT, this.huepfK * W]; }
}
