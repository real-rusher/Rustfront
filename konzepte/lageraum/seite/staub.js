/* Staub: was ein Tritt von der Decke holt. Setzt ein Fuss schwer auf, loest sich im selben Augenblick Dreck aus einer Fuge: grobe Koerner fallen schnell und als Strich,
   feiner Staub sackt hinterher, breitet sich aus und leuchtet, wo er durch Fensterlicht oder unter eine Lampe geraet.
   Jedes Teilchen bekommt nur Startplatz, Startzeit und Anstoss. Wo es gerade ist, rechnet die Grafikkarte aus; darum kostet es fast nichts und laeuft bei jeder Bildrate gleich. */
"use strict";
/* Fugen in der Decke: [x, y, z, halbe Breite, Richtung (0 quer, 1 laengs, 2 Ring), wie oft]. Was ueber dem Bildrand liegt, beginnt knapp darueber: sonst kaeme der Staub sichtbar spaeter als der Tritt */
const FUGEN = [
  [-1.90, 4.90, 3.91, .30, 0, 3], [-.66, 4.90, 3.91, .34, 0, 1], [1.02, 4.90, 3.91, .30, 0, 1], [1.98, 4.90, 3.91, .24, 0, 3], [-2.70, 4.74, 3.90, .22, 0, 3], [2.66, 4.74, 3.90, .22, 0, 3], [.12, 4.90, 3.91, .34, 0, 1],       // unter dem Traeger mit dem Namen
  [1.32, -.20, 4.9, .22, 0, 2], [1.75, .30, 4.9, .25, 0, 2], [-1.35, -.20, 4.9, .22, 0, 2], [-1.95, .35, 4.9, .25, 0, 1], [-2.2, 2.1, 4.96, .10, 0, 1], [2.35, 2.1, 4.85, .10, 0, 1],             // Spanten und Rohrschellen links und rechts vom Betrachter
  [-.15, 1.35, 4.53, .62, 2, 2], [.55, .25, 4.9, .28, 0, 2], [-.75, .10, 4.9, .28, 0, 2],                                                                                              // Rand der Lampe, ueber dem Globus
  [-2.29, 4.15, 2.7, .10, 0, 2], [-3.54, 3.72, 2.7, .10, 0, 2], [-3.60, .98, 2.8, .10, 1, 2], [-3.60, -.38, 2.8, .10, 1, 2], [2.59, 2.10, 2.8, .12, 0, 2], [3.50, 1.16, 2.8, .12, 0, 2], [-.74, -4.36, 2.8, .12, 0, 2], [.74, -4.36, 2.8, .12, 0, 2]];      // Rechner, Funk, Werkbank, Tuer: an den Raendern des Blicks
const SVS_ = `#version 300 es
precision highp float; layout(location=0) in vec4 a0; layout(location=1) in vec4 a1; layout(location=2) in vec4 a2;
uniform mat4 uVP; uniform vec3 uC,uRe,uOb,uSo,uGl; uniform float uT,uPx,uSeite,uHell; out vec2 q; out vec3 vP; out vec4 vF; out vec2 vA;
vec3 licht(vec3 P){ vec3 s=normalize(uC-P),D=vec3(.2476,-.9169,-.3118); float t=max(5.25-P.y,0.)/.9169; vec2 o=P.xz-D.xz*t; float g=max(dot(D,s),0.);
  vec3 L=uSo*smoothstep(1.38,1.58,o.y)*smoothstep(3.82,3.58,o.y)*(smoothstep(1.42,1.26,abs(o.x))+smoothstep(.96,.80,abs(abs(o.x)-2.48)))*(.30+.62*g*g*g);     // Sonne durch die drei Fenster, fast gegen das Licht gesehen
  vec3 S=P-vec3(-.95,-1.35,4.55); float r=dot(S,S); L+=vec3(1.,.76,.48)*smoothstep(.900,.950,dot(S,vec3(.217,.684,-.696))/sqrt(r))*3.4/(r+.8);                       // Strahler auf den Globus
  S=P-vec3(-.15,1.35,4.45); r=dot(S,S); L+=vec3(1.,.74,.44)*smoothstep(.30,.75,-S.z/sqrt(r))*.85/(r+.7);                                                           // Haengelampe
  for(float x=-1.5;x<2.;x+=1.){ S=P-vec3(x,4.34,4.02); r=dot(S,S); L+=vec3(1.,.74,.45)*smoothstep(-.1,.6,dot(S,vec3(0.,.67,.74))/sqrt(r))*.060/(r+.05); }            // die vier Lampen am Schriftzug
  return L+vec3(.400,.345,.290); }
void main(){ int e=gl_VertexID%6; vec2 c=vec2(e==1||e==3||e==4?1.:-1.,e==2||e==4||e==5?1.:-1.); gl_Position=vec4(2.,2.,2.,1.); q=c; vP=vec3(0.); vF=vec4(0.); vA=vec2(0.);
  float art=a2.y,sd=a2.w,t=uT-a0.w,l=t/a1.w; vec3 P,v; float a,br,ho; vec3 rx,ry;
  if(art>2.5){ t=uT; P=a0.xyz+vec3(sin(t*.11+sd*50.),cos(t*.09+sd*31.),0.)*.22; P.z-=(fract(t*.006*(1.+sd)+sd*7.)-.5)*a1.z; float k=fract(t*.006*(1.+sd)+sd*7.); a=smoothstep(0.,.15,k)*smoothstep(1.,.85,k)*(.55+.45*sin(t*(.5+sd)+sd*90.)); v=vec3(0.); }       // schwebt immer, sichtbar nur im Fensterlicht
  else { if(t<=0.||l>=1.) return; bool k=art<.5||art>1.5; float vt=art<.5?3.6+2.6*sd:art>1.5?3.8:.24+.30*sd,T=k?vt/9.81:.66; vec3 W=vec3(0.,0.,-vt); float d=exp(-t/T); P=a0.xyz+W*t+(a1.xyz-W)*T*(1.-d); v=W+(a1.xyz-W)*d; P.xy+=(k?.010:.060)*t*vec2(sin(t*2.1+sd*40.),cos(t*1.7+sd*57.)); if(P.z<.02) return; a=k?smoothstep(0.,.04,t)*(1.-smoothstep(.8,1.,l)):smoothstep(0.,.05,t)*pow(1.-l,1.4); }
  if(uSeite*(P.y-uGl.y)<0.) return; vec4 m=uVP*vec4(P,1.); if(m.w<.25) return; float min_=.62*m.w/uPx;
  if(art>.5&&art<1.5){ float r=a2.x*(1.+2.6*sqrt(t)+1.1*t); br=r; ho=r*(1.+clamp(-v.z*.85,0.,1.7)); rx=uRe; ry=uOb; a*=a2.z*pow(a2.x/r,1.05); }                                              // Wolke: waechst und wird dabei duenner
  else { float s=art>1.5?a2.x*(.35+.65*abs(sin(uT*(7.+6.*sd)+sd*20.))):a2.x; br=max(s,min_); ho=max(br,length(v)*.011+s); ry=art>2.5?uOb:normalize(v); rx=normalize(cross(ry,P-uC)); a*=a2.z*min(1.,s/min_); }      // Korn: so breit wie noetig, damit es nie flimmert, dafuer blasser
  vP=P+rx*c.x*br+ry*c.y*ho; gl_Position=uVP*vec4(vP,1.); vF=vec4(licht(P)*vec3(.84,.785,.71)*uHell,a); if(art>2.5) vF.rgb=max(vF.rgb-vec3(.337,.272,.207)*uHell,0.); vA=vec2(art,sd); }`;
const SFS_ = `#version 300 es
precision highp float; in vec2 q; in vec3 vP; in vec4 vF; in vec2 vA; uniform highp sampler2D tT; uniform sampler2D tN,tM; uniform vec4 uF; uniform vec3 uO; uniform mat3 uQ; uniform ivec2 uN; out vec4 aus;
void main(){ float d=dot(q,q),a; bool w=vA.x>.5&&vA.x<1.5; if(w){ if(d>1.) discard; vec2 o=vA.y*vec2(7.3,3.7); float n=texture(tN,q*.17+o).r*.62+texture(tN,q*.43+o.yx).r*.38; a=(1.-d)*smoothstep(.30,.78,n+.34*(1.-d)-.10); } else a=vA.x<.5?(1.-q.x*q.x)*(1.-q.y*q.y):max(0.,1.-d);
  vec3 p=transpose(uQ)*(vP-uO); if(p.z<-.1){ vec2 k=p.xy/-p.z,s=vec2((k.x-uF.x)/(uF.y-uF.x),(uF.w-k.y)/(uF.w-uF.z)); if(s==clamp(s,0.,1.)){ float D=texelFetch(tT,ivec2(s*vec2(uN-1)+.5),0).r+p.z; a*=max(w?smoothstep(-.02,.22,D):step(0.,D),texture(tM,s).g); } }      // was hinter etwas faellt, bleibt dahinter
  a*=vF.a; if(a<.0015) discard; aus=vec4(vF.rgb*a,a*(w?.92:.80)); }`;
class Staubregen {
  constructor(K) {
    const g = this.g = K.g; this.K = K; this.p = K.bau(SVS_, SFS_); this.N = 3000; this.fest = 72; this.nr = this.fest; this.D = new Float32Array(this.N * 12); this.bis = -1; this.letzt = []; this.dunst = this.dunstZ = 0; const z = Math.random;
    for (let i = 0; i < this.fest; i++) { const fe = [-2.45, 0, 2.45][i % 3], s = z() * 4.2, x = fe + (z() - .5) * 1.7; this.D.set([x + .2476 * s, 5.2 - .9169 * s, 2.65 - .3118 * s + (z() - .5) * 1.6, 0, 0, 0, .7, 1, .0011 + z() * .0016, 3, .9, z()], i * 12); }
    this.b = g.createBuffer(); this.v = g.createVertexArray(); g.bindVertexArray(this.v); g.bindBuffer(g.ARRAY_BUFFER, this.b); g.bufferData(g.ARRAY_BUFFER, this.D, g.DYNAMIC_DRAW); for (let i = 0; i < 3; i++) { g.enableVertexAttribArray(i); g.vertexAttribPointer(i, 4, g.FLOAT, false, 48, i * 16); g.vertexAttribDivisor(i, 1); } g.bindVertexArray(null);
    // Wolkiges Rauschen, kachelbar
    const n = 64, r = new Float32Array(n * n); for (let o = 4, w = .5; o <= 32; o *= 2, w *= .55) { const q = Array.from({ length: o * o }, z), h = (x, y) => q[(y % o) * o + x % o]; for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) { const a = x / n * o, b = y / n * o, i = Math.floor(a), j = Math.floor(b), u = weich(a - i), v = weich(b - j); r[y * n + x] += w * ((h(i, j) * (1 - u) + h(i + 1, j) * u) * (1 - v) + (h(i, j + 1) * (1 - u) + h(i + 1, j + 1) * u) * v); } } const mi = Math.min(...r), ma = Math.max(...r), B = new Uint8Array(n * n * 4); r.forEach((x, i) => B.fill(Math.round((x - mi) / (ma - mi) * 255), i * 4, i * 4 + 4)); this.rausch = K.textur(B, n, n); g.activeTexture(g.TEXTURE15); g.bindTexture(g.TEXTURE_2D, this.rausch); g.texParameteri(g.TEXTURE_2D, g.TEXTURE_MAG_FILTER, g.LINEAR);
  }
  /* Nach einem schweren Tritt haengt mehr in der Luft: die Lichtbahnen werden ein paar Sekunden lang kraeftiger */
  schritt(dt) { this.dunstZ *= Math.exp(-dt / 3.5); this.dunst += (this.dunstZ - this.dunst) * Math.min(1, dt * 2.5); }
  setz(t, x, y, z, vx, vy, vz, dauer, gr, art, a) { const i = this.nr; this.nr = this.nr + 1 >= this.N ? this.fest : this.nr + 1; this.D.set([x, y, z, t, vx, vy, vz, dauer, gr, art, a, Math.random()], i * 12); this.von = Math.min(this.von, i); this.zu = Math.max(this.zu, i); this.bis = Math.max(this.bis, t + dauer); }
  /* Eine Fuge laesst los: ein duenner Strahl, daneben ein Schleier, dahinter feiner Staub */
  fuge(F, k, t) {
    const [x0, y0, z0, br, ri] = F, z = Math.random, n_ = () => (z() + z() + z() - 1.5) * .8, ort = u => ri === 2 ? [x0 + Math.cos(u) * br, y0 + Math.sin(u) * br] : ri ? [x0, y0 + u * br] : [x0 + u * br, y0], faeden = ri === 2 ? 4 : br < .15 ? 1 : 2 + (z() < .4);
    for (let f = 0; f < faeden; f++) { const u = ri === 2 ? z() * TAU : (z() * 2 - 1) * .85, [x, y] = ort(u), s = (f ? .30 + .40 * z() : 1) * k, T = .38 + .46 * s * (.7 + .6 * z()), spaet = f * .05 * z();
      for (let i = 0, n = 210 * s; i < n; i++) { const g = z(); this.setz(t + spaet + T * Math.pow(z(), 1.9), x + n_() * .020, y + n_() * .020, z0 - z() * .03, n_() * .10, n_() * .10, -.1 - z() * .7, 1.5, .0012 + .0034 * g * g * g, 0, .72); }
      for (let i = 0, n = 38 * s; i < n; i++) this.setz(t + spaet + T * Math.pow(i / n, 1.35), x + n_() * .024, y + n_() * .024, z0 - .02, n_() * .09, n_() * .09, -1.7 - z() * 1.3, 2.6 + z() * z() * 4.0, .024 + z() * .018, 1, .95 * Math.min(1, .5 + s * .5) * (1 - .55 * i / n)); }
    // Im Augenblick des Aufsetzens pufft es aus der Fuge
    for (let i = 0, n = 12 * k; i < n; i++) { const [x, y] = ort(ri === 2 ? z() * TAU : z() * 2 - 1); this.setz(t, x, y, z0 + .01, n_() * .9, n_() * .7, -.2 - z() * .9, .9 + z() * .8, .036 + z() * .028, 1, .80); }
    for (let i = 0, n = 150 * k; i < n; i++) { const [x, y] = ort(ri === 2 ? z() * TAU : z() * 2 - 1), g = z(); this.setz(t + .34 * z() * z(), x + n_() * .02, y + n_() * .03, z0, n_() * .16, n_() * .16, -z() * .5, 1.5, .0011 + .0028 * g * g * g, 0, .64); }
    for (let i = 0, n = 14 * k; i < n; i++) { const [x, y] = ort(ri === 2 ? z() * TAU : z() * 2 - 1); this.setz(t + .14 * z(), x, y + n_() * .03, z0, n_() * .16, n_() * .16, -.9 - z() * 1.1, 3.0 + z() * 3.0, .040 + z() * .03, 1, .46); }
    for (let i = 0, n = 1 + 3 * k * z(); i < n; i++) { const [x, y] = ort(ri === 2 ? z() * TAU : z() * 2 - 1); this.setz(t + .05 * z(), x, y, z0, n_() * .30, n_() * .30, -z() * .3, 1.5, .0035 + .0045 * z(), 2, .85); }
  }
  /* q: der Tritt aus wucht.js. blick(Fuge) gibt null, wenn man sie gerade nicht sieht, sonst [Hoehe, in der es losgeht, Abstand] */
  tritt(q, blick, staerke = 1) {
    if (!q.k || staerke <= 0) return; this.von = this.N; this.zu = -1; const z = Math.random, S = []; FUGEN.forEach((f, i) => { const b = (q.tief ? !this.letzt.includes(i) : i === this.letzt[this.letzt.length - 1]) && blick(f); if (b) S.push([[f[0], f[1], Math.min(f[2], b[0]), ...f.slice(3)], i, klemm(b[1] / 5.5, .45, 1.1)]); });
    const nimm = () => { let s = S.reduce((a, [f]) => a + f[5], 0) * z(); for (const e of S) if ((s -= e[0][5]) <= 0) { S.splice(S.indexOf(e), 1); return e; } return S.pop(); };
    this.dunstZ = Math.min(1, this.dunstZ + (q.tief ? .55 : .05) * q.k * staerke); if (q.tief) { const a = nimm(), b = z() < .6 ? nimm() : null; if (a) { this.fuge(a[0], Math.min(1.5, .55 + q.k * .80) * staerke * a[2], q.t); this.letzt.push(a[1]); } if (b) this.fuge(b[0], .62 * q.k * staerke * b[2], q.t); while (this.letzt.length > 3) this.letzt.shift();
      // Der Traeger mit dem Namen schuettelt seinen Staub ab: nur ein Hauch, unter den Buchstaben
      if (blick([0, 4.9, 3.5, 0, 0, 0])) for (let i = 0; i < 16 * q.k * staerke; i++) this.setz(q.t, (z() * 2 - 1) * 3.0, 4.88, 3.92, (z() - .5) * .12, -z() * .10, -.25 - z() * .6, 2.6 + z() * 2.6, .045 + z() * .035, 1, .34); }
    else if (S.length && z() < .6) { const [F, , m] = S[0], n = (12 + 18 * q.k * z()) * m * staerke, u = F[4] === 2 ? 0 : (z() * 2 - 1) * F[3] * .7; for (let i = 0; i < n; i++) this.setz(q.t + .16 * z() * z(), F[0] + (F[4] === 0 ? u : F[4] === 2 ? F[3] : 0) + (z() - .5) * .03, F[1] + (F[4] === 1 ? u : 0) + (z() - .5) * .03, F[2], (z() - .5) * .1, (z() - .5) * .1, -z() * .4, 1.5, .0011 + .0026 * z() * z() * z(), 0, .60); }      // ein normaler Tritt: aus derselben Fuge rieselt noch etwas nach
    if (this.zu < this.von) return; const g = this.g; g.bindBuffer(g.ARRAY_BUFFER, this.b); g.bufferSubData(g.ARRAY_BUFFER, this.von * 48, this.D, this.von * 12, (this.zu - this.von + 1) * 12);
  }
  /* seite 1: hinter der Mitte des Globus, -1: davor. p: die Platte, vor der man steht; sonne: Farbe mal Staerke */
  malen(p, t, seite, sonne, globus) {
    if (!p || p.pano || !p.q) return; const lebt = t < this.bis, n = lebt ? this.N : this.fest; if (!lebt && seite < 0) return; const g = this.g, K = this.K, u = this.p.u; g.useProgram(this.p.p); g.uniformMatrix4fv(u.uVP, false, K.VP); g.uniform3f(u.uC, ...K.o); g.uniform3f(u.uRe, ...K.q[0]); g.uniform3f(u.uOb, ...K.q[1]); g.uniform3f(u.uSo, ...sonne); g.uniform3f(u.uGl, ...globus); g.uniform1f(u.uT, t); g.uniform1f(u.uPx, K.c.width / (K.f[1] - K.f[0])); g.uniform1f(u.uSeite, seite); g.uniform1f(u.uHell, K.hell);
    g.uniform4f(u.uF, ...p.f); g.uniform3f(u.uO, ...p.ort); g.uniformMatrix3fv(u.uQ, false, p.q.flat()); g.uniform2i(u.uN, p.t.w, p.t.h); K.tex(0, p.t.t, u.tT); K.tex(1, this.rausch, u.tN); K.tex(2, p.m || K.schwarz, u.tM); g.disable(g.DEPTH_TEST); g.enable(g.BLEND); g.blendFunc(g.ONE, g.ONE_MINUS_SRC_ALPHA); g.bindVertexArray(this.v); g.drawArraysInstanced(g.TRIANGLES, 0, 6, n); g.bindVertexArray(null);
  }
}
