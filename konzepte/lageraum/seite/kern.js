/* Der Raum im Browser. Blender hat jeden Blick fotorealistisch gerechnet und zu jedem Bildpunkt gemessen, wie weit er weg ist.
   Hier werden diese Bilder zurueck auf die Formen des Raums geworfen: so kann sich der Kopf frei bewegen und zwischen den Plaetzen gehen. */
"use strict";
const V = {
  plus: (a, b) => a.map((x, i) => x + b[i]), minus: (a, b) => a.map((x, i) => x - b[i]), mal: (a, s) => a.map(x => x * s), punkt: (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2],
  kreuz: (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]], norm: a => { const l = Math.hypot(...a) || 1; return a.map(x => x / l); }, misch: (a, b, t) => a.map((x, i) => x + (b[i] - x) * t),
  mm: (a, b) => { const o = new Float32Array(16); for (let c = 0; c < 4; c++) for (let r = 0; r < 4; r++) for (let k = 0; k < 4; k++) o[c * 4 + r] += a[k * 4 + r] * b[c * 4 + k]; return o; },
  // Drehung als Quaternion (x, y, z, w) aus Achsen [rechts, oben, zurueck]
  quat: q => { const [a, b, c] = q, m = [a[0], b[0], c[0], a[1], b[1], c[1], a[2], b[2], c[2]], t = m[0] + m[4] + m[8]; let s; if (t > 0) { s = Math.sqrt(t + 1) * 2; return [(m[7] - m[5]) / s, (m[2] - m[6]) / s, (m[3] - m[1]) / s, s / 4]; } if (m[0] > m[4] && m[0] > m[8]) { s = Math.sqrt(1 + m[0] - m[4] - m[8]) * 2; return [s / 4, (m[1] + m[3]) / s, (m[2] + m[6]) / s, (m[7] - m[5]) / s]; } if (m[4] > m[8]) { s = Math.sqrt(1 + m[4] - m[0] - m[8]) * 2; return [(m[1] + m[3]) / s, s / 4, (m[5] + m[7]) / s, (m[2] - m[6]) / s]; } s = Math.sqrt(1 + m[8] - m[0] - m[4]) * 2; return [(m[2] + m[6]) / s, (m[5] + m[7]) / s, s / 4, (m[3] - m[1]) / s]; },
  slerp: (a, b, t) => { let d = a[0] * b[0] + a[1] * b[1] + a[2] * b[2] + a[3] * b[3], s = 1; if (d < 0) { d = -d; s = -1; } if (d > .9995) return V.norm(a.map((x, i) => x + (b[i] * s - x) * t)); const w = Math.acos(d), q = Math.sin(w); return a.map((x, i) => (x * Math.sin((1 - t) * w) + b[i] * s * Math.sin(t * w)) / q); },
  achsen: q => { const [x, y, z, w] = q; return [[1 - 2 * (y * y + z * z), 2 * (x * y + z * w), 2 * (x * z - y * w)], [2 * (x * y - z * w), 1 - 2 * (x * x + z * z), 2 * (y * z + x * w)], [2 * (x * z + y * w), 2 * (y * z - x * w), 1 - 2 * (x * x + y * y)]]; },
  dreh: (v, achse, w) => { const c = Math.cos(w), s = Math.sin(w), k = V.kreuz(achse, v), d = V.punkt(achse, v); return v.map((x, i) => x * c + k[i] * s + achse[i] * d * (1 - c)); },
};
const weich = t => t <= 0 ? 0 : t >= 1 ? 1 : t * t * (3 - 2 * t), glatt = (a, b, x) => weich((x - a) / (b - a)), klemm = (x, a, b) => Math.max(a, Math.min(b, x));

const PVS = `#version 300 es
precision highp float; precision highp int; uniform highp sampler2D tT; uniform ivec2 uN; uniform vec4 uF; uniform vec3 uO; uniform mat3 uQ; uniform mat4 uVP; uniform float uPano; out vec3 vP;
void main(){ int i=gl_VertexID%uN.x,j=gl_VertexID/uN.x; vec2 s=vec2(float(i),float(j))/vec2(uN-1); float d=texelFetch(tT,ivec2(i,j),0).r; if(uPano<.5) s+=(step(.9999,s)-step(s,vec2(.0001)))*.060; // ein Saum rundherum, damit beim staerksten Stoss nie Leere ueber den Bildrand schaut
 
  if(uPano<.5) vP=vec3(mix(uF.x,uF.y,s.x)*d,mix(uF.w,uF.z,s.y)*d,-d); else { float lo=(s.x-.5)*6.2831853,la=(.5-s.y)*3.14159265; vP=d*vec3(sin(lo)*cos(la),cos(lo)*cos(la),sin(la)); }
  gl_Position=uVP*vec4(uO+(uPano<.5?uQ*vP:vP),1.); }`;
const PFS = `#version 300 es
precision highp float; in vec3 vP; uniform sampler2D tB,tM,tFrei; uniform vec4 uF; uniform float uPano,uArt,uW,uMaske,uHell; uniform vec3 uTuch; uniform float uAbend; uniform vec4 uSpot; uniform vec3 uO; uniform mat3 uQ; out vec4 aus;
void main(){ vec2 uv; vec3 c; float a=uW; vec4 m=vec4(0.);
  if(uPano<.5){ vec2 k=vP.xy/-vP.z; uv=vec2((k.x-uF.x)/(uF.y-uF.x),(uF.w-k.y)/(uF.w-uF.z)); c=texture(tB,uv).rgb; if(uMaske>.5) m=texture(tM,uv); vec2 r=smoothstep(vec2(0.),vec2(.06),min(uv,1.-uv)); a*=mix(1.,r.x*r.y,step(.5,1.-uArt)*step(uW,.999)); }
  else { vec3 d=normalize(vP); float u=atan(d.x,d.y)/6.2831853+.5,v=.5-asin(clamp(d.z,-1.,1.))/3.14159265; float u2=fract(u+.5)-.5; float q=fwidth(u)<=fwidth(u2)+1e-6?u:u2; uv=vec2(q,v); c=texture(tB,uv).rgb; if(uMaske>.5) m=texture(tM,uv); }
  // Unterwegs: gedehnte Haut zwischen vorn und hinten weglassen, dahinter liegt das Rundbild
  if(uPano<.5&&uW<.998){ vec3 nn=normalize(cross(dFdx(vP),dFdy(vP))); a*=smoothstep(.030,.085,abs(dot(nn,normalize(vP)))); }
  c=mix(c,c*uTuch*2.1+uTuch*.012,m.b);
  if(uSpot.w>0.){ vec3 P=uO+(uPano<.5?uQ*vP:vP); float s=exp(-dot(P-uSpot.xyz,P-uSpot.xyz)*1.1)*uSpot.w; c=1.-(1.-c)*(1.-c*s*vec3(1.,.82,.60)); }
  if(uAbend<.99){ vec3 P=uO+(uPano<.5?uQ*vP:vP); float ax=abs(P.x),wd=max(P.y-5.42,max(dot(vec2(ax-1.5,P.y-5.42),vec2(.2106,.9776)),dot(vec2(ax-3.45,P.y-5.),vec2(.474,.8805))))-clamp(P.z-1.36,0.,2.6)*.176; c*=mix(uAbend,1.,1.-smoothstep(.0,.07,wd)*step(1.3,P.z)*step(P.z,4.02)); }
  c*=uHell; if(uArt<.5) a*=1.-m.g; else a*=m.r; if(a<.002) discard; aus=vec4(c*a,a); }`;
/* Was im Raum haengt (Lampe, Ketten, Fahnen, Kabel), ist einzeln gerechnet und liegt als eigenes Bild vor dem Raum: nur so kann es schwingen, ohne dass dahinter etwas mitwabert.
   uA: Art, Abstand, Hoehe der Aufhaengung, Laenge; uS: Ausschlag quer, laengs, zweite Schwingung; uV: Geschwindigkeit quer, laengs, Zeit seit dem Tritt, seine Staerke */
const DVS = `#version 300 es
precision highp float; uniform vec4 uR,uUV,uA,uS,uV,uF; uniform vec3 uO; uniform mat3 uQ; uniform mat4 uVP; out vec2 q,q2; out float vH;
float tuch(float v,float x){ float g=pow(v,1.35); return uA.w*(uS.y-uV.y*.13*v)*g+.020*uV.w*v*sin(6.0*v-11.*uV.z+x*1.6)*exp(-uV.z*1.7); }
void main(){ int c=gl_VertexID/6,e=gl_VertexID%6; vec2 s=(vec2(float(c%8),float(c/8))+vec2(e==1||e==3||e==4?1.:0.,e==2||e==4||e==5?1.:0.))/vec2(8.,24.); q=mix(uUV.xy,uUV.zw,s); vH=1.;
  vec2 k=vec2(mix(uR.x,uR.y,s.x),mix(uR.w,uR.z,s.y)); if(s.y<.001&&uR.w>uF.w-.0015) k.y+=.03; vec3 P=uO+uQ*vec3(k*uA.y,-uA.y); float h=uA.z-P.z,v=clamp(h/uA.w,0.,1.15); vec3 d=vec3(0.);
  if(uA.x<.5) d=vec3(uS.x*h,uS.y*h,uS.x*(k.x-(uR.x+uR.y)*.5)*uA.y);                                                  // Lampe: starr am Gestaenge
  else if(uA.x<1.5){ float f=v*(.59+.41*v),z=v*(.077+v*(-4.432+5.355*v)); d=vec3(uS.x*f+uS.z*z*.5,uS.y*f,0.)*uA.w; }   // Kette: haengt durch wie ein Seil
  else if(uA.x<2.5){ float g=pow(v,1.3),x=s.x*2.-1.; d=vec3(uA.w*(uS.x-uV.x*.15*v)*g,tuch(v,x),0.); vH=1.+clamp((tuch(v+.05,x)-tuch(max(v-.05,0.),x))*2.6,-.16,.16); }      // Fahne: der Saum kommt hinterher, eine Welle laeuft hinunter
  else d=vec3((uS.x-uV.x*.08)*uA.w*pow(v,1.5),0.,0.);                                                                  // Kabel: an beiden Enden fest
  P+=d; vec3 p=transpose(uQ)*(P-uO); vec2 t=p.xy/-p.z; q2=vec2(mix(uUV.x,uUV.z,(t.x-uR.x)/(uR.y-uR.x)),mix(uUV.y,uUV.w,(uR.w-t.y)/(uR.w-uR.z))); gl_Position=uVP*vec4(P,1.); }`;
const DFS = `#version 300 es
precision highp float; in vec2 q,q2; in float vH; uniform sampler2D tB,tM; uniform vec4 uUV; uniform vec3 uTuch; uniform float uArt,uW,uHell; uniform vec2 uGr; out vec4 aus;
void main(){ vec2 r=min(q-uUV.xy,uUV.zw-q)*uGr; vec4 c=texture(tB,q); c.rgb*=c.a; if(uArt>1.5&&uArt<2.5) c.rgb=c.rgb*uTuch*2.1+uTuch*.012*c.a; aus=vec4(c.rgb*uHell*vH,c.a)*uW*texture(tM,q2).r*clamp(min(r.x,r.y)+1.,0.,1.); }`;
/* Ebene hinter dem Bugfenster, darauf malt land.js das Land */
const HVS = `#version 300 es
in vec3 p; uniform mat4 uVP; out vec3 vP; void main(){ vP=p; gl_Position=uVP*vec4(p,1.); }`;
const SVS = `#version 300 es
in vec4 p; uniform mat4 uVP; out vec2 q; void main(){ q=p.xy; gl_Position=p.z>1.5?vec4(p.xy,0.,1.):vec4(0.); }`;
/* Lichtbahnen vom Fenster zum Boden, mit Staub darin */
const LVS = `#version 300 es
in vec4 p; in vec2 u; uniform mat4 uVP; out vec2 q; void main(){ q=u; gl_Position=uVP*vec4(p.xyz,1.); }`;
const LFS = `#version 300 es
precision highp float; in vec2 q; uniform float uZ,uSt; out vec4 aus; float h1(vec2 p){ p=fract(p*vec2(123.34,456.21)); p+=dot(p,p+45.32); return fract(p.x*p.y); } float n2(vec2 p){ vec2 i=floor(p),f=fract(p); f=f*f*(3.-2.*f); return mix(mix(h1(i),h1(i+vec2(1,0)),f.x),mix(h1(i+vec2(0,1)),h1(i+vec2(1,1)),f.x),f.y); }
void main(){ float r=smoothstep(0.,.22,q.x)*smoothstep(1.,.78,q.x); float a=r*pow(1.-q.y,1.5)*smoothstep(0.,.03,q.y); a*=.55+.6*n2(vec2(q.x*5.+uZ*.05,q.y*7.-uZ*.11))*n2(vec2(q.x*14.-uZ*.07,q.y*17.+uZ*.05))*2.; aus=vec4(vec3(1.,.62,.32)*a*.14*uSt,0.); }`;
const TVS = `#version 300 es
in vec2 p; uniform vec3 uA,uB,uC,uD; uniform mat4 uVP; uniform float uFlach; out vec3 q; void main(){ vec3 P=mix(mix(uA,uB,p.x),mix(uD,uC,p.x),p.y); gl_Position=uFlach>.5?vec4(P.xy,0.,1.):uVP*vec4(P,1.); q=vec3(p,1.); }`;
const TFS = `#version 300 es
precision highp float; in vec3 q; uniform sampler2D tB; uniform float uW,uHell,uRund; uniform vec4 uAus; uniform vec2 uGr; out vec4 aus; void main(){ vec2 u=q.xy; vec4 c=texture(tB,mix(uAus.xy,uAus.zw,u)); float a=uW; if(uRund>0.){ vec2 h=uGr*.5,k=abs((u-.5)*uGr)-h+uRund; float d=length(max(k,0.))+min(max(k.x,k.y),0.)-uRund; a*=1.-smoothstep(-fwidth(d)*1.2,0.,d); } aus=vec4(c.rgb*uHell,c.a)*a; }`;
/* Bildroehre: gewoelbtes Glas, Zeilen, Nachleuchten, Einschalten */
const RVS = `#version 300 es
in vec2 p; uniform vec3 uM,uX,uNo; uniform vec3 uG; uniform mat4 uVP; out vec2 q; void main(){ vec2 k=p*2.-1.; vec3 P=uM+uX*k.x*uG.x*.5+vec3(0.,0.,-k.y*uG.y*.5)+uNo*(uG.z*(1.-.5*k.x*k.x-.5*k.y*k.y)+.002); q=p; gl_Position=uVP*vec4(P,1.); }`;
const RFS = `#version 300 es
precision highp float; in vec2 q; uniform sampler2D tB; uniform vec3 uFb,uG; uniform float uZ,uAn,uZeilen,uW,uHell,uRuck; out vec4 aus; float h1(vec2 p){ p=fract(p*vec2(123.34,456.21)); p+=dot(p,p+45.32); return fract(p.x*p.y); }
void main(){ vec2 k=q*2.-1.; vec2 h=uG.xy*.5,e=abs(k*h)-h+.082; float rd=length(max(e,0.))+min(max(e.x,e.y),0.)-.082; float rand=1.-smoothstep(-.016,-.004,rd); if(rand<=0.) discard;
  vec2 u=k*(1.+.035*vec2(k.y*k.y,k.x*k.x))*1.07; vec2 v=u*.5+.5; float auf=smoothstep(0.,.35,uAn), hoch=smoothstep(.25,.95,uAn); v.y=(v.y-.5)/max(hoch,.004)+.5; v.x=(v.x-.5)/max(auf,.01)+.5; v.x+=max(uRuck,0.)*(h1(vec2(floor(v.y*60.),floor(uZ*24.)))-.5)*.05; v.y+=min(uRuck,0.)*.016;
  float in_=step(0.,v.x)*step(v.x,1.)*step(0.,v.y)*step(v.y,1.); float t=0.,g=0.; if(in_>.5){ t=texture(tB,v).r; float ca=texture(tB,v+vec2(.0009,0.)).r; t=mix(t,ca,.35); }
  g=textureLod(tB,clamp(v,0.,1.),3.).r*.40+textureLod(tB,clamp(v,0.,1.),4.6).r*.55+textureLod(tB,clamp(v,0.,1.),6.4).r*.5; g*=smoothstep(.3,.9,uAn);
  float ze=.5+.5*cos(v.y*uZeilen*6.2831853); float sc=mix(1.,.62+.50*ze,smoothstep(2.2,3.6,1./max(fwidth(v.y)*uZeilen,1e-4))*1.); float lauf=.94+.06*smoothstep(0.,.18,fract(v.y*.5-uZ*.13)); float fl=.985+.015*sin(uZ*57.);
  float li=t*sc*1.05*lauf*fl*in_+g*.30; li+=(1.-hoch)*step(.02,uAn)*2.2*in_; float vig=1.-.36*dot(k,k)*.5; vec3 grund=uFb*.030*(1.+.4*vig)+vec3(.006,.007,.007); vec3 c=grund+uFb*li*vig; c+=vec3(1.,.96,.86)*pow(max(li*vig-.78,0.),1.6)*.55;
  float gl=smoothstep(.55,.0,length((k-vec2(-.52,-.66))*vec2(1.1,2.6)))*.035+smoothstep(.25,.0,length((k-vec2(.60,-.72))*vec2(2.4,3.2)))*.05; c+=vec3(1.,.90,.74)*gl; c+=(h1(q*911.+fract(uZ))-.5)*.018;
  aus=vec4(clamp(c,0.,1.)*uHell,1.)*rand*uW; }`;
const FFS = `#version 300 es
precision highp float; in vec2 q; uniform float uZ,uVig,uDunkel; uniform vec2 uGr; out vec4 aus; float h1(vec2 p){ p=fract(p*vec2(123.34,456.21)); p+=dot(p,p+45.32); return fract(p.x*p.y); }
void main(){ vec2 k=q*vec2(min(1.,uGr.x/uGr.y*.75+.25),1.); float v=uVig*smoothstep(.55,1.55,length(k)); float n=(h1(gl_FragCoord.xy+fract(uZ*7.3)*91.)-.5)*.030; aus=vec4(vec3(max(n,0.)),clamp(max(v,uDunkel)+max(-n,0.),0.,1.)); }`;

const GFS = `#version 300 es
precision mediump float; uniform vec3 uTon; out vec4 aus; void main(){ aus=vec4(uTon,1.); }`;

/* Datei holen. Wackelt die Verbindung, bis zu dreimal */
const ziehen = async (u, n = 3) => { for (;;) { try { const r = await fetch(u); if (!r.ok) throw new Error(u + " fehlt"); return r; } catch (e) { if (--n <= 0) throw e; await new Promise(r => setTimeout(r, 700)); } } };
class Kern {
  constructor(c) {
    this.c = c; const g = this.g = c.getContext("webgl2", { alpha: false, antialias: true, powerPreference: "high-performance" }); if (!g) throw new Error("WebGL 2 fehlt"); this.max = g.getParameter(g.MAX_TEXTURE_SIZE); this.aniso = g.getExtension("EXT_texture_filter_anisotropic"); g.getExtension("OES_texture_float_linear"); g.getExtension("EXT_color_buffer_float");
    this.pP = this.bau(PVS, PFS); this.pL = this.bau(LVS, LFS); this.pT = this.bau(TVS, TFS); this.pR = this.bau(RVS, RFS); this.pF = this.bau(SVS, FFS); this.pG = this.bau(SVS, GFS); this.pD = this.bau(DVS, DFS);
    this.leer = g.createVertexArray();     this.vF = this.feld(this.pF, [["p", 4, [-1, -1, 2, 1, 3, -1, 2, 1, -1, 3, 2, 1]]]); this.vT = this.feld(this.pT, [["p", 2, [0, 0, 1, 0, 0, 1, 1, 0, 1, 1, 0, 1]]]);
    { const n = 24, a = []; for (let j = 0; j < n; j++) for (let i = 0; i < n; i++) for (const [x, y] of [[0, 0], [1, 0], [0, 1], [1, 0], [1, 1], [0, 1]]) a.push((i + x) / n, (j + y) / n); this.vR = this.feld(this.pR, [["p", 2, a]]); this.nR = a.length / 2; }
    { const p = [], u = []; for (const cx of [-2.45, 0, 2.45]) for (const s of [-.42, .42]) { const l = 6.6, d = [.247, -.918, -.312], o = (x, z, t) => [cx + x + d[0] * t, 5.2 + d[1] * t, z + d[2] * t, 1], A = o(s - .42, 3.7, 0), B = o(s + .42, 3.7, 0), C = o(s + .42, 3.7, l), D = o(s - .42, 3.7, l); p.push(...A, ...B, ...C, ...A, ...C, ...D); u.push(0, 0, 1, 0, 1, 1, 0, 0, 1, 1, 0, 1); } this.vL = this.feld(this.pL, [["p", 4, p], ["u", 2, u]]); this.nL = u.length / 2; }
    this.platten = {}; this.bilder = {}; this.weiss = this.textur(new Uint8Array([255, 255, 255, 255]), 1, 1); this.schwarz = this.textur(new Uint8Array([0, 0, 0, 0]), 1, 1);
  }
  /* Schattierer uebersetzen. anfang startet nur, ende wartet und prueft: so uebersetzt die Grafikkarte viele nebeneinander, waehrend noch geladen wird */
  bauAnfang(v, f) { const g = this.g, p = g.createProgram(), s = [[g.VERTEX_SHADER, v], [g.FRAGMENT_SHADER, f]].map(([t, q]) => { const x = g.createShader(t); g.shaderSource(x, q); g.compileShader(x); g.attachShader(p, x); return x; }); g.linkProgram(p); return { p, s }; }
  bauEnde({ p, s }) { const g = this.g; if (!g.getProgramParameter(p, g.LINK_STATUS) && !g.isContextLost()) throw new Error(s.map(x => g.getShaderInfoLog(x)).join("") + g.getProgramInfoLog(p)); s.forEach(x => g.deleteShader(x)); const u = {}; for (let i = 0, n = g.getProgramParameter(p, g.ACTIVE_UNIFORMS) || 0; i < n; i++) { const n_ = g.getActiveUniform(p, i).name; u[n_] = g.getUniformLocation(p, n_); } return { p, u }; }
  bau(v, f) { return this.bauEnde(this.bauAnfang(v, f)); }
  feld(p, l) { const g = this.g, a = g.createVertexArray(); g.bindVertexArray(a); for (const [n, k, d] of l) { const b = g.createBuffer(); g.bindBuffer(g.ARRAY_BUFFER, b); g.bufferData(g.ARRAY_BUFFER, new Float32Array(d), g.STATIC_DRAW); const o = g.getAttribLocation(p.p, n); if (o >= 0) { g.enableVertexAttribArray(o); g.vertexAttribPointer(o, k, g.FLOAT, false, 0, 0); } } g.bindVertexArray(null); return a; }
  textur(d, b, h) { const g = this.g, t = g.createTexture(); g.activeTexture(g.TEXTURE15); g.bindTexture(g.TEXTURE_2D, t); g.texImage2D(g.TEXTURE_2D, 0, g.RGBA, b, h, 0, g.RGBA, g.UNSIGNED_BYTE, d); g.texParameteri(g.TEXTURE_2D, g.TEXTURE_MIN_FILTER, g.LINEAR); return t; }
  /* Bild auf die Grafikkarte; vor heisst: Farbe schon mit der Deckung malgenommen */
  hoch(t, b, { mip = true, vor = true, wdh = false, alpha = true } = {}) { const g = this.g; t = t || g.createTexture(); g.activeTexture(g.TEXTURE15); g.bindTexture(g.TEXTURE_2D, t); g.pixelStorei(g.UNPACK_PREMULTIPLY_ALPHA_WEBGL, vor); g.texImage2D(g.TEXTURE_2D, 0, alpha ? g.RGBA : g.RGB, alpha ? g.RGBA : g.RGB, g.UNSIGNED_BYTE, b); g.pixelStorei(g.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false); g.texParameteri(g.TEXTURE_2D, g.TEXTURE_MIN_FILTER, mip ? g.LINEAR_MIPMAP_LINEAR : g.LINEAR); g.texParameteri(g.TEXTURE_2D, g.TEXTURE_MAG_FILTER, g.LINEAR); g.texParameteri(g.TEXTURE_2D, g.TEXTURE_WRAP_S, wdh ? g.REPEAT : g.CLAMP_TO_EDGE); g.texParameteri(g.TEXTURE_2D, g.TEXTURE_WRAP_T, g.CLAMP_TO_EDGE); if (mip) { g.generateMipmap(g.TEXTURE_2D); if (this.aniso) g.texParameteri(g.TEXTURE_2D, this.aniso.TEXTURE_MAX_ANISOTROPY_EXT, 4); } return t; }
  async bild(u) { const r = await ziehen(u); return createImageBitmap(await r.blob(), { colorSpaceConversion: "none", premultiplyAlpha: "none" }); }
  /* Tiefe steckt als 16-Bit-Zahl in Rot und Gruen */
  async tiefe(u) { const b = await this.bild(u), c = document.createElement("canvas"); c.width = b.width; c.height = b.height; const x = c.getContext("2d", { willReadFrequently: true }); x.drawImage(b, 0, 0); const d = x.getImageData(0, 0, b.width, b.height).data, f = new Float32Array(b.width * b.height); for (let i = 0; i < f.length; i++) f[i] = 1 / Math.max(1e-3, (d[i * 4] * 256 + d[i * 4 + 1]) / 65535 * 4); const g = this.g, t = g.createTexture(); g.activeTexture(g.TEXTURE15); g.bindTexture(g.TEXTURE_2D, t); g.texImage2D(g.TEXTURE_2D, 0, g.R32F, b.width, b.height, 0, g.RED, g.FLOAT, f); g.texParameteri(g.TEXTURE_2D, g.TEXTURE_MIN_FILTER, g.NEAREST); g.texParameteri(g.TEXTURE_2D, g.TEXTURE_MAG_FILTER, g.NEAREST);
    const w = b.width, h = b.height, I = new Uint32Array((w - 1) * (h - 1) * 6); let k = 0; for (let j = 0; j < h - 1; j++) for (let i = 0; i < w - 1; i++) { const a = j * w + i; I[k++] = a; I[k++] = a + w; I[k++] = a + 1; I[k++] = a + 1; I[k++] = a + w; I[k++] = a + w + 1; } const v = g.createVertexArray(), e = g.createBuffer(); g.bindVertexArray(v); g.bindBuffer(g.ELEMENT_ARRAY_BUFFER, e); g.bufferData(g.ELEMENT_ARRAY_BUFFER, I, g.STATIC_DRAW); g.bindVertexArray(null); b.close && b.close(); return { t, w, h, v, n: I.length }; }
  async platte(n, m, pfad, gr) { const [b, t, k, ...dinge] = await Promise.all([this.bild(`${pfad}${n}_${gr}.webp`), this.tiefe(`${pfad}${n}_t.png`), m.maske ? this.bild(`${pfad}${n}_m.webp`) : null, ...(m.haenger ? [this.bild(`${pfad}${n}_h_${gr}.webp`), this.bild(`${pfad}${n}_hv.webp`)] : [])]); const H = dinge.length && { b: this.hoch(null, dinge[0]), v: this.hoch(null, dinge[1], { vor: false, alpha: false }), gr: [dinge[0].width, dinge[0].height] }; dinge.forEach(x => x.close && x.close()); this.platten[n] = { ...m, n, t, H, b: this.hoch(null, b, { vor: false, alpha: false, wdh: !!m.pano }), m: k ? this.hoch(null, k, { vor: false, alpha: false }) : null }; b.close && b.close(); k && k.close && k.close(); return this.platten[n]; }
  groesse(dichte) { const c = this.c, b = c.clientWidth, h = c.clientHeight, W = Math.max(2, Math.round(b * dichte)), H = Math.max(2, Math.round(h * dichte)); if (c.width !== W || c.height !== H) { c.width = W; c.height = H; } this.B = b; this.H = h; this.d = W / b; }
  /* Kamera: Ort, Achsen und der sichtbare Ausschnitt als Tangens */
  kamera(o, q, f) { this.o = o; this.q = q; this.f = f; const [l, r, u, t] = f, n = .04, w = 60, P = [2 / (r - l), 0, 0, 0, 0, 2 / (t - u), 0, 0, (r + l) / (r - l), (t + u) / (t - u), -(w + n) / (w - n), -1, 0, 0, -2 * w * n / (w - n), 0], M = [q[0][0], q[1][0], q[2][0], 0, q[0][1], q[1][1], q[2][1], 0, q[0][2], q[1][2], q[2][2], 0, -V.punkt(q[0], o), -V.punkt(q[1], o), -V.punkt(q[2], o), 1]; this.VP = V.mm(P, M); }
  schirm(p) { const m = this.VP, w = m[3] * p[0] + m[7] * p[1] + m[11] * p[2] + m[15]; return { x: ((m[0] * p[0] + m[4] * p[1] + m[8] * p[2] + m[12]) / w * .5 + .5) * this.B, y: (.5 - (m[1] * p[0] + m[5] * p[1] + m[9] * p[2] + m[13]) / w * .5) * this.H, w }; }
  strahl(x, y) { const [l, r, u, t] = this.f, a = l + x / this.B * (r - l), b = t - y / this.H * (t - u); return V.norm([0, 1, 2].map(i => this.q[0][i] * a + this.q[1][i] * b - this.q[2][i])); }
  tex(e, t, u) { const g = this.g; g.activeTexture(g.TEXTURE0 + e); g.bindTexture(g.TEXTURE_2D, t); if (u) g.uniform1i(u, e); }
  anfang() { const g = this.g; g.bindFramebuffer(g.FRAMEBUFFER, null); g.viewport(0, 0, this.c.width, this.c.height); g.clearColor(.012, .010, .009, 1); g.clearDepth(1); g.depthMask(true); g.colorMask(true, true, true, true); g.clear(g.COLOR_BUFFER_BIT | g.DEPTH_BUFFER_BIT); g.disable(g.CULL_FACE); g.disable(g.SCISSOR_TEST); g.enable(g.BLEND); g.blendFunc(g.ONE, g.ONE_MINUS_SRC_ALPHA); }
  /* Nur dort rechnen, wo wirklich ein Fenster ist: drei Ausschnitte fuer den Schirm */
  fenster() { const ganz = [[0, 0, this.c.width, this.c.height]], R = []; for (const [a, b] of [[-4.9, -1.4], [-1.6, 1.6], [1.4, 4.9]]) { let x0 = 1e9, x1 = -1e9, y0 = 1e9, y1 = -1e9; for (const x of [a, b]) for (const y of [4.2, 6.0]) for (const zz of [1.4, 4.05]) { const s = this.schirm([x, y, zz]); if (s.w < .15) return ganz; x0 = Math.min(x0, s.x); x1 = Math.max(x1, s.x); y0 = Math.min(y0, s.y); y1 = Math.max(y1, s.y); } R.push([x0, y0, x1, y1]); }
    R[0][2] = Math.min(R[0][2], R[1][0]); R[2][0] = Math.max(R[2][0], R[1][2]); const d = this.d, h = this.c.height, b = this.c.width; return R.map(([x0, y0, x1, y1]) => { const a = Math.max(0, Math.floor(x0 * d)), e = Math.min(b, Math.floor(x1 * d)), u = Math.max(0, Math.floor(h - y1 * d) - 1), o = Math.min(h, Math.ceil(h - y0 * d) + 1); return [a, u, e - a, o - u]; }).filter(r => r[2] > 0 && r[3] > 0); }   // auf ganze Punkte, ohne Ueberlappung
  bahnen(z, st) { const g = this.g, u = this.pL.u; g.useProgram(this.pL.p); g.uniformMatrix4fv(u.uVP, false, this.VP); g.uniform1f(u.uZ, z); g.uniform1f(u.uSt, st * this.hell); g.disable(g.DEPTH_TEST); g.bindVertexArray(this.vL); g.drawArrays(g.TRIANGLES, 0, this.nL); }
  /* art 0: alles, Fenster ausgespart; art 1: nur was vor dem Globus steht */
  zeigen(p, w, art = 0, spot = null) { if (!p || w <= .003) return; const g = this.g, u = this.pP.u; g.useProgram(this.pP.p); g.uniformMatrix4fv(u.uVP, false, this.VP); g.uniform2i(u.uN, p.t.w, p.t.h); g.uniform4f(u.uF, ...(p.f || [0, 0, 0, 0])); g.uniform3f(u.uO, ...p.ort); if (p.q) g.uniformMatrix3fv(u.uQ, false, p.q.flat()); g.uniform1f(u.uPano, p.pano ? 1 : 0); g.uniform1f(u.uArt, art); g.uniform1f(u.uW, w); g.uniform1f(u.uMaske, p.m ? 1 : 0); g.uniform1f(u.uHell, this.hell); g.uniform3f(u.uTuch, ...this.tuch); g.uniform1f(u.uAbend, [1, .16, .62, 1][this.tag]); g.uniform4f(u.uSpot, ...(spot || [0, 0, 0, 0])); this.tex(0, p.b, u.tB); this.tex(1, p.m || this.schwarz, u.tM); this.tex(2, p.t.t, u.tT); g.bindVertexArray(p.t.v);
    if (art) g.disable(g.DEPTH_TEST); else { g.enable(g.DEPTH_TEST); g.depthFunc(g.LEQUAL); g.depthMask(true); g.clear(g.DEPTH_BUFFER_BIT); } g.drawElements(g.TRIANGLES, p.t.n, g.UNSIGNED_INT, 0); g.disable(g.DEPTH_TEST); }
  /* Haengendes ueber die Platte legen. wie(Name) sagt, wie weit es gerade ausgelenkt ist (wucht.js) */
  haengen(p, w, wie) { if (!p || !p.H || w <= .003) return; const g = this.g, u = this.pD.u; g.useProgram(this.pD.p); g.uniformMatrix4fv(u.uVP, false, this.VP); g.uniform3f(u.uO, ...p.ort); g.uniformMatrix3fv(u.uQ, false, p.q.flat()); g.uniform3f(u.uTuch, ...this.tuch); g.uniform1f(u.uW, w); g.uniform1f(u.uHell, this.hell); g.uniform2f(u.uGr, ...p.H.gr); g.uniform4f(u.uF, ...p.f); this.tex(0, p.H.b, u.tB); this.tex(1, p.H.v, u.tM); g.disable(g.DEPTH_TEST); g.bindVertexArray(this.leer);
    p.haenger.forEach((d, i) => { const [x, y, z, vx, vy, t, k] = wie(d.n), a = (i * 7 % 5) * .016; g.uniform4f(u.uR, ...d.f); g.uniform4f(u.uUV, ...d.uv); g.uniform4f(u.uA, d.typ, d.t, d.z, d.l); g.uniform4f(u.uS, x - vx * a, y - vy * a, z, 0); g.uniform4f(u.uV, vx, vy, t, k); g.uniform1f(u.uArt, d.typ); g.drawArrays(g.TRIANGLES, 0, 1152); }); g.bindVertexArray(null); }
  /* Ebene Flaeche im Raum (vier Ecken) oder flach auf dem Schirm */
  flaeche(t, e, w = 1, { flach = false, rund = 0, gr = [1, 1], hell = 1, aus = [0, 0, 1, 1] } = {}) { const g = this.g, u = this.pT.u; g.useProgram(this.pT.p); g.uniformMatrix4fv(u.uVP, false, this.VP); g.uniform1f(u.uFlach, flach ? 1 : 0); g.uniform3f(u.uA, ...e[0]); g.uniform3f(u.uB, ...e[1]); g.uniform3f(u.uC, ...e[2]); g.uniform3f(u.uD, ...e[3]); g.uniform1f(u.uW, w); g.uniform1f(u.uHell, hell * this.hell); g.uniform1f(u.uRund, rund); g.uniform2f(u.uGr, ...gr); g.uniform4f(u.uAus, ...aus); this.tex(0, t, u.tB); g.disable(g.DEPTH_TEST); g.bindVertexArray(this.vT); g.drawArrays(g.TRIANGLES, 0, 6); }
  rechteck(t, x, y, b, h, w = 1, o = {}) { const d = o.dreh || 0, [mx, my] = o.um || [0, 0], c = Math.cos(d), s = Math.sin(d), P = (a, e) => { const u = a - mx, v = e - my; return [(mx + u * c - v * s) / this.B * 2 - 1, 1 - (my + u * s + v * c) / this.H * 2, 0]; }; this.flaeche(t, [P(x, y), P(x + b, y), P(x + b, y + h), P(x, y + h)], w, { ...o, flach: true }); }
  roehre(t, s, farbe, z, an, zeilen, w = 1, ruck = 0) { const g = this.g, u = this.pR.u; g.useProgram(this.pR.p); g.uniformMatrix4fv(u.uVP, false, this.VP); g.uniform3f(u.uM, ...s.m); g.uniform3f(u.uX, ...s.x); g.uniform3f(u.uNo, ...s.n); g.uniform3f(u.uG, s.b, s.h, s.tief); g.uniform3f(u.uFb, ...farbe); g.uniform1f(u.uZ, z % 1000); g.uniform1f(u.uAn, an); g.uniform1f(u.uZeilen, zeilen); g.uniform1f(u.uW, w); g.uniform1f(u.uHell, this.hellRoehre ?? 1); g.uniform1f(u.uRuck, ruck); this.tex(0, t, u.tB); g.disable(g.DEPTH_TEST); g.bindVertexArray(this.vR); g.drawArrays(g.TRIANGLES, 0, this.nR); }
  /* Raumlicht: faerbt das fertige Bild, zum Beispiel Nacht oder Rotlicht */
  toenen(ton) { if (ton.every(v => v > .995)) return; const g = this.g; g.useProgram(this.pG.p); g.uniform3f(this.pG.u.uTon, ...ton); g.disable(g.DEPTH_TEST); g.blendFunc(g.ZERO, g.SRC_COLOR); g.bindVertexArray(this.vF); g.drawArrays(g.TRIANGLES, 0, 3); g.blendFunc(g.ONE, g.ONE_MINUS_SRC_ALPHA); }
  film(z, vig, dunkel) { const g = this.g, u = this.pF.u; g.useProgram(this.pF.p); g.uniform1f(u.uZ, z % 97); g.uniform1f(u.uVig, vig); g.uniform1f(u.uDunkel, dunkel); g.uniform2f(u.uGr, this.c.width, this.c.height); g.disable(g.DEPTH_TEST); g.bindVertexArray(this.vF); g.drawArrays(g.TRIANGLES, 0, 3); g.bindVertexArray(null); }
}
Object.assign(Kern.prototype, { tag: 0, hell: 1, tuch: [.55, .32, .10] });
