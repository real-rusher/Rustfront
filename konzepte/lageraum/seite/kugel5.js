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
precision highp float; layout(location=0) in vec3 aP; layout(location=1) in vec2 aS; layout(location=2) in vec4 aN; layout(location=3) in vec4 i0; layout(location=4) in vec4 i1; layout(location=5) in vec4 i2; layout(location=6) in vec4 iC; layout(location=7) in vec4 iD; layout(location=8) in vec4 iE;
uniform float uSk,uLicht; uniform mat4 uVPk,uLV; out vec3 vL,vN,vP,vO; out float vA,vK; flat out float vS; flat out vec4 vC,vD,vE;
void main(){ vO=aN.xyz; vK=1.-aN.w; vec4 l=vec4(aP*uSk,1.); vec3 P=vec3(dot(i0,l),dot(i1,l),dot(i2,l)); vL=l.xyz; vP=P; vN=vec3(dot(i0.xyz,aN.xyz),dot(i1.xyz,aN.xyz),dot(i2.xyz,aN.xyz)); vA=aS.y; vS=aS.x*255.; vC=iC; vD=iD; vE=iE; gl_Position=(uLicht>.5?uLV:uVPk)*vec4(P,1.); }`;
/* Stoffe: 0 Lack, 1 Metall, 2 Gummi, 3 Zweitfarbe, 4 dunkel, 5 Licht, 6 Holz, 7 Fahne, 8 Faden, 9 Messing, 10 Glas, 11 Haut, 12 Glut, 13 Energie, 14 blanker Stahl, 15 Warnstreifen
   vC Farbe und Fahnenmuster (beim Mech: Hoehe des Bauteils), vD Zustand, Hervorhebung, Muster, Feinheit, vE Zweitfarbe und Leuchtfarbe, vK blanke Kante */
const OFS = `#version 300 es
precision highp float; precision highp sampler2D; precision highp sampler2DShadow;` + LICHT + `
in vec3 vL,vN,vP,vO; in float vA,vK; flat in float vS; flat in vec4 vC,vD,vE; uniform float uZeit; uniform vec3 uRL,uRF; out vec4 aus;
const vec3 EN[6]=vec3[6](vec3(1.,.52,.14),vec3(.14,.95,.80),vec3(1.,.13,.07),vec3(.40,1.,.22),vec3(.62,.30,1.),vec3(.82,.92,1.));
/* Plattenfugen: teilt grosse Flaechen in Bleche, jedes einen Hauch anders getoent */
vec2 bleche(vec3 p,vec3 o){ vec3 a=abs(o); vec2 u=(a.z>a.x&&a.z>a.y?p.xy:a.x>a.y?p.yz:p.xz)*vec2(15.,19.); u.x+=step(.5,fract(floor(u.y)*.5))*.5+h21(vec2(floor(u.y),3.))*.4; vec2 z=floor(u),g=.5-abs(fract(u)-.5); float w=max(fwidth(u.x),fwidth(u.y)),e=min(g.x,g.y); return vec2((1.-smoothstep(.022,.030+w*1.1,e))*clamp(1.5-w*5.,0.,1.),h21(z+7.)); }
float muster(vec3 p,float m){ if(m<.5) return 0.; if(m<1.5) return step(.5,fract((p.x+p.z*.9)*5.5)); if(m<2.5) return step(p.z,.47); if(m<3.5) return step(.5,fract((p.x-p.y+p.z)*11.))*max(step(abs(p.z-.79),.045),max(step(abs(p.z-.33),.030),step(abs(p.z-.56),.028)));
  if(m<4.5) return smoothstep(.50,.53,vn(p.xz*8.+p.y*5.)*.65+vn(p.xz*19.+p.y*9.)*.35); if(m<5.5){ vec3 q=floor(p*36.)/36.; return step(.53,vn(q.xz*7.+q.y*6.)*.62+vn(q.xz*17.+q.y*13.+3.)*.38); } return smoothstep(.62,.10,p.z+vn(p.xy*9.)*.16)*.95; }
void main(){
  vec3 n=normalize(vN); vec3 d=normalize(vP-uAuge); if(dot(n,d)>.12&&vS<6.5||(vS>6.5&&vS<7.5&&dot(n,d)>0.)) n=-n; float s=floor(vS+.5), F=max(vD.w,1.); vec3 q=vL*F;
  float ko=vn(q.xy*38.+q.z*21.), fe=vn(q.xz*90.+q.y*70.), gb=vn(q.xz*9.+q.y*6.), f2=vn(q.xy*210.+q.z*150.);
  vec3 f=vC.rgb,g2=vE.rgb; vec3 c=f; float me=0., gl=.55, ra=1.4, em=0.; vec3 ec=vec3(0.);
  if(s==0.){ c=mix(f,g2,muster(vL+vec3(0.,0.,vD.x>2.5?vC.a:0.),vD.z)); } else if(s==1.){ c=vec3(.33,.30,.27)*(.55+.5*ko); me=.85; ra=1.3; } else if(s==2.){ c=vec3(.030,.027,.024)*(.7+.7*ko); gl=.15; ra=3.4; } else if(s==3.) c=g2; else if(s==4.){ c=vec3(.022,.020,.018); gl=.5; }
  else if(s==5.){ c=vec3(.30,.20,.10); ec=vec3(1.,.50,.13); em=1.; gl=1.; ra=.6; } else if(s==6.) c=vec3(.26,.145,.065)*(.7+.6*ko); else if(s==9.){ c=vec3(.60,.36,.12)*(.6+.5*ko); me=.9; ra=1.1; } else if(s==10.){ c=vec3(.03,.07,.07); gl=1.6; ra=.4; } else if(s==11.){ c=vec3(.42,.21,.12); gl=.35; ra=2.4; } else if(s==12.){ c=vec3(.2,.05,.02); ec=vec3(1.,.20,.03); em=.8+.2*sin(uZeit*3.); } else if(s==13.){ vec3 e=EN[int(vE.w+.5)]; c=e*.25; ec=mix(e,vec3(1.),.30); em=1.15+.22*sin(uZeit*2.6+vL.x*22.); gl=1.; ra=.5; } else if(s==14.){ c=vec3(.56,.53,.49)*(.75+.35*ko); me=.95; ra=.9; } else if(s==15.) c=mix(vec3(.60,.34,.035),vec3(.035,.032,.030),step(.5,fract((vL.x+vL.z)*34.)));
  if(s==0.||s==3.||s==15.){ vec2 bl_=vD.x>2.5&&vD.x<3.5?bleche(vL,vO):vec2(0.,.5); c*=(.86+.28*bl_.y)*(1.-.62*bl_.x); c*=.80+.34*gb; float ch=smoothstep(.66,.71,ko*.50+fe*.32+gb*.22); vec3 ro=mix(vec3(.10,.040,.018),vec3(.24,.10,.040),f2); c=mix(c,ro,ch*.85); float bl=smoothstep(.76,.80,ko*.50+fe*.32+gb*.22); c=mix(c,vec3(.30,.27,.24),bl); me=bl*.7; float la=smoothstep(.62,.80,vn(vec2(q.x*40.+q.y*33.,q.z*4.)))*.35; c=mix(c,ro*.8,la*(1.-ch)); gl=.60-.35*gb; float ka=vK*smoothstep(.16,.46,ko*.55+fe*.45); c=mix(c,vec3(.50,.45,.39)*(.75+.5*fe),ka*.92); me=max(me,ka*.55); gl=mix(gl,1.,ka*.6); }
  else if(s==1.) c*=1.+vK*.9*smoothstep(.2,.6,ko);
  if(s==7.){ vec2 u=vec2(vL.x/.95,(vL.z-.52)/.48); float m=0.; if(vC.a>1.5&&vC.a<2.5) m=step(.5,fract((u.x*1.9+u.y)*1.25)); else if(vC.a>2.5&&vC.a<3.5) m=1.-smoothstep(.20,.23,length((u-vec2(.45,.5))*vec2(1.9,1.))); else if(vC.a>.5&&vC.a<1.5) m=step(.36,u.y)*step(u.y,.64);
    c=mix(f,vC.a>2.5&&vC.a<3.5?vec3(.62,.60,.50):vC.a<1.5?vec3(.62,.55,.40):f*.16,m*step(.5,vC.a)*step(vC.a,3.5)); c*=.82+.22*fe; gl=.05; ra=4.; }
  if(s==8.){ c=f*(.55+.65*vn(vec2(dot(vL,vec3(900.,700.,800.)),1.))); gl=.04; ra=4.; }
  if(vD.x>.5&&vD.x<1.5&&s!=7.&&s!=8.){ float mas=.5+.5*sin((vL.y*34.+vL.z*22.+vn(vL.xz*vec2(3.,16.))*5.)); c=mix(vec3(.40,.245,.115),vec3(.62,.43,.235),mas)*(.82+.25*fe); if(s==2.||s==1.) c*=.80; me=0.; gl=.10; ra=3.; em=0.; }
  if(vD.x>1.5&&vD.x<2.5&&s!=7.&&s!=8.){ float ru=smoothstep(.25,.75,ko*.6+gb*.6); c=mix(c,vec3(.012,.010,.009),.55+.4*ru); gl*=.4; em=0.; }
  if(vD.x>3.5){ c=f; me=0.; gl=.02; ra=4.; em=0.; }
  c*=1.+.35*vD.y; vec3 lz=normalize(uLP-vP); float LF=uKugel>.5?smoothstep(-.03,.16,dot(normalize(vP),lz)):1.;
  vec3 nn=normalize(n+(vec3(ko,fe,f2)-.5)*(s<.5||s==3.?.10:.05)); float sc=schatten(vP+n*(uKugel>.5?.0022:.004),uKugel>.5?.0013:.0040,uKugel>.5?.0006:.0012)*LF; float ao=s>6.5&&s<8.5?1.:vA; vec3 up=uKugel>.5?normalize(vP):vec3(0.,0.,1.), bo=lampe(vP,up)*LF*vec3(.36,.24,.13)*(.55-.45*dot(nn,up));      // Licht, das der helle Boden zurueckwirft
  vec3 L=lampe(vP,nn)*sc*mix(1.,ao,.45)+rest(nn)*ao+bo*mix(1.,ao,.6); vec3 rl=normalize(uRL-vP); float rk=max(dot(nn,rl),0.); L+=uRF*rk*mix(1.,ao,.5); if(s==7.) L=(lampe(vP,nn)+lampe(vP,-nn)*.52)*mix(sc,1.,.18)+.55*(rest(nn)+rest(-nn))+bo;      // Stoff laesst Licht durch
  float nv=max(-dot(n,d),0.), fr=.045+.955*pow(1.-nv,5.); vec3 r=reflect(d,nn); vec3 g=glanz(r,ra)*mix(.30,1.,sc)*ao*ao; vec3 h=normalize(lz-d); float sp=pow(max(dot(nn,h),0.),me>.4?60.:36.)*sc*(me>.4?1.6:.35*gl); g+=lampe(vP,lz)*sp+uRF*pow(max(dot(nn,normalize(rl-d)),0.),40.)*(me>.4?2.2:.8*gl);
  vec3 C=c*L*(1.-me*.75)+g*mix(vec3(fr*gl),c*1.15,me)+ec*em*1.25; aus=vec4(agx(C),1.); }`;
/* Werkszeichnung: uArt 0 Richtung und Abstand, 1 Farbe */
const XFS = `#version 300 es
precision highp float; in vec3 vL,vN,vP,vO; in float vA,vK; flat in float vS; flat in vec4 vC,vD,vE; uniform float uArt; out vec4 aus;
void main(){ vec3 n=normalize(vN); if(n.x<0.) n=-n; if(uArt<.5){ float d=clamp(vP.x*.5+.5,.01,.99)*65535.; aus=vec4(n.y*.5+.5,n.z*.5+.5,floor(d/256.)/255.,fract(d/256.)*256./255.); return; }
  float s=floor(vS+.5); vec3 f=vC.rgb; if(s==3.) f=vE.rgb; else if(s==1.||s==14.) f=vec3(.40,.37,.33); else if(s==2.||s==4.||s==10.) f=vec3(.035); else if(s==9.) f=vec3(.50,.30,.11); else if(s==5.||s==12.||s==13.) f=vec3(1.,.62,.22); else if(s==6.) f=vec3(.28,.16,.07); aus=vec4(pow(f*(.45+.55*vA),vec3(.4545)),1.); }`;
const SFS = `#version 300 es
precision lowp float; void main(){}`;
const BVS = `#version 300 es
precision highp float; in vec2 p; uniform vec3 uO,uE,uN; uniform vec2 uB; uniform mat4 uVPk; uniform float uKugel; out vec2 q; void main(){ q=p; vec3 P=uO+uE*p.x*uB.x+uN*p.y*uB.y; if(uKugel>.5) P=normalize(P)*1.0012; gl_Position=uVPk*vec4(P,1.); }`;
const BFS = `#version 300 es
precision highp float; in vec2 q; uniform float uSt; out vec4 o; void main(){ float k=pow(max(1.-length(q),0.),1.4)*uSt; o=vec4(vec3(1.-k),1.); }`;
/* Aufgemalte Standplaetze: in jedem Sektor einer, dort steht der Mech und sonst niemand */
const ZFS = `#version 300 es
precision highp float; in vec2 q; uniform vec4 uFa; uniform float uArt,uZeit; out vec4 o; float h21(vec2 p){ p=fract(p*vec2(123.34,456.21)); p+=dot(p,p+45.32); return fract(p.x*p.y); } float vn(vec2 p){ vec2 i=floor(p),f=fract(p); f=f*f*(3.-2.*f); return mix(mix(h21(i),h21(i+vec2(1,0)),f.x),mix(h21(i+vec2(0,1)),h21(i+vec2(1,1)),f.x),f.y); }
void main(){ float r=length(q),w=fwidth(r)*1.2,a=atan(q.y,q.x); float rg=1.-smoothstep(.055,.055+w,abs(r-.62)); rg*=smoothstep(.0,.10,abs(fract(a/1.5708+.5)-.5)-.07); float kr=(1.-smoothstep(.045,.045+w,min(abs(q.x),abs(q.y))))*(step(.72,r)*step(r,.92)+step(r,.16)); float m=max(rg,kr);
  if(uArt<.5){ m*=smoothstep(.20,.55,vn(q*9.+uFa.a*40.)*.7+vn(q*31.)*.5); o=vec4(uFa.rgb*m*.62,m*.62); } else { float p=.5+.5*sin(uZeit*2.2),h=exp(-pow((r-.62)*6.,2.))*.55+pow(max(1.-r,0.),1.6)*.35; o=vec4(uFa.rgb*(m*1.1+h*(.55+.45*p))*uFa.a,0.); } }`;
/* Schein um Lichter und Rauch aus den Schloten: Kacheln, die immer zum Betrachter schauen */
const GVS = `#version 300 es
precision highp float; layout(location=0) in vec2 p; layout(location=1) in vec4 i0; layout(location=2) in vec4 i1; uniform mat4 uVPk; uniform vec3 uRe,uHo,uAuge; out vec2 q; flat out vec4 vF; flat out float vZ; void main(){ q=p; vF=i1; vZ=i0.x*31.+i0.y*17.; vec3 P=i0.xyz+(uRe*p.x+uHo*p.y)*i0.w+normalize(uAuge-i0.xyz)*i0.w*.30; gl_Position=uVPk*vec4(P,1.); }`;
const GFS_ = `#version 300 es
precision highp float; in vec2 q; flat in vec4 vF; flat in float vZ; uniform float uHell,uZeit; out vec4 o; float h21(vec2 p){ p=fract(p*vec2(123.34,456.21)); p+=dot(p,p+45.32); return fract(p.x*p.y); } float vn(vec2 p){ vec2 i=floor(p),f=fract(p); f=f*f*(3.-2.*f); return mix(mix(h21(i),h21(i+vec2(1,0)),f.x),mix(h21(i+vec2(0,1)),h21(i+vec2(1,1)),f.x),f.y); }
void main(){ float d=length(q); if(d>1.) discard; if(vF.a<.001){ float g=pow(1.-d,2.6)+.55*exp(-d*d*26.); o=vec4(vF.rgb*g*uHell,0.); } else { float n=vn(q*2.2+vZ)*.6+vn(q*5.+vZ*1.7)*.4,a=vF.a*smoothstep(1.,.25,d+(n-.5)*.7); o=vec4(vF.rgb*(.75+.5*n)*a*uHell,a); } }`;
const vek = (lon, lat) => { const a = lon * RAD, b = lat * RAD; return [Math.cos(b) * Math.sin(a), Math.sin(b), Math.cos(b) * Math.cos(a)]; };
const kreuz = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]], nor = v => { const l = Math.hypot(...v) || 1; return v.map(x => x / l); }, skal = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const mm_ = (a, b) => { const o = new Float32Array(16); for (let c = 0; c < 4; c++) for (let r = 0; r < 4; r++) for (let k = 0; k < 4; k++) o[c * 4 + r] += a[k * 4 + r] * b[c * 4 + k]; return o; };
const lin = f => f.map(x => Math.pow(x / 255, 2.2));
/* Die Mechs der anderen Seiten, aus denselben Teilen gebaut */
const FREMD = { K: { gestell: 0, kopf: 2, arml: 1, armr: 4, ruecken: 3, schulter: 2, f1: [168, 34, 22], f2: [44, 40, 38], muster: 0, licht: 2 }, C: { gestell: 2, kopf: 1, arml: 5, armr: 5, ruecken: 5, schulter: 3, f1: [34, 130, 118], f2: [196, 188, 170], muster: 0, licht: 1 }, W: { gestell: 3, kopf: 0, arml: 0, armr: 2, ruecken: 4, schulter: 0, f1: [190, 122, 38], f2: [44, 40, 38], muster: 0, licht: 0 } };
const k_ = K => K.k.hell;
/* Wo die Fahne der Fraktion im Rumpf steckt, je Gestell */
const FAHNE = [[-.075, .178, .790, .27], [-.075, .080, .735, .23], [-.165, .125, .395, .25], [-.170, .118, .672, .27], [-.060, .104, .655, .24]];
/* Auf dem Globus ist er klein: kraeftigere Farben, damit man ihn sofort findet */
const KLEIN = m => ({ ...m, f1: m.f1.map(x => Math.min(255, x * 1.28 + 10)), f2: m.f2.map(x => Math.min(255, x * 1.22 + 12)) });
const LEUCHT = [[1, .52, .14], [.14, .95, .80], [1, .13, .07], [.40, 1, .22], [.62, .30, 1], [.82, .92, 1]];
const gross_ = k => [k, 0, 0, 0, 0, k, 0, 0, 0, 0, k, 0];
const drehXkl = w => { const c = Math.cos(w), s = Math.sin(w); return [1, 0, 0, 0, 0, c, -s, 0, 0, s, c, 0]; };
const m34 = (T, A) => { const o = []; for (let r = 0; r < 3; r++) { const a = T[r]; for (let c = 0; c < 4; c++) o.push(a[0] * A[c] + a[1] * A[4 + c] + a[2] * A[8 + c] + (c === 3 ? a[3] : 0)); } return o; };
const zeilen = o => [o.slice(0, 4), o.slice(4, 8), o.slice(8, 12)], EINS = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0];
const drehY = w => { const c = Math.cos(w), s = Math.sin(w); return [c, 0, s, 0, 0, 1, 0, 0, -s, 0, c, 0]; }, ort = (x, y, z) => [1, 0, 0, x, 0, 1, 0, y, 0, 0, 1, z], drehZ = w => { const c = Math.cos(w), s = Math.sin(w); return [c, -s, 0, 0, s, c, 0, 0, 0, 0, 1, 0]; }, spiegelY = [1, 0, 0, 0, 0, -1, 0, 0, 0, 0, 1, 0];
const mal = (...l) => l.reduce((a, b) => m34(zeilen(a), b));

class Kugel {
  constructor(kern) {
    this.k = kern; const g = this.g = kern.g; this.pK = kern.bau(KVS, KFS); this.pO = kern.bau(OVS, OFS); this.pS = kern.bau(OVS, SFS); this.pB = kern.bau(BVS, BFS); this.pZ = kern.bau(BVS, ZFS); this.pG = kern.bau(GVS, GFS_); this.T = {}; this.teile = {}; this.scheinA = []; this.rauchA = [];
    ["tKarte", "tRel", "tSek", "tId", "tBes", "tRest", "tUmg", "tSch", "tRestB", "tUmgB"].forEach(n => this.T[n] = kern.schwarz);
    const S = this.SG = 2048, t = this.T.tSch = g.createTexture(); g.activeTexture(g.TEXTURE7); g.bindTexture(g.TEXTURE_2D, t); g.texImage2D(g.TEXTURE_2D, 0, g.DEPTH_COMPONENT24, S, S, 0, g.DEPTH_COMPONENT, g.UNSIGNED_INT, null);
    for (const [a, b] of [[g.TEXTURE_MIN_FILTER, g.LINEAR], [g.TEXTURE_MAG_FILTER, g.LINEAR], [g.TEXTURE_WRAP_S, g.CLAMP_TO_EDGE], [g.TEXTURE_WRAP_T, g.CLAMP_TO_EDGE], [g.TEXTURE_COMPARE_MODE, g.COMPARE_REF_TO_TEXTURE], [g.TEXTURE_COMPARE_FUNC, g.LEQUAL]]) g.texParameteri(g.TEXTURE_2D, a, b);
    this.fb = g.createFramebuffer(); g.bindFramebuffer(g.FRAMEBUFFER, this.fb); g.framebufferTexture2D(g.FRAMEBUFFER, g.DEPTH_ATTACHMENT, g.TEXTURE_2D, t, 0); g.drawBuffers([g.NONE]); g.readBuffer(g.NONE); g.bindFramebuffer(g.FRAMEBUFFER, null);
    this.vK = kern.feld(this.pK, [["p", 2, [-1, -1, 1, -1, -1, 1, 1, -1, 1, 1, -1, 1]]]); { const v = [], n = 10; for (let j = 0; j < n; j++) for (let i = 0; i < n; i++) for (const [a, b] of [[0, 0], [1, 0], [0, 1], [1, 0], [1, 1], [0, 1]]) v.push((i + a) / n * 2 - 1, (j + b) / n * 2 - 1); this.nB = v.length / 2; this.vB = kern.feld(this.pB, [["p", 2, v]]); this.vZ = kern.feld(this.pZ, [["p", 2, v]]); }
    { const v = this.vG = g.createVertexArray(); g.bindVertexArray(v); const b = g.createBuffer(); g.bindBuffer(g.ARRAY_BUFFER, b); g.bufferData(g.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, -1, 1, 1, -1, 1]), g.STATIC_DRAW); g.enableVertexAttribArray(0); g.vertexAttribPointer(0, 2, g.FLOAT, false, 0, 0); this.bG = g.createBuffer(); g.bindBuffer(g.ARRAY_BUFFER, this.bG); for (let k = 0; k < 2; k++) { g.enableVertexAttribArray(1 + k); g.vertexAttribPointer(1 + k, 4, g.FLOAT, false, 32, k * 16); g.vertexAttribDivisor(1 + k, 1); } g.bindVertexArray(null); }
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
    if (fl) { g.vertexAttribPointer(0, 3, g.FLOAT, false, 32, 0); g.vertexAttribPointer(1, 2, g.FLOAT, false, 32, 12); g.vertexAttribPointer(2, 3, g.FLOAT, false, 32, 20); } else { g.vertexAttribPointer(0, 3, g.SHORT, false, 12, 0); g.vertexAttribPointer(1, 2, g.UNSIGNED_BYTE, true, 12, 6); g.vertexAttribPointer(2, 4, g.BYTE, true, 12, 8); }
    for (let k = 0; k < 3; k++) g.enableVertexAttribArray(k); g.bindBuffer(g.ARRAY_BUFFER, m.i); for (let k = 0; k < 6; k++) { g.enableVertexAttribArray(3 + k); g.vertexAttribPointer(3 + k, 4, g.FLOAT, false, 96, k * 16); g.vertexAttribDivisor(3 + k, 1); } g.bindVertexArray(null); this.modelle[n] = m; return m;
  }
  setze(n, bild, min, roh) { const g = this.g; let t = this.T[n]; if (t === this.k.schwarz) t = this.T[n] = g.createTexture(); g.activeTexture(g.TEXTURE15); g.bindTexture(g.TEXTURE_2D, t); if (roh) g.texImage2D(g.TEXTURE_2D, 0, g.RGBA, 64, 1, 0, g.RGBA, g.UNSIGNED_BYTE, roh); else g.texImage2D(g.TEXTURE_2D, 0, g.RGB, g.RGB, g.UNSIGNED_BYTE, bild); if (min === g.LINEAR_MIPMAP_LINEAR) { g.generateMipmap(g.TEXTURE_2D); if (this.k.aniso) g.texParameteri(g.TEXTURE_2D, this.k.aniso.TEXTURE_MAX_ANISOTROPY_EXT, 8); } g.texParameteri(g.TEXTURE_2D, g.TEXTURE_MIN_FILTER, min); g.texParameteri(g.TEXTURE_2D, g.TEXTURE_MAG_FILTER, min === g.NEAREST ? g.NEAREST : g.LINEAR); g.texParameteri(g.TEXTURE_2D, g.TEXTURE_WRAP_S, /tBes/.test(n) ? g.CLAMP_TO_EDGE : g.REPEAT); g.texParameteri(g.TEXTURE_2D, g.TEXTURE_WRAP_T, g.CLAMP_TO_EDGE); }
  async laden(w, gr, melde) {
    const g = this.g, M = g.LINEAR_MIPMAP_LINEAR, l = [["tKarte", `lage_${gr}.webp`, M], ["tRel", `lagerel_${gr}.webp`, M], ["tSek", "sektor.png", M], ["tId", "id.png", g.NEAREST], ["tRest", "rest.png", g.LINEAR], ["tUmg", "umg.webp", M], ["tRestB", "restb.png", g.LINEAR], ["tUmgB", "umgb.webp", M]], hin = () => melde && melde();
    const holen = d => ziehen(w + d);
    const [gren, fi] = await Promise.all([holen("grenzen.json").then(r => r.json()).then(j => (hin(), j)), holen("figuren6.json").then(r => r.json()).then(async j => { const s = atob(j.d), a = new Uint8Array(s.length); for (let i = 0; i < s.length; i++) a[i] = s.charCodeAt(i); const b = await new Response(new Blob([a]).stream().pipeThrough(new DecompressionStream("gzip"))).arrayBuffer(); hin(); return [j.kopf, b]; }), ...l.map(async ([n, d, f]) => { const b = await this.k.bild(w + d); this.setze(n, b, f); if (n === "tId") { const c = document.createElement("canvas"); c.width = 1024; c.height = 512; const x = c.getContext("2d", { willReadFrequently: true }); x.imageSmoothingEnabled = false; x.drawImage(b, 0, 0, 1024, 512); this.id = x.getImageData(0, 0, 1024, 512).data; } b.close && b.close(); hin(); })]);
    this.grenzen = gren; this.gestell = fi[0].gestell; let st = 0;      // Ecken und Dreiecke liegen als Differenzen in der Datei
    for (const e of fi[0].t) { const v = e.v, D = new ArrayBuffer(v * 12), P = new Int16Array(D), B = new Int8Array(D), U = new Uint8Array(D), x = new Int16Array(fi[1], st, v * 3), b = new Uint8Array(fi[1], st + v * 6, v * 6), I = new Uint16Array(e.i), d = new Int16Array(fi[1], st + v * 12, e.i); for (let a = 0; a < 3; a++) { let q = 0; for (let i = 0; i < v; i++) { q += x[a * v + i]; P[i * 6 + a] = q; B[i * 12 + 8 + a] = b[a * v + i]; } } for (let i = 0; i < v; i++) { U[i * 12 + 6] = b[4 * v + i]; U[i * 12 + 7] = b[3 * v + i]; B[i * 12 + 11] = b[5 * v + i]; } let q = 0; for (let i = 0; i < e.i; i++) { q += d[i]; I[i] = q; } this.modell(e.n, U, I); this.teile[e.n] = e; st += v * 12 + e.i * 2; } this.kleinteile(); this.bereit = true; if (this.wartet) this.lage(this.wartet, true);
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
  lehnen(T, k) { const gr = Math.hypot(T[0][2], T[1][2], T[2][2]) || 1, n = T.map(z => z[2] / gr), w = k * klemm(n[2], 0, 1) * gr; let u = [-n[0] * n[1], 1 - n[1] * n[1], -n[2] * n[1]]; const l = Math.hypot(...u) || 1; return T.map((z, i) => [z[0], z[1], z[2] + u[i] / l * w, z[3]]); }
  schieb(A, T, f, art, stand, hell, muster = 0, fein = 1, f2 = null, glanz = 0) { A.push(...T[0], ...T[1], ...T[2], f[0], f[1], f[2], art, stand, hell, muster, fein, ...(f2 || f.map(x => x * .42 + .02)), glanz); }
  /* Der Mech aus seinen Teilen. m: Gestell, Kopf, Arme, Ruecken, Schultern, Farben. gang: Schrittphase, tempo 0..1, stand 3: er lebt */
  mechTeile(R, T, m, gang, tempo, hell, fein, stand = 3) {
    const G = this.gestell[m.gestell], f = lin(m.f1), z = lin(m.f2), t = this.t, ruh = 1 - tempo, lebt = stand === 3, sn = Math.sin, SP = [EINS, spiegelY], so = q => mal(ort(q[0], q[1], q[2]), gross_(q[3]));
    const S = (n, A) => { const o = zeilen(m34(T, A)), q = this.teile[n]; this.schieb(R[n] = R[n] || [], o, f, A[11], stand, hell, lebt ? m.muster : 0, fein, z, m.licht); if (lebt && q && (q.gl || q.ra)) this.scheine(o, q, m.licht); };
    const wieg = tempo * (sn(gang * 2) * .010 - G.tief) + ruh * sn(t * 1.1) * .0022, K = mal(ort(0, 0, wieg), drehXkl(tempo * sn(gang) * G.schwank + ruh * sn(t * .7) * .004), drehY(tempo * .035));
    S(G.n, K); S("h" + m.kopf, mal(K, so(G.kopf), drehZ(ruh * (sn(t * .37) * .28 + sn(t * .83) * .12) + tempo * sn(gang) * .05), drehY(sn(t * .51) * .05))); S("r" + m.ruecken, mal(K, so(G.ruecken), m.ruecken === 3 ? drehZ(sn(t * .23) * .40) : EINS));
    for (const s of [0, 1]) { S("a" + (s ? m.armr : m.arml), mal(K, SP[s], so(G.arm), drehY(sn(gang + (s ? Math.PI : 0)) * .17 * tempo * (G.quer ? .3 : 1) + ruh * sn(t * .9 + s * 2.1) * .025))); if (m.schulter < 3) S("p" + m.schulter, mal(K, SP[s], so(G.schulter))); }
    if (G.ketten) S(G.ketten, EINS); for (const b of G.beine) for (const s of [0, 1]) this.bein(b, s, gang, tempo, wieg).forEach((A, i) => b.teile[i] && S(b.teile[i], A));
    if (lebt && m.fm !== undefined) { const q = FAHNE[m.gestell], o = m34(T, mal(K, ort(q[0], q[1], q[2]), drehZ(Math.PI - .18), gross_(q[3]))); this.schieb(R.fahne, zeilen(o), lin(m.ff), m.fm, 0, 0, 0, 1); }
  }
  /* Bein mit zwei Gelenken: der Fuss folgt einer Schrittkurve, Knie nach vorn oder nach hinten. Bei der Krabbe steht jedes Bein in seine eigene Richtung. */
  bein(b, s, gang, tempo, wieg) {
    const TAU = 6.283185, p = ((((gang + b.phase * TAU + (s ? Math.PI : 0)) % TAU) + TAU) % TAU) / TAU, st = p < .60 ? 1 - p / .60 * 2 : -1 + (p - .60) / .40 * 2, he = p < .60 ? 0 : Math.sin((p - .60) / .40 * Math.PI), hz = b.z + wieg, vx = st * b.schritt * tempo, w = b.w, zx = b.fz + (w ? vx * Math.cos(w) : vx), zy = b.fh + he * b.hub * tempo, dz = hz - zy, D = Math.min(b.l1 + b.l2 - .002, Math.hypot(zx, dz)), a1 = Math.atan2(zx, dz) + b.knie * Math.acos(klemm((b.l1 * b.l1 + D * D - b.l2 * b.l2) / (2 * b.l1 * D), -1, 1)), kx = Math.sin(a1) * b.l1, kz = -Math.cos(a1) * b.l1, a2 = Math.atan2(zx - kx, dz + kz), q = w + (w ? Math.atan2(-vx * Math.sin(w), b.fz) : 0), M = s ? spiegelY : EINS, B = mal(M, ort(b.x, b.y, hz), drehZ(q));
    return [mal(B, drehY(-a1)), mal(B, ort(kx, 0, kz), drehY(-a2)), mal(M, ort(b.x, b.y, 0), drehZ(q), ort(zx, 0, zy))];
  }
  scheine(o, q, licht) { const gr = Math.hypot(o[0][0], o[1][0], o[2][0]), P = (x, y, z) => o.map(r => r[0] * x + r[1] * y + r[2] * z + r[3]); for (const [x, y, z, r, a] of q.gl || []) { const c = a === 0 ? LEUCHT[licht] : a === 1 ? [1, .20, .04] : [1, .62, .26], st = a === 0 ? .46 : a === 1 ? .26 : .42; this.scheinA.push(...P(x, y, z), (r * 2.2 + .010) * gr, c[0] * st, c[1] * st, c[2] * st, 0); } for (const [x, y, z, r] of q.ra || []) this.rauchA.push([P(x, y, z), r * gr, gr]); }
  /* Rauchfahnen: kleine Ballen, die aufsteigen, wachsen und vergehen. Beim Marsch ziehen sie nach hinten weg. */
  qualm(T, tempo) { const gr = Math.hypot(T[0][2], T[1][2], T[2][2]) || 1, hoch = T.map(z => z[2] / gr), hin = T.map(z => -z[0] / (Math.hypot(T[0][0], T[1][0], T[2][0]) || 1)), A = []; this.rauchA.forEach(([P, r, g], n) => { for (let k = 0; k < 6; k++) { const u = (this.t * (.15 + .07 * tempo) + k / 6 + n * .37) % 1, h = u * (.40 - .10 * tempo) * g, b = h * (.25 + 1.3 * tempo), w = Math.sin(u * 7 + n * 2 + k) * r * (.3 + u * 1.5); A.push(P[0] + hoch[0] * h + hin[0] * b + w, P[1] + hoch[1] * h + hin[1] * b, P[2] + hoch[2] * h + hin[2] * b, r * (1.1 + u * 4.6), .22, .17, .135, .50 * (1 - u) * Math.min(1, u * 9) * (.40 + .60 * tempo)); } }); return A; }
  schein(A, VP, auge, re, ho) { if (!A.length) return; const g = this.g, u = this.pG.u; g.useProgram(this.pG.p); g.uniformMatrix4fv(u.uVPk, false, VP); g.uniform3f(u.uAuge, ...auge); g.uniform3f(u.uRe, ...re); g.uniform3f(u.uHo, ...ho); g.uniform1f(u.uHell, this.k.hell); g.bindBuffer(g.ARRAY_BUFFER, this.bG); g.bufferData(g.ARRAY_BUFFER, new Float32Array(A), g.DYNAMIC_DRAW); g.enable(g.DEPTH_TEST); g.depthMask(false); g.enable(g.BLEND); g.blendFunc(g.ONE, g.ONE_MINUS_SRC_ALPHA); g.bindVertexArray(this.vG); g.drawArraysInstanced(g.TRIANGLES, 0, 6, A.length / 8); g.bindVertexArray(null); g.depthMask(true); }
  licht_(p, L, rest, umg, mx, kugel, auge, welt) { const g = this.g, u = p.u, k = this.k; k.tex(5, rest, u.tRest); k.tex(6, umg, u.tUmg); k.tex(7, this.T.tSch, u.tSch); g.uniformMatrix4fv(u.uLV, false, L.LV); if (u.uWelt) g.uniformMatrix3fv(u.uWelt, false, welt); g.uniform3f(u.uLP, ...L.o); g.uniform3f(u.uLR, ...L.r); g.uniform3f(u.uLI, L.k, L.k * .80, L.k * .54); g.uniform2f(u.uLK, ...L.lk); g.uniform2f(u.uMax, ...mx); if (u.uHell) g.uniform1f(u.uHell, k.hell); if (u.uKugel) g.uniform1f(u.uKugel, kugel); if (u.uRF) { const r = this.rand || [1.7, 1.5, .2, .07, .12, .13]; g.uniform3f(u.uRL, r[0], r[1], r[2]); g.uniform3f(u.uRF, r[3], r[4], r[5]); } g.uniform3f(u.uAuge, ...auge); }
  schattenbild(R, L) { const g = this.g; g.bindFramebuffer(g.FRAMEBUFFER, this.fb); g.viewport(0, 0, this.SG, this.SG); g.enable(g.DEPTH_TEST); g.depthMask(true); g.depthFunc(g.LEQUAL); g.disable(g.BLEND); g.clearDepth(1); g.clear(g.DEPTH_BUFFER_BIT); g.colorMask(false, false, false, false); g.activeTexture(g.TEXTURE7); g.bindTexture(g.TEXTURE_2D, null); g.useProgram(this.pS.p); g.uniform1f(this.pS.u.uLicht, 1); g.uniformMatrix4fv(this.pS.u.uLV, false, L.LV); this.zeichne(this.pS, R); g.colorMask(true, true, true, true); g.bindFramebuffer(g.FRAMEBUFFER, null); g.viewport(0, 0, this.k.c.width, this.k.c.height); }
  hinein(R) { const g = this.g; for (const n in R) { const mo = this.modelle[n]; if (!mo) continue; mo.inst = R[n].length / 24; if (mo.inst) { g.bindBuffer(g.ARRAY_BUFFER, mo.i); g.bufferData(g.ARRAY_BUFFER, new Float32Array(R[n]), g.DYNAMIC_DRAW); } } }
  zeichne(p, R) { const g = this.g; g.disable(g.CULL_FACE); for (const n in R) { const mo = this.modelle[n]; if (!mo || !mo.inst || !R[n].length) continue; g.uniform1f(p.u.uSk, mo.sk); g.bindVertexArray(mo.a); g.drawElementsInstanced(g.TRIANGLES, n === "faden" ? Math.floor(mo.n * this.fz / 36) * 36 : mo.n, g.UNSIGNED_SHORT, 0, mo.inst); } g.bindVertexArray(null); }
  /* Was sich bewegt: Faden, Fahnen, Figuren */
  schritt(dt) {
    if (!this.bereit || !this.L) return; this.t += dt; this.scheinA = []; this.rauchA = []; this.SK = []; const farbe = this.L.farbe, R = this.R_ = { kopf: [], nadel: [], fahne: [], faden: [] }; this.m = this.matrix();
    if (this.fT < 9 && this.neueFront) { this.fT += dt; if (this.fT < .55 && this.faden) { this.fz = 1 - this.fT / .55; for (const n of this.nadeln) n.da -= dt * 3; } else { if (!this.gelegt) { this.frontBauen(0); this.gelegt = 1; this.fL = 0; } this.fL += dt / 1.8; this.fz = weich(this.fL); for (const n of this.nadeln) if (this.fz * (this.faden ? this.faden.n : 1) >= n.bei - 40) n.da = Math.max(n.da, -.12) + dt * 4.5; if (this.fL > 1.4) { this.fT = 9; this.gelegt = 0; } } }
    for (const f of this.fahnen) { if (f.da < 1) f.da = Math.min(1, f.da + dt * 2.6); if (f.da <= 0) continue; const h = 1 - f.da, an = f.i === this.hov || f.i === this.wahl; f.an = (f.an || 0) + ((an ? 1 : 0) - (f.an || 0)) * Math.min(1, dt * 12); this.schieb(R.fahne, this.rahmen(f.v, (f.gross ? .150 : .108) * (1 + .22 * f.an), f.dreh, h * h * .35, 0, .72), lin(farbe[f.art]), { W: 1, K: 2, C: 3 }[f.art] || 0, 0, f.an * .5); }
    for (const n of this.nadeln) if (n.da > 0) { const h = Math.max(0, 1 - n.da); this.schieb(R.nadel, this.rahmen(n.v, .049 * Math.min(1, n.da + .4), 0, h * h * .3 - .004, 0, .10), [.46, .012, .008], 9, 0, 0); }
    if (this.faden && this.fz > 0) { const M = this.m; this.schieb(R.faden, [[M[0][0], M[1][0], M[2][0], 0], [M[0][1], M[1][1], M[2][1], 0], [M[0][2], M[1][2], M[2][2], 0]], [.42, .010, .007], 8, 0, 0); }
    const fl = this.flecke = []; for (const [i, a] of this.figuren) { if (a.fort) { a.da -= dt * 2.2; if (a.da < 0) { this.figuren.delete(i); continue; } } else if (a.da < 1) a.da = Math.min(1, a.da + dt * 2.2); if (a.zt < 1.6) a.zt += dt; const zk = a.e.stand === 2 ? 1 : 0; a.kipp += (zk - a.kipp) * Math.min(1, dt * 5); if (a.da <= 0) continue; const v = this.wo(a), t = Math.min(1, a.zt / 1.5), hb = (a.zt < 1.5 ? Math.sin(t * Math.PI) * .085 : 0) + (1 - a.da) * (1 - a.da) * .4, gr = .136; a.an = (a.an || 0) + ((this.hovF === i ? 1 : 0) - (a.an || 0)) * Math.min(1, dt * 12); const T = this.rahmen(v, gr, this.kurs(a) * RAD, hb - .0032 + a.kipp * .040 + a.an * .012, a.kipp * 1.42), S = a.kipp > .02 ? T : this.lehnen(T, .42); if (a.e.typ === "mech") this.mechTeile(R, S.map(z => [z[0] * 1.05, z[1] * 1.05, z[2] * 1.05, z[3]]), FREMD[a.e.f] || FREMD.K, 0, 0, a.an, 1.1, a.e.stand); else this.schieb(R[a.e.typ] = R[a.e.typ] || [], S, lin(a.e.farbe || farbe[a.e.f]), 5, a.e.stand, a.an); a.P = [T[0][3], T[1][3], T[2][3]]; fl.push([v, this.kurs(a) * RAD, Math.max(0, 1 - hb * 9) * .80, gr * .74, gr * .54]); }
    // Mech, seine Spur und der Weg vor ihm
    const M = this.mech; if (M && M.an) { const gr = M.gross || .17, T = this.lehnen(this.rahmen(M.v, gr, M.dreh, -.0012 + (this.hovF === "mech" ? .005 : 0)), .95), G = this.gestell[M.m.gestell], br = G.quer ? .56 : G.ketten ? .44 : .36; this.mechTeile(R, T, KLEIN(M.m), M.gang, M.tempo, this.hovF === "mech" ? .9 : .30, .62); M.P = [T[0][3], T[1][3], T[2][3]]; fl.push([M.v, M.dreh, .88, gr * br * 1.25, gr * br]); this.SK = [...this.qualm(T, M.tempo), ...this.scheinA];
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
    this.standplaetze(ein); g.depthMask(true); g.disable(g.BLEND); p = this.pO; ein(p); g.uniform1f(p.u.uLicht, 0); g.uniform1f(p.u.uZeit, this.t); this.licht_(p, L, this.T.tRest, this.T.tUmg, this.mx, 1, this.auge, welt); this.zeichne(p, R); this.schein(this.SK || [], this.VPk, this.auge, this.E.map(e => V.punkt(e, k.q[0])), this.E.map(e => V.punkt(e, k.q[1]))); g.enable(g.BLEND); g.blendFunc(g.ONE, g.ONE_MINUS_SRC_ALPHA); g.disable(g.DEPTH_TEST);
  }
  /* Aufgemalte Kreuze: hier steht der Mech, wenn er in diesem Sektor ist. Unter ihm leuchtet der Kreis. */
  standplaetze(ein) { if (!this.plaetze) return; const g = this.g, p = this.pZ, M = this.mech; ein(p); g.uniform1f(p.u.uKugel, 1); g.uniform1f(p.u.uZeit, this.t); g.bindVertexArray(this.vZ); g.blendFunc(g.ONE, g.ONE_MINUS_SRC_ALPHA); const lz = V.norm(this.lampeK.o), mal_ = (v, b, f, art, dr) => { const O = V.norm(V.kreuz([0, 1, 0], v)), N = V.kreuz(v, O), c = Math.cos(dr), w = Math.sin(dr), P = this.cam(v); if (P[2] < .05) return; const l = .16 + .84 * Math.max(0, V.punkt(P, lz)); g.uniform3f(p.u.uO, ...P); g.uniform3f(p.u.uE, ...this.cam(O.map((x, i) => x * c + N[i] * w))); g.uniform3f(p.u.uN, ...this.cam(N.map((x, i) => x * c - O[i] * w))); g.uniform2f(p.u.uB, b, b); g.uniform1f(p.u.uArt, art); g.uniform4f(p.u.uFa, f[0] * (art ? 1 : l) * k_(this), f[1] * (art ? 1 : l) * k_(this), f[2] * (art ? 1 : l) * k_(this), art ? f[3] : P[0] * .5 + .5); g.drawArrays(g.TRIANGLES, 0, this.nB); };
    for (const q of this.plaetze) mal_(q.v, .0250, q.an ? [1, .93, .74] : [.93, .87, .70], 0, .785); if (M && M.an && M.m) { const f = LEUCHT[M.m.licht]; mal_(M.v, (M.gross || .17) * (this.gestell[M.m.gestell].quer ? .62 : .42), [...f, .85], 1, this.t * .22); } }
  /* Ein Modell auf dem Drehteller: Mech oder Zinnfigur, in Metern im Raum */
  modellMalen(platz, hoehe, dreh, was, lampe, ausschnitt) {
    if (!this.bereit) return; const g = this.g, k = this.k, c = Math.cos(dreh), s = Math.sin(dreh), h = this.hV = this.hV && was.mech && this.warMech ? this.hV + (hoehe - this.hV) * .12 : hoehe, T = [[c * h, -s * h, 0, platz[0]], [s * h, c * h, 0, platz[1]], [0, 0, h, platz[2]]], R = { fahne: [] }; this.warMech = !!was.mech; this.scheinA = []; this.rauchA = [];
    if (was.mech) this.mechTeile(R, T, was.mech, was.gang || 0, was.tempo || 0, 0, 2.6); else this.schieb(R.m_zinn = [], T, lin(was.f1), 0, 3, 0, 0, 2.2, lin(was.f2));
    const L = this.licht(lampe.ort, [platz[0], platz[1], platz[2] + h * .5], lampe.kraft, lampe.winkel || 90, lampe.weite || 34, .15, 2.9); this.hinein(R); this.schattenbild(R, L); const welt = [1, 0, 0, 0, 1, 0, 0, 0, 1], br = was.mech ? this.breite(was.mech) * .72 : .40;
    if (ausschnitt) { g.enable(g.SCISSOR_TEST); g.scissor(...ausschnitt); } g.enable(g.DEPTH_TEST); g.depthFunc(g.LEQUAL); g.depthMask(true); g.clear(g.DEPTH_BUFFER_BIT);
    const fleck = p => { g.useProgram(p.p); g.uniformMatrix4fv(p.u.uVPk, false, k.VP); g.uniform1f(p.u.uKugel, 0); g.uniform3f(p.u.uO, platz[0], platz[1], platz[2] + .001); g.uniform3f(p.u.uE, c, s, 0); g.uniform3f(p.u.uN, -s, c, 0); }; g.enable(g.BLEND); g.depthMask(false);
    let p = this.pB; fleck(p); g.blendFuncSeparate(g.ZERO, g.SRC_COLOR, g.ZERO, g.ONE); g.uniform2f(p.u.uB, h * br * 1.35, h * br * 1.15); g.uniform1f(p.u.uSt, .85); g.bindVertexArray(this.vB); g.drawArrays(g.TRIANGLES, 0, this.nB);
    if (was.mech) { p = this.pZ; fleck(p); g.blendFunc(g.ONE, g.ONE_MINUS_SRC_ALPHA); const f = LEUCHT[was.mech.licht]; g.uniform4f(p.u.uFa, f[0] * k.hell, f[1] * k.hell, f[2] * k.hell, .55); g.uniform1f(p.u.uArt, 1); g.uniform1f(p.u.uZeit, this.t); { const r = Math.min(.37, h * br * 1.5); g.uniform2f(p.u.uB, r, r); } g.bindVertexArray(this.vZ); g.drawArrays(g.TRIANGLES, 0, this.nB); } g.depthMask(true); g.disable(g.BLEND);
    this.rand = lampe.rand || [0, 0, 0, 0, 0, 0]; p = this.pO; g.useProgram(p.p); g.uniformMatrix4fv(p.u.uVPk, false, k.VP); g.uniform1f(p.u.uLicht, 0); g.uniform1f(p.u.uZeit, this.t); this.licht_(p, L, this.T.tRestB, this.T.tUmgB, this.mxB, 0, k.o, welt); this.zeichne(p, R); this.rand = null; this.schein(this.scheinA, k.VP, k.o, k.q[0], k.q[1]); g.enable(g.BLEND); g.blendFunc(g.ONE, g.ONE_MINUS_SRC_ALPHA); g.disable(g.DEPTH_TEST); g.disable(g.SCISSOR_TEST);
  }
  /* Der Mech als Werkszeichnung von vorn, fuer das Emailleschild an der Tuer: einmal rechnen, dann ein ruhiges Bild. Gibt Leinwand und Massstab zurueck. */
  zeichnung(m, W, H) {
    const g = this.g, k = this.k, B = W * 2, O = H * 2, p = this.pX = this.pX || k.bau(OVS, XFS), ho = this.hoehe(m), G = this.gestell[m.gestell], br = Math.max(this.breite(m), G.quer ? .60 : .30), e = Math.max(ho * .545, br * 1.27 * H / W), mz = ho * .5 + .004, VP = [0, 0, -.5, 0, W / H / e * (H / W) * (H / W), 0, 0, 0, 0, 1 / e, 0, 0, 0, -mz / e, 0, 1]; VP[4] = 1 / (e * W / H);
    const ziel = [0, 1].map(() => { const t = g.createTexture(); g.activeTexture(g.TEXTURE15); g.bindTexture(g.TEXTURE_2D, t); g.texImage2D(g.TEXTURE_2D, 0, g.RGBA, B, O, 0, g.RGBA, g.UNSIGNED_BYTE, null); g.texParameteri(g.TEXTURE_2D, g.TEXTURE_MIN_FILTER, g.LINEAR); return t; }), rb = g.createRenderbuffer(), fb = g.createFramebuffer(); g.bindRenderbuffer(g.RENDERBUFFER, rb); g.renderbufferStorage(g.RENDERBUFFER, g.DEPTH_COMPONENT24, B, O); g.bindFramebuffer(g.FRAMEBUFFER, fb); g.framebufferRenderbuffer(g.FRAMEBUFFER, g.DEPTH_ATTACHMENT, g.RENDERBUFFER, rb);
    const R = { fahne: [] }, A = this.scheinA, C = this.rauchA; this.scheinA = []; this.rauchA = []; this.mechTeile(R, [[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 0]], m, 0, 0, 0, 1, 0); this.scheinA = A; this.rauchA = C; delete R.fahne; this.hinein(R); g.disable(g.SCISSOR_TEST); g.viewport(0, 0, B, O); g.useProgram(p.p); g.uniformMatrix4fv(p.u.uVPk, false, VP); g.uniform1f(p.u.uLicht, 0); g.disable(g.BLEND); g.enable(g.DEPTH_TEST); g.depthFunc(g.LEQUAL); g.depthMask(true);
    const D = ziel.map((t, i) => { g.framebufferTexture2D(g.FRAMEBUFFER, g.COLOR_ATTACHMENT0, g.TEXTURE_2D, t, 0); g.clearColor(0, 0, 0, 0); g.clearDepth(1); g.clear(g.COLOR_BUFFER_BIT | g.DEPTH_BUFFER_BIT); g.useProgram(p.p); g.uniform1f(p.u.uArt, i); this.zeichne(p, R); const d = new Uint8Array(B * O * 4); g.readPixels(0, 0, B, O, g.RGBA, g.UNSIGNED_BYTE, d); return d; }); g.bindFramebuffer(g.FRAMEBUFFER, null); g.deleteFramebuffer(fb); g.deleteRenderbuffer(rb); ziel.forEach(t => g.deleteTexture(t)); g.viewport(0, 0, k.c.width, k.c.height); g.disable(g.DEPTH_TEST); g.enable(g.BLEND); g.blendFunc(g.ONE, g.ONE_MINUS_SRC_ALPHA);
    // Linien aus Tiefe und Knick, dazu eine duenne Farblasur
    const [N, F] = D, c = document.createElement("canvas"); c.width = B; c.height = O; const x = c.getContext("2d"), I = x.createImageData(B, O), P = I.data, T = i => N[i * 4 + 2] * 256 + N[i * 4 + 3], s = Math.max(1, Math.round(B / 900)); for (let j = s; j < O - s; j++) for (let i = s; i < B - s; i++) { const a = j * B + i, q = ((O - 1 - j) * B + i) * 4, d = T(a); let st = 0, kn = 0; for (const b of [a + s, a - s, a + s * B, a - s * B]) { const e2 = T(b); if ((e2 > 0) !== (d > 0)) st = Math.max(st, 1); else if (d > e2 + 900) st = Math.max(st, Math.min(1, (d - e2) / 2600)); if (d > 0 && e2 > 0) { const u = (N[a * 4] - N[b * 4]) / 127, v = (N[a * 4 + 1] - N[b * 4 + 1]) / 127; kn = Math.max(kn, Math.min(1, Math.max(0, Math.hypot(u, v) - .34) * 1.5)); } } if (d === 0) { if (st) { P[q] = 24; P[q + 1] = 17; P[q + 2] = 11; P[q + 3] = 255; } continue; }
      const nx = N[a * 4] / 127.5 - 1, nz = N[a * 4 + 1] / 127.5 - 1, li = .70 + .26 * nz - .22 * nx, L = Math.max(st, kn * .72), w = 1 - L, f = [F[a * 4], F[a * 4 + 1], F[a * 4 + 2]]; for (let h = 0; h < 3; h++) { const pa = [222, 205, 172][h], y = (f[h] * .62 + pa * .38) * li; P[q + h] = y * w + [24, 17, 11][h] * L; } P[q + 3] = 255; }
    x.putImageData(I, 0, 0); const z = document.createElement("canvas"); z.width = W; z.height = H; const y = z.getContext("2d"); y.imageSmoothingQuality = "high"; y.drawImage(c, 0, 0, W, H); return { b: z, auf: (u, v) => [W / 2 + u * W / 2 / (e * W / H), H / 2 - (v - mz) * H / 2 / e], mass: H / 2 / e };
  }
  /* Ein Mech weit draussen vor dem Fenster, gezeichnet mit dem Licht aus land.js */
  fernMech(p, platz, h, dreh, m, gang) { const g = this.g, k = this.k, c = Math.cos(dreh), s = Math.sin(dreh), T = [[c * h, -s * h, 0, platz[0]], [s * h, c * h, 0, platz[1]], [0, 0, h, platz[2]]], R = { fahne: [] }, A = this.scheinA, B = this.rauchA; this.scheinA = []; this.rauchA = []; this.mechTeile(R, T, m, gang, 1, 0, 1); this.hinein(R); g.useProgram(p.p); g.uniformMatrix4fv(p.u.uVPk, false, k.VP); g.uniform1f(p.u.uLicht, 0);
    g.enable(g.DEPTH_TEST); g.depthFunc(g.LEQUAL); g.depthMask(true); g.clear(g.DEPTH_BUFFER_BIT); g.enable(g.BLEND); g.blendFunc(g.ONE, g.ONE_MINUS_SRC_ALPHA); this.zeichne(p, R); this.schein(this.scheinA, k.VP, k.o, k.q[0], k.q[1]); g.enable(g.BLEND); g.blendFunc(g.ONE, g.ONE_MINUS_SRC_ALPHA); g.disable(g.DEPTH_TEST); this.scheinA = A; this.rauchA = B; }
  /* Wie hoch und wie breit dieser Umbau wird */
  hoehe(m) { const G = this.gestell[m.gestell], q = (n, a) => a[2] + a[3] * (this.teile[n] ? this.teile[n].z[1] : .1); return Math.max(this.teile[G.n].z[1] * .96, q("r" + m.ruecken, G.ruecken), q("h" + m.kopf, G.kopf)); }
  breite(m) { const G = this.gestell[m.gestell]; return G.quer ? .58 : Math.max(.34, G.arm[1] + G.arm[3] * .15); }
  waehle(i) { this.wahl = i; }
  /* Vom Schirm auf die Kugel und zurueck */
  welt(P) { return [0, 1, 2].map(i => this.G[i] + this.R * (this.E[0][i] * P[0] + this.E[1][i] * P[1] + this.E[2][i] * P[2])); }
  punkt(lon, lat, hoehe = 0) { this.m = this.m || this.matrix(); const n = this.cam(vek(lon, lat)), P = n.map(x => x * (1 + hoehe)), q = this.k.schirm(this.welt(P)), a = this.auge || [0, 0, 3.2]; return { x: q.x, y: q.y, vorn: V.punkt(n, V.minus(a, n)) > .05, nx: P[0], ny: P[1], z: P[2] }; }
  ort(px, py) { if (!this.G) return null; const d = this.k.strahl(px, py), o = V.minus(this.k.o, this.G), b = V.punkt(o, d), q = b * b - V.punkt(o, o) + this.R * this.R; if (q < 0) return null; const t = -b - Math.sqrt(q), w = o.map((x, i) => (x + d[i] * t) / this.R), n = this.E.map(e => V.punkt(e, w)), P = (this.m || this.matrix()).map(z => V.punkt(z, n)); return [Math.atan2(P[0], P[2]) / RAD, Math.asin(klemm(P[1], -1, 1)) / RAD]; }
  sektor(px, py) { const o = this.ort(px, py); if (!o || !this.id) return 0; const i = Math.floor((o[0] / 360 + .5) * 1024) & 1023, j = klemm(Math.floor((.5 - o[1] / 180) * 512), 0, 511); return this.id[(j * 1024 + i) * 4]; }
  figur(px, py) { let b = null, d = 0; const r = this.radius(); d = Math.max(20, r * .085); const pr = (P, i, w) => { if (P[2] < .15) return; const q = this.k.schirm(this.welt(P)), e = Math.hypot(q.x - px, q.y - py) / w; if (e < d) { d = e; b = i; } }; for (const [i, a] of this.figuren) if (a.P && !a.fort) pr(a.P, i, 1); if (this.mech && this.mech.P) pr(V.mal(this.mech.P, 1.07), "mech", 1.25); return b; }
  radius() { const a = this.k.schirm(this.G), b = this.k.schirm(V.plus(this.G, V.mal(this.k.q[0], this.R))); return Math.abs(b.x - a.x) * 1.05; }
}
Object.assign(Kugel.prototype, { mx: [4, 24], mxB: [4, 24] });
Object.assign(window, { Kugel, vek, RAD, FIGUR_VS: OVS, FREMD });
}
