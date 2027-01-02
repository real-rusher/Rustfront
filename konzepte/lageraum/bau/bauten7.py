"""Bauwerke, Felsen und Truemmer fuer das Land vor dem Fenster, als echte Koerper. 1 Einheit = 100 m, oben +Z, Mitte am Boden bei 0,0.
   Gleiche Ausgabe wie die Mechteile (Ecken, Richtung, Umgebungsschatten, Stoff). Aufruf: bauten7.py [name ...]  ohne Namen: alle, nach web/karten/bauten7.json"""
import sys; sys.path.insert(0,"/home/claude/konzept/l5"); import mw6; from mw6 import *; import mech6b as MB
mw6.STOFF.update({"beton":16,"mauer":17,"rost":18,"fels":19,"blech":20,"fenster":21,"holzkohle":22,"nadel":23,"busch":24}); mw6.anfang(); S=mw6.S
ALLE=sys.argv[1:]
def masche(V,F,M):
    """Flaechen mit Stoff je Flaeche."""
    me=bpy.data.meshes.new("F"); me.from_pydata(V,[],F); namen=sorted(set(M)); [me.materials.append(S[n]) for n in namen]; me.polygons.foreach_set("material_index",[namen.index(m) for m in M]); o=bpy.data.objects.new("F",me); bpy.context.scene.collection.objects.link(o); return o
class Netz_:
    def __init__(s): s.V=[];s.F=[];s.M=[]
    def q(s,a,b,c,d,m): i=len(s.V); s.V+=[tuple(a),tuple(b),tuple(c),tuple(d)]; s.F.append((i,i+1,i+2,i+3)); s.M.append(m)
    def kiste(s,x0,x1,y0,y1,z0,z1,m,boden=False):
        a,b,c,d,e,f,g,h=[Vector(p) for p in((x0,y0,z0),(x1,y0,z0),(x1,y1,z0),(x0,y1,z0),(x0,y0,z1),(x1,y0,z1),(x1,y1,z1),(x0,y1,z1))]
        s.q(a,b,f,e,m); s.q(b,c,g,f,m); s.q(c,d,h,g,m); s.q(d,a,e,h,m); s.q(e,f,g,h,m); 
        if boden: s.q(d,c,b,a,m)
    def fertig(s): return masche(s.V,s.F,s.M)
def rau(a,b,s=0): v=math.sin(a*12.9898+b*78.233+s*37.719)*43758.5453; return v-math.floor(v)
def wel(x,s=0): i=math.floor(x); f=x-i; f=f*f*(3-2*f); return rau(i,0,s)*(1-f)+rau(i+1,0,s)*f
def hochhaus(bx,by,nf,sa=0,loch=((.5,.5,0),),weg=.35,eh=.040,fa=.046):
    """Ausgebranntes Hochhaus: Fassade aus Feldern mit tiefen Fenstern, oben weggerissen, mit Einschlagloechern; dahinter Decken, Stuetzen und der Kern."""
    r=random.Random(sa); N=Netz_(); nx,ny=max(3,round(bx/fa)),max(3,round(by/fa)); wx,wy=nx*fa/2,ny*fa/2; um=2*(nx+ny); krone=lambda u: nf*(1-weg*(.25+.75*wel(u/um*7+sa*3.1,sa))-.10*rau(int(u/2),1,sa))
    def steht(u,k): return k<krone(u) and not any(math.hypot(((u/um-lu+.5)%1-.5)*um*fa,(k-lk*nf)*eh)<lr*(.75+.5*rau(u,k,sa)) for lu,lk,lr in loch) and rau(u,k,sa+9)>.035
    seiten=[((-wx,-wy),(1,0),(0,-1),nx,0),((wx,-wy),(0,1),(1,0),ny,nx),((wx,wy),(-1,0),(0,1),nx,nx+ny),((-wx,wy),(0,-1),(-1,0),ny,2*nx+ny)]; offen=set()
    for (ox,oy),(ux,uy),(vx,vy),n,u0 in seiten:
        P=lambda a,t,z: Vector((ox+ux*a+vx*t,oy+uy*a+vy*t,z))
        for i in range(n):
            a0,a1=i*fa,(i+1)*fa; am=a0+fa*.16
            for k in range(nf):
                if not steht(u0+i,k): offen.add(k); continue
                z0,z1=k*eh,(k+1)*eh; zb=z0+eh*(.34 if k else .05); t=-.011
                N.q(P(am,0,z0),P(a1,0,z0),P(a1,0,zb),P(am,0,zb),"beton"); N.q(P(am,0,zb),P(a1,0,zb),P(a1,t,zb),P(am,t,zb),"beton")
                N.q(P(am,t,zb),P(a1,t,zb),P(a1,t,z1),P(am,t,z1),"fenster" if rau(u0+i,k,sa+4)>.30 else "dunkel")
                N.q(P(a0,.004,z0),P(am,.004,z0),P(am,.004,z1),P(a0,.004,z1),"beton"); N.q(P(am,.004,z0),P(am,t,z0),P(am,t,z1),P(am,.004,z1),"beton"); 
    for k in sorted(offen|{0}):                              # Geschossdecken, wo man hineinsieht
        u=[krone(q) for q in range(0,um,2)]; h=k/max(u); 
        if k<max(u)*1.02: s=1 if k<sum(u)/len(u) else .55+.45*rau(k,2,sa); q=(rau(k,3,sa)-.5)*.3*wx if s<1 else 0; N.kiste(-wx*s+q+.004,wx*s+q-.004,-wy*s+.004,wy*s-.004,k*eh-.004,k*eh+.002,"mauer",True)
    hk=min(nf*1.02,max(krone(q) for q in range(um))*1.05)*eh; N.kiste(-wx*.24,wx*.20,-wy*.22,wy*.26,0,hk,"mauer")
    for i in range(-1,2):
        for j in(-1,1): h=krone((i+1)*nx//2 if j<0 else nx+ny+(1-i)*nx//2)*eh*(.94+.12*r.random()); N.kiste(i*wx*.66-.006,i*wx*.66+.006,j*wy*.62-.006,j*wy*.62+.006,0,h,"mauer")
    N.fertig()
    for q in range(26):                                      # Bewehrung und Traeger an der Bruchkante
        u=r.randrange(um); z=krone(u)*eh; s=0 if u<nx else 1 if u<nx+ny else 2 if u<2*nx+ny else 3; (ox,oy),(ux,uy),(vx,vy),n,u0=seiten[s]; p=Vector((ox+ux*(u-u0+r.random())*fa,oy+uy*(u-u0+r.random())*fa,z-.01)); stab(p,p+Vector((r.uniform(-.03,.03),r.uniform(-.03,.03),r.uniform(.02,.085))),.0011 if q%4 else .0026,"rost",4)
def schutt(x,y,rr,n,sa=0,mat=("mauer","mauer","beton","rost")):
    r=random.Random(sa)
    for k in range(n): a,d=r.uniform(0,6.28),rr*math.sqrt(r.random()); g=r.uniform(.015,.06)*(1.3-d/rr); K(x+math.cos(a)*d,y+math.sin(a)*d*.7,g*.25,g*r.uniform(.8,2.2),g,g*r.uniform(.25,.8),r.choice(mat),0,(r.uniform(-.6,.6),r.uniform(-.6,.6),r.uniform(0,3)))
def turm1(): hochhaus(.44,.34,34,1,((.10,.62,.16),(.60,.30,.10)),.42); schutt(0,-.24,.34,22,1)
def turm2(): hochhaus(.34,.34,27,2,((.15,.45,.20),),.55); schutt(.05,-.22,.30,18,2); stab((.16,-.18,.02),(.34,-.30,.42),.012,"rost",6); stab((.20,-.17,.02),(.36,-.26,.30),.008,"rost",6)
def turm3(): hochhaus(.62,.26,19,3,((.08,.5,.13),(.35,.7,.12),(.62,.4,.14)),.36); schutt(0,-.22,.42,26,3)
def block1(): unter(lambda: hochhaus(.40,.26,23,4,((.2,.5,.15),),.30),Matrix.Translation((.02,0,-.06))@Matrix.Rotation(.27,4,"Y")@Matrix.Rotation(.06,4,"X")); schutt(-.16,-.10,.36,34,4); K(-.34,-.10,.06,.34,.24,.11,"beton",0,(.10,.22,.3))
def stadtfern():
    """Die tote Megastadt am Horizont. Breite etwa 3,6. Sockel, Scheiben, Tuerme mit Absaetzen, oben alles zerrissen."""
    N=Netz_(); r=random.Random(21); dach=lambda x: .30+.62*math.exp(-((x+.62)/.34)**2)+.46*math.exp(-((x-.78)/.30)**2)+.22*math.exp(-((x-.1)/.25)**2)
    def turm(x,y,b,t,h,n,riss):
        z=0; q=1.
        for i in range(n):
            hh=h*((i+1)/n)**.8; N.kiste(x-b*q/2,x+b*q/2,y-t*q/2,y+t*q/2,z,hh if i<n-1 else hh*(1-riss),"beton")
            if i==n-1:
                m=max(3,round(b*q/.016)); hk=[hh*(1-riss*(.05+.95*wel(k*.8+x*40,7))) for k in range(m)]
                for k in range(m): N.kiste(x-b*q/2+b*q*k/m,x-b*q/2+b*q*(k+1)/m,y-t*q/2,y+t*q/2,hh*(1-riss)-.002,hk[k],"beton")
                if r.random()<.35: a=x+b*q*r.uniform(-.3,.3); N.kiste(a-.002,a+.002,y-.002,y+.002,hh*(1-riss),hh*(1+r.uniform(.05,.30)),"rost")
            z=hh; q*=r.uniform(.66,.86)
    for k in range(70): x=r.uniform(-1.75,1.75); b=r.uniform(.07,.22); N.kiste(x-b/2,x+b/2,-.3+r.random()*.2,.25,0,r.uniform(.03,.11)*(.5+dach(x)),"beton")
    for k in range(95): x=r.gauss(r.choice((-.62,-.62,.1,.78,.78)),.33); x=max(-1.7,min(1.7,x)); b=r.uniform(.035,.085); turm(x,r.uniform(-.3,.3),b,r.uniform(.04,.08),dach(x)*r.uniform(.28,.80),r.choice((1,1,2,3)),r.choice((.05,.12,.35)))
    for x,b,h in((-.78,.13,.98),(-.60,.10,1.16),(-.47,.12,.80),(.70,.14,.90),(.90,.10,.74),(.05,.12,.56)): turm(x,-.05,b,.09,h,4,.30)
    for c,h in((-1.12,.70),(1.28,.62)):                       # zwei Gittertuerme, schief abgebrochen
        for q in(-1,1): N.kiste(c+q*.022-.006,c+q*.022+.006,-.01,.01,0,h if q<0 else h*.86,"rost")
        for z in range(int(h*12)): N.kiste(c-.026,c+.026,-.006,.006,z/12+.03,z/12+.040,"rost")
        N.kiste(c-.060,c+.060,-.05,.05,h*.62,h*.645,"rost")
    N.fertig()
def ringfern():
    """Abgestuerzter Ring, halb im Boden."""
    n=54; N=Netz_()
    for k in range(n):
        if k in(7,8,21,22,23,40): continue
        a0,a1=[2*PI*(k+q)/n for q in(.03,.97)]
        for r0,r1,y in((.94,1.0,.055),):
            p=lambda r_,a,y_: Vector((r_*math.cos(a),y_,r_*math.sin(a))); d=.94+.03*rau(k,1)
            N.q(p(r1,a0,-y),p(r1,a1,-y),p(r1,a1,y),p(r1,a0,y),"blech"); N.q(p(r0,a0,-y),p(r0,a0,y),p(r0,a1,y),p(r0,a1,-y),"rost"); N.q(p(r0,a0,-y),p(r0,a1,-y),p(r1,a1,-y),p(r1,a0,-y),"blech"); N.q(p(r0,a0,y),p(r1,a0,y),p(r1,a1,y),p(r0,a1,y),"blech")
            if k%3==0: N.q(p(.80,a0,-.012),p(.80,a0+.02,-.012),p(.94,a0+.02,-.012),p(.94,a0,-.012),"rost")
    N.fertig(); [stab((.80*math.cos(a),0,.80*math.sin(a)),(.80*math.cos(a+.118),0,.80*math.sin(a+.118)),.010,"rost",5) for a in[k*.1164 for k in range(54) if k not in(8,9,22,23)]]
def schlot_(x,y,h,r,voll=True): Z(x,y,h/2,r,h,"mauer",e=20,f=0); [Z(x,y,h*q,r*1.10,h*.018,"rost",e=20,f=0) for q in(.48,.72,.97)]; leiter((x,y-r*1.06,0),(x,y-r*1.06,h)) if h<.9 else None
def tank(x,y,r,h): Z(x,y,h/2,r,h,"rost",e=30,f=.002); [Z(x,y,h*q,r*1.02,h*.03,"metall",e=30,f=0) for q in(.33,.66,.97)]; kugel(x,y,h*.98,r*.99,S["rost"],.22,ecken=24) if h<.25 else None; stab((x+r,y-r*.2,0),(x+r*.2,y-r,h),h*.012,"metall",4); gelaender([(x+r*.98*math.cos(a),y+r*.98*math.sin(a),h) for a in[k*.524 for k in range(13)]],.016)
def rohrleitung(p,r,s=True): zug(p,r,"rost",12); [(Z(q[0],q[1],q[2]/2,r*.5,q[2],"metall",e=6,f=0),Z(q[0],q[1],q[2],r*1.22,r*.5,"metall","X",12,0)) for q in p if s]
def raffinerie(k=1.5):
    [tank(dx*k,dy*k,r*k,h*k) for dx,dy,r,h in((-.34,.05,.10,.16),(-.12,.12,.10,.16),(.10,.02,.085,.20),(.34,.10,.12,.12))]
    for dx,h in((-.22,.62),(.0,.80),(.22,.50)): schlot_(dx*k,.2*k,h*k,.020*k)
    for z in(.08,.14,.22): rohrleitung([((-.45+q*.15)*k,-.06*k,z*k) for q in range(7)],.009*k)
    for q in range(-3,4): stab((q*.13*k,.1*k,0),(q*.13*k,.1*k,.34*k),.006*k,"metall",5); stab((q*.13*k,-.02*k,0),(q*.13*k,-.02*k,.34*k),.006*k,"metall",5); stab((q*.13*k,.1*k,.17*k),(q*.13*k,-.02*k,.34*k),.003*k,"metall",4)
    for z in(.17,.34):
        for y in(.1,-.02): stab((-.40*k,y*k,z*k),(.40*k,y*k,z*k),.005*k,"metall",5)
        gelaender([(-.40*k,-.02*k,z*k),(.40*k,-.02*k,z*k)],.022*k)
    Z(.47*k,-.02*k,.33*k,.008*k,.66*k,"metall",e=10,f=0); Z(.47*k,-.02*k,.665*k,.013*k,.02*k,"glut",e=10,f=0)      # Fackel
    Z(-.50*k,-.02*k,.13*k,.05*k,.26*k,"rost",e=22,f=0); kugel(-.50*k,-.02*k,.27*k,.052*k,S["rost"],.8,ecken=22)
def mast(h=.62):
    f=lambda z: h*.10*(1-z/h*.82)
    for a in range(4):
        sx,sy=((1,1),(-1,1),(-1,-1),(1,-1))[a]; tx,ty=((-1,1),(-1,-1),(1,-1),(1,1))[a]; stab((sx*f(0),sy*f(0),0),(sx*f(h),sy*f(h),h),h*.0065,"metall",4)
        for k in range(7): z0,z1=h*k/7,h*(k+1)/7; stab((sx*f(z0),sy*f(z0),z0),(tx*f(z1),ty*f(z1),z1),h*.0036,"metall",3)
    for z,l in((.74,.26),(.90,.20)):
        stab((-h*l,0,h*z),(h*l,0,h*z),h*.006,"metall",4); [stab((q*h*l,0,h*z),(0,0,h*(z+.07)),h*.0036,"metall",3) for q in(-1,1)]; [stab((q*h*l*w,0,h*z),(q*h*l*w,0,h*(z-.035)),h*.004,"messing",4) for q in(-1,1) for w in(.55,1)]
def mastk(): unter(mast,Matrix.Translation((-.22,0,.02))@Matrix.Rotation(1.05,4,"Y")@Matrix.Rotation(.1,4,"X"))
def bunker():
    block(-.25,.25,.58,0,.30,"mauer",.02,-.20,.16,.52) if 0 else None
    H([(x,y,z) for x,y,z in((-.62,-.34,0),(.62,-.34,0),(.62,.30,0),(-.62,.30,0),(-.52,-.20,.30),(.52,-.20,.30),(.52,.24,.30),(-.52,.24,.30))],"mauer",.012); H([(x,y,z) for x,y,z in((-.36,-.18,.29),(.36,-.18,.29),(.36,.20,.29),(-.36,.20,.29),(-.30,-.09,.43),(.30,-.09,.43),(.30,.16,.43),(-.30,.16,.43))],"mauer",.010)
    for k in range(6): K(-.40+k*.16,-.262,.165,.095,.05,.032,"dunkel",0,(.46,0,0)); K(-.40+k*.16,-.262,.192,.115,.06,.012,"mauer",0,(.46,0,0))
    Z(.06,.04,.455,.15,.05,"metall",e=26); H([(.06+x,.04+y,.48+z) for x,y,z in((-.11,-.12,0),(.11,-.12,0),(.13,.12,0),(-.13,.12,0),(-.08,-.08,.10),(.08,-.08,.10),(.09,.10,.10),(-.09,.10,.10))],"lack",.006)
    for q in(-.040,.040): stab((.06+q,-.05,.53),(.06+q,-.52,.60),.014,"metall",12); stab((.06+q,-.06,.53),(.06+q,-.20,.553),.021,"dunkel",12); stab((.06+q,-.50,.597),(.06+q,-.545,.604),.019,"metall",12)
    for k in range(15): x,y=-.84+k*.12,-.56+.05*math.sin(k*2.1); [stab((x-.022,y+q,-.01),(x+.022,y-q,.055),.0040,"rost",4) for q in(-.014,.014)]; stab((x+.022,y,-.01),(x-.022,y,.055),.0040,"rost",4)
    for k in range(3): stab((.30+k*.03,.18,.28),(.30+k*.03,.18,.56+.05*k),.0016,"metall",4)
def bahn():
    for k in range(9):
        x=-1.36+k*.34
        if k==5: K(x,-.05,.05,.07,.16,.12,"mauer",.006,(.2,.1,.4)); continue
        H([(x+a,b,z) for a,b,z in((-.05,-.10,0),(.05,-.10,0),(.05,.10,0),(-.05,.10,0),(-.030,-.06,.36),(.030,-.06,.36),(.030,.06,.36),(-.030,.06,.36))],"mauer",.004); K(x,0,.385,.10,.26,.05,"mauer",.006)
    K(-.72,0,.435,1.42,.20,.05,"mauer",.004); K(1.02,0,.435,.84,.20,.05,"mauer",.004); K(.22,-.02,.30,.52,.19,.05,"mauer",.004,(.05,.62,0)); [stab((-1.43,q,.468),(-.02,q,.468),.005,"metall",4) for q in(-.05,.05)]; [stab((.62,q,.468),(1.43,q,.468),.005,"metall",4) for q in(-.05,.05)]
    for y in(-.095,.095): gelaender([(-1.43,y,.46),(-.02,y,.46)],.022); gelaender([(.62,y,.46),(1.43,y,.46)],.022)
    def wagen(T,m):
        def f():
            H([(x,y,z) for x in(-.128,.128) for y,z in((-.050,.02),(.050,.02),(.056,.10),(-.056,.10),(.040,.130),(-.040,.130))],m,.004); [K(-.096+q*.048,s*.0555,.082,.032,.004,.026,"fenster",0) for q in range(5) for s in(-1,1)]; [Z(x,s*.046,.014,.014,.012,"metall","Y",12,0) for x in(-.09,-.05,.05,.09) for s in(-1,1)]; K(0,0,.012,.24,.07,.018,"dunkel",0)
        unter(f,T)
    for k in range(4): wagen(Matrix.Translation((-1.20+k*.272,0,.462)),"lack" if k%2 else "zweit")
    wagen(Matrix.Translation((-.07,-.01,.44))@Matrix.Rotation(.46,4,"Y")@Matrix.Translation((0,0,.01)),"lack"); wagen(Matrix.Translation((.24,-.14,.05))@Matrix.Rotation(.5,4,"Z")@Matrix.Rotation(1.15,4,"X"),"zweit"); [stab((.02+q*.05,(-1)**q*.05,.44),(.06+q*.06,(-1)**q*.06,.33-.02*q),.0016,"rost",4) for q in range(7)]
def rohr_(): rohrleitung([(-1.45,0,.14),(-1.1,-.01,.15),(-.75,-.01,.15),(-.4,.02,.15),(-.08,.01,.15),(.12,0,.15)],.050); rohrleitung([(.42,-.05,.03),(.62,-.02,.13),(.85,0,.15),(1.15,.03,.15),(1.45,.05,.15)],.050); stab((.118,0,.15),(.15,0,.15),.058,"metall",16); stab((.13,0,.15),(.155,0,.15),.046,"dunkel",16); gelaender([(-1.4,-.05,.205),(.1,-.05,.205)],.018)
def radar():
    T=Matrix.Translation((-.05,0,.50))@Matrix.Rotation(-1.9,4,"Z")@Matrix.Rotation(.95,4,"Y"); n=36; RR=(.0,.12,.24,.36,.48,.60,.72)
    def schuessel():
        N=Netz_(); p=lambda R,a,d=0: Vector((R*math.cos(a),R*math.sin(a),.62*R*R-d))
        for k in range(6):
            for a in range(n):
                if (k==5 and a in(3,4,5,6,11,19,20,21,22)) or (k==4 and a in(4,5,20,21)) or (k==3 and a==21) or rau(k,a,5)<.03: continue
                a0,a1=a*2*PI/n+.008,(a+1)*2*PI/n-.008; N.q(p(RR[k]+.002,a0),p(RR[k+1]-.002,a0),p(RR[k+1]-.002,a1),p(RR[k]+.002,a1),"blech"); N.q(p(RR[k]+.002,a1,.004),p(RR[k+1]-.002,a1,.004),p(RR[k+1]-.002,a0,.004),p(RR[k]+.002,a0,.004),"rost")
        N.fertig()
        for a in range(0,n,3): q=a*2*PI/n; zug([tuple(p(R,q,.030-.02*R)) for R in(.02,.24,.48,.72)],.0075,"rost",4); zug([tuple(p(R,q,.075-.07*R)) for R in(.05,.30,.60)],.0045,"rost",4)
        for R in(.24,.48,.70): zug([tuple(p(R,a*2*PI/24,.030-.02*R)) for a in range(25)],.0055,"rost",4)
        [stab(tuple(p(.66,q)),(0,0,.62),.010,"metall",5) for q in(.3,2.4,4.5)]; Z(0,0,.64,.05,.10,"rost",e=16); Z(0,0,.70,.03,.05,"metall",e=14)
    unter(schuessel,T); [stab((q*.30,.15,0),(-.02,0,.46),.028,"metall",8) for q in(-1,1)]; stab((0,-.35,0),(-.02,0,.46),.028,"metall",8); [stab((q*.15,.075,.23),(-.01,-.175,.23),.010,"metall",5) for q in(-1,1)]; Z(-.02,0,.47,.07,.10,"rost",e=18); H([(.35,-.20,0),(.75,-.20,0),(.75,.08,0),(.35,.08,0),(.36,-.18,.19),(.74,-.18,.19),(.74,.07,.19),(.36,.07,.19)],"mauer",.008); reihe(.40,-.203,.11,7,.05,c=.030,a=.030,m="fenster",luecke=99); gelaender([(.36,-.19,.19),(.74,-.19,.19),(.74,.07,.19)],.018)
def kran():
    for x in(-.34,.34):
        for y in(-.12,.12): stab((x*1.25,y*1.3,0),(x,y,.78),.026,"lack",4); K(x*1.25,y*1.3,.02,.09,.06,.04,"metall",.004)
        stab((x*1.14,-.14,.36),(x*1.14,.14,.36),.016,"lack",4); [stab((x*1.25,q*.15,0),(x,-q*.12,.78),.010,"lack",4) for q in(-1,1)]; leiter((x*1.25-.03,-.16,.0),(x-.03,-.13,.78))
    for q in(-.12,.12): stab((-.40,q,.80),(.40,q,.80),.028,"lack",4)
    for y in(-.06,.06):
        stab((-.95,y,.92),(.55,y,.92),.014,"lack",4); stab((-.95,y*.3,1.05),(.55,y*.3,1.05),.012,"lack",4); [(stab((-.95+k*.1,y,.92),(-.90+k*.1,y*.3,1.05),.006,"lack",4),stab((-.90+k*.1,y*.3,1.05),(-.85+k*.1,y,.92),.006,"lack",4)) for k in range(15)]
    gelaender([(-.95,-.08,.925),(.55,-.08,.925)],.022); stab((.16,-.05,1.04),(.10,0,1.42),.018,"lack",4); stab((.16,.05,1.04),(.10,0,1.42),.018,"lack",4); [stab((.10,0,1.40),(x,0,1.06),.0050,"gummi",4) for x in(-.90,-.45,.52)]; H([(.24,-.11,.90),(.50,-.11,.90),(.50,.11,.90),(.24,.11,.90),(.25,-.10,1.06),(.49,-.10,1.06),(.49,.10,1.06),(.25,.10,1.06)],"zweit",.006); K(-.04,-.09,.84,.10,.07,.09,"lack",.006); K(-.04,-.127,.845,.08,.004,.05,"fenster",0)
    for q in(-.03,.03): stab((-.66+q,0,.92),(-.66+q*1.6,0,.31),.0028,"gummi",4)
    def cont(x,y,z,m,d): unter(lambda: (K(0,0,0,.26,.105,.11,m,.003),[K(-.118+k*.0168,s*.053,0,.006,.004,.096,"dunkel",0) for k in range(15) for s in(-1,1)]),Matrix.Translation((x,y,z))@Matrix.Rotation(d[2],4,"Z")@Matrix.Rotation(d[1],4,"Y"))
    cont(-.66,0,.25,"rost",(0,.10,.1)); [cont(-.62+k*.30,-.38+.06*math.sin(k*2),.052+.11*(k==2)*0,("rost","lack","zweit")[k%3],(0,.02*k,.3*math.sin(k))) for k in range(5)]; cont(-.36,-.36,.163,"lack",(0,0,.2)); cont(.26,-.37,.163,"zweit",(0,.05,-.1))
def felsen(sa,B_,T_,H_,n=56,m=18,turm=.8):
    """Tafelberg oder Felsnadel: gestapelte, ausgewaschene Schichten mit Geroellfuss."""
    V=[];F=[]; no=lambda a,z,s: wel(a*2.3+s,sa+s)*.5+wel(a*5.1+s*3,sa+1+s)*.3+wel(a*11+z*4+s,sa+2)*.2
    for j in range(m+1):
        v=j/m; z=H_*(v**1.15); sch=.5+.5*math.sin(v*23+sa); pr=(1-turm*.42*min(1,v*1.5))*(1+.06*sch) if v>.12 else 1.0+(.12-v)*5.2
        for i in range(n):
            a=i/n*2*PI; u=i/n*8; k=(wel(u,sa)*(1-i/n)+wel(u-8,sa)*(i/n)); k2=(wel(u*3.1,sa+5)*(1-i/n)+wel((u-8)*3.1,sa+5)*(i/n)); k3=rau(i,j,sa); r=pr*(.72+.44*k+.20*k2*(1 if v>.1 else .4)+.030*k3); dz=(k2-.5)*H_*.05 if 0<j<m else (-.05*H_ if j==0 else (k-.5)*H_*.12); V.append((math.cos(a)*B_*r,math.sin(a)*T_*r,z+dz))
    for j in range(m):
        for i in range(n): a,b=j*n+i,j*n+(i+1)%n; F.append((a,b,b+n,a+n))
    V.append((0,0,H_*1.02)); c=len(V)-1; F+=[(m*n+i,m*n+(i+1)%n,c) for i in range(n)]; o=masche(V,F,["fels"]*len(F)); o.data.polygons.foreach_set("use_smooth",[False]*len(F))
def geroell(sa=7,n=16):
    r=random.Random(sa)
    for k in range(n): a,d=r.uniform(0,6.28),.16*math.sqrt(r.random()); g=r.uniform(.010,.045)*(1.4-d*4); H([(math.cos(a)*d+r.gauss(0,g),math.sin(a)*d+r.gauss(0,g),max(-.01,r.gauss(g*.5,g*.5))) for _ in range(11)],"fels",0)
def schrott(sa=5):
    r=random.Random(sa)
    for k in range(46): a,d=r.uniform(0,6.28),.34*math.sqrt(r.random()); z=.16*(1-d/.36)*r.random(); g=r.uniform(.03,.11); K(math.cos(a)*d,math.sin(a)*d*.8,z+.01,g,g*r.uniform(.3,.8),g*r.uniform(.05,.3),r.choice(("rost","rost","lack","metall","zweit","dunkel")),0,(r.uniform(-1,1),r.uniform(-1,1),r.uniform(0,3)))
    for k in range(16): a=r.uniform(0,6.28); p=Vector((math.cos(a)*r.uniform(0,.26),math.sin(a)*r.uniform(0,.2),0)); stab(p,p+Vector((r.uniform(-.12,.12),r.uniform(-.12,.12),r.uniform(.08,.30))),r.uniform(.003,.010),r.choice(("rost","metall")),5)
    [Z(r.uniform(-.25,.25),r.uniform(-.2,.2),r.uniform(.02,.12),r.uniform(.02,.05),r.uniform(.03,.10),"gummi",r.choice("XYZ"),14,0) for _ in range(5)]
def kegel(p,q,r0,r1,m,n=5):
    """Ast oder Stamm: unten dicker als oben."""
    p,q=Vector(p),Vector(q); d=(q-p).normalized(); a=d.cross(Vector((.3,.2,1)) if abs(d.z)<.9 else Vector((1,.1,0))).normalized(); b=d.cross(a); N=Netz_()
    for k in range(n):
        u,v=2*PI*k/n,2*PI*(k+1)/n; f=lambda w,r_,c: c+(a*math.cos(w)+b*math.sin(w))*r_; N.q(f(u,r0,p),f(v,r0,p),f(v,r1,q),f(u,r1,q),m)
    N.fertig()
def baum(sa,h,aeste):
    """Toter Baum: Stamm und kahle Aeste."""
    r=random.Random(sa); P=Vector((0,0,-.01)); R=h*.030; k=7
    for i in range(k):
        Q=P+Vector((r.gauss(0,h*.022),r.gauss(0,h*.022),h/k)); kegel(P,Q,R,R*.78,"dunkel",5)
        if i>1:
            for _ in range(aeste):
                w=r.uniform(0,6.28); l=h*r.uniform(.14,.30)*(1.15-i/k); M=Q+Vector((math.cos(w)*l*.6,math.sin(w)*l*.6,l*.42)); E_=M+Vector((math.cos(w+r.uniform(-.7,.7))*l*.45,math.sin(w+r.uniform(-.7,.7))*l*.45,l*.40)); kegel(Q,M,R*.45,R*.24,"dunkel",3); kegel(M,E_,R*.24,R*.06,"dunkel",3)
        P=Q; R*=.78
def tanne(sa=2,h=.20):
    r=random.Random(sa); N=Netz_(); n=9; kegel((0,0,-.01),(0,0,h*.3),h*.022,h*.016,"dunkel",5)
    for j in range(6):
        z0=h*(.10+.135*j); z1=z0+h*.24; R=h*.21*(1-j/6.6)
        for k in range(n):
            a0,a1=2*PI*k/n+j*.4,2*PI*(k+1)/n+j*.4; q0,q1=R*r.uniform(.72,1.12),R*r.uniform(.72,1.12); N.q((math.cos(a0)*q0,math.sin(a0)*q0,z0-h*.03*r.random()),(math.cos(a1)*q1,math.sin(a1)*q1,z0-h*.03*r.random()),(math.cos(a1)*R*.06,math.sin(a1)*R*.06,z1),(math.cos(a0)*R*.06,math.sin(a0)*R*.06,z1),"nadel")
    N.fertig()
def haus(sa,bx,by,h,dach=False):
    """Kleines Haus ohne Dach, Waende weggebrochen, Fensterloecher."""
    r=random.Random(sa); N=Netz_(); d=.006
    def wand(p,q,aus):
        p,q=Vector(p),Vector(q); v=q-p; n=max(4,round(v.length/.016)); u=v/n; w=Vector(aus)*d
        for i in range(n):
            t=(i+.5)/n; hh=h*(1-.75*max(0,wel(t*3+sa,sa)-.35)/.65); a=p+u*i; b=a+u; fen=i%3==1 and hh>h*.55
            for z0,z1 in(((0,h*.30),(h*.62,hh)) if fen else ((0,hh),)):
                if z1<=z0: continue
                o=[Vector((c.x,c.y,z)) for c,z in((a,z0),(b,z0),(b,z1),(a,z1))]; N.q(*o,"mauer"); N.q(*[c-w for c in(o[1],o[0],o[3],o[2])],"mauer"); N.q(o[3],o[2],o[2]-w,o[3]-w,"mauer"); N.q(o[1],o[1]-w,o[2]-w,o[2],"mauer"); N.q(o[0]-w,o[0],o[3],o[3]-w,"mauer")
    x,y=bx/2,by/2; wand((-x,-y,0),(x,-y,0),(0,-1,0)); wand((x,-y,0),(x,y,0),(1,0,0)); wand((x,y,0),(-x,y,0),(0,1,0)); wand((-x,y,0),(-x,-y,0),(-1,0,0)); N.fertig()
    for k in range(4): a=-x+bx*(k+.5)/4; stab((a,-y,h*.95),(a+r.uniform(-.01,.01),y*r.uniform(-.2,1),h*r.uniform(.5,1.25)),.0018,"holzkohle",4)
    K(x*.7,y*.8,h*.65,.014,.014,h*1.5,"mauer",0); schutt(0,-y*1.1,bx*.55,9,sa)
def halle():
    """Werkhalle mit Saegezahndach, halb abgedeckt."""
    for k in range(5):
        x=-.40+k*.20
        if k!=3: H([(x-.1,-.16,0),(x+.1,-.16,0),(x+.1,.16,0),(x-.1,.16,0),(x-.1,-.16,.13),(x+.1,-.16,.13),(x+.1,.16,.13),(x-.1,.16,.13)],"blech",0); H([(x-.1,-.165,.13),(x-.1,.165,.13),(x-.1,-.165,.20),(x-.1,.165,.20),(x+.1,-.165,.13),(x+.1,.165,.13)],"blech",0); [K(x-.102,-.12+q*.06,.165,.003,.046,.045,"fenster",0) for q in range(5)]
        else: [stab((x+a,q*.16,0),(x+a,q*.16,.14),.004,"rost",4) for a in(-.1,0,.1) for q in(-1,1)]; [stab((x+a,-.16,.14),(x+a,.16,.14),.004,"rost",4) for a in(-.1,0,.1)]; [stab((x+a,-.16,.14),(x+a+.1,.16,.14),.002,"rost",4) for a in(-.1,0)]
        for q in range(4): K(x-.075+q*.05,-.163,.070,.030,.004,.05,"fenster" if (k+q)%3 else "dunkel",0)
    schlot_(.56,.05,.42,.020); schutt(.22,-.08,.20,16,9,("blech","rost","mauer")); K(-.56,-.05,.05,.12,.16,.10,"mauer",0)
def seil():
    """Vier Leitungen zwischen zwei Masten, entlang +Y, Laenge 1, Masthoehe .62."""
    h=.62
    for dx,z in((-.26,.705),(.26,.705),(-.20,.865),(.20,.865)): p=[(dx*h,k/12,h*z-.085*math.sin(math.pi*k/12)) for k in range(13)]; zug(p,.0011,"gummi",3)
def flieger():
    """Kanonenboot: gedrungener Rumpf, vier schwenkbare Duesen, Leitwerk. Laenge .30, vorn +X."""
    H([(x,s*y,z) for s in(-1,1) for x,y,z in((.15,.014,-.012),(.15,.012,.006),(.10,.028,-.022),(.085,.026,.022),(-.07,.034,-.024),(-.08,.030,.026),(-.14,.014,.004),(-.14,.014,.022))],"lack",.003); H([(x,s*y,z) for s in(-1,1) for x,y,z in((.128,.010,.004),(.092,.018,.020),(.070,.018,.034),(.050,.018,.024))],"glas",.002); stab((-.10,0,.012),(-.20,0,.022),.010,"zweit",8); H([(x,s*.002,z) for s in(-1,1) for x,z in((-.16,.02),(-.215,.02),(-.235,.072),(-.205,.072))],"lack",.001); K(-.205,0,.030,.030,.095,.004,"zweit",.001)
    for s in(-1,1):
        H([(x,s*y,z) for x,y,z in((.055,.024,.014),(-.03,.024,.014),(-.02,.105,.022),(.035,.105,.022),(.050,.024,.022),(-.03,.024,.022),(-.02,.105,.027),(.035,.105,.027))],"lack",.001)
        for x,y,z in((.008,.112,.022),(-.115,.050,.014)): Z(x,s*y,z,.0195,.052,"metall",e=16,f=.002); Z(x,s*y,z-.027,.015,.005,"glut",e=14,f=0); Z(x,s*y,z+.026,.016,.004,"dunkel",e=14,f=0)
        stab((-.08,s*.03,.012),(-.115,s*.05,.014),.006,"metall",6); stab((.03,s*.066,.008),(.095,s*.066,.008),.004,"metall",8); Z(.01,s*.066,.008,.010,.045,"dunkel","X",10); [stab((-.005+q*.0,s*.088+q*.007,.010),(.045,s*.088+q*.007,.010),.0032,"zweit",6) for q in(-1,1)]; licht_(-.012,s*.124,.024,.004,.003,.004)
    Z(.11,0,-.026,.009,.012,"dunkel",e=10); stab((.11,0,-.030),(.165,0,-.034),.0026,"metall",6); licht_(.1505,0,-.003,.002,.014,.004)
def sperre():
    """Panzersperren in einer Reihe, dazu Drahtverhau."""
    for k in range(9):
        x,y=-.36+k*.09,.02*math.sin(k*2.3); [stab((x-.014,y+q,-.002),(x+.014,y-q,.030),.0022,"rost",4) for q in(-.010,.010)]; stab((x+.014,y,-.002),(x-.014,y,.030),.0022,"rost",4)
    for k in range(10): x=-.40+k*.09; stab((x,-.05,0),(x+.004,-.05,.022),.0010,"holzkohle",3)
    zug([(-.40+k*.03,-.05+.003*math.sin(k*2),.018+.003*math.cos(k*3)) for k in range(28)],.0005,"rost",3)
def kies(sa=2):
    """Ganz kleiner Brocken, zu Tausenden gestreut."""
    r=random.Random(sa); H([(r.gauss(0,.55),r.gauss(0,.55),max(-.25,r.gauss(.25,.35))) for _ in range(9)],"fels",0)
def busch(sa=4):
    r=random.Random(sa); N=Netz_()
    for k in range(6):                                       # unten breit, oben zerzaust: eine flache Kuppel aus Lappen
        a=k/6*6.28+r.uniform(-.3,.3); R=r.uniform(.7,1.15); h=r.uniform(.30,.62); c,s_=math.cos(a),math.sin(a); N.q((c*R-s_*.55,s_*R+c*.55,-.1),(c*R+s_*.55,s_*R-c*.55,-.1),(c*R*.45+s_*.38,s_*R*.45-c*.38,h*r.uniform(.8,1.1)),(c*R*.45-s_*.38,s_*R*.45+c*.38,h),"busch")
    N.fertig()
FIG=None
def leicht(n,anteil):
    """Leichte Fassung eines Fahrzeugs vom Globus: draussen ist es nur ein paar Punkte gross."""
    global FIG
    if FIG is None:
        j=json.load(open("/home/claude/konzept/l5/web/karten/figuren6.json")); roh=gzip.decompress(base64.b64decode(j["d"])); st=0; FIG={}
        for e in j["kopf"]["t"]:
            v,k=e["v"],e["i"]; P=np.frombuffer(roh,"<i2",v*3,st).reshape(3,v).astype(np.int64).cumsum(1); P=((P+32768)%65536-32768).T/16384; b=np.frombuffer(roh,np.uint8,v*6,st+v*6).reshape(6,v); I=np.frombuffer(roh,"<i2",k,st+v*12).astype(np.int64).cumsum()%65536; FIG[e["n"]]=(P,b[4].copy(),I.reshape(-1,3)); st+=v*12+k*2
    P,M,I=FIG[n]; name={v:k for k,v in mw6.STOFF.items()}; o=masche([tuple(q) for q in P],[tuple(int(x) for x in q) for q in I],[name[int(M[q[0]])] for q in I]); bm=bmesh.new(); bm.from_mesh(o.data); bmesh.ops.remove_doubles(bm,verts=bm.verts,dist=.0012); bmesh.ops.dissolve_limit(bm,angle_limit=.06,verts=bm.verts,edges=bm.edges,delimit={"MATERIAL"}); bmesh.ops.triangulate(bm,faces=bm.faces); bm.to_mesh(o.data); bm.free(); q=o.modifiers.new("D","DECIMATE"); q.ratio=min(1,anteil/max(1,len(o.data.polygons)))
L=dict(g_turm1=turm1,g_turm2=turm2,g_turm3=turm3,g_block=block1,g_stadt=stadtfern,g_ring=ringfern,g_raff=raffinerie,g_mast=mast,g_mastk=mastk,g_bunker=bunker,g_bahn=bahn,g_rohr=rohr_,g_radar=radar,g_kran=kran,g_fels1=lambda: felsen(1,.55,.42,.62),g_fels2=lambda: felsen(4,.26,.22,.95,40,24,1.0),g_fels3=lambda: felsen(8,.95,.5,.40,70,14,.5),g_stein=geroell,g_schrott=schrott,g_baum1=lambda: baum(3,.19,2),g_baum2=lambda: baum(8,.14,1),g_baum3=lambda: baum(5,.22,2),g_tanne=tanne,g_haus1=lambda: haus(2,.15,.10,.060),g_haus2=lambda: haus(5,.11,.11,.085),g_haus3=lambda: haus(9,.20,.10,.050),g_halle=halle,g_seil=seil,g_flieger=flieger,g_sperre=sperre,g_kies=kies,g_busch=busch,**{"v_"+n:(lambda n=n: leicht(n,900)) for n in("panzer","jagd","wagen","tross","werfer")})
if __name__=="__main__":
    for n,f in L.items():
        if not ALLE or n in ALLE: teil(n,f)
    schreiben("/home/claude/konzept/l5/web/karten/bauten7.json" if not ALLE else "/home/claude/konzept/l5/roh/bauten_probe.json",{})
