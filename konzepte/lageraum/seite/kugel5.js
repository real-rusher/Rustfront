/* Der Globus, die Figuren und der Mech. Alles in Echtzeit, im Licht, das Blender im Raum gemessen hat.
   Der Globus rechnet in eigenen Massen: Mitte 0, Halbmesser 1, z zeigt zum Betrachter am Kartentisch. */
"use strict";
{
const RAD = Math.PI / 180;
const LICHT = `
uniform sampler2D tRest,tUmg; uniform sampler2DShadow tSch; uniform mat4 uLV; uniform mat3 uWelt; uniform vec3 uLP,uLR,uLI,uAuge; uniform vec2 uLK,uMax; uniform float uHell,uKugel;
const float PI=3.14159265;
float h21(vec2 p){ p=fract(p*vec2(123.34,456.21)); p+=dot(p,p+45.32); return fract(p.x*p.y); }
float vn(vec2 p){ vec2 i=floor(p),f=fract(p); f=f*f*(3.-2.*f); return mix(mix(h21(i),h21(i+vec2(1,0)),f.x),mix(h21(i+vec2(0,1)),h21(i+vec2(1,1)),f.x),f.y); }
vec2 rund(vec3 n){ return vec2(atan(n.x,n.y)/6.2831853+.5,.5-asin(clamp(n.z,-1.,1.))/PI); }
vec3 rest(vec3 n){ vec3 q=textureLod(tRest,rund(uWelt*n),0.).rgb; return q*q*uMax.x; }
vec3 glanz(vec3 r,float lod){ vec3 q=textureLod(tUmg,rund(uWelt*r),lod).rgb; return q*q*q*uMax.y; }
vec3 lampe(vec3 P,vec3 n){ vec3 l=uLP-P; float d2=dot(l,l); l/=sqrt(d2); return uLI*max(dot(n,l),0.)/d2*smoothstep(uLK.x,uLK.y,dot(-l,uLR)); }
float schatten(vec3 P,float rad,float bias){ vec4 q=uLV*vec4(P,1.); vec3 c=q.xyz/q.w*.5+.5; if(any(lessThan(c.xy,vec2(0.)))||any(greaterThan(c.xy,vec2(1.)))) return 1.; float s=0.,w=h21(gl_FragCoord.xy*.37)*6.283; mat2 R=mat2(cos(w),-sin(w),sin(w),cos(w));
  const vec2 K[12]=vec2[12](vec2(-.33,.11),vec2(.27,-.36),vec2(.62,.38),vec2(-.68,-.42),vec2(.05,.79),vec2(-.72,.58),vec2(.88,-.21),vec2(-.1,-.92),vec2(.12,.22),vec2(-.45,-.12),vec2(.42,.02),vec2(.55,-.72));
  for(int i=0;i<12;i++) s+=texture(tSch,vec3(c.xy+R*K[i]*rad,c.z-bias)); return s/12.; }
vec3 agx(vec3 c){ c*=1.25;
  c=mat3(.6274,.0691,.0164,.3293,.9195,.0880,.0433,.0113,.8956)*c; c=mat3(.856627153,.137318973,.111898213,.0951212405,.761241991,.0767994186,.0482516061,.101439036,.811302368)*c;
  c=clamp((log2(max(c,1e-10))+12.47393)/16.5,0.,1.); vec3 a=c*c,b=a*a; c=15.5*b*a-40.14*b*c+31.96*b-6.868*a*c+.4298*a+.1191*c-.00232;
  c=pow(max(c,0.),vec3(1.18)); c=mix(vec3(dot(c,vec3(.2126,.7152,.0722))),c,1.08);
  c=mat3(1.12710058,-.141329763,-.141329763,-.110606643,1.15782370,-.110606643,-.0164939387,-.0164939387,1.25193641)*c; c=pow(max(c,0.),vec3(2.2));
  c=mat3(1.6605,-.1246,-.0182,-.5876,1.1329,-.1006,-.0728,-.0083,1.1187)*c; c=clamp(c,0.,1.); return mix(c*12.92,1.055*pow(c,vec3(1./2.4))-.055,step(.0031308,c))*uHell; }
`;
const KVS = `#version 300 es
in vec2 p; uniform vec3 uAuge; uniform mat4 uVPk; out vec3 vQ; void main(){ vec3 f=normalize(-uAuge); vec3 r=normalize(cross(f,vec3(0.,1.,0.))),u=cross(r,f); float d=length(uAuge); float k=1./sqrt(max(d*d-1.,.05))*d*1.03; vQ=r*p.x*k+u*p.y*k; gl_Position=uVPk*vec4(vQ,1.); }`;
const KFS = `#version 300 es
precision highp float; precision highp sampler2D; precision highp sampler2DShadow;` + LICHT + `
in vec3 vQ; uniform mat3 uM; uniform mat4 uVPk; uniform sampler2D tKarte,tRel,tSek,tId,tBes; uniform vec4 uWahl,uZiel; uniform vec3 uWo,uWn; uniform float uHov; out vec4 aus;
void main(){
  vec3 d=normalize(vQ-uAuge); float b=dot(uAuge,d), q0=dot(uAuge,uAuge)-b*b, rd=sqrt(q0)-1.; float kw=fwidth(rd); float al=1.-smoothstep(-kw*.9,kw*.6,rd); if(al<=0.) discard;
  float t=-b-sqrt(max(1.-q0,0.)); vec3 n=normalize(uAuge+d*t), P=uM*n; vec4 zp=uVPk*vec4(n,1.); gl_FragDepth=clamp(zp.z/zp.w*.5+.5,0.,1.);
  float phi=asin(clamp(P.y,-1.,1.)), lam=atan(P.x,P.z), cph=max(cos(phi),1e-3); vec2 uv=vec2(lam/(2.*PI)+.5,.5-phi/PI);
  vec2 du=dFdx(uv),dv=dFdy(uv); if(abs(du.x)>.5)du.x-=sign(du.x); if(abs(dv.x)>.5)dv.x-=sign(dv.x);
  vec3 O=vec3(cos(lam),0.,-sin(lam)), N=vec3(-sin(phi)*sin(lam),cos(phi),-sin(phi)*cos(lam)); vec3 Oc=O*uM, Nc=N*uM;      // Osten und Norden, vom Auge gesehen
  vec3 rel=textureGrad(tRel,uv,du,dv).rgb; vec2 nn=(rel.rg*2.-1.)*1.05; vec3 nb=normalize(n+Oc*nn.x+Nc*nn.y);
  vec3 c=pow(textureGrad(tKarte,uv,du,dv).rgb,vec3(2.2));
  // Fettstift: jede Seite schraffiert ihr Gebiet
  float id=floor(texture(tId,uv).r*255.+.5); vec4 be=texture(tBes,vec2((id+.5)/64.,.5)); vec3 k=textureGrad(tSek,uv,du,dv).rgb; float land=smoothstep(.4,.6,k.g), rnd=k.r*42.5;
  vec2 q=vec2(lam*cph,phi)*57.2958; float korn=vn(uv*vec2(2900.,1450.))*.55+vn(uv*vec2(1300.,650.))*.45;
  float zi=(q.x*.62+q.y*.78)*(be.b>.4?-1.:1.)*vec2(1.,1.).x+(be.b>.4?q.x*1.24:0.)+vn(q*.45)*.50, st=abs(fract(zi*.92)-.5)*2., dk=.50+.26*vn(q*.35+floor(zi*.92)*3.1), hs=smoothstep(1.-dk,1.06-dk*.60,st);
  float druck=smoothstep(.22,.60,korn+hs*.42-.20)*hs; float saum=1.-smoothstep(4.,17.,rnd+vn(q*1.7)*5.);
  float satt=be.a*land*step(.5,id)*clamp(druck*(.55+.40*saum)+(.16+.30*korn)*saum,0.,.90); vec3 bf=pow(be.rgb,vec3(2.2)); c=mix(c,bf*(.75+.4*korn)*.9,satt);
  if(id>.5&&abs(id-uHov)<.5) c*=1.18;
  // Auswahl: weisser Fettstift, sofort da
  if(uWahl.w>.001){ vec3 C=uWahl.xyz; float a=acos(clamp(dot(P,C),-1.,1.)); if(a<.36){ float w=atan(dot(P,uWn),dot(P,uWo)); w=mod(PI*.72-w,2.*PI); float m=0.; for(int i=0;i<2;i++){ float s=w+float(i)*2.*PI; if(s>7.1) continue; float r=.168*(1.+.050*sin(s*2.+.7)+.030*sin(s*3.1)+.018*s-.05); float dd=abs(a-r)/(.0102+.0018*sin(s*5.+1.)); m=max(m,1.-smoothstep(.65,1.25,dd)); }
      m*=smoothstep(.10,.42,korn+.14); c=mix(c,vec3(.95,.92,.82),m*.95); } }
  c*=mix(.62,1.12,rel.b);
  float ab=smoothstep(.80,.83,vn(uv*vec2(210.,105.))*.5+vn(uv*vec2(900.,450.))*.3+vn(uv*vec2(22.,11.))*.28); c=mix(c,vec3(.13,.10,.075),ab*.75);
  float sch=mix(1.,schatten(n,.0030,.0008),.96), nv=max(-dot(n,d),0.);
  vec3 L=lampe(n,nb)*sch+rest(nb);
  float fi=vn(uv*vec2(70.,35.))*.6+vn(uv*vec2(330.,160.))*.4, fr=.045+.955*pow(1.-nv,5.);
  vec3 C=c*L*.92+glanz(reflect(d,normalize(mix(n,nb,.45))),fi*2.2+.6)*fr*(.55+.35*fi)*(1.-ab*.6)*mix(.35,1.,sch);
  aus=vec4(agx(C)*al,al); }`;
const OVS = `#version 300 es
precision highp float; layout(location=0) in vec3 aP; layout(location=1) in vec2 aS; layout(location=2) in vec3 aN; layout(location=3) in vec4 i0; layout(location=4) in vec4 i1; layout(location=5) in vec4 i2; layout(location=6) in vec4 iC; layout(location=7) in vec4 iD; layout(location=8) in vec4 iE;
uniform float uSk,uLicht; uniform mat4 uVPk,uLV; out vec3 vL,vN,vP; out float vA; flat out float vS; flat out vec4 vC,vD,vE;
void main(){ vec4 l=vec4(aP*uSk,1.); vec3 P=vec3(dot(i0,l),dot(i1,l),dot(i2,l)); vL=l.xyz; vP=P; vN=vec3(dot(i0.xyz,aN),dot(i1.xyz,aN),dot(i2.xyz,aN)); vA=aS.y; vS=aS.x*255.; vC=iC; vD=iD; vE=iE; gl_Position=(uLicht>.5?uLV:uVPk)*vec4(P,1.); }`;
/* Stoffe: 0 Lack, 1 Metall, 2 Gummi, 3 Zweitfarbe, 4 dunkel, 5 Licht, 6 Holz, 7 Fahne, 8 Faden, 9 Messing, 10 Glas, 11 Haut, 12 Glut
   vC Farbe und Fahnenmuster, vD Zustand, Hervorhebung, Muster, Feinheit, vE Zweitfarbe */
const OFS = `#version 300 es
precision highp float; precision highp sampler2D; precision highp sampler2DShadow;` + LICHT + `
in vec3 vL,vN,vP; in float vA; flat in float vS; flat in vec4 vC,vD,vE; uniform float uZeit; out vec4 aus;
float muster(vec3 p,float m){ if(m<.5) return 0.; if(m<1.5) return step(.5,fract(p.x*7.+p.z*.0)); if(m<2.5) return step(.0,p.z-.60)*step(p.z,.655)+step(.74,p.z)*step(p.z,.78); if(m<3.5) return step(.5,fract((p.x+p.z)*8.)); return smoothstep(.50,.54,vn(p.xz*9.+p.y*5.)*.65+vn(p.xz*21.)*.35); }
void main(){
  vec3 n=normalize(vN); vec3 d=normalize(vP-uAuge); if(dot(n,d)>.12&&vS<6.5||(vS>6.5&&vS<7.5&&dot(n,d)>0.)) n=-n; float s=floor(vS+.5), F=max(vD.w,1.); vec3 q=vL*F;
  float ko=vn(q.xy*38.+q.z*21.), fe=vn(q.xz*90.+q.y*70.), gb=vn(q.xz*9.+q.y*6.), f2=vn(q.xy*210.+q.z*150.);
  vec3 f=vC.rgb,g2=vE.rgb; vec3 c=f; float me=0., gl=.55, ra=1.4, em=0.; vec3 ec=vec3(0.);
  if(s==0.){ c=mix(f,g2,muster(vL,vD.z)); } else if(s==1.){ c=vec3(.33,.30,.27)*(.55+.5*ko); me=.85; ra=1.3; } else if(s==2.){ c=vec3(.030,.027,.024)*(.7+.7*ko); gl=.15; ra=3.4; } else if(s==3.) c=g2; else if(s==4.){ c=vec3(.022,.020,.018); gl=.5; }
  else if(s==5.){ c=vec3(.30,.20,.10); ec=vec3(1.,.50,.13); em=1.; gl=1.; ra=.6; } else if(s==6.) c=vec3(.26,.145,.065)*(.7+.6*ko); else if(s==9.){ c=vec3(.60,.36,.12)*(.6+.5*ko); me=.9; ra=1.1; } else if(s==10.){ c=vec3(.03,.07,.07); gl=1.6; ra=.4; } else if(s==11.){ c=vec3(.42,.21,.12); gl=.35; ra=2.4; } else if(s==12.){ c=vec3(.2,.05,.02); ec=vec3(1.,.20,.03); em=.8+.2*sin(uZeit*3.); }
  if(s==0.||s==3.){ c*=.80+.34*gb; float ch=smoothstep(.66,.71,ko*.50+fe*.32+gb*.22); vec3 ro=mix(vec3(.10,.040,.018),vec3(.24,.10,.040),f2); c=mix(c,ro,ch*.85); float bl=smoothstep(.76,.80,ko*.50+fe*.32+gb*.22); c=mix(c,vec3(.30,.27,.24),bl); me=bl*.7; float la=smoothstep(.62,.80,vn(vec2(q.x*40.+q.y*33.,q.z*4.)))*.35; c=mix(c,ro*.8,la*(1.-ch)); gl=.60-.35*gb; }
  if(s==7.){ vec2 u=vec2(vL.x/.95,(vL.z-.52)/.48); float m=0.; if(vC.a>1.5&&vC.a<2.5) m=step(.5,fract((u.x*1.9+u.y)*1.25)); else if(vC.a>2.5&&vC.a<3.5) m=1.-smoothstep(.20,.23,length((u-vec2(.45,.5))*vec2(1.9,1.))); else if(vC.a>.5&&vC.a<1.5) m=step(.36,u.y)*step(u.y,.64);
    c=mix(f,vC.a>2.5&&vC.a<3.5?vec3(.62,.60,.50):vC.a<1.5?vec3(.62,.55,.40):f*.16,m*step(.5,vC.a)*step(vC.a,3.5)); c*=.82+.22*fe; gl=.05; ra=4.; }
  if(s==8.){ c=f*(.55+.65*vn(vec2(dot(vL,vec3(900.,700.,800.)),1.))); gl=.04; ra=4.; }
  if(vD.x>.5&&vD.x<1.5&&s!=7.&&s!=8.){ float mas=.5+.5*sin((vL.y*34.+vL.z*22.+vn(vL.xz*vec2(3.,16.))*5.)); c=mix(vec3(.40,.245,.115),vec3(.62,.43,.235),mas)*(.82+.25*fe); if(s==2.||s==1.) c*=.80; me=0.; gl=.10; ra=3.; em=0.; }
  if(vD.x>1.5&&vD.x<2.5&&s!=7.&&s!=8.){ float ru=smoothstep(.25,.75,ko*.6+gb*.6); c=mix(c,vec3(.012,.010,.009),.55+.4*ru); gl*=.4; em=0.; }
  if(vD.x>3.5){ c=f; me=0.; gl=.02; ra=4.; em=0.; }
  c*=1.+.35*vD.y; vec3 lz=normalize(uLP-vP); float LF=uKugel>.5?smoothstep(-.03,.16,dot(normalize(vP),lz)):1.;
  vec3 nn=normalize(n+(vec3(ko,fe,f2)-.5)*(s<.5||s==3.?.10:.05)); float sc=schatten(vP+n*(uKugel>.5?.0022:.004),uKugel>.5?.0013:.0040,uKugel>.5?.0006:.0012)*LF; float ao=s>6.5&&s<8.5?1.:vA; vec3 up=uKugel>.5?normalize(vP):vec3(0.,0.,1.), bo=lampe(vP,up)*LF*vec3(.36,.24,.13)*(.55-.45*dot(nn,up));      // Licht, das der helle Boden zurueckwirft
  vec3 L=lampe(vP,nn)*sc*mix(1.,ao,.45)+rest(nn)*ao+bo*mix(1.,ao,.6); if(s==7.) L=(lampe(vP,nn)+lampe(vP,-nn)*.52)*mix(sc,1.,.18)+.55*(rest(nn)+rest(-nn))+bo;      // Stoff laesst Licht durch
  float nv=max(-dot(n,d),0.), fr=.045+.955*pow(1.-nv,5.); vec3 r=reflect(d,nn); vec3 g=glanz(r,ra)*mix(.30,1.,sc)*ao*ao; vec3 h=normalize(lz-d); float sp=pow(max(dot(nn,h),0.),me>.4?60.:36.)*sc*(me>.4?1.6:.35*gl); g+=lampe(vP,lz)*sp;
  vec3 C=c*L*(1.-me*.75)+g*mix(vec3(fr*gl),c*1.15,me)+ec*em*1.25; aus=vec4(agx(C),1.); }`;
const SFS = `#version 300 es
precision lowp float; void main(){}`;
const BVS = `#version 300 es
precision highp float; in vec2 p; uniform vec3 uO,uE,uN; uniform vec2 uB; uniform mat4 uVPk; uniform float uKugel; out vec2 q; void main(){ q=p; vec3 P=uO+uE*p.x*uB.x+uN*p.y*uB.y; if(uKugel>.5) P=normalize(P)*1.0012; gl_Position=uVPk*vec4(P,1.); }`;
const BFS = `#version 300 es
precision highp float; in vec2 q; uniform float uSt; out vec4 o; void main(){ float k=pow(max(1.-length(q),0.),1.4)*uSt; o=vec4(vec3(1.-k),1.); }`;
const vek = (lon, lat) => { const a = lon * RAD, b = lat * RAD; return [Math.cos(b) * Math.sin(a), Math.sin(b), Math.cos(b) * Math.cos(a)]; };
const kreuz = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]], nor = v => { const l = Math.hypot(...v) || 1; return v.map(x => x / l); }, skal = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const mm_ = (a, b) => { const o = new Float32Array(16); for (let c = 0; c < 4; c++) for (let r = 0; r < 4; r++) for (let k = 0; k < 4; k++) o[c * 4 + r] += a[k * 4 + r] * b[c * 4 + k]; return o; };
const lin = f => f.map(x => Math.pow(x / 255, 2.2));
const drehXkl = w => { const c = Math.cos(w), s = Math.sin(w); return [1, 0, 0, 0, 0, c, -s, 0, 0, s, c, 0]; };
const m34 = (T, A) => { const o = []; for (let r = 0; r < 3; r++) { const a = T[r]; for (let c = 0; c < 4; c++) o.push(a[0] * A[c] + a[1] * A[4 + c] + a[2] * A[8 + c] + (c === 3 ? a[3] : 0)); } return o; };
const zeilen = o => [o.slice(0, 4), o.slice(4, 8), o.slice(8, 12)], EINS = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0];
const drehY = w => { const c = Math.cos(w), s = Math.sin(w); return [c, 0, s, 0, 0, 1, 0, 0, -s, 0, c, 0]; }, ort = (x, y, z) => [1, 0, 0, x, 0, 1, 0, y, 0, 0, 1, z], drehZ = w => { const c = Math.cos(w), s = Math.sin(w); return [c, -s, 0, 0, s, c, 0, 0, 0, 0, 1, 0]; }, spiegelY = [1, 0, 0, 0, 0, -1, 0, 0, 0, 0, 1, 0];
const mal = (...l) => l.reduce((a, b) => m34(zeilen(a), b));

class Kugel {
  constructor(kern) {
    this.k = kern; const g = this.g = kern.g; this.pK = kern.bau(KVS, KFS); this.pO = kern.bau(OVS, OFS); this.pS = kern.bau(OVS, SFS); this.pB = kern.bau(BVS, BFS); this.T = {};
    ["tKarte", "tRel", "tSek", "tId", "tBes", "tRest", "tUmg", "tSch", "tRestB", "tUmgB"].forEach(n => this.T[n] = kern.schwarz);
    const S = this.SG = 2048, t = this.T.tSch = g.createTexture(); g.activeTexture(g.TEXTURE7); g.bindTexture(g.TEXTURE_2D, t); g.texImage2D(g.TEXTURE_2D, 0, g.DEPTH_COMPONENT24, S, S, 0, g.DEPTH_COMPONENT, g.UNSIGNED_INT, null);
    for (const [a, b] of [[g.TEXTURE_MIN_FILTER, g.LINEAR], [g.TEXTURE_MAG_FILTER, g.LINEAR], [g.TEXTURE_WRAP_S, g.CLAMP_TO_EDGE], [g.TEXTURE_WRAP_T, g.CLAMP_TO_EDGE], [g.TEXTURE_COMPARE_MODE, g.COMPARE_REF_TO_TEXTURE], [g.TEXTURE_COMPARE_FUNC, g.LEQUAL]]) g.texParameteri(g.TEXTURE_2D, a, b);
    this.fb = g.createFramebuffer(); g.bindFramebuffer(g.FRAMEBUFFER, this.fb); g.framebufferTexture2D(g.FRAMEBUFFER, g.DEPTH_ATTACHMENT, g.TEXTURE_2D, t, 0); g.drawBuffers([g.NONE]); g.readBuffer(g.NONE); g.bindFramebuffer(g.FRAMEBUFFER, null);
    this.vK = kern.feld(this.pK, [["p", 2, [-1, -1, 1, -1, -1, 1, 1, -1, 1, 1, -1, 1]]]); { const v = [], n = 10; for (let j = 0; j < n; j++) for (let i = 0; i < n; i++) for (const [a, b] of [[0, 0], [1, 0], [0, 1], [1, 0], [1, 1], [0, 1]]) v.push((i + a) / n * 2 - 1, (j + b) / n * 2 - 1); this.nB = v.length / 2; this.vB = kern.feld(this.pB, [["p", 2, v]]); }
    this.s = { lon: 2, lat: 9, roll: 0 }; this.modelle = {}; this.fahnen = []; this.nadeln = []; this.figuren = new Map(); this.wahl = 0; this.hov = 0; this.hovF = null; this.faden = null; this.t = 0; this.bereit = false; this.wach = 0;
  }
  /* Wo der Globus steht und wer davor schaut */
  stelleAuf(G, R, auge, lampe) {
    const z = V.norm(V.minus(auge, G)), x = V.norm(V.kreuz([0, 0, 1], z)), y = V.kreuz(z, x); this.G = G; this.R = R; this.E = [x, y, z]; this.modell4 = new Float32Array([...V.mal(x, R), 0, ...V.mal(y, R), 0, ...V.mal(z, R), 0, ...G, 1]);
    this.L = this.L || null; const zu = p => { const d = V.minus(p, G); return this.E.map(e => V.punkt(e, d) / R); }; this.lampeK = this.licht(zu(lampe.ort), zu(lampe.ziel), lampe.kraft / (R * R), lampe.winkel, 47, 1.2, 6.5);
  }
  licht(o, ziel, kraft, winkel, weite, nah, fern) { const n = V.norm(V.minus(o, ziel)), x = V.norm(V.kreuz(Math.abs(n[1]) > .95 ? [1, 0, 0] : [0, 1, 0], n)), y = V.kreuz(n, x), f = 1 / Math.tan(weite / 2 * RAD), M = [x[0], y[0], n[0], 0, x[1], y[1], n[1], 0, x[2], y[2], n[2], 0, -V.punkt(x, o), -V.punkt(y, o), -V.punkt(n, o), 1], P = [f, 0, 0, 0, 0, f, 0, 0, 0, 0, -(fern + nah) / (fern - nah), -1, 0, 0, -2 * nah * fern / (fern - nah), 0]; return { o, r: V.mal(n, -1), k: kraft, lk: [Math.cos(winkel / 2 * RAD), Math.cos(winkel / 2 * RAD * .55)], LV: V.mm(P, M) }; }
  puf(a, art) { const g = this.g, b = g.createBuffer(); g.bindBuffer(art || g.ARRAY_BUFFER, b); g.bufferData(art || g.ARRAY_BUFFER, a, g.STATIC_DRAW); return b; }
  modell(n, daten, idx, fl) {
    const g = this.g, m = { a: g.createVertexArray(), n: idx.length, i: g.createBuffer(), sk: fl ? 1 : 1 / 16384, inst: 0 }; g.bindVertexArray(m.a); m.v = this.puf(daten); m.x = this.puf(idx, g.ELEMENT_ARRAY_BUFFER);
    if (fl) { g.vertexAttribPointer(0, 3, g.FLOAT, false, 32, 0); g.vertexAttribPointer(1, 2, g.FLOAT, false, 32, 12); g.vertexAttribPointer(2, 3, g.FLOAT, false, 32, 20); } else { g.vertexAttribPointer(0, 3, g.SHORT, false, 12, 0); g.vertexAttribPointer(1, 2, g.UNSIGNED_BYTE, true, 12, 6); g.vertexAttribPointer(2, 3, g.BYTE, true, 12, 8); }
    for (let k = 0; k < 3; k++) g.enableVertexAttribArray(k); g.bindBuffer(g.ARRAY_BUFFER, m.i); for (let k = 0; k < 6; k++) { g.enableVertexAttribArray(3 + k); g.vertexAttribPointer(3 + k, 4, g.FLOAT, false, 96, k * 16); g.vertexAttribDivisor(3 + k, 1); } g.bindVertexArray(null); this.modelle[n] = m; return m;
  }
  setze(n, bild, min, roh) { const g = this.g; let t = this.T[n]; if (t === this.k.schwarz) t = this.T[n] = g.createTexture(); g.activeTexture(g.TEXTURE15); g.bindTexture(g.TEXTURE_2D, t); if (roh) g.texImage2D(g.TEXTURE_2D, 0, g.RGBA, 64, 1, 0, g.RGBA, g.UNSIGNED_BYTE, roh); else g.texImage2D(g.TEXTURE_2D, 0, g.RGB, g.RGB, g.UNSIGNED_BYTE, bild); if (min === g.LINEAR_MIPMAP_LINEAR) { g.generateMipmap(g.TEXTURE_2D); if (this.k.aniso) g.texParameteri(g.TEXTURE_2D, this.k.aniso.TEXTURE_MAX_ANISOTROPY_EXT, 8); } g.texParameteri(g.TEXTURE_2D, g.TEXTURE_MIN_FILTER, min); g.texParameteri(g.TEXTURE_2D, g.TEXTURE_MAG_FILTER, min === g.NEAREST ? g.NEAREST : g.LINEAR); g.texParameteri(g.TEXTURE_2D, g.TEXTURE_WRAP_S, /tBes/.test(n) ? g.CLAMP_TO_EDGE : g.REPEAT); g.texParameteri(g.TEXTURE_2D, g.TEXTURE_WRAP_T, g.CLAMP_TO_EDGE); }
  async laden(w, gr, melde) {
    const g = this.g, M = g.LINEAR_MIPMAP_LINEAR, l = [["tKarte", `lage_${gr}.webp`, M], ["tRel", `lagerel_${gr}.webp`, M], ["tSek", "sektor.png", M], ["tId", "id.png", g.NEAREST], ["tRest", "rest.png", g.LINEAR], ["tUmg", "umg.webp", M], ["tRestB", "restb.png", g.LINEAR], ["tUmgB", "umgb.webp", M]], hin = () => melde && melde();
    const holen = async d => { const r = await fetch(w + d); if (!r.ok) throw new Error(d + " fehlt"); return r; };
    const [gren, fi] = await Promise.all([holen("grenzen.json").then(r => r.json()).then(j => (hin(), j)), holen("figuren5.json").then(r => r.json()).then(j => { const s = atob(j.d), a = new Uint8Array(s.length); for (let i = 0; i < s.length; i++) a[i] = s.charCodeAt(i); hin(); return a.buffer; }), ...l.map(async ([n, d, f]) => { const b = await this.k.bild(w + d); this.setze(n, b, f); if (n === "tId") { const c = document.createElement("canvas"); c.width = 1024; c.height = 512; const x = c.getContext("2d", { willReadFrequently: true }); x.imageSmoothingEnabled = false; x.drawImage(b, 0, 0, 1024, 512); this.id = x.getImageData(0, 0, 1024, 512).data; } b.close && b.close(); hin(); })]);
    this.grenzen = gren; const n = new DataView(fi).getUint32(0, true), kopf = JSON.parse(new TextDecoder().decode(new Uint8Array(fi, 4, n))), st = 4 + n; for (const e of kopf) this.modell(e.n, new Uint8Array(fi, st + e.o, e.v * 12), new Uint16Array(fi.slice(st + e.o + e.v * 12, st + e.o + e.v * 12 + e.i * 2))); this.kleinteile(); this.bereit = true; if (this.wartet) this.lage(this.wartet, true);
  }
  kleinteile() {                                 // Nadel mit Kugelkopf und Faehnchen, Hoehe 1 entlang +Z
    const rund = (V, I, r0, r1, z0, z1, s, n = 8) => { const b = V.length / 8; for (let k = 0; k <= n; k++) { const a = k / n * 6.28318, c = Math.cos(a), d = Math.sin(a); V.push(c * r0, d * r0, z0, s / 255, 1, c, d, 0, c * r1, d * r1, z1, s / 255, 1, c, d, 0); } for (let k = 0; k < n; k++) { const q = b + k * 2; I.push(q, q + 2, q + 1, q + 1, q + 2, q + 3); } };
    const kugel = (V, I, z, r, s) => { const b = V.length / 8, A = 16, B = 10; for (let j = 0; j <= B; j++) for (let i = 0; i <= A; i++) { const a = i / A * 6.28318, t = j / B * Math.PI, x = Math.sin(t) * Math.cos(a), y = Math.sin(t) * Math.sin(a), c = Math.cos(t); V.push(x * r, y * r, z + c * r, s / 255, 1, x, y, c); } for (let j = 0; j < B; j++) for (let i = 0; i < A; i++) { const q = b + j * (A + 1) + i; I.push(q, q + A + 1, q + 1, q + 1, q + A + 1, q + A + 2); } };
    let V = [], I = []; rund(V, I, .030, .045, -.15, .92, 1); kugel(V, I, 1, .30, 0); this.modell("nadel", new Float32Array(V), new Uint16Array(I), 1);
    V = []; I = []; rund(V, I, .020, .026, -.12, 1.06, 1); kugel(V, I, 1.07, .055, 1); { const b = V.length / 8, A = 12, y = u => .085 * Math.sin(u * 4.4) * u, dy = u => .085 * (Math.sin(u * 4.4) + 4.4 * u * Math.cos(u * 4.4)); for (let i = 0; i <= A; i++) for (let j = 0; j < 2; j++) { const u = i / A, n = nor([dy(u) / .95, -1, 0]); V.push(u * .95 + .02, y(u), j ? 1 : .52, 7 / 255, 1, -n[0] * -1, n[1], 0); } for (let i = 0; i < A; i++) { const q = b + i * 2; I.push(q, q + 2, q + 1, q + 1, q + 2, q + 3); } } this.modell("fahne", new Float32Array(V), new Uint16Array(I), 1);
  }
  lage(l, sofort) {
    if (!this.bereit) { this.wartet = l; return; } this.L = l; 
    const alt = new Map(this.fahnen.map(f => [f.i, f])); this.fahnen = l.fahnen.map(f => { const a = alt.get(f.i); return a && a.art === f.art ? a : { ...f, v: vek(f.lon, f.lat), da: sofort ? 1 : -.35, dreh: ((f.i * 37) % 17 - 8) * RAD * 1.6 }; });
    const neu = this.kette(l.bes), kenn = JSON.stringify(neu); if (kenn !== this.kenn) { this.kenn = kenn; this.neueFront = neu; this.fT = sofort ? 9 : 0; if (sofort) this.frontBauen(1); }
    const ids = new Set(); for (const e of l.einheiten) { ids.add(e.id); const v = vek(e.lon, e.lat), a = this.figuren.get(e.id); if (a) { if (skal(a.nach, v) < .99999 || a.dr2 !== e.dreh) { a.von = this.wo(a); a.nach = v; a.dr1 = this.kurs(a); a.dr2 = e.dreh; a.zt = 0; } a.e = e; } else this.figuren.set(e.id, { e, von: v, nach: v, dr1: e.dreh, dr2: e.dreh, zt: 9, da: sofort ? 1 : -.2, kipp: e.stand === 2 ? 1 : 0 }); }
    for (const [i, a] of this.figuren) a.fort = !ids.has(i);
  }
  kette(bes) {                                   // Grenzstuecke zwischen Werften und Gegnern zu Linien verbinden
    const S = []; for (const k in this.grenzen) { const [a, b] = k.split("-").map(Number), x = bes(a), y = bes(b); if ((x === "W" && /[KC]/.test(y)) || (y === "W" && /[KC]/.test(x))) S.push(this.grenzen[k].map(p => [...p])); }
    const nah = (p, q) => Math.hypot((p[0] - q[0]) * Math.cos(p[1] * RAD), p[1] - q[1]) < 2.4, R = [];
    while (S.length) { let L = S.pop(), g = true; while (g) { g = false; for (let i = 0; i < S.length; i++) { const s = S[i], a = L[0], b = L[L.length - 1]; let n = null; if (nah(b, s[0])) n = [...L, ...s.slice(1)]; else if (nah(b, s[s.length - 1])) n = [...L, ...s.reverse().slice(1)]; else if (nah(a, s[s.length - 1])) n = [...s, ...L.slice(1)]; else if (nah(a, s[0])) n = [...s.reverse(), ...L.slice(1)]; if (n) { L = n; S.splice(i, 1); g = true; break; } } } R.push(L); } return R;
  }
  frontBauen(voll) {
    const g = this.g, V = [], I = [], N = []; let lg = 0; for (const L of this.neueFront) { let v = null; L.forEach((p, k) => { const q = vek(p[0], p[1]), h = q.map(x => x * 1.046); if (v) { const n = 9; let a = V.length / 8; for (let i = 0; i <= n; i++) { const t = i / n, r = 1.046 - .013 * Math.sin(t * Math.PI), P = nor(v.map((x, j) => x * (1 - t) + h[j] * t)).map(x => x * r), T = nor(h.map((x, j) => x - v[j])), U = nor(P), W = kreuz(T, U); for (let m = 0; m < 6; m++) { const c = Math.cos(m * 1.0472), s = Math.sin(m * 1.0472), e = U.map((x, j) => x * c + W[j] * s); V.push(...P.map((x, j) => x + e[j] * .0046), 8 / 255, 1, ...e); } } for (let i = 0; i < n; i++) for (let m = 0; m < 6; m++) { const o = a + i * 6 + m, o2 = a + i * 6 + (m + 1) % 6; I.push(o, o2, o + 6, o2, o2 + 6, o + 6); } lg += n * 36; } N.push({ v: q, bei: lg, da: voll ? 1 : -9 }); v = h; }); }
    if (this.faden) { g.deleteVertexArray(this.faden.a); g.deleteBuffer(this.faden.v); g.deleteBuffer(this.faden.x); g.deleteBuffer(this.faden.i); } this.faden = I.length ? this.modell("faden", new Float32Array(V), new Uint16Array(I), 1) : null; this.nadeln = N; this.fz = voll ? 1 : 0;
  }
  wo(a) { const t = weich(a.zt / 1.5), w = Math.acos(Math.max(-1, Math.min(1, skal(a.von, a.nach)))); if (w < 1e-4 || t >= 1) return a.nach; if (t <= 0) return a.von; const x = Math.sin((1 - t) * w) / Math.sin(w), y = Math.sin(t * w) / Math.sin(w); return a.von.map((v, i) => v * x + a.nach[i] * y); }
  kurs(a) { return a.dr1 + ((a.dr2 - a.dr1 + 540) % 360 - 180) * weich(a.zt / 1.5); }
  matrix() { const s = this.s, k = RAD, a = s.lon * k, b = s.lat * k, r = s.roll * k, ca = Math.cos(a), sa = Math.sin(a), cb = Math.cos(b), sb = Math.sin(b), cr = Math.cos(r), sr = Math.sin(r); return [[cr * ca - sr * sb * sa, -sr * ca - cr * sb * sa, cb * sa], [sr * cb, cr * cb, sb], [-cr * sa - sr * sb * ca, sr * sa - cr * sb * ca, cb * ca]]; }
  cam(P) { const m = this.m; return [m[0][0] * P[0] + m[1][0] * P[1] + m[2][0] * P[2], m[0][1] * P[0] + m[1][1] * P[1] + m[2][1] * P[2], m[0][2] * P[0] + m[1][2] * P[1] + m[2][2] * P[2]]; }
  besitz(m) { const a = new Uint8Array(256); for (let i = 0; i < 64; i++) { const f = m[i] || [0, 0, 0, 0]; a.set([f[0], f[1], f[2], Math.round(f[3] * 255)], i * 4); } this.setze("tBes", null, this.g.NEAREST, a); }
  /* Rahmen auf der Kugel: X nach vorn, Y links, Z nach aussen, in Kameraachsen gedreht */
  rahmen(v, gr, dreh, hoch = 0, roll = 0, kipp = 0) {
    const U = v, O = V.norm(V.kreuz([0, 1, 0], U)), N = V.kreuz(U, O), c = Math.cos(dreh), s = Math.sin(dreh); let X = O.map((x, i) => x * c + N[i] * s), Y = N.map((x, i) => x * c - O[i] * s), Z = U;
    if (kipp) { const q = Math.cos(kipp), w = Math.sin(kipp), z = Z, y = Y; Z = z.map((x, i) => x * q + y[i] * w); Y = y.map((x, i) => x * q - z[i] * w); } if (roll) { const q = Math.cos(roll), w = Math.sin(roll), z = Z, y = Y; Z = z.map((x, i) => x * q - y[i] * w); Y = y.map((x, i) => x * q + z[i] * w); }
    X = this.cam(X); Y = this.cam(Y); Z = this.cam(Z); const P = this.cam(U.map(x => x * (1 + hoch))); return [0, 1, 2].map(i => [X[i] * gr, Y[i] * gr, Z[i] * gr, P[i]]);
  }
  /* Von vorn saehe man nur Daecher. Darum lehnt sich die Hoehe zum oberen Bildrand, die Fuesse bleiben stehen: so sieht man Beine und Seiten. */
  /* Fahrzeuge machen dem Mech Platz, damit nie eins unter seinen Fuessen steht */
  platzMachen(v) { const M = this.mech; if (!M || !M.an) return v; const c = klemm(skal(v, M.v), -1, 1), w = Math.acos(c), r = .165; if (w >= r) return v; let d = v.map((x, i) => x - M.v[i] * c); if (Math.hypot(...d) < 1e-3) d = V.kreuz([0, 1, 0], M.v); d = V.norm(d); return M.v.map((x, i) => x * Math.cos(r) + d[i] * Math.sin(r)); }
  lehnen(T, k) { const gr = Math.hypot(T[0][2], T[1][2], T[2][2]) || 1, n = T.map(z => z[2] / gr), w = k * klemm(n[2], 0, 1) * gr; let u = [-n[0] * n[1], 1 - n[1] * n[1], -n[2] * n[1]]; const l = Math.hypot(...u) || 1; return T.map((z, i) => [z[0], z[1], z[2] + u[i] / l * w, z[3]]); }
  schieb(A, T, f, art, stand, hell, muster = 0, fein = 1, f2 = null) { A.push(...T[0], ...T[1], ...T[2], f[0], f[1], f[2], art, stand, hell, muster, fein, ...(f2 || f.map(x => x * .42 + .02)), 0); }
  /* Der Mech aus seinen Teilen. m: Bauart und Farben, gang: Schrittphase (0 steht), tempo 0..1 */
  mechTeile(R, T, m, gang, tempo, hell, fein) {
    const f = lin(m.f1), z = lin(m.f2), S = (n, A, mu) => { const o = m34(T, A); this.schieb(R[n] = R[n] || [], zeilen(o), f, 0, 3, hell, mu ? m.muster : 0, fein, z); };
    const wieg = tempo * Math.sin(gang * 2) * .012, neig = tempo * Math.sin(gang) * .035, tief = tempo * (m.beine === 0 ? .052 : .012), K = mal(ort(0, 0, [0, -.128, -.035][m.beine] + wieg - tief), drehXkl(neig)), teil = n => S(n, K, 1);
    teil("m_rumpf"); teil("m_mast"); teil("m_bug" + m.bug); teil("m_auf" + m.auf); teil("m_seite" + m.seite);
    { const o = m34(T, mal(K, ort(-.335, 0, .735), drehZ(Math.PI), [.17, 0, 0, 0, 0, .17, 0, 0, 0, 0, .17, 0])); this.schieb(R.fahne, zeilen(o), lin(m.ff), m.fm, 0, 0, 0, 1); }
    if (m.beine === 2) { S("m_ketten", EINS); return; }
    const bein = (hx, hy, hz, w, l1, l2, fh, fz, phase, sp, na) => {           // Zwei-Gelenk-Bein, der Fuss folgt einer Schrittkurve
      const p = ((phase % 6.2832) + 6.2832) % 6.2832 / 6.2832, st = p < .60 ? 1 - p / .60 * 2 : -1 + (p - .60) / .40 * 2, he = p < .60 ? 0 : Math.sin((p - .60) / .40 * Math.PI), zx = fz + st * na * tempo, zy = fh + he * .055 * tempo; const dz = hz + wieg - zy, dx = zx, D = Math.min(l1 + l2 - .002, Math.hypot(dx, dz)), g = Math.atan2(dx, dz), b = Math.acos(klemm((l1 * l1 + D * D - l2 * l2) / (2 * l1 * D), -1, 1)), a1 = g + b, kx = Math.sin(a1) * l1, kz = -Math.cos(a1) * l1, a2 = Math.atan2(dx - kx, dz + kz);
      const B = mal(sp ? spiegelY : EINS, ort(hx, hy, hz + wieg), w ? drehZ(w) : EINS); return [mal(B, drehY(-a1)), mal(B, ort(kx, 0, kz), drehY(-a2)), mal(sp ? spiegelY : EINS, ort(hx, hy, 0), w ? drehZ(w) : EINS, ort(zx, 0, zy))]; };
    if (m.beine === 0) for (const s of [0, 1]) { const [a, b, c] = bein(-.02, .165, .455 - tief, 0, .215, .205, .046, s ? -.035 : .045, gang + (s ? Math.PI : 0), s, .165); S("m_schenkel", a); S("m_wade", b); S("m_fuss", c); }
    else for (let i = 0; i < 4; i++) { const v = i < 2, s = i % 2, [a, b, c] = bein(v ? .20 : -.24, .13, .347, v ? .55 : Math.PI - .55, .200, .190, .048, .165, gang + (i === 0 || i === 3 ? 0 : Math.PI), s, v ? .07 : -.07); S("m_schenkel4", a); S("m_wade4", b); S("m_fuss4", c); }
  }
  licht_(p, L, rest, umg, mx, kugel, auge, welt) { const g = this.g, u = p.u, k = this.k; k.tex(5, rest, u.tRest); k.tex(6, umg, u.tUmg); k.tex(7, this.T.tSch, u.tSch); g.uniformMatrix4fv(u.uLV, false, L.LV); if (u.uWelt) g.uniformMatrix3fv(u.uWelt, false, welt); g.uniform3f(u.uLP, ...L.o); g.uniform3f(u.uLR, ...L.r); g.uniform3f(u.uLI, L.k, L.k * .80, L.k * .54); g.uniform2f(u.uLK, ...L.lk); g.uniform2f(u.uMax, ...mx); if (u.uHell) g.uniform1f(u.uHell, k.hell); if (u.uKugel) g.uniform1f(u.uKugel, kugel); g.uniform3f(u.uAuge, ...auge); }
  schattenbild(R, L) { const g = this.g; g.bindFramebuffer(g.FRAMEBUFFER, this.fb); g.viewport(0, 0, this.SG, this.SG); g.enable(g.DEPTH_TEST); g.depthMask(true); g.depthFunc(g.LEQUAL); g.disable(g.BLEND); g.clearDepth(1); g.clear(g.DEPTH_BUFFER_BIT); g.colorMask(false, false, false, false); g.activeTexture(g.TEXTURE7); g.bindTexture(g.TEXTURE_2D, null); g.useProgram(this.pS.p); g.uniform1f(this.pS.u.uLicht, 1); g.uniformMatrix4fv(this.pS.u.uLV, false, L.LV); this.zeichne(this.pS, R); g.colorMask(true, true, true, true); g.bindFramebuffer(g.FRAMEBUFFER, null); g.viewport(0, 0, this.k.c.width, this.k.c.height); }
  hinein(R) { const g = this.g; for (const n in R) { const mo = this.modelle[n]; if (!mo) continue; mo.inst = R[n].length / 24; if (mo.inst) { g.bindBuffer(g.ARRAY_BUFFER, mo.i); g.bufferData(g.ARRAY_BUFFER, new Float32Array(R[n]), g.DYNAMIC_DRAW); } } }
  zeichne(p, R) { const g = this.g; g.disable(g.CULL_FACE); for (const n in R) { const mo = this.modelle[n]; if (!mo || !mo.inst || !R[n].length) continue; g.uniform1f(p.u.uSk, mo.sk); g.bindVertexArray(mo.a); g.drawElementsInstanced(g.TRIANGLES, n === "faden" ? Math.floor(mo.n * this.fz / 36) * 36 : mo.n, g.UNSIGNED_SHORT, 0, mo.inst); } g.bindVertexArray(null); }
  /* Was sich bewegt: Faden, Fahnen, Figuren */
  schritt(dt) {
    if (!this.bereit || !this.L) return; this.t += dt; const farbe = this.L.farbe, R = this.R_ = { kopf: [], nadel: [], fahne: [], faden: [] }; this.m = this.matrix();
    if (this.fT < 9 && this.neueFront) { this.fT += dt; if (this.fT < .55 && this.faden) { this.fz = 1 - this.fT / .55; for (const n of this.nadeln) n.da -= dt * 3; } else { if (!this.gelegt) { this.frontBauen(0); this.gelegt = 1; this.fL = 0; } this.fL += dt / 1.8; this.fz = weich(this.fL); for (const n of this.nadeln) if (this.fz * (this.faden ? this.faden.n : 1) >= n.bei - 40) n.da = Math.max(n.da, -.12) + dt * 4.5; if (this.fL > 1.4) { this.fT = 9; this.gelegt = 0; } } }
    for (const f of this.fahnen) { if (f.da < 1) f.da = Math.min(1, f.da + dt * 2.6); if (f.da <= 0) continue; const h = 1 - f.da, an = f.i === this.hov || f.i === this.wahl; f.an = (f.an || 0) + ((an ? 1 : 0) - (f.an || 0)) * Math.min(1, dt * 12); this.schieb(R.fahne, this.rahmen(f.v, (f.gross ? .150 : .108) * (1 + .22 * f.an), f.dreh, h * h * .35, 0, .72), lin(farbe[f.art]), { W: 1, K: 2, C: 3 }[f.art] || 0, 0, f.an * .5); }
    for (const n of this.nadeln) if (n.da > 0) { const h = Math.max(0, 1 - n.da); this.schieb(R.nadel, this.rahmen(n.v, .049 * Math.min(1, n.da + .4), 0, h * h * .3 - .004, 0, .10), [.46, .012, .008], 9, 0, 0); }
    if (this.faden && this.fz > 0) { const M = this.m; this.schieb(R.faden, [[M[0][0], M[1][0], M[2][0], 0], [M[0][1], M[1][1], M[2][1], 0], [M[0][2], M[1][2], M[2][2], 0]], [.42, .010, .007], 8, 0, 0); }
    const fl = this.flecke = []; for (const [i, a] of this.figuren) { if (a.fort) { a.da -= dt * 2.2; if (a.da < 0) { this.figuren.delete(i); continue; } } else if (a.da < 1) a.da = Math.min(1, a.da + dt * 2.2); if (a.zt < 1.6) a.zt += dt; const zk = a.e.stand === 2 ? 1 : 0; a.kipp += (zk - a.kipp) * Math.min(1, dt * 5); if (a.da <= 0) continue; const v = this.platzMachen(this.wo(a)), t = Math.min(1, a.zt / 1.5), hb = (a.zt < 1.5 ? Math.sin(t * Math.PI) * .085 : 0) + (1 - a.da) * (1 - a.da) * .4, gr = .150; a.an = (a.an || 0) + ((this.hovF === i ? 1 : 0) - (a.an || 0)) * Math.min(1, dt * 12); const T = this.rahmen(v, gr, this.kurs(a) * RAD, hb - .0032 + a.kipp * .040 + a.an * .012, a.kipp * 1.42), S = a.kipp > .02 ? T : this.lehnen(T, .42); this.schieb(R[a.e.typ] = R[a.e.typ] || [], S, lin(a.e.farbe || farbe[a.e.f]), 5, a.e.stand, a.an); a.P = [T[0][3], T[1][3], T[2][3]]; fl.push([v, this.kurs(a) * RAD, Math.max(0, 1 - hb * 9) * .80, gr * .74, gr * .54]); }
    // Mech, seine Spur und der Weg vor ihm
    const M = this.mech; if (M && M.an) { const gr = M.gross || .34, T = this.lehnen(this.rahmen(M.v, gr, M.dreh, -.004 + (this.hovF === "mech" ? .008 : 0)), .95); this.mechTeile(R, T, M.m, M.gang, M.tempo, this.hovF === "mech" ? .5 : .16, 1.7); M.P = [T[0][3], T[1][3], T[2][3]]; fl.push([M.v, M.dreh, .85, gr * .50, gr * .36]);
      R.kopf = R.kopf || []; for (const p of M.punkte || []) { const Q = this.rahmen(p.v, 1, p.dreh || 0, .0010), a = p.a || .011, b = p.b || .007, h = .0012; this.schieb(R.kopf, Q.map(z => [z[0] * a, z[1] * b, z[2] * h, z[3]]), p.f, 0, 4, 0); } }
  }
  /* Ganze Kugel zeichnen. Licht und Schatten kommen aus dem Raum, der Rest vom Blick */
  malen() {
    if (!this.bereit || !this.R_) return; const g = this.g, k = this.k, L = this.lampeK, m = this.m, R = this.R_; this.auge = this.E.map(e => V.punkt(e, V.minus(k.o, this.G)) / this.R); this.VPk = V.mm(k.VP, this.modell4); if (Math.hypot(...this.auge) < 1.05) return; this.hinein(R); this.schattenbild(R, L);
    const welt = [...this.E[0], ...this.E[1], ...this.E[2]], ein = p => { g.useProgram(p.p); g.uniformMatrix4fv(p.u.uVPk, false, this.VPk); };
    g.enable(g.DEPTH_TEST); g.depthFunc(g.LEQUAL); g.depthMask(true); g.clear(g.DEPTH_BUFFER_BIT); g.enable(g.BLEND); g.blendFunc(g.ONE, g.ONE_MINUS_SRC_ALPHA);
    let p = this.pK; ein(p); this.licht_(p, L, this.T.tRest, this.T.tUmg, this.mx, 1, this.auge, welt); g.uniformMatrix3fv(p.u.uM, false, [m[0][0], m[1][0], m[2][0], m[0][1], m[1][1], m[2][1], m[0][2], m[1][2], m[2][2]]); ["tKarte", "tRel", "tSek", "tId", "tBes"].forEach((n, i) => k.tex(i, this.T[n], p.u[n])); g.uniform1f(p.u.uHov, this.hov);
    { const w = this.L.mitte(this.wahl); if (w && !this.ohneWahl) { const U = vek(w[0], w[1]), O = V.norm(V.kreuz([0, 1, 0], U)), N = V.kreuz(U, O); g.uniform4f(p.u.uWahl, ...U, 1); g.uniform3f(p.u.uWo, ...O); g.uniform3f(p.u.uWn, ...N); } else g.uniform4f(p.u.uWahl, 0, 0, 0, 0); } g.bindVertexArray(this.vK); g.drawArrays(g.TRIANGLES, 0, 6);
    g.blendFuncSeparate(g.ZERO, g.SRC_COLOR, g.ZERO, g.ONE); g.depthMask(false); p = this.pB; ein(p); g.uniform1f(p.u.uKugel, 1); g.bindVertexArray(this.vB); for (const [v, dr, st, a, b] of this.flecke) { const O = V.norm(V.kreuz([0, 1, 0], v)), N = V.kreuz(v, O), c = Math.cos(dr), w = Math.sin(dr); g.uniform3f(p.u.uO, ...this.cam(v)); g.uniform3f(p.u.uE, ...this.cam(O.map((x, i) => x * c + N[i] * w))); g.uniform3f(p.u.uN, ...this.cam(N.map((x, i) => x * c - O[i] * w))); g.uniform2f(p.u.uB, a, b); g.uniform1f(p.u.uSt, st); g.drawArrays(g.TRIANGLES, 0, this.nB); }
    g.depthMask(true); g.disable(g.BLEND); p = this.pO; ein(p); g.uniform1f(p.u.uLicht, 0); g.uniform1f(p.u.uZeit, this.t); this.licht_(p, L, this.T.tRest, this.T.tUmg, this.mx, 1, this.auge, welt); this.zeichne(p, R); g.enable(g.BLEND); g.blendFunc(g.ONE, g.ONE_MINUS_SRC_ALPHA); g.disable(g.DEPTH_TEST);
  }
  /* Ein Modell auf dem Drehteller: Mech oder Zinnfigur, in Metern im Raum */
  modellMalen(platz, hoehe, dreh, was, lampe, ausschnitt) {
    if (!this.bereit) return; const g = this.g, k = this.k, c = Math.cos(dreh), s = Math.sin(dreh), h = hoehe, T = [[c * h, -s * h, 0, platz[0]], [s * h, c * h, 0, platz[1]], [0, 0, h, platz[2]]], R = { fahne: [] };
    if (was.mech) this.mechTeile(R, T, was.mech, was.gang || 0, was.tempo || 0, 0, 3.2); else this.schieb(R.m_zinn = [], T, lin(was.f1), 0, 3, 0, 0, 2.2, lin(was.f2));
    const L = this.licht(lampe.ort, [platz[0], platz[1], platz[2] + h * .5], lampe.kraft, lampe.winkel || 90, lampe.weite || 34, .15, 2.6); this.hinein(R); this.schattenbild(R, L); const welt = [1, 0, 0, 0, 1, 0, 0, 0, 1];
    if (ausschnitt) { g.enable(g.SCISSOR_TEST); g.scissor(...ausschnitt); } g.enable(g.DEPTH_TEST); g.depthFunc(g.LEQUAL); g.depthMask(true); g.clear(g.DEPTH_BUFFER_BIT);
    let p = this.pB; g.enable(g.BLEND); g.blendFuncSeparate(g.ZERO, g.SRC_COLOR, g.ZERO, g.ONE); g.depthMask(false); g.useProgram(p.p); g.uniformMatrix4fv(p.u.uVPk, false, k.VP); g.uniform1f(p.u.uKugel, 0); g.uniform3f(p.u.uO, platz[0], platz[1], platz[2] + .001); g.uniform3f(p.u.uE, c, s, 0); g.uniform3f(p.u.uN, -s, c, 0); g.uniform2f(p.u.uB, h * .50, h * .36); g.uniform1f(p.u.uSt, .8); g.bindVertexArray(this.vB); g.drawArrays(g.TRIANGLES, 0, this.nB); g.depthMask(true); g.disable(g.BLEND);
    p = this.pO; g.useProgram(p.p); g.uniformMatrix4fv(p.u.uVPk, false, k.VP); g.uniform1f(p.u.uLicht, 0); g.uniform1f(p.u.uZeit, this.t); this.licht_(p, L, this.T.tRestB, this.T.tUmgB, this.mxB, 0, k.o, welt); this.zeichne(p, R); g.enable(g.BLEND); g.blendFunc(g.ONE, g.ONE_MINUS_SRC_ALPHA); g.disable(g.DEPTH_TEST); g.disable(g.SCISSOR_TEST);
  }
  waehle(i) { this.wahl = i; }
  /* Vom Schirm auf die Kugel und zurueck */
  welt(P) { return [0, 1, 2].map(i => this.G[i] + this.R * (this.E[0][i] * P[0] + this.E[1][i] * P[1] + this.E[2][i] * P[2])); }
  punkt(lon, lat, hoehe = 0) { this.m = this.m || this.matrix(); const n = this.cam(vek(lon, lat)), P = n.map(x => x * (1 + hoehe)), q = this.k.schirm(this.welt(P)), a = this.auge || [0, 0, 3.2]; return { x: q.x, y: q.y, vorn: V.punkt(n, V.minus(a, n)) > .05, nx: P[0], ny: P[1], z: P[2] }; }
  ort(px, py) { if (!this.G) return null; const d = this.k.strahl(px, py), o = V.minus(this.k.o, this.G), b = V.punkt(o, d), q = b * b - V.punkt(o, o) + this.R * this.R; if (q < 0) return null; const t = -b - Math.sqrt(q), w = o.map((x, i) => (x + d[i] * t) / this.R), n = this.E.map(e => V.punkt(e, w)), P = (this.m || this.matrix()).map(z => V.punkt(z, n)); return [Math.atan2(P[0], P[2]) / RAD, Math.asin(klemm(P[1], -1, 1)) / RAD]; }
  sektor(px, py) { const o = this.ort(px, py); if (!o || !this.id) return 0; const i = Math.floor((o[0] / 360 + .5) * 1024) & 1023, j = klemm(Math.floor((.5 - o[1] / 180) * 512), 0, 511); return this.id[(j * 1024 + i) * 4]; }
  figur(px, py) { let b = null, d = 0; const r = this.radius(); d = Math.max(20, r * .085); const pr = (P, i, w) => { if (P[2] < .15) return; const q = this.k.schirm(this.welt(P)), e = Math.hypot(q.x - px, q.y - py) / w; if (e < d) { d = e; b = i; } }; for (const [i, a] of this.figuren) if (a.P && !a.fort) pr(a.P, i, 1); if (this.mech && this.mech.P) pr(V.mal(this.mech.P, 1.13), "mech", 2.0); return b; }
  radius() { const a = this.k.schirm(this.G), b = this.k.schirm(V.plus(this.G, V.mal(this.k.q[0], this.R))); return Math.abs(b.x - a.x) * 1.05; }
}
Object.assign(Kugel.prototype, { mx: [4, 24], mxB: [4, 24] });
Object.assign(window, { Kugel, vek, RAD });
}
